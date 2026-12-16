import json
from datetime import date, timedelta

from app import config
from app.models import AnalysisResult, Company, StrategyMessage, User
from app.services import executive_analysis, simulation_strategy, strategy_meeting


BASE = "/api/simulation"


def enable_erp(client, headers, monkeypatch):
    monkeypatch.setattr(config, "DEMO_EVENTS_ENABLED", True)
    response = client.put("/api/company/analysis-settings", headers=headers, json={
        "data_preferences": {"include_erp": True, "allow_generated_data": True, "include_internal": True}})
    assert response.status_code == 200


def test_strategy_targets_and_structured_recommendations(client, db, owner_headers, monkeypatch):
    enable_erp(client, owner_headers, monkeypatch)
    owner = db.query(User).filter_by(email="owner@dayribbon.demo").one()
    baseline = client.get(BASE + "/baseline?kind=inventory&material_id=M02", headers=owner_headers).json()
    basis = baseline["from"]
    inventory_ref = "inventory:verified"
    receipt = baseline["options"]["receipts"][0]
    materials = [{"material_id": item["id"], "material_name": item["name"], "unit": "kg",
                  "expected_receipts": [{"receipt_id": receipt["id"], "purchase_order_id": receipt["reference"],
                                         "expected_date": receipt["date"], "expected_qty": receipt["quantity"],
                                         "unit": "kg"}] if item["id"] == "M02" else []}
                 for item in baseline["options"]["materials"]]
    snapshot = {"as_of": basis, "erp_snapshot_as_of": basis, "evidence": {
        "inventory": {"id": inventory_ref, "value": materials}}}
    snapshot["simulation_targets"] = simulation_strategy.target_catalog(db, owner, snapshot)
    recommendation = {"kind": "inventory", "strategy_id": "stock", "variable": "purchase", "target_id": "M02",
                      "value": 5.125, "unit": "kg", "date": (date.fromisoformat(basis) + timedelta(days=3)).isoformat(),
                      "reason": "조달 수량 가정", "evidence_ids": [inventory_ref]}
    target_material = next(item for item in materials if item["material_id"] == "M02")
    strategy = {"strategy_id": "stock", "name": target_material["material_name"] + " 입고 검토",
                "actions": ["기존 발주 " + receipt["reference"] + "의 입고 일정 검토"],
                "simulation_needed": True, "evidence_ids": [inventory_ref]}
    assert simulation_strategy.recommendation_inputs(db, owner, recommendation, strategy,
                                                     snapshot["simulation_targets"], basis)
    schema = executive_analysis._report_request("{}", "test")["response_format"]["json_schema"]["schema"]
    assert "simulation_recommendations" in schema["required"]
    for changes in ({"unit": "lot"}, {"target_id": "unknown"}, {"value": -1}, {"date": basis},
                    {"evidence_ids": ["unverified"]}):
        assert simulation_strategy.recommendation_inputs(db, owner, {**recommendation, **changes}, strategy,
                                                         snapshot["simulation_targets"], basis) is None

    monkeypatch.setattr(strategy_meeting, "load_context_snapshot", lambda record: snapshot)
    def linked(item):
        record = AnalysisResult(company_id=owner.company_id, analysis_type="strategy", title="검증 분석",
                                basis_date=basis, details={"report_schema_version": "1.2", "analysis": {"strategies": [item]}})
        db.add(record)
        db.commit()
        response = client.get(BASE + "/baseline", headers=owner_headers,
                              params={"analysis_result_id": record.id, "strategy_id": item["strategy_id"]})
        assert response.status_code == 200, response.text
        return response.json()

    legacy = linked(strategy)
    assert legacy["options"]["material_id"] == "M02"
    assert legacy["initial_targets"]["receipt_id"] == receipt["id"]
    assert "initial_inputs" not in legacy
    assert linked({**strategy, "name": "불명확한 대상", "actions": []})["status"] == "selection_required"
    new = linked({**strategy, "simulation_recommendation": {**recommendation, "as_of": basis}})
    assert new["options"]["material_id"] == "M02"
    assert new["initial_inputs"]["purchase"] == {"date": recommendation["date"], "quantity": "5.125"}
    assert new["changed"] == new["baseline"]  # 추천은 입력에만 들어가며 기준 전망은 보존한다.


def test_cash_baseline_changes_and_saved_result(client, owner_headers, viewer_headers, monkeypatch):
    enable_erp(client, owner_headers, monkeypatch)
    baseline = client.get(BASE + "/baseline", headers=owner_headers).json()
    assert baseline["status"] == "available", baseline
    original = client.get("/api/management-analysis/summary?include_external=false&as_of=" + baseline["from"],
                          headers=owner_headers).json()["cash_flow"]["base"]["value"]
    assert baseline["baseline"] == baseline["changed"]
    assert [{"date": r["date"], "balance": r["baseline"]} for r in baseline["series"]] == original["daily"]
    assert baseline["baseline"]["minimum"] == original["minimum_balance"] == -71_791_563
    assert baseline["baseline"]["required_liquidity"] == original["required_liquidity"] == 1_071_791_563

    capex = baseline["options"]["capex_plan"][0]
    moved_collection = baseline["options"]["receivable"][0]
    collection_day = (date.fromisoformat(moved_collection["date"]) + timedelta(days=3)).isoformat()
    funding_day = baseline["series"][1]["date"]
    body = {"kind": "cash", "financing": {"amount": 500_000_000, "date": funding_day},
            "capex": {"id": capex["id"], "mode": "execute"},
            "collection": {"id": moved_collection["id"], "date": collection_day}}
    response = client.post(BASE + "/scenarios?save=true", headers=owner_headers, json=body)
    assert response.status_code == 200, response.text
    result = response.json()
    for row in result["series"]:
        day = row["date"]
        expected = ((500_000_000 if day >= funding_day else 0)
                    - (capex["amount"] if day >= capex["date"] else 0)
                    - (moved_collection["amount"] if moved_collection["date"] <= day < collection_day else 0))
        assert row["changed"] - row["baseline"] == expected
    print("cash", baseline["baseline"], result["changed"])
    assert client.get(BASE + f"/history/{result['id']}", headers=owner_headers).json()["changed"] == result["changed"]
    assert client.post(BASE + "/scenarios?save=true", headers=viewer_headers, json=body).status_code == 403
    held = client.post(BASE + "/scenarios", headers=owner_headers,
                       json={"kind": "cash", "capex": {"id": capex["id"], "mode": "hold"}}).json()
    assert held["changed"] == baseline["baseline"]
    invalid = client.post(BASE + "/scenarios", headers=owner_headers, json={
        "kind": "cash", "capex": {"id": capex["id"], "mode": "split",
                                  "payments": [{"date": capex["date"], "amount": 1}, {"date": capex["date"], "amount": 2}]}})
    assert invalid.status_code == 422


def test_inventory_and_external_sensitivity(client, owner_headers, monkeypatch):
    enable_erp(client, owner_headers, monkeypatch)
    baseline = client.get(BASE + "/baseline?kind=inventory&material_id=M02", headers=owner_headers).json()
    assert baseline["status"] == "available", baseline
    original = client.get("/api/management-analysis/summary?include_external=false&as_of=" + baseline["from"],
                          headers=owner_headers).json()["inventory"]["value"]
    copper = next(row for row in original if row["material_id"] == "M02")["scenarios"]["all_planned"]
    assert baseline["changed"]["maximum_shortage"] == copper["maximum_shortage_qty"] == 1162.15
    assert baseline["changed"]["first_shortage"] == copper["first_shortage"]["date"]
    day = (date.fromisoformat(baseline["from"]) + timedelta(days=1)).isoformat()
    purchase = client.post(BASE + "/scenarios", headers=owner_headers, json={
        "kind": "inventory", "material_id": "M02", "purchase": {"date": day, "quantity": 1200}}).json()
    assert purchase["changed"]["maximum_shortage"] == 0
    print("inventory", baseline["baseline"], purchase["changed"])
    receipt = baseline["options"]["receipts"][0]
    same = client.post(BASE + "/scenarios", headers=owner_headers, json={
        "kind": "inventory", "material_id": "M02", "receipt": {"id": receipt["id"], "parts": [
            {"date": receipt["date"], "quantity": receipt["quantity"] / 2},
            {"date": receipt["date"], "quantity": receipt["quantity"] / 2}]}}).json()
    assert same["changed"] == baseline["baseline"]
    external = client.post(BASE + "/scenarios", headers=owner_headers, json={
        "kind": "external", "months": 6, "fx_change_pct": 10, "rate_change_pct": 1,
        "annual_fx_inflows": 20_000_000, "annual_import_cost": 10_000_000}).json()
    assert external["changed"]["fx"] == 500_000 and external["changed"]["interest"] == 0
    partial = client.post(BASE + "/scenarios", headers=owner_headers, json={
        "kind": "external", "fx_change_pct": 10}).json()
    assert partial["status"] == "partial" and partial["changed"]["net"] is None
    client.put("/api/company/analysis-settings", headers=owner_headers,
               json={"data_preferences": {"include_erp": False}}).raise_for_status()
    assert client.get(BASE + "/baseline", headers=owner_headers).json()["status"] == "unavailable"


def test_attach_simulations_to_existing_meeting_and_include_in_context(client, db, owner_headers, viewer_headers, monkeypatch):
    enable_erp(client, owner_headers, monkeypatch)
    owner = db.query(User).filter_by(email="owner@dayribbon.demo").one()
    db.get(Company, owner.company_id).allow_external_ai = True
    basis = client.get(BASE + "/baseline", headers=owner_headers).json()["from"]
    cash = {"strategy_id": "cash-review", "name": "투자 검토", "problem": "유동성",
            "issue_ids": ["liquidity"], "evidence_ids": ["cash_flow:ERP"], "simulation_needed": True,
            "simulation_inputs": {"as_of": basis, "kind": "cash",
                                  "financing": {"date": (date.fromisoformat(basis) + timedelta(days=1)).isoformat(),
                                                "amount": 100_000_000}}}
    inventory = {"strategy_id": "inventory-review", "name": "구매 검토", "evidence_ids": ["inventory:ERP"]}
    record = AnalysisResult(company_id=owner.company_id, analysis_type="strategy", title="테스트 전략", basis_date=basis,
                            details={"report_schema_version": "1.3", "analysis": {"strategies": [cash, inventory],
                                "key_issues": [{"issue_id": "liquidity", "title": "운영자금 부족", "evidence_ids": []}]}})
    db.add(record)
    db.commit()
    aid = record.id
    link = {"analysis_result_id": aid, "strategy_id": cash["strategy_id"]}
    meetings = "/api/strategy-meetings"
    room_id = client.post(meetings, headers=owner_headers, json=link).json()["id"]
    other_id = client.post(meetings, headers=owner_headers,
                           json={**link, "strategy_id": inventory["strategy_id"]}).json()["id"]
    assert client.get(BASE + "/baseline", params={**link, "meeting_id": room_id}, headers=owner_headers).status_code == 409
    db.add_all([StrategyMessage(meeting_id=mid, role="user", content="기존 상담 기록") for mid in (room_id, other_id)])
    db.commit()
    assert client.get(BASE + "/baseline", headers=owner_headers,
                      params={**link, "strategy_id": inventory["strategy_id"]}).json()["kind"] == "inventory"
    precalc = client.get(BASE + "/baseline", headers=owner_headers, params={**link, "meeting_id": room_id}).json()
    assert precalc["kind"] == "cash" and precalc["strategy"]["issues"] == ["운영자금 부족"]
    assert precalc["baseline"] == precalc["changed"]
    assert precalc["initial_inputs"]["financing"] == cash["simulation_inputs"]["financing"]
    # meeting_id만 지정해도 회의에 저장된 분석·전략 참조로 해석한다(저장 상세 진입 경로).
    minimal = client.get(BASE + "/baseline", headers=owner_headers, params={"meeting_id": room_id}).json()
    assert minimal["strategy"]["analysis_result_id"] == aid
    assert minimal["strategy"]["strategy_id"] == cash["strategy_id"]
    assert minimal["strategy"]["meeting_id"] == room_id
    # 회의와 다른 분석·전략을 명시하면 기존처럼 거부한다.
    assert client.get(BASE + "/baseline", headers=owner_headers,
                      params={**link, "strategy_id": inventory["strategy_id"], "meeting_id": room_id}).status_code == 409
    assert client.get(BASE + "/baseline", headers=owner_headers,
                      params={"meeting_id": room_id, "analysis_result_id": aid + 1000}).status_code == 409

    calls = []
    monkeypatch.setattr(strategy_meeting.llm_provider, "LLM_API_KEY", "test")
    monkeypatch.setattr(strategy_meeting.llm_provider, "LLM_BASE_URL", "test")

    def mock_llm(payload, **kwargs):
        calls.append(json.loads(payload["messages"][1]["content"].split("\n", 1)[1]))
        return {"choices": [{"message": {"content": "검증 응답"}, "finish_reason": "stop"}]}

    monkeypatch.setattr(strategy_meeting.llm_provider, "_chat_completions", mock_llm)
    saved = []
    for amount in (100_000_000, 200_000_000):
        response = client.post(BASE + "/scenarios?save=true", headers=owner_headers, json={
            **link, "meeting_id": room_id, "kind": "cash",
            "financing": {**cash["simulation_inputs"]["financing"], "amount": amount}})
        assert response.status_code == 200, response.text
        result = response.json()
        saved.append(result)
        path = f"{meetings}/{room_id}/simulations/{result['id']}"
        assert client.put(path, headers=viewer_headers).status_code == 403
        assert client.put(f"{meetings}/{other_id}/simulations/{result['id']}", headers=owner_headers).status_code == 409
        attached = client.put(path, headers=owner_headers).json()
        assert client.put(path, headers=owner_headers).json() == attached
    assert not calls
    room = client.get(f"{meetings}/{room_id}", headers=owner_headers).json()
    assert [item["simulation_id"] for item in room["simulations"]] == [item["id"] for item in reversed(saved)]
    assert [message["content"] for message in room["messages"]] == ["기존 상담 기록"]
    assert client.get(BASE + f"/history/{saved[0]['id']}", headers=owner_headers).json()["series"]
    response = client.post(f"{meetings}/{room_id}/messages", headers=owner_headers, json={"content": "결과를 비교해줘"})
    assert response.status_code == 200, response.text
    assert len(calls) == 1
    for summary, result in zip(calls[0]["attached_simulations"], reversed(saved), strict=True):
        assert summary["changed"] == result["changed"] and summary["baseline"] == result["baseline"]
        assert summary["as_of"] == basis and summary["end"] == result["to"]
        assert summary["conditions"]["financing"] and summary["limitations"] and "series" not in summary
