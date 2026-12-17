"""기업별 ERP 연결 보안 — 토큰 암호화와 SSRF 방어.

- 토큰은 Fernet(대칭 암호화)로만 저장한다. 키는 환경변수 ERP_TOKEN_ENCRYPTION_KEY에
  DB와 분리 보관하며, 미설정 시 연결 저장 자체를 거부한다(안전한 실패).
- 외부 ERP 주소는 저장·요청 두 시점 모두 검증한다. 검증 없는 요청 경로를 두지 않는다.
"""
import ipaddress
import socket
import threading
from urllib.parse import urlparse

import httpx

from cryptography.fernet import Fernet, InvalidToken

from .. import config


class ERPConnectionSecurityError(Exception):
    pass


def generate_key():
    return Fernet.generate_key().decode()


def _fernet():
    key = (config.ERP_TOKEN_ENCRYPTION_KEY or "").strip()
    if not key:
        raise ERPConnectionSecurityError(
            "ERP_TOKEN_ENCRYPTION_KEY가 설정되지 않았습니다. 토큰을 안전하게 저장할 수 없어 연결을 차단합니다.")
    try:
        return Fernet(key.encode())
    except (ValueError, TypeError) as exc:
        raise ERPConnectionSecurityError("ERP_TOKEN_ENCRYPTION_KEY 형식이 올바르지 않습니다.") from exc


def encrypt_token(token):
    """인증 토큰을 암호화한다. 절대 평문을 반환하거나 로그에 남기지 않는다."""
    if not token or not isinstance(token, str):
        raise ERPConnectionSecurityError("인증 토큰이 비어 있습니다.")
    return _fernet().encrypt(token.encode()).decode()


def decrypt_token(encrypted):
    try:
        return _fernet().decrypt(encrypted.encode()).decode()
    except InvalidToken as exc:
        raise ERPConnectionSecurityError("저장된 인증 토큰을 복호화할 수 없습니다(키 불일치).") from exc


def rotate_token(encrypted, new_key):
    """키 교체: 구 키로 복호화 후 신규 키로 재암호화한 값을 반환한다."""
    plaintext = decrypt_token(encrypted)
    try:
        return Fernet(new_key.encode()).encrypt(plaintext.encode()).decode()
    except (ValueError, TypeError) as exc:
        raise ERPConnectionSecurityError("신규 암호화 키 형식이 올바르지 않습니다.") from exc


def _blocked_ip(ip):
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return True
    return (addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_multicast
            or addr.is_reserved or addr.is_unspecified
            or str(addr) == "169.254.169.254")  # 클라우드 메타데이터


def validate_erp_base_url(url, *, resolve_dns=True):
    """SSRF 방어 — HTTPS 공개 주소만 허용한다.

    저장 시점과 실제 요청 시점 양쪽에서 호출해야 하며, DNS 해석 결과의 모든 주소를
    검사해 rebinding(한 번은 공개·한 번은 사설로 해석)을 차단한다.
    반환: 정규화된 base url. 실패 시 ERPConnectionSecurityError.
    """
    if not url or not isinstance(url, str):
        raise ERPConnectionSecurityError("ERP API 주소가 비어 있습니다.")
    parsed = urlparse(url.strip())
    if parsed.scheme != "https":
        raise ERPConnectionSecurityError("ERP API 주소는 https만 허용됩니다.")
    if not parsed.hostname:
        raise ERPConnectionSecurityError("ERP API 주소의 호스트가 없습니다.")
    if parsed.username or parsed.password:
        raise ERPConnectionSecurityError("ERP API 주소에 인증정보를 포함할 수 없습니다.")
    host = parsed.hostname.lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".localhost") or host.endswith(".local"):
        raise ERPConnectionSecurityError("내부 네트워크 주소는 허용되지 않습니다.")
    # 호스트가 IP 리터럴이면 직접 검사 — 호스트명은 DNS 검증 단계로 넘긴다
    try:
        ipaddress.ip_address(host)
        ips = [host]
    except ValueError:
        ips = []
    if ips and _blocked_ip(ips[0]):
        raise ERPConnectionSecurityError("사설·예약·내부 IP 주소는 허용되지 않습니다.")
    if not ips and resolve_dns:
        try:
            infos = socket.getaddrinfo(host, parsed.port or 443, proto=socket.IPPROTO_TCP)
        except socket.gaierror as exc:
            raise ERPConnectionSecurityError("ERP API 호스트를 DNS에서 확인할 수 없습니다.") from exc
        ips = sorted({info[4][0] for info in infos})
    if resolve_dns or ips:
        for ip in ips:
            if _blocked_ip(ip):
                raise ERPConnectionSecurityError(
                    f"ERP API 호스트의 주소({ip})가 사설·예약·내부 네트워크입니다.")
    normalized = f"https://{host}"
    if parsed.port:
        normalized += f":{parsed.port}"
    if parsed.path and parsed.path != "/":
        normalized += parsed.path.rstrip("/")
    return normalized


# DNS pinning 동안 전역 해석을 직렬화하는 잠금 — ERP 요청 수가 적어(기업별 제한)
# 짧은 구간의 직렬화 비용보다 rebinding 창을 닫는 것이 우선이다.
_pin_lock = threading.Lock()

MAX_RESPONSE_BYTES = 512 * 1024
CONNECT_TIMEOUT = 8.0


class _PinnedResolver:
    """검증된 IP로만 해석되도록 getaddrinfo를 제한한다.

    DNS 사전 검사와 실제 연결 사이에 재해석이 달라지는 rebinding을 차단하기 위해
    연결 시점의 해석을 검증 당시 확보한 공개 IP 집합으로 고정한다.
    대상 호스트명만 고정하고 다른 이름은 원래 해석에 위임한다.
    """

    def __init__(self, host, ips):
        self.host = host
        self.ips = list(ips)
        self._orig = None

    def _resolve(self, host, port, family=0, type=0, proto=0, flags=0):
        if isinstance(host, str) and host.lower().rstrip(".") == self.host:
            results = []
            for ip in self.ips:
                fam = socket.AF_INET6 if ":" in ip else socket.AF_INET
                results.append((fam, socket.SOCK_STREAM, 6, "", (ip, port)))
            return results
        return self._orig(host, port, family, type, proto, flags)

    def __enter__(self):
        self._orig = socket.getaddrinfo
        socket.getaddrinfo = self._resolve
        return self

    def __exit__(self, *exc):
        socket.getaddrinfo = self._orig
        return False


def resolve_public_ips(host, port=443):
    """호스트를 해석해 모든 IP가 공개 주소임을 확인하고 IP 목록을 반환한다."""
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise ERPConnectionSecurityError("ERP API 호스트를 DNS에서 확인할 수 없습니다.") from exc
    ips = sorted({info[4][0] for info in infos})
    if not ips:
        raise ERPConnectionSecurityError("ERP API 호스트의 DNS 해석 결과가 없습니다.")
    for ip in ips:
        if _blocked_ip(ip):
            raise ERPConnectionSecurityError(f"ERP API 호스트의 주소({ip})가 사설·예약·내부 네트워크입니다.")
    return ips


def secure_erp_get(url, *, params=None, token=None, timeout=CONNECT_TIMEOUT,
                   max_bytes=MAX_RESPONSE_BYTES):
    """SSRF·rebinding 방어가 적용된 ERP GET 요청.

    - 저장된 주소를 요청 시점에 다시 검증한다(입력 시점 검증만으로 우회 불가).
    - 연결 시점 DNS 해석을 검증된 공개 IP로 고정해 rebinding을 차단한다.
    - 리다이렉트를 따르지 않는다 — 인증 헤더가 다른 호스트로 새는 것을 원천 차단.
    - 응답 본문을 스트리밍으로 읽어 크기 상한을 실제로 강제한다.
    """
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ERPConnectionSecurityError("ERP API 주소는 https만 허용됩니다.")
    host = parsed.hostname.lower()
    ips = resolve_public_ips(host, parsed.port or 443)
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    # pinning은 프로세스 전역 해석을 바꾸므로 잠금으로 직렬화한다.
    with _pin_lock:
        with _PinnedResolver(host, ips):
            with httpx.Client(timeout=timeout, follow_redirects=False) as client:
                with client.stream("GET", url, params=params, headers=headers) as response:
                    if 300 <= response.status_code < 400:
                        raise ERPConnectionSecurityError(
                            "ERP API가 리다이렉트를 반환했습니다 — 인증정보 보호를 위해 차단합니다.")
                    chunks = []
                    total = 0
                    for chunk in response.iter_bytes(65536):
                        total += len(chunk)
                        if total > max_bytes:
                            raise ERPConnectionSecurityError("ERP API 응답이 크기 상한을 초과했습니다.")
                        chunks.append(chunk)
    body = b"".join(chunks)
    return response.status_code, body
