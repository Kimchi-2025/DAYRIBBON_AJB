"""기업별 분석 Context, 산업 템플릿 및 데이터 출처 계약."""
from typing import Protocol

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..models import (
    Company, CompanyAnalysisSettings, CustomerMonthly, FinancialMonthly,
    MarketSeries, MaterialPurchase, NewsItem, ProductMonthly,
)

TEMPLATES = {
    "GENERAL": {
        "name": "산업 공통",
        "kpis": ["revenue", "operating_profit", "op_margin", "cash_flow"],
        "analysis_areas": ["finance", "cash_flow", "risk"],
        "external_indicators": ["USD_KRW", "BASE_RATE"],
        "news_filters": ["company", "industry", "policy"],
    },
    "MANUFACTURING": {
        "name": "제조업 공통",
        "kpis": ["revenue", "operating_profit", "op_margin", "cash_flow", "product_margin",
                 "production_attainment", "on_time_delivery", "yield", "material_shortage"],
        "analysis_areas": ["finance", "cash_flow", "sales", "purchasing", "inventory", "production", "quality"],
        "external_indicators": ["USD_KRW", "BASE_RATE", "raw_material_prices"],
        "news_filters": ["company", "customers", "suppliers", "materials", "industry", "policy"],
    },
    "SEMICONDUCTOR_MANUFACTURING": {
        "name": "반도체 제조 특화",
        "kpis": ["revenue", "operating_profit", "op_margin", "cash_flow", "product_margin",
                 "production_attainment", "on_time_delivery", "yield", "material_shortage"],
        "analysis_areas": ["finance", "cash_flow", "sales", "purchasing", "inventory", "production", "quality", "semiconductor_supply_chain"],
        "external_indicators": ["USD_KRW", "BASE_RATE", "SILICON_WAFER", "COPPER", "SEMI_ETF"],
        "news_filters": ["company", "customers", "suppliers", "semiconductor", "supply_chain", "export_control", "policy"],
    },
}

# Canonical KPI metadata; calculations remain in their existing domain services.
KPI_REGISTRY = {
    "revenue": {"name": "매출액", "definition": "완료 재무월 매출", "calculation_ref": "financial_report.revenue", "unit": "KRW", "currency": "KRW", "period": "completed_month", "frequency": "monthly", "goal_key": "monthly_revenue", "direction": "gte", "warning_key": None, "area": "finance", "scope": "common"},
    "operating_profit": {"name": "영업이익", "definition": "완료 재무월 영업이익", "calculation_ref": "financial_report.operating_profit", "unit": "KRW", "currency": "KRW", "period": "completed_month", "frequency": "monthly", "goal_key": None, "direction": "gte", "warning_key": None, "area": "finance", "scope": "common"},
    "op_margin": {"name": "영업이익률", "definition": "영업이익 ÷ 매출액", "calculation_ref": "financial_report.operating_margin_percent", "unit": "%", "currency": None, "period": "completed_month", "frequency": "monthly", "goal_key": "operating_margin", "direction": "gte", "warning_key": None, "area": "finance", "scope": "common"},
    "cash_flow": {"name": "13주 최저 현금", "definition": "선택 시나리오 현금 전망의 최저 잔액", "calculation_ref": "cash_forecast.minimum_balance", "unit": "KRW", "currency": "KRW", "period": "next_13_weeks", "frequency": "weekly", "goal_key": "minimum_operating_cash", "direction": "gte", "warning_key": None, "area": "liquidity", "scope": "common"},
    "product_margin": {"name": "제품별 수익률", "definition": "제품별 매출 대비 이익률", "calculation_ref": "financial_report.products.margin_percent", "unit": "%", "currency": None, "period": "completed_month", "frequency": "monthly", "goal_key": None, "direction": "gte", "warning_key": None, "area": "finance", "scope": "manufacturing"},
    "production_attainment": {"name": "생산계획 달성률", "definition": "실제 생산량 ÷ 계획 생산량", "calculation_ref": "production_analysis.attainment_percent", "unit": "%", "currency": None, "period": "completed_month", "frequency": "monthly", "goal_key": "production_attainment", "direction": "gte", "warning_key": None, "area": "production", "scope": "manufacturing"},
    "on_time_delivery": {"name": "납기 준수율", "definition": "약속일 이내 실제 납품 건수 ÷ 완료 납품 건수", "calculation_ref": "sales_report.delivery_on_time.percent", "unit": "%", "currency": None, "period": "completed_deliveries", "frequency": "monthly", "goal_key": "on_time_delivery", "direction": "gte", "warning_key": None, "area": "sales", "scope": "manufacturing"},
    "yield": {"name": "생산 수율", "definition": "동일 검사 범위 양품 수량 ÷ 검사 수량", "calculation_ref": "production_analysis.yield_percent", "unit": "%", "currency": None, "period": "completed_month", "frequency": "monthly", "goal_key": "yield", "direction": "gte", "warning_key": None, "area": "quality", "scope": "manufacturing"},
    "material_shortage": {"name": "안전재고 미달 품목 수", "definition": "안전재고보다 가용 재고가 적은 품목 수", "calculation_ref": "inventory_analysis.safety_shortage_items", "unit": "items", "currency": None, "period": "snapshot", "frequency": "snapshot", "goal_key": None, "direction": "lte", "warning_key": "max_material_shortage_items", "area": "inventory", "scope": "manufacturing"},
}

GOAL_DEFINITIONS = {
    "monthly_revenue": ("월 매출 목표", "KRW", "monthly", "gte"),
    "operating_margin": ("영업이익률 목표", "%", "monthly", "gte"),
    "minimum_operating_cash": ("최소 운영자금", "KRW", "current", "gte"),
    "new_orders": ("월 신규 수주 목표", "KRW", "monthly", "gte"),
    "production_attainment": ("생산계획 달성률 목표", "%", "monthly", "gte"),
    "on_time_delivery": ("납기 준수율 목표", "%", "monthly", "gte"),
    "yield": ("수율 목표", "%", "monthly", "gte"),
}
RISK_DEFINITIONS = {
    "max_customer_concentration": ("최대 거래처 매출 비중", "%", "rolling_3_months", "lte"),
    "max_material_shortage_items": ("자재 부족 위험 품목 수", "items", "current", "lte"),
}
HANBIT_DEMO_GOALS = {
    "monthly_revenue": 10_000_000_000,
    "operating_margin": 9,
    "minimum_operating_cash": 1_000_000_000,
    "new_orders": 10_000_000_000,
    "production_attainment": 100,
    "on_time_delivery": 98,
    "yield": 98.5,
}
HANBIT_DEMO_RISKS = {"max_customer_concentration": 30, "max_material_shortage_items": 0}
DATA_AREAS = {
    "cash_flow": "현금 및 현금흐름", "lending_receivables_payables": "대출 및 채권·채무",
    "orders": "주문·수주", "purchasing_inventory_bom": "구매·재고·BOM",
    "production_quality_delivery": "생산·품질·납기", "workforce_equipment": "인력·설비",
}
TABLES = [
    ("INTERNAL", "financial_monthly", "월별 재무", FinancialMonthly, "KRW", "원"),
    ("INTERNAL", "product_monthly", "제품별 실적", ProductMonthly, "KRW", "원"),
    ("INTERNAL", "customer_monthly", "거래처별 실적", CustomerMonthly, "KRW", "원"),
    ("INTERNAL", "material_purchases", "원자재 구매", MaterialPurchase, "KRW", "원화 환산 원"),
]


def normalize_list(value):
    """구분자가 섞인 기존 텍스트 필드를 읽기용 문자열 목록으로 정규화."""
    if not value:
        return []
    if isinstance(value, (list, tuple)):
        parts = value
    else:
        parts = str(value).replace("，", ",").replace("、", ",").replace(";", ",").replace("\n", ",").split(",")
    return list(dict.fromkeys(str(item).strip() for item in parts if str(item).strip()))


def resolve_template(industry: str) -> str:
    value = (industry or "").strip().lower()
    if "반도체" in value and ("제조" in value or "manufactur" in value or "semiconductor" in value):
        return "SEMICONDUCTOR_MANUFACTURING"
    if "제조" in value or "manufactur" in value:
        return "MANUFACTURING"
    return "GENERAL"


def data_metadata(source, area, provider, generated_data=None, observation_type="observed",
                  status="available", period=None, unit=None, currency=None,
                  source_ref=None, calculation_basis=None, record_count=None):
    """공통 응답 계약. source 출처와 generated_data 여부는 별개 필드다."""
    return {
        "source": source, "area": area, "provider": provider,
        "source_categories": [source] if source in {"INTERNAL", "ERP", "EXTERNAL"} else [],
        "generated_data": generated_data, "observation_type": observation_type,
        "status": status, "period": period, "unit": unit, "currency": currency,
        "source_ref": source_ref, "calculation_basis": calculation_basis,
        "record_count": record_count,
    }


def calculation_metadata(inputs, area, basis, unit=None, currency=None, period=None):
    """계산값의 provenance를 입력 출처와 생성 여부에서 전파한다."""
    rows = list(inputs)
    flags = [r.get("generated_data") for r in rows]
    generated = True if any(v is True for v in flags) else (
        False if flags and all(v is False for v in flags) else None)
    sources = list(dict.fromkeys(
        category for row in rows
        for category in (row.get("source_categories") or [row.get("source")])
        if category in {"INTERNAL", "ERP", "EXTERNAL"}
    ))
    statuses = {r.get("status") for r in rows}
    status = next((s for s in ("error", "not_connected", "not_queried", "insufficient_data") if s in statuses),
                  "available" if rows else "insufficient_data")
    return data_metadata(
        sources[0] if sources else "INTERNAL",
        area, "dayribbon calculation engine",
        generated, "calculated", status,
        period=period, unit=unit, currency=currency, calculation_basis=basis,
    ) | {"source_categories": sources}


def value_metadata(value, source_meta, observation_type="observed", **extra):
    """0은 available, None은 missing으로 기록해 무값과 0을 구분."""
    base_status = source_meta.get("status", "available")
    status = base_status if base_status in {"error", "not_connected", "not_queried", "insufficient_data"} else (
        "missing" if value is None else base_status)
    return {**source_meta, "observation_type": observation_type,
            "status": status,
            "value_present": value is not None, **extra}


class ERPDataProvider(Protocol):
    def availability(self) -> list[dict]: ...
    def fetch(self, area_key: str, company_id: int, **filters) -> dict: ...


class UnconfiguredERPProvider:
    """ERP 연동 전 상태를 명시하는 빈 provider. 어떤 ERP 데이터도 만들지 않는다."""

    def availability(self):
        return [data_metadata("ERP", area, "unconfigured", None, "observed", "not_connected")
                | {"area_key": key} for key, area in DATA_AREAS.items()]

    def fetch(self, area_key: str, company_id: int):
        if area_key not in DATA_AREAS:
            raise ValueError(f"지원하지 않는 ERP 영역입니다: {area_key}")
        return {"company_id": company_id, "area_key": area_key, "records": [],
                "metadata": data_metadata("ERP", DATA_AREAS[area_key], "unconfigured",
                                           None, "observed", "not_connected")}


def _erp_availability_sources():
    """분석 설정 화면용 ERP 영역 상태. 행 데이터는 읽지 않고 capabilities만 확인한다."""
    try:
        from .erp_api_provider import ExternalERPProvider, external_erp_configured
        if not external_erp_configured():
            return UnconfiguredERPProvider().availability()
        provider = ExternalERPProvider()
        capabilities = provider.capabilities_only()
        grouped = {key: [] for key in DATA_AREAS}
        for meta in (capabilities.get("datasets") or {}).values():
            if meta.get("area") in grouped:
                grouped[meta["area"]].append(meta.get("status"))
        rows = []
        for area_key, area in DATA_AREAS.items():
            statuses = grouped.get(area_key) or []
            if not statuses or all(item == "unsupported" for item in statuses):
                status = "unsupported"
            elif any(item == "partial" for item in statuses) or "unsupported" in statuses:
                status = "partial"
            elif any(item == "available" for item in statuses):
                status = "available"
            else:
                status = "unavailable"
            rows.append(data_metadata("ERP", area, "external_erp", capabilities.get("generated_data"), "observed", status, source_ref=area_key) | {"area_key": area_key})
        return rows
    except Exception:
        return [data_metadata("ERP", "ERP 연결", "external_erp", None, "observed", "error") | {"area_key": "connection"}]


class DemoERPProvider:
    """주입된 시연 레코드만 반환하며 생성 여부를 항상 표시하는 provider."""

    def __init__(self, records_by_area=None):
        self.records_by_area = records_by_area or {}

    def availability(self):
        return [data_metadata(
            "ERP", area, "ERP demo provider", True, "observed",
            "available" if self.records_by_area.get(key) else "insufficient_data",
            record_count=len(self.records_by_area.get(key, [])),
        ) | {"area_key": key} for key, area in DATA_AREAS.items()]

    def fetch(self, area_key: str, company_id: int):
        if area_key not in DATA_AREAS:
            raise ValueError(f"지원하지 않는 ERP 영역입니다: {area_key}")
        records = list(self.records_by_area.get(area_key, []))
        return {"company_id": company_id, "area_key": area_key, "records": records,
                "metadata": data_metadata(
                    "ERP", DATA_AREAS[area_key], "ERP demo provider", True,
                    "observed", "available" if records else "insufficient_data",
                    record_count=len(records),
                )}


def _template_settings(company, saved):
    recommended = resolve_template(company.industry)
    chosen = saved.template_id if saved and saved.template_id in TEMPLATES else recommended
    is_hanbit_demo = company.name == "(데모) 한빛세미텍"
    raw_goals = dict(HANBIT_DEMO_GOALS) if is_hanbit_demo else {}
    raw_risks = dict(HANBIT_DEMO_RISKS) if is_hanbit_demo else {}
    if saved:
        raw_goals.update(saved.goals or {})
        raw_risks.update(saved.risk_thresholds or {})
    goals = {
        key: {"name": name, "value": raw_goals.get(key), "unit": unit,
              "period": period, "direction": direction,
              "status": "configured" if raw_goals.get(key) is not None else "not_set",
              "origin": "company_setting" if saved and key in (saved.goals or {}) else
                        "demo_template" if is_hanbit_demo and key in HANBIT_DEMO_GOALS else "unset"}
        for key, (name, unit, period, direction) in GOAL_DEFINITIONS.items()
    }
    risks = {
        key: {"name": name, "value": raw_risks.get(key), "unit": unit,
              "period": period, "direction": direction,
              "status": "configured" if raw_risks.get(key) is not None else "not_set",
              "origin": "company_setting" if saved and key in (saved.risk_thresholds or {}) else
                        "demo_template" if is_hanbit_demo and key in HANBIT_DEMO_RISKS else "unset"}
        for key, (name, unit, period, direction) in RISK_DEFINITIONS.items()
    }
    prefs = dict(saved.data_preferences or {}) if saved else {}
    defaults = {"include_internal": True, "include_erp": False, "include_external": True,
                "allow_generated_data": company.name.startswith("(데모)")}
    defaults.update(prefs)
    return {
        "template_id": chosen, "recommended_template_id": recommended,
        "sub_industry": saved.sub_industry if saved else "",
        "template_origin": "company_setting" if saved and saved.template_id else "industry_mapping",
        "goals": goals, "risk_thresholds": risks, "data_preferences": defaults,
        "goal_values_origin": "company_setting" if saved else ("demo_template" if is_hanbit_demo else "unset"),
    }


def _internal_sources(db: Session, company, company_id: int):
    items = []
    is_demo_company = company.name.startswith("(데모)")
    for source, key, area, model, currency, unit in TABLES:
        rows = db.query(model).filter(model.company_id == company_id).all()
        methods = {r.registration_method for r in rows if r.registration_method}
        unknown_origin = any(not r.registration_method for r in rows)
        generated = True if rows and is_demo_company and unknown_origin and not methods else (
            False if rows and not unknown_origin and methods.issubset({"manual", "upload"}) else None)
        months = sorted({r.month for r in rows})
        items.append(data_metadata(
            source, area, "dayribbon internal data manager", generated,
            "observed", "available" if rows else "insufficient_data",
            period={"from": months[0], "to": months[-1]} if months else None,
            unit=unit, currency=currency, source_ref=key, record_count=len(rows),
        ))
    return items


def _external_sources(db: Session, company_id: int):
    rows = (db.query(MarketSeries.source, MarketSeries.unit, func.count(),
                     func.min(MarketSeries.month), func.max(MarketSeries.month))
            .filter(or_(MarketSeries.company_id == company_id, MarketSeries.company_id.is_(None)))
            .group_by(MarketSeries.source, MarketSeries.unit).all())
    items = [data_metadata(
        "EXTERNAL", "시장 시계열", row[0] or "source unknown",
        True if (row[0] or "").startswith("(데모)") else False if row[0] else None,
        "observed", "available", period={"from": row[3], "to": row[4]},
        unit=row[1], source_ref={"records": row[2]}, record_count=row[2],
    ) for row in rows]
    news_rows = (db.query(NewsItem.source, NewsItem.is_demo, func.count(),
                          func.min(NewsItem.published_at), func.max(NewsItem.published_at))
                 .filter(or_(NewsItem.company_id == company_id, NewsItem.company_id.is_(None)))
                 .group_by(NewsItem.source, NewsItem.is_demo).all())
    items.extend(data_metadata(
        "EXTERNAL", "뉴스", row[0] or "source unknown",
        bool(row[1]) if row[0] else None, "observed", "available",
        period={"from": row[3].isoformat() if row[3] else None,
                "to": row[4].isoformat() if row[4] else None},
        source_ref="news_items", record_count=row[2],
    ) for row in news_rows)
    items.append(data_metadata("EXTERNAL", "Finance API 지표·뉴스·공시·정책",
                               "Finance API proxy", None, "observed", "not_queried",
                               source_ref="/api/finance/official-events, /api/news-sns"))
    return items


def build_analysis_context(db: Session, company_id: int):
    """서버가 결정한 활성 company_id로만 기업 설정과 데이터 상태를 구성."""
    company = db.get(Company, company_id)
    if not company:
        return None
    saved = db.get(CompanyAnalysisSettings, company_id)
    template_settings = _template_settings(company, saved)
    return {
        "contract_version": "1.0",
        "company_id": company.id,
        "company": {
            "name": company.name, "industry": company.industry,
            "sub_industry": template_settings["sub_industry"], "business_type": company.business_type,
            "size": company.size, "products": normalize_list(company.products),
            "key_customers": normalize_list(company.key_customers),
            "raw_materials": normalize_list(company.raw_materials),
            "export_countries": normalize_list(company.export_countries),
            "import_countries": normalize_list(company.import_countries),
            "export_import_ratio": company.export_import_ratio,
            "fx_settlement_ratio": company.fx_settlement_ratio,
            "interest_areas": normalize_list(company.interest_areas),
            "risk_concerns": normalize_list(company.risk_concerns),
            "allow_external_ai": company.allow_external_ai,
        },
        "template": {"id": template_settings["template_id"],
                     "recommended_id": template_settings["recommended_template_id"],
                     **TEMPLATES[template_settings["template_id"]]},
        "settings": template_settings,
        "kpi_registry": [
            {"id": key, **definition,
             "source": "INTERNAL" if key in {"revenue", "operating_profit", "op_margin", "product_margin"} else "MIXED" if key == "cash_flow" else "ERP",
             "source_ref": definition["calculation_ref"],
             "target": template_settings["goals"].get(definition["goal_key"]) if definition.get("goal_key") else None,
             "warning_threshold": template_settings["risk_thresholds"].get(definition["warning_key"]) if definition.get("warning_key") else None}
            for key, definition in KPI_REGISTRY.items()
            if key in TEMPLATES[template_settings["template_id"]]["kpis"]
        ],
        "data_sources": _internal_sources(db, company, company_id) + _external_sources(db, company_id)
                        + _erp_availability_sources(),
    }
