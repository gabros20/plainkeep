"""PKF 0.11 R42 reference header (properties) reader, content hash and writer.

The header is the YAML block Obsidian Properties reads and writes: the file starts with a line `---`, and
the header ends at the next line that is exactly `---` (Obsidian's getFrontMatterInfo; see split()).

Value model: None, True/False, Decimal (exact decimal), str, and lists of those. Keys are strings (spaces
allowed). Anything else (nested maps, nested lists, anchors, aliases, tags, .inf/.nan, block keys) is an
Unsupported value: kept byte for byte, ignored by plainkeep. Duplicate keys: `duplicate-key` and the header
is read-only. Scalars follow YAML 1.2 core schema, which is what Obsidian resolves (its own fast parser
in 1.15.1 and the `yaml` library in both versions; pinned by props/run_all.py against real Obsidian).

    r = parse(text)          -> Header(ok, props: {key: value}, entries, diagnostics, ...)
    content_hash(text)       -> hex sha256 over the value model and the normalised body
    write(text, set={...}, delete=[...]) -> new text: only edited keys change, new keys at the end
"""
import hashlib
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal

# ------------------------------------------------------------------ value model


class Unsupported:
    """A value outside the model, kept as its source lines."""

    def __init__(self, raw, why):
        self.raw, self.why = raw, why

    def __repr__(self):
        return "Unsupported(%r, %r)" % (self.why, self.raw)

    def __eq__(self, o):
        return isinstance(o, Unsupported) and o.raw == self.raw


@dataclass
class Entry:
    key: str
    value: object
    start: int            # first header line index of this entry
    end: int              # one past its last line


@dataclass
class Header:
    ok: bool                       # a header block exists and parsed
    present: bool = False          # the file starts with a header block
    props: dict = field(default_factory=dict)
    entries: list = field(default_factory=list)
    diagnostics: list = field(default_factory=list)
    lines: list = field(default_factory=list)     # header lines without line ends
    eol: str = "\n"
    pre: str = ""                  # bytes before the header lines ("---\n", BOM)
    post: str = ""                 # closing fence line with its line end
    body: str = ""
    read_only: bool = False
    raw_lines: list = field(default_factory=list)  # header lines as in the file, line ends kept
    _anchors: set = field(default_factory=set)


# ------------------------------------------------------------------ scalar resolution (YAML 1.2 core schema)

_NULL = re.compile(r"^(?:~|null|Null|NULL)$")
_BOOL = re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$")
_INT = re.compile(r"^[-+]?[0-9]+$")
_OCT = re.compile(r"^0o[0-7]+$")
_HEX = re.compile(r"^0x[0-9a-fA-F]+$")
_FLOAT = re.compile(r"^[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?$")
_INFNAN = re.compile(r"^(?:[-+]?\.(?:inf|Inf|INF)|\.nan|\.NaN|\.NAN)$")


def resolve_plain(s):
    """A plain (unquoted) scalar as Obsidian reads it."""
    if s == "" or _NULL.match(s):
        return None
    if _BOOL.match(s):
        return s[0] in "tT"
    if _INT.match(s):
        return Decimal(s)
    if _OCT.match(s):
        return Decimal(int(s[2:], 8))
    if _HEX.match(s):
        return Decimal(int(s[2:], 16))
    if _FLOAT.match(s):
        return Decimal(s if not s.endswith(".") and ".e" not in s.lower() else s.replace(".", ".0", 1))
    if _INFNAN.match(s):
        return Unsupported(s, "inf-nan")
    return s


# ------------------------------------------------------------------ splitting the file

def split(text):
    """-> (present, pre, header_text, post, body, notes).

    As Obsidian's metadata cache (what Properties shows) finds the header: a BOM is dropped (the file
    reader strips it); the text must start with `---` and a line end (LF, CRLF or a lone CR, which the
    Markdown parser treats as a line end); the header ends at the first later line that STARTS with
    `---`. Obsidian's writer (getFrontMatterInfo, used by processFrontMatter) is stricter: no BOM, no
    lone CR, and a closing line that is exactly `---`. `notes` lists where the two disagree."""
    notes = []
    bom = "\ufeff" if text.startswith("\ufeff") else ""
    t = text[len(bom):]
    m = re.match(r"---(\r\n|\n|\r)", t)
    if not m:
        return False, "", "", "", text, notes
    if bom:
        notes.append("header-after-bom")
    if m.group(1) == "\r":
        notes.append("header-lone-cr")
    start = m.end()
    pos = start
    while True:
        if t.startswith("---", pos):
            e = re.compile(r"[^\r\n]*(\r\n|\n|\r|$)").match(t, pos + 3)
            rest = t[pos + 3:e.end()].rstrip("\r\n")
            if rest:
                notes.append("fence-not-exact")
            return True, bom + t[:start], t[start:pos], t[pos:e.end()], t[e.end():], notes
        nl = re.compile(r"\r\n|\n|\r").search(t, pos)
        if not nl:
            return False, "", "", "", text, []
        pos = nl.end()


# ------------------------------------------------------------------ the YAML subset

def _strip_comment(s):
    """Plain text up to a ` #` comment (a `#` preceded by whitespace)."""
    for i, c in enumerate(s):
        if c == "#" and (i == 0 or s[i - 1] in " \t"):
            return s[:i].rstrip(" \t")
    return s.rstrip(" \t")


_ESC = {"0": "\0", "a": "\x07", "b": "\b", "t": "\t", "\t": "\t", "n": "\n", "v": "\v", "f": "\f", "r": "\r",
        "e": "\x1b", " ": " ", '"': '"', "/": "/", "\\": "\\", "N": "\x85", "_": "\xa0", "L": " ", "P": " "}


class _Err(Exception):
    pass


def _dq(s, i):
    """Double-quoted scalar starting at s[i] == '"' (one logical line, already joined). -> (value, end)."""
    out, j = [], i + 1
    while j < len(s):
        c = s[j]
        if c == '"':
            return "".join(out), j + 1
        if c == "\\":
            n = s[j + 1:j + 2]
            if n in _ESC:
                out.append(_ESC[n])
                j += 2
                continue
            k = {"x": 2, "u": 4, "U": 8}.get(n)
            if not k:
                raise _Err("bad-escape")
            h = s[j + 2:j + 2 + k]
            if len(h) != k or not re.fullmatch(r"[0-9a-fA-F]+", h):
                raise _Err("bad-escape")
            out.append(chr(int(h, 16)))
            j += 2 + k
            continue
        out.append(c)
        j += 1
    raise _Err("unclosed-quote")


def _sq(s, i):
    out, j = [], i + 1
    while j < len(s):
        if s[j] == "'":
            if s[j + 1:j + 2] == "'":
                out.append("'")
                j += 2
                continue
            return "".join(out), j + 1
        out.append(s[j])
        j += 1
    raise _Err("unclosed-quote")


def _fold_quoted(lines):
    """Join a multi-line quoted scalar: line breaks fold to a space, an empty line to a newline."""
    out = lines[0].rstrip(" \t")
    blank = 0
    for ln in lines[1:]:
        t = ln.strip(" \t")
        if t == "":
            blank += 1
            continue
        out += ("\n" * blank if blank else " ") + t
        blank = 0
    return out + ("\n" * blank if blank else "")


def _rest_ok(rest):
    rest = rest.strip(" \t")
    if rest and not rest.startswith("#"):
        raise _Err("text-after-value")


_INDICATOR_START = set(",[]{}#&*!|>'\"%@`")


_TAG = re.compile(r"!(?:<[^>\s]+>|![0-9A-Za-z%\-#;/?:@&=+$_.~*'()]+|[0-9A-Za-z%\-#;/?:@&=+$_.~*'()]*!?[0-9A-Za-z%\-#;/?:@&=+$_.~*'()]*)")
_ANCHOR = re.compile(r"&([^ \t\r\n\[\]{},]+)")       # YAML whitespace is space/tab only (NBSP is a name char)


def _node_props(s, j, stop=""):
    """Consume YAML node properties (an anchor, a tag, in any order) at s[j]. -> (j, found)."""
    found = False
    while j < len(s) and s[j] in "&!":
        m = (_ANCHOR if s[j] == "&" else _TAG).match(s, j)
        if not m or m.end() == j + (0 if s[j] == "!" else 1):
            raise _Err("bad-anchor-or-tag")
        if s[j] == "!" and s[j:j + 2] == "!!" and m.end() == j + 2:
            raise _Err("bad-tag")
        k = m.end()
        if k < len(s) and s[k] not in " \t" + stop:
            raise _Err("props-need-space")
        found = True
        j = k
        while j < len(s) and s[j] in " \t":
            j += 1
    if found and s[j:j + 1] == "*":
        raise _Err("alias-with-props")
    return j, found


def _flow_plain_end(s, j, closers):
    k = j
    while k < len(s) and s[k] not in "," + closers:
        if s[k] in "[{}]" or (s[k] == "#" and s[k - 1] in " \t"):
            raise _Err("flow-syntax")
        if s[k] == ":" and (k + 1 >= len(s) or s[k + 1] in " \t,[]{}"):
            break
        k += 1
    return k


def _flow_node(s, j, closers):
    """One node inside a flow collection. -> (value, end, nested)."""
    j, had = _node_props(s, j, stop="," + closers)
    c = s[j:j + 1]
    if c == "*":
        k = j + 1
        while k < len(s) and s[k] not in " \t,[]{}":
            k += 1
        if k == j + 1:
            raise _Err("bad-alias")
        return None, k, True
    if c == '"':
        v, k = _dq(s, j)
    elif c == "'":
        v, k = _sq(s, j)
    elif c in ("[", "{"):
        v, k = _flow(s, j)
        return v, k, True
    elif c in ("", ",") or c in closers:
        return None, j, had
    else:
        if c in _INDICATOR_START or (c in "-?:" and s[j + 1:j + 2] in ("", " ", "\t", ",", "]", "}")):
            raise _Err("flow-indicator")
        k = _flow_plain_end(s, j, closers)
        v = resolve_plain(s[j:k].rstrip(" \t"))
        if isinstance(v, Unsupported):
            had = True
    return v, k, had


def _flow(s, i):
    """Flow collection at s[i] ('[' or '{'). -> (list of scalars | Unsupported, end)."""
    close = "]" if s[i] == "[" else "}"
    items, j, need, nested = [], i + 1, True, s[i] == "{"
    while True:
        while j < len(s) and s[j] in " \t":
            j += 1
        if j >= len(s):
            raise _Err("unclosed-flow")
        c = s[j]
        if c == close:
            return (Unsupported(s[i:j + 1], "map" if close == "}" else "nested") if nested else items), j + 1
        if c in "]}":
            raise _Err("flow-syntax")
        if not need:
            if c != ",":
                raise _Err("flow-syntax")
            j += 1
            need = True
            continue
        if c == ",":
            raise _Err("flow-syntax")
        if c == "?" and s[j + 1:j + 2] in (" ", "\t"):
            j += 2
            nested = True
        v, j, n = _flow_node(s, j, close)
        nested = nested or n
        while j < len(s) and s[j] in " \t":
            j += 1
        if s[j:j + 1] == ":":                         # a pair: inside [ ] it is a one-pair map
            j += 1
            while j < len(s) and s[j] in " \t":
                j += 1
            if s[j:j + 1] not in ("", ",", close):
                _, j, _ = _flow_node(s, j, close)
            nested = True
        items.append(v)
        need = False


def _flow_seq(s, i):
    return _flow(s, i)


def _block_scalar(head, lines, base_indent):
    """`|`/`>` with optional chomping (+/-) and indentation digit."""
    m = re.fullmatch(r"([|>])([+-]?)([1-9]?)([+-]?)(?:[ \t]+(#.*)?)?", head)
    if not m:
        raise _Err("block-scalar-header")
    style, chomp, ind = m.group(1), m.group(2) or m.group(4), m.group(3)
    body = list(lines)
    if ind:
        n = base_indent + int(ind)
    else:
        nonblank = [_indent(x) for x in body if x.strip(" ")]
        n = min(nonblank) if nonblank else 0
    tl = [x[n:] if len(x) >= n else "" for x in body]
    trailing = 0
    while tl and tl[-1].strip(" ") == "":
        tl.pop()
        trailing += 1
    if style == "|":
        s = "\n".join(tl)
    else:
        s, prev_more = "", False
        for k, ln in enumerate(tl):
            more = ln.startswith((" ", "\t"))
            if k == 0:
                s = ln
            elif ln == "":
                s += "\n"
            elif more or prev_more:
                s += ("" if s.endswith("\n") and not prev_more else "\n") + ln
            else:
                s += ("" if s.endswith("\n") else " ") + ln
            prev_more = more
    if not tl:
        return "\n" * trailing if chomp == "+" else ""
    if chomp == "-":
        return s
    if chomp == "+":
        return s + "\n" + "\n" * trailing
    return s + "\n"


def _scalar_line(text, cont):
    """An inline value plus its continuation lines -> value. `cont` are more-indented following lines."""
    t = text.strip(" \t")
    c = t[:1]
    if c == '"' or c == "'":
        joined = _fold_quoted([t] + cont) if cont else t
        v, end = (_dq if c == '"' else _sq)(joined, 0)
        _rest_ok(joined[end:])
        return v
    if c == "[":
        joined = " ".join([t] + [x.strip(" \t") for x in cont])
        v, end = _flow_seq(joined, 0)
        _rest_ok(joined[end:])
        return v
    if c == "{":
        joined = " ".join([t] + [x.strip(" \t") for x in cont])
        v, end = _flow(joined, 0)
        _rest_ok(joined[end:])
        return v
    if c in ",]}":
        raise _Err("flow-indicator")
    if c in "&!":
        joined = " ".join([t] + [x.strip(" \t") for x in cont])
        j, _ = _node_props(joined, 0)
        rest = joined[j:]
        if rest.strip(" \t") and not rest.lstrip(" \t").startswith("#"):
            if rest[:1] in "|>":
                raise _Err("block-scalar-after-props")
            _scalar_line(rest, [])                       # the node itself must be valid
        return Unsupported(t, "anchor" if c == "&" else "tag")
    if c == "*":
        m = re.match(r"\*([^ \t\[\]{},]+)", t)
        if not m:
            raise _Err("bad-alias")
        _rest_ok(t[m.end():])
        return Unsupported(t, "alias")
    if c in "|>":
        raise _Err("block-scalar-inline")
    if text.strip(" ") == "-":
        return [None]                                    # Obsidian (yaml): `v: -` is a one-item list
    if c in "@`%" or (c in "-?:" and t[1:2] in ("", " ", "\t")):
        raise _Err("reserved-indicator")
    if c == "#":
        return None
    parts = [_strip_comment(t)]
    for x in cont:
        x = x.strip(" \t")
        if x.startswith("#"):
            raise _Err("comment-in-plain")
        parts.append(_strip_comment(x))
    s = parts[0]
    blank = 0
    for p in parts[1:]:
        if p == "":
            blank += 1
            continue
        s += ("\n" * blank if blank else " ") + p
        blank = 0
    if re.search(r":([ \t]|$)", s):
        raise _Err("colon-in-plain")
    return s if "\n" in s else resolve_plain(s)


def _indent(ln):
    return len(ln) - len(ln.lstrip(" "))


def _is_blank_or_comment(ln):
    s = ln.strip(" \t")
    return s == "" or s.startswith("#")


_KEY = re.compile(r"^(?:\"((?:[^\"\\]|\\.)*)\"|'((?:[^']|'')*)'|([^\s#][^:]*?|[^\s#]))[ \t]*:(?:[ \t]+(.*)|)$")


def _parse_key(ln):
    m = _KEY.match(ln)
    if not m:
        return None
    if m.group(1) is not None:
        key = _dq('"' + m.group(1) + '"', 0)[0]
    elif m.group(2) is not None:
        key = m.group(2).replace("''", "'")
    else:
        key = m.group(3)
        if key[0] in _INDICATOR_START or (key[0] in "-?:" and key[1:2] in ("", " ")):
            return None
        r = resolve_plain(key)
        if not isinstance(r, str):        # YAML types the key; Obsidian's object key is String(value)
            key = KeyText(key, "" if r is None else ("true" if r else "false") if isinstance(r, bool)
                          else es_number(r) if isinstance(r, Decimal) else str(r))
    return key, (m.group(4) or "")


class KeyText(str):
    """A plain key YAML types as null/bool/number: Obsidian uses String(value) (`null:` -> "", `01:` -> "1")."""

    def __new__(cls, written, text):
        o = str.__new__(cls, text)
        o.written = written
        return o


def parse(text):
    present, pre, htext, post, body, notes = split(text)
    h = Header(ok=False, present=present, pre=pre, post=post, body=body)
    if not present:
        h.ok, h.body = True, text
        return h
    h.eol = "\r\n" if pre.endswith("\r\n") else "\r" if pre.endswith("\r") else "\n"
    h.diagnostics += [(n, None) for n in notes]
    if "fence-not-exact" in notes:
        h.read_only = True
    raw_lines = re.findall(r"[^\r\n]*(?:\r\n|\n|\r)", htext)
    lines = [x.rstrip("\r\n") for x in raw_lines]
    h.lines = lines
    h.raw_lines = raw_lines
    try:
        _parse_mapping(lines, h)
    except _Err as e:
        h.ok = False
        h.read_only = True
        h.diagnostics.append(("invalid-header", str(e)))
        return h
    h.ok = True
    seen = {}
    for e in h.entries:
        if e.key in seen:
            h.diagnostics.append(("duplicate-key", e.key))
            h.read_only = True
        seen[e.key] = e.value
        if isinstance(e.value, Unsupported) or (isinstance(e.value, list) and any(isinstance(x, Unsupported) for x in e.value)):
            h.diagnostics.append(("unsupported-value", e.key))
        elif _non_portable(e.value):
            h.diagnostics.append(("number-not-portable", e.key))
    h.props = {} if any(d[0] == "duplicate-key" for d in h.diagnostics) else {e.key: e.value for e in h.entries}
    return h


def _non_portable(v):
    vs = v if isinstance(v, list) else [v]
    for x in vs:
        if isinstance(x, Decimal) and not isinstance(x, bool):
            t = x.normalize() if x != 0 else Decimal(0)
            digits = len(t.as_tuple().digits)
            if digits > 15 or abs(x) > 2 ** 53 or (x != 0 and abs(x) < Decimal("1e-300")) or abs(x) > Decimal("1e300"):
                return True
    return False


def _parse_mapping(lines, h):
    i, n = 0, len(lines)
    while i < n:
        ln = lines[i]
        if _is_blank_or_comment(ln):
            i += 1
            continue
        if ln[:1] in (" ", "\t"):
            raise _Err("unexpected-indent")
        if ln.startswith("? "):
            raise _Err("complex-key")
        if ln.rstrip(" \t") == "...":
            if all(_is_blank_or_comment(x) for x in lines[i + 1:]):
                return                      # YAML document end: Obsidian reads what came before
            raise _Err("document-marker")
        if ln.startswith("---") or ln.startswith("%"):
            raise _Err("document-marker")
        k = _parse_key(ln)
        if not k:
            raise _Err("not-a-key-line")
        key, rest = k
        start = i
        i += 1
        # continuation block: following lines that are blank/comment or indented, or `- ` at column 0
        cont = []
        while i < n:
            nx = lines[i]
            if nx.strip(" \t") == "" or nx[:1] in (" ", "\t") or (nx.startswith("-") and nx[1:2] in ("", " ")):
                cont.append(nx)
                i += 1
            elif nx.lstrip(" ").startswith("#") and cont:
                cont.append(nx)
                i += 1
            else:
                break
        while cont and _is_blank_or_comment(cont[-1]):
            cont.pop()
            i -= 1
        end = i
        if any("\t" in x[:_indent(x) + 1] for x in cont if x.strip(" \t")):
            raise _Err("tab-indent")
        r0 = rest.strip(" \t")
        if r0.startswith("*"):
            name = re.split(r"[ \t,\]}]", r0[1:])[0]
            if name not in h._anchors:
                raise _Err("undefined-alias")
        for x in [rest] + cont:
            for a in re.finditer(r"(?:^|[ \t\[,-])&([^ \t\[\]{},]+)", x):
                h._anchors.add(a.group(1))
        v = _value(rest, cont, h)
        if isinstance(key, KeyText):
            h.diagnostics.append(("key-not-text", key.written))
        h.entries.append(Entry(key, v, start, end))


def _value(rest, cont, h):
    r = rest.strip(" \t")
    body = [x for x in cont]
    content = [x for x in body if not _is_blank_or_comment(x)]
    if r[:1] in "|>" and r:
        return _block_scalar(r, body, 0)
    if r == "" or r.startswith("#"):
        if not content:
            return None
        first = content[0]
        if first.lstrip(" ").startswith("- ") or first.strip(" ") == "-":
            return _block_seq(body)
        if _parse_key(first.strip(" ")) is not None:
            return Unsupported("\n".join(body), "map")
        return _scalar_line(content[0], content[1:])
    if r.startswith("&") or r.startswith("!"):
        j, _ = _node_props(r, 0)
        tail = r[j:].strip(" \t")
        if tail and not tail.startswith("#"):
            _value(tail, cont, h)                        # the node after the properties must be valid
        elif content and (content[0].lstrip(" ").startswith("- ") or _parse_key(content[0].strip(" ")) is None):
            _value("", cont, h)
        return Unsupported("\n".join([rest] + body), "anchor" if r[0] == "&" else "tag")
    if r == "-" and not content:
        if "\t" in rest:
            raise _Err("tab-indent")
        return [None]                                   # Obsidian (yaml): `v: -` is a one-item list
    if content and (content[0].lstrip(" ").startswith("- ")) and not content[0].startswith(" "):
        raise _Err("value-and-sequence")
    return _scalar_line(r, content)


def _block_seq(body):
    lines = [x for x in body if not _is_blank_or_comment(x)]
    ind = _indent(lines[0])
    items, cur = [], None
    for x in lines:
        if _indent(x) == ind and (x[ind:].startswith("- ") or x[ind:].rstrip(" ") == "-"):
            if cur is not None:
                items.append(cur)
            cur = [x[ind + 1:]]
        elif _indent(x) > ind and cur is not None:
            cur.append(x)
        else:
            raise _Err("sequence-indent")
    items.append(cur)
    out = []
    for it in items:
        head, more = it[0].strip(" \t"), it[1:]
        if head == "" and not more:
            out.append(None)
        elif head.startswith("- ") or head == "-" or (_parse_key(head) is not None and not head.startswith(("\"", "'", "["))):
            out.append(Unsupported("\n".join(it), "nested"))
        elif head[:1] in "|>":
            out.append(_block_scalar(head, more, ind + 2))
        elif head[:1] in "&*!{[":
            v = _scalar_line(head, [m for m in more])
            out.append(Unsupported(head, "nested") if isinstance(v, list) else v)
        else:
            out.append(_scalar_line(head, more))
    return out


# ------------------------------------------------------------------ canonical JSON (RFC 8785) and the hash

def es_number(d):
    """ECMAScript Number::toString for an exact decimal (no rounding: > 15 digits keep every digit)."""
    if d == 0:
        return "0"
    sign = "-" if d < 0 else ""
    t = abs(d).normalize().as_tuple()
    s = "".join(map(str, t.digits)).rstrip("0") or "0"
    k = len(s)
    n = t.exponent + len(t.digits)          # value = 0.s × 10^n
    if k <= n <= 21:
        r = s + "0" * (n - k)
    elif 0 < n <= 21:
        r = s[:n] + "." + s[n:]
    elif -6 < n <= 0:
        r = "0." + "0" * (-n) + s
    else:
        e = n - 1
        r = s[0] + ("." + s[1:] if k > 1 else "") + "e" + ("+" if e > 0 else "-") + str(abs(e))
    return sign + r


def _jstr(s):
    out = ['"']
    for c in s:
        o = ord(c)
        if c == '"':
            out.append('\\"')
        elif c == "\\":
            out.append("\\\\")
        elif o < 0x20:
            out.append({8: "\\b", 9: "\\t", 10: "\\n", 12: "\\f", 13: "\\r"}.get(o, "\\u%04x" % o))
        else:
            out.append(c)
    out.append('"')
    return "".join(out)


def canonical_json(v):
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, Decimal):
        return es_number(v)
    if isinstance(v, str):
        return _jstr(v)
    if isinstance(v, list):
        return "[" + ",".join(canonical_json(x) for x in v) + "]"
    if isinstance(v, Unsupported):
        return canonical_json({"$unsupported": "\n".join(x.rstrip(" \t") for x in v.raw.split("\n"))})
    if isinstance(v, dict):         # keys in RFC 8785 order: by UTF-16 code units (PKF 0.11 §7)
        return "{" + ",".join(_jstr(k) + ":" + canonical_json(v[k]) for k in sorted(v, key=lambda k: k.encode("utf-16-be"))) + "}"
    raise TypeError(type(v))


def normalise_body(b):
    b = b.replace("\r\n", "\n").replace("\r", "\n")
    lines = b.split("\n")
    while lines and lines[0].strip(" \t") == "":
        lines.pop(0)
    while lines and lines[-1].strip(" \t") == "":
        lines.pop()
    return "\n".join(lines) + "\n" if lines else ""


def content_hash(text):
    h = parse(text) if isinstance(text, str) else text
    if not h.ok:
        return None
    props = canonical_json(h.props)
    return hashlib.sha256((props + "\n" + normalise_body(h.body)).encode("utf-8")).hexdigest()


def model_hash(props, body):
    return hashlib.sha256((canonical_json(props) + "\n" + normalise_body(body)).encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ writer

def needs_quotes(s):
    """True when a string must be quoted for Obsidian to read it back as that same string (and for the
    header to stay valid YAML 1.2). Mirrors when Obsidian's own stringifyYaml quotes (see run_all.py)."""
    if s == "" or s != s.strip(" \t") or "\n" in s or "\r" in s:
        return True
    if any(ord(c) < 0x20 or 0x7f <= ord(c) <= 0x9f or c in "  ﻿" for c in s):
        return True
    if not isinstance(resolve_plain(s), str):
        return True
    if _INFNAN.match(s) or _INT.match(s) or _FLOAT.match(s):
        return True
    c = s[0]
    if c in _INDICATOR_START or (c in "-?:" and (len(s) == 1 or s[1] in " \t")):
        return True
    if ": " in s or " #" in s or s.endswith(":") or "\t#" in s or ":\t" in s:
        return True
    if s in ("---", "...") or s.startswith(("--- ", "... ")):
        return True
    # YAML 1.1 booleans: Obsidian (YAML 1.2) reads them as text either way, older YAML readers would not
    if s.lower() in ("yes", "no", "on", "off", "y", "n"):
        return True
    return False


def fmt_scalar(v):
    if v is None:
        return ""
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, Decimal):
        if _non_portable(v):
            return _jstr(str(v))          # large numbers are written as quoted text (R42)
        return es_number(v) if not (v == 0 and str(v).startswith("-")) else "0"
    if isinstance(v, str):
        return _jstr(v) if needs_quotes(v) else v
    raise TypeError(type(v))


def fmt_entry(key, v, eol="\n"):
    k = key if not needs_quotes(key) and ":" not in key and "#" not in key else _jstr(key)
    if isinstance(v, list):
        if not v:
            return [f"{k}: []"]
        return [f"{k}:"] + [("  -" + (" " + fmt_scalar(x) if fmt_scalar(x) != "" else "")) for x in v]
    s = fmt_scalar(v)
    return [f"{k}:" + (" " + s if s != "" else "")]


def write(text, set=None, delete=()):
    """Change only the named keys; keep every other byte. New keys go after the last entry of the header;
    a file without a header gets one. Refuses (ValueError) a read-only header (duplicate keys, invalid YAML)."""
    set = set or {}
    h = parse(text)
    if h.read_only:
        raise ValueError("read-only header: %r" % h.diagnostics)
    if not h.present:
        lines = [x for k, v in set.items() for x in fmt_entry(k, v)]
        return "---\n" + "".join(x + "\n" for x in lines) + "---\n" + text
    eol = h.eol
    by_start = {e.start: e for e in h.entries}
    by_key = {e.key: e for e in h.entries}
    tail = [x for k, v in set.items() if k not in by_key for x in fmt_entry(k, v)]
    last = max((e.end for e in h.entries), default=0)
    out, i = [], 0
    while i <= len(h.raw_lines):
        if i == last:
            out += [x + eol for x in tail]
        if i == len(h.raw_lines):
            break
        e = by_start.get(i)
        if e and (e.key in set or e.key in delete):
            if e.key in set:
                out += [x + eol for x in fmt_entry(e.key, set[e.key])]
            i = e.end
            continue
        out.append(h.raw_lines[i])
        i += 1
    return h.pre + "".join(out) + h.post + h.body


# ------------------------------------------------------------------ JSON view of the model (for comparisons)

def to_jsonable(v):
    if isinstance(v, Decimal):
        return {"num": es_number(v)}
    if isinstance(v, list):
        return [to_jsonable(x) for x in v]
    if isinstance(v, Unsupported):
        return {"unsupported": v.why}
    return v
