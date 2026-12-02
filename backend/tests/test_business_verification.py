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
                    json={"name": "형식오류기업", "business_number": "1234567890"})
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
                    json={"name": "대기기업", "business_number": "1234567896"})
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
