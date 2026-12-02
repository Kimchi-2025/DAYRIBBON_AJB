# 프론트엔드 사업자 인증 반영 스크립트 — 실행 후 삭제
import io, re, os

base = os.path.join(os.path.dirname(__file__), 'frontend', 'src')

# 1) Onboarding.jsx
p = os.path.join(base, 'pages', 'Onboarding.jsx')
s = io.open(p, encoding='utf-8').read()
old = "  ['name', '기업명 *', 'text'],\n  ['business_type', '사업자 유형', 'select'],"
new = "  ['name', '기업명 *', 'text'],\n  ['business_number', '사업자등록번호 * (숫자 10자리)', 'text'],\n  ['corporate_number', '법인등록번호 (법인만, 숫자 13자리)', 'text'],\n  ['business_type', '사업자 유형', 'select'],"
assert old in s, 'onboarding fields'
s = s.replace(old, new)
old = '<p className="text-xs text-slate-400 mb-4">기업명만 필수입니다. 나머지는 설정에서 언제든 입력할 수 있습니다.</p>'
new = '<p className="text-xs text-slate-400 mb-4">기업명과 사업자등록번호는 필수입니다. 등록 시 사업자 상태를 확인하며, 확인 전에는 데이터 메뉴 이용이 제한됩니다. 나머지 정보는 설정에서 언제든 입력할 수 있습니다.</p>'
assert old in s, 'onboarding hint'
s = s.replace(old, new)
old = "<input required={k === 'name'} value={form[k] || ''}"
new = "<input required={k === 'name' || k === 'business_number'} value={form[k] || ''}"
assert old in s, 'onboarding required'
s = s.replace(old, new)
old = "{busy ? '등록 중…' : '기업 등록하고 시작하기 (OWNER 권한 부여)'}"
new = "{busy ? '사업자 확인 및 등록 중…' : '사업자 확인 후 기업 등록 (OWNER 권한 부여)'}"
assert old in s, 'onboarding button'
s = s.replace(old, new)
io.open(p, 'w', encoding='utf-8').write(s)
print('1. 온보딩 완료')

# 2) Settings.jsx
p = os.path.join(base, 'pages', 'Settings.jsx')
s = io.open(p, encoding='utf-8').read()
old = "  ['name', '기업명'], ['business_type', '사업자 유형'], ['industry', '업종'], ['size', '기업 규모'],"
new = "  ['name', '기업명'], ['business_number', '사업자등록번호 (수정 시 재검증)'], ['corporate_number', '법인등록번호'],\n  ['business_type', '사업자 유형'], ['industry', '업종'], ['size', '기업 규모'],"
assert old in s, 'settings fields'
s = s.replace(old, new)
anchor = '{FIELDS.map(([k, label]) => ('
status_block = """{company.verification_status && (
              <div className={`md:col-span-2 mb-3 rounded-lg px-4 py-3 text-sm border ${
                company.verification_status === 'approved'
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
                  : company.verification_status === 'rejected'
                    ? 'bg-rose-50 border-rose-200 text-rose-700'
                    : 'bg-amber-50 border-amber-200 text-amber-700'
              }`}>
                {company.verification_status === 'approved'
                  ? '사업자 인증 완료 — 모든 기능을 이용할 수 있습니다.'
                  : company.verification_status === 'rejected'
                    ? '사업자 인증이 거절되었습니다. 사업자등록번호를 확인하고 수정하면 다시 검증됩니다.'
                    : '사업자 인증 확인 중입니다. 확인이 완료될 때까지 데이터 메뉴 이용이 제한됩니다.'}
                {company.verification_note && <span className="block text-xs mt-1 opacity-80">{company.verification_note}</span>}
              </div>
            )}
            """
assert anchor in s, 'settings anchor'
s = s.replace(anchor, status_block + anchor, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('2. 설정 완료')

# 3) Layout.jsx
p = os.path.join(base, 'components', 'Layout.jsx')
s = io.open(p, encoding='utf-8').read()
old = "import { NavLink, Outlet, useNavigate } from 'react-router-dom'"
new = "import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'"
assert old in s, 'layout import'
s = s.replace(old, new)
old = "  { to: 'ops', label: '운영 상태', icon: '🖥️', admin: true },\n]"
new = "  { to: 'ops', label: '운영 상태', icon: '🖥️', admin: true },\n  { to: 'guide', label: '이용 안내', icon: '❓' },\n]"
assert old in s, 'layout nav'
s = s.replace(old, new)
old = "  const [unread, setUnread] = useState(0)\n  const [open, setOpen] = useState(false)"
new = "  const [unread, setUnread] = useState(0)\n  const [open, setOpen] = useState(false)\n  const [verifyStatus, setVerifyStatus] = useState(null)\n  const location = useLocation()"
assert old in s, 'layout state'
s = s.replace(old, new)
old = """    load()
    const t = setInterval(load, 30000)
    return () => { alive = false; clearInterval(t) }
  }, [])"""
new = """    load()
    const t = setInterval(load, 30000)
    return () => { alive = false; clearInterval(t) }
  }, [])

  // 사업자 인증 상태 조회 — 미승인 기업은 설정·이용 안내 외 화면을 안내 화면으로 대체
  useEffect(() => {
    api('/api/company')
      .then(c => setVerifyStatus(c.verification_status || 'approved'))
      .catch(() => setVerifyStatus('approved'))
  }, [location.pathname])"""
assert old in s, 'layout effect'
s = s.replace(old, new)
old = "<ErrorBoundary><Outlet /></ErrorBoundary>"
new = """<ErrorBoundary>
            {verifyStatus && verifyStatus !== 'approved' && !['settings', 'guide'].includes(location.pathname.split('/').pop()) ? (
              <div className="flex-1 flex items-center justify-center p-8">
                <div className="max-w-md bg-white border border-slate-200 rounded-2xl p-8 text-center shadow-sm">
                  <div className="text-4xl mb-3">{verifyStatus === 'rejected' ? '🚫' : '⏳'}</div>
                  <h2 className="text-lg font-bold text-slate-900">
                    {verifyStatus === 'rejected' ? '사업자 인증이 거절되었습니다' : '사업자 인증 확인 중입니다'}
                  </h2>
                  <p className="text-sm text-slate-500 mt-2 leading-relaxed">
                    {verifyStatus === 'rejected'
                      ? '등록하신 사업자등록번호를 확인할 수 없습니다. 기업 설정에서 번호를 수정하면 다시 검증됩니다.'
                      : '등록하신 사업자등록번호의 실제 사업자 상태를 확인하고 있습니다. 확인이 완료되면 모든 메뉴를 이용하실 수 있습니다.'}
                  </p>
                  <div className="mt-5 flex gap-2 justify-center">
                    <NavLink to="/app/settings" className="bg-brand-600 text-white text-sm rounded-lg px-4 py-2 hover:bg-brand-700">기업 설정으로 이동</NavLink>
                    <NavLink to="/app/guide" className="border border-slate-300 text-slate-600 text-sm rounded-lg px-4 py-2 hover:bg-slate-50">이용 안내 보기</NavLink>
                  </div>
                </div>
              </div>
            ) : <Outlet />}
          </ErrorBoundary>"""
assert old in s, 'layout outlet'
s = s.replace(old, new)
io.open(p, 'w', encoding='utf-8').write(s)
print('3. 레이아웃 완료')

# 4) App.jsx
p = os.path.join(base, 'App.jsx')
s = io.open(p, encoding='utf-8').read()
old = '        <Route path="settings" element={<Settings />} />'
new = '        <Route path="settings" element={<Settings />} />\n        <Route path="guide" element={<Guide />} />'
assert old in s, 'app route'
s = s.replace(old, new)
m = re.search(r"import Settings from .+\n", s)
assert m, 'app import'
s = s.replace(m.group(0), m.group(0) + "import Guide from './pages/Guide'\n", 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('4. 라우트 완료')
print('전체 완료')
