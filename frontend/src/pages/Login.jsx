import React, { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { api } from '../api'
import { ErrorBox } from '../components/ui'

const DEMO_ACCOUNTS = [
  { role: 'OWNER', label: '대표', email: 'owner@dayribbon.demo', desc: '모든 권한' },
  { role: 'ADMIN', label: '관리자', email: 'admin@dayribbon.demo', desc: '분석 검토·결정' },
  { role: 'MEMBER', label: '실무', email: 'member@dayribbon.demo', desc: '데이터 등록·수정' },
  { role: 'VIEWER', label: '감사', email: 'viewer@dayribbon.demo', desc: '읽기 전용' },
]

export default function Login() {
  const { login } = useAuth()
  const nav = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  // 서버 연결 상태: checking(확인 중) | ready(연결됨) | unavailable(실패)
  const [serverState, setServerState] = useState('checking')
  // health 확인 전에는 낙관적으로 데모 허용 표시 — 비데모 응답 확인 시 숨김(정책 유지)
  const [demoAllowed, setDemoAllowed] = useState(true)
  const [quickBusy, setQuickBusy] = useState('')
  const [probeRun, setProbeRun] = useState(0)
  const retryRef = React.useRef(0)

  useEffect(() => {
    // 데모 워크스페이스는 운영(service)에도 심어져 있으므로 demo/service 모두 원클릭 로그인 제공.
    // 무료 호스팅 콜드스타트(30~60초)를 고려해 타임아웃+재시도로 서버 기상을 기다린다.
    let cancelled = false
    let timer = null
    let probeCtrl = null
    const probe = async () => {
      try {
        probeCtrl = new AbortController()
        const timeout = setTimeout(() => probeCtrl.abort(), 15000)
        const h = await api('/api/health', { signal: probeCtrl.signal })
        clearTimeout(timeout)
        if (cancelled) return
        setDemoAllowed(!!h.mode?.match(/demo|service/))
        setServerState('ready')
      } catch {
        if (cancelled) return
        if (retryRef.current < 5) {
          retryRef.current += 1
          timer = setTimeout(probe, 3000)
        } else {
          setServerState('unavailable')
        }
      }
    }
    retryRef.current = 0
    probe()
    return () => {
      cancelled = true
      if (timer) clearTimeout(timer)
      if (probeCtrl) probeCtrl.abort()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [probeRun])

  const retryConnection = () => {
    retryRef.current = 0
    setError('')
    setServerState('checking')
    setProbeRun(run => run + 1)
  }

  const submit = async (e) => {
    e.preventDefault()
    if (busy) return
    setBusy(true); setError('')
    try {
      await login(email, password)
      nav('/app/dashboard')
    } catch (err) {
      setError(err.message || '로그인에 실패했습니다.')
    } finally { setBusy(false) }
  }

  // 데모 원클릭 로그인 — 입력 없이 버튼 한 번으로 해당 권한 계정으로 로그인
  const quickLogin = async (demoEmail) => {
    if (busy || serverState !== 'ready') return
    setBusy(true); setQuickBusy(demoEmail); setError('')
    try {
      await login(demoEmail, 'demo1234')
      nav('/app/dashboard')
    } catch (err) {
      setError(err.message || '데모 로그인에 실패했습니다. 서버가 깨어나는 중이면 잠시 후 다시 시도하세요.')
    } finally { setBusy(false); setQuickBusy('') }
  }

  const demoReady = serverState === 'ready' && demoAllowed

  return (
    <div className="min-h-screen bg-slate-100 flex items-center justify-center p-4">
      <div className="w-full max-w-4xl grid md:grid-cols-2 gap-6">
        {/* 소개 패널 */}
        <div className="bg-brand-950 text-white rounded-2xl p-8 flex flex-col justify-between">
          <div>
            <div className="text-2xl font-bold mb-2">dayribbon</div>
            <div className="text-brand-200 text-sm mb-6">AI 기반 중소기업형 맞춤형 BI · 데모</div>
            <ul className="space-y-3 text-sm text-brand-100">
              <li>✓ 내부 재무 데이터 + 외부 시장 데이터 자동 결합</li>
              <li>✓ 성장 가능성 · 사업 방향성 · 위험 요소 분석</li>
              <li>✓ 위험 자동 감지 및 알림</li>
              <li>✓ 시나리오 기반 영향 시뮬레이션</li>
              <li>✓ 월간 경영 보고서 · 감사 추적</li>
            </ul>
          </div>
          <div className="text-xs text-brand-300 mt-8">※ 데모 데이터는 모두 가상이며 규칙 기반 분석 결과입니다.</div>
        </div>

        {/* 로그인 폼 */}
        <div className="bg-white rounded-2xl p-8 shadow-sm border border-slate-200">
          <h1 className="text-xl font-bold text-slate-900 mb-1">로그인</h1>
          <p className="text-sm text-slate-500 mb-6">{demoAllowed ? '데모 계정 (비밀번호 공통: demo1234)' : '계정으로 로그인하세요'}</p>
          <ErrorBox error={error} />
          <form onSubmit={submit} className="space-y-4">
            <div>
              <label className="text-xs font-medium text-slate-600">이메일</label>
              <input value={email} onChange={e => setEmail(e.target.value)} required
                className="mt-1 w-full border border-slate-300 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-600">비밀번호</label>
              <input type="password" value={password} onChange={e => setPassword(e.target.value)} required
                className="mt-1 w-full border border-slate-300 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500" />
            </div>
            <button disabled={busy}
              className="w-full bg-brand-600 text-white rounded-lg py-2.5 text-sm font-semibold hover:bg-brand-700 disabled:opacity-50">
              {busy ? '로그인 중…' : '로그인'}
            </button>
          </form>
          {demoAllowed && (
            <div className="mt-6">
              <div className="text-xs font-medium text-slate-500 mb-2">권한별 데모 계정 — 클릭 한 번으로 바로 로그인됩니다</div>
              {serverState === 'checking' && (
                <div className="mb-2 flex items-center gap-2 rounded-lg border border-brand-200 bg-brand-50 px-3 py-2 text-xs text-brand-800">
                  <span className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-brand-500 border-t-transparent"></span>
                  <span>서버 연결 준비 중입니다. 첫 접속은 서버가 깨어나며 최대 1분 정도 걸릴 수 있습니다.</span>
                </div>
              )}
              {serverState === 'unavailable' && (
                <div className="mb-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                  <div className="flex items-center justify-between gap-2">
                    <span>서버에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.</span>
                    <button type="button" onClick={retryConnection}
                      className="shrink-0 rounded-md bg-amber-600 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-amber-700">
                      다시 시도
                    </button>
                  </div>
                </div>
              )}
              <div className="space-y-1.5">
                {DEMO_ACCOUNTS.map(a => (
                  <button key={a.email} type="button" disabled={busy || !demoReady}
                    onClick={() => quickLogin(a.email)}
                    className="group w-full text-left border border-slate-200 rounded-xl px-3.5 py-2.5 hover:border-brand-500 hover:bg-brand-50/60 hover:shadow-sm transition-all disabled:opacity-50 disabled:hover:border-slate-200 disabled:hover:bg-transparent disabled:hover:shadow-none">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span className="shrink-0 rounded-md bg-brand-600 px-2 py-0.5 text-[11px] font-bold text-white">{a.label}</span>
                        <div className="min-w-0">
                          <div className="truncate text-[13px] font-semibold text-slate-800">{a.desc}</div>
                          <div className="truncate text-[11px] text-slate-400">{a.email}</div>
                        </div>
                      </div>
                      <span className="shrink-0 text-xs font-semibold text-brand-600 group-hover:text-brand-700">
                        {quickBusy === a.email ? '로그인 중…' : serverState === 'checking' ? '준비 중…' : '로그인 →'}
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}
          <div className="mt-6 text-center text-xs text-slate-400 space-x-3">
            <span>계정이 없으신가요? <Link to="/signup" className="text-brand-600 hover:underline">회원가입</Link></span>
            <Link to="/" className="hover:text-brand-600">← 서비스 소개</Link>
          </div>
        </div>
      </div>
    </div>
  )
}
