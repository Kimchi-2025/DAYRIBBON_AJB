"""Build a compact, profile-specific view over the shared management summary."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from .finance_market_provider import FinanceMarketProvider


GROUPS = {
    "fx": {"USD_KRW", "CNY_KRW", "JPY100_KRW", "EUR_KRW", "VND100_KRW"},
    "materials": {"PCOPPUSDM", "PALUMUSDM", "WTI_FRED", "BRENT_FRED"},
    "rates": {"KR_POLICY_RATE", "KR_CORPORATE_LOAN_RATE", "KR_SME_LOAN_RATE", "KR_GOV_3Y", "KR_GOV_10Y"},
    "global": {"GDPC1", "NGDPRXDCCNA", "JPNRGDPEXP", "CLVMNACSCAB1GQDE", "MKTGDPVNA646NWDB",
               "FPCPITOTLZGCHN", "FPCPITOTLZGJPN", "FPCPITOTLZGVNM", "CP0000DEM086NEST"},
    "semiconductor": {"KOSIS_SEMI_PRODUCTION_INDEX", "KOSIS_SEMI_PRODUCTION_INDEX_SA",
                       "KOSIS_SEMI_SHIPMENT_INDEX", "KOSIS_SEMI_SHIPMENT_INDEX_SA",
                       "KOSIS_SEMI_INVENTORY_INDEX", "KOSIS_SEMI_INVENTORY_INDEX_SA",
                       "KOSIS_SEMI_CAPEX_PLAN", "KOSIS_ICT_CAPEX_INDEX", "KOSIS_ICT_CAPEX_INDEX_SA"},
    "trade": {"KOSIS_SEMI_EXPORT_AF11100000", "KOSIS_SEMI_EXPORT_AF11111000", "KOSIS_SEMI_EXPORT_AF11112000",
              "KOSIS_SEMI_IMPORT_AF11100000", "KOSIS_SEMI_IMPORT_AF11111000", "KOSIS_SEMI_IMPORT_AF11112000"},
}

GROUP_LIMITS = {"fx": 3, "materials": 2, "rates": 2, "global": 2, "semiconductor": 4, "trade": 2}
PRIORITY = {
    "fx": ["USD_KRW", "CNY_KRW", "JPY100_KRW", "EUR_KRW", "VND100_KRW"],
    "materials": ["PCOPPUSDM", "PALUMUSDM", "WTI_FRED", "BRENT_FRED"],
    "rates": ["KR_SME_LOAN_RATE", "KR_CORPORATE_LOAN_RATE", "KR_POLICY_RATE", "KR_GOV_3Y", "KR_GOV_10Y"],
    "global": ["GDPC1", "NGDPRXDCCNA", "JPNRGDPEXP", "CLVMNACSCAB1GQDE", "MKTGDPVNA646NWDB",
               "FPCPITOTLZGCHN", "CP0000DEM086NEST"],
    "semiconductor": ["KOSIS_SEMI_PRODUCTION_INDEX_SA", "KOSIS_SEMI_SHIPMENT_INDEX_SA",
                       "KOSIS_SEMI_INVENTORY_INDEX_SA", "KOSIS_SEMI_CAPEX_PLAN"],
    "trade": ["KOSIS_SEMI_EXPORT_AF11100000", "KOSIS_SEMI_IMPORT_AF11100000"],
}


def _period_label(frequency):
    return {"daily": "직전 관측", "weekly": "전주", "monthly": "전월",
            "quarterly": "전분기", "annual": "전년"}.get(frequency, "직전 관측")


def _select_series_ids(selected, summary, selected_group=None):
    ids = {item.get("id") or item.get("indicator_id") for item in selected}
    foreign = (summary.get("foreign_exposure", {}).get("value") or {}).get("currencies", [])
    currencies = {str(item.get("currency", "")).upper() for item in foreign if item.get("currency")}
    currency_map = {"USD": "USD_KRW", "CNY": "CNY_KRW", "JPY": "JPY100_KRW",
                    "EUR": "EUR_KRW", "VND": "VND100_KRW"}
    result = []
    for group, priorities in PRIORITY.items():
        if selected_group and selected_group != "economy" and group != selected_group:
            continue
        if selected_group == "economy" and group not in {"global", "semiconductor"}:
            continue
        candidates = priorities
        if group == "fx" and currencies:
            candidates = [indicator for currency, indicator in currency_map.items() if currency in currencies]
        chosen = [indicator_id for indicator_id in candidates if indicator_id in ids][:GROUP_LIMITS[group]]
        result.extend((group, indicator_id) for indicator_id in chosen)
    return result


def _market_comparison(detail):
    points = detail.get("points") or []
    if len(points) < 2:
        return {"status": "insufficient_data", "period": _period_label(detail.get("frequency"))}
    current, previous = points[-1], points[-2]
    old, new = float(previous["value"]), float(current["value"])
    change = new - old
    return {"status": "available", "period": _period_label(detail.get("frequency")),
            "from_date": previous["time"], "to_date": current["time"],
            "previous_value": old, "change": change,
            "change_percent": change / abs(old) * 100 if old else None}


def _catalog_observation(meta):
    observed = meta.get("observation_date")
    previous = meta.get("previous_observation_date")
    value = meta.get("value")
    previous_value = meta.get("previous_value")
    latest = {"time": observed, "value": value} if observed and value is not None else None
    points = [{"time": previous, "value": previous_value}, latest] if (
        latest and previous and previous < observed and previous_value is not None
    ) else []
    return latest, _market_comparison({"points": points, "frequency": meta.get("frequency")})


def build_external_environment_view(summary, profile, provider=None, load_series=True, selected_group=None):
    provider = provider or FinanceMarketProvider()
    as_of = summary["as_of"]
    environment = summary.get("external_environment") or {}
    selected = environment.get("selected_indicators") or []
    catalog = {item.get("id") or item.get("indicator_id"): item for item in selected}
    chosen = _select_series_ids(selected, summary, selected_group)

    def indicator_view(group, indicator_id):
        meta = catalog.get(indicator_id) or {}
        latest, comparison = _catalog_observation(meta)
        detail = {}
        if load_series:
            frequency = meta.get("frequency")
            years = 5 if frequency in {"quarterly", "annual"} else 3 if frequency == "monthly" else 1
            start = (date.fromisoformat(as_of) - timedelta(days=365 * years)).isoformat()
            detail = provider.series(indicator_id, as_of, start=start)
            if detail.get("latest"):
                latest = detail["latest"]
                history_comparison = _market_comparison(detail)
                if history_comparison["status"] == "available":
                    comparison = history_comparison
            else:
                detail = {"history_status": detail["status"]}
        return {"points": [], "status": "unavailable", **meta, **detail,
                "latest": latest, "comparison": comparison, "id": indicator_id, "group": group,
                "name": meta.get("name") or meta.get("name_ko") or indicator_id,
                "selection_reason": meta.get("selection_basis") or (meta.get("relatedness") or {}).get("reason"),
                "relatedness": meta.get("relatedness") or {"classification": "indirect"}}

    trade = environment.get("trade_catalog") or {}
    if load_series or selected_group == "trade":
        with ThreadPoolExecutor(max_workers=min(6, max(1, len(chosen) + (selected_group == "trade")))) as pool:
            trade_job = pool.submit(provider.trade_catalog, profile, selection=trade.get("selection")) if selected_group == "trade" else None
            histories = list(pool.map(lambda pair: indicator_view(*pair), chosen))
            if trade_job:
                trade = trade_job.result()
    else:
        histories = [indicator_view(*pair) for pair in chosen]
    history_by_id = {item["id"]: item for item in histories}

    trade_options = [option for item in trade.get("items", []) for option in item.get("series_options", [])]
    explicit_hs = (trade.get("selection") or {}).get("hs_code_confidence") != "broad"
    trade_options = [item for item in trade_options if item.get("value_status") == "observed"]

    # Market prices are a reference scenario only. The ERP purchase price remains the cost basis.
    purchase_costs = (summary.get("integrated_impacts", {}).get("purchase_cost_sensitivity", {}).get("materials") or [])
    inventory_rows = summary.get("inventory", {}).get("value") or []
    material_impacts = []
    for cost in purchase_costs:
        material = next((row for row in inventory_rows if row.get("material_id") == cost.get("material_id")), {})
        name = str(material.get("material_name") or material.get("name") or "").casefold()
        market_id = "PCOPPUSDM" if any(term in name for term in ("동박", "구리", "copper")) else None
        history = history_by_id.get(market_id) if market_id else None
        comparison = history.get("comparison") if history else None
        if not comparison or comparison.get("change_percent") is None:
            continue
        market_change = comparison["change_percent"]
        base_cost = float(cost.get("reference_cost") or 0)
        scenarios = [{"assumed_pass_through_pct": pct,
                      "assumed_cost_change_krw": base_cost * market_change / 100 * pct / 100}
                     for pct in (0, 50, 100)]
        material_impacts.append({"material_id": cost.get("material_id"), "material_name": material.get("material_name"),
                                 "market_indicator_id": market_id, "market_change_percent": market_change,
                                 "erp_reference_cost_krw": base_cost, "scenarios": scenarios,
                                 "assumption": "원자재 시장 변동이 기업 구매단가에 0%/50%/100% 전가된다는 가정 시나리오이며 실제 전가율은 미확보"})

    loan_rows = (summary.get("liquidity", {}).get("value") or {}).get("loans", [])
    krw_principal = sum(float(row.get("outstanding_principal") or 0) for row in loan_rows
                        if str(row.get("currency") or "").upper() in {"KRW", "WON"})
    loan_rate = next((history_by_id[key] for key in ("KR_SME_LOAN_RATE", "KR_CORPORATE_LOAN_RATE")
                      if history_by_id.get(key) and history_by_id[key].get("latest")), None)
    refinancing = None
    if krw_principal and loan_rate:
        market_rate = float(loan_rate["latest"]["value"])
        refinancing = {"status": "available", "reference_rate_percent": market_rate,
                       "principal_krw": krw_principal,
                       "scenarios": [{"market_rate_change_pp": pp,
                                      "scenario_rate_percent": market_rate + pp,
                                      "annual_interest_change_krw": krw_principal * pp / 100}
                                     for pp in (-1, 0, 1)],
                       "assumption": "대출 원금 전체를 1년간 해당 시장금리로 신규 차입·차환하는 시나리오; 기존 고정금리 계약에는 적용하지 않음"}
    else:
        refinancing = {"status": "unavailable", "reason": "KRW 대출 잔액 또는 기업 대출시장 금리 관측값 미확보"}

    market_catalog = environment.get("market_catalog") or {}
    asset_count = len(market_catalog.get("assets", [])) if market_catalog.get("status") != "not_queried" else None
    catalog_count = len(environment.get("catalog", []))
    return {
        "company_id": summary["company_id"], "as_of": as_of,
        "company_profile": {key: profile.get(key) for key in ("industry", "sub_industry", "products", "raw_materials",
                                                               "export_countries", "import_countries", "external_indicator_ids")},
        "status": environment.get("status", "unavailable"),
        "source": {"provider": environment.get("provider", "Finance API"), "generated_data": False,
                   "indicator_catalog_count": catalog_count, "market_asset_count": asset_count,
                   "selected_indicator_count": len(selected), "series_loaded_count": len(histories) if load_series else 0,
                   "series_pending_count": 0 if load_series else len(histories), "history_deferred": not load_series},
        "series": histories,
        "headlines": [next((item for item in histories if item["group"] == group and item.get("latest")), None)
                      for group in ("fx", "materials", "rates", "global", "semiconductor", "trade")],
        "trade": {"status": trade.get("status", "unavailable"), "selection": trade.get("selection"),
                  "options": trade_options[:100], "options_truncated": len(trade_options) > 100,
                  "series_selection_required": not explicit_hs,
                  "reason": (trade.get("selection") or {}).get("hs_code_reason")},
        "impacts": {"fx": summary.get("integrated_impacts", {}).get("fx"),
                    "cash_flow_with_fx": summary.get("integrated_impacts", {}).get("cash_flow_with_fx"),
                    "material_market_scenarios": material_impacts,
                    "erp_purchase_cost_basis": purchase_costs,
                    "existing_loan_analysis": summary.get("integrated_impacts", {}).get("interest_rate_impact"),
                    "refinancing_scenario": refinancing,
                    "interpretation": "거시·산업 지표와 내부 KPI는 같은 화면에서 비교하며 직접 인과나 매출 예측으로 해석하지 않음"},
        "internal_reference": {key: summary.get(key) for key in
                               ("financial", "sales", "order_backlog", "foreign_exposure", "inventory", "production", "liquidity")},
        "limitations": environment.get("limitations", []),
    }
