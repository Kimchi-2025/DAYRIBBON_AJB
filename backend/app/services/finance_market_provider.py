"""Finance 시계열 프록시 응답을 분석 계약으로 정리한다."""
from datetime import date, timedelta
import httpx
from functools import lru_cache
from time import monotonic
from collections import OrderedDict
from copy import deepcopy
from threading import Lock
import json
import re

class _FinanceNotFound(Exception):
    pass


@lru_cache(maxsize=64)
def _shared_get_success(url, params, timeout, bucket):
    response = httpx.get(url, params=list(params), timeout=timeout)
    if response.status_code == 404:
        raise _FinanceNotFound()
    response.raise_for_status()
    return response.json()


def _shared_get(url, params, timeout, bucket):
    # lru_cache stores only successful JSON responses; failures remain retryable.
    try:
        return _shared_get_success(url, params, timeout, bucket), "available"
    except _FinanceNotFound:
        return None, "unavailable"
    except httpx.TimeoutException:
        return None, "timeout"
    except (httpx.HTTPError, ValueError):
        return None, "error"


_shared_get.cache_clear = _shared_get_success.cache_clear


from ..config import FINANCE_API_BASE_URL, FINANCE_API_TIMEOUT_SEC


class FinanceNewsError(Exception):
    def __init__(self, status, detail):
        self.status = status
        self.detail = detail


# JSON 바이트 기준으로 캐시 크기를 제한하고 분석 조회는 화면 캐시와 분리한다.
_cache_lock = Lock()
_industry_cache = OrderedDict()
_analysis_cache = OrderedDict()
_CACHE_ENTRIES = 32
_CACHE_BYTES_PER_ENTRY = 256 * 1024
_CLIENT_ERRORS = {400: "조회 조건이 올바르지 않습니다.",
                  404: "요청한 Finance 자료를 찾을 수 없습니다.",
                  422: "조회 조건 형식이 올바르지 않습니다."}


def _read_news_json(base_url, path, params, timeout, ttl, cache, refresh=False):
    if not base_url:
        raise FinanceNewsError(503, "Finance 연결이 설정되지 않았습니다.")
    key = (base_url, path, tuple(sorted(params.items())))
    with _cache_lock:
        now = monotonic()
        cached = cache.get(key)
        if cached and not refresh and cached[0] > now:
            cache.move_to_end(key)
            return json.loads(cached[1])
        cache.pop(key, None)
    try:
        response = httpx.get(f"{base_url}/api/news-sns/industry-trends/{path}",
                             params=params, timeout=timeout)
        if response.status_code in _CLIENT_ERRORS:
            raise FinanceNewsError(response.status_code, _CLIENT_ERRORS[response.status_code])
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("Finance JSON object required")
        if path == "news" and (
            not isinstance(payload.get("groups"), list)
            or len(payload["groups"]) > params["limit"]
            or not {"has_more", "next_offset", "total_count", "page_count"} <= payload.keys()
        ):
            raise ValueError("Finance pagination contract required")
        if path == "news/group-articles" and not isinstance(payload.get("articles"), list):
            raise ValueError("Finance articles array required")
        if path in {"disclosures", "policy"} and not isinstance(payload.get("items"), list):
            raise ValueError("Finance items array required")
        if path.startswith("registry/") and not isinstance(payload.get("items"), list):
            raise ValueError("Finance registry items array required")
        if path == "external-environment-analysis" and (
            not isinstance(payload.get("events"), list)
            or payload.get("status") in {"error", "timeout", "unavailable"}
        ):
            raise ValueError("Finance analysis result required")
    except httpx.TimeoutException as exc:
        raise FinanceNewsError(504, "Finance 조회 시간이 초과되었습니다.") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise FinanceNewsError(502, "Finance 응답을 가져오지 못했습니다.") from exc
    if len(response.content) <= _CACHE_BYTES_PER_ENTRY:
        with _cache_lock:
            cache[key] = (monotonic() + ttl, response.content)
            cache.move_to_end(key)
            while len(cache) > _CACHE_ENTRIES:
                cache.popitem(last=False)
    return payload


class FinanceMarketProvider:
    def __init__(self, base_url=None, timeout=None):
        self.base_url = (base_url or FINANCE_API_BASE_URL).rstrip("/")
        self.timeout = timeout if timeout is not None else FINANCE_API_TIMEOUT_SEC
        self._catalog = None
        self._cache = {}

    @staticmethod
    def _profile_values(company, field):
        value = company.get(field)
        if value is None:
            return []
        if isinstance(value, (list, tuple, set)):
            return [str(item).strip() for item in value if str(item).strip()]
        text = str(value).strip()
        if not text:
            return []
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
        except (ValueError, TypeError):
            pass
        return [part.strip() for part in re.split(r"[,;\n]", text) if part.strip()]

    def _get(self, path, params=None):
        if not self.base_url:
            return None, "unavailable"
        pairs = tuple(sorted((params or {}).items())) if isinstance(params, dict) else tuple(sorted(params or ()))
        key = (path, pairs)
        if key in self._cache:
            return self._cache[key]
        try:
            result = deepcopy(_shared_get(f"{self.base_url}/api/finance/official-events/{path}", key[1], self.timeout, int(monotonic() // 60)))
            if result[1] == "available":
                if len(self._cache) >= 64:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[key] = result
            return result
        except httpx.TimeoutException:
            return None, "timeout"
        except (httpx.HTTPError, ValueError):
            return None, "error"

    def existing_event_analysis(self, start=None, end=None, industry_id=None, event_id=None):
        """Read Finance's stored event analysis; never invokes its analysis pipeline."""
        params = {k: v for k, v in {"start": start, "end": end,
                                    "industry_id": industry_id, "event_id": event_id}.items() if v}
        try:
            result = _read_news_json(self.base_url, "external-environment-analysis",
                                     params, self.timeout, 60, _analysis_cache)
            return {**result, "status": "available"}
        except FinanceNewsError as exc:
            status = {404: "unavailable", 504: "timeout"}.get(exc.status, "error")
            return {"status": status, "count": 0, "events": []}

    def read_industry_trends(self, path, params, *, refresh=False):
        timeout = self.timeout
        ttl = 30 if path in {"news", "news/group-articles", "registry/news"} else 60
        return _read_news_json(self.base_url, path, params, timeout, ttl,
                               _industry_cache, refresh)

    def catalog(self, as_of, company=None, resolve_history=True):
        # Avoid the unfiltered 1,845-series trade catalog; request only economic and industry metadata.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            economic_job = pool.submit(self._get, "indicators", {"data_type": "financial_economic"})
            industry_job = pool.submit(self._get, "indicators", {"data_type": "industry"})
            results = [economic_job.result(), industry_job.result()]
        failed = [status for _, status in results if status != "available"]
        if failed and not any(status == "available" for _, status in results):
            return {"status": failed[0], "indicators": []}
        indicators = []
        rows = [row for payload, status in results if status == "available"
                for row in payload.get("indicators", [])]
        future_rows = [row for row in rows if not (row.get("observation_date")
                                                    and row["observation_date"][:10] <= as_of)]
        prior_points = {}
        if future_rows and resolve_history:
            from concurrent.futures import ThreadPoolExecutor
            def fetch_prior(row):
                frequency = row.get("frequency")
                lookback = 365 if frequency in {"daily", "weekly"} else 730 if frequency == "monthly" else 1825
                start = (date.fromisoformat(as_of) - timedelta(days=lookback)).isoformat()
                return row.get("indicator_id"), self.series(row.get("indicator_id"), as_of, start=start)
            with ThreadPoolExecutor(max_workers=min(6, len(future_rows))) as pool:
                prior_points = dict(job.result() for job in (pool.submit(fetch_prior, row) for row in future_rows))
        for row in rows:
            observation_date = row.get("observation_date")
            observed_by_cutoff = bool(observation_date and observation_date[:10] <= as_of)
            previous_date = row.get("previous_observation_date")
            if (not observed_by_cutoff and observation_date and previous_date
                    and previous_date[:10] <= as_of and row.get("previous_value") is not None):
                row = {**row, "value": row["previous_value"], "observation_date": previous_date,
                       "previous_value": None, "previous_observation_date": None}
                observation_date = previous_date
                observed_by_cutoff = True
            if not observed_by_cutoff:
                detail = prior_points.get(row.get("indicator_id"), {})
                prior = detail.get("latest")
                if prior:
                    row = {**row, "value": prior.get("value"), "observation_date": prior.get("time"),
                           "unit": detail.get("unit") or row.get("unit"),
                           "frequency": detail.get("frequency") or row.get("frequency"),
                           "source": detail.get("source") or row.get("source")}
                    observation_date = row["observation_date"]
                    observed_by_cutoff = True
            age_days = ((date.fromisoformat(as_of) - date.fromisoformat(observation_date[:10])).days
                        if observed_by_cutoff else None)
            frequency = row.get("frequency")
            stale_after = 10 if frequency == "daily" else 21 if frequency == "weekly" else 45 if frequency == "monthly" else 120 if frequency == "quarterly" else 14
            state = "stale" if age_days is not None and age_days > stale_after else "available" if observed_by_cutoff else "unavailable"
            item = {**row, "id": row.get("indicator_id"),
                    "name": row.get("name_ko") or row.get("name_en") or row.get("indicator_id"),
                    "observation_date": observation_date if observed_by_cutoff else None,
                    "value": row.get("value") if observed_by_cutoff else None,
                    "age_days": age_days, "status": state}
            if item.get("id") == "USD_KRW":
                item["source_unit"] = item.get("unit")
                item["unit"] = "KRW per USD"
            indicators.append(item)
        self._catalog = indicators
        return {"status": "partial" if failed else "available", "indicators": indicators}

    def market_catalog(self, as_of=None):
        payload, status = self._get("market-history/catalog")
        assets = payload.get("assets", []) if payload else []
        if as_of:
            for asset in assets:
                for interval in asset.get("intervals", {}).values():
                    last = interval.get("last")
                    age = (date.fromisoformat(as_of) - date.fromisoformat(last[:10])).days if last else None
                    interval["latest_observed_at"] = last
                    interval["age_days"] = age
                    interval["status"] = "stale" if age is not None and age > 10 else "available" if last else "unavailable"
        return {"status": status, "assets": assets}

    def market_series(self, market, as_of, start=None, interval="1d"):
        params = {"interval": interval, "end": as_of}
        if start:
            params["start"] = start
        payload, status = self._get(f"market-series/{market}", params)
        if status != "available":
            return {"market": market, "status": status, "points": [], "latest": None}
        points = [p for p in payload.get("points", []) if p.get("time") and p.get("price") is not None
                  and p["time"][:10] <= as_of[:10]
                  and (start is None or p["time"][:10] >= start[:10])]
        latest = points[-1] if points else None
        observed = latest.get("time")[:10] if latest else None
        age_days = (date.fromisoformat(as_of) - date.fromisoformat(observed)).days if observed else None
        state = "stale" if age_days is not None and age_days > 10 else "available" if latest else "unavailable"
        return {**payload, "status": state, "age_days": age_days, "points": points, "latest": latest}

    @staticmethod
    def relevance(item, company):
        """Conservative profile match; never equates benchmark prices to purchase prices."""
        indicator_id = item.get("id") or item.get("indicator_id") or item.get("asset_id")
        selected_ids = company.get("external_indicator_ids") or company.get("selected_external_indicators") or []
        if isinstance(selected_ids, str):
            selected_ids = [value.strip() for value in selected_ids.split(",") if value.strip()]
        if indicator_id in selected_ids:
            return {"classification": "direct", "evidence": [indicator_id],
                    "reason": "기업 분석 설정에서 선택한 지표"}
        direct_fields = ("products", "raw_materials", "key_customers", "key_suppliers")
        direct_terms = [value.casefold() for field in direct_fields
                        for value in FinanceMarketProvider._profile_values(company, field)]
        label = " ".join(str(item.get(k) or "") for k in ("id", "name", "category", "source")).casefold()
        exact = [term for term in direct_terms if len(term) >= 4 and "\ufffd" not in term and term in label]
        if exact:
            return {"classification": "direct", "evidence": exact,
                    "reason": "기업 프로필 항목과 지표 메타데이터가 직접 일치"}
        industry = " ".join(str(company.get(k) or "") for k in ("industry", "sub_industry")).casefold()
        manufacturing = any(token in industry for token in ("\uC81C\uC870", "manufactur", "반도체", "semiconductor"))
        has_trade_countries = bool(company.get("export_countries") or company.get("import_countries"))
        has_fx_exposure = bool(company.get("fx_settlement_ratio") or company.get("has_fx_exposure"))
        has_raw_materials = bool(company.get("raw_materials"))
        finance_context = " ".join(str(company.get(k) or "") for k in ("interest_areas", "risk_concerns")).casefold()
        has_loan_exposure = any(term in finance_context for term in ("loan", "credit", "대출", "차입", "금리", "이자"))
        raw_materials = " ".join(FinanceMarketProvider._profile_values(company, "raw_materials")).casefold()
        copper_related = any(term in raw_materials for term in ("동박", "구리", "copper"))
        aluminum_related = any(term in raw_materials for term in ("알루미늄", "aluminium", "aluminum"))
        commodity_ids = {"PCOPPUSDM", "HG=F"} if copper_related else set()
        if aluminum_related:
            commodity_ids.update({"PALUMUSDM"})
        if indicator_id in commodity_ids:
            return {"classification": "indirect", "evidence": [indicator_id],
                    "reason": "관련 원자재 시장 참고 가격이며 기업의 실제 구매 단가와 다름"}
        if indicator_id == "USD_KRW" and has_fx_exposure:
            return {"classification": "direct", "evidence": [indicator_id],
                    "reason": "Company context has a configured foreign currency settlement share."}
        manufacturing_ids = {"KR_MANUFACTURING_PRODUCTION", "KR_EQUIPMENT_INVESTMENT_INDEX", "INDPRO"}
        if manufacturing and str(indicator_id).startswith(("KOSIS_SEMI_", "KOSIS_ICT_")):
            return {"classification": "indirect", "evidence": [indicator_id],
                    "reason": "반도체·ICT 산업 지표이며 개별 기업 실적은 아님"}
        if manufacturing and indicator_id in manufacturing_ids:
            return {"classification": "indirect", "evidence": [indicator_id],
                    "reason": "Manufacturing sector indicator; it is not company production or investment."}
        trade_ids = {"KR_EXPORTS_USD", "KR_IMPORTS_USD"}
        if has_trade_countries and indicator_id in trade_ids:
            return {"classification": "indirect", "evidence": [indicator_id],
                    "reason": "National trade total related to configured trade countries, not company trade."}
        price_ids = {"KR_CPI_2020", "KR_PPI_2020", "CUUR0000SA0", "CUUR0000SA0L1E", "PCEPILFE", "PPIFIS"}
        rate_ids = {"KR_GOV_3Y", "KR_GOV_10Y", "KR_POLICY_RATE", "KR_CORPORATE_LOAN_RATE",
                    "KR_SME_LOAN_RATE", "DFF", "UST_2Y", "UST_10Y", "BAMLH0A0HYM2"}
        economy_ids = {"KR_REAL_GDP_QOQ", "GDPC1"}
        if ((indicator_id in price_ids and (manufacturing or has_raw_materials))
                or (indicator_id in rate_ids and (has_loan_exposure or has_fx_exposure))
                or (indicator_id in economy_ids and has_trade_countries)):
            return {"classification": "indirect", "evidence": [indicator_id],
                    "reason": "Macroeconomic reference; not a company contract price, cost, or loan rate."}
        if indicator_id in {"KOSPI", "KOSDAQ", "SP500", "NASDAQ100"} and (manufacturing or has_trade_countries):
            return {"classification": "indirect", "evidence": [indicator_id],
                    "reason": "Broad market index, not company valuation or orders."}
        broad_terms = ("exchange", "currency", "fx", "interest", "rate", "yield", "inflation",
                       "commodity", "metal", "semiconductor", "manufactur", "industry", "index")
        matched = [term for term in broad_terms if term in label]
        if matched and (manufacturing or has_trade_countries or has_fx_exposure or has_raw_materials):
            return {"classification": "indirect", "evidence": matched,
                    "reason": "거시·산업 참고 지표이며 개별 계약 또는 구매가격을 뜻하지 않음"}
        return {"classification": "unconfirmed", "evidence": [],
                "reason": "기업 프로필과 직접 연결되는 근거 없음"}

    @staticmethod
    def select_for_profile(indicators, company):
        """Choose a compact profile-specific set; keep benchmark values labeled as external context."""
        preferences = company.get("data_preferences") if isinstance(company.get("data_preferences"), dict) else {}
        configured = company.get("external_indicator_ids") or company.get("selected_external_indicators") or []
        if isinstance(configured, str):
            configured = [value.strip() for value in configured.split(",") if value.strip()]
        configured = set(configured or preferences.get("external_indicator_ids", []))
        profile_text = " ".join(value for field in
                                 ("industry", "sub_industry", "products", "raw_materials", "interest_areas", "risk_concerns")
                                 for value in FinanceMarketProvider._profile_values(company, field)).casefold()
        semiconductor = any(term in profile_text for term in ("반도체", "semiconductor"))
        manufacturing = semiconductor or any(term in profile_text for term in ("제조", "manufactur"))
        raw_materials = " ".join(FinanceMarketProvider._profile_values(company, "raw_materials")).casefold()
        has_materials = bool(raw_materials)
        has_fx = bool(company.get("fx_settlement_ratio") or company.get("has_fx_exposure"))
        has_loan = bool(company.get("has_loan_exposure")) or any(term in profile_text for term in ("loan", "credit", "대출", "차입", "금리", "이자"))
        copper_related = any(term in raw_materials for term in ("동박", "구리", "copper"))
        aluminum_related = any(term in raw_materials for term in ("알루미늄", "aluminium", "aluminum"))
        commodity_ids = {"PCOPPUSDM"} if copper_related else set()
        if aluminum_related:
            commodity_ids.add("PALUMUSDM")
        result = []
        semi_prefixes = ("KOSIS_SEMI_", "KOSIS_ICT_")
        industry_ids = {"KR_MANUFACTURING_PRODUCTION", "KR_EQUIPMENT_INVESTMENT_INDEX", "INDPRO"}
        price_ids = {"KR_CPI_2020", "KR_PPI_2020"}
        loan_ids = {"KR_CORPORATE_LOAN_RATE", "KR_SME_LOAN_RATE", "KR_POLICY_RATE", "KR_GOV_3Y", "KR_GOV_10Y"}
        currency_ids = {"USD": "USD_KRW", "CNY": "CNY_KRW", "JPY": "JPY100_KRW",
                        "EUR": "EUR_KRW", "VND": "VND100_KRW"}
        actual_currencies = {str(value).upper() for value in company.get("foreign_currencies", [])}
        fx_ids = ({currency_ids[currency] for currency in actual_currencies if currency in currency_ids}
                  if actual_currencies else set(currency_ids.values()))
        country_profile = " ".join(value for field in ("export_countries", "import_countries")
                                    for value in FinanceMarketProvider._profile_values(company, field)).casefold()
        country_indicators = {
            "us": {"GDPC1", "CUUR0000SA0"}, "united states": {"GDPC1", "CUUR0000SA0"},
            "cn": {"NGDPRXDCCNA", "FPCPITOTLZGCHN"}, "china": {"NGDPRXDCCNA", "FPCPITOTLZGCHN"},
            "jp": {"JPNRGDPEXP", "JPNPRINTO01GYSAM"}, "japan": {"JPNRGDPEXP", "JPNPRINTO01GYSAM"},
            "de": {"CLVMNACSCAB1GQDE", "CP0000DEM086NEST"}, "germany": {"CLVMNACSCAB1GQDE", "CP0000DEM086NEST"},
            "vn": {"MKTGDPVNA646NWDB", "FPCPITOTLZGVNM"}, "vietnam": {"MKTGDPVNA646NWDB", "FPCPITOTLZGVNM"},
        }
        economy_ids = {indicator for country, ids in country_indicators.items()
                       if country in country_profile for indicator in ids}
        if any(term in country_profile for term in ("미국", "usa", "u.s.")):
            economy_ids.update(country_indicators["us"])
        if "중국" in country_profile:
            economy_ids.update(country_indicators["cn"])
        if "일본" in country_profile:
            economy_ids.update(country_indicators["jp"])
        if "독일" in country_profile:
            economy_ids.update(country_indicators["de"])
        if "베트남" in country_profile:
            economy_ids.update(country_indicators["vn"])
        for item in indicators:
            indicator_id = item.get("indicator_id") or item.get("id")
            label = " ".join(str(item.get(key) or "") for key in ("name", "name_ko", "name_en", "source_definition")).casefold()
            product_match = any(term.casefold() in label
                                for field in ("products", "raw_materials")
                                for term in FinanceMarketProvider._profile_values(company, field)
                                if len(term.strip()) >= 4)
            selected = (indicator_id in configured or product_match
                        or indicator_id in commodity_ids
                        or (semiconductor and str(indicator_id).startswith(semi_prefixes))
                        or (manufacturing and indicator_id in industry_ids)
                        or ((manufacturing or has_materials) and indicator_id in price_ids)
                        or (indicator_id in commodity_ids)
                        or (has_fx and indicator_id in fx_ids)
                        or (has_loan and indicator_id in loan_ids)
                        or (indicator_id in economy_ids and bool(country_profile)))
            if selected:
                if indicator_id in configured:
                    reason = "기업 설정에서 직접 선택"
                elif indicator_id in commodity_ids:
                    reason = "기업 원자재와 관련된 시장 참고가격; 실제 구매단가와 구분"
                elif str(indicator_id).startswith(semi_prefixes):
                    reason = "기업 업종과 관련된 반도체·ICT 산업 지표; 개별 기업 실적이 아님"
                elif indicator_id in economy_ids:
                    reason = "기업 주요 교역국의 거시 지표; 개별 기업 실적이 아님"
                elif indicator_id in loan_ids:
                    reason = "기업 대출·금리 관심 정보와 관련된 시장 참고금리; 계약금리와 구분"
                elif indicator_id in {"USD_KRW", "CNY_KRW", "JPY100_KRW", "EUR_KRW", "VND100_KRW"}:
                    reason = "기업 외화 결제 설정과 관련된 환율"
                else:
                    reason = "기업 업종·제품·원자재 설정과 관련된 참고 지표"
                result.append({**item, "selection_basis": reason})
        return result

    def series(self, indicator_id, as_of, start=None):
        start = start or (date.fromisoformat(as_of) - timedelta(days=365)).isoformat()
        payload, status = self._get(f"indicators/{indicator_id}/series", {"start": start, "end": as_of})
        if status != "available":
            return {"status": status, "points": []}
        points = [p for p in payload.get("points", [])
                  if p.get("time") and p.get("value") is not None and (start is None or p["time"][:10] >= start[:10])
                  and p["time"][:10] <= as_of[:10]]
        latest = points[-1] if points else None
        frequency = payload.get("frequency")
        stale = False
        if latest:
            observed = date.fromisoformat(latest["time"][:10])
            cutoff = date.fromisoformat(as_of)
            stale = (cutoff-observed).days > (45 if frequency == "monthly" else 21 if frequency == "weekly" else 120 if frequency == "quarterly" else 10)
        return {"indicator_id": indicator_id, "status": "stale" if stale else "available" if latest else "unavailable",
                "unit": payload.get("unit"), "frequency": frequency, "source": payload.get("source"),
                "points": points, "latest": latest}

    @staticmethod
    def profile_trade_selection(company):
        """Return only explicitly configured or semiconductor-related HS/country filters."""
        import re
        preferences = company.get("data_preferences") if isinstance(company.get("data_preferences"), dict) else {}
        values = " ".join(value for field in ("industry", "sub_industry", "products", "raw_materials")
                           for value in FinanceMarketProvider._profile_values(company, field))
        configured_codes = company.get("customs_hs_codes") or preferences.get("customs_hs_codes") or []
        if isinstance(configured_codes, str):
            configured_codes = [value.strip() for value in configured_codes.split(",") if value.strip()]
        codes = [str(value) for value in configured_codes if re.fullmatch(r"\d{4,6}", str(value))]
        codes += re.findall(r"(?:HS\s*code|HS\s*코드|HS)\s*[:#]?\s*(\d{4,6})", values, re.IGNORECASE)
        codes = list(dict.fromkeys(codes))
        broad_default = False
        if not codes and any(term in values.casefold() for term in ("반도체", "semiconductor")):
            codes = ["8542"]
            broad_default = True
        country_text = " ".join(value for field in ("export_countries", "import_countries")
                                 for value in FinanceMarketProvider._profile_values(company, field))
        country_map = {"US": ("US", "미국", "united states"), "CN": ("CN", "중국", "china"),
                       "JP": ("JP", "일본", "japan"), "DE": ("DE", "독일", "germany"),
                       "VN": ("VN", "베트남", "vietnam"), "KR": ("KR", "한국", "korea"),
                       "TW": ("TW", "대만", "taiwan"), "SG": ("SG", "싱가포르", "singapore")}
        countries = [code for code, terms in country_map.items()
                     if any(term.casefold() in country_text.casefold() for term in terms)]
        return {"requested_hs_codes": codes[:5], "country_codes": countries[:8],
                "hs_code_basis": "industry_broad_default" if broad_default else "company_profile_or_setting",
                "hs_code_confidence": "broad" if broad_default else "configured",
                "hs_code_reason": "업종 기반 HS 4단위 범위이며 기업별 제품·원자재의 정확한 분류가 아님" if broad_default else "기업 설정 또는 프로필에서 확인한 HS 코드"}

    def trade_catalog(self, company, *, selection=None):
        selection = selection or self.profile_trade_selection(company)
        if not selection["requested_hs_codes"] or not selection["country_codes"]:
            return {"status": "unavailable", "items": [], "selection": selection,
                    "reason": "관련 HS 품목 또는 주요 교역국 설정이 없어 관세 시계열을 선택하지 않음"}
        params = [("requested_hs_code", code) for code in selection["requested_hs_codes"]]
        params += [("country_code", code) for code in selection["country_codes"]]
        params += [("measure", measure) for measure in ("export_usd", "import_usd")]
        payload, status = self._get("trade/catalog", params)
        return {"status": status, "items": payload.get("items", []) if payload else [],
                "selection": selection, "source": "Korea Customs Service", "generated_data": False}

    def exchange_rate(self, pair, as_of, observation=None):
        parts = pair.split("/")
        if len(parts) != 2 or any(len(part) != 3 for part in parts):
            return {"value": None, "currency_pair": pair, "as_of": as_of,
                    "observed_at": None, "source": None, "status": "unavailable"}
        base_currency, quote_currency = (part.upper() for part in parts)
        # Finance exposes currency pairs as economic indicator IDs such as USD_KRW.
        if observation and observation.get("value") is not None and observation.get("observation_date"):
            series = {**observation, "latest": {"time": observation["observation_date"], "value": observation["value"]}}
        else:
            series = self.series(f"{base_currency}_{quote_currency}", as_of)
        point = series.get("latest")
        age_days = ((date.fromisoformat(as_of) - date.fromisoformat(point["time"][:10])).days
                    if point else None)
        return {"value": point.get("value") if point else None, "currency_pair": pair,
                "unit": f"{quote_currency} per {base_currency}", "source_unit": series.get("source_unit") or series.get("unit"), "as_of": as_of,
                "observed_at": point.get("time") if point else None,
                "source": series.get("source"), "frequency": series.get("frequency"),
                "age_days": age_days, "status": series.get("status", "unavailable")}
