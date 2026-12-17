import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import (
    APP_ENV, AUTO_ANALYSIS_INTERVAL_SEC, CORS_ORIGINS,
    DEMO_EVENTS_ENABLED, IS_PROD, SCHEDULER_ENABLED, SEED_DEMO,
)
from .database import Base, SessionLocal, engine
from .models import AnalysisResult, Company
from .routers import erp_connections
from .routers import (
    alerts, analysis, audit, auth, collection, company, dashboard, decisions,
    demo_events, erp_demo, finance, finance_market, finance_news, financial, financial_workspace, kpi, management_analysis,
    news, ops, reports, simulation, strategy_meetings,
)
from .seed import seed


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 개발/테스트: create_all로 스키마 자동 생성.
    # 운영: 스키마는 Alembic 마이그레이션이 관리한다 (Dockerfile CMD에서
    # `alembic upgrade head` 선실행) — create_all과 마이그레이션의 충돌 방지.
    if not IS_PROD:
        Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if SEED_DEMO:
            seeded = seed(db)
            if seeded:
                print("[dayribbon] 데모 데이터 시드 완료")
    finally:
        db.close()

    stop = threading.Event()
    app.state.scheduler_stop = stop
    if SCHEDULER_ENABLED:
        t = threading.Thread(target=_scheduler_loop, args=(stop,), daemon=True)
        t.start()
    yield
    stop.set()


_SCHED_LOCK_NAME = "dayribbon_scheduler"


def _acquire_scheduler_lock():
    """인스턴스 중복 스케줄러 방지 — MySQL/TiDB GET_LOCK 획득.

    배포 시 구버전·신버전 컨테이너가 잠시 공존하면 스케줄러가 두 개 돌아
    수집·발송이 중복 실행되고 DB 락이 경합한다. GET_LOCK은 연결 단위
    advisory lock이라 컨테이너가 죽으면 자동 해제되어 신버전이 이어받는다.
    반환: 락 보유 연결(해제에 필요) / sqlite면 "local" / 미획득이면 None.
    """
    if engine.dialect.name not in ("mysql", "mariadb"):
        return "local"
    try:
        conn = engine.raw_connection()
        cur = conn.cursor()
        cur.execute("SELECT GET_LOCK(%s, 0)", (_SCHED_LOCK_NAME,))
        got = cur.fetchone()[0]
        cur.close()
        if got == 1:
            return conn
        conn.close()
    except Exception as e:
        print(f"[scheduler] GET_LOCK 실패({e}) — 락 없이 진행")
        return "local"   # 락 기능 오류 시에는 중복 감수하고 동작 유지
    return None


def _release_scheduler_lock(lock):
    if lock in (None, "local"):
        return
    try:
        cur = lock.cursor()
        cur.execute("SELECT RELEASE_LOCK(%s)", (_SCHED_LOCK_NAME,))
        cur.close()
        lock.close()
    except Exception:
        pass


def _scheduler_loop(stop: threading.Event):
    """자동 수집·분석·발송 스케줄러.

    - 매 AUTO_ANALYSIS_INTERVAL_SEC초마다 1틱 실행
    - 작업 단위별 commit — 장시간 미커밋 트랜잭션·좀비 락 방지
    - 단위별 try/rollback — 한 단위 실패가 전체 틱을 중단시키지 않음
    - stop 요청 시 현재 단위까지만 완료하고 즉시 중단
    """
    last_collect = 0.0
    lock_conn = _acquire_scheduler_lock()
    try:
        while not stop.is_set():
            if lock_conn is None:
                lock_conn = _acquire_scheduler_lock()
                if lock_conn is None:   # 다른 인스턴스가 스케줄러 보유 중
                    stop.wait(min(AUTO_ANALYSIS_INTERVAL_SEC, 60))
                    continue
            try:
                db = SessionLocal()
            except Exception as e:
                print(f"[scheduler] 세션 생성 오류: {e}")
                stop.wait(10)
                continue
            try:
                # 외부 데이터 수집 — 수집기별 스케줄(CollectorState)이 도래한 것만 실행
                if time.time() - last_collect >= 60:
                    try:
                        from .services.collection_service import run_due_collectors
                        done = run_due_collectors(db)
                        db.commit()
                        for r in done:
                            print(f"[collector] {r['name']}: 시계열 {r['series']}건 / 뉴스 점수 {r['news']}건")
                    except Exception as e:
                        db.rollback()
                        print(f"[collector] 수집 오류: {e}")
                    try:
                        # 알림 실발송 큐 처리 — pending 건을 이메일/카카오로 발송
                        from .services.delivery_service import process_pending_deliveries
                        dc = process_pending_deliveries(db)
                        db.commit()
                        if dc["sent"] or dc["failed"]:
                            print(f"[delivery] 발송 {dc['sent']}건 / 실패 {dc['failed']}건")
                    except Exception as e:
                        db.rollback()
                        print(f"[delivery] 발송 처리 오류: {e}")
                    last_collect = time.time()

                cids = [c.id for c in db.query(Company.id).all()]
                for cid in cids:
                    if stop.is_set():
                        break   # 종료 요청 — 남은 기업은 다음 틱에서 처리
                    try:
                        from .services.analysis_engine import detect_risks, weekly_summary
                        from .services.llm_provider import run_analysis
                        detect_risks(db, cid, trigger="schedule")
                        last = (
                            db.query(AnalysisResult.created_at)
                            .filter(AnalysisResult.company_id == cid)
                            .order_by(AnalysisResult.created_at.desc()).first()
                        )
                        if last is None or (datetime.utcnow() - last[0]) > timedelta(hours=24):
                            run_analysis(db, cid, trigger="schedule")
                        # 주간 요약 (7일 중복 차단은 함수 내부에서 처리)
                        weekly_summary(db, cid)
                        db.commit()   # 기업 단위 커밋 — 락 점유 기간 최소화
                    except Exception as e:
                        db.rollback()
                        print(f"[analysis] 기업{cid} 오류: {e}")

                # 월간 보고서 자동 발행·발송 (중복 차단은 함수 내부에서 처리)
                if not stop.is_set():
                    try:
                        from .services.report_service import dispatch_monthly_reports
                        reps = dispatch_monthly_reports(db)
                        db.commit()
                        for rep in reps:
                            print(f"[report] 기업{rep.company_id} {rep.period} 월간 보고서 자동 발행")
                    except Exception as e:
                        db.rollback()
                        print(f"[report] 자동 보고서 오류: {e}")
            except Exception as e:
                db.rollback()
                print(f"[scheduler] 오류: {e}")
            finally:
                db.close()
            stop.wait(AUTO_ANALYSIS_INTERVAL_SEC)
    finally:
        _release_scheduler_lock(lock_conn)


app = FastAPI(
    title="dayribbon BI API",
    description="AI 기반 중소기업형 맞춤형 BI 시스템",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in CORS_ORIGINS.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 로그인·기업 설정은 승인 전에도 접근 허용 — 사업자번호 수정·상태 확인이 필요하기 때문
for r in (auth.auth_router, company.company_router):
    app.include_router(r)

# 데이터 메뉴는 사업자 인증(가입 승인) 완료 기업만 — 미승인 시 403
from .deps import require_approved_company

for r in (dashboard.router, erp_demo.router, management_analysis.router, financial.router, news.router, finance.router,
          finance_news.router, finance_market.router, analysis.router,
          simulation.router, alerts.router, decisions.router,
          reports.router, audit.router, collection.router, kpi.router,
          ops.router, financial_workspace.router, strategy_meetings.router,
          erp_connections.router):
    app.include_router(r, dependencies=[Depends(require_approved_company)])

# 데모 전용 라우터 — DEMO_EVENTS_ENABLED=1 일 때만 노출 (실데이터 오염 방지)
if DEMO_EVENTS_ENABLED:
    app.include_router(demo_events.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "dayribbon",
            "env": APP_ENV,
            "mode": "demo (rule-based analysis)" if SEED_DEMO else "service",
            "time": datetime.utcnow().isoformat()}


@app.get("/api/health/db")
def health_db():
    """DB 연결 상태 확인 — 운영 모니터링용."""
    from .database import check_db
    r = check_db()
    if not r["ok"]:
        from fastapi import HTTPException
        raise HTTPException(503, f"DB 연결 실패: {r.get('error', '')[:200]}")
    return {"status": "ok", **r}
