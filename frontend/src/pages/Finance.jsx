import React, { useState } from 'react'
import MarketDashboardPage from './MarketDashboardPage'
import CompanyExternalAnalysis from './CompanyExternalAnalysis'

export default function Finance() {
  const [market, setMarket] = useState('SP500')
  const [range, setRange] = useState(null)
  const [view, setView] = useState('overview')
  const [detailGroup, setDetailGroup] = useState('fx')
  const tabs = [['overview', '기업 외부환경 종합'], ['details', '상세 환경 분석'], ['markets', '시장 지표 탐색']]
  const navigate = group => { setDetailGroup(group); setView('details') }
  return <div>
    <nav className="flex flex-wrap gap-2 border-b border-slate-200 bg-white px-4 py-3 sm:px-6" aria-label="금융 분석 화면">
      {tabs.map(([key, label]) => <button key={key} type="button" aria-pressed={view === key || (key === 'details' && view !== 'overview' && view !== 'markets')} onClick={() => setView(key)} className={`rounded-lg px-3 py-2 text-sm font-semibold ${view === key || (key === 'details' && view !== 'overview' && view !== 'markets') ? 'bg-blue-50 text-blue-700' : 'text-slate-600 hover:bg-slate-50'}`}>{label}</button>)}
    </nav>
    {view === 'details' && <nav className="flex flex-wrap gap-2 border-b border-slate-100 bg-slate-50 px-4 py-2 sm:px-6" aria-label="상세 환경 분석 영역">{[['fx','외환'],['materials','원자재'],['rates','금리·금융'],['economy','경제·산업'],['trade','수출입·공급망']].map(([key,label])=><button key={key} type="button" aria-pressed={detailGroup===key} onClick={()=>setDetailGroup(key)} className={`rounded-md px-3 py-1.5 text-sm ${detailGroup===key?'bg-white font-semibold text-blue-700 shadow-sm':'text-slate-600 hover:bg-white'}`}>{label}</button>)}</nav>}
    {view === 'markets' ? <MarketDashboardPage market={market} onMarket={setMarket} range={range} onRange={setRange}/> : <CompanyExternalAnalysis activeTab={view === 'overview' ? 'overview' : detailGroup} onNavigate={navigate}/>}
  </div>
}
