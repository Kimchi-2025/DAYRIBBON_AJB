from copy import deepcopy

from app.models import CompanyAnalysisSettings, User
from app.services.erp_demo_provider import VersionedDemoERPProvider
from app.services.erp_provider_factory import select_erp_provider
from app.services.external_erp_provider import ExternalERPProvider


def test_external_provider_maps_company_pins_snapshot_and_excludes_partial(db):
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
