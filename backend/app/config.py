import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# 프로젝트 루트 .env 로드 — 없으면 무시. 이미 설정된 환경변수가 우선한다.
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR.parent / ".env")
except ImportError:
    pass

# 실행 환경: dev(기본) / production
APP_ENV = os.getenv("APP_ENV", "dev")
IS_PROD = APP_ENV == "production"

# TiDB/MySQL 전환 시: mysql+pymysql://user:pass@host:4000/dayribbon
# Render 등 PaaS PostgreSQL: postgres:// 접두어를 SQLAlchemy 형식으로 정규화
_db_url = os.getenv("DATABASE_URL")
# 팀 공용 TiDB 개별 항목(.env의 TIDB_*)로 접속 문자열을 조합한다.
if not _db_url and os.getenv("TIDB_HOST"):
    _db_url = (f"mysql+pymysql://{os.getenv('TIDB_USER', '')}:{os.getenv('TIDB_PASSWORD', '')}"
               f"@{os.getenv('TIDB_HOST')}:{os.getenv('TIDB_PORT', '4000')}"
               f"/{os.getenv('TIDB_DATABASE', 'dayribbon')}")
if _db_url and _db_url.startswith("postgres://"):
    _db_url = "postgresql://" + _db_url[len("postgres://"):]
if IS_PROD and (not _db_url or _db_url.startswith("sqlite")):
    raise RuntimeError(
        "[dayribbon] 운영 환경(APP_ENV=production)에는 DATABASE_URL에 "
        "외부 DB 접속 정보(mysql+pymysql:// 또는 postgresql://)가 필요합니다. "
        "SQLite·기본값으로는 운영 환경을 시작할 수 없습니다.")
DATABASE_URL = _db_url or f"sqlite:///{DATA_DIR / 'dayribbon.db'}"

# TiDB Cloud TLS CA 경로 (mysql 계열 접속 시 사용)
DB_SSL_CA = os.getenv("DB_SSL_CA", "")
# CA 파일 없이 시스템 CA로 TLS 강제 (TiDB Serverless 등 TLS 필수 접속용)
# TIDB_* 조합 접속은 TiDB Cloud(TLS 필수)로 간주해 기본 강제한다.
DB_SSL_REQUIRED = os.getenv("DB_SSL_REQUIRED", "1" if os.getenv("TIDB_HOST") else "0") == "1"

# 우리 서비스 전용 테이블 접두사 — 공용 TiDB의 기존 테이블과 충돌하지 않게 분리한다.
# 접두사는 새 테이블 생성(create_all) 시에만 영향을 주며 기존 테이블은 건드리지 않는다.
TABLE_PREFIX = os.getenv("TABLE_PREFIX", "drb_")

# 커넥션 풀 (sqlite에는 pool_size 미적용)
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "5"))
DB_POOL_RECYCLE = int(os.getenv("DB_POOL_RECYCLE", "300"))

TOKEN_TTL_HOURS = int(os.getenv("TOKEN_TTL_HOURS", str(24 * 7)))

CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")

# 자동 분석 주기(초). 데모에서는 짧게 설정해 동작을 확인할 수 있게 한다.
AUTO_ANALYSIS_INTERVAL_SEC = int(os.getenv("AUTO_ANALYSIS_INTERVAL_SEC", "120"))
# 0이면 백그라운드 스케줄러를 시작하지 않는다 (테스트·단일 워커 운영용)
SCHEDULER_ENABLED = os.getenv("SCHEDULER_ENABLED", "1") == "1"

# 운영 환경에서는 데모 데이터 시드·데모 이벤트 기본 비활성
_seed_default = "0" if IS_PROD else "1"
SEED_DEMO = os.getenv("SEED_DEMO", _seed_default) == "1" and not IS_PROD

# 데모 전용 라우터 노출 여부. 실서비스에서는 반드시 0 (실데이터 오염 방지)
DEMO_EVENTS_ENABLED = os.getenv("DEMO_EVENTS_ENABLED", _seed_default) == "1" and not IS_PROD

# ERP v4 시연용 생성 데이터는 별도 운영 opt-in을 사용하며 로컬 기본 동작은 유지한다.
ERP_DEMO_ENABLED = os.getenv("ERP_DEMO_ENABLED", _seed_default) == "1"
ERP_DEMO_VERSION = os.getenv("ERP_DEMO_VERSION", "v4").strip().lower()
ERP_API_ENABLED = os.getenv("ERP_API_ENABLED", "0") == "1"
ERP_API_BASE_URL = os.getenv("ERP_API_BASE_URL", "").strip().rstrip("/")
ERP_API_TOKEN = os.getenv("ERP_API_TOKEN", "")
ERP_COMPANY_ID_MAP = os.getenv("ERP_COMPANY_ID_MAP", "{}")
# 레거시 로컬 연동 호환용 단일 워크스페이스 ID. 신규 연동은 ERP_COMPANY_ID_MAP을 사용한다.
ERP_API_COMPANY_ID = os.getenv("ERP_API_COMPANY_ID", "")
ERP_API_TIMEOUT_SEC = float(os.getenv("ERP_API_TIMEOUT_SEC", "10"))
ERP_API_SNAPSHOT_REFRESH_SEC = int(os.getenv("ERP_API_SNAPSHOT_REFRESH_SEC", "300"))
ERP_API_FALLBACK_DEMO = os.getenv("ERP_API_FALLBACK_DEMO", "0") == "1"
# 기업별 ERP 인증 토큰 암호화 키(Fernet). DB와 분리 보관 — 미설정 시 기업별 연결 저장 차단.
# 생성: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
ERP_TOKEN_ENCRYPTION_KEY = os.getenv("ERP_TOKEN_ENCRYPTION_KEY", "")

# --- LLM 분석 모듈 (미연결 시 규칙 기반 엔진으로 폴백) ---
# 지원: 호환 OpenAI API 엔드포인트 (예: Ollama, OpenRouter, vLLM)
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")  # 예: http://localhost:11434/v1
LLM_MODEL = os.getenv("LLM_MODEL", "")
# 실측 Gemini 분석 호출이 30s를 초과 — 기본 90초
LLM_TIMEOUT_SEC = int(os.getenv("LLM_TIMEOUT_SEC", "90"))
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "1"))
# 월간 LLM 토큰 예산 — 0이면 제한 없음. 초과 시 자동으로 규칙 엔진 폴백
LLM_MONTHLY_TOKEN_BUDGET = int(os.getenv("LLM_MONTHLY_TOKEN_BUDGET", "0"))
FINANCIAL_ASSISTANT_LLM_ENABLED = os.getenv("FINANCIAL_ASSISTANT_LLM_ENABLED", "0") == "1"

# 국세청 사업자등록 상태조회 (공공데이터포털). 미설정 시 검증 없이 승인 대기 상태 유지
NTS_API_KEY = os.getenv("NTS_API_KEY", "")
NTS_API_TIMEOUT_SEC = int(os.getenv("NTS_API_TIMEOUT_SEC", "10"))

# --- 외부 데이터 수집 (정식 전환 B) ---
EXIM_API_KEY = os.getenv("EXIM_API_KEY", "")      # 한국수출입은행 환율 API
ECOS_API_KEY = os.getenv("ECOS_API_KEY", "")      # 한국은행 ECOS
DART_API_KEY = os.getenv("DART_API_KEY", "")      # DART 전자공시 (미구현)
NEWS_API_KEY = os.getenv("NEWS_API_KEY", "")      # 뉴스 검색 API (RSS 수집에는 불필요)
FINANCE_API_BASE_URL = os.getenv("FINANCE_API_BASE_URL", "http://127.0.0.1:8002").rstrip("/")
# Finance EC2는 첫 조회 시 뷰 생성에 10초 이상 걸릴 수 있어 넉넉하게 둔다.
FINANCE_API_TIMEOUT_SEC = float(os.getenv("FINANCE_API_TIMEOUT_SEC", "30"))


# 수집 주기·타임아웃
COLLECT_INTERVAL_SEC = int(os.getenv("COLLECT_INTERVAL_SEC", str(6 * 3600)))
COLLECT_TIMEOUT_SEC = int(os.getenv("COLLECT_TIMEOUT_SEC", "15"))

# 뉴스 RSS 수집 — API 키 없이 동작. 쉼표로 여러 피드 지정 가능.
# 참고: Google 뉴스 RSS는 상업적 이용 조건이 불명확 — 운영 환경에서는
# ALLOW_UNVERIFIED_SOURCES=1 또는 허용이 확인된 피드로 교체 전까지 기본 비활성.
NEWS_COLLECT_ENABLED = os.getenv("NEWS_COLLECT_ENABLED", "1") == "1"
NEWS_RSS_URLS = os.getenv(
    "NEWS_RSS_URLS",
    "https://news.google.com/rss/search?"
    "q=%ED%99%98%EC%9C%A8+OR+%EC%88%98%EC%B6%9C%EC%9E%85+OR+%EC%9B%90%EC%9E%90%EC%9E%AC"
    "&hl=ko&gl=KR&ceid=KR:ko",
)

# GDELT — 오픈 데이터(저작권 제한 완화, 출처 표기 권장). 키 불필요.
GDELT_ENABLED = os.getenv("GDELT_ENABLED", "1") == "1"

# 미국 공공 데이터 (무료 키 발급, 공공데이터 성격)
FRED_API_KEY = os.getenv("FRED_API_KEY", "")      # FRED (연준 경제데이터)
EIA_API_KEY = os.getenv("EIA_API_KEY", "")        # EIA (에너지 가격)

# OpenDART — 기업 공시 (무료 키 발급). 수집 대상 corp_code 목록(쉼표 구분)
DART_CORP_CODES = os.getenv("DART_CORP_CODES", "")

# 운영 환경에서 이용 조건 미검증 공급처를 강제 활성화할 때만 1로 설정
ALLOW_UNVERIFIED_SOURCES = os.getenv("ALLOW_UNVERIFIED_SOURCES", "0") == "1"

# --- 알림 실발송 (정식 전환 D) ---
# SMTP 이메일 — 미설정 시 발송 큐가 '설정 대기'로 남고 설정 후 자동 발송
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "")           # 비워두면 SMTP_USER 사용
SMTP_STARTTLS = os.getenv("SMTP_STARTTLS", "1") == "1"

# Resend 이메일 API — HTTPS(443) 발송. Render 무료 플랜은 아웃바운드 SMTP
# 포트(25/465/587)를 차단하므로 무료 환경에서는 이 키로 발송해야 한다.
# 설정되면 SMTP보다 우선 사용.
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
RESEND_FROM = os.getenv("RESEND_FROM", "")       # 비워두면 onboarding@resend.dev (테스트 발신자)

# 카카오 알림톡 — 벤더 API(알리고/비즈톡 등) 키 필요. 미설정 시 비활성
KAKAO_API_URL = os.getenv("KAKAO_API_URL", "")
KAKAO_API_KEY = os.getenv("KAKAO_API_KEY", "")
KAKAO_SENDER_KEY = os.getenv("KAKAO_SENDER_KEY", "")

# 발송 워커 — 스케줄러 tick마다 처리. 재시도 상한 초과 시 failed
DELIVERY_MAX_ATTEMPTS = int(os.getenv("DELIVERY_MAX_ATTEMPTS", "3"))
