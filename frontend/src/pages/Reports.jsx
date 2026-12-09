import React, { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Badge, Card, EmptyState, ErrorBox, Loading } from '../components/ui'
import MonthlyReport from '../components/MonthlyReport'
import LegacyReportContent from '../components/LegacyReportContent'
import DecisionLink from '../components/DecisionLink'

export default function Reports() {
  const { user } = useAuth()
  const canWrite = ['OWNER', 'ADMIN', 'MEMBER'].includes(user?.role)
  const [data, setData] = useState(null)
  const [period, setPeriod] = useState('')
  const [detail, setDetail] = useState(null)
  const [readiness, setReadiness] = useState(null)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [loading, setLoading] = useState(true)
  const [genning, setGenning] = useState(false)
  const generationLock = useRef(false)
  const selection = useRef(0)

  useEffect(() => {
    let alive = true
    api('/api/reports').then(result => {
      if (!alive) return
      setData(result)
      setPeriod(result.analysis_months?.at(-1) || result.items?.[0]?.period || result.available_months?.at(-1) || '')
    }).catch(e => alive && setError(e.message)).finally(() => alive && setLoading(false))
    return () => { alive = false }
  }, [])
  useEffect(() => {
    if (!period) return
    let alive = true
    setReadiness(null)
    api(`/api/reports/ai/availability?period=${encodeURIComponent(period)}`)
      .then(result => alive && setReadiness(result))
      .catch(e => alive && setReadiness({ available: false, reason: e.message }))
    const latest = data?.items?.filter(r => r.period === period).sort((a, b) => Number(b.report_type === 'ai_monthly_editor') - Number(a.report_type === 'ai_monthly_editor'))[0]
    const request = ++selection.current
    if (latest) api(`/api/reports/${latest.id}`).then(result => { if (alive && request === selection.current) setDetail(result) }).catch(e => alive && setError(e.message))
    else setDetail(null)
    return () => { alive = false }
  }, [period, data])

  const generate = async () => {
    if (generationLock.current || !readiness?.available || !period) return
    generationLock.current = true; setGenning(true); setError(''); setMsg('')
    try {
      const query = new URLSearchParams({ period, analysis_result_id: readiness.analysis_result_id })
      const report = await api(`/api/reports/ai/generate?${query}`, { method: 'POST' })
      setDetail(report)
      const list = await api('/api/reports')
      setData(list)
      setMsg(report.reused ? '동일 입력으로 저장된 전문 보고서를 표시합니다.' : '전문 월간 경영 보고서가 저장되었습니다.')
    } catch (e) { setError(e.message) } finally { generationLock.current = false; setGenning(false) }
  }
  const openDetail = async id => {
    const request = ++selection.current
    try { const report = await api(`/api/reports/${id}`); if (request === selection.current) setDetail(report) } catch (e) { setError(e.message) }
  }
  const downloadPdf = async () => {
    try {
      const blob = await api(`/api/reports/${detail.id}/pdf`)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a'); a.href = url; a.download = `report_${detail.id}.pdf`; a.click(); URL.revokeObjectURL(url)
    } catch (e) { setError(e.message) }
  }
  const reports = (data?.items || []).filter(r => r.period === period)
  return <div className="space-y-3 pb-8">
    <header className="flex flex-wrap items-start justify-between gap-4"><div><h1 className="text-xl font-bold text-slate-900">월간 경영 보고서</h1><p className="mt-1 text-sm text-slate-500">핵심 경영 결론과 의사결정, 검증된 자료를 한눈에 확인합니다.</p></div><div className="flex flex-wrap items-center gap-2"><input type="month" aria-label="보고서 대상 월" value={period} disabled={genning} onChange={e => setPeriod(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm"/>{canWrite && <button onClick={generate} disabled={genning || !readiness?.available} className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-40 hover:bg-brand-700">{genning ? 'AI 보고서 편집 중…' : '전문 보고서 생성'}</button>}</div></header>
    <div className="flex flex-wrap justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"><div className="flex items-center gap-3"><span className="text-slate-500">저장된 보고서</span><select aria-label="저장된 보고서 선택" disabled={!reports.length || genning} value={detail?.id || ''} onChange={e => openDetail(e.target.value)} className="max-w-md rounded-md border border-slate-200 px-3 py-2"><option value="" disabled>보고서 없음</option>{reports.map(r => <option key={r.id} value={r.id}>{r.report_type === 'ai_monthly_editor' ? 'AI 전문' : '규칙 기반 데모'} · {r.title} · {r.created_at?.slice(0, 16).replace('T', ' ')}</option>)}</select></div>{detail?.has_pdf && <button onClick={downloadPdf} className="text-brand-700 font-semibold">기존 PDF 다운로드 ↓</button>}</div>
    <p className="text-xs text-slate-500" role="status">{genning ? '저장된 심층 분석을 월간 보고서로 편집하고 있습니다. 완료까지 잠시 기다려 주세요.' : readiness ? readiness.available ? '생성 준비 완료 · 기존 심층 분석과 당시 저장 자료를 사용합니다. 생성 버튼 클릭 시 AI가 실행됩니다.' : readiness.reason : period ? '생성 가능 여부 확인 중…' : '보고서 대상 월을 선택하세요.'}</p>
    <ErrorBox error={error}/>{msg && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{msg}</p>}
    {loading ? <Loading/> : detail ? <Card className="p-4 lg:p-6">{detail.content?.report_type === 'ai_monthly_editor' && detail.content?.report ? <>
      {detail.content.metadata?.analysis_result_id && <div className="mb-3 flex justify-end">
        <DecisionLink analysisId={detail.content.metadata.analysis_result_id}/></div>}
      <MonthlyReport detail={detail}/>
    </> : <><div className="mb-5 flex justify-between items-center"><h2 className="text-lg font-bold">{detail.title}</h2><Badge tone="purple">기존 규칙 기반 데모</Badge></div><LegacyReportContent detail={detail}/></>}</Card> : <Card className="p-8"><EmptyState title="선택한 월의 보고서가 없습니다" desc="저장된 심층 분석이 있으면 전문 보고서 생성 버튼으로 편집을 시작하세요."/></Card>}
  </div>
}
