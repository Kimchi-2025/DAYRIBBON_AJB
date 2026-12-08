# 필요한 API 키·외부 설정 (REQUIRED_API_KEYS)

작성일: 2026-11-25 · 갱신: 2026-11-30

> 모든 키는 USB의 `.env`에만 보관한다. Git·로컬 작업공간에 커밋하지 않는다.
> 키가 없으면 해당 수집기/기능은 `enabled=False`로 동작하고 Mock 테스트로 검증된다.
> 서비스별 상세 발급 경로·비용·검증 방법은 `docs/API_SETUP_GUIDE.md` 참조.

## 데이터 수집

| 변수 | 공급처 | 발급처 | 비용 | 현재 상태 |
|---|---|---|---|---|
| `EXIM_API_KEY` | 한국수출입은행 환율 | oapi.koreaexim.go.kr | 무료 | 키 대기 |
| `ECOS_API_KEY` | 한국은행 ECOS | ecos.bok.or.kr | 무료 | 키 대기 |
| `FRED_API_KEY` | FRED 연준 데이터 | fred.stlouisfed.org | 무료 | 키 대기 |
| `EIA_API_KEY` | 미국 에너지정보청 | eia.gov | 무료 | 키 대기 |
| `DART_API_KEY` | OpenDART 공시 | opendart.fss.or.kr | 무료 | 키 대기 |
| `DART_CORP_CODES` | DART 고유번호 목록 | opendart 고유번호 다운로드 | 무료 | 키 대기 (키와 함께 필요) |
| `NEWS_API_KEY` | 뉴스 검색 API(보강용) | — | — | 선택 사항 |
| — | GDELT | 불필요 | 무료(오픈 데이터) | ✅ 운영 연동 완료 — 실제 수집 동작 확인 |
| — | 뉴스 RSS | `NEWS_RSS_URLS` | 무료 | 운영 차단 — Google RSS 상업적 이용 조건 불명확 |

## LLM 분석

| 변수 | 용도 | 비고 |
|---|---|---|
| `LLM_API_KEY` | 외부 LLM 인증 | ✅ 발급 완료 (Google AI Studio) — 로컬 실검증됨, Render 미등록 |
| `LLM_BASE_URL` | OpenAI 호환 엔드포인트 | Gemini: `https://generativelanguage.googleapis.com/v1beta/openai/` |
| `LLM_MODEL` | 모델명 | `gemini-3.5-flash` 실검증 (3.8·3.7은 수요 폭주 503, 2.5는 신규 계정 404) |
| `LLM_TIMEOUT_SEC` | 호출 타임아웃 (기본 30) | 선택 |
| `LLM_MAX_RETRIES` | 재시도 횟수 (기본 1) | 선택 |
| `LLM_MONTHLY_TOKEN_BUDGET` | 기업당 월 토큰 예산 (기본 0=무제한) | 초과 시 자동 폴백 |

추가 조건: 외부 LLM 호출은 **기업별 `allow_external_ai` 옵트인**이 필요하다
(기업 설정 화면 토글, 기본 OFF).

## 데이터베이스

| 변수 | 용도 | 상태 |
|---|---|---|
| `DATABASE_URL` | TiDB/MySQL 접속 (`mysql+pymysql://...`) | ✅ 운영 연동 완료 (TiDB Serverless) |
| `DB_SSL_CA` | TiDB Cloud TLS CA 파일 경로 | 연동 완료 (TiDB 내장 TLS — 경로 불필요) |
| `DB_POOL_SIZE` / `DB_POOL_RECYCLE` | 커넥션 풀 | 선택 |

## 기타

| 변수 | 용도 | 상태 |
|---|---|---|
| `ALLOW_UNVERIFIED_SOURCES` | 이용 조건 미검증 공급처(Google 뉴스 RSS)를 production에서 강제 활성화 — 기본 0 | 선택 |
| `RESEND_API_KEY` | Resend 이메일 발송 (HTTPS API) | ✅ 운영 연동 완료 — 실발송 검증됨 |
| `RESEND_FROM` | Resend 발신자 | 테스트 발신자 사용 중 — 도메인 인증 시 변경 |
| `SMTP_*` | SMTP 이메일 (폴백) | Render 무료 플랜에서 포트 차단 — 백업용 보관 |
| `KAKAO_API_URL`·`KAKAO_API_KEY`·`KAKAO_SENDER_KEY` | 카카오 알림톡 | 후속 개발 — 사업자등록·건당 과금 필요 |
| `SCHEDULER_ENABLED` | 백그라운드 스케줄러 활성화 (기본 1) | 0이면 스케줄러 미시작 — 테스트/단일 워커용 |

## NTS_API_KEY — 국세청 사업자등록정보 진위확인 및 상태조회 (진위확인 강화 반영)
| 항목 | 내용 |
|---|---|
| 용도 | 기업 가입 시 사업자등록번호·대표자명·개업일자 진위확인 + 계속사업자 상태조회 |
| 발급 | 공공데이터포털(data.go.kr) → "국세청_사업자등록정보 진위확인 및 상태조회 서비스" 활용 신청 (보통 수 시간 내 승인) |
| 비용 | 무료 (1회 100건, 1일 100만건) |
| 미설정 시 | 형식(체크섬) 검증만 수행, 기업은 인증 대기(pending) — 서비스 중단 없음 |
| 주의 | 키가 URL 인코딩 형태여도 자동 처리됨. 키 원문을 로그·코드에 남기지 않음 |
