import React from 'react'

const iconPaths = {
  money: 'M3 7h18v12H3z M3 10h18 M7 15h3 M7 4h10',
  trend: 'M4 17l6-6 4 3 6-8 M15 6h5v5',
  target: 'M12 3a9 9 0 1 0 9 9 M12 7a5 5 0 1 0 5 5 M12 12l7-7 M16 5h3v3',
  clock: 'M12 3a9 9 0 1 0 9 9 M12 7v5l3 2 M16 3h5v5',
  package: 'M4 7l8-4 8 4v10l-8 4-8-4z M4 7l8 4 8-4 M12 11v10 M8 5l8 4',
  factory: 'M3 20V9l6 3V9l6 3V5h6v15z M7 16h2 M12 16h2 M17 16h2',
  quality: 'M12 3l2.7 2 3.4-.1.8 3.3 2.1 2.8-2.1 2.8-.8 3.3-3.4-.1-2.7 2-2.7-2-3.4.1-.8-3.3L3 11l2.1-2.8.8-3.3 3.4.1z M9 11l2 2 4-4',
  cash: 'M4 6h16v13H4z M4 9h16 M8 14h4 M7 3h10',
}

export function metricIconType(label = '') {
  if (/현금|자금|운영자금|유동성|대출|채무|잔액/.test(label)) return 'cash'
  if (/재고|품목|구매|입고|자재/.test(label)) return 'package'
  if (/생산/.test(label)) return 'factory'
  if (/수율|불량|품질/.test(label)) return 'quality'
  if (/납기|일정|기간/.test(label)) return 'clock'
  if (/목표|달성|준수|비율|률/.test(label)) return 'target'
  if (/매출|수주|이익|수익/.test(label)) return 'trend'
  return 'money'
}

export function MetricIcon({ type = 'trend' }) {
  const d = iconPaths[type] || iconPaths.trend
  return <svg className="kpi-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d={d} /></svg>
}

export function goalTone(value, goal, direction = 'gte') {
  if (value == null || goal == null) return 'is-unknown'
  const reached = direction === 'lte' ? Number(value) <= Number(goal) : Number(value) >= Number(goal)
  return reached ? 'is-good' : 'is-warning'
}

export function statusTone(status) {
  if (status === 'available' || status === 'partial') return 'is-neutral'
  return 'is-unknown'
}

export function metricTone(value, status) {
  if (value == null || status === 'unavailable' || status === 'insufficient_data' || status === 'error') return 'is-unknown'
  return 'is-neutral'
}

export function cashTone(value, minimum) {
  if (value == null) return 'is-unknown'
  if (Number(value) < 0) return 'is-error'
  if (minimum == null) return 'is-neutral'
  return Number(value) < Number(minimum) ? 'is-warning' : 'is-good'
}

export function canCompareCompletedOrderMonths(latest, previous, asOf) {
  const currentMonth = asOf?.slice(0, 7)
  return Boolean(latest && previous && currentMonth && latest.month < currentMonth && previous.month < currentMonth)
}
