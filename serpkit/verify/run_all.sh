#!/bin/sh
# Build everything, start the fixture server, run every runner and every mutant, stop the server.
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
PORT=${PORT:-8099}
SERVER_URL="http://127.0.0.1:$PORT"
cd "$ROOT"

echo "== building"
(cd server && go build -o /tmp/serpkit-fixtured .)
(cd runners/go && go build -o /tmp/serpkit-run-go .)
(cd runners/rust && cargo build --release)
(cd runners/typescript && npm install --no-audit --no-fund --silent && npx tsc -p .)

echo "== starting the fixture server on $SERVER_URL"
/tmp/serpkit-fixtured -addr "127.0.0.1:$PORT" -fixtures "$ROOT/fixtures" &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null || true' EXIT INT TERM
sleep 1

echo "== runners"
for cmd in "/tmp/serpkit-run-go" "runners/rust/target/release/serpkit-runner" "node runners/typescript/dist/main.js"; do
  printf '%-45s' "$cmd"
  $cmd -server "$SERVER_URL" -spec spec/cases.json | tail -4 | tr -d '\n'
  echo
done

if [ -x "ruby" ]; then
  printf '%-45s' "ruby"
  "ruby" runners/ruby/runner.rb -server "$SERVER_URL" -spec spec/cases.json | tail -4 | tr -d '\n'
  echo
fi

if [ -x "dotnet" ]; then
  (cd runners/csharp && "dotnet" build -c Release >/dev/null)
  printf '%-45s' "csharp"
  "dotnet" runners/csharp/bin/Release/net10.0/serpkit-runner.dll -server "$SERVER_URL" -spec spec/cases.json | tail -4 | tr -d '\n'
  echo
fi

echo "== mutation gates"
python3 verify/mutation.py --runner "/tmp/serpkit-run-go" --server "$SERVER_URL" | tail -1
python3 verify/mutation.py --runner "runners/rust/target/release/serpkit-runner" --server "$SERVER_URL" | tail -1
python3 verify/mutation.py --runner "node runners/typescript/dist/main.js" --server "$SERVER_URL" | tail -1
if [ -x "ruby" ]; then
  python3 verify/mutation.py --runner "ruby runners/ruby/runner.rb" --server "$SERVER_URL" | tail -1
fi
if [ -x "dotnet" ]; then
  python3 verify/mutation.py --runner "dotnet runners/csharp/bin/Release/net10.0/serpkit-runner.dll" --server "$SERVER_URL" | tail -1
fi

echo "== claims"
python3 verify/claims.py --server "$SERVER_URL"
