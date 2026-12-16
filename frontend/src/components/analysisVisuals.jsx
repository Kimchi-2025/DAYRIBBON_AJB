// AI 종합 경영 분석 전용 그래프 — 저장된 AnalysisResult의 불변 Context 스냅샷(registry)만 사용한다.
// 최신 대시보드 API를 호출하지 않으며, 저장되지 않은 시계열은 보간·추정하지 않고 누락 사유를 표시한다.
import React, { useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, Cell, ComposedChart, LabelList, Legend, Line, LineChart, ReferenceArea, ReferenceDot, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { CashFlowChart, CashSummary, CostDonut, FinancialTrendChart, RankingBars, ScenarioToggle, StateTag, costRows, fmt, moneyInEok, won } from './dashboardCharts'

const AXIS = { fontSize: 11, fill: '#64748B' }
const C = { blue: '#2563EB', blueSoft: '#A9C4FA', teal: '#0D9488', tealSoft: '#14B8A6', orange: '#D97706', red: '#DC2626', gray: '#94A3B8', grayLight: '#CBD5E1', navy: '#1E3A6B' }
const wonFull = v => v == null || !Number.isFinite(Number(v)) ? '미확보' : `${Math.round(Number(v)).toLocaleString('ko-KR')}원`
const pct = (v, d = 2) => v == null || !Number.isFinite(Number(v)) ? '미확보' : `${Number(v).toLocaleString('ko-KR', { maximumFractionDigits: d })}%`
const signed = (v, d = 2, unit = '%p') => v == null || !Number.isFinite(Number(v)) ? '-' : `${Number(v) > 0 ? '+' : ''}${Number(v).toLocaleString('ko-KR', { maximumFractionDigits: d })}${unit}`
const qty = (v, unit) => v == null ? '미확보' : `${Number(v).toLocaleString('ko-KR', { maximumFractionDigits: 3 })}${unit ? ` ${unit}` : ''}`
const shortDate = v => String(v || '').slice(5).replace('-', '.')
const monthLabel = v => { const [y, m] = String(v || '').split('-'); return y && m ? `${y.slice(2)}.${m}` : v }

// ───────────────────────── 스냅샷 데이터 정규화 ─────────────────────────
export function snapshotData(result) {
  const tables = result?.table_registry || []
  const charts = result?.chart_registry || []
  const evidence = result?.evidence_registry || []
  const table = key => tables.find(t => t.id === `table:${key}`)
  const chart = id => charts.find(c => c.id === id)
  const ev = key => evidence.find(e => e.name === key)
  const asOf = result?.as_of || result?.snapshot_as_of || ''
  return {
    asOf, asOfMonth: asOf.slice(0, 7), goals: result?.goals || null, thresholds: result?.risk_thresholds || null,
    financial: table('financial')?.data, sales: table('sales')?.data, inventory: table('inventory')?.data,
    production: table('production')?.data, liquidity: table('liquidity')?.data, foreign: table('foreign_exposure')?.data,
    cash: table('cash_flow')?.data, external: table('external_environment')?.data, backlog: table('order_backlog')?.data,
    financialPeriod: result?.financial_period, erpSnapshot: result?.erp_source?.erp_snapshot_as_of, erpGenerated: result?.erp_source?.generated_data,
    table, chart, ev, charts,
  }
}
// 근거 항목에 시연 여부가 기록되지 않은 ERP 원천은 저장된 ERP 출처 메타데이터(generated_data)를 따른다.
const evMeta = (d, key) => { const e = d.ev(key); if (!e) return null; const erp = [].concat(e.source || []).includes('ERP') || String(e.id).includes('ERP'); return { status: e.status, generated: e.generated_data ?? (erp ? d.erpGenerated : null), id: e.id, period: e.period, source: e.source } }
const periodText = p => !p ? '' : typeof p === 'string' ? p : [p.from || p.start, p.to || p.end].filter(Boolean).join(' ~ ')

/* 공통 대응 긴급도(백엔드 response_priority) — 경영 중요도와 별개의 표시값 */
export const PRIORITY_LEVELS = {
  urgent: { label: "긴급 대응" }, priority: { label: "우선 대응" },
  attention: { label: "집중 관리" }, observe: { label: "관찰" },
  ok: { label: "정상" }, insufficient: { label: "자료 부족" },
}
export const PRIORITY_RANK = { urgent: 0, priority: 1, attention: 2, observe: 3, ok: 4, insufficient: 5 }

/* KPI 이름 → 지표 키(보고서 고정 KPI명·분석 KPI명 모두 매핑; 등급 값 자체는 백엔드 계산만 사용) */
const KPI_METRIC_PATTERNS = [
  ["cash", /13주|최저 ?현금|현금흐름/],
  ["material_shortage", /부족/],
  ["operating_margin", /영업이익률?|이익률/],
  ["receivables_overdue", /매출채권|채권 잔액|연체/],
  ["revenue", /매출/],
  ["new_orders", /신규 ?수주|수주잔고|수주/],
  ["production_attainment", /생산계획|계획 달성/],
  ["on_time_delivery", /납기/],
  ["yield", /수율/],
  ["concentration", /집중/],
]
export function kpiMetricKind(name) {
  for (const [kind, re] of KPI_METRIC_PATTERNS) if (re.test(name || "")) return kind
  return null
}
export function kpiPriority(rp, kpiName) {
  if (!rp) return null
  const direct = rp.kpis?.[kpiName]
  if (direct) return direct
  const kind = kpiMetricKind(kpiName)
  return kind ? rp.metrics?.[kind] : null
}
export function PriorityPill({ entry, className = "", showDeadline = true }) {
  if (!entry?.level) return null
  const meta = PRIORITY_LEVELS[entry.level] || PRIORITY_LEVELS.insufficient
  // 기한(deadline)과 발생 예정일(occurrence)은 다른 정보다 — 라벨로 구분해 혼동을 막는다.
  const parts = []
  if (showDeadline) {
    if (entry.deadline_passed) parts.push("즉시(기한 경과)")
    else if (entry.respond_now) parts.push(entry.deadline ? `즉시 · 기한 ${entry.deadline}` : "즉시")
    else if (entry.deadline) parts.push(`기한 ${entry.deadline}`)
    if (entry.occurrence && entry.occurrence !== entry.deadline) parts.push(`발생 ${entry.occurrence}`)
    else if (entry.occurrence && !entry.deadline) parts.push(`발생 ${entry.occurrence}`)
  }
  const when = parts.length ? ` · ${parts.join(" · ")}` : ""
  return <span className={`prio prio--${entry.level} ${className}`} title={entry.reason || ""}>
    {meta.label}{when}
  </span>
}

/* 근거 '관측·기준' — 저장된 표 데이터에서 실제 관측 기간·연결 상태를 도출(표시 전용, 원본 불변) */
export function evidenceBasisLabel(ev, getTable) {
  if (ev.observation_period) {
    const { from, to } = ev.observation_period
    return from === to ? `${from} 관측` : `${from} ~ ${to} 관측`
  }
  if (ev.link_state === "queried_no_linked_events" || ev.linked_event_count === 0)
    return "조회됨 · 연결 자료 없음"
  if (ev.name === "external_environment") {
    const dates = ((getTable?.("external_environment") || {}).indicators || [])
      .map(i => i.observation_date).filter(Boolean).sort()
    if (dates.length)
      return dates[0] === dates.at(-1) ? `${dates[0]} 관측` : `${dates[0]} ~ ${dates.at(-1)} 관측`
    return "관측일 확인 불가"
  }
  if (ev.name === "finance_event_analysis") {
    const d = getTable?.("finance_event_analysis") || {}
    if (Array.isArray(d.events)) {
      if (d.events.length === 0 && (d.status === "available" || ev.status === "available"))
        return "조회됨 · 연결 자료 없음"
      if (d.events.length > 0) return `연결 사건 ${d.events.length}건`
    }
    return typeof ev.period === "string" ? ev.period : "상태 미확인"
  }
  if (ev.name === "detected_risks")
    return `위험 평가 기준일 ${typeof ev.period === "string" ? ev.period : ""}`.trim()
  return typeof ev.period === "string" ? ev.period
    : [ev.period?.from || ev.period?.start, ev.period?.to || ev.period?.end].filter(Boolean).join(" ~ ") || null
}

// ───────────────────────── 공통 프레임 ─────────────────────────
export function ChartFrame({ title, meta, action, insight, refs = [], status, className = '', children }) {
  return <figure className={`ana-chart ${className}`}>
    <div className="ana-chart__head"><div className="min-w-0"><figcaption>{title}</figcaption>{meta && <p>{meta}</p>}</div>{action}</div>
    <div className="ana-chart__body">{children}</div>
    {insight && <p className="ana-chart__insight">{insight}</p>}
    {(refs.length > 0 || status) && <div className="ana-chart__foot">{status && <StateTag status={status.status} generated={status.generated} />}{refs.length > 0 && <details><summary>데이터 참조</summary><ul>{refs.map(r => <li key={r}><code>{r}</code></li>)}</ul><p>분석 당시 저장된 불변 스냅샷 기준 · 최신 데이터로 대체하지 않음</p></details>}</div>}
  </figure>
}

export function Unavailable({ title, reason, next, className = '' }) {
  return <div className={`ana-unavailable ${className}`}><strong>{title}</strong><p>{reason}</p>{next && <p className="ana-unavailable__next">{next}</p>}</div>
}

function Tip({ active, payload, label, rows }) {
  if (!active || !payload?.length) return null
  const row = payload[0].payload
  return <div className="dash-tooltip"><strong>{typeof label === 'string' && /^\d{4}-\d{2}/.test(label) ? label : row.label || label}</strong>{rows(row).filter(Boolean).map(([name, value, color], i) => <div key={i}>{color && <i style={{ background: color }} />}{name}: {value}</div>)}</div>
}

// ───────────────────────── A. 재무 및 수익성 ─────────────────────────
export function FinancialTrendVisual({ d, insight }) {
  const trend = d.financial?.trend || []
  if (!trend.length) return null
  const data = trend.map(row => ({ month: row.month, revenue: moneyInEok(row.revenue), operatingProfit: moneyInEok(row.operating_profit) }))
  const partial = d.financial?.current_month_full_period
  return <ChartFrame title="최근 12개월 매출·영업이익" meta={`${trend[0].month} ~ ${trend.at(-1).month} · 완료 월 확정 실적 · 억원`} insight={insight}
    refs={['chart:financial:financial.trend']} status={evMeta(d, 'financial')}>
    <FinancialTrendChart data={data} className="dash-chart-wrap dash-trend-chart ana-h-240" />
    {partial?.month && <div className="dash-period-note">{partial.month} 월 자료 {won(partial.revenue)}는 기간 미완료로 확정 실적에서 제외</div>}
  </ChartFrame>
}

export function MarginTrendVisual({ d, insight }) {
  const trend = (d.financial?.trend || []).filter(r => r.operating_margin_percent != null)
  if (trend.length < 2) return null
  const target = d.goals?.operating_margin?.value
  const data = trend.map((r, i) => ({ month: r.month, margin: Number(r.operating_margin_percent), delta: i ? Number(r.operating_margin_percent) - Number(trend[i - 1].operating_margin_percent) : null }))
  const last = data.at(-1)
  const values = data.map(r => r.margin).concat(target ?? [])
  const lo = Math.floor(Math.min(...values) - 1), hi = Math.ceil(Math.max(...values) + 1)
  const Dot = ({ cx, cy, payload }) => cx == null ? null : <circle cx={cx} cy={cy} r={payload.month === last.month ? 5 : 3} fill={target != null && payload.margin < target ? C.red : C.teal} stroke="#fff" strokeWidth={1.5} />
  return <ChartFrame title="영업이익률 추이" meta={`${data[0].month} ~ ${last.month} · 완료 월 · % · 목표 ${target == null ? '미저장' : pct(target, 1)}`}
    insight={insight || `${last.month} 영업이익률 ${pct(last.margin)} · 전월 대비 ${signed(last.delta)}${target != null ? ` · 목표 대비 ${signed(last.margin - target)}` : ''}`}
    refs={['chart:financial:financial.trend']} status={evMeta(d, 'financial')}>
    <div className="ana-h-220"><ResponsiveContainer width="100%" height="100%"><LineChart data={data} margin={{ top: 16, right: 16, bottom: 0, left: 0 }}>
      <CartesianGrid stroke="#E2E8F0" vertical={false} />
      {target != null && <ReferenceArea y1={lo} y2={target} fill={C.red} fillOpacity={0.04} />}
      <XAxis dataKey="month" tickFormatter={monthLabel} tick={AXIS} tickLine={false} axisLine={false} minTickGap={12} />
      <YAxis domain={[lo, hi]} tick={AXIS} tickLine={false} axisLine={false} width={40} tickFormatter={v => `${v}%`} />
      <Tooltip content={<Tip rows={r => [['영업이익률', pct(r.margin), C.teal], ['전월 대비', signed(r.delta)], target != null && ['목표 대비', signed(r.margin - target)]]} />} />
      {target != null && <ReferenceLine y={target} stroke={C.orange} strokeDasharray="6 4" label={{ value: `목표 ${pct(target, 1)}`, position: 'insideTopRight', fill: C.orange, fontSize: 11 }} />}
      <Line type="linear" dataKey="margin" name="영업이익률" stroke={C.teal} strokeWidth={2.2} dot={<Dot />} activeDot={{ r: 5 }} connectNulls={false} isAnimationActive={false} />
    </LineChart></ResponsiveContainer></div>
  </ChartFrame>
}

export function CostVisual({ d }) {
  const costs = costRows(d.financial?.costs)
  if (!costs.length) return null
  const prev = d.financial?.previous_month_costs
  return <ChartFrame title="비용 구성" meta={`${periodText(d.financialPeriod).slice(0, 7) || '완료 월'} · 억원 · ERP 인건비 별도 합산 없음`}
    insight={d.financial?.cost_growth_mom_percent != null ? `총비용 전월(${prev?.month || '전월'}) 대비 ${signed(d.financial.cost_growth_mom_percent, 2, '%')}` : null}
    refs={['table:financial#costs']} status={evMeta(d, 'financial')}><CostDonut costs={costs} /></ChartFrame>
}

const BRIDGE_LABELS = { revenue: '매출 변화', materials: '재료비', labor: '인건비', other_cost: '기타비용', other: '기타비용' }
export function profitBridgeSteps(bridge) {
  if (!bridge || bridge.previous_operating_profit == null || bridge.current_operating_profit == null || !bridge.contributions) return null
  const order = ['revenue', 'materials', 'labor', 'other_cost', 'other']
  const entries = Object.entries(bridge.contributions).filter(([, v]) => v != null).sort(([a], [b]) => (order.indexOf(a) + 1 || 99) - (order.indexOf(b) + 1 || 99))
  const total = entries.reduce((s, [, v]) => s + Number(v), 0)
  const start = Number(bridge.previous_operating_profit), end = Number(bridge.current_operating_profit)
  if (bridge.reconciles === false || Math.abs(start + total - end) > 1) return null
  let running = start
  const steps = [{ label: `${bridge.previous_month || '전월'} 영업이익`, kind: 'total', value: start, range: [0, start] }]
  entries.forEach(([key, value]) => { const v = Number(value); steps.push({ label: BRIDGE_LABELS[key] || key, kind: v >= 0 ? 'up' : 'down', value: v, range: [running, running + v].sort((a, b) => a - b) }); running += v })
  steps.push({ label: `${bridge.current_month || '당월'} 영업이익`, kind: 'total', value: end, range: [0, end] })
  return steps
}
export function ProfitBridgeVisual({ d, insight }) {
  const bridge = d.financial?.operating_profit_change_bridge
  const steps = profitBridgeSteps(bridge)
  if (!steps) return bridge ? <Unavailable title="전월 대비 영업이익 변화 기여도" reason="저장된 변동표의 시작값 + 기여액 합계가 종료값과 일치하지 않아 그래프를 표시하지 않습니다." /> : null
  const data = steps.map(s => ({ ...s, range: s.range.map(v => v / 1e8), tag: s.kind === 'total' ? `${fmt(s.value / 1e8, 2)}억` : `${s.value > 0 ? '+' : ''}${fmt(s.value / 1e8, 2)}억` }))
  const color = k => k === 'total' ? C.blue : k === 'up' ? C.tealSoft : C.red
  return <ChartFrame title="전월 대비 영업이익 변화 기여도" meta={`${bridge.previous_month} → ${bridge.current_month} · 억원 · 회계상 증감(인과 귀속 아님)`}
    insight={insight || `영업이익 ${signed(bridge.operating_profit_change / 1e8, 2, '억원')} · 시작값 + 기여액 합계 = 종료값 검증 완료`}
    refs={['table:financial#operating_profit_change_bridge']} status={evMeta(d, 'financial')}>
    <div className="ana-h-240"><ResponsiveContainer width="100%" height="100%"><BarChart data={data} margin={{ top: 22, right: 8, bottom: 0, left: 0 }}>
      <CartesianGrid stroke="#E2E8F0" vertical={false} />
      <XAxis dataKey="label" tick={AXIS} tickLine={false} axisLine={false} interval={0} />
      <YAxis domain={[dataMin => Math.min(0, dataMin), 'auto']} tick={AXIS} tickLine={false} axisLine={false} width={40} tickFormatter={v => `${fmt(v)}`} />
      <ReferenceLine y={0} stroke="#94A3B8" />
      <Tooltip content={<Tip rows={r => [[r.kind === 'total' ? '금액' : r.value >= 0 ? '이익 증가 요인' : '이익 감소 요인', wonFull(r.value), color(r.kind)]]} />} />
      <Bar dataKey="range" isAnimationActive={false} maxBarSize={56} radius={[3, 3, 3, 3]}>{data.map(s => <Cell key={s.label} fill={color(s.kind)} />)}<LabelList dataKey="tag" position="top" fill="#334155" fontSize={11} /></Bar>
    </BarChart></ResponsiveContainer></div>
  </ChartFrame>
}

// ───────────────────────── B. 영업 및 고객 ─────────────────────────
export function OrdersDeliveryVisual({ d, insight }) {
  const orders = (d.sales?.monthly_confirmed || []).filter(r => r.currency === 'KRW')
  const deliveries = (d.sales?.delivery_monthly || []).filter(r => r.currency === 'KRW')
  if (!orders.length && !deliveries.length) return null
  const months = [...new Set([...orders, ...deliveries].map(r => r.month))].sort()
  const data = months.map(m => ({ month: m, orders: moneyInEok(orders.find(r => r.month === m)?.amount), delivery: moneyInEok(deliveries.find(r => r.month === m)?.contract_value), progress: m === d.asOfMonth }))
  const usd = [...(d.sales?.monthly_confirmed || []), ...(d.sales?.delivery_monthly || [])].filter(r => r.currency === 'USD')
  const goal = d.goals?.new_orders?.value
  return <ChartFrame title="월별 확정 수주 및 납품 실적" meta={`${months[0]} ~ ${months.at(-1)} · 원화(KRW) · 억원 · ${d.asOfMonth} 은 ${d.asOf} 까지 누적(진행 중)`}
    insight={insight || (usd.length ? `USD 거래는 원화와 합산하지 않음 — ${usd.map(r => `${r.month} ${r.amount != null ? '수주' : '납품'} ${Number(r.amount ?? r.contract_value).toLocaleString('ko-KR')} USD`).join(' · ')}` : null)}
    refs={['chart:sales:sales.monthly_confirmed', 'chart:sales:sales.delivery_monthly']} status={evMeta(d, 'sales')}>
    <div className="ana-h-240"><ResponsiveContainer width="100%" height="100%"><BarChart data={data} margin={{ top: 12, right: 8, bottom: 0, left: 0 }} barGap={2}>
      <CartesianGrid stroke="#E2E8F0" vertical={false} />
      <XAxis dataKey="month" tickFormatter={m => `${monthLabel(m)}${m === d.asOfMonth ? ' (진행)' : ''}`} tick={AXIS} tickLine={false} axisLine={false} />
      <YAxis tick={AXIS} tickLine={false} axisLine={false} width={40} />
      <Tooltip content={<Tip rows={r => [['확정 수주', r.orders == null ? '미확보' : `${fmt(r.orders, 2)}억원`, C.blue], ['납품(계약가)', r.delivery == null ? '미확보' : `${fmt(r.delivery, 2)}억원`, C.tealSoft], r.progress && ['구분', '진행 중인 월 · 누적']]} />} />
      <Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} />
      {goal != null && <ReferenceLine y={goal / 1e8} stroke={C.orange} strokeDasharray="6 4" label={{ value: `월 수주 목표 ${won(goal)}`, position: 'insideTopRight', fill: C.orange, fontSize: 10 }} />}
      <Bar dataKey="orders" name="확정 수주" fill={C.blue} maxBarSize={22} isAnimationActive={false}>{data.map(r => <Cell key={r.month} fill={C.blue} fillOpacity={r.progress ? 0.4 : 1} />)}</Bar>
      <Bar dataKey="delivery" name="납품(계약가)" fill={C.tealSoft} maxBarSize={22} isAnimationActive={false}>{data.map(r => <Cell key={r.month} fill={C.tealSoft} fillOpacity={r.progress ? 0.4 : 1} />)}</Bar>
    </BarChart></ResponsiveContainer></div>
  </ChartFrame>
}

export function ConcentrationVisual({ d, insight, initialView = 'revenue' }) {
  const [view, setView] = useState(initialView)
  const revenue = [...(d.financial?.customers || [])].sort((a, b) => (b.concentration_percent ?? -1) - (a.concentration_percent ?? -1))
  const receivables = (d.liquidity?.receivables?.counterparty_concentration || []).filter(r => r.currency === 'KRW').map(r => ({ name: r.counterparty_name, concentration_percent: r.share_percent, revenue: r.amount }))
  if (!revenue.length && !receivables.length) return null
  const limit = d.thresholds?.max_customer_concentration?.value
  const current = view === 'revenue' && revenue.length ? revenue : receivables
  const isRevenue = current === revenue
  return <ChartFrame title="거래처 집중도" meta={isRevenue ? `${periodText(d.financialPeriod).slice(0, 7)} 완료 월 매출 기준 · 분모 = 해당 월 거래처 매출 합계` : `원화 매출채권 잔액(ERP 스냅샷 ${d.erpSnapshot || '미기록'}) · 분모 = 원화 채권 잔액 합계`}
    action={revenue.length && receivables.length ? <div className="dash-tabs ana-tabs"><button aria-pressed={view === 'revenue'} onClick={() => setView('revenue')}>매출 비중</button><button aria-pressed={view === 'receivables'} onClick={() => setView('receivables')}>채권 잔액 비중</button></div> : null}
    insight={insight || (isRevenue ? (d.thresholds?.max_customer_concentration?.period === 'rolling_3_months' ? '집중도 설정 기준은 최근 3개월 집계 기준 — 단월 비중과 직접 비교할 때 유의' : null) : '잔액 비중에는 매출 집중도 경고 기준을 적용하지 않음(집계 기준 상이)')}
    refs={[isRevenue ? 'table:financial#customers' : 'table:liquidity#receivables.counterparty_concentration']} status={evMeta(d, isRevenue ? 'financial' : 'liquidity')}>
    <RankingBars view="customers" customers={current} customerLimit={isRevenue ? limit : undefined}
      amountLabel={isRevenue ? '매출' : '채권 잔액'} showCustomerRevenue
      customerNote={isRevenue ? undefined : `매출 집중도 경고 기준(${limit == null ? '미설정' : `${fmt(limit, 0)}% · ${d.thresholds?.max_customer_concentration?.period === 'rolling_3_months' ? '3개월 집계' : '기간 미기록'}`})은 잔액 비중에 적용하지 않음`} />
  </ChartFrame>
}

export function ProductProfitVisual({ d }) {
  const products = d.financial?.products || []
  if (!products.length) return null
  return <ChartFrame title="제품별 수익성" meta={`${periodText(d.financialPeriod).slice(0, 7)} 완료 월 · 제품 수익률(제품 원가 기준) · 재무 영업이익률과 다른 지표`}
    refs={['table:financial#products']} status={evMeta(d, 'financial')}><RankingBars view="products" products={products} /></ChartFrame>
}

export function PunctualityVisual({ d, insight }) {
  const rows = d.sales?.delivery_monthly_punctuality || []
  if (!rows.length) return null
  const target = d.goals?.on_time_delivery?.value
  const data = rows.map(r => ({ ...r, progress: r.month === d.asOfMonth }))
  const total = d.sales?.delivery_on_time
  const Dot = ({ cx, cy, payload }) => cx == null ? null : <circle cx={cx} cy={cy} r={4} fill={target != null && payload.percent < target ? C.red : C.blue} fillOpacity={payload.progress ? 0.45 : 1} stroke="#fff" strokeWidth={1.5} />
  return <ChartFrame title="월별 납기 준수율" meta={`${rows[0].month} ~ ${rows.at(-1).month} · 실제 납품 건수 기준 · % · 목표 ${target == null ? '미저장' : pct(target, 0)}`}
    insight={insight || (total ? `기간 누적 ${pct(total.percent, 1)} (준수 ${total.on_time}건 / 전체 ${total.count}건, 지연 ${total.late}건) · ${d.asOfMonth}은 진행 중` : null)}
    refs={['chart:sales:sales.delivery_monthly_punctuality']} status={evMeta(d, 'sales')}>
    <div className="ana-h-220"><ResponsiveContainer width="100%" height="100%"><LineChart data={data} margin={{ top: 16, right: 16, bottom: 0, left: 0 }}>
      <CartesianGrid stroke="#E2E8F0" vertical={false} />
      <XAxis dataKey="month" tickFormatter={m => `${monthLabel(m)}${m === d.asOfMonth ? ' (진행)' : ''}`} tick={AXIS} tickLine={false} axisLine={false} />
      <YAxis domain={[0, 100]} tick={AXIS} tickLine={false} axisLine={false} width={40} tickFormatter={v => `${v}%`} />
      <Tooltip content={<Tip rows={r => [['납기 준수율', pct(r.percent, 1), C.blue], ['준수 / 전체', `${r.on_time}건 / ${r.count}건`], ['지연', `${r.late}건`], r.progress && ['구분', '진행 중인 월']]} />} />
      {target != null && <ReferenceLine y={target} stroke={C.orange} strokeDasharray="6 4" label={{ value: `목표 ${pct(target, 0)}`, position: 'insideBottomRight', fill: C.orange, fontSize: 11 }} />}
      <Line type="linear" dataKey="percent" name="납기 준수율" stroke={C.blue} strokeWidth={2.2} dot={<Dot />} connectNulls={false} isAnimationActive={false} />
    </LineChart></ResponsiveContainer></div>
  </ChartFrame>
}

// ───────────────────────── C. 구매 및 재고 ─────────────────────────
const shortageMaterials = d => (Array.isArray(d.inventory) ? d.inventory : []).filter(m => Object.values(m.scenarios || {}).some(s => Number(s?.maximum_shortage_qty) > 0))

export function InventoryTrajectoryVisual({ d, showUnavailable = false }) {
  const materials = (Array.isArray(d.inventory) ? d.inventory : []).filter(m => Object.values(m.scenarios || {}).some(s => Array.isArray(s?.trajectory) && s.trajectory.length))
  const ranked = [...materials].sort((a, b) => Number(b.scenarios?.confirmed?.maximum_shortage_qty || 0) - Number(a.scenarios?.confirmed?.maximum_shortage_qty || 0))
  const [selected, setSelected] = useState(null)
  if (!ranked.length) return showUnavailable && Array.isArray(d.inventory) ? <Unavailable title="원자재 미래 재고 전망" reason="이 분석의 저장 스냅샷에는 자재별 일자별 재고 전망(trajectory)이 포함되지 않았습니다. 최신 데이터를 끌어와 과거 분석에 삽입하지 않습니다." next="신규 AI 분석 생성 시 개선된 Context에 재고 전망이 저장되어 그래프로 표시됩니다." /> : null
  const m = ranked.find(x => x.material_id === selected) || ranked[0]
  const conf = m.scenarios?.confirmed?.trajectory || [], plan = m.scenarios?.all_planned?.trajectory || []
  const dates = [...new Set([...conf, ...plan].map(r => r.date))].sort()
  const data = dates.map(date => ({ date, confirmed: conf.find(r => r.date === date)?.balance ?? null, planned: plan.find(r => r.date === date)?.balance ?? null }))
  const first = m.scenarios?.confirmed?.first_shortage
  return <ChartFrame title={`원자재 미래 재고 전망 · ${m.material_name}`} meta={`${dates[0]} ~ ${dates.at(-1)} · ${m.unit} · 안전재고 ${qty(m.safety_stock_qty, m.unit)}`}
    action={ranked.length > 1 ? <select className="ana-select" value={m.material_id} onChange={e => setSelected(e.target.value)} aria-label="원자재 선택">{ranked.map(x => <option key={x.material_id} value={x.material_id}>{x.material_name}</option>)}</select> : null}
    insight={first ? `확정 수요 기준 최초 부족 ${first.date} · ${qty(first.shortage_qty, m.unit)} · 최대 부족 ${qty(m.scenarios.confirmed.maximum_shortage_qty, m.unit)}` : '확정 수요 기준 부족 없음'}
    refs={['table:inventory#scenarios.trajectory']} status={evMeta(d, 'inventory')}>
    <div className="ana-h-240"><ResponsiveContainer width="100%" height="100%"><LineChart data={data} margin={{ top: 16, right: 16, bottom: 0, left: 0 }}>
      <CartesianGrid stroke="#E2E8F0" vertical={false} />
      <XAxis dataKey="date" tickFormatter={shortDate} tick={AXIS} tickLine={false} axisLine={false} minTickGap={24} />
      <YAxis tick={AXIS} tickLine={false} axisLine={false} width={48} />
      <Tooltip content={<Tip rows={r => [['확정 수요', qty(r.confirmed, m.unit), C.blue], ['계획 포함', qty(r.planned, m.unit), C.gray]]} />} />
      <Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} />
      <ReferenceLine y={0} stroke={C.red} strokeDasharray="4 4" label={{ value: '재고 0', position: 'insideTopLeft', fill: C.red, fontSize: 10 }} />
      {m.safety_stock_qty != null && <ReferenceLine y={Number(m.safety_stock_qty)} stroke={C.orange} strokeDasharray="6 4" label={{ value: '안전재고', position: 'insideTopLeft', fill: C.orange, fontSize: 10 }} />}
      <Line type="stepAfter" dataKey="confirmed" name="확정 수요" stroke={C.blue} strokeWidth={2.2} dot={false} connectNulls={false} isAnimationActive={false} />
      <Line type="stepAfter" dataKey="planned" name="계획 포함" stroke={C.gray} strokeDasharray="5 3" strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
      {first && <ReferenceDot x={first.date} y={data.find(r => r.date === first.date)?.confirmed ?? 0} r={4} fill={C.red} stroke="#fff" />}
    </LineChart></ResponsiveContainer></div>
  </ChartFrame>
}

export function InventoryShortageVisual({ d, insight }) {
  const materials = shortageMaterials(d)
  if (!materials.length) return null
  const units = [...new Set(materials.map(m => m.unit))]
  return <ChartFrame title="원자재 부족량 비교" meta={`${d.asOf} 기준 전망 · 확정 수요 vs 계획 포함 · 단위별 분리(${units.join(', ')})`} insight={insight}
    refs={['table:inventory#scenarios']} status={evMeta(d, 'inventory')}>
    <div className="space-y-4">{units.map(unit => {
      const rows = materials.filter(m => m.unit === unit).map(m => ({ name: m.material_name, confirmed: Number(m.scenarios?.confirmed?.maximum_shortage_qty || 0), planned: Number(m.scenarios?.all_planned?.maximum_shortage_qty || 0) }))
      return <div key={unit}><div className="mb-1 text-[11px] font-semibold text-slate-500">최대 부족량 ({unit})</div><div style={{ height: 44 + rows.length * 48 }}><ResponsiveContainer width="100%" height="100%"><BarChart data={rows} layout="vertical" margin={{ top: 0, right: 96, bottom: 0, left: 0 }} barGap={2}>
        <CartesianGrid stroke="#E2E8F0" horizontal={false} />
        <XAxis type="number" domain={[0, 'auto']} tick={AXIS} tickLine={false} axisLine={false} />
        <YAxis type="category" dataKey="name" tick={{ ...AXIS, fill: '#334155' }} tickLine={false} axisLine={false} width={92} />
        <Tooltip content={<Tip rows={r => [['확정 수요 최대 부족', qty(r.confirmed, unit), C.red], ['계획 포함 최대 부족', qty(r.planned, unit), C.gray]]} />} cursor={{ fill: '#F1F5F9' }} />
        <Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} />
        <Bar dataKey="confirmed" name="확정 수요" fill={C.red} maxBarSize={14} isAnimationActive={false}><LabelList dataKey="confirmed" position="right" formatter={v => fmt(v, 3)} fill="#334155" fontSize={11} /></Bar>
        <Bar dataKey="planned" name="계획 포함" fill={C.gray} maxBarSize={14} isAnimationActive={false}><LabelList dataKey="planned" position="right" formatter={v => fmt(v, 3)} fill="#334155" fontSize={11} /></Bar>
      </BarChart></ResponsiveContainer></div></div>
    })}
    <table className="ana-mini-table"><thead><tr><th>자재</th><th>최초 부족(확정)</th><th>최초 부족(계획 포함)</th><th>정상 발주 필요일(확정/계획)</th><th>예정 입고</th></tr></thead><tbody>{materials.map(m => { const c = m.scenarios?.confirmed, p = m.scenarios?.all_planned; return <tr key={m.material_id}><td>{m.material_name}</td><td className={c?.first_shortage ? 'text-rose-700 font-semibold' : ''}>{c?.first_shortage ? `${c.first_shortage.date} · ${qty(c.first_shortage.shortage_qty, m.unit)}` : '없음'}</td><td>{p?.first_shortage ? `${p.first_shortage.date} · ${qty(p.first_shortage.shortage_qty, m.unit)}` : '없음'}</td><td>{(() => { const cn = c?.procurement_timing?.normal_order_needed_by, an = p?.procurement_timing?.normal_order_needed_by; if (!cn && !an) return '-'; if (cn && an && cn !== an) return <>{cn} / {an}{c?.procurement_timing?.deadline_passed ? <span className="ml-1 text-rose-700">(확정 기한 경과)</span> : ''}</>; if (!cn) return <><span className="text-slate-400">확정 수요 부족 없음</span> / {an}</>; return <>{cn}{c?.procurement_timing?.deadline_passed ? <span className="ml-1 text-rose-700">(경과)</span> : ''}</> })()}</td><td>{(m.expected_receipts || []).map(e => `${e.expected_date} ${qty(e.expected_qty, e.unit || m.unit)}`).join(', ') || '-'}</td></tr> })}</tbody></table>
    </div>
  </ChartFrame>
}

// ───────────────────────── D. 생산·품질·설비 ─────────────────────────
export function ProductionPlanVisual({ d, insight }) {
  const monthly = d.production?.monthly || []
  if (!monthly.length) return null
  const unit = monthly[0]?.unit || ''
  const current = d.production?.current_month
  return <ChartFrame title="생산계획 대비 실적" meta={`${monthly[0].month} ~ ${monthly.at(-1).month} · 완료 월 · 생산 수량(${unit})${current?.status === 'unavailable' ? ` · ${current.month} 진행 월 실적 미확정(제외)` : ''}`}
    insight={insight} refs={['chart:production:production.monthly']} status={evMeta(d, 'production')}>
    <div className="ana-h-240"><ResponsiveContainer width="100%" height="100%"><BarChart data={monthly} margin={{ top: 12, right: 8, bottom: 0, left: 0 }} barGap={2}>
      <CartesianGrid stroke="#E2E8F0" vertical={false} />
      <XAxis dataKey="month" tickFormatter={monthLabel} tick={AXIS} tickLine={false} axisLine={false} />
      <YAxis tick={AXIS} tickLine={false} axisLine={false} width={48} tickFormatter={v => Intl.NumberFormat('ko-KR', { notation: 'compact' }).format(v)} />
      <Tooltip content={<Tip rows={r => [['계획', qty(r.planned_qty, unit), C.grayLight], ['실적', qty(r.produced_qty, unit), C.blue], ['달성률', pct(r.attainment_percent)]]} />} cursor={{ fill: '#F1F5F9' }} />
      <Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} />
      <Bar dataKey="planned_qty" name="생산 계획" fill={C.grayLight} maxBarSize={22} isAnimationActive={false} />
      <Bar dataKey="produced_qty" name="생산 실적" fill={C.blue} maxBarSize={22} isAnimationActive={false}>{monthly.map(r => <Cell key={r.month} fill={r.attainment_percent < 100 ? C.blue : C.teal} />)}<LabelList dataKey="attainment_percent" position="top" formatter={v => `${fmt(v, 1)}%`} fill="#475569" fontSize={10} /></Bar>
    </BarChart></ResponsiveContainer></div>
  </ChartFrame>
}

export function ProductAttainmentVisual({ d }) {
  const products = (d.production?.products || []).filter(p => p.attainment_percent != null)
  if (!products.length) return null
  const max = Math.max(100, ...products.map(p => Number(p.attainment_percent)))
  const data = products.map(p => ({ name: p.product_name || p.product_id, value: Number(p.attainment_percent), planned: p.planned_qty, produced: p.produced_qty, unit: p.unit }))
  return <ChartFrame title="제품별 생산계획 달성률" meta={`${products[0].period_from || ''} ~ ${products[0].period_to || ''} 누적 · % · 목표 100%`}
    refs={['table:production#products']} status={evMeta(d, 'production')}>
    <div style={{ height: 40 + data.length * 44 }}><ResponsiveContainer width="100%" height="100%"><BarChart data={data} layout="vertical" margin={{ top: 4, right: 56, bottom: 0, left: 0 }}>
      <CartesianGrid stroke="#E2E8F0" horizontal={false} />
      <XAxis type="number" domain={[0, Math.ceil(max / 10) * 10]} tick={AXIS} tickLine={false} axisLine={false} tickFormatter={v => `${v}%`} />
      <YAxis type="category" dataKey="name" tick={{ ...AXIS, fill: '#334155' }} tickLine={false} axisLine={false} width={150} />
      <Tooltip content={<Tip rows={r => [['달성률', pct(r.value), r.value < 100 ? C.orange : C.teal], ['계획 / 실적', `${qty(r.planned)} / ${qty(r.produced, r.unit)}`]]} />} cursor={{ fill: '#F1F5F9' }} />
      <ReferenceLine x={100} stroke={C.navy} strokeDasharray="4 3" label={{ value: '목표 100%', position: 'top', fill: C.navy, fontSize: 10 }} />
      <Bar dataKey="value" maxBarSize={16} radius={[0, 4, 4, 0]} isAnimationActive={false}>{data.map(r => <Cell key={r.name} fill={r.value < 100 ? C.orange : C.teal} />)}<LabelList dataKey="value" position="right" formatter={v => pct(v)} fill="#334155" fontSize={11} /></Bar>
    </BarChart></ResponsiveContainer></div>
  </ChartFrame>
}

export function YieldTrendVisual({ d, insight }) {
  const monthly = (d.production?.monthly || []).filter(r => r.yield_percent != null)
  if (monthly.length < 2) return null
  const target = d.goals?.yield?.value
  const values = monthly.map(r => Number(r.yield_percent)).concat(target ?? [])
  const lo = Math.floor((Math.min(...values) - 0.3) * 2) / 2, hi = Math.ceil((Math.max(...values) + 0.3) * 2) / 2
  const Dot = ({ cx, cy, payload }) => cx == null ? null : <circle cx={cx} cy={cy} r={4} fill={target != null && payload.yield_percent < target ? C.red : C.teal} stroke="#fff" strokeWidth={1.5} />
  return <ChartFrame title="수율 추이" meta={`${monthly[0].month} ~ ${monthly.at(-1).month} · 완료 월 · % · 목표 ${target == null ? '미저장' : pct(target, 1)}`}
    insight={insight} refs={['chart:production:production.monthly']} status={evMeta(d, 'production')}>
    <div className="ana-h-220"><ResponsiveContainer width="100%" height="100%"><LineChart data={monthly} margin={{ top: 16, right: 16, bottom: 0, left: 0 }}>
      <CartesianGrid stroke="#E2E8F0" vertical={false} />
      {target != null && <ReferenceArea y1={lo} y2={target} fill={C.red} fillOpacity={0.04} />}
      <XAxis dataKey="month" tickFormatter={monthLabel} tick={AXIS} tickLine={false} axisLine={false} />
      <YAxis domain={[lo, hi]} tick={AXIS} tickLine={false} axisLine={false} width={44} tickFormatter={v => `${v}%`} />
      <Tooltip content={<Tip rows={r => [['수율', pct(r.yield_percent), C.teal], ['불량률', pct(r.defect_percent)], ['양품 / 불량', `${qty(r.good_qty)} / ${qty(r.defect_qty, r.unit)}`]]} />} />
      {target != null && <ReferenceLine y={target} stroke={C.orange} strokeDasharray="6 4" label={{ value: `목표 ${pct(target, 1)}`, position: 'insideBottomRight', fill: C.orange, fontSize: 11 }} />}
      <Line type="linear" dataKey="yield_percent" name="수율" stroke={C.teal} strokeWidth={2.2} dot={<Dot />} connectNulls={false} isAnimationActive={false} />
    </LineChart></ResponsiveContainer></div>
  </ChartFrame>
}

// ───────────────────────── E. 현금흐름 및 유동성 ─────────────────────────
const SCENARIO_NAMES = { confirmed: '확정 거래', base: '기본 전망', investment: '투자 포함', fx: '외화 포함' }
const SCENARIO_NOTES = { confirmed: '확정 원화 거래 · 외화 미반영', base: '확정·예상 거래 포함 · 외화 미반영', investment: '확정·예상 거래 및 미승인 투자 포함 · 외화 미반영', fx: '기본 전망 + 13주 내 외화 결제 · 관측 환율 불변 가정' }
const FX_PREFIX = 'chart:external_environment:external_environment.impacts.cash_flow_with_fx.base.scenarios.+0%.'
export function cashScenarios(d) {
  const out = {}
  for (const key of ['confirmed', 'base', 'investment']) {
    const summary = d.cash?.[key]
    const daily = d.chart(`chart:cash_flow:cash_flow.${key}.daily`), weekly = d.chart(`chart:cash_flow:cash_flow.${key}.weekly`)
    const series = daily || weekly
    if (!summary || !series) continue
    out[key] = { summary: { ...summary, required_liquidity: summary.additional_liquidity_required ?? summary.required_liquidity }, points: series.data, granularity: daily ? '일별' : '주간 말', ref: series.id, flows: d.chart(`chart:cash_flow:cash_flow.${key}.weekly_flows`) }
  }
  const fx = d.external?.impacts?.cash_flow_with_fx?.base?.scenarios?.['+0%']
  const fxSeries = d.chart(`${FX_PREFIX}daily`) || d.chart(`${FX_PREFIX}weekly`)
  if (fx && fxSeries) out.fx = { summary: fx, points: fxSeries.data, granularity: fxSeries.id.endsWith('daily') ? '일별' : '주간 말', ref: fxSeries.id, flows: d.chart(`${FX_PREFIX}weekly_flows`), assumption: fx.exchange_rate_assumption }
  return out
}

export function CashFlowVisual({ d, initial = 'base', insight, compact = false, hideSummary = false }) {
  const scenarios = cashScenarios(d)
  const keys = Object.keys(scenarios)
  const [scenario, setScenario] = useState(keys.includes(initial) ? initial : keys.includes('base') ? 'base' : keys[0])
  if (!keys.length) return null
  const s = scenarios[scenario] || scenarios[keys[0]]
  const minCash = d.goals?.minimum_operating_cash?.value
  const points = s.points.map(p => ({ date: p.date, balance: moneyInEok(p.balance) }))
  return <ChartFrame title="13주 현금흐름 전망" meta={`${s.granularity} 잔액 · 억원 · 분석 기준일 ${d.asOf} · ERP 스냅샷 ${d.erpSnapshot || '미기록'}`}
    action={<ScenarioToggle options={Object.fromEntries(keys.map(k => [k, SCENARIO_NAMES[k]]))} value={scenario} onChange={setScenario} />}
    insight={insight} refs={[s.ref, 'table:cash_flow']} status={evMeta(d, scenario === 'fx' ? 'external_environment' : 'cash_flow')}>
    {!compact && !hideSummary && <CashSummary value={s.summary} minimumCashConfigured={minCash != null} />}
    {compact && !hideSummary && <div className="ana-cash-strip"><span>최저 <b className={s.summary.minimum_balance < 0 ? 'text-rose-700' : ''}>{won(s.summary.minimum_balance)}</b></span><span>최초 부족 <b className={s.summary.first_cash_shortage ? 'text-rose-700' : ''}>{s.summary.first_cash_shortage || '해당 없음'}</b></span><span>운영자금 미달 <b className="text-amber-700">{minCash == null ? '미확보' : s.summary.first_below_minimum || '해당 없음'}</b></span></div>}
    <CashFlowChart points={points} name={SCENARIO_NAMES[scenario]} minimumCash={minCash} className={`dash-chart-wrap ${compact ? 'ana-h-200' : 'ana-h-240'}`} />
    <p className="ana-chart__note">{SCENARIO_NAMES[scenario]} · {s.summary.assumption && scenario !== 'fx' ? s.summary.assumption : SCENARIO_NOTES[scenario]}{s.granularity !== '일별' ? ' · 저장된 주간 말 잔액이며 일별 값으로 보간하지 않음' : ''}{scenario === 'fx' && s.assumption ? ' · 환율 불변 가정(미래 환율 전망 아님)' : ''}</p>
  </ChartFrame>
}

export function CashFlowsVisual({ d, insight }) {
  const flows = d.chart('chart:cash_flow:cash_flow.base.weekly_flows')
  if (!flows?.data?.length) return null
  const data = flows.data.map(r => ({ week: r.week_end, label: `${r.week_start} ~ ${r.week_end}`, inflow: moneyInEok(r.inflow), outflow: -moneyInEok(r.outflow), net: moneyInEok(r.net) }))
  const peak = data.reduce((m, r) => r.outflow < m.outflow ? r : m, data[0])
  return <ChartFrame title="주간 현금 유입·유출" meta={`${flows.data[0].week_start} ~ ${flows.data.at(-1).week_end} · 기본 전망 · 억원 · 유입(+) / 유출(−) · 잔액이 아닌 흐름`}
    insight={insight || `최대 유출 주간 ${peak.label} · ${fmt(-peak.outflow, 2)}억원`} refs={[flows.id]} status={evMeta(d, 'cash_flow')}>
    <div className="ana-h-240"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={data} stackOffset="sign" margin={{ top: 12, right: 8, bottom: 0, left: 0 }}>
      <CartesianGrid stroke="#E2E8F0" vertical={false} />
      <XAxis dataKey="week" tickFormatter={shortDate} tick={AXIS} tickLine={false} axisLine={false} minTickGap={8} />
      <YAxis tick={AXIS} tickLine={false} axisLine={false} width={40} />
      <ReferenceLine y={0} stroke="#94A3B8" />
      <Tooltip content={<Tip rows={r => [['유입', `${fmt(r.inflow, 2)}억원`, C.tealSoft], ['유출', `${fmt(-r.outflow, 2)}억원`, C.red], ['순현금흐름', `${fmt(r.net, 2)}억원`, C.navy]]} />} cursor={{ fill: '#F1F5F9' }} />
      <Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} />
      <Bar dataKey="inflow" name="유입" stackId="f" fill={C.tealSoft} maxBarSize={26} isAnimationActive={false} />
      <Bar dataKey="outflow" name="유출" stackId="f" fill={C.red} fillOpacity={0.75} maxBarSize={26} isAnimationActive={false} />
      <Line dataKey="net" name="순현금흐름" stroke={C.navy} strokeWidth={2} dot={{ r: 2.5 }} connectNulls={false} isAnimationActive={false} />
    </ComposedChart></ResponsiveContainer></div>
  </ChartFrame>
}

const AGING = { '0_30_days': '30일 이내', '31_60_days': '31~60일', '61_90_days': '61~90일', '91_plus_days': '91일 이상', overdue: '연체' }
export function ReceivablesVisual({ d, insight }) {
  const r = d.liquidity?.receivables
  if (!r?.aging?.length) return null
  const krw = r.aging.filter(a => a.currency === 'KRW')
  const order = Object.keys(AGING)
  const aging = krw.sort((a, b) => order.indexOf(a.bucket) - order.indexOf(b.bucket)).map(a => ({ name: AGING[a.bucket] || a.bucket, value: moneyInEok(a.amount), overdue: a.bucket === 'overdue', raw: a.amount }))
  const byCustomer = Object.values((r.overdue_items || []).filter(i => i.currency === 'KRW').reduce((acc, i) => { const k = i.counterparty_name || i.counterparty_id || '미상'; acc[k] = acc[k] || { name: k, amount: 0, earliest: i.due_date, count: 0 }; acc[k].amount += Number(i.remaining_amount || 0); acc[k].count += 1; if (i.due_date && i.due_date < acc[k].earliest) acc[k].earliest = i.due_date; return acc }, {})).sort((a, b) => b.amount - a.amount).map(x => ({ ...x, value: moneyInEok(x.amount) }))
  const others = r.aging.filter(a => a.currency !== 'KRW')
  return <ChartFrame title="매출채권 연령 및 연체 현황" meta={`${d.asOf} 기준 · 원화 채권 · 억원${others.length ? ` · 외화 ${others.map(a => `${a.currency} ${Number(a.amount).toLocaleString('ko-KR')} (${AGING[a.bucket] || a.bucket})`).join(', ')} 별도` : ''}`}
    insight={insight} refs={['table:liquidity#receivables.aging', 'table:liquidity#receivables.overdue_items']} status={evMeta(d, 'liquidity')}>
    <div className={`grid gap-4 ${byCustomer.length ? 'md:grid-cols-2' : ''}`}>
      <div><div className="mb-1 text-[11px] font-semibold text-slate-500">연령 구간별 잔액</div><div className="ana-h-200"><ResponsiveContainer width="100%" height="100%"><BarChart data={aging} margin={{ top: 18, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="#E2E8F0" vertical={false} /><XAxis dataKey="name" tick={AXIS} tickLine={false} axisLine={false} /><YAxis tick={AXIS} tickLine={false} axisLine={false} width={36} />
        <Tooltip content={<Tip rows={x => [['잔액', wonFull(x.raw), x.overdue ? C.red : C.blue]]} />} cursor={{ fill: '#F1F5F9' }} />
        <Bar dataKey="value" maxBarSize={42} radius={[4, 4, 0, 0]} isAnimationActive={false}>{aging.map(a => <Cell key={a.name} fill={a.overdue ? C.red : C.blueSoft} />)}<LabelList dataKey="value" position="top" formatter={v => `${fmt(v, 2)}억`} fill="#334155" fontSize={11} /></Bar>
      </BarChart></ResponsiveContainer></div></div>
      {byCustomer.length > 0 && <div><div className="mb-1 text-[11px] font-semibold text-slate-500">고객별 연체 잔액</div><div style={{ height: Math.max(120, 30 + byCustomer.length * 40) }}><ResponsiveContainer width="100%" height="100%"><BarChart data={byCustomer} layout="vertical" margin={{ top: 0, right: 56, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="#E2E8F0" horizontal={false} /><XAxis type="number" tick={AXIS} tickLine={false} axisLine={false} /><YAxis type="category" dataKey="name" tick={{ ...AXIS, fill: '#334155' }} tickLine={false} axisLine={false} width={150} />
        <Tooltip content={<Tip rows={x => [['연체 잔액', wonFull(x.amount), C.red], ['건수', `${x.count}건`], ['최초 만기', x.earliest || '-']]} />} cursor={{ fill: '#F1F5F9' }} />
        <Bar dataKey="value" fill={C.red} maxBarSize={16} radius={[0, 4, 4, 0]} isAnimationActive={false}><LabelList dataKey="value" position="right" formatter={v => `${fmt(v, 2)}억`} fill="#334155" fontSize={11} /></Bar>
      </BarChart></ResponsiveContainer></div></div>}
    </div>
  </ChartFrame>
}

export function FxScheduleVisual({ d, insight }) {
  const f = d.foreign
  const dated = (f?.settlements || []).filter(s => s.settlement_date && (s.side === 'receivable' || s.side === 'payable'))
  if (!dated.length) return null
  const currencies = [...new Set(dated.map(s => s.currency))]
  const undated = (f?.settlements || []).filter(s => !s.settlement_date)
  return <ChartFrame title="외화 수취·지급 일정" meta={`${d.asOf} 기준 · 통화별 원 단위(원화 환산 ${f?.exchange_rate_applied ? '적용' : '미적용'}) · 수취(+) / 지급(−)`}
    insight={insight || (undated.length ? `정산일 미정 미출하 주문 ${undated.length}건(${[...new Set(undated.map(s => s.currency))].map(c => `${c} ${undated.filter(s => s.currency === c).reduce((a, s) => a + Number(s.amount || 0), 0).toLocaleString('ko-KR')}`).join(', ')})은 일정에서 제외` : null)}
    refs={['table:foreign_exposure#settlements']} status={evMeta(d, 'foreign_exposure')}>
    {currencies.map(cur => {
      const rows = Object.values(dated.filter(s => s.currency === cur).reduce((acc, s) => { const k = s.settlement_date; acc[k] = acc[k] || { date: k, receivable: 0, payable: 0, in13: s.within_13_weeks }; if (s.side === 'receivable') acc[k].receivable += Number(s.amount); else acc[k].payable -= Number(s.amount); return acc }, {})).sort((a, b) => a.date.localeCompare(b.date))
      return <div key={cur}><div className="mb-1 text-[11px] font-semibold text-slate-500">{cur} 정산 예정</div><div className="ana-h-200"><ResponsiveContainer width="100%" height="100%"><BarChart data={rows} stackOffset="sign" margin={{ top: 18, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="#E2E8F0" vertical={false} /><XAxis dataKey="date" tick={AXIS} tickLine={false} axisLine={false} /><YAxis tick={AXIS} tickLine={false} axisLine={false} width={56} tickFormatter={v => Intl.NumberFormat('ko-KR', { notation: 'compact' }).format(v)} />
        <ReferenceLine y={0} stroke="#94A3B8" />
        <Tooltip content={<Tip rows={x => [['수취', `${x.receivable.toLocaleString('ko-KR')} ${cur}`, C.tealSoft], ['지급', `${(-x.payable).toLocaleString('ko-KR')} ${cur}`, C.red], ['13주 전망 포함', x.in13 ? '예' : '아니요(기간 밖)']]} />} cursor={{ fill: '#F1F5F9' }} />
        <Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} />
        <Bar dataKey="receivable" name="수취" stackId="x" fill={C.tealSoft} maxBarSize={36} isAnimationActive={false} />
        <Bar dataKey="payable" name="지급" stackId="x" fill={C.red} maxBarSize={36} isAnimationActive={false} />
      </BarChart></ResponsiveContainer></div></div>
    })}
  </ChartFrame>
}

// ───────────────────────── F. 외부 시장환경 ─────────────────────────
export function ExternalIndicatorsVisual({ d }) {
  const rows = d.external?.indicators || []
  if (!rows.length) return null
  return <ChartFrame title="외부 시장 지표(분석 당시 최신 관측값)" meta="Finance 관측값 · 지표별 원천 단위 · 시계열은 이 분석에 저장되지 않아 그래프 대신 표로 표시" refs={['table:external_environment#indicators']} status={evMeta(d, 'external_environment')}>
    <div className="overflow-x-auto"><table className="ana-mini-table"><thead><tr><th>지표</th><th className="text-right">관측값</th><th>단위</th><th>관측일</th><th className="text-right">직전 대비</th><th>출처</th><th>상태</th></tr></thead><tbody>{rows.map(r => <tr key={r.id}><td>{r.name === 'USD_KRW' ? '원/달러 환율' : r.name}</td><td className="text-right tabular-nums">{Number(r.value).toLocaleString('ko-KR', { maximumFractionDigits: 2 })}</td><td>{r.unit}</td><td>{r.observation_date}</td><td className={`text-right tabular-nums ${r.change_percent > 0 ? 'text-rose-700' : r.change_percent < 0 ? 'text-blue-700' : ''}`}>{signed(r.change_percent, 2, '%')}</td><td>{r.source}</td><td>{r.status === 'stale' ? <span className="text-amber-700">오래된 관측</span> : r.status}</td></tr>)}</tbody></table></div>
  </ChartFrame>
}

// ───────────────────────── 시각 자료 카탈로그 ─────────────────────────
export const VISUALS = {
  A1: { evidence: 'financial', C: FinancialTrendVisual }, A2: { evidence: 'financial', C: MarginTrendVisual }, A3: { evidence: 'financial', C: CostVisual }, A4: { evidence: 'financial', C: ProfitBridgeVisual },
  B1: { evidence: 'sales', C: OrdersDeliveryVisual }, B2: { evidence: ['financial', 'liquidity', 'sales'], C: ConcentrationVisual }, B3: { evidence: 'financial', C: ProductProfitVisual }, B4: { evidence: 'sales', C: PunctualityVisual },
  C1: { evidence: 'inventory', C: InventoryTrajectoryVisual }, C3: { evidence: 'inventory', C: InventoryShortageVisual },
  D1: { evidence: 'production', C: ProductionPlanVisual }, D2: { evidence: 'production', C: ProductAttainmentVisual }, D3: { evidence: 'production', C: YieldTrendVisual },
  E1: { evidence: 'cash_flow', C: CashFlowVisual }, E2: { evidence: 'cash_flow', C: CashFlowsVisual }, E3: { evidence: 'liquidity', C: ReceivablesVisual }, E4: { evidence: 'foreign_exposure', C: FxScheduleVisual },
  F1: { evidence: 'external_environment', C: ExternalIndicatorsVisual },
}
// 실제로 그릴 데이터가 있는지 사전 판정 — 근거 그래프가 없으면 빈 공간을 채우지 않는다.
export function hasVisual(id, d) {
  const inv = Array.isArray(d.inventory) ? d.inventory : []
  return ({
    A1: (d.financial?.trend || []).length > 0, A2: (d.financial?.trend || []).length > 1, A3: !!d.financial?.costs, A4: !!profitBridgeSteps(d.financial?.operating_profit_change_bridge),
    B1: (d.sales?.monthly_confirmed || []).length > 0, B2: (d.financial?.customers || []).length > 0 || (d.liquidity?.receivables?.counterparty_concentration || []).length > 0, B3: (d.financial?.products || []).length > 0, B4: (d.sales?.delivery_monthly_punctuality || []).length > 0,
    C1: inv.some(m => Object.values(m.scenarios || {}).some(s => s?.trajectory?.length)), C3: shortageMaterials(d).length > 0,
    D1: (d.production?.monthly || []).length > 0, D2: (d.production?.products || []).length > 0, D3: (d.production?.monthly || []).length > 1,
    E1: Object.keys(cashScenarios(d)).length > 0, E2: !!d.chart('chart:cash_flow:cash_flow.base.weekly_flows'), E3: (d.liquidity?.receivables?.aging || []).length > 0,
    E4: (d.foreign?.settlements || []).some(s => s.settlement_date), F1: (d.external?.indicators || []).length > 0,
  })[id] || false
}
export function Visual({ id, d, ...props }) {
  const V = VISUALS[id]?.C
  return V ? <V d={d} {...props} /> : null
}
