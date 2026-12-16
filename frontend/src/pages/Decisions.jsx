import React, { useEffect, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { api, fmtDate, fmtNum } from '../api'
import { useAuth } from '../auth'
import { clearDraft, clearFormDraft, decisionDraftFrom, loadDraft, loadFormDraft, pendingDrafts, saveDraft, saveFormDraft } from '../agendaDraft'
import { Badge, Card, EmptyState, ErrorBox, Loading } from '../components/ui'

const options = { 수용: '채택', 보류: '보류', 미수용: '기각' }
const statuses = { 등록: '예정', '진행 중': '진행 중', 완료: '완료' }
const complete = '처리 완료'
const processingStates = ['검토 대기', '검토 중', '진행 중', complete]
const decisionTabs = { all: '전체', active: '진행 중', completed: complete }
const processingState = status => processingStates.includes(status) ? status : '진행 중'
const field = 'mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900'
const primary = 'rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50'
const secondary = 'rounded-lg border border-slate-300 px-3 py-2 text-sm hover:bg-slate-50'
const linkStyle = 'text-sm font-medium text-brand-700 hover:underline'
const linkFields = ['analysis_result_id', 'strategy_id', 'meeting_id', 'simulation_id']
const titleOf = d => d.title || d.strategy_name || d.analysis_title
const savedInputs = d => Object.fromEntries(linkFields.filter(k => d[k]).map(k => [k, d[k]]))
const koreaToday = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Seoul' }).format(new Date())
const dayOffset = (date, today) => {
  if (!date) return null
  const [year, month, day] = date.slice(0, 10).split('-').map(Number)
  const [todayYear, todayMonth, todayDay] = today.split('-').map(Number)
  if (![year, month, day, todayYear, todayMonth, todayDay].every(Number.isFinite)) return null
  return Math.round((Date.UTC(year, month - 1, day) - Date.UTC(todayYear, todayMonth - 1, todayDay)) / 86400000)
}
const dueLabel = (date, today, isComplete) => {
  if (!date) return '기한 미지정'
  const offset = dayOffset(date, today)
  if (offset == null) return date
  if (isComplete) return date
  if (offset < 0) return `${date} · ${Math.abs(offset)}일 초과`
  return `${date} · ${offset === 0 ? 'D-Day' : `D-${offset}`}`
}
const decisionTone = { 수용: 'green', 보류: 'amber', 미수용: 'slate' }

function FollowUpProgress({ tasks }) {
  if (!tasks.length) return <span className="text-xs text-slate-500">후속 조치 없음</span>
  const done = tasks.filter(task => task.status === '완료').length
  const percent = Math.round(done / tasks.length * 100)
  return <span className="flex min-w-40 flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-600">
    <span>후속 조치 {done}/{tasks.length} 완료 · {percent}%</span>
    <span className="h-1.5 min-w-20 flex-1 overflow-hidden rounded-full bg-slate-200" role="progressbar"
      aria-label="후속 조치 진행률" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}>
      <span className={`block h-full rounded-full ${percent === 100 ? 'bg-emerald-500' : 'bg-brand-600'}`}
        style={{ width: `${percent}%` }}/>
    </span>
  </span>
}

function Input({ label, name, value, change, multiline, ...props }) {
  const Control = multiline ? 'textarea' : 'input'
  return <label className={multiline ? 'text-sm md:col-span-2' : 'text-sm'}>{label}
    <Control className={field} name={name} value={value ?? ''} onChange={e => change(name, e.target.value)} {...props}/>
  </label>
}

function References({ context }) {
  if (!context || !context.links.analysis_result_id && !context.links.simulation_id) return null
  const { links, strategy, simulation: s } = context
  const metrics = {
    cash: [['minimum', '예상 최저 현금'], ['required_liquidity', '추가 필요 유동성']],
    inventory: [['maximum_shortage', '최대 부족량'], ['first_shortage', '최초 부족일'], ['below_safety', '안전재고 미달']],
    external: [['net', '순 손익 영향']],
  }
  const format = value => value == null ? '—' : typeof value === 'boolean' ? (value ? '예' : '아니요')
    : typeof value === 'number' ? fmtNum(value, 2) + (s.unit === 'KRW' ? '원' : ' ' + (s.unit || '')) : value
  return <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-4">
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
      {links.analysis_result_id && (context.executive_analysis
        ? <Link className={linkStyle} to={'/app/analysis?' + new URLSearchParams(savedInputs({
          analysis_result_id: links.analysis_result_id, strategy_id: links.strategy_id,
        }))}>{context.analysis_title || '관련 분석'} ↗</Link>
        : <span className="text-sm">{context.analysis_title}</span>)}
      {links.meeting_id && <Link className={linkStyle} to={'/app/analysis?tab=room&meeting_id=' + links.meeting_id}>전략 회의 ↗</Link>}
      {links.simulation_id && <Link className={linkStyle} to={'/app/simulation?simulation_id=' + links.simulation_id}>저장 시뮬레이션 ↗</Link>}
    </div>
    {strategy && <p className="text-sm"><strong>{strategy.name}</strong>{strategy.problem && ' · ' + strategy.problem}</p>}
    {!!context.issues.length && <p className="text-sm text-slate-600">{context.issues.join(' · ')}</p>}
    {!!context.evidence?.length && <details className="text-sm text-slate-600"><summary className="cursor-pointer">저장된 근거 참조</summary>
      <ul className="mt-1 space-y-1 break-all">{context.evidence.map(item => <li key={item.id}>{item.id}
        {typeof item.source === 'string' && ' · ' + item.source}
        {item.value != null && ' · ' + fmtNum(item.value, 2) + ' ' + (item.unit || '')}</li>)}</ul></details>}
    {s && <div className="space-y-1 text-sm"><p className="font-medium">{s.target || { cash: '자금 및 투자', inventory: '재고 및 공급망', external: '외부환경' }[s.kind]}
      {s.as_of && ' · 기준일 ' + s.as_of} · {s.generated_data ? '시연 데이터 포함 전망' : '시뮬레이션 전망'}</p>
      {(metrics[s.kind] || []).filter(([k]) => s.baseline?.[k] != null || s.changed?.[k] != null)
        .map(([key, label]) => <p key={key}>{label} {format(s.baseline?.[key])} → {format(s.changed?.[key])}</p>)}</div>}
  </div>
}

function DecisionForm({ requested, manual, draft, existing, companyId, onCancel, onSave }) {
  const [query, setQuery] = useState(requested)
  const [analyses, setAnalyses] = useState([])
  const [context, setContext] = useState(null)
  const [checking, setChecking] = useState(Boolean(requested))
  const [error, setError] = useState('')
  const draftMeetingId = draft?.links?.meeting_id || Number(new URLSearchParams(requested || '').get('meeting_id')) || null
  const [form, setForm] = useState(() => ({ title: '', decision: '', reason: '', assignee: '', due_date: '',
    execution_plan: '', status: '검토 대기',
    // 이전에 작성하다 나간 폼 내용이 있으면 안건 초안 위에 그대로 복원한다.
    ...(loadFormDraft(companyId, draftMeetingId) || {}) }))
  const [saving, setSaving] = useState(false)
  const [registerActions, setRegisterActions] = useState(true)
  useEffect(() => {
    if (manual) api('/api/analysis').then(data => setAnalyses(data.items || [])).catch(e => setError(e.message))
  }, [manual])
  useEffect(() => {
    setContext(null)
    setError('')
    if (!query) { setChecking(false); return }
    const controller = new AbortController()
    setChecking(true)
    api('/api/decisions/context?' + query, { signal: controller.signal }).then(data => {
      if (controller.signal.aborted) return
      setContext(data)
      const restored = loadFormDraft(companyId, draftMeetingId)
      if (data.strategy) {
        const { name, department, actions, timing } = data.strategy
        setForm(previous => ({ ...previous, title: (name || '').slice(0, 300),
          assignee: (department || '').slice(0, 100), execution_plan: [...(actions || []), timing].filter(Boolean).join('\n') }))
      }
      // 회의실에서 넘어온 AI 안건 초안은 연결 전략 프리필 위에 덮어쓴다(CEO가 수정·확정).
      if (draft) {
        setForm(previous => ({ ...previous,
          title: draft.title ?? previous.title, reason: draft.reason ?? previous.reason,
          execution_plan: draft.execution_plan ?? previous.execution_plan,
          assignee: draft.assignee || previous.assignee, due_date: draft.due_date || previous.due_date }))
      }
      // 다른 메뉴 이동 후 돌아온 경우 작성 중이던 폼 내용을 최우선 복원한다.
      if (restored) setForm(previous => ({ ...previous, ...restored }))
    }).catch(e => { if (!controller.signal.aborted) setError(e.message) })
      .finally(() => { if (!controller.signal.aborted) setChecking(false) })
    return () => controller.abort()
  }, [query])
  const change = (name, value) => setForm(previous => {
    const next = { ...previous, [name]: value }
    if (draftMeetingId) saveFormDraft(companyId, draftMeetingId, next)
    return next
  })
  async function submit(e) {
    e.preventDefault()
    if (saving || checking || (query && !context)) return
    const duplicate = draftMeetingId && (existing || []).some(d => d.meeting_id === draftMeetingId
      && (d.title || '').trim() === form.title.trim())
    if (duplicate && !window.confirm('같은 회의·같은 제목의 의사결정이 이미 등록되어 있습니다. 그래도 등록할까요?')) return
    setSaving(true); setError('')
    try {
      const saved = await api('/api/decisions', { method: 'POST',
        body: { ...form, title: form.title.trim(), status: form.status || '검토 대기', ...context?.links } })
      // 채택(수용)된 안건의 확인된 실행 사항만 후속 조치로 함께 등록한다.
      const tasks = []
      if (registerActions && form.decision === '수용' && draft?.actions?.length) {
        for (const action of draft.actions.slice(0, 20)) {
          try {
            tasks.push(await api('/api/follow-ups', { method: 'POST', body: {
              decision_id: saved.id, title: action.slice(0, 300), description: '',
              assignee: form.assignee || '', due_date: form.due_date || '', status: '등록',
              result: '', kpi: '', target: '' } }))
          } catch { /* 개별 실패는 건너뛰고 나머지를 저장한다. */ }
        }
      }
      if (draftMeetingId) {
        // 초안은 삭제하지 않고 '등록 완료'로 표시한다 — 회의실에서 재등록되지 않고 원문도 보존된다.
        const kept = loadDraft(companyId, draftMeetingId)
        if (kept) saveDraft(companyId, draftMeetingId, { ...kept, pending_registration: false,
          registered: true, registered_decision_id: saved.id })
        else clearDraft(companyId, draftMeetingId)
        clearFormDraft(companyId, draftMeetingId)
      }
      onSave(saved, tasks)
    } catch (e) { setError(e.message) } finally { setSaving(false) }
  }
  return <Card className="space-y-4 p-5">
    <div className="flex items-center justify-between"><h2 className="font-semibold">새 의사결정</h2>
      <button className={secondary} onClick={onCancel}>닫기</button></div>
    {manual && <label className="block text-sm">연결 분석
      <select className={field} value={new URLSearchParams(query).get('analysis_result_id') || ''}
        onChange={e => { setContext(null); setChecking(Boolean(e.target.value)); setQuery(e.target.value ? 'analysis_result_id=' + e.target.value : '') }}>
        <option value="">분석 선택 안 함</option>
        {analyses.map(a => <option key={a.id} value={a.id}>{a.title} · {a.basis_date}</option>)}
      </select></label>}
    {checking ? <Loading/> : <References context={context}/>}
    <ErrorBox error={error}/>
    <form onSubmit={submit} className="grid gap-3 md:grid-cols-2">
      <Input label="결정 제목" name="title" value={form.title} change={change} required maxLength={300}/>
      <label className="text-sm">최종 결정<select className={field} value={form.decision} onChange={e => change('decision', e.target.value)}>
        <option value="">미결정 · 안건만 등록(검토 대기)</option>
        {Object.entries(options).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label className="text-sm">처리 상태<select className={field} value={form.status} onChange={e => change('status', e.target.value)}>
        {['검토 대기', '검토 중', '진행 중'].map(value => <option key={value}>{value}</option>)}</select></label>
      <Input label="결정 사유" name="reason" value={form.reason} change={change} multiline rows={2} required/>
      <Input label="실행 방안 및 조건" name="execution_plan" value={form.execution_plan} change={change} multiline rows={3}/>
      <Input label="담당 부서 또는 담당자" name="assignee" value={form.assignee} change={change} maxLength={100}/>
      <Input label="실행 기한" name="due_date" value={form.due_date} change={change} type="date"/>
      {form.decision === '수용' && draft?.actions?.length > 0 && <label className="flex items-center gap-2 text-sm md:col-span-2">
        <input type="checkbox" checked={registerActions} onChange={e => setRegisterActions(e.target.checked)}/>
        안건의 실행 사항 {draft.actions.length}건을 후속 조치로 함께 등록</label>}
      <div><button className={primary} disabled={checking || saving || Boolean(query && !context) || !form.title.trim() || !form.reason.trim()}>결정 저장</button></div>
    </form>
  </Card>
}

function FollowUpForm({ decisionId, task, metrics, onCancel, onSave }) {
  const [form, setForm] = useState(() => task ? { ...task } : { status: '등록' })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const change = (name, value) => setForm(previous => ({ ...previous, [name]: value }))
  async function submit(e) {
    e.preventDefault()
    if (saving) return
    setSaving(true); setError('')
    try {
      const body = Object.fromEntries(['title', 'description', 'assignee', 'due_date', 'status', 'result', 'kpi', 'target']
        .map(key => [key, form[key] || '']))
      const saved = await api(task ? '/api/follow-ups/' + task.id : '/api/follow-ups',
        { method: task ? 'PATCH' : 'POST', body: task ? body : { ...body, decision_id: decisionId } })
      onSave(saved)
    } catch (e) { setError(e.message) } finally { setSaving(false) }
  }
  const inputs = [
    ['title', '실행 과제명', { required: true, maxLength: 300 }],
    ['assignee', '담당자', { required: true, maxLength: 100 }],
    ['description', '실행 내용', { multiline: true, rows: 2, required: true }],
    ['due_date', '완료 예정일', { type: 'date', required: true }],
    ['kpi', '관련 KPI', { list: 'decision-kpis', maxLength: 300 }],
    ['target', '목표값', { maxLength: 300 }],
    ['result', '실행 결과 및 비고', { multiline: true, rows: 2 }],
  ]
  return <form onSubmit={submit} className="grid gap-3 rounded-lg border border-slate-200 p-4 md:grid-cols-2">
    <div className="md:col-span-2"><ErrorBox error={error}/></div>
    {inputs.map(([name,label,props]) => <Input key={name} label={label} name={name} value={form[name]} change={change} {...props}/>)}
    <datalist id="decision-kpis">{(metrics || []).map((name, i) => <option key={i} value={name}/>)}</datalist>
    <label className="text-sm">진행 상태<select className={field} value={form.status} onChange={e => change('status', e.target.value)}>
      {Object.entries(statuses).map(([key,label]) => <option key={key} value={key}>{label}</option>)}</select></label>
    <div className="flex items-end gap-2"><button disabled={saving} className={primary}>저장</button>
      <button type="button" className={secondary} onClick={onCancel}>취소</button></div>
  </form>
}

function TaskCard({ task, overdue, edit }) {
  return <article className="space-y-1 border-b border-slate-100 py-3 last:border-b-0">
    <div className="flex flex-wrap items-center gap-2"><strong className="text-sm">{task.title}</strong>
      <Badge tone={task.status === '완료' ? 'green' : task.status === '진행 중' ? 'blue' : 'slate'}>{statuses[task.status]}</Badge>
      {overdue(task) && <Badge tone="red">기한 초과</Badge>}
      {edit && <button className={'ml-auto ' + linkStyle} onClick={edit}>수정</button>}</div>
    <p className="text-xs text-slate-500">{task.assignee || '담당 미지정'} · {task.due_date || '기한 미지정'}</p>
    {task.description && <p className="whitespace-pre-line text-sm">{task.description}</p>}
    {(task.kpi || task.target) && <p className="text-sm text-slate-600">{[task.kpi, task.target && '목표 ' + task.target].filter(Boolean).join(' · ')}</p>}
    {task.result && <p className="whitespace-pre-line text-sm text-slate-600">결과 및 비고 · {task.result}</p>}
  </article>
}

function DecisionDetail({ decision, tasks, admin, canWrite, overdue, saveTask, saveDecision, removeDecision }) {
  const [context, setContext] = useState(null)
  const [error, setError] = useState('')
  const [editing, setEditing] = useState(null)
  const [saving, setSaving] = useState(false)
  useEffect(() => {
    const query = new URLSearchParams(savedInputs(decision)).toString()
    if (!query) return
    const controller = new AbortController()
    api('/api/decisions/context?' + query, { signal: controller.signal }).then(setContext)
      .catch(e => { if (!controller.signal.aborted) setError(e.message) })
    return () => controller.abort()
  }, [decision.id])
  async function updateStatus(status) {
    if (saving) return
    const remaining = decision.follow_ups.filter(task => task.status !== '완료').length
    const confirmIncomplete = status === complete && remaining > 0
    if (confirmIncomplete && !window.confirm(`미완료 후속 조치가 ${remaining}건 남아 있습니다. 의사결정을 처리 완료할까요?`)) return
    setSaving(true)
    setError('')
    try {
      const body = { status, confirm_incomplete: confirmIncomplete }
      const path = '/api/decisions/' + decision.id
      const saved = await api(path, { method: 'PATCH', body }).catch(e => {
        if (e.detail?.code !== 'incomplete_follow_ups' || confirmIncomplete) throw e
        return window.confirm(e.message + ' 의사결정을 처리 완료할까요?')
          ? api(path, { method: 'PATCH', body: { ...body, confirm_incomplete: true } }) : null
      })
      if (saved) saveDecision(saved)
    } catch (e) { setError(e.message) } finally { setSaving(false) }
  }
  async function remove() {
    if (saving || !window.confirm(`‘${titleOf(decision)}’ 결정을 목록에서 삭제할까요?`)) return
    setSaving(true)
    setError('')
    try {
      await api('/api/decisions/' + decision.id, { method: 'DELETE' })
      removeDecision(decision.id)
    } catch (e) { setError(e.message) } finally { setSaving(false) }
  }
  async function updateDecisionValue(value) {
    if (saving) return
    if (value === '수용' && !window.confirm('이 안건을 채택할까요? 채택 후 실행 관리로 진행합니다.')) return
    setSaving(true)
    setError('')
    try {
      const saved = await api('/api/decisions/' + decision.id, { method: 'PATCH',
        body: { decision: value || '' } })
      if (saved) saveDecision(saved)
    } catch (e) { setError(e.message) } finally { setSaving(false) }
  }
  return <div className="space-y-4 border-t border-slate-100 px-4 pb-4 pt-3">
    {admin && <div className="flex flex-wrap items-center gap-2">
      <label className="flex items-center gap-2 text-sm">최종 결정
        <select className="rounded-lg border border-slate-300 p-1.5" disabled={saving}
          value={decision.decision || ''} onChange={e => updateDecisionValue(e.target.value)}>
          <option value="">미결정</option>
          {Object.entries(options).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </label>
      <label className="flex items-center gap-2 text-sm">처리 상태
        <select className="rounded-lg border border-slate-300 p-1.5" disabled={saving} value={processingState(decision.status)}
          onChange={e => updateStatus(e.target.value)}>
          {processingStates.map(value => <option key={value} disabled={value === complete}>{value}</option>)}
        </select>
      </label>
      {decision.status !== complete && <button className={primary} disabled={saving}
        onClick={() => updateStatus(complete)}>처리 완료</button>}
      <button className={secondary + ' text-rose-700'} disabled={saving} onClick={remove}>삭제</button>
    </div>}
    {decision.reason && <p className="whitespace-pre-line text-sm"><strong>결정 사유</strong><br/>{decision.reason}</p>}
    {decision.execution_plan && <p className="whitespace-pre-line text-sm"><strong>실행 방안 및 조건</strong><br/>{decision.execution_plan}</p>}
    <ErrorBox error={error}/><References context={context}/>
    <div className="flex items-center justify-between gap-2"><h3 className="text-sm font-semibold">후속 조치</h3>
      {canWrite && <button className={secondary} onClick={() => setEditing(0)}>+ 후속 조치</button>}</div>
    {tasks.length ? tasks.map(task => <TaskCard key={task.id} task={task} overdue={overdue}
      edit={canWrite ? () => setEditing(task.id) : null}/>) : <p className="text-sm text-slate-500">표시할 후속 조치가 없습니다.</p>}
    {editing !== null && <FollowUpForm key={editing} decisionId={decision.id}
      task={decision.follow_ups.find(t => t.id === editing)} metrics={context?.strategy?.metrics}
      onCancel={() => setEditing(null)} onSave={task => { saveTask(task); setEditing(null) }}/>}
  </div>
}

function replaceOrAdd(items, item) {
  return items.some(row => row.id === item.id) ? items.map(row => row.id === item.id ? item : row) : [item, ...items]
}

export default function Decisions() {
  const { user } = useAuth()
  const admin = ['OWNER', 'ADMIN'].includes(user?.role)
  const canWrite = admin || user?.role === 'MEMBER'
  const [search, setSearch] = useSearchParams()
  const location = useLocation()
  const companyId = user?.company_id
  const requestedMeetingId = Number(search.get('meeting_id')) || null
  // 회의실에서 전달된 안건, 또는 로컬에 보관된 같은 회의의 안건 초안을 복원한다(AI 재호출 없음).
  const storedAgenda = !location.state?.agendaDraft && requestedMeetingId
    ? loadDraft(companyId, requestedMeetingId) : null
  const agendaDraft = location.state?.agendaDraft
    || (storedAgenda ? decisionDraftFrom(storedAgenda.draft, storedAgenda.links) : null)
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [standaloneEdit, setStandaloneEdit] = useState(null)
  const [decisionFilter, setDecisionFilter] = useState('')
  const [taskFilter, setTaskFilter] = useState('')
  const [sort, setSort] = useState('latest')
  const requested = new URLSearchParams(linkFields.filter(key => search.has(key)).map(key => [key, search.get(key)])).toString()
  useEffect(() => {
    const controller = new AbortController()
    api('/api/decisions', { signal: controller.signal }).then(setData)
      .catch(e => { if (!controller.signal.aborted) setError('의사결정 조회 실패 · ' + e.message) })
    return () => controller.abort()
  }, [])

  // 안건 등록 도중 다른 메뉴로 이동했다 돌아오면 등록 대기 초안의 폼을 다시 연다.
  useEffect(() => {
    if (requested || location.state?.agendaDraft) return
    const [pending] = pendingDrafts(companyId)
    if (!pending) return
    const params = new URLSearchParams({ meeting_id: String(pending.links.meeting_id) })
    if (pending.links.analysis_result_id) params.set('analysis_result_id', String(pending.links.analysis_result_id))
    if (pending.links.strategy_id) params.set('strategy_id', pending.links.strategy_id)
    if (pending.links.simulation_ids?.length === 1) params.set('simulation_id', String(pending.links.simulation_ids[0]))
    setSearch(params, { replace: true })
  }, [])

  const today = koreaToday()
  const overdue = task => task.status !== '완료' && Boolean(task.due_date && task.due_date < today)
  const items = data?.items || []
  const selection = Number(search.get('decision_id')) || null
  const selected = items.find(d => d.id === selection)
  const requestedTab = search.get('tab')
  const tab = Object.hasOwn(decisionTabs, requestedTab) ? requestedTab : selected?.status === complete ? 'completed' : 'all'
  const completedCount = items.filter(d => d.status === complete).length
  const counts = { active: items.length - completedCount, completed: completedCount, all: items.length }
  const standalone = data?.standalone_follow_ups || []
  const tasks = [...items.flatMap(d => d.follow_ups), ...standalone]
  const dueSort = (a, b) => (a.due_date || '9999').localeCompare(b.due_date || '9999')
  const latestSort = (a, b) => (b.created_at || '').localeCompare(a.created_at || '') || b.id - a.id
  const matchTask = task => !taskFilter || (taskFilter === 'overdue' ? overdue(task) : task.status === taskFilter)
  const filtered = items.filter(d => tab === 'all' || (d.status === complete) === (tab === 'completed'))
    .filter(d => d.id === selection || ((!decisionFilter || d.decision === decisionFilter) &&
      (!taskFilter || d.follow_ups.some(matchTask)))).sort(sort === 'due' ? dueSort : latestSort)

  const saveDecision = d => setData(previous => ({ ...previous, items: replaceOrAdd(previous?.items || [], d) }))
  function updateDecision(d) {
    saveDecision(d)
    const nextTab = d.status === complete ? 'completed' : tab === 'completed' ? 'active' : tab
    setSearch({ tab: nextTab, decision_id: String(d.id) }, { replace: true })
    setMessage(d.status === complete ? '의사결정을 처리 완료했습니다.' : '처리 상태를 저장했습니다.')
  }
  function removeDecision(id) {
    setData(previous => ({ ...previous, items: previous.items.filter(d => d.id !== id) }))
    setSearch({ tab }, { replace: true })
    setMessage('의사결정을 목록에서 삭제했습니다.')
  }
  const saveTask = task => {
    setData(previous => task.decision_id == null
      ? { ...previous, standalone_follow_ups: replaceOrAdd(previous.standalone_follow_ups || [], task) }
      : { ...previous, items: previous.items.map(d => d.id === task.decision_id
        ? { ...d, follow_ups: replaceOrAdd(d.follow_ups, task) } : d) })
    setMessage('후속 조치를 저장했습니다.')
  }
  return <main className="space-y-4">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <div><h1 className="text-xl font-bold text-slate-900">의사결정 · 후속 조치</h1><p className="mt-1 text-sm text-slate-500">검토한 근거와 결정 사유를 남기고 실행 과제를 관리하세요.</p></div>
      <div className="flex flex-wrap gap-2">
        {canWrite && data && <button className={secondary} onClick={() => setStandaloneEdit(0)}>+ 후속 조치</button>}
        {admin && data && <button className={primary} onClick={() => setSearch({ create: '1' })}>+ 의사결정 등록</button>}
      </div>
    </header>
    {message && <p role="status" className="text-sm text-emerald-700">{message}</p>}
    <ErrorBox error={error || (data && selection && !selected ? '의사결정 기록을 찾을 수 없습니다.' : '')}/>
    {admin && data && (search.get('create') === '1' || requested) && <DecisionForm key={requested} requested={requested} manual={!requested} draft={agendaDraft}
      existing={items} companyId={companyId}
      onCancel={() => setSearch({})} onSave={(d, tasks = []) => {
        saveDecision(tasks.length ? { ...d, follow_ups: [...tasks, ...(d.follow_ups || [])] } : d)
        setSearch({ tab: 'active', decision_id: String(d.id) }, { replace: true })
        setMessage('의사결정을 저장했습니다.' + (tasks.length ? ` 후속 조치 ${tasks.length}건도 함께 등록했습니다.` : ''))
      }}/>}
    {standaloneEdit !== null && <Card className="p-4"><FollowUpForm key={standaloneEdit} decisionId={null}
      task={standalone.find(task => task.id === standaloneEdit)}
      onCancel={() => setStandaloneEdit(null)} onSave={task => { saveTask(task); setStandaloneEdit(null) }}/></Card>}
    {data ? <>
      <section aria-label="의사결정 요약" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[['전체 의사결정', items.length], ['실행 중인 후속 조치', tasks.filter(t => t.status === '진행 중').length],
          ['완료된 후속 조치', tasks.filter(t => t.status === '완료').length], ['기한 초과', tasks.filter(overdue).length]]
          .map(([label, count]) => <Card key={label} className="p-4"><p className="text-sm text-slate-600">{label}</p>
            <div className={label === '기한 초과' && count ? 'text-2xl font-bold text-rose-700' : 'text-2xl font-bold'}>{count}</div></Card>)}
      </section>
      <nav aria-label="의사결정 목록 탭" className="flex flex-wrap gap-2 border-b border-slate-200">
        {Object.entries(decisionTabs).map(([key, label]) => <button key={key} aria-pressed={tab === key}
          className={`border-b-2 px-3 py-2 text-sm font-medium ${tab === key ? 'border-brand-600 text-brand-700' : 'border-transparent text-slate-600'}`}
          onClick={() => setSearch({ tab: key })}>{label} {counts[key]}</button>)}
      </nav>
      <div className="flex flex-wrap gap-2">
        <select aria-label="결정 내용" className={secondary} value={decisionFilter} onChange={e => setDecisionFilter(e.target.value)}>
          <option value="">전체 결정</option>{Object.entries(options).map(([key,label]) => <option key={key} value={key}>{label}</option>)}</select>
        <select aria-label="후속 조치 상태" className={secondary} value={taskFilter} onChange={e => setTaskFilter(e.target.value)}>
          <option value="">전체 진행 상태</option>{Object.entries(statuses).map(([key,label]) => <option key={key} value={key}>{label}</option>)}
          <option value="overdue">기한 초과</option></select>
        <select aria-label="정렬" className={secondary} value={sort} onChange={e => setSort(e.target.value)}><option value="latest">최신순</option><option value="due">기한순</option></select>
      </div>
      {filtered.length ? filtered.map(d => {
        const decision = options[d.decision]
        const isComplete = d.status === complete
        const due = dueLabel(d.due_date, today, isComplete)
        return <Card key={d.id}>
        <button className="flex w-full flex-wrap items-center gap-x-3 gap-y-2 p-4 text-left" aria-expanded={selection === d.id}
          onClick={() => setSearch(selection === d.id ? { tab } : { tab, decision_id: String(d.id) })}>
          <span className="min-w-0 flex-1 basis-3/4">
            <span className="flex min-w-0 flex-wrap items-center gap-2">
              {decision && <Badge tone={decisionTone[d.decision]}>{decision}</Badge>}
              <Badge tone={isComplete ? 'green' : 'blue'}>{processingState(d.status)}</Badge>
              <strong className="min-w-0 break-words">{titleOf(d)}</strong>
            </span>
            {d.strategy_name && d.strategy_name !== titleOf(d) && <span className="mt-1 block break-words text-xs text-slate-500">{d.strategy_name}</span>}
            <span className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
              <span>{d.assignee || '담당 미지정'}</span>
              <span className={!isComplete && d.due_date && dayOffset(d.due_date, today) < 0 ? 'font-medium text-rose-700' : ''}>{due}</span>
              {d.follow_ups.length > 0 && <span>후속 조치 {d.follow_ups.length}건</span>}
            </span>
            <span className="mt-2 block max-w-lg"><FollowUpProgress tasks={d.follow_ups}/></span>
          </span>
          {d.follow_ups.some(overdue) && !isComplete && <Badge tone="red">기한 초과</Badge>}
          <span className="ml-auto whitespace-nowrap text-xs font-medium text-brand-700">{selection === d.id ? '접기' : '상세 보기'}</span>
        </button>
        {selection === d.id && <DecisionDetail decision={d} tasks={d.follow_ups.filter(matchTask).sort(sort === 'due' ? dueSort : latestSort)}
          {...{ admin, canWrite, overdue, saveTask, removeDecision }} saveDecision={updateDecision}/>}
      </Card>}) : <EmptyState title="조건에 맞는 의사결정이 없습니다"/>}
      {standalone.some(matchTask) && <Card className="p-4"><h2 className="font-semibold">독립 후속 조치</h2>
        {standalone.filter(matchTask).sort(sort === 'due' ? dueSort : latestSort).map(task => <TaskCard key={task.id}
          task={task} overdue={overdue} edit={canWrite ? () => setStandaloneEdit(task.id) : null}/>)}</Card>}
    </> : !error && <Loading/>}
  </main>
}
