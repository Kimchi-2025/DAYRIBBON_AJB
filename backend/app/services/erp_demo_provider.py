"""Read-only access to the explicitly generated, versioned ERP demo package."""
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

from fastapi import HTTPException
from .. import config
from ..models import Company, CompanyAnalysisSettings, Membership, User

PACKAGE_ROOT = Path(__file__).resolve().parents[3] / "demo_data" / "hanbit_semiconductor"
if config.ERP_DEMO_VERSION not in {"v4", "v5"}:
    raise ValueError("ERP_DEMO_VERSION must be v4 or v5")
PACKAGE_DIR = PACKAGE_ROOT / config.ERP_DEMO_VERSION
COMPANY_ID = 1
COMPANY_NAME = "(데모) 한빛세미텍"


def authorize_demo_erp(db, user):
    """서버에서 확인한 활성 사용자와 기업 설정을 모든 조회 경로에 적용한다."""
    if not config.ERP_DEMO_ENABLED:
        raise HTTPException(404, "ERP 시연 데이터가 비활성화되어 있습니다.")
    if not isinstance(user, User) or user.id is None or not user.is_active:
        raise HTTPException(401, "인증된 사용자가 필요합니다.")
    current = db.get(User, user.id)
    if current is None or current is not user or not current.is_active or not current.company_id:
        raise HTTPException(401, "인증된 활성 사용자가 필요합니다.")
    company = db.get(Company, current.company_id)
    membership = db.query(Membership).filter_by(user_id=current.id, company_id=current.company_id).first()
    if not membership or not company or company.id != COMPANY_ID or company.name != COMPANY_NAME:
        raise HTTPException(404, "현재 기업에는 ERP 시연 데이터가 없습니다.")
    settings = db.get(CompanyAnalysisSettings, company.id)
    prefs = settings.data_preferences if settings and settings.data_preferences else {}
    if prefs.get("include_erp") is not True or prefs.get("allow_generated_data") is not True:
        raise HTTPException(403, "기업 설정에서 ERP 및 생성 데이터 사용을 허용해야 합니다.")
    return company


class VersionedDemoERPProvider:
    def __init__(self, package_dir: Path = PACKAGE_DIR):
        self.package_dir = package_dir.resolve()
        manifest_path = self.package_dir / "manifest.json"
        if not manifest_path.is_file():
            raise FileNotFoundError("ERP demo data package is not installed")
        self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (self.manifest.get("target_company_id") != COMPANY_ID
                or self.manifest.get("company_name") != COMPANY_NAME
                or self.manifest.get("demo_mode_only") is not True):
            raise ValueError("ERP demo package target metadata is invalid")

    def _datasets(self):
        return list(self.manifest.get("datasets", []))

    def availability(self, db, user):
        authorize_demo_erp(db, user)
        return self.availability_for_company()

    def availability_for_company(self):
        areas = sorted({item["area_key"] for item in self._datasets()})
        return [{"area_key": area, "source": "ERP", "provider": "demo_erp",
                 "generated_data": True, "status": "available"} for area in areas]

    @property
    def metadata(self):
        return {"source": "ERP", "provider": "demo_erp", "generated_data": True,
                "version": self.manifest["version"],
                "erp_snapshot_as_of": self.manifest["as_of_date"],
                "analysis_as_of_date": self.manifest.get("analysis_as_of_date"),
                "snapshot_id": None, "status": "available"}

    def dataset_status(self, dataset_id):
        return "available" if any(item.get("dataset_id") == dataset_id for item in self._datasets()) else "unavailable"

    def supports_analysis(self, analysis):
        return True

    def assert_analysis_date(self, analysis_date):
        return None

    def supports_analysis_date(self, analysis_date):
        snapshot_date = self.manifest["as_of_date"]
        if self.package_dir.name == "v5":
            try:
                snapshot = date.fromisoformat(str(snapshot_date))
                requested = date.fromisoformat(str(analysis_date))
                return snapshot <= requested <= snapshot + timedelta(days=1)
            except ValueError:
                return False
        return str(analysis_date) == str(snapshot_date)

    def fetch(self, area_key: str, db, user, start_date: str | None = None,
              end_date: str | None = None, limit: int = 100, offset: int = 0):
        company = authorize_demo_erp(db, user)
        matches = [d for d in self._datasets() if d.get("area_key") == area_key]
        if not matches:
            raise HTTPException(404, "지원하지 않는 ERP 데이터 영역입니다.")
        rows_out = []
        dataset_metadata = []
        for item in matches:
            if item.get("source") != "ERP" or item.get("provider") != "demo_erp" or item.get("generated_data") is not True:
                raise ValueError("ERP demo dataset provenance is invalid")
            relative = Path(item["file"])
            path = (self.package_dir / relative).resolve()
            if self.package_dir not in path.parents:
                raise ValueError("ERP demo dataset path is invalid")
            file_meta = self.manifest.get("files", {}).get(relative.name, {})
            body = path.read_bytes()
            if hashlib.sha256(body).hexdigest() != file_meta.get("sha256"):
                raise ValueError("ERP demo dataset checksum mismatch")
            records = json.loads(body.decode("utf-8")).get(item["records_key"], [])
            records = [r for r in records if _within_period(r, start_date, end_date)]
            rows_out.extend({"dataset_id": item["dataset_id"], **r} for r in records)
            dataset_metadata.append({k: item.get(k) for k in (
                "dataset_id", "record_count", "period", "fields", "unit", "currency",
                "observation_type", "assumption_or_relationship", "related_datasets")})
        total = len(rows_out)
        return {
            "area_key": area_key,
            "records": rows_out[offset:offset + limit],
            "pagination": {"offset": offset, "limit": limit, "total_filtered": total},
            "metadata": {
                "source": "ERP", "provider": "demo_erp", "generated_data": True,
                "status": "available" if total else "insufficient_data",
                "observation_type": "mixed", "company_id": company.id,
                "company_name": COMPANY_NAME, "version": self.manifest["version"],
                "as_of": self.manifest["as_of_date"], "datasets": dataset_metadata,
                "filter": {"start_date": start_date, "end_date": end_date},
            },
        }


def _within_period(record: dict, start_date: str | None, end_date: str | None) -> bool:
    if not start_date and not end_date:
        return True
    date_values = [v for k, v in record.items()
                   if k in {"date", "period", "as_of", "week_start", "order_date", "due_date",
                            "promised_delivery_date", "expected_date", "expected_receipt_date",
                            "received_date", "planned_date", "expected_settlement_date"}
                   and isinstance(v, str)]
    # Records without temporal fields remain visible when date filtering is requested.
    if not date_values:
        return True
    normalized = [v[:10] for v in date_values]
    start = date.fromisoformat(start_date) if start_date else None
    end = date.fromisoformat(end_date) if end_date else None
    for value in normalized:
        try:
            value_date = date.fromisoformat(value + "-01" if len(value) == 7 else value)
        except ValueError:
            continue
        if (start is None or value_date >= start) and (end is None or value_date <= end):
            return True
    return False
