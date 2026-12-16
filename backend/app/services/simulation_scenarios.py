"""원천 ERP 전망과 같은 기간에 시뮬레이션 가정만 적용한다."""
from collections import defaultdict
from datetime import date as Date, timedelta
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ..models import Company, CompanyAnalysisSettings, FinancialMonthly
from .analysis_context import _template_settings
from .erp_provider_factory import select_erp_provider
from .external_erp_provider import ERPProviderError
from .management_analysis import _records
from .management_calculations import cash_forecast
from .management_financial import _last_day, _origin
from .management_operations import inventory_analysis
from .simulation import _severity

Kind = Literal["cash", "inventory", "external"]
Scope = Literal["confirmed", "all_planned"]
Units = Annotated[Decimal, Field(gt=0, le=1e12, max_digits=16, decimal_places=6)]
Money = Annotated[int, Field(ge=0, le=10**14)]
Number = Annotated[float, Field(allow_inf_nan=False, ge=-100, le=100)]


class Inputs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    analysis_result_id: int | None = Field(default=None, gt=0)
    strategy_id: str | None = Field(default=None, max_length=100)
    meeting_id: int | None = Field(default=None, gt=0)


class DateChange(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    date: Date


class Payment(BaseModel):
    date: Date
    amount: Money = Field(gt=0)


class Capex(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    mode: Literal["execute", "hold", "move", "split"]
    date: Date | None = None
    payments: list[Payment] = Field(default_factory=list, max_length=8)


class CashInputs(Inputs):
    kind: Literal["cash"] = "cash"
    financing: Payment | None = None
    capex: Capex | None = None
    collection: DateChange | None = None
    payment: DateChange | None = None


class Receipt(BaseModel):
    date: Date
    quantity: Units


class ReceiptChange(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    parts: list[Receipt] = Field(min_length=1, max_length=8)


class InventoryInputs(Inputs):
    kind: Literal["inventory"] = "inventory"
    material_id: str | None = Field(default=None, max_length=120)
    scope: Scope = "all_planned"
    receipt: ReceiptChange | None = None
    purchase: Receipt | None = None


class ExternalInputs(Inputs):
    kind: Literal["external"] = "external"
    months: int = Field(default=12, ge=1, le=12)
    fx_change_pct: Number = 0
    rate_change_pct: Number = 0
    material_change_pct: Number = 0
    revenue_change_pct: Number = 0
    annual_fx_inflows: Money | None = None
    annual_import_cost: Money | None = None
    debt_amount: Money | None = None
    annual_material_cost: Money | None = None
    annual_revenue: Money | None = None


ScenarioInputs = Annotated[CashInputs | InventoryInputs | ExternalInputs, Field(discriminator="kind")]


def _erp_data(db, user, areas):
    provider = select_erp_provider(db, user)
    if provider is None:
        raise HTTPException(403, "기업 설정에서 ERP 데이터 분석을 켜야 합니다.")
    try:
        provider.availability(db, user)
    except ERPProviderError as exc:
        raise HTTPException(403, "선택한 ERP 출처에 연결할 수 없습니다.") from exc
    if provider.metadata.get("provider") != "demo_erp":
        raise HTTPException(403, "현재 외부 ERP 데이터 범위로는 기존 시뮬레이션을 안전하게 계산할 수 없습니다.")
    if "cash_flow" in areas and not provider.supports_analysis("cash_flow"):
        raise HTTPException(422, "선택한 ERP 출처는 현금흐름 시뮬레이션에 필요한 완전한 데이터를 제공하지 않습니다.")
    if "purchasing_inventory_bom" in areas and not provider.supports_analysis("inventory"):
        raise HTTPException(422, "선택한 ERP 출처는 재고 시뮬레이션에 필요한 완전한 데이터를 제공하지 않습니다.")
    grouped = defaultdict(list)
    for area in areas:
        for row in _records(provider, db, user, area):
            grouped[row["dataset_id"]].append(row)
    meta = provider.metadata
    start = Date.fromisoformat(meta["erp_snapshot_as_of"])
    return grouped, start, {"source": "ERP", "provider": meta.get("provider"),
                            "version": meta.get("version"), "snapshot_id": meta.get("snapshot_id"),
                            "generated_data": meta.get("generated_data"), "from": start.isoformat(),
                            "to": (start + timedelta(days=91)).isoformat()}


def _date(value, start, *, horizon=91):
    if not start < value <= start + timedelta(days=horizon):
        raise HTTPException(422, "변경일을 기준일 이후 허용 기간으로 입력하세요.")
    return value.isoformat()


def _chosen(items, identifier, field):
    match = next((row for row in items if row[field] == identifier), None)
    if match is None:
        raise HTTPException(422, "현재 전망에서 변경 가능한 항목을 선택하세요.")
    return match


def _cash_summary(forecast):
    return {"opening": forecast["daily"][0]["balance"], "minimum": forecast["minimum_balance"],
            "first_below_threshold": forecast["first_below_minimum"],
            "first_shortage": forecast["first_cash_shortage"],
            "required_liquidity": forecast["required_liquidity"], "closing": forecast["daily"][-1]["balance"]}


def _comparison(meta, unit, threshold, baseline, changed, series, limits, **options):
    deltas = {key: (changed[key] - value if isinstance(value, (int, float))
                    and not isinstance(value, bool) and isinstance(changed.get(key), (int, float)) else None)
              for key, value in baseline.items()}
    return {**meta, "status": "available", "unit": unit, "threshold": threshold,
            "baseline": baseline, "changed": changed, "deltas": deltas, "series": series,
            "limitations": limits, "options": options}


def cash_scenario(db, user, inputs, settings):
    grouped, start, meta = _erp_data(db, user, ("cash_flow", "lending_receivables_payables"))
    as_of = meta["from"]
    minimum = settings["goals"]["minimum_operating_cash"]["value"]
    accounts, events = grouped.get("cash_accounts"), grouped.get("cash_flow_events")
    if not accounts or not events or any(row.get("as_of") != as_of for row in accounts):
        raise ValueError("기준일 현금 자료 부족")
    baseline = cash_forecast(accounts, events, as_of, minimum, "base")
    if baseline is None:
        raise ValueError("원화 계좌 잔액 부족")
    options = defaultdict(list)
    for row in events:
        if as_of < row["date"] <= meta["to"] and row["source_type"] in {"capex_plan", "receivable", "payable", "obligation"}:
            kind = {"obligation": "payable"}.get(row["source_type"], row["source_type"])
            options[kind].append({"id": row["aggregation_key"], "reference": row["source_id"],
                                  "date": row["date"], "amount": row["amount_krw"],
                                  "label": row.get("transaction_type")})

    changes = []
    adjusted = [dict(row) for row in events if row["source_type"] != "capex_plan"]
    for change, kind, label in [(inputs.collection, "receivable", "수금"), (inputs.payment, "payable", "지급")]:
        if change:
            original = _chosen(options[kind], change.id, "id")
            day = _date(change.date, start, horizon=366)
            _chosen(adjusted, change.id, "aggregation_key")["date"] = day
            changes.append({"label": label, "reference": original["reference"],
                            "before": [original], "after": [{"date": day, "amount": original["amount"]}]})

    if inputs.capex:
        plan = inputs.capex
        original = _chosen(options["capex_plan"], plan.id, "id")
        event = _chosen(events, plan.id, "aggregation_key")
        payments = []
        if plan.mode == "execute":
            payments = [{"date": original["date"], "amount": original["amount"]}]
        elif plan.mode == "move":
            if not plan.date:
                raise HTTPException(422, "변경할 투자 지급일을 입력하세요.")
            payments = [{"date": _date(plan.date, start, horizon=366), "amount": original["amount"]}]
        elif plan.mode == "split":
            if len(plan.payments) < 2 or sum(p.amount for p in plan.payments) != original["amount"]:
                raise HTTPException(422, "투자 분할 지급은 두 건 이상이며 합계가 기존 금액과 같아야 합니다.")
            payments = [{"date": _date(p.date, start, horizon=366), "amount": p.amount} for p in plan.payments]
        for index, item in enumerate(payments):
            adjusted.append({**event, "aggregation_key": f"simulation:capex:{index}",
                             "date": item["date"], "amount_krw": item["amount"]})
        changes.append({"label": "설비투자", "reference": original["reference"], "before": [],
                        "after": payments, "mode": plan.mode})
    if inputs.financing:
        funding = {"date": _date(inputs.financing.date, start), "amount": inputs.financing.amount}
        adjusted.append({"aggregation_key": "simulation:financing", "source_type": "scenario_funding",
                         "direction": "inflow", "currency": "KRW", "date": funding["date"],
                         "amount_krw": funding["amount"]})
        changes.append({"label": "추가 조달", "before": [], "after": [funding]})

    forecast = cash_forecast(accounts, adjusted, as_of, minimum, "investment", extra_types=("scenario_funding",))
    series = [{"date": before["date"], "baseline": before["balance"], "changed": after["balance"]}
              for before, after in zip(baseline["daily"], forecast["daily"], strict=True)]
    result = _comparison(meta, "KRW", minimum, _cash_summary(baseline), _cash_summary(forecast), series,
                         ["원화 일말 전망입니다. 별도 외화 결제 및 일중 잔액을 반영하지 않습니다.",
                          "기본 전망에는 설비투자가 포함되지 않습니다. 13주 이후로 이동한 지급은 차트 기간 밖입니다.",
                          "추가 조달의 이자·상환 비용은 반영하지 않으며 기존 대출 만기와 상환액은 유지합니다."],
                         **{key: options[key] for key in ("capex_plan", "receivable", "payable")})
    result["changes"] = changes
    return result


def _inventory_summary(material, scope):
    forecast = material["scenarios"][scope]
    low = min([material["on_hand_qty"], *(x["balance"] for x in forecast["trajectory"])])
    return {"minimum": low, "first_shortage": (forecast["first_shortage"] or {}).get("date"),
            "maximum_shortage": forecast["maximum_shortage_qty"],
            "below_safety": forecast["safety_stock_top_up_qty"] > 0}


def inventory_scenario(db, user, inputs):
    grouped, start, meta = _erp_data(db, user, ("orders", "purchasing_inventory_bom", "production_quality_delivery"))
    as_of = meta["from"]
    materials = inventory_analysis(grouped, as_of)
    if not materials:
        raise ValueError("기준일 재고 자료 부족")
    material = _chosen(materials, inputs.material_id or materials[0]["material_id"], "material_id")
    mid, unit = material["material_id"], material["unit"]
    adjusted = list(grouped["receipts"])
    receipts = [{"id": row["receipt_id"], "reference": row["purchase_order_id"], "date": row["expected_date"],
                 "quantity": row["expected_qty"]} for row in material["expected_receipts"] if row["unit"] == unit]
    changes, cost = [], None
    if inputs.receipt:
        original = _chosen(receipts, inputs.receipt.id, "id")
        receipt = _chosen(adjusted, inputs.receipt.id, "receipt_id")
        if sum(part.quantity for part in inputs.receipt.parts) != Decimal(str(original["quantity"])):
            raise HTTPException(422, "변경 입고 수량의 합계가 기존 입고량과 같아야 합니다.")
        adjusted.remove(receipt)
        parts = [{"date": _date(part.date, start, horizon=366), "quantity": float(part.quantity)}
                 for part in inputs.receipt.parts]
        for index, part in enumerate(parts):
            adjusted.append({**receipt, "receipt_id": f"simulation:receipt:{index}",
                             "expected_date": part["date"], "expected_qty": part["quantity"]})
        changes.append({"label": "기존 입고", "reference": original["reference"], "before": [original], "after": parts})
    if inputs.purchase:
        purchase = {"date": _date(inputs.purchase.date, start), "quantity": float(inputs.purchase.quantity)}
        adjusted.append({"receipt_id": "simulation:purchase", "material_id": mid, "unit": unit,
                         "status": "expected", "expected_date": purchase["date"], "expected_qty": purchase["quantity"]})
        changes.append({"label": "추가 구매", "before": [], "after": [purchase]})
        actual_orders = [row for row in grouped["purchase_orders"]
                         if row.get("material_id") == mid and row.get("status") == "received"
                         and row.get("order_date", "9999") <= as_of and row.get("unit") == unit
                         and row.get("currency") and row.get("unit_price") is not None]
        if actual_orders:
            price = max(actual_orders, key=lambda row: row["order_date"])
            cost = {"amount": float(Decimal(str(price["unit_price"])) * inputs.purchase.quantity),
                    "currency": price["currency"], "unit_price": price["unit_price"],
                    "date": price["order_date"], "reference": price["purchase_order_id"]}

    changed = material
    if changes:
        changed = _chosen(inventory_analysis({**grouped, "receipts": adjusted}, as_of), mid, "material_id")
    base_points = {row["date"]: row["balance"] for row in material["scenarios"][inputs.scope]["trajectory"]}
    new_points = {row["date"]: row["balance"] for row in changed["scenarios"][inputs.scope]["trajectory"]}
    levels = [material["on_hand_qty"]] * 2
    series = []
    for day in sorted({as_of, meta["to"], *base_points, *new_points}):
        levels = [base_points.get(day, levels[0]), new_points.get(day, levels[1])]
        series.append({"date": day, "baseline": levels[0], "changed": levels[1]})
    result = _comparison(meta, unit, material["safety_stock_qty"], _inventory_summary(material, inputs.scope),
                         _inventory_summary(changed, inputs.scope), series,
                         ["기존 BOM과 생산계획의 주간 시작일에서 소요량을 반영합니다.",
                          "기준일 현재고를 사용합니다. 예약 재고 전용 제한과 생산·납품 차질은 별도 계산하지 않습니다.",
                          "추가 구매 비용은 동일 단위로 실제 입고된 발주의 거래 단가가 있을 때의 참고액입니다."],
                         materials=[{"id": row["material_id"], "name": row["material_name"]} for row in materials],
                         receipts=receipts, material_id=mid, scope=inputs.scope)
    return {**result, "changes": changes, "purchase_cost": cost}


def external_scenario(db, user, inputs, settings):
    company = db.get(Company, user.company_id)
    as_of = Date.today()
    loans = []
    try:
        data, as_of, _ = _erp_data(db, user, ("lending_receivables_payables",))
        loans = data.get("loan_contracts", [])
    except (OSError, ValueError, HTTPException):
        pass
    prefs = settings["data_preferences"]
    rows = db.query(FinancialMonthly).filter_by(company_id=company.id).order_by(FinancialMonthly.month.desc()).all() if prefs.get("include_internal") else []
    recent = [row for row in rows if _last_day(row.month) <= as_of and
              (as_of.year * 12 + as_of.month) - (int(row.month[:4]) * 12 + int(row.month[5:])) < 13 and
              (prefs.get("allow_generated_data") is True or _origin([row], company) is False)][:12]
    observed_revenue = sum(r.revenue for r in recent) if recent else None
    annual_profit = sum(r.operating_profit for r in recent) if len(recent) == 12 else None
    variable_ratio = (sum(r.raw_material_cost + .5 * r.labor_cost for r in recent) / observed_revenue
                      if observed_revenue else None)
    variable_ratio = min(.95, max(.3, variable_ratio)) if variable_ratio is not None else .6
    defaults = {"annual_revenue": (round(observed_revenue * 12 / len(recent)) if recent else
                                   round(company.annual_revenue) if company.annual_revenue > 0 else None),
                "annual_material_cost": (round(sum(r.raw_material_cost for r in recent) * 12 / len(recent)) if recent else
                                         round(company.annual_raw_material_cost) if company.annual_raw_material_cost > 0 else None),
                "annual_fx_inflows": None, "annual_import_cost": None, "debt_amount": None}
    fixed_only = bool(loans and all(loan.get("rate_type") in {"fixed", "fixed_demo"} for loan in loans))
    if fixed_only:
        defaults["debt_amount"] = 0
    bases = {key: (getattr(inputs, key) if getattr(inputs, key) is not None else default)
             for key, default in defaults.items()}
    horizon = inputs.months / 12
    net_fx = (bases["annual_fx_inflows"] - bases["annual_import_cost"]
              if bases["annual_fx_inflows"] is not None and bases["annual_import_cost"] is not None else None)

    def impact(base, shock, multiplier=1):
        return 0 if shock == 0 else (round(base * shock / 100 * multiplier) if base is not None else None)

    values = {"fx": impact(net_fx, inputs.fx_change_pct, horizon),
              "interest": impact(bases["debt_amount"], -inputs.rate_change_pct, horizon),
              "materials": impact(bases["annual_material_cost"], -inputs.material_change_pct, horizon),
              "revenue": impact(bases["annual_revenue"], inputs.revenue_change_pct, horizon * (1-variable_ratio))}
    net = sum(values.values()) if all(value is not None for value in values.values()) else None
    grade, reason = _severity(net, annual_profit * horizon) if net is not None and annual_profit else (None, None)
    return {"status": "available" if net is not None else "partial", "source": "기업 설정 · 내부 재무 · 사용자 가정",
            "generated_data": True if fixed_only else _origin(recent, company), "unit": "KRW",
            "from": as_of.isoformat(), "months": inputs.months, "uses_erp_snapshot": bool(loans),
            "has_internal_financials": bool(recent), "financial_period": [recent[-1].month, recent[0].month] if recent else None,
            "baseline": dict.fromkeys([*values, "net"], 0), "changed": {**values, "net": net}, "deltas": {**values, "net": net},
            "options": {"defaults": defaults}, "bases": bases, "net_fx": net_fx,
            "base_sources": {key: ("사용자 가정" if getattr(inputs, key) is not None else
                                   "ERP 시연 대출 전액 고정금리" if key == "debt_amount" and fixed_only else
                                   "내부 재무 관측월 연환산" if recent and key in {"annual_material_cost", "annual_revenue"} else
                                   "기업 설정" if default is not None else "사용자 가정 필요")
                             for key, default in defaults.items()},
            "severity": grade, "severity_reason": reason, "variable_ratio": variable_ratio,
            "limitations": ["환율은 연간 외화 유입·유출의 원화 환산 노출 차이에 적용합니다. 순노출 자료가 없으면 두 항목을 입력하세요.",
                            "금리 영향은 변동금리 적용 원금이 기간 내 일정하고 즉시 재가격된다는 가정입니다.",
                            "원자재 변동률은 환율 효과를 제외한 계약통화 자체의 가격 변동입니다. 교차효과는 제외합니다.",
                            "매출 변동은 변동비를 차감한 영업이익 변화입니다. 변동비율은 원재료비와 인건비의 절반으로 근사하며 자료가 없으면 60%를 가정합니다.",
                            "위험 등급은 12개월 영업이익을 확보한 경우에만 계산하는 내부 간이 기준입니다."]}


def calculate(db, user, inputs):
    settings = _template_settings(db.get(Company, user.company_id), db.get(CompanyAnalysisSettings, user.company_id))
    try:
        if inputs.kind == "cash":
            return cash_scenario(db, user, inputs, settings)
        if inputs.kind == "inventory":
            return inventory_scenario(db, user, inputs)
        return external_scenario(db, user, inputs, settings)
    except HTTPException as exc:
        if inputs.kind != "external" and exc.status_code in (403, 404):
            return {"status": "unavailable", "reason": exc.detail}
        raise
    except (OSError, KeyError, ValueError, ArithmeticError):
        return {"status": "unavailable", "reason": "원천 데이터가 없거나 검증을 통과하지 못했습니다."}
