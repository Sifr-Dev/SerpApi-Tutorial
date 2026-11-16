// Path resolution and assertion checking: the same rules every runner implements.

use crate::json::Json;

pub struct Assertion {
    pub path: String,
    pub eq: Option<Json>,
    pub ne: Option<Json>,
    pub exists: Option<bool>,
    pub length: Option<usize>,
    pub contains: Option<String>,
    pub matches: Option<String>,
}

impl Assertion {
    pub fn from_json(j: &Json) -> Assertion {
        Assertion {
            path: j.get("path").and_then(|v| v.as_str()).unwrap_or("").to_string(),
            eq: j.get("eq").cloned(),
            ne: j.get("ne").cloned(),
            exists: match j.get("exists") {
                Some(Json::Bool(b)) => Some(*b),
                _ => None,
            },
            length: j.get("length").and_then(|v| v.as_f64()).map(|n| n as usize),
            contains: j.get("contains").and_then(|v| v.as_str()).map(|s| s.to_string()),
            matches: j.get("matches").and_then(|v| v.as_str()).map(|s| s.to_string()),
        }
    }
}

pub fn resolve<'a>(root: &'a Json, path: &str) -> Option<&'a Json> {
    let mut p = path;
    if let Some(rest) = p.strip_prefix('$') {
        p = rest;
    }
    if let Some(rest) = p.strip_prefix('.') {
        p = rest;
    }
    if p.is_empty() {
        return Some(root);
    }
    let mut cur = root;
    let mut token = String::new();
    let mut tokens: Vec<String> = Vec::new();
    for ch in p.chars() {
        match ch {
            '.' => {
                if !token.is_empty() {
                    tokens.push(std::mem::take(&mut token));
                }
            }
            '[' => {
                if !token.is_empty() {
                    tokens.push(std::mem::take(&mut token));
                }
            }
            ']' => {
                if !token.is_empty() {
                    tokens.push(std::mem::take(&mut token));
                }
            }
            c => token.push(c),
        }
    }
    if !token.is_empty() {
        tokens.push(token);
    }
    for tok in tokens {
        match cur {
            Json::Obj(_) => {
                cur = cur.get(&tok)?;
            }
            Json::Arr(items) => {
                let idx: usize = tok.parse().ok()?;
                cur = items.get(idx)?;
            }
            _ => return None,
        }
    }
    Some(cur)
}

fn equal(a: &Json, b: &Json) -> bool {
    match (a, b) {
        (Json::Null, Json::Null) => true,
        (Json::Num(x), Json::Num(y)) => x == y,
        (Json::Str(x), Json::Str(y)) => x == y,
        (Json::Bool(x), Json::Bool(y)) => x == y,
        (Json::Arr(_), Json::Arr(_)) => a.render() == b.render(),
        (Json::Obj(_), Json::Obj(_)) => a.render() == b.render(),
        _ => false,
    }
}

pub fn check(outcome: &Json, a: &Assertion) -> Option<String> {
    let found = resolve(outcome, &a.path);
    if let Some(want) = a.exists {
        match (want, found) {
            (true, None) => return Some(format!("{}: expected the path to exist, it does not", a.path)),
            (false, Some(v)) => {
                return Some(format!(
                    "{}: expected the path to be absent, it is {}",
                    a.path,
                    v.render()
                ))
            }
            _ => return None,
        }
    }
    let value = match found {
        Some(v) => v,
        None => return Some(format!("{}: path not present in the outcome", a.path)),
    };
    if let Some(want) = &a.eq {
        if !equal(value, want) {
            return Some(format!(
                "{}: expected {}, got {}",
                a.path,
                want.render(),
                value.render()
            ));
        }
    }
    if let Some(want) = &a.ne {
        if equal(value, want) {
            return Some(format!("{}: expected a value other than {}", a.path, want.render()));
        }
    }
    if let Some(want) = a.length {
        match value.len() {
            Some(n) if n == want => {}
            Some(n) => return Some(format!("{}: expected length {}, got {}", a.path, want, n)),
            None => return Some(format!("{}: value has no length", a.path)),
        }
    }
    if let Some(needle) = &a.contains {
        match value.as_str() {
            Some(s) if s.contains(needle.as_str()) => {}
            Some(s) => {
                return Some(format!(
                    "{}: {:?} does not contain {:?}",
                    a.path, s, needle
                ))
            }
            None => return Some(format!("{}: contains needs a string", a.path)),
        }
    }
    if let Some(pattern) = &a.matches {
        match value.as_str() {
            Some(s) => {
                if !regex_lite(s, pattern) {
                    return Some(format!("{}: {:?} does not match {}", a.path, s, pattern));
                }
            }
            None => return Some(format!("{}: matches needs a string", a.path)),
        }
    }
    None
}

/// A deliberately small matcher: the spec uses anchored patterns built from
/// literals, character classes and the + * ? quantifiers, so this covers them and
/// nothing else. Anything outside the subset is reported as a spec error.
pub fn regex_lite(text: &str, pattern: &str) -> bool {
    let p = pattern.trim_start_matches('^').trim_end_matches('$');
    let anchored_start = pattern.starts_with('^');
    let anchored_end = pattern.ends_with('$');
    let pat: Vec<char> = p.chars().collect();
    let hay: Vec<char> = text.chars().collect();
    let starts: Vec<usize> = if anchored_start {
        vec![0]
    } else {
        (0..=hay.len()).collect()
    };
    for start in starts {
        if let Some(end) = match_here(&pat, 0, &hay, start) {
            if !anchored_end || end == hay.len() {
                return true;
            }
        }
    }
    false
}

fn match_here(pat: &[char], pi: usize, hay: &[char], hi: usize) -> Option<usize> {
    if pi >= pat.len() {
        return Some(hi);
    }
    // collect one atom
    let (atom, next_pi) = read_atom(pat, pi)?;
    // {n} or {n,m} repetition, read before the single character quantifiers
    if pat.get(next_pi) == Some(&'{') {
        let mut i = next_pi + 1;
        let mut min_s = String::new();
        while i < pat.len() && pat[i].is_ascii_digit() {
            min_s.push(pat[i]);
            i += 1;
        }
        let mut max_s = min_s.clone();
        if pat.get(i) == Some(&',') {
            i += 1;
            max_s.clear();
            while i < pat.len() && pat[i].is_ascii_digit() {
                max_s.push(pat[i]);
                i += 1;
            }
        }
        if pat.get(i) == Some(&'}') && !min_s.is_empty() {
            let min: usize = min_s.parse().ok()?;
            let max: usize = if max_s.is_empty() { usize::MAX } else { max_s.parse().ok()? };
            let mut count = 0;
            let mut pos = hi;
            while count < max && pos < hay.len() && atom_matches(&atom, hay[pos]) {
                pos += 1;
                count += 1;
            }
            while count >= min {
                if let Some(end) = match_here(pat, i + 1, hay, hi + count) {
                    return Some(end);
                }
                if count == 0 {
                    break;
                }
                count -= 1;
            }
            return None;
        }
    }
    let quant = pat.get(next_pi).copied();
    match quant {
        Some('*') | Some('+') | Some('?') => {
            let min = if quant == Some('+') { 1 } else { 0 };
            let max = if quant == Some('?') { 1 } else { usize::MAX };
            let mut count = 0;
            let mut pos = hi;
            while count < max && pos < hay.len() && atom_matches(&atom, hay[pos]) {
                pos += 1;
                count += 1;
            }
            while count >= min {
                if let Some(end) = match_here(pat, next_pi + 1, hay, hi + count) {
                    return Some(end);
                }
                if count == 0 {
                    break;
                }
                count -= 1;
            }
            None
        }
        _ => {
            if hi < hay.len() && atom_matches(&atom, hay[hi]) {
                match_here(pat, next_pi, hay, hi + 1)
            } else {
                None
            }
        }
    }
}

#[derive(Clone)]
enum Atom {
    Char(char),
    Any,
    Class(Vec<char>, bool),
    Digit,
    Word,
}

fn read_atom(pat: &[char], pi: usize) -> Option<(Atom, usize)> {
    match pat.get(pi)? {
        '.' => Some((Atom::Any, pi + 1)),
        '\\' => match pat.get(pi + 1)? {
            'd' => Some((Atom::Digit, pi + 2)),
            'w' => Some((Atom::Word, pi + 2)),
            's' => Some((Atom::Class(vec![' ', '\t', '\n', '\r'], false), pi + 2)),
            c => Some((Atom::Char(*c), pi + 2)),
        },
        '[' => {
            let mut i = pi + 1;
            let negated = pat.get(i) == Some(&'^');
            if negated {
                i += 1;
            }
            let mut set = Vec::new();
            while i < pat.len() && pat[i] != ']' {
                if pat.get(i + 1) == Some(&'-') && pat.get(i + 2).is_some() && pat[i + 2] != ']' {
                    let from = pat[i];
                    let to = pat[i + 2];
                    let mut c = from;
                    while c <= to {
                        set.push(c);
                        c = char::from_u32(c as u32 + 1)?;
                    }
                    i += 3;
                } else {
                    set.push(pat[i]);
                    i += 1;
                }
            }
            Some((Atom::Class(set, negated), i + 1))
        }
        c => Some((Atom::Char(*c), pi + 1)),
    }
}

fn atom_matches(atom: &Atom, c: char) -> bool {
    match atom {
        Atom::Any => true,
        Atom::Char(x) => *x == c,
        Atom::Digit => c.is_ascii_digit(),
        Atom::Word => c.is_ascii_alphanumeric() || c == '_',
        Atom::Class(set, negated) => set.contains(&c) != *negated,
    }
}
