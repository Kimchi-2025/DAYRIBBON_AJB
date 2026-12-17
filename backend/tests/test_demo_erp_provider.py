import json

import pytest
from fastapi import HTTPException
from app.models import Company, CompanyAnalysisSettings, Membership, User
from app import config
from app.services.erp_demo_provider import VersionedDemoERPProvider


def test_versioned_demo_package_provenance_and_filters(client, db, owner_headers, monkeypatch):
    provider = VersionedDemoERPProvider()
    user = db.query(User).filter_by(email="owner@dayribbon.demo").one()
    # 실행 순서 무관 격리 — 다른 테스트 파일이 남긴 data_preferences를 초기화하고 시작한다.
    prior = db.get(CompanyAnalysisSettings, 1)
    if prior:
        prior.data_preferences = {}
        db.commit()
    with pytest.raises(HTTPException):
        provider.fetch("orders", db, user)
    settings = db.get(CompanyAnalysisSettings, 1) or CompanyAnalysisSettings(company_id=1)
    db.add(settings)
    settings.data_preferences = {"include_erp": True, "allow_generated_data": True}
    db.commit()
    with pytest.raises(HTTPException):
        provider.fetch("orders", db, 1)
    other = Company(name="다른 기업", industry="서비스업")
    db.add(other)
    db.flush()
    other_user = User(email="erp-other@example.test", name="other", password_hash="x", company_id=other.id, is_active=True)
    db.add(other_user)
    db.flush()
    db.add(Membership(user_id=other_user.id, company_id=other.id, role="OWNER"))
    db.commit()
    with pytest.raises(HTTPException) as denied:
        provider.fetch("orders", db, other_user)
    assert denied.value.status_code == 404
    monkeypatch.setattr(config, "IS_PROD", True)
    monkeypatch.setattr(config, "ERP_DEMO_ENABLED", False)
    with pytest.raises(HTTPException):
        provider.fetch("orders", db, user)
    monkeypatch.setattr(config, "ERP_DEMO_ENABLED", True)
    payload = provider.fetch("orders", db, user, start_date="2027-01-01", end_date="2027-03-01", limit=5)
    assert payload["metadata"]["source"] == "ERP"
    assert payload["metadata"]["provider"] == "demo_erp"
    assert payload["metadata"]["generated_data"] is True
    assert payload["metadata"]["company_id"] == 1
    assert len(payload["records"]) <= 5
    assert payload["pagination"]["total_filtered"] >= len(payload["records"])
    dated_orders = [r for r in payload["records"] if "order_date" in r]
    assert all(record["order_date"] >= "2027-01-01" for record in dated_orders)


def test_demo_erp_route_requires_active_demo_company_settings(client, db, owner_headers):
    settings = db.get(CompanyAnalysisSettings, 1)
    if settings:
        settings.data_preferences = {}
        db.commit()
    denied = client.get("/api/erp/demo/cash_flow", headers=owner_headers)
    assert denied.status_code == 403

    unavailable_context = client.get("/api/company/analysis-context", headers=owner_headers)
    assert unavailable_context.status_code == 200
    unavailable_erp = [row for row in unavailable_context.json()["data_sources"] if row["source"] == "ERP"]
    assert unavailable_erp and all(row["status"] != "available" for row in unavailable_erp)

    settings = db.get(CompanyAnalysisSettings, 1)
    if settings is None:
        settings = CompanyAnalysisSettings(company_id=1)
        db.add(settings)
    settings.data_preferences = {"include_erp": True, "allow_generated_data": True}
    db.commit()

    allowed = client.get("/api/erp/demo/cash_flow?limit=2", headers=owner_headers)
    assert allowed.status_code == 200, allowed.text
    payload = allowed.json()
    assert payload["metadata"]["generated_data"] is True
    assert len(payload["records"]) == 2
    assert payload["metadata"]["company_id"] == 1
    analysis = client.get("/api/management-analysis/summary", headers=owner_headers)
    assert analysis.status_code == 200, analysis.text
    assert analysis.json()["cash_flow"]["base"]["value"]["minimum_balance"] == -71_791_563
    assert analysis.json()["cash_flow"]["base"]["status"] == "partial"
    assert analysis.json()["order_backlog"]["value"]["KRW"] == pytest.approx(10_039_708_465.896328)
    assert client.get("/api/erp/demo/unknown", headers=owner_headers).status_code == 404
    context = client.get("/api/company/analysis-context", headers=owner_headers)
    assert context.status_code == 200
    erp_sources = [row for row in context.json()["data_sources"] if row["source"] == "ERP"]
    assert erp_sources and all(row["status"] == "available" for row in erp_sources)
    saved = client.put("/api/company/analysis-settings", headers=owner_headers, json={"goals": {"monthly_revenue": 0}})
    assert saved.status_code == 200
    assert saved.json()["settings"]["goals"]["monthly_revenue"]["value"] == 0
    db.expire_all()
    settings = db.get(CompanyAnalysisSettings, 1)
    settings.goals = {}
    settings.data_preferences = {}
    db.commit()

    unauthenticated = client.get("/api/erp/demo/cash_flow")
    assert unauthenticated.status_code == 401


def test_demo_package_manifest_counts_match_files():
    from app.services.erp_demo_provider import PACKAGE_DIR

    manifest = json.loads((PACKAGE_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["demo_mode_only"] is True
    for dataset in manifest["datasets"]:
        rows = json.loads((PACKAGE_DIR / dataset["file"]).read_text(encoding="utf-8"))[dataset["records_key"]]
        assert len(rows) == dataset["record_count"]
        assert dataset["source"] == "ERP"
        assert dataset["provider"] == "demo_erp"
        assert dataset["generated_data"] is True
