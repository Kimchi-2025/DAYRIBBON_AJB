import React, { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { Card } from './ui'

const STATUS_LABEL = {
  never_tested: ['연결 테스트 전', 'text-slate-500 bg-slate-100'],
  saved_untested: ['저장됨 — 테스트 필요', 'text-amber-700 bg-amber-100'],
  connected: ['연결됨', 'text-emerald-700 bg-emerald-100'],
  error: ['연결 오류', 'text-rose-700 bg-rose-100'],
}

/** 기업 관리자 외부 ERP 연결 관리 — 토큰은 저장 후 어떤 형태로도 다시 표시하지 않는다. */
export default function ErpConnectionPanel({ isAdmin }) {
  const [conn, setConn] = useState(null)
  const [form, setForm] = useState({ service_name: 'external_erp', base_url: '', external_company_id: '', token: '', enabled: false })
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState('')
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const data = await api('/api/company/erp-connection')
      setConn(data)
      if (data.configured) {
        setForm(f => ({ ...f, service_name: data.service_name || 'external_erp', base_url: data.base_url || '',
                         external_company_id: data.external_company_id || '', token: '', enabled: data.enabled }))
      }
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  if (!isAdmin) return null
  if (loading) return <Card className="p-5 text-sm text-slate-500">ERP 연결 설정을 불러오는 중입니다</Card>
  if (!conn) return null

  const run = async (kind, fn) => {
    setBusy(kind); setError(''); setMsg('')
    try {
      const result = await fn()
      if (result) setConn(result)
      return result
    } catch (e) {
      setError(e.message)
      return null
    } finally {
      setBusy('')
    }
  }

  const save = async (e) => {
    e.preventDefault()
    const result = await run('save', () => api('/api/company/erp-connection', {
      method: 'PUT',
      body: { service_name: form.service_name, base_url: form.base_url, external_company_id: form.external_company_id,
              token: form.token, enabled: form.enabled },
    }))
    if (result) {
      setMsg('연결 설정이 저장되었습니다. 연결 테스트로 실제 동작을 확인하세요.')
      setForm(f => ({ ...f, token: '' }))
    }
  }

  const test = async () => {
    const result = await run('test', () => api('/api/company/erp-connection/test', { method: 'POST' }))
    if (result?.ok) setMsg(`연결 테스트 성공 — 데이터 영역 ${result.datasets}개 확인`)
    else if (result) setError(`연결 테스트 실패: ${result.detail || result.last_error || '알 수 없는 오류'}`)
  }

  const disable = async () => {
    const result = await run('disable', () => api('/api/company/erp-connection/disable', { method: 'POST' }))
    if (result) setMsg('연동이 비활성화되었습니다. 설정은 유지되며 뉴스·금융 등 다른 분석은 계속 사용할 수 있습니다.')
  }

  const remove = async () => {
    if (!window.confirm('ERP 연결을 해제하시겠습니까? 저장된 인증 토큰도 함께 삭제됩니다.')) return
    const result = await run('delete', () => api('/api/company/erp-connection', { method: 'DELETE' }))
    if (result) {
      setMsg('ERP 연결이 해제되었습니다.')
      setForm({ service_name: 'external_erp', base_url: '', external_company_id: '', token: '', enabled: false })
    }
  }

  const [statusLabel, statusClass] = STATUS_LABEL[conn.status] || STATUS_LABEL.never_tested
  const inputCls = 'mt-1 w-full border border-slate-300 rounded-lg px-3 py-2 text-sm disabled:bg-slate-50'
  const labelCls = 'text-xs text-slate-500'

  return (
    <Card className="p-5">
      <div className="flex items-center justify-between mb-4">
        <h3 className="font-semibold text-slate-800">외부 ERP 연결</h3>
        {conn.configured && (
          <span className={`text-xs font-medium px-2 py-1 rounded-full ${statusClass}`}>{statusLabel}</span>
        )}
      </div>
      {!conn.configured && (
        <p className="text-xs text-slate-500 mb-3">
          기업별 외부 ERP 연동을 설정합니다. 인증 토큰은 암호화되어 저장되며 저장 후 다시 표시되지 않습니다.
          뉴스·SNS·금융 분석은 ERP 연결과 무관하게 계속 사용할 수 있습니다.
        </p>
      )}
      {error && <div className="bg-rose-50 border border-rose-200 text-rose-700 rounded-lg px-4 py-2 text-sm mb-3">{error}</div>}
      {msg && <div className="bg-emerald-50 border border-emerald-200 text-emerald-700 rounded-lg px-4 py-2 text-sm mb-3">{msg}</div>}
      {conn.last_error && conn.status === 'error' && (
        <div className="bg-amber-50 border border-amber-200 text-amber-700 rounded-lg px-3 py-2 text-xs mb-3">
          최근 연결 오류: {conn.last_error}
        </div>
      )}
      <form onSubmit={save} className="grid md:grid-cols-2 gap-4">
        <label className={labelCls}>ERP 서비스 이름
          <input value={form.service_name} onChange={e => setForm({ ...form, service_name: e.target.value })}
            className={inputCls} placeholder="external_erp" />
        </label>
        <label className={labelCls}>외부 ERP 기업 식별자
          <input value={form.external_company_id} onChange={e => setForm({ ...form, external_company_id: e.target.value })}
            className={inputCls} placeholder="예: 180005" required />
        </label>
        <label className={`${labelCls} md:col-span-2`}>ERP API 주소 (https만 허용, 내부 네트워크 차단)
          <input value={form.base_url} onChange={e => setForm({ ...form, base_url: e.target.value })}
            className={inputCls} placeholder="https://erp.example.com/api/erp/v1" required />
        </label>
        <label className={`${labelCls} md:col-span-2`}>인증 토큰 {conn.has_token && '(저장됨 — 변경 시에만 입력)'}
          <input type="password" value={form.token} onChange={e => setForm({ ...form, token: e.target.value })}
            className={inputCls} autoComplete="new-password"
            placeholder={conn.has_token ? '변경하려면 새 토큰 입력 — 비워두면 기존 유지' : 'ERP 발급 인증 토큰'}
            required={!conn.has_token} />
          {conn.has_token && form.base_url !== conn.base_url && (
            <span className="block text-xs text-amber-600 mt-1">주소가 변경되었습니다 — 새 호스트용 토큰을 반드시 입력해야 합니다.</span>
          )}
        </label>
        <label className="flex items-center gap-2 text-sm text-slate-600 md:col-span-2">
          <input type="checkbox" checked={form.enabled} onChange={e => setForm({ ...form, enabled: e.target.checked })} />
          연동 활성화 — 체크하면 분석에 외부 ERP 데이터를 사용합니다
        </label>
        <div className="flex flex-wrap gap-2 md:col-span-2">
          <button type="submit" disabled={!!busy}
            className="bg-brand-600 text-white rounded-lg px-4 py-2 text-sm font-medium hover:bg-brand-700 disabled:opacity-50">
            {busy === 'save' ? '저장 중…' : '설정 저장'}
          </button>
          <button type="button" onClick={test} disabled={!!busy || !conn.configured}
            className="bg-white border border-slate-300 text-slate-700 rounded-lg px-4 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-50">
            {busy === 'test' ? '테스트 중…' : '연결 테스트'}
          </button>
          {conn.enabled && (
            <button type="button" onClick={disable} disabled={!!busy}
              className="bg-white border border-amber-300 text-amber-700 rounded-lg px-4 py-2 text-sm font-medium hover:bg-amber-50 disabled:opacity-50">
              {busy === 'disable' ? '처리 중…' : '연동 비활성화'}
            </button>
          )}
          {conn.configured && (
            <button type="button" onClick={remove} disabled={!!busy}
              className="bg-white border border-rose-300 text-rose-600 rounded-lg px-4 py-2 text-sm font-medium hover:bg-rose-50 disabled:opacity-50">
              연결 해제
            </button>
          )}
        </div>
      </form>
      {conn.configured && (
        <dl className="mt-4 grid grid-cols-2 md:grid-cols-3 gap-3 text-xs border-t border-slate-100 pt-3">
          <div><dt className="text-slate-400">연동 상태</dt><dd className="font-medium text-slate-700">{conn.enabled ? '활성' : '비활성'}</dd></div>
          <div><dt className="text-slate-400">최근 연결 확인</dt><dd className="font-medium text-slate-700">{conn.last_checked_at ? conn.last_checked_at.replace('T', ' ').slice(0, 19) : '—'}</dd></div>
          <div><dt className="text-slate-400">인증 토큰</dt><dd className="font-medium text-slate-700">{conn.has_token ? '암호화 저장됨' : '없음'}</dd></div>
        </dl>
      )}
    </Card>
  )
}
