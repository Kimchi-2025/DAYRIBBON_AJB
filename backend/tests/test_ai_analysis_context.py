import json

from app.services.ai_analysis_context import (
    FINANCE_EVENT_BUDGET_BYTES, _select_finance_events, build_ai_analysis_context,
)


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
    assert result["contract_version"] == "7-5-A.4"
    assert result["evidence"]["detected_risks"]["status"] == "unavailable"
    assert result["external_ai_allowed"] is False
    assert result["evidence"]["financial"]["value"] == {"revenue": 10}
    assert result["evidence"]["inventory"]["value"] is None
    assert result["evidence"]["external_environment"]["status"] == "unavailable"
    value = result["evidence"]["finance_event_analysis"]["value"]
    events = value["events"]
    assert value["candidate_count"] == 1 and value["count"] == 1
    assert [x["event_id"] for x in events] == ["evt-1"]
    assert events[0]["evidence_id"] == "finance_event:evt-1"
    assert "_grouped" not in result
    assert "secret" not in str(result)


def _event(event_id, event_date="2026-11-20", event_type="news_event",
           entities=None, impacts=None, industries=None, title="제목"):
    return {
        "event_id": event_id, "event_type": event_type, "title": title,
        "event_date": event_date, "event_date_basis": "representative_article_publication_proxy",
        "input_hash": "h", "metadata_hash": "m", "status": "completed",
        "representative_article": {"source_id": "s1", "title": "대표기사",
                                   "snippet": "기사 원문 스니펫", "url": "u"},
        "source_details": [{"source_id": "s1", "snippet": "기사 원문 스니펫"}],
        "source_ids": ["s1"], "source_periods": ["2026-11-20/2026-11-26"],
        "analysis": {"observed_facts": [{"statement": "요약 사실"}],
                     "entities": entities or [],
                     "industry_ids": industries or [],
                     "expected_impacts": impacts or []},
    }


def test_finance_event_selection_dedup_slim_and_budget():
    company = {
        "company_id": 1,
        "company": {"products": ["HBM"], "key_customers": ["삼성전자"],
                    "raw_materials": [], "interest_areas": [], "risk_concerns": []},
        "template": {"analysis_areas": ["semiconductor_supply_chain"]},
    }
    relevant = _event("a", entities=[{"name": "삼성전자"}],
                      impacts=[{"industry_impacts": [{"industry_id": "semiconductor_supply_chain",
                                                     "relationship": "direct"}]}])
    duplicate = dict(relevant)
    future = _event("future", event_date="2027-01-01")
    unrelated = _event("b", industries=["aviation"])
    policy = _event("c", event_type="official_document", industries=["common_economy_policy"])
    events = [unrelated, relevant, duplicate, future, policy]
    selected, candidates, dropped, used = _select_finance_events(events, company, "2026-12-18")
    assert candidates == 3
    ids = [row["event_id"] for row in selected]
    assert ids == ["a", "c", "b"]
    assert dropped == 0 and used > 0
    first = selected[0]
    assert first["company_relevance"]["tier"] == 0
    assert selected[1]["company_relevance"]["tier"] == 1
    assert "기사 원문 스니펫" not in json.dumps(first, ensure_ascii=False)
    assert "input_hash" not in first and "source_details" not in first
    assert first["representative_source"]["title"] == "대표기사"

    # 대량 입력은 고정 개수가 아니라 바이트 예산으로 제한하고 관련 사건을 우선 유지한다.
    bulk = [_event(f"n{i}", title="일반 뉴스") for i in range(300)] + [relevant]
    selected, candidates, dropped, used = _select_finance_events(bulk, company, "2026-12-18")
    assert candidates == 301 and dropped > 0
    assert used <= FINANCE_EVENT_BUDGET_BYTES
    assert selected[0]["event_id"] == "a"
