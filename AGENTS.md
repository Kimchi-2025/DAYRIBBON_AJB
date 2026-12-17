# dayribbon — 개발 에이전트 지침

이 프로젝트는 AI 기반 중소기업형 맞춤형 BI 시스템 **dayribbon 정식 서비스** 코드베이스입니다.
원본 데모(`..\dayribbon-bi-demo`)는 보존 대상이며 수정하지 않습니다.

## 소통
- 모든 작업 보고·주석·커밋 메시지 설명은 한국어로 작성합니다.
- 기술 용어·파일명·코드는 원문 유지.

## 프로젝트 구조
- `backend/` — FastAPI + SQLAlchemy (SQLite, 정식 전환 시 TiDB/MySQL 대비 ORM 분리)
  - `app/models.py` — 전체 테이블 (27개)
  - `app/routers/` — 기능별 API 라우터
  - `app/services/` — 분석엔진(규칙 기반)·시뮬레이션·보고서 PDF
  - `app/seed.py` — 데모 데이터 생성기
  - `tests/` — pytest API 테스트
- `frontend/` — React 18 + Vite + Tailwind v4 + Recharts
  - `src/api.js` — 단일 API 클라이언트 (토큰은 localStorage)
  - `src/auth.jsx` — 인증 컨텍스트
  - `src/pages/` — 화면 13개
  - `src/components/` — Layout, ui (공통 컴포넌트, ErrorBoundary 포함)
- `docs/` — 설계·전환 계획·개발 진행 문서
- `sample-data/` — 업로드 테스트용 CSV

## 개발 원칙
1. 기존 완료 기능을 임의로 변경·삭제하지 않습니다.
2. 정식 전환은 `docs/PRODUCTION_PLAN_A.md`의 단계 A~E를 따릅니다
   (데모 20단계 계획 `DEVELOPMENT_PLAN.md`는 완료된 이력).
3. 완료/미완료 상태는 `docs/DEVELOPMENT_PROGRESS.md`에 즉시 갱신합니다.
4. 데모 데이터와 실제 데이터를 명확히 구분합니다(화면·문서에 표기).
5. AI/LLM이 실제 동작하지 않으면 "규칙 기반 분석"이라고 명시합니다.
6. 최종 의사결정은 항상 사람이 수행합니다(AI는 제안만).
7. 새 설정·기능은 `.env.example`에 문서화합니다.
8. 비밀번호·키·토큰 원문을 코드·로그에 남기지 않습니다.
9. 기존 다른 프로젝트(ERP 등)와 연동하거나 수정하지 않습니다.
10. GitHub 푸시·외부 배포는 지시 없이 수행하지 않습니다.
11. 다중 PC 개발: USB에는 소스코드·git·문서·`.env` 등 인증 파일만 보관하고, 가상환경·node_modules·빌드 산출물은 각 PC에서 관리합니다. `.env` 및 인증서(`*.pem`, `*.key`, `secrets/`)는 절대 Git에 커밋하지 않습니다.
11. 신규 기업에는 데모 데이터를 생성하지 않습니다.

## 실행/테스트 명령어
```powershell
# E: 드라이브 공간 부족으로 venv는 C:\venvs\dayribbon 에 설치됨
# 백엔드 테스트
C:/venvs/dayribbon/Scripts/python.exe -m pytest backend/tests -v
# DB 마이그레이션 (backend/ 기준)
C:/venvs/dayribbon/Scripts/python.exe -m alembic upgrade head
C:/venvs/dayribbon/Scripts/python.exe -m alembic downgrade base
# 프론트엔드 빌드 검증 — E: 공간 부족 시 C:\dayribbon-build 작업공간 사용
cd frontend && npx vite build
# 운영 환경: APP_ENV=production + DATABASE_URL(mysql+pymysql) 필수
```

## 주의 사항
- `demo_events` 라우터는 `DEMO_EVENTS_ENABLED=1`일 때만 등록됨 — production 자동 차단.
- APP_ENV=production에서 DATABASE_URL 미설정/sqlite 지정 시 시작 거부(RuntimeError).
- `users.email` 같은 컬럼명 한글 별칭은 업로드 검증에서 지원됨.
- 보고서 PDF는 한글 폰트(맑은고딕 등)가 있어야 출력됨.
- 초대·비밀번호 재설정 토큰은 해시 저장, 이메일 발송 모듈 미연동 시 응답에 포함(연동 시 제거).

## 브랜치·push 규칙
- GitHub `tjdrms8353-spec/final-project` 브랜치 용도:
  - `final-pj` — 개인 작업 브랜치 (개발 push 대상)
  - `develop` — 팀 공유·머지 브랜치 (개발 push 대상)
  - `main` — 최종 배포용. 승인 없이 push하지 않음
- 코드 push는 `main:develop` + `main:final-pj`로만 수행한다.
- Render 배포는 Blueprint가 브랜치를 감시 — main 변경 시 자동 재배포됨을 유의.

## Git 협업 규칙 (팀 공동 작업 — 모든 개발 도구 공통 적용)

1. 모든 개발 작업 시작 전 `git fetch origin`을 실행하고 팀원 신규 커밋을 확인한다.
2. Commit·Push 전에 원격 브랜치 최신 상태를 다시 확인한다.
3. 팀원 커밋이 존재하면 안전한 병합(`git merge`)을 수행한다 — 양쪽 기능을 모두 보존한다.
4. 충돌 발생 시 양쪽 변경을 모두 살리는 방향으로 해결하고, 안전하게 해결할 수 없는 충돌은 작업을 중단하고 보고한다.
5. Push는 전체 테스트와 프론트엔드 빌드가 통과한 후에만 수행한다.
6. Force Push(`--force`·`--force-with-lease` 포함)를 금지한다.
7. 팀원 커밋을 삭제·되돌리지 않는다.
8. Git 이력을 임의로 재작성하지 않는다(rebase·amend·reset으로 공유 이력 변경 금지).
9. `main` 반영 및 운영 배포는 별도 승인 없이 수행하지 않는다.

## 기능 담당 분배 (2026-12-01 기준)

- 본인(송성근) 담당: Gemini LLM 연동, Resend 이메일 발송
- 다른 팀원 담당: GDELT·ECOS·FRED·관세청·KOSIS 수집기, 내부 데이터 관리(업로드·검증)
- 다른 팀원 담당 기능은 중복 개발하지 않는다. 연동이 필요하면 해당 담당자와 협의한다.

## 제출용 산출물 및 개발 진행일지 자동 갱신 규칙 (2026-12-08 추가)

프로젝트 개발을 진행할 때는 기존 개발 문서와 함께 `..\docs\산출물` 및 `..\docs\진행일지`의 작성본도 최신 상태로 갱신한다. 원본 양식은 항상 보존한다.

1. 개발 작업 착수 시 현재 날짜와 작업 목표를 기록한다.
2. 개발 작업 완료 시 실제 수행 내용을 진행일지 작성본에 반영한다.
3. 발생한 오류와 해결 방법을 진행일지 작성본에 기록한다.
4. 실제 테스트 결과를 진행일지와 관련 산출물 작성본에 반영한다.
5. 신규 기능 구현 시 기능 구현 목록과 관련 산출물 작성본을 갱신한다.
6. API, DB 및 화면 구조가 변경되면 관련 산출물 작성본 내용을 갱신한다.
7. 개발 단계 완료 시 WBS와 프로젝트 진행 상태를 갱신한다.
8. 실제 배포 완료 시 배포 관련 산출물 작성본을 갱신한다.
9. 원본 양식 파일을 삭제하거나 덮어쓰지 않는다.
10. 기존 작성본을 최신 상태로 관리하고 불필요한 중복 문서를 만들지 않는다.
11. 실제 수행하지 않은 작업을 완료로 기록하지 않는다.
12. 정확하지 않은 날짜, 작업 시간, 테스트 수치 및 개발 성과를 임의로 생성하지 않는다.
13. 개발 중단 또는 세션 종료 시 실제 완료한 범위까지 진행일지에 기록한다.
14. 제출용 문서를 변경하기 전에 기존 작성본을 보호할 수 있는 방법(백업 또는 생성 스크립트 유지)을 적용한다.
15. 사용자 제출 전에는 오탈자, 수치, 날짜, 표 구조, 완료/예정 구분을 최종 검증한다.

## EC2 배포 정보 (dayribbon.duckdns.org)

- SSH 접속: `ssh -i C:/Users/pc06-00/Downloads/dayribbon.pem ubuntu@dayribbon.duckdns.org`
  (다른 pem 키들은 이 서버와 무관 — onfit-key·zibai-ec2-key는 다른 프로젝트용)
- 배치 구조: `/opt/dayribbon/backend`(uvicorn, systemd `dayribbon.service`) + `/opt/dayribbon/dist`(nginx 정적 서빙, `/api` 프록시)
- 수동 배포 절차: backend를 tar→scp→서버 rsync(`.env`·`.venv` 제외), frontend는 `C:\dayribbon-build`에서 `npx vite build` 후 dist를 같은 방식으로 rsync, `sudo systemctl restart dayribbon.service`로 재시작
- 자동 배포 없음 — main 변경 시 수동 반영 필요. DB 마이그레이션은 서버에서 `alembic upgrade head`로 확인
