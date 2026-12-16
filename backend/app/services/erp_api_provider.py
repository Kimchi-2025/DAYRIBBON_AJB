"""실제 ERP 읽기 전용 API Provider.

토큰은 서버 환경변수에서만 읽으며 응답·로그에 포함하지 않는다.
현재 ERP는 로컬 개발용 가상 데이터와 인메모리 스냅샷만 지원하므로 production에서는
보안 보완 전까지 비활성화한다.
"""
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import HTTPException

from .. import config
from ..models import Company, Membership, User
from .analysis_context import DATA_AREAS, data_metadata

ERP_API_PREFIX = "/api/erp/v1"


class ERPIntegrationError(ValueError):
    """민감정보를 포함하지 않는 ERP 연동 오류."""

    def __init__(self, kind: str, message: str, status_code: int | None = None):
        super().__init__(message)
        self.kind = kind
        self.status_code = status_code


class ERPSnapshotExpired(ERPIntegrationError):
    def __init__(self):
        super().__init__("snapshot_expired", "ERP 스냅샷이 만료되어 최신 스냅샷부터 다시 조회해야 합니다.", 409)


def external_erp_configured() -> bool:
    return bool(
        config.ERP_API_ENABLED
        and config.ERP_API_BASE_URL
        and config.ERP_API_TOKEN
        and config.ERP_API_COMPANY_ID
    )


def external_erp_allowed() -> bool:
    """로컬 개발 연동만 허용. 운영 공개 배포는 토큰-기업 매핑 보완 후 별도 승인."""
    return external_erp_configured() and not config.IS_PROD


def normalized_erp_api_base() -> str:
    base = config.ERP_API_BASE_URL.rstrip("/")
    return base if base.endswith(ERP_API_PREFIX) else base + ERP_API_PREFIX


class ExternalERPProvider:
    """실제 ERP API를 기존 분석 계약의 read-only provider 형태로 변환한다."""

    provider_name = "external_erp"

    def __init__(self, client: httpx.Client | None = None):
        if not external_erp_configured():
            raise ERPIntegrationError("not_configured", "실제 ERP 연동 환경변수가 설정되지 않았습니다.")
        if config.IS_PROD:
            raise ERPIntegrationError("disabled_in_production", "실제 ERP 연동은 보안 보완 전까지 production에서 비활성화되어 있습니다.")
        self.company_id = str(config.ERP_API_COMPANY_ID)
        self._owns_client = client is None
        self._client = client or httpx.Client(
            base_url=normalized_erp_api_base(),
            headers={"Authorization": f"Bearer {config.ERP_API_TOKEN}"},
            timeout=config.ERP_API_TIMEOUT_SEC,
        )
        self.capabilities = {}
        self.dataset_statuses = {}
        self.generated_data = None
        self.generated_note = ""
        self.snapshot = {}
        self.manifest = {"as_of_date": None, "version": None}
        self.snapshot_expires_at = None

    def close(self):
        if self._owns_client:
            self._client.close()

    def _get(self, path: str, params: dict) -> dict:
        clean = {key: value for key, value in params.items() if value is not None}
        try:
            response = self._client.get(path, params=clean)
        except httpx.TimeoutException as exc:
            raise ERPIntegrationError("timeout", "ERP 서버 응답 시간이 초과되었습니다.") from exc
        except httpx.HTTPError as exc:
            raise ERPIntegrationError("connection_failed", "ERP 서버에 연결할 수 없습니다.") from exc
        if response.status_code == 409:
            raise ERPSnapshotExpired()
        if response.status_code == 401:
            raise ERPIntegrationError("authentication_failed", "ERP API 인증에 실패했습니다.", 401)
        if response.status_code == 403:
            raise ERPIntegrationError("company_forbidden", "ERP 기업 접근 권한이 없습니다.", 403)
        if response.status_code == 404:
            raise ERPIntegrationError("not_found", "ERP 기업·영역 또는 스냅샷을 찾을 수 없습니다.", 404)
        if response.status_code == 429:
            raise ERPIntegrationError("rate_limited", "ERP API 요청 제한에 도달했습니다.", 429)
        if response.status_code == 503:
            raise ERPIntegrationError("source_unavailable", "ERP 원천 데이터를 사용할 수 없습니다.", 503)
        if response.status_code != 200:
            raise ERPIntegrationError("http_error", f"ERP API 조회가 실패했습니다(HTTP {response.status_code}).", response.status_code)
        try:
            payload = response.json()
        except ValueError as exc:
            raise ERPIntegrationError("invalid_response", "ERP API 응답 JSON을 해석할 수 없습니다.") from exc
        if not isinstance(payload, dict):
            raise ERPIntegrationError("invalid_response", "ERP API 응답 형식이 올바르지 않습니다.")
        return payload

    def _authorize(self, db, user):
        if not isinstance(user, User) or user.id is None or not user.is_active or not user.company_id:
            raise HTTPException(401, "인증된 활성 사용자가 필요합니다.")
        current = db.get(User, user.id)
        membership = db.query(Membership).filter_by(user_id=user.id, company_id=user.company_id).first()
        company = db.get(Company, user.company_id)
        if current is None or not current.is_active or not membership or not company:
            raise HTTPException(403, "활성 기업에 소속되어 있지 않습니다.")
        return company

    def _load_capabilities(self) -> dict:
        payload = self._get("/capabilities", {"company_id": self.company_id})
        if str(payload.get("company_id")) != self.company_id:
            raise ERPIntegrationError("company_mismatch", "ERP 응답의 기업 식별자가 연동 설정과 다릅니다.")
        self.capabilities = payload
        self.dataset_statuses = payload.get("datasets") or {}
        self.generated_data = payload.get("generated_data")
        self.generated_note = payload.get("note") or ""
        return payload

    def capabilities_only(self) -> dict:
        """인증된 서버 간 조회로 capabilities만 읽는다(행 데이터 없음)."""
        return self._load_capabilities()

    def _ensure_snapshot(self, force: bool = False) -> dict:
        now = datetime.now(timezone.utc)
        if not force and self.snapshot and self.snapshot_expires_at and now < self.snapshot_expires_at:
            return self.snapshot
        payload = self._get("/snapshots/latest", {"company_id": self.company_id})
        if str(payload.get("company_id")) != self.company_id or not payload.get("snapshot_id") or not payload.get("as_of_date"):
            raise ERPIntegrationError("invalid_snapshot", "ERP 최신 스냅샷 응답이 올바르지 않습니다.")
        self.snapshot = payload
        self.manifest = {"as_of_date": payload["as_of_date"], "version": payload.get("version")}
        # 서버 TTL은 600초. 경계 오차를 피하기 위해 클라이언트에서는 더 짧게 재확인한다.
        self.snapshot_expires_at = now + timedelta(seconds=max(30, min(config.ERP_API_SNAPSHOT_REFRESH_SEC, 570)))
        return payload

    def availability(self, db, user):
        self._authorize(db, user)
        capabilities = self._load_capabilities()
        if self.generated_data is True:
            # 생성 데이터 사용 동의가 없으면 실제 0/실데이터와 섞지 않는다.
            company = db.get(Company, user.company_id)
            from ..models import CompanyAnalysisSettings
            settings = db.get(CompanyAnalysisSettings, company.id) if company else None
            prefs = settings.data_preferences if settings and settings.data_preferences else {}
            if prefs.get("allow_generated_data") is not True:
                raise HTTPException(403, "ERP 개발용 생성 데이터 사용을 기업 설정에서 허용해야 합니다.")
        self._ensure_snapshot()
        grouped = {key: [] for key in DATA_AREAS}
        for dataset_id, meta in (capabilities.get("datasets") or {}).items():
            area = meta.get("area")
            if area in grouped:
                grouped[area].append((dataset_id, meta.get("status")))
        result = []
        for area_key, area_name in DATA_AREAS.items():
            statuses = [status for _, status in grouped.get(area_key, [])]
            if not statuses:
                status = "unsupported"
            elif all(item == "unsupported" for item in statuses):
                status = "unsupported"
            elif any(item == "partial" for item in statuses) or "unsupported" in statuses:
                status = "partial"
            elif any(item == "available" for item in statuses):
                status = "available"
            else:
                status = "unavailable"
            result.append(data_metadata(
                "ERP", area_name, self.provider_name, self.generated_data,
                "observed", status, source_ref=area_key,
            ) | {"area_key": area_key})
        return result

    def fetch(self, area_key: str, db, user, start_date: str | None = None,
              end_date: str | None = None, limit: int = 100, offset: int = 0):
        self._authorize(db, user)
        if area_key not in DATA_AREAS:
            raise HTTPException(404, "지원하지 않는 ERP 데이터 영역입니다.")
        if not self.dataset_statuses:
            self._load_capabilities()
        snapshot = self._ensure_snapshot()
        payload = self._get(f"/areas/{area_key}", {
            "company_id": self.company_id,
            "snapshot_id": snapshot["snapshot_id"],
            "start_date": start_date,
            "end_date": end_date,
            "limit": limit,
            "offset": offset,
        })
        metadata = dict(payload.get("metadata") or {})
        metadata.update({
            "source": "ERP",
            "provider": self.provider_name,
            "generated_data": payload.get("metadata", {}).get("generated_data", self.generated_data),
            "company_id": db.get(Company, user.company_id).id,
            "erp_company_id": self.company_id,
            "as_of": metadata.get("as_of_date") or snapshot["as_of_date"],
            "snapshot_supported": True,
        })
        pagination = dict(payload.get("pagination") or {})
        pagination.setdefault("offset", offset)
        pagination.setdefault("limit", limit)
        pagination.setdefault("total_filtered", len(payload.get("records") or []))
        pagination.setdefault("has_more", False)
        pagination.setdefault("next_offset", None)
        return {
            "area_key": area_key,
            "records": payload.get("records") or [],
            "pagination": pagination,
            "metadata": metadata,
        }

    def dataset_notes(self, dataset_ids) -> list[str]:
        notes = []
        for dataset_id in dataset_ids:
            meta = self.dataset_statuses.get(dataset_id) or {}
            status = meta.get("status")
            note = meta.get("note")
            if status == "unsupported":
                notes.append(f"{dataset_id}: ERP 미지원 — 연동 필요")
            elif status == "partial":
                notes.append(f"{dataset_id}: 부분 지원" + (f" — {note}" if note else ""))
        return notes

    def integration_metadata(self, error_reason=None) -> dict:
        counts = {"available": 0, "partial": 0, "unsupported": 0, "error": 0}
        datasets = {}
        for dataset_id, meta in self.dataset_statuses.items():
            status = meta.get("status") or "error"
            counts[status] = counts.get(status, 0) + 1
            datasets[dataset_id] = {
                "status": status,
                "area": meta.get("area"),
                "priority": meta.get("priority"),
                "date_basis": meta.get("date_basis"),
                "note": meta.get("note"),
            }
        return {
            "provider": self.provider_name,
            "status": "error" if error_reason else "available",
            "error_reason": error_reason,
            "generated_data": self.generated_data,
            "generated_data_note": self.generated_note,
            "erp_company_id": self.company_id,
            "snapshot_supported": bool(self.capabilities.get("snapshot_supported")),
            "snapshot_scope": self.capabilities.get("snapshot_scope"),
            "snapshot_as_of": self.manifest.get("as_of_date"),
            "latest_as_of": self.capabilities.get("latest_as_of"),
            "dataset_summary": counts,
            "datasets": datasets,
        }
