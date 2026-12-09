import assert from 'node:assert/strict'
import React, { act } from 'react'
import { JSDOM } from 'jsdom'
import { createServer } from 'vite'

const dom = new JSDOM('<div id="root"></div>', { url: 'http://localhost' })
globalThis.window = dom.window
globalThis.document = dom.window.document
globalThis.IS_REACT_ACT_ENVIRONMENT = true
globalThis.localStorage = dom.window.localStorage
localStorage.setItem('dayribbon_token', 'test-session')
const { createRoot } = await import('react-dom/client')
const { MemoryRouter, Route, Routes, useLocation, useNavigate } = await import('react-router-dom')
const h = React.createElement
const response = (data, status = 200) => new Response(JSON.stringify(data), {
  status, headers: { 'Content-Type': 'application/json' },
})
const links = { analysis_result_id: 46, strategy_id: 'S02', meeting_id: 3 }
let stored = null
let failDelete = true
const prompts = []
let approve = true
window.confirm = message => { prompts.push(message); return approve }
globalThis.fetch = async (url, { method, body }) => {
  const path = new URL(url, window.location.href).pathname
  if (path === '/api/auth/me') return response({ role: 'OWNER' })
  if (path === '/api/decisions/context') return response({
    links, strategy: { name: '연결 전략', actions: ['조건 협의'] }, issues: [], evidence: [],
  })
  if (path === '/api/decisions' && method === 'GET') return response({ items: stored ? [stored] : [] })
  if (path === '/api/decisions' && method === 'POST') {
    const payload = JSON.parse(body)
    assert.equal(payload.decision, '수용')
    assert.equal(payload.status, '진행 중')
    assert.equal(payload.meeting_id, 3)
    stored = { ...payload, id: 7, follow_ups: [{ id: 8, decision_id: 7, title: '저장된 과제',
      description: '진행률 갱신 확인', assignee: '담당자', due_date: '2026-12-20', status: '등록' }] }
    return response(stored)
  }
  if (path === '/api/decisions/7' && method === 'PATCH') {
    const payload = JSON.parse(body)
    assert.equal(payload.status, '처리 완료')
    assert.equal(payload.confirm_incomplete, true)
    stored = { ...stored, status: payload.status }
    return response(stored)
  }
  if (path === '/api/follow-ups/8' && method === 'PATCH') {
    const payload = JSON.parse(body)
    stored.follow_ups[0] = { ...stored.follow_ups[0], ...payload }
    return response(stored.follow_ups[0])
  }
  if (path === '/api/decisions/7' && method === 'DELETE') {
    if (failDelete) return response({ detail: '삭제 요청 실패' }, 500)
    stored = null
    return response({ id: 7, deleted: true })
  }
  throw new Error('검증에서 처리하지 않은 요청 ' + path)
}

const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
try {
  const { default: Decisions } = await vite.ssrLoadModule('/src/pages/Decisions.jsx')
  const { AuthProvider } = await vite.ssrLoadModule('/src/auth.jsx')
  const root = createRoot(document.getElementById('root'))
  let navigate, current
  function Locator() {
    navigate = useNavigate()
    const { pathname, search } = useLocation()
    current = pathname + search
    return null
  }
  let renderCount = 0
  async function mount(path) {
    await act(async () => root.render(h(MemoryRouter, {
      key: ++renderCount, initialEntries: [path], future: { v7_startTransition: true, v7_relativeSplatPath: true },
    }, h(AuthProvider, null, h(Locator), h(Routes, null,
      h(Route, { path: '/app/decisions', element: h(Decisions) }),
      h(Route, { path: '/app/analysis', element: h('p', null, '전략 회의 페이지') }),
    )))))
  }
  const text = () => document.body.textContent
  const activeTab = () => document.querySelector('nav button[aria-pressed="true"]').textContent
  async function click(label, selector = 'button') {
    const node = [...document.querySelectorAll(selector)].find(item => item.textContent.trim() === label)
    assert.ok(node, label)
    await act(async () => node.click())
  }

  await mount('/app/decisions?create=1&meeting_id=3')
  assert.equal(activeTab(), '전체 0')
  await act(async () => {
    const reason = document.querySelector('[name="reason"]')
    Object.getOwnPropertyDescriptor(dom.window.HTMLTextAreaElement.prototype, 'value').set.call(reason, '직접 저장한 사유')
    reason.dispatchEvent(new window.Event('input', { bubbles: true }))
    const select = [...document.querySelectorAll('form select')].find(node => [...node.options].some(o => o.value === '수용'))
    select.value = '수용'
    select.dispatchEvent(new window.Event('change', { bubbles: true }))
  })
  await click('결정 저장')
  assert.equal(activeTab(), '진행 중 1')
  assert.match(current, /decision_id=7/)
  await click('전략 회의 ↗', 'a')
  assert.match(text(), /전략 회의 페이지/)
  await act(async () => navigate(-1))
  assert.match(text(), /직접 저장한 사유.*저장된 과제/)
  await mount(current)
  assert.match(text(), /직접 저장한 사유.*저장된 과제/)
  assert.match(text(), /후속 조치 0\/1 완료 · 0%/)
  await click('수정')
  await act(async () => {
    const status = document.querySelector('form select')
    Object.getOwnPropertyDescriptor(dom.window.HTMLSelectElement.prototype, 'value').set.call(status, '완료')
    status.dispatchEvent(new window.Event('change', { bubbles: true }))
  })
  await click('저장')
  assert.equal(stored.follow_ups[0].status, '완료')
  assert.match(text(), /후속 조치 1\/1 완료 · 100%/)
  assert.equal(document.querySelector('[role="progressbar"]').getAttribute('aria-valuenow'), '100')
  await click('수정')
  await act(async () => {
    const status = document.querySelector('form select')
    Object.getOwnPropertyDescriptor(dom.window.HTMLSelectElement.prototype, 'value').set.call(status, '등록')
    status.dispatchEvent(new window.Event('change', { bubbles: true }))
  })
  await click('저장')
  assert.match(text(), /후속 조치 0\/1 완료 · 0%/)

  approve = false
  await click('처리 완료')
  assert.equal(stored.status, '진행 중')
  assert.match(prompts.at(-1), /미완료 후속 조치가 1건/)
  approve = true
  await click('처리 완료')
  assert.equal(activeTab(), '처리 완료 1')
  await click('진행 중 0')
  assert.doesNotMatch(text(), /직접 저장한 사유/)
  await click('전체 1')
  await act(async () => document.querySelector('button[aria-expanded="false"]').click())
  await click('삭제')
  assert.match(text(), /삭제 요청 실패/)
  assert.equal(activeTab(), '전체 1')
  failDelete = false
  await click('삭제')
  assert.equal(activeTab(), '전체 0')
  assert.doesNotMatch(text(), /직접 저장한 사유/)
  await mount(current)
  assert.equal(activeTab(), '전체 0')
  await act(async () => root.unmount())
  console.log('PASS: 등록·재진입·탭·삭제 및 후속 조치 완료 즉시 진행률 갱신')
} finally {
  await vite.close()
  dom.window.close()
}
