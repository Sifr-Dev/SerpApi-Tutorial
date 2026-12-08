# Divergences from the public clients

I read the four official clients and the published error code page on 2026-02-09, then compared what they
do with what this contract requires. Sources:

- https://github.com/serpapi/serpapi-golang, `serpapi.go`
- https://github.com/serpapi/serpapi-python, `serpapi/core.py`
- https://github.com/serpapi/serpapi-javascript, `src/serpapi.ts` and `src/errors.ts`
- https://github.com/serpapi/serpapi-ruby, `lib/serpapi/client.rb`
- https://serpapi.com/api-status-and-error-codes

## 1. The archive endpoint has two shapes

The published error page and the public docs describe `search_archive.json?search_id=...`. The Python
client (`search_archive` in `core.py`) and the Ruby client (`client.rb`, `search_archive`) both call
`GET /searches/{search_id}.json` instead. Both are legitimate; the fixture server serves both and two spec
cases check that they return the same entry, so a client built on either reading works.

## 2. A 200 with an error key is not a failure

The Ruby client spells the rule out in `client.rb`: "Only the HTTP status decides whether a request
failed. A top level `error` key alone does not: SerpApi returns HTTP 200 with an `error` message for
searches with empty results, and failed searches come with a non-200 status." The Go client behaves the
same way, failing only on a non 2xx status (`checkStatus` in `serpapi.go`).

The contract keeps that rule and makes it testable: `search.no_results` expects 200, `error_kind` `ok`, a
top level `error` key and no `organic_results`. The mutant `error-key-raises` is a client that gets this
wrong, and the suite must catch it.

## 3. Expired archives are 410, not 404

The published page lists 410 Gone as "the search expired and has been deleted from the archive". The
contract distinguishes the two: an id that never existed is 404, an expired one is 410, and both classify
as `not_found` for a client. None of the four clients distinguishes them, which is fine for a client and
wrong for a contract test.

## 4. Retry-After is not read by any of the four clients

`grep -n "Retry-After"` finds nothing in `serpapi.go`, `core.py`, `client.rb` or `serpapi.ts`. This
contract requires a client to expose the header as `retry_after_seconds`, because a client that ignores it
turns a 429 into a retry storm. This is a requirement this kit adds. It is not a claim about the service.

## 5. Pagination is the caller's job in every public client

The SDKs return the decoded body and stop. The JavaScript examples follow `pagination.next` by hand. The
contract makes following the link a tested behaviour (`pagination.follow_next`) and ships a mutant that
rebuilds the query instead of following the link, because rebuilding drops parameters a caller did not
know about.

## 6. Local key validation versus a server answer

The JavaScript client raises `MissingApiKeyError` before it sends anything (`src/errors.ts`). That is good
client design and it means such a client never observes the 401. The contract's `error.missing_key` case
expects the 401 answer, so a client that validates locally must be adapted before it can pass. This kit
tests the wire behaviour, not the local guard.

## What this means for the kit

Two requirements are stricter than the public clients (Retry-After, following pagination links) and one is
finer grained (410 versus 404). They are marked here so that nobody reads the passing suite as "matches
the SDKs exactly". Everything else, the status mapping, the error bodies and the 200 with an error key,
follows the published behaviour.

