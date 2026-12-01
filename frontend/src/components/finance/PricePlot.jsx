import React, {useMemo, useRef} from 'react';
import {Bar, BarChart, CartesianGrid, ComposedChart, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis} from 'recharts';

const number = value => Number(value).toLocaleString('ko-KR', {maximumFractionDigits: 3});
const dateLabel = (value, daily) => daily ? (typeof value === 'number' ? new Date(value).toISOString().slice(0, 10) : String(value)) : `${new Date(value).toLocaleString('ko-KR', {timeZone: 'Asia/Seoul', hour12: false})} KST`;
const tickLabel = (value, daily, wide = false) => {
  const day = typeof value === 'number' ? new Date(value).toISOString().slice(0, 10) : String(value);
  return daily ? wide ? day.slice(2) : day.slice(5) : new Date(value).toLocaleTimeString('ko-KR', {timeZone: 'Asia/Seoul', hour12: false});
};
const upColor = '#dc2626', downColor = '#2563eb';

function CandleShape({x, y, width, height, payload}) {
  if (!payload || [payload.open, payload.high, payload.low, payload.close].some(value => value == null || !Number.isFinite(value))) return null;
  const {open, high, low, close} = payload;
  const center = x + width / 2;
  const bodyWidth = Math.max(1, Math.min(width * .7, 14));
  const scale = high === low ? 0 : height / (high - low);
  const bodyTop = high === low ? y : y + (high - Math.max(open, close)) * scale;
  const bodyHeight = Math.max(2, Math.abs(open - close) * scale);
  const color = close > open ? upColor : close < open ? downColor : '#64748b';
  return <g><line x1={center} x2={center} y1={y} y2={y + Math.max(1, height)} stroke={color} strokeWidth={1.25}/><rect x={center - bodyWidth / 2} y={bodyTop} width={bodyWidth} height={bodyHeight} fill={color} stroke={color}/></g>;
}

function VolumeShape({x, y, width, height, payload}) {
  if (payload?.volume == null) return null;
  const fill = payload.open == null || payload.close == null ? '#94a3b8' : payload.close >= payload.open ? upColor : downColor;
  const barWidth = payload.volume_aggregated ? Math.max(width, 4) : width;
  return <rect x={x - (barWidth - width) / 2} y={y} width={barWidth} height={height} fill={fill}/>;
}

function DataTooltip({active, payload, label, daily, dataKey, name, unit, volumeUnit, source}) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload;
  if (!row) return null;
  const ohlc = [row.open, row.high, row.low, row.close].every(value => value != null && Number.isFinite(value));
  return <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700 shadow-lg"><p className="mb-1 font-semibold text-slate-900">{dateLabel(label, daily)}</p><p className="text-slate-500">{name}</p>{row.aggregated && <p className="mt-1 text-amber-700">표시용 집계 · {row.sample_count}개 관측 · 종료 {dateLabel(row.bucket_end, daily)}</p>}{ohlc ? <div className="mt-1 grid grid-cols-2 gap-x-4 gap-y-1 font-mono tabular-nums"><span>시 {number(row.open)}</span><span>고 {number(row.high)}</span><span>저 {number(row.low)}</span><span>종 {number(row.close)}</span></div> : <p className="mt-1 font-mono font-semibold tabular-nums">{row[dataKey] == null ? '관측값 없음' : `${number(row[dataKey])} ${unit}`}</p>}{ohlc && <p className="mt-1 text-slate-500">가격 단위 {unit}</p>}{row.volume != null && <p className="mt-2 border-t border-slate-100 pt-1">{row.volume_aggregated ? '구간 합산 ' : ''}{volumeUnit === 'tick count' ? '가격 갱신 수' : '거래량'} {number(row.volume)} {volumeUnit}</p>}{source && <p className="mt-1 text-[11px] text-slate-500">출처 {source}</p>}</div>;
}

export default React.memo(function PricePlot({data, volumeData = null, dataKey, timeKey, label, unit = '', source = '', enhanced = false, timeDomain = null, interval = '', lastPrice = null, color = '#2563eb', eventTime, markers = [], mode = 'line', showVolume = false, volumeUnit = ''}) {
  const crosshair = useRef(null);
  const hoverFrame = useRef(0);
  const nextHover = useRef(null);
  const daily = interval === '1d' || interval === 'daily' || timeKey === 'date' || (data.find(row => row[dataKey] != null)?.time || '').length === 10;
  const wide = daily && data.length > 1 && Date.parse(data.at(-1)[timeKey]) - Date.parse(data[0][timeKey]) > 365 * 86400000;
  const numericTime = enhanced && timeDomain?.every(Number.isFinite) && timeDomain[1] > timeDomain[0];
  const chartData = useMemo(() => !numericTime && mode !== 'candle' ? data : data.map(row => ({...row,
    ...(numericTime ? {_timeMs: Date.parse(row[timeKey])} : {}),
    ...(mode === 'candle' ? {ohlcRange: row.low != null && row.high != null ? [row.low, row.high] : null} : {}),
  })), [data, mode, numericTime, timeKey]);
  const volumeChartData = useMemo(() => volumeData == null ? chartData : numericTime
    ? volumeData.map(row => ({...row, _timeMs: Date.parse(row[timeKey])})) : volumeData,
  [volumeData, chartData, numericTime, timeKey]);
  const volumeAggregation = useMemo(() => volumeChartData.reduce((max, row) => row.volume_aggregated
    ? Math.max(max, row.sample_count || 2) : max, 1), [volumeChartData]);
  const xAxis = numericTime ? {dataKey: '_timeMs', type: 'number', scale: 'time', domain: timeDomain, allowDataOverflow: true}
    : {dataKey: timeKey};
  const Chart = mode === 'candle' ? ComposedChart : LineChart;
  const onMove = state => {
    const index = Number(state?.activeTooltipIndex);
    const row = Number.isInteger(index) && index >= 0 ? chartData[index] : null;
    const position = state?.activeCoordinate;
    if (!row || row[dataKey] == null || !position) return;
    nextHover.current = {x: position.x, y: position.y, time: row[timeKey], price: row[dataKey]};
    if (hoverFrame.current) return;
    hoverFrame.current = requestAnimationFrame(() => {
      hoverFrame.current = 0;
      const node = crosshair.current, next = nextHover.current;
      if (!node || !next) return;
      node.style.display = 'block';
      node.children[0].style.left = `${next.x}px`;
      node.children[1].style.top = `${next.y}px`;
      node.children[2].style.left = `${next.x}px`;
      node.children[2].textContent = tickLabel(next.time, daily, wide);
      node.children[3].style.top = `${next.y}px`;
      node.children[3].textContent = `${number(next.price)} ${unit}`;
    });
  };
  const onLeave = () => {if (hoverFrame.current) cancelAnimationFrame(hoverFrame.current); hoverFrame.current = 0; if (crosshair.current) crosshair.current.style.display = 'none';};
  const margin = {top: 16, right: 18, bottom: 4, left: 2};
  return <div className="flex h-full w-full flex-col">
    <div className={`relative min-h-0 w-full ${showVolume ? 'h-[76%]' : 'h-full'}`}><ResponsiveContainer width="100%" height="100%"><Chart data={chartData} margin={margin} syncId={showVolume ? 'market-price-volume' : undefined} onMouseMove={onMove} onMouseLeave={onLeave}>
      <CartesianGrid stroke="#e2e8f0" vertical={enhanced} strokeDasharray="3 5"/>
      <XAxis {...xAxis} hide={showVolume} tick={{fontSize: 11, fill: '#475569'}} minTickGap={44} interval="preserveStartEnd" tickFormatter={value => tickLabel(value, daily, wide)} axisLine={{stroke: '#cbd5e1'}} tickLine={false}/>
      <YAxis domain={['auto', 'auto']} tick={{fontSize: 11, fill: '#475569'}} width={enhanced ? 92 : 82} tickFormatter={number} axisLine={false} tickLine={false} tickCount={6}/>
      <Tooltip cursor={false} content={<DataTooltip daily={daily} dataKey={dataKey} name={label} unit={unit} volumeUnit={volumeUnit} source={source}/>}/>
      {eventTime && <ReferenceLine x={eventTime} stroke="#d97706" strokeDasharray="5 4" label={{value: '이벤트', position: 'top', fill: '#a16207', fontSize: 11}}/>}
      {markers.map(marker => <ReferenceLine key={marker.id} x={marker.time} stroke={marker.color || '#d97706'} strokeDasharray="5 4" label={{value: marker.label, position: 'top', fill: marker.color || '#a16207', fontSize: 11}}/>)}
      {enhanced && lastPrice != null && <ReferenceLine y={lastPrice} stroke="#2563eb" strokeDasharray="4 4" ifOverflow="hidden" label={{value: `마지막 관측 ${number(lastPrice)} ${unit}`, position: 'insideTopRight', fill: '#1d4ed8', fontSize: 10}}/>}
      {mode === 'candle' ? <Bar dataKey="ohlcRange" shape={CandleShape} isAnimationActive={false} maxBarSize={22}/> : <Line type="linear" dataKey={dataKey} stroke={color} strokeWidth={2.2} dot={chartData.filter(row => row[dataKey] != null).length === 1} activeDot={{r: 4}} connectNulls={false} isAnimationActive={false}/>}
    </Chart></ResponsiveContainer><div ref={crosshair} className="pointer-events-none absolute inset-0 z-10 hidden overflow-hidden text-[10px] text-slate-700"><div className="absolute bottom-0 top-0 border-l border-dashed border-slate-400"/><div className="absolute left-0 right-0 border-t border-dashed border-slate-400"/><div className={`absolute bottom-0 -translate-x-1/2 rounded bg-white px-1 shadow ${enhanced ? '' : 'hidden'}`}/><div className={`absolute right-0 -translate-y-1/2 rounded bg-white px-1 shadow ${enhanced ? '' : 'hidden'}`}/></div></div>
    {showVolume && <div className="flex h-[24%] min-h-0 w-full flex-col border-t border-slate-100 pt-1"><p className="shrink-0 px-2 text-[10px] font-semibold text-slate-500">{volumeUnit === 'tick count' ? '가격 갱신 수' : '거래량'} · {volumeUnit}{volumeAggregation > 1 ? ` · 표시용 구간 합산 (최대 ${volumeAggregation}개 관측/막대)` : ` · 원본 관측`}</p><div className="min-h-0 flex-1"><ResponsiveContainer width="100%" height="100%"><BarChart data={volumeChartData} margin={{top: 2, right: 18, bottom: 4, left: 2}} syncId="market-price-volume"><CartesianGrid stroke="#f1f5f9" vertical={enhanced}/><XAxis {...xAxis} tick={{fontSize: 10, fill: '#64748b'}} tickFormatter={value => tickLabel(value, daily, wide)} minTickGap={44} interval="preserveStartEnd" axisLine={{stroke: '#cbd5e1'}} tickLine={false}/><YAxis width={enhanced ? 92 : 82} tick={{fontSize: 10, fill: '#64748b'}} tickFormatter={value => Number(value).toLocaleString('ko-KR', {notation: 'compact', maximumFractionDigits: 1})} axisLine={false} tickLine={false}/><Tooltip cursor={false} content={() => null}/><Bar dataKey="volume" shape={VolumeShape} isAnimationActive={false} maxBarSize={18}/></BarChart></ResponsiveContainer></div></div>}
  </div>;
});
