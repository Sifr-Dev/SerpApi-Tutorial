# serpkit

A contract suite and fixture server for a SerpApi-style search API. One small Go server serves recorded
search responses, one language neutral JSON spec describes what a client must do, and five clients in
five languages are driven through it: Go, Rust, TypeScript, Ruby and C#. A mutation gate then proves the
spec has teeth, by running six deliberately broken clients and requiring each one to fail.

No API key is needed, nothing is pushed, and every request the suite makes goes to `127.0.0.1`.

## What this is not

The fixtures are not captured traffic. There is no SerpApi key in this repository and no live call produced
them. They are written to the response shapes the public documentation describes and to the error bodies
published on https://serpapi.com/api-status-and-error-codes, and `fixtures/index.json` records the mapping
from request to file. If you want to test against real recordings, point the server's `-fixtures` flag at a
directory of your own captures; the layout is `search` pages under `google/`, error bodies under `errors/`,
archive entries under `archive/`.

## Layout

| Path | What it is |
| --- | --- |
| `server/` | the fixture server, Go standard library only |
| `fixtures/` | recorded responses: search pages, error bodies, archive entries |
| `spec/cases.json` | the contract, as data: 19 cases with request, setup and assertions |
| `runners/go`, `runners/rust`, `runners/typescript`, `runners/ruby`, `runners/csharp` | one client and one spec runner per language |
| `mutations/mutants.json` | six broken clients and the case each one must fail |
| `verify/mutation.py` | the mutation gate |
| `verify/claims.py` | every claim in this README, with the check that backs it |
| `docs/contract.md` | the contract in prose: endpoints, status mapping, the 200 with an error key |
| `docs/divergences.md` | where this contract differs from the four public clients |

## Running it

```
# 1. the server
cd server && go build -o /tmp/serpkit-fixtured . && /tmp/serpkit-fixtured -addr 127.0.0.1:8099 -fixtures ../fixtures

# 2. any runner, from the repository root
cd runners/go && go build -o /tmp/serpkit-run-go .
/tmp/serpkit-run-go -server http://127.0.0.1:8099 -spec spec/cases.json -v

# 3. the gates
python3 verify/mutation.py --runner /tmp/serpkit-run-go
python3 verify/claims.py --server http://127.0.0.1:8099
```

`verify/run_all.sh` does all of it: build, start the server, run every runner, run every mutation gate,
then run the claims gate.

The runners take the same three flags: `-server`, `-spec`, `-mutant`. They print a JSON report and exit
non zero if a case fails, which is what makes them usable from a gate.

## The five runners

| Language | Build | Dependencies | Notes |
| --- | --- | --- | --- |
| Go | `go build` | none | `net/http` and `encoding/json` |
| Rust | `cargo build --release` | none | its own JSON reader and HTTP/1.1 client, so it builds with no network |
| TypeScript | `npm install && npx tsc -p .` | dev only (`typescript`, `@types/node`) | `fetch` from Node 22 |
| Ruby | nothing | none | `net/http`, `json`, `uri` |
| C# | `dotnet build -c Release` | none | `HttpClient`, `System.Text.Json`, .NET 8 |

Each runner implements the same three things: a client with one method per endpoint, a path resolver for
the assertion syntax, and the mutation switches. That duplication is the point: five independent
implementations of one written contract disagree loudly when the contract is ambiguous.

## The mutation gate

A spec that cannot fail is worth nothing, so six clients are broken on purpose and each must be caught:

| Mutant | The bug it reproduces | Must fail |
| --- | --- | --- |
| `double-encode` | escapes query values twice, so the server sees `%20` literally | `search.arabic_query` |
| `pagination-offset` | rebuilds the query instead of following `pagination.next` | `pagination.follow_next` |
| `error-as-results` | classifies a 4xx response as success | `error.missing_key`, `error.invalid_key`, `error.rate_limited` |
| `no-retry-after` | drops the `Retry-After` header | `error.rate_limited` |
| `truncate-results` | returns five results instead of ten | `search.first_page`, `search.second_page` |
| `error-key-raises` | treats a 200 with a top level `error` key as a failure | `search.no_results` |

The last one is the interesting one: the API answers 200 with an `error` key for a search that found
nothing, and a client that raises on it is wrong. The official Ruby client documents the same rule.

## Divergences from the public clients

`docs/divergences.md` records six, with sources. The short version: the archive endpoint has two shapes in
the wild (`/searches/{id}.json` in the Python and Ruby clients, `search_archive.json?search_id=` in the
docs), expired archives are 410 rather than 404, and two requirements here are stricter than any public
client: reading `Retry-After` and following pagination links instead of rebuilding the query.

## Claims and the gate behind each one

| Claim | Gate |
| --- | --- |
| The spec has 19 cases with unique ids and relative paths | `verify/claims.py`: `check_spec` |
| No real API key appears anywhere in the repository | `check_no_real_key` |
| The fixture server is Go standard library only | `check_server_stdlib` |
| The runners carry no third party runtime dependencies | `check_runners_stdlib` |
| `go vet` is clean on the server | `check_go_vet` |
| The Rust runner builds with no warnings | `check_rust_clean` |
| The TypeScript runner compiles under strict `tsc` | `check_ts_clean` |
| The C# runner builds with no warnings | `check_csharp_clean` |
| Every runner passes every case | `check_runners_pass` |
| Every mutant is caught by every runner | `check_mutation` |
| A full run leaves the fixtures untouched | `check_fixtures_untouched` |

Run `python3 verify/claims.py` to see each row pass or fail on your machine. A claim without a passing
check is a claim this README is not allowed to make.

## Limits

- There is no live capture. The fixtures follow the documented shapes; they are not evidence of what the
  service returned on any particular day.
- The server speaks plain HTTP on loopback. There is no TLS, no auth beyond the key check, and no
  concurrency limit beyond the rate limiter.
- Only the status codes the kit exercises are modelled: 200, 400, 401, 404, 410, 429. There are no 403 or
  5xx fixtures, so a client's handling of those is untested here.
- The Rust runner carries a small regular expression matcher covering the subset the spec uses: literals,
  character classes, `.`, `\d`, `\w`, `\s`, the `*`, `+`, `?` quantifiers and `{n}` / `{n,m}` repetition. A
  pattern outside that subset would fail rather than silently pass.
- Building the TypeScript runner needs `npm install` once; running it does not need the network.

## Licence

MIT. Author: Mohamed Salahy, Salahy@tutanota.com. The C# runner targets .NET 10.

---

# سيرب كيت

حزمة عقود وخادم بيانات ثابتة لواجهة بحث على نمط SerpApi. خادم صغير مكتوب بلغة Go يقدّم ردود بحث مسجّلة،
وملف مواصفة JSON محايد عن اللغة يصف ما يجب أن يفعله العميل، وخمسة عملاء بخمس لغات: Go وRust وTypeScript
وRuby وC#. ثم بوابة تحوّل: ستة عملاء معطوبين عمداً، وكل واحد منهم يجب أن يفشل.

لا حاجة إلى مفتاح API، ولا شيء يُنشر، وكل طلب يذهب إلى 127.0.0.1 فقط.

## ما هذا ليس

البيانات الثابتة ليست حركة مسجّلة من الخدمة. لا يوجد مفتاح SerpApi في هذا المستودع، ولم يصنعها أي نداء حقيقي.
كتبتُها على شكل الردود الذي توثقه الصفحات العامة، وعلى نصوص الأخطاء المنشورة في صفحة رموز الحالة.
وإذا أردت الاختبار على تسجيلاتك، وجّه خيار ‎-fixtures‎ إلى مجلد تسجيلاتك.

## التشغيل

```
cd server && go build -o /tmp/serpkit-fixtured . && /tmp/serpkit-fixtured -addr 127.0.0.1:8099 -fixtures ../fixtures
/tmp/serpkit-run-go -server http://127.0.0.1:8099 -spec spec/cases.json -v
python3 verify/mutation.py --runner /tmp/serpkit-run-go
python3 verify/claims.py --server http://127.0.0.1:8099
```

أو شغّل ‎verify/run_all.sh‎ لتفعل كل ذلك مرة واحدة.

## الادعاءات وما يثبتها

| الادعاء | البوابة |
| --- | --- |
| المواصفة تحتوي 19 حالة بمعرّفات فريدة ومسارات نسبية | check_spec |
| لا يوجد مفتاح API حقيقي في المستودع | check_no_real_key |
| الخادم يستخدم مكتبة Go القياسية فقط | check_server_stdlib |
| لا اعتماديات خارجية في وقت التشغيل للعملاء | check_runners_stdlib |
| go vet نظيف | check_go_vet |
| عميل Rust يُبنى بلا تحذيرات | check_rust_clean |
| عميل TypeScript يُترجم بلا أخطاء تحت tsc الصارم | check_ts_clean |
| عميل C# يُبنى بلا تحذيرات | check_csharp_clean |
| كل عميل ينجح في كل حالة | check_runners_pass |
| كل عميل معطوب يُكتشف من كل عميل سليم | check_mutation |
| التشغيل الكامل لا يغيّر ملفات البيانات الثابتة | check_fixtures_untouched |

## الحدود

- لا توجد تسجيلات حقيقية، والبيانات مكتوبة على الشكل الموثّق فقط.
- الخادم يعمل على HTTP داخل الجهاز، بلا TLS.
- رموز الحالة المغطاة: 200 و400 و401 و404 و410 و429. لا توجد حالات 403 أو 5xx.
- عميل Rust يحتوي مطابق تعبيرات نمطية صغيراً يغطي ما تستخدمه المواصفة فقط.
- بناء عميل TypeScript يحتاج npm install مرة واحدة.

## الترخيص

MIT. المؤلف: Mohamed Salahy، Salahy@tutanota.com.
