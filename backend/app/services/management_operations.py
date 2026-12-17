"""ERP 원천에 기반한 구매·생산·외화 계산. 금액과 수량은 통화·단위별로 유지한다."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_CEILING
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class ExchangeRateInput:
    """후속 Finance 연동에서 전달할 관측값. 이 단계에서는 환산하지 않는다."""
    value: Decimal | None = None
    currency_pair: str | None = None
    as_of: str | None = None
    observed_at: str | None = None
    source: str | None = None
    status: str = "unavailable"


def _d(value):
    if value is None:
        raise ValueError("필수 수량이 없습니다")
    return Decimal(str(value))


def _n(value):
    return float(value)


def _ratio(a, b):
    return float(a / b * 100) if b else None


def inventory_analysis(g, as_of, snapshot_as_of=None):
    required = ("inventory", "materials", "bom", "purchase_orders", "receipts", "production_material_requirements", "production_plans", "order_lines", "orders")
    if any(k not in g for k in required):
        return None
    snapshot_date = snapshot_as_of or as_of
    analysis_dt = date.fromisoformat(as_of)
    snapshot_dt = date.fromisoformat(snapshot_date)
    if (analysis_dt - snapshot_dt).days not in (0, 1):
        raise ValueError("재고 스냅샷은 분석일 당일 또는 전일 마감만 지원합니다")
    materials = {x["material_id"]: x for x in g["materials"]}
    plans = {x["plan_id"]: x for x in g["production_plans"]}
    lines = {x["order_line_id"]: x for x in g["order_lines"]}
    orders = {x["order_id"]: x for x in g["orders"]}
    bom = {(x["product_id"], x["material_id"]): x for x in g["bom"]}
    end = (snapshot_dt + timedelta(days=91)).isoformat()
    results = []
    for stock in g["inventory"]:
        mid = stock["material_id"]
        if stock.get("as_of") != snapshot_date or mid not in materials:
            raise ValueError("재고 기준일 또는 자재 정보가 일치하지 않습니다")
        material = materials[mid]
        on_hand, reserved = _d(stock["on_hand_qty"]), _d(stock["reserved_qty"])
        available, safety = _d(stock["available_qty"]), _d(stock["safety_stock_qty"])
        if on_hand - reserved != available:
            raise ValueError("가용재고가 일치하지 않습니다")
        demands = [r for r in g["production_material_requirements"] if r["material_id"] == mid]
        for req in demands:
            plan = plans.get(req["plan_id"])
            entry = bom.get((req["product_id"], mid))
            if (not plan or not entry or req.get("unit") != stock["unit"] or entry.get("material_unit") != stock["unit"]
                    or _d(req["required_qty"]) != _d(plan["planned_qty"]) * _d(entry["usage_per_1000_products"]) / 1000
                    or not Decimal(0) <= _d(req.get("reserved_qty")) <= _d(req["required_qty"])):
                raise ValueError("BOM·계획·예약 수량이 일치하지 않습니다")
        if sum((_d(x.get("reserved_qty")) for x in demands), Decimal(0)) != reserved:
            raise ValueError("예약재고 연결 합계가 일치하지 않습니다")
        incoming = [r for r in g["receipts"] if r["material_id"] == mid and r.get("status") == "expected" and snapshot_date < r.get("expected_date", "") <= end]
        received_after_snapshot = [r for r in g["receipts"] if r["material_id"] == mid and r.get("status") == "received" and snapshot_date < r.get("received_date", "") <= end and r.get("received_qty") is not None]
        open_pos, prices = [], []
        for po in g["purchase_orders"]:
            if po.get("material_id") != mid or po.get("order_date", "") > as_of:
                continue
            received = sum((_d(r.get("received_qty", 0)) for r in g["receipts"] if r.get("purchase_order_id") == po["purchase_order_id"] and r.get("received_date", "9999") <= as_of), Decimal(0))
            remain = _d(po["ordered_qty"]) - received
            if remain < 0:
                raise ValueError("발주 잔량 오류")
            if remain and po.get("status") not in {"cancelled"}:
                open_pos.append({"purchase_order_id": po["purchase_order_id"], "remaining_qty": _n(remain), "unit": po["unit"], "expected_receipt_date": po.get("expected_receipt_date"), "supplier_id": po.get("supplier_id")})
            prices.append({"purchase_order_id": po["purchase_order_id"], "date": po["order_date"], "unit_price": po.get("unit_price"), "currency": po.get("currency"), "unit": po.get("unit")})
        scenarios = {}
        for scope in ("confirmed", "all_planned"):
            changes = defaultdict(Decimal)
            for receipt in incoming:
                changes[receipt["expected_date"]] += _d(receipt["expected_qty"])
            for receipt in received_after_snapshot:
                changes[receipt["received_date"]] += _d(receipt["received_qty"])
            selected = []
            for req in demands:
                plan = plans.get(req["plan_id"])
                if not plan or plan.get("linked_order_line_id") not in lines:
                    raise ValueError("생산계획 또는 주문 연결이 없습니다")
                line = lines[plan["linked_order_line_id"]]
                order = orders.get(line["order_id"])
                if not order:
                    raise ValueError("주문 연결이 없습니다")
                confirmed = order.get("confirmed") is True and bool(order.get("confirmation_date")) and order["confirmation_date"] <= as_of and order.get("status") != "cancelled"
                if scope == "confirmed" and not confirmed:
                    continue
                day = plan["week_start"]
                if snapshot_date < day <= end:
                    changes[day] -= _d(req["required_qty"])
                    selected.append((req, plan, order, confirmed))
            balance = on_hand
            first = None
            trajectory = []
            for day, change in sorted(changes.items()):
                balance += change
                trajectory.append({"date": day, "balance": _n(balance)})
                if balance < 0 and first is None:
                    first = {"date": day, "shortage_qty": _n(-balance)}
            shortage = max(Decimal(0), -min([on_hand] + [_d(x["balance"]) for x in trajectory]))
            shortage_dates = {x["date"] for x in trajectory if x["balance"] < 0}
            pack = _d(material["purchase_pack_size"])
            if pack <= 0 or material.get("purchase_pack_unit") != stock.get("unit"):
                raise ValueError("구매 단위 환산 정보 부족")
            purchase = (shortage / pack).to_integral_value(rounding=ROUND_CEILING) * pack
            impacts = [{"requirement_id": r["requirement_id"], "work_order_id": r["work_order_id"], "plan_id": p["plan_id"], "order_id": o["order_id"], "order_line_id": p["linked_order_line_id"], "demand_date": p["week_start"], "order_due_date": o.get("promised_delivery_date"), "demand_status": "confirmed" if c else "planned", "delay_days": None}
                       for r, p, o, c in selected if p["week_start"] in shortage_dates]
            safety_top_up = max(Decimal(0), safety - min([on_hand] + [_d(x["balance"]) for x in trajectory]))
            scenarios[scope] = {"demand_qty": _n(sum((_d(r["required_qty"]) for r, _, _, _ in selected), Decimal(0))), "trajectory": trajectory, "first_shortage": first, "maximum_shortage_qty": _n(shortage), "safety_stock_top_up_qty": _n(safety_top_up), "purchase_required_qty": _n(purchase), "purchase_basis": {"first_shortage_qty": first["shortage_qty"] if first else 0, "maximum_shortage_qty": _n(shortage), "safety_stock_top_up_qty": _n(safety_top_up), "unrounded_purchase_qty": _n(shortage), "pack_size": _n(pack), "rounded_purchase_qty": _n(purchase), "includes_safety_stock": False}, "affected_work_orders": impacts, "assumption": "현재고 전체를 해당 시나리오에 사용하며 다른 수요에 예약된 재고의 전용 제한은 반영하지 않음"}
        results.append({"analysis_as_of": as_of, "inventory_snapshot_as_of": snapshot_date, "forecast_from": (snapshot_dt + timedelta(days=1)).isoformat(), "forecast_to": end, "received_after_snapshot": received_after_snapshot, "material_id": mid, "material_name": material.get("material_name"), "unit": stock["unit"], "purchase_unit": material["purchase_pack_unit"], "pack_size": _n(_d(material["purchase_pack_size"])), "on_hand_qty": _n(on_hand), "reserved_qty": _n(reserved), "available_qty": _n(available), "safety_stock_qty": _n(safety), "safety_shortage_qty": _n(max(Decimal(0), safety-available)), "open_purchase_orders": open_pos, "expected_receipts": incoming, "purchase_price_history": prices, "supplier_id": material.get("supplier_id"), "lead_days": material.get("supplier_lead_days"), "historical_inventory_quality": "error" if any(_d(x.get("opening_qty")) < 0 for x in g.get("inventory_opening", []) if x.get("material_id") == mid) else "not_checked", "historical_inventory_restrictions": ["음수 기초재고: 과거 재고 회전율 등 산출에 사용하지 않음"] if any(_d(x.get("opening_qty")) < 0 for x in g.get("inventory_opening", []) if x.get("material_id") == mid) else [], "scenarios": scenarios})
    return results


def purchasing_analysis(g, as_of):
    if any(key not in g for key in ("purchase_orders", "receipts", "suppliers", "materials", "inventory")):
        return None
    suppliers = {row["supplier_id"]: row.get("supplier_name") for row in g["suppliers"]}
    orders = {row["purchase_order_id"]: row for row in g["purchase_orders"]}
    monthly, planned, supplier_totals, item_totals, schedule = defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal)
    for order in g["purchase_orders"]:
        if order.get("order_date", "9999") > as_of or order.get("status") == "cancelled":
            continue
        currency = order.get("currency")
        amount = order.get("amount_krw") if currency == "KRW" else order.get("amount_contract_currency")
        if amount is None or not currency:
            continue
        key = (order["order_date"][:7], currency)
        if order.get("status") == "planned":
            planned[key] += _d(amount)
        else:
            monthly[key] += _d(amount)
            supplier_totals[(order.get("supplier_id"), currency)] += _d(amount)
            item_totals[(order.get("material_id"), order.get("unit"), currency)] += _d(amount)
    for receipt in g["receipts"]:
        po = orders.get(receipt.get("purchase_order_id"))
        day = receipt.get("expected_date")
        if not po or receipt.get("status") != "expected" or not day or day <= as_of or po.get("status") != "confirmed":
            continue
        currency = po.get("currency")
        price = po.get("unit_price")
        if currency and price is not None and receipt.get("expected_qty") is not None:
            week = (date.fromisoformat(day) - timedelta(days=date.fromisoformat(day).weekday())).isoformat()
            schedule[(week, currency)] += _d(receipt["expected_qty"]) * _d(price)
    valuation = None
    if all(row.get("valuation_unit_cost_krw") is not None and row.get("on_hand_qty") is not None for row in g["inventory"]):
        valuation = float(sum((_d(row["valuation_unit_cost_krw"]) * _d(row["on_hand_qty"]) for row in g["inventory"]), Decimal(0)))
    return {
        "inventory_asset_krw": valuation,
        "monthly_purchases": [{"month": m, "currency": c, "amount": float(v)} for (m, c), v in sorted(monthly.items())],
        "planned_purchases": [{"month": m, "currency": c, "amount": float(v)} for (m, c), v in sorted(planned.items())],
        "supplier_purchases": [{"supplier_id": s, "supplier_name": suppliers.get(s), "currency": c, "amount": float(v)} for (s, c), v in sorted(supplier_totals.items())],
        "material_purchases": [{"material_id": m, "material_name": next((row.get("material_name") for row in g["materials"] if row["material_id"] == m), None), "unit": u, "currency": c, "amount": float(v)} for (m, u, c), v in sorted(item_totals.items())],
        "expected_receipts_weekly": [{"week_start": w, "currency": c, "amount": float(v)} for (w, c), v in sorted(schedule.items())],
        "assumption": "구매액은 발주 원천 금액, 재고자산은 기준일 현재고 × 원천 평가단가이며 통화를 합산하지 않음",
    }


def production_analysis(g, as_of):
    if any(key not in g for key in ("production_history", "equipment_utilization", "production_plans")):
        return None
    history = [row for row in g["production_history"] if row["period"] < as_of[:7]]
    quality_rows = [row for row in g.get("quality_records", []) if row["period"] < as_of[:7]]
    quality_by_key = {(row["period"], row["product_id"]): row for row in quality_rows}
    product_totals = defaultdict(lambda: defaultdict(Decimal))
    monthly_totals = defaultdict(lambda: defaultdict(Decimal))
    quality_fields = ("good_qty", "defect_qty", "rework_qty", "scrap_qty")
    for row in history:
        product, month, unit = row["product_id"], row["period"], row.get("unit")
        if _d(row["good_qty"]) + _d(row["defect_qty"]) != _d(row["produced_qty"]):
            raise ValueError("양품·불량과 생산량이 불일치합니다")
        q = quality_by_key.get((month, product))
        valid_quality = bool(q and _d(q["produced_qty"]) == _d(row["produced_qty"])
                             and _d(q["good_qty"]) + _d(q["defect_qty"]) == _d(q["produced_qty"]))
        for bucket in (product_totals[product], monthly_totals[(month, unit)]):
            bucket["planned_qty"] += _d(row["planned_qty"])
            bucket["produced_qty"] += _d(row["produced_qty"])
            bucket["record_count"] += 1
            if valid_quality:
                for field in quality_fields:
                    bucket[field] += _d(q.get(field, 0))
                bucket["quality_count"] += 1
    products = []
    for product, values in sorted(product_totals.items()):
        product_rows = [row for row in history if row["product_id"] == product]
        complete_quality = values["quality_count"] == values["record_count"]
        products.append({"product_id": product, "product_name": product_rows[0].get("product_name"),
                         "unit": product_rows[0].get("unit"), "period_from": min(r["period"] for r in product_rows),
                         "period_to": max(r["period"] for r in product_rows),
                         "planned_qty": _n(values["planned_qty"]), "produced_qty": _n(values["produced_qty"]),
                         "good_qty": _n(values["good_qty"]) if complete_quality else None,
                         "defect_qty": _n(values["defect_qty"]) if complete_quality else None,
                         "rework_qty": _n(values["rework_qty"]) if complete_quality else None,
                         "scrap_qty": _n(values["scrap_qty"]) if complete_quality else None,
                         "attainment_percent": _ratio(values["produced_qty"], values["planned_qty"]),
                         "yield_percent": _ratio(values["good_qty"], values["produced_qty"]) if complete_quality else None,
                         "defect_percent": _ratio(values["defect_qty"], values["produced_qty"]) if complete_quality else None,
                         "quality_status": "available" if complete_quality else "partial" if quality_rows else "unavailable"})
    monthly = []
    for (month, unit), values in sorted(monthly_totals.items()):
        complete_quality = values["quality_count"] == values["record_count"]
        monthly.append({"month": month, "unit": unit, "planned_qty": _n(values["planned_qty"]),
                        "produced_qty": _n(values["produced_qty"]),
                        "good_qty": _n(values["good_qty"]) if complete_quality else None,
                        "defect_qty": _n(values["defect_qty"]) if complete_quality else None,
                        "attainment_percent": _ratio(values["produced_qty"], values["planned_qty"]),
                        "yield_percent": _ratio(values["good_qty"], values["produced_qty"]) if complete_quality else None,
                        "defect_percent": _ratio(values["defect_qty"], values["produced_qty"]) if complete_quality else None,
                        "quality_status": "available" if complete_quality else "partial" if quality_rows else "unavailable"})
    equipment = [row for row in g["equipment_utilization"] if row["period"] < as_of[:7]]
    equipment_months = defaultdict(lambda: defaultdict(Decimal))
    equipment_totals = defaultdict(lambda: defaultdict(Decimal))
    for row in equipment:
        group = row.get("equipment_group") or "설비군 미확인"
        for bucket in (equipment_months[(row["period"], group)], equipment_totals[group]):
            for key in ("planned_hours", "run_hours", "downtime_hours"):
                bucket[key] += _d(row.get(key, 0))
    equipment_monthly = [{"month": month, "equipment_group": group, **{key: _n(v) for key, v in values.items()},
                          "utilization_percent": _ratio(values["run_hours"], values["planned_hours"])}
                         for (month, group), values in sorted(equipment_months.items())]
    equipment_groups = [{"equipment_group": group, **{key: _n(v) for key, v in values.items()},
                         "utilization_percent": _ratio(values["run_hours"], values["planned_hours"])}
                        for group, values in sorted(equipment_totals.items())]
    run = sum((_d(row["run_hours"]) for row in equipment), Decimal(0))
    planned_hours = sum((_d(row["planned_hours"]) for row in equipment), Decimal(0))
    lines = {line["order_line_id"]: line for line in g.get("order_lines", [])}
    orders = {order["order_id"]: order for order in g.get("orders", [])}
    future_plans = []
    for plan in sorted(g["production_plans"], key=lambda row: (row.get("week_start", ""), row.get("product_id", ""))):
        if plan.get("week_start", "") <= as_of:
            continue
        line = lines.get(plan.get("linked_order_line_id"), {})
        order = orders.get(line.get("order_id"), {})
        confirmed = (order.get("confirmed") is True and bool(order.get("confirmation_date"))
                     and order["confirmation_date"] <= as_of and order.get("status") != "cancelled")
        future_plans.append({"plan_id": plan["plan_id"], "product_id": plan["product_id"],
                             "product_name": plan.get("product_name"), "week_start": plan["week_start"],
                             "planned_completion_date": plan.get("planned_completion_date"),
                             "planned_qty": plan["planned_qty"], "unit": plan.get("unit"),
                             "work_order_id": plan["work_order_id"], "demand_status": "confirmed" if confirmed else "planned",
                             "scenario_status": plan.get("scenario_status")})
    latest_month = max((row["month"] for row in monthly), default=None)
    latest_completed = [row for row in monthly if row["month"] == latest_month]
    return {"products": products, "monthly": monthly, "latest_completed_month": latest_month,
            "latest_completed": latest_completed, "current_month": {"month": as_of[:7], "status": "unavailable",
            "reason": "진행 월의 월말 생산 실적은 원천에서 아직 확정되지 않음"},
            "quality_scope": "production_history와 quality_records의 제품·월별 생산수량이 일치하는 행만 계산",
            "quality_reason_analysis": None, "quality_reason_status": "unavailable",
            "future_plans": future_plans, "equipment_groups": equipment_groups,
            "equipment_monthly": equipment_monthly, "equipment_run_hours": _n(run) if equipment else None,
            "equipment_planned_hours": _n(planned_hours) if equipment else None,
            "equipment_utilization_percent": _ratio(run, planned_hours),
            "equipment_downtime_reasons": None, "maintenance_schedule": None,
            "capacity_comparison": None, "oee": None,
            "oee_status": "unavailable: 가용성 외 성능·품질 계산 원천 부족"}


def foreign_exposure_analysis(g, as_of, exchange_rate: ExchangeRateInput | None = None):
    if any(key not in g for key in ("foreign_exposures", "orders", "purchase_orders")):
        return None
    orders = {o["order_id"]: o for o in g["orders"]}
    purchases = {p["purchase_order_id"]: p for p in g["purchase_orders"]}
    receivables = {r.get("invoice_id"): r for r in g.get("receivables", [])}
    lines_by_order = defaultdict(list)
    for line in g.get("order_lines", []):
        lines_by_order[line.get("order_id")].append(line)
    totals = defaultdict(lambda: {"confirmed_receivable": Decimal(0), "planned_receivable": Decimal(0),
                                  "confirmed_unshipped_order": Decimal(0), "planned_unshipped_order": Decimal(0),
                                  "confirmed_payable": Decimal(0), "planned_payable": Decimal(0)})
    schedule = []
    weekly = defaultdict(Decimal)
    end = (date.fromisoformat(as_of) + timedelta(days=91)).isoformat()
    for row in g["foreign_exposures"]:
        kind = row.get("exposure_type", "")
        if kind in {"accounts_receivable", "contracted_receivable", "planned_receivable"}:
            side = "receivable"
        elif kind == "unshipped_confirmed_order":
            side = "unshipped_order"
        elif "payable" in kind:
            side = "payable"
        else:
            side = None
        if not side or not row.get("contract_currency"):
            raise ValueError("외화 계약 유형 또는 통화가 없습니다")
        status = "planned" if "planned" in row.get("status", "") else "confirmed" if "confirmed" in row.get("status", "") else None
        if status is None:
            raise ValueError("외화 계약 상태를 확인할 수 없습니다")
        amount = _d(row.get("amount_contract_currency"))
        currency = row["contract_currency"]
        if kind == "accounts_receivable":
            invoice = receivables.get(row.get("source_receivable_id"))
            order = orders.get(row.get("source_order_id"))
            if (not invoice or not order or invoice.get("source_order_id") != order["order_id"]
                    or invoice.get("currency") != currency or invoice.get("customer_id") != row.get("customer_id")
                    or _d(invoice.get("remaining_amount", 0)) != amount or amount <= 0):
                raise ValueError("외화 매출채권 원천 연결이 일치하지 않습니다")
        elif row.get("source_order_id"):
            order = orders.get(row["source_order_id"])
            if not order or order.get("currency") != currency or order.get("customer_id") != row.get("customer_id"):
                raise ValueError("외화 매출 계약 원천 연결이 일치하지 않습니다")
            if kind == "unshipped_confirmed_order":
                confirmed = order.get("confirmed") is True and bool(order.get("confirmation_date")) and order["confirmation_date"] <= as_of and order.get("status") != "cancelled"
                expected = sum((_d(line.get("remaining_qty", 0)) * _d(line.get("unit_price", 0)) for line in lines_by_order[order["order_id"]]), Decimal(0))
                if not confirmed or status != "confirmed" or expected != amount or amount <= 0:
                    raise ValueError("미납품 확정 주문 외화 잔액이 일치하지 않습니다")
            elif _d(order.get("total_amount")) != amount:
                raise ValueError("외화 매출 계약 금액이 일치하지 않습니다")
        elif row.get("purchase_order_id"):
            po = purchases.get(row["purchase_order_id"])
            if not po or po.get("currency") != currency or _d(po.get("amount_contract_currency")) != amount:
                raise ValueError("외화 구매 계약 원천 연결이 일치하지 않습니다")
        else:
            raise ValueError("외화 계약 원천 참조가 없습니다")
        totals[currency][status + "_" + side] += amount
        settlement = row.get("expected_settlement_date") or ""
        if as_of < settlement <= end:
            offset = (date.fromisoformat(settlement) - date.fromisoformat(as_of)).days
            weekly[(currency, (offset - 1) // 7 + 1, status, side)] += amount
        schedule.append({"exposure_id": row["exposure_id"], "exposure_type": kind, "currency": currency,
                         "amount": _n(amount), "side": side, "status": status,
                         "settlement_date": row.get("expected_settlement_date"),
                         "within_13_weeks": as_of < settlement <= end,
                         "source_order_id": row.get("source_order_id"),
                         "source_receivable_id": row.get("source_receivable_id"),
                         "purchase_order_id": row.get("purchase_order_id"),
                         "hedge_status": row.get("hedge_status")})
    summary = []
    for currency, values in sorted(totals.items()):
        summary.append({"currency": currency, **{k: _n(v) for k, v in values.items()},
                        "confirmed_gross_net": _n(values["confirmed_receivable"] - values["confirmed_payable"]),
                        "planned_gross_net": _n(values["planned_receivable"] - values["planned_payable"]),
                        "hedged_net": None})
    return {"currencies": summary, "settlements": schedule,
            "weekly_settlements": [{"currency": c, "week": w, "status": s, "side": side, "amount": _n(value)}
                                   for (c, w, s, side), value in sorted(weekly.items())],
            "exchange_rate_input": {**asdict(exchange_rate or ExchangeRateInput()),
                                    "value": str(exchange_rate.value) if exchange_rate and exchange_rate.value is not None else None},
            "exchange_rate_applied": False}


def liquidity_analysis(g, as_of):
    """Detail AR/AP, contract loans and the balance-sheet snapshot without recalculating cash forecasts."""
    if not any(key in g for key in ("receivables", "payables", "loan_contracts", "debt_schedules", "balance_sheet_supplement")):
        return None
    end = (date.fromisoformat(as_of) + timedelta(days=91)).isoformat()
    suppliers = {row.get("supplier_id"): row.get("supplier_name") for row in g.get("suppliers", [])}

    def schedule(rows, side):
        items, buckets, counterparties, totals = [], defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal)
        for row in rows:
            amount = _d(row.get("remaining_amount"))
            if amount <= 0 or row.get("status") in {"paid", "settled", "cancelled", "closed"}:
                continue
            confirmed = row.get("confirmed") is True
            status = "confirmed" if confirmed else "planned"
            due = row.get("due_date")
            days = (date.fromisoformat(due) - date.fromisoformat(as_of)).days if due else None
            if days is None:
                bucket = "date_unavailable"
            elif days < 0:
                bucket = "overdue"
            elif days <= 30:
                bucket = "0_30_days"
            elif days <= 60:
                bucket = "31_60_days"
            elif days <= 90:
                bucket = "61_90_days"
            else:
                bucket = "over_90_days"
            currency = row.get("currency") or "currency_unavailable"
            counterparty_id = row.get("customer_id") if side == "receivable" else row.get("supplier_id")
            counterparty_name = (row.get("customer_name") if side == "receivable" else suppliers.get(counterparty_id)) or counterparty_id
            totals[(currency, status)] += amount
            buckets[(currency, status, bucket)] += amount
            counterparties[(currency, status, counterparty_id, counterparty_name)] += amount
            items.append({"id": row.get("invoice_id") if side == "receivable" else row.get("bill_id"),
                          "counterparty_id": counterparty_id, "counterparty_name": counterparty_name,
                          "currency": currency, "remaining_amount": _n(amount), "due_date": due,
                          "invoice_date": row.get("invoice_date"), "status": status,
                          "days_from_as_of": days, "aging_bucket": bucket})
        concentration = []
        for (currency, status, party_id, name), amount in sorted(counterparties.items()):
            denominator = totals[(currency, status)]
            concentration.append({"counterparty_id": party_id, "counterparty_name": name,
                                  "currency": currency, "status": status, "amount": _n(amount),
                                  "share_percent": _ratio(amount, denominator)})
        return {"items": sorted(items, key=lambda row: (row.get("due_date") or "9999", row["currency"])),
                "status": "available" if f"{side}s" in g else "unavailable",
                "totals": [{"currency": currency, "status": status, "amount": _n(amount)}
                           for (currency, status), amount in sorted(totals.items())],
                "aging": [{"currency": currency, "status": status, "bucket": bucket, "amount": _n(amount)}
                          for (currency, status, bucket), amount in sorted(buckets.items())],
                "counterparty_concentration": concentration,
                "due_next_13_weeks": [row for row in items if row.get("due_date") and as_of < row["due_date"] <= end],
                "overdue_items": [row for row in items if row["aging_bucket"] == "overdue"]}

    balance = next((row for row in g.get("balance_sheet_supplement", []) if row.get("as_of") == as_of), None)
    loans = []
    for loan in g.get("loan_contracts", []):
        schedules = sorted([row for row in g.get("debt_schedules", []) if row.get("loan_id") == loan.get("loan_id")
                            and row.get("due_date") and row["due_date"] >= as_of], key=lambda row: row["due_date"])
        loans.append({"loan_id": loan.get("loan_id"), "lender": loan.get("lender"), "currency": loan.get("currency"),
                      "outstanding_principal": loan.get("outstanding_principal"), "annual_rate_pct": loan.get("annual_rate_pct"),
                      "rate_type": loan.get("rate_type"), "rate_basis": "actual ERP loan contract",
                      "maturity_date": loan.get("maturity_date"),
                      "scheduled_principal": _n(sum((_d(row.get("principal_due")) for row in schedules), Decimal(0))),
                      "scheduled_interest": _n(sum((_d(row.get("interest_due")) for row in schedules), Decimal(0))),
                      "schedules": [{"due_date": row["due_date"], "principal_due": row.get("principal_due"),
                                     "interest_due": row.get("interest_due"), "currency": row.get("currency"),
                                     "status": row.get("scenario_status")} for row in schedules]})
    return {"as_of": as_of, "source": "ERP", "generated_data": True,
            "balance_sheet": balance,
            "balance_sheet_status": "available" if balance is not None else "unavailable",
            "receivables": schedule(g.get("receivables", []), "receivable"),
            "payables": schedule(g.get("payables", []), "payable"),
            "loans": loans, "loan_status": "available" if "loan_contracts" in g else "unavailable",
            "debt_schedule_status": "available" if "debt_schedules" in g else "unavailable",
            "limitations": ["채권·채무 잔액과 due schedule은 서로 다른 원천 범위이며 자동으로 일치 보정하지 않음",
                            "대출 원금 상환은 손익 비용이 아니며 현금흐름 상환 일정으로 표시"]}


def inventory_status(g, as_of, snapshot_as_of=None):
    """재고 현황 — 수요 전망 없이 스냅샷 기준 실제 보유 수량만 조회한다.

    가공·추정하지 않는다: 수신 행의 실제 값만 전달하고, 명칭은 상품 마스터에
    정확히 일치하는 ID가 있을 때만 보강한다(없으면 material_id 그대로).
    """
    if "inventory" not in g or not g["inventory"]:
        return None
    names = {x.get("product_id"): x.get("product_name") for x in g.get("products") or []}
    items = []
    for stock in g["inventory"]:
        mid = stock.get("material_id")
        if mid is None or stock.get("on_hand_qty") is None:
            return None
        items.append({
            "material_id": mid,
            "material_name": names.get(mid),  # 일치하는 상품이 있을 때만 — 없으면 None
            "on_hand_qty": _n(_d(stock["on_hand_qty"])),
            "available_qty": _n(_d(stock["available_qty"])) if stock.get("available_qty") is not None else None,
            "reserved_qty": _n(_d(stock["reserved_qty"])) if stock.get("reserved_qty") is not None else None,
            "safety_stock_qty": _n(_d(stock["safety_stock_qty"])) if stock.get("safety_stock_qty") is not None else None,
            "unit": stock.get("unit"),
            "location": stock.get("location"),
            "as_of": stock.get("as_of"),
        })
    return {"items": items, "snapshot_as_of": snapshot_as_of or as_of,
            "scope": "현재 보유 수량 조회 — 수요 전망·커버리지·평가액은 미포함"}
