from copy import deepcopy

from app.models import CompanyAnalysisSettings, User
from app.services.erp_demo_provider import VersionedDemoERPProvider
from app.services.erp_provider_factory import select_erp_provider
from app.services.external_erp_provider import ExternalERPProvider



import pytest as _pytest


@_pytest.fixture()
def external_env(db, monkeypatch):
    """테스트용: 로컬 env 폴백 활성화 + 비데모 기업 상태.

    기업명 변경은 DB에 커밋되므로 테스트 종료 시 반드시 DB 수준에서 복원한다 —
    in-memory만 되돌리면 세션의 다른 커밋에 함께 플러시되어 타 테스트를 오염시킨다.
    """
    from app import config as _config
    from app.models import Company as _Company, User as _User
    monkeypatch.setattr(_config, "ERP_API_ENABLED", True)
    monkeypatch.setattr(_config, "IS_PROD", False)
    user = db.query(_User).filter_by(email="owner@dayribbon.demo").first()
    company = db.get(_Company, user.company_id)
    original_name = company.name
    company.name = "테스트제조"
    db.commit()
    yield user
    company = db.get(_Company, user.company_id)
    company.name = original_name
    db.commit()

def test_external_provider_maps_company_pins_snapshot_and_excludes_partial(db, external_env):
    user = db.query(User).filter_by(email="owner@dayribbon.demo").one()
    settings = db.get(CompanyAnalysisSettings, user.company_id)
    if settings is None:
        settings = CompanyAnalysisSettings(company_id=user.company_id)
        db.add(settings)
    original_preferences = deepcopy(settings.data_preferences)
    settings.data_preferences = {
        "include_erp": True, "allow_generated_data": True, "erp_source": "external"
    }
    db.commit()

    provider = select_erp_provider(db, user)
    assert isinstance(provider, ExternalERPProvider)
    provider.base_url = "https://erp.example.test/api/erp/v1"
    provider.token = "test-token-never-logged"
    provider.company_id_map = {user.company_id: 28}
    calls = []

    def get(path, params):
        calls.append((path, dict(params)))
        if path == "capabilities":
            return {"company_id": 28, "generated_data": True, "datasets": {
                "orders": {"area": "orders", "status": "available"},
                "order_remaining": {"area": "orders", "status": "partial"},
            }}
        if path == "snapshots/latest":
            return {"company_id": 28, "snapshot_id": "snapshot-1",
                    "as_of_date": "2026-12-17", "version": "v1"}
        assert path == "areas/orders"
        return {"area_key": "orders", "records": [
            {"dataset_id": "orders", "order_id": "O-1"},
            {"dataset_id": "order_remaining", "order_id": "O-2"},
        ], "pagination": {"offset": 0, "limit": 100, "total_filtered": 2,
                          "has_more": False, "next_offset": None},
            "metadata": {"company_id": 28, "snapshot_id": "snapshot-1",
                         "generated_data": True}}

    provider._get = get
    provider.availability(db, user)
    provider.assert_analysis_date("2026-12-18")
    page = provider.fetch("orders", db, user, limit=500)

    assert calls[0] == ("capabilities", {"company_id": 28})
    assert calls[1] == ("snapshots/latest", {"company_id": 28})
    assert calls[2][1]["company_id"] == 28
    assert calls[2][1]["snapshot_id"] == "snapshot-1"
    assert [row["dataset_id"] for row in page["records"]] == ["orders"]
    assert page["metadata"]["generated_data"] is True
    assert provider.supports_analysis("cash_flow") is False
    assert provider.metadata["erp_snapshot_as_of"] == "2026-12-17"
    settings.data_preferences = original_preferences
    db.commit()


def test_demo_v5_allows_analysis_date_after_snapshot_but_v4_does_not():
    provider = VersionedDemoERPProvider()
    original_dir, snapshot = provider.package_dir, provider.manifest["as_of_date"]
    provider.package_dir = provider.package_dir.with_name("v4")
    provider.manifest["as_of_date"] = "2026-12-02"
    assert not provider.supports_analysis_date("2026-12-18")
    provider.package_dir = provider.package_dir.with_name("v5")
    provider.manifest["as_of_date"] = "2026-12-17"
    assert provider.supports_analysis_date("2026-12-18")
    assert not provider.supports_analysis_date("2026-12-16")
    provider.package_dir = original_dir
    provider.manifest["as_of_date"] = snapshot


def test_external_provider_supports_analysis_only_with_complete_datasets(db, external_env):
    """분석별 필수 데이터셋이 모두 available일 때만 계산을 허용한다 (ERP 데이터 반영 회귀)."""
    user = db.query(User).filter_by(email="owner@dayribbon.demo").one()
    settings = db.get(CompanyAnalysisSettings, user.company_id)
    if settings is None:
        settings = CompanyAnalysisSettings(company_id=user.company_id)
        db.add(settings)
    original_preferences = deepcopy(settings.data_preferences)
    settings.data_preferences = {
        "include_erp": True, "allow_generated_data": True, "erp_source": "external"
    }
    db.commit()

    provider = select_erp_provider(db, user)
    assert isinstance(provider, ExternalERPProvider)

    def capabilities_with(datasets):
        return {"company_id": 28, "generated_data": True, "datasets": datasets}

    # 실제 운영 ERP(기업 180005)와 동일한 coverage: receivables만 available, 나머지 partial/unsupported
    provider.capabilities_payload = capabilities_with({
        "receivables": {"area": "lending_receivables_payables", "status": "available"},
        "payables": {"area": "lending_receivables_payables", "status": "partial"},
        "orders": {"area": "orders", "status": "partial"},
        "order_lines": {"area": "orders", "status": "partial"},
        "deliveries": {"area": "orders", "status": "partial"},
        "cash_flow_events": {"area": "cash_flow", "status": "partial"},
    })
    provider.snapshot = {"snapshot_id": "s-1", "as_of_date": "2026-12-17"}

    # 완전한 계약(receivables available)인 채권 분석만 활성화된다
    assert provider.supports_analysis("liquidity_receivables") is True
    # partial 데이터셋에 의존하는 분석은 비활성 — 근사 매핑으로 계산하면 오인 유발
    assert provider.supports_analysis("orders") is False
    assert provider.supports_analysis("cash_flow") is False
    assert provider.supports_analysis("foreign_exposure") is False
    # 정의되지 않은 분석은 항상 비활성
    assert provider.supports_analysis("unknown_analysis") is False

    # receivables가 partial로 내려가면 채권 분석도 비활성화된다
    provider.capabilities_payload = capabilities_with({
        "receivables": {"area": "lending_receivables_payables", "status": "partial"},
    })
    assert provider.supports_analysis("liquidity_receivables") is False

    # orders 계열이 모두 available이면 주문 분석이 활성화된다
    provider.capabilities_payload = capabilities_with({
        "orders": {"area": "orders", "status": "available"},
        "order_lines": {"area": "orders", "status": "available"},
        "deliveries": {"area": "orders", "status": "available"},
    })
    assert provider.supports_analysis("orders") is True
    # deliveries가 partial이면 비활성 (부분 출고 추적 없이 매출 집계 시 왜곡)
    provider.capabilities_payload["datasets"]["deliveries"]["status"] = "partial"
    assert provider.supports_analysis("orders") is False

    settings.data_preferences = original_preferences
    db.commit()
