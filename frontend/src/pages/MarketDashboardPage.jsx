import React, {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import {createPortal} from 'react-dom';
import {Panel, Pill} from '../components/finance/Widgets';
import PricePlot from '../components/finance/PricePlot';
import {financeApi} from '../services/financeApi';
import {RELATED_INDICATORS, recommendedIds} from './relatedIndicators';
import {Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, CartesianGrid} from 'recharts';

const MARKETS = {
  BTCUSDT: {name: '비트코인', code: 'BTC / USDT', unit: 'USDT', cadence: '1초 집계', source: 'Binance', category: '암호화폐', search: 'bitcoin btc 비트코인'},
  ETHUSDT: {name: '이더리움', code: 'ETH / USDT', unit: 'USDT', cadence: '1초 집계', source: 'Binance', category: '암호화폐', search: 'ethereum eth 이더리움'},
  KOSPI: {name: '코스피', code: 'KOSPI', unit: 'pt', cadence: '일별', source: 'KRX Open API', category: '주가지수', search: 'korea korea composite'},
  KOSDAQ: {name: '코스닥', code: 'KOSDAQ', unit: 'pt', cadence: '일별', source: 'KRX Open API', category: '주가지수', search: 'korea kosdaq'},
};
const MARKET_SNAPSHOT = [
  {id: 'SP500', sector: '미국 증시', name: 'S&P 500'},
  {id: 'KOSPI', sector: '한국 증시', name: '코스피'},
  {id: 'BTCUSDT', sector: '암호화폐', name: '비트코인'},
  {id: 'USD_KRW', sector: '외환', name: '원/달러 환율'},
  {id: 'UST_10Y', sector: '채권', name: '미국 국채 10년 금리'},
  {id: 'XAUUSD', sector: '원자재', name: '금 현물 XAU/USD'},
];
const INDICATORS = {
  USD_KRW: {name: '원/달러 환율', group: '한국 · 외환·금리', category: '환율', unit: '원/USD', search: 'usdkrw dollar'},
  KR_POLICY_RATE: {name: '한국 기준금리', group: '한국 · 외환·금리', category: '금리', unit: '%', rate: true},
  KR_GOV_3Y: {name: '국고채 3년 금리', group: '한국 · 외환·금리', category: '금리', unit: '%', rate: true},
  KR_GOV_10Y: {name: '국고채 10년 금리', group: '한국 · 외환·금리', category: '금리', unit: '%', rate: true},
  KR_CPI_2020: {name: '한국 소비자물가지수', group: '한국 · 물가·성장', category: '물가', unit: '2020=100', search: 'cpi inflation'},
  KR_REAL_GDP_QOQ: {name: '한국 실질 GDP 전기비', group: '한국 · 물가·성장', category: '성장', unit: '%', search: 'gdp growth'},
  UST_2Y: {name: '미국 국채 2년 금리', group: '미국 · 금리·금융 여건', category: '금리', unit: '%', rate: true, search: 'treasury yield'},
  UST_10Y: {name: '미국 국채 10년 금리', group: '미국 · 금리·금융 여건', category: '금리', unit: '%', rate: true, search: 'treasury yield'},
  BAMLH0A0HYM2: {name: '미국 하이일드 채권 스프레드', group: '미국 · 금리·금융 여건', category: '금융환경', unit: '%', rate: true, search: 'credit spread high yield'},
  NFCI: {name: '미국 금융여건지수', group: '미국 · 금리·금융 여건', category: '금융환경', unit: '지수', search: 'financial conditions'},
  CUUR0000SA0: {name: '미국 소비자물가지수', group: '미국 · 고용·물가', category: '물가', unit: '지수', search: 'cpi inflation'},
  CUUR0000SA0L1E: {name: '미국 근원 소비자물가지수', group: '미국 · 고용·물가', category: '물가', unit: '지수', search: 'core cpi inflation'},
  CES0000000001: {name: '미국 비농업 고용자 수', group: '미국 · 고용·물가', category: '고용', unit: '천 명', search: 'nonfarm payroll employment'},
  LNS14000000: {name: '미국 실업률', group: '미국 · 고용·물가', category: '고용', unit: '%', search: 'unemployment rate'},
};
const FREQUENCY = {daily: '일별', weekly: '주별', monthly: '월별', quarterly: '분기별'};
const SOURCE = {BLS_API_V1: '미국 노동통계국 BLS', BOK_ECOS: '한국은행 ECOS', US_TREASURY: '미국 재무부', FRED: 'FRED'};
const CATEGORIES = ['주가지수', '주식', '암호화폐', '원자재', '환율', '금리', '물가', '고용', '성장', '금융환경', '기타'];
const CATEGORY_LABELS = {환율: '외환·환율', 금리: '금리·채권', 고용: '고용·노동시장', 성장: '경기·경제활동', 금융환경: '금융여건·신용위험'};
const WATCHLIST_STORAGE_KEY = 'finance.watchlist.v1';
const DEFAULT_WATCHLIST_IDS = ['BTCUSDT', 'KOSPI', 'SP500', 'USD_KRW', 'UST_10Y'];
const WATCHLIST_FALLBACK_NAMES = {SP500: 'S&P 500'};
const displayAssetCode = (id, code) => id === 'USD_KRW' ? 'USD/KRW' : code || id;
function storedWatchlistIds() {
  try {
    const saved = localStorage.getItem(WATCHLIST_STORAGE_KEY);
    if (saved === null) return DEFAULT_WATCHLIST_IDS;
    const ids = JSON.parse(saved);
    return Array.isArray(ids) ? [...new Set(ids.filter(id => typeof id === 'string' && id.trim()).map(id => id.trim()))] : DEFAULT_WATCHLIST_IDS;
  } catch {
    return DEFAULT_WATCHLIST_IDS;
  }
}
const CHANGE_KIND = {
  USD_KRW: 'percent', DTWEXBGS: 'percent',
  KR_POLICY_RATE: 'bp', KR_GOV_3Y: 'bp', KR_GOV_10Y: 'bp',
  UST_2Y: 'bp', UST_10Y: 'bp', DFF: 'bp', BAMLH0A0HYM2: 'bp',
  KR_CPI_2020: 'yoy', KR_PPI_2020: 'yoy', CUUR0000SA0: 'yoy',
  CUUR0000SA0L1E: 'yoy', PCEPILFE: 'yoy', PPIFIS: 'yoy',
  KR_EXPORTS_USD: 'yoy', KR_IMPORTS_USD: 'yoy',
  KR_MANUFACTURING_PRODUCTION: 'yoy', KR_RETAIL_SALES_INDEX: 'yoy',
  KR_EQUIPMENT_INVESTMENT_INDEX: 'yoy', GDPC1: 'yoy',
  RSAFS: 'yoy', INDPRO: 'yoy',
  KR_UNEMPLOYMENT_RATE: 'percentagePoint', LNS14000000: 'percentagePoint',
  KR_REAL_GDP_QOQ: 'percentagePoint',
  KR_CCSI: 'indexPoint', KR_CBSI: 'indexPoint', NFCI: 'indexPoint',
  CES0000000001: 'thousandPeople', ICSA: 'people',
};
const number = value => value == null || !Number.isFinite(Number(value)) ? '—' : Number(value).toLocaleString('ko-KR', {maximumFractionDigits: 3});
const percent = (start, end) => Number(start) > 0 && Number.isFinite(Number(end)) ? (Number(end) / Number(start) - 1) * 100 : null;
const signed = (value, unit = '%') => value == null ? '비교 기준 부족' : `${value > 0 ? '+' : ''}${number(value)}${unit}`;
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
const plotBounds = node => {
  const line = node.querySelector('.recharts-cartesian-grid-horizontal line');
  const plot = line?.getBoundingClientRect();
  if (plot?.width > 0) return {left: plot.left, width: plot.width};
  const outer = node.getBoundingClientRect();
  return {left: outer.left + 94, width: Math.max(1, outer.width - 112)};
};
const anchoredWindow = (start, end, fullStart, fullEnd, factor, ratio, minimum) => {
  const anchor = start + (end - start) * ratio;
  const leftLimit = ratio > 0 ? (anchor - fullStart) / ratio : Infinity;
  const rightLimit = ratio < 1 ? (fullEnd - anchor) / (1 - ratio) : Infinity;
  const maximum = Math.min(fullEnd - fullStart, leftLimit, rightLimit);
  const span = clamp((end - start) * factor, Math.min(minimum, maximum), maximum);
  return {start: anchor - ratio * span, end: anchor + (1 - ratio) * span};
};
// During a gesture keep actual observations, including bucket endpoints and OHLC extremes.
// Only the volume of retained buckets is summed; gaps stay disconnected.
const interactionPoints = (data, limit = 180) => {
  if (data.length <= limit) return data;
  const bucketSize = Math.ceil(data.length / Math.max(1, Math.floor(limit / 6)));
  const result = [];
  let previous = -1;
  for (let start = 0; start < data.length; start += bucketSize) {
    const end = Math.min(data.length, start + bucketSize);
    const indexes = [];
    let low = -1, high = -1, minClose = -1, maxClose = -1, volume = 0, hasVolume = false;
    for (let i = start; i < end; i++) {
      const point = data[i];
      if (point.price == null) continue;
      indexes.push(i);
      if (low < 0 || (point.low ?? point.price) < (data[low].low ?? data[low].price)) low = i;
      if (high < 0 || (point.high ?? point.price) > (data[high].high ?? data[high].price)) high = i;
      if (minClose < 0 || point.price < data[minClose].price) minClose = i;
      if (maxClose < 0 || point.price > data[maxClose].price) maxClose = i;
      if (Number.isFinite(point.volume)) {volume += point.volume; hasVolume = true;}
    }
    if (!indexes.length) continue;
    const chosen = [...new Set([indexes[0], low, high, minClose, maxClose, indexes.at(-1)])].sort((a, b) => a - b);
    for (const i of chosen) {
      for (let gap = previous + 1; gap < i; gap++) {
        if (data[gap].price == null) {result.push(data[gap]); break;}
      }
      const last = i === indexes.at(-1);
      result.push({...data[i], volume: last && hasVolume ? volume : null,
        ...(last && indexes.length > 1 ? {volume_aggregated: hasVolume, sample_count: indexes.length,
          bucket_start: data[indexes[0]].time, bucket_end: data[indexes.at(-1)].time, aggregated: true} : {})});
      previous = i;
    }
  }
  return result;
};
const volumeBuckets = (data, domain, bins = 120) => {
  if (!domain || domain[1] <= domain[0]) return data;
  const width = (domain[1] - domain[0]) / bins;
  const result = [];
  let previousBin = -1;
  for (const point of data) {
    if (point.price == null || !Number.isFinite(point.volume)) continue;
    const bin = clamp(Math.floor((Date.parse(point.time) - domain[0]) / width), 0, bins - 1);
    if (bin !== previousBin) {
      result.push({...point, bucket_start: point.bucket_start || point.time,
        bucket_end: point.bucket_end || point.time, sample_count: point.sample_count || 1});
      previousBin = bin;
    } else {
      const bucket = result.at(-1);
      bucket.volume += point.volume;
      bucket.close = point.close;
      bucket.bucket_end = point.bucket_end || point.time;
      bucket.sample_count += point.sample_count || 1;
      bucket.volume_aggregated = true;
    }
  }
  return result;
};
const timeText = value => !value ? '관측 없음' : value.length === 10 ? value : `${new Date(value).toLocaleString('ko-KR', {timeZone: 'Asia/Seoul', hour12: false})} KST`;
const observationIsStale = item => {
  const stamp = Date.parse(item?.latestTime);
  if (!Number.isFinite(stamp)) return false;
  const cadence = `${item?.cadence || ''} ${item?.frequency || ''}`;
  const maxAge = cadence.includes('1초') ? 60_000 : cadence.includes('1시간') ? 2 * 86400000
    : cadence.includes('분기') || cadence.includes('quarterly') ? 200 * 86400000
    : cadence.includes('월') || cadence.includes('monthly') ? 100 * 86400000
    : cadence.includes('주') || cadence.includes('weekly') ? 28 * 86400000
    : cadence.includes('일') || cadence.includes('daily') ? 7 * 86400000 : 30 * 86400000;
  return Date.now() - stamp > maxAge;
};
const indicatorInfo = row => INDICATORS[row.indicator_id] || (row.name_ko
  ? {name: row.name_ko, englishName: row.name_en, group: row.group, category: row.category,
    unit: row.unit, search: row.name_en, rate: row.rate, seasonalAdjustment: row.seasonal_adjustment}
  : {name: row.indicator_id, group: '기타', unit: row.unit || ''});
const indicatorUnit = row => indicatorInfo(row).unit;

function buildCatalog(markets, indicators, marketMetadata) {
  const prices = Object.entries(marketMetadata).flatMap(([id, meta]) => {
    const data = markets[id];
    const latest = data?.points?.filter(point => point.price != null).at(-1);
    return latest || meta.latestValue != null ? [{id, kind: 'market', ...meta, latestValue: latest?.price ?? meta.latestValue, latestTime: latest?.time ?? meta.latestTime,
      source: data?.source || meta.source, row: data}] : [];
  });
  const economics = indicators.map(row => {
    const meta = indicatorInfo(row);
    return {id: row.indicator_id, kind: 'indicator', code: row.indicator_id, ...meta,
      category: meta.category || '기타', cadence: FREQUENCY[row.frequency] || row.frequency,
      latestValue: row.value, latestTime: row.observation_date, source: SOURCE[row.source] || row.source, row};
  });
  return [...prices, ...economics];
}

function marketChange(key, points, series) {
  const observed = points.filter(point => point.price != null);
  if (observed.length < 2) return null;
  const latest = observed.at(-1), previous = series?.previous_observed_price != null
    ? {time: series.previous_observed_at, price: series.previous_observed_price} : observed.at(-2);
  if (series?.resolution === '1s' && key.endsWith('USDT') && Date.parse(latest.time) - Date.parse(previous.time) !== 1000) return null;
  return {value: percent(previous.price, latest.price), absoluteValue: Number(latest.price) - Number(previous.price), label: series?.resolution === '1s' && key.endsWith('USDT') ? '직전 연속 1초 대비' : '직전 관측 대비'};
}

function indicatorChange(row) {
  if (!row?.previous_value) return null;
  const meta = indicatorInfo(row);
  if (meta.rate) return {value: (Number(row.value) - Number(row.previous_value)) * 100, unit: ' bp', label: '직전 관측 대비'};
  if (row.indicator_id === 'USD_KRW') return {value: percent(row.previous_value, row.value), unit: '%', label: '직전 관측 대비'};
  return null;
}

function catalogChange(item) {
  if (item.kind === 'market') return Array.isArray(item.row?.points) ? marketChange(item.id, item.row.points, item.row) : null;
  const row = item.row, kind = CHANGE_KIND[item.id];
  if (!kind || row?.value == null) return null;
  if (kind === 'yoy') {
    if (!['monthly', 'quarterly'].includes(row.frequency) || row.year_ago_value == null) return null;
    const expected = `${Number(row.observation_date.slice(0, 4)) - 1}${row.observation_date.slice(4)}`;
    if (row.year_ago_observation_date !== expected) return null;
    const value = percent(row.year_ago_value, row.value);
    return value == null ? null : {value, absoluteValue: Number(row.value) - Number(row.year_ago_value), unit: '%', label: row.frequency === 'quarterly' ? '전년 동분기 대비' : '전년 동월 대비'};
  }
  if (row.previous_value == null || !row.previous_observation_date) return null;
  const current = Date.parse(row.observation_date), previous = Date.parse(row.previous_observation_date);
  const months = (Number(row.observation_date.slice(0, 4)) - Number(row.previous_observation_date.slice(0, 4))) * 12
    + Number(row.observation_date.slice(5, 7)) - Number(row.previous_observation_date.slice(5, 7));
  const label = row.frequency === 'monthly' && months === 1 ? '전월 대비'
    : row.frequency === 'quarterly' && months === 3 ? '전분기 대비'
    : row.frequency === 'weekly' && current - previous === 7 * 86400000 ? '전주 대비'
    : row.frequency === 'daily' && current - previous === 86400000 ? '전일 대비'
    : '직전 관측 대비';
  const delta = Number(row.value) - Number(row.previous_value);
  if (!Number.isFinite(delta)) return null;
  if (kind === 'percent') {
    const value = percent(row.previous_value, row.value);
    return value == null ? null : {value, absoluteValue: delta, unit: '%', label};
  }
  const unit = {bp: ' bp', percentagePoint: '%p', indexPoint: 'p', thousandPeople: '천 명', people: '명'}[kind];
  return unit ? {value: kind === 'bp' ? delta * 100 : delta, unit, label} : null;
}

function lowerBound(points, stamp) {
  let low = 0, high = points.length;
  while (low < high) {const mid = (low + high) >> 1; if (Date.parse(points[mid].time) < stamp) low = mid + 1; else high = mid;}
  return low;
}

function miniSample(points, limit = 96) {
  if (!points || points.length <= limit) return points;
  const result = [];
  const size = Math.ceil(points.length / Math.max(1, limit / 4));
  for (let start = 0; start < points.length; start += size) {
    const group = points.slice(start, start + size);
    const valid = group.filter(point => point.price != null);
    if (!valid.length) {result.push(group[0]); continue;}
    const chosen = new Set([valid[0], valid.at(-1),
      valid.reduce((a, b) => a.price <= b.price ? a : b),
      valid.reduce((a, b) => a.price >= b.price ? a : b)]);
    const gap = group.find(point => point.price == null);
    if (gap) chosen.add(gap);
    result.push(...group.filter(point => chosen.has(point)));
  }
  return result;
}

function MiniTrend({points, unit}) {
  if (!points) return <div className="flex h-16 items-center justify-center text-[11px] text-slate-400">추세 조회 중</div>;
  if (!points.length) return <div className="flex h-16 items-center justify-center text-[11px] text-slate-400">해당 기간 관측 없음</div>;
  const daily = points[0].time.length === 10;
  return <div className="h-16 w-full"><ResponsiveContainer width="100%" height="100%"><LineChart data={points} margin={{top: 4, right: 2, bottom: 2, left: 2}}><XAxis dataKey="time" hide/><YAxis hide domain={['auto', 'auto']}/><Tooltip contentStyle={{fontSize: 11, borderRadius: 8}} labelFormatter={value => daily ? value : timeText(value)} formatter={value => [`${number(value)} ${unit}`, '관측값']}/><Line dataKey="price" stroke="#2563eb" strokeWidth={1.8} dot={points.filter(point => point.price != null).length === 1} connectNulls={false} isAnimationActive={false}/></LineChart></ResponsiveContainer></div>;
}

function RelatedPicker({anchorId, catalog, ids, slot, position, onChoose, onClose}) {
  const [query, setQuery] = useState('');
  const pickerRef = useRef(null);
  const inputRef = useRef(null);
  const needle = query.trim().toLocaleLowerCase();
  const available = catalog.filter(item => item.id !== anchorId);
  const matches = item => `${item.name} ${item.englishName || ''} ${item.id} ${item.code || ''} ${item.search || ''}`.toLocaleLowerCase().includes(needle);
  const byId = new Map(available.map(item => [item.id, item]));
  const recommendedAll = (RELATED_INDICATORS[anchorId] || []).slice().sort((a, b) => a.priority - b.priority)
    .filter(relation => byId.has(relation.id))
    .map(relation => ({item: byId.get(relation.id), relation}));
  const recommendedIds = new Set(recommendedAll.map(entry => entry.item.id));
  const recommended = recommendedAll.filter(({item}) => matches(item));
  const others = available.filter(item => !recommendedIds.has(item.id) && matches(item));
  const selectable = [...recommended.map(entry => entry.item), ...others].filter(item => !ids.includes(item.id));

  useEffect(() => {
    inputRef.current?.focus();
    const outside = event => {
      if (!pickerRef.current?.contains(event.target) && !event.target.closest?.('[data-related-picker-trigger]')) onClose();
    };
    const escape = event => { if (event.key === 'Escape') onClose(); };
    document.addEventListener('pointerdown', outside);
    document.addEventListener('keydown', escape);
    window.addEventListener('resize', onClose);
    window.addEventListener('scroll', onClose);
    return () => {
      document.removeEventListener('pointerdown', outside);
      document.removeEventListener('keydown', escape);
      window.removeEventListener('resize', onClose);
      window.removeEventListener('scroll', onClose);
    };
  }, [onClose]);

  const moveFocus = event => {
    if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) {
      if (event.key === 'Enter' && event.target === inputRef.current && selectable.length) {
        event.preventDefault();
        onChoose(selectable[0].id);
      }
      return;
    }
    const buttons = [...pickerRef.current.querySelectorAll('[data-related-picker-option]:not([disabled])')];
    if (!buttons.length) return;
    event.preventDefault();
    const index = buttons.indexOf(document.activeElement);
    const next = event.key === 'Home' ? 0 : event.key === 'End' ? buttons.length - 1
      : event.key === 'ArrowDown' ? (index + 1) % buttons.length
      : index < 0 ? buttons.length - 1 : (index - 1 + buttons.length) % buttons.length;
    buttons[next].focus();
  };
  const option = (item, relation) => {
    const status = ids[slot] === item.id ? '현재 선택' : ids.includes(item.id) ? '표시 중' : null;
    return <button key={item.id} type="button" data-related-picker-option disabled={Boolean(status)}
    onClick={() => onChoose(item.id)}
    className={`block w-full rounded-md px-2 py-2 text-left text-xs ${status ? 'cursor-not-allowed bg-slate-50 text-slate-400' : 'text-slate-700 hover:bg-blue-50 focus:bg-blue-50 focus:outline-none focus:ring-2 focus:ring-blue-400'}`}>
    <span className="flex items-center justify-between gap-2 font-semibold"><span>{relation && <span className="mr-1 text-blue-700" aria-label="추천">★</span>}{item.name}</span>{status && <span className="inline-flex shrink-0 items-center gap-1 font-normal text-slate-500"><span aria-hidden="true">✓</span>{status}</span>}</span>
    <span className="block text-[10px] text-slate-500">{item.code || item.id}{relation?.reason ? ` · ${relation.reason}` : ''}</span>
  </button>;
  };

  return createPortal(<div ref={pickerRef} role="dialog" aria-label="관련 지표 선택" onKeyDown={moveFocus}
    className="fixed z-50 flex flex-col rounded-lg border border-slate-200 bg-white p-2 shadow-xl"
    style={{left: position.left, top: position.top, width: position.width, maxHeight: position.maxHeight}}>
    <input ref={inputRef} type="search" value={query} onChange={event => setQuery(event.target.value)}
      placeholder="이름 또는 코드 검색" aria-label="관련 지표 검색"
      className="w-full rounded-md border border-slate-200 px-2 py-2 text-xs text-slate-900 outline-none focus:border-blue-400"/>
    <div className="mt-2 min-h-0 overflow-y-auto" role="group" aria-label="선택 가능한 지표">
      {recommendedAll.length > 0 && <div><div className="px-2 py-1 text-[11px] font-bold text-blue-700">함께 보면 좋은 지표 · {recommendedAll.length}개</div>
        {recommended.map(({item, relation}) => option(item, relation))}{!recommended.length && <p className="px-2 py-2 text-[11px] text-slate-400">검색 결과 없음</p>}</div>}
      {others.length > 0 && <div><div className="px-2 py-1 text-[11px] font-bold text-slate-500">그 외 지표</div>
        {others.map(item => option(item))}</div>}
      {!recommended.length && !others.length && !recommendedAll.length && <p className="px-2 py-3 text-xs text-slate-500">선택 가능한 지표가 없습니다.</p>}
    </div>
  </div>, document.body);
}

const RelatedCharts = React.memo(function RelatedCharts({anchorId, catalog, ids, markets, miniSeries, range, onSelect, onReplace, onLoad}) {
  const [picker, setPicker] = useState(null);
  const root = useRef(null);
  const closePicker = useCallback(() => setPicker(null), []);
  useEffect(() => closePicker(), [anchorId, closePicker]);
  useEffect(() => {
    const node = root.current;
    if (!node) return;
    if (!('IntersectionObserver' in window)) { onLoad(); return; }
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) { onLoad(); observer.disconnect(); }
    }, {rootMargin: '120px'});
    observer.observe(node);
    return () => observer.disconnect();
  }, [anchorId, onLoad]);
  const openPicker = (slot, event) => {
    if (picker?.slot === slot) { closePicker(); return; }
    const rect = event.currentTarget.getBoundingClientRect();
    const width = Math.min(340, window.innerWidth - 24);
    const below = window.innerHeight - rect.bottom - 8;
    const above = rect.top - 8;
    const showAbove = below < 240 && above > below;
    const maxHeight = Math.min(360, Math.max(100, showAbove ? above : below));
    const left = Math.max(12, Math.min(rect.left, window.innerWidth - width - 12));
    const top = showAbove ? Math.max(8, rect.top - 6 - maxHeight) : rect.bottom + 6;
    setPicker({slot, position: {left, top, width, maxHeight}});
  };
  const choose = id => { onReplace(picker.slot, id); closePicker(); };
  const anchor = catalog.find(item => item.id === anchorId);
  const cards = ids.map((id, slot) => {
    const item = catalog.find(entry => entry.id === id);
    if (!item) return null;
    const raw = item.kind === 'market' ? markets[id]?.points : miniSeries[id]?.points?.map(point => ({time: point.time, price: point.value}));
    const from = Date.parse(range?.start), to = Date.parse(range?.end);
    const within = Number.isFinite(from) && Number.isFinite(to) ? raw?.filter(point => {const stamp = Date.parse(point.time); return stamp >= from && stamp <= to;}) : raw;
    const matched = Boolean(within?.some(point => point.price != null));
    const points = miniSample(matched ? within : raw?.slice(-160));
    const change = item.kind === 'market'
      ? item.row?.points ? marketChange(id, item.row.points, item.row) : null
      : item.row ? indicatorChange(item.row) : null;
    const relation = RELATED_INDICATORS[anchorId]?.find(candidate => candidate.id === id);
    return {id, slot, item, change, relation, points, matched};
  }).filter(Boolean);
  const bySlot = new Map(cards.map(card => [card.slot, card]));
  return <div ref={root}><Panel title={`${anchor?.name || '시장'}와 함께 보기`} sub={`관련 지표 ${cards.length}개 · 상관·인과관계 검증 아님`} className="min-w-0">
    <div className="grid items-stretch gap-2 sm:grid-cols-2 xl:grid-cols-2">
      {Array.from({length: 4}, (_, slot) => {
        const card = bySlot.get(slot);
        if (!card) return <button key={slot} type="button" data-related-picker-trigger
          aria-label={`비교 차트 추가 ${slot + 1}번 위치`} aria-haspopup="dialog" aria-expanded={picker?.slot === slot}
          onClick={event => openPicker(slot, event)}
          className="flex min-h-[200px] min-w-0 flex-col items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3 text-slate-500 hover:border-blue-400 hover:bg-blue-50 hover:text-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-400">
          <span className="text-3xl" aria-hidden="true">+</span><span className="mt-2 text-xs font-semibold">비교 차트 추가</span>
        </button>;
        return <div key={slot} className="flex h-full min-w-0 flex-col rounded-lg border border-slate-200 bg-slate-50 p-3">
          <button onClick={() => onSelect(card.item)} className="w-full flex-1 text-left hover:text-blue-700">
            <span className="block truncate text-sm font-bold text-slate-900">{card.item.name}</span>
            {card.relation && <span className="block text-[10px] text-blue-700">{card.relation.reason}</span>}
            <span className="text-[10px] text-slate-500">{card.id}</span>
            <span className="mt-1 flex flex-wrap items-baseline justify-between gap-1">
              <span className="font-mono text-base font-bold tabular-nums text-slate-900">{number(card.item.latestValue)} <span className="text-[10px] font-normal text-slate-500">{card.item.unit}</span></span>
              <span className={`font-mono text-[11px] ${card.change?.value > 0 ? 'text-red-600' : card.change?.value < 0 ? 'text-blue-700' : 'text-slate-500'}`}>{card.change ? signed(card.change.value, card.change.unit) : '비교 기준 부족'}</span>
            </span>
            <MiniTrend points={card.points} unit={card.item.unit}/>
            <span className="block text-[10px] text-slate-500">{timeText(card.item.latestTime)} · {card.item.cadence} · {card.change?.label || '변화 비교 불가'}</span>
            <span className="mt-1 block text-[10px] text-slate-500">{card.points?.length ? `${timeText(card.points[0].time)} ~ ${timeText(card.points.at(-1).time)}${card.matched ? '' : ' · 메인 기간 밖'}` : '추세 조회 중'}</span>
            {card.relation && <span className="mt-1 block text-[11px] leading-4 text-slate-600">{card.relation.purpose}</span>}
          </button>
          <button type="button" data-related-picker-trigger aria-label={`${card.item.name} 소형 차트 교체`}
            aria-haspopup="dialog" aria-expanded={picker?.slot === slot} onClick={event => openPicker(slot, event)}
            className="mt-auto block w-full border-t border-slate-200 pt-2 text-left text-[11px] text-slate-600 hover:text-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-400">
            이 차트 교체
          </button>
        </div>;
      })}
    </div>
    {picker && <RelatedPicker key={`${anchorId}-${picker.slot}`} anchorId={anchorId} catalog={catalog} ids={ids}
      slot={picker.slot} position={picker.position} onChoose={choose} onClose={closePicker}/>}
  </Panel></div>;
});
const Watchlist = React.memo(function Watchlist({ids, assets, activeId, onSelect, onRemove}) {
  const byId = new Map(assets.map(item => [item.id, item]));
  return <aside aria-label="Watchlist" className="min-w-0">
    <Panel title="Watchlist" sub={`관심 자산 ${ids.length}개 · 저장된 관측값`}>
      {!ids.length ? <p className="py-4 text-xs leading-5 text-slate-500">관심 자산이 없습니다. 아래 전체 데이터 탐색에서 ☆를 눌러 추가하세요.</p>
        : <table className="w-full table-fixed border-collapse text-xs" aria-label="관심 자산 가격과 변화량">
          <colgroup><col className="w-[33%]"/><col className="w-[26%]"/><col className="w-[23%]"/><col className="w-[18%]"/></colgroup>
          <thead><tr className="border-b border-slate-200 text-[10px] text-slate-500"><th scope="col" className="px-1 pb-2 text-left font-semibold">Symbol</th><th scope="col" className="px-1 pb-2 text-right font-semibold">Price</th><th scope="col" className="px-1 pb-2 text-right font-semibold">Chg</th><th scope="col" className="px-1 pb-2 text-right font-semibold">%</th></tr></thead>
          <tbody>{ids.map(id => {
            const item = byId.get(id);
            const change = item ? catalogChange(item) : null;
            const relative = item?.kind === 'market' || change?.unit === '%';
            const delta = relative ? change?.absoluteValue : change?.value;
            const rate = relative ? change?.value : null;
            const deltaText = Number.isFinite(delta) ? signed(delta, relative ? '' : change.unit) : '—';
            const rateText = Number.isFinite(rate) ? signed(rate, '%') : '—';
            const selected = activeId === id;
            const name = item?.name || MARKETS[id]?.name || INDICATORS[id]?.name || WATCHLIST_FALLBACK_NAMES[id] || id;
            const note = item ? `단위 ${item.unit || '미제공'} · 관측 ${timeText(item.latestTime)}${observationIsStale(item) ? ' · 관측 오래됨' : ''} · ${change?.label || '비교 기준 부족'}` : '데이터 조회 대기 또는 실패 · 저장된 관심 항목 유지';
            return <React.Fragment key={id}>
              <tr onClick={item ? () => onSelect(item) : undefined} className={`${selected ? 'bg-blue-50' : 'hover:bg-slate-50'} ${item ? 'cursor-pointer' : ''}`}>
                <th scope="row" className="min-w-0 px-1 pt-2 align-top font-normal"><div className="flex min-h-5 min-w-0 items-center gap-1"><button type="button" onClick={event => {event.stopPropagation(); onRemove(id);}} aria-label={`${name} 관심 목록에서 제거`} title="관심 목록에서 제거" className="shrink-0 text-amber-500 hover:text-amber-700 focus:outline-none focus:ring-2 focus:ring-blue-400">★</button>{item ? <button type="button" onClick={event => {event.stopPropagation(); onSelect(item);}} aria-pressed={selected} title={`${name} · ${displayAssetCode(id, item.code)}`} className="min-w-0 truncate text-left font-semibold text-slate-900 hover:text-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-400">{name}</button> : <span className="min-w-0 truncate font-semibold text-slate-500" title={name}>{name}</span>}</div><span className="block truncate pl-4 text-left text-[10px] text-slate-500" title={displayAssetCode(id, item?.code)}>{displayAssetCode(id, item?.code)}</span></th>
                <td className="truncate px-1 pt-2 text-right align-top font-mono tabular-nums text-slate-900" title={item ? `${number(item.latestValue)} ${item.unit || ''} · ${timeText(item.latestTime)}` : '데이터 없음'}>{item?.latestValue != null ? number(item.latestValue) : '—'}</td>
                <td className={`truncate px-1 pt-2 text-right align-top font-mono tabular-nums ${delta > 0 ? 'text-red-600' : delta < 0 ? 'text-blue-700' : 'text-slate-500'}`} title={`${deltaText}${relative ? ` ${item?.unit || ''}` : ''} · ${change?.label || '비교 기준 부족'}`}>{deltaText}</td>
                <td className={`truncate px-1 pt-2 text-right align-top font-mono tabular-nums ${rate > 0 ? 'text-red-600' : rate < 0 ? 'text-blue-700' : 'text-slate-500'}`} title={`${rateText} · ${change?.label || '비교 기준 부족'}`}>{rateText}</td>
              </tr>
              <tr onClick={item ? () => onSelect(item) : undefined} className={`${selected ? 'bg-blue-50' : ''} ${item ? 'cursor-pointer' : ''}`}><td colSpan={4} className="border-b border-slate-100 px-1 pb-2 text-[10px] leading-4 text-slate-500">{note}</td></tr>
            </React.Fragment>;
          })}</tbody>
        </table>}
      {ids.length > 0 && <p className="mt-2 text-[10px] leading-4 text-slate-500">Chg: 해당 비교 기준의 원 단위 변화 또는 bp·%p · %: 계산 가능한 변화율</p>}
    </Panel>
  </aside>;
});

const CatalogPanel = React.memo(function CatalogPanel({catalog, activeId, onSelect, watchlistIds, onToggleWatchlist}) {
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('전체');
  const categories = ['전체', ...CATEGORIES.filter(name => catalog.some(item => item.category === name))];
  const needle = query.trim().toLocaleLowerCase();
  const filtered = catalog.filter(item => (category === '전체' || item.category === category) &&
    `${item.name} ${item.id} ${item.code} ${item.category} ${item.group || ''} ${item.search || ''} ${item.source}`.toLocaleLowerCase().includes(needle));
  const followed = new Set(watchlistIds);
  return <Panel title={`전체 데이터 탐색 · ${catalog.length}종`} sub="현재 조회 가능한 저장 데이터만 표시 · 이름·코드·영문 검색">
    <div className="flex flex-wrap items-center gap-2">
      <input type="search" value={query} onChange={event => setQuery(event.target.value)}
        placeholder="예: 코스피, USD_KRW, CPI, treasury" aria-label="시장 및 경제지표 검색"
        className="w-full max-w-md rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus:border-blue-400"/>
      <span className="text-xs text-slate-500">검색 결과 {filtered.length}건</span>
    </div>
    <div className="mt-3 flex flex-wrap gap-1" aria-label="데이터 종류">
      {categories.map(name => <button key={name} onClick={() => setCategory(name)} aria-pressed={category === name}
        className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${category === name ? 'bg-blue-50 text-blue-700' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}>{CATEGORY_LABELS[name] || name}</button>)}
    </div>
    <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {filtered.map(item => {
        const change = catalogChange(item);
        const favorite = followed.has(item.id);
        return <div key={item.id} className={`relative min-w-0 rounded-lg border transition ${activeId === item.id ? 'border-blue-400 bg-blue-50' : 'border-slate-200 hover:border-blue-300 hover:bg-slate-50'}`}>
          <button type="button" onClick={() => onSelect(item)} className="block w-full p-3 pr-10 text-left focus:outline-none focus:ring-2 focus:ring-blue-400">
            <span className="block text-sm font-semibold text-slate-900">{item.name}</span>
            <span className="text-[11px] text-slate-500">{displayAssetCode(item.id, item.code)} · {item.group || item.category}</span>
            <span className="mt-2 block font-mono text-base font-semibold tabular-nums text-slate-900">{number(item.latestValue)} <span className="text-xs font-normal text-slate-500">{item.unit}</span></span>
            <span className={`mt-1 block text-xs font-semibold ${change?.value > 0 ? 'text-red-600' : change?.value < 0 ? 'text-blue-700' : 'text-slate-500'}`}>
              {change?.value != null ? signed(change.value, change.unit) : '비교 기준 부족'} <span className="font-normal text-slate-500">{change?.label}</span>
            </span>
            <span className="mt-1 block text-[11px] text-slate-500">{timeText(item.latestTime)} · {item.cadence}{observationIsStale(item) ? ' · 관측 오래됨' : ''}</span>
            <span className="block text-[11px] text-slate-500">{item.source}</span>
          </button>
          <button type="button" onClick={() => onToggleWatchlist(item.id)} aria-pressed={favorite}
            aria-label={`${item.name} 관심 목록 ${favorite ? '제거' : '추가'}`} title={favorite ? '관심 목록에서 제거' : '관심 목록에 추가'}
            className={`absolute right-2 top-2 rounded p-1 text-lg leading-none focus:outline-none focus:ring-2 focus:ring-blue-400 ${favorite ? 'text-amber-500 hover:text-amber-700' : 'text-slate-400 hover:text-amber-500'}`}>
            {favorite ? '★' : '☆'}
          </button>
        </div>;
      })}
      {!filtered.length && <p className="col-span-full py-6 text-center text-sm text-slate-500">저장된 데이터에서 일치하는 항목이 없습니다.</p>}
    </div>
  </Panel>;
});

function normalizedComparison(markets, first, second, days, seconds) {
  const a = markets[first]?.points?.filter(point => point.price != null) || [];
  const b = new Map((markets[second]?.points || []).filter(point => point.price != null).map(point => [point.time, point.price]));
  const common = a.filter(point => b.has(point.time));
  if (common.length < 2) return null;
  const cutoff = days == null ? -Infinity : Date.parse(common.at(-1).time) - days * 86400000;
  const selected = common.filter(point => Date.parse(point.time) >= cutoff);
  if (selected.length < 2) return null;
  const baseA = selected[0].price, baseB = b.get(selected[0].time);
  if (!(baseA > 0 && baseB > 0)) return null;
  const rows = [];
  for (const point of selected) {
    if (seconds && rows.length && Date.parse(point.time) - Date.parse(rows.at(-1).time) > 1000) rows.push({time: new Date(Date.parse(rows.at(-1).time) + 1000).toISOString(), first: null, second: null});
    rows.push({time: point.time, first: percent(baseA, point.price), second: percent(baseB, b.get(point.time))});
  }
  return {rows, start: selected[0].time, end: selected.at(-1).time, count: selected.length};
}

// Join only real observations on a shared day (or exact second for the short crypto test).
function comparisonRows(series, ids, days, mode, seconds = false) {
  const maps = ids.map(id => new Map((series[id]?.points || []).flatMap(point => {
    const value = mode === 'price' ? point.price : point.value;
    return Number.isFinite(value) && (mode !== 'price' || value > 0)
      ? [[seconds ? point.time : String(point.time).slice(0, 10), value]] : [];
  })));
  const common = [...maps[0].keys()].filter(time => maps.every(map => map.has(time))).sort();
  const cutoff = days == null || !common.length ? -Infinity : Date.parse(common.at(-1)) - days * 86400000;
  const selected = common.filter(time => Date.parse(time) >= cutoff);
  if (selected.length < 2) return null;
  const bases = maps.map(map => map.get(selected[0]));
  const rows = selected.map(time => ({time, ...Object.fromEntries(maps.map((map, index) => [
    `v${index}`, mode === 'price' ? percent(bases[index], map.get(time)) : map.get(time),
  ]))}));
  return {rows, start: selected[0], end: selected.at(-1), count: selected.length};
}

const COMPARISON_GROUPS = {
  krx: {ids: ['KOSPI', 'KOSDAQ'], names: ['KOSPI', 'KOSDAQ'], label: '한국 증시', question: '코스피와 코스닥 중 어느 시장이 더 강했을까?', mode: 'price'},
  us: {ids: ['SP500', 'NASDAQ100'], names: ['S&P 500', 'NASDAQ 100'], label: '미국 증시', question: '미국 대형주와 기술주 중심 지수 중 어느 쪽이 강했을까?', mode: 'price'},
  treasury: {ids: ['UST_2Y', 'UST_10Y'], names: ['미국 국채 2년', '미국 국채 10년'], label: '미국 국채', question: '미국의 단기·장기 금리는 어떻게 달라졌을까?', mode: 'level'},
  oil: {ids: ['WTI_FRED', 'BRENT_FRED'], names: ['WTI 현물', '브렌트 현물'], label: '국제 원유', question: 'WTI와 브렌트유 기준가격은 얼마나 다르게 움직였을까?', mode: 'price'},
  crypto: {ids: ['BTCUSDT', 'ETHUSDT'], names: ['BTC', 'ETH'], label: '암호화폐', question: '비트코인과 이더리움의 가격 변화는 얼마나 다를까?', mode: 'price'},
  shares: {ids: ['005930.KS', '000660.KS'], names: ['삼성전자', 'SK하이닉스'], label: '국내 반도체', question: '삼성전자와 SK하이닉스는 같은 방향으로 움직일까?', mode: 'price'},
  oil_quotes: {ids: ['WTIUSD', 'UKOUSD'], names: ['WTIUSD', 'UKOUSD'], label: '원유 상품 시세', question: '두 원유 상품 시세의 가격 변화는 어떻게 달랐을까?', mode: 'price'},
};
const COMPARISON_COLORS = ['#2563eb', '#0f766e', '#b45309', '#7c3aed'];

const ComparisonPanel = React.memo(function ComparisonPanel({markets, catalog}) {
  const [group, setGroup] = useState('krx');
  const [period, setPeriod] = useState('1y');
  const [addedIds, setAddedIds] = useState([]);
  const [shown, setShown] = useState({});
  const [serverComparison, setServerComparison] = useState(null);
  const [multiData, setMultiData] = useState(null);
  const [yieldData, setYieldData] = useState(null);
  // 최초 진입부터 기본 선택(한국 증시·1년)으로 자동 조회한다.
  const [comparisonStarted, setComparisonStarted] = useState(true);
  const [comparisonLoading, setComparisonLoading] = useState(true);
  const preset = COMPARISON_GROUPS[group];
  const cryptoGroup = group === 'crypto';
  const crypto = cryptoGroup && (markets.BTCUSDT?.resolution === '1s' || MARKETS.BTCUSDT?.cadence === '1초 집계');
  const seconds = crypto;
  const ids = [...preset.ids, ...addedIds];
  const names = ids.map((id, index) => index < 2 ? preset.names[index] : catalog.find(item => item.id === id)?.name || id);
  const periods = seconds ? [['30초', 30 / 86400], ['전체', null]] : [['1개월', 30], ['3개월', 90], ['1년', 365], ['전체', null]];
  const days = period === 'all' ? null : period === '30s' ? 30 / 86400 : period === '1m' ? 30 : period === '3m' ? 90 : 365;
  const comparisonKey = `${group}|${period}`;
  useEffect(() => {
    if (!comparisonStarted || group === 'krx' || cryptoGroup || group === 'treasury') return;
    let active = true;
    setComparisonLoading(true);
    financeApi.marketComparison(preset.ids[0], preset.ids[1], days).then(data => {
      if (active) {setServerComparison({key: comparisonKey, data}); setComparisonLoading(false);}
    }).catch(e => {if (active) {setServerComparison({key: comparisonKey, data: null, error: e.message}); setComparisonLoading(false);}});
    return () => {active = false;};
  }, [comparisonKey, comparisonStarted]);
  useEffect(() => {
    if (!comparisonStarted || group !== 'treasury') return;
    let active = true;
    setComparisonLoading(true);
    Promise.all(preset.ids.map(id => financeApi.indicatorSeries(id))).then(rows => {
      if (active) {setYieldData({key: group, series: Object.fromEntries(preset.ids.map((id, index) => [id, rows[index]]))}); setComparisonLoading(false);}
    }).catch(() => {if (active) {setYieldData({key: group, series: null}); setComparisonLoading(false);}});
    return () => {active = false;};
  }, [group, comparisonStarted]);
  const selectedKey = ids.join('|');
  useEffect(() => {
    if (!comparisonStarted || (addedIds.length === 0 && group !== 'krx' && !cryptoGroup)) return;
    let active = true;
    setComparisonLoading(true);
    Promise.allSettled(ids.map(id => financeApi.marketSeries(id, '1d', {max_points: 450, view: 'line'}))).then(rows => {
      if (!active) return;
      const series = Object.fromEntries(ids.flatMap((id, index) => rows[index].status === 'fulfilled' ? [[id, rows[index].value]] : []));
      setMultiData({key: selectedKey, series: Object.keys(series).length ? series : null});
      setComparisonLoading(false);
    });
    return () => {active = false;};
  }, [selectedKey, crypto, cryptoGroup, group, comparisonStarted]);
  const result = useMemo(() => {
    if (group === 'treasury') {
      const series = yieldData?.key === group && yieldData.series;
      return series && ids.every(id => series[id]?.unit === 'percent' && series[id]?.frequency === 'daily')
        ? comparisonRows(series, ids, days, 'level') : null;
    }
    if (group === 'krx' || addedIds.length || cryptoGroup) return multiData?.key === selectedKey && multiData.series
      ? comparisonRows(multiData.series, ids, days, 'price', seconds) : null;
    const pair = serverComparison?.key === comparisonKey ? serverComparison.data : null;
    return pair?.rows?.length >= 2 ? {...pair, rows: pair.rows.map(row => ({...row, v0: row.first, v1: row.second}))} : null;
  }, [markets, group, period, serverComparison, multiData, yieldData, selectedKey]);
  const candidates = useMemo(() => {
    if (preset.mode !== 'price' || crypto || ids.length >= 4) return [];
    return catalog.filter(item => item.kind === 'market' && !ids.includes(item.id));
  }, [catalog, markets, result, selectedKey, crypto]);
  const final = result?.rows.at(-1);
  const selectGroup = next => {setComparisonStarted(true); setGroup(next); setPeriod(next === 'crypto' ? 'all' : '1y'); setAddedIds([]); setShown({});};
  const priceMode = preset.mode === 'price';
  const availableGroups = Object.entries(COMPARISON_GROUPS).filter(([key, value]) => key === 'treasury' ? catalog.some(item => item.id === 'UST_2Y') && catalog.some(item => item.id === 'UST_10Y') : value.ids.every(id => catalog.some(item => item.id === id)));
  const groupButton = ([key, value]) => <button key={key} onClick={() => selectGroup(key)} className={`rounded-md px-2 py-1 text-xs font-semibold ${group === key ? 'bg-white text-blue-700 shadow-sm' : 'text-slate-600'}`}>{value.label}</button>;
  return <Panel title="같은 기간 시장 비교" sub="실제 공통 관측일 기준 비교 · 관측하지 않은 값은 생성하지 않음">
    <div className="flex flex-wrap items-center justify-between gap-2"><div className="flex flex-wrap rounded-lg bg-slate-100 p-1">{availableGroups.filter(([key]) => key !== 'oil_quotes').map(groupButton)}</div><div className="flex flex-wrap gap-1">{periods.map(([label, value]) => {const key = value == null ? 'all' : crypto ? '30s' : value === 30 ? '1m' : value === 90 ? '3m' : '1y'; return <Pill key={label} active={period === key} onClick={() => {setComparisonStarted(true); setPeriod(key);}}>{label}</Pill>;})}</div></div>
    {availableGroups.some(([key]) => key === 'oil_quotes') && <div className="mt-2 flex items-center gap-2"><span className="text-[11px] font-semibold text-slate-500">추가 추천</span><div className="rounded-lg bg-slate-100 p-1">{availableGroups.filter(([key]) => key === 'oil_quotes').map(groupButton)}</div></div>}
    <div className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-xs leading-5 text-slate-700">
      <strong className="text-slate-900">{preset.question}</strong><br/>
      {priceMode ? '가격 변화 비교' : '금리 수준 비교'} · Y축: {priceMode ? '기준일 대비 누적 가격 변화율(%)' : '국채 수익률(연 %)'} · X축: {seconds ? '공통 1초 관측 시각' : '공통 관측일'}
      <br/>{priceMode ? '각 자산의 시작 관측값을 0%로 맞춰 가격 변화를 비교합니다. 배당 포함 총수익률은 아닙니다.' : '금리 관측값을 그대로 비교하며 0%로 맞추지 않습니다.'}
      <br/>{priceMode ? '선이 높을수록 기준일 이후 가격 상승 폭이 큽니다.' : '선이 높을수록 해당 만기의 국채 수익률 수준이 높습니다.'}
      {result && <><br/>실제 공통 기간 {timeText(result.start)} ~ {timeText(result.end)} · 기준일 {timeText(result.start)} · 공통 관측 {result.count}개</>}
    </div>
    <div className="mt-2 flex flex-wrap items-center gap-2">
      <label htmlFor="comparison-add" className="text-xs font-semibold text-slate-600">+ 지표 추가</label>
      <select id="comparison-add" value="" disabled={ids.length >= 4 || !candidates.length} onChange={event => {const id = event.target.value; if (id) setAddedIds(previous => previous.length >= 2 || previous.includes(id) ? previous : [...previous, id]);}} className="max-w-full rounded-md border border-slate-200 bg-white px-2 py-1 text-xs text-slate-700">
        <option value="">{ids.length >= 4 ? '최대 4개' : candidates.length ? '가격 자산 선택' : '비교 가능한 후보 없음'}</option>
        {candidates.map(item => <option key={item.id} value={item.id}>{item.name} ({item.id})</option>)}
      </select><span className="text-[11px] text-slate-500">{ids.length}/4 · {priceMode ? '같은 관측일이 2개 이상인 가격 자산만 표시' : '같은 정의의 추가 미국 국채 금리 데이터 없음'}</span>
    </div>
    {/* comparisonStarted는 초기값 true — 최초 진입부터 자동 조회하므로 별도 시작 버튼은 표시하지 않는다. */}
    {result ? <><div className="mt-3 flex flex-wrap gap-3" role="group" aria-label="비교 차트 범례">{names.map((name, index) => {const id = ids[index]; const visible = shown[id] !== false; return <span key={id} className="flex items-center gap-1"><button onClick={() => setShown(current => ({...current, [id]: !visible}))} aria-pressed={visible} className={`flex items-center gap-1.5 text-xs font-semibold ${visible ? 'text-slate-800' : 'text-slate-400 line-through'}`}><span className="h-2.5 w-2.5 rounded-full" style={{backgroundColor: COMPARISON_COLORS[index]}}/>{name}</button>{index > 1 && <button onClick={() => setAddedIds(current => current.filter(value => value !== id))} aria-label={`${name} 비교에서 제거`} className="text-xs text-slate-400 hover:text-slate-700">×</button>}</span>;})}</div>
      <div className="mt-2 h-[260px] w-full"><ResponsiveContainer width="100%" height="100%"><LineChart data={result.rows} margin={{top: 12, right: 14, bottom: 4, left: 2}}><CartesianGrid stroke="#e2e8f0" vertical={false} strokeDasharray="3 5"/><XAxis dataKey="time" tick={{fontSize: 10, fill: '#64748b'}} tickFormatter={value => seconds ? new Date(value).toLocaleTimeString('ko-KR', {timeZone: 'Asia/Seoul', hour12: false}) : String(value).slice(5)} minTickGap={30} tickLine={false}/><YAxis width={58} tick={{fontSize: 10, fill: '#64748b'}} tickFormatter={value => `${number(value)}%`} tickLine={false} domain={['auto', 'auto']}/><Tooltip cursor={{stroke: '#94a3b8', strokeDasharray: '3 3'}} labelFormatter={value => timeText(value)} formatter={(value, name) => [priceMode ? signed(value) : `${number(value)}%`, name]} contentStyle={{fontSize: 11, borderRadius: 8}}/>{ids.map((id, index) => shown[id] !== false && <Line key={id} name={names[index]} dataKey={`v${index}`} stroke={COMPARISON_COLORS[index]} strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false}/>)}</LineChart></ResponsiveContainer></div>
      <p className="mt-2 text-[11px] leading-4 text-slate-500">{priceMode ? '정규화: (관측 가격 ÷ 기준일 가격 − 1) × 100.' : '금리 수준 원값 비교. 두 만기의 차이는 %p입니다.'} {seconds && '1초 관측 공백은 연결하지 않습니다.'}</p></> : <p className="flex h-[260px] items-center justify-center text-center text-xs text-slate-500">{serverComparison?.key === comparisonKey && serverComparison.error
      ? (/not supported/i.test(serverComparison.error)
        ? 'Finance에서 지원하지 않는 비교 조합입니다. 다른 그룹 또는 지표를 선택하세요.'
        : `비교 데이터 조회 실패 · ${serverComparison.error}`)
      : comparisonLoading ? '비교 데이터를 조회하고 있습니다.'
      : '해당 기간에 선택 지표의 공통 관측 시점이 2개 미만이거나 조회할 수 없습니다.'}</p>}
    {priceMode && final?.v0 != null && final?.v1 != null && <p className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-700">최종 변화율 {names[0]} {signed(final.v0)} · {names[1]} {signed(final.v1)} · 차이 {signed(final.v0 - final.v1, ' %p')}</p>}
  </Panel>;
});

export default function MarketDashboardPage({market, onMarket, range, onRange}) {
  const [markets, setMarkets] = useState({});
  const [historyCatalog, setHistoryCatalog] = useState([]);
  const [historyInterval, setHistoryInterval] = useState('1d');
  const [hourlySeries, setHourlySeries] = useState({});
  const [detailSeries, setDetailSeries] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [interacting, setInteracting] = useState(false);
  const [miniRange, setMiniRange] = useState(null);
  const [marketErrors, setMarketErrors] = useState([]);
  const [economicIndicators, setEconomicIndicators] = useState([]);
  const [industryIndicators, setIndustryIndicators] = useState([]);
  const indicators = useMemo(() => [...economicIndicators, ...industryIndicators], [economicIndicators, industryIndicators]);
  const [indicatorId, setIndicatorId] = useState(null);
  const [chartMode, setChartMode] = useState('line');
  const [indicatorSeries, setIndicatorSeries] = useState(null);
  const [miniSeries, setMiniSeries] = useState({});
  const [relatedOverrides, setRelatedOverrides] = useState({});
  const [watchlistIds, setWatchlistIds] = useState(storedWatchlistIds);
  const [unavailableMiniIds, setUnavailableMiniIds] = useState([]);
  const [indicatorError, setIndicatorError] = useState('');
  const [economicError, setEconomicError] = useState('');
  const [industryError, setIndustryError] = useState('');
  const drag = useRef(null);
  const dragFrame = useRef(0);
  const pendingDrag = useRef(null);
  const wheelFrame = useRef(0);
  const wheelIdle = useRef(0);
  const pendingWheel = useRef(null);
  const liveWindow = useRef(null);
  const interactingRef = useRef(false);
  const loadGeneration = useRef(0);
  const setInteraction = useCallback(value => {
    if (interactingRef.current === value) return;
    interactingRef.current = value;
    setInteracting(value);
  }, []);
  const detailCache = useRef([]);
  const chartRef = useRef(null);
  const chartSectionRef = useRef(null);
  const overviewRef = useRef(null);
  const marketMetadata = useMemo(() => ({...MARKETS, ...Object.fromEntries(historyCatalog.map(item => [item.asset_id, {
    name: item.display_name, code: item.source_symbol, unit: item.unit,
    latestValue: item.intervals?.['1d']?.latest_value, latestTime: item.intervals?.['1d']?.last,
    cadence: '일별' + (item.intervals?.['1h'] ? ' · 1시간봉' : ''), source: item.source,
    category: item.asset_type === 'index' ? '주가지수' : item.asset_type === 'equity' ? '주식' : item.asset_type === 'crypto' ? '암호화폐' : '원자재',
    search: `${item.display_name} ${item.source_symbol} ${item.instrument_type}`,
  }]))}), [historyCatalog]);
  const catalog = useMemo(() => buildCatalog(markets, indicators, marketMetadata), [markets, indicators, marketMetadata]);
  const toggleWatchlist = useCallback(id => setWatchlistIds(previous => previous.includes(id) ? previous.filter(value => value !== id) : [...previous, id]), []);
  useEffect(() => {try {localStorage.setItem(WATCHLIST_STORAGE_KEY, JSON.stringify(watchlistIds));} catch {}}, [watchlistIds]);
  const anchorId = indicatorId || market;
  const relatedIds = useMemo(() => recommendedIds(anchorId, catalog, relatedOverrides[anchorId], unavailableMiniIds), [anchorId, catalog, relatedOverrides, unavailableMiniIds]);
  const miniCatalog = useMemo(() => catalog.filter(item => !unavailableMiniIds.includes(item.id)), [catalog, unavailableMiniIds]);
  const loadRelated = useCallback(() => {
    const ids = relatedIds.filter(id => id && !marketMetadata[id] && !miniSeries[id]);
    if (!ids.length) return;
    Promise.allSettled(ids.map(id => financeApi.indicatorSeries(id))).then(results => {
      const loaded = {}, failed = [];
      results.forEach((result, index) => {if (result.status === 'fulfilled' && Array.isArray(result.value?.points) && result.value.points.length) loaded[ids[index]] = result.value; else failed.push(ids[index]);});
      if (Object.keys(loaded).length) setMiniSeries(previous => ({...previous, ...loaded}));
      if (failed.length) setUnavailableMiniIds(previous => [...new Set([...previous, ...failed])]);
    });
  }, [relatedIds, marketMetadata, miniSeries]);

  useEffect(() => {
    let active = true;
    const generation = loadGeneration.current;
    financeApi.marketHistoryCatalog().then(data => {
      if (!active || generation !== loadGeneration.current) return;
      const available = Array.isArray(data?.assets) ? data.assets.filter(item => item?.asset_id) : [];
      setHistoryCatalog(available);
    }).catch(() => {if (active && generation === loadGeneration.current) setMarketErrors(previous => [...new Set([...previous, 'catalog'])]);});
    financeApi.indicators('financial_economic').then(data => {
      if (!active || generation !== loadGeneration.current) return;
      if (Array.isArray(data?.indicators)) setEconomicIndicators(data.indicators.filter(row => row?.indicator_id));
      else setEconomicError('경제·금융 지표 목록 응답을 확인할 수 없습니다.');
    }).catch(() => {if (active && generation === loadGeneration.current) setEconomicError('경제·금융 지표 목록을 조회하지 못했습니다.');});
    financeApi.indicators('industry').then(data => {
      if (!active || generation !== loadGeneration.current) return;
      if (Array.isArray(data?.indicators)) setIndustryIndicators(data.indicators.filter(row => row?.indicator_id));
      else setIndustryError('산업 지표 목록 응답을 확인할 수 없습니다.');
    }).catch(() => {if (active && generation === loadGeneration.current) setIndustryError('산업 지표 목록을 조회하지 못했습니다.');});
    return () => {active = false;};
  }, []);
  // Finance 카탈로그에 없는 기본 시장(코스피·코스닥)은 시계열을 직접 불러 카드·워치리스트에 표시한다.
  useEffect(() => {
    let active = true;
    const generation = loadGeneration.current;
    const missing = Object.keys(MARKETS).filter(id => !markets[id] && marketMetadata[id]?.latestValue == null);
    missing.forEach(id => financeApi.marketSeries(id, '1d', {max_points: 450, view: 'line'}).then(data => {
      if (active && generation === loadGeneration.current && Array.isArray(data?.points))
        setMarkets(previous => Object.fromEntries([...Object.entries(previous).filter(([key]) => key !== id), [id, data]].slice(-8)));
    }).catch(() => {}));
    return () => {active = false;};
  }, [markets, marketMetadata]);
  useEffect(() => {
    if (indicatorId || (historyInterval === '1h' && historyCatalog.some(item => item.asset_id === market && item.intervals?.['1h'])) || markets[market]) return;
    let active = true;
    const generation = loadGeneration.current;
    financeApi.marketSeries(market, '1d', {max_points: 450, view: 'line'}).then(data => {
      if (active && generation === loadGeneration.current && Array.isArray(data?.points)) setMarkets(previous => Object.fromEntries([...Object.entries(previous).filter(([key]) => key !== market), [market, data]].slice(-8)));
      else if (active && generation === loadGeneration.current) setMarketErrors(previous => [...new Set([...previous, market])]);
    }).catch(() => {if (active && generation === loadGeneration.current) setMarketErrors(previous => [...new Set([...previous, market])] );});
    return () => {active = false;};
  }, [market, indicatorId, historyInterval, historyCatalog, markets]);
  useEffect(() => {
    if (historyInterval !== '1h' || !historyCatalog.some(item => item.asset_id === market && item.intervals?.['1h']) || hourlySeries[market]) return;
    let active = true;
    const generation = loadGeneration.current;
    financeApi.marketSeries(market, '1h', {max_points: 450, view: 'line'}).then(data => {
      if (active && generation === loadGeneration.current) setHourlySeries(previous => ({...previous, [market]: data}));
    }).catch(() => {if (active && generation === loadGeneration.current) setHistoryInterval('1d');});
    return () => {active = false;};
  }, [market, historyInterval, historyCatalog, hourlySeries]);
  useEffect(() => {
    if (!indicatorId) {setIndicatorSeries(null); setIndicatorError(''); return;}
    let active = true;
    const generation = loadGeneration.current;
    setIndicatorSeries(null); setIndicatorError('');
    if (miniSeries[indicatorId]) {setIndicatorSeries(miniSeries[indicatorId]); return;}
    financeApi.indicatorSeries(indicatorId).then(data => {
      if (!active || generation !== loadGeneration.current) return;
      if (data && Array.isArray(data.points)) setIndicatorSeries(data);
      else setIndicatorError('지표 추세 응답을 확인할 수 없습니다.');
    }).catch(() => {if (active && generation === loadGeneration.current) setIndicatorError('지표 추세를 조회하지 못했습니다.');});
    return () => {active = false;};
  }, [indicatorId]);
  const chosenIndicator = indicators.find(row => row.indicator_id === indicatorId);
  const activeSeries = indicatorId ? indicatorSeries : historyInterval === '1h' && historyCatalog.some(item => item.asset_id === market) ? hourlySeries[market] : markets[market];
  const points = useMemo(() => indicatorId ? (indicatorSeries?.points || []).map(point => ({time: point.time, price: point.value})) : (activeSeries?.points || []), [indicatorId, indicatorSeries, activeSeries]);
  const historyInfo = historyCatalog.find(item => item.asset_id === market)?.intervals?.[historyInterval];
  const fullStart = Date.parse(historyInfo?.first || points[0]?.time);
  const fullEnd = Date.parse(historyInfo?.last || points.at(-1)?.time);
  const requestedStart = Date.parse(range?.start), requestedEnd = Date.parse(range?.end);
  const windowStart = Number.isFinite(requestedStart) && Number.isFinite(requestedEnd) && requestedEnd > requestedStart && requestedEnd >= fullStart && requestedStart <= fullEnd ? clamp(requestedStart, fullStart, fullEnd) : fullStart;
  const windowEnd = Number.isFinite(requestedStart) && Number.isFinite(requestedEnd) && requestedEnd > requestedStart && requestedEnd >= fullStart && requestedStart <= fullEnd ? clamp(requestedEnd, windowStart, fullEnd) : fullEnd;
  const overviewHasOhlc = points.some(point => point.open != null);
  const requestedView = chartMode === 'candle' && overviewHasOhlc ? 'candle' : 'line';
  const detailKey = `${market}|${historyInterval}|${requestedView}`;
  const detailedEnough = entry => entry?.key === detailKey && entry.start <= windowStart && entry.end >= windowEnd
    && (!entry.data.visualization_aggregated || windowEnd - windowStart >= (entry.end - entry.start) * .75);
  const selectedDetail = detailedEnough(detailSeries) ? detailSeries : detailCache.current.find(detailedEnough);
  useEffect(() => {
    if (interacting || dragging || indicatorId || !historyInfo || !activeSeries || !range?.start || !activeSeries.visualization_aggregated || selectedDetail) return;
    let active = true;
    const timer = setTimeout(() => {
      const span = windowEnd - windowStart;
      const start = Math.max(fullStart, windowStart - span * .15);
      const end = Math.min(fullEnd, windowEnd + span * .15);
      const options = {max_points: 450, view: requestedView, start: new Date(start).toISOString(), end: new Date(end).toISOString()};
      financeApi.marketSeries(market, historyInterval, options).then(data => {
        if (!active) return;
        const entry = {key: detailKey, start, end, data};
        detailCache.current = [entry, ...detailCache.current.filter(old => old.key !== detailKey || old.start !== start || old.end !== end)].slice(0, 8);
        setDetailSeries(entry);
      }).catch(() => {});
    }, 250);
    return () => {active = false; clearTimeout(timer);};
  }, [detailKey, dragging, interacting, indicatorId, activeSeries, historyInfo?.first, historyInfo?.last, windowStart, windowEnd, selectedDetail]);
  useEffect(() => {
    if (interacting) return undefined;
    const timer = setTimeout(() => setMiniRange(range?.start && range?.end ? {start: range.start, end: range.end} : null), 220);
    return () => clearTimeout(timer);
  }, [range?.start, range?.end, interacting]);
  const displaySeries = selectedDetail?.data || activeSeries;
  const chartDomain = useMemo(() => Number.isFinite(windowStart) && Number.isFinite(windowEnd) ? [windowStart, windowEnd] : null, [windowStart, windowEnd]);
  const visible = useMemo(() => {
    if (selectedDetail) {
      const detailPoints = selectedDetail.data.points || [];
      return detailPoints.slice(lowerBound(detailPoints, windowStart), lowerBound(detailPoints, windowEnd + 1));
    }
    if (!range?.start || !Number.isFinite(windowStart) || !Number.isFinite(windowEnd)) return points;
    return points.slice(lowerBound(points, windowStart), lowerBound(points, windowEnd + 1));
  }, [points, selectedDetail, range?.start, windowStart, windowEnd]);
  const cancelPendingWheel = useCallback(() => {
    if (wheelFrame.current) cancelAnimationFrame(wheelFrame.current);
    if (wheelIdle.current) clearTimeout(wheelIdle.current);
    wheelFrame.current = 0; wheelIdle.current = 0; pendingWheel.current = null; liveWindow.current = null;
    setInteraction(false);
  }, [setInteraction]);
  const setWindow = (start, end) => {
    if (!points.length) return;
    cancelPendingWheel();
    const a = clamp(start, 0, points.length - 1), b = clamp(end, a, points.length - 1);
    onRange(a === 0 && b === points.length - 1 ? null : {start: points[a].time, end: points[b].time});
  };
  const shortcut = days => {
    if (!points.length || !Number.isFinite(fullStart) || !Number.isFinite(fullEnd)) return;
    cancelPendingWheel();
    const start = Math.max(fullStart, fullEnd - days * 86400000);
    onRange(start <= fullStart ? null : {start: new Date(start).toISOString(), end: new Date(fullEnd).toISOString()});
  };
  const zoom = (factor, deferred = false) => {
    if (points.length < 2 || !Number.isFinite(fullStart) || !Number.isFinite(fullEnd)) return;
    const ratio = lastZoomRatio.current;
    const minimum = historyInterval === '1h' ? 2 * 3600000 : activeSeries?.resolution === '1s' ? 2000 : 2 * 86400000;
    const base = liveWindow.current || {start: windowStart, end: windowEnd};
    const next = anchoredWindow(base.start, base.end, fullStart, fullEnd, factor, ratio, minimum);
    if (Math.abs(next.start - base.start) < 1 && Math.abs(next.end - base.end) < 1) return;
    liveWindow.current = next;
    const value = Math.abs(next.start - fullStart) < 1 && Math.abs(next.end - fullEnd) < 1
      ? null : {start: new Date(next.start).toISOString(), end: new Date(next.end).toISOString()};
    if (!deferred) {onRange(value); return;}
    setInteraction(true);
    if (wheelIdle.current) clearTimeout(wheelIdle.current);
    wheelIdle.current = setTimeout(() => {wheelIdle.current = 0; setInteraction(false);}, 350);
    pendingWheel.current = value;
    if (!wheelFrame.current) wheelFrame.current = requestAnimationFrame(() => {
      wheelFrame.current = 0;
      const current = pendingWheel.current;
      pendingWheel.current = null;
      onRange(current);
    });
  };
  const lastZoomRatio = useRef(.5);
  const zoomRef = useRef(zoom);
  zoomRef.current = zoom;
  useEffect(() => {
    const node = chartRef.current;
    if (!node || points.length < 2) return undefined;
    const wheel = event => {
      event.preventDefault();
      const plot = plotBounds(node);
      lastZoomRatio.current = clamp((event.clientX - plot.left) / plot.width, 0, 1);
      zoomRef.current(event.deltaY < 0 ? .8 : 1.25, true);
    };
    node.addEventListener('wheel', wheel, {passive: false});
    return () => node.removeEventListener('wheel', wheel);
  }, [points.length]);
  useEffect(() => {if (!interactingRef.current) liveWindow.current = {start: windowStart, end: windowEnd};}, [market, historyInterval, indicatorId, windowStart, windowEnd, interacting]);
  useEffect(() => () => {if (wheelFrame.current) cancelAnimationFrame(wheelFrame.current); if (wheelIdle.current) clearTimeout(wheelIdle.current); if (dragFrame.current) cancelAnimationFrame(dragFrame.current);}, []);
  const onPointerDown = event => {if (event.button !== 0 || points.length < 2) return; if (wheelIdle.current) clearTimeout(wheelIdle.current); wheelIdle.current = 0; pendingDrag.current = null; drag.current = {x: event.clientX, plotWidth: plotBounds(event.currentTarget).width, start: windowStart, end: windowEnd}; setDragging(true); setInteraction(true); event.currentTarget.setPointerCapture(event.pointerId);};
  const onPointerMove = event => {
    if (!drag.current) return;
    if (event.clientX === drag.current.lastX) return;
    drag.current.lastX = event.clientX;
    const span = drag.current.end - drag.current.start;
    if (span >= fullEnd - fullStart) return;
    const shift = (drag.current.x - event.clientX) / drag.current.plotWidth * span;
    const start = clamp(drag.current.start + shift, fullStart, fullEnd - span);
    pendingDrag.current = {start: new Date(start).toISOString(), end: new Date(start + span).toISOString()};
    if (!dragFrame.current) dragFrame.current = requestAnimationFrame(() => {dragFrame.current = 0; onRange(pendingDrag.current);});
  };
  const endDrag = () => {if (dragFrame.current) {cancelAnimationFrame(dragFrame.current); dragFrame.current = 0; if (pendingDrag.current) onRange(pendingDrag.current);} drag.current = null; setDragging(false); setInteraction(false);};
  const selectMarket = useCallback(key => {cancelPendingWheel(); setIndicatorId(null); setHistoryInterval('1d'); onMarket(key); onRange(null);}, [cancelPendingWheel, onMarket, onRange]);
  const selectCatalogItem = useCallback((item, scrollTarget = 'chart') => {
    if (item.kind === 'market') selectMarket(item.id); else setIndicatorId(item.id);
    if (scrollTarget === 'overview') {
      const top = overviewRef.current?.getBoundingClientRect().top;
      if (top != null && (top < 16 || top > window.innerHeight * .4))
        window.scrollTo({top: Math.max(0, window.scrollY + top - 16), behavior: 'smooth'});
    } else chartSectionRef.current?.scrollIntoView({behavior: 'smooth', block: 'start'});
  }, [selectMarket]);
  const selectOverviewItem = useCallback(item => selectCatalogItem(item, 'overview'), [selectCatalogItem]);
  const replaceRelated = useCallback((slot, id) => setRelatedOverrides(previous => ({
    ...previous,
    [anchorId]: Object.fromEntries(relatedIds.map((current, index) => [index, index === slot ? id : current])),
  })), [anchorId, relatedIds]);
  const observedPoints = useMemo(() => points.filter(point => point.price != null), [points]);
  const latest = observedPoints.at(-1);
  const chartName = indicatorId ? indicatorInfo(chosenIndicator || {indicator_id: indicatorId}).name : marketMetadata[market]?.name || market;
  const chartUnit = indicatorId ? indicatorUnit(chosenIndicator || {indicator_id: indicatorId}) : marketMetadata[market]?.unit || '';
  const canCandle = !indicatorId && observedPoints.length > 0 && observedPoints.every(point => [point.open, point.high, point.low, point.close].every(value => value != null && Number.isFinite(value)));
  const canVolume = !indicatorId && observedPoints.some(point => point.volume != null && Number.isFinite(point.volume));
  const activeMode = canCandle && chartMode === 'candle' ? 'candle' : 'line';
  const plottedPoints = useMemo(() => interacting && activeMode !== 'candle' ? interactionPoints(visible) : visible, [interacting, activeMode, visible]);
  const volumePoints = useMemo(() => canVolume ? volumeBuckets(visible, chartDomain) : null, [canVolume, visible, chartDomain]);
  const volumeUnit = latest?.volume_unit || (market === 'BTCUSDT' ? 'BTC' : market === 'ETHUSDT' ? 'ETH' : '원본 단위');
  const chartChange = indicatorId ? indicatorChange(chosenIndicator) : marketChange(market, points, activeSeries);
  const shortcuts = !indicatorId && activeSeries?.resolution === '1s' ? [['1분', 1 / 1440], ['5분', 5 / 1440]] : activeSeries?.frequency === 'monthly' || activeSeries?.frequency === 'quarterly' ? [['1년', 365], ['3년', 1095]] : [['1개월', 30], ['3개월', 90], ['1년', 365]];
  const refreshMarketData = () => {
    const generation = ++loadGeneration.current;
    financeApi.clearCache();
    financeApi.marketHistoryCatalog({refresh: true}).then(data => {if (generation === loadGeneration.current) setHistoryCatalog(data.assets);}).catch(() => {if (generation === loadGeneration.current) setMarketErrors(previous => [...new Set([...previous, 'catalog'])]);});
    financeApi.indicators('financial_economic', {refresh: true}).then(data => {if (generation === loadGeneration.current) setEconomicIndicators(data.indicators);}).catch(() => {if (generation === loadGeneration.current) setEconomicError('경제·금융 지표 목록을 조회하지 못했습니다.');});
    financeApi.indicators('industry', {refresh: true}).then(data => {if (generation === loadGeneration.current) setIndustryIndicators(data.indicators);}).catch(() => {if (generation === loadGeneration.current) setIndustryError('산업 지표 목록을 조회하지 못했습니다.');});
    if (indicatorId) financeApi.indicatorSeries(indicatorId, {refresh: true}).then(data => {if (generation === loadGeneration.current) setIndicatorSeries(data);}).catch(() => {if (generation === loadGeneration.current) setIndicatorError('지표 추세를 조회하지 못했습니다.');});
    else financeApi.marketSeries(market, historyInterval, {max_points: 450, view: 'line', refresh: true}).then(data => {
      if (generation !== loadGeneration.current) return;
      if (historyInterval === '1h') setHourlySeries(previous => ({...previous, [market]: data}));
      else setMarkets(previous => Object.fromEntries([...Object.entries(previous).filter(([key]) => key !== market), [market, data]].slice(-8)));
    }).catch(() => {if (generation === loadGeneration.current) setMarketErrors(previous => [...new Set([...previous, market])]);});
  };

  return <div className="space-y-5">
    <header className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-xs font-semibold text-blue-700">MARKET DASHBOARD</p><h1 className="mt-1 font-display text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">시장 한눈에 보기</h1><p className="mt-2 text-sm text-slate-600">시장 가격, 경제지표와 발표 일정을 실제 저장 데이터로 함께 살펴봅니다.</p></div><div className="flex items-center gap-2"><button type="button" onClick={refreshMarketData} className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-50">데이터 새로고침</button><span className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600">저장된 관측값 · 실시간 시세 아님</span></div></header>
    <div ref={overviewRef} className="grid items-start gap-4 xl:grid-cols-[340px_minmax(0,1fr)]">
      <Watchlist ids={watchlistIds} assets={catalog} activeId={anchorId} onSelect={selectOverviewItem} onRemove={toggleWatchlist}/>
      <div className="min-w-0 space-y-5">
    {marketErrors.length > 0 && <p role="alert" className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">시장 데이터 일부를 조회하지 못했습니다: {marketErrors.join(', ')}</p>}
    {(economicError || industryError) && <p role="alert" className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">{[economicError, industryError].filter(Boolean).join(' · ')} 다른 조회 영역은 계속 사용할 수 있습니다.</p>}
    <section aria-label="주요 시장 요약">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-display text-lg font-bold text-slate-900">주요 시장 <span className="ml-1 text-xs font-semibold text-blue-700">MARKET SNAPSHOT</span></h2>
        <p className="text-xs text-slate-500">저장된 최근 관측값 · 카드를 누르면 중앙 차트가 바뀝니다</p>
      </div>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-6">
        {MARKET_SNAPSHOT.map(({id, sector, name}) => {
          const item = catalog.find(entry => entry.id === id);
          const change = item ? catalogChange(item) : null;
          return <button key={id} type="button" disabled={!item} onClick={() => selectOverviewItem(item)}
            aria-pressed={anchorId === id}
            title={item ? `${name} · ${timeText(item.latestTime)} · ${item.source || '출처 미확인'} · ${item.cadence || '관측 주기 미확인'} · 저장된 관측값, 실시간 시세 아님` : `${name} · 조회 가능한 저장 데이터 없음`}
            className={`min-w-0 rounded-xl border bg-white p-3 text-left transition hover:border-blue-300 disabled:cursor-default disabled:hover:border-slate-200 2xl:p-2 ${anchorId === id ? 'border-blue-500 ring-1 ring-blue-100' : 'border-slate-200'}`}>
            <span className="block text-[11px] font-semibold text-blue-700 2xl:text-[10px]">{sector}</span>
            <span className="mt-1 block truncate text-sm font-bold text-slate-900 2xl:text-xs">{item?.name || name}</span>
            <span className="block truncate text-[11px] text-slate-500">{id}</span>
            <span className="mt-2 block truncate font-mono text-lg font-bold tabular-nums text-slate-900 2xl:text-base">{number(item?.latestValue)} <span className="font-sans text-[11px] font-medium text-slate-500 2xl:text-[10px]">{item?.unit || ''}</span></span>
            <span className={`mt-1 block truncate text-xs font-semibold 2xl:text-[10px] ${change?.value > 0 ? 'text-red-600' : change?.value < 0 ? 'text-blue-700' : 'text-slate-500'}`}>{change ? signed(change.value, change.unit) : '비교 기준 부족'} <span className="font-normal text-slate-500">{change?.label}</span></span>
          </button>;
        })}
      </div>
    </section>
    <div className="grid items-start gap-4 2xl:grid-cols-[minmax(0,11fr)_minmax(0,9fr)]">
      <section ref={chartSectionRef} className="min-w-0 rounded-xl border border-slate-200 bg-white p-4 sm:p-5" aria-label="선택된 시장 차트"><div className="flex flex-wrap items-start justify-between gap-4 sm:grid sm:grid-cols-[minmax(0,1fr)_auto]"><div className="min-w-0"><p className="text-xs font-semibold text-blue-700">{indicatorId ? 'ECONOMIC INDICATOR' : 'MARKET TREND'}</p><h2 className="mt-1 font-display text-xl font-bold text-slate-900">{chartName} <span className="text-sm font-medium text-slate-500">{indicatorId || (marketMetadata[market]?.code || market)}</span></h2><div className="mt-2 flex flex-wrap items-baseline gap-x-3 gap-y-1"><p className="font-mono text-2xl font-bold tabular-nums text-slate-900">{number(latest?.price)} <span className="text-sm font-medium text-slate-500">{chartUnit}</span></p><span className={`font-mono text-sm font-semibold ${chartChange?.value > 0 ? 'text-red-600' : chartChange?.value < 0 ? 'text-blue-700' : 'text-slate-500'}`}>{chartChange ? signed(chartChange.value, chartChange.unit) : '비교 기준 부족'} <span className="font-sans text-xs font-normal text-slate-500">{chartChange?.label}</span></span></div><p className="mt-1 text-xs font-medium text-slate-600">최신 저장 관측 · {timeText(latest?.time)}</p></div><div className="flex flex-col items-start gap-2 sm:items-end sm:justify-self-end"><div className="flex rounded-lg border border-slate-200 bg-slate-50 p-1" aria-label="차트 유형"><button onClick={() => setChartMode('line')} aria-pressed={activeMode === 'line'} className={`rounded-md px-3 py-1.5 text-xs font-semibold ${activeMode === 'line' ? 'bg-white text-blue-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}>라인</button><button onClick={() => setChartMode('candle')} disabled={!canCandle} aria-pressed={activeMode === 'candle'} title={!canCandle ? '실제 OHLC 데이터가 있는 시장에서만 사용 가능' : '실제 OHLC 캔들'} className={`rounded-md px-3 py-1.5 text-xs font-semibold ${activeMode === 'candle' ? 'bg-white text-blue-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'} disabled:cursor-not-allowed disabled:opacity-40`}>캔들</button></div><div className="flex flex-wrap gap-1">{shortcuts.map(([label, days]) => <Pill key={label} onClick={() => shortcut(days)}>{label}</Pill>)}<Pill onClick={() => setWindow(0, points.length - 1)}>전체</Pill></div></div></div>
        {!indicatorId && historyCatalog.some(item => item.asset_id === market) && <div className="mt-3 flex flex-wrap items-center gap-2 text-xs"><span className="font-semibold text-slate-600">관측 주기</span>{['1d', '1h'].filter(interval => historyCatalog.find(item => item.asset_id === market)?.intervals?.[interval]).map(interval => <button key={interval} onClick={() => {cancelPendingWheel(); setHistoryInterval(interval); onRange(null);}} aria-pressed={historyInterval === interval} className={`rounded-md border px-2 py-1 ${historyInterval === interval ? 'border-blue-500 bg-blue-50 text-blue-700' : 'border-slate-200 text-slate-600'}`}>{interval === '1d' ? '일봉' : '1시간봉'}</button>)}</div>}
        <p className="mt-3 text-xs leading-5 text-slate-600">{activeSeries ? `${activeSeries.source ? SOURCE[activeSeries.source] || activeSeries.source : '출처 미제공'} · ${indicatorId ? FREQUENCY[activeSeries.frequency] || activeSeries.frequency : activeSeries.resolution === 'daily' || activeSeries.resolution === '1d' ? '일별' : activeSeries.resolution === '1h' ? '1시간봉' : '1초 집계'} · 전체 보유 범위 ${timeText(historyInfo?.first || points[0]?.time)} ~ ${timeText(historyInfo?.last || points.at(-1)?.time)} · ${historyInfo?.count || activeSeries.original_count || observedPoints.length}개 원본 관측` : '저장 데이터 조회 중…'}</p>
        {displaySeries?.visualization_aggregated && <p className="mt-1 text-[11px] text-slate-500">화면 표시용 축약 {displaySeries.display_count}점 / 조회 구간 원본 {displaySeries.original_count}점 · 확대하면 해당 구간 원본을 다시 조회합니다.</p>}
        {indicatorError && <p role="alert" className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-800">{indicatorError}</p>}
        {points.length ? <><div ref={chartRef} className={`mt-4 w-full cursor-grab touch-pan-y active:cursor-grabbing ${canVolume ? 'h-[470px]' : 'h-[400px]'}`} onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={endDrag} onPointerCancel={endDrag}><PricePlot data={plottedPoints} volumeData={volumePoints} dataKey="price" timeKey="time" label={chartName} unit={chartUnit} mode={activeMode} showVolume={canVolume} volumeUnit={volumeUnit} enhanced interval={activeSeries?.resolution} timeDomain={chartDomain} source={SOURCE[activeSeries?.source] || activeSeries?.source || ''} lastPrice={!indicatorId ? latest?.price : null}/></div><div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2 text-xs text-slate-500"><span>표시 범위 {timeText(visible[0]?.time)} ~ {timeText(visible.at(-1)?.time)} · {indicatorId || ['daily', '1d'].includes(activeSeries?.resolution) ? '날짜축' : '시간축 KST'} · {indicatorId ? '마우스 이동으로 관측값 확인' : '마우스 이동으로 시·고·저·종과 거래량 확인'}</span><div className="flex items-center gap-1"><button aria-label="차트 축소" title="차트 축소" onClick={() => zoom(1.5)} className="rounded-lg p-2 hover:bg-slate-100">−</button><button aria-label="차트 확대" title="차트 확대" onClick={() => zoom(.67)} className="rounded-lg p-2 hover:bg-slate-100">+</button><button onClick={() => setWindow(0, points.length - 1)} className="rounded-lg px-2 py-1 hover:bg-slate-100">전체 보기</button></div></div></> : <div className="flex h-[400px] items-center justify-center text-sm text-slate-500">{indicatorError || marketErrors.includes(market) ? '차트 데이터를 조회하지 못했습니다.' : activeSeries ? '저장된 관측값이 없습니다.' : '차트 데이터를 읽는 중…'}</div>}
        {!indicatorId && market.endsWith('USDT') && activeSeries && <p className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-900">과거 짧은 수집 테스트 구간입니다. 한 건의 마지막 체결을 시장 전체의 현재가로 해석하지 마세요. 선이 끊긴 구간: 확인된 무거래 {activeSeries.gaps?.confirmed_no_trades || 0}곳 · 무거래/수집 누락 판별 불가 {activeSeries.gaps?.unverified || 0}곳.</p>}
        {!indicatorId && latest && <details className="mt-3 border-t border-slate-100 pt-3 text-xs text-slate-600"><summary className="cursor-pointer font-semibold text-slate-700">최근 관측 상세 · 거래 활동</summary><div className="mt-2 flex flex-wrap gap-x-6 gap-y-1"><span>관측 시각 {timeText(latest.time)}</span>{(activeSeries?.latest_observed_volume ?? latest.volume) != null && <span>{volumeUnit === 'tick count' ? '가격 갱신 수' : '거래량'} {number(activeSeries?.latest_observed_volume ?? latest.volume)} {volumeUnit}</span>}{latest.quote_volume != null && <span>거래대금 {number(latest.quote_volume)} USDT</span>}{latest.trading_value != null && <span>거래대금 {number(latest.trading_value)} 원</span>}{latest.trade_count != null && <span>체결 {number(latest.trade_count)}건</span>}</div></details>}
      </section>
      <RelatedCharts anchorId={anchorId} catalog={miniCatalog} ids={relatedIds} markets={markets} miniSeries={miniSeries} range={miniRange} onSelect={selectCatalogItem} onReplace={replaceRelated} onLoad={loadRelated}/>
    </div>
    <div className="grid items-start gap-4">
      <ComparisonPanel markets={markets} catalog={catalog}/>
    </div>
      <CatalogPanel catalog={catalog} activeId={anchorId} onSelect={selectCatalogItem} watchlistIds={watchlistIds} onToggleWatchlist={toggleWatchlist}/>
      </div>
    </div>
  </div>;
}

