"""월간 경영 보고서 — 생성/조회/PDF 다운로드"""
import os
import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..config import LLM_API_KEY, LLM_BASE_URL
from ..deps import audit, get_current_user, require_write
from ..models import AnalysisResult, Company, Report, User
from ..services.report_service import create_report
from ..services.report_editor import (_valid_period, build_report_context, generate_report,
                                      generate_monthly_ai_report, list_report_analyses)
from ..services.ceo_report import display_ids
from ..services.response_priority import assess_response_priority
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
            "snapshot_status": context["provenance"]["analysis_input_snapshot"] if context else None,
            # 통합 월간 보고서: LLM 설정과 무관하게 저장 분석이 검증되면 생성 가능하다.
            "monthly_ready": bool(context and period_verified and allowed and llm_configured),
            "analysis_candidates": list_report_analyses(db, user.company_id, period)}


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


def _report_display_ids(db: Session, company_id: int) -> dict:
    """보고서 표시 ID — 실제 생성일 KST + 같은 날 생성 순번(REPORT-YYYYMMDD-Vnn). 생성 이력 기준이라 재조회해도 불변."""
    rows = (db.query(Report.id, Report.created_at).filter(Report.company_id == company_id)
            .order_by(Report.created_at, Report.id).all())
    return display_ids(rows, "REPORT")


def r_dict(r: Report, ids: dict | None = None) -> dict:
    c = r.content or {}
    meta = c.get("metadata") or {}
    return {
        "id": r.id, "period": r.period, "title": r.title,
        "display_id": (ids or {}).get(r.id),
        "analysis_result_id": meta.get("analysis_result_id"),
        "analysis_display_id": meta.get("analysis_display_id"),
        "schema_version": meta.get("schema_version"),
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
    ids = _report_display_ids(db, user.company_id)
    return {"items": [r_dict(r, ids) for r in rows], "available_months": sorted(periods),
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


@router.post("/monthly")
def generate_monthly_report(period: str, analysis_result_id: int | None = None, request_id: str | None = None,
                            user: User = Depends(require_write), db: Session = Depends(get_db)):
    """통합 월간 경영 보고서 — 저장된 AI 분석의 불변 Context를 편집 AI가 고정 템플릿으로 편집한다."""
    if not user.company_id:
        raise HTTPException(400, "소속 기업이 없어 보고서를 생성할 수 없습니다.")
    company = db.get(Company, user.company_id)
    if not company or not company.allow_external_ai:
        raise HTTPException(403, "기업 설정에서 외부 AI 사용이 허용되지 않았습니다.")
    if not _valid_period(period):
        raise HTTPException(400, "period 형식은 YYYY-MM 이어야 합니다.")
    try:
        record, reused = generate_monthly_ai_report(db, user.company_id, period, user.name, analysis_result_id,
                                                    request_id=(request_id or "")[:64] or None)
        db.commit()
        if not reused:
            audit(db, user, "REPORT_GENERATE", "report", record.id, f"{period} CEO 월간 경영 보고서")
            db.commit()
        return {**r_dict(record, _report_display_ids(db, user.company_id)), "reused": reused, "content": record.content}
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        db.rollback()
        logging.exception("monthly report generation failed")
        raise HTTPException(502, "월간 경영 보고서 생성 또는 검증에 실패했습니다. 입력 자료를 확인하세요.") from exc


def _with_response_priority(content: dict | None) -> dict | None:
    """CEO 프레임 v2 응답에 대응 긴급도·우선순위를 붙인다.

    신규 보고서는 생성 시 저장된 값을 쓰고, #10 같은 기존 저장본은 조회 시점에
    동일한 결정론적 계산으로 파생한다 — 원본 content는 변경하지 않는다."""
    if not isinstance(content, dict) or not isinstance(content.get("report_context"), dict):
        return content
    if isinstance(content.get("response_priority"), dict):
        return content
    context = content["report_context"]
    analysis = ((context.get("analysis_result") or {}).get("analysis")) or {}
    if not context.get("table_registry") or not analysis.get("key_issues"):
        return content
    try:
        priority = assess_response_priority(
            {t["name"]: t.get("data") for t in context["table_registry"]},
            context.get("goals"), context.get("risk_thresholds"), analysis,
            context.get("analysis_as_of"))
    except Exception:
        return content
    return {**content, "response_priority": priority}


@router.get("/{report_id}")
def get_report(report_id: int, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    r = db.get(Report, report_id)
    if not r or r.company_id != user.company_id:
        raise HTTPException(404, "보고서를 찾을 수 없습니다.")
    return {**r_dict(r, _report_display_ids(db, user.company_id)), "content": _with_response_priority(r.content)}


@router.get("/{report_id}/pdf")
def get_pdf(report_id: int, user: User = Depends(get_current_user),
            db: Session = Depends(get_db)):
    r = db.get(Report, report_id)
    if not r or r.company_id != user.company_id:
        raise HTTPException(404, "보고서를 찾을 수 없습니다.")
    if not r.pdf_path or not os.path.exists(r.pdf_path):
        # 배포 환경의 임시 파일시스템에서 PDF가 유실된 경우 저장된 content로
        # 재생성한다 — AI 재호출 없이 당시 보고서 내용 그대로 출력한다.
        if r.content:
            try:
                from ..services.report_service import render_pdf
                r.pdf_path = render_pdf(r.content, r.id)
                db.commit()
            except Exception:
                db.rollback()
        if not r.pdf_path or not os.path.exists(r.pdf_path):
            raise HTTPException(404, "PDF 파일이 없습니다. 보고서를 다시 생성해 주세요.")
    audit(db, user, "REPORT_VIEW", "report", r.id)
    db.commit()
    return FileResponse(r.pdf_path, media_type="application/pdf",
                        filename=os.path.basename(r.pdf_path))
