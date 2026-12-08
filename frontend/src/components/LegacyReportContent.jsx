import React from 'react'
import { fmtWon } from '../api'
export default function LegacyReportContent({ detail }) { return <>
                <div className="bg-amber-50 border border-amber-200 text-amber-800 text-xs rounded-lg p-3 mb-4">{detail.disclaimer}</div>

                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-5">
                  {[
                    ['매출', fmtWon(detail.content?.kpi_summary?.revenue)],
                    ['영업이익', fmtWon(detail.content?.kpi_summary?.operating_profit)],
                    ['영업이익률', `${detail.content?.kpi_summary?.op_margin ?? '-'}%`],
                    ['매출 YoY', `${detail.content?.kpi_summary?.revenue_yoy ?? '-'}%`],
                  ].map(([l, v]) => (
                    <div key={l} className="bg-slate-50 rounded-lg p-3">
                      <div className="text-[11px] text-slate-500">{l}</div>
                      <div className="text-sm font-bold text-slate-800">{v}</div>
                    </div>
                  ))}
                </div>

                {[
                  ['주요 뉴스', (detail.content?.top_news || []).map((n, i) => (
                    <div key={i} className="text-xs text-slate-600 py-1">· [{n.category}/{n.sentiment}] {n.title}</div>))],
                  ['분석 결과', (detail.content?.analyses || []).map((a, i) => (
                    <div key={i} className="text-xs text-slate-600 py-1">· [{a.type}] {a.title} — {a.summary.slice(0, 80)}…</div>))],
                  ['위험 알림', (detail.content?.alerts || []).length ? detail.content.alerts.map((a, i) => (
                    <div key={i} className="text-xs text-slate-600 py-1">· [{a.severity}] {a.title}</div>)) : <div className="text-xs text-slate-400">없음</div>],
                  ['의사결정 · 후속 조치', (() => {
                    const rows = [
                      ...(detail.content?.decisions || []).map((d, i) => <div key={'d' + i} className="text-xs text-slate-600 py-1">· 결정: {d.title} → {d.status} {d.decision}</div>),
                      ...(detail.content?.followups || []).map((f, i) => <div key={'f' + i} className="text-xs text-slate-600 py-1">· 후속: {f.title} [{f.status}] {f.assignee}</div>),
                    ]
                    return rows.length ? rows : <div className="text-xs text-slate-400">없음</div>
                  })()],
                ].map(([title, nodes]) => (
                  <div key={title} className="mb-4">
                    <div className="text-xs font-semibold text-slate-600 mb-1">■ {title}</div>
                    <div className="bg-slate-50 rounded-lg p-3">{nodes}</div>
                  </div>
                ))}

</> }
