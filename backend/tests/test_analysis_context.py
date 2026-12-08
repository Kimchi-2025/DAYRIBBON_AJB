from app.models import AnalysisJob, Company, CompanyAnalysisSettings
from app.services.analysis_context import (
    DemoERPProvider, build_analysis_context, calculation_metadata,
    resolve_template, value_metadata,
)


def test_hanbit_context_templates_and_provenance(db):
    context = build_analysis_context(db, 1)
    assert context["company_id"] == 1
    assert context["company"]["products"][0] == "파워 반도체 패키지"
    assert context["template"]["id"] == "SEMICONDUCTOR_MANUFACTURING"
    assert context["settings"]["goals"]["monthly_revenue"]["value"] == 10_000_000_000
    assert context["settings"]["risk_thresholds"]["max_material_shortage_items"]["value"] == 0
    registry = {item["id"]: item for item in context["kpi_registry"]}
    assert registry["revenue"]["calculation_ref"] == "financial_report.revenue"
    assert registry["revenue"]["target"]["value"] == 10_000_000_000
    assert {"name", "definition", "unit", "source", "period", "frequency", "direction", "area", "scope", "warning_threshold"} <= registry["revenue"].keys()
    assert registry["cash_flow"]["source"] == "MIXED"
    assert registry["production_attainment"]["scope"] == "manufacturing"
    assert "material_shortage" in registry
    internal = next(x for x in context["data_sources"] if x["source"] == "INTERNAL" and x["area"] == "월별 재무")
    finance = next(x for x in context["data_sources"] if x["provider"] == "Finance API proxy")
    erp = next(x for x in context["data_sources"] if x["source"] == "ERP")
    assert internal["generated_data"] is True and internal["status"] == "available"
    assert finance["status"] == "not_queried" and finance["generated_data"] is None
    assert erp["status"] == "not_connected" and erp["generated_data"] is None
    calculated = calculation_metadata([internal], "매출", "월별 합계", unit="KRW")
    assert calculated["generated_data"] is True and calculated["observation_type"] == "calculated"
    assert value_metadata(0, internal)["status"] == "available"
    assert value_metadata(None, internal)["status"] == "missing"
    demo_erp = DemoERPProvider({"orders": [{"order_id": "demo-1"}]}).fetch("orders", 1)
    assert demo_erp["metadata"]["source"] == "ERP"
    assert demo_erp["metadata"]["generated_data"] is True
    assert demo_erp["records"][0]["order_id"] == "demo-1"
    assert resolve_template("자동차 부품 제조업") == "MANUFACTURING"
    assert resolve_template("서비스업") == "GENERAL"


def test_context_settings_are_active_company_scoped_and_do_not_trigger_analysis(client, db, owner_headers):
    other = Company(name="다른 기업", industry="서비스업")
    db.add(other)
    db.commit()
    before = db.query(AnalysisJob).count()

    response = client.get("/api/company/analysis-context?company_id=999", headers=owner_headers)
    assert response.status_code == 200
    assert response.json()["company_id"] == 1

    saved = client.put("/api/company/analysis-settings", headers=owner_headers, json={
        "company_id": other.id,
        "goals": {"monthly_revenue": 12_000_000_000},
        "risk_thresholds": {"max_customer_concentration": 25},
        "data_preferences": {"include_erp": True},
    })
    assert saved.status_code == 200, saved.text
    assert saved.json()["company_id"] == 1
    assert saved.json()["settings"]["goals"]["monthly_revenue"]["value"] == 12_000_000_000
    assert saved.json()["settings"]["goals"]["operating_margin"]["value"] == 9
    assert db.get(CompanyAnalysisSettings, 1) is not None
    assert db.get(CompanyAnalysisSettings, other.id) is None
    assert db.query(AnalysisJob).count() == before

    cleared = client.put("/api/company/analysis-settings", headers=owner_headers, json={
        "goals": {"operating_margin": None},
    })
    assert cleared.status_code == 200
    assert cleared.json()["settings"]["goals"]["operating_margin"]["status"] == "not_set"


def test_analysis_settings_reject_unknown_values_and_viewer_cannot_write(client, viewer_headers, owner_headers):
    invalid = client.put("/api/company/analysis-settings", headers=owner_headers,
                         json={"goals": {"made_up_goal": 1}})
    assert invalid.status_code == 422
    denied = client.put("/api/company/analysis-settings", headers=viewer_headers,
                        json={"goals": {"monthly_revenue": 1}})
    assert denied.status_code == 403
