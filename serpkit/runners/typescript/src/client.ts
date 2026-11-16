// The small SDK this runner tests. One method per endpoint, errors classified
// instead of thrown raw, so the spec can assert on the outcome object.

export type ErrorKind =
  | "ok"
  | "bad_request"
  | "invalid_key"
  | "not_found"
  | "rate_limited"
  | "server_error"
  | "transport"
  | string;

export interface Outcome {
  http_status: number;
  headers: Record<string, string>;
  body: unknown;
  error_kind: ErrorKind;
  retry_after_seconds: number | null;
  extra?: Record<string, unknown>;
}

export function classify(status: number): ErrorKind {
  if (status >= 200 && status < 300) return "ok";
  switch (status) {
    case 400: return "bad_request";
    case 401: return "invalid_key";
    case 404:
    case 410: return "not_found";
    case 429: return "rate_limited";
  }
  if (status >= 500) return "server_error";
  return `unexpected_${status}`;
}

export class Client {
  constructor(
    readonly server: string,
    private readonly mutant: string = "",
  ) {}

  isMutant(name: string): boolean {
    return this.mutant === name;
  }

  private buildQuery(params: Record<string, string>, doubleEncode: boolean): string {
    const entries = Object.entries(params);
    if (doubleEncode) {
      // the broken client escapes twice, so the server decodes one layer and sees %20
      return entries
        .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(encodeURIComponent(v))}`)
        .join("&");
    }
    const q = new URLSearchParams();
    for (const [k, v] of entries) q.set(k, v);
    return q.toString();
  }

  private async get(target: string): Promise<Outcome> {
    let res: Response;
    try {
      res = await fetch(target, { redirect: "manual" });
    } catch {
      return {
        http_status: 0,
        headers: {},
        body: null,
        error_kind: "transport",
        retry_after_seconds: null,
      };
    }
    const text = await res.text();
    let body: unknown = null;
    try {
      body = JSON.parse(text);
    } catch {
      body = { _unparsed: text };
    }
    if (this.mutant === "truncate-results" && body && typeof body === "object") {
      const obj = body as Record<string, unknown>;
      const list = obj.organic_results;
      if (Array.isArray(list) && list.length > 5) obj.organic_results = list.slice(0, 5);
    }
    const headers: Record<string, string> = {};
    res.headers.forEach((value, key) => {
      headers[key.toLowerCase()] = value;
    });
    const retry = res.headers.get("retry-after");
    let errorKind = this.mutant === "error-as-results" ? "ok" : classify(res.status);
    if (this.mutant === "error-key-raises" && body && typeof body === "object" && "error" in body) {
      errorKind = "bad_request";
    }
    return {
      http_status: res.status,
      headers,
      body,
      error_kind: errorKind,
      retry_after_seconds:
        retry !== null && this.mutant !== "no-retry-after" ? Number.parseInt(retry, 10) : null,
    };
  }

  async search(query: Record<string, string>): Promise<Outcome> {
    const qs = this.buildQuery(query, this.mutant === "double-encode");
    return this.get(`${this.server}/search.json?${qs}`);
  }

  async searchPage(absUrl: string): Promise<Outcome> {
    return this.get(absUrl);
  }

  async archive(id: string, query: Record<string, string>): Promise<Outcome> {
    const qs = this.buildQuery({ ...query, search_id: id }, this.mutant === "double-encode");
    return this.get(`${this.server}/search_archive.json?${qs}`);
  }

  async searchResource(id: string, query: Record<string, string>): Promise<Outcome> {
    const qs = this.buildQuery(query, this.mutant === "double-encode");
    return this.get(`${this.server}/searches/${id}.json?${qs}`);
  }
}

export async function applyControl(
  baseUrl: string,
  ctl: { reset?: boolean; rate_limit_after?: number; latency_ms?: number },
): Promise<void> {
  try {
    await fetch(`${baseUrl}/__control`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(ctl),
    });
  } catch {
    // the server may not be up yet; the first case will report the transport error
  }
}
