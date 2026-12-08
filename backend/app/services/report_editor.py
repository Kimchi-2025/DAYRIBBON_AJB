"""Second-stage monthly report editor. It edits a stored analysis; it never starts stage one."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from ..config import DATA_DIR, LLM_API_KEY, LLM_BASE_URL
from ..models import AnalysisResult, Company, Report
from . import llm_provider

MODEL = "gpt-6.2-sol"
EFFORT = "medium"
MAX_TOKENS = 8192
TIMEOUT = 300
PROMPT_VERSION = "7-2-4.3"
SCHEMA_VERSION = "1.0"
REPORT_STANDARD_VERSION = "1.2"
CONTEXT_VERSION = "7-2-4.2"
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
        urls = [event.get(key) for key in ("official_url", "representative_article") if event.get(key)]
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
                       "erp_snapshot_as_of": snapshot.get("erp_snapshot_as_of") if snapshot else None,
                       "analysis_input_snapshot": "available" if has_snapshot else "not_saved",
                       "source_registry_status": "restored_from_immutable_context_snapshot" if has_snapshot else "not_saved_with_analysis_result"},
        "quantitative_registry": {"status": "snapshot_restored" if has_snapshot else "unavailable_without_immutable_analysis_snapshot", "items": quantitative},
        "kpi_registry": {"status": "saved_analysis_summary" if kpis else "unavailable", "items": kpis},
        "kpi_definition_registry": {"status": "snapshot_restored" if snapshot and snapshot.get("kpi_registry") else "unavailable",
                                    "items": snapshot.get("kpi_registry", []) if snapshot else []},
        "chart_registry": charts, "table_registry": tables,
        "finance_source_registry": finance_sources,
        "evidence_registry": evidence_registry,
        "data_limitations": data_limitations
    }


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
