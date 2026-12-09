"""기업별 AI 경영전략 회의실 API."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..database import get_db
from ..deps import get_current_user, WRITE_ROLES
from ..models import MeetingSimulation, Membership, SimulationRun, StrategyMeeting, StrategyMessage, User
from ..services import strategy_meeting as service
from ..services import simulation_links, strategy_questions

router = APIRouter(prefix="/api/strategy-meetings", tags=["strategy meetings"])


class CreateMeeting(BaseModel):
    analysis_result_id: int | None = Field(default=None, gt=0)
    strategy_id: str | None = Field(default=None, min_length=1, max_length=100)


class SendMessage(BaseModel):
    content: str = Field(min_length=1, max_length=8000)
    simulation_ids: list[int] = Field(default_factory=list, max_length=20)

    @field_validator("content")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("질문을 입력하세요.")
        return value.strip()


def membership(db, user, write=False):
    member = db.query(Membership).filter_by(user_id=user.id, company_id=user.company_id).first()
    if not user.company_id or member is None:
        raise HTTPException(403, "활성 기업에 소속되어 있지 않습니다.")
    if write and (member.role not in WRITE_ROLES or user.role not in WRITE_ROLES):
        raise HTTPException(403, "읽기 전용 권한입니다.")


def get_meeting(db, user, meeting_id):
    record = db.query(StrategyMeeting).filter_by(id=meeting_id, company_id=user.company_id).first()
    if record is None:
        raise HTTPException(404, "회의를 찾을 수 없습니다.")
    return record


def header(record):
    return {"id": record.id, "analysis_result_id": record.analysis_result_id,
            "strategy_id": record.strategy_id, "created_at": record.created_at,
            "created_by": record.created_by, "generating": record.busy}


def detail(db, user, record):
    analysis = service.analysis_for(db, user.company_id, record.analysis_result_id)
    messages = db.query(StrategyMessage).filter_by(meeting_id=record.id).order_by(StrategyMessage.id).all()
    simulations = simulation_links.meeting_runs(db, user, record)
    return {**header(record), "as_of": analysis.basis_date,
            "financial_period": analysis.details.get("financial_period"),
            "strategies": analysis.details["analysis"].get("strategies", []),
            "key_issues": analysis.details["analysis"].get("key_issues", []),
            "selected_strategy": service.selected_strategy(analysis, record.strategy_id),
            "simulations": simulations,
            "messages": [{"id": m.id, "role": m.role, "content": m.content, "status": m.status,
                          "created_by": m.created_by, "created_at": simulation_links.utc_timestamp(m.created_at),
                          "simulation_ids": simulation_links.message_simulation_ids(m, simulations),
                          "metadata": m.metadata_json} for m in messages]}


@router.post("", status_code=201)
def create(body: CreateMeeting, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    membership(db, user, True)
    analysis = service.analysis_for(db, user.company_id, body.analysis_result_id)
    service.selected_strategy(analysis, body.strategy_id)
    record = StrategyMeeting(company_id=user.company_id, analysis_result_id=analysis.id,
                             strategy_id=body.strategy_id, created_by=user.id)
    db.add(record); db.commit(); db.refresh(record)
    return detail(db, user, record)


@router.get("")
def listing(limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0),
            user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    membership(db, user)
    has_messages = db.query(StrategyMessage.id).filter(
        StrategyMessage.meeting_id == StrategyMeeting.id).exists()
    q = db.query(StrategyMeeting).filter(StrategyMeeting.company_id == user.company_id, has_messages)
    return {"items": [header(r) for r in q.order_by(StrategyMeeting.id.desc()).offset(offset).limit(limit)],
            "total": q.count()}


@router.get("/analyses/{analysis_id}/questions")
def get_questions(analysis_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    membership(db, user)
    record = service.analysis_for(db, user.company_id, analysis_id)
    return strategy_questions.saved_questions(db, record)


@router.post("/analyses/{analysis_id}/questions")
def generate_questions(analysis_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    membership(db, user, True)
    record = service.analysis_for(db, user.company_id, analysis_id)
    return strategy_questions.generate(db, record)


@router.get("/{meeting_id}")
def get(meeting_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    membership(db, user)
    return detail(db, user, get_meeting(db, user, meeting_id))


@router.post("/{meeting_id}/messages")
def send(meeting_id: int, body: SendMessage, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    membership(db, user, True)
    record = get_meeting(db, user, meeting_id)
    analysis = service.analysis_for(db, user.company_id, record.analysis_result_id)
    service.send(db, record, analysis, user, body.content, body.simulation_ids)
    db.refresh(record)
    return detail(db, user, record)


@router.put("/{meeting_id}/simulations/{simulation_id}")
def attach_simulation(meeting_id: int, simulation_id: int, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    membership(db, user, True)
    run = db.get(SimulationRun, simulation_id)
    if run is None or not simulation_links.can_read_run(db, user, run):
        raise HTTPException(404, "저장된 시뮬레이션을 찾을 수 없습니다.")
    meeting = simulation_links.checked_meeting(db, user, meeting_id, run.analysis_result_id, run.strategy_id)
    if run.inputs.get("meeting_id") not in (None, meeting.id):
        raise HTTPException(409, "다른 회의에서 실행한 결과입니다.")
    key = (meeting.id, run.id)
    if db.get(MeetingSimulation, key) is None:
        db.add(MeetingSimulation(meeting_id=meeting.id, simulation_id=run.id))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if db.get(MeetingSimulation, key) is None:
                raise
    return simulation_links.summarize(run, db.get(MeetingSimulation, key).created_at)
