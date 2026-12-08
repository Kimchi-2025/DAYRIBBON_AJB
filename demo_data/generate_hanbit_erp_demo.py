"""Reproducible ERP demo source generator. Run with --write to create versioned files."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shutil
import sqlite3
import tempfile
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "demo_data" / "hanbit_semiconductor" / "v4"
DB_PATH = ROOT / "backend" / "data" / "dayribbon.db"
AS_OF = date(2026, 12, 2)
SEED = 20261202
COMPANY_ID = 1
COMPANY_NAME = "(데모) 한빛세미텍"
COMPANY_KEY = "dayribbon-demo-hanbit-semiconductor"
VERSION = "4.0.0"

PRODUCTS = [
    ("P01", "파워 반도체 패키지", 400_000),
    ("P02", "아날로그 IC 서브스트레이트", 280_000),
    ("P03", "차량용 센서 모듈", 210_000),
]
CUSTOMERS = [
    ("C01", "국내 전장부품 A사", "KR", 0.34),
    ("C02", "국내 전장부품 B사", "KR", 0.22),
    ("C03", "해외 디스플레이 모듈 C사", "VN", 0.18),
    ("C04", "해외 산업용 D사", "DE", 0.15),
    ("C05", "국내 가전 부품 E사", "KR", 0.11),
]
MATERIALS = [
    ("M01", "실리콘 웨이퍼", "lot", 30_000_000, "S01", 6, 42),
    ("M02", "동박(Cu)", "kg", 45_000, "S02", 80, 35),
    ("M03", "에폭시 수지", "kg", 20_000, "S03", 120, 14),
]
SUPPLIERS = [
    {"supplier_id": "S01", "supplier_name": "시연 공급사 실리콘 웨이퍼", "country": "KR", "demo_only": True},
    {"supplier_id": "S02", "supplier_name": "시연 공급사 동박", "country": "KR", "demo_only": True},
    {"supplier_id": "S03", "supplier_name": "시연 공급사 에폭시 수지", "country": "KR", "demo_only": True},
    {"supplier_id": "S04", "supplier_name": "시연 해외 웨이퍼 공급사", "country": "TW", "demo_only": True},
]
BOM_USE = {
    "P01": {"M01": Decimal("0.5"), "M02": Decimal("25"), "M03": Decimal("10")},
    "P02": {"M01": Decimal("0.35"), "M02": Decimal("20"), "M03": Decimal("8")},
    "P03": {"M01": Decimal("0.25"), "M02": Decimal("15"), "M03": Decimal("6")},
}
PRICE = {p[0]: p[2] for p in PRODUCTS}
PRODUCT_NAME = {p[0]: p[1] for p in PRODUCTS}
DATASET_META = {
    "cash_accounts": ("cash_flow", "현재 계좌 잔액", "KRW", "거래 기준일 계좌 잔액, restricted balance 제외"),
    "cash_flow_events": ("cash_flow", "현금 유입·유출 일정", "KRW", "13주 forecast의 단일 집계 원천. 연결 문서 금액을 다시 더하지 않음"),
    "loan_contracts": ("lending_receivables_payables", "대출 계약", "KRW", "원금 잔액과 약정 조건"),
    "debt_schedules": ("lending_receivables_payables", "원리금 상환 일정", "KRW", "원금과 이자를 분리"),
    "receivables": ("lending_receivables_payables", "매출채권", "KRW", "회수 일정과 주문 원천을 연결"),
    "payables": ("lending_receivables_payables", "매입채무", "KRW", "지급 일정과 발주 원천을 연결"),
    "scheduled_obligations": ("cash_flow", "급여·세금·운영비·투자 지급", "KRW", "cash_flow_events에 1회 반영"),
    "balance_sheet_supplement": ("cash_flow", "보완 재무상태표", "KRW", "현금·채권·재고·고정자산·부채·자본 균형 확인"),
    "income_statement_supplement": ("cash_flow", "순이익 계산 보완자료", "KRW", "내부 영업이익 참조 + 시연 금융비용·세금으로 계산"),
    "products": ("orders", "기존 제품 참조 목록", "unit", "기존 제품명만 사용"),
    "customers": ("orders", "기존 거래처 참조 목록", "customer", "기존 거래처명만 사용"),
    "orders": ("orders", "견적·확정 주문", "KRW 또는 계약 통화", "주문 시점과 매출 인식 시점을 동일시하지 않음"),
    "order_lines": ("orders", "주문 품목", "unit / currency", "주문 수량·납품 수량·잔량 검증"),
    "deliveries": ("orders", "실제 납품 내역", "unit", "납품 수량은 주문 수량 이하"),
    "suppliers": ("purchasing_inventory_bom", "가상 공급업체 참조", "supplier", "모두 시연용"),
    "materials": ("purchasing_inventory_bom", "기존 원자재 참조", "unit", "단위·단가 가정은 시연용"),
    "inventory": ("purchasing_inventory_bom", "기준일 재고", "material unit", "현재고-예약=가용재고"),
    "bom": ("purchasing_inventory_bom", "제품별 BOM", "material unit / 1,000 products", "가정값이며 실제 반도체 공정 규격 아님"),
    "purchase_orders": ("purchasing_inventory_bom", "구매발주", "KRW / contract currency", "과거 발주와 미래 발주 분리"),
    "receipts": ("purchasing_inventory_bom", "예정·실제 입고", "material unit", "입고는 발주 수량 이하"),
    "inventory_opening": ("purchasing_inventory_bom", "과거 재고 기초", "material unit", "이동 이력 재계산 기준"),
    "inventory_movements": ("purchasing_inventory_bom", "과거 입고·소비 이동", "material unit", "기초+입고-소비=기준일 현재고"),
    "production_history": ("production_quality_delivery", "월별 생산 계획·실적", "unit", "양품+불량=생산량"),
    "production_plans": ("production_quality_delivery", "향후 13주 생산계획", "unit", "제품별 계획과 주문 연결"),
    "work_orders": ("production_quality_delivery", "생산 작업지시", "unit", "제품·주문·BOM 연결"),
    "quality_records": ("production_quality_delivery", "양품·불량·재작업", "unit", "재작업은 불량의 부분집합"),
    "equipment_utilization": ("production_quality_delivery", "설비군 가동 요약", "hour", "고빈도 센서 데이터 아님"),
    "departments": ("workforce_equipment", "부서 인력 요약", "person", "개인 식별정보 없음"),
    "labor_summaries": ("workforce_equipment", "부서별 근무·인건비", "hour / KRW", "기존 financial_monthly 인건비와 중복 합산 금지"),
    "capex_plans": ("cash_flow", "설비투자 계획", "KRW", "현금 유출 이벤트에 연결"),
    "foreign_exposures": ("lending_receivables_payables", "외화 매출·매입 계약 노출", "USD / contract currency", "환율 미조회; KRW 환산 미포함"),
}


def iso(d: date) -> str:
    return d.isoformat()


def read_internal_reference() -> dict:
    if not DB_PATH.exists():
        raise RuntimeError(f"기존 로컬 DB를 찾지 못했습니다: {DB_PATH}")
    conn = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        company = conn.execute("SELECT id,name FROM companies WHERE id=?", (COMPANY_ID,)).fetchone()
        if not company or company["name"] != COMPANY_NAME:
            raise RuntimeError("대상 company_id/name이 한빛세미텍 시연 기업과 일치하지 않습니다.")
        expected = {
            "products": {x[1] for x in PRODUCTS},
            "customers": {x[1] for x in CUSTOMERS},
            "materials": {x[1] for x in MATERIALS[:3]},
        }
        actual = {
            "products": {r[0] for r in conn.execute("SELECT DISTINCT product_name FROM product_monthly WHERE company_id=?", (COMPANY_ID,))},
            "customers": {r[0] for r in conn.execute("SELECT DISTINCT customer_name FROM customer_monthly WHERE company_id=?", (COMPANY_ID,))},
            "materials": {r[0] for r in conn.execute("SELECT DISTINCT material_name FROM material_purchases WHERE company_id=?", (COMPANY_ID,))},
        }
        if actual != expected:
            raise RuntimeError("기존 제품·거래처·원자재 목록이 기준과 달라 생성하지 않습니다.")
        fin = conn.execute(
            "SELECT id,month,revenue,operating_profit FROM financial_monthly WHERE company_id=? AND month='2026-11'",
            (COMPANY_ID,),
        ).fetchone()
        if not fin:
            raise RuntimeError("순이익 보완자료에 연결할 2026-11 내부 재무 행이 없습니다.")
        return {"company_id": company["id"], "company_name": company["name"],
                "financial_record_id": fin["id"], "month": fin["month"],
                "revenue_krw": int(fin["revenue"]), "operating_profit_krw": int(fin["operating_profit"])}
    finally:
        conn.close()


def _cash_event(event_id, event_date, direction, kind, amount, source_type, source_id, note):
    return {"cash_event_id": event_id, "date": iso(event_date), "direction": direction,
            "transaction_type": kind, "amount": int(amount), "currency": "KRW",
            "amount_krw": int(amount), "confirmed": False, "scenario_status": "scheduled_demo",
            "source_type": source_type, "source_id": source_id, "aggregation_key": event_id,
            "forecast_included": True, "note": note}


def build_payload(internal_reference: dict) -> dict:
    rng = random.Random(SEED)
    data = {}
    p_ref = [{"product_id": p[0], "product_name": p[1], "unit": "ea", "reference_only": True} for p in PRODUCTS]
    c_ref = [{"customer_id": c[0], "customer_name": c[1], "country_code": c[2], "reference_only": True} for c in CUSTOMERS]
    prices = {p[0]: p[2] for p in PRODUCTS}

    # Orders: six completed booking months, followed by a modest 13-week confirmed order book.
    monthly_bookings = [9_100_000_000, 8_900_000_000, 9_400_000_000, 8_800_000_000, 8_600_000_000, 6_500_000_000]
    orders, order_lines, deliveries = [], [], []
    delivery_by_month_product = {}
    last_historical_order_by_customer = {}
    for mi, month_start in enumerate([date(2026, m, 1) for m in range(6, 12)]):
        month_end = date(month_start.year, month_start.month + 1, 1) - timedelta(days=1) if month_start.month < 12 else date(2026, 12, 1) - timedelta(days=1)
        for ci, (customer_id, customer_name, country, share) in enumerate(CUSTOMERS):
            order_id = f"SO-HIST-{month_start:%Y%m}-{customer_id}"
            product_id = PRODUCTS[(mi + ci) % len(PRODUCTS)][0]
            unit_price = prices[product_id]
            planned_amount = int(monthly_bookings[mi] * share)
            quantity = max(1, int(round(planned_amount / unit_price)))
            amount = quantity * unit_price
            if mi <= 3:
                status = "completed"
                delivered_qty = quantity
            elif mi == 4 and ci < 3:
                status = "completed"
                delivered_qty = quantity
            else:
                status = "partially_delivered"
                delivered_qty = int(quantity * 0.72)
            order_date = month_start + timedelta(days=3 + ci * 4)
            due = month_start + timedelta(days=23 + (ci % 4))
            orders.append({"order_id": order_id, "customer_id": customer_id, "customer_name": customer_name,
                           "order_date": iso(order_date), "confirmation_date": iso(order_date), "currency": "KRW", "total_amount": amount,
                           "status": status, "confirmed": True, "promised_delivery_date": iso(due),
                           "payment_terms_days": 45, "scenario_status": "historical_demo", "country_code": country})
            line_id = f"{order_id}-L01"
            order_lines.append({"order_line_id": line_id, "order_id": order_id, "product_id": product_id,
                                "product_name": PRODUCT_NAME[product_id], "ordered_qty": quantity,
                                "unit": "ea", "unit_price": unit_price, "currency": "KRW",
                                "line_amount": amount, "delivered_qty": delivered_qty,
                                "remaining_qty": quantity - delivered_qty})
            last_historical_order_by_customer[customer_id] = (order_id, line_id, amount, delivered_qty)
            if delivered_qty:
                delivery_id = f"DLV-{order_id}"
                deliveries.append({"delivery_id": delivery_id, "order_id": order_id,
                                   "order_line_id": line_id, "delivery_date": iso(due),
                                   "delivered_qty": delivered_qty, "status": "delivered_demo"})
                delivery_by_month_product[(month_start.strftime("%Y-%m"), product_id)] = \
                    delivery_by_month_product.get((month_start.strftime("%Y-%m"), product_id), 0) + delivered_qty

    # Explicit non-booked stages remain distinct from confirmed orders.
    for suffix, customer in [("QUOTE-01", CUSTOMERS[0]), ("QUOTE-02", CUSTOMERS[2])]:
        orders.append({"order_id": f"SO-{suffix}", "customer_id": customer[0], "customer_name": customer[1],
                       "order_date": "2026-11-25", "currency": "KRW", "total_amount": None,
                       "status": "quotation", "confirmed": False, "promised_delivery_date": None,
                       "scenario_status": "historical_demo"})
    orders.append({"order_id": "SO-CANCEL-01", "customer_id": CUSTOMERS[4][0],
                   "customer_name": CUSTOMERS[4][1], "order_date": "2026-10-18",
                   "currency": "KRW", "total_amount": None, "status": "cancelled",
                   "confirmed": False, "promised_delivery_date": None,
                   "scenario_status": "historical_demo"})

    future_line_by_week_product = {}
    week_start = date(2026, 12, 7)
    for wi in range(13):
        order_id = f"SO-FUT-{wi + 1:02d}"
        cust = CUSTOMERS[(wi * 2 + 1) % len(CUSTOMERS)]
        promised = week_start + timedelta(days=4)
        foreign = cust[0] == "C03"
        order_currency = "USD" if foreign else "KRW"
        line_total = 0
        for pi, product in enumerate(PRODUCTS):
            product_id, product_name, krw_price = product
            qty = [1800, 2500, 1700][pi] + ((wi + pi) % 3) * 100
            line_id = f"{order_id}-{product_id}"
            unit_price = [300, 220, 165][pi] if foreign else krw_price
            amount = qty * unit_price
            line_total += amount
            order_lines.append({"order_line_id": line_id, "order_id": order_id, "product_id": product_id,
                                "product_name": product_name, "ordered_qty": qty, "unit": "ea",
                                "unit_price": unit_price, "currency": order_currency,
                                "line_amount": amount, "amount_krw": None if foreign else amount,
                                "delivered_qty": 0, "remaining_qty": qty,
                                "fx_rate": None if foreign else 1.0,
                                "scenario_status": "confirmed_future_demo" if week_start - timedelta(days=5) <= AS_OF else "planned_future_demo"})
            future_line_by_week_product[(wi, product_id)] = line_id
        booking_date = week_start - timedelta(days=5)
        already_confirmed = booking_date <= AS_OF
        orders.append({"order_id": order_id, "customer_id": cust[0], "customer_name": cust[1],
                       "order_date": iso(week_start - timedelta(days=5)), "currency": order_currency,
                       "total_amount": line_total, "amount_krw": None if foreign else line_total,
                       "confirmation_date": iso(booking_date) if already_confirmed else None,
                       "expected_confirmation_date": None if already_confirmed else iso(booking_date),
                       "status": "confirmed" if already_confirmed else "planned", "confirmed": already_confirmed,
                       "promised_delivery_date": iso(promised), "payment_terms_days": 45,
                       "scenario_status": "confirmed_future_demo" if already_confirmed else "planned_future_demo", "country_code": cust[2],
                       "fx_rate": None if foreign else 1.0})
        week_start += timedelta(weeks=1)

    data["sales.json"] = {"products": p_ref, "customers": c_ref,
                          "orders": orders, "order_lines": order_lines, "deliveries": deliveries}

    # Historical production is tied to good units delivered; defects remain a subset of production.
    production_history, work_orders, quality, equipment, production_plans = [], [], [], [], []
    for mi in range(6):
        month = date(2026, 6 + mi, 1).strftime("%Y-%m")
        for pi, (product_id, product_name, _) in enumerate(PRODUCTS):
            shipped = delivery_by_month_product.get((month, product_id), 0)
            defect_qty = max(1, int(shipped * (0.009 + pi * 0.002))) if shipped else 0
            produced = shipped + defect_qty
            planned = int(produced * 1.09) if produced else [7200, 9800, 6700][pi]
            work_id = f"WO-HIST-{month.replace('-', '')}-{product_id}"
            production_history.append({"production_record_id": f"PR-{month}-{product_id}",
                                       "period": month, "product_id": product_id,
                                       "product_name": product_name, "planned_qty": planned,
                                       "produced_qty": produced, "good_qty": shipped,
                                       "defect_qty": defect_qty, "unit": "ea",
                                       "work_order_id": work_id, "scenario_status": "historical_demo"})
            quality.append({"quality_record_id": f"QA-{month}-{product_id}", "period": month,
                            "product_id": product_id, "produced_qty": produced,
                            "good_qty": shipped, "defect_qty": defect_qty,
                            "rework_qty": int(defect_qty * 0.4), "scrap_qty": defect_qty - int(defect_qty * 0.4),
                            "scenario_status": "historical_demo"})
            work_orders.append({"work_order_id": work_id, "period": month,
                                "product_id": product_id, "order_line_ids": [
                                    line["order_line_id"] for line in order_lines
                                    if line["product_id"] == product_id and line["order_id"].startswith(f"SO-HIST-{month.replace('-', '')}")],
                                "planned_qty": planned, "produced_qty": produced,
                                "bom_id": f"BOM-{product_id}-v1", "scenario_status": "historical_demo"})
            equipment.append({"equipment_record_id": f"EQ-{month}-{product_id}", "period": month,
                              "equipment_group": f"시연 생산라인 {pi + 1}", "product_id": product_id,
                              "planned_hours": 176, "run_hours": round(146 + (mi % 3) * 3.5, 1),
                              "downtime_hours": round(176 - (146 + (mi % 3) * 3.5), 1),
                              "scenario_status": "historical_demo"})

    bom, requirements = [], []
    for product_id, product_name, _ in PRODUCTS:
        for material_id, usage in BOM_USE[product_id].items():
            material = next(x for x in MATERIALS if x[0] == material_id)
            bom.append({"bom_id": f"BOM-{product_id}-v1", "product_id": product_id,
                        "product_name": product_name, "material_id": material_id,
                        "material_name": material[1], "usage_per_1000_products": float(usage),
                        "material_unit": material[2], "effective_from": "2026-06-01",
                        "assumption_note": "시연용 환산 BOM. 실제 반도체 제품 공정 사양이 아님."})

    departments = [
        {"department_id": "D01", "department_name": "생산", "headcount": 78},
        {"department_id": "D02", "department_name": "품질", "headcount": 18},
        {"department_id": "D03", "department_name": "영업", "headcount": 14},
        {"department_id": "D04", "department_name": "구매", "headcount": 10},
        {"department_id": "D05", "department_name": "경영지원", "headcount": 30},
    ]
    labor_summaries = []
    dept_cost_share = {"D01": .56, "D02": .13, "D03": .11, "D04": .07, "D05": .13}
    for mi in range(6):
        month = date(2026, 6 + mi, 1).strftime("%Y-%m")
        monthly_cost = [1_160_000_000, 1_180_000_000, 1_175_000_000, 1_205_000_000, 1_245_000_000, 1_220_000_000][mi]
        for dept in departments:
            hours = dept["headcount"] * (168 + mi % 2 * 8)
            overtime = int(hours * (.035 + (mi % 3) * .005))
            labor_summaries.append({"period": month, "department_id": dept["department_id"],
                                    "department_name": dept["department_name"], "headcount": dept["headcount"],
                                    "regular_hours": hours, "overtime_hours": overtime,
                                    "labor_cost_krw": int(monthly_cost * dept_cost_share[dept["department_id"]]),
                                    "overlap_group": "financial_monthly.labor_cost",
                                    "accounting_scope": "unknown_detail_only",
                                    "exclude_from_total_cost": True,
                                    "exclude_from_internal_financial_sum": True})

    # Opening stock + historical receipts - BOM consumption reconciles to the 2026-12-02 stock count.
    current_inventory = {
        "M01": (18, 14, 6, 30_000_000, 42),
        "M02": (520, 460, 80, 45_000, 35),
        "M03": (760, 320, 120, 20_000, 14),
    }
    historical_actuals = {(r["period"], r["product_id"]): r["produced_qty"] for r in production_history}
    historical_consumption = {m[0]: 0 for m in MATERIALS}
    inventory_movements = []
    receipts = []
    purchase_orders = []
    opening_inventory = []
    for material_id, material_name, unit, unit_cost, supplier_id, safety, lead in MATERIALS:
        total_consumed = 0
        monthly_receipts = 0
        for mi in range(6):
            month = date(2026, 6 + mi, 1).strftime("%Y-%m")
            consumed = 0
            for product_id, _, _ in PRODUCTS:
                produced = historical_actuals[(month, product_id)]
                consumed += float(Decimal(produced) * BOM_USE[product_id][material_id] / Decimal(1000))
            total_consumed += consumed
            receipt_qty = {"M01": 25, "M02": 190, "M03": 65}[material_id]
            monthly_receipts += receipt_qty
            po_id = f"PO-HIST-{month.replace('-', '')}-{material_id}"
            grn_id = f"GRN-{po_id}"
            receipt_date = date(2026, 6 + mi, 18)
            purchase_orders.append({"purchase_order_id": po_id, "supplier_id": supplier_id,
                                    "material_id": material_id, "material_name": material_name,
                                    "order_date": iso(date(2026, 6 + mi, 4)), "ordered_qty": receipt_qty,
                                    "unit": unit, "unit_price": unit_cost, "currency": "KRW",
                                    "amount_krw": receipt_qty * unit_cost, "status": "received",
                                    "scenario_status": "historical_demo"})
            receipts.append({"receipt_id": grn_id, "purchase_order_id": po_id,
                             "material_id": material_id, "received_date": iso(receipt_date),
                             "received_qty": receipt_qty, "unit": unit, "status": "received_demo"})
            inventory_movements.append({"movement_id": f"IM-CONS-{month}-{material_id}",
                                        "date": iso(date(2026, 6 + mi, 27)), "material_id": material_id,
                                        "movement_type": "production_consumption", "quantity": -consumed,
                                        "unit": unit, "source_type": "production_requirement",
                                        "source_id": f"PROD-{month}", "scenario_status": "historical_demo"})
        ending, reserved, safety_stock, unit_value, lead_days = current_inventory[material_id]
        opening = ending + total_consumed - monthly_receipts
        opening_inventory.append({"material_id": material_id, "as_of": "2026-06-01",
                                  "opening_qty": opening, "unit": unit,
                                  "scenario_status": "historical_demo"})
        inventory_movements.insert(0, {"movement_id": f"IM-OPEN-{material_id}", "date": "2026-06-01",
                                       "material_id": material_id, "movement_type": "opening_balance",
                                       "quantity": opening, "unit": unit,
                                       "source_type": "demo_opening_stock", "source_id": f"OPEN-{material_id}",
                                       "scenario_status": "historical_demo"})
        inventory_movements.extend([r for r in receipts if r["material_id"] == material_id])
        inventory_movements[-len([r for r in receipts if r["material_id"] == material_id]):] = [
            {"movement_id": r["receipt_id"], "date": r["received_date"], "material_id": material_id,
             "movement_type": "receipt", "quantity": r["received_qty"], "unit": unit,
             "source_type": "receipt", "source_id": r["receipt_id"], "scenario_status": "historical_demo"}
            for r in receipts if r["material_id"] == material_id
        ]

    materials, inventory = [], []
    for material_id, material_name, unit, unit_cost, supplier_id, safety, lead in MATERIALS:
        on_hand, reserved, safety_stock, unit_value, lead_days = current_inventory[material_id]
        materials.append({"material_id": material_id, "material_name": material_name, "unit": unit,
                          "consumption_unit": unit, "purchase_pack_size": 1, "purchase_pack_unit": unit,
                          "unit_conversion_note": "시연 가정: 소비량은 소수 허용, 발주 시 1 lot 또는 1 kg 단위로 올림",
                          "supplier_id": supplier_id, "demo_standard_unit_cost_krw": unit_cost,
                          "supplier_lead_days": lead_days, "assumption_note": "시연용 단위·단가이며 실공정 원가 아님."})
        inventory.append({"material_id": material_id, "material_name": material_name, "as_of": iso(AS_OF),
                          "on_hand_qty": on_hand, "reserved_qty": reserved,
                          "available_qty": on_hand - reserved, "safety_stock_qty": safety_stock,
                          "unit": unit, "valuation_unit_cost_krw": unit_value,
                          "reorder_lead_days": lead_days,
                          "current_shortage_qty": max(0, safety_stock - (on_hand - reserved))})

    # Future plans link each weekly plan to confirmed order lines and the assumed BOM.
    future_week = date(2026, 12, 7)
    for wi in range(13):
        for pi, (product_id, product_name, _) in enumerate(PRODUCTS):
            plan_qty = [2000, 2700, 1900][pi] + ((wi + pi) % 3) * 100
            plan_id = f"PLAN-{future_week:%Y%m%d}-{product_id}"
            wo_id = f"WO-FUT-{future_week:%Y%m%d}-{product_id}"
            order_line_id = future_line_by_week_product[(wi, product_id)]
            production_plans.append({"plan_id": plan_id, "week_start": iso(future_week),
                                     "product_id": product_id, "product_name": product_name,
                                     "planned_qty": plan_qty, "unit": "ea", "work_order_id": wo_id,
                                     "planned_completion_date": iso(future_week + timedelta(days=4)),
                                     "linked_order_line_id": order_line_id,
                                     "scenario_status": "planned_future_demo"})
            work_orders.append({"work_order_id": wo_id, "plan_id": plan_id,
                                "week_start": iso(future_week), "planned_completion_date": iso(future_week + timedelta(days=4)), "product_id": product_id,
                                "product_name": product_name, "planned_qty": plan_qty,
                                "bom_id": f"BOM-{product_id}-v1", "linked_order_line_id": order_line_id,
                                "status": "planned", "scenario_status": "planned_future_demo"})
            for material_id, usage in BOM_USE[product_id].items():
                material = next(x for x in MATERIALS if x[0] == material_id)
                req = float(Decimal(plan_qty) * usage / Decimal(1000))
                requirements.append({"requirement_id": f"REQ-{plan_id}-{material_id}",
                                     "plan_id": plan_id, "work_order_id": wo_id,
                                     "product_id": product_id, "material_id": material_id,
                                     "required_qty": req, "unit": material[2],
                                     "observation_type": "calculated", "scenario_status": "planned_future_demo"})
        future_week += timedelta(weeks=1)

    future_pos = [
        {"purchase_order_id": "PO-FUT-WAFER-USD", "supplier_id": "S04", "material_id": "M01",
         "material_name": "실리콘 웨이퍼", "order_date": "2026-11-28", "ordered_qty": 35,
         "unit": "lot", "unit_price": 8000, "currency": "USD", "amount_contract_currency": 280000,
         "amount_krw": None, "applied_fx_rate": None, "expected_receipt_date": "2027-01-20",
         "payment_due_date": "2027-02-19", "payment_terms": "입고 30일 후", "status": "confirmed",
         "scenario_status": "confirmed_future_demo", "forecast_cash_included": False},
        {"purchase_order_id": "PO-FUT-CU-KRW", "supplier_id": "S02", "material_id": "M02",
         "material_name": "동박(Cu)", "order_date": "2026-12-01", "ordered_qty": 600,
         "unit": "kg", "unit_price": 45000, "currency": "KRW", "amount_krw": 27000000,
         "expected_receipt_date": "2027-01-10", "payment_due_date": "2027-01-10",
         "status": "confirmed", "scenario_status": "confirmed_future_demo", "forecast_cash_included": True},
        {"purchase_order_id": "PO-FUT-EPOXY-KRW", "supplier_id": "S03", "material_id": "M03",
         "material_name": "에폭시 수지", "order_date": "2026-12-01", "ordered_qty": 350,
         "unit": "kg", "unit_price": 20000, "currency": "KRW", "amount_krw": 7000000,
         "expected_receipt_date": "2026-12-18", "payment_due_date": "2026-12-18",
         "status": "confirmed", "scenario_status": "confirmed_future_demo", "forecast_cash_included": True},
    ]
    purchase_orders.extend(future_pos)
    receipts.extend([
        {"receipt_id": "GRN-FUT-CU", "purchase_order_id": "PO-FUT-CU-KRW", "material_id": "M02",
         "expected_date": "2027-01-10", "expected_qty": 600, "unit": "kg", "status": "expected"},
        {"receipt_id": "GRN-FUT-EPOXY", "purchase_order_id": "PO-FUT-EPOXY-KRW", "material_id": "M03",
         "expected_date": "2026-12-18", "expected_qty": 350, "unit": "kg", "status": "expected"},
        {"receipt_id": "GRN-FUT-WAFER-USD", "purchase_order_id": "PO-FUT-WAFER-USD", "material_id": "M01",
         "expected_date": "2027-01-20", "expected_qty": 35, "unit": "lot", "status": "expected"},
    ])

    # 시연 가정: 기준일 예약은 생산계획 순서로 배분한다. 계획 주문 예약도 포함된다.
    remaining_reserved = {x["material_id"]: Decimal(str(x["reserved_qty"])) for x in inventory}
    for req in requirements:
        material = req["material_id"]
        allocated = min(remaining_reserved[material], Decimal(str(req["required_qty"])))
        req["reserved_qty"] = float(allocated)
        req["reservation_basis"] = "demo_assumption_plan_order"
        remaining_reserved[material] -= allocated
    if any(value != 0 for value in remaining_reserved.values()):
        raise ValueError("시연 예약량을 생산계획 수요에 배분할 수 없습니다.")

    # Purchasing movement list is deliberately split into historical movement and future receipts.
    data["procurement.json"] = {
        "suppliers": SUPPLIERS, "materials": materials, "inventory": inventory,
        "bom": bom, "purchase_orders": purchase_orders, "receipts": receipts,
        "inventory_opening": opening_inventory, "inventory_movements": inventory_movements,
        "production_material_requirements": requirements,
    }
    data["production.json"] = {"production_history": production_history,
                               "production_plans": production_plans,
                               "work_orders": work_orders,
                               "quality_records": quality,
                               "equipment_utilization": equipment}

    # Cash forecast: one event per source transaction; documents are never separately summed.
    cash_accounts = [{"account_id": "CASH-KRW-001", "account_name": "시연 운영 계좌",
                      "currency": "KRW", "as_of": iso(AS_OF), "book_balance": 3_200_000_000,
                      "restricted_balance": 0, "available_balance": 3_200_000_000,
                      "generated_data": True}]
    receivable_due = [
        ("AR-D01", "2026-12-14", 550_000_000), ("AR-D02", "2026-12-28", 600_000_000),
        ("AR-J01", "2027-01-12", 700_000_000), ("AR-J02", "2027-01-29", 650_000_000),
        ("AR-F01", "2027-02-15", 600_000_000), ("AR-M01", "2027-03-01", 500_000_000),
    ]
    receivables, payables, obligations, cash_events = [], [], [], []
    source_orders = [x for x in orders if x["order_id"].startswith("SO-HIST")]
    for i, (ar_id, due, amount) in enumerate(receivable_due):
        order = source_orders[-(i + 1)]
        invoice_date = date(2026, 11, 10 + i)
        receivables.append({"invoice_id": ar_id, "customer_id": order["customer_id"],
                            "customer_name": order["customer_name"], "source_order_id": order["order_id"],
                            "invoice_date": iso(invoice_date), "due_date": due, "currency": "KRW",
                            "invoice_amount": amount, "remaining_amount": amount,
                            "status": "open_demo", "confirmed": True})
        cash_events.append(_cash_event(f"CF-{ar_id}", date.fromisoformat(due), "inflow", "receivable_collection",
                                       amount, "receivable", ar_id, "해당 매출채권 현금 회수 1회 반영"))
    payable_due = [
        ("AP-D01", "2026-12-10", 600_000_000), ("AP-D02", "2026-12-21", 450_000_000),
        ("AP-J01", "2027-01-08", 650_000_000), ("AP-J02", "2027-01-18", 500_000_000),
        ("AP-F01", "2027-02-03", 350_000_000), ("AP-M01", "2027-03-01", 150_000_000),
    ]
    supplier_ids = ["S01", "S02", "S03", "S01", "S02", "S03"]
    for i, (ap_id, due, amount) in enumerate(payable_due):
        payables.append({"bill_id": ap_id, "supplier_id": supplier_ids[i],
                         "invoice_date": iso(date(2026, 11, 15 + i)), "due_date": due,
                         "currency": "KRW", "bill_amount": amount, "remaining_amount": amount,
                         "status": "open_demo", "confirmed": True,
                         "overlap_group": "demo_erp_payables_only"})
        cash_events.append(_cash_event(f"CF-{ap_id}", date.fromisoformat(due), "outflow", "supplier_payment",
                                       amount, "payable", ap_id, "해당 매입채무 지급 1회 반영"))

    loan_contracts = [{"loan_id": "LOAN-DEMO-001", "lender": "시연 은행 A", "currency": "KRW",
                       "original_principal": 1_800_000_000, "outstanding_principal": 1_800_000_000,
                       "rate_type": "fixed_demo", "annual_rate_pct": 4.2,
                       "maturity_date": "2027-02-10", "demo_only": True}]
    debt_schedules = [{"schedule_id": "DEBT-2027-02-001", "loan_id": "LOAN-DEMO-001",
                       "due_date": "2027-02-10", "principal_before": 1_800_000_000,
                       "principal_due": 1_800_000_000, "principal_after": 0,
                       "interest_due": 18_000_000, "currency": "KRW",
                       "scenario_status": "scheduled_demo"}]
    cash_events.extend([
        _cash_event("CF-DEBT-PRINCIPAL-001", date(2027, 2, 10), "outflow", "loan_principal",
                    1_800_000_000, "debt_schedule", "DEBT-2027-02-001", "원금 상환"),
        _cash_event("CF-DEBT-INTEREST-001", date(2027, 2, 10), "outflow", "loan_interest",
                    18_000_000, "debt_schedule_interest", "DEBT-2027-02-001", "이자 상환; 원금과 분리"),
    ])
    payroll = [("2026-12-25", 1_180_000_000), ("2027-01-25", 1_180_000_000), ("2027-02-25", 1_180_000_000)]
    operating = [("2026-12-28", 280_000_000), ("2027-01-28", 280_000_000), ("2027-02-28", 280_000_000)]
    for i, (due, amount) in enumerate(payroll):
        obligation_id = f"OB-PAY-{i + 1:02d}"
        obligations.append({"obligation_id": obligation_id, "obligation_type": "payroll",
                            "due_date": due, "amount": amount, "currency": "KRW",
                            "overlap_group": "financial_monthly.labor_cost",
                            "exclude_from_expense_sum": True})
        cash_events.append(_cash_event(f"CF-{obligation_id}", date.fromisoformat(due), "outflow", "payroll",
                                       amount, "obligation", obligation_id, "현금 지급 일정; 손익 비용 중복 합산 금지"))
    for i, (due, amount) in enumerate(operating):
        obligation_id = f"OB-OPS-{i + 1:02d}"
        obligations.append({"obligation_id": obligation_id, "obligation_type": "tax_and_operating_cost",
                            "due_date": due, "amount": amount, "currency": "KRW",
                            "scenario_status": "scheduled_demo"})
        cash_events.append(_cash_event(f"CF-{obligation_id}", date.fromisoformat(due), "outflow", "operating_payment",
                                       amount, "obligation", obligation_id, "예정 현금 지급"))
    # KRW purchase orders create one payable and one cash event each.
    for po_id, due, amount in [("PO-FUT-CU-KRW", "2027-01-10", 27_000_000),
                               ("PO-FUT-EPOXY-KRW", "2026-12-18", 7_000_000)]:
        ap_id = f"AP-{po_id}"
        payables.append({"bill_id": ap_id, "purchase_order_id": po_id, "supplier_id": "S02" if "CU" in po_id else "S03",
                         "invoice_date": "2026-12-01", "due_date": due, "currency": "KRW",
                         "bill_amount": amount, "remaining_amount": amount, "status": "open_demo", "confirmed": True})
        cash_events.append(_cash_event(f"CF-{ap_id}", date.fromisoformat(due), "outflow", "purchase_order_payment",
                                       amount, "payable", ap_id, "발주 지급 일정 1회 반영"))
    capex_plans = [{"capex_id": "CAPEX-DEMO-001", "description": "검사장비 교체 시연안",
                    "planned_date": "2027-01-15", "amount_krw": 450_000_000,
                    "status": "proposed", "decision_required": True, "scenario_status": "planned_demo"}]
    obligations.append({"obligation_id": "CAPEX-DEMO-001", "obligation_type": "capex",
                        "due_date": "2027-01-15", "amount": 450_000_000, "currency": "KRW",
                        "status": "proposed"})
    cash_events.append(_cash_event("CF-CAPEX-DEMO-001", date(2027, 1, 15), "outflow", "capex_payment",
                                   450_000_000, "capex_plan", "CAPEX-DEMO-001", "투자 연기 대안 비교용 예정 지출"))

    open_ar = sum(r["remaining_amount"] for r in receivables)
    open_ap = sum(r["remaining_amount"] for r in payables)
    inventory_value = sum(current_inventory[m[0]][0] * current_inventory[m[0]][3] for m in MATERIALS)
    assets = 3_200_000_000 + open_ar + inventory_value + 12_000_000_000
    liabilities = open_ap + 1_800_000_000 + 250_000_000 + 100_000_000
    balance_supplement = [{"as_of": iso(AS_OF), "cash_krw": 3_200_000_000,
                           "accounts_receivable_krw": open_ar, "inventory_value_krw": inventory_value,
                           "fixed_assets_net_krw": 12_000_000_000,
                           "accounts_payable_krw": open_ap, "loan_principal_krw": 1_800_000_000,
                           "accrued_payroll_krw": 250_000_000, "other_accruals_krw": 100_000_000,
                           "equity_krw": assets - liabilities, "total_assets_krw": assets,
                           "total_liabilities_and_equity_krw": liabilities + assets - liabilities,
                           "generated_data": True}]
    interest = 48_000_000
    other_nonoperating = 6_000_000
    income_tax = 102_000_000
    net_income = internal_reference["operating_profit_krw"] + other_nonoperating - interest - income_tax
    income_supplement = [{"period": internal_reference["month"],
                          "internal_financial_record_id": internal_reference["financial_record_id"],
                          "internal_revenue_reference_krw": internal_reference["revenue_krw"],
                          "internal_operating_profit_reference_krw": internal_reference["operating_profit_krw"],
                          "other_nonoperating_income_demo_krw": other_nonoperating,
                          "interest_expense_demo_krw": interest, "income_tax_demo_krw": income_tax,
                          "net_income_calculated_krw": net_income,
                          "calculation_basis": "내부 영업이익 + 비영업수익 - 금융비용 - 법인세",
                          "source_categories": ["INTERNAL", "ERP"],
                          "generated_data": True,
                          "exclude_internal_revenue_and_operating_profit_from_reaggregation": True}]
    data["finance.json"] = {"cash_accounts": cash_accounts, "cash_flow_events": sorted(cash_events, key=lambda x: (x["date"], x["cash_event_id"])),
                            "loan_contracts": loan_contracts, "debt_schedules": debt_schedules,
                            "receivables": receivables, "payables": payables,
                            "scheduled_obligations": obligations,
                            "balance_sheet_supplement": balance_supplement,
                            "income_statement_supplement": income_supplement}

    # Foreign contracts keep contract-currency amounts; no invented KRW market rate is stored.
    foreign_exposures = [
        {"exposure_id": "FX-AR-DEMO-001", "exposure_type": "contracted_receivable",
         "source_order_id": "SO-FUT-04", "customer_id": "C03", "counterparty": CUSTOMERS[2][1],
         "contract_currency": "USD", "amount_contract_currency": 1_425_500,
         "expected_invoice_date": "2027-01-04", "expected_settlement_date": "2027-02-18",
         "applied_fx_rate": None, "valuation_krw": None, "hedge_status": "unknown",
         "included_in_krw_cash_forecast": False, "status": "planned_future_demo"},
        {"exposure_id": "FX-AP-DEMO-001", "exposure_type": "purchase_order_payable",
         "purchase_order_id": "PO-FUT-WAFER-USD", "material_id": "M01", "counterparty": "시연 해외 웨이퍼 공급사",
         "contract_currency": "USD", "amount_contract_currency": 280_000,
         "expected_invoice_date": "2027-01-20", "expected_settlement_date": "2027-02-19",
         "applied_fx_rate": None, "valuation_krw": None, "hedge_status": "unknown",
         "included_in_krw_cash_forecast": False, "status": "confirmed_future_demo"},
    ]
    data["foreign_exposure.json"] = {"foreign_exposures": foreign_exposures}
    data["people_capex.json"] = {"departments": departments, "labor_summaries": labor_summaries,
                                  "capex_plans": capex_plans}

    datasets = []
    area_files = {
        "finance.json": {"cash_flow": ["cash_accounts", "cash_flow_events", "scheduled_obligations", "balance_sheet_supplement", "income_statement_supplement"],
                         "lending_receivables_payables": ["loan_contracts", "debt_schedules", "receivables", "payables"]},
        "sales.json": {"orders": ["products", "customers", "orders", "order_lines", "deliveries"]},
        "procurement.json": {"purchasing_inventory_bom": ["suppliers", "materials", "inventory", "bom", "purchase_orders", "receipts", "inventory_opening", "inventory_movements", "production_material_requirements"]},
        "production.json": {"production_quality_delivery": ["production_history", "production_plans", "work_orders", "quality_records", "equipment_utilization"]},
        "people_capex.json": {"workforce_equipment": ["departments", "labor_summaries", "capex_plans"]},
        "foreign_exposure.json": {"lending_receivables_payables": ["foreign_exposures"]},
    }
    field_overrides = {
        "cash_flow_events": ["cash_event_id", "date", "direction", "transaction_type", "amount", "currency", "source_type", "source_id", "aggregation_key"],
        "orders": ["order_id", "customer_id", "order_date", "currency", "total_amount", "status", "confirmed", "promised_delivery_date"],
        "order_lines": ["order_line_id", "order_id", "product_id", "ordered_qty", "delivered_qty", "remaining_qty", "unit_price", "currency"],
        "inventory": ["material_id", "as_of", "on_hand_qty", "reserved_qty", "available_qty", "safety_stock_qty", "unit", "reorder_lead_days"],
        "production_plans": ["plan_id", "week_start", "product_id", "planned_qty", "work_order_id", "linked_order_line_id"],
    }
    periods = {
        "cash_accounts": {"from": "2026-12-02", "to": "2026-12-02"},
        "cash_flow_events": {"from": "2026-12-10", "to": "2027-03-01"},
        "orders": {"from": "2026-06-03", "to": "2027-03-03"},
        "production_history": {"from": "2026-06", "to": "2026-11"},
        "production_plans": {"from": "2026-12-07", "to": "2027-03-01"},
        "inventory": {"from": "2026-12-02", "to": "2026-12-02"},
    }
    for filename, filedata in data.items():
        for area, names in area_files[filename].items():
            for name in names:
                records = filedata[name]
                sample = records[0] if records else {}
                datasets.append({"dataset_id": name, "file": filename, "records_key": name,
                                 "area_key": area, "provider": "demo_erp", "source": "ERP",
                                 "generated_data": True,
                                 "observation_type": "calculated" if name in {"production_material_requirements", "income_statement_supplement"} else "observed",
                                 "period": periods.get(name, {"from": "2026-06-01", "to": "2027-03-03"}),
                                 "record_count": len(records),
                                 "fields": field_overrides.get(name, sorted(set.intersection(*(set(row) for row in records)) if records else set())),
                                 "unit": DATASET_META.get(name, (None, None, "mixed", None))[2],
                                 "currency": "KRW" if DATASET_META.get(name, (None, None, "", None))[2] == "KRW" else None,
                                 "assumption_or_relationship": DATASET_META.get(name, (None, None, None, "Generated demo data"))[3],
                                 "related_datasets": [],
                                 "real_erp_replacement_fields": sorted(set.union(*(set(row) for row in records)) if records else set())})
    for item in datasets:
        name = item["dataset_id"]
        item["related_datasets"] = {
            "cash_flow_events": ["receivables", "payables", "debt_schedules", "scheduled_obligations", "capex_plans"],
            "order_lines": ["orders", "products", "deliveries", "production_plans"],
            "production_material_requirements": ["production_plans", "bom", "inventory"],
            "inventory_movements": ["inventory_opening", "receipts", "production_history", "bom"],
            "foreign_exposures": ["orders", "purchase_orders"],
        }.get(name, [])
    manifest = {
        "dataset_id": "dayribbon-hanbit-erp-demo",
        "version": VERSION,
        "target_company_id": COMPANY_ID,
        "company_key": COMPANY_KEY,
        "company_name": COMPANY_NAME,
        "demo_mode_only": True,
        "as_of_date": iso(AS_OF),
        "data_period": {"historical_from": "2026-06-01", "historical_to": "2026-11-30",
                        "forecast_from": "2026-12-02", "forecast_to": "2027-03-03"},
        "source": "ERP", "provider": "demo_erp", "generated_data": True,
        "random_seed": SEED,
        "generation_assumptions": [
            "모든 신규 ERP 행은 시연용 생성 데이터이며 실ERP 원천이 아니다.",
            "월별 주문액·BOM·재고·납기·비용은 기존 기업 규모에 맞춘 가정이다.",
            "2026-12-02 이후 날짜는 예정·확정 주문·계획·추정 시나리오다.",
            "BOM lot/수량 및 단가는 실반도체 공정 규격이나 시장가격 검증값이 아니다.",
            "KRW cash_flow_events만 현금흐름에 집계하며 각 이벤트는 연결 문서를 한 번만 참조한다.",
            "labor_summaries는 내부 financial_monthly labor_cost에 중복 합산하지 않는다.",
            "외화 노출은 Finance API 환율 미조회 상태이며 KRW 현금흐름·외화 시계열에 가짜 환율을 만들지 않는다.",
        ],
        "internal_reference": internal_reference,
        "datasets": datasets,
    }
    return data, manifest


def validate_payload(data: dict, manifest: dict) -> list[str]:
    errors = []
    dataset_map = {d["dataset_id"]: d for d in manifest["datasets"]}
    for d in manifest["datasets"]:
        rows = data[d["file"]][d["records_key"]]
        if len(rows) != d["record_count"]:
            errors.append(f"{d['dataset_id']}: row count mismatch")
        for index, row in enumerate(rows):
            for required in d["fields"]:
                if required not in row:
                    errors.append(f"{d['dataset_id']}[{index}]: missing {required}")
                    break
    known_products = {p[0] for p in PRODUCTS}
    known_customers = {c[0] for c in CUSTOMERS}
    known_materials = {m[0] for m in MATERIALS}
    sales = data["sales.json"]
    lines = {r["order_line_id"]: r for r in sales["order_lines"]}
    orders = {r["order_id"] for r in sales["orders"]}
    delivered = {}
    for row in sales["order_lines"]:
        if row["product_id"] not in known_products or row["order_id"] not in orders:
            errors.append(f"invalid order/product reference: {row['order_line_id']}")
        if row["delivered_qty"] < 0 or row["delivered_qty"] > row["ordered_qty"]:
            errors.append(f"delivery exceeds order: {row['order_line_id']}")
        if row["remaining_qty"] != row["ordered_qty"] - row["delivered_qty"]:
            errors.append(f"order balance mismatch: {row['order_line_id']}")
        delivered[row["order_line_id"]] = 0
    for shipment in sales["deliveries"]:
        if shipment["order_line_id"] not in lines:
            errors.append(f"unknown delivered order line: {shipment['delivery_id']}")
            continue
        delivered[shipment["order_line_id"]] += shipment["delivered_qty"]
        if delivered[shipment["order_line_id"]] > lines[shipment["order_line_id"]]["ordered_qty"]:
            errors.append(f"shipment quantity exceeds order: {shipment['delivery_id']}")
    prod = data["production.json"]
    for row in prod["production_history"]:
        if row["good_qty"] + row["defect_qty"] != row["produced_qty"]:
            errors.append(f"production quality mismatch: {row['production_record_id']}")
    procurement = data["procurement.json"]
    for row in procurement["bom"]:
        if row["product_id"] not in known_products or row["material_id"] not in known_materials:
            errors.append(f"invalid BOM reference: {row['bom_id']}")
    inventory = {r["material_id"]: r for r in procurement["inventory"]}
    for movement in procurement["inventory_movements"]:
        if movement["material_id"] not in inventory:
            errors.append(f"invalid inventory movement reference: {movement['movement_id']}")
    for material_id, snapshot in inventory.items():
        history = sum(m["quantity"] for m in procurement["inventory_movements"]
                      if m["material_id"] == material_id and m["date"] <= iso(AS_OF))
        if abs(history - snapshot["on_hand_qty"]) > 1e-7:
            errors.append(f"inventory movement balance mismatch: {material_id} ({history} != {snapshot['on_hand_qty']})")
        if snapshot["on_hand_qty"] - snapshot["reserved_qty"] != snapshot["available_qty"]:
            errors.append(f"inventory available mismatch: {material_id}")
    finance = data["finance.json"]
    events = finance["cash_flow_events"]
    event_keys = [e["aggregation_key"] for e in events]
    if len(event_keys) != len(set(event_keys)):
        errors.append("duplicate cash flow aggregation key")
    for e in events:
        if e["amount_krw"] != e["amount"] or not e["forecast_included"]:
            errors.append(f"cash flow event should be a single KRW forecast input: {e['cash_event_id']}")
    balance = finance["balance_sheet_supplement"][0]
    if balance["total_assets_krw"] != balance["total_liabilities_and_equity_krw"]:
        errors.append("balance sheet is not balanced")
    if any(x["applied_fx_rate"] is not None or x["valuation_krw"] is not None
           for x in data["foreign_exposure.json"]["foreign_exposures"]):
        errors.append("generated foreign exposure must not invent FX valuation")
    # Compute from opening cash and source events; the low-cash scenario is not stored as a KPI.
    balance_cash = finance["cash_accounts"][0]["available_balance"]
    min_cash = balance_cash
    end_cash = balance_cash
    for event in events:
        end_cash += event["amount_krw"] if event["direction"] == "inflow" else -event["amount_krw"]
        min_cash = min(min_cash, end_cash)
    if min_cash >= 1_000_000_000 or end_cash >= 0:
        errors.append("cash source events do not create the documented low-cash scenario")
    if manifest["target_company_id"] != COMPANY_ID or manifest["company_key"] != COMPANY_KEY:
        errors.append("manifest is not scoped to the target demo company")
    return errors


def write_package(data: dict, manifest: dict) -> Path:
    errors = validate_payload(data, manifest)
    if errors:
        raise RuntimeError("데이터 검증 실패: " + "; ".join(errors[:12]))
    serialized = {name: (json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
                  for name, payload in data.items()}
    manifest["files"] = {name: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
                         for name, body in sorted(serialized.items())}
    manifest["package_sha256"] = hashlib.sha256("".join(
        f"{name}:{hashlib.sha256(body).hexdigest()}\n" for name, body in sorted(serialized.items())
    ).encode()).hexdigest()
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    if OUTPUT.exists():
        existing_manifest = OUTPUT / "manifest.json"
        if existing_manifest.exists() and json.loads(existing_manifest.read_text(encoding="utf-8")).get("package_sha256") == manifest["package_sha256"]:
            return OUTPUT
        raise FileExistsError(f"기존 생성 디렉터리를 덮어쓰지 않습니다: {OUTPUT}")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".hanbit-erp-v1-", dir=OUTPUT.parent) as temp:
        stage = Path(temp)
        for name, body in serialized.items():
            (stage / name).write_bytes(body)
        (stage / "manifest.json").write_bytes(manifest_bytes)
        os.replace(stage, OUTPUT)
    return OUTPUT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="명시적으로 생성 파일을 저장합니다")
    args = parser.parse_args()
    reference = read_internal_reference()
    data, manifest = build_payload(reference)
    errors = validate_payload(data, manifest)
    if errors:
        raise SystemExit("데이터 검증 실패: " + "; ".join(errors[:12]))
    summary = {"version": VERSION, "dataset_count": len(manifest["datasets"]),
               "record_counts": {d["dataset_id"]: d["record_count"] for d in manifest["datasets"]},
               "demo_cash_window": manifest["data_period"]}
    if args.write:
        summary["saved_to"] = str(write_package(data, manifest).relative_to(ROOT))
    else:
        summary["mode"] = "dry_run"
        summary["hint"] = "review output, then pass --write to store files"
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
