from datetime import date
from decimal import Decimal


def _d(value):
    return Decimal(str(value or 0))


def _metric(value, unit, status, source, generated, basis, **extra):
    return {"value": value, "unit": unit, "status": status, "source": source,
            "generated_data": generated, "calculation_basis": basis, **extra}


def integrated_impact_analysis(grouped, as_of, exchange_rate, cash_flow, foreign_exposure, inventory, minimum_operating_cash=None, related_indicators=None):
    rate_value = exchange_rate.get("value") if exchange_rate else None
    rate = _d(rate_value) if rate_value is not None else None
    rates = {}
    if rate is not None:
        for shock in (Decimal("-0.10"), Decimal("-0.05"), Decimal(0), Decimal("0.05"), Decimal("0.10")):
            rates[f"{int(shock * 100):+d}%"] = rate * (1 + shock)
    exposures = grouped.get("foreign_exposures", [])
    fx_rows = []
    for row in exposures:
        currency = row.get("contract_currency")
        amount = _d(row.get("amount_contract_currency"))
        usable_rate = rate if currency == "USD" else None
        fx_rows.append({**row, "reference_rate": str(usable_rate) if usable_rate is not None else None,
                        "reference_krw": float(amount * usable_rate) if usable_rate is not None else None,
                        "rate_status": exchange_rate.get("status") if usable_rate is not None and exchange_rate else "unavailable",
                        "rate_observed_at": exchange_rate.get("observed_at") if usable_rate is not None and exchange_rate else None,
                        "valuation_kind": "stale_observation_reference_scenario" if usable_rate is not None and exchange_rate and exchange_rate.get("status") == "stale" else "observation_reference"})
    fx_sensitivity = []
    for label, scenario_rate in rates.items():
        by_currency = {}
        for row in fx_rows:
            currency = row["contract_currency"]
            if currency != "USD":
                continue
            item = by_currency.setdefault(currency, {"receivable_krw": Decimal(0), "payable_krw": Decimal(0),
                                                       "planned_receivable_krw": Decimal(0), "planned_payable_krw": Decimal(0)})
            kind = row.get("exposure_type", "")
            side = "receivable" if "receivable" in kind or kind == "unshipped_confirmed_order" else "payable"
            is_planned = "planned" in row.get("status", "")
            key = ("planned_" if is_planned else "") + side + "_krw"
            item[key] += _d(row.get("amount_contract_currency")) * scenario_rate
        fx_sensitivity.append({"scenario": label, "rate": float(scenario_rate), "currency_pair": "USD/KRW",
                               "unit": "KRW per USD", "by_currency": {c: {k: float(v) for k, v in vals.items()} for c, vals in by_currency.items()},
                               "assumption": "Observed Finance rate held constant then varied; not a future FX forecast."})

    cash_scenarios = {}
    existing_events = grouped.get("cash_flow_events", [])
    existing_sources = {str(e.get("source_id")) for e in existing_events if e.get("source_id")}
    for scenario in ("confirmed", "base"):
        original = cash_flow.get(scenario, {}).get("value") if cash_flow else None
        if not original:
            cash_scenarios[scenario] = {"status": "unavailable", "scenarios": {}, "limitations": ["KRW cash forecast unavailable"]}
            continue
        scenario_results = {}
        for rate_label, scenario_rate in (rates or {"unavailable": None}).items():
            daily = [dict(point) for point in original.get("daily", [])]
            weekly_flows = [dict(point) for point in original.get("weekly_flows", [])]
            by_day = {p["date"]: p for p in daily}
            skipped = []
            included = []
            for row in fx_rows:
                is_planned = "planned" in row.get("status", "")
                if scenario == "confirmed" and is_planned:
                    continue
                if row.get("included_in_krw_cash_forecast") is True:
                    skipped.append(row.get("exposure_id")); continue
                source_ref = row.get("source_order_id") or row.get("purchase_order_id")
                if source_ref and source_ref in existing_sources:
                    skipped.append(row.get("exposure_id")); continue
                if row.get("contract_currency") != "USD" or scenario_rate is None:
                    continue
                settlement = row.get("expected_settlement_date")
                if not settlement or settlement not in by_day:
                    continue
                kind = row.get("exposure_type", "")
                side = "receivable" if "receivable" in kind or kind == "unshipped_confirmed_order" else "payable"
                delta = float(_d(row.get("amount_contract_currency")) * scenario_rate) * (1 if side == "receivable" else -1)
                for point in daily:
                    if point["date"] >= settlement:
                        point["balance"] += delta
                if weekly_flows:
                    week_index = ((date.fromisoformat(settlement) - date.fromisoformat(daily[0]["date"])).days - 1) // 7
                    if 0 <= week_index < len(weekly_flows):
                        field = "inflow" if side == "receivable" else "outflow"
                        weekly_flows[week_index][field] += abs(delta)
                        weekly_flows[week_index]["net"] = weekly_flows[week_index]["inflow"] - weekly_flows[week_index]["outflow"]
                included.append(row.get("exposure_id"))
            low = min((p["balance"] for p in daily), default=None)
            minimum_cash = _d(minimum_operating_cash)
            scenario_results[rate_label] = {"status": "partial" if included else "unavailable", "daily": daily,
                                            "minimum_balance": low,
                                            "weekly": [daily[min(w * 7 - 1, len(daily) - 1)] for w in range(1, 14)],
                                            "weekly_flows": weekly_flows,
                                            "first_cash_shortage": next((p["date"] for p in daily if p["balance"] < 0), None),
                                            "first_below_minimum": next((p["date"] for p in daily if p["balance"] < minimum_cash), None),
                                            "required_liquidity": max(0, float(minimum_cash) - low) if low is not None else None,
                                            "fx_exposure_ids_included": included, "duplicate_exposures_skipped": skipped,
                                            "exchange_rate_assumption": "Observed reference rate held constant; scenario rate is not a future FX forecast."}
        cash_scenarios[scenario] = {"status": "partial" if rates else "unavailable", "scenarios": scenario_results,
                                    "limitations": ["Reference conversion is not a future FX forecast.", "Unconverted currencies are excluded and make the scenario partial."]}

    loans = grouped.get("loan_contracts", [])
    debt_schedules = grouped.get("debt_schedules", [])
    interest = []
    for loan in loans:
        fixed = "fixed" in str(loan.get("rate_type", "")).casefold()
        schedule = [x for x in debt_schedules if x.get("loan_id") == loan.get("loan_id")]
        interest.append({"loan_id": loan.get("loan_id"), "rate_type": loan.get("rate_type"),
                         "annual_rate_pct": loan.get("annual_rate_pct"), "outstanding_principal": loan.get("outstanding_principal"),
                         "currency": loan.get("currency"), "scheduled_interest": sum(_d(x.get("interest_due")) for x in schedule),
                         "scheduled_interest_unit": loan.get("currency"),
                         "market_rate_shock_impact": 0 if fixed else None,
                         "status": "available" if fixed else "insufficient_data",
                         "reason": "Fixed contract rate; market-rate change does not reprice this loan." if fixed else "Reference rate, spread, repricing rule, and reset date are missing."})

    price_sensitivities = []
    for material in inventory or []:
        history = material.get("purchase_price_history") or []
        krw_history = [row for row in history if str(row.get("currency") or "").upper() == "KRW"]
        price_row = (krw_history or history)[-1] if history else {}
        unit_price = price_row.get("unit_price")
        need = (material.get("scenarios") or {}).get("all_planned", {}).get("purchase_required_qty")
        if need is None:
            need = (material.get("scenarios") or {}).get("confirmed", {}).get("purchase_required_qty")
        if unit_price is None or need is None:
            continue
        base_cost = _d(unit_price) * _d(need)
        currency = str(price_row.get("currency") or "currency_unavailable").upper()
        price_sensitivities.append({"material_id": material.get("material_id"), "unit": material.get("purchase_unit"),
                                    "quantity": need, "reference_unit_price": unit_price,
                                    "reference_cost": float(base_cost), "currency": currency,
                                    "reference_observation_date": price_row.get("date") or price_row.get("order_date"),
                                    "reference_purchase_order_id": price_row.get("purchase_order_id"),
                                    "scenarios": [{"change_pct": pct, "cost": float(base_cost * (1 + _d(pct) / 100)),
                                                    "delta_krw": float(base_cost * _d(pct) / 100) if currency == "KRW" else None,
                                                    "delta_contract_currency": float(base_cost * _d(pct) / 100)} for pct in (-10, 0, 10)],
                                    "status": "partial", "price_basis": "latest stored ERP demo purchase price; not linked to external spot-price movement",
                                    "source_ref": material.get("material_id")})

    macro_trends = []
    for item in (related_indicators or []):
        previous = item.get("previous_value")
        value = item.get("value")
        change = ((float(value) - float(previous)) / abs(float(previous)) * 100
                  if value is not None and previous not in (None, 0, "0") else None)
        macro_trends.append({"id": item.get("id"), "value": value, "unit": item.get("unit"),
                             "observation_date": item.get("observation_date"), "frequency": item.get("frequency"),
                             "source": item.get("source"), "status": item.get("status"),
                             "change_from_previous_pct": change, "change_type": "period_over_period_level_change",
                             "relatedness": item.get("relatedness"), "generated_data": False})
    return {"status": "partial", "as_of": as_of, "source": ["ERP", "EXTERNAL"], "generated_data": True,
            "fx": {"status": "partial" if fx_rows else "unavailable", "currency_pair": "USD/KRW" if rate is not None else None,
                   "exchange_rate": exchange_rate, "exposures": fx_rows, "sensitivity": fx_sensitivity,
                   "hedge_effect": "not_calculated; hedge status unknown"},
            "cash_flow_with_fx": cash_scenarios,
            "interest_rate_impact": {"status": "partial" if interest else "unavailable", "loans": interest,
                                      "market_rate_indices": ["KR_GOV_3Y", "KR_GOV_10Y", "KR_POLICY_RATE"],
                                      "limitations": ["Market indices are not substituted for contract borrowing rates."]},
            "purchase_cost_sensitivity": {"status": "partial" if price_sensitivities else "unavailable",
                                          "materials": price_sensitivities,
                                          "external_price_link": "not_available; no direct material price contract/index linkage"},
            "macro_trends": {"status": "partial" if macro_trends else "unavailable", "indicators": macro_trends,
                             "growth_forecast": None, "limitations": ["Index level changes are not growth rates; no company revenue/order forecast is inferred."]}}
