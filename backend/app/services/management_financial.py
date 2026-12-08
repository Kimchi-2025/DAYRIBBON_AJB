"""완료된 월의 내부 재무 및 거래처 실적."""
import calendar
from datetime import date
from decimal import Decimal

from ..models import FinancialMonthly, ProductMonthly, CustomerMonthly
from .kpi_service import _d, _div, _growth


def _ratio(a, b):
    result, _ = _div(_d(a), _d(b))
    return float(result * 100) if result is not None else None


def _growth_rate(a, b):
    result, _ = _growth(_d(a), _d(b))
    return float(result) if result is not None else None


def _last_day(month):
    year, number = map(int, month.split("-"))
    return date(year, number, calendar.monthrange(year, number)[1])


def _origin(rows, company):
    methods = {row.registration_method for row in rows if row.registration_method}
    unknown = any(not row.registration_method for row in rows)
    if unknown and company.name.startswith("(데모)"):
        return True
    if rows and not unknown and methods.issubset({"manual", "upload"}):
        return False
    return None


def financial_report(db, company, as_of, allow_generated, concentration_setting=None):
    cutoff = date.fromisoformat(as_of)
    fins = db.query(FinancialMonthly).filter_by(company_id=company.id).order_by(FinancialMonthly.month).all()
    def permitted(row):
        # 확인되지 않은 출처는 생성 데이터 사용 금지 설정에서 보수적으로 제외한다.
        return allow_generated or _origin([row], company) is False
    completed = [r for r in fins if _last_day(r.month) <= cutoff and permitted(r)]
    if not completed:
        return {"status": "unavailable", "value": None, "as_of": as_of,
                "limitations": ["조회 가능한 완료 월 재무 데이터가 없습니다."]}
    latest = completed[-1]
    month = latest.month
    by_month = {r.month: r for r in completed}
    year, number = map(int, month.split("-"))
    prev_month = f"{year - (number == 1):04d}-{12 if number == 1 else number - 1:02d}"
    yoy_month = f"{year-1:04d}-{number:02d}"
    prev, yoy = by_month.get(prev_month), by_month.get(yoy_month)
    month_index = year * 12 + number - 1
    trend_start = month_index - 11
    recent = [r for r in completed if int(r.month[:4]) * 12 + int(r.month[5:]) - 1 >= trend_start]
    equity = latest.assets - latest.liabilities if latest.assets is not None and latest.liabilities is not None else None
    products = [r for r in db.query(ProductMonthly).filter_by(company_id=company.id, month=month).all() if permitted(r)]
    customers = [r for r in db.query(CustomerMonthly).filter_by(company_id=company.id, month=month).all() if permitted(r)]
    customer_total = sum(Decimal(str(r.revenue)) for r in customers if r.revenue is not None)
    product_rows = [{"name": r.product_name, "revenue": r.revenue, "cost": r.cost,
                     "profit": r.revenue - r.cost if r.revenue is not None and r.cost is not None else None,
                     "margin_percent": _ratio(r.revenue - r.cost, r.revenue) if r.revenue is not None and r.cost is not None else None,
                     "revenue_share_percent": _ratio(r.revenue, sum((Decimal(str(x.revenue)) for x in products if x.revenue is not None), Decimal(0))) if r.revenue is not None else None}
                    for r in products]
    customer_rows = [{"name": r.customer_name, "revenue": r.revenue,
                      "concentration_percent": _ratio(r.revenue, customer_total)} for r in customers]
    setting = concentration_setting or {}
    periods = {"monthly": 1, "rolling_3_months": 3}
    count = periods.get(setting.get("period"))
    months = [f"{(month_index - i) // 12:04d}-{(month_index - i) % 12 + 1:02d}" for i in reversed(range(count or 0))]
    concentration_rows = [r for r in db.query(CustomerMonthly).filter(CustomerMonthly.company_id == company.id, CustomerMonthly.month.in_(months)).all() if permitted(r)] if months else []
    totals = {m: sum((Decimal(str(r.revenue)) for r in concentration_rows if r.month == m and r.revenue is not None), Decimal(0)) for m in months}
    complete = bool(months) and all(m in by_month and by_month[m].revenue is not None and totals[m] > 0 and abs(totals[m] - Decimal(str(by_month[m].revenue))) < Decimal('0.01') and all(r.revenue is not None and r.revenue >= 0 and r.customer_name for r in concentration_rows if r.month == m) for m in months)
    grouped = {}
    for row in concentration_rows:
        if row.revenue is not None and row.customer_name:
            grouped[row.customer_name] = grouped.get(row.customer_name, Decimal(0)) + Decimal(str(row.revenue))
    denominator = sum(totals.values(), Decimal(0))
    concentration = {"period": {"from": months[0] + '-01', "to": _last_day(months[-1]).isoformat()} if months else None,
                     "status": "available" if complete else "insufficient_data", "threshold": setting.get("value"),
                     "customers": [{"name": name, "revenue": float(revenue), "concentration_percent": _ratio(revenue, denominator) if complete else None} for name, revenue in grouped.items()]}
    generated = _origin(recent + products + customers + concentration_rows, company)
    cost_fields = ("raw_material_cost", "labor_cost", "other_cost")
    latest_costs = [getattr(latest, key) for key in cost_fields]
    previous_costs = [getattr(prev, key) for key in cost_fields] if prev else []
    cost_growth = _growth_rate(sum(latest_costs), sum(previous_costs)) if previous_costs and all(x is not None for x in latest_costs + previous_costs) else None
    profit_bridge = None
    if prev and all(x is not None for x in (latest.revenue, prev.revenue, latest.operating_profit,
                                            prev.operating_profit, latest.raw_material_cost,
                                            prev.raw_material_cost, latest.labor_cost, prev.labor_cost,
                                            latest.other_cost, prev.other_cost)):
        revenue_delta = latest.revenue - prev.revenue
        material_delta = latest.raw_material_cost - prev.raw_material_cost
        labor_delta = latest.labor_cost - prev.labor_cost
        other_delta = latest.other_cost - prev.other_cost
        contributions = {"revenue": revenue_delta, "materials": -material_delta,
                         "labor": -labor_delta, "other_cost": -other_delta}
        total_delta = latest.operating_profit - prev.operating_profit
        contribution_total = sum(contributions.values())
        profit_bridge = {
            "previous_month": prev.month, "current_month": latest.month,
            "previous_operating_profit": prev.operating_profit,
            "current_operating_profit": latest.operating_profit,
            "operating_profit_change": total_delta,
            "contributions": contributions,
            "reconciliation_difference": total_delta - contribution_total,
            "reconciles": total_delta == contribution_total,
            "cost_changes": {name: {"change": delta, "change_percent": _growth_rate(new, old)}
                             for name, new, old, delta in (
                                 ("materials", latest.raw_material_cost, prev.raw_material_cost, material_delta),
                                 ("labor", latest.labor_cost, prev.labor_cost, labor_delta),
                                 ("other", latest.other_cost, prev.other_cost, other_delta))},
            "interpretation": "accounting_change_bridge_not_causal_attribution",
        }
    current_month = cutoff.strftime("%Y-%m")
    pending = next((r for r in fins if r.month == current_month and _last_day(r.month) > cutoff and permitted(r)), None)
    value = {"revenue": latest.revenue, "operating_profit": latest.operating_profit,
             "operating_margin_percent": _ratio(latest.operating_profit, latest.revenue),
             "net_income": latest.net_income, "net_margin_percent": _ratio(latest.net_income, latest.revenue),
             "revenue_mom_percent": _growth_rate(latest.revenue, prev.revenue if prev else None),
             "revenue_yoy_percent": _growth_rate(latest.revenue, yoy.revenue if yoy else None),
             "cost_growth_mom_percent": cost_growth,
             "debt_ratio_percent": _ratio(latest.liabilities, equity),
             "current_ratio_percent": _ratio(latest.current_assets, latest.current_liabilities),
             "costs": {"materials": latest.raw_material_cost, "labor": latest.labor_cost, "other": latest.other_cost},
             "operating_profit_change_bridge": profit_bridge,
             "previous_month_costs": {"month": prev.month, "revenue": prev.revenue, "operating_profit": prev.operating_profit,
                                      "materials": prev.raw_material_cost, "labor": prev.labor_cost, "other": prev.other_cost} if prev else None,
             "trend": [{"month": r.month, "revenue": r.revenue, "operating_profit": r.operating_profit,
                        "operating_margin_percent": _ratio(r.operating_profit, r.revenue)} for r in recent],
             "trend_position": {
                 "months": len(recent),
                 "operating_profit_min": min((r.operating_profit for r in recent if r.operating_profit is not None), default=None),
                 "operating_profit_max": max((r.operating_profit for r in recent if r.operating_profit is not None), default=None),
                 "current_operating_profit_percentile": _ratio(
                     sum(1 for r in recent if r.operating_profit is not None and r.operating_profit <= latest.operating_profit),
                     sum(1 for r in recent if r.operating_profit is not None)) if latest.operating_profit is not None else None,
                 "revenue_min": min((r.revenue for r in recent if r.revenue is not None), default=None),
                 "revenue_max": max((r.revenue for r in recent if r.revenue is not None), default=None),
             },
             "products": product_rows, "customers": customer_rows, "customer_concentration": concentration,
             "current_month_full_period": {"month": pending.month, "revenue": pending.revenue, "status": "period_data_not_completed"} if pending else None}
    return {"company_id": company.id, "metric": "financial_report", "value": value,
            "period": {"from": month + "-01", "to": _last_day(month).isoformat()}, "as_of": as_of,
            "unit": "mixed", "currency": "KRW", "source": "INTERNAL", "provider": "dayribbon internal data manager",
            "generated_data": generated, "observation_type": "calculated", "status": "partial" if not products or not customers or any(value[x] is None for x in ("net_income", "debt_ratio_percent", "current_ratio_percent", "revenue_mom_percent", "revenue_yoy_percent")) else "available",
            "calculation_basis": "월별 내부 실적, 비용 상세의 추가 합산 없음",
            "source_ref": ["financial_monthly", "product_monthly", "customer_monthly"],
            "assumptions": [], "limitations": ["ERP 인건비는 합산하지 않음", "완료되지 않은 월은 확정 실적에서 제외"]}
