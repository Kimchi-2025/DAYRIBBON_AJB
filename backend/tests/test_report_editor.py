import pytest

from app.services.report_editor import _build_registries, _financial_period, validate_report
from app.services.executive_analysis import _archive_context_snapshot


def test_report_editor_validates_registry_and_strategy_issue_references():
    context = {
        "evidence_registry": [{"id": "e1"}],
        "chart_registry": [{"id": "chart:revenue"}],
        "table_registry": [{"id": "table:kpi"}],
        "kpi_registry": {"items": [{"id": "kpi:revenue"}]},
        "analysis_result": {"analysis": {"key_issues": [{"issue_id": "I1"}],
                         "strategies": [{"strategy_id": "S1"}]}}
    }
    payload = {
        "report_title": "월간 보고서",
        "executive_summary": {"headline": "상황 요약", "key_messages": [], "selected_kpi_refs": ["kpi:revenue"],
            "priority_issue_ids": ["I1"], "key_risks": [], "growth_opportunities": [], "ceo_decisions": [], "evidence_ids": ["e1"]},
        "sections": [{"section_id": "finance", "title": "재무", "headline": "핵심", "short_commentary": "설명",
            "exhibits": [{"exhibit_type": "chart", "data_ref": "chart:revenue", "title": "매출", "commentary": "설명", "evidence_ids": ["e1"]}]}],
        "strategy_action_plan": [{"strategy_id": "S1", "issue_ids": ["I1"], "priority": "high", "actions": [],
            "department": "재무", "timing": "즉시", "effects": [], "constraints": [], "metrics": []}],
        "alternative_comparisons": [],
        "evidence_and_limits": {"key_evidence": [], "limitations": [], "additional_data": [], "inconsistencies": []}
    }
    validate_report(payload, context)
    payload["sections"][0]["exhibits"][0]["data_ref"] = "chart:missing"
    with pytest.raises(ValueError, match="invalid chart/table reference"):
        validate_report(payload, context)
import pytest

from app.services.report_editor import validate_report


def _context():
    return {
        "evidence_registry": [{"id": "evidence:cash"}],
        "chart_registry": [{"id": "chart:cash"}],
        "table_registry": [{"id": "table:kpi"}],
        "quantitative_registry": {"items": [{"id": "evidence:cash"}]},
        "kpi_registry": {"items": [{"id": "kpi:7:1"}]},
        "analysis_result": {"analysis": {
            "key_issues": [{"issue_id": "issue:liquidity"}],
            "strategies": [{"strategy_id": "strategy:cash"}],
        }},
    }


def _report():
    return {
        "report_title": "월간 경영 보고서",
        "executive_summary": {
            "headline": "유동성 확인이 필요합니다.", "key_messages": [],
            "selected_kpi_refs": ["kpi:7:1"], "priority_issue_ids": ["issue:liquidity"],
            "key_risks": [], "growth_opportunities": [], "ceo_decisions": [],
            "evidence_ids": ["evidence:cash"],
        },
        "sections": [{
            "section_id": "finance", "title": "재무", "headline": "현금 흐름",
            "short_commentary": "등록된 자료를 확인합니다.",
            "exhibits": [{"exhibit_type": "chart", "data_ref": "chart:cash",
                          "title": "현금 추이", "commentary": "자료 기준",
                          "evidence_ids": ["evidence:cash"]}],
        }],
        "strategy_action_plan": [{
            "strategy_id": "strategy:cash", "issue_ids": ["issue:liquidity"],
            "priority": "높음", "actions": [], "department": "재무",
            "timing": "즉시", "effects": [], "constraints": [], "metrics": [],
        }],
        "alternative_comparisons": [],
        "evidence_and_limits": {
            "key_evidence": [], "limitations": [], "additional_data": [], "inconsistencies": [],
        },
    }


def test_report_editor_validates_schema_and_registry_references():
    context = _context()
    assert validate_report(_report(), context)["report_title"] == "월간 경영 보고서"

    invalid = _report()
    invalid["sections"][0]["exhibits"][0]["data_ref"] = "chart:missing"
    with pytest.raises(ValueError, match="invalid chart/table reference"):
        validate_report(invalid, context)
    invalid = _report()
    invalid["executive_summary"]["selected_kpi_refs"] = ["kpi:missing"]
    with pytest.raises(ValueError, match="invalid KPI reference"):
        validate_report(invalid, context)


def test_registry_reuses_only_saved_series_and_assigns_stable_kpi_refs(tmp_path, monkeypatch):
    snapshot = {"evidence": {"financial": {
        "id": "evidence:financial", "period": {"from": "2026-11-01", "to": "2026-11-30"},
        "unit": "KRW", "source": "ERP", "value": {
            "trend": [{"month": "2026-10", "revenue": 90, "operating_profit": 8},
                      {"month": "2026-11", "revenue": 100, "operating_profit": 10}],
            "operating_profit_change_bridge": {"reconciles": True},
        },
    }, "finance_event_analysis": {
        "id": "evidence:finance", "source": "Finance", "value": {"events": [{
            "evidence_id": "finance-event:1", "event_id": 1, "title": "정책 발표",
            "event_type": "economic_policy", "event_date": "2026-11-01",
            "official_url": "https://example.test/source", "source_ids": ["source:1"],
        }]},
    }}}
    analysis = {"executive_summary": {"key_kpis": [{
        "name": "매출", "value": "100", "unit": "원", "status": "actual",
        "evidence_ids": ["evidence:financial"],
    }]}}
    snapshot["kpi_registry"] = [{"id": "revenue", "name": "매출", "target": 120, "unit": "원"}]
    evidence, quantitative, kpis, charts, tables, finance_sources = _build_registries(snapshot, analysis, 7)
    assert kpis[0]["id"] == "kpi:7:1"
    assert kpis[0]["definition"]["target"] == 120
    assert charts[0]["id"] == "chart:financial:financial.trend"
    assert charts[0]["data"] == snapshot["evidence"]["financial"]["value"]["trend"]
    assert tables[0]["data"] == snapshot["evidence"]["financial"]["value"]
    assert "finance-event:1" in {x["id"] for x in evidence}
    assert finance_sources[0]["source_urls"] == ["https://example.test/source"]
    assert _financial_period({}, snapshot, "2026-11")[1] is True
    assert _financial_period({}, snapshot, "2026-10")[1] is False

    monkeypatch.setattr("app.services.executive_analysis.CONTEXT_ARCHIVE_DIR", tmp_path)
    archived = _archive_context_snapshot(7, "abc123", '{"evidence":{}}')
    assert archived.read_text(encoding="utf-8") == '{"evidence":{}}'
    with pytest.raises(ValueError, match="different content"):
        _archive_context_snapshot(7, "abc123", '{"evidence":{"changed":true}}')
