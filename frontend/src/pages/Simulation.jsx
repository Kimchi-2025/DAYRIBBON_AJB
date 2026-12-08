import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, fmtDate, fmtNum, fmtWon } from '../api'
import { useAuth } from '../auth'
import { Badge, Card, ErrorBox, Loading } from '../components/ui'
import './Simulation.css'

const tabs = { cash: '자금 및 투자', inventory: '재고 및 공급망', external: '외부환경 위험' }
const apiBase = '/api/simulation'
const emptyDraft = () => ({ capex_mode: 'execute', capex_parts: [{}, {}], receipt_parts: [{}], months: 12 })
const metricGroups = {
  cash: [
    ['minimum', '예상 최저 현금'], ['first_below_threshold', '최소 운영자금 최초 미달'],
    ['first_shortage', '최초 현금 부족'], ['required_liquidity', '추가 필요 유동성'],
    ['closing', '전망 종료 잔액'], ['opening', '기준일 보유 현금'],
  ],
  inventory: [['minimum', '예상 최저 재고'], ['first_shortage', '최초 자재 부족'],
    ['maximum_shortage', '최대 부족량'], ['below_safety', '안전재고 미달']],
  external: [['net', '순 손익 영향'], ['fx', '환율 영향'], ['interest', '변동금리 영향'],
    ['materials', '원자재 가격 영향'], ['revenue', '매출 변화의 영업이익 영향']],
}
const shocks = [
  ['fx_change_pct', '환율 변동률', '%'], ['rate_change_pct', '금리 변동폭', '%p'],
  ['material_change_pct', '원자재 가격 변동률', '%'], ['revenue_change_pct', '매출 변동률', '%'],
]
const bases = [
  ['annual_fx_inflows', '연간 외화 유입 환산액'], ['annual_import_cost', '연간 외화 유출 환산액'],
  ['debt_amount', '변동금리 적용 원금'], ['annual_material_cost', '연간 원자재비'], ['annual_revenue', '연간 매출'],
]
const optionalNumber = value => value === '' || value == null ? null : Number(value)
const required = (value, label) => {
  if (value == null || value === '') throw new Error(label + '을(를) 입력하세요.')
  return value
}

function validateResult(data, kind) {
  const validKind = data && Object.hasOwn(tabs, data.kind) && (!kind || data.kind === kind)
  if (validKind && data.status === 'unavailable' && typeof data.reason === 'string') return data
  const options = data?.options
  const validOptions = data?.kind === 'cash'
    ? ['capex_plan', 'receivable', 'payable'].every(key => Array.isArray(options?.[key]))
    : data?.kind === 'inventory' ? Array.isArray(options?.materials) && Array.isArray(options?.receipts)
      : Boolean(options?.defaults && data?.bases && data?.base_sources)
  if (!validKind || !['available', 'partial'].includes(data.status) || !validOptions ||
      !data.inputs || !data.baseline || !data.changed || !data.deltas || !Array.isArray(data.limitations) ||
      (data.kind !== 'external' && !Array.isArray(data.series))) {
    throw new Error('시뮬레이션 응답 형식이 올바르지 않습니다.')
  }
  return data
}

function draftFromInputs(inputs) {
  if (!inputs) return emptyDraft()
  const { financing, capex, collection, payment, receipt, purchase, ...external } = inputs
  return { ...emptyDraft(), ...external,
    funding_amount: financing?.amount, funding_date: financing?.date,
    capex_id: capex?.id, capex_mode: capex?.mode || 'execute', capex_date: capex?.date,
    capex_parts: capex?.payments?.length ? capex.payments : [{}, {}],
    collection_id: collection?.id, collection_date: collection?.date,
    payment_id: payment?.id, payment_date: payment?.date,
    receipt_id: receipt?.id, receipt_parts: receipt?.parts || [{}],
    purchase_quantity: purchase?.quantity, purchase_date: purchase?.date }
}

function makeInputs(kind, draft, baseline, link) {
  const inputs = { ...link, kind }
  if (kind === 'cash') {
    const dateChange = key => draft[key + '_id'] ? {
      id: draft[key + '_id'], date: required(draft[key + '_date'], '변경일'),
    } : null
    if (draft.funding_amount || draft.funding_date) inputs.financing = {
      amount: Number(required(draft.funding_amount, '조달 금액')), date: required(draft.funding_date, '조달일'),
    }
    if (draft.capex_id) {
      inputs.capex = { id: draft.capex_id, mode: draft.capex_mode }
      if (draft.capex_mode === 'move') inputs.capex.date = required(draft.capex_date, '변경 지급일')
      if (draft.capex_mode === 'split') inputs.capex.payments = draft.capex_parts.map(part => ({
        amount: Number(required(part.amount, '분할 금액')), date: required(part.date, '분할 지급일'),
      }))
    }
    inputs.collection = dateChange('collection')
    inputs.payment = dateChange('payment')
  } else if (kind === 'inventory') {
    inputs.material_id = baseline.options.material_id
    inputs.scope = baseline.options.scope
    if (draft.receipt_id) inputs.receipt = { id: draft.receipt_id, parts: draft.receipt_parts.map(part => ({
      quantity: required(part.quantity, '입고 수량'), date: required(part.date, '입고 예정일'),
    })) }
    if (draft.purchase_quantity || draft.purchase_date) inputs.purchase = {
      quantity: required(draft.purchase_quantity, '추가 구매량'), date: required(draft.purchase_date, '추가 입고일'),
    }
  } else {
    inputs.months = Number(required(draft.months, '적용 기간'))
    for (const [key] of shocks) inputs[key] = optionalNumber(draft[key]) ?? 0
    for (const [key] of bases) inputs[key] = optionalNumber(draft[key])
  }
  return inputs
}

export default function Simulation() {
  const { user } = useAuth()
  const [search] = useSearchParams()
  const navigate = useNavigate()
  const [requestedKind, setKind] = useState('')
  const [material, setMaterial] = useState('')
  const [scope, setScope] = useState('')
  const [baselineRequest, setBaselineRequest] = useState(null)
  const [draft, setDraft] = useState(emptyDraft)
  const [result, setResult] = useState(null)
  const [lastDraft, setLastDraft] = useState(null)
  const [savedRuns, setSavedRuns] = useState([])
  const [archived, setArchived] = useState(null)
  const [presets, setPresets] = useState([])
  const [presetError, setPresetError] = useState('')
  const [error, setError] = useState('')
  const [historyError, setHistoryError] = useState('')
  const [running, setRunning] = useState(false)
  const [save, setSave] = useState(false)
  const canSave = ['OWNER', 'ADMIN', 'MEMBER'].includes(user?.role)
  const linkQuery = new URLSearchParams()
  for (const key of ['analysis_result_id', 'strategy_id', 'meeting_id']) {
    if (search.get(key)) linkQuery.set(key, search.get(key))
  }
  const query = new URLSearchParams(linkQuery)
  if (requestedKind) query.set('kind', requestedKind)
  if (!requestedKind || requestedKind === 'inventory') {
    if (scope) query.set('scope', scope)
    if (material) query.set('material_id', material)
  }
  const baselineUrl = apiBase + '/baseline?' + query
  const currentRequest = baselineRequest?.url === baselineUrl ? baselineRequest : null
  const baseline = currentRequest?.data
  const loading = !currentRequest
  const kind = baseline?.kind || requestedKind || 'cash'
  const meetingId = linkQuery.get('meeting_id')
  const savedId = search.get('simulation_id')
  const [savedRequest, setSavedRequest] = useState(null)
  const openingSaved = Boolean(savedId && savedRequest?.id !== savedId)
  const archiveError = savedRequest?.id === savedId ? savedRequest?.error : ''

  useEffect(() => {
    const controller = new AbortController()
    setError('')
    setResult(null)
    api(baselineUrl, { signal: controller.signal }).then(data => {
      if (controller.signal.aborted) return
      const verified = validateResult(data, requestedKind)
      setDraft(draftFromInputs(verified.initial_inputs))
      setBaselineRequest({ url: baselineUrl, data: verified })
    }).catch(err => {
      if (!controller.signal.aborted) setBaselineRequest({ url: baselineUrl, error: err.message })
    })
    return () => controller.abort()
  }, [baselineUrl, requestedKind])

  useEffect(() => {
    if (!savedId) return
    const controller = new AbortController()
    api(apiBase + '/history/' + encodeURIComponent(savedId), { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) {
        setArchived(validateResult(data))
        setSavedRequest({ id: savedId })
      }
    }).catch(err => {
      if (!controller.signal.aborted) setSavedRequest({ id: savedId, error: err.message })
    })
    return () => controller.abort()
  }, [savedId])

  function loadHistory() {
    return api(apiBase + '/history').then(items => {
      if (!Array.isArray(items)) throw new Error('저장 이력 응답 형식이 올바르지 않습니다.')
      setSavedRuns(items); setHistoryError('')
    })
      .catch(err => setHistoryError(err.message))
  }

  useEffect(() => {
    loadHistory()
    api(apiBase + '/presets').then(data => {
      if (!Array.isArray(data?.presets)) throw new Error('시나리오 프리셋 응답 형식이 올바르지 않습니다.')
      setPresets(data.presets)
    }).catch(err => setPresetError(err.message))
  }, [])

  const update = changes => setDraft(previous => ({ ...previous, ...changes }))
  const reset = () => { setDraft(emptyDraft()); setError('') }
  const activeResult = result?.url === baselineUrl ? result.data : null
  const resultData = archived || (openingSaved ? null : activeResult || baseline)
  const strategy = resultData?.strategy || baseline?.strategy
  const dirty = !archived && activeResult && JSON.stringify(draft) !== lastDraft
  const returnPath = meetingId ? '/app/analysis?tab=room&meeting_id=' + encodeURIComponent(meetingId) : null

  function clearArchive() {
    setArchived(null)
    setSavedRequest(null)
    if (savedId) {
      const next = new URLSearchParams(search)
      next.delete('simulation_id')
      navigate({ search: next.toString() }, { replace: true })
    }
  }

  async function run(event) {
    event.preventDefault()
    if (running || loading || baseline?.status !== 'available') return
    setRunning(true)
    setError('')
    try {
      const inputs = makeInputs(kind, draft, baseline, Object.fromEntries(linkQuery))
      const data = validateResult(await api(apiBase + '/scenarios?save=' + (canSave && Boolean(save || meetingId)),
        { method: 'POST', body: inputs }), kind)
      setResult({ url: baselineUrl, data })
      setArchived(null)
      setLastDraft(JSON.stringify(draft))
      if (data.id) await loadHistory()
    } catch (err) { setError(err.message) }
    finally { setRunning(false) }
  }

  async function openSaved(id) {
    if (!id) { clearArchive(); return }
    setRunning(true)
    setHistoryError('')
    try { setArchived(validateResult(await api(apiBase + '/history/' + id))) }
    catch (err) { setHistoryError(err.message) }
    finally { setRunning(false) }
  }

  async function attachToMeeting() {
    if (!returnPath || !resultData?.id || running || dirty) return
    setRunning(true)
    setError('')
    try {
      await api('/api/strategy-meetings/' + encodeURIComponent(meetingId) + '/simulations/' + resultData.id, { method: 'PUT' })
      navigate(returnPath)
    } catch (err) { setError(err.message) }
    finally { setRunning(false) }
  }

  return <section className="risk-sim space-y-4">
    <header className="risk-sim__heading">
      <div>
        <p className="risk-sim__eyebrow">경영 의사결정</p>
        <h1>위험 시뮬레이션</h1>
        <p>전략 실행 전 현금, 재고, 손익의 변화를 기준 전망과 비교하세요.</p>
      </div>
      <label className="risk-sim__history">저장한 시뮬레이션
        <select value={archived?.id || ''} onChange={e => openSaved(e.target.value)} disabled={running}>
          <option value="">현재 계산 화면</option>
          {savedRuns.map(row => <option key={row.id} value={row.id}>{tabs[row.kind]} · {fmtDate(row.created_at)} · {row.strategy?.name || row.as_of || ''}</option>)}
        </select>
      </label>
    </header>
    <ErrorBox error={historyError} />
    <ErrorBox error={archiveError} />
    <div className="risk-sim__meta">
      <strong>{resultData?.company || user?.company_name}</strong>
      {resultData?.from && <span>기준일 {resultData.from}</span>}
      {resultData?.to ? <span>전망 {resultData.from} ~ {resultData.to}</span>
        : resultData?.months && <span>적용 기간 {resultData.months}개월</span>}
      {resultData?.source && <Badge tone={resultData.generated_data ? 'amber' : 'blue'}>
        {resultData.source}{resultData.version ? ' v' + resultData.version : ''}
        {resultData.generated_data === true && !resultData.version ? ' · 시연 데이터 포함' : ''}
      </Badge>}
      {archived && <Badge tone="blue">저장 시점 결과</Badge>}
    </div>
    {strategy && <div className="risk-sim__notice">
      <strong>{strategy.name}</strong> · 전략 분석 기준일 {strategy.analysis_as_of || '미기록'}
      {strategy.problem && <p>{strategy.problem}</p>}
      {strategy.issues?.length > 0 && <p>관련 문제 · {strategy.issues.join(' · ')}</p>}
      {resultData?.from && strategy.analysis_as_of && resultData.from !== strategy.analysis_as_of &&
        <p>기준일이 다릅니다. 전략 분석은 {strategy.analysis_as_of}, 두 시뮬레이션 전망은 {resultData.from} 데이터 기준입니다.</p>}
    </div>}
    {returnPath && <div className="risk-sim__actions">
      <Link className="risk-sim__back" to={returnPath}>기존 회의로 돌아가기</Link>
      {resultData?.id && resultData.strategy?.meeting_id === Number(meetingId) && <button type="button"
        className="risk-sim__primary" disabled={running || dirty} onClick={attachToMeeting}>결과를 AI 회의실로 가져가기</button>}
    </div>}
    <nav className="risk-sim__tabs" aria-label="위험 시뮬레이션 분류">
      {Object.entries(tabs).map(([key, title]) => <button type="button" key={key} aria-pressed={kind === key && !archived}
        disabled={running || openingSaved} onClick={() => { setKind(key); clearArchive(); reset() }}>{title}</button>)}
    </nav>
    <ErrorBox error={error} />
    <ErrorBox error={currentRequest?.error} />
    <div className="risk-sim__grid">
      <Card className="risk-sim__panel">
        <form onSubmit={run}>
          <h2>시나리오 조건</h2>
          {archived ? <p className="risk-sim__muted">저장 시점의 계산 결과를 보고 있습니다. 현재 화면에서 새 조건으로 계산할 수 있습니다.</p>
            : loading ? <Loading /> : baseline?.status === 'available' && <fieldset disabled={running}>
              {kind === 'cash' && <CashFields data={baseline} draft={draft} update={update} />}
              {kind === 'inventory' && <InventoryFields data={baseline} draft={draft} update={update}
                onMaterial={value => { setMaterial(value); reset() }} onScope={value => { setScope(value); reset() }} />}
              {kind === 'external' && <><ErrorBox error={presetError} />
                <ExternalFields data={baseline} draft={draft} update={update} presets={presets} /></>}
              {canSave && meetingId && <p className="risk-sim__muted">계산 결과를 저장합니다. 저장 후 회의에 첨부할 수 있습니다.</p>}
              {canSave && !meetingId && <label className="risk-sim__checkbox"><input type="checkbox" checked={save} onChange={e => setSave(e.target.checked)} /> 이번 계산 저장</label>}
              <div className="risk-sim__actions">
                <button type="button" onClick={reset}>조건 초기화</button>
                <button type="submit" className="risk-sim__primary">{running ? '계산 중…' : '시뮬레이션 실행'}</button>
              </div>
            </fieldset>}
        </form>
      </Card>
      <section className="risk-sim__results" aria-label="시뮬레이션 결과" aria-busy={running || loading}>
        {dirty && <p className="risk-sim__notice" role="status">조건이 바뀌었습니다. 다시 실행하면 결과가 갱신됩니다.</p>}
        {resultData ? <Results data={resultData} compared={Boolean(activeResult || archived)} />
          : (loading || openingSaved) && <Card className="risk-sim__panel"><Loading /></Card>}
      </section>
    </div>
  </section>
}

function Input({ label, value, onChange, hint, ...props }) {
  return <label className="risk-sim__field"><span>{label}</span>
    <input value={value ?? ''} onChange={e => onChange(e.target.value)} {...props} />
    {hint && <small>{hint}</small>}
  </label>
}

function Amount({ label, value, onChange, placeholder, hint }) {
  return <Input label={label} type="number" min="0" step="1" value={value} onChange={onChange}
    placeholder={placeholder} hint={[hint, value ? fmtWon(value) + ' · ' + fmtNum(value) + '원' : null].filter(Boolean).join(' · ')} />
}

function Pick({ items = [], value, onChange, label, unit }) {
  return <label className="risk-sim__field"><span>{label}</span>
    <select value={value || ''} onChange={e => onChange(e.target.value)}>
      <option value="">변경 없음</option>
      {items.map(item => <option key={item.id} value={item.id}>
        {item.reference} · {item.date} · {unit === 'KRW' ? fmtWon(item.amount) : fmtNum(item.quantity) + ' ' + unit}
      </option>)}
    </select>
  </label>
}

function Parts({ parts, onChange, amountKey, unit }) {
  function setPart(index, values) {
    onChange(parts.map((item, i) => i === index ? { ...item, ...values } : item))
  }
  return <div className="risk-sim__parts">
    {parts.map((item, index) => <div className="risk-sim__pair" key={index}>
      {amountKey === 'amount' ? <Amount label={`금액 ${index + 1} (원)`} value={item.amount} onChange={amount => setPart(index, { amount })} />
        : <Input label={`수량 ${index + 1} (${unit})`} type="number" min="0" step="any" value={item.quantity}
            onChange={quantity => setPart(index, { quantity })} />}
      <Input label={`예정일 ${index + 1}`} type="date" value={item.date} onChange={date => setPart(index, { date })} />
    </div>)}
    <div className="risk-sim__part-actions">
      <button type="button" disabled={parts.length >= 8} onClick={() => onChange([...parts, {}])}>일정 추가</button>
      <button type="button" disabled={parts.length <= (amountKey === 'amount' ? 2 : 1)} onClick={() => onChange(parts.slice(0, -1))}>마지막 일정 제거</button>
    </div>
  </div>
}

function CashFields({ data, draft, update }) {
  const choices = data.options
  const displayedPlan = choices.capex_plan.find(item => item.id === draft.capex_id) || choices.capex_plan[0]
  return <>
    {choices.capex_plan.length > 0 && <div className="risk-sim__presets">
      <button type="button" onClick={() => update({ capex_id: choices.capex_plan[0].id, capex_mode: 'execute' })}>설비투자 정상 집행</button>
      <button type="button" onClick={() => update({ capex_id: choices.capex_plan[0].id, capex_mode: 'hold' })}>투자 보류</button>
    </div>}
    <h3>추가 자금 조달</h3>
    <Amount label="조달 금액 (원)" value={draft.funding_amount} onChange={funding_amount => update({ funding_amount })} />
    <Input label="확보 예정일" type="date" max={data.to} value={draft.funding_date} onChange={funding_date => update({ funding_date })} />
    <h3>설비투자</h3>
    {displayedPlan && <p className="risk-sim__muted">기존 계획 {fmtWon(displayedPlan.amount)} · {displayedPlan.date}</p>}
    <Pick items={choices.capex_plan} value={draft.capex_id} onChange={capex_id => {
      const plan = choices.capex_plan.find(item => item.id === capex_id)
      update({ capex_id, capex_date: plan?.date, capex_parts: [{ date: plan?.date }, {}] })
    }} label="변경할 투자 계획" unit="KRW" />
    {draft.capex_id && <>
      <label className="risk-sim__field">집행 방식
        <select value={draft.capex_mode} onChange={e => update({ capex_mode: e.target.value })}>
          <option value="execute">예정대로 집행</option><option value="hold">보류</option>
          <option value="move">날짜 변경</option><option value="split">분할 지급</option>
        </select>
      </label>
      {draft.capex_mode === 'move' && <Input label="변경 지급일" type="date" value={draft.capex_date} onChange={capex_date => update({ capex_date })} />}
      {draft.capex_mode === 'split' && <Parts parts={draft.capex_parts} onChange={capex_parts => update({ capex_parts })} amountKey="amount" />}
    </>}
    <details><summary>수금 및 지급 일정 변경</summary>
      {[['collection', 'receivable', '매출채권'], ['payment', 'payable', '매입채무·예정 지급']].map(([key, option, title]) =>
        <div key={key}>
          <Pick items={choices[option]} value={draft[key + '_id']} onChange={id => update({
            [key + '_id']: id, [key + '_date']: choices[option].find(item => item.id === id)?.date,
          })}
            label={title + ' · 기존 일정'} unit="KRW" />
          {draft[key + '_id'] && <Input label="변경일" type="date" value={draft[key + '_date']}
            onChange={date => update({ [key + '_date']: date })} />}
        </div>)}
    </details>
  </>
}

function InventoryFields({ data, draft, update, onMaterial, onScope }) {
  const displayedReceipt = data.options.receipts.find(item => item.id === draft.receipt_id) || data.options.receipts[0]
  return <>
    <label className="risk-sim__field">원자재
      <select value={data.options.material_id} onChange={e => onMaterial(e.target.value)}>
        {data.options.materials.map(item => <option key={item.id} value={item.id}>{item.name || item.id}</option>)}
      </select>
    </label>
    <label className="risk-sim__field">생산계획 범위
      <select value={data.options.scope} onChange={e => onScope(e.target.value)}>
        <option value="all_planned">확정 및 전체 계획</option><option value="confirmed">확정 주문에 연결된 계획만</option>
      </select>
    </label>
    <h3>기존 발주분</h3>
    {displayedReceipt && <p className="risk-sim__muted">입고 예정 {fmtNum(displayedReceipt.quantity)} {data.unit} · {displayedReceipt.date}</p>}
    <Pick items={data.options.receipts} value={draft.receipt_id} onChange={receipt_id => {
      const receipt = data.options.receipts.find(item => item.id === receipt_id)
      update({ receipt_id, receipt_parts: [{ date: receipt?.date, quantity: receipt?.quantity }] })
    }}
      label="입고 예정 건 · 기존 일정" unit={data.unit} />
    {draft.receipt_id && <Parts parts={draft.receipt_parts} onChange={receipt_parts => update({ receipt_parts })} amountKey="quantity" unit={data.unit} />}
    <h3>추가 구매</h3>
    <Input label={`추가 수량 (${data.unit})`} type="number" min="0" step="any" value={draft.purchase_quantity}
      onChange={purchase_quantity => update({ purchase_quantity })} />
    <Input label="추가 입고일" type="date" max={data.to} value={draft.purchase_date} onChange={purchase_date => update({ purchase_date })} />
  </>
}

function ExternalFields({ data, draft, update, presets }) {
  return <>
    <div className="risk-sim__presets">{presets.map(item => <button type="button" key={item.name}
      onClick={() => update({ ...Object.fromEntries(shocks.map(([key]) => [key, 0])), ...item.params })}>{item.name}</button>)}</div>
    {shocks.map(([key, label, unit]) => <div className="risk-sim__shock" key={key}>
      <Input type="number" label={`${label} (${unit})`} min="-100" max="100" step="any" value={draft[key] ?? 0}
        onChange={value => update({ [key]: value })} />
      <input type="range" aria-label={label + ' 슬라이더'} min={Math.min(-15, Number(draft[key] || 0))}
        max={Math.max(15, Number(draft[key] || 0))} step=".05" value={draft[key] || 0}
        onChange={e => update({ [key]: e.target.value })} />
    </div>)}
    <details open><summary>적용 기간 및 노출 기준</summary>
      <Input label="적용 기간 (개월)" type="number" min="1" max="12" value={draft.months} onChange={months => update({ months })} />
      {bases.map(([key, label]) => <Amount key={key} label={label + ' (원)'} value={draft[key]}
        onChange={value => update({ [key]: value })} placeholder={data.options.defaults[key] ?? '가정값 입력'}
        hint={draft[key] ? '사용자 가정' : data.base_sources[key] + (data.options.defaults[key] != null ? ' · ' + fmtWon(data.options.defaults[key]) : '')} />)}
    </details>
  </>
}

function formatMetric(value, key, unit, threshold) {
  if (value == null) {
    if (key === 'first_shortage') return '기간 내 없음'
    if (key === 'first_below_threshold' && threshold != null) return '기간 내 없음'
    return '자료 없음'
  }
  if (typeof value === 'boolean') return value ? '미달' : '충족'
  if (typeof value === 'string') return value
  return unit === 'KRW' ? fmtWon(value) : fmtNum(value) + ' ' + unit
}

function Results({ data, compared }) {
  if (data.status === 'unavailable') return <Card className="risk-sim__panel">
    <h2>기준 전망을 표시할 수 없습니다</h2><p className="risk-sim__muted">{data.reason}</p>
  </Card>
  const metrics = metricGroups[data.kind]
  const money = data.unit === 'KRW'
  const format = (value, key) => formatMetric(value, key, data.unit, data.threshold)
  const chart = data.series?.map(row => ({ ...row, time: Date.parse(row.date) }))
  const amountLabel = value => money ? fmtWon(value) : fmtNum(value) + ' ' + data.unit
  const lineColor = '#6366B8'
  return <>
    <Card className="risk-sim__panel">
      <div className="risk-sim__result-title">
        <div><h2>{compared ? '기준 대비 변경 결과' : '기준 전망'}</h2>
          <p className="risk-sim__muted">{data.kind === 'external' ? '변동률 0%가 비교 기준입니다.' : '기준일 원천 자료로 계산한 13주 전망입니다.'}</p></div>
        {data.severity && <Badge tone={['위험', '심각'].includes(data.severity) ? 'red' : 'amber'}>내부 기준 · {data.severity}</Badge>}
      </div>
      <div className="risk-sim__kpis">
        {metrics.slice(0, 4).map(([key, label]) => <div key={key} data-risk={(key === 'minimum' && data.changed[key] < 0) || key === 'required_liquidity' && data.changed[key] > 0}>
          <span>{label}</span><strong>{format(data.changed[key], key)}</strong>
          {compared && <small>기준 {format(data.baseline[key], key)}</small>}
        </div>)}
      </div>
    </Card>
    <Card className="risk-sim__panel">
      <h2>{data.kind === 'cash' ? '일별 현금흐름 전망' : data.kind === 'inventory' ? '재고 수량 전망' : '요인별 손익 변화'}</h2>
      <div className="risk-sim__chart">
        <ResponsiveContainer width="100%" height="100%">
          {chart ? <LineChart data={chart} margin={{ left: 8, right: 15, top: 12, bottom: 10 }}>
            <CartesianGrid stroke="#e8edf5" vertical={false} />
            <XAxis dataKey="time" type="number" scale="time" domain={['dataMin', 'dataMax']} tickFormatter={n => new Date(n).toISOString().slice(5, 10)} minTickGap={32} />
            <YAxis tickFormatter={amountLabel} width={80} />
            <Tooltip labelFormatter={n => new Date(n).toISOString().slice(0, 10)} formatter={amountLabel} />
            <Legend />
            <ReferenceLine y={0} stroke="#9aa5b6" ifOverflow="extendDomain" label={{ value: money ? '현금 0원' : '재고 0', position: 'insideTopRight', fontSize: 10 }} />
            {data.threshold != null && <ReferenceLine y={data.threshold} stroke="#b78131" strokeDasharray="5 4" ifOverflow="extendDomain"
              label={{ value: money ? '최소 운영자금' : '안전재고', position: 'insideTopRight', fill: '#805913', fontSize: 10 }} />}
            <Line type="stepAfter" dataKey="baseline" name="기준 전망" dot={false} stroke="#8a98ad" strokeWidth={2} isAnimationActive={false} />
            {compared && <Line type="stepAfter" dataKey="changed" name="변경 전망" dot={false} stroke={lineColor} strokeWidth={2} isAnimationActive={false} />}
          </LineChart> : <BarChart data={metrics.slice(1).map(([key, label]) => ({ name: label, impact: data.changed[key] }))}>
            <CartesianGrid stroke="#e8edf5" vertical={false} /><XAxis dataKey="name" fontSize={11} />
            <YAxis tickFormatter={amountLabel} width={80} /><Tooltip formatter={amountLabel} />
            <ReferenceLine y={0} stroke="#9aa5b6" /><Bar dataKey="impact" name="손익 영향" fill={lineColor} />
          </BarChart>}
        </ResponsiveContainer>
      </div>
    </Card>
    <Card className="risk-sim__panel risk-sim__detail">
      <details><summary>주요 지표 비교</summary>
      <div className="risk-sim__table"><table><thead><tr><th scope="col">지표</th><th scope="col">기준</th>
        {compared && <><th scope="col">변경</th><th scope="col">증감</th></>}
      </tr></thead><tbody>
        {metrics.map(([key, label]) => {
          const delta = data.deltas[key]
          return <tr key={key}><th scope="row">{label}</th><td>{format(data.baseline[key], key)}</td>
            {compared && <><td>{format(data.changed[key], key)}</td><td>{delta != null ? (delta > 0 ? '+' : '') + format(delta, key) : '—'}</td></>}
          </tr>
        })}
      </tbody></table></div>
      </details>
    </Card>
    {data.status === 'partial' && <p className="risk-sim__notice">일부 노출 기준이 없어 해당 손익과 합계를 계산할 수 없습니다.</p>}
    <Card className="risk-sim__panel risk-sim__detail">
      <details><summary>변경 가정 및 계산 근거</summary>
      {data.changes?.length > 0 && <ul className="risk-sim__changes">{data.changes.map((change, index) =>
        <li key={index}><strong>{change.label}{change.reference ? ' · ' + change.reference : ''}</strong>
          <div>{change.before.length ? change.before.map(row => row.date + ' / ' + amountLabel(row.amount ?? row.quantity)).join(', ') : '기준 전망 미포함'}
            {' → '}{change.after.length ? change.after.map(row => row.date + ' / ' + amountLabel(row.amount ?? row.quantity)).join(', ') : '보류'}</div></li>)}</ul>}
      {data.kind === 'external' && <ul className="risk-sim__changes">
        {shocks.map(([key, label, unit]) => <li key={key}>{label} {data.inputs[key]}{unit}</li>)}
        {bases.map(([key, label]) => <li key={key}>{label} · {format(data.bases[key], key)} · {data.base_sources[key]}</li>)}
        <li>순외화 노출 {format(data.net_fx, 'net_fx')} · 변동비율 {fmtNum(data.variable_ratio * 100)}%</li>
      </ul>}
      {data.purchase_cost && <p>추가 구매 참고액 {fmtNum(data.purchase_cost.amount)} {data.purchase_cost.currency}
        {' · '}기준 단가 {fmtNum(data.purchase_cost.unit_price)} {data.purchase_cost.currency}/{data.unit}
        {' · '}{data.purchase_cost.date} {data.purchase_cost.reference}</p>}
      {data.inputs.purchase && !data.purchase_cost && <p>동일 단위의 확인된 거래 단가가 없어 구매 비용을 산출하지 않았습니다.</p>}
      <ul className="risk-sim__notes">{data.limitations.map(item => <li key={item}>{item}</li>)}</ul>
      </details>
    </Card>
  </>
}
