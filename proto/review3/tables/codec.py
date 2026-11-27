"""PKF 0.4 core codec: the header grammar, the record model, the canonical form and its hashes.

Everything here is a pure function of the bytes. Nothing reads a type contract, so editing a contract
can never change a record's hash, and two implementations agree byte for byte (see vectors/).

Record model: header = ordered {key: value}; value = string | number | boolean | null | list of
scalars. Numbers are exact decimals (never binary floats). Dates and datetimes are strings whose
text has the date form; a contract's `date` datatype validates that form.

Characters (PKF 0.4 §6.1), so that no result depends on a Unicode version or a language's regex flavour:
whitespace is space and tab only; digits are 0-9; case-insensitive matching is ASCII; a raw control
character (other than tab) in a header line is an error; an escape that yields a lone surrogate is an error.
"""
import hashlib
import json
import re
from decimal import Decimal

FIRST = ("type", "id", "title", "kind", "status")
KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")
NUMBER = re.compile(r"^-?(0|[1-9][0-9]*)(\.[0-9]+)?$")
DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
DATETIME = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(:[0-9]{2}(\.[0-9]+)?)?(Z|[+-][0-9]{2}:[0-9]{2})?$")
# bare text that some YAML reader would take for something other than a string
YAMLISH = re.compile(r"^([-+]?(\.[0-9]+|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?|0x[0-9a-fA-F]+|0o[0-7]+|[-+]?\.(inf|Inf|INF)"
                     r"|\.(nan|NaN|NAN)|(true|false|yes|no|on|off|y|n|null)|~)$", re.I | re.A)
SPECIAL = set(":#[]{},&*!|>'\"%@`")
WS = " \t"
CONTROL = re.compile(r"[\x00-\x08\x0a-\x1f\x7f]")
ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


class CodecError(ValueError):
    pass


# ---------------------------------------------------------------- numbers
def canon_number(text):
    """Exact decimal text: no exponent, no trailing fractional zeros, no negative zero."""
    if not NUMBER.match(text):
        raise CodecError(f"not a PKF number: {text!r}")
    neg = text.startswith("-")
    t = text[1:] if neg else text
    whole, _, frac = t.partition(".")
    frac = frac.rstrip("0")
    out = whole + ("." + frac if frac else "")
    return "0" if out == "0" else ("-" + out if neg else out)


class Num(str):
    """A number, kept as its canonical decimal text."""
    def __new__(cls, text):
        return str.__new__(cls, canon_number(text))


# ---------------------------------------------------------------- reading
def scalar(raw):
    s = raw.strip(WS)
    if s.startswith('"'):
        try:
            v, end = json.JSONDecoder().raw_decode(s)
        except json.JSONDecodeError as e:
            raise CodecError(f"bad double-quoted string: {s}") from e
        if s[end:].strip(WS) and not s[end:].strip(WS).startswith("#"):
            raise CodecError(f"text after string: {s}")
        if any(0xD800 <= ord(c) <= 0xDFFF for c in v):
            raise CodecError(f"lone surrogate in string: {s}")
        return v
    if s.startswith("'"):
        m = re.match(r"^'((?:[^']|'')*)'[ \t]*(#.*)?$", s)
        if not m:
            raise CodecError(f"bad single-quoted string: {s}")
        return m.group(1).replace("''", "'")
    if " #" in s:
        s = s.split(" #", 1)[0].rstrip(WS)
    if s.startswith("[[") and s.endswith("]]") and "," not in s:
        return s                                   # a bare wikilink: read as the string
    if s in ("", "~", "null", "Null", "NULL"):
        return None
    if s in ("true", "True", "TRUE"):
        return True
    if s in ("false", "False", "FALSE"):
        return False
    if NUMBER.match(s):
        return Num(s)
    if s[:1] in "[{&*!|>%@`" or s.startswith(("- ", "? ")) or ": " in s:
        raise CodecError(f"not a flat scalar: {s}")
    return s


def flow_items(inner):
    items, cur, q, i = [], "", None, 0
    while i < len(inner):
        ch = inner[i]
        if q == '"':
            cur += ch
            if ch == "\\":
                if i + 1 >= len(inner):
                    raise CodecError("unterminated string in a list")
                cur += inner[i + 1]
                i += 1
            elif ch == '"':
                q = None
        elif q == "'":
            cur += ch
            if ch == "'":
                q = None
        elif ch in "\"'":
            q, cur = ch, cur + ch
        elif ch == ",":
            items.append(cur)
            cur = ""
        elif ch in "[]{}":
            raise CodecError("nested structure in a list")
        else:
            cur += ch
        i += 1
    if q:
        raise CodecError("unterminated string in a list")
    if cur.strip(WS) or items:
        items.append(cur)
    out = []
    for it in items:
        if not it.strip(WS):
            raise CodecError("empty list item")
        v = scalar(it)
        if v is None:
            raise CodecError("null list item")
        out.append(v)
    return out


def parse(data):
    """bytes or str -> (header, body). Raises CodecError for anything outside the grammar."""
    text = data.decode("utf-8") if isinstance(data, bytes) else data
    text = (text[1:] if text.startswith("﻿") else text).replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise CodecError("no header")
    lines = text.split("\n")
    try:
        end = lines.index("---", 1)
    except ValueError:
        raise CodecError("header not closed") from None
    header, key = {}, None
    for ln in lines[1:end]:
        if CONTROL.search(ln):
            raise CodecError(f"control character in a header line: {ln!r}")
        if not ln.strip(WS) or ln.lstrip(WS).startswith("#"):
            continue
        if ln.startswith((" ", "\t")):
            m = re.match(r"^[ \t]+- (.*)$", ln)
            if not m or key is None or not isinstance(header[key], list):
                raise CodecError(f"nested or stray line: {ln!r}")
            v = scalar(m.group(1))
            if v is None:
                raise CodecError("null list item")
            header[key].append(v)
            continue
        k, sep, rest = ln.partition(":")
        if not sep or not KEY.match(k):
            raise CodecError(f"bad key line: {ln!r}")
        if k in header:
            raise CodecError(f"duplicate key: {k}")
        rest = rest.strip(WS)
        if rest.startswith("[") and not (rest.startswith("[[") and rest.endswith("]]") and "," not in rest):
            if not rest.endswith("]"):
                raise CodecError(f"unclosed list: {k}")
            header[k] = flow_items(rest[1:-1])
            key = k
        elif rest == "":
            header[k] = []                         # becomes null if no block items follow
            key = k
        else:
            header[k] = scalar(rest)
            key = k
    for k, v in header.items():                    # `key:` with no items is null, not an empty list
        if v == [] and not re.search(rf"(?m)^{re.escape(k)}:[ \t]*\[[ \t]*\]", "\n".join(lines[1:end])):
            header[k] = None
    return header, "\n".join(lines[end + 1:])


# ---------------------------------------------------------------- writing
def bare_ok(s):
    if s == "" or s != s.strip(WS) or any(ord(c) < 32 or c == "\x7f" for c in s):
        return False
    if DATE.match(s) or DATETIME.match(s):
        return True
    if any(c in SPECIAL for c in s) or s[0] in "-?" or YAMLISH.match(s):
        return False
    return True


def render(v):
    if v is None:
        return ""
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, Num):
        return str(v)
    if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool):
        return canon_number(format(Decimal(str(v)), "f"))
    if isinstance(v, str):
        return v if bare_ok(v) else json.dumps(v, ensure_ascii=False).replace("\x7f", "\\u007f")
    raise CodecError(f"unsupported value {v!r}")


def ordered_keys(header):
    return [k for k in FIRST if k in header] + sorted(k for k in header if k not in FIRST)


def canon_body(body):
    body = body.replace("\r\n", "\n").lstrip("\n").rstrip("\n")
    return body + "\n" if body else ""


def canonical(header, body):
    """The one byte form of a record (as str). Contract-independent."""
    out = ["---"]
    for k in ordered_keys(header):
        v = header[k]
        if isinstance(v, list):
            out.append(f"{k}: [{', '.join(render(x) for x in v)}]")
        else:
            r = render(v)
            out.append(f"{k}:" + (f" {r}" if r != "" else ""))
    out.append("---")
    b = canon_body(body)
    return "\n".join(out) + "\n" + ("\n" + b if b else "")


def content_hash(header, body):
    return hashlib.sha256(canonical(header, body).encode("utf-8")).hexdigest()


def revision(slug, header, body):
    """Changes when the content OR the name changes; what concurrency checks compare."""
    return hashlib.sha256(f"{slug.translate(ASCII_LOWER)}\n{content_hash(header, body)}".encode()).hexdigest()


# ---------------------------------------------------------------- the row form (table encoding)
def to_json(header):
    """Header as JSON in canonical key order, numbers as exact JSON numbers."""
    def j(v):
        if isinstance(v, list):
            return "[" + ",".join(j(x) for x in v) + "]"
        if v is None:
            return "null"
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, Num):
            return str(v)
        return json.dumps(v, ensure_ascii=False)
    return "{" + ",".join(json.dumps(k) + ":" + j(header[k]) for k in ordered_keys(header)) + "}"


def from_json(text):
    def num(s):
        return Num(canon_number(format(Decimal(s), "f")) if ("e" in s or "E" in s) else s)
    return json.loads(text, parse_int=num, parse_float=num)
