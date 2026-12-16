"""Create the deterministic, event-driven Hanbit Semiconductor ERP v5 package.

The v4 generator is imported for its stable company vocabulary, dataset shape,
and manifest conventions. This script writes only the new v5 directory.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import sqlite3
import sys
import tempfile
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "demo_data" / "hanbit_semiconductor" / "v5"
DB = ROOT / "backend" / "data" / "dayribbon.db"
AS_OF = date(2026, 12, 17)
FORECAST_END = date(2027, 3, 18)
MONTHS = [f"2026-{m:02d}" for m in range(6, 12)]
HISTORICAL_START = "2026-06-01"
SEED = 20261217

spec = importlib.util.spec_from_file_location("hanbit_v4_source", ROOT / "demo_data" / "generate_hanbit_erp_demo.py")
legacy = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = legacy
spec.loader.exec_module(legacy)


def _read_internal_reference():
    if not DB.exists():
        raise RuntimeError("기존 시연 DB를 찾을 수 없어 내부 재무 대사 자료를 만들 수 없습니다.")
    conn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        company = conn.execute("SELECT id,name FROM companies WHERE id=1").fetchone()
        if not company or company["name"] != legacy.COMPANY_NAME:
            raise RuntimeError("대상 기업이 기존 한빛세미텍 시연 기업과 일치하지 않습니다.")
        product_ids = {name: pid for pid, name, _ in legacy.PRODUCTS}
        customer_ids = {name: cid for cid, name, *_ in legacy.CUSTOMERS}
        raw_finance = conn.execute(
            "SELECT id,month,revenue,operating_profit,raw_material_cost,labor_cost,other_cost,export_amount,import_amount,fx_avg_rate "
            "FROM financial_monthly WHERE company_id=1 AND month BETWEEN ? AND ? ORDER BY month",
            ("2026-06", "2026-11"),
        ).fetchall()
        raw_products = conn.execute(
            "SELECT month,product_name,revenue,cost FROM product_monthly WHERE company_id=1 AND month BETWEEN ? AND ? ORDER BY month,product_name",
            ("2026-06", "2026-11"),
        ).fetchall()
        raw_customers = conn.execute(
            "SELECT month,customer_name,country,revenue FROM customer_monthly WHERE company_id=1 AND month BETWEEN ? AND ? ORDER BY month,customer_name",
            ("2026-06", "2026-11"),
        ).fetchall()
        goals_row = conn.execute("SELECT goals FROM company_analysis_settings WHERE company_id=1").fetchone()
        if len(raw_finance) != 6 or len(raw_products) != 18 or len(raw_customers) != 30:
            raise RuntimeError("기존 6개월 재무·제품·고객 집계가 완전하지 않습니다.")
        if {r["product_name"] for r in raw_products} != set(product_ids):
            raise RuntimeError("기존 제품 구성이 v4 기준과 달라 ERP v5 생성이 중단되었습니다.")
        if {r["customer_name"] for r in raw_customers} != set(customer_ids):
            raise RuntimeError("기존 고객 구성이 v4 기준과 달라 ERP v5 생성이 중단되었습니다.")
        financial = [{"month": r["month"], "revenue_krw": int(r["revenue"]),
                      "operating_profit_krw": int(r["operating_profit"]),
                      "raw_material_cost_krw": int(r["raw_material_cost"] or 0),
                      "labor_cost_krw": int(r["labor_cost"] or 0),
                      "other_cost_krw": int(r["other_cost"] or 0),
                      "export_amount_krw": int(r["export_amount"] or 0),
                      "import_amount_krw": int(r["import_amount"] or 0),
                      "fx_avg_rate_reference": r["fx_avg_rate"]} for r in raw_finance]
        products = [{"month": r["month"], "product_id": product_ids[r["product_name"]],
                     "revenue_krw": int(r["revenue"]), "cost_krw": int(r["cost"])} for r in raw_products]
        customers = [{"month": r["month"], "customer_id": customer_ids[r["customer_name"]],
                      "country_code": next(c[2] for c in legacy.CUSTOMERS if c[0] == customer_ids[r["customer_name"]]),
                      "revenue_krw": int(r["revenue"])} for r in raw_customers]
        try:
            goals = json.loads(goals_row["goals"] or "{}") if goals_row else {}
        except (TypeError, ValueError):
            goals = {}
        minimum_cash = (goals.get("minimum_operating_cash")
                        if isinstance(goals.get("minimum_operating_cash"), (int, float)) else None)
        november = next(row for row in financial if row["month"] == "2026-11")
        legacy_reference = legacy.read_internal_reference()
        legacy_reference.update({"revenue_krw": november["revenue_krw"],
                                 "operating_profit_krw": november["operating_profit_krw"]})
        return {"company_id": 1, "company_name": legacy.COMPANY_NAME,
                "financial_record_id": legacy_reference["financial_record_id"],
                "minimum_operating_cash_krw": minimum_cash,
                "monthly_financial_actuals": financial,
                "product_monthly_actuals": products,
                "customer_monthly_actuals": customers,
                "legacy": legacy_reference}
    finally:
        conn.close()


def _ceil(value):
    return int(Decimal(str(value)).to_integral_value(rounding="ROUND_CEILING"))


def _order_amount_matrix(month, internal):
    customers = [r for r in internal["customer_monthly_actuals"] if r["month"] == month]
    products = [r for r in internal["product_monthly_actuals"] if r["month"] == month]
    c_total = sum(r["revenue_krw"] for r in customers)
    p_total = sum(r["revenue_krw"] for r in products)
    if not customers or not products or not c_total or not p_total:
        raise RuntimeError(f"{month}의 고객·제품 기준 매출이 비어 있습니다.")
    shares = {r["product_id"]: r["revenue_krw"] / p_total for r in products}
    matrix = {}
    for c in customers:
        product_rows = sorted(products, key=lambda r: r["product_id"])
        left = c["revenue_krw"]
        for row in product_rows[:-1]:
            amount = round(c["revenue_krw"] * shares[row["product_id"]])
            matrix[(c["customer_id"], row["product_id"])] = amount
            left -= amount
        matrix[(c["customer_id"], product_rows[-1]["product_id"])] = left
    return customers, matrix, {r["product_id"]: r["revenue_krw"] for r in products}, c_total


def _add_line(order, product_id, product_name, amount, line_id, *, currency="KRW", fx_rate=None,
              delivered_qty=0, scenario="historical_actual_reference"):
    base_price = legacy.PRICE[product_id]
    unit_price = base_price if currency == "KRW" else {"P01": 300, "P02": 220, "P03": 165}[product_id]
    qty = max(1, round(amount / unit_price))
    # A line-specific negotiated price retains the source amount while quantities remain whole.
    unit_price = amount / qty
    line = {"order_line_id": line_id, "order_id": order["order_id"], "product_id": product_id,
            "product_name": legacy.PRODUCT_NAME[product_id], "ordered_qty": qty, "unit": "ea",
            "unit_price": unit_price, "currency": currency, "line_amount": amount,
            "delivered_qty": delivered_qty, "remaining_qty": qty - delivered_qty,
            "scenario_status": scenario}
    if currency == "KRW":
        line["amount_krw"] = amount
        line["fx_rate"] = 1.0
    else:
        line["amount_krw"] = None
        line["fx_rate"] = fx_rate
    return line


def _delivery_date(month, product_id, due_day):
    year, m = map(int, month.split("-"))
    if month == "2026-08" and product_id == "P01":
        return date(2026, 9, 5)
    if month == "2026-09" and product_id in {"P01", "P02"}:
        return date(2026, 10, 9 if product_id == "P01" else 12)
    day = min(due_day + (5 if month == "2026-10" and product_id == "P01" else 0), 27)
    return date(year, m, day)


def _build_sales(internal, product_refs, customer_refs):
    orders, lines, deliveries = [], [], []
    line_by_id = {}
    customer_name = {c[0]: c[1] for c in legacy.CUSTOMERS}
    customer_country = {c[0]: c[2] for c in legacy.CUSTOMERS}
    for month in MONTHS:
        month_date = date.fromisoformat(month + "-01")
        customer_rows, matrix, _, _ = _order_amount_matrix(month, internal)
        for ci, customer in enumerate(customer_rows):
            cid = customer["customer_id"]
            oid = f"SO-ACT-{month.replace('-', '')}-{cid}"
            due = min(23 + (ci % 4), 28)
            header = {"order_id": oid, "customer_id": cid, "customer_name": customer_name[cid],
                      "order_date": (month_date + timedelta(days=2 + ci * 3)).isoformat(),
                      "confirmation_date": (month_date + timedelta(days=2 + ci * 3)).isoformat(),
                      "currency": "KRW", "total_amount": customer["revenue_krw"], "status": "confirmed",
                      "confirmed": True, "promised_delivery_date": date(month_date.year, month_date.month, due).isoformat(),
                      "payment_terms_days": 45 if cid not in {"C01", "C02"} else 60,
                      "scenario_status": "historical_actual_revenue_reference", "country_code": customer_country[cid]}
            orders.append(header)
            for pid, pname, _ in legacy.PRODUCTS:
                amount = matrix[(cid, pid)]
                if amount <= 0:
                    continue
                ratio = 1.0
                if month == "2026-07": ratio = 0.96
                if month == "2026-08": ratio = {"P01": 0.78, "P02": 0.93, "P03": 0.99}[pid]
                if month == "2026-09": ratio = {"P01": 0.74, "P02": 0.86, "P03": 0.98}[pid]
                if month == "2026-10": ratio = 0.97
                if month == "2026-11": ratio = 0.98
                line_id = f"{oid}-{pid}"
                line = _add_line(header, pid, pname, amount, line_id, delivered_qty=0)
                line["delivered_qty"] = round(line["ordered_qty"] * ratio)
                line["remaining_qty"] = line["ordered_qty"] - line["delivered_qty"]
                header["status"] = "partially_delivered" if line["remaining_qty"] else header["status"]
                lines.append(line); line_by_id[line_id] = line
                if line["delivered_qty"]:
                    ddate = _delivery_date(month, pid, due)
                    deliveries.append({"delivery_id": f"DLV-{line_id}-01", "order_id": oid,
                                      "order_line_id": line_id, "delivery_date": ddate.isoformat(),
                                      "delivered_qty": line["delivered_qty"], "status": "delivered_demo",
                                      "scenario_status": "historical_actual_reference"})

    # July's C01 uplift is additional confirmed backlog, distinct from accounted monthly revenue.
    c01_july = next(r["revenue_krw"] for r in internal["customer_monthly_actuals"]
                    if r["month"] == "2026-07" and r["customer_id"] == "C01")
    amount = round(c01_july * 0.22)
    qty = max(1, round(amount / legacy.PRICE["P01"]))
    amount = qty * legacy.PRICE["P01"]
    uplift = {"order_id": "SO-BOOK-JUL-C01-UPLIFT", "customer_id": "C01", "customer_name": customer_name["C01"],
              "order_date": "2026-07-20", "confirmation_date": "2026-07-21", "currency": "KRW",
              "total_amount": amount, "status": "partially_delivered", "confirmed": True,
              "promised_delivery_date": "2026-08-24", "payment_terms_days": 60,
              "scenario_status": "confirmed_demand_uplift_demo", "country_code": customer_country["C01"]}
    orders.append(uplift)
    uplift_line = _add_line(uplift, "P01", legacy.PRODUCT_NAME["P01"], amount, "SO-BOOK-JUL-C01-UPLIFT-P01",
                            scenario="confirmed_demand_uplift_demo", delivered_qty=round(qty * 0.7))
    uplift_line["remaining_qty"] = qty - uplift_line["delivered_qty"]
    lines.append(uplift_line); line_by_id[uplift_line["order_line_id"]] = uplift_line
    deliveries.append({"delivery_id": "DLV-SO-BOOK-JUL-C01-UPLIFT-P01", "order_id": uplift["order_id"],
                       "order_line_id": uplift_line["order_line_id"], "delivery_date": "2026-10-16",
                       "delivered_qty": uplift_line["delivered_qty"], "status": "delivered_demo",
                       "scenario_status": "recovered_after_august_downtime"})

    # December 1–17 is explicitly a partial operating period, never a closed monthly result.
    for oi, (day, cid, delivery_day) in enumerate(((1, "C01", 5), (6, "C02", 12), (11, "C03", 16)), 1):
        oid = f"SO-DEC-MTD-{oi:02d}"
        foreign = cid == "C03"
        currency = "USD" if foreign else "KRW"
        due = date(2026, 12, min(21 + oi, 28))
        header = {"order_id": oid, "customer_id": cid, "customer_name": customer_name[cid],
                  "order_date": date(2026, 12, day).isoformat(),
                  "confirmation_date": date(2026, 12, day).isoformat(), "currency": currency,
                  "total_amount": 0, "status": "partially_delivered", "confirmed": True,
                  "promised_delivery_date": due.isoformat(), "payment_terms_days": 60,
                  "scenario_status": "actual_mtd_through_2026-12-17", "country_code": customer_country[cid]}
        total = 0
        for pi, (pid, pname, price) in enumerate(legacy.PRODUCTS):
            unit_price = [300, 220, 165][pi] if foreign else price
            qty = [520, 760, 580][pi] + oi * (pi + 2) * 13
            amount = qty * unit_price; total += amount
            line_id = f"{oid}-{pid}"
            line = _add_line(header, pid, pname, amount, line_id, currency=currency,
                             fx_rate=None if foreign else 1.0, scenario="actual_mtd_through_2026-12-17",
                             delivered_qty=round(qty * (0.62 if pi == 0 and oi == 2 else 0.72)))
            line["remaining_qty"] = qty - line["delivered_qty"]
            lines.append(line); line_by_id[line_id] = line
            if line["delivered_qty"]:
                deliveries.append({"delivery_id": f"DLV-{line_id}-01", "order_id": oid,
                                   "order_line_id": line_id, "delivery_date": date(2026, 12, delivery_day).isoformat(),
                                   "delivered_qty": line["delivered_qty"], "status": "delivered_demo",
                                   "scenario_status": "actual_mtd_through_2026-12-17"})
        header["total_amount"] = total
        if foreign: header["fx_rate"] = None
        orders.append(header)
    future_customer_ids = ["C01", "C03", "C02", "C03", "C04", "C01", "C05", "C02", "C03", "C01", "C04", "C02", "C05"]
    future_dates = [AS_OF + timedelta(days=1 + 7 * i) for i in range(13)]
    future_lines = {}
    for wi, week in enumerate(future_dates):
        cid = future_customer_ids[wi]; foreign = cid == "C03"
        currency = "USD" if foreign else "KRW"
        confirmed = wi < 4 or wi == 6
        oid = f"SO-FUT-V5-{wi + 1:02d}"
        booking = date(2026, 12, 8 + wi % 5) if confirmed else week + timedelta(days=2)
        header = {"order_id": oid, "customer_id": cid, "customer_name": customer_name[cid],
                  "order_date": booking.isoformat(), "confirmation_date": booking.isoformat() if confirmed else None,
                  "expected_confirmation_date": None if confirmed else booking.isoformat(), "currency": currency,
                  "total_amount": 0, "status": "confirmed" if confirmed else "planned", "confirmed": confirmed,
                  "promised_delivery_date": (week + timedelta(days=4)).isoformat(), "payment_terms_days": 60,
                  "scenario_status": "confirmed_future_demo" if confirmed else "planned_future_demo",
                  "country_code": customer_country[cid]}
        total = 0
        for pi, (pid, pname, price) in enumerate(legacy.PRODUCTS):
            qty = [1900, 2450, 1750][pi] + ((wi * (pi + 2)) % 5) * [85, 110, 70][pi]
            unit_price = [300, 220, 165][pi] if foreign else price
            amount = qty * unit_price; total += amount
            line_id = f"{oid}-{pid}"
            line = _add_line(header, pid, pname, amount, line_id, currency=currency,
                             scenario="confirmed_future_demo" if confirmed else "planned_future_demo")
            line.update({"amount_krw": None if foreign else amount, "fx_rate": None if foreign else 1.0})
            lines.append(line); line_by_id[line_id] = line; future_lines[(wi, pid)] = line
        header["total_amount"] = total
        if foreign: header["fx_rate"] = None
        orders.append(header)

    return {"products": product_refs, "customers": customer_refs, "orders": orders,
            "order_lines": lines, "deliveries": deliveries}, future_lines, line_by_id


def _build_production(sales, future_lines):
    shipments = defaultdict(int)
    for delivery in sales["deliveries"]:
        shipments[(delivery["delivery_date"][:7], sales_line_product(sales, delivery["order_line_id"]))] += delivery["delivered_qty"]
    history, work_orders, quality, equipment, plans, requirements = [], [], [], [], [], []
    finished_goods_ledger = []
    fg_balance = {"P01": 380, "P02": 420, "P03": 300}
    event_targets = {"2026-06": {}, "2026-07": {},
                     "2026-08": {"P01": 0.78}, "2026-09": {"P01": 0.82, "P02": 0.88},
                     "2026-10": {}, "2026-11": {}}
    defect_rates = {"2026-08": {"P01": 0.031}, "2026-09": {"P01": 0.024, "P02": 0.019},
                    "2026-10": {"P01": 0.014}}
    run_rate = {"P01": 25, "P02": 31, "P03": 27}
    for month in MONTHS:
        for pid, pname, _ in legacy.PRODUCTS:
            shipped = shipments[(month, pid)]
            target_end = {"P01": 340, "P02": 360, "P03": 320}
            if month == "2026-08" and pid == "P01": target_end[pid] = 80
            if month == "2026-09" and pid == "P01": target_end[pid] = 60
            fg_opening = fg_balance[pid]
            good_needed = max(0, shipped + target_end[pid] - fg_balance[pid])
            if month == "2026-08" and pid == "P01":
                good_needed = max(good_needed, 2400)
            defect_rate = defect_rates.get(month, {}).get(pid, 0.010 + (int(pid[-1]) - 1) * 0.002)
            produced = _ceil(good_needed / (1 - defect_rate)) if good_needed else 0
            defect = produced - good_needed; good = produced - defect
            fg_balance[pid] += good - shipped
            finished_goods_ledger.append({"period": month, "product_id": pid, "opening_qty": fg_opening,
                                          "good_production_qty": good, "shipments_qty": shipped,
                                          "ending_qty": fg_balance[pid], "scenario_status": "completed_month"})
            target = event_targets.get(month, {}).get(pid, 0.94 if month not in {"2026-10", "2026-11"} else 0.97)
            planned = max(produced, _ceil(produced / target)) if produced else 100
            work_id = f"WO-HIST-{month.replace('-', '')}-{pid}"
            ids = [d["order_line_id"] for d in sales["deliveries"]
                   if d["delivery_date"].startswith(month) and sales_line_product(sales, d["order_line_id"]) == pid]
            history.append({"production_record_id": f"PR-{month}-{pid}", "period": month,
                            "period_start": f"{month}-01", "period_end": f"{month}-{(date.fromisoformat(month+'-01') + timedelta(days=40)).replace(day=1)-timedelta(days=1):%d}",
                            "product_id": pid, "product_name": pname, "planned_qty": planned,
                            "produced_qty": produced, "good_qty": good, "defect_qty": defect,
                            "unit": "ea", "work_order_id": work_id, "scenario_status": "historical_actual_modeled"})
            quality.append({"quality_record_id": f"QA-{month}-{pid}", "period": month,
                            "product_id": pid, "produced_qty": produced, "good_qty": good,
                            "defect_qty": defect, "rework_qty": round(defect * 0.42),
                            "scrap_qty": defect - round(defect * 0.42), "scenario_status": "historical_actual_modeled"})
            work_orders.append({"work_order_id": work_id, "period": month, "product_id": pid,
                                "order_line_ids": ids, "planned_qty": planned, "produced_qty": produced,
                                "bom_id": f"BOM-{pid}-v1", "status": "completed",
                                "scenario_status": "historical_actual_modeled"})
            planned_hours = max(1, _ceil(planned / run_rate[pid]))
            if month == "2026-08" and pid == "P01":
                planned_hours = max(planned_hours, 176)
            run_hours = _ceil((produced / run_rate[pid]) * 100) / 100 if produced else 0
            equipment.append({"equipment_record_id": f"EQ-{month}-{pid}", "period": month,
                              "equipment_group": f"시연 생산라인 {int(pid[-1])}", "product_id": pid,
                              "planned_hours": planned_hours, "run_hours": round(run_hours, 2),
                              "downtime_hours": round(planned_hours - run_hours, 2),
                              "event_code": "equipment_downtime_august" if month == "2026-08" and pid == "P01" else
                              "copper_shortage_september" if month == "2026-09" and pid in {"P01", "P02"} else None,
                              "scenario_status": "historical_actual_modeled"})

    # December 1–17 production is preserved as a partial current month; analysis excludes it as a closed month.
    for pid, pname, _ in legacy.PRODUCTS:
        shipped = shipments[("2026-12", pid)]
        start = fg_balance[pid]; good_needed = max(0, shipped + start // 2 - start)
        produced = _ceil(good_needed / 0.985) if good_needed else 0
        defect = produced - good_needed; good = produced - defect; fg_balance[pid] += good - shipped
        finished_goods_ledger.append({"period": "2026-12-01/17", "product_id": pid, "opening_qty": start,
                                      "good_production_qty": good, "shipments_qty": shipped,
                                      "ending_qty": fg_balance[pid], "scenario_status": "partial_mtd"})
        work_id = f"WO-MTD-202612-{pid}"
        history.append({"production_record_id": f"PR-MTD-2026-12-{pid}", "period": "2026-12",
                        "period_start": "2026-12-01", "period_end": "2026-12-17", "partial_period": True,
                        "product_id": pid, "product_name": pname, "planned_qty": max(produced, _ceil(produced / 0.94)),
                        "produced_qty": produced, "good_qty": good, "defect_qty": defect, "unit": "ea",
                        "work_order_id": work_id, "scenario_status": "actual_mtd_through_2026-12-17"})
        quality.append({"quality_record_id": f"QA-MTD-2026-12-{pid}", "period": "2026-12",
                        "period_start": "2026-12-01", "period_end": "2026-12-17", "partial_period": True,
                        "product_id": pid, "produced_qty": produced, "good_qty": good,
                        "defect_qty": defect, "rework_qty": round(defect * 0.3),
                        "scrap_qty": defect - round(defect * 0.3), "scenario_status": "actual_mtd_through_2026-12-17"})
        work_orders.append({"work_order_id": work_id, "period": "2026-12", "period_start": "2026-12-01",
                            "period_end": "2026-12-17", "partial_period": True, "product_id": pid,
                            "order_line_ids": [d["order_line_id"] for d in sales["deliveries"] if
                                               d["delivery_date"].startswith("2026-12") and
                                               sales_line_product(sales, d["order_line_id"]) == pid],
                            "planned_qty": max(produced, _ceil(produced / 0.94)), "produced_qty": produced,
                            "status": "in_progress", "scenario_status": "actual_mtd_through_2026-12-17"})
        planned_hours = max(1, _ceil(max(produced, 1) / run_rate[pid] / 0.94))
        mtd_run_hours = _ceil((produced / run_rate[pid]) * 100) / 100 if produced else 0
        equipment.append({"equipment_record_id": f"EQ-MTD-2026-12-{pid}", "period": "2026-12",
                          "period_start": "2026-12-01", "period_end": "2026-12-17", "partial_period": True,
                          "equipment_group": f"시연 생산라인 {int(pid[-1])}", "product_id": pid,
                          "planned_hours": planned_hours, "run_hours": mtd_run_hours,
                          "downtime_hours": round(planned_hours - mtd_run_hours, 2),
                          "scenario_status": "actual_mtd_through_2026-12-17"})

    future_start = AS_OF + timedelta(days=1)
    bom_by_product = defaultdict(list)
    bom = []
    for pid, pname, _ in legacy.PRODUCTS:
        for mid, usage in legacy.BOM_USE[pid].items():
            material = next(m for m in legacy.MATERIALS if m[0] == mid)
            item = {"bom_id": f"BOM-{pid}-v1", "product_id": pid, "product_name": pname,
                    "material_id": mid, "material_name": material[1], "usage_per_1000_products": float(usage),
                    "material_unit": material[2], "effective_from": HISTORICAL_START,
                    "assumption_note": "가상 시연 BOM. 실제 반도체 공정 규격 또는 실측 소요량이 아님."}
            bom.append(item); bom_by_product[pid].append(item)
    plan_order = {o["order_id"]: o for o in sales["orders"]}
    future_line_order = {line["order_line_id"]: plan_order[line["order_id"]] for line in sales["order_lines"]}
    for wi in range(13):
        week = future_start + timedelta(days=7 * wi)
        for pi, (pid, pname, _) in enumerate(legacy.PRODUCTS):
            line = future_lines[(wi, pid)]
            plan_id = f"PLAN-{week:%Y%m%d}-{pid}"
            work_id = f"WO-{plan_id}"
            qty = line["ordered_qty"]
            confirmed = future_line_order[line["order_line_id"]]["confirmed"]
            plans.append({"plan_id": plan_id, "week_start": week.isoformat(), "product_id": pid,
                          "product_name": pname, "planned_qty": qty, "unit": "ea", "work_order_id": work_id,
                          "planned_completion_date": (week + timedelta(days=4)).isoformat(),
                          "linked_order_line_id": line["order_line_id"],
                          "scenario_status": "confirmed_future_demo" if confirmed else "planned_future_demo"})
            work_orders.append({"work_order_id": work_id, "plan_id": plan_id, "week_start": week.isoformat(),
                                "planned_completion_date": (week + timedelta(days=4)).isoformat(),
                                "product_id": pid, "product_name": pname, "planned_qty": qty, "bom_id": f"BOM-{pid}-v1",
                                "linked_order_line_id": line["order_line_id"], "status": "planned",
                                "scenario_status": "confirmed_future_demo" if confirmed else "planned_future_demo"})
            for bom_item in bom_by_product[pid]:
                required = Decimal(qty) * Decimal(str(bom_item["usage_per_1000_products"])) / 1000
                requirements.append({"requirement_id": f"REQ-{plan_id}-{bom_item['material_id']}",
                                     "plan_id": plan_id, "work_order_id": work_id, "product_id": pid,
                                     "material_id": bom_item["material_id"], "required_qty": float(required),
                                     "unit": bom_item["material_unit"], "reserved_qty": 0.0,
                                     "observation_type": "calculated",
                                     "scenario_status": "confirmed_future_demo" if confirmed else "planned_future_demo"})
    return {"production_history": history, "production_plans": plans, "work_orders": work_orders,
            "quality_records": quality, "equipment_utilization": equipment}, bom, requirements, fg_balance, finished_goods_ledger


def sales_line_product(sales, line_id):
    return next(row["product_id"] for row in sales["order_lines"] if row["order_line_id"] == line_id)


def _build_procurement(sales, production, bom, requirements, fg_end):
    consumption = defaultdict(Decimal)
    monthly_use = defaultdict(Decimal)
    for row in production["production_history"]:
        for b in bom:
            if b["product_id"] == row["product_id"]:
                qty = Decimal(row["produced_qty"]) * Decimal(str(b["usage_per_1000_products"])) / 1000
                consumption[b["material_id"]] += qty
                monthly_use[(row["period"], b["material_id"])] += qty
    current = {"M01": Decimal("54"), "M02": Decimal("330"), "M03": Decimal("390")}
    materials, inventory, opening_rows, movements, pos, receipts = [], [], [], [], [], []
    all_dates = [*MONTHS, "2026-12"]
    for mid, name, unit, cost, supplier, safety, lead in legacy.MATERIALS:
        # Receipts track calculated consumption, with a split late M02 shipment and an explicit urgent buy.
        actual_receipts = []
        for month in all_dates:
            used = monthly_use[(month, mid)]
            if used <= 0: continue
            qty = (used * Decimal("0.72")).quantize(Decimal("0.001"))
            if month == "2026-09" and mid == "M02":
                normal = (qty * Decimal("0.72")).quantize(Decimal("0.001"))
                late = qty - normal
                for suffix, received, expected, q in (("A", "2026-09-18", "2026-09-18", normal),
                                                       ("B", "2026-09-29", "2026-09-18", late)):
                    actual_receipts.append((month, q, received, expected, f"{suffix}"))
                urgent = Decimal("55")
                actual_receipts.append((month, urgent, "2026-09-25", "2026-09-25", "URGENT"))
            else:
                month_num = int(month[5:7])
                day = 15 if month == "2026-12" else 18
                rdate = date(2026, month_num, day).isoformat()
                actual_receipts.append((month, qty, rdate, rdate, "01"))
        received_total = sum((x[1] for x in actual_receipts), Decimal(0))
        consumed_total = consumption[mid]
        opening = current[mid] + consumed_total - received_total
        if opening < 0:
            # Increase planned receipts evenly only when physical opening stock would otherwise be negative.
            delta = -opening + Decimal("50")
            opening += delta
            current[mid] += delta
        opening_rows.append({"material_id": mid, "as_of": HISTORICAL_START,
                             "opening_qty": float(opening), "unit": unit,
                             "scenario_status": "modeled_opening_balance"})
        movements.append({"movement_id": f"IM-OPEN-{mid}", "date": HISTORICAL_START,
                          "material_id": mid, "movement_type": "opening_balance", "quantity": float(opening),
                          "unit": unit, "source_type": "modeled_opening_balance", "source_id": f"OPEN-{mid}",
                          "scenario_status": "modeled_opening_balance"})
        for idx, (month, qty, received, expected, suffix) in enumerate(actual_receipts):
            po_id = f"PO-{month.replace('-', '')}-{mid}-{suffix}"
            order_day = (date.fromisoformat(received) - timedelta(days=legacy.MATERIALS[[m[0] for m in legacy.MATERIALS].index(mid)][5])).isoformat()
            is_urgent = suffix == "URGENT"
            unit_cost = round(cost * (1.24 if is_urgent else 1.0), 2)
            po = {"purchase_order_id": po_id, "supplier_id": supplier, "material_id": mid,
                  "material_name": name, "order_date": order_day, "ordered_qty": float(qty), "unit": unit,
                  "unit_price": unit_cost, "currency": "KRW", "amount_krw": round(float(qty) * unit_cost),
                  "expected_receipt_date": expected, "payment_due_date": (date.fromisoformat(order_day)+timedelta(days=45)).isoformat(),
                  "status": "received", "scenario_status": "urgent_demo" if is_urgent else "historical_actual_modeled",
                  "forecast_cash_included": False}
            pos.append(po)
            rec_id = f"GRN-{po_id}"
            receipt = {"receipt_id": rec_id, "purchase_order_id": po_id, "material_id": mid,
                       "received_date": received, "received_qty": float(qty), "unit": unit,
                       "status": "received", "scenario_status": "late_supplier_delivery" if expected != received else
                       "urgent_replenishment" if is_urgent else "historical_actual_modeled"}
            receipts.append(receipt)
            movements.append({"movement_id": rec_id, "date": received, "material_id": mid,
                              "movement_type": "receipt", "quantity": float(qty), "unit": unit,
                              "source_type": "receipt", "source_id": rec_id,
                              "scenario_status": receipt["scenario_status"]})
        # Monthly consumption movements use period-end actuals, including a separate December MTD total.
        for month in all_dates:
            used = monthly_use[(month, mid)]
            if used:
                day = "2026-12-17" if month == "2026-12" else (date.fromisoformat(month + "-01") + timedelta(days=30)).replace(day=1)-timedelta(days=1)
                day = day.isoformat() if isinstance(day, date) else str(day)
                movements.append({"movement_id": f"IM-CONS-{month}-{mid}", "date": day,
                                  "material_id": mid, "movement_type": "production_consumption",
                                  "quantity": -float(used), "unit": unit,
                                  "source_type": "production_history", "source_id": f"PROD-{month}-{mid}",
                                  "scenario_status": "actual_mtd" if month == "2026-12" else "historical_actual_modeled"})
        materials.append({"material_id": mid, "material_name": name, "unit": unit,
                          "consumption_unit": unit, "purchase_pack_size": 1, "purchase_pack_unit": unit,
                          "unit_conversion_note": "시연 규칙: 구매 포장 단위는 소비 단위와 동일하며 소수 수요를 올림 발주.",
                          "supplier_id": supplier, "demo_standard_unit_cost_krw": cost,
                          "supplier_lead_days": lead, "assumption_note": "시연용 단위·단가이며 실공정 원가가 아님."})
        reserved = sum((Decimal(str(r["required_qty"])) for r in requirements
                        if r["material_id"] == mid and r["plan_id"].endswith("P03") and "20261218" in r["plan_id"]), Decimal(0))
        # Reserve the complete first weekly plan, one material allocation per requirement.
        first_plan_reqs = [r for r in requirements if r["material_id"] == mid and "20261218" in r["plan_id"]]
        reserved = sum((Decimal(str(r["required_qty"])) for r in first_plan_reqs), Decimal(0))
        for req in first_plan_reqs: req["reserved_qty"] = req["required_qty"]
        safety_stock = {"M01": Decimal("20"), "M02": Decimal("180"), "M03": Decimal("90")}[mid]
        inventory.append({"material_id": mid, "material_name": name, "as_of": AS_OF.isoformat(),
                          "on_hand_qty": float(current[mid]), "reserved_qty": float(reserved),
                          "available_qty": float(current[mid] - reserved), "safety_stock_qty": float(safety_stock),
                          "unit": unit, "valuation_unit_cost_krw": cost, "reorder_lead_days": lead,
                          "current_shortage_qty": float(max(Decimal(0), safety_stock - (current[mid]-reserved)))})

    # Confirmed late procurement arrives after the first copper shortfall; future receipt is not a past stock movement.
    future_pos = [
        {"purchase_order_id": "PO-FUT-CU-01", "supplier_id": "S02", "material_id": "M02", "material_name": "동박(Cu)",
         "order_date": "2026-12-05", "ordered_qty": 240, "unit": "kg", "unit_price": 45000,
         "currency": "KRW", "amount_krw": 10800000, "expected_receipt_date": "2027-01-12",
         "payment_due_date": "2027-01-26", "status": "confirmed", "scenario_status": "confirmed_future_demo",
         "forecast_cash_included": True},
        {"purchase_order_id": "PO-FUT-WAFER-USD", "supplier_id": "S04", "material_id": "M01", "material_name": "실리콘 웨이퍼",
         "order_date": "2026-12-03", "ordered_qty": 20, "unit": "lot", "unit_price": 8000,
         "currency": "USD", "amount_contract_currency": 160000, "amount_krw": None,
         "applied_fx_rate": None, "expected_receipt_date": "2027-01-20", "payment_due_date": "2027-02-19",
         "status": "confirmed", "scenario_status": "confirmed_future_demo", "forecast_cash_included": False},
        {"purchase_order_id": "PO-FUT-EPOXY-01", "supplier_id": "S03", "material_id": "M03", "material_name": "에폭시 수지",
         "order_date": "2026-12-07", "ordered_qty": 180, "unit": "kg", "unit_price": 20000,
         "currency": "KRW", "amount_krw": 3600000, "expected_receipt_date": "2026-12-29",
         "payment_due_date": "2027-01-12", "status": "confirmed", "scenario_status": "confirmed_future_demo",
         "forecast_cash_included": True},
    ]
    pos.extend(future_pos)
    for po in future_pos:
        receipts.append({"receipt_id": f"GRN-EXP-{po['purchase_order_id']}", "purchase_order_id": po["purchase_order_id"],
                         "material_id": po["material_id"], "expected_date": po["expected_receipt_date"],
                         "expected_qty": po["ordered_qty"], "unit": po["unit"], "status": "expected",
                         "scenario_status": "confirmed_future_demo"})
    for req in requirements:
        req.setdefault("reserved_qty", 0.0)
        req["reservation_basis"] = "confirmed_first_week_only"
    return {"suppliers": legacy.SUPPLIERS, "materials": materials, "inventory": inventory,
            "bom": bom, "purchase_orders": pos, "receipts": receipts,
            "inventory_opening": opening_rows, "inventory_movements": sorted(movements, key=lambda r: (r["date"], r["movement_id"])),
            "production_material_requirements": requirements}


def _cash_event(event_id, day, direction, kind, amount, source_type, source_id, confirmed, note):
    amount = int(round(amount))
    return {"cash_event_id": event_id, "date": day, "direction": direction,
            "transaction_type": kind, "amount": amount, "currency": "KRW", "amount_krw": amount,
            "confirmed": bool(confirmed), "scenario_status": "confirmed_schedule" if confirmed else "planned_schedule",
            "source_type": source_type, "source_id": source_id, "aggregation_key": event_id,
            "forecast_included": True, "note": note}


def _build_finance(internal, sales, procurement, production):
    lines = {r["order_line_id"]: r for r in sales["order_lines"]}
    orders = {r["order_id"]: r for r in sales["orders"]}
    monthly_cost = {r["month"]: r for r in internal["monthly_financial_actuals"]}
    receivables, payables, events, obligations, debt = [], [], [], [], []
    paid_collections, paid_purchases, ledger = [], [], []
    for delivery in sales["deliveries"]:
        line = lines[delivery["order_line_id"]]; order = orders[delivery["order_id"]]
        amount = round(delivery["delivered_qty"] * line["unit_price"])
        invoice_id = f"AR-{delivery['delivery_id']}"
        day = date.fromisoformat(delivery["delivery_date"])
        due = day + timedelta(days=order.get("payment_terms_days", 45))
        delay_customer = order["customer_id"] in {"C01", "C02"} and delivery["delivery_date"] >= "2026-10-01"
        if delay_customer:
            paid = round(amount * 0.45) if delivery["delivery_date"] < "2026-11-01" else 0
            expected_collection = max(AS_OF + timedelta(days=7), due + timedelta(days=30))
        elif due <= AS_OF:
            paid = amount
            expected_collection = due
        else:
            paid = 0
            expected_collection = due
        if expected_collection > AS_OF:
            expected_collection += timedelta(days=60)
        remaining = amount - paid
        receivables.append({"invoice_id": invoice_id, "customer_id": order["customer_id"],
                            "customer_name": order["customer_name"], "source_order_id": order["order_id"],
                            "source_order_line_id": line["order_line_id"], "delivery_id": delivery["delivery_id"],
                            "invoice_date": day.isoformat(), "due_date": due.isoformat(),
                            "expected_collection_date": expected_collection.isoformat(), "currency": line["currency"],
                            "invoice_amount": amount, "paid_amount": paid, "remaining_amount": remaining,
                            "status": "settled" if not remaining else "open_demo", "confirmed": True,
                            "scenario_status": "modeled_actual_collection"})
        if paid:
            paid_collections.append({"date": min(due, AS_OF).isoformat(), "source_id": invoice_id,
                                     "amount_krw": paid, "kind": "historical_receivable_collection"})
        if remaining and expected_collection > AS_OF:
            events.append(_cash_event(f"CF-{invoice_id}", expected_collection.isoformat(), "inflow",
                                      "receivable_collection", remaining, "receivable", invoice_id, True,
                                      "미수채권 회수 예정액을 1회 반영"))
    po_by_id = {p["purchase_order_id"]: p for p in procurement["purchase_orders"]}
    paid_due_by_month = defaultdict(int)
    for po in procurement["purchase_orders"]:
        if po["order_date"] > AS_OF.isoformat() or po.get("status") == "cancelled":
            continue
        amt = po.get("amount_krw")
        if amt is None or po.get("currency") != "KRW":
            continue
        bill_id = f"AP-{po['purchase_order_id']}"
        invoice_date = po.get("order_date")
        due = date.fromisoformat(po.get("payment_due_date") or invoice_date) + timedelta(days=30)
        # September's copper disruption caused an urgent, higher-cost bill that remains open at snapshot.
        is_open = po.get("scenario_status") == "urgent_demo" or due > AS_OF
        paid = 0 if is_open else int(amt)
        remaining = int(amt) - paid
        paydate = max(AS_OF + timedelta(days=5), due + timedelta(days=14)) if is_open and due <= AS_OF else due
        row = {"bill_id": bill_id, "purchase_order_id": po["purchase_order_id"],
               "supplier_id": po["supplier_id"], "invoice_date": invoice_date,
               "due_date": due.isoformat(), "expected_payment_date": paydate.isoformat(),
               "currency": "KRW", "bill_amount": int(amt), "paid_amount": paid,
               "remaining_amount": remaining, "status": "settled" if not remaining else "open_demo",
               "confirmed": True, "scenario_status": po.get("scenario_status")}
        payables.append(row)
        if paid:
            paid_purchases.append({"date": min(due, AS_OF).isoformat(), "source_id": bill_id,
                                   "amount_krw": paid, "kind": "historical_supplier_payment"})
        elif remaining and paydate > AS_OF:
            events.append(_cash_event(f"CF-{bill_id}", paydate.isoformat(), "outflow", "supplier_payment",
                                      remaining, "payable", bill_id, True, "매입채무 지급 예정액을 1회 반영"))

    # Future cash items are generated from source receivables, payables, debt, payroll, and selected investment.
    current_cash = 15_000_000_000
    historical_obligations = []
    for row in internal["monthly_financial_actuals"]:
        month = row["month"]
        month_end = (date.fromisoformat(month + "-01") + timedelta(days=35)).replace(day=1) - timedelta(days=1)
        payroll = row["labor_cost_krw"]
        operating = round(row["other_cost_krw"] * 0.48)
        for kind, amount in (("payroll", payroll), ("operating", operating)):
            historical_obligations.append({"date": month_end.isoformat(), "amount_krw": amount, "kind": kind, "source_id": f"HIST-{month}-{kind}"})
    dec_partial_labor = round(monthly_cost["2026-11"]["labor_cost_krw"] * 17 / 30)
    historical_obligations.append({"date": AS_OF.isoformat(), "amount_krw": dec_partial_labor, "kind": "december_mtd_payroll", "source_id": "HIST-2026-12-mtd-payroll"})
    for item in paid_collections:
        ledger.append({**item, "direction": "inflow"})
    for item in paid_purchases:
        ledger.append({**item, "direction": "outflow"})
    raw_material_cost = sum(row["raw_material_cost_krw"] for row in internal["monthly_financial_actuals"])
    paid_material_cash = sum(item["amount_krw"] for item in paid_purchases)
    unallocated_material_cost = raw_material_cost - paid_material_cash
    if unallocated_material_cost < 0:
        raise RuntimeError("material cash reconciliation exceeds the internal cost base")
    if unallocated_material_cost:
        ledger.append({"date": AS_OF.isoformat(), "source_id": "HIST-RAW-MATERIAL-RECONCILIATION",
                       "amount_krw": unallocated_material_cost, "kind": "historical_raw_material_cost_reconciliation",
                       "direction": "outflow", "basis": "2026-06~11 internal cost less detailed PO payments"})
    for item in historical_obligations:
        ledger.append({**item, "direction": "outflow"})
    # Choose a documented opening balance; the closing balance is calculated from the modeled ledger.
    actual_cash_movements = sum(r["amount_krw"] * (1 if r["direction"] == "inflow" else -1) for r in ledger)
    opening_cash = current_cash
    closing_cash = opening_cash + actual_cash_movements
    if closing_cash <= 0:
        raise RuntimeError("모델링한 과거 현금 흐름이 기준일 전에 음수가 됩니다.")
    accounts = [{"account_id": "CASH-KRW-DEMO-01", "account_name": "시연 운영 계좌",
                 "currency": "KRW", "as_of": AS_OF.isoformat(), "book_balance": closing_cash,
                 "restricted_balance": 0, "available_balance": closing_cash, "generated_data": True,
                 "balance_basis": "opening_cash_plus_modeled_cash_ledger"}]

    # Unpaid historical AR/AP keep their original due date and an explicit projected cash date.
    # The event list is already composed from those balances above.
    loan_id = "LOAN-DEMO-V5-01"
    loan_contracts = [{"loan_id": loan_id, "lender": "시연 은행 A", "currency": "KRW",
                       "original_principal": 1_800_000_000, "outstanding_principal": 1_800_000_000,
                       "rate_type": "fixed_demo", "annual_rate_pct": 4.2,
                       "maturity_date": "2027-03-10", "demo_only": True,
                       "scenario_status": "confirmed_contract"}]
    prior_interest_date = AS_OF
    for sid, due, before, principal in (("DEBT-V5-2027-02", "2027-02-10", 1_800_000_000, 1_200_000_000),
                                       ("DEBT-V5-2027-03", "2027-03-10", 600_000_000, 600_000_000)):
        due_date = date.fromisoformat(due)
        interest = round(before * 0.042 * (due_date - prior_interest_date).days / 365)
        after = before - principal
        prior_interest_date = due_date
        debt.append({"schedule_id": sid, "loan_id": loan_id, "due_date": due,
                     "principal_before": before, "principal_due": principal, "principal_after": after,
                     "interest_due": interest, "currency": "KRW", "scenario_status": "confirmed_schedule"})
        events.append(_cash_event(f"CF-{sid}-P", due, "outflow", "loan_principal", principal,
                                  "debt_schedule", sid, True, "확정 대출 원금 상환"))
        events.append(_cash_event(f"CF-{sid}-I", due, "outflow", "loan_interest", interest,
                                  "debt_schedule_interest", sid, True, "확정 대출 이자 지급"))

    obligations = []
    for i, (due, month_key) in enumerate((("2026-12-31", "2026-11"), ("2027-01-29", "2026-11"),
                                          ("2027-02-26", "2026-11"), ("2027-03-15", "2026-11")), 1):
        monthly = monthly_cost[month_key]
        amount = round(monthly["labor_cost_krw"] * (1 if i < 4 else 0.5))
        oid = f"OB-PAYROLL-V5-{i:02d}"
        obligations.append({"obligation_id": oid, "obligation_type": "payroll", "due_date": due,
                            "amount": amount, "currency": "KRW", "scenario_status": "planned_operating_schedule",
                            "source_basis": "November internal monthly labor cost; recurring schedule assumption"})
        events.append(_cash_event(f"CF-{oid}", due, "outflow", "payroll", amount,
                                  "obligation", oid, False, "월별 인건비 지급 가정"))
    for i, (due, fraction) in enumerate((("2026-12-24", .18), ("2027-01-20", .23),
                                         ("2027-02-18", .24), ("2027-03-12", .20)), 1):
        amt = round(monthly_cost["2026-11"]["other_cost_krw"] * fraction)
        oid = f"OB-OPS-V5-{i:02d}"
        obligations.append({"obligation_id": oid, "obligation_type": "tax_and_operating_cost",
                            "due_date": due, "amount": amt, "currency": "KRW",
                            "scenario_status": "planned_operating_schedule",
                            "source_basis": "November internal other-cost scale; scheduled cash assumption"})
        events.append(_cash_event(f"CF-{oid}", due, "outflow", "operating_payment", amt,
                                  "obligation", oid, False, "세금·운영비 예정 지급 가정"))
    capex = [{"capex_id": "CAPEX-V5-INSPECTION-01", "description": "검사장비 교체 시연안",
              "planned_date": "2027-01-15", "amount_krw": 450_000_000, "status": "proposed",
              "decision_required": True, "scenario_status": "optional_investment_demo"}]
    obligations.append({"obligation_id": capex[0]["capex_id"], "obligation_type": "capex",
                        "due_date": capex[0]["planned_date"], "amount": capex[0]["amount_krw"],
                        "currency": "KRW", "status": "proposed"})
    events.append(_cash_event("CF-CAPEX-V5-01", capex[0]["planned_date"], "outflow", "capex_payment",
                              capex[0]["amount_krw"], "capex_plan", capex[0]["capex_id"], False,
                              "선택 투자 집행 가정; 미집행 시 제외"))

    cash_ledger = {"as_of": AS_OF.isoformat(), "opening_balance_krw": opening_cash,
                   "entries": sorted(ledger, key=lambda x: (x["date"], x["source_id"])),
                   "closing_balance_krw": closing_cash,
                   "note": "현금 원천이 내부 DB에 없어 초기 잔액·운영비 지급 시점은 명시적 시연 가정이며, 종가 잔액은 ledger 합산값."}
    ar_total = sum(r["remaining_amount"] for r in receivables)
    ap_total = sum(r["remaining_amount"] for r in payables)
    stock = procurement["inventory"]
    inventory_value = sum(r["on_hand_qty"] * r["valuation_unit_cost_krw"] for r in stock)
    fixed_assets = 12_000_000_000
    accrued_payroll = 250_000_000
    assets = closing_cash + ar_total + inventory_value + fixed_assets
    liabilities = ap_total + 1_800_000_000 + accrued_payroll + 100_000_000
    balance = [{"as_of": AS_OF.isoformat(), "cash_krw": closing_cash, "accounts_receivable_krw": ar_total,
                "inventory_value_krw": inventory_value, "fixed_assets_net_krw": fixed_assets,
                "accounts_payable_krw": ap_total, "loan_principal_krw": 1_800_000_000,
                "accrued_payroll_krw": accrued_payroll, "other_accruals_krw": 100_000_000,
                "equity_krw": assets - liabilities, "total_assets_krw": assets,
                "total_liabilities_and_equity_krw": assets, "generated_data": True}]
    nov = next(r for r in internal["monthly_financial_actuals"] if r["month"] == "2026-11")
    net_income = nov["operating_profit_krw"] + 6_000_000 - 30_000_000 - 95_000_000
    supplement = [{"period": "2026-11", "internal_financial_record_id": internal["financial_record_id"],
                   "internal_revenue_reference_krw": nov["revenue_krw"],
                   "internal_operating_profit_reference_krw": nov["operating_profit_krw"],
                   "other_nonoperating_income_demo_krw": 6_000_000, "interest_expense_demo_krw": 30_000_000,
                   "income_tax_demo_krw": 95_000_000, "net_income_calculated_krw": net_income,
                   "calculation_basis": "내부 11월 영업이익 + 시연 비영업수익 - 금융비용 - 법인세",
                   "source_categories": ["INTERNAL", "ERP"], "generated_data": True,
                   "exclude_internal_revenue_and_operating_profit_from_reaggregation": True}]
    events.sort(key=lambda e: (e["date"], e["cash_event_id"]))
    return {"cash_accounts": accounts, "cash_flow_events": events,
            "loan_contracts": loan_contracts, "debt_schedules": debt,
            "receivables": receivables, "payables": payables,
            "scheduled_obligations": obligations, "balance_sheet_supplement": balance,
            "income_statement_supplement": supplement}, capex, cash_ledger


def _build_foreign_exposure(sales, procurement):
    orders = {r["order_id"]: r for r in sales["orders"]}
    foreign_orders = [r for r in sales["orders"] if r.get("currency") == "USD"]
    if not foreign_orders:
        raise RuntimeError("USD 확정 주문이 없어 외화 노출 원천을 만들 수 없습니다.")
    order = next((r for r in foreign_orders if r["confirmed"]), foreign_orders[0])
    po = next(r for r in procurement["purchase_orders"] if r["purchase_order_id"] == "PO-FUT-WAFER-USD")
    return {"foreign_exposures": [
        {"exposure_id": "FX-AR-V5-001", "exposure_type": "contracted_receivable" if order["confirmed"] else "planned_receivable",
         "source_order_id": order["order_id"], "customer_id": order["customer_id"], "counterparty": order["customer_name"],
         "contract_currency": "USD", "amount_contract_currency": order["total_amount"],
         "expected_invoice_date": order["promised_delivery_date"],
         "expected_settlement_date": (date.fromisoformat(order["promised_delivery_date"])+timedelta(days=60)).isoformat(),
         "applied_fx_rate": None, "valuation_krw": None, "hedge_status": "unknown",
         "included_in_krw_cash_forecast": False,
         "status": "confirmed_future_demo" if order["confirmed"] else "planned_future_demo"},
        {"exposure_id": "FX-AP-V5-001", "exposure_type": "purchase_order_payable",
         "purchase_order_id": po["purchase_order_id"], "material_id": po["material_id"],
         "counterparty": "시연 해외 웨이퍼 공급사", "contract_currency": "USD",
         "amount_contract_currency": po["amount_contract_currency"],
         "expected_invoice_date": po["expected_receipt_date"], "expected_settlement_date": po["payment_due_date"],
         "applied_fx_rate": None, "valuation_krw": None, "hedge_status": "unknown",
         "included_in_krw_cash_forecast": False, "status": "confirmed_future_demo"},
    ]}


def _manifest(data, base_manifest, internal):
    datasets = []
    for old in base_manifest["datasets"]:
        filename, key = old["file"], old["records_key"]
        rows = data[filename][key]
        fields = sorted(set.intersection(*(set(row) for row in rows))) if rows else []
        item = {**old, "record_count": len(rows), "fields": fields,
                "real_erp_replacement_fields": sorted(set.union(*(set(row) for row in rows)) if rows else set())}
        item["period"] = _period(key)
        datasets.append(item)
    return {"dataset_id": "dayribbon-hanbit-erp-demo", "version": "5.0.0",
            "target_company_id": legacy.COMPANY_ID, "company_key": legacy.COMPANY_KEY,
            "company_name": legacy.COMPANY_NAME, "demo_mode_only": True,
            "as_of_date": AS_OF.isoformat(),
            "data_period": {"historical_from": HISTORICAL_START, "historical_to": "2026-12-17",
                            "completed_accounting_through": "2026-11-30",
                            "current_period_from": "2026-12-01", "current_period_to": "2026-12-17",
                            "forecast_from": "2026-12-18", "forecast_to": FORECAST_END.isoformat(),
                            "forecast_30_day_to": "2027-01-16"},
            "source": "ERP", "provider": "demo_erp", "generated_data": True,
            "analysis_as_of_date": "2026-12-18", "random_seed": SEED,
            "period_policy": {"completed_months": "2026-06 through 2026-11 only",
                               "december_2026": "month-to-date actual estimates through Dec 17; not a closed monthly result",
                               "after_snapshot": "confirmed commitments and plans only; no future completed transactions"},
            "internal_reference": {"company_id": internal["company_id"], "company_name": internal["company_name"],
                                   "financial_record_id": internal["financial_record_id"],
                                   "month": "2026-11",
                                   "revenue_krw": next(r["revenue_krw"] for r in internal["monthly_financial_actuals"] if r["month"] == "2026-11"),
                                   "operating_profit_krw": next(r["operating_profit_krw"] for r in internal["monthly_financial_actuals"] if r["month"] == "2026-11")},
            "generation_assumptions": [
                "ERP 데이터는 가상 한빛세미텍의 시연 생성자료이며 실제 운영 데이터가 아니다.",
                "2026-06~11의 내부 재무·제품·고객 집계는 읽기 전용 로컬 시연 DB에서 가져왔다. ERP 주문계약액은 매출 인식액과 구분한다.",
                "7월 C01 추가 수주는 내부 매출 집계 외 별도 확정 backlog 시나리오다.",
                "8월 P01 설비 비가동, 9월 M02 동박 입고 지연·긴급구매, 10월 생산·납품 회복은 명시적 생성 규칙이다.",
                "12월 1~17일은 진행 월 MTD이며 내부 12월 마감 실적이 아니다.",
                "12월 18일 이후는 확정/계획 주문·생산·입고·현금 일정이며 완료 실적으로 표시하지 않는다.",
                "모든 BOM·단가·현금 개시잔액 및 예정 비용은 시연 가정이며 실공정 규격·시세가 아니다.",
                "KRW 현금 전망만 KRW events로 계산하고 USD 노출에는 임의 환율을 적용하지 않는다.",
                "labor_summaries는 내부 labor_cost 보완 정보이며 손익 합계에 다시 더하지 않는다."],
            "datasets": datasets}


def _period(key):
    if key in {"cash_accounts", "inventory", "balance_sheet_supplement"}:
        return {"from": AS_OF.isoformat(), "to": AS_OF.isoformat()}
    if key == "cash_flow_events": return {"from": "2026-12-18", "to": FORECAST_END.isoformat()}
    if key == "production_history": return {"from": "2026-06", "to": "2026-12-17", "partial_current_period": "2026-12-01/17"}
    if key == "production_plans": return {"from": "2026-12-18", "to": FORECAST_END.isoformat()}
    if key == "orders": return {"from": HISTORICAL_START, "to": FORECAST_END.isoformat()}
    return {"from": HISTORICAL_START, "to": FORECAST_END.isoformat()}


def build_payload(internal):
    legacy.AS_OF = AS_OF
    legacy.SEED = SEED
    legacy.VERSION = "5.0.0"
    legacy.OUTPUT = OUT
    base_payload, base_manifest = legacy.build_payload(internal["legacy"])
    sales, future_lines, _ = _build_sales(internal, base_payload["sales.json"]["products"],
                                          base_payload["sales.json"]["customers"])
    production, bom, requirements, fg_end, finished_goods_ledger = _build_production(sales, future_lines)
    procurement = _build_procurement(sales, production, bom, requirements, fg_end)
    finance, capex, cash_ledger = _build_finance(internal, sales, procurement, production)
    foreign = _build_foreign_exposure(sales, procurement)
    departments = base_payload["people_capex.json"]["departments"]
    labor = []
    shares = {"D01": .56, "D02": .13, "D03": .11, "D04": .07, "D05": .13}
    dept_names = {d["department_id"]: d["department_name"] for d in departments}
    heads = {d["department_id"]: d["headcount"] for d in departments}
    for ref in internal["monthly_financial_actuals"]:
        for did in dept_names:
            reg = heads[did] * (168 if int(ref["month"][5:]) % 2 else 176)
            overtime_rate = .035
            if ref["month"] == "2026-08" and did == "D01": overtime_rate = .105
            if ref["month"] == "2026-10" and did == "D01": overtime_rate = .065
            labor.append({"period": ref["month"], "department_id": did, "department_name": dept_names[did],
                          "headcount": heads[did], "regular_hours": reg,
                          "overtime_hours": round(reg * overtime_rate),
                          "labor_cost_krw": round(ref["labor_cost_krw"] * shares[did]),
                          "overlap_group": "financial_monthly.labor_cost",
                          "accounting_scope": "supplement_only", "exclude_from_total_cost": True,
                          "exclude_from_internal_financial_sum": True,
                          "scenario_status": "historical_actual_reference"})
    data = {"sales.json": sales, "production.json": production, "procurement.json": procurement,
            "finance.json": finance, "foreign_exposure.json": foreign,
            "people_capex.json": {"departments": departments, "labor_summaries": labor, "capex_plans": capex}}
    manifest = _manifest(data, base_manifest, internal)
    return data, manifest, {"cash_ledger": cash_ledger, "finished_goods_ledger": finished_goods_ledger,
                           "finished_goods_ending": fg_end}


def validate_payload(data, manifest, auxiliary):
    # The full independent verifier is a separate script; these pre-write guards protect v4 and the fixed schema.
    errors = []
    expected = {d["dataset_id"] for d in legacy.build_payload(legacy.read_internal_reference())[1]["datasets"]}
    actual = {d["dataset_id"] for d in manifest["datasets"]}
    if len(actual) != 32 or actual != expected: errors.append("dataset set/provider area drift")
    if manifest["target_company_id"] != legacy.COMPANY_ID or manifest["company_key"] != legacy.COMPANY_KEY:
        errors.append("package company scope mismatch")
    if manifest["as_of_date"] != "2026-12-17" or manifest["data_period"]["forecast_to"] != "2027-03-18":
        errors.append("package date range mismatch")
    return errors


def write_package(data, manifest):
    if OUT.exists():
        raise FileExistsError(f"v5 생성 경로가 이미 존재하여 덮어쓰지 않습니다: {OUT}")
    serialized = {name: (json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
                  for name, payload in sorted(data.items())}
    manifest["files"] = {name: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
                         for name, body in serialized.items()}
    manifest["package_sha256"] = hashlib.sha256("".join(
        f"{name}:{hashlib.sha256(body).hexdigest()}\n" for name, body in serialized.items()).encode()).hexdigest()
    manifest_body = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".hanbit-erp-v5-", dir=OUT.parent) as temp:
        stage = Path(temp)
        for name, body in serialized.items(): (stage / name).write_bytes(body)
        (stage / "manifest.json").write_bytes(manifest_body)
        os.replace(stage, OUT)
    return OUT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="v5 전용 경로에 검증된 파일을 생성")
    args = parser.parse_args()
    internal = _read_internal_reference()
    data, manifest, auxiliary = build_payload(internal)
    errors = validate_payload(data, manifest, auxiliary)
    if errors: raise SystemExit("v5 사전 검증 실패: " + "; ".join(errors))
    summary = {"version": manifest["version"], "dataset_count": len(manifest["datasets"]),
               "total_records": sum(d["record_count"] for d in manifest["datasets"]),
               "record_counts": {d["dataset_id"]: d["record_count"] for d in manifest["datasets"]},
               "data_period": manifest["data_period"]}
    if args.write: summary["saved_to"] = str(write_package(data, manifest).relative_to(ROOT))
    else: summary["mode"] = "dry_run"
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
