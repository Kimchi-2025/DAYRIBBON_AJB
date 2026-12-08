# dayribbon 개발 진행 기록

> `docs/DEVELOPMENT_PLAN.md`의 20단계 계획을 추적합니다.
> 작업자는 매 단계 종료 시 이 문서를 즉시 갱신합니다.

## 전체 진행률

- 완료: 20 / 20단계 — 이후 Phase A~E(정식 전환)는 `DEVELOPMENT_PLAN.md` 참조

## 완료된 단계 (1~15)

| 단계 | 내용 | 검증 |
|---|---|---|
| 1 | 데모 프로젝트 구조·독립 환경 | 폴더/스크립트/문서 생성 완료 |
| 2 | DB 스키마·모델 | 18 테이블, startup create_all |
| 3 | 데모 데이터 시드 | 24개월 재무/시계열/뉴스/분석/보고서/결정·조치 |
| 4 | 인증·권한 | 로그인 토큰, 4역할, 쓰기 API 403 확인 |
| 5 | 조회 API | 대시보드·뉴스·금융·기업·사용자 정상 |
| 6 | 업로드 | CSV/Excel 검증·upsert·자동분석 트리거 |
| 7 | 규칙 분석 엔진 | 3영역 결과 생성·검토 상태·면책 명시 |
| 8 | 시뮬레이션 | 변수→영향·등급·가정 명시 실측 |
| 9 | 자동 분석·알림 | 업로드/이벤트/스케줄 트리거, 중복 알림 차단 |
| 10 | 의사결정·후속조치 | 생성/변경/이력/분석 상태 연동 |
| 11 | 보고서·PDF | 한글 PDF 생성·다운로드 실측 |
| 12 | 감사 로그 | 자동 기록·읽기 전용·필터 |
| 13 | 프론트엔드 | 13 라우트 전체 실데이터 렌더링 확인 |
| 14 | 스크립트·README | setup/start/stop ps1·sh, README |
| 15 | 통합 검증 | `fmtDate` 누락·`Card` props·`get_current_user` 누락 수정 |

## 진행 중 — 이번 세션 작업 범위 (16~19)

| 단계 | 항목 | 진행 |
|---|---|---|
| 16 | AGENTS.md, DEVELOPMENT_PLAN.md, 본 문서 | ✅ 완료 |
| 17 | pytest API 테스트 코드 22건 (전체 통과) | ✅ 완료 |
| 18 | 토큰 해시 저장, 로그인 실패 잠금, 업로드 용량 제한 | ✅ 완료 |
| 19 | "분석 완료"·주간 요약 알림 발행, 제품/거래처/원자재 CRUD | ✅ 완료 (업로드 미리보기 2단계는 단계 20으로 이월) |

## 미완료·알려진 한계 (정식 전환 대상)

- 실제 뉴스·금융 데이터 수집(외부 API) — 시드 데이터 사용 중
- LLM 기반 분석 — 규칙 기반 엔진으로 동작 중(화면에 명시)
- 실제 이메일/카카오 발송 — 발송 대기 큐만
- TiDB 전환 — SQLite 사용 중(ORM 분리로 대비)
- 온보딩(회원가입·기업생성·초대)
- ERP 연동 — 별도 프로젝트, 계약만 정의 예정
- PDF/OCR 업로드 — 미구현 명시
- 업로드 미리보기 2단계 플로우 — 단계 20으로 이월
- 멀티 워커 스케줄러 안전성(APScheduler/잡스토어)
- 배포 구성(Dockerfile/CI) — 없음

## 작업 이력

- 2026-11-25 (1차): 단계 1~15 완료 — 데모 전체 구현·검증·커밋
- 2026-11-25 (2차): 대시보드 `fmtDate` 누락·`Card` props·`demo_events` import 누락 수정 + `ErrorBoundary` 추가 + 전환 분석 보고서 작성
- 2026-11-25 (3차): 단계 16~19 진행 — 개발 문서 체계·테스트·보안·기능 보완

---

## 2026-11-25 (3차) 작업 상세 — 단계 16~19

### 완료 사항
- **문서 체계(16)**: `AGENTS.md`, `docs/DEVELOPMENT_PLAN.md`(20단계), `DEVELOPMENT_PROGRESS.md` 신설
- **테스트(17)**: `backend/tests/` pytest 22건 구축 — 인증/권한/재무CRUD/제품·거래처·원자재CRUD/업로드(검증·용량제한)/대시보드/알림설정/주간요약/감사로그/시뮬레이션. **전체 통과(22/22)**
- **보안(18)**:
  - 토큰 해시 저장(`hash_token` — DB 유출 시 원문 복원 불가), 로그인·me·logout 모두 해시 조회로 전환
  - 로그인 실패 5회 → 15분 잠금(429, 인메모리)
  - 업로드 20MB 용량 제한(413)
- **기능(19)**:
  - 알림 설정 게이팅 실제 적용: `risk_alert`/`important_news`/`kpi_change`/`analysis_done` 플래그가 알림 발행을 제어
  - "분석 완료" 알림 발행(`run_pipeline`), "주간 요약" 알림(`weekly_summary` + 스케줄러 연동, 7일 중복 차단)
  - 제품/거래처/원자재 CRUD API(`/api/financial/records/{kind}` 목록·upsert·삭제)
  - 프론트엔드 `InternalData` 페이지에 "제품·거래처·원자재" 탭 신설(직접 입력·목록·삭제)
- 프론트엔드 빌드 검증 통과(646 모듈, dist-verify 출력)

### 주의/미해결
- `frontend/dist` 폴더에 ACL 손상(삭제 불가) — 빌드 산출물이라 동작 무관, `--outDir`로 우회 검증. 환경 문제로 추후 OS 재부팅/관리자 권한 필요 가능성 있음
- `requirements.txt`에 pytest·httpx 추가됨 (테스트 의존성)
- 기존 세션 토큰은 해시 적용으로 무효화 — 재로그인 필요
- 업로드 "미리보기 2단계" 플로우는 다음 단계(20)로 이월

---

## 2026-11-25 (4차) 작업 상세 — 단계 20 (정식 전환 준비)

### 완료 사항
- **환경변수화**: `VITE_API_BASE`로 API 베이스 주소 분리(빌드 후 직접 호출 지원), `TOKEN_TTL_HOURS`·`DEMO_EVENTS_ENABLED` env화
- **보안 정리**: 미사용 하드코딩 `SECRET_KEY` 제거(코드에서 실제 미사용 확인 후 삭제)
- **데모 라우터 격리**: `demo_events` 라우터를 `DEMO_EVENTS_ENABLED` 플래그로 게이트 — 실서비스에서 0 설정 시 노출 차단
- **LLM 인터페이스**: `services/llm_provider.py` — `run_analysis()` 진입점(LLM 우선·실패 시 규칙 엔진 폴백), 파이프라인·스케줄러 모두 이 경로로 통일. env: `LLM_API_KEY`/`LLM_BASE_URL`/`LLM_MODEL`
- **수집 어댑터 골격**: `services/collectors/` — `Collector`/`CollectorResult` 공통 인터페이스 + EXIM 환율·ECOS 금리·뉴스 스텁(API 키 미설정 시 `enabled=False`, Phase B에서 실구현)
- **업로드 미리보기 2단계**: `POST /api/financial/upload/preview`(검증만, 저장 없음) + `_prepare_df`로 검증 로직 공유 + 프론트 "1.미리보기 → 2.업로드 확정" 플로우(상위 10행·경고 표시)
- **배포 구성**: `backend/Dockerfile`, `frontend/Dockerfile`(nginx + `/api` 프록시), `nginx.conf`, `docker-compose.yml`, `.dockerignore`
- **TiDB 대비**: `.env.example`에 `mysql+pymysql://` 예시·수집/LLM 키 문서화, requirements에 pymysql·alembic 주석 추가

### 검증
- pytest **23/23 통과** (미리보기 비저장 검증 테스트 추가)
- 프론트엔드 빌드 통과 (dist-verify 출력 후 삭제)

### 20단계 계획 전체 완료
- 1~15 데모 구현, 16 문서 체계, 17 테스트, 18 보안, 19 기능 보완, 20 전환 준비
- 이후 작업은 `DEVELOPMENT_PLAN.md`의 Phase A~E(정식 전환)로 진행

---

# 정식 전환 작업 기록 (dayribbon 정식 프로젝트)

> 원본 데모 `dayribbon-bi-demo` 보존, 정식 프로젝트 `dayribbon`에서 진행.
> 20단계 데모 계획과 별개 번호: 전환 단계 A~E (`PRODUCTION_PLAN_A.md`)

## 2026-11-25 — 전환 단계 A: 기반 시스템 구축 [완료]

### 환경 분리
- 정식 프로젝트: `E:\송성근(심화)\dayribbon\dayribbon` (독립 git, main 브랜치)
- 원본 데모 `dayribbon-bi-demo` 미수정 보존, ERP 프로젝트 무수정
- E: 드라이브 여유공간 0으로 백엔드 venv는 `C:\venvs\dayribbon`에 설치
  (테스트 명령: `C:/venvs/dayribbon/Scripts/python.exe -m pytest tests`)
- 프론트 빌드 검증은 `C:\dayribbon-build` 작업공간(node_modules junction)에서 수행

### DB (TiDB 준비)
- `pymysql`·`alembic` 의존성 실제 추가(requirements.txt)
- `database.py`: 비-sqlite 시 pool_size/pool_recycle/pool_pre_ping, `DB_SSL_CA` TLS
- `GET /api/health/db` — SELECT 1 기반 연결 상태 API
- `APP_ENV=production` 시 DATABASE_URL 미설정·sqlite 지정이면 RuntimeError로 시작 거부
- production 기본값: SEED_DEMO·DEMO_EVENTS_ENABLED 자동 비활성
- Alembic 초기화 + 최초 마이그레이션 `033a6f74f669 initial schema` (22테이블)
  — upgrade→downgrade→upgrade SQLite 검증 통과. TiDB 실접속은 접속 정보 대기(외부 설정)
- 금액 컬럼 Float 유지 결정: float64 유효자릿수(~15자리)가 현재 규모(조 단위 원화)에 충분.
  Decimal(Numeric(20,2)) 전환은 데이터 규모 확대 시 별도 마이그레이션으로 검토

### 인증
- POST /api/auth/register (이메일 중복 409, 비밀번호 min 8, 기업 미소속 생성)
- POST /api/auth/change-password (현재 비밀번호 검증, 기존 세션 전체 무효화)
- POST /api/auth/password-reset/request + /confirm (해시 토큰·1회용·1시간 만료,
  이메일 미연동으로 데모 토큰 응답 포함 — 발송 연동 시 제거)
- 기존 유지: 토큰 해시 저장·만료·로그아웃 무효화·로그인 5회 잠금

### 워크스페이스·권한
- memberships 테이블 (user↔company M:N, 유니크 제약)
- users.company_id → 활성 기업 포인터(nullable, 회원가입 직후 NULL)
- Company 모델 데모 기본값 제거 — 신규 기업 빈 상태 시작
- POST /api/companies (기업 등록 → OWNER 소속·알림설정 생성, 데모 데이터 미생성)
- GET /api/companies/mine, POST /api/companies/select (소속 검증 필수)
- company_invites: 생성(ADMIN+, OWNER 초대 불가)·목록·취소·수락(이메일 일치 검증)·만료
- PUT /api/users/{id} OWNER 보호(OWNER 변경·부여는 OWNER만), DELETE 접근 해제
- require_write에 소속 기업 필수 가드, 감사로그 company_id NULL 안전 처리

### 프론트엔드
- Signup.jsx, Onboarding.jsx (기업 등록·초대 수락·소속 기업 선택)
- RequireAuth: company_id 없으면 /onboarding 리다이렉트
- Login: /api/health mode 기반 데모 계정 표시(운영에서 미노출), 회원가입 링크
- Settings 사용자 탭: 워크스페이스 전환·초대 생성/목록/취소·권한 변경·접근 해제

### 테스트·검증
- pytest 39/39 통과 (회귀 23 + 신규 16: 가입·중복·기업등록·OWNER·초대수락/만료/취소/
  이메일 불일치·ADMIN 상승 차단·교차기업 격리·접근해제·미소속 쓰기 차단·
  비밀번호 변경/재설정·health/db·소속검증)
- 프론트엔드 vite build 통과 (C: 작업공간에서 검증)
- 운영 안전장치 검증: prod+mysql → 데모 차단 / prod+URL 없음 → 시작 거부

### 미완료·외부 설정 대기
- TiDB 실제 접속 검증 — 접속 정보 필요 (DATABASE_URL, DB_SSL_CA)
- 이메일 발송 모듈 — 초대/재설정 토큰 현재 응답 반환 방식
- TiDB 타겟 마이그레이션 실환경 적용
- 프론트엔드 로컬 실행 — E: 드라이브 공간 확보 후 node_modules 설치 필요

---

## 복구·다중 PC 환경 구축 (전환 A 이후 점검 작업)

- E: 드라이브 용량 부족(0바이트)으로 C:에서 수행했던 작업물과 USB 원본을 전수 비교
- `diff -r` 결과 C:\dayribbon-build 소스 = USB 소스 완전 동일 → 누락 소스 없음
- git 이력 2커밋(bfa3b78, 7c77401) 및 전환 A 산출물 전체 USB 보존 확인
- C:에만 있던 인증 정보·중요 파일 없음 확인
- `.gitignore`에 `.env`·`*.pem`·`*.key`·`secrets/` 추가 (인증 정보는 USB 보관·Git 미포함)
- 개발용 `.env`를 프로젝트 루트에 생성 — 실제 키 확보 시 여기에만 기록
- 다중 PC 규칙 확정: USB=소스·git·문서·인증파일, 각 PC=venv·node_modules·빌드 산출물
- 재검증: pytest 39/39 통과, vite build 통과, uvicorn 실기동 + 회원가입/로그인/health-db 실API 확인, vite dev 서빙 + /api 프록시 확인
- 주의: 이 PC의 venv는 `C:\venvs\dayribbon`, 프론트 빌드 작업공간은 `C:\dayribbon-build` (node_modules junction). 다른 PC에서는 각자 `python -m venv` + `npm install` 수행

---

## 정식 전환 단계 B — 실제 데이터 수집 (완료)

### 환경 보완 (전환 B 사전 작업)
- `scripts/sync-local.ps1`/`sync-local.sh`: USB→PC 로컬 작업공간 미러링 (robocopy/rsync).
  .env·*.pem·*.key·secrets/·.git·node_modules·venv·dist·runtime·data 제외 — 민감정보 로컬 복제 차단
- `scripts/check-secrets.ps1`/`.sh`: 민감정보 Git 추적 검사 (git ls-files 스캔)
- `setup.ps1`/`setup.sh`: 동기화→로컬 venv 생성→pip install→npm install 자동화
- `start.ps1`/`stop.ps1`/`start.sh`/`stop.sh`: 로컬 작업공간(`DAYRIBBON_LOCAL`, 기본 C:\dayribbon-build / ~/dayribbon-local)에서 실행하도록 갱신 — 드라이브 문자 무의존(스크립트 위치 기준)
- `.env` USB 보관·Git 미추적·동기화 제외 확인

### 수집기 실구현 (services/collectors/)
- `base.py`: `get_json`/`get_text` HTTP 헬퍼(httpx, 타임아웃·에러 래핑) + Collector 프로토콜
- `EximFxCollector`: 수출입은행 환율 API 실호출 — USD/JPY(100)/EUR/CNH → USD_KRW 등 시계열. EXIM_API_KEY 필요
- `EcosRateCollector`: 한국은행 ECOS StatisticSearch — 기준금리(722Y001/010100000) 월 시계열. ECOS_API_KEY 필요
- `NewsCollector`(news_stub.py): RSS 피드 수집 — API 키 불필요, NEWS_RSS_URLS 다중 피드, xml.etree 파싱, 제목·요약·링크만 저장(원문 전재 없음)

### 수집 서비스 (services/collection_service.py)
- 기업별 저장: 수집 1회 → 모든 기업에 복제 저장(기존 company_id 조회 모델 유지)
- 중복 차단: MarketSeries (company_id, series_key, month) 유니크 upsert, NewsItem link/제목 dedup
- 뉴스 분류: 키워드 기반 카테고리(환율/금리/공급망/원자재/수출입)·감성·기업 프로필 관련도 점수
- 출처 표기: source 필드 + link, 실수집은 is_demo=False — 감사로그 collection.run 기록

### 연동
- `GET /api/collection/status`, `POST /api/collection/run` (ADMIN+) — routers/collection.py
- 스케줄러: COLLECT_INTERVAL_SEC(기본 6h)마다 활성 수집기 전 기업 수집
- 프론트: Settings "데이터 수집" 탭(수집기 상태·수집 현황·수동 실행), 뉴스 상세에 실수집 배지+원문 링크
- 모델: NewsItem.link 추가, MarketSeries 유니크 제약 — 마이그레이션 9a0e03dfc4e4 (upgrade/downgrade 검증)

### 검증
- pytest 52/52 통과 (신규 13: EXIM/ECOS/RSS 파싱·비활성·upsert·dedup·격리·API 권한)
- 실기동 검증: RSS 뉴스 30건 실수집(is_demo=False, 실제 언론사 출처), 재실행 중복 0건

### 외부 설정 대기
- EXIM_API_KEY — 환율 실수집 (구현 완료·키 대기)
- ECOS_API_KEY — 기준금리 실수집 (구현 완료·키 대기)
- NEWS_API_KEY — 검색 API 뉴스 보강 (RSS로 기본 동작 중)

---

## 정식 전환 단계 B 보완 — 공통 데이터·공급처·스케줄 (완료)

### 공통 외부 데이터 저장 구조 (§2)
- `market_series`·`news_items` 공통 데이터를 `company_id=NULL`로 1회 저장 — 기업 수만큼 복제 금지
- `company_news_scores` 테이블 신설: 기업별 뉴스 관련도·중요도·영향 점수 분리 저장
- `utils.company_or_common()` 헬퍼로 기업+공통 범위 쿼리 통일, 소비자(뉴스/대시보드/금융/분석/보고서) 전부 갱신
- 뉴스 API는 공통 뉴스 + 기업 점수를 outerjoin/coalesce로 병합 — 중요도 점수 테이블에서 조회
- 수집 후 생성된 기업도 기존 공통 뉴스 점수가 채워지도록 `run_collector` 보완

### 수집기별 스케줄·이력 (§5)
- `collector_states`: 수집기별 주기(`interval_sec`)·활성화·`last_run_at`/`last_success_at`/`next_run_at`/`cursor`·`last_error`
- `collection_runs`: 수집 이력 (시작/종료·처리·신규·오류·상태)
- `due_collectors()`/`run_due_collectors()` — 스케줄러가 60초마다 기한 도래 수집기만 실행
- 기업 관리자 수동 실행 제한: 기업당 1시간 1회 (`manual_run_allowed`/`mark_manual_run`, 초과 시 429)
- 운영 게이팅: `IS_PROD` + `ALLOW_UNVERIFIED_SOURCES`로 미검증 공급처(RSS) 운영 기본 비활성
- 실패 시 마지막 정상 데이터 유지 + `stale` 최신성 표시

### 신규 데이터 공급처 (§3) — `services/collectors/global_sources.py`
- `GdeltCollector`: 키 불필요 실구현 (DOC 2.0 artlist, 한국어 경제 뉴스 → 공통 뉴스)
- `FredCollector`: `FRED_API_KEY` — 원/달러·미 금리·WTI → 시계열
- `EiaCollector`: `EIA_API_KEY` — WTI 월 시계열
- `DartCollector`: `DART_API_KEY`+`DART_CORP_CODES` — 공시 → 뉴스 매핑
- 공식 문서 기반 어댑터 + Mock 테스트 검증. 키 없으면 `enabled=False` — 스텁이 아닌 실구현

### 이용 조건 문서화 (§4) — `docs/DATA_LICENSES.md`
- 공급처별 상업적 이용·저장·가공·AI 분석·재배포·출처 표시·호출 제한·공식 URL·검토일 기록
- Google 뉴스 RSS: 조건 미확정 → 운영 기본 비활성 + 명시적 플래그로만 활성화

---

## 정식 전환 단계 C — BI·AI 경영 분석 (완료)

### 기업 내부 데이터 확장 (§8)
- `FinancialMonthly`에 `net_income`·`assets`·`liabilities`·`inventory`·`borrowings`·`current_assets`·`current_liabilities` 추가 — nullable로 "미입력"과 "0" 구분
- 재무 입력 API·스키마·CSV 템플릿·한글 컬럼 별칭 확장, 업로드 미리보기/검증 재사용
- 기업 내부 데이터를 가상 값으로 자동 보완하지 않음 (미입력은 NULL 유지)

### KPI 계산 (§9) — `services/kpi_service.py` + `GET /api/kpi`
- 16개 지표 (매출/영업이익/순이익/이익률/성장률/비용증가율/부채비율/유동비율/제조원가/원자재비/재고회전율/제품수익성/거래처의존도/수출입비중/외화결제비중)
- Decimal 기반, 각 지표 `ok`/`insufficient_data`/`not_computable` 상태 + 계산식·기준일·단위 메타
- 데이터 없으면 0 대체 금지, 분모 0은 not_computable

### 기업 맞춤 위험 평가 (§10·§15) — `services/risk_service.py`
- 8개 위험 카테고리, 수출입 구조(수출 중심/수입 중심)에 따라 환율 변동 해석이 상반되게 적용
- 등급: 정상/관심/주의/위험/심각 + `판단 보류`(데이터 부족) — 산정 기준 `ANALYSIS_MODEL.md` 문서화
- 위험 근거·확인 가능 수치를 결과에 포함

### 실제 LLM 모듈 (§11·§12·§21·§22) — `services/llm_provider.py`
- OpenAI 호환 `chat/completions` 실호출 — 공급처 교체 가능 어댑터
- Pydantic `LlmAnalysisResponse`로 구조화 JSON 검증, 타임아웃·429/5xx 지수 백오프 재시도
- `llm_calls` 기록: 토큰·지연·상태. `LLM_MONTHLY_TOKEN_BUDGET` 초과 시 자동 폴백
- 기업 옵트인(`allow_external_ai`) 없으면 호출 차단 — 미승인 기업 데이터 외부 전송 없음
- 인젝션 가드: 외부 데이터 `untrusted_data` 격리 + 지시형 패턴 제거, 최소 데이터만 전송
- LLM 실패/미설정 시 규칙 기반 폴백 — `engine` 필드로 LLM/규칙 엔진 구분 표시

### 자동 분석 (§18) — `analysis_jobs`
- 트리거: 내부 데이터 업로드·프로필 변경·중요 수집 데이터(신규 시계열/고관련 뉴스)·24h 스케줄
- 데이터 내용 해시 서명 `dedup_key`로 중복 분석 방지 (건수만 비교해 값 변경을 놓치던 문제 수정)
- 작업 상태·실패 이력 저장, 결과는 기존 알림 센터 연동

### 프론트엔드 (§20)
- `pages/Kpi.jsx` 신설: KPI 값 + `insufficient_data` 배지, `/app/kpi` 라우트·네비 추가
- Settings: `allow_external_ai` 옵트인 토글, 신규 수집기 상태 표시
- InternalData: 신규 7개 재무 필드 입력 폼·테이블
- 분석 결과의 LLM/규칙 엔진 구분 표시 유지

### 검증
- pytest **94/94 통과** (USB 소스에서 직접 실행 — `docs/TEST_REPORT.md`)
- 마이그레이션 `8d32133b9658`(공통 데이터·수집 작업)·`e6b6ad5682bd`(재무 확장) upgrade/downgrade/upgrade 검증
- 실기동 확인: `/api/kpi` 16개 지표(미입력은 insufficient_data), 위험 API 관심 27.1(수출 기업), 수집 상태 7개 수집기
- 프론트엔드 vite build 통과

### 발생한 오류·해결 (§31)
- 로컬 dev DB가 create_all 생성으로 alembic 버전 없음 → `alembic stamp 8d32133b9658` 후 `upgrade head` 적용
- `run_collection`이 수집기 상태 행을 생성하지 않아 수동 실행이 차단됨 → `ensure_collector_states` 호출 추가
- 분석 중복 서명이 건수만 비교해 값 변경을 놓침 → 데이터 내용 해시로 서명 변경
- `_data_signature`가 `scalar()`로 리스트를 받아 오류 → `first()` 사용으로 수정
- GDELT 실호출: 200 응답·기사 수신 확인했으나 이후 공급처 레이트리밋(429·타임아웃) — 오류 경로 정상 기록 확인, 저장 경로 재검증 대기

### 외부 설정 대기
- LLM Render 환경변수 등록 — Gemini 연동 로컬 실검증 완료(2026-11-30, 아래 섹션), Render 미적용
- EXIM_API_KEY·ECOS_API_KEY·FRED_API_KEY·EIA_API_KEY·DART_API_KEY+DART_CORP_CODES — 실수집
- KAKAO_API_URL/API_KEY/SENDER_KEY — 카카오 알림톡 실발송 (사업자등록·건당 과금 필요 — 후속 개발 대상)
- Resend 도메인 인증 — 임의 수신자 발송용 (`RESEND_FROM`, `docs/API_SETUP_GUIDE.md` §D)
- 관세청·KOSIS — 수집기 미구현 (키 발급 후 구현 예정 — `API_SETUP_GUIDE.md` §B·C)
- GDELT 저장 경로 — ✅ 2026-11-30 실검증 완료: `news_items` 실수집 11,245건(공통)·실제 외부 링크·`company_news_scores` 22,490건 기업별 관련성 저장 확인. 금일 실행은 공급처 응답 공란(기사 없음) — 저장 경로 문제 아님

### 다음 단계
- 단계 E(UI/UX 고도화) — 디자인 토큰 기반 화면 전면 개편 (기능 완료 후 별도 지시로 시작)

---

## 정식 전환 단계 D 마무리 (2026-11-30 완료)

### 이메일 실발송 (Resend)
- Render 무료 플랜의 아웃바운드 SMTP 포트 차단(`Network is unreachable`) 확인 → SMTP 대신 HTTPS API 방식의 **Resend 어댑터** 도입 (`_send_email_resend`, `send_email`이 Resend 우선)
- html+text 본문 전송, base64 첨부, 수신자 폴백(`email_address` 미설정 시 OWNER/ADMIN 계정 메일)
- 운영 실발송 검증: 테스트 발송 `sent` + 실제 메일 수신 확인. 테스트 발신자 `onboarding@resend.dev`는 가입 이메일로만 발송 가능 — 임의 수신자는 도메인 인증 필요 (`API_SETUP_GUIDE.md` §D)
- 알림 연동: 위험 알림·주간 요약→이메일 큐, `dispatch_monthly_reports`로 월간 보고서 자동 생성 + 요약 본문 + PDF 첨부 발송, 초대·비밀번호 재설정도 큐 발송
- `NotificationDelivery.attachment_path` 컬럼 추가 (migration `d8f3a1c5e210`, TiDB 적용)
- 테스트 발송을 실제 월간 보고서 형식(요약 본문+PDF 첨부)으로 변경 — 형식 검증 가능
- SMTP_*는 폴백으로 유지 (Render 무료 플랜에서는 차단됨)

### 한글 PDF
- `backend/Dockerfile`에 `fonts-nanum` 설치 → 운영 Linux 컨테이너에서 `/usr/share/fonts/truetype/nanum/NanumGothic.ttf` 확보
- 운영 검증: 보고서 PDF 실생성·첨부 발송 확인 (`report_0_2026-11.pdf`)
- 나눔고딕 라이선스: SIL OFL 1.1 — 상업적 이용·번들·재배포 가능 (폰트 자체 단독 판매만 금지)

### 좀비 트랜잭션 근본 대응 (`main.py` 스케줄러 재구성)
- 원인: 스케줄러가 틱 전체를 하나의 미커밋 트랜잭션으로 유지 + 배포 시 구/신 컨테이너 동시 스케줄러
- 작업 단위(수집·발송·기업 분석·월간 보고서)별 개별 commit/rollback — 장시간 미커밋 트랜잭션 제거
- 단위별 예외 격리 — 한 단위 실패가 전체 틱을 중단시키지 않음
- `stop` 요청 시 현재 단위까지만 완료하고 즉시 중단 — 종료 지연 없음
- `GET_LOCK`(MySQL advisory lock)으로 인스턴스 중복 스케줄러 차단 — 컨테이너 사망 시 자동 해제
- `database.py`는 이미 `pool_pre_ping`·`pool_recycle(300)`·`get_db` finally-close 적용됨

### 안정성 테스트 (tests/test_stability.py — 11건)
- 세션: `get_db` 종료 시 close 호출, SQL 오류 후 rollback 복구, FK 위반 rollback
- 중복 방지: sent 발송 재처리 안 함, Resend 첨부 base64 페이로드, 스케줄러 락 로컬 모드
- 기업 격리: 타 기업 보고서 조회·PDF 다운로드 404, 발송 이력 스코핑
- PDF: 한글 폰트 존재 시 생성·다운로드 `%PDF` 검증 (폰트 없는 환경은 skip)
- 운영 보안: `APP_ENV=production` 시 SEED_DEMO·DEMO_EVENTS_ENABLED 강제 OFF (서브프로세스 검증)

### 기업 격리 검증 완료
- 보고서 조회·PDF·발송 이력 모두 `company_id` 스코핑 — 404 처리로 존재 여부도 미노출
- demo_events 라우터는 `DEMO_EVENTS_ENABLED` + 비운영 환경에서만 등록

### 외부 연동 실상태 (운영 `/api/ops/status` 실검증)
- ✅ 실연동: TiDB, GDELT(실행 확인), Resend 이메일, 월간 보고서 자동 발행, 운영 화면, CI
- ⏳ 키 대기: EXIM/ECOS/FRED/EIA/DART (코드 완성, 키 등록 시 자동 수집), LLM(규칙 기반 폴백 중)
- ⛔ 설계상 차단: news_rss(Google RSS 상업적 이용 불명확), kakao(사업자등록 필요)

테스트 **120/120 통과** · 프론트 빌드 성공

---

## Gemini LLM 실연동 (2026-12-01, 로컬 검증)

- OpenAI 호환 엔드포인트 재사용 — `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/` 그대로 적용, 코드 구조 변경 없음
- **모델 선택 실검증**: `gemini-3.8-flash`·`gemini-3.7-flash` 503(수요 폭주), `gemini-2.5-flash`·`2.5-flash-lite` 404(신규 계정 미지원) → **`gemini-3.5-flash` 채택** (대안: 3.5-flash-lite·3.6-flash 정상)
- **실제 분석 검증**: 격리 sqlite DB + 가상 데모 기업으로 growth/direction/risk 3개 생성 — `engine=llm:gemini-3.5-flash`, 한국어, 제공된 KPI 수치만 인용(임의 수치 생성 없음), 토큰 pt 3,687/ct 989, ~30s
- **파싱 견고화** (`llm_provider._parse_response`): Gemini 실응답 3가지 형태 대응 — 최상위 배열 `[{...}]`, 텍스트 필드 배열(`suggestions:[...]`)→문자열 결합, 응답 뒤 JSON 덧붙임(연속 객체) → 첫 완결 JSON만 raw_decode 추출
- `LLM_TIMEOUT_SEC` 기본 30→90 (실측 분석 호출 30~70s)
- **보안**: `allow_external_ai` 옵트인 없는 기업은 호출 자체 차단(테스트 검증), 컨텍스트는 검증된 KPI·위험 평가·프로필 라벨뿐(자격증명 미포함), 프롬프트 인젝션 가드·토큰 예산·429 재시도·규칙 엔진 폴백 기존 유지
- 신규 테스트 3건(배열 응답·배열 필드·연속 JSON) — 테스트 **123/123 통과**, 프론트 빌드 성공
- **Render 적용 방법**: `dayribbon-api` Environment에 `LLM_API_KEY`·`LLM_BASE_URL`·`LLM_MODEL` 등록만 하면 즉시 활성화 — 별도 승인 필요(이번 작업 범위 밖)

---

## Render 배포 (2026-11-26 완료)

- **dayribbon-api** (Docker, free): https://dayribbon-api.onrender.com — `APP_ENV=production`, 헬스체크·DB 연결 실검증 (`{"ok":true,"dialect":"mysql"}`)
- **dayribbon-web** (Static): https://dayribbon-web.onrender.com — `VITE_API_BASE` 빌드 주입
- **DB**: TiDB Cloud Serverless `final-dayribbon` (TLSv1.3, `DB_SSL_REQUIRED=1` 시스템 CA) — `alembic upgrade head`로 스키마 생성, 전용 버전 테이블 `dayribbon_alembic_version`
- 레거시 news_articles 11,245건 이관 완료 (공통 뉴스, is_demo=False, dedup 0건)
- Blueprint: `render.yaml` — 정적 사이트 `plan` 필드 제거로 오류 해결
- IP 허용: TiDB 허용 목록은 현재 0.0.0.0/0 — 보안 강화 시 Render outbound 범위(74.220.48.0/24, 74.220.58.0/24)+개인 IP로 축소 가능
- 주의: 무료 플랜 슬립(첫 요청 ~50초 지연), 운영에서 데모 시드·이벤트 자동 비활성

---

## 정식 전환 단계 D (2026-11-26 진행 중) — 발송·운영

### 알림 실발송 큐
- `NotificationDelivery` 테이블 — channel(email/kakao)·status(pending/sent/failed/skipped)·attempts·last_error·sent_at. 마이그레이션 `32f91f6f7a5d` (sqlite upgrade/downgrade 검증 완료)
- `services/delivery_service.py` — SMTP 이메일 어댑터(STARTTLS/SSL 포트 분기)·카카오 알림톡 어댑터(벤더 REST API, KAKAO_API_URL 주입)·큐 워커 `process_pending_deliveries`(재시도 `DELIVERY_MAX_ATTEMPTS`회, 미설정 채널은 시도 소비 없이 pending 유지 → 설정 후 자동 발송)
- `analysis_engine`의 가짜 "[발송 대기]" 알림을 실제 큐 등록(`queue_company_notifications`)으로 교체 — NotificationSetting의 email_enabled/kakao_enabled 토글·수신 주소 반영
- `NotificationSetting.kakao_phone` 컬럼 + 설정 API·Settings.jsx에 수신 번호 입력 추가
- 스케줄러 루프에서 매 틱 발송 큐 처리 (AUTO_ANALYSIS_INTERVAL_SEC 주기)

### 운영 상태 API
- `GET /api/ops/status` (관리자 전용) — 발송 큐 상태별 집계·SMTP/카카오 설정 여부·수집기 현황·최근 수집 오류·월간 LLM 호출/토큰·분석 작업 상태
- `GET /api/deliveries` — 기업별 발송 이력 조회 (status 필터 지원)
- 알림 설정 안내 문구를 "미연결 데모"에서 실제 발송 동작 설명으로 교체

### 배포 파이프라인
- `.github/workflows/ci.yml` — develop/final-pj push 시 백엔드 pytest + 프론트 vite build 자동 실행

### 검증
- 테스트 8건 신규 (`test_delivery.py`): 큐 등록·채널 토글·주소 없음 skipped·미설정 pending·모의 SMTP 성공·재시도→failed·카카오 미설정·deliveries API·ops 권한 — **전체 102/102 통과**
- 프론트 vite build 통과

### 운영 버그 수정 (2026-11-26) — 회원가입/로그인 500
- 증상: 배포 사이트 회원가입 `Failed to fetch` — 실제로는 500(500 응답엔 CORS 헤더가 없어 브라우저에 네트워크 오류로 표시)
- 원인: `audit()`이 기업 미등록 사용자에게 `company_id=0`을 기록 → `audit_logs.company_id` FK(companies.id) 위반으로 commit 실패. TiDB는 FK를 검사하고 sqlite는 기본 미검사라 로컬·테스트에서 잡히지 않았음. `collection_service`의 공통 수집기 로그도 동일 버그(운영 스케줄러에서 동일하게 실패했을 코드)
- 수정: `AuditLog.company_id` nullable화 + `audit()`·수집기 로그가 NULL 기록, 마이그레이션 `a1c8e3f9d204` (sqlite·TiDB 모두 적용 검증)
- 재발 방지: sqlite 커넥션에 `PRAGMA foreign_keys=ON` 적용 — 테스트 DB도 FK를 검사하도록 변경, 이 조치로 `collection_service`의 동일 버그를 추가로 발견·수정
- TiDB 실검증: 기업 미등록 사용자 register+audit 커밋 성공, company_id=NULL 확인

### 추가 작업 (2026-11-26)
- 운영 데모 워크스페이스: TiDB에 `(데모) 한빛세미텍` 시드 — 체험 계정 4개(owner/admin/member/viewer@dayribbon.demo), 24개월 데이터. README에 계정 안내
- 운영 상태 화면: `Ops.jsx` — 발송 큐·스케줄러·수집기·LLM 사용량 카드 + 발송 이력 테이블. 관리자 전용 네비(OWNER/ADMIN)
- 사업자 유형 분류: `companies.business_type` (corporation|sole_proprietor) — 온보딩「새 기업 등록」폼 + 기업 설정에서 선택/수정, Literal 검증. 마이그레이션 `b7d2e5a1f903` (기존 기업 corporation 기본값)
- TiDB 좀비 트랜잭션 사건: 유휴 트랜잭션이 `audit_logs` 락을 점유해 로그인 500(락 대기 타임아웃 1205). `KILL TIDB`로 해제 + `tidb_idle_transaction_timeout=300` 전역 설정으로 재발 방지
- 초대·비밀번호 재설정 이메일 발송 큐 연동: `create_invite`/`password_reset_request`가 `enqueue_delivery` 호출 — 큐 발송으로 전환됐으나 SMTP 미설정이라 응답의 invite_token/demo_reset_token은 유지(연동 시 제거)
- `NotificationDelivery.company_id` nullable화 — 기업 미소속 사용자(비번 재설정 등)의 발송 건 지원, 마이그레이션 `c4e9a1b7f208`
- ops API 확장: `POST /api/ops/test-delivery`(관리자 테스트 발송 — 큐 적재 후 즉시 워커 처리로 결과 바로 확인), 수집기 상세 목록(`collectors` — 이름·마지막 성공/다음 실행/오류), 발송 집계를 사용자 기업 → 전사 범위로 확장
- Ops.jsx 확장: 수집기 상세 테이블 + 발송 큐 카드에 테스트 발송 폼(채널·주소 입력 → 등록/발송)
- 테스트 3건 신규(초대 큐·재설정 큐(company_id NULL)·테스트 발송) — **전체 106/106 통과**, 프론트 빌드 통과
- Render 무료 플랜 SMTP 차단 확인(아웃바운드 25/465/587, Network unreachable) → **Resend HTTPS API 어댑터 추가** — `RESEND_API_KEY` 설정 시 SMTP 우선 사용, `RESEND_FROM` 미설정 시 onboarding@resend.dev 테스트 발신자. 운영 실발송 검증 완료(테스트 메일 수신)
- Resend 페이로드에 html 본문 추가(일부 클라이언트에서 본문 미표시 대응) + 첨부파일 지원(`attachment_path` 컬럼, Resend base64/SMTP add_attachment, 파일 없으면 본문만) — 마이그레이션 `d8f3a1c5e210`
- 이메일 수신자 폴백: `email_address` 미설정 시 기업 OWNER/ADMIN 계정 메일로 발송
- 주간 요약 알림 → 이메일 큐 연동; 월간 보고서 자동 발행·발송(`dispatch_monthly_reports` — 이전 달 보고서 자동 생성 + PDF 첨부 이메일, 기업·기간별 중복 차단, email_enabled off면 생성만)
- `SCHEDULER_ENABLED=0` env 추가 — 테스트에서 스케줄러 비활성화(첫 틱이 테스트 데이터와 경쟁하던 문제 해소)
- 테스트 3건 신규(주간 요약 큐·월간 보고서·Resend 발송) — **전체 109/109 통과**
- 테스트 발송을 실제 월간 보고서 형식(요약 본문+PDF 첨부)으로 변경 — 실제 결과물 검증 가능
- Dockerfile에 fonts-nanum 설치 추가 — 운영 컨테이너에서도 한글 PDF 생성·첨부 가능(기존엔 폰트 부재로 PDF 생략됨)

## 2026-11-30 — 내부 실적 입력·업로드 검증

- 미리보기와 확정에 같은 multipart 유형을 보내며 기존 쿼리 방식도 지원한다. 월별 재무, 제품·거래처 실적, 원자재 구매마다 필수 열 안내와 데모 예시가 든 Excel 양식을 제공한다.
- 직접 입력과 .xlsx·CSV(UTF-8/CP949) 업로드에 공통 연월·필수값·금액 검증을 적용한다. 미리보기에는 원본 행 번호, 신규·갱신·변경 없음·오류 건수와 예시를 표시한다. 확정에서 재검증하며 검증에 실패하면 실적을 저장하지 않고 업로드 이력과 감사 로그를 남긴다.
- 마이그레이션 `f325b8b31f4a`는 등록 출처와 업로드 처리 건수를 추가한다. 팀 develop의 확장 재무 항목 및 미입력 값과 기존 자동 분석 흐름도 유지한다.
- 팀 develop 기준 pytest 133개, Vite 운영 빌드, SQLite에서 마이그레이션 적용·되돌리기·재적용을 확인했다.
- 월별 재무 등록·업로드 후에는 기존 분석을 실행한다. 월별 삭제와 제품·거래처 변경은 다음 대시보드 조회에 반영된다. 변경 직후 저장된 분석 결과도 갱신할지는 분석 담당자와 협의한다.

## 2026-12-01 — 팀원 작업 병합 (develop → main 로컬)

- `origin/develop`의 팀원 커밋 `b0b4d68`(내부 실적 입력·업로드 검증 개선, LSH)을 로컬 main에 병합 — 병합 커밋 `54e5f35`, 충돌 없음(`.env.example`·PROGRESS 편집 영역 비중복으로 자동 병합)
- 마이그레이션 체인 정상: 팀원 `f325b8b31f4a`의 down_revision이 `d8f3a1c5e210` — 단일 head 유지, 운영 배포 시 `alembic upgrade head`로 자동 적용
- 팀원 신규 테스트 `test_internal_data_upload.py` 13건 포함 **전체 136/136 통과**, 프론트 빌드 성공(팀원 InternalData.jsx 포함)
- AGENTS.md에 Git 협업 규칙 등록 — fetch 선행·병합·충돌 시 양쪽 보존·Force Push 금지·main 별도 승인
- 미배포 상태: 팀원 코드는 main 반영 전 — 운영 배포는 별도 승인 후 진행

## 2026-12-01 — 통합 코드 운영 배포 + Gemini 운영 실연동 검증 완료
- main 배포 커밋 `9441125` (팀원 병합 포함) — Render 자동 배포·운영 커밋 확인
- 팀원 마이그레이션 `f325b8b31f4a` TiDB 적용 검증 — 기존 데이터 보존
- 팀원 업로드 기능 운영 검증: 미리보기·확정·저장·등록 메타데이터 정상 (가상 데이터, 테스트 후 정리)
- Gemini 운영 실연동 검증 완료: `engine=llm:gemini-3.5-flash` 분석 3건 생성·한국어·KPI 수치 정확·토큰 기록
- 무료 등급 429 한도 및 규칙 기반 폴백 운영 실증 확인

## 2026-12-01 — 전 브랜치 통합 기준점 확보 (bf70d4a)
- develop·final-pj·main 모두 bf70d4a로 통일 — 팀원 병합 기준 커밋
- Render 운영 커밋 9441125 → bf70d4a 반영 진행(문서 전용, 코드 동일)

### 기능 담당 분배
- 본인: Gemini LLM 연동(운영 검증 완료), Resend 이메일 발송(실발송 완료)
- 다른 팀원: GDELT·ECOS·FRED·관세청·KOSIS 수집기, 내부 데이터 관리(업로드 2단계 검증 — 운영 반영 완료)

### 남은 작업 (본인 담당)
- Gemini 429 백오프·분석 쿨다운·백그라운드 분석 전환 검토 (각각 별도 승인 필요)
- ECOS 등 타 수집기 연동은 팀원 담당 — 중복 개발 금지

## 2026-11-26 — 내부 데이터 관리 개선 [완료]

- 기준 월별로 월별 재무·제품별 실적·거래처별 실적·원자재 구매의 등록 현황과 데이터를 조회한다. 쓰기 권한이 있으면 직접 입력·수정·삭제 및 파일 업로드를 할 수 있다.
- Excel·CSV 미리보기에서 신규·갱신·변경 없음·오류 건수와 기존 값·변경 값을 표시한다. 필수값·연월·수치 오류와 내용이 다른 중복 식별값은 등록을 차단한다. 미리보기 이후 반영 대상이 바뀌면 다시 검증해야 한다.
- 등록 시각·방식과 업로드 처리 건수를 저장한다. 마이그레이션 `73d981a79ff2` 적용 후 기존 데이터의 출처와 처리 건수는 원래 기록을 기준으로 비워 둔다.
- 검증 완료 범위는 pytest 54개, Vite 운영 빌드, SQLite 마이그레이션 적용·되돌리기·재적용, Edge 업로드 미리보기와 Excel 양식 응답이다. 기존 로컬 데모 DB도 백업 후 마이그레이션했다.

## 2026-11-26 — 내부 데이터 단위·매출 대사·변경 이력 [완료]

- 입력 화면과 Excel 양식에 원화 환산 구매 금액, 결제 통화, 월평균 원/달러 환율을 명시했다. Excel의 입력 안내 시트에 단위와 필수 여부를 표시하고 이전 영문·한글 헤더도 인식한다.
- 월별 총매출과 거래처 합계를 원 단위로 비교한다. 전체 거래처 등록을 표시한 달에만 차이를 불일치로 구분하며 확인 범위는 월별로 저장한다.
- 직접 등록·수정·삭제와 파일 업로드로 바뀐 항목의 이전 값과 이후 값을 기록한다. 변경 이력은 기업과 기준 월에 따라 조회하며, 마이그레이션 `c38fe0b91da4`부터 기록한다.
- pytest 56개, Vite 운영 빌드, SQLite 마이그레이션 적용·되돌리기·재적용을 검증했다.
- 차입금과 외화 결제예정 정보의 등록·조회는 아래 작업에서 구현했다. 분석 연동은 후속 범위다.

### 매출 대사 화면 사용성 개선 [완료]

- 매출 대사 결과에서 기준 월을 유지한 채 월별 재무 또는 거래처 데이터 표로 이동한다. 이동 시 표 제목에 키보드 포커스를 둔다.
- 등록 현황 카드는 등록 건수나 미등록을 표시한다. 거래처 집계 범위와 합계 일치 여부는 매출 대사 영역에서 확인한다.

## 2026-11-26 — 외화 결제예정·차입금 현황·월별 마감 [완료]

- 외화 결제예정은 예정일로 조회하고, 기본 기간은 한국 시간 기준 오늘부터 30일이다. 통화별 수취·지급·순수취 예정액을 표시하고 완료 건은 예정 집계에서 제외한다.
- 차입금 현황은 차입 식별자별로 조회일과 같거나 이전에 등록된 최신 잔액을 조회한다. 같은 차입 식별자와 기준일 조합은 한 건만 저장한다. 변동금리의 다음 재산정일과 임박한 일정을 표시한다.
- 월별 마감은 기존 네 가지 데이터 현황과 거래처 매출 대사 결과를 확인자·시각·메모와 함께 저장한다. 입력 값과 대사 범위가 바뀐 항목을 재확인 대상으로 표시하고, 확인 중 값이 달라지면 최신 체크리스트를 요구한다.
- 최초 범위는 직접 입력·조회다. 외화 금액은 통화 단위 그대로 집계하며, 환율 변환 및 위험 시뮬레이션 자동 연결은 후속 범위다. 기존 데모 DB는 백업한 뒤 리비전 `e74a0d5c19b2`로 갱신했다.
- 백엔드 테스트 59개, Vite 운영 빌드와 SQLite 마이그레이션 적용·되돌리기·재적용을 검증했다. Edge에서 세 탭과 각 조회 기준을 확인했다.

## 2026-11-30 — 내부 실적 입력·업로드 검증 [완료]

- 미리보기와 확정은 동일한 multipart `data_kind`를 사용한다. 기존 쿼리 방식과 월별 재무 기본값을 지원하며 두 위치의 유형이 충돌하면 요청을 거부한다. 월별 재무·제품별 실적·거래처별 실적·원자재 구매 양식은 입력 시트, 필수 열 안내, 데모 예시 시트를 제공한다.
- 직접 입력과 Excel(.xlsx)·CSV(UTF-8/CP949)는 유효한 연월, 필수 명칭, 유한한 금액을 공통 기준으로 검증한다. 0과 영업손실을 허용하며 빈 선택 항목은 기존 값을 유지한다. CSV의 인용된 줄바꿈 뒤에도 원본 행 번호를 표시한다.
- 미리보기에는 전체 행 수, 신규·갱신·변경 없음·오류 건수와 최대 10개의 검증 통과 행을 표시한다. 같은 내용의 중복 행은 전체에 포함하고 저장 건수에서는 제외한다. 충돌 중복이나 필수값 오류가 있으면 전체 등록을 차단한다.
- 확정 시 파일과 저장 대상을 다시 검증하고, 파일 내용이나 반영 대상이 바뀌면 미리보기를 다시 실행한다. 검증에 실패한 확정 요청의 업로드 이력과 감사 로그를 유지한다. 성공 시 대상 목록을 새로 불러오고 업로드 이력으로 이동할 수 있다.
- pytest 68개와 Vite 운영 빌드를 통과했다. Edge의 격리된 데모 DB에서 오류 행·확정 잠금, 수정 파일의 미리보기, 제품·월별 재무 확정과 이력, 제품 저장 경로의 격리, 대시보드 매출·영업이익 반영을 확인했다.

### 대시보드와 분석 반영 시점

- 대시보드는 다음 조회에서 월별 재무와 제품 수익률·거래처 집중도를 다시 집계한다. 월별 추이는 최근 12개월, 제품 수익률은 최근 3개월, 거래처 집중도는 등록된 최근 3개 월을 사용한다.
- 월별 재무 직접 저장과 값이 바뀐 재무 업로드는 저장 중 기존 자동 분석을 실행한다. 월별 재무 삭제와 제품·거래처 변경은 대시보드 집계에 반영되고 저장된 분석 결과는 기존 수동 실행이나 스케줄에서 갱신된다. 스케줄러는 기본 120초마다 위험을 점검하고 마지막 분석이 없거나 24시간을 넘으면 결과를 새로 생성한다.
- 분석 담당자와 발표 전에 최근 3개월 제품 데이터가 없고 과거 데이터만 있을 때 빈 수익률 목록을 처리하는 방식을 합의한다. 이 조건에서 분석 예외로 정상 월별 재무의 직접 저장과 업로드 확정이 모두 HTTP 500을 반환하고, 재무 행은 저장되지 않는 것을 재현했다. 수동 실행으로 시연할지, 삭제·상세 실적 변경 뒤 자동 재분석을 추가할지는 응답 시간과 분석·알림 생성 빈도를 함께 검토한다.

## 2026-12-03 — 월별 손익계산서 PDF 업로드 [완료]

- 내부 데이터 관리의 월별 재무에서 PDF 파일을 선택할 수 있다. 텍스트형 한글 손익계산서의 기간과 원화 단위를 검증하고, 매출액·영업이익과 명시된 원자재비·인건비·기타비용을 원 단위로 환산한다.
- 미리보기에는 원본 쪽, 금액과 단위가 표시된다. 금액을 확인하거나 수정하고 다시 검증한 뒤 확정한다. PDF 원본은 외부 서비스로 보내거나 보관하지 않으며, 기존 업로드 이력과 변경 이력에 등록 결과를 기록한다.
- 여러 기간·비교 열에 대한 금액을 추정하지 않는다. 기준 월이 검증된 경우 모호한 계정은 비워 사용자가 원본을 보고 입력할 수 있다. 연간·분기·누계 자료와 단위를 확인할 수 없는 자료는 월별 등록을 차단한다. 스캔본 OCR과 연간·분기 별도 저장은 후속 범위다.
- 최근 3개월 제품별 실적이 비어 있어도 월별 재무 저장 뒤 자동 분석이 완료되도록 제품별 수익률의 자료 부족을 표시한다.
- 한글 PDF로 금액 환산과 원본 쪽 표시, 수정값 재검증, 미리보기 없이 확정 시 거부, 등록 이력을 검증했다. 백엔드 pytest 76개와 Vite 운영 빌드가 통과했다.

## 2026-12-03 — 내부 데이터 관리 PDF·업로드·상세 목록 보완 [완료]

- PDF 텍스트 정규화에서 널 문자를 제거한다. Noto Sans CJK로 생성한 한글 PDF의 추출 결과에 실제 널 문자가 섞이는 것을 확인하고, pypdf 6.21.4와 7.2.0에서 기간·단위·금액 인식을 검증했다. 월별 자료 검증과 미리보기·확정 절차를 유지했다.
- Docker 프런트엔드의 Nginx는 두 업로드 경로에서 요청 전체를 21MiB까지 허용한다. Windows용 Nginx로 설정 문법과 프록시 동작을 검증했다. 1MiB를 넘는 유효한 파일과 정확히 20MiB인 파일은 미리보기 200을 받았고, 20MiB를 1바이트 초과한 파일은 백엔드에서 413을 받았다. 21MiB 파일은 멀티파트를 포함한 요청이 한도를 넘어 Nginx에서 413을 받았다. Docker 컨테이너와 실제 배포 경로는 실행 검증이 남아 있다.
- 제품별 실적·거래처별 실적·원자재 구매 목록에 전체 건수와 페이지 이동을 추가했다. 기존 상세 조회는 페이지 매개변수를 생략하면 종전 배열을 반환한다. 화면의 직접 입력은 다른 페이지에 동일 식별값이 있어도 서버에서 감지하고, 확인한 행 ID로만 갱신한다.
- 백엔드 전체 pytest 80개, pypdf 6.21.4 PDF 테스트 9개, Vite 운영 빌드가 통과했다. Edge에서 201번째 행 조회·수정·삭제, 중복 갱신 확인과 취소, 기준 월·유형 변경 시 첫 페이지 이동, 마지막 페이지 삭제 후 목록 이동을 검증했다.

## 2026-12-03 — 내부 데이터 관리 화면 개선 [완료]

- 업로드 화면을 파일 선택, 검증 결과와 변경 값 비교, 등록 확정 순서로 배치했다. PDF 입력칸에 추출 근거와 오류를 표시하고, 금액을 수정하면 다시 검증할 때까지 확정 버튼을 숨긴다.
- 등록 데이터 상단에 기준 월과 데이터 종류를 표시한다. 파일 업로드는 한 곳으로 모았고, 업로드 이력과 변경 이력은 같은 이력 메뉴에서 전환한다.
- 상세 목록 위아래에 페이지 이동과 전체 건수·표시 범위를 배치했다. 금액과 수익률은 단위가 있는 열 제목 아래에서 오른쪽으로 정렬하고, 모바일에서는 표의 가로 스크롤을 안내한다.
- Vite 운영 빌드와 백엔드 pytest 80개가 통과했다. Edge의 1440px·390px 화면에서 목록 이동, 이력 전환, PDF 금액 수정 및 재검증, 변경 값 비교 뒤 확정 버튼 표시를 검증했다. 390px 화면에서 PDF 확정 저장을 확인했다.

## 2026-12-03 — 내부 데이터 재무 분석 도우미 [완료]

- 월별 재무·거래처별 실적의 거래처 매출 대사 카드에 `이 차이 확인하기`를 추가했다. 한 달의 총매출과 거래처 매출 차이 또는 최근 변경 이력을 조회하며, 해당 기준 월의 등록 데이터와 변경 이력으로 이동할 수 있다.
- 계산과 근거 조회는 기존 기업별 대사·변경 이력 로직을 사용한다. 변경 내역을 보여주고 조회 결과만으로 차이의 원인을 확정할 수 없는 경우 이를 표시한다. 소속 기업이 있는 읽기 전용 사용자도 조회할 수 있다.
- 기본값은 규칙 기반 분석이다. 선택 설정을 켜면 OpenAI 호환 API로 질문과 대사 상태·변경 건수만 전달해 질문 유형과 다음 확인 항목을 선택한다. 금액·변경 이력 원문은 서버에 둔다. 미설정·호출 실패 시 규칙 기반으로 응답한다.
- 백엔드 pytest 88개와 Vite 운영 빌드가 통과했다. Edge 1440px·390px 화면에서 숫자 근거, 이력 질의, 질문에 지정한 월의 변경 이력 이동을 확인했다. LLM 호출과 실패 복구는 모의 응답으로 검증했다.

## 2026-12-03 — 매출 비교 화면과 도우미의 용어 개선 [완료]

- 매출 기록 비교에 차이의 방향과 금액을 문장으로 표시하고, 회사 총매출과 입력한 거래처 매출 합계를 함께 보여준다. 큰 금액은 억·만 단위와 정확한 원 단위를 함께 표시한다.
- 자료 부족, 전체 거래처 확인 전, 금액 일치, 금액 차이에 따라 표시 문구를 달리한다. 확인이 필요한 경우 다음에 볼 자료를 알려준다. 도우미에 버튼으로 바로 조회하는 방식을 먼저 배치하고, 직접 질문 입력은 펼쳐서 사용한다.
- Vite 운영 빌드가 통과했다. Edge 1440px·390px 화면에서 자료 없음, 금액 일치, 차이의 양방향, 입력 범위 확인 안내, 버튼 질의와 변경 이력 이동을 검증했다.

## 2026-12-03 — 빠진 매출 자료 바로 등록 [완료]

- 매출 기록 비교와 분석 도우미에 빠진 자료의 등록 버튼을 추가했다. 비교 대상 월의 직접 입력 폼을 열고 첫 입력칸으로 이동한다. 저장하면 화면을 갱신하며, 등록된 자료의 버튼은 숨긴다.
- Vite 운영 빌드가 통과했다. Edge 1440px·390px에서 두 자료의 바로 등록 및 저장, 작성 중인 값 유지, 도우미에서 조회한 월로 이동을 확인했다. 읽기 전용 계정에는 등록 버튼을 표시하지 않는다.

## 2026-12-03 — 실적 목록 Excel 다운로드 [완료]

- 내부 데이터 관리의 월별 재무·제품별 실적·거래처별 실적·원자재 구매 목록에 Excel 다운로드를 추가했다. 선택한 기준 월의 전체 목록을 페이지와 관계없이 한 파일에 담는다.
- 실적 금액은 원 단위 숫자 셀로 기록한다. 항목명은 문자로 저장하고, 내려받기 범위는 로그인한 기업으로 제한한다.
- 백엔드 pytest 89개와 Vite 운영 빌드가 통과했다. Edge 데스크톱과 모바일에서 파일을 다운로드했고, 첫 페이지와 둘째 페이지에서 받은 파일 모두 거래처 실적 201건과 숫자 셀을 포함하는 것을 확인했다.

## 2026-12-03 — 완료된 업로드 등록 결과 조회와 실적 수정 [완료]

- 완료된 업로드 이력에서 파일명, 변경이 기록된 기준 월, 신규·갱신·변경 없음 건수, 행별 변경 전후 값을 보여준다. 업로드 당시 변경 이력을 재사용하고, 행이 많으면 더 보기로 조회한다. 기존 값과 같은 행은 건수에 표시한다.
- 쓰기 권한이 있으면 기록된 월과 식별값의 현재 실적을 조회해 수정 폼을 연다. 이후 수정하거나 삭제해도 업로드 당시 기록은 유지한다. 다른 기업의 업로드에는 접근할 수 없다.
- 백엔드 pytest 91개와 Vite 운영 빌드가 통과했다. Edge 데스크톱에서 201번째 실적의 최신 값 수정과 기존 업로드 기록 보존을 확인했다. 모바일 읽기 전용 계정에서 변경값 조회와 추가 결과 표시를 검증했다.

## 2026-12-03 — 삭제한 실적 복원 [완료]

- 내부 데이터 관리의 변경 이력에서 삭제된 월별 재무·제품별 실적·거래처별 실적·원자재 구매를 한 건씩 복원할 수 있다. 삭제 전 값과 현재 값을 먼저 보여준다.
- 같은 항목이 이미 등록되어 있으면 현재 값을 유지하거나 삭제 전 값으로 바꿀 수 있다. 미리보기 이후 값이 달라지면 이전 확인으로 복원할 수 없다. 원래 삭제 이력과 별도로 복원한 사람·시각·값을 변경 이력과 감사 로그에 기록한다.
- 백엔드 pytest 96개와 Vite 운영 빌드가 통과했다. Edge 데스크톱·모바일에서 미리보기, 복원, 동일 항목 비교와 취소·확정, 읽기 전용 권한의 버튼 숨김을 검증했다.

## 2026-12-03 — 업로드 오류 목록 Excel 다운로드 [완료]

- 업로드 미리보기에 행별 오류가 있으면 전체 오류 목록을 Excel로 내려받을 수 있다. 원본 행 번호 또는 PDF 쪽 번호, 기준 월, 대상, 항목, 오류 이유를 담는다. 한 행에 여러 오류가 있으면 오류별로 표시한다.
- 오류 목록은 선택한 파일과 입력값을 다시 검증해 작성한다. 내려받는 동안 실적과 업로드 이력은 저장하지 않으며, 기존 오류 검증과 등록 확정 절차를 유지한다.
- 백엔드 pytest 98개와 Vite 운영 빌드가 통과했다. CSV·Excel·PDF 오류 추출을 검증하고, Edge 데스크톱·모바일에서 미리보기 둘째 페이지에서 내려받은 파일에 오류 25행 전체가 들어 있음을 확인했다.

## 2026-12-04 — 표준재무제표 PDF 미리보기 금액 표시 [완료]

- 표준손익계산서의 계정 코드와 금액을 구분해 매출액과 영업손익을 추출한다. 연간 자료의 추출 금액은 미리보기에서 확인할 수 있으며 월별 실적 등록 제한은 유지한다.
- 표준재무제표 PDF와 월별 예제 PDF에서 금액 추출을 확인했다. 백엔드 pytest 99개와 Vite 운영 빌드가 통과했다.

## 2026-12-04 — 팀 develop 내부 데이터 작업 통합

- 팀 develop의 확장 재무 항목과 기존 분석·보고서 기능을 유지하면서 내부 데이터 관리 후속 작업을 통합했다.
- 기존 develop DB는 f325b8b31f4a 이후 c38fe0b91da4와 e74a0d5c19b2를 적용한다. SQLite에서 적용과 되돌리기를 확인했으며 TiDB에서는 이번 마이그레이션을 실행하지 않았다.
- 재무 분석 도우미의 외부 호출은 서버 설정과 기업의 외부 AI 사용 동의가 모두 활성화된 경우에만 수행한다. 시연 파일은 가상 데이터로 구성한다.


## 2026-12-04 — 대시보드 재무 기준 월과 마감 상태 연동 [완료]

- 대시보드 재무 지표의 기준 월에 대응하는 마감 전·마감 확인·재확인 필요 상태를 표시한다. 최근 재무 등록 시각과 마지막 마감 확인 시각은 기록이 있는 경우 한국 시간으로 표시한다.
- 매출 카드에서 동일한 기준 월의 월별 재무 목록과 변경 이력으로 이동한다. 마감 상태를 선택하면 해당 월의 마감 상세를 연다.
- 기존 월별 마감 판정과 등록 실적을 사용한다. 별도 설정이나 DB 마이그레이션은 없다.
- 백엔드 테스트 172개와 Vite 운영 빌드가 통과했다. Edge 1366px·390px에서 마감 상태 전환과 기준 월 링크를 검증했다.

## 2026-12-02 — 사업자 진위확인 강화 (로컬, final-pj 전용)
- services/business_verification.py 전면 강화: validate(진위확인) + status(상태조회) 2단 검증, serviceKey 이중 인코딩 방지(unquote 처리)
- companies 컬럼 4개 추가(b7e2f4a1c509), 기존 기업 legacy_granted 구분 — 승인 상태 보존
- 중복 등록 차단·재인증 제한·정보 수정 시 자동 재검증·수동 재인증 엔드포인트(POST /api/company/reverify)
- 테스트: 신규 12건 추가(모의 API) — 기존 테스트 전부 유지
- 실제 API 연결 검증은 NTS_API_KEY 확인 후 수행 — 키가 USB .env에 없어 보류 중
## 국세청 실제 API 연결 검증 결과 (2026-12-02, 로컬 실연동)
- 상태조회 API: 연결 성공 — 인증키 정상 인식, 미등록 번호는 빈 상태 반환(정상)
- 진위확인 API: 연결 성공 — 불일치 정보에 valid=불일치 + "확인할 수 없습니다" 응답 확인
- 종합 흐름: 불일치 정보 rejected / 체크섬 오류 API 호출 없이 rejected / 타임아웃 시뮬레이션 pending(자동 승인·거절 아님) 확인
- 한계: 실제 사업자정보 사용 허가가 없어 approved(정상 승인) 경로는 실연동 미검증 — 모의 테스트로만 검증. 실제 승인 경로는 첫 실사용 가입 시 확인 필요
## 2026-12-02 — 사업자 인증 최종 안정화 및 DB 정합성 보완 (final-pj, 운영 배포 대기)
- DB 수준 중복 방지: companies.business_number unique 제약(c8f3a5b2d610) — 빈 값은 NULL 표준화, NULL 다중 허용으로 기존 미등록 기업 보존. 중복 발견 시 자동 삭제 없이 경고·인덱스 건너뜀
- 동시 가입 원자적 처리: IntegrityError 발생 시 안전 롤백 + 409 응답(등록·수정 모두)
- 재인증 안정화: 시도 시각 선커밋으로 동시 재인증 방지, 인증 중 정보 변경 시 결과 폐기(스냅샷 검증)
- 테스트 환경 국세청 키 격리 — 실제 API 호출 방지, 결정적 테스트
- 상태 구분: 구현 완료 + 로컬 실연동 완료 + 운영 배포 대기(main 미반영)
## 2026-12-04 — 사업자 인증 + 이용 안내 (로컬, 미push)
- companies 테이블: business_number/corporate_number/verification_status/verification_note/verified_at 추가 (a5c1d2e3f407)
- 사업자등록번호 체크섬 검증 + 국세청 상태조회 API 연동 — NTS_API_KEY 필요(.env.example 문서화)
- 승인 전 사용 제한: require_approved_company로 데이터 라우터 일괄 차단
- 이용 안내 메뉴·매뉴얼 페이지 추가 — 메뉴별 사용법·이용 흐름·FAQ

## 2026-12-07 — 최근 12개월 마감 현황 [완료]

- 내부 데이터 관리의 월별 마감 탭에서 한국 시간 기준 이번 달을 포함한 최근 12개월을 최신순으로 표시한다. 네 가지 자료의 등록 건수와 확인 필요 상태, 거래처 매출 차이, 마감 이후 변경 항목을 확인할 수 있다.
- 미등록·확인 필요 항목은 해당 월의 등록 데이터로, 매출 차이는 매출 기록 비교로 이동한다. 월이나 마감 후 변경 항목을 누르면 해당 월의 마감 상세로 이동한다.
- 마감 현황과 상세에 같은 판정 로직을 적용하고, 조회 범위를 로그인한 기업으로 제한한다. 기존 DB와 마감 기록을 사용하며 별도 설정이나 마이그레이션은 필요 없다.
- 백엔드 pytest 100개와 Vite 운영 빌드가 통과했다. Chrome 1440px·390px에서 OWNER와 VIEWER의 조회와 바로가기, 기준 월 유지 및 이동 후 키보드 포커스를 검증했다. OWNER가 마감을 기록하면 현황 표가 즉시 갱신되는 것도 확인했다.

### 월별 상태 히트맵 [완료]

- 최근 12개월 마감 현황 표 위에 월별 재무·제품별 실적·거래처별 실적·원자재 구매·매출 기록 비교를 시각화했다. 등록·일치, 확인 필요, 미등록·자료 부족을 색과 기호로 표시하고 마감 후 변경 여부를 함께 표시한다.
- 칸을 누르면 선택한 달의 자료나 매출 기록 비교로 이동한다. 좁은 화면에서 가로로 스크롤할 때 자료 유형을 왼쪽에 고정한다. 기존 마감 현황 응답을 함께 사용한다.
- 백엔드 pytest 100개와 Vite 운영 빌드가 통과했다. Chrome 1440px·390px에서 60개 상태 표시, 마감 후 변경 표시, 미등록·매출 차이 바로가기를 확인했다.

## 2026-12-08 — 팀원 최종 병합 확인 및 운영 배포
- 원격 전체 브랜치 확인: 팀원 신규 커밋 없음 — develop/main 모두 27c08583, final-pj에 전부 포함(팀원 Finance/뉴스 작업은 이전 병합으로 이미 포함)
- 마이그레이션 c8f3a5b2d610 보완: 기존 중복 발견 시 조용한 건너뜀 → 명확한 RuntimeError 중단(데이터 자동 삭제 없음). 격리 DB에서 중단+데이터 보존 실증
- alembic 단일 head 확인, 전체 체인 upgrade/downgrade/재upgrade 검증
- docs/산출물·docs/진행일지 — 프로젝트 단계별 산출물(hwpx) 및 진행일지 문서 추가
