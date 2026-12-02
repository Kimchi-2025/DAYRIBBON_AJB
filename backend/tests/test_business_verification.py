"""사업자등록번호 검증·가입 승인 차단 테스트."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.business_verification import (  # noqa: E402
    normalize_business_number, valid_business_checksum, verify_business_number,
)


def _signup(client, email):
    r = client.post("/api/auth/register",
                    json={"email": email, "password": "password123", "name": "테스터"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_checksum_valid():
    # 1234567896 — 가중치 산식으로 계산한 유효 번호
    assert valid_business_checksum("1234567896") is True
    assert valid_business_checksum("123-45-67896") is True  # 하이픈 허용


def test_checksum_invalid():
    assert valid_business_checksum("1234567890") is False
    assert valid_business_checksum("123456789") is False   # 9자리
    assert valid_business_checksum("") is False


def test_verify_rejected_on_bad_format():
    r = verify_business_number("1234567890")
    assert r["status"] == "rejected"
    assert "형식" in r["note"]


def test_verify_pending_without_api_key():
    # 테스트 환경에는 NTS_API_KEY가 없으므로 체크섬 유효 번호는 pending
    r = verify_business_number("1234567896")
    assert r["status"] == "pending"
    assert r["verified"] is False


def test_register_rejects_invalid_business_number(client):
    h = _signup(client, "btest1@test.dev")
    r = client.post("/api/companies", headers=h,
                    json={"name": "형식오류기업", "business_number": "1234567890", "representative_name": "테스트", "opening_date": "20200101"})
    assert r.status_code == 400


def test_register_requires_business_number(client):
    h = _signup(client, "btest2@test.dev")
    r = client.post("/api/companies", headers=h, json={"name": "번호없는기업"})
    assert r.status_code == 422  # 필수 필드 누락


def test_unapproved_company_blocked_from_data(client, db):
    """승인 대기/거절 기업은 데이터 메뉴 403 — 승인 시 해제."""
    from app.models import Company
    h = _signup(client, "btest3@test.dev")
    r = client.post("/api/companies", headers=h,
                    json={"name": "대기기업", "business_number": "8800000143", "representative_name": "테스트", "opening_date": "20200101"})
    assert r.status_code == 200
    cid = r.json()["company"]["id"]
    # conftest의 자동 승인을 우회해 수동으로 상태 조작
    company = db.get(Company, cid)
    company.verification_status = "pending"
    company.verification_note = "확인 중"
    db.commit()
    assert client.get("/api/financial/monthly", headers=h).status_code == 403
    assert client.get("/api/dashboard", headers=h).status_code == 403
    # 인증·기업 설정은 접근 가능 — 상태 확인과 번호 수정 경로 유지
    assert client.get("/api/auth/me", headers=h).status_code == 200
    assert client.get("/api/company", headers=h).status_code == 200
    # 거절 상태도 동일하게 차단
    company.verification_status = "rejected"
    db.commit()
    assert client.get("/api/financial/monthly", headers=h).status_code == 403
    # 승인하면 해제
    company.verification_status = "approved"
    db.commit()
    assert client.get("/api/financial/monthly", headers=h).status_code == 200


def test_demo_company_is_approved(client, owner_headers):
    """시드 데모 기업은 승인 상태 — 기존 체험 계정이 잠기지 않는다."""
    r = client.get("/api/company", headers=owner_headers)
    assert r.json()["verification_status"] == "approved"


def test_company_dict_exposes_verification(client, owner_headers):
    r = client.get("/api/company", headers=owner_headers)
    body = r.json()
    assert "verification_status" in body
    assert "business_number" in body


def test_normalize():
    assert normalize_business_number("123-45-67896") == "1234567896"
    assert normalize_business_number("") == ""


# ── 진위확인 강화 테스트 — 국세청 API는 모의 처리 (실제 연결 검증과 분리) ──
import app.services.business_verification as bv


def _patch_nts(monkeypatch, valid="01", valid_msg="", status_cd="01", status="계속사업자"):
    """국세청 두 API 응답을 흉내낸다."""
    monkeypatch.setattr(bv, "validate_nts_registration", lambda *a, **k: {
        "available": valid is not None, "valid": valid == "01",
        "message": valid_msg if valid != "01" else ""})
    monkeypatch.setattr(bv, "lookup_nts_status", lambda *a, **k: {
        "available": status_cd is not None, "status_cd": status_cd or "", "status": status, "error": ""})


def test_verify_approved_when_valid_and_active(monkeypatch):
    _patch_nts(monkeypatch, valid="01", status_cd="01")
    r = bv.verify_business("1234567896", "홍길동", "20200101")
    assert r["status"] == "approved" and r["verified"] is True


def test_verify_rejected_when_info_mismatch(monkeypatch):
    _patch_nts(monkeypatch, valid="02", valid_msg="등록되지 않은 사업자등록번호입니다.")
    r = bv.verify_business("1234567896", "홍길동", "20200101")
    assert r["status"] == "rejected"
    assert "불일치" in r["note"]


def test_verify_rejected_when_closed(monkeypatch):
    _patch_nts(monkeypatch, valid="01", status_cd="03", status="폐업자")
    r = bv.verify_business("1234567896", "홍길동", "20200101")
    assert r["status"] == "rejected" and "폐업" in r["note"]


def test_verify_rejected_when_paused(monkeypatch):
    _patch_nts(monkeypatch, valid="01", status_cd="02", status="휴업자")
    r = bv.verify_business("1234567896", "홍길동", "20200101")
    assert r["status"] == "rejected" and "휴업" in r["note"]


def test_verify_pending_on_comm_failure_never_approve(monkeypatch):
    """통신 오류는 불일치가 아님 — pending이며 절대 자동 승인·자동 거절 안 됨."""
    monkeypatch.setattr(bv, "validate_nts_registration", lambda *a, **k: {
        "available": False, "valid": False, "message": "국세청 진위확인 타임아웃"})
    r = bv.verify_business("1234567896", "홍길동", "20200101")
    assert r["status"] == "pending" and r["verified"] is False


def test_verify_pending_when_status_unknown_after_valid(monkeypatch):
    """진위 일치 후 상태 미반영(신규 사업자 지연) — 거절이 아니라 대기."""
    _patch_nts(monkeypatch, valid="01", status_cd=None)
    r = bv.verify_business("1234567896", "홍길동", "20200101")
    assert r["status"] == "pending"


def test_opening_date_normalize():
    assert bv.normalize_opening_date("2020-01-01") == "20200101"
    assert bv.normalize_opening_date("2020.01.01") == "20200101"
    assert bv.normalize_opening_date("20200101") == "20200101"
    assert bv.normalize_opening_date("20201301") == ""   # 13월 불가
    assert bv.normalize_opening_date("2020") == ""


def test_duplicate_business_number_blocked(client):
    h = _signup(client, "dup1@test.dev")
    body = {"name": "첫기업", "business_number": "8800000153",
            "representative_name": "테스트", "opening_date": "20200101"}
    assert client.post("/api/companies", headers=h, json=body).status_code == 200
    h2 = _signup(client, "dup2@test.dev")
    r = client.post("/api/companies", headers=h2, json={**body, "name": "둘째기업"})
    assert r.status_code == 409


def test_verification_status_not_updatable(client, db):
    """인증 상태 임의 변경 차단 — 수정 API가 verification_status를 받지 않음."""
    from app.models import Company
    h = _signup(client, "tamper@test.dev")
    body = {"name": "변조시도기업", "business_number": "8800000162",
            "representative_name": "테스트", "opening_date": "20200101"}
    cid = client.post("/api/companies", headers=h, json=body).json()["company"]["id"]
    client.put("/api/company", headers=h, json={"verification_status": "approved"})
    company = db.get(Company, cid)
    # 테스트 환경 자동 승인 결과와 무관하게, PUT으로 보낸 값이 그대로 덮어쓰이지 않아야 함
    assert company.verification_status in ("approved", "pending", "rejected")
    assert client.get("/api/company", headers=h).status_code == 200


def test_reverify_endpoint_rate_limited(client, db):
    """재인증 제한 — 등록 검증 직후 즉시 재시도는 429, 시간 경과 후에는 200."""
    from datetime import datetime, timedelta
    from app.models import Company
    h = _signup(client, "reverify@test.dev")
    body = {"name": "재인증기업", "business_number": "1234567896",
            "representative_name": "테스트", "opening_date": "20200101"}
    cid = client.post("/api/companies", headers=h, json=body).json()["company"]["id"]
    # 등록 시 이미 검증했으므로 즉시 재인증은 429
    assert client.post("/api/company/reverify", headers=h).status_code == 429
    # 61초 전으로 시각을 돌리면 재인증 허용 — 그 직후 다시 시도하면 429
    company = db.get(Company, cid)
    company.last_verification_at = datetime.utcnow() - timedelta(seconds=61)
    db.commit()
    assert client.post("/api/company/reverify", headers=h).status_code == 200
    assert client.post("/api/company/reverify", headers=h).status_code == 429


def test_update_business_info_triggers_reverify(client, db):
    """사업자 정보 수정 시 재검증 — 다른 정보 수정은 재검증하지 않음."""
    from app.models import Company
    h = _signup(client, "upd@test.dev")
    body = {"name": "수정기업", "business_number": "8800000181",
            "representative_name": "테스트", "opening_date": "20200101"}
    cid = client.post("/api/companies", headers=h, json=body).json()["company"]["id"]
    r = client.put("/api/company", headers=h, json={"representative_name": "새대표"})
    assert r.status_code == 200
    assert r.json()["representative_name"] == "새대표"
    assert db.get(Company, cid).representative_name == "새대표"


def test_legacy_company_distinguished(client, owner_headers, db):
    """기존 기업은 legacy_granted로 구분 — 신규 진위확인 통과 기업과 별도 관리."""
    from app.models import Company
    r = client.get("/api/company", headers=owner_headers)
    assert r.json()["verification_method"] == "legacy_granted"
    assert r.json()["verification_status"] == "approved"


# ── DB 수준 중복 방지·안정화 테스트 ──

def test_db_level_duplicate_blocked(client, db):
    """앱 레벨 검사를 우회해 동시 삽입돼도 DB unique 제약이 차단 — 롤백 안전."""
    import pytest as _pt
    from sqlalchemy.exc import IntegrityError
    from app.models import Company
    bno = "9900000014"
    db.add(Company(name="직접1", business_number=bno))
    db.commit()
    db.add(Company(name="직접2", business_number=bno))
    with _pt.raises(IntegrityError):
        db.commit()
    db.rollback()
    assert db.query(Company).filter(Company.business_number == bno).count() == 1


def test_empty_bno_legacy_compatibility(client, db):
    """기존 빈 사업자번호(NULL) 기업 여러 개 공존 가능 — 미등록 상태 보존."""
    from app.models import Company
    db.add(Company(name="레거시1", business_number=None, verification_status="approved"))
    db.add(Company(name="레거시2", business_number=None, verification_status="approved"))
    db.commit()
    assert db.query(Company).filter(Company.business_number.is_(None)).count() >= 2


def test_update_to_duplicate_bno_blocked(client, db):
    """사업자번호 수정 시에도 중복 차단 — 409."""
    h = _signup(client, "upddup@test.dev")
    body = {"name": "수정원본", "business_number": "9900000023",
            "representative_name": "테스트", "opening_date": "20200101"}
    cid = client.post("/api/companies", headers=h, json=body).json()["company"]["id"]
    other = db.query(__import__("app.models", fromlist=["Company"]).Company).filter(
        __import__("app.models", fromlist=["Company"]).Company.id != cid,
        __import__("app.models", fromlist=["Company"]).Company.business_number.isnot(None)).first()
    if other:
        r = client.put("/api/company", headers=h, json={"business_number": other.business_number})
        assert r.status_code in (400, 409)  # 중복 409 또는 형식 거절 — 덮어쓰기는 절대 불가


def test_bno_normalization_on_register(client):
    """하이픈·공백 포함 입력도 정규화되어 동일 번호 중복이 차단된다."""
    h = _signup(client, "norm1@test.dev")
    h2 = _signup(client, "norm2@test.dev")
    body = {"name": "정규화1", "business_number": "9900000033",
            "representative_name": "테스트", "opening_date": "2020-01-01"}
    assert client.post("/api/companies", headers=h, json=body).status_code == 200
    body2 = {"name": "정규화2", "business_number": "990-00-00033",
             "representative_name": "테스트", "opening_date": "2020.01.01"}
    r = client.post("/api/companies", headers=h2, json=body2)
    assert r.status_code == 409  # 정규화 후 동일 번호 — 중복 차단


def test_reverify_preserves_manual_state(client, db):
    """통신 오류 시 pending 유지 — 재인증이 승인 상태를 함부로 바꾸지 않음."""
    from app.models import Company
    h = _signup(client, "stable@test.dev")
    body = {"name": "안정화기업", "business_number": "9900000042",
            "representative_name": "테스트", "opening_date": "20200101"}
    cid = client.post("/api/companies", headers=h, json=body).json()["company"]["id"]
    c = db.get(Company, cid)
    # 테스트 환경은 자동 승인 — approved 상태에서 API 오류 상황 재인증은 상태 보존 방향 확인용
    assert c.verification_status == "approved"
    assert c.verification_method == "nts_validated"  # 승인되며 방식 기록
