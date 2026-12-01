import { api } from '../api'

const marketCache = new Map()
function marketSeries(market, interval = '1d', options = {}) {
  const query = new URLSearchParams({ interval })
  Object.entries(options).forEach(([key, value]) => { if (value != null) query.set(key, String(value)) })
  const path = `/api/finance/official-events/market-series/${encodeURIComponent(market)}?${query}`
  if (!marketCache.has(path)) {
    const request = api(path).catch(error => { marketCache.delete(path); throw error })
    if (marketCache.size >= 40) marketCache.delete(marketCache.keys().next().value)
    marketCache.set(path, request)
  }
  return marketCache.get(path)
}

export const financeApi = {
  marketSeries,
  marketHistoryCatalog: () => api('/api/finance/official-events/market-history/catalog'),
  indicators: () => api('/api/finance/official-events/indicators'),
  indicatorSeries: id => api(`/api/finance/official-events/indicators/${encodeURIComponent(id)}/series`),
  marketComparison: (first, second, days) => api(
    `/api/finance/official-events/market-comparison?first=${encodeURIComponent(first)}&second=${encodeURIComponent(second)}${days == null ? '' : `&days=${days}`}&max_points=600`,
  ),
}
