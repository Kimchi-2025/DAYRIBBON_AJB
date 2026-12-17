"""기간과 입력을 명시하는 경영 계산 함수. 외부 서비스 호출은 하지 않는다."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal


def cash_forecast(accounts, events, as_of, minimum_cash, scenario, *, extra_types=()):
    """원화 계좌와 단일 현금 이벤트로 일말 잔액을 계산한다."""
    types = {"receivable", "payable", "debt_schedule", "debt_schedule_interest"}
    if scenario in {"base", "investment"}:
        types.add("obligation")
    if scenario == "investment":
        types.add("capex_plan")
    if scenario not in {"confirmed", "base", "investment"}:
        raise ValueError("지원하지 않는 현금 전망입니다.")
    types.update(extra_types)
    if not accounts or any(a.get("currency") != "KRW" or a.get("available_balance") is None for a in accounts):
        return None
    keys = [e.get("aggregation_key") for e in events]
    if None in keys or len(keys) != len(set(keys)):
        raise ValueError("현금 거래 중복 또는 집계 키 누락")
    start = date.fromisoformat(as_of)
    deltas = defaultdict(int)
    weekly_flows = defaultdict(lambda: {"inflow": 0, "outflow": 0})
    for event in events:
        if event.get("source_type") not in types:
            continue
        if event.get("currency") != "KRW" or event.get("amount_krw") is None:
            raise ValueError("원화 현금 거래 금액 누락")
        if event.get("direction") not in {"inflow", "outflow"}:
            raise ValueError("현금 거래 방향 오류")
        day = date.fromisoformat(event["date"])
        if start < day <= start + timedelta(days=91):
            deltas[day] += event["amount_krw"] * (1 if event["direction"] == "inflow" else -1)
            week_index = ((day - start).days - 1) // 7
            field = "inflow" if event["direction"] == "inflow" else "outflow"
            weekly_flows[week_index][field] += event["amount_krw"]
    balance = sum(a["available_balance"] for a in accounts)
    daily = []
    for offset in range(92):
        day = start + timedelta(days=offset)
        balance += deltas[day]
        daily.append({"date": day.isoformat(), "balance": balance})
    low = min(x["balance"] for x in daily)
    weekly_summary = []
    for index in range(13):
        week_start = start + timedelta(days=index * 7 + 1)
        flows = weekly_flows[index]
        weekly_summary.append({"week_start": week_start.isoformat(), "week_end": min(week_start + timedelta(days=6), start + timedelta(days=91)).isoformat(),
                               "inflow": flows["inflow"], "outflow": flows["outflow"],
                               "net": flows["inflow"] - flows["outflow"]})
    return {"daily": daily, "weekly": [daily[min(i + 6, 91)] for i in range(1, 92, 7)],
            "weekly_flows": weekly_summary,
            "minimum_balance": low,
            "first_cash_shortage": next((x["date"] for x in daily if x["balance"] < 0), None),
            "first_below_minimum": next((x["date"] for x in daily if minimum_cash is not None and x["balance"] < minimum_cash), None),
            "required_liquidity": max(0, minimum_cash - low) if minimum_cash is not None else None}


def order_backlog(orders, lines, as_of):
    if not orders or lines is None:
        return None
    selected = {o["order_id"] for o in orders if o.get("confirmed") is True
                and o.get("status") != "cancelled" and o.get("confirmation_date")
                and o["confirmation_date"] <= as_of}
    totals = defaultdict(Decimal)
    for line in lines:
        if line.get("order_id") in selected:
            if line.get("remaining_qty") is None or line.get("unit_price") is None or not line.get("currency"):
                return None
            totals[line["currency"]] += Decimal(str(line["remaining_qty"])) * Decimal(str(line["unit_price"]))
    return {currency: float(value) for currency, value in totals.items()}


def sales_report(orders, lines, deliveries, as_of):
    if orders is None or lines is None or deliveries is None:
        return None
    end = (date.fromisoformat(as_of) + timedelta(days=30)).isoformat()
    indexed = {o["order_id"]: o for o in orders}
    confirmed = {k: o for k, o in indexed.items() if o.get("confirmed") is True
                 and o.get("status") != "cancelled" and o.get("confirmation_date")
                 and o["confirmation_date"] <= as_of}
    monthly, planned, due, customers = defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal)
    customer_names = {o.get("customer_id"): o.get("customer_name") for o in indexed.values()}
    for order in indexed.values():
        # 공급가액 우선 — total_amount는 부가세 포함(ERP 계약 부록 A)인데 라인 기준 금액은
        # 공급가이므로 혼합 시 매출이 부가세만큼 부풀려진다. supply_amount가 없는 ERP만 total_amount 사용.
        currency = order.get("currency")
        amount = order.get("supply_amount") if order.get("supply_amount") is not None else order.get("total_amount")
        if not currency or amount is None:
            continue
        value = Decimal(str(amount))
        if order["order_id"] in confirmed:
            month = order["confirmation_date"][:7]
            monthly[(month, currency)] += value
            customers[(order.get("customer_id"), month, currency)] += value
        elif order.get("status") == "planned":
            planned[currency] += value
    for line in lines:
        order = confirmed.get(line.get("order_id"))
        if order and as_of < (order.get("promised_delivery_date") or "") <= end:
            if line.get("remaining_qty") is None or line.get("unit_price") is None or not line.get("currency"):
                return None
            due[line["currency"]] += Decimal(str(line["remaining_qty"])) * Decimal(str(line["unit_price"]))
    future_delivery = defaultdict(Decimal)
    customer_backlog, product_bookings, product_remaining = defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal)
    product_names, product_units = {}, {}
    for line in lines:
        order = confirmed.get(line.get("order_id"))
        if not order or line.get("remaining_qty") is None or line.get("unit_price") is None:
            continue
        currency = line.get("currency")
        amount = Decimal(str(line["remaining_qty"])) * Decimal(str(line["unit_price"]))
        customer_backlog[(order.get("customer_id"), currency)] += amount
        product_remaining[(line.get("product_id"), currency)] += amount
        product_bookings[(line.get("product_id"), currency)] += Decimal(str(line.get("line_amount") if line.get("line_amount") is not None else amount))
        product_names[line.get("product_id")] = line.get("product_name")
        product_units[line.get("product_id")] = line.get("unit")
        promised = order.get("promised_delivery_date")
        if promised and promised > as_of:
            day = date.fromisoformat(promised)
            week = (day - timedelta(days=day.weekday())).isoformat()
            future_delivery[(week, currency)] += amount
    delivered_monthly, delivered_products = defaultdict(Decimal), defaultdict(Decimal)
    line_index = {row.get("order_line_id"): row for row in lines}
    for delivery in deliveries:
        order = indexed.get(delivery.get("order_id"))
        line = line_index.get(delivery.get("order_line_id"))
        day = delivery.get("delivery_date")
        if not order or not line or not day or day > as_of or delivery.get("delivered_qty") is None or line.get("unit_price") is None:
            continue
        amount = Decimal(str(delivery["delivered_qty"])) * Decimal(str(line["unit_price"]))
        delivered_monthly[(day[:7], line["currency"])] += amount
        delivered_products[(line.get("product_id"), line["currency"])] += amount
    eligible = [d for d in deliveries if d.get("delivery_date") and d["delivery_date"] <= as_of
                and d.get("order_id") in indexed and indexed[d["order_id"]].get("promised_delivery_date")]
    on_time = sum(d["delivery_date"] <= indexed[d["order_id"]]["promised_delivery_date"] for d in eligible)
    delivery_month_counts = defaultdict(lambda: [0, 0])
    for delivery in eligible:
        counts = delivery_month_counts[delivery["delivery_date"][:7]]
        counts[0] += int(delivery["delivery_date"] <= indexed[delivery["order_id"]]["promised_delivery_date"])
        counts[1] += 1
    def previous_month(month):
        year, m = map(int, month.split("-"))
        return f"{year - (m == 1):04d}-{12 if m == 1 else m - 1:02d}"
    customer_rows = []
    for (customer, month, currency), value in sorted(customers.items()):
        previous = customers.get((customer, previous_month(month), currency))
        customer_rows.append({"customer_id": customer, "customer_name": customer_names.get(customer), "month": month, "currency": currency,
                              "amount": float(value), "previous_month_amount": float(previous) if previous is not None else None,
                              "change_percent": float((value - previous) / abs(previous) * 100) if previous else None})
    return {"monthly_confirmed": [{"month": m, "currency": c, "amount": float(v)} for (m, c), v in sorted(monthly.items())],
            "planned_orders": {c: float(v) for c, v in planned.items()},
            "due_next_30_days": {c: float(v) for c, v in due.items()},
            "customer_monthly": customer_rows,
            "customer_backlog": [{"customer_id": c, "customer_name": customer_names.get(c), "currency": cur, "amount": float(v)} for (c, cur), v in sorted(customer_backlog.items(), key=lambda x: (str(x[0][0]), x[0][1]))],
            "product_orders": [{"product_id": p, "product_name": product_names[p], "unit": product_units[p], "currency": cur, "confirmed_amount": float(product_bookings[(p, cur)]), "remaining_amount": float(product_remaining[(p, cur)]), "delivered_contract_value": float(delivered_products[(p, cur)])} for p, cur in sorted(product_bookings)],
            "delivery_monthly": [{"month": m, "currency": c, "contract_value": float(v)} for (m, c), v in sorted(delivered_monthly.items())],
            "delivery_monthly_punctuality": [{"month": month, "on_time": values[0], "late": values[1] - values[0], "count": values[1], "percent": values[0] / values[1] * 100} for month, values in sorted(delivery_month_counts.items())],
            "delivery_schedule_weekly": [{"week_start": w, "currency": c, "amount": float(v)} for (w, c), v in sorted(future_delivery.items())],
            "delivery_on_time": {"on_time": on_time, "late": len(eligible) - on_time, "count": len(eligible), "percent": on_time / len(eligible) * 100 if eligible else None}}
