"""실제 저장된 Finance 시장·경제 시계열 조회 프록시."""
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from ..config import FINANCE_API_BASE_URL
from ..deps import get_current_user
from ..models import User

router = APIRouter(prefix="/api/finance/official-events", tags=["finance-market-data"])


def _proxy(path: str, request: Request):
    if not FINANCE_API_BASE_URL:
        raise HTTPException(503, "Finance API 주소가 설정되지 않았습니다.")
    try:
        response = httpx.get(
            f"{FINANCE_API_BASE_URL}/api/finance/official-events/{path}",
            params=list(request.query_params.multi_items()), timeout=20,
        )
        try:
            payload = response.json()
        except ValueError:
            payload = {"detail": response.text[:500]}
        return JSONResponse(content=payload, status_code=response.status_code)
    except httpx.RequestError as exc:
        raise HTTPException(502, "Finance API에 연결할 수 없습니다.") from exc


@router.get("/market-history/catalog")
def market_history_catalog(request: Request, user: User = Depends(get_current_user)):
    return _proxy("market-history/catalog", request)


@router.get("/market-series/{market}")
def market_series(market: str, request: Request, user: User = Depends(get_current_user)):
    return _proxy(f"market-series/{market}", request)


@router.get("/indicators")
def indicators(request: Request, user: User = Depends(get_current_user)):
    return _proxy("indicators", request)


@router.get("/indicators/{indicator_id}/series")
def indicator_series(indicator_id: str, request: Request, user: User = Depends(get_current_user)):
    return _proxy(f"indicators/{indicator_id}/series", request)


@router.get("/market-comparison")
def market_comparison(request: Request, user: User = Depends(get_current_user)):
    return _proxy("market-comparison", request)
