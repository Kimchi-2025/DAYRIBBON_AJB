# 한빛세미텍 월간 경영 보고서

- 실적 기간: 2026-11-01~2026-11-30
- 기준일: 2026-12-02; ERP v4.0.0
- 모델: gpt-6.2-sol; reasoning_effort=medium
- 보존된 실제 응답 재검증; 추가 LLM 호출 0
- Tokens: input 46807, output 8833, reasoning 64
- Context bytes: 133495
- AI 응답 시간: 107937 ms
- 비용 추정: USD 0.205346

## 1. 경영진 핵심 요약

### Current Situation
2026-12-02 기준 (데모) 한빛세미텍은 설비투자 집행보다 확정 납품과 급여·원리금 지급에 필요한 현금 확보를 우선해야 합니다. 확정 거래만 반영한 전망에는 현금 부족이 없지만, 기본 계획 의무까지 넣으면 2027-01-25에 최소 운영자금 기준을 처음 밑돌고 2027-01-28에 현금이 처음 부족해집니다. 동박은 확정 수요만으로는 부족이 계산되지 않으므로, 계획 물량 때문에 680.0 kg을 일괄 발주하기보다 2026-12-28 이전에 기존 입고의 분할 앞당김과 생산 순서 조정을 먼저 비교하십시오. 2026-11 매출은 전월보다 늘었지만 영업이익률은 목표에 못 미쳤으므로, 추가 물량은 수주 확정 여부뿐 아니라 제품별 수익성과 회수일을 확인한 뒤 투입하는 편이 적절합니다.
### Key Kpis
- ### Name
2026-11 매출액
### Value
9991019699.0
### Unit
KRW
### Status
partial — 완료월 데모 계산, 월 목표 10000000000.0 미달
### Evidence Ids
- financial:2026-12-02:INTERNAL,ERP
- ### Name
2026-11 영업이익률
### Value
5.9999761291632705
### Unit
%
### Status
partial — 완료월 데모 계산, 월 목표 9.0 미달
### Evidence Ids
- financial:2026-12-02:INTERNAL,ERP
- ### Name
기본 전망 추가 필요 유동성
### Value
3482000000.0
### Unit
KRW
### Status
partial — ERP 데모 전망, 확정 거래와 기본 계획 의무 포함
### Evidence Ids
- cash_flow:2026-12-02:ERP
- ### Name
2026-11 생산계획 달성률
### Value
91.75079025186092
### Unit
%
### Status
partial — 완료월 ERP 데모 계산, 월 목표 100.0 미달
### Evidence Ids
- production:2026-12-02:ERP
### Priority Issue Ids
- I1
- I2
- I3
### Decisions For Ceo
- I1: 2027-01-15 예정 설비투자 450000000 KRW(proposed)는 보류하고, 기본 전망의 부족일 전에 실행 가능한 회수·지급 조정 및 조달 협상 착수를 승인하십시오. [cash_flow:2026-12-02:ERP; liquidity:2026-12-02:ERP]
- I2: 동박 일괄 추가 발주 대신 기존 발주 분할 입고 협상을 승인하고, 추가 발주는 확정 납기·재고 배정·지급일을 확인한 뒤 건별 승인하십시오. [inventory:2026-12-02:ERP; production:2026-12-02:ERP; cash_flow:2026-12-02:ERP]
### Evidence Ids
- cash_flow:2026-12-02:ERP
- liquidity:2026-12-02:ERP
- inventory:2026-12-02:ERP
- production:2026-12-02:ERP
- financial:2026-12-02:INTERNAL,ERP

## 2. 핵심 경영 이슈

- ### Issue Id
I1
### Title
계획 의무를 반영하면 1월에 현금 부족, 2월에 대출 만기
### Importance
high
### Facts
- 2026-12-02 ERP 데모 기초 현금은 3200000000 KRW이고, 설정된 최소 운영자금은 1000000000.0 KRW이다. 2026-12-10 웨이퍼 매입채무 600000000.0 KRW의 지급기일이 2026-12-14 E사 채권 550000000.0 KRW의 회수기일보다 앞선다. [liquidity:2026-12-02:ERP]
- confirmed(partial): 확정 수취·지급 및 대출 원리금. 최저 잔액 1298000000 KRW(2027-02-10), 추가 필요 유동성 0 KRW, 최초 기준 미달일과 현금 부족일은 모두 null. [cash_flow:2026-12-02:ERP]
- base(partial): 확정 거래와 기본 계획 의무 포함. 최저 잔액 -2482000000 KRW(2027-02-28), 추가 필요 유동성 3482000000.0 KRW, 최초 기준 미달일 2027-01-25, 최초 현금 부족일 2027-01-28. [cash_flow:2026-12-02:ERP]
- investment(partial): 기본 전망에 투자 계획(capex_plan) 추가. 최저 잔액 -2932000000 KRW(2027-02-28), 추가 필요 유동성 3932000000.0 KRW, 최초 기준 미달일 2027-01-18, 최초 현금 부족일 2027-01-25. [cash_flow:2026-12-02:ERP]
### Confirmed Causes
- 모형상 기본 전망은 2027-01-25 급여 1180000000 KRW와 2027-01-28 세금·운영비 280000000 KRW를 반영한다. 2027-01-29 B사 확정 데모 채권 650000000.0 KRW의 회수기일은 첫 부족일 이후다. [cash_flow:2026-12-02:ERP; liquidity:2026-12-02:ERP]
- ERP 대출 LOAN-DEMO-001의 2027-02-10 상환 일정은 원금 1800000000 KRW, 이자 18000000 KRW이며 상태는 scheduled_demo이다. [liquidity:2026-12-02:ERP]
### Hypotheses
- B사 조기회수나 공급사와 합의한 지급일 조정은 1월 부족을 완화할 수 있다. 다만 수금일 확약, 공급 지속 조건, 부족일 이전 자금 실행 여부를 확인하기 전에는 가용 현금으로 볼 수 없다. [cash_flow:2026-12-02:ERP; liquidity:2026-12-02:ERP]
### Expected Impact
투자를 보류해도 기본 전망의 부족은 남는다. 2027-02-18 예정인 C사 외화 회수는 성사되더라도 원래 일정으로는 2027-02-10 만기 재원이 아니다. [cash_flow:2026-12-02:ERP; liquidity:2026-12-02:ERP; foreign_exposure:2026-12-02:ERP]
### Response Timing
즉시 대사와 협상에 착수하고, 2027-01-15 투자 집행 판단 전에 기본 전망의 대응안을 확보한다. [cash_flow:2026-12-02:ERP]
### Recommended Action
세 전망을 별도로 유지하고, 날짜별 확약 회수액과 실행 가능한 조달액만 별도 반영해 급여·세금·원리금 지급 가능 여부를 검증한다. [cash_flow:2026-12-02:ERP; liquidity:2026-12-02:ERP]
### Evidence Ids
- cash_flow:2026-12-02:ERP
- liquidity:2026-12-02:ERP
- foreign_exposure:2026-12-02:ERP
- ### Issue Id
I2
### Title
동박 확보는 확정 납기를 보호하되 계획 물량 전체를 선매입하지 않음
### Importance
high
### Facts
- 2026-12-02~2027-03-03 재고 모형에서 동박 가용 60.0 kg은 안전재고 80.0 kg보다 20.0 kg 적다. 웨이퍼도 가용 4.0 lot, 안전재고 6.0 lot로 2.0 lot 미달이다. 안전재고 미달은 확정 생산의 결품과 다르다. [inventory:2026-12-02:ERP]
- 동박은 confirmed에서 첫 부족일 null, 구매 필요량 0.0 kg이다. all_planned에서는 첫 부족 2026-12-28의 33.0 kg, 최대 부족 679.5 kg, 포장단위 1.0 kg 기준 구매 필요량 680.0 kg이며 안전재고 보충을 제외한다. 기존 PO-FUT-CU-KRW의 600 kg은 2027-01-10 입고 예정(expected)이다. [inventory:2026-12-02:ERP]
- 2026-11 완료 납품은 5건 모두 정시로 100.0%(월 목표 98.0%)였고, 동박 첫 부족에 노출된 2027-01-01 완료 예정 작업은 세 제품 모두 계획 작업이다. [sales:2026-12-02:ERP; production:2026-12-02:ERP]
### Confirmed Causes
- 시연 모형에서는 계획 수요를 포함할 때 기존 동박 입고 예정일보다 먼저 부족이 발생한다. 두 재고 시나리오 모두 현재고 전체를 사용할 수 있다고 가정하여 다른 수요에 예약된 재고의 전용 제한을 반영하지 않는다. [inventory:2026-12-02:ERP]
### Hypotheses
- 기존 입고를 분할해 앞당기거나 미확정 작업을 재배치하면 신규 매입 부담을 줄일 수 있다. 실재고 예약, 공급사 리드타임, 검사 통과일과 고객 납기 확인이 전제다. [inventory:2026-12-02:ERP; production:2026-12-02:ERP; sales:2026-12-02:ERP]
### Expected Impact
계획이 확정되고 부족이 해소되지 않으면 세 제품의 생산·출하가 밀릴 수 있다. 반대로 계획 물량을 일괄 선매입하면 출하나 회수보다 먼저 현금이 묶일 수 있다. [production:2026-12-02:ERP; inventory:2026-12-02:ERP; cash_flow:2026-12-02:ERP]
### Response Timing
2026-12-28 이전에 작업별 자재 배정과 입고 변경 가능 여부를 확인한다. [inventory:2026-12-02:ERP; production:2026-12-02:ERP]
### Recommended Action
확정 작업에 재고를 먼저 배정하고, 기존 발주 분할 입고·계획 작업 재배치·부족분 추가 발주를 납기와 지급일 기준으로 비교한다. [inventory:2026-12-02:ERP; production:2026-12-02:ERP; cash_flow:2026-12-02:ERP]
### Evidence Ids
- inventory:2026-12-02:ERP
- production:2026-12-02:ERP
- sales:2026-12-02:ERP
- cash_flow:2026-12-02:ERP
- ### Issue Id
I3
### Title
매출 증가에도 이익률 하락, 주요 고객 신규 수주도 약화
### Importance
high
### Facts
- 2026-11 완료월 데모 매출은 전월 대비 4.71896349475338% 증가했지만 비용 증가율은 10.73146829429916%였다. 영업이익은 2026-10의 1059409273.0 KRW에서 2026-11의 599458797.0 KRW로 감소했다. [financial:2026-12-02:INTERNAL,ERP]
- 2026-11 확정 데모 수주는 6500390000.0 KRW로 월 신규 수주 목표 10000000000.0 KRW에 미달했다. A사 월 수주는 전월 대비 -24.418270611893135%였고, 같은 달 A사 매출 비중은 34.357316817349506%였다. 2026-09-01~2026-11-30 집중도는 insufficient_data로, 3개월 경보 기준 30.0% 위반 여부는 판정할 수 없다. [sales:2026-12-02:ERP; financial:2026-12-02:INTERNAL,ERP]
- 2026-11 생산계획 달성률은 91.75079025186092%로 목표 100.0% 미달이나, 수율은 98.84418759724383%로 목표 98.5% 이상이었다. [production:2026-12-02:ERP]
### Confirmed Causes
- 완료월 데모 집계에서 인건비·재료비·기타비용이 전월 대비 모두 증가했다. 단가·물량·제품 구성·공정 손실별 기여나 A사 수주 감소 원인은 확인되지 않았다. [financial:2026-12-02:INTERNAL,ERP; production:2026-12-02:ERP; sales:2026-12-02:ERP]
### Hypotheses
- A사 수주 감소가 주문 시점 이동이면 후속 발주로 일부 회복될 수 있고, 실제 물량 축소라면 향후 생산과 회수에도 부담이 될 수 있다. 고객 발주 일정과 주문 취소·이월 내역으로 구분해야 한다. [sales:2026-12-02:ERP; financial:2026-12-02:INTERNAL,ERP]
### Expected Impact
이익과 회수 조건을 확인하지 않은 물량 확대는 매출 목표에 도움이 되더라도 현금이나 영업이익률을 개선한다고 볼 수 없다. [financial:2026-12-02:INTERNAL,ERP; cash_flow:2026-12-02:ERP]
### Response Timing
다음 견적·생산계획 확정 전에 주요 고객 수주 변화와 제품별 원가를 점검한다. [financial:2026-12-02:INTERNAL,ERP; sales:2026-12-02:ERP]
### Recommended Action
재무는 10월과 11월 비용 차이를 분해하고, 영업은 A사 발주 일정과 B사 확정 잔고의 납품·회수 조건을 확인해 다음 생산 배정에 반영한다. [financial:2026-12-02:INTERNAL,ERP; sales:2026-12-02:ERP; liquidity:2026-12-02:ERP]
### Evidence Ids
- financial:2026-12-02:INTERNAL,ERP
- sales:2026-12-02:ERP
- production:2026-12-02:ERP
- cash_flow:2026-12-02:ERP
- liquidity:2026-12-02:ERP

## 3. 종합 경영환경 분석

### Internal External Links
- 환율: BOK_ECOS USD/KRW의 2026-11-19 실제 관측은 1331.1 KRW per USD이며 2026-12-02 기준 age_days 13, stale이다. ERP에서 FX-AR-DEMO-001은 C사 USD 1425500.0 계획 수취(2027-02-18), FX-AP-DEMO-001은 웨이퍼 USD 280000.0 확정 발주 기준 지급(2027-02-19)이다. 발주 기준 확정은 회계상 확정 미지급금과 다르며 두 건 모두 원화 현금 전망에 미포함이다. [external_environment:2026-12-02:Finance; foreign_exposure:2026-12-02:ERP]
- 원자재: FRED의 IMF 국제 구리 기준가격(PCOPPUSDM)은 2026-10-01 관측 14507.9736363636 U.S. Dollars per Metric Ton(stale)이다. ERP 동박 단가 45000 KRW/kg은 2026-12-01 PO-FUT-CU-KRW의 데모 저장 단가로, 국제 구리 가격이나 실제 신규 견적이 아니다. [external_environment:2026-12-02:Finance; purchasing:2026-12-02:ERP]
- 금리: BOK_ECOS 신규취급액 중소기업대출금리의 2026-10-01 관측은 4.65 연리%(stale)다. LOAN-DEMO-001의 계약은 4.2% fixed_demo이며 기존 대출의 시장금리 충격 효과는 계산상 0이다. 시장금리는 신규 조달이나 차환의 비교 기준일 뿐 실제 은행 제안 금리가 아니다. [external_environment:2026-12-02:Finance; liquidity:2026-12-02:ERP]
- 수요: KOSIS 2026-10-01 관측에서 반도체 출하 계절조정지수는 186.7, 재고 계절조정지수는 121.3(각 2020＝100, stale)으로 전월 관측 대비 각각 하락·상승했다. 업종 참고 신호이며 한빛세미텍의 전장·디스플레이·산업용 주문이나 A사 수주 감소의 원인으로 해석하지 않는다. [external_environment:2026-12-02:Finance; sales:2026-12-02:ERP]
### Impact Paths
- 환율 상승은 확정 USD 웨이퍼 지급의 원화 부담을 높이는 반면 C사 계획 수취가 제때 이루어지면 그 원화 환산액도 늘린다. 환율 하락은 반대 방향이다. Finance의 별도 환율 반영 base 계산은 -10%/-5%/+0%/+5%/+10% 모두 최초 기준 미달 2027-01-25, 첫 현금 부족 2027-01-28, 최저 잔액 -1622000000 KRW(2027-02-10에 처음 도달), 필요 유동성 2622000000.0 KRW(partial)로 동일하다. confirmed에는 FX-AP-DEMO-001만 포함되며 같은 충격 범위에서 최저 잔액 1298000000 KRW, 필요 유동성 0 KRW(partial)이다. 이 계산은 ERP 단독 전망을 대체하지 않으며 투자 시나리오의 환율 반영 결과는 제공되지 않았다. [external_environment:2026-12-02:Finance; cash_flow:2026-12-02:ERP; foreign_exposure:2026-12-02:ERP]
- 구리 가격 변동이 공급사 견적에 전가되면 동박 매입 지급액과 원가에 영향을 줄 수 있다. 별도 전가 계산은 ERP 기준비용 30600000.0 KRW에 대해 시장 변동률 0.24126022515229434% 및 전가율 0%/50%/100%를 가정하며, 비용 변화는 각각 0.0/36912.81444830103/73825.62889660207 KRW다. 이는 ERP 구매단가 자체를 -10%/0%/+10% 가정한 비용 27540000.0/30600000.0/33660000.0 KRW와 다른 계산이다. [external_environment:2026-12-02:Finance; inventory:2026-12-02:ERP]
- 조달을 늦추면 현금을 보전할 수 있지만, 확정 주문에 필요한 자재까지 늦어지면 생산·출하·청구가 밀려 회수도 늦어질 수 있다. 반대로 계획 작업을 앞당기면 확정 납기에 쓸 자재와 현금을 먼저 소진할 수 있다. 재고 예약, 납기, 검수·청구 조건, 지급일을 같은 일정표에서 검토해야 한다. [inventory:2026-12-02:ERP; production:2026-12-02:ERP; sales:2026-12-02:ERP; cash_flow:2026-12-02:ERP]
### Conditions
- 환율 민감도는 관측 기준환율을 고정한 뒤 변동 폭을 적용한 계산이며 미래 환율 예측이 아니다. 미환산 통화는 제외되며 헤지 상태는 unknown, 헤지 후 순노출은 미확인이다. C사 계획 수취를 지급과 상계하려면 주문 확정, 입금일 및 외화 사용 가능 여부부터 확인한다. [external_environment:2026-12-02:Finance; foreign_exposure:2026-12-02:ERP]
- 전액 차환 계산은 1800000000.0 KRW를 1년간 신규 차입·차환한다는 가정이다. 기준 4.65%에서 -1/0/+1%p의 시나리오 금리는 각각 3.6500000000000004%/4.65%/5.65%, 연간 이자 변화는 -18000000.0/0.0/18000000.0 KRW(available)이며 기존 계약에는 적용하지 않는다. [external_environment:2026-12-02:Finance]
### Uncertainty
외부 관측은 발표일·빈티지가 없고 최신 실시간 값이 아니다. 구리 전가율, 은행 실행 조건, 고객별 수요와 업종 지표의 대응 관계는 검증되지 않았다. 비교할 신호는 동박 신규 견적과 확정 입고일, A사 발주 확약, C사 회수 확약, 은행 실행 가능일이다. 통합 영향 레코드 값은 null(partial)이므로 개별 계산을 더해 순효과를 단정하지 않는다. [external_environment:2026-12-02:Finance; integrated_impacts:2026-12-02:ERP,EXTERNAL; inventory:2026-12-02:ERP; sales:2026-12-02:ERP; foreign_exposure:2026-12-02:ERP; liquidity:2026-12-02:ERP]
### Evidence Ids
- external_environment:2026-12-02:Finance
- foreign_exposure:2026-12-02:ERP
- cash_flow:2026-12-02:ERP
- liquidity:2026-12-02:ERP
- purchasing:2026-12-02:ERP
- inventory:2026-12-02:ERP
- production:2026-12-02:ERP
- sales:2026-12-02:ERP
- integrated_impacts:2026-12-02:ERP,EXTERNAL

## 4. 경영 전망 및 위험·기회

- ### Type
risk
### Title
예정 수금이 1월 부족일과 2월 대출 만기보다 늦음
### Relevance
확정 전망에서 부족이 없다는 결과만으로 기본 운영이나 투자 집행 여력이 확보됐다고 볼 수 없다.
### Scenario Refs
- confirmed
- base
- investment
- cash_flow_with_fx.base
### Monitoring Signals
- 2027-01-29 B사 채권 조기회수 확약 여부
- 2027-02-10 원리금 재원 및 금융기관 실행 가능일
- 2027-02-18 C사 USD 계획 회수의 확정 전환과 입금 예정일
### Impact Path
급여·세금 및 운영비가 먼저 나가고, 원리금 만기까지 지급 재원을 확보하지 못하면 납품을 위한 구매 자금도 압박받을 수 있다.
### Conditions And Uncertainty
투자 보류는 추가 지출을 막지만 기본 전망의 부족은 해소하지 못한다. 회수 앞당김과 신규 조달은 금액뿐 아니라 실제 실행 가능일이 확인돼야 한다.
### Evidence Ids
- cash_flow:2026-12-02:ERP
- liquidity:2026-12-02:ERP
- foreign_exposure:2026-12-02:ERP
- external_environment:2026-12-02:Finance
- ### Type
opportunity
### Title
동박 분할 입고와 생산 순서 조정으로 선매입 부담 완화 가능
### Relevance
첫 부족은 확정 수요가 아니라 계획 수요를 포함한 경우에 나타나므로, 확정 납기를 보호하면서 구매 시점을 조정할 여지가 있다.
### Scenario Refs
- inventory.confirmed
- inventory.all_planned
- base
### Monitoring Signals
- 2026-12-28 이전 분할 입고 확약 및 검사 완료 가능일
- 작업별 동박 예약량
- 계획 주문의 확정 전환과 약속 납기
### Impact Path
기존 입고 일부를 앞당기고 미확정 작업을 재배치할 수 있으면 추가 발주 전에 초기 부족을 줄일 수 있다. 기존 입고가 늦거나 주문이 확정되면 추가 발주 필요성이 커질 수 있다.
### Conditions And Uncertainty
공급사 동의, 품질 승인, 고객 납기 및 지급조건이 전제다. 절감액은 견적과 일정을 확보하기 전에는 산정하지 않는다.
### Evidence Ids
- inventory:2026-12-02:ERP
- production:2026-12-02:ERP
- sales:2026-12-02:ERP
- cash_flow:2026-12-02:ERP

## 5. 권장 전략 및 CEO 의사결정

- ### Strategy Id
S1
### Name
회수·지급·차환을 일자별로 확인하고 투자 승인 조건 설정
### Problem
기본 전망의 첫 현금 부족과 대출 만기가 예정 회수보다 앞선다.
### Issue Ids
- I1
### Actions
- 재무가 대출 상환표와 현금 원장을 대사하고, 확정·기본·투자 전망별로 급여·세금·원리금과 회수일을 추적한다.
- 영업은 B사 조기회수 가능일, 구매는 공급사 동의가 가능한 지급일을 확인한다. 재무는 은행별 실행일·한도·비용·담보조건을 비교하고 확약된 금액만 가용 재원으로 본다.
- C사 외화 입금 확정과 헤지 상태를 별도 추적한다. 입금이 지연되더라도 웨이퍼 대금을 지급할 수 있도록 USD 조달 또는 환율 고정 조건을 비교한다.
### Department
재무 주관, 영업·구매 협업
### Priority
high
### Timing
즉시 시작하고 2027-01-15 투자 판단 전에 대안을 제출한다. 2027-01-25 기준 미달 예상일과 2027-02-10 만기 전에 각각 실행 가능 여부를 확인한다.
### Effects
자금이 필요한 날짜와 확보 가능한 날짜의 불일치를 조기에 확인할 수 있다.
### Costs Constraints
조기회수 할인, 금융 수수료·담보, 환율 고정 비용, 공급사 동의 여부는 확인 전 미정이다.
### Interactions
지급 연기는 공급과 납기를 해치지 않는 범위에서만 협상한다. 조기회수 할인은 영업이익률에 미치는 영향과 비교하고, 계획 USD 수취를 대출 상환 확약 재원으로 잡지 않는다.
### Metrics
- 확약 반영 기본 전망의 일별 잔액과 최소 운영자금 1000000000.0 KRW 충족 여부
- 급여·세금·원리금별 지급재원 확약 및 실행일
- 확약 수금일 대비 실제 입금일
### Simulation Needed
True
### Ceo Decision
조달·회수 협상 착수와 투자 보류를 승인하고, 투자 집행은 운영자금 기준과 만기 지급재원이 확인된 뒤 재심의한다.
### Evidence Ids
- cash_flow:2026-12-02:ERP
- liquidity:2026-12-02:ERP
- foreign_exposure:2026-12-02:ERP
- external_environment:2026-12-02:Finance
- ### Strategy Id
S2
### Name
동박의 기존 발주 분할 입고를 먼저 협상
### Problem
계획 생산의 초기 동박 부족이 기존 입고보다 먼저 발생하며, 일괄 선매입은 기본 전망의 현금 제약과 충돌한다.
### Issue Ids
- I2
- I1
### Actions
- 작업별 BOM과 재고 예약을 대조해 확정 작업에 우선 배정하고, 2026-12-28 부족을 일으키는 계획 작업의 주문 확정 여부를 확인한다.
- S02에 PO-FUT-CU-KRW의 분할·조기 입고와 지급조건을 요청한다. 어렵다면 계획 작업 재배치와 승인된 공급원에서의 부족분 추가 발주를 비교한다.
### Department
구매 주관, 생산관리·품질·영업·재무 협업
### Priority
high
### Timing
2026-12-28 이전에 입고 대안과 작업 순서를 확정하고, 발주 또는 지급조건 변경 전에 현금 전망을 점검한다.
### Effects
확정 납기에 필요한 자재를 먼저 보호하고, 계획 수요의 변경에 맞춰 신규 매입을 조절할 수 있다.
### Costs Constraints
긴급 운송비, 공급사 리드타임, 검사·승인, 재고 전용 제한을 반영한다. 구매 필요량에 포함되지 않은 안전재고 보충은 별도 판단한다.
### Interactions
조기 입고와 조기 지급은 별개로 협상한다. 미확정 작업의 연기는 영업이 고객 약속 여부를 확인한 뒤 결정한다.
### Metrics
- 확정 작업의 자재 결품 여부
- 변경된 최초 부족일과 미충족 kg
- 동박 입고 확약일과 실제 검수 완료일
- 월 납기 준수율 목표 98.0% 충족 여부
### Simulation Needed
True
### Ceo Decision
분할 입고 협상을 승인하고, 추가 발주는 확정 납기 필요성과 지급재원이 확인된 건에 한해 승인한다.
### Evidence Ids
- inventory:2026-12-02:ERP
- production:2026-12-02:ERP
- purchasing:2026-12-02:ERP
- sales:2026-12-02:ERP
- cash_flow:2026-12-02:ERP
- ### Strategy Id
S3
### Name
다음 견적과 생산 배정에 제품별 이익·회수 조건 반영
### Problem
완료월 매출 증가가 영업이익 개선으로 이어지지 않았고 주요 고객 수주 감소의 지속 여부가 확인되지 않았다.
### Issue Ids
- I3
- I2
### Actions
- 2026-10과 2026-11의 재료비·인건비·기타비용 차이를 구매단가, 사용량 및 제품 구성으로 대사하고 설명되지 않는 금액은 별도 표시한다.
- A사와 주문 이월·취소·신규 발주 일정을 확인한다. B사 확정 잔고는 출하와 검수·회수 일정을 맞추고, 신규 견적은 원가와 결제조건을 함께 검토한다.
### Department
관리회계·영업 공동 주관, 생산관리 협업
### Priority
high
### Timing
다음 견적과 생산 배정 전에 검토하고 다음 완료월에 결과를 확인한다.
### Effects
수익성 악화 요인과 단순 주문 시점 이동을 구분해, 매출 확대 여부를 회수 가능성과 함께 판단할 수 있다.
### Costs Constraints
제품별 배부원가와 작업별 원천 자료가 필요하다. A사의 단월 매출 비중을 3개월 집중도 경보로 사용하지 않는다.
### Interactions
신규 물량 확보를 위한 가격 할인이나 결제기한 연장은 이익률·현금에 불리할 수 있다. 확정 주문 납기와 동박 재고 배정을 함께 확인한다.
### Metrics
- 월 영업이익률 9.0% 및 월 매출 10000000000.0 KRW 목표 대비
- 월 확정 신규 수주 10000000000.0 KRW 목표 대비
- 고객 발주 예정일 대비 확정일과 청구 후 회수일
### Simulation Needed
True
### Ceo Decision
즉시 결재 사항은 없으며, 다음 견적·생산 검토에서 목표 미달 원인과 거래조건 변경안을 참고 보고받는다.
### Evidence Ids
- financial:2026-12-02:INTERNAL,ERP
- sales:2026-12-02:ERP
- production:2026-12-02:ERP
- inventory:2026-12-02:ERP
- liquidity:2026-12-02:ERP

## 6. 분석 근거 및 한계

### Key Evidence
- 2026-12-02 ERP cash_flow forecast는 calculated·partial이다. 공유 일정의 대출 합계는 계획 1건, amount 0 KRW로 표시되고 개별 금액은 null이다. 별도 ERP 상환표의 scheduled_demo 원금·이자를 근거로 만기를 설명하되, 공유 일정의 0을 실제 상환액으로 사용하거나 제공된 전망 값을 수정하지 않았다. [cash_flow:2026-12-02:ERP; liquidity:2026-12-02:ERP]
- financial_monthly, product_monthly, customer_monthly, income_statement_supplement의 2026-11-01~2026-11-30 계산은 INTERNAL·ERP 시연 자료(partial)다. ERP 생산·재고·수주도 시연 데이터이며, Finance API의 시장 관측 및 이를 이용한 가정 계산과 구분했다. [financial:2026-12-02:INTERNAL,ERP; production:2026-12-02:ERP; inventory:2026-12-02:ERP; sales:2026-12-02:ERP; external_environment:2026-12-02:Finance]
### Limitations
- 2026-12 매출 9838346136.0 KRW는 period_data_not_completed, 2026-12 월말 생산은 unavailable이므로 완료월 판단에서 제외했다. 재무 계산에 ERP 인건비는 합산하지 않았고, 순이익에는 ERP 시연 비영업·이자·세금이 쓰였다. 유동비율·부채비율은 null이며, 채권·채무 잔액과 일정은 원천 범위가 다르고 기간 평균 잔액 및 신용 매출·매입 원천이 없다. [financial:2026-12-02:INTERNAL,ERP; production:2026-12-02:ERP; liquidity:2026-12-02:ERP]
- 설비 가동률은 OEE가 아니며 불량 원인·정비 일정·생산능력 원천이 없다. 재고 계산의 예약 배분과 계획 생산은 시연 가정이고, 구매 필요량은 안전재고 보충 미포함이다. [production:2026-12-02:ERP; inventory:2026-12-02:ERP]
- 뉴스·공시·경제정책은 not_connected다. 통상 HS 8542는 industry_broad_default이며 베트남 세부 선택지의 값과 관측일은 null이므로 제품별 수요 추정에 사용하지 않았다. 중국 GDP 계열 NGDPRXDCCNA는 source_definition_unverified로, 원천 빈도·가격 기준 확인 전 실질·명목 GDP로 해석하지 않았다. [external_environment:2026-12-02:Finance]
### Additional Data
- 은행 잔액과 상환 명세, 실제 지급 예정일, 고객 입금 확약, 조달 제안의 실행일·조건 및 외화 계약·헤지 증빙. [cash_flow:2026-12-02:ERP; liquidity:2026-12-02:ERP; foreign_exposure:2026-12-02:ERP]
- 동박·웨이퍼의 사용 가능 재고와 예약 내역, 작업별 BOM, 공급사 분할 입고·검사 일정 및 유효 견적의 가격 연동 조항. [inventory:2026-12-02:ERP; production:2026-12-02:ERP; purchasing:2026-12-02:ERP; external_environment:2026-12-02:Finance]
- 동일 범위의 3개월 고객별·전체 매출, 주문 취소·이월·확정 이력, 제품별 원가 배부 근거와 공정 손실 자료. [financial:2026-12-02:INTERNAL,ERP; sales:2026-12-02:ERP; production:2026-12-02:ERP]
### Evidence Ids
- cash_flow:2026-12-02:ERP
- liquidity:2026-12-02:ERP
- financial:2026-12-02:INTERNAL,ERP
- production:2026-12-02:ERP
- sales:2026-12-02:ERP
- inventory:2026-12-02:ERP
- purchasing:2026-12-02:ERP
- external_environment:2026-12-02:Finance
- foreign_exposure:2026-12-02:ERP
