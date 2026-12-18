from types import SimpleNamespace

import httpx

from app.services.finance_market_provider import FinanceMarketProvider


def _response(payload, status_code=200):
    return SimpleNamespace(status_code=status_code, json=lambda: payload,
                           raise_for_status=lambda: None)


def test_indicator_catalog_keeps_catalog_but_masks_post_cutoff_values(monkeypatch):
    catalogs = set()

    def fake_get(url, **kwargs):
        if url.endswith("/indicators/RATE/series"):
            return _response({}, status_code=404)
        assert url.endswith("/indicators")
        category = httpx.QueryParams(kwargs["params"])["data_type"]
        catalogs.add(category)
        if category == "industry":
            return _response({"indicators": []})
        assert category == "financial_economic"
        return _response({"indicators": [
            {"indicator_id": "RATE", "name": "Base rate", "value": 3.5,
             "unit": "%", "source": "Central Bank", "frequency": "monthly",
             "observation_date": "2026-12-31"},
            {"indicator_id": "FX", "name": "USD/KRW", "value": 1450,
             "unit": "KRW per USD", "source": "Bank", "frequency": "daily",
             "observation_date": "2026-12-01"},
        ]})
    monkeypatch.setattr("app.services.finance_market_provider.httpx.get", fake_get)
    result = FinanceMarketProvider("http://finance").catalog("2026-12-02")
    assert catalogs == {"financial_economic", "industry"}
    assert len(result["indicators"]) == 2
    assert result["indicators"][0]["status"] == "unavailable"
    assert result["indicators"][0]["value"] is None
    assert result["indicators"][1]["value"] == 1450
    assert result["indicators"][1]["unit"] == "KRW per USD"
    assert result["indicators"][1]["source"] == "Bank"


def test_series_cutoff_relevance_and_exchange_rate_contract(monkeypatch):
    def fake_get(url, **kwargs):
        if url.endswith("/indicators/RATE/series"):
            return _response({"unit": "%", "source": "Central Bank", "frequency": "monthly",
                              "points": [{"time": "2026-11-30", "value": 3.25},
                                         {"time": "2026-12-31", "value": 3.5}]})
        if url.endswith("/indicators/USD_KRW/series"):
            return _response({"source": "BOK_ECOS", "unit": "원", "frequency": "daily",
                              "points": [{"time": "2026-12-01", "value": 1440},
                                         {"time": "2026-12-03", "value": 1460}]})
        if url.endswith("/indicators/EUR_KRW/series"):
            return _response({}, status_code=404)
        if url.endswith("/market-series/KOSPI"):
            return _response({"market": "KOSPI", "resolution": "daily", "source": "KRX",
                              "points": [{"time": "2026-11-30", "price": 100},
                                         {"time": "2026-12-01", "price": None},
                                         {"time": "2026-12-03", "price": 105}]})
        raise AssertionError(url)
    monkeypatch.setattr("app.services.finance_market_provider.httpx.get", fake_get)
    provider = FinanceMarketProvider("http://finance")
    series = provider.series("RATE", "2026-12-02")
    assert series["latest"] == {"time": "2026-11-30", "value": 3.25}
    assert series["unit"] == "%" and series["source"] == "Central Bank"
    relevance = provider.relevance({"name": "WTI oil", "category": "commodity"},
                                   {"industry": "manufacturing", "raw_materials": ["copper foil"]})
    assert relevance["classification"] == "indirect"
    assert "구매가격" in relevance["reason"]
    fx = provider.exchange_rate("USD/KRW", "2026-12-02")
    assert fx["value"] == 1440 and fx["status"] == "available"
    assert fx["unit"] == "KRW per USD" and fx["source"] == "BOK_ECOS"
    assert fx["source_unit"] == "원"
    assert provider.exchange_rate("EUR/KRW", "2026-12-02")["status"] == "unavailable"
    from app.services.management_operations import ExchangeRateInput
    value = ExchangeRateInput(str(fx["value"]), fx["currency_pair"], fx["as_of"],
                              fx["observed_at"], fx["source"], fx["status"])
    assert value.currency_pair == "USD/KRW" and value.status == "available"


def test_korean_market_index_filters_null_and_post_cutoff_points(monkeypatch):
    calls = []
    def fake_get(url, **kwargs):
        calls.append((url, kwargs.get("params")))
        return _response({"market": "KOSPI", "resolution": "daily", "source": "KRX",
                          "points": [{"time": "2026-11-30", "price": 100},
                                     {"time": "2026-12-01", "price": None},
                                     {"time": "2026-12-03", "price": 105}]})
    from app.services.finance_market_provider import FinanceMarketProvider
    provider = FinanceMarketProvider("http://finance")
    monkeypatch.setattr("app.services.finance_market_provider.httpx.get", fake_get)
    result = provider.market_series("KOSPI", "2026-12-02", start="2026-11-29")
    assert [p["price"] for p in result["points"]] == [100]
    assert result["latest"]["time"] == "2026-11-30"
    assert httpx.QueryParams(calls[0][1])["start"] == "2026-11-29"
    assert httpx.QueryParams(calls[0][1])["end"] == "2026-12-02"


def test_company_profile_relevance_uses_finance_indicator_ids():
    profile = {"industry": "semiconductor manufacturing", "export_countries": ["US"],
               "import_countries": ["Japan"], "raw_materials": ["copper foil"],
               "fx_settlement_ratio": 0.55}
    relevance = FinanceMarketProvider.relevance
    assert relevance({"indicator_id": "USD_KRW"}, profile)["classification"] == "direct"
    for indicator_id in ("KR_MANUFACTURING_PRODUCTION", "KR_EQUIPMENT_INVESTMENT_INDEX",
                         "KR_EXPORTS_USD", "KR_IMPORTS_USD", "KR_CPI_2020", "KR_PPI_2020",
                         "KR_REAL_GDP_QOQ", "KR_POLICY_RATE", "GDPC1", "PPIFIS"):
        assert relevance({"indicator_id": indicator_id}, profile)["classification"] == "indirect"
    assert relevance({"indicator_id": "PCOPPUSDM"}, profile)["classification"] == "indirect"
    selected = FinanceMarketProvider.select_for_profile(
        [{"indicator_id": "PCOPPUSDM"}, {"indicator_id": "PALUMUSDM"},
         {"indicator_id": "KOSIS_SEMI_PRODUCTION_INDEX_SA"}, {"indicator_id": "GDPC1"}], profile)
    assert [item["indicator_id"] for item in selected] == ["PCOPPUSDM", "KOSIS_SEMI_PRODUCTION_INDEX_SA", "GDPC1"]
    assert "실제 구매단가" in selected[0]["selection_basis"]
    assert FinanceMarketProvider.profile_trade_selection({"industry": "semiconductor"})["hs_code_confidence"] == "broad"
    assert relevance({"asset_id": "WTI_FRED", "display_name": "WTI"}, profile)["classification"] == "unconfirmed"



def test_news_proxy_passes_filters_defaults_and_next_offset(monkeypatch):
    import httpx
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.routers import news

    app = FastAPI()
    app.include_router(news.router)
    app.dependency_overrides[news.get_current_user] = lambda: SimpleNamespace(company_id=1)
    monkeypatch.setattr(news, "FinanceMarketProvider", lambda: FinanceMarketProvider("https://test-news.invalid"))
    calls = []

    def fake_get(url, *, params, timeout):
        assert url.endswith("/industry-trends/registry/news")
        assert timeout == 15
        calls.append(params)
        offset = params["offset"]
        return httpx.Response(200, request=httpx.Request("GET", url), json={
            "groups": [{"candidate_group_id": str(offset)}], "items": [], "total_count": 13,
            "count": 13, "page_count": 1, "offset": offset, "has_more": offset == 0,
            "next_offset": 4 if offset == 0 else None, "industries": [],
            "analysis_complete_count": 2, "analysis_status": "completed",
        })

    monkeypatch.setattr("app.services.finance_market_provider.FINANCE_API_TIMEOUT_SEC", 15)
    monkeypatch.setattr("app.services.finance_market_provider.httpx.get", fake_get)
    client = TestClient(app)
    url = "/api/news/finance-industry-trends/news"
    params = {"start": "2026-12-01", "end": "2026-12-03",
              "industry_id": "manufacturing", "article_filter": "single"}
    page = client.get(url, params=params).json()
    assert page["total_count"] == 13 and page["next_offset"] == 4
    assert client.get(url, params=params).json() == page
    next_page = client.get(url, params={**params, "offset": page["next_offset"]}).json()
    assert next_page["groups"] == [{"candidate_group_id": "4"}]
    assert calls == [{**params, "limit": 10, "offset": 0}, {**params, "limit": 10, "offset": 4}]
    assert client.get(url, params={**params, "end": "2026-12-08"}).status_code == 400


def test_group_articles_proxy_preserves_errors_without_caching(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.routers import news

    app = FastAPI()
    app.include_router(news.router)
    app.dependency_overrides[news.get_current_user] = lambda: SimpleNamespace(company_id=1)
    monkeypatch.setattr(news, "FinanceMarketProvider", lambda: FinanceMarketProvider("https://test-detail.invalid"))
    outcomes = iter([404, 422, 500, "timeout", 200, 200])
    calls = []
    params = {"start": "2026-12-01", "end": "2026-12-03", "group_id": "candidate_example"}

    def fake_get(url, *, params, timeout):
        assert url.endswith("/industry-trends/news/group-articles")
        assert timeout == FinanceMarketProvider().timeout
        calls.append(params)
        outcome = next(outcomes)
        if outcome == "timeout":
            raise httpx.ReadTimeout("test")
        return httpx.Response(outcome, request=httpx.Request("GET", url),
                              json={"group_id": params["group_id"], "articles": [{"title": "test"}], "count": 1})

    monkeypatch.setattr("app.services.finance_market_provider.httpx.get", fake_get)
    client = TestClient(app)
    url = "/api/news/finance-industry-trends/news/group-articles"
    assert [client.get(url, params=params).status_code for _ in range(4)] == [404, 422, 502, 504]
    assert client.get(url, params=params).json()["count"] == 1
    assert client.get(url, params=params).json()["count"] == 1
    assert client.get(url, params={**params, "refresh": "true"}).status_code == 200
    assert calls == [params] * 6


def test_finance_provider_does_not_cache_failed_get(monkeypatch):
    from app.services import finance_market_provider as provider_module

    provider_module._shared_get.cache_clear()
    calls = []

    def fake_get(url, *, params, timeout):
        calls.append(url)
        if len(calls) == 1:
            raise httpx.ReadTimeout("temporary")
        return _response({"assets": []})

    monkeypatch.setattr(provider_module.httpx, "get", fake_get)
    provider = FinanceMarketProvider("https://finance-cache-test.invalid")
    assert provider._get("market-history/catalog")[1] == "timeout"
    assert provider._get("market-history/catalog")[1] == "available"
    assert len(calls) == 2


def test_market_proxy_caches_typed_catalog_and_refresh_bypasses(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.routers import finance_market

    finance_market._proxy_cache.clear()
    finance_market._proxy_cache_bytes = 0
    app = FastAPI()
    app.include_router(finance_market.router)
    app.dependency_overrides[finance_market.get_current_user] = lambda: SimpleNamespace(company_id=1)
    calls = []

    def fake_get(url, *, params, timeout):
        calls.append(dict(params))
        return httpx.Response(200, request=httpx.Request("GET", url),
                              json={"indicators": [{"indicator_id": str(len(calls))}]})

    monkeypatch.setattr(finance_market, "FINANCE_API_BASE_URL", "https://finance-proxy-test.invalid")
    monkeypatch.setattr(finance_market.httpx, "get", fake_get)
    client = TestClient(app)
    path = "/api/finance/official-events/indicators?data_type=financial_economic"
    assert client.get(path).json()["indicators"][0]["indicator_id"] == "1"
    assert client.get(path).json()["indicators"][0]["indicator_id"] == "1"
    assert client.get(path + "&refresh=true").json()["indicators"][0]["indicator_id"] == "2"
    assert calls == [{"data_type": "financial_economic"}, {"data_type": "financial_economic"}]


def test_external_analysis_does_not_cache_error_payload(monkeypatch):
    from app.services import finance_market_provider as provider_module

    provider_module._analysis_cache.clear()
    outcomes = iter([{"status": "error", "events": []}, {"status": "available", "events": []}])
    calls = []

    def fake_get(url, *, params, timeout):
        calls.append(url)
        return httpx.Response(200, request=httpx.Request("GET", url), json=next(outcomes))

    monkeypatch.setattr(provider_module.httpx, "get", fake_get)
    provider = FinanceMarketProvider("https://finance-analysis-test.invalid")
    assert provider.existing_event_analysis(end="2026-12-10")["status"] == "error"
    assert provider.existing_event_analysis(end="2026-12-10")["status"] == "available"
    assert len(calls) == 2
