from app.services import executive_analysis
from app.services.executive_analysis import optimize_context, validate_analysis
from decimal import Decimal
import json
import pytest
from app.database import SessionLocal
from app.models import AnalysisResult, Company, Report, StrategyMessage, User
from app.services import strategy_meeting


def test_report_context_schema_and_dedicated_model_request(monkeypatch, tmp_path, client, owner_headers, viewer_headers):
    exact = Decimal("12345678901234567890.123400")
    encoded = json.dumps({"nested": [exact]}, default=executive_analysis._context_json_default)
    assert json.loads(encoded) == {"nested": ["12345678901234567890.123400"]}
    cash = {"id": "cash:2026-12-02:ERP", "value": {
        name: {"scenario": name, "minimum_balance": value,
               "receivable_schedule": {"nearest": [{"amount": 3}]}}
        for name, value in (("confirmed", 1), ("base", -2), ("investment", -3))
    }}
    context = {"context_id": "ctx", "evidence": {
        "cash_flow": cash,
        "external_environment": {"id":"external", "value":{"impacts":{"cash_flow_with_fx":{"base":{},"confirmed":{}}}}},
        "inventory": {"id":"inventory", "value":[{"scenarios":{"confirmed":{},"all_planned":{}}}]},
    }}
    optimized = optimize_context(context)
    assert set(optimized["evidence"]["cash_flow"]["value"]) == {"confirmed", "base", "investment"}
    assert "shared_schedules" in optimized["evidence"]["cash_flow"]
    response = {
        "executive_summary": {"current_situation":"s", "key_kpis":[{"name":"revenue","value":"123","unit":"KRW","status":"observed","evidence_ids":[cash["id"]]}],
                              "priority_issue_ids":["i1"], "decisions_for_ceo":["d"],
                              "evidence_ids":[cash["id"]]},
        "key_issues": [{"issue_id":"i1","title":"issue","importance":"high",
                        "facts":["fact"],"confirmed_causes":[],"hypotheses":[],
                        "expected_impact":"impact","response_timing":"now",
                        "recommended_action":"act","evidence_ids":[cash["id"]]}],
        "domain_diagnostics": [{"domain":"finance","status":"watch","finding":"review","evidence_ids":[cash["id"]]}],
        "strategy_alternatives": [{"decision":"d","alternatives":["a","b"],"comparison":["c1","c2"],"recommendation":"a","conditions":[],"evidence_ids":[cash["id"]]}],
        "integrated_analysis": {"internal_external_links":["link"],"impact_paths":["path"],
                                "conditions":[],"uncertainty":"u","evidence_ids":[cash["id"]]},
        "outlook": [{"type":"risk","title":"risk","relevance":"r","scenario_refs":["cash_flow.base","inventory.all_planned"],
                     "monitoring_signals":["signal"],"impact_path":"path",
                     "conditions_and_uncertainty":"u","evidence_ids":[cash["id"]]}],
        "strategies": [{"strategy_id":"s1","name":"n","problem":"p","issue_ids":["i1"],"actions":["a"],
                        "department":"d","priority":"high","timing":"t","effects":"e",
                        "costs_constraints":"c","interactions":"i","metrics":["m"],
                        "simulation_needed":False,"ceo_decision":"approve","evidence_ids":[cash["id"]]}],
        "evidence_and_limits": {"key_evidence":["k"],"limitations":["l"],
                                "additional_data":["d"],"evidence_ids":[cash["id"]]},
    }
    result = validate_analysis(response, context)
    assert set(result) == {"executive_summary", "key_issues", "domain_diagnostics", "strategy_alternatives",
                           "integrated_analysis", "outlook", "strategies", "evidence_and_limits",
                           "report_chart_selections"}
    assert result["strategies"][0]["issue_ids"] == ["i1"]
    assert executive_analysis._normalize_scenario_references(
        ["all_planned"], {"cash_flow.confirmed", "inventory.all_planned"})[0] == ["inventory.all_planned"]
    resolved, audit = executive_analysis._normalize_scenario_references(
        ["confirmed"], {"cash_flow.confirmed", "inventory.confirmed"},
        [cash["id"]], context)
    assert resolved == ["cash_flow.confirmed"] and audit[0]["result"] == "normalized"
    try:
        executive_analysis._normalize_scenario_references(
            ["confirmed"], {"cash_flow.confirmed", "inventory.confirmed"})
        assert False, "ambiguous unqualified references must be rejected"
    except ValueError as exc:
        assert "ambiguous or unknown" in str(exc)
    broken = {**response, "outlook":[{**response["outlook"][0], "scenario_refs":["not_a_scenario"]}]}
    try:
        validate_analysis(broken, context)
        assert False, "unknown qualified scenario must be rejected"
    except ValueError as exc:
        assert "ambiguous or unknown" in str(exc)

    monkeypatch.setattr(executive_analysis.llm_provider, "LLM_API_KEY", "configured-for-test")
    monkeypatch.setattr(executive_analysis.llm_provider, "LLM_BASE_URL", "https://llm.example/v1")
    monkeypatch.setattr(executive_analysis.llm_provider, "LLM_MODEL", "")
    request = executive_analysis._report_request("{}", "system")
    assert executive_analysis._report_llm_configured()
    assert request["model"] == "gpt-6.2-sol"
    assert request["reasoning_effort"] == "medium"
    assert request["max_completion_tokens"] == 16_384
    assert not {"temperature", "top_p", "logprobs", "top_logprobs"} & request.keys()
    assert request["response_format"]["type"] == "json_schema"
    assert request["response_format"]["json_schema"]["strict"] is True
    assert request["response_format"]["json_schema"]["schema"] == (
        executive_analysis.ExecutiveAnalysisWithSimulations.model_json_schema()
    )
    questions = [{"question_id": f"q{i}", "title": f"주제 {i}", "question": f"안건 {i}의 대안을 비교할까요?",
                  "strategy_id": None if i == 0 else "s1", "issue_ids": ["i1"],
                  "evidence_ids": [cash["id"]]} for i in range(5)]
    questions[0]["question"] = "현금이 3.5억원 남습니다. 투자 시점을 바꾸면 어떤가요? 대안을 비교해 주세요."
    updated = {**response, "consultation_questions": questions}
    assert validate_analysis(updated, context, require_questions=True)["consultation_questions"] == questions
    with pytest.raises(ValueError):
        validate_analysis(response, context, require_questions=True)
    for field, value in [("strategy_id", "missing"), ("issue_ids", ["missing"]), ("evidence_ids", ["missing"])]:
        invalid = [{**questions[0], field: value}, *questions[1:]]
        with pytest.raises(ValueError):
            validate_analysis({**response, "consultation_questions": invalid}, context, require_questions=True)
    for invalid in [
        questions[1:],
        [*questions, {**questions[1], "question_id": "q6", "question": "다른 전략별 질문인가요?"}],
        [{**questions[0], "question": "왜인가요? 어떻게 할까요? 무엇을 볼까요? 누구와 논의할까요?"}, *questions[1:]],
    ]:
        with pytest.raises(ValueError):
            validate_analysis({**response, "consultation_questions": invalid}, context, require_questions=True)
    monkeypatch.setattr(executive_analysis, "__file__", str(tmp_path / "app/services/executive_analysis.py"))
    (tmp_path / "app/services").mkdir(parents=True)
    root = tmp_path / "data" / "executive_analysis_contexts"
    monkeypatch.setattr(executive_analysis, "CONTEXT_ARCHIVE_DIR", root)
    input_json = json.dumps(optimize_context(context), ensure_ascii=False, sort_keys=True,
                            separators=(",", ":"), default=executive_analysis._context_json_default)
    current_input_json = json.dumps({**optimize_context(context), "simulation_targets": []},
                                    ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                                    default=executive_analysis._context_json_default)
    digest = executive_analysis._context_hash(context, current_input_json)
    executive_analysis._archive_context_snapshot(7, digest, current_input_json)
    archived_path = executive_analysis._archive_response(
        7, digest, {"usage": {"prompt_tokens": 11}, "choices": [{"finish_reason": "stop"}]},
        json.dumps({**updated, "simulation_recommendations": []}), 123,
    )
    revalidated = executive_analysis.revalidate_archived_response(7, digest, context)
    assert revalidated == {**result, "consultation_questions": questions}
    archived = json.loads(archived_path.read_text(encoding="utf-8"))
    assert archived["usage"]["prompt_tokens"] == 11
    assert archived["finish_reason"] == "stop"
    assert executive_analysis.REPORT_TIMEOUT_SEC == 300

    monkeypatch.setattr(strategy_meeting, "SNAPSHOT_ROOT", root)
    legacy = {"context_id": "ctx", "report_standard_version": executive_analysis.REPORT_STANDARD_VERSION,
              "report_schema_version": "1.2", "prompt_version": "7-5-A.2",
              "reasoning_effort": "medium", "model": "gpt-6.2-sol"}
    legacy_hash = executive_analysis._context_hash(context, input_json, generation=legacy)
    assert legacy_hash != digest
    with SessionLocal() as db:
        owner = db.query(User).filter_by(email="owner@dayribbon.demo").one()
        company_id = owner.company_id
        snapshot = root / str(company_id) / (legacy_hash + ".json")
        snapshot.parent.mkdir(parents=True)
        snapshot.write_text(input_json, encoding="utf-8")
        db.get(Company, company_id).allow_external_ai = False
        old = AnalysisResult(company_id=company_id, analysis_type="strategy", title="기존 분석", details={
            **legacy, "context_snapshot": str(snapshot.relative_to(tmp_path)),
            "context_hash": legacy_hash, "analysis": result})
        new = AnalysisResult(company_id=company_id, analysis_type="strategy", title="신규 분석", details={
            "report_schema_version": "1.3", "analysis": revalidated})
        foreign = Company(name="다른 기업")
        db.add_all([old, new, foreign])
        db.flush()
        other = AnalysisResult(company_id=foreign.id, analysis_type="strategy", title="타사 분석", details=old.details)
        db.add_all([other, Report(company_id=company_id, period="2026-11", title="저장 월간 보고서",
            content={"report_type": "ai_monthly_editor", "metadata": {"analysis_result_id": old.id},
                     "report": {"report_title": "연결된 저장 보고서"}})])
        db.commit()
        old_id, new_id, other_id = old.id, new.id, other.id

    calls = []
    def fake(payload, timeout):
        calls.append(payload)
        sent = json.loads(payload["messages"][1]["content"])
        assert sent["immutable_context"]["evidence"]["cash_flow"]["id"] == cash["id"]
        assert sent["saved_monthly_report"]["report_title"] == "연결된 저장 보고서"
        return {"choices": [{"finish_reason": "stop", "message": {
            "content": json.dumps({"consultation_questions": questions})}}]}
    monkeypatch.setattr(executive_analysis.llm_provider, "_chat_completions", fake)
    def endpoint(aid):
        return f"/api/strategy-meetings/analyses/{aid}/questions"
    assert client.get(endpoint(other_id), headers=owner_headers).status_code == 404
    assert client.get(endpoint(new_id), headers=owner_headers).json() == {
        "questions": questions, "source": "llm", "generating": False}
    assert client.get(endpoint(old_id), headers=owner_headers).json()["questions"] == []
    assert client.post(endpoint(old_id), headers=viewer_headers).status_code == 403
    assert client.post(endpoint(old_id), headers=owner_headers).status_code == 403
    assert not calls
    with SessionLocal() as db:
        db.get(Company, company_id).allow_external_ai = True
        db.commit()
    generated = client.post(endpoint(old_id), headers=owner_headers)
    assert generated.status_code == 200, generated.text
    assert generated.json()["questions"] == questions
    assert client.post(endpoint(old_id), headers=owner_headers).json() == generated.json()
    assert client.get(endpoint(old_id), headers=owner_headers).json() == generated.json()
    assert len(calls) == 1 and calls[0]["model"] == "gpt-6.2-sol" and calls[0]["reasoning_effort"] == "medium"
    rooms_url = "/api/strategy-meetings"
    empty = client.post(rooms_url, headers=owner_headers, json={"analysis_result_id": old_id}).json()
    with_messages = client.post(rooms_url, headers=owner_headers, json={"analysis_result_id": old_id}).json()
    with SessionLocal() as db:
        assert "consultation_questions" not in db.get(AnalysisResult, old_id).details["analysis"]
        db.add(StrategyMessage(meeting_id=with_messages["id"], role="user", content="저장 기록"))
        db.commit()
    listed = client.get(rooms_url, headers=owner_headers).json()
    assert listed["total"] == 1 and [room["id"] for room in listed["items"]] == [with_messages["id"]]
    assert client.get(f"{rooms_url}/{empty['id']}", headers=owner_headers).json()["messages"] == []
