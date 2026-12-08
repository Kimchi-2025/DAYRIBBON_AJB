// 검증용 응답은 메모리에서만 구성한다. 실제 생성 API를 호출하지 않는다.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import React, { act } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createRoot } from 'react-dom/client'
import { JSDOM } from 'jsdom'
import { createServer } from 'vite'

const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
try {
  const { default: MonthlyReport, RegistryExhibit } = await vite.ssrLoadModule('/src/components/MonthlyReport.jsx')
  const snapshotRoot = path.resolve('../backend/data/executive_analysis_contexts')
  const snapshots = fs.readdirSync(snapshotRoot, { recursive: true }).filter(p => p.endsWith('.json'))
  const snapshot = JSON.parse(fs.readFileSync(path.join(snapshotRoot, snapshots[0]), 'utf8'))
  const financial = snapshot.evidence.financial
  const trend = financial.value.trend
  assert.ok(trend.length > 1)
  const exhibit = { exhibit_type: 'chart', data_ref: 'chart:fixture', title: '검증용 재무 추세', commentary: '저장된 실제 Context 자료를 렌더링합니다.', evidence_ids: [financial.id] }
  const registry = [{ id: exhibit.data_ref, data: trend, unit: 'KRW', source: 'ERP', period: financial.period }]
  const report = {
    report_title: '검증 전용 보고서 · 실제 AI 보고서 아님',
    executive_summary: { headline: '핵심 결론', selected_kpi_refs: ['kpi:test'], key_messages: ['경영진 검토'], key_risks: ['위험 확인'], growth_opportunities: [], ceo_decisions: ['결정 필요'], priority_issue_ids: [] },
    sections: [{ section_id: 'finance', title: '재무성과', headline: '재무 추세 확인', short_commentary: '원본 수치 유지', exhibits: [exhibit, { ...exhibit, exhibit_type: 'table', data_ref: 'table:fixture' }] }],
    strategy_action_plan: [], alternative_comparisons: [], evidence_and_limits: { limitations: ['검증 응답'] },
  }
  const detail = { id: 1, period: financial.period.from.slice(0, 7), content: { report, metadata: { model: '검증 응답' }, report_context: { company: snapshot.company, chart_registry: registry, table_registry: [{ id: 'table:fixture', data: trend }], kpi_registry: { items: [{ id: 'kpi:test', name: '검증 매출', value: String(financial.value.revenue), unit: 'KRW' }] }, finance_source_registry: [] } } }
  const html = renderToStaticMarkup(React.createElement(MonthlyReport, { detail }))
  assert.ok(html.includes('경영진 핵심 요약') && html.includes('검증 매출') && html.includes('보고서 목차'))
  assert.ok(html.includes(trend[0].month) && html.includes('원본 수치 유지'))
  assert.ok(renderToStaticMarkup(React.createElement(RegistryExhibit, { exhibit, registry: [] })).includes('저장되지 않았습니다'))
  const dom = new JSDOM('<div id="root"></div>', { url: 'http://localhost' })
  globalThis.window = dom.window; globalThis.document = dom.window.document
  globalThis.HTMLElement = dom.window.HTMLElement
  globalThis.IS_REACT_ACT_ENVIRONMENT = true
  globalThis.ResizeObserver = class { constructor(cb) { this.cb = cb } observe(el) { this.cb([{ target: el, contentRect: { width: 900, height: 320 } }]) } unobserve() {} disconnect() {} }
  dom.window.HTMLElement.prototype.getBoundingClientRect = () => ({ width: 900, height: 320, top: 0, left: 0, right: 900, bottom: 320 })
  const root = createRoot(document.getElementById('root'))
  await act(async () => { root.render(React.createElement(RegistryExhibit, { exhibit, registry })) })
  assert.ok(document.querySelector('.recharts-surface'), 'actual registry data must render an SVG chart')
  assert.ok(document.querySelector('.recharts-legend-wrapper'))
  await act(async () => root.unmount())
  console.log('PASS: actual saved trend chart/table, summary/KPI, missing-data rendering; no API/LLM calls')
} finally { await vite.close() }
