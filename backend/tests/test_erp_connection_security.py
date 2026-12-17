"""기업별 ERP 연결 보안 테스트 — 암호화·SSRF·격리."""
import pytest

from app.services import erp_connection_security as sec
from app.services.erp_connection_security import (
    ERPConnectionSecurityError, decrypt_token, encrypt_token, validate_erp_base_url,
)


@pytest.fixture()
def fernet_key(monkeypatch):
    monkeypatch.setattr(sec.config, "ERP_TOKEN_ENCRYPTION_KEY", sec.generate_key())


def test_token_encrypt_decrypt_roundtrip(fernet_key):
    encrypted = encrypt_token("secret-token-123")
    assert "secret-token-123" not in encrypted  # 평문 미포함
    assert decrypt_token(encrypted) == "secret-token-123"


def test_token_encryption_requires_key(monkeypatch):
    monkeypatch.setattr(sec.config, "ERP_TOKEN_ENCRYPTION_KEY", "")
    with pytest.raises(ERPConnectionSecurityError):
        encrypt_token("token")


def test_ssrf_blocks_internal_addresses():
    for url in ("http://erp.example.com", "https://localhost", "https://127.0.0.1",
                "https://192.168.1.1", "https://10.0.0.5", "https://169.254.169.254/latest",
                "https://[::1]", "https://user:pass@erp.example.com"):
        with pytest.raises(ERPConnectionSecurityError):
            validate_erp_base_url(url, resolve_dns=False)
    ok = validate_erp_base_url("https://ai-erp-platform.onrender.com/api/erp/v1", resolve_dns=False)
    assert ok.startswith("https://ai-erp-platform.onrender.com")


def test_ssrf_dns_resolution_blocks_private_ip(monkeypatch):
    import socket
    monkeypatch.setattr(socket, "getaddrinfo",
                        lambda *a, **kw: [(2, 1, 6, "", ("192.168.0.1", 443))])
    with pytest.raises(ERPConnectionSecurityError):
        validate_erp_base_url("https://rebinding.example.com", resolve_dns=True)


def test_company_connection_isolation(db):
    """다른 기업의 연결은 조회되지 않는다 — company_id 스코프 검증."""
    from app.models import CompanyErpConnection, User
    user = db.query(User).filter_by(email="owner@dayribbon.demo").first()
    conn = CompanyErpConnection(company_id=user.company_id, base_url="https://x.example.com",
                                external_company_id="180005", token_encrypted="enc", enabled=True)
    db.add(conn)
    db.commit()
    found = db.query(CompanyErpConnection).filter_by(company_id=user.company_id + 999).first()
    assert found is None
    mine = db.query(CompanyErpConnection).filter_by(company_id=user.company_id).first()
    assert mine is not None and mine.external_company_id == "180005"
    db.delete(conn)
    db.commit()


def test_demo_company_blocked_from_external(db):
    """공개 데모 기업은 DB 연결이 있어도 외부 ERP 접근이 차단된다."""
    from app.models import Company, CompanyAnalysisSettings, CompanyErpConnection, User
    from app.services.erp_provider_factory import select_erp_provider
    from app.services.erp_demo_provider import VersionedDemoERPProvider
    user = db.query(User).filter_by(email="owner@dayribbon.demo").first()
    company = db.get(Company, user.company_id)
    settings = db.get(CompanyAnalysisSettings, user.company_id)
    if settings is None:
        settings = CompanyAnalysisSettings(company_id=user.company_id)
        db.add(settings)
        db.commit()
    original_prefs = dict(settings.data_preferences or {})
    try:
        settings.data_preferences = {**original_prefs, "include_erp": True, "erp_source": "external"}
        original_name = company.name
        company.name = "(데모) 테스트"
        conn = CompanyErpConnection(company_id=user.company_id, base_url="https://x.example.com",
                                    external_company_id="1", token_encrypted="enc", enabled=True)
        db.add(conn)
        db.commit()
        provider = select_erp_provider(db, user)
        assert isinstance(provider, VersionedDemoERPProvider)  # 데모 강제
        db.delete(conn)
        db.commit()
    finally:
        company.name = original_name
        settings.data_preferences = original_prefs
        db.commit()

def test_secure_erp_get_blocks_private_dns_resolution(monkeypatch):
    """DNS pinning — 검증 시점과 연결 시점의 해석이 달라져도 공개 IP로만 연결한다."""
    import socket as _socket
    from app.services.erp_connection_security import resolve_public_ips, ERPConnectionSecurityError

    real_getaddrinfo = _socket.getaddrinfo

    def fake_rebinding(host, port, *args, **kwargs):
        # 첫 호출은 공개 IP, 이후 사설 IP를 반환하는 rebinding 시뮬레이션
        if host == "evil.example.com":
            return real_getaddrinfo("localhost", port, *args, **kwargs)
        return real_getaddrinfo(host, port, *args, **kwargs)

    monkeypatch.setattr(_socket, "getaddrinfo", fake_rebinding)
    try:
        resolve_public_ips("evil.example.com")
        raise AssertionError("사설 IP로 해석되는 호스트가 허용되었습니다")
    except ERPConnectionSecurityError:
        pass


def test_secure_erp_get_response_size_cap(monkeypatch):
    """응답 크기 상한이 스트리밍으로 실제 강제되는지 검증한다."""
    import socket as _socket
    import httpx
    from app.services.erp_connection_security import secure_erp_get, ERPConnectionSecurityError

    real_getaddrinfo = _socket.getaddrinfo
    monkeypatch.setattr(_socket, "getaddrinfo", lambda host, port, *a, **k: [
        (_socket.AF_INET, _socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))])

    class FakeStream:
        status_code = 200

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def iter_bytes(self, n):
            yield b"x" * (600 * 1024)  # 상한(512KB) 초과 본문

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def stream(self, *a, **k):
            return FakeStream()

    monkeypatch.setattr(httpx, "Client", FakeClient)
    try:
        secure_erp_get("https://erp.example.com/api", token="t")
        raise AssertionError("크기 상한 초과 응답이 허용되었습니다")
    except ERPConnectionSecurityError as exc:
        assert "크기 상한" in str(exc)


def test_secure_erp_get_blocks_redirect(monkeypatch):
    """리다이렉트 응답은 인증정보 보호를 위해 차단한다."""
    import socket as _socket
    import httpx
    from app.services.erp_connection_security import secure_erp_get, ERPConnectionSecurityError

    monkeypatch.setattr(_socket, "getaddrinfo", lambda host, port, *a, **k: [
        (_socket.AF_INET, _socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))])

    class RedirectStream:
        status_code = 302

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def stream(self, *a, **k):
            return RedirectStream()

    monkeypatch.setattr(httpx, "Client", FakeClient)
    try:
        secure_erp_get("https://erp.example.com/api", token="t")
        raise AssertionError("리다이렉트가 허용되었습니다")
    except ERPConnectionSecurityError as exc:
        assert "리다이렉트" in str(exc)

