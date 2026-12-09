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
