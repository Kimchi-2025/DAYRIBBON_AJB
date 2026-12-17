import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api, fmtAmount, fmtDate, fmtNum, fmtPair } from '../api'
import { useAuth } from '../auth'
import { actionText, clearDraft, decisionDraftFrom, loadDraft, saveDraft } from '../agendaDraft'
import { Card, ErrorBox, Loading } from './ui'
import './StrategyMeetingRoom.css'

const BASE = '/api/strategy-meetings'
const questionsPath = id => BASE + '/analyses/' + id + '/questions'
const paths = {
  advisor: 'M3 5h18v12H9l-6 4V5Zm4 8 4-4 3 2 3-3',
  plus: 'M12 5v14M5 12h14',
  arrow: 'M5 12h14m-6-6 6 6-6 6',
  send: 'M12 19V5m-6 6 6-6 6 6',
  history: 'M3 11a9 9 0 1 1 2 7m-2-12v5h5m4-4v5l3 2',
  copy: 'M9 9h11v11H9zM15 5V4H4v11h1',
}
function Icon({ name }) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]}/></svg>
}

const priority = value => String(value).replace(/\b(high|medium|low|critical)\b/gi,
  word => ({ high: '높음', medium: '보통', low: '낮음', critical: '긴급' })[word.toLowerCase()])
const period = value => {
  if (typeof value === 'string') return value.slice(0, 7)
  const from = value?.from?.slice(0, 7)
  const to = value?.to?.slice(0, 7)
  return from && to && from !== to ? [from, to].join(' ~ ') : from || to || '미저장'
}

function analysisItems(analysis) {
  return [...(analysis?.key_issues || []), ...(analysis?.strategies || []),
    ...(analysis?.executive_summary?.key_kpis || []), ...(analysis?.outlook || [])]
}

function evidenceIndex(analysis) {
  const index = new Map()
  for (const item of analysisItems(analysis)) {
    for (const id of item.evidence_ids || []) {
      if (!index.has(id) && (item.title || item.name)) index.set(id, item.title || item.name)
    }
  }
  return index
}

function Markdown({ source, evidence }) {
  const cited = new Map()
  const ids = [...evidence.keys()].sort((a, b) => b.length - a.length)
  const pattern = ids.length ? new RegExp('(?<![\\w:-])('
    + ids.map(id => id.replace(/[.*+?^{}()|[\]\\$]/g, '\\$&')).join('|') + ')(?![\\w:-])', 'g') : null
  const withEvidence = value => (pattern ? value.split(pattern) : [value]).map((part, i) => {
    if (!evidence.has(part)) return part
    if (!cited.has(part)) cited.set(part, cited.size + 1)
    return <sup key={i} title={part} className="strategy-room__citation">[{cited.get(part)}]</sup>
  })
  const inline = value => value.split(/(\*\*[^*]+\*\*|\x60[^\x60]+\x60|\[[^\]]+\]\(https?:\/\/[^\s)]+\))/g).map((part, i) => {
    if (/^\*\*[^*]+\*\*$/.test(part)) return <strong key={i}>{withEvidence(part.slice(2, -2))}</strong>
    if (/^\x60[^\x60]+\x60$/.test(part)) return <code key={i}>{withEvidence(part.slice(1, -1))}</code>
    const link = part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/)
    return link ? <a key={i} href={link[2]} target="_blank" rel="noopener noreferrer">{link[1]}</a>
      : <span key={i}>{withEvidence(part)}</span>
  })
  const lines = source.split(/\r?\n/)
  const heading = /^#{1,6}\s+(.+)/
  const bullet = /^\s*[-*+]\s+/
  const numbered = /^\s*(\d+)[.)]\s+/
  const fence = /^\s*\x60{3}/
  const cells = line => line.trim().replace(/^\||\|$/g, '').split('|').map(cell => cell.trim())
  const tableAt = i => lines[i]?.includes('|') && lines[i + 1]?.includes('|')
    && cells(lines[i + 1]).every(cell => /^:?-{3,}:?$/.test(cell))
  const blocks = []
  for (let i = 0; i < lines.length;) {
    const line = lines[i]
    const key = i++
    if (!line.trim()) continue
    if (fence.test(line)) {
      const code = []
      while (i < lines.length && !fence.test(lines[i])) code.push(lines[i++])
      if (i < lines.length) i++
      blocks.push(<pre key={key}><code>{code.join('\n')}</code></pre>)
    } else if (tableAt(key)) {
      i++
      const rows = []
      while (i < lines.length && lines[i].trim() && lines[i].includes('|')) rows.push(cells(lines[i++]))
      blocks.push(<div key={key} className="strategy-room__table"><table>
        <thead><tr>{cells(line).map((cell, column) => <th key={column} scope="col">{inline(cell)}</th>)}</tr></thead>
        <tbody>{rows.map((row, r) => <tr key={r}>{row.map((cell, c) => <td key={c}>{inline(cell)}</td>)}</tr>)}</tbody>
      </table></div>)
    } else if (heading.test(line)) {
      const Tag = line.startsWith('###') ? 'h5' : 'h4'
      blocks.push(<Tag key={key}>{inline(line.match(heading)[1])}</Tag>)
    } else if (bullet.test(line) || numbered.test(line)) {
      const ordered = numbered.test(line)
      const marker = ordered ? numbered : bullet
      const Tag = ordered ? 'ol' : 'ul'
      const items = [line.replace(marker, '')]
      while (i < lines.length && marker.test(lines[i])) items.push(lines[i++].replace(marker, ''))
      blocks.push(<Tag key={key} start={ordered ? Number(line.match(numbered)[1]) : undefined}>{items.map((item, j) => <li key={j}>{inline(item)}</li>)}</Tag>)
    } else {
      const paragraph = [line]
      while (i < lines.length && lines[i].trim() && !heading.test(lines[i]) && !bullet.test(lines[i])
        && !numbered.test(lines[i]) && !fence.test(lines[i]) && !tableAt(i)) paragraph.push(lines[i++])
      blocks.push(<p key={key}>{inline(paragraph.join('\n'))}</p>)
    }
  }
  return <div className="strategy-room__markdown">
    {blocks}
    {cited.size > 0 && <details className="strategy-room__evidence">
      <summary>연결된 분석 근거 {cited.size}건</summary>
      {[...cited].map(([id, number]) => <div key={id}><strong>[{number}] {evidence.get(id)}</strong><code>{id}</code></div>)}
    </details>}
  </div>
}

function Answer({ content, evidence }) {
  const [copyStatus, setCopyStatus] = useState('')
  async function copy() {
    try {
      await navigator.clipboard.writeText(content)
      setCopyStatus('복사 완료')
    } catch {
      setCopyStatus('텍스트를 선택해 복사해주세요.')
    }
  }
  return <>
    <Markdown source={content} evidence={evidence}/>
    <div className="strategy-room__copy">
      <button type="button" onClick={copy}><Icon name="copy"/> 답변 복사</button>
      <span role="status">{copyStatus}</span>
    </div>
  </>
}

function AttachedSimulation({ item, meetingId, selected, onSelect }) {
  const [title, key, label] = ({
    cash: ['자금 및 투자', 'minimum', '최저 현금'],
    inventory: ['재고 및 공급망', 'maximum_shortage', '최대 부족량'],
    external: ['외부환경 위험', 'net', '순 손익 영향'],
  })[item.kind] || ['위험 시뮬레이션', 'net', '영향']
  const format = v => v == null ? '자료 없음' : item.unit === 'KRW' ? fmtAmount(v) : fmtNum(v, 2) + ' ' + (item.unit || '')
  const delta = item.deltas?.[key]
  const improved = key === 'maximum_shortage' ? delta < 0 : delta > 0
  const changed = item.changed || {}
  // 변경 전후는 같은 단위·정밀도로 비교한다(결과 카드와 동일 포맷).
  const pair = item.unit === 'KRW' && typeof item.baseline?.[key] === 'number' && typeof changed[key] === 'number'
    ? fmtPair(item.baseline[key], changed[key]) : null
  const risk = item.kind === 'inventory' && typeof changed.below_safety === 'boolean'
    ? changed.below_safety ? '안전재고 미달 전망' : '안전재고 기준 충족'
    : item.kind === 'cash' && changed.required_liquidity > 0
      ? '추가 필요 유동성 ' + format(changed.required_liquidity)
      : item.kind === 'external' && changed.net < 0 ? '순손실 영향이 남아 있습니다.' : null
  const changes = (item.changes || []).map(change => [change.label, change.reference,
    change.after?.length ? change.after.map(row => [format(row.quantity ?? row.amount), row.date].join(' · ')).join(', ')
      : change.mode === 'hold' ? '보류' : null].filter(Boolean).join(' · '))
  const shocks = [['fx_change_pct', '환율', '%'], ['rate_change_pct', '금리', '%p'],
    ['material_change_pct', '원자재', '%'], ['revenue_change_pct', '매출', '%']]
  if (item.kind === 'external') {
    for (const [name, label, unit] of shocks) {
      if (item.conditions?.[name]) changes.push(label + ' ' + item.conditions[name] + unit)
    }
  }
  return <section className="strategy-room__simulations" aria-label="첨부된 시뮬레이션" data-event={'simulation-' + item.simulation_id}>
    <article>
      <strong>{title}{item.target ? ' · ' + item.target : ''} · 시뮬레이션 #{item.simulation_id}</strong>
      <p>기준일 {item.as_of || '미기록'}{item.end ? ' · 전망 종료 ' + item.end : item.months ? ' · ' + item.months + '개월' : ''}
        {' · '}{item.generated_data === true ? '시연 데이터 포함' : item.generated_data === false ? '시연 데이터 미포함' : '시연 여부 미확인'}</p>
      {!item.attached_at && <p>첨부 시각 미기록</p>}
      {changes.length > 0 && <p>{changes.join(' / ')}</p>}
      <p>{label} · {pair ? pair.text : '기준 ' + format(item.baseline?.[key]) + ' → 변경 ' + format(changed[key])}
        {delta != null && (delta === 0 ? ' · 변동 없음'
          : <> · <span data-tone={improved ? 'improve' : 'worse'}>{(improved ? '개선 ' : '악화 ') + (pair ? pair.fmt : format)(Math.abs(delta))}</span></>)}</p>
      {risk && <p><strong>{risk}</strong>{changed.first_shortage ? ' · 최초 부족 ' + changed.first_shortage : ''}</p>}
      <Link className="strategy-room__text-button" to={'/app/simulation?simulation_id=' + item.simulation_id
        + (meetingId ? '&meeting_id=' + meetingId : '')}>상세 결과 보기</Link>
      {onSelect && <button type="button" className="strategy-room__text-button ml-3" aria-pressed={selected}
        onClick={onSelect}>{selected ? '질문 참조 해제' : '다음 질문에 참조'}</button>}
    </article>
  </section>
}

function eventTime(value) {
  const match = typeof value === 'string' && value.match(
    /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})?$/)
  if (!match) return null
  const [, date, time, fraction = '', zone = 'Z'] = match
  const milliseconds = Date.parse(date + 'T' + time + zone)
  return Number.isFinite(milliseconds) ? [milliseconds, Number(fraction.slice(0, 6).padEnd(6, '0'))] : null
}

function conversationEvents(messages, simulations) {
  const events = [...messages.map(item => ({ item, key: 'message-' + item.id, time: item.created_at, id: item.id })),
    ...simulations.map(item => ({ item, key: 'simulation-' + item.simulation_id, time: item.attached_at, id: item.simulation_id, attachment: true }))]
  for (const event of events) event.instant = eventTime(event.time)
  // 시각이 없는 기록에는 순서를 추정하지 않고 날짜가 있는 대화 뒤에 표시한다.
  const timed = events.filter(event => event.instant).sort((a, b) => a.instant[0] - b.instant[0] ||
    a.instant[1] - b.instant[1] ||
    Number(a.attachment || false) - Number(b.attachment || false) || a.id - b.id)
  return [...timed, ...events.filter(event => !event.instant)]
}

function savedScroll(id, position) {
  try {
    const key = 'strategy-room:scroll:' + id
    if (position === undefined) return Number(sessionStorage.getItem(key) || 0)
    sessionStorage.setItem(key, String(position))
  } catch { /* 저장소를 사용할 수 없어도 대화는 표시한다. */ }
}

// 메뉴 이동·시뮬레이션 상세 조회 후 돌아와도 회의 선택·작성 중 질문을 복원한다(세션 범위).
const lastMeetingKey = scope => 'strategy-room:last-meeting:' + scope
const questionKey = (scope, meeting) => 'strategy-room:question:' + scope + ':' + (meeting || 'new')
function sessionGet(key) { try { return sessionStorage.getItem(key) } catch { return null } }
function sessionSet(key, value) {
  try { value == null ? sessionStorage.removeItem(key) : sessionStorage.setItem(key, value) } catch { /* 무시 */ }
}

/* 회의 대화 → AI 구조화 의사결정 안건 검토 패널.
   기본은 읽기 문서 모드 — '안건 수정'에서만 편집한다.
   안건 초안은 CEO가 수정 후 기존 의사결정 등록 경로로 확정한다 — 자동 채택하지 않는다. */
// 안건 초안의 읽기 문서 뷰 — 회의실 패널과 의사결정 등록 화면이 함께 쓴다.
export function AgendaDraftDoc({ draft, children }) {
  const docList = (key, label, render) => (draft[key] || []).length > 0 && <div className="strategy-room__agenda-section">
    <h4>{label}</h4><ul>{draft[key].map((line, i) => <li key={i}>{render ? render(line) : line}</li>)}</ul></div>
  const docText = (key, label) => draft[key]?.trim() && <div className="strategy-room__agenda-section">
    <h4>{label}</h4><p>{draft[key]}</p></div>
  // 예상 효과는 변경 전 → 변경 후 수치를 나란히 강조한다(화살표가 없는 문구는 그대로 표시).
  const docEffect = line => {
    const m = String(line).match(/^([\s\S]*?)(\S+)\s*(?:→|->|⇒)\s*(\S+)([\s\S]*)$/)
    if (!m) return line
    return <span className="strategy-room__agenda-pair">
      {m[1].trim() && <span>{m[1].trim()}</span>}<strong>{m[2]}</strong><i>→</i>
      <strong className="strategy-room__agenda-after">{m[3]}</strong>
      {m[4].trim() && <span className="strategy-room__agenda-src">{m[4].trim()}</span>}
    </span>
  }
  // 실행 사항은 구조화 초안(제목·내용·담당·기한)과 기존 문자열 초안을 함께 지원한다.
  const docAction = action => {
    if (!action || typeof action !== 'object') return actionText(action)
    const meta = [['담당', action.assignee], ['기한', action.due_date]]
      .filter(([, v]) => v).map(([k, v]) => `${k} ${v}`).join(' · ')
    return <span><strong>{action.title}</strong>
      {action.description && ` — ${action.description}`}
      {meta && <span className="strategy-room__agenda-src"> ({meta})</span>}</span>
  }
  // 결정 사항은 줄 단위 항목이면 목록으로, 기존 긴 초안은 문단 그대로 읽을 수 있게 유지한다.
  const proposalLines = (draft.proposal || '').split('\n').map(line => line.trim()).filter(Boolean)
  return <div className="strategy-room__agenda-doc">
    <h4 className="strategy-room__agenda-title">{draft.title || '(안건명 미입력)'}</h4>
    {docText('problem', '핵심 문제')}
    {proposalLines.length > 1
      ? <div className="strategy-room__agenda-section"><h4>제안 결정 사항</h4>
        <ul>{proposalLines.map((line, i) => <li key={i}>{line}</li>)}</ul></div>
      : docText('proposal', '제안 결정 사항')}
    {docList('actions', '주요 실행 사항', docAction)}
    {docList('expected_effects', '예상 효과', docEffect)}
    {docList('risks', '잔존 위험')}
    {(draft.assignee || draft.due_date) && <div className="strategy-room__agenda-section">
      <h4>담당 및 기한</h4>
      {draft.assignee && <p>담당 부서 {draft.assignee}</p>}
      {draft.due_date && <p>실행 기한 {draft.due_date}</p>}</div>}
    {(draft.preconditions?.length > 0 || draft.basis?.trim() || children) && <details className="strategy-room__agenda-more">
      <summary>상세 실행 조건 및 참조 근거 보기</summary>
      {docList('preconditions', '전제 조건·실행 조건')}
      {draft.basis?.trim() && <div className="strategy-room__agenda-section"><h4>논의 근거</h4><p>{draft.basis}</p></div>}
      {children}
    </details>}
  </div>
}

function AgendaDraftPanel({ draft, links, stale, editing, busy, registered, decisionId, displayAnalysisId,
                            onChange, onEdit, onRegister, onRegenerate, onDiscard, onClose, error }) {
  const list = (key, label) => <label className="strategy-room__field">
    <span>{label}</span>
    <textarea rows={Math.min(4, Math.max(2, (draft[key] || []).length))}
      value={(draft[key] || []).map(key === 'actions' ? actionText : String).join('\n')}
      onChange={e => onChange(key, e.target.value.split('\n').filter(line => line.trim()))}/>
  </label>
  const refs = <p className="strategy-room__agenda-refs">
    기반 분석 {displayAnalysisId || (links?.analysis_result_id && '#' + links.analysis_result_id)}
    {' · 회의 #'}{links?.meeting_id}
    {links?.simulation_ids?.length ? ' · 참조 시뮬레이션 ' + links.simulation_ids.map(id => '#' + id).join(', ') : ''}</p>
  return <section className="strategy-room__agenda" aria-label="의사결정 안건 초안">
    <div className="strategy-room__agenda-head">
      <h3>의사결정 안건 초안</h3>
      <p>AI가 회의 대화를 정리한 초안입니다. 검토·수정 후 등록하면 기존 의사결정 관리로 넘어갑니다 — 등록만으로 채택되지 않습니다.</p>
    </div>
    {registered && <p className="strategy-room__agenda-done" role="status">
      이미 의사결정으로 등록된 안건입니다 — 채택·보류·기각은 의사결정 페이지에서 결정합니다.
      {decisionId && <> <Link className="strategy-room__text-button"
        to={'/app/decisions?decision_id=' + decisionId}>의사결정 #{decisionId} 보기</Link></>}</p>}
    {stale && <p className="strategy-room__agenda-stale" role="status">
      안건 생성 이후 대화 또는 시뮬레이션 첨부가 추가되었습니다. 최신 논의를 반영하지 않을 수 있습니다.
      <button type="button" className="strategy-room__text-button" disabled={busy}
        onClick={onRegenerate}>최신 내용으로 다시 만들기</button></p>}
    <div className="strategy-room__agenda-body">
      {editing ? <div className="strategy-room__agenda-grid">
        <label className="strategy-room__field"><span>안건명</span>
          <input value={draft.title || ''} maxLength={300} onChange={e => onChange('title', e.target.value)}/></label>
        <label className="strategy-room__field"><span>핵심 문제</span>
          <textarea rows={2} value={draft.problem || ''} onChange={e => onChange('problem', e.target.value)}/></label>
        <label className="strategy-room__field"><span>제안 결정 사항 (줄 단위)</span>
          <textarea rows={3} value={draft.proposal || ''} onChange={e => onChange('proposal', e.target.value)}/></label>
        {list('actions', '주요 실행 사항 (줄 단위)')}
        {list('expected_effects', '예상 효과 (줄 단위)')}
        {list('preconditions', '전제 조건·실행 조건 (줄 단위)')}
        {list('risks', '잔존 위험 (줄 단위)')}
        <label className="strategy-room__field"><span>담당 부서·담당자</span>
          <input value={draft.assignee || ''} maxLength={100} placeholder="대화에서 확인되지 않으면 비워둡니다"
            onChange={e => onChange('assignee', e.target.value)}/></label>
        <label className="strategy-room__field"><span>실행 기한</span>
          <input type="date" value={draft.due_date || ''} onChange={e => onChange('due_date', e.target.value)}/></label>
        <label className="strategy-room__field"><span>논의 근거·참조</span>
          <textarea rows={2} value={draft.basis || ''} onChange={e => onChange('basis', e.target.value)}/></label>
      </div> : <AgendaDraftDoc draft={draft}>{refs}</AgendaDraftDoc>}
      {editing && refs}
      <ErrorBox error={error}/>
    </div>
    <div className="strategy-room__agenda-actions">
      <button type="button" className="strategy-room__text-button" onClick={onClose}>닫기</button>
      {editing
        ? <button type="button" className="strategy-room__primary" onClick={() => onEdit(false)}>수정 완료</button>
        : !registered && <>
          <button type="button" className="strategy-room__text-button" onClick={() => onEdit(true)}>안건 수정</button>
          <button type="button" className="strategy-room__primary" disabled={busy || !draft.title?.trim()}
            onClick={onRegister}>검토 완료 · 안건 등록</button>
        </>}
      <button type="button" className="strategy-room__text-button strategy-room__agenda-discard" onClick={onDiscard}>초안 폐기</button>
    </div>
  </section>
}

export default function StrategyMeetingRoom({ analysis, canWrite, companyName, initialMeetingId }) {
  const { user } = useAuth()
  const scope = user?.company_id || companyName || 'default'
  const location = useLocation()
  const navigate = useNavigate()
  const [latest, setLatest] = useState(analysis || null)
  const [meetings, setMeetings] = useState([])
  const [meeting, setMeeting] = useState(null)
  const [strategyId, setStrategyId] = useState(null)
  const [question, setQuestion] = useState('')
  const [pendingQuestion, setPendingQuestion] = useState('')
  const [references, setReferences] = useState({ meetingId: null, ids: [] })
  const [operation, setOperation] = useState('')
  const [loading, setLoading] = useState(true)
  const [analysisError, setAnalysisError] = useState('')
  const [listError, setListError] = useState('')
  const [error, setError] = useState('')
  const [questionSets, setQuestionSets] = useState({})
  const [questionRequest, setQuestionRequest] = useState(null)
  const [questionError, setQuestionError] = useState(null)
  const [agenda, setAgenda] = useState(null) // { draft, links, meta } — 회의별 안건 초안
  const [agendaOpen, setAgendaOpen] = useState(false)
  const [agendaEditing, setAgendaEditing] = useState(false)
  const [agendaError, setAgendaError] = useState('')
  const lock = useRef(false)
  const questionLock = useRef(false)
  const transcript = useRef(null)
  const positionedMeeting = useRef(null)
  const questionAnchor = useRef(null)
  const [awayFromLatest, setAwayFromLatest] = useState(false)
  const input = useRef(null)

  useEffect(() => {
    const controller = new AbortController()
    const options = { signal: controller.signal }
    setLoading(true)
    setAnalysisError('')
    setListError('')
    Promise.allSettled([api(BASE, options),
      analysis ? Promise.resolve(analysis) : api('/api/management-analysis/ai-analysis', options)])
      .then(([rooms, result]) => {
        if (controller.signal.aborted) return
        if (rooms.status === 'fulfilled' && Array.isArray(rooms.value?.items)) setMeetings(rooms.value.items)
        else setListError('회의 목록 조회 실패 · ' + (rooms.reason?.message || '응답 형식 오류'))
        if (result.status === 'fulfilled' && result.value?.id && result.value?.analysis) setLatest(result.value)
        else {
          setLatest(null)
          const message = result.reason?.message
          if (message !== '해당 기준일의 AI 종합 경영 분석 결과가 없습니다.') {
            setAnalysisError(message || '분석 응답 형식이 올바르지 않습니다.')
          }
        }
        setLoading(false)
      })
    return () => controller.abort()
  }, [analysis])

  useEffect(() => {
    if (!Number.isSafeInteger(initialMeetingId) || initialMeetingId <= 0) return
    const controller = new AbortController()
    lock.current = true
    setOperation('open')
    api(BASE + '/' + initialMeetingId, { signal: controller.signal }).then(saved => {
      if (!controller.signal.aborted) {
        showSavedMeeting(saved)
        setQuestion(sessionGet(questionKey(scope, saved.id)) || '')
        sessionSet(lastMeetingKey(scope), String(saved.id))
      }
    }).catch(err => {
      if (!controller.signal.aborted) setError('회의 조회 실패 · ' + err.message)
    }).finally(() => {
      if (!controller.signal.aborted) {
        lock.current = false
        setOperation('')
      }
    })
    return () => { controller.abort(); lock.current = false }
  }, [initialMeetingId])

  // 메뉴 이동 후 회의실로 돌아오면 마지막으로 보던 회의를 복원한다(새 회의 시작 시 지워짐).
  const restoredLast = useRef(false)
  useEffect(() => {
    if (loading || meeting || restoredLast.current) return
    restoredLast.current = true
    if (initialMeetingId) return
    const stored = Number(sessionGet(lastMeetingKey(scope)))
    if (Number.isSafeInteger(stored) && stored > 0) openMeeting(stored)
  }, [loading])

  const analysisData = meeting ? { strategies: meeting.strategies, key_issues: meeting.key_issues } : latest?.analysis
  const strategies = latest?.analysis?.strategies || []
  const selected = meeting ? meeting.selected_strategy : strategies.find(item => item.strategy_id === strategyId)
  const history = meeting?.messages || []
  const timeline = conversationEvents(history, meeting?.simulations || [])
  const generating = operation === 'send' || meeting?.generating
  const canSend = canWrite && Boolean(meeting || latest) && !operation && !generating
  const selectedIds = references.meetingId === meeting?.id ? references.ids : []
  const issues = (analysisData?.key_issues || []).filter(item => selected?.issue_ids?.includes(item.issue_id))
  const target = meeting || latest
  const targetAnalysisId = meeting ? meeting.analysis_result_id : latest?.id
  const questionSet = questionSets[targetAnalysisId]
  const storedQuestions = questionSet?.source === 'llm' ? questionSet.questions : []
  const showWelcome = !timeline.length && !pendingQuestion && !generating && operation !== 'open'
  const showStrategyQuestions = Boolean(showWelcome && selected && canWrite)

  useEffect(() => {
    if (!showStrategyQuestions || !targetAnalysisId || questionSet) return
    const controller = new AbortController()
    api(questionsPath(targetAnalysisId), { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) {
        setQuestionSets(previous => previous[targetAnalysisId] ? previous : { ...previous, [targetAnalysisId]: data })
      }
    }).catch(err => {
      if (!controller.signal.aborted) setQuestionError({ id: targetAnalysisId, message: err.message })
    })
    return () => controller.abort()
  }, [showStrategyQuestions, targetAnalysisId, questionSet])

  async function requestQuestions(method) {
    if (!targetAnalysisId || questionLock.current || (method === 'POST' && !canWrite)) return
    questionLock.current = true
    setQuestionRequest({ id: targetAnalysisId, method })
    setQuestionError(null)
    try {
      const data = await api(questionsPath(targetAnalysisId), { method })
      setQuestionSets(previous => ({ ...previous, [targetAnalysisId]: data }))
    } catch (err) {
      setQuestionError({ id: targetAnalysisId, message: err.message })
    } finally {
      questionLock.current = false
      setQuestionRequest(null)
    }
  }

  useLayoutEffect(() => {
    const panel = transcript.current
    if (!panel) return
    const focusEvent = key => {
      const node = panel.querySelector('[data-event="' + key + '"]')
      if (!node) return false
      panel.scrollTop += node.getBoundingClientRect().top - panel.getBoundingClientRect().top - 16
      return true
    }
    const attached = Number(location.state?.attachedSimulationId)
    if (meeting?.id === location.state?.meetingId && Number.isSafeInteger(attached) &&
        attached > 0 && focusEvent('simulation-' + attached)) {
      positionedMeeting.current = { id: meeting.id, panel }
      savedScroll(meeting.id, panel.scrollTop)
      navigate({ pathname: location.pathname, search: location.search }, { replace: true, state: null })
      return
    }
    if (questionAnchor.current !== null) {
      const sent = history.find(item => item.role === 'user' && item.id > questionAnchor.current)
      if (focusEvent(sent ? 'message-' + sent.id : 'pending-question')) {
        questionAnchor.current = null
        positionedMeeting.current = { id: meeting?.id, panel }
        return
      }
    }
    if (meeting?.id && (positionedMeeting.current?.id !== meeting.id || positionedMeeting.current.panel !== panel)) {
      positionedMeeting.current = { id: meeting.id, panel }
      if (!pendingQuestion) panel.scrollTop = savedScroll(meeting.id) || 0
    }
    setAwayFromLatest(panel.scrollHeight - panel.scrollTop - panel.clientHeight > 100)
  }, [loading, meeting, pendingQuestion, location, navigate])

  function syncMeetingParam(id) {
    const params = new URLSearchParams(location.search)
    params.set('tab', 'room')
    if (id) params.set('meeting_id', String(id)); else params.delete('meeting_id')
    navigate({ pathname: location.pathname, search: '?' + params }, { replace: true })
  }

  function resetAgenda() {
    setAgenda(null); setAgendaOpen(false); setAgendaEditing(false); setAgendaError('')
  }

  function restoreAgenda(meetingId) {
    const saved = meetingId ? loadDraft(scope, meetingId) : null
    setAgenda(saved ? { draft: saved.draft, links: saved.links, meta: saved.meta || {},
      registered: saved.registered, registered_decision_id: saved.registered_decision_id } : null)
    setAgendaOpen(false); setAgendaEditing(false); setAgendaError('')
  }

  function persistAgenda(next) {
    setAgenda(next)
    if (next) saveDraft(scope, next.links?.meeting_id, next)
    else if (meeting?.id) clearDraft(scope, meeting.id)
  }

  const newMeetingKey = id => 'new:' + (id || 'general')

  function newMeeting(id = null) {
    if (lock.current || !canWrite || !latest) return
    if (meeting || id === null) setQuestion(sessionGet(questionKey(scope, newMeetingKey(id))) || '')
    setMeeting(null)
    setReferences({ meetingId: null, ids: [] })
    setStrategyId(id)
    setError('')
    resetAgenda()
    sessionSet(lastMeetingKey(scope), null)
    syncMeetingParam(null)
    positionedMeeting.current = null
    questionAnchor.current = null
    if (transcript.current) transcript.current.scrollTop = 0
    input.current?.focus()
  }

  async function openMeeting(id) {
    if (lock.current) return
    lock.current = true
    setOperation('open')
    setError('')
    try {
      const saved = await api(BASE + '/' + id)
      showSavedMeeting(saved)
      setQuestion(sessionGet(questionKey(scope, saved.id)) || '')
      sessionSet(lastMeetingKey(scope), String(saved.id))
      syncMeetingParam(saved.id)
    } catch (err) {
      setError('회의 조회 실패 · ' + err.message)
    } finally {
      lock.current = false
      setOperation('')
    }
  }

  function showSavedMeeting(saved) {
    const switched = meeting?.id !== saved.id
    setMeeting(saved)
    if (switched) restoreAgenda(saved.id)
    if (saved.messages?.length) {
      setMeetings(previous => previous.some(item => item.id === saved.id) ? previous : [saved, ...previous])
    }
  }

  // 유효한 사용자-AI 대화(완료된 질문 + 완료된 답변)가 있어야 안건을 만들 수 있다.
  const hasExchange = history.some(m => m.role === 'user' && m.status === 'complete')
    && history.some(m => m.role === 'assistant' && m.status === 'complete')

  // 안건 생성 이후 대화·시뮬레이션이 추가되면 초안이 최신 논의를 반영하지 않을 수 있음.
  const agendaStale = Boolean(agenda && meeting?.id === agenda.links?.meeting_id && (
    history.length > (agenda.meta?.message_count ?? 0)
    || (meeting?.simulations || []).some(s => !(agenda.meta?.simulation_ids || []).includes(s.simulation_id))))

  async function makeAgenda(regenerate = false) {
    if (!meeting?.id || !hasExchange || operation === 'agenda' || generating || !canWrite) return
    if (regenerate && agenda &&
        !window.confirm('새로 만든 안건이 기존 초안을 대체합니다. 계속할까요?')) return
    setOperation('agenda')
    setAgendaError('')
    try {
      const result = await api(`${BASE}/${meeting.id}/decision-draft`, { method: 'POST', body: {} })
      persistAgenda({ draft: result.draft, links: result.links,
        meta: { message_count: result.message_count ?? history.length,
          simulation_ids: result.links?.simulation_ids || [] } })
      setAgendaOpen(true)
      setAgendaEditing(false)
    } catch (err) {
      setAgendaError(err.message)
    } finally {
      setOperation('')
    }
  }

  function updateAgenda(key, value) {
    persistAgenda(agenda ? { ...agenda, draft: { ...agenda.draft, [key]: value } } : agenda)
  }

  function discardAgenda() {
    if (!agenda) return
    clearDraft(scope, agenda.links?.meeting_id || meeting?.id)
    resetAgenda()
  }

  function registerAgenda() {
    if (!agenda) return
    const links = agenda.links
    const params = new URLSearchParams({ meeting_id: String(links.meeting_id),
      ...(links.analysis_result_id ? { analysis_result_id: String(links.analysis_result_id) } : {}),
      ...(links.strategy_id ? { strategy_id: links.strategy_id } : {}) })
    // 참조 시뮬레이션이 1건이면 기존 단일 참조 필드에 담는다 — 여러 건이면 회의 링크로 모두 보존.
    if (links.simulation_ids?.length === 1) params.set('simulation_id', String(links.simulation_ids[0]))
    persistAgenda({ ...agenda, pending_registration: true })
    navigate('/app/decisions?' + params, {
      state: { agendaDraft: decisionDraftFrom(agenda.draft, links) } })
  }

  async function send(value) {
    const content = value.trim()
    if (!content || content.length > 8000 || lock.current || !canSend) return
    lock.current = true
    questionAnchor.current = history.reduce((last, message) => Math.max(last, message.id), 0)
    setOperation('send')
    setPendingQuestion(content)
    setQuestion('')
    setError('')
    let active = meeting
    try {
      if (!active) {
        active = await api(BASE, { method: 'POST', body: { analysis_result_id: latest.id, strategy_id: strategyId } })
        setMeeting(active)
        sessionSet(lastMeetingKey(scope), String(active.id))
        syncMeetingParam(active.id)
      }
      sessionSet(questionKey(scope, active.id), null)
      showSavedMeeting(await api(BASE + '/' + active.id + '/messages', {
        method: 'POST', body: { content, ...(selectedIds.length ? { simulation_ids: selectedIds } : {}) },
      }))
      setReferences({ meetingId: null, ids: [] })
    } catch (err) {
      questionAnchor.current = null
      setQuestion(current => current || content)
      setError(err.message + ' 질문을 확인한 뒤 전송 버튼으로 다시 시도할 수 있습니다.')
      if (active) {
        try { showSavedMeeting(await api(BASE + '/' + active.id)) } catch { /* 기존 대화 표시를 유지한다. */ }
      }
    } finally {
      setPendingQuestion('')
      setOperation('')
      lock.current = false
    }
  }

  if (loading) return <Loading/>
  const title = selected?.name || '종합 경영 상담'
  const simulationLink = selected?.simulation_needed && targetAnalysisId && !operation
    ? '/app/simulation?' + new URLSearchParams({
      analysis_result_id: targetAnalysisId, strategy_id: selected.strategy_id,
      ...(meeting?.id && history.length ? { meeting_id: meeting.id } : {}),
    }) : null
  const evidence = evidenceIndex(analysisData)
  const tailored = showStrategyQuestions ? storedQuestions.filter(item => item.strategy_id === selected.strategy_id) : []
  const questionFailure = !tailored.length && questionError?.id === targetAnalysisId ? questionError.message : ''
  const generatingQuestions = questionRequest?.id === targetAnalysisId && questionRequest.method === 'POST'

  return <section className="strategy-room" aria-labelledby="strategy-room-title">
    <header className="strategy-room__header">
      <div><h2 id="strategy-room-title">AI 경영전략 회의실</h2>
        <p>저장된 경영 분석으로 대응 방안과 실행 조건을 검토하세요.</p></div>
      <div className="strategy-room__meta">
        {companyName && <strong>{companyName}</strong>}
        <span>분석 대상 월 {period(target?.financial_period)}</span>
        <span>기준일 {target?.as_of || '미저장'}</span>
        <span className="strategy-room__status" data-connected={Boolean(target)}>{target ? '저장 분석 연결됨' : analysisError ? '분석 조회 실패' : '연결된 분석 없음'}</span>
      </div>
    </header>
    <div className="strategy-room__workspace">
      <aside className="strategy-room__sidebar" aria-label="전략 및 이전 회의">
        <button type="button" className="strategy-room__primary" disabled={!canWrite || !latest || Boolean(operation)} onClick={() => newMeeting()}>
          <Icon name="plus"/> 새 전략 회의
        </button>
        <div className="strategy-room__section">
          <h3>AI 추천 전략</h3>
          <p className="strategy-room__source">분석 대상 {period(latest?.financial_period)} · 저장된 AI 경영 분석에서 가져온 전략</p>
          {strategies.map(item => <button type="button" key={item.strategy_id} className="strategy-room__option"
            aria-pressed={(meeting ? meeting.analysis_result_id === latest?.id && meeting.strategy_id : strategyId) === item.strategy_id}
            disabled={!canWrite || Boolean(operation)} onClick={() => newMeeting(item.strategy_id)}>
            {item.priority && <small>우선순위 {priority(item.priority)}</small>}
            <strong>{item.name}</strong>
            {item.problem && <span className="line-clamp-2">{item.problem}</span>}
          </button>)}
          {!strategies.length && <p className="strategy-room__muted">표시할 추천 전략이 없습니다.</p>}
        </div>
        <div className="strategy-room__section">
          <h3><Icon name="history"/> 이전 회의</h3>
          {meetings.map(item => <button type="button" key={item.id} className="strategy-room__option"
            aria-pressed={meeting?.id === item.id} disabled={Boolean(operation)} onClick={() => openMeeting(item.id)}>
            <strong>{item.strategy_id ? (item.selected_strategy?.name || (item.analysis_result_id === latest?.id
              && strategies.find(s => s.strategy_id === item.strategy_id)?.name)
              || (item.first_question ? item.first_question.slice(0, 40) : '전략 회의'))
              : (item.first_question ? item.first_question.slice(0, 40) : '종합 상담')}</strong>
            <span>{fmtDate(item.created_at)} · 회의 #{item.id}</span>
          </button>)}
          {listError ? <p role="alert" className="strategy-room__muted">{listError}</p>
            : !meetings.length && <p className="strategy-room__muted">저장된 회의가 없습니다.</p>}
        </div>
      </aside>
      <Card className="strategy-room__chat">
        {!showWelcome && (meeting || selected) && <div className="strategy-room__chat-header">
          <h3>{title}</h3>
          {selected?.problem && <p>{selected.problem}</p>}
          {simulationLink && <Link className="strategy-room__simulation-button" to={simulationLink}><Icon name="advisor"/> 시뮬레이션 검토</Link>}
          {canWrite && meeting?.id && history.length > 0 && <>
            {agenda && !agendaOpen && <span className="strategy-room__agenda-state" role="status">
              {agenda.registered ? '안건 등록 완료 · 채택은 의사결정에서 진행'
                : agendaStale ? '안건 생성 완료 · 미등록 · 최신 논의 미반영' : '안건 생성 완료 · 미등록'}</span>}
            <button type="button" className="strategy-room__simulation-button"
              disabled={Boolean(operation) || generating || (!agenda && !hasExchange)}
              title={hasExchange ? '' : '사용자와 AI의 완료된 대화가 있어야 안건을 만들 수 있습니다'}
              onClick={() => (agenda ? setAgendaOpen(open => !open) : makeAgenda())}>
              {operation === 'agenda' ? '안건 생성 중…'
                : agenda ? (agendaOpen ? '회의 대화로 돌아가기' : '생성된 안건 보기')
                  : 'AI 의사결정 안건 만들기'}</button>
          </>}
          {(selected?.department || selected?.timing || issues.length > 0) && <details>
            <summary>전략 배경 및 실행 조건</summary>
            {selected.department && <p>담당 권장 부서 · {selected.department}</p>}
            {selected.timing && <p>실행 시점 · {selected.timing}</p>}
            {issues.length > 0 && <><p>관련 경영 문제</p><ul>{issues.map(item => <li key={item.issue_id}>{item.title}</li>)}</ul></>}
          </details>}
        </div>}
        <ErrorBox error={error}/>
        {agendaError && !agenda && <ErrorBox error={agendaError}/>}
        {agenda && agendaOpen && <AgendaDraftPanel draft={agenda.draft} links={agenda.links}
          stale={agendaStale} editing={agendaEditing} busy={operation === 'agenda'}
          registered={Boolean(agenda.registered)} decisionId={agenda.registered_decision_id}
          displayAnalysisId={agenda.links?.analysis_result_id === latest?.id ? latest?.display_id : null}
          error={agendaError} onClose={() => setAgendaOpen(false)} onRegister={registerAgenda}
          onEdit={setAgendaEditing} onRegenerate={() => makeAgenda(true)} onDiscard={discardAgenda}
          onChange={updateAgenda}/>}
        {/* 안건 문서를 여는 동안에는 대화 대신 안건이 채팅 영역을 차지한다 — 스크롤은 안건 본문 안에서 처리. */}
        <div ref={transcript} className="strategy-room__transcript" aria-label="회의 대화" tabIndex={0}
          hidden={Boolean(agenda && agendaOpen)}
          onScroll={event => {
            const panel = event.currentTarget
            if (meeting?.id) savedScroll(meeting.id, panel.scrollTop)
            setAwayFromLatest(panel.scrollHeight - panel.scrollTop - panel.clientHeight > 100)
          }}>
          {showWelcome && <div className={selected ? 'strategy-room__welcome' : 'strategy-room__welcome strategy-room__welcome--general'}>
            <span className="strategy-room__avatar" data-large><Icon name="advisor"/></span>
            <h3>{selected ? '「' + selected.name + '」 실행 상담' : target ? '어떤 경영 결정을 검토할까요?' : analysisError ? '저장 분석을 불러오지 못했습니다' : '회의를 시작할 분석 결과가 없습니다'}</h3>
            <p>{selected ? selected.problem || '이 전략의 실행 조건과 대안을 검토하세요.'
              : target ? (canWrite ? '왼쪽에서 추천 전략을 선택하거나, 검토할 안건을 직접 입력하세요.' : '이전 회의를 선택해 대화를 확인할 수 있습니다.')
              : analysisError || '종합 경영 진단에서 저장된 분석 결과를 확인해주세요.'}</p>
            {simulationLink && <Link className="strategy-room__simulation-button" to={simulationLink}><Icon name="advisor"/> 시뮬레이션 검토</Link>}
            {showStrategyQuestions && <>
              <div className="strategy-room__question-heading">
                <h4>기업 맞춤 상담 질문</h4>
              </div>
              {!tailored.length && <div className="strategy-room__question-empty">
                <p>분석에 기반한 질문을 생성하거나, 아래 입력창에 안건을 직접 입력하세요.</p>
                <button type="button" className="strategy-room__primary strategy-room__generate"
                  disabled={Boolean(questionRequest)}
                  onClick={() => requestQuestions(questionSet?.generating ? 'GET' : 'POST')}>
                  {generatingQuestions ? '맞춤 질문 생성 중…' : questionSet?.generating ? '생성 상태 확인' : '맞춤 질문 생성'}
                </button>
              </div>}
              {questionSet?.generating && <p role="status">다른 요청에서 맞춤 질문을 생성 중입니다.</p>}
              {questionFailure && <p role="alert">{questionFailure}</p>}
              {tailored.length > 0 && <div className="strategy-room__topics" data-count={tailored.length}>
                {tailored.map(item => <button key={item.question_id} type="button" disabled={!canSend} onClick={() => send(item.question)}>
                  <span className="strategy-room__topic-icon"><Icon name="advisor"/></span>
                  <strong>{item.title}</strong><span>{item.question}</span>
                  <Icon name="arrow"/>
                </button>)}
              </div>}
            </>}
          </div>}
          {(timeline.length > 0 || pendingQuestion || generating) && <div className="strategy-room__messages">
            {timeline.map(({ item: message, key, attachment, instant }) => attachment
              ? <AttachedSimulation key={key} item={message} meetingId={meeting?.id} selected={selectedIds.includes(message.simulation_id)}
                onSelect={canSend ? () => setReferences({ meetingId: meeting.id,
                  ids: selectedIds.includes(message.simulation_id) ? selectedIds.filter(id => id !== message.simulation_id)
                    : [...selectedIds, message.simulation_id].slice(0, 20) }) : null}/>
              : <article key={key} data-event={key} className={'strategy-room__message ' + (message.role === 'user' ? 'strategy-room__message--user' : '')}>
              {message.role === 'assistant' && <span className="strategy-room__avatar"><Icon name="advisor"/></span>}
              <div className="strategy-room__message-body">
                <div className="strategy-room__author">{message.role === 'user' ? '나' : 'AI 경영전략 전문가'}
                  {message.status === 'failed' && <span> · 전송 실패</span>}
                  {message.status === 'partial' && <span> · 일부 응답</span>}
                  {message.status === 'pending' && <span> · 응답 대기</span>}
                  {!instant && <span> · 시각 미기록</span>}
                </div>
                {message.simulation_ids?.length > 0 && <p className="strategy-room__author">
                  참조한 시뮬레이션 {message.simulation_ids.map(id => '#' + id).join(', ')}
                </p>}
                {message.role === 'assistant' ? <Answer content={message.content} evidence={evidence}/>
                  : <p className="strategy-room__user-text">{message.content}</p>}
                {message.status === 'failed' && canWrite && <button type="button" className="strategy-room__text-button"
                  disabled={!canSend} onClick={() => { setQuestion(message.content); input.current?.focus() }}>질문 다시 입력</button>}
              </div>
            </article>)}
            {pendingQuestion && <article data-event="pending-question" className="strategy-room__message strategy-room__message--user">
              <div className="strategy-room__message-body"><div className="strategy-room__author">나</div><p className="strategy-room__user-text">{pendingQuestion}</p></div>
            </article>}
            {generating && <div className="strategy-room__waiting" role="status"><span className="strategy-room__spinner"/>답변을 작성하고 있습니다…</div>}
            {meeting?.generating && !operation && <button type="button" className="strategy-room__text-button" onClick={() => openMeeting(meeting.id)}>응답 상태 새로고침</button>}
          </div>}
          {operation === 'open' && <p role="status" className="strategy-room__waiting">저장된 회의를 불러오는 중…</p>}
        </div>
        <form className="strategy-room__composer" hidden={Boolean(agenda && agendaOpen)}
          onSubmit={event => { event.preventDefault(); send(question) }}>
          {selectedIds.length > 0 && <div className="strategy-room__composer-note">
            <span>다음 질문에 참조 {selectedIds.map(id => '#' + id).join(', ')}</span>
            <button type="button" className="strategy-room__text-button" disabled={!canSend}
              onClick={() => setReferences({ meetingId: null, ids: [] })}>모두 해제</button>
          </div>}
          <div className="strategy-room__input">
            <textarea ref={input} aria-label="전략 상담 질문" rows={2} value={question} maxLength={8000}
              onChange={event => { setQuestion(event.target.value)
                sessionSet(questionKey(scope, meeting?.id || newMeetingKey(strategyId)), event.target.value || null) }}
              disabled={!canWrite || !target}
              placeholder={!canWrite ? '조회 전용 권한입니다.' : target ? '검토할 전략이나 새로운 조건을 입력하세요.' : '저장된 분석이 필요합니다.'}
              onKeyDown={event => {
                if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing && event.keyCode !== 229) {
                  event.preventDefault()
                  send(question)
                }
              }}/>
            <button type="submit" aria-label="질문 전송" title="질문 전송" disabled={!canSend || !question.trim()}><Icon name="send"/></button>
          </div>
          <div className="strategy-room__composer-note">
            {awayFromLatest && timeline.length > 0 && <button type="button" className="strategy-room__text-button"
              onClick={() => { transcript.current.scrollTop = transcript.current.scrollHeight }}>최신 대화로 이동 ↓</button>}
            <span>{target ? [title, '기준일 ' + target.as_of, '저장 분석과 현재 대화 활용'].join(' · ') : '저장 분석 연결 대기'}</span>
            {canWrite && target && <span>Enter 전송 / Shift+Enter 줄바꿈</span>}
          </div>
        </form>
      </Card>
    </div>
  </section>
}
