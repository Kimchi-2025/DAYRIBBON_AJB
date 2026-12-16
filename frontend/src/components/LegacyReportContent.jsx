import React from 'react'
import { fmtWon } from '../api'
import { ResponsiveContainer, ComposedChart, LineChart, Line, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ReferenceLine } from 'recharts'

const num = v => typeof v === 'number' && Number.isFinite(v)
const fmt = v => num(v) ? v.toLocaleString('ko-KR', { maximumFractionDigits: 2 }) : '-'
const pct = v => num(v) ? `${v}%` : '-'
const compact = v => Intl.NumberFormat('ko-KR', { notation: 'compact' }).format(v)
const money = (v, currency) => v == null ? '-' : currency && currency !== 'KRW' ? `${fmt(v)} ${currency}` : fmtWon(v)

const sevTone = {
  '심각': 'bg-rose-200 text-rose-900', '위험': 'bg-rose-100 text-rose-800',
  '주의': 'bg-amber-100 text-amber-800', '관심': 'bg-sky-100 text-sky-800',
  '정상': 'bg-slate-100 text-slate-600',
}
const impactTone = { risk: 'text-rose-700', opportunity: 'text-emerald-700' }
const scenarioLabel = { confirmed: '확정 거래', base: '기본 전망', investment: '투자 포함 전망' }

function Section({ title, tag, children }) {
  return <section className="space-y-3">
    <h3 className="border-l-4 border-brand-500 pl-2 text-sm font-bold text-slate-800">
      {title}{tag && <span className="ml-2 align-middle text-[10px] font-medium text-slate-400">{tag}</span>}
    </h3>
    {children}
  </section>
}

function ChartCard({ title, sub, children }) {
  return <figure className="rounded-xl border border-slate-200 bg-white p-4">
    <figcaption className="text-sm font-semibold text-slate-900">{title}</figcaption>
    {sub && <div className="mb-2 mt-1 text-xs text-slate-500">{sub}</div>}
    <div className="h-56" role="img" aria-label={title}>{children}</div>
  </figure>
}

function KpiCard({ label, value, sub }) {
  return <div className="rounded-lg bg-slate-50 p-3">
    <div className="text-[11px] text-slate-500">{label}</div>
    <div className="mt-1 text-sm font-bold text-slate-800">{value}</div>
    {sub && <div className="mt-1 text-[11px] text-slate-400">{sub}</div>}
  </div>
}

const safeUrl = v => typeof v === 'string' && /^https?:\/\//i.test(v) ? v : null

function FinanceEvent({ event }) {
  const url = safeUrl(event.official_url) || safeUrl(event.representative_source?.url)
  const impacts = event.analysis?.expected_impacts || []
  const kinds = [...new Set(impacts.map(i => i.classification).filter(Boolean))]
  return <div className="border-b border-slate-100 py-2 last:border-0">
    <p className="text-sm font-medium text-slate-800">{event.title}
      <span className="ml-2 text-xs font-normal text-slate-400">{event.event_date}</span></p>
    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
      {event.event_type === 'official_document' && <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-indigo-700">공식 발표</span>}
      {event.company_relevance?.tier === 0 && <span className="rounded bg-brand-50 px-1.5 py-0.5 text-brand-700">기업 직접 관련</span>}
      {kinds.map(k => <span key={k} className={impactTone[k] || ''}>{k === 'risk' ? '위험' : k === 'opportunity' ? '기회' : k}</span>)}
      {url && <a href={url} target="_blank" rel="noopener noreferrer" className="text-brand-700 underline">원문 ↗</a>}
      {!url && event.representative_source?.source && <span>{event.representative_source.source}</span>}
    </div>
  </div>
}

export default function LegacyReportContent({ detail }) {
  const c = detail.content || {}
  const mgmt = c.management || null
  const k = c.kpi_summary || {}
  const fin = mgmt?.financial?.value || {}
  const cash = mgmt?.cash_flow || {}
  const base = cash.base || {}
  const inv = cash.investment || {}
  const sales = mgmt?.sales?.value || {}
  const materials = mgmt?.inventory?.materials || []
  const prod = mgmt?.production?.value || {}
  const liq = mgmt?.liquidity?.value || {}
  const ext = mgmt?.external || {}
  const fEvents = ext.finance_events || {}
  const risks = mgmt?.detected_risks || []
  const trend = (fin.trend || []).filter(r => r.month)
  const cashChart = (() => {
    const b = new Map((base.weekly_balance || []).map(r => [r.date, r.balance]))
    const i = new Map((inv.weekly_balance || []).map(r => [r.date, r.balance]))
    return [...b.keys()].map(date => ({ date, base: b.get(date), investment: i.get(date) }))
  })()
  const monthlyConfirmed = (sales.monthly_confirmed || []).map(r => ({ ...r, currency: r.currency || '' }))
  const latestProd = (prod.monthly || []).at(-1)
  const basis = [mgmt?.as_of && `경영 분석 기준일 ${mgmt.as_of}`, mgmt?.erp_snapshot_as_of && `ERP 스냅샷 ${mgmt.erp_snapshot_as_of}`].filter(Boolean).join(' · ')

  return <>
    <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">{detail.disclaimer}</div>
    {basis && <p className="mb-4 text-xs text-slate-500">{basis} · 이후 자료는 기준일 시점 전망과 확정 실적을 구분해 표시합니다.</p>}

    <Section title="경영진 핵심 요약" tag="확정 실적 + 최신 위험 평가">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <KpiCard label="매출" value={fmtWon(k.revenue)} sub={num(k.revenue_yoy) ? `전년동월 ${k.revenue_yoy}%` : null}/>
        <KpiCard label="영업이익" value={fmtWon(k.operating_profit)} sub={num(fin.revenue_mom_percent) ? `매출 전월 ${fin.revenue_mom_percent}%` : null}/>
        <KpiCard label="영업이익률" value={pct(k.op_margin)} sub={num(fin.cost_growth_mom_percent) ? `비용 증가율 ${fin.cost_growth_mom_percent}%` : null}/>
        <KpiCard label="기준 환율" value={k.fx_latest ?? '-'}/>
        <KpiCard label="현금 최저 전망" value={base.minimum_balance != null ? fmtWon(base.minimum_balance) : '-'}
                 sub={base.first_cash_shortage ? `최초 부족 ${base.first_cash_shortage}` : base.minimum_balance != null ? '부족 없음 전망' : null}/>
        <KpiCard label="탐지 위험" value={`${risks.length}건`} sub={risks[0] ? `최고 등급 ${risks[0].severity}` : null}/>
      </div>
      {risks.length > 0 && <div className="rounded-xl border border-rose-100 bg-rose-50/40 p-4">
        <h4 className="mb-2 text-xs font-semibold text-rose-800">주요 탐지 위험 — 최신 ERP 평가{mgmt?.as_of ? ` (기준일 ${mgmt.as_of})` : ''}</h4>
        <ul className="space-y-1.5">{risks.slice(0, 6).map((r, i) =>
          <li key={i} className="flex flex-wrap items-center gap-2 text-xs">
            <span className={`rounded px-1.5 py-0.5 font-medium ${sevTone[r.severity] || 'bg-slate-100'}`}>{r.severity}</span>
            <span className="font-medium text-slate-800">{r.subject || r.title}</span>
            {r.expected_date && <span className="text-slate-500">예상일 {r.expected_date}</span>}
            {r.scenario && <span className="text-slate-400">· {r.scenario}</span>}
          </li>)}
          {risks.length > 6 && <li className="text-xs text-slate-400">외 {risks.length - 6}건 — 경영 분석 화면에서 확인</li>}
        </ul>
      </div>}
    </Section>

    {trend.length > 0 && <Section title="재무 및 수익성" tag="확정 월간 실적">
      <ChartCard title="월별 매출 · 영업이익 추세" sub={`${trend[0].month} ~ ${trend.at(-1).month} · 완료 월 기준`}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={trend} margin={{ top: 8, right: 12, bottom: 4, left: 12 }}>
            <CartesianGrid stroke="#e2e8f0" vertical={false}/>
            <XAxis dataKey="month" tick={{ fontSize: 11 }}/>
            <YAxis yAxisId="amt" tick={{ fontSize: 10 }} tickFormatter={compact}/>
            <YAxis yAxisId="pct" orientation="right" unit="%" tick={{ fontSize: 10 }}/>
            <Tooltip formatter={(v, name) => [name === '영업이익률' ? pct(v) : fmtWon(v), name]}/>
            <Legend wrapperStyle={{ fontSize: 12 }}/>
            <Bar yAxisId="amt" dataKey="revenue" name="매출" fill="#2563eb" maxBarSize={26}/>
            <Bar yAxisId="amt" dataKey="operating_profit" name="영업이익" fill="#0d9488" maxBarSize={26}/>
            <Line yAxisId="pct" dataKey="operating_margin_percent" name="영업이익률" stroke="#d97706" strokeWidth={2} dot={false}/>
          </ComposedChart>
        </ResponsiveContainer>
      </ChartCard>
      {fin.operating_profit_change_bridge && <p className="text-xs text-slate-500">
        전월({fin.operating_profit_change_bridge.previous_month}) 대비 영업이익 {fmtWon(fin.operating_profit_change_bridge.operating_profit_change)} 변동 —
        매출 {fmtWon(fin.operating_profit_change_bridge.contributions?.revenue)}, 재료비 {fmtWon(fin.operating_profit_change_bridge.contributions?.materials)}, 인건비 {fmtWon(fin.operating_profit_change_bridge.contributions?.labor)} 기여 (회계상 증감 기여도).</p>}
    </Section>}

    {(cashChart.length > 0 || (base.weekly_flows || []).length > 0) && <Section title="현금흐름" tag="미래 전망 · 기준일 이후 91일">
      <div className="grid gap-4 xl:grid-cols-2">
        {cashChart.length > 0 && <ChartCard title="13주 현금 잔액 전망"
          sub={`기본·투자 포함 시나리오 · 최저 ${fmtWon(base.minimum_balance)}${base.first_cash_shortage ? ` · 최초 부족 ${base.first_cash_shortage}` : ''}${num(base.required_liquidity) && base.required_liquidity > 0 ? ` · 추가 필요 유동성 ${fmtWon(base.required_liquidity)}` : ''}`}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={cashChart} margin={{ top: 8, right: 12, bottom: 4, left: 12 }}>
              <CartesianGrid stroke="#e2e8f0" vertical={false}/>
              <XAxis dataKey="date" tick={{ fontSize: 10 }}/>
              <YAxis tick={{ fontSize: 10 }} tickFormatter={compact}/>
              <Tooltip formatter={v => fmtWon(v)}/>
              <Legend wrapperStyle={{ fontSize: 12 }}/>
              {num(mgmt?.minimum_operating_cash) && <ReferenceLine y={mgmt.minimum_operating_cash} stroke="#d97706" strokeDasharray="4 4" label={{ value: '최소 운영자금', fontSize: 10, position: 'insideTopRight' }}/>}
              <ReferenceLine y={0} stroke="#dc2626"/>
              <Line dataKey="base" name="기본 전망" stroke="#2563eb" strokeWidth={2} dot={false}/>
              {inv.weekly_balance?.length > 0 && <Line dataKey="investment" name="투자 포함 전망" stroke="#9333ea" strokeWidth={2} dot={false}/>}
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>}
        {(base.weekly_flows || []).length > 0 && <ChartCard title="주간 현금 유출입 (기본 시나리오)" sub="확정 거래와 계획 지출을 포함한 주간 유입·유출">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={base.weekly_flows} margin={{ top: 8, right: 12, bottom: 4, left: 12 }}>
              <CartesianGrid stroke="#e2e8f0" vertical={false}/>
              <XAxis dataKey="week_start" tick={{ fontSize: 10 }}/>
              <YAxis tick={{ fontSize: 10 }} tickFormatter={compact}/>
              <Tooltip formatter={v => fmtWon(v)}/>
              <Legend wrapperStyle={{ fontSize: 12 }}/>
              <Bar dataKey="inflow" name="유입" fill="#0d9488" maxBarSize={18}/>
              <Bar dataKey="outflow" name="유출" fill="#dc2626" maxBarSize={18}/>
              <Line dataKey="net" name="순유동" stroke="#2563eb" strokeWidth={2} dot={false}/>
            </ComposedChart>
          </ResponsiveContainer>
        </ChartCard>}
      </div>
    </Section>}

    {(monthlyConfirmed.length > 0 || (sales.customer_backlog || []).length > 0) && <Section title="영업 및 고객" tag="확정 수주 기준">
      <div className="grid gap-4 xl:grid-cols-2">
        {monthlyConfirmed.length > 0 && <ChartCard title="월별 확정 수주" sub={`통화 ${[...new Set(monthlyConfirmed.map(r => r.currency))].join(', ') || '-'} · 확정일 기준`}>
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={monthlyConfirmed} margin={{ top: 8, right: 12, bottom: 4, left: 12 }}>
              <CartesianGrid stroke="#e2e8f0" vertical={false}/>
              <XAxis dataKey="month" tick={{ fontSize: 11 }}/>
              <YAxis tick={{ fontSize: 10 }} tickFormatter={compact}/>
              <Tooltip formatter={(v, name, item) => [`${fmt(v)} ${item?.payload?.currency || ''}`, name]}/>
              <Bar dataKey="amount" name="확정 수주액" fill="#2563eb" maxBarSize={30}/>
            </ComposedChart>
          </ResponsiveContainer>
        </ChartCard>}
        {(sales.customer_backlog || []).length > 0 && <div className="rounded-xl border border-slate-200 bg-white p-4">
          <h4 className="text-sm font-semibold text-slate-900">고객별 수주잔고</h4>
          <p className="mb-2 mt-1 text-xs text-slate-500">기준일 확정 잔량 × 계약단가{sales.delivery_on_time?.percent != null ? ` · 납기 준수율 ${pct(Math.round(sales.delivery_on_time.percent * 10) / 10)}` : ''}</p>
          <table className="w-full text-xs">
            <thead><tr className="border-b text-left text-slate-500"><th className="py-1.5">고객</th><th className="py-1.5 text-right">수주잔고</th><th className="py-1.5">통화</th></tr></thead>
            <tbody>{[...sales.customer_backlog].sort((a, b) => (b.amount || 0) - (a.amount || 0)).slice(0, 8).map((r, i) =>
              <tr key={i} className="border-b border-slate-100"><td className="py-1.5">{r.customer_name || r.customer_id}</td><td className="py-1.5 text-right tabular-nums">{fmt(r.amount)}</td><td className="py-1.5 pl-2 text-slate-400">{r.currency}</td></tr>)}</tbody>
          </table>
        </div>}
      </div>
    </Section>}

    {materials.length > 0 && <Section title="구매 및 재고" tag="미래 전망 · 확정/계획 수요 구분">
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white p-4">
        <table className="w-full text-xs">
          <thead><tr className="border-b text-left text-slate-500">
            {['자재', '가용 재고', '안전 재고', '확정 수요 첫 부족', '확정 부족량', '계획 포함 첫 부족', '계획 부족량', '필요 발주량'].map(h => <th key={h} className="whitespace-nowrap py-2 pr-3 font-medium">{h}</th>)}
          </tr></thead>
          <tbody>{materials.map((m, i) => <tr key={i} className="border-b border-slate-100 align-top">
            <td className="py-2 pr-3 font-medium">{m.material_name || m.material_id}<span className="ml-1 text-slate-400">{m.unit}</span></td>
            <td className="py-2 pr-3 tabular-nums">{fmt(m.available_qty)}</td>
            <td className="py-2 pr-3 tabular-nums">{fmt(m.safety_stock_qty)}{num(m.safety_shortage_qty) && m.safety_shortage_qty > 0 ? <span className="ml-1 text-amber-700">(-{fmt(m.safety_shortage_qty)})</span> : null}</td>
            <td className="py-2 pr-3">{m.confirmed?.first_shortage_date || <span className="text-emerald-700">없음</span>}</td>
            <td className="py-2 pr-3 tabular-nums">{m.confirmed?.first_shortage_qty != null ? fmt(m.confirmed.first_shortage_qty) : '-'}</td>
            <td className="py-2 pr-3">{m.all_planned?.first_shortage_date || <span className="text-emerald-700">없음</span>}</td>
            <td className="py-2 pr-3 tabular-nums">{m.all_planned?.first_shortage_qty != null ? fmt(m.all_planned.first_shortage_qty) : '-'}</td>
            <td className="py-2 tabular-nums">{m.all_planned?.purchase_required_qty != null ? fmt(m.all_planned.purchase_required_qty) : '-'}</td>
          </tr>)}</tbody>
        </table>
        {mgmt?.inventory?.period && <p className="mt-2 text-xs text-slate-400">전망 기간 {mgmt.inventory.period.from} ~ {mgmt.inventory.period.to} · ERP 재고 스냅샷 기준</p>}
      </div>
    </Section>}

    {(latestProd || (liq.receivables || liq.payables)) && <Section title="생산·품질 및 유동성" tag="확정 실적 · 기준일 잔액">
      <div className="grid gap-4 md:grid-cols-2">
        {latestProd && <div className="rounded-xl border border-slate-200 bg-white p-4">
          <h4 className="text-sm font-semibold text-slate-900">생산 실적 — 최근 완료월 {latestProd.month || prod.latest_completed_month}</h4>
          <div className="mt-2 grid grid-cols-3 gap-2 text-xs">
            <div><div className="text-slate-500">계획 대비 달성률</div><div className="mt-1 font-bold">{pct(latestProd.attainment_percent != null ? Math.round(latestProd.attainment_percent * 10) / 10 : null)}</div></div>
            <div><div className="text-slate-500">불량률</div><div className="mt-1 font-bold">{latestProd.defect_percent != null ? pct(Math.round(latestProd.defect_percent * 100) / 100) : '자료 부분 확보'}</div></div>
            <div><div className="text-slate-500">생산 수량</div><div className="mt-1 font-bold">{fmt(latestProd.produced_qty)} {latestProd.unit || ''}</div></div>
          </div>
        </div>}
        {(liq.receivables || liq.payables) && <div className="rounded-xl border border-slate-200 bg-white p-4">
          <h4 className="text-sm font-semibold text-slate-900">매출채권·매입채무 잔액</h4>
          <table className="mt-2 w-full text-xs">
            <thead><tr className="border-b text-left text-slate-500"><th className="py-1.5">구분</th><th className="py-1.5">상태</th><th className="py-1.5 text-right">금액</th><th className="py-1.5 pl-2">통화</th></tr></thead>
            <tbody>{[...(liq.receivables || []).map(r => ({ side: '매출채권', ...r })), ...(liq.payables || []).map(r => ({ side: '매입채무', ...r }))].map((r, i) =>
              <tr key={i} className="border-b border-slate-100"><td className="py-1.5">{r.side}</td><td className="py-1.5">{r.status === 'overdue' ? <span className="font-medium text-rose-700">연체</span> : { confirmed: '확정', scheduled: '예정', due: '기한 내', paid: '완료' }[r.status] || r.status}</td><td className="py-1.5 text-right tabular-nums">{fmt(r.amount)}</td><td className="py-1.5 pl-2 text-slate-400">{r.currency}</td></tr>)}</tbody>
          </table>
        </div>}
      </div>
    </Section>}

    {((ext.indicators || []).length > 0 || (fEvents.events || []).length > 0) && <Section title="외부 시장환경" tag="Finance 확보 자료 · 관측일 기준">
      <div className="grid gap-4 xl:grid-cols-2">
        {(ext.indicators || []).length > 0 && <div className="rounded-xl border border-slate-200 bg-white p-4">
          <h4 className="text-sm font-semibold text-slate-900">기업 관련 지표</h4>
          <table className="mt-2 w-full text-xs">
            <thead><tr className="border-b text-left text-slate-500"><th className="py-1.5">지표</th><th className="py-1.5 text-right">관측값</th><th className="py-1.5 pl-2">관측일</th></tr></thead>
            <tbody>{ext.indicators.slice(0, 10).map((r, i) => <tr key={i} className="border-b border-slate-100"><td className="py-1.5">{r.name || r.id}</td><td className="py-1.5 text-right tabular-nums">{fmt(r.value)} {r.unit || ''}</td><td className="py-1.5 pl-2 text-slate-400">{(r.observation_date || '').slice(0, 10)}{r.status === 'stale' ? ' (시점 경과)' : ''}</td></tr>)}</tbody>
          </table>
          {ext.indicators.length > 10 && <p className="pt-2 text-xs text-slate-400">외 {ext.indicators.length - 10}개 지표 — 경영 분석 화면에서 확인</p>}
        </div>}
        {(fEvents.events || []).length > 0 && <div className="rounded-xl border border-slate-200 bg-white p-4">
          <h4 className="text-sm font-semibold text-slate-900">중요 외부환경 사건</h4>
          <p className="mb-2 mt-1 text-xs text-slate-500">후보 {fEvents.candidate_count}건 중 기업 관련성 순 {fEvents.selected_count}건 선별{fEvents.dropped_count ? ` · 예산 초과 ${fEvents.dropped_count}건 제외` : ''} · 사건일 기준, 최신 수집 자료 아님</p>
          {(fEvents.events || []).slice(0, 8).map((e, i) => <FinanceEvent key={i} event={e}/>)}
          {(fEvents.events || []).length > 8 && <p className="pt-2 text-xs text-slate-400">외 {fEvents.events.length - 8}건 — AI 분석 화면의 외부환경 근거에서 확인</p>}
        </div>}
      </div>
    </Section>}

    <Section title="등록 참고 자료" tag="기존 수집 항목">
      {[
        ['주요 뉴스', (c.top_news || []).map((n, i) => (
          <div key={i} className="py-1 text-xs text-slate-600">· [{n.category}/{n.sentiment}] {n.title}</div>))],
        ['분석 결과', (c.analyses || []).map((a, i) => (
          <div key={i} className="py-1 text-xs text-slate-600">· [{a.type}] {a.title} — {(a.summary || '').slice(0, 80)}…</div>))],
        ['위험 알림', (c.alerts || []).length ? c.alerts.map((a, i) => (
          <div key={i} className="py-1 text-xs text-slate-600">· [{a.severity}] {a.title}</div>)) : <div className="text-xs text-slate-400">없음</div>],
        ['의사결정 · 후속 조치', (() => {
          const rows = [
            ...(c.decisions || []).map((d, i) => <div key={'d' + i} className="py-1 text-xs text-slate-600">· 결정: {d.title} → {d.status} {d.decision}</div>),
            ...(c.followups || []).map((f, i) => <div key={'f' + i} className="py-1 text-xs text-slate-600">· 후속: {f.title} [{f.status}] {f.assignee}</div>),
          ]
          return rows.length ? rows : <div className="text-xs text-slate-400">없음</div>
        })()],
      ].filter(([, nodes]) => nodes && (Array.isArray(nodes) ? nodes.length : true)).map(([title, nodes]) => (
        <div key={title}>
          <div className="mb-1 text-xs font-semibold text-slate-600">■ {title}</div>
          <div className="rounded-lg bg-slate-50 p-3">{nodes}</div>
        </div>
      ))}
    </Section>
  </>
}
