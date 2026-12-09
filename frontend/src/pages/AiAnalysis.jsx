import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, fmtDate } from '../api'
import { useAuth } from '../auth'
import { Badge, Card, EmptyState, ErrorBox, Loading, SectionTitle } from '../components/ui'
import StrategyMeetingRoom from '../components/StrategyMeetingRoom'
import DecisionLink from '../components/DecisionLink'

const LABELS = {
  current_situation: '현재 경영 상황', key_kpis: '핵심 KPI', priority_issue_ids: '우선 이슈', decisions_for_ceo: 'CEO 검토 사항', evidence_ids: '분석 근거',
  value: '값', unit: '단위', status: '목표·비교 상태', issue_id: '이슈 ID', title: '제목', importance: '중요도', facts: '확인된 사실', confirmed_causes: '확인된 원인',
  hypotheses: '미확인 가설', expected_impact: '예상 영향', response_timing: '대응 시점', recommended_actions: '권장 조치', domain: '분야', state: '상태', diagnosis: '진단',
  outlook_type: '구분', impact_path: '영향 경로', conditions: '확인 조건', monitoring_indicators: '모니터링 지표', scenario_refs: '관련 시나리오',
  strategy_id: '전략 ID', strategy_name: '전략명', problem_ids: '대상 이슈', action_plan: '실행 방안', owner_department: '담당 권장 부서', timing: '실행 시점', expected_effect: '기대 효과',
  costs_constraints: '비용·제약', interactions: '다른 전략과의 관계', success_metrics: '성과 측정 지표', ceo_decision: 'CEO 결정 사항', simulation_required: '시뮬레이션 필요',
  alternatives: '대안', recommended_option: '권장안', application_conditions: '적용 조건', rationale: '판단 근거', summary: '종합 분석', limitations: '분석 한계', additional_data: '추가 필요 자료', coverage: '데이터 확보 범위',
  finding: '진단 내용', recommended_action: '권장 조치', relevance: '기업 관련성', monitoring_signals: '모니터링 지표', conditions_and_uncertainty: '확인 조건·불확실성', name: '전략명', problem: '해결 과제', actions: '실행 방안', department: '담당 권장 부서', effects: '기대 효과', metrics: '성과 측정 지표', simulation_needed: '시뮬레이션 필요', decision: '의사결정 항목', comparison: '대안 비교', recommendation: '권장 방향', internal_external_links: '내부·외부환경 연관 분석', impact_paths: '경영 영향 경로', uncertainty: '불확실성', key_evidence: '핵심 분석 근거', issue_ids: '관련 경영 이슈',
}
const label = k => LABELS[k] || String(k).replaceAll('_', ' ')
const enumLabel = v => ({ good: '양호', stable: '안정', watch: '관찰 필요', warning: '주의', critical: '긴급', risk: '위험', opportunity: '기회', high: '높음', medium: '보통', low: '낮음', normal: '정상', at_risk: '위험 징후', insufficient_data: '자료 부족' }[String(v).toLowerCase()] || v)
const financialPeriodLabel = value => {
  if (typeof value === 'string') return value.slice(0, 7)
  const start = value?.from?.slice?.(0, 7)
  const end = value?.to?.slice?.(0, 7)
  return start && end ? (start === end ? start : `${start} ~ ${end}`) : null
}
const kpiTone = status => /목표.{0,8}미달|미달|악화|주의/.test(status || '') ? 'border-l-rose-500' : /목표.{0,8}달성|달성|충족|양호/.test(status || '') ? 'border-l-emerald-500' : 'border-l-slate-300'
const scenarioLabel = value => String(value).replace('cash_flow_with_fx', '환율 반영 현금흐름').replace('cash_flow', '현금흐름').replace('inventory', '재고').replace('.confirmed', ' · 확정 거래').replace('.base', ' · 기본 전망').replace('.investment', ' · 투자 포함').replace('.all_planned', ' · 전체 계획 수요').replace('.scenarios.', ' 시나리오 ')
const text = v => v == null ? '미확보' : typeof v === 'boolean' ? (v ? '필요' : '불필요') : typeof v === 'object' ? JSON.stringify(v, null, 2) : String(v)
const asItems = value => value == null ? [] : Array.isArray(value) ? value : [value]
function TextList({ title, items }) { const values = asItems(items); return values.length ? <div><div className="mb-1 text-xs font-semibold text-slate-500">{title}</div><ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">{values.map((x,i)=><li key={i}>{text(x)}</li>)}</ul></div> : null }
function DataFields({ data, skip = [] }) {
  if (!data || typeof data !== 'object') return <p className="whitespace-pre-wrap text-sm text-slate-700">{text(data)}</p>
  return <dl className="grid gap-3 md:grid-cols-2">{Object.entries(data).filter(([k]) => !skip.includes(k)).map(([k, v]) => <div key={k} className="min-w-0"><dt className="text-xs font-semibold text-slate-500">{label(k)}</dt><dd className="mt-1 whitespace-pre-wrap break-words text-sm text-slate-800">{Array.isArray(v) ? v.map(x => ['status','type','importance'].includes(k) ? enumLabel(x) : text(x)).join(', ') : ['status','type','importance'].includes(k) ? enumLabel(v) : text(v)}</dd></div>)}</dl>
}
function Evidence({ ids }) {
  const values = asItems(ids)
  if (!values.length) return null
  return <div className="mt-3 border-t border-slate-100 pt-3"><p className="mb-1 text-xs font-semibold text-slate-500">분석 근거</p><div className="flex flex-wrap gap-1">{values.map((id,i) => <span key={`${i}-${text(id)}`} className="rounded bg-slate-100 px-2 py-1 text-[11px] text-slate-600">{text(id)}</span>)}</div></div>
}
function Details({ title, children, open = false }) { return <details open={open} className="rounded-xl border border-slate-200 bg-white"><summary className="cursor-pointer px-4 py-3 text-sm font-semibold text-slate-800">{title}</summary><div className="space-y-4 border-t border-slate-100 p-4">{children}</div></details> }

export default function AiAnalysis() {
  const { user } = useAuth()
  const [search] = useSearchParams()
  const canRun = ['OWNER', 'ADMIN', 'MEMBER'].includes(user?.role)
  const [tab, setTab] = useState(() => search.get('tab') === 'room' ? 'room' : 'diagnosis')
  const meetingId = search.get('meeting_id')
  const linkedAnalysisId = search.get('analysis_result_id')
  const [section, setSection] = useState(() => search.has('strategy_id') ? 'strategies' : 'issues')
  const [basisDate, setBasisDate] = useState('')
  const [result, setResult] = useState(null)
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

  const createAnalysis = async () => {
    if (!basisDate || running) return
    setRunning(true); setError('')
    try {
      await api(`/api/management-analysis/ai-analysis?as_of=${encodeURIComponent(basisDate)}&reanalyze=true`, { method: 'POST', body: {} })
      await loadResult(basisDate)
    } catch (e) { setError(e.message) } finally { setRunning(false) }
  }

  const a = result?.analysis
  const riskItems = a?.outlook?.filter(x => /risk|threat|danger|위험/i.test(`${x.type || ''} ${x.category || ''} ${x.title || ''}`)) || []
  const opportunities = a?.outlook?.filter(x => !riskItems.includes(x)) || []

  const issueById = Object.fromEntries(asItems(a?.key_issues).map(x => [x?.issue_id, x?.title]))
  const menus = [['issues','주요 경영 이슈'],['domains','분야별 진단'],['outlook','위험 및 성장 기회'],['strategies','AI 추천 경영전략'],['alternatives','전략 대안 비교'],['evidence','종합 분석 및 근거']]
  return <div className={tab === 'room' ? 'ai-analysis-page ai-analysis-page--room' : 'space-y-5'}>
    <header><h1 className="text-lg font-bold text-slate-900">AI 종합 경영 분석</h1><p className="mt-1 text-xs text-slate-500">내부 경영 데이터와 외부환경을 함께 살핀 실제 AI 분석 결과입니다. 전략은 검토 제안이며 승인·실행 완료를 뜻하지 않습니다.</p></header>
    <nav className="flex gap-2" aria-label="AI 경영 분석 메뉴">
      <button onClick={() => setTab('diagnosis')} className={`rounded-lg px-4 py-2 text-sm font-medium ${tab === 'diagnosis' ? 'bg-brand-600 text-white' : 'border border-slate-200 bg-white text-slate-600'}`}>종합 경영 진단</button>
      <button onClick={() => setTab('room')} className={`rounded-lg px-4 py-2 text-sm font-medium ${tab === 'room' ? 'bg-brand-600 text-white' : 'border border-slate-200 bg-white text-slate-600'}`}>AI 경영전략 회의실</button>
    </nav>
    {tab === 'room' ? <StrategyMeetingRoom analysis={result} canWrite={canRun} companyName={user?.company_name}
      initialMeetingId={meetingId ? Number(meetingId) : null} /> : <>
      <div className="flex flex-wrap items-end justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4">
        <div className="flex flex-wrap items-end gap-2"><label className="text-xs text-slate-500">분석 기준일<input type="date" value={basisDate} onChange={e => setBasisDate(e.target.value)} className="mt-1 block rounded-lg border border-slate-300 px-2 py-2 text-sm text-slate-800" /></label><button onClick={() => loadResult(basisDate)} disabled={loading || !basisDate} className="rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:opacity-50">결과 조회</button></div>
        {canRun && <button onClick={createAnalysis} disabled={running || loading || !basisDate} className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{running ? '분석 중…' : 'AI 심층 경영 분석 생성'}</button>}
      </div>
      <ErrorBox error={error} />
      {loading ? <Loading /> : empty ? <EmptyState title="저장된 분석 결과가 없습니다" desc="기준일을 선택해 조회하거나 권한이 있으면 AI 심층 경영 분석을 생성하세요." /> : a && <div className="space-y-4">
        <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500"><span>결과 #{result.id}</span><span>생성 {fmtDate(result.created_at)}</span><span>기준일 {result.as_of}</span><span>{result.model} · {result.reasoning_effort}</span><span>재무 대상 기간: {financialPeriodLabel(result.financial_period) || '저장 결과에 별도 메타데이터 없음'}</span><span>진단 결과의 데이터 범위·시연 여부는 분석 한계에서 확인</span></div>
        <Card className="space-y-4 p-5"><SectionTitle>경영진 핵심 요약</SectionTitle><p className="whitespace-pre-wrap text-sm leading-6 text-slate-800">{a.executive_summary?.current_situation}</p><div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{(a.executive_summary?.key_kpis || []).map((k,i)=><Card key={i} className={`border-l-4 p-4 ${kpiTone(k.status)}`}><div className="text-xs text-slate-500">{k.name}</div><div className="mt-1 text-xl font-bold text-slate-900">{k.value} <span className="text-sm font-medium">{k.unit}</span></div><div className="mt-2 text-xs text-slate-600">{k.status}</div><details className="mt-2"><summary className="cursor-pointer text-xs text-brand-700">비교 근거</summary><Evidence ids={k.evidence_ids}/></details></Card>)}</div><div className="grid gap-2 sm:grid-cols-2">{[riskItems[0],opportunities[0]].filter(Boolean).map((x,i)=><button key={x.title} onClick={()=>setSection('outlook')} className={`rounded-lg border p-3 text-left text-sm ${i===0?'border-rose-200 bg-rose-50 text-rose-900':'border-emerald-200 bg-emerald-50 text-emerald-900'}`}><span className="block text-xs font-semibold">{i===0?'주요 위험':'성장 기회'}</span><span className="mt-1 block font-medium">{x.title}</span></button>)}</div><TextList title="CEO 검토 및 의사결정 필요 사항" items={a.executive_summary?.decisions_for_ceo}/></Card>
        <nav className="flex flex-wrap gap-2" aria-label="진단 영역">{menus.map(([key,name])=><button key={key} onClick={()=>setSection(key)} className={`rounded-lg px-3 py-2 text-sm ${section===key?'bg-brand-600 text-white':'border border-slate-200 bg-white text-slate-600'}`}>{name}</button>)}</nav>
        {section==='issues' && <div className="space-y-3">{(a.key_issues||[]).map((x,i)=><Card key={x.issue_id||i} className="p-4"><div className="flex flex-wrap items-center gap-2"><h3 className="font-semibold text-slate-900">{x.title}</h3><Badge tone={/high|critical|높음|긴급/i.test(x.importance)?'red':'amber'}>{enumLabel(x.importance)}</Badge><span className="text-sm text-slate-600">{x.response_timing}</span></div><p className="mt-2 text-sm text-slate-700">{x.recommended_action}</p><details className="mt-3"><summary className="cursor-pointer text-xs font-semibold text-brand-700">사실·원인·가설·영향·근거</summary><div className="mt-3 space-y-3"><TextList title="확인된 사실" items={x.facts}/><TextList title="확인된 원인" items={x.confirmed_causes}/><TextList title="미확인 가설" items={x.hypotheses}/><p className="text-sm"><b>예상 영향</b><br/>{x.expected_impact}</p><Evidence ids={x.evidence_ids}/></div></details></Card>)}</div>}
        {section==='domains' && <div className="grid gap-3 md:grid-cols-2">{(a.domain_diagnostics||[]).map((x,i)=><Card key={i} className="p-4"><div className="mb-2 flex flex-wrap items-center gap-2"><strong>{x.domain}</strong><Badge>{enumLabel(x.status)}</Badge></div><p className="text-sm leading-6 text-slate-700">{x.finding}</p><Evidence ids={x.evidence_ids}/></Card>)}</div>}
        {section==='outlook' && <div className="grid content-start gap-4 lg:grid-cols-2">{[[riskItems,'위험','red'],[opportunities,'성장 기회','green']].map(([items,title,tone])=><section key={title} className="space-y-2"><SectionTitle>{title}</SectionTitle>{items.map((x,i)=><Card key={i} className="p-4"><h3 className="font-semibold text-slate-900">{x.title}</h3><p className="mt-1 text-sm text-slate-600">{x.relevance}</p><p className="mt-2 text-sm text-slate-700">{x.impact_path}</p><details className="mt-3"><summary className="cursor-pointer text-xs font-semibold text-brand-700">모니터링·조건·시나리오·근거</summary><div className="mt-3 space-y-2"><TextList title="모니터링 지표" items={x.monitoring_signals}/><TextList title="관련 시나리오" items={(x.scenario_refs||[]).map(scenarioLabel)}/><p className="text-sm">{x.conditions_and_uncertainty}</p><Evidence ids={x.evidence_ids}/></div></details><Badge tone={tone}>{enumLabel(x.type)}</Badge></Card>)}</section>)}</div>}
        {section==='strategies' && <div className="space-y-3">{(a.strategies||[]).map((x,i)=><Card key={x.strategy_id} className="p-4"><div className="flex flex-wrap items-center gap-2"><h3 className="text-base font-bold text-slate-900">{x.name}</h3><Badge tone="blue">우선순위 {x.priority}</Badge></div><div className="mt-3 grid gap-3 md:grid-cols-2"><p className="text-sm"><b>해결 과제</b><br/>{x.problem}</p><p className="text-sm"><b>담당·시점</b><br/>{x.department} · {x.timing}</p><div><TextList title="권장 실행 방안" items={x.actions}/></div><div><TextList title="기대 효과" items={x.effects}/></div><p className="text-sm md:col-span-2"><b>CEO 검토 사항</b><br/>{x.ceo_decision}</p></div><details className="mt-3"><summary className="cursor-pointer text-xs font-semibold text-brand-700">제약·성과지표·관련 이슈·근거</summary><div className="mt-3 space-y-3"><DataFields data={{costs_constraints:x.costs_constraints,interactions:x.interactions,metrics:x.metrics,simulation_needed:x.simulation_needed}}/><div className="flex flex-wrap gap-2">{(x.issue_ids||[]).map(id=><Badge key={id}>{issueById[id] || '관련 이슈'} </Badge>)}</div><Evidence ids={x.evidence_ids}/></div></details><Link className="mt-3 inline-flex text-sm font-semibold text-brand-700 underline-offset-4 hover:underline" to={`/app/simulation?analysis_result_id=${result.id}&strategy_id=${encodeURIComponent(x.strategy_id)}`}>위험 시뮬레이션에서 검토</Link></Card>)}</div>}
        {section==='alternatives' && <div className="space-y-3">{(a.strategy_alternatives||[]).map((x,i)=><Card key={i} className="p-4"><h3 className="font-semibold text-slate-900">{x.decision}</h3>{Array.isArray(x.alternatives)&&Array.isArray(x.comparison)&&x.alternatives.length===x.comparison.length?<div className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-3">{x.alternatives.map((option,j)=><div key={j} className="rounded-lg border border-slate-200 p-3"><div className="font-medium text-slate-800">{option}</div><p className="mt-2 text-sm text-slate-600">{x.comparison[j]}</p></div>)}</div>:<><TextList title="대안" items={x.alternatives}/><TextList title="비교" items={x.comparison}/></>}<p className="mt-3 text-sm"><b>권장 방향</b><br/>{x.recommendation}</p><p className="mt-2 text-sm"><b>적용 조건</b><br/>{x.conditions}</p><Evidence ids={x.evidence_ids}/></Card>)}</div>}
        {section==='evidence' && <div className="space-y-4"><Card className="p-4"><SectionTitle>내부·외부환경 연관 분석</SectionTitle><DataFields data={a.integrated_analysis}/></Card><Card className="p-4"><SectionTitle>분석 근거 및 한계</SectionTitle><DataFields data={a.evidence_and_limits}/><p className="mt-3 text-xs text-amber-700">저장 결과에는 당시 근거 registry와 원문 URL이 포함되지 않아 출처 상세는 미저장입니다. 근거 ID만 표시하며 최신 자료로 대체하지 않았습니다.</p></Card></div>}
      </div>}
    </>}
  </div>
}
