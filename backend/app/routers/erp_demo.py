from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..services.erp_demo_provider import (
    VersionedDemoERPProvider,
)

router = APIRouter(prefix="/api/erp/demo", tags=["ERP demo"])


@router.get("/{area_key}")
def get_demo_area(
    area_key: str,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "start_date는 end_date보다 늦을 수 없습니다.")
    try:
        provider = VersionedDemoERPProvider()
        return provider.fetch(area_key, db, user, start_date.isoformat() if start_date else None,
                              end_date.isoformat() if end_date else None, limit, offset)
    except FileNotFoundError as exc:
        raise HTTPException(503, "ERP 시연 데이터 패키지가 준비되지 않았습니다.") from exc
    except ValueError as exc:
        raise HTTPException(503, "ERP 시연 데이터 검증에 실패했습니다.") from exc
