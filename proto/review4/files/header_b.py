"""PKF header codec, implementation B (GRAMMAR.md sections H, C, N).

Structure
---------
No regular expressions.  The code is built from three layers:

1. a character-class TABLE (one bitmask per ASCII code point; every non-ASCII
   code point has class 0, i.e. it is an ordinary CHAR);
2. a tiny recogniser-combinator library (``ch``, ``lit``, ``cls``, ``seq``,
   ``alt``, ``star``, ``plus``, ``opt``, ``eoi``...).  A recogniser is a function
   ``(text, pos) -> new_pos`` returning -1 for "no match"; the PEG fragments of
   GRAMMAR.md (KEY, WIKI, TAIL, NUMBER, DATE, DATETIME) are written with them;
3. explicit state machines: the line classifier is a list of (class, predicate)
   rows tried in order, and the header-level behaviour is a TRANSITION table
   keyed by (state, line class).  Quoted scalars and flow lists are small
   hand-written automata that raise ``HeaderError(code)`` on the first problem.

SPEC GAPS (choices made where GRAMMAR.md is silent or ambiguous)
----------------------------------------------------------------
G-H1  ``parse`` returns the body exactly as it appears after the closer's
      terminator (raw, not C4-normalised); R only says ``"body": str``.
G-H2  A high-surrogate escape ``\\uD800``-``\\uDBFF`` whose next six characters are
      not ``\\u`` + a low surrogate is ``lone-surrogate`` even when what follows is
      itself a malformed escape (``"\\uD800\\uZZ"``) or the end of the line
      (``"\\uD800``): the problem is met at the high escape, which is scanned
      first.  (H5 "first problem decides" could also be read as "the next escape
      must first be parsed", giving ``bad-double-quoted``.)
G-H3  H6 "after a Q, S or W item ... '#' (after WS)": a ``#`` directly after the
      closing quote/brackets (no WS) is ``text-after-quoted``; for a W item the
      error code is also ``text-after-quoted`` (H6 names no W-specific code).
G-H4  H6 plain item: "'#' preceded by WS" is tested on the character just before
      the ``#`` in the line, so ``[ #a]`` and ``[a, #b]`` are
      ``comment-in-flow-list``; ``[#a]`` / ``[a,#b]`` are ``not-flat-scalar``
      (amendment A2, P check 1 for flow-list items).
G-H5  The ']' branch "previous token was ',' and no item preceded it" is
      unreachable: the ',' branch already reports ``[,]`` as ``empty-list-item``.
G-H6  ``canonical`` re-canonicalises number text it is given (C2 rules) and
      accepts value tags as lists or tuples; a value with an unknown tag raises
      ValueError.  The canonical form is defined only for valid models; no check
      that strings are free of lone surrogates etc. is done.
G-H7  C1 does not say what a duplicate key in the ``header`` argument of
      ``canonical`` means; both lines are emitted in sorted order (stable).
G-H8  (PKF 0.8: no default claim; ``default_claim`` removed.)  ``external_id``
      takes the raw claim and canonicalises it itself.  A vault id or id that
      cannot be encoded as UTF-8 (lone surrogates), or an argument that is not
      a ``str``, is also ``ValueError("bad-external-id")``; a vault id that is
      not a ``str`` or cannot be encoded is ``ValueError("bad-vault-id")``.  ``canon_claim``
      remains as a helper (raw ``"system:id"`` string or ``[system, id]`` pair)
      with the same validation.
G-H9  ``revision`` NFC-normalises the slug but not the content hash (which is
      ASCII anyway); the slug "as written" is not otherwise validated.
G-H10 name_key: characters absent from the pinned table fold to themselves; the
      pinned map is applied per code point after NFD (no iteration until fixed
      point; a single pass is what "fold" means for full case folding).
"""

import base64
import hashlib
import json
import os
import unicodedata

# ---------------------------------------------------------------------------
# 1. character-class table
# ---------------------------------------------------------------------------

C_WS = 1 << 0
C_DIGIT = 1 << 1
C_ALPHA = 1 << 2
C_CTRL = 1 << 3
C_HEX = 1 << 4
C_KEY0 = 1 << 5      # '_' / ALPHA
C_KEY = 1 << 6       # '_' / '-' / ALPHA / DIGIT
C_IND = 1 << 7       # P check 1: { } [ ] , & * ! | > % @ `
C_BAREBAD = 1 << 8   # BARE clause 5 characters
C_D19 = 1 << 9       # '1'..'9'
C_BARE0 = 1 << 10    # BARE clause 5 forbidden first characters - ? + . ~ (plus DIGIT)

TABLE = [0] * 128


def _build_table():
    for o in range(128):
        c = chr(o)
        m = 0
        if c in " \t":
            m |= C_WS
        if "0" <= c <= "9":
            m |= C_DIGIT | C_HEX | C_KEY | C_BARE0
            if c != "0":
                m |= C_D19
        if "A" <= c <= "Z" or "a" <= c <= "z":
            m |= C_ALPHA | C_KEY0 | C_KEY
        if "A" <= c <= "F" or "a" <= c <= "f":
            m |= C_HEX
        if c == "_":
            m |= C_KEY0 | C_KEY
        if c == "-":
            m |= C_KEY
        if (o <= 0x08) or (0x0A <= o <= 0x1F) or o == 0x7F:
            m |= C_CTRL
        if c in "{}[],&*!|>%@`":
            m |= C_IND
        if c in ":#[]{},&*!|>'\"%@`":
            m |= C_BAREBAD
        if c in "-?+.~":
            m |= C_BARE0
        TABLE[o] = m


_build_table()


def klass(c):
    o = ord(c)
    return TABLE[o] if o < 128 else 0


def is_(c, mask):
    return bool(klass(c) & mask)


# ---------------------------------------------------------------------------
# 2. recogniser combinators: p(text, pos) -> new pos, or -1
# ---------------------------------------------------------------------------

def ch(c):
    def p(s, i):
        return i + 1 if i < len(s) and s[i] == c else -1
    return p


def lit(t):
    def p(s, i):
        return i + len(t) if s.startswith(t, i) else -1
    return p


def cls(mask):
    def p(s, i):
        return i + 1 if i < len(s) and klass(s[i]) & mask else -1
    return p


def char_not(chars):
    """Any non-CTRL CHAR that is not in ``chars``."""
    def p(s, i):
        if i < len(s) and s[i] not in chars and not klass(s[i]) & C_CTRL:
            return i + 1
        return -1
    return p


ANY = char_not("")


def seq(*ps):
    def p(s, i):
        for q in ps:
            i = q(s, i)
            if i < 0:
                return -1
        return i
    return p


def alt(*ps):
    def p(s, i):
        for q in ps:
            j = q(s, i)
            if j >= 0:
                return j
        return -1
    return p


def star(q):
    def p(s, i):
        while True:
            j = q(s, i)
            if j < 0 or j == i:
                return i
            i = j
    return p


def plus(q):
    return seq(q, star(q))


def opt(q):
    return alt(q, lambda s, i: i)


def rep(q, n):
    return seq(*([q] * n))


def eoi(s, i):
    return i if i == len(s) else -1


# grammar fragments ---------------------------------------------------------

WS = cls(C_WS)
DIGIT = cls(C_DIGIT)
D2 = rep(DIGIT, 2)
KEY = seq(cls(C_KEY0), star(cls(C_KEY)))
WIKI = seq(lit("[["), plus(char_not("[],")), lit("]]"))
TAIL = alt(seq(star(WS), eoi), seq(plus(WS), ch("#"), star(ANY), eoi))
NUMBER = seq(opt(ch("-")), alt(ch("0"), seq(cls(C_D19), star(DIGIT))),
             opt(seq(ch("."), plus(DIGIT))), eoi)
DATE_ = seq(rep(DIGIT, 4), ch("-"), D2, ch("-"), D2)
DATE = seq(DATE_, eoi)
DATETIME = seq(DATE_, ch("T"), D2, ch(":"), D2,
               opt(seq(ch(":"), D2, opt(seq(ch("."), plus(DIGIT))))),
               opt(alt(ch("Z"), seq(alt(ch("+"), ch("-")), D2, ch(":"), D2))),
               eoi)
ITEM_HEAD = seq(star(WS), ch("-"), alt(WS, eoi))


def matches(p, s, i=0):
    return p(s, i) >= 0


def skip_ws(s, i):
    return star(WS)(s, i)


# ---------------------------------------------------------------------------
# errors
# ---------------------------------------------------------------------------

class HeaderError(Exception):
    def __init__(self, code):
        Exception.__init__(self, code)
        self.code = code


def _err(code, line):
    return {"ok": False, "code": code, "line": line}


# ---------------------------------------------------------------------------
# scalar automata
# ---------------------------------------------------------------------------

_SIMPLE_ESC = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f",
               "n": "\n", "r": "\r", "t": "\t"}


def _hex4(s, i):
    if i + 4 > len(s):
        return None
    v = 0
    for c in s[i:i + 4]:
        if not is_(c, C_HEX):
            return None
        v = v * 16 + int(c, 16)
    return v


def scan_dq(s, i):
    """s[i] == '"'.  Returns (text, index after closing quote)."""
    j = i + 1
    out = []
    n = len(s)
    while True:
        if j >= n:
            raise HeaderError("bad-double-quoted")
        c = s[j]
        if c == '"':
            return "".join(out), j + 1
        if c == "\\":
            if j + 1 >= n:
                raise HeaderError("bad-double-quoted")
            e = s[j + 1]
            if e in _SIMPLE_ESC:
                out.append(_SIMPLE_ESC[e])
                j += 2
                continue
            if e != "u":
                raise HeaderError("bad-double-quoted")
            h = _hex4(s, j + 2)
            if h is None:
                raise HeaderError("bad-double-quoted")
            if 0xD800 <= h <= 0xDBFF:
                lo = _hex4(s, j + 8) if s.startswith("\\u", j + 6) else None
                if lo is None or not (0xDC00 <= lo <= 0xDFFF):
                    raise HeaderError("lone-surrogate")
                out.append(chr(0x10000 + ((h - 0xD800) << 10) + (lo - 0xDC00)))
                j += 12
                continue
            if 0xDC00 <= h <= 0xDFFF:
                raise HeaderError("lone-surrogate")
            out.append(chr(h))
            j += 6
            continue
        # CTRL cannot occur here: the line was checked for control-char first.
        out.append(c)
        j += 1


def scan_sq(s, i):
    j = i + 1
    out = []
    n = len(s)
    while True:
        if j >= n:
            raise HeaderError("bad-single-quoted")
        c = s[j]
        if c == "'":
            if j + 1 < n and s[j + 1] == "'":
                out.append("'")
                j += 2
                continue
            return "".join(out), j + 1
        out.append(c)
        j += 1


def canon_number(t):
    neg = t.startswith("-")
    if neg or t.startswith("+"):
        t = t[1:]
    if "." in t:
        ip, fp = t.split(".", 1)
        fp = fp.rstrip("0")
        t = ip + ("." + fp if fp else "")
    ip = t.split(".", 1)[0]
    stripped = ip.lstrip("0") or "0"
    t = stripped + t[len(ip):]
    if t == "0":
        neg = False
    return ("-" if neg else "") + t


_NULLS = ("~", "null", "Null", "NULL")
_TRUES = ("true", "True", "TRUE")
_FALSES = ("false", "False", "FALSE")


def plain_checks(s, flow=False):
    """P checks 1-4 on a non-empty plain text; returns a model value.
    ``flow``: a flow-list item, where a first ``#`` is also rejected (A2)."""
    if klass(s[0]) & C_IND or (flow and s[0] == "#"):
        raise HeaderError("not-flat-scalar")
    if s in ("-", "?", ":") or (s[0] in "-?:" and len(s) > 1 and is_(s[1], C_WS)):
        raise HeaderError("not-flat-scalar")
    for k, c in enumerate(s):
        if c == ":" and (k + 1 == len(s) or is_(s[k + 1], C_WS)):
            raise HeaderError("not-flat-scalar")
    if s in _NULLS:
        return ["null"]
    if s in _TRUES:
        return ["b", True]
    if s in _FALSES:
        return ["b", False]
    if matches(NUMBER, s):
        return ["n", canon_number(s)]
    return ["s", s]


def plain_text(v):
    """Text up to the first '#' preceded by WS, trailing WS removed."""
    k = 0
    while k < len(v):
        if v[k] == "#" and k > 0 and is_(v[k - 1], C_WS):
            break
        k += 1
    return v[:k].rstrip(" \t")


def _item_scalar(val):
    if val[0] == "null":
        raise HeaderError("null-list-item")
    return val


# ---------------------------------------------------------------------------
# flow-list automaton (H6)
# ---------------------------------------------------------------------------

def scan_flow(v):
    n = len(v)
    j = 1
    items = []
    prev = "["          # last token: '[' | ',' | 'item'

    def after_quoted(j):
        j = skip_ws(v, j)
        if j >= n:
            raise HeaderError("unclosed-list")
        c = v[j]
        if c in ",]":
            return j
        if c == "#" and is_(v[j - 1], C_WS):
            raise HeaderError("comment-in-flow-list")
        raise HeaderError("text-after-quoted")

    while True:
        j = skip_ws(v, j)
        if j >= n:
            raise HeaderError("unclosed-list")
        c = v[j]
        if c == "]":
            if prev == ",":
                # only reachable for ',' with no item before it, which the ','
                # branch already rejected; kept for fidelity with H6
                if not items:
                    raise HeaderError("empty-list-item")
            j += 1
            break
        if c == ",":
            if prev != "item":
                raise HeaderError("empty-list-item")
            prev = ","
            j += 1
            continue
        if c == '"':
            text, j = scan_dq(v, j)
            items.append(["s", text])
            prev = "item"
            j = after_quoted(j)
            continue
        if c == "'":
            text, j = scan_sq(v, j)
            items.append(["s", text])
            prev = "item"
            j = after_quoted(j)
            continue
        if c == "[":
            e = WIKI(v, j)
            if e < 0:
                raise HeaderError("nested-list")
            items.append(["s", v[j:e]])
            prev = "item"
            j = after_quoted(e)
            continue
        if c in "{}":
            raise HeaderError("nested-list")
        # plain item
        k = j
        while True:
            if k >= n:
                raise HeaderError("unclosed-list")
            d = v[k]
            if d in ",]":
                break
            if d in "[{}":
                raise HeaderError("nested-list")
            if d == "#" and is_(v[k - 1], C_WS):
                raise HeaderError("comment-in-flow-list")
            k += 1
        text = v[j:k].rstrip(" \t")
        items.append(_item_scalar(plain_checks(text, flow=True)))
        prev = "item"
        j = k
    if not matches(TAIL, v, j):
        raise HeaderError("text-after-list")
    return ["list", items]


# ---------------------------------------------------------------------------
# value forms (H4)
# ---------------------------------------------------------------------------

def parse_value(v, ctx):
    """ctx is 'key' or 'item'.  Returns a model value, or None for form E
    in key context (null / list opener)."""
    if v == "" or v[0] == "#":
        if ctx == "item":
            raise HeaderError("null-list-item")
        return None
    c = v[0]
    if c == '"' or c == "'":
        text, j = (scan_dq if c == '"' else scan_sq)(v, 0)
        if not matches(TAIL, v, j):
            raise HeaderError("text-after-quoted")
        return ["s", text]
    if v.startswith("[["):
        e = WIKI(v, 0)
        if e >= 0 and matches(TAIL, v, e):
            return ["s", v[:e]]
        if ctx == "item":
            raise HeaderError("nested-list")
    if c == "[":
        if ctx == "item":
            raise HeaderError("nested-list")
        return scan_flow(v)
    val = plain_checks(plain_text(v))
    if ctx == "item":
        val = _item_scalar(val)
    return val


# ---------------------------------------------------------------------------
# line classifier (table of rows tried in order) + header state machine
# ---------------------------------------------------------------------------

def _is_blank(s):
    return matches(seq(star(WS), eoi), s)


def _is_comment(s):
    j = skip_ws(s, 0)
    return j < len(s) and s[j] == "#"


def _is_item(s):
    return matches(ITEM_HEAD, s)


def _is_indented(s):
    return len(s) > 0 and is_(s[0], C_WS)


def _is_key(s):
    k = KEY(s, 0)
    return k >= 0 and k < len(s) and s[k] == ":" and (k + 1 == len(s) or is_(s[k + 1], C_WS))


CLASSIFIER = [
    ("blank", _is_blank),
    ("comment", _is_comment),
    ("item", _is_item),
    ("indented", _is_indented),
    ("key", _is_key),
    ("bad", lambda s: True),
]


def classify(s):
    for name, pred in CLASSIFIER:
        if pred(s):
            return name
    return "bad"  # pragma: no cover


class _Machine(object):
    def __init__(self):
        self.state = "top"        # 'top' | 'list'
        self.entries = []         # [key, value-or-placeholder]
        self.seen = set()
        self.open_entry = None
        self.open_items = None

    # actions -------------------------------------------------------------
    def ignore(self, s):
        pass

    def stray(self, s):
        raise HeaderError("stray-line")

    def bad_key(self, s):
        raise HeaderError("bad-key-line")

    def close_list(self):
        if self.open_entry is not None:
            self.open_entry[1] = ["list", self.open_items] if self.open_items else ["null"]
        self.open_entry = None
        self.open_items = None
        self.state = "top"

    def key(self, s):
        k = KEY(s, 0)
        name = s[:k]
        if name in self.seen:
            raise HeaderError("duplicate-key")
        self.seen.add(name)
        self.close_list()
        v = s[skip_ws(s, k + 1):]
        val = parse_value(v, "key")
        entry = [name, val]
        self.entries.append(entry)
        if val is None:
            entry[1] = ["null"]
            self.open_entry = entry
            self.open_items = []
            self.state = "list"

    def item(self, s):
        j = s.index("-") + 1
        v = s[skip_ws(s, j):]
        self.open_items.append(parse_value(v, "item"))

    def finish(self):
        self.close_list()
        return self.entries


TRANSITIONS = {
    ("top", "blank"): _Machine.ignore,
    ("top", "comment"): _Machine.ignore,
    ("top", "item"): _Machine.stray,
    ("top", "indented"): _Machine.stray,
    ("top", "key"): _Machine.key,
    ("top", "bad"): _Machine.bad_key,
    ("list", "blank"): _Machine.ignore,
    ("list", "comment"): _Machine.ignore,
    ("list", "item"): _Machine.item,
    ("list", "indented"): _Machine.stray,
    ("list", "key"): _Machine.key,
    ("list", "bad"): _Machine.bad_key,
}


def _split_lines(text):
    """[(content, terminator, start, end_after_terminator)]"""
    lines = []
    pos = 0
    n = len(text)
    while pos < n:
        j = text.find("\n", pos)
        if j < 0:
            lines.append((text[pos:], "", pos, n))
            break
        content = text[pos:j]
        term = "\n"
        if content.endswith("\r"):
            content = content[:-1]
            term = "\r\n"
        lines.append((content, term, pos, j + 1))
        pos = j + 1
    return lines


def parse(data):
    if isinstance(data, str):
        raise TypeError("parse() takes bytes")
    try:
        text = bytes(data).decode("utf-8", "strict")
    except UnicodeDecodeError:
        return _err("encoding", -1)
    if text.startswith("﻿"):
        text = text[1:]
    lines = _split_lines(text)
    if not lines or lines[0][0] != "---" or lines[0][1] == "":
        return _err("no-header", -1)
    closer = None
    for i in range(1, len(lines)):
        if lines[i][0] == "---":
            closer = i
            break
    if closer is None:
        return _err("unclosed-header", -1)
    m = _Machine()
    for i in range(1, closer):
        s = lines[i][0]
        try:
            for c in s:
                if klass(c) & C_CTRL:
                    raise HeaderError("control-char")
            TRANSITIONS[(m.state, classify(s))](m, s)
        except HeaderError as e:
            return _err(e.code, i)
    header = m.finish()
    body = text[lines[closer][3]:]
    return {"ok": True, "header": header, "body": body}


# ---------------------------------------------------------------------------
# C. canonical form
# ---------------------------------------------------------------------------

QCHAR_RANGES = ((0x00, 0x1F), (0x7F, 0x9F), (0x2028, 0x2029), (0xFEFF, 0xFEFF),
                (0xFFFE, 0xFFFF))
EDGE_RANGES = ((0x09, 0x09), (0x20, 0x20), (0xA0, 0xA0), (0x1680, 0x1680),
               (0x180E, 0x180E), (0x2000, 0x200A), (0x202F, 0x202F),
               (0x205F, 0x205F), (0x3000, 0x3000))


def _in(ranges, c):
    o = ord(c)
    for lo, hi in ranges:
        if lo <= o <= hi:
            return True
    return False


def is_qchar(c):
    return _in(QCHAR_RANGES, c)


_BARE_WORDS = ("true", "false", "yes", "no", "on", "off", "y", "n", "null", "=", "<<")


def ascii_lower(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def bare(s):
    if not s:
        return False
    for c in s:
        if is_qchar(c):
            return False
    if _in(EDGE_RANGES, s[0]) or _in(EDGE_RANGES, s[-1]):
        return False
    if matches(DATE, s) or matches(DATETIME, s):
        return True
    for c in s:
        if klass(c) & C_BAREBAD:
            return False
    if klass(s[0]) & C_BARE0:
        return False
    if ascii_lower(s) in _BARE_WORDS:
        return False
    return True


_DQ_OUT = {'"': '\\"', "\\": "\\\\", "\b": "\\b", "\f": "\\f", "\n": "\\n",
           "\r": "\\r", "\t": "\\t"}


def dq_out(s):
    out = ['"']
    for c in s:
        if c in _DQ_OUT:
            out.append(_DQ_OUT[c])
        elif is_qchar(c):
            out.append("\\u%04x" % ord(c))
        else:
            out.append(c)
    out.append('"')
    return "".join(out)


def render(v):
    tag = v[0]
    if tag == "null":
        return None
    if tag == "b":
        return "true" if v[1] else "false"
    if tag == "n":
        return canon_number(str(v[1]))
    if tag == "s":
        return v[1] if bare(v[1]) else dq_out(v[1])
    if tag == "list":
        return "[" + ", ".join(render(x) for x in v[1]) + "]"
    raise ValueError("unknown value tag %r" % (tag,))


_FIRST_KEYS = ("type", "id", "title", "kind", "status")


def _key_order(k):
    if k in _FIRST_KEYS:
        return (0, _FIRST_KEYS.index(k), "")
    return (1, 0, k)


def canonical_body(body):
    body = body.replace("\r\n", "\n").replace("\r", "\n")  # A1
    lines = body.split("\n")
    blank = lambda l: _is_blank(l)
    a, b = 0, len(lines)
    while a < b and blank(lines[a]):
        a += 1
    while b > a and blank(lines[b - 1]):
        b -= 1
    if a >= b:
        return ""
    return "\n" + "\n".join(lines[a:b]) + "\n"


def canonical(header, body):
    out = ["---\n"]
    for key, val in sorted(header, key=lambda kv: _key_order(kv[0])):
        r = render(val)
        out.append(key + ":" + ("" if r is None else " " + r) + "\n")
    out.append("---\n")
    out.append(canonical_body(body))
    return "".join(out)


def content_hash(canonical_text):
    return hashlib.sha256(canonical_text.encode("utf-8")).hexdigest()


def revision(slug, content_hash):
    data = unicodedata.normalize("NFC", slug) + "\n" + content_hash
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


SYSTEM_CHAR = alt(cls(C_ALPHA | C_DIGIT), ch("."), ch("+"), ch("_"), ch("-"))
SYSTEM = seq(cls(C_ALPHA | C_DIGIT), star(SYSTEM_CHAR), eoi)


def _bad_id():
    return ValueError("bad-external-id")


def canon_claim(claim):
    """Raw ``"system:id"`` (or a ``[system, id]`` pair) -> canonical claim,
    or ValueError("bad-external-id")."""
    if isinstance(claim, str):
        if ":" not in claim:
            raise _bad_id()
        system, _, ident = claim.partition(":")
    elif isinstance(claim, (list, tuple)) and len(claim) == 2:
        system, ident = claim
    else:
        raise _bad_id()
    if not isinstance(system, str) or not isinstance(ident, str):
        raise _bad_id()
    if len(system) > 64 or not matches(SYSTEM, system):
        raise _bad_id()
    try:
        raw = ident.encode("utf-8")
    except UnicodeEncodeError:
        raise _bad_id()
    if not (1 <= len(raw) <= 1024) or "\x00" in ident:
        raise _bad_id()
    return ascii_lower(system) + ":" + ident


def external_id(vault_id, claim):
    # the vault id is checked before the claim (PKF 0.8)
    if not isinstance(vault_id, str) or vault_id == "" or "\x00" in vault_id:
        raise ValueError("bad-vault-id")
    try:
        vault = vault_id.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("bad-vault-id")
    canon = canon_claim(claim)
    h = hashlib.sha256(b"pkf-external-id/1" + b"\x00" + vault
                       + b"\x00" + canon.encode("utf-8")).digest()
    return "pk_" + base64.b32encode(h).decode("ascii").lower().rstrip("=")[:20]


def record_id(vault_id, external_ids=(), claim=None, explicit_id=None):
    """The id a new record gets at ingestion: explicit id, else the id derived
    from the named claim (which must be one of external_ids), else "minted".
    There is no default claim."""
    if explicit_id is not None:
        return explicit_id
    if claim is not None:
        rid = external_id(vault_id, claim)
        canon = canon_claim(claim)
        pairs = [canon_claim(p) for p in (external_ids or ())]
        if canon not in pairs:
            raise ValueError("claim-not-in-external-ids")
        return rid
    if external_ids:
        for p in external_ids:
            canon_claim(p)
        raise ValueError("claim-required")
    return "minted"


# ---------------------------------------------------------------------------
# N. names
# ---------------------------------------------------------------------------

_FOLD = None


def _fold_table():
    global _FOLD
    if _FOLD is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "legacy", "casefold_pinned.json")
        with open(path, "r", encoding="utf-8") as f:
            _FOLD = json.load(f)["fold"]
    return _FOLD


def fold(s):
    t = _fold_table()
    return "".join(t.get(c, c) for c in s)


def name_key(s):
    return unicodedata.normalize(
        "NFC", fold(unicodedata.normalize("NFD", s)))
