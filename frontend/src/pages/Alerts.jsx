import React, { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, fmtDate } from '../api'
import { Badge, Card, EmptyState, ErrorBox, Loading, SectionTitle, SeverityBadge } from '../components/ui'

const STATUS_LABEL = { unread: '미확인', read: '확인 완료', acknowledged: '확인 완료' }
const NTYPE_LABEL = { risk: '위험', news: '뉴스', kpi: 'KPI', analysis: '분석', report: '보고서', email: '메일 대기', weekly: '주간 요약' }
const severityRank = { 심각: 0, 위험: 1, 주의: 2, 관심: 3, 정상: 4 }

function relatedPath(alert) {
  const kind = `${alert.category || ''} ${alert.related_type || ''}`.toLowerCase()
  if (/환율|금리|원자재 가격|외부환경|risk:fx/.test(kind)) return '/app/finance'
  if (/재고|자재 부족|material/.test(kind)) return '/app/simulation?kind=inventory'
  if (/현금|투자|대출|cash/.test(kind)) return '/app/simulation?kind=cash'
  if (/kpi|수익성|매출|원가|거래처/.test(kind)) return '/app/kpi'
  if (/ai|분석/.test(kind)) return '/app/analysis'
  if (/뉴스|공시|news/.test(kind)) return '/app/news'
  return ''
}

export default function Alerts() {
  const navigate = useNavigate()
  const [alerts, setAlerts] = useState(null)
  const [notifs, setNotifs] = useState(null)
  const [events, setEvents] = useState(null)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState('')
  const [status, setStatus] = useState('all')
  const [severity, setSeverity] = useState('all')
  const [category, setCategory] = useState('all')
  const [sort, setSort] = useState('recent')

  const load = () => {
    setLoading(true); setError('')
    // 데모 이벤트는 DEMO_EVENTS_ENABLED=1 환경에만 라우터가 등록된다 — 운영에서는
    // 404가 정상이므로 이 요청 실패가 알림 목록 로드를 막지 않게 개별 처리한다.
    Promise.all([api('/api/alerts'), api('/api/notifications'), api('/api/demo-events').catch(() => null)])
      .then(([a, n, e]) => { setAlerts(a); setNotifs(n); setEvents(e) })
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [])

  const setAlertStatus = async (id, next) => {
    try { await api(`/api/alerts/${id}`, { method: 'PATCH', body: { status: next } }); load() }
    catch (e) { setError(e.message) }
  }
  const readNotif = async id => {
    try { await api(`/api/notifications/${id}/read`, { method: 'PATCH' }); load() }
    catch (e) { setError(e.message) }
  }
  const readAll = async () => {
    try { await api('/api/notifications/read-all', { method: 'POST' }); load() }
    catch (e) { setError(e.message) }
  }
  const runEvent = async key => {
    setRunning(key); setMsg(''); setError('')
    try {
      const r = await api(`/api/demo-events/${key}/run`, { method: 'POST' })
      setMsg(`이벤트 실행 완료 — ${r.steps.join(' → ')}`); load()
    } catch (e) { setError(e.message) } finally { setRunning('') }
  }

  const filtered = useMemo(() => {
    const items = (alerts?.items || []).filter(a =>
      (status === 'all' || (status === 'unread' ? a.status === 'unread' : a.status !== 'unread')) &&
      (severity === 'all' || a.severity === severity) &&
      (category === 'all' || a.category === category))
    return items.sort((a, b) => sort === 'severity'
      ? (severityRank[a.severity] ?? 9) - (severityRank[b.severity] ?? 9) || String(b.created_at).localeCompare(String(a.created_at))
      : String(b.created_at).localeCompare(String(a.created_at)))
  }, [alerts, status, severity, category, sort])

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div><h1 className="text-xl font-bold text-slate-900">알림 센터</h1>
          <p className="mt-1 text-sm text-slate-500">주요 경영 위험과 확인이 필요한 항목을 살펴보세요.</p></div>
        <div className="text-xs text-slate-500">최근 모니터링 {alerts?.summary?.last_monitored_at ? fmtDate(alerts.summary.last_monitored_at) : '기록 없음'}</div>
      </header>

      <section className="grid grid-cols-1 gap-3 sm:grid-cols-3" aria-label="알림 요약">
        {[[alerts?.summary?.unread ?? 0, '미확인 알림', 'text-indigo-700'], [alerts?.summary?.urgent ?? 0, '긴급 대응 필요', 'text-rose-700'], [alerts?.summary?.major ?? 0, '주요 위험', 'text-amber-700']].map(([n, label, tone]) =>
          <Card key={label} onClick={label === '미확인 알림' ? () => setStatus('unread') : undefined} className={`p-4 ${label === '미확인 알림' ? 'cursor-pointer hover:border-indigo-300' : ''}`}><div className={`text-2xl font-bold ${tone}`}>{n}</div><div className="mt-1 text-sm text-slate-500">{label}</div></Card>)}
      </section>

      <div className="flex gap-2 border-b border-slate-200">{[['all','전체',alerts?.summary?.total],['unread','미확인',alerts?.summary?.unread],['done','확인 완료',alerts?.summary?.acknowledged]].map(([key,label,count]) => <button key={key} onClick={() => setStatus(key)} className={`border-b-2 px-3 py-2 text-sm font-medium ${status===key?'border-brand-600 text-brand-700':'border-transparent text-slate-500'}`}>{label} {count ?? 0}</button>)}</div>

      <div className="flex flex-wrap gap-2">
        <select aria-label="중요도" value={severity} onChange={e => setSeverity(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"><option value="all">전체 중요도</option>{['심각', '위험', '주의', '관심'].map(s => <option key={s}>{s}</option>)}</select>
        <select aria-label="위험 유형" value={category} onChange={e => setCategory(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"><option value="all">전체 유형</option>{(alerts?.categories || []).map(c => <option key={c}>{c}</option>)}</select>
        <select aria-label="정렬" value={sort} onChange={e => setSort(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"><option value="recent">최신순</option><option value="severity">중요도순</option></select>
      </div>

      <ErrorBox error={error} />
      {loading ? <Loading /> : <div className="space-y-3">
        {!filtered.length && <EmptyState title="조건에 맞는 알림이 없습니다" desc="필터를 바꾸거나 새 모니터링 결과를 확인하세요." />}
        {filtered.map(a => {
          const target = relatedPath(a)
          return <Card key={a.id} className={`border-l-4 p-4 ${a.severity === '심각' ? 'border-l-rose-600' : a.severity === '위험' ? 'border-l-rose-400' : a.severity === '주의' ? 'border-l-amber-400' : 'border-l-slate-300'}`}>
            <div className="flex flex-wrap items-start gap-3"><SeverityBadge severity={a.severity} />
              <div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><h2 className="font-semibold text-slate-900">{a.title}</h2><Badge tone="slate">{a.category}</Badge><Badge tone={a.status === 'unread' ? 'blue' : 'slate'}>{STATUS_LABEL[a.status] || a.status}</Badge></div>
                <p className="mt-2 whitespace-pre-line text-sm leading-6 text-slate-600">{a.message}</p>
                <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-400"><span>발생 {fmtDate(a.created_at)}</span>{a.basis_date && <span>데이터 기준 {a.basis_date}</span>}</div>
                <div className="mt-3 flex flex-wrap gap-2">{target && <button onClick={() => navigate(target)} className="rounded-lg border border-brand-200 px-3 py-1.5 text-xs font-medium text-brand-700 hover:bg-brand-50">관련 분석 열기 →</button>}
                  {a.status === 'unread' && <button onClick={() => setAlertStatus(a.id, 'read')} className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs hover:bg-slate-50">확인</button>}
                </div>
              </div>
            </div>
          </Card>
        })}
      </div>}

      <details className="rounded-xl border border-amber-200 bg-amber-50/60 p-4">
        <summary className="cursor-pointer list-none"><div className="flex items-center justify-between"><SectionTitle>시장환경 변동 재현</SectionTitle><Badge tone="amber">데모 전용</Badge></div><p className="mt-1 text-xs text-slate-500">테스트 이벤트 기록과 실행 도구입니다. 실제 데이터 기반 알림과 구분됩니다.</p></summary>
        <p className="mb-3 mt-4 text-xs leading-5 text-slate-600">이벤트 실행은 데모 데이터 등록과 기존 규칙 분석을 수행합니다.</p>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">{(events?.available || []).map(ev => <button key={ev.key} onClick={() => runEvent(ev.key)} disabled={!!running} className="rounded-lg border border-slate-200 bg-white p-3 text-left hover:border-amber-400 disabled:opacity-50"><div className="text-sm font-medium">{ev.label}</div><div className="mt-1 line-clamp-2 text-xs text-slate-500">{ev.description}</div></button>)}</div>
        {msg && <p className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">{msg}</p>}
        {events?.history?.length > 0 && <p className="mt-3 text-xs text-slate-500">최근 실행: {events.history.slice(0, 3).map(h => `${h.event_key} (${String(h.created_at).slice(0, 16).replace('T', ' ')})`).join(' · ')}</p>}
      </details>
    </div>
  )
}
