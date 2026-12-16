"""CEO 월간 경영 보고서(프레임 v2) — visual registry·고정 프레임·수치 검증·누적 저장/중복 전송 방지."""
import json
from copy import deepcopy
from datetime import datetime

import pytest

from app.services import ceo_report, report_editor


def _context():
    trend = [{"month": "2026-10", "revenue": 9540793153.0, "operating_profit": 1059409273.0, "operating_margin_percent": 11.1},
             {"month": "2026-11", "revenue": 9991019699.0, "operating_profit": 599458797.0, "operating_margin_percent": 6.0}]
    return {
        "company": {"name": "검증기업", "industry": "제조"}, "report_period": "2026-11", "analysis_as_of": "2026-12-18",
        "period_alignment": "verified", "contract_version": "t", "financial_period": {"from": "2026-11-01", "to": "2026-11-30"},
        "provenance": {"erp_version": "5.0.0", "erp_snapshot_as_of": "2026-12-17"},
        "goals": {"operating_margin": {"value": 9.0}}, "risk_thresholds": {},
        "analysis_result": {"id": 66, "created_at": "2026-12-15T07:29:00", "analysis": {
            "executive_summary": {"current_situation": "11월 영업이익률은 6.00%로 하락했다. 2월 현금 부족이 예상된다.",
                                  "decisions_for_ceo": ["유동성 확보 승인"], "priority_issue_ids": ["I01", "I02"], "evidence_ids": ["financial:1"]},
            "key_issues": [{"issue_id": "I01", "title": "현금 부족", "importance": "high", "facts": ["기본 전망 최저 -71,791,563원이다."],
                            "evidence_ids": ["cash_flow:1"]},
                           {"issue_id": "I02", "title": "수익성 하락", "importance": "medium", "facts": ["영업이익 599,458,797원"],
                            "evidence_ids": ["financial:1"]}],
            "outlook": [{"type": "risk", "title": "현금"}, {"type": "opportunity", "title": "제품 조합", "relevance": "수익률 15.72%"}],
            "domain_diagnostics": [{"domain": "재무성과·수익성", "finding": "영업이익률이 목표를 밑돌았다.", "evidence_ids": ["financial:1"]}],
            "strategies": [{"strategy_id": "S01", "name": "수금 확약", "issue_ids": ["I01"], "priority": "high", "actions": ["채권 대사"],
                            "department": "재무", "timing": "즉시"}],
            "strategy_alternatives": [], "evidence_and_limits": {"key_evidence": ["손익"], "limitations": ["시연"]},
        }},
        "chart_registry": [{"id": "chart:financial:financial.trend", "name": "financial.trend", "evidence_id": "financial:1", "data": trend},
                           {"id": "chart:cash_flow:cash_flow.base.weekly", "name": "cash_flow.base.weekly", "evidence_id": "cash_flow:1",
                            "data": [{"date": "2027-02-26", "balance": -71791563}]}],
        "table_registry": [
            {"id": "table:financial", "name": "financial", "evidence_id": "financial:1", "data": {
                "trend": trend, "costs": {"materials": 5727330129.0, "labor": 1380060348.0, "other": 2284170425.0},
                "operating_profit_change_bridge": {"previous_month": "2026-10", "current_month": "2026-11",
                                                   "previous_operating_profit": 1059409273.0, "current_operating_profit": 599458797.0,
                                                   "operating_profit_change": -459950476.0, "reconciles": True,
                                                   "contributions": {"revenue": 450226546.0, "materials": -302353530.0,
                                                                     "labor": -121090646.0, "other_cost": -486732846.0}}}},
            {"id": "table:cash_flow", "name": "cash_flow", "evidence_id": "cash_flow:1", "data": {
                "base": {"minimum_balance": -71791563, "minimum_date": "2027-02-26", "first_cash_shortage": "2027-02-26",
                         "first_below_minimum": "2027-02-26", "additional_liquidity_required": 1071791563.0}}},
        ],
        "kpi_registry": {"items": []},
        "evidence_registry": [{"id": "financial:1", "name": "financial"}, {"id": "cash_flow:1", "name": "cash_flow"}],
    }


def test_visual_registry_reflects_saved_data_only():
    visuals = {v["id"]: v for v in ceo_report.build_visual_registry(_context())}
    assert visuals["visual:profit_bridge"]["available"] and visuals["visual:cash_forecast"]["available"]
    assert not visuals["visual:inventory_trajectory"]["available"]  # 저장되지 않은 시계열은 사용 불가
    assert not visuals["visual:orders_delivery"]["available"]
    assert "-71,791,563원" in visuals["visual:cash_forecast"]["facts"] and "1,071,791,563원" in visuals["visual:cash_forecast"]["facts"]


def test_draft_is_fixed_frame_with_mandatory_visuals():
    ctx = _context(); visuals = ceo_report.build_visual_registry(ctx)
    draft = ceo_report.build_ceo_draft(ctx, visuals)
    assert [s["section_id"] for s in draft["sections"]] == ["financial", "sales", "supply", "production", "cash", "external"]
    assert draft["report_title"] == "검증기업 2026년 11월 월간 경영 보고서"
    assert draft["report_subtitle"] == "11월 확정 실적 및 12월 경영 현황·향후 전망"
    refs = [e["data_ref"] for e in draft["sections"][0]["exhibits"]]
    assert refs == ["visual:financial_trend", "visual:operating_margin", "visual:cost_mix"]
    assert ceo_report.verify_numbers(draft, ctx, visuals) == []


def test_validation_rejects_unknown_and_unavailable_references():
    ctx = _context(); visuals = ceo_report.build_visual_registry(ctx)
    draft = ceo_report.build_ceo_draft(ctx, visuals)
    bad = deepcopy(draft); bad["sections"][2]["exhibits"].append({"exhibit_type": "visual", "data_ref": "visual:inventory_trajectory",
                                                                 "title": "x", "commentary": "", "selection_reason": "", "evidence_ids": []})
    with pytest.raises(ValueError, match="invalid exhibit reference"):
        ceo_report.validate_ceo_report(bad, ctx, visuals)
    bad = deepcopy(draft); bad["executive_summary"]["ceo_decisions"][0]["strategy_ids"] = ["S99"]
    with pytest.raises(ValueError, match="invalid strategy id"):
        ceo_report.validate_ceo_report(bad, ctx, visuals)
    bad = deepcopy(draft); bad["sections"] = list(reversed(bad["sections"]))
    with pytest.raises(ValueError, match="fixed section order"):
        ceo_report.validate_ceo_report(bad, ctx, visuals)


def test_number_verification_flags_fabricated_values_and_allows_rounding():
    ctx = _context(); visuals = ceo_report.build_visual_registry(ctx)
    draft = ceo_report.build_ceo_draft(ctx, visuals)
    draft["executive_summary"]["key_messages"] = ["영업이익은 5.99억원, 최소 운영자금 확보에 10.72억원이 필요하다.",
                                                   "기타비용이 4.87억원 늘었다."]
    assert ceo_report.verify_numbers(draft, ctx, visuals) == []
    draft["executive_summary"]["key_messages"].append("설비투자 효과로 매출 37.5억원 증가가 확정된다.")
    problems = ceo_report.verify_numbers(draft, ctx, visuals)
    assert [p["value"] for p in problems] == ["37.5"]


def test_enforce_frame_restores_mandatory_and_original_priority():
    ctx = _context(); visuals = ceo_report.build_visual_registry(ctx)
    draft = ceo_report.build_ceo_draft(ctx, visuals)
    ai = deepcopy(draft)
    ai["report_title"] = "임의 제목"
    ai["sections"][0]["exhibits"] = [{"exhibit_type": "visual", "data_ref": "visual:profit_bridge", "title": "기타비용이 최대 요인",
                                      "commentary": "c", "selection_reason": "r", "evidence_ids": []}]
    ai["strategy_action_plan"][0]["priority"] = "low"
    out = ceo_report.enforce_ceo_frame(ai, draft, ctx, visuals)
    assert out["report_title"] == "검증기업 2026년 11월 월간 경영 보고서"
    fin = out["sections"][0]
    assert [e["data_ref"] for e in fin["exhibits"]] == ["visual:financial_trend", "visual:operating_margin", "visual:cost_mix", "visual:profit_bridge"]
    assert fin["exhibits"][-1]["selected_by"] == "ai"
    assert out["strategy_action_plan"][0]["priority"] == "high" and out["strategy_action_plan"][0]["name"] == "수금 확약"
    assert out["executive_summary"]["key_issues"][0]["importance"] == "high"


def test_display_ids_are_stable_by_kst_day():
    rows = [(5, datetime(2026, 12, 15, 16, 0)), (9, datetime(2026, 12, 16, 3, 20)), (10, datetime(2026, 12, 16, 4, 0))]
    assert ceo_report.display_ids(rows, "REPORT") == {5: "REPORT-20261216-V01", 9: "REPORT-20261216-V02", 10: "REPORT-20261216-V03"}


def test_monthly_api_calls_ai_accumulates_and_dedupes_request(client, owner_headers, monkeypatch, tmp_path):
    ctx = _context()
    monkeypatch.setattr(report_editor, "build_report_context", lambda *a: deepcopy(ctx))
    monkeypatch.setattr(report_editor, "LLM_API_KEY", "test-only")
    monkeypatch.setattr(report_editor, "LLM_BASE_URL", "test-only")
    monkeypatch.setattr(ceo_report, "ARCHIVE_DIR", tmp_path)
    monkeypatch.setattr(ceo_report, "DATA_DIR", tmp_path)
    visuals = ceo_report.build_visual_registry(ctx)
    good = ceo_report.build_ceo_draft(ctx, visuals)
    bad = deepcopy(good); bad["executive_summary"]["key_messages"] = ["확정되지 않은 효과 123.4억원"]
    responses = [bad, good, good]
    calls = []

    def fake(payload, timeout):
        calls.append(payload)
        return {"choices": [{"message": {"content": json.dumps(responses[len(calls) - 1])}, "finish_reason": "stop"}], "usage": {}}
    monkeypatch.setattr(ceo_report.llm_provider, "_chat_completions", fake)
    monkeypatch.setattr(ceo_report.llm_provider, "_log_call", lambda *a, **kw: None)
    from app.database import SessionLocal
    from app.models import Company, User
    with SessionLocal() as db:
        owner = db.query(User).filter_by(email="owner@dayribbon.demo").one()
        db.get(Company, owner.company_id).allow_external_ai = True
        db.commit()
    first = client.post("/api/reports/monthly?period=2026-11&request_id=req-1", headers=owner_headers)
    assert first.status_code == 200, first.text
    body = first.json()
    assert len(calls) == 2  # 수치 검증 실패 → 수정 호출 1회
    assert body["content"]["metadata"]["verification"]["repair_calls"] == 1
    assert body["content"]["metadata"]["schema_version"] == "2.0" and body["display_id"].startswith("REPORT-")
    again = client.post("/api/reports/monthly?period=2026-11&request_id=req-1", headers=owner_headers)
    assert again.json()["reused"] and again.json()["id"] == body["id"] and len(calls) == 2
    second = client.post("/api/reports/monthly?period=2026-11&request_id=req-2", headers=owner_headers)
    assert second.status_code == 200 and not second.json()["reused"] and second.json()["id"] != body["id"]
    assert len(calls) == 3
    listed = client.get("/api/reports", headers=owner_headers).json()["items"]
    assert {body["id"], second.json()["id"]} <= {r["id"] for r in listed}
    assert len({r["display_id"] for r in listed}) == len(listed)


def test_report_context_includes_linked_management_actions(client, owner_headers):
    """보고서 Context가 대상 분석과 연결된 실제 의사결정·후속 조치·시뮬레이션을 스냅샷한다."""
    from app.database import SessionLocal
    from app.models import (AnalysisResult, Decision, FollowUp, SimulationRun,
                            StrategyMeeting, User)
    from app.services.report_editor import build_report_context
    with SessionLocal() as db:
        owner = db.query(User).filter_by(email="owner@dayribbon.demo").one()
        company_id = owner.company_id
        analysis = AnalysisResult(company_id=company_id, analysis_type="strategy",
            title="격리 검증 분석", basis_date="2026-12-02",
            details={"report_schema_version": "1.2", "analysis": {
                "executive_summary": {"evidence_ids": []},
                "key_issues": [], "strategies": [{"strategy_id": "S1", "name": "분할 구매"}]}})
        db.add(analysis); db.flush()
        meeting = StrategyMeeting(company_id=company_id, analysis_result_id=analysis.id,
                                  strategy_id="S1", created_by=owner.id)
        db.add(meeting); db.flush()
        run = SimulationRun(company_id=company_id, created_by=owner.id,
                            analysis_result_id=analysis.id, strategy_id="S1", kind="cash",
                            inputs={"meeting_id": meeting.id},
                            result={"unit": "KRW", "baseline": {"minimum": -100},
                                    "changed": {"minimum": 200}, "deltas": {"minimum": 300}})
        db.add(run); db.flush()
        linked = Decision(company_id=company_id, analysis_result_id=analysis.id, strategy_id="S1",
                          meeting_id=meeting.id, simulation_id=run.id, title="분할 구매 채택",
                          status="수용", decision="수용", reason="현금 부족 회피",
                          execution_plan="발주 분할", assignee="구매팀", due_date="2027-01-10",
                          created_by="owner")
        db.add(linked); db.flush()
        db.add(FollowUp(company_id=company_id, decision_id=linked.id, title="발주 일정 확정",
                        status="진행 중", assignee="구매팀", due_date="2027-01-05", created_by="owner"))
        db.add(Decision(company_id=company_id, title="무관 결정", status="검토 중",
                        decision="", reason="다른 안건", created_by="owner"))
        # 이전 분석에서 채택해 아직 진행 중인 유효 전략 — 다른 분석 ID여도 포함한다.
        other = AnalysisResult(company_id=company_id, analysis_type="strategy",
            title="이전 분석", basis_date="2026-11-01",
            details={"report_schema_version": "1.2", "analysis": {"key_issues": [], "strategies": []}})
        db.add(other); db.flush()
        db.add(Decision(company_id=company_id, analysis_result_id=other.id, title="이전 채택 전략",
                        status="진행 중", decision="수용", reason="기존 안건", created_by="owner"))
        # 채택됐지만 이미 처리 완료된 과거 결정과, 이 분석과 연결됐어도 기각된 안건은 제외한다.
        db.add(Decision(company_id=company_id, analysis_result_id=other.id, title="완료된 과거 결정",
                        status="처리 완료", decision="수용", reason="종결", created_by="owner"))
        db.add(Decision(company_id=company_id, analysis_result_id=analysis.id, title="기각된 연결 안건",
                        status="검토 중", decision="미수용", reason="부적합", created_by="owner"))
        db.commit()
        ctx = build_report_context(db, company_id, "2026-11", analysis.id)
        actions = ctx["management_actions"]
        assert actions["decision_count"] == 2
        titles = {item["title"]: item for item in actions["items"]}
        assert titles["이전 채택 전략"]["linked_to_this_analysis"] is False
        item = titles["분할 구매 채택"]
        assert item["linked_to_this_analysis"] is True
        assert item["decision"] == "수용"
        assert item["follow_ups"][0]["title"] == "발주 일정 확정"
        assert item["follow_ups"][0]["status"] == "진행 중"
        assert item["simulation"]["simulation_id"] == run.id
        assert item["simulation"]["changed"]["minimum"] == 200
        # 편집 AI 입력·수치 검증 허용 집합에도 포함된다.
        inp = ceo_report.llm_input(ctx, [], {"sections": []})
        assert inp["management_actions"]["decision_count"] == 2
        assert 200 in ceo_report._allowed_numbers(ctx, [])
