"""실제 저장된 Finance 시장·경제 시계열 조회 프록시."""
import httpx
from collections import OrderedDict
from threading import Lock
from time import monotonic
import json
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from ..config import FINANCE_API_BASE_URL, FINANCE_API_TIMEOUT_SEC
from ..deps import get_current_user
from ..models import User

router = APIRouter(prefix="/api/finance/official-events", tags=["finance-market-data"])
_proxy_cache = OrderedDict()
_proxy_cache_lock = Lock()
_PROXY_CACHE_MAX = 64
_PROXY_CACHE_ENTRY_BYTES = 1024 * 1024
_PROXY_CACHE_TOTAL_BYTES = 8 * 1024 * 1024
_proxy_cache_bytes = 0


def _proxy(path: str, request: Request):
    global _proxy_cache_bytes
    if not FINANCE_API_BASE_URL:
        raise HTTPException(503, "Finance API 주소가 설정되지 않았습니다.")
    params = list(request.query_params.multi_items())
    refresh = any(key == "refresh" and value.lower() in {"1", "true"} for key, value in params)
    params = [(key, value) for key, value in params if key != "refresh"]
    key = (path, tuple(sorted(params)))
    with _proxy_cache_lock:
        cached = _proxy_cache.get(key)
        if cached and cached[0] > monotonic() and not refresh:
            _proxy_cache.move_to_end(key)
            return JSONResponse(content=cached[1])
        removed = _proxy_cache.pop(key, None)
        if removed:
            _proxy_cache_bytes -= removed[2]
    try:
        response = httpx.get(
            f"{FINANCE_API_BASE_URL}/api/finance/official-events/{path}",
            params=params, timeout=FINANCE_API_TIMEOUT_SEC,
        )
        try:
            payload = response.json()
            valid_json = True
        except ValueError:
            payload = {"detail": response.text[:500]}
            valid_json = False
        if (response.status_code < 400 and valid_json
                and not (isinstance(payload, dict)
                         and payload.get("status") in {"error", "timeout", "unavailable"})):
            encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            if len(encoded) <= _PROXY_CACHE_ENTRY_BYTES:
                interval = dict(params).get("interval")
                ttl = 300 if dict(params).get("start") or dict(params).get("end") else 60
                if interval in {"1s", "1m"} and not dict(params).get("start") and not dict(params).get("end"):
                    ttl = 15
                with _proxy_cache_lock:
                    previous = _proxy_cache.pop(key, None)
                    if previous:
                        _proxy_cache_bytes -= previous[2]
                    _proxy_cache[key] = (monotonic() + ttl, payload, len(encoded))
                    _proxy_cache_bytes += len(encoded)
                    _proxy_cache.move_to_end(key)
                    while len(_proxy_cache) > _PROXY_CACHE_MAX or _proxy_cache_bytes > _PROXY_CACHE_TOTAL_BYTES:
                        _, evicted = _proxy_cache.popitem(last=False)
                        _proxy_cache_bytes -= evicted[2]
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
