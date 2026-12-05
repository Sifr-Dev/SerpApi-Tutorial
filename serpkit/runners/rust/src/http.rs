// A minimal HTTP/1.1 client for plain http. The fixture server is local and speaks
// http, so no TLS is needed and the runner stays dependency free.

use std::io::{Read, Write};
use std::net::TcpStream;
use std::time::Duration;

pub struct Response {
    pub status: u16,
    pub headers: Vec<(String, String)>,
    pub body: String,
}

impl Response {
    pub fn header(&self, name: &str) -> Option<&str> {
        let want = name.to_ascii_lowercase();
        self.headers
            .iter()
            .find(|(k, _)| k.to_ascii_lowercase() == want)
            .map(|(_, v)| v.as_str())
    }
}

struct Target {
    host: String,
    port: u16,
    path: String,
}

fn parse_url(url: &str) -> Result<Target, String> {
    let rest = url
        .strip_prefix("http://")
        .ok_or_else(|| format!("only http is supported by this runner: {}", url))?;
    let (authority, path) = match rest.find('/') {
        Some(i) => (&rest[..i], &rest[i..]),
        None => (rest, "/"),
    };
    let (host, port) = match authority.rsplit_once(':') {
        Some((h, p)) => (h.to_string(), p.parse::<u16>().map_err(|e| e.to_string())?),
        None => (authority.to_string(), 80),
    };
    Ok(Target {
        host,
        port,
        path: path.to_string(),
    })
}

pub fn request(method: &str, url: &str, body: Option<&str>) -> Result<Response, String> {
    let target = parse_url(url)?;
    let addr = format!("{}:{}", target.host, target.port);
    let mut stream = TcpStream::connect(&addr).map_err(|e| e.to_string())?;
    stream
        .set_read_timeout(Some(Duration::from_secs(10)))
        .map_err(|e| e.to_string())?;
    // The Host header must carry the port when it is not the default one: the
    // fixture server echoes the Host back in absolute links.
    let host_header = if target.port == 80 {
        target.host.clone()
    } else {
        format!("{}:{}", target.host, target.port)
    };
    let mut req = format!(
        "{} {} HTTP/1.1\r\nHost: {}\r\nAccept: application/json\r\nConnection: close\r\n",
        method, target.path, host_header
    );
    if let Some(b) = body {
        req.push_str(&format!(
            "Content-Type: application/json\r\nContent-Length: {}\r\n",
            b.as_bytes().len()
        ));
    }
    req.push_str("\r\n");
    if let Some(b) = body {
        req.push_str(b);
    }
    stream.write_all(req.as_bytes()).map_err(|e| e.to_string())?;
    stream.flush().map_err(|e| e.to_string())?;

    let mut raw: Vec<u8> = Vec::new();
    stream.read_to_end(&mut raw).map_err(|e| e.to_string())?;
    parse_response(&raw)
}

fn parse_response(raw: &[u8]) -> Result<Response, String> {
    let split = find(raw, b"\r\n\r\n").ok_or("malformed response: no header terminator")?;
    let head = String::from_utf8_lossy(&raw[..split]).to_string();
    let mut body_bytes = &raw[split + 4..];
    let mut lines = head.split("\r\n");
    let status_line = lines.next().ok_or("empty status line")?;
    let status: u16 = status_line
        .split_whitespace()
        .nth(1)
        .ok_or("status line has no code")?
        .parse()
        .map_err(|e: std::num::ParseIntError| e.to_string())?;
    let mut headers = Vec::new();
    for line in lines {
        if let Some((k, v)) = line.split_once(':') {
            headers.push((k.trim().to_string(), v.trim().to_string()));
        }
    }
    let chunked = headers.iter().any(|(k, v)| {
        k.eq_ignore_ascii_case("transfer-encoding") && v.to_ascii_lowercase().contains("chunked")
    });
    let body = if chunked {
        String::from_utf8_lossy(&dechunk(body_bytes)).to_string()
    } else {
        if let Some((_, v)) = headers
            .iter()
            .find(|(k, _)| k.eq_ignore_ascii_case("content-length"))
        {
            if let Ok(n) = v.parse::<usize>() {
                if n <= body_bytes.len() {
                    body_bytes = &body_bytes[..n];
                }
            }
        }
        String::from_utf8_lossy(body_bytes).to_string()
    };
    Ok(Response {
        status,
        headers,
        body,
    })
}

fn find(haystack: &[u8], needle: &[u8]) -> Option<usize> {
    haystack
        .windows(needle.len())
        .position(|w| w == needle)
}

fn dechunk(mut body: &[u8]) -> Vec<u8> {
    let mut out = Vec::new();
    loop {
        let line_end = match find(body, b"\r\n") {
            Some(i) => i,
            None => break,
        };
        let size_str = String::from_utf8_lossy(&body[..line_end]).to_string();
        let size_hex = size_str.split(';').next().unwrap_or("").trim().to_string();
        let size = match usize::from_str_radix(&size_hex, 16) {
            Ok(n) => n,
            Err(_) => break,
        };
        body = &body[line_end + 2..];
        if size == 0 {
            break;
        }
        if size > body.len() {
            out.extend_from_slice(body);
            break;
        }
        out.extend_from_slice(&body[..size]);
        body = if body.len() >= size + 2 {
            &body[size + 2..]
        } else {
            &[]
        };
    }
    out
}
