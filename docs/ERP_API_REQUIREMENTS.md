# dayribbon — 외부 ERP API 데이터 요구사항 (ERP 측 전달용)

작성일: 2026-12-17 · 작성 근거: `backend/app/services/erp_analysis_contract.py`의 지표별 분석 계약
용도: ERP 측 partial/unsupported 데이터셋 보완 작업과의 계약 정합성 관리. ERP 프로젝트는 직접 수정하지 않으며, 상호 확인 후 계약을 확정한다.

## 1. 현재 계약 상태 (기업 180005 실측)

| 상태 | 데이터셋 |
|---|---|
| available (5) | products, customers, suppliers, inventory_movements, receivables |
| partial (9) | orders, order_lines, deliveries, materials, inventory, purchase_orders, receipts, payables, cash_flow_events |
| unsupported (18) | bom, inventory_opening, cash_accounts, scheduled_obligations, loan_contracts, debt_schedules, 생산·품질 계열 6종, 기타 |

## 2. partial 데이터셋의 현재 근사 매핑과 필요한 보완

| 데이터셋 | 현재 note(ERP 측 명시) | dayribbon 필요 사항 |
|---|---|---|
| orders | 확정일=issue_date 근사 | `confirmation_date`(확정일)의 정확한 의미 확정. 확정 주문만 매출 집계에 쓰이므로 확정/계획/취소 상태 구분(`status`, `confirmed`)이 실제와 다르면 매출이 왜곡됨 |
| order_lines | remaining_qty=ordered_qty (출고 추적 없음) | 라인별 실제 `remaining_qty`(미납 잔량). 수주 잔량·납품 예정액 계산의 핵심 — 출고분이 차감되지 않으면 잔량이 항상 과대 계상됨 |
| deliveries | 라인별 배송 없음, 주문 단위만 | 라인 단위 배송 또는 최소 주문 단위 `shipped_at` 확정 — 매출 인식 기준일 계약 필요 |
| payables | remaining_amount=total_amount(미지급 가정, 상한 추정) | 실제 지급액 차감된 `remaining_amount`. 부분 지급 추적이 없으면 채무가 항상 상한으로 과대 표시됨 |
| cash_flow_events | 실제 수금·비용만 부분 제공 | 예정(미발생) 현금 이벤트 포함 여부와 `source_type` 분류 체계(receivable/payable/obligation 등) 확정. `aggregation_key` 중복 없는 집계 키 필수 |

## 3. unsupported 데이터셋의 필수 필드 (활성화 시 필요 계약)

| 데이터셋 | 필수 필드 | 자료형 | 업무 의미 | 필요 이유 |
|---|---|---|---|---|
| cash_accounts | account_id, currency, available_balance | 문자열/통화코드/숫자 | 계좌별 기준일 가용 잔액 | 현금 전망의 출발 잔액 — 없으면 91일 일별 잔액 계산 불가 |
| bom | product_id, material_id, qty_per | 문자열/문자열/숫자 | 제품 단위당 자재 소요량 | 재고 커버리지·부족 예상일 계산의 수요 기준 |
| inventory_opening | material_id, as_of, qty | 문자열/날짜/숫자 | 스냅샷 기준일 기초 재고 | inventory_movements만으로는 기초 잔량을 알 수 없음 |
| loan_contracts | loan_id, lender, currency, outstanding_principal, annual_rate_pct, rate_type, maturity_date | 혼합 | 대출 계약 조건 | 유동성 분석의 부채 구조·이자 부담 |
| debt_schedules | loan_id, due_date, principal_due, interest_due, currency | 혼합 | 대출별 상환 일정 | 현금 전망의 확정 유출·만기 집중 위험 |
| scheduled_obligations | due_date, amount_krw, obligation_type | 혼합 | 세금·보험료 등 확정 지출 예정 | 기본 전망 시나리오의 필수 유출 |

## 4. 공통 계약 요청 사항

- 날짜는 ISO 8601(`YYYY-MM-DD`), 통화는 ISO 4217 코드로 통일
- 금액 필드는 null과 0을 구분 — 미확정은 null, 실제 0은 0
- `generated_data` 표기 유지 — 시연용 생성 데이터와 실데이터 구분 필수
- 스냅샷 기준일(`as_of_date`)보다 과거 기준일 분석은 재구성 불가 — 날짜 정합성 검증에 사용
- 부분 지원 시 note에 근사 매핑의 의미를 현행처럼 명시 유지

## 5. 확정 절차

1. ERP 측 보완 후 capabilities 상태가 available로 변경되어도, dayribbon은 실제 행의 필수 필드 존재를 검증한 후에만 지표를 활성화한다(상태값만 신뢰하지 않음).
2. 필드명·의미가 위 표와 다르게 확정되면 `erp_analysis_contract.py`의 계약을 먼저 갱신하고 회귀 테스트를 통과한 후 반영한다.
3. 최종 통합 검증은 양쪽 작업 완료 확인 후 수행한다.
