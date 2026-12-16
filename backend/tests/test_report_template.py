"""고정 템플릿 월간 보고서 — 저장 AI 분석만 재사용하고 LLM을 호출하지 않는다."""
import pytest

from app.services.report_editor import build_template_report, validate_report


def _context():
    return {
        "company": {"name": "테스트기업"},
        "report_period": "2026-11",
        "period_alignment": "verified",
        "contract_version": "7-5-A.2",
        "data_limitations": ["스냅샷 컨텍스트 제한 사항"],
        "provenance": {"source_context_as_of": "2026-12-02"},
        "analysis_result": {
            "id": 46,
            "as_of": "2026-12-02",
            "analysis": {
                "executive_summary": {
                    "current_situation": "11월 매출이 감소했고 현금 부족이 예상됩니다. 추가 상황 설명입니다.",
                    "key_kpis": [],
                    "decisions_for_ceo": ["자금 조달 검토"],
                    "priority_issue_ids": ["ISS-1"],
                    "evidence_ids": ["ev:1"],
                },
                "key_issues": [{"issue_id": "ISS-1", "title": "현금 부족"}],
                "outlook": [
                    {"type": "risk", "title": "매출채권 회수 지연"},
                    {"type": "risk", "title": "자재 부족 가능성"},
                    {"type": "opportunity", "title": "신규 고객 수주 기회"},
                ],
                "domain_diagnostics": [
                    {"domain": "재무 성과", "finding": "매출 감소세가 확인된다.", "evidence_ids": ["ev:2"]},
                    {"domain": "현금흐름 및 유동성", "finding": "운영자금 부족이 전망된다.", "evidence_ids": ["ev:3"]},
                ],
                "strategies": [{
                    "strategy_id": "S1", "issue_ids": ["ISS-1"], "priority": "high",
                    "actions": ["채권 회수 강화"], "department": "재무", "timing": "즉시",
                    "effects": ["유동성 개선"], "costs_constraints": ["인력 투입"], "metrics": ["현금 잔액"],
                }],
                "strategy_alternatives": [{
                    "decision": "자금 조달", "alternatives": ["단기차입"], "comparison": ["비용 비교"],
                    "recommendation": "단기차입", "conditions": ["금리 조건"], "evidence_ids": ["ev:4"],
                }],
                "evidence_and_limits": {"key_evidence": ["ev:1"], "limitations": ["분석 한계"],
                                        "additional_data": [], "inconsistencies": []},
            },
        },
        "chart_registry": [
            {"id": "chart:financial:financial.trend", "name": "financial.trend",
             "evidence_id": "financial:1", "data": [{"month": "2026-10", "revenue": 100}]},
            {"id": "chart:sales:sales.monthly_confirmed", "name": "sales.monthly_confirmed",
             "evidence_id": "sales:1", "data": [{"month": "2026-11", "orders": 5}]},
            {"id": "chart:sales:sales.backlog_trend", "name": "sales.backlog_trend",
             "evidence_id": "sales:1", "data": [{"month": "2026-11", "backlog": 3}]},
        ],
        "table_registry": [
            {"id": "table:financial", "name": "financial", "evidence_id": "financial:1",
             "data": {"trend": []}},
            {"id": "table:detected_risks", "name": "detected_risks", "evidence_id": "detected_risks:1",
             "data": [{"severity": "high", "subject": "현금 부족", "expected_date": "2027-02-26",
                       "scenario": "확정"}]},
            {"id": "table:cash_flow", "name": "cash_flow", "evidence_id": "cash_flow:1",
             "data": {"scenarios": {}}},
        ],
        "kpi_registry": {"items": [{"id": "kpi:46:1", "name": "매출", "value": "1억"}]},
        "evidence_registry": [{"id": "ev:1", "name": "financial", "digest": "a"},
                              {"id": "financial:1", "name": "financial", "digest": "a"},
                              {"id": "detected_risks:1", "name": "detected_risks", "digest": "b"},
                              {"id": "sales:1", "name": "sales", "digest": "c"},
                              {"id": "cash_flow:1", "name": "cash_flow", "digest": "d"},
                              {"id": "ev:2", "name": "x", "digest": "e"},
                              {"id": "ev:3", "name": "x", "digest": "f"},
                              {"id": "ev:4", "name": "x", "digest": "g"}],
    }


def test_fixed_section_order():
    report = build_template_report(_context())
    assert [s["section_id"] for s in report["sections"]] == [
        "financial", "sales", "supply", "production", "cash", "external"]


def test_exhibits_reference_valid_registry():
    ctx = _context()
    report = build_template_report(ctx)
    chart_ids = {c["id"] for c in ctx["chart_registry"]}
    table_ids = {t["id"] for t in ctx["table_registry"]}
    financial = next(s for s in report["sections"] if s["section_id"] == "financial")
    refs = {e["data_ref"] for e in financial["exhibits"]}
    assert refs <= chart_ids | table_ids
    assert "table:detected_risks" in refs  # 위험 표가 첫 섹션에 노출


def test_executive_summary_from_stored_analysis():
    report = build_template_report(_context())
    summary = report["executive_summary"]
    assert "11월 매출이 감소" in summary["headline"]
    assert summary["selected_kpi_refs"] == ["kpi:46:1"]
    assert "자금 조달 검토" in summary["ceo_decisions"]
    assert any("현금 부족" in r for r in summary["key_risks"])
    assert any("[high]" in r for r in summary["key_risks"])  # detected_risks 반영
    assert "신규 고객 수주 기회" in summary["growth_opportunities"]


def test_missing_data_sections_not_fabricated():
    report = build_template_report(_context())
    supply = next(s for s in report["sections"] if s["section_id"] == "supply")
    assert supply["exhibits"] == []
    assert "없습니다" in supply["short_commentary"]


def test_strategies_and_limits_passed_through():
    report = build_template_report(_context())
    assert report["strategy_action_plan"][0]["strategy_id"] == "S1"
    assert report["strategy_action_plan"][0]["issue_ids"] == ["ISS-1"]
    assert report["alternative_comparisons"][0]["decision"] == "자금 조달"
    assert "스냅샷 컨텍스트 제한 사항" in report["evidence_and_limits"]["limitations"]
    assert "분석 한계" in report["evidence_and_limits"]["limitations"]


def test_ai_chart_selection_validated_and_merged():
    ctx = _context()
    ctx["analysis_result"]["analysis"]["report_chart_selections"] = [
        {"evidence": "sales", "chart": "sales.backlog_trend", "reason": "수주잔고 급감"},
        {"evidence": "sales", "chart": "sales.backlog_trend", "reason": "중복 선택"},
        {"evidence": "no_such", "chart": "", "reason": "무효한 evidence"},
    ]
    report = build_template_report(ctx)
    sales = next(s for s in report["sections"] if s["section_id"] == "sales")
    refs = [e["data_ref"] for e in sales["exhibits"]]
    assert len(refs) == len(set(refs))  # 중복 그래프 없음
    selected = [e for e in sales["exhibits"] if e["title"].startswith("AI 선정")]
    assert len(selected) == 1
    assert selected[0]["data_ref"] == "chart:sales:sales.backlog_trend"
    assert selected[0]["commentary"] == "수주잔고 급감"


def test_ai_selection_absent_keeps_fixed_charts():
    report = build_template_report(_context())
    sales = next(s for s in report["sections"] if s["section_id"] == "sales")
    assert "chart:sales:sales.monthly_confirmed" in [e["data_ref"] for e in sales["exhibits"]]
    assert not any(e["title"].startswith("AI 선정") for e in sales["exhibits"])


def test_ai_selection_skips_already_placed_chart():
    ctx = _context()
    ctx["analysis_result"]["analysis"]["report_chart_selections"] = [
        {"evidence": "sales", "chart": "", "reason": "대표 그래프 선택"},
    ]
    report = build_template_report(ctx)
    sales = next(s for s in report["sections"] if s["section_id"] == "sales")
    selected = [e for e in sales["exhibits"] if e["title"].startswith("AI 선정")]
    # 고정 배치된 monthly_confirmed를 건너뛰고 다음 일치 그래프를 선택한다.
    assert selected and selected[0]["data_ref"] == "chart:sales:sales.backlog_trend"


def test_enforce_fixed_template_restores_required_and_order():
    from app.services.report_editor import _enforce_fixed_template
    draft = build_template_report(_context())
    ai = {"report_title": "AI 제목",
          "sections": [
              {"section_id": "external", "title": "변경 제목", "headline": "h",
               "short_commentary": "c", "exhibits": []},
              {"section_id": "sales", "title": "변경 제목", "headline": "수주 악화",
               "short_commentary": "AI 해석",
               "exhibits": [{"exhibit_type": "chart", "data_ref": "chart:sales:sales.backlog_trend",
                             "title": "AI 선정 · 수주잔고", "commentary": "선택 이유",
                             "evidence_ids": ["sales:1"]}]},
              {"section_id": "invented", "title": "임의 섹션", "headline": "x",
               "short_commentary": "x", "exhibits": []}]}
    out = _enforce_fixed_template(ai, draft)
    assert [s["section_id"] for s in out["sections"]] == [
        "financial", "sales", "supply", "production", "cash", "external"]
    sales = out["sections"][1]
    refs = {e["data_ref"] for e in sales["exhibits"]}
    assert "chart:sales:sales.monthly_confirmed" in refs   # 필수 그래프 복원
    assert "chart:sales:sales.backlog_trend" in refs       # AI 선택 그래프 유지
    assert sales["title"] == "영업 및 고객"                 # 고정 제목
    assert sales["headline"] == "수주 악화"                 # AI 문구 유지


def test_enforce_fixed_template_dedupes_and_keeps_ai_extras():
    from app.services.report_editor import _enforce_fixed_template
    draft = build_template_report(_context())
    ai = {"sections": [{"section_id": "sales", "title": "t", "headline": "h",
          "short_commentary": "c",
          "exhibits": [
              {"exhibit_type": "chart", "data_ref": "chart:sales:sales.monthly_confirmed",
               "title": "a", "commentary": "", "evidence_ids": []},
              {"exhibit_type": "chart", "data_ref": "chart:sales:sales.monthly_confirmed",
               "title": "dup", "commentary": "", "evidence_ids": []}]}]}
    sales = _enforce_fixed_template(ai, draft)["sections"][1]
    refs = [e["data_ref"] for e in sales["exhibits"]]
    assert refs.count("chart:sales:sales.monthly_confirmed") == 1


def test_executive_schema_accepts_report_chart_selections():
    from app.services.executive_analysis import ExecutiveAnalysisWithSimulations
    schema = ExecutiveAnalysisWithSimulations.model_json_schema()
    assert "report_chart_selections" in schema["properties"]
    assert "report_chart_selections" in schema.get("required", [])  # strict 모드 필수 출력 보장


def test_deterministic_same_input_same_output():
    ctx = _context()
    assert build_template_report(ctx) == build_template_report(_context())


def test_validate_report_normalizes(template=None):
    report = build_template_report(_context())
    again = validate_report(report, _context())
    assert again == report
