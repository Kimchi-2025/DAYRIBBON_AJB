import json
from app.database import SessionLocal
from app.models import AnalysisResult, Company, Membership, Report, StrategyMeeting, User
from app.services import strategy_meeting as service


def saved_analysis(db, company_id, **extra):
    record = AnalysisResult(company_id=company_id, analysis_type="strategy", title="격리 검증 분석",
        basis_date="2026-12-02", details={"report_schema_version": "1.2", "analysis": {
            "executive_summary": {"current_situation": "검증", "evidence_ids": []},
            "key_issues": [{"issue_id": "I1", "title": "구매", "evidence_ids": ["inventory:test"]}],
            "strategies": [{"strategy_id": "S1", "name": "분할 구매", "issue_ids": ["I1"],
                            "evidence_ids": ["inventory:test"]}], "evidence_and_limits": {"limitations": ["시연"]}}, **extra})
    db.add(record); db.commit(); db.refresh(record)
    return record


def test_meeting_saved_history_pinned_analysis_and_request(client, owner_headers, monkeypatch, tmp_path):
    monkeypatch.setattr(service, "SNAPSHOT_ROOT", tmp_path / "data" / "executive_analysis_contexts")
    with SessionLocal() as db:
        owner = db.query(User).filter_by(email="owner@dayribbon.demo").one()
        db.get(Company, owner.company_id).allow_external_ai = True
        analysis = saved_analysis(db, owner.company_id, context_hash="verified-test",
            context_snapshot=f"data/executive_analysis_contexts/{owner.company_id}/verified-test.json")
        db.add(Report(company_id=owner.company_id, period="2026-11", title="저장 월간 보고서",
            content={"report_type": "ai_monthly_editor", "metadata": {"analysis_result_id": analysis.id},
                     "report": {"report_title": "저장 보고서"}, "report_context": {"analysis_result": {"id": analysis.id}}}))
        db.commit()
        meeting_context = service.build_context(analysis, "S1", db)
        assert meeting_context["saved_monthly_report"]["report_title"] == "저장 보고서"
        folder = service.SNAPSHOT_ROOT / str(owner.company_id)
        folder.mkdir(parents=True)
        (folder / "verified-test.json").write_text(json.dumps({"company": {"name": "검증 기업"}, "evidence": {
            "inventory": {"id": "inventory:test", "value": {"quantity": 680, "unit": "kg"}},
            "unrelated": {"id": "unrelated", "value": "must not send"}}}), encoding="utf-8")
        aid = analysis.id
    monkeypatch.setattr(service.llm_provider, "LLM_API_KEY", "test")
    monkeypatch.setattr(service.llm_provider, "LLM_BASE_URL", "test")
    calls = []
    def fake(payload, timeout):
        calls.append(payload)
        return {"model": service.MODEL, "choices": [{"message": {"content": "조건을 확인해 분할 구매를 비교합니다."}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 20}}
    monkeypatch.setattr(service.llm_provider, "_chat_completions", fake)
    base = "/api/strategy-meetings"
    response = client.post(base, headers=owner_headers, json={"strategy_id": "S1"})
    assert response.status_code == 201, response.text
    mid = response.json()["id"]
    assert response.json()["analysis_result_id"] == aid
    with SessionLocal() as db:
        saved_analysis(db, db.get(StrategyMeeting, mid).company_id)
    for content in ["예산은 가정상 제한됩니다", "납기 조건도 비교해주세요"]:
        sent = client.post(f"{base}/{mid}/messages", headers=owner_headers, json={"content": content})
        assert sent.status_code == 200, sent.text
    assert len(calls) == 2
    assert calls[0]["model"] == "gpt-6.2-sol" and calls[0]["reasoning_effort"] == "medium"
    assert calls[0]["max_completion_tokens"] == 4096 and "temperature" not in calls[0]
    context = json.loads(calls[0]["messages"][1]["content"].split("\n", 1)[1])
    assert context["quantitative_evidence"]["inventory"]["value"] == {"quantity": 680, "unit": "kg"}
    assert "unrelated" not in context["quantitative_evidence"]
    assert calls[1]["messages"][-3]["content"] == "예산은 가정상 제한됩니다"
    assert calls[1]["messages"][-3]["role"] == "user"
    assert calls[1]["messages"][-2]["role"] == "assistant"
    got = client.get(f"{base}/{mid}", headers=owner_headers).json()
    assert got["analysis_result_id"] == aid and len(got["messages"]) == 4
    assert got["messages"][-1]["metadata"]["usage"]["completion_tokens"] == 20
    assert not got["generating"]
    assert client.get(base, headers=owner_headers).json()["total"] >= 1
    assert len(calls) == 2  # 조회는 추가 호출 없음


def test_tenant_permission_failure_and_no_retry(client, owner_headers, viewer_headers, monkeypatch):
    base = "/api/strategy-meetings"
    with SessionLocal() as db:
        owner = db.query(User).filter_by(email="owner@dayribbon.demo").one()
        company_id = owner.company_id
        db.get(Company, company_id).allow_external_ai = True
        analysis = saved_analysis(db, company_id)
        aid = analysis.id
        other = Company(name="다른 기업")
        db.add(other); db.flush()
        foreign = saved_analysis(db, other.id)
        foreign_id = foreign.id
        room = StrategyMeeting(company_id=other.id, analysis_result_id=foreign_id, created_by=owner.id)
        db.add(room); db.commit(); foreign_mid = room.id
    assert client.get(base).status_code == 401
    assert client.get(f"{base}/{foreign_mid}", headers=owner_headers).status_code == 404
    assert client.post(base, headers=owner_headers, json={"analysis_result_id": foreign_id}).status_code == 404
    assert client.post(base, headers=viewer_headers, json={}).status_code == 403
    assert client.post(base, headers=owner_headers, json={"analysis_result_id": aid, "strategy_id": "missing"}).status_code == 422
    mid = client.post(base, headers=owner_headers, json={"analysis_result_id": aid}).json()["id"]
    assert client.post(f"{base}/{mid}/messages", headers=viewer_headers, json={"content": "질문"}).status_code == 403
    monkeypatch.setattr(service.llm_provider, "LLM_API_KEY", "test")
    monkeypatch.setattr(service.llm_provider, "LLM_BASE_URL", "test")
    calls = []
    def fail(*a, **kw):
        calls.append(1)
        raise RuntimeError("민감 정보가 포함될 수 있는 내부 오류")
    monkeypatch.setattr(service.llm_provider, "_chat_completions", fail)
    with SessionLocal() as db:
        db.get(Company, company_id).allow_external_ai = False
        db.commit()
    assert client.post(f"{base}/{mid}/messages", headers=owner_headers, json={"content": "질문"}).status_code == 403
    assert not calls
    with SessionLocal() as db:
        db.get(Company, company_id).allow_external_ai = True
        db.commit()
    result = client.post(f"{base}/{mid}/messages", headers=owner_headers, json={"content": "질문"})
    assert result.status_code == 502 and "민감" not in result.text
    got = client.get(f"{base}/{mid}", headers=owner_headers).json()
    assert got["messages"][0]["status"] == "failed" and not got["generating"]
    assert len(calls) == 1
    with SessionLocal() as db:
        db.get(StrategyMeeting, mid).busy = True
        db.commit()
    assert client.post(f"{base}/{mid}/messages", headers=owner_headers, json={"content": "동시 요청"}).status_code == 409
    assert len(calls) == 1
