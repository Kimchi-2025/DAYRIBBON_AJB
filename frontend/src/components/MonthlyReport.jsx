import React, { useState } from 'react'
import { ResponsiveContainer, ComposedChart, Line, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from 'recharts'
import { Badge, EmptyState } from './ui'

const labels = {
  revenue: '매출', operating_profit: '영업이익', operating_margin_percent: '영업이익률', month: '월', date: '날짜',
  amount: '금액', value: '관측값', previous_value: '비교값', change_percent: '변화율', unit: '단위', currency: '통화',
  name: '명칭', customer_name: '고객', material_name: '자재', planned_qty: '계획 수량', produced_qty: '생산 수량',
  good_qty: '양품 수량', defect_qty: '불량 수량', yield_percent: '수율', attainment_percent: '달성률',
  available_qty: '가용 재고', safety_stock_qty: '안전 재고', expected_date: '예상일', expected_qty: '예상 수량',
  minimum_balance: '최저 현금', minimum_date: '최저 현금일', additional_liquidity_required: '추가 필요 유동성',
  confirmed: '확정 거래', base: '기본 전망', investment: '투자 포함 전망', all_planned: '전체 계획',
  financial: '재무', sales: '영업', purchasing: '구매', inventory: '재고', production: '생산', liquidity: '유동성',
  cash_flow: '현금흐름', external_environment: '외부환경', foreign_exposure: '외화 노출',
  status: '상태', source: '출처', observation_date: '관측일', period: '기간', from: '시작일', to: '종료일',
  profit: '이익', cost: '비용', margin_percent: '이익률', revenue_share_percent: '매출 구성비', share_percent: '비중',
  current_amount: '당월 금액', previous_amount: '전월 금액', change_amount: '증감액', previous_month: '비교월',
  balance: '잔액', opening_balance: '기초 잔액', closing_balance: '기말 잔액', inflow: '유입', outflow: '유출',
  ending_balance: '기말 잔액', week: '주', week_start: '주 시작', week_end: '주 종료',
  source_url: '원문', title: '제목', event_date: '사건일', effects: '기대 효과', constraints: '비용·제약',
  metrics: '성과 확인 지표', actions: '실행 방안', timing: '실행 시점', department: '담당 부서',
  decision: '의사결정', recommendation: '권장안', conditions: '적용 조건', limitations: '분석 한계',
  additional_data: '추가 확인 자료', inconsistencies: '검토 필요 불일치', key_evidence: '핵심 분석 근거',
  previous_operating_profit: '전월 영업이익', current_operating_profit: '당월 영업이익',
  operating_profit_change: '영업이익 증감', contributions: '회계상 증감 기여도', materials: '재료비', labor: '인건비', other_cost: '기타 비용',
  monthly_confirmed: '월별 확정 수주', customer_monthly: '고객별 월 수주', customer_backlog: '고객별 수주잔고',
  products: '제품별 성과', trend: '실적 추세', operating_profit_change_bridge: '영업이익 변동',
  expected_receipts: '예상 입고', open_purchase_orders: '기존 발주', scenarios: '시나리오',
  monthly: '월별 실적', indicators: '시장 지표', events: 'Finance 사건',
  net_income: '순이익', net_margin_percent: '순이익률', costs: '비용 구성', other: '기타',
  total: '합계', total_amount: '합계 금액', customer_id: '고객', product_name: '제품',
  confirmed_inflow: '확정 유입', planned_inflow: '계획 유입', confirmed_outflow: '확정 유출', planned_outflow: '계획 유출',
  cash_balance: '현금 잔액', week_start_date: '주 시작일', total_inflow: '총 유입', total_outflow: '총 유출',
  minimum_operating_cash: '최소 운영자금', minimum_operating_balance: '최소 운영자금',
  principal: '원금', interest: '이자', total_payment: '원리금 합계', due_date: '예정일',
  observation_type: '실제·계산·전망 구분', generated_data: '시연 데이터', data_mode: '데이터 구분',
  source_urls: '출처', evidence_ids: '분석 근거', interpretation: '해석 한계', assumption: '가정',
  scenario: '시나리오', first_below_minimum: '최소 운영자금 미달일', first_cash_shortage: '최초 현금 부족일',
  lead_days: '조달 소요일', safety_shortage_qty: '안전재고 부족량', previous_month_amount: '전월 금액',
  contribution_percent: '수주 변화 기여도', customer_new_order_change: '고객별 신규 수주 변화', new_order_change: '전사 신규 수주 변화',
  expected_receipt_date: '예상 입고일', remaining_qty: '미입고 수량', deadline_passed: '정상 발주기한 경과',
  normal_order_needed_by: '정상 발주 필요일', first_shortage_date: '최초 부족일', purchase_required_qty: '필요 발주량',
  scheduled_demo: '상환 예정 · 시연', available: '확보', partial: '부분 확보',
  annual_rate_pct: '계약 금리(%)', lender: '대출 기관', maturity_date: '만기일', outstanding_principal: '잔여 원금',
  scheduled_interest: '상환 예정 이자', scheduled_principal: '상환 예정 원금', schedules: '상환 일정',
  principal_due: '상환 원금', interest_due: '상환 이자', rate_type: '금리 유형', rate_basis: '금리 기준',
  quality_status: '품질 자료 상태', defect_percent: '불량률(%)', current_month: '당월 실적',
  latest_completed_month: '최근 완료월', equipment_utilization_percent: '설비 가동률(%)',
  receivables: '매출채권', payables: '매입채무', balance_sheet: '재무상태', loans: '대출',
  capital: '자본',
}
const label = k => labels[k] || '상세 항목'
const colors = ['#2563eb', '#0d9488', '#d97706', '#9333ea', '#64748b', '#dc2626']
const isNumber = v => typeof v === 'number' && Number.isFinite(v)
const format = v => isNumber(v) ? v.toLocaleString('ko-KR', { maximumFractionDigits: 2 }) : v == null ? '미확보' : String(v)
const text = v => ({ high: '높음', medium: '보통', low: '낮음', true: '예', false: '아니요', confirmed: '확정 거래', base: '기본 전망', investment: '투자 포함 전망', scheduled_demo: '상환 예정 · 시연', fixed_demo: '고정금리 · 시연', available: '확보', partial: '부분 확보' }[String(v)] || format(v))
const hiddenKey = k => /(^id$|_id$|_ids$|^definition$|^calculation_ref$|^source_ref$)/.test(k)
const safeUrl = value => typeof value === 'string' && /^https?:\/\//i.test(value) ? value : null

export function ReportData({ value }) {
  if (value == null) return <span className="text-slate-400">미확보</span>
  if (typeof value !== 'object') return safeUrl(value) ? <a href={value} target="_blank" rel="noopener noreferrer" className="text-brand-700 underline">원문 보기 ↗</a> : <span className="whitespace-pre-wrap break-words">{text(value)}</span>
  if (Array.isArray(value)) {
    if (!value.length) return <span className="text-slate-400">자료 없음</span>
    if (value.every(v => v && typeof v === 'object' && !Array.isArray(v))) {
      const keys = [...new Set(value.flatMap(Object.keys))].filter(k => !hiddenKey(k))
      return <div className="overflow-x-auto"><table className="w-full text-xs text-left"><thead><tr>{keys.map(k => <th key={k} className="p-3 bg-slate-50 border-b font-medium whitespace-nowrap">{label(k)}</th>)}</tr></thead><tbody>{value.map((row, i) => <tr key={i} className="border-b border-slate-100 align-top">{keys.map(k => <td key={k} className="p-3 min-w-24 max-w-md">{row[k] && typeof row[k] === 'object' ? <details><summary className="cursor-pointer text-brand-700">상세 보기</summary><ReportData value={row[k]}/></details> : <ReportData value={row[k]}/>}</td>)}</tr>)}</tbody></table></div>
    }
    return <ul className="space-y-2 list-disc pl-4">{value.map((v, i) => <li key={i}><ReportData value={v}/></li>)}</ul>
  }
  return <div className="space-y-3">{Object.entries(value).filter(([k]) => !hiddenKey(k)).map(([k, v]) => <div key={k}><div className="text-xs font-medium text-slate-500 mb-1">{label(k)}</div>{v && typeof v === 'object' ? <details><summary className="cursor-pointer text-brand-700 text-xs">자료 펼치기</summary><div className="mt-2 pl-3 border-l"><ReportData value={v}/></div></details> : <ReportData value={v}/>}</div>)}</div>
}

function Fold({ title = '상세 설명', children }) {
  return <details className="mt-3 text-sm"><summary className="cursor-pointer text-brand-700 text-xs font-medium">{title}</summary><div className="mt-3 space-y-3">{children}</div></details>
}

function BriefList({ value, count = 2 }) {
  if (!Array.isArray(value)) return <ReportData value={value}/>
  return <><ReportData value={value.slice(0, count)}/>{value.length > count && <Fold title={`추가 ${value.length - count}개 보기`}><ReportData value={value.slice(count)}/></Fold>}</>
}

// 원본의 스칼라 필드를 그대로 비교한다. 중첩 자료는 별도 상세 열에서 보존한다.
export function ComparisonTable({ rows }) {
  if (!Array.isArray(rows) || !rows.length) return <ReportData value={rows}/>
  if (!rows.every(row => row && typeof row === 'object' && !Array.isArray(row))) return <ReportData value={rows}/>
  const keys = [...new Set(rows.flatMap(Object.keys))].filter(k => !hiddenKey(k) && rows.some(row => row[k] != null && typeof row[k] !== 'object'))
  const core = keys.filter(k => !['assumption', 'status', 'source', 'interpretation', 'generated_data'].includes(k)).slice(0, 8)
  const extras = rows.some(row => Object.keys(row).some(k => !hiddenKey(k) && !core.includes(k)))
  return <div className="overflow-x-auto"><table className="w-full text-xs text-left"><thead className="bg-slate-50"><tr>{core.map(k => <th key={k} className="px-3 py-2 border-b whitespace-nowrap font-medium">{label(k)}</th>)}{extras && <th className="px-3 py-2 border-b">상세</th>}</tr></thead><tbody>{rows.map((row, i) => <tr key={i} className="border-b border-slate-100 align-top">{core.map(k => <td key={k} className={`px-3 py-2 ${isNumber(row[k]) ? 'tabular-nums whitespace-nowrap' : 'min-w-20'}`}><ReportData value={row[k]}/></td>)}{extras && <td className="px-3 py-2 min-w-24"><Fold title="세부 자료"><ReportData value={Object.fromEntries(Object.entries(row).filter(([k]) => !core.includes(k)))}/></Fold></td>}</tr>)}</tbody></table></div>
}

export function RegistryTable({ value }) {
  if (Array.isArray(value)) return <ComparisonTable rows={value}/>
  if (!value || typeof value !== 'object') return <ReportData value={value}/>
  const entries = Object.entries(value).filter(([k]) => !hiddenKey(k))
  const scalar = entries.filter(([, v]) => v == null || typeof v !== 'object')
  const groups = entries.filter(([, v]) => v && typeof v === 'object')
  // 동일 구조의 시나리오는 비교표로 표시하고 가정과 명세는 상세에 보존한다.
  const scenarios = groups.filter(([, v]) => !Array.isArray(v) && typeof v.scenario === 'string')
  const preferred = ['customer_new_order_change', 'customer_backlog', 'loans', 'products', 'indicators']
  const ordered = [...groups.filter(([k]) => preferred.includes(k)), ...groups.filter(([k]) => !preferred.includes(k))].filter(([k]) => !scenarios.some(([s]) => s === k))
  const group = ([k, v]) => <div key={k} className="space-y-2"><h5 className="text-xs font-semibold text-slate-600">{label(k)}</h5>{Array.isArray(v) ? <ComparisonTable rows={v}/> : <RegistryTable value={v}/>}</div>
  return <div className="space-y-4">{scalar.length > 0 && <ComparisonTable rows={[Object.fromEntries(scalar)]}/>} {scenarios.length > 0 && <ComparisonTable rows={scenarios.map(([, v]) => v)}/>} {ordered.slice(0, scenarios.length ? 0 : 1).map(group)}{ordered.length > (scenarios.length ? 0 : 1) && <Fold title="추가 비교 자료 및 세부 일정">{ordered.slice(scenarios.length ? 0 : 1).map(group)}</Fold>}</div>
}

export function RegistryExhibit({ exhibit, registry }) {
  const [hidden, setHidden] = useState(null)
  const entry = registry.find(item => item.id === exhibit.data_ref)
  if (!entry) return <div className="rounded-lg bg-amber-50 p-4 text-sm text-amber-800">{exhibit.title} · 해당 보고서의 원본 자료가 저장되지 않았습니다.</div>
  const rows = entry.data
  const timeKey = Array.isArray(rows) && rows.length ? ['month', 'date', 'week', 'week_start', 'week_start_date', 'period', 'observation_date'].find(k => rows.every(row => row && typeof row[k] === 'string')) : null
  const numericKeys = timeKey ? [...new Set(rows.flatMap(Object.keys))].filter(k => !hiddenKey(k) && rows.some(row => isNumber(row[k])) && rows.every(row => row[k] == null || isNumber(row[k]))) : []
  const percent = k => /percent|margin|rate/.test(k)
  const sameUnit = !Array.isArray(rows) || new Set(rows.map(r => r?.unit || r?.currency).filter(Boolean)).size <= 1
  const chartable = exhibit.exhibit_type === 'chart' && timeKey && numericKeys.length > 0 && sameUnit
  const primaryKey = numericKeys.find(k => !percent(k)) || numericKeys[0]
  const primary = numericKeys.filter(k => percent(k) === percent(primaryKey)).slice(0, 3)
  const hiddenKeys = hidden ?? numericKeys.filter(k => !primary.includes(k))
  const hasPercent = numericKeys.some(k => percent(k) && !hiddenKeys.includes(k))
  const hasValue = numericKeys.some(k => !percent(k) && !hiddenKeys.includes(k))
  const toggleSeries = item => setHidden(h => { const current = h ?? hiddenKeys; const enabled = current.includes(item.dataKey); return enabled ? numericKeys.filter(k => percent(k) !== percent(item.dataKey) || (k !== item.dataKey && current.includes(k))) : [...current, item.dataKey] })
  const dates = timeKey ? rows.map(row => row[timeKey]).sort() : []
  const periodLabel = dates.length ? `${dates[0]} ~ ${dates.at(-1)}` : typeof entry.period === 'object' ? `${entry.period?.from || ''} ~ ${entry.period?.to || ''}` : entry.period || '관측 기간은 원본 자료 기준'
  const scenario = entry.name?.includes('cash_flow') || entry.name?.includes('scenarios')
  return <figure className="min-w-0 rounded-xl border border-slate-200 bg-white p-4">
    <figcaption className="font-semibold text-slate-900">{exhibit.title}</figcaption>
    <div className="mt-1 mb-3 text-xs text-slate-500">{periodLabel} · {entry.unit && entry.unit !== 'mixed' ? entry.unit : '지표별 원본 단위 · 상세 자료 참조'} · {Array.isArray(entry.source) ? entry.source.join(' / ') : entry.source || '저장된 분석 자료'}{scenario ? ' · 전망·민감도 시나리오' : ''}{chartable && numericKeys.some(k => percent(k) !== percent(numericKeys[0])) ? ' · 금액·수량과 비율은 범례에서 전환' : ''}</div>
    {chartable ? <div className="h-60" role="img" aria-label={exhibit.title}><ResponsiveContainer width="100%" height="100%"><ComposedChart data={rows} margin={{ top: 8, right: 25, bottom: 8, left: 16 }}><CartesianGrid stroke="#e2e8f0" vertical={false}/><XAxis dataKey={timeKey} tick={{ fontSize: 11 }}/><YAxis yAxisId="value" hide={!hasValue} tick={{ fontSize: 10 }} tickFormatter={n => Intl.NumberFormat('ko-KR', { notation: 'compact' }).format(n)}/><YAxis yAxisId="percent" orientation={hasValue ? 'right' : 'left'} hide={!hasPercent} unit="%" tick={{ fontSize: 10 }}/><Tooltip formatter={(v, name) => [format(v), name]}/><Legend onClick={toggleSeries} wrapperStyle={{ cursor: 'pointer', fontSize: 12 }}/>{numericKeys.map((key, i) => percent(key) ? <Line key={key} dataKey={key} name={label(key)} yAxisId="percent" stroke={colors[i % colors.length]} strokeWidth={2} dot={false} hide={hiddenKeys.includes(key)} connectNulls={false} isAnimationActive={false}/> : <Bar key={key} dataKey={key} name={label(key)} yAxisId="value" fill={colors[i % colors.length]} hide={hiddenKeys.includes(key)} maxBarSize={26} isAnimationActive={false}/>)}</ComposedChart></ResponsiveContainer></div> : <div className="max-h-[28rem] overflow-auto"><RegistryTable value={rows}/></div>}
    <p className="mt-3 text-sm leading-relaxed text-slate-600 whitespace-pre-wrap">{exhibit.commentary}</p>
    <details className="mt-2 text-xs text-slate-500"><summary className="cursor-pointer">근거 및 원본 데이터</summary><div className="mt-3"><ReportData value={entry.data}/><p className="mt-3">근거: {(exhibit.evidence_ids || []).join(' · ') || entry.evidence_id || '상세 근거 미저장'}</p></div></details>
  </figure>
}

export default function MonthlyReport({ detail }) {
  const report = detail.content.report
  const context = detail.content.report_context
  const summary = report.executive_summary || {}
  const registry = [...(context?.chart_registry || []), ...(context?.table_registry || [])]
  const kpis = new Map((context?.kpi_registry?.items || []).map(k => [k.id, k]))
  const issues = new Map((context?.analysis_result?.analysis?.key_issues || []).map(i => [i.issue_id, i.title]))
  const strategies = new Map((context?.analysis_result?.analysis?.strategies || []).map(s => [s.strategy_id, s]))
  const sections = report.sections || []
  const anchor = i => `report-${detail.id}-${i}`
  return <article className="space-y-6 text-slate-700">
    <header className="border-b border-slate-200 pb-3"><div className="text-sm font-semibold text-brand-700">{context?.company?.name || '기업 정보 미저장'} · {detail.period} 월간 경영 보고서</div><h2 className="mt-1 text-xl font-bold text-slate-900">{report.report_title}</h2>
      <dl className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
        <span>보고 대상 기간 <b className="font-medium text-slate-700">{detail.period}</b></span>
        {context?.provenance?.analysis_financial_period && <span>재무 실적 대상 기간 <b className="font-medium text-slate-700">{context.provenance.analysis_financial_period}</b></span>}
        <span>경영 분석 기준일 <b className="font-medium text-slate-700">{context?.analysis_as_of || '미저장'}</b></span>
        {context?.provenance?.erp_version && <span>ERP 데이터 {context.provenance.erp_provider === 'demo_erp' ? '(시연) ' : ''}v{context.provenance.erp_version}{context.provenance.erp_snapshot_as_of ? ` · 스냅샷 ${context.provenance.erp_snapshot_as_of}` : ''}</span>}
        {context?.provenance?.finance_analysis_as_of && <span>외부 데이터 관측 기준일 <b className="font-medium text-slate-700">{context.provenance.finance_analysis_as_of}</b></span>}
        {context?.provenance?.source_analysis_id && <span>기반 AI 분석 <b className="font-medium text-slate-700">#{context.provenance.source_analysis_id}</b></span>}
        <span>보고서 생성 일시 <b className="font-medium text-slate-700">{detail.created_at?.slice(0, 16).replace('T', ' ')}</b></span>
        {detail.content.metadata?.model && <span>{detail.content.metadata.model} / {detail.content.metadata.reasoning_effort}</span>}
      </dl>
      <div className="mt-3"><Badge tone="purple">{context?.quantitative_registry?.items?.some(i => i.generated_data) ? '내부 시연 데이터 포함' : context ? '데이터 구분은 분석 근거에서 확인' : '당시 정량 자료 미저장'}</Badge></div></header>
    <nav className="sticky top-0 z-10 flex flex-wrap gap-2 border-y border-slate-200 bg-white/95 py-2 text-xs" aria-label="보고서 목차">{[['경영진 요약', 'summary'], ...sections.map((s, i) => [s.title, i]), ['전략과 실행', 'strategy'], ['분석 근거', 'evidence']].map(([title, id]) => <a key={id} href={`#${anchor(id)}`} className="rounded-full px-3 py-2 hover:bg-brand-50 text-slate-600">{title}</a>)}</nav>
    <section id={anchor('summary')} className="scroll-mt-24 space-y-5"><p className="text-xs tracking-wider text-brand-700 font-semibold">경영진 핵심 요약</p><h3 className="text-2xl font-bold leading-snug text-slate-900">{summary.headline}</h3><BriefList value={summary.key_messages} count={3}/><div className="grid sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6 gap-3">{(summary.selected_kpi_refs || []).map(ref => { const k = kpis.get(ref); return <div key={ref} className="border-l-4 border-brand-500 bg-slate-50 p-3"><div className="text-xs text-slate-500">{k?.name || '원본 KPI 미저장'}</div><div className="mt-2 text-xl font-bold text-slate-900 break-words">{k ? `${k.value} ${k.unit || ''}` : '자료 확인 필요'}</div><p className="mt-2 text-xs text-slate-500">{k?.status}</p></div> })}</div>
      <div className="grid md:grid-cols-2 gap-5"><div className="bg-rose-50/50 rounded-xl p-4 text-sm"><h4 className="font-semibold text-rose-800 mb-3">주요 위험</h4><BriefList value={summary.key_risks}/></div><div className="bg-emerald-50/50 rounded-xl p-4 text-sm"><h4 className="font-semibold text-emerald-800 mb-3">성장 기회</h4><BriefList value={summary.growth_opportunities}/></div></div>
      <div className="rounded-xl border border-brand-200 p-5"><h4 className="font-semibold text-brand-800 mb-3">CEO 의사결정 필요 사항</h4><BriefList value={summary.ceo_decisions} count={1}/><details className="mt-4 text-sm"><summary className="cursor-pointer text-slate-500">우선 검토할 경영 문제</summary><ReportData value={(summary.priority_issue_ids || []).map(id => issues.get(id) || '관련 이슈 제목 미저장')}/></details></div>
    </section>
    {sections.map((section, i) => {
      const exhibits = section.exhibits || []
      const seen = new Set()
      const primary = [], extra = []
      exhibits.forEach(exhibit => {
        const entry = registry.find(item => item.id === exhibit.data_ref)
        const duplicate = seen.has(exhibit.data_ref) || (entry?.evidence_id && seen.has(entry.evidence_id))
        if (!duplicate && primary.length < 2) primary.push(exhibit)
        else extra.push(exhibit)
        seen.add(exhibit.data_ref)
        if (entry?.evidence_id) seen.add(entry.evidence_id)
      })
      const renderExhibit = (exhibit, n) => {
        const entry = registry.find(item => item.id === exhibit.data_ref)
        if (entry?.name === 'finance_event_analysis') {
          const refs = new Set([...(section.evidence_ids || []), ...(exhibit.evidence_ids || [])])
          const events = (entry.data?.events || []).filter(event => refs.has(event.evidence_id))
          const others = (entry.data?.events || []).filter(event => !refs.has(event.evidence_id))
          const eventRow = event => <div key={event.evidence_id} className="border-b py-2"><p className="font-medium text-sm">{event.title} <span className="text-xs text-slate-400">{event.event_date}</span></p><div className="flex gap-3 text-xs mt-1">{(event.source_urls || [event.official_url, event.representative_source?.url]).filter(safeUrl).map((url, j) => <a key={j} href={url} target="_blank" rel="noopener noreferrer" className="text-brand-700 underline">원문 {j + 1} ↗</a>)}</div><Fold title="사건 분석과 근거"><ReportData value={event}/></Fold></div>
          return <div key={n} className="rounded-xl border p-4"><h4 className="font-semibold">{exhibit.title}</h4>{events.slice(0, 3).map(eventRow)}<p className="text-sm mt-3 leading-relaxed">{exhibit.commentary}</p>{events.length > 3 && <Fold title="추가 인용 사건">{events.slice(3).map(eventRow)}</Fold>}{others.length > 0 && <Fold title={`그 밖의 저장 사건 ${others.length}건`}>{others.map(eventRow)}</Fold>}{!events.length && <p className="mt-2 text-xs text-slate-500">개별 인용 사건이 지정되지 않아 전체 목록은 상세에 제공합니다.</p>}</div>
        }
        return <RegistryExhibit key={n} exhibit={exhibit} registry={registry}/>
      }
      return <section key={section.section_id} id={anchor(i)} className="scroll-mt-24 space-y-3 border-t border-slate-200 pt-5"><p className="text-xs font-semibold text-brand-700">{String(i + 1).padStart(2, '0')} · {section.title}</p><h3 className="text-lg font-bold text-slate-900">{section.headline}</h3><div className={primary.length > 1 ? 'grid xl:grid-cols-2 gap-4 items-start' : 'space-y-4'}>{primary.map(renderExhibit)}</div><Fold title="분야별 분석 의견"><p className="text-sm leading-relaxed whitespace-pre-wrap">{section.short_commentary}</p></Fold>{extra.length > 0 && <Fold title={`추가 차트·비교 자료 ${extra.length}개`}>{extra.map(renderExhibit)}</Fold>}</section>
    })}
    <section id={anchor('strategy')} className="scroll-mt-24 border-t pt-5 space-y-4"><h3 className="text-lg font-bold text-slate-900">추천 전략과 실행 계획</h3>
      <div className="overflow-x-auto"><table className="w-full text-sm text-left"><thead className="bg-slate-50 text-xs text-slate-500"><tr>{['우선순위', '핵심 전략', '담당 부서', '실행 시점', '기대 효과'].map(title => <th key={title} className="p-3 font-medium">{title}</th>)}</tr></thead><tbody>{(report.strategy_action_plan || []).map(plan => <tr key={plan.strategy_id} className="border-b align-top"><td className="p-3 text-xs">{text(plan.priority)}</td><td className="p-3 min-w-60"><h4 className="font-semibold text-slate-900">{strategies.get(plan.strategy_id)?.name || '권장 실행 전략'}</h4><Fold title="실행 계획·제약·성과 측정"><h5 className="font-semibold">실행 방안</h5><ReportData value={plan.actions}/><h5 className="font-semibold">비용·제약</h5><ReportData value={plan.constraints}/><h5 className="font-semibold">관련 문제</h5><ReportData value={(plan.issue_ids || []).map(id => issues.get(id) || '관련 이슈 제목 미저장')}/><h5 className="font-semibold">성과 측정</h5><ReportData value={plan.metrics}/></Fold></td><td className="p-3 min-w-28 text-xs">{plan.department}</td><td className="p-3 min-w-40 text-xs">{plan.timing}</td><td className="p-3 min-w-48 text-xs"><ReportData value={plan.effects}/></td></tr>)}</tbody></table></div>
      {(report.alternative_comparisons || []).map((item, i) => <div key={i} className="rounded-xl border p-4"><h4 className="font-semibold">{item.decision}</h4><p className="mt-2 text-sm font-medium text-brand-800">권장안 · {item.recommendation}</p><ComparisonTable rows={(item.alternatives || []).map(alternative => typeof alternative === 'string' ? { name: alternative } : alternative)}/><Fold title="비교 분석 및 적용 조건"><ReportData value={item.comparison}/><h5 className="font-semibold text-xs">적용 조건</h5><ReportData value={item.conditions}/></Fold></div>)}
    </section>
    <section id={anchor('evidence')} className="scroll-mt-24 border-t pt-6"><details><summary className="font-semibold cursor-pointer">분석 근거 및 한계</summary><div className="mt-5 space-y-5 text-sm"><ReportData value={report.evidence_and_limits}/><ReportData value={context?.data_limitations}/>{!context && <EmptyState title="당시 Context 스냅샷 미저장" desc="최신 데이터로 대체하지 않았습니다."/>}<div className="space-y-3">{(context?.finance_source_registry || []).map(event => <details key={event.evidence_id} className="border-b pb-3"><summary className="cursor-pointer">{event.title} <span className="text-xs text-slate-400">{event.event_date}</span></summary><div className="mt-2 flex gap-3 flex-wrap">{(event.source_urls || []).filter(safeUrl).map((url, i) => <a key={i} href={url} target="_blank" rel="noopener noreferrer" className="text-brand-700 underline">원문 {i + 1} ↗</a>)}</div><p className="mt-2 text-xs text-slate-400 break-all">근거 {event.evidence_id}</p></details>)}</div><details><summary className="cursor-pointer">전체 근거 ID 및 저장 정보</summary><pre className="overflow-x-auto text-xs mt-3">{JSON.stringify({ metadata: detail.content.metadata, evidence: (context?.evidence_registry || []).map(e => ({ id: e.id, source: e.source, name: e.name })) }, null, 2)}</pre></details></div></details></section>
  </article>
}
