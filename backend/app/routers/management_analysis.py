from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_write
from ..models import AnalysisResult, CompanyAnalysisSettings, Membership, User
from ..services.analysis_context import build_analysis_context
from ..services.ai_analysis_context import adopted_decisions, build_ai_analysis_context
from ..services.external_environment_analysis import build_external_environment_view
from ..services.finance_market_provider import FinanceMarketProvider
from ..services.management_analysis import build_management_analysis
from ..services.executive_analysis import analysis_display_ids, run_executive_analysis
from ..services.erp_provider_factory import select_erp_provider
from ..services.report_editor import _build_registries
from ..services.response_priority import assess_response_priority, tables_from_management_summary

router = APIRouter(prefix="/api/management-analysis", tags=["management analysis"])


@router.get("/summary")
def summary(as_of: date | None = None, include_external: bool = True, refresh: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.company_id:
        raise HTTPException(400, "활성 기업이 없습니다.")
    try:
        result = build_management_analysis(db, user, as_of.isoformat() if as_of else None, include_external, refresh)
        # 라이브 데이터로 동일 규칙의 대응 긴급도 파생 — KPI 분석 화면의 공통 상태 표시용.
        try:
            saved = db.get(CompanyAnalysisSettings, user.company_id)
            result["response_priority"] = assess_response_priority(
                tables_from_management_summary(result),
                saved.goals if saved else None,
                saved.risk_thresholds if saved else None,
                {}, result.get("as_of"))
        except Exception:
            result["response_priority"] = None
        return result
    except FileNotFoundError as exc:
        raise HTTPException(503, "ERP 시연 데이터가 없습니다.") from exc
    except ValueError as exc:
        raise HTTPException(503, "원천 데이터 계산에 실패했습니다.") from exc


@router.get("/ai-context")
def ai_context(as_of: date | None = None, refresh: bool = False,
               user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.company_id:
        raise HTTPException(400, "활성 기업이 없습니다.")
    if not db.query(Membership).filter_by(user_id=user.id, company_id=user.company_id).first():
        raise HTTPException(403, "활성 기업에 소속되어 있지 않습니다.")
    company_context = build_analysis_context(db, user.company_id)
    if company_context is None:
        raise HTTPException(404, "기업을 찾을 수 없습니다.")
    include_external = company_context["settings"]["data_preferences"].get("include_external") is not False
    try:
        summary_result = build_management_analysis(
            db, user, as_of.isoformat() if as_of else None,
            include_external=include_external, refresh=refresh,
            include_external_details=False, include_market_assets=False,
            include_trade_catalog=True,
        )
        return build_ai_analysis_context(company_context, summary_result, finance_available=include_external,
                                         management_decisions=adopted_decisions(db, user.company_id))
    except FileNotFoundError as exc:
        raise HTTPException(503, "ERP 시연 데이터가 없습니다.") from exc
    except ValueError as exc:
        raise HTTPException(503, "원천 데이터 계산에 실패했습니다.") from exc


def _executive_record(record):
    return {"id": record.id, "company_id": record.company_id, "as_of": record.basis_date,
            "created_at": record.created_at.isoformat() if record.created_at else None,
            "engine": record.engine, **record.details}


@router.get("/ai-analysis")
def get_ai_analysis(as_of: date | None = None, analysis_result_id: int | None = None,
                    user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if not user.company_id:
        raise HTTPException(400, "활성 기업이 없습니다.")
    query = db.query(AnalysisResult).filter_by(company_id=user.company_id,
                                                analysis_type="strategy")
    if as_of:
        query = query.filter_by(basis_date=as_of.isoformat())
    if analysis_result_id is not None:
        query = query.filter_by(id=analysis_result_id)
    record = next((item for item in query.order_by(AnalysisResult.created_at.desc()).all()
                   if isinstance((item.details or {}).get("analysis"), dict)
                   and (item.details or {}).get("report_schema_version")), None)
    if not record:
        raise HTTPException(404, "해당 기준일의 AI 종합 경영 분석 결과가 없습니다.")
    out = _executive_record(record)
    # 프론트가 기준일을 고를 때 사용할 Provider 권장 분석일을 함께 전달한다(읽기 전용).
    try:
        provider = select_erp_provider(db, user)
        meta = provider.metadata if provider else {}
    except Exception:
        meta = {}
    out["recommended_analysis_as_of"] = meta.get("analysis_as_of_date") or meta.get("erp_snapshot_as_of")
    # 불변 Context 스냅샷에서 registry를 결정론적으로 복원한다 — 화면의 그래프·근거는
    # 저장 당시 데이터로만 그려지고 최신 관리 분석 API로 대체되지 않는다.
    snap_rel = (record.details or {}).get("context_snapshot")
    snapshot = None
    if snap_rel:
        snap_path = (Path(__file__).resolve().parents[2] / str(snap_rel)).resolve()
        allowed = (Path(__file__).resolve().parents[2] / "data" / "executive_analysis_contexts").resolve()
        if snap_path.is_relative_to(allowed) and snap_path.is_file():
            snapshot = json.loads(snap_path.read_text(encoding="utf-8"))
    if isinstance(snapshot, dict):
        evidence_registry, _quantitative, kpis, charts, tables, finance_sources = _build_registries(
            snapshot, record.details["analysis"], record.id)
        out["chart_registry"] = charts
        out["table_registry"] = tables
        out["evidence_registry"] = evidence_registry
        out["finance_source_registry"] = finance_sources
        out["kpi_registry"] = {"items": kpis}
        out["data_limitations"] = list(snapshot.get("limitations") or [])
        out["snapshot_as_of"] = snapshot.get("as_of")
        out["erp_source"] = out.get("erp_source") or snapshot.get("erp_source")
        out["erp_indicator_support"] = snapshot.get("erp_indicator_support")
        # 그래프 기준선(목표·위험 임계값)도 분석 당시 설정값을 사용한다 — 최신 설정으로 대체하지 않음.
        out["goals"] = snapshot.get("goals")
        out["risk_thresholds"] = snapshot.get("risk_thresholds")
        # 저장 스냅샷에서 결정론적으로 파생한 대응 긴급도·우선순위(표시 전용 — 원본 분석 불변).
        try:
            out["response_priority"] = assess_response_priority(
                {t["name"]: t.get("data") for t in tables}, out["goals"], out["risk_thresholds"],
                record.details["analysis"], record.basis_date)
        except Exception:
            out["response_priority"] = None
    # 사용자 표시용 ID — KST 날짜 + 동일 날짜 생성 순번(내부 id는 그대로 유지).
    ids = analysis_display_ids(
        db.query(AnalysisResult.id, AnalysisResult.created_at)
          .filter_by(company_id=user.company_id, analysis_type="strategy")
          .order_by(AnalysisResult.created_at, AnalysisResult.id).all())
    out["display_id"] = ids.get(record.id)
    return out


@router.post("/ai-analysis")
def create_ai_analysis(as_of: date, reanalyze: bool = False,
                       user: User = Depends(require_write), db: Session = Depends(get_db)):
    if not user.company_id:
        raise HTTPException(400, "활성 기업이 없습니다.")
    company_context = build_analysis_context(db, user.company_id)
    if not company_context or not db.query(Membership).filter_by(
            user_id=user.id, company_id=user.company_id).first():
        raise HTTPException(403, "활성 기업에 소속되어 있지 않습니다.")
    if not company_context["company"].get("allow_external_ai"):
        raise HTTPException(403, "기업 설정에서 외부 AI 사용이 허용되지 않았습니다.")
    context_started = time.perf_counter()
    try:
        summary_result = build_management_analysis(
            db, user, as_of.isoformat(), include_external=True,
            include_external_details=False, include_market_assets=False,
            include_trade_catalog=True,
        )
        erp_src = summary_result.get("erp_source") or {}
        if (erp_src.get("provider") == "demo_erp" and erp_src.get("generated_data") is True
                and erp_src.get("analysis_date_supported") is False):
            raise HTTPException(400,
                f"선택한 기준일에는 ERP 시연 데이터를 분석할 수 없습니다. "
                f"ERP 스냅샷 기준일 {erp_src.get('erp_snapshot_as_of')} — "
                f"유효한 분석 기준일: {erp_src.get('recommended_analysis_as_of') or '스냅샷 기준일'}")
        context = build_ai_analysis_context(company_context, summary_result,
                                            management_decisions=adopted_decisions(db, user.company_id))
        context_ms = round((time.perf_counter() - context_started) * 1000)
        result = run_executive_analysis(db, user.company_id, context, reanalyze, user=user)
        return {"reused": result["reused"], "result_id": result["record"].id,
                "analysis": result["result"], "model": result["record"].engine[4:],
                "reasoning_effort": result["record"].details.get("reasoning_effort"),
                "input_bytes": result["input_bytes"], "usage": result["tokens"],
                "response_ms": result.get("response_ms"),
                "context_ms": context_ms, "context_id": context["context_id"]}
    except HTTPException:
        raise
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except (ValidationError, ValueError) as exc:
        raise HTTPException(502, f"AI 응답 검증 실패: {str(exc)[:300]}") from exc
    except Exception as exc:
        raise HTTPException(502, f"AI 호출 또는 결과 저장에 실패했습니다 ({type(exc).__name__}).") from exc


@router.get("/external-environment")
def external_environment(as_of: date | None = None, refresh: bool = False,
                        include_series: bool = False,
                        group: str | None = None,
                        user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.company_id:
        raise HTTPException(400, "활성 기업이 없습니다.")
    if group not in {None, "fx", "materials", "rates", "economy", "trade"}:
        raise HTTPException(400, "지원하지 않는 외부환경 분석 영역입니다.")
    if not db.query(Membership).filter_by(user_id=user.id, company_id=user.company_id).first():
        raise HTTPException(403, "활성 기업에 소속되어 있지 않습니다.")
    context = build_analysis_context(db, user.company_id)
    preferences = (context or {}).get("settings", {}).get("data_preferences", {})
    if preferences.get("include_external") is False:
        return {"company_id": user.company_id, "as_of": as_of.isoformat() if as_of else None,
                "status": "unavailable", "reason": "기업 설정에서 외부 금융·경제 데이터 사용이 꺼져 있습니다.",
                "series": [], "headlines": [], "trade": {"status": "unavailable", "options": []}}
    try:
        summary_result = build_management_analysis(db, user, as_of.isoformat() if as_of else None,
                                                   include_external=True, refresh=refresh,
                                                   include_external_details=False, include_market_assets=False,
                                                   include_trade_catalog=False)
        view = build_external_environment_view(summary_result, context["company"], FinanceMarketProvider(),
                                               load_series=include_series, selected_group=group)
        scope = {"company": context["company"], "settings": context["settings"]}
        view["settings_revision"] = sha256(json.dumps(scope, sort_keys=True, default=str).encode()).hexdigest()
        return view
    except FileNotFoundError as exc:
        raise HTTPException(503, "ERP 시연 데이터가 없습니다.") from exc
    except ValueError as exc:
        raise HTTPException(503, "원천 데이터 계산에 실패했습니다.") from exc
