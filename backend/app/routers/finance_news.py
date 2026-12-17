"""Finance 프로젝트의 뉴스 조회 API 프록시."""
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from ..config import FINANCE_API_BASE_URL, FINANCE_API_TIMEOUT_SEC
from ..deps import get_current_user
from ..models import User

router = APIRouter(prefix="/api/news-sns", tags=["finance-news"])
_PATHS = {
    "registry/events": "/api/news-sns/registry/events",
    "articles": "/api/news-sns/articles",
    "opendart/disclosures": "/api/news-sns/opendart/disclosures",
    "sec/filings": "/api/news-sns/sec/filings",
    "policy/releases": "/api/news-sns/policy/releases",
}


def _proxy(path: str, params: list[tuple[str, str]]):
    if not FINANCE_API_BASE_URL:
        raise HTTPException(503, "Finance API 주소가 설정되지 않았습니다.")
    try:
        response = httpx.get(f"{FINANCE_API_BASE_URL}{path}", params=params, timeout=FINANCE_API_TIMEOUT_SEC)
        try:
            payload = response.json()
        except ValueError:
            payload = {"detail": response.text[:500]}
        return JSONResponse(content=payload, status_code=response.status_code)
    except httpx.RequestError as exc:
        raise HTTPException(502, "Finance API에 연결할 수 없습니다.") from exc


@router.get("/registry/events")
def registry_events(request: Request, user: User = Depends(get_current_user)):
    return _proxy(_PATHS["registry/events"], list(request.query_params.multi_items()))


@router.get("/registry/events/{event_id}")
def registry_event(event_id: str, request: Request, user: User = Depends(get_current_user)):
    return _proxy(f"{_PATHS['registry/events']}/{event_id}", list(request.query_params.multi_items()))


@router.get("/articles")
def articles(request: Request, user: User = Depends(get_current_user)):
    return _proxy(_PATHS["articles"], list(request.query_params.multi_items()))


@router.get("/opendart/disclosures")
def disclosures(request: Request, user: User = Depends(get_current_user)):
    return _proxy(_PATHS["opendart/disclosures"], list(request.query_params.multi_items()))


@router.get("/sec/filings")
def sec_filings(request: Request, user: User = Depends(get_current_user)):
    return _proxy(_PATHS["sec/filings"], list(request.query_params.multi_items()))


@router.get("/policy/releases")
def policy_releases(request: Request, user: User = Depends(get_current_user)):
    return _proxy(_PATHS["policy/releases"], list(request.query_params.multi_items()))
