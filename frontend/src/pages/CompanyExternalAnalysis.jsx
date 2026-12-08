import React, { useEffect, useMemo, useState } from 'react'
import { api, getToken } from '../api'
import { useAuth } from '../auth'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

const SERIES_CACHE = new Map()
const ENV_REQUESTS = new Map()
const GROUPS = [
  ['fx', '외환 환경', '환율 변화와 기업 외화 수취·지급 민감도를 함께 확인합니다.'],
  ['materials', '원자재 환경', '시장 가격은 참고 지표이며 실제 구매단가와 구분합니다.'],
  ['rates', '금리·금융 환경', '시장 기준금리와 실제 대출 계약 조건을 구분합니다.'],
  ['global', '글로벌 경제 환경', '주요 교역국 거시지표입니다. 발표일 빈티지는 제공되지 않습니다.'],
  ['semiconductor', '반도체 산업 환경', '원지수와 계절조정지수를 구분하고 내부 실적과 인과를 단정하지 않습니다.'],
  ['trade', '수출입 및 공급망', '선택된 품목·교역국 시계열이며 기업 자체 수출입 실적을 뜻하지 않습니다.'],
]
const STATUS = { available: '확보', stale: '오래된 관측', partial: '일부 확보', unavailable: '미확보', insufficient_data: '비교 자료 부족', timeout: '조회 시간 초과', error: '조회 오류' }
const FREQ = { daily: '일별', weekly: '주별', monthly: '월별', quarterly: '분기별', annual: '연간' }
const DISPLAY_NAMES = { USD_KRW: '원/달러 환율', CNY_KRW: '위안/원 환율', JPY100_KRW: '100엔/원 환율', EUR_KRW: '유로/원 환율', VND100_KRW: '100동/원 환율', PCOPPUSDM: '국제 구리 기준가격', KR_SME_LOAN_RATE: '중소기업 대출금리', KR_CORPORATE_LOAN_RATE: '기업 대출금리', KR_POLICY_RATE: '한국 기준금리', GDPC1: '미국 실질 GDP', NGDPRXDCCNA: '중국 명목 GDP', KOSIS_SEMI_PRODUCTION_INDEX_SA: '반도체 생산지수 (계절조정)', KOSIS_SEMI_SHIPMENT_INDEX_SA: '반도체 출하지수 (계절조정)', KOSIS_SEMI_INVENTORY_INDEX_SA: '반도체 재고지수 (계절조정)', KOSIS_SEMI_CAPEX_PLAN: '반도체 설비투자 지표' }
const fmt = (value, digits = 2) => value == null || !Number.isFinite(Number(value)) ? '미확보' : Number(value).toLocaleString('ko-KR', { maximumFractionDigits: digits })
function displayMarketValue(value, unit = '', id = '') {
  const sourceUnit = String(unit).toLowerCase()
  if (sourceUnit.includes('billions of chained') && sourceUnit.includes('dollar')) return { value: Number(value) / 1000, unit: '조 달러 · 실질(2017년 연쇄가격)', scale: 1 / 1000 }
  if (sourceUnit.includes('millions of domestic currency')) return { value: Number(value) / 100, unit: '억 현지통화 · 명목', scale: 1 / 100 }
  if (String(id).startsWith('KOSIS_SEMI_') && /^(달러|usd)$/i.test(String(unit).trim())) return { value: Number(value) / 1e8, unit: '억 달러', scale: 1 / 1e8 }
  return { value: Number(value), unit, scale: 1 }
}
const won = value => value == null ? '미확보' : `${fmt(Number(value) / 1e8)}억원`
const pct = value => value == null ? '미확보' : `${Number(value) > 0 ? '+' : ''}${fmt(value)}%`
const statusText = status => STATUS[status] || '상태 미확인'
const exposureStatus = value => ({planned_future_demo:'계획 수취(시연)', planned_future:'계획 수취', confirmed:'확정', settled:'정산 완료'})[value] || value || '상태 미확인'
const wonCompact = value => {
  if (value == null) return '미확보'
  const amount = Number(value)
  if (Math.abs(amount) >= 100000000) return `${fmt(amount / 100000000, 2)}억원`
  if (Math.abs(amount) >= 10000) return `${fmt(amount / 10000, 1)}만원`
  return `${fmt(amount, 0)}원`
}
const rateId = option => `/api/finance/official-events/indicators/${encodeURIComponent(option)}/series`

function requestEnvironment(key, url, { revalidate = false, refresh = false } = {}) {
  const cached = ENV_REQUESTS.get(key)
  if (cached?.pending && (!refresh || cached.refresh)) return cached.promise
  if (!revalidate && !refresh && cached?.expiresAt > Date.now()) return Promise.resolve(cached.value)
  const controller = new AbortController()
  const entry = { pending: true, expiresAt: 0, value: cached?.value, refresh }
  const timeout = setTimeout(() => controller.abort(), 40000)
  entry.promise = api(refresh ? `${url}${url.includes('?') ? '&' : '?'}refresh=true` : url, { signal: controller.signal }).then(value => {
    entry.pending = false
    entry.value = value
    const failed = ['timeout', 'error'].includes(value.status)
      || ['timeout', 'error'].includes(value.trade?.status)
      || value.series?.some(row => ['timeout', 'error'].includes(row.history_status))
    entry.expiresAt = failed ? 0 : Date.now() + 300000
    return value
  }).catch(error => {
    if (ENV_REQUESTS.get(key) === entry) {
      if (cached?.value) ENV_REQUESTS.set(key, { ...cached, pending: false })
      else ENV_REQUESTS.delete(key)
    }
    throw error
  }).finally(() => clearTimeout(timeout))
  if (ENV_REQUESTS.size >= 40 && !ENV_REQUESTS.has(key)) ENV_REQUESTS.delete(ENV_REQUESTS.keys().next().value)
  ENV_REQUESTS.set(key, entry)
  return entry.promise
}

function statusClass(status) {
  return status === 'stale' || status === 'partial' ? 'border-amber-200 bg-amber-50 text-amber-800'
    : status === 'error' || status === 'timeout' ? 'border-red-200 bg-red-50 text-red-800'
      : status === 'available' ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
        : 'border-slate-200 bg-slate-50 text-slate-600'
}

function SeriesCard({ item, detailsLoading, dataDeferred = false }) {
  const rawPoints = item.points || []
  const latest = item.latest || (rawPoints.length ? { time: rawPoints.at(-1).time, value: rawPoints.at(-1).value } : null)
  const shown = displayMarketValue(latest?.value, item.unit, item.id)
  const points = rawPoints.map(point => ({ date: point.time?.slice(0, 10), value: Number(point.value) * shown.scale }))
    .filter(point => point.date && Number.isFinite(point.value))
  const comparison = item.comparison
  return <article className="rounded-xl border border-slate-200 bg-white p-4">
    <div className="flex flex-wrap items-start justify-between gap-2">
      <div className="min-w-0"><h4 className="font-semibold text-slate-900">{item.name || DISPLAY_NAMES[item.id] || '기업 관련 외부 지표'}</h4><p className="mt-1 text-xs text-slate-500">{item.source || '출처 미확보'} · {FREQ[item.frequency] || item.frequency || '주기 미확보'}</p></div>
      <span className={`rounded-full border px-2 py-1 text-xs ${statusClass(item.status)}`}>{statusText(item.status)}</span>
    </div>
    <div className="mt-3 flex flex-wrap items-baseline gap-x-3 gap-y-1"><strong className="text-xl tabular-nums text-slate-900">{fmt(shown.value, 4)}</strong><span className="text-sm text-slate-600">{shown.unit || '단위 미확보'}</span><span className="text-xs text-slate-500">관측일 {latest?.time?.slice(0, 10) || '미확보'}</span></div>
    {comparison?.status === 'available' && <p className="mt-1 text-xs text-slate-600">{comparison.period} {comparison.from_date?.slice(0, 10)} → {comparison.to_date?.slice(0, 10)} · 변화 {/percent|%/i.test(item.unit || '') ? `${fmt(comparison.change, 4)}%p` : `${fmt(comparison.change, 4)} ${item.unit || ''} · ${pct(comparison.change_percent)}`}</p>}
    {points.length > 1 && <div className="mt-3 h-44"><ResponsiveContainer><LineChart data={points} margin={{ top: 10, right: 12, bottom: 2, left: 4 }}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="date" minTickGap={28} tick={{ fontSize: 10 }}/><YAxis width={68} tick={{ fontSize: 10 }} domain={item.id?.includes('KRW') ? ['dataMin - 5', 'dataMax + 5'] : ['auto','auto']} tickFormatter={value=>fmt(value,2)}/><Tooltip formatter={value => [`${fmt(value, 4)} ${shown.unit || ''}`, item.name || DISPLAY_NAMES[item.id] || '외부 지표']} labelFormatter={label => `관측일 ${label}`}/><Line dataKey="value" name={item.name || DISPLAY_NAMES[item.id] || '외부 지표'} stroke="#2563EB" dot={false} strokeWidth={2}/></LineChart></ResponsiveContainer></div>}
    <p className="mt-2 text-xs text-slate-500">선택 이유: {item.selection_reason || item.relatedness?.reason || '기업 관련 근거 미확인'} · 관측값 기준이며 발표일 및 과거 빈티지는 제공되지 않습니다.</p>
  </article>
}

function MetricCard({ item }) {
  const latest = item.latest
  const shown = displayMarketValue(latest?.value, item.unit, item.id)
  return <article className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
    <div className="flex items-start justify-between gap-2"><p className="text-sm font-medium text-slate-600">{item.name || DISPLAY_NAMES[item.id] || '기업 관련 외부 지표'}</p><span className={`rounded-full border px-2 py-0.5 text-[11px] ${statusClass(item.status)}`}>{statusText(item.status)}</span></div>
    <strong className="mt-3 block text-2xl tabular-nums text-slate-900">{fmt(shown.value, 4)} <small className="text-sm font-medium text-slate-500">{shown.unit}</small></strong>
    <p className="mt-1 text-xs text-slate-500">{latest?.time?.slice(0, 10) || '관측일 미확보'} · {item.source || '출처 미확보'}</p>
    {item.comparison?.status === 'available' && <p className="mt-1 text-xs text-slate-600">{item.comparison.period} 대비 {/percent|%/i.test(item.unit || '') ? `${fmt(item.comparison.change, 4)}%p` : pct(item.comparison.change_percent)}</p>}
  </article>
}

function FxImpact({ impact }) {
  const fx = impact?.fx
  const rows = fx?.sensitivity || []
  const exposures = fx?.exposures || []
  return <div className="mt-4 space-y-4">
    {exposures.length ? <div className="overflow-x-auto"><table className="min-w-full text-sm"><thead><tr className="border-b text-left text-slate-500"><th className="py-2 pr-4">통화·상태</th><th className="py-2 pr-4">수취</th><th className="py-2 pr-4">지급</th><th className="py-2 pr-4">원천일</th></tr></thead><tbody>{exposures.map(row => <tr className="border-b border-slate-100" key={row.exposure_id}><td className="py-2 pr-4">{row.contract_currency} · {exposureStatus(row.status)}</td><td className="py-2 pr-4 tabular-nums">{row.exposure_type?.includes('receivable') ? fmt(row.amount_contract_currency) : '—'}</td><td className="py-2 pr-4 tabular-nums">{row.exposure_type?.includes('payable') ? fmt(row.amount_contract_currency) : '—'}</td><td className="py-2 pr-4">{row.rate_observed_at || '미확보'}</td></tr>)}</tbody></table></div> : <p className="text-sm text-slate-500">기업 외화 계약 노출 미확보</p>}
    {rows.length ? <div className="overflow-x-auto"><table className="min-w-full text-sm"><thead><tr className="border-b text-left text-slate-500"><th className="py-2 pr-4">환율 시나리오</th><th className="py-2 pr-4">환율</th><th className="py-2 pr-4">확정 순노출</th><th className="py-2 pr-4">계획 수취</th><th className="py-2 pr-4">계획 지급</th><th className="py-2 pr-4">계획 순효과</th></tr></thead><tbody>{rows.map(row => Object.entries(row.by_currency || {}).map(([currency, values]) => <tr className="border-b border-slate-100" key={`${row.scenario}-${currency}`}><td className="py-2 pr-4">{row.scenario} · {currency}</td><td className="py-2 pr-4 tabular-nums">{fmt(row.rate)}원</td><td className="py-2 pr-4 tabular-nums">{won(Number(values.receivable_krw || 0) - Number(values.payable_krw || 0))}</td><td className="py-2 pr-4 tabular-nums">{won(values.planned_receivable_krw)}</td><td className="py-2 pr-4 tabular-nums">{won(values.planned_payable_krw)}</td><td className="py-2 pr-4 tabular-nums">{won(Number(values.planned_receivable_krw || 0) - Number(values.planned_payable_krw || 0))}</td></tr>))}</tbody></table></div> : <p className="text-sm text-slate-500">환율 또는 외화 노출 자료가 없어 민감도를 계산하지 못했습니다.</p>}
    <p className="text-xs text-slate-500">확정 지급, 확정 수취, 계획 수취·지급을 분리했습니다. 계획 수취 실현은 별도 참고 시나리오이며 환헤지 효과는 계산하지 않습니다.</p>
  </div>
}

function MaterialsImpact({ impacts, inventory }) {
  const rows = impacts?.material_market_scenarios || []
  const costs = impacts?.erp_purchase_cost_basis || []
  const priceHistory = (inventory || []).flatMap(material => (material.purchase_price_history || []).map(row => ({ ...row, material_name: material.material_name, material_id: material.material_id, unit: material.purchase_unit || row.unit })))
  return <div className="mt-4 space-y-3">
    {rows.length ? rows.map(row => <div key={row.material_id} className="rounded-lg border border-slate-100 p-3"><p className="font-medium">{row.material_name || row.material_id} · {row.market_indicator_id} 시장 변화 {pct(row.market_change_percent)}</p><p className="mt-1 text-xs text-slate-500">ERP 구매단가 기반 필요 비용 {wonCompact(row.erp_reference_cost_krw)}와 시장 지표를 별도로 둡니다.</p><div className="mt-2 flex flex-wrap gap-2">{row.scenarios.map(scenario => <span key={scenario.assumed_pass_through_pct} className="rounded-md bg-slate-50 px-2 py-1 text-xs">전가 가정 {scenario.assumed_pass_through_pct}% · 비용 변화 {wonCompact(scenario.assumed_cost_change_krw)}</span>)}</div><p className="mt-2 text-xs text-amber-800">{row.assumption}</p></div>) : <p className="text-sm text-slate-500">시장 지표를 실제 구매단가에 연결할 근거가 부족합니다. 원자재 계약·가격 연동률 자료가 필요합니다.</p>}
    {!!costs.length && <p className="text-xs text-slate-500">ERP 구매단가 기준 항목 {costs.map(row => `${row.material_id}: ${fmt(row.reference_unit_price)} ${row.currency}/${row.unit} (${row.reference_purchase_order_id || '발주번호 미확보'}, ${row.reference_observation_date || '일자 미확보'})`).join(' · ')}. 시장가격 변화와 동일한 가격으로 보지 않습니다.</p>}
    {priceHistory.some(row => row.material_id === 'M01') && <p className="text-xs text-slate-600">실리콘 웨이퍼 M01 발주 이력: {priceHistory.filter(row => row.material_id === 'M01').map(row => `${fmt(row.unit_price)} ${row.currency || '통화 미확보'}/${row.unit} (${row.purchase_order_id || '발주번호 미확보'}, ${row.date || '일자 미확보'})`).join(' · ')}. 서로 다른 통화·발주 건이며 환산 비교하지 않습니다.</p>}
  </div>
}

function FinancingImpact({ impacts, internal }) {
  const existing = impacts?.existing_loan_analysis?.loans || []
  const refi = impacts?.refinancing_scenario
  const loans = internal?.liquidity?.value?.loans || []
  return <div className="mt-4 space-y-3">
    {loans.length ? loans.map(loan => <p key={loan.loan_id} className="rounded-lg bg-slate-50 p-3 text-sm">{loan.lender || loan.loan_id} · 잔액 {loan.currency} {fmt(loan.outstanding_principal)} · 계약금리 {loan.annual_rate_pct == null ? '미확보' : `${fmt(loan.annual_rate_pct)}%`} · {String(loan.rate_type).includes('fixed') ? '고정금리' : '변동금리'} · 상환 일정은 내부 ERP 원천 기준</p>) : <p className="text-sm text-slate-500">대출 계약 자료 미확보</p>}
    {existing.map(row => <p key={row.loan_id} className="text-xs text-slate-600">{row.loan_id} · 현재 계약 이자 영향: {row.status === 'available' ? '고정금리 조건에서 시장금리 변화로 재산정하지 않음' : '변동 규칙 또는 재산정일 미확보'}</p>)}
    {refi?.status === 'available' ? <><p className="font-medium">신규 차입·차환 참고 시나리오 · 기준 시장금리 {fmt(refi.reference_rate_percent)}%</p><div className="flex flex-wrap gap-2">{refi.scenarios.map(row => <span key={row.market_rate_change_pp} className="rounded-md border border-slate-200 px-2 py-1 text-xs">{row.market_rate_change_pp > 0 ? '+' : ''}{fmt(row.market_rate_change_pp)}%p · 연 이자 변화 {won(row.annual_interest_change_krw)}</span>)}</div><p className="text-xs text-amber-800">{refi.assumption}</p></> : <p className="text-sm text-slate-500">신규 차입·차환 참고 금리 또는 KRW 대출잔액 미확보</p>}
  </div>
}

function TradeAnalysis({ trade, asOf }) {
  const [selected, setSelected] = useState('')
  const [series, setSeries] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const options = trade?.options || []
  useEffect(() => { setSelected(''); setSeries(null); setError('') }, [asOf, trade?.selection?.requested_hs_codes?.join(',')])
  const choose = async id => {
    setSelected(id); setError(''); setSeries(null)
    if (!id) return
    const cacheKey = `${id}:${asOf}`
    const cached = SERIES_CACHE.get(cacheKey)
    if (cached && Date.now() - cached.at < 300000) { setSeries(cached.value); return }
    setLoading(true)
    try {
      const start = new Date(new Date(`${asOf}T00:00:00.000Z`).getTime() - 365 * 5 * 86400000).toISOString().slice(0, 10)
      const value = await api(`${rateId(id)}?start=${start}&end=${asOf}`)
      const points = (value.points || []).filter(point => point.time?.slice(0, 10) <= asOf)
      const result = { ...value, points, latest: points.at(-1) }
      SERIES_CACHE.set(cacheKey, { at: Date.now(), value: result }); setSeries(result)
    } catch (e) { setError(e.message || '무역 시계열 조회 오류') }
    finally { setLoading(false) }
  }
  const points = (series?.points || []).map(point => ({ date: point.time?.slice(0, 10), value: Number(point.value) })).filter(point => point.date && Number.isFinite(point.value))
  return <div className="mt-4 space-y-3">
    <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">{trade?.reason || '기업별 HS·교역국 범위 미확인'}{trade?.selection?.hs_code_confidence === 'broad' && ' · HS 8542는 넓은 업종 범위이며 기업별 제품·원자재 매핑이 아닙니다.'}</div>
    {options.length ? <label className="block text-sm">관세청 품목·국가·무역 구분 선택<select className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2" value={selected} onChange={event => choose(event.target.value)}><option value="">시계열을 선택하세요</option>{options.map(option => <option key={option.indicator_id} value={option.indicator_id}>{option.hs_code} · {option.item_name} · {option.country_name} · {option.measure_label} ({option.unit})</option>)}</select></label> : <p className="text-sm text-slate-500">관련 HS 코드·교역국 설정 또는 Finance 품목 카탈로그 결과 미확보</p>}
    {loading && <p className="text-sm text-slate-500">선택한 무역 시계열 조회 중…</p>}{error && <p role="alert" className="text-sm text-red-700">{error}</p>}
    {series && <><p className="text-sm text-slate-700">{series.display_name || series.indicator_id} · {series.source || '출처 미확보'} · {series.unit || '단위 미확보'} · 관측 범위 {points[0]?.date || '미확보'} ~ {points.at(-1)?.date || '미확보'}</p>{points.length > 1 ? <div className="h-56"><ResponsiveContainer><LineChart data={points}><CartesianGrid vertical={false} stroke="#E2E8F0"/><XAxis dataKey="date" minTickGap={28}/><YAxis/><Tooltip formatter={value => [`${fmt(value)} ${series.unit || ''}`, '무역 금액']}/><Line dataKey="value" name={series.display_name || series.indicator_id} stroke="#0F766E" dot={false}/></LineChart></ResponsiveContainer></div> : <p className="text-sm text-slate-500">선택된 기준일까지 관측 시계열이 없습니다.</p>}</>}
    <p className="text-xs text-slate-500">관세청 신고 통계(수출 FOB·수입 CIF 등 API 제공 기준)이며 기업 자체 매출·구매 실적과 다릅니다. 품목 매핑이 불명확하면 대표 품목으로 해석하지 않습니다.</p>
  </div>
}

export function CompanyExternalAnalysisContent({ data, activeTab = 'overview', detailsLoading = false, detailsError = '', onNavigate }) {
  const series = data?.series || []
  const headlines = (data?.headlines || []).filter(Boolean).slice(0, 6)
  const byGroup = useMemo(() => Object.fromEntries(GROUPS.map(([key]) => [key, series.filter(row => row.group === key)])), [series])
  const internal = data?.internal_reference
  const production = internal?.production?.value
  const revenue = internal?.financial?.value
  const order = internal?.order_backlog?.value
  const safetyShortages = internal?.inventory?.value?.filter(row => Number(row.safety_shortage_qty || 0) > 0) || []
  const tabMeta = { fx: ['외환 환경', '환율 변화와 외화 노출을 확인합니다.'], materials: ['원자재 환경', '시장 가격과 실제 구매단가를 구분합니다.'], rates: ['금리·금융 환경', '시장금리와 대출 계약 조건을 비교합니다.'], economy: ['경제·산업 환경', '주요 교역국 경제와 반도체 산업 지표를 확인합니다.'], trade: ['수출입·공급망', '품목과 교역국별 무역 흐름을 확인합니다.'] }
  const visibleGroups = activeTab === 'economy' ? ['global', 'semiconductor'] : activeTab === 'overview' ? [] : [activeTab]
  const showImpact = (title, body) => <article className="rounded-xl border border-slate-200 bg-white p-4"><h3 className="font-semibold text-slate-800">{title}</h3><p className="mt-1 text-sm text-slate-600">{body}</p></article>
  return <main className="space-y-6 p-4 sm:p-6">
    {data?.status === 'unavailable' && <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700">{data.reason || '외부환경 자료 미확보'}</div>}
    <section><div className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-wide text-blue-700">Company environment</p><h1 className="mt-1 text-2xl font-bold text-slate-900">{activeTab === 'overview' ? '기업 외부환경 종합' : tabMeta[activeTab]?.[0]}</h1><p className="mt-1 text-sm text-slate-600">{data?.company_profile?.industry || '업종 미확인'} · 기준일 {data?.as_of || '미확보'} · Finance 관측값과 ERP 내부 실적 비교</p></div><span className={`rounded-full border px-3 py-1 text-sm ${statusClass(data?.status)}`}>자료 상태 {statusText(data?.status)}</span></div></section>
    {activeTab === 'overview' && <>
      {headlines.length ? <section><h2 className="mb-3 text-base font-semibold text-slate-900">기업 관련 핵심 관측값</h2><div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{headlines.map(item => <MetricCard item={item} key={item.id}/>)}</div></section> : <section className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-600">기업 설정에 해당하는 외부 관측값을 확보하지 못했습니다.</section>}
      <section><h2 className="mb-3 text-base font-semibold text-slate-900">기업 관련 확인 사항</h2><div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{showImpact('환율과 외화 노출', data?.impacts?.fx?.status === 'available' ? '등록된 수취·지급 통화와 관측 환율 민감도를 확인합니다. 계획 수취·지급은 확정 계약과 별도로 봅니다.' : '외화 계약 노출 자료를 확보하지 못했습니다.')}{showImpact('구리 가격과 동박 조달', data?.impacts?.material_market_scenarios?.length ? '국제 구리 관측 변화와 ERP 구매단가를 나란히 확인합니다. 실제 가격 연동률 자료가 없어 전가율은 가정 시나리오입니다.' : '구리 가격과 연결된 조달 항목 또는 비교 가능한 관측값이 없습니다.')}{showImpact('시장금리와 대출 만기', data?.impacts?.refinancing_scenario?.status === 'available' ? '시장금리 기준 신규 차입·차환 시나리오를 표시합니다. 기존 대출 조건과 만기 일정을 확인해야 합니다.' : '시장금리 또는 KRW 대출잔액이 확보되지 않았습니다.')}{showImpact('산업 지표와 내부 실적', `반도체 생산·출하·재고 관측값 ${series.filter(row=>row.group==='semiconductor'&&row.latest).length}건을 내부 생산·매출·수주 자료와 비교합니다. 동행만으로 인과관계를 의미하지 않습니다.`)}</div></section>
      <section className="rounded-xl border border-slate-200 bg-white p-4"><h2 className="font-semibold text-slate-900">외부환경 지표 해석 기준</h2><p className="mt-2 text-sm text-slate-600">외부 지표는 기업 경영의 참고 자료입니다. 기업에 미치는 영향은 실제 계약과 내부 자료를 함께 확인해야 합니다. Finance 관측값과 ERP 원천 자료를 구분하며, 직접 인과관계나 실적 예측으로 해석하지 않습니다.</p>{(data?.limitations || []).map((text,index) => <p className="mt-1 text-xs text-slate-500" key={index}>{text}</p>)}</section>
    </>}
    {activeTab !== 'overview' && <>
      {detailsError && <p role="alert" className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">{detailsError} 기존 관측값은 계속 표시합니다.</p>}
      {visibleGroups.map(key => { const meta = GROUPS.find(group => group[0] === key); return <section key={key} className="rounded-xl border border-slate-200 bg-white p-4 sm:p-5"><h2 className="text-lg font-semibold text-slate-900">{meta?.[1]}</h2><p className="mt-1 text-sm text-slate-600">{meta?.[2]}</p>{detailsLoading && !byGroup[key]?.some(item => (item.points || []).length) && <p className="mt-3 text-sm text-slate-500">상세 시계열을 불러오는 중입니다.</p>}{byGroup[key]?.length ? <div className="mt-4 grid gap-3 md:grid-cols-2">{byGroup[key].filter(item=>item.latest||item.points?.length).map(item => <SeriesCard key={item.id} item={item} detailsLoading={detailsLoading} dataDeferred={data?.source?.history_deferred}/>)}</div> : !detailsLoading && <p className="mt-3 rounded-lg bg-slate-50 p-4 text-sm text-slate-500">해당 기준일까지 확보한 관측 자료가 없습니다.</p>}
        {key === 'fx' && <FxImpact impact={data?.impacts}/>}
        {key === 'materials' && <MaterialsImpact impacts={data?.impacts} inventory={internal?.inventory?.value}/>}
        {key === 'rates' && <FinancingImpact impacts={data?.impacts} internal={internal}/>}
        {key === 'global' && <p className="mt-3 text-xs text-slate-500">주요 교역국의 경제 지표입니다. 국내총생산은 국가마다 가격 기준과 단위가 다르므로 수치의 크기를 직접 비교할 수 없습니다.</p>}
        {key === 'semiconductor' && <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3"><h3 className="font-medium text-slate-800">내부 ERP 참고 · 생산, 매출 및 수주 잔량</h3><p className="mt-2 text-sm text-slate-600">최근 완료월 {production?.latest_completed_month || '미확보'} · 설비 가동률 {production?.equipment_utilization_percent == null ? '미확보' : `${fmt(production.equipment_utilization_percent)}%`} · 매출 {won(revenue?.revenue)} · 수주 잔량 {won(order?.KRW)}</p><p className="mt-1 text-xs text-slate-500">내부 ERP 안전재고 미달 품목 {safetyShortages.length}개. 산업 지표와 개별 기업 실적의 직접 인과관계는 확인할 수 없습니다.</p></div>}
        {key === 'trade' && <TradeAnalysis trade={data?.trade} asOf={data?.as_of}/>}
      </section> })}
      <p className="text-xs text-slate-500">Finance 관측값과 ERP 내부 실적은 출처가 다릅니다. 외부 지표는 실제 계약과 내부 실적을 해석하는 참고 자료입니다.</p>
    </>}
  </main>
}

export default function CompanyExternalAnalysis({ activeTab = 'overview', onNavigate }) {
  const { user } = useAuth()
  const scope = `${user?.company_id}:${getToken()}`
  const [selectedDate, setSelectedDate] = useState('')
  const coreKey = `${scope}:core:${selectedDate}`
  const [core, setCore] = useState(null)
  const coreData = (core?.key === coreKey ? core.value : ENV_REQUESTS.get(coreKey)?.value) || null
  const [detailResult, setDetailResult] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [detailsLoading, setDetailsLoading] = useState(false)
  const [detailsError, setDetailsError] = useState('')
  const [refreshId, setRefreshId] = useState(0)
  const basisDate = coreData?.as_of
  const revision = coreData?.settings_revision
  const detailKey = `${scope}:detail:${basisDate}:${revision}:${activeTab}`
  useEffect(() => {
    let active = true
    setLoading(true); setError(''); setDetailsError('')
    const query = selectedDate ? `?as_of=${encodeURIComponent(selectedDate)}` : ''
    requestEnvironment(coreKey, `/api/management-analysis/external-environment${query}`, { revalidate: true, refresh: refreshId > 0 })
      .then(value => { if (active) setCore({ key: coreKey, value }) })
      .catch(e => { if (active) setError(e.message || '외부환경 조회 오류') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [coreKey, selectedDate, refreshId])
  useEffect(() => {
    setDetailsLoading(false); setDetailsError('')
    if (loading || !basisDate || !revision || activeTab === 'overview') return undefined
    if (ENV_REQUESTS.get(detailKey)?.expiresAt > Date.now()) return undefined
    let active = true
    setDetailsLoading(true)
    const query = `?as_of=${encodeURIComponent(basisDate)}&include_series=true&group=${encodeURIComponent(activeTab)}`
    requestEnvironment(detailKey, `/api/management-analysis/external-environment${query}`)
      .then(value => { if (active) setDetailResult({ key: detailKey, value }) })
      .catch(e => { if (active) setDetailsError(e.name === 'AbortError' ? '상세 조회 시간이 초과되었습니다.' : (e.message || '상세 데이터를 불러오지 못했습니다.')) })
      .finally(() => { if (active) setDetailsLoading(false) })
    return () => { active = false }
  }, [activeTab, basisDate, detailKey, loading, revision])
  const cachedDetail = ENV_REQUESTS.get(detailKey)?.value || (detailResult?.key === detailKey ? detailResult.value : null)
  const detail = cachedDetail?.settings_revision === revision ? cachedDetail : null
  const refresh = () => {
    for (const key of ENV_REQUESTS.keys()) {
      if (key.startsWith(`${scope}:detail:`)) ENV_REQUESTS.delete(key)
    }
    setDetailResult(null)
    setLoading(true)
    setRefreshId(value => value + 1)
  }
  const viewData = detail ? { ...coreData, ...detail, headlines: coreData.headlines, internal_reference: coreData.internal_reference } : coreData
  return <div className="min-h-full bg-slate-50">
    <div className="flex flex-wrap items-end justify-between gap-3 border-b border-slate-200 bg-white px-4 py-4 sm:px-6"><div><h1 className="text-xl font-bold text-slate-900">금융·경제 지표 분석</h1><p className="mt-1 text-sm text-slate-500">기업 관련 외부 지표와 내부 실적을 기준일에 맞춰 비교합니다.</p></div><div className="flex items-end gap-2"><label className="text-xs text-slate-600">분석 기준일<input className="mt-1 block rounded-lg border border-slate-300 px-2 py-1.5 text-sm" type="date" value={selectedDate || basisDate || ''} onChange={event => { setLoading(true); setRefreshId(0); setSelectedDate(event.target.value) }}/></label><button className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50" onClick={refresh}>새로고침</button></div></div>
    {loading && coreData && <p role="status" className="px-4 pt-2 text-xs text-slate-500 sm:px-6">저장된 관측값 표시 중 · 최신 자료 확인 중</p>}
    {error && <p role="alert" className="mx-4 mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800 sm:mx-6">외부환경 조회 오류 · {error} · 일부 지표가 표시되지 않을 수 있습니다.</p>}
    {loading && !coreData ? <p className="p-8 text-sm text-slate-500">기준일 {basisDate || selectedDate || '선택 전'} · 기업 관련 외부 지표를 불러오는 중입니다.</p> : coreData ? <CompanyExternalAnalysisContent data={viewData} activeTab={activeTab} detailsLoading={detailsLoading} detailsError={detailsError} onNavigate={onNavigate}/> : !error && <p className="p-8 text-sm text-slate-500">외부환경 자료를 표시할 수 없습니다.</p>}
  </div>
}
