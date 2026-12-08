from app.services.ai_analysis_context import build_ai_analysis_context


def test_ai_context_is_compact_and_preserves_evidence_status():
    company = {
        "company_id": 7,
        "company": {"name": "Example", "allow_external_ai": False},
        "settings": {"goals": {}, "risk_thresholds": {}, "data_preferences": {}},
        "kpi_registry": [{"id": "revenue"}],
    }
    summary = {
        "company_id": 7,
        "as_of": "2026-12-02", "erp_snapshot_as_of": "2026-12-02",
        "financial": {"status": "available", "value": {"revenue": 10},
                      "unit": "KRW", "source_categories": ["INTERNAL"],
                      "generated_data": False},
        "cash_flow": {}, "inventory": {"status": "unavailable", "value": None},
        "external_environment": {"status": "timeout", "selected_indicators": [], "news_analysis": {"status": "available", "events": [
            {"event_id": "evt-1", "event_date": "2026-11-30", "event_type": "news_event", "analysis": {"observed_facts": ["fact"], "expected_impacts": []}},
            {"event_id": "evt-future", "event_date": "2026-12-03", "event_type": "news_event"},
        ]}},
        "_grouped": {"private_raw_rows": [{"secret": "not included"}]},
    }
    result = build_ai_analysis_context(company, summary, finance_available=False)
    assert result["contract_version"] == "7-5-A.2"
    assert result["external_ai_allowed"] is False
    assert result["evidence"]["financial"]["value"] == {"revenue": 10}
    assert result["evidence"]["inventory"]["value"] is None
    assert result["evidence"]["external_environment"]["status"] == "unavailable"
    events = result["evidence"]["finance_event_analysis"]["value"]["events"]
    assert [x["event_id"] for x in events] == ["evt-1"]
    assert events[0]["evidence_id"] == "finance_event:evt-1"
    assert "_grouped" not in result
    assert "secret" not in str(result)
