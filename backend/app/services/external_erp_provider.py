"""Read-only client for the team's ERP API. Never falls back to demo data."""
import json
from copy import deepcopy

import httpx
from fastapi import HTTPException

from .. import config
from ..models import Company, CompanyAnalysisSettings, Membership, User
from .erp_analysis_contract import ANALYSIS_REQUIRED_DATASETS, dataset_statuses, evaluate_all


class ERPProviderError(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


class ExternalERPProvider:
    provider_id = "external_erp_api"
    MAX_PAGE_SIZE = 100
    MAX_PAGES = 100

    def __init__(self, *, base_url=None, token=None, company_id_map=None, timeout=None, secure_transport=False):
        self.secure_transport = secure_transport
        self.base_url = (base_url if base_url is not None else config.ERP_API_BASE_URL).rstrip("/")
        self.token = token if token is not None else config.ERP_API_TOKEN
        raw_map = company_id_map if company_id_map is not None else config.ERP_COMPANY_ID_MAP
        if isinstance(raw_map, str):
            try:
                raw_map = json.loads(raw_map or "{}")
            except ValueError as exc:
                raise ERPProviderError("unconfigured", "ERP company mapping is invalid") from exc
        if not isinstance(raw_map, dict):
            raise ERPProviderError("unconfigured", "ERP company mapping is invalid")
        try:
            self.company_id_map = {int(key): int(value) for key, value in raw_map.items()}
        except (TypeError, ValueError) as exc:
            raise ERPProviderError("unconfigured", "ERP company mapping is invalid") from exc
        self.timeout = float(timeout if timeout is not None else config.ERP_API_TIMEOUT_SEC)
        self.local_company_id = None
        self.external_company_id = None
        self.preferences = {}
        self.capabilities_payload = None
        self.snapshot = None
        self._pages = {}

    @classmethod
    def configuration_status(cls, local_company_id):
        try:
            provider = cls()
            external_id = provider.company_id_map.get(int(local_company_id))
        except (ERPProviderError, TypeError, ValueError):
            return "unconfigured"
        return "available" if provider.base_url and provider.token and external_id is not None else "unconfigured"

    @classmethod
    def configuration_availability(cls, local_company_id, *, include_erp=True):
        status = cls.configuration_status(local_company_id) if include_erp else "not_queried"
        return [{"source": "ERP", "area": "external ERP connection",
                 "area_key": "external_erp", "provider": cls.provider_id,
                 "generated_data": True, "status": "not_queried" if status == "available" else status,
                 "configured": status == "available"}]

    def _authorize(self, db, user):
        if not isinstance(user, User) or user.id is None or not user.company_id:
            raise HTTPException(401, "인증된 사용자가 필요합니다.")
        if not self.base_url or not self.token or user.company_id not in self.company_id_map:
            raise ERPProviderError("unconfigured", "External ERP connection is not configured")
        current = db.get(User, user.id)
        company = db.get(Company, user.company_id)
        membership = db.query(Membership).filter_by(user_id=user.id, company_id=user.company_id).first()
        if current is None or current is not user or not current.is_active:
            raise HTTPException(401, "인증된 활성 사용자가 필요합니다.")
        if not company or not membership:
            raise HTTPException(403, "활성 기업 접근 권한이 필요합니다.")
        settings = db.get(CompanyAnalysisSettings, user.company_id)
        self.preferences = settings.data_preferences if settings and settings.data_preferences else {}
        if self.preferences.get("include_erp") is not True:
            raise HTTPException(403, "기업 설정에서 ERP 데이터 사용을 허용해야 합니다.")
        self.local_company_id = user.company_id
        self.external_company_id = self.company_id_map[user.company_id]
        return self.external_company_id

    def _get(self, path, params):
        url = f"{self.base_url}/{path.lstrip('/')}"
        if self.secure_transport:
            # 기업 관리자가 입력한 주소는 사용자 입력이므로 저장·요청 양쪽 검증 +
            # DNS pinning·리다이렉트 금지·응답 크기 상한을 실제 요청에 강제한다.
            from .erp_connection_security import ERPConnectionSecurityError, secure_erp_get
            import json as _json
            try:
                status, body = secure_erp_get(url, params=params, token=self.token,
                                              timeout=self.timeout)
            except ERPConnectionSecurityError as exc:
                raise ERPProviderError("forbidden", f"ERP 연결 보안 검증 실패: {exc}") from exc
            payload_text = body.decode("utf-8", "replace")

            class _Response:
                def __init__(self, code, text):
                    self.status_code = code
                    self._text = text

                def json(self):
                    return _json.loads(self._text)

            response = _Response(status, payload_text)
        else:
            try:
                response = httpx.get(
                    url, params=params,
                    headers={"Authorization": f"Bearer {self.token}"}, timeout=self.timeout,
                )
            except httpx.TimeoutException as exc:
                raise ERPProviderError("timeout", "External ERP request timed out") from exc
            except httpx.RequestError as exc:
                raise ERPProviderError("unavailable", "External ERP is unreachable") from exc
        if response.status_code == 401:
            raise ERPProviderError("unauthorized", "External ERP authentication failed")
        if response.status_code == 403:
            raise ERPProviderError("forbidden", "External ERP access is not permitted")
        if response.status_code == 404:
            raise ERPProviderError("unavailable", "External ERP resource was not found")
        if response.status_code == 409:
            raise ERPProviderError("snapshot_expired", "External ERP snapshot expired")
        if response.status_code == 429:
            raise ERPProviderError("rate_limited", "External ERP request limit was reached")
        if response.status_code >= 500:
            raise ERPProviderError("error", "External ERP returned a server error")
        if response.status_code >= 400:
            raise ERPProviderError("error", "External ERP rejected the request")
        try:
            payload = response.json()
        except ValueError as exc:
            raise ERPProviderError("error", "External ERP returned invalid JSON") from exc
        if not isinstance(payload, dict):
            raise ERPProviderError("error", "External ERP response must be an object")
        return payload

    def _verify_company(self, payload):
        returned = payload.get("company_id")
        if returned is not None and str(returned) != str(self.external_company_id):
            raise ERPProviderError("forbidden", "External ERP returned a different workspace")

    def availability(self, db, user):
        company_id = self._authorize(db, user)
        capabilities = self._get("capabilities", {"company_id": company_id})
        self._verify_company(capabilities)
        datasets = capabilities.get("datasets")
        if not isinstance(datasets, dict):
            raise ERPProviderError("error", "External ERP capabilities are malformed")
        if capabilities.get("generated_data") is True and self.preferences.get("allow_generated_data") is not True:
            raise ERPProviderError("generated_data_disabled", "企業設定で生成 데이터 사용을 허용해야 합니다.")
        snapshot = self._get("snapshots/latest", {"company_id": company_id})
        self._verify_company(snapshot)
        if not isinstance(snapshot.get("snapshot_id"), str) or not snapshot.get("snapshot_id"):
            raise ERPProviderError("error", "External ERP latest snapshot is malformed")
        if not snapshot.get("as_of_date"):
            raise ERPProviderError("error", "External ERP snapshot date is missing")
        if snapshot.get("generated_data") is True and self.preferences.get("allow_generated_data") is not True:
            raise ERPProviderError("generated_data_disabled", "기업 설정으로 생성 데이터 사용이 차단되었습니다.")
        if (snapshot.get("generated_data") is not None
                and snapshot.get("generated_data") != capabilities.get("generated_data")):
            raise ERPProviderError("error", "External ERP snapshot provenance does not match capabilities")
        self.capabilities_payload = capabilities
        self.snapshot = snapshot
        return self.availability_for_company()

    def availability_for_company(self):
        if not self.capabilities_payload:
            return []
        generated = self.capabilities_payload.get("generated_data")
        result = []
        for dataset_id, info in self.capabilities_payload["datasets"].items():
            if not isinstance(info, dict):
                continue
            result.append({
                "source": "ERP", "area": info.get("area"), "area_key": info.get("area"),
                "dataset_id": dataset_id, "provider": self.provider_id,
                "generated_data": generated, "status": info.get("status", "unavailable"),
                "note": info.get("note"), "date_basis": info.get("date_basis"),
                "priority": info.get("priority"),
                "snapshot_id": self.snapshot.get("snapshot_id") if self.snapshot else None,
                "as_of": self.snapshot.get("as_of_date") if self.snapshot else None,
                "version": self.snapshot.get("version") if self.snapshot else None,
            })
        return result

    def dataset_status(self, dataset_id):
        info = (self.capabilities_payload or {}).get("datasets", {}).get(dataset_id, {})
        return info.get("status", "unavailable") if isinstance(info, dict) else "unavailable"

    def supports_analysis(self, analysis):
        # 분석별 필수 데이터셋은 erp_analysis_contract의 지표별 계약을 따른다.
        # 모두 'available' 상태일 때만 해당 계산을 활성화한다 — 'partial' 데이터셋은
        # 의미 근사 매핑(예: payables 상한 추정)이라 완전한 계약이 갖춰진 데이터셋만 사용한다.
        required = ANALYSIS_REQUIRED_DATASETS.get(analysis)
        if not required:
            return False
        return all(self.dataset_status(dataset_id) == "available" for dataset_id in required)

    def indicator_support(self, sample_rows=None):
        """지표별 지원 상태 — capabilities 상태 + 실제 행의 필수 필드 검증."""
        datasets = (self.capabilities_payload or {}).get("datasets") or {}
        return evaluate_all(dataset_statuses(datasets), sample_rows)

    @property
    def metadata(self):
        snapshot = self.snapshot or {}
        return {
            "source": "ERP", "provider": self.provider_id,
            "generated_data": (self.capabilities_payload or {}).get("generated_data"),
            "version": snapshot.get("version"), "snapshot_id": snapshot.get("snapshot_id"),
            "erp_snapshot_as_of": snapshot.get("as_of_date"),
            "observed_from": snapshot.get("observed_from"), "observed_to": snapshot.get("observed_to"),
            "forecast_from": snapshot.get("forecast_from"), "forecast_to": snapshot.get("forecast_to"),
            "status": "available" if snapshot else "not_queried",
        }

    def assert_analysis_date(self, analysis_date):
        if not self.snapshot or not analysis_date:
            return
        if str(analysis_date) < str(self.snapshot["as_of_date"]):
            raise ERPProviderError("historical_as_of_unsupported", "External ERP cannot reconstruct a past snapshot")

    def supports_analysis_date(self, analysis_date):
        return bool(self.snapshot and analysis_date and str(analysis_date) >= str(self.snapshot["as_of_date"]))

    def fetch(self, area_key, db, user, start_date=None, end_date=None, limit=100, offset=0):
        company_id = self._authorize(db, user)
        if self.snapshot is None or self.capabilities_payload is None:
            self.availability(db, user)
        datasets = self.capabilities_payload["datasets"]
        area_datasets = {key: value for key, value in datasets.items()
                         if isinstance(value, dict) and value.get("area") == area_key}
        supported = {key for key, value in area_datasets.items()
                     if value.get("status") == "available"}
        page_limit = min(max(int(limit), 1), self.MAX_PAGE_SIZE)
        page_offset = max(int(offset), 0)
        if not supported:
            return {"area_key": area_key, "records": [],
                    "pagination": {"offset": page_offset, "limit": page_limit, "total_filtered": 0,
                                   "has_more": False, "next_offset": None},
                    "metadata": {**self.metadata, "area_key": area_key, "status": "unavailable",
                                 "datasets": area_datasets}}
        snapshot_id = self.snapshot["snapshot_id"]
        cache_key = (area_key, snapshot_id, page_offset, page_limit, start_date, end_date)
        if cache_key in self._pages:
            return deepcopy(self._pages[cache_key])
        params = {"company_id": company_id, "snapshot_id": snapshot_id,
                  "offset": page_offset, "limit": page_limit}
        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date
        payload = self._get(f"areas/{area_key}", params)
        if payload.get("area_key") != area_key:
            raise ERPProviderError("error", "External ERP returned a different area")
        metadata = payload.get("metadata")
        pagination = payload.get("pagination")
        records = payload.get("records")
        if not isinstance(metadata, dict) or not isinstance(pagination, dict) or not isinstance(records, list):
            raise ERPProviderError("error", "External ERP area response is malformed")
        self._verify_company(metadata)
        if metadata.get("snapshot_id") != snapshot_id:
            raise ERPProviderError("snapshot_mismatch", "External ERP area does not match the selected snapshot")
        if metadata.get("generated_data") is True and self.preferences.get("allow_generated_data") is not True:
            raise ERPProviderError("generated_data_disabled", "기업 설정으로 생성 데이터 사용이 차단되었습니다.")
        if (metadata.get("generated_data") is not None
                and metadata.get("generated_data") != self.capabilities_payload.get("generated_data")):
            raise ERPProviderError("error", "External ERP area provenance does not match capabilities")
        if not {"offset", "limit", "total_filtered", "has_more", "next_offset"} <= pagination.keys():
            raise ERPProviderError("error", "External ERP pagination metadata is malformed")
        filtered = [row for row in records if isinstance(row, dict) and row.get("dataset_id") in supported]
        result = {**payload, "records": filtered,
                  "metadata": {**metadata, "provider": self.provider_id,
                               "generated_data": self.capabilities_payload.get("generated_data"),
                               "datasets": metadata.get("datasets", area_datasets)}}
        self._pages[cache_key] = deepcopy(result)
        return result
