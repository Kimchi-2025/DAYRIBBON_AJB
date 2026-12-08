# AI 경영전략 회의실 MVP API

기존 Bearer 인증을 사용한다. 모든 조회는 현재 활성 기업의 Membership을 확인한다. 생성·전송은 OWNER/ADMIN/MEMBER만 가능하며 VIEWER는 조회만 가능하다. 같은 기업 구성원끼리 회의를 공유한다.

| 요청 | 입력 | 응답 |
| --- | --- | --- |
| `POST /api/strategy-meetings` | JSON `{ "analysis_result_id": null, "strategy_id": null }` | 201 회의 상세 |
| `GET /api/strategy-meetings?limit=30&offset=0` | limit 1~100, offset 0 이상 | `{items: [...], total}` |
| `GET /api/strategy-meetings/{id}` | 회의 ID | 200 회의 상세 및 전체 메시지 |
| `POST /api/strategy-meetings/{id}/messages` | JSON `{ "content": "분할 구매의 비용과 위험을 비교해주세요" }` | 200 갱신된 회의 상세 |

회의 생성 시 분석 ID 생략은 로그인 기업의 최신 유효 `strategy` 분석(저장된 analysis와 report_schema_version 존재)을 선택한다. 전략 ID 생략은 종합 상담이다. 생성 시 선택한 분석·전략은 회의에 고정된다. 다른 전략이나 최신 분석으로 논의하려면 새 회의를 생성한다. 전략 목록과 주요 이슈는 상세 응답에 포함된다.

상세 응답 필드: `id`, `analysis_result_id`, `strategy_id`, `created_at`, `created_by`, `generating`, `as_of`, `financial_period`, `strategies`, `key_issues`, `selected_strategy`, `messages`.

메시지: `id`, `role`(user/assistant), `content`, `status`(pending/complete/partial/failed), `created_by`, `created_at`, `metadata`. AI metadata는 실제 모델, reasoning_effort, 사용량, finish_reason, response_ms를 담는다. 실패한 사용자 질문은 failed로 보존하며 이후 LLM 대화 이력에서 제외한다. 잘린 AI 응답은 partial로 표시하고 정상 응답 이력으로 보내지 않는다. 실패 후 UI는 GET으로 기록을 재조회하고 오류를 표시해야 한다. 자동 재전송하지 않는다.

전송 요청만 기존 Provider의 Chat Completions를 1회 호출한다. model=`gpt-6.2-sol`, reasoning_effort=`medium`, max_completion_tokens=`4096`, timeout=300초. 공통 Provider의 기본 모델은 변경하지 않는다. 기업 외부 AI 허용 및 기존 월간 토큰 예산을 확인한다. 기록 조회·회의 생성은 LLM을 호출하지 않는다.

Context는 저장 분석의 경영진 요약·주요 이슈와 선택 전략·관련 이슈, 당시 기업별 불변 스냅샷의 정확한 근거 ID로 연결된 자료를 포함한다. 종합 상담에서는 저장 전략 목록도 제공한다. 최신 ERP/Finance를 재조회하지 않는다. 큰 근거 목록은 원본 순서 12건과 제외 건수를 제공하며 수치를 보간·재계산하지 않는다. 전체 입력 160,000자 초과 시 413으로 중단한다. 과거 스냅샷이 없으면 미저장을 명시한다. 사용자 조건은 가정으로 다룬다.

오류: 401 인증 없음, 403 기업 소속/쓰기/외부 AI 권한 없음, 404 다른 기업 또는 유효 분석·회의 없음, 409 생성 중 또는 잘못된 스냅샷 참조, 413 입력 Context 과다, 422 잘못된 전략/빈 질문/8,000자 초과, 429 월간 예산 초과, 503 LLM 설정 없음, 502 AI 응답 실패. 오류 메시지에는 키나 Provider 응답 전문을 노출하지 않는다.

저장 테이블은 `strategy_meetings`, `strategy_messages`이며 기존 SQLite 엔진과 개발 환경 `Base.metadata.create_all`로 생성한다. 백엔드 재시작이 필요하다. 실행 중 프로세스가 비정상 종료되면 pending 기록과 busy 상태가 남을 수 있으므로, 운영 복구·중단 API는 후속 보완 대상이다. 위험 시뮬레이션은 이번에 구현하지 않았으며 저장된 analysis_result_id와 strategy_id를 후속 연동에 사용할 수 있다.
