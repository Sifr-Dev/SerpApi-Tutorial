# The contract

This is the behaviour the fixture server implements and the spec in `spec/cases.json` checks. It is a
subset of a SerpApi-style search API: the parts a client library has to get right before anything else
matters.

## Endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /search.json` | run a search: `engine`, `q`, optional `start`, `api_key` |
| `GET /search_archive.json?search_id=...` | fetch a search that was run earlier |
| `GET /searches/{id}.json` | the same archive entry at the address a search reports in `search_metadata.json_endpoint` |
| `GET /healthz` | liveness, no key needed |
| `POST /__control` | test only: reset counters, set a rate limit, set a latency |

## Parameters

`api_key` is required on every search and archive call. `engine` defaults to `google`; `google` and
`google_light` are accepted and anything else is a bad request that names the engine. `q` is required and
may be any UTF-8 text, including Arabic. `start` is a non negative multiple of ten.

## Status codes and error kinds

The status mapping follows the published error codes page (https://serpapi.com/api-status-and-error-codes).

| Status | When | `error_kind` |
| --- | --- | --- |
| 200 | the search ran, with results or with none | `ok` |
| 400 | a required parameter is missing or malformed | `bad_request` |
| 401 | no key, or a key the server does not accept | `invalid_key` |
| 404 | an archive id that never existed | `not_found` |
| 410 | an archive id whose search has expired | `not_found` |
| 429 | the key is over its limit | `rate_limited` |
| 5xx | the server failed | `server_error` |
| none | no HTTP response at all | `transport` |

Every error body is `{"error": "..."}`, and the message is part of the contract: the invalid key message,
the out of searches message and the expired archive message are the ones the service publishes.

## The 200 with an error key case

A search that ran but found nothing answers **HTTP 200** with a top level `error` key and no
`organic_results`. That is not a failure, and a client that raises on any `error` key is wrong. The
official Ruby client says the same thing in `lib/serpapi/client.rb`: "Only the HTTP status decides whether
a request failed. A top level `error` key alone does not."

## Pagination

A result page carries `pagination.next`, `pagination.previous` and `pagination.other_pages`. The links are
absolute and carry every parameter, including `api_key`, so a client follows them verbatim instead of
rebuilding the query. Following `next` until it is null is how a client collects more than one page, and
positions continue across pages (page two starts at 11).

## Rate limiting

When a key is over its limit the answer is 429 with a `Retry-After` header in seconds. The header is part
of the contract: a client that ignores it will hammer the service. None of the four public clients reads
it, so this is a requirement this kit adds rather than one it copies. See `divergences.md`.

## The outcome object

Every runner reduces a call to one object, so the spec can assert on it whatever language drove the
request:

```json
{
  "http_status": 200,
  "headers": {"content-type": "application/json; charset=utf-8"},
  "body": {"...": "..."},
  "error_kind": "ok",
  "retry_after_seconds": null
}
```

Assertions address it with a dotted path: `$.body.organic_results[0].position`. Operators: `eq`, `ne`,
`exists`, `length`, `contains`, `matches` (regular expression).
