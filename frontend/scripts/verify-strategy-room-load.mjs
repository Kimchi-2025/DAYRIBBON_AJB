import assert from 'node:assert/strict'
import React, { act } from 'react'
import { JSDOM } from 'jsdom'
import { createServer } from 'vite'

const dom = new JSDOM('<div id="root"></div>', { url: 'http://localhost' })
globalThis.window = dom.window
globalThis.document = dom.window.document
globalThis.HTMLElement = dom.window.HTMLElement
Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: dom.window.localStorage })
globalThis.IS_REACT_ACT_ENVIRONMENT = true
const { createRoot } = await import('react-dom/client')

const strategy = { strategy_id: 'S1', name: '자금 집행 검토', priority: 'high', problem: '현금 확보',
  issue_ids: ['I1'], evidence_ids: ['cash_flow:2026-12-02:ERP'], actions: ['필수 지출 우선순위 조정'],
  timing: '다음 자금 집행 전', costs_constraints: ['운전자금 여력 확인'] }
const issue = { issue_id: 'I1', title: '현금 전망', evidence_ids: ['cash_flow:2026-12-02:ERP'] }
const analysis = { id: 46, as_of: '2026-12-02', financial_period: { from: '2026-11-01', to: '2026-11-30' },
  analysis: { strategies: [strategy], key_issues: [issue, { title: '동박 재고' }, { title: '매출 감소' }, { title: '성장 기회' }],
    executive_summary: { key_kpis: [{ name: '가용 현금', value: '확인 필요', unit: '원', evidence_ids: ['cash_flow:2026-12-02:ERP'] }] } } }
const answer = '# 검토 결론\n\n**확인 필요** cash_flow:2026-12-02:ERP\n\n| 대안 | 비용 |\n| --- | --- |\n| 보류 | 미확정 |\n\n<img src=x onerror=alert(1)>'
const rooms = new Map()
const requests = []
const base = '/api/strategy-meetings'
const questionsPath = base + '/analyses/' + analysis.id + '/questions'
const tailored = [null, 'S1'].flatMap(strategy_id => Array.from({ length: strategy_id ? 3 : 1 }, (_, i) => ({
  question_id: (strategy_id || 'general') + i, title: '맞춤 안건 ' + i,
  question: (strategy_id ? '전략별' : '전사') + ' 자금 대안 ' + i + '를 비교할까요?',
  strategy_id, issue_ids: ['I1'], evidence_ids: ['cash_flow:2026-12-02:ERP'],
})))
let savedQuestions = []
let failQuestions = true
let fail = false
let release
const response = (data, status = 200) => new Response(JSON.stringify(data), {
  status, headers: { 'Content-Type': 'application/json' },
})
globalThis.fetch = async (url, { method, body }) => {
  const path = new URL(url, dom.window.location.href).pathname
  const payload = body ? JSON.parse(body) : null
  requests.push({ path, method, payload })
  if (path === '/api/management-analysis/ai-analysis') return response(analysis)
  if (path === questionsPath) {
    if (method === 'GET' && failQuestions) return response({ detail: '저장 질문 조회 실패' }, 500)
    if (method === 'POST' && failQuestions) return response({ detail: '맞춤 질문 검증 실패' }, 502)
    if (method === 'POST') savedQuestions = tailored
    return response({ questions: savedQuestions, source: savedQuestions.length ? 'llm' : null, generating: false })
  }
  if (path === base && method === 'GET') return response({ items: [...rooms.values()], total: rooms.size })
  if (path === base && method === 'POST') {
    const room = { ...payload, id: rooms.size + 1, as_of: analysis.as_of, financial_period: analysis.financial_period,
      selected_strategy: payload.strategy_id ? strategy : null, strategies: [strategy], key_issues: [issue], messages: [], generating: false }
    rooms.set(room.id, room)
    return response(room, 201)
  }
  const room = rooms.get(Number(path.split('/')[3]))
  if (room && method === 'GET') return response(room)
  if (room && method === 'POST' && path.endsWith('/messages')) {
    if (room.id === 1 && !fail) await new Promise(resolve => { release = resolve })
    room.messages.push({ id: room.messages.length + 1, role: 'user', content: payload.content, status: fail ? 'failed' : 'complete' })
    if (fail) return response({ detail: '모의 AI 응답 실패' }, 502)
    room.messages.push({ id: room.messages.length + 1, role: 'assistant', content: answer })
    return response(room)
  }
  throw new Error('unexpected request ' + path)
}

const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
try {
  const { default: Room } = await vite.ssrLoadModule('/src/components/StrategyMeetingRoom.jsx')
  const root = createRoot(document.getElementById('root'))
  const click = button => act(async () => button.click())
  const submit = () => act(async () => document.querySelector('form').dispatchEvent(new dom.window.Event('submit', { bubbles: true, cancelable: true })))
  await act(async () => root.render(React.createElement(Room, { canWrite: true, companyName: '검증 기업' })))
  const topics = () => [...document.querySelectorAll('.strategy-room__topics button')]
  const assertGeneralWelcome = () => {
    const welcome = document.querySelector('.strategy-room__welcome--general')
    assert.equal(welcome.children.length, 3)
    assert.equal(welcome.querySelector('h3').textContent, '어떤 경영 결정을 검토할까요?')
    assert.equal(welcome.querySelector('p').textContent, '왼쪽에서 추천 전략을 선택하거나, 검토할 안건을 직접 입력하세요.')
    assert.equal(topics().length, 0)
    assert.equal(document.querySelector('.strategy-room__sidebar [aria-pressed="true"]'), null)
    assert.equal(document.querySelector('textarea').disabled, false)
  }
  assertGeneralWelcome()
  assert.match(document.body.textContent, /검증 기업.*2026-11/)
  assert.match(document.querySelector('.strategy-room__source').textContent, /분석 대상 2026-11.*저장된 AI 경영 분석/)
  assert.match(document.body.textContent, /우선순위 높음/)
  assert.match(document.body.textContent, /저장된 회의가 없습니다/)
  assert.equal(requests.filter(r => r.method === 'POST').length, 0)
  assert.equal(requests.filter(r => r.path === questionsPath).length, 0)

  const textarea = document.querySelector('textarea')
  await act(async () => {
    Object.getOwnPropertyDescriptor(dom.window.HTMLTextAreaElement.prototype, 'value').set.call(textarea, '자유 질문')
    textarea.dispatchEvent(new dom.window.Event('input', { bubbles: true }))
  })
  await submit()
  assert.match(document.body.textContent, /답변을 작성하고 있습니다/)
  assert.match(document.querySelector('.strategy-room__sidebar').textContent, /저장된 회의가 없습니다/)
  assert.ok(document.querySelector('[aria-label="질문 전송"]').disabled)
  await submit()
  assert.equal(requests.filter(r => r.path.endsWith('/messages')).length, 1)
  await act(async () => release())
  assert.deepEqual(requests.filter(r => r.method === 'POST').map(r => r.payload),
    [{ analysis_result_id: 46, strategy_id: null }, { content: '자유 질문' }])

  const strategyButton = [...document.querySelectorAll('button')].find(button => button.textContent.includes('우선순위 높음'))
  await click(strategyButton)
  assert.match(document.querySelector('.strategy-room__welcome h3').textContent, /자금 집행 검토.*상담/)
  assert.equal(document.querySelector('.strategy-room__welcome p').textContent, '현금 확보')
  assert.equal(topics().length, 0)
  assert.equal(requests.filter(r => r.path === questionsPath && r.method === 'GET').length, 1)
  const generate = () => [...document.querySelectorAll('button')].find(button => button.textContent === '맞춤 질문 생성')
  assert.match(document.body.textContent, /저장 질문 조회 실패/)
  assert.ok(generate())
  await click(generate())
  assert.match(document.body.textContent, /맞춤 질문 검증 실패/)
  assert.equal(topics().length, 0)
  assert.ok(generate())
  assert.equal(textarea.disabled, false)
  failQuestions = false
  await click(generate())
  assert.deepEqual(topics().map(card => card.querySelector('strong + span').textContent),
    tailored.filter(item => item.strategy_id === 'S1').map(item => item.question))
  assert.equal(generate(), undefined)
  assert.match(document.querySelector('.strategy-room__question-heading').textContent, /기업 맞춤 상담 질문/)
  const newRoom = [...document.querySelectorAll('button')].find(button => button.textContent.includes('새 전략 회의'))
  await click(newRoom)
  assertGeneralWelcome()
  await click(strategyButton)
  assert.equal(requests.filter(r => r.path === questionsPath && r.method === 'GET').length, 1)
  await click(document.querySelector('.strategy-room__topics button'))
  assert.equal(rooms.get(2).strategy_id, 'S1')
  assert.equal(rooms.get(2).messages[0].content, tailored.find(item => item.strategy_id === 'S1').question)
  assert.equal(document.querySelector('.strategy-room__welcome'), null)
  assert.ok(document.querySelector('.strategy-room__messages'))
  assert.equal(document.querySelector('table td').textContent, '보류')
  assert.match(document.querySelector('.strategy-room__evidence').textContent, /현금 전망.*cash_flow:2026-12-02:ERP/)
  assert.equal(document.querySelector('img'), null)
  let copied
  Object.defineProperty(globalThis.navigator, 'clipboard', { configurable: true, value: { writeText: async text => { copied = text } } })
  await click(document.querySelector('.strategy-room__copy button'))
  assert.equal(copied, answer)

  const count = requests.filter(r => r.method === 'POST').length
  const previous = [...document.querySelectorAll('button')].find(button => button.textContent.includes('회의 #1'))
  await click(previous)
  assert.equal(previous.getAttribute('aria-pressed'), 'true')
  assert.match(document.body.textContent, /자유 질문/)
  assert.equal(requests.filter(r => r.method === 'POST').length, count)

  fail = true
  await act(async () => {
    Object.getOwnPropertyDescriptor(dom.window.HTMLTextAreaElement.prototype, 'value').set.call(textarea, '실패 확인 질문')
    textarea.dispatchEvent(new dom.window.Event('input', { bubbles: true }))
  })
  await submit()
  assert.match(document.body.textContent, /모의 AI 응답 실패/)
  assert.match(document.body.textContent, /질문 다시 입력/)
  assert.equal(textarea.value, '실패 확인 질문')
  assert.equal(requests.filter(r => r.method === 'POST').length, count + 1)
  await act(async () => root.unmount())
  console.log('PASS: 조회 실패 후 생성 버튼 유지, 생성된 카드만 표시, 빈 회의 제외 및 상담 전환')
} finally {
  await vite.close()
  dom.window.close()
}
