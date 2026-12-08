import React, {useEffect, useState} from 'react';
import './FinanceIndustryTrends.css';
import {api} from '../api';

const base = '/api/news/finance-industry-trends';
const box = 'rounded-xl border border-slate-200 bg-white p-4 sm:p-5';
const field = 'rounded-md border border-slate-300 px-2 py-1 text-sm';
const kst = value => {
  if (!value) return '시간 미확보';
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const parts = new Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'}).formatToParts(date);
  const v = Object.fromEntries(parts.map(p => [p.type, p.value]));
  return `${v.year}-${v.month}-${v.day} ${v.hour}:${v.minute} KST`;
};
const importanceClass = value => /높음|high/i.test(value||'') ? 'importance-high' : /보통|medium/i.test(value||'') ? 'importance-medium' : 'importance-low';
const officialDate = value => {
  if (!value) return '날짜 미확보';
  if (/^\d{4}-\d{2}-\d{2}$/.test(value) || /T00:00(?::00(?:\.0+)?)?(?:$|Z|[+-]00:00$)/.test(value)) return value.slice(0,10);
  return kst(value);
};
const companyName = item => {
  const name=(item?.company_name||'').toUpperCase();
  if(name.includes('NVIDIA')) return '엔비디아';
  if(name.includes('ADVANCED MICRO DEVICES')||name==='AMD INC') return 'AMD';
  return item?.company_name||item?.publisher||'';
};
const officialTitle = item => String(item?.filing_type||'').toUpperCase()==='8-K' ? '미국 수시공시 (8-K)' : item?.title;
const industryLabels = {semiconductor_supply_chain:'반도체 공급망',artificial_intelligence:'인공지능',electronic_components:'전자부품',manufacturing:'제조업',common_economy_policy:'공통 경제·정책',banking:'은행',finance_insurance:'금융·보험',securities:'증권',import_export:'무역',shipping:'해운',chemicals:'화학',industrial_machinery:'산업기계',automotive:'자동차',aviation:'항공',logistics:'물류'};
const officialTypes = {"기업가치제고계획(자율공시)":"기업가치 제고 계획", "임원ㆍ주요주주특정증권등소유상황보고서":"임원·주요주주 증권 소유 보고", "타법인주식및출자증권취득결정":"타법인 주식 취득 결정"};
const officialType = item => String(item?.filing_type||'').toUpperCase()==='8-K'?'미국 수시공시 (8-K)':officialTypes[item?.title]||item?.publication_type||item?.title;
const emphasize = text => String(text||'').split(/(\d[\d,.]*(?:조원|억원|만원|원|%|%p|bp|명|건|개|배|년|월|일|주|대|MW|GWh|TB|GB)?)/g).map((part,i)=>/^\d/.test(part)?<strong key={i}>{part}</strong>:part);

function Section({kind, label}) {
  const [start,setStart]=useState(''), [end,setEnd]=useState(''), [data,setData]=useState(null);
  const [error,setError]=useState(''), [selected,setSelected]=useState(null);
  const [country,setCountry]=useState('전체'), [filter,setFilter]=useState('복수 기사'), [limit,setLimit]=useState(10);
  useEffect(()=>{api(`${base}/latest?section=${kind}`).then(x=>{setStart(x.start||'');setEnd(x.end||'')}).catch(()=>setError('최근 날짜 조회 실패'));},[kind]);
  useEffect(()=>{if(!start||!end)return; const c=new AbortController(); setData(null);setError('');setSelected(null);setLimit(10);
    api(`${base}/${kind}?${new URLSearchParams({start,end})}`,{signal:c.signal}).then(setData).catch(e=>{if(e.name!=='AbortError')setError(e.message)});return()=>c.abort();},[kind,start,end]);
  const items=kind==='news' ? (data?.groups||[]).filter(x=>filter==='전체'||(filter==='단일 기사'?x.article_count===1:x.article_count>1)) : (data?.items||[]).filter(x=>country==='전체'||x.country===country);
  const current=items.find(x=>(x.candidate_group_id||x.document_id)===selected)||items[0];
  return <section className={box}><div className="flex flex-wrap items-center justify-between gap-3"><h2 className="font-display text-lg font-bold">{label}</h2><div className="flex flex-wrap gap-2"><input className={field} type="date" value={start} onChange={e=>setStart(e.target.value)}/><input className={field} type="date" value={end} onChange={e=>setEnd(e.target.value)}/>{kind==='disclosures'&&<select className={field} value={country} onChange={e=>setCountry(e.target.value)}><option>전체</option><option>한국</option><option>미국</option></select>}</div></div>
    {error&&<p className="my-2 text-sm text-red-700">{error}</p>}{!data&&!error&&<p className="my-3 text-sm">조회 중…</p>}
    {data&&<><div className="my-3 flex flex-wrap items-center gap-3 text-sm text-slate-600">{kind==='news'?<><p className="text-xs">수집 뉴스 {Number(data.document_count??0).toLocaleString()}건 기반 · 주요 뉴스 그룹 {(data.groups||[]).filter(g=>g.ai_summary?.summary&&g.ai_summary_status!=='refresh_required').length.toLocaleString()}개 AI 분석 완료</p><select className={field} value={filter} onChange={e=>{setFilter(e.target.value);setLimit(10);setSelected(null)}}><option>복수 기사</option><option>단일 기사</option><option>전체</option></select></>:<span>조회 {items.length}건</span>}</div>
    {kind==='news'&&<p className="mb-2 text-xs text-slate-500">기사 수는 유사 뉴스 그룹의 보도량이며 동일 사건의 전체 언급량이나 중요도가 아닙니다.</p>}
    <div className="industry-split"><div className="max-h-[35rem] space-y-2 overflow-auto">{items.slice(0,limit).map((x,i)=>{const id=x.candidate_group_id||x.document_id, imp=x.analysis?.importance||x.ai_summary?.importance;return <button key={id} onClick={()=>setSelected(id)} className={`block w-full rounded-lg border p-3 text-left ${current===x?'border-blue-400 bg-blue-50':'border-slate-200 hover:bg-slate-50'}`}><div className="text-sm font-semibold">{kind==='news'?`${i+1}. ${x.representative_article?.title||x.ai_summary?.title||'제목 미확보'}`:kind==='disclosures'?officialTitle(x):x.title}</div><div className="mt-1 text-xs text-slate-500">{kind==='news'?`${x.article_count}건`:`${kind==='disclosures'?companyName(x):x.publisher||''} · ${officialDate(x.published_at)} · ${kind==='disclosures'?officialType(x):officialTypes[x.publication_type]||x.publication_type||''}`}</div><div className="mt-1 flex flex-wrap items-center gap-2 text-xs"><span className={importanceClass(imp)}>{imp||'미분석'}</span>{kind!=='news'&&<span>{x.related_news?.related_article_count??0}건 관련 기사</span>}</div>{kind==='news'&&<div className="mt-2 h-1.5 rounded bg-slate-100"><div className="h-full rounded bg-blue-500" style={{width:`${100*x.article_count/(items[0]?.article_count||1)}%`}}/></div>}</button>})}{limit<items.length&&<button className="rounded border px-3 py-2 text-sm" onClick={()=>setLimit(limit+10)}>더 보기</button>}{!items.length&&<p>데이터 없음</p>}</div>
    <div className="rounded-lg border border-slate-200 p-4">{current ? kind==='news'?<NewsDetail item={current}/>:<OfficialDetail item={current} kind={kind}/>:<p>자료를 선택하세요.</p>}</div></div></>}
  </section>;
}
function NewsDetail({item}) {
  const summary=item.ai_summary, reps=summary?.representative_articles?.length?summary.representative_articles:(item.representative_article?[item.representative_article]:[]);
  const representativeIds=new Set(reps.map(a=>a.document_id||a.source_id));
  return <>
    <h3 className="font-bold">{summary?.title||item.representative_article?.title||'제목 미확보'}</h3>
    <div className="my-2 flex flex-wrap items-center gap-2 text-sm"><span>유사 기사 {item.article_count??0}건</span><span className={importanceClass(summary?.importance)}>중요도: {summary?.importance||'미분석'}</span></div>
    <IndustryLine item={item}/>
    <h4 className="mt-4 font-semibold">AI 핵심 요약</h4><p className="text-sm leading-6">{emphasize(summary?.summary||'AI 분석 미완료')}</p>
    {summary?.key_facts?.length>0&&<><h4 className="mt-3 font-semibold">주요 사실</h4><ul className="mt-2 list-disc space-y-2 pl-5 text-sm leading-6">{summary.key_facts.map((fact,i)=><li key={i}>{emphasize(fact)}</li>)}</ul></>}
    <ExternalEnvironmentDetail item={item}/>
    <h4 className="mt-4 font-semibold">중요도 판단 근거</h4><p className="text-sm text-slate-600">{summary?.importance_reason||'AI 분석 미완료'}</p>
    {reps.length>0&&<details className="mt-4"><summary className="cursor-pointer font-semibold">AI 분석 근거 기사 {reps.length}건</summary><div className="mt-2 max-h-72 overflow-auto">{reps.map((article,i)=><ArticleItem key={article.document_id||article.source_id||article.url||i} article={article}/>)}</div></details>}
    <details className="mt-4"><summary className="cursor-pointer font-semibold">전체 구성 기사 {item.article_count??item.articles?.length??0}건</summary><div className="mt-2 max-h-96 overflow-auto">{(item.articles||[]).map((article,i)=><ArticleItem key={article.document_id||article.article_id||article.url||i} article={article} representative={representativeIds.has(article.document_id||article.source_id)}/>)}</div></details>
  </>;
}
function OfficialDetail({item,kind}) {
  const analysis=item.analysis, related=item.related_news||{}, articles=related.articles||[];
  const sourceMissing=item.analysis_status==='original_unavailable'||String(item.document_id||'').startsWith('sec_edgar:');
  const noArticles=(related.related_article_count??articles.length)===0;
  const status=sourceMissing?'공식 원문 부족으로 검색 불가':related.search_status==='completed'&&noArticles?'검색 기간 내 관련 기사 없음':related.search_status==='completed'?'관련 기사 검색 완료':related.search_status==='no_matches'?'검색 기간 내 관련 기사 없음':related.search_status==='insufficient_source'?'공식 원문 부족으로 검색 불가':related.search_status==='embedding_unavailable'?'미검색':'미검색';
  const displayName=kind==='disclosures'?companyName(item):item.publisher;
  return <>
    <h3 className="font-bold">{kind==='disclosures'?officialTitle(item):item.title}</h3>
    <p className="text-sm text-slate-600">{displayName} · {officialDate(item.published_at)} · {kind==='policy'?officialType(item):item.country||officialType(item)}</p>
    {sourceMissing&&<p className="mt-2 rounded-md bg-amber-50 px-3 py-2 text-sm font-semibold text-amber-800">원문 미확보 · AI 분석 미완료</p>}
    <p className={`mt-2 font-semibold ${importanceClass(analysis?.importance)}`}>중요도: {analysis?.importance||'AI 분석 미완료'}</p>
    <IndustryLine item={item}/>
    <h4 className="mt-4 font-semibold">AI 핵심 요약</h4><p className="text-sm leading-6">{emphasize(analysis?.summary||'AI 분석 미완료')}</p>
    {analysis?.key_facts?.length>0&&<><h4 className="mt-3 font-semibold">주요 사실</h4><ul className="mt-2 list-disc space-y-2 pl-5 text-sm leading-6">{analysis.key_facts.map((fact,i)=><li key={i}>{emphasize(fact)}</li>)}</ul></>}
    <ExternalEnvironmentDetail item={item}/>
    <h4 className="mt-3 font-semibold">중요도 판단 근거</h4><p className="text-sm text-slate-600">{analysis?.importance_reason||'중요도 판단 근거 없음'}</p>
    <details className="mt-4"><summary className="cursor-pointer font-semibold">관련 기사 {related.related_article_count??articles.length}건 · {status}</summary><div className="mt-2 max-h-96 overflow-auto">{articles.map((article,i)=><ArticleItem key={article.article_id||article.url||i} article={article}/>)}</div></details>
    {kind==='disclosures'?<section className="mt-4 border-t pt-3"><h4 className="font-semibold">공시 원문 및 출처</h4>{item.url&&<a className="mt-1 block text-sm text-blue-700" href={item.url} target="_blank" rel="noreferrer">공식 원문 열기</a>}<p className="mt-1 text-xs text-slate-600">{sourceMissing?'원문 미확보 · 분석 미완료':analysis?.summary?'원문 확보 · AI 분석 완료':'원문 상태 미확인 · AI 분석 미완료'}</p></section>:<details className="mt-3"><summary className="cursor-pointer font-semibold">공식 발표 원문 및 출처</summary><p className="mt-2 whitespace-pre-wrap text-sm">{item.summary||'원문 발췌를 확보하지 못했습니다.'}</p>{item.url&&<a className="text-sm text-blue-700" href={item.url} target="_blank" rel="noreferrer">출처 원문 열기</a>}</details>}
  </>;
}
function IndustryLine({item}) {
  const ids=item.external_environment_analysis?.analysis?.industry_ids||[];
  return ids.length?<p className="mt-2 text-sm text-slate-600"><b>관련 산업</b> · {ids.map(id=>industryLabels[id]||id.replaceAll('_',' ')).join(', ')}</p>:null;
}
function ArticleItem({article,representative=false}) {
  return <p className="my-2 text-sm leading-5">{article.url?<a className="text-blue-700 hover:underline" href={article.url} target="_blank" rel="noreferrer">{article.title||'제목 미확보'}</a>:(article.title||'제목 미확보')} · {article.publisher||article.source||'언론사 미확보'} · {kst(article.published_at)} {representative&&<b className="ml-1 text-blue-700">대표</b>}</p>;
}
function ExternalEnvironmentDetail({item}) {
  const external=item.external_environment_analysis;
  if(!external)return null;
  if(external.status!=='completed')return <div className="external-env mt-5"><h4 className="font-semibold">외부환경 분석</h4><p className="mt-1 text-sm text-slate-600">{external.reason||'분석 미완료'}</p></div>;
  const analysis=external.analysis||{}, impacts=analysis.expected_impacts||[];
  const programs=external.program_implementation_periods||analysis.program_implementation_periods||[];
  return <section className="external-env mt-5"><h4 className="font-semibold">외부환경 분석</h4>
    {!!programs.length&&<div className="mt-2 rounded-md bg-white p-3 text-sm"><b>정책·사업 시행 기간</b><ul className="mt-1 list-disc space-y-1 pl-5">{programs.map((period,i)=><li key={i}>{period.period} · {period.label}</li>)}</ul></div>}
    {!!impacts.length&&impacts.map((impact,i)=><div className={`mt-3 rounded-md border p-3 ${impact.classification==='risk'?'border-red-200 bg-red-50':'border-emerald-200 bg-emerald-50'}`} key={i}><p className="text-sm font-bold">잠재 {impact.classification==='risk'?'위험':'기회'}</p><p className="mt-2 text-xs font-semibold text-slate-600">영향 경로</p><p className="mt-1 text-sm leading-6">{(impact.pathway||[]).join(' → ')||impact.rationale}</p>{!!impact.industry_impacts?.length&&<p className="mt-2 text-xs text-slate-600">영향 산업 · {impact.industry_impacts.map(x=>`${industryLabels[x.industry_id]||x.industry_id.replaceAll('_',' ')} (${x.relationship==='direct'?'직접':'간접'})`).join(', ')}</p>}<p className="mt-2 text-xs font-semibold text-slate-600">예상 영향 기간 · {impact.expected_impact_horizon_status==='evidence_supported'?impact.expected_impact_horizon:'미확인'}</p></div>)}
    {!!analysis.unresolved_fields?.length&&<div className="mt-3 rounded-md border border-amber-200 bg-amber-50 p-3 text-sm"><b>미확인 사항</b><ul className="mt-1 list-disc space-y-1 pl-5">{analysis.unresolved_fields.map((field,i)=><li key={i}>{field}</li>)}</ul></div>}
  </section>;
}
export default function IndustryTrends(){return <div className="space-y-4"><Section kind="disclosures" label="기업 공시 동향"/><Section kind="policy" label="경제·정책 동향"/><Section kind="news" label="뉴스·산업 동향"/></div>}
