# Finance 외부환경 분석 API 연동 계약

## 실제 확인

2026-12-07에 `http://127.0.0.1:8002/api/news-sns/industry-trends/external-environment-analysis`를 호출했고 HTTP 200을 확인했다. OpenAPI에도 아래 네 선택 쿼리 파라미터가 등록되어 있었다. 서버 프로세스 식별 권한 없이도 현재 응답이 새 경로와 새 응답 필드를 제공하는 것은 확인했다.

Base URL은 배포 환경의 Finance API 주소로 교체하고 아래 경로를 유지한다.

```http
GET {FINANCE_BASE_URL}/api/news-sns/industry-trends/external-environment-analysis
```

| 파라미터 | 기본값 | 설명 |
|---|---|---|
| `start` | 생략 시 제한 없음 (`null`) | `YYYY-MM-DD`, 포함 시작일 |
| `end` | 생략 시 제한 없음 (`null`) | `YYYY-MM-DD`, 포함 종료일 |
| `industry_id` | 생략 시 전체 산업 | `backend/app/features/news_sns/profiles.json`에 등록된 산업 ID |
| `event_id` | 생략 시 ID 제한 없음 | 응답의 정확한 Finance 이벤트 ID |

기간은 `event_date`의 날짜 부분을 기준으로 양 끝을 포함해 필터링한다. 공식 문서는 공식 발표일을 쓴다. 뉴스 이벤트는 기사에 실제 사건일이 없을 때 대표 기사 발행일을 대용 날짜로 쓰며 `event_date_basis`로 구분한다. 기간 제한이 없으면 날짜가 없는 이벤트도 반환될 수 있다.

산업 필터는 `analysis.industry_ids`와 `expected_impacts[].industry_impacts[].industry_id`를 검사한다. 직접·간접 관계를 모두 포함하고 프로필의 부모·자식 산업 분류도 함께 매칭한다. `common_economy_policy`로 분류된 이벤트는 어떤 특정 산업 ID 조회에도 포함한다. 따라서 필터 결과 수는 해당 산업에 직접 영향이 입증된 이벤트 수와 같지 않다.

## 응답 구조

실제 응답 전체는 [FINAL_PROJECT_NEWS_API_SAMPLE.json](validation/FINAL_PROJECT_NEWS_API_SAMPLE.json)에 저장했다. 호출 시점의 무필터 응답 전체 22건이며, 응답을 선별·축약하지 않았다.

최상위 필드:

- `start`, `end`, `industry_id`, `event_id`: 적용한 요청 필터. 미지정 값은 `null`.
- `count`: 반환 이벤트 수.
- `events`: 필터에 맞는 이벤트 레코드 배열.

이벤트 필드:

- `event_id`: Finance 외부환경 결과의 고유 키.
- `event_type`: `official_document` 또는 `news_event`.
- `title`, `status`: 제목과 상태. 현재 조회 경로는 `completed`만 반환한다.
- `input_hash`, `analysis_schema_version`: 분석 입력 지문과 구조화 분석 스키마 버전.
- `event_date`, `event_date_basis`: 날짜와 날짜 산정 근거.
- `official_url`: 공식 문서 원문 URL. 뉴스 이벤트에서는 `null`일 수 있다.
- `representative_article`, `source_details`: 대표 기사와 공식 문서·기사 출처. 각 출처에 제목, 매체, 발행 시각, URL이 있으면 포함된다.
- `source_ids`: 분석 출처 ID 목록.
- `source_periods`: 분석에 사용한 저장 결과 기간.
- `metadata_hash`: 출처·날짜 메타데이터 지문.
- `program_implementation_periods`: 정책 효력, 사업 기간, 회계 기간, 예정 완료일. 예상 영향 지속 기간과 별도다.
- `analysis`: `observed_facts`, `entities`, `industry_ids`, `countries_regions`, `products_technologies_commodities`, `supply_chain_relations`, `expected_impacts`, `unresolved_fields`, `program_implementation_periods`.
- `expected_impacts`: 위험·기회 분류, 잠재 상태, 영향 경로, 영향 기업·기관, 산업별 직접·간접 관계, 지역, 제품·기술·원자재, 근거 및 예상 영향 기간 상태를 제공한다.

`status=completed`는 구조화 분석 레코드가 저장됐다는 뜻이다. 필드별 정보가 모두 확인됐다는 뜻은 아니다. 미확인 내용은 `unresolved_fields`, 영향 기간은 `expected_impact_horizon_status=unresolved`, 영향 미도출은 빈 `expected_impacts`로 구분한다. 이 API는 미분석·부분 분석 문서를 별도 상태로 반환하지 않고 완료 이벤트 조회에서 제외한다. 따라서 `count=0`은 해당 필터에서 분석 완료 이벤트가 없다는 뜻이며 미분석 데이터가 없다는 뜻은 아니다.

## 현재 제공 범위와 미제공 필드

현재 저장 결과는 총 22건(공식 문서 12건, 뉴스 이벤트 10건), 모두 `source_periods=2026-11-20/2026-11-26`이다. 개별 `event_date` 범위는 2026-11-20~26이다. 반도체 ID 필터의 실제 결과는 17건이며, 직접·간접 관련 이벤트와 공통 경제·정책 이벤트를 포함한 필터 결과다. 22건은 현재 MVP 분석 완료분이지 전체 수집 사건 수가 아니다. 이 API는 전체 사건 수나 미분석 분모를 제공하지 않는다.

제공 여부:

| 항목 | 제공 여부 |
|---|---|
| 중요도·신규성 점수 | 미제공 |
| 기사 언급량·그룹 기사 수 | 미제공 |
| 위험·기회 및 예상 영향 경로 | `expected_impacts`에 제공 |
| 관련 산업·기업·기관·국가·제품·원자재 | 분석된 범위에서 제공 |
| 시장 가격의 실제 반응·사후 성과 | 미제공. 예상 영향과 실제 시장 반응은 별개 |
| 분석 생성 시각 | 미제공. `event_date`는 분석 완료 시각이 아님 |
| 페이지네이션·limit/offset | 미제공. 일치하는 완료 레코드를 한 번에 반환 |
| 요청 인증 | 이 라우트 코드에 별도 인증 파라미터·토큰 검증 없음. 배포 프록시 정책은 별도 확인 필요 |

데이터 기준은 응답 이벤트의 `event_date`, 분석 입력 범위는 각 레코드의 `source_periods`로 확인한다. 응답에는 전체 분석 완료 시각이나 총 수집 범위가 없다.

## 기존 통합 사건 ID 연결 및 중복 처리

외부환경 API의 `event_id`는 기존 통합 사건 레지스트리의 canonical/integrated event ID와 같은 ID가 아니며, 응답에는 `canonical_event_id`, `integrated_event_id`, alias 목록이 없다.

- 공식 문서: `opendart:<문서 ID>` 또는 정책 릴리스 ID. 해당 문서 API와 연결할 때는 문서 ID를 기준으로 한다.
- 뉴스 이벤트: `candidate_<hash>` 형식의 기존 뉴스 그룹 ID. 그룹 구성 기사는 `source_ids`/`source_details`의 `news:<article_id>` 또는 `article_id`로 식별한다.
- 기존 통합 사건과의 교차 확인은 양쪽 응답에 공통으로 있는 공식 문서 ID 또는 기사 ID로 수행한다. 제목·회사명만으로 자동 병합하지 않는다. 한 외부환경 `event_id`가 여러 기사/문서 ID를 참조할 수 있으므로 이벤트 ID와 출처 ID를 구분한다.

이 응답은 특정 회사의 실제 경영 영향이나 대응 전략을 판정하지 않는다. Final-project에서 기업 설정과 내부 데이터를 결합해 범용 외부환경 분석을 해석해야 한다.

## EC2 배포

Finance 백엔드의 기존 데이터 루트는 `backend/data/news_sns`이며, 누적 외부환경 결과는 `external_environment_analyses.json`에 저장된다. 배포본에도 이 파일이 같은 상대 경로에 있어야 기존 결과를 조회할 수 있다. 산업 필터는 `backend/app/features/news_sns/profiles.json`을 읽으므로 이 설정 파일도 배포되어야 한다. 분석 조회는 저장 JSON을 읽으며 GET 중 AI 호출은 하지 않는다.

Finance API Base URL 설정은 호출 측에서 기존 환경변수와 설정을 그대로 사용하고 경로만 위 API 경로로 합치면 된다. 이 Finance 저장소에는 Final-project의 Base URL 환경변수명이 없어 해당 이름과 EC2 배포 변수 주입은 여기서 검증하지 않았다. AWS EC2가 배포 대상이며 Render, TiDB 연결·이전은 이 계약에 포함하지 않는다.


## News / SNS list and detail APIs (2026-12-10 implementation)

**Implementation baseline:** deployed Finance commit `b69cb2931d8324f6c051d9bd53136ca27bdbd83`. The prior `actual_external_environment_analysis` sample remains preserved as a complete nested response in `docs/validation/FINAL_PROJECT_NEWS_API_SAMPLE.json`. Newly added request/response bodies in that file are code-based projections unless explicitly marked as measured production metadata; they are not newly fetched responses.

### Base URL and routes

Use the production base URL from Final-project's existing `FINANCE_BASE_URL`, currently `https://ajb-finance.duckdns.org`. Do not hardcode a local address in production.

| Purpose | Method and endpoint | Query |
|---|---|---|
| Latest period | `GET /api/news-sns/industry-trends/latest` | required `section=disclosures|policy|news` |
| News-group list | `GET /api/news-sns/industry-trends/news` | `start`, `end`, `limit`, `offset`, `industry_id`, `article_filter` |
| Group articles | `GET /api/news-sns/industry-trends/news/group-articles` | required `group_id`, `start`, `end` |
| Disclosures | `GET /api/news-sns/industry-trends/disclosures` | `start`, `end` |
| Policy releases | `GET /api/news-sns/industry-trends/policy` | `start`, `end` |
| Structured external environment | `GET /api/news-sns/industry-trends/external-environment-analysis` | optional `start`, `end`, `industry_id`, `event_id` |

The list API's legacy defaults remain `start=2026-11-24` and `end=2026-11-26`; official-document GETs use the same generic-route defaults when dates are omitted. These are implementation defaults, not current-data discovery. Final-project should call `/latest` on entry and pass the returned dates explicitly.

### News list paging and filters

- `start`, `end`: ISO dates, inclusive period. News accepts at most 7 days; invalid/reversed periods return HTTP 400. The route selects a saved group snapshot matching that exact period. A missing saved snapshot is returned as HTTP 200 with `groups=[]`, `count=0`, and `analysis_status=not_analyzed` (plus paging metadata), not as a server error.
- `limit`: optional integer 1?100. If omitted, the legacy unpaged response is returned with full group articles for the unfiltered `all` view. This can be a large response. `offset`: nonnegative integer, default 0. A nonzero offset without `limit` returns HTTP 400.
- `article_filter`: `all` (default), `single` (article_count=1), or `multiple` (article_count is not 1). This is the list's group-size filter; there is no separate group-id filter on this endpoint.
- `industry_id`: optional ID from the deployed `profiles.json`; the currently accepted IDs are: `accommodation_food`, `agriculture`, `agriculture_forestry_fisheries`, `artificial_intelligence`, `automotive`, `aviation`, `banking`, `batteries`, `building_construction`, `chemicals`, `civil_engineering`, `cloud_computing`, `common_economy_policy`, `construction`, `construction_equipment`, `construction_materials`, `consulting`, `data_centers`, `ecommerce`, `electronic_components`, `engineering_services`, `finance_insurance`, `fintech`, `fisheries`, `food_manufacturing`, `food_services`, `forestry`, `general_manufacturing`, `healthcare_services`, `healthcare_social_welfare`, `hospitals`, `hotels`, `import_export`, `industrial_machinery`, `information_communications`, `insurance`, `livestock`, `logistics`, `manufacturing`, `medical_devices`, `medical_services`, `professional_scientific_technical`, `professional_services`, `research_development`, `restaurants`, `retail`, `road_transport`, `securities`, `semiconductor_supply_chain`, `shipping`, `software`, `steel`, `telecommunications`, `tourism_accommodation`, `transportation_storage`, `warehousing`, `wholesale`, `wholesale_retail`. Unknown IDs return HTTP 400. The list filter unions group/article industry IDs with saved external-analysis industry/impact IDs.
- Filtering is applied before page slicing. The complete result is sorted by descending `article_count`, then ascending `candidate_group_id`; filtering does not re-sort it.
- `count` and `total_count` are the number of groups after filters. `page_count` is the number returned in this page. `has_more` and `next_offset` tell the client whether to request another page. Request `offset=next_offset`; do not increment by the requested limit if a shorter page was returned.
- A page response includes `start`, `end`, `groups`, `count`, `total_count`, `page_count`, `offset`, `limit`, `has_more`, `next_offset`, `analysis_complete_count`, `industries` (`[{industry_id, group_count}]`), `article_filter`, and `view_cache_hit`. It also carries source metadata when present, including `document_count`, `analysis_status`, `cached`, `elapsed_seconds`, and `summary_run`; these are not pagination controls. Group records retain summary, importance, representative article, group ID, article count and external-environment fields, but paged responses omit the full `articles` array and `merge_evidence`.
- The legacy unpaged call remains supported. For no filters and no paging parameters it returns the complete response and articles as before, with the newer paging metadata added. Prefer paging for screens; full legacy responses are large.

### Lazy group-article detail

`GET /api/news-sns/industry-trends/news/group-articles?group_id=<candidate_group_id>&start=YYYY-MM-DD&end=YYYY-MM-DD` returns `{group_id, articles, merge_evidence_present, count}`. `group_id` is the exact `candidate_group_id` from the list, passed as a query parameter, not a URL path segment. Dates must identify a valid news period (maximum 7 days). A missing group returns HTTP 404 with `{"detail":"news group not found"}`. This endpoint has no article-level `limit`/`offset`; it returns all articles in that group. Fetch only after the user expands a group's article list.

### Disclosure and policy periods

Call `/latest?section=disclosures` or `policy` first, then pass `start` and `end` explicitly to the corresponding GET. Latest dates come from indexed maximum filing/publication dates; disclosures use the later of Korean OpenDART and SEC dates. The range is inclusive and up to 30 days. These API paths and parameters were not changed by news paging.

For an exact saved period, the response has `section`, `document_count`, `search`, and `items`. If no saved period file exists, the code's fallback response uses `start`, `end`, `items`, `count`, `analysis_status`, and `related_news_search`; therefore clients should tolerate both currently implemented shapes. Item records contain the original document fields and cached `analysis`, `analysis_status`, `related_news`, and attached `external_environment_analysis` where available. Empty periods return HTTP 200 with an empty item list. Invalid periods return HTTP 400 (`detail: invalid date range`); unsupported sections return HTTP 404 (`detail: unknown section`).

### External-environment analysis compatibility

The existing `GET /api/news-sns/industry-trends/external-environment-analysis` request/response contract is unchanged: optional `start`, `end`, `industry_id`, and `event_id`; response keys `start`, `end`, `industry_id`, `event_id`, `count`, and `events`. It reads saved structured analyses and applies its own date/industry/event filters. News-list pagination and `article_filter` do not limit, page, or otherwise change this result. This endpoint has no pagination/limit parameter in the current code.

The preserved 22-event sample is the existing analyzed dataset at the time it was captured, not a maximum, page size, or system processing limit. Future analysis-complete events may be included by the same filters. Use this API for company-context/AI external-environment analysis; use the news list and article-detail APIs for screen display and article browsing. Do not substitute a page of news groups for the full external-analysis query.

`event_id` is a Finance external-analysis event key, not necessarily a canonical/integrated event ID from another event registry. Join systems by shared `source_ids`, official document IDs, or article IDs as previously documented.

### Cache, errors, latency, and client guidance

The news read view is disk-backed under `backend/data/news_sns/industry_trends_cache/api_view_cache`. Its fingerprint uses source path, size and modification time for saved group inputs, summaries, official-news link results, external-analysis inputs, profiles and embedding-store files. A changed fingerprint or new date period creates a new view; temporary files are completed before an atomic directory replacement. The cache retains at most 4 periods and 2 source versions per period. A process-local lock prevents duplicate creation in the current one-worker Backend deployment. `view_cache_hit` is diagnostic; it is not an HTTP cache header. Cache creation is lazy on the first GET for a period/source version.

Expected HTTP errors are FastAPI JSON objects such as `{"detail":"invalid period"}` (400), `{"detail":"invalid article_filter"}` (400), `{"detail":"unknown industry_id"}` (400), `{"detail":"limit is required when offset is nonzero"}` (400), and the missing-group 404 above. FastAPI parameter validation (for example `limit=0`, `limit=101`, a negative offset, or a missing required query parameter) returns HTTP 422 with a `detail` array of validation records. Unexpected 5xx/network errors should be surfaced as section errors; do not treat them as an empty result. A valid period without a saved news snapshot returns HTTP 200 and an empty, `analysis_status=not_analyzed` page. Latest-date with no data returns HTTP 200 and `{start:null,end:null}`.

Recorded production measurements for the same news period: before paging, 5,739 ms first / 4,717 ms repeat and 17,550,292 bytes for 4,803 groups; after paging, first measured cache-hit request 393.1 ms / 126,559 bytes for 10 groups, warm request 82.4 ms, and next page 24.8 ms / 45,072 bytes. The first measured request was already a cache hit: an HTTP cold-cache request was not verified. A separate local cold view build took about 4.7 s end-to-end with 147.4 MiB sampled peak process RSS under a 600 MiB watchdog; this is not an EC2 cold-cache measurement. The disclosures latest endpoint improved from about 3.5 s to 24 ms; `EXPLAIN QUERY PLAN` used the covering date indexes. These are recorded observations, not latency guarantees.

Final-project client recommendations (not server-enforced): use a 15-second GET timeout for initial/list and external-analysis requests, 10 seconds for group detail, and cancel superseded requests when period/filter changes. Cache list responses for about 30 seconds using the full key `(start,end,limit,offset,industry_id,article_filter)`; cache external analysis separately by `(start,end,industry_id,event_id)` for up to 5 minutes. Provide an explicit refresh after known data updates. Render sections independently and show retry/error state for 5xx/timeouts; avoid automatic tight retries.

### Final-project request flow

1. Resolve `FINANCE_BASE_URL` from server-side configuration. Call latest endpoints in parallel for the sections and pass the returned period explicitly.
2. For the news screen, request `limit=10&offset=0&article_filter=multiple` (or the selected filter); include `industry_id` only when selected. Render the 10 groups immediately.
3. On ?load more?, request `offset=next_offset` with the same start/end/limit/filter tuple and append groups after deduplicating by `candidate_group_id`.
4. Fetch the group-articles route only when that group's details expand. Cancel the request if the period/group changes.
5. Load disclosures, policy, and external-environment analysis independently. Use the external-analysis endpoint for the AI context, not the currently visible news page.
6. Do not call `POST /industry-trends/news/summarize` from page loading: it is an explicit analysis route and is not the read-only list API.

See `docs/validation/FINAL_PROJECT_NEWS_API_SAMPLE.json` for the preserved external-analysis response, code-based list/detail/error examples, and recorded production measurements.
