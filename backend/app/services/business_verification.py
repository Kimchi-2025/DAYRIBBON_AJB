"""사업자등록번호 검증 — 체크섬(오프라인) + 국세청 상태조회 API(온라인).

국세청 API 키(NTS_API_KEY)가 없거나 호출이 실패해도 서비스가 멈추지 않고
pending 상태로 남긴다 — 키 발급 후 재검증으로 자연스럽게 승인되는 구조.
"""
import re
from datetime import datetime

import httpx

from ..config import NTS_API_KEY, NTS_API_TIMEOUT_SEC

STATUS_URL = "https://api.odcloud.kr/api/nts-businessman/v1/status"

# 계속사업자만 자동 승인 — 휴업·폐업·미등록은 거절
AUTO_APPROVE_STATUS = "계속사업자"


def normalize_business_number(value: str) -> str:
    """하이픈·공백 제거 후 숫자만 남긴다."""
    return re.sub(r"\D", "", value or "")


def valid_business_checksum(bno: str) -> bool:
    """사업자등록번호 10자리 체크섬 검증 (국세청 공식 산식).

    가중치 1,3,7,1,3,7,1,3 곱셈 합 + 9번째 자리×5/10 — 10의 보수가
    마지막 자리와 일치해야 한다. 형식만 맞춘 가짜 번호의 1차 차단.
    """
    digits = normalize_business_number(bno)
    if len(digits) != 10:
        return False
    weights = [1, 3, 7, 1, 3, 7, 1, 3]
    total = sum(int(digits[i]) * weights[i] for i in range(8))
    total += (int(digits[8]) * 5) // 10
    check = (10 - (total % 10)) % 10
    return check == int(digits[9])


def valid_corporate_number(value: str) -> bool:
    """법인등록번호는 13자리 숫자 형식만 확인한다 (선택 입력이라 가볍게)."""
    digits = normalize_business_number(value)
    return len(digits) == 13


def lookup_nts_status(bno: str) -> dict:
    """국세청 사업자등록 상태조회 API 호출.

    반환: {"available": bool, "status": str, "error": str}
    available=False 이면 키 미설정·통신 오류 — pending 유지 근거.
    """
    digits = normalize_business_number(bno)
    if not NTS_API_KEY:
        return {"available": False, "status": "", "error": "국세청 API 키가 설정되지 않았습니다."}
    try:
        r = httpx.post(
            STATUS_URL,
            params={"serviceKey": NTS_API_KEY},
            json={"b_no": [digits]},
            timeout=NTS_API_TIMEOUT_SEC,
        )
        r.raise_for_status()
        rows = (r.json() or {}).get("data") or []
        if not rows:
            return {"available": True, "status": "", "error": "조회 결과가 없습니다."}
        row = rows[0]
        return {"available": True, "status": row.get("b_stt", ""), "error": ""}
    except (httpx.HTTPError, ValueError) as exc:
        return {"available": False, "status": "", "error": f"국세청 조회 실패: {str(exc)[:120]}"}


def verify_business_number(bno: str) -> dict:
    """종합 검증 — 체크섬 → 국세청 조회 순서.

    반환: {"status": "approved|pending|rejected", "note": str, "verified": bool}
    """
    digits = normalize_business_number(bno)
    if len(digits) != 10:
        return {"status": "rejected", "note": "사업자등록번호는 숫자 10자리여야 합니다.", "verified": False}
    if not valid_business_checksum(digits):
        return {"status": "rejected", "note": "사업자등록번호 형식이 올바르지 않습니다. 번호를 확인해 주세요.", "verified": False}

    looked = lookup_nts_status(digits)
    if not looked["available"]:
        # 키 미설정·통신 오류 — 거절이 아니라 대기. 키 발급 후 재검증으로 승인 가능
        return {"status": "pending", "note": "사업자 확인이 아직 완료되지 않았습니다. 확인 후 이용이 활성화됩니다.", "verified": False}

    if looked["status"] == AUTO_APPROVE_STATUS:
        return {"status": "approved", "note": "국세청 등록 계속사업자 확인 완료", "verified": True}
    if looked["status"]:
        return {"status": "rejected", "note": f"국세청 등록 상태가 '{looked['status']}'입니다. 계속사업자만 가입할 수 있습니다.", "verified": True}
    return {"status": "rejected", "note": "국세청에 등록되지 않은 사업자등록번호입니다.", "verified": True}


def apply_verification(company, result: dict) -> None:
    """검증 결과를 기업 레코드에 반영한다."""
    company.verification_status = result["status"]
    company.verification_note = result["note"][:300]
    company.verified_at = datetime.utcnow() if result["verified"] else None
