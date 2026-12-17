"""의사결정 및 후속 조치 관리."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import audit, get_current_user, require_admin, require_write
from ..models import AnalysisResult, Decision, FollowUp, MeetingSimulation, SimulationRun, StrategyMeeting, User, utcnow
from ..schemas import DecisionCreate, DecisionLinks, DecisionUpdate, FollowUpCreate, FollowUpUpdate
from ..services.simulation_links import can_read_run, summarize
from ..services.strategy_meeting import load_context_snapshot

router = APIRouter(prefix="/api", tags=["decisions"])

DECISION_STATUSES = {"검토 대기", "검토 중", "진행 중", "수용", "보류", "미수용", "처리 완료"}
DECISIONS = {"수용", "보류", "미수용"}
FU_STATUSES = {"등록", "진행 중", "완료"}


def _owned(db, model, record_id, user, label):
    query = db.query(model).filter_by(id=record_id, company_id=user.company_id)
    if model is Decision:
        query = query.filter(Decision.deleted_at.is_(None))
    row = query.first()
    if row is None:
        raise HTTPException(404, f"{label} 기록을 찾을 수 없습니다.")
    return row


def _strategy(analysis, strategy_id):
    if not analysis or not strategy_id:
        return None
    return next((item for item in (analysis.details or {}).get("analysis", {}).get("strategies", [])
                 if item.get("strategy_id") == strategy_id), None)


def _context(db, user, refs):
    run = _owned(db, SimulationRun, refs.simulation_id, user, "시뮬레이션") if refs.simulation_id else None
    if run and not can_read_run(db, user, run):
        raise HTTPException(404, "시뮬레이션 기록을 찾을 수 없습니다.")
    origin_meeting = (run.inputs or {}).get("meeting_id") if run else None
    meeting_id = refs.meeting_id or origin_meeting
    meeting = _owned(db, StrategyMeeting, meeting_id, user, "회의") if meeting_id else None
    if run and meeting and (origin_meeting not in (None, meeting.id) or
                            (origin_meeting is None and db.get(MeetingSimulation, (meeting.id, run.id)) is None)):
        raise HTTPException(409, "이 회의에 연결된 시뮬레이션이 아닙니다.")
    analysis_id = refs.analysis_result_id or (meeting.analysis_result_id if meeting else None) or (run.analysis_result_id if run else None)
    strategy_id = refs.strategy_id or (meeting.strategy_id if meeting else None) or (run.strategy_id if run else None)
    if any((row.analysis_result_id, row.strategy_id) != (analysis_id, strategy_id)
           for row in (meeting, run) if row is not None):
        raise HTTPException(409, "연결된 분석 또는 전략이 일치하지 않습니다.")
    analysis = _owned(db, AnalysisResult, analysis_id, user, "분석") if analysis_id else None
    strategy = _strategy(analysis, strategy_id)
    if strategy_id and not strategy:
        raise HTTPException(404, "연결할 추천 전략을 찾을 수 없습니다.")
    details = (analysis.details or {}) if analysis else {}
    issues = [item.get("title") for item in details.get("analysis", {}).get("key_issues", [])
              if item.get("issue_id") in (strategy or {}).get("issue_ids", []) and item.get("title")]
    evidence = []
    if strategy and analysis:
        try:
            snapshot = load_context_snapshot(analysis) or {}
        except (HTTPException, OSError, ValueError):
            snapshot = {}
        indexed = {row.get("id"): row for row in snapshot.get("evidence", {}).values() if isinstance(row, dict)}
        for ref in strategy.get("evidence_ids", []):
            row = indexed.get(ref, {})
            evidence.append({"id": ref, "source": row.get("source"), "unit": row.get("unit"),
                             "value": row.get("value") if isinstance(row.get("value"), (int, float)) else None})
    return {
        "links": {"analysis_result_id": analysis_id, "strategy_id": strategy_id,
                  "meeting_id": meeting.id if meeting else None, "simulation_id": run.id if run else None},
        "analysis_title": analysis.title if analysis else None,
        "analysis_as_of": analysis.basis_date if analysis else None,
        "executive_analysis": bool(analysis and analysis.analysis_type == "strategy" and details.get("report_schema_version")),
        "strategy": strategy, "issues": issues, "evidence": evidence,
        "simulation": summarize(run) if run else None,
    }


def _fu(f):
    return {key: getattr(f, key) for key in ("id", "decision_id", "title", "status", "assignee",
            "due_date", "description", "result", "kpi", "target", "created_at")}


def d_dict(d, db):
    a = db.get(AnalysisResult, d.analysis_result_id) if d.analysis_result_id else None
    if a and a.company_id != d.company_id:
        a = None
    strategy = _strategy(a, d.strategy_id)
    fields = ("id", "title", "analysis_result_id", "strategy_id", "meeting_id", "simulation_id",
              "status", "decision", "reason", "execution_plan", "assignee", "due_date", "created_by", "created_at", "updated_at")
    return {**{key: getattr(d, key) for key in fields},
            "analysis_title": a.title if a else "(분석 미연결)",
            "analysis_type": a.analysis_type if a else "",
            "strategy_name": strategy.get("name") if strategy else None,
            "follow_ups": [_fu(f) for f in d.follow_ups if f.company_id == d.company_id]}


def _validate(data, *, follow_up=False):
    if data.get("status") is not None and data["status"] not in (FU_STATUSES if follow_up else DECISION_STATUSES):
        raise HTTPException(400, "올바르지 않은 상태입니다.")
    if data.get("decision") and data["decision"] not in DECISIONS:
        raise HTTPException(400, "결정은 수용/보류/미수용 중 하나여야 합니다.")
    if data.get("due_date"):
        try:
            data["due_date"] = date.fromisoformat(data["due_date"]).isoformat()
        except ValueError:
            raise HTTPException(422, "올바른 기한을 입력하세요.")
    if follow_up and "title" in data and not data["title"].strip():
        raise HTTPException(422, "실행 과제명을 입력하세요.")


def _validate_combo(data, current=None):
    # 모순 상태 최소 차단 — decision·status 변경 요청의 결과 조합만 검사한다.
    # 레거시 레코드의 다른 필드 수정은 제한하지 않는다.
    decision = data.get("decision", getattr(current, "decision", "") or "") or ""
    status = data.get("status", getattr(current, "status", "") or "") or ""
    if status == "진행 중" and decision != "수용":
        raise HTTPException(409, "채택(수용)된 안건만 실행 진행 단계로 변경할 수 있습니다.")
    if status == "처리 완료" and not decision:
        raise HTTPException(409, "채택·보류·기각 결정 후 처리 완료할 수 있습니다.")


@router.get("/decisions")
def list_decisions(status: str | None = None, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    q = db.query(Decision).filter(Decision.company_id == user.company_id, Decision.deleted_at.is_(None))
    q = q.options(selectinload(Decision.follow_ups))
    if status:
        q = q.filter(Decision.status == status)
    rows = q.order_by(Decision.created_at.desc(), Decision.id.desc()).all()
    standalone = db.query(FollowUp).filter_by(company_id=user.company_id, decision_id=None).all()
    return {"items": [d_dict(d, db) for d in rows], "standalone_follow_ups": [_fu(f) for f in standalone],
            "statuses": sorted(DECISION_STATUSES), "decisions": sorted(DECISIONS)}


@router.get("/decisions/context")
def decision_context(refs: DecisionLinks = Depends(), user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    return _context(db, user, refs)


@router.get("/decisions/{decision_id}")
def get_decision(decision_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _owned(db, Decision, decision_id, user, "의사결정")
    return d_dict(d, db)


@router.post("/decisions")
def create_decision(body: DecisionCreate, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    data = body.model_dump()
    _validate(data)
    _validate_combo(data)
    context = _context(db, user, body)
    data.update(context["links"])
    d = Decision(company_id=user.company_id, **data, created_by=user.name)
    db.add(d)
    db.flush()
    audit(db, user, "DECISION_CREATE", "decision", d.id, f"{d.status}/{d.decision} — {d.reason[:100]}")
    db.commit()
    return d_dict(d, db)


@router.patch("/decisions/{decision_id}")
def update_decision(decision_id: int, body: DecisionUpdate,
                    user: User = Depends(require_admin), db: Session = Depends(get_db)):
    d = _owned(db, Decision, decision_id, user, "의사결정")
    data = body.model_dump(exclude_unset=True, exclude_none=True)
    confirmed = data.pop("confirm_incomplete", False)
    _validate(data)
    if "status" in data or "decision" in data:
        _validate_combo(data, d)
    if data.get("status") == "처리 완료" and d.status != "처리 완료" and not confirmed:
        remaining = db.query(FollowUp).filter(
            FollowUp.decision_id == d.id, FollowUp.company_id == user.company_id, FollowUp.status != "완료").count()
        if remaining:
            raise HTTPException(409, detail={"message": f"미완료 후속 조치가 {remaining}건 남아 있습니다.",
                                            "code": "incomplete_follow_ups", "count": remaining})
    for key, value in data.items():
        setattr(d, key, value)
    audit(db, user, "DECISION_UPDATE", "decision", d.id, str(data))
    db.commit()
    return d_dict(d, db)


@router.delete("/decisions/{decision_id}")
def delete_decision(decision_id: int, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    d = _owned(db, Decision, decision_id, user, "의사결정")
    d.deleted_at = utcnow()
    audit(db, user, "DECISION_DELETE", "decision", d.id, d.title)
    db.commit()
    return {"id": d.id, "deleted": True}


@router.post("/follow-ups")
def create_followup(body: FollowUpCreate, user: User = Depends(require_write), db: Session = Depends(get_db)):
    if body.decision_id is not None:
        decision = _owned(db, Decision, body.decision_id, user, "의사결정")
        if decision.status == "처리 완료":
            raise HTTPException(409, "처리 완료된 안건에는 후속 조치를 등록할 수 없습니다. 처리 재개 후 등록하세요.")
    data = body.model_dump(exclude={"analysis_result_id"})
    _validate(data, follow_up=True)
    f = FollowUp(company_id=user.company_id, created_by=user.name, **data)
    db.add(f)
    db.flush()
    audit(db, user, "FOLLOWUP_CREATE", "follow_up", f.id, f.title)
    db.commit()
    return _fu(f)


@router.patch("/follow-ups/{fu_id}")
def update_followup(fu_id: int, body: FollowUpUpdate,
                    user: User = Depends(require_write), db: Session = Depends(get_db)):
    f = _owned(db, FollowUp, fu_id, user, "후속 조치")
    if f.decision_id is not None:
        # 처리 완료 안건은 조회 전용 — 후속 조치 변경이 필요하면 안건을 먼저 처리 재개한다.
        if _owned(db, Decision, f.decision_id, user, "의사결정").status == "처리 완료":
            raise HTTPException(409, "처리 완료된 안건의 후속 조치는 변경할 수 없습니다. 안건을 처리 재개하세요.")
    data = body.model_dump(exclude_unset=True, exclude_none=True)
    _validate(data, follow_up=True)
    for key, value in data.items():
        setattr(f, key, value)
    audit(db, user, "FOLLOWUP_UPDATE", "follow_up", f.id, str(data))
    db.commit()
    return _fu(f)


@router.delete("/follow-ups/{fu_id}")
def delete_followup(fu_id: int, user: User = Depends(require_write), db: Session = Depends(get_db)):
    # 잘못 등록한 후속 조치 제거 — FollowUp은 별도 삭제 컬럼이 없어 물리 삭제한다.
    f = _owned(db, FollowUp, fu_id, user, "후속 조치")
    if f.decision_id is not None:
        if _owned(db, Decision, f.decision_id, user, "의사결정").status == "처리 완료":
            raise HTTPException(409, "처리 완료된 안건의 후속 조치는 삭제할 수 없습니다. 안건을 처리 재개하세요.")
    audit(db, user, "FOLLOWUP_DELETE", "follow_up", f.id, f.title)
    db.delete(f)
    db.commit()
    return {"id": f.id, "deleted": True}
