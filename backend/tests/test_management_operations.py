import json
from pathlib import Path

from app.services.management_operations import inventory_analysis, production_analysis, foreign_exposure_analysis


def _data():
    root = Path(__file__).resolve().parents[2] / "demo_data" / "hanbit_semiconductor" / "v4"
    data = {}
    for name in ("procurement.json", "production.json", "sales.json", "foreign_exposure.json"):
        data.update(json.loads((root / name).read_text(encoding="utf8")))
    return data


def test_v4_inventory_and_production():
    data = _data()
    inventory = {r["material_id"]: r for r in inventory_analysis(data, "2026-12-02")}
    copper = inventory["M02"]
    assert copper["reserved_qty"] == 460
    assert copper["scenarios"]["all_planned"]["first_shortage"] == {"date": "2026-12-28", "shortage_qty": 33.0}
    basis = copper["scenarios"]["all_planned"]["purchase_basis"]
    assert basis == {"first_shortage_qty": 33.0, "maximum_shortage_qty": 679.5,
                     "safety_stock_top_up_qty": 759.5, "unrounded_purchase_qty": 679.5,
                     "pack_size": 1.0, "rounded_purchase_qty": 680.0, "includes_safety_stock": False}
    assert copper["scenarios"]["confirmed"]["first_shortage"] is None
    assert any(r["receipt_id"] == "GRN-FUT-CU" for r in copper["expected_receipts"])
    assert any(r["required_qty"] == 1.0 for r in data["production_material_requirements"])
    assert inventory["M01"]["historical_inventory_quality"] == "error"
    assert "음수 기초재고: 과거 재고 회전율 등 산출에 사용하지 않음" in inventory["M01"]["historical_inventory_restrictions"]
    production = production_analysis(data, "2026-12-02")
    p1 = next(p for p in production["products"] if p["product_id"] == "P01")
    assert p1["produced_qty"] == 41788 and p1["planned_qty"] == 45546
    assert abs(p1["yield_percent"] - 41418 / 41788 * 100) < 1e-8
    assert abs(production["equipment_utilization_percent"] - 2691 / 3168 * 100) < 1e-8
    assert production["oee"] is None


def test_v4_foreign_contract_status_and_missing_data():
    data = _data()
    exposure = foreign_exposure_analysis(data, "2026-12-02")
    usd = exposure["currencies"][0]
    assert usd["currency"] == "USD"
    assert usd["planned_receivable"] == 1425500
    assert usd["confirmed_payable"] == 280000
    assert usd["hedged_net"] is None
    assert all(row["within_13_weeks"] for row in exposure["settlements"])
    assert foreign_exposure_analysis({}, "2026-12-02") is None


def test_summary_source_status_and_policy(client, db, owner_headers):
    from app.models import CompanyAnalysisSettings
    saved = client.put("/api/company/analysis-settings", headers=owner_headers, json={"data_preferences": {"include_internal": True, "include_erp": True, "allow_generated_data": True}})
    assert saved.status_code == 200
    response = client.get("/api/management-analysis/summary?as_of=2026-12-02", headers=owner_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["cash_flow"]["base"]["debt_schedules"][0]["schedule_id"] == "DEBT-2027-02-001"
    assert any(x["invoice_id"] == "AR-D01" for x in body["cash_flow"]["base"]["receivable_schedule"])
    assert any(x["bill_id"] == "AP-D01" for x in body["cash_flow"]["base"]["payable_schedule"])
    for name in ("inventory", "production", "foreign_exposure"):
        assert body[name]["status"] == "partial", body[name]
        assert body[name]["generated_data"] is True
        assert body[name]["source"] == "ERP"
    client.put("/api/company/analysis-settings", headers=owner_headers, json={"data_preferences": {"include_erp": False}})
    response = client.get("/api/management-analysis/summary?as_of=2026-12-02", headers=owner_headers)
    assert response.status_code == 200
    assert response.json()["inventory"]["status"] == "unavailable"
    assert response.json()["financial"]["value"] is not None
    db.expire_all()
    settings = db.get(CompanyAnalysisSettings, 1)
    settings.data_preferences = {}
    db.commit()
