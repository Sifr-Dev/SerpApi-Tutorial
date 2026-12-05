// Command run executes the language neutral contract spec against the fixture
// server using the TypeScript client.
import * as fs from "fs";
import * as path from "path";
import { Client, Outcome, applyControl } from "./client";
import { Assertion, checkAssertion } from "./assert";

interface Case {
  id: string;
  title: string;
  kind?: string;
  request: { method: string; path: string; query: Record<string, string | number> };
  setup?: { control?: { reset?: boolean; rate_limit_after?: number; latency_ms?: number } };
  attempts?: number;
  max_pages?: number;
  expect: { assert: Assertion[] };
}

interface Spec {
  name: string;
  setup?: { control?: { reset?: boolean; rate_limit_after?: number; latency_ms?: number } };
  cases: Case[];
}

function arg(name: string, fallback: string): string {
  const i = process.argv.indexOf(`-${name}`);
  if (i === -1) return fallback;
  return process.argv[i + 1] ?? fallback;
}

function stringQuery(q: Record<string, string | number>): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(q)) out[k] = String(v);
  return out;
}

async function dispatch(c: Client, req: Case["request"]): Promise<Outcome> {
  const q = stringQuery(req.query);
  if (req.path === "/search.json") return c.search(q);
  if (req.path === "/search_archive.json") {
    const id = q["search_id"] ?? "";
    delete q["search_id"];
    return c.archive(id, q);
  }
  const m = req.path.match(/^\/searches\/(.+)\.json$/);
  if (m) return c.searchResource(m[1], q);
  return { http_status: 0, headers: {}, body: null, error_kind: "transport", retry_after_seconds: null };
}

function outcomeMap(o: Outcome): Record<string, unknown> {
  return { ...o, ...(o.extra ?? {}) };
}

async function followPagination(c: Client, cs: Case): Promise<Outcome> {
  let out = await c.search(stringQuery(cs.request.query));
  const positions: number[] = [];
  const collect = (o: Outcome): void => {
    const body = o.body as { organic_results?: { position?: number }[] } | null;
    for (const item of body?.organic_results ?? []) positions.push(item.position ?? -1);
  };
  const nextOf = (o: Outcome): string | null => {
    const body = o.body as { pagination?: { next?: string | null } } | null;
    return body?.pagination?.next ?? null;
  };
  collect(out);
  let pages = 1;
  let next = nextOf(out);
  const max = cs.max_pages ?? 1;
  while (pages < max && next) {
    out = c.isMutant("pagination-offset") ? await c.search(stringQuery(cs.request.query)) : await c.searchPage(next);
    pages += 1;
    collect(out);
    next = nextOf(out);
  }
  return { ...out, extra: { pages, positions } };
}

async function runCase(c: Client, cs: Case, defaults?: Case["setup"]): Promise<string[]> {
  const ctl = cs.setup?.control ?? defaults?.control;
  if (ctl) await applyControl(c.server, ctl);
  let out: Outcome;
  if (cs.kind === "pagination") {
    out = await followPagination(c, cs);
  } else {
    const attempts = Math.max(1, cs.attempts ?? 1);
    out = await dispatch(c, cs.request);
    for (let i = 1; i < attempts; i += 1) out = await dispatch(c, cs.request);
  }
  const m = outcomeMap(out);
  const reasons: string[] = [];
  for (const a of cs.expect.assert) {
    const r = checkAssertion(m, a);
    if (r) reasons.push(r);
  }
  return reasons;
}

async function main(): Promise<void> {
  const specPath = arg("spec", path.join(__dirname, "..", "..", "..", "spec", "cases.json"));
  const server = arg("server", "http://127.0.0.1:8099");
  const mutant = arg("mutant", "");
  const only = arg("only", "");
  const verbose = process.argv.includes("-v");

  const spec = JSON.parse(fs.readFileSync(specPath, "utf8")) as Spec;
  if (spec.setup?.control) await applyControl(server, spec.setup.control);
  const client = new Client(server, mutant);
  const failures: { case: string; reason: string }[] = [];
  let total = 0;
  let passed = 0;
  for (const cs of spec.cases) {
    if (only && cs.id !== only) continue;
    total += 1;
    const reasons = await runCase(client, cs, spec.setup);
    if (reasons.length === 0) {
      passed += 1;
      if (verbose) process.stdout.write(`PASS ${cs.id}\n`);
    } else {
      failures.push({ case: cs.id, reason: reasons[0] });
      if (verbose) process.stdout.write(`FAIL ${cs.id}: ${reasons[0]}\n`);
    }
  }
  process.stdout.write(
    JSON.stringify({ runner: "typescript", mutant: mutant || undefined, total, passed, failed: failures.length, failures }, null, 2) + "\n",
  );
  process.exit(failures.length > 0 ? 1 : 0);
}

void main();
