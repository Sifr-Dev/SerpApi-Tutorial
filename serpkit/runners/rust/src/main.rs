// Command serpkit-runner executes the language neutral contract spec against the
// fixture server using the Rust client.

mod assert;
mod client;
mod http;
mod json;

use client::{apply_control, Client, Outcome};
use json::Json;
use std::process::ExitCode;

struct Case {
    id: String,
    kind: String,
    path: String,
    query: Vec<(String, String)>,
    attempts: usize,
    max_pages: usize,
    control: Option<Control>,
    assertions: Vec<assert::Assertion>,
}

struct Control {
    reset: bool,
    rate_limit_after: Option<i64>,
    latency_ms: Option<i64>,
}

fn control_from(j: Option<&Json>) -> Option<Control> {
    let ctl = j?.get("control")?;
    Some(Control {
        reset: matches!(ctl.get("reset"), Some(Json::Bool(true))),
        rate_limit_after: ctl.get("rate_limit_after").and_then(|v| v.as_f64()).map(|n| n as i64),
        latency_ms: ctl.get("latency_ms").and_then(|v| v.as_f64()).map(|n| n as i64),
    })
}

fn stringify_query(j: Option<&Json>) -> Vec<(String, String)> {
    let mut out = Vec::new();
    if let Some(Json::Obj(pairs)) = j {
        for (k, v) in pairs {
            let value = match v {
                Json::Str(s) => s.clone(),
                Json::Num(n) => {
                    if n.fract() == 0.0 {
                        format!("{}", *n as i64)
                    } else {
                        format!("{}", n)
                    }
                }
                Json::Bool(b) => b.to_string(),
                _ => continue,
            };
            out.push((k.clone(), value));
        }
    }
    out
}

fn parse_cases(spec: &Json) -> Vec<Case> {
    let mut cases = Vec::new();
    let list = match spec.get("cases").and_then(|c| c.as_arr()) {
        Some(l) => l,
        None => return cases,
    };
    for c in list {
        let req = c.get("request");
        let mut assertions = Vec::new();
        if let Some(list) = c
            .get("expect")
            .and_then(|e| e.get("assert"))
            .and_then(|a| a.as_arr())
        {
            for a in list {
                assertions.push(assert::Assertion::from_json(a));
            }
        }
        cases.push(Case {
            id: c.get("id").and_then(|v| v.as_str()).unwrap_or("").to_string(),
            kind: c.get("kind").and_then(|v| v.as_str()).unwrap_or("request").to_string(),
            path: req
                .and_then(|r| r.get("path"))
                .and_then(|v| v.as_str())
                .unwrap_or("")
                .to_string(),
            query: stringify_query(req.and_then(|r| r.get("query"))),
            attempts: c.get("attempts").and_then(|v| v.as_f64()).map(|n| n as usize).unwrap_or(1),
            max_pages: c.get("max_pages").and_then(|v| v.as_f64()).map(|n| n as usize).unwrap_or(1),
            control: control_from(c.get("setup")),
            assertions,
        });
    }
    cases
}

fn dispatch(c: &Client, case: &Case) -> Outcome {
    if case.path == "/search.json" {
        return c.search(&case.query);
    }
    if case.path == "/search_archive.json" {
        let id = case
            .query
            .iter()
            .find(|(k, _)| k == "search_id")
            .map(|(_, v)| v.clone())
            .unwrap_or_default();
        let rest: Vec<(String, String)> = case
            .query
            .iter()
            .filter(|(k, _)| k != "search_id")
            .cloned()
            .collect();
        return c.archive(&id, &rest);
    }
    if let Some(rest) = case.path.strip_prefix("/searches/") {
        if let Some(id) = rest.strip_suffix(".json") {
            return c.search_resource(id, &case.query);
        }
    }
    Outcome {
        http_status: 0,
        headers: Vec::new(),
        body: Json::Null,
        error_kind: "transport".into(),
        retry_after_seconds: None,
        extra: Vec::new(),
    }
}

fn follow_pagination(c: &Client, case: &Case) -> Outcome {
    let mut out = c.search(&case.query);
    let mut positions: Vec<Json> = Vec::new();
    let collect = |o: &Outcome, positions: &mut Vec<Json>| {
        if let Some(items) = o.body.get("organic_results").and_then(|v| v.as_arr()) {
            for item in items {
                positions.push(item.get("position").cloned().unwrap_or(Json::Null));
            }
        }
    };
    collect(&out, &mut positions);
    let mut pages = 1usize;
    let mut next = next_link(&out);
    while pages < case.max_pages {
        let link = match next {
            Some(l) => l,
            None => break,
        };
        out = if c.mutant == "pagination-offset" {
            c.search(&case.query)
        } else {
            c.search_page(&link)
        };
        pages += 1;
        collect(&out, &mut positions);
        next = next_link(&out);
    }
    let mut extra = Vec::new();
    extra.push(("pages".to_string(), Json::Num(pages as f64)));
    extra.push(("positions".to_string(), Json::Arr(positions)));
    Outcome {
        http_status: out.http_status,
        headers: out.headers.clone(),
        body: out.body.clone(),
        error_kind: out.error_kind.clone(),
        retry_after_seconds: out.retry_after_seconds,
        extra,
    }
}

fn next_link(o: &Outcome) -> Option<String> {
    o.body
        .get("pagination")
        .and_then(|p| p.get("next"))
        .and_then(|n| n.as_str())
        .map(|s| s.to_string())
}

fn arg(name: &str, fallback: &str) -> String {
    let args: Vec<String> = std::env::args().collect();
    let flag = format!("-{}", name);
    for (i, a) in args.iter().enumerate() {
        if a == &flag {
            if let Some(v) = args.get(i + 1) {
                return v.clone();
            }
        }
    }
    fallback.to_string()
}

fn main() -> ExitCode {
    let spec_path = arg("spec", "../../spec/cases.json");
    let server = arg("server", "http://127.0.0.1:8099");
    let mutant = arg("mutant", "");
    let only = arg("only", "");
    let verbose = std::env::args().any(|a| a == "-v");

    let raw = match std::fs::read_to_string(&spec_path) {
        Ok(s) => s,
        Err(e) => {
            eprintln!("read spec: {}", e);
            return ExitCode::from(2);
        }
    };
    let spec = match json::parse(&raw) {
        Ok(v) => v,
        Err(e) => {
            eprintln!("parse spec: {}", e);
            return ExitCode::from(2);
        }
    };
    let default_control = control_from(spec.get("setup"));
    if let Some(c) = &default_control {
        apply_control(&server, c.reset, c.rate_limit_after, c.latency_ms);
    }

    let client = Client::new(&server, &mutant);
    let mut total = 0usize;
    let mut passed = 0usize;
    let mut failures: Vec<(String, String)> = Vec::new();

    for case in parse_cases(&spec) {
        if !only.is_empty() && case.id != only {
            continue;
        }
        total += 1;
        let ctl = case.control.as_ref().or(default_control.as_ref());
        if let Some(c) = ctl {
            apply_control(&server, c.reset, c.rate_limit_after, c.latency_ms);
        }
        let outcome = if case.kind == "pagination" {
            follow_pagination(&client, &case)
        } else {
            let mut last = dispatch(&client, &case);
            for _ in 1..case.attempts.max(1) {
                last = dispatch(&client, &case);
            }
            last
        };
        let as_json = outcome.to_json();
        let mut reasons: Vec<String> = Vec::new();
        for a in &case.assertions {
            if let Some(r) = assert::check(&as_json, a) {
                reasons.push(r);
            }
        }
        if reasons.is_empty() {
            passed += 1;
            if verbose {
                println!("PASS {}", case.id);
            }
        } else {
            if verbose {
                println!("FAIL {}: {}", case.id, reasons[0]);
            }
            failures.push((case.id.clone(), reasons[0].clone()));
        }
    }

    let mut report = vec![
        ("runner".to_string(), Json::Str("rust".into())),
        ("total".to_string(), Json::Num(total as f64)),
        ("passed".to_string(), Json::Num(passed as f64)),
        ("failed".to_string(), Json::Num(failures.len() as f64)),
    ];
    if !mutant.is_empty() {
        report.push(("mutant".to_string(), Json::Str(mutant.clone())));
    }
    let failure_json: Vec<Json> = failures
        .iter()
        .map(|(id, reason)| {
            Json::Obj(vec![
                ("case".to_string(), Json::Str(id.clone())),
                ("reason".to_string(), Json::Str(reason.clone())),
            ])
        })
        .collect();
    report.push(("failures".to_string(), Json::Arr(failure_json)));
    println!("{}", Json::Obj(report).render());

    if failures.is_empty() {
        ExitCode::SUCCESS
    } else {
        ExitCode::from(1)
    }
}
