import { api } from '../api'

// Successful JSON GETs are shared while in flight and expire by data cadence.
const cache = new Map()
const pending = new Map()
const MAX_ENTRIES = 64
const MAX_CACHE_BYTES = 1024 * 1024
const MAX_CACHE_TOTAL_BYTES = 8 * 1024 * 1024
let cacheBytes = 0
const now = () => Date.now()
function request(path, {ttl = 60_000, refresh = false, validate = () => true} = {}) {
  const key = path
  if (refresh) { cacheBytes -= cache.get(key)?.bytes || 0; cache.delete(key); pending.delete(key) }
  const cached = cache.get(key)
  if (!refresh && cached && cached.expires > now()) return Promise.resolve(cached.value)
  if (pending.has(key)) return pending.get(key)
  const requestPath = refresh ? `${path}${path.includes('?') ? '&' : '?'}refresh=true` : path
  const promise = api(requestPath).then(value => {
    if (!value || typeof value !== 'object' || Array.isArray(value) || value.detail
        || ['error', 'timeout', 'unavailable'].includes(value.status) || !validate(value))
      throw new Error('Finance 응답 형식이 올바르지 않습니다.')
    const serialized = JSON.stringify(value)
    const bytes = new TextEncoder().encode(serialized).byteLength
    if (bytes <= MAX_CACHE_BYTES) {
      cacheBytes -= cache.get(key)?.bytes || 0
      cache.set(key, {value, expires: now() + ttl, bytes})
      cacheBytes += bytes
      while (cache.size > MAX_ENTRIES || cacheBytes > MAX_CACHE_TOTAL_BYTES) {
        const oldest = cache.keys().next().value
        cacheBytes -= cache.get(oldest)?.bytes || 0
        cache.delete(oldest)
      }
    }
    return value
  }).finally(() => { if (pending.get(key) === promise) pending.delete(key) })
  pending.set(key, promise)
  return promise
}
function marketSeries(market, interval = '1d', options = {}) {
  const {refresh, ...params} = options
  const query = new URLSearchParams({interval})
  Object.entries(params).sort(([left], [right]) => left.localeCompare(right)).forEach(([key, value]) => { if (value != null) query.set(key, String(value)) })
  const longRange = params.start || params.end || params.max_points > 450
  const ttl = longRange ? 300_000 : ['1s', '1m'].includes(interval) ? 15_000 : 60_000
  return request(`/api/finance/official-events/market-series/${encodeURIComponent(market)}?${query}`, {ttl, refresh, validate: value => Array.isArray(value?.points)})
}
function indicators(dataType, options = {}) {
  const query = new URLSearchParams({data_type: dataType})
  return request(`/api/finance/official-events/indicators?${query}`, {...options, validate: value => Array.isArray(value?.indicators)})
}
export const financeApi = {
  marketSeries,
  marketHistoryCatalog: options => request('/api/finance/official-events/market-history/catalog', {...options, validate: value => Array.isArray(value?.assets)}),
  indicators,
  indicatorSeries: (id, options) => request(`/api/finance/official-events/indicators/${encodeURIComponent(id)}/series`, {...options, validate: value => Array.isArray(value?.points)}),
  marketComparison: (first, second, days, options = {}) => request(
    `/api/finance/official-events/market-comparison?first=${encodeURIComponent(first)}&second=${encodeURIComponent(second)}${days == null ? '' : `&days=${days}`}&max_points=600`, options,
  ),
  clearCache: () => { cache.clear(); cacheBytes = 0 },
}
