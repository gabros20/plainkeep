//! What the index needs from a record: links, tags, properties and the text for full-text search.
use pkf_codec::{Header, Value};

#[derive(Clone, Debug, Default)]
pub struct Extracted {
    /// (lowercased target basename, fragment after '#', if any)
    pub links: Vec<(String, Option<String>)>,
    pub tags: Vec<String>,
    pub props: Vec<(String, String)>,
    pub title: String,
    pub tags_text: String,
}

fn link_target(inner: &str) -> Option<(String, Option<String>)> {
    let inner = inner.split('|').next().unwrap_or("");
    let (t, frag) = match inner.split_once('#') {
        Some((t, f)) => (t, Some(f.trim().to_string())),
        None => (inner, None),
    };
    let t = t.trim();
    let base = t.rsplit('/').next().unwrap_or(t);
    let base = base.strip_suffix(".md").unwrap_or(base);
    if base.is_empty() {
        return None;
    }
    Some((base.to_lowercase(), frag))
}

fn scan_links(s: &str, out: &mut Vec<(String, Option<String>)>) {
    let b = s.as_bytes();
    let mut i = 0;
    while let Some(p) = memchr(b'[', &b[i..]) {
        let st = i + p;
        if b.get(st + 1) == Some(&b'[') {
            if let Some(e) = find2(&b[st + 2..], b']', b']') {
                let inner = &s[st + 2..st + 2 + e];
                if !inner.contains('\n') && !inner.contains('[') {
                    if let Some(l) = link_target(inner) {
                        out.push(l);
                    }
                    i = st + 2 + e + 2;
                    continue;
                }
            }
        }
        i = st + 1;
    }
}

#[inline]
fn memchr(c: u8, h: &[u8]) -> Option<usize> {
    h.iter().position(|&x| x == c)
}
fn find2(h: &[u8], a: u8, b: u8) -> Option<usize> {
    h.windows(2).position(|w| w[0] == a && w[1] == b)
}

fn tag_char(c: char) -> bool {
    c.is_alphanumeric() || c == '_' || c == '-' || c == '/'
}

fn scan_tags(line: &str, out: &mut Vec<String>) {
    let mut prev_ok = true;
    let mut it = line.char_indices().peekable();
    while let Some((i, c)) = it.next() {
        if c == '#' && prev_ok {
            let rest = &line[i + 1..];
            let n: usize = rest.chars().take_while(|&x| tag_char(x)).map(|x| x.len_utf8()).sum();
            if n > 0 && rest.chars().next().map_or(false, |x| x.is_alphabetic()) {
                out.push(rest[..n].to_lowercase());
            }
        }
        prev_ok = c.is_whitespace() || matches!(c, '(' | '[' | ',');
    }
}

fn text_of(v: &Value) -> Vec<String> {
    match v {
        Value::Null => vec![],
        Value::Bool(b) => vec![b.to_string()],
        Value::Num(n) => vec![n.clone()],
        Value::Str(s) => vec![s.clone()],
        Value::List(l) => l.iter().flat_map(text_of).collect(),
    }
}

pub fn extract(h: &Header, body: &str) -> Extracted {
    let mut ex = Extracted::default();
    ex.title = h.get_str("title").unwrap_or("").to_string();
    for (k, v) in &h.0 {
        for t in text_of(v) {
            if k == "tags" {
                ex.tags.push(t.trim_start_matches('#').to_lowercase());
            }
            if t.contains("[[") {
                scan_links(&t, &mut ex.links);
            }
            ex.props.push((k.clone(), t));
        }
    }
    let mut fence = false;
    for line in body.lines() {
        let t = line.trim_start();
        if t.starts_with("```") || t.starts_with("~~~") {
            fence = !fence;
            continue;
        }
        if fence {
            continue;
        }
        if line.contains("[[") {
            scan_links(line, &mut ex.links);
        }
        if line.contains('#') {
            scan_tags(line, &mut ex.tags);
        }
    }
    ex.tags.sort();
    ex.tags.dedup();
    ex.tags_text = ex.tags.join(" ");
    ex
}
