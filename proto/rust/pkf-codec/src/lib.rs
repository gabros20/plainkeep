//! PKF 0.3 core codec: an exact port of `proto/kernel/codec.py`.
//!
//! Everything is a pure function of the bytes. Numbers are exact decimals kept as canonical text,
//! never floats. Where Python's behaviour depends on its `str`/`re` semantics (Unicode whitespace for
//! `strip` and `\s`, Unicode `\d`, Unicode case folding under `re.I`), this port reproduces those
//! rules explicitly instead of using Rust's near-equivalents.

use sha2::{Digest, Sha256};
use std::fmt;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Value {
    Null,
    Bool(bool),
    /// Canonical decimal text (see [`canon_number`]).
    Num(String),
    Str(String),
    /// A list of scalars (never nested, never null when parsed).
    List(Vec<Value>),
}

/// Ordered header (insertion order of the source; canonical order is applied when writing).
#[derive(Clone, Debug, PartialEq, Eq, Default)]
pub struct Header(pub Vec<(String, Value)>);

impl Header {
    pub fn new() -> Self {
        Header(Vec::new())
    }
    pub fn get(&self, k: &str) -> Option<&Value> {
        self.0.iter().find(|(x, _)| x == k).map(|(_, v)| v)
    }
    pub fn get_str(&self, k: &str) -> Option<&str> {
        match self.get(k) {
            Some(Value::Str(s)) => Some(s),
            _ => None,
        }
    }
    pub fn set(&mut self, k: &str, v: Value) {
        if let Some(e) = self.0.iter_mut().find(|(x, _)| x == k) {
            e.1 = v;
        } else {
            self.0.push((k.to_string(), v));
        }
    }
    pub fn remove(&mut self, k: &str) {
        self.0.retain(|(x, _)| x != k);
    }
    pub fn contains(&self, k: &str) -> bool {
        self.0.iter().any(|(x, _)| x == k)
    }
}

/// Error kinds mirror the messages of codec.py (the part before the first ':').
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ErrorKind {
    NoHeader,
    HeaderNotClosed,
    NestedOrStray,
    NullListItem,
    BadKeyLine,
    DuplicateKey,
    UnclosedList,
    BadDoubleQuoted,
    TextAfterString,
    BadSingleQuoted,
    NotFlatScalar,
    NestedInList,
    UnterminatedInList,
    EmptyListItem,
    NotANumber,
    UnsupportedValue,
    /// Python raises IndexError for a trailing backslash inside a double-quoted list item.
    ControlChar,
    LoneSurrogate,
    /// Invalid UTF-8 input, or a lone surrogate escape (Python fails when encoding it).
    Encoding,
    BadJson,
}

impl ErrorKind {
    pub fn code(&self) -> &'static str {
        use ErrorKind::*;
        match self {
            NoHeader => "no-header",
            HeaderNotClosed => "header-not-closed",
            NestedOrStray => "nested-or-stray",
            NullListItem => "null-list-item",
            BadKeyLine => "bad-key-line",
            DuplicateKey => "duplicate-key",
            UnclosedList => "unclosed-list",
            BadDoubleQuoted => "bad-double-quoted",
            TextAfterString => "text-after-string",
            BadSingleQuoted => "bad-single-quoted",
            NotFlatScalar => "not-flat-scalar",
            NestedInList => "nested-in-list",
            UnterminatedInList => "unterminated-in-list",
            EmptyListItem => "empty-list-item",
            NotANumber => "not-a-number",
            UnsupportedValue => "unsupported-value",
            ControlChar => "control-char",
            LoneSurrogate => "lone-surrogate",
            Encoding => "encoding",
            BadJson => "bad-json",
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CodecError {
    pub kind: ErrorKind,
    pub detail: String,
}

impl CodecError {
    fn new(kind: ErrorKind, detail: impl Into<String>) -> Self {
        CodecError { kind, detail: detail.into() }
    }
}

impl fmt::Display for CodecError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}: {}", self.kind.code(), self.detail)
    }
}
impl std::error::Error for CodecError {}

type Res<T> = Result<T, CodecError>;

// ---------------------------------------------------------------- Python str semantics

/// PKF 0.4 6.1: whitespace is space and tab only.
#[inline]
pub fn py_space(c: char) -> bool {
    c == ' ' || c == '\t'
}

pub fn py_strip(s: &str) -> &str {
    s.trim_matches(py_space)
}
pub fn py_lstrip(s: &str) -> &str {
    s.trim_start_matches(py_space)
}
pub fn py_rstrip(s: &str) -> &str {
    s.trim_end_matches(py_space)
}

/// PKF 0.4 6.1: digits are ASCII 0-9.
pub fn py_digit(c: char) -> bool {
    c.is_ascii_digit()
}

// ---------------------------------------------------------------- numbers

/// `^-?(0|[1-9][0-9]*)(\.[0-9]+)?$` on ASCII digits.
fn is_number(s: &str) -> bool {
    let b = s.as_bytes();
    let mut i = 0;
    if i < b.len() && b[i] == b'-' {
        i += 1;
    }
    if i >= b.len() {
        return false;
    }
    if b[i] == b'0' {
        i += 1;
    } else if b[i].is_ascii_digit() {
        while i < b.len() && b[i].is_ascii_digit() {
            i += 1;
        }
    } else {
        return false;
    }
    if i == b.len() {
        return true;
    }
    if b[i] != b'.' {
        return false;
    }
    i += 1;
    let st = i;
    while i < b.len() && b[i].is_ascii_digit() {
        i += 1;
    }
    i > st && i == b.len()
}

/// Exact decimal text: no exponent, no trailing fractional zeros, no negative zero.
pub fn canon_number(text: &str) -> Res<String> {
    if !is_number(text) {
        return Err(CodecError::new(ErrorKind::NotANumber, format!("not a PKF number: {text:?}")));
    }
    let neg = text.starts_with('-');
    let t = if neg { &text[1..] } else { text };
    let (whole, frac) = match t.split_once('.') {
        Some((w, f)) => (w, f.trim_end_matches('0')),
        None => (t, ""),
    };
    let mut out = String::with_capacity(t.len() + 1);
    out.push_str(whole);
    if !frac.is_empty() {
        out.push('.');
        out.push_str(frac);
    }
    if out == "0" {
        return Ok("0".into());
    }
    Ok(if neg { format!("-{out}") } else { out })
}

// ---------------------------------------------------------------- reading

/// Result of Python's `json.JSONDecoder().raw_decode` on text starting with `"`.
/// Returns the decoded string and the end offset (in bytes). Strict mode, like the C scanner.
fn json_string(s: &str) -> Result<(String, usize), ()> {
    let b = s.as_bytes();
    debug_assert!(b[0] == b'"');
    let mut out = String::new();
    let mut i = 1;
    let hex4 = |i: usize| -> Result<u32, ()> {
        if i + 4 > b.len() {
            return Err(());
        }
        let mut v = 0u32;
        for k in 0..4 {
            let d = (b[i + k] as char).to_digit(16).ok_or(())?;
            v = v * 16 + d;
        }
        Ok(v)
    };
    loop {
        // copy a run of ordinary characters
        let start = i;
        while i < b.len() && b[i] != b'"' && b[i] != b'\\' && b[i] >= 0x20 {
            i += 1;
        }
        out.push_str(&s[start..i]);
        if i >= b.len() {
            return Err(());
        }
        match b[i] {
            b'"' => return Ok((out, i + 1)),
            b'\\' => {
                i += 1;
                if i >= b.len() {
                    return Err(());
                }
                let c = b[i];
                i += 1;
                match c {
                    b'"' => out.push('"'),
                    b'\\' => out.push('\\'),
                    b'/' => out.push('/'),
                    b'b' => out.push('\u{8}'),
                    b'f' => out.push('\u{c}'),
                    b'n' => out.push('\n'),
                    b'r' => out.push('\r'),
                    b't' => out.push('\t'),
                    b'u' => {
                        let mut cp = hex4(i)?;
                        i += 4;
                        if (0xD800..0xDC00).contains(&cp) && i + 1 < b.len() && b[i] == b'\\' && b[i + 1] == b'u' {
                            let lo = hex4(i + 2)?;
                            if (0xDC00..0xE000).contains(&lo) {
                                cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                                i += 6;
                            }
                        }
                        match char::from_u32(cp) {
                            Some(ch) => out.push(ch),
                            None => {
                                TAINT.with(|t| t.set(true));
                                out.push('\u{fffd}');
                            }
                        }
                    }
                    _ => return Err(()),
                }
            }
            _ => return Err(()), // control character in a strict JSON string
        }
    }
}

thread_local! {
    /// Set when a `\uD800`-style lone surrogate escape was decoded. Python's json accepts it and the
    /// record only fails later, when its canonical text is encoded; to keep error ORDER identical the
    /// parse continues and reports `Encoding` at the end.
    static TAINT: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
}

pub fn scalar(raw: &str) -> Res<Value> {
    let s = py_strip(raw);
    if s.starts_with('"') {
        TAINT.with(|t| t.set(false));
        let (v, end) = match json_string(s) {
            Ok(x) => x,
            Err(()) => {
                return Err(CodecError::new(ErrorKind::BadDoubleQuoted, format!("bad double-quoted string: {s}")));
            }
        };
        let rest = py_strip(&s[end..]);
        if !rest.is_empty() && !rest.starts_with('#') {
            return Err(CodecError::new(ErrorKind::TextAfterString, format!("text after string: {s}")));
        }
        if TAINT.with(|t| t.get()) {
            return Err(CodecError::new(ErrorKind::LoneSurrogate, format!("lone surrogate in string: {s}")));
        }
        return Ok(Value::Str(v));
    }
    if s.starts_with('\'') {
        return single_quoted(s).map(Value::Str);
    }
    let mut s = s;
    if let Some(p) = s.find(" #") {
        s = py_rstrip(&s[..p]);
    }
    if s.starts_with("[[") && s.ends_with("]]") && !s.contains(',') {
        return Ok(Value::Str(s.to_string()));
    }
    match s {
        "" | "~" | "null" | "Null" | "NULL" => return Ok(Value::Null),
        "true" | "True" | "TRUE" => return Ok(Value::Bool(true)),
        "false" | "False" | "FALSE" => return Ok(Value::Bool(false)),
        _ => {}
    }
    if is_number(s) {
        return Ok(Value::Num(canon_number(s)?));
    }
    let first = s.chars().next();
    if matches!(first, None | Some('[' | '{' | '&' | '*' | '!' | '|' | '>' | '%' | '@' | '`'))
        || s.starts_with("- ")
        || s.starts_with("? ")
        || s.contains(": ")
    {
        return Err(CodecError::new(ErrorKind::NotFlatScalar, format!("not a flat scalar: {s}")));
    }
    Ok(Value::Str(s.to_string()))
}

/// `^'((?:[^']|'')*)'\s*(#.*)?$`
fn single_quoted(s: &str) -> Res<String> {
    let err = || CodecError::new(ErrorKind::BadSingleQuoted, format!("bad single-quoted string: {s}"));
    let b = s.as_bytes();
    let mut out = String::new();
    let mut i = 1;
    let mut run = i;
    loop {
        if i >= b.len() {
            return Err(err());
        }
        if b[i] == b'\'' {
            out.push_str(&s[run..i]);
            if i + 1 < b.len() && b[i + 1] == b'\'' {
                out.push('\'');
                i += 2;
                run = i;
                continue;
            }
            i += 1;
            break;
        }
        i += 1;
    }
    let rest = py_lstrip(&s[i..]);
    if rest.is_empty() || rest.starts_with('#') {
        Ok(out)
    } else {
        Err(err())
    }
}

fn flow_items(inner: &str) -> Res<Vec<Value>> {
    let chars: Vec<char> = inner.chars().collect();
    let mut items: Vec<String> = Vec::new();
    let mut cur = String::new();
    let mut q: Option<char> = None;
    let mut i = 0;
    while i < chars.len() {
        let ch = chars[i];
        match q {
            Some('"') => {
                cur.push(ch);
                if ch == '\\' {
                    match chars.get(i + 1) {
                        Some(&n) => cur.push(n),
                        None => return Err(CodecError::new(ErrorKind::UnterminatedInList, "unterminated string in a list")),
                    }
                    i += 1;
                } else if ch == '"' {
                    q = None;
                }
            }
            Some(_) => {
                cur.push(ch);
                if ch == '\'' {
                    q = None;
                }
            }
            None => {
                if ch == '"' || ch == '\'' {
                    q = Some(ch);
                    cur.push(ch);
                } else if ch == ',' {
                    items.push(std::mem::take(&mut cur));
                } else if matches!(ch, '[' | ']' | '{' | '}') {
                    return Err(CodecError::new(ErrorKind::NestedInList, "nested structure in a list"));
                } else {
                    cur.push(ch);
                }
            }
        }
        i += 1;
    }
    if q.is_some() {
        return Err(CodecError::new(ErrorKind::UnterminatedInList, "unterminated string in a list"));
    }
    if !py_strip(&cur).is_empty() || !items.is_empty() {
        items.push(cur);
    }
    let mut out = Vec::with_capacity(items.len());
    for it in &items {
        if py_strip(it).is_empty() {
            return Err(CodecError::new(ErrorKind::EmptyListItem, "empty list item"));
        }
        match scalar(it)? {
            Value::Null => return Err(CodecError::new(ErrorKind::NullListItem, "null list item")),
            v => out.push(v),
        }
    }
    Ok(out)
}

fn is_key(k: &str) -> bool {
    let mut it = k.bytes();
    match it.next() {
        Some(c) if c.is_ascii_alphabetic() || c == b'_' => {}
        _ => return false,
    }
    it.all(|c| c.is_ascii_alphanumeric() || c == b'_' || c == b'-')
}

/// bytes -> (header, body). Errors for anything outside the grammar.
pub fn parse(data: &[u8]) -> Res<(Header, String)> {
    let text = std::str::from_utf8(data).map_err(|e| CodecError::new(ErrorKind::Encoding, e.to_string()))?;
    parse_str(text)
}

pub fn parse_str(text: &str) -> Res<(Header, String)> {
    parse_inner(text)
}

fn parse_inner(text: &str) -> Res<(Header, String)> {
    let text = text.strip_prefix('\u{feff}').unwrap_or(text);
    let owned;
    let text = if text.contains("\r\n") {
        owned = text.replace("\r\n", "\n");
        owned.as_str()
    } else {
        text
    };
    if !text.starts_with("---\n") {
        return Err(CodecError::new(ErrorKind::NoHeader, "no header"));
    }
    // split into lines; find the closing '---' (first line index >= 1)
    let mut pos = 4usize; // start of line 1
    let mut end_start: Option<usize> = None; // byte offset of the closing line
    {
        let mut p = pos;
        loop {
            let nl = text[p..].find('\n');
            let line_end = nl.map(|x| p + x).unwrap_or(text.len());
            if &text[p..line_end] == "---" {
                end_start = Some(p);
                break;
            }
            match nl {
                Some(_) => p = line_end + 1,
                None => break,
            }
        }
    }
    let end_start = end_start.ok_or_else(|| CodecError::new(ErrorKind::HeaderNotClosed, "header not closed"))?;
    let header_text = &text[pos..end_start];
    // body: everything after the closing line's newline ("\n".join(lines[end+1:]))
    let after = end_start + 3;
    let body = if after < text.len() { text[after + 1..].to_string() } else { String::new() };
    pos = 0;
    let _ = pos;

    let mut header = Header::new();
    let mut flow_empty: Vec<bool> = Vec::new(); // per header entry: came from a flow list
    let mut key: Option<usize> = None;
    let htext = header_text.strip_suffix('\n').unwrap_or(header_text);
    if !header_text.is_empty() {
        for ln in htext.split('\n') {
            if ln.chars().any(|c| matches!(c, '\u{0}'..='\u{8}' | '\u{a}'..='\u{1f}' | '\u{7f}')) {
                return Err(CodecError::new(ErrorKind::ControlChar, format!("control character in a header line: {ln:?}")));
            }
            if py_strip(ln).is_empty() || py_lstrip(ln).starts_with('#') {
                continue;
            }
            if ln.starts_with(' ') || ln.starts_with('\t') {
                let t = py_lstrip(ln);
                let item = t.strip_prefix("- ");
                let item = match item {
                    Some(i) if t.len() != ln.len() => i,
                    _ => return Err(CodecError::new(ErrorKind::NestedOrStray, format!("nested or stray line: {ln:?}"))),
                };
                let idx = match key {
                    Some(i) if matches!(header.0[i].1, Value::List(_)) => i,
                    _ => return Err(CodecError::new(ErrorKind::NestedOrStray, format!("nested or stray line: {ln:?}"))),
                };
                let v = scalar(item)?;
                if v == Value::Null {
                    return Err(CodecError::new(ErrorKind::NullListItem, "null list item"));
                }
                if let Value::List(l) = &mut header.0[idx].1 {
                    l.push(v);
                }
                continue;
            }
            let (k, rest) = match ln.split_once(':') {
                Some(x) if is_key(x.0) => x,
                _ => return Err(CodecError::new(ErrorKind::BadKeyLine, format!("bad key line: {ln:?}"))),
            };
            if header.contains(k) {
                return Err(CodecError::new(ErrorKind::DuplicateKey, format!("duplicate key: {k}")));
            }
            let rest = py_strip(rest);
            let is_flow = rest.starts_with('[')
                && !(rest.starts_with("[[") && rest.ends_with("]]") && !rest.contains(','));
            let v = if is_flow {
                if !rest.ends_with(']') {
                    return Err(CodecError::new(ErrorKind::UnclosedList, format!("unclosed list: {k}")));
                }
                Value::List(flow_items(&rest[1..rest.len() - 1])?)
            } else if rest.is_empty() {
                Value::List(Vec::new())
            } else {
                scalar(rest)?
            };
            header.0.push((k.to_string(), v));
            flow_empty.push(is_flow);
            key = Some(header.0.len() - 1);
        }
    }
    // `key:` with no items is null, not an empty list (unless it was written `[]`)
    for (i, (_, v)) in header.0.iter_mut().enumerate() {
        if let Value::List(l) = v {
            if l.is_empty() && !flow_empty[i] {
                *v = Value::Null;
            }
        }
    }
    Ok((header, body))
}

// ---------------------------------------------------------------- writing

fn is_date(s: &str) -> bool {
    // ^\d{4}-\d{2}-\d{2}$ with Unicode digits
    let c: Vec<char> = s.chars().collect();
    c.len() == 10
        && c.iter().enumerate().all(|(i, &ch)| if i == 4 || i == 7 { ch == '-' } else { py_digit(ch) })
}

fn is_datetime(s: &str) -> bool {
    // ^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2})?$
    let c: Vec<char> = s.chars().collect();
    let d = |i: usize| c.get(i).map_or(false, |&ch| py_digit(ch));
    let is = |i: usize, x: char| c.get(i) == Some(&x);
    let pat = [(0, 'd'), (1, 'd'), (2, 'd'), (3, 'd'), (4, '-'), (5, 'd'), (6, 'd'), (7, '-'), (8, 'd'), (9, 'd'),
        (10, 'T'), (11, 'd'), (12, 'd'), (13, ':'), (14, 'd'), (15, 'd')];
    for &(i, p) in &pat {
        let ok = if p == 'd' { d(i) } else { is(i, p) };
        if !ok {
            return false;
        }
    }
    let mut i = 16;
    if is(i, ':') {
        if !(d(i + 1) && d(i + 2)) {
            // optional group fails; then the remainder must match the zone group, which can't start with ':'
            return false;
        }
        i += 3;
        if is(i, '.') {
            let mut j = i + 1;
            while d(j) {
                j += 1;
            }
            if j > i + 1 {
                i = j;
            }
        }
    }
    if i == c.len() {
        return true;
    }
    if is(i, 'Z') {
        return i + 1 == c.len();
    }
    if (is(i, '+') || is(i, '-')) && d(i + 1) && d(i + 2) && is(i + 3, ':') && d(i + 4) && d(i + 5) {
        return i + 6 == c.len();
    }
    false
}

/// `re.I | re.A`: ASCII-only case folding.
pub fn fold(c: char) -> char {
    c.to_ascii_lowercase()
}

/// The YAMLISH pattern (compiled with `re.I`), hand-matched.
fn yamlish(s: &str) -> bool {
    let c: Vec<char> = s.chars().map(fold).collect();
    let n = c.len();
    let dig = |i: usize| c.get(i).map_or(false, |ch| ch.is_ascii_digit());
    if n == 1 && c[0] == '~' {
        return true;
    }
    let word: String = c.iter().collect();
    if matches!(word.as_str(), "true" | "false" | "yes" | "no" | "on" | "off" | "y" | "n" | "null") {
        return true;
    }
    if word == ".nan" {
        return true;
    }
    if (word == ".inf") || word == "-.inf" || word == "+.inf" {
        return true;
    }
    if n >= 3 && c[0] == '0' && c[1] == 'x' && c[2..].iter().all(|ch| ch.is_ascii_hexdigit()) {
        return true;
    }
    if n >= 3 && c[0] == '0' && c[1] == 'o' && c[2..].iter().all(|ch| ('0'..='7').contains(ch)) {
        return true;
    }
    // [-+]?(\.[0-9]+|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?
    let mut i = 0;
    if i < n && (c[i] == '-' || c[i] == '+') {
        i += 1;
    }
    if i < n && c[i] == '.' {
        i += 1;
        let st = i;
        while dig(i) {
            i += 1;
        }
        if i == st {
            return false;
        }
    } else {
        let st = i;
        while dig(i) {
            i += 1;
        }
        if i == st {
            return false;
        }
        if i < n && c[i] == '.' {
            i += 1;
            while dig(i) {
                i += 1;
            }
        }
    }
    if i == n {
        return true;
    }
    if c[i] == 'e' {
        i += 1;
        if i < n && (c[i] == '-' || c[i] == '+') {
            i += 1;
        }
        let st = i;
        while dig(i) {
            i += 1;
        }
        return i > st && i == n;
    }
    false
}

fn bare_ok(s: &str) -> bool {
    if s.is_empty() || s != py_strip(s) || s.chars().any(|c| (c as u32) < 32 || c == '\x7f') {
        return false;
    }
    if is_date(s) || is_datetime(s) {
        return true;
    }
    if s.chars().any(|c| ":#[]{},&*!|>'\"%@`".contains(c)) || s.starts_with('-') || s.starts_with('?') || yamlish(s) {
        return false;
    }
    true
}

/// `json.dumps(s, ensure_ascii=False)`
pub fn json_quote(s: &str, out: &mut String) {
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            '\u{8}' => out.push_str("\\b"),
            '\u{c}' => out.push_str("\\f"),
            c if (c as u32) < 0x20 => {
                use std::fmt::Write;
                let _ = write!(out, "\\u{:04x}", c as u32);
            }
            c => out.push(c),
        }
    }
    out.push('"');
}

fn render(v: &Value, out: &mut String) -> Res<()> {
    match v {
        Value::Null => {}
        Value::Bool(true) => out.push_str("true"),
        Value::Bool(false) => out.push_str("false"),
        Value::Num(n) => out.push_str(n),
        Value::Str(s) => {
            if bare_ok(s) {
                out.push_str(s)
            } else {
                let mut q = String::new();
                json_quote(s, &mut q);
                out.push_str(&q.replace('\x7f', "\\u007f"));
            }
        }
        Value::List(_) => return Err(CodecError::new(ErrorKind::UnsupportedValue, "unsupported value")),
    }
    Ok(())
}

fn is_first(k: &str) -> bool {
    matches!(k, "type" | "id" | "title" | "kind" | "status")
}

/// Indices of the header in canonical key order: type,id,title,kind,status, then the rest sorted.
pub fn ordered_keys(h: &Header) -> Vec<usize> {
    let mut idx = Vec::with_capacity(h.0.len());
    for f in ["type", "id", "title", "kind", "status"] {
        if let Some(i) = h.0.iter().position(|(k, _)| k == f) {
            idx.push(i);
        }
    }
    let mut rest: Vec<usize> = (0..h.0.len()).filter(|&i| !is_first(&h.0[i].0)).collect();
    rest.sort_by(|&a, &b| h.0[a].0.as_bytes().cmp(h.0[b].0.as_bytes()));
    idx.extend(rest);
    idx
}

/// `body.replace("\r\n","\n").lstrip("\n").rstrip("\n")`, plus a final newline when non-empty.
pub fn canon_body(body: &str) -> String {
    let b = if body.contains("\r\n") { std::borrow::Cow::Owned(body.replace("\r\n", "\n")) } else { body.into() };
    let t = b.trim_start_matches('\n').trim_end_matches('\n');
    if t.is_empty() {
        String::new()
    } else {
        let mut s = String::with_capacity(t.len() + 1);
        s.push_str(t);
        s.push('\n');
        s
    }
}

/// The one byte form of a record.
pub fn canonical(h: &Header, body: &str) -> Res<String> {
    let b = canon_body(body);
    let mut out = String::with_capacity(b.len() + 256);
    out.push_str("---\n");
    for i in ordered_keys(h) {
        let (k, v) = &h.0[i];
        out.push_str(k);
        match v {
            Value::List(items) => {
                out.push_str(": [");
                for (j, x) in items.iter().enumerate() {
                    if j > 0 {
                        out.push_str(", ");
                    }
                    render(x, &mut out)?;
                }
                out.push(']');
            }
            v => {
                out.push(':');
                let mut r = String::new();
                render(v, &mut r)?;
                if !r.is_empty() {
                    out.push(' ');
                    out.push_str(&r);
                }
            }
        }
        out.push('\n');
    }
    out.push_str("---\n");
    if !b.is_empty() {
        out.push('\n');
        out.push_str(&b);
    }
    Ok(out)
}

pub fn hex(bytes: &[u8]) -> String {
    const H: &[u8; 16] = b"0123456789abcdef";
    let mut s = String::with_capacity(bytes.len() * 2);
    for &b in bytes {
        s.push(H[(b >> 4) as usize] as char);
        s.push(H[(b & 15) as usize] as char);
    }
    s
}

pub fn sha256_hex(data: &[u8]) -> String {
    hex(&Sha256::digest(data))
}

/// sha256 of the canonical bytes.
pub fn content_hash(h: &Header, body: &str) -> Res<String> {
    Ok(sha256_hex(canonical(h, body)?.as_bytes()))
}

/// Changes when the content OR the name changes; what concurrency checks compare.
pub fn revision(slug: &str, h: &Header, body: &str) -> Res<String> {
    Ok(revision_from_hash(slug, &content_hash(h, body)?))
}

pub fn revision_from_hash(slug: &str, content_hash: &str) -> String {
    sha256_hex(format!("{}\n{}", slug.to_ascii_lowercase(), content_hash).as_bytes())
}

// ---------------------------------------------------------------- the row form (table encoding)

/// Header as JSON in canonical key order, numbers as exact JSON numbers.
pub fn to_json(h: &Header) -> String {
    fn j(v: &Value, out: &mut String) {
        match v {
            Value::List(l) => {
                out.push('[');
                for (i, x) in l.iter().enumerate() {
                    if i > 0 {
                        out.push(',');
                    }
                    j(x, out);
                }
                out.push(']');
            }
            Value::Null => out.push_str("null"),
            Value::Bool(b) => out.push_str(if *b { "true" } else { "false" }),
            Value::Num(n) => out.push_str(n),
            Value::Str(s) => json_quote(s, out),
        }
    }
    let mut out = String::from("{");
    for (n, i) in ordered_keys(h).into_iter().enumerate() {
        if n > 0 {
            out.push(',');
        }
        // json.dumps(k) with ensure_ascii=True
        let k = &h.0[i].0;
        out.push('"');
        for c in k.chars() {
            match c {
                '"' => out.push_str("\\\""),
                '\\' => out.push_str("\\\\"),
                '\n' => out.push_str("\\n"),
                '\r' => out.push_str("\\r"),
                '\t' => out.push_str("\\t"),
                '\u{8}' => out.push_str("\\b"),
                '\u{c}' => out.push_str("\\f"),
                c if (c as u32) < 0x20 || (c as u32) > 0x7e => {
                    use std::fmt::Write;
                    let mut b = [0u16; 2];
                    for u in c.encode_utf16(&mut b) {
                        let _ = write!(out, "\\u{:04x}", u);
                    }
                }
                c => out.push(c),
            }
        }
        out.push('"');
        out.push(':');
        j(&h.0[i].1, &mut out);
    }
    out.push('}');
    out
}

#[cfg(feature = "json")]
/// Exponent form of a JSON number to plain decimal text (`format(Decimal(s), "f")`).
fn expand_exponent(s: &str) -> Res<String> {
    let bad = || CodecError::new(ErrorKind::BadJson, format!("bad number {s}"));
    let (mant, exp) = s.split_once(['e', 'E']).ok_or_else(bad)?;
    let exp: i64 = exp.parse().map_err(|_| bad())?;
    let neg = mant.starts_with('-');
    let m = mant.trim_start_matches('-');
    let (ip, fp) = m.split_once('.').unwrap_or((m, ""));
    let digits = format!("{ip}{fp}");
    let digits = digits.trim_start_matches('0');
    let e10 = exp - fp.len() as i64;
    if digits.is_empty() {
        return Ok("0".into());
    }
    if e10.abs() > 100_000 {
        return Err(bad());
    }
    let body = if e10 >= 0 {
        format!("{digits}{}", "0".repeat(e10 as usize))
    } else {
        let k = (-e10) as usize;
        if digits.len() > k {
            format!("{}.{}", &digits[..digits.len() - k], &digits[digits.len() - k..])
        } else {
            format!("0.{}{}", "0".repeat(k - digits.len()), digits)
        }
    };
    Ok(if neg { format!("-{body}") } else { body })
}

#[cfg(feature = "json")]
fn json_to_value(v: &serde_json::Value, in_list: bool) -> Res<Value> {
    use serde_json::Value as J;
    Ok(match v {
        J::Null => Value::Null,
        J::Bool(b) => Value::Bool(*b),
        J::String(s) => Value::Str(s.clone()),
        J::Number(n) => {
            let t = n.to_string();
            let t = if t.contains(['e', 'E']) { expand_exponent(&t)? } else { t };
            Value::Num(canon_number(&t)?)
        }
        J::Array(a) if !in_list => Value::List(a.iter().map(|x| json_to_value(x, true)).collect::<Res<_>>()?),
        _ => return Err(CodecError::new(ErrorKind::UnsupportedValue, "unsupported value")),
    })
}

#[cfg(feature = "json")]
/// Inverse of [`to_json`]. Accepts only the row form (flat object of scalars and lists of scalars).
pub fn from_json(text: &str) -> Res<Header> {
    let v: serde_json::Value =
        serde_json::from_str(text).map_err(|e| CodecError::new(ErrorKind::BadJson, e.to_string()))?;
    let serde_json::Value::Object(m) = v else {
        return Err(CodecError::new(ErrorKind::BadJson, "not an object"));
    };
    let mut h = Header::new();
    for (k, v) in m.iter() {
        h.0.push((k.clone(), json_to_value(v, false)?));
    }
    Ok(h)
}
