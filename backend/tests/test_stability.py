"""정식 전환 D 안정성 테스트 — 세션 정리·중복 방지·기업 격리·운영 보안 설정."""
import base64
import os
import subprocess
import sys

import pytest
from sqlalchemy import text

from app import models
from app.database import get_db
from app.services import delivery_service as ds
from app.services import report_service as rs


def _signup(client, email, pw="password123"):
    r = client.post("/api/auth/register",
                    json={"email": email, "password": pw, "name": "테스터"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _login_demo_owner(client):
    r = client.post("/api/auth/login",
                    json={"email": "owner@dayribbon.demo", "password": "demo1234"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


# ── DB 세션 수명·정리 ────────────────────────────────
def test_get_db_closes_session(monkeypatch):
    """get_db 종료 시 db.close()가 호출돼 커넥션이 풀에 반환된다."""
    from app import database
    s = database.SessionLocal()
    closed = []
    monkeypatch.setattr(database, "SessionLocal", lambda: s)
    monkeypatch.setattr(s, "close", lambda: closed.append(True))
    gen = get_db()
    assert next(gen) is s
    gen.close()
    assert closed == [True]


def test_session_rollback_recovers(db):
    """SQL 오류 후 rollback하면 세션이 정상 재사용 가능하다."""
    with pytest.raises(Exception):
        db.execute(text("SELECT * FROM __no_such_table__"))
    db.rollback()
    assert db.execute(text("SELECT 1")).scalar() == 1


def test_fk_violation_rolls_back(db):
    """FK 위반 flush는 오류를 발생시키고 rollback으로 정리된다."""
    db.add(models.NotificationDelivery(
        company_id=99999, channel="email", address="bad@x.dev",
        title="t", message="m", status="pending"))
    with pytest.raises(Exception):
        db.flush()
    db.rollback()
    db.add(models.NotificationDelivery(
        company_id=1, channel="email", address="ok@x.dev",
        title="t", message="m", status="pending"))
    db.flush()
    db.rollback()


# ── 스케줄러 중복 실행 방지 ──────────────────────────
def test_scheduler_lock_local_on_sqlite():
    """sqlite(테스트/단일 프로세스)에서는 GET_LOCK 없이 로컬 모드로 동작."""
    from app.main import _acquire_scheduler_lock, _release_scheduler_lock
    lock = _acquire_scheduler_lock()
    assert lock == "local"
    _release_scheduler_lock(lock)


# ── 발송 중복 방지 ──────────────────────────────────
def test_sent_delivery_not_reprocessed(db, monkeypatch):
    """sent 상태 발송 건은 워커가 재처리하지 않는다 — 중복 발송 방지."""
    d = ds.enqueue_delivery(db, 1, "email", "done@x.dev", "중복검증", "m")
    d.status = "sent"
    db.flush()
    calls = []
    monkeypatch.setattr(ds, "send_email",
                        lambda addr, *a, **k: (calls.append(addr), (True, ""))[1])
    ds.process_pending_deliveries(db)
    db.rollback()
    assert "done@x.dev" not in calls   # sent 건은 재발송 대상에서 제외
    assert d.status == "sent"


def test_resend_payload_includes_attachment(db, tmp_path, monkeypatch):
    """첨부 파일이 Resend 페이로드에 base64로 포함된다."""
    pdf = tmp_path / "rep.pdf"
    pdf.write_bytes(b"%PDF-fake")
    captured = {}
    monkeypatch.setattr(ds, "RESEND_API_KEY", "re_test")

    def fake_post(url, **kw):
        captured.update(kw.get("json", {}))

        class R:
            status_code = 200

            def json(self):
                return {}

            text = ""

        return R()
    import httpx
    monkeypatch.setattr(httpx, "post", fake_post)

    d = ds.enqueue_delivery(db, 1, "email", "att@x.dev", "첨부", "본문",
                            attachment_path=str(pdf))
    db.flush()
    counts = ds.process_pending_deliveries(db)
    db.rollback()
    assert counts["sent"] >= 1   # 시드의 pending 건도 함께 처리될 수 있음
    att = captured["attachments"][0]   # 내 건이 최신 → 마지막 처리 페이로드
    assert att["filename"] == "rep.pdf"
    assert base64.b64decode(att["content"]) == b"%PDF-fake"
    assert d.status == "sent"


# ── 기업별 데이터 격리 ──────────────────────────────
def test_report_company_isolation(client, db):
    """다른 기업의 보고서는 조회·PDF 다운로드 모두 404."""
    r = rs.create_report(db, 1, "2026-10", "시스템")
    db.commit()
    h_b = _signup(client, "b-rep@test.dev")
    client.post("/api/companies", headers=h_b, json={"business_number": "8800000124", "representative_name": "테스트", "opening_date": "20200101", "name": "격리기업A"})
    assert client.get(f"/api/reports/{r.id}", headers=h_b).status_code == 404
    assert client.get(f"/api/reports/{r.id}/pdf", headers=h_b).status_code == 404


def test_delivery_list_company_isolation(client, db):
    """다른 기업의 발송 이력은 조회되지 않는다."""
    ds.enqueue_delivery(db, 1, "email", "a1@x.dev", "격리제목XYZ", "m")
    db.commit()
    h_b = _signup(client, "b-del@test.dev")
    client.post("/api/companies", headers=h_b, json={"business_number": "8800000134", "representative_name": "테스트", "opening_date": "20200101", "name": "격리기업B"})
    items = client.get("/api/deliveries", headers=h_b).json()["items"]
    assert all(i["title"] != "격리제목XYZ" for i in items)
    h_a = _login_demo_owner(client)
    items_a = client.get("/api/deliveries", headers=h_a).json()["items"]
    assert any(i["title"] == "격리제목XYZ" for i in items_a)


# ── 한글 PDF 생성·다운로드 ──────────────────────────
def test_report_pdf_generated(db):
    """한글 폰트가 있으면 보고서 생성 시 PDF 파일이 만들어진다."""
    r = rs.create_report(db, 1, "2026-09", "테스터")
    db.commit()
    if not r.pdf_path or not os.path.exists(r.pdf_path):
        pytest.skip("한글 폰트 미설치 환경 — PDF 생성 불가")
    with open(r.pdf_path, "rb") as f:
        assert f.read(4) == b"%PDF"


def test_report_pdf_download(client, db):
    """보고서 PDF 다운로드 엔드포인트가 파일을 반환한다."""
    r = rs.create_report(db, 1, "2026-08", "테스터")
    db.commit()
    if not r.pdf_path or not os.path.exists(r.pdf_path):
        pytest.skip("한글 폰트 미설치 환경 — PDF 생성 불가")
    h = _login_demo_owner(client)
    resp = client.get(f"/api/reports/{r.id}/pdf", headers=h)
    assert resp.status_code == 200
    assert resp.content[:4] == b"%PDF"


# ── 운영 환경 보안 설정 ─────────────────────────────
def test_production_forces_safe_config():
    """APP_ENV=production에서는 SEED_DEMO·DEMO_EVENTS_ENABLED가 강제 비활성."""
    env = dict(os.environ)
    env.update({
        "APP_ENV": "production",
        "DATABASE_URL": "mysql+pymysql://u:p@localhost/test",
        "SEED_DEMO": "1",
        "DEMO_EVENTS_ENABLED": "1",
    })
    code = ("from app import config;"
            "print(config.IS_PROD, config.SEED_DEMO, config.DEMO_EVENTS_ENABLED)")
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run([sys.executable, "-c", code], capture_output=True,
                       text=True, cwd=backend_dir, env=env)
    assert r.stdout.strip() == "True False False", r.stderr
