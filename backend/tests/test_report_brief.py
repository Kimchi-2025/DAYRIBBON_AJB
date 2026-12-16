from app.services.report_service import _brief_from_summary, _cash_view


def _summary():
    return {
        "as_of": "2026-12-18", "erp_snapshot_as_of": "2026-12-17",
        "erp_source": {"status": "available"},
        "detected_risks": [
            {"related_type": "risk:erp:cash", "severity": "위험", "category": "cash",
             "subject": "현금 부족", "expected_date": "2027-02-26",
             "scenario": "기본 시나리오", "scenario_key": "base", "evidence": "x", "screen": "s"}],
        "financial": {"status": "available", "as_of": "2026-12-18",
                      "value": {"revenue": 100, "operating_profit": 10, "operating_margin_percent": 10.0,
                                "trend": [{"month": "2026-10", "revenue": 90, "operating_profit": 8,
                                           "operating_margin_percent": 8.9},
                                          {"month": "2026-11", "revenue": 100, "operating_profit": 10,
                                           "operating_margin_percent": 10.0}],
                                "internal_only_field": "제외되어야 함"}},
        "sales": {"status": "partial",
                  "value": {"monthly_confirmed": [{"month": "2026-11", "currency": "KRW", "amount": 50}],
                            "customer_backlog": [{"customer_id": "C1", "customer_name": "고객A",
                                                  "currency": "KRW", "amount": 30}],
                            "delivery_on_time": {"percent": 95.0}}},
        "inventory": {"status": "partial", "period": {"from": "2026-12-18", "to": "2027-03-18"},
                      "value": [{"material_id": "M02", "material_name": "자재M02", "unit": "kg",
                                 "available_qty": 10, "safety_stock_qty": 20, "safety_shortage_qty": 10,
                                 "lead_days": 30,
                                 "scenarios": {
                                     "confirmed": {"first_shortage": {"date": "2027-01-01", "shortage_qty": 67.15},
                                                    "maximum_shortage_qty": 202.925,
                                                    "purchase_required_qty": 210,
                                                    "trajectory": [{"large": "payload"}]},
                                     "all_planned": {"first_shortage": {"date": "2027-01-01", "shortage_qty": 70}}}},
                                {"material_id": "M03", "material_name": "자재M03", "unit": "kg",
                                 "available_qty": 5, "safety_stock_qty": 5, "scenarios": {}}]},
        "production": {"status": "partial",
                       "value": {"latest_completed_month": "2026-11",
                                 "monthly": [{"month": "2026-11", "planned_qty": 100, "produced_qty": 95,
                                              "attainment_percent": 95.0, "defect_percent": 1.0}],
                                 "material_shortage_risks": []}},
        "liquidity": {"status": "partial",
                      "value": {"receivables": {"totals": [{"currency": "KRW", "status": "overdue", "amount": 1000}]},
                                "payables": {"totals": [{"currency": "KRW", "status": "overdue", "amount": 3}]},
                                "items": [{"raw": "row"}]}},
        "cash_flow": {
            "confirmed": {"status": "partial", "period": {"from": "2026-12-18", "to": "2027-03-18"},
                          "value": {"daily": [{"date": "2026-12-18", "balance": 0}],
                                    "weekly": [{"date": "2026-12-24", "balance": -5}],
                                    "weekly_flows": [{"week_start": "2026-12-19", "inflow": 1, "outflow": 6, "net": -5}],
                                    "minimum_balance": -100, "first_cash_shortage": "2027-02-26",
                                    "first_below_minimum": "2027-01-15", "required_liquidity": 200}},
            "base": {"status": "partial",
                     "value": {"weekly": [{"date": "2026-12-24", "balance": -7}],
                               "weekly_flows": [], "minimum_balance": -120,
                               "first_cash_shortage": "2027-02-20", "required_liquidity": 220}},
            "investment": {"status": "unavailable", "value": None}},
        "external_environment": {
            "status": "available",
            "related_indicators": [{"id": "usdkrw", "name": "원/달러", "value": 1400, "unit": "KRW",
                                     "observation_date": "2026-12-17", "status": "available"}],
            "exchange_rates": [{"id": "usdkrw", "value": 1400}],
            "news_analysis": {"status": "available", "period": {"from": "2026-11-20", "to": "2026-12-18"},
                              "events": [
                                  {"event_id": "e1", "title": "반도체 사건", "event_date": "2026-12-01",
                                   "representative_article": {"title": "기사", "source": "s", "url": "https://a/1",
                                                              "snippet": "원문 스니펫"},
                                   "analysis": {"expected_impacts": [{"classification": "risk"}],
                                                "industry_ids": ["semiconductor_supply_chain"]}},
                                  {"event_id": "e1", "title": "중복 사건", "event_date": "2026-12-01"},
                                  {"event_id": "e2", "title": "미래 사건", "event_date": "2027-01-01"}]}},
    }


def _context():
    return {"company": {"interest_areas": "반도체"}, "template": {"analysis_areas": []},
            "settings": {"goals": {"minimum_operating_cash": {"value": 500}}}}


def test_brief_extracts_compressed_management_view():
    brief = _brief_from_summary(_summary(), _context())
    assert brief["as_of"] == "2026-12-18"
    assert brief["erp_snapshot_as_of"] == "2026-12-17"
    assert brief["minimum_operating_cash"] == 500
    assert brief["detected_risks"][0]["subject"] == "현금 부족"
    assert brief["financial"]["value"]["trend"][1]["month"] == "2026-11"
    assert "internal_only_field" not in brief["financial"]["value"]
    base = brief["cash_flow"]["base"]
    assert base["minimum_balance"] == -120 and base["first_cash_shortage"] == "2027-02-20"
    assert base["weekly_balance"] == [{"date": "2026-12-24", "balance": -7}]
    assert brief["cash_flow"]["investment"]["status"] == "unavailable"
    m02 = brief["inventory"]["materials"][0]
    assert m02["confirmed"]["first_shortage_date"] == "2027-01-01"
    assert m02["confirmed"]["first_shortage_qty"] == 67.15
    assert m02["all_planned"]["first_shortage_qty"] == 70
    assert "trajectory" not in str(m02)
    assert brief["liquidity"]["value"]["receivables"][0]["amount"] == 1000
    assert brief["sales"]["value"]["delivery_on_time"]["percent"] == 95.0


def test_brief_selects_finance_events_without_snippets():
    brief = _brief_from_summary(_summary(), _context())
    fe = brief["external"]["finance_events"]
    assert fe["candidate_count"] == 1  # 중복 event_id·미래 사건 제외
    assert fe["selected_count"] == 1
    event = fe["events"][0]
    assert event["event_id"] == "e1"
    assert event["representative_source"]["url"] == "https://a/1"
    assert "snippet" not in event["representative_source"]
    indicators = brief["external"]["indicators"]
    assert indicators[0]["id"] == "usdkrw" and indicators[0]["observation_date"] == "2026-12-17"


def test_brief_tolerates_missing_sections():
    brief = _brief_from_summary({"as_of": "2026-12-18"}, _context())
    assert brief["detected_risks"] == []
    assert brief["cash_flow"]["base"]["minimum_balance"] is None
    assert brief["inventory"]["materials"] == []
    assert brief["external"]["finance_events"]["events"] == []


def test_cash_view_handles_absent_value():
    assert _cash_view(None)["weekly_balance"] is None
