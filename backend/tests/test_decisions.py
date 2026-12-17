from pathlib import Path
from runpy import run_path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine

from app.database import SessionLocal
from app.models import AnalysisResult, AuditLog, Company, SimulationRun, StrategyMeeting, User


def test_decision_pins_strategy_meeting_and_simulation(client, owner_headers, viewer_headers):
    with SessionLocal() as db:
        owner = db.query(User).filter_by(email="owner@dayribbon.demo").one()
        cid = owner.company_id
        analysis = AnalysisResult(company_id=cid, analysis_type="strategy", title="저장 분석",
                                  basis_date="2026-12-02", details={"report_schema_version": "1.2",
                                      "analysis": {"strategies": [{"strategy_id": "S1", "name": "전략",
                                                  "issue_ids": ["I1"], "evidence_ids": ["finance:1"]}],
                                                   "key_issues": [{"issue_id": "I1", "title": "시장 위험"}]}})
        other = Company(name="별도 기업")
        db.add_all([analysis, other])
        db.flush()
        status = analysis.status
        meeting = StrategyMeeting(company_id=cid, analysis_result_id=analysis.id, strategy_id="S1", created_by=owner.id)
        db.add(meeting)
        db.flush()
        run = SimulationRun(company_id=cid, created_by=owner.id, kind="external",
                            analysis_result_id=analysis.id, strategy_id="S1", inputs={"meeting_id": meeting.id},
                            result={"baseline": {"net": 0}, "changed": {"net": -35000}, "unit": "KRW"})
        foreign_run = SimulationRun(company_id=other.id, created_by=owner.id, kind="external", inputs={}, result={})
        db.add_all([run, foreign_run])
        db.flush()
        aid, mid, sid, foreign_id = analysis.id, meeting.id, run.id, foreign_run.id
        db.commit()

    preview = client.get("/api/decisions/context", params={"simulation_id": sid}, headers=owner_headers).json()
    links = {"analysis_result_id": aid, "strategy_id": "S1", "meeting_id": mid, "simulation_id": sid}
    assert preview["links"] == links
    assert preview["issues"] == ["시장 위험"] and preview["evidence"][0]["id"] == "finance:1"
    assert preview["simulation"]["changed"]["net"] == -35000
    body = {**links, "title": "시장 대응", "decision": "보류", "reason": "조건 검토", "execution_plan": "협의"}
    assert client.post("/api/decisions", headers=viewer_headers, json=body).status_code == 403
    assert client.post("/api/decisions", headers=owner_headers,
                       json={**body, "simulation_id": foreign_id}).status_code == 404
    assert client.post("/api/decisions", headers=owner_headers,
                       json={**body, "strategy_id": "invalid"}).status_code == 409
    response = client.post("/api/decisions", headers=owner_headers, json=body)
    assert response.status_code == 200, response.text
    decision = response.json()
    stored = client.get(f"/api/decisions/{decision['id']}", headers=owner_headers).json()
    assert all(stored[key] == value for key, value in body.items())
    assert client.get("/api/management-analysis/ai-analysis", headers=owner_headers,
                      params={"analysis_result_id": aid}).json()["id"] == aid
    with SessionLocal() as db:
        assert db.get(AnalysisResult, aid).status == status
        assert db.query(AuditLog).filter_by(action="DECISION_CREATE", target_id=str(decision["id"])).count() == 1


def test_follow_up_survives_updates_and_sqlite_upgrade(client, owner_headers, viewer_headers):
    decision = client.post("/api/decisions", headers=owner_headers, json={"title": "후속 조치 검토"}).json()
    body = {"decision_id": decision["id"], "title": "조건 협의", "description": "견적 확인",
            "assignee": "구매팀", "due_date": "2026-12-20", "kpi": "매입액", "target": "100만원"}
    assert client.post("/api/follow-ups", headers=viewer_headers, json=body).status_code == 403
    response = client.post("/api/follow-ups", headers=owner_headers, json=body)
    assert response.status_code == 200, response.text
    entry = response.json()
    for status in ("진행 중", "완료"):
        response = client.patch(f"/api/follow-ups/{entry['id']}", headers=owner_headers,
                                json={"status": status, "result": "확인 완료"})
        assert response.status_code == 200
    other = client.post("/api/follow-ups", headers=owner_headers, json={**body, "title": "별도 과제"}).json()
    tasks = client.get(f"/api/decisions/{decision['id']}", headers=owner_headers).json()["follow_ups"]
    assert {task["id"] for task in tasks} == {entry["id"], other["id"]}
    saved = next(task for task in tasks if task["id"] == entry["id"])
    assert saved["status"] == "완료" and saved["result"] == "확인 완료"
    assert all(saved[key] == value for key, value in body.items())
    with SessionLocal() as db:
        assert db.query(AuditLog).filter_by(action="FOLLOWUP_CREATE", target_id=str(entry["id"])).count() == 1

    migration = run_path(str(Path(__file__).resolve().parents[1] / "alembic/versions/bf4e7d8c2a61_decision_links.py"))
    with create_engine("sqlite://").begin() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys = ON")
        connection.exec_driver_sql("CREATE TABLE strategy_meetings (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("CREATE TABLE simulation_runs (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("CREATE TABLE decisions (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("CREATE TABLE follow_ups (id INTEGER PRIMARY KEY, decision_id INTEGER REFERENCES decisions(id))")
        connection.exec_driver_sql("INSERT INTO decisions VALUES (1)")
        connection.exec_driver_sql("INSERT INTO follow_ups VALUES (2, 1)")
        with Operations.context(MigrationContext.configure(connection)):
            migration["upgrade"]()
        assert connection.exec_driver_sql("SELECT title FROM decisions WHERE id=1").scalar() == ""
        assert connection.exec_driver_sql("SELECT decision_id FROM follow_ups WHERE id=2").scalar() == 1
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []


def test_decision_lifecycle_keeps_history(client, owner_headers, viewer_headers):
    with SessionLocal() as db:
        owner = db.query(User).filter_by(email="owner@dayribbon.demo").one()
        analysis = AnalysisResult(company_id=owner.company_id, analysis_type="strategy", title="저장 분석",
                                 details={"report_schema_version": "1.2", "analysis": {"strategies": [{"strategy_id": "S1"}]}})
        db.add(analysis)
        db.flush()
        meeting = StrategyMeeting(company_id=owner.company_id, analysis_result_id=analysis.id,
                                  strategy_id="S1", created_by=owner.id)
        db.add(meeting)
        db.flush()
        aid, mid = analysis.id, meeting.id
        db.commit()

    saved = client.post("/api/decisions", headers=owner_headers, json={
        "meeting_id": mid, "decision": "수용", "status": "진행 중", "reason": "저장 사유", "title": "진행 안건",
    }).json()
    key = saved["id"]
    task = client.post("/api/follow-ups", headers=owner_headers, json={"decision_id": key, "title": "미완료 과제"}).json()
    path = f"/api/decisions/{key}"
    reloaded = client.get(path, headers=viewer_headers).json()
    assert (reloaded["analysis_result_id"], reloaded["strategy_id"], reloaded["meeting_id"]) == (aid, "S1", mid)
    assert reloaded["reason"] == "저장 사유" and reloaded["follow_ups"][0]["id"] == task["id"]

    patch = {"status": "처리 완료"}
    rejected = client.patch(path, headers=owner_headers, json=patch)
    assert rejected.status_code == 409 and rejected.json()["detail"]["count"] == 1
    completed = client.patch(path, headers=owner_headers, json={**patch, "confirm_incomplete": True}).json()
    assert completed["status"] == "처리 완료" and completed["decision"] == "수용"
    assert completed["follow_ups"][0]["status"] == "등록"
    assert client.delete(path, headers=viewer_headers).status_code == 403
    assert client.delete(path, headers=owner_headers).json()["deleted"] is True
    assert client.get(path, headers=owner_headers).status_code == 404
    assert all(d["id"] != key for d in client.get("/api/decisions", headers=owner_headers).json()["items"])
    assert client.patch(f"/api/follow-ups/{task['id']}", headers=owner_headers, json={"status": "완료"}).status_code == 404

    from app.models import Decision, FollowUp
    with SessionLocal() as db:
        record = db.get(Decision, key)
        assert record.deleted_at and record.meeting_id == mid and record.status == "처리 완료"
        assert db.get(FollowUp, task["id"]).decision_id == key
        assert db.query(AuditLog).filter_by(action="DECISION_DELETE", target_id=str(key)).count() == 1

    migration = run_path(str(Path(__file__).resolve().parents[1] / "alembic/versions/cef3d127a9b4_decision_soft_delete.py"))
    with create_engine("sqlite://").begin() as connection:
        connection.exec_driver_sql("CREATE TABLE decisions (id INTEGER PRIMARY KEY, title TEXT)")
        connection.exec_driver_sql("INSERT INTO decisions VALUES (1, 'saved')")
        with Operations.context(MigrationContext.configure(connection)):
            migration["upgrade"]()
        assert tuple(connection.exec_driver_sql("SELECT title, deleted_at FROM decisions").one()) == ("saved", None)


def test_decision_status_combo_validation(client, owner_headers):
    # 미결정 + 진행 중/처리 완료, 미채택 + 진행 중 조합은 생성·수정 모두 차단한다.
    bad = client.post("/api/decisions", headers=owner_headers, json={"title": "모순", "status": "진행 중"})
    assert bad.status_code == 409
    bad = client.post("/api/decisions", headers=owner_headers,
                      json={"title": "모순", "decision": "보류", "status": "진행 중"})
    assert bad.status_code == 409
    bad = client.post("/api/decisions", headers=owner_headers,
                      json={"title": "모순", "status": "처리 완료"})
    assert bad.status_code == 409

    saved = client.post("/api/decisions", headers=owner_headers, json={"title": "정상 안건"}).json()
    assert saved["decision"] == "" and saved["status"] == "검토 대기"
    path = f"/api/decisions/{saved['id']}"
    # 미결정 상태로 진행 중 전환 차단
    assert client.patch(path, headers=owner_headers, json={"status": "진행 중"}).status_code == 409
    # 미결정 상태로 처리 완료 전환 차단
    assert client.patch(path, headers=owner_headers,
                        json={"status": "처리 완료", "confirm_incomplete": True}).status_code == 409
    # 채택은 decision+status 일괄 전환으로만 가능
    adopted = client.patch(path, headers=owner_headers, json={"decision": "수용", "status": "진행 중"})
    assert adopted.status_code == 200 and adopted.json()["status"] == "진행 중"
    # 채택 후 보류는 검토 대기로 되돌아간다(단일 PATCH)
    held = client.patch(path, headers=owner_headers, json={"decision": "보류", "status": "검토 대기"})
    assert held.status_code == 200 and held.json()["status"] == "검토 대기"
    # 기각은 처리 완료로 종결된다
    rejected = client.patch(path, headers=owner_headers, json={"decision": "미수용", "status": "처리 완료"})
    assert rejected.status_code == 200 and rejected.json()["status"] == "처리 완료"
    # 완료 후 재검토(재개)는 검토 중으로 되돌린다
    reopened = client.patch(path, headers=owner_headers, json={"decision": "", "status": "검토 중"})
    assert reopened.status_code == 200 and reopened.json()["decision"] == ""


def test_completed_decision_follow_ups_are_read_only(client, owner_headers):
    # 처리 완료 안건은 조회 전용 — 후속 조치 신규 등록·수정·삭제를 모두 차단한다.
    saved = client.post("/api/decisions", headers=owner_headers,
                        json={"title": "완료 안건", "decision": "수용", "status": "진행 중"}).json()
    key = saved["id"]
    task = client.post("/api/follow-ups", headers=owner_headers,
                       json={"decision_id": key, "title": "실행 과제"}).json()
    done = client.patch(f"/api/decisions/{key}", headers=owner_headers,
                        json={"status": "처리 완료", "confirm_incomplete": True})
    assert done.status_code == 200
    assert client.post("/api/follow-ups", headers=owner_headers,
                       json={"decision_id": key, "title": "추가 과제"}).status_code == 409
    assert client.patch(f"/api/follow-ups/{task['id']}", headers=owner_headers,
                        json={"status": "완료"}).status_code == 409
    assert client.delete(f"/api/follow-ups/{task['id']}", headers=owner_headers).status_code == 409
    # 처리 재개 후에는 다시 변경 가능하다.
    assert client.patch(f"/api/decisions/{key}", headers=owner_headers,
                        json={"status": "진행 중"}).status_code == 200
    assert client.patch(f"/api/follow-ups/{task['id']}", headers=owner_headers,
                        json={"status": "진행 중"}).status_code == 200


def test_follow_up_delete(client, owner_headers):
    task = client.post("/api/follow-ups", headers=owner_headers, json={"title": "독립 과제"}).json()
    response = client.delete(f"/api/follow-ups/{task['id']}", headers=owner_headers)
    assert response.status_code == 200 and response.json()["deleted"] is True
    standalone = client.get("/api/decisions", headers=owner_headers).json()["standalone_follow_ups"]
    assert all(t["id"] != task["id"] for t in standalone)
    with SessionLocal() as db:
        assert db.query(AuditLog).filter_by(action="FOLLOWUP_DELETE", target_id=str(task["id"])).count() == 1
