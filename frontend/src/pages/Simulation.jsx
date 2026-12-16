import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, fmtAmount, fmtDate, fmtNum, fmtPair, fmtWon } from '../api'
import { useAuth } from '../auth'
import { Badge, Card, ErrorBox, Loading } from '../components/ui'
import DecisionLink from '../components/DecisionLink'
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
const moneyUnits = { 원: 0, 만원: 4, 억원: 8 }
function wonInput(value, label) {
  const raw = String(required(value, label))
  const amount = Number(raw)
  if (!/^\d+$/.test(raw) || !Number.isSafeInteger(amount) || amount > 1e14) {
    throw new Error(label + '은(는) 원 단위까지 정확하게 입력하세요.')
  }
  return amount
}
const displayMoney = fmtAmount

function validateResult(data, kind) {
  const validKind = data && Object.hasOwn(tabs, data.kind) && (!kind || data.kind === kind)
  if (validKind && data.status === 'unavailable' && typeof data.reason === 'string') return data
  if (validKind && data.kind === 'inventory' && data.status === 'selection_required' && Array.isArray(data.choices)) return data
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

function draftFromInputs(inputs, targets) {
  if (!inputs) return targets ? { ...emptyDraft(), ...targets, capex_mode: '' } : emptyDraft()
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
    const dateChange = key => draft[key + '_id'] && draft[key + '_date'] ? {
      id: draft[key + '_id'], date: draft[key + '_date'],
    } : null
    if (draft.funding_amount || draft.funding_date) inputs.financing = {
      amount: wonInput(draft.funding_amount, '조달 금액'), date: required(draft.funding_date, '조달일'),
    }
    if (draft.capex_id && draft.capex_mode) {
      inputs.capex = { id: draft.capex_id, mode: draft.capex_mode }
      if (draft.capex_mode === 'move') inputs.capex.date = required(draft.capex_date, '변경 지급일')
      if (draft.capex_mode === 'split') inputs.capex.payments = draft.capex_parts.map(part => ({
        amount: wonInput(part.amount, '분할 금액'), date: required(part.date, '분할 지급일'),
      }))
    }
    inputs.collection = dateChange('collection')
    inputs.payment = dateChange('payment')
  } else if (kind === 'inventory') {
    inputs.material_id = baseline.options.material_id
    inputs.scope = baseline.options.scope
    if (draft.receipt_id && draft.receipt_parts.some(part => part.date || part.quantity)) inputs.receipt = { id: draft.receipt_id, parts: draft.receipt_parts.map(part => ({
      quantity: required(part.quantity, '입고 수량'), date: required(part.date, '입고 예정일'),
    })) }
    if (draft.purchase_quantity || draft.purchase_date) inputs.purchase = {
      quantity: required(draft.purchase_quantity, '추가 구매량'), date: required(draft.purchase_date, '추가 입고일'),
    }
  } else {
    inputs.months = Number(required(draft.months, '적용 기간'))
    for (const [key] of shocks) inputs[key] = optionalNumber(draft[key]) ?? 0
    for (const [key, label] of bases) inputs[key] = draft[key] == null || draft[key] === '' ? null : wonInput(draft[key], label)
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
      setDraft(draftFromInputs(verified.initial_inputs, verified.initial_targets))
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
  const reset = () => { setDraft(draftFromInputs(null, baseline?.initial_targets)); setError('') }
  const activeResult = result?.url === baselineUrl ? result.data : null
  const resultData = archived || (openingSaved ? null : activeResult || baseline)
  const strategy = resultData?.strategy || baseline?.strategy
  const dirty = !archived && activeResult && JSON.stringify(draft) !== lastDraft
  const returnPath = meetingId ? '/app/analysis?tab=room&meeting_id=' + encodeURIComponent(meetingId) : null
  const attachedAlready = Boolean(resultData?.meeting_ids?.includes(Number(meetingId)))
  const attachable = Boolean(returnPath && resultData?.id && !attachedAlready
    && (resultData.strategy?.meeting_id == null || resultData.strategy.meeting_id === Number(meetingId)))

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
      navigate(returnPath, { state: { meetingId: Number(meetingId), attachedSimulationId: resultData.id } })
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
    {/* 실행·저장된 결과가 있으면 복귀 버튼은 하단 첨부 영역으로 이동한다(중복 링크 제거). */}
    {(returnPath || resultData?.id) && <div className="risk-sim__actions risk-sim__actions--top">
      {returnPath && !resultData?.id && <Link className="risk-sim__secondary" to={returnPath}>회의실로 돌아가기</Link>}
      {resultData?.id && !dirty && !returnPath && <DecisionLink simulationId={resultData.id}/>}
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
          {archived ? <>
            <p className="risk-sim__muted">저장 시점의 시나리오 조건입니다(읽기 전용). 새 조건은 분류를 다시 선택해 실행할 수 있습니다.</p>
            <SavedConditions data={archived} />
          </>
            : loading ? <Loading /> : baseline?.status === 'selection_required'
              ? <label className="risk-sim__field">검토할 원자재
                <select value="" onChange={event => setMaterial(event.target.value)}>
                  <option value="" disabled>대상을 선택하세요</option>
                  {baseline.choices.map(item => <option key={item.id} value={item.id}>{item.name || item.id}</option>)}
                </select>
              </label> : baseline?.status === 'available' && <fieldset disabled={running}>
              {baseline.recommendation_reason && <p className="risk-sim__notice"><strong>AI 추천 가정</strong> · {baseline.recommendation_reason}</p>}
              {kind === 'cash' && <CashFields data={baseline} draft={draft} update={update} />}
              {kind === 'inventory' && <InventoryFields data={baseline} draft={draft} update={update}
                onMaterial={value => { setMaterial(value); reset() }}
                onScope={value => { setMaterial(baseline.options.material_id); setScope(value); reset() }} />}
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
        {returnPath && resultData?.id && <Card className="risk-sim__panel risk-sim__attach">
          {attachedAlready ? <>
            <h2>결과 확인 완료</h2>
            <p className="risk-sim__muted">현재 회의에 첨부된 시뮬레이션입니다.</p>
            <div className="risk-sim__actions">
              <Link className="risk-sim__primary risk-sim__primary--link" to={returnPath}>회의실로 돌아가기</Link>
            </div>
          </> : <>
            <h2>{attachable ? '시뮬레이션 완료' : '결과 확인 완료'}</h2>
            <p className="risk-sim__muted">{attachable
              ? '계산 결과를 현재 경영전략 회의에 첨부하여 AI와 추가 검토할 수 있습니다.'
              : '이 결과는 다른 회의의 조건으로 계산되어 현재 회의에 첨부할 수 없습니다.'}</p>
            {dirty && <p className="risk-sim__notice">입력 조건이 변경되었습니다. 다시 실행한 뒤 첨부하세요 — 이전 결과를 현재 조건의 결과로 첨부할 수 없습니다.</p>}
            <div className="risk-sim__actions">
              {attachable && <button type="button" className="risk-sim__primary"
                disabled={!canSave || running || dirty} onClick={attachToMeeting}>결과 첨부 · 회의실로 돌아가기</button>}
              <Link className="risk-sim__secondary" to={returnPath}>{attachable ? '첨부 없이 돌아가기' : '회의실로 돌아가기'}</Link>
            </div>
          </>}
        </Card>}
      </section>
    </div>
  </section>
}

// 저장된 시뮬레이션의 입력 조건을 읽기 전용으로 표시한다 — 저장 데이터에 없는 값은 만들지 않는다.
function SavedConditions({ data }) {
  const inputs = data.inputs || {}
  const options = data.options || {}
  const find = (list, id) => (list || []).find(item => item.id === id)
  const money = v => v == null ? null : displayMoney(v)
  const rows = []
  if (data.kind === 'cash') {
    if (inputs.financing && (inputs.financing.amount != null || inputs.financing.date)) {
      rows.push(['추가 자금 조달', [money(inputs.financing.amount),
        inputs.financing.date && '확보 예정일 ' + inputs.financing.date].filter(Boolean).join(' · ')])
    }
    if (inputs.capex) {
      const plan = find(options.capex_plan, inputs.capex.id)
      const mode = { execute: '예정대로 집행', hold: '보류', move: '날짜 변경', split: '분할 지급' }[inputs.capex.mode] || inputs.capex.mode
      const detail = inputs.capex.mode === 'move' && inputs.capex.date ? ' → ' + inputs.capex.date
        : inputs.capex.mode === 'split' && inputs.capex.payments?.length
          ? ' → ' + inputs.capex.payments.map(part => (part.date || '미정') + ' / ' + money(part.amount)).join(', ') : ''
      rows.push(['설비투자', [plan ? [plan.reference || plan.id, money(plan.amount), plan.date].filter(Boolean).join(' · ') : inputs.capex.id,
        mode + detail].filter(Boolean).join(' · ')])
    }
    rows.push(['수금 및 지급 일정', [inputs.collection && `매출채권 ${inputs.collection.id} → ${inputs.collection.date}`,
      inputs.payment && `매입채무·지급 ${inputs.payment.id} → ${inputs.payment.date}`].filter(Boolean).join(' · ') || '변경 없음'])
  } else if (data.kind === 'inventory') {
    const material = find(options.materials, inputs.material_id)
    if (inputs.material_id) rows.push(['원자재', material?.name || inputs.material_id])
    if (inputs.scope) rows.push(['생산계획 범위', inputs.scope === 'confirmed' ? '확정 주문에 연결된 계획만' : '확정 및 전체 계획'])
    if (inputs.receipt) {
      const receipt = find(options.receipts, inputs.receipt.id)
      rows.push(['기존 발주분 조정', [receipt?.reference || receipt?.id || inputs.receipt.id,
        (inputs.receipt.parts || []).map(part => (part.date || '미정') + ' / ' + fmtNum(part.quantity) + ' ' + (data.unit || '')).join(', ')]
        .filter(Boolean).join(' · ')])
    }
    if (inputs.purchase) rows.push(['추가 구매', fmtNum(inputs.purchase.quantity) + ' ' + (data.unit || '')
      + (inputs.purchase.date ? ' · 입고 ' + inputs.purchase.date : '')])
  } else {
    if (inputs.months) rows.push(['적용 기간', inputs.months + '개월'])
    for (const [key, label, unit] of shocks) {
      if (Number(inputs[key])) rows.push([label, inputs[key] + unit])
    }
    for (const [key, label] of bases) {
      if (inputs[key] != null && inputs[key] !== '') rows.push([label + ' · 변경 가정', money(inputs[key])])
    }
  }
  return rows.length ? <dl className="risk-sim__conditions">
    {rows.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
  </dl> : <p className="risk-sim__muted">저장된 입력 조건이 없습니다.</p>
}

function Input({ label, value, onChange, hint, ...props }) {
  return <label className="risk-sim__field"><span>{label}</span>
    <input value={value ?? ''} onChange={e => onChange(e.target.value)} {...props} />
    {hint && <small>{hint}</small>}
  </label>
}

function Amount({ label, value, onChange, placeholder, hint }) {
  const [unit, setUnit] = useState('원')
  const [editing, setEditing] = useState(null)
  const digits = moneyUnits[unit]
  const invalid = value === 'invalid'
  const displayed = value == null || value === '' || invalid ? '' : Number(value).toLocaleString('ko-KR', { maximumFractionDigits: 0 })
  const inUnit = displayed && (Number(value) / 10 ** digits).toLocaleString('ko-KR', { maximumFractionDigits: digits })
  return <div className="risk-sim__amount">
    <Input label={label.replace(/ \(원\)$/, '')} inputMode="decimal" value={editing ?? inUnit}
      placeholder={typeof placeholder === 'number' ? String(placeholder / 10 ** digits) : placeholder}
      aria-invalid={invalid}
      onBlur={() => { if (!invalid) setEditing(null) }}
      onChange={raw => {
        setEditing(raw)
        const stripped = raw.replace(/,/g, '').trim()
        const match = /^(\d+)(?:\.(\d*))?$/.exec(stripped)
        onChange(!stripped ? '' : match && (match[2]?.length || 0) <= digits
          ? (match[1] + (match[2] || '').padEnd(digits, '0')).replace(/^0+(?=\d)/, '') : 'invalid')
      }}
      hint={invalid ? '원보다 작은 단위는 입력할 수 없습니다.' : [hint, displayed && displayed + '원'].filter(Boolean).join(' · ')} />
    <label className="risk-sim__field"><span>단위</span><select aria-label={label + ' 입력 단위'} value={unit}
      onChange={event => { setEditing(null); setUnit(event.target.value) }}>
      {Object.keys(moneyUnits).map(key => <option key={key}>{key}</option>)}
    </select></label>
  </div>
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
  const displayedPlan = choices.capex_plan.find(item => item.id === draft.capex_id) ||
    (!data.strategy && choices.capex_plan.length === 1 ? choices.capex_plan[0] : null)
  return <>
    <p className="risk-sim__source">기업 기준 · 보유 현금 {data.baseline.opening != null ? displayMoney(data.baseline.opening) : '자료 없음'}
      {' · '}최소 운영자금 {data.threshold != null ? displayMoney(data.threshold) : '자료 없음'}</p>
    {displayedPlan && <div className="risk-sim__presets">
      <button type="button" onClick={() => update({ capex_id: displayedPlan.id, capex_mode: 'execute' })}>설비투자 정상 집행</button>
      <button type="button" onClick={() => update({ capex_id: displayedPlan.id, capex_mode: 'hold' })}>투자 보류</button>
    </div>}
    <h3>추가 자금 조달</h3>
    <Amount label="조달 금액 (원)" value={draft.funding_amount} onChange={funding_amount => update({ funding_amount })} />
    <Input label="확보 예정일" type="date" max={data.to} value={draft.funding_date} onChange={funding_date => update({ funding_date })} />
    <h3>설비투자</h3>
    {displayedPlan && <p className="risk-sim__source">기존 계획 {displayMoney(displayedPlan.amount)} · {displayedPlan.date}</p>}
    <Pick items={choices.capex_plan} value={draft.capex_id} onChange={capex_id => {
      const plan = choices.capex_plan.find(item => item.id === capex_id)
      update({ capex_id, capex_date: plan?.date, capex_parts: [{ date: plan?.date }, {}] })
    }} label="변경할 투자 계획" unit="KRW" />
    {draft.capex_id && <>
      <label className="risk-sim__field">집행 방식
        <select value={draft.capex_mode} onChange={e => update({ capex_mode: e.target.value })}>
          <option value="">변경 가정 선택</option>
          <option value="execute">예정대로 집행</option><option value="hold">보류</option>
          <option value="move">날짜 변경</option><option value="split">분할 지급</option>
        </select>
      </label>
      {draft.capex_mode === 'move' && <Input label="변경 지급일" type="date" value={draft.capex_date} onChange={capex_date => update({ capex_date })} />}
      {draft.capex_mode === 'split' && <Parts parts={draft.capex_parts} onChange={capex_parts => update({ capex_parts })} amountKey="amount" />}
    </>}
    <details open={draft.collection_id || draft.payment_id ? true : undefined}><summary>수금 및 지급 일정 변경</summary>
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
  const displayedReceipt = data.options.receipts.find(item => item.id === draft.receipt_id)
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
    {displayedReceipt && <p className="risk-sim__source">기존 입고 예정 {fmtNum(displayedReceipt.quantity)} {data.unit} · {displayedReceipt.date}</p>}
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
        hint={draft[key] != null && draft[key] !== '' ? '변경 가정' : data.base_sources[key] + (data.options.defaults[key] != null
          ? ' · ' + displayMoney(data.options.defaults[key]) : ' · 기준 자료 미확보. 해당 변동을 계산하려면 가정값이 필요합니다.')} />)}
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
  return unit === 'KRW' ? displayMoney(value) : fmtNum(value, 2) + ' ' + unit
}

// 지표 의미를 반영한 개선/악화 판정 — 숫자 증가를 개선으로 보지 않는다.
// tone: improve(정상색) / worse(위험색) / same(중립)
function metricDelta(data, key, format) {
  const before = data.baseline[key], after = data.changed[key]
  if (key === 'first_shortage' || key === 'first_below_threshold') {
    if (before && !after) return { text: '기간 내 해소', tone: 'improve' }
    if (!before && after) return { text: '새로 발생', tone: 'worse' }
    if (before && after) {
      const days = Math.round((Date.parse(after) - Date.parse(before)) / 86400000)
      return days ? { text: Math.abs(days) + (days > 0 ? '일 늦어짐' : '일 앞당겨짐'), tone: days > 0 ? 'worse' : 'improve' }
        : { text: '', tone: 'same' }
    }
  }
  if (key === 'below_safety' && before !== after) {
    return after ? { text: '미달 발생', tone: 'worse' } : { text: '미달 해소', tone: 'improve' }
  }
  const delta = data.deltas[key]
  if (delta == null || delta === 0) return { text: '', tone: 'same' }
  // 비용·부족량 지표는 감소가 개선이다.
  const improve = ['required_liquidity', 'maximum_shortage'].includes(key) ? delta < 0 : delta > 0
  if (key === 'required_liquidity' && before > 0 && after === 0) return { text: '추가 필요액 해소', tone: 'improve' }
  return { text: (improve ? '개선 ' : '악화 ') + format(Math.abs(delta)), tone: improve ? 'improve' : 'worse' }
}

function Results({ data, compared }) {
  if (data.status === 'unavailable') return <Card className="risk-sim__panel">
    <h2>기준 전망을 표시할 수 없습니다</h2><p className="risk-sim__muted">{data.reason}</p>
  </Card>
  if (data.status === 'selection_required') return <Card className="risk-sim__panel">
    <h2>원자재 선택 필요</h2><p>저장된 전략 근거에서 자재를 하나로 확인할 수 없습니다. 검토할 원자재를 선택하세요.</p>
  </Card>
  const metrics = metricGroups[data.kind]
  const money = data.unit === 'KRW'
  const format = (value, key) => formatMetric(value, key, data.unit, data.threshold)
  const chart = data.series?.map(row => ({ ...row, time: Date.parse(row.date) }))
  const amountLabel = value => money ? displayMoney(value) : fmtNum(value, 2) + ' ' + data.unit
  const noShocks = data.kind === 'external' && shocks.every(([key]) => Number(data.inputs[key] || 0) === 0)
  const risk = data.kind === 'inventory' && data.changed.below_safety ? '변경 전망에서 안전재고 미달이 남아 있습니다.'
    : data.kind === 'cash' && data.changed.first_shortage ? '현금 부족 전망 · 최초 ' + data.changed.first_shortage
      : data.kind === 'cash' && data.changed.first_below_threshold ? '최소 운영자금 미달 전망 · 최초 ' + data.changed.first_below_threshold
        : data.kind === 'external' && data.changed.net < 0 ? '변경 가정에서 순손실 영향이 예상됩니다.' : null
  const lineColor = '#6366B8'
  return <>
    <Card className="risk-sim__panel">
      <div className="risk-sim__result-title">
        <div><h2>{compared ? '기준 대비 변경 결과' : '기준 전망'}</h2>
          <p className="risk-sim__muted">{data.kind === 'external' ? '변동률 0%가 비교 기준입니다.' : '기준일 원천 자료로 계산한 13주 전망입니다.'}</p></div>
        {data.severity && <Badge tone={['위험', '심각'].includes(data.severity) ? 'red' : 'amber'}>내부 기준 · {data.severity}</Badge>}
      </div>
      {risk && <p className="risk-sim__notice">{risk}</p>}
      <div className="risk-sim__kpis">
        {metrics.slice(0, 4).map(([key, label]) => {
          // 변경 전후는 같은 단위로 비교한다(예: -0.72억원 → 10.28억원).
          const pair = money && typeof data.baseline[key] === 'number' && typeof data.changed[key] === 'number'
            ? fmtPair(data.baseline[key], data.changed[key]) : null
          const delta = metricDelta(data, key, pair ? pair.fmt : amountLabel)
          return <div key={key} data-risk={(key === 'minimum' && data.changed[key] < 0) || key === 'required_liquidity' && data.changed[key] > 0}>
            <span>{label}</span>
            {compared
              ? <><strong>{pair ? pair.text : format(data.baseline[key], key) + ' → ' + format(data.changed[key], key)}</strong>
                <small data-tone={delta.tone}>{delta.text || '변동 없음'}</small></>
              : <strong>{format(data.changed[key], key)}</strong>}
          </div>
        })}
      </div>
    </Card>
    <Card className="risk-sim__panel">
      <h2>{data.kind === 'cash' ? '일별 현금흐름 전망' : data.kind === 'inventory' ? '재고 수량 전망' : '요인별 손익 변화'}</h2>
      {noShocks ? <p className="risk-sim__muted">적용된 외부환경 변동률이 없습니다.</p> : <div className="risk-sim__chart">
        <ResponsiveContainer width="100%" height="100%">
          {chart ? <LineChart data={chart} margin={{ left: 8, right: 15, top: 12, bottom: 10 }}>
            <CartesianGrid stroke="#e8edf5" vertical={false} />
            <XAxis dataKey="time" type="number" scale="time" domain={['dataMin', 'dataMax']} tickFormatter={n => new Date(n).toISOString().slice(5, 10)} minTickGap={32} />
            <YAxis tickFormatter={amountLabel} width={80} />
            <Tooltip labelFormatter={n => new Date(n).toISOString().slice(0, 10)} formatter={amountLabel} />
            <Legend />
            <ReferenceLine y={0} stroke="#9f5148" strokeWidth={1.5} ifOverflow="extendDomain" label={{ value: money ? '현금 0원' : '재고 0', position: 'insideBottomRight', fontSize: 11, fill: '#9f5148' }} />
            {data.threshold != null && data.threshold !== 0 && <ReferenceLine y={data.threshold} stroke="#95671f" strokeWidth={1.5} strokeDasharray="5 4" ifOverflow="extendDomain"
              label={{ value: (money ? '최소 운영자금 ' : '안전재고 ') + amountLabel(data.threshold), position: 'insideTopRight', fill: '#805913', fontSize: 11 }} />}
            <Line type="stepAfter" dataKey="baseline" name="기준 전망" dot={false} stroke="#8a98ad" strokeWidth={2} isAnimationActive={false} />
            {compared && <Line type="stepAfter" dataKey="changed" name="변경 전망" dot={false} stroke={lineColor} strokeWidth={2} isAnimationActive={false} />}
          </LineChart> : <BarChart data={metrics.slice(1).map(([key, label]) => ({ name: label, impact: data.changed[key] }))}>
            <CartesianGrid stroke="#e8edf5" vertical={false} /><XAxis dataKey="name" fontSize={11} />
            <YAxis tickFormatter={amountLabel} width={80} /><Tooltip formatter={amountLabel} />
            <ReferenceLine y={0} stroke="#9aa5b6" /><Bar dataKey="impact" name="손익 영향" fill={lineColor} />
          </BarChart>}
        </ResponsiveContainer>
      </div>}
    </Card>
    <Card className="risk-sim__panel risk-sim__detail">
      <details><summary>주요 지표 비교</summary>
      <div className="risk-sim__table"><table><thead><tr><th scope="col">지표</th><th scope="col">기준</th>
        {compared && <><th scope="col">변경</th><th scope="col">증감</th></>}
      </tr></thead><tbody>
        {metrics.map(([key, label]) => {
          const delta = data.deltas[key]
          const pair = money && typeof data.baseline[key] === 'number' && typeof data.changed[key] === 'number'
            ? fmtPair(data.baseline[key], data.changed[key]) : null
          const cell = value => pair ? pair.fmt(value) : format(value, key)
          return <tr key={key}><th scope="row">{label}</th><td>{cell(data.baseline[key])}</td>
            {compared && <><td>{cell(data.changed[key])}</td><td>{delta != null ? (delta > 0 ? '+' : '') + cell(delta) : '—'}</td></>}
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
