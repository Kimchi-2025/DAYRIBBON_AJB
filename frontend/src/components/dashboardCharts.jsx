// 경영 대시보드의 순수 표현 그래프 — 대시보드와 AI 종합 경영 분석이 같은 컴포넌트를 공유한다.
// 데이터 조회는 하지 않으며, 호출하는 화면이 넘긴 값(최신 요약 또는 저장된 분석 스냅샷)만 그린다.
import React, { useId } from 'react'
import {
  Area, AreaChart, Bar, CartesianGrid, Cell, ComposedChart, Legend, Line, Pie, PieChart, ReferenceDot, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import '../pages/Dashboard.css'

export const fmt = (value, digits = 1) => value == null || !Number.isFinite(Number(value)) ? '미확보' : Number(value).toLocaleString('ko-KR', { maximumFractionDigits: digits })
export const won = (value) => value == null || !Number.isFinite(Number(value)) ? '미확보' : `${(Number(value) / 1e8).toLocaleString('ko-KR', { maximumFractionDigits: 2 })}억원`
export const moneyInEok = value => value == null ? null : Number(value) / 1e8
export const niceStep = value => { if (!(value > 0)) return 1; const power = 10 ** Math.floor(Math.log10(value)); return ([1, 2, 5, 10].find(x => x * power >= value) || 10) * power }
const statusLabel = value => ({ available: '확보', partial: '일부 확보', unavailable: '미확보', error: '조회 오류', stale: '오래된 자료', not_connected: '미연결', loading: '조회 중' }[value] || value || '상태 미확인')

export function StateTag({ status, generated }) {
  const label = generated === true ? '시연 데이터 포함' : generated === false ? '실제 데이터' : '출처 미확인'
  return <span className={`dash-state dash-state--${status || 'unknown'}`}><i aria-hidden="true" />{statusLabel(status)} · {label}</span>
}

export function ChartTip({ active, payload, label, format = won }) {
  if (!active || !payload?.length) return null
  return <div className="dash-tooltip"><strong>{label}</strong>{payload.map(item => <div key={item.dataKey}><i style={{ background: item.color }} />{item.name}: {format(item.value)}</div>)}</div>
}

export function ScenarioToggle({ options, value, onChange, label = '전망 시나리오' }) {
  return <div className="dash-scenarios" role="group" aria-label={label}>{Object.entries(options).map(([key, name]) => <button type="button" key={key} aria-pressed={value === key} onClick={() => onChange(key)}>{name}</button>)}</div>
}

// 13주 현금흐름 요약 4칸 — 최저 잔액·추가 필요 유동성·최초 운영자금 미달·최초 현금 부족
export function CashSummary({ value, minimumCashConfigured }) {
  return <div className="dash-cash-summary"><div className={value.minimum_balance < 0 ? 'cash-low' : ''}><small>최저 예상 잔액</small><strong>{won(value.minimum_balance)}</strong></div><div><small>추가 필요 유동성</small><strong>{won(value.required_liquidity)}</strong></div><div><small>최초 운영자금 미달</small><strong className="cash-date cash-warning">{!minimumCashConfigured ? '미확보' : value.first_below_minimum || '해당 없음'}</strong></div><div><small>최초 현금 부족</small><strong className={`cash-date ${value.first_cash_shortage ? 'cash-danger' : ''}`}>{value.first_cash_shortage || '해당 없음'}</strong></div></div>
}

// points: [{date, balance(억원)}] — 일별 또는 저장된 주간 잔액. 보간하지 않는다.
export function CashFlowChart({ points, name, minimumCash, className = 'dash-chart-wrap dash-cash-chart' }) {
  const uid = useId().replace(/:/g, '')
  const low = points.length ? points.reduce((min, row) => row.balance < min.balance ? row : min) : null
  const max = points.length ? Math.max(0, Number(minimumCash || 0) / 1e8, ...points.map(row => row.balance)) : 0
  const min = points.length ? Math.min(0, ...points.map(row => row.balance)) : 0
  const step = niceStep((max - min) / 6)
  const domainMin = Math.floor(min / step) * step
  const domainMax = Math.max(domainMin + step, Math.ceil(max / step) * step)
  const ticks = Array.from({ length: Math.round((domainMax - domainMin) / step) + 1 }, (_, i) => Number((domainMin + i * step).toPrecision(12)))
  const zeroOffset = domainMax / (domainMax - domainMin)
  return <div className={className}><ResponsiveContainer width="100%" height="100%"><AreaChart data={points} margin={{ top: 28, right: 42, bottom: 8, left: 4 }}>
    <defs><linearGradient id={`cash-stroke-${uid}`} x1="0" y1="0" x2="0" y2="1"><stop offset={zeroOffset} stopColor="#2563EB"/><stop offset={zeroOffset} stopColor="#DC2626"/></linearGradient><linearGradient id={`cash-fill-${uid}`} x1="0" y1="0" x2="0" y2="1"><stop offset={zeroOffset} stopColor="#2563EB" stopOpacity={0.12}/><stop offset={zeroOffset} stopColor="#DC2626" stopOpacity={0.1}/></linearGradient></defs>
    <CartesianGrid stroke="#E2E8F0" vertical={false} /><XAxis dataKey="date" tickFormatter={value => value.slice(5).replace('-', '.')} tick={{ fontSize: 12, fill: '#64748B' }} tickLine={false} axisLine={false} minTickGap={35} /><YAxis domain={[domainMin, domainMax]} ticks={ticks} tick={{ fontSize: 12, fill: '#64748B' }} tickLine={false} axisLine={false} tickFormatter={value => `${fmt(value)}억`} width={52} /><Tooltip content={<ChartTip format={value => `${fmt(value, 2)}억원`} />} />
    <ReferenceLine y={0} stroke="#DC2626" strokeDasharray="4 4" label={{ value: '0원', position: 'insideTopLeft', fill: '#DC2626', fontSize: 10 }} />
    {minimumCash != null && <ReferenceLine y={Number(minimumCash) / 1e8} ifOverflow="extendDomain" stroke="#D97706" strokeDasharray="6 4" label={{ value: `최소 운영자금 ${won(minimumCash)}`, position: 'insideTopLeft', fill: '#D97706', fontSize: 10 }} />}
    <Area type="linear" dataKey="balance" name={name} stroke={`url(#cash-stroke-${uid})`} fill={`url(#cash-fill-${uid})`} strokeWidth={2.5} dot={false} activeDot={{ r: 4 }} connectNulls={false} />
    {low && <ReferenceDot x={low.date} y={low.balance} r={4} fill="#DC2626" stroke="#fff" label={{ value: `${fmt(low.balance, 2)}억`, position: 'top', fill: '#DC2626', fontSize: 11 }} />}
  </AreaChart></ResponsiveContainer></div>
}

// data: [{month, revenue(억원), operatingProfit(억원)}] — 마지막 완료 월을 진한 파란색으로 강조
export function FinancialTrendChart({ data, className = 'dash-chart-wrap dash-trend-chart' }) {
  return <div className={className}><div className="finance-axis-labels"><span>매출 (억원 · 좌)</span><span>영업이익 (억원 · 우)</span></div><ResponsiveContainer width="100%" height="100%"><ComposedChart data={data} margin={{ top: 8, right: 0, bottom: 0, left: 0 }}><CartesianGrid stroke="#E2E8F0" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 11, fill: '#64748B' }} tickFormatter={value => value.slice(2)} tickLine={false} axisLine={false} minTickGap={18} /><YAxis yAxisId="revenue" domain={[dataMin => Math.min(0, dataMin), 'auto']} tick={{ fontSize: 11, fill: '#64748B' }} tickLine={false} axisLine={false} width={42} /><YAxis yAxisId="profit" orientation="right" domain={[dataMin => Math.min(0, dataMin), 'auto']} tick={{ fontSize: 11, fill: '#64748B' }} tickLine={false} axisLine={false} width={42} /><Tooltip content={<ChartTip format={value => `${fmt(value, 2)}억원`} />} /><Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} /><Bar fill="#A9C4FA" yAxisId="revenue" dataKey="revenue" name="매출 (좌)" radius={[4, 4, 0, 0]} isAnimationActive={false}>{data.map((row, i) => <Cell key={row.month} fill={i === data.length - 1 ? '#2563EB' : '#A9C4FA'} />)}</Bar><Line yAxisId="profit" type="linear" dataKey="operatingProfit" name="영업이익 (우)" stroke="#0D9488" strokeWidth={2} dot={{ r: 2 }} connectNulls={false} isAnimationActive={false} /></ComposedChart></ResponsiveContainer></div>
}

const COST_NAMES = { materials: '원재료', labor: '인건비', other: '기타' }
const COST_ORDER = ['materials', 'labor', 'other']
export const costRows = costs => costs ? Object.entries(costs).filter(([, value]) => value != null).sort(([a], [b]) => (COST_ORDER.indexOf(a) + 1 || 99) - (COST_ORDER.indexOf(b) + 1 || 99)).map(([key, value]) => ({ name: COST_NAMES[key] || key, amount: moneyInEok(value) })) : []
const COST_COLORS = ['#2563EB', '#14B8A6', '#94A3B8']

// costs: [{name, amount(억원)}] — 원재료·인건비·기타 3항목 모두 0 이상일 때만 도넛, 아니면 금액만
export function CostDonut({ costs }) {
  const total = costs.reduce((sum, row) => sum + row.amount, 0)
  const chartable = costs.length === 3 && costs.every(row => row.amount >= 0) && total > 0
  return <><div className="finance-cost-layout">{chartable && <div className="finance-donut"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={costs} dataKey="amount" nameKey="name" innerRadius="68%" outerRadius="90%" paddingAngle={1} isAnimationActive={false}>{costs.map((row, index) => <Cell key={row.name} fill={COST_COLORS[index]} />)}</Pie><Tooltip formatter={value => [`${fmt(value, 2)}억원 · ${fmt(value / total * 100)}%`, '비용']} /></PieChart></ResponsiveContainer><div className="finance-donut-center"><small>총 비용</small><strong>{fmt(total, 2)}</strong><small>억원</small></div></div>}<div className="finance-cost-legend">{costs.map((item, index) => <div key={item.name}><span><i style={{ background: COST_COLORS[index] }} />{item.name}</span><b>{fmt(item.amount, 2)}억</b><small>{chartable ? `${fmt(item.amount / total * 100)}%` : '비율 미산출'}</small></div>)}</div></div>{!chartable && <p className="finance-note">비용 전체 항목이 없거나 음수 또는 합계가 0이어서 금액만 표시합니다.</p>}</>
}

// 제품별 수익률 또는 거래처 매출 비중 가로 막대(대시보드 동일 표현)
export function RankingBars({ view, products = [], customers = [], customerLimit, showCustomerRevenue = false, amountLabel = '매출', customerNote }) {
  const marginScale = niceStep(Math.max(1, ...products.map(row => Math.abs(row.margin_percent ?? 0))))
  const hasNegativeMargin = products.some(row => row.margin_percent < 0)
  return <><div className="finance-ranking">{(view === 'products' ? products : customers.slice(0, 5)).map((row, index) => { const val = view === 'products' ? row.margin_percent : row.concentration_percent; const exceed = view === 'customers' && customerLimit != null && val != null && val > customerLimit; const width = val == null ? 0 : Math.min(100, Math.abs(val) / (view === 'products' ? marginScale : 100) * (hasNegativeMargin && view === 'products' ? 50 : 100)); return <div className="finance-rank-row" key={`${row.name}-${index}`}><div className="finance-rank-title"><strong title={row.name}>{view === 'customers' && `${index + 1}. `}{row.name}</strong><b className={exceed ? 'finance-exceed' : ''}>{val == null ? '미산출' : `${fmt(val)}%`}</b></div><div className={`finance-rank-track ${view === 'products' && hasNegativeMargin ? 'finance-rank-track--signed' : ''}`}>{val != null && <span style={{ width: `${width}%`, left: view === 'products' && hasNegativeMargin ? val < 0 ? `${50 - width}%` : '50%' : '0', background: view === 'products' ? val < 0 ? '#DC2626' : '#14B8A6' : exceed ? '#D97706' : '#2563EB' }} />}</div>{view === 'products' && <small>매출 {won(row.revenue)}</small>}{view === 'customers' && showCustomerRevenue && row.revenue != null && <small>{amountLabel} {won(row.revenue)}</small>}</div> })}</div><p className="finance-note">{view === 'products' ? `수익률 공통 범위 ${hasNegativeMargin ? `−${fmt(marginScale)}% ~ ` : '0 ~ '}${fmt(marginScale)}%` : customerNote || `최대 비중 ${customers[0]?.concentration_percent == null ? '미확보' : `${fmt(customers[0].concentration_percent)}%`} · 설정 기준 ${customerLimit == null ? '미설정' : `${fmt(customerLimit)}%`} (기준 기간 확인 필요)`}</p></>
}
