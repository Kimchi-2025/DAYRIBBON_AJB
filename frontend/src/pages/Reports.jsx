import React, { useEffect, useRef, useState } from 'react'
import { api, fmtDateTime } from '../api'
import { useAuth } from '../auth'
import { Badge, Card, EmptyState, ErrorBox, Loading } from '../components/ui'
import MonthlyReport from '../components/MonthlyReport'
import CeoReport from '../components/CeoReport'
import LegacyReportContent from '../components/LegacyReportContent'
import DecisionLink from '../components/DecisionLink'

const newRequestId = () => (globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`)
const typeLabel = r => String(r.schema_version || '').startsWith('2') ? 'CEO 보고서(AI 편집)' : r.report_type === 'monthly_management' ? '월간 경영(이전 형식)' : r.report_type === 'ai_monthly_editor' ? 'AI 전문(이전 형식)' : '규칙 기반(AI 미사용)'

export default function Reports() {
  const { user } = useAuth()
  const canWrite = ['OWNER', 'ADMIN', 'MEMBER'].includes(user?.role)
  const [data, setData] = useState(null)
  const [period, setPeriod] = useState('')
  const [detail, setDetail] = useState(null)
  const [readiness, setReadiness] = useState(null)
  const [analysisId, setAnalysisId] = useState('')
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
      .then(result => { if (!alive) return; setReadiness(result); setAnalysisId(String(result.analysis_result_id || '')) })
      .catch(e => alive && setReadiness({ monthly_ready: false, reason: e.message }))
    const latest = data?.items?.filter(r => r.period === period)[0]
    const request = ++selection.current
    if (latest && detail?.period !== period) api(`/api/reports/${latest.id}`).then(result => { if (alive && request === selection.current) setDetail(result) }).catch(e => alive && setError(e.message))
    else if (!latest) setDetail(null)
    return () => { alive = false }
  }, [period, data]) // eslint-disable-line react-hooks/exhaustive-deps

  const generate = async () => {
    if (generationLock.current || !readiness?.monthly_ready || !period) return
    generationLock.current = true; setGenning(true); setError(''); setMsg('')
    try {
      // 요청마다 고유 ID — 네트워크 재전송만 같은 보고서를 반환하고, 의도적인 재생성은 새 보고서로 누적된다.
      const query = new URLSearchParams({ period, request_id: newRequestId() })
      if (analysisId) query.set('analysis_result_id', analysisId)
      const report = await api(`/api/reports/monthly?${query}`, { method: 'POST' })
      const list = await api('/api/reports')
      setDetail(report)
      setData(list)
      setMsg(report.reused ? '같은 요청의 보고서를 표시합니다(중복 전송 방지).' : `${report.display_id || '새 보고서'}가 저장되었습니다.`)
    } catch (e) { setError(e.message) } finally { generationLock.current = false; setGenning(false) }
  }
  const openDetail = async id => {
    const request = ++selection.current
    try { const report = await api(`/api/reports/${id}`); if (request === selection.current) { setDetail(report); if (report.period !== period) setPeriod(report.period) } } catch (e) { setError(e.message) }
  }
  const downloadPdf = async () => {
    try {
      const blob = await api(`/api/reports/${detail.id}/pdf`)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a'); a.href = url; a.download = `report_${detail.id}.pdf`; a.click(); URL.revokeObjectURL(url)
    } catch (e) { setError(e.message) }
  }
  const allReports = data?.items || []
  const latestId = allReports[0]?.id
  const candidates = readiness?.analysis_candidates || []
  const isCeo = String(detail?.content?.metadata?.schema_version || '').startsWith('2')
  const readyMsg = genning ? '저장된 AI 경영 분석을 바탕으로 AI가 CEO 보고서를 편집·검증하고 있습니다(약 2~4분).'
    : !period ? '보고서 대상 월을 선택하세요.'
    : !readiness ? '생성 가능 여부 확인 중…'
    : readiness.monthly_ready ? '생성 준비 완료 · 선택한 AI 분석의 당시 저장 자료만 사용하며 생성 시 AI 편집을 1회 이상 호출합니다.'
    : candidates.length ? (readiness.reason || '분석 결과의 재무 대상 월을 확인할 수 없습니다.')
    : '선택 월의 완료된 AI 경영 분석이 없습니다. AI 분석 화면에서 먼저 생성하세요.'

  return <div className="space-y-3 pb-8">
    <div className="no-print flex flex-wrap items-end justify-between gap-3">
      <div><h1 className="text-[22px] font-bold tracking-tight text-slate-900">CEO 월간 경영 보고서</h1><p className="mt-1 text-xs text-slate-500">저장된 AI 종합 경영 분석에서 CEO에게 필요한 내용과 그래프를 선별해 고정 프레임으로 편집한 최종 보고서입니다.</p></div>
      {detail && <div className="flex items-end gap-2"><p className="mr-1 max-w-[320px] text-[11px] leading-tight text-slate-400">PDF로 저장할 때 브라우저 인쇄 설정의 '머리글 및 바닥글'을 해제하면 날짜·앱 이름·주소가 제거됩니다(보고서 자체 페이지 번호는 유지).</p><button onClick={() => window.print()} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">인쇄 / PDF 저장</button>
        {detail.has_pdf && <button onClick={downloadPdf} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-brand-700 hover:bg-slate-50">기존 PDF 다운로드</button>}</div>}
    </div>
    <div className="no-print grid gap-3 rounded-xl border border-slate-200 bg-white p-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
      <div className="space-y-2"><div className="text-xs font-semibold text-slate-500">신규 보고서 생성</div>
        <div className="flex flex-wrap items-end gap-2"><label className="text-xs text-slate-500">보고 대상 월<input type="month" aria-label="보고서 대상 월" value={period} disabled={genning} onChange={e => setPeriod(e.target.value)} className="mt-1 block rounded-lg border border-slate-300 px-2 py-2 text-sm text-slate-800" /></label>
          {candidates.length > 0 && <label className="text-xs text-slate-500">기반 AI 분석<select aria-label="기반 AI 분석 선택" disabled={genning} value={analysisId} onChange={e => setAnalysisId(e.target.value)} className="mt-1 block max-w-xs rounded-lg border border-slate-300 px-2 py-2 text-sm text-slate-800">{candidates.map((a, i) => <option key={a.id} value={a.id}>{a.display_id || `분석 #${a.id}`} · 기준일 {a.as_of}{i === 0 ? ' (최신)' : ''}</option>)}</select></label>}
          {canWrite && <button onClick={generate} disabled={genning || !readiness?.monthly_ready} className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-40 hover:bg-brand-700">{genning ? 'AI 편집 중…' : '월간 보고서 생성'}</button>}</div>
        <p className="text-xs text-slate-500" role="status">{readyMsg}</p></div>
      <div className="space-y-2 lg:border-l lg:border-slate-100 lg:pl-4"><div className="text-xs font-semibold text-slate-500">저장된 보고서 이력</div>
        <div className="flex flex-wrap items-end gap-2"><select aria-label="저장된 보고서 선택" disabled={!allReports.length || genning} value={detail?.id || ''} onChange={e => openDetail(Number(e.target.value))} className="min-w-0 max-w-full flex-1 rounded-lg border border-slate-300 px-2 py-2 text-sm text-slate-800"><option value="" disabled>보고서 없음</option>{allReports.map(r => <option key={r.id} value={r.id}>{r.display_id || `보고서 #${r.id}`} · 대상 {r.period} · 생성 {fmtDateTime(r.created_at)}{r.analysis_display_id ? ` · 기반 ${r.analysis_display_id}` : ''} · {typeLabel(r)}{r.id === latestId ? ' (최신)' : ''}{r.id === detail?.id ? ' (현재 조회 중)' : ''}</option>)}</select>
          {detail && latestId && detail.id !== latestId && <button onClick={() => openDetail(latestId)} className="pb-2 text-xs font-semibold text-brand-700 underline-offset-4 hover:underline">최신 보고서로</button>}</div>
        {detail && <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500"><span className="text-sm font-bold text-slate-900">{detail.display_id || `보고서 #${detail.id}`}</span>{detail.id === latestId && <Badge tone="green">최신</Badge>}<span>대상 {detail.period}</span><span>생성 {fmtDateTime(detail.created_at)}</span>{detail.analysis_display_id && <span>기반 {detail.analysis_display_id}</span>}<Badge tone={isCeo ? 'blue' : 'slate'}>{typeLabel(detail)}</Badge></div>}
      </div>
    </div>
    <ErrorBox error={error} />{msg && <p role="status" className="no-print rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{msg}</p>}
    {loading ? <Loading /> : detail ? (isCeo
      ? <div className="ceo-print-root">{detail.content.metadata?.analysis_result_id && <div className="no-print mx-auto mb-2 flex max-w-[900px] justify-end"><DecisionLink analysisId={detail.content.metadata.analysis_result_id} /></div>}<CeoReport detail={detail} /></div>
      : <Card className="p-4 lg:p-6">{detail.content?.report && ['ai_monthly_editor', 'monthly_management'].includes(detail.content?.report_type) ? <>
        {detail.content.metadata?.analysis_result_id && <div className="no-print mb-3 flex justify-end"><DecisionLink analysisId={detail.content.metadata.analysis_result_id} /></div>}
        <MonthlyReport detail={detail} />
      </> : <><div className="mb-5 flex items-center justify-between"><h2 className="text-lg font-bold">{detail.title}</h2><Badge tone="purple">규칙 기반 · AI 미사용</Badge></div><LegacyReportContent detail={detail} /></>}</Card>)
      : <Card className="p-8"><EmptyState title="선택한 월의 보고서가 없습니다" desc="AI 경영 분석을 실행한 뒤 월간 보고서 생성 버튼으로 작성하세요." /></Card>}
  </div>
}
