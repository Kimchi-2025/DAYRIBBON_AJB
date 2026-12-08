"""사업자등록정보 검증 — 체크섬(오프라인) + 국세청 진위확인·상태조회 API(온라인).

국세청 오픈API 2종 사용 (공공데이터포털 15081808):
- 진위확인(validate): 사업자등록번호·대표자명·개업일자가 국세청 등록 정보와 일치하는지 확인
- 상태조회(status): 계속사업자/휴업자/폐업자 여부 조회

설계 원칙:
- 통신 오류·타임아웃·한도 초과는 '불일치'가 아니라 pending — 절대 자동 승인도 자동 거절도 하지 않음
- 두 검증(진위확인 일치 + 계속사업자)을 모두 통과한 경우에만 approved
- 진위확인은 "등록 정보 일치" 확인이며, 실제 기업 소속·대표자 본인 인증은 아님(화면·문서에 명시)
"""
import re
from datetime import datetime
from urllib.parse import unquote

import httpx

from ..config import NTS_API_KEY, NTS_API_TIMEOUT_SEC

STATUS_URL = "https://api.odcloud.kr/api/nts-businessman/v1/status"
VALIDATE_URL = "https://api.odcloud.kr/api/nts-businessman/v1/validate"

# b_stt_cd: 01 계속사업자 / 02 휴업자 / 03 폐업자
CONTINUE_CD = "01"


def normalize_business_number(value: str) -> str:
    """하이픈·공백 제거 후 숫자만 남긴다."""
    return re.sub(r"\D", "", value or "")


def normalize_opening_date(value: str) -> str:
    """개업일자를 국세청 요구 형식(yyyymmdd, 숫자 8자리)으로 변환한다.

    입력은 yyyy-mm-dd, yyyy.mm.dd, yyyymmdd 모두 허용. 잘못된 날짜는 빈 문자열.
    """
    digits = re.sub(r"\D", "", value or "")
    if len(digits) != 8:
        return ""
    try:
        datetime.strptime(digits, "%Y%m%d")
    except ValueError:
        return ""
    return digits


def valid_business_checksum(bno: str) -> bool:
    """사업자등록번호 10자리 체크섬 검증 (국세청 공식 산식)."""
    digits = normalize_business_number(bno)
    if len(digits) != 10:
        return False
    weights = [1, 3, 7, 1, 3, 7, 1, 3]
    total = sum(int(digits[i]) * weights[i] for i in range(8))
    total += (int(digits[8]) * 5) // 10
    check = (10 - (total % 10)) % 10
    return check == int(digits[9])


def valid_corporate_number(value: str) -> bool:
    """법인등록번호는 13자리 숫자 형식만 확인한다 (선택 입력)."""
    digits = normalize_business_number(value)
    return len(digits) == 13


def _service_key() -> str:
    """인증키 이중 인코딩 방지 — 포털이 발급하는 키는 이미 URL 인코딩된 경우가 많아,
    %가 포함돼 있으면 한 번 디코딩한 뒤 httpx가 정확히 한 번만 인코딩하게 한다."""
    if not NTS_API_KEY:
        return ""
    return unquote(NTS_API_KEY) if "%" in NTS_API_KEY else NTS_API_KEY


def lookup_nts_status(bno: str) -> dict:
    """국세청 사업자등록 상태조회 API.

    반환: {"available": bool, "status_cd": str, "status": str, "error": str}
    available=False — 키 미설정·통신 오류·한도 초과 등 확인 불가(pending 근거).
    """
    digits = normalize_business_number(bno)
    if not _service_key():
        return {"available": False, "status_cd": "", "status": "", "error": "국세청 API 키 미설정"}
    try:
        r = httpx.post(
            STATUS_URL,
            params={"serviceKey": _service_key()},
            json={"b_no": [digits]},
            timeout=NTS_API_TIMEOUT_SEC,
        )
        r.raise_for_status()
        rows = (r.json() or {}).get("data") or []
        if not rows:
            return {"available": True, "status_cd": "", "status": "", "error": ""}
        row = rows[0]
        return {"available": True, "status_cd": str(row.get("b_stt_cd", "") or "").strip(),
                "status": (row.get("b_stt") or "").strip(), "error": ""}
    except (httpx.HTTPError, ValueError) as exc:
        # 키·응답 내용이 로그에 남지 않도록 예외 메시지를 축약 — 원문에 URL(키)이 포함될 수 있음
        kind = "타임아웃" if isinstance(exc, httpx.TimeoutException) else "통신 오류"
        return {"available": False, "status_cd": "", "status": "", "error": f"국세청 상태조회 {kind}"}


def validate_nts_registration(bno: str, representative: str, opening_date: str) -> dict:
    """국세청 사업자등록정보 진위확인 API — 번호·대표자명·개업일자 일치 여부.

    반환: {"available": bool, "valid": bool, "message": str}
    available=False — 확인 불가(pending). valid=False — 정보 불일치(rejected).
    """
    digits = normalize_business_number(bno)
    start_dt = normalize_opening_date(opening_date)
    if not _service_key():
        return {"available": False, "valid": False, "message": "국세청 API 키 미설정"}
    try:
        r = httpx.post(
            VALIDATE_URL,
            params={"serviceKey": _service_key()},
            json={"businesses": [{
                "b_no": digits,
                "start_dt": start_dt,
                "p_nm": (representative or "").strip(),
                "p_nm2": "", "b_nm": "", "corp_no": "", "b_sector": "", "b_type": "",
            }]},
            timeout=NTS_API_TIMEOUT_SEC,
        )
        r.raise_for_status()
        body = r.json() or {}
        rows = body.get("data") or []
        if body.get("status_code") != "OK" or not rows:
            # 요청 자체는 성립하나 확인 불가 — 거절 근거로 쓰지 않음
            return {"available": False, "valid": False, "message": "국세청 진위확인 응답 없음"}
        row = rows[0]
        if str(row.get("valid", "")).strip() == "01":
            return {"available": True, "valid": True, "message": ""}
        msg = (row.get("valid_msg") or "").strip() or "사업자등록정보가 국세청 등록 내용과 일치하지 않습니다."
        return {"available": True, "valid": False, "message": msg}
    except (httpx.HTTPError, ValueError) as exc:
        kind = "타임아웃" if isinstance(exc, httpx.TimeoutException) else "통신 오류"
        return {"available": False, "valid": False, "message": f"국세청 진위확인 {kind}"}


def verify_business(bno: str, representative: str = "", opening_date: str = "") -> dict:
    """종합 검증 — 체크섬 → 진위확인 → 상태조회 순서.

    반환: {"status": "approved|pending|rejected", "note": str, "verified": bool}
    - approved: 진위확인 일치 + 계속사업자
    - pending: 확인 불가(키 없음·통신 오류·한도 초과·반영 지연) — 절대 자동 승인/거절 아님
    - rejected: 형식 오류·정보 불일치·휴업/폐업·미등록
    """
    digits = normalize_business_number(bno)
    if len(digits) != 10:
        return {"status": "rejected", "note": "사업자등록번호는 숫자 10자리여야 합니다.", "verified": False}
    if not valid_business_checksum(digits):
        return {"status": "rejected", "note": "사업자등록번호 형식이 올바르지 않습니다. 실제 번호인지 확인해 주세요.", "verified": False}

    if not representative.strip() or not normalize_opening_date(opening_date):
        # 필수 입력이 없으면 진위확인 자체가 불가 — 형식 미비로 등록 단계에서 차단됨(방어적)
        return {"status": "rejected", "note": "대표자명과 개업일자를 입력해야 사업자 확인이 가능합니다.", "verified": False}

    # 1단계: 진위확인 — 등록 정보 일치 여부
    val = validate_nts_registration(digits, representative, opening_date)
    if not val["available"]:
        return {"status": "pending",
                "note": "국세청 확인이 일시적으로 불가능합니다(통신 오류·한도 초과·신규 사업자 반영 지연 등). 확인 후 자동으로 처리됩니다.",
                "verified": False}
    if not val["valid"]:
        return {"status": "rejected",
                "note": f"사업자등록정보 불일치 — 대표자명 또는 개업일자가 국세청 등록 내용과 다릅니다. ({val['message']})"[:300],
                "verified": True}

    # 2단계: 상태조회 — 계속사업자 여부
    st = lookup_nts_status(digits)
    if not st["available"]:
        return {"status": "pending",
                "note": "사업자 정보는 일치하나 운영 상태 확인이 일시적으로 불가능합니다. 확인 후 자동으로 처리됩니다.",
                "verified": False}
    if st["status_cd"] == CONTINUE_CD:
        return {"status": "approved", "note": "국세청 진위확인 일치 · 계속사업자 확인 완료", "verified": True}
    if st["status_cd"] in ("02", "03"):
        label = "휴업" if st["status_cd"] == "02" else "폐업"
        return {"status": "rejected", "note": f"국세청 등록 상태가 '{label}'입니다. 계속사업자만 가입할 수 있습니다.", "verified": True}
    if not st["status_cd"]:
        # 진위확인은 통과했는데 상태가 비어 있으면 등록 반영 지연일 수 있음 — 거절하지 않고 대기
        return {"status": "pending",
                "note": "사업자 정보는 일치하나 국세청 상태 정보가 아직 반영되지 않았습니다. 확인 후 자동으로 처리됩니다.",
                "verified": False}
    return {"status": "rejected", "note": "국세청에 등록되지 않은 사업자등록번호입니다.", "verified": True}


# 하위 호환 — 기존 호출부(테스트 등)에서 쓰는 이름 유지
def verify_business_number(bno: str) -> dict:
    return verify_business(bno, representative="-", opening_date="20000101")


def apply_verification(company, result: dict) -> None:
    """검증 결과를 기업 레코드에 반영한다."""
    company.verification_status = result["status"]
    company.verification_note = result["note"][:300]
    company.verified_at = datetime.utcnow() if result["verified"] else None
    company.last_verification_at = datetime.utcnow()
    if result["status"] == "approved" and result["verified"]:
        company.verification_method = "nts_validated"
