# 외부 API 설정 가이드 (API_SETUP_GUIDE)

작성일: 2026-11-30 · 정식 전환 D 마무리

> 모든 키는 Render 환경변수 또는 USB의 `.env`에만 보관한다. Git에 커밋하지 않는다.
> 키가 없는 서비스는 `enabled=False`로 동작하며 전체 개발은 중단되지 않는다.
> 키 발급·유료 결제는 사용자가 직접 진행한다.

## 상태 요약

| 서비스 | 용도 | 상태 | 비용 |
|---|---|---|---|
| Resend 이메일 | 알림·보고서 발송 | ✅ 연동 완료 (`RESEND_API_KEY` 설정됨) | 무료 (월 3,000통) |
| GDELT | 글로벌 뉴스 수집 | ✅ 연동 완료 (키 불필요) | 무료 |
| TiDB | 운영 DB | ✅ 연동 완료 | 무료 (Serverless) |
| EXIM 환율 | 환율 수집 | ⏳ 키 대기 (`EXIM_API_KEY`) | 무료 |
| ECOS | 기준금리 수집 | ⏳ 키 대기 (`ECOS_API_KEY`) | 무료 |
| FRED | 미국 경제지표 | ⏳ 키 대기 (`FRED_API_KEY`) | 무료 |
| EIA | WTI 원유가 | ⏳ 키 대기 (`EIA_API_KEY`) | 무료 |
| OpenDART | 기업 공시 | ⏳ 키 대기 (`DART_API_KEY`+`DART_CORP_CODES`) | 무료 |
| LLM | AI 분석 강화 | ⏳ 키 대기 (미설정 시 규칙 기반) | 무료~유료 선택 |
| 관세청 | 수출입 통계 | ⏳ 수집기 미구현·키 대기 | 무료 |
| KOSIS | 국가통계 | ⏳ 수집기 미구현·키 대기 | 무료 |
| 카카오 알림톡 | 알림 발송 | ⏳ 사업자등록 필요 — 후속 개발 | 건당 과금 |
| 뉴스 RSS | 뉴스 수집 | ⛔ 이용 조건 불명확 — 운영 차단 | — |

---

## A. LLM API — Gemini 연동 완료 (로컬 실검증 2026-11-30)

- **용도**: 위험 분석·경영 해석의 AI 생성. 미설정 시 규칙 기반 엔진이 동작하므로 필수 아님.
- **현재 연동**: Google Gemini OpenAI 호환 엔드포인트 — 로컬에서 실제 분석 호출 검증 완료
- **공식 홈페이지·발급 경로**: Google AI Studio — aistudio.google.com → Get API key → Create API key
- **필요한 계정**: Google 계정
- **환경변수**:
  - `LLM_API_KEY` = AI Studio 키
  - `LLM_BASE_URL` = `https://generativelanguage.googleapis.com/v1beta/openai/`
  - `LLM_MODEL` = `gemini-3.5-flash` (실검증 모델)
  - 선택: `LLM_TIMEOUT_SEC`(기본 90 — 분석 호출 실측 30~70s), `LLM_MAX_RETRIES`(기본 1), `LLM_MONTHLY_TOKEN_BUDGET`(기본 0=무제한)
- **무료 이용 여부**: 무료 티어로 실호출 확인됨 (일일 한도 존재 — 계정 화면에서 확인)
- **모델 선택 실검증 기록** (2026-11-30):
  - `gemini-3.8-flash`·`gemini-3.7-flash` — 최신 모델, 수요 폭주로 503 빈발
  - `gemini-2.5-flash`·`gemini-2.5-flash-lite` — 신규 계정에서 404 (구형 제한)
  - `gemini-3.5-flash` — ✅ 안정 (응답 1.5~40s). 대안: `gemini-3.5-flash-lite`(더 빠름), `gemini-3.6-flash`
- **응답 형태 주의**: Gemini는 `{"analyses":[...]}` 대신 최상위 배열 `[{...}]` 반환·텍스트 필드를 배열로 반환·응답 뒤 JSON 덧붙임 — `llm_provider._parse_response`가 모두 처리
- **이용 제한**: 무료 티어 일일 한도·rate limit — 초과 시 429 → 재시도 후 규칙 엔진 폴백. `LLM_MONTHLY_TOKEN_BUDGET`으로 상한 설정 가능.
- **상업적 이용 조건**: Google Gemini API 약관상 상업적 이용 가능 (무료 티어는 입력 데이터가 모델 개선에 사용될 수 있음 — 기밀 데이터 전송 금지, 아래 옵트인 참조)
- **추가 조건**: 외부 LLM 호출은 기업별 `allow_external_ai` 옵트인 필요 (기본 OFF — 미승인 기업 데이터는 외부 전송되지 않음). 전송 내용은 검증된 KPI·위험 평가·프로필 라벨뿐이며 자격증명·개인정보 미포함.
- **연동 방법**: Render `dayribbon-api` → Environment에 `LLM_API_KEY`·`LLM_BASE_URL`·`LLM_MODEL` 등록 후 재배포.
- **연결 검증**: 분석 실행 → 결과 `engine`이 `llm:gemini-3.5-flash`이면 성공, `rule-based`면 폴백. 호출 이력은 `LlmCall`(토큰·지연·상태)에 기록.
- **예상 비용**: 무료 티어 한도 내 0원.
- **사용자 작업**: Render 환경변수 등록(키는 이미 발급됨 — `.env` 보관) → 기업별 `allow_external_ai` 켜기.
- **다른 공급처 옵션**: OpenAI(platform.openai.com)·OpenRouter(openrouter.ai)·로컬 Ollama(`http://localhost:11434/v1`) — `LLM_BASE_URL`/`LLM_MODEL`만 바꾸면 동일하게 동작.

## B. 관세청 API (수출입 무역통계)

- **용도**: 수출입 실적·품목별 통계 수집기 (후속 개발 대상 — 현재 수집기 미구현).
- **공식 홈페이지**: 공공데이터포털 data.go.kr → "관세청 수출입무역통계" 검색
- **발급 경로**: data.go.kr 회원가입 → 해당 API 활용신청 → 마이페이지에서 인증키(Encoding/Decoding) 발급
- **필요한 계정**: 공공데이터포털 계정
- **필요한 환경변수**: 수집기 구현 시 `KCS_API_KEY` 등으로 추가 예정
- **무료 이용 여부**: 무료
- **이용 제한**: 일일 호출 건수 제한(보통 10,000건/일), 개발계정 트래픽 제한
- **상업적 이용 조건**: 공공데이터포털 제공 공공데이터 — 상업적 이용 가능(출처 표기 권장)
- **연동 방법**: 수집기 구현 후 키만 등록 (후속 개발 항목)
- **연결 검증**: 수집기 구현 후 수집기 상태 화면의 `last_success_at` 확인
- **예상 비용**: 무료
- **사용자 작업**: data.go.kr 계정 생성 + 인증키 발급 (수집기 구현 전까지 불필요)

## C. KOSIS API (국가통계포털)

- **용도**: 산업별 통계·경제지표 수집기 (후속 개발 대상 — 현재 수집기 미구현).
- **공식 홈페이지**: kosis.kr → 오픈API
- **발급 경로**: kosis.kr 회원가입 → 오픈API 메뉴 → 인증키 신청·발급
- **필요한 계정**: KOSIS 계정
- **필요한 환경변수**: 수집기 구현 시 `KOSIS_API_KEY` 등으로 추가 예정
- **무료 이용 여부**: 무료
- **이용 제한**: 일일 호출 제한(약 10,000건/일)
- **상업적 이용 조건**: 통계청 공공데이터 — 상업적 이용 가능(출처 표기)
- **연동 방법·연결 검증**: 관세청과 동일 — 수집기 구현 후 진행
- **예상 비용**: 무료
- **사용자 작업**: KOSIS 계정 + 인증키 발급 (후속 단계)

## D. Resend 도메인 인증 (다른 수신자 발송용)

- **용도**: 현재 테스트 발신자 `onboarding@resend.dev`는 **가입 이메일로만** 발송 가능. 도메인 인증 시 `noreply@보유도메인`으로 임의 수신자에게 발송 가능.
- **공식 홈페이지**: resend.com → 로그인 → Domains
- **발급(인증) 경로**: Domains → Add Domain → 도메인 입력 → 안내된 DNS 레코드(TXT/DKIM, MX/SPF)를 도메인 DNS에 등록 → Verify
- **필요한 계정·자산**: Resend 계정(보유) + **본인 소유 도메인** (없으면 도메인 등록 비용 발생 — 연 약 1~2만 원)
- **필요한 환경변수**: `RESEND_FROM`(예: `dayribbon <noreply@도메인>`). `RESEND_API_KEY`는 설정 완료.
- **무료 이용 여부**: Resend 무료 티어 월 3,000통·일 100통 — 도메인 인증 자체는 무료
- **이용 제한**: 무료 티어 한도 초과 시 발송 중단(과금 아님)
- **상업적 이용 조건**: 이용 약관상 상업적 이용 가능
- **연동 방법**: DNS 레코드 등록 → Verify → Render에 `RESEND_FROM` 등록
- **연결 검증**: 테스트 발송을 다른 주소로 발송 → `sent`이면 성공
- **예상 비용**: 도메인 보유 시 0원 / 신규 등록 시 연 1~2만 원
- **사용자 작업**: 도메인 결정 → DNS 레코드 등록 → `RESEND_FROM` 설정

## E. 카카오 알림톡

- **용도**: 알림톡 채널 실발송 (`KAKAO_API_URL`, `KAKAO_API_KEY`, `KAKAO_SENDER_KEY`)
- **공식 홈페이지**: 카카오 비즈메시지는 직접 API 미제공 — 발송 대행사(알리고, 비즈톡, NHN Toast 등) 경유 필수
- **발급 경로**: ① 카카오톡 채널 생성(business 카카오) ② 발송 대행사 가입 → 채널 연동 → 발신프로필(채널) 등록 → API 키 발급 ③ 알림톡 템플릿 등록·검수
- **필요한 계정**: 카카오 비즈니스 계정 + **사업자등록증** (개인 불가) + 대행사 계정
- **무료 이용 여부**: 아님 — 건당 과금
- **이용 제한**: 알림톡 템플릿 사전 검수, 건당 요금
- **상업적 이용 조건**: 사업자 대상 서비스
- **예상 비용**: 건당 약 8~15원 + 대행사별 월 기본료(있을 수 있음)
- **현재 상태**: 사업자등록·유료 발송 조건으로 **후속 개발 대상 유지** — 카카오 미연동으로 전체 개발은 중단되지 않음
- **사용자 작업**: 사업자등록 + 카카오 채널 생성 + 대행사 가입 (추후)

## 기존 수집기 키 발급 경로 (키 대기 중)

| 키 | 발급 경로 | 비고 |
|---|---|---|
| `EXIM_API_KEY` | koreaexim.go.kr → 사이트 → 오픈API → 환율 API 신청 | 무료, 즉시 발급 |
| `ECOS_API_KEY` | ecos.bok.or.kr → 오픈API → 인증키 신청 | 무료 |
| `FRED_API_KEY` | fred.stlouisfed.org → My Account → API Keys | 무료 |
| `EIA_API_KEY` | eia.gov → Open Data → API Key 신청 | 무료 |
| `DART_API_KEY` | opendart.fss.or.kr → 인증키 신청 | 무료, `DART_CORP_CODES`(고유번호)도 필요 |

모두 Render `dayribbon-api` → Environment에 등록하면 다음 스케줄러 틱부터 수집 시작 — 코드 변경 불필요.

## 국세청 사업자등록정보 진위확인 및 상태조회 (2026-12-02 진위확인 강화)
- 공공데이터포털 15081808 — 활용 신청 후 일반 인증키 발급, 무료(1회 100건·1일 100만건)
- 환경변수: `NTS_API_KEY`(필수), `NTS_API_TIMEOUT_SEC`(기본 10)
- 인증키 이중 인코딩 주의: 포털 발급 키가 URL 인코딩 형태(% 포함)면 코드에서 한 번 디코딩 후 사용 — 평문·인코딩키 모두 동작
- 사용 API 2종:
  - 진위확인 POST `https://api.odcloud.kr/api/nts-businessman/v1/validate` — body `{"businesses":[{"b_no","start_dt","p_nm"}]}`, 응답 valid 01=일치/02=불일치
  - 상태조회 POST `https://api.odcloud.kr/api/nts-businessman/v1/status` — body `{"b_no":[...]}`, 응답 b_stt_cd 01=계속/02=휴업/03=폐업
- 신규 개업자는 국세청 반영까지 1~2일 소요 — 이 기간은 pending 처리(거절 아님)
- 키 미설정·통신 오류·한도 초과 시에도 서비스는 중단되지 않고 인증 대기 상태로 유지
