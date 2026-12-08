"""시연 원천 관계를 생성기와 독립적으로 확인한다."""
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "demo_data" / "hanbit_semiconductor" / "v4"


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf8"))


def test_bom_exposure_and_order_scope():
    procurement, sales = load("procurement.json"), load("sales.json")
    production, foreign = load("production.json"), load("foreign_exposure.json")
    bom = {(x["product_id"], x["material_id"]): Decimal(str(x["usage_per_1000_products"])) for x in procurement["bom"]}
    plans = {x["plan_id"]: x for x in production["production_plans"]}
    for row in procurement["production_material_requirements"]:
        plan = plans[row["plan_id"]]
        expected = Decimal(plan["planned_qty"]) * bom[(row["product_id"], row["material_id"])] / 1000
        assert Decimal(str(row["required_qty"])) == expected
    orders = {row["order_id"]: row for row in sales["orders"]}
    exposure = foreign["foreign_exposures"][0]
    order = orders[exposure["source_order_id"]]
    assert (exposure["customer_id"], exposure["contract_currency"], exposure["amount_contract_currency"]) == (order["customer_id"], order["currency"], order["total_amount"])
    assert exposure["applied_fx_rate"] is None and exposure["valuation_krw"] is None
    for order in orders.values():
        if order.get("confirmation_date"):
            assert order["order_date"] <= order["confirmation_date"]
        if order["order_id"].startswith("SO-FUT") and order["order_date"] > "2026-12-02":
            assert not order["confirmed"] and order["confirmation_date"] is None
    backlog = sum(row["remaining_qty"] * row["unit_price"] for row in sales["order_lines"]
                  if (order := orders[row["order_id"]])["confirmed"]
                  and order.get("confirmation_date", "9999") <= "2026-12-02"
                  and row["currency"] == "KRW")
    assert backlog == 4_293_980_000


def test_cash_events_match_their_document_once():
    f, other = load("finance.json"), load("people_capex.json")
    sources = {"receivable": {x["invoice_id"]: x["remaining_amount"] for x in f["receivables"]},
               "payable": {x["bill_id"]: x["remaining_amount"] for x in f["payables"]},
               "debt_schedule": {x["schedule_id"]: x["principal_due"] for x in f["debt_schedules"]},
               "debt_schedule_interest": {x["schedule_id"]: x["interest_due"] for x in f["debt_schedules"]},
               "capex_plan": {x["capex_id"]: x["amount_krw"] for x in other["capex_plans"]}}
    seen = defaultdict(int)
    for event in f["cash_flow_events"]:
        kind, key = event["source_type"], event["source_id"]
        if kind in sources:
            assert sources[kind][key] == event["amount_krw"]
            seen[(kind, key)] += 1
    for kind, values in sources.items():
        for key in values:
            assert seen[(kind, key)] == 1


def test_reserved_demand_is_counted_once():
    procurement = load("procurement.json")
    for inventory in procurement["inventory"]:
        rows = [r for r in procurement["production_material_requirements"] if r["material_id"] == inventory["material_id"]]
        demand = sum(Decimal(str(r["required_qty"])) for r in rows)
        reserved = sum(Decimal(str(r["reserved_qty"])) for r in rows)
        assert reserved == Decimal(str(inventory["reserved_qty"]))
        assert all(0 <= r["reserved_qty"] <= r["required_qty"] and r["work_order_id"] for r in rows)
        assert Decimal(str(inventory["on_hand_qty"])) - demand == Decimal(str(inventory["available_qty"])) - (demand - reserved)
