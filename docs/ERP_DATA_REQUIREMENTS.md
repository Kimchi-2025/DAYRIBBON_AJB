# 실제 ERP 연동 데이터 요구사항

기준은 2026-12-10 Final-project `final_AJB`의 현재 코드와 [ERP v4 매니페스트](../demo_data/hanbit_semiconductor/v4/manifest.json)다. 실제 ERP 구현과 인증 규격은 이 조사 범위에 포함되지 않는다. 아래 인터페이스는 기존 분석 코드가 기대하는 입력 형태다.

## 1. 범위 및 공급 우선순위

- 물리 파일은 데이터 JSON 6개와 매니페스트 1개다. Provider 영역은 6개, 레코드 집합은 32종이다. `finance.json`은 두 영역에 걸쳐 있고 `foreign_exposure.json`은 그중 대출·채권·채무 영역에 속한다.
- 시연 기준일은 2026-12-02, 과거 관측 범위는 2026-06-01~11-30, 전망 입력 범위는 2026-12-02~2027-03-03이다. 이 날짜는 패키지의 값이며 실제 ERP 상수가 아니다.
- **P0**는 현재 핵심 ERP 지표를 재현하기 위한 입력이다. **P1**은 품질·손익 보완·근거 표시 등 추가 정확도에 필요하다. **P2**는 데모 원천 조회나 향후 확장용이며 현재 핵심 계산을 위해 독립 데이터셋으로 공급할 필요가 없다.
- 재고 분석은 재고·자재·BOM·발주·입고·소요량·생산계획·주문행·주문 집합을 모두 요구한다. 구매는 발주·입고·공급사·자재·재고를 요구한다. 생산은 실적·설비·계획을 요구한다. 한 집합을 빼면 그 분석은 미확보가 될 수 있다. 현 요약은 레코드가 있는 집합만 묶으므로, 빈 배열과 미지원 집합을 같은 상태로 처리할 수 있다. 실제 연동 설계에서는 조회 성공 0건과 원천 미지원의 구분 필요성을 검토한다.
- ID 후보는 JSON과 계산의 조회 키에서 확인한 것이다. DB 유일성 제약이나 실제 ERP의 복합키에 대한 확인은 별도로 필요하다.

## 2. 기능별 원천과 대체 가능 여부

| 기능 | 현재 원천·핵심 필드 | ERP 미지원 시 |
|---|---|---|
| 내부 재무·수익성·KPI | 내부 `FinancialMonthly`: 기업·월, 매출·영업이익·순이익·원자재비·인건비·기타비용·자산·부채·유동자산·유동부채. `ProductMonthly`: 제품명·매출·원가. `CustomerMonthly`: 고객명·매출. 완료 월만 사용하며 고객 집중도는 월별 고객 합계와 내부 월 매출 대사 후 계산한다. | 내부 DB 유지. ERP 순이익 보완이 없으면 내부 순이익을 그대로 쓰거나 미확보 표시. |
| 매출·수주·납기 | 주문 헤더의 확정 상태·일자·고객·통화·계약금액, 주문행의 잔량·단가·제품, 납품 수량·납품일. ERP 납품액은 계약단가 기준이며 내부 회계 매출과 별개다. | ERP 수주·납기·잔량 지표 미확보. 내부 회계 매출은 유지. |
| 13주 현금·현금 시뮬레이션 | 원화 가용 계좌잔액 + 단일 미래 현금 이벤트 원장. 시뮬레이션에서 수취·지급 일정, 투자 분할/보류, 추가 조달을 입력에만 반영한다. 최저 운영현금 목표는 내부 기업 설정이다. | 현금 전망·해당 시뮬레이션 미확보. 내부 월별 손익을 잔액으로 대체하지 않는다. |
| 채권·채무·대출 | 채권/채무의 미결제액·통화·확정 여부·만기·거래처, 대출 계약과 원리금 일정. 재무상 잔액은 선택적 대차 보완의 기준일 스냅샷으로 병기한다. | 원천별 부분 표시 가능. 내부 등록형 대출·외화 일정은 개별 화면의 자료이며 이 ERP 분석의 자동 폴백이 아니다. |
| 구매·입고·재고·BOM | 발주와 입고, 자재·공급사, 현재·예약·안전재고, 제품/자재 BOM과 생산 소요량. ERP 발주금액과 내부 원자재 비용·등록 실적은 다른 지표다. | 구매/재고 분석과 재고 시뮬레이션의 해당 부분 미확보. 입고 분할은 기존 예정 수량 보존, 추가 구매 단가 추정은 동일 단위의 실제 입고 발주가 있을 때만 가능하다. |
| 생산·품질·설비 | 완료 월 생산량과 계획량, 제품·월별 품질 실적, 설비군별 계획/가동/정지 시간, 미래 계획과 연결 주문행. | 품질만 빠지면 달성률은 계산 가능하나 수율·불량률은 미확보. 설비 집합 누락은 현 생산 리포트의 선행 조건에 걸린다. 설비 가동률은 OEE가 아니다. |
| 외화 노출·금리 민감도 | ERP 외화 매출/구매 계약·정산 예정일과 별도 Finance USD/KRW 관측값. 대출 계약 금리 유형·원리금에서 고정금리 민감도 0을 판단한다. | 외화 원천 통화만 표시하거나 미확보. 금리 재산정에 필요한 지표·스프레드·재설정일은 현재 미확보. 외부위험 시뮬레이션은 내부 재무·기업 설정·사용자 가정이 기본이며, ERP 고정금리 계약은 부채 민감도 기본값에 활용한다. |
| 인력·인건비·투자 | 내부 월별 `labor_cost`로 수익성 계산. ERP 부서·근태 배열은 분석 미사용. 투자는 개별 계획 배열 대신 정규화 현금 이벤트를 읽는다. | ERP 조직·근태·독립 투자 배열 생략 가능. 투자 이벤트를 제공하지 않으면 해당 투자 시나리오 입력이 없다. |
| AI 경영 분석·보고서·전략 회의 | 내부 기업 설정·목표·KPI + 경영 요약의 재무·수주·현금·재고·생산·외화·유동성 근거 + Finance 분석 완료 이벤트. AI Context는 현금 일정 등 일부 항목을 요약하고 `manifest.version` 및 스냅샷 기준일을 근거 식별에 쓴다. 보고서와 전략 회의는 저장된 분석 근거·시뮬레이션 결과를 참조한다. | 원천별 미확보·부분 상태를 유지한다. 가짜 수치 보완 금지. AI Context는 현재 데모 매니페스트를 직접 생성·참조하므로 Provider 전환 시 별도 해소 필요. |

## 3. 정합성·출처 선택 규칙

- **확정 주문:** `confirmed is True`이며 확정일이 기준일 이내이고 취소되지 않은 주문만 확정 집계한다. 계획 주문은 `status=planned`로 별도 표시한다. 잔량×단가와 납품수량×단가를 통화별로 합산한다. 실제 ERP는 주문행 귀속과 납품행 중복을 원천에서 보장해야 한다. 현 납기 계산은 약속일과 실제일을 비교하고 배송 상태로 재검증하지 않는다.
- **확정 발주:** 구매 집계는 취소 제외, `planned` 분리, 그 외 상태는 확정 측에 놓는다. 입고 금액 일정은 `confirmed` 발주의 미래 `expected` 입고만 사용한다. 재고 전망은 미래 `expected` 입고를 사용하며 발주의 확정 여부를 다시 거르지 않는다. 실제 연동에서는 계획 발주/입고를 그대로 섞으면 확정 재고 전망을 과대 계산할 수 있다.
- **재고:** 가용=현재−예약, 가용 기준 안전재고 부족=max(0, 안전−가용). 소요량=계획 생산량×1,000개당 BOM 소요량÷1,000, 소요별 예약은 0~소요량이며 품목별 예약 합계는 재고 예약량과 같아야 한다. 전망은 현재고에서 시작해 입고와 소요를 반영하며 예약 전용 제한은 미모델링이다. 안전 보충량은 구매 필요량에 미포함이며 구매 필요량은 양의 포장 수량 배수로 올림한다.
- **ID 경로:** 주문→주문행→납품, 주문행→생산계획→소요량·작업지시, 제품+자재→BOM, 자재→재고·소요·발주, 발주→입고·채무·외화, 주문→채권·외화, 대출→상환 일정, 현금 이벤트 `source_type+source_id`→원천 레코드. 시연에서 주문행/납품/입고/생산계획/소요/채권/대출 일정의 주요 비어 있지 않은 참조를 확인했으며, 채무 8건 중 6건의 발주 참조가 비어 있어 발주가 필수인 것으로 가정하면 안 된다.
- **현금 중복:** 서로 다른 원천 배열을 가산하지 않고 `cash_flow_events`만 계산한다. 모든 이벤트의 `aggregation_key`는 유일·존재해야 한다. confirmed는 채권·채무·대출 원리금, base는 의무 지급, investment는 투자 이벤트를 추가한다. 현재 코드는 이벤트 `confirmed`·`forecast_included`를 실제 필터로 쓰지 않으므로 상태 정규화는 연동 단계에서 확인해야 한다. 이미 발생한 흐름은 기준일 잔액에 포함된 것으로 보며, 이후 91일만 전망한다. 실제 현금흐름 이력/일중 잔액 계산은 없다.
- **채권·채무:** 잔액이 양수인 미결제 건만 에이징한다. `paid/settled/cancelled/closed` 제외, 확정/계획은 `confirmed`로 분리한다. 원리금·법정 의무·외화 노출이 같은 지급을 나타내도 재무 잔액/표시용 일정과 전망 원장을 합산하지 않는다. 외화 전망 보완은 원화 전망 포함 플래그 또는 동일 주문·발주 ID가 이벤트의 source_id에 있으면 건너뛴다. 이 비교는 ID 문자열 대조이므로 청구서 ID만 제공되는 경우 같은 경제 사건을 식별할 매핑이 필요하다.
- **통화·단위:** 주문·발주는 계약 통화별 집계, 현금 기본 전망은 KRW 전용, 외화 민감도만 Finance USD/KRW 관측값으로 참조 환산한다. 헤지 순노출과 다른 통화 환산은 미구현이다. `ea/kg/lot` 등은 레코드 단위를 보존하며 현재 재고·소요·BOM·포장은 동일 단위가 필요하다. 범용 환산 엔진이 없어 ERP 원천에서 변환 단위와 기준을 확정해야 한다.
- **기준일과 결측:** 재고·수주·외화·대출/채권·채무 요약과 현금 전망은 데모 스냅샷과 분석일이 일치할 때 계산한다. 납기 예정은 +30일, 재고·채권·현금 전망은 기준일 이후 +91일, 월별 실적은 완료 월을 기준으로 한다. `null`과 0을 구분한다. 필수 결측·대사 불일치는 미확보·부분·오류로 구분한다. OEE, 불량 원인, 정비 일정, 생산능력 비교, 외화 헤지, 과거 기초재고 기반 회전율은 현재 미구현이다.
- **내부 DB 우선:** 월 손익·제품 수익성·고객 매출과 비율은 내부 DB를 사용한다. ERP 순이익 보완은 내부 순이익 결측, 패키지 기준일 이후, 월·내부 행 ID·매출·영업이익 일치 시에만 내부 영업이익에 비영업수익−이자−세금을 반영한다. 기존 내부 매출·영업이익을 다시 더하지 않는다. 내부 FXSettlement/LoanBalance, ERP 외화/대출은 현재 자동 합산하거나 대체하지 않는다.
- **접근:** 서버가 인증된 활성 사용자, 활성 기업, 해당 기업 멤버십을 확인한다. 데모는 ERP_DEMO_ENABLED, 지정 기업 ID·이름, `include_erp=true`, `allow_generated_data=true`를 모두 요구한다. 이 마지막 플래그와 고정 데모 기업 ID는 생성 데이터 정책이다. 실제 ERP는 회사별 연결과 자격 증명을 서버에서 매핑하고 회사 간 분리를 적용할 필요가 있다.

## 4. Provider 교체 시 유지할 소비자 계약

- 현재 진입점은 `availability(db, user)`, `fetch(area_key, db, user, start_date=None, end_date=None, limit=100, offset=0)`다. `fetch`는 `area_key`, `records`(행의 `dataset_id` 포함), `pagination.{offset,limit,total_filtered}`, `metadata`를 반환한다. 정렬 순서를 안정적으로 유지해야 하며, 경영 분석은 500행 단위로 끝까지 읽고 빈 중간 페이지를 오류로 본다.
- 출처·기간·버전·기업·생성 여부 및 상태를 메타데이터에 유지한다. 집합별 단위·통화·관측 유형, 기준일과 조회일도 구분한다. 패키지 `manifest.as_of_date`와 `version`을 요약·시뮬레이션·AI가 직접 참조하며, 결과 일부는 demo_erp 및 generated_data=True를 하드코딩한다. 교체할 때 실제 ERP 출처와 기준일이 그대로 전달되도록 이 직접 결합을 함께 확인한다.
- 데모의 파일 해시와 고정 기업명 검증은 시연 패키지 무결성 수단이다. 실제 구현에서 REST 경로·토큰·버전 형식·증분 규격은 이 문서로 확정하지 않는다. 데모 날짜 필터는 여러 후보 날짜 중 하나가 범위에 들어오는지 검사하고 날짜 없는 레코드를 보존한다. 실제 ERP 조회 기간 의미를 설계할 때 집합별 기준 날짜를 명시한다.
- 근거 코드: [Provider](../backend/app/services/erp_demo_provider.py), [관리 분석](../backend/app/services/management_analysis.py), [재무](../backend/app/services/management_financial.py), [수주·현금](../backend/app/services/management_calculations.py), [운영](../backend/app/services/management_operations.py), [민감도](../backend/app/services/management_sensitivity.py), [Context](../backend/app/services/analysis_context.py), [AI 근거](../backend/app/services/ai_analysis_context.py), [시뮬레이션](../backend/app/services/simulation_scenarios.py), [KPI](../frontend/src/pages/Kpi.jsx), [내부 작업공간](../backend/app/routers/financial_workspace.py).

## 5. 실제 JSON 스키마와 예시

필드 표기: **필** 계산 또는 조인에 필요(기능별 조건 포함), **선** 표시·선택 집계·AI 근거에 사용, **원** 분석에서 직접 읽지 않는 원천 필드다. 원본 레코드 전체를 그대로 노출하는 보조 응답에서는 **원** 표시인 필드도 전달될 수 있다. **키**는 표의 별도 ID 후보를 참고한다. 각 타입에 붙은 `?`는 실제 시연 데이터에서 키가 누락됐음을 의미하며, `null`은 값이 명시적으로 비어 있는 경우다. 시연 레코드에서 항상 채워진 필드도 실 ERP에서 구조상 필수라는 뜻은 아니다. 아래 예시는 각 배열의 실제 레코드 1건이다.

분류 수량: P0 20종, P1 5종, P2 7종. P0/P1은 계산·검증·표시 근거를 현재 제공하는 25종이다.

### sales.json

#### products · P2

제품 참조 마스터. 계산은 주문행·생산행의 제품 ID와 표시명을 사용한다. 영역 `orders` · 3건 · 단위 unit · 통화 행 단위 또는 해당 없음 · 키 후보 `product_id`.

- **원** `product_id: string`, `product_name: string`, `reference_only: boolean`, `unit: string`
- 시연 지원값 관측: `unit` `"ea"`.

```json
{"product_id": "P01", "product_name": "파워 반도체 패키지", "reference_only": true, "unit": "ea"}
```

#### customers · P2

고객 참조 마스터. ERP 분석은 주문·채권의 고객 ID를 사용하고 내부 매출 집중도는 별도 내부 DB를 사용한다. 영역 `orders` · 5건 · 단위 customer · 통화 행 단위 또는 해당 없음 · 키 후보 `customer_id`.

- **원** `country_code: string`, `customer_id: string`, `customer_name: string`, `reference_only: boolean`

```json
{"country_code": "KR", "customer_id": "C01", "customer_name": "국내 전장부품 A사", "reference_only": true}
```

#### orders · P0

수주 원본. 외화 매출 연결에는 customer_id와 계약금액이 조건부 필수다. 영역 `orders` · 46건 · 단위 KRW 또는 계약 통화 · 통화 행 단위 또는 해당 없음 · 키 후보 `order_id`.

- **필** `confirmation_date: null/YYYY-MM-DD?`, `confirmed: boolean`, `currency: string`, `order_id: string`, `status: string`, `total_amount: integer/null`
- **선** `customer_id: string`, `customer_name: string`, `promised_delivery_date: null/YYYY-MM-DD`
- **원** `amount_krw: integer/null?[KRW]`, `country_code: string?`, `expected_confirmation_date: null/YYYY-MM-DD?`, `fx_rate: null/number?`, `order_date: YYYY-MM-DD`, `payment_terms_days: integer?`, `scenario_status: string`
- 시연 지원값 관측: `confirmed` `false`, `true`; `currency` `"KRW"`, `"USD"`; `scenario_status` `"confirmed_future_demo"`, `"historical_demo"`, `"planned_future_demo"`; `status` `"cancelled"`, `"completed"`, `"confirmed"`, `"partially_delivered"`, `"planned"`, `"quotation"`.

```json
{"confirmation_date": "2026-06-04", "confirmed": true, "country_code": "KR", "currency": "KRW", "customer_id": "C01", "customer_name": "국내 전장부품 A사", "order_date": "2026-06-04", "order_id": "SO-HIST-202606-C01", "payment_terms_days": 45, "promised_delivery_date": "2026-06-24", "scenario_status": "historical_demo", "status": "completed", "total_amount": 3094000000}
```

#### order_lines · P0

수주잔량·제품별 주문액·납품 계약가. line_amount 누락 시 잔량×단가로 대체한다. 영역 `orders` · 69건 · 단위 unit / currency · 통화 행 단위 또는 해당 없음 · 키 후보 `order_line_id`.

- **필** `currency: string`, `order_id: string`, `order_line_id: string`, `product_id: string`, `remaining_qty: integer`, `unit_price: integer`
- **선** `line_amount: integer`, `product_name: string`, `unit: string`
- **원** `amount_krw: integer/null?[KRW]`, `delivered_qty: integer`, `fx_rate: null/number?`, `ordered_qty: integer`, `scenario_status: string?`
- 시연 지원값 관측: `currency` `"KRW"`, `"USD"`; `scenario_status` `"confirmed_future_demo"`, `"planned_future_demo"`; `unit` `"ea"`.

```json
{"currency": "KRW", "delivered_qty": 7735, "line_amount": 3094000000, "order_id": "SO-HIST-202606-C01", "order_line_id": "SO-HIST-202606-C01-L01", "ordered_qty": 7735, "product_id": "P01", "product_name": "파워 반도체 패키지", "remaining_qty": 0, "unit": "ea", "unit_price": 400000}
```

#### deliveries · P0

납품 실적. 납기율은 납품 행 단위이며 status는 현재 필터에서 읽지 않는다. 영역 `orders` · 30건 · 단위 unit · 통화 행 단위 또는 해당 없음 · 키 후보 `delivery_id`.

- **필** `delivered_qty: integer`, `delivery_date: YYYY-MM-DD`, `order_id: string`, `order_line_id: string`
- **원** `delivery_id: string`, `status: string`
- 시연 지원값 관측: `status` `"delivered_demo"`.

```json
{"delivered_qty": 7735, "delivery_date": "2026-06-24", "delivery_id": "DLV-SO-HIST-202606-C01", "order_id": "SO-HIST-202606-C01", "order_line_id": "SO-HIST-202606-C01-L01", "status": "delivered_demo"}
```

### procurement.json

#### suppliers · P0

구매 계산에서 데이터셋 존재를 요구한다. 명칭이 없으면 공급사 ID를 참조할 수 있다. 영역 `purchasing_inventory_bom` · 4건 · 단위 supplier · 통화 행 단위 또는 해당 없음 · 키 후보 `supplier_id`.

- **필** `supplier_id: string`
- **선** `supplier_name: string`
- **원** `country: string`, `demo_only: boolean`

```json
{"country": "KR", "demo_only": true, "supplier_id": "S01", "supplier_name": "시연 공급사 실리콘 웨이퍼"}
```

#### materials · P0

자재·구매 포장 단위. 원가·환산 메모는 직접 계산하지 않는다. 영역 `purchasing_inventory_bom` · 3건 · 단위 unit · 통화 행 단위 또는 해당 없음 · 키 후보 `material_id`.

- **필** `material_id: string`, `purchase_pack_size: integer`, `purchase_pack_unit: string`
- **선** `material_name: string`, `supplier_id: string`, `supplier_lead_days: integer`
- **원** `assumption_note: string`, `consumption_unit: string`, `demo_standard_unit_cost_krw: integer[KRW]`, `unit: string`, `unit_conversion_note: string`
- 시연 지원값 관측: `consumption_unit` `"kg"`, `"lot"`; `purchase_pack_unit` `"kg"`, `"lot"`; `unit` `"kg"`, `"lot"`.

```json
{"assumption_note": "시연용 단위·단가이며 실공정 원가 아님.", "consumption_unit": "lot", "demo_standard_unit_cost_krw": 30000000, "material_id": "M01", "material_name": "실리콘 웨이퍼", "purchase_pack_size": 1, "purchase_pack_unit": "lot", "supplier_id": "S01", "supplier_lead_days": 42, "unit": "lot", "unit_conversion_note": "시연 가정: 소비량은 소수 허용, 발주 시 1 lot 또는 1 kg 단위로 올림"}
```

#### inventory · P0

기준일 재고. 평가단가가 빠지면 재고자산 금액만 미확보 처리한다. 영역 `purchasing_inventory_bom` · 3건 · 단위 material unit · 통화 행 단위 또는 해당 없음 · 키 후보 `material_id + as_of`.

- **필** `as_of: YYYY-MM-DD`, `available_qty: integer`, `material_id: string`, `on_hand_qty: integer`, `reserved_qty: integer`, `safety_stock_qty: integer`, `unit: string`
- **선** `valuation_unit_cost_krw: integer[KRW]`
- **원** `current_shortage_qty: integer`, `material_name: string`, `reorder_lead_days: integer`
- 시연 지원값 관측: `unit` `"kg"`, `"lot"`.

```json
{"as_of": "2026-12-02", "available_qty": 4, "current_shortage_qty": 2, "material_id": "M01", "material_name": "실리콘 웨이퍼", "on_hand_qty": 18, "reorder_lead_days": 42, "reserved_qty": 14, "safety_stock_qty": 6, "unit": "lot", "valuation_unit_cost_krw": 30000000}
```

#### bom · P0

제품 1,000개당 자재량. 유효일·버전 선택은 현재 미구현이다. 영역 `purchasing_inventory_bom` · 9건 · 단위 material unit / 1,000 products · 통화 행 단위 또는 해당 없음 · 키 후보 `bom_id / product_id + material_id`.

- **필** `material_id: string`, `material_unit: string`, `product_id: string`, `usage_per_1000_products: number`
- **원** `assumption_note: string`, `bom_id: string`, `effective_from: YYYY-MM-DD`, `material_name: string`, `product_name: string`
- 시연 지원값 관측: `material_unit` `"kg"`, `"lot"`.

```json
{"assumption_note": "시연용 환산 BOM. 실제 반도체 제품 공정 사양이 아님.", "bom_id": "BOM-P01-v1", "effective_from": "2026-06-01", "material_id": "M01", "material_name": "실리콘 웨이퍼", "material_unit": "lot", "product_id": "P01", "product_name": "파워 반도체 패키지", "usage_per_1000_products": 0.5}
```

#### purchase_orders · P0

구매 집계 금액·단가는 집계별 조건부 필수이며 외화 원천 ID 검증에도 사용한다. 영역 `purchasing_inventory_bom` · 21건 · 단위 KRW / contract currency · 통화 행 단위 또는 해당 없음 · 키 후보 `purchase_order_id`.

- **필** `currency: string`, `material_id: string`, `order_date: YYYY-MM-DD`, `ordered_qty: integer`, `purchase_order_id: string`, `status: string`, `unit: string`
- **선** `amount_contract_currency: integer?`, `amount_krw: integer/null[KRW]`, `expected_receipt_date: YYYY-MM-DD?`, `supplier_id: string`, `unit_price: integer`
- **원** `applied_fx_rate: null?`, `forecast_cash_included: boolean?`, `material_name: string`, `payment_due_date: YYYY-MM-DD?`, `payment_terms: string?`, `scenario_status: string`
- 시연 지원값 관측: `currency` `"KRW"`, `"USD"`; `forecast_cash_included` `false`, `true`; `scenario_status` `"confirmed_future_demo"`, `"historical_demo"`; `status` `"confirmed"`, `"received"`; `unit` `"kg"`, `"lot"`.

```json
{"amount_krw": 750000000, "currency": "KRW", "material_id": "M01", "material_name": "실리콘 웨이퍼", "order_date": "2026-06-04", "ordered_qty": 25, "purchase_order_id": "PO-HIST-202606-M01", "scenario_status": "historical_demo", "status": "received", "supplier_id": "S01", "unit": "lot", "unit_price": 30000000}
```

#### receipts · P0

예정 입고의 예정일·수량과 실제 입고의 입고일·실수량은 각각 조건부 필수다. 영역 `purchasing_inventory_bom` · 21건 · 단위 material unit · 통화 행 단위 또는 해당 없음 · 키 후보 `receipt_id`.

- **필** `material_id: string`, `purchase_order_id: string`, `receipt_id: string`, `status: string`, `unit: string`
- **선** `expected_date: YYYY-MM-DD?`, `expected_qty: integer?`, `received_date: YYYY-MM-DD?`, `received_qty: integer?`
- 시연 지원값 관측: `status` `"expected"`, `"received_demo"`; `unit` `"kg"`, `"lot"`.

```json
{"material_id": "M01", "purchase_order_id": "PO-HIST-202606-M01", "receipt_id": "GRN-PO-HIST-202606-M01", "received_date": "2026-06-18", "received_qty": 25, "status": "received_demo", "unit": "lot"}
```

#### inventory_opening · P1

음수 기초재고 진단에만 사용한다. 없으면 이력을 확인하지 않은 상태다. 영역 `purchasing_inventory_bom` · 3건 · 단위 material unit · 통화 행 단위 또는 해당 없음 · 키 후보 `material_id + as_of`.

- **선** `material_id: string`, `opening_qty: number`
- **원** `as_of: YYYY-MM-DD`, `scenario_status: string`, `unit: string`
- 시연 지원값 관측: `scenario_status` `"historical_demo"`; `unit` `"kg"`, `"lot"`.

```json
{"as_of": "2026-06-01", "material_id": "M01", "opening_qty": -71.20935, "scenario_status": "historical_demo", "unit": "lot"}
```

#### inventory_movements · P2

과거 재고 이동 이력. 현재고 예측의 직접 입력으로 사용하지 않는다. 영역 `purchasing_inventory_bom` · 39건 · 단위 material unit · 통화 행 단위 또는 해당 없음 · 키 후보 `movement_id`.

- **원** `date: YYYY-MM-DD`, `material_id: string`, `movement_id: string`, `movement_type: string`, `quantity: integer/number`, `scenario_status: string`, `source_id: string`, `source_type: string`, `unit: string`
- 시연 지원값 관측: `movement_type` `"opening_balance"`, `"production_consumption"`, `"receipt"`; `scenario_status` `"historical_demo"`; `source_type` `"demo_opening_stock"`, `"production_requirement"`, `"receipt"`; `unit` `"kg"`, `"lot"`.

```json
{"date": "2026-06-01", "material_id": "M03", "movement_id": "IM-OPEN-M03", "movement_type": "opening_balance", "quantity": 1721.346, "scenario_status": "historical_demo", "source_id": "OPEN-M03", "source_type": "demo_opening_stock", "unit": "kg"}
```

#### production_material_requirements · P0

계획별 자재 소요와 예약량. 작업지시 ID는 결과 추적용이다. 영역 `purchasing_inventory_bom` · 117건 · 단위 mixed · 통화 행 단위 또는 해당 없음 · 키 후보 `requirement_id`.

- **필** `material_id: string`, `plan_id: string`, `product_id: string`, `required_qty: number`, `requirement_id: string`, `reserved_qty: number`, `unit: string`, `work_order_id: string`
- **원** `observation_type: string`, `reservation_basis: string`, `scenario_status: string`
- 시연 지원값 관측: `observation_type` `"calculated"`; `scenario_status` `"planned_future_demo"`; `unit` `"kg"`, `"lot"`.

```json
{"material_id": "M01", "observation_type": "calculated", "plan_id": "PLAN-20261207-P01", "product_id": "P01", "required_qty": 1.0, "requirement_id": "REQ-PLAN-20261207-P01-M01", "reservation_basis": "demo_assumption_plan_order", "reserved_qty": 1.0, "scenario_status": "planned_future_demo", "unit": "lot", "work_order_id": "WO-FUT-20261207-P01"}
```

### production.json

#### production_history · P0

완료 월 생산 달성률과 품질 대사. 영역 `production_quality_delivery` · 18건 · 단위 unit · 통화 행 단위 또는 해당 없음 · 키 후보 `production_record_id / period + product_id`.

- **필** `defect_qty: integer`, `good_qty: integer`, `period: YYYY-MM`, `planned_qty: integer`, `produced_qty: integer`, `product_id: string`
- **선** `product_name: string`, `unit: string`
- **원** `production_record_id: string`, `scenario_status: string`, `work_order_id: string`
- 시연 지원값 관측: `scenario_status` `"historical_demo"`; `unit` `"ea"`.

```json
{"defect_qty": 100, "good_qty": 11147, "period": "2026-06", "planned_qty": 12259, "produced_qty": 11247, "product_id": "P01", "product_name": "파워 반도체 패키지", "production_record_id": "PR-2026-06-P01", "scenario_status": "historical_demo", "unit": "ea", "work_order_id": "WO-HIST-202606-P01"}
```

#### production_plans · P0

미래 생산 및 자재 수요. 주문행 연결은 재고 계산에 필요하다. 영역 `production_quality_delivery` · 39건 · 단위 unit · 통화 행 단위 또는 해당 없음 · 키 후보 `plan_id`.

- **필** `linked_order_line_id: string`, `plan_id: string`, `planned_qty: integer`, `product_id: string`, `week_start: YYYY-MM-DD`, `work_order_id: string`
- **선** `planned_completion_date: YYYY-MM-DD`, `product_name: string`, `scenario_status: string`, `unit: string`
- 시연 지원값 관측: `scenario_status` `"planned_future_demo"`; `unit` `"ea"`.

```json
{"linked_order_line_id": "SO-FUT-01-P01", "plan_id": "PLAN-20261207-P01", "planned_completion_date": "2026-12-11", "planned_qty": 2000, "product_id": "P01", "product_name": "파워 반도체 패키지", "scenario_status": "planned_future_demo", "unit": "ea", "week_start": "2026-12-07", "work_order_id": "WO-FUT-20261207-P01"}
```

#### work_orders · P2

독립 작업지시 배열 조회만 지원. 분석은 계획·소요량에 이미 붙은 작업지시 ID를 참조한다. 영역 `production_quality_delivery` · 57건 · 단위 unit · 통화 행 단위 또는 해당 없음 · 키 후보 `work_order_id`.

- **원** `bom_id: string`, `linked_order_line_id: string?`, `order_line_ids: array?`, `period: YYYY-MM?`, `plan_id: string?`, `planned_completion_date: YYYY-MM-DD?`, `planned_qty: integer`, `produced_qty: integer?`, `product_id: string`, `product_name: string?`, `scenario_status: string`, `status: string?`, `week_start: YYYY-MM-DD?`, `work_order_id: string`
- 시연 지원값 관측: `scenario_status` `"historical_demo"`, `"planned_future_demo"`; `status` `"planned"`.

```json
{"bom_id": "BOM-P01-v1", "order_line_ids": ["SO-HIST-202606-C01-L01", "SO-HIST-202606-C04-L01"], "period": "2026-06", "planned_qty": 12259, "produced_qty": 11247, "product_id": "P01", "scenario_status": "historical_demo", "work_order_id": "WO-HIST-202606-P01"}
```

#### quality_records · P1

불량률·수율. 빠지거나 생산과 불일치하면 수율을 미확보 또는 부분 처리한다. 영역 `production_quality_delivery` · 18건 · 단위 unit · 통화 행 단위 또는 해당 없음 · 키 후보 `quality_record_id / period + product_id`.

- **필** `defect_qty: integer`, `good_qty: integer`, `period: YYYY-MM`, `produced_qty: integer`, `product_id: string`
- **선** `rework_qty: integer`, `scrap_qty: integer`
- **원** `quality_record_id: string`, `scenario_status: string`
- 시연 지원값 관측: `scenario_status` `"historical_demo"`.

```json
{"defect_qty": 100, "good_qty": 11147, "period": "2026-06", "produced_qty": 11247, "product_id": "P01", "quality_record_id": "QA-2026-06-P01", "rework_qty": 40, "scenario_status": "historical_demo", "scrap_qty": 60}
```

#### equipment_utilization · P0

설비 가동률. 현 구현은 배열 부재 시 생산 분석 전체를 미확보 처리하므로 P0로 분류했다. 영역 `production_quality_delivery` · 18건 · 단위 hour · 통화 행 단위 또는 해당 없음 · 키 후보 `equipment_record_id / period + equipment_group + product_id`.

- **필** `period: YYYY-MM`, `planned_hours: integer[시간]`, `run_hours: number[시간]`
- **선** `downtime_hours: number[시간]`, `equipment_group: string`
- **원** `equipment_record_id: string`, `product_id: string`, `scenario_status: string`
- 시연 지원값 관측: `scenario_status` `"historical_demo"`.

```json
{"downtime_hours": 30.0, "equipment_group": "시연 생산라인 1", "equipment_record_id": "EQ-2026-06-P01", "period": "2026-06", "planned_hours": 176, "product_id": "P01", "run_hours": 146.0, "scenario_status": "historical_demo"}
```

### finance.json

#### cash_accounts · P0

13주 현금 전망의 시작 잔액. 행 as_of는 보관하지만 계산 함수는 패키지 기준일을 신뢰한다. 영역 `cash_flow` · 1건 · 단위 KRW · 통화 KRW · 키 후보 `account_id + as_of`.

- **필** `available_balance: integer`, `currency: string`
- **원** `account_id: string`, `account_name: string`, `as_of: YYYY-MM-DD`, `book_balance: integer`, `generated_data: boolean`, `restricted_balance: integer`
- 시연 지원값 관측: `currency` `"KRW"`.

```json
{"account_id": "CASH-KRW-001", "account_name": "시연 운영 계좌", "as_of": "2026-12-02", "available_balance": 3200000000, "book_balance": 3200000000, "currency": "KRW", "generated_data": true, "restricted_balance": 0}
```

#### cash_flow_events · P0

단일 전망 이벤트 원장. source_id는 시뮬레이션 옵션 및 외화 중복 억제에 필요하다. 영역 `cash_flow` · 23건 · 단위 KRW · 통화 KRW · 키 후보 `cash_event_id / aggregation_key`.

- **필** `aggregation_key: string`, `amount_krw: integer[KRW]`, `currency: string`, `date: YYYY-MM-DD`, `direction: string`, `source_type: string`
- **선** `source_id: string`
- **원** `amount: integer`, `cash_event_id: string`, `confirmed: boolean`, `forecast_included: boolean`, `note: string`, `scenario_status: string`, `transaction_type: string`
- 시연 지원값 관측: `confirmed` `false`; `currency` `"KRW"`; `direction` `"inflow"`, `"outflow"`; `forecast_included` `true`; `scenario_status` `"scheduled_demo"`; `source_type` `"capex_plan"`, `"debt_schedule"`, `"debt_schedule_interest"`, `"obligation"`, `"payable"`, `"receivable"`; `transaction_type` `"capex_payment"`, `"loan_interest"`, `"loan_principal"`, `"operating_payment"`, `"payroll"`, `"purchase_order_payment"`, `"receivable_collection"`, `"supplier_payment"`.

```json
{"aggregation_key": "CF-AP-D01", "amount": 600000000, "amount_krw": 600000000, "cash_event_id": "CF-AP-D01", "confirmed": false, "currency": "KRW", "date": "2026-12-10", "direction": "outflow", "forecast_included": true, "note": "해당 매입채무 지급 1회 반영", "scenario_status": "scheduled_demo", "source_id": "AP-D01", "source_type": "payable", "transaction_type": "supplier_payment"}
```

#### scheduled_obligations · P1

AI Context 일정 근거. base 전망은 이 배열이 아니라 정규화된 obligation 이벤트를 가산한다. 영역 `cash_flow` · 7건 · 단위 KRW · 통화 KRW · 키 후보 `obligation_id`.

- **선** `amount: integer`, `currency: string`, `due_date: YYYY-MM-DD`, `obligation_type: string`, `scenario_status: string?`, `status: string?`
- **원** `exclude_from_expense_sum: boolean?`, `obligation_id: string`, `overlap_group: string?`
- 시연 지원값 관측: `currency` `"KRW"`; `obligation_type` `"capex"`, `"payroll"`, `"tax_and_operating_cost"`; `scenario_status` `"scheduled_demo"`; `status` `"proposed"`.

```json
{"amount": 1180000000, "currency": "KRW", "due_date": "2026-12-25", "exclude_from_expense_sum": true, "obligation_id": "OB-PAY-01", "obligation_type": "payroll", "overlap_group": "financial_monthly.labor_cost"}
```

#### balance_sheet_supplement · P1

채권·채무 재무상 잔액을 병기한다. 다른 필드는 보조 잔액 객체로 전달되며 내부 재무 비율을 대체하지 않는다. 영역 `cash_flow` · 1건 · 단위 KRW · 통화 KRW · 키 후보 `as_of`.

- **필** `as_of: YYYY-MM-DD`
- **선** `accounts_payable_krw: integer[KRW]`, `accounts_receivable_krw: integer[KRW]`
- **원** `accrued_payroll_krw: integer[KRW]`, `cash_krw: integer[KRW]`, `equity_krw: integer[KRW]`, `fixed_assets_net_krw: integer[KRW]`, `generated_data: boolean`, `inventory_value_krw: integer[KRW]`, `loan_principal_krw: integer[KRW]`, `other_accruals_krw: integer[KRW]`, `total_assets_krw: integer[KRW]`, `total_liabilities_and_equity_krw: integer[KRW]`

```json
{"accounts_payable_krw": 2734000000, "accounts_receivable_krw": 3600000000, "accrued_payroll_krw": 250000000, "as_of": "2026-12-02", "cash_krw": 3200000000, "equity_krw": 14494600000, "fixed_assets_net_krw": 12000000000, "generated_data": true, "inventory_value_krw": 578600000, "loan_principal_krw": 1800000000, "other_accruals_krw": 100000000, "total_assets_krw": 19378600000, "total_liabilities_and_equity_krw": 19378600000}
```

#### income_statement_supplement · P1

내부 순이익이 없고 대사에 성공할 때만 재계산한다. 저장된 net_income_calculated_krw는 그대로 쓰지 않는다. 영역 `cash_flow` · 1건 · 단위 KRW · 통화 KRW · 키 후보 `period + internal_financial_record_id`.

- **필** `income_tax_demo_krw: integer[KRW]`, `interest_expense_demo_krw: integer[KRW]`, `internal_financial_record_id: integer`, `internal_operating_profit_reference_krw: integer[KRW]`, `internal_revenue_reference_krw: integer[KRW]`, `other_nonoperating_income_demo_krw: integer[KRW]`, `period: YYYY-MM`
- **원** `calculation_basis: string`, `exclude_internal_revenue_and_operating_profit_from_reaggregation: boolean`, `generated_data: boolean`, `net_income_calculated_krw: integer[KRW]`, `source_categories: array`

```json
{"calculation_basis": "내부 영업이익 + 비영업수익 - 금융비용 - 법인세", "exclude_internal_revenue_and_operating_profit_from_reaggregation": true, "generated_data": true, "income_tax_demo_krw": 102000000, "interest_expense_demo_krw": 48000000, "internal_financial_record_id": 23, "internal_operating_profit_reference_krw": 599458797, "internal_revenue_reference_krw": 9991019699, "net_income_calculated_krw": 455458797, "other_nonoperating_income_demo_krw": 6000000, "period": "2026-11", "source_categories": ["INTERNAL", "ERP"]}
```

#### loan_contracts · P0

대출 설명과 금리 영향. 일정을 별도 연결하며 최초 원금은 현 계산에서 쓰지 않는다. 영역 `lending_receivables_payables` · 1건 · 단위 KRW · 통화 KRW · 키 후보 `loan_id`.

- **필** `loan_id: string`, `rate_type: string`
- **선** `annual_rate_pct: number[%]`, `currency: string`, `lender: string`, `maturity_date: YYYY-MM-DD`, `outstanding_principal: integer`
- **원** `demo_only: boolean`, `original_principal: integer`
- 시연 지원값 관측: `currency` `"KRW"`; `rate_type` `"fixed_demo"`.

```json
{"annual_rate_pct": 4.2, "currency": "KRW", "demo_only": true, "lender": "시연 은행 A", "loan_id": "LOAN-DEMO-001", "maturity_date": "2027-02-10", "original_principal": 1800000000, "outstanding_principal": 1800000000, "rate_type": "fixed_demo"}
```

#### debt_schedules · P0

원리금 일정·AI 근거. 현금 전망엔 별도 현금 이벤트로 반영한다. 영역 `lending_receivables_payables` · 1건 · 단위 KRW · 통화 KRW · 키 후보 `schedule_id / loan_id + due_date`.

- **필** `due_date: YYYY-MM-DD`, `interest_due: integer`, `loan_id: string`, `principal_due: integer`
- **선** `currency: string`, `principal_after: integer`, `principal_before: integer`, `scenario_status: string`
- **원** `schedule_id: string`
- 시연 지원값 관측: `currency` `"KRW"`; `scenario_status` `"scheduled_demo"`.

```json
{"currency": "KRW", "due_date": "2027-02-10", "interest_due": 18000000, "loan_id": "LOAN-DEMO-001", "principal_after": 0, "principal_before": 1800000000, "principal_due": 1800000000, "scenario_status": "scheduled_demo", "schedule_id": "DEBT-2027-02-001"}
```

#### receivables · P0

채권 잔액과 에이징. due_date가 없으면 미확인 버킷이다. 주문 연결은 원천 추적용이다. 영역 `lending_receivables_payables` · 6건 · 단위 KRW · 통화 KRW · 키 후보 `invoice_id`.

- **필** `confirmed: boolean`, `currency: string`, `customer_id: string`, `invoice_id: string`, `remaining_amount: integer`, `status: string`
- **선** `customer_name: string`, `due_date: YYYY-MM-DD`, `invoice_date: YYYY-MM-DD`
- **원** `invoice_amount: integer`, `source_order_id: string`
- 시연 지원값 관측: `confirmed` `true`; `currency` `"KRW"`; `status` `"open_demo"`.

```json
{"confirmed": true, "currency": "KRW", "customer_id": "C05", "customer_name": "국내 가전 부품 E사", "due_date": "2026-12-14", "invoice_amount": 550000000, "invoice_date": "2026-11-10", "invoice_id": "AR-D01", "remaining_amount": 550000000, "source_order_id": "SO-HIST-202611-C05", "status": "open_demo"}
```

#### payables · P0

채무 잔액과 에이징. purchase_order_id와 overlap_group은 원천 추적용이며 에이징 계산에서 중복 제거 키로 쓰지 않는다. 영역 `lending_receivables_payables` · 8건 · 단위 KRW · 통화 KRW · 키 후보 `bill_id`.

- **필** `bill_id: string`, `confirmed: boolean`, `currency: string`, `remaining_amount: integer`, `status: string`, `supplier_id: string`
- **선** `due_date: YYYY-MM-DD`, `invoice_date: YYYY-MM-DD`
- **원** `bill_amount: integer`, `overlap_group: string?`, `purchase_order_id: string?`
- 시연 지원값 관측: `confirmed` `true`; `currency` `"KRW"`; `status` `"open_demo"`.

```json
{"bill_amount": 600000000, "bill_id": "AP-D01", "confirmed": true, "currency": "KRW", "due_date": "2026-12-10", "invoice_date": "2026-11-15", "overlap_group": "demo_erp_payables_only", "remaining_amount": 600000000, "status": "open_demo", "supplier_id": "S01"}
```

### foreign_exposure.json

#### foreign_exposures · P0

외화 노출과 민감도. 매출 또는 구매 원천 ID 중 해당하는 하나와 조건에 맞는 고객 ID가 필요하다. 환산 입력은 Finance 관측값이다. 영역 `lending_receivables_payables` · 2건 · 단위 USD / contract currency · 통화 행 단위 또는 해당 없음 · 키 후보 `exposure_id`.

- **필** `amount_contract_currency: integer`, `contract_currency: string`, `customer_id: string?`, `exposure_id: string`, `exposure_type: string`, `purchase_order_id: string?`, `source_order_id: string?`, `status: string`
- **선** `expected_settlement_date: YYYY-MM-DD`, `hedge_status: string`, `included_in_krw_cash_forecast: boolean`
- **원** `applied_fx_rate: null`, `counterparty: string`, `expected_invoice_date: YYYY-MM-DD`, `material_id: string?`, `valuation_krw: null[KRW]`
- 시연 지원값 관측: `contract_currency` `"USD"`; `exposure_type` `"contracted_receivable"`, `"purchase_order_payable"`; `hedge_status` `"unknown"`; `included_in_krw_cash_forecast` `false`; `status` `"confirmed_future_demo"`, `"planned_future_demo"`.

```json
{"amount_contract_currency": 1425500, "applied_fx_rate": null, "contract_currency": "USD", "counterparty": "해외 디스플레이 모듈 C사", "customer_id": "C03", "expected_invoice_date": "2027-01-04", "expected_settlement_date": "2027-02-18", "exposure_id": "FX-AR-DEMO-001", "exposure_type": "contracted_receivable", "hedge_status": "unknown", "included_in_krw_cash_forecast": false, "source_order_id": "SO-FUT-04", "status": "planned_future_demo", "valuation_krw": null}
```

### people_capex.json

#### departments · P2

조직 마스터. 독립 시연 조회는 가능하지만 분석은 읽지 않는다. 영역 `workforce_equipment` · 5건 · 단위 person · 통화 행 단위 또는 해당 없음 · 키 후보 `department_id`.

- **원** `department_id: string`, `department_name: string`, `headcount: integer`

```json
{"department_id": "D01", "department_name": "생산", "headcount": 78}
```

#### labor_summaries · P2

인원·근무시간·인건비. 현재 수익성은 내부 월별 인건비로 계산한다. 영역 `workforce_equipment` · 30건 · 단위 hour / KRW · 통화 행 단위 또는 해당 없음 · 키 후보 `period + department_id`.

- **원** `accounting_scope: string`, `department_id: string`, `department_name: string`, `exclude_from_internal_financial_sum: boolean`, `exclude_from_total_cost: boolean`, `headcount: integer`, `labor_cost_krw: integer[KRW]`, `overlap_group: string`, `overtime_hours: integer[시간]`, `period: YYYY-MM`, `regular_hours: integer[시간]`

```json
{"accounting_scope": "unknown_detail_only", "department_id": "D01", "department_name": "생산", "exclude_from_internal_financial_sum": true, "exclude_from_total_cost": true, "headcount": 78, "labor_cost_krw": 649600000, "overlap_group": "financial_monthly.labor_cost", "overtime_hours": 458, "period": "2026-06", "regular_hours": 13104}
```

#### capex_plans · P2

독립 투자계획 배열을 현 계산이 읽지 않는다. 투자 전망 기능을 제공하려면 같은 ID를 참조하는 cash_flow_events의 capex_plan 이벤트가 필요하다. 영역 `workforce_equipment` · 1건 · 단위 KRW · 통화 KRW · 키 후보 `capex_id`.

- **원** `amount_krw: integer[KRW]`, `capex_id: string`, `decision_required: boolean`, `description: string`, `planned_date: YYYY-MM-DD`, `scenario_status: string`, `status: string`
- 시연 지원값 관측: `scenario_status` `"planned_demo"`; `status` `"proposed"`.

```json
{"amount_krw": 450000000, "capex_id": "CAPEX-DEMO-001", "decision_required": true, "description": "검사장비 교체 시연안", "planned_date": "2027-01-15", "scenario_status": "planned_demo", "status": "proposed"}
```
