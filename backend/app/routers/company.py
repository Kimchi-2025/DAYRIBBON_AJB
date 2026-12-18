from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, get_current_user, require_admin, require_write
from ..models import (
    Company, CompanyAnalysisSettings, CompanyInvite, Membership, NotificationSetting, User,
)
from ..schemas import (
    CompanyAnalysisSettingsUpdate, CompanyCreate, CompanySelect, CompanyUpdate, InviteAccept, InviteCreate,
    UserUpdate,
)
from ..security import generate_token, hash_token
from ..services.business_verification import (
    apply_verification, normalize_business_number, normalize_opening_date,
    valid_business_checksum, verify_business,
)
from ..utils import fmt_krw
from ..services.analysis_context import (
    GOAL_DEFINITIONS, RISK_DEFINITIONS, build_analysis_context,
)

company_router = APIRouter(prefix="/api", tags=["company"])

VALID_ROLES = {"OWNER", "ADMIN", "MEMBER", "VIEWER"}
INVITABLE_ROLES = {"ADMIN", "MEMBER", "VIEWER"}  # OWNER는 초대로 부여 불가
INVITE_TTL_DAYS = 7
# 반복 인증 요청 제한 — 같은 기업의 재검증은 60초 간격 제한(국세청 호출 한도 보호)
REVERIFY_MIN_INTERVAL_SEC = 60


def _run_verification(c: Company) -> dict:
    # 기업 레코드의 사업자 정보로 국세청 진위확인+상태조회를 수행한다.
    return verify_business(c.business_number, c.representative_name, c.opening_date)


def _check_duplicate_bno(db: Session, bno: str, exclude_id: int | None = None) -> None:
    # 사업자등록번호 중복 등록 차단 — 다른 기업이 이미 같은 번호를 쓰면 409.
    if not bno:
        return
    q = db.query(Company).filter(Company.business_number == bno)
    if exclude_id:
        q = q.filter(Company.id != exclude_id)
    if q.first():
        raise HTTPException(409, "이미 등록된 사업자등록번호입니다. 같은 사업자의 워크스페이스가 존재합니다.")


def _verify_cmp(key: str, value) -> str:
    """사업자 정보 변경 감지용 비교값 — 저장 형식으로 정규화해 형식만 다른 동일 값은 변경으로 보지 않는다."""
    if key == "business_number":
        return normalize_business_number(value)
    if key == "opening_date":
        return normalize_opening_date(value)
    return (value or "").strip()


def company_dict(c: Company) -> dict:
    return {
        "id": c.id, "name": c.name, "industry": c.industry, "size": c.size,
        "business_type": c.business_type,
        "products": c.products, "key_customers": c.key_customers,
        "export_countries": c.export_countries, "import_countries": c.import_countries,
        "raw_materials": c.raw_materials, "export_import_ratio": c.export_import_ratio,
        "annual_revenue": c.annual_revenue, "annual_raw_material_cost": c.annual_raw_material_cost,
        "fx_settlement_ratio": c.fx_settlement_ratio,
        "interest_areas": c.interest_areas, "risk_concerns": c.risk_concerns,
        "allow_external_ai": c.allow_external_ai,
        "business_number": c.business_number,
        "corporate_number": c.corporate_number,
        "verification_status": c.verification_status,
        "verification_note": c.verification_note,
        "verification_method": c.verification_method,
        "representative_name": c.representative_name,
        "opening_date": c.opening_date,
        "annual_revenue_fmt": fmt_krw(c.annual_revenue),
        "annual_raw_material_cost_fmt": fmt_krw(c.annual_raw_material_cost),
    }


def invite_dict(i: CompanyInvite) -> dict:
    return {
        "id": i.id, "email": i.email, "role": i.role, "status": i.status,
        "invited_by": i.invited_by,
        "created_at": i.created_at.isoformat() if i.created_at else "",
        "expires_at": i.expires_at.isoformat() if i.expires_at else "",
    }


def _membership(db: Session, user_id: int, company_id: int) -> Membership | None:
    return db.query(Membership).filter(
        Membership.user_id == user_id,
        Membership.company_id == company_id).first()


def _activate_company(user: User, membership: Membership):
    """활성 기업 전환 — users.company_id/role을 소속 관계와 동기화."""
    user.company_id = membership.company_id
    user.role = membership.role


@company_router.post("/companies")
def create_company(body: CompanyCreate, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    """기업 워크스페이스 등록 — 생성자에게 OWNER 소속을 부여한다.

    데모 데이터는 일절 생성하지 않는다. 신규 기업은 빈 상태에서 시작한다.
    """
    data = body.model_dump()
    # 사업자등록번호 정규화 후 검증 — 체크섬 불합격이면 등록 자체를 거절
    data["business_number"] = normalize_business_number(data.get("business_number", "")) or None
    data["corporate_number"] = normalize_business_number(data.get("corporate_number", ""))
    data["opening_date"] = normalize_opening_date(data.get("opening_date", ""))
    # 형식(체크섬) 검증은 외부 조회와 무관하게 항상 수행 — 가짜 번호는 등록 자체 거절
    if not valid_business_checksum(data["business_number"]):
        raise HTTPException(400, "사업자등록번호 형식이 올바르지 않습니다. 숫자 10자리의 실제 번호인지 확인해 주세요.")
    if not data["opening_date"]:
        raise HTTPException(400, "개업일자가 올바르지 않습니다. 사업자등록증의 개업연월일 8자리를 입력해 주세요.")
    _check_duplicate_bno(db, data["business_number"])
    c = Company(**data)
    result = _run_verification(c)
    apply_verification(c, result)
    db.add(c)
    db.flush()
    m = Membership(user_id=user.id, company_id=c.id, role="OWNER")
    db.add(m)
    db.add(NotificationSetting(company_id=c.id))
    _activate_company(user, m)
    audit(db, user, "COMPANY_CREATE", "company", c.id, f"기업 등록: {c.name}")
    try:
        db.commit()
    except IntegrityError:
        # 동시 가입 경쟁 등으로 DB unique 제약 위반 — 안전하게 롤백 후 409
        db.rollback()
        raise HTTPException(409, "이미 등록된 사업자등록번호입니다. 같은 사업자의 워크스페이스가 존재합니다.")
    return {"company": company_dict(c), "role": "OWNER"}


@company_router.get("/companies/mine")
def my_companies(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """소속 기업 목록 (기업 선택 화면용)."""
    rows = (
        db.query(Membership, Company)
        .join(Company, Company.id == Membership.company_id)
        .filter(Membership.user_id == user.id)
        .all()
    )
    return [
        {"company_id": c.id, "name": c.name, "role": m.role,
         "active": c.id == user.company_id}
        for m, c in rows
    ]


@company_router.post("/companies/select")
def select_company(body: CompanySelect, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    """활성 기업 전환 — 소속 관계가 없으면 거부한다(클라이언트 입력만으로 접근 불가)."""
    m = _membership(db, user.id, body.company_id)
    if not m:
        raise HTTPException(403, "해당 기업에 소속되어 있지 않습니다.")
    _activate_company(user, m)
    audit(db, user, "COMPANY_SELECT", "company", m.company_id)
    db.commit()
    return {"company_id": m.company_id, "role": m.role}


@company_router.get("/company")
def get_company(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.company:
        raise HTTPException(404, "소속 기업이 없습니다. 기업을 등록하거나 초대를 수락하세요.")
    return company_dict(user.company)


@company_router.get("/company/analysis-context")
def get_analysis_context(user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    """활성 기업의 공통 분석 Context. company_id는 인증 정보에서만 선택한다."""
    if not user.company_id:
        raise HTTPException(400, "소속 기업이 없습니다.")
    context = build_analysis_context(db, user.company_id)
    if context is None:
        raise HTTPException(404, "소속 기업을 찾을 수 없습니다.")
    return context


@company_router.put("/company/analysis-settings")
def update_analysis_settings(body: CompanyAnalysisSettingsUpdate,
                             user: User = Depends(require_write),
                             db: Session = Depends(get_db)):
    """목표·위험 기준·데이터 사용 범위만 갱신하며 분석 파이프라인은 실행하지 않는다."""
    if not user.company_id:
        raise HTTPException(400, "소속 기업이 없습니다.")
    data = body.model_dump(exclude_unset=True)
    goals = data.get("goals", {})
    risks = data.get("risk_thresholds", {})
    prefs = data.get("data_preferences", {})
    if unknown := set(goals) - set(GOAL_DEFINITIONS):
        raise HTTPException(422, f"지원하지 않는 목표 항목입니다: {', '.join(sorted(unknown))}")
    if unknown := set(risks) - set(RISK_DEFINITIONS):
        raise HTTPException(422, f"지원하지 않는 위험 기준입니다: {', '.join(sorted(unknown))}")
    if unknown := set(prefs) - {"include_internal", "include_erp", "include_external", "allow_generated_data", "erp_source"}:
        raise HTTPException(422, f"지원하지 않는 데이터 설정입니다: {', '.join(sorted(unknown))}")
    if "erp_source" in prefs and prefs["erp_source"] not in {"demo", "external"}:
        raise HTTPException(422, "erp_source는 demo 또는 external이어야 합니다.")
    if any(key != "erp_source" and not isinstance(value, bool) for key, value in prefs.items()):
        raise HTTPException(422, "ERP 출처 외의 데이터 설정은 true/false여야 합니다.")
    for key, value in [*goals.items(), *risks.items()]:
        if value is not None and value < 0:
            raise HTTPException(422, f"{key}는 0 이상이어야 합니다.")
    for key, value in [*goals.items(), *risks.items()]:
        definition = GOAL_DEFINITIONS.get(key) or RISK_DEFINITIONS.get(key)
        if value is not None and definition[1] == "%" and value > 100:
            raise HTTPException(422, f"{key}는 100%를 초과할 수 없습니다.")

    settings = db.get(CompanyAnalysisSettings, user.company_id)
    if settings is None:
        settings = CompanyAnalysisSettings(company_id=user.company_id)
        db.add(settings)
    if "sub_industry" in data:
        settings.sub_industry = data["sub_industry"] or ""
    if "template_id" in data:
        settings.template_id = data["template_id"]
    if goals:
        current = dict(settings.goals or {})
        current.update(goals)
        settings.goals = current
    if risks:
        current = dict(settings.risk_thresholds or {})
        current.update(risks)
        settings.risk_thresholds = current
    if prefs:
        settings.data_preferences = {**(settings.data_preferences or {}), **prefs}
    audit(db, user, "ANALYSIS_SETTINGS_UPDATE", "company_analysis_settings", user.company_id)
    db.commit()
    return build_analysis_context(db, user.company_id)


@company_router.put("/company")
def update_company(body: CompanyUpdate, user: User = Depends(require_write),
                   db: Session = Depends(get_db)):
    c = user.company
    if not c:
        raise HTTPException(404, "소속 기업이 없습니다.")
    data = body.model_dump(exclude_unset=True)
    if "business_number" in data or "corporate_number" in data:
        data["business_number"] = normalize_business_number(data.get("business_number") or c.business_number) or None
        data["corporate_number"] = normalize_business_number(data.get("corporate_number") or c.corporate_number)
    # 사업자 정보가 실제로 바뀐 경우에만 재검증 — 전체 폼을 보내는 설정 저장에서
    # 값이 동일하면 국세청 재확인을 생략한다(사업자번호 미등록 기업도 설정 저장 가능).
    verify_keys = {"business_number", "representative_name", "opening_date"}
    needs_verify = any(
        k in data and _verify_cmp(k, data[k]) != _verify_cmp(k, getattr(c, k))
        for k in verify_keys)
    for k, v in data.items():
        setattr(c, k, v)
    # 사업자등록번호가 바뀌면 재검증 — 정상 확인 시 승인 상태 갱신
    if needs_verify:
        if not valid_business_checksum(c.business_number):
            raise HTTPException(400, "사업자등록번호 형식이 올바르지 않습니다. 숫자 10자리의 실제 번호인지 확인해 주세요.")
        if not normalize_opening_date(c.opening_date):
            raise HTTPException(400, "개업일자가 올바르지 않습니다. 사업자등록증의 개업연월일 8자리를 입력해 주세요.")
        c.opening_date = normalize_opening_date(c.opening_date)
        _check_duplicate_bno(db, c.business_number, exclude_id=c.id)
        result = _run_verification(c)
        apply_verification(c, result)
    audit(db, user, "COMPANY_UPDATE", "company", c.id, f"수정 항목: {', '.join(data.keys())}")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "이미 등록된 사업자등록번호입니다. 다른 번호인지 확인해 주세요.")
    # 프로필 변경 → 자동 재분석 트리거 (지시서 §18). 사용자 직접 변경이므로 강제 실행.
    try:
        from ..services.analysis_engine import run_pipeline
        run_pipeline(db, c.id, trigger="profile", force=True)
        db.commit()
    except Exception:
        db.rollback()   # 재분석 실패가 프로필 저장을 실패시키지 않음
    return company_dict(c)


@company_router.post("/company/reverify")
def reverify_company(user: User = Depends(require_write), db: Session = Depends(get_db)):
    """사업자 인증 재검증 — 국세청 확인이 지연됐거나 정보를 고친 뒤 수동 재시도.

    반복 요청 제한: 마지막 시도 후 60초 이내면 429 — 국세청 호출 한도 보호.
    """
    c = user.company
    if not c:
        raise HTTPException(404, "소속 기업이 없습니다.")
    if not valid_business_checksum(c.business_number) or not normalize_opening_date(c.opening_date):
        raise HTTPException(400, "사업자등록번호·대표자명·개업일자를 먼저 올바르게 입력해 주세요.")
    if c.last_verification_at and (datetime.utcnow() - c.last_verification_at).total_seconds() < REVERIFY_MIN_INTERVAL_SEC:
        raise HTTPException(429, "인증 요청이 너무 잦습니다. 잠시 후 다시 시도해 주세요.")
    # 시도 시각을 먼저 커밋 — 동시 재인증 요청이 있어도 먼저 커밋된 시각이 보여 한 건만 진행
    c.last_verification_at = datetime.utcnow()
    db.commit()
    snapshot = (c.business_number, c.representative_name, c.opening_date)
    result = verify_business(*snapshot)
    # 인증 응답이 오는 동안 다른 요청이 정보를 바꿨다면 이 결과는 폐기 — 잘못된 반영 방지
    db.expire(c)
    db.refresh(c)
    current = (c.business_number, c.representative_name, c.opening_date)
    if current != snapshot:
        audit(db, user, "COMPANY_REVERIFY", "company", c.id, "인증 중 정보 변경으로 결과 미반영")
        db.commit()
        return company_dict(c)
    apply_verification(c, result)
    audit(db, user, "COMPANY_REVERIFY", "company", c.id, f"재인증 결과: {result['status']}")
    db.commit()
    return company_dict(c)


@company_router.get("/users")
def list_users(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.company_id:
        return []
    rows = (
        db.query(User, Membership)
        .join(Membership, Membership.user_id == User.id)
        .filter(Membership.company_id == user.company_id)
        .all()
    )
    return [{"id": u.id, "email": u.email, "name": u.name, "role": m.role,
             "is_active": u.is_active} for u, m in rows]


@company_router.put("/users/{user_id}")
def update_user(user_id: int, body: UserUpdate,
                actor: User = Depends(require_admin), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    target_m = _membership(db, user_id, actor.company_id) if actor.company_id else None
    if not target or not target_m:
        raise HTTPException(404, "사용자를 찾을 수 없습니다.")
    data = body.model_dump(exclude_unset=True)

    if "role" in data:
        new_role = data["role"]
        if new_role not in VALID_ROLES:
            raise HTTPException(400, "올바르지 않은 권한 값입니다.")
        # OWNER 보호: OWNER 변경·부여는 OWNER만 가능
        if target_m.role == "OWNER" and actor.role != "OWNER":
            raise HTTPException(403, "OWNER 권한 사용자는 OWNER만 변경할 수 있습니다.")
        if new_role == "OWNER" and actor.role != "OWNER":
            raise HTTPException(403, "OWNER 권한은 OWNER만 부여할 수 있습니다.")
        target_m.role = new_role
        if target.company_id == actor.company_id:
            target.role = new_role  # 활성 기업 권한 동기화
    if "name" in data and data["name"]:
        target.name = data["name"]
    audit(db, actor, "USER_UPDATE", "user", target.id, f"{target.name}: {data}")
    db.commit()
    return {"id": target.id, "email": target.email, "name": target.name,
            "role": target_m.role, "is_active": target.is_active}


@company_router.delete("/users/{user_id}")
def deactivate_user(user_id: int, actor: User = Depends(require_admin),
                    db: Session = Depends(get_db)):
    """사용자 접근 해제 — 계정 비활성화 + 해당 기업 소속 제거."""
    target = db.get(User, user_id)
    target_m = _membership(db, user_id, actor.company_id) if actor.company_id else None
    if not target or not target_m:
        raise HTTPException(404, "사용자를 찾을 수 없습니다.")
    if target_m.role == "OWNER" and actor.role != "OWNER":
        raise HTTPException(403, "OWNER는 OWNER만 해제할 수 있습니다.")
    if target.id == actor.id:
        raise HTTPException(400, "본인 계정은 해제할 수 없습니다.")
    db.delete(target_m)
    if target.company_id == actor.company_id:
        target.company_id = None
    if not db.query(Membership).filter(Membership.user_id == target.id).count():
        target.is_active = False
    audit(db, actor, "USER_DEACTIVATE", "user", target.id, target.name)
    db.commit()
    return {"ok": True}


# ----- 기업 사용자 초대 -----

@company_router.post("/invites")
def create_invite(body: InviteCreate, actor: User = Depends(require_admin),
                  db: Session = Depends(get_db)):
    if not actor.company_id:
        raise HTTPException(400, "소속 기업이 없습니다.")
    if body.role not in INVITABLE_ROLES:
        raise HTTPException(400, f"초대 가능한 권한: {', '.join(sorted(INVITABLE_ROLES))}")
    email = body.email.strip().lower()
    # 이미 소속된 사용자는 초대 불가
    existing = db.query(User).filter(User.email == email).first()
    if existing and _membership(db, existing.id, actor.company_id):
        raise HTTPException(409, "이미 해당 기업에 소속된 사용자입니다.")
    # 동일 이메일 대기 중 초대가 있으면 갱신
    db.query(CompanyInvite).filter(
        CompanyInvite.company_id == actor.company_id,
        CompanyInvite.email == email,
        CompanyInvite.status == "pending").delete()

    token = generate_token()
    inv = CompanyInvite(
        company_id=actor.company_id, email=email, role=body.role,
        token_hash=hash_token(token), invited_by=actor.name,
        expires_at=datetime.utcnow() + timedelta(days=INVITE_TTL_DAYS))
    db.add(inv)
    audit(db, actor, "INVITE_CREATE", "invite", inv.id or "", f"{email} → {body.role}")
    # 초대 안내 이메일을 발송 큐에 적재 — SMTP 설정 시 자동 발송, 미설정이면
    # '발송 대기'로 남아 설정 후 자동 발송된다.
    from ..services.delivery_service import enqueue_delivery
    company_name = actor.company.name if actor.company else ""
    enqueue_delivery(
        db, actor.company_id, "email", email,
        f"[dayribbon] {company_name} 워크스페이스 초대",
        f"{actor.name}님이 {company_name} 워크스페이스에 초대했습니다.\n\n"
        f"역할: {body.role}\n초대 토큰: {token}\n\n"
        f"서비스에 가입한 뒤 '초대 수락'에 이 토큰을 입력하면 합류됩니다. "
        f"토큰은 {INVITE_TTL_DAYS}일간 유효합니다.")
    db.commit()
    # SMTP 미설정 대비 — 초대 토큰을 응답에도 포함(실발송 확인 후 제거 검토)
    return {"invite": invite_dict(inv), "invite_token": token,
            "note": "초대 안내가 발송 큐에 등록되었습니다. SMTP 미설정 시 대기 상태로 남습니다."}


@company_router.get("/invites")
def list_invites(actor: User = Depends(require_admin), db: Session = Depends(get_db)):
    if not actor.company_id:
        return []
    _expire_invites(db, actor.company_id)
    rows = db.query(CompanyInvite).filter(
        CompanyInvite.company_id == actor.company_id).order_by(
        CompanyInvite.created_at.desc()).limit(100).all()
    return [invite_dict(i) for i in rows]


@company_router.post("/invites/{invite_id}/cancel")
def cancel_invite(invite_id: int, actor: User = Depends(require_admin),
                  db: Session = Depends(get_db)):
    inv = db.get(CompanyInvite, invite_id)
    if not inv or inv.company_id != actor.company_id:
        raise HTTPException(404, "초대를 찾을 수 없습니다.")
    if inv.status != "pending":
        raise HTTPException(400, f"취소할 수 없는 상태입니다: {inv.status}")
    inv.status = "cancelled"
    audit(db, actor, "INVITE_CANCEL", "invite", inv.id, inv.email)
    db.commit()
    return {"ok": True}


@company_router.post("/invites/accept")
def accept_invite(body: InviteAccept, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    """초대 수락 — 초대 이메일과 로그인 계정이 일치해야 한다."""
    inv = db.query(CompanyInvite).filter(
        CompanyInvite.token_hash == hash_token(body.token.strip())).first()
    if not inv or inv.status != "pending":
        raise HTTPException(400, "유효하지 않은 초대입니다.")
    if inv.expires_at < datetime.utcnow():
        inv.status = "expired"
        db.commit()
        raise HTTPException(400, "만료된 초대입니다.")
    if inv.email != user.email:
        raise HTTPException(403, "초대된 이메일과 로그인 계정이 다릅니다.")
    if _membership(db, user.id, inv.company_id):
        inv.status = "accepted"
        db.commit()
        raise HTTPException(409, "이미 해당 기업에 소속되어 있습니다.")

    m = Membership(user_id=user.id, company_id=inv.company_id, role=inv.role)
    db.add(m)
    inv.status = "accepted"
    inv.accepted_by = user.email
    _activate_company(user, m)
    audit(db, user, "INVITE_ACCEPT", "invite", inv.id, f"{inv.email} → {inv.role}")
    db.commit()
    company = db.get(Company, inv.company_id)
    return {"company": company_dict(company), "role": inv.role}


def _expire_invites(db: Session, company_id: int):
    now = datetime.utcnow()
    db.query(CompanyInvite).filter(
        CompanyInvite.company_id == company_id,
        CompanyInvite.status == "pending",
        CompanyInvite.expires_at < now).update({"status": "expired"})
    db.flush()
