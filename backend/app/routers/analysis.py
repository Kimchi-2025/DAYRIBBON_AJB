"""AI 경영 분석 — 규칙 기반 데모 분석 결과 조회/실행/검토"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, get_current_user, require_admin, require_write
from ..models import AnalysisResult, User
from ..schemas import AnalysisReview
from ..services.analysis_engine import run_pipeline
from ..services.executive_analysis import analysis_display_ids

router = APIRouter(prefix="/api/analysis", tags=["analysis"])

TYPE_LABEL = {"growth": "미래 성장 가능성", "direction": "사업 방향성", "risk": "위험 요소 관리"}


def a_dict(a: AnalysisResult) -> dict:
    # DB 내부 사본 키("_" 접두)는 API 응답에서 제외 — 파일 스냅샷 유실 대비용이며 크다.
    details = {k: v for k, v in (a.details or {}).items() if not k.startswith("_")}
    return {
        "id": a.id, "analysis_type": a.analysis_type,
        "analysis_type_label": TYPE_LABEL.get(a.analysis_type, a.analysis_type),
        "title": a.title, "summary": a.summary, "details": details,
        "data_sources": a.data_sources, "basis_date": a.basis_date,
        "impact": a.impact, "uncertainty": a.uncertainty, "suggestions": a.suggestions,
        "engine": a.engine,
        "engine_label": (f"LLM 분석 ({a.engine[4:]})" if a.engine.startswith("llm:")
                         else "규칙 기반 분석"),
        "status": a.status, "trigger": a.trigger,
        "created_at": a.created_at.isoformat() if a.created_at else "",
        "reviewed_by": a.reviewed_by,
        "reviewed_at": a.reviewed_at.isoformat() if a.reviewed_at else None,
    }


@router.get("")
def list_analyses(analysis_type: str | None = None,
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(AnalysisResult).filter(AnalysisResult.company_id == user.company_id)
    if analysis_type:
        q = q.filter(AnalysisResult.analysis_type == analysis_type)
    rows = q.order_by(AnalysisResult.created_at.desc()).limit(50).all()
    # 사용자 표시 ID — 동일 유형·동일 KST 날짜 내 생성 순번(전체 이력 기준, 50건 한도 밖도 일관).
    id_rows = (db.query(AnalysisResult.id, AnalysisResult.analysis_type, AnalysisResult.created_at)
               .filter(AnalysisResult.company_id == user.company_id)
               .order_by(AnalysisResult.created_at, AnalysisResult.id).all())
    by_type: dict[str, list] = {}
    for rid, atype, created in id_rows:
        by_type.setdefault(atype, []).append((rid, created))
    id_map = {}
    for group in by_type.values():
        id_map.update(analysis_display_ids(group))
    items = []
    for a in rows:
        item = a_dict(a)
        item["display_id"] = id_map.get(a.id)
        items.append(item)
    return {"items": items, "types": TYPE_LABEL}


@router.get("/{analysis_id}")
def get_analysis(analysis_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    a = db.get(AnalysisResult, analysis_id)
    if not a or a.company_id != user.company_id:
        raise HTTPException(404, "분석 결과를 찾을 수 없습니다.")
    return a_dict(a)


@router.post("/run")
def run_analysis(user: User = Depends(require_write), db: Session = Depends(get_db)):
    """수동 분석 실행 — 규칙 기반 데모 엔진."""
    result = run_pipeline(db, user.company_id, trigger="manual", force=True)
    audit(db, user, "ANALYSIS_RUN", "analysis", "",
          f"수동 분석 실행: 분석 {result['new_analyses']}건, 알림 {result['new_alerts']}건")
    db.commit()
    return result


@router.patch("/{analysis_id}/review")
def review_analysis(analysis_id: int, body: AnalysisReview,
                    user: User = Depends(require_admin), db: Session = Depends(get_db)):
    a = db.get(AnalysisResult, analysis_id)
    if not a or a.company_id != user.company_id:
        raise HTTPException(404, "분석 결과를 찾을 수 없습니다.")
    valid = {"검토 대기", "검토 중", "수용", "보류", "미수용", "처리 완료"}
    if body.status not in valid:
        raise HTTPException(400, f"올바르지 않은 상태입니다: {body.status}")
    a.status = body.status
    a.reviewed_by = user.name
    from datetime import datetime
    a.reviewed_at = datetime.utcnow()
    audit(db, user, "ANALYSIS_REVIEW", "analysis_result", a.id,
          f"상태 → {body.status} {body.note}")
    db.commit()
    return a_dict(a)
