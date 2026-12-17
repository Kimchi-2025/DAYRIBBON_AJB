import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, fmtDateTime } from '../api'
import { useAuth } from '../auth'
import { EmptyState, ErrorBox, Loading } from '../components/ui'
import { RegistryExhibit, RegistryTable } from '../components/MonthlyReport'
import StrategyMeetingRoom from '../components/StrategyMeetingRoom'
import { PriorityPill, PRIORITY_RANK, Unavailable, Visual, evidenceBasisLabel, hasVisual, kpiPriority, snapshotData } from '../components/analysisVisuals'
import { fmt, won } from '../components/dashboardCharts'
import './AiAnalysis.css'

const LABELS = {
  current_situation: '현재 경영 상황', key_kpis: '핵심 KPI', priority_issue_ids: '우선 이슈', decisions_for_ceo: 'CEO 검토 사항', evidence_ids: '분석 근거',
  value: '값', unit: '단위', status: '목표·비교 상태', issue_id: '이슈 ID', title: '제목', importance: '중요도', facts: '확인된 사실', confirmed_causes: '확인된 원인',
  hypotheses: '미확인 가설', expected_impact: '예상 영향', response_timing: '대응 시점', recommended_actions: '권장 조치', domain: '분야', state: '상태', diagnosis: '진단',
  outlook_type: '구분', impact_path: '영향 경로', conditions: '확인 조건', monitoring_indicators: '모니터링 지표', scenario_refs: '관련 시나리오',
  strategy_id: '전략 ID', strategy_name: '전략명', problem_ids: '대상 이슈', action_plan: '실행 방안', owner_department: '담당 권장 부서', timing: '실행 시점', expected_effect: '기대 효과',
  costs_constraints: '비용·제약', interactions: '다른 전략과의 관계', success_metrics: '성과 측정 지표', ceo_decision: 'CEO 결정 사항', simulation_required: '시뮬레이션 필요',
  alternatives: '대안', recommended_option: '권장안', application_conditions: '적용 조건', rationale: '판단 근거', summary: '종합 분석', limitations: '분석 한계', additional_data: '추가 필요 자료', coverage: '데이터 확보 범위',
  finding: '진단 내용', recommended_action: '권장 조치', relevance: '기업 관련성', monitoring_signals: '모니터링 지표', conditions_and_uncertainty: '확인 조건·불확실성', name: '전략명', problem: '해결 과제', actions: '실행 방안', department: '담당 권장 부서', effects: '기대 효과', metrics: '성과 측정 지표', simulation_needed: '시뮬레이션 필요', decision: '의사결정 항목', comparison: '대안 비교', recommendation: '권장 방향', internal_external_links: '내부·외부환경 연관 분석', impact_paths: '경영 영향 경로', uncertainty: '불확실성', key_evidence: '핵심 분석 근거', issue_ids: '관련 경영 이슈', inconsistencies: '검토 필요 불일치',
}
const label = k => LABELS[k] || String(k).replaceAll('_', ' ')
const enumLabel = v => ({ good: '양호', stable: '안정', watch: '관찰 필요', warning: '주의', critical: '긴급', risk: '위험', opportunity: '기회', high: '높음', medium: '보통', low: '낮음', normal: '정상', at_risk: '위험 징후', insufficient_data: '자료 부족', material_issue: '주요 경영 이슈', supporting_signal: '보조 신호', monitoring: '모니터링' }[String(v).toLowerCase()] || v)
const evStatusLabel = s => ({ available: '정상', partial: '부분', unavailable: '미확보', forbidden: '권한 제외', conflicted: '출처 충돌' }[String(s).toLowerCase()] || s || '-')
const financialPeriodLabel = value => {
  if (typeof value === 'string') return value.slice(0, 7)
  const start = value?.from?.slice?.(0, 7)
  const end = value?.to?.slice?.(0, 7)
  return start && end ? (start === end ? start : `${start} ~ ${end}`) : null
}
const kpiTone = status => /목표.{0,8}미달|미달|악화|주의|부족/.test(status || '') ? 'bad' : /목표.{0,8}달성|달성|충족|양호/.test(status || '') ? 'good' : ''
const text = v => v == null ? '미확보' : typeof v === 'boolean' ? (v ? '필요' : '불필요') : typeof v === 'object' ? JSON.stringify(v, null, 2) : String(v)
const asItems = value => value == null ? [] : Array.isArray(value) ? value : [value]
const scenarioLabel = value => String(value).replace('cash_flow_with_fx', '환율 반영 현금흐름').replace('cash_flow', '현금흐름').replace('inventory', '재고').replace('.confirmed', ' · 확정 거래').replace('.base', ' · 기본 전망').replace('.investment', ' · 투자 포함').replace('.all_planned', ' · 전체 계획 수요').replace('.scenarios.', ' 시나리오 ')
const evKey = id => String(id || '').split(':')[0]
// 근거 ID 접두어 → 한국어 지표명(기술 ID는 툴팁·상세에서 확인)
const EV_NAMES = { financial: '재무 실적', sales: '영업·수주·납품', order_backlog: '수주잔고', purchasing: '구매', inventory: '재고·자재', production: '생산·품질', liquidity: '채권·채무·대출', foreign_exposure: '외화 노출', cash_flow: '13주 현금흐름', integrated_impacts: '내부·외부 통합 영향', external_environment: '외부 시장환경', finance_event_analysis: '외부 사건 분석', detected_risks: '탐지된 위험', finance_event: '외부 사건' }
const evName = id => EV_NAMES[evKey(id)] || text(id)

function TextList({ title, items }) { const values = asItems(items); return values.length ? <div><div className="ana-label mb-1">{title}</div><ul className="ana-facts">{values.map((x, i) => <li key={i}>{text(x)}</li>)}</ul></div> : null }
function DataFields({ data, skip = [] }) {
  if (!data || typeof data !== 'object') return <p className="whitespace-pre-wrap text-sm text-slate-700">{text(data)}</p>
  return <dl className="grid gap-4 md:grid-cols-2">{Object.entries(data).filter(([k]) => !skip.includes(k)).map(([k, v]) => <div key={k} className="min-w-0"><dt className="ana-label">{label(k)}</dt><dd className="mt-1 text-[13px] leading-relaxed text-slate-800">{Array.isArray(v) ? <ul className="ana-facts">{v.map((x, i) => <li key={i}>{text(x)}</li>)}</ul> : <span className="whitespace-pre-wrap break-words">{text(v)}</span>}</dd></div>)}</dl>
}
function Evidence({ ids }) {
  const values = asItems(ids)
  if (!values.length) return null
  return <div className="mt-3 flex flex-wrap items-center gap-1.5"><span className="ana-label mr-1">분석 근거</span>{values.map((id, i) => <span key={`${i}-${text(id)}`} title={text(id)} className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">{evName(id)}</span>)}</div>
}

// ───────── 경영 이슈·전망 → 근거 그래프 매핑(이슈 유형·지표 의미 기반, 특정 분석 문장 하드코딩 아님) ─────────
const THEMES = [
  ['cash', /현금|유동성|운영자금|자금|상환|차환|한도|결제 공백/, ['E1', 'E2']],
  ['investment', /설비투자|투자 집행|투자/, ['E1']],
  ['product', /제품|고객 조합|포트폴리오/, ['B3']],
  ['profit', /영업이익|이익률|수익성|비용|원가|마진|채산/, ['A4', 'A2', 'A3']],
  ['inventory', /재고|자재|원자재|입고|발주|조달|동박|부족량|공급망/, ['C1', 'C3']],
  ['concentration', /집중|편중/, ['B2']],
  ['receivable', /채권|회수|연체|수금/, ['E3']],
  ['delivery', /납기|납품 차질|생산량|생산계획|달성률/, ['D1', 'B4']],
  ['quality', /수율|불량|품질/, ['D3']],
  ['fx', /달러|외화|환율|USD/, ['E4']],
]
const VISUAL_EVIDENCE = { A: ['financial'], B: ['financial', 'sales', 'order_backlog', 'liquidity'], C: ['inventory', 'purchasing'], D: ['production'], E1: ['cash_flow'], E2: ['cash_flow'], E3: ['liquidity', 'cash_flow'], E4: ['foreign_exposure', 'external_environment'] }
function relatedVisuals(item, d, fields, cap) {
  const evidence = new Set(asItems(item.evidence_ids).map(evKey))
  const title = String(item.title || '')
  const body = fields.map(f => asItems(item[f]).join(' ')).join(' ')
  const matched = THEMES.filter(([, re]) => re.test(title))
  const themes = matched.length ? matched : THEMES.filter(([, re]) => re.test(body)).slice(0, 2)
  const allowed = id => !evidence.size || (VISUAL_EVIDENCE[id] || VISUAL_EVIDENCE[id[0]] || []).some(k => evidence.has(k))
  const out = []
  for (let round = 0; round < 3 && out.length < cap; round++) for (const [, , ids] of themes) {
    const candidates = ids.slice(round).filter(id => hasVisual(id, d) && allowed(id) && !out.includes(id))
    if (candidates[0] && out.length < cap) out.push(candidates[0])
  }
  return { ids: out, scenario: themes.some(([k]) => k === 'investment') ? 'investment' : 'base' }
}

// 분야 이름 → 분야 유형(LLM이 한·영 임의 표기를 쓰므로 키워드 매칭, 먼저 일치한 유형 사용)
const DOMAIN_KINDS = [
  ['financial', /재무|수익|회계|financ/i], ['cash', /현금|유동|자금|cash|liquid/i], ['sales', /영업|고객|제품|수주|납품|sales|order/i],
  ['purchasing', /구매|재고|공급|조달|자재|purchas|inventory|supply/i], ['production', /생산|품질|설비|product|manufactur/i], ['external', /외부|시장|통상|거시|external|macro|news/i],
]
const domainKind = name => DOMAIN_KINDS.find(([, re]) => re.test(String(name || '')))?.[0]
const EV_DOMAIN = { financial: 'financial', sales: 'sales', order_backlog: 'sales', inventory: 'purchasing', purchasing: 'purchasing', production: 'production', cash_flow: 'cash', liquidity: 'cash', foreign_exposure: 'cash', external_environment: 'external', finance_event_analysis: 'external' }
const pct = (v, dgt = 2) => v == null ? '미확보' : `${Number(v).toLocaleString('ko-KR', { maximumFractionDigits: dgt })}%`
const signed = (v, unit = '%p') => v == null ? '-' : `${v > 0 ? '+' : ''}${Number(v).toLocaleString('ko-KR', { maximumFractionDigits: 2 })}${unit}`

function domainKpis(kind, d) {
  const f = d.financial, s = d.sales, p = d.production
  if (kind === 'financial' && f) {
    const t = f.trend || [], prev = t.at(-2)?.operating_margin_percent, target = d.goals?.operating_margin?.value
    return [
      { name: '매출액', value: won(f.revenue), sub: `전월 ${signed(f.revenue_mom_percent, '%')} · 전년 동월 ${signed(f.revenue_yoy_percent, '%')}`, title: `${Math.round(f.revenue).toLocaleString('ko-KR')}원` },
      { name: '영업이익', value: won(f.operating_profit), sub: f.operating_profit_change_bridge ? `전월 대비 ${signed(f.operating_profit_change_bridge.operating_profit_change / 1e8, '억원')}` : null, title: `${Math.round(f.operating_profit).toLocaleString('ko-KR')}원` },
      { name: '영업이익률', value: pct(f.operating_margin_percent), sub: `전월 ${pct(prev)} · ${signed(prev == null ? null : f.operating_margin_percent - prev)}`, tone: target != null && f.operating_margin_percent < target ? 'bad' : '' },
      { name: '총비용 증감', value: signed(f.cost_growth_mom_percent, '%'), sub: '전월 대비', tone: f.cost_growth_mom_percent > (f.revenue_mom_percent ?? 0) ? 'warn' : '' },
    ]
  }
  if (kind === 'sales' && s) {
    const krw = (s.new_order_change || []).find(r => r.currency === 'KRW')
    const done = (s.delivery_monthly_punctuality || []).filter(r => r.month < d.asOfMonth).at(-1)
    const top = [...(f?.customers || [])].sort((a, b) => b.concentration_percent - a.concentration_percent)[0]
    const limit = d.thresholds?.max_customer_concentration?.value
    return [
      krw && { name: `${krw.month} 원화 신규 수주`, value: won(krw.current_amount), sub: `전월 대비 ${signed(krw.change_percent, '%')}`, tone: d.goals?.new_orders?.value && krw.current_amount < d.goals.new_orders.value ? 'warn' : '' },
      d.backlog && { name: '확정 수주잔고', value: won(d.backlog.KRW), sub: d.backlog.USD ? `별도 USD ${Number(d.backlog.USD).toLocaleString('ko-KR')}` : `${d.asOf} 기준` },
      done && { name: `${done.month} 납기 준수율`, value: pct(done.percent, 1), sub: s.delivery_on_time ? `기간 누적 ${pct(s.delivery_on_time.percent, 1)} (${s.delivery_on_time.on_time}/${s.delivery_on_time.count}건)` : null },
      top && { name: '최대 거래처 매출 비중', value: pct(top.concentration_percent, 1), sub: `${top.name} · 기준 ${limit == null ? '미저장' : pct(limit, 0)}`, tone: limit != null && top.concentration_percent > limit ? 'warn' : '' },
    ].filter(Boolean)
  }
  if (kind === 'purchasing' && Array.isArray(d.inventory)) {
    const inv = d.inventory
    const conf = inv.filter(m => m.scenarios?.confirmed?.first_shortage), plan = inv.filter(m => m.scenarios?.all_planned?.first_shortage)
    const first = [...conf].sort((a, b) => a.scenarios.confirmed.first_shortage.date.localeCompare(b.scenarios.confirmed.first_shortage.date))[0]
    return [
      { name: '확정 수요 부족 품목', value: `${conf.length}개`, sub: `분석 대상 ${inv.length}개 품목`, tone: conf.length ? 'bad' : '' },
      { name: '계획 포함 부족 품목', value: `${plan.length}개`, sub: '계획 수요 확정 시', tone: plan.length ? 'warn' : '' },
      first && { name: '최초 부족 예상', value: first.scenarios.confirmed.first_shortage.date, sub: `${first.material_name} · ${fmt(first.scenarios.confirmed.first_shortage.shortage_qty, 3)}${first.unit}`, tone: 'bad' },
      { name: '안전재고 미달(현재)', value: `${inv.filter(m => m.safety_shortage_qty > 0).length}개`, sub: `${d.asOf} 기준` },
    ].filter(Boolean)
  }
  if (kind === 'production' && p) {
    const last = (p.monthly || []).at(-1)
    return [
      last && { name: `${last.month} 생산계획 달성률`, value: pct(last.attainment_percent), sub: `계획 ${fmt(last.planned_qty, 0)} / 실적 ${fmt(last.produced_qty, 0)} ${last.unit || ''}`, tone: last.attainment_percent < (d.goals?.production_attainment?.value ?? 100) ? 'warn' : '' },
      last && { name: `${last.month} 수율`, value: pct(last.yield_percent), sub: `목표 ${pct(d.goals?.yield?.value, 1)} · 불량률 ${pct(last.defect_percent)}`, tone: d.goals?.yield?.value != null && last.yield_percent < d.goals.yield.value ? 'bad' : '' },
      p.equipment_utilization_percent != null && { name: '설비 가동률(전체)', value: pct(p.equipment_utilization_percent), sub: '완료 기간 집계 · 설비별 자료 미저장' },
      p.current_month && { name: `${p.current_month.month} 생산 실적`, value: p.current_month.status === 'unavailable' ? '미확정' : '확보', sub: '진행 월' },
    ].filter(Boolean)
  }
  if (kind === 'cash' && d.cash) {
    const base = d.cash.base, inv = d.cash.investment
    const overdue = (d.liquidity?.receivables?.aging || []).find(a => a.bucket === 'overdue' && a.currency === 'KRW')
    return [
      base && { name: '13주 최저 잔액(기본)', value: won(base.minimum_balance), sub: base.minimum_date ? `${base.minimum_date}` : null, tone: base.minimum_balance < 0 ? 'bad' : '' },
      base && { name: '최초 현금 부족일', value: base.first_cash_shortage || '해당 없음', sub: `운영자금 미달 ${base.first_below_minimum || '해당 없음'}`, tone: base.first_cash_shortage ? 'bad' : '' },
      base && { name: '추가 필요 유동성', value: won(base.additional_liquidity_required), sub: `최소 운영자금 ${won(d.goals?.minimum_operating_cash?.value)} 기준` },
      inv && { name: '투자 포함 최저 잔액', value: won(inv.minimum_balance), sub: `운영자금 미달 ${inv.first_below_minimum || '해당 없음'}`, tone: inv.minimum_balance < 0 ? 'bad' : '' },
      overdue && { name: '연체 매출채권(원화)', value: won(overdue.amount), sub: `${d.asOf} 기준`, tone: 'warn' },
    ].filter(Boolean)
  }
  if (kind === 'external') {
    return (d.external?.indicators || []).slice(0, 4).map(r => ({ name: r.name === 'USD_KRW' ? '원/달러 환율' : r.name, value: `${Number(r.value).toLocaleString('ko-KR', { maximumFractionDigits: 2 })}`, sub: `${r.unit} · ${r.observation_date}${r.status === 'stale' ? ' · 오래된 관측' : ''}` }))
  }
  return []
}

function DomainVisuals({ kind, d }) {
  const V = (id, props = {}) => hasVisual(id, d) ? <Visual key={id} id={id} d={d} {...props} /> : null
  if (kind === 'financial') return <div className="ana-grid-2">{V('A1')}{V('A2')}{V('A4')}{V('A3')}</div>
  if (kind === 'sales') return <div className="ana-grid-2">{V('B1')}{V('B4')}{V('B2')}{V('B3')}</div>
  if (kind === 'purchasing') {
    const c2 = <Unavailable title="주간 입고 및 원자재 수요" reason="주별 원자재 소요량이 이 분석의 스냅샷에 저장되지 않아 입고량과 동일 단위로 비교할 수 없습니다. 예정 입고 일정은 부족량 비교표에 표시합니다." />
    return hasVisual('C1', d)
      ? <div className="ana-grid-2"><div className="ana-span-2">{V('C1')}</div>{V('C3')}{c2}</div>
      : <div className="ana-grid-2">{V('C3')}<div className="space-y-3"><Visual id="C1" d={d} showUnavailable />{c2}</div></div>
  }
  if (kind === 'production') return <div className="ana-grid-2">{V('D1')}{V('D3')}{V('D2')}
    <Unavailable title="설비별 가동률" reason={`스냅샷에는 전체 설비 가동률(${d.production?.equipment_utilization_percent == null ? '미확보' : pct(d.production.equipment_utilization_percent)})만 저장되어 설비별 그래프를 그리지 않습니다. OEE는 임의 계산하지 않습니다.`} /></div>
  if (kind === 'cash') return <div className="ana-grid-2"><div className="ana-span-2">{V('E1', { hideSummary: true })}</div>{V('E2')}{V('E4')}<div className="ana-span-2">{V('E3')}</div></div>
  if (kind === 'external') return <div className="space-y-3">{V('F1')}<Unavailable title="환율·구리 가격·금리 추이 그래프" reason="이 분석에는 외부 지표의 관측 시계열이 저장되지 않았습니다. 가짜 추세를 만들지 않고 최신 관측값만 표로 표시합니다." /></div>
  return null
}

export default function AiAnalysis() {
  const { user } = useAuth()
  const [search, setSearch] = useSearchParams()
  const canRun = ['OWNER', 'ADMIN', 'MEMBER'].includes(user?.role)
  const [tab, setTab] = useState(() => search.get('tab') === 'room' ? 'room' : 'diagnosis')
  const meetingId = search.get('meeting_id')
  const linkedAnalysisId = search.get('analysis_result_id')
  const [section, setSection] = useState(() => search.has('strategy_id') ? 'strategies' : 'issues')
  const [basisDate, setBasisDate] = useState('')
  const [result, setResult] = useState(null)
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')
  const [empty, setEmpty] = useState(false)

  const loadResult = async (date = '', id = '') => {
    setLoading(true); setError(''); setEmpty(false)
    try {
      const q = id ? `?analysis_result_id=${encodeURIComponent(id)}` : date ? `?as_of=${encodeURIComponent(date)}` : ''
      const data = await api(`/api/management-analysis/ai-analysis${q}`)
      setResult(data); setBasisDate(data.as_of || '')
    } catch (e) {
      setResult(null)
      if (e.message?.includes('404') || e.message?.includes('해당 기준일의 AI 종합 경영 분석 결과가 없습니다')) setEmpty(true)
      else setError(e.message)
    } finally { setLoading(false) }
  }
  useEffect(() => { loadResult('', linkedAnalysisId) }, [linkedAnalysisId])
  useEffect(() => {
    let alive = true
    api('/api/analysis?analysis_type=strategy').then(d => {
      if (!alive) return
      setHistory((d?.items || []).filter(x => x.details?.analysis && x.details?.report_schema_version))
    }).catch(() => {})
    return () => { alive = false }
  }, [])

  const createAnalysis = async () => {
    if (!basisDate || running) return
    setRunning(true); setError('')
    try {
      await api(`/api/management-analysis/ai-analysis?as_of=${encodeURIComponent(basisDate)}&reanalyze=true`, { method: 'POST', body: {} })
      await loadResult(basisDate)
    } catch (e) { setError(e.message) } finally { setRunning(false) }
  }

  const a = result?.analysis
  // 저장 스냅샷 기반 공통 대응 긴급도 — 원본 AI 중요도와 별개(표시 전용)
  const rp = result?.response_priority
  const riskItems = a?.outlook?.filter(x => /risk|threat|danger|위험/i.test(`${x.type || ''} ${x.category || ''} ${x.title || ''}`)) || []
  const opportunities = a?.outlook?.filter(x => !riskItems.includes(x)) || []

  // 분석 당시 스냅샷에서 서버가 복원한 registry — 최신 API 데이터로 대체하지 않음
  const charts = result?.chart_registry || []
  const tables = result?.table_registry || []
  const registry = [...charts, ...tables]
  const d = useMemo(() => snapshotData(result), [result])
  const hasSnapshot = tables.length > 0
  const evEntries = result?.evidence_registry || []
  const financeSources = result?.finance_source_registry || []
  const detectedRisks = tables.find(t => t.id === 'table:detected_risks')
  const issueById = Object.fromEntries(asItems(a?.key_issues).map(x => [x?.issue_id, x?.title]))
  const demo = result?.erp_source?.provider === 'demo_erp' || evEntries.some(e => e.generated_data)

  // AI 선정 그래프(evidence) → 분야 대표 그래프. 선정이 없으면 현금·재무·재고 순으로 실제 데이터가 있는 그래프만.
  const featured = useMemo(() => {
    const byEvidence = { cash_flow: 'E1', financial: 'A1', inventory: hasVisual('C1', d) ? 'C1' : 'C3', sales: 'B1', production: 'D1', liquidity: 'E3', foreign_exposure: 'E4', order_backlog: 'B1', purchasing: 'C3' }
    const picks = []
    for (const sel of a?.report_chart_selections || []) {
      const direct = charts.find(c => c.id === sel?.chart || c.name === sel?.chart)
      const id = byEvidence[sel?.evidence] || byEvidence[evKey(direct?.evidence_id)]
      if (id && hasVisual(id, d) && !picks.some(p => p.id === id)) picks.push({ id, reason: sel.reason })
      else if (!id && direct) picks.push({ chart: direct, reason: sel.reason })
    }
    if (!picks.length) ['E1', 'A1', hasVisual('C1', d) ? 'C1' : 'C3'].filter(id => hasVisual(id, d)).forEach(id => picks.push({ id }))
    return picks.slice(0, 3)
  }, [a, charts, d])

  const impRank = x => ({ high: 0, critical: 0, medium: 1, low: 2 }[String(x.importance).toLowerCase()] ?? 1)
  // 실제 대응 순서가 드러나도록 공통 긴급도 → 원본 중요도 순으로 정렬
  const sortedIssues = [...asItems(a?.key_issues)].sort((x, y) =>
    (PRIORITY_RANK[rp?.issues?.[x.issue_id]?.level] ?? 9) - (PRIORITY_RANK[rp?.issues?.[y.issue_id]?.level] ?? 9)
    || impRank(x) - impRank(y))
  const domainIssues = kind => asItems(a?.key_issues).filter(x => EV_DOMAIN[evKey(asItems(x.evidence_ids)[0])] === kind)
  const menus = [['issues', '주요 경영 이슈', asItems(a?.key_issues).length], ['domains', '분야별 진단', asItems(a?.domain_diagnostics).length], ['outlook', '위험 및 성장 기회', asItems(a?.outlook).length], ['strategies', 'AI 추천 경영전략', asItems(a?.strategies).length], ['alternatives', '전략 대안 비교', asItems(a?.strategy_alternatives).length], ['evidence', '종합 분석 및 근거']]

  const selectTab = next => {
    setTab(next)
    const params = new URLSearchParams(search)
    if (next === 'room') params.set('tab', 'room'); else params.delete('tab')
    if (next !== 'room') params.delete('meeting_id')
    setSearch(params, { replace: true })
  }
  return <div className={tab === 'room' ? 'ai-analysis-page ai-analysis-page--room' : 'ana space-y-4'}>
    <header className="space-y-2"><div><h1 className="text-[22px] font-bold tracking-tight text-slate-900">AI 종합 경영 분석</h1><p className="mt-1 text-xs text-slate-500">저장된 분석 당시의 내부 경영 데이터와 외부환경 스냅샷으로 작성된 AI 분석입니다. 전략은 검토 제안이며 최종 결정은 경영진이 합니다.</p></div>
      <nav className="ana-tabs-nav ana-tabs-nav--primary" aria-label="AI 경영 분석 메뉴"><button aria-pressed={tab === 'diagnosis'} onClick={() => selectTab('diagnosis')}>종합 경영 진단</button><button aria-pressed={tab === 'room'} onClick={() => selectTab('room')}>AI 경영전략 회의실</button></nav></header>
    {tab === 'room' ? <StrategyMeetingRoom analysis={result} canWrite={canRun} companyName={user?.company_name}
      initialMeetingId={meetingId ? Number(meetingId) : null} /> : <>
      <div className="ana-panel flex flex-wrap items-end justify-between gap-3 p-4">
        <div className="flex flex-wrap items-end gap-2"><label className="text-xs text-slate-500">분석 기준일<input type="date" value={basisDate} onChange={e => setBasisDate(e.target.value)} className="mt-1 block rounded-lg border border-slate-300 px-2 py-2 text-sm text-slate-800" /></label><button onClick={() => loadResult(basisDate)} disabled={loading || !basisDate} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:opacity-50">결과 조회</button>
          {history.length > 0 && <div className="flex items-end gap-2"><label className="text-xs text-slate-500">분석 이력<select aria-label="분석 이력 선택" value={result?.id || ''} onChange={e => e.target.value && Number(e.target.value) !== result?.id && loadResult('', e.target.value)} className="mt-1 block max-w-md rounded-lg border border-slate-300 px-2 py-2 text-sm text-slate-800"><option value="" disabled>이력 선택</option>{history.map((x, i) => <option key={x.id} value={x.id}>{x.display_id || `분석 #${x.id}`} · 기준일 {x.basis_date || x.as_of} · 생성 {fmtDateTime(x.created_at)}{i === 0 ? ' (최신)' : ''}{x.id === result?.id ? ' (현재 조회 중)' : ''}</option>)}</select></label>
            {result && history[0]?.id !== result.id && <button onClick={() => loadResult('', history[0].id)} className="pb-2 text-xs font-semibold text-brand-700 underline-offset-4 hover:underline">최신 결과로</button>}</div>}</div>
        {canRun && <button onClick={createAnalysis} disabled={running || loading || !basisDate} className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{running ? '분석 중…' : 'AI 심층 경영 분석 생성'}</button>}
        {result?.recommended_analysis_as_of && <p className={`w-full text-xs ${basisDate === result.recommended_analysis_as_of ? 'text-slate-500' : 'font-medium text-amber-700'}`}>
          ERP 데이터 기준 권장 분석일: <b>{result.recommended_analysis_as_of}</b>
          {result.erp_source?.erp_snapshot_as_of && ` (ERP 스냅샷 ${result.erp_source.erp_snapshot_as_of} 관측 기준)`}
          {basisDate !== result.recommended_analysis_as_of && ' — 현재 선택일은 ERP 데이터가 확보되지 않은 날짜여서 매출·재고·현금 전망이 비어 있는 분석이 생성될 수 있습니다.'}
        </p>}
      </div>
      <ErrorBox error={error} />
      {loading ? <Loading /> : empty ? <EmptyState title="저장된 분석 결과가 없습니다" desc="기준일을 선택해 조회하거나 권한이 있으면 AI 심층 경영 분석을 생성하세요." /> : a && <div className="space-y-4">
        <div className="ana-panel ana-meta">
          <span className="ana-meta__id">{result.display_id || `분석 결과 #${result.id}`}</span><span>생성 일시 <b>{fmtDateTime(result.created_at)}</b></span><span>경영 분석 기준일 <b>{result.as_of}</b></span>
          <span>확정 재무 실적 <b>{financialPeriodLabel(result.financial_period) || '메타데이터 없음'}</b></span>
          {result.erp_source && <span>ERP 데이터 <b>{result.erp_source.provider === 'demo_erp' ? '(시연) ' : ''}v{result.erp_source.version}</b> · 스냅샷 <b>{result.erp_source.erp_snapshot_as_of || '기준일 미기록'}</b></span>}
          <span>{result.model} · {result.reasoning_effort}</span>
          {demo && <span className="ana-meta__tag">시연 데이터 기반</span>}
          {!hasSnapshot && <span className="ana-meta__tag" style={{ background: '#FFFBEB', color: '#92400E' }}>당시 Context 스냅샷 미저장 — 그래프 미표시</span>}
        </div>

        {result?.erp_indicator_support && typeof result.erp_indicator_support === 'object' && (
          <div className="ana-panel" style={{ padding: '10px 14px' }}>
            <div className="text-xs font-semibold text-slate-500 mb-2">외부 ERP 데이터 — 지표별 분석 지원 상태</div>
            <div className="flex flex-wrap gap-1.5">
              {Object.entries(result.erp_indicator_support).map(([key, info]) => {
                if (!info || typeof info !== 'object') return null
                const ok = info.status === 'available'
                const label = info.label || key
                const cls = ok
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : 'bg-slate-50 text-slate-500 border-slate-200'
                const status = ok ? '분석 가능' : '미확보'
                const reason = ok ? '' : ((info.blocking || []).map(b => b.reason).filter(Boolean).join(' · ') || info.reason || '')
                return (
                  <span key={key} title={reason || `${label} — ${status}`}
                    className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs ${cls}`}>
                    {label} · {status}
                  </span>
                )
              })}
            </div>
            {Object.values(result.erp_indicator_support).some(i => i && i.status !== 'available') && (
              <details className="mt-2 text-xs text-slate-500">
                <summary className="cursor-pointer">미확보 지표 사유 보기</summary>
                <ul className="mt-1 space-y-0.5 pl-3 list-disc">
                  {Object.entries(result.erp_indicator_support)
                    .filter(([, i]) => i && i.status !== 'available')
                    .map(([key, i]) => (
                      <li key={key}><b>{i.label || key}</b>: {(i.blocking || []).map(b => b.reason).filter(Boolean).join(' · ') || i.reason || '필수 데이터 미확보'}</li>
                    ))}
                </ul>
              </details>
            )}
          </div>
        )}

        <section className="ana-panel ana-hero" aria-label="경영진 핵심 요약">
          <div className="ana-hero__main"><div className="ana-hero__eyebrow">경영진 핵심 요약 · {financialPeriodLabel(result.financial_period) || ''} 확정 실적 · {result.as_of} 기준 전망</div><p className="ana-hero__text">{a.executive_summary?.current_situation}</p></div>
          <div className="ana-hero__side"><h3>CEO 검토 및 의사결정 필요 사항</h3><ol className="ana-decisions">{asItems(a.executive_summary?.decisions_for_ceo).map((x, i) => <li key={i}><span>{i + 1}</span><div>{text(x)}</div></li>)}</ol></div>
        </section>
        <div className="ana-kpis">{asItems(a.executive_summary?.key_kpis).map((k, i) => {
          const pr = kpiPriority(rp, k.name)
          return <div key={i} className={`ana-kpi ana-kpi--${pr?.level || kpiTone(k.status) || 'ok'}`} title={asItems(k.evidence_ids).join(', ')}><div className="ana-kpi__name">{k.name}</div><div className="ana-kpi__value">{k.value}<small>{k.unit}</small></div><div className="ana-kpi__status">{k.status}</div><PriorityPill entry={pr} showDeadline={false} /></div>
        })}</div>
        <div className="grid gap-2 md:grid-cols-2">{riskItems[0] && <button onClick={() => setSection('outlook')} className="ana-signal ana-signal--risk"><div><small>주요 위험</small><b>{riskItems[0].title}</b><span className="mt-0.5 block text-xs opacity-80">{riskItems[0].relevance}</span></div></button>}{opportunities[0] && <button onClick={() => setSection('outlook')} className="ana-signal ana-signal--opp"><div><small>성장 기회</small><b>{opportunities[0].title}</b><span className="mt-0.5 block text-xs opacity-80">{opportunities[0].relevance}</span></div></button>}</div>
        {hasSnapshot && featured.length > 0 && <section aria-label="핵심 그래프"><div className="ana-section-head"><h2>핵심 그래프</h2><p>AI가 선정한 근거 · 분석 당시 저장 데이터</p></div><div className="ana-grid-2">{featured.map((f, i) => <div key={f.id || f.chart?.id || i} className={i === 0 ? 'ana-span-2' : ''}>{f.id ? <Visual id={f.id} d={d} insight={f.reason} /> : <RegistryExhibit exhibit={{ exhibit_type: 'chart', data_ref: f.chart.id, title: f.chart.name, commentary: f.reason }} registry={registry} />}</div>)}</div></section>}

        <nav className="ana-tabs-nav" aria-label="진단 영역">{menus.map(([key, name, count]) => <button key={key} aria-pressed={section === key} onClick={() => setSection(key)}>{name}{count != null && <span>{count}</span>}</button>)}</nav>

        {section === 'issues' && <div className="space-y-3">{sortedIssues.map((x, i) => {
          const rel = hasSnapshot ? relatedVisuals(x, d, ['facts', 'expected_impact'], 2) : { ids: [] }
          const imp = String(x.importance).toLowerCase()
          return <article key={x.issue_id || i} className={`ana-panel ana-issue ${rel.ids.length ? '' : 'ana-issue--solo'}`}>
            <div className="min-w-0 space-y-3">
              <div className="ana-issue__top"><span className={`ana-pill ana-pill--${/high|critical/.test(imp) ? 'high' : imp === 'low' ? 'low' : 'medium'}`}>중요도 {enumLabel(x.importance)}</span><PriorityPill entry={rp?.issues?.[x.issue_id]} /><span className="text-[11px] text-slate-400">{x.issue_id}</span></div>
              <h3 className="ana-issue__title">{x.title}</h3>
              <TextList title="핵심 사실·관련 수치" items={x.facts} />
              {x.expected_impact && <div><div className="ana-label mb-1">경영 영향</div><p className="text-[12.5px] leading-relaxed text-slate-700">{x.expected_impact}</p></div>}
              {x.response_timing && <div className="ana-timing"><b className="shrink-0">대응 시점</b><span>{x.response_timing}</span></div>}
              {x.recommended_action && <div className="ana-action"><b className="mb-0.5 block text-[11px]">대응 방향</b>{x.recommended_action}</div>}
              <details className="ana-more"><summary>확인된 원인 · 미확인 가설 · 근거</summary><div className="mt-2 space-y-2"><TextList title="확인된 원인" items={x.confirmed_causes} /><TextList title="미확인 가설" items={x.hypotheses} /><Evidence ids={x.evidence_ids} /></div></details>
            </div>
            {rel.ids.length > 0 && <div className="min-w-0 space-y-3"><div className="ana-label">근거 그래프</div>{rel.ids.map(id => <Visual key={id} id={id} d={d} initial={rel.scenario} compact />)}</div>}
          </article>
        })}</div>}

        {section === 'domains' && <div className="space-y-4">
          <nav className="ana-domain-nav" aria-label="분야 바로가기">{asItems(a.domain_diagnostics).map((x, i) => <a key={i} href={`#ana-domain-${i}`} onClick={e => { e.preventDefault(); document.getElementById(`ana-domain-${i}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }}><i className={`ana-dot--${String(x.status).toLowerCase()}`} />{x.domain}</a>)}</nav>
          {asItems(a.domain_diagnostics).map((x, i) => {
            const kind = domainKind(x.domain)
            const kpis = hasSnapshot ? domainKpis(kind, d) : []
            const actions = domainIssues(kind)
            return <section key={i} id={`ana-domain-${i}`} className="ana-panel ana-domain">
              <div className="ana-domain__head"><div className="flex items-center gap-2"><h3>{x.domain}</h3><span className={`ana-pill ana-pill--${/material|critical|risk/.test(String(x.status)) ? 'high' : /watch|warning/.test(String(x.status)) ? 'medium' : 'low'}`}>{enumLabel(x.status)}</span></div><span className="text-xs text-slate-500">확정 실적 {financialPeriodLabel(result.financial_period) || '-'} · 전망 기준일 {result.as_of}</span></div>
              {kpis.length > 0 && <div className="ana-domain__kpis">{kpis.map(k => <div key={k.name} className={`ana-domain__kpi ${k.tone ? `ana-domain__kpi--${k.tone}` : ''}`} title={k.title}><small>{k.name}</small><strong>{k.value}</strong>{k.sub && <span>{k.sub}</span>}</div>)}</div>}
              {hasSnapshot && kind && <DomainVisuals kind={kind} d={d} />}
              <div className="ana-analysis"><div><div className="ana-label mb-1">AI 경영 분석</div><p>{x.finding}</p><Evidence ids={x.evidence_ids} /></div>
                <div><div className="ana-label mb-1">대응 방향</div>{actions.length ? <ul>{actions.map(issue => <li key={issue.issue_id}><b>{issue.title}</b><br />{issue.recommended_action}</li>)}</ul> : <p className="text-xs text-slate-500">이 분야를 주 근거로 하는 경영 이슈가 없습니다.</p>}</div></div>
            </section>
          })}
        </div>}

        {section === 'outlook' && <div className="space-y-5">{[[riskItems, '위험', 'risk'], [opportunities, '성장 기회', 'opp']].map(([items, title, tone]) => items.length > 0 && <section key={title} className="space-y-3"><div className="ana-section-head"><h2>{title} <span className="text-sm font-medium text-slate-400">{items.length}</span></h2></div>{items.map((x, i) => {
          const rel = hasSnapshot ? relatedVisuals(x, d, ['relevance', 'impact_path'], 1) : { ids: [] }
          return <article key={i} className={`ana-panel ana-outlook ana-outlook--${tone} ${rel.ids.length ? '' : '!grid-cols-1'}`}>
            <div className="min-w-0 space-y-3"><h3 className="ana-issue__title">{x.title}</h3>
              {x.relevance && <div><div className="ana-label mb-1">기업 관련성</div><p className="text-[12.5px] leading-relaxed text-slate-700">{x.relevance}</p></div>}
              {x.impact_path && <div><div className="ana-label mb-1">영향 경로</div><p className="text-[12.5px] leading-relaxed text-slate-700">{x.impact_path}</p></div>}
              <TextList title="모니터링 지표" items={x.monitoring_signals} />
              <details className="ana-more"><summary>확인 조건·불확실성 · 관련 시나리오 · 근거</summary><div className="mt-2 space-y-2"><p className="text-[12.5px] text-slate-700">{x.conditions_and_uncertainty}</p><TextList title="관련 시나리오" items={asItems(x.scenario_refs).map(scenarioLabel)} /><Evidence ids={x.evidence_ids} /></div></details>
            </div>
            {rel.ids.length > 0 && <div className="min-w-0">{rel.ids.map(id => <Visual key={id} id={id} d={d} initial={rel.scenario} compact />)}</div>}
          </article>
        })}</section>)}</div>}

        {section === 'strategies' && <div className="space-y-3">{asItems(a.strategies).map(x => <article key={x.strategy_id} className="ana-panel ana-strategy">
          <div className="flex flex-wrap items-center gap-2"><span className={`ana-pill ana-pill--${/high|높음|1/.test(String(x.priority)) ? 'high' : 'medium'}`}>우선순위 {enumLabel(x.priority)}</span><PriorityPill entry={rp?.strategies?.[x.strategy_id]} /><h3 className="ana-issue__title">{x.name}</h3><span className="text-[11px] text-slate-400">{x.strategy_id}</span></div>
          <p className="mt-2 text-[13px] leading-relaxed text-slate-700"><b className="text-slate-900">목표 · 해결 과제</b> {x.problem}</p>
          <div className="mt-3 grid gap-4 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
            <div><div className="ana-label">주요 실행 항목</div><ol className="ana-steps">{asItems(x.actions).map((s, i) => <li key={i}><span>{text(s)}</span></li>)}</ol></div>
            <div className="space-y-2"><div className="ana-strategy__cell"><div className="ana-label">기대 효과</div>{asItems(x.effects).map((e, i) => <div key={i}>{text(e)}</div>)}<div className="mt-1 text-[11px] text-slate-500">정량 효과는 시뮬레이션 전 미확정</div></div><div className="ana-strategy__cell"><div className="ana-label">비용·제약</div>{text(x.costs_constraints)}</div></div>
          </div>
          <div className="ana-strategy__grid">
            <div className="ana-strategy__cell"><div className="ana-label">담당 부서</div>{x.department}</div>
            <div className="ana-strategy__cell"><div className="ana-label">실행 시점</div>{x.timing}</div>
            <div className="ana-strategy__cell" style={{ gridColumn: 'span 2' }}><div className="ana-label">필요한 경영진 승인</div>{x.ceo_decision}</div>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2"><span className="ana-label">관련 이슈</span>{asItems(x.issue_ids).map(id => <button key={id} onClick={() => setSection('issues')} className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11.5px] text-slate-700 hover:border-brand-300">{issueById[id] || id}</button>)}</div>
          <details className="ana-more mt-3"><summary>다른 전략과의 관계 · 성과 측정 지표 · 근거</summary><div className="mt-2 space-y-3"><DataFields data={{ interactions: x.interactions, metrics: x.metrics, simulation_needed: x.simulation_needed }} /><Evidence ids={x.evidence_ids} /></div></details>
          <Link className="mt-3 inline-flex text-sm font-semibold text-brand-700 underline-offset-4 hover:underline" to={`/app/simulation?analysis_result_id=${result.id}&strategy_id=${encodeURIComponent(x.strategy_id)}`}>위험 시뮬레이션에서 검토 →</Link>
        </article>)}</div>}

        {section === 'alternatives' && <div className="space-y-3">{asItems(a.strategy_alternatives).map((x, i) => <article key={i} className="ana-panel p-5">
          <h3 className="ana-issue__title">{x.decision}</h3>
          {Array.isArray(x.alternatives) && Array.isArray(x.comparison) && x.alternatives.length === x.comparison.length
            ? <table className="ana-alt-table mt-3"><thead><tr><th className="!bg-white text-xs text-slate-500">대안</th><th className="!bg-white !w-auto text-xs text-slate-500">핵심 차이 · 장단점</th></tr></thead><tbody>{x.alternatives.map((option, j) => <tr key={j}><th><span className="mr-2 inline-grid h-5 w-5 place-items-center rounded bg-slate-200 text-[11px]">{String.fromCharCode(65 + j)}</span>{option}</th><td className="text-slate-700">{x.comparison[j]}</td></tr>)}</tbody></table>
            : <div className="mt-3 space-y-2"><TextList title="대안" items={x.alternatives} /><TextList title="비교" items={x.comparison} /></div>}
          <div className="mt-3 grid gap-3 lg:grid-cols-2"><div className="ana-recommend"><b className="mb-1 block text-[11px]">AI 권장 방향</b>{x.recommendation}</div><div className="rounded-[10px] border border-slate-200 p-3"><TextList title="전제 조건 · 위험" items={x.conditions} /></div></div>
          <Evidence ids={x.evidence_ids} />
        </article>)}<p className="text-xs text-slate-500">대안별 정량 시나리오 결과가 이 분석에 저장되지 않아 비교 그래프는 제공하지 않습니다. 위험 시뮬레이션에서 별도로 계산할 수 있습니다.</p></div>}

        {section === 'evidence' && <div className="space-y-4">
          <section className="ana-panel p-5"><div className="ana-section-head"><h2>내부·외부환경 연관 분석</h2></div><DataFields data={a.integrated_analysis} /></section>
          <section className="ana-panel p-5"><div className="ana-section-head"><h2>분석 근거 및 한계</h2></div><DataFields data={a.evidence_and_limits} skip={['evidence_ids']} /><Evidence ids={a.evidence_and_limits?.evidence_ids} />
            {(result.data_limitations || []).length > 0 && <div className="mt-3"><TextList title="데이터 한계·추가 필요 자료" items={result.data_limitations} /></div>}
            {!evEntries.length && <p className="mt-3 text-xs text-amber-700">저장 결과에는 당시 근거 registry와 원문 URL이 포함되지 않아 출처 상세는 미저장입니다. 근거 ID만 표시하며 최신 자료로 대체하지 않았습니다.</p>}</section>
          {evEntries.length > 0 && <section className="ana-panel p-5"><div className="ana-section-head"><h2>근거 데이터 (분석 당시 저장본)</h2><p>기술 ID는 마우스를 올리면 확인할 수 있습니다</p></div><div className="overflow-x-auto"><table className="ana-mini-table min-w-[720px]"><thead><tr><th>지표</th><th>상태</th><th>출처</th><th>관측 기준</th><th>단위</th><th>데이터 구분</th><th>원문</th></tr></thead><tbody>{evEntries.map(e => <tr key={e.id}><td title={e.id}><b className="font-semibold text-slate-800">{EV_NAMES[e.name] || e.name || e.id}</b><div className="text-[10.5px] text-slate-400">{e.id}</div></td><td>{evStatusLabel(e.status)}</td><td>{asItems(e.source).join(' · ') || '-'}</td><td>{evidenceBasisLabel(e, n => tables.find(t => t.name === n)?.data) || '-'}</td><td>{e.unit === 'mixed' ? '항목별 원천 단위' : e.unit === 'contract_currency' ? '계약 통화' : e.unit || '-'}</td><td>{e.generated_data === true ? '시연' : e.generated_data === false ? '실제' : '-'}</td><td>{e.source_url ? <a className="text-brand-700 underline" href={e.source_url} target="_blank" rel="noreferrer">링크</a> : '-'}</td></tr>)}</tbody></table></div>
            {detectedRisks && <details className="ana-more mt-3"><summary>탐지된 위험(정량 근거) 펼쳐보기</summary><div className="mt-2"><RegistryTable value={detectedRisks.data} /></div></details>}
            <details className="ana-more mt-3"><summary>원본 데이터 표 펼쳐보기 ({tables.length}개)</summary><div className="mt-3 space-y-4">{tables.filter(t => t.id !== 'table:detected_risks').map(t => <details key={t.id} className="rounded-lg border border-slate-200 p-3"><summary className="cursor-pointer text-sm font-semibold text-slate-800">{EV_NAMES[t.name] || t.name} <span className="ml-1 text-[11px] font-normal text-slate-400">{t.id}</span></summary><div className="mt-2 max-h-[32rem] overflow-auto"><RegistryTable value={t.data} /></div></details>)}</div></details>
            <p className="mt-3 text-xs text-slate-500">분석 시점의 불변 스냅샷 근거입니다. 최신 데이터로 대체하지 않았습니다.</p></section>}
          {financeSources.length > 0 && <section className="ana-panel p-5"><div className="ana-section-head"><h2>외부 사건 출처</h2></div><ul className="space-y-2 text-xs">{financeSources.map((s, i) => <li key={i} className="rounded-lg border border-slate-200 p-3"><div className="flex flex-wrap items-center gap-2"><b className="text-slate-800">{s.title}</b>{(s.event_date || s.date) && <span className="rounded bg-slate-100 px-1.5 py-0.5">{s.event_date || s.date}</span>}{s.event_type && <span className="rounded bg-blue-50 px-1.5 py-0.5 text-blue-700">{s.event_type}</span>}</div>{s.summary && <p className="mt-1 text-slate-600">{s.summary}</p>}{(s.source_urls || s.urls || []).length > 0 && <div className="mt-1 flex flex-wrap gap-2">{(s.source_urls || s.urls).map((u, j) => <a key={j} className="break-all text-brand-700 underline" href={u} target="_blank" rel="noreferrer">원문 {j + 1}</a>)}</div>}</li>)}</ul></section>}
        </div>}
      </div>}
    </>}
  </div>
}
