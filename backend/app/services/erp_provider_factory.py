"""Company-scoped ERP provider selection; never retries with another source."""
from .. import config
from ..models import Company, CompanyAnalysisSettings, CompanyErpConnection
from .erp_connection_security import ERPConnectionSecurityError, decrypt_token, validate_erp_base_url
from .erp_demo_provider import VersionedDemoERPProvider
from .external_erp_provider import ExternalERPProvider


def selected_erp_source(db, company_id):
    settings = db.get(CompanyAnalysisSettings, company_id)
    preferences = settings.data_preferences if settings and settings.data_preferences else {}
    source = preferences.get("erp_source", "demo")
    return source if source in {"demo", "external"} else "demo"


def _provider_from_connection(db, user):
    """기업별 DB 연결 설정으로 provider를 만든다. 없거나 비활성이면 None."""
    if not user.company_id:
        return None
    conn = db.query(CompanyErpConnection).filter_by(company_id=user.company_id).first()
    if conn is None or not conn.enabled:
        return None
    try:
        base_url = validate_erp_base_url(conn.base_url)
        token = decrypt_token(conn.token_encrypted)
    except ERPConnectionSecurityError:
        return None  # 키 미설정·복호화 실패 시 안전하게 연동 비활성 — 공용 토큰으로 대체하지 않음
    return ExternalERPProvider(base_url=base_url, token=token,
                               company_id_map={user.company_id: int(conn.external_company_id)},
                               secure_transport=True)


def select_erp_provider(db, user):
    settings = db.get(CompanyAnalysisSettings, user.company_id) if user.company_id else None
    preferences = settings.data_preferences if settings and settings.data_preferences else {}
    if preferences.get("include_erp") is not True:
        return None
    source = preferences.get("erp_source", "demo")
    if source not in {"demo", "external"}:
        # 설정 오류를 데모 데이터로 대체하지 않는다 — 실제 연동 의도 기업에 시연 데이터가
        # 표시되면 의사결정 오염 위험이 있으므로 ERP를 비활성 상태로 둔다(안전한 실패).
        # 정상값은 company 설정 API가 422로 검증하며, 이 경로는 레거시·직접 편집 방어용이다.
        return None
    if source == "external":
        # 공개 데모 기업의 실제 ERP 접근 차단
        company = db.get(Company, user.company_id) if user.company_id else None
        if company is not None and (company.name or "").startswith("(데모)"):
            return VersionedDemoERPProvider()
        # 1순위: 기업별 DB 연결 (운영 유일 경로)
        provider = _provider_from_connection(db, user)
        if provider is not None:
            return provider
        # 2순위: 환경변수 폴백 — 로컬 개발 호환 전용. production에서 공용 토큰 자동 대체 금지.
        if not config.IS_PROD and config.ERP_API_ENABLED:
            return ExternalERPProvider()
        return None  # 운영 연동 설정이 없는 기업은 외부 ERP 비활성 유지
    return VersionedDemoERPProvider()
