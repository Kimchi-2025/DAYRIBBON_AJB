"""뉴스 및 산업 동향 — 기업 관련성 기반 선별 제공.

공통 수집 뉴스(company_id=NULL)는 모든 기업이 공유하고,
기업별 관련성은 company_news_scores로 병합해 제공한다.
"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import CompanyNewsScore, NewsItem, User
from ..utils import company_or_common
from ..services.finance_market_provider import FinanceMarketProvider, FinanceNewsError

router = APIRouter(prefix="/api/news", tags=["news"])


@router.get("/finance-analysis")
def finance_analysis(start: str | None = None, end: str | None = None,
                     industry_id: str | None = None, event_id: str | None = None,
                     user: User = Depends(get_current_user)):
    """Read Finance's persisted preanalyzed events only; no analysis actions."""
    if not user.company_id:
        raise HTTPException(400, "활성 기업이 없습니다.")
    return FinanceMarketProvider().existing_event_analysis(
        start=start, end=end, industry_id=industry_id, event_id=event_id)


def _industry_response(user, path, params, refresh):
    if not user.company_id:
        raise HTTPException(400, "활성 기업이 없습니다.")
    try:
        return FinanceMarketProvider().read_industry_trends(path, params, refresh=refresh)
    except FinanceNewsError as exc:
        raise HTTPException(exc.status, exc.detail) from exc


def _check_period(start, end, max_days):
    if not 0 <= (end - start).days < max_days:
        raise HTTPException(400, f"조회 기간은 시작일을 포함해 최대 {max_days}일입니다.")


@router.get("/finance-industry-trends/latest")
def finance_industry_trends_latest(section: Literal["disclosures", "policy", "news"],
                                   refresh: bool = False, user: User = Depends(get_current_user)):
    return _industry_response(user, "latest", {"section": section, "view": "registry"}, refresh)


@router.get("/finance-industry-trends/news/group-articles")
def finance_industry_group_articles(start: date, end: date, group_id: str = Query(min_length=1),
                                    refresh: bool = False, user: User = Depends(get_current_user)):
    _check_period(start, end, 7)
    return _industry_response(user, "news/group-articles",
                              {"start": start.isoformat(), "end": end.isoformat(), "group_id": group_id},
                              refresh)


@router.get("/finance-industry-trends/{section}")
def finance_industry_trends(section: Literal["disclosures", "policy", "news"], start: date, end: date,
                            limit: int = Query(10, ge=1, le=100), offset: int = Query(0, ge=0),
                            industry_id: str | None = None,
                            article_filter: Literal["all", "single", "multiple"] = "all",
                            refresh: bool = False, user: User = Depends(get_current_user)):
    _check_period(start, end, 7 if section == "news" else 30)
    params = {"start": start.isoformat(), "end": end.isoformat()}
    if section == "news":
        params.update(limit=limit, offset=offset, article_filter=article_filter)
        if industry_id:
            params["industry_id"] = industry_id
    return _industry_response(user, f"registry/{section}", params, refresh)


CATEGORIES = ["반도체", "정책", "거시경제", "공급망", "환율", "금리", "원자재", "수출입", "산업동향"]


def news_dict(n: NewsItem, detail: bool = False,
              score: CompanyNewsScore | None = None) -> dict:
    d = {
        "id": n.id, "title": n.title, "category": n.category,
        "sentiment": n.sentiment,
        # 기업별 점수가 있으면 우선 (공통 뉴스), 없으면 뉴스 자체 값(기업 전용·데모)
        "relevance_score": score.relevance_score if score else n.relevance_score,
        "importance": score.importance if score else n.importance,
        "source": n.source, "link": n.link,
        "summary": n.summary,
        "impact_on_company": score.impact_on_company if score else n.impact_on_company,
        "why_relevant": score.why_relevant if score else n.why_relevant,
        "published_at": n.published_at.isoformat() if n.published_at else "",
        "is_demo": n.is_demo,
    }
    if detail:
        d["full_summary"] = n.summary
    return d


def _score_map(db: Session, company_id: int, news_ids: list[int]) -> dict[int, CompanyNewsScore]:
    if not news_ids:
        return {}
    return {s.news_item_id: s for s in db.query(CompanyNewsScore).filter(
        CompanyNewsScore.company_id == company_id,
        CompanyNewsScore.news_item_id.in_(news_ids)).all()}


@router.get("")
def list_news(
    category: str | None = None,
    sentiment: str | None = None,
    importance: str | None = None,
    min_relevance: float = 0,
    days: int | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = user.company_id
    relevance = func.coalesce(CompanyNewsScore.relevance_score, NewsItem.relevance_score)
    imp = func.coalesce(CompanyNewsScore.importance, NewsItem.importance)

    q = (
        db.query(NewsItem)
        .outerjoin(CompanyNewsScore,
                   (CompanyNewsScore.news_item_id == NewsItem.id)
                   & (CompanyNewsScore.company_id == cid))
        .filter(company_or_common(NewsItem.company_id, cid))
    )
    if category:
        q = q.filter(NewsItem.category == category)
    if sentiment:
        q = q.filter(NewsItem.sentiment == sentiment)
    if importance:
        q = q.filter(imp == importance)
    if min_relevance:
        q = q.filter(relevance >= min_relevance)
    if days:
        from datetime import datetime, timedelta
        q = q.filter(NewsItem.published_at >= datetime.utcnow() - timedelta(days=days))
    total = q.count()
    rows = q.order_by(NewsItem.published_at.desc()).offset(offset).limit(limit).all()
    scores = _score_map(db, cid, [n.id for n in rows])
    return {"total": total,
            "items": [news_dict(n, score=scores.get(n.id)) for n in rows],
            "categories": CATEGORIES}


@router.get("/{news_id}")
def get_news(news_id: int, user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    n = db.get(NewsItem, news_id)
    if not n or (n.company_id is not None and n.company_id != user.company_id):
        raise HTTPException(404, "뉴스를 찾을 수 없습니다.")
    score = db.query(CompanyNewsScore).filter_by(
        company_id=user.company_id, news_item_id=news_id).first()
    return news_dict(n, detail=True, score=score)
