# Validation Note

Independent SerpApi Google Search demonstration — evidence of what was checked,
how, and what was **not** verified.

- **Date:** 2025-01-06
- **Environment:** Linux, Python 3.14.10, git 2.56.1
- **API key used:** none
- **Live API requests made:** none
- **Official docs re-checked:** yes (URLs and findings below)

---

## 1. Documentation sources consulted

All pages were fetched on 2025-01-06. Status shown is the HTTP status observed at
fetch time.

| Source | Fetch | Used for |
| --- | --- | --- |
| <https://serpapi.com/search-api> (`.md` variant: `/search-api.md`, 21,542 bytes) | `200` | Endpoint, `q`/`engine`/`hl`/`gl`/`location`/`start`/`device`/`google_domain`/`no_cache`/`api_key`, response fields, pagination block |
| <https://serpapi.com/api-status-and-error-codes> | `200` | HTTP status table, `{"error": "..."}` body, `search_metadata.status` values, documented example messages |
| <https://serpapi.com/pagination> | `200` | `start` offsets in multiples of 10, `serpapi_pagination.next`, result-depth limit (~450), omitted-results notice |
| <https://serpapi.com/locations-api> | `200` | `canonical_name` guidance for the `location` parameter |

Link check at the end of the work:

```text
200  https://serpapi.com/search-api
200  https://serpapi.com/api-status-and-error-codes
200  https://serpapi.com/pagination
200  https://serpapi.com/locations-api
200  https://serpapi.com/google-countries
200  https://serpapi.com/google-languages
200  https://serpapi.com/plan
200  https://serpapi.com/manage-api-key
```

---

## 2. Traceability: documentation claim → code

| Claim taken from the docs | Code location | Test evidence |
| --- | --- | --- |
| Endpoint is `GET https://serpapi.com/search`; `q` and `api_key` are required | `client.DEFAULT_ENDPOINT`, `client.build_params` | `test_single_page_uses_documented_parameters`, dry-run output |
| `engine=google` is the documented default | `SearchConfig.engine`, `build_params` | `test_documented_defaults` |
| `hl` is a 2/3-letter language code, optionally with region | `SearchConfig.hl` (pass-through, no local narrowing) | `test_localization_and_pagination_params`, Arabic CLI test |
| `gl` is a two-letter country code | `SearchConfig.gl` | `test_localization_and_pagination_params` |
| `location` is a canonical city-level name and conflicts with `uule`/`lat`/`lon` | `SearchConfig.location`; conflict is documented, not enforced because this demo never sends the conflicting params | dry-run with `Austin,Texas,United States` |
| `start` offsets are `0, 10, 20, …` | `PAGE_SIZE`, `build_params`, `paginate` | `test_start_must_be_multiple_of_ten`, `test_pagination_stops_when_no_next_page` |
| `device` accepts `desktop`/`tablet`/`mobile` | `SUPPORTED_DEVICES` | `test_invalid_device_is_rejected` |
| `no_cache=true` bypasses the 1-hour cache | `SearchConfig.no_cache` → `no_cache=true` | `test_localization_and_pagination_params` |
| HTTP `400/401/403/404/410/429/500/503` semantics | `errors.DOCUMENTED_STATUS_LABELS`, `HTTP_HINTS` | `test_bad_request_maps_to_400`, `test_invalid_key_maps_to_401`, `test_other_documented_client_errors_map_to_status`, `test_out_of_searches_maps_to_429_without_retry`, `test_retries_are_exhausted_for_server_errors` |
| Error body is `{"error": "..."}` | `SerpApiError.from_http` | same tests assert the message text |
| `search_metadata.status` is `Success`/`Processing`/`Queued`/`Error` | `SerpApiClient._raise_for_search_status` (`Error` raises; the others are passed through) | `test_search_status_error_raises_even_with_http_200` |
| `Success` with empty results still carries a top-level `error` | `paginate` returns the page; CLI prints the message as a note | `test_success_with_empty_results_is_not_an_error` |
| `serpapi_pagination.next` signals another page | `paginate` stop condition | `test_pagination_stops_when_no_next_page` |
| Google limits reachable depth (~450 results) | README limitation; no attempt to bypass | — (documented only) |
| `429` means throughput exceeded **or** out of searches | `HTTP_HINTS[429]`; retries are opt-in | `test_out_of_searches_maps_to_429_without_retry` |

### Deliberate design decisions (not API claims)

- Retries are **off by default** because a `429` can mean an exhausted plan;
  retrying is opt-in via `--retries`.
- Pagination rebuilds the request per page instead of following
  `serpapi_pagination.next`, so the API key can be redacted and parameters kept
  explicit. Following `next` remains a documented alternative.
- The client sends only parameters documented on the Search API page. It does
  not add undocumented tuning parameters.

---

## 3. Commands run and observed results

### 3.1 Syntax / byte-compilation

```console
$ python3 -m compileall -q serpapi_demo tests
$ echo $?
0
```

### 3.2 Test suite (offline)

```console
$ python3 -m unittest discover -s tests -t . -v
...
Ran 32 tests in 10.056s

OK
```

Coverage groups: URL building and percent-encoding, start/device/key
validation, redaction, pagination offsets and stop conditions, Arabic results,
documented `400`/`401`/`403`/`404`/`410`/`429`/`500` bodies, `200` +
`status=Error`, empty-but-successful results, retry counts, transient recovery,
transport retry and failure, CLI exit codes, CLI JSON output and key redaction.
The ~10 s runtime is dominated by local mock server shutdown polling, not by
network access.

### 3.3 English mock run

```console
$ python3 -m serpapi_demo --mock "coffee" --hl en --gl us --pages 3
...
Done: 3 page(s), 23 organic result(s), 23 unique link(s).
```

Observed offsets: `start=0`, `start=10`, `start=20`; the third page has no
`serpapi_pagination.next`, so a request for more pages stops there.

### 3.4 Arabic mock run

```console
$ python3 -m serpapi_demo --mock "قهوة" --hl ar --gl sa --pages 5
...
Done: 2 page(s), 13 organic result(s), 13 unique link(s).
```

Arabic titles and snippets are printed correctly; `hl=ar` and `gl=sa` are
present in the recorded request parameters.

### 3.5 Offline proof in an isolated network namespace

The mock run was repeated with no external network interface:

```console
$ unshare -rn sh -c 'ip link set lo up; python3 -m serpapi_demo --mock "coffee" --pages 2'
...
Done: 2 page(s), 20 organic result(s), 20 unique link(s).
$ echo $?
0
```

Only loopback is enabled; the run succeeds, which confirms that the demo path
does not depend on internet access.

### 3.6 Documented error path

```console
$ python3 -m serpapi_demo --mock "demo-error-429"
SerpApi Google Search — independent demonstration
Not an official SerpApi SDK. Official docs: https://serpapi.com/search-api
Mode: offline mock with synthetic fixtures (no network calls)
Error: Your account has run out of searches.
HTTP status: 429
Hint: The hourly throughput limit for this key was exceeded, or the account has run out of searches. ...
Error reference: https://serpapi.com/api-status-and-error-codes
$ echo $?
1
```

`demo-error-403` was also checked manually:

```console
$ python3 -m serpapi_demo --mock "demo-error-403"
...
Error: Mock server: this account is not permitted to perform the request.
HTTP status: 403
...
```

### 3.7 Dry run (no request, key redacted)