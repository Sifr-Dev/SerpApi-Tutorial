// Path resolution and assertion checking, the same rules as every other runner.

export interface Assertion {
  path: string;
  eq?: unknown;
  ne?: unknown;
  exists?: boolean;
  length?: number;
  contains?: string;
  matches?: string;
}

export function resolve(root: unknown, path: string): { found: boolean; value?: unknown } {
  let p = path.startsWith("$") ? path.slice(1) : path;
  if (p.startsWith(".")) p = p.slice(1);
  if (p === "") return { found: true, value: root };
  const tokens = p.match(/[^.[\]]+/g) ?? [];
  let cur: unknown = root;
  for (const tok of tokens) {
    if (Array.isArray(cur)) {
      const idx = Number.parseInt(tok, 10);
      if (Number.isNaN(idx) || idx < 0 || idx >= cur.length) return { found: false };
      cur = cur[idx];
    } else if (cur !== null && typeof cur === "object") {
      const obj = cur as Record<string, unknown>;
      if (!(tok in obj)) return { found: false };
      cur = obj[tok];
    } else {
      return { found: false };
    }
  }
  return { found: true, value: cur };
}

function equal(a: unknown, b: unknown): boolean {
  if (a === null || b === null) return a === b;
  if (typeof a === "number" && typeof b === "number") return a === b;
  if (typeof a === "object" && typeof b === "object") {
    return JSON.stringify(a) === JSON.stringify(b);
  }
  return a === b;
}

export function checkAssertion(outcome: Record<string, unknown>, a: Assertion): string {
  const { found, value } = resolve(outcome, a.path);
  if (a.exists !== undefined) {
    if (a.exists && !found) return `${a.path}: expected the path to exist, it does not`;
    if (!a.exists && found) return `${a.path}: expected the path to be absent, it is ${JSON.stringify(value)}`;
    return "";
  }
  if (!found) return `${a.path}: path not present in the outcome`;
  if (a.eq !== undefined && !equal(value, a.eq)) {
    return `${a.path}: expected ${JSON.stringify(a.eq)}, got ${JSON.stringify(value)}`;
  }
  if (a.ne !== undefined && equal(value, a.ne)) {
    return `${a.path}: expected a value other than ${JSON.stringify(a.ne)}`;
  }
  if (a.length !== undefined) {
    const len =
      Array.isArray(value) || typeof value === "string"
        ? (value as string | unknown[]).length
        : value !== null && typeof value === "object"
          ? Object.keys(value as object).length
          : -1;
    if (len !== a.length) return `${a.path}: expected length ${a.length}, got ${len}`;
  }
  if (a.contains !== undefined) {
    if (typeof value !== "string" || !value.includes(a.contains)) {
      return `${a.path}: ${JSON.stringify(value)} does not contain ${JSON.stringify(a.contains)}`;
    }
  }
  if (a.matches !== undefined) {
    if (typeof value !== "string" || !new RegExp(a.matches).test(value)) {
      return `${a.path}: ${JSON.stringify(value)} does not match ${a.matches}`;
    }
  }
  return "";
}
