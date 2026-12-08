"""기존 분석 결과를 후속 AI 소비용 소형 근거 Context로 투영한다."""
from copy import deepcopy
from datetime import date, timedelta
from hashlib import sha256
import json

from .external_environment_analysis import build_external_environment_view
from .erp_demo_provider import VersionedDemoERPProvider

CONTEXT_VERSION = "7-5-A.2"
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


def build_ai_analysis_context(company_context, summary, finance_available=True):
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
    finance_news = external.get("news_analysis") or {"status": "unavailable", "events": []}
    finance_events = []
    for event in finance_news.get("events", []):
        event_date = (event.get("event_date") or "")[:10]
        if event_date and event_date > as_of:
            continue
        finance_events.append({"evidence_id": f"finance_event:{event.get('event_id')}", **event})
    evidence["finance_event_analysis"] = {
        "id": f"finance_event_analysis:{as_of}:Finance",
        "value": {"status": finance_news.get("status", "unavailable"),
                  "count": len(finance_events), "events": finance_events},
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
    package = VersionedDemoERPProvider().manifest
    identity = {
        "company_id": company_context["company_id"], "as_of": as_of,
        "erp_snapshot_as_of": summary.get("erp_snapshot_as_of"),
        "settings_revision": sha256(json.dumps(settings, sort_keys=True, default=str).encode()).hexdigest(),
        "data_version": package.get("version"),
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
