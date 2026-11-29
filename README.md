# SerpApi Google Search — Independent Developer Demonstration

A small, runnable integration example for SerpApi's **Google Search Engine
Results API**, written in Python with the standard library only.

> **This is an independent demonstration, not official SerpApi documentation.**
> It is not affiliated with, endorsed by, or maintained by SerpApi. It is not an
> official SDK. Behaviour described here was checked against the public docs on
> **2026-11-29**; the official pages remain the source of truth:
> [Google Search API](https://serpapi.com/search-api),
> [Status and Error Codes](https://serpapi.com/api-status-and-error-codes),
> [Pagination](https://serpapi.com/pagination).
> "SerpApi" and "Google" are trademarks of their respective owners.

**Arabic version:** [README.ar.md](README.ar.md)

---

## Contents

- [What this demonstrates](#what-this-demonstrates)
- [Requirements](#requirements)
- [Quick start: run it with no API key](#quick-start-run-it-with-no-api-key)
- [Configuration](#configuration)
- [Verified request contract](#verified-request-contract)
- [Usage](#usage)
- [Response handling](#response-handling)
- [Pagination](#pagination)
- [Error handling](#error-handling)
- [Tests](#tests)
- [Offline mock scenarios](#offline-mock-scenarios)
- [Project layout](#project-layout)
- [Assumptions and limitations](#assumptions-and-limitations)
- [Live verification / التحقق المباشر](#live-verification)
- [Official documentation](#official-documentation)

---

## What this demonstrates

- `GET https://serpapi.com/search` with `engine=google` and a required `q`.
- Localization with `hl` (language) and `gl` (country).
- A city-level `location` string, plus `device`, `google_domain` and `no_cache`.
- `start`-based pagination in documented steps of 10.
- Mapping documented HTTP failures (`400`, `401`, `403`, `404`, `410`, `429`,
  `500`, `503`) to typed Python exceptions.
- Detecting a `200 OK` response whose `search_metadata.status` is `Error`.
- Treating a `Success` response with zero organic results as empty, not failed.
- Retrying only transient statuses, with exponential backoff and `Retry-After`.
- Never printing or persisting the API key.

The code intentionally stays close to the wire format so the request and the
response are easy to inspect.

## Requirements

- Python **3.9 or newer** (tested with Python 3.14.10).
- No third-party packages, no build step, no virtualenv required.
- For live searches only: a SerpApi account and API key.

## Quick start: run it with no API key

The repository bundles a local mock server and synthetic fixtures, so the full
client path — request building, pagination, parsing and error handling — runs
offline.

```bash
git clone https://github.com/Sifr-Dev/SerpApi-Tutorial.git
cd SerpApi-Tutorial
python3 -m serpapi_demo --mock "coffee" --hl en --gl us --pages 3
```

Expected shape of the output (fixture content is synthetic, links point at
`example.com`):

```text
SerpApi Google Search — independent demonstration
Not an official SerpApi SDK. Official docs: https://serpapi.com/search-api
Mode: offline mock with synthetic fixtures (no network calls)

Page 1 · start=0 · status=Success · 10 organic result(s)
  1. Coffee — Wikipedia
     https://example.com/coffee/wikipedia
     Coffee is a brewed beverage prepared from roasted coffee beans, ...

Page 2 · start=10 · status=Success · 10 organic result(s)
  ...

Page 3 · start=20 · status=Success · 3 organic result(s)
  ...

Done: 3 page(s), 23 organic result(s), 23 unique link(s).
```

Arabic output through the same code path:

```bash
python3 -m serpapi_demo --mock "قهوة" --hl ar --gl sa --pages 5
```

Exit code `0` means the collected pages were retrieved successfully. A
documented API failure exits `1`; a local configuration error exits `2`.

## Configuration

### Environment variable

| Variable | Required | Purpose |
| --- | --- | --- |
| `SERPAPI_API_KEY` | For live searches | SerpApi private key. Read at runtime; never written to disk by this demo. |

```bash
export SERPAPI_API_KEY="your_serpapi_api_key_here"
```

`.env.example` exists as a template, but this demo deliberately has **no
dotenv dependency** and does not auto-load `.env`. Source it yourself if you
want to:

```bash
set -a; . ./.env; set +a
```

`.env` is ignored by git.

### Command-line options

| Option | Default | Meaning |
| --- | --- | --- |
| `query` (positional) | — | Sent as `q`; required and must be non-empty. |
| `--api-key` | `$SERPAPI_API_KEY` | Overrides the environment variable. |
| `--hl` | omitted | Google language code, e.g. `en`, `en-gb`, `ar`. |
| `--gl` | omitted | Google country code, e.g. `us`, `uk`, `sa`. |
| `--location` | omitted | Canonical location, e.g. `"Austin,Texas,United States"`. |
| `--start` | `0` | Result offset; must be a multiple of 10. |
| `--pages` | `1` | Maximum number of result pages to request. |
| `--device` | `desktop` | `desktop`, `tablet` or `mobile`. |
| `--google-domain` | omitted | `google_domain`, e.g. `google.com`. |
| `--no-cache` | off | Sends `no_cache=true`. |
| `--timeout` | `20` | Socket timeout in seconds. |
| `--retries` | `0` | Retries for `429`/`5xx` and transport errors. |
| `--dry-run` | off | Print the redacted request URL; make no HTTP call. |
| `--mock` | off | Use the bundled offline server and fixtures. |
| `--json` | off | Print collected responses as one JSON document. |
| `--endpoint` | `https://serpapi.com/search` | Advanced: proxy or local endpoint override. |

## Verified request contract

The demo sends exactly one documented endpoint:

```text
GET https://serpapi.com/search?engine=google&q=coffee&api_key=...
```

| Parameter | In this demo | Documented behaviour |
| --- | --- | --- |
| `q` | required positional argument | The query; accepts regular Google search syntax such as `site:` and `inurl:`. |
| `engine` | always `google` | Selects the Google Search engine; `google` is the documented default. |
| `hl` | optional `--hl` | Two- or three-letter language code, optionally with a region (`en-gb`). |
| `gl` | optional `--gl` | Two-letter country code for the search (`us`, `uk`, `fr`). |
| `location` | optional `--location` | City-level canonical name recommended; cannot be combined with `uule`, `lat` or `lon`. |
| `start` | optional `--start` | Result offset: `0` first page, `10` second, `20` third. |
| `device` | `--device`, default `desktop` | `desktop`, `tablet` or `mobile`. |
| `google_domain` | optional `--google-domain` | Google domain; SerpApi defaults to `google.com`. |
| `no_cache` | `--no-cache` | `true` bypasses the one-hour cached result for identical parameters. |
| `api_key` | env or `--api-key` | Private key; required by SerpApi. |

A dry run shows the exact URL without exposing the key:

```bash
python3 -m serpapi_demo "coffee" \
  --hl en --gl us --location "Austin,Texas,United States" \
  --start 10 --dry-run
```

```text
Dry run — no HTTP request was made.
GET https://serpapi.com/search?engine=google&q=coffee&hl=en&gl=us&location=Austin%2CTexas%2CUnited+States&device=desktop&start=10&api_key=REDACTED
```

## Usage

### One live page

```bash
export SERPAPI_API_KEY="your_serpapi_api_key_here"
python3 -m serpapi_demo "coffee" --hl en --gl us
```

### Localized Arabic search

```bash
python3 -m serpapi_demo "قهوة" --hl ar --gl sa --pages 2
```

`hl` changes the interface/results language and `gl` the country context.
Arabic queries are percent-encoded by `urllib.parse`; the client never
hand-builds the query string.

A step-by-step Arabic walkthrough — `hl` versus `gl`, `location=Cairo,Egypt`,
dry-run redaction, the offline mock, the live shape, JSON output and exit
codes — is in [`examples/arabic-walkthrough.md`](examples/arabic-walkthrough.md),
with the real terminal capture in
[`examples/arabic-walkthrough.txt`](examples/arabic-walkthrough.txt).

### City-level location

```bash
python3 -m serpapi_demo "coffee" \
  --location "Austin,Texas,United States" --gl us --hl en
```

The docs recommend resolving names through the
[Locations API](https://serpapi.com/locations-api), which returns a
`canonical_name` suitable for `location`. SerpApi also recommends pairing
`location` with `gl` for consistent country filtering.

### Pagination

```bash
python3 -m serpapi_demo "coffee" --pages 3           # pages 1-3  (start=0,10,20)
python3 -m serpapi_demo "coffee" --start 20 --pages 2 # pages 3-4 (start=20,30)
```

`--start` must be a multiple of 10; anything else is rejected locally with a
configuration error instead of sending a non-documented offset.

### JSON output for downstream code

```bash
python3 -m serpapi_demo --mock "coffee" --json --pages 1 | python3 -m json.tool
```

The document contains `query`, a redacted `request_url`, `mode`, and a `pages`
array where each item has `start` and the parsed `response`.

### From Python code

[`examples/quickstart.py`](examples/quickstart.py) calls the library directly.
It uses the live API when `SERPAPI_API_KEY` is set and the offline mock
otherwise:

```bash
python3 examples/quickstart.py
```

```python
from serpapi_demo.client import SearchConfig, SerpApiClient

client = SerpApiClient(SearchConfig(api_key="...", hl="en", gl="us"))
for start, payload in client.paginate("coffee", pages=2):
    for result in payload["organic_results"]:
        print(result["position"], result["title"])
```

## Response handling

The client reads only fields that appear in the official response examples:

| Field | Use |
| --- | --- |
| `search_metadata.status` | `Success`, `Processing`, `Queued` or `Error`; `Error` raises `SearchFailedError`. |
| `search_information.organic_results_state` | Diagnostic only; `Fully empty` explains an empty page. |
| `organic_results[].position` | Displayed ranking position. |
| `organic_results[].title` | Printed result title. |
| `organic_results[].link` | Printed result URL, also used for de-duplication. |
| `organic_results[].snippet` | Short preview text. |
| `serpapi_pagination.next` | Presence signals another page. |
| top-level `error` | Human-readable message, including for `Success` with zero results. |

A minimal synthetic response, matching the documented shape (not live data):

```json
{
  "search_metadata": { "id": "demo-en-page-1", "status": "Success" },
  "search_information": {
    "query_displayed": "coffee",
    "total_results": 3140000000,
    "organic_results_state": "Results for exact spelling"
  },
  "organic_results": [
    {
      "position": 1,
      "title": "Coffee — Wikipedia",
      "link": "https://example.com/coffee/wikipedia",
      "displayed_link": "example.com › coffee › wikipedia",
      "snippet": "Coffee is a brewed beverage prepared from roasted coffee beans...",
      "source": "Wikipedia"
    }
  ],
  "serpapi_pagination": {
    "current": 1,
    "next": "https://serpapi.com/search.json?engine=google&q=coffee&hl=en&start=10"
  }
}
```

## Pagination

- The demo advances `start` by 10 per page, matching the documented offsets.
- It stops early when a page has no organic results or when
  `serpapi_pagination.next` is absent.
- SerpApi also returns `serpapi_pagination.next` / `previous` URLs that
  preserve the original parameters; following those URLs is an equally valid
  strategy. This demo rebuilds requests instead so it can redact the key and
  keep the parameters explicit.
- Google controls the result depth: the docs note that only a few hundred
  results (roughly 450 in their example) are reachable, even when Google
  reports billions. There is no attempt to bypass that limit.
- When Google omits similar results, the response may include an
  `omitted_results_notice` with a link that repeats the search with `filter=0`.
  This demo does not automatically follow it.

## Error handling

HTTP statuses and semantics below follow the public
[Status and Error Codes](https://serpapi.com/api-status-and-error-codes) page.

| Status | Documented meaning | Demo behaviour |
| --- | --- | --- |
| `200` | OK | Parsed; then `search_metadata.status` is checked. |
| `400` | Bad Request; may be a missing required parameter | `SerpApiError(status=400)`; retrying is pointless. |
| `401` | No valid API key provided | `SerpApiError(status=401)`; points at the manage-key page. |
| `403` | Account lacks permission, usually deleted | `SerpApiError(status=403)`. |
| `404` | Resource does not exist | `SerpApiError(status=404)`. |
| `410` | Search expired and was deleted from the archive | `SerpApiError(status=410)`. |
| `429` | Throughput limit exceeded **or** account out of searches | `SerpApiError(status=429)`; retried only if `--retries` is set. |
| `500`, `503` | Error on SerpApi's side | Retried with backoff when `--retries` is set, then raised. |

Additional rules:

- **`200` with `search_metadata.status == "Error"`** raises
  `SearchFailedError`; the documented example message is
  `We couldn't get valid results for this search. Please try again later.`
- **`200` with `status == "Success"` and no organic results** is *not* a
  failure. The docs state that empty results are still a successful search and
  may include `Google hasn't returned any results for this query.` The CLI
  prints that message as a note.
- **Retries are opt-in** (`--retries N`, default `0`). The client retries
  `429`, `500`, `503` and transport errors with exponential
  backoff (1s, 2s, 4s… capped at 20s) and honours a numeric `Retry-After`
  header. Deterministic `4xx` responses are never retried.
- **A `429` is ambiguous**: it can mean "slow down" or "quota exhausted".
  Retrying cannot fix an exhausted plan, so the demo keeps retries off by
  default rather than silently consuming more quota.
- Error bodies use the documented single-field shape: `{"error": "..."}`.
- The API key is never included in exception messages, CLI output or the
  redacted URL. Live URLs are built only inside the request call.

Demonstrate the failure paths offline:

```bash
python3 -m serpapi_demo --mock "demo-error-429"          # exits 1, documented 429 body
python3 -m serpapi_demo --mock "demo-error-500" --retries 2
python3 -m serpapi_demo --mock "demo-search-error"       # HTTP 200, status=Error
python3 -m serpapi_demo --mock "demo-empty"              # HTTP 200, zero results
```

## Tests

```bash
python3 -m unittest discover -s tests -t . -v
```

32 tests cover URL construction and encoding, parameter validation, key
redaction, pagination stop conditions, Arabic results, documented `400`/`401`/
`403`/`404`/`410`/`429`/`500` bodies, `200` + `status=Error`, empty-but-successful responses,
retry counts, transient recovery, transport failures, and the CLI's exit codes
and JSON output. Everything runs offline. The documentation traceability
table, command log and known gaps are recorded in
[VALIDATION.md](VALIDATION.md).

## Offline mock scenarios

`--mock` starts a local HTTP server on `127.0.0.1` with an ephemeral port and
accepts the placeholder key `demo-key` automatically. The fixtures are
hand-written and synthetic; they exist to exercise documented fields and
statuses, not to imitate live rankings.

| Query | Response |
| --- | --- |
| any normal query (`coffee`, `قهوة`) | `200` with 3 English pages or 2 Arabic pages |
| `demo-empty` | `200`, `status=Success`, `organic_results=[]`, documented empty-results message |
| `demo-search-error` | `200`, `search_metadata.status=Error` |
| `demo-error-400` | `400`, `Missing query \`q\` parameter.` |
| `demo-error-401` | `401`, invalid-key message |
| `demo-error-403` | `403`, mock-labelled permission message |
| `demo-error-404` | `404`, mock-labelled not-found message |
| `demo-error-410` | `410`, mock-labelled expired-search message |
| `demo-error-429` | `429`, `Your account has run out of searches.` |
| `demo-error-500` | `500`, mock-labelled server error |
| `demo-flaky` | first call `500`, next call succeeds (retry demonstration) |
| unknown `start` offset | `200`, empty successful results |

Only `engine=google` is implemented. Any mock-only message is prefixed with
`Mock server:` so it cannot be mistaken for an official SerpApi response.

## Project layout

```text
SerpApi-Tutorial/
├── README.md                  # this file
├── README.ar.md               # Arabic translation
├── VALIDATION.md              # what was verified, commands run, outputs
├── LICENSE                    # MIT
├── .env.example               # placeholder key template
├── .github/workflows/ci.yml   # Python 3.12/3.14 offline CI
├── examples/
│   ├── quickstart.py          # library-level example
│   ├── arabic-walkthrough.md  # Arabic hl/gl/location walkthrough
│   └── arabic-walkthrough.txt # terminal recording of that walkthrough
├── serpapi_demo/
│   ├── __init__.py
│   ├── __main__.py            # python3 -m serpapi_demo
│   ├── cli.py                 # argument parsing and presentation
│   ├── client.py              # URL building, HTTP, pagination, retries
│   ├── errors.py              # documented status -> exception mapping
│   ├── mock_server.py         # offline server
│   └── fixtures/              # synthetic response documents
└── tests/
    ├── test_client.py         # unit tests
    ├── test_client_integration.py
    └── test_cli.py
```

## Assumptions and limitations

- The demo targets the **Google Search** engine only. Other engines have their
  own parameter sets and are out of scope.
- The mock server is not a simulator of Google or of SerpApi's ranking. It
  returns fixed synthetic documents and a small set of documented errors.
- The fixture result links use `example.com` on purpose. No live SerpApi
  response was recorded while the fixtures were written, and no API key was
  used at that stage; that was superseded by the live run documented under
  [Live verification](#live-verification). No key is stored in the repository.
- Live calls consume plan searches; cached identical requests are free per the
  docs, which is why `no_cache` defaults to off.
- SerpApi can change parameters and response fields. This demo pins nothing
  and should be re-checked against the official docs before production use.
- Pagination depth is limited by Google, not by this client.
- `--endpoint` is an advanced escape hatch for proxies or the local mock; it is
  hidden from `--help` to avoid suggesting alternative production endpoints.

<a id="live-verification"></a>

## Live verification / التحقق المباشر

Run on **2026-11-29** with an owner-provided key. The key exists only in the
git-ignored `.env`: it is never committed, printed, or written to any other
file by this demo.

```bash
set -a; . ./.env; set +a
python3 -m serpapi_demo "Arabic developer community Egypt" \
  --hl ar --gl eg --location "Cairo,Egypt" --pages 2 --json
```

Observed:

- 2 pages, at offsets `start=0` and `start=10`.
- `search_metadata.status` was `Success` on both pages.
- 19 organic results and 19 unique links.
- `serpapi_pagination.next` was present on both pages, so `--pages 2` stopped
  exactly where it was told to.
- The printed `request_url` contained `api_key=REDACTED`, and the JSON output
  file contained no key.
- A separate direct request with the same parameters returned HTTP `200`,
  `status=Success`, 9 organic results and 8 top-level response keys.
- The live response itself is not committed: it contains live result data and
  search IDs. The offline mock and the test suite remain the default,
  reproducible path; live calls consume plan quota, while cached identical
  requests are free per the docs.

**بالعربية:** نُفّذ الاستدعاء نفسه في 2026-11-29 بالمعاملات
`--hl ar --gl eg --location 'Cairo,Egypt'` والاستعلام
`"Arabic developer community Egypt"` عبر `--pages 2`؛ وقد أسفر عن صفحتين عند
الإزاحتين `start=0` و`start=10`، و`status=Success` في كلتيهما، و19 نتيجة عضوية
و19 رابطًا فريدًا، مع `serpapi_pagination.next` في الصفحتين. طُبع
`api_key=REDACTED` في `request_url`، ولم يحتوِ ملف المخرجات على المفتاح، ولم
يُحفظ المفتاح على القرص خارج ملف `.env` المستبعد من Git. واستدعاء مباشر إضافي
بالمعاملات نفسها أعاد HTTP `200` مع `status=Success` و9 نتائج عضوية و8 مفاتيح
في مستوى الاستجابة الأعلى. ويبقى خادم المحاكاة والاختبارات دون اتصال هو المسار
الافتراضي القابل للتكرار.

## Official documentation

- Google Search API reference — <https://serpapi.com/search-api>
- Status and error codes — <https://serpapi.com/api-status-and-error-codes>
- Pagination — <https://serpapi.com/pagination>
- Locations API — <https://serpapi.com/locations-api>
- Supported Google countries (`gl`) — <https://serpapi.com/google-countries>
- Supported Google languages (`hl`) — <https://serpapi.com/google-languages>
- Plans and quotas — <https://serpapi.com/plan>
- API key management — <https://serpapi.com/manage-api-key>

---

Provided as-is for evaluation and demonstration, without warranty. This
repository is independent of SerpApi and is not an official integration.

