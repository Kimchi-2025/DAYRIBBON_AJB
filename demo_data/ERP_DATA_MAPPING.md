# ERP 데이터 영역 매핑

API는 인증 사용자의 활성 기업만 사용한다. 현재 허용된 대상은 company_id 1 `(데모) 한빛세미텍`이며 `include_erp=true`와 `allow_generated_data=true`를 모두 저장한 경우에 한해 읽을 수 있다.

| Context 영역 | 파일/데이터셋 | 예시 단위 | 원천·계산 구분 |
|---|---|---|---|
| `cash_flow` | finance: cash_accounts, cash_flow_events, scheduled_obligations, balance_sheet_supplement, income_statement_supplement; people_capex: capex_plans | KRW, 일자 | 이벤트 관측 시연 / 손익 보완 계산 |
| `lending_receivables_payables` | finance: loan_contracts, debt_schedules, receivables, payables; foreign_exposure: foreign_exposures | KRW, USD 계약통화 | 계약/일정 시연, 외화 KRW 환산 없음 |
| `orders` | sales: products, customers, orders, order_lines, deliveries | 개, 계약통화 | 제품·거래처는 기존 마스터 참조, 주문/납품 시연 |
| `purchasing_inventory_bom` | procurement: suppliers, materials, inventory, bom, purchase_orders, receipts, inventory_opening, inventory_movements, production_material_requirements | 원자재별 단위, KRW | 소요량 계산 포함 |
| `production_quality_delivery` | production: production_history, production_plans, work_orders, quality_records, equipment_utilization | 개, 시간, 주/월 | 생산·계획 시연, 재료 소요는 계산값 |
| `workforce_equipment` | people_capex: departments, labor_summaries | 인원, 시간, KRW | 집계 시연, 개인 데이터 없음 |

조회: `GET /api/erp/demo/{area_key}?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD&limit=100&offset=0`. 지원 영역은 위 Context 영역 키다. company_id 입력 파라미터는 받지 않는다. 응답 metadata는 ERP/demo_erp/generated_data=true와 상태·기간·필드·단위를 제공한다. 날짜 없는 참조 마스터는 기간 필터에도 남는다. 누락 패키지는 503, 미지원 영역은 404, 잘못된 기간은 422다. 운영 환경에서는 라우트가 비활성화된다.

실제 ERP provider 추가 시 동일 영역 계약과 provenance를 유지하고 인증/회사 범위를 서버에서 결정해야 한다. Finance API와 API 계약은 변경하지 않는다.
