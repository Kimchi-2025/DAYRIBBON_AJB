// VITE_API_BASE가 설정되면 해당 서버로 직접 호출, 미설정 시 vite dev proxy(/api) 사용
const BASE = import.meta.env.VITE_API_BASE || ''

export function getToken() {
  return localStorage.getItem('dayribbon_token')
}
export function setToken(t) {
  if (t) localStorage.setItem('dayribbon_token', t)
  else localStorage.removeItem('dayribbon_token')
}

export async function api(path, { method = 'GET', body, formData, signal } = {}) {
  const headers = {}
  const token = getToken()
  if (token) headers['Authorization'] = `Bearer ${token}`
  let payload
  if (formData) {
    payload = formData
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  const res = await fetch(`${BASE}${path}`, { method, headers, body: payload, signal })
  if (res.status === 401) {
    setToken(null)
    window.location.href = '/login'
    throw new Error('인증이 필요합니다.')
  }
  const ct = res.headers.get('content-type') || ''
  if (!res.ok) {
    let msg = `오류 ${res.status}`
    let detail
    try {
      const j = await res.json()
      detail = j.detail
      if (Array.isArray(detail)) {
        msg = detail.map(item => item.msg).filter(Boolean).join(' · ') || msg
      } else if (typeof detail === 'string') {
        msg = detail
      } else if (typeof detail?.message === 'string') {
        msg = detail.message
      }
    } catch { /* ignore */ }
    throw Object.assign(new Error(msg), { detail })
  }
  if (ct.includes('application/pdf')) return res.blob()
  return res.json()
}

export function uploadFinancialFile(file, kind, previewToken = null, pdfEdits = null, { output = 'json' } = {}) {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('data_kind', kind)
  if (previewToken) formData.append('preview_token', previewToken)
  if (pdfEdits) formData.append('pdf_values', JSON.stringify(pdfEdits))
  const path = previewToken ? '/api/financial/upload' : '/api/financial/upload/preview' + (output === 'xlsx' ? '?format=xlsx' : '')
  return api(path, { method: 'POST', formData })
}

export function fmtWon(v) {
  if (v === null || v === undefined || v === '') return '-'
  const n = Number(v)
  if (Math.abs(n) >= 1e8) return `${(n / 1e8).toLocaleString('ko-KR', { maximumFractionDigits: 1 })}억원`
  if (Math.abs(n) >= 1e4) return `${(n / 1e4).toLocaleString('ko-KR', { maximumFractionDigits: 0 })}만원`
  return `${n.toLocaleString('ko-KR')}원`
}

export function fmtNum(v, digits = 1) {
  if (v === null || v === undefined) return '-'
  return Number(v).toLocaleString('ko-KR', { maximumFractionDigits: digits })
}

// 시뮬레이션 결과·첨부 카드 공통 금액 표기 — 단위·정밀도를 한 곳에서 유지한다.
export function fmtAmount(v) {
  const magnitude = Math.abs(Number(v))
  return magnitude >= 1e8 ? `${fmtNum(Number(v) / 1e8, 2)}억원`
    : magnitude >= 1e4 ? `${fmtNum(Number(v) / 1e4, 2)}만원` : `${fmtNum(Number(v), 2)}원`
}

// 변경 전후 비교용 — 두 금액을 같은 단위·정밀도로 표기한다(예: -0.72억원 → 10.28억원).
// 단위는 두 값 중 큰 절댓값으로 하나만 정하고, 0은 항상 '0원'으로 표시한다.
export function fmtPair(before, after) {
  const magnitude = Math.max(Math.abs(Number(before) || 0), Math.abs(Number(after) || 0))
  const fmt = v => Number(v) === 0 ? '0원'
    : magnitude >= 1e8 ? `${fmtNum(Number(v) / 1e8, 2)}억원`
      : magnitude >= 1e4 ? `${fmtNum(Number(v) / 1e4, 2)}만원` : `${fmtNum(Number(v), 2)}원`
  return { fmt, text: fmt(before) + ' → ' + fmt(after) }
}

export function pct(v, digits = 1) {
  if (v === null || v === undefined) return '-'
  const n = Number(v)
  return `${n > 0 ? '+' : ''}${n.toLocaleString('ko-KR', { maximumFractionDigits: digits })}%`
}

export function fmtDate(iso) {
  if (!iso) return '-'
  return iso.slice(0, 16).replace('T', ' ')
}

// 서버 created_at은 naive UTC로 내려온다 — 타임존 표기가 없으면 UTC로 간주하고
// 브라우저 로컬 시간(한국이면 KST)으로 변환해 'YYYY-MM-DD HH:mm'로 표시한다.
export function fmtDateTime(iso) {
  if (!iso) return '-'
  const s = /(Z|[+-]\d{2}:?\d{2})$/.test(iso) ? iso : String(iso).replace(' ', 'T') + 'Z'
  const d = new Date(s)
  if (Number.isNaN(d.getTime())) return String(iso).slice(0, 16).replace('T', ' ')
  const p = n => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}
