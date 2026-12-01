import React, { useEffect, useMemo, useState } from 'react'
import { api, fmtDate } from '../api'
import { Badge, Card, EmptyState, ErrorBox, Loading } from '../components/ui'

const tabs = [['events', '통합 사건'], ['articles', '전체 뉴스'], ['filings', '기업 공시'], ['policy', '경제·산업 정책']]
const pick = (obj, ...keys) => keys.map(k => obj?.[k]).find(v => v !== undefined && v !== null && v !== '')
const arr = value => Array.isArray(value) ? value : []
const records = data => arr(data?.events || data?.items || data?.results || data?.disclosures || data?.documents || data?.filings || data?.articles || data?.releases || data?.data)
const titleOf = x => pick(x, 'title', 'event_title', 'report_name', 'name', 'headline') || [x?.company_name, x?.filing_type].filter(Boolean).join(' · ') || '제목 없음'
const dateOf = x => pick(x, 'published_at', 'event_date', 'announcement_date', 'announced_at', 'date', 'filing_date', 'created_at')
const sourceUrl = x => pick(x, 'url', 'source_url', 'document_url', 'link', 'original_url')
const labelOf = x => pick(x, 'event_type', 'type', 'category', 'source')
const vals = v => Array.isArray(v) ? v.join(', ') : (typeof v === 'object' && v ? JSON.stringify(v) : v)

export default function News() {
  const [tab, setTab] = useState('events')
  const [filters, setFilters] = useState({ search: '', start: '', end: '', company: '', industry: '', event_type: '', source: '' })
  const [page, setPage] = useState(0)
  const [data, setData] = useState(null)
  const [selected, setSelected] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const limit = 20

  useEffect(() => {
    let alive = true
    setLoading(true); setError(''); setData(null); setSelected(null)
    const path = tab === 'events' ? '/api/news-sns/registry/events'
      : tab === 'articles' ? '/api/news-sns/articles'
        : tab === 'policy' ? '/api/news-sns/policy/releases'
          : filters.source === 'sec' ? '/api/news-sns/sec/filings' : '/api/news-sns/opendart/disclosures'
    const params = new URLSearchParams({ limit: String(limit), offset: String(page * limit) })
    if (tab === 'events') ['start', 'end', 'company', 'industry', 'event_type', 'source'].forEach(k => filters[k] && params.set(k, filters[k]))
    else if (filters.search.trim()) params.set('q', filters.search.trim())
    api(`${path}?${params}`).then(result => { if (alive) setData(result) }).catch(e => { if (alive) setError(e.message) }).finally(() => { if (alive) setLoading(false) })
    return () => { alive = false }
  }, [tab, page, filters.start, filters.end, filters.company, filters.industry, filters.event_type, filters.source])

  const rows = useMemo(() => records(data).filter(x => {
    const q = filters.search.trim().toLowerCase()
    return !q || [titleOf(x), pick(x, 'company', 'company_name', 'summary'), labelOf(x)].some(v => String(v || '').toLowerCase().includes(q))
  }), [data, filters.search])
  const total = Number(data?.total ?? data?.count ?? rows.length)

  const openEvent = async event => {
    const id = pick(event, 'event_id', 'id')
    if (id === undefined) { setSelected(event); return }
    setSelected({ ...event, detailLoading: true })
    try {
      const detail = await api(`/api/news-sns/registry/events/${encodeURIComponent(id)}`)
      setSelected({ ...(detail.event || event), core_analysis: detail.core_analysis || detail.event?.core_analysis || event.core_analysis, documents: detail.documents || [] })
    }
    catch (e) { setSelected({ ...event, detailError: e.message }) }
  }

  const field = (label, value) => value !== undefined && value !== null && value !== '' && (
    <div className="rounded-lg bg-slate-50 p-3"><div className="text-[11px] text-slate-500 mb-1">{label}</div><div className="text-sm text-slate-800 whitespace-pre-wrap break-words">{String(vals(value))}</div></div>
  )
  const core = selected?.core_analysis
  const importance = core?.importance
  const novelty = core?.novelty
  const mentions = core?.mentions
  const documents = arr(selected?.documents)

  return <div className="space-y-4">
    <div><h1 className="text-lg font-bold text-slate-900">뉴스 · 산업 동향</h1><p className="text-xs text-slate-500">Finance API에 등록된 실제 사건, 뉴스, 공시와 정책 자료</p></div>
    <div className="flex gap-2 border-b border-slate-200">{tabs.map(([id, label]) => <button key={id} onClick={() => { setTab(id); setPage(0) }} className={`px-3 py-2 text-sm border-b-2 ${tab === id ? 'border-brand-600 text-brand-700 font-semibold' : 'border-transparent text-slate-500'}`}>{label}</button>)}</div>

    <Card className="p-3 flex flex-wrap gap-2 items-center">
      <input value={filters.search} onChange={e => setFilters({ ...filters, search: e.target.value })} placeholder="검색" className="text-sm border border-slate-300 rounded-lg px-3 py-1.5" />
      {tab === 'events' ? <>
        <input type="date" aria-label="시작일" value={filters.start} onChange={e => setFilters({ ...filters, start: e.target.value })} className="text-sm border border-slate-300 rounded-lg px-2 py-1.5" />
        <input type="date" aria-label="종료일" value={filters.end} onChange={e => setFilters({ ...filters, end: e.target.value })} className="text-sm border border-slate-300 rounded-lg px-2 py-1.5" />
        <input value={filters.company} onChange={e => setFilters({ ...filters, company: e.target.value })} placeholder="기업" className="text-sm border border-slate-300 rounded-lg px-3 py-1.5" />
        <input value={filters.industry} onChange={e => setFilters({ ...filters, industry: e.target.value })} placeholder="산업" className="text-sm border border-slate-300 rounded-lg px-3 py-1.5" />
        <input value={filters.event_type} onChange={e => setFilters({ ...filters, event_type: e.target.value })} placeholder="사건 유형" className="text-sm border border-slate-300 rounded-lg px-3 py-1.5" />
        <input value={filters.source} onChange={e => setFilters({ ...filters, source: e.target.value })} placeholder="출처" className="text-sm border border-slate-300 rounded-lg px-3 py-1.5" />
      </> : null}
      {tab === 'filings' && <div className="flex gap-1 ml-auto"><button onClick={() => { setFilters({ ...filters, source: 'opendart' }); setPage(0) }} className={`text-xs px-2 py-1 rounded ${filters.source !== 'sec' ? 'bg-brand-50 text-brand-700' : 'bg-slate-100 text-slate-600'}`}>OpenDART</button><button onClick={() => { setFilters({ ...filters, source: 'sec' }); setPage(0) }} className={`text-xs px-2 py-1 rounded ${filters.source === 'sec' ? 'bg-brand-50 text-brand-700' : 'bg-slate-100 text-slate-600'}`}>SEC</button></div>}
    </Card>

    <ErrorBox error={error} />
    {loading ? <Loading /> : error ? null : rows.length === 0 ? <Card><EmptyState title="조건에 맞는 자료가 없습니다" /></Card> : tab === 'events' ? <div className="grid lg:grid-cols-2 gap-3 items-start">
      <div className="space-y-2">{rows.map((x, i) => <Card key={pick(x, 'event_id', 'id') ?? i} className={`p-4 cursor-pointer hover:border-brand-300 ${selected && pick(selected, 'event_id', 'id') === pick(x, 'event_id', 'id') ? 'border-brand-400' : ''}`} onClick={() => openEvent(x)}>
        <div className="flex flex-wrap items-center gap-2 mb-2"><Badge tone="blue">{labelOf(x) || '사건'}</Badge><span className="text-[11px] text-slate-400 ml-auto">{fmtDate(dateOf(x))}</span></div>
        <div className="font-semibold text-sm text-slate-900">{titleOf(x)}</div>
        <div className="mt-2 flex flex-wrap gap-x-3 text-xs text-slate-500"><span>{vals(pick(x, 'companies', 'company_names', 'company', 'subject_name')) || '관련 기업 미기재'}</span><span>언급량 {pick(x, 'mention_count') ?? x.core_analysis?.mentions?.total_documents ?? '미기재'}</span></div>
      </Card>)}</div>
      <Card className="p-5 lg:sticky lg:top-4">{!selected ? <EmptyState title="사건을 선택하세요" /> : <div className="space-y-3">
        {selected.detailLoading ? <Loading /> : <>
          <div className="flex gap-2"><Badge tone="blue">{labelOf(selected) || '통합 사건'}</Badge>{selected.importance != null && <Badge tone="amber">중요도 {selected.importance}</Badge>}{selected.novelty != null && <Badge>신규성 {selected.novelty}</Badge>}</div>
          <h2 className="font-bold text-slate-900">{titleOf(selected)}</h2><div className="text-xs text-slate-500">{fmtDate(dateOf(selected))}</div>
          {selected.detailError && <ErrorBox error={selected.detailError} />}
      {field('핵심 사실', pick(selected, 'key_facts', 'facts', 'summary'))}
          {field('중요도', importance?.status === 'unavailable' ? '미분석' : importance?.grade)}{field('신규성', novelty?.status === 'unverified' ? '미검증' : novelty?.new_facts)}{field('언급량', mentions?.total_documents ?? pick(selected, 'mention_count'))}
          {field('관련 기업', pick(selected, 'companies', 'company_names', 'company', 'subject_name'))}
          <div className="text-xs font-semibold text-slate-700">핵심 분석</div>
          {!core ? <div className="text-sm text-slate-500">분석 정보 없음</div> : <div className="space-y-2">
            {importance?.status === 'unavailable' ? <Badge tone="slate">중요도 미분석</Badge> : field('중요도 판단 근거', importance?.reason)}
            {novelty?.status === 'unverified' ? <Badge tone="amber">신규성 미검증</Badge> : field('신규성 판단 근거', novelty?.reason)}
            {arr(importance?.key_facts).map((fact, i) => <div key={i} className="rounded-lg bg-slate-50 p-3 text-xs"><b>{fact.field || '핵심 사실'}</b>: {fact.source_value || fact.evidence_quote || vals(fact)}{fact.unit ? ` ${fact.unit}` : ''}</div>)}
            {(core.status === 'unavailable' || core.status === 'unverified') && <Badge tone={core.status === 'unavailable' ? 'slate' : 'amber'}>{core.status === 'unavailable' ? '미분석' : '미검증'}</Badge>}
          </div>}
          {documents.length ? documents.map((doc, i) => <div key={doc.document_id || i} className="text-xs text-slate-500">원천: {doc.source || doc.kind || '자료'} · {doc.verification_status === 'unverified' ? '미검증' : doc.title || ''} {sourceUrl(doc) && <a href={sourceUrl(doc)} target="_blank" rel="noopener noreferrer" className="text-brand-600 hover:underline">원문 ↗</a>}</div>) : <div className="text-xs text-slate-500">원천: {pick(selected, 'source', 'source_name') || '미기재'}</div>}
          {!documents.length && sourceUrl(selected) && <a href={sourceUrl(selected)} target="_blank" rel="noopener noreferrer" className="inline-block text-xs text-brand-600 hover:underline">원문 보기 ↗</a>}
        </>}
      </div>}</Card>
    </div> : <div className="space-y-2">{rows.map((x, i) => <Card key={pick(x, 'id', 'article_id', 'document_id', 'filing_id', 'release_id') ?? i} className="p-4"><div className="flex items-start gap-3"><div className="flex-1"><div className="flex gap-2 items-center mb-1"><Badge tone="blue">{tab === 'filings' ? (filters.source === 'sec' ? 'SEC' : 'OpenDART') : labelOf(x) || (tab === 'policy' ? '정책' : '뉴스')}</Badge><span className="text-[11px] text-slate-400">{fmtDate(dateOf(x))}</span></div><div className="font-semibold text-sm text-slate-900">{titleOf(x)}</div><p className="text-xs text-slate-500 mt-1">{pick(x, 'summary', 'description', 'remark', 'company_name', 'source')}</p></div>{sourceUrl(x) && <a href={sourceUrl(x)} target="_blank" rel="noopener noreferrer" className="text-xs text-brand-600 whitespace-nowrap">원문 ↗</a>}</div></Card>)}</div>}

    {!loading && !error && total > limit && <div className="flex justify-center items-center gap-3 text-sm"><button disabled={page === 0} onClick={() => setPage(page - 1)} className="px-3 py-1 rounded border disabled:opacity-40">이전</button><span>{page + 1} / {Math.ceil(total / limit)}</span><button disabled={(page + 1) * limit >= total} onClick={() => setPage(page + 1)} className="px-3 py-1 rounded border disabled:opacity-40">다음</button></div>}
  </div>
}
