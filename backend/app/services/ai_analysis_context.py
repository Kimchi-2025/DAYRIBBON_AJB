"""기존 분석 결과를 후속 AI 소비용 소형 근거 Context로 투영한다."""
from copy import deepcopy
from datetime import date, datetime, timedelta
from hashlib import sha256
import json

from .external_environment_analysis import build_external_environment_view

CONTEXT_VERSION = "7-5-A.4"
# Finance 사건 섹션의 직렬화 입력 상한. 사건 수가 아닌 바이트 예산으로 관리한다.
FINANCE_EVENT_BUDGET_BYTES = 96 * 1024
INTERNAL_AREAS = (
    "financial", "sales", "order_backlog", "purchasing", "inventory",
    "production", "liquidity", "foreign_exposure", "integrated_impacts",
    "cash_flow",
)


def _evidence(area, value, meta, as_of):
    source_values = meta.get("source_categories") or [meta.get("source", "UNKNOWN")]
    source = [str(item) for value in source_values
              for item in (value if isinstance(value, (list, tuple)) else [value]) if item]
    return {
        "id": f"{area}:{as_of}:{','.join(source)}",
        "value": value,
        "unit": meta.get("unit"),
        "period": meta.get("period"),
        "source": source,
        "source_ref": meta.get("source_ref"),
        "observation_type": meta.get("observation_type", "calculated"),
        "generated_data": meta.get("generated_data"),
        "status": meta.get("status", "unavailable"),
        "limitations": meta.get("limitations", []),
    }


def _compact_section(area, value, as_of):
    if value is None:
        return _evidence(area, None, {"status": "unavailable"}, as_of)
    if area == "cash_flow":
        def schedule(items):
            totals = {}
            for item in items:
                key = (item.get("currency"), "확정" if item.get("confirmed") else "계획")
                bucket = totals.setdefault(key, {"currency": key[0], "status": key[1], "amount": 0, "amount_complete": True, "count": 0})
                amount = item.get("remaining_amount")
                if amount is None:
                    amount = item.get("amount")
                if amount is None:
                    bucket["amount_complete"] = False
                else:
                    bucket["amount"] += amount
                bucket["count"] += 1
            nearest = sorted(items, key=lambda row: row.get("due_date") or row.get("expected_settlement_date") or "9999")[:12]
            for bucket in totals.values():
                if not bucket.pop("amount_complete"):
                    bucket["amount"] = None
            return {"totals": list(totals.values()), "nearest": [
                {key: item.get(key) for key in (
                    "currency", "remaining_amount", "amount", "due_date",
                    "expected_settlement_date", "status", "scenario_status", "obligation_type", "loan_id",
                    "principal_due", "interest_due", "principal_before", "principal_after",
                )} for item in nearest
            ]}
        projected = {}
        scenario_descriptions = {
            "confirmed": "확정 수취·지급 및 대출 원리금",
            "base": "확정 거래와 기본 계획 의무 포함",
            "investment": "기본 전망에 투자 계획(capex_plan) 추가",
        }
        for scenario, entry in value.items():
            forecast = entry.get("value") or {}
            projected[scenario] = {
                "scenario": scenario,
                "assumption": scenario_descriptions.get(scenario, "가정 확인 필요"),
                "status": entry.get("status"),
                "minimum_balance": forecast.get("minimum_balance"),
                "minimum_date": next((row.get("date") for row in forecast.get("daily", [])
                                      if row.get("balance") == forecast.get("minimum_balance")), None),
                "first_cash_shortage": forecast.get("first_cash_shortage"),
                "first_below_minimum": forecast.get("first_below_minimum"),
                "additional_liquidity_required": forecast.get("required_liquidity"),
                # 주간 잔액·유출입 시리즈 — 월간 보고서 현금흐름 그래프의 원본(건당 소량).
                "weekly": forecast.get("weekly") or [],
                "weekly_flows": forecast.get("weekly_flows") or [],
                "debt_schedules": schedule(entry.get("debt_schedules", [])),
                "receivable_schedule": schedule(entry.get("receivable_schedule", [])),
                "payable_schedule": schedule(entry.get("payable_schedule", [])),
                "scheduled_obligations": schedule(entry.get("scheduled_obligations", [])),
            }
        # Add a normalized loan payment view from the existing debt schedule rows.
        raw_schedules = next((entry.get("debt_schedules", []) for entry in value.values()), [])
        payments = {}
        for row in raw_schedules:
            loan_id, due = row.get("loan_id"), row.get("due_date")
            if not loan_id or not due:
                continue
            key = (loan_id, due, row.get("currency"), row.get("status"))
            payment = payments.setdefault(key, {"loan_id": loan_id, "due_date": due,
                "principal": None, "interest": None, "total": None,
                "currency": row.get("currency"), "status": row.get("status")})
            payment["principal"] = row.get("principal_due", payment["principal"])
            payment["interest"] = row.get("interest_due", payment["interest"])
            payment["status"] = row.get("scenario_status", payment["status"])
            typ = str(row.get("obligation_type") or row.get("source_type") or "").lower()
            amount = row.get("remaining_amount") if row.get("remaining_amount") is not None else row.get("amount")
            if amount is not None:
                if "interest" in typ or "이자" in typ:
                    payment["interest"] = amount
                elif "principal" in typ or "원금" in typ or typ in ("loan", "debt"):
                    payment["principal"] = amount
        for payment in payments.values():
            if payment["principal"] is not None and payment["interest"] is not None:
                payment["total"] = payment["principal"] + payment["interest"]
        projected["shared_loan_payments"] = list(payments.values())
        return _evidence(area, projected, {"status": next(iter(value.values()), {}).get("status"),
                                          "source": "ERP", "source_ref": "cash_flow forecast"}, as_of)
    if area == "sales" and isinstance(value.get("value"), dict):
        data = deepcopy(value["value"])
        monthly = data.get("monthly_confirmed", [])
        by_currency = {}
        for row in monthly:
            by_currency.setdefault(row.get("currency"), {})[row.get("month")] = row.get("amount")
        year, month = map(int, as_of[:7].split("-"))
        current_month = f"{year - (month == 1):04d}-{12 if month == 1 else month - 1:02d}"
        year, month = map(int, current_month.split("-"))
        previous_month = f"{year - (month == 1):04d}-{12 if month == 1 else month - 1:02d}"
        total_change = []
        for currency, months in by_currency.items():
            current, previous = months.get(current_month), months.get(previous_month)
            total_change.append({"currency": currency, "month": current_month,
                "previous_month": previous_month, "current_amount": current, "previous_amount": previous,
                "change_amount": current - previous if current is not None and previous is not None else None,
                "change_percent": (current - previous) / abs(previous) * 100 if current is not None and previous else None})
        customers = data.get("customer_monthly", [])
        customer_changes = []
        for row in customers:
            if row.get("month") != current_month:
                continue
            old = row.get("previous_month_amount")
            cur = row.get("amount")
            customer_changes.append({**row, "change_amount": cur - old if old is not None else None,
                "change_percent": row.get("change_percent")})
        totals = {}
        for row in customer_changes:
            key = row.get("currency")
            totals[key] = totals.get(key, 0) + (row.get("change_amount") or 0)
        for row in customer_changes:
            total = totals.get(row.get("currency"))
            row["contribution_percent"] = row["change_amount"] / total * 100 if total else None
        data["new_order_change"] = total_change
        data["customer_new_order_change"] = customer_changes
        data["customer_order_change_counts"] = {currency: {
            "increased": sum(r.get("change_amount") is not None and r["change_amount"] > 0 for r in customer_changes if r.get("currency") == currency),
            "decreased": sum(r.get("change_amount") is not None and r["change_amount"] < 0 for r in customer_changes if r.get("currency") == currency),
            "unchanged": sum(r.get("change_amount") == 0 for r in customer_changes if r.get("currency") == currency)} for currency in totals}
        backlog = data.get("customer_backlog", [])
        backlog_totals = {}
        for row in backlog:
            backlog_totals[row.get("currency")] = backlog_totals.get(row.get("currency"), 0) + row.get("amount", 0)
            row["share_percent"] = None
        for row in backlog:
            total = backlog_totals.get(row.get("currency"))
            row["share_percent"] = row.get("amount", 0) / total * 100 if total else None
        return _evidence(area, data, {key: value.get(key) for key in (
            "status", "source_categories", "source", "unit", "period", "source_ref",
            "observation_type", "generated_data", "limitations")}, as_of)
    meta = {key: value.get(key) for key in (
        "status", "source_categories", "source", "unit", "period", "source_ref",
        "observation_type", "generated_data", "limitations",
    )}
    data = value.get("value")
    if area == "production" and data:
        plans = data.get("future_plans", [])
        data = {key: data.get(key) for key in (
            "products", "monthly", "latest_completed_month", "current_month",
            "equipment_utilization_percent", "material_shortage_risks",
        )}
        data["future_plans"] = {
            "count": len(plans),
            "by_status": [
                {"status": status, "count": sum(plan.get("demand_status") == status for plan in plans),
                 "quantity": sum(plan.get("planned_qty", 0) or 0 for plan in plans
                                 if plan.get("demand_status") == status)}
                for status in ("confirmed", "planned")
            ],
            "next_plans": [{key: plan.get(key) for key in (
                "planned_completion_date", "planned_qty", "unit", "product_id",
                "product_name", "demand_status",
            )} for plan in sorted(plans, key=lambda row: row.get("planned_completion_date") or "9999")[:12]],
        }
    elif area == "inventory" and isinstance(data, list):
        data = [{**{key: row.get(key) for key in (
            "material_id", "material_name", "unit", "available_qty", "safety_stock_qty",
            "safety_shortage_qty", "open_purchase_orders", "expected_receipts", "lead_days",
        )}, "scenarios": {name: {key: scenario.get(key) for key in (
            "first_shortage", "maximum_shortage_qty", "purchase_required_qty",
            "purchase_basis", "assumption",
            # 자재별 부족 전망 그래프의 원본 — {date, balance} 최대 ~14점/시나리오.
            "trajectory",
        )} for name, scenario in row.get("scenarios", {}).items()}} for row in data]
        for row in data:
            lead = row.get("lead_days")
            for scenario in row["scenarios"].values():
                first = scenario.get("first_shortage")
                shortage_date = first.get("date") if isinstance(first, dict) else None
                normal_date = None
                days_remaining = None
                if lead is not None and shortage_date:
                    normal_date = (date.fromisoformat(shortage_date) - timedelta(days=int(lead))).isoformat()
                    days_remaining = (date.fromisoformat(normal_date) - date.fromisoformat(as_of)).days
                scenario["procurement_timing"] = {
                    "lead_days": lead, "first_shortage_date": shortage_date,
                    "normal_order_needed_by": normal_date, "days_until_order_needed": days_remaining,
                    "deadline_passed": days_remaining < 0 if days_remaining is not None else None,
                    "days_overdue": abs(days_remaining) if days_remaining is not None and days_remaining < 0 else 0 if days_remaining is not None else None,
                    "day_basis": "calendar arithmetic; source lead-day convention not specified" if lead is not None else None,
                }
    elif area == "liquidity" and data:
        data = {key: data.get(key) for key in ("receivables", "payables", "loans", "balance_sheet")}
        for side in ("receivables", "payables"):
            section = data.get(side)
            if section:
                section["items"] = [
                    {key: item.get(key) for key in (
                        "id", "counterparty_name", "currency", "remaining_amount",
                        "due_date", "status", "aging_bucket",
                    )} for item in section.get("items", [])
                ]
    return _evidence(area, data, meta, as_of)


def _profile_keywords(profile):
    keywords = set()
    for field in ("products", "key_customers", "raw_materials",
                  "interest_areas", "risk_concerns"):
        value = profile.get(field)
        for item in (value if isinstance(value, (list, tuple)) else [value]):
            text = str(item or "").strip()
            if len(text) >= 2:
                keywords.add(text)
    return keywords


def _event_profile_hits(event, keywords):
    analysis = event.get("analysis") or {}
    haystack = " ".join(str(part) for part in [
        event.get("title") or "",
        *[row.get("name") for row in analysis.get("entities") or []],
        *[row.get("name") for impact in analysis.get("expected_impacts") or []
          for row in impact.get("affected_entities") or []],
        *(analysis.get("products_technologies_commodities") or []),
    ]).casefold()
    return sorted({k for k in keywords if k.casefold() in haystack})


def _finance_event_tier(event, strong_hits, company_industries):
    """Finance 제공 필드만 사용하는 단순 관련성 분류. 0이 가장 관련이 높다."""
    analysis = event.get("analysis") or {}
    industry_relations = [item for impact in analysis.get("expected_impacts") or []
                          for item in impact.get("industry_impacts") or []]
    direct_industry = any(item.get("industry_id") in company_industries
                          and item.get("relationship") == "direct" for item in industry_relations)
    related_industry = direct_industry or bool(
        set(analysis.get("industry_ids") or []) & company_industries) or any(
        item.get("industry_id") in company_industries for item in industry_relations)
    official = event.get("event_type") == "official_document"
    if strong_hits or direct_industry or (official and related_industry):
        return 0
    if related_industry or official:
        return 1
    return 2


def _slim_finance_event(event):
    """그룹 요약·구조화 분석만 유지하고 기사 스니펫·해시·중복 출처 상세는 제외한다."""
    analysis = event.get("analysis") or {}
    rep = event.get("representative_article") or {}
    return {
        "evidence_id": f"finance_event:{event.get('event_id')}",
        "event_id": event.get("event_id"),
        "event_type": event.get("event_type"),
        "title": event.get("title"),
        "event_date": event.get("event_date"),
        "event_date_basis": event.get("event_date_basis"),
        "official_url": event.get("official_url"),
        "representative_source": ({key: rep.get(key) for key in (
            "document_id", "source_id", "title", "source", "published_at", "url")}
            if rep else None),
        "source_ids": event.get("source_ids"),
        "source_periods": event.get("source_periods"),
        "analysis": {key: analysis.get(key) for key in (
            "observed_facts", "entities", "industry_ids", "countries_regions",
            "products_technologies_commodities", "supply_chain_relations",
            "expected_impacts", "unresolved_fields", "program_implementation_periods")},
    }


def _select_finance_events(events, company_context, as_of):
    """event_id 중복·미래 사건을 제외하고 바이트 예산까지 관련성 순으로 선별한다."""
    profile = company_context.get("company") or {}
    industries = set((company_context.get("template") or {}).get("analysis_areas") or [])
    keywords = _profile_keywords(profile)
    seen, prepared = set(), []
    for event in events or []:
        event_id = event.get("event_id")
        if not event_id or event_id in seen:
            continue
        event_date = (event.get("event_date") or "")[:10]
        if event_date and event_date > as_of:
            continue
        seen.add(event_id)
        hits = _event_profile_hits(event, keywords)
        prepared.append((_finance_event_tier(event, hits, industries), event, hits))
    prepared.sort(key=lambda row: row[1].get("event_date") or "", reverse=True)
    prepared.sort(key=lambda row: row[0])
    selected, used, dropped = [], 0, 0
    for tier, event, hits in prepared:
        slim = _slim_finance_event(event)
        slim["company_relevance"] = {"tier": tier, "matched_profile_terms": hits}
        size = len(json.dumps(slim, ensure_ascii=False, default=str).encode("utf-8"))
        if selected and used + size > FINANCE_EVENT_BUDGET_BYTES:
            dropped += 1
            continue
        used += size
        selected.append(slim)
    return selected, len(prepared), dropped, used


def adopted_decisions(db, company_id, limit=20):
    """기업의 채택(수용)된 의사결정과 후속 조치 상태 — 신규 AI 분석 Context용 읽기 전용 목록.

    채택 ≠ 실행 완료: 후속 조치 상태만 실제 진행을 나타낸다.
    """
    from ..models import Decision, FollowUp
    rows = db.query(Decision).filter(Decision.company_id == company_id,
                                     Decision.deleted_at.is_(None),
                                     Decision.decision == "수용") \
        .order_by(Decision.created_at.desc(), Decision.id.desc()).limit(limit).all()
    items = []
    for d in rows:
        follow_ups = db.query(FollowUp).filter_by(company_id=company_id, decision_id=d.id) \
            .order_by(FollowUp.id).all()
        items.append({
            "decision_id": d.id, "title": d.title, "status": d.status,
            "assignee": d.assignee, "due_date": d.due_date,
            "created_at": d.created_at.isoformat() if d.created_at else None,
            "updated_at": d.updated_at.isoformat() if d.updated_at else None,
            "links": {"analysis_result_id": d.analysis_result_id, "strategy_id": d.strategy_id,
                      "meeting_id": d.meeting_id, "simulation_id": d.simulation_id},
            "follow_ups": [{"title": f.title, "status": f.status, "due_date": f.due_date,
                            "result": f.result} for f in follow_ups],
        })
    return {"generated_at": datetime.utcnow().isoformat() + "Z",
            "scope": ("실제 채택(수용)된 의사결정만 — 검토 대기·보류·기각 안건은 확정 전략이 아니다. "
                      "status는 처리 상태(검토 대기/검토 중/진행 중/처리 완료)이고 "
                      "follow_ups의 status·result만 실제 실행 진행·성과를 나타낸다. "
                      "이미 채택된 사실이나 실행 상태를 임의로 변경하지 않는다."),
            "decision_count": len(items), "items": items}


def build_ai_analysis_context(company_context, summary, finance_available=True,
                              management_decisions=None):
    """기존 계산값만 인용하고 원본 ERP 행과 Finance 전체 카탈로그는 포함하지 않는다."""
    as_of = summary["as_of"]
    profile = company_context["company"]
    external = summary.get("external_environment") or {}
    external_view = build_external_environment_view(
        summary, profile, load_series=False, selected_group=None,
    )
    evidence = {
        area: _compact_section(area, summary.get(area), as_of)
        for area in INTERNAL_AREAS
    }
    evidence["external_environment"] = {
        "id": f"external_environment:{as_of}:Finance",
        "value": {
            "status": external.get("status", "unavailable") if finance_available else "unavailable",
            "indicators": [{
                **{key: item.get(key) for key in (
                    "id", "name", "value", "unit", "observation_date",
                    "previous_value", "previous_observation_date", "frequency", "source", "status",
                )},
                "change_percent": (
                    (float(item["value"]) / abs(float(item["previous_value"])) - 1) * 100
                    if item.get("value") is not None and item.get("previous_value") not in (None, 0) else None
                ),
                "group": item.get("group"),
                "interpretation_status": "source_definition_unverified"
                    if item.get("id") == "NGDPRXDCCNA" else "catalog_metadata",
                "interpretation_limit": "원천 빈도·가격 기준 확인 전 실질·명목 GDP로 해석하지 않음"
                    if item.get("id") == "NGDPRXDCCNA" else None,
            } for item in external_view["series"]],
            "trade": {
                **{key: external_view["trade"].get(key) for key in ("status", "selection", "reason")},
                "options": [{key: item.get(key) for key in (
                    "indicator_id", "hs_code", "item_name", "country_code",
                    "country_name", "measure", "measure_label", "unit",
                    "observation_date", "value", "value_status",
                )} for item in external_view["trade"].get("options", [])],
            },
            "impacts": external_view["impacts"],
            "limitations": external.get("limitations", []),
            "news": {"status": "not_connected", "source": None},
            "disclosures": {"status": "not_connected", "source": None},
            "economic_policy": {"status": "not_connected", "source": None},
        },
        "unit": None, "period": as_of, "source": ["EXTERNAL"],
        "source_ref": "Finance API selected catalog and existing integrated calculations",
        "observation_type": "observed_and_calculated",
        "generated_data": None,
        "status": external.get("status", "unavailable") if finance_available else "unavailable",
    }
    evidence["scenario_reference_registry"] = _scenario_reference_registry(evidence)
    erp_src = summary.get("erp_source") or {}
    risk_items = summary.get("detected_risks")
    if risk_items is None:
        from .analysis_engine import _management_risk_candidates
        risk_items = _management_risk_candidates(summary)
    risk_applicable = (erp_src.get("provider") == "demo_erp"
                       and erp_src.get("generated_data") is True
                       and erp_src.get("selected_source") == "demo")
    evidence["detected_risks"] = {
        "id": f"detected_risks:{as_of}:{'ERP' if risk_applicable else 'unassessed'}",
        "value": {
            "status": "available" if risk_applicable else "unavailable",
            "count": len(risk_items),
            "analysis_as_of": as_of,
            "erp_snapshot_as_of": summary.get("erp_snapshot_as_of"),
            "items": [{key: candidate.get(key) for key in (
                "related_type", "severity", "category", "subject",
                "expected_date", "scenario_key", "scenario", "evidence", "screen",
            )} for candidate in risk_items],
            "evaluation_basis": ("대시보드·알림 센터와 동일한 최신 평가 결과 — "
                                 "알림 읽음·확인 상태와 무관하며 과거 알림 이력은 포함하지 않음"),
        },
        "unit": None, "period": as_of,
        "source": ["ERP"] if risk_applicable else ["UNKNOWN"],
        "source_ref": "management-analysis summary detected_risks",
        "observation_type": "calculated",
        "generated_data": erp_src.get("generated_data") if risk_applicable else None,
        "status": "available" if risk_applicable else "unavailable",
        "limitations": [] if risk_applicable else [
            "이 ERP 출처에서는 위험 평가가 활성화되지 않았습니다."],
    }
    finance_news = external.get("news_analysis") or {"status": "unavailable", "events": []}
    finance_events, candidate_count, dropped_count, selected_bytes = _select_finance_events(
        finance_news.get("events", []), company_context, as_of)
    evidence["finance_event_analysis"] = {
        "id": f"finance_event_analysis:{as_of}:Finance",
        "value": {"status": finance_news.get("status", "unavailable"),
                  "candidate_count": candidate_count,
                  "count": len(finance_events),
                  "dropped_count": dropped_count,
                  "selection_bytes": selected_bytes,
                  "byte_budget": FINANCE_EVENT_BUDGET_BYTES,
                  "events": finance_events},
        "unit": None, "period": {"end": as_of}, "source": ["Finance"],
        "source_ref": "GET /api/news-sns/industry-trends/external-environment-analysis",
        "observation_type": "preanalyzed_event_results", "generated_data": False,
        "status": finance_news.get("status", "unavailable"), "limitations": [],
    }
    event_types = [event.get("event_type") for event in finance_events]
    source_status = {
        "news": {"status": "partially_connected" if "news_event" in event_types else "not_separately_identified",
                 "event_count": event_types.count("news_event")},
        # Finance's official_document category includes more than company disclosures.
        "official_documents": {"status": "partially_connected" if "official_document" in event_types else "not_connected",
                               "event_count": event_types.count("official_document"),
                               "subtype_status": "not_identified"},
        "economic_policy": {"status": "partially_connected" if any(t in {"economic_policy", "policy_release"} for t in event_types) else "not_separately_identified_in_event_feed",
                            "event_count": sum(t in {"economic_policy", "policy_release"} for t in event_types)},
    }
    evidence["external_environment"]["value"].update(source_status)
    settings = company_context["settings"]
    erp_source = summary.get("erp_source") or {}
    identity = {
        "company_id": company_context["company_id"], "as_of": as_of,
        "erp_snapshot_as_of": summary.get("erp_snapshot_as_of"),
        "settings_revision": sha256(json.dumps(settings, sort_keys=True, default=str).encode()).hexdigest(),
        "data_version": erp_source.get("version"),
        "erp_provider": erp_source.get("provider"),
        "erp_snapshot_id": erp_source.get("snapshot_id"),
    }
    result = {
        "contract_version": CONTEXT_VERSION,
        **identity,
        "company": deepcopy(profile),
        "goals": settings.get("goals", {}),
        "risk_thresholds": settings.get("risk_thresholds", {}),
        "kpi_registry": company_context.get("kpi_registry", []),
        "external_ai_allowed": profile.get("allow_external_ai") is True
            and settings.get("data_preferences", {}).get("allow_external_ai", True) is True,
        "evidence": evidence,
        # 이전에 실제 채택(수용)된 경영진 의사결정 — 재검토 권고는 가능하나
        # 채택 사실·실행 상태를 임의로 바꾸지 않는다. 분석 생성 시점 스냅샷.
        "management_decisions": management_decisions,
        "erp_source": deepcopy(erp_source),
        # 지표별 ERP 분석 지원 상태 — 실제 수신 데이터의 필수 필드 검증 결과.
        # AI는 supported=True인 지표의 실제 집계 수치만 인용할 수 있고,
        # supported=False인 지표는 수치를 추정·생성하지 말고 미확보 사유를 안내해야 한다.
        "erp_indicator_support": deepcopy((summary.get("erp_integration") or {}).get("indicator_support")),
        "known_unintegrated_sources": source_status,
        "limitations": summary.get("limitations", []),
    }
    result["context_id"] = sha256(json.dumps(identity, sort_keys=True, default=str).encode()).hexdigest()
    return result


def _scenario_reference_registry(evidence):
    registry = []
    cash = evidence.get("cash_flow", {})
    for name, item in (cash.get("value") or {}).items():
        if name not in {"confirmed", "base", "investment"}:
            continue
        registry.append({"ref_id": f"cash_flow.{name}", "analysis_area": "cash_flow",
                         "scenario_name": name, "meaning": item.get("assumption"),
                         "evidence_id": cash.get("id")})
    external = evidence.get("external_environment", {}).get("value", {})
    fx = ((external.get("impacts") or {}).get("cash_flow_with_fx") or {})
    for family, family_data in fx.items():
        for scenario, scenario_data in ((family_data or {}).get("scenarios") or {}).items():
            registry.append({"ref_id": f"cash_flow_with_fx.{family}.scenarios.{scenario}",
                             "analysis_area": "foreign_exchange_cash_flow",
                             "scenario_name": scenario, "meaning": scenario_data.get("exchange_rate_assumption"),
                             "evidence_id": evidence.get("external_environment", {}).get("id")})
    inventory = evidence.get("inventory", {})
    names = sorted({name for item in (inventory.get("value") or [])
                    for name in (item.get("scenarios") or {})})
    for name in names:
        registry.append({"ref_id": f"inventory.{name}", "analysis_area": "inventory",
                         "scenario_name": name, "meaning": "재고 및 부족 전망 집계 시나리오",
                         "evidence_id": inventory.get("id")})
    return registry
