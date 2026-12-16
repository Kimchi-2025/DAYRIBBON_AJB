"""CEO 월간 경영 보고서(프레임 v2) — 저장된 AI 경영 분석의 불변 Context를 편집 AI가 고정 A~I 프레임으로 편집한다.

- 신규 생성 시 편집 AI를 호출한다(검증 실패 시 수정 호출 1회 허용). 조회·PDF 출력은 AI를 호출하지 않는다.
- 그래프는 분석 당시 table/chart registry에서 결정론적으로 그리는 visual registry만 참조한다.
- Python이 registry 참조·고정 섹션·필수 그래프·원본 등급/우선순위·수치 출처를 검증한다.
"""
import hashlib
import json
import re
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from ..config import DATA_DIR
from . import llm_provider

FRAME_VERSION = "ceo-frame-2.0"
SCHEMA_VERSION = "2.0"
PROMPT_VERSION = "ceo-2.2"
MODEL = "gpt-6.2-sol"
EFFORT = "medium"
MAX_TOKENS = 16000
TIMEOUT = 480
MAX_REPAIRS = 1
PROMPT_PATH = Path(__file__).with_name("ceo_report_system.md")
ARCHIVE_DIR = DATA_DIR / "report_editor_responses"

# 고정 섹션(B~G). A·H·I는 executive_summary·strategy_action_plan·evidence_and_limits가 담당한다.
SECTIONS = [("financial", "B", "재무 및 수익성"), ("sales", "C", "영업 및 고객"), ("supply", "D", "구매 및 재고"),
            ("production", "E", "생산 및 품질"), ("cash", "F", "현금흐름 및 유동성"), ("external", "G", "외부 시장환경")]


# ───────────────────────── 출력 스키마 ─────────────────────────
class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Exhibit(StrictModel):
    exhibit_type: Literal["visual", "chart", "table"]
    data_ref: str
    title: str
    commentary: str
    selection_reason: str
    evidence_ids: list[str]


class Section(StrictModel):
    section_id: str
    title: str
    headline: str
    short_commentary: str
    key_points: list[str]
    exhibits: list[Exhibit]


class ReportIssue(StrictModel):
    issue_id: str
    title: str
    problem: str
    scale: str
    timing: str
    impact: str
    response: str
    visual_refs: list[str]
    evidence_ids: list[str]


class Opportunity(StrictModel):
    title: str
    basis: str
    conditions: str
    evidence_ids: list[str]


class CeoDecision(StrictModel):
    decision: str
    timing: str
    rationale: str
    strategy_ids: list[str]
    issue_ids: list[str]


class ExecutiveSummary(StrictModel):
    headline: str
    overall_judgment: str
    key_messages: list[str]
    selected_kpi_refs: list[str]
    priority_issue_ids: list[str]
    key_issues: list[ReportIssue]
    key_risks: list[str]
    growth_opportunities: list[Opportunity]
    ceo_decisions: list[CeoDecision]
    summary_visual_refs: list[str]
    evidence_ids: list[str]


class StrategyAction(StrictModel):
    strategy_id: str
    issue_ids: list[str]
    priority: str
    problem: str
    actions: list[str]
    department: str
    timing: str
    ceo_approval: str
    preconditions: list[str]
    effects: list[str]
    constraints: list[str]
    metrics: list[str]


class AlternativeComparison(StrictModel):
    decision: str
    alternatives: list[str]
    comparison: list[str]
    recommendation: str
    conditions: list[str]
    evidence_ids: list[str]


class EvidenceLimits(StrictModel):
    key_evidence: list[str]
    limitations: list[str]
    additional_data: list[str]
    inconsistencies: list[str]


class CeoReportResult(StrictModel):
    report_title: str
    report_subtitle: str
    executive_summary: ExecutiveSummary
    sections: list[Section]
    strategy_action_plan: list[StrategyAction]
    alternative_comparisons: list[AlternativeComparison]
    evidence_and_limits: EvidenceLimits


# ───────────────────────── visual registry ─────────────────────────
def _won(v):
    return "미확보" if v is None else f"{round(float(v)):,}원"


def _eok(v):
    return "미확보" if v is None else f"{float(v) / 1e8:,.2f}억원"


def _num(v, d=2):
    return "미확보" if v is None else f"{float(v):,.{d}f}"


def _tables(context):
    return {t.get("name"): t.get("data") for t in context.get("table_registry") or [] if t.get("name")}


def _cash_series(context, scenario):
    ids = {c["id"] for c in context.get("chart_registry") or []}
    for suffix in ("daily", "weekly"):
        cid = f"chart:cash_flow:cash_flow.{scenario}.{suffix}"
        if cid in ids:
            return cid
    return None


def _shortage_materials(t):
    inv = t.get("inventory") if isinstance(t.get("inventory"), list) else []
    return [m for m in inv if any(float((s or {}).get("maximum_shortage_qty") or 0) > 0
                                  for s in (m.get("scenarios") or {}).values())]


def _facts_financial(t):
    f = t.get("financial") or {}
    trend = f.get("trend") or []
    if not trend:
        return ""
    last, prev = trend[-1], (trend[-2] if len(trend) > 1 else {})
    m, pm = last.get("operating_margin_percent"), prev.get("operating_margin_percent")
    return (f"{last.get('month')} 매출 {_won(last.get('revenue'))}({_eok(last.get('revenue'))}), 영업이익 {_won(last.get('operating_profit'))}"
            f"({_eok(last.get('operating_profit'))}), 영업이익률 {_num(m)}%; 전월 {prev.get('month')} 영업이익률 {_num(pm)}%"
            f"(변화 {_num(None if m is None or pm is None else m - pm)}%p); 매출 전월 대비 {_num(f.get('revenue_mom_percent'))}%, "
            f"전년 동월 대비 {_num(f.get('revenue_yoy_percent'))}%; 12개월 매출 범위 {_eok((f.get('trend_position') or {}).get('revenue_min'))}~"
            f"{_eok((f.get('trend_position') or {}).get('revenue_max'))}")


def _facts_bridge(t):
    b = (t.get("financial") or {}).get("operating_profit_change_bridge") or {}
    if not b.get("contributions"):
        return ""
    names = {"revenue": "매출 변화", "materials": "재료비", "labor": "인건비", "other_cost": "기타비용", "other": "기타비용"}
    order = ["revenue", "materials", "labor", "other_cost", "other"]
    items = sorted(((k, v) for k, v in b["contributions"].items() if v is not None), key=lambda kv: order.index(kv[0]) if kv[0] in order else 99)
    parts = ", ".join(f"{names.get(k, k)} {float(v):+,.0f}원({float(v) / 1e8:+.2f}억원)" for k, v in items)
    return (f"{b.get('previous_month')} 영업이익 {_won(b.get('previous_operating_profit'))}({_eok(b.get('previous_operating_profit'))}) → {parts} → "
            f"{b.get('current_month')} 영업이익 {_won(b.get('current_operating_profit'))}({_eok(b.get('current_operating_profit'))}); "
            f"변화 {float(b.get('operating_profit_change') or 0):+,.0f}원; 회계상 증감 기여도(인과 귀속 아님); 합계 일치 {b.get('reconciles')}")


def _facts_cash(t):
    cf = t.get("cash_flow") or {}
    out = []
    for key, name in (("base", "기본 전망"), ("confirmed", "확정 거래"), ("investment", "투자 포함")):
        s = cf.get(key) or {}
        if not s:
            continue
        low = s.get("minimum_balance")
        to_zero = max(0.0, -float(low)) if low is not None else None
        out.append(f"{name}: 13주 최저 {_won(low)}({_eok(low)}, {s.get('minimum_date')}), 최초 현금 부족 {s.get('first_cash_shortage') or '없음'}, "
                   f"최소 운영자금 최초 미달 {s.get('first_below_minimum') or '없음'}, 최소 운영자금 확보 추가 필요 유동성 "
                   f"{_won(s.get('additional_liquidity_required'))}({_eok(s.get('additional_liquidity_required'))}), "
                   f"현금 0원 회복 필요액 {_won(to_zero)}({_eok(to_zero)}), 주간 말 잔액 기준")
    return "; ".join(out)


def _facts_shortage(t):
    rows = []
    for m in _shortage_materials(t):
        sc = m.get("scenarios") or {}
        c, p = sc.get("confirmed") or {}, sc.get("all_planned") or {}
        fc, fp = c.get("first_shortage") or {}, p.get("first_shortage") or {}
        rows.append(f"{m.get('material_name')}({m.get('unit')}): 가용 {m.get('available_qty')}, 안전재고 {m.get('safety_stock_qty')}, "
                    f"확정 최초 부족 {fc.get('date') or '없음'} {fc.get('shortage_qty') or ''}, 확정 최대 부족 {c.get('maximum_shortage_qty')}, "
                    f"계획 포함 최초 부족 {fp.get('date') or '없음'}, 계획 포함 최대 부족 {p.get('maximum_shortage_qty')}, "
                    f"정상 발주 필요일 {(c.get('procurement_timing') or p.get('procurement_timing') or {}).get('normal_order_needed_by')}")
    return "; ".join(rows)


def _facts_production(t):
    rows = (t.get("production") or {}).get("monthly") or []
    return "; ".join(f"{r.get('month')} 계획 {r.get('planned_qty')} 실적 {r.get('produced_qty')} 달성률 {_num(r.get('attainment_percent'))}% "
                     f"수율 {_num(r.get('yield_percent'))}%" for r in rows[-3:])


def _facts_receivables(t):
    r = (t.get("liquidity") or {}).get("receivables") or {}
    aging = "; ".join(f"{a.get('bucket')} {a.get('currency')} {float(a.get('amount') or 0):,.0f}" for a in r.get("aging") or [])
    conc = "; ".join(f"{c.get('counterparty_name')} {c.get('currency')} {_num(c.get('share_percent'))}%"
                     for c in (r.get("counterparty_concentration") or [])[:3])
    return f"연령: {aging}; 잔액 집중도: {conc}"


def _facts_fx(t):
    f = t.get("foreign_exposure") or {}
    rows = [s for s in f.get("settlements") or [] if s.get("settlement_date")]
    return "; ".join(f"{s.get('settlement_date')} {s.get('side')} {s.get('currency')} {float(s.get('amount') or 0):,.0f}"
                     f"(13주 내 {s.get('within_13_weeks')})" for s in rows) + f"; 원화 환산 적용 {f.get('exchange_rate_applied')}"


def _facts_punctuality(t):
    s = t.get("sales") or {}
    rows = s.get("delivery_monthly_punctuality") or []
    total = s.get("delivery_on_time") or {}
    return "; ".join(f"{r.get('month')} {_num(r.get('percent'), 1)}% ({r.get('on_time')}/{r.get('count')}건)" for r in rows) + \
        f"; 기간 누적 {_num(total.get('percent'), 1)}% ({total.get('on_time')}/{total.get('count')}건)"


def _facts_orders(t):
    s = t.get("sales") or {}
    o = "; ".join(f"{r.get('month')} {r.get('currency')} {float(r.get('amount') or 0):,.0f}" for r in (s.get("monthly_confirmed") or [])[-4:])
    return f"확정 수주 {o}"


# id, section, mandatory, evidence, title, data refs, 사용 가능 판정, 핵심 수치 요약
VISUALS = [
    ("visual:financial_trend", "financial", True, "financial", "최근 12개월 매출·영업이익", ["chart:financial:financial.trend"],
     lambda t, c: bool((t.get("financial") or {}).get("trend")), _facts_financial),
    ("visual:operating_margin", "financial", True, "financial", "영업이익률 추이(목표 기준선)", ["chart:financial:financial.trend"],
     lambda t, c: len((t.get("financial") or {}).get("trend") or []) > 1, _facts_financial),
    ("visual:cost_mix", "financial", True, "financial", "비용 구성", ["table:financial#costs"],
     lambda t, c: bool((t.get("financial") or {}).get("costs")),
     lambda t: ", ".join(f"{k} {_won(v)}" for k, v in ((t.get("financial") or {}).get("costs") or {}).items())),
    ("visual:profit_bridge", "financial", False, "financial", "전월 대비 영업이익 변화 기여도", ["table:financial#operating_profit_change_bridge"],
     lambda t, c: bool(((t.get("financial") or {}).get("operating_profit_change_bridge") or {}).get("contributions"))
     and ((t.get("financial") or {}).get("operating_profit_change_bridge") or {}).get("reconciles") is not False, _facts_bridge),
    ("visual:orders_delivery", "sales", True, "sales", "월별 확정 수주 및 납품 실적",
     ["chart:sales:sales.monthly_confirmed", "chart:sales:sales.delivery_monthly"],
     lambda t, c: bool((t.get("sales") or {}).get("monthly_confirmed")), _facts_orders),
    ("visual:customer_concentration", "sales", False, "financial", "거래처 집중도(매출 비중·채권 잔액 비중)",
     ["table:financial#customers", "table:liquidity#receivables.counterparty_concentration"],
     lambda t, c: bool((t.get("financial") or {}).get("customers")
                       or ((t.get("liquidity") or {}).get("receivables") or {}).get("counterparty_concentration")),
     lambda t: "매출 비중: " + "; ".join(f"{x.get('name')} {_num(x.get('concentration_percent'))}%" for x in ((t.get("financial") or {}).get("customers") or [])[:3]) + " / " + _facts_receivables(t)),
    ("visual:product_profitability", "sales", False, "financial", "제품별 수익성", ["table:financial#products"],
     lambda t, c: bool((t.get("financial") or {}).get("products")),
     lambda t: "; ".join(f"{p.get('name')} 수익률 {_num(p.get('margin_percent'))}% 매출 {_won(p.get('revenue'))}" for p in (t.get("financial") or {}).get("products") or [])),
    ("visual:delivery_punctuality", "sales", False, "sales", "월별 납기 준수율", ["chart:sales:sales.delivery_monthly_punctuality"],
     lambda t, c: bool((t.get("sales") or {}).get("delivery_monthly_punctuality")), _facts_punctuality),
    ("visual:inventory_trajectory", "supply", False, "inventory", "원자재 미래 재고 전망", ["table:inventory#scenarios.trajectory"],
     lambda t, c: any((s or {}).get("trajectory") for m in (t.get("inventory") if isinstance(t.get("inventory"), list) else [])
                      for s in (m.get("scenarios") or {}).values()), _facts_shortage),
    ("visual:material_shortage", "supply", False, "inventory", "원자재 부족량 비교(확정·계획 포함)", ["table:inventory#scenarios"],
     lambda t, c: bool(_shortage_materials(t)), _facts_shortage),
    ("visual:production_plan", "production", True, "production", "생산계획 대비 실적", ["chart:production:production.monthly"],
     lambda t, c: bool((t.get("production") or {}).get("monthly")), _facts_production),
    ("visual:product_attainment", "production", False, "production", "제품별 생산계획 달성률", ["table:production#products"],
     lambda t, c: bool((t.get("production") or {}).get("products")),
     lambda t: "; ".join(f"{p.get('product_name')} {_num(p.get('attainment_percent'))}%" for p in (t.get("production") or {}).get("products") or [])),
    ("visual:yield_trend", "production", False, "production", "수율 추이(목표 기준선)", ["chart:production:production.monthly"],
     lambda t, c: len((t.get("production") or {}).get("monthly") or []) > 1, _facts_production),
    ("visual:cash_forecast", "cash", True, "cash_flow", "13주 현금흐름 전망(시나리오)", ["table:cash_flow", "chart:cash_flow:cash_flow.base.weekly"],
     lambda t, c: bool(t.get("cash_flow")) and bool(_cash_series(c, "base") or _cash_series(c, "confirmed")), _facts_cash),
    ("visual:cash_flows", "cash", False, "cash_flow", "주간 현금 유입·유출", ["chart:cash_flow:cash_flow.base.weekly_flows"],
     lambda t, c: any(x["id"] == "chart:cash_flow:cash_flow.base.weekly_flows" for x in c.get("chart_registry") or []),
     lambda t: "기본 전망 주간 유입·유출·순현금흐름"),
    ("visual:receivables_aging", "cash", False, "liquidity", "매출채권 연령 및 연체 현황",
     ["table:liquidity#receivables.aging", "table:liquidity#receivables.overdue_items"],
     lambda t, c: bool(((t.get("liquidity") or {}).get("receivables") or {}).get("aging")), _facts_receivables),
    ("visual:fx_schedule", "cash", False, "foreign_exposure", "외화 수취·지급 일정", ["table:foreign_exposure#settlements"],
     lambda t, c: any(s.get("settlement_date") for s in (t.get("foreign_exposure") or {}).get("settlements") or []), _facts_fx),
    ("visual:external_indicators", "external", False, "external_environment", "외부 시장 지표(관측값)", ["table:external_environment#indicators"],
     lambda t, c: bool((t.get("external_environment") or {}).get("indicators")),
     lambda t: "; ".join(f"{i.get('name')} {i.get('value')} {i.get('unit')} (관측 {i.get('observation_date')}, 직전 대비 {_num(i.get('change_percent'))}%, {i.get('status')})"
                         for i in (t.get("external_environment") or {}).get("indicators") or [])),
]
MANDATORY = [v[0] for v in VISUALS if v[2]]


def build_visual_registry(context: dict) -> list[dict]:
    """분석 당시 registry로 그릴 수 있는 보고서 그래프 목록 — AI 선택 대상이자 화면 렌더링 계약."""
    t = _tables(context)
    evidence = {e.get("name"): e.get("id") for e in context.get("evidence_registry") or []}
    out = []
    for vid, section, mandatory, ev, title, refs, ok, facts in VISUALS:
        try:
            available = bool(ok(t, context))
        except Exception:
            available = False
        out.append({"id": vid, "section": section, "mandatory": mandatory, "title": title, "available": available,
                    "evidence_id": evidence.get(ev), "data_refs": refs, "facts": facts(t) if available else ""})
    return out


# ───────────────────────── 고정 프레임 메타 ─────────────────────────
def frame_meta(context: dict) -> dict:
    period = context["report_period"]
    year, month = int(period[:4]), int(period[5:7])
    as_of = str(context.get("analysis_as_of") or "")
    cur = int(as_of[5:7]) if len(as_of) >= 7 else None
    company = (context.get("company") or {}).get("name") or "기업"
    subtitle = (f"{month}월 확정 실적 및 {cur}월 경영 현황·향후 전망" if cur and as_of[:7] != period
                else f"{month}월 확정 실적 및 향후 전망")
    return {"report_title": f"{company} {year}년 {month}월 월간 경영 보고서", "report_subtitle": subtitle,
            "sections": [{"section_id": s, "letter": letter, "title": title} for s, letter, title in SECTIONS]}


def _domain_finding(analysis, section):
    keys = {"financial": ("재무", "수익"), "sales": ("영업", "고객", "수주"), "supply": ("구매", "재고", "공급", "자재"),
            "production": ("생산", "품질", "설비"), "cash": ("현금", "유동", "자금"), "external": ("외부", "시장", "통상")}[section]
    for d in analysis.get("domain_diagnostics") or []:
        if any(k in str(d.get("domain") or "") for k in keys):
            return str(d.get("finding") or ""), list(d.get("evidence_ids") or [])
    return "", []


def _first_sentence(text, limit=120):
    text = (text or "").strip()
    for mark in ("다. ", ". "):
        i = text.find(mark)
        if 0 < i < limit:
            return text[:i + 1]
    return text[:limit]


def _strs(v):
    return [x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in (v if isinstance(v, list) else [v] if v else [])]


def build_ceo_draft(context: dict, visuals: list[dict]) -> dict:
    """AI 편집의 출발점 — 저장된 분석을 고정 프레임에 배치한 결정론적 초안(새 수치 없음)."""
    analysis = context["analysis_result"]["analysis"]
    meta = frame_meta(context)
    ex = analysis.get("executive_summary") or {}
    issues = {i.get("issue_id"): i for i in analysis.get("key_issues") or []}
    priority = [i for i in ex.get("priority_issue_ids") or [] if i in issues] or list(issues)[:4]
    outlook = analysis.get("outlook") or []
    opps = [o for o in outlook if not re.search(r"risk|threat|위험", str(o.get("type") or ""), re.I)]
    available = {v["id"]: v for v in visuals if v["available"]}
    sections = []
    for sid, _letter, title in SECTIONS:
        finding, ev = _domain_finding(analysis, sid)
        exhibits = [{"exhibit_type": "visual", "data_ref": v["id"], "title": v["title"], "commentary": "",
                     "selection_reason": "", "evidence_ids": [v["evidence_id"]] if v["evidence_id"] else []}
                    for v in visuals if v["section"] == sid and v["mandatory"] and v["id"] in available]
        sections.append({"section_id": sid, "title": title, "headline": _first_sentence(finding) or title,
                         "short_commentary": finding, "key_points": [], "exhibits": exhibits})
    draft = {
        "report_title": meta["report_title"], "report_subtitle": meta["report_subtitle"],
        "executive_summary": {
            "headline": _first_sentence(ex.get("current_situation")), "overall_judgment": ex.get("current_situation") or "",
            "key_messages": [], "selected_kpi_refs": [k["id"] for k in (context.get("kpi_registry") or {}).get("items") or []],
            "priority_issue_ids": priority,
            "key_issues": [{"issue_id": i, "title": issues[i].get("title") or "", "problem": _first_sentence(" ".join(_strs(issues[i].get("facts")))),
                            "scale": "", "timing": issues[i].get("response_timing") or "", "impact": issues[i].get("expected_impact") or "",
                            "response": issues[i].get("recommended_action") or "", "visual_refs": [],
                            "evidence_ids": list(issues[i].get("evidence_ids") or [])} for i in priority],
            "key_risks": [], "growth_opportunities": [{"title": o.get("title") or "", "basis": o.get("relevance") or "",
                                                       "conditions": o.get("conditions_and_uncertainty") or "",
                                                       "evidence_ids": list(o.get("evidence_ids") or [])} for o in opps[:3]],
            "ceo_decisions": [{"decision": d, "timing": "", "rationale": "", "strategy_ids": [], "issue_ids": []} for d in _strs(ex.get("decisions_for_ceo"))],
            "summary_visual_refs": [], "evidence_ids": list(ex.get("evidence_ids") or [])},
        "sections": sections,
        "strategy_action_plan": [{"strategy_id": s.get("strategy_id"), "issue_ids": list(s.get("issue_ids") or []),
                                  "priority": str(s.get("priority") or ""), "problem": s.get("problem") or "",
                                  "actions": _strs(s.get("actions")), "department": s.get("department") or "",
                                  "timing": s.get("timing") or "", "ceo_approval": s.get("ceo_decision") or "",
                                  "preconditions": [], "effects": _strs(s.get("effects")),
                                  "constraints": _strs(s.get("costs_constraints")), "metrics": _strs(s.get("metrics"))}
                                 for s in analysis.get("strategies") or []],
        "alternative_comparisons": [{"decision": a.get("decision") or "", "alternatives": _strs(a.get("alternatives")),
                                     "comparison": _strs(a.get("comparison")), "recommendation": a.get("recommendation") or "",
                                     "conditions": _strs(a.get("conditions")), "evidence_ids": _strs(a.get("evidence_ids"))}
                                    for a in analysis.get("strategy_alternatives") or []],
        "evidence_and_limits": {"key_evidence": _strs((analysis.get("evidence_and_limits") or {}).get("key_evidence")),
                                "limitations": _strs((analysis.get("evidence_and_limits") or {}).get("limitations")),
                                "additional_data": _strs((analysis.get("evidence_and_limits") or {}).get("additional_data")),
                                "inconsistencies": []},
    }
    return validate_ceo_report(draft, context, visuals)


# ───────────────────────── 검증 ─────────────────────────
def validate_ceo_report(payload: dict, context: dict, visuals: list[dict]) -> dict:
    result = CeoReportResult.model_validate(payload).model_dump()
    evidence = {x["id"] for x in context.get("evidence_registry") or []}
    kpis = {x["id"] for x in (context.get("kpi_registry") or {}).get("items") or []}
    charts = {x["id"] for x in context.get("chart_registry") or []}
    tables = {x["id"] for x in context.get("table_registry") or []}
    vis = {v["id"] for v in visuals if v["available"]}
    analysis = context["analysis_result"]["analysis"]
    issues = {x.get("issue_id") for x in analysis.get("key_issues") or []}
    strategies = {x.get("strategy_id") for x in analysis.get("strategies") or []}

    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k == "evidence_ids" and any(i not in evidence for i in x):
                    raise ValueError(f"invalid evidence id: {[i for i in x if i not in evidence][:3]}")
                if k == "data_ref":
                    allowed = vis if v.get("exhibit_type") == "visual" else charts if v.get("exhibit_type") == "chart" else tables
                    if x not in allowed:
                        raise ValueError(f"invalid exhibit reference: {x}")
                if k in {"visual_refs", "summary_visual_refs"} and any(i not in vis for i in x):
                    raise ValueError(f"invalid visual reference: {x}")
                if k == "strategy_id" and x not in strategies:
                    raise ValueError(f"invalid strategy id: {x}")
                if k == "strategy_ids" and any(i not in strategies for i in x):
                    raise ValueError(f"invalid strategy id: {x}")
                if k in {"issue_ids", "priority_issue_ids"} and any(i not in issues for i in x):
                    raise ValueError(f"invalid issue id: {x}")
                if k == "issue_id" and x not in issues:
                    raise ValueError(f"invalid issue id: {x}")
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(result)
    if any(r not in kpis for r in result["executive_summary"]["selected_kpi_refs"]):
        raise ValueError("invalid KPI reference")
    ids = [s["section_id"] for s in result["sections"]]
    if ids != [s for s, _l, _t in SECTIONS]:
        raise ValueError(f"fixed section order violated: {ids}")
    return result


_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}|\d{4}-\d{2}|\d{2}-\d{2}(?=[^\d]|$)|\d{4}년|\d{1,2}월(?:\s*\d{1,2}일)?|\d{1,2}일|\d{1,2}~\d{1,2}월|"
                      r"\d+(?:\.\d+)?%p?\s*~|\b[A-Z]{1,3}-?\d+\b|v\d+(?:\.\d+)*", re.I)
_NUM_RE = re.compile(r"(?<![A-Za-z\d.])[-+−]?\d[\d,]*(?:\.\d+)?")


def _numbers_in(value, out):
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, (int, float)):
        out.add(float(value))
    elif isinstance(value, str):
        for tok in _NUM_RE.findall(_DATE_RE.sub(" ", value)):
            try:
                out.add(float(tok.replace(",", "").replace("−", "-")))
            except ValueError:
                pass
    elif isinstance(value, dict):
        for x in value.values():
            _numbers_in(x, out)
    elif isinstance(value, list):
        for x in value:
            _numbers_in(x, out)


def _allowed_numbers(context, visuals):
    raw = set()
    _numbers_in(context["analysis_result"]["analysis"], raw)
    _numbers_in([t.get("data") for t in context.get("table_registry") or []], raw)
    _numbers_in([v.get("facts") for v in visuals], raw)
    _numbers_in((context.get("kpi_registry") or {}).get("items"), raw)
    _numbers_in(context.get("goals"), raw)
    _numbers_in((context.get("management_actions") or {}).get("items"), raw)
    allowed = set()
    for v in raw:
        for s in (1, 1e3, 1e4, 1e6, 1e8, 1e12):
            allowed.add(abs(v) / s)
    return sorted(allowed)


def verify_numbers(result: dict, context: dict, visuals: list[dict]) -> list[dict]:
    """보고서 서술의 수치가 저장된 분석·registry·visual 요약에서 확인되는지 검사한다(반올림 허용)."""
    import bisect
    allowed = _allowed_numbers(context, visuals)
    problems = []

    def check(text, where):
        for tok in _NUM_RE.findall(_DATE_RE.sub(" ", text)):
            clean = tok.replace(",", "").replace("−", "-").lstrip("+-")
            try:
                n = float(clean)
            except ValueError:
                continue
            decimals = len(clean.split(".")[1]) if "." in clean else 0
            if decimals == 0 and n < 100:
                continue  # 건수·개월·순번 등 작은 정수는 검사하지 않음
            tol = 0.5 * 10 ** (-decimals) + 1e-9 + n * 0.0005
            i = bisect.bisect_left(allowed, n - tol)
            if not (i < len(allowed) and allowed[i] <= n + tol):
                problems.append({"value": tok, "where": where, "text": text[:160]})

    def walk(v, path):
        if isinstance(v, dict):
            for k, x in v.items():
                if k in {"data_ref", "evidence_ids", "issue_id", "strategy_id", "issue_ids", "strategy_ids", "visual_refs",
                         "summary_visual_refs", "selected_kpi_refs", "priority_issue_ids", "exhibit_type", "section_id"}:
                    continue
                walk(x, f"{path}.{k}")
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, f"{path}[{i}]")
        elif isinstance(v, str):
            check(v, path)
    walk(result, "report")
    return problems


# ───────────────────────── 프레임 정규화 ─────────────────────────
def enforce_ceo_frame(result: dict, draft: dict, context: dict, visuals: list[dict]) -> dict:
    """AI 편집 결과를 고정 프레임으로 정규화 — 제목·섹션 순서 고정, 필수 그래프 복원, 원본 등급·우선순위 유지."""
    meta = frame_meta(context)
    analysis = context["analysis_result"]["analysis"]
    vmap = {v["id"]: v for v in visuals}
    available = {v["id"] for v in visuals if v["available"]}
    result["report_title"], result["report_subtitle"] = meta["report_title"], meta["report_subtitle"]
    ai_sections = {s["section_id"]: s for s in result.get("sections") or []}
    merged = []
    for (sid, letter, title), dsec in zip(SECTIONS, draft["sections"]):
        sec = deepcopy(ai_sections.get(sid) or dsec)
        exhibits, seen = [], set()
        for e in sec.get("exhibits") or []:
            if e["data_ref"] in seen:
                continue
            seen.add(e["data_ref"])
            e["selected_by"] = "fixed" if e["data_ref"] in MANDATORY else "ai"
            exhibits.append(e)
        missing = [m for m in MANDATORY if vmap[m]["section"] == sid and m in available and m not in seen]
        for m in missing:
            exhibits.insert(sum(1 for x in exhibits if x["selected_by"] == "fixed"),
                            {"exhibit_type": "visual", "data_ref": m, "title": vmap[m]["title"], "commentary": "",
                             "selection_reason": "", "evidence_ids": [vmap[m]["evidence_id"]] if vmap[m]["evidence_id"] else [],
                             "selected_by": "fixed"})
        if not exhibits:
            fill = next((v for v in visuals if v["section"] == sid and v["available"]), None)
            if fill:
                exhibits.append({"exhibit_type": "visual", "data_ref": fill["id"], "title": fill["title"], "commentary": "",
                                 "selection_reason": "섹션 근거 그래프 자동 보완", "evidence_ids": [fill["evidence_id"]] if fill["evidence_id"] else [],
                                 "selected_by": "auto_fill"})
        order = {m: i for i, m in enumerate(MANDATORY)}
        exhibits.sort(key=lambda e: (0, order[e["data_ref"]]) if e["selected_by"] == "fixed" else (1, 0))
        sec.update({"section_id": sid, "letter": letter, "title": title, "exhibits": exhibits,
                    "headline": sec.get("headline") or dsec["headline"], "short_commentary": sec.get("short_commentary") or dsec["short_commentary"]})
        merged.append(sec)
    result["sections"] = merged
    issues = {i.get("issue_id"): i for i in analysis.get("key_issues") or []}
    for item in result["executive_summary"]["key_issues"]:
        src = issues.get(item["issue_id"]) or {}
        item["importance"] = src.get("importance")
        item["title"] = item.get("title") or src.get("title") or ""
    if not result["executive_summary"]["key_issues"]:
        result["executive_summary"]["key_issues"] = draft["executive_summary"]["key_issues"]
    result["executive_summary"]["summary_visual_refs"] = [r for r in result["executive_summary"]["summary_visual_refs"] if r in available][:2]
    strategies = {s.get("strategy_id"): s for s in analysis.get("strategies") or []}
    for plan in result["strategy_action_plan"]:
        src = strategies.get(plan["strategy_id"]) or {}
        plan["priority"] = str(src.get("priority") or plan["priority"])
        plan["name"] = src.get("name") or ""
        plan["simulation_needed"] = src.get("simulation_needed")
    if not result["strategy_action_plan"]:
        result["strategy_action_plan"] = deepcopy(draft["strategy_action_plan"])
        for plan in result["strategy_action_plan"]:
            plan["name"] = (strategies.get(plan["strategy_id"]) or {}).get("name") or ""
    return result


# ───────────────────────── LLM 편집 ─────────────────────────
def _strip_series(value):
    if isinstance(value, dict):
        return {k: _strip_series(v) for k, v in value.items() if k != "daily"}
    if isinstance(value, list):
        return [_strip_series(v) for v in value]
    return value


def llm_input(context: dict, visuals: list[dict], draft: dict) -> dict:
    """편집 AI 입력 — 분석 원문·표 데이터·visual 요약. 차트 원본 시계열과 일별 시나리오는 제외해 크기를 줄인다."""
    return {
        "frame": frame_meta(context),
        "company": context.get("company"), "report_period": context["report_period"],
        "financial_period": context.get("financial_period"), "analysis_as_of": context.get("analysis_as_of"),
        "provenance": {k: (context.get("provenance") or {}).get(k) for k in
                       ("erp_version", "erp_snapshot_as_of", "erp_provider", "finance_analysis_as_of", "source_context_as_of")},
        "goals": context.get("goals"), "risk_thresholds": context.get("risk_thresholds"),
        "analysis": context["analysis_result"]["analysis"],
        "kpi_registry": (context.get("kpi_registry") or {}).get("items"),
        "visual_registry": [{k: v[k] for k in ("id", "section", "mandatory", "title", "available", "evidence_id", "facts")} for v in visuals],
        "chart_registry": [{"id": c["id"], "name": c.get("name")} for c in context.get("chart_registry") or []],
        "table_registry": [{"id": t["id"], "name": t.get("name"), "period": t.get("period"), "data": _strip_series(t.get("data"))}
                           for t in context.get("table_registry") or [] if t.get("name") != "kpi_summary"],
        "evidence_registry": [{k: e.get(k) for k in ("id", "name", "status", "period", "source", "generated_data")}
                              for e in context.get("evidence_registry") or []],
        "finance_source_registry": context.get("finance_source_registry"),
        "management_actions": context.get("management_actions"),
        "response_priority": context.get("response_priority"),
        "data_limitations": context.get("data_limitations"),
        "template_draft": draft,
    }


def _call(db, company_id, messages, purpose):
    payload = {"model": MODEL, "messages": messages, "reasoning_effort": EFFORT, "max_completion_tokens": MAX_TOKENS,
               "response_format": {"type": "json_schema", "json_schema": {"name": "CeoMonthlyReport", "strict": True,
                                                                          "schema": CeoReportResult.model_json_schema()}}}
    started = datetime.utcnow()
    try:
        raw = llm_provider._chat_completions(payload, timeout=TIMEOUT)
    except Exception as exc:
        llm_provider._log_call(db, company_id, "error", model=MODEL, error=f"{type(exc).__name__}: {exc}",
                               latency_ms=int((datetime.utcnow() - started).total_seconds() * 1000), purpose=purpose)
        db.commit()
        raise
    usage = raw.get("usage") or {}
    llm_provider._log_call(db, company_id, "ok", model=MODEL, prompt_tokens=usage.get("prompt_tokens", 0),
                           completion_tokens=usage.get("completion_tokens", 0),
                           latency_ms=int((datetime.utcnow() - started).total_seconds() * 1000), purpose=purpose)
    return raw["choices"][0]["message"]["content"], usage, raw["choices"][0].get("finish_reason"), \
        int((datetime.utcnow() - started).total_seconds() * 1000)


def edit_with_llm(db: Session, company_id: int, context: dict, visuals: list[dict], draft: dict, generation_hash: str):
    """편집 AI 호출 → 스키마·참조·수치 검증 → 실패 시 문제 목록을 주고 수정 호출(최대 MAX_REPAIRS회)."""
    from . import report_editor
    if not report_editor.LLM_API_KEY or not report_editor.LLM_BASE_URL:
        raise RuntimeError("LLM endpoint 설정을 확인할 수 없습니다.")
    system = PROMPT_PATH.read_text(encoding="utf-8")
    user = ("아래 입력은 저장된 AI 종합 경영 분석과 분석 당시 데이터다. 고정 프레임에 맞춰 CEO 월간 경영 보고서를 편집하라. "
            "template_draft는 출발점일 뿐이며 CEO에게 중요한 내용과 그래프를 직접 선별·재작성하라.\n"
            + json.dumps(llm_input(context, visuals, draft), ensure_ascii=False, default=str))
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    attempts, archive = [], ARCHIVE_DIR / str(company_id) / f"ceo-{generation_hash}-{datetime.utcnow():%Y%m%d%H%M%S}.json"
    archive.parent.mkdir(parents=True, exist_ok=True)
    result, problems = None, []
    for attempt in range(1 + MAX_REPAIRS):
        content, usage, finish, ms = _call(db, company_id, messages, "monthly_report_ceo_editor" if attempt == 0 else "monthly_report_ceo_repair")
        record = {"attempt": attempt, "usage": usage, "finish_reason": finish, "latency_ms": ms, "raw_content": content}
        try:
            result = validate_ceo_report(json.loads(content), context, visuals)
            problems = verify_numbers(result, context, visuals)
            record["unverified_numbers"] = problems
        except Exception as exc:
            result, problems = None, [{"error": f"{type(exc).__name__}: {exc}"}]
            record["validation_error"] = problems[0]["error"]
        attempts.append(record)
        archive.write_text(json.dumps({"company_id": company_id, "analysis_result_id": context["analysis_result"]["id"],
                                       "generation_hash": generation_hash, "prompt_version": PROMPT_VERSION,
                                       "schema_version": SCHEMA_VERSION, "model": MODEL, "attempts": attempts},
                                      ensure_ascii=False), encoding="utf-8")
        if result is not None and not problems:
            break
        messages = messages[:2] + [{"role": "assistant", "content": content}, {"role": "user", "content":
            "검증에서 다음 문제가 발견되었다. 원본 분석·표·visual facts에 있는 값으로 고치거나 해당 수치를 삭제하고, "
            "존재하는 ID만 사용해 전체 보고서 JSON을 다시 반환하라. 나머지 내용은 유지하라.\n"
            + json.dumps(problems[:40], ensure_ascii=False)}]
    if result is None or problems:
        raise ValueError(f"보고서 검증 실패: {json.dumps(problems[:5], ensure_ascii=False)}")
    return result, attempts, str(archive.relative_to(DATA_DIR))


def display_ids(rows, prefix: str) -> dict:
    """[(id, created_at)] 생성 순 → {id: 'PREFIX-YYYYMMDD-Vnn'} (KST 날짜 + 같은 날 생성 순번, 불변)."""
    counts, out = {}, {}
    for rec_id, created in rows:
        day = (created + timedelta(hours=9)).strftime("%Y%m%d") if created else "00000000"
        counts[day] = counts.get(day, 0) + 1
        out[rec_id] = f"{prefix}-{day}-V{counts[day]:02d}"
    return out


def generation_fingerprint(context: dict) -> tuple[str, str]:
    digest = hashlib.sha256(json.dumps(context, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()
    prompt_hash = hashlib.sha256(PROMPT_PATH.read_bytes()).hexdigest()
    generation = hashlib.sha256(json.dumps({"context_hash": digest, "frame": FRAME_VERSION, "prompt_version": PROMPT_VERSION,
                                            "prompt_hash": prompt_hash, "schema_version": SCHEMA_VERSION, "model": MODEL,
                                            "reasoning_effort": EFFORT}, sort_keys=True).encode()).hexdigest()
    return digest, generation
