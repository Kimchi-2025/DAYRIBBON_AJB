import React, { useEffect, useRef, useState } from 'react'
import { api, fmtNum, fmtWon, uploadFinancialFile } from '../api'
import { useAuth } from '../auth'
import { Badge, Card, EmptyState, ErrorBox, Loading, SectionTitle } from '../components/ui'

const KINDS = {
  financial_monthly: {
    label: '월별 재무',
    fields: [
      ['revenue', '매출', 'money', true], ['operating_profit', '영업이익', 'money', true],
      ['raw_material_cost', '원자재비', 'money'], ['labor_cost', '인건비', 'money'],
      ['other_cost', '기타비용', 'money'], ['export_amount', '원화 환산 수출액', 'money'],
      ['import_amount', '원화 환산 수입액', 'money'], ['fx_avg_rate', '월평균 원/달러 환율', 'number'],
      ['net_income', '순이익', 'money', false, true],
      ['assets', '자산총계', 'money', false, true],
      ['liabilities', '부채총계', 'money', false, true],
      ['inventory', '재고자산', 'money', false, true],
      ['borrowings', '차입금', 'money', false, true],
      ['current_assets', '유동자산', 'money', false, true],
      ['current_liabilities', '유동부채', 'money', false, true],
    ],
  },
  product_monthly: {
    label: '제품별 실적', identity: 'product_name',
    fields: [['product_name', '제품명', 'text', true], ['revenue', '매출', 'money', true], ['cost', '원가', 'money', true]],
  },
  customer_monthly: {
    label: '거래처별 실적', identity: 'customer_name',
    fields: [['customer_name', '거래처명', 'text', true], ['country', '국가', 'text'], ['revenue', '매출', 'money', true]],
  },
  material_purchase: {
    label: '원자재 구매', identity: 'material_name',
    fields: [['material_name', '원자재명', 'text', true], ['amount_krw', '원화 환산 구매 금액', 'money', true], ['currency', '결제 통화', 'text']],
  },
}

const PRIMARY = 'rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50'
const SECONDARY = 'rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50'
const INPUT = 'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 disabled:bg-slate-50'
const CELL = 'whitespace-nowrap px-3 py-2.5'
const METHODS = { manual: '직접 입력', upload: '파일 업로드' }
const KST = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', hour12: false,
})
const KST_MONTH = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit',
})

function fieldLabel(kind, field) {
  return field === 'month' ? '월' : KINDS[kind].fields.find(([key]) => key === field)?.[1] || field
}

function displayValue(kind, field, value, precise = false) {
  if (value == null || value === '') return '—'
  const type = KINDS[kind].fields.find(([key]) => key === field)?.[2]
  if (type === 'money') {
    return precise ? value.toLocaleString('ko-KR', { maximumSignificantDigits: 21 }) + '원' : fmtWon(value)
  }
  if (type === 'number') {
    return precise ? value.toLocaleString('ko-KR', { maximumSignificantDigits: 21 }) : fmtNum(value, 2)
  }
  return value
}

function DataTable({ columns, children }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 text-xs text-slate-600">
          <tr>{columns.map(label => <th key={label} scope="col" className={CELL + ' font-medium'}>{label}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-slate-100">{children}</tbody>
      </table>
    </div>
  )
}

function UploadPreview({ preview }) {
  const { data_kind: kind, errors, changes, columns } = preview
  const [errorPage, setErrorPage] = useState(0)
  const pageSize = 20
  const firstError = errorPage * pageSize
  const lastError = Math.min(firstError + pageSize, errors.length)
  return (
    <Card className="overflow-hidden">
      <div className="p-4 sm:p-5">
        <SectionTitle right={<span className="text-xs text-slate-600">전체 {preview.row_count.toLocaleString('ko-KR')}행</span>}>
          업로드 미리보기 · {preview.data_kind_label}
        </SectionTitle>
        <div className="grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
          {[
            ['신규', preview.inserted, 'green'], ['갱신', preview.updated, 'blue'],
            ['변경 없음', preview.unchanged, 'slate'], ['오류', preview.error_count, preview.error_count ? 'red' : 'slate'],
          ].map(([label, count, tone]) => (
            <div key={label} className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5">
              <Badge tone={tone}>{label}</Badge>
              <span className="font-semibold tabular-nums text-slate-900">{count.toLocaleString('ko-KR')}건</span>
            </div>
          ))}
        </div>
        {preview.months.length > 0 && (
          <p className="mt-3 text-xs text-slate-600">
            파일의 기준 월 {preview.months.length <= 3
              ? preview.months.join(', ')
              : preview.months[0] + ' ~ ' + preview.months.at(-1) + ' · ' + preview.months.length + '개월'}
          </p>
        )}
        {preview.warnings.map(warning => <p key={warning} className="mt-2 text-xs text-amber-800">{warning}</p>)}
        {errors.length > 0 && (
          <div role="alert" className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
            <p className="font-semibold">아래 오류를 수정한 파일을 다시 선택하세요.</p>
            <ul className="mt-2 max-h-44 list-disc space-y-1 overflow-y-auto pl-5">
              {errors.slice(firstError, lastError).map(({ row, fields }) => (
                <li key={row}>{row}행 · {fields.map(({ field, message }) => fieldLabel(kind, field) + ' ' + message).join(' / ')}</li>
              ))}
            </ul>
            {errors.length > pageSize && (
              <div className="mt-3 flex items-center gap-2 text-xs">
                <button type="button" className={SECONDARY} disabled={!errorPage} onClick={() => setErrorPage(errorPage - 1)}>이전 오류</button>
                <span aria-live="polite">{firstError + 1}–{lastError} / {errors.length}행</span>
                <button type="button" className={SECONDARY} disabled={lastError === errors.length} onClick={() => setErrorPage(errorPage + 1)}>다음 오류</button>
              </div>
            )}
          </div>
        )}
      </div>
      {changes.length > 0 && (
        <div className="border-t border-slate-200">
          <div className="px-4 pt-4 sm:px-5">
            <SectionTitle>갱신되는 값</SectionTitle>
            {preview.updated > changes.length && <p className="mb-3 text-xs text-slate-600">갱신 대상 중 처음 {changes.length}행을 표시합니다.</p>}
          </div>
          <DataTable columns={['파일 행', '기준 월', '대상', '항목', '기존 값', '변경 값']}>
            {changes.flatMap(change => Object.entries(change.fields).map(([field, values]) => (
              <tr key={change.row + '-' + field}>
                <td className={CELL}>{change.row}행</td>
                <td className={CELL}>{change.month}</td>
                <td className={CELL}>{change.name || KINDS[kind].label}</td>
                <td className={CELL}>{fieldLabel(kind, field)}</td>
                <td className={CELL + ' text-slate-600'}>{displayValue(kind, field, values.before, true)}</td>
                <td className={CELL + ' bg-brand-50 font-medium text-brand-800'}>{displayValue(kind, field, values.after, true)}</td>
              </tr>
            )))}
          </DataTable>
        </div>
      )}
      {columns.length > 0 && (
        <details className="border-t border-slate-200">
          <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-slate-700 sm:px-5">
            검증 통과 행 예시 · {preview.preview.length}행
          </summary>
          <DataTable columns={columns.map(field => fieldLabel(kind, field))}>
            {preview.preview.map((row, index) => (
              <tr key={index}>
                {columns.map(field => <td key={field} className={CELL}>{displayValue(kind, field, row[field], true)}</td>)}
              </tr>
            ))}
          </DataTable>
        </details>
      )}
    </Card>
  )
}

export default function InternalData() {
  const { user } = useAuth()
  const canWrite = ['OWNER', 'ADMIN', 'MEMBER'].includes(user?.role)
  const [month, setMonth] = useState(() => KST_MONTH.format(new Date()))
  const [kind, setKind] = useState('financial_monthly')
  const [tab, setTab] = useState('data')
  const [summary, setSummary] = useState(null)
  const [rows, setRows] = useState(null)
  const [uploads, setUploads] = useState(null)
  const [form, setForm] = useState(null)
  const [editing, setEditing] = useState(false)
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [busy, setBusy] = useState('')
  const requestInProgress = useRef(false)
  const [revision, setRevision] = useState(0)
  const [feedback, setFeedback] = useState({ message: '', error: '' })
  const [loadErrors, setLoadErrors] = useState({})
  const config = KINDS[kind]
  const route = config.identity ? '/api/financial/records/' + kind : '/api/financial/monthly'

  useEffect(() => {
    let active = true
    setSummary(null)
    setLoadErrors(previous => ({ ...previous, summary: '' }))
    if (month) {
      api('/api/financial/summary?month=' + encodeURIComponent(month))
        .then(data => { if (active) setSummary(data) })
        .catch(error => { if (active) setLoadErrors(previous => ({ ...previous, summary: error.message })) })
    }
    return () => { active = false }
  }, [month, revision])

  useEffect(() => {
    let active = true
    setRows(null)
    setUploads(null)
    setLoadErrors(previous => ({ ...previous, table: '' }))
    if (tab === 'history' || tab === 'all' || (tab === 'data' && month)) {
      const path = tab === 'history' ? '/api/financial/uploads'
        : tab === 'all' ? route
        : route + '?month=' + encodeURIComponent(month)
      api(path)
        .then(data => {
          if (!active) return
          if (tab === 'history') setUploads(data)
          else setRows(data)
        })
        .catch(error => { if (active) setLoadErrors(previous => ({ ...previous, table: error.message })) })
    }
    return () => { active = false }
  }, [tab, route, month, revision])

  const clearFeedback = () => setFeedback({ message: '', error: '' })
  const changeView = (next, nextKind = kind) => {
    clearFeedback()
    if (next !== tab || nextKind !== kind) setRows(null)
    setKind(nextKind)
    setTab(next)
    setForm(null)
    setEditing(false)
    if (next !== 'upload' || nextKind !== kind) {
      setFile(null)
      setPreview(null)
    }
  }
  const openForm = (row = null) => {
    changeView('data')
    setEditing(Boolean(row))
    setForm(Object.fromEntries(config.fields.map(([field]) => [field, row?.[field] ?? (field === 'currency' ? 'KRW' : '')])))
  }

  const perform = async (action, operation) => {
    if (requestInProgress.current) return
    requestInProgress.current = true
    clearFeedback()
    setBusy(action)
    try {
      await operation()
    } catch (error) {
      setFeedback({ message: '', error: error.message })
    } finally {
      requestInProgress.current = false
      setBusy('')
    }
  }

  const saveRow = event => {
    event.preventDefault()
    perform('save', async () => {
      const body = { month }
      for (const [field, label, type, required, nullable] of config.fields) {
        const value = String(form[field]).trim()
        if (!value && required) throw new Error(label + ' 값을 입력하세요.')
        if (value) {
          const parsed = type === 'text' ? value : Number(value)
          if (type !== 'text' && !Number.isFinite(parsed)) throw new Error(label + '에는 유한한 숫자를 입력하세요.')
          body[field] = parsed
        } else if (nullable) {
          body[field] = null
        }
      }
      if (!editing && rows?.some(row => !config.identity || row[config.identity] === body[config.identity])) {
        if (!window.confirm('이 식별값의 데이터가 이미 있습니다. 기존 값을 갱신할까요?')) return
      }
      const result = await api(route, { method: 'POST', body })
      setForm(null)
      setEditing(false)
      setRevision(value => value + 1)
      const analysis = result.pipeline ? ' · 분석 ' + result.pipeline.new_analyses + '건 생성' : ''
      setFeedback({ error: '', message: month + ' ' + config.label + ' 저장 완료' + analysis })
    })
  }

  const deleteRow = row => {
    if (!window.confirm((row[config.identity] || month) + ' 데이터를 삭제할까요?')) return
    perform('delete', async () => {
      await api(route + '/' + (config.identity ? row.id : row.month), { method: 'DELETE' })
      setForm(null)
      setEditing(false)
      setRevision(value => value + 1)
      setFeedback({ error: '', message: '데이터를 삭제했습니다.' })
    })
  }

  const canConfirmUpload = Boolean(file && preview?.data_kind === kind && preview.can_confirm && preview.preview_token)
  const upload = confirm => {
    if (!file || (confirm && !canConfirmUpload)) return
    return perform(confirm ? 'confirm' : 'preview', async () => {
      if (!confirm) setPreview(null)
      let result
      try {
        result = await uploadFinancialFile(file, kind, confirm ? preview.preview_token : null)
      } catch (error) {
        if (confirm) setPreview(null)
        throw error
      }
      if (!confirm) {
        setPreview(result)
        return
      }
      changeView('data')
      if (!result.months.includes(month) && result.months.length) setMonth(result.months.at(-1))
      setRevision(value => value + 1)
      const analysis = result.pipeline ? ' · 분석 ' + result.pipeline.new_analyses + '건 생성' : ''
      setFeedback({
        error: '', uploaded: true, message: '등록 완료 · 신규 ' + result.inserted + '건 · 갱신 ' + result.updated
          + '건 · 변경 없음 ' + result.unchanged + '건' + analysis
          + (result.warnings.length ? ' · ' + result.warnings.join(' / ') : ''),
      })
    })
  }

  const downloadTemplate = () => perform('template', async () => {
    const blob = await api('/api/financial/template?data_kind=' + encodeURIComponent(kind))
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'dayribbon_' + kind + '.xlsx'
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  })

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-bold text-slate-900">내부 데이터 관리</h1>
            {user?.company_name && <Badge tone={user.company_name.startsWith('(데모)') ? 'purple' : 'slate'}>{user.company_name}</Badge>}
          </div>
          <p className="mt-1 text-sm text-slate-600">기준 월별 등록 현황을 확인하고, 재무 데이터를 검증한 뒤 저장합니다.</p>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <label className="grid gap-1 text-xs font-medium text-slate-600">
            기준 월
            <input type="month" required min="0001-01" max="9999-12" className={INPUT} value={month} disabled={Boolean(busy)}
              onChange={event => {
                if (!event.target.value || !event.target.validity.valid) return
                setMonth(event.target.value)
                setSummary(null)
                setRows(null)
                setForm(null)
                setEditing(false)
                clearFeedback()
              }} />
          </label>
          {canWrite && (
            <>
              <button type="button" className={SECONDARY} disabled={Boolean(busy)} onClick={() => openForm()}>직접 입력</button>
              <button type="button" className={PRIMARY} disabled={Boolean(busy)} onClick={() => changeView('upload')}>파일 업로드</button>
            </>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:gap-3 xl:grid-cols-4">
        {Object.entries(KINDS).map(([key, item]) => {
          const data = summary?.[key]
          const countLabel = data
            ? (data.count ? data.count.toLocaleString('ko-KR') + '건 등록' : '미등록')
            : (loadErrors.summary ? '조회 실패' : '조회 중')
          return (
            <button key={key} type="button" aria-pressed={tab === 'data' && key === kind} disabled={Boolean(busy)}
              onClick={() => changeView(tab === 'all' ? 'all' : 'data', key)}
              className={'min-w-0 rounded-xl border p-3 text-left shadow-sm hover:border-brand-400 sm:p-4 '
                + (key === kind ? 'border-brand-300 bg-brand-50' : 'border-slate-200 bg-white')}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-semibold text-slate-900">{item.label}</span>
                {data?.needs_review && <Badge tone="amber">데이터 확인 필요</Badge>}
              </div>
              <div className="mt-3 text-lg font-semibold tabular-nums text-slate-900">{countLabel}</div>
              <div className="mt-1 text-xs text-slate-600">
                {data?.registered_at ? '최근 ' + KST.format(new Date(data.registered_at)) : data?.count ? '등록 시각 기록 없음' : '—'}
              </div>
            </button>
          )
        })}
      </div>

      <nav aria-label="내부 데이터 관리" className="flex flex-wrap gap-1 border-b border-slate-200">
        {[['data', '등록 데이터'], ...(canWrite ? [['upload', '파일 업로드']] : []), ['history', '업로드 이력'], ['all', '전체 보기']].map(([key, label]) => (
          <button key={key} type="button" disabled={Boolean(busy)} aria-current={tab === key ? 'page' : undefined}
            onClick={() => changeView(key)}
            className={'whitespace-nowrap border-b-2 px-4 py-2 text-sm font-medium '
              + (tab === key ? 'border-brand-600 text-brand-700' : 'border-transparent text-slate-600 hover:text-slate-900')}>
            {label}
          </button>
        ))}
      </nav>

      <ErrorBox error={feedback.error || loadErrors.summary || loadErrors.table} />
      {feedback.message && (
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <p role="status">{feedback.message}</p>
          {feedback.uploaded && <button type="button" className="font-semibold underline" onClick={() => changeView('history')}>업로드 이력 보기</button>}
        </div>
      )}

      {tab === 'data' && (
        <>
          {canWrite && form && (
            <Card className="p-4 sm:p-5">
              <SectionTitle>{month} {config.label} {editing ? '수정' : '직접 입력'}</SectionTitle>
              <form onSubmit={saveRow} className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                {config.fields.map(([field, label, type, required]) => (
                  <label key={field} className="grid min-w-0 gap-1 text-xs font-medium text-slate-600">
                    {label}{type === 'money' ? ' (원)' : type === 'number' ? ' (원/USD)' : ''}{required && ' *'}
                    <input type={type === 'text' ? 'text' : 'number'} step="any" required={required}
                      readOnly={editing && config.identity === field} disabled={Boolean(busy)}
                      value={form[field]} onChange={event => setForm({ ...form, [field]: event.target.value })} className={INPUT + ' w-full'} />
                  </label>
                ))}
                {kind === 'financial_monthly' && (
                  <p className="col-span-full text-xs text-slate-600">
                    순이익부터 유동부채까지의 선택 항목은 비우면 미입력으로 저장합니다.
                  </p>
                )}
                <div className="col-span-full flex gap-2">
                  <button type="submit" className={PRIMARY} disabled={Boolean(busy) || rows === null}>{busy === 'save' ? '저장 중…' : '저장'}</button>
                  <button type="button" className={SECONDARY} disabled={Boolean(busy)} onClick={() => { setForm(null); setEditing(false) }}>취소</button>
                </div>
              </form>
            </Card>
          )}
          <Card id="registered-data" role="region" aria-labelledby="registered-data-heading" className="overflow-hidden">
            <div className="flex items-center justify-between gap-2 p-4 sm:px-5">
              <h2 id="registered-data-heading"
                className="text-sm font-semibold text-slate-800">{config.label}</h2>
              <span className="text-xs text-slate-500">{month}</span>
            </div>
            {rows === null ? (!loadErrors.table && <Loading />) : rows.length === 0 ? (
              <EmptyState title="선택한 월에 등록된 데이터가 없습니다" desc={canWrite ? '직접 입력하거나 Excel·CSV 파일을 업로드하세요.' : undefined} />
            ) : (
              <>
                <DataTable columns={[...config.fields.map(([, label]) => label),
                  ...((kind === 'financial_monthly' || kind === 'product_monthly') ? ['수익률'] : []),
                  '마지막 등록', '등록 방식', ...(canWrite ? ['관리'] : [])]}>
                  {rows.map(row => (
                    <tr key={row.id} className="hover:bg-slate-50">
                      {config.fields.map(([field]) => (
                        <td key={field} className={CELL} title={displayValue(kind, field, row[field], true)}>{displayValue(kind, field, row[field])}</td>
                      ))}
                      {(kind === 'financial_monthly' || kind === 'product_monthly') && (
                        <td className={CELL}>{row.revenue ? fmtNum(100 * (kind === 'financial_monthly' ? row.operating_profit : row.revenue - row.cost) / row.revenue) + '%' : '—'}</td>
                      )}
                      <td className={CELL + ' text-xs text-slate-600'}>{row.registered_at ? KST.format(new Date(row.registered_at)) : '—'}</td>
                      <td className={CELL + ' text-xs text-slate-600'}>{METHODS[row.registration_method] || '기록 없음'}</td>
                      {canWrite && (
                        <td className={CELL}>
                          <button type="button" disabled={Boolean(busy)} onClick={() => openForm(row)} className="mr-3 text-xs font-medium text-brand-700 hover:underline">수정</button>
                          <button type="button" disabled={Boolean(busy)} onClick={() => deleteRow(row)} className="text-xs font-medium text-rose-700 hover:underline">삭제</button>
                        </td>
                      )}
                    </tr>
                  ))}
                </DataTable>
                {summary?.[kind]?.count > rows.length && (
                  <p className="border-t border-slate-200 px-4 py-3 text-xs text-slate-600">전체 {summary[kind].count}건 중 처음 {rows.length}건을 표시합니다.</p>
                )}
              </>
            )}
          </Card>
        </>
      )}

      {tab === 'upload' && canWrite && (
        <>
          <Card className="p-4 sm:p-5">
            <SectionTitle>Excel · CSV 파일 업로드</SectionTitle>
            <div className="grid items-end gap-3 sm:grid-cols-[minmax(140px,1fr)_minmax(200px,2fr)_auto]">
              <label className="grid gap-1 text-xs font-medium text-slate-600">
                데이터 종류
                <select value={kind} disabled={Boolean(busy)} className={INPUT} onChange={event => {
                  setKind(event.target.value)
                  setPreview(null)
                  clearFeedback()
                }}>
                  {Object.entries(KINDS).map(([key, item]) => <option key={key} value={key}>{item.label}</option>)}
                </select>
              </label>
              <label className="grid min-w-0 gap-1 text-xs font-medium text-slate-600">
                파일 선택 (.xlsx, .csv)
                <input type="file" accept=".xlsx,.csv" disabled={Boolean(busy)}
                  onChange={event => { setFile(event.target.files?.[0] || null); setPreview(null); clearFeedback() }}
                  className={INPUT + ' w-full file:mr-2 file:rounded file:border-0 file:bg-brand-50 file:px-2 file:text-brand-700'} />
              </label>
              <button type="button" className={SECONDARY} disabled={Boolean(busy)} onClick={downloadTemplate}>Excel 양식 받기</button>
            </div>
            <p className="mt-3 text-xs text-slate-600">
              파일의 월을 기준으로 등록합니다. 필수 컬럼은 월, {config.fields.filter(([, , , required]) => required).map(([, label]) => label).join(', ')}입니다.
              CSV는 UTF-8과 CP949를 지원합니다. 비어 있는 선택 항목은 기존 값을 유지합니다.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <button type="button" className={SECONDARY} disabled={!file || Boolean(busy)} onClick={() => upload(false)}>
                {busy === 'preview' ? '검증 중…' : '1. 미리보기'}
              </button>
              <button type="button" className={PRIMARY}
                disabled={!canConfirmUpload || Boolean(busy)} onClick={() => upload(true)}>
                {busy === 'confirm' ? '등록 중…' : '2. 등록 확정'}
              </button>
            </div>
          </Card>
          {preview && <UploadPreview preview={preview} />}
        </>
      )}

      {tab === 'all' && (
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between gap-2 p-4 sm:px-5">
            <h2 className="text-sm font-semibold text-slate-800">{config.label} 전체 보기</h2>
            <span className="text-xs text-slate-500">전체 기간 · 조회 전용</span>
          </div>
          {rows === null ? (!loadErrors.table && <Loading />) : rows.length === 0 ? (
            <EmptyState title="등록된 데이터가 없습니다" desc={canWrite ? '직접 입력하거나 Excel·CSV 파일을 업로드하세요.' : undefined} />
          ) : (
            <>
              <DataTable columns={['기준 월', ...config.fields.map(([, label]) => label),
                ...((kind === 'financial_monthly' || kind === 'product_monthly') ? ['수익률'] : []),
                '마지막 등록', '등록 방식']}>
                {rows.map(row => (
                  <tr key={row.id} className="hover:bg-slate-50">
                    <td className={CELL + ' font-medium text-slate-900'}>{row.month}</td>
                    {config.fields.map(([field]) => (
                      <td key={field} className={CELL} title={displayValue(kind, field, row[field], true)}>{displayValue(kind, field, row[field])}</td>
                    ))}
                    {(kind === 'financial_monthly' || kind === 'product_monthly') && (
                      <td className={CELL}>{row.revenue ? fmtNum(100 * (kind === 'financial_monthly' ? row.operating_profit : row.revenue - row.cost) / row.revenue) + '%' : '—'}</td>
                    )}
                    <td className={CELL + ' text-xs text-slate-600'}>{row.registered_at ? KST.format(new Date(row.registered_at)) : '—'}</td>
                    <td className={CELL + ' text-xs text-slate-600'}>{METHODS[row.registration_method] || '기록 없음'}</td>
                  </tr>
                ))}
              </DataTable>
              <p className="border-t border-slate-200 px-4 py-3 text-xs text-slate-600">
                전체 기간의 데이터를 최신 월 순으로 표시합니다. 수정·삭제는 등록 데이터 탭에서 해당 월을 선택해 진행하세요.
              </p>
            </>
          )}
        </Card>
      )}

      {tab === 'history' && (
        <Card className="overflow-hidden">
          <div className="p-4 sm:px-5"><SectionTitle className="mb-0">최근 업로드 이력</SectionTitle></div>
          {uploads === null ? (!loadErrors.table && <Loading />) : uploads.length === 0 ? (
            <EmptyState title="업로드 이력이 없습니다" />
          ) : (
            <DataTable columns={['파일명', '데이터 종류', '형식', '상태', '전체 행', '신규', '갱신', '변경 없음', '오류 행', '등록자', '등록 시각', '처리 상세']}>
              {uploads.map(item => (
                <tr key={item.id}>
                  <td className={CELL + ' font-medium'}>{item.filename}</td>
                  <td className={CELL}>{item.data_kind_label}</td>
                  <td className={CELL + ' uppercase'}>{item.file_type}</td>
                  <td className={CELL}><Badge tone={item.status === '완료' ? 'green' : item.status === '오류' ? 'red' : 'amber'}>{item.status}</Badge></td>
                  {[item.row_count, item.inserted, item.updated, item.unchanged, item.error_count].map((value, index) => (
                    <td key={index} className={CELL + ' tabular-nums'}>{value?.toLocaleString('ko-KR') ?? '—'}</td>
                  ))}
                  <td className={CELL}>{item.uploaded_by || '—'}</td>
                  <td className={CELL + ' text-xs text-slate-600'}>{item.created_at ? KST.format(new Date(item.created_at)) : '—'}</td>
                  <td className="min-w-32 px-3 py-2.5 text-xs">
                    {item.error || item.warnings ? (
                      <details>
                        <summary className="cursor-pointer font-medium text-brand-700">{item.error ? '실패 원인' : '경고 보기'}</summary>
                        <p className="mt-1 max-w-xs break-words text-slate-700">{item.error || item.warnings}</p>
                      </details>
                    ) : '—'}
                  </td>
                </tr>
              ))}
            </DataTable>
          )}
        </Card>
      )}
    </div>
  )
}
