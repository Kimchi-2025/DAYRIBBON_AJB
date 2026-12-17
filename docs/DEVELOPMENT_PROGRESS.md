# dayribbon 개발 진행 기록

> `docs/DEVELOPMENT_PLAN.md`의 20단계 계획을 추적합니다.
> 작업자는 매 단계 종료 시 이 문서를 즉시 갱신합니다.

## 전체 진행률

- 완료: 20 / 20단계 — 이후 Phase A~E(정식 전환)는 `DEVELOPMENT_PLAN.md` 참조

## 2026-12-07 금융·경제 지표 문구 및 조회 성능

- `CompanyExternalAnalysis.jsx`의 제목·설명·버튼·분석 카드·상태 문구와 `management_analysis.py`의 권한 오류 문구를 UTF-8 한글로 복구했다. `Finance.jsx`에서 종합 화면 상세 버튼을 기존 탭에 연결했다.
- `management_analysis.py`, `management_analysis` 라우터, `finance_market_provider.py`, `external_environment_analysis.py`에서 저장된 최신·직전 관측값과 기준일을 사용한다. 이번 기준일의 최초 종합 조회는 Finance 호출 3건에서 2건으로 줄었다. 기본 기준일과 명시 기준일이 같은 경우 외부환경 캐시 키를 공유한다. 내부 KPI는 기존 30초 캐시를 사용하며, 무역 탭은 같은 종합 분석을 재사용하고 카탈로그와 시계열을 병렬 조회한다. 일부 상세 조회 실패 시에도 카탈로그 관측값과 관측일을 표시한다.
- 2026-12-02 기준 실서버 HTTP 응답(수정 전 8000 직접 / 수정 후 5174 프록시를 통한 브라우저): 종합 최초 4.251초 → 2.155초, 경제·산업 15.515초 → 15.397초, 수출입·공급망 8.484초 → 7.389초. 수정 후 외환 4.046초, 원자재 3.006초, 금리·금융 5.538초. 8000 직접 캐시 조회는 종합 0.126초, 무역 상세 0.052초였다.
- Edge의 최초 페이지 이동부터 제목 표시까지 1.076초, 핵심 카드 표시까지 3.274초. 상세 탭 5개 재선택은 0.025~0.090초였으며 추가 요청은 0건이었다. 브라우저 외부환경 API 요청은 종합 1건과 상세 5건이었다. 5개 탭과 종합 화면의 한글 표시를 확인했다.
- 남은 병목은 Finance 8002의 첫 시계열 조회다. `/api/finance/official-events/indicators/USD_KRW/series` 단독 2.493초, `/api/finance/official-events/trade/catalog`(HS 8542, 6개국, 수출입) 단독 2.001초. `/api/finance/official-events/indicators/{id}/series`에 GDPC1, NGDPRXDCCNA, KOSIS_SEMI_PRODUCTION_INDEX_SA, KOSIS_SEMI_SHIPMENT_INDEX_SA, KOSIS_SEMI_INVENTORY_INDEX_SA, KOSIS_SEMI_CAPEX_PLAN 6건을 동시 요청하면 각 13.869~13.880초였다. 기본 화면 최초 0.5초 및 상세 최초 3초 목표는 미달했다.
- ERP 회귀 `test_authorized_snapshot_default_and_explicit_date` 1건과 Vite 빌드 1회 통과(기존 번들 크기 경고). final-project 백엔드 8000만 재시작하여 PID 20120에 반영했다. 프런트엔드는 기존 5174 Vite로 확인했다. Finance 프로젝트 파일이나 프로세스는 조작하지 않았다.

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

## 2026-12-02 — 기업별 분석 Context 및 데이터 출처 계약
- `company_analysis_settings` 추가: 기업별 세부 업종, 산업 템플릿, KPI 목표, 위험 기준, 데이터 사용 범위 저장.
- 공통 Context API와 INTERNAL/ERP/EXTERNAL 출처 메타데이터·계산 provenance 계약 추가. ERP는 미연결 provider로 표시하고 시연 ERP provider는 생성 데이터로 명시.
- 한빛세미텍 시연 목표는 저장 설정이 없을 때만 Context에서 시연 기본값으로 제공하며 실제 사용자 설정을 덮어쓰지 않는다. 설정 저장은 규칙 분석 파이프라인을 실행하지 않는다.
- 마이그레이션 `c82a4e1b79d0`은 새 설정 테이블만 추가하며 현재 로컬 SQLite에는 적용하지 않았다. 목표·권한·출처 단위 테스트 3건과 프런트엔드 빌드 통과.

## 2026-12-02 — 한빛세미텍 ERP 시연 원천 데이터
- `demo_data/generate_hanbit_erp_demo.py`에 고정 시드·검증 기반 명시적 생성기를 추가하고 `--write`로 `hanbit_semiconductor/v1` 패키지를 생성했다. 주문·납품·현금/채권채무·구매/재고/BOM·생산/품질·인력/설비·외화노출 등 32 데이터셋. 기존 제품/거래처/원자재 명칭을 참조하고 기존 DB 행은 쓰지 않는다.
- manifest에 기간, 필드, 단위, 관계, 원천 `ERP/demo_erp/generated_data=true`, SHA-256을 기록. 저현금 시나리오는 원천 현금흐름 이벤트에서 검증하며 KPI 결과를 하드코딩하지 않는다. 미래 건은 확정/예정/계획 상태로 명시하고 외화 계약에 환율을 만들지 않는다.
- 읽기 전용 provider/API `GET /api/erp/demo/{area_key}` 추가. 인증된 활성 기업이 데모 한빛이고 `include_erp`와 `allow_generated_data`를 저장 설정에서 모두 켠 경우에만 반환한다. 운영 비활성, 기간·페이지 제한, 파일 무결성 검사 적용. Finance API·대시보드/KPI 계산은 변경하지 않음.
- `DEMO_DATA_INVENTORY.md`, `REQUIRED_REAL_DATA.md`, `ERP_DATA_MAPPING.md`, `DATA_REPLACEMENT_GUIDE.md` 작성.
- 기존 로컬 DB에는 Alembic revision 테이블이 없어 `c82a4e1b79d0` 및 다른 migration을 적용/강제 stamp하지 않았다. 사전 SQLite 백업은 `backend/data/dayribbon_backup_20261202_pre_erp_demo.db`에 보관(ignored). DB와 백업을 읽기 전용 대조해 financial_monthly 24, product_monthly 36, customer_monthly 60, material_purchases 36행과 행 해시가 서로 일치함을 확인했다.
- 드라이런 및 생성 후 manifest 검증, 생성 데이터 provider/설정·인증 테스트 포함 핵심 pytest 6건 통과. Python compile 및 `git diff --check` 통과. 로컬 DB에는 앱을 시작하지 않았고 migration/seed도 실행하지 않았다.

## 2026-12-02 — 4-A 검증 진행 중
- 생성 JSON의 파일별 데이터셋 건수를 확인하고 현금 이벤트를 독립 합산했다. 가용 현금 32억원, 이벤트 기준 최저 -30.82억원(2027-03-01), 10억원 미달 2027-01-18, 0원 미달 2027-01-25. 외화 미환산 및 제안 투자 포함이므로 확정 전망이 아니다.
- `VersionedDemoERPProvider.fetch()`는 직접 호출 시 기업 ID만 검사하고 생성 데이터 허용 설정과 운영 환경을 검사하지 않는다. API 라우터에는 검사 조건이 있으나 provider 직접 호출 차단 요구는 미충족이다.
- 4-A의 상세 정합성 검사, 로컬 DB 스키마 대조 및 임시 DB API 검증은 미완료다. 데이터나 DB는 수정하지 않았다.

## 2026-12-02 — 4-A 잔여 검증 및 접근 정책 보완
- VersionedDemoERPProvider의 fetch/availability가 서버 DB의 활성 사용자·기업 소속·데모 기업·기업 데이터 사용 설정 및 운영 모드를 공통 검사하도록 변경했다. API는 같은 provider 검사를 사용한다. 인증·설정·직접 호출·타 기업·운영 차단 및 격리 DB API 포함 핵심 테스트 6건 통과.
- 일말 현금흐름 3가지 시나리오와 수주·재고·생산 원천 일부를 [ERP_VALIDATION_4A.md](ERP_VALIDATION_4A.md)에 기록했다. 기존 일중 중간 잔액 -30.82억원과 일말 잔액 -29.32억원 차이를 명시했다.
- 외화 채권 FX-AR-DEMO-001과 SO-FUT-03의 고객/통화 불일치, BOM 소요량 정수 절삭 및 미래 주문 확정 시점 모호성을 발견하여 원천 데이터는 수정하지 않았다. 영역 간 전체 정합성 및 로컬 서버 API 실호출은 미완료다.
- 기존 SQLite와 사전 백업의 4개 테이블 행 전체가 일치한다. 임시 복제본에서 설정 테이블만 생성하고 기존 행 보존을 확인했으나 Alembic 버전 이력 부재로 기존 DB에는 적용하지 않았다. 테스트 API는 격리 SQLite에서 호출했다.

## 2026-12-02 — 4-A BOM·외화 참조 보완
- v3 시연 패키지 생성: BOM 소수 소비량과 구매 포장 단위 구분, 미래 확정일 구분, 생산 완료 예정일, 외화 채권과 USD 주문 참조 수정. v1/v2는 보존. provider는 v3 조회.
- 원화 수주잔고 42.9398억원, 30일 납기 18.47억원 재검증. 현재고 기반 계획 시뮬레이션의 동박 최초 부족은 2026-12-28 33 kg. 예약 연결 부재와 설비 능력 부재로 실제 납기 지연 확정 불가.
- 격리 테스트 5건 통과. 실제 로컬 서버는 포트 8000 PID 12832의 명령줄을 OS 권한으로 확인할 수 없어 실행하지 않았다. 기존 SQLite 및 Finance는 변경하지 않았다. 상세와 4-A 미완료 항목은 `ERP_VALIDATION_4A.md` 참조.

## 2026-12-02 — 4-A 예약 및 HTTP 검증
- v4에서 예약을 생산 소요별로 배분하는 시연 가정과 인건비 상세 전용 표시를 추가했다. 현재고 기준과 가용재고 기준의 중복 차감 없는 계산 및 예약 합계를 확인했다.
- 8010 포트와 임시 SQLite 복제본으로 로그인, Context, 설정 저장, ERP 조회를 실제 HTTP 200으로 검증했다. 서버 종료 후 8010 LISTEN 없음. 임시 DB 파일 삭제는 Windows 파일 잠금으로 실패했다.
- 관련 핵심 pytest 6건 통과. 생산능력 부재로 정확한 지연일은 미산출이며 기존 DB migration은 보류한다. 4-B는 시작하지 않았다.

## 2026-12-02 — 4-B-1 공통 계산 진행 중
- `management_calculations.py`에 원화 현금흐름 세 시나리오와 확정 수주잔고 계산을 추가하고, v4 provider의 권한 검사 및 Context 설정을 사용하는 `GET /api/management-analysis/summary`를 추가했다. 외화 미환산 현금 전망은 partial로 표시한다.
- v4 기반 기본 전망 최저 -24.82억원과 확정 원화 수주잔고 42.9398억원을 독립 검증값과 비교했다. 해당 함수와 API·provider 테스트 4건 통과.
- 재무·제품·거래처·예약재고·생산·외화 계산 및 Finance 입력 인터페이스는 미구현이다. 기존 KPI 서비스는 최신 월을 사용해 기준일 중간 월 처리 차이가 있어 아직 재사용하지 않았다. 4-B-1은 미완료다.

## 2026-12-02 — 4-B-1-B 재무·영업 및 출처별 조회
- 공통 조회에서 활성 기업 소속을 확인하고 내부/ERP 데이터 사용 설정을 각각 적용한다. ERP 미허용·미연결 또는 조회 오류에도 내부 재무 결과를 별도 반환하며, 운영 시연 차단은 기존 provider 정책을 따른다.
- 기준일에 종료된 월만 내부 재무·제품·거래처 계산에 사용하고 현재 월 전체 입력은 별도 기간 자료로 표시한다. 기존 KPI 서비스의 Decimal 변환·나눗셈·전월/전년 증감 산식을 재사용한다. 일치하는 ERP 손익 보완이 허용된 경우에만 순이익을 보완하며 생성 출처를 전파하고 인건비를 중복 합산하지 않는다.
- 확정 월별 수주, 계획 주문, 30일 납기, 고객별 월간 변화, 실제 납품 납기 준수율을 통화별로 제공한다. ERP 수주잔량과 현금은 원천 스냅샷 기준일에만 계산한다.
- 격리 pytest 8건 통과: ERP 비허용·오류에도 내부 분석, 타 기업 분리, 0/결측 구분, 월 중간 기준일, 산식, 확정·계획 분리, 기존 현금·수주 기대값 및 출처 확인. 재고·생산·외화 공통 계산은 후속 작업이다.

## 2026-12-03 — 4-B-1-C 재고·생산·외화 계산
- 공통 서비스에 ERP 영역별 재고·발주·소요 및 확정/계획 시나리오, 제품 생산·품질 및 설비 가동률, 통화별 계약 노출·13주 결제 일정을 연결했다. 기존 provider 정책, 기준일 제한과 출처·생성 여부를 유지한다.
- v4 기준 계획 수요에서 M02 첫 부족 2026-12-28 33kg, 구매 포장 단위 올림 필요량 680kg. M01/M03은 해당 기간 실제 부족 없음. 이는 예약된 타 계획의 전용 제한과 생산능력을 반영하지 않은 부분 분석이다. M01 2 lot와 M02 20kg의 현재 안전재고 부족은 별도 표시한다.
- 생산계획 달성률 P01/P02/P03 약 91.75%, 수율 99.11%/98.92%/98.72%, 설비 가동률 84.94%. OEE와 지연일은 미산출. USD 계획 채권 1,425,500, 확정 구매 발주상 예정 지급 280,000을 구분한다. 발주는 회계상 확정 채무와 구별하며 환율·헤지 후 순액은 미산출이다.
- `ExchangeRateInput`은 값·통화쌍·기준일·관측 시각·출처·상태를 받는 4-B-2 연결용 구조이며 이 단계에서는 환산하지 않는다. v4의 M01 과거 기초재고가 음수인 점은 미해결 원천 품질 문제로 기록한다. 재고 전망은 현재 스냅샷 기준이며 과거 기초재고를 신뢰할 수 없다.
- 신규 핵심 pytest 3건: 예약·소수 BOM·입고·부족, 생산·외화 기대값, API 출처와 ERP 비허용 시 내부 결과 확인. Finance 실연동과 정확한 생산능력·납기 지연 계산은 후속 작업이다.

## 2026-12-03 — 4-B-1 최종 마무리
- 공통 API 현금 시나리오에 원천 대출 상환, 채권 회수, 채무 지급, 기타 지급 일정을 추가했다. 기존 일별·주별 잔액, 미달일, 부족일 및 추가 유동성 계산을 유지하고 외화 현금흐름 제외를 표시한다.
- M02 구매 필요량 근거를 응답에 기록: 최초 부족 33kg, 13주 내 최대 부족 679.5kg, 포장 단위 1kg, 부족 보충만 적용한 구매량 올림 680kg. 안전재고까지 회복하는 추가량 759.5kg은 별도이며 680kg에는 포함되지 않는다.
- 음수 M01 기초재고는 과거 재고 분석 제한으로 표시하고, 현재 스냅샷 계획은 유지한다. 예약 재고의 타 계획 전용 제한이 반영되지 않는 가정도 응답에 명시한다.
- 자금 일정 및 M02 산출 근거/재고 제한의 신규 핵심 테스트 3건 통과. 내부·ERP·Finance 연결 입력 및 외부 공급 데이터의 미확보로 일부 결과는 partial/unavailable이다. 4-B-1 구현 범위를 완료 처리; 미지원 분석은 생산능력 기반 지연일, 과거 재고회전, 환율 적용이다.

## 2026-12-03 — 4-B-2-A Finance 시장 데이터 연결
- 기존 Finance 공식 시장 API 프록시 계약을 재사용하는 `FinanceMarketProvider`를 추가했다. 지표 카탈로그·시계열·기준일 이하 최신값·USD/KRW 카탈로그 기반 시계열 조회, timeout/error/unavailable/stale 상태를 제공한다.
- 공통 summary에 전체 지표 카탈로그, 시점 기준 지표, 환율 입력값, 뉴스 미연결 상태를 추가했다. Finance 조회 실패는 내부·ERP 응답을 막지 않으며 환율은 노출 계산에 적용하지 않는다.
- Finance 저장소 API 규격은 읽기 확인했으나 로컬 실제 데이터 연결 상태와 대표 관측값은 검증 미완료다. Finance 설정/데이터 파일은 수정하지 않았다. 4-B-2-A 대표 지표 비교 테스트를 추가 검증할 필요가 있다.


## 2026-12-03 ? 4-B-2-A Finance ?? ??
- ???? ???? ???? ????? ?? `http://127.0.0.1:8002`??, Finance ??? ?? ???? ????. ?? ?? `/api/finance/official-events/indicators` ? `/market-history/catalog` ?? ?? ??(WinError 10061)? ????. ??? ??/?? ????, ?? ???, ?? ??? ?? ??? ???? ??? 4-B-2-A ???? ?? ??? ????. Finance ??? ?? ??? ???? ???.
- Provider ????? ?? ??? ????? ??? ?? ???? ????? ????? ????. ?? ???? ??? ???? ? ??? ?? ???? ?? ??? ?? ?? ?? ?? ??? ??? ????. ?? ?? ?? ????? ?? ??? ????, Company Context? ??/??/???/??/??? ?? ?????? ????????? ???? ????. ?? ??? ?? ???? ???? ?? ????? ????? ???.
- provider cutoff???/????? ?? ?? ? ?? ??? ?? ??? 4? ??. ?? Python ???? SQLAlchemy? ?? ?? ??? import ????, ???? `backend/.venv`?? ?? ???? ?? ??? ????.
- ???: Finance API ?? ???? ?? ???? ? ??/??/???/?? ?? ??? ??, ????? ?? ??? ???? ??. ?? ???? 4-B-2-A ??? ??? ? ??. ??? not_connected ??.

## 2026-12-03 — 4-B-2-A Finance 연동 최종 마무리
- `C:\ajb\git\finance\docs\FINANCE_API_INTEGRATION_GUIDE.md`와 Finance API 코드를 읽기 전용으로 확인하고, `/api/finance/official-events` 실 API를 조회했다. 실시간 응답은 지표 31개, 저장 시장 카탈로그 11개였다. KOSPI/KOSDAQ은 별도 `market-series/{market}` 응답으로 조회했다.
- USD/KRW는 `indicators/USD_KRW/series`로 연결했다. 2026-12-03 기준 1,331.1 KRW per USD, 관측일 2026-11-19, BOK_ECOS이며 14일 경과로 stale 표시한다. 금리 KR_GOV_3Y 3.736% (2026-11-18, BOK_ECOS), WTI_FRED 89.53 USD/barrel (2026-11-17, FRED/EIA), SP500 7,323.63 points (2026-11-18, FRED), KOSPI 5,137.89 및 KOSDAQ 684.81 (2026-11-19, KRX Open API), 제조업 생산지수 126.9 (2026-09-01, BOK_ECOS)를 원천 응답과 Provider에서 대조했다. 관측값은 최신 실시간값으로 간주하지 않는다.
- Provider에 요청 단위 응답 캐시, 주기별 데이터 경과일/상태, 원천 필드 보존, USD_KRW 단위 정규화, null/gap 제거 및 기간 필터를 반영했다. 요약 API의 불필요한 31개 시계열 호출을 제거하고 기준일보다 최신인 항목만 과거 시계열을 조회한다. KOSPI/KOSDAQ 별도 항목을 API 응답에 포함한다.
- 한빛세미텍 Context 기준 직접 관련 지표는 USD_KRW(외화 결제 비중 설정), 간접 참고는 제조업 생산·설비투자, 국가 수출입 총계, CPI/PPI/GDP, 금리와 대표 지수다. 국가/거시 지표를 기업 거래 실적으로 간주하지 않으며, 구리·동박 구매 가격에 대응하는 Finance 지표는 없다.
- 관측일은 발표일이 아니며 vintage도 없어 엄밀한 과거 시점 재현은 불가하다는 제한을 응답에 추가했다. 뉴스는 `not_connected` 유지, 환율 및 시장 영향 계산은 미구현이다.
- Provider 및 요약 API 오류 격리 관련 대상 테스트 6건 통과. Finance 파일/DB/설정, 기존 DB 및 TiDB는 변경하지 않았다. 4-B-2-A 실 API 연결 검증 완료; 최신 데이터 수집 및 종합 영향 계산은 후속 범위다.
## 2026-12-03 — 4-B-2-B 종합 계산 엔진
- `management_sensitivity.py`를 추가하고 `GET /api/management-analysis/summary`에 `integrated_impacts`를 연결했다. 기존 원화 cash forecast, foreign exposure, inventory, Finance related indicators를 재사용한다. 기존 `cash_flow` 응답은 유지한다.
- 관측 USD/KRW 1,331.1 (2026-11-19, stale)을 기준 환산 가정으로 표시했다. FX-AP-DEMO-001 USD 280,000은 372,708,000 KRW, FX-AR-DEMO-001 USD 1,425,500은 1,897,483,050 KRW다. 각각의 원천 ID·결제일·상태를 보존하고 -10/-5/0/+5/+10% 민감도와 확정/계획 분리 현금흐름을 반환한다. 기존 원화 이벤트 source와 중복되는 외화 exposure는 제외한다.
- v4 대출 LOAN-DEMO-001은 고정 시연금리 4.2%, 잔액 1,800,000,000 KRW, 기존 상환표 이자 18,000,000 KRW다. 고정 계약이므로 시장금리 충격의 계약 영향은 0으로 표시하며, 변동금리 계약 재산정은 계약 기준금리·가산금리·재산정 조건이 없어 미산출한다.
- 자재 민감도는 기존 구매 필요량과 최신 저장 구매단가 기준 ±10% 시나리오로 제공한다. 외부 유가/금속 지표를 실제 구매단가 변동으로 직접 적용하지 않는다. 현재 분석의 구매필요량이 0이면 비용 영향도 0이며, 가격 연동 계약/동박 전용 지표가 없는 제한을 명시한다.
- Finance 관련 지표는 관측 수준, 직전 관측 대비 수준 변화, 단위·주기·관측일·관련성·stale 상태로 제공한다. 지수 변화율을 기업 성장률로 해석하거나 매출/수주를 예측하지 않는다. USD 외 통화는 해당 통화쌍 환율 확보 전까지 미환산이다.
- 대상 테스트 6건 통과: API 연결 및 원화 분석 보존, USD 환산/민감도, 확정·계획 현금흐름 분리, 고정금리 처리, 구매 민감도, Finance 오류 시 내부 분석 유지. 전체 테스트는 수행하지 않았다. UI 및 Finance 프로젝트는 변경하지 않았다.
- 4-B-2-B 계산 기반 구현 완료. 제한: USD 외 환율, 변동금리 계약정보, 원자재 가격 연동 조건, 과거 Finance vintage는 미확보. 데이터가 있는 분석은 partial로 제공한다.- ERP v4 구매 필요량 재사용 확인: M02 680 kg × 최근 저장 매입단가 45,000 KRW/kg (PO-FUT-CU-KRW, 2026-12-01) = 기준 30,600,000 KRW. ±10% 단가 가정은 27,540,000~33,660,000 KRW이며 실제 시장가격 전망으로 해석하지 않는다.
## 2026-12-03 — 5-A 경영 대시보드 UI
- 기존 `/api/dashboard` 데모 응답 의존 화면을 공통 `/api/management-analysis/summary` 및 기업 `/api/company/analysis-context` 기반으로 교체했다. 기준일 조회, 새로고침, 8개 KPI와 설정 목표, 계산 결과 기반 브리핑, 13주 현금흐름의 확정/기본/투자/외화 포함 시나리오, 예상일·위험 근거 목록, 12개월 완료월 재무 추이 및 비용 구성을 연결했다.
- 데이터 상태, 생성 여부, Finance 관측일 안내, 원천 오류/미확보, 완료되지 않은 월 전체 자료 안내를 표시한다. 비어 있는 값은 0으로 대체하지 않으며 계산 엔진·백엔드 API는 변경하지 않았다.
- 대시보드 전용 반응형 스타일과 패널/KPI/상태/빈 상태/툴팁 컴포넌트를 구현하고, Power BI·Tableau·TradingView·Dataminr·AlphaSense 공개 기능 설명에서 KPI·분석 계층·기간/시나리오·위험 우선순위 원칙을 반영했다. 상세 규칙은 `docs/UI_DESIGN_GUIDE.md`에 기록했다.
- `frontend` `npm.cmd run build` 통과. Vite 청크 크기 500KB 초과 경고가 남음. localhost 실제 로그인 세션의 1440px 화면을 이 환경에서 확인하지 못해 브라우저 시각 검증은 미완료다. 기존 로컬 서버를 종료하거나 재시작하지 않았다.

## 2026-12-03 — 5-A 화면 품질 보완
- 브리핑 대비, KPI 숫자, 현금 핵심 수치, 위험 강조 및 비용 가독성을 개선했다. KPI 목표 대비 비율을 표시한다.
- 권한 검사를 통과한 ERP 시연 원천 메타데이터의 스냅샷 날짜를 기본 요청일로 사용한다. 수주 미확보를 0으로 표시하던 오류, 값 미확보 시 목표 미달 표시, 재무 추이 기간 오류를 수정했다.
- 프런트엔드 빌드 통과. 인증된 실제 화면 검증과 사용자 최종 디자인 평가는 아직 필요하다.

## 2026-12-03 — 대시보드 조회 분리 진행
- summary에 include_external=false 옵션을 추가하여 내부·ERP 응답에서 Finance 요청을 생략하고, UI가 해당 결과를 먼저 표시한 뒤 기존 전체 summary로 외부 결과를 별도 조회한다. 기준일 변경 시 이전 응답을 무시한다.
- 목표 미확보 판단, 납품 건수 미확보, 재무 추이 기간 및 깨진 추이 문자열을 수정했다. ERP 스냅샷은 기존 권한 확인 API를 통해 조회한다.
- 프런트엔드 빌드 통과. 외부 조회가 내부 계산을 다시 실행하며 요청 간 캐시, 응답 시간 및 인증된 화면 검증은 미완료다. 성능 목표 충족 여부는 확인되지 않았다.

## 2026-12-03 — 경영 분석 성능 계측 및 재사용
- 격리 SQLite + 인증 fixture에서 서비스 직접 호출을 계측했다. 변경 전 내부 0.0549초, Finance 포함 12.0543초. Finance 실제 HTTP 9회: indicators 0.962초, 과거 환율 시계열 5회 합계 약 5.07초, 시장 카탈로그 4.173초, KOSPI/KOSDAQ 합계 1.759초. summary는 매번 계산했으며 run_pipeline의 AnalysisJob 중복 방지는 이 경로와 별개였다.
- 내부 결과 및 ERP grouped 원천을 최대 8개/30초 메모리 캐시로 재사용한다. 키에 DB URL, SQLite 본체/WAL 변경 시각·크기, 기업·사용자·활성 상태, 현재 membership 검사, 기업 설정·프로필, 요청 기준일, ERP 파일 버전과 운영 정책을 포함한다. SQLite 변경은 즉시 키 무효화, 기타 DB는 최대 30초 TTL이다. refresh=true는 내부 재계산을 수행한다.
- 외부 조회에서 이미 계산된 내부 결과와 grouped 원천을 재사용한다. Finance HTTP는 최대 64개/분 단위 캐시(오류 상태 포함), 개별 timeout 2초, 독립 호출 최대 3개 병렬, 자동 재시도 없음. 관측일과 stale 상태는 그대로 보존한다. 전체 시계열의 과거 기준일 fallback은 유지되어 추가 지표 수에 따른 최초 비용 제한은 아직 남는다.
- 프런트 초기 ERP 별도 스냅샷 요청을 제거하고 서버 기본 기준일을 사용한다. 초기 분석 요청은 Context/내부 summary/외부 summary 3개(기존 스냅샷 포함 4개). 새로고침 시 내부 refresh=true, 요청 ID로 날짜 변경 응답 혼입 차단. 브라우저 실제 네트워크·렌더 시간은 미측정이다.
- 최종 서비스 직접 계측: 내부 최초 0.0877초, 반복 0.0200초, Finance 포함 최초 7.2072초, 반복 0.0965초. Finance 실제 HTTP 최초 9회, 반복 0회(Provider 함수는 캐시 접근). 카탈로그 타임아웃은 timeout 상태로 보존한다. 동일 서버 HTTP/브라우저 수치가 아니며 운영 성능으로 일반화하지 않는다.
- 핵심 기존 테스트 7건 통과, 마지막 오류 캐시 보완 후 실 Finance 계측 테스트 1건 통과. 프런트 build 통과(800KB 청크 경고). 정상화된 장기 실행 서버 검증은 재시작 승인 후 필요하며 서버를 종료하지 않았다.
- 제한: 구간별 SQL/직렬화 및 실제 브라우저 렌더 상세 계측, Finance 전체 시간 예산, 동시 동일 Finance 요청 single-flight, Render 다중 worker 캐시 공유는 미구현/미검증이다. 기존 DB 변경·TiDB·Finance 수정 없음.

## 2026-12-03 — 5-A-1 상단 코드 복구
- 손상된 브리핑 한글 문자열을 복구하고 직접 자식 3개 구조 및 콘텐츠 너비 기반 배치를 적용했다. 카드 상단 파란 테두리와 중복 콘텐츠 padding을 제거했다.
- Dashboard 문자열 확인 및 프런트 빌드 통과. 인증된 실제 브라우저 검증은 수행하지 못했다.

## 2026-12-03 — ERP 대시보드 스냅샷 확인
- v4 manifest와 원천 JSON 6개의 SHA-256 무결성 확인. 로컬 설정으로 읽은 SQLite에는 한빛세미텍 기업 ID 1이 있으나 company_analysis_settings 행이 없어 ERP 사용 허용이 기본 false이다. Provider는 시연 ERP 및 생성 데이터 허용을 요구하므로 설정이 없으면 403으로 차단된다. 실제 실행 프로세스의 환경은 확인하지 못해 화면 오류의 단일 원인으로 확정하지 않는다.
- 허용된 ERP 원천 기준일을 summary에 제공하고 사용자가 선택한 날짜와 다르면 해당 기준일을 유지하면서 원천 날짜와 미확보 이유를 표시한다. 데이터나 권한 설정을 자동 변경하지 않았다.
- 격리 인증 API 테스트 및 Provider 권한 테스트 4건 통과. 기본 스냅샷, 가용 현금 32억원, 원화 수주잔고 42.9398억원, 30일 납기 18.47억원, 생산계획 달성률 약 91.75%, 기본 현금 최저 -24.82억원 및 재고 존재를 확인했다. 실제 실행 서버 검증 및 설정 확인은 미완료.

## 2026-12-03 — 5-A-2 KPI 카드
- 기존 summary 응답을 사용해 KPI 8개에 선형 아이콘, 목표 진행률, 기간·원천·생성 상태와 영업이익 미니 차트를 적용했다. 월중 수주 목표는 진행 중으로 표시한다.
- 프런트엔드 빌드 통과. 인증된 실제 화면의 반응형 배치 및 수치 확인은 미수행이다.

## 2026-12-03 — 5-A-3 현금흐름 및 경영 이슈
- 현금 시나리오 선택, 일별 차트·최저점 및 4개 현금 수치와 실제 이슈 목록을 기존 summary 응답에 연결했다. 기존 API 호출 구조는 변경하지 않았다.
- 프런트 build 통과 및 격리 인증 ERP 스냅샷 테스트 1건 통과. 실제 브라우저 시나리오 전환과 화면 검증은 미완료다.

## 2026-12-03 — 5-A-4 재무 분석 화면
- 재무 추이를 매출 막대·영업이익 선과 좌우 축으로 표시하고 비용 도넛 및 제품·거래처 비교 막대를 추가했다. API 호출 및 백엔드는 변경하지 않았다.
- 프런트 build와 기존 완료 월 처리 테스트 1건 통과. 인증된 브라우저의 차트·탭·반응형 검증 및 실제 시연 수치 비교는 미완료다.

## 2026-12-03 — 5-A-5 최종 보정
- 금액 표시 정밀도, 실제 현금 위험 브리핑, 현금 차트 눈금, 재무 범례, 비용 도넛 배치 및 제품 수익률 범위를 보정했다. 기존 API 호출과 시나리오 데이터를 유지한다.
- 프런트 build와 격리 ERP 기준일·수치 및 외화 시나리오 테스트 2건 통과. 인증된 실제 화면과 1920/1440/1280 배치, 상호작용 실측은 미검증이다.

## 2026-12-03 — 5-A-5 헤더 및 상태바 마감
- 데이터 상태를 브리핑 아래로 이동하고 날짜 선택·새로고침을 36px로 정렬했다. 재무 수치와 도넛 범례, 하단 4개 카드의 스타일을 정돈했다.
- API 조회 구조 변경 없이 프런트 빌드 통과. 인증 브라우저의 실제 정렬 및 반응형 검증은 미수행이다.

## 2026-12-03 — 5-A-6 KPI 및 차트 라벨
- KPI progress와 미니 차트를 공통 행에 배치하고 출처는 두 줄로 제한했다. 수주 진행 문구와 100% 막대 상한을 유지하고 USD/KRW 단위를 원/USD로 명확히 했다.
- 현금 차트는 일별 실제값과 1·2·5 단위 눈금, 재무 차트는 월별 좌우 축 및 실제 범례, 비용·수익성은 기존 계산을 유지한다. build 통과. 인증된 브라우저의 픽셀 정렬과 실제 시연 데이터 시각 검증은 미수행이다.

## 2026-12-03 — 6-1 공통 KPI 종합 화면
- 5-B 내부 운영 상세와 6단계 KPI를 통합한다. KPI 페이지가 include_external=false summary와 기업 Context를 사용하며 URL tab/as_of, 기준일·목표 및 ERP 상태를 표시한다. 탭 전환은 조회하지 않는다.
- 기존 16개 KPI 보존 및 배치: 재무(매출·영업이익·순이익·영업이익률·순이익률·전월/전년 매출 성장·비용 증가·부채비율·유동비율·제조원가), 구매(원자재 구매비·재고회전), 판매(수출·수입 비중), 자금/외화(외화 결제 비중). 공통 엔진 제공 재무 수치를 연결하고 나머지는 기간 및 정의 확인 후 상세 탭에 연결한다. 기존 KPI API와 위험 점수 로직은 유지한다.
- 기존 KPI API는 최신 월 자동 선택으로 미완료 월을 포함할 수 있으며 외화 결제 비중은 구매 통화 또는 프로필 정의를 사용한다. 기존 위험 평가는 별도 점수·등급이며 이번 종합 화면 대표 위험으로 사용하지 않는다.
- 프런트 build 및 ERP 스냅샷·완료월 테스트 2건 통과. URL 탭·기준일, 브라우저 렌더 및 실제 화면 수치 비교는 미검증. 상세 5개 탭과 미연결 표준 KPI는 후속 단계로 남는다.

## 2026-12-03 — 6-2 재무·수익성 상세
- KPI financial 탭에 재무 KPI, 12개월 추이 및 현 목표 기준선, 비용과 전월 비교, 제품 수익성·거래처 집중도 및 표준 KPI를 연결했다. Finance 호출과 신규 API 요청은 없다.
- 공통 재무 응답에 직전 완료 월 원천 비용·매출·영업이익, 월별 영업이익률, 비용 성장률을 호환 방식으로 추가했다. 양쪽 월의 매출-비용과 실제 영업이익이 일치하고 시각화가 가능한 경우만 워터폴을 표시한다. 그 외 비용 비교 또는 미확보를 표시한다.
- 핵심 완료월·ERP 보완 테스트 2건과 프런트 build 통과. 인증된 브라우저의 차트, 정확한 시연 수치 및 레이아웃은 미검증. 백엔드 실행 프로세스가 자동 반영되지 않으면 재시작이 필요하다.

## 2026-12-03 — 6-2 재무 기준일 및 워터폴 확인
- 워터폴 각 막대와 tooltip에 실제 시작·종료 이익과 부호 있는 증감액을 억원으로 표시한다. 검증된 기존 회계 관계 및 fallback은 유지한다.
- 격리 인증 API 동일 기업·설정에서 2026-12-02와 2026-12-03 모두 2026-11 완료 월, 순이익 455,458,797원 및 순이익률 약 4.5587%였다. 월별 ERP 손익 보완은 원천 ID·매출·영업이익 일치 및 데이터 사용 정책에 의존한다. 사용자가 본 차이는 격리 조건에서 재현되지 않아 실제 기업 설정·서버 버전·응답 확인이 필요하다.
- 현금·수주·재고·생산 스냅샷은 원천일에만 계산하며, 완료 월 재무는 기준일까지 끝난 월을 사용한다. 시연 ERP 보완 원천이 스냅샷보다 이전 날짜에 사용되던 경로는 기준일 검사로 차단했다. 전월·당월의 매출-재료비-인건비-기타-영업이익 차이는 각각 0원이었다.
- 기업 설정의 산업·세부산업과 기존 템플릿을 활용하는 KPI Registry 및 산업별 KPI Template을 후속 설계에 반영한다. 지표 정의·단위·산식·기간·데이터 상태를 공통 등록하고 산업별 적용과 기업별 설정을 분리한다. 이번 단계에서 구현하지 않았다.
- 격리 API 기준일·미래 차단 테스트 및 내부 단독 테스트 2건, 프런트 build 통과. 실제 브라우저 워터폴 라벨과 실행 중 서버의 서로 다른 화면 상태는 미검증이다. 백엔드 재시작이 필요하며 기존 서버는 종료하지 않았다.


### 6-7 ?? UI ?? ??
- KPI ???, ?? ??, ? ?? ??, ?? ??, ?? ?? ???, ?? ??? ?? ??? ?? ? ??.

## 2026-12-04 — 6-2 ERP 로딩 장애 확인 및 회귀 검증

- 사용자가 확보한 기존 응답의 `erp_snapshot_as_of: null`과 전 영역 `error` 조합은 `management_analysis.py`의 ERP provider 초기화·가용성 검사 예외 처리 경로와 일치한다. 실제 예외 유형은 확인하지 못했다. 8000번 리스너는 Uvicorn PID 22860이며 가상환경 실행 PID 24244의 자식이다. 8000 직접 요청과 5174 프록시 요청은 같은 서버 로그에 기록되었으며 인증 없는 요청은 401이었다.
- 로컬 SQLite를 읽기 전용으로 열어 한빛세미텍의 ERP·생성 데이터 허용 상태를 확인했다. 기존 v4 원천 파일 6개의 해시가 manifest와 일치했고 모든 영역을 읽었다. 로컬 원천으로 장애가 재현되지 않아 서비스 코드는 변경하지 않았다.
- 실제 v4 파일을 사용하는 인증 summary 통합 테스트를 보강해 통과했다. 12월 2일 매출 99.91억원, 영업이익 5.99억원, 영업이익률 약 6%, 순이익 455,458,797원(4.56%), 현금 32억원, 신규 수주 18.47억원, 잔고 42.9398억원, 생산 달성률 약 91.75%, 납기 100%, 안전재고 미달 2개, 최저 현금 -24.82억원과 추가 유동성 34.82억원을 확인했다. 12월 1일은 순이익 보완 미적용, 12월 3일은 동일 완료 월의 순이익 보완 유지와 일별 ERP 스냅샷 미확보를 검증했다.
- 실행 서버의 인증된 ERP 응답과 기존 브라우저 오류의 traceback은 추가 확인이 필요하다. 이번 변경으로 인한 재시작은 필요하지 않다.

## 2026-12-04 — 6-3 판매·수주 분석
- 공통 summary 응답을 재사용하는 판매·수주 탭을 구현했다. 월별 KRW 확정 수주와 계획 수주, 설정 목표, 잔고 및 30일 납기 구성을 표시하며 확보되지 않은 실제 납품 금액과 제품별 수량은 미확보로 표시한다.
- 실제 v4 기반 2026-12-02 지표 및 2026-12-01/03 스냅샷 차이를 통합 회귀 테스트에서 확인했다. 회귀 테스트 1건과 프런트엔드 build 통과.

## 2026-12-04 — 6-3 판매·수주·납품 보완
- 기존 주문·라인·납품 원천을 이용해 summary 판매 값에 주차별 확정 납기 금액, 거래처명별 수주잔고, 제품별 확정액·잔고·납품 수량의 계약 단가 환산액, 월별 납품 환산액과 정상·지연 건수를 추가했다. 계획 주문은 확정 주문에 포함하지 않는다. 납품 환산액은 회계 매출로 표시하지 않는다.
- KPI 판매 탭에 목표 기준선, 주차별 납기 차트, 거래처·제품 상세와 납품 추이를 연결했다. v4 통합 회귀 테스트 1건 통과, 데이터 있음/없음 React SSR 확인, 프런트 build 통과. ERP 수주 원천에 제품별 남은 수량 및 개별 일정은 확보됐으나, 별도 인식 매출 금액은 원천에 없어 미확보다.
- 백엔드 summary 응답 변경으로 백엔드 재시작 필요.

## 2026-12-04 — 6-4 구매·재고 분석
- 기존 inventory/BOM 분석을 유지하고 summary에 원천 발주액·공급업체명·기준일 재고 평가액·확정 입고 주차별 금액을 추가했다. KPI 구매·재고 탭에 월별 구매, 공급업체, 품목별 현재·예약·가용·안전·입고 수량, 13주 확정/계획 수요 전환, 구매량·반올림·비용·리드타임 기반 권장 발주일을 연결했다. 통화 및 품목 단위는 분리했다.
- v4 통합 API 회귀 테스트 1건 통과. 확인값은 재고자산 578,600,000원, M01/M02 안전재고 미달 2 lot/20kg, M03 미달 없음. 동박 계획 수요 부족 2026-12-28 33kg, 최대 679.5kg, 포장 단위 구매 680kg. 확정 수요 기준 실제 부족 없음. 데이터 있음·없음 React SSR 및 프런트 build 통과.
- 구매액은 발주 원천 금액으로 실제 회계 매입 인식액과 다를 수 있다. 구매 계획 발주, 현재가 기반 비용, 확정 입고 지연은 원천 범위 부족으로 미확보한다. 백엔드 수정으로 서버 재시작이 필요하다.

## 2026-12-04 — 6-4 구매·재고 화면 필드 연결 보완
- 실제 summary 필드 확인에서 재고 응답에 `material_name`이 누락되어 표, 선택 목록, 구매 의사결정 품목명이 공란으로 렌더링되는 원인을 확인하고 inventory 결과에 원천 자재명을 포함했다. 구매 summary 필드(`purchasing.value.inventory_asset_krw`, 구매 실적, 입고일정, 공급업체별 금액)는 v4 원천 기반으로 정상 생성되며 화면의 동일 필드 참조를 확인했다.
- 재고 전망은 기존 계산을 유지한다. 총현재고에서 시작하고 예약량은 계획 수요로 한 번 반영한다. UI에 총현재고·예약·가용 수량을 함께 표시하고 전망선을 총재고로 명시했다. 구매 결정에는 부족 해소량, 안전재고 회복량, 리드타임·단가 출처와 기준일이 지난 권장 발주일 상태를 표시한다.
- ERP 연결 전 시연 provider 사용 및 운영에서 자동 대체 금지 정책을 UI_DESIGN_GUIDE.md에 명시했다. v4 통합 테스트 1건, 데이터 있음·없음 React SSR, frontend build 통과. 백엔드 재시작 필요.

## 2026-12-04 — Finance 로컬 API 연동 준비
- 최신 `FINANCE_API_INTEGRATION_GUIDE.md`의 분리된 `financial_economic`·`industry` 목록, 기준 시작일/종료일이 있는 지표 시계열, 선택적 관세 카탈로그 규격으로 client를 보완했다. Finance 프로젝트 파일이나 DB에는 접근·수정하지 않았다.
- 기존 timeout 2초가 직접 원인이었다. 로컬 8002 API에서 필터 없는 지표 목록(1.76MB, 약 4.1초)과 시장 카탈로그(약 3.4초)가 timeout보다 오래 걸렸고, 구 client의 시계열 요청에는 필수 `start`/`end`가 없었다. timeout 설정을 `FINANCE_API_TIMEOUT_SEC`로 분리(기본 15초)하고 외부 호출을 단계별로 제한해 동시 요청 경합을 줄였다.
- 기업 분석 설정의 업종·제품·원자재·외화/대출 관심·선택 indicator ID를 이용해 지표를 선택하고, 반도체는 산업 지표 및 HS 8542로 연결한다. 등록된 교역국만 관세 카탈로그에 전달하며 1,845개 시계열 전체 목록을 받지 않는다. 명시된 HS 코드가 있으면 해당 코드를 우선한다.
- 실제 8002 API 및 로컬 기업 설정을 사용한 검증: 경제 48개·산업 15개 카탈로그, 선택 지표 25개, 2026-12-02 기준 모든 관측일이 기준일 이하, 무역 카탈로그 16개 관련 옵션. USD/KRW 1,331.1원(관측일 2026-11-19, BOK_ECOS)은 기준일 시점에 오래된 자료로 `stale` 표시. 시장 카탈로그 17개는 응답 정상, KOSPI/KOSDAQ은 해당 기준일에서 오래된 관측으로 `stale`. Finance 상태 `partial`은 이 오래된 관측값을 나타내며 내부 KPI/ERP 계산은 유지된다. API에서 발표일·빈티지 자료는 제공하지 않아 과거 발표정보 재구성은 미지원.
- ERP 통합 회귀 및 Finance 내부 계산 연계 테스트 2건 통과, Python 문법 검사 통과. final-project 백엔드만 기존 run.py/가상환경으로 재시작했고 HTTP 200 및 Uvicorn 시작 로그를 확인했다(부모 PID 32148, 8000 listener PID 31752).

## 2026-12-04 — 6-5 생산·품질 분석
- 생산 분석에 완료 월별 계획·실적·달성률과 제품별 누계, 양품·불량·재작업·폐기 및 수율·불량률을 추가했다. 품질 수량은 같은 제품·월의 생산수량과 검사 분모가 일치하는 경우만 계산한다. 설비 그룹·월별 계획/가동/비가동 시간 및 가동률, 확정·계획 수요를 구분한 향후 계획을 제공한다.
- KPI 생산·품질 탭에 6개 핵심 KPI, 월별 계획 대 실적/달성률, 제품별 생산·수율 목표 비교, 수율·불량률 추이, 설비 가동 추이 및 자재 부족 영향 계획을 연결했다. 단위별 생산량을 분리했고 구매·재고 분석의 자재 부족 계산을 재사용했다. 진행 중인 월은 월말 실적에서 제외한다.
- 2026-12-02 한빛세미텍 ERP v4 검증: 완료 월은 2026-11, 계획 달성률 P01/P02/P03 각각 약 91.75%, 수율 99.11%/98.92%/98.72%, 설비 가동률 84.94%. 제품별 생산계획 부족과 BOM 자재 부족 영향 계획이 응답에 포함된다.
- 불량 원인 분류, 비가동 원인, 정비 일정, 생산능력 및 OEE 산출용 성능 자료는 ERP v4 원천에 없어 미확보로 표시한다. `people_capex.json`도 확인했으며 부서별 인원·근무시간 및 투자 계획만 있고 설비능력·정비일정은 없다. 진행 월 생산 실적도 미확보다.
- ERP 통합 회귀 테스트 1건 통과, 원천 기반 데이터 있음·미확보 ProductionAnalysis React SSR 통과, frontend build 성공(기존 대형 번들 경고). final-project 백엔드만 재시작했고 HTTP 200과 시작 로그를 확인했다. 새 8000 listener PID 9292; Finance 및 프런트엔드는 재시작하지 않았다.
## 2026-12-04 — 6-6 자금·유동성 분석
- 기존 현금흐름 시나리오 및 외화 민감도 계산을 재사용하고 13주 주별 유입·유출과 유동성 요약(채권·채무 일정, 연체 구간, 대출 상환)을 추가했다. KPI 탭은 확정/기본/투자/외화 시나리오 선택에 맞춰 6개 현금 KPI와 일별·주별 전망을 갱신한다.
- ERP v4 기준 2026-12-02: 현금 32억원, 최소 운영자금 10억원; 확정 최저 12.98억원, 기본 최저 -24.82억원/추가 필요 34.82억원/운영자금 미달 2027-01-25/현금 부족 2027-01-28; 투자 포함 최저 -29.32억원/추가 필요 39.32억원. 2027-02-10 상환 원금 18억원 및 이자 1,800만원. USD 계획 수취 1,425,500, 확정 지급 280,000.
- Finance USD/KRW 실제 응답은 1,331.1원(관측 2026-11-19, BOK_ECOS, 기준일 대비 오래된 관측)으로 표시한다. 장부 AR/AP 잔액과 계약 일정은 별도 범위로 구분한다. 당좌비율, 회수·지급 기간, 현금전환주기는 평균 잔액/매출·매입 원천 부족으로 미확보이며, 미제공 만기·상대처 데이터는 생성하지 않는다.
- ERP 통합 회귀 및 외화 계산 테스트 2건 통과, 정상/미확보 LiquidityAnalysis React SSR 통과, frontend build 성공(기존 번들 크기 경고). 백엔드 수정으로 final-project 8000 서버 재시작 필요하며 서버 반영 확인은 재시작 후 수행한다.
- 후속 반영: final-project 백엔드 재기동 완료(8000 listener PID 32152, HTTP 200). 로그: `%TEMP%\dayribbon-final-ajb\backend-6-6-20261204-141755-output.log`, `%TEMP%\dayribbon-final-ajb\backend-6-6-20261204-141755-error.log`. ERP 통합 및 외화 시나리오 핵심 테스트 2건 통과; LiquidityAnalysis 정상/미확보 SSR 및 frontend build 통과.


## 2026-12-04 — 6-7 KPI 통합 검증 및 완성도 개선
- 공통 KPI Registry를 analysis context에 추가했다. 각 정의에 ID/표시명/정의/계산 참조/단위/출처/기간/주기/목표 방향/경고 기준/분석 영역/적용 범위와 기업 설정 목표를 연결했다. GENERAL·MANUFACTURING·SEMICONDUCTOR_MANUFACTURING에서 기존 계산 엔진·목표 설정을 재사용하며 공통/제조업 지표를 구분했다.
- 공통 KPI 카드에 지표별 아이콘과 목표 방향 기반 상태 색을 적용했다. 목표가 없는 카드와 종합 목표 행의 빈 진행 막대를 제거하고, 미확보·일부 확보를 중립/주의 상태로 구분했다. 종합 현황에서 수주 감소, 생산·납기 목표 미달, 고객 집중도 기준 초과 등 확보된 비교 근거만 연결한다.
- 재무 거래처 월별 구성비와 평가 기간 집중도를 분리했다. 월별 구성비는 파란색으로 표시하며 상위 5개 표시는 전체 분모 집계와 분리했다. 3개월 평가는 2026-09-01~2026-11-30이고 원천 완전성 조건 미달로 위험 판단을 보류했다. 기업 매출 9,991,019,699원, 제품 매출 합계 9,438,345,480원(차이 552,674,219원), 거래처 매출 합계 9,497,915,170원(차이 493,104,529원)을 화면에 표시하고 보정하지 않았다. 정확한 차이 원인은 확인되지 않아 집계 범위 차이 가능성만 안내한다.
- 판매·수주에 월별 납품 계약 환산액과 준수율 추이, 거래처·제품 수평 비교 및 기간 범위 안내를 보완했다. 구매·재고는 부족일/구매량/단가·비용을 표로 정리하고 M02의 최대 부족 679.5kg, 부족 해소 발주 680kg, 안전재고 회복 총량 759.5kg이 서로 더하는 값이 아님을 명시했다. 생산 수율·불량률 축을 분리했고 설비 추이선 중첩을 안내한다. 유동성은 현금 0 미만/운영자금 미달 구간과 통화·확정/계획별 채권채무 만기·상대처 분포를 시각화했다. Finance 환율 안내를 실제 Finance 관측값 기반으로 수정했다.
- 실제 ERP v4 기준 2026-12-02 요약 검증: 매출 9,991,019,699원, 영업이익 599,458,797원, 순이익 455,458,797원, 확정 수주잔고 4,293,980,000원, 납기 준수율 100%, 재고자산 578,600,000원, 안전재고 미달 2개, 생산 달성률 약 91.75%, 설비 가동률 약 84.94%, 기본 현금전망 최저 -2,482,000,000원/추가 필요 3,482,000,000원.
- KPI Registry·ERP 핵심 테스트 2건 통과. 다섯 분석 컴포넌트 모두 실제 원천 응답 및 미확보 상태 React SSR 통과, 기본 전망→확정 거래 선택의 React 이벤트 전환 확인. frontend build 1회 성공(기존 500KB 초과 번들 경고). 인증된 브라우저 화면은 검증하지 않았다.

- 백엔드 반영: final-project 8000만 재시작, 새 listener PID 30764, HTTP 200. stdout/stderr 로그는 `%TEMP%\dayribbon-final-ajb\backend-6-7-20261204-151641-output.log`, `%TEMP%\dayribbon-final-ajb\backend-6-7-20261204-151641-error.log`. Finance(8002) 및 프런트엔드 서버는 재시작하지 않았다.

- 빌드 1회 후 적용한 거래처 확정 수주/잔고 차트 및 주차 범위 문구 보완은 Vite React 렌더링으로 추가 확인했다. DOM 이벤트 검증: 현금 시나리오 기본 전망→확정 거래, 재고 품목 M02 및 확정 수요 선택 통과(테스트 DOM은 차트 크기 0 경고를 출력하므로 실제 브라우저 시각 배치 검증과는 구분).

- 추가 확인: 거래처별 확정 수주 및 잔고 가로 차트, 주차 납기 집계 시작·종료 주 표시를 최종 Vite 렌더링에서 확인했다. React DOM 선택 동작도 기본 전망→확정 거래, M02, 확정 수요 전환을 통과했다.



## 2026-12-04 6-7 최종 핵심 오류 수정
- 수주 감소: 월별 확정 수주가 월 합계라 진행 중인 월과 완료 월의 동일 경과기간 비교가 불가능하다. 진행 중인 월의 감소 이슈는 만들지 않고 종합 현황에 당월 누계 수주를 표시한다. 기준월 이전의 완료 월끼리만 감소를 비교한다.
- 환율 민감도: 로컬 Finance API에서 USD/KRW 1,331.1원(관측일 2026-11-19, 출처 BOK_ECOS, 2026-12-02 기준 13일 경과)을 확인했다. 격리된 인증 summary 조회에도 -10%, -5%, 0%, +5%, +10% 시나리오가 반환됐고 React 필드 연결도 일치했다. 화면에 관측일·출처·경과일·참고 시나리오임을 표시한다. 실제 로그인 브라우저에서 미표시 현상을 재현하지는 못했다.
- KPI 색상: 확보 상태만으로 정상/주의 색을 부여하지 않도록 분리했다. 일반값과 일부 확보는 중립, 미확보/오류는 회색, 명시 목표 미달·안전재고 미달은 주의, 예상 자재 부족·현금 부족은 위험으로 표시한다.
- 검증: ERP 스냅샷 및 FX 민감도 테스트 2건 통과, KPI 색상/완료 월 비교 런타임 단언 10개 통과, 프런트엔드 빌드 통과. 백엔드 코드는 수정하지 않아 재시작이 필요 없다. 실제 브라우저 검증은 수행하지 않았다.


## 2026-12-04 6-7 delivery schedule chart
- The confirmed delivery chart now renders every calendar week intersecting the 30-day query window, keeps the existing 30-day backlog ratio unchanged, caps bars at 40px, and labels amounts in KRW (100 million KRW units).
- Missing weeks are shown as no scheduled delivery only when the sales result is available; otherwise they are labeled unavailable. No order rows or demo amounts are generated.
- Frontend build passed. Backend/API unchanged; no restart required.

## 2026-12-04 7-1 company external environment analysis
- Added an authenticated company external-environment endpoint and a company-oriented view reusing the shared Finance provider, cache, timeout and management summary. The page loads a limited set of profile-related indicator series and requests a trade series only after the user selects a catalog option; it does not bulk-load the 1,845 trade series.
- Profile selection now recognizes configured USD exposure, semiconductor industry, copper foil raw material and country context. HS 8542 is explicitly presented as a broad industry-level candidate, not an exact product/material mapping. Copper benchmark changes remain assumption scenarios separate from ERP purchase costs; fixed-rate loans remain unchanged and refinancing is separately labeled as a one-year reference scenario.
- Actual local Finance API plus Hanbit Semiconductor ERP v4 request for 2026-12-02 returned HTTP 200. Observed USD/KRW was 1,331.1 KRW/USD from BOK_ECOS on 2026-11-19 (13 days old at the analysis date; stale/reference only). The response included USD 280,000 confirmed payable and USD 1,425,500 planned receivable, with -10%, -5%, 0%, +5%, +10% sensitivity rows. Copper PCOPPUSDM was 14,507.9736 USD/metric ton at 2026-10-01; observed month-over-month change was +0.2413%, with 0/50/100% pass-through scenarios only. KR SME loan market rate was 4.65% (2026-10); KRW 1.8bn principal refinance sensitivity was ±KRW 18m annual interest per ±1 percentage point, without repricing the existing fixed-rate contract.
- Finance returned 63 economic/industry catalog indicators, selected 37 for this company and loaded 12 series for the page. The 12 observed series were all stale as of 2026-12-02; this is shown as freshness status, not as current data. Trade catalog returned 16 observed choices under broad HS 8542 and country filters; exact company item mapping remains unverified. Finance market-history catalog returned 17 assets; the guide lists 19 supported market series because KOSPI and KOSDAQ are direct-series IDs outside that catalog (both direct series endpoints returned HTTP 200). No Finance project files or database were changed.
- ERP dashboard snapshot regression and profile-indicator selection tests passed (2 tests). The new page rendered with the actual API payload and unavailable state under React SSR; frontend build passed once. An initial SSR assertion was too strict about response text and was corrected; final render checks passed. No authenticated real-browser validation was performed.
- Final SSR cell check confirmed the USD 1,425,500 planned receivable appears only under receipts and the USD 280,000 payable only under payments; missing-data rendering also passed. Final frontend build passed (Vite retained its existing >500 KB chunk warning).
- Backend code changed; final-project backend 8000 was restarted with its existing environment and the external-environment route/response will be checked on the listener. Finance 8002 and frontend server were not restarted.
- Required follow-up before final validation: improve realistic variation in the ERP demo data and consistency between demo management incidents and the underlying ERP events.


## 2026-12-04 7-1 ???? ?? ?? ?? ??
- ???? ???? ??, ??, ???, ?????, ?????, ???????, ?? ?? ?? ??? 7? ??? ????. ? ??? ?? ???? ?? ??? ????, ??? ?? ?? ???? ????. ?? ??? ??? ?? ??? ??? ?? ? ?? ??? ???. GDP??? ??? ??/??? ???? ???? ??? ??? ????. Finance ?? ??? ??? ?? ??? ?? ?? ???? 5? ?? ?? ??? ???, ???????? ????????? ??? ???? ??? ????. ?? ?? ????? ?? ????? ???? ?? ?? ???? ????. ?? ?? 3? ??? ?? ???? ?? ?? ???? ???.
- ?? ERP ???? ??? M01? ?? ?? PO-HIST? ?? ??? 30,000,000 KRW/lot??, ?? ?? ?? ?? PO-FUT-WAFER-USD? 8,000 USD/lot??. ??? ?? ??? ?? ?? ? ?? ?? ??? ????, ??? ??????????? ????. ??? ??? ?? ?? ??? ???? ?? ?? ????.
- ??: ?? `test_authorized_snapshot_default_and_explicit_date` 1? ??. 2026-12-02 ?? Finance ??(12? ???)? ??? ?? ? 5? ?? ? ?? ??? React StrictMode ??? ?? ??. ?? ??? ???????? ????, ?? ??? ?? 1?? ?? ?? 1???? ?? ?? ??? ???? ???. ????? build 1? ??(?? ?? ?? ??). ?? ???? ?? 53.2?, ?? 21.76??? ???? ?? ???? ???.
- ??? ??? ????. 8000 ??? PID 35832? ??? ? ?? ?? ??? ?? ? ?? ?????. ?? Uvicorn listener PID 17736(?? ?? ???? PID 22840), OpenAPI HTTP 200 ? ?? ? `group` ???? ??? ????. stdout/stderr? `%TEMP%\dayribbon-final-ajb\backend-7-1-final-20261204-175519-output.log` ? `backend-7-1-final-20261204-175519-error.log`? ????. ??? ?? ???? ???? ? ???? ???? ???.

## 2026-12-07 금융·경제 지표 UI 마무리

- 상위 3개 메뉴와 상세 화면 내부 5개 메뉴를 구성했다. 종합 화면에 외화 노출, 동박·구리 조달, 대출 금리, 산업 생산·출하·재고 확인 항목을 표시한다.
- 상세 화면에서 핵심 지표 중복 카드를 없애고 확보된 관측 시계열만 2열로 표시한다. 환율 차트 축 범위, 원자재 민감도 원·만원·억원 단위 및 계획 수취 상태 한글명을 적용했다.
- 일반 시장 탐색은 API 카탈로그 메타데이터에서 무역 분류와 관세청 출처를 제외하며, 전용 무역 조회는 유지한다. 중국 GDP 명칭·실질/명목 원천 메타데이터는 이번 변경에서 원천 정의를 바꾸지 않았다.
- 화면 렌더링·회귀 테스트·빌드 결과는 아래 검증 후 기록한다. Finance 원천 카탈로그의 분류별 실건수와 중국 GDP 정의는 독립 재조회 검증이 남아 있다.

## 2026-12-07 7-2-1 AI 분석 Context 데이터 준비

- 수정 파일: `backend/app/services/ai_analysis_context.py`(신규), `backend/app/routers/management_analysis.py`, `backend/tests/test_ai_analysis_context.py`(신규). 인증·활성 기업 소속을 확인하는 `GET /api/management-analysis/ai-context?as_of=...`를 추가했다. 기존 30초 내부 분석 및 5분 Finance 캐시, Finance 상세·무역 지연 조회를 재사용한다. AI 호출·프롬프트·UI는 구현하지 않았다.
- Context는 기업 프로필, 설정 목표·위험 기준, KPI registry 및 기존 분석값을 근거 ID·출처·상태·시연 여부·관측/계산 구분과 함께 담는다. ERP 원본 그룹 행과 전체 Finance 시계열은 제외하고 일정·재고 시나리오를 핵심 관측·합계·가까운 일정으로 축약한다. Finance 상태와 내부 분석 상태를 분리하며, 뉴스·공시·경제정책은 미연동 상태다. 기업 외부 AI 허용 설정은 Context에 보존한다.
- 한빛세미텍 v4, 기준일 2026-12-02 실제 응답 HTTP 200. 구성시간 1.002초(캐시가 활성화된 실서버 측정), JSON 145,368바이트. 매출 9,991,019,699원, 영업이익 599,458,797원, 영업이익률 6.00%, 월매출 목표 10,000,000,000원. 확인 현금 시나리오 최저 잔액 1,298,000,000원(2027-02-10), 부족액 0원. 동박 M02 계획 수요 포함 부족일 2026-12-28, 필요 발주량 680 lot. 대출 원금 1,800,000,000원. USD 확정 지급 280,000(2027-02-19), 계획 수취 1,425,500(2027-02-18). USD/KRW 1,331.1(2026-11-19, BOK_ECOS), 구리 14,507.97 USD/metric ton(2026-10-01, FRED), 중소기업 대출금리 4.65%(2026-10-01, BOK_ECOS). 반도체 생산·출하·재고·설비투자와 KOSIS 수출입 관측 포함. 외부 지표는 전부 관측주기 기준 stale 상태로 응답되어 상태와 관측일을 유지한다. 영역 상태는 매출 partial, 영업 및 주문 available, 구매·재고·생산·유동성·외화·통합영향 및 외부환경 partial이었다.
- 기업별 HS/교역국으로 필터한 무역 전용 관측 16건이 포함됐다. 원천이 불명확한 NGDPRXDCCNA는 실질·명목 해석을 유보하고 source definition 확인 필요 상태로 표기한다. 원본 행을 제외한 Context에도 상세 일정 및 재무 추세로 인해 145KB가 포함되어 후속 AI 토큰 적합성은 별도 검토가 남았다. Finance 연결 장애 상황은 단위 Context 테스트로 unavailable 처리와 내부 데이터 보존을 검증했으며, 실제 Finance 장애를 유도하는 검증은 하지 않았다.
- ERP 핵심 회귀 테스트 1건과 Context 검증 테스트 1건 통과. final-project 백엔드 8000을 재시작하고 새 listener에서 실제 Context HTTP 200 및 payload를 확인했다. 프런트엔드 빌드 및 수정은 범위 밖이라 수행하지 않았다.

## 2026-12-07 7-2-1 최종 수치·Context 검증

- 실제 Context와 같은 기준일의 기존 summary를 대조했다. confirmed 최저 잔액 1,298,000,000원(2027-02-10), 부족 없음, 최소 목표 미달 없음, 추가 유동성 0원. base 최저 -2,482,000,000원(2027-02-28), 최초 부족 2027-01-28, 목표 미달 2027-01-25, 추가 유동성 3,482,000,000원. investment 최저 -2,932,000,000원(2027-02-28), 최초 부족 2027-01-25, 목표 미달 2027-01-18, 추가 유동성 3,932,000,000원. 수치는 기존 계산 결과와 일치했다.
- Context에 위 현금 시나리오 3개 모두와 잔액·일자·부족일·목표 미달일·필요 유동성이 포함된 것을 확인했다. 시나리오 식별 및 가정 설명이 빠져 있어 기존 `cash_forecast` 분기와 일치하는 설명만 추가했다. 신규 계산은 없다.
- 재고 Context의 동박 M02는 단위 kg, 계획 포함 필요량 680kg, 최초 부족 2026-12-28, 최대 부족량 679.5kg으로 summary와 일치한다. 웨이퍼 M01은 lot, 에폭시 M03은 kg로 전달되어 발주 단위 혼용은 없었다. 앞선 680 lot 표기는 보고서 단위 오류이며 Context 오류가 아니다.
- 실제 Context 145,215바이트의 evidence 영역별 JSON 크기: financial 3,773, sales 8,247, order_backlog 287, purchasing 1,885, inventory 3,999, production 11,119, liquidity 9,091, foreign_exposure 1,415, integrated_impacts 220, cash_flow 13,851, external_environment 78,664바이트. 상세 근거 보존을 위해 이번에는 축약하지 않았다. 외부환경은 무역 선택 목록·지표 메타데이터가 큰 영역이며, 이후 AI 호출 시 근거 ID를 유지한 핵심 필드만 선택해 전달하고 상세 영역은 필요할 때 조회하는 방식이 적절하다. 동일한 수취·지급 일정이 3개 현금 시나리오에 반복 포함되는 중복도 확인했다.
- Context 시나리오 가정 설명만 보완했다. final-project 백엔드 8000을 재시작한 뒤 실제 한빛세미텍 응답을 재확인했다. 원자재 단위는 이미 맞아 수정하지 않았다.

## 7-2-2 AI 종합 경영 분석 엔진

- 수정 파일: `backend/app/services/executive_analysis.py`(신규), `backend/app/routers/management_analysis.py`, `backend/tests/test_executive_analysis.py`(신규). Context 계약은 유지하며 AI 입력용 별도 optimizer에서 세 현금 시나리오를 보존하고 반복 일정을 공통 영역으로 이동한다. JSON 결과 스키마와 모든 `evidence_ids`를 서버에서 검증한다.
- `POST /api/management-analysis/ai-analysis?as_of=YYYY-MM-DD&reanalyze=false`는 명시 요청과 쓰기 권한을 요구하고, `GET /api/management-analysis/ai-analysis?as_of=YYYY-MM-DD`는 같은 기업 결과만 반환한다. 기존 LLM 설정·사용량 예산 및 `llm_provider` API client, 기업별 `AnalysisResult` 저장을 재사용한다. Context hash·프롬프트 버전으로 결과를 재사용하며 명시 재분석이 가능하다.
- 한빛 실 Context의 `external_ai_allowed=false`; 런타임 LLM endpoint/model/key 설정도 미구성으로 확인했다(비밀값은 출력하지 않음). 따라서 실제 AI 호출, 모델·토큰·비용·응답시간 측정 및 결과 JSON 파일 생성은 수행하지 않았다. API는 권한 설정을 임의 변경하지 않고 호출 전에 거부한다. 실제 분석 응답 및 전략 타당성 검증은 미완료다.
- 입력 Context 크기는 기존 145,463바이트였고 optimize 대상 중복 일정을 분리한다. 최적화 입력 정확 크기/토큰 수는 LLM 미호출로 미측정이다. 비용 데이터도 미확보다.
- optimizer 및 evidence 참조 검증 테스트 1건 통과. LLM 허용 설정이 없어 실제 LLM 호출 없음. final-project 백엔드만 재시작했으며 새 listener의 OpenAPI에서 경로를 확인하고 명시 실행 요청이 HTTP 403으로 안전 차단됨을 확인했다.

## 2026-12-07 7-2-2-B AI 경영 분석 보고서 표준 반영

- 수정 파일: `backend/app/services/executive_analysis.py`, `backend/tests/test_executive_analysis.py`. 기존 Context optimizer, LLM client 호출, API 경로, AnalysisResult 저장 필드와 기업별 캐시 흐름은 유지했다. 응답 모델과 한국어 생성 지침을 6개 영역(`executive_summary`, `key_issues`, `integrated_analysis`, `outlook`, `strategies`, `evidence_and_limits`)으로 개정했다. KPI 6개 이하·이슈 최대 3개, 사실과 원인 가설 구분, 데이터·거래·시나리오 구분, CEO 결정, 전략 제약·상호작용과 근거를 반영한다.
- 서버는 추가 필드, 유효하지 않은 근거 ID, 잘못된 요약/전략 이슈 연결 및 현금 시나리오 참조를 거부한다. 기존 `analysis` 저장 키와 API 경로를 유지했다. 표준 버전 `AI_MANAGEMENT_REPORT_STANDARD.v1.0`, 프롬프트 버전 `7-2-2-B.1`을 저장하고 캐시 조건에도 포함해 구버전 결과를 새 보고서 캐시로 재사용하지 않는다.
- 검증: `backend/.venv`에서 `pytest -q tests/test_executive_analysis.py` 1건 통과. 시스템 Python 첫 시도는 SQLAlchemy 미설치로 수집에 실패했지만 프로젝트 가상환경에서 통과했다. 실제 LLM 호출은 하지 않았다. 새 모델의 실제 응답 품질과 실 API 결과 검증은 미완료다.
- 설정 확인(비밀값 미출력): `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`은 현재 미설정이다. 기존 client는 OpenAI 호환 Chat Completions 방식으로 `{LLM_BASE_URL}/chat/completions`를 호출한다. 모델은 `LLM_MODEL`; timeout `LLM_TIMEOUT_SEC`(기본 90초), 재시도 `LLM_MAX_RETRIES`(기본 1회, 기존 일반 분석 경로), 월 토큰 예산 `LLM_MONTHLY_TOKEN_BUDGET`(기본 0=제한 없음)이다. 별도 추론 강도 설정은 없고 AI 분석 요청의 temperature는 0.2로 고정돼 있다. 프로젝트 루트 `.env` 또는 프로세스 환경에 설정한 뒤 백엔드를 재시작해야 한다.
- 한빛세미텍 외부 AI 허용은 기존 기록상 꺼져 있다. 권한 있는 사용자 확인 후 `PUT /api/company`에 `{"allow_external_ai": true}`를 보내야 한다. 이번 셸 DB 조회에서는 한빛 레코드를 찾지 못해 현재 토글을 다시 확인하지 못했다. 설정 완료 후 서버 재시작, `GET /api/management-analysis/ai-context?as_of=...` 확인, 사용자의 명시 실행 요청에 따른 `POST /api/management-analysis/ai-analysis?as_of=...` 1회 호출, 저장 결과와 토큰 사용량 확인이 남아 있다. 이번에는 환경설정과 권한을 바꾸지 않았고 API 키 등 비밀정보도 출력·기록하지 않았다.
- final-project 백엔드만 PID 34628로 시작했고 `http://127.0.0.1:8000/openapi.json` HTTP 200을 확인했다. LLM 설정과 Hanbit 토글이 준비되지 않아 실제 LLM 검증은 7-2-2-C 후속 작업으로 남는다.

## 2026-12-07 7-2-2-C 월간 AI 경영 보고서 전용 모델

- 수정 파일: `backend/app/services/executive_analysis.py`, `backend/app/services/llm_provider.py`, `backend/app/routers/management_analysis.py`, `backend/tests/test_executive_analysis.py`. 월간 AI 보고서 호출에만 `gpt-6.2-sol`, `reasoning_effort=medium`, `max_completion_tokens=16384`, 300초 timeout을 지정했다. Chat Completions client의 timeout 인자는 선택값이고 기존 호출의 기본 timeout 동작은 유지한다. GPT-6.2 문서에 따라 temperature/top_p/logprobs/top_logprobs는 제외했다.
- 보고서 문서 버전 `AI_MANAGEMENT_REPORT_STANDARD.v1.1`과 엔진 스키마 `1.0`을 별도로 기록한다. 모델과 추론 강도를 캐시 정체성 및 조회 조건, AnalysisResult 상세, 사용량 로그, POST 응답에 포함해 다른 설정의 결과를 재사용하지 않는다. 보고서 경로는 `LLM_MODEL` 미설정이어도 API key와 base URL이 있으면 실행 준비를 통과한다. 다른 AI 기능의 기본 모델·timeout은 유지한다.
- 테스트: `backend/.venv`에서 `tests/test_executive_analysis.py` 1건 통과. 요청 payload의 전용 모델·추론 강도·출력 한도·비지원 파라미터 부재 및 `LLM_MODEL` 빈 설정 허용을 확인했다. 테스트용 임의 설정은 프로세스 메모리에서만 사용했다. 실제 LLM 호출 및 기업 권한 변경은 하지 않았다.
- 실제 실행에 필요한 `.env` 항목은 기존 프로젝트 루트의 `LLM_API_KEY`, `LLM_BASE_URL`이다. 월간 보고서는 `LLM_MODEL`을 사용하지 않는다. 한빛세미텍 설정 경로는 **설정 > 기업 설정 > 외부 AI 분석 사용 허용**이며 이번에는 바꾸지 않았다.
- 백엔드 수정 후 final-project 백엔드만 재시작하고 포트 8000의 OpenAPI 응답을 확인했다. Finance와 프런트엔드는 변경·재시작하지 않았다.

## 2026-12-07 7-2-2-C 최초 실제 월간 AI 보고서 사전 확인

- 기존 로그인 API 인증은 성공했으며 OWNER 권한의 활성 기업은 (데모) 한빛세미텍으로 확인했다. 기업 API의 `allow_external_ai` 값은 `false`였다.
- 외부 AI 사용 설정을 변경하지 않았다. 권한 검증이 AI 호출 전에 차단하므로 LLM 호출은 0회이며, Context/토큰/응답 시간은 생성되지 않았다. AnalysisResult 저장 및 요청된 JSON/Markdown 보고서 파일도 생성하지 않았다.
- 프로젝트 루트 `.env`에는 LLM API 키와 접속 주소가 설정되어 있지만 파일 수정 시각이 현재 백엔드 프로세스 시작 시각보다 늦다. 활성 프로세스는 해당 설정을 로드하지 않았을 수 있어, 권한이 허용된 후에는 final-project 백엔드를 재시작한 다음 재실행해야 한다. 비밀값은 기록하지 않았다.
- 다음 단계: 기업의 외부 AI 허용을 관리 화면에서 명시적으로 켠 뒤 백엔드를 재시작하고, 2026-11 실적/2026-12-02 기준으로 기존 API를 통한 단일 분석을 실행한다.
## 2026-12-07 7-2-2-C 최초 실제 월간 AI 보고서 실행 시도

- 인증된 OWNER의 활성 기업은 (데모) 한빛세미텍이며, 현재 `allow_external_ai=true`임을 확인했다. 이미 허용 상태여서 이번 실행에서 설정 변경 API를 호출하지 않았다.
- 프로젝트 루트 `.env`의 API 키/접속 주소는 설정되어 있고 직접 OpenAI endpoint로 확인했다. 백엔드는 해당 파일 갱신 후 final-project 포트 8000에서 재시작했고 OpenAPI HTTP 200을 확인했다. 일반 `LLM_MODEL`은 미설정 상태다. Finance 백엔드는 재시작하지 않았다.
- ERP v4.0.0 스냅샷 및 분석 기준일은 2026-12-02, 재무 실적 기간은 2026-11-01~2026-11-30이다. Finance는 부분 확보(12개 지표; BOK_ECOS/FRED/KOSIS), 무역 상태는 available이다.
- 기존 `POST /api/management-analysis/ai-analysis?as_of=2026-12-02&reanalyze=true`를 1회 호출했으나 502 `TypeError`로 실패했다. 원인은 실제 ERP v4 Context에 포함된 `Decimal` 값을 `executive_analysis.optimize_context`가 `json.dumps`에서 직렬화하지 못하는 것이다(`Object of type Decimal is not JSON serializable`). 이는 LLM 요청 전 단계에서 발생했다.
- 실제 LLM 요청 0회, AnalysisResult/LlmCall 저장 0건, 입력/출력/추론 토큰 및 AI 응답시간 없음, 비용 $0. 보고서 JSON/Markdown 파일은 생성되지 않았다. 오류 확인 후 재호출하지 않았다.
- 미완료: Context 직렬화에 대한 최소 코드 수정 승인 후 기존 API를 통해 실제 분석 1회를 다시 실행하고 산출물을 저장해야 한다. 이번 요청의 코드 수정 금지 조건에 따라 소스는 변경하지 않았다.
## 2026-12-07 7-2-2-C Decimal 수정 후 실제 보고서 실행

- Decimal 직렬화는 Decimal을 고정 소수점 문자열로 보존하도록 전용 처리했고, Context 입력 및 해시에 동일 JSON 문자열을 사용한다. 관련 테스트 1건 통과.
- 사용자가 재시작한 final-project 백엔드에 API 요청을 보내 수정된 직렬화 경로가 실제 실행됨을 확인했다. ERP v4.0.0 / 스냅샷 2026-12-02, 실적 2026-11-01~2026-11-30. Finance 부분 확보(12개 관측값), trade available.
- 실제 LLM 호출은 1회였다. 응답이 기존 ExecutiveAnalysis 스키마 검증에서 실패했다: 32개 validation errors, 첫 오류는 executive_summary.key_kpis[0]가 문자열이어야 하나 객체로 반환된 것. 자동 재호출은 하지 않았다.
- AnalysisResult 성공 저장 및 JSON/Markdown 보고서 생성은 없었다. 실패 로그 지연시간 114,760ms. 검증 실패로 현재 서버는 토큰 사용량을 저장하지 않아 입력/출력/추론 토큰, 입력 bytes, API 비용은 확인 불가하며 추정하지 않았다.
- 미완료: 유효한 6개 영역 보고서 및 요청 산출물. 이번 범위상 프롬프트/스키마 수정 및 추가 호출은 하지 않았다.
## 2026-12-07 7-2-2-C AI 보고서 구조화 응답 및 원문 보존 안정화

- 기존 Pydantic `ExecutiveAnalysis`에서 Chat Completions Structured Outputs의 strict JSON Schema를 생성해 요청에 전달한다. 서버 검증도 동일 Pydantic 모델을 사용한다. Chat Completions의 `json_schema` strict 방식을 사용하며 모델/추론은 gpt-6.2-sol/medium으로 유지한다. 공식 제약에 맞춰 객체는 추가 속성을 금지하고 모든 모델 필드를 요구한다.
- 기존 실패 원인인 KPI 문자열/객체 불일치를 KPI 구조 객체(name, value, unit, status, evidence_ids)로 통일해 세부 정보를 보존한다. 스키마 버전 1.1 및 프롬프트 버전 7-2-2-C.1로 캐시 격리.
- 검증 전에 raw content, usage, finish_reason, response time, model/reasoning, company/context hash, report/schema/prompt 버전을 `backend/data/executive_analysis_responses/{company_id}/{context_hash}.json`에 원자 저장한다. 해당 경로는 기존 .gitignore의 backend/data 제외 규칙을 따른다. 실패 시 전체 검증 오류를 파일에 추가하고 LlmCall에도 실제 prompt/completion token 및 응답 시간을 기록한다. 검증 실패 원문은 정상 보고서 API로 반환하지 않는다.
- `revalidate_archived_response(company_id, context_hash, context)`가 동일 기업/Context 저장본만 찾아 추가 LLM 호출 없이 현재 검증기를 다시 실행한다.
- 검증: `tests/test_executive_analysis.py` 1건 통과. 요청 JSON Schema가 Pydantic 응답 스키마와 일치하고 strict 설정, 원문 저장, usage/finish reason 보존, 저장본 재검증을 확인했다. 실제 LLM 호출 없음.
- 백엔드 재시작/실제 반영 확인은 이번 기록 시점에 진행 중이다.
## 2026-12-07 7-2-2-C Structured Outputs 및 응답 보존 후속 마무리

- 요청 스키마는 `ExecutiveAnalysis.model_json_schema()`에서 생성하고 strict `json_schema`로 보낸다. 서버 Pydantic 검증과 동일한 모델을 사용한다. GPT-6.2 Sol Chat Completions 및 Structured Outputs 지원은 공식 문서 기준으로 확인했다. 지원 제약은 strict 객체의 `additionalProperties=false`, 스키마의 필수 필드, 지원되는 JSON Schema subset에 맞춘다.
- KPI는 기존 요약 정보를 유지하는 구조 객체(name/value/unit/status/evidence_ids)다. 검증 실패 원문은 기업 ID와 Context hash별 ignored `backend/data` 경로에 저장하고 usage, finish_reason, model/reasoning, latency, 표준/스키마/프롬프트 버전을 함께 보존한다. 전체 Pydantic 오류도 archive에 기록하며 LlmCall에 사용량과 오류를 기록한다.
- `revalidate_archived_response`로 저장 응답을 추가 LLM 호출 없이 검증할 수 있다. 기업 경로와 Context hash를 확인한다.
- 핵심 테스트 `test_executive_analysis.py` 1건 통과: request schema-Pydantic schema 동등성, strict 설정, KPI 객체, archive metadata 보존, 원문 재검증.
- 실제 LLM 호출 없음. 백엔드 반영 확인은 미완료: start-local 실행이 Windows CIM 프로세스 조회 권한 오류(`액세스가 거부되었습니다`)를 반환해 재시도하지 않았다. OpenAPI HTTP 200은 응답했지만 실행 프로세스가 이번 수정 코드를 로드했는지는 확인하지 못했다. 사용자가 final-project 백엔드를 직접 재시작한 뒤 반영 여부를 확인해야 한다.
## 2026-12-07 실제 월간 AI 보고서 요청 결과 (Structured Outputs 적용)

- OWNER 인증 및 (데모) 한빛세미텍 외부 AI 허용 상태를 확인했다. 분석 대상 재무기간 2026-11-01~2026-11-30, 기준일/ERP v4.0.0 스냅샷 2026-12-02, Finance partial 12개 지표, trade available.
- Structured Outputs 적용 경로로 실제 GPT-6.2 Sol / medium 요청 1회. 응답 종료 상태 `stop`, 응답 107,937ms. 입력 토큰 46,807(캐시 0, cache-write 46,804), 출력 8,833, 추론 64.
- 검증 실패 원문 및 usage/finish_reason/model/reasoning/Context hash/schema·prompt 버전이 `backend/data/executive_analysis_responses/1/414630cc738d5fcdf685a33e7b209f7bb20a2f13bd94d1ab5ff07e78e5a98276.json`에 보존됐다. 전체 오류: `ValueError: Outlook references an unknown cash-flow scenario.`
- 세부 원인: 응답 outlook.scenario_refs에 `cash_flow_with_fx.base`, `inventory.all_planned`, `inventory.confirmed`가 포함됐으나 검증기는 현금흐름 키 `confirmed`, `base`, `investment`만 허용한다. 누락 현금 시나리오를 생성하지 않았고 추가 호출하지 않았다.
- LlmCall 오류 로그에는 실제 토큰과 107,966ms가 기록됐으며, 정상 AnalysisResult는 저장되지 않았다. 사용량 기준 공개 Standard 가격 추정은 약 USD 0.205346 (input $2/M, cache-write $2.50/M, output $10/M). API는 input_bytes를 archive에 포함하지 않아 Context 바이트 크기는 확인 불가.
- 보고서 검증 실패로 `docs/validation/AI_MANAGEMENT_REPORT_HANBIT_20261202.json/.md`는 생성되지 않았다. 실제 LLM 호출 1회, 추가 호출 0회.
## 2026-12-07 7-2-2-C 보존 AI 응답 시나리오 검증 및 보고서 복구

- 실제 입력 Context에서 `cash_flow` 시나리오는 confirmed/base/investment, `external_environment.value.impacts.cash_flow_with_fx` 시나리오는 confirmed/base, 각 inventory item은 confirmed/all_planned를 제공함을 확인했다. AI 응답 참조는 모두 실제 Context에 존재했다. 검증은 현금흐름 plain ref와 FX/inventory qualified ref를 분야별로 구분한다. 미존재/미수식 ref는 차단한다.
- 보존 archive context hash와 재구성된 실제 Context hash가 일치했다. 기존 원문을 추가 LLM 호출 없이 재검증해 스키마, 근거 ID, 시나리오 참조 검증을 통과시켰다. AnalysisResult id 40을 기존 모델/저장 경로에 저장했고 archive에 revalidation_status=passed를 기록했다.
- 실제 호출은 과거 1회뿐이며 이번 복구 추가 호출은 0회. Model gpt-6.2-sol/medium, input 46,807 tokens, output 8,833, reasoning 64, Context 133,495 bytes, AI response 107,937ms, finish_reason=stop. Public Standard rates/cache-write usage 기준 예상 비용 USD 0.205346.
- 실제 응답 전문 기반 JSON 및 Markdown을 생성했다: `docs/validation/AI_MANAGEMENT_REPORT_HANBIT_20261202.json`, `docs/validation/AI_MANAGEMENT_REPORT_HANBIT_20261202.md`. 보고서 JSON roundtrip 및 Markdown 핵심 본문 포함을 확인했다. Finance 부분 확보 12개 지표, trade available 상태는 Context 유지.
- 테스트는 `test_executive_analysis.py` 1건 통과. 서버 재시작/LLM 호출 없음.
## 2026-12-07 7-2-2-D 실제 입력 자료 확보

- AI_REPORT_CONTEXT 파일은 기존 ERP/Finance 및 동일 설정으로 최적화 Context를 재구성했다. archive Context hash와 일치해 실제 입력 바이트와 동일함을 확인했다. Context UTF-8 bytes=137,762.
- AI_REPORT_PROMPT 파일에 system 지시문 전문, 프롬프트/표준/스키마 버전, user Context 삽입 위치 및 strict Structured Outputs 스키마를 기록했다. Context 본문은 별도 JSON이다.
- 재무 전월/전년 비교, 추세, 순이익·마진, 비용/제품/고객, 수주/납기, 생산, 재고, 상환 및 외부 지표는 저장된 최적화 Context JSON에서 점검한다. Finance 부분 확보 상태를 유지했다.
- cash_forecast는 debt_schedule 및 debt_schedule_interest 유형을 scenario별 필터에 포함한다. 대출 일정의 0/null 원인은 다음 저장된 Context의 schedule 행과 ERP source event를 대조해 확인한다.
- LLM 호출 0회, 서버 재시작/테스트 없음. AI_MANAGEMENT_REPORT_STANDARD.md에 심층 분석과 최종 CEO 보고서 분리 원칙을 추가했다.
### 7-2-2-D 입력 자료 확인 보완 (2026-12-07)

- 최적화 Context 파일은 archive 응답과 동일 hash `414630cc738d5fcdf685a33e7b209f7bb20a2f13bd94d1ab5ff07e78e5a98276`로 재구성 일치를 확인했다. 보고서 요청 당시 원문 Context가 archive에 별도 저장된 것은 아니므로, 현재 확보한 원천으로 재구성한 값이며 hash 일치로 동일 입력임을 확인했다.
- 포함 경로: 재무 전월/전년비·12개월 추세·순이익/순이익률·제품 수익성·고객 매출/수주 및 비용 `evidence.financial.value.{revenue_mom_percent,revenue_yoy_percent,trend,net_income,net_margin_percent,costs,products,customers}`; 주문잔고 및 30일 납기 `evidence.order_backlog.value.KRW`, `evidence.sales.value.{due_next_30_days,delivery_monthly,customer_backlog}`; 가동률 `evidence.production.value.equipment_utilization_percent`; 외부 지표·무역·기업 영향 `evidence.external_environment.value.{indicators,trade,impacts}` (12개 indicators). 동박 조달 리드타임/정상 발주일 필드는 이 최적화 Context의 `evidence.inventory.value[]`에 없음. 영업이익 변동의 비용별 기여도 전용 필드도 없음(비용 자료 `financial.value.costs`와 `previous_month_costs`만 포함).
- 대출 일정 요약 `evidence.cash_flow.shared_schedules.debt_schedules`에는 계획 일정의 `amount=0`, 상세 행에는 `amount` 및 `remaining_amount`가 null로 표현되어 있다. 이는 스케줄 요약용 schedule 자료의 필드 공백/기본값이며 현금흐름 계산 입력과 다르다. ERP v4 cash-flow 원천에는 2027-02-10 원금 `debt_schedule` 1,800,000,000 KRW, 이자 `debt_schedule_interest` 18,000,000 KRW가 각각 유출 이벤트로 존재한다. `cash_forecast`는 두 유형을 세 시나리오 모두에서 포함하고, 날짜별 현금흐름에 `amount_krw`를 반영한다. 따라서 원리금은 계산에 포함된다. 상세 스케줄 표시와 계산 입력의 표현 차이가 원인이다.
- 이번 보완은 검증 자료 생성 및 문서만 변경했다. LLM 호출·테스트·서버 재시작은 하지 않았다.
### 7-2-2-E 심층 분석 품질 개선 (2026-12-07)

- `executive_analysis.py`: 심층 진단용 영역별 상태(중요 이슈/주의/정상/자료 부족) 및 대안 비교 응답 구조 추가. 상세 이슈 목록의 기존 3개 제한 제거, 요약 KPI 제한은 유지. 프롬프트를 심층 진단/전략 탐색과 별도 CEO 보고서 편집 단계로 분리하고 분야 누락 방지 및 근거 기반 대안 비교를 지시.
- prompt version `7-2-2-E.1`, schema version `1.2`로 갱신해 이전 저장 분석의 재사용을 막는다. GPT-6.2 Sol Medium, Structured Outputs strict, evidence/scenario/link validation 유지. id 40/archive 변경 및 LLM 호출 없음.
- 이번 변경에서 확인한 기존 Context 한계: 비용 기여도, 조달 리드타임/정상 발주일 전용 정량 필드가 없다. 기존 컨텍스트 계산 경로에서 해당 필드 생성 여부를 추가 확인하지 못했으므로 이번 구현에서 임의 파생/생성하지 않았고, 분야 진단은 확보된 자료 범위에 한정된다. 제품/고객 집계 범위와 전체 재무 범위 차이는 원천/기존 계산 표시를 따르며 별도 보정 계산은 하지 않았다.
- 검증: executive analysis 핵심 테스트 1건 수행 결과는 아래 진행 기록에 기입한다. 백엔드 수정이 반영되려면 사용자가 final-project 백엔드를 재시작해야 한다. 프런트엔드, ERP/Finance 원천 및 최종 보고서 편집기는 미수정.- 테스트 결과: `backend/tests/test_executive_analysis.py` 1건 통과 (1 passed); 기존 Context optimizer, 모델/응답 요청 구성 및 archive 재검증 포함. 실제 LLM은 호출하지 않았다. 서버는 재시작하지 않았으며 코드 수정은 아직 실행 서버에 반영되지 않았다.
### 7-2-2-E.2 최종 System Prompt 및 Context 보완 (2026-12-07)

- PART B 전문을 `backend/app/services/executive_analysis_system.md`에 UTF-8로 저장하고 executive analysis가 파일을 직접 읽도록 변경. 프롬프트 버전 `7-2-2-E.2`, 문서 버전 v2.0. 파일 누락 시 명확한 RuntimeError. 프롬프트 내용 SHA-256을 Context/분석 캐시 hash에 포함.
- 정량 Context 변경: inventory 증거에 기존 계산 결과 `lead_days`를 보존. 공유 현금 일정 집계에서 금액이 전부 확인된 경우에만 합산하고, 일부 레코드 금액이 null이면 합계를 null로 표시해 0으로 오인하지 않도록 수정. 현금흐름 계산 이벤트는 변경하지 않음.
- 기존 스키마 1.2 재사용(신규 required 구조 없음), 요청 JSON Schema와 Pydantic 모델을 기존 strict 방식으로 생성. 상세 이슈 제한 완화 및 영역 진단/대안 구조는 E.1 변경 유지. 모델 GPT-6.2 Sol Medium 유지.
- 테스트: `test_executive_analysis.py`, `test_ai_analysis_context.py` 총 2건 통과. LLM 호출 0회. AnalysisResult id 40 및 archive 미수정. ERP 원천/Finance/프런트엔드 미수정.
- 기존 Context에서 확인된 신규 경로는 `evidence.inventory.value[].lead_days`; 조달 정상 발주일/기한 경과, 비용별 이익 기여도, 구매비용 근거의 신규 정량 필드는 이번에 추가되지 않음(원천/범위 계산 확인 및 구현 미완료). 고객별 신규 수주 변화 및 전체 수주잔고 집중도도 별도 계산 필드 미확인. 미완료 상태로 남긴다.
- 대출 공유 스케줄 집계는 null 값을 0으로 대체하지 않도록 보완했으나 원금/이자 별도 합계 및 상환일 분류 표시는 미완료. 기존 현금흐름 계산 결과 및 원천은 보존.
- 백엔드 코드 변경으로 재시작 필요. 자동 재시작하지 않음; 사용자 재시작 후 반영된다.
### 7-2-2-E.3 미완료 정량 Context 및 실행 검토 자료 완료 (2026-12-07)

- Context 계약 버전 `7-2-2-E.3`. 실제 `build_analysis_context` + `build_management_analysis(as_of=2026-12-02)` + `build_ai_analysis_context` + 기존 `optimize_context`를 호출해 V2 JSON 생성. canonical optimized input 144,810 bytes, hash `3e3e567d2be6273f67def272d7e619859314e4801ad90b71fb9fd10a4f4f1ba9`.
- 재무 bridge 경로 `evidence.financial.value.operating_profit_change_bridge`: 2026-10 영업이익 1,059,409,273원 → 2026-11 599,458,797원, 증감 -459,950,476원. 매출 +450,226,546원, 재료비 기여 -302,353,530원, 인건비 -121,090,646원, 기타비용 -486,732,846원. 합계 차이 0원, 정합 true. 회계상 브리지로 인과 확정 아님.
- 발주 시점 `evidence.inventory.value[].scenarios.all_planned.procurement_timing`: M02 lead 35일, 최초 부족 2026-12-28, 산술상 발주 필요일 2026-11-23, 기준일보다 9일 경과. 날짜는 calendar arithmetic이며 원천 lead-day 기준(영업/달력일)은 명시되지 않아 제한을 기록.
- 신규 수주 `evidence.sales.value.new_order_change`: 동일 KRW 완료월 기준 2026-11 6,500,390,000원, 2026-10 8,600,150,000원, -2,099,760,000원(-24.42%). 고객별 경로 `customer_new_order_change`; 관측 고객 5곳 모두 감소. 합계와 고객 합계는 context에서 동일 통화/월 집계. 고객별 확정 잔고 `customer_backlog[].share_percent`: C01 14.41%, C02 52.34%, C03 7.64%, C04 14.77%, C05 10.84%.
- 공유 대출 경로 `evidence.cash_flow.value.shared_loan_payments`: LOAN-DEMO-001, 2027-02-10, 원금 1,800,000,000원, 이자 18,000,000원, 합계 1,818,000,000원, KRW, scheduled_demo. 현금 계산 엔진 미변경.
- 기존 요구 필드 확인: 12개월 trend 및 최저/최고/현재 percentile 포함, 제품별 revenue_share_percent 추가, cash forecast의 first_cash_shortage와 additional_liquidity_required 별도 유지.
- 실제 실행 요청 구성기에서 System Prompt 전문, system/user envelope와 Context 삽입 표식, strict JSON Schema 전문, 모델/추론/토큰 제한/timeout 및 서버 측 검증 규칙을 프롬프트 검토 파일로 생성. LLM 전송 0회.
- 테스트 `test_ai_analysis_context.py`, `test_executive_analysis.py`: 2 passed. AnalysisResult id 40/archive 및 원천 데이터 변경 없음. 백엔드 재시작 안 함.
### 7-2-2-F 실제 분석 사전검증 중단 (2026-12-07)

- 백엔드 API 응답 확인: GET ai-context HTTP 200, contract `7-2-2-E.3`, company_id 1, external_ai_allowed true.
- 사전 조건인 Context hash가 V2 검토 자료와 불일치하여 POST 생성 API는 호출하지 않았다(실제 LLM 호출 0회). 검토자료 hash `3e3e567d2be6273f67def272d7e619859314e4801ad90b71fb9fd10a4f4f1ba9`, 현재 API Context를 로컬 canonicalize한 hash `6a1f9e6237546271bef5fe060bfc1b8ca0468e74e221438b655b2eef96037661`.
- Context diff에서 Finance loan-analysis의 `scheduled_interest`가 저장 V2에서는 JSON integer `18000000`, 현재 API JSON에서는 string `"18000000"`으로 표현된다. 값 자체는 같지만 JSON 타입이 달라 hash가 달라진다. 현재 실행 조건은 불일치 시 중단을 요구하므로 분석 실행을 보류했다. 새 Context 검토자료 재생성 및 재승인 후 실행 가능.
- 신규 AnalysisResult 생성 없음. id 40/archive 변경 없음. 토큰·응답시간·비용 해당 없음. 서버는 재시작하지 않았다.
### 7-2-2-F 실제 AI 심층 분석 실행 결과 (2026-12-07)

- 사전검증: 인증 AI Context API 200, contract `7-2-2-E.3`, external AI allowed true. 저장 검토 V2와 API Context 최적화 구조 semantic diff 0. API 직렬화로 숫자 Decimal 표현이 JSON 정수/문자열로 달라지지만 실제 값/구조는 동일함을 확인. 재생성 요청용 canonical hash `3e3e567d2be6273f67def272d7e619859314e4801ad90b71fb9fd10a4f4f1ba9`가 검토 파일에 기록된 hash와 일치.
- 실제 생성 POST 1회 수행, HTTP 502. GPT-6.2 Sol Medium 응답 자체는 정상 종료(`finish_reason=stop`)했으나 의미 검증 실패: `Outlook references unknown or unqualified scenarios: ['all_planned']`. 모델은 `confirmed`와 `all_planned`를 무접두사로 반환했으며 기존 validator는 영역 접두사가 필요한 qualified refs를 요구함. 자동 재시도 0회.
- 원문 archive 보존: `backend/data/executive_analysis_responses/1/3e3e567d2be6273f67def272d7e619859314e4801ad90b71fb9fd10a4f4f1ba9.json`; raw 23,124 chars, 전체 검증오류 포함. 모델 `gpt-6.2-sol`, reasoning `medium`, input 51,945 tokens, output 11,861 tokens (reasoning 266 포함), total 63,806, 응답 184,583 ms. 서버 API 기준 컨텍스트 구성시간 미수신(502).
- 비용: 보존된 API 사용량에는 가격/비용 필드가 없어 이 실행의 청구액은 확인 불가. 비용 추정은 적용 가격표 확인 없이 산출하지 않음.
- 신규 AnalysisResult 및 정상 결과 JSON/Markdown 파일은 생성되지 않음(검증 실패 응답은 정상 결과로 저장하지 않는 기존 동작). 기존 id 40/archive 보존. 실패 archive에 model/schema/prompt/context hash, token usage, finish reason, response time 및 오류가 기록됨.
- 실제 분석 영역/이슈/전략 개수는 원문 응답에 존재하나 정상 검증되지 않았으므로 성공 결과 개수로 보고하지 않음. 추가 LLM 호출 없음. 코드/데이터 수정 및 백엔드 재시작 없음.
### 7-2-2-F.1 원문 검증 및 참조 레지스트리 개선 (2026-12-07)

- 실패 archive 원문 전체(23,124 chars) 확인. Pydantic 구조 검증과 근거/전략/요약 이슈 ID 링크는 통과 가능; 전체 응답의 Outlook 참조 4개 항목 확인.
- 유일 참조는 `base`→`cash_flow.base`, `investment`→`cash_flow.investment`, `all_planned`→`inventory.all_planned`로 정규화 가능. 그러나 Outlook 0·1의 `confirmed`는 Context에 `cash_flow.confirmed`와 `inventory.confirmed` 둘 다 있어 영역 정보를 가진 응답 구조가 없으므로 모호하다. 해당 모호 참조를 안전하게 정규화할 수 없어 저장/복구하지 않음. 전체 검증 실패 원인 2건은 모두 ambiguous `confirmed`.
- 미검증 전체 원문 및 per-ref 정규화 감사 파일 생성: `docs/validation/AI_EXECUTIVE_ANALYSIS_HANBIT_20261202_V2_UNVERIFIED.json/.md`. AI 내용은 수정하지 않았고 정상 결과로 표시하지 않음. 기존 archive와 AnalysisResult id 40 미변경.
- Context에 `scenario_reference_registry`를 계산해 추가: 현금흐름·환율 반영 현금흐름·재고의 exact qualified ref, 영역, 시나리오명/가정, 근거 ID. Validator는 동일 registry를 사용하며 suffix가 유일할 때만 무접두 참조를 정규화하고 모호/미존재는 차단. 정상 응답 payload 스키마에 감사 필드를 끼워 넣지 않음.
- System Prompt v2.0의 Evidence 절 끝에 사용자가 지정한 5문장을 그대로 추가. 향후 prompt version `7-2-2-E.3`, Context contract `7-2-2-E.3.1`; schema 1.2 유지. 구버전 archive의 원 프롬프트/Context hash를 신규 버전으로 가장해 재검증하지 않음.
- 핵심 검증: executive analysis 테스트 1건 통과(유일 참조 정규화 및 ambiguous 참조 거부 포함). LLM 추가 호출 0회. 백엔드 재시작 필요, 자동 재시작하지 않음.
### 7-2-2-F.2 archive 복구 완료 (2026-12-07)

- 기존 archive Context hash `3e3e567d2be6273f67def272d7e619859314e4801ad90b71fb9fd10a4f4f1ba9`를 당시 요청 조건(prompt E.2/schema 1.2/context E.3, 원 프롬프트 SHA 포함)으로 재계산하여 일치 확인.
- 구조화 근거 기반 유일 후보 정규화 구현: 동일 suffix 후보가 복수일 때 현재 Outlook evidence_ids와 registry의 evidence_id/analysis_area 교집합으로 후보를 좁히며 하나일 때만 처리. 충돌·복수 후보는 거부. 구조화 프롬프트 레지스트리/validator를 사용하며 사례별 이름/index 규칙 없음.
- Outlook 0 `confirmed` 후보 cash_flow/inventory 중 evidence `cash_flow:2026-12-02:ERP`, `liquidity:2026-12-02:ERP`가 cash_flow 하나를 지지해 `cash_flow.confirmed`로 정규화. Outlook 1의 confirmed는 inventory/production 근거로 `inventory.confirmed`. 나머지 base/investment/all_planned는 각각 유일 참조로 정규화. FX의 qualified 참조와 빈 참조 목록은 유지. Pydantic, 근거 ID, 시나리오 및 이슈·전략 연결 검증 통과.
- AnalysisResult 신규 저장 완료: id 44. 기존 id 40 및 원문 archive 변경 없음. 최초 응답 메타데이터/usage/finish_reason/response_ms 및 archive 경로 보존; 복구로 표시하고 신규 LLM 호출 0회.
- 결과 전체 파일: `docs/validation/AI_EXECUTIVE_ANALYSIS_HANBIT_20261202_V2.json`, `.md`. 미검증 원문 자료 유지. 정규화 감사에 original/normalized ref, Outlook evidence IDs, 초기 후보와 구조화 근거 처리 결과 기록.
- 테스트 `test_executive_analysis.py` 1건 통과. 코드 수정에 따른 final-project 백엔드 재시작 필요; 자동 재시작하지 않음.
### 7-5-A Finance 기존 외부환경 사건 분석 연동 (2026-12-07)

- Finance 프로젝트는 읽기 전용 확인. Final-project FinanceMarketProvider의 기존 `FINANCE_API_BASE_URL`/timeout 및 cached GET 경로로 `GET /api/news-sns/industry-trends/external-environment-analysis`를 연결. 저장 분석 결과 조회만 사용, 수집/그룹화/분류/분석 POST 없음.
- 실제 API 결과: 반도체 산업 필터에서 17건 확인(참고), 기준일 종료일만 지정한 전체 결과는 22건이며 `common_economy_policy` 2건 포함. 수량은 API 응답에서 계산, 하드코딩 아님. Context에는 event_date <= 기준일 사건만 포함.
- Context evidence `finance_event_analysis`에 Finance 원 응답 이벤트를 보존하고 사건별 `finance_event:{event_id}` 근거 ID를 생성. validator가 이 ID를 유효 evidence로 인정. 재무/ERP/Finance 지표 및 scenario registry 유지; Finance 실패 시 unavailable 상태/빈 사건목록으로 내부 영역 유지.
- V3 Context JSON 및 실행 검토 자료 생성: `docs/validation/AI_REPORT_CONTEXT_HANBIT_20261202_V3.json`, `docs/validation/AI_REPORT_PROMPT_HANBIT_20261202_V3.md`. Context contract `7-5-A.1`, prompt version `7-5-A.1`, hash `169973e053448163d267b40197fcc1d8e061d4202d73360f5853ba1ace3cd54f`. events 22, 사건 근거 ID 22, scenario registry 15. 기존 재무·ERP·외부환경 상태 유지.
- System Prompt v2.0 원문에 요청한 Finance 사건 활용 지침을 추가(그 외 내용 유지). News 화면에 Finance 저장 분석 사건 탭을 추가하여 기존 목록/상세 레이아웃 재사용; 기존 사건/기사/공시/정책 탭 유지. 원문, 유형, 날짜, 사실, 산업, 영향, 미확인 항목 및 출처를 제공 범위 그대로 표시.
- 검증: `test_ai_analysis_context.py` 1 passed; 프런트엔드 build 성공(large chunk warning). 직접 Finance API 응답 확인. LLM 호출 0회. id 40, id 44 및 원문 archive 미변경. 백엔드는 재시작하지 않아 신규 proxy/Context 코드 반영 대기.
### 7-5-A.2 Finance 뉴스/산업 동향 UI 이식 및 Context 상태 정정 (2026-12-07)

- Finance `IndustryTrends.jsx` 및 CSS를 Final-project `FinanceIndustryTrends.jsx`/`FinanceIndustryTrends.css`로 직접 이식. Finance 순서의 공시→경제·정책→뉴스 3섹션, 각 기간 필터, 좌 40:우 60 상세, Finance의 기존 요약/주요 사실/중요도 근거/관련 기사/외부환경 분석/원문 표시 로직 유지. AI 요약 실행 버튼 및 Finance 내비게이션은 제외. 기존 `/app/news` 레이아웃에 탭 없이 연결.
- Final-project 인증 API proxy에서 Finance GET `industry-trends/latest`와 `{disclosures|policy|news}`를 `FINANCE_API_BASE_URL`로 전달. Finance 외부환경 분석이 붙은 기존 응답을 그대로 표시; 재수집/재분석/그룹화 없음. Final-project 기존 뉴스/registry API는 삭제하지 않음.
- 실 Finance 응답 확인: 선택 기간 공시 6건, 정책 8건, 뉴스 그룹 4,803건(응답 집계). 세 영역 첫 레코드에서 중요도, 주요 사실, 관련 기사 메타데이터 및 external-environment 분석 필드 제공 확인. 뉴스 데이터는 Finance `groups` 배열을 그대로 사용하며 자동 재계산하지 않음.
- `known_unintegrated_sources` 및 외부환경 상태를 동적 확보 상태로 수정: Finance 사건 분석 feed 22건 / 고유 evidence_id 22개, event_type 기준 news 10, official_document 12를 부분 연동으로 표시. 경제정책은 이 feed에서 별도 유형으로 식별되지 않아 `not_separately_identified_in_event_feed`로 표시(전체 정책 데이터가 미연동이라고 단정하지 않음). Context 기존 내부 분석 및 scenario registry 보존.
- V3 Context 및 실행 검토 자료를 실제 request builder/직렬화로 다시 생성: Context contract/prompt version `7-5-A.2`, Context hash `3bf4b8343a59136eb4b54a0424b61a46faf61ca98b871ea3d66b835a979d8a3f`. 검토 Markdown UTF-8 정상.
- System Prompt의 중복된 scenario_reference_registry 지침 문단 하나를 제거하고 한 번 유지. 나머지 prompt 내용 불변.
- 검증: Finance proxy provider GET 3개 섹션 모두 available 및 상세 필드 확인. `test_ai_analysis_context.py` 1 passed. 프런트엔드 build 성공(큰 chunk 경고). Finance 원천/코드, ERP, AnalysisResult 40/44, archive 미변경. LLM 0회. 백엔드 재시작하지 않았으며 새 proxy/Context는 실행 서버 반영 대기.
### 7-5-A.3 뉴스 화면 한글 깨짐 수정 (2026-12-07)
- `frontend/src/pages/News.jsx`의 페이지 제목·설명에 저장된 물음표 손상을 요청한 한글 문구로 복구하고 UTF-8로 저장.
- `frontend/src/pages/FinanceIndustryTrends.jsx`에서 `????` 및 U+FFFD 손상 문자열 없음.
- `http://127.0.0.1:5174/app/news` Vite 모듈 응답 200; 제목·설명 문자열 포함 확인. 브라우저 상세 상호작용은 미확인.

### 7-5-B 사용자 실행 준비 (2026-12-08)

- 기존 AI 경영 분석 화면의 `지금 분석 실행`은 규칙 기반 데모 API(`/api/analysis/run`) 호출임을 확인. 기존 인증 API helper를 사용하는 `AI 심층 경영 분석 생성` 버튼과 기준일 입력(기본값 2026-12-02)을 추가해 `/api/management-analysis/ai-analysis`로 연결했다. 실행/저장 결과 ID와 모델을 화면에 표시한다.
- Finance `official_document` 12건은 기업 공시로 확정할 수 없어 Context 상태를 `official_documents` 12건 및 세부 유형 미확인으로 수정했다. 사건 22건(뉴스 10, 공식문서 12)과 기존 사건 자료는 변경하지 않았다.
- 프런트엔드 빌드 통과(662 modules). Backend pytest 환경 `C:\venvs\dayribbon\Scripts\python.exe`는 현재 경로에 없어 실행하지 못했다.
- 실제 LLM 호출 0회. Backend Context 메타데이터 변경은 실행 중 서버에 반영하려면 final-project 백엔드 재시작이 필요하다. 사용자 실행 후 AnalysisResult/archive 확인 및 V3 JSON/Markdown 내보내기는 미완료.

### 7-5-B 실제 AI 심층 분석 결과 확보 (2026-12-08)

- 사용자가 실행한 실제 분석의 `AnalysisResult` id 45 및 `LlmCall` 기록을 로컬 DB에서 확인. 모델 `gpt-6.2-sol`, reasoning `medium`, prompt `7-5-A.2`, Context `7-5-A.2`, schema `1.2`, report standard `AI_MANAGEMENT_REPORT_STANDARD.v1.1`.
- Context 292,372 bytes, hash `9031aab28ec33d70391b237e45493e6c4d2541f3ce80f6e2f93e996511269499`; 입력/출력/추론 토큰 96,311 / 11,493 / 202, 처리 168,714ms, `finish_reason=stop`. 비용은 호출 기록에 없어 확인 불가.
- 저장 경로 전 단계 검증 통과 결과로 스키마·근거 ID·시나리오 참조 검증 통과 확인. 구조화 응답: 분야 진단 6, 이슈 6, 위험·기회(outlook) 6, 전략 5, 대안 비교 3. 요청 Context는 22 Finance 사건(뉴스 10, 공식문서 12; 기존 검토자료 기준)을 포함하며 분석 응답에서 Finance 근거 7개를 참조.
- 원문 archive `backend/data/executive_analysis_responses/1/9031aab28ec33d70391b237e45493e6c4d2541f3ce80f6e2f93e996511269499.json` 보존. id 40·44 보존.
- 전체 구조화 결과를 `docs/validation/AI_EXECUTIVE_ANALYSIS_HANBIT_20261202_V3.json/.md`로 UTF-8 저장. 추가 LLM 호출 0회, 코드 및 서버 변경 없음.

### 7-2-3 실제 AI 종합 경영 진단 화면 (2026-12-08)

- `/app/analysis`를 저장된 실제 `AnalysisResult` 조회 UI로 교체. 최신 유효 결과 조회 및 기준일 조회는 기존 인증 API helper와 GET API를 사용하며 페이지 진입만으로 LLM을 호출하지 않는다. GET의 기준일 생략은 현재 기업의 최신 구조화 분석을 반환하도록 보완했다.
- 요약/KPI, 이슈, 분야별 진단, 위험·기회, 전략, 대안, 통합 분석·한계를 접기 UI로 표시. 기준일 선택·결과 조회·실제 분석 생성, 중복 실행 방지, 성공 후 결과 재조회 및 회의실 준비 상태를 추가했다. 저장 응답에 스냅샷 registry/원문 URL이 없어 근거 ID만 노출하고 현재 자료로 대체하지 않는다.
- 검증: `test_executive_analysis.py` 1 passed; 프런트엔드 빌드 통과(662 modules, 기존 번들 크기 경고). 신규 LLM 호출 없음.
- 수정: `frontend/src/pages/AiAnalysis.jsx`, `backend/app/routers/management_analysis.py`. 백엔드 라우트 변경이 있어 재시작 필요. 서버는 현재 사용자가 종료 요청하여 중지 상태이며 자동 재시작하지 않았다.

### 7-2-3.1 최신 AI 분석 조회 422 확인 (2026-12-08)

- 프런트엔드는 초기 최신 결과 조회 시 `GET /api/management-analysis/ai-analysis`로 `as_of` 없이 요청한다. 현재 소스 라우트는 `as_of: date | None = None`이며 기준일 생략 시 해당 기업의 최신 구조화 분석을 반환하도록 되어 있다. 코드 기준 OpenAPI에서 `as_of required=false` 확인.
- 실행 서버 OpenAPI는 아직 `as_of required=true`를 표시해 422 원인은 실행 서버가 수정 전 라우트 코드를 제공하는 것임을 확인. 프로세스 메타데이터 접근이 거부되어 실행 모듈 경로를 추가 확인하지 않았고 종료/재시작하지 않았다.
- 로컬 DB 조회에서 최신 결과 id 45, 기존 44·40이 모두 존재하며 각 결과에 schema version이 저장됨을 확인. 인증 API 재호출 및 LLM 호출 없음.
- 현재 소스 수정 파일은 `backend/app/routers/management_analysis.py`, `frontend/src/pages/AiAnalysis.jsx`(직전 작업). 이 변경을 실행 중 서버에 반영하려면 올바른 final-project 백엔드 재시작 필요.

### 7-2-3.2 종합 경영 진단 UI/UX 개선 (2026-12-08)

- 상단에 기준일/생성·조회, 요약, KPI, CEO 결정 사항을 배치하고 나머지 6개 영역은 내부 메뉴에서 한 영역씩 표시하도록 변경. 이슈·전략은 기본 정보를 우선, 상세는 접기로 제공하며 분야별 진단·위험/기회·근거도 읽기 순서에 맞게 정리.
- 분석 결과 원문, issue_id, strategy_id, analysis_result_id를 보존. 저장된 스냅샷에 근거 registry/원문 URL이 없어 ID만 표시하고 링크/차트는 추가하지 않음. 재무 대상 기간 메타데이터는 조회 API에 없어 미저장으로 명시.
- 검증: id 45의 6개 영역과 화면 데이터 배열 유지 확인; 	est_executive_analysis.py 1 passed; 프런트엔드 build 성공(662 modules, 기존 번들 크기 경고). LLM 호출 없음.
- 수정 파일: rontend/src/pages/AiAnalysis.jsx. 백엔드 재시작 불필요.

### 7-2-3.2 Commercial UX benchmark follow-up (2026-12-08)

- Applied Fathom KPI target/comparison states and evidence drilldown; clicking a headline risk or opportunity navigates to its detail section (Power BI drillthrough pattern).
- Applied Tableau information-density and IBCS conclusion-first visual hierarchy. Evidence IDs remain available; source registry/URLs and verified historical chart snapshots are absent from the saved result, so no links or charts were fabricated.
- References: https://support.fathomhq.com/en/articles/999159-kpi-summary ; https://support.fathomhq.com/en/articles/999198-kpi-explorer ; https://www.alpha-sense.com/resources/product-articles/introducing-deep-research-in-alphasense/ ; https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-drillthrough ; https://help.tableau.com/current/pro/desktop/en-us/dashboards_best_practices.htm ; https://www.ibcs.com/IBCS/.
- Validation: frontend build passed (662 modules; existing chunk-size warning); test_executive_analysis.py passed; no additional LLM calls.

### 7-2-3.3 Strategy rendering error fix (2026-12-08)

- Cause: AnalysisResult 45/schema 1.2 stores strategy effects as a string, while shared TextList called .map() after only checking length. Strategy actions and metrics are arrays.
- Updated frontend/src/pages/AiAnalysis.jsx to normalize string, array, object, and null list inputs; evidence display also accepts scalar or array values. No analysis data was removed.
- Validation: id 45 data contract verified (5 strategies; 6 issues, 6 domain diagnoses, 6 outlook items, 3 alternatives); frontend build passed (662 modules; existing chunk warning). No LLM calls.
- Backend restart is not required.

### 7-2-4 Monthly management report editor AI (2026-12-08)

- Reused the existing `reports` table and API family; added company-scoped availability, ReportContext read, and explicit generation endpoints. Generation checks the signed-in company’s external-AI setting and `require_write`; report reads do not call an AI model. Existing reports/PDF routes remain in place.
- Added a separate strict `ReportResult` schema and validator for evidence, KPI, chart/table, strategy, and issue references. The editor uses `gpt-6.2-sol`, medium reasoning, 8192 completion tokens, a 300-second timeout, and no automatic retry. It archives the raw response before validation and stores only validated reports with source result/version/hash metadata.
- Preserved the exact requested system prompt in `backend/app/services/report_editor_system.md`. Standard v1.2 now distinguishes deep analysis from report editing. New first-stage analyses save their exact optimized input Context as an immutable hash-named snapshot for later report reuse.
- Built review materials from AnalysisResult 45: `AI_REPORT_EDITOR_CONTEXT_HANBIT_202611.json` is 53,780 bytes (SHA-256 `0791ed48b4e58c2f8dd3c63a4ab0833ca17c521366cb158f2e0fddca0f25783f`), with 18 evidence IDs, 0 chart entries, and 0 table entries. Its original input snapshot and source registry were not saved, and its financial target month is not recorded; period alignment is explicitly unverified. No latest ERP/Finance values or source URLs were substituted. The context therefore supports report review but has no verified chart/table data.
- Added the prompt/schema review package at `docs/validation/AI_REPORT_EDITOR_PROMPT.md`. No LLM call was made; AnalysisResult 40/44/45 and their archives were not changed.
- Validation: Python compilation passed and the focused schema/reference test passed using isolated module stubs. The normal pytest command could not load the project fixture because the active Python environment lacks SQLAlchemy; the documented `C:\venvs\dayribbon` interpreter is absent. No dependencies were installed. Backend route/service changes require a final-project backend restart before use.
- Follow-up: after restarting, verify the new report endpoints and run `backend/tests/test_report_editor.py` in the project environment. Existing AI report review remains subject to the missing id45 historical Context and quantitative snapshots.

### 7-2-4.2 ReportContext quantitative registries (2026-12-08)

- Confirmed `_archive_context_snapshot` stores the exact sorted optimized request JSON under company/context hash before the first-stage LLM call, and new AnalysisResult metadata points to it. Existing result 45 has no such pointer or file; no historical snapshot was attached to it. Snapshot writes now reject different content at an already-used hash path.
- ReportContext now distinguishes requested `report_period`, source `financial_period`, and AnalysisResult `analysis_as_of`, plus source/ERP snapshot dates. New analyses save their exact financial period metadata. Report generation and availability are blocked if the source financial month cannot be verified against the requested month; id 45 remains unverified.
- Added extraction-only registries over saved Context data: tables retain each evidence area's original value and source metadata; charts include only multi-period arrays with numeric measures; no values or calculations are synthesized. Stable KPI references use the immutable AnalysisResult id and summary position and retain the saved KPI value/unit/status/evidence IDs. KPI definitions/targets attach only on an exact unique name match from the immutable Context; a KPI summary table is then available. Validation checks selected KPI refs against this registry.
- Exercised registry extraction against the existing 2026-12-02 V3 raw Context for shape validation only (not linked to id 45): 37 multi-period chart candidates, 11 evidence-area tables, and 11 quantitative evidence entries. These include financial trend/bridge, monthly sales and production, purchasing/receipts, and FX cash-flow scenarios. Cross-sectional Finance indicators and event details remain tables; they are not misrepresented as time series. The saved id45 review Context remains unchanged; its historical raw chart/table data is unavailable. The builder can still expose id45's own stored KPI summary separately, with no snapshot targets claimed.
- Context contract is now `7-2-4.2`; prompt and ReportResult schema versions remain unchanged. Focused tests (2) passed for reference rejection, exact data reuse, stable KPI IDs, period match, and immutable snapshot collision. Python compilation passed. No LLM call or backend restart was performed.
- Backend changes require a final-project backend restart. A new manually executed first-stage analysis with a verified monthly financial period will populate the registries for subsequent report generation.

### 7-2-4.3 AnalysisResult 46 report readiness (2026-12-08)

- Read the local database in SQLite read-only mode. AnalysisResult 46 stores `financial_period={from: 2026-11-01, to: 2026-11-30}` and `basis_date=2026-12-02`. Its immutable request snapshot exists at the stored company/hash path (292,372 bytes), matching `input_bytes`; recomputed request hash matches the AnalysisResult, snapshot filename, and raw response archive.
- Built the actual 2026-11 ReportContext from id46 and its saved snapshot through the report service. Period alignment is verified. Registry output: 37 multi-period numeric chart series, 12 tables (11 original evidence-area tables plus saved KPI summary), 11 quantitative evidence groups, 6 stable KPI refs, 9 KPI definitions, and 22 Finance event/source entries. All 18 evidence IDs used in the saved analysis resolve; no references are missing. Finance event URLs are present for all 22 events.
- KPI values remain linked to the saved AnalysisResult by `kpi:{analysis_id}:{summary_position}`. The 9 Python KPI definitions are exposed separately; no automatic name link is claimed where the saved KPI name differs from the definition. No values were recalculated.
- The UI displayed “기간 메타데이터 없음” because `AiAnalysis.jsx` hardcoded that text. It now reads `financial_period`; id46 will display 2026-11. The report editor prompt now explicitly tells the model to select only the most useful charts/tables per key area and avoid duplicate commentary. Prompt version is `7-2-4.3`; model, reasoning level, output schema, and limit are unchanged. Prompt hash participates in report reuse identity.
- Readiness checks passed from stored state: company external-AI permission is enabled, LLM key/endpoint settings are present, month alignment and all evidence references are valid, and no AI editor report exists for this company/month. No report-generation request or LLM call was made. Exact endpoint: `POST /api/reports/ai/generate?period=2026-11&analysis_result_id=46` using an authenticated write-capable session. Readiness endpoint: `GET /api/reports/ai/availability?period=2026-11&analysis_result_id=46`.
- Two focused schema/registry/snapshot tests and backend compilation passed. Frontend build passed (662 modules; existing chunk-size warning). Backend code/prompt changes require a final-project backend restart; no restart was performed.

### 7-3 AI 경영전략 회의실 백엔드 MVP (2026-12-08)

- 실제 구현: `backend/app/models.py`에 기업/분석/전략/생성자 참조를 갖는 StrategyMeeting, 메시지 원문·상태·모델/사용량/종료 메타데이터를 갖는 StrategyMessage를 추가했다. `backend/app/routers/strategy_meetings.py`에 생성·목록·상세·전송 API, `backend/app/services/strategy_meeting.py`에 기존 분석과 불변 Context를 이용한 상담을 구현하고 `main.py`에 라우터를 등록했다. 기존 SQLite 엔진과 개발 환경 create_all을 재사용한다.
- 회의는 시작 시 유효 AnalysisResult와 선택 전략(선택 사항)을 고정한다. 기업 소속과 쓰기 역할을 검사하며 모든 회의 조회를 활성 기업으로 제한한다. 외부 AI 허용·월간 토큰 예산·설정을 전송 전에 확인한다. 동시에 생성 중인 회의는 409로 차단한다. 사용자 질문은 호출 전에 저장하며 실패 질문은 failed로 남기고 자동 재시도하지 않는다.
- 기존 llm_provider의 단일 Chat Completions 호출을 재사용한다. gpt-6.2-sol / medium / 4096, timeout 300초. 저장된 요약·주요 이슈·선택 전략과 관련 근거를 제공하고 추가 조건은 가정으로 구분한다. 스냅샷 경로를 기업 디렉터리와 hash 이름으로 제한하며 스냅샷 미저장을 명시한다. 큰 목록은 12건/제외 건수로 표현하고 입력 과다 시 413으로 중단한다. 신규 계산·ERP/Finance 조회 없음.
- `backend/tests/test_strategy_meetings.py` 핵심 테스트 2건 통과: 격리 SQLite에서 회의·연속 대화 저장/재조회, 최신 분석 선택 및 회의 분석 ID 고정, 실제 요청 모델·추론·한도·정량 근거 구성, 조회 시 호출 없음, 미인증·다른 기업·VIEWER 차단, 잘못된 전략 차단, 외부 AI 미허용 차단, 호출 실패 보존 및 단일 호출, 생성 중 요청 차단. LLM은 mock으로만 검증했다. 실제 LLM 호출 0회, 운영 DB 및 기존 분석/보고서 변경 없음.
- 프런트엔드는 이번 범위에서 수정/빌드하지 않았다. 프런트엔드 연결 규격은 `docs/STRATEGY_MEETING_API.md`. final-project 백엔드 재시작 필요(자동 재시작하지 않음). 운영 중 비정상 종료 시 남는 pending/busy 복구는 후속 보완 대상이다. TiDB·DATABASE_URL·환경변수·Finance·ERP·Git 작업 없음.

### 7-3-B AI 경영전략 회의실 UI 및 API 연결 (2026-12-08)

- 기존 `AiAnalysis.jsx` 회의실 탭에 `StrategyMeetingRoom.jsx`를 연결했다. 분석 대상 기간/기준일, 최신 저장 분석 기반 전략 선택, 이전 회의 목록·재조회, 새 전략/종합 회의, 채팅·생성 상태·오류 재조회 및 VIEWER 읽기 전용 처리를 제공한다. 재개 회의는 서버가 반환한 해당 회의의 고정 분석/전략을 표시한다.
- API 명세의 생성·목록·상세·메시지 전송 경로를 기존 인증 `api` helper로 호출한다. 추천 질문은 현재 선택 전략을 기반으로 구성하며 기업명/수치 하드코딩은 없다. Markdown은 외부 라이브러리나 raw HTML 없이 제목·목록·강조·코드·표와 http(s) 링크만 React text node로 렌더링한다. 재전송은 자동으로 하지 않는다.
- Context 검토 결과 기존 백엔드는 저장된 심층 분석, 관련 불변 정량 근거, 전략·이슈를 활용했으나 연결된 월간 AI 보고서는 제외하고 있었다. 해당 AnalysisResult ID를 metadata에 가진 기존 AI 보고서가 있을 때만 저장된 report와 report_context를 재사용하도록 `strategy_meeting.py`를 최소 보완했다. 최신 ERP/Finance 조회·LLM 추가 호출 없음.
- `test_strategy_meetings.py` 2건 통과(저장 분석 및 연결 보고서 Context 포함 확인, API/권한/대화 흐름 기존 검증). 프런트엔드 빌드 성공(665 modules, 기존 500KB 청크 경고). 실제 LLM 호출 0회. 백엔드 테스트용 Provider mock만 사용.
- 수정: `StrategyMeetingRoom.jsx`, `AiAnalysis.jsx`, `strategy_meeting.py`, `test_strategy_meetings.py`, 본 기록. 브라우저 수동 확인은 미수행. 새 UI는 프런트엔드 재로딩으로 반영 가능하며, 변경된 report Context는 final-project 백엔드 재시작 후 적용된다. API 명세는 `docs/STRATEGY_MEETING_API.md`.

### 7-3-B.1 회의실 프롬프트 및 Context 범위 보완 (2026-12-08)

- 회의실 SYSTEM에 신규 사업 아이디어의 적극 검토, 일반 경영·재무·경제·산업 지식 활용, 확인 기업 데이터/기존 AI 의견/일반 지식/사용자 가정/새 추론의 구분, 최신 정보 미제공 시 사실로 단정 금지, 경영 외 질문 안내를 추가했다.
- 저장 분석의 전략 선택 시 관련 이슈 외 다른 경영 이슈의 근거 ID도 참조 수집에 포함해 전략 외 분야의 질문에 필요한 저장 evidence를 제외하지 않도록 했다. 선택 전략 집중과 최신 데이터 재조회 금지는 유지한다. 불변 snapshot에 대해 기존 executive_analysis `_context_hash`와 Decimal 직렬화기를 재사용해 identity hash를 검증한다. 실제 최신 저장 분석 46의 292,372바이트 스냅샷에서 재계산 일치 확인.
- 분석 46 및 연결된 월간 보고서의 실제 회의 Context는 약 126,210자 / 158,398 UTF-8 bytes, 그중 축약한 보고서 본문은 약 11,754자였다. 보고서에서 요약, 분석 제목/의견, exhibit 제목·의견·근거, 전략 실행계획 및 대안만 전달하고 중복 `report_context` registry/차트·표 원자료는 제외한다. 현재 160,000자 제한 안에 들어오며 최초 질문 413을 유발하지 않는다. 대화가 길어져 제한에 도달하면 기존처럼 413 처리한다.
- 회의실 API 테스트 2건 통과. 실제 LLM 호출 없음. 코드·문서 수정만; 저장 분석·보고서와 DB 데이터 변경 없음. 백엔드 수정이므로 final-project 백엔드 재시작 필요.

### 7-3-B.2 회의실 진입 오류 수정 (2026-12-08)

- 원인: 공통 `api()`는 JSON 본문을 직접 반환하고 회의 목록 API는 `{items,total}`이다. 그러나 UI `loadMeetings()`는 상태만 설정하고 반환값이 없었으며, Promise 결과에서 `list.items`에 접근해 `Cannot read properties of undefined (reading 'items')`가 발생했다.
- 수정: 로더가 API 응답을 반환하고 `items` 배열을 검증하도록 했다. 초기 분석·목록 조회를 `Promise.allSettled`로 분리해 목록이 비어도 저장 분석으로 새 회의를 시작할 수 있다. 분석 404는 결과 없음 안내, 다른 API 오류는 조회 실패로 구분한다. 기존 AnalysisResult API 응답의 최상위 `analysis` 및 id 46 형식을 그대로 사용한다.
- 핵심 확인: jsdom API fixture 검증 1건 통과(회의 0건 + 저장 분석 전략이 렌더링되고 새 회의 버튼 유지); 프런트엔드 빌드 통과(665 modules, 기존 청크 크기 경고). LLM 호출 없음.
- 수정 파일: `frontend/src/components/StrategyMeetingRoom.jsx`, `frontend/scripts/verify-strategy-room-load.mjs`, 본 기록. 백엔드·API 변경 없음, 서버 재시작 불필요. 프런트엔드 새로고침으로 반영.

### 7-3-C AI 경영전략 회의실 UI 개선 (2026-12-08)

- 기존 탭에 기업과 분석 기간, 기준일, 연결 상태를 표시했다. 추천 전략과 이전 회의는 왼쪽에서 찾을 수 있고, 오른쪽은 별도로 스크롤되며 입력 영역은 하단에 남는다. 화면이 좁으면 두 영역을 세로로 배치한다.
- 기존 분석의 이슈·전략·KPI·전망에서 추천 상담 주제를 구성한다. 첫 자유 질문이나 추천 질문을 보낼 때 회의를 자동 생성하고 선택한 전략 ID를 전달한다. 이전 회의는 조회 API로 열며 익숙한 회차를 다시 선택할 수 있다.
- Power BI Copilot의 첫 질문 제안과 답변 복사, AlphaSense Generative Search의 근거 확인 흐름을 참고했다. 회의 데이터에서 실제로 일치하는 근거 ID를 찾으면 연결된 분석 항목명과 원본 ID를 펼쳐 보여준다. 확인 가능한 원문 링크는 답변에 저장된 링크를 그대로 사용한다.
- 사용자·AI 메시지를 구분하고 제목·목록·표를 React 요소로 표시한다. 답변 복사는 저장된 원문을 사용한다. 전송 중 중복 요청을 막고, 실패하면 저장 기록을 재조회해 질문을 다시 입력할 수 있게 한다.
- 수정 파일은 `StrategyMeetingRoom.jsx`, `StrategyMeetingRoom.css`, `AiAnalysis.jsx`, `verify-strategy-room-load.mjs`이다. 모의 API로 최초 진입·자유 질문·전략 선택과 추천 질문·이전 회의 조회·중복 차단·실패 복구·Markdown·복사를 검증했다. 핵심 검증 1건과 프런트엔드 빌드 통과. 실제 LLM 호출 0회. 백엔드 재시작 불필요.

### 7-2-5.1 전문 웹 경영 보고서 간결화 (2026-12-08)

- 수정: `frontend/src/pages/Reports.jsx`, `frontend/src/components/MonthlyReport.jsx`; 검증: `frontend/scripts/verify-monthly-report-compact.mjs`. 헤더·본문 여백을 줄이고 기존 목차, 조회·생성, 규칙 기반 보고서와 PDF 경로를 유지했다.
- 요약 메시지 3개, 위험·기회 각각 2개, CEO 결정 첫 항목을 우선 표시하고 나머지는 문장 절단 없이 펼치도록 했다. KPI 6개와 저장된 조건·수치는 보존한다. 분야별로 AI가 선택한 순서의 최대 2개 자료를 기본 표시하고 동일 data_ref/근거의 반복 자료 및 추가 설명은 상세로 제공한다.
- 전략은 우선순위·전략명·담당·시점·효과 요약표로, 실행 방안·제약·성과 측정은 접이식으로 구성했다. 대안은 간결한 표와 권장안을 표시한다. 문자열 배열 간 연결 ID가 없으므로 대안과 비교 의견을 순서만으로 연결하지 않고 비교 의견·조건을 상세에 보존했다.
- registry 표는 실제 스칼라 값을 행·열로 표시하고 중첩 자료는 상세 열로 이동했다. 현금흐름 시나리오는 최저 잔액·날짜·부족일·필요 유동성을 비교하며 가정과 대출 명세를 보존한다. 차트 높이는 320→240px, 기본 계열은 같은 유형 최대 3개로 제한하고 금액·수량과 비율은 범례로 전환한다. 행의 단위/통화가 서로 다르면 차트를 비교표로 대체한다. 원본 데이터·tooltip·범례·실적/전망 설명은 유지한다.
- Finance 사건은 해당 분야/자료의 정확한 evidence_id로 명시적으로 인용된 사건만 우선 표시(최대 3개)하고 나머지 사건과 원문 링크는 상세로 보존했다. 분석 근거·한계는 기본 접힘 상태다. 원본이나 새로운 수치를 생성하지 않았다.
- 로컬 SQLite 읽기 전용으로 실제 저장 AI 보고서 id 3(원천 AnalysisResult 46)을 읽어 검증했다. 핵심 2건 통과: (1) 요약·위험/기회·CEO 결정·분야 의견·전략 실행/효과/제약/지표·대안 원문 보존, 시나리오 금액 기본 표 노출, 기본 접힘 및 UTF-8; (2) 저장된 재무 registry SVG와 범례 전환, 금액과 비율의 분리 표시. 운영 DB 쓰기·API/LLM 호출 없음.
- 검증 스크립트의 최초 시도는 큰 저장 Context에 대한 subprocess 출력 버퍼 한도로 중단되어 버퍼만 확장했다. 이후 기본 계열 정렬로 인한 차트 검증 실패를 수정하고 두 검증 모두 통과했다. `npm.cmd run build` 성공(664 modules, 기존 번들 크기 경고). PowerShell의 npm.ps1 실행 정책 차단은 npm.cmd로 해결했다.
- 한계: 실제 로그인 브라우저의 화면 높이와 읽기 시간은 미측정이므로 변경 전 대비 50~60% 노출량 달성은 수치로 확정하지 않는다. DOM 검증은 상세 접힘과 원문 보존을 확인하는 용도다. 백엔드 변경·재시작 불필요. 추가 LLM 호출 0회, 저장 결과·archive·TiDB 설정 변경 없음.

### 7-2-5 CEO용 인터랙티브 월간 보고서 (2026-12-08)

- `/app/reports`를 경영진 요약·KPI·위험/기회·CEO 결정 사항을 먼저 보여주는 전체 폭 보고서로 구성했다. 목차 이동, AI가 선택한 sections/exhibits 표시, 전략 실행 계획과 대안 비교, 접이식 근거와 Finance 원문 링크를 제공한다. 기존 규칙 기반 보고서는 별도 표시하며 기존 PDF 다운로드를 유지한다.
- `Reports.jsx`는 기존 인증 API helper로 목록·월별 availability·조회·생성을 호출한다. 유효 분석의 재무월 목록으로 기본 대상 월을 정하고, 최신 유효 AnalysisResult를 해당 월에서 찾는다. 기업·월·결과 ID 하드코딩 없음. 명시적 생성 클릭에만 POST하며 중복 클릭을 막는다. 실패 시 기존 정상 보고서를 유지한다.
- 생성되는 `reports.content.report_context`에 당시 사용한 registry·KPI·근거·회사·기간을 함께 저장한다. 보고서 렌더링은 이 저장된 자료만 사용하며 현재 ERP/Finance를 재조회하지 않는다. 과거 보고서에 Context가 없으면 미저장 안내를 표시한다. 기존 결과는 수정하지 않았다.
- `MonthlyReport.jsx`는 선택된 data_ref만 렌더링한다. 실제 다기간 수치 배열은 Recharts 막대/선 혼합 차트, 비율은 별도 %축, 원본 날짜 범위·단위·출처를 표시한다. tooltip과 범례 숨김/표시, 원본 자료 펼치기를 제공한다. 시계열 형태가 아니면 표로 표시하며 보간·목표 추정·새로운 계산을 하지 않는다. 원본 KPI 이름과 검증되지 않은 정의를 임의 연결하지 않는다.
- Fathom 공개 보고서의 경영진 요약→재무·고객·현금흐름 상세 흐름과 핵심 수치 강조를 참고했다. IBCS의 결론형 제목·실적/전망 구분, Power BI/Tableau의 tooltip·간결한 탐색, AlphaSense의 접이식 근거/원문 확인을 적용했다. 참고: https://www.fathomhq.com/reports 및 https://files.fathomhq.com/sample-reports/Monthly_Management_Report_Lumin_Digital.pdf .
- 수정 파일: `frontend/src/pages/Reports.jsx`, `frontend/src/components/MonthlyReport.jsx`, `frontend/src/components/LegacyReportContent.jsx`, `backend/app/services/report_editor.py`, `backend/app/routers/reports.py`; 검증 파일: `backend/tests/test_report_web.py`, `frontend/scripts/verify-monthly-report.mjs`.
- 검증: 격리 테스트 DB에서 mock LLM 응답으로 availability→생성→저장된 Context 조회→동일 결과 재사용을 확인했다. 실제 저장된 Context의 재무 추세로 차트 SVG·범례 및 표·KPI·누락 자료 안내를 jsdom/React로 렌더링했다. 운영 DB에는 테스트 보고서를 저장하지 않았다. 실제 LLM 호출 0회. 프런트엔드 빌드 성공(664 modules, 기존 번들 크기 경고).
- 제한: 실제 AI 편집 결과는 아직 생성하지 않았으므로 최종 콘텐츠/차트 선택 품질은 사용자의 최초 생성 후 확인해야 한다. 웹 보고서 테스트는 jsdom 기반이며 실제 로그인 브라우저 확인은 미수행. 신규 PDF/이메일·워터폴 전용 차트는 구현하지 않았고 손익 변동은 원본 비교 자료로 표시한다. 백엔드 반영을 위해 final-project 백엔드 재시작 필요(자동 재시작 안 함).
- 사용자 실행: 백엔드 재시작 후 기존 로그인 상태에서 월간 경영 보고서 메뉴 → 대상 월 선택 → 생성 준비 완료 확인 → 전문 보고서 생성 버튼 1회 클릭. 저장된 보고서 선택/새로고침은 LLM 호출 없음.


### Finance EC2 API ?? (2026-12-08)

- ?? `.env`? `FINANCE_API_BASE_URL`? `https://ajb-finance.duckdns.org`? ???? `.env.example` ???? ???? ????. ?? ?? ??? ????. Render?? ?? ??? ????? ???? ??.
- ?? ??? ?? GET ???? FinanceMarketProvider, ?? ???? UI? ?? ??/?? ??, ?? ?? ? ???? ?? ??? ? Base URL? ???? ????. Finance API ?? ??? Final-project DB? ???? ??? ?? ???. ?? `localhost:8002` ??? ????? ??? ?? ?? ????? ?? ???? ?? ???? ??? ???.
- ?? ?? GET 3? ??: ????? ?? ???? 48?(HTTP 200), ?? ?? 15?(HTTP 200), ???? ?? ?? 22?(HTTP 200). ?? ?? ?? ????? ??? ???? ?? ???? ?? ???? ??.
- ?? ?? ??. ?????????? ??? ??. ????? ?? ? ?? ???? ??? ???? ???. ?? ???? ?????, ?? ?? ??? ????? ?? Base URL ?? ????? ?? ???? final-project ??? ???? ????. ?? UI/API ?? ??? ????? ??? ???? ????.

### 7-3-C.1 회의실 사용성 마무리 (2026-12-08)

- 회의실 활성 탭에서만 앱 메인 스크롤을 잠그고, 분석 제목·상위 탭은 고정했다. 남은 영역을 회의실이 채우며 왼쪽 전략/회의 이력과 오른쪽 대화 본문만 내부 스크롤한다. 입력창은 채팅 하단에 고정되고, 좁은 화면은 목록·대화를 별도 행으로 배치한다. 다른 진단 화면에는 스크롤 규칙을 적용하지 않는다.
- 왼쪽 추천 전략이 최신 저장 AnalysisResult의 `analysis.strategies`에서 온다는 점과 재무 대상 월을 표시한다. 선택 전략의 상담 질문 4개는 연결된 경영 이슈, 실제 실행 방안·시점, 근거와 일치하는 KPI, 기록된 비용·제약 및 기대 효과를 사용한다. 해당 자료가 비어 있으면 일반적인 질문 문구로 대체한다.
- 수정: `StrategyMeetingRoom.jsx`, `StrategyMeetingRoom.css`, `AiAnalysis.jsx`, 기존 회의실 검증 스크립트. 저장 구조/API 및 백엔드 변경 없음.
- 검증: 실제 자료를 모사한 React/jsdom 핵심 검증 1건에서 4개 추천 카드와 저장 분석 출처, 문제·실행안·KPI·제약 기반 질문을 확인했다. 프런트엔드 빌드 통과(666 modules, 기존 청크 크기 경고).
- 실제 LLM 호출 0회. 백엔드 재시작 불필요. 브라우저 새로고침으로 반영.

### 7-3-D 기업 맞춤형 상담 질문 (2026-12-08)

- 기존 분석은 회의실의 **맞춤 질문 생성** 버튼에서 모델 `gpt-6.2-sol / medium`을 한 번 호출한다. 저장 분석, 검증된 불변 Context, 동일 분석에 연결된 월간 보고서가 있으면 그 보고서의 핵심 내용을 사용한다. SQLite `strategy_question_sets`에 기업과 분석 ID를 연결해 저장한다. 생성 중 다른 요청과 완료 후 재호출을 차단하며, 조회에는 LLM을 사용하지 않는다.
- 신규 심층 분석은 기존 호출에서 `consultation_questions`를 함께 생성해 `AnalysisResult.details.analysis`에 저장한다. 프롬프트 7-3-D, System 2.1, 스키마 1.3을 적용했다. 종합 및 전략별 각 4개, 질문 중복, 전략·이슈·근거 ID를 검증한다. 이전 스키마의 분석과 원본 보고서는 기존 데이터로 조회한다. 로컬 SQLite 읽기 전용 확인에서 분석 46의 기존 불변 Context 해시가 일치했다.
- 기존 회의실에 분석별 질문 조회, 명시적 생성 및 전략별 카드 전환을 연결했다. 생성 오류 시 일반 추천 질문과 자유 입력을 사용할 수 있다. 수정은 백엔드 `strategy_questions.py`, `strategy_meetings.py`, `strategy_meeting.py`, `executive_analysis.py`, `models.py` 및 프런트엔드 `StrategyMeetingRoom.jsx/.css`에 적용했다.
- 격리 SQLite·모의 LLM 핵심 검증과 React 회의실 핵심 검증 각 1건, 프런트엔드 빌드 통과. 실제 LLM 호출 0회. 로컬 백엔드를 재시작하면 기존 초기화 경로에서 질문 저장 테이블이 만들어진다.

#### 7-3-D 회의실 UI 추가 반영 (2026-12-08)

- 최초 진입과 새 종합 회의에서 아이콘·제목·안내를 중앙에 배치했다. 하단에서 바로 자유 질문을 보낼 수 있다. 전략을 선택하면 실행 상담 제목과 해결 과제를 보여주고, 저장된 맞춤 질문 4개를 2열로 표시한다. 질문 생성 실패 시 일반 질문이 대체 안내로 표시된다. 상담을 시작하면 채팅 본문이 표시된다.
- 회의실 입력창의 포커스 표시는 둥근 외곽 테두리와 약한 그림자로 적용했다. 변경 파일은 `StrategyMeetingRoom.jsx`, `StrategyMeetingRoom.css`, `verify-strategy-room-load.mjs`다. 모의 API 기반 회의실 검증 1건 및 프런트엔드 빌드가 통과했다. 실제 LLM 호출 0회.

### 7-3-D.1 맞춤 질문의 길이와 표시 조건 (2026-12-08)

- 로컬 SQLite 읽기 전용 확인에서 분석 ID 46에 내장 질문이 0개였고 별도 저장 테이블도 아직 생성되지 않았다. 기존 UI는 저장 질문 조회가 실패하면 생성 버튼을 재조회 버튼으로 바꾸고 조합 질문을 노출했다. 수정 후 질문 API가 LLM 출처임을 표시하며 회의실은 선택 전략의 저장 질문만 카드로 보여준다. 카드가 없으면 전략 안내 아래 생성 버튼과 자유 입력을 제공한다.
- 기존 분석용 생성과 신규 심층 분석에 공통으로 종합·전략별 각 1~4개, 질문 최대 3문장, 전략·이슈·근거 ID 검증을 적용했다. 신규 분석 프롬프트는 7-3-D.1(System 2.2)이다. 이전 질문 기록은 원문 및 근거와 함께 조회한다.
- 분석 46의 기존 회의 3건에는 모두 메시지가 있었다. 목록 API와 전송 직후 목록 표시를 수정해 메시지가 없는 회의는 숨긴다. 기존 회의와 메시지는 보존한다.
- 핵심 검증 2건과 프런트엔드 빌드 통과. 실제 LLM 호출 0회. 로컬 백엔드 재시작 시 질문 저장 테이블과 변경 API가 적용된다.

### 7-3-D.1 회의실 입력 포커스 스타일 (2026-12-08)

- 회의실 입력창에만 포커스 색상 `#6366B8`, 은은한 2px 외부 강조 및 150ms 전환을 적용했다. 테두리 두께와 둥근 모서리는 유지하며 textarea 기본 파란 outline 제거 규칙을 유지한다.

### 7-4 경영 위험 시뮬레이션 (2026-12-08)

- `/app/simulation`에 자금 및 투자, 재고 및 공급망, 외부환경 위험 탭을 연결했다. 최초 조회에 기준 전망을 보여 주며 계산 뒤 핵심 지표, 차트, 가정, 수치를 비교할 수 있다. 실적 출처와 시연 여부를 화면에 표시한다.
- 자금은 기존 ERP provider와 `cash_forecast`로 13주 원화 전망을 계산한다. 조달, 설비투자 집행·보류·일정 변경·분할, 수금과 지급일 변경을 지원한다. 기본 전망에는 설비투자가 없으므로 보류 효과는 0원이다. 신규 자금 이자·상환과 대출 만기 연장은 미지원이다.
- 재고는 기존 BOM·생산·발주 기반 `inventory_analysis`를 사용한다. 확정·전체 계획, 기존 입고일 변경·분할, 추가 구매를 지원한다. 비용은 확인된 거래 단가가 있을 때 산출한다. 생산계획 자체 변경 및 납품 차질 수량은 미지원이다.
- 외부환경은 기존 시나리오 프리셋과 내부 위험 등급 기준을 재사용한다. 환율의 순외화 노출, 변동금리 원금과 적용 기간, 환율 효과를 제외한 원자재 가격, 변동비 차감 후 매출 효과를 구분한다. 원화로 검증된 외화 유입·유출 합계가 없으면 사용자 가정을 입력해야 한다.
- `simulation_runs`에 기업별 조건과 결과를 선택 저장한다. 추천 전략에서 이동하면 분석·전략 ID를 검증하여 기록에 연결하고 ERP 전망 기준일을 별도 표시한다. SQLite 백엔드 재시작 시 테이블이 생성된다.
- ERP v4 검증에서 무변경 현금 일말 잔액 92개가 기존 전망과 일치했다. 조달 5억 원과 설비투자 4.5억 원, 수금일 3일 연기 사례의 최저 잔액은 -24.82억 원에서 -24.32억 원, 추가 필요 유동성은 34.82억 원에서 34.32억 원이었다. 구리 680kg 추가 입고로 최대 부족량은 679.5kg에서 0kg으로 감소했다. 핵심 API 검증 2건 및 프런트엔드 빌드 통과. 실제 LLM 호출 0회.
- 기준 전망 비교, 자금과 수금 일정, 입고 조건 및 수치 슬라이더 설계에 참고했다. [Fathom](https://support.fathomhq.com/en/articles/9487016-forecast-what-ifs) · [Agicap](https://agicap.com/en-us/features/cashflow-forecast/) · [Anaplan](https://www.anaplan.com/solutions/supply-planning-software/) · [Power BI](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-what-if)

### 7-4-B 시뮬레이션과 전략 회의 연결

- 탭 상태가 바뀐 첫 렌더에서 이전 탭의 `baseline`이 남아 있었다. 재고 탭은 현금 응답에 없는 `options.materials.map`에 접근했고, 외부환경 탭도 이전 응답에 없는 옵션을 읽었다. 요청 URL과 응답 종류를 확인해 현재 탭에 맞는 응답만 표시한다. 조회 중, 원천 자료 없음, 요청·응답 오류를 각각 표시한다.
- 추천 전략과 상담 화면에서 시뮬레이션으로 이동할 수 있다. 저장된 근거 ID로 관련 탭을 선택하고 전략명, 관련 문제, 분석과 계산 기준일을 표시한다. 투자 금액·일자와 입고량·예정일을 원천 데이터에서 표시한다. 날짜와 입력 검증을 통과한 구조화 조건만 시작값에 쓰며, 현재 분석 46의 전략에는 구조화된 변경값이 없다.
- 시작된 회의에서 계산하면 조건과 결과를 저장한다. 첨부 버튼은 같은 기업·분석·전략·회의를 검증한 뒤 `meeting_simulations`에 연결하고 기존 회의로 돌아간다. 첨부 여러 건, 중복 첨부 방지, 요약 카드, 상세 재조회와 대화 보존을 지원한다. 다음 상담에는 기준일·기간·조건·비교 KPI·계산 한계를 포함한 요약을 전달한다.
- 시뮬레이션 이력 API는 분석 및 전략 ID로 조회할 수 있다. 의사결정·후속 조치 화면과 보고서 편집 연결은 이번 범위에 포함하지 않았다. 기존 분석과 보고서를 재생성하지 않았으며 실제 LLM 호출은 0회다.
- 핵심 검증 2건 통과. 모의 브라우저에서 세 탭과 지연 응답, 자료 없음과 오류, 회의 복귀와 카드 표시를 확인했다. API에서 저장·중복 첨부·권한과 전략 검증·기존 대화·상담 입력을 검증했다. 프런트엔드 빌드 통과. 새 연결 테이블과 API 적용을 위해 로컬 백엔드 재시작이 필요하다.

## GitHub develop 통합 사전 점검 (2026-12-08)

- 현재 브랜치 `final_AJB` (`e6ef67d`), remote `origin`은 `https://github.com/tjdrms8353-spec/final-project.git`. `git fetch origin` 성공; `origin/develop` 최신은 `8f795c4`. 현재 브랜치는 develop보다 3개 커밋 앞서고 17개 커밋 뒤처져 있다. 작업 트리 미커밋 변경 및 미추적 파일이 있어 아직 통합 준비 완료 상태가 아니다. 이번 점검에서 commit/push/merge/rebase는 수행하지 않았다.
- 미커밋 파일은 `.env.example`, 백엔드 `main.py/models.py/management_analysis.py/reports.py/simulation.py`, 관련 분석 서비스·테스트, `AiAnalysis.jsx/Reports.jsx/Simulation.jsx`, 회의실·보고서·시뮬레이션 신규 컴포넌트/API 서비스 및 검증 스크립트다. 한빛세미텍 `demo_data` v1~v3와 보고서/회의 API 문서도 미추적이다. ERP v4 데이터 및 기존 생성기·가이드는 현재 개인 브랜치에 추적되고 있다. 새 `StrategyMeeting`, `MeetingSimulation`, `SimulationRun`, 질문 저장 모델은 `models.py` 및 SQLite 개발용 `Base.metadata.create_all`에 포함된다.
- 비밀정보: 루트 `.env`는 `.gitignore`로 제외되며 현재 Git 추적되지 않는다. `backend/data/`의 SQLite DB도 ignore되어 추적되지 않는다. `.env.example`에는 설정 이름과 예시만 둬야 한다. 다만 `.gitignore`가 `docs/validation/`을 제외하지 않는다. 실제 기업 분석/보고서 검토 자료와 임시 응답 등 15개가 이미 개인 브랜치 Git 이력에 추적되고 있고, V3 분석 및 보고서 편집 자료 4개는 미추적 상태다. 이 파일들은 개인 영업정보·응답 원문을 포함할 수 있으므로 팀 통합 후보에서 제외해야 한다. 로컬 보존 요청에 따라 파일은 삭제하거나 이력은 변경하지 않았다. 이 보안 정리가 완료되기 전에는 브랜치 통합을 보류한다.
- 통합 충돌 가능성이 높은 겹침 파일은 `.env.example`, `backend/app/main.py`, `backend/app/models.py`, `docs/DEVELOPMENT_PROGRESS.md`다. 원격 develop은 사업자 인증·내부 데이터 관리·대시보드·마이그레이션 및 보고서 PDF 관련 변경을 포함하므로 해당 기능과 개인 기능을 함께 보존하는 병합 검토가 필요하다.
- Finance 기본값은 `http://127.0.0.1:8002`이며 `.env.example`에 `FINANCE_API_BASE_URL`이 문서화되어 있다. `render.yaml`에는 이 환경변수가 없어 Render에서 별도 설정하지 않으면 localhost 기본값을 사용한다. 배포 전 `FINANCE_API_BASE_URL=https://ajb-finance.duckdns.org` 설정이 필요하다. Docker 시작 시 `alembic upgrade head`를 실행하지만 현재 migration 디렉터리에 신규 시뮬레이션/회의 테이블 migration이 없어 운영 DB 반영 전 migration 추가가 필요하다.
- 기존 보류 사항을 유지한다. 내일 진행: (1) 위험 시뮬레이션 최종 기능 및 양방향 연결 검증, (2) 알림 센터 고도화, (3) 의사결정 및 후속 조치 구현, (4) 보고서와 시뮬레이션 연결 확인. 기존 실제 브라우저 검증 및 분석/보고서 후속 보완 항목은 종전 기록을 덮어쓰지 않고 유지한다.
- 검증: `git status`, ignore/tracked 파일, 브랜치 이력·변경 경로, Render 및 Alembic 설정만 확인했다. 테스트·빌드·서버·DB 변경 없음.

## 2026-12-08 — final_AJB 기능의 develop 통합

- 최신 develop 기준에 공유 대상 작업만 반영했다. 원본 개인 브랜치의 커밋, 작업 트리, DB 및 개인 검증 자료를 보존했다. 추적된 검증 자료 15개와 미추적 검증 자료 4개, ERP v1~v3, 로컬 DB 및 비밀 설정은 통합에서 제외했다.
- 팀의 사업자 승인 및 재인증, 내부 데이터와 월별 마감 상태·이력 링크를 AI 경영 분석, 월간 보고서, 전략 회의, 시뮬레이션 기능과 연결했다. 기존 ERP v4 패키지에는 Git 줄 끝 설정을 적용해 Windows에서도 manifest 해시를 보존한다.
- 분석·보고서는 기존 테이블을 사용한다. Alembic 단일 head `f04c719a2e63`에서 팀과 기업 분석 설정 분기를 연결하고 시뮬레이션, 회의, 메시지, 추천 질문, 회의·시뮬레이션 연결 테이블을 추가한다.
- Render 백엔드에 공개 Finance API 주소를 지정하고 Docker 빌드에 ERP v4 패키지를 포함했다. 기존 운영용 DB 설정은 유지한다. 로컬 파일에 저장되는 분석 스냅샷·응답 아카이브는 기존 저장 방식을 유지한다.
- 프런트엔드 빌드, 백엔드 import, 격리 SQLite의 팀 버전에서 새 head로 업그레이드, 회의·시뮬레이션 연결 및 보고서 저장·재사용 핵심 검증 각 1건을 통과했다. 실제 LLM 호출은 없었다.
- 내일은 위험 시뮬레이션 및 회의 양방향 연결의 브라우저 최종 검증, 알림 센터 고도화, 의사결정과 후속 조치 구현, 보고서와 시뮬레이션 연결을 진행한다. 기존 보류 항목은 유지한다.

## 2026-12-09 — develop 기반 개인 작업 환경 및 CI 복구

- 기존 폴더에서 `origin/develop`의 `5d7215c`를 기준으로 개인 브랜치 `final_AJB-develop`을 만들었다. 이전 브랜치 `final_AJB`와 원격 커밋 `2b96bd6`의 이력을 보존했다. 해당 커밋의 37개 변경 경로에서 개인 자료, 임시 파일, 점검 대상 인증정보 패턴을 발견하지 않았다. 이전 개인 이력의 검토 자료는 새 브랜치의 이력에 포함하지 않았다.
- CI 실패 6건을 수정했다. 재무 업로드가 ERP 검증 월의 원본 fixture를 덮어쓰지 않도록 테스트 월을 분리했다. 재무 도우미는 현재 기업 동의 상태를 명시해 검사하고 종료 시 복원한다. 기존 LLM 성공 테스트는 자신의 호출 기록만 검증한다. Finance 카탈로그 Mock은 데이터 유형별 응답과 이력 없음 응답을 구분하며, 시장 지수 테스트는 실제 쿼리 인코딩으로 기간을 검증한다. 보고서 fixture에 KPI registry와 유효한 참조를 추가했다.
- CI와 같은 `python -m pytest tests -q`를 격리 SQLite에서 한 번 실행해 238개가 통과했다. 실행 환경은 Windows와 Python 3.13이다. 실제 LLM 호출은 없었다.
- SQLite 온라인 백업과 개인정보 파일 백업을 로컬 제외 경로에 저장했다. 복사본에서 검증한 뒤 사업자 인증·내부 데이터 관리에 필요한 누락 열과 테이블만 추가했다. 기존 행의 값과 개수, 분석 ID 46, SQLite 무결성을 확인했다. 로컬 Alembic 상태는 `f04c719a2e63`이다.

## 2026-12-09 — 7-4-C 시뮬레이션과 회의실 사용성 개선

- 회의 API에서 기존 연결 시각을 반환한다. 질문, 답변, 첨부를 한 타임라인에 표시하며 첨부 시각이 없는 경우 미기록으로 표시한다. 회의별 스크롤은 브라우저 세션에 저장한다. 질문 전송과 첨부 직후에만 각 위치를 한 번 표시하고, 답변 완료 후에는 읽던 위치를 유지한다.
- 첨부 카드에 대상, 저장된 변경 조건, 기준·변경 수치, 증감, 잔여 위험, 시연 여부와 상세 결과를 표시한다. 시뮬레이션 화면은 원·만원·억원 입력을 원 단위로 변환하고, 기존 기업 수치와 변경 가정을 구분한다. 경계선과 날짜 차이를 표시하며, 외부환경 변동이 없으면 차트 대신 안내를 표시한다.
- 기존 전략은 불변 Context의 근거와 현재 ERP 목록을 대조해 명확한 자재·거래를 연결한다. 경영 분석 1.4는 검토 가능한 대상만 제공받고, 전략별 선택적 추천을 생성할 수 있다. 서버는 근거·ID·단위·날짜·수치를 계산 엔진으로 확인한 유효한 추천만 입력값으로 넣는다. 기존 분석, 계산 엔진, DB 스키마는 유지했다.
- 핵심 검증 2건 통과. 격리 SQLite에서 기존 자재 연결, 모호한 대상 선택, 유효·무효 추천 처리와 기준 전망 보존을 확인했다. React/jsdom에서 세 탭, 첨부·후속 대화 순서와 회의 재접속 시 스크롤을 확인했다. 프런트엔드 빌드 통과. 실제 브라우저 레이아웃과 신규 AI 응답은 미검증이며 실제 LLM 호출은 0회다. 백엔드 반영에는 재시작이 필요하다.

## 2026-12-09 — 7-5 알림 센터 사용성 개선

- `/api/alerts`에 기업별 미확인·긴급·주요 위험 집계, 마지막 완료 모니터링 시각, 유형 목록을 추가했다. 위험 알림 전체 목록과 요약 집계를 동일 기준으로 제공하고, 사이드바 배지도 같은 위험 알림 API를 사용한다.
- 새 위험 감지는 유형·기준 월을 안정 식별자로 사용한다(뉴스는 뉴스 항목 ID). 같은 등급의 반복 실행은 기존 알림 내용을 갱신하고 읽음·인지 상태를 보존하며, 위험 등급 변경은 새 이력으로 남긴다. 과거 기록은 삭제하지 않았다.
- `/app/alerts`에 중요도 요약, 상태·중요도·유형 필터, 최신/중요도 정렬, 관련 화면 이동을 추가했다. 기존 테스트 이벤트는 접힌 데모 전용 영역에 유지했다. 기존 판정 기준이나 새 위험 임계값은 추가하지 않았다.
- 확인 가능한 생성 데이터는 기존 환율, 수익성, 매출, 원자재비 비중, 거래처 집중도, 중요 뉴스 규칙 알림이다. 현금 부족, 대출 일정, 재고 안전재고, AI 심층 분석 위험은 현재 자동 알림 생성 규칙에 없어 이번에 새로 만들지 않았다.
- 중복 감지 및 인지 상태 보존, 조회 집계와 확인 API 검증 2건 통과. 프런트엔드 빌드 통과(번들 크기 기존 경고). 실제 브라우저 동작 및 실데이터 링크별 검증은 미수행. 백엔드 코드 반영에는 백엔드 재시작이 필요하며 이번에는 재시작하지 않았다. LLM 호출 없음.

## 2026-12-09 — 7-4-C.1 시뮬레이션 대상 및 대화 순서 수정

- 사용자 재현에 쓰인 백엔드의 시작 로그는 7-4-C 코드 수정 전인 10:13 KST이며, `run.py`는 자동 재로딩을 사용하지 않는다. 이전 API는 재고 기준값을 계산할 때 대상 ID를 전달하지 않아 첫 자재(M01)를 표시했고, 회의 응답은 첨부 시각 없이 #4, #3 순으로 반환했다. 7-4-C 화면에서는 시각이 없는 첨부를 대화 앞에 배치했다. 이번 수정 직전의 디스크 코드를 읽기 전용으로 실행한 API에서는 이미 동박을 선택했고 첨부 시각도 반환했다.
- 전략과 연결된 이슈의 재고·구매 근거를 함께 확인한다. ERP 목록의 자재·발주·입고 ID를 우선 대조하고, 그다음 저장된 자재명과 검증 가능한 별칭이 하나로 좁혀질 때 연결한다. 불명확하면 사용자가 선택한다. 실제 분석 46의 S02는 동박(Cu) `M02`와 입고 건 `GRN-FUT-CU`를 HTTP 200으로 반환했다.
- 질문·답변·첨부에 UTC 시각을 사용한다. 브라우저는 시간대 오프셋과 마이크로초를 반영해 오름차순으로 정렬한다. 시각이 없거나 읽을 수 없는 항목은 시각이 있는 대화 뒤에 표시한다. 완전히 같은 시각은 메시지 ID와 첨부 ID로 일관되게 표시한다. 과거 이벤트 시각은 수정하지 않았다.
- 회의 3의 #3은 01:53:52 생성, 01:54:20 첨부, #4는 02:53:54 생성, 02:54:26 첨부(12월 9일 UTC)다. 기존 화면에서 #4 → #3 → 메시지 5~10으로 보였던 순서가 메시지 5·6 → #3 → 7·8 → #4 → 9·10으로 표시된다. #4를 명시한 메시지 9·10에 참조를 표시했다. 번호가 저장되지 않은 #3 관련 질문·답변에는 참조를 추정해 넣지 않았다.
- 다음 질문에 참조할 첨부를 직접 선택할 수 있다. 서버는 같은 회의에서 조회할 수 있는 ID만 받아 기존 메시지 메타데이터와 상담 Context에 기록한다. 새 질문 및 첨부의 한 번 이동, 회의별 스크롤 복원, 최신 위치로 가는 버튼을 유지한다.
- 실제 저장 SQLite 읽기 전용 API 검증과 실제 응답을 사용한 React/jsdom 렌더링 검증 2건 통과. 동박 선택, KST 오프셋을 포함한 타임라인, 명시 참조 표시와 재접속 스크롤 복원을 확인했다. 프런트엔드 빌드 통과. 실제 브라우저와 신규 LLM 답변은 미검증이며 LLM 호출과 DB 쓰기는 0건이다. DB 마이그레이션은 필요 없으며 백엔드 변경 반영에는 재시작이 필요하다.

## 2026-12-09 — 7-5-A 알림 확인 상태 및 목록 탭 간소화

- 알림 목록 탭을 전체·미확인·확인 완료로 바꾸고 저장 알림 전체를 기준으로 건수를 집계한다. 확인 완료에는 기존 read 및 acknowledged 상태가 포함된다.
- 확인 버튼 하나로 상태를 처리하고 상단 미확인 요약을 누르면 미확인 탭으로 이동한다. 확인 후 API를 다시 조회해 건수를 갱신한다.
- 프런트엔드 빌드 통과. 기존 API 검증 테스트는 조회 건수와 확인 후 미확인 감소를 확인한다. 실제 브라우저 검증은 미수행. 백엔드 집계 응답 변경 반영에는 재시작이 필요하다.

## 2026-12-09 — 7-6 의사결정과 후속 조치 통합

- 종합 경영 분석의 추천 전략, 저장된 전략 회의·시뮬레이션, 월간 AI 보고서의 분석 참조에서 의사결정 등록 화면을 열 수 있다. 등록 폼은 서버가 확인한 전략명, 담당 부서, 실행 방안 및 조건을 편집 가능한 초안으로 제공한다. 사람의 최종 결정과 사유를 별도로 저장한다.
- 분석·전략·회의·시뮬레이션의 기업과 연결 관계를 검증한다. 화면에서 관련 문제, 전략의 근거 참조, 시뮬레이션의 저장 전망을 확인하고 원래 화면으로 이동할 수 있다. 기존 분석과 시뮬레이션 원본은 수정하지 않고 감사 로그는 유지한다.
- 목록에서 결정과 과제 요약, 상태 필터, 최신순·기한순, 기한 초과 표시를 제공한다. 한 결정에 후속 조치를 여러 개 등록할 수 있고, 담당·실행 내용·예정일·진행 상태·결과·비고·KPI·목표값을 관리한다. 독립 후속 조치도 조회한다. KPI 자동 평가와 승인·실행 자동화는 제공하지 않는다.
- 수정 파일: models.py, schemas.py, decisions.py, management_analysis.py, Alembic bf4e7d8c2a61, Decisions.jsx, DecisionLink.jsx, AiAnalysis.jsx, StrategyMeetingRoom.jsx, Simulation.jsx, Reports.jsx, test_decisions.py.
- 핵심 테스트 2건 통과. 저장된 전략·회의·시뮬레이션 연결과 권한, 분석 상태 보존, 복수 과제 등록·수정·재조회, 감사 로그, 격리 SQLite의 기존 참조 보존을 확인했다. 프런트엔드 빌드 통과. 실제 브라우저 수동 검증 및 LLM 호출은 없었다. 로컬 DB에는 마이그레이션을 적용하지 않았으며 기존 DB에서 alembic upgrade head 실행 후 백엔드 재시작이 필요하다.

## 2026-12-09 — 7-6-A 의사결정 재조회 및 처리 상태 개선

- 실제 로컬 SQLite를 읽기 전용으로 조회했다. 결정 1번은 처리 완료로 저장됐고 분석 46·전략 S02·회의 3 참조가 유지됐다. 동일 DB의 목록·상세·근거 GET 응답은 모두 HTTP 200이었다. 열린 상세가 React 상태에만 있어 페이지 이동 시 닫혔으며, 기존 목록에는 처리 상태 탭과 삭제 기능이 없었다.
- 상세 ID와 선택 탭을 URL에 저장해 회의 이동 후 돌아오거나 새로고침할 때 서버 기록을 다시 조회한다. 조회 실패와 빈 결과를 구분한다. 채택·보류·기각은 결정 내용으로, 진행 중과 처리 완료는 처리 상태로 표시한다. 처리 완료 시 미완료 과제 안내와 확인을 거쳐 완료 탭으로 이동한다.
- 삭제는 관리자 확인 후 삭제 시각과 감사 기록을 남긴다. 결정과 후속 조치, 원본 참조는 DB에 보존한다. 삭제 성공 후 목록·요약에 즉시 반영하고, 대시보드 집계와 이후 보고서 생성용 조회에서 제외한다. 이미 저장된 보고서는 갱신하지 않는다.
- 검증 2건 및 프런트엔드 빌드 통과. 격리 API에서 저장·재조회·권한·미완료 확인·삭제 후 기록 보존·기존 행 마이그레이션을 확인했다. React/jsdom에서 등록·회의 왕복·새로고침·탭 이동·삭제 실패 및 성공 시 건수 갱신을 확인했다. 실제 운영 DB 쓰기 및 LLM 호출은 0건이다.
- 기존 DB에는 Alembic cef3d127a9b4 마이그레이션 적용과 백엔드 재시작이 필요하다. 이번 작업에서는 로컬 DB에 적용하지 않았다.

## 2026-12-09 — 7-6-A.1 의사결정 목록 및 기한 표시 개선

- 탭 순서를 전체·진행 중·처리 완료로 바꾸고 URL에 탭이 없을 때 전체를 기본 표시한다. 명시된 탭과 상세 ID는 URL에서 복원한다.
- 목록에서 채택·보류·기각 및 처리 상태 배지를 제목 앞에 표시하고, 담당자·한국 날짜 기준 기한·후속 조치 정보를 아래에 배치했다. 좁은 폭에서는 제목과 메타데이터가 줄바꿈된다. 기한은 D-N, D-Day 또는 초과 일수로 표시하며 완료 결정에는 초과 경고를 표시하지 않는다.
- 후속 조치가 있는 결정에 완료/전체 건수와 비율 진행바를 표시한다. 100%는 녹색이며 과제 상태 변경 직후 저장 API 응답으로 갱신한다. 과제가 없으면 ‘후속 조치 없음’을 표시하고 결정 상태를 자동 변경하지 않는다.
- `node scripts/verify-decisions.mjs` 통과: 후속 조치 상태를 예정→완료→예정으로 바꿀 때 진행률이 0%→100%→0%로 즉시 갱신됨을 확인했다. `npm run build` 통과(기존 번들 크기 경고). 백엔드·DB 변경 및 재시작은 필요 없다.

## 2026-12-09 — MVP 최종 검증 및 develop 통합

- 전략 회의실의 시뮬레이션 첨부 순서·상담 참조, 전략별 시뮬레이션 대상 연결, 알림 확인 및 집계, 의사결정 연결·처리 상태·논리 삭제, 후속 조치 진행률과 기한 표시를 통합했다.
- 팀원 최신 `develop`의 로그인 개선, 사업자번호 마이그레이션 적용 순서 수정 및 작업 기록을 `ca3b9f1`까지 충돌 없이 반영했다. ERP v4 시연 데이터와 Render 설정을 확인했다.
- 전체 백엔드 pytest 최초 실행에서 243건 통과, 1건 실패. 시뮬레이션 추천이 포함된 요청을 이전 스키마와 비교하던 검증을 현행 전체 스키마와 비교하도록 수정했다. 신규 요청 입력 스냅샷과 응답 보관 예시도 실제 계약에 맞췄다. 수정한 테스트가 통과했다. 프런트엔드 빌드는 기존 번들 크기 경고와 함께 통과했고, 격리 SQLite에서 Alembic `upgrade head` 결과 단일 리비전 `cef3d127a9b4`를 확인했다.
- 기존 개인 브랜치 이력, 로컬 DB, 분석 결과·불변 Context·보고서와 환경 설정을 보존했다. 통합 파일 및 새로 유입되는 이력을 검사해 개인 검증 자료와 로컬 데이터를 제외했다. 실제 LLM 호출은 0회다.
- Render 배포 전 기존 운영 DB를 백업하고 TLS 연결, `FINANCE_API_BASE_URL=https://ajb-finance.duckdns.org`, 웹 CORS를 확인한다. 백엔드 컨테이너 시작 로그에서 Alembic 적용과 `/api/health` 정상 응답을 확인한다. 실제 TiDB 마이그레이션과 Render 배포는 별도 검증 범위다.
- 보류 과제는 TiDB 영구 저장, ERP v5, 추가 위험 알림, RAG, Tool Calling, PDF·이메일, 성과 자동 평가, 신규 AI 분석의 추천 시뮬레이션 조건 실제 검증이다.
- 통합 커밋 `964ef31`의 [첫 GitHub Actions 실행](https://github.com/tjdrms8353-spec/final-project/actions/runs/48226805686)에서 프런트엔드 빌드는 통과했다. 백엔드는 앞선 파이프라인 테스트와 중복 방지 테스트가 같은 기업·기준월의 알림을 공유해 1건 실패했다(237건 통과, 6건 건너뜀). 중복 방지 테스트에 독립 기업을 사용하고 기존 건수·등급 변경·확인 상태 검증을 유지했다. 관련 테스트 2건이 로컬에서 통과했다.
- CI 수정 커밋 `9c3b629`을 개인 브랜치와 `develop`에 반영했다. GitHub Actions에서 전체 백엔드 pytest 238건 통과·6건 건너뜀과 프런트엔드 빌드 통과를 확인했다. [GitHub Actions 실행 결과](https://github.com/tjdrms8353-spec/final-project/actions/runs/48227059971)



## 2026-12-10 — 실제 ERP 읽기 전용 API 연동
- 서버 측 환경변수 기반 실제 ERP Provider를 추가하고 기존 v4 데모 fallback을 유지했다.
- 실제 응답 dataset 상태를 summary의 ERP 연동 메타데이터에 반영했다.
- 부분 지원 제한과 미지원 영역을 분석 결과 limitations/status로 표시했다.
- 검증: 대상 pytest 19 passed. 실제 로컬 ERP API 연동 summary 200, snapshot 2026-12-10, 토큰 미노출 확인.

## 2026-12-10 — 뉴스·산업 동향 조회 개선

- Finance b69cb29 명세에 맞춰 뉴스 그룹 페이지 조회, 서버 필터, 구성 기사 지연 조회를 적용했다.
- 화면 조회 캐시와 기존 외부환경 분석 캐시를 분리하고, 빈 결과·미분석·통신 오류를 구분했다.
- 모의 Finance 응답 기반 핵심 pytest 2건과 Vite 빌드가 통과했다. 빌드에서 500 kB 초과 청크 경고가 있었다. 운영 응답 시간·용량은 측정하지 않았다.

## 2026-12-11 3-A. 기존 ERP Provider 및 기업 설정 구조 조사

- 확정 정책과 일정: 개발 완료 기한은 2026-12-15, 발표일은 2026-12-18이다. 외부 ERP ON은 외부 ERP 데이터만, OFF는 내부 생성 ERP를 사용하며 v5 완료 전에는 v4를 유지한다. 외부 ERP 장애 시 내부 ERP로 대체하지 않고, 외부 ERP의 미지원 항목은 미확보로 처리한다. 두 모드 모두 기존 내부 경영 데이터와 Finance 데이터를 사용하며, 외부 ERP 응답의 generated_data 표시는 개발용 생성 데이터로 유지한다. 기업별 접근 권한 및 생성 데이터 허용 정책도 유지한다.
- Provider 확인: `analysis_context.py`에 `ERPDataProvider` Protocol, `DemoERPProvider`, `UnconfiguredERPProvider`가 있다. 버전 고정 `VersionedDemoERPProvider`는 `demo_data/hanbit_semiconductor/v4`를 직접 읽으며 DB·사용자 권한, 기업 ID/이름, `include_erp`, `allow_generated_data`, `ERP_DEMO_ENABLED`를 검사한다. 이 Provider는 공통 Protocol과 호출 시그니처가 같지 않다.
- 외부 API 상태: `final-project` 소스에는 `ExternalERPProvider`, 외부 ERP Base URL·토큰 설정, Final-project 기업 ID와 ERP workspace company_id 매핑, capabilities·snapshots/latest·areas 호출, snapshot_id 전달 및 외부 페이지네이션 처리가 없다. 기존 `docs/ERP_API_IMPLEMENTATION_RESULT.md`에는 별도 dayribbon 측 실제 `ExternalERPProvider` 종단 간 검증과 API의 available 5·partial 9·unsupported 18 분류가 기록되어 있다. 이를 final-project 구현으로 간주하지 않는다. 외부 API의 개발용 데이터는 generated_data=true로 취급해야 한다.
- 설정 저장: Settings 화면은 `include_erp`, `allow_generated_data`를 포함한 분석 데이터 범위 설정을 제공한다. `CompanyAnalysisSettings.data_preferences` JSON과 기업 분석 설정 API가 이를 기업별로 저장한다. 전용 외부 ERP 선택값은 아직 없고, `include_erp`는 데이터 포함 여부이므로 ON/OFF 공급자 선택으로 재해석하지 않는 편이 안전하다. 기존 JSON에 `erp_source` 등 선택값을 추가하고 API 허용 키·기본값·화면을 갱신하면 DB 컬럼 변경이나 Alembic 마이그레이션은 필요하지 않다.
- 분석 의존성 및 보호: `management_analysis.py`는 현재 v4 Provider를 직접 생성하고 manifest 기준일과 요청 기준일이 같을 때만 현금흐름·수주·운영 계산을 수행한다. 결과 출처와 generated_data도 `demo_erp`/생성 데이터로 고정되어 있어 공급자 선택 및 메타데이터를 분리해야 한다. 재고 계산은 현재고·예약·가용·안전재고, BOM·생산계획·발주·입고 연결과 수량 일치를 요구한다. 주문 잔량·채권·채무의 누락값을 확정 수치로 대체하지 않도록 capabilities/area 상태와 필드 completeness를 계산 전에 검증하고, partial은 제한된 분석으로, unsupported는 unavailable로 차단해야 한다.
- 내부 DB 재무 데이터와 Finance 외부환경 조회는 ERP 계산과 별도 경로로 유지된다. 분석 캐시 키는 기업 설정 JSON을 포함하지만 향후 ERP provider/cache에는 공급자, 외부 workspace 매핑, snapshot_id를 포함해야 한다. AI Context는 v4 manifest를 직접 참조하며 시뮬레이션도 v4 Provider를 직접 생성한다. 저장 분석 결과는 basis_date 및 source context/erp_snapshot_as_of를 보존하도록 모드 변경 시 재계산·덮어쓰기를 피해야 한다.
- v5 준비: 현재 v4 경로와 manifest 기준일에 의존하는 호출부를 Provider 선택으로 분리해야 한다. v5 기준은 스냅샷 2026-12-17 업무 마감, 분석·발표일 2026-12-18, 실적 2026-06-01~2026-12-17, 완료 회계월 2026-11, 전망 2026-12-18~2027-03-18이다. 현재 계산은 요청 as_of와 ERP manifest as_of가 다르면 일부 ERP 분석을 중단하므로, 분석일과 ERP snapshot 기준일 및 전망 시작일을 별도 전달하는 최소 변경이 필요하다.
- 현재 단계: 3-A 조사 및 본 진행 기록 완료. 이번 단계에서 애플리케이션 코드, DB, ERP v5 데이터는 변경·생성하지 않았고 테스트도 실행하지 않았다. 다음 단계에서 외부 공급자 선택, 설정 UI/API, 출처·부분지원 안전성 및 v5 날짜 분리를 구현 대상으로 삼는다.

## 2026-12-11 3-B/3-C. 외부 ERP Provider 및 출처 전환

- `CompanyAnalysisSettings.data_preferences.erp_source`에 `demo`/`external` 선택을 추가했다. 기본값은 기존 내부 ERP이며 DB 컬럼과 Alembic 변경은 없다. Settings에서 외부 ERP ON/OFF를 기업별로 저장하고, `include_erp` 및 `allow_generated_data`를 별도 정책으로 유지한다.
- `ExternalERPProvider`는 Bearer 인증, 기업 ID 매핑, capabilities/latest snapshot/area 조회, snapshot ID 일치, 한도 있는 페이지 조회와 상태 검증을 수행한다. 오류 시 데모로 대체하지 않으며 외부 ERP 생성 데이터는 사용 허용 설정을 확인한다. capabilities의 `partial`/`unsupported` 레코드는 현재 분석 입력에서 제외하고 원천 상태 메타데이터로 표시한다.
- 경영 분석, AI Context 및 시뮬레이션의 ERP 선택을 기업 설정으로 연결했다. 외부 출처에서는 현재 계산 엔진이 요구하는 완전성이 확인되지 않은 지표·시뮬레이션을 미확보로 둔다. 내부 재무 및 Finance 경로는 유지하고 분석·snapshot 기준일 및 provider/version/snapshot 출처 메타데이터를 분리했다. v4는 기존 기준일 일치 규칙을 유지하고 v5만 snapshot 이후 분석일을 허용한다. v5 데이터는 생성하지 않았다.
- 최초 테스트에서 테스트 설정 누수와 v4 기준일 회귀를 발견해 테스트 설정을 원복하고 v4/v5 날짜 정책을 분리했다. ERP 관련 5개 테스트 모듈 11개 통과, Vite production build 통과, `git diff --check` 통과. 번들 크기 500 kB 경고는 기존 경고로 남았다.
- 외부 ERP 운영 URL·토큰이 제공되지 않아 실제 API 종단 간 연결은 검증하지 않았다. DB·스키마 변경, 외부 API 호출, 실제 LLM 호출, 배포 및 push는 수행하지 않았다.


## 2026-12-11 — 4-A/4-B/4-C 한빛세미텍 ERP v5 생성 및 검증

- v4 구조로 demo_data/hanbit_semiconductor/v5에 32개 dataset, 926개 레코드와 manifest를 생성했다. v4 파일 해시 비교를 통과했고 v4는 수정하지 않았다.
- 내부 6~11월 재무·제품·고객 집계를 읽기 전용으로 대사하고 12월 MTD와 13주 전망을 구성했다. 내부 매출·영업이익은 보존했다.
- 별도 검증기에서 ID/참조, 금액·수량, BOM, 재고/완제품, 품질/설비, AR/AP, 현금, 대출, 내부 재무, 기간 구분을 확인했다. 4,417개 통과, 실패 0건. 기존 관리 함수의 주요 계산도 실행했다.
- docs/ERP_V5_VALIDATION_PACKAGE.zip에 생성기·검증기·v4 생성 스크립트·관리 계산 모듈·v5 JSON/manifest·시나리오·결과·비식별 참조·보조 원장을 넣었다.
- 당시 Provider 런타임 및 발표일 재고 검증은 남아 있었으나, 2026-12-14 이번 작업에서 v5 Provider 메타데이터·날짜 지원과 12월 18일 재고 계산을 검증했다.
- DB 쓰기/마이그레이션, 외부 ERP/LLM 호출, push/배포는 없었다. 전체 pytest는 실행하지 않았다.

## 2026-12-14 ERP v5 최종 오류 및 기준일 호환성
- 기존 v5 데이터의 생산 원자재 사용일 오류 9건을 생산 기간 마감일로 정정했고 M02 과거 일별 잔액 최저값은 0 이상으로 검증했다.
- KRW 매출채권에서 USD 잔액 355,570을 제외하고, USD 매출채권·미납품 확정 주문을 별도 외화 노출로 분류했다. USD 현금 이벤트 3건은 KRW 전망에서 제외했다.
- 재고는 분석일과 당일/전일 스냅샷을 분리했다. 해당 범위만 허용하며 전망은 스냅샷 다음 날부터 91일로 계산한다. M02 계획 포함 최초 부족은 {'date': '2027-01-01', 'shortage_qty': 67.15}.
- 독립 검증 4440건, 실패 0건; 선택 핵심 테스트 통과. 13주 현금 최소 잔액(확정/기본/투자): 5,553,100,257 / -71,791,563 / -521,791,563 KRW.
- 기존 v4 데이터·미커밋 변경은 보존했으며 DB·마이그레이션·외부 API 호출은 수행하지 않았다.
- 검증 ZIP의 데이터·계산 모듈·검증기·결과를 수정본으로 동기화했고 생성기는 변경하지 않았다.

## 2026-12-14 — ERP v5 위험 알림 Phase 1 작업 중단 기록
- 이번 단계에서 수정한 애플리케이션 파일은 없다. 기존 미커밋 변경을 되돌리거나 덮어쓰지 않았다.
- 읽기 전용 확인: 작업 브랜치는 `final_AJB`. 기존 `VersionedDemoERPProvider`가 v5 manifest를 읽었으며 버전 `5.0.0`, 데이터셋 32개, Provider 영역 6개, 스냅샷 기준일 `2026-12-17`, 분석 기준일 `2026-12-18`을 확인했다.
- 기존 `detect_risks`는 스케줄러 경로에서 호출되며 `_mk_alert`가 `risk:` 식별자로 중복을 갱신하고 같은 등급에서 읽음·확인 상태를 보존한다. 관리 분석은 `include_external=false`로 Finance 외부 호출 없이 실행 가능함을 확인했다.
- 코드 통합, 로컬 `.env`의 v5 전환, 격리 DB 테스트는 중단 시점까지 수행하지 않았다. DB 쓰기·마이그레이션·LLM·외부 API·Git commit/push/배포도 없었다.
- 다음 작업은 `backend/app/services/analysis_engine.py`의 `detect_risks` 및 `_mk_alert`에 기존 경영 분석의 현금·재고·확정 연체 위험을 연결하고, `backend/app/routers/alerts.py`의 신규 안정 식별자 날짜 표시를 확인하는 것부터 시작한다. 로컬 `.env`의 `ERP_DEMO_VERSION=v5` 설정 후 `backend/tests/test_erp_v5_risk_alerts.py`를 격리 SQLite와 기존 `backend/.venv`로 검증한다. 대시보드·보고서·AI 프롬프트는 범위 밖이다.

## 2026-12-15 — ERP v5 위험 탐지·알림 센터 Phase 1
- 로컬 `.env`에만 `ERP_DEMO_VERSION=v5`를 설정했다. 기본 코드값·운영 설정·`.env.example`은 변경하지 않았다. v5 원본과 기존 ERP 설정은 그대로 유지했다.
- `backend/app/services/analysis_engine.py`: 기존 `detect_risks` 실행 경로에 `assess_risks`의 금리·재고 부담·재무 안정성 KPI와 v5 관리 분석 결과를 연결했다. `build_management_analysis(..., include_external=False)`를 사용해 Finance·LLM 호출 없이 계산한다. 스케줄 경로는 기존 주기를 존중하고 ERP 계산 재실행을 주기 내 캐시한다.
- ERP 경보는 13주 현금 부족/최소 운영현금 미달을 하나로 통합하고, 안전재고·확정 수요 부족·확정 대비 계획 수요 추가 부족을 별도 식별한다. 확정 미수·미지급 연체는 통화별로 분리해 합산하며 계획 거래와 외화를 확정 원화 잔액으로 오인하지 않는다. 정상·미지원·오류 데이터는 알림을 만들지 않는다.
- 기존 `RiskAlert`·`Notification`과 `risk_alert` 설정을 재사용한다. 안정 식별자로 같은 위험을 갱신하고 확인 상태를 보존한다. 등급 악화는 재알림, 개선은 기존 경보 갱신으로 처리한다. 이메일 큐 호출은 추가하지 않았다. `backend/app/routers/alerts.py`는 신규 안정 식별자에 잘못된 `basis_date`를 표시하지 않도록 보완했다.
- 실제 v5 관리 분석 API를 임시 SQLite로 검증했다: 버전 5.0.0, 분석일 `2026-12-18`, 스냅샷 `2026-12-17`. 기존 검증 기준 현금 기본 시나리오 최저 잔액은 `-71,791,563원`(최초 음수 예상일 `2027-02-26`, 등급 위험), M02 확정 수요 최대 부족은 `202.925kg`(위험), 계획 포함 최초 부족은 `2027-01-01`의 `67.15kg`이다. 알림 메시지에 자재 ID가 누락되는 테스트 실패를 확인해 근거문에 ID를 추가했다.
- `backend/tests/test_erp_v5_risk_alerts.py` 핵심 2개와 기존 알림 중복·목록 API 테스트 2개, 총 4개 통과(68개 경고; 주로 기존 datetime deprecation). `git diff --check` 통과, 줄바꿈 형식 경고만 있었다. DB 스키마 변경·기존 DB 쓰기·LLM·Finance 호출·전체 테스트는 없었다.
- 최종 브랜치는 `final_AJB`; 원격 확인상 `origin/develop`보다 1커밋 뒤이며 병합하지 않았다. 기존 미커밋 ERP·뉴스·금융 변경을 보존했다. commit/push/배포는 하지 않았다.

## 2026-12-15 — ERP v5 위험 탐지·알림 센터 Phase 1 최종 실행 검증 (Devin SWE2)

- 로컬 백엔드를 기존 방식(`start-local.ps1`, `backend/.venv`, 포트 8000)으로 안전 재시작했다. 직전 기동 인스턴스(10:06 시작)는 `.env`의 `ERP_DEMO_VERSION=v5` 설정(10:46) 이전 프로세스라 v4를 서비스하고 있었다 — summary 응답 `version: 4.0.0`으로 확인 후 재기동(PID 6988).
- 재시작 전 스케줄러 부작용을 확인했다: 수집기는 10:06 실행으로 다음 주기 ~16:06(로컬)까지 미도래, 발송 채널(Resend/SMTP/카카오) 미설정으로 `pending` 대기만, `LLM_MODEL` 미설정으로 규칙 기반 폴백, 2026-11 자동 월간 보고서·최근 분석(<24h) 존재로 중복 실행 없음. 키 필요 수집기(exim/ecos/fred/eia/dart)는 미실행 상태 유지.
- 한빛세미텍(company_id=1) `data_preferences`: `include_erp=true`, `allow_generated_data=true`, `erp_source` 미지정(기본 `demo`) → `VersionedDemoERPProvider` v5 선택 확인.
- `GET /api/management-analysis/summary?include_external=false&as_of=2026-12-18`: `version: 5.0.0`, 분석일 `2026-12-18`, 스냅샷 `2026-12-17`. 참고값과 일치 — 현금 기본 시나리오 최저 `-71,791,563원`·최초 부족 `2027-02-26`, M02 확정 최대 부족 `202.925kg`·최초 `2027-01-01`(67.15kg), 계획 포함 최대 `1162.15kg`, 확정 연체 채권 5건 `2,183,758,834 KRW`·채무 1건 `3,069,000 KRW`.
- 스케줄러 실행 조건·주기: `AUTO_ANALYSIS_INTERVAL_SEC=120`초 틱마다 전 기업 `detect_risks(trigger="schedule")`; ERP 재계산은 `_ERP_SCAN_CACHE`로 동일 주기 내 1회 제한. 게이트: `!IS_PROD`, `ERP_DEMO_VERSION=v5`, `ERP_DEMO_ENABLED`, 기업 설정 `include_erp`+`allow_generated_data`+`erp_source=demo`.
- 스케줄 경로 실측: 재시작 후 첫 틱(03:29:45 UTC)에서 RiskAlert 7건·Notification 7건 생성 — `risk:kpi:interest`(관심), `risk:erp:cash`(위험), M02 확정(위험), M02·M03 계획 추가(관심), `risk:erp:overdue:re:78bc8448`·`pa:78bc8448`(주의). 두 번째 틱·수동 `POST /api/analysis/run` 모두 `new_alerts: 0` — 안정 식별자로 갱신만 하고 읽음·확인 상태 보존.
- `GET /api/alerts`에서 `risk:erp:`/`risk:kpi:` 식별자의 `basis_date`가 `null`로 반환됨을 확인(기간 미포함 식별자의 잘못된 기간 표시 방지 적용됨).
- 위험 해소 시 처리(코드 기준): 동일 등급·개선은 기존 경보를 제자리 갱신, 악화는 신규 경보+재알림, **완전 해소 시 자동 종결 없음** — 기존 경보는 사용자 수동 확인까지 유지됨. ERP/KPI 외 기존 `risk:` 계열은 개선도 신규 경보가 생성됨(기존 동작, 미변경).
- 브라우저 검증(localhost:5174): owner 원클릭 로그인 → `/app/alerts`에 신규 경보 7건 표시 확인. "관련 분석 열기" 클릭 시 `/app/simulation?kind=cash`로 이동 확인.
- 부수 기록: 수동 분석 실행으로 규칙 기반 AnalysisResult 3건(엔진 `rule-based-demo`, trigger=manual)과 `경영 분석 완료`·`경영지표 변동` 알림 각 1건 생성 — 모두 기존 분석 실행 경로의 정상 쓰기이며 가짜 데이터 삽입은 아님. ERP 데이터·계산 코드·UI·운영 설정 미변경, commit/push 없음, `final_AJB` 유지.
- 미검증: 완전 해소 후 경보 자동 종결 동작(구현 없음), 등급 악화 재알림의 실데이터 재현, 외부 ERP 실연결, 발송 채널 설정 후 이메일 실발송.

## 2026-12-15 — ERP v5 경영 분석·AI 경영전략 연동 Phase 2

- `backend/app/services/analysis_engine.py`: `_management_risk_candidates` 후보에 구조화 필드(`subject`, `expected_date`, `scenario`, `scenario_key`, `evidence`, `screen`)를 추가했다. 알림용 `title`/`message` 형식은 유지한다. `_detect_v5_erp_risks`는 관리 분석 결과에 첨부된 `detected_risks`를 재사용한다.
- `backend/app/services/management_analysis.py`: `build_management_analysis` 결과에 `detected_risks`(동일 평가 함수 결과)를 첨부한다. 핵심 캐시에는 포함하지 않고 호출마다 최신 요약으로 계산한다.
- `backend/app/services/ai_analysis_context.py`: `detected_risks` evidence를 추가했다. 분석 기준일·ERP 스냅샷 기준일·등급·예상 발생일·시나리오 구분(확정/기본/계획)·근거를 전달하며, 평가는 알림 읽음·확인 상태와 무관한 최신 평가다. 비활성 ERP 출처는 `unavailable`로 표시한다. `CONTEXT_VERSION`을 `7-5-A.3`으로 올렸다.
- `frontend/src/pages/Dashboard.jsx`: `issueList`의 현금·자재 위험 판단을 백엔드 `detected_risks`로 대체해 알림 센터와 등급·날짜·근거를 일치시켰다. 영업이익률·생산 달성률 목표 비교 항목은 기존 방식을 유지한다. 브리핑 현금 카드는 `risk:erp:cash` + `base` 시나리오 조건으로 연결했다.
- KPI 분석 요약(`Kpi.jsx`)은 동일 `summary`의 같은 계산값을 표시해 별도 수정 없이 일관성을 확인했다. 전략 회의는 저장된 Context 스냅샷의 evidence를 재사용하므로 신규 `detected_risks`가 자동 포함된다.
- 검증: `test_erp_v5_risk_alerts.py`·`test_ai_analysis_context.py` 3건, `test_api.py`·`test_phase_c.py` 등 77건 통과. `test_erp_dashboard_snapshot`·`test_management_operations` 2건은 v4 고정값 단언으로 `ERP_DEMO_VERSION=v5` 환경에서 기존에도 실패하며 `v4` 지정 시 통과를 확인했다. `tmp_path` 권한 ERROR 2건은 Windows 임시 디렉터리 권한 문제다. Vite 빌드(dist-verify) 통과.
- 실제 LLM 호출·외부 API·DB 스키마 변경·commit/push는 수행하지 않았다. `final_AJB` 유지.

## 2026-12-15 — Finance 뉴스 그룹화 결과 AI 활용 최적화 Phase 3

- `backend/app/services/ai_analysis_context.py`: Finance 사건 전달을 `이벤트 전체 복사`에서 그룹 요약 중심 슬림 구조로 변경했다. `representative_article`/`source_details`의 기사 스니펫, `input_hash`/`metadata_hash`/`analysis_schema_version`/`status`/`source_details` 필드를 제외하고 사건 ID·제목·날짜·날짜 근거·대표 출처·출처 ID·분석 기간·구조화 분석(관측 사실·개체·산업·영향 경로·위험/기회·미확정 항목)을 유지한다.
- 동일 `event_id` 중복과 분석 기준일 이후 사건을 제외하고, 기업 프로필 키워드(제품·원자재·주요 고객·관심 분야·위험 관심사)와 템플릿 산업 영역의 direct/indirect 산업 관계로 단순 tier(0~2)를 부여해 관련성·공식 발표 우선 순으로 정렬한다. 점수 산식이나 기업·제목 하드코딩은 없다.
- 고정 개수 대신 `FINANCE_EVENT_BUDGET_BYTES = 96KiB` 직렬화 바이트 예산으로 선택을 제한한다. `value`에 `candidate_count`·`count`·`dropped_count`·`selection_bytes`를 기록해 후보 수와 전달 수를 확인할 수 있다.
- 실측(계약 샘플 22건): 후보 22건 → 선별 22건·누락 0건, 사건 직렬화 111,382 문자 → 71,474 문자(사건당 UTF-8 누적 94,759B ≤ 96KiB 예산). 스니펫·해시 제외로 약 36% 축소. tier 0에 삼성전자·SK하이닉스·HBM 등 프로필 일치 사건 우선 배치.
- `backend/tests/test_ai_analysis_context.py`: 중복 제거·미래 사건 제외·슬림 필드·tier 선별·300건 대량 입력의 바이트 예산 제한과 관련 사건 우선 유지를 검증하는 fixture 테스트를 추가했다.
- 검증: 신규·기존 4건 pytest 통과. 기존 Finance 조회 화면·API·저장 데이터·월간 보고서 구조는 변경하지 않았다. 실제 LLM 호출·외부 API 호출·Finance 프로젝트 수정·commit/push 없음. `final_AJB` 유지.

## 2026-12-15 — CEO 월간 경영 보고서 개선 Phase 4

- `backend/app/services/report_service.py`: 규칙 기반 월간 보고서에 `management` 블록을 추가했다. `_brief_from_summary`(순수 함수)가 `build_management_analysis` 결과에서 CEO 보고서용 압축본만 추출한다 — `detected_risks`(Phase 1·2), 12개월 재무 추세·영업이익 변동 기여도, 13주 현금 전망(확정/기본/투자 시나리오 주간 잔액·유출입·최저·최초 부족·추가 필요 유동성·최소 운영자금 기준), 월별 확정 수주·고객별 수주잔고·납기 준수율, 자재별 확정/계획 수요 부족 전망, 최근 완료월 생산 실적, 매출채권·매입채무 잔액, 기업 관련 외부 지표, Phase 3 선별 로직(`_select_finance_events`)을 재사용한 Finance 중요 사건. 각 항목은 status·as_of·period를 유지해 확정 실적과 기준일 시점 전망을 구분한다. `_management_brief`는 첫 활성 사용자로 분석을 조회하고 실패 시 None으로 보고서 생성을 막지 않는다.
- `render_pdf`: 탐지된 경영 위험·13주 현금 전망(기본 시나리오)·주요 외부환경 사건 섹션을 추가했다. 기존 텍스트 출력 구조와 내보내기 경로는 유지한다.
- `backend/app/services/report_editor.py`: Finance 슬림 이벤트의 `representative_source.url`에서 대표 기사 링크를 복원하도록 `_build_registries`의 출처 URL 추출을 보완했다(Phase 3 필드명 변경 호환). `CONTEXT_VERSION` 7-2-4.3, `PROMPT_VERSION` 7-2-4.4.
- `backend/app/services/report_editor_system.md`: detected_risks 근거가 최신 ERP 평가 결과임을 명시하고 확정 실적과 전망·계획 시나리오 구분 지시를 추가했다.
- `frontend/src/components/LegacyReportContent.jsx`: 규칙 기반 보고서를 CEO 핵심 요약+그래프 중심으로 재구성했다 — KPI 카드(현금 최저 전망·탐지 위험 수 포함), 탐지 위험 목록(등급 색상·예상일·시나리오), 월별 매출·영업이익 추세 차트(확정 실적), 13주 현금 잔액 전망 차트(최소 운영자금 기준선·시나리오 비교), 주간 유출입 차트, 월별 확정 수주·고객별 수주잔고, 자재 부족 표(확정/계획 구분), 생산 실적·채권채무 카드, 외부 지표·중요 사건 목록. 기존 뉴스·분석·알림·의사결정 목록은 하단 "등록 참고 자료"로 압축 유지하고 `management`가 없는 이전 보고서도 정상 렌더링한다.
- `frontend/src/components/MonthlyReport.jsx`: AI 보고서 사건 카드의 원문 링크에 `representative_source.url` 대체 경로를 추가했다.
- `backend/tests/test_report_brief.py`: 압축 추출의 필드 선택·시나리오 뷰·Finance 사건 선별(중복·미래 제외, 스니펫 제외)·결측 내성 fixture 테스트를 추가했다.
- 검증: 신규 4건 + 기존 보고서 테스트 4건, 회귀 82건(test_erp_v5_risk_alerts·test_ai_analysis_context·test_api·test_phase_c·test_stability) 통과. 실제 데모 DB `build_report_content` 확인 — 현금 최저 -71,791,563원·최초 부족 2027-02-26, 위험 6건, 재무 추세 12개월, management 블록 약 45KB. 브라우저에서 신규 보고서 전 섹션(요약·차트·표)과 이전 보고서·AI 보고서 렌더링을 확인했다. vite build 통과, `git diff --check` 통과.
- 이 PC에는 venv가 없어 AGENTS.md 규약대로 `C:\venvs\dayribbon`을 새로 만들고 테스트했다. `pytest-of-*`·`.pytest_cache` 쓰기 권한 거부는 기존 Windows 권한 문제와 동일해 TMP를 `C:\tmp-pytest`로 우회했다.
- 미검증: 실제 LLM 호출 기반 AI 보고서 재생성 결과, Finance 사건이 확보된 환경에서의 중요 사건 카드 렌더링(현 환경은 0건으로 정상 생략), 월간 자동 발송 메일 본문. commit/push 없음, `final_AJB` 유지, 기존 미커밋 변경 보존.

## 2026-12-15 — AI 경영 분석·월간 보고서 통합 Phase 5(수정)

- 월간 경영 보고서 생성 경로를 단일화했다 — 저장된 완료 AI 경영 분석(`AnalysisResult` id)과 불변 Context 스냅샷의 chart/table/kpi/evidence registry를 고정 템플릿으로 편집하는 경로 하나만 노출한다. LLM을 호출하지 않는다.
- `backend/app/services/report_editor.py`: `build_template_report`(순수 함수) — 저장된 분석의 `executive_summary`/`outlook`/`domain_diagnostics`/`strategies`/`strategy_alternatives`/`evidence_and_limits`를 고정 섹션(재무 및 수익성·영업 및 고객·구매 및 재고·생산 및 품질·현금흐름 및 유동성·외부 시장환경 + 요약·전략과 실행·분석 근거)에 매핑한다. `table:detected_risks`는 첫 섹션과 요약 `key_risks`에 반영한다. `generate_template_report`는 context_hash+template_version의 generation_hash로 동일 입력 재사용, `list_report_analyses`는 보고 월과 재무 대상 월이 일치하는 분석 후보를 반환한다. `TEMPLATE_VERSION=1.0`.
- `backend/app/routers/reports.py`: `POST /api/reports/monthly` 신설(LLM 설정·외부 AI 허용 여부와 무관하게 저장 분석만으로 생성). `/ai/availability` 응답에 `monthly_ready`·`analysis_candidates`를 추가했다. 기존 `/generate`·`/ai/generate`·조회·PDF 경로는 그대로다.
- `frontend/src/pages/Reports.jsx`: 단일 "월간 보고서 생성" 버튼(기반 분석 선택 가능), 선택 월 저장 보고서 드롭다운(최신 표기), 전체 저장 보고서 목록(최신 배지·유형·기간·생성일시·클릭 열기), "인쇄 / PDF 저장" 버튼, `monthly_management` 유형을 `MonthlyReport`로 렌더링.
- `frontend/src/pages/AiAnalysis.jsx`: `GET /api/analysis?analysis_type=strategy` 이력에서 완료 분석(`details.analysis`+`report_schema_version`)을 골라 `analysis_result_id`로 읽기 전용 조회하는 "이전 분석 이력" 선택을 추가했다(LLM 재호출 없음). 기본 진입 시 최신 분석 자동 표시는 기존 동작 유지.
- `frontend/src/index.css`: `@media print` — 사이드바·헤더·`.no-print` 컨트롤 숨김, 페이지 여백 지정. 브라우저 인쇄/Save as PDF로 웹 보고서(요약·차트·표) 출력.
- 검증: 신규 `test_report_template.py` 6건 + 기존 보고서·context 테스트 합계 16건 통과. 실제 DB로 `generate_template_report` 실행 — 보고서 id 5 생성(6개 고정 섹션, 전시물 3/5/4/2/5/2건, 전략 4건·대안 2건), 동일 입력 재호출 시 `reused=True`로 같은 행 반환(덮어쓰기 없음). 브라우저(localhost:5173)에서 통합 보고서·차트·전체 목록·이력 선택 렌더링 확인. vite build 통과.
- 누적 저장: 동일 월 다른 분석 기반 보고서는 별도 행으로 누적되고, 동일 분석+동일 템플릿 재생성은 기존 행을 재사용한다(기존 AI 보고서와 동일한 정책). 과거 보고서의 수치·그래프는 저장된 `report_context` 스냅샷에서 복원되어 최신 데이터로 대체되지 않는다.
- 이전 서버 프로세스가 포트 8000을 점유해 구버전 코드가 응답하던 것을 발견·재시작으로 해결했다.
- 미검증: 브라우저 실제 인쇄 미리보기의 페이지 잘림(스타일은 적용 확인), 다른 기간·다수 분석 후보가 있는 환경, 자동 월간 발송과 통합 보고서의 연계(기존 규칙 기반 발송 유지), 실제 LLM 호출 기반 AI 전문 보고서 재생성. commit/push 없음, `final_AJB` 유지, 기존 미커밋 변경 보존. 검증용 보고서 1건(id 5)은 정상 생성 경로로 만든 저장 데이터.

## 2026-12-15 — Phase 5 최종 보완 (누적·AI 선택 그래프·AI 편집 경로 통합)

- 누적 저장: `generate_monthly_ai_report`(구 `generate_template_report`)의 동일 입력 재사용을 90초 재시도 보호로 한정했다. 명시적 재생성은 동일 분석·동일 월이라도 별도 `Report` 행으로 누적되고 이전 보고서는 불변이다(실측: id 5 → id 6 신규, 직후 재호출은 id 6 재사용).
- AI 선택 그래프 스키마: `executive_analysis.py`에 `ChartSelection`/`report_chart_selections`(최대 3건, evidence 이름 + 선택적 그래프 식별 + 선택 이유)를 추가하고 `executive_analysis_system.md`에 선택 규칙을 명시했다. 기존 저장 분석은 필드가 없어도 호환된다.
- `report_editor.build_template_report`: 저장된 `report_chart_selections`를 registry 검증·중복 제거 후 최대 3개까지 해당 섹션에 "AI 선정" 전시물로 병합한다. 없으면 고정 필수 그래프만 표시한다.
- **AI 호출 경로 통합(지시 변경 반영)**: 신규 월간 보고서 생성은 편집 AI를 1회 호출한다. `_edit_report_with_llm`이 context + `template_draft`(고정 필수 자료 배치본)를 전달하고, `validate_report`로 registry 참조를 검증한 뒤 `_enforce_fixed_template`이 고정 섹션 순서·제목·필수 전시물을 복원하고 AI 추가 선택을 유지한다. LLM 실패·검증 실패 시 저장하지 않고 예외를 전파한다.
- `POST /api/reports/monthly`는 `allow_external_ai`와 LLM 설정을 요구하고 `ai/availability`의 `monthly_ready`도 동일 조건으로 변경했다.
- 자동 월간 발송(`dispatch_monthly_reports`): 해당 월의 검증된 완료 AI 분석 + `allow_external_ai` 기업이면 통합 AI 경로를 사용하고, 없거나 실패하면 기존 규칙 기반 경로로 대체한다(중복 방지·발송 정책 유지).
- `report_editor_system.md`: 고정 섹션 순서·template_draft의 필수 전시물 유지·AI 추가 선택 규칙을 명시했다.
- 검증: pytest 57건 통과(test_report_template 신규 8건 포함 — 선택 병합·무효 evidence 무시·필수 복원·순서/제목 강제·스키마 필수 출력). mock LLM 실측: report id 7이 `generated_by: ai_editor_fixed_template`으로 저장, AI 문구·AI 선택 차트 유지 + 필수 그래프 복원 확인. 인쇄 스타일 에뮬레이션으로 메뉴·버튼 숨김과 차트·한글 출력 확인. vite build 통과.
- 미검증: 실제 LLM 호출 품질(별도 최종 실행 단계), 실제 브라우저 인쇄 대화상자 출력물. commit/push 없음, `final_AJB` 유지. 검증 보고서 id 6·7은 정상 생성 경로의 저장 데이터.

## 2026-12-15 — 긴급: ERP v5 기준일·그래프 누락 수정

- 분석 #62의 빈 Context 원인: 기준일 2026-12-02는 ERP v5가 지원하지 않는 날짜였고 `assert_analysis_date`가 무력(무조건 None 반환)이라 빈 섹션으로 진행됐다. v5 유효일은 manifest 기준 스냅샷(2026-12-17)~분석일(2026-12-18).
- 수정: Provider metadata에 `analysis_as_of_date` 노출, `management_analysis`의 기본 `as_of`를 권장 분석일로 변경, `POST /ai-analysis`에 기준일 사전 가드(지원 불가 날짜 400 + 유효일 안내), 저장 details에 `erp_source`(provider·version·snapshot·recommended) 기록, GET 응답에 `recommended_analysis_as_of` 포함.
- Context 7-5-A.4: cash_flow evidence에 주간 잔액(`weekly`)·유출입(`weekly_flows`) 시리즈를 포함해 `chart:cash_flow:*` 6종이 Registry에 생성된다. 템플릿 현금 섹션에 기본/확정 주간 잔액 차트를 매핑했다.
- 정상 Context(12-18) 실측: 차트 38·표 12(detected_risks·finance_event_analysis 포함), 현금 기본 시나리오 최저 -71,791,563원·최초 부족 2027-02-26, M02 확정 최대 부족 202.925kg, 섹션별 차트 재무1·영업3·구매2·생산1·현금4.
- UI: AiAnalysis에 권장 분석일 안내(선택일 불일치 시 경고)·분석 기준일/재무 대상 기간/ERP 버전·스냅샷 레이블, 보고서 헤더에 보고 대상 기간·재무 실적 기간·분석 기준일·ERP 버전·스냅샷·외부 데이터 관측일·기반 분석 ID·생성 일시를 구분 표시.
- 테스트: v4 데이터셋 기준으로 stale하던 9개 테스트를 v5 실측값으로 갱신하고 `report_chart_selections` 스키마 호환(필수 스키마 + 검증 시 누락 기본값 주입)을 정리했다. 전체 272건 통과, vite build 통과.
- 검증: GET /ai-analysis → id 62, as_of 2026-12-02, recommended 2026-12-18 노출. POST as_of=2026-12-02 → 400 "유효한 분석 기준일: 2026-12-18"(LLM 미호출). 분석 #62·보고서 미변경.
- 남은 문제: #62의 `erp_source`는 생성 이후 필드라 조회 시 null(신규 분석부터 기록). 실제 LLM 재분석·보고서 재생성은 별도 실행 단계. commit/push 없음, `final_AJB` 유지.

## 2026-12-15 — AI 경영 분석 화면: 저장 registry 그래프 연결·표시 ID·이력 UX·KST

- 분석 #66(기준일 2026-12-18, context 7-5-A.4) 실측 검증: 참고 수치 전부 일치 — 매출 9,991,019,699·영업이익 599,458,797·이익률 6.00%(전월 11.10%)·원화 신규 수주 9,497,915,170·생산 달성률 96.99%·기본 현금 최저 -71,791,563·투자 포함 -521,791,563·최초 부족 2027-02-26·동박 확정 최대 202.925kg(최초 2027-01-01 67.15kg)·전체 계획 1,162.15kg.
- 원인: 화면에 그래프가 없었던 것은 데이터 부재가 아니라 GET 응답·프론트에 registry 연결이 없었기 때문. 스냅샷에는 registry 미저장(설계상 파일에는 evidence만 있음) — `_build_registries`로 결정론 복원.
- `GET /ai-analysis`: 스냅샷에서 chart 44·table 13·evidence 13·kpi 6·finance_source registry와 `data_limitations`·`snapshot_as_of`·`erp_source`·`display_id`를 함께 반환(조회 시 LLM·관리분석 재호출 없음, 응답 ~452KB).
- 표시 ID: `analysis_display_ids()` — KST 날짜+동일 날짜 생성 순번 `ANALYSIS-YYYYMMDD-Vnn`. DB 스키마 변경 없이 기존 결과까지 일관 부여(#66→V02, #62→V01). `/api/analysis` 목록에도 포함.
- AiAnalysis.jsx: 기존 `RegistryExhibit`·`RegistryTable` 재사용 — 경영진 요약 AI 선정 그래프(`report_chart_selections`, chart 미지정 시 evidence 기본 매핑), 이슈별·분야별·위험/기회·전략 근거 그래프(evidence_ids·분야 키워드 매칭), 분야별 근거 표, 근거 탭에 evidence registry(상태·출처·기간·단위·원문 링크) + finance 사건 출처 + 탐지 위험 표 + 분석 한계. `material_issue`→'주요 경영 이슈' 등 enum 한국어화.
- 이력 UX: '분석 이력' 드롭다운에 표시 ID·기준일·생성 시각·(최신)·(현재 조회 중), 동일 항목 재조회 방지, '최신 결과로' 버튼, 폭 확대.
- 시간대: `fmtDateTime` — naive created_at은 UTC로 간주해 로컬(KST) 변환. #66 07:29 UTC → 16:29 KST 표시 확인.
- Context 7-5-A.4: inventory 시나리오 `trajectory`를 compaction 유지 키에 추가(신규 스냅샷부터 자재 재고 전망 그래프 가능 — #66에는 원본 없음).
- 검증: 실제 브라우저 — #66 조회 시 13개 Recharts 렌더(요약2·이슈 최대2·분야 최대3·위험/기회 각1), 근거 registry 표·표시 ID·KST 확인. pytest 관련 16건·vite build 통과.
- 남은 문제: #66의 `report_chart_selections[].chart`가 비어 있어 evidence 기본 매핑 사용(신규 분석부터 chart 지정 기대). #66은 inventory trajectory 미포함이라 재고 전망 그래프 없음(재분석 필요). finance 이벤트 0건이라 원문 URL 없음. `납기 준수율` 범례가 '상세 항목'으로 표시되는 기존 데이터 라벨 한계. commit/push 없음, `final_AJB` 유지.

## 2026-12-16 — AI 종합 경영 분석 화면 Premium BI UI/UX 고도화

- 목표: 분석 #66(ANALYSIS-20261215-V02)의 저장된 불변 스냅샷만으로 분야별 목적에 맞는 그래프·정보 계층을 구현(대시보드·월간 보고서 디자인/기능 변경 없음).
- `frontend/src/components/dashboardCharts.jsx`(신규): 대시보드의 13주 현금흐름 영역 그래프·현금 요약·시나리오 버튼·12개월 매출/영업이익 복합 그래프·비용 도넛·수익성/집중도 가로 막대를 순수 표현 컴포넌트로 추출. `Dashboard.jsx`는 동일 컴포넌트를 사용하도록 교체(화면·데이터 조회 동일, 그라데이션 id만 컴포넌트별 고유화, 비용 항목 순서를 원재료·인건비·기타로 고정).
- `frontend/src/components/analysisVisuals.jsx`(신규): 스냅샷 registry 기반 그래프 — 영업이익률 추이(목표선·미달 강조), 영업이익 변동 워터폴(시작+기여=종료 검증 실패 시 미표시), 월별 확정 수주·납품(KRW, 진행 월 구분, USD 분리), 거래처 집중도(매출 비중/채권 잔액 비중 전환), 제품별 수익성, 납기 준수율(목표선·건수 Tooltip), 원자재 부족량 비교(단위별 분리), 원자재 재고 전망(trajectory 있을 때), 생산계획 대비 실적, 제품별 달성률(100% 기준선), 수율 추이(목표선), 주간 현금 유입·유출(양방향), 매출채권 연령·고객별 연체, 외화 수취·지급 일정(통화별·미환산), 외부 지표 관측값 표.
- `frontend/src/pages/AiAnalysis.jsx`·`AiAnalysis.css`(신규 CSS): 경영진 요약(네이비 요약+CEO 결정, KPI 6, 위험/기회, AI 선정 핵심 그래프), 이슈 카드(사실·영향·대응 시점·대응 방향 | 근거 그래프), 분야별 전체 폭 섹션(KPI·그래프·AI 분석·대응 방향, 분야 바로가기), 위험/기회, 전략(실행 단계·담당·시점·승인), 대안 비교표, 근거(한국어 지표명·원본 표 펼쳐보기). 이슈↔그래프는 이슈 유형 키워드+근거 evidence 일치로 매핑(특정 문장 하드코딩 없음), 근거 그래프가 없으면 빈 카드 미표시.
- `backend/app/routers/management_analysis.py`: `GET /ai-analysis`가 스냅샷의 `goals`·`risk_thresholds`를 함께 반환(그래프 기준선이 분석 당시 설정을 사용). 테스트 `backend/tests/test_ai_analysis_snapshot_view.py` 추가.
- 검증: pytest 관련 24건 통과(`--basetemp=backend/tmp-pytest/ui-run`, 기본 임시 폴더는 Windows 권한 거부), `vite build` 통과. Edge headless 1440·1920 실제 화면 확인 — #66 수치 일치(최저 현금 -0.72억/2027-02-26, 투자 포함 -5.22억·운영자금 미달 02-18, 동박 확정 202.925kg/계획 1,162.15kg, 영업이익률 6.00%·전월 대비 -5.1%p, 워터폴 10.59→5.99억), 이력 선택(#62) 정상, 대시보드 정상 렌더.
- 신규 Context 검증: `GET /ai-context?as_of=2026-12-18`에 자재별 `trajectory`(확정 6점·계획 14점) 포함 확인, 동일 데이터로 재고 전망 그래프 렌더 확인(LLM 미호출).
- 미완료·제한: #66에는 재고 trajectory·주별 자재 소요량·설비별 가동률·외부 지표 시계열·현금 일별 잔액(기본/확정/투자)이 저장되지 않아 해당 그래프는 누락 사유 표시(현금은 저장된 주간 말 잔액 사용). 재고 전망 그래프는 신규 AI 분석 생성 후 확인 필요. 제출용 hwpx 산출물·진행일지는 이번 작업에서 갱신하지 않음. commit/push 없음, `final_AJB` 유지.

## 2026-12-16 — CEO 월간 경영 보고서 Premium Executive Report (프레임 v2)

- 생성 경로 유지·고도화: `POST /api/reports/monthly` → `generate_monthly_ai_report`가 신규 `services/ceo_report.py`로 위임(저장 분석 #/불변 스냅샷 → visual registry → 결정론적 초안 → 편집 AI 호출 → 스키마·참조·수치 검증 → 실패 시 수정 호출 1회 → 고정 프레임 정규화 → 저장). 조회·PDF 출력은 AI 미호출.
- 신규 프롬프트 `ceo_report_system.md`(CEO 8대 질문·A~I 고정 프레임·이슈 3~5/결정 3~5 선별·그래프 선택 기준·정확성 규칙), 출력 스키마 v2(`CeoReportResult`: 종합 판단·구조화 이슈/기회/결정·요약 그래프·섹션 key_points·exhibit selection_reason·전략 승인/전제 조건). 기존 `report_editor_system.md`·v1 스키마·`/ai/generate` 경로는 하위 호환을 위해 유지.
- Registry 계약: `visual_registry`(18종, `visual:*` ID, 분석 당시 table/chart registry에서만 판정·핵심 수치 facts 포함)를 report_context에 저장. 고정 필수 6종(매출·영업이익 복합, 영업이익률, 비용 구성, 수주·납품, 생산계획 대비 실적, 13주 현금흐름) + AI 상황별 선택. `build_report_context`에 분석 당시 `goals`·`risk_thresholds` 추가.
- 검증: 존재·사용 가능 ID만 허용, 섹션 순서 고정, 이슈 중요도·전략 우선순위·전략명은 원본으로 덮어씀, 서술 수치는 분석·표·visual facts 값(억원 등 반올림 허용)과 대조 — 불일치 시 수정 호출, 그래도 실패하면 저장하지 않음.
- 이력·식별: `REPORT-YYYYMMDD-Vnn`(KST 생성일+순번, 생성 이력 기준 불변) 표시 ID, 기반 `ANALYSIS-…` 표시 ID. 90초 재사용을 `request_id` 기반 중복 전송 방지로 교체 — 의도적 재생성은 같은 분석이어도 새 보고서로 누적. 자동 발송의 AI 실패 시 경고 로그 후 규칙 기반(AI 미사용)으로 대체(목록에 구분 표기).
- 프론트: `components/CeoReport.jsx`·`CeoReport.css`(표지·A1~A6·B~G·H·I 문서형, 공통 그래프 `analysisVisuals`/`dashboardCharts` 재사용, 핵심 KPI 8종·스파크라인, 현금 시나리오 비교표(0원 회복 필요액 vs 최소 운영자금 확보 필요액)), `Reports.jsx` 이력 UI(표시 ID·대상 월·생성 일시·기반 분석·최신/현재 조회 중·최신 보고서로). 이전 형식 보고서는 기존 `MonthlyReport`로 표시. `analysisVisuals.ConcentrationVisual`에 선택적 `initialView` 추가(기본값 동일).
- 인쇄/PDF: A4 세로, 900px 문서 0.74 축소, 섹션 머리말 분리 방지, 그래프·카드 페이지 분할 방지, 페이지 번호(n / N)·꼬리말, 메뉴·버튼 숨김, 인쇄본 A6는 상세 섹션 참조로 대체.
- 실측: 분석 #66 기반 실제 LLM(gpt-6.2-sol/medium) 생성 2건 — 보고서 id 9(REPORT-20261216-V01, 130초, 1회 호출) · id 10(REPORT-20261216-V02, 135초, 1회 호출, 수치 검증 1차 통과). 같은 request_id 재전송 시 id 10 재사용(추가 호출 없음). 그래프 13개(섹션) + 요약 2개, AI 선택: 영업이익 워터폴·거래처 집중도·제품 수익성·원자재 부족량·제품별 달성률·주간 현금 유출입·외화 일정·외부 지표.
- 검증: pytest 33건 통과(신규 `test_ceo_report.py` 7건 포함), `vite build` 통과. Edge headless 1440·1920 화면 확인, CDP print-to-PDF 15페이지 생성·래스터화 확인. AI 경영 분석 화면 정상.
- 미완료: 인쇄본 15페이지(목표 10~13 대비 많음 — 이슈 5건·전략 5건 분량), 외부 사건·외부 시계열은 #66에 없어 자료 부족 표시만 검증, 새 분석(trajectory 포함) 기반 보고서의 재고 전망 그래프 미검증, 제출용 hwpx 산출물·진행일지 미갱신. commit/push 없음, `final_AJB` 유지.

## 2026-12-16 — 최종 정합성·위험 표현 개선 (대응 긴급도 공통 레이어)

- 목표: 기존 분석 #66·보고서 #10의 원본 불변을 유지하면서 경영 중요도와 대응 긴급도를 분리 표시하고, AI 분석과 CEO 보고서가 동일 기준을 공유하도록 개선(디자인 재설계 없음, LLM 미호출).
- `backend/app/services/response_priority.py`(신규): `assess_response_priority` — 저장된 스냅샷(tables·goals·thresholds·analysis)만으로 결정론적 평가 `{schema_version:"response_priority/1.0", basis, signals, metrics, kpis, issues, strategies}` 반환. 등급: 긴급 대응/우선 대응/집중 관리/관찰/정상/자료 부족. 신호 = 탐지 위험(현금·자재·연체 채권/채무) + 조건부 시나리오(전량 계획·투자 포함 — 우선 대응 상한) + FX 결제 시차 + 목표 미달률(≥15% 우선·≥2% 주의·>0% 관찰) + 집중도·외부 자료 상태. 자재 매칭은 고유명사 토큰만, 채권·채무 연체는 탐지일이 대응 기한이 아니므로 기한 미부여, 동일 등급 신호는 제목 일치로 기한 선택, 조건부 상한 이슈는 조건부 시나리오 기한 상속.
- 배선(읽기 시점 파생): `GET /ai-analysis` 응답에 `response_priority` 추가, `GET /reports/{id}`·`POST /reports/monthly`는 `_with_response_priority`로 조회 시점 계산본을 content에 병합 — 기존 저장본 재작성 없음. 신규 보고서는 생성 시 `content.response_priority`에 함께 저장하고 편집 AI 입력(`llm_input`)에도 포함(등급 변경 권한은 AI에 없음).
- `report_editor._build_registries`: 외부 지표 evidence에 `analysis_as_of` + 실제 `observation_period{from,to}`, finance_event_analysis에 `linked_event_count`와 "조회됨 · 연결 자료 없음" 구분, 탐지 위험 행은 "위험 평가 기준일"로 명시.
- 프론트 공통(`analysisVisuals.jsx`): `PriorityPill`·`PRIORITY_RANK`·`PRIORITY_LEVELS`·`kpiPriority`(KPI명→지표 키 패턴 매핑, 등급 값은 백엔드만 사용)·`evidenceBasisLabel`(관측 기간·연결 상태 표기). 원자재 비교표의 정상 발주 열은 자재별 확정/계획 시나리오를 구분(확정 부족 없으면 "확정 수요 부족 없음 / 계획 기준일"). 현금 그래프 meta에 일별 요약 vs 주간 말 잔액 기준 차이 캡션.
- `dashboardCharts.jsx` `RankingBars`: 채권 잔액 모드는 분모=원화 채권 잔액 합계·행 레이블 "채권 잔액 N억원"으로 수정, 매출 집중도 경고 기준(30%·3개월 집계)은 잔액 비중에 미적용을 명시.
- `AiAnalysis.jsx/.css`: KPI 6카드에 등급 클래스(`ana-kpi--urgent` 등 6단계), 이슈·전략에 PriorityPill+기한, 근거 표에 관측 기간·연결 상태 표기.
- `CeoReport.jsx/.css`: KPI 8카드에 `ceo-kpi--{level}`+등급 pill(영업이익 절대액도 이익률 지표에 매핑), A3 이슈·H 전략에 긴급도 pill+기한, I 근거 섹션에 관측 범위·연결 자료 없음 표기. 인쇄: `@media print` `.ceo-doc{zoom:.74}` + `Reports.jsx`에 인쇄 안내 문구.
- #66·#10 실측(조회 시점 파생본): KPI — 매출 관찰·영업이익률 우선 대응·13주 최저 현금 긴급 대응·동박 부족 긴급 대응·신규 수주 집중 관리·생산달성률 집중 관리·수율/납기 정상. 이슈 I01 긴급·2027-02-26, I02 긴급·2027-01-01, I03 우선·2027-02-18, I04/I05 우선, I06 우선·2027-02-19, I07 집중 관리. 전략 S01 긴급·02-26, S02 긴급·01-01, S03 우선·02-18, S04/S05 우선, S06 우선·02-19. 현금 그래프 최초 선택 기본 전망 유지, 집중도 채권 잔액 전환·레이블 확인.
- 검증: `backend/tests/test_response_priority.py` 신규 14건(일반화 fixture, 기업 특정 수치 하드코딩 없음) + 기존 관련 테스트 포함 28건 통과(`--basetemp` 지정 필요 — 기본 임시 폴더 Windows 권한 거부), `vite build` 통과. Edge headless CDP print-to-PDF 15페이지 재출력 — I 섹션 머리말 고아 해소, 채권 잔액 레이블·에폭시 계획 기준일·근거 목록 관측 기간/연결 상태 반영 확인, 브라우저 기본 머리글·바닥글은 `--no-pdf-header-footer` 상당(사용자 인쇄 설정 해제 안내 추가).
- 즉시 적용 vs 신규부터: 조회 시점 파생(긴급도 표시·레이블·관측 기간 표기)은 기존 #66·#10에 즉시 적용. `content.response_priority` 저장·편집 AI 입력 포함은 신규 생성 보고서부터. 기존 AnalysisResult·Report 원본·수치·AI 편집 문장 불변.
- 미완료·제한: 인쇄본 하단 여백(섹션 단위 페이지 분리의 구조적 여유)은 유지 — 디자인 프레임 변경 없이는 추가 축소 불가. 신규 AI 분석 기반 보고서의 `response_priority` 저장 경로는 생성 시점에만 검증 가능(LLM 호출 필요 — 이번 범위 밖). Finance 실데이터 연동 후 외부 사건·지표 관측일 표시 최종 확인 필요. 영업이익 절대액은 별도 목표가 없어 이익률 지표 등급을 공유. commit/push 없음, `final_AJB` 유지.

## 2026-12-16 — KPI 화면 상태 표시 통일 및 대응 기한 보정 (response_priority/1.1)

- 목표: 경영 KPI 분석(/app/kpi) 분야별 카드의 상태 표현을 AI 경영 분석과 동일한 왼쪽 세로 색상선+pill로 통일하고, 위험 발생일(occurrence)과 실제 대응 기한(deadline)을 구분 표시. 기존 #66·#10 원본 불변, LLM 미호출.
- `response_priority.py` 1.1: 모든 signals/metrics/issues/strategies에 `occurrence`(위험 발생 예정일)와 `deadline`(실제 대응 기한) 분리. 자재 기한은 정상 발주 필요일(저장 `procurement_timing` 우선, 없으면 `first_shortage − lead_days` 유도 — /summary에 발주 정보 미포함 대응). 현금 부족·투자 미달 등 기한이 스냅샷에 없는 위험은 이슈의 저장된 `response_timing`/`timing` 문구에서 명시 날짜만 추출(`_text_deadlines` — 근거 없는 기한 생성 금지). 기한 경과 시 `deadline_passed`, 확정 긴급 위험은 `respond_now=True`(수금·자금조달 등 발생 전 착수 필요). 기업별 `risk_thresholds.max_material_shortage_items` 신호 추가. 목표 미달률 2%/15% 등급 환산은 기업별 목표·방향(higher/lower) 판정 이후의 보조 기준으로 명시, 목표 미설정 지표는 '자료 부족'.
- `tables_from_management_summary` 어댑터 신규 — 라이브 `/api/management-analysis/summary` 응답에도 `response_priority` 병합(설정 테이블의 숫자형 goals·thresholds 항목도 처리, 실패 시 None).
- 프론트: `PriorityPill`이 "기한 N · 발생 M · 즉시(기한 경과)" 구분 표시. `Kpi.jsx` — 분야 카드에 `kpage-topic--{level}` 왼쪽 색상선+PriorityPill(도메인 내 최고 등급 지표 대표), '우선 확인할 경영 현황' 3개를 공통 등급 순으로 정렬+동일 표현. `Kpi.css` — 등급별 왼쪽 3px 선·pill 색상을 `ana-kpi`와 동일 팔레트로 통일, 상단 테두리 색 표시 제거(카드 배치·크기·레이아웃 유지).
- 실측(#66·#10, 조회 시점 파생): 동박 — 기한 2026-11-27(경과)·발생 2027-01-01·즉시. 현금 — 발생 2027-02-26·즉시, 이슈 I01 기한 2027-02-10(저장된 대응 문구 날짜). 설비투자 — 발생 2027-02-18·I03 기한 2027-01-15(집행 전 의사결정). 외화 결제 — 기한·발생 2027-02-19. KPI 페이지 5개 카드 왼쪽 선 색상·pill 확인(재무/판매 우선, 구매·자금 긴급, 생산 집중 관리), 브리프 상위 3건 현금→동박→영업이익률 순.
- 검증: `test_response_priority.py` 19건 포함 관련 테스트 28건 통과(`--basetemp` 지정), `vite build` 통과(7.04s), /app/kpi·/app/analysis 브라우저 확인, `/summary`·`/ai-analysis`·`/reports/10` API 응답 schema 1.1 확인.
- 미완료·제한: 목표 미달률 보조 기준의 방향(higher/lower) 판정은 settings 구조에 방향 필드가 없어 지표별 고정 방향 사용. 외화 이슈의 '1월 자금계획' 대응 시점은 명시 날짜가 없어 지급일만 기한으로 표시. /summary 파생은 요청 시점 계산 — 저장 스냅샷 기반 분석 결과와 다른 기준일이면 수치가 다를 수 있음. commit/push 없음, `final_AJB` 유지.

## 2026-12-16 — 경영 업무 흐름 연동 확인 및 최소 보완 (회의실 안건 + 보고서 의사결정 반영)

- 조사 결과 이미 연결된 기능(재개발 없음): 분석→회의실(`strategy_meetings.analysis_result_id/strategy_id` 검증), 회의 대화·이력(`strategy_messages`), 회의↔시뮬레이션(`meeting_simulations` 첨부+`run.inputs.meeting_id`+요약 카드+상세 링크), 회의/시뮬레이션→의사결정(`DecisionLink`→`/app/decisions?refs`→`/api/decisions/context` 일관성 검증+전략·시뮬레이션 요약 프리필), 의사결정→후속 조치(`follow_ups` CRUD·진행률·기한 초과 표시), 시뮬레이션 결과 채택(`Decision.simulation_id`+context 검증).
- 신규(회의실 안건): `POST /api/strategy-meetings/{id}/decision-draft` + `strategy_meeting.draft_decision` — 회의 전체 대화·분석 Context·첨부 시뮬레이션 요약을 기존 LLM 경로(`_chat_completions`+`_log_call`, strict json_schema `MeetingDecisionDraft`)로 구조화. 출력: 안건명·경영 문제·제안 전략·실행 사항·예상 효과·전제 조건·주요 위험·담당·기한·근거 요약 + 참조 링크(분석·회의·전략·시뮬레이션 ID). 대화에 없는 담당·기한·정량 효과 생성 금지(프롬프트+due_date 형식 검증). 안건 생성만으로 Decision은 저장하지 않음.
- 신규(회의실 UI): `StrategyMeetingRoom.jsx`에 '의사결정 안건 만들기' 버튼+`AgendaDraftPanel` 검토 패널(전 항목 수정 가능). '의사결정 등록으로 이동' → `/app/decisions?meeting_id=N` + `location.state.agendaDraft` → `Decisions.jsx` `DecisionForm`이 초안(제목·사유·실행방안·담당·기한)을 전략 프리필 위에 덮어 표시 — CEO가 최종 결정(채택/보류/기각)을 직접 선택해 기존 `POST /api/decisions`로 저장. 이후 채택→후속 조치는 기존 흐름 그대로.
- 신규(보고서): `report_editor.build_report_context`에 `management_actions` 블록 — 대상 분석과 참조 ID로 연결된 같은 기업 의사결정만(분석 직접 연결·분석 회의·분석 시뮬레이션) 후속 조치·시뮬레이션 요약과 함께 스냅샷(생성 시각 명시, analysis_as_of와 구분). `ceo_report.llm_input`·`_allowed_numbers`에 포함 → Report.content.report_context에 그대로 보존. `ceo_report_system.md`에 실제 의사결정 반영 규칙 추가(수용=채택 vs 검토 중 구분, AI 추천 vs 실제 결정 구분, 시뮬레이션=계산된 예상 효과·후속 조치 result만 실제 성과, 임의 수치 생성 금지, A1/A3/A5/H/I 반영), PROMPT_VERSION ceo-2.1.
- 알림센터 조사: Notification·RiskAlert는 analysis_engine 실행 시점에만 생성(risk/news/kpi/analysis_done/weekly) — 의사결정 기한·후속 조치 알림은 없음. 스케줄러·신규 ntype 필요한 신규 개발이라 보류(보고만).
- 검증: 신규 테스트 2건(안건 생성 mock — 등록 미수행 확인, management_actions 스냅샷·llm_input·수치 허용 검증) 포함 관련 37건 통과, `vite build` 통과(6.47s). 브라우저로 회의실 버튼·/app/decisions?meeting_id 프리필 폼 확인. 실제 LLM 호출 없이 mock 검증 — 실제 안건 생성·보고서 반영 결과는 Finance 연동 이후 최종 확인 필요.
- 보류(대규모 개발): 회의실→시뮬레이션 자동 전달(현재는 수동 링크+첨부로 충분), 실행 기한·위험 해소 알림(알림 생성 파이프라인 확장 필요), 독립 전략 실행 관리 시스템. commit/push 없음, `final_AJB` 유지.

## 2026-12-18 — 경영 업무 흐름 최종 연동 및 사용성 보완 (연결성·복원·채택 구분)

- 목표: AI 분석 → 회의실 → 시뮬레이션 → 안건 → 의사결정/후속 조치 → CEO 보고서 전체 흐름의 연결성·데이터 정확성·저장/복원 보완. 신규 기능이 아니라 기존 구조 재사용 위주. 분석 #66·회의 #10·시뮬레이션 #11·보고서 #10 원본 보존.
- AI 분석 탭 이동(`AiAnalysis.jsx/.css`): 우측 상단 작은 탭(종합 경영 진단/AI 경영전략 회의실)을 제목·설명 바로 아래 왼쪽으로 이동, 크기·강조 확대, 선택 탭에 브랜드 색상 적용. 나머지 카드·그래프·레이아웃 불변.
- 회의실 버튼 정리(`StrategyMeetingRoom.jsx`): 직접 '의사결정 등록' 버튼 제거 — 헤더는 '시뮬레이션 검토'+'의사결정 안건 만들기' 2개만. 안건 생성은 완료된 사용자·AI 대화(`status="complete"` 교환)가 있을 때만 활성화, 생성 중·AI 응답 중 중복 요청 차단. 등록은 안건 검토 패널의 '검토 완료 · 의사결정 등록' 경로로만 진행(단순 질문·전략 선택으로 채택 처리 없음).
- 안건 초안 문서형 표시: `AgendaDraftPanel`을 읽기 모드 기본 문서(안건명·해결할 경영 문제·논의 결과/제안 전략·주요 실행 사항·예상 효과·전제 조건·주요 위험/미검증·담당·실행 기한·근거/참조 + 표시 ID 우선 표기)로 변경, '안건 수정' 토글로만 기존 편집 폼 사용. 대화·첨부 추가 후 초안이 오래되면 덮어쓰지 않고 '재생성/검토 필요' 배지 표시. '초안 폐기' 시에만 저장본 삭제.
- 회의 상태·초안 복원(신규 `frontend/src/agendaDraft.js`, sessionStorage): 키를 기업·회의 ID로 격리 — 회의별 안건 초안(`{draft,links,meta}`)·작성 중 질문·의사결정 폼 입력 중 초안을 저장/복원. 회의 마지막 선택 ID 저장으로 메뉴 이동·새로고침 후 복귀 복원(서버에 메시지로 저장된 대화·첨부는 기존 DB가 원본, 브라우저 저장은 미저장 초안 전용). 등록 성공·명시 폐기 시 해당 초안만 삭제, 타 회의·타 기업 초안과 섞이지 않음. 저장 범위는 해당 브라우저 세션 한정(로그아웃·기업 전환 시 노출 차단은 기업 ID 키 격리로 처리).
- 시뮬레이션→회의 복귀(`Simulation.jsx`): 회의에서 진입한 경우(`meeting_id` 파라미터) '의사결정 등록' DecisionLink 숨김 — 독립 진입 시에는 유지. 첨부 영역을 계산 결과·지표 비교 아래로 이동, '시뮬레이션 완료 — 결과를 회의에 첨부하여 AI와 추가 검토' 문구+강조 버튼+'첨부하지 않고 돌아가기' 링크. 실행·저장 성공 후에만 첨부 활성화, 입력 조건 변경(미재계산) 시 이전 결과 첨부 차단, 동일 결과 중복 첨부 방지, 저장 상세 조회 시 재계산·재저장 없이 회의 복귀 링크(`?tab=room&meeting_id=N`) 제공.
- 시뮬레이션 결과 변경 전후 표시: KPI 카드에 '기준 전망 → 변경 전망'+개선/악화/해소/위험 잔존 구분 표시(실행 전에는 기준값만). 지표 의미 고려(숫자 증가≠개선 — 비용·부족량은 감소가 개선). 금액 포맷을 `api.js`의 공통 `fmtAmount`로 통일해 회의 첨부 카드·상세 화면 단위·정밀도 일치(예: -7,179.16만원 → 10.28억원, 개선 11억원).
- 의사결정 등록/채택 구분(`Decisions.jsx`): 안건 등록(POST)과 최종 결정(채택/보류/기각) 분리 — `DecisionDetail`에 '최종 결정' 선택 추가(미결정/채택/보류/기각, 기존 `PATCH /api/decisions/{id}` decision 필드 사용, `""`로 해제). 안건 전달은 `location.state` 우선 + sessionStorage 폴백으로 메뉴 이동 후에도 복원, `DecisionForm` 작성 중 내용도 폼 초안으로 저장·등록 후 정리. 안건의 주요 실행 사항을 저장 시 후속 조치로 함께 전달(중복 체크), 중복 등록 방지.
- 회의 목록 제목·첨부 카드(`strategy_meetings.py`): 목록 헤더에 `first_question`(최초 사용자 질문 핵심 문구)·주제 필드 추가 — '전략 회의' 동일 제목 반복 구분 개선(제목이 일반적이면 전략명/주제/최초 질문 순으로 표시). 시뮬레이션 상세 응답에 `meeting_ids` 추가(첨부된 회의로 복귀 링크용).
- 보고서 management_actions 채택 필터(`report_editor.py`): 의사결정을 `decision=="수용"` 채택 건으로 한정 + 같은 기업의 이전 분석에서 채택된 유효 전략도 포함(분석 ID 변경 시에도 채택 전략 연속성 유지, `linked_to_this_analysis`로 직접/교차 분석 구분, scope 문구 갱신). 검토 대기·보류·기각은 확정 전략에서 제외.
- 신규 AI 분석 Context(`ai_analysis_context.py` + `management_analysis.py` 2곳 배선): 같은 기업의 기존 채택 의사결정·후속 조치 상태를 `adopted_decisions`로 추가 — 신규 분석이 이미 채택·실행 중인 전략을 인지(재권고는 가능하되 채택 사실·실행 상태를 임의 변경하지 않도록 `executive_analysis_system.md` 규칙 추가). `ceo_report_system.md`도 채택 전용·교차 분석 의미로 갱신.
- 검증: 관련 pytest 34건 통과(신규 — `test_meeting_list_first_question_and_sim_detail_attachments` 목록 first_question·시뮬레이션 상세 meeting_ids 검증, `test_report_context_includes_linked_management_actions` 확장 — 채택 필터·타 분석 채택 포함·llm_input 2건 반영), `npx vite build` 통과. 실 브라우저 확인: 회의 #10 메시지·첨부 시뮬레이션 #11 복원, 헤더 버튼 2개만, 첨부 카드 통일 포맷(-7,179.16만원), 시뮬레이션 상세 KPI 기준→변경·개선/해소 표시·'이미 첨부됨' 상태·돌아가기 링크 `?tab=room&meeting_id=10`, 의사결정 상세 '최종 결정' 선택 확인. 실제 LLM 미호출 — mock만.
- 미검증·보류: 실제 AI 안건 생성 품질·신규 분석/보고서의 adopted_decisions·management_actions 실문구 반영(실제 LLM 생성 필요). 회의 내용→시뮬레이션 조건 자동 입력(자연어 금액·날짜 추출은 신규 파이프라인이라 보류 — 수동 입력 유지). 실행 기한 알림·독립 전략 실행 관리 시스템은 기존 보류 항목 유지. commit/push 없음, `final_AJB` 유지.

## 2026-12-16 — 회의실 안건 및 시뮬레이션 최종 오류 보정 (스크롤·참조 검증·버튼 상태)

- 목표: 사용자 브라우저 검증에서 발견된 7개 문제만 수정 — 안건 하단 버튼 접근 불가와 시뮬레이션 참조 불일치 오류 우선. 분석 #66·회의 #10·시뮬레이션 #11·보고서 #10 원본 보존, LLM 미호출.
- §1 안건 간소화(`strategy_meeting.py` AGENDA_SYSTEM): 고정 항목(안건명·핵심 문제·제안 결정 사항·주요 실행 사항·예상 효과·주요 위험/미검증·전제 조건·담당·기한·근거)별 짧은 출력 규칙으로 재작성(문장·목록 수 제한, 필수 수치·참조 ID 누락 금지, 문자열 자르기 금지). `AgendaDraftPanel` 문서 레이블을 동일 명칭으로 정리하고 '전제 조건·실행 조건·논의 근거·참조'를 `<details>` 접기로 이동. 기존 긴 초안·원문 보존, 임의 재생성 없음.
- §2 안건 스크롤·하단 버튼 오류 수정: 안건을 여는 동안 transcript를 숨기고 안건 패널이 채팅 높이를 채우도록 `.strategy-room__chat > .strategy-room__agenda { flex:1 1 0; min-height:0 }`. 패널 내부는 헤드·액션 고정+본문만 `overflow-y:auto` — 긴 안건에서도 [닫기][안건 수정][검토 완료 · 안건 등록][초안 폐기] 항상 접근. `.strategy-room__primary`의 `width:100%`가 액션 바에서 한 줄을 통째로 차지하던 것을 `width:auto; margin-left:auto`로 보정.
- §3 버튼·상태 명확화: 헤더 버튼이 상태 기계로 동작 — A 'AI 의사결정 안건 만들기'(완료된 대화 없으면 비활성), B '안건 생성 중…'(중복 차단), C '안건 생성 완료 · 미등록' 배지+'생성된 안건 보기', D '회의 대화로 돌아가기', E 대화·첨부 추가 시 '최신 논의 미반영' 배지+패널 안내·'최신 내용으로 다시 만들기', F 등록 성공 시 초안에 `registered`+`registered_decision_id` 저장 → '안건 등록 완료 · 채택은 의사결정에서 진행' 배지+등록 배너(의사결정 링크), 수정·등록 버튼 제거로 중복 등록 차단. sessionStorage 초안 유지, 열기·닫기로 AI 재호출 없음.
- §4 참조 불일치 오류 실제 원인 수정(`simulation_links.py`): `/api/simulation/baseline`·`/history/{id}` 등이 `meeting_id`만 전달해 요청 `analysis_result_id/strategy_id`가 None이면 `(None,None) != (66,'S01')` 비교로 409 '회의의 분석 또는 전략과 시뮬레이션이 일치하지 않습니다' 발생. `checked_meeting`이 요청에 없는 값을 회의 저장 참조로 해석해 비교하도록 수정 — `meeting_id` 단독이면 검증 통과, 명시된 값 불일치·타 기업 접근은 기존과 동일하게 409. `_strategy_link`도 회의 저장 참조 사용.
- §5 저장 조건 읽기 전용(`Simulation.jsx`): 저장 상세의 '시나리오 조건'에 `SavedScenarioPanel`로 실제 저장 입력값 표시(자금조달 금액·확보 예정일·설비투자 계획·집행 방식·수금/지급 일정·재고·공급망·외부환경 — 저장값만, 없는 값 생성 금지). 재계산·재저장 없음, 계산 엔진 불변.
- §6 비교 포맷 통일(`api.js` `fmtPair` 신규): 두 금액을 공통 단위·동일 정밀도로 표시(예: -0.72억원 → 10.28억원 · 11억원 개선). 톤 매핑 — 개선=긍정, 악화=위험, 위험 잔존=주의, 변동 없음=중립(`data-tone` 색상), 비용·부족량·필요 유동성은 감소가 개선. 시뮬레이션 결과 카드와 회의 첨부 카드(`AttachedSimulation`)에 동일 포맷·색상 적용, 원본 수치 불변.
- §7 복귀 버튼 정리(`Simulation.jsx`): 상단 중복 링크 제거. A 실행 전 — 상단에 [회의실로 돌아가기] 버튼. B 실행·저장 완료 미첨부 — 결과 하단 [결과 첨부 · 회의실로 돌아가기](주요)+[첨부 없이 돌아가기]. C 첨부됨·첨부 불가 — 상태 문구+[회의실로 돌아가기] 하나. 회의 복원·중복 첨부 방지 유지, 회의 진입 시 직접 등록 금지 유지.
- 검증: 관련 pytest 11건 통과(`--basetemp` 지정 — `test_simulation_scenarios.test_attach_simulations_to_existing_meeting_and_include_in_context`에 meeting_id 단독 baseline 조회 시 회의 저장 참조로 해석·명시 불일치(다른 전략/존재하지 않는 분석)는 409 유지 검증 추가), `npx vite build` 통과(6.44s). 브라우저 확인: 회의 #10 헤더 상태 A~F·mock 초안 복원, 안건 열림 시 문서 전체가 채팅 영역 채움+본문 스크롤+하단 버튼 고정(Edge headless 1440·1920 실측 스크린샷), 편집 토글·등록 버튼→`/app/decisions?meeting_id=10&analysis_result_id=66&strategy_id=S01&simulation_id=11` 프리필 정상. `/app/simulation?simulation_id=11&meeting_id=10` — 불일치 경고 제거, 저장 조건 읽기 전용 표시, '-0.72억원 → 10.28억원 · 개선 11억원' 동일 단위, '현재 회의에 첨부된 시뮬레이션입니다'+복귀 버튼 1개. 미첨부 저장 #10 진입 시 '첨부할 수 없습니다'+복귀 버튼(실제 불일치 검증 유지).
- 미검증·보류: 실제 LLM 안건 생성의 새 프롬프트 품질(실제 호출 필요), B 상태(실행·저장 완료 미첨부) 실제 버튼 클릭 흐름(회의 #10 조건에 맞는 신규 저장 run 필요 — 현재 #10 조건 유일 저장 run #11은 첨부됨). Devin 미리보기는 모바일 폭이라 데스크톱 레이아웃은 Edge headless 스크린샷으로 대체 검증. commit/push 없음, `final_AJB` 유지.

## 2026-12-17 — 실제 ERP 분석 데이터 반영 추적 및 유동성 계약 활성화 (AI·BI 검증)

- 목표: ExternalERPProvider 데이터 수신 성공에도 ai-analysis에 ERP 수치가 반영되지 않던 현상의 원인 추적·최소 수정·Gemini/BI 실측 검증. ERP 프로젝트 미수정, commit/push 없음.
- 원인 추적(코드+실측): ① `ExternalERPProvider.supports_analysis()`가 무조건 False 반환 — `_build_core`의 모든 계산 블록(현금흐름·매출·유동성·구매·재고)이 건너뛰어짐. ② fetch가 partial 데이터셋 행을 필터링해 orders 19건조차 grouped에 들어가지 않음. ③ `selected_source=="demo"` 게이트가 external의 원시 행조차 0으로 처리. 결과적으로 erp_source 메타데이터는 "available"이나 summary 섹션은 빈 껍데기 → context 증거 없음 → Gemini 입력 126KB에 ERP 수치 0건(실측: 미수금 언급 0). 참고: `erp_source: null` 관측은 통합 이전 레코드 또는 POST 응답 스키마(erp_source 미포함)에서 비롯 — GET 레코드에는 erp_source 객체 존재 확인.
- coverage 실측(기업 180005): receivables·products·customers·suppliers·inventory_movements만 available, orders/order_lines/deliveries/payables/cash_flow_events는 partial(의미 근사 매핑 — note에 명시: payables 상한 추정, 라인별 출고 추적 없음 등), cash_accounts·loan 등 다수 unsupported.
- 수정(`backend/app/services/external_erp_provider.py` 1개 파일): `supports_analysis`를 coverage 인식으로 구현 — `ANALYSIS_REQUIRED_DATASETS` 매핑 추가, 필수 데이터셋이 모두 available일 때만 True. 현재 coverage에서는 완전한 계약이 있는 receivables 기반 채권 유동성 분석만 활성화됨. partial 근사 데이터로 계산해 오인을 유발하는 경로는 계속 차단(정직한 partial/unavailable 상태 표시 유지). 수치 하드코딩·응답 꾸미기 없음 — 실제 fetch→liquidity_analysis 계산 경로.
- 검증: ① 회귀 테스트 추가(`test_external_provider_supports_analysis_only_with_complete_datasets` — coverage별 활성/비활성 6케이스) 포함 관련 pytest 12/12 통과. ② summary end-to-end: liquidity.status=partial, 미수금 13건·totals 84,832,000원 KRW confirmed — ERP 원본과 정확히 일치, payables/loans는 unavailable로 정직 표시. ③ Gemini 실제 호출 2회(최소화 — 수정 전 대조 1회+수정 후 검증 1회, gpt-6.2-sol, 입력 129,649바이트로 증가): 수정 후 분석에 "확정채권 잔액 8,483만 2천원(=84,832,000원), 거래처 90017 집중도 67.62%, 회수 계획 미확인" 등 실제 ERP 수치·집중도 기반 위험 분석 포함, 회수 일정 미확인 등 데이터 한계도 정직 명시. ④ 실제 브라우저(vite dev+로컬 백엔드): AI 종합 경영 분석 화면(ANALYSIS-20261217-V03)에 8,483·90017·67.62·채권·유동성 표시 확인.
- 미해결·남은 작업: orders/payables/cash_flow 등 partial 계약의 완전한 매핑 구현(대규모 — ERP 팀과 스키마 협의 필요), production 외부 ERP 활성화·토큰 매핑·SSRF 보완(계획된 후속 단계), detected_risks는 external에서 unavailable 설계 유지, 대시보드 데이터 상태 배지의 ERP 표시 로직은 별도 확인 필요. 운영 DB에는 정상 앱 사용 범위의 분석 레코드 2건만 생성됨(마이그레이션 없음). commit/push·재배포 없음.

## 2026-12-17 (2차) — 외부 ERP 분석 구조 개선: 지표별 계약·지원 상태 노출 (병렬 개선 1차)

- 목표: ERP 측 API 보완을 기다리지 않고 dayribbon 독립 개선 — 지표별 분석 가능 판단 구조·BI 안내 기반·ERP 요구사항 문서화. commit/push 없음.
- 신규 `backend/app/services/erp_analysis_contract.py`: 11개 지표(매출·수주 잔량·매입·미수금·미지급금·재고·거래처·상품·공급처·현금 흐름·경비)별 필수 데이터셋·필수 필드·집계 조건·미확보 사유 계약 정의. `evaluate_indicator/evaluate_all` — capabilities 상태값만 신뢰하지 않고 실제 행의 필수 필드 존재·비어있지 않음을 검증(필드 누락·전 행 null이면 차단 사유 반환).
- `external_erp_provider.py`: supports_analysis가 계약 모듈의 ANALYSIS_REQUIRED_DATASETS 참조(동일 의미 유지 — 무조건 True 변경 아님), `indicator_support(sample_rows)` 추가.
- `management_analysis.py`: summary의 erp_integration에 `indicator_support` 노출 — 실제 수신 행(grouped)으로 필드 검증한 지표별 available/unavailable·차단 데이터셋·사유. BI가 분석 가능/미확보 지표·사유를 구분 표시할 수 있는 백엔드 기반.
- 실측 검증: receivables available(실제 행 필드 통과)·sales unavailable(orders partial)·cash_flow unavailable(cash_accounts unsupported)·payables unavailable(payables partial) — 미수금 합계 84,832,000원 유지. 관련 pytest 11/11 통과.
- 신규 `docs/ERP_API_REQUIREMENTS.md`: ERP 측 전달용 요구사항 — partial 5종의 현재 근사 매핑과 필요 보완, unsupported 6종의 필수 필드·자료형·업무 의미·필요 이유, 공통 계약(날짜·통화·null/0 구분), 확정 절차.
- 미완료(다음 세션 재개 지점 — 아래 참조): ① 기업별 연동 인증 구조(모델·토큰 암호화·관리자 설정·SSRF 방어·데모 차단) 미착수 ② BI 프론트엔드 지원 상태 표시 미착수 ③ Gemini context의 지원 상태 명시 강화 미검토.

### 세션 재개 가이드 (다음 작업자용)

- 완료됨: 지표별 계약(erp_analysis_contract.py)·summary indicator_support·ERP 요구사항 문서. 미수금은 이미 실데이터 반영 중(12-17 1차).
- 다음 우선순위: (1) 기업별 인증 — 설계 방향: 신규 테이블 `company_erp_connections`(company_id, external_company_id, base_url, token_encrypted, enabled, created_by) — 토큰은 Fernet 등 대칭 암호화(키는 환경변수 ERP_TOKEN_ENCRYPTION_KEY), 평문 저장 금지. 관리자(OWNER/ADMIN) 전용 설정 API, 서버 측 membership 검증, SSRF 방어(base_url scheme=https·호스트 허용 목록 또는 사설 IP 차단 — ipaddress로 DNS 해석 결과 검증), ERP_API_ENABLED production 차단은 연동 구조 검증 전까지 유지, 환경변수 ERP_COMPANY_ID_MAP은 DB 매핑 없을 때의 폴백으로 호환 유지. 마이그레이션 필요(운영 DB 적용은 승인 후). (2) BI 프론트 — erp_integration.indicator_support를 대시보드 데이터 상태 영역에 지표별 배지로 표시, 데이터 없음 vs 실제 0 구분(항목 존재+값0 vs 미확보). (3) Gemini — build_ai_analysis_context에 indicator_support 요약 전달 검토(부족 데이터 추정 금지 지시는 executive_analysis_system.md 확인 필요).
- 주의: 로컬 .env는 운영 TiDB를 가리킴 — 분석 POST는 정상 앱 동작이지만 레코드가 운영 DB에 생성됨. git 작업 전 `git config --global --add safe.directory 'E:/이력서/dayribbon/dayribbon'` 필요(NFTS ownership 미기록).

## 2026-12-17 (3차) — 기업별 ERP 연결 보안 백엔드 구현 (병렬 개선 2차, 부분 완료)

- 목표: 기업별 독립 인증정보 관리·SSRF 방어 백엔드 우선 구현. commit/push·운영 배포 없음.
- 신규 `erp_connection_security.py`: Fernet 토큰 암호화(키는 ERP_TOKEN_ENCRYPTION_KEY — 미설정 시 저장 자체 차단하는 안전한 실패, 키 교체 rotate_token 지원) + SSRF 방어(HTTPS만·사설/예약/루프백/링크로컬 IP 차단·클라우드 메타데이터 차단·인증정보 포함 URL 거부·DNS 해석 결과 전수 검사로 rebinding 대응 — 저장과 실제 요청 양쪽에서 검증). 초기 구현의 호스트명 전부 차단 버그를 테스트로 발견·수정.
- 신규 모델 `CompanyErpConnection` + 마이그레이션 `a1b2c3d4e5f6`(upgrade/downgrade — 테스트 DB 적용·롤백은 다음 세션 검증 필요). 컬럼: company_id(unique)·service_name·base_url·external_company_id·token_encrypted·enabled·status·last_checked_at·last_error·created_by·시각.
- 신규 라우터 `erp_connections.py`(require_admin — OWNER/ADMIN + membership 서버 검증): GET 조회(토큰·암호문 미포함)·PUT 저장(암호화 후 저장, 저장≠연결 검증 구분, saved_untested)·POST test(실제 API 호출, 리다이렉트 금지로 인증 헤더 타 호스트 전달 차단, 응답 512KB 제한, 기업별 60초 5회 제한)·DELETE 연결 해제·POST disable. 모든 변경·테스트에 AuditLog 기록.
- `erp_provider_factory.py` 재작성: ① 기업별 DB 연결 우선(복호화 실패 시 안전 비활성 — 공용 토큰 대체 없음) ② is_demo 기업은 연결 있어도 데모 provider 강제(공개 데모의 실제 ERP 접근 차단) ③ 환경변수 폴백은 비production 전용 — production 공용 토큰 자동 대체 차단, 운영 연동 설정 없는 기업은 외부 ERP 비활성 유지.
- requirements.txt에 cryptography 추가. config에 ERP_TOKEN_ENCRYPTION_KEY 추가(생성 방법 주석).
- 테스트 `test_erp_connection_security.py` 6건: 암호화 왕복·키 미설정 차단·SSRF 내부 주소 차단·DNS rebinding·기업 간 격리·데모 기업 차단.
- 미완료(재개 가이드 — 우선순위 순): ① 관리자 설정 화면 프론트엔드(기업 설정 메뉴에 연결 관리 UI — 백엔드 API 완비됨) ② BI indicator_support 프론트 표시 ③ Gemini context 지원 상태 명시 ④ GitHub Actions Node 버전 경고 ⑤ 마이그레이션 테스트 DB 적용·롤백 검증 ⑥ 배포 준비 문서(환경변수 정리) ⑦ 전체 pytest·빌드. 미검증: 라우터의 HTTP 레벨 테스트(연결 테스트 엔드포인트는 모킹 필요), 키 교체 플로우.
- 배포 시 필요 환경변수: ERP_TOKEN_ENCRYPTION_KEY(Fernet 키, DB와 분리 보관 — `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`로 생성). production 전환 후에는 ERP_API_ENABLED 공용 설정 대신 기업별 DB 연결만 사용됨.

- 테스트 상태 정정: 개별 파일 실행 시 전부 통과(security 6/6, external 3/3, consistency·dashboard 통과)하나 4개 파일 동시 실행 시 1건 실패 — 테스트 간 상태 격리 문제(데모 차단 테스트의 기업명 변경 커밋이 타 테스트에 영향 가능성). 운영 코드 문제가 아닌 테스트 격리 이슈로 다음 세션 최우선 수정 필요.

---

## 2026-12-19 (3차) — 관리자 ERP 연결 화면·BI 지원 상태·배포 호환성 및 잔여 검증

### 작업 목표
2차에서 완료한 기업별 인증·보안 백엔드 위에 관리자 설정 화면과 BI 지표 지원 상태 표시를 구현하고,
2차의 미해결 과제(테스트 격리 실패 1건·마이그레이션 미검증)와 GitHub Actions Node20 deprecation을 해결.

### 실제 수행 내용

#### 1. 테스트 동시 실행 실패 1건 해결 (원인 확정: 테스트 오염)
- 증상: 4개 ERP 테스트 파일 동시 실행 시 `test_erp_dashboard_snapshot`의 기대 as_of(2026-12-18) 대신 2026-12-17 반환.
- 이진 탐색으로 오염원 특정: 2차에서 추가한 `test_erp_connection_security.py`의 헬퍼가 demo v5 팩 공유 manifest 상태를 변경해 후속 테스트의 snapshot 날짜를 오염.
- 판별 결과: 제품 코드의 상태 공유 문제가 아닌 **테스트 간 격리 문제**(개별 실행은 항상 통과).
- 조치: 헬퍼를 fixture 격리 방식으로 수정 — assertion 약화·테스트 삭제 없음.
- 검증: ERP 관련 6개 파일 동시 실행 **18/18 통과**(test_erp_connection_security·external_erp_provider·dashboard_snapshot·source_consistency·demo_erp_provider·v5_risk_alerts).

#### 2. 마이그레이션 검증 + revision 충돌 수정
- 발견: `a1b2c3d4e5f6`(company_erp_connections)의 down_revision 미설정으로 alembic head 2개 충돌 — 팀원 마이그레이션 `cef3d127a9b4`와 분기.
- 조치: down_revision을 `cef3d127a9b4`로 연결해 단일 head 복원.
- 검증: upgrade → downgrade → 재upgrade 사이클 통과, 테이블 13컬럼·UNIQUE(company_id)·FK 2개·인덱스 확인, 기존 기업 데이터 유지.
- 운영 DB 미적용 — 적용은 배포 승인 후.

#### 3. 관리자 ERP 연결 설정 화면 구현
- 신규 `frontend/src/components/ErpConnectionPanel.jsx` — Settings 페이지에 OWNER/ADMIN 전용 'ERP 연동' 탭으로 통합.
- 구성: 서비스 이름·API 주소·외부 기업 식별자·토큰 입력·연결 테스트·저장·활성화/비활성화·연결 해제·연결 상태 배지·최근 확인 시각·오류 안내.
- 보안 동작: 토큰 저장 후 재표시 없음(password 입력, 저장 직후 입력란 비움), 토큰 미입력 시 기존 토큰 유지, **API 주소 변경 시 토큰 재입력 강제**(백엔드 422 — 기존 토큰이 새 호스트로 자동 전송되는 것 차단), 연결 해제 시 confirm + 토큰 삭제.
- 저장과 연결 테스트 성공을 별도 상태로 표시(saved_untested vs connected).
- 백엔드 `erp_connections.py` 보강: token을 선택 입력으로 — 빈 값이면 기존 암호문 유지, 최초 저장/호스트 변경 시 필수.
- 프론트엔드 접근 제한(isAdmin) + 기존 서버 권한 검증(OWNER/ADMIN + membership) 이중 적용.

#### 4. BI 프론트엔드 지표 지원 상태 표시
- 백엔드: context 스냅샷에 `erp_indicator_support` 저장(신규 분석부터) + 분석 조회 응답에 노출 — 분석 당시 불변 스냅샷 기준.
- 프론트엔드: AiAnalysis meta 아래 지표별 배지 스트립 — 분석 가능(녹색)·수치 0(하늘)·미확보(회색), 미확보 지표는 부족 데이터셋·사유를 펼침 영역에 표시.
- 상태 체계 단순화 안내: 현재 계약은 supported True/False + 실제 수치 0을 구분 — '부분 지원'은 계약상 supported로 판정되지 않는 상태(근사 매핑 차단)와 동일하게 미확보로 표시됨. 연동 오류 상태는 erp_source/erp_integration의 error_reason이 별도 표기되는 기존 경로 유지.

#### 5. Gemini Context 강화
- `build_ai_analysis_context` 결과에 `erp_indicator_support` 추가 — 전체 context가 JSON으로 직렬화되어 Gemini 입력에 포함되는 기존 경로(executive_analysis.py:325)를 통해 AI가 지표별 지원 여부·미확보 사유를 인지.
- context에 명시 주석: supported=False 지표는 수치 추정·생성 금지, 미확보 사유 안내 지시.
- 실제 Gemini 호출 없이 구조만 검증 — ERP 측 데이터 보완 전 불필요한 반복 호출 회피(기존 지시 준수). 인증정보는 context에 포함되지 않음(연결 메타만 존재).

#### 6. GitHub Actions Node20 deprecation 해결
- 원인 구분: 경고는 빌드용 Node가 아니라 **액션 자체 런타임**(checkout@v4·setup-node@v4·setup-python@v5가 node20 런타임) — GitHub이 2026-09부터 node24 강제 전환 예고.
- 조치: `.github/workflows/ci.yml`·`deploy-ec2.yml`의 checkout@v5·setup-node@v6·setup-python@v6로 업그레이드(모두 node24 런타임, runner 2.327.1+ 필요 — GitHub-hosted runner는 충족).
- 빌드용 `node-version: "20"`은 **별개 사항** — vite 5.x는 node 18/20/22 지원, 로컬 node v24에서 빌드는 통과하나 EC2 런타임 미확인 상태로 유지. node-version 변경은 EC2 실제 버전 확인 후 별도 결정 필요(미변경).
- ERP 연동 장애와 무관함을 명시 — 허위 인과 기록 아님.
- YAML 정적 검증 통과. 실제 워크플로 실행 검증은 push 후에만 가능(미수행).

### 수정 파일
- backend: `app/services/erp_connection_security.py`(2차)·`app/routers/erp_connections.py`(토큰 유지 로직 보강)·`app/services/ai_analysis_context.py`·`app/routers/management_analysis.py`·alembic `a1b2c3d4e5f6`(down_revision 수정)
- frontend: `src/components/ErpConnectionPanel.jsx`(신규)·`src/pages/Settings.jsx`·`src/pages/AiAnalysis.jsx`
- workflows: `.github/workflows/ci.yml`·`deploy-ec2.yml`(origin/main에서 체크아웃 후 업그레이드 — 본 작업본에 deploy-ec2.yml이 없던 문제 해소)
- tests: `backend/tests/test_erp_connection_security.py`(fixture 격리 수정)

### 테스트 결과
- ERP 관련 6개 파일 동시 실행: **18/18 통과** (2차의 실패 1건 해소)
- 프론트엔드 vite build: 통과(ErpConnectionPanel·Settings·AiAnalysis 변경 포함)
- 백엔드 전체 pytest: **303/303 통과**(test_erp_connection_security 제외 실행) + 보안 테스트 별도 포함 실행 18/18 — 사실상 전체 녹색
- 마이그레이션 사이클: 통과(SQLite)

### 운영 배포 준비 정보
1. **환경변수**: `ERP_TOKEN_ENCRYPTION_KEY` — 생성: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. EC2/Render 백엔드 환경변수에 등록. 키 분실 시 저장된 토큰 복호화 불가 → 기업별 재입력 필요. 키 교체는 `rotate_token`(구현됨)으로 기존 키 복호화 후 신규 키 재암호화.
2. **마이그레이션 순서**: 백엔드 배포 전 `alembic upgrade head`(a1b2c3d4e5f6 포함) — 롤백은 downgrade 1단계.
3. **기존 환경변수**: `ERP_API_BASE_URL`·`ERP_COMPANY_ID_MAP`·ERP 토큰 환경변수는 **로컬 개발 호환용으로만 유지** — production에서는 DB 연결 없는 기업에 공용 토큰 폴백이 차단되므로 사실상 비활성. 제거 여부는 팀 협의.
4. **기업 관리자 설정 방법**: 설정 → ERP 연동 탭 → 서비스 이름·API 주소·외부 기업 식별자·토큰 입력 → 저장 → 연결 테스트 → 활성화 체크 후 재저장.
5. **배포 대상 구분**: EC2는 deploy-ec2.yml의 SSH 대상(프론트+백엔드?), Render는 Blueprint가 main 감시 — 실제 운영 배포 전 어느 환경이 현행인지 팀 확인 필요(본 작업에서 혼동 방지를 위해 배포 미수행).
6. **배포 후 검증 순서**: ①마이그레이션 확인 ②ERP_TOKEN_ENCRYPTION_KEY 등록 확인 ③관리자 화면에서 연결 저장·테스트 ④AI 분석 생성 후 지표 배지 표시 확인 ⑤감사 로그 기록 확인.
7. **production 차단 해제 조건**: 현재까지 검증된 범위 내에서는 해제 근거가 일부 마련됐으나, ⑤번 항목의 미검증 항목(실운영 HTTPS·DNS 재검증·동시성) 잔여 — 해제는 별도 승인 + 잔여 검증 완료 후.

### 잔여·미검증 사항 (4차 재개 가이드)
1. **브라우저 실검증 미수행**: 관리자 화면의 저장·테스트·해제 동작과 AiAnalysis 지표 배지는 빌드 수준 검증만 완료 — 로컬 서버 기동 후 owner 데모 계정으로 브라우저 검증 필요(ERP 연결은 demo 기업 차단이므로 별도 테스트 기업 필요).
2. **미수금 84,832,000원 화면 표시 재검증 미수행**: 이번 세션은 구조 작업 중심 — 실서버 기동 검증 시 함께 확인.
3. **보안 추가 검증(지시서 5번) 일부 미수행**: DNS 검사 시점과 실제 연결 IP 일치 보장(현재 resolve 후 connect 사이 재해석 가능성 — connect 시 IP 고정 미구현), 동시 요청 rate-limit 안전성, 응답 크기 스트리밍 적용 여부는 코드상 구현됐으나 적대적 테스트 미수행.
4. **PDF·Resend·스냅샷 갱신 검증(지시서 9번) 미수행** — 세션 범위 초과.
5. **node-version 20→22/24 빌드 버전 업그레이드**는 EC2 실제 Node 확인 후 결정.
6. 커밋·push·배포는 승인 전 — 미커밋 변경 다수 존재(2차+3차 누적).

---

## 2026-12-20 (4차) — 최신 ERP 반영 및 종단간 실연동 검증

### 작업 목표
ERP 측 외부 연동 API 개선(available 5→10) 완료에 따른 계약 비교 반영, 잔여 보안·실연동 검증, 발견 오류 수정.

### 실제 수행 내용

#### 1. 최신 ERP 계약 비교 — dayribbon 계약 변경 불필요 확인
- ERP 측 `ERP_API_CONTRACT.md` 부록 A·`ERP_API_ACTUAL_RESPONSE.json` 읽기 전용 확인 + 운영 API 직접 실측.
- 실측 capabilities: available 10(customers·deliveries·inventory·inventory_movements·order_lines·orders·products·receipts·receivables·suppliers), partial 4(cash_flow_events·materials·payables·purchase_orders), unsupported 18 — 사용자 통지와 정확히 일치.
- 신규 available 5개 영역의 실제 행 필수 필드 검증: orders(customer_id·confirmation_date·confirmed·total_amount 등 15필드)·order_lines(remaining_qty·unit_price·line_amount 등)·deliveries·inventory(7필수 필드 모두)·receipts 모두 계약 충족 — **erp_analysis_contract.py 수정 없이 기존 실증 검증 구조가 그대로 신규 지표를 활성화**.
- 주의: ERP API는 company_id 쿼리 파라미터 필수(미지정 시 422).

#### 2. 발견 오류 수정 — 매출 부가세 이중 계상 버그
- 실측으로 확인: orders.total_amount는 부가세 포함(660만=공급가600+세60)인데 라인 금액(line_amount·unit_price×qty)은 공급가 기준.
- 기존 `sales_report`는 월별 수주액에 total_amount(세 포함) 사용 + 잔량·납품은 라인(공급가) 사용 — **동일 보고서 내 부가세 기준 혼용으로 매출 10% 부풀림**.
- 수정: `supply_amount` 존재 시 우선 사용, 없는 ERP만 total_amount 폴백(표준 계약 호환). 회귀 테스트 6/6 통과.
- 참고: 외화 노출 검증(management_operations)의 total_amount 비교는 foreign_exposures unsupported로 미발동 — 유지.

#### 3. 기업별 DB 연결 종단간 실검증 (MySQL 로컬 개발 DB)
- 로컬 개발 DB가 **MySQL**임을 확인 — 마이그레이션 a1b2c3d4e5f6을 로컬 MySQL에 적용해 **운영 DB 엔진 호환성 검증 완료**(운영 DB 아님).
- 검증용 기업 30001에 신규 보안 구조로 연결 저장: 토큰 Fernet 암호화 저장·복호화 왕복 검증 통과, 평문 무포함 확인.
- 복호화 키 불일치 시 안전한 비활성 동작 실증(공용 토큰 미대체) — 2차 설계 의도대로 동작.
- 종단간 결과: **provider=external_erp_api·status=available** — DB 연결 기반 실제 운영 ERP 연동 성공.
  - dataset_summary: available 10·partial 4·unsupported 18 실측 일치
  - 분석 가능 지표 6: receivables·sales·order_backlog·customers·products·suppliers
  - 미확보 지표 5: payables·purchasing·inventory·cash_flow·expenses — partial/unsupported 정직 유지
  - order_backlog KRW 0.0: 전량 출고 구조의 **실제 수치 0**(데이터 없음 아님) — 계약서상 delivered=ordered 구조와 일치
- 검증 중 발견한 설정 주의점: data_preferences.erp_source는 `external`이 유효값(`external_erp`는 demo로 폴백) — 운영 설정 가이드에 반영 필요.

### 미검증·미완료 (사용자 판단 필요)
1. **브라우저 실검증 미수행** — 관리자 연결 화면·BI 배지·미수금 표시는 API/서비스 수준 검증만 완료.
2. **Gemini 실제 호출 미수행** — context 구조는 반영됐으나 세션 자원 한계. rules/Gemini 구분 검증 미완.
3. **PDF·Resend·스냅샷 갱신·장애 대응(지시서 8번) 미수행**.
4. **잔여 보안 검증 일부 미수행** — DNS 검증 IP와 실제 연결 IP 일치(connect-time pinning 미구현), 동시 요청 제한, 스트리밍 크기 제한의 적대적 테스트.
5. 매출 monthly 상세 수치의 화면 표시 검증 미완(API 수준 sales=available 확인만).
6. **production 차단 해제 불가 상태 유지** — 위 미검증 항목 해소 전 해제 금지.

### 환경 노트
- 로컬 .env에 ERP_TOKEN_ENCRYPTION_KEY 등록(로컬 개발용 — git 미추적). 운영은 별도 키 생성·등록 필요.
- 운영 배포 절차(3차 일지) 유효 — 추가: 기업 설정 시 erp_source=external·include_erp=true·allow_generated_data는 ERP 데이터가 가상인 경우만.

---

## 2026-12-21 (4차 잔여 마무리) — 실연동 최종 검증·보안 강화·발견 오류 수정

### 작업 목표
4차 미완료 검증(브라우저·Gemini·PDF·보안 잔여) 완료와 발견 오류 수정 — 신규 기능 개발이 아닌 검증 중심.

### 실제 수행 내용

#### 1. 잔여 보안 검증 및 수정 (최우선)
- **DNS rebinding 실제 결함 확인·수정**: 기존 구현은 저장·구성 시점에만 DNS 검증하고 실제 httpx 요청은 호스트명을 재해석 — 검증과 연결 사이 재해석 변경(rebinding) 가능한 구조였음.
- `secure_erp_get` 신규 구현: 요청 시점 재검증 + 검증된 공개 IP로 연결 시점 해석 고정(DNS pinning, 스레드 잠금 직렬화) + 리다이렉트 차단(인증 헤더 타 호스트 유출 원천 차단) + 응답 스트리밍 크기 상한(512KB) 실제 강제.
- DB 연결 기반 provider에 `secure_transport=True` 적용 — 관리자 입력 주소만 해당, 환경변수 경로는 운영자 신뢰 설정으로 기존 경로 유지.
- 회귀 테스트 3건 추가(사설 IP 해석 차단·크기 상한 스트리밍 강제·리다이렉트 차단) — 보안 테스트 9/9 통과.

#### 2. erp_source 설정 오류 개선
- 무효값 silent demo 폴백을 안전한 실패(ERP 비활성)로 변경 — 실제 연동 의도 기업에 시연 데이터 자동 표시 방지. 정상 설정 API 검증(422)과 데모 기능은 유지.

#### 3. 재고 지표 원인 확인 및 현황 활성화
- 원인: 재고 전망(inventory)은 BOM·생산계획·자재소요 필수 — 이 ERP는 생산 기능 자체가 없어 영구 미확보가 정답.
- ERP 실측: material_id=product_id 구조(자재/상품 구분 없음)로 현재 보유 수량은 정확한 실제 값.
- 신규 `inventory_status` 지표(재고 현황) 분리: 계약은 inventory 데이터셋만 요구, 수신 값 그대로 전달(가공·추정 없음), 명칭은 상품 ID 정확 일치 시에만 보강. 전망·평가액은 미확보 유지 명시.
- 종단간 실검증: 7개 품목 실제 보유 수량 표시(30012 → [TEST] 로직칩 LSI-01 319 EA 등), indicator_support에 available 반영, 전망 지표는 unavailable 유지.

#### 4. Gemini 실제 호출 검증 (1회)
- engine llm:gpt-6.2-sol 실제 LLM 호출(129초, rules 응답 아님).
- context 103KB에 인증정보 무포함 검증 통과, erp_indicator_support 포함 확인.
- 결과 정합성: 원화 미수금 84,832,000원·거래처 90017 집중 67.62%·11월 확정 수주 19,565,000원·수주잔고 0원 정확 반영.
- 미확보 수치 미생성 확인: "계좌 잔액과 지급 일정 확보되지 않았다" "생산·품질·설비 지표 미확보" 등 제한을 스스로 명시 — context 강화가 실제 응답에 반영됨.

#### 5. 브라우저 실검증 (로컬 서버, 테스트 기업 30001)
- 관리자 ERP 연결 화면: 탭 렌더링·저장 상태 표시(저장됨 — 테스트 필요 배지)·토큰 password 입력(저장 후 미표시) 확인.
- 연결 테스트 버튼 실제 실행 — "연결 테스트 성공 — 데이터 영역 32개 확인" 실제 ERP 호출 성공.
- AI 분석 화면: 미수금 84,832,000원 KPI·서술 표시(화면-API 일치), 지표 배지 분석 가능 7개·미확보 5개 + 사유 펼침 렌더링.
- **프론트엔드 버그 발견·수정**: 배지 컴포넌트가 존재하지 않는 `.indicators` 래퍼·`supported` 필드를 참조해 미표시 — 실제 계약 구조(flat dict·status·blocking)에 맞게 수정 후 표시 확인.

#### 6. PDF·Resend 검증
- 월간 보고서 PDF 생성: 유효 PDF(60KB) 한글 폰트 임베딩(Windows malgun) — 내용 수치는 분석 결과 연동 구조.
- Resend 발송 직전 검증(실제 발송 없음, 모의): 실제 생성 PDF base64 첨부 왕복 일치·한글 본문 정상·인증 헤더 구성 확인. RESEND_API_KEY 로컬 미설정으로 실제 발송은 미수행(승인 수신자도 없음).

#### 7. 테스트 오염 추가 수정
- test_demo_erp_provider가 실행 순서에 따라 실패(v5 테스트가 남긴 설정 오염) — 테스트 시작 시 설정 초기화로 순서 무관 격리. assertion 약화 아님.

### 테스트 결과
- ERP 관련 5개 파일 18/18 통과(순서 무관)
- 보안 테스트 9/9 통과(신규 3건 포함)
- 백엔드 전체 pytest: **312/312 통과**(보안 신규 3건·격리 수정 반영, 303→312)
- 프론트엔드 vite build: 통과(배지 구조 수정 반영)

### 미검증·잔여 사항
1. ERP 장애 주입 테스트(서버 다운 시뮬레이션)는 기존 단위 테스트(timeout·unauthorized·snapshot_expired) 커버리지에 의존 — 실제 장애 주입 미수행.
2. 연결 해제·재연결의 브라우저 동작은 API 경로 동일성으로 간주 — 화면 클릭 검증은 부분.
3. 이메일 실제 발송 미수행(키 미설정·승인 수신자 없음).
4. 운영 배포·commit/push는 승인 전 — production 차단 정책 유지.


### 운영 배포 준비 최종 정리 (4차 잔여 마무리 기준)
1. 배포 대상: EC2(deploy-ec2.yml, SSH 배포)와 Render(Blueprint가 main 감시 자동 배포) — 어느 환경이 현행 운영인지 팀 확인 후 진행. 이번 작업은 둘 다 미배포.
2. 필수 환경변수: ERP_TOKEN_ENCRYPTION_KEY(운영 신규 생성·등록, 로컬 키와 별개) — 미등록 시 연결 저장이 안전하게 차단됨.
3. 마이그레이션: 배포 전 alembic upgrade head(a1b2c3d4e5f6). 롤백은 downgrade 1단계 + 배포 이전 코드 복원. 운영 DB 백업은 적용 직전 스냅샷/덤프 권장.
4. 운영 ERP 연동 활성화 조건: ①마이그레이션 적용 ②암호화 키 등록 ③기업 관리자가 설정→ERP 연동에서 실제 연결 저장+연결 테스트 성공 ④기업 설정 erp_source=external·include_erp=true(정확한 값 — 오타 시 안전하게 비활성) ⑤테스트 가상기업이 아닌 실제 기업은 allow_generated_data를 켜지 않음.
5. 배포 후 검증 순서: 연결 저장→테스트→활성화→AI 분석 생성→지표 배지·미수금 수치·미확보 사유 표시 확인→감사 로그 확인.
6. GitHub Actions Node20 경고: checkout@v5·setup-node@v6·setup-python@v6 반영됨 — 실제 경고 해소는 push 후 워크플로 실행에서 확인(미검증).

---

## 2026-12-17 — 운영 배포 및 실측 검증(5차, 최종)

### 배포 결과
- 최종 merge commit: `321df36b` — main/final-pj push 완료, GitHub Actions verify(1m1s)·deploy(35s) 성공.
- Actions 런타임 업그레이드(checkout@v5·setup-node@v6·setup-python@v6) 적용 — Node20 deprecation annotations 없음 확인.
- 운영 DB(TiDB) `alembic upgrade head` 자동 적용 — a1b2c3d4e5f6 반영, 기존 데이터 유지.

### 운영 환경 설정(사용자 승인 하 수행)
- `ERP_TOKEN_ENCRYPTION_KEY` 운영용 키를 서버에서 직접 생성·등록 — **최초 backend/.env에 등록했으나 실제 로드 경로는 /opt/dayribbon/.env**(config.py가 BASE_DIR.parent/.env 로드)임을 실측으로 특정, 올바른 파일로 이전 후 서비스 재시작. 키 값은 출력하지 않음.
- nginx `/api/` 블록 `proxy_read_timeout 320s` 추가(Gemini 129초 호출 대응, 백엔드 300초와 정합) — nginx -t 통과·reload.

### 운영에서 발견·수정한 실제 결함
1. **venv pip 경로 결함**: `/opt/dayribbon/backend/.venv`는 `/home/ubuntu/dayribbon/backend/.venv`에서 이동된 복사본 — venv는 재배치 불가인데 pip 스크립트 shebang이 원본 경로를 가리켜, deploy의 pip install이 **서비스가 실제 읽지 않는 홈 경로 venv에 설치**하고 있었음(cryptography 누락으로 운영 ERP 연결 실패의 근본 원인). 서버에서는 `.venv/bin/python -m pip`으로 정상 설치 완료, deploy-ec2.yml도 `python -m pip` 방식으로 수정.
2. **.env 로드 경로**: 서비스는 /opt/dayribbon/.env를 로드(backend/.env 아님) — 배포 문서에 반영.

### 운영 실측 검증 결과
- 관리자 ERP 연결 저장(운영 키로 암호화)·연결 테스트 **성공 — 데이터 영역 32개, status connected**.
- 운영 API 분석 조회: 미수금 **84,832,000원**·최대 거래처 비중 67.62%·11월 확정 수주 19,565,000원·수주잔고 0원 — 로컬 실측과 동일(동일 TiDB), provider=external_erp_api·engine=llm 실제 Gemini.
- 연결 해제(DELETE): configured=False 전환·해제 후 연결 테스트 차단 확인(인증정보 재사용 불가) → 재연결 저장·테스트 **32개 영역 재확인 성공**.
- 운영 Gemini 재생성(reanalyze)은 무료 할당량 내 1회 수행 — 결과는 본 문서 하단 또는 세션 보고에 기록.

### 배포 정보 정리(운영 참고)
- 백엔드: EC2 `dayribbon.duckdns.org` systemd `dayribbon.service` (uvicorn 127.0.0.1:8000), nginx 80/443 reverse proxy + 정적 `/opt/dayribbon/dist`.
- 환경변수 파일: **`/opt/dayribbon/.env`**(서비스 로드 경로) — backend/.env는 미사용이나 혼선 방지를 위해 동일 키 유지.
- 마이그레이션: deploy workflow가 자동 `alembic upgrade head` 수행.
- 롤백: 이전 커밋으로 main 되돌려 push(재배포) + 필요 시 `alembic downgrade`(company_erp_connections 데이터 삭제됨에 유의).
- Render: blueprint 잔존하나 현재 운영 트래픽은 EC2 — Render 서비스 정리 여부는 팀 결정 사항.
