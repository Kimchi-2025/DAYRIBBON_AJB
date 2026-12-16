"""공통 분석 서비스: 정책이 적용된 provider를 통해 원천을 읽는다."""
from datetime import date, timedelta
import logging
from fastapi import HTTPException
from .. import config
from ..models import Company, FinancialMonthly, Membership
from .analysis_context import build_analysis_context, data_metadata
from .erp_demo_provider import VersionedDemoERPProvider
from .erp_api_provider import (
    ERPIntegrationError, ERPSnapshotExpired, ExternalERPProvider, external_erp_configured,
)
from .management_calculations import cash_forecast, order_backlog, sales_report
from .management_financial import financial_report
from .management_operations import inventory_analysis, production_analysis, foreign_exposure_analysis, purchasing_analysis, liquidity_analysis
from .finance_market_provider import FinanceMarketProvider
from .management_sensitivity import integrated_impact_analysis

logger = logging.getLogger(__name__)


def _records(provider, db, user, area):
    rows = []
    offset = 0
    while True:
        result = provider.fetch(area, db, user, limit=500, offset=offset)
        rows.extend(result["records"])
        offset += len(result["records"])
        if offset >= result["pagination"]["total_filtered"]:
            return rows
        if not result["records"]:
            raise ValueError("ERP 페이지 조회가 진행되지 않습니다.")


def _build_core(db, user, requested_as_of=None, include_external=True):
    membership = db.query(Membership).filter_by(user_id=user.id, company_id=user.company_id).first()
    if not membership:
        raise HTTPException(403, "활성 기업에 소속되어 있지 않습니다.")
    context = build_analysis_context(db, user.company_id)
    if context is None:
        raise ValueError("기업을 찾을 수 없습니다.")
    prefs = context["settings"]["data_preferences"]
    provider = None
    provider_kind = "unconfigured"
    erp_status = "unavailable"
    erp_error_reason = None
    erp_errors = {}
    if prefs.get("include_erp"):
        use_external = external_erp_configured()
        try:
            if use_external:
                provider = ExternalERPProvider()
                provider_kind = "external_erp"
            else:
                provider = VersionedDemoERPProvider()
                provider_kind = "demo_erp"
            provider.availability(db, user)
            erp_status = "available"
        except ERPSnapshotExpired:
            raise
        except HTTPException as exc:
            logger.exception("ERP provider authorization failed (HTTP %s)", exc.status_code)
            if exc.status_code not in (403, 404):
                raise
            provider = None
        except ERPIntegrationError as exc:
            logger.exception("External ERP provider initialization or authorization failed: %s", exc.kind)
            provider = None
            erp_status = "error"
            erp_error_reason = exc.kind
        except (OSError, ValueError):
            logger.exception("ERP provider initialization or authorization failed")
            provider = None
            erp_status = "error"
            erp_error_reason = "initialization_failed"
        if provider is None and use_external and config.ERP_API_FALLBACK_DEMO:
            try:
                provider = VersionedDemoERPProvider()
                provider_kind = "demo_erp"
                provider.availability(db, user)
                erp_status = "available"
                erp_error_reason = "fallback_demo_after_external_error"
            except HTTPException as exc:
                if exc.status_code not in (403, 404):
                    raise
                provider = None
            except (OSError, ValueError):
                logger.exception("ERP demo fallback initialization failed")
                provider = None
                erp_status = "error"
    as_of = requested_as_of or (provider.manifest["as_of_date"] if erp_status == "available" and provider else date.today().isoformat())
    financial = {"status": "unavailable", "value": None, "as_of": as_of}
    if prefs.get("include_internal"):
        try:
            financial = financial_report(db, db.get(Company, user.company_id), as_of, prefs.get("allow_generated_data") is True, context["settings"]["risk_thresholds"]["max_customer_concentration"])
        except (ValueError, TypeError, ArithmeticError):
            financial = {"status": "error", "value": None, "as_of": as_of}
    finance, sales = [], []
    external = {"status": "not_connected"}
    usdkrw, related_indicators = {}, []
    operations = {}
    if erp_status == "available":
        for area in ("cash_flow", "orders", "purchasing_inventory_bom", "production_quality_delivery", "lending_receivables_payables"):
            try:
                rows = _records(provider, db, user, area)
                if area == "cash_flow":
                    finance = rows
                elif area == "orders":
                    sales = rows
                else:
                    operations[area] = rows
            except ERPSnapshotExpired:
                raise
            except ERPIntegrationError as exc:
                logger.exception("ERP data loading failed for area %s: %s", area, exc.kind)
                erp_errors[area] = exc.kind
            except (OSError, ValueError, KeyError, HTTPException):
                logger.exception("ERP data loading failed for area %s", area)
                erp_errors[area] = "error"
    grouped = {}
    for row in finance + sales + [row for rows in operations.values() for row in rows]:
        grouped.setdefault(row["dataset_id"], []).append(row)
    dataset_statuses = getattr(provider, "dataset_statuses", {}) if provider else {}
    provider_generated = getattr(provider, "generated_data", True) if provider else None
    if provider_kind == "demo_erp":
        provider_generated = True

    def dataset_notes(dataset_ids):
        if not hasattr(provider, "dataset_notes"):
            return []
        return provider.dataset_notes(dataset_ids)

    def dependent_status(value, dataset_ids, current):
        if current == "error" or value is None:
            return current
        if any((dataset_statuses.get(ds) or {}).get("status") == "partial" for ds in dataset_ids):
            return "partial"
        return current
    if (financial.get("value") and financial["value"]["net_income"] is None
            and erp_status == "available" and as_of >= provider.manifest["as_of_date"]):
        month = financial["period"]["from"][:7]
        internal = db.query(FinancialMonthly).filter_by(company_id=user.company_id, month=month).first()
        for item in grouped.get("income_statement_supplement", []):
            if (internal and item.get("period") == month and item.get("internal_financial_record_id") == internal.id
                    and item.get("internal_revenue_reference_krw") == internal.revenue
                    and item.get("internal_operating_profit_reference_krw") == internal.operating_profit):
                components = [item.get("other_nonoperating_income_demo_krw"), item.get("interest_expense_demo_krw"), item.get("income_tax_demo_krw")]
                if all(v is not None for v in components):
                    net = internal.operating_profit + components[0] - components[1] - components[2]
                    financial["value"]["net_income"] = net
                    financial["value"]["net_margin_percent"] = net / internal.revenue * 100 if internal.revenue else None
                    financial["source_categories"] = ["INTERNAL", "ERP"]
                    financial["source_ref"].append("income_statement_supplement")
                    financial["generated_data"] = True
                    financial["limitations"].append("순이익에 ERP 시연 비영업·이자·세금 사용")
                break
    minimum = context["settings"]["goals"]["minimum_operating_cash"]["value"]
    common = data_metadata("ERP", "경영 분석", provider_kind, provider_generated, "calculated", "available", unit="KRW", currency="KRW")
    def result(metric, value, status, unit, basis, limits):
        return {"company_id": user.company_id, "metric": metric, "value": value,
                **common, "generated_data": provider_generated if value is not None else None,
                "unit": unit, "status": status, "as_of": as_of,
                "period": {"from": as_of, "to": as_of}, "calculation_basis": basis,
                "assumptions": [], "source_ref": metric, "limitations": list(limits)}
    cash = {}
    for scenario in ("confirmed", "base", "investment"):
        value = None
        status = erp_errors.get("cash_flow", erp_status if erp_status == "error" else "unavailable")
        try:
            if "cash_flow_events" in grouped and as_of == provider.manifest["as_of_date"]:
                value = cash_forecast(grouped.get("cash_accounts", []), grouped["cash_flow_events"], as_of, minimum, scenario)
                status = "partial" if value is not None else "unavailable"
        except (ValueError, KeyError, TypeError):
            status = "error"
        status = dependent_status(value, ["cash_accounts", "cash_flow_events"], status)
        cash[scenario] = result("cash_" + scenario, value, status, "KRW", "원화 일말 거래 합계", ["외화 결제 미반영", "일중 잔액 미확인", "계좌 기준일에만 계산", *dataset_notes(["cash_accounts", "cash_flow_events"])])
        cash[scenario]["period"] = {"from": as_of, "to": (cash[scenario]["value"]["daily"][-1]["date"] if value is not None else None)}
        cash[scenario]["source_ref"] = ["cash_accounts", "cash_flow_events"]
        cash[scenario]["debt_schedules"] = grouped.get("debt_schedules", [])
        cash[scenario]["receivable_schedule"] = grouped.get("receivables", [])
        cash[scenario]["payable_schedule"] = grouped.get("payables", [])
        cash[scenario]["scheduled_obligations"] = grouped.get("scheduled_obligations", [])
        cash[scenario]["cash_flow_includes"] = sorted({e.get("source_type") for e in grouped.get("cash_flow_events", [])})
    backlog = None
    sales_value = None
    order_status = erp_errors.get("orders", erp_status if erp_status == "error" else "unavailable")
    try:
        # 기록된 잔량은 패키지 기준일 스냅샷이므로 다른 날짜에 소급 사용하지 않는다.
        if sales and as_of == provider.manifest["as_of_date"]:
            backlog = order_backlog(grouped.get("orders", []), grouped.get("order_lines"), as_of)
            sales_value = sales_report(grouped.get("orders"), grouped.get("order_lines"), grouped.get("deliveries"), as_of)
            order_status = "available" if backlog is not None and sales_value is not None else "partial"
    except (ValueError, KeyError, TypeError, ArithmeticError):
        order_status = "error"
    order_status = dependent_status(backlog, ["orders", "order_lines"], order_status)
    sales_status = dependent_status(sales_value, ["orders", "order_lines", "deliveries"], order_status)
    if sales_value is not None and (dataset_statuses.get("deliveries") or {}).get("status") == "partial":
        delivery_rows = grouped.get("deliveries", [])
        if delivery_rows and any(row.get("order_line_id") is None or row.get("delivered_qty") is None for row in delivery_rows):
            sales_value["delivery_on_time"] = {"on_time": None, "late": None, "count": None, "percent": None, "status": "unavailable"}
            sales_value["delivery_monthly_punctuality"] = []
            sales_value["delivery_monthly"] = []
            sales_value["delivery_metrics_note"] = "라인별 배송 및 수량 미확보로 납품 실적·납기율은 계산하지 않았습니다."
    backlog_result = result("order_backlog", backlog, order_status, "contract_currency", "기준일 확정 잔량 × 계약단가", dataset_notes(["orders", "order_lines"]))
    backlog_result["source_ref"] = ["orders", "order_lines"]
    backlog_result["currency"] = None
    sales_result = result("sales", sales_value, sales_status, "mixed", "확정일·납품일 기준, 통화별 집계", ["환율 환산 없음", "고객별 수주 변화는 월별 수주로 제공", *dataset_notes(["orders", "order_lines", "deliveries"])])
    sales_result["currency"] = None
    sales_result["source_ref"] = ["orders", "order_lines", "deliveries"]
    extra = {}
    specs = (
        ("inventory", "purchasing_inventory_bom", inventory_analysis, ["purchasing_inventory_bom", "production_quality_delivery", "orders"], ["예약 배분과 계획 생산은 시연 가정", "구매 필요량은 안전재고 보충 미포함"]),
        ("production", "production_quality_delivery", production_analysis, ["production_quality_delivery"], ["설비 가동률은 OEE가 아님", "불량 원인·정비 일정·생산능력 원천 미확보"]),
        ("liquidity", "lending_receivables_payables", liquidity_analysis, ["lending_receivables_payables"], ["채권채무 잔액과 일정의 원천 범위 차이", "기간 평균 잔액 및 신용 매출·매입 원천 미확보"]),
        ("foreign_exposure", "lending_receivables_payables", foreign_exposure_analysis, ["lending_receivables_payables", "orders", "purchasing_inventory_bom"], ["환율 미적용", "헤지 후 순노출 미확인", "발주상 미래 채무는 회계상 확정 미지급금과 다름"]),
    )
    dataset_dependencies = {
        "inventory": ["inventory", "materials", "bom", "purchase_orders", "receipts", "production_material_requirements", "production_plans", "order_lines", "orders"],
        "production": ["production_history", "equipment_utilization", "production_plans", "quality_records"],
        "liquidity": ["receivables", "payables", "loan_contracts", "debt_schedules", "balance_sheet_supplement"],
        "foreign_exposure": ["foreign_exposures", "orders", "purchase_orders"],
    }
    for name, area, calculate, dependencies, limits in specs:
        status = "unavailable"
        value = None
        if erp_status == "error" or any(dep in erp_errors for dep in dependencies):
            status = "error"
        elif erp_status == "available" and as_of == provider.manifest["as_of_date"] and all(dep == "orders" and sales or dep in operations for dep in dependencies):
            try:
                value = calculate(grouped, as_of)
                if name == "production" and value is not None:
                    plan_by_id = {row["plan_id"]: row for row in value["future_plans"]}
                    material_risks = []
                    for material in extra.get("inventory", {}).get("value") or []:
                        scenario = material.get("scenarios", {}).get("all_planned", {})
                        first_shortage = scenario.get("first_shortage")
                        if not first_shortage:
                            continue
                        affected = [plan_by_id[item["plan_id"]] for item in scenario.get("affected_work_orders", [])
                                    if item.get("plan_id") in plan_by_id]
                        material_risks.append({"material_id": material["material_id"],
                                               "material_name": material.get("material_name"),
                                               "unit": material.get("unit"),
                                               "shortage_date": first_shortage["date"],
                                               "shortage_qty": first_shortage["shortage_qty"],
                                               "scenario": "계획 수요 포함", "affected_plans": affected,
                                               "affected_products": sorted({(row.get("product_id"), row.get("product_name"), row.get("unit"))
                                                                            for row in affected})})
                    value["material_shortage_risks"] = material_risks
                status = "partial" if value is not None else "unavailable"
                if name == "liquidity" and value is not None:
                    value["generated_data"] = provider_generated
            except (ValueError, KeyError, TypeError, ArithmeticError):
                status = "error"
        status = dependent_status(value, dataset_dependencies[name], status)
        entry = result(name, value, status, "mixed", "원천 데이터 기준일 및 통화·단위별 계산", [*limits, *dataset_notes(dataset_dependencies[name])])
        entry["currency"] = None
        entry["source_ref"] = dependencies
        if value is not None:
            entry["period"] = {"from": as_of, "to": (date.fromisoformat(as_of) + timedelta(days=91)).isoformat()} if name != "production" else {"from": value["monthly"][0]["month"] if value.get("monthly") else None, "to": value.get("latest_completed_month")}
        extra[name] = entry
    purchasing_status = "error" if erp_status == "error" or "purchasing_inventory_bom" in erp_errors else "unavailable"
    purchasing_value = None
    if erp_status == "available" and as_of == provider.manifest["as_of_date"] and "purchasing_inventory_bom" in operations:
        try:
            purchasing_value = purchasing_analysis(grouped, as_of)
            purchasing_status = "partial" if purchasing_value is not None else "unavailable"
        except (ValueError, KeyError, TypeError, ArithmeticError):
            purchasing_status = "error"
    purchasing_status = dependent_status(purchasing_value, ["purchase_orders", "receipts", "suppliers", "inventory", "materials"], purchasing_status)
    purchasing_result = result("purchasing", purchasing_value, purchasing_status, "mixed", "ERP 발주 금액 및 기준일 재고 평가", ["외화 발주는 원화 합계에서 제외", *dataset_notes(["purchase_orders", "receipts", "suppliers", "inventory", "materials"])])
    purchasing_result["source_ref"] = ["purchase_orders", "receipts", "suppliers", "inventory"]
    integrated_impacts = integrated_impact_analysis(
        grouped, as_of, usdkrw, cash, extra.get("foreign_exposure", {}).get("value"),
        extra.get("inventory", {}).get("value"),
        context["settings"]["goals"]["minimum_operating_cash"]["value"], related_indicators)
    snapshot_as_of = provider.manifest["as_of_date"] if erp_status == "available" else None
    if snapshot_as_of and as_of != snapshot_as_of:
        for entry in [*cash.values(), backlog_result, sales_result, *extra.values()]:
            entry["limitations"].append(f"ERP 스냅샷 기준일 {snapshot_as_of}과 조회 기준일이 달라 계산할 수 없습니다.")
    if provider is not None and hasattr(provider, "integration_metadata"):
        erp_integration = provider.integration_metadata(erp_error_reason)
    else:
        erp_integration = {
            "provider": provider_kind,
            "status": "error" if erp_status == "error" else erp_status,
            "error_reason": erp_error_reason,
            "generated_data": provider_generated,
            "generated_data_note": "기존 v4 데모 패키지" if provider_kind == "demo_erp" else "",
            "snapshot_as_of": snapshot_as_of,
            "dataset_summary": {},
            "datasets": {},
        }
    erp_integration["area_errors"] = erp_errors
    erp_integration["local_development_only"] = provider_kind == "external_erp"
    return {"company_id": user.company_id, "as_of": as_of, "erp_snapshot_as_of": snapshot_as_of, "erp_integration": erp_integration, "financial": financial, "cash_flow": cash, "sales": sales_result, "purchasing": purchasing_result, "external_environment": external,
            "integrated_impacts": integrated_impacts, "order_backlog": backlog_result, **extra,
            "limitations": [], "_grouped": grouped, "_minimum": minimum}


def _external(company_profile, as_of, include_details=True, include_market_assets=True, include_trade_catalog=True):
    market_provider = FinanceMarketProvider()
    from concurrent.futures import ThreadPoolExecutor
    # Keep the local Finance collector responsive: avoid running its heavier catalog
    # and time-series endpoints all at once, which caused read timeouts under contention.
    if include_trade_catalog:
        with ThreadPoolExecutor(max_workers=2) as pool:
            finance_job = pool.submit(market_provider.catalog, as_of, company_profile, include_details)
            trade_job = pool.submit(market_provider.trade_catalog, company_profile)
            finance_catalog, trade_catalog = finance_job.result(), trade_job.result()
    else:
        finance_catalog = market_provider.catalog(as_of, company_profile, include_details)
        trade_catalog = {"status": "not_queried", "items": [],
                         "selection": market_provider.profile_trade_selection(company_profile)}
    catalog_result = market_provider.market_catalog(as_of) if include_market_assets else {"status": "not_queried", "assets": []}
    if include_details:
        with ThreadPoolExecutor(max_workers=3) as pool:
            rate_job = pool.submit(market_provider.exchange_rate, "USD/KRW", as_of)
            index_jobs = {market: pool.submit(market_provider.market_series, market, as_of,
                                              start=(date.fromisoformat(as_of) - timedelta(days=30)).isoformat())
                          for market in ("KOSPI", "KOSDAQ")}
            rate_result = rate_job.result()
            index_results = {market: job.result() for market, job in index_jobs.items()}
    else:
        observation = next((item for item in finance_catalog.get("indicators", [])
                            if item.get("id") == "USD_KRW"), None)
        rate_result = market_provider.exchange_rate("USD/KRW", as_of, observation)
        index_results = {}
    company_profile = company_profile
    external_items = []
    for indicator in finance_catalog.get("indicators", []):
        external_items.append({**indicator, "generated_data": False,
                               "relatedness": market_provider.relevance(indicator, company_profile)})
    usdkrw = rate_result
    market_catalog = catalog_result
    market_catalog["assets"] = [{**asset, "relatedness": market_provider.relevance(asset, company_profile)}
                                for asset in market_catalog.get("assets", [])]
    market_catalog["related_assets"] = [asset for asset in market_catalog["assets"]
                                       if asset["relatedness"]["classification"] != "unconfirmed"]
    market_indices = []
    for market in index_results:
        item = index_results[market]
        latest = item.get("latest")
        market_indices.append({"id": market, "name": market, "value": latest.get("price") if latest else None,
                               "unit": item.get("unit"), "source": item.get("source"),
                               "observation_date": latest.get("time") if latest else None,
                               "frequency": item.get("resolution", "daily"), "status": item.get("status"),
                               "age_days": item.get("age_days"), "generated_data": False,
                               "relatedness": market_provider.relevance({"id": market}, company_profile)})
    related_indicators = [item for item in external_items
                          if item["relatedness"]["classification"] != "unconfirmed"]
    selected_indicators = market_provider.select_for_profile(external_items, company_profile)
    external_states = [x["status"] for x in external_items] + [usdkrw["status"], market_catalog["status"]] + [x["status"] for x in market_indices]
    finance_status = finance_catalog["status"] if finance_catalog["status"] != "available" else "partial" if any(x in {"timeout", "error", "unavailable", "stale"} for x in external_states) else "available"
    external = {"status": finance_status, "catalog": finance_catalog.get("indicators", []), "indicators": external_items,
                "related_indicators": related_indicators, "market_catalog": market_catalog,
                "selected_indicators": selected_indicators, "trade_catalog": trade_catalog,
                "market_indices": market_indices,
                "exchange_rates": [usdkrw], "news": {"status": "not_connected", "events": []},
                "source": "EXTERNAL", "provider": "Finance API", "generated_data": False,
                "limitations": ["Economic observations expose observation dates but not release dates or vintages; exact historical point-in-time reconstruction is unavailable.", "Stale values include their age and are not current real-time values.", "Foreign exchange conversion and combined market impact are not applied."]}
    external["news_analysis"] = market_provider.existing_event_analysis(end=as_of)
    return external, usdkrw, related_indicators


from copy import deepcopy
from collections import OrderedDict
from threading import RLock
from time import monotonic
from pathlib import Path
import json
from .. import config
from ..models import CompanyAnalysisSettings

_CORE_CACHE = OrderedDict()
_EXTERNAL_CACHE = OrderedDict()
_CORE_LOCK = RLock()


def build_management_analysis(db, user, requested_as_of=None, include_external=True, refresh=False,
                              include_external_details=True, include_market_assets=True,
                              include_trade_catalog=True):
    # 캐시 조회 전 활성 기업 소속을 확인한다.
    if not db.query(Membership).filter_by(user_id=user.id, company_id=user.company_id).first():
        raise HTTPException(403, "활성 기업에 소속되어 있지 않습니다.")
    company = db.get(Company, user.company_id)
    settings = db.get(CompanyAnalysisSettings, user.company_id)
    signature = json.dumps({"company": {c.name: getattr(company, c.name) for c in company.__table__.columns},
                            "settings": {c.name: getattr(settings, c.name) for c in settings.__table__.columns} if settings else None}, default=str, sort_keys=True)
    from .erp_demo_provider import PACKAGE_DIR
    version = tuple((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in PACKAGE_DIR.glob('*.json'))
    url = db.get_bind().url
    db_version = tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in (Path(url.database), Path(str(url.database)+'-wal')) if p.is_file()) if url.drivername == 'sqlite' else ()
    key = (str(url), user.id, user.company_id, user.is_active, requested_as_of, signature, version, db_version, config.IS_PROD, config.DEMO_EVENTS_ENABLED)
    with _CORE_LOCK:
        cached = _CORE_CACHE.get(key)
        if not refresh and cached and monotonic() - cached[0] < 30:
            result = deepcopy(cached[1])
        else:
            try:
                result = _build_core(db, user, requested_as_of, False)
            except ERPSnapshotExpired:
                # 최신 스냅샷을 다시 읽고 한 번만 재시도한다.
                result = _build_core(db, user, requested_as_of, False)
            _CORE_CACHE[key] = (monotonic(), deepcopy(result))
            actual_key = key[:4] + (result["as_of"],) + key[5:]
            _CORE_CACHE[actual_key] = _CORE_CACHE[key]
            while len(_CORE_CACHE) > 8:
                _CORE_CACHE.popitem(last=False)
    grouped = result.pop('_grouped')
    minimum = result.pop('_minimum')
    if include_external:
        if refresh:
            from .finance_market_provider import _shared_get
            _shared_get.cache_clear()
        profile = {c.name: getattr(company, c.name) for c in company.__table__.columns}
        if settings:
            profile["sub_industry"] = settings.sub_industry
            preferences = settings.data_preferences or {}
            profile["data_preferences"] = preferences
            profile["external_indicator_ids"] = preferences.get("external_indicator_ids", [])
            profile["customs_hs_codes"] = preferences.get("customs_hs_codes", [])
        exposure_currencies = (result.get("foreign_exposure", {}).get("value") or {}).get("currencies", [])
        profile["foreign_currencies"] = sorted({str(row.get("currency", "")).upper() for row in exposure_currencies if row.get("currency")})
        profile["has_fx_exposure"] = bool(exposure_currencies)
        profile["has_loan_exposure"] = bool((result.get("liquidity", {}).get("value") or {}).get("loans"))
        canonical_key = key[:4] + (result["as_of"],) + key[5:]
        external_key = (canonical_key, include_external_details, include_market_assets,
                        include_trade_catalog, getattr(config, "FINANCE_API_BASE_URL", None))
        with _CORE_LOCK:
            cached_external = _EXTERNAL_CACHE.get(external_key)
        if not refresh and cached_external and monotonic() - cached_external[0] < 300:
            external, rate, related = deepcopy(cached_external[1])
        else:
            external, rate, related = _external(profile, result['as_of'], include_external_details,
                                                include_market_assets, include_trade_catalog)
            with _CORE_LOCK:
                _EXTERNAL_CACHE[external_key] = (monotonic(), deepcopy((external, rate, related)))
                while len(_EXTERNAL_CACHE) > 24:
                    _EXTERNAL_CACHE.popitem(last=False)
        result['external_environment'] = external
        result['integrated_impacts'] = integrated_impact_analysis(grouped, result['as_of'], rate, result['cash_flow'], result['foreign_exposure']['value'], result['inventory']['value'], minimum, related)
    return result
