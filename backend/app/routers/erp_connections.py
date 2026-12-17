"""기업별 외부 ERP 연결 관리 — 관리자(OWNER/ADMIN) 전용.

보안 규칙:
- 토큰은 저장 시 즉시 암호화하며 어떤 응답에도 원문을 포함하지 않는다.
- 기업 스코프는 membership으로 서버 측 검증 — 다른 기업의 연결에 접근할 수 없다.
- base_url은 저장·테스트·실제 사용 모든 시점에 SSRF 검증을 통과해야 한다.
"""
import time
from datetime import datetime

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_admin
from ..models import AuditLog, CompanyErpConnection, Membership, User
from ..services.erp_connection_security import (
    ERPConnectionSecurityError, decrypt_token, encrypt_token, validate_erp_base_url,
)

router = APIRouter(prefix="/api/company/erp-connection", tags=["erp-connection"])

# 기업별 연결 테스트 요청 제한 — 60초에 5회
_test_attempts = {}
TEST_RATE_LIMIT = 5
TEST_RATE_WINDOW = 60
CONNECT_TIMEOUT = 8.0
MAX_RESPONSE_BYTES = 512 * 1024


def _check_membership(db, user):
    if not user.company_id or not db.query(Membership).filter_by(
            user_id=user.id, company_id=user.company_id).first():
        raise HTTPException(403, "활성 기업에 소속되어 있지 않습니다.")


def _audit(db, user, action, detail=""):
    db.add(AuditLog(company_id=user.company_id, user_id=user.id,
                    user_name=user.name or user.email, user_role=user.role,
                    action=action, target_type="erp_connection",
                    target_id=str(user.company_id), detail=detail))


def _public_view(conn):
    """응답 뷰 — 토큰·암호문은 절대 포함하지 않는다."""
    if conn is None:
        return {"configured": False, "enabled": False}
    return {
        "configured": True, "enabled": conn.enabled,
        "service_name": conn.service_name, "base_url": conn.base_url,
        "external_company_id": conn.external_company_id,
        "has_token": bool(conn.token_encrypted),
        "status": conn.status,
        "last_checked_at": conn.last_checked_at.isoformat() if conn.last_checked_at else None,
        "last_error": conn.last_error,
        "updated_at": conn.updated_at.isoformat() if conn.updated_at else None,
    }


class ERPConnectionIn(BaseModel):
    service_name: str = "external_erp"
    base_url: str
    external_company_id: str
    token: str = ""  # 빈 값이면 기존 토큰 유지 — 단 최초 저장·호스트 변경 시에는 필수
    enabled: bool = False


@router.get("")
def get_connection(user: User = Depends(require_admin), db: Session = Depends(get_db)):
    _check_membership(db, user)
    conn = db.query(CompanyErpConnection).filter_by(company_id=user.company_id).first()
    return _public_view(conn)


@router.put("")
def save_connection(payload: ERPConnectionIn,
                    user: User = Depends(require_admin), db: Session = Depends(get_db)):
    _check_membership(db, user)
    try:
        base_url = validate_erp_base_url(payload.base_url)
    except ERPConnectionSecurityError as exc:
        raise HTTPException(422, f"ERP API 주소가 안전하지 않습니다: {exc}") from exc
    if not payload.external_company_id.strip():
        raise HTTPException(422, "외부 ERP 기업 식별자가 비어 있습니다.")
    conn = db.query(CompanyErpConnection).filter_by(company_id=user.company_id).first()
    token_input = payload.token.strip()
    if token_input:
        try:
            token_encrypted = encrypt_token(token_input)
        except ERPConnectionSecurityError as exc:
            raise HTTPException(422, str(exc)) from exc
    else:
        if conn is None:
            raise HTTPException(422, "최초 저장 시에는 인증 토큰이 필요합니다.")
        if conn.base_url != base_url:
            # 기존 토큰이 새 호스트로 자동 전송되지 않도록 재입력을 요구한다
            raise HTTPException(422, "ERP API 주소가 변경되었습니다. 새 호스트에 사용할 인증 토큰을 다시 입력하세요.")
        token_encrypted = conn.token_encrypted  # 토큰 미변경 — 기존 암호문 유지
    if conn is None:
        conn = CompanyErpConnection(company_id=user.company_id, created_by=user.id)
        db.add(conn)
    conn.service_name = payload.service_name.strip()[:100] or "external_erp"
    conn.base_url = base_url
    conn.external_company_id = payload.external_company_id.strip()
    conn.token_encrypted = token_encrypted
    conn.enabled = bool(payload.enabled)
    conn.status = "saved_untested"  # 저장과 연결 검증 성공은 구분한다
    conn.last_error = None
    _audit(db, user, "erp_connection.save",
           f"service={conn.service_name} external_company={conn.external_company_id} enabled={conn.enabled}")
    db.commit()
    return _public_view(conn)


def _rate_limit(company_id):
    now = time.monotonic()
    attempts = [t for t in _test_attempts.get(company_id, []) if now - t < TEST_RATE_WINDOW]
    if len(attempts) >= TEST_RATE_LIMIT:
        raise HTTPException(429, "연결 테스트 요청이 너무 많습니다. 잠시 후 다시 시도하세요.")
    attempts.append(now)
    _test_attempts[company_id] = attempts


@router.post("/test")
def test_connection(user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """저장된 연결로 실제 ERP capabilities를 조회해 검증한다 (실제 API 호출)."""
    _check_membership(db, user)
    _rate_limit(user.company_id)
    conn = db.query(CompanyErpConnection).filter_by(company_id=user.company_id).first()
    if conn is None:
        raise HTTPException(404, "저장된 ERP 연결 설정이 없습니다.")
    try:
        # 실제 요청 시점에도 재검증 — 저장 이후 DNS 변경(rebinding) 대응
        base_url = validate_erp_base_url(conn.base_url)
        token = decrypt_token(conn.token_encrypted)
    except ERPConnectionSecurityError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        # 리다이렉트 금지 — 인증 헤더가 다른 호스트로 전달되는 것을 원천 차단
        with httpx.Client(timeout=CONNECT_TIMEOUT, follow_redirects=False) as client:
            response = client.get(f"{base_url}/capabilities",
                                  params={"company_id": conn.external_company_id},
                                  headers={"Authorization": f"Bearer {token}"})
            content_length = len(response.content)
            if content_length > MAX_RESPONSE_BYTES:
                raise ERPConnectionSecurityError("ERP 응답이 크기 제한을 초과했습니다.")
        if response.status_code == 200:
            conn.status, conn.last_error = "connected", None
            result = {"ok": True, "status": "connected",
                      "datasets": len((response.json() or {}).get("datasets") or {})}
        else:
            conn.status, conn.last_error = "error", f"HTTP {response.status_code}"
            result = {"ok": False, "status": "error", "detail": f"ERP 응답 HTTP {response.status_code}"}
    except ERPConnectionSecurityError as exc:
        conn.status, conn.last_error = "error", str(exc)[:300]
        result = {"ok": False, "status": "error", "detail": str(exc)}
    except (httpx.HTTPError, ValueError) as exc:
        conn.status, conn.last_error = "error", f"{type(exc).__name__}: 연결 실패"
        result = {"ok": False, "status": "error", "detail": "ERP 서버에 연결할 수 없습니다."}
    conn.last_checked_at = datetime.utcnow()
    _audit(db, user, "erp_connection.test", f"result={conn.status}")
    db.commit()
    return {**result, **_public_view(conn)}


@router.delete("")
def delete_connection(user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """연결 해제 — 연결 레코드와 암호화된 토큰을 삭제한다. 뉴스·금융 등 다른 분석은 유지된다."""
    _check_membership(db, user)
    conn = db.query(CompanyErpConnection).filter_by(company_id=user.company_id).first()
    if conn is None:
        raise HTTPException(404, "저장된 ERP 연결 설정이 없습니다.")
    db.delete(conn)
    _audit(db, user, "erp_connection.delete", "연결 해제")
    db.commit()
    return {"configured": False, "enabled": False, "deleted": True}


@router.post("/disable")
def disable_connection(user: User = Depends(require_admin), db: Session = Depends(get_db)):
    """연동 비활성화 — 설정은 유지하되 분석에 사용하지 않는다."""
    _check_membership(db, user)
    conn = db.query(CompanyErpConnection).filter_by(company_id=user.company_id).first()
    if conn is None:
        raise HTTPException(404, "저장된 ERP 연결 설정이 없습니다.")
    conn.enabled = False
    _audit(db, user, "erp_connection.disable", "")
    db.commit()
    return _public_view(conn)
