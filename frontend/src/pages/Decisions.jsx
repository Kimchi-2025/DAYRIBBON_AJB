import React, { useEffect, useRef, useState } from 'react'
import { useLocation, useSearchParams } from 'react-router-dom'
import { api, fmtDate, fmtNum } from '../api'
import { useAuth } from '../auth'
import { clearDraft, clearFormDraft, decisionDraftFrom, loadDraft, loadFormDraft, pendingDrafts, saveDraft, saveFormDraft } from '../agendaDraft'
import { Badge, Card, EmptyState, ErrorBox, Loading } from '../components/ui'
import { AgendaDraftDoc } from '../components/StrategyMeetingRoom'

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
  const ref = useRef(null)
  // 내용에 맞춰 높이를 늘려 작은 내부 스크롤 대신 페이지 스크롤을 쓴다.
  useEffect(() => {
    const el = ref.current
    if (multiline && el) { el.style.height = 'auto'; el.style.height = el.scrollHeight + 'px' }
  }, [multiline, value])
  const Control = multiline ? 'textarea' : 'input'
  return <label className={multiline ? 'text-sm md:col-span-2' : 'text-sm'}>{label}
    <Control ref={ref} className={field + (multiline ? ' overflow-hidden' : '')}
      name={name} value={value ?? ''} onChange={e => change(name, e.target.value)} {...props}/>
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
    {context.analysis_title && <p className="text-sm font-medium">{context.analysis_title}
      {links.meeting_id && <span className="ml-2 text-xs font-normal text-slate-500">회의 #{links.meeting_id}</span>}
      {links.simulation_id && <span className="ml-2 text-xs font-normal text-slate-500">시뮬레이션 #{links.simulation_id}</span>}
    </p>}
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
  // 회의실 안건은 원본 문서 형태로 보여준다 — 평탄화된 draft 값은 등록용 폼 상태에만 쓴다.
  const agendaDoc = draft ? loadDraft(companyId, draftMeetingId)?.draft || null : null
  const [docEditing, setDocEditing] = useState(false)
  // 수정된 내용(임시저장 복원분 포함)이 있으면 등록 내용과 다른 원본 문서는 보여주지 않는다.
  const docDirty = Boolean(agendaDoc) && ['title', 'reason', 'execution_plan', 'assignee', 'due_date']
    .some(key => (form[key] || '') !== (draft[key] || ''))
  const showDoc = Boolean(agendaDoc) && !docDirty && !docEditing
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
        body: { ...form, title: form.title.trim(),
          // 회의실 안건 초안은 항상 미결정·검토 대기로 등록 — 채택은 등록 후 상세 화면에서 진행한다.
          ...(draft ? { decision: '', status: '검토 대기' } : { status: form.status || '검토 대기' }),
          ...context?.links } })
      // 채택(수용)된 안건의 확인된 실행 사항만 후속 조치로 함께 등록한다.
      const tasks = []
      if (registerActions && form.decision === '수용' && draft?.actions?.length) {
        for (const action of draft.actions.slice(0, 20)) {
          const cand = candidateFrom(action, { assignee: form.assignee, due_date: form.due_date })
          try {
            tasks.push(await api('/api/follow-ups', { method: 'POST', body: {
              decision_id: saved.id, title: cand.title, description: cand.description,
              assignee: cand.assignee, due_date: cand.due_date, status: '등록',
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
      {draft && showDoc ? <>
        <div className="md:col-span-2"><AgendaDraftDoc draft={agendaDoc}/></div>
        <p className="text-sm text-slate-500 md:col-span-2">미결정 · 검토 대기로 등록됩니다 — 등록 후 상세 화면에서 채택 여부를 결정할 수 있습니다.</p>
        <div className="flex gap-2 md:col-span-2">
          <button type="button" className={secondary} onClick={() => setDocEditing(true)}>안건 수정</button>
          <button className={primary} disabled={checking || saving || Boolean(query && !context) || !form.title.trim() || !form.reason.trim()}>안건 등록</button>
        </div>
      </> : <>
        <Input label="결정 제목" name="title" value={form.title} change={change} required maxLength={300}/>
        {draft ? <p className="self-end text-sm text-slate-500 md:col-span-2">미결정 · 검토 대기로 등록됩니다 — 등록 후 상세 화면에서 채택 여부를 결정할 수 있습니다.</p>
          : <>
            <label className="text-sm">최종 결정<select className={field} value={form.decision} onChange={e => change('decision', e.target.value)}>
              <option value="">미결정 · 안건만 등록(검토 대기)</option>
              {Object.entries(options).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
            <label className="text-sm">처리 상태<select className={field} value={form.status} onChange={e => change('status', e.target.value)}>
              {['검토 대기', '검토 중', '진행 중'].map(value => <option key={value}
                disabled={value === '진행 중' && form.decision !== '수용'}>{value}</option>)}</select></label>
          </>}
        <Input label="결정 사유" name="reason" value={form.reason} change={change} multiline rows={2} required/>
        <Input label="실행 방안 및 조건" name="execution_plan" value={form.execution_plan} change={change} multiline rows={3}/>
        <Input label="담당 부서 또는 담당자" name="assignee" value={form.assignee} change={change} maxLength={100}/>
        <Input label="실행 기한" name="due_date" value={form.due_date} change={change} type="date"/>
        {!draft && form.decision === '수용' && draft?.actions?.length > 0 && <label className="flex items-center gap-2 text-sm md:col-span-2">
          <input type="checkbox" checked={registerActions} onChange={e => setRegisterActions(e.target.checked)}/>
          안건의 실행 사항 {draft.actions.length}건을 후속 조치로 함께 등록</label>}
        <div className="flex gap-2">
          {agendaDoc && !docDirty && <button type="button" className={secondary} onClick={() => setDocEditing(false)}>안건 문서 보기</button>}
          <button className={primary} disabled={checking || saving || Boolean(query && !context) || !form.title.trim() || !form.reason.trim()}>{draft ? '안건 등록' : '결정 저장'}</button>
        </div>
      </>}
    </form>
  </Card>
}

function FollowUpForm({ decisionId, task, metrics, onCancel, onSave, onDelete }) {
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
  const coreInputs = [
    ['title', '실행 과제명', { required: true, maxLength: 300 }],
    ['assignee', '담당자', { required: true, maxLength: 100 }],
    ['description', '실행 내용', { multiline: true, rows: 2, required: true }],
    ['due_date', '완료 예정일', { type: 'date', required: true }],
  ]
  const optionalInputs = [
    ['kpi', '관련 KPI', { list: 'decision-kpis', maxLength: 300 }],
    ['target', '목표값', { maxLength: 300 }],
  ]
  const editInputs = [['result', '실행 결과 및 비고', { multiline: true, rows: 2 }]]
  const renderInputs = list => list.map(([name,label,props]) =>
    <Input key={name} label={label} name={name} value={form[name]} change={change} {...props}/>)
  return <form onSubmit={submit} className="grid gap-3 rounded-lg border border-slate-200 p-4 md:grid-cols-2">
    <div className="md:col-span-2"><ErrorBox error={error}/></div>
    {renderInputs(coreInputs)}
    {task ? renderInputs(optionalInputs.concat(editInputs))
      : <details className="md:col-span-2"><summary className="cursor-pointer text-sm text-slate-500">추가 설정 (선택)</summary>
        <div className="mt-2 grid gap-3 md:grid-cols-2">{renderInputs(optionalInputs)}</div></details>}
    <datalist id="decision-kpis">{(metrics || []).map((name, i) => <option key={i} value={name}/>)}</datalist>
    {task && <label className="text-sm">진행 상태<select className={field} value={form.status} onChange={e => change('status', e.target.value)}>
      {Object.entries(statuses).map(([key,label]) => <option key={key} value={key}>{label}</option>)}</select></label>}
    <div className="flex items-end gap-2"><button disabled={saving} className={primary}>저장</button>
      <button type="button" className={secondary} onClick={onCancel}>취소</button>
      {task && onDelete && <button type="button" className={'ml-auto ' + linkStyle + ' text-rose-700'}
        disabled={saving} onClick={onDelete}>삭제</button>}</div>
  </form>
}

// 평탄화된 안건 텍스트의 기존 구분만 사용해 블록으로 나눈다 — 내용·의미는 바꾸지 않는다.
const flatLabels = new Set(['주요 실행 사항', '예상 효과', '전제 조건', '주요 위험'])
const flatDetails = new Set(['전제 조건', '논의 근거', '참조'])
function flatBlocks(text) {
  return (text || '').split('\n\n').map(b => b.trim()).filter(Boolean).map(block => {
    const lines = block.split('\n')
    if (flatLabels.has(lines[0])) return { label: lines[0], items: lines.slice(1) }
    const sep = lines[0].indexOf(' · ')
    if (sep > 0 && lines.length === 1) return { label: lines[0].slice(0, sep), text: lines[0].slice(sep + 3) }
    return { label: '', text: block }
  })
}
function FlatText({ text }) {
  const blocks = flatBlocks(text)
  const detail = blocks.filter(b => flatDetails.has(b.label))
  const main = blocks.filter(b => !flatDetails.has(b.label))
  const line = (s, j) => {
    const m = s.match(/^([\s\S]*?)(\S+)\s*(?:→|->|⇒)\s*(\S+)([\s\S]*)$/)
    return <li key={j}>{m ? <>{m[1]}<strong>{m[2]}</strong> → <strong className="text-brand-700">{m[3]}</strong>{m[4]}</> : s}</li>
  }
  const render = (b, i) => <div key={i} className="space-y-1">
    {b.label && <p className="text-xs font-semibold text-slate-500">{b.label}</p>}
    {b.items ? <ul className="list-disc space-y-0.5 pl-5 text-sm">{b.items.map(line)}</ul>
      : <p className="whitespace-pre-line text-sm">{b.text}</p>}
  </div>
  return <>
    {main.map(render)}
    {detail.length > 0 && <details className="rounded-lg border border-slate-200 px-3 py-2">
      <summary className="cursor-pointer text-xs font-medium text-slate-500">전제 조건 및 세부 근거</summary>
      <div className="mt-2 space-y-2">{detail.map(render)}</div></details>}
  </>
}

// 안건 실행 사항 → 후속 조치 후보. 구조화 객체는 항목별 필드를 그대로 쓰고,
// 기존 문자열 초안은 확인 가능한 '담당:'·'기한:' 행만 가볍게 읽어 미리 채운다.
function candidateFrom(action, decision) {
  if (action && typeof action === 'object') {
    // 구조화 초안: 대화에서 명시되지 않은 값은 비워 두고 사용자 확인을 요구한다.
    return { title: (action.title || '').slice(0, 300), description: action.description || '',
      assignee: action.assignee || '', due_date: action.due_date || '' }
  }
  const text = String(action || '')
  const lines = text.split('\n').map(l => l.trim()).filter(Boolean)
  let assignee = '', due = ''
  const desc = []
  for (const line of lines.slice(1)) {
    const who = line.match(/^[-·•\s]*(?:담당 부서|담당자|담당)\s*[:：]\s*(.+)$/)
    const when = line.match(/^[-·•\s]*(?:완료 예정일?|실행 기한|기한|마감)\s*[:：]\s*(.+)$/)
    if (who) { assignee = who[1].trim(); continue }
    if (when) {
      const iso = when[1].match(/\d{4}[-./]\d{1,2}[-./]\d{1,2}/)
      if (iso) { due = iso[0].replace(/[./]/g, '-'); continue }
    }
    desc.push(line.replace(/^[-·•\s]*(?:실행 내용|실행|내용)\s*[:：]\s*/, ''))
  }
  const title = ((lines[0] || '').replace(/^\s*(?:\d+[.)]|[-·•])\s*/, '').trim() || text).slice(0, 300)
  // 기존 문자열 초안은 항목별 근거가 없으면 안건 전체 담당·기한을 대체로 채운다.
  return { title, description: desc.join('\n') || text,
    assignee: assignee || decision.assignee || '', due_date: due || decision.due_date || '' }
}

// 안건의 주요 실행 사항을 후속 조치 후보로 제안한다 — 확인·수정 후 사용자가 등록을 확정한다.
function FollowUpCandidates({ decision, actions, metrics, onCancel, onManual, onSaved }) {
  const [existing, setExisting] = useState(() =>
    new Set((decision.follow_ups || []).map(t => (t.title || '').trim())))
  const [items, setItems] = useState(() => actions.slice(0, 20).map(action => {
    const cand = candidateFrom(action, decision)
    return { ...cand, kpi: '', target: '', checked: !existing.has(cand.title.trim()), done: existing.has(cand.title.trim()) }
  }))
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const setItem = (i, key, value) => setItems(prev => prev.map((it, j) => j === i ? { ...it, [key]: value } : it))
  const dup = it => !it.done && existing.has(it.title.trim())
  const selected = items.filter(it => it.checked && !it.done)
  const invalid = selected.filter(it => dup(it)
    || !it.title.trim() || !it.assignee.trim() || !it.description.trim() || !it.due_date)
  async function register() {
    if (saving || !selected.length) return
    setSaving(true); setError('')
    let ok = 0, failed = 0, lastError = ''
    const doneTitles = []
    for (const it of selected) {
      try {
        onSaved(await api('/api/follow-ups', { method: 'POST', body: { decision_id: decision.id,
          title: it.title.trim(), description: it.description, assignee: it.assignee,
          due_date: it.due_date, status: '등록', result: '', kpi: it.kpi || '', target: it.target || '' } }))
        ok++; doneTitles.push(it.title.trim())
      } catch (e) { failed++; lastError = e.message }
    }
    if (doneTitles.length) {
      setExisting(prev => new Set([...prev, ...doneTitles]))
      setItems(prev => prev.map(it => doneTitles.includes(it.title.trim())
        ? { ...it, done: true, checked: false } : it))
    }
    setSaving(false)
    if (failed) { setError(`${ok}건 등록, ${failed}건 실패 — 실패한 항목은 확인 후 다시 등록할 수 있습니다. (${lastError})`) }
    else onCancel()
  }
  return <div className="space-y-3 rounded-lg border border-slate-200 p-4">
    <div className="flex items-center justify-between gap-2">
      <h4 className="text-sm font-semibold">안건의 주요 실행 사항에서 후속 조치 선택</h4>
      <button type="button" className={linkStyle} onClick={onManual}>직접 작성</button>
    </div>
    <ErrorBox error={error}/>
    {items.map((it, i) => <div key={i} className="space-y-2 rounded-lg border border-slate-100 p-3">
      <label className="flex items-start gap-2 text-sm">
        <input type="checkbox" className="mt-1" checked={it.checked} disabled={it.done}
          onChange={e => setItem(i, 'checked', e.target.checked)}/>
        <span className="flex-1">
          {it.done && <Badge tone="slate">이미 등록됨</Badge>}
          {dup(it) && <Badge tone="amber">기존 후속 조치와 동일한 과제명</Badge>}
          <Input label="실행 과제명" name={'cand-title-' + i} value={it.title} change={(_, v) => setItem(i, 'title', v)} required maxLength={300}/>
        </span>
      </label>
      {it.checked && !it.done && <div className="grid gap-2 md:grid-cols-2">
        <Input label="담당자" name={'cand-assignee-' + i} value={it.assignee} change={(_, v) => setItem(i, 'assignee', v)} required maxLength={100}/>
        <Input label="완료 예정일" name={'cand-due-' + i} value={it.due_date} change={(_, v) => setItem(i, 'due_date', v)} required type="date"/>
        <Input label="실행 내용" name={'cand-desc-' + i} value={it.description} change={(_, v) => setItem(i, 'description', v)} required multiline rows={2}/>
        <details className="md:col-span-2"><summary className="cursor-pointer text-xs text-slate-500">추가 설정 (관련 KPI·목표값)</summary>
          <div className="mt-2 grid gap-2 md:grid-cols-2">
            <Input label="관련 KPI" name={'cand-kpi-' + i} value={it.kpi} change={(_, v) => setItem(i, 'kpi', v)} list="decision-kpis" maxLength={300}/>
            <Input label="목표값" name={'cand-target-' + i} value={it.target} change={(_, v) => setItem(i, 'target', v)} maxLength={300}/>
          </div></details>
      </div>}
    </div>)}
    <datalist id="decision-kpis">{(metrics || []).map((name, i) => <option key={i} value={name}/>)}</datalist>
    {invalid.length > 0 && <p className="text-xs text-slate-500">선택한 항목의 과제명·담당자·실행 내용·완료 예정일을 모두 입력하세요. 기존 후속 조치와 같은 과제명은 등록할 수 없습니다.</p>}
    <div className="flex gap-2">
      <button className={primary} disabled={saving || !selected.length || invalid.length > 0}
        onClick={register}>선택 {selected.length}건 등록</button>
      <button type="button" className={secondary} onClick={onCancel}>취소</button>
    </div>
  </div>
}

function TaskCard({ task, overdue, onOpen }) {
  // 과제명과 내용이 같은 기존 데이터는 한 번만 표시한다.
  const sameText = (task.description || '').trim() === (task.title || '').trim()
  const badges = <>
    <Badge tone={task.status === '완료' ? 'green' : task.status === '진행 중' ? 'blue' : 'slate'}>{statuses[task.status]}</Badge>
    {overdue(task) && <Badge tone="red">기한 초과</Badge>}
  </>
  // 관리 모드: 항목 전체가 수정 화면으로 가는 클릭 가능한 행이다.
  if (onOpen) return <button type="button" onClick={onOpen}
    className="flex w-full flex-wrap items-center gap-2 border-b border-slate-100 py-3 text-left last:border-b-0 hover:bg-slate-50">
    <strong className="min-w-0 flex-1 break-words text-sm">{task.title}</strong>
    {badges}
    <span className="text-xs text-slate-500">{task.assignee || '담당 미지정'} · {task.due_date || '기한 미지정'}</span>
    <span className="text-slate-300" aria-hidden="true">›</span>
  </button>
  return <article className="space-y-1 border-b border-slate-100 py-3 last:border-b-0">
    <div className="flex flex-wrap items-center gap-2"><strong className="text-sm">{task.title}</strong>{badges}</div>
    <p className="text-xs text-slate-500">{task.assignee || '담당 미지정'} · {task.due_date || '기한 미지정'}</p>
    {task.description && !sameText && <p className="whitespace-pre-line text-sm">{task.description}</p>}
    {(task.kpi || task.target) && <p className="text-sm text-slate-600">{[task.kpi, task.target && '목표 ' + task.target].filter(Boolean).join(' · ')}</p>}
    {task.result && <p className="whitespace-pre-line text-sm text-slate-600">결과 및 비고 · {task.result}</p>}
  </article>
}

function DecisionDetail({ decision, tasks, admin, canWrite, overdue, saveTask, saveDecision, removeDecision, deleteTask }) {
  const { user } = useAuth()
  const [context, setContext] = useState(null)
  const [error, setError] = useState('')
  const [editing, setEditing] = useState(null)
  const [showCandidates, setShowCandidates] = useState(false)
  const [managing, setManaging] = useState(false)
  const [saving, setSaving] = useState(false)
  useEffect(() => {
    const query = new URLSearchParams(savedInputs(decision)).toString()
    if (!query) return
    const controller = new AbortController()
    api('/api/decisions/context?' + query, { signal: controller.signal }).then(setContext)
      .catch(e => { if (!controller.signal.aborted) setError(e.message) })
    return () => controller.abort()
  }, [decision.id])
  async function patchDecision(body) {
    if (saving) return
    const remaining = decision.follow_ups.filter(task => task.status !== '완료').length
    const confirmIncomplete = body.status === complete && remaining > 0
    if (confirmIncomplete && !window.confirm(`미완료 후속 조치가 ${remaining}건 남아 있습니다. 의사결정을 처리 완료할까요?`)) return
    if (body.status === complete && !decision.follow_ups.length
        && !window.confirm('등록된 후속 조치가 없습니다. 후속 조치 없이 이 안건을 종결할까요?')) return
    setSaving(true)
    setError('')
    try {
      const path = '/api/decisions/' + decision.id
      const saved = await api(path, { method: 'PATCH', body: { ...body, confirm_incomplete: confirmIncomplete } })
        .catch(e => {
          if (e.detail?.code !== 'incomplete_follow_ups' || confirmIncomplete) throw e
          return window.confirm(e.message + ' 의사결정을 처리 완료할까요?')
            ? api(path, { method: 'PATCH', body: { ...body, confirm_incomplete: true } }) : null
        })
      if (saved) saveDecision(saved)
    } catch (e) { setError(e.message) } finally { setSaving(false) }
  }
  // 사용자 행동 → decision/status 일관 전환(단일 PATCH — 중간 모순 상태 방지).
  const transitions = {
    adopt: () => window.confirm('이 안건을 채택할까요? 채택 후 실행 관리로 진행합니다.')
      && patchDecision({ decision: '수용', status: '진행 중' }),
    hold: () => patchDecision({ decision: '보류', status: '검토 대기' }),
    reject: () => patchDecision({ decision: '미수용', status: '처리 완료' }),
    review: () => patchDecision({ decision: '', status: '검토 중' }),
    reviewing: () => patchDecision({ status: '검토 중' }),
    resume: () => patchDecision({ decision: decision.decision || '',
      status: decision.decision === '수용' ? '진행 중' : '검토 중' }),
    complete: () => patchDecision({ status: complete }),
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
  const isComplete = decision.status === complete
  const adopted = decision.decision === '수용' && !isComplete
  const [serverActions, setServerActions] = useState(null)
  // 회의실 안건 초안의 주요 실행 사항을 후속 조치 후보로 쓴다(AI 재호출 없음).
  // 이 브라우저에 초안이 없으면 회의에 저장된 서버 초안으로 대체한다.
  const localActions = decision.meeting_id
    ? loadDraft(user?.company_id, decision.meeting_id)?.draft?.actions || [] : []
  useEffect(() => {
    if (!decision.meeting_id || localActions.length) return
    const controller = new AbortController()
    api('/api/strategy-meetings/' + decision.meeting_id, { signal: controller.signal })
      .then(m => setServerActions(m?.agenda_draft?.draft?.actions || []))
      .catch(() => setServerActions([]))
    return () => controller.abort()
  }, [decision.meeting_id])
  const agendaActions = localActions.length ? localActions : (serverActions || [])
  function openFollowUp() {
    if (agendaActions.length) { setShowCandidates(true); setEditing(null) }
    else { setEditing(0); setShowCandidates(false) }
  }
  const outline = 'rounded-lg border border-brand-600 px-3 py-2 text-sm font-semibold text-brand-700 hover:bg-brand-50'
  const canManage = canWrite && !isComplete
  const manageMode = managing && canManage
  const openManage = () => { setManaging(true); setShowCandidates(false); setEditing(null) }
  const closeManage = () => { setManaging(false); setShowCandidates(false); setEditing(null) }
  // 후속 조치 진입 버튼 — 과제가 없으면 바로 등록, 있으면 관리 영역(수정·삭제·추가)을 연다.
  const followUpButton = canManage && (tasks.length
    ? <button className={primary} onClick={openManage}>후속 조치 관리</button>
    : <button className={primary} onClick={openFollowUp}>+ 후속 조치</button>)
  const detailBlocks = <>
    {decision.reason && <div className="space-y-2"><strong className="text-sm">결정 사유</strong><FlatText text={decision.reason}/></div>}
    {decision.execution_plan && <div className="space-y-2"><strong className="text-sm">실행 방안 및 조건</strong><FlatText text={decision.execution_plan}/></div>}
  </>
  return <div className="space-y-4 border-t border-slate-100 px-4 pb-4 pt-3">
    {admin && !managing && <div className="flex flex-wrap items-center gap-2">
      {!decision.decision ? <>
        <button className={primary} disabled={saving} onClick={transitions.adopt}>전략 채택</button>
        <button className={secondary} disabled={saving} onClick={transitions.hold}>보류</button>
        <button className={secondary + ' text-rose-700'} disabled={saving} onClick={transitions.reject}>기각</button>
      </> : adopted ? <>
        {followUpButton}
        <button className={secondary} disabled={saving} onClick={transitions.complete}>처리 완료</button>
        <button className={linkStyle} disabled={saving} onClick={transitions.review}>결정 변경</button>
      </> : ['보류', '미수용'].includes(decision.decision) && !isComplete
        ? <button className={outline} disabled={saving} onClick={transitions.review}>안건 재검토</button>
        : <button className={outline} disabled={saving} onClick={transitions.resume}>실행 재개</button>}
      <button className={'ml-auto ' + linkStyle + ' text-rose-700'} disabled={saving} onClick={remove}>삭제</button>
    </div>}
    <div className={manageMode
      ? 'space-y-3 rounded-lg border border-brand-200 bg-brand-50/40 p-4' : 'space-y-2'}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{manageMode ? '후속 조치 관리' : '후속 조치'}</h3>
        {manageMode
          ? <div className="flex items-center gap-3"><FollowUpProgress tasks={decision.follow_ups}/>
              <button className={linkStyle} onClick={closeManage}>닫기</button></div>
          : canManage && !(adopted && admin) && <div className="flex gap-2">
            {tasks.length
              ? <button className={secondary} onClick={openManage}>후속 조치 관리</button>
              : <button className={secondary} onClick={openFollowUp}>+ 후속 조치</button>}
          </div>}
      </div>
      {manageMode && <p className="text-xs text-slate-500">변경할 후속 조치를 선택하세요.</p>}
      {adopted && !manageMode && <p className="text-xs text-slate-500">필요한 후속 조치를 등록하고 실행 상황을 관리하세요.</p>}
      {tasks.length ? tasks.map(task => <TaskCard key={task.id} task={task} overdue={overdue}
        onOpen={manageMode ? () => setEditing(task.id) : null}/>)
        : <p className="text-sm text-slate-500">표시할 후속 조치가 없습니다.</p>}
      {manageMode && !showCandidates && editing === null
        && <button className={linkStyle} onClick={openFollowUp}>+ 후속 조치 추가</button>}
      {showCandidates && <FollowUpCandidates decision={decision} actions={agendaActions}
        metrics={context?.strategy?.metrics}
        onCancel={() => setShowCandidates(false)} onManual={() => { setShowCandidates(false); setEditing(0) }}
        onSaved={saveTask}/>}
      {editing !== null && <FollowUpForm key={editing} decisionId={decision.id}
        task={decision.follow_ups.find(t => t.id === editing)} metrics={context?.strategy?.metrics}
        onCancel={() => setEditing(null)} onSave={task => { saveTask(task); setEditing(null) }}
        onDelete={async () => { if (await deleteTask(decision.follow_ups.find(t => t.id === editing))) setEditing(null) }}/>}
    </div>
    {manageMode && (decision.reason || decision.execution_plan)
      ? <details className="rounded-lg border border-slate-200 px-3 py-2">
        <summary className="cursor-pointer text-xs font-medium text-slate-500">안건 상세 내용</summary>
        <div className="mt-3 space-y-3">{detailBlocks}</div></details>
      : detailBlocks}
    <ErrorBox error={error}/><References context={context}/>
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
  const registerMenuRef = useRef(null)
  // 다른 영역을 클릭하면 '직접 등록' 드롭다운을 닫는다.
  useEffect(() => {
    const close = e => { const el = registerMenuRef.current
      if (el?.open && !el.contains(e.target)) el.open = false }
    document.addEventListener('click', close)
    return () => document.removeEventListener('click', close)
  }, [])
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
  async function deleteTask(task) {
    if (!task || !window.confirm(`‘${task.title}’ 후속 조치를 삭제할까요?`)) return false
    try {
      await api('/api/follow-ups/' + task.id, { method: 'DELETE' })
      setData(previous => task.decision_id == null
        ? { ...previous, standalone_follow_ups: previous.standalone_follow_ups.filter(t => t.id !== task.id) }
        : { ...previous, items: previous.items.map(d => d.id === task.decision_id
          ? { ...d, follow_ups: d.follow_ups.filter(t => t.id !== task.id) } : d) })
      setMessage('후속 조치를 삭제했습니다.')
      return true
    } catch (e) { setError(e.message); return false }
  }
  return <main className="space-y-4">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <div><h1 className="text-xl font-bold text-slate-900">의사결정 · 후속 조치</h1><p className="mt-1 text-sm text-slate-500">검토한 근거와 결정 사유를 남기고 실행 과제를 관리하세요.</p></div>
      {canWrite && data && <details ref={registerMenuRef} className="relative">
        <summary className={primary + ' list-none cursor-pointer'}>직접 등록 <span aria-hidden="true">▾</span></summary>
        <div className="absolute right-0 z-10 mt-1 w-72 rounded-lg border border-slate-200 bg-white p-1 shadow-md">
          {admin && <button type="button" className="block w-full rounded px-3 py-2 text-left hover:bg-slate-50"
            onClick={e => { e.target.closest('details').open = false; setSearch({ create: '1' }) }}>
            <span className="block text-sm font-medium">새 안건 등록</span>
            <span className="block text-xs text-slate-500">AI 전략 회의 없이 직접 의사결정 안건 작성</span></button>}
          <button type="button" className="block w-full rounded px-3 py-2 text-left hover:bg-slate-50"
            onClick={e => { e.target.closest('details').open = false; setStandaloneEdit(0) }}>
            <span className="block text-sm font-medium">독립 후속 조치</span>
            <span className="block text-xs text-slate-500">특정 안건과 관계없는 실행 과제 등록</span></button>
        </div>
      </details>}
    </header>
    {message && <p role="status" className="text-sm text-emerald-700">{message}</p>}
    <ErrorBox error={error || (data && selection && !selected ? '의사결정 기록을 찾을 수 없습니다.' : '')}/>
    {admin && data && (search.get('create') === '1' || requested) && <DecisionForm key={requested} requested={requested} manual={!requested} draft={agendaDraft}
      existing={items} companyId={companyId}
      onCancel={() => setSearch({})} onSave={(d, tasks = []) => {
        saveDecision(tasks.length ? { ...d, follow_ups: [...tasks, ...(d.follow_ups || [])] } : d)
        setSearch({ tab: 'active', decision_id: String(d.id) }, { replace: true })
        setMessage((agendaDraft
          ? '안건이 정상적으로 등록되었습니다. 안건 내용을 검토하고 최종 결정을 내려주세요.'
          : '의사결정을 저장했습니다.')
          + (tasks.length ? ` 후속 조치 ${tasks.length}건도 함께 등록했습니다.` : ''))
      }}/>}
    {standaloneEdit !== null && <Card className="p-4"><FollowUpForm key={standaloneEdit} decisionId={null}
      task={standalone.find(task => task.id === standaloneEdit)}
      onCancel={() => setStandaloneEdit(null)} onSave={task => { saveTask(task); setStandaloneEdit(null) }}
      onDelete={standaloneEdit ? async () => {
        if (await deleteTask(standalone.find(t => t.id === standaloneEdit))) setStandaloneEdit(null) } : null}/></Card>}
    {data ? <>
      <section aria-label="의사결정 요약" className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {[['전체 의사결정', items.length], ['전체 후속 조치', tasks.length],
          ['예정 후속 조치', tasks.filter(t => t.status === '등록').length],
          ['진행 중 후속 조치', tasks.filter(t => t.status === '진행 중').length],
          ['완료된 후속 조치', tasks.filter(t => t.status === '완료').length],
          ['기한 초과 후속 조치', tasks.filter(overdue).length]]
          .map(([label, count]) => <Card key={label} className="p-3"><p className="text-xs text-slate-600">{label}</p>
            <div className={label.startsWith('기한 초과') && count ? 'text-xl font-bold text-rose-700' : 'text-xl font-bold'}>{count}</div></Card>)}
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
        {selection === d.id && <DecisionDetail decision={d} tasks={d.follow_ups.filter(matchTask)
          .sort(sort === 'due' ? dueSort : (a, b) => a.id - b.id)}
          {...{ admin, canWrite, overdue, saveTask, removeDecision, deleteTask }} saveDecision={updateDecision}/>}
      </Card>}) : <EmptyState title="조건에 맞는 의사결정이 없습니다"/>}
      {standalone.some(matchTask) && <Card className="p-4"><h2 className="font-semibold">독립 후속 조치</h2>
        {standalone.filter(matchTask).sort(sort === 'due' ? dueSort : latestSort).map(task => <TaskCard key={task.id}
          task={task} overdue={overdue} onOpen={canWrite ? () => setStandaloneEdit(task.id) : null}/>)}</Card>}
    </> : !error && <Loading/>}
  </main>
}
