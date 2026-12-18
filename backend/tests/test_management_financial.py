from app.models import CompanyAnalysisSettings


def test_internal_analysis_without_erp_and_month_cutoff(client, db, owner_headers):
    saved = client.put("/api/company/analysis-settings", headers=owner_headers, json={
        "data_preferences": {"include_internal": True, "include_erp": False, "allow_generated_data": True}})
    assert saved.status_code == 200
    response = client.get("/api/management-analysis/summary?as_of=2026-12-02&company_id=999", headers=owner_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["company_id"] == 1
    assert body["financial"]["period"]["from"] == "2026-11-01"
    assert body["financial"]["generated_data"] is True
    assert body["financial"]["value"]["current_month_full_period"]["status"] == "period_data_not_completed"
    assert body["cash_flow"]["base"]["status"] == "unavailable"
    value = body["financial"]["value"]
    assert abs(value["operating_margin_percent"] - value["operating_profit"] / value["revenue"] * 100) < 1e-8
    assert value["net_income"] is None
    db.expire_all()
    settings = db.get(CompanyAnalysisSettings, 1)
    settings.data_preferences = {}
    db.commit()


def test_sales_confirmed_and_planned_are_distinct(client, db, owner_headers):
    r = client.put("/api/company/analysis-settings", headers=owner_headers, json={
        "data_preferences": {"include_erp": True, "allow_generated_data": True}})
    assert r.status_code == 200
    response = client.get("/api/management-analysis/summary?as_of=2026-12-18", headers=owner_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["order_backlog"]["value"]["KRW"] == 10_039_708_465.896328
    assert body["sales"]["value"]["due_next_30_days"]["KRW"] == 4_191_910_000
    assert body["sales"]["value"]["planned_orders"]
    assert body["sales"]["value"]["delivery_on_time"]["percent"] == 79.0
    assert body["sales"]["generated_data"] is True
    db.expire_all()
    settings = db.get(CompanyAnalysisSettings, 1)
    settings.data_preferences = {}
    db.commit()


def test_erp_failure_does_not_block_internal(client, db, owner_headers, monkeypatch):
    from app.services.erp_demo_provider import VersionedDemoERPProvider
    client.put("/api/company/analysis-settings", headers=owner_headers, json={
        "data_preferences": {"include_internal": True, "include_erp": True, "allow_generated_data": True}})
    def fail(self, db, user):
        raise OSError("demo package unavailable")
    monkeypatch.setattr(VersionedDemoERPProvider, "availability", fail)
    response = client.get("/api/management-analysis/summary?as_of=2026-12-02", headers=owner_headers)
    assert response.status_code == 200
    assert response.json()["financial"]["value"] is not None
    assert response.json()["cash_flow"]["base"]["status"] == "error"
    db.expire_all()
    settings = db.get(CompanyAnalysisSettings, 1)
    settings.data_preferences = {}
    db.commit()


def test_finance_failure_does_not_block_internal_analysis(client, db, owner_headers, monkeypatch):
    from app.models import CompanyAnalysisSettings
    from app.services.finance_market_provider import FinanceMarketProvider
    client.put("/api/company/analysis-settings", headers=owner_headers, json={
        "data_preferences": {"include_internal": True, "include_erp": False,
                             "allow_generated_data": True, "include_external": True}})
    monkeypatch.setattr(FinanceMarketProvider, "_get", lambda self, path, params=None: (None, "error"))
    # 뉴스 분석은 _get이 아닌 existing_event_analysis(별도 읽기 경로)가 채운다.
    monkeypatch.setattr(FinanceMarketProvider, "existing_event_analysis",
                        lambda self, **kwargs: {"status": "error", "count": 0, "events": []})
    response = client.get("/api/management-analysis/summary?as_of=2026-12-02", headers=owner_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["financial"]["value"] is not None
    assert body["external_environment"]["status"] == "error"
    assert body["external_environment"]["news"]["status"] == "error"
    db.expire_all()
    settings = db.get(CompanyAnalysisSettings, 1)
    settings.data_preferences = {}
    db.commit()


def test_integrated_fx_cash_interest_and_purchase_scenarios(client, db, owner_headers, monkeypatch):
    from app.models import CompanyAnalysisSettings
    from app.services.finance_market_provider import FinanceMarketProvider
    client.put("/api/company/analysis-settings", headers=owner_headers, json={
        "data_preferences": {"include_internal": True, "include_erp": True,
                             "allow_generated_data": True, "include_external": True}})
    def finance_get(self, path, params=None):
        if path == "indicators":
            return ({"indicators": [{"indicator_id": "USD_KRW", "observation_date": "2026-11-19",
                    "value": "1331.1", "unit": "원", "source": "BOK_ECOS", "frequency": "daily"}]}, "available")
        if path == "indicators/USD_KRW/series":
            return ({"unit": "원", "source": "BOK_ECOS", "frequency": "daily",
                    "points": [{"time": "2026-11-19", "value": 1331.1}]}, "available")
        if path == "market-history/catalog":
            return ({"assets": []}, "available")
        if path in {"market-series/KOSPI", "market-series/KOSDAQ"}:
            return ({"market": path.split("/")[-1], "resolution": "daily", "source": "KRX", "points": []}, "available")
        return None, "unavailable"
    monkeypatch.setattr(FinanceMarketProvider, "_get", finance_get)
    response = client.get("/api/management-analysis/summary?as_of=2026-12-18", headers=owner_headers)
    assert response.status_code == 200, response.text
    result = response.json()["integrated_impacts"]
    assert result["fx"]["exposures"]
    assert result["fx"]["exchange_rate"]["unit"] == "KRW per USD"
    assert len(result["fx"]["sensitivity"]) == 5
    confirmed = result["cash_flow_with_fx"]["confirmed"]["scenarios"]["+0%"]
    base = result["cash_flow_with_fx"]["base"]["scenarios"]["+0%"]
    assert len(base["weekly_flows"]) == 13
    assert "FX-AP-V5-001" in confirmed["fx_exposure_ids_included"]
    assert "FX-ORDER-V5-SO-FUT-V5-02" not in confirmed["fx_exposure_ids_included"]
    assert "FX-AP-V5-001" in base["fx_exposure_ids_included"]
    assert "FX-ORDER-V5-SO-FUT-V5-02" not in base["fx_exposure_ids_included"]
    fx_ap = next(x for x in result["fx"]["exposures"] if x["exposure_id"] == "FX-AP-V5-001")
    assert fx_ap["amount_contract_currency"] == 160000
    assert result["interest_rate_impact"]["loans"][0]["market_rate_shock_impact"] == 0
    m02 = next(x for x in result["purchase_cost_sensitivity"]["materials"] if x["material_id"] == "M02")
    assert m02["quantity"] == 1163
    assert m02["reference_cost"] == 52_335_000
    assert result["macro_trends"]["growth_forecast"] is None
    db.expire_all()
    settings = db.get(CompanyAnalysisSettings, 1)
    settings.data_preferences = {}
    db.commit()


def test_other_company_reads_only_its_own_internal_data(client, db):
    from app.models import Company, FinancialMonthly, Membership, User
    from app.services.management_analysis import build_management_analysis
    company = Company(name="테스트 기업", industry="서비스업")
    db.add(company)
    db.flush()
    user = User(email="analysis-other@example.test", name="테스트", password_hash="x", company_id=company.id, is_active=True)
    db.add(user)
    db.flush()
    db.add(Membership(user_id=user.id, company_id=company.id, role="OWNER"))
    db.add(FinancialMonthly(company_id=company.id, month="2026-11", revenue=0, operating_profit=0,
                            raw_material_cost=0, labor_cost=0, other_cost=0, registration_method="manual"))
    db.commit()
    result = build_management_analysis(db, user, "2026-12-02")
    assert result["company_id"] == company.id
    assert result["financial"]["value"]["revenue"] == 0
    assert result["financial"]["value"]["operating_margin_percent"] is None
    assert result["financial"]["generated_data"] is False
    assert result["cash_flow"]["base"]["status"] == "unavailable"
