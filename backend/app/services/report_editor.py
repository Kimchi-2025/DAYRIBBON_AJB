"""Second-stage monthly report editor. It edits a stored analysis; it never starts stage one."""
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from ..config import DATA_DIR, LLM_API_KEY, LLM_BASE_URL
from ..models import AnalysisResult, Company, Decision, FollowUp, Report, SimulationRun, StrategyMeeting
from . import response_priority
from . import llm_provider
from . import simulation_links

MODEL = "gpt-6.2-sol"
EFFORT = "medium"
MAX_TOKENS = 8192
TIMEOUT = 300
PROMPT_VERSION = "7-2-4.4"
SCHEMA_VERSION = "1.0"
REPORT_STANDARD_VERSION = "1.2"
CONTEXT_VERSION = "7-2-4.3"
# 고정 템플릿 월간 보고서 — 저장된 AI 분석과 불변 Context 스냅샷만 사용하며 LLM을 호출하지 않는다.
TEMPLATE_VERSION = "1.0"
PROMPT_PATH = Path(__file__).with_name("report_editor_system.md")
ARCHIVE_DIR = DATA_DIR / "report_editor_responses"


def _valid_period(period: str) -> bool:
    return (isinstance(period, str) and len(period) == 7 and period[4] == "-"
            and period[:4].isdigit() and period[5:].isdigit()
            and 1 <= int(period[5:]) <= 12)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Exhibit(StrictModel):
    exhibit_type: Literal["chart", "table"]
    data_ref: str
    title: str
    commentary: str
    evidence_ids: list[str]


class Section(StrictModel):
    section_id: str
    title: str
    headline: str
    short_commentary: str
    exhibits: list[Exhibit]


class ExecutiveSummary(StrictModel):
    headline: str
    key_messages: list[str]
    selected_kpi_refs: list[str]
    priority_issue_ids: list[str]
    key_risks: list[str]
    growth_opportunities: list[str]
    ceo_decisions: list[str]
    evidence_ids: list[str]


class StrategyAction(StrictModel):
    strategy_id: str
    issue_ids: list[str]
    priority: str
    actions: list[str]
    department: str
    timing: str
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


class ReportResult(StrictModel):
    report_title: str
    executive_summary: ExecutiveSummary
    sections: list[Section]
    strategy_action_plan: list[StrategyAction]
    alternative_comparisons: list[AlternativeComparison]
    evidence_and_limits: EvidenceLimits


def _all_ids(value, key=None):
    found = []
    if isinstance(value, dict):
        for k, v in value.items():
            if k == "evidence_ids" and isinstance(v, list):
                found.extend(x for x in v if isinstance(x, str))
            else:
                found.extend(_all_ids(v, k))
    elif isinstance(value, list):
        for item in value:
            found.extend(_all_ids(item, key))
    return found


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _time_series(value):
    if not isinstance(value, list) or not value or not all(isinstance(row, dict) for row in value):
        return False
    time_keys = {"date", "month", "period", "week", "week_start", "expected_date", "observation_date"}
    shared_time_keys = set.intersection(*(set(row) & time_keys for row in value))
    has_period_span = any(len({str(row[key]) for row in value}) > 1 for key in shared_time_keys)
    dimensions = {"id", "name", "indicator_id", "customer_id", "product_id", "material_id", "event_id"}
    has_one_series = all(len({str(row[key]) for row in value}) == 1
                         for key in dimensions.intersection(set.intersection(*(set(row) for row in value))))
    has_numeric_measure = any(all(_is_number(row.get(key)) for row in value)
                              for key in set.intersection(*(set(row) for row in value)) - time_keys)
    return has_period_span and has_one_series and has_numeric_measure


def _build_registries(snapshot: dict, analysis: dict, analysis_id: int):
    evidence = snapshot.get("evidence") or {}
    evidence_registry, quantitative, charts, tables = [], [], [], []
    finance_sources = []

    def add_charts(evidence_key, value, path, source):
        if isinstance(value, list):
            if _time_series(value):
                charts.append({"id": f"chart:{evidence_key}:{path}", "name": path,
                               "evidence_id": source["id"], "period": source.get("period"),
                               "unit": source.get("unit"), "source": source.get("source"),
                               "data": value})
            for index, item in enumerate(value):
                add_charts(evidence_key, item, f"{path}[{index}]", source)
        elif isinstance(value, dict):
            for key, item in value.items():
                add_charts(evidence_key, item, f"{path}.{key}" if path else key, source)

    for key, entry in evidence.items():
        if not isinstance(entry, dict) or not entry.get("id"):
            continue
        value = entry.get("value")
        item = {"id": entry["id"], "name": key, "value": value,
                "unit": entry.get("unit"), "period": entry.get("as_of") or entry.get("period"),
                "source": entry.get("source"), "source_url": entry.get("source_url"),
                "observation_type": entry.get("observation_type"), "generated_data": entry.get("generated_data"),
                "status": entry.get("status"), "data_mode": entry.get("data_mode")}
        # 외부 지표는 분석 기준일이 아니라 실제 관측 기간을 기록한다.
        if key == "external_environment" and isinstance(value, dict):
            observed = sorted(i["observation_date"] for i in (value.get("indicators") or [])
                              if i.get("observation_date"))
            if observed:
                item["analysis_as_of"] = item["period"]
                item["observation_period"] = {"from": observed[0], "to": observed[-1]}
                item["period"] = item["observation_period"]
        # 외부 사건은 "조회됨"과 "연결 자료 있음"을 구분한다 — 사건 부재가 아닌 연결 부재.
        if key == "finance_event_analysis" and isinstance(value, dict):
            linked = len(value.get("events") or [])
            item["linked_event_count"] = linked
            if linked == 0 and (value.get("status") == "available" or entry.get("status") == "available"):
                item["link_state"] = "queried_no_linked_events"
        evidence_registry.append(item)
        if value is not None:
            quantitative.append(item)
            tables.append({"id": f"table:{key}", "name": key, "evidence_id": entry["id"],
                           "period": item["period"], "unit": item["unit"],
                           "source": item["source"], "data": value})
            add_charts(key, value, key, item)

    finance_value = ((evidence.get("finance_event_analysis") or {}).get("value") or {})
    registered_ids = {item["id"] for item in evidence_registry}
    for event in finance_value.get("events", []):
        if not isinstance(event, dict) or not event.get("evidence_id"):
            continue
        rep = event.get("representative_source")
        if isinstance(rep, dict):
            rep = rep.get("url")
        elif rep is None:
            rep = event.get("representative_article")
        urls = [u for u in (event.get("official_url"), rep) if isinstance(u, str)]
        finance_sources.append({"evidence_id": event["evidence_id"], "event_id": event.get("event_id"),
                                "title": event.get("title"), "event_type": event.get("event_type"),
                                "event_date": event.get("event_date"), "source_ids": event.get("source_ids", []),
                                "source_urls": urls})
        if event["evidence_id"] not in registered_ids:
            evidence_registry.append({"id": event["evidence_id"], "name": event.get("title"),
                                      "status": event.get("status"), "source": "Finance 외부환경 분석",
                                      "source_url": urls[0] if urls else None, "source_urls": urls,
                                      "event_id": event.get("event_id"), "event_type": event.get("event_type"),
                                      "event_date": event.get("event_date")})
            registered_ids.add(event["evidence_id"])

    # KPI values come only from the saved, evidence-linked AnalysisResult summary.
    definitions = snapshot.get("kpi_registry") or []
    by_name = {}
    for definition in definitions:
        if isinstance(definition, dict) and isinstance(definition.get("name"), str):
            by_name.setdefault(definition["name"], []).append(definition)
    kpis = []
    for index, value in enumerate((analysis.get("executive_summary") or {}).get("key_kpis", []), 1):
        if not isinstance(value, dict):
            continue
        item = {"id": f"kpi:{analysis_id}:{index}", **value,
                "source": "saved_analysis_executive_summary"}
        matches = by_name.get(value.get("name"), [])
        item["definition"] = matches[0] if len(matches) == 1 else None
        item["definition_match_status"] = "exact_unique_name" if len(matches) == 1 else "unavailable_or_ambiguous"
        kpis.append(item)
    if kpis:
        tables.append({"id": "table:kpi_summary", "name": "저장된 핵심 KPI",
                       "source": "AnalysisResult executive summary; definition links are only exact and unique matches",
                       "data": kpis})
    return evidence_registry, quantitative, kpis, charts, tables, finance_sources


def _financial_period(details: dict, snapshot: dict | None, requested_period: str):
    period = details.get("financial_period")
    if period is None and snapshot:
        period = ((snapshot.get("evidence") or {}).get("financial") or {}).get("period")
    if isinstance(period, str):
        matches = period == requested_period
    elif isinstance(period, dict):
        start, end = period.get("from"), period.get("to")
        matches = (isinstance(start, str) and isinstance(end, str)
                   and start[:7] == requested_period and end[:7] == requested_period)
    else:
        matches = False
    return period, matches


def build_report_context(db: Session, company_id: int, period: str, analysis_id: int | None = None):
    query = db.query(AnalysisResult).filter_by(company_id=company_id, analysis_type="strategy")
    if analysis_id is not None:
        query = query.filter_by(id=analysis_id)
    else:
        candidates = query.order_by(AnalysisResult.created_at.desc()).all()
        for candidate in candidates:
            if not isinstance((candidate.details or {}).get("analysis"), dict):
                continue
            if _financial_period(candidate.details or {}, None, period)[1]:
                return build_report_context(db, company_id, period, candidate.id)
        return None
    record = query.order_by(AnalysisResult.created_at.desc()).first()
    if not record or not isinstance((record.details or {}).get("analysis"), dict):
        return None
    company = db.get(Company, company_id)
    analysis = record.details["analysis"]
    evidence_ids = sorted(set(_all_ids(analysis)))
    source = (record.details or {}).get("raw_response_archive")
    snap_rel = (record.details or {}).get("context_snapshot")
    snapshot = None
    if snap_rel:
        snap_path = (Path(__file__).resolve().parents[2] / snap_rel).resolve()
        allowed = (Path(__file__).resolve().parents[2] / "data" / "executive_analysis_contexts").resolve()
        if snap_path.is_relative_to(allowed) and snap_path.is_file():
            snapshot = json.loads(snap_path.read_text(encoding="utf-8"))
    has_snapshot = isinstance(snapshot, dict)
    evidence_registry, quantitative, kpis, charts, tables, finance_sources = _build_registries(
        snapshot or {}, analysis, record.id)
    if not snapshot:
        evidence_registry = [{"id": item, "status": "id_only_source_snapshot_unavailable", "source_url": None}
                            for item in evidence_ids]
    financial_period, period_verified = _financial_period(record.details or {}, snapshot, period)
    snapshot_as_of = snapshot.get("as_of") if snapshot else None
    data_limitations = list(snapshot.get("limitations") or []) if snapshot else []
    if not snapshot:
        data_limitations.append("분석 당시 불변 Context 스냅샷이 없어 정량 registry와 출처 URL을 복원할 수 없습니다.")
    if not period_verified:
        data_limitations.append("재무 대상 월과 보고서 대상 월의 일치 여부를 확인할 수 없습니다.")
    return {
        "contract_version": CONTEXT_VERSION,
        "report_period": period,
        "financial_period": financial_period,
        "analysis_as_of": record.basis_date,
        "period_alignment": "verified" if period_verified else "unverified_financial_period_not_saved",
        "company": {"name": company.name if company else None, "industry": company.industry if company else None},
        "analysis_result": {"id": record.id, "created_at": record.created_at.isoformat() if record.created_at else None,
                            "engine": record.engine, **record.details},
        "provenance": {"prompt_version": (record.details or {}).get("prompt_version"),
                       "schema_version": (record.details or {}).get("report_schema_version"),
                       "context_version": (record.details or {}).get("context_version"),
                       "context_hash": (record.details or {}).get("context_hash"),
                       "response_archive": source,
                       "source_context_as_of": snapshot_as_of,
                       "analysis_financial_period": (record.details or {}).get("financial_period"),
                       "erp_snapshot_as_of": snapshot.get("erp_snapshot_as_of") if snapshot else None,
                       "erp_version": ((snapshot.get("erp_source") or {}).get("version")
                                       or snapshot.get("data_version")) if snapshot else None,
                       "erp_provider": (snapshot.get("erp_source") or {}).get("provider") if snapshot else None,
                       "finance_analysis_as_of": ((snapshot.get("evidence") or {})
                                                  .get("finance_event_analysis") or {}).get("as_of") if snapshot else None,
                       "analysis_input_snapshot": "available" if has_snapshot else "not_saved",
                       "source_registry_status": "restored_from_immutable_context_snapshot" if has_snapshot else "not_saved_with_analysis_result"},
        "quantitative_registry": {"status": "snapshot_restored" if has_snapshot else "unavailable_without_immutable_analysis_snapshot", "items": quantitative},
        "kpi_registry": {"status": "saved_analysis_summary" if kpis else "unavailable", "items": kpis},
        "kpi_definition_registry": {"status": "snapshot_restored" if snapshot and snapshot.get("kpi_registry") else "unavailable",
                                    "items": snapshot.get("kpi_registry", []) if snapshot else []},
        "chart_registry": charts, "table_registry": tables,
        "finance_source_registry": finance_sources,
        "evidence_registry": evidence_registry,
        # 그래프 기준선용 분석 당시 목표·위험 임계값(최신 설정으로 대체하지 않음)
        "goals": snapshot.get("goals") if snapshot else None,
        "risk_thresholds": snapshot.get("risk_thresholds") if snapshot else None,
        # 보고서 작성 시점까지 이 분석과 연결된 실제 의사결정·후속 조치·시뮬레이션 스냅샷.
        # 분석 당시 불변 Context가 아니라 생성 시점의 운영 기록이므로 analysis_as_of와 구분한다.
        "management_actions": _management_actions(db, company_id, record.id),
        "data_limitations": data_limitations
    }


def _decision_item(db: Session, company_id: int, d: Decision, linked: bool):
    run = db.get(SimulationRun, d.simulation_id) if d.simulation_id else None
    follow_ups = db.query(FollowUp).filter_by(company_id=company_id, decision_id=d.id) \
        .order_by(FollowUp.id).all()
    return {
        "decision_id": d.id, "title": d.title, "status": d.status,
        "decision": d.decision, "reason": d.reason, "execution_plan": d.execution_plan,
        "assignee": d.assignee, "due_date": d.due_date,
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "updated_at": d.updated_at.isoformat() if d.updated_at else None,
        # True면 이 분석과 참조 ID로 직접 연결, False면 이전 분석에서 채택되어 아직 유효한 전략.
        "linked_to_this_analysis": linked,
        "links": {"analysis_result_id": d.analysis_result_id, "strategy_id": d.strategy_id,
                  "meeting_id": d.meeting_id, "simulation_id": d.simulation_id},
        "follow_ups": [{"title": f.title, "status": f.status, "assignee": f.assignee,
                        "due_date": f.due_date, "result": f.result, "kpi": f.kpi,
                        "target": f.target} for f in follow_ups],
        "simulation": (simulation_links.summarize(run)
                       if run and run.company_id == company_id else None)}


def _management_actions(db: Session, company_id: int, analysis_result_id: int):
    """보고서에 반영할 실제 채택 의사결정·후속 조치·시뮬레이션(읽기 전용 스냅샷).

    MVP 규칙 — decision == '수용'(채택)인 결정만 포함한다(검토 대기·보류·기각 제외).
    이 분석과 참조 ID로 직접 연결된 채택 결정과, 이전 분석에서 채택됐지만 아직
    처리 완료되지 않아 유효한 채택 결정을 함께 포함한다.
    """
    meeting_ids = {m.id for m in db.query(StrategyMeeting).filter_by(
        company_id=company_id, analysis_result_id=analysis_result_id)}
    sim_ids = {s.id for s in db.query(SimulationRun).filter_by(
        company_id=company_id, analysis_result_id=analysis_result_id)}
    rows = db.query(Decision).filter(
        Decision.company_id == company_id, Decision.deleted_at.is_(None),
        Decision.decision == "수용").all()
    items = []
    for d in sorted(rows, key=lambda r: (r.created_at or datetime.min, r.id)):
        linked = (d.analysis_result_id == analysis_result_id
                  or (d.meeting_id in meeting_ids) or (d.simulation_id in sim_ids))
        if not (linked or d.status != "처리 완료"):
            continue
        items.append(_decision_item(db, company_id, d, linked))
    return {"generated_at": datetime.utcnow().isoformat() + "Z",
            "scope": ("채택(수용)된 의사결정만 포함 — linked_to_this_analysis=true는 이 분석과 직접 "
                      "연결, false는 이전 분석에서 채택되어 아직 처리 완료되지 않은 유효 전략. "
                      "검토 대기·보류·기각 안건은 제외"),
            "decision_count": len(items), "items": items}


_TABLE_TITLES = {
    "financial": "재무 요약·비용 구성", "kpi_summary": "핵심 KPI(저장된 분석 기준)",
    "detected_risks": "탐지된 경영 위험(최신 평가)", "sales": "영업 상세 자료",
    "order_backlog": "통화별 수주잔고", "inventory": "자재별 재고·부족 전망(확정/계획 수요)",
    "purchasing": "발주·입고 상세", "production": "생산·품질 상세",
    "cash_flow": "시나리오별 현금 전망", "liquidity": "매출채권·매입채무 잔액",
    "foreign_exposure": "외화 노출", "external_environment": "기업 관련 시장 지표",
    "finance_event_analysis": "중요 외부환경 사건(선별 결과)",
}

_CHART_TITLES = {
    "financial.trend": "월별 매출·영업이익 추세",
    "sales.monthly_confirmed": "월별 확정 수주",
    "sales.delivery_monthly": "월별 납품 실적",
    "sales.delivery_monthly_punctuality": "월별 납기 준수율",
    "purchasing.monthly_purchases": "월별 발주 금액",
    "purchasing.expected_receipts_weekly": "주간 예상 입고",
    "production.monthly": "월별 생산 실적",
    "cash_flow.base.weekly": "주간 현금 잔액 전망(기본 시나리오)",
    "cash_flow.confirmed.weekly": "주간 현금 잔액 전망(확정 거래)",
    "cash_flow.base.weekly_flows": "주간 현금 유출입(기본 시나리오)",
    "cash_flow.confirmed.weekly_flows": "주간 현금 유출입(확정 거래)",
    "sales.delivery_schedule_weekly": "주간 납기 예정",
}

# 고정 섹션 순서 — chart_pred는 registry name 기준, tables는 table:{key} 기준이다.
_SECTION_TEMPLATE = [
    {"id": "financial", "title": "재무 및 수익성",
     "charts": {"financial.trend"}, "tables": ["detected_risks", "kpi_summary", "financial"],
     "domains": ("재무", "수익")},
    {"id": "sales", "title": "영업 및 고객",
     "charts": {"sales.monthly_confirmed", "sales.delivery_monthly_punctuality", "sales.delivery_monthly"},
     "tables": ["sales", "order_backlog"],
     "domains": ("영업", "고객", "수주", "납기")},
    {"id": "supply", "title": "구매 및 재고",
     "charts": {"purchasing.monthly_purchases", "purchasing.expected_receipts_weekly"},
     "tables": ["inventory", "purchasing"],
     "domains": ("구매", "재고", "조달", "공급")},
    {"id": "production", "title": "생산 및 품질",
     "charts": {"production.monthly"}, "tables": ["production"],
     "domains": ("생산", "품질", "설비")},
    {"id": "cash", "title": "현금흐름 및 유동성",
     "charts": {"+0%.weekly", "cash_flow.base.weekly", "cash_flow.confirmed.weekly"},
     "tables": ["cash_flow", "liquidity", "foreign_exposure"],
     "domains": ("현금", "유동성", "금융")},
    {"id": "external", "title": "외부 시장환경",
     "charts": set(), "tables": ["external_environment", "finance_event_analysis"],
     "domains": ("외부", "시장", "환율", "뉴스")},
]

# AI 선택 그래프의 evidence → 고정 섹션 매핑 (_SECTION_TEMPLATE와 동일 배치).
_EVIDENCE_SECTION = {"financial": "financial", "sales": "sales", "order_backlog": "sales",
                   "purchasing": "supply", "inventory": "supply", "production": "production",
                   "cash_flow": "cash", "liquidity": "cash", "foreign_exposure": "cash",
                   "external_environment": "external", "finance_event_analysis": "external",
                   "detected_risks": "financial", "kpi_summary": "financial"}


def _first_sentence(value, fallback=""):
    text = (value or "").strip()
    if not text:
        return fallback
    for mark in (". ", ".\n", "다. "):
        idx = text.find(mark)
        if 0 < idx < 160:
            return text[:idx + 1].strip()
    return text[:200]


def _str_items(values):
    out = []
    for item in values or []:
        out.append(item if isinstance(item, str) else json.dumps(item, ensure_ascii=False, default=str))
    return out


def _detected_risk_lines(context):
    entry = next((t for t in context["table_registry"] if t["id"] == "table:detected_risks"), None)
    lines = []
    for risk in (entry or {}).get("data") or []:
        if not isinstance(risk, dict):
            continue
        lines.append(f"[{risk.get('severity')}] {risk.get('subject') or risk.get('title')}"
                     f" — 예상일 {risk.get('expected_date') or '미상'} · {risk.get('scenario') or ''}")
    return lines


def _domain_commentary(analysis, keywords):
    for diag in analysis.get("domain_diagnostics") or []:
        domain = str((diag or {}).get("domain") or "")
        if any(k in domain for k in keywords):
            return (diag.get("finding") or "").strip(), [i for i in (diag.get("evidence_ids") or [])]
    return "", []


def build_template_report(context: dict) -> dict:
    """저장된 AI 분석 + 불변 Context 스냅샷 registry로 고정 템플릿 보고서를 구성한다.

    새로운 수치·분석·LLM 호출 없이 registry에 있는 자료만 배치한다.
    """
    analysis = context["analysis_result"]["analysis"]
    charts = context["chart_registry"]
    tables = {t["id"]: t for t in context["table_registry"]}
    exec_in = analysis.get("executive_summary") or {}
    issues = {i.get("issue_id") for i in analysis.get("key_issues") or []}
    outlook = analysis.get("outlook") or []
    risks = [x for x in outlook if any(k in str(x.get("type") or x.get("category") or "").lower()
                                       for k in ("risk", "threat", "danger", "위험"))]
    opportunities = [x for x in outlook if x not in risks]

    commentary_by_section = {}
    for spec in _SECTION_TEMPLATE:
        commentary_by_section[spec["id"]] = _domain_commentary(analysis, spec["domains"])

    sections = []
    for spec in _SECTION_TEMPLATE:
        finding, diag_evidence = commentary_by_section[spec["id"]]
        exhibits = []
        for chart in charts:
            name = chart.get("name") or ""
            if name in spec["charts"] or any(name.endswith(k) for k in spec["charts"] if k.startswith("+")):
                title = _CHART_TITLES.get(name)
                if not title:
                    title = ("주간 현금 잔액 전망(환율 불변)"
                             if "cash_flow_with_fx" in name and "+0%" in name
                             else name.split(".")[-1])
                exhibits.append({"exhibit_type": "chart", "data_ref": chart["id"],
                                 "title": title,
                                 "commentary": "", "evidence_ids": [chart.get("evidence_id")] if chart.get("evidence_id") else []})
        for key in spec["tables"]:
            table = tables.get(f"table:{key}")
            if table is not None:
                exhibits.append({"exhibit_type": "table", "data_ref": table["id"],
                                 "title": _TABLE_TITLES.get(key, key),
                                 "commentary": "", "evidence_ids": [table.get("evidence_id")] if table.get("evidence_id") else []})
        if exhibits and exhibits[0]["exhibit_type"] == "chart" and finding:
            exhibits[0]["commentary"] = _first_sentence(finding)
        if not finding:
            finding = "해당 영역의 저장된 정량 자료가 없습니다." if not exhibits else ""
        sections.append({"section_id": spec["id"], "title": spec["title"],
                         "headline": _first_sentence(finding, spec["title"]),
                         "short_commentary": finding, "exhibits": exhibits})

    # 저장된 AI 분석의 중요 그래프 선택(report_chart_selections)을 해당 섹션에 추가한다.
    # Registry id 유효성 검증·중복 제거 후 최대 3개만 배치한다.
    placed = {e["data_ref"] for s in sections for e in s["exhibits"]}
    for sel in (analysis.get("report_chart_selections") or [])[:3]:
        evidence = sel.get("evidence")
        hint = (sel.get("chart") or "").strip()
        matches = [c for c in charts if c["id"].startswith(f"chart:{evidence}:")]
        if hint:
            matches = [c for c in matches
                       if c.get("name") == hint or (c.get("name") or "").endswith(hint)]
        match = next((c for c in matches if c["id"] not in placed), None)
        section = next((s for s in sections
                        if s["section_id"] == _EVIDENCE_SECTION.get(evidence)), None)
        if not match or not section:
            continue
        name = match.get("name") or ""
        section["exhibits"].append({
            "exhibit_type": "chart", "data_ref": match["id"],
            "title": f"AI 선정 · {_CHART_TITLES.get(name) or name.split('.')[-1]}",
            "commentary": (sel.get("reason") or "").strip(),
            "evidence_ids": [match["evidence_id"]] if match.get("evidence_id") else []})
        placed.add(match["id"])

    situation = (exec_in.get("current_situation") or "").strip()
    key_risks = _detected_risk_lines(context) + _str_items(
        f"{x.get('title')}" for x in risks if x.get("title"))[:6]
    plan = []
    for s in analysis.get("strategies") or []:
        plan.append({"strategy_id": s.get("strategy_id"),
                     "issue_ids": [i for i in (s.get("issue_ids") or s.get("problem_ids") or []) if i in issues],
                     "priority": s.get("priority"), "actions": _str_items(s.get("actions")),
                     "department": s.get("department"), "timing": s.get("timing"),
                     "effects": _str_items(s.get("effects")), "constraints": _str_items(s.get("costs_constraints")),
                     "metrics": _str_items(s.get("metrics"))})
    limits_in = analysis.get("evidence_and_limits") or {}
    built = {
        "report_title": f"{(context.get('company') or {}).get('name') or '기업'} {context['report_period']} 월간 경영 보고서",
        "executive_summary": {
            "headline": _first_sentence(situation, "월간 경영 핵심 요약"),
            "key_messages": [situation] if situation else [],
            "selected_kpi_refs": [k["id"] for k in context["kpi_registry"]["items"]],
            "priority_issue_ids": [i for i in (exec_in.get("priority_issue_ids") or []) if i in issues],
            "key_risks": key_risks,
            "growth_opportunities": _str_items(x.get("title") for x in opportunities if x.get("title"))[:4],
            "ceo_decisions": _str_items(exec_in.get("decisions_for_ceo")),
            "evidence_ids": _str_items(exec_in.get("evidence_ids")),
        },
        "sections": sections,
        "strategy_action_plan": plan,
        "alternative_comparisons": [
            {"decision": a.get("decision"), "alternatives": _str_items(a.get("alternatives")),
             "comparison": _str_items(a.get("comparison") or a.get("comparisons")),
             "recommendation": a.get("recommendation"), "conditions": _str_items(a.get("conditions")),
             "evidence_ids": _str_items(a.get("evidence_ids"))}
            for a in analysis.get("strategy_alternatives") or []],
        "evidence_and_limits": {
            "key_evidence": _str_items(limits_in.get("key_evidence")),
            "limitations": _str_items(limits_in.get("limitations")) + list(context.get("data_limitations") or []),
            "additional_data": _str_items(limits_in.get("additional_data")),
            "inconsistencies": _str_items(limits_in.get("inconsistencies")),
        },
    }
    return validate_report(built, context)


def validate_report(payload: dict, context: dict):
    result = ReportResult.model_validate(payload).model_dump()
    evidence = {x["id"] for x in context["evidence_registry"]}
    kpis = {x["id"] for x in context["kpi_registry"]["items"]}
    chart = {x["id"] for x in context["chart_registry"]}
    table = {x["id"] for x in context["table_registry"]}
    analysis = context["analysis_result"]["analysis"]
    issues = {x["issue_id"] for x in analysis.get("key_issues", [])}
    strategies = {x["strategy_id"] for x in analysis.get("strategies", [])}
    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k == "evidence_ids" and any(i not in evidence for i in x): raise ValueError("invalid evidence id")
                if k == "data_ref":
                    allowed = chart if v.get("exhibit_type") == "chart" else table
                    if x not in allowed: raise ValueError("invalid chart/table reference")
                if k == "strategy_id" and x not in strategies: raise ValueError("invalid strategy id")
                if k in {"issue_ids", "priority_issue_ids"} and any(i not in issues for i in x): raise ValueError("invalid issue id")
                walk(x)
        elif isinstance(v, list):
            for x in v: walk(x)
    walk(result)
    if any(ref not in kpis for ref in result["executive_summary"]["selected_kpi_refs"]):
        raise ValueError("invalid KPI reference")
    return result


def list_report_analyses(db: Session, company_id: int, period: str) -> list[dict]:
    """선택 월과 재무 대상 월이 일치하는 완료 AI 분석 후보를 최신순으로 반환한다."""
    rows = (db.query(AnalysisResult)
            .filter_by(company_id=company_id, analysis_type="strategy")
            .order_by(AnalysisResult.created_at.desc()).all())
    from .ceo_report import display_ids
    ids = display_ids(sorted(((r.id, r.created_at) for r in rows), key=lambda x: (x[1] or datetime.min, x[0])), "ANALYSIS")
    out = []
    for row in rows:
        details = row.details or {}
        if not isinstance(details.get("analysis"), dict):
            continue
        if not _financial_period(details, None, period)[1]:
            continue
        out.append({"id": row.id, "display_id": ids.get(row.id), "as_of": row.basis_date, "engine": row.engine,
                    "model": details.get("model"),
                    "created_at": row.created_at.isoformat() if row.created_at else None})
    return out


def generate_monthly_ai_report(db: Session, company_id: int, period: str, user_name: str,
                               analysis_id: int | None = None, request_id: str | None = None):
    """CEO 월간 경영 보고서 — 저장된 AI 분석의 불변 Context를 편집 AI가 고정 A~I 프레임으로 편집한다.

    신규 생성 시 편집 AI를 호출하고(검증 실패 시 수정 호출 1회), Python이 registry 참조·필수 그래프·
    섹션 순서·원본 등급·수치 출처를 검증한다. 같은 request_id 재전송(네트워크 재시도)만 기존 행을 반환하며,
    사용자의 의도적인 재생성은 같은 분석이어도 새 보고서로 누적 저장한다.
    """
    from . import ceo_report
    if not _valid_period(period):
        raise ValueError("period 형식은 YYYY-MM 이어야 합니다.")
    context = build_report_context(db, company_id, period, analysis_id)
    if not context:
        raise LookupError("선택 월의 완료된 AI 경영 분석 결과가 없습니다. 먼저 AI 분석을 실행하세요.")
    if context["period_alignment"] != "verified":
        raise ValueError("분석 결과의 재무 대상 월이 보고서 대상 월과 일치하는지 검증할 수 없습니다.")
    if request_id:
        for row in db.query(Report).filter_by(company_id=company_id, period=period).order_by(Report.created_at.desc()).limit(30):
            if ((row.content or {}).get("metadata") or {}).get("request_id") == request_id:
                return row, True
    ids = ceo_report.display_ids(
        db.query(AnalysisResult.id, AnalysisResult.created_at).filter_by(company_id=company_id, analysis_type="strategy")
          .order_by(AnalysisResult.created_at, AnalysisResult.id).all(), "ANALYSIS")
    context["analysis_display_id"] = ids.get(context["analysis_result"]["id"])
    visuals = ceo_report.build_visual_registry(context)
    context["visual_registry"] = visuals
    digest, generation_hash = ceo_report.generation_fingerprint(context)
    draft = ceo_report.build_ceo_draft(context, visuals)
    # 공통 대응 긴급도·우선순위 — 편집 AI 입력에도 제공하고 결과와 함께 저장한다.
    try:
        context["response_priority"] = response_priority.assess_response_priority(
            {t["name"]: t.get("data") for t in context["table_registry"]},
            context.get("goals"), context.get("risk_thresholds"),
            context["analysis_result"]["analysis"], context.get("analysis_as_of"))
    except Exception:
        context["response_priority"] = None
    result, attempts, archive = ceo_report.edit_with_llm(db, company_id, context, visuals, draft, generation_hash)
    result = ceo_report.enforce_ceo_frame(result, draft, context, visuals)
    selected = [{"section_id": s["section_id"], "data_ref": e["data_ref"], "reason": e.get("selection_reason")}
                for s in result["sections"] for e in s["exhibits"] if e.get("selected_by") == "ai"]
    row = Report(company_id=company_id, period=period, title=result["report_title"], created_by=user_name,
                 content={"report_type": "monthly_management",
                          "metadata": {"analysis_result_id": context["analysis_result"]["id"],
                                       "analysis_display_id": context["analysis_display_id"],
                                       "report_frame_version": ceo_report.FRAME_VERSION,
                                       "schema_version": ceo_report.SCHEMA_VERSION,
                                       "report_standard_version": REPORT_STANDARD_VERSION,
                                       "context_version": context["contract_version"],
                                       "context_hash": digest, "generation_hash": generation_hash,
                                       "model": ceo_report.MODEL, "reasoning_effort": ceo_report.EFFORT,
                                       "prompt_version": ceo_report.PROMPT_VERSION,
                                       "generated_by": "ai_editor_ceo_frame", "request_id": request_id,
                                       "llm_calls": len(attempts), "usage": [a.get("usage") for a in attempts],
                                       "archive": archive,
                                       "verification": {"schema_and_references": "passed", "numbers": "passed",
                                                        "repair_calls": len(attempts) - 1,
                                                        "first_attempt_issues": attempts[0].get("unverified_numbers") or attempts[0].get("validation_error")},
                                       "ai_selected_visuals": selected,
                                       "source_context_as_of": context["provenance"].get("source_context_as_of")},
                          "report": result, "report_context": context,
                          "response_priority": context.get("response_priority")})
    db.add(row)
    db.flush()
    return row, False


def _enforce_fixed_template(result: dict, draft: dict) -> dict:
    """AI 편집 결과를 고정 템플릿으로 정규화한다 — 섹션 순서·제목 고정, 필수 전시물 복원, 중복 제거."""
    ai_sections = {s.get("section_id"): s for s in result.get("sections") or []}
    merged = []
    for spec, draft_section in zip(_SECTION_TEMPLATE, draft["sections"]):
        ai = ai_sections.get(spec["id"]) or {}
        exhibits, placed = [], set()
        for e in ai.get("exhibits") or []:
            ref = e.get("data_ref")
            if ref and ref not in placed:
                placed.add(ref)
                exhibits.append(e)
        for e in draft_section["exhibits"]:
            if e["data_ref"] not in placed:
                exhibits.append(e)
        merged.append({"section_id": spec["id"], "title": spec["title"],
                       "headline": ai.get("headline") or draft_section["headline"],
                       "short_commentary": ai.get("short_commentary") or draft_section["short_commentary"],
                       "exhibits": exhibits})
    result["sections"] = merged
    if not (result.get("report_title") or "").strip():
        result["report_title"] = draft["report_title"]
    return result


def _edit_report_with_llm(db: Session, company_id: int, context: dict, system: str,
                          context_hash: str, generation_hash: str, prompt_hash: str, draft: dict) -> dict:
    """통합 월간 보고서 편집을 위해 편집 AI를 1회 호출한다. 실패 시 그대로 예외를 전파한다."""
    if not LLM_API_KEY or not LLM_BASE_URL:
        raise RuntimeError("LLM endpoint 설정을 확인할 수 없습니다.")
    payload = {"model": MODEL, "messages": [
        {"role": "system", "content": system},
        {"role": "user", "content":
            "제공된 ReportContext와 고정 템플릿 초안(template_draft)을 바탕으로 월간 경영 보고서를 편집하세요. "
            "고정 섹션 구조를 유지하고 제공된 데이터와 registry 밖의 수치·참조를 만들지 마세요.\n"
            + json.dumps({"context": context, "template_draft": draft}, ensure_ascii=False)}],
        "reasoning_effort": EFFORT, "max_completion_tokens": MAX_TOKENS,
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "MonthlyManagementReport", "strict": True,
                                            "schema": ReportResult.model_json_schema()}}}
    started = datetime.utcnow()
    try:
        raw = llm_provider._chat_completions(payload, timeout=TIMEOUT)
    except Exception as exc:
        llm_provider._log_call(db, company_id, "error", model=MODEL,
                               error=f"{type(exc).__name__}: {exc}",
                               latency_ms=int((datetime.utcnow() - started).total_seconds() * 1000),
                               purpose="monthly_report_editor")
        db.commit()
        raise
    content = raw["choices"][0]["message"]["content"]
    ARCHIVE_DIR.joinpath(str(company_id)).mkdir(parents=True, exist_ok=True)
    archive = ARCHIVE_DIR / str(company_id) / f"{generation_hash}.json"
    archive.write_text(json.dumps({"company_id": company_id,
                                   "analysis_result_id": context["analysis_result"]["id"],
                                   "context_hash": context_hash, "generation_hash": generation_hash,
                                   "prompt_hash": prompt_hash, "prompt_version": PROMPT_VERSION,
                                   "template_version": TEMPLATE_VERSION, "schema_version": SCHEMA_VERSION,
                                   "model": MODEL, "reasoning_effort": EFFORT,
                                   "usage": raw.get("usage"),
                                   "finish_reason": raw["choices"][0].get("finish_reason"),
                                   "raw_content": content}, ensure_ascii=False), encoding="utf-8")
    try:
        result = validate_report(json.loads(content), context)
    except Exception as exc:
        archived = json.loads(archive.read_text(encoding="utf-8"))
        archived["validation_error"] = f"{type(exc).__name__}: {exc}"
        archive.write_text(json.dumps(archived, ensure_ascii=False), encoding="utf-8")
        llm_provider._log_call(db, company_id, "error", model=MODEL,
                               error=f"{type(exc).__name__}: {exc}",
                               latency_ms=int((datetime.utcnow() - started).total_seconds() * 1000),
                               purpose="monthly_report_editor")
        db.commit()
        raise
    usage = raw.get("usage") or {}
    llm_provider._log_call(db, company_id, "ok", model=MODEL,
                           prompt_tokens=usage.get("prompt_tokens", 0),
                           completion_tokens=usage.get("completion_tokens", 0),
                           latency_ms=int((datetime.utcnow() - started).total_seconds() * 1000),
                           purpose="monthly_report_editor")
    return result


def generate_report(db: Session, company_id: int, period: str, user_name: str, analysis_id: int | None = None):
    if not _valid_period(period):
        raise ValueError("period 형식은 YYYY-MM 이어야 합니다.")
    context = build_report_context(db, company_id, period, analysis_id)
    if not context: raise LookupError("선택 월의 유효한 심층 분석 결과가 없습니다.")
    if context["period_alignment"] != "verified":
        raise ValueError("분석 결과의 재무 대상 월이 보고서 대상 월과 일치하는지 검증할 수 없습니다.")
    digest = hashlib.sha256(json.dumps(context, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    system = PROMPT_PATH.read_text(encoding="utf-8")
    prompt_hash = hashlib.sha256(system.encode("utf-8")).hexdigest()
    generation_hash = hashlib.sha256(json.dumps({"context_hash": digest, "prompt_version": PROMPT_VERSION,
        "prompt_hash": prompt_hash, "schema_version": SCHEMA_VERSION, "model": MODEL,
        "reasoning_effort": EFFORT}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    existing = db.query(Report).filter_by(company_id=company_id, period=period).order_by(Report.created_at.desc()).all()
    for row in existing:
        c = row.content or {}
        if c.get("report_type") == "ai_monthly_editor" and c.get("metadata", {}).get("generation_hash") == generation_hash:
            return row, True
    if not LLM_API_KEY or not LLM_BASE_URL: raise RuntimeError("LLM endpoint 설정을 확인할 수 없습니다.")
    schema = ReportResult.model_json_schema()
    payload = {"model": MODEL, "messages": [{"role": "system", "content": system},
               {"role": "user", "content": "ReportContext를 편집하되 제공된 데이터와 registry 밖의 수치·참조를 만들지 마세요.\n" + json.dumps(context, ensure_ascii=False)}],
               "reasoning_effort": EFFORT, "max_completion_tokens": MAX_TOKENS,
               "response_format": {"type": "json_schema", "json_schema": {"name": "MonthlyManagementReport", "strict": True, "schema": schema}}}
    started = datetime.utcnow()
    # Explicit user request only; one call, no automatic retry.
    try:
        raw = llm_provider._chat_completions(payload, timeout=TIMEOUT)
    except Exception as exc:
        llm_provider._log_call(db, company_id, "error", model=MODEL,
                               error=f"{type(exc).__name__}: {exc}", latency_ms=int((datetime.utcnow()-started).total_seconds()*1000),
                               purpose="report_editor")
        db.commit()
        raise
    content = raw["choices"][0]["message"]["content"]
    ARCHIVE_DIR.joinpath(str(company_id)).mkdir(parents=True, exist_ok=True)
    archive = ARCHIVE_DIR / str(company_id) / f"{generation_hash}.json"
    archive.write_text(json.dumps({"company_id": company_id, "analysis_result_id": context["analysis_result"]["id"],
                     "context_hash": digest, "generation_hash": generation_hash, "prompt_hash": prompt_hash,
                     "prompt_version": PROMPT_VERSION, "schema_version": SCHEMA_VERSION,
                     "model": MODEL, "reasoning_effort": EFFORT,
                     "usage": raw.get("usage"), "finish_reason": raw["choices"][0].get("finish_reason"),
                     "raw_content": content}, ensure_ascii=False), encoding="utf-8")
    try:
        result = validate_report(json.loads(content), context)
    except Exception as exc:
        archived = json.loads(archive.read_text(encoding="utf-8"))
        archived["validation_error"] = f"{type(exc).__name__}: {exc}"
        archive.write_text(json.dumps(archived, ensure_ascii=False), encoding="utf-8")
        usage = raw.get("usage") or {}
        llm_provider._log_call(db, company_id, "error", model=MODEL,
                               prompt_tokens=usage.get("prompt_tokens", 0),
                               completion_tokens=usage.get("completion_tokens", 0),
                               error=f"{type(exc).__name__}: {exc}",
                               latency_ms=int((datetime.utcnow()-started).total_seconds()*1000),
                               purpose="report_editor")
        db.commit()
        raise
    usage = raw.get("usage") or {}
    llm_provider._log_call(db, company_id, "ok", model=MODEL, prompt_tokens=usage.get("prompt_tokens", 0),
                           completion_tokens=usage.get("completion_tokens", 0),
                           latency_ms=int((datetime.utcnow()-started).total_seconds()*1000), purpose="report_editor")
    row = Report(company_id=company_id, period=period, title=result["report_title"], created_by=user_name,
                 content={"report_type":"ai_monthly_editor","metadata":{"analysis_result_id":context["analysis_result"]["id"],
                 "model":MODEL,"reasoning_effort":EFFORT,"prompt_version":PROMPT_VERSION,
                 "prompt_hash":prompt_hash,"generation_hash":generation_hash,
                 "schema_version":SCHEMA_VERSION,"report_standard_version":REPORT_STANDARD_VERSION,
                 "context_version":context["contract_version"],
                 "context_hash":digest,"usage":usage,"archive":str(archive.relative_to(DATA_DIR))},
                 "report_context":context,"report":result})
    db.add(row); db.flush()
    return row, False
