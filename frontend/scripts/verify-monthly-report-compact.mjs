// 실제 저장 보고서를 읽기 전용으로 렌더링한다. API/LLM 호출 및 DB 쓰기 없음.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import React, { act } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createRoot } from 'react-dom/client'
import { JSDOM } from 'jsdom'
import { createServer } from 'vite'

const detail = JSON.parse(execFileSync('python', ['-X', 'utf8', '-c', `
import sqlite3,json
c=sqlite3.connect('file:../backend/data/dayribbon.db?mode=ro',uri=True)
for rid,period,created,raw in c.execute('select id,period,created_at,content from reports order by id desc'):
 d=json.loads(raw)
 if d.get('report_type')=='ai_monthly_editor' and d.get('report_context'):
  print(json.dumps(dict(id=rid,period=period,created_at=created,content=d),ensure_ascii=False));break
else: raise RuntimeError('No saved AI report with registry')
`], { encoding: 'utf8', maxBuffer: 20 * 1024 * 1024 }))
const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
try {
  const { default: MonthlyReport, RegistryTable, RegistryExhibit } = await vite.ssrLoadModule('/src/components/MonthlyReport.jsx')
  const before = JSON.stringify(detail)
  const doc = new JSDOM(renderToStaticMarkup(React.createElement(MonthlyReport, { detail }))).window.document
  const report = detail.content.report
  // 저장된 원문은 접힌 상세 영역에도 빠짐없이 보존한다.
  for (const key of ['key_messages', 'key_risks', 'growth_opportunities', 'ceo_decisions']) {
    for (const message of report.executive_summary[key] || []) assert.ok(doc.body.textContent.includes(message), key)
  }
  for (const section of report.sections) {
    assert.ok(doc.body.textContent.includes(section.short_commentary))
    for (const exhibit of section.exhibits) assert.ok(doc.body.textContent.includes(exhibit.commentary))
  }
  for (const plan of report.strategy_action_plan) {
    for (const field of ['actions', 'constraints', 'metrics', 'effects']) for (const line of plan[field]) assert.ok(doc.body.textContent.includes(line), field)
  }
  for (const comparison of report.alternative_comparisons) {
    for (const line of [...comparison.alternatives, ...comparison.comparison, ...comparison.conditions, comparison.recommendation]) assert.ok(doc.body.textContent.includes(line))
  }
  assert.equal(doc.querySelectorAll('details[open]').length, 0)
  assert.ok(!/\?{3}|\uFFFD/.test(doc.body.textContent), 'UTF-8 headings and contents')
  const allText = doc.body.textContent.length
  const visible = doc.cloneNode(true)
  visible.querySelectorAll('details').forEach(el => el.replaceWith(el.querySelector('summary')?.textContent || ''))
  const visibleText = visible.body.textContent.length
  assert.ok(visibleText < allText * .65, 'details must reduce initial reading volume')
  const cash = detail.content.report_context.table_registry.find(e => e.name === 'cash_flow')
  const tableDoc = new JSDOM(renderToStaticMarkup(React.createElement(RegistryTable, { value: cash.data }))).window.document
  tableDoc.querySelectorAll('details').forEach(el => el.remove())
  for (const scenario of Object.values(cash.data).filter(v => v?.scenario)) {
    assert.ok(tableDoc.body.textContent.includes(scenario.minimum_balance.toLocaleString('ko-KR', { maximumFractionDigits: 2 })))
  }
  assert.equal(JSON.stringify(detail), before)
  console.log(`PASS 1: saved report ${detail.id}; full prose preserved, scenario amounts visible, details closed; visible/all text ${visibleText}/${allText} (${Math.round(visibleText/allText*100)}%, not a before/after screen measurement)`)

  const dom = new JSDOM('<div id="root"></div>', { url: 'http://localhost' })
  globalThis.window = dom.window; globalThis.document = dom.window.document
  globalThis.HTMLElement = dom.window.HTMLElement; globalThis.IS_REACT_ACT_ENVIRONMENT = true
  globalThis.ResizeObserver = class { constructor(cb) { this.cb = cb } observe(el) { this.cb([{ target: el, contentRect: { width: 900, height: 240 } }]) } unobserve() {} disconnect() {} }
  dom.window.HTMLElement.prototype.getBoundingClientRect = () => ({ width: 900, height: 240, top: 0, left: 0, right: 900, bottom: 240 })
  const root = createRoot(document.getElementById('root'))
  const registry = detail.content.report_context.chart_registry
  const entry = registry.find(e => Array.isArray(e.data) && e.data.some(r => typeof r.operating_margin_percent === 'number'))
  assert.ok(entry)
  const exhibit = { title: '저장 재무 자료 검증', exhibit_type: 'chart', data_ref: entry.id }
  await act(async () => root.render(React.createElement(RegistryExhibit, { exhibit, registry })))
  assert.ok(document.querySelector('.recharts-surface'))
  assert.ok(document.querySelector('.recharts-bar'))
  assert.equal(document.querySelectorAll('.recharts-line').length, 0)
  const legend = [...document.querySelectorAll('.recharts-legend-item')].find(el => el.textContent.includes('영업이익률'))
  assert.ok(legend)
  await act(async () => legend.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true })))
  assert.ok(document.querySelector('.recharts-line'))
  assert.equal(document.querySelectorAll('.recharts-bar').length, 0)
  await act(async () => root.unmount())
  console.log('PASS 2: saved registry SVG chart and legend switch; amount and percentage series shown separately')
} finally { await vite.close() }
