from datetime import date
from hashlib import sha256
import json
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_write
from ..models import AnalysisResult, Membership, User
from ..services.analysis_context import build_analysis_context
from ..services.ai_analysis_context import build_ai_analysis_context
from ..services.external_environment_analysis import build_external_environment_view
from ..services.finance_market_provider import FinanceMarketProvider
from ..services.management_analysis import build_management_analysis
from ..services.executive_analysis import run_executive_analysis

router = APIRouter(prefix="/api/management-analysis", tags=["management analysis"])


@router.get("/summary")
def summary(as_of: date | None = None, include_external: bool = True, refresh: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.company_id:
        raise HTTPException(400, "활성 기업이 없습니다.")
    try:
        return build_management_analysis(db, user, as_of.isoformat() if as_of else None, include_external, refresh)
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
        return build_ai_analysis_context(company_context, summary_result, finance_available=include_external)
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
    return _executive_record(record)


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
        context = build_ai_analysis_context(company_context, summary_result)
        context_ms = round((time.perf_counter() - context_started) * 1000)
        result = run_executive_analysis(db, user.company_id, context, reanalyze, user=user)
        return {"reused": result["reused"], "result_id": result["record"].id,
                "analysis": result["result"], "model": result["record"].engine[4:],
                "reasoning_effort": result["record"].details.get("reasoning_effort"),
                "input_bytes": result["input_bytes"], "usage": result["tokens"],
                "response_ms": result.get("response_ms"),
                "context_ms": context_ms, "context_id": context["context_id"]}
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
