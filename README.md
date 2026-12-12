<p align="center"><img src="assets/brand/product.svg" alt="SerpApi" width="64" height="64"></p>

# SerpApi Google Search: an independent demo

A small, runnable Python example for the SerpApi **Google Search Engine Results
API**. Standard library only. It runs offline against a bundled mock server, so
you can try the whole client path without an API key.

**Arabic version:** [README.ar.md](README.ar.md)

> **What this is not:** official SerpApi documentation, an SDK, or an
> affiliated project. The official pages stay the source of truth:
> [Google Search API](https://serpapi.com/search-api),
> [Status and Error Codes](https://serpapi.com/api-status-and-error-codes),
> [Pagination](https://serpapi.com/pagination).
> "SerpApi" and "Google" are trademarks of their respective owners.

## Quick start

```bash
git clone https://github.com/Sifr-Dev/SerpApi-Tutorial.git
cd SerpApi-Tutorial
python3 -m serpapi_demo --mock "coffee" --hl en --gl us --pages 3
```

No API key, no network access and no third-party packages are needed. The mock
server binds `127.0.0.1` on an ephemeral port, answers the request, and stops
when the command exits.

### Real output

The transcript below is the actual output of the command above, captured on
Python 3.14.10 against the bundled fixtures. The result titles and snippets are
synthetic and the links point at `example.com`.

```text
SerpApi Google Search · independent demonstration
Not an official SerpApi SDK. Official docs: https://serpapi.com/search-api
Mode: offline mock with synthetic fixtures (no network calls)

Page 1 · start=0 · status=Success · 10 organic result(s)
  1. Coffee - Wikipedia
     https://example.com/coffee/wikipedia
     Coffee is a brewed beverage prepared from roasted coffee beans, the seeds of berries from certain Coffea species.
  2. How to brew coffee at home
     https://example.com/coffee/brewing-guide
     A step-by-step guide to grind size, water temperature and brew ratio for filter coffee.
  3. Coffee bean varieties explained
     https://example.com/coffee/bean-varieties
     Arabica and robusta differ in flavour, caffeine content and the climate they grow in.
  4. Espresso vs. filter coffee
     https://example.com/coffee/espresso-vs-filter
     Both start with ground coffee; pressure, grind and contact time produce very different cups.
  5. A short history of coffee
     https://example.com/coffee/history
     From Ethiopian highlands to Ottoman coffee houses and the modern specialty movement.
  6. Coffee storage: keep it fresh
     https://example.com/coffee/storage
     Air, light, heat and moisture are the four things to keep away from roasted beans.
  7. Grind size chart
     https://example.com/coffee/grind-size
     Match the grind to the brewer: coarse for French press, medium for drip, fine for espresso.
  8. Coffee and water quality
     https://example.com/coffee/water-quality
     Mineral content changes extraction; very soft or heavily chlorinated water flattens flavour.
  9. Cold brew basics
     https://example.com/coffee/cold-brew
     Time replaces heat: steep coarse grounds in cold water for 12 to 18 hours, then filter.
  10. Decaffeination methods
     https://example.com/coffee/decaf
     Solvent, CO2 and water-process decaffeination remove caffeine before roasting.

Page 2 · start=10 · status=Success · 10 organic result(s)
  11. Coffee cupping: how to taste
     https://example.com/coffee/cupping
     Cupping is a standardised way to compare aroma, acidity, body and aftertaste.
  12. Milk and coffee pairings
     https://example.com/coffee/milk
     Steamed, textured microfoam behaves differently from cold milk in espresso drinks.
  13. Roast profiles and flavour
     https://example.com/coffee/roast-profiles
     Lighter roasts keep origin character; darker roasts add caramel and smoky notes.
  14. Single origin or blend?
     https://example.com/coffee/single-origin-blend
     Single origins highlight a place; blends aim for balance and consistency.
  15. Coffee equipment for beginners
     https://example.com/coffee/equipment
     A grinder matters more than the brewer: consistent particles make repeatable cups.
  16. Caffeine content by drink
     https://example.com/coffee/caffeine
     Espresso, drip and cold brew differ in serving size as well as concentration.
  17. Water temperature and extraction
     https://example.com/coffee/temperature
     Most filter recipes sit between 90 and 96 degrees Celsius; hotter is not always better.
  18. Recycling coffee grounds
     https://example.com/coffee/grounds-reuse
     Used grounds can be composted or used as a mild abrasive around the home.
  19. Coffee in the office
     https://example.com/coffee/office
     Batch brewing, cleaning routines and a simple grinder keep workplace coffee drinkable.
  20. Understanding acidity
     https://example.com/coffee/acidity
     Bright acidity is a flavour sensation, not the same thing as a low pH.

Page 3 · start=20 · status=Success · 3 organic result(s)
  21. Coffee glossary
     https://example.com/coffee/glossary
     Common terms from extraction and body to crema and channeling, defined briefly.
  22. Buying beans: a checklist
     https://example.com/coffee/buying-checklist
     Check the roast date, origin information and whether the bag lists a process.
  23. Troubleshooting bitter coffee
     https://example.com/coffee/bitter
     Over-extraction, water that is too hot and an uneven grind are common causes.

Done: 3 page(s), 23 organic result(s), 23 unique link(s).
```

The same code path with Arabic results:

```bash
python3 -m serpapi_demo --mock "قهوة" --hl ar --gl sa --pages 5
```

The Arabic run stops after two pages because the second fixture has no
`serpapi_pagination.next`. It reports 13 organic results and 13 unique links.
The full Arabic transcript is in [README.ar.md](README.ar.md).

Exit codes: `0` means the requested pages were retrieved, `1` means a documented
API failure, and `2` means a local configuration error.

## Contents

- [What it demonstrates](#what-it-demonstrates)
- [What it is not](#what-it-is-not)
- [Requirements](#requirements)
- [Using a real key](#using-a-real-key)
- [Configuration](#configuration)
- [Request contract](#request-contract)
- [Usage](#usage)
- [Response handling](#response-handling)
- [Pagination](#pagination)
- [Error handling](#error-handling)
- [Tests](#tests)
- [Offline mock scenarios](#offline-mock-scenarios)
- [Project layout](#project-layout)
- [Limitations](#limitations)
- [Official documentation](#official-documentation)

## What it demonstrates

- `GET https://serpapi.com/search` with `engine=google` and the required `q`.
- Localization with `hl` (language) and `gl` (country).
- A city-level `location` string, plus `device`, `google_domain` and `no_cache`.
- `start`-based pagination in documented steps of 10.
- Mapping documented HTTP failures (`400`, `401`, `403`, `404`, `410`, `429`,
  `500`, `503`) to typed Python exceptions.
- Detecting a `200 OK` response whose `search_metadata.status` is `Error`.
- Treating a `Success` response with zero organic results as empty, not failed.
- Retrying only transient statuses, with exponential backoff and `Retry-After`.
- Never printing, persisting or logging the API key.

The code stays close to the wire format so the request and the response are easy
to inspect. `serpapi_demo/client.py` holds URL building, HTTP, retries and
pagination. `serpapi_demo/errors.py` holds the documented status mapping.
`serpapi_demo/mock_server.py` is the offline fixture server.

## What it is not

- Not an official SerpApi SDK, and not endorsed by SerpApi.
- Not a scraper of Google itself. Every request goes to the documented SerpApi
  endpoint.
- Not a simulator of Google ranking. The mock returns fixed synthetic documents
  that exercise documented fields and statuses.
- Not a complete client for every SerpApi engine or parameter. It implements the
  Google Search parameters listed below and nothing outside them.
- Not a way around Google's result depth. The documentation notes that only a
  few hundred results are reachable, and this demo does not try to exceed that.
- Not a production dependency. Treat it as a reading reference and copy the
  parts you verify against the current official docs.

## Requirements

- Python **3.9 or newer**. CI runs the suite on 3.9, 3.10, 3.11, 3.12, 3.13
  and 3.14, so this range is exercised rather than merely claimed.
- No third-party packages, no build step, no virtualenv required.
- For live searches only: a SerpApi account and API key.

## Using a real key

The offline path is the default and needs no key. To send a live request, export
the key and omit `--mock`:

```bash
export SERPAPI_API_KEY="your_serpapi_api_key_here"
python3 -m serpapi_demo "coffee" --hl en --gl us
```

What the command does:

1. Reads `SERPAPI_API_KEY` at runtime, or accepts `--api-key` to override it.
2. Builds `GET https://serpapi.com/search` with `engine=google`, `q`, `hl`,
   `gl`, `device` and the key as `api_key`.
3. Sends one request per page through `urllib.request`.
4. Checks the HTTP status, then `search_metadata.status`, then prints the organic
   results.

Each uncached request consumes plan searches. SerpApi documents identical
requests as free for one hour through its cache, which is why `no_cache` is off
by default. Before spending quota, inspect the redacted URL:

```bash
python3 -m serpapi_demo "coffee" --hl en --gl us --dry-run
```

The key is read only from the environment or `--api-key`. This demo never writes
it to disk, never includes it in exception messages, and prints `api_key=REDACTED`
in dry-run and JSON output. `.env` is ignored by git, but the demo deliberately
does not load it; source it yourself if you keep a key there:

```bash
set -a; . ./.env; set +a
```

No live request is made by this README, by the test suite or by CI. A live run
recorded on 2025-01-18 is documented in [VALIDATION.md](VALIDATION.md); it is a
record, not a reproducible step.

## Configuration

| Variable | Required | Purpose |
| --- | --- | --- |
| `SERPAPI_API_KEY` | For live searches | SerpApi private key. Read at runtime; never written to disk by this demo. |

`.env.example` exists as a template. `.env` and `.env.*` are git-ignored, and
`.env.example` is the only committed template.

### Command-line options

| Option | Default | Meaning |
| --- | --- | --- |
| `query` (positional) | none | Sent as `q`; required and must be non-empty. |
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

## Request contract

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
Dry run · no HTTP request was made.
GET https://serpapi.com/search?engine=google&q=coffee&hl=en&gl=us&location=Austin%2CTexas%2CUnited+States&device=desktop&start=10&api_key=REDACTED
```

## Usage

### Localized Arabic search

```bash
python3 -m serpapi_demo "قهوة" --hl ar --gl sa --pages 2
```

`hl` changes the interface and result language, and `gl` changes the country
context. `urllib.parse` percent-encodes Arabic queries; the client never
hand-builds the query string.

A step-by-step Arabic walkthrough of `hl` versus `gl`, `location=Cairo,Egypt`,
dry-run redaction, the offline mock, the live shape, JSON output and exit codes
is in [`examples/arabic-walkthrough.md`](examples/arabic-walkthrough.md), with
the real terminal capture in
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
python3 -m serpapi_demo "coffee" --pages 3            # pages 1-3  (start=0,10,20)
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

[`examples/quickstart.py`](examples/quickstart.py) calls the library directly. It
uses the live API when `SERPAPI_API_KEY` is set and the offline mock otherwise:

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
      "title": "Coffee - Wikipedia",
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
- SerpApi also returns `serpapi_pagination.next` and `previous` URLs that preserve
  the original parameters. Following those URLs is an equally valid strategy.
  This demo rebuilds requests instead, so it can redact the key and keep the
  parameters explicit.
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
- **`200` with `status == "Success"` and no organic results** is not a
  failure. The docs state that empty results are still a successful search and
  may include `Google hasn't returned any results for this query.` The CLI
  prints that message as a note.
- **Retries are opt-in** (`--retries N`, default `0`). The client retries
  `429`, `500`, `503` and transport errors with exponential backoff (1s, 2s, 4s,
  capped at 20s) and honours a numeric `Retry-After` header. Deterministic `4xx`
  responses are never retried.
- **A `429` is ambiguous**: it can mean "slow down" or "quota exhausted".
  Retrying cannot fix an exhausted plan, so the demo keeps retries off by default
  rather than silently consuming more quota.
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
`403`/`404`/`410`/`429`/`500` bodies, `200` with `status=Error`,
empty-but-successful responses, retry counts, transient recovery, transport
failures, and the CLI's exit codes and JSON output. Everything runs offline; the
suite does not read `SERPAPI_API_KEY` and never reaches the network. The
documentation traceability table, command log and known gaps are recorded in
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

The mock returns the same fixture set regardless of `device`, `google_domain` or
`no_cache`; those parameters are recorded by the server and asserted by the
tests, but they do not change the body. Real SerpApi responses carry live result
data, `search_metadata.id`, timing fields and pagination URLs that the fixtures
do not reproduce.

## Project layout

```text
SerpApi-Tutorial/
├── README.md                  # this file
├── README.ar.md               # Arabic version
├── VALIDATION.md              # test, mock and live-run record
├── LICENSE                    # MIT
├── .env.example               # placeholder key template
├── .github/workflows/ci.yml   # Python 3.9-3.14 offline CI
├── examples/
│   ├── quickstart.py          # library-level example
│   ├── arabic-walkthrough.md  # Arabic hl/gl/location walkthrough
│   └── arabic-walkthrough.txt # terminal recording of that walkthrough
├── serpapi_demo/
│   ├── __init__.py
│   ├── __main__.py            # python3 -m serpapi_demo
│   ├── cli.py                 # argument parsing and presentation
│   ├── client.py              # URL building, HTTP, pagination, retries
│   ├── errors.py              # documented status to exception mapping
│   ├── mock_server.py         # offline server
│   └── fixtures/              # synthetic response documents
└── tests/
    ├── test_client.py         # unit tests
    ├── test_client_integration.py
    └── test_cli.py
```

## Limitations

- The demo targets the **Google Search** engine only. Other engines have their
  own parameter sets and are out of scope.
- The mock server is not a simulator of Google or of SerpApi's ranking. It
  returns fixed synthetic documents and a small set of documented errors.
- The fixture result links use `example.com` on purpose; the fixtures are
  synthetic and no key is stored in the repository.
- Live calls consume plan searches; cached identical requests are free per the
  docs, which is why `no_cache` defaults to off.
- SerpApi can change parameters and response fields. Check the official docs
  before production use.
- Pagination depth is limited by Google, not by this client.
- `--endpoint` is an advanced escape hatch for proxies or the local mock; it is
  hidden from `--help` to avoid suggesting alternative production endpoints.

## Official documentation

- Google Search API reference: <https://serpapi.com/search-api>
- Status and error codes: <https://serpapi.com/api-status-and-error-codes>
- Pagination: <https://serpapi.com/pagination>
- Locations API: <https://serpapi.com/locations-api>
- Supported Google countries (`gl`): <https://serpapi.com/google-countries>
- Supported Google languages (`hl`): <https://serpapi.com/google-languages>
- Plans and quotas: <https://serpapi.com/plan>
- API key management: <https://serpapi.com/manage-api-key>

---

<p align="center"><picture><source media="(prefers-color-scheme: light)" srcset="assets/brand/lockup-horizontal-light.svg"><img src="assets/brand/lockup-horizontal-dark.svg" alt="Sifr" width="240"></picture><br><sub><a href="https://sifr.is-a.dev/p/serpapi-tutorial/">SerpApi</a> · part of <a href="https://sifr.is-a.dev">Sifr</a> · <a href="assets/brand/README.md">Brand assets</a></sub></p>

## License

MIT. See [LICENSE](LICENSE).

Provided as-is for evaluation and demonstration, without warranty. This
repository is independent of SerpApi and is not an official integration.

