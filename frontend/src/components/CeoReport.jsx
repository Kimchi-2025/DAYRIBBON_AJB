// CEO 월간 경영 보고서(프레임 v2) — 저장된 보고서 content만 렌더링한다(조회·인쇄 시 AI·최신 API 호출 없음).
// 그래프는 AI 경영 분석과 같은 공통 컴포넌트(analysisVisuals·dashboardCharts)를 분석 당시 registry로 그린다.
import React, { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { Line, LineChart, ResponsiveContainer, YAxis } from 'recharts'
import { fmtDateTime } from '../api'
import { PriorityPill, PRIORITY_RANK, Unavailable, Visual, evidenceBasisLabel, kpiPriority, snapshotData } from './analysisVisuals'
import { RegistryExhibit, RegistryTable } from './MonthlyReport'
import './CeoReport.css'

const VISUAL_CODE = {
  'visual:financial_trend': 'A1', 'visual:operating_margin': 'A2', 'visual:cost_mix': 'A3', 'visual:profit_bridge': 'A4',
  'visual:orders_delivery': 'B1', 'visual:customer_concentration': 'B2', 'visual:product_profitability': 'B3', 'visual:delivery_punctuality': 'B4',
  'visual:inventory_trajectory': 'C1', 'visual:material_shortage': 'C3', 'visual:production_plan': 'D1', 'visual:product_attainment': 'D2',
  'visual:yield_trend': 'D3', 'visual:cash_forecast': 'E1', 'visual:cash_flows': 'E2', 'visual:receivables_aging': 'E3', 'visual:fx_schedule': 'E4',
  'visual:external_indicators': 'F1',
}
// 시계열·복합 그래프는 전체 폭, 도넛·순위형은 2열
const WIDE = new Set(['A1', 'A2', 'B1', 'C1', 'C3', 'D1', 'E1', 'E2', 'E3', 'F1'])
const EV_NAMES = { financial: '재무 실적(내부·ERP)', sales: '영업·수주·납품(ERP)', order_backlog: '수주잔고(ERP)', purchasing: '구매·발주(ERP)', inventory: '재고·자재 전망(ERP)', production: '생산·품질(ERP)', liquidity: '채권·채무·대출(ERP)', foreign_exposure: '외화 노출(ERP)', cash_flow: '13주 현금흐름 전망(ERP)', integrated_impacts: '내부·외부 통합 영향', external_environment: '외부 시장 지표(Finance)', finance_event_analysis: '외부 사건 분석(Finance)', detected_risks: '탐지된 경영 위험(ERP 평가)' }
const won = v => v == null || !Number.isFinite(Number(v)) ? '미확보' : `${(Number(v) / 1e8).toLocaleString('ko-KR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}억원`
const wonFull = v => v == null ? '미확보' : `${Math.round(Number(v)).toLocaleString('ko-KR')}원`
const pct = (v, d = 2) => v == null || !Number.isFinite(Number(v)) ? '미확보' : `${Number(v).toLocaleString('ko-KR', { minimumFractionDigits: d, maximumFractionDigits: d })}%`
const signed = (v, unit = '%', d = 2) => v == null || !Number.isFinite(Number(v)) ? '-' : `${Number(v) > 0 ? '+' : ''}${Number(v).toLocaleString('ko-KR', { maximumFractionDigits: d })}${unit}`
const items = v => v == null ? [] : Array.isArray(v) ? v : [v]
const text = v => typeof v === 'string' ? v : v == null ? '' : JSON.stringify(v)
const importanceTone = v => /high|critical|높음|긴급/i.test(String(v)) ? 'high' : /low|낮음/i.test(String(v)) ? 'low' : 'medium'
const importanceLabel = v => ({ high: '높음', critical: '긴급', medium: '보통', low: '낮음' }[String(v).toLowerCase()] || v || '-')
const monthKo = p => p ? `${Number(p.slice(0, 4))}년 ${Number(p.slice(5, 7))}월` : ''

function Spark({ data, k, color = '#2563EB' }) {
  if (!data || data.length < 2) return null
  return <div className="ceo-kpi__spark"><ResponsiveContainer width="100%" height="100%"><LineChart data={data}><YAxis hide domain={['dataMin', 'dataMax']} /><Line dataKey={k} stroke={color} strokeWidth={1.6} dot={false} isAnimationActive={false} connectNulls={false} /></LineChart></ResponsiveContainer></div>
}

// 공통 핵심 KPI — 분석 당시 저장된 표 데이터에서만 계산(새 수치 생성 없음, 단순 단위 변환·차이만)
function coreKpis(d) {
  const f = d.financial || {}, t = f.trend || [], last = t.at(-1), prev = t.at(-2), g = d.goals || {}
  const s = d.sales || {}, p = d.production || {}, cash = d.cash?.base
  const krw = (s.new_order_change || []).find(r => r.currency === 'KRW')
  const done = (s.delivery_monthly_punctuality || []).filter(r => r.month < d.asOfMonth)
  const pm = (p.monthly || []).at(-1)
  return [
    last && { name: '매출액', period: last.month, value: won(f.revenue ?? last.revenue), exact: wonFull(f.revenue ?? last.revenue), compare: [`전월 ${signed(f.revenue_mom_percent)}`, `전년 동월 ${signed(f.revenue_yoy_percent)}`], target: g.monthly_revenue?.value != null ? `목표 ${won(g.monthly_revenue.value)}` : null, tone: g.monthly_revenue?.value != null && (f.revenue ?? last.revenue) < g.monthly_revenue.value ? 'warn' : '', spark: t, k: 'revenue' },
    last && { name: '영업이익', period: last.month, value: won(f.operating_profit ?? last.operating_profit), exact: wonFull(f.operating_profit ?? last.operating_profit), compare: [f.operating_profit_change_bridge ? `전월 대비 ${signed(f.operating_profit_change_bridge.operating_profit_change / 1e8, '억원')}` : prev ? `전월 ${won(prev.operating_profit)}` : null], spark: t, k: 'operating_profit', color: '#0D9488' },
    last && { name: '영업이익률', period: last.month, value: pct(f.operating_margin_percent ?? last.operating_margin_percent), compare: [prev ? `전월 ${pct(prev.operating_margin_percent)} (${signed((f.operating_margin_percent ?? last.operating_margin_percent) - prev.operating_margin_percent, '%p')})` : null], target: g.operating_margin?.value != null ? `목표 ${pct(g.operating_margin.value, 1)}` : null, tone: g.operating_margin?.value != null && (f.operating_margin_percent ?? last.operating_margin_percent) < g.operating_margin.value ? 'bad' : '', spark: t, k: 'operating_margin_percent', color: '#0D9488' },
    cash && { name: '13주 최저 현금', period: '기본 전망', value: won(cash.minimum_balance), exact: wonFull(cash.minimum_balance), compare: [`최초 현금 부족 ${cash.first_cash_shortage || '없음'}`, `최소 운영자금 확보 필요 ${won(cash.additional_liquidity_required)}`], tone: cash.minimum_balance < 0 ? 'bad' : '' },
    krw && { name: '원화 신규 확정 수주', period: krw.month, value: won(krw.current_amount), exact: wonFull(krw.current_amount), compare: [`전월 ${signed(krw.change_percent)}`], target: g.new_orders?.value != null ? `목표 ${won(g.new_orders.value)}` : null, tone: g.new_orders?.value != null && krw.current_amount < g.new_orders.value ? 'warn' : '', spark: (s.monthly_confirmed || []).filter(r => r.currency === 'KRW' && r.month < d.asOfMonth), k: 'amount' },
    pm && { name: '생산계획 달성률', period: pm.month, value: pct(pm.attainment_percent), compare: [`계획 ${Number(pm.planned_qty).toLocaleString('ko-KR')} / 실적 ${Number(pm.produced_qty).toLocaleString('ko-KR')} ${pm.unit || ''}`], target: g.production_attainment?.value != null ? `목표 ${pct(g.production_attainment.value, 0)}` : null, tone: g.production_attainment?.value != null && pm.attainment_percent < g.production_attainment.value ? 'warn' : '', spark: p.monthly, k: 'attainment_percent' },
    done.length > 0 && { name: '납기 준수율', period: done.at(-1).month, value: pct(done.at(-1).percent, 1), compare: [`${done.at(-1).on_time}/${done.at(-1).count}건`, s.delivery_on_time ? `기간 누적 ${pct(s.delivery_on_time.percent, 1)}` : null], target: g.on_time_delivery?.value != null ? `목표 ${pct(g.on_time_delivery.value, 0)}` : null, tone: g.on_time_delivery?.value != null && done.at(-1).percent < g.on_time_delivery.value ? 'warn' : '', spark: done, k: 'percent' },
    pm?.yield_percent != null && { name: '수율', period: pm.month, value: pct(pm.yield_percent), compare: [`불량률 ${pct(pm.defect_percent)}`], target: g.yield?.value != null ? `목표 ${pct(g.yield.value, 1)}` : null, tone: g.yield?.value != null && pm.yield_percent < g.yield.value ? 'bad' : '', spark: p.monthly, k: 'yield_percent', color: '#0D9488' },
  ].filter(Boolean)
}

function RunningHead({ company, period, label }) {
  return <div className="ceo-running"><span>{company} · {monthKo(period)} 월간 경영 보고서</span><span>{label}</span></div>
}

function Exhibit({ exhibit, d, registry, visuals, compact = false }) {
  const code = VISUAL_CODE[exhibit.data_ref]
  const body = exhibit.exhibit_type === 'visual'
    ? (code ? <Visual id={code} d={d} insight={exhibit.commentary || undefined} initialView={/채권/.test(exhibit.title || '') ? 'receivables' : 'revenue'} compact={compact && code === 'E1'} initial="base" showUnavailable /> : null)
    : exhibit.exhibit_type === 'table'
      ? <figure className="ana-chart"><div className="ana-chart__head"><figcaption>{exhibit.title}</figcaption></div><div className="max-h-[26rem] overflow-auto"><RegistryTable value={registry.find(r => r.id === exhibit.data_ref)?.data} /></div>{exhibit.commentary && <p className="ana-chart__insight">{exhibit.commentary}</p>}</figure>
      : <RegistryExhibit exhibit={exhibit} registry={registry} />
  if (!body) return null
  return <div className={`ceo-exhibit ${code && WIDE.has(code) ? 'ceo-exhibit--wide' : ''}`}>
    {exhibit.title && exhibit.exhibit_type === 'visual' && exhibit.title !== visuals?.get(exhibit.data_ref)?.title && <h4 className="ceo-exhibit__title">{exhibit.title}</h4>}
    {body}
    {exhibit.selected_by === 'ai' && exhibit.selection_reason && <p className="ceo-exhibit__reason">AI 선정 이유 · {exhibit.selection_reason}</p>}
  </div>
}

function CashScenarioTable({ d }) {
  const rows = [['base', '기본 전망'], ['confirmed', '확정 거래'], ['investment', '투자 포함']].filter(([k]) => d.cash?.[k])
  if (!rows.length) return null
  return <table className="ceo-table ceo-keep"><thead><tr><th>시나리오</th><th className="text-right">13주 최저 잔액</th><th>최저일</th><th>최초 현금 부족</th><th>최소 운영자금 미달</th><th className="text-right">0원 회복 필요액</th><th className="text-right">최소 운영자금 확보 필요액</th></tr></thead>
    <tbody>{rows.map(([k, name]) => { const s = d.cash[k]; return <tr key={k}><td><b>{name}</b><div className="ceo-muted">{s.assumption}</div></td><td className={`text-right tabular-nums ${s.minimum_balance < 0 ? 'ceo-neg' : ''}`}>{won(s.minimum_balance)}</td><td>{s.minimum_date || '-'}</td><td className={s.first_cash_shortage ? 'ceo-neg' : ''}>{s.first_cash_shortage || '없음'}</td><td>{s.first_below_minimum || '없음'}</td><td className="text-right tabular-nums">{s.minimum_balance < 0 ? won(-s.minimum_balance) : '0'}</td><td className="text-right tabular-nums">{won(s.additional_liquidity_required)}</td></tr> })}</tbody>
    <caption>최소 운영자금 기준 {won(d.goals?.minimum_operating_cash?.value)} · 최저 잔액·최저일은 시나리오 요약의 일별 계산 기준이며 주간 말 잔액 그래프의 날짜와 다를 수 있음 · 0원 회복 필요액은 최저 잔액의 부족분</caption></table>
}

export default function CeoReport({ detail }) {
  const report = detail.content.report
  const context = detail.content.report_context || {}
  // 공통 대응 긴급도 — 신규 보고서는 저장본, 기존 보고서는 조회 시점 파생본(원본 불변)
  const rp = detail.content.response_priority || context.response_priority
  const meta = detail.content.metadata || {}
  const prov = context.provenance || {}
  const ex = report.executive_summary || {}
  const company = context.company?.name || '기업'
  const period = detail.period
  const d = useMemo(() => snapshotData({
    as_of: context.analysis_as_of, table_registry: context.table_registry, chart_registry: context.chart_registry,
    evidence_registry: context.evidence_registry, goals: context.goals, risk_thresholds: context.risk_thresholds,
    financial_period: context.financial_period,
    erp_source: { erp_snapshot_as_of: prov.erp_snapshot_as_of, generated_data: prov.erp_provider === 'demo_erp' ? true : null },
  }), [context, prov])
  const registry = [...(context.chart_registry || []), ...(context.table_registry || [])]
  const visuals = new Map((context.visual_registry || []).map(v => [v.id, v]))
  const issues = new Map((context.analysis_result?.analysis?.key_issues || []).map(i => [i.issue_id, i]))
  const strategies = new Map((context.analysis_result?.analysis?.strategies || []).map(s => [s.strategy_id, s]))
  const demo = prov.erp_provider === 'demo_erp' || (context.evidence_registry || []).some(e => e.generated_data)
  const kpis = coreKpis(d)
  const finPeriod = typeof context.financial_period === 'string' ? context.financial_period : [context.financial_period?.from, context.financial_period?.to].filter(Boolean).join(' ~ ')
  const sections = report.sections || []
  const toc = [['A', '경영진 핵심 요약'], ...sections.map(s => [s.letter, s.title]), ['H', '전략과 실행'], ['I', '분석 근거 및 출처']]
  const external = (context.table_registry || []).find(t => t.name === 'external_environment')?.data
  const extDates = (external?.indicators || []).map(i => i.observation_date).filter(Boolean).sort()
  const tablesByName = Object.fromEntries((context.table_registry || []).map(t => [t.name, t.data]))

  return <article className="ceo-doc">
    {/* 표지 */}
    <section className="ceo-cover">
      <div className="ceo-cover__band"><span>dayribbon · CEO 월간 경영 보고서</span>{demo && <span className="ceo-cover__demo">시연 데이터 기반 보고서</span>}</div>
      <div className="ceo-cover__body">
        <p className="ceo-cover__company">{monthKo(period)} 월간 경영 보고서{context.company?.industry ? ` · ${context.company.industry}` : ''}</p>
        <h1>{report.report_title}</h1>
        <p className="ceo-cover__subtitle">{report.report_subtitle}</p>
        <dl className="ceo-cover__meta">
          <div><dt>보고서 ID</dt><dd>{detail.display_id || `보고서 #${detail.id}`}</dd></div>
          <div><dt>보고서 작성 일시</dt><dd>{fmtDateTime(detail.created_at)} (KST)</dd></div>
          <div><dt>보고 대상 재무 실적</dt><dd>{finPeriod || period}</dd></div>
          <div><dt>경영 분석 기준일</dt><dd>{context.analysis_as_of}{demo ? ' (시연 기준일)' : ''}</dd></div>
          <div><dt>ERP 데이터</dt><dd>{prov.erp_provider === 'demo_erp' ? '시연 ERP ' : 'ERP '}v{prov.erp_version || '-'} · 스냅샷 {prov.erp_snapshot_as_of || '-'}</dd></div>
          <div><dt>외부 데이터 관측</dt><dd>{extDates.length ? `${extDates[0]} ~ ${extDates.at(-1)} 관측값` : '관측값 미확보'}</dd></div>
          <div><dt>기반 AI 경영 분석</dt><dd>{meta.analysis_display_id || context.analysis_display_id || `분석 #${meta.analysis_result_id}`} · 생성 {fmtDateTime(context.analysis_result?.created_at)}</dd></div>
          <div><dt>편집</dt><dd>AI 보고서 편집 · {meta.model} · 원본 분석 수치 검증 완료</dd></div>
        </dl>
        <ol className="ceo-cover__toc">{toc.map(([l, t]) => <li key={l}><b>{l}</b>{t}</li>)}</ol>
      </div>
      <p className="ceo-cover__note">본 보고서는 저장된 AI 종합 경영 분석과 분석 당시 데이터만 사용해 작성되었습니다. 전략은 검토 제안이며 최종 의사결정은 경영진이 수행합니다.{demo ? ' 시연용 ERP 데이터로 작성되어 실제 기업 실적이 아닙니다.' : ''}</p>
    </section>

    {/* A. 경영진 핵심 요약 */}
    <section className="ceo-page ceo-page--break" id="ceo-A">
      <RunningHead company={company} period={period} label="A. 경영진 핵심 요약" />
      <h2 className="ceo-h2"><span>A</span>경영진 핵심 요약</h2>
      <div className="ceo-judgment ceo-keep"><p className="ceo-judgment__label">A1 · 종합 경영 판단</p><p className="ceo-judgment__headline">{ex.headline}</p><p className="ceo-judgment__text">{ex.overall_judgment}</p>
        {items(ex.key_messages).length > 0 && <ul className="ceo-messages">{items(ex.key_messages).map((m, i) => <li key={i}>{text(m)}</li>)}</ul>}</div>
      <h3 className="ceo-h3">A2 · 핵심 경영 KPI <small>확정 실적 {finPeriod ? finPeriod.slice(0, 7) : period} · 전망은 {context.analysis_as_of} 기준</small></h3>
      <div className="ceo-kpis ceo-keep">{kpis.map(k => { const pr = kpiPriority(rp, k.name); return <div key={k.name} className={`ceo-kpi ${pr?.level ? `ceo-kpi--${pr.level}` : k.tone ? `ceo-kpi--${k.tone}` : ''}`} title={k.exact}>
        <div className="ceo-kpi__name">{k.name}<span>{k.period}</span></div><div className="ceo-kpi__value">{k.value}</div>
        <div className="ceo-kpi__compare">{k.compare.filter(Boolean).map((c, i) => <span key={i}>{c}</span>)}{k.target && <span className="ceo-kpi__target">{k.target}</span>}</div>
        <PriorityPill entry={pr} showDeadline={false} className="ceo-kpi__prio" />
        <Spark data={k.spark} k={k.k} color={k.color} /></div> })}</div>
      <h3 className="ceo-h3">A3 · 주요 경영 이슈</h3>
      <div className="ceo-issues">{[...items(ex.key_issues)].sort((x, y) => (PRIORITY_RANK[rp?.issues?.[x.issue_id]?.level] ?? 9) - (PRIORITY_RANK[rp?.issues?.[y.issue_id]?.level] ?? 9)).map((x, i) => { const pr = rp?.issues?.[x.issue_id]; return <div key={x.issue_id || i} className={`ceo-issue ceo-keep ceo-issue--${pr?.level || importanceTone(x.importance)}`}>
        <div className="ceo-issue__head"><span className="ceo-issue__no">{i + 1}</span><b>{x.title || issues.get(x.issue_id)?.title}</b><PriorityPill entry={pr} /><span className={`ceo-pill ceo-pill--${importanceTone(x.importance)}`}>중요도 {importanceLabel(x.importance)}</span></div>
        <dl className="ceo-issue__grid"><div><dt>문제</dt><dd>{x.problem}</dd></div><div><dt>규모</dt><dd>{x.scale}</dd></div><div><dt>영향 시점</dt><dd>{x.timing}</dd></div><div><dt>기업 영향</dt><dd>{x.impact}</dd></div><div className="ceo-issue__resp"><dt>대응 방향</dt><dd>{x.response}</dd></div></dl>
        {pr?.reason && <p className="ceo-issue__prio-reason">{pr.reason}</p>}
      </div> })}</div>
      {items(ex.key_risks).length > 0 && <div className="ceo-note ceo-keep"><b>기타 관찰 위험</b><ul>{items(ex.key_risks).map((r, i) => <li key={i}>{text(r)}</li>)}</ul></div>}
      <div className="ceo-two ceo-keep">
        <div><h3 className="ceo-h3">A4 · 주요 성장 기회</h3>{items(ex.growth_opportunities).length ? items(ex.growth_opportunities).map((o, i) => <div key={i} className="ceo-opp"><b>{typeof o === 'string' ? o : o.title}</b>{o.basis && <p>{o.basis}</p>}{o.conditions && <p className="ceo-muted">확인 조건 · {o.conditions}</p>}</div>) : <p className="ceo-muted">이번 분석에서 근거가 충분한 성장 기회는 별도로 제시하지 않았습니다.</p>}</div>
        <div><h3 className="ceo-h3">A5 · CEO 의사결정 사항</h3><ol className="ceo-decisions">{items(ex.ceo_decisions).map((c, i) => <li key={i}><span>{i + 1}</span><div><b>{typeof c === 'string' ? c : c.decision}</b>{c.timing && <p className="ceo-decisions__when">{c.timing}</p>}{c.rationale && <p>{c.rationale}</p>}</div></li>)}</ol></div>
      </div>
      {items(ex.summary_visual_refs).length > 0 && <><p className="ceo-print-only ceo-muted">A6 · 핵심 그래프({items(ex.summary_visual_refs).map(r => visuals.get(r)?.title).filter(Boolean).join(', ')})는 인쇄본에서 중복을 피하기 위해 해당 상세 섹션에 수록했습니다.</p><h3 className="ceo-h3 ceo-screen-only">A6 · 핵심 그래프</h3><div className="ceo-exhibits ceo-exhibits--summary ceo-screen-only">{items(ex.summary_visual_refs).map(ref => <Exhibit key={ref} exhibit={{ exhibit_type: 'visual', data_ref: ref, title: '', commentary: '' }} d={d} registry={registry} compact />)}</div></>}
    </section>

    {/* B~G */}
    {sections.map(s => <section key={s.section_id} className={`ceo-page ${s.section_id === 'cash' ? 'ceo-page--break' : ''}`} id={`ceo-${s.letter}`}>
      <div className="ceo-section-head"><RunningHead company={company} period={period} label={`${s.letter}. ${s.title}`} />
      <h2 className="ceo-h2"><span>{s.letter}</span>{s.title}</h2>
      <p className="ceo-section-basis">{s.section_id === 'cash' ? `${context.analysis_as_of} 기준 13주 전망 · ERP 스냅샷 ${prov.erp_snapshot_as_of || '-'}` : s.section_id === 'external' ? `저장된 외부 관측값 기준${extDates.length ? ` · 관측 ${extDates[0]} ~ ${extDates.at(-1)}` : ''}` : `확정 실적 ${finPeriod ? finPeriod.slice(0, 7) : period} 중심 · 진행 월은 ${context.analysis_as_of} 까지 누적 현황`}</p>
      <div className="ceo-section-lead ceo-keep"><p className="ceo-section-lead__headline">{s.headline}</p><p>{s.short_commentary}</p>
        {items(s.key_points).length > 0 && <ul>{items(s.key_points).map((k, i) => <li key={i}>{text(k)}</li>)}</ul>}</div></div>
      {s.section_id === 'cash' && <CashScenarioTable d={d} />}
      <div className="ceo-exhibits">{items(s.exhibits).map(e => <Exhibit key={e.data_ref} exhibit={e} d={d} registry={registry} visuals={visuals} />)}</div>
      {s.section_id === 'supply' && visuals.get('visual:inventory_trajectory') && !visuals.get('visual:inventory_trajectory').available && <Unavailable className="ceo-keep" title="원자재 미래 재고 전망(일자별)" reason="이 보고서의 기반 분석에는 일자별 재고 전망이 저장되지 않아 부족량 비교와 최초 부족일로 대신합니다. 최신 데이터를 과거 분석에 삽입하지 않습니다." />}
      {s.section_id === 'external' && !(context.finance_source_registry || []).length && <Unavailable className="ceo-keep" title="외부 사건·정책·공시" reason="기반 분석에 연결된 외부 사건 자료가 0건입니다. 사건이 없었다는 뜻이 아니라 분석 당시 연결된 사건 자료가 없다는 뜻입니다. 지표 시계열도 저장되지 않아 추세 그래프를 만들지 않았습니다." />}
    </section>)}

    {/* H. 전략과 실행 */}
    <section className="ceo-page ceo-page--break" id="ceo-H">
      <RunningHead company={company} period={period} label="H. 전략과 실행" />
      <h2 className="ceo-h2"><span>H</span>전략과 실행</h2>
      <div className="ceo-strategies">{[...items(report.strategy_action_plan)].sort((x, y) => (PRIORITY_RANK[rp?.strategies?.[x.strategy_id]?.level] ?? 9) - (PRIORITY_RANK[rp?.strategies?.[y.strategy_id]?.level] ?? 9)).map((p, i) => { const pr = rp?.strategies?.[p.strategy_id]; return <div key={p.strategy_id} className="ceo-strategy ceo-keep">
        <div className="ceo-strategy__head"><span className="ceo-issue__no">{i + 1}</span><b>{p.name || strategies.get(p.strategy_id)?.name}</b><PriorityPill entry={pr} /><span className={`ceo-pill ceo-pill--${importanceTone(p.priority)}`}>우선순위 {importanceLabel(p.priority)}</span></div>
        <p className="ceo-strategy__problem"><b>해결 과제</b> {p.problem}</p>
        <div className="ceo-strategy__grid">
          <div><dt>핵심 실행</dt><dd><ol>{items(p.actions).map((a, j) => <li key={j}>{text(a)}</li>)}</ol></dd></div>
          <div className="ceo-strategy__side"><dl><dt>담당 부서</dt><dd>{p.department}</dd><dt>실행 시점</dt><dd>{p.timing}</dd><dt>CEO 결정·승인</dt><dd>{p.ceo_approval}</dd>{items(p.preconditions).length > 0 && <><dt>전제 조건</dt><dd>{items(p.preconditions).map(text).join(' · ')}</dd></>}</dl></div>
        </div>
        {items(p.effects).length > 0 && <p className="ceo-muted">기대 효과(정성) · {items(p.effects).map(text).join(' · ')}{p.simulation_needed ? ' · 정량 효과는 위험 시뮬레이션 전 미확정' : ''}</p>}
      </div> })}</div>
      {items(report.alternative_comparisons).length > 0 && <><h3 className="ceo-h3">주요 의사결정 대안 비교</h3>{items(report.alternative_comparisons).map((a, i) => <div key={i} className="ceo-alt ceo-keep"><b>{a.decision}</b>
        <table className="ceo-table"><tbody>{items(a.alternatives).map((alt, j) => <tr key={j}><th>{String.fromCharCode(65 + j)}. {text(alt)}</th><td>{text(items(a.comparison)[j])}</td></tr>)}</tbody></table>
        <p className="ceo-recommend">권장 방향 · {a.recommendation}</p>{items(a.conditions).length > 0 && <p className="ceo-muted">전제 조건 · {items(a.conditions).map(text).join(' · ')}</p>}</div>)}</>}
    </section>

    {/* I. 분석 근거 및 출처 */}
    <section className="ceo-page" id="ceo-I">
      <div className="ceo-section-head"><RunningHead company={company} period={period} label="I. 분석 근거 및 출처" />
      <h2 className="ceo-h2"><span>I</span>분석 근거 및 출처</h2></div>
      <table className="ceo-table ceo-keep"><tbody>
        <tr><th>기반 AI 경영 분석</th><td>{meta.analysis_display_id || context.analysis_display_id || '-'} · 생성 {fmtDateTime(context.analysis_result?.created_at)} (KST)</td></tr>
        <tr><th>보고서</th><td>{detail.display_id} · 작성 {fmtDateTime(detail.created_at)} (KST) · 프레임 {meta.report_frame_version} · AI 편집 호출 {meta.llm_calls ?? 1}회</td></tr>
        <tr><th>재무 실적 대상 기간</th><td>{finPeriod || period} (완료 월 확정 실적)</td></tr>
        <tr><th>경영 분석 기준일 · ERP</th><td>{context.analysis_as_of} · {prov.erp_provider === 'demo_erp' ? '시연 ERP' : 'ERP'} v{prov.erp_version} · 스냅샷 {prov.erp_snapshot_as_of}</td></tr>
        <tr><th>외부 데이터</th><td>{extDates.length ? `Finance 관측값 ${extDates[0]} ~ ${extDates.at(-1)} (분석 당시 저장본, 최신값 아님)` : '외부 관측값 미확보'}</td></tr>
        <tr><th>데이터 구분</th><td>{demo ? '내부·ERP 자료는 시연(생성) 데이터, 외부 지표는 Finance 관측값' : '데이터 구분은 근거 목록 참조'}</td></tr>
      </tbody></table>
      <div className="ceo-two ceo-keep">
        <div><h3 className="ceo-h3">핵심 근거</h3><ul className="ceo-list">{items(report.evidence_and_limits?.key_evidence).map((x, i) => <li key={i}>{text(x)}</li>)}</ul></div>
        <div><h3 className="ceo-h3">분석 한계·주의 사항</h3><ul className="ceo-list">{items(report.evidence_and_limits?.limitations).map((x, i) => <li key={i}>{text(x)}</li>)}</ul></div>
      </div>
      {items(report.evidence_and_limits?.additional_data).length > 0 && <div className="ceo-keep"><h3 className="ceo-h3">추가 확인이 필요한 자료</h3><ul className="ceo-list">{items(report.evidence_and_limits.additional_data).map((x, i) => <li key={i}>{text(x)}</li>)}</ul></div>}
      {items(report.evidence_and_limits?.inconsistencies).length > 0 && <div className="ceo-keep"><h3 className="ceo-h3">검토 필요 불일치</h3><ul className="ceo-list">{items(report.evidence_and_limits.inconsistencies).map((x, i) => <li key={i}>{text(x)}</li>)}</ul></div>}
      <h3 className="ceo-h3">근거 데이터 목록</h3>
      <table className="ceo-table ceo-keep"><thead><tr><th>근거</th><th>출처</th><th>관측·기준</th><th>구분</th><th>원문</th></tr></thead><tbody>{(context.evidence_registry || []).filter(e => EV_NAMES[e.name]).map(e => <tr key={e.id}><td>{EV_NAMES[e.name]}</td><td>{items(e.source).join(' · ')}</td><td>{evidenceBasisLabel(e, n => tablesByName[n]) || '-'}</td><td>{e.generated_data === true ? '시연' : e.generated_data === false ? '실제' : '-'}</td><td>{e.source_url ? <a href={e.source_url} target="_blank" rel="noopener noreferrer">원문 ↗</a> : '-'}</td></tr>)}</tbody></table>
      {(context.finance_source_registry || []).length > 0 && <><h3 className="ceo-h3">외부 사건 출처</h3><ul className="ceo-list">{context.finance_source_registry.map(s => <li key={s.evidence_id}>{s.title} {s.event_date && <span className="ceo-muted">({s.event_date})</span>} {(s.source_urls || []).map((u, j) => <a key={j} href={u} target="_blank" rel="noopener noreferrer"> 원문 {j + 1}↗</a>)}</li>)}</ul></>}
      {meta.analysis_result_id && <p className="no-print mt-3 text-sm"><Link className="font-semibold text-brand-700 underline-offset-4 hover:underline" to={`/app/analysis?analysis_result_id=${meta.analysis_result_id}`}>상세 근거·원본 데이터는 기반 AI 경영 분석에서 확인 →</Link></p>}
    </section>
  </article>
}
