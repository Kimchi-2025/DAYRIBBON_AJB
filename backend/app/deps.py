from datetime import datetime

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .database import get_db
from .models import AuthToken, User

ROLE_ORDER = {"VIEWER": 0, "MEMBER": 1, "ADMIN": 2, "OWNER": 3}

WRITE_ROLES = {"OWNER", "ADMIN", "MEMBER"}
ADMIN_ROLES = {"OWNER", "ADMIN"}


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "인증 토큰이 없습니다. 로그인 후 다시 시도하세요.")
    token = auth[7:].strip()
    from .security import hash_token
    rec = db.get(AuthToken, hash_token(token))
    if rec is None or rec.expires_at < datetime.utcnow():
        raise HTTPException(401, "인증 토큰이 만료되었거나 유효하지 않습니다.")
    user = db.get(User, rec.user_id)
    if user is None or not user.is_active:
        raise HTTPException(401, "사용자 계정을 찾을 수 없습니다.")
    return user


def require_role(*roles: str):
    allowed = set(roles)

    def checker(user: User = Depends(get_current_user)):
        if user.role not in allowed:
            raise HTTPException(403, f"권한이 없습니다. 필요 권한: {', '.join(sorted(allowed))}")
        return user

    return checker


def require_write(user: User = Depends(get_current_user)) -> User:
    if user.role not in WRITE_ROLES:
        raise HTTPException(403, "읽기 전용(VIEWER) 권한으로는 수정 작업을 수행할 수 없습니다.")
    if not user.company_id:
        raise HTTPException(400, "소속 기업이 없습니다. 기업을 등록하거나 초대를 수락하세요.")
    return user


def require_approved_company(user: User = Depends(get_current_user)) -> User:
    """가입 승인(사업자 인증) 완료 기업만 데이터 메뉴 접근 허용.

    기업 미소속 사용자(온보딩 전)는 통과 — 어차피 볼 데이터가 없고,
    기업 등록·초대 수락 절차를 밟아야 하기 때문. 승인 대기/거절 기업은
    403으로 차단해 정상 사업자 확인 전 실제 서비스 사용을 막는다.
    """
    company = user.company
    if company is not None and company.verification_status != "approved":
        if company.verification_status == "rejected":
            raise HTTPException(
                403, f"사업자 확인에 실패했습니다. {company.verification_note} "
                     "기업 설정에서 사업자등록번호를 확인해 주세요.")
        raise HTTPException(
            403, "사업자 확인이 진행 중입니다. 확인이 완료되면 이용할 수 있습니다.")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in ADMIN_ROLES:
        raise HTTPException(403, "관리자(ADMIN/OWNER) 권한이 필요합니다.")
    return user


def audit(db: Session, user: User | None, action: str, target_type: str = "",
          target_id: str = "", detail: str = ""):
    from .models import AuditLog
    log = AuditLog(
        # 기업 미등록 사용자는 company_id=None — FK 대상이 없으므로 NULL 저장
        company_id=user.company_id if user else None,
        user_id=user.id if user else None,
        user_name=user.name if user else "(시스템)",
        user_role=user.role if user else "",
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        detail=detail[:2000],
    )
    db.add(log)
