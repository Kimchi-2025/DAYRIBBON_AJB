import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Line, LineChart, ResponsiveContainer } from 'recharts'
import { api } from '../api'
import { Link } from 'react-router-dom'
import { CloseStatusBadge } from './FinancialWorkspace'
import { useAuth } from '../auth'
import './Dashboard.css'
import { CashFlowChart, CashSummary, CostDonut, FinancialTrendChart, RankingBars, ScenarioToggle, StateTag, costRows, fmt, moneyInEok, won } from '../components/dashboardCharts'

const SEOUL_TIME = new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul', dateStyle: 'medium', timeStyle: 'short' })
const inFlight = new Map()
function once(path) {
  if (!inFlight.has(path)) {
    const request = api(path).finally(() => setTimeout(() => inFlight.delete(path), 1200))
    inFlight.set(path, request)
  }
  return inFlight.get(path)
}

const signedPct = value => value == null ? null : `${Number(value) > 0 ? '+' : ''}${fmt(value)}%`
const statusLabel = value => ({ available: '확보', partial: '일부 확보', unavailable: '미확보', error: '조회 오류', stale: '오래된 자료', not_connected: '미연결', loading: '조회 중' }[value] || value || '상태 미확인')

function StatusItem({ label, status, detail }) {
  return <span className={`data-status-item data-status-item--${status || 'unavailable'}`} title={detail}><i aria-hidden="true" />{label} {statusLabel(status)}</span>
}

function OperationIcon({ kind }) {
  const paths = { package: <><path d="M3 7l9-4 9 4-9 4-9-4ZM3 7v10l9 4 9-4V7M12 11v10"/></>, factory: <path d="M3 21V10l6 3V9l6 4V4h4l2 17H3ZM7 17h2m3 0h2m3 0h2"/>, chart: <path d="M3 3v18h18M6 16l4-5 4 2 6-7"/>, news: <><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 8h4v4H7zM14 8h4M14 11h4M7 15h11M7 18h11"/></> }
  return <span className="dash-ops-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">{paths[kind]}</svg></span>
}

function Panel({ title, subtitle, action, children, className = '' }) {
  return <section className={`dash-panel ${className}`}><div className="dash-panel__head"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div>{children}</section>
}

function Empty({ title = '데이터를 확인할 수 없습니다', detail }) {
  return <div className="dash-empty"><span className="dash-empty__mark">—</span><strong>{title}</strong>{detail && <p>{detail}</p>}</div>
}

const KPI_ICONS = {
  '매출액': <><path d="M4 20V10h4v10M10 20V5h4v15M16 20v-7h4v7M3 20h18" /></>,
  '영업이익': <><circle cx="12" cy="12" r="9"/><path d="M15 8.5c-.7-.7-1.7-1-3-1-4 0-4 4 0 4s4 4 0 4c-1.4 0-2.5-.4-3.2-1.2M12 5v14"/></>,
  '영업이익률': <><circle cx="7" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/><path d="M19 5 5 19"/></>,
  '가용 현금': <><path d="M4 7V5a2 2 0 0 1 2-2h12v4M4 7h15a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a1 1 0 0 1 1-1Z M21 11h-5a2 2 0 0 0 0 4h5"/></>,
  '신규 확정 수주': <><path d="M3 4h2l2 11h11l3-8H6M8 19h.01M18 19h.01"/><circle cx="8" cy="19" r="1"/><circle cx="18" cy="19" r="1"/></>,
  '확정 수주잔고': <><rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M8 10h8M8 14h8M8 18h5"/></>,
  '생산계획 달성률': <><path d="M3 20V10l6 3V9l6 4V5h4l2 15ZM7 17h2M12 17h2M17 17h2"/></>,
  '납기 준수율': <><path d="M3 6h11v11H3zM14 10h4l3 3v4h-7z"/><circle cx="7" cy="18" r="2"/><circle cx="18" cy="18" r="2"/></>,
}

function Kpi({ title, value, unit, compare, target, status, generated, period, sparkline, sub, ongoing, source }) {
  const targetValue = target?.value
  const targetRatio = targetValue != null && Number(targetValue) !== 0 && value != null ? Number(value) / Number(targetValue) * 100 : null
  const direction = target?.comparison || target?.direction
  const meets = targetValue == null || value == null ? null : direction === 'lte' ? Number(value) <= Number(targetValue) : Number(value) >= Number(targetValue)
  const targetText = targetValue == null ? '' : target.unit === 'KRW' ? won(targetValue) : `${fmt(targetValue)}${target.unit === '%' ? '%' : ''}`
  const tone = meets == null || ongoing ? 'neutral' : meets ? 'good' : title === '영업이익률' ? 'critical' : 'warning'
  const kpiValue = unit === '원' && value != null ? fmt(Number(value) / 1e8, 2) : fmt(value)
  return <article className={`dash-kpi dash-kpi--${tone}`}>
    <div className="dash-kpi__top"><span className={`dash-kpi__icon dash-kpi__icon--${tone}`}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{KPI_ICONS[title]}</svg></span><span>{title}</span></div>
    <div className="dash-kpi__value" title={unit === '원' && value != null ? `${Number(value).toLocaleString('ko-KR')}원` : undefined}>{value == null ? <span className="dash-muted">{status === 'error' ? '조회 오류' : '미확보'}</span> : <>{kpiValue}<small>{unit === '원' ? '억원' : unit}</small></>}</div>
    <div className="dash-kpi__meta">
      {compare && <span className={compare.value < 0 ? 'dash-negative' : 'dash-positive'}>{compare.label} {signedPct(compare.value)}</span>}
      {targetValue != null && <span>목표 {targetText}{value == null ? ' · 판단 불가' : ongoing ? ' · 월 목표 대비 진행 중' : title === '가용 현금' && meets ? ' · 현재 운영자금 기준 충족' : unit === '%' ? ` · ${Number(value) - Number(targetValue) > 0 ? '+' : ''}${fmt(Number(value) - Number(targetValue))}%p` : meets ? ' · 충족' : ' · 미달'}</span>}
      {sub && <span>{sub}</span>}
    </div>
    <div className="dash-kpi__visual">{targetRatio != null && <div className="dash-kpi__progress-wrap"><div className={`dash-kpi__progress dash-kpi__progress--${tone}`} aria-label={`목표 대비 ${fmt(targetRatio)}%`}><span style={{ width: `${Math.max(0, Math.min(100, targetRatio))}%` }} /></div><small>{fmt(targetRatio)}%</small></div>}
    {sparkline?.length > 1 && <div className="dash-kpi__spark" aria-label="완료 월 영업이익 추이"><ResponsiveContainer width="100%" height="100%"><LineChart data={sparkline}><Line dataKey="operating_profit" stroke="#2563EB" strokeWidth={1.8} dot={false} connectNulls={false} /></LineChart></ResponsiveContainer></div>}
    </div><div className="dash-kpi__foot" title={`${period || '기준 기간 미확인'} · ${source} · ${statusLabel(status)} · ${generated === true ? '시연' : generated === false ? '실제' : '출처 미확인'}`}>{period || '기준 기간 미확인'} · {source} · {statusLabel(status)} · {generated === true ? '시연' : generated === false ? '실제' : '출처 미확인'}</div>
  </article>
}

const RISK_LEVEL = { '심각': 'critical', '위험': 'critical', '주의': 'warning', '관심': 'info' }

function issueList(summary, goals) {
  const items = []
  for (const risk of summary.detected_risks || []) {
    items.push({ id: risk.related_type, level: RISK_LEVEL[risk.severity] || 'info',
      date: risk.expected_date, title: risk.subject || risk.title,
      detail: `${risk.evidence} · 등급 ${risk.severity}`,
      status: risk.scenario, scenario: risk.scenario_key })
  }

  const finance = summary.financial?.value
  const marginGoal = goals?.operating_margin?.value
  if (finance?.operating_margin_percent != null && marginGoal != null && finance.operating_margin_percent < marginGoal) items.push({ level: 'warning', date: summary.financial.period?.to, title: '영업이익률 목표 미달', detail: `${fmt(finance.operating_margin_percent)}%로 설정 목표 ${fmt(marginGoal)}%에 ${fmt(marginGoal - finance.operating_margin_percent)}%p 미달`, status: '완료 월 실적' })

  for (const product of summary.production?.value?.products || []) {
    if (product.attainment_percent != null && product.attainment_percent < 100) items.push({ level: 'info', date: summary.production.period?.to, title: `생산계획 미달 · ${product.product_id}`, detail: `완료 월 기준 달성률 ${fmt(product.attainment_percent)}%`, status: '완료 월 실적' })
  }
  return items.sort((a, b) => ({ critical: 0, warning: 1, info: 2 }[a.level] - ({ critical: 0, warning: 1, info: 2 }[b.level])) || String(a.date || '').localeCompare(String(b.date || '')))
}

export default function Dashboard() {
  const { user } = useAuth()
  const [registeredFinancial, setRegisteredFinancial] = useState(null)
  const [summary, setSummary] = useState(null)
  const [context, setContext] = useState(null)
  const [summaryError, setSummaryError] = useState('')
  const [contextState, setContextState] = useState('loading')
  const [loading, setLoading] = useState(true)
  const [asOf, setAsOf] = useState('')
  const [scenario, setScenario] = useState('base')
  const [showAllIssues, setShowAllIssues] = useState(false)
  const [performanceView, setPerformanceView] = useState('products')
  const [lastUpdated, setLastUpdated] = useState(null)
  const requestId = useRef(0)
  const [externalState, setExternalState] = useState('loading')

  const load = useCallback(async (dateValue = '', refresh = false) => {
    const id = ++requestId.current
    setLoading(true)
    setSummaryError('')
    if (refresh) inFlight.clear()
    let requestedDate = dateValue
    const summaryPath = `/api/management-analysis/summary${requestedDate ? `?as_of=${encodeURIComponent(requestedDate)}` : ''}`
    const contextRequest = context ? Promise.resolve(context) : once('/api/company/analysis-context')
    const corePath = `${summaryPath}${dateValue || requestedDate ? '&' : '?'}include_external=false${refresh ? "&refresh=true" : ""}`
    setExternalState('loading')
    const summaryRequest = refresh ? api(corePath) : once(corePath)
    const registeredRequest = refresh ? api('/api/dashboard') : once('/api/dashboard')
    registeredRequest.then(result => {
      if (id === requestId.current) setRegisteredFinancial(result)
    }).catch(() => { if (id === requestId.current) setRegisteredFinancial(null) })
    const [summaryResult, contextResult] = await Promise.allSettled([summaryRequest, contextRequest])
    if (id !== requestId.current) return
    if (summaryResult.status === 'fulfilled') {
      setSummary(summaryResult.value)
      if (!dateValue) setAsOf(requestedDate || summaryResult.value.as_of || '')
      setLastUpdated(new Date())
      const externalPath = `/api/management-analysis/summary?as_of=${encodeURIComponent(summaryResult.value.as_of)}`
      ;(refresh ? api(externalPath) : once(externalPath)).then(result => {
        if (id !== requestId.current) return
        setSummary(current => ({ ...current, external_environment: result.external_environment, integrated_impacts: result.integrated_impacts }))
        setExternalState('available')
      }).catch(() => { if (id === requestId.current) setExternalState('error') })
    } else setSummaryError(summaryResult.reason?.message || '경영 분석을 불러오지 못했습니다.')
    if (contextResult.status === 'fulfilled') { setContext(contextResult.value); setContextState('available') }
    else setContextState('error')
    setLoading(false)
  }, [context])

  useEffect(() => { load() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const company = context?.company
  const goals = context?.settings?.goals
  const financial = summary?.financial
  const fv = financial?.value
  const sales = summary?.sales?.value
  const delivery = sales?.delivery_on_time
  const production = summary?.production?.value?.products || []
  const totalProduced = production.reduce((sum, row) => sum + (Number(row.produced_qty) || 0), 0)
  const totalPlanned = production.reduce((sum, row) => sum + (Number(row.planned_qty) || 0), 0)
  const attainment = totalPlanned ? totalProduced / totalPlanned * 100 : null
  const monthlyOrders = (sales?.monthly_confirmed || []).filter(row => row.month === (asOf || summary?.as_of || '').slice(0, 7))
  const monthlyKrwOrders = !sales ? null : monthlyOrders.filter(row => row.currency === 'KRW').reduce((sum, row) => sum + Number(row.amount || 0), 0)
  const backlog = summary?.order_backlog?.value?.KRW
  const cashScenarios = summary?.cash_flow || {}
  const fx = summary?.integrated_impacts?.cash_flow_with_fx

  const selectedCash = useMemo(() => {
    if (scenario === 'fx') {
      const fxValue = fx?.base?.scenarios?.['+0%'] || fx?.base?.scenarios?.['0%']
      return fxValue ? { ...fxValue, status: fx.base.status, generated_data: true, currency: 'KRW' } : null
    }
    const item = cashScenarios[scenario]
    return item?.value ? { ...item.value, status: item.status, generated_data: item.generated_data, currency: 'KRW' } : null
  }, [scenario, fx, cashScenarios])

  const cashChart = (selectedCash?.daily || []).map(point => ({ ...point, balance: moneyInEok(point.balance) }))
  const scenarioNames = { confirmed: '확정 거래', base: '기본 전망', investment: '투자 포함', fx: '외화 포함' }
  const trend = fv?.trend || []
  const trendData = trend.map(row => ({ month: row.month, revenue: moneyInEok(row.revenue), operatingProfit: moneyInEok(row.operating_profit) }))
  const costs = costRows(fv?.costs)
  const customerLimit = context?.settings?.risk_thresholds?.max_customer_concentration?.value
  const customers = [...(fv?.customers || [])].sort((a, b) => (b.concentration_percent ?? -Infinity) - (a.concentration_percent ?? -Infinity))
  const products = fv?.products || []
  const issues = summary ? issueList(summary, goals) : []
  const sourceFlags = [financial?.generated_data, summary?.cash_flow?.[scenario]?.generated_data, summary?.sales?.generated_data, summary?.production?.generated_data].filter(value => value != null)
  const hasGenerated = sourceFlags.some(value => value === true) ? true : sourceFlags.length ? false : null
  const sourceDate = summary?.external_environment?.exchange_rates?.[0]?.observed_at
  const fxAssumption = summary?.integrated_impacts?.cash_flow_with_fx?.base?.scenarios?.['+0%']?.exchange_rate_assumption

  const handleAsOf = event => {
    const next = event.target.value
    setAsOf(next)
    load(next)
  }

  if (loading && !summary) return <div className="dashboard"><div className="dash-loading"><span />경영 분석을 불러오는 중입니다</div><div className="dash-skeleton"><i /><i /><i /><i /></div></div>
  if (summaryError && !summary) return <div className="dashboard"><div className="dash-error"><strong>대시보드를 불러오지 못했습니다</strong><p>{summaryError}</p><button onClick={() => load(asOf, true)}>다시 시도</button></div></div>
  if (!summary) return null

  const registeredMonth = registeredFinancial?.kpis?.month
  const close = registeredFinancial?.financial_close
  const recordsPath = registeredMonth ? '/app/data?' + new URLSearchParams({ month: registeredMonth }) : null

  const kpis = [
    { title: '매출액', value: fv?.revenue, unit: '원', period: financial?.period?.from?.slice(0, 7), compare: fv?.revenue_mom_percent == null ? null : { label: '전월', value: fv.revenue_mom_percent }, target: goals?.monthly_revenue, status: financial?.status, generated: financial?.generated_data },
    { title: '영업이익', value: fv?.operating_profit, unit: '원', period: financial?.period?.from?.slice(0, 7), sparkline: trend, status: financial?.status, generated: financial?.generated_data },
      { title: '영업이익률', value: fv?.operating_margin_percent, unit: '%', period: financial?.period?.from?.slice(0, 7), target: goals?.operating_margin, status: financial?.status, generated: financial?.generated_data },
    { title: '가용 현금', value: summary.cash_flow?.base?.value?.daily?.[0]?.balance, unit: '원', period: `${summary.as_of} 기준`, target: goals?.minimum_operating_cash, status: summary.cash_flow?.base?.status, generated: summary.cash_flow?.base?.generated_data },
    { title: '신규 확정 수주', value: monthlyKrwOrders, unit: '원', period: `${summary.as_of.slice(0, 7)} 누적 · KRW`, target: goals?.new_orders, ongoing: (() => { const d = new Date(`${summary.as_of}T00:00:00`); return new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate() !== d.getDate() })(), status: summary.sales?.status, generated: summary.sales?.generated_data },
    { title: '확정 수주잔고', value: backlog, unit: '원', period: `${summary.as_of} 기준 · KRW`, sub: sales?.due_next_30_days?.KRW != null ? `30일 납기 ${won(sales.due_next_30_days.KRW)}` : null, status: summary.order_backlog?.status, generated: summary.order_backlog?.generated_data },
    { title: '생산계획 달성률', value: attainment, unit: '%', period: '완료 월 합산', target: goals?.production_attainment, status: summary.production?.status, generated: summary.production?.generated_data },
    { title: '납기 준수율', value: delivery?.percent, unit: '%', period: delivery?.count == null ? '납품 원천 미확보' : `실제 납품 ${delivery.count}건`, target: goals?.on_time_delivery, status: summary.sales?.status, generated: summary.sales?.generated_data },
  ]

  return <div className="dashboard">
    <header className="dash-header">
      <div className="dash-header__identity"><h1>{company?.name || user?.company_name || '기업 경영 대시보드'}</h1><div className="dash-header__meta"><span>{company?.industry || '업종 미설정'}{company?.sub_industry ? ` · ${company.sub_industry}` : ''}</span><span>재무 기준월 <b>{financial?.period?.from?.slice(0, 7) || '미확보'}</b></span></div></div>
      <div className="dash-header__actions"><label className="dash-date">분석 기준일<input type="date" value={asOf || summary.as_of || ''} max={new Date().toISOString().slice(0, 10)} onChange={handleAsOf} /></label><button className="dash-refresh" onClick={() => load(asOf, true)} disabled={loading}><span aria-hidden="true">↻</span> {loading ? '조회 중' : '새로고침'}</button></div>
    </header>

    <section className="dashboard-briefing" aria-label="경영 브리핑">
      <div className="briefing-summary">
        <div className="briefing-title"><span aria-hidden="true">◇</span> 경영 브리핑</div>
        <strong className="briefing-headline">{issues[0]?.title || (financial?.status === 'unavailable' ? '완료 월 재무 분석 자료를 확인할 수 없습니다' : '현재 분석에서 우선 확인 이슈가 감지되지 않았습니다')}</strong>
        {issues[0]?.id === 'risk:erp:cash' && issues[0]?.scenario === 'base' && summary.cash_flow?.base?.value ? <div className="briefing-cash">{summary.cash_flow.base.value.minimum_balance != null && <div><small>최저 예상 잔액</small><strong className={summary.cash_flow.base.value.minimum_balance < 0 ? 'briefing-negative' : ''}>{won(summary.cash_flow.base.value.minimum_balance)}</strong></div>}{summary.cash_flow.base.value.required_liquidity != null && <div><small>추가 필요 유동성</small><strong>{won(summary.cash_flow.base.value.required_liquidity)}</strong></div>}{summary.cash_flow.base.value.first_cash_shortage && <div><small>최초 현금 부족일</small><strong>{summary.cash_flow.base.value.first_cash_shortage}</strong></div>}</div> : <p>{issues[0]?.detail || financial?.limitations?.[0] || '계산 결과에 근거한 경영 현황입니다.'}</p>}
        <small>{issues[0]?.date ? `${issues[0].date} · ${issues[0].status}` : `기준일 ${summary.as_of || '미확인'} · 계산 결과 기반`}</small>
      </div>
      <div className="briefing-issues">
        <div className="briefing-issues-title">핵심 이슈</div>
        <div className="briefing-issue-list">{issues.slice(0, 3).length ? issues.slice(0, 3).map((issue, index) => <div className={`briefing-issue briefing-issue--${issue.level}`} key={`${issue.title}-${index}`}><span>{index + 1}</span><div><strong>{issue.title}</strong><small>{issue.detail}</small></div></div>) : <div className="briefing-no-issues">표시할 분석 이슈가 없습니다.</div>}</div>
      </div>
      <div className="briefing-actions"><a href="/app/analysis">상세 분석 보기 <span aria-hidden="true">→</span></a><a href="/app/decisions">후속 조치 보기</a></div>
    </section>

    <div className="dashboard-status" aria-label="데이터 상태"><strong>데이터 상태</strong><StatusItem label="내부" status={financial?.status} detail={`내부 재무 · ${statusLabel(financial?.status)}`} /><StatusItem label="ERP" status={summary.production?.status} detail={`ERP 원천 기준일 ${summary.erp_snapshot_as_of || '미확보'} · ${statusLabel(summary.production?.status)}`} /><StatusItem label="Finance" status={externalState === 'loading' ? 'loading' : externalState === 'error' ? 'error' : summary.external_environment?.status} detail="Finance 외부환경 조회 상태" /><span>{hasGenerated === true ? '시연 데이터 포함' : hasGenerated === false ? '시연 데이터 미포함' : '생성 여부 미확인'}</span><span className={summary.external_environment?.exchange_rates?.[0]?.status === 'stale' ? 'data-status-stale' : ''} title="관측일은 발표일이나 실시간 시각이 아닙니다.">환율 관측일 {sourceDate || '미확보'} · {statusLabel(summary.external_environment?.exchange_rates?.[0]?.status)}</span><span className="dashboard-status__time">{lastUpdated ? `마지막 조회 ${lastUpdated.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' })}` : '조회 시각 미확보'} <span tabIndex={0} aria-label="상태 상세: 금융 관측일은 실시간 시각이 아니며 각 분석의 출처와 기간이 다를 수 있습니다." title="금융 관측일은 실시간 시각이 아니며 각 분석의 출처와 기간이 다를 수 있습니다.">ⓘ</span></span>{summaryError && <span className="data-status-error">갱신 오류: {summaryError} · 이전 결과 표시 중</span>}{contextState === 'error' && <span className="data-status-error">기업 목표 설정 조회 오류</span>}{summary.erp_snapshot_as_of && summary.erp_snapshot_as_of !== summary.as_of && <span className="data-status-error">ERP 원천 기준일 {summary.erp_snapshot_as_of} · 선택일 데이터 미확보</span>}</div>

    <section className="dash-kpi-section" aria-label="핵심 경영지표"><div className="dash-kpi-section__head"><h2>핵심 경영지표</h2><span>{hasGenerated === true ? '시연 데이터 포함' : hasGenerated === false ? '시연 데이터 미포함' : '생성 여부 미확인'} · 재무 {financial?.period?.from?.slice(0, 7) || '기간 미확보'}</span></div><div className="dash-kpis">{kpis.map((item, index) => <Kpi key={item.title} {...item} source={index < 3 ? '내부' : 'ERP'} />)}</div></section>

    {recordsPath && <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-slate-600">
      <span className="font-medium text-slate-700">등록 재무 기준 월 {registeredMonth}</span>
      <Link to={recordsPath} className="text-brand-700 underline">등록 실적</Link>
      <Link to={recordsPath + '&tab=changes'} className="text-brand-700 underline">변경 이력</Link>
      {close && <>
        <Link to={recordsPath + '&tab=closing'} aria-label={registeredMonth + ' 월별 마감 보기'}>
          <CloseStatusBadge status={close.status} />
        </Link>
        {close.last_registered_at && <span>최근 재무 등록 <time dateTime={close.last_registered_at}>{SEOUL_TIME.format(new Date(close.last_registered_at))}</time></span>}
        {close.last_confirmed_at && <span>마지막 마감 확인 <time dateTime={close.last_confirmed_at}>{SEOUL_TIME.format(new Date(close.last_confirmed_at))}</time></span>}
      </>}
    </div>}

    <div className="dash-main-grid">
      <Panel title={<><span className="dash-panel-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d="M3 3v18h18M6 16l4-5 4 2 6-7" /></svg></span>13주 현금흐름 전망</>} subtitle="일말 잔액 · 억원 · 거래 구분과 전망 가정을 확인하세요" className="dash-cash-panel" action={<ScenarioToggle options={scenarioNames} value={scenario} onChange={setScenario} />}>
        {selectedCash && cashChart.length ? <>
          <CashSummary value={selectedCash} minimumCashConfigured={goals?.minimum_operating_cash?.value != null} />
          <CashFlowChart points={cashChart} name={scenarioNames[scenario]} minimumCash={goals?.minimum_operating_cash?.value} />
          <div className="dash-chart-caption"><StateTag status={selectedCash.status} generated={selectedCash.generated_data} /><span>{scenarioNames[scenario]} · 원천 기준일 {summary.erp_snapshot_as_of || summary.as_of} · {scenario === 'fx' ? `${sourceDate ? `환율 관측일 ${sourceDate} · ` : ''}${fxAssumption || '관측 환율 유지 가정'}` : scenario === 'confirmed' ? '확정 원화 거래 · 외화 미반영' : scenario === 'investment' ? '확정·예상 거래 및 미승인 투자 포함 · 외화 미반영' : '확정·예상 거래 포함 · 외화 미반영'}</span></div>
        </> : <Empty title={scenario === 'fx' ? '외화 포함 전망을 사용할 수 없습니다' : '현금흐름 데이터 미확보'} detail={summary.cash_flow?.[scenario]?.limitations?.join(' · ') || '선택한 시나리오의 현금흐름 값이 없습니다.'} />}
      </Panel>

      <Panel title={<><span className="dash-panel-icon" aria-hidden="true">◎</span>우선 확인 경영 이슈</>} subtitle="예상 시점과 계산 근거 기준으로 정렬" className="dash-issues-panel" action={<span className="dash-count">{issues.length}건</span>}>
        {issues.length ? <><ol className="dash-issues">{(showAllIssues ? issues : issues.slice(0, 3)).map((issue, index) => <li className={`dash-issue dash-issue--${issue.level}`} key={`${issue.title}-${issue.date}-${index}`}><div className="dash-issue__top"><span className="dash-issue__level">{issue.level === 'critical' ? '긴급' : issue.level === 'warning' ? '주의' : '참고'} · {issue.status}</span><time>{issue.date || '일자 미확인'}</time></div><strong>{issue.title}</strong><p>{issue.detail}</p></li>)}</ol>{issues.length > 3 && <button className="dash-issues-more" onClick={() => setShowAllIssues(!showAllIssues)}>{showAllIssues ? '접기' : `나머지 ${issues.length - 3}건 보기`}</button>}</> : <Empty title="현재 반환된 위험 항목이 없습니다" detail="미확보 분석은 위험 없음으로 간주하지 않습니다." />}
        <div className="dash-issue-links"><a href="/app/kpi">KPI 분석 보기 <span>↗</span></a><a href="/app/analysis">경영 분석 보기 <span>↗</span></a></div>
      </Panel>
    </div>

    <div className="dash-financial-grid">
      <Panel title={<><span className="finance-title-icon" aria-hidden="true">▥</span>최근 12개월 재무 추이</>} subtitle={trend.length ? `${trend[0].month} – ${trend[trend.length - 1].month} · 완료 월 기준` : '내부 재무 원천'} className="dash-trend-panel">
        <div className="finance-highlights"><div><small>최근 매출</small><strong>{won(fv?.revenue)}</strong></div><div><small>영업이익</small><strong>{won(fv?.operating_profit)}</strong></div><div><small>영업이익률</small><strong>{fv?.operating_margin_percent == null ? '미산출' : `${fmt(fv.operating_margin_percent)}%`}</strong></div></div>
        {trendData.length ? <FinancialTrendChart data={trendData} /> : <Empty title="완료 월 재무 추이 미확보" detail={financial?.limitations?.join(' · ')} />}
        {fv?.current_month_full_period && <div className="dash-period-note">{fv.current_month_full_period.month} 전체 월 자료 {won(fv.current_month_full_period.revenue)} · 기간이 완료되지 않아 확정 실적에서 제외</div>}
        <div className="dash-chart-caption"><StateTag status={financial?.status} generated={financial?.generated_data} /><span>단위 억원 · 순이익 {fv?.net_income == null ? '미산출' : won(fv.net_income)} · 부채비율 {fv?.debt_ratio_percent == null ? '미산출' : `${fmt(fv.debt_ratio_percent)}%`} · 유동비율 {fv?.current_ratio_percent == null ? '미산출' : `${fmt(fv.current_ratio_percent)}%`}</span></div>
      </Panel>

      <Panel title={<><span className="finance-title-icon" aria-hidden="true">◷</span>비용 구성</>} subtitle={`${financial?.period?.from?.slice(0, 7) || '기준 기간 미확인'} · 기존 재무 비용 항목`} className="dash-cost-panel">
        {costs.length ? <><CostDonut costs={costs} /><div className="dash-cost-foot"><StateTag status={financial?.status} generated={financial?.generated_data} /><span>ERP 인건비 별도 합산 없음</span></div></> : <Empty title="비용 상세 미확보" detail="0원과 항목 미제공을 구분해 표시합니다." />}
      </Panel>
      <Panel title={<><OperationIcon kind="chart" />수익성과 집중도</>} subtitle="완료 월 내부 실적" className="dash-performance-panel" action={<div className="dash-tabs"><button aria-pressed={performanceView === 'products'} onClick={() => setPerformanceView('products')}>제품별 수익성</button><button aria-pressed={performanceView === 'customers'} onClick={() => setPerformanceView('customers')}>거래처 집중도</button></div>}>
        {(performanceView === 'products' ? products : customers).length ? <RankingBars view={performanceView} products={products} customers={customers} customerLimit={customerLimit} /> : <Empty title="해당 기간 데이터 미확보" detail="내부 실적을 확인해 주세요." />}
        <div className="dash-chart-caption"><StateTag status={financial?.status} generated={financial?.generated_data} /><span>{performanceView === 'products' ? '제품별 수익률' : '거래처별 매출 비중'}</span></div>
      </Panel>
    </div>

    <div className="dash-operations">
      <Panel title={<><OperationIcon kind="package" />구매 · 재고</>}><div className="dash-ops-label">안전재고 미달</div><div className={`dash-ops-value ${summary.inventory?.value?.some(x => x.safety_shortage_qty > 0) ? 'dash-ops-warning' : ''}`}>{summary.inventory?.value ? `${summary.inventory.value.filter(x => x.safety_shortage_qty > 0).length}개 품목` : '미확보'}</div><p>자재 및 수급 · {statusLabel(summary.inventory?.status)}</p><a href="/app/kpi">관련 지표 보기 →</a></Panel>
      <Panel title={<><OperationIcon kind="factory" />생산 · 품질</>}><div className="dash-ops-label">설비 가동률</div><div className="dash-ops-value">{summary.production?.value?.equipment_utilization_percent == null ? '미확보' : `${fmt(summary.production.value.equipment_utilization_percent)}%`}</div><p>완료 기간 기준 · {statusLabel(summary.production?.status)}</p><a href="/app/kpi">생산 지표 보기 →</a></Panel>
      <Panel title={<><OperationIcon kind="chart" />금융 · 외부환경</>}><div className="dash-ops-label">USD/KRW</div><div className="dash-ops-value">{summary.external_environment?.exchange_rates?.[0]?.value == null ? '미확보' : `${fmt(summary.external_environment.exchange_rates[0].value)}원/USD`}</div><p className={summary.external_environment?.exchange_rates?.[0]?.status === 'stale' ? 'dash-ops-warning' : ''}>{sourceDate || '관측일 미확보'} · {statusLabel(summary.external_environment?.exchange_rates?.[0]?.status)}</p><a href="/app/finance">금융 지표 보기 →</a></Panel>
      <Panel title={<><OperationIcon kind="news" />뉴스 · 이벤트</>}><div className="dash-ops-label">외부 사건 분석</div><div className="dash-ops-value">{statusLabel(summary.external_environment?.news?.status)}</div><p>기업 외부 모니터링</p><a href="/app/news">뉴스 · 산업 동향 →</a></Panel>
    </div>

    <footer className="dash-footer"><span>표시된 분석은 원천별 상태와 기간을 따릅니다. 미확보·오류는 정상 또는 위험 없음의 의미가 아닙니다.</span><span>{company?.name || user?.company_name} · {summary.as_of}</span></footer>
  </div>
}
