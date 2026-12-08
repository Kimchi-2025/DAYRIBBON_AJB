import { JSDOM } from 'jsdom'
import { createServer } from 'vite'
import React from 'react'
import { createRoot } from 'react-dom/client'

const dom = new JSDOM('<div id="root"></div>', { pretendToBeVisual: true })
globalThis.window = dom.window
globalThis.document = dom.window.document
Object.defineProperty(globalThis, 'navigator', { value: dom.window.navigator, configurable: true })
globalThis.HTMLElement = dom.window.HTMLElement
globalThis.SVGElement = dom.window.SVGElement
globalThis.requestAnimationFrame = cb => setTimeout(cb, 0)
globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} }
Object.defineProperty(dom.window.HTMLElement.prototype, 'getBoundingClientRect', { value: () => ({ width: 800, height: 230, top: 0, left: 0, right: 800, bottom: 230 }) })
const server = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
try {
  const { default: FinancialAnalysis } = await server.ssrLoadModule('/src/pages/FinancialAnalysis.jsx')
  const financial = { period: { from: '2026-11-01' }, value: { revenue: 1200000000, operating_profit: 200000000, costs: { materials: 400000000, labor: 300000000, other: 300000000 }, previous_month_costs: { month: '2026-10', revenue: 1000000000, operating_profit: 100000000, materials: 400000000, labor: 200000000, other: 300000000 }, trend: [], products: [], customers: [] } }
  const root = createRoot(document.getElementById('root'))
  root.render(React.createElement(FinancialAnalysis, { financial, goals: {} }))
  await new Promise(resolve => setTimeout(resolve, 500))
  const labels = [...document.querySelectorAll('.recharts-label')].map(node => node.textContent)
  if (!document.body.textContent.includes('영업이익 변화 요인') || !document.body.textContent.includes('+2억') || !document.body.textContent.includes('-1억')) throw new Error(`워터폴 라벨이 표시되지 않음: ${labels.join(', ')}`)
  console.log('런타임 렌더링 통과: 워터폴 양수·음수 라벨')
  root.unmount()
} finally {
  await server.close()
  dom.window.close()
}
