import React, { useState } from 'react'
import MarketDashboardPage from './MarketDashboardPage'

export default function Finance() {
  const [market, setMarket] = useState('SP500')
  const [range, setRange] = useState(null)
  return <MarketDashboardPage market={market} onMarket={setMarket} range={range} onRange={setRange} />
}
