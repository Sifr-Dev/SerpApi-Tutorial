# Validation Note

Independent SerpApi Google Search demonstration — evidence of what was checked,
how, and what was **not** verified.

- **Date:** 2026-11-29 (audit pass: 2026-11-30)
- **Environment:** Linux, Python 3.14.10, git 2.56.1
- **API key used:** owner-provided, stored only in the git-ignored `.env`, never committed or printed
- **Live API requests made:** 2 paginated demo requests (`start=0`, `start=10`) plus 1 direct verification request
- **CI:** GitHub Actions, Python 3.12 and 3.14, offline suite only
- **Official docs re-checked:** yes (URLs and findings below)

---

## 1. Documentation sources consulted

All pages were fetched on 2026-11-29. Status shown is the HTTP status observed at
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


### 3.5 Live API run (real key, 2026-11-29)

Command (the key is read from the git-ignored `.env`; it is redacted in all output):

```console
$ set -a; . ./.env; set +a
$ python3 -m serpapi_demo 'Arabic developer community Egypt' --hl ar --gl eg \
    --location 'Cairo,Egypt' --pages 2 --json > /tmp/serpapi-live.json
```

Observed result:

- `mode: live`, `request_url` contains `api_key=REDACTED` — no key in the output file.
- 2 pages, offsets `start=0` and `start=10`.
- `search_metadata.status: Success` on both pages.
- 19 organic results, 19 unique links.
- First titles included "Contact Us - Arab Developers Holding- المطورون العرب ..." and "Egyptian Developers".
- `serpapi_pagination.next` present on both pages, so `--pages 2` accurately stopped at 2.
- A separate direct request with the same parameters returned HTTP `200`, `status=Success`, 9 organic results and 8 top-level response keys.

This replaces the earlier "no live API call was made" limitation. Live calls consume plan quota; all offline tests and the mock server remain the default, reproducible path. The real response is not committed (it contains live result data and IDs); the redacted CLI JSON was used only for verification.

### 3.6 Offline proof in an isolated network namespace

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

### 3.7 Documented error path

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

### 3.8 Dry run (no request, key redacted)

```console
$ python3 -m serpapi_demo "coffee" --hl en --gl us \
    --location "Austin,Texas,United States" --start 10 --dry-run
Dry run — no HTTP request was made.
GET https://serpapi.com/search?engine=google&q=coffee&hl=en&gl=us&location=Austin%2CTexas%2CUnited+States&device=desktop&start=10&api_key=REDACTED

Parameters that would be sent:
  engine=google
  q=coffee
  hl=en
  gl=us
  location=Austin,Texas,United States
  device=desktop
  start=10
  api_key=REDACTED

API key source: placeholder (dry run)
Official parameter reference: https://serpapi.com/search-api
```

### 3.9 JSON mode

```console
$ python3 -m serpapi_demo --mock "coffee" --json --pages 1 | python3 -c \
  'import json,sys; d=json.load(sys.stdin); print("pages:", len(d["pages"]), "results:", len(d["pages"][0]["response"]["organic_results"]), "url:", d["request_url"])'
pages: 1 results: 10 url: http://127.0.0.1:46621/search?engine=google&q=coffee&device=desktop&api_key=REDACTED
```

The ephemeral port varies per run.

### 3.10 Bilingual parity

Command sets extracted from both READMEs, with translated trailing comments
removed:

```console
$ python3 - <<'PY'
import re
def cmds(p):
    s = open(p, encoding="utf-8").read()
    return {c.strip().split(" # ")[0].strip()
            for c in re.findall(r"python3 (?:-m serpapi_demo|examples/quickstart\.py)[^\n`]*", s)}
en, ar = cmds("README.md"), cmds("README.ar.md")
print("identical command set:", en == ar, "| count:", len(en))
PY
identical command set: True | count: 15
```

Both files also contain the same option table, parameter table, status table,
mock-scenario table (with the same statuses) and the same official links. Prose
is Arabic; identifiers, commands, paths and technical terms remain LTR. The
Arabic document is wrapped in an RTL container, with each fenced code block in
an explicit LTR container.

### 3.11 Secret and repository hygiene

```console
$ git check-ignore -v .env
.gitignore:2:.env	.env

$ git ls-files --error-unmatch .env
error: pathspec '.env' did not match any file(s) known to git

$ git grep -nE "([A-Fa-f0-9]{32,}|sk-[A-Za-z0-9]{20,}|api_key=[A-Za-z0-9]{16,})" \
    || echo "tracked files: no key-like strings"
tracked files: no key-like strings
```

The same scan was also run directly against the 64-character key that lives in
the local `.env`, and it matched nothing under version control.

- `.env` and `.env.*` are git-ignored; `.env.example` is the only committed
  template. The local `.env` now holds the owner-provided key used for the live
  run in §3.5, so the working tree is not key-free by design — the *history*
  is: `.env` has never been tracked.
- `api_key` is placed only in the outbound request URL; dry-run and JSON mode
  use `REDACTED`.
- Tests assert the fixtures never echo the key
  (`test_fixtures_never_echo_the_api_key`) and the CLI never prints it.

### 3.12 Clean-clone reproducibility

The committed tree was cloned to a fresh directory and exercised there:

```console
$ git clone -q . /tmp/opencode/serpapi-clean
$ cd /tmp/opencode/serpapi-clean
$ python3 -m unittest discover -s tests -t .
Ran 32 tests in 10.053s

OK
$ python3 -m serpapi_demo --mock "coffee" --hl en --gl us --pages 3 | tail -1
Done: 3 page(s), 23 organic result(s), 23 unique link(s).
```

No untracked files, environment variables or pre-existing bytecode were needed.

### 3.13 Library-level example

```console
$ python3 examples/quickstart.py
Mode: offline mock (set SERPAPI_API_KEY to run live)

start=0 status=Success
  1. Coffee — Wikipedia
     https://example.com/coffee/wikipedia
  2. How to brew coffee at home
     https://example.com/coffee/brewing-guide
  3. Coffee bean varieties explained
     https://example.com/coffee/bean-varieties

start=10 status=Success
  11. Coffee cupping: how to taste
     https://example.com/coffee/cupping
  ...
```

The script selects the live endpoint only when `SERPAPI_API_KEY` is present; it
was verified in offline mode.

### 3.14 CI workflow (Python 3.12 and 3.14)

`.github/workflows/ci.yml` runs on every push to `master`, on pull requests and
on demand. The matrix is `3.12` and `3.14` (`actions/setup-python@v5`); the
project has no third-party dependencies, so nothing is installed or pinned.

The same steps were executed locally on Python 3.14.10 before pushing:

```console
$ python3 -V
Python 3.14.10

$ python3 -m compileall -q serpapi_demo tests examples
$ echo $?
0

$ python3 -m unittest discover -s tests -t .
Ran 32 tests in 10.063s

OK

$ python3 -m serpapi_demo --mock "coffee" --hl en --gl us --pages 3 | tail -n 1
Done: 3 page(s), 23 organic result(s), 23 unique link(s).
```

Python 3.12 is not installed on the build host; that leg of the matrix is
verified by the workflow run on GitHub, not locally.

### 3.15 Arabic walkthrough recording

`examples/arabic-walkthrough.md` documents the Arabic use case, and
`examples/arabic-walkthrough.txt` is its terminal capture, produced with
`script` (text, not an image):

```console
$ script -q -e -c 'bash /tmp/opencode/arabic-walkthrough.sh' \
    /tmp/opencode/arabic-walkthrough.raw.txt
$ python3 - <<'PY'   # strip CRs and the `script` header/footer
...
PY
```

Recorded steps and results:

```console
$ python3 -m serpapi_demo "قهوة" --hl ar --gl eg --location "Cairo,Egypt" --dry-run
GET https://serpapi.com/search?engine=google&q=%D9%82%D9%87%D9%88%D8%A9&hl=ar&gl=eg&location=Cairo%2CEgypt&device=desktop&api_key=REDACTED

$ python3 -m serpapi_demo --mock "قهوة" --hl ar --gl eg --location "Cairo,Egypt" --pages 2
Page 1 · start=0 · status=Success · 10 organic result(s)
Page 2 · start=10 · status=Success · 3 organic result(s)
Done: 2 page(s), 13 organic result(s), 13 unique link(s).
[exit=0]

$ python3 -m serpapi_demo --mock "demo-error-429"
Error: Your account has run out of searches.
[exit=1]

$ python3 -m serpapi_demo --mock "قهوة" --start 15
Configuration error: start must be a multiple of 10; the documented page offsets are 0, 10, 20, ...
[exit=2]
```

The walkthrough states the mock shape (13 synthetic results) and the live shape
from §3.5 (19 organic results) separately, so the two are not confused. It also
records that the mock ignores `location` (it only keys off `hl` and `start`) and
returns the Arabic fixture set for any query, which is why the document labels
the data as synthetic.

---

## 4. Assumptions and gaps

1. **Live coverage is narrow.** When the demo was first assembled there was no
   API key in the environment, so the implementation was verified against the
   documented contract and the local mock only; that statement was true then and
   is superseded by the live run in §3.5 (one Arabic/Egypt query, 2 pages, 19
   organic results, plus one direct request). Real HTTP error paths (`429`,
   `5xx`), quota exhaustion, and other engines or locations remain unexercised
   against the live API.
2. **Fixtures are synthetic.** Titles, snippets and `example.com` links were
   written by hand using documented field names. They are not recorded SerpApi
   data and do not represent Google rankings.
3. **Mock-only messages are labelled.** Bodies for `403`, `404`, `410` and
   `500` start with `Mock server:` so no reader mistakes them for official
   SerpApi messages. The `400`, `401` and `429` bodies reuse the exact strings
   shown in the official examples.
4. **Only the `google` engine is implemented**, as scoped. `tbm`/`udm` variants
   are out of scope.
5. **`Processing` and `Queued` statuses are not exercised.** The client passes
   them through without error; only `Error` raises. The docs mention both as
   transient states of async/queued searches.
6. **Retry behaviour is a local policy**, not a documented requirement. The
   status lists and `Retry-After` handling are conventional; the choice to keep
   retries off by default is deliberate.
7. **Rate limiting and concurrency were not tested.** `ThreadingHTTPServer` is
   used only for the mock; the client is synchronous.
8. **The documentation may change.** All claims are pinned to the fetch date
   (2026-11-29); re-check before production use.

## 5. Result

All local checks passed:

- byte-compilation: exit `0`
- test suite: `32` tests, `OK`
- mock runs: English 3 pages / 23 results, Arabic 2 pages / 13 results
- offline network-namespace run: passed
- documented error demos: exit `1` with the expected messages
- dry-run redaction: verified
- bilingual command parity: `15/15`
- library example: passed offline
- clean clone: tests and mock run passed
- Arabic walkthrough: recorded with `script`, mock shape and live shape both stated
- CI workflow: local steps pass on Python 3.14; 3.12 leg covered by GitHub Actions
- license: MIT (`LICENSE`), same terms as the other Negative repositories
- secret scan: no key in tracked files or in git history (`git log -p`)
