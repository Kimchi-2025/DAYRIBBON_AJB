# dayribbon 요구사항 명세서 (작성본)

> AI 기반 중소기업형 맞춤형 BI 시스템 — 실제 구현 기준  
> 작성일: 2026-12-08

## 1. 서비스 콘셉트

dayribbon은 중소·중견기업의 내부 재무·매출·구매 데이터와 외부 시장 데이터를 연결해 경영 현황, 위험, 대응 방향을 제공하는 B2B SaaS이다. 단순히 차트를 보여주는 BI가 아니라, 수치 계산은 Python이 수행하고 AI는 검증된 결과를 해석하며, 최종 의사결정은 사람이 수행하는 구조를 목표로 한다.

### 1-1. 기존 방식과의 차이

| 구분 | 기존 방식 | dayribbon |
|---|---|---|
| 데이터 확인 | 재무 자료와 시장 뉴스를 개별 확인 | 내부 실적과 외부 지표를 하나의 워크스페이스에서 결합 |
| 분석 | 담당자가 수작업 해석 | KPI·위험 점수 자동 계산, LLM 해석 및 규칙 엔진 폴백 |
| 알림 | 위험을 사후에 인식 | 위험·분석 완료·주간 요약 알림 |
| 의사결정 | 회의록·메신저에 분산 | 수용/보류/미수용과 후속 조치 이력 관리 |
| 보고 | 월별 보고서 수작업 작성 | 월간 보고서 자동 생성·PDF·이메일 발송 |

### 1-2. 프로젝트 개요

- 프로젝트명: dayribbon — AI 기반 중소기업형 맞춤형 BI 시스템
- 서비스 형태: B2B SaaS
- 개발 인원: 2명(프로젝트 기획서 기준)
- 주요 고객: 국내 중소·중견기업
- 초기 집중 산업: 반도체·제조업
- 최종 의사결정: 사람
- ERP 관계: 독립 운영 및 향후 연동, 현재 ERP 기능 중복 개발 아님

## 2. 주요 링크 및 배포 도메인

| 구분 | URL/위치 | 비고 |
|---|---|---|
| Frontend | https://dayribbon-web.onrender.com | Render Static Site |
| Backend API | https://dayribbon-api.onrender.com | Render Web Service |
| GitHub | https://github.com/tjdrms8353-spec/final-project | 프로젝트 문서 기준 |
| DB | TiDB Cloud Serverless final-dayribbon | 외부 접속 문자열은 비공개 |

## 3. 기술 스택

| 분야 | 실제 적용 기술 | 비고 |
|---|---|---|
| 프론트엔드 | React 18, Vite, React Router, Tailwind CSS v4, Recharts | 실제 package.json 확인 |
| 백엔드 | Python, FastAPI, SQLAlchemy, Pydantic, Uvicorn | 실행 및 테스트 확인 |
| 데이터베이스 | SQLite(개발), TiDB Cloud Serverless(운영), Alembic | TiDB TLS 실연동 완료 |
| AI 분석 | Google Gemini OpenAI 호환 API, gemini-3.5-flash | 운영 실연동 검증, 실패 시 규칙 엔진 폴백 |
| 데이터 처리 | pandas, openpyxl, httpx | CSV/XLSX 업로드와 외부 API 수집 |
| 보고서 | fpdf2, NanumGothic | 운영 컨테이너 한글 PDF 생성 확인 |
| 이메일 | Resend HTTPS API, SMTP 폴백 | Render SMTP 차단 우회 |
| 배포 | Render Blueprint, Docker, GitHub Actions | 자동 배포 및 CI |
| 검토 후 미적용 | Polars, Scikit-learn, Airflow, OCR, Playwright | 기획서 검토 대상이었으나 현재 코드 미적용 |

## 4. 디렉터리 구조

```plaintext
dayribbon/
├── backend/
│   ├── app/
│   │   ├── routers/       # 기능별 API 라우터
│   │   ├── services/      # KPI·위험·LLM·수집·발송·보고서
│   │   ├── models.py      # SQLAlchemy 28개 테이블
│   │   └── main.py        # FastAPI 앱·스케줄러
│   ├── alembic/           # DB 마이그레이션 13개
│   └── tests/             # pytest 163개
├── frontend/
│   └── src/
│       ├── pages/         # 화면 19개 컴포넌트
│       ├── components/    # Layout·공통 UI
│       └── services/      # 금융 API 클라이언트
├── docs/                  # 기획·설계·진행·테스트 문서
├── sample-data/           # 업로드 테스트 데이터
└── scripts/               # 다중 PC 동기화·실행 스크립트
```

## 5. 단계별 개발 프로세스

| 구분 | 실제 확인 날짜 | 주요 내용 | 상태 |
|---|---|---|---|
| 기획·분석 | 2026-11-25 | 프로젝트 통합 기획서, 20단계 계획, 데모→정식 전환 분석 | 완료 |
| 설계 | 2026-11-25~11-26 | DB·권한·워크스페이스·수집·분석·배포 구조 설계 | 완료 |
| 구현 | 2026-11-25~12-02 | 백엔드/프론트엔드/수집/KPI/LLM/발송/사업자 인증 구현 | 완료·일부 운영 반영 대기 |
| 배포 | 2026-11-26~12-01 | Render·TiDB 실배포, 운영 검증, Gemini 운영 실연동 | 완료 |
| 피드백 | 2026-12-08 기준 | 외부 사용자 피드백 수집은 미실시, 운영 피드백 기반 수정만 반영 | 예정 |
| 문서화·검증 | 2026-12-08 | pytest 163/163 통과, 프론트엔드 빌드 성공, 제출 문서 작성 | 완료 |

## 6. 개발 환경 규칙

- 환경 변수는 프로젝트 루트 `.env`와 Render Environment에 관리하고 Git에 커밋하지 않는다.
- USB에는 소스코드·문서·git 이력·인증 파일만 보관하고 venv·node_modules·빌드 산출물은 각 PC에서 재생성한다.
- `APP_ENV=production`에서는 DATABASE_URL이 필요하며 SQLite로 시작할 수 없다.
- production에서는 데모 시드와 데모 이벤트가 자동 비활성화된다.
- 비밀번호·API 키·토큰 원문을 코드·문서·로그에 기록하지 않는다.

## 7. 산출물 규칙

- 원본 HWPX 양식은 수정하지 않고 작성본만 생성한다.
- 구현 완료·로컬 검증 완료·운영 배포 완료·예정 상태를 구분한다.
- 확인되지 않은 작업 시간·팀원 성명·기관 정보를 임의로 생성하지 않는다.

## 8. UI/UX 디자인 원칙

- B2B SaaS형 좌측 사이드바와 카드·차트 중심 대시보드를 사용한다.
- 권한과 데이터 상태를 색상만이 아니라 텍스트 배지로 함께 표시한다.
- AI 결과에는 엔진 표시(`llm:gemini-3.5-flash` 또는 규칙 기반)를 유지한다.
- 미승인 기업에는 데이터 메뉴 대신 인증 안내 화면을 제공한다.
- 모바일에서는 햄버거 메뉴와 반응형 레이아웃을 제공하나 실기기 검증은 후속 과제이다.

## 9. 권한 및 로그인

| 권한 | 설명 | 데이터 변경 |
|---|---|---|
| OWNER | 대표/최고관리자 | 전체 쓰기·사용자 권한·외부 AI 승인 |
| ADMIN | 관리자 | 쓰기·설정·초대·보고서 |
| MEMBER | 실무 담당자 | 내부 데이터 입력 등 제한적 쓰기 |
| VIEWER | 읽기 전용/감사 | 조회만 가능, 쓰기 403 |

로그인 토큰은 opaque token이며 DB에 해시로 저장된다. 로그인 5회 실패 시 15분 잠금이 적용된다. 기업 사용자 초대는 해시 토큰과 이메일 일치 검증을 사용한다.

## 10. 페이지별 요구사항

| 경로 | 화면 | 주요 기능 |
|---|---|---|
| / | 서비스 소개 | 서비스 가치·주요 기능 안내 |
| /login | 로그인 | 이메일 로그인, 운영 모드별 안내 |
| /signup | 회원가입 | 계정 생성 |
| /onboarding | 온보딩 | 기업 등록·초대 수락·워크스페이스 선택 |
| /app/dashboard | 경영 대시보드 | 핵심 KPI·위험·알림 요약 |
| /app/news | 뉴스·산업 동향 | 수집 뉴스·관련도·출처 |
| /app/finance | 금융·경제 지표 | 시장 지표·공식 이벤트·비교 차트 |
| /app/data | 내부 데이터 관리 | 직접 입력·CSV/XLSX 미리보기·확정 업로드 |
| /app/kpi | 경영 KPI 분석 | 16개 KPI와 데이터 부족 상태 표시 |
| /app/analysis | AI 경영 분석 | 성장·방향성·위험 분석과 엔진 표시 |
| /app/simulation | 위험 시뮬레이션 | 환율·금리·원자재 변동 영향 계산 |
| /app/alerts | 알림 센터 | 위험·분석·주간 요약 알림 |
| /app/decisions | 의사결정·후속 조치 | 수용/보류/미수용과 후속 조치 |
| /app/reports | 월간 경영 보고서 | 보고서 생성·PDF 다운로드 |
| /app/settings | 기업 설정 | 기업 정보·AI 승인·사용자·알림·사업자 인증 |
| /app/guide | 이용 안내 | 메뉴 사용법·이용 흐름·FAQ |
| /app/audit | 감사 추적 로그 | 사용자 활동 조회 |
| /app/ops | 운영 상태 | 발송 큐·수집기·LLM 사용량, 관리자 전용 |

## 11. 비기능 요구사항

| 항목 | 요구사항 | 현재 상태 |
|---|---|---|
| 성능 | 무료 인프라에서도 핵심 기능 동작 | Render/TiDB 운영 확인, 콜드스타트 제약 있음 |
| 보안 | 토큰·비밀번호 해시, 권한 검증, 기업 격리 | 구현 및 테스트 완료 |
| 정합성 | 미입력과 0 구분, 외래키 검사 | nullable 설계 및 sqlite FK 검사 적용 |
| AI 안전 | 옵트인·최소 전송·인젝션 가드·폴백 | 구현 및 테스트 완료 |
| 감사 | 주요 입력·수정·발송 추적 | audit_logs 구현 |
| 이용 조건 | 외부 데이터 출처·라이선스 관리 | DATA_LICENSES.md 문서화 |
| 취약점 스캔 | 의존성 스캔 자동화 | 미구축, 후속 과제 |

## 12. 결정 및 미결 사항

| 항목 | 상태 | 내용 |
|---|---|---|
| 서비스 콘셉트 | 결정 | 내부 데이터 + 외부 시장 데이터 + AI 해석 + 사람의 의사결정 |
| DB | 결정 | 개발 SQLite, 운영 TiDB Cloud |
| 배포 | 결정 | Render Blueprint, 실배포 완료 |
| LLM | 결정 | Gemini gemini-3.5-flash, 규칙 엔진 폴백 |
| 이메일 | 결정 | Resend HTTPS API 우선, SMTP 폴백 |
| 카카오 알림 | 미결 | 사업자등록·벤더 계약 필요 |
| 외부 API 키 | 미결 | EXIM/ECOS/FRED/EIA/DART 키 대기 |
| ERP 연동 | 후속 | 별도 ERP 완성 후 API 연동 검토 |
| 사업자 인증 강화 운영 반영 | 미결 | 로컬 검증 완료, 운영 배포 승인 필요 |
