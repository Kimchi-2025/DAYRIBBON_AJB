"""월간 경영 보고서 — 생성/조회/PDF 다운로드"""
import os
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..config import LLM_API_KEY, LLM_BASE_URL
from ..deps import audit, get_current_user, require_write
from ..models import AnalysisResult, Company, Report, User
from ..services.report_service import create_report
from ..services.report_editor import _valid_period, build_report_context, generate_report
from ..utils import month_range

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/ai/availability")
def ai_report_availability(period: str, analysis_result_id: int | None = None,
                           user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.company_id:
        raise HTTPException(400, "활성 기업이 없습니다.")
    if not _valid_period(period):
        raise HTTPException(400, "period 형식은 YYYY-MM 이어야 합니다.")
    company = db.get(Company, user.company_id)
    context = build_report_context(db, user.company_id, period, analysis_result_id)
    llm_configured = bool(LLM_API_KEY and LLM_BASE_URL)
    allowed = bool(company and company.allow_external_ai)
    period_verified = bool(context and context["period_alignment"] == "verified")
    return {"available": bool(context and period_verified and allowed and llm_configured),
            "reason": ("선택 월의 유효한 심층 분석 결과가 없습니다." if not context else
                       "분석 결과의 재무 대상 월을 확인할 수 없습니다." if not period_verified else
                       "기업 설정에서 외부 AI 사용이 허용되지 않았습니다." if not allowed else
                       "LLM 연결 설정을 확인할 수 없습니다." if not llm_configured else None),
            "external_ai_allowed": bool(company and company.allow_external_ai),
            "llm_configured": llm_configured,
            "analysis_result_id": context["analysis_result"]["id"] if context else None,
            "context_version": context["contract_version"] if context else None,
            "period_alignment": context["period_alignment"] if context else None,
            "snapshot_status": context["provenance"]["analysis_input_snapshot"] if context else None}


@router.get("/ai/context")
def ai_report_context(period: str, analysis_result_id: int | None = None,
                      user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.company_id:
        raise HTTPException(400, "활성 기업이 없습니다.")
    if not _valid_period(period):
        raise HTTPException(400, "period 형식은 YYYY-MM 이어야 합니다.")
    context = build_report_context(db, user.company_id, period, analysis_result_id)
    if not context:
        raise HTTPException(404, "선택 월의 유효한 심층 분석 결과가 없습니다.")
    encoded = json.dumps(context, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {"context": context, "context_hash": __import__("hashlib").sha256(encoded).hexdigest(),
            "context_bytes": len(encoded)}


@router.post("/ai/generate")
def generate_ai_report(period: str, analysis_result_id: int | None = None,
                       user: User = Depends(require_write), db: Session = Depends(get_db)):
    if not user.company_id:
        raise HTTPException(400, "활성 기업이 없습니다.")
    company = db.get(Company, user.company_id)
    if not company or not company.allow_external_ai:
        raise HTTPException(403, "기업 설정에서 외부 AI 사용이 허용되지 않았습니다.")
    try:
        record, reused = generate_report(db, user.company_id, period, user.name, analysis_result_id)
        db.commit()
        audit(db, user, "AI_REPORT_GENERATE", "report", record.id, f"{period} AI 보고서")
        db.commit()
        return {**r_dict(record), "reused": reused, "content": record.content}
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        db.rollback()
        raise HTTPException(502, f"AI 보고서 생성 또는 검증에 실패했습니다 ({type(exc).__name__}).") from exc


def r_dict(r: Report) -> dict:
    c = r.content or {}
    return {
        "id": r.id, "period": r.period, "title": r.title,
        "created_by": r.created_by,
        "created_at": r.created_at.isoformat() if r.created_at else "",
        "has_pdf": bool(r.pdf_path and os.path.exists(r.pdf_path)),
        "report_type": (c.get("report_type") or "rule_based_demo"),
        "kpi_summary": c.get("kpi_summary", {}),
        "disclaimer": c.get("disclaimer", ""),
    }


@router.get("")
def list_reports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Report).filter(Report.company_id == user.company_id)
        .order_by(Report.created_at.desc()).limit(60).all()
    )
    periods = set(month_range(24)) | {r.period for r in rows}
    analysis_months = set()
    for analysis in db.query(AnalysisResult).filter_by(company_id=user.company_id, analysis_type="strategy").all():
        financial = (analysis.details or {}).get("financial_period")
        if isinstance(financial, dict) and financial.get("from"):
            periods.add(financial["from"][:7])
            analysis_months.add(financial["from"][:7])
        elif isinstance(financial, str) and _valid_period(financial):
            periods.add(financial)
            analysis_months.add(financial)
    return {"items": [r_dict(r) for r in rows], "available_months": sorted(periods),
            "analysis_months": sorted(analysis_months)}


@router.post("/generate")
def generate(period: str, user: User = Depends(require_write),
             db: Session = Depends(get_db)):
    if len(period) != 7 or period[4] != "-":
        raise HTTPException(400, "period 형식은 YYYY-MM 이어야 합니다.")
    r = create_report(db, user.company_id, period, user.name)
    audit(db, user, "REPORT_GENERATE", "report", r.id, f"{period} 보고서 생성")
    db.commit()
    return r_dict(r)


@router.get("/{report_id}")
def get_report(report_id: int, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    r = db.get(Report, report_id)
    if not r or r.company_id != user.company_id:
        raise HTTPException(404, "보고서를 찾을 수 없습니다.")
    return {**r_dict(r), "content": r.content}


@router.get("/{report_id}/pdf")
def get_pdf(report_id: int, user: User = Depends(get_current_user),
            db: Session = Depends(get_db)):
    r = db.get(Report, report_id)
    if not r or r.company_id != user.company_id:
        raise HTTPException(404, "보고서를 찾을 수 없습니다.")
    if not r.pdf_path or not os.path.exists(r.pdf_path):
        raise HTTPException(404, "PDF 파일이 없습니다. 보고서를 다시 생성해 주세요.")
    audit(db, user, "REPORT_VIEW", "report", r.id)
    db.commit()
    return FileResponse(r.pdf_path, media_type="application/pdf",
                        filename=os.path.basename(r.pdf_path))
