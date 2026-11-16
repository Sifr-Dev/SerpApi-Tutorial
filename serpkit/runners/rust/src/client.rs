// The Rust client under test: one method per endpoint, errors classified rather
// than returned raw, and a mutant switch that reproduces five classic client bugs.

use crate::http;
use crate::json::{self, Json};

pub struct Outcome {
    pub http_status: u16,
    pub headers: Vec<(String, String)>,
    pub body: Json,
    pub error_kind: String,
    pub retry_after_seconds: Option<f64>,
    pub extra: Vec<(String, Json)>,
}

impl Outcome {
    fn transport() -> Outcome {
        Outcome {
            http_status: 0,
            headers: Vec::new(),
            body: Json::Null,
            error_kind: "transport".into(),
            retry_after_seconds: None,
            extra: Vec::new(),
        }
    }

    pub fn to_json(&self) -> Json {
        let mut headers = Vec::new();
        for (k, v) in &self.headers {
            headers.push((k.to_ascii_lowercase(), Json::Str(v.clone())));
        }
        let mut pairs = vec![
            ("http_status".to_string(), Json::Num(self.http_status as f64)),
            ("headers".to_string(), Json::Obj(headers)),
            ("body".to_string(), self.body.clone()),
            ("error_kind".to_string(), Json::Str(self.error_kind.clone())),
            (
                "retry_after_seconds".to_string(),
                match self.retry_after_seconds {
                    Some(n) => Json::Num(n),
                    None => Json::Null,
                },
            ),
        ];
        for (k, v) in &self.extra {
            pairs.push((k.clone(), v.clone()));
        }
        Json::Obj(pairs)
    }
}

pub fn classify(status: u16) -> String {
    match status {
        200..=299 => "ok".into(),
        400 => "bad_request".into(),
        401 => "invalid_key".into(),
        404 | 410 => "not_found".into(),
        429 => "rate_limited".into(),
        500..=599 => "server_error".into(),
        other => format!("unexpected_{}", other),
    }
}

pub struct Client {
    pub base_url: String,
    pub mutant: String,
}

impl Client {
    pub fn new(base_url: &str, mutant: &str) -> Client {
        Client {
            base_url: base_url.trim_end_matches('/').to_string(),
            mutant: mutant.to_string(),
        }
    }

    pub fn search(&self, params: &[(String, String)]) -> Outcome {
        self.get(&format!("{}/search.json?{}", self.base_url, self.query(params)))
    }

    pub fn search_page(&self, abs: &str) -> Outcome {
        self.get(abs)
    }

    pub fn archive(&self, id: &str, params: &[(String, String)]) -> Outcome {
        let mut all = vec![("search_id".to_string(), id.to_string())];
        all.extend(params.iter().cloned());
        self.get(&format!("{}/search_archive.json?{}", self.base_url, self.query(&all)))
    }

    pub fn search_resource(&self, id: &str, params: &[(String, String)]) -> Outcome {
        self.get(&format!(
            "{}/searches/{}.json?{}",
            self.base_url,
            id,
            self.query(params)
        ))
    }

    fn query(&self, params: &[(String, String)]) -> String {
        let double = self.mutant == "double-encode";
        params
            .iter()
            .map(|(k, v)| {
                if double {
                    format!("{}={}", encode(k), encode(&encode(v)))
                } else {
                    format!("{}={}", encode(k), encode(v))
                }
            })
            .collect::<Vec<_>>()
            .join("&")
    }

    fn get(&self, url: &str) -> Outcome {
        let resp = match http::request("GET", url, None) {
            Ok(r) => r,
            Err(_) => return Outcome::transport(),
        };
        let mut body = json::parse(&resp.body).unwrap_or(Json::Null);
        if self.mutant == "truncate-results" {
            if let Json::Obj(pairs) = &mut body {
                for (k, v) in pairs.iter_mut() {
                    if k == "organic_results" {
                        if let Json::Arr(items) = v {
                            if items.len() > 5 {
                                items.truncate(5);
                            }
                        }
                    }
                }
            }
        }
        let mut error_kind = if self.mutant == "error-as-results" {
            "ok".to_string()
        } else {
            classify(resp.status)
        };
        if self.mutant == "error-key-raises" && body.get("error").is_some() {
            error_kind = "bad_request".to_string();
        }
        let retry_after_seconds = if self.mutant == "no-retry-after" {
            None
        } else {
            resp.header("retry-after")
                .and_then(|v| v.trim().parse::<f64>().ok())
        };
        Outcome {
            http_status: resp.status,
            headers: resp.headers,
            body,
            error_kind,
            retry_after_seconds,
            extra: Vec::new(),
        }
    }
}

pub fn encode(s: &str) -> String {
    let mut out = String::new();
    for b in s.bytes() {
        match b {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => {
                out.push(b as char)
            }
            b' ' => out.push('+'),
            other => out.push_str(&format!("%{:02X}", other)),
        }
    }
    out
}

pub fn apply_control(base_url: &str, reset: bool, rate_limit_after: Option<i64>, latency_ms: Option<i64>) {
    let mut pairs = vec![("reset".to_string(), Json::Bool(reset))];
    if let Some(n) = rate_limit_after {
        pairs.push(("rate_limit_after".to_string(), Json::Num(n as f64)));
    }
    if let Some(n) = latency_ms {
        pairs.push(("latency_ms".to_string(), Json::Num(n as f64)));
    }
    let body = Json::Obj(pairs).render();
    let _ = http::request("POST", &format!("{}/__control", base_url), Some(&body));
}
