# dayribbon — 중소기업 맞춤형 BI 시스템

AI 기반 중소기업형 맞춤형 BI(경영 인텔리전스) 시스템의 **정식 서비스 프로젝트**입니다.
재무 데이터 업로드 + 외부 시장 데이터(환율·금리·뉴스) 수집 → 분석·위험 감지·
의사결정·보고서까지 제공합니다.

## 폴더가 2개인 이유

USB의 `dayribbon/` 폴더 아래에는 성격이 다른 두 프로젝트가 있습니다.

| 폴더 | 역할 |
|---|---|
| `dayribbon-bi-demo/` | **원본 데모** — 처음 개발한 시연용 코드. 데모 계정·가상 데이터 포함. 보존용이며 수정하지 않음 |
| `dayribbon/` | **정식 서비스 프로젝트 (이 저장소)** — 데모를 기반으로 회원가입·기업별 격리·실데이터 수집 등 정식 전환을 진행 중인 독립 git 저장소 |

데모를 덮어쓰지 않고 별도 폴더에서 전환하는 이유: ① 시연 가능한 데모를 유지하기 위해
② 데모용 가상 데이터와 실서비스 데이터의 혼합을 막기 위해.

문서: `작업일지.md`(기능별 목적·방식·사용법), `docs/PRODUCTION_PLAN_A.md`(전환 단계),
`docs/DEPLOY_RENDER.md`(Render 배포 가이드), `docs/dayribbon_project_plan.pdf`(기획서)

## 배포된 서비스 (Render + TiDB)

| 항목 | 주소/정보 |
|---|---|
| 웹 앱 | https://dayribbon-web.onrender.com |
| 백엔드 API | https://dayribbon-api.onrender.com (`/api/health`, `/api/health/db`) |
| DB | TiDB Cloud Serverless (`final-dayribbon`) — TLS 필수 |

사용: 웹 앱에서 회원가입 → 기업 등록 → 온보딩 후 이용.

### 데모 체험 계정

운영 사이트에 데모 워크스페이스 **(데모) 한빛세미텍**이 심어져 있습니다.
회원가입 없이 아래 계정으로 로그인하면 채워진 대시보드·분석·알림을 체험할 수 있습니다
(비밀번호 공통 `demo1234`, 데모 데이터는 화면에 `데모` 표기됨).

| 계정 | 역할 |
|---|---|
| `owner@dayribbon.demo` | 대표 (모든 권한) |
| `admin@dayribbon.demo` | 관리자 (쓰기·설정) |
| `member@dayribbon.demo` | 실무 (읽기 중심) |
| `viewer@dayribbon.demo` | 감사 (조회 전용) |

### 알아둘 것

- **첫 접속 지연**: Render 무료 플랜은 요청이 없으면 슬립합니다. 첫 요청에
  ~50초 걸리는 건 오류가 아니라 서비스가 깨어나는 중입니다.
- **배포 방식**: 저장소 루트의 `render.yaml`(Blueprint) 기준 — main 브랜치에
  push하면 Render가 자동 재배포합니다. 수동 재배포는 서비스 페이지의
  Manual Deploy.
- **환경변수**: `.env`는 Git에 포함되지 않습니다. 운영 값은 Render 대시보드
  → `dayribbon-api` → Environment에서 관리합니다 (DATABASE_URL 등).
- **TiDB 허용 목록**: 현재 `0.0.0.0/0`(전체 허용) 상태입니다. 보안 강화 시
  Render outbound 범위(`74.220.48.0/24`, `74.220.58.0/24`) + 본인 PC IP로 축소하세요.
- **외부 연동 상태**: LLM 분석은 Gemini(`gemini-3.5-flash`)가 운영 연동되어
  있습니다 — 기업 설정에서 외부 AI 사용을 승인한 기업만 동작하며, 실패 시
  규칙 기반 분석으로 자동 대체됩니다. EXIM/ECOS/FRED/EIA/DART 수집기는
  키 발급 후 Render Environment에 추가하면 활성화됩니다 (`docs/REQUIRED_API_KEYS.md`).
- **수집 스케줄러**: 서버가 깨어있을 때만 동작 — 무료 플랜에서는 수집이 간헐적입니다.

## 사용자 이용 가이드 (메뉴별)

사용자는 **쓰기 권한(대표·관리자)**과 **열람 권한(멤버·감사)**으로 나뉩니다.
입력·업로드·발송·의사결정은 쓰기 권한만 가능합니다.

| 메뉴 | 누가 | 어떻게 | 어떤 결과 |
|---|---|---|---|
| **내부 데이터 관리** | 경영관리 담당자 (쓰기) | ① 매월 회계 마감 후 월별 재무(매출·영업이익·비용 등) 직접 입력 또는 ② Excel/CSV 업로드 → 미리보기로 기존값과 달라지는 부분 확인 → 확정 | 모든 분석의 원천 데이터. 입력 즉시 AI 분석이 자동으로 다시 실행됨 |
| **경영 대시보드** | 전원 (열람) | 로그인 후 첫 화면 — 보기만 함 | 이번 달 매출·성장률·위험 점수·최근 알림을 한눈에 확인 |
| **경영 KPI 분석** | 전원 (열람) | 기간을 선택해 추이 차트 확인 | 성장률·영업이익률·원자재 비중·거래처 집중도 등을 그래프로 추적 |
| **AI 경영 분석** | 경영진 (열람+실행) | '분석 실행' 클릭 → 약 30초 대기 | Gemini가 성장 가능성·사업 방향성·위험 요소를 한국어로 분석 — 실제 수치 인용 + 대응 제안. 실패 시 규칙 기반으로 자동 대체(엔진 표시로 구분) |
| **뉴스 · 산업 동향** | 전원 (열람) | 그냥 열람 — 수집은 서버가 자동 | 업종 관련 실제 뉴스가 관련도 순으로 정리됨 |
| **금융 · 경제 지표** | 전원 (열람) | 환율·금리 등 차트 열람 | 외부 경제 환경 추이 확인 — 위험 분석의 근거 데이터 |
| **위험 시뮬레이션** | 경영진 (쓰기) | "환율이 5% 오르면?" 같은 가정치 입력 → 실행 | 손익 변동을 즉시 계산 — 환헤지·계약 조건 결정의 근거 |
| **알림 센터** | 전원 | 자동 생성된 알림 확인·읽음 처리 | 위험 점수 급등·KPI 이상을 놓치지 않음 (빨간 숫자 = 미확인 건수) |
| **의사결정 · 후속 조치** | 대표·임원 (쓰기) | 알림/분석을 보고 진행·보류·반려 결정과 조치 내용 기록 | AI는 제안만 하고 최종 결정은 사람이 수행 — 결정 이력 보관 |
| **월간 경영 보고서** | 관리자 (쓰기) | 수동 생성 또는 매월 초 스케줄러 자동 생성·발송 | 한글 PDF 보고서 생성 → 등록된 이메일로 자동 발송 |
| **기업 설정** | 대표·관리자 | 회사 정보 수정 / **외부 AI 사용 승인**(켜야 Gemini 분석 동작) / 직원 초대·권한 부여 | AI 승인 전에는 규칙 기반 분석만 동작. 초대 시 이메일 발송 |
| **감사 추적 로그** | 관리자 (열람) | 필터로 조회 | 누가 언제 입력·수정·발송했는지 전부 추적 |
| **운영 상태** | 개발·운영 담당 | 가끔 점검 | 서버·DB·수집기·발송 큐 상태 확인하는 기술용 화면 |

### 한 달 이용 흐름

```
1. 매월 초: 담당자가 지난달 실적 입력/업로드 (내부 데이터 관리)
        ↓ 자동
2. KPI 재계산 → 위험 점수 갱신 → 이상 시 알림 생성 → AI 분석 자동 실행
        ↓
3. 경영진: 대시보드·AI 분석 검토 → 필요하면 시뮬레이션 → 의사결정 기록
        ↓ 자동
4. 월간 PDF 보고서 생성 → 이메일 자동 발송
```

사용자가 직접 하는 일은 **① 월별 실적 입력 ② AI 분석 결과 읽기 ③ 의사결정 기록** —
이 3가지뿐이며, 수집·계산·분석·발송은 전부 자동입니다.

## 기술 스택

- **Frontend**: React 18 + Vite + Tailwind CSS v4 + Recharts + React Router
- **Backend**: Python FastAPI + SQLAlchemy + Pydantic + SQLite
- **데이터 처리**: Pandas (Excel/CSV 업로드), fpdf2 (한글 PDF 보고서)

## 실행 방법 (다중 PC 구조)

소스는 USB에 보관하고, 가상환경·node_modules 등은 **각 PC 로컬 작업공간**에 설치됩니다.

```powershell
# 1) 최초 1회 — USB 소스를 로컬 작업공간(C:\dayribbon-build)으로 동기화 후
#    가상환경·node_modules 설치
.\setup.ps1

# 2) 실행 (로컬 작업공간에서 백엔드+프론트엔드 동시)
.\start.ps1

# 3) USB의 최신 소스를 로컬에 반영하고 싶을 때
.\scripts\sync-local.ps1
```

- 로컬 작업공간 위치: `DAYRIBBON_LOCAL` 환경변수 (기본 `C:\dayribbon-build`, Linux/macOS `~/dayribbon-local`)
- `.env`·API 키는 USB에만 보관되고 로컬로 복제되지 않습니다 (`scripts\check-secrets.ps1`로 Git 추적 여부 검사 가능)
- 모든 스크립트는 자기 위치 기준 경로 — USB 드라이브 문자(E:/F:)가 바뀌어도 동작

Linux/macOS:

```bash
chmod +x setup.sh start.sh stop.sh scripts/*.sh
./setup.sh
./start.sh
```

포트가 사용 중이면 자동으로 다음 사용 가능한 포트를 선택합니다.
실행 후 출력되는 주소로 접속하세요.

## 스크립트 설명

`setup`/`start`/`stop`이 각각 `.ps1`(Windows PowerShell용)과 `.sh`(Linux/macOS bash용)
두 개씩 있는 이유는 **같은 기능을 운영체제별로 제공**하기 때문입니다.

| 파일 | 하는 일 |
|---|---|
| `setup` | 최초 1회 설치 — USB 소스를 로컬 작업공간으로 동기화 → Python 가상환경 생성 + 라이브러리 설치 → 프론트엔드 `npm install` |
| `start` | 실행 — 로컬 작업공간에서 백엔드(FastAPI)와 프론트엔드(Vite)를 함께 실행. 사용 중인 포트를 피해 자동 선택 후 접속 주소 출력 |
| `stop` | 종료 — `start`가 기록해둔 프로세스 ID를 읽어 두 서버를 종료 |

Windows면 `.ps1`, Mac/Linux면 `.sh`를 실행하면 됩니다.

보조 스크립트(`scripts/`):

| 파일 | 하는 일 |
|---|---|
| `sync-local` | USB 소스 → 로컬 작업공간 미러링 (`.env`·인증서는 복제 제외) |
| `check-secrets` | `.env`·인증서·키 파일이 Git에 추적되고 있는지 검사 |

## 접속 주소 (기본값)

| 항목 | 주소 |
|---|---|
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |

## 데모 로그인

비밀번호는 모두 `demo1234` 입니다.

| 권한 | 이메일 | 설명 |
|---|---|---|
| OWNER | owner@dayribbon.demo | 기업 대표 — 전체 권한 |
| ADMIN | admin@dayribbon.demo | 관리자 — 분석 검토·의사결정 권한 |
| MEMBER | member@dayribbon.demo | 실무 — 데이터 등록·수정 권한 |
| VIEWER | viewer@dayribbon.demo | 읽기 전용 — 외부 감사 역할 (수정 API 403 차단) |

## 데모 데이터

- 가상 기업: **(데모) 한빛세미텍** — 반도체 부품 제조업
- 최근 24개월 매출/영업이익/비용, 제품별·거래처별 실적, 원자재 구매
- 환율·금리·주가지수·원자재가 24개월 시계열
- 산업 뉴스 18건 (모두 가상)
- 첫 실행 시 자동 시드 (`SEED_DEMO=1`). DB는 `backend/data/dayribbon.db`

## 데모 이벤트 (알림 센터 메뉴)

테스트용 시장 변동 재현 버튼입니다. 실제 금융 데이터가 아니며,
실행 시 데이터 등록 → 분석 → 위험 판단 → 알림 → 대시보드 갱신이 실제로 수행됩니다.

## 핵심 기능

- 회원가입·온보딩 (기업 등록 → OWNER 부여 → 빈 상태로 시작)
- 기업 워크스페이스 (초대·권한 OWNER/ADMIN/MEMBER/VIEWER·기업별 데이터 격리)
- 통합 경영 대시보드 (KPI·차트·위험 현황)
- 실데이터 수집 — RSS 뉴스(키 불필요)·수출입은행 환율·한국은행 금리(키 필요), 6시간 자동 수집·중복 차단·출처 표기
- 뉴스/산업 동향 (기업 관련성 점수 기반 선별, 실수집 기사는 원문 링크)
- 금융·경제 지표 (기업 영향 설명 포함)
- 내부 데이터 관리 (Excel/CSV 업로드 미리보기 2단계, 검증, 이력)
- AI 경영 분석 (LLM 연동 인터페이스 + 규칙 기반 폴백, 근거·불확실성 명시)
- 위험 영향 시뮬레이션 (환율/금리/원자재/매출 변동)
- 자동 분석·모니터링 (업로드·이벤트·주기적 위험 감지·주간 요약)
- 알림 센터 (위험/뉴스/KPI/분석 완료 — 알림 설정 연동)
- 의사결정·후속 조치 관리 (사람이 최종 결정)
- 월간 경영 보고서 + PDF 다운로드 (한글 지원)
- 감사 추적 로그 (읽기 전용)
- 역할 기반 권한 (백엔드 API 레벨 강제)

## 프로젝트 구조

```
dayribbon/
├── frontend/          # React + Vite SPA
│   └── src/pages/     # 화면별 페이지 (Signup/Onboarding 포함)
├── backend/
│   ├── app/
│   │   ├── routers/   # API 라우터 (기능별 분리, collection 포함)
│   │   ├── services/  # 분석엔진/시뮬레이션/보고서/llm_provider/kpi·risk·collection
│   │   │   └── collectors/  # EXIM·ECOS·RSS·GDELT·FRED·EIA·DART 수집기
│   │   ├── models.py  # SQLAlchemy 모델 (27테이블, TiDB 전환 대비)
│   │   └── seed.py    # 데모 데이터 생성 (SEED_DEMO=1일 때만)
│   ├── alembic/       # DB 마이그레이션
│   ├── tests/         # pytest (94개)
│   └── run.py
├── scripts/           # sync-local(동기화)·check-secrets(민감정보 검사)
├── sample-data/       # 업로드 테스트용 CSV
├── docs/              # 설계·전환 계획·기획서 PDF
├── 작업일지.md         # 기능별 목적·방식·사용법 기록
├── setup.ps1 / start.ps1 / stop.ps1
├── setup.sh / start.sh / stop.sh
└── .env.example
```

## 환경 변수

`.env.example` 참고. 주요 항목: `DATABASE_URL`, `SECRET_KEY`, `SEED_DEMO`,
`AUTO_ANALYSIS_INTERVAL_SEC`, `CORS_ORIGINS`, `VITE_BACKEND_URL`.

## 현재 상태·제한 사항

- LLM 분석은 `LLM_API_KEY`/`LLM_BASE_URL` 설정 시 활성 — 미설정·실패 시 규칙 기반 엔진으로 자동 폴백 (화면에 근거 명시)
- 뉴스는 RSS로 실제 수집됩니다(키 불필요). 환율·금리는 `EXIM_API_KEY`/`ECOS_API_KEY` 설정 시 실수집, 미설정 시 해당 수집기 비활성
- TiDB/MySQL 연결 모듈·마이그레이션 완비 — 실제 접속 정보(`DATABASE_URL`·`DB_SSL_CA`)는 외부 설정 대기
- 이메일/카카오 알림은 발송 모듈 미연동 (토큰 구조만 구현)
- PDF 재무제표 OCR 및 ERP 연동은 미구현입니다
- 데모 계정·데모 데이터는 `SEED_DEMO=1`(dev 기본)일 때만 생성, production에서는 자동 차단
