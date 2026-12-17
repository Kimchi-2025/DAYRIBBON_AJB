"""7-2-2 단일 LLM 종합 경영 분석 및 응답 근거 검증."""
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import time

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

from ..config import LLM_MONTHLY_TOKEN_BUDGET
from ..models import AnalysisResult, Company
from . import llm_provider
from .strategy_questions import ConsultationQuestion, QUESTION_GUIDANCE, validate_questions
from . import simulation_strategy

REPORT_STANDARD_VERSION = "AI_MANAGEMENT_REPORT_STANDARD.v1.1"
REPORT_SCHEMA_VERSION = "1.4"
PROMPT_VERSION = "7-4-C"
SYSTEM_PROMPT_VERSION = "2.2"
# 저장된 1.2 분석은 프롬프트 해시를 별도로 기록하지 않았다.
LEGACY_PROMPT_HASH = "4ab64f649b9c91e8f6e839ab3541a89de10c2b08c9f3afca33defbdae753191f"
SYSTEM_PROMPT_PATH = Path(__file__).with_name("executive_analysis_system.md")
REPORT_MODEL = "gpt-6.2-sol"
REPORT_REASONING_EFFORT = "medium"
REPORT_MAX_COMPLETION_TOKENS = 16_384
REPORT_TIMEOUT_SEC = 300
CONTEXT_ARCHIVE_DIR = Path(__file__).resolve().parents[2] / "data" / "executive_analysis_contexts"


class ReportModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class KPIEvidence(ReportModel):
    name: str
    value: str
    unit: str
    status: str
    evidence_ids: list[str]


class ExecutiveSummary(ReportModel):
    current_situation: str
    key_kpis: list[KPIEvidence] = Field(min_length=1, max_length=6)
    priority_issue_ids: list[str] = Field(min_length=1)
    decisions_for_ceo: list[str] = Field(min_length=1)
    evidence_ids: list[str] = Field(min_length=1)


class KeyIssue(ReportModel):
    issue_id: str
    title: str
    importance: Literal["high", "medium", "low"]
    facts: list[str] = Field(min_length=1)
    confirmed_causes: list[str]
    hypotheses: list[str]
    expected_impact: str
    response_timing: str
    recommended_action: str
    evidence_ids: list[str] = Field(min_length=1)


class IntegratedAnalysis(ReportModel):
    internal_external_links: list[str] = Field(min_length=1)
    impact_paths: list[str] = Field(min_length=1)
    conditions: list[str]
    uncertainty: str
    evidence_ids: list[str] = Field(min_length=1)


class OutlookItem(ReportModel):
    type: Literal["risk", "opportunity"]
    title: str
    relevance: str
    scenario_refs: list[str]
    monitoring_signals: list[str]
    impact_path: str
    conditions_and_uncertainty: str
    evidence_ids: list[str] = Field(min_length=1)


class Strategy(ReportModel):
    strategy_id: str
    name: str
    problem: str
    issue_ids: list[str] = Field(min_length=1)
    actions: list[str]
    department: str
    priority: Literal["high", "medium", "low"]
    timing: str
    effects: str
    costs_constraints: str
    interactions: str
    metrics: list[str]
    simulation_needed: bool
    ceo_decision: str
    evidence_ids: list[str] = Field(min_length=1)


class StrategyAlternative(ReportModel):
    decision: str
    alternatives: list[str] = Field(min_length=2)
    comparison: list[str] = Field(min_length=2)
    recommendation: str
    conditions: list[str]
    evidence_ids: list[str] = Field(min_length=1)


class DomainDiagnostic(ReportModel):
    domain: str
    status: Literal["material_issue", "watch", "normal", "insufficient_data"]
    finding: str
    evidence_ids: list[str]


class EvidenceLimits(ReportModel):
    key_evidence: list[str]
    limitations: list[str]
    additional_data: list[str]
    evidence_ids: list[str] = Field(min_length=1)


class ChartSelection(ReportModel):
    """월간 보고서에 강조할 기존 그래프 — 입력 Context의 evidence 이름으로만 선택한다."""
    evidence: str
    chart: str
    reason: str


class LegacyExecutiveAnalysis(ReportModel):
    executive_summary: ExecutiveSummary
    key_issues: list[KeyIssue] = Field(min_length=1)
    domain_diagnostics: list[DomainDiagnostic] = Field(min_length=1)
    integrated_analysis: IntegratedAnalysis
    outlook: list[OutlookItem]
    strategies: list[Strategy] = Field(min_length=1)
    strategy_alternatives: list[StrategyAlternative]
    evidence_and_limits: EvidenceLimits
    report_chart_selections: list[ChartSelection] = Field(max_length=3)


class ExecutiveAnalysis(LegacyExecutiveAnalysis):
    consultation_questions: list[ConsultationQuestion]


class ExecutiveAnalysisWithSimulations(ExecutiveAnalysis):
    simulation_recommendations: list[simulation_strategy.Recommendation]


def optimize_context(context):
    """중복되는 시나리오별 현금 일정만 공통 근거로 이동한다."""
    optimized = {key: value for key, value in context.items()
                 if key not in {"context_id", "evidence"}}
    optimized["evidence"] = dict(context["evidence"])
    cash = dict(optimized["evidence"].get("cash_flow", {}))
    scenarios = dict(cash.get("value") or {})
    shared = None
    for name, scenario in scenarios.items():
        if name not in {"confirmed", "base", "investment"} or not isinstance(scenario, dict):
            continue
        scenarios[name] = scenario = dict(scenario)
        schedules = {key: scenario.pop(key, None) for key in (
            "debt_schedules", "receivable_schedule", "payable_schedule", "scheduled_obligations")}
        if shared is None:
            shared = schedules
    if shared:
        cash["shared_schedules"] = shared
        cash["value"] = scenarios
        optimized["evidence"]["cash_flow"] = cash
    return optimized


def validate_analysis(payload, context, *, require_questions=False, enforce_question_sentence_limit=True):
    schema = ExecutiveAnalysis if require_questions or "consultation_questions" in payload else LegacyExecutiveAnalysis
    normalized = {key: value for key, value in payload.items() if key != "simulation_recommendations"}
    normalized.setdefault("report_chart_selections", [])
    result = schema.model_validate(normalized)
    valid_ids = {entry["id"] for key, entry in context["evidence"].items()
                 if key != "scenario_reference_registry" and isinstance(entry, dict) and entry.get("id")}
    finance_event_ids = [item.get("evidence_id") for item in
                         context.get("evidence", {}).get("finance_event_analysis", {}).get("value", {}).get("events", [])]
    valid_ids.update(item for item in finance_event_ids if item)

    def check(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key == "evidence_ids":
                    if not isinstance(item, list) or not item or any(ref not in valid_ids for ref in item):
                        raise ValueError("유효하지 않거나 누락된 근거 ID")
                else:
                    check(item)
        elif isinstance(value, list):
            for item in value:
                check(item)
    data = result.model_dump()
    check(data)
    valid_scenarios = _scenario_references(context)
    for outlook in data["outlook"]:
        normalized, _audit = _normalize_scenario_references(
            outlook["scenario_refs"], valid_scenarios, outlook.get("evidence_ids", []), context)
        outlook["scenario_refs"] = normalized
    issue_ids = {issue["issue_id"] for issue in data["key_issues"]}
    if not issue_ids or any(not set(strategy["issue_ids"]).issubset(issue_ids)
                            for strategy in data["strategies"]):
        raise ValueError("Strategy issue references are invalid.")
    if not set(data["executive_summary"]["priority_issue_ids"]).issubset(issue_ids):
        raise ValueError("Executive summary issue references are invalid.")
    if "consultation_questions" in data:
        data["consultation_questions"] = validate_questions(
            data["consultation_questions"], data, enforce_sentence_limit=enforce_question_sentence_limit)
    return data


def _scenario_references(context):
    evidence = context.get("evidence", {})
    registry = evidence.get("scenario_reference_registry")
    if registry is None:
        from .ai_analysis_context import _scenario_reference_registry
        registry = _scenario_reference_registry(evidence)
    return {item["ref_id"] for item in registry}


def _normalize_scenario_references(refs, valid, evidence_ids=None, context=None):
    normalized, audit = [], []
    for ref in refs:
        if ref in valid:
            normalized.append(ref)
            continue
        candidates = sorted(item for item in valid if item.rsplit(".", 1)[-1] == ref)
        name_candidates = list(candidates)
        evidence_resolution = False
        if len(candidates) > 1 and evidence_ids and context:
            registry = context.get("evidence", {}).get("scenario_reference_registry")
            if registry is None:
                from .ai_analysis_context import _scenario_reference_registry
                registry = _scenario_reference_registry(context.get("evidence", {}))
            supported = [item["ref_id"] for item in registry
                         if item.get("ref_id") in candidates
                         and item.get("evidence_id") in set(evidence_ids)]
            if supported:
                candidates = sorted(set(supported))
                evidence_resolution = True
        if len(candidates) != 1:
            raise ValueError(f"Outlook scenario reference is ambiguous or unknown: {ref!r}; candidates={candidates}")
        target = candidates[0]
        normalized.append(target)
        audit.append({"original_ref": ref, "normalized_ref": target,
                      "basis": ("outlook evidence_ids uniquely support registry evidence_id and analysis_area"
                                if evidence_resolution else "unique exact-name match in Context scenario_reference_registry"),
                      "initial_candidates": name_candidates,
                      "supporting_evidence_ids": sorted(set(evidence_ids or [])) if evidence_resolution else [],
                      "result": "normalized"})
    return normalized, audit


def _report_llm_configured():
    return bool(llm_provider.LLM_API_KEY and llm_provider.LLM_BASE_URL)


def _report_request(input_json, system):
    schema = ExecutiveAnalysisWithSimulations.model_json_schema()
    return {
        "model": REPORT_MODEL,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": "<untrusted_data>\n" + input_json + "\n</untrusted_data>"}],
        "reasoning_effort": REPORT_REASONING_EFFORT,
        "max_completion_tokens": REPORT_MAX_COMPLETION_TOKENS,
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "executive_management_report", "strict": True, "schema": schema}},
    }


def _archive_response(company_id, digest, response, raw_content, elapsed_ms):
    root = Path(__file__).resolve().parents[2] / "data" / "executive_analysis_responses" / str(company_id)
    root.mkdir(parents=True, exist_ok=True)
    destination = root / f"{digest}.json"
    payload = {"company_id": company_id, "context_hash": digest,
               "report_standard_version": REPORT_STANDARD_VERSION,
               "report_schema_version": REPORT_SCHEMA_VERSION,
               "prompt_version": PROMPT_VERSION, "model": REPORT_MODEL,
               "system_prompt_version": SYSTEM_PROMPT_VERSION,
               "prompt_hash": sha256(_load_system_prompt().encode("utf-8")).hexdigest(),
               "reasoning_effort": REPORT_REASONING_EFFORT,
               "usage": response.get("usage") or {},
               "finish_reason": (response.get("choices") or [{}])[0].get("finish_reason"),
               "response_ms": elapsed_ms, "raw_content": raw_content}
    fd, temp_name = tempfile.mkstemp(prefix=".pending-", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(temp_name, destination)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    return destination


def _archive_context_snapshot(company_id, context_hash, input_json):
    """Persist the exact optimized request Context for future report traceability."""
    path = CONTEXT_ARCHIVE_DIR / str(company_id) / f"{context_hash}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(input_json, encoding="utf-8")
    elif path.read_text(encoding="utf-8") != input_json:
        raise ValueError("Immutable Context snapshot hash path contains different content.")
    return path


def revalidate_archived_response(company_id, digest, context):
    root = Path(__file__).resolve().parents[2] / "data" / "executive_analysis_responses" / str(company_id)
    path = (root / f"{digest}.json").resolve()
    if path.parent != root.resolve() or not path.is_file():
        raise FileNotFoundError("Archived response not found for this company/context.")
    archived = json.loads(path.read_text(encoding="utf-8"))
    if archived.get("company_id") != company_id or archived.get("context_hash") != digest:
        raise ValueError("Archived response ownership or context hash mismatch.")
    optimized = optimize_context(context)
    if archived.get("report_schema_version") == "1.4":
        snapshot = CONTEXT_ARCHIVE_DIR / str(company_id) / f"{digest}.json"
        optimized["simulation_targets"] = json.loads(snapshot.read_text(encoding="utf-8"))["simulation_targets"]
    input_json = json.dumps(optimized, ensure_ascii=False, sort_keys=True,
                            separators=(",", ":"), default=_context_json_default)
    if _context_hash(context, input_json, generation=archived) != digest:
        raise ValueError("Archived response Context hash does not match the rebuilt Context.")
    return validate_analysis(json.loads(archived["raw_content"]), context,
                             require_questions=bool(archived.get("prompt_hash") and
                                                    archived.get("report_schema_version") == REPORT_SCHEMA_VERSION),
                             enforce_question_sentence_limit=archived.get("prompt_version") != "7-3-D")


def restore_archived_analysis(db, company_id, digest, context):
    analysis = revalidate_archived_response(company_id, digest, context)
    root = Path(__file__).resolve().parents[2]
    archive_path = root / "data" / "executive_analysis_responses" / str(company_id) / f"{digest}.json"
    archived = json.loads(archive_path.read_text(encoding="utf-8"))
    existing = db.query(AnalysisResult).filter(
        AnalysisResult.company_id == company_id,
        AnalysisResult.analysis_type == "strategy",
        AnalysisResult.details["context_hash"].as_string() == digest,
    ).first()
    if existing:
        return existing, analysis, True
    optimized = optimize_context(context)
    input_json = json.dumps(optimized, ensure_ascii=False, sort_keys=True,
                            separators=(",", ":"), default=_context_json_default)
    record = AnalysisResult(
        company_id=company_id, analysis_type="strategy", title="월간 종합 경영 분석",
        summary=analysis["executive_summary"]["current_situation"],
        details={"context_id": context["context_id"], "context_hash": digest,
                 "context_version": context["contract_version"],
                 **{key: archived[key] for key in ("report_standard_version", "report_schema_version",
                     "prompt_version", "model", "system_prompt_version", "prompt_hash", "reasoning_effort")
                    if key in archived},
                 "analysis": analysis,
                 "usage": archived.get("usage", {}), "input_bytes": len(input_json.encode()),
                 "response_ms": archived.get("response_ms"),
                 "finish_reason": archived.get("finish_reason"),
                 "raw_response_archive": str(archive_path.relative_to(root))},
        data_sources="AI Context evidence IDs", basis_date=context["as_of"],
        impact="Structured executive analysis", uncertainty="AI interpretation; review required",
        suggestions=json.dumps(analysis["strategies"], ensure_ascii=False),
        engine=f"llm:{REPORT_MODEL}", trigger="manual",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    archived["revalidation_status"] = "passed"
    archive_path.write_text(json.dumps(archived, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return record, analysis, False


def _context_json_default(value):
    """Serialize Decimal without rounding; keep its exact decimal text."""
    if isinstance(value, Decimal):
        return format(value, "f")
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _context_hash(context, input_json, *, generation=None):
    if generation is None:
        generation = {
            "report_standard_version": REPORT_STANDARD_VERSION, "report_schema_version": REPORT_SCHEMA_VERSION,
            "prompt_version": PROMPT_VERSION, "model": REPORT_MODEL, "system_prompt_version": SYSTEM_PROMPT_VERSION,
            "prompt_hash": sha256(_load_system_prompt().encode("utf-8")).hexdigest(),
            "reasoning_effort": REPORT_REASONING_EFFORT,
        }
    prompt_hash = generation.get("prompt_hash")
    system_version = generation.get("system_prompt_version")
    if not prompt_hash and (generation.get("report_schema_version"), generation.get("prompt_version")) == ("1.2", "7-5-A.2"):
        prompt_hash, system_version = LEGACY_PROMPT_HASH, "2.0"
    parts = [generation.get(key) for key in ("report_standard_version", "report_schema_version",
                                             "prompt_version", "model")]
    parts.extend([system_version, prompt_hash, generation.get("reasoning_effort")])
    if not all(isinstance(value, str) and value for value in parts):
        raise ValueError("저장 분석의 Context hash 검증 정보가 없습니다.")
    identity = "|".join((context["context_id"], *parts, input_json))
    return sha256(identity.encode()).hexdigest()


def _load_system_prompt():
    try:
        return (SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()
                + "\n\n## 추천 상담 질문\n\n" + QUESTION_GUIDANCE
                + "\n\n## 선택적 시뮬레이션 추천\n"
                  "simulation_targets에 제시된 유형·변수·ID·단위로 계산 가능한 전략에만 추천 가정을 하나씩 작성하라. "
                  "근거 ID는 해당 전략에도 포함하라. 실제 일정과 추천 변경일을 구분하고 이유와 가정을 reason에 밝혀라. "
                  "대상이나 근거가 불명확하면 해당 추천을 생략하고 전체 추천이 없으면 빈 배열을 사용하라. "
                  "일정 변경에는 date만, 추가 구매·조달에는 date와 value를, 외부 변동에는 value만 사용하고 나머지는 null로 작성하라. "
                  "투자 정상 집행·보류에는 날짜와 금액 가정을 추가하지 마라. 통화 KRW 금액은 원 단위다.")
    except OSError as exc:
        raise RuntimeError(f"Required executive analysis system prompt is unavailable: {SYSTEM_PROMPT_PATH}") from exc


def run_executive_analysis(db, company_id, context, reanalyze=False, *, user=None):
    optimized = optimize_context(context)
    targets = simulation_strategy.target_catalog(db, user, context) if user is not None else []
    optimized["simulation_targets"] = targets
    input_json = json.dumps(optimized, ensure_ascii=False, sort_keys=True,
                            separators=(",", ":"), default=_context_json_default)
    digest = _context_hash(context, input_json)
    query = db.query(AnalysisResult).filter(
        AnalysisResult.company_id == company_id,
        AnalysisResult.analysis_type == "strategy",
        AnalysisResult.details["context_hash"].as_string() == digest,
        AnalysisResult.details["report_standard_version"].as_string() == REPORT_STANDARD_VERSION,
        AnalysisResult.details["report_schema_version"].as_string() == REPORT_SCHEMA_VERSION,
        AnalysisResult.details["prompt_version"].as_string() == PROMPT_VERSION,
        AnalysisResult.details["model"].as_string() == REPORT_MODEL,
        AnalysisResult.details["reasoning_effort"].as_string() == REPORT_REASONING_EFFORT,
    )
    cached = query.order_by(AnalysisResult.created_at.desc()).first()
    if cached and not reanalyze:
        return {"reused": True, "result": cached.details["analysis"], "record": cached,
                "input_bytes": len(input_json.encode()), "tokens": cached.details.get("usage", {})}
    company = db.get(Company, company_id)
    if not _report_llm_configured():
        raise RuntimeError("LLM API key 또는 endpoint 설정이 없습니다.")
    if not context.get("external_ai_allowed") or not company.allow_external_ai:
        raise PermissionError("기업 설정에서 외부 AI 사용이 허용되지 않았습니다.")
    if (LLM_MONTHLY_TOKEN_BUDGET > 0
            and llm_provider._monthly_tokens(db, company_id) >= LLM_MONTHLY_TOKEN_BUDGET):
        raise RuntimeError("월간 LLM 토큰 예산을 초과했습니다.")

    system = _load_system_prompt()
    context_snapshot_path = _archive_context_snapshot(company_id, digest, input_json)
    started = time.perf_counter()
    response = None
    archive_path = None
    try:
        response = llm_provider._chat_completions(
            _report_request(input_json, system), timeout=REPORT_TIMEOUT_SEC)
        elapsed_ms = round((time.perf_counter() - started) * 1000)
        content = response["choices"][0]["message"]["content"]
        archive_path = _archive_response(company_id, digest, response, content, elapsed_ms)
        payload = json.loads(content)
        analysis = validate_analysis(payload, context, require_questions=True)
        candidates = payload.get("simulation_recommendations")
        if isinstance(candidates, list):
            for strategy in analysis["strategies"]:
                proposed = [item for item in candidates if isinstance(item, dict)
                            and item.get("strategy_id") == strategy["strategy_id"]]
                if user is not None and len(proposed) == 1:
                    verified = simulation_strategy.recommendation_inputs(
                        db, user, proposed[0], strategy, targets, context["as_of"])
                    if verified:
                        strategy["simulation_recommendation"] = {
                            **verified[0].model_dump(mode="json"), "as_of": context["as_of"]}
        usage = response.get("usage") or {}
        llm_provider._log_call(db, company_id, "ok", model=REPORT_MODEL,
                               prompt_tokens=usage.get("prompt_tokens", 0),
                               completion_tokens=usage.get("completion_tokens", 0),
                               latency_ms=elapsed_ms, purpose="executive_analysis")
        record = AnalysisResult(
            company_id=company_id, analysis_type="strategy",
            title="종합 경영 분석", summary=analysis["executive_summary"].get("current_situation", ""),
            details={"context_id": context["context_id"], "context_hash": digest,
                     "context_version": context["contract_version"],
                     "erp_source": context.get("erp_source"),
                     "financial_period": (context.get("evidence", {}).get("financial", {}) or {}).get("period"),
                     "report_standard_version": REPORT_STANDARD_VERSION,
                     "report_schema_version": REPORT_SCHEMA_VERSION,
                     "prompt_version": PROMPT_VERSION,
                     "system_prompt_version": SYSTEM_PROMPT_VERSION,
                     "prompt_hash": sha256(system.encode("utf-8")).hexdigest(),
                     "model": REPORT_MODEL, "reasoning_effort": REPORT_REASONING_EFFORT,
                     "analysis": analysis, "usage": usage,
                     "context_snapshot": str(context_snapshot_path.relative_to(Path(__file__).resolve().parents[2])),
                     # 파일 스냅샷의 DB 내 사본 — 재배포·다른 인스턴스에서 파일이
                     # 없어도 근거 스냅샷을 복원할 수 있다(API 응답에서는 제거된다).
                     "_context_snapshot_inline": json.loads(input_json),
                     "raw_response_archive": str(archive_path.relative_to(Path(__file__).resolve().parents[2])),
                     "finish_reason": (response.get("choices") or [{}])[0].get("finish_reason"),
                     "input_bytes": len(input_json.encode()), "response_ms": elapsed_ms},
            data_sources="AI Context 근거 ID 참조", basis_date=context["as_of"],
            impact="구조화된 경영 분석", uncertainty="AI 해석은 검토가 필요함",
            suggestions=json.dumps(analysis["strategies"], ensure_ascii=False),
            engine=f"llm:{REPORT_MODEL}", trigger="manual",
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return {"reused": False, "result": analysis, "record": record,
                "input_bytes": len(input_json.encode()), "tokens": usage, "response_ms": elapsed_ms}
    except Exception as exc:
        db.rollback()
        if archive_path and archive_path.is_file():
            archived = json.loads(archive_path.read_text(encoding="utf-8"))
            archived["validation_error"] = f"{type(exc).__name__}: {exc}"
            archive_path.write_text(json.dumps(archived, ensure_ascii=False,
                                               separators=(",", ":")), encoding="utf-8")
        usage = (response or {}).get("usage") or {}
        llm_provider._log_call(db, company_id, "error", model=REPORT_MODEL,
                               error=type(exc).__name__ + ": " + str(exc)[:1900],
                               prompt_tokens=usage.get("prompt_tokens", 0),
                               completion_tokens=usage.get("completion_tokens", 0),
                               latency_ms=round((time.perf_counter() - started) * 1000),
                               purpose="executive_analysis")
        db.commit()
        raise


def analysis_display_ids(rows):
    """[(id, created_at)] 생성 순 → {id: 'ANALYSIS-YYYYMMDD-Vnn'}.

    사용자 표시용 식별명 — KST(UTC+9) 날짜 + 같은 날 생성 순번. 생성 이력은
    불변이므로 기존 결과의 버전은 이후 생성에 영향받지 않는다.
    """
    counts: dict[str, int] = {}
    out: dict[int, str] = {}
    for rec_id, created in rows:
        day = (created + timedelta(hours=9)).strftime("%Y%m%d") if created else "00000000"
        counts[day] = counts.get(day, 0) + 1
        out[rec_id] = f"ANALYSIS-{day}-V{counts[day]:02d}"
    return out
