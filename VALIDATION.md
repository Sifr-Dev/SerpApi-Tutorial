# Test and live run notes

Notes from running the demo, the offline suite and one live search. Results are
copied from the commands below.

## Supported versions

Both READMEs claim Python 3.9 or newer. The package uses no syntax or
standard-library feature newer than 3.9, and CI runs the suite on 3.9, 3.10,
3.11, 3.12, 3.13 and 3.14. The same commands were run locally on every version
before that matrix was written (`uv` only supplies the older interpreters; the
project itself still needs nothing beyond the standard library):

```console
$ for v in 3.9 3.10 3.11 3.12 3.13 3.14; do
    py=$(uv python find "$v")
    printf '%s: ' "$v"
    "$py" -m unittest discover -s tests -t . 2>&1 | tail -n 1 | tr -d '\n'
    printf ' / '
    "$py" -m serpapi_demo --mock "coffee" --hl en --gl us --pages 3 | tail -n 1
  done
3.9: OK / Done: 3 page(s), 23 organic result(s), 23 unique link(s).
3.10: OK / Done: 3 page(s), 23 organic result(s), 23 unique link(s).
3.11: OK / Done: 3 page(s), 23 organic result(s), 23 unique link(s).
3.12: OK / Done: 3 page(s), 23 organic result(s), 23 unique link(s).
3.13: OK / Done: 3 page(s), 23 organic result(s), 23 unique link(s).
3.14: OK / Done: 3 page(s), 23 organic result(s), 23 unique link(s).
```

Each interpreter ran 32 tests with `OK`. `python3 -m compileall -q serpapi_demo
tests examples` also passed on all six. The transcripts below were captured on
Python 3.14.10.

## Test suite

```console
$ python3 -m compileall -q serpapi_demo tests
$ python3 -m unittest discover -s tests -t . -v
Ran 32 tests in 10.056s

OK
```

The suite covers URL building and percent-encoding, start/device/key validation,
redaction, pagination offsets and stop conditions, Arabic results, documented
`400`/`401`/`403`/`404`/`410`/`429`/`500` bodies, `200` with `status=Error`,
empty-but-successful results, retry counts, transient recovery, transport retry
and failure, CLI exit codes, CLI JSON output and key redaction. The runtime is
dominated by local mock server shutdown polling, not by network access.

## Mock runs

```console
$ python3 -m serpapi_demo --mock "coffee" --hl en --gl us --pages 3
Done: 3 page(s), 23 organic result(s), 23 unique link(s).

$ python3 -m serpapi_demo --mock "قهوة" --hl ar --gl sa --pages 5
Done: 2 page(s), 13 organic result(s), 13 unique link(s).
```

The English run walks offsets `start=0`, `start=10`, `start=20`. The third page
has no `serpapi_pagination.next`, so a request for more pages stops there. The
Arabic run prints Arabic titles and snippets, and sends `hl=ar` and `gl=sa`.

The mock path also runs with no external network interface:

```console
$ unshare -rn sh -c 'ip link set lo up; python3 -m serpapi_demo --mock "coffee" --pages 2'
Done: 2 page(s), 20 organic result(s), 20 unique link(s).
$ echo $?
0
```

## Live run (recorded 2025-01-06)

```console
$ set -a; . ./.env; set +a
$ python3 -m serpapi_demo 'Arabic developer community Egypt' --hl ar --gl eg \
    --location 'Cairo,Egypt' --pages 2 --json > /tmp/serpapi-live.json
```

- `mode: live`; `request_url` contains `api_key=REDACTED` and the output file
  contains no key.
- 2 pages at offsets `start=0` and `start=10`.
- `search_metadata.status: Success` on both pages.
- 19 organic results, 19 unique links.
- First titles included "Contact Us - Arab Developers Holding- المطورون العرب
  ..." and "Egyptian Developers".
- `serpapi_pagination.next` was present on both pages, so `--pages 2` stopped
  at two.
- A separate direct request with the same parameters returned HTTP `200`,
  `status=Success`, 9 organic results and 8 top-level response keys.

The live response is not committed. It contains live result data and search IDs.
The mock and the test suite remain the default path; live calls consume plan
quota, while cached identical requests are free per the docs.

## Error paths

```console
$ python3 -m serpapi_demo --mock "demo-error-429"
Error: Your account has run out of searches.
HTTP status: 429
$ echo $?
1
```

`demo-error-403` prints the documented forbidden message and exits `1` as well.

## Dry run and JSON

```console
$ python3 -m serpapi_demo "coffee" --hl en --gl us \
    --location "Austin,Texas,United States" --start 10 --dry-run
Dry run · no HTTP request was made.
GET https://serpapi.com/search?engine=google&q=coffee&hl=en&gl=us&location=Austin%2CTexas%2CUnited+States&device=desktop&start=10&api_key=REDACTED
```

```console
$ python3 -m serpapi_demo --mock "coffee" --json --pages 1 | python3 -c \
  'import json,sys; d=json.load(sys.stdin); print("pages:", len(d["pages"]), "results:", len(d["pages"][0]["response"]["organic_results"]))'
pages: 1 results: 10
```

The ephemeral mock port varies per run.

## Secrets

```console
$ git check-ignore -v .env
.gitignore:2:.env	.env

$ git ls-files --error-unmatch .env
error: pathspec '.env' did not match any file(s) known to git

$ git grep -nE "([A-Fa-f0-9]{32,}|sk-[A-Za-z0-9]{20,}|api_key=[A-Za-z0-9]{16,})" \
    || echo "tracked files: no key-like strings"
tracked files: no key-like strings
```

`.env` and `.env.*` are git-ignored; `.env.example` is the only committed
template. The API key goes only in the outbound request URL; dry-run and JSON
mode use `REDACTED`. Tests assert the fixtures never echo the key.

## Clean clone

```console
$ git clone -q . /tmp/serpapi-clean
$ cd /tmp/serpapi-clean
$ python3 -m unittest discover -s tests -t .
Ran 32 tests in 10.053s

OK
$ python3 -m serpapi_demo --mock "coffee" --hl en --gl us --pages 3 | tail -1
Done: 3 page(s), 23 organic result(s), 23 unique link(s).
```

No untracked files, environment variables or pre-existing bytecode were needed.

