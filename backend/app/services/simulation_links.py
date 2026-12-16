"""회의에 저장한 시뮬레이션을 연결하고 상담용 요약을 만든다."""
from datetime import datetime, timezone
import re

from fastapi import HTTPException

from ..models import MeetingSimulation, SimulationRun, StrategyMeeting, StrategyMessage
from .erp_demo_provider import authorize_demo_erp


def utc_timestamp(value):
    if value is None:
        return None
    # 기존 ORM 시각은 UTC를 시간대 정보 없이 저장한다.
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def mentioned_ids(content):
    return {int(ref) for ref in re.findall(
        r"(?:시뮬레이션|\bsimulation)\s*#\s*([1-9][0-9]{0,18})(?![0-9A-Za-z_-])", content, re.I)}


def message_simulation_ids(message, attached):
    if message.created_at is None:
        return []
    recorded = (message.metadata_json or {}).get("simulation_ids", [])
    refs = set(recorded or []) | mentioned_ids(message.content)
    created_at = message.created_at.replace(tzinfo=message.created_at.tzinfo or timezone.utc)
    return sorted(s["simulation_id"] for s in attached if s["simulation_id"] in refs
                  and s["attached_at"] and datetime.fromisoformat(s["attached_at"]) <= created_at)


def can_read_erp(db, user):
    try:
        authorize_demo_erp(db, user)
        return True
    except HTTPException:
        return False


def can_read_run(db, user, run):
    return run.company_id == user.company_id and (
        (run.kind == "external" and not run.result.get("uses_erp_snapshot")) or can_read_erp(db, user))


def checked_meeting(db, user, meeting_id, analysis_id, strategy_id):
    meeting = db.query(StrategyMeeting).filter_by(id=meeting_id, company_id=user.company_id).first()
    if meeting is None:
        raise HTTPException(404, "연결할 회의를 찾을 수 없습니다.")
    # URL·본문이 분석·전략을 지정하지 않으면 회의에 저장된 참조를 기준으로 삼는다 —
    # 지정된 값이 있으면 회의와 일치하는지 그대로 검증한다.
    if (analysis_id is not None and meeting.analysis_result_id != analysis_id) or \
            (strategy_id is not None and meeting.strategy_id != strategy_id):
        raise HTTPException(409, "회의의 분석 또는 전략과 시뮬레이션이 일치하지 않습니다.")
    if not db.query(StrategyMessage.id).filter_by(meeting_id=meeting.id).first():
        raise HTTPException(409, "대화가 시작된 회의에 연결할 수 있습니다.")
    return meeting


def summarize(run, attached_at=None):
    data = run.result
    options = data.get("options") or {}
    target = next((row.get("name") for row in options.get("materials", [])
                   if row.get("id") == options.get("material_id")), None)
    return {"simulation_id": run.id, "kind": run.kind, "unit": data.get("unit"),
            "attached_at": utc_timestamp(attached_at), "target": target,
            "as_of": data.get("from"), "end": data.get("to"), "months": data.get("months"),
            "source": data.get("source"), "generated_data": data.get("generated_data"),
            "conditions": run.inputs, "changes": data.get("changes"), "threshold": data.get("threshold"),
            "baseline": data.get("baseline"), "changed": data.get("changed"), "deltas": data.get("deltas"),
            "bases": data.get("bases"), "base_sources": data.get("base_sources"),
            "variable_ratio": data.get("variable_ratio"), "purchase_cost": data.get("purchase_cost"),
            "limitations": data.get("limitations")}


def meeting_runs(db, user, meeting):
    query = (db.query(SimulationRun, MeetingSimulation.created_at).join(MeetingSimulation, MeetingSimulation.simulation_id == SimulationRun.id)
             .filter(MeetingSimulation.meeting_id == meeting.id, SimulationRun.company_id == user.company_id,
                     SimulationRun.analysis_result_id == meeting.analysis_result_id,
                     SimulationRun.strategy_id == meeting.strategy_id)
             .order_by(MeetingSimulation.created_at.desc(), SimulationRun.id.desc()))
    if not can_read_erp(db, user):
        query = query.filter(SimulationRun.kind == "external",
                             SimulationRun.result["uses_erp_snapshot"].as_boolean().is_not(True))
    return [summarize(run, attached_at) for run, attached_at in query]
