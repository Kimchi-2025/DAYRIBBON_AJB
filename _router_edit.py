# company.py 라우터 갱신 — 실행 후 삭제
import io, os

p = os.path.join(os.path.dirname(__file__), 'backend', 'app', 'routers', 'company.py')
s = io.open(p, encoding='utf-8').read()

# 1) import 갱신
old = """from ..services.business_verification import (
    apply_verification, normalize_business_number, valid_business_checksum,
    verify_business_number,
)"""
new = """from ..services.business_verification import (
    apply_verification, normalize_business_number, normalize_opening_date,
    valid_business_checksum, verify_business,
)"""
assert old in s, 'import'
s = s.replace(old, new)

# 2) 재인증 최소 간격 상수
old = 'INVITE_TTL_DAYS = 7'
new = """INVITE_TTL_DAYS = 7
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
        raise HTTPException(409, "이미 등록된 사업자등록번호입니다. 같은 사업자의 워크스페이스가 존재합니다.")"""
assert old in s, 'constants'
s = s.replace(old, new)

# 3) company_dict — 신규 필드 노출(대표자명은 본인 기업 조회 응답에만 포함 — 최소 수집 원칙)
old = '''        "verification_status": c.verification_status,
        "verification_note": c.verification_note,'''
new = '''        "verification_status": c.verification_status,
        "verification_note": c.verification_note,
        "verification_method": c.verification_method,
        "representative_name": c.representative_name,
        "opening_date": c.opening_date,'''
assert old in s, 'dict'
s = s.replace(old, new)

# 4) create_company — 정규화·중복 차단·진위확인
old = '''    data["business_number"] = normalize_business_number(data.get("business_number", ""))
    data["corporate_number"] = normalize_business_number(data.get("corporate_number", ""))
    # 형식(체크섬) 검증은 외부 조회와 무관하게 항상 수행 — 가짜 번호는 등록 자체 거절
    if not valid_business_checksum(data["business_number"]):
        raise HTTPException(400, "사업자등록번호 형식이 올바르지 않습니다. 숫자 10자리의 실제 번호인지 확인해 주세요.")
    result = verify_business_number(data["business_number"])
    c = Company(**data)'''
new = '''    data["business_number"] = normalize_business_number(data.get("business_number", ""))
    data["corporate_number"] = normalize_business_number(data.get("corporate_number", ""))
    data["opening_date"] = normalize_opening_date(data.get("opening_date", ""))
    # 형식(체크섬) 검증은 외부 조회와 무관하게 항상 수행 — 가짜 번호는 등록 자체 거절
    if not valid_business_checksum(data["business_number"]):
        raise HTTPException(400, "사업자등록번호 형식이 올바르지 않습니다. 숫자 10자리의 실제 번호인지 확인해 주세요.")
    if not data["opening_date"]:
        raise HTTPException(400, "개업일자가 올바르지 않습니다. 사업자등록증의 개업연월일 8자리를 입력해 주세요.")
    _check_duplicate_bno(db, data["business_number"])
    c = Company(**data)
    result = _run_verification(c)'''
assert old in s, 'create'
s = s.replace(old, new)

# 5) update_company — 3종 정보 변경 시 재검증 + 중복 차단
old = '''    if "business_number" in data:
        if not valid_business_checksum(c.business_number):
            raise HTTPException(400, "사업자등록번호 형식이 올바르지 않습니다. 숫자 10자리의 실제 번호인지 확인해 주세요.")
        result = verify_business_number(c.business_number)
        apply_verification(c, result)'''
new = '''    verify_keys = {"business_number", "representative_name", "opening_date"}
    if verify_keys & set(data):
        if not valid_business_checksum(c.business_number):
            raise HTTPException(400, "사업자등록번호 형식이 올바르지 않습니다. 숫자 10자리의 실제 번호인지 확인해 주세요.")
        if not normalize_opening_date(c.opening_date):
            raise HTTPException(400, "개업일자가 올바르지 않습니다. 사업자등록증의 개업연월일 8자리를 입력해 주세요.")
        c.opening_date = normalize_opening_date(c.opening_date)
        _check_duplicate_bno(db, c.business_number, exclude_id=c.id)
        result = _run_verification(c)
        apply_verification(c, result)'''
assert old in s, 'update'
s = s.replace(old, new)

# 6) 재인증 엔드포인트 — update_company 뒤에 추가
anchor = '''@company_router.get("/users")'''
reverify = '''@company_router.post("/company/reverify")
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
    result = _run_verification(c)
    apply_verification(c, result)
    audit(db, user, "COMPANY_REVERIFY", "company", c.id, f"재인증 결과: {result['status']}")
    db.commit()
    return company_dict(c)


'''
assert anchor in s, 'reverify anchor'
s = s.replace(anchor, reverify + anchor, 1)

io.open(p, 'w', encoding='utf-8').write(s)
print('라우터 완료')
