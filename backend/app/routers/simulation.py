"""위험 영향 시뮬레이션"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import WRITE_ROLES, get_current_user
from ..models import Company, MeetingSimulation, Membership, SimulationRun, User
from ..schemas import SimulationParams
from ..services.simulation import run_simulation
from ..services import simulation_links, simulation_scenarios as scenarios, simulation_strategy, strategy_meeting

router = APIRouter(prefix="/api/simulation", tags=["simulation"])

SEVERITY_DESC = {
    "정상": "영향이 연간 영업이익의 3% 미만 — 지속 모니터링 수준",
    "관심": "영향이 3~7% — 분기 내 대응 계획 수립 권장",
    "주의": "영향이 7~15% — 원가·결제 정책 조정 검토 필요",
    "위험": "영향이 15~30% — 경영진 보고 및 대응 시나리오 수립 필요",
    "심각": "영향이 30% 이상 — 즉시 대응 계획 수립 필요",
}


@router.get("/presets")
def presets(user: User = Depends(get_current_user)):
    return {
        "defaults": SimulationParams().model_dump(),
        "presets": [
            {"name": "환율 급등 시나리오", "params": {"fx_change_pct": 5.0}},
            {"name": "금리 인상 시나리오", "params": {"rate_change_pct": 1.0}},
            {"name": "원자재 가격 상승 시나리오", "params": {"material_change_pct": 10.0}},
            {"name": "수요 둔화 시나리오", "params": {"revenue_change_pct": -8.0}},
            {"name": "복합 위기 시나리오", "params": {"fx_change_pct": 4.0, "rate_change_pct": 0.75,
                                                    "material_change_pct": 8.0, "revenue_change_pct": -5.0}},
        ],
        "severity_rules": SEVERITY_DESC,
    }


@router.post("/run")
def simulate(body: SimulationParams, user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    _membership(db, user)
    return run_simulation(db, user.company_id, body)


def _membership(db, user, save=False):
    member = db.query(Membership).filter_by(company_id=user.company_id, user_id=user.id).first()
    if member is None or not user.company_id:
        raise HTTPException(403, "활성 기업에 소속되어 있지 않습니다.")
    if save and (member.role not in WRITE_ROLES or user.role not in WRITE_ROLES):
        raise HTTPException(403, "이 계정은 시뮬레이션을 저장할 수 없습니다.")


def _strategy_link(db, user, analysis_id, strategy_id, meeting_id):
    if meeting_id:
        # 지정되지 않은 참조는 회의에 저장된 것으로 보충한다(불일치·권한 검증은 유지).
        meeting = simulation_links.checked_meeting(db, user, meeting_id, analysis_id, strategy_id)
        analysis_id = meeting.analysis_result_id if analysis_id is None else analysis_id
        strategy_id = meeting.strategy_id if strategy_id is None else strategy_id
    if strategy_id and analysis_id is None:
        raise HTTPException(422, "전략의 분석 결과를 지정하세요.")
    if not analysis_id:
        return None, None
    analysis = strategy_meeting.analysis_for(db, user.company_id, analysis_id)
    strategy = strategy_meeting.selected_strategy(analysis, strategy_id)
    issue_ids = set((strategy or {}).get("issue_ids", ()))
    issues = [issue["title"] for issue in analysis.details["analysis"].get("key_issues", ())
              if issue.get("issue_id") in issue_ids and issue.get("title")]
    return {"analysis_result_id": analysis.id, "strategy_id": strategy_id, "meeting_id": meeting_id,
            "analysis_as_of": analysis.basis_date, "name": strategy["name"] if strategy else analysis.title,
            "problem": (strategy or {}).get("problem"), "issues": issues}, strategy


def _preferred_kind(strategy):
    if not strategy:
        return "cash"
    kinds = {"cash_flow": "cash", "liquidity": "cash", "lending": "cash",
             "inventory": "inventory", "purchasing": "inventory", "production": "inventory",
             "foreign_exposure": "external", "external_environment": "external", "sales": "external"}
    return next((kinds[ref.split(":", 1)[0]] for ref in strategy.get("evidence_ids", ())
                 if ref.split(":", 1)[0] in kinds), "cash")


def _calculate(db, user, inputs, strategy_ref):
    return {**scenarios.calculate(db, user, inputs), "kind": inputs.kind,
            "strategy": strategy_ref, "company": db.get(Company, user.company_id).name,
            "inputs": inputs.model_dump(mode="json")}


@router.get("/baseline")
def baseline(kind: scenarios.Kind | None = None, material_id: str | None = Query(default=None, max_length=120),
             scope: scenarios.Scope | None = None,
             analysis_result_id: int | None = Query(default=None, gt=0),
             strategy_id: str | None = Query(default=None, max_length=100),
             meeting_id: int | None = Query(default=None, gt=0),
             user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _membership(db, user)
    ref, strategy = _strategy_link(db, user, analysis_result_id, strategy_id, meeting_id)
    link = {"analysis_result_id": analysis_result_id, "strategy_id": strategy_id, "meeting_id": meeting_id}
    snapshot = None
    recommendation = None
    if strategy:
        record = strategy_meeting.analysis_for(db, user.company_id, analysis_result_id)
        try:
            snapshot = strategy_meeting.load_context_snapshot(record)
        except (HTTPException, OSError, ValueError):
            pass  # 원본 근거를 검증하지 못했으면 직접 선택하도록 한다.
        stored = strategy.get("simulation_recommendation")
        if isinstance(stored, dict) and stored.get("as_of") == ref["analysis_as_of"] and snapshot:
            recommendation = simulation_strategy.recommendation_inputs(
                db, user, {k: v for k, v in stored.items() if k != "as_of"}, strategy,
                snapshot.get("simulation_targets") or [], ref["analysis_as_of"])
    raw = (strategy or {}).get("simulation_inputs")
    proposed = recommendation[1] if recommendation else None
    if not proposed and isinstance(raw, dict) and ref and raw.get("as_of") == ref["analysis_as_of"]:
        try:
            proposed = TypeAdapter(scenarios.ScenarioInputs).validate_python(
                {**{key: value for key, value in raw.items() if key != "as_of"}, **link})
        except ValidationError:
            pass
    kind = kind or (proposed.kind if proposed else _preferred_kind(strategy))
    proposal_verified = False
    if (proposed and proposed.kind == kind and material_id is None and scope is None
            and (kind != "inventory" or proposed.material_id)):
        try:
            checked = scenarios.calculate(db, user, proposed)
            proposal_verified = checked.get("from") == ref["analysis_as_of"] and checked["status"] == "available"
        except HTTPException:
            pass
    if kind == "inventory":
        inputs = scenarios.InventoryInputs(material_id=proposed.material_id if proposal_verified else material_id,
                                            scope=proposed.scope if proposal_verified else scope or "all_planned", **link)
    else:
        inputs = (scenarios.CashInputs if kind == "cash" else scenarios.ExternalInputs)(**link)
    result = _calculate(db, user, inputs, ref)
    if proposal_verified and result.get("from") == ref["analysis_as_of"]:
        result["initial_inputs"] = proposed.model_dump(mode="json", exclude=set(link))
        if recommendation:
            result["recommendation_reason"] = recommendation[0].reason
    elif strategy and result["status"] == "available":
        related_issues = [issue for issue in record.details["analysis"].get("key_issues", ())
                          if issue.get("issue_id") in strategy.get("issue_ids", ())]
        targets = simulation_strategy.legacy_targets(strategy, snapshot, result, related_issues)
        if kind == "inventory" and not material_id:
            material = targets.get("material_id")
            if material:
                if result["options"]["material_id"] != material:
                    result = _calculate(db, user, inputs.model_copy(update={"material_id": material}), ref)
                if result["status"] == "available":
                    valid_receipts = {item["id"] for item in result["options"]["receipts"]}
                    if targets.get("receipt_id") not in valid_receipts:
                        targets.pop("receipt_id", None)
            else:
                # 계산 엔진의 기본 항목은 선택 목록을 만드는 데만 사용한다.
                result = {"status": "selection_required", "kind": kind, "strategy": ref, "from": result["from"],
                          "choices": result["options"]["materials"], "scope": inputs.scope}
        if kind == "inventory" and material_id and targets.get("material_id") != material_id:
            targets = {}
        if targets:
            result["initial_targets"] = targets
    return result


@router.post("/scenarios")
def scenario(body: scenarios.ScenarioInputs, save: bool = False,
             user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _membership(db, user, save)
    ref, _ = _strategy_link(db, user, body.analysis_result_id, body.strategy_id, body.meeting_id)
    result = _calculate(db, user, body, ref)
    if save and result["status"] in {"available", "partial"}:
        stored = SimulationRun(company_id=user.company_id, created_by=user.id, kind=body.kind,
                               analysis_result_id=body.analysis_result_id, strategy_id=body.strategy_id,
                               inputs=result["inputs"], result=result)
        db.add(stored)
        db.commit()
        db.refresh(stored)
        return {**result, "id": stored.id}
    return result


@router.get("/history")
def history(analysis_result_id: int | None = Query(default=None, gt=0),
            strategy_id: str | None = Query(default=None, max_length=100),
            user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _membership(db, user)
    query = db.query(SimulationRun).filter_by(company_id=user.company_id)
    if analysis_result_id is not None:
        query = query.filter_by(analysis_result_id=analysis_result_id)
    if strategy_id:
        query = query.filter_by(strategy_id=strategy_id)
    if not simulation_links.can_read_erp(db, user):
        query = query.filter(SimulationRun.kind == "external",
                             SimulationRun.result["uses_erp_snapshot"].as_boolean().is_not(True))
    return [{"id": row.id, "kind": row.kind, "created_at": row.created_at,
             "as_of": row.result.get("from"), "strategy": row.result.get("strategy")}
            for row in query.order_by(SimulationRun.id.desc()).limit(30)]


@router.get("/history/{run_id}")
def saved(run_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _membership(db, user)
    row = db.query(SimulationRun).filter_by(id=run_id, company_id=user.company_id).first()
    if not row or not simulation_links.can_read_run(db, user, row):
        raise HTTPException(404, "저장된 시뮬레이션을 찾을 수 없습니다.")
    attached = [m.meeting_id for m in db.query(MeetingSimulation)
                .filter_by(simulation_id=row.id).all()]
    return {**row.result, "id": row.id, "created_at": row.created_at,
            "meeting_ids": attached}
