import assert from 'node:assert/strict'
import React, { act } from 'react'
import { JSDOM } from 'jsdom'
import { createServer } from 'vite'
import { readFileSync } from 'node:fs'

const actual = process.argv[2] ? JSON.parse(readFileSync(process.argv[2], 'utf8')) : null

const dom = new JSDOM('<div id="root"></div>', { url: 'http://localhost' })
globalThis.window = dom.window
globalThis.document = dom.window.document
globalThis.HTMLElement = dom.window.HTMLElement
globalThis.IS_REACT_ACT_ENVIRONMENT = true
globalThis.ResizeObserver = class {
  observe() {}
  disconnect() {}
}
Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: dom.window.localStorage })
Object.defineProperty(globalThis, 'sessionStorage', { configurable: true, value: dom.window.sessionStorage })
const { createRoot } = await import('react-dom/client')
const { MemoryRouter, Route, Routes } = await import('react-router-dom')
const baseline = {
  cash: { options: { capex_plan: [], receivable: [], payable: [] }, series: [] },
  inventory: { options: { material_id: 'copper', scope: 'all_planned', materials: [{ id: 'copper', name: '동박' }], receipts: [] }, series: [] },
  external: { options: { defaults: {} }, bases: {}, base_sources: {}, variable_ratio: 0.6 },
}
const response = (data, status = 200) => new Response(JSON.stringify(data), {
  status, headers: { 'Content-Type': 'application/json' },
})
const reads = []
let holdInventory = true
let releaseInventory
let emptyInventory = false
let failExternal = false
let attached = false
const strategy = { strategy_id: 'stock', name: '동박 입고 검토', problem: '재고 부족', simulation_needed: true,
  issue_ids: [], evidence_ids: [] }
const existingMessage = { id: 1, role: 'user', status: 'complete', content: '기존 재고 상담', created_at: '2026-12-02T01:00:00' }
let messages = [existingMessage]
let reply
function room() {
  return {
    id: 9, analysis_result_id: 42, strategy_id: 'stock', selected_strategy: strategy, messages,
    simulations: attached ? [{ kind: 'inventory', unit: 'kg', simulation_id: 7, as_of: '2026-12-02',
      attached_at: '2026-12-02T01:01:00', target: '동박', generated_data: true,
      baseline: { maximum_shortage: 10 }, changed: { maximum_shortage: 2, below_safety: true },
      deltas: { maximum_shortage: -8 },
      changes: [{ label: '추가 구매', after: [{ quantity: 8, date: '2026-12-05' }] }] }] : [],
  }
}
function projection(kind, attrs = {}) {
  return { ...baseline[kind], kind, status: 'available', company: '검증 기업', unit: kind === 'inventory' ? 'kg' : 'KRW',
    inputs: {}, baseline: { maximum_shortage: 10 }, changed: { maximum_shortage: 2 },
    deltas: { maximum_shortage: -8 }, limitations: [], ...attrs }
}
globalThis.fetch = async (url, { method, body }) => {
  const { pathname, searchParams } = new URL(url, dom.window.location.href)
  if (pathname.endsWith('/auth/me')) return response({ role: 'OWNER', company_name: '검증 기업' })
  if (actual) {
    const { meeting, baseline } = actual
    if (pathname === '/api/strategy-meetings') return response({ items: [meeting] })
    if (pathname === '/api/strategy-meetings/' + meeting.id) return response(meeting)
    if (pathname.endsWith('/ai-analysis')) return response({ id: meeting.analysis_result_id, analysis: {
      strategies: meeting.strategies, key_issues: meeting.key_issues,
    } })
    if (pathname.endsWith('/presets')) return response({ presets: [] })
    if (pathname.endsWith('/history')) return response([])
    if (pathname.endsWith('/baseline')) {
      assert.equal(searchParams.get('strategy_id'), meeting.strategy_id)
      return response(baseline)
    }
    throw new Error('Unexpected request: ' + pathname)
  }
  if (pathname.endsWith('/ai-analysis')) return response({ id: 42, analysis: { strategies: [strategy] } })
  if (pathname === '/api/strategy-meetings') {
    assert.equal(method, 'GET')
    return response({ items: [{ id: 9, analysis_result_id: 42, strategy_id: 'stock' }] })
  }
  if (pathname === '/api/strategy-meetings/9') return response(room())
  if (pathname === '/api/strategy-meetings/9/messages') {
    await new Promise(resolve => { reply = resolve })
    messages = [existingMessage, { ...existingMessage, id: 2, content: JSON.parse(body).content, created_at: '2026-12-02T01:02:00' },
      { id: 3, role: 'assistant', status: 'complete', content: '다음 입고를 확인하세요.', created_at: '2026-12-02T01:03:00' }]
    return response(room())
  }
  if (pathname === '/api/strategy-meetings/9/simulations/7') {
    assert.equal(method, 'PUT')
    attached = true
    return response({ simulation_id: 7 })
  }
  if (pathname.endsWith('/presets')) return response({ presets: [] })
  if (pathname.endsWith('/history')) return response([])
  if (pathname.endsWith('/scenarios')) {
    assert.equal(method, 'POST')
    assert.equal(searchParams.get('save'), 'true')
    assert.equal(JSON.parse(body).meeting_id, '9')
    return response(projection('inventory', { id: 7, strategy: { meeting_id: 9, name: strategy.name } }))
  }
  assert.ok(pathname.endsWith('/baseline'), pathname)
  const linked = searchParams.get('strategy_id') === 'stock'
  const kind = searchParams.get('kind') || (linked ? 'inventory' : 'cash')
  reads.push(kind)
  if (kind === 'inventory' && holdInventory) await new Promise(resolve => { releaseInventory = resolve })
  if (kind === 'inventory' && emptyInventory) return response({ kind, status: 'unavailable', reason: 'ERP 자료 없음' })
  if (kind === 'external' && failExternal) return response({ detail: '조회 오류 검증' }, 503)
  return response(projection(kind, linked ? { strategy: { name: strategy.name, analysis_as_of: '2026-12-02' } } : {}))
}

const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
async function verify() {
  const { default: Simulation } = await vite.ssrLoadModule('/src/pages/Simulation.jsx')
  const { default: AiAnalysis } = await vite.ssrLoadModule('/src/pages/AiAnalysis.jsx')
  const { AuthProvider } = await vite.ssrLoadModule('/src/auth.jsx')
  const root = createRoot(document.getElementById('root'))
  localStorage.setItem('dayribbon_token', 'test-session')
  const mount = path => act(async () => root.render(React.createElement(MemoryRouter, {
    key: path, initialEntries: [path], future: { v7_startTransition: true, v7_relativeSplatPath: true },
  }, React.createElement(AuthProvider, null, React.createElement(Routes, null,
    React.createElement(Route, { path: '/app/simulation', element: React.createElement(Simulation) }),
    React.createElement(Route, { path: '/app/analysis', element: React.createElement(AiAnalysis) }))))))
  if (actual) {
    const { meeting, baseline } = actual
    const path = '/app/analysis?tab=room&meeting_id=' + meeting.id
    const expected = ['message-5', 'message-6', 'simulation-3', 'message-7', 'message-8',
      'simulation-4', 'message-9', 'message-10']
    const order = () => [...document.querySelectorAll('.strategy-room__messages [data-event]')].map(node => node.dataset.event)
    await mount(path)
    assert.deepEqual(order(), expected)
    assert.match(document.querySelector('[data-event="message-9"]').textContent, /참조한 시뮬레이션 #4/)
    assert.doesNotMatch(document.querySelector('[data-event="message-7"]').textContent, /참조한 시뮬레이션/)
    await act(async () => {
      const cards = [...document.querySelectorAll('.strategy-room__simulations button')]
      cards.forEach(button => button.click())
      const transcript = document.querySelector('.strategy-room__transcript')
      transcript.scrollTop = 40
      transcript.dispatchEvent(new dom.window.Event('scroll'))
    })
    const simLink = [...document.querySelectorAll('a')].find(link => link.textContent.trim() === '시뮬레이션 검토')
    await act(async () => simLink.click())
    assert.equal(document.querySelector('.risk-sim__tabs [aria-pressed="true"]').textContent, '재고 및 공급망')
    assert.ok([...document.querySelectorAll('select')].some(node => node.value === baseline.initial_targets.material_id))
    // 같은 실제 첨부 시점을 KST 오프셋으로 보내도 순서는 같다.
    const sim = meeting.simulations.find(item => item.simulation_id === 4)
    sim.attached_at = sim.attached_at.replace('T02:', 'T11:').replace('Z', '+09:00')
    await mount(path + '&check=reopen')
    assert.deepEqual(order(), expected)
    assert.equal(document.querySelector('.strategy-room__transcript').scrollTop, 40)
    await act(async () => root.unmount())
    console.log('PASS: 실제 API 응답의 동박 선택, 타임라인, 참조 표시 및 재접속')
    return
  }
  await mount('/app/simulation')
  const click = async name => {
    const tab = [...document.querySelectorAll('.risk-sim__tabs button')].find(el => el.textContent === name)
    assert.ok(tab, name)
    await act(async () => tab.click())
  }
  assert.match(document.body.textContent, /추가 자금 조달/)
  await click('재고 및 공급망')
  assert.equal(document.querySelector('.risk-sim__results').getAttribute('aria-busy'), 'true')
  assert.doesNotMatch(document.body.textContent, /추가 자금 조달/)
  await click('외부환경 위험')
  assert.equal(document.querySelectorAll('input[type="range"]').length, 4)
  await act(async () => releaseInventory())
  assert.equal(document.querySelectorAll('input[type="range"]').length, 4)
  holdInventory = false
  await click('재고 및 공급망')
  assert.match(document.body.textContent, /동박/)
  await click('자금 및 투자')
  assert.match(document.body.textContent, /일별 현금흐름 전망/)
  emptyInventory = true
  await click('재고 및 공급망')
  assert.match(document.body.textContent, /ERP 자료 없음/)
  failExternal = true
  await click('외부환경 위험')
  assert.match(document.body.textContent, /조회 오류 검증/)
  assert.doesNotMatch(document.body.textContent, /ERP 자료 없음/)
  assert.deepEqual([...new Set(reads)], ['cash', 'inventory', 'external'])
  emptyInventory = false
  await mount('/app/analysis?tab=room&meeting_id=9')
  assert.match(document.body.textContent, /기존 재고 상담/)
  const simLink = [...document.querySelectorAll('a')].find(link => link.textContent.trim() === '시뮬레이션 검토')
  assert.match(simLink.getAttribute('href'), /meeting_id=9/)
  await act(async () => simLink.click())
  assert.equal(document.querySelector('.risk-sim__tabs [aria-pressed="true"]').textContent, '재고 및 공급망')
  await act(async () => document.querySelector('button[type="submit"]').click())
  const attach = [...document.querySelectorAll('button')].find(button => button.textContent === '결과 첨부 후 회의로 돌아가기')
  await act(async () => attach.click())
  assert.match(document.body.textContent, /기존 재고 상담/)
  assert.match(document.querySelector('.strategy-room__simulations').textContent, /시뮬레이션 #7/)
  assert.match(document.querySelector('.strategy-room__simulations').textContent, /추가 구매.*개선.*안전재고 미달/)
  assert.equal(document.querySelector('.strategy-room__simulations a').getAttribute('href'), '/app/simulation?simulation_id=7')
  const textarea = document.querySelector('textarea')
  await act(async () => {
    Object.getOwnPropertyDescriptor(dom.window.HTMLTextAreaElement.prototype, 'value').set.call(textarea, '첨부 결과로 다음 입고를 검토해 줘')
    textarea.dispatchEvent(new dom.window.Event('input', { bubbles: true }))
  })
  await act(async () => document.querySelector('.strategy-room__composer').dispatchEvent(
    new dom.window.Event('submit', { bubbles: true, cancelable: true })))
  assert.equal(typeof reply, 'function')
  const transcript = document.querySelector('.strategy-room__transcript')
  await act(async () => {
    transcript.scrollTop = 40
    transcript.dispatchEvent(new dom.window.Event('scroll'))
  })
  await act(async () => reply())
  const order = () => [...document.querySelectorAll('.strategy-room__messages [data-event]')].map(node => node.dataset.event)
  assert.deepEqual(order(), ['message-1', 'simulation-7', 'message-2', 'message-3'])
  assert.equal(transcript.scrollTop, 40)
  await mount('/app/simulation')
  await mount('/app/analysis?tab=room&meeting_id=9')
  assert.deepEqual(order(), ['message-1', 'simulation-7', 'message-2', 'message-3'])
  assert.equal(document.querySelector('.strategy-room__transcript').scrollTop, 40)
  await act(async () => root.unmount())
  console.log('PASS: 세 탭 조회, 회의 첨부, 질문·답변 순서 및 재접속 스크롤 복원')
}
try {
  await verify()
} finally {
  await vite.close()
  dom.window.close()
}
