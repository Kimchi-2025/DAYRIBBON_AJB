import React, { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import './Kpi.css'
import FinancialAnalysis from './FinancialAnalysis'
import { canCompareCompletedOrderMonths, cashTone, goalTone, MetricIcon, metricIconType, metricTone, statusTone } from './KpiVisuals'
import { PriorityPill, PRIORITY_RANK } from '../components/analysisVisuals'
import { Bar, BarChart, CartesianGrid, LabelList, Legend, Line, LineChart, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

const TABS = [['overview', '종합 현황'], ['financial', '재무·수익성'], ['sales', '판매·수주'], ['inventory', '구매·재고'], ['production', '생산·품질'], ['liquidity', '자금·유동성']]
const requests = new Map()
function once(path, scope) {
  const key = `${scope}:${path}`
  if (!requests.has(key)) requests.set(key, api(path).finally(() => setTimeout(() => requests.delete(key), 1000)))
  return requests.get(key)
}
const number = (v, digits = 1) => v == null || !Number.isFinite(Number(v)) ? '미확보' : Number(v).toLocaleString('ko-KR', { maximumFractionDigits: digits })
const money = v => v == null ? '미확보' : `${number(Number(v) / 1e8, 2)}억원`
const percent = v => v == null ? '미확보' : `${number(v)}%`
const state = v => ({ available: '확보', partial: '일부 확보', unavailable: '미확보', error: '조회 오류' }[v] || '상태 미확인')
const origin = entry => entry?.generated_data === true ? '시연 자료' : entry?.generated_data === false ? '실제 자료' : '출처 미확인'

export function SalesAnalysis({ data, goals, asOf }) {
  const sales = data?.sales?.value
  const backlog = data?.order_backlog?.value
  const monthly = sales?.monthly_confirmed || []
  const planned = sales?.planned_orders || {}
  const due = sales?.due_next_30_days || {}
  const delivery = sales?.delivery_on_time
  const deliveryMonthly = sales?.delivery_monthly || []
  const punctuality = sales?.delivery_monthly_punctuality || []
  const target = goals?.new_orders?.value
  const thisMonth = asOf?.slice(0, 7)
  const confirmedKrw = monthly.find(x => x.month === thisMonth && x.currency === 'KRW')?.amount
  const rate = confirmedKrw != null && target > 0 ? confirmedKrw / target * 100 : null
  const rows = monthly.filter(x => x.currency === 'KRW').map(x => ({ month: x.month, confirmed: x.amount / 1e8, planned: x.month === thisMonth && planned.KRW != null ? planned.KRW / 1e8 : null }))
  const due30 = due.KRW
  const balance = backlog?.KRW
  const later = balance != null && due30 != null ? Math.max(0, balance - due30) : null
  const deliveredRows = deliveryMonthly.filter(x => x.month === thisMonth && x.currency === 'KRW')
  const deliveredThisMonth = deliveredRows.length ? deliveredRows.reduce((sum, x) => sum + x.contract_value, 0) : null
  const deliveryValueTrend = deliveryMonthly.filter(x => x.currency === 'KRW').map(x => ({ month: x.month, amount: x.contract_value / 1e8 }))
  const deliverySourceNote = Array.isArray(sales?.delivery_monthly) ? deliveryValueTrend.length ? '실제 납품 행 확인' : '기준일까지 납품 기록 없음' : state(data?.sales?.status)
  const weeklyDelivery = sales?.delivery_schedule_weekly?.filter(x=>x.currency==='KRW') || []
  const weeklyDeliveryRange = asOf && /^\d{4}-\d{2}-\d{2}$/.test(asOf) ? `${asOf} ~ ${new Date(new Date(`${asOf}T00:00:00.000Z`).getTime() + 30 * 86400000).toISOString().slice(0, 10)}` : '기간 미확보'
  const weeklyChartRows = (() => {
    if (!asOf || !/^\d{4}-\d{2}-\d{2}$/.test(asOf)) return []
    const start = new Date(`${asOf}T00:00:00.000Z`)
    const end = new Date(start.getTime() + 30 * 86400000)
    const week = new Date(start)
    week.setUTCDate(week.getUTCDate() - ((week.getUTCDay() + 6) % 7))
    const known = Array.isArray(sales?.delivery_schedule_weekly) && data?.sales?.status === 'available'
    const byWeek = weeklyDelivery.reduce((acc, row) => { acc.set(row.week_start, (acc.get(row.week_start) || 0) + Number(row.amount || 0)); return acc }, new Map())
    const rows = []
    while (week <= end) {
      const key = week.toISOString().slice(0, 10)
      const amount = byWeek.get(key)
      const available = amount != null
      rows.push({ week: key, amount: available ? amount / 1e8 : known ? 0 : null,
        displayAmount: available ? money(amount) : known ? '\uC608\uC815 \uC5C6\uC74C' : '\uBBF8\uD655\uBCF4' })
      week.setUTCDate(week.getUTCDate() + 7)
    }
    return rows
  })()
  const cards = [
    ['당월 신규 확정 수주', money(confirmedKrw), `${thisMonth || '기간 미확보'} · KRW · ${state(data?.sales?.status)} · ${origin(data?.sales)}`],
    ['월간 수주 목표 달성률', percent(rate), target == null ? '기업 목표 미설정' : `목표 ${money(target)} · 진행 월 누계`],
    ['확정 수주잔고', money(balance), `${asOf} 기준 · KRW · ${state(data?.order_backlog?.status)} · ${origin(data?.order_backlog)}`],
    ['향후 30일 계약 납기', money(due30), `${asOf} 이후 확정 계약 · KRW`],
    ['실제 납품 계약 환산액', money(deliveredThisMonth || null), `${thisMonth || '기간 미확보'} · KRW · 납품 수량 × 계약 단가 · 회계 매출 아님`],
    ['납기 준수율', percent(delivery?.percent), delivery?.count != null ? `완료 납품 ${number(delivery.count, 0)}건 중 ${number(delivery.on_time, 0)}건` : '실제 납품 자료 미확보'],
  ]
  const customers = sales?.customer_monthly?.filter(x => x.month === thisMonth && x.currency === 'KRW') || []
  return <div className="fin-analysis">
    <div className="fin-metrics">{cards.map(([label, value, sub], index) => { const tone = index === 1 ? rate == null ? 'is-unknown' : rate >= 100 ? 'is-good' : 'is-neutral' : metricTone(value==='미확보'?null:value,data?.sales?.status); return <article className={`kpage-panel fin-metric ${tone}`} key={label}><span className="fin-metric-title"><MetricIcon type={metricIconType(label)}/>{label}</span><strong>{value}</strong><small>{sub}</small>{label === '월간 수주 목표 달성률' && rate != null && <div className="fin-metric-track"><span style={{ width: `${Math.min(rate, 100)}%` }} /></div>}</article>})}</div>
    <div className="fin-row fin-row--equal"><section className="kpage-panel fin-panel"><h2>월별 확정 수주</h2><p>KRW 억원 · 진행 중 {thisMonth || '월 미확보'} · 계획 주문은 당월 별도 표시</p>{rows.length ? <div className="fin-chart"><ResponsiveContainer><BarChart data={rows}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="month"/><YAxis unit="억"/><Tooltip formatter={v => `${number(v, 2)}억원`}/><Legend/><Bar dataKey="confirmed" name="확정 수주" fill="#2563EB"/><Bar dataKey="planned" name="계획 수주" fill="#94A3B8"/><ReferenceLine y={target == null ? undefined : target / 1e8} stroke="#D97706" strokeDasharray="5 4" label="월 목표"/></BarChart></ResponsiveContainer></div> : <p>월별 수주 자료 미확보</p>}{confirmedKrw != null && planned.KRW != null && planned.KRW > 0 && confirmedKrw + planned.KRW > (monthly.find(x => x.month === thisMonth && x.currency === 'KRW')?.amount || 0) && <small>확정 수주와 계획 주문은 상태 기준으로 분리 집계</small>}</section>
    <section className="kpage-panel fin-panel"><h2>확정 수주잔고 및 납기</h2><p>수주잔고 {money(balance)} · 향후 30일 {money(due30)} · 이후 납기 {money(later)}</p>{balance > 0 && due30 != null && <div className="fin-bar"><span style={{ width: `${Math.min(100, due30 / balance * 100)}%`, background: '#2563EB' }}/></div>}<small>30일 납기 구성비 {balance > 0 && due30 != null ? percent(due30 / balance * 100) : '미확보'} · 계획 주문 제외</small><p>주차 차트 조회 기간 {weeklyDeliveryRange} · 단위 KRW(억원) · 주차는 월요일 시작 · 응답에 포함된 확정 미납 계약의 납기 잔여액입니다. 전체 수주잔고와 30일 납기 금액은 집계 범위가 다를 수 있습니다.</p>{weeklyChartRows.length ? <><div className="fin-chart"><ResponsiveContainer><BarChart data={weeklyChartRows}><XAxis dataKey="week"/><YAxis unit="억"/><Tooltip formatter={v => v == null ? '미확보' : money(Number(v) * 1e8)}/><Bar dataKey="amount" name="계약 납기 예정" fill="#14B8A6" maxBarSize={40}><LabelList dataKey="displayAmount" position="top"/></Bar></BarChart></ResponsiveContainer></div><small>{weeklyChartRows.map(row => `${row.week}: ${row.displayAmount}`).join(' · ')}</small></> : <p>주차 납기 조회 기간 미확보</p>}</section></div>
    <div className="fin-row fin-row--equal"><section className="kpage-panel fin-panel"><h2>납품 실적 및 준수율</h2><p>완료 납품 {number(delivery?.count, 0)}건 · 정상 {number(delivery?.on_time, 0)}건 · 지연 {number(delivery?.late, 0)}건 · 현재 준수율 {percent(delivery?.percent)}</p><p>기업 납기 목표 {goals?.on_time_delivery?.value == null ? '미설정' : percent(goals.on_time_delivery.value)} · {deliverySourceNote} · 납품 환산액은 회계상 매출이 아닙니다.</p>{deliveryValueTrend.length ? <div className="fin-chart"><ResponsiveContainer><BarChart data={deliveryValueTrend}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="month"/><YAxis unit="억"/><Tooltip formatter={v => money(Number(v) * 1e8)}/><Bar dataKey="amount" name="월별 납품 계약 환산액" fill="#2563EB" maxBarSize={30}/></BarChart></ResponsiveContainer></div> : <p>{deliverySourceNote} · 월별 납품 계약 환산액 없음</p>}{punctuality.length ? <div className="fin-chart"><ResponsiveContainer><LineChart data={punctuality}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="month"/><YAxis unit="%" domain={[0,100]}/><Tooltip formatter={v => percent(v)}/><ReferenceLine y={goals?.on_time_delivery?.value} stroke="#D97706" strokeDasharray="5 4" label={goals?.on_time_delivery?.value == null ? undefined : '기업 목표'}/><Line dataKey="percent" name="월별 납기 준수율" stroke="#14B8A6" strokeWidth={2}/></LineChart></ResponsiveContainer></div> : <p>월별 납기 준수 자료 미확보</p>}</section>
    <section className="kpage-panel fin-panel"><h2>거래처별 수주</h2><p>기준일 미납 잔여 잔고 및 당월 확정 수주 · 원화 기준</p>{sales?.customer_backlog?.filter(x => x.currency === 'KRW').length ? <div className="fin-chart"><ResponsiveContainer><BarChart data={sales.customer_backlog.filter(x => x.currency === 'KRW').sort((a,b)=>b.amount-a.amount).slice(0,8).map(x=>({name:x.customer_name||x.customer_id||'거래처명 미확보',amount:x.amount/1e8}))} layout="vertical" margin={{left:12,right:20}}><CartesianGrid horizontal={false} stroke="#E2E8F0"/><XAxis type="number" unit="억"/><YAxis type="category" dataKey="name" width={120} tick={{fontSize:11}}/><Tooltip formatter={v=>money(Number(v)*1e8)}/><Bar dataKey="amount" name="확정 수주잔고" fill="#2563EB" maxBarSize={24}/></BarChart></ResponsiveContainer></div> : <p>거래처별 잔고 미확보</p>}{customers.length ? <div className="fin-chart"><ResponsiveContainer><BarChart data={customers.slice().sort((a,b)=>b.amount-a.amount).slice(0,8).map(x=>({name:x.customer_name||x.customer_id||'거래처명 미확보',amount:x.amount/1e8}))} layout="vertical" margin={{left:12,right:20}}><CartesianGrid horizontal={false} stroke="#E2E8F0"/><XAxis type="number" unit="억"/><YAxis type="category" dataKey="name" width={120} tick={{fontSize:11}}/><Tooltip formatter={v=>money(Number(v)*1e8)}/><Bar dataKey="amount" name="당월 확정 수주" fill="#14B8A6" maxBarSize={24}/></BarChart></ResponsiveContainer></div> : <p>당월 거래처별 확정 수주 미확보</p>}{sales?.customer_backlog?.filter(x => x.currency === 'KRW').map(x => <p key={`${x.customer_id}-${x.currency}`}>{x.customer_name || '거래처명 미확보'} · 잔고 {money(x.amount)}</p>)}{customers.length ? customers.map(x => <p key={`${x.customer_id}-${x.month}`}>{x.customer_name || '거래처명 미확보'} · 확정 {money(x.amount)} · 전월 대비 {x.change_percent == null ? '비교 미확보' : percent(x.change_percent)}</p>) : null}</section></div>
    <section className="kpage-panel fin-panel"><h2>제품별 수주 및 납품</h2><p>원화 계약 금액 · 수량 단위는 품목별 유지</p>{sales?.product_orders?.filter(x=>x.currency==='KRW').length ? <div className="fin-chart"><ResponsiveContainer><BarChart data={sales.product_orders.filter(x=>x.currency==='KRW').map(x=>({name:x.product_name||x.product_id,confirmed:x.confirmed_amount/1e8,remaining:x.remaining_amount/1e8,delivered:x.delivered_contract_value/1e8}))} layout="vertical" margin={{left:12,right:20}}><CartesianGrid horizontal={false} stroke="#E2E8F0"/><XAxis type="number" unit="억"/><YAxis type="category" dataKey="name" width={110} tick={{fontSize:11}}/><Tooltip formatter={v=>money(Number(v)*1e8)}/><Legend/><Bar dataKey="confirmed" name="확정 수주" fill="#2563EB" maxBarSize={20}/><Bar dataKey="remaining" name="수주잔고" fill="#14B8A6" maxBarSize={20}/><Bar dataKey="delivered" name="납품 계약 환산액" fill="#94A3B8" maxBarSize={20}/></BarChart></ResponsiveContainer></div> : <p>원화 기준 제품별 수주 원천 미확보</p>}{sales?.product_orders?.length ? sales.product_orders.map(x => <p key={`${x.product_id}-${x.currency}`}>{x.product_name} · {x.currency} · 확정 {number(x.confirmed_amount,0)} · 잔고 {number(x.remaining_amount,0)} · 납품 계약 환산액 {number(x.delivered_contract_value,0)} · {x.unit}</p>) : null}</section>
  </div>
}

export function InventoryAnalysis({ data, asOf }) {
  const rows = data?.inventory?.value
  const purchase = data?.purchasing?.value
  const monthlyKrw = purchase?.monthly_purchases?.filter(x => x.currency === 'KRW').map(x => ({ month: x.month, amount: x.amount / 1e8 })) || []
  const supplierKrw = purchase?.supplier_purchases?.filter(x => x.currency === 'KRW').map(x => ({ name: x.supplier_name || x.supplier_id, amount: x.amount / 1e8 })) || []
  const supplierPeriod = purchase?.monthly_purchases?.length ? `${purchase.monthly_purchases.map(x=>x.month).sort()[0]} ~ ${purchase.monthly_purchases.map(x=>x.month).sort().at(-1)}` : '기간 미확보'
  const [selected, setSelected] = useState('')
  const [scope, setScope] = useState('all_planned')
  const chosen = rows?.find(x => x.material_id === selected) || rows?.[0]
  const forecast = chosen?.scenarios?.[scope]
  const shortages = rows?.filter(x => x.safety_shortage_qty > 0) || []
  const firstShortage = rows?.flatMap(x => [{ name: x.material_name, ...x.scenarios?.all_planned?.first_shortage }]).filter(x => x.date).sort((a, b) => a.date.localeCompare(b.date))[0]
  const kpis = [
    ['당월 확정 구매액', purchase?.monthly_purchases?.filter(x => x.month === asOf?.slice(0, 7) && x.currency === 'KRW').reduce((n, x) => n + x.amount, 0) ?? null, `${asOf?.slice(0, 7)} · KRW · 발주 금액`],
    ['현재 재고자산', purchase?.inventory_asset_krw, `${asOf} · KRW · 현재고 × 원천 평가단가`],
    ['입고 예정 발주 금액', purchase?.expected_receipts_weekly?.filter(x => x.currency === 'KRW').reduce((n, x) => n + x.amount, 0) ?? null, '확정 입고 · KRW'],
    ['안전재고 미달 품목', rows ? shortages.length : null, '가용재고와 안전재고 비교 · 품목'],
    ['예상 재고 부족 품목', rows ? rows.filter(x => x.scenarios?.all_planned?.first_shortage).length : null, '계획 수요 포함 · 품목'],
    ['최초 예상 부족일', firstShortage?.date || (rows ? '부족 없음' : '미확보'), firstShortage?.name || '계획 수요 포함'],
  ]
  return <div className="fin-analysis">
    <div className="fin-metrics">{kpis.map(([label, value, sub], index) => {const tone=index===3&&value!=null?(Number(value)===0?'is-good':'is-warning'):index===4&&value!=null?(Number(value)===0?'is-good':'is-error'):index===5?(firstShortage?'is-error':rows?'is-good':'is-unknown'):metricTone(value,data?.inventory?.status);return <article className={`kpage-panel fin-metric ${tone}`} key={label}><span className="fin-metric-title"><MetricIcon type={metricIconType(label)}/>{label}</span><strong>{typeof value === 'number' ? label.includes('품목') ? number(value, 0) : money(value) : value ?? '미확보'}</strong><small>{sub} · {state(data?.inventory?.status)} · {origin(data?.inventory)}</small></article>})}</div>
    {!rows ? <section className="kpage-panel fin-panel">기준일 재고 및 구매 자료 미확보</section> : <>
      <div className="fin-row fin-row--equal"><section className="kpage-panel fin-panel"><h2>월별 확정 구매 및 입고 예정</h2><p>KRW 억원 · 입고 예정은 확정 발주 기준</p>{monthlyKrw.length ? <div className="fin-chart"><ResponsiveContainer><BarChart data={monthlyKrw}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="month"/><YAxis unit="억"/><Tooltip formatter={v => money(Number(v)*1e8)}/><Bar dataKey="amount" name="확정 구매" fill="#2563EB"/></BarChart></ResponsiveContainer></div> : <p>원화 구매 실적 미확보</p>}{(purchase?.monthly_purchases || []).filter(x=>x.currency!=='KRW').map(x=><small key={`${x.month}-${x.currency}`}>{x.month} · {x.currency} {number(x.amount,0)} · 원화 미환산</small>)}<p>당월 계획 구매 {purchase?.planned_purchases?.length ? purchase.planned_purchases.filter(x => x.month === asOf?.slice(0, 7)).map(x => `${x.currency} ${number(x.amount, 0)}`).join(' · ') : '미확보'}</p></section>
      <section className="kpage-panel fin-panel"><h2>향후 입고 일정</h2>{purchase?.expected_receipts_weekly?.length ? purchase.expected_receipts_weekly.map(x => <p key={`${x.week_start}-${x.currency}`}>{x.week_start} 주 · {x.currency} {number(x.amount, 0)}</p>) : <p>확정 입고 일정 미확보</p>}<p>예정 수량은 품목별 표에서 각 단위로 확인합니다.</p></section></div>
      <section className="kpage-panel fin-panel"><h2>품목별 현재 재고</h2><div className="fin-standard"><table><thead><tr><th>품목</th><th>현재고</th><th>예약</th><th>가용</th><th>안전재고</th><th>확정 입고</th><th>상태</th></tr></thead><tbody>{rows.map(x => <tr key={x.material_id} className={x.available_qty<0?'kpi-row-risk':x.safety_shortage_qty>0?'kpi-row-warning':''}><td>{x.material_name}</td><td>{number(x.on_hand_qty)} {x.unit}</td><td>{number(x.reserved_qty)} {x.unit}</td><td>{number(x.available_qty)} {x.unit}</td><td>{number(x.safety_stock_qty)} {x.unit}</td><td>{number(x.expected_receipts.reduce((n, r) => n + Number(r.expected_qty), 0))} {x.unit}</td><td>{x.available_qty < 0 ? '실재고 부족' : x.safety_shortage_qty > 0 ? '안전재고 미달' : '기준 충족'}</td></tr>)}</tbody></table></div></section>
      <div className="fin-row fin-row--equal"><section className="kpage-panel fin-panel"><h2>13주 재고 전망</h2><p>전망은 총현재고에서 시작합니다. 예약량은 총현재고에 포함되어 있으며 이후 연결된 BOM 생산계획 시점에 소요량으로 반영됩니다. 기준 현재고 {number(chosen?.on_hand_qty)} {chosen?.unit} · 현재 예약 {number(chosen?.reserved_qty)} {chosen?.unit} · 가용 {number(chosen?.available_qty)} {chosen?.unit}</p><p><label>품목 <select value={chosen?.material_id || ''} onChange={e => setSelected(e.target.value)}>{rows.map(x => <option key={x.material_id} value={x.material_id}>{x.material_name}</option>)}</select></label> <label>수요 범위 <select value={scope} onChange={e => setScope(e.target.value)}><option value="confirmed">확정 수요</option><option value="all_planned">계획 수요 포함</option></select></label></p>{forecast?.trajectory?.length ? <><div className="fin-chart"><ResponsiveContainer><LineChart data={[{date:asOf,balance:chosen.on_hand_qty},...forecast.trajectory]}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="date"/><YAxis/><Tooltip/><ReferenceLine y={0} stroke="#DC2626"/><ReferenceLine y={chosen.safety_stock_qty} stroke="#D97706" strokeDasharray="5 4" label="안전재고"/><Line dataKey="balance" name={`예상 총재고 · ${chosen.material_name} (${chosen.unit})`} stroke="#2563EB"/></LineChart></ResponsiveContainer></div><p>첫 안전재고 미달 {forecast.trajectory.find(x => x.balance < chosen.safety_stock_qty)?.date || '전망 내 없음'} · 첫 실제 부족 {forecast.first_shortage?.date || '전망 내 없음'} · 부족량 {forecast.first_shortage ? `${number(forecast.first_shortage.shortage_qty)} ${chosen.unit}` : '없음'}</p></> : <p>전망 구간 자료 미확보</p>}</section>
      <section className="kpage-panel fin-panel"><h2>구매 의사결정</h2><p>계획 수요 포함 · 구매단위 수량 및 KRW 추정비용 · 공급 단가/리드타임 원천에 한함</p><div className="fin-standard"><table><thead><tr><th>품목</th><th>첫 부족일·부족량</th><th>최대 부족 해소량</th><th>부족 해소 발주량</th><th>안전재고 회복 총량</th><th>예상 비용</th><th>권장 발주일·상태</th><th>근거</th></tr></thead><tbody>{rows.map(x => {const d=x.scenarios?.all_planned;const price=x.purchase_price_history.filter(p=>p.currency==='KRW'&&p.unit===x.purchase_unit&&p.unit_price!=null).sort((a,b)=>b.date.localeCompare(a.date))[0];const supplier=purchase?.supplier_purchases?.find(s=>s.supplier_id===x.supplier_id)?.supplier_name;const orderDate=d?.first_shortage&&x.lead_days!=null?new Date(new Date(`${d.first_shortage.date}T00:00:00Z`).getTime()-x.lead_days*86400000).toISOString().slice(0,10):null;const overdue=orderDate&&orderDate<asOf;const shortage=d?.first_shortage;return <tr key={x.material_id} className={shortage?'kpi-row-risk':''}><td><strong>{x.material_name}</strong><small>{x.material_id} · 공급업체 {supplier||'미확보'}</small></td><td>{shortage?`${shortage.date} · ${number(shortage.shortage_qty)} ${x.unit}`:'전망 내 부족 없음'}</td><td>{number(d?.maximum_shortage_qty)} {x.unit}</td><td>{number(d?.purchase_required_qty)} {x.purchase_unit}<small>{number(x.pack_size)} 단위 올림</small></td><td>{number(d?.safety_stock_top_up_qty)} {x.unit}<small>부족 해소 발주량에 더하지 않는 총 회복량</small></td><td>{price?money(price.unit_price*d.purchase_required_qty):'미확보'}<small>{price?`${number(price.unit_price,0)}원/${price.unit} · ${price.date} 발주 이력`:'구매단가 원천 미확보'}</small></td><td>{orderDate||'미확보'}<small className={overdue?'kpi-text-risk':''}>{overdue?'권장일 경과':shortage&&x.lead_days==null?'리드타임 미확보':shortage&&x.material_id==='M02'?'긴급 조달 검토':'공급 리드타임 기준'}</small></td><td>리드타임 {x.lead_days==null?'미확보':`${x.lead_days}일`}<small>{d?.assumption}</small></td></tr>})}</tbody></table></div><small>M02 계산 기준: 최대 부족량은 부족 해소량, 구매 발주량은 구매 단위 올림, 안전재고 회복 총량은 별도 기준이며 서로 더하지 않습니다. 전망은 총현재고에서 시작해 연결된 예약 수요를 계획일에 한 번 반영합니다.</small></section></div>
      <section className="kpage-panel fin-panel"><h2>주요 공급업체 구매액</h2><p>확정 발주 집계 기간 {supplierPeriod} · 통화별 분리</p>{supplierKrw.length?<div className="fin-chart"><ResponsiveContainer><BarChart data={supplierKrw} layout="vertical" margin={{left:12,right:20}}><CartesianGrid horizontal={false} stroke="#E2E8F0"/><XAxis type="number" unit="억"/><YAxis type="category" dataKey="name" width={120}/><Tooltip formatter={v=>money(Number(v)*1e8)}/><Bar dataKey="amount" name="원화 구매액" fill="#14B8A6" maxBarSize={24}/></BarChart></ResponsiveContainer></div>:<p>공급업체별 원화 구매 자료 미확보</p>}{(purchase?.supplier_purchases||[]).filter(x=>x.currency!=='KRW').map(x=><p key={`${x.supplier_id}-${x.currency}`}>{x.supplier_name||x.supplier_id} · {x.currency} {number(x.amount,0)} · 기간 {supplierPeriod} · 원화 미환산</p>)}</section>
    </>}
  </div>
}

export function LiquidityAnalysis({ data, goals, asOf }) {
  const [scenario, setScenario] = useState('base')
  const names = { confirmed: '확정 거래', base: '기본 전망', investment: '투자 포함', fx: '외화 포함' }
  const fxBlock = data?.integrated_impacts?.cash_flow_with_fx?.base
  const fxCash = fxBlock?.scenarios?.['+0%'] || fxBlock?.scenarios?.['0%']
  const forecast = scenario === 'fx' ? fxCash : data?.cash_flow?.[scenario]?.value
  const status = scenario === 'fx' ? fxCash?.status || fxBlock?.status : data?.cash_flow?.[scenario]?.status
  const liquidity = data?.liquidity?.value
  const receivables = liquidity?.receivables
  const payables = liquidity?.payables
  const loans = liquidity?.loans || []
  const rate = data?.external_environment?.exchange_rates?.find(row => row.currency_pair === 'USD/KRW')
  const minimumCash = goals?.minimum_operating_cash?.value
  const cashBelowZero = forecast?.daily?.filter(row => row.balance < 0) || []
  const cashBelowGoal = forecast?.daily?.filter(row => minimumCash != null && row.balance < minimumCash && row.balance >= 0) || []
  const firstDate = date => date || (forecast ? '해당 없음' : '미확보')
  const metricCards = [
    ['현재 가용 현금', forecast?.daily?.[0]?.balance, `${asOf} 기준 · KRW · ${origin(data?.cash_flow?.[scenario])}`],
    ['최소 운영자금 목표', minimumCash, minimumCash == null ? '기업 목표 미설정' : '기업 설정 목표 · KRW'],
    ['13주 최저 잔액', forecast?.minimum_balance, `${names[scenario]} · KRW · ${state(status)}`],
    ['추가 필요 유동성', forecast?.required_liquidity, '최소 운영자금 목표 유지 필요액 · KRW'],
    ['최초 운영자금 미달일', firstDate(forecast?.first_below_minimum), '최소 운영자금 목표 기준'],
    ['최초 현금 부족일', firstDate(forecast?.first_cash_shortage), '현금 잔액 0원 기준'],
  ]
  const rateScenario = data?.integrated_impacts?.fx?.sensitivity || []
  const fxRate = data?.external_environment?.exchange_rates?.find(row => row.currency_pair === 'USD/KRW')
  const fxRows = data?.foreign_exposure?.value?.currencies || []
  const dateBalance = date => forecast?.daily?.find(row => row.date === date)?.balance
  const overdueCount = (receivables?.overdue_items?.length || 0) + (payables?.overdue_items?.length || 0)
  const issues = []
  if (forecast?.first_cash_shortage) issues.push({ date: forecast.first_below_minimum || forecast.first_cash_shortage, text: `현금 부족 예상 ${forecast.first_cash_shortage} · 추가 필요 ${money(forecast.required_liquidity)}` })
  for (const loan of loans) for (const item of loan.schedules || []) if (Number(item.principal_due) > 0 || Number(item.interest_due) > 0) {
    issues.push({ date: item.due_date, text: `대출 상환 예정 · 원금 ${money(item.principal_due)} · 이자 ${money(item.interest_due)}` })
  }
  if (overdueCount) issues.push({ date: asOf, text: `기준일 현재 연체 채권·채무 ${overdueCount}건` })
  if (!data) return <div className="fin-analysis"><section className="kpage-panel fin-panel">자금·유동성 자료 미확보</section></div>

  const renderSchedule = (kind, schedule) => <section className="kpage-panel fin-panel">
    <h2>{kind === 'ar' ? '매출채권 회수' : '매입채무 지급'}</h2>
    <p>재무상 잔액과 개별 만기 일정은 서로 다른 범위일 수 있습니다. 확정 거래와 계획 거래, 통화를 구분합니다.</p>
    <p>재무상 잔액 {money(kind === 'ar' ? liquidity?.balance_sheet?.accounts_receivable_krw : liquidity?.balance_sheet?.accounts_payable_krw)} · 일정 상태 {state(schedule?.status)}</p>
    {schedule?.status === 'unavailable' ? <p>미결 잔액 일정을 제공하는 원천이 없습니다.</p> : schedule?.totals?.length ? schedule.totals.map(row => <p key={`${row.currency}-${row.status}`}>{row.status === 'confirmed' ? '확정' : '계획'} · {row.currency} {number(row.amount, 0)}</p>) : <p>기준일 미결 일정 없음 · 0</p>}
    {schedule?.aging?.length ? <div className="fin-list liq-aging">{schedule.aging.map(row => {const denom=schedule.aging.filter(x=>x.currency===row.currency&&x.status===row.status).reduce((sum,x)=>sum+Number(x.amount||0),0);return <div key={`${row.currency}-${row.status}-${row.bucket}`}><div className="fin-list-head"><span>{row.currency} · {row.status === 'confirmed' ? '확정' : '계획'} · {({ overdue: '연체', '0_30_days': '30일 이내', '31_60_days': '31~60일', '61_90_days': '61~90일', over_90_days: '90일 초과', date_unavailable: '기한 미확인' })[row.bucket]}</span><b>{number(row.amount,0)}</b></div><div className="fin-bar"><span style={{width:`${denom>0?Math.min(100,Number(row.amount)/denom*100):0}%`,background:row.bucket==='overdue'?'#DC2626':'#2563EB'}}/></div></div>})}</div> : null}
    {schedule?.items?.length ? <div className="fin-standard"><table><thead><tr><th>거래처</th><th>상태</th><th>만기</th><th>통화</th><th>잔액</th><th>구간</th></tr></thead><tbody>{schedule.items.map(row => <tr key={row.id}><td>{row.counterparty_name || row.counterparty_id || '미확인'}</td><td>{row.status === 'confirmed' ? '확정' : '계획'}</td><td>{row.due_date || '미확인'}</td><td>{row.currency}</td><td>{number(row.remaining_amount, 0)}</td><td>{({ overdue: '연체', '0_30_days': '30일 이내', '31_60_days': '31~60일', '61_90_days': '61~90일', over_90_days: '90일 초과', date_unavailable: '기한 미확인' })[row.aging_bucket]}</td></tr>)}</tbody></table></div> : <p>개별 만기 일정 미확보</p>}
    {schedule?.counterparty_concentration?.length ? <div className="fin-list"><small>상대방 집중도 · 통화 및 확정/계획별 분모</small>{[...schedule.counterparty_concentration].sort((a,b) => b.share_percent-a.share_percent).slice(0,3).map(row => <div key={`${row.counterparty_id}-${row.currency}-${row.status}`}><div className="fin-list-head"><strong>{row.counterparty_name}</strong><b>{number(row.share_percent)}%</b></div><div className="fin-bar"><span style={{width:`${Math.min(100,Math.max(0,row.share_percent||0))}%`,background:'#2563EB'}}/></div><small>{row.status==='confirmed'?'확정':'계획'} · {row.currency} {number(row.amount,0)}</small></div>)}</div> : null}
  </section>

  return <div className="fin-analysis">
    <div className="fin-metrics">{metricCards.map(([label, value, sub], index) => { const tone = index === 0 ? cashTone(value, minimumCash) : index === 2 ? cashTone(value, minimumCash) : index === 3 && value != null ? goalTone(value, 0, 'lte') : index === 4 ? forecast ? forecast.first_below_minimum ? 'is-warning' : 'is-good' : 'is-unknown' : index === 5 ? forecast ? forecast.first_cash_shortage ? 'is-error' : 'is-good' : 'is-unknown' : metricTone(value,status); return <article className={`kpage-panel fin-metric ${tone}`} key={label}><span className="fin-metric-title"><MetricIcon type={metricIconType(label)}/>{label}</span><strong>{typeof value === 'number' ? label.includes('일') ? value : money(value) : value ?? '미확보'}</strong><small>{sub}</small></article>})}</div>
    <section className="kpage-panel fin-panel"><div className="liq-scenario-head"><div><h2>13주 현금흐름 전망</h2><p>분석 기준일 {asOf} · 일말 잔액 · 현재 현금과 전망 잔액을 구분합니다.</p></div><div className="liq-scenarios" role="group" aria-label="현금 전망 시나리오">{Object.entries(names).map(([key,label]) => <button key={key} type="button" aria-pressed={scenario===key} onClick={() => setScenario(key)}>{label}</button>)}</div></div>
      {forecast?.daily?.length ? <><p>최저 잔액 {money(forecast.minimum_balance)} · 발생일 {forecast.daily.find(row => row.balance === forecast.minimum_balance)?.date || '미확보'} · {names[scenario]} · {state(status)}</p><div className="fin-chart"><ResponsiveContainer><LineChart data={forecast.daily.map(row => ({...row,balanceEok:Number(row.balance)/1e8}))}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="date" minTickGap={30}/>{cashBelowGoal.length>0 && <ReferenceArea x1={cashBelowGoal[0].date} x2={cashBelowGoal.at(-1).date} y1={0} y2={minimumCash/1e8} fill="#FDE68A" fillOpacity={0.3}/>}{cashBelowZero.length>0 && <ReferenceArea x1={cashBelowZero[0].date} x2={cashBelowZero.at(-1).date} y1={Math.min(...cashBelowZero.map(row=>row.balance/1e8))} y2={0} fill="#FCA5A5" fillOpacity={0.25}/>}<YAxis unit="억"/><Tooltip formatter={value => money(Number(value)*1e8)}/><ReferenceLine y={0} stroke="#DC2626" label="현금 0원"/>{minimumCash != null && <ReferenceLine y={minimumCash/1e8} stroke="#D97706" strokeDasharray="5 4" label="최소 운영자금"/>}<Line dataKey="balanceEok" name="예상 현금 잔액" stroke="#2563EB" dot={false}/></LineChart></ResponsiveContainer></div><p>추가 필요 유동성은 선택 전망의 최저 잔액에서도 최소 운영자금 목표를 유지하는 데 필요한 금액입니다. 최소 운영자금 미달과 현금 잔액 0원 미만은 서로 다른 기준입니다.</p>{scenario==='fx' && <p>외화 시나리오: USD/KRW {rate?.value == null ? '환율 미확보' : `${number(rate.value,2)}원`} · {rate?.source || '출처 미확보'} · 관측일 {rate?.observed_at || '미확보'} · {state(rate?.status)} · 관측 환율을 기간 동안 유지한 참고 시나리오이며 미래 환율 예측이 아닙니다.</p>}</> : <p>{scenario==='fx' ? '외화 포함 전망을 사용할 수 없습니다. Finance 환율 또는 외화 시나리오 미확보.' : `선택한 ${names[scenario]} 자료 ${state(status)} · ${data?.cash_flow?.[scenario]?.limitations?.join(' · ') || ''}`}</p>}
    </section>
    {forecast?.weekly_flows?.length ? <section className="kpage-panel fin-panel"><h2>주차별 예상 유입·유출</h2><p>KRW · 선택 시나리오에서 반영된 거래 기준</p><div className="fin-chart"><ResponsiveContainer><BarChart data={forecast.weekly_flows.map(row => ({...row,inflowEok:row.inflow/1e8,outflowEok:row.outflow/1e8}))}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="week_start"/><YAxis unit="억"/><Tooltip formatter={value => money(Number(value)*1e8)}/><Legend/><Bar dataKey="inflowEok" name="유입" fill="#059669"/><Bar dataKey="outflowEok" name="유출" fill="#DC2626"/></BarChart></ResponsiveContainer></div></section> : null}
    <div className="fin-row fin-row--equal">{renderSchedule('ar',receivables)}{renderSchedule('ap',payables)}</div>
    <section className="kpage-panel fin-panel"><h2>대출·상환 일정</h2>{loans.length ? loans.map(loan => <div key={loan.loan_id}><p><strong>{loan.lender || loan.loan_id}</strong> · 잔액 {loan.currency} {number(loan.outstanding_principal,0)} · 계약 금리 {loan.annual_rate_pct == null ? '미확보' : `${number(loan.annual_rate_pct,2)}%`} · {String(loan.rate_type).includes('fixed') ? '고정금리' : '변동금리'} · 만기 {loan.maturity_date || '미확보'}</p>{(loan.schedules || []).map(item => {const beforeIndex=forecast?.daily?.findIndex(row=>row.date===item.due_date)??-1;const before=beforeIndex>0?forecast.daily[beforeIndex-1].balance:null;const after=dateBalance(item.due_date);return <p key={`${loan.loan_id}-${item.due_date}`}>{item.due_date} · 원금 {loan.currency} {number(item.principal_due,0)} · 이자 {loan.currency} {number(item.interest_due,0)} · 상환일 전망 잔액 {after==null?'기간 밖/미확보':money(after)}{before!=null?` (전일 ${money(before)})`:''}</p>})}</div>) : <p>대출 계약 및 상환 자료 미확보</p>}<p>원금 상환은 현금 유출로 반영하지만 손익 비용으로 합산하지 않습니다. 시장금리는 실제 계약 금리를 대체하지 않습니다.</p></section>
    <div className="fin-row fin-row--equal"><section className="kpage-panel fin-panel"><h2>외화 노출 및 환율 민감도</h2>{fxRows.length ? <div className="fin-standard"><table><thead><tr><th>통화</th><th>확정 수취</th><th>확정 지급</th><th>계획 수취</th><th>계획 지급</th><th>환헤지</th></tr></thead><tbody>{fxRows.map(row=><tr key={row.currency}><td>{row.currency}</td><td>{number(row.confirmed_receivable,0)}</td><td>{number(row.confirmed_payable,0)}</td><td>{number(row.planned_receivable,0)}</td><td>{number(row.planned_payable,0)}</td><td>원천 미확보</td></tr>)}</tbody></table></div> : <p>외화 계약 노출 미확보</p>}<p>Finance 관측 환율 기준의 참고 민감도이며 미래 환율 예측이 아닙니다. 금액은 통화별 원천 범위를 유지하고 외화 지급 부담과 계획 수취 실현 가정을 분리합니다.</p><p>{fxRate?.value == null ? '민감도 계산에 필요한 관측 환율 미확보' : `기준 환율 ${number(fxRate.value,2)}원 · ${fxRate.source || '출처 미확보'} · 관측일 ${fxRate.observed_at || '미확보'}${fxRate.status === 'stale' ? ` · ${fxRate.age_days ?? '기간 미확보'}일 경과 · 참고용 시나리오` : ''}`}</p>{rateScenario.length ? <div className="fin-standard"><table><thead><tr><th>환율 시나리오</th><th>USD/KRW</th><th>확정 순노출</th><th>계획 수취</th><th>계획 지급</th><th>계획 순효과</th></tr></thead><tbody>{rateScenario.flatMap(row=>Object.entries(row.by_currency||{}).map(([currency,values])=><tr key={`${row.scenario}-${currency}`}><td>{row.scenario} · {currency}</td><td>{number(row.rate,2)}원</td><td>{money(Number(values.receivable_krw||0)-Number(values.payable_krw||0))}</td><td>{money(values.planned_receivable_krw)}</td><td>{money(values.planned_payable_krw)}</td><td>{money(Number(values.planned_receivable_krw||0)-Number(values.planned_payable_krw||0))}</td></tr>))}</tbody></table></div> : <p>환율 민감도 미확보</p>}</section>
      <section className="kpage-panel fin-panel"><h2>재무 유동성 비율</h2><p>완료 재무월 {data?.financial?.period?.from?.slice(0,7) || '미확보'} · 내부 재무 원천</p><p>유동비율 {percent(data?.financial?.value?.current_ratio_percent)} · {data?.financial?.value?.current_ratio_percent==null?'유동자산 또는 유동부채 원천 미확보':'유동자산 ÷ 유동부채'} · 부채비율 {percent(data?.financial?.value?.debt_ratio_percent)} · {data?.financial?.value?.debt_ratio_percent==null?'부채 또는 자본(자산−부채) 원천 미확보':'부채 ÷ 자본'}</p><p>당좌비율 {data?.financial?.value?.quick_ratio_percent == null ? '미확보 · 현금성·단기금융·순매출채권 등 당좌자산 항목 미제공' : percent(data.financial.value.quick_ratio_percent)} · 매출채권 회수기간 미확보 · 매입채무 지급기간 미확보 · 현금전환주기 미확보</p><small>회전기간은 매출채권·매입채무 기간 평균과 신용 매출·매입액이 필요합니다. 원천 부재로 추정하지 않았습니다.</small></section></div>
    <section className="kpage-panel fin-panel"><h2>우선 확인할 자금 일정</h2>{issues.length ? issues.sort((a,b)=>(a.date||'').localeCompare(b.date||'')).slice(0,8).map((row,index)=><p key={`${row.date}-${index}`}><strong>{row.date}</strong> · {row.text}</p>) : <p>{overdueCount ? '연체 항목 확인이 필요합니다.' : '현재 원천에서 추가 경영 이슈를 산출할 근거가 없습니다.'}</p>}{forecast?.first_below_minimum && <p>자금 대응 검토 기준일은 최소 운영자금 하회 예상일 {forecast.first_below_minimum}입니다.</p>}</section>
  </div>
}

export function ProductionAnalysis({ data, goals, asOf }) {
  const production = data?.production?.value
  const [unit, setUnit] = useState('')
  if (!production) return <div className="fin-analysis"><section className="kpage-panel fin-panel"><h2>생산·품질 분석</h2><p>기준일 {asOf} · {state(data?.production?.status)} · ERP 생산 원천 자료를 확인할 수 없습니다.</p></section></div>

  const monthly = production.monthly || []
  const units = [...new Set(monthly.map(row => row.unit).filter(Boolean))]
  const selectedUnit = units.includes(unit) ? unit : units[0]
  const trend = monthly.filter(row => row.unit === selectedUnit)
  const yieldTrend = trend.filter(row => row.yield_percent != null)
  const defectTrend = trend.filter(row => row.defect_percent != null)
  const yieldDomain = yieldTrend.length ? [Math.max(0, Math.floor(Math.min(...yieldTrend.map(row=>row.yield_percent))-1)), Math.min(100, Math.ceil(Math.max(...yieldTrend.map(row=>row.yield_percent))+1))] : [0,100]
  const latest = (production.latest_completed || []).filter(row => row.unit === selectedUnit)
  const products = (production.products || []).filter(row => !selectedUnit || row.unit === selectedUnit)
  const formatUnit = rows => rows.length ? rows.map(row => `${number(row.produced_qty, 0)} ${row.unit}`).join(' · ') : '미확보'
  const formatGood = rows => rows.length && rows.every(row => row.good_qty != null) ? rows.map(row => `${number(row.good_qty, 0)} ${row.unit}`).join(' · ') : '미확보'
  const formatRate = (rows, key) => rows.length && rows.every(row => row[key] != null) ? rows.map(row => `${number(row[key])}%${rows.length > 1 ? ` (${row.unit})` : ''}`).join(' · ') : '미확보'
  const attainmentGoal = goals?.production_attainment?.value
  const yieldGoal = goals?.yield?.value
  const cards = [
    ['생산계획 달성률', formatRate(latest, 'attainment_percent'), `${production.latest_completed_month || '완료 월 미확보'} · 목표 ${attainmentGoal == null ? '미설정' : percent(attainmentGoal)}`],
    ['실제 생산량', formatUnit(latest), `${production.latest_completed_month || '완료 월 미확보'} · 품목 단위별 표시`],
    ['양품 생산량', formatGood(latest), '동일 월·제품 검사 자료 기준'],
    ['생산 수율', formatRate(latest, 'yield_percent'), `동일 검사 분모 · 목표 ${yieldGoal == null ? '미설정' : percent(yieldGoal)}`],
    ['불량률', formatRate(latest, 'defect_percent'), '불량 수량 ÷ 동일 범위 생산량'],
    ['설비 가동률', percent(production.equipment_utilization_percent), `${number(production.equipment_run_hours, 0)} / ${number(production.equipment_planned_hours, 0)}시간 · 완료 월 누계`],
  ]
  const future = (production.future_plans || []).filter(row => !selectedUnit || row.unit === selectedUnit)
  const weekly = Object.values(future.reduce((acc, row) => {
    const bucket = acc[row.week_start] || (acc[row.week_start] = { week_start: row.week_start, confirmed: 0, planned: 0 })
    bucket[row.demand_status === 'confirmed' ? 'confirmed' : 'planned'] += Number(row.planned_qty || 0)
    return acc
  }, {}))
  const equipmentGroups = [...new Set((production.equipment_monthly || []).map(row => row.equipment_group))]
  const equipmentByMonth = Object.values((production.equipment_monthly || []).reduce((acc, row) => {
    const bucket = acc[row.month] || (acc[row.month] = { month: row.month })
    bucket[row.equipment_group] = row.utilization_percent
    return acc
  }, {}))
  const equipmentLinesOverlap = equipmentGroups.length > 1 && equipmentByMonth.length > 0 && equipmentByMonth.every(row => equipmentGroups.every(group => row[group] != null) && equipmentGroups.every(group => row[group] === row[equipmentGroups[0]]))

  return <div className="fin-analysis">
    <div className="fin-metrics">{cards.map(([label, value, sub]) => { const result = latest.find(row => row.attainment_percent != null); const tone = label.includes('달성률') && result && attainmentGoal != null ? goalTone(result.attainment_percent, attainmentGoal) : label.includes('수율') && result && yieldGoal != null ? goalTone(result.yield_percent, yieldGoal) : metricTone(value==='미확보'?null:value,data?.production?.status); return <article className={`kpage-panel fin-metric ${tone}`} key={label}><span className="fin-metric-title"><MetricIcon type={metricIconType(label)}/>{label}</span><strong>{value}</strong><small>{sub} · {state(data?.production?.status)} · {origin(data?.production)}</small></article>})}</div>
    <section className="kpage-panel fin-panel"><div className="prod-heading"><div><h2>월별 생산계획 및 실적</h2><p>완료 월 기준 · 수량 축은 품목 단위별로 분리</p></div>{units.length > 1 && <label>수량 단위 <select value={selectedUnit} onChange={event => setUnit(event.target.value)}>{units.map(value => <option key={value}>{value}</option>)}</select></label>}</div>
      {trend.length ? <div className="prod-chart-grid"><div className="fin-chart"><ResponsiveContainer><BarChart data={trend}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="month"/><YAxis/><Tooltip formatter={value => `${number(value, 0)} ${selectedUnit}`}/><Legend/><Bar dataKey="planned_qty" name="계획 생산량" fill="#94A3B8"/><Bar dataKey="produced_qty" name="실제 생산량" fill="#2563EB"/></BarChart></ResponsiveContainer></div><div className="fin-chart"><ResponsiveContainer><LineChart data={trend}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="month"/><YAxis unit="%"/><Tooltip formatter={value => percent(value)}/><ReferenceLine y={attainmentGoal} stroke="#D97706" strokeDasharray="5 4" label={attainmentGoal == null ? undefined : '설정 목표'}/><Line dataKey="attainment_percent" name="계획 달성률" stroke="#2563EB"/></LineChart></ResponsiveContainer></div></div> : <p>완료 월 생산 실적 미확보</p>}
      <p>진행 중인 {production.current_month?.month || asOf?.slice(0, 7)} 월 실적: {state(production.current_month?.status)} · {production.current_month?.reason}</p>
    </section>
    <div className="fin-row fin-row--equal"><section className="kpage-panel fin-panel"><h2>제품별 생산·품질</h2><p>완료 월 누계 · 검사 범위 {production.quality_scope}</p>{products.length ? <div className="fin-standard"><table><thead><tr><th>제품</th><th>단위</th><th>계획</th><th>실적</th><th>부족 생산량</th><th>달성률/목표</th><th>양품</th><th>불량</th><th>수율/목표</th><th>불량률</th></tr></thead><tbody>{products.map(row => <tr key={row.product_id}><td>{row.product_name || row.product_id}</td><td>{row.unit || '미확인'}</td><td>{number(row.planned_qty, 0)}</td><td>{number(row.produced_qty, 0)}</td><td>{number(Math.max(0, row.planned_qty - row.produced_qty), 0)} {row.unit}</td><td>{percent(row.attainment_percent)} · {attainmentGoal == null ? '목표 미설정' : row.attainment_percent >= attainmentGoal ? '충족' : '미달'}</td><td>{number(row.good_qty, 0)}</td><td>{number(row.defect_qty, 0)}</td><td>{percent(row.yield_percent)} · {row.yield_percent == null ? '판단 불가' : yieldGoal == null ? '목표 미설정' : row.yield_percent >= yieldGoal ? '충족' : '미달'}</td><td>{percent(row.defect_percent)}</td></tr>)}</tbody></table></div> : <p>제품별 생산 자료 미확보</p>}<p>재작업 {products.map(row => `${row.product_name || row.product_id} ${number(row.rework_qty, 0)} ${row.unit}`).join(' · ') || '미확보'} · 폐기 {products.map(row => `${row.product_name || row.product_id} ${number(row.scrap_qty, 0)} ${row.unit}`).join(' · ') || '미확보'}</p></section>
      <section className="kpage-panel fin-panel"><h2>월별 수율·불량률</h2><p>같은 기간·제품의 생산 수량과 검사 수량이 일치하는 경우만 계산 · 두 차트는 가독성을 위해 다른 세로축 범위를 사용합니다.</p>{yieldTrend.length || defectTrend.length ? <div className="prod-chart-grid">{yieldTrend.length ? <div><small>생산 수율 · 확대 축 {yieldDomain[0]}~{yieldDomain[1]}%</small><div className="fin-chart"><ResponsiveContainer><LineChart data={yieldTrend}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="month"/><YAxis unit="%" domain={yieldDomain}/><Tooltip formatter={value => percent(value)}/><ReferenceLine y={yieldGoal} stroke="#D97706" strokeDasharray="5 4" label={yieldGoal == null ? undefined : '기업 목표'}/><Line dataKey="yield_percent" name="생산 수율" stroke="#059669" strokeWidth={2} dot/></LineChart></ResponsiveContainer></div></div> : <p>월별 수율 미확보</p>}{defectTrend.length ? <div><small>불량률 · 별도 축 0~{Math.max(1,Math.ceil(Math.max(...defectTrend.map(row=>row.defect_percent))+(Math.max(...defectTrend.map(row=>row.defect_percent))<2?0.5:1)))}%</small><div className="fin-chart"><ResponsiveContainer><LineChart data={defectTrend}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="month"/><YAxis unit="%" domain={[0,dataMax=>Math.max(1,Math.ceil(dataMax+(dataMax<2?0.5:1)))]}/><Tooltip formatter={value => percent(value)}/><Line dataKey="defect_percent" name="불량률" stroke="#DC2626" strokeWidth={2} dot/></LineChart></ResponsiveContainer></div></div> : <p>월별 불량률 미확보</p>}</div> : <p>동일 검사 범위의 월별 품질 자료 미확보</p>}<p>불량 원인 분류: {state(production.quality_reason_status)} · 원인별 자료가 원천에 없습니다.</p></section></div>
    <div className="fin-row fin-row--equal"><section className="kpage-panel fin-panel"><h2>설비 운영</h2><p>월별 설비 가동률 및 비가동시간 · 시간 단위</p>{equipmentLinesOverlap && <small>설비 그룹별 가동률 값이 동일해 추이선이 겹쳐 표시됩니다. 아래 값 표에서 그룹별 수치를 확인할 수 있습니다.</small>}{equipmentByMonth.length ? <div className="fin-chart"><ResponsiveContainer><LineChart data={equipmentByMonth}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="month"/><YAxis unit="%"/><Tooltip formatter={value => percent(value)}/><Legend/>{equipmentGroups.map((group, index) => <Line key={group} dataKey={group} name={group} stroke={['#2563EB','#059669','#D97706','#7C3AED'][index % 4]}/>)}</LineChart></ResponsiveContainer></div> : <p>설비별 가동 자료 미확보</p>}{(production.equipment_groups || []).map(row => <p key={row.equipment_group}>{row.equipment_group} · 계획 {number(row.planned_hours, 0)}시간 · 가동 {number(row.run_hours, 0)}시간 · 비가동 {number(row.downtime_hours, 0)}시간 · {percent(row.utilization_percent)}</p>)}<p>비가동 원인·정비 일정: 원천 미확보 · OEE 산출 불가(성능·품질 기준 자료 없음)</p></section>
      <section className="kpage-panel fin-panel"><h2>향후 13주 생산계획</h2><p>확정 수요와 계획 수요 구분 · {selectedUnit || '단위 미확인'} 기준</p>{weekly.length ? <div className="fin-chart"><ResponsiveContainer><BarChart data={weekly}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="week_start"/><YAxis/><Tooltip formatter={value => `${number(value, 0)} ${selectedUnit}`}/><Legend/><Bar dataKey="confirmed" name="확정 생산계획" fill="#2563EB"/><Bar dataKey="planned" name="계획 생산" fill="#94A3B8"/></BarChart></ResponsiveContainer></div> : <p>향후 생산계획 미확보</p>}<p>생산능력 원천이 없어 계획 실행 가능 여부는 판단하지 않습니다.</p></section></div>
    <section className="kpage-panel fin-panel"><h2>자재 부족과 생산 영향</h2>{production.material_shortage_risks?.length ? production.material_shortage_risks.map(row => <p key={row.material_id}><strong>{row.material_name || row.material_id}</strong> · 계획 수요 기준 {row.shortage_date} {number(row.shortage_qty)} {row.unit} 부족 · 영향 제품 {(row.affected_products || []).map(item => item[1] || item[0]).join(', ') || '연결 생산계획 미확보'}</p>) : <p>기존 자재 전망에서 생산계획과 연결되는 계획 수요 부족이 확인되지 않았습니다.</p>}<small>기존 구매·재고 분석의 부족 시점과 영향 계획을 재사용합니다. 별도 자재 소요량을 중복 계산하지 않습니다.</small></section>
  </div>
}

function GoalRow({ label, value, goal, unit }) {
  const target = goal?.value
  const lower = goal?.direction === 'lte'
  const ratio = value == null || target == null || Number(target) === 0 ? null : lower ? Number(value) === 0 ? null : Number(target) / Number(value) * 100 : Number(value) / Number(target) * 100
  const achieved = value != null && target != null ? lower ? Number(value) <= Number(target) : Number(value) >= Number(target) : null
  const display = v => unit === 'KRW' ? money(v) : percent(v)
  return <div className="kpage-goal"><strong>{label}</strong><span>{display(value)} <small>/ 목표 {target == null ? '미설정' : display(target)}</small></span>{ratio != null && <div className="kpage-track"><i style={{ width: `${Math.min(100, Math.max(0, ratio))}%` }} /></div>}<span>{achieved == null ? '목표 미설정 또는 자료 미확보' : achieved ? '목표 충족' : '목표 미달'}{ratio != null ? ` · ${number(ratio)}%` : ''}</span></div>
}

export default function Kpi() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const tab = TABS.some(([key]) => key === params.get('tab')) ? params.get('tab') : 'overview'
  const [data, setData] = useState(null)
  const [context, setContext] = useState(null)
  const [error, setError] = useState('')
  const [contextError, setContextError] = useState(false)
  const [loading, setLoading] = useState(true)
  const [refreshKey, setRefreshKey] = useState(0)
  const sequence = useRef(0)
  const selectedDate = params.get('as_of') || ''

  useEffect(() => {
    const id = ++sequence.current
    setLoading(true); setError('')
    const query = selectedDate ? `&as_of=${encodeURIComponent(selectedDate)}` : ''
    const path = `/api/management-analysis/summary?include_external=${tab === 'liquidity'}${query}${refreshKey ? '&refresh=true' : ''}`
    once(path, user?.company_id).then(result => {
      if (id === sequence.current) setData(result)
    }).catch(e => { if (id === sequence.current) setError(e.message) }).finally(() => { if (id === sequence.current) setLoading(false) })
    return () => { sequence.current++ }
  }, [selectedDate, user?.company_id, refreshKey, tab])

  useEffect(() => {
    let active = true
    setContextError(false)
    once('/api/company/analysis-context', user?.company_id).then(result => { if (active) setContext(result) }).catch(() => { if (active) setContextError(true) })
    return () => { active = false }
  }, [user?.company_id])

  const choose = (key, value) => { const next = new URLSearchParams(params); if (value) next.set(key, value); else next.delete(key); setParams(next) }
  const refresh = () => { requests.clear(); setRefreshKey(value => value + 1) }

  const visibleData = data?.company_id === user?.company_id ? data : null
  // 공통 대응 긴급도(관리 분석 API의 response_priority) — AI 분석·CEO 보고서와 같은 규칙.
  const rp = visibleData?.response_priority
  const DOMAIN_METRICS = {
    financial: ['operating_margin', 'revenue', 'concentration'],
    sales: ['new_orders', 'on_time_delivery', 'receivables_overdue'],
    inventory: ['material_shortage'],
    production: ['production_attainment', 'yield'],
    liquidity: ['cash', 'investment_scenario', 'fx_timing', 'receivables_overdue', 'payables_overdue'],
  }
  const domainEntry = key => {
    const list = (DOMAIN_METRICS[key] || []).map(k => rp?.metrics?.[k]).filter(Boolean)
    return list.reduce((a, b) => PRIORITY_RANK[a.level] <= PRIORITY_RANK[b.level] ? a : b, list[0] || null)
  }
  const f = visibleData?.financial?.value
  const cash = data?.cash_flow?.base?.value
  const sales = data?.sales?.value
  const inventory = data?.inventory?.value
  const production = data?.production?.value
  const goals = context?.settings?.goals || {}
  const productionByUnit = Object.values((production?.products || []).reduce((acc, row) => {
    const bucket = acc[row.unit] || (acc[row.unit] = { unit: row.unit, planned: 0, produced: 0 })
    bucket.planned += Number(row.planned_qty || 0); bucket.produced += Number(row.produced_qty || 0)
    return acc
  }, {})).map(row => ({ ...row, attainment: row.planned ? row.produced / row.planned * 100 : null }))
  const attainment = productionByUnit.length === 1 ? productionByUnit[0].attainment : null
  const attainmentDisplay = productionByUnit.length > 1 ? productionByUnit.map(row => `${row.unit}: ${percent(row.attainment)}`).join(' · ') : percent(attainment)
  const shortages = inventory?.filter(x => x.safety_shortage_qty > 0)
  const expectedShortages = inventory?.filter(x => x.scenarios?.all_planned?.first_shortage)
  // 확정 수요 부족과 계획 수요 추가 부족을 구분해 표시한다(실제 시나리오 계산 결과 기준).
  const first = inventory?.map(x => {
    const confirmed = x.scenarios?.confirmed?.first_shortage
    const planned = x.scenarios?.all_planned?.first_shortage
    return confirmed || planned ? { ...x, shortage: confirmed || planned, demand: confirmed ? '확정 수요' : '계획 수요' } : null
  }).filter(Boolean).sort((a, b) => a.shortage.date.localeCompare(b.shortage.date))[0]
  // 완료 월 기준 납기 준수율 — response_priority/1.1과 같은 평가 기준(진행 월 누적 제외).
  const asOfMonth = data?.as_of?.slice(0, 7)
  const punctualityDone = (sales?.delivery_monthly_punctuality || []).filter(x => !x.progress && (!asOfMonth || String(x.month) < asOfMonth))
  const onTimeRate = punctualityDone.length ? punctualityDone.at(-1).percent : null
  const marginDiff = f?.operating_margin_percent != null && goals.operating_margin?.value != null ? f.operating_margin_percent - goals.operating_margin.value : null
  const orderMonths = [...(sales?.monthly_confirmed || [])].filter(row => row.currency === 'KRW').sort((a, b) => a.month.localeCompare(b.month))
  const latestOrders = orderMonths.at(-1)
  const previousOrders = orderMonths.at(-2)
  const topics = [
    { tab: 'financial', label: '재무·수익성', value: percent(f?.operating_margin_percent), sub: marginDiff == null ? '목표 비교 미확보' : `목표 대비 ${number(marginDiff)}%p`, status: data?.financial, tone: goals.operating_margin?.value != null ? goalTone(f?.operating_margin_percent, goals.operating_margin.value) : metricTone(f?.operating_margin_percent,data?.financial?.status) },
    { tab: 'sales', label: '판매·수주', value: money(data?.order_backlog?.value?.KRW), sub: `30일 계약 납기 ${money(sales?.due_next_30_days?.KRW)}`, status: data?.order_backlog, tone: metricTone(data?.order_backlog?.value?.KRW,data?.order_backlog?.status) },
    { tab: 'inventory', label: '구매·재고', value: shortages ? `안전재고 미달 ${shortages.length}개` : '미확보', sub: expectedShortages == null ? '예상 부족 미확보' : expectedShortages.length ? `미래 예상 부족 ${expectedShortages.length}개 · 최초 ${first?.material_name || first?.material_id} ${first?.demand} ${first?.shortage.date}` : '미래 예상 부족 없음', status: data?.inventory, tone: !inventory?'is-unknown':first?'is-error':shortages.length?'is-warning':data?.inventory?.status==='available'?'is-good':'is-neutral' },
    { tab: 'production', label: '생산·품질', value: attainmentDisplay, sub: `완료 월 누계 · 설비 가동률 ${percent(production?.equipment_utilization_percent)}`, status: data?.production, tone: goals.production_attainment?.value != null ? goalTone(attainment,goals.production_attainment.value) : metricTone(attainment,data?.production?.status) },
    { tab: 'liquidity', label: '자금·유동성', value: money(cash?.minimum_balance), sub: `추가 유동성 ${money(cash?.required_liquidity)}`, status: data?.cash_flow?.base, tone: cashTone(cash?.minimum_balance,goals.minimum_operating_cash?.value) },
  ]
  const items = []
  if (cash?.first_cash_shortage) items.push({ tab: 'liquidity', metric: 'cash', label: '현금 부족 예상', value: `${cash.first_cash_shortage} · 추가 ${money(cash.required_liquidity)}` })
  if (canCompareCompletedOrderMonths(latestOrders, previousOrders, data?.as_of) && latestOrders.amount < previousOrders.amount) items.push({ tab: 'sales', metric: 'new_orders', label: '월별 확정 수주 감소', value: `${previousOrders.month} 대비 ${latestOrders.month} ${percent((latestOrders.amount - previousOrders.amount) / Math.abs(previousOrders.amount) * 100)}` })
  if (first) items.push({ tab: 'inventory', metric: 'material_shortage', label: `${first.material_name || '품목'} ${first.demand} 부족 예상`, value: `${first.shortage.date} · ${number(first.shortage.shortage_qty)} ${first.unit}` })
  if (marginDiff != null && marginDiff < 0) items.push({ tab: 'financial', metric: 'operating_margin', label: '영업이익률 목표 미달', value: `목표 대비 ${number(marginDiff)}%p` })
  if (attainment != null && goals.production_attainment?.value != null && attainment < goals.production_attainment.value) items.push({ tab: 'production', metric: 'production_attainment', label: '생산계획 달성률 목표 미달', value: `${percent(attainment)} · 목표 ${percent(goals.production_attainment.value)}` })
  if (onTimeRate != null && goals.on_time_delivery?.value != null && onTimeRate < goals.on_time_delivery.value) items.push({ tab: 'sales', metric: 'on_time_delivery', label: '납기 준수율 목표 미달', value: `${percent(onTimeRate)} · 목표 ${percent(goals.on_time_delivery.value)} · 최신 완료 월` })
  const customerRisk = f?.customer_concentration
  const riskTop = [...(customerRisk?.customers || [])].sort((a, b) => (b.concentration_percent ?? -Infinity) - (a.concentration_percent ?? -Infinity))[0]
  if (customerRisk?.status === 'available' && customerRisk.threshold != null && riskTop?.concentration_percent > customerRisk.threshold) items.push({ tab: 'financial', metric: 'concentration', label: '평가 기간 거래처 집중도 기준 초과', value: `${riskTop.name} ${percent(riskTop.concentration_percent)} · 기준 ${percent(customerRisk.threshold)}` })
  // 실제 대응 우선순위(공통 긴급도 등급) 순으로 정렬 — 등급이 없으면 기존 산출 순서를 유지한다.
  const itemRank = item => PRIORITY_RANK[rp?.metrics?.[item.metric]?.level] ?? PRIORITY_RANK.observe + 1
  const orderedItems = [...items].sort((a, b) => itemRank(a) - itemRank(b))

  return <div className="kpage">
    <header className="kpage-header"><div><h1>경영 KPI 분석</h1><p>{context?.company?.name || user?.company_name || '기업 정보 미확보'} · {context?.company?.industry || '업종 미확보'} · 완료 재무월 {data?.financial?.period?.from?.slice(0, 7) || '미확보'}</p></div><div className="kpage-controls"><label>분석 기준일<input type="date" value={selectedDate || data?.as_of || ''} onChange={e => choose('as_of', e.target.value)} /></label><button onClick={refresh}>새로고침</button></div></header>
    <nav className="kpage-tabs" aria-label="분석 분야">{TABS.map(([key, label]) => <button key={key} aria-current={tab === key ? 'page' : undefined} onClick={() => choose('tab', key)}>{label}</button>)}</nav>
    {loading && !data && <div className="kpage-panel">경영 분석을 불러오는 중입니다.</div>}
    {error && <div className="kpage-error">조회 오류: {error}{data && ' · 이전 결과를 표시합니다.'}</div>}
    {contextError && <div className="kpage-error">기업 목표 설정 조회 오류 · 목표 비교 불가</div>}
    {visibleData && <>
      <div className="kpage-caption">응답 기준일 {data.as_of} {selectedDate && selectedDate !== data.as_of && `· 요청 기준일 ${selectedDate}`} · 재무 {data.financial?.period?.from?.slice(0, 7) || '미확보'} 완료 월 {data.erp_snapshot_as_of && data.erp_snapshot_as_of !== data.as_of && (data.erp_source?.analysis_date_supported === false ? `· ERP 스냅샷 ${data.erp_snapshot_as_of}: 선택 기준일과 달라 미확보` : `· ERP 스냅샷 ${data.erp_snapshot_as_of} 기준 자료`)}</div>
      {tab === 'overview' ? <>
        <section className="kpage-brief"><div><small>경영 이슈 요약 · 계산 결과 기반</small><h2>{items.length ? '우선 확인할 경영 현황' : '확인 가능한 이슈가 없습니다'}</h2><p>미확보 분석은 위험 없음으로 판단하지 않습니다.</p></div><div className="kpage-brief-items">{orderedItems.slice(0, 3).map((item, i) => { const lv = rp?.metrics?.[item.metric]?.level; return <button className={lv ? `kpage-brief-item--${lv}` : undefined} key={`${item.tab}-${i}`} onClick={() => choose('tab', item.tab)}><strong>{item.label}</strong><PriorityPill entry={rp?.metrics?.[item.metric]} /><span>{item.value} →</span></button> })}</div></section>
        <div className="kpage-section-head"><h2>분야별 핵심 지표</h2><span>선택하면 분야별 분석으로 이동</span></div><div className="kpage-topics">{topics.map(x => { const pr = domainEntry(x.tab); return <button className={`kpage-topic ${pr?.level ? `kpage-topic--${pr.level}` : x.tone || statusTone(x.status?.status)}`} key={x.tab} onClick={() => choose('tab', x.tab)}><span><MetricIcon type={metricIconType(x.label)}/>{x.label} <b>↗</b></span><strong>{x.value}</strong><PriorityPill entry={pr} /><small>{x.sub}</small><small>{state(x.status?.status)} · {x.status?.generated_data === true ? '시연 데이터' : x.status?.generated_data === false ? '실제 데이터' : '출처 미확인'}</small></button> })}</div>
        <section className="kpage-panel"><h2>주요 목표 달성 현황</h2><div className="kpage-goals"><GoalRow label="매출액" value={f?.revenue} goal={goals.monthly_revenue} unit="KRW"/><GoalRow label="영업이익률" value={f?.operating_margin_percent} goal={goals.operating_margin} unit="%"/><GoalRow label="생산계획 달성률" value={attainment} goal={goals.production_attainment} unit="%"/><GoalRow label="납기 준수율" value={onTimeRate} goal={goals.on_time_delivery} unit="%"/></div></section>
        <details className="kpage-panel"><summary>기타 표준 KPI 및 데이터 상태</summary><p>완료 월 기준으로 공통 엔진이 제공하는 순이익 {money(f?.net_income)} · 순이익률 {percent(f?.net_margin_percent)} · 전월 매출 성장률 {percent(f?.revenue_mom_percent)} · 전년 매출 성장률 {percent(f?.revenue_yoy_percent)} · 부채비율 {percent(f?.debt_ratio_percent)} · 유동비율 {percent(f?.current_ratio_percent)}</p><p>비용 증가율, 제조원가, 원자재 구매비, 재고 회전율, 수출입 및 외화 결제 비중은 기준 기간과 원천 검증 후 상세 탭에 연결합니다.</p></details>
      </> : tab === 'financial' ? <FinancialAnalysis financial={data.financial} goals={goals} riskThreshold={context?.settings?.risk_thresholds?.max_customer_concentration} /> : tab === 'sales' ? <SalesAnalysis data={data} goals={goals} asOf={data.as_of} /> : tab === 'inventory' ? <InventoryAnalysis data={data} asOf={data.as_of} /> : tab === 'production' ? <ProductionAnalysis data={data} goals={goals} asOf={data.as_of} /> : tab === 'liquidity' ? <LiquidityAnalysis data={data} goals={goals} asOf={data.as_of} /> : <section className="kpage-panel kpage-detail"><h2>{TABS.find(([key]) => key === tab)?.[1]}</h2><p>상세 분석은 다음 단계에서 연결합니다. 현재 공통 분석으로 확보된 대표 지표입니다.</p><strong>{topics.find(x => x.tab === tab)?.value}</strong><p>{topics.find(x => x.tab === tab)?.sub}</p><p>상태: {state(topics.find(x => x.tab === tab)?.status?.status)}</p></section>}
      <footer className="kpage-caption">내부 KPI는 재무·ERP 원천 기준 · {data.financial?.generated_data === true ? '시연 데이터 포함' : data.financial?.generated_data === false ? '내부 실제 데이터' : '내부 출처 미확인'} · {tab === 'liquidity' ? '환율 민감도는 Finance의 관측 환율을 참고하며 외부환경 종합 분석은 포함하지 않습니다.' : '이 화면에는 Finance 외부환경 종합 분석이 포함되지 않습니다.'}</footer>
    </>}
  </div>
}
