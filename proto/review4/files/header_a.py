"""R20 implementation A of the PKF Files header grammar and canonical form (GRAMMAR.md H, C, N).

A hand-written line scanner with explicit index arithmetic. Implementation B (header_b.py) was written
separately from GRAMMAR.md alone, as a regex-free table-driven design; diff_headers.py compares both.

API (GRAMMAR.md section R): parse(bytes) -> dict; canonical(header, body) -> str; content_hash;
revision; external_id; canon_claim; record_id (no default claim); name_key.
"""
import base64
import hashlib
import json
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent

WS = " \t"
DIGITS = "0123456789"
ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
HEX = DIGITS + "ABCDEFabcdef"
KEY_FIRST = set("_" + ALPHA)
KEY_REST = set("_-" + ALPHA + DIGITS)
FIRST_KEYS = ("type", "id", "title", "kind", "status")


def is_ctrl(c):
    o = ord(c)
    return o <= 0x08 or 0x0A <= o <= 0x1F or o == 0x7F


class HeaderError(Exception):
    def __init__(self, code, line):
        super().__init__(code)
        self.code, self.line = code, line


# ------------------------------------------------------------------ numbers
def is_number(s):
    i, n = 0, len(s)
    if i < n and s[i] == "-":
        i += 1
    if i >= n or s[i] not in DIGITS:
        return False
    if s[i] == "0":
        i += 1
    else:
        while i < n and s[i] in DIGITS:
            i += 1
    if i < n and s[i] == ".":
        i += 1
        if i >= n or s[i] not in DIGITS:
            return False
        while i < n and s[i] in DIGITS:
            i += 1
    return i == n


def canon_number(s):
    neg = s.startswith("-")
    t = s[1:] if neg else s
    whole, _, frac = t.partition(".")
    frac = frac.rstrip("0")
    out = whole + ("." + frac if frac else "")
    if out == "0":
        return "0"
    return "-" + out if neg else out


# ------------------------------------------------------------------ scalar pieces
def scan_dq(v, i, ln):
    """v[i] == '"'. Returns (string, index after closing quote)."""
    out = []
    i += 1
    n = len(v)
    while True:
        if i >= n:
            raise HeaderError("bad-double-quoted", ln)
        c = v[i]
        if c == '"':
            return "".join(out), i + 1
        if c == "\\":
            if i + 1 >= n:
                raise HeaderError("bad-double-quoted", ln)
            e = v[i + 1]
            simple = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}
            if e in simple:
                out.append(simple[e])
                i += 2
                continue
            if e == "u":
                h = v[i + 2:i + 6]
                if len(h) < 4 or any(x not in HEX for x in h):
                    raise HeaderError("bad-double-quoted", ln)
                cp = int(h, 16)
                if 0xD800 <= cp <= 0xDBFF:
                    h2 = v[i + 8:i + 12]
                    if (v[i + 6:i + 8] == "\\u" and len(h2) == 4 and all(x in HEX for x in h2)
                            and 0xDC00 <= int(h2, 16) <= 0xDFFF):
                        out.append(chr(0x10000 + ((cp - 0xD800) << 10) + (int(h2, 16) - 0xDC00)))
                        i += 12
                        continue
                    raise HeaderError("lone-surrogate", ln)
                if 0xDC00 <= cp <= 0xDFFF:
                    raise HeaderError("lone-surrogate", ln)
                out.append(chr(cp))
                i += 6
                continue
            raise HeaderError("bad-double-quoted", ln)
        # CTRL characters were rejected for the whole line already; TAB is allowed raw
        out.append(c)
        i += 1


def scan_sq(v, i, ln):
    out = []
    i += 1
    n = len(v)
    while True:
        if i >= n:
            raise HeaderError("bad-single-quoted", ln)
        c = v[i]
        if c == "'":
            if i + 1 < n and v[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            return "".join(out), i + 1
        out.append(c)
        i += 1


def match_wiki(v, i):
    """WIKI at v[i:]; returns index after ']]' or -1."""
    if v[i:i + 2] != "[[":
        return -1
    j = i + 2
    n = len(v)
    while j < n and v[j] not in "[],":
        j += 1
    if j == i + 2 or v[j:j + 2] != "]]":
        return -1
    return j + 2


def is_tail(v, i):
    """TAIL = WS* END / WS+ '#' ..."""
    j = i
    while j < len(v) and v[j] in WS:
        j += 1
    if j == len(v):
        return True
    return v[j] == "#" and j > i


def plain_text(v):
    """Text up to the first '#' preceded by WS, trailing WS removed."""
    for k in range(1, len(v)):
        if v[k] == "#" and v[k - 1] in WS:
            return v[:k].rstrip(WS)
    return v.rstrip(WS)


def type_plain(s, ln, flow=False):
    bad_first = "{}[],&*!|>%@`" + ("#" if flow else "")
    if s[0] in bad_first:
        raise HeaderError("not-flat-scalar", ln)
    if s in ("-", "?", ":") or (len(s) > 1 and s[0] in "-?:" and s[1] in WS):
        raise HeaderError("not-flat-scalar", ln)
    if s.endswith(":"):
        raise HeaderError("not-flat-scalar", ln)
    for k in range(len(s) - 1):
        if s[k] == ":" and s[k + 1] in WS:
            raise HeaderError("not-flat-scalar", ln)
    if s in ("~", "null", "Null", "NULL"):
        return ["null"]
    if s in ("true", "True", "TRUE"):
        return ["b", True]
    if s in ("false", "False", "FALSE"):
        return ["b", False]
    if is_number(s):
        return ["n", canon_number(s)]
    return ["s", s]


def scan_flow(v, ln):
    """v[0] == '['. Returns list of values."""
    items = []
    i, n = 1, len(v)
    since_comma = False      # an item seen since the last ',' or '['
    seen_comma = False
    while True:
        while i < n and v[i] in WS:
            i += 1
        if i >= n:
            raise HeaderError("unclosed-list", ln)
        c = v[i]
        if c == "]":
            if seen_comma and not since_comma and not items:
                raise HeaderError("empty-list-item", ln)
            i += 1
            break
        if c == ",":
            if not since_comma:
                raise HeaderError("empty-list-item", ln)
            since_comma = False
            seen_comma = True
            i += 1
            continue
        if since_comma:
            # two items without a comma cannot happen: an item is always followed by , or ] checks
            raise AssertionError("unreachable")
        if c in "\"'" or (c == "[" and match_wiki(v, i) >= 0):
            if c == '"':
                val, i = scan_dq(v, i, ln)
            elif c == "'":
                val, i = scan_sq(v, i, ln)
            else:
                j = match_wiki(v, i)
                val, i = v[i:j], j
            items.append(["s", val])
            since_comma = True
            k = i
            while k < n and v[k] in WS:
                k += 1
            if k >= n:
                raise HeaderError("unclosed-list", ln)
            if v[k] in ",]":
                i = k
                continue
            if v[k] == "#" and k > i:
                raise HeaderError("comment-in-flow-list", ln)
            raise HeaderError("text-after-quoted", ln)
        if c in "[{}":
            raise HeaderError("nested-list", ln)
        # plain item
        start = i
        while i < n:
            ch = v[i]
            if ch in ",][{}":
                break
            if ch == "#" and i > 0 and v[i - 1] in WS:
                break
            i += 1
        if i >= n:
            raise HeaderError("unclosed-list", ln)
        if v[i] in "[{}":
            raise HeaderError("nested-list", ln)
        if v[i] == "#":
            raise HeaderError("comment-in-flow-list", ln)
        s = v[start:i].rstrip(WS)
        val = type_plain(s, ln, flow=True)
        if val[0] == "null":
            raise HeaderError("null-list-item", ln)
        items.append(val)
        since_comma = True
    if not is_tail(v, i):
        raise HeaderError("text-after-list", ln)
    return items


def scan_value(v, ln, ctx):
    """ctx 'key' or 'item'. Returns a value, or None for form E."""
    if v == "" or v[0] == "#":
        if ctx == "item":
            raise HeaderError("null-list-item", ln)
        return None
    c = v[0]
    if c == '"' or c == "'":
        s, i = (scan_dq if c == '"' else scan_sq)(v, 0, ln)
        if not is_tail(v, i):
            raise HeaderError("text-after-quoted", ln)
        return ["s", s]
    if v.startswith("[["):
        j = match_wiki(v, 0)
        if j >= 0 and is_tail(v, j):
            return ["s", v[:j]]
    if c == "[":
        if ctx == "item":
            raise HeaderError("nested-list", ln)
        return ["list", scan_flow(v, ln)]
    val = type_plain(plain_text(v), ln)
    if ctx == "item" and val[0] == "null":
        raise HeaderError("null-list-item", ln)
    return val


# ------------------------------------------------------------------ document
def split_lines(text):
    """[(content, terminated)]"""
    out = []
    parts = text.split("\n")
    for k, p in enumerate(parts):
        last = k == len(parts) - 1
        if last:
            if p != "":
                out.append((p, False))
        else:
            out.append((p[:-1] if p.endswith("\r") else p, True))
    return out


def parse(data):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return {"ok": False, "code": "encoding", "line": -1}
    if text.startswith("﻿"):
        text = text[1:]
    lines = split_lines(text)
    if not lines or lines[0] != ("---", True):
        return {"ok": False, "code": "no-header", "line": -1}
    close = None
    for k in range(1, len(lines)):
        if lines[k][0] == "---":
            close = k
            break
    if close is None:
        return {"ok": False, "code": "unclosed-header", "line": -1}
    # body = text after the closer's terminator
    pos = 0
    for k in range(close + 1):
        nl = text.find("\n", pos)
        pos = len(text) if nl < 0 else nl + 1
    body = text[pos:] if lines[close][1] else ""
    try:
        header = parse_lines(lines[1:close])
    except HeaderError as e:
        return {"ok": False, "code": e.code, "line": e.line}
    return {"ok": True, "header": header, "body": body}


def parse_lines(lines):
    header = []
    seen = set()
    open_list = None             # the [key, value] entry whose block list is open
    for idx, (ln, _) in enumerate(lines, start=1):
        if any(is_ctrl(c) for c in ln):
            raise HeaderError("control-char", idx)
        stripped = ln.lstrip(WS)
        if stripped == "":
            continue
        if stripped[0] == "#":
            continue
        if stripped[0] == "-" and (len(stripped) == 1 or stripped[1] in WS):
            if open_list is None:
                raise HeaderError("stray-line", idx)
            v = stripped[1:].lstrip(WS)
            val = scan_value(v, idx, "item")
            if open_list[1] == ["null"]:
                open_list[1] = ["list", []]
            open_list[1][1].append(val)
            continue
        if ln[0] in WS:
            raise HeaderError("stray-line", idx)
        k = 0
        if ln[0] not in KEY_FIRST:
            raise HeaderError("bad-key-line", idx)
        while k < len(ln) and ln[k] in KEY_REST:
            k += 1
        if k >= len(ln) or ln[k] != ":" or (k + 1 < len(ln) and ln[k + 1] not in WS):
            raise HeaderError("bad-key-line", idx)
        key = ln[:k]
        if key in seen:
            raise HeaderError("duplicate-key", idx)
        seen.add(key)
        v = ln[k + 1:].lstrip(WS)
        val = scan_value(v, idx, "key")
        entry = [key, ["null"] if val is None else val]
        header.append(entry)
        open_list = entry if val is None else None
    return header


# ------------------------------------------------------------------ canonical form
QCHARS = set(chr(c) for c in range(0x20)) | {"\x7f"} | set(chr(c) for c in range(0x80, 0xA0)) | {
    " ", " ", "﻿", "￾", "￿"}
EDGE = set("\t   ᠎  　") | set(chr(c) for c in range(0x2000, 0x200B))
SPECIAL = set(":#[]{},&*!|>'\"%@`")
WORDS = {"true", "false", "yes", "no", "on", "off", "y", "n", "null", "=", "<<"}
ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def _digits(s, a, b):
    return all(c in DIGITS for c in s[a:b]) and len(s) >= b


def is_date(s):
    return len(s) == 10 and _digits(s, 0, 4) and s[4] == "-" and _digits(s, 5, 7) and s[7] == "-" and _digits(s, 8, 10)


def is_datetime(s):
    if len(s) < 16 or not is_date(s[:10]) or s[10] != "T":
        return False
    if not (_digits(s, 11, 13) and s[13] == ":" and _digits(s, 14, 16)):
        return False
    i = 16
    if i < len(s) and s[i] == ":":
        if not _digits(s, i + 1, i + 3):
            return False
        i += 3
        if i < len(s) and s[i] == ".":
            j = i + 1
            while j < len(s) and s[j] in DIGITS:
                j += 1
            if j == i + 1:
                return False
            i = j
    if i == len(s):
        return True
    if s[i] == "Z":
        return i + 1 == len(s)
    if s[i] in "+-":
        return len(s) == i + 6 and _digits(s, i + 1, i + 3) and s[i + 3] == ":" and _digits(s, i + 4, i + 6)
    return False


def bare(s):
    if s == "" or any(c in QCHARS for c in s) or s[0] in EDGE or s[-1] in EDGE:
        return False
    if is_date(s) or is_datetime(s):
        return True
    if any(c in SPECIAL for c in s):
        return False
    if s[0] in DIGITS or s[0] in "-?+.~":
        return False
    return s.translate(ASCII_LOWER) not in WORDS


def quote(s):
    out = ['"']
    for c in s:
        if c == '"':
            out.append('\\"')
        elif c == "\\":
            out.append("\\\\")
        elif c == "\b":
            out.append("\\b")
        elif c == "\f":
            out.append("\\f")
        elif c == "\n":
            out.append("\\n")
        elif c == "\r":
            out.append("\\r")
        elif c == "\t":
            out.append("\\t")
        elif c in QCHARS:
            out.append("\\u%04x" % ord(c))
        else:
            out.append(c)
    out.append('"')
    return "".join(out)


def render(v):
    t = v[0]
    if t == "null":
        return ""
    if t == "b":
        return "true" if v[1] else "false"
    if t == "n":
        return canon_number(v[1])
    if t == "s":
        return v[1] if bare(v[1]) else quote(v[1])
    if t == "list":
        return "[" + ", ".join(render(x) for x in v[1]) + "]"
    raise ValueError(v)


def canon_body(body):
    lines = body.replace("\r\n", "\n").replace("\r", "\n").split("\n")     # amendment A1
    blank = lambda x: x.strip(WS) == ""  # noqa: E731
    a, b = 0, len(lines)
    while a < b and blank(lines[a]):
        a += 1
    while b > a and blank(lines[b - 1]):
        b -= 1
    return "\n".join(lines[a:b]) + "\n" if b > a else ""


def canonical(header, body):
    d = {k: v for k, v in header}
    keys = [k for k in FIRST_KEYS if k in d] + sorted(k for k in d if k not in FIRST_KEYS)
    out = ["---"]
    for k in keys:
        r = render(d[k])
        out.append(k + ":" + (" " + r if r != "" else ""))
    out.append("---")
    b = canon_body(body)
    return "\n".join(out) + "\n" + ("\n" + b if b else "")


def content_hash(canonical_text):
    return hashlib.sha256(canonical_text.encode("utf-8")).hexdigest()


def revision(slug, chash):
    return hashlib.sha256((unicodedata.normalize("NFC", slug) + "\n" + chash).encode("utf-8")).hexdigest()


SYS_CHARS = set(ALPHA + DIGITS + ".+_-")


class ExternalIdError(ValueError):
    pass


def canon_claim(claim):
    """The claiming pair, named by the connector at ingestion (there is no default: tables4 / PKF 0.8,
    `claim-required`). system = [A-Za-z0-9][A-Za-z0-9.+_-]{0,63}, ASCII-lowercased; id = 1..1024 UTF-8
    bytes, byte-exact, no U+0000. Anything else is bad-external-id."""
    system, sep, ext = claim.partition(":")
    if (not sep or not system or len(system) > 64 or system[0] not in ALPHA + DIGITS
            or any(c not in SYS_CHARS for c in system)):
        raise ExternalIdError("bad-external-id")
    if not ext or len(ext.encode("utf-8")) > 1024 or "\x00" in ext:
        raise ExternalIdError("bad-external-id")
    return system.translate(ASCII_LOWER) + ":" + ext


def external_id(vault_id, claim):
    if not vault_id or "\x00" in vault_id:
        raise ExternalIdError("bad-vault-id")
    c = canon_claim(claim)
    h = hashlib.sha256(b"pkf-external-id/1\x00" + vault_id.encode("utf-8") + b"\x00" + c.encode("utf-8")).digest()
    return "pk_" + base64.b32encode(h).decode("ascii").lower()[:20]


def record_id(vault_id, external_ids=(), claim=None, explicit_id=None):
    """The id a new record gets at ingestion (same order as proto/review4/tables/tables8.py):
    explicit id > named claim (bad-vault-id / bad-external-id, every pair valid, claim among them:
    claim-not-in-external-ids) > external_ids without a claim: claim-required > a fresh random id
    ("minted"). Returns the id, "minted", or raises ExternalIdError(code)."""
    if explicit_id is not None:
        return explicit_id
    if claim is not None:
        rid = external_id(vault_id, claim)
        canon = [canon_claim(x) for x in external_ids]
        if canon_claim(claim) not in canon:
            raise ExternalIdError("claim-not-in-external-ids")
        return rid
    if external_ids:
        for x in external_ids:
            canon_claim(x)
        raise ExternalIdError("claim-required")
    return "minted"


# ------------------------------------------------------------------ names
_FOLD = None


def fold(s):
    global _FOLD
    if _FOLD is None:
        _FOLD = json.loads((HERE / "legacy" / "casefold_pinned.json").read_text(encoding="utf-8"))["fold"]
    return "".join(_FOLD.get(c, c) for c in s)


def name_key(s):
    return unicodedata.normalize("NFC", fold(unicodedata.normalize("NFD", s)))


def model_to_json(res):
    return json.dumps(res, ensure_ascii=False, sort_keys=True)
