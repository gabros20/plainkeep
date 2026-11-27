"""A minimal, standalone PKF Files reader (R20 conformance kit). Standard library only; it reads
nothing from the rest of the repository except casefold_pinned.json beside it.

Covers: the header grammar with error precedence, the canonical form, content hash, revision, external
id, the link RESOLVER (wikilink text and Markdown destinations against an inventory), and glob
classification. It does not parse Markdown: extracting link occurrences from a body needs a CommonMark
0.31.2 parser plus the WIKILINK/EMBED rule (GRAMMAR.md L1); the kit's document-level link vectors are for
readers that have one.
"""
import base64
import hashlib
import json
import re
import unicodedata
from pathlib import Path

_FOLD = json.loads((Path(__file__).with_name("casefold_pinned.json")).read_text(encoding="utf-8"))["fold"]
WS = " \t"
CTRL = re.compile(r"[\x00-\x08\x0a-\x1f\x7f]")
KEYLINE = re.compile(r"([A-Za-z_][A-Za-z0-9_-]*):(?=[ \t]|$)(.*)", re.S)
ITEM = re.compile(r"[ \t]*-(?=[ \t]|$)(.*)", re.S)
NUM = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?")
WIKI = re.compile(r"\[\[[^\[\],]+\]\]")
TAIL = re.compile(r"[ \t]*$|[ \t]+#", re.S)
ESC = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}


class E(Exception):
    pass


def fold(s):
    return "".join(_FOLD.get(c, c) for c in s)


def name_key(s):
    return unicodedata.normalize("NFC", fold(unicodedata.normalize("NFD", s)))


def cnum(s):
    neg = s[0] == "-"
    w, _, f = s.lstrip("-").partition(".")
    f = f.rstrip("0")
    o = w + ("." + f if f else "")
    return "0" if o == "0" else ("-" if neg else "") + o


def tail_ok(v, i):
    return TAIL.match(v, i) is not None


def quoted(v, i):
    """-> (string, end). v[i] is a quote."""
    if v[i] == "'":
        # possessive: '' is always an escape (PEG, no backtracking); a backtracking regex would read
        # 'task'' as the string task followed by a stray quote
        m = re.compile(r"'((?:[^']|'')*+)'", re.S).match(v, i)
        if not m:
            raise E("bad-single-quoted")
        return m.group(1).replace("''", "'"), m.end()
    out, j = [], i + 1
    while True:
        if j >= len(v):
            raise E("bad-double-quoted")
        c = v[j]
        if c == '"':
            return "".join(out), j + 1
        if c != "\\":
            out.append(c)
            j += 1
            continue
        e = v[j + 1:j + 2]
        if e in ESC:
            out.append(ESC[e])
            j += 2
            continue
        m = re.compile(r"u([0-9A-Fa-f]{4})").match(v, j + 1)
        if not m:
            raise E("bad-double-quoted")
        cp = int(m.group(1), 16)
        if 0xD800 <= cp < 0xDC00:
            m2 = re.compile(r"\\u([dD][c-fC-F][0-9A-Fa-f]{2})").match(v, j + 6)
            if not m2:
                raise E("lone-surrogate")
            out.append(chr(0x10000 + ((cp - 0xD800) << 10) + int(m2.group(1), 16) - 0xDC00))
            j += 12
            continue
        if 0xDC00 <= cp < 0xE000:
            raise E("lone-surrogate")
        out.append(chr(cp))
        j += 6


def plain(s, flow):
    if s[0] in "{}[],&*!|>%@`" + ("#" if flow else "") or s in ("-", "?", ":") \
            or re.match(r"[-?:][ \t]", s) or s.endswith(":") or re.search(r":[ \t]", s):
        raise E("not-flat-scalar")
    if s in ("~", "null", "Null", "NULL"):
        return ["null"]
    if s in ("true", "True", "TRUE", "false", "False", "FALSE"):
        return ["b", s[0] in "tT"]
    if NUM.fullmatch(s):
        return ["n", cnum(s)]
    return ["s", s]


def flow(v):
    items, i, pending = [], 1, False      # pending: an item was read since the last ',' or '['
    while True:
        while i < len(v) and v[i] in WS:
            i += 1
        if i >= len(v):
            raise E("unclosed-list")
        c = v[i]
        if c == "]":
            i += 1
            break
        if c == ",":
            if not pending:
                raise E("empty-list-item")
            pending, i = False, i + 1
            continue
        w = WIKI.match(v, i) if c == "[" else None
        if c in "\"'" or w:
            if w:
                s, i = w.group(0), w.end()
            else:
                s, i = quoted(v, i)
            items.append(["s", s])
            pending = True
            k = i
            while k < len(v) and v[k] in WS:
                k += 1
            if k >= len(v):
                raise E("unclosed-list")
            if v[k] not in ",]":
                raise E("comment-in-flow-list" if v[k] == "#" and k > i else "text-after-quoted")
            i = k
            continue
        if c in "[{}":
            raise E("nested-list")
        j = i
        while j < len(v) and v[j] not in ",[]{}" and not (v[j] == "#" and v[j - 1] in WS):
            j += 1
        stop = v[j] if j < len(v) else ""
        if stop == "":
            raise E("unclosed-list")
        if stop in "[{}":
            raise E("nested-list")
        if stop == "#":
            raise E("comment-in-flow-list")
        val = plain(v[i:j].rstrip(WS), True)
        if val[0] == "null":
            raise E("null-list-item")
        items.append(val)
        pending, i = True, j
    if not tail_ok(v, i):
        raise E("text-after-list")
    return items


def value(v, item):
    if v == "" or v[0] == "#":
        if item:
            raise E("null-list-item")
        return None
    if v[0] in "\"'":
        s, i = quoted(v, 0)
        if not tail_ok(v, i):
            raise E("text-after-quoted")
        return ["s", s]
    w = WIKI.match(v)
    if w and tail_ok(v, w.end()):
        return ["s", w.group(0)]
    if v[0] == "[":
        if item:
            raise E("nested-list")
        return ["list", flow(v)]
    m = re.search(r"[ \t]#", v)
    val = plain((v[:m.start()] if m else v).rstrip(WS), False)
    if item and val[0] == "null":
        raise E("null-list-item")
    return val


def parse(data):
    try:
        t = data.decode("utf-8")
    except UnicodeDecodeError:
        return {"ok": False, "code": "encoding", "line": -1}
    t = t[1:] if t.startswith("﻿") else t
    raw = t.split("\n")
    lines = [(x[:-1] if x.endswith("\r") else x) for x in raw[:-1]] + ([raw[-1]] if raw[-1] else [])
    if not lines or lines[0] != "---" or len(raw) < 2:
        return {"ok": False, "code": "no-header", "line": -1}
    try:
        close = lines.index("---", 1)
    except ValueError:
        return {"ok": False, "code": "unclosed-header", "line": -1}
    body = "\n".join(raw[close + 1:]) if close < len(raw) - 1 else ""
    header, keys, open_ = [], set(), None
    for n in range(1, close):
        ln = lines[n]
        try:
            if CTRL.search(ln):
                raise E("control-char")
            s = ln.lstrip(WS)
            if s == "" or s[0] == "#":
                continue
            m = ITEM.fullmatch(ln)
            if m:
                if open_ is None:
                    raise E("stray-line")
                val = value(m.group(1).lstrip(WS), True)
                if open_[1][0] == "null":
                    open_[1] = ["list", []]
                open_[1][1].append(val)
                continue
            m = None if ln[0] in WS else KEYLINE.fullmatch(ln)
            if not m:
                raise E("stray-line" if ln[0] in WS else "bad-key-line")
            if m.group(1) in keys:
                raise E("duplicate-key")
            keys.add(m.group(1))
            val = value(m.group(2).lstrip(WS), False)
            ent = [m.group(1), val or ["null"]]
            header.append(ent)
            open_ = ent if val is None else None
        except E as e:
            return {"ok": False, "code": str(e), "line": n}
    return {"ok": True, "header": header, "body": body}


# ------------------------------------------------------------------ canonical form
QCH = re.compile("[\x00-\x1f\x7f-\x9f  ﻿￾￿]")
EDGE = set("\t   ᠎  　") | {chr(c) for c in range(0x2000, 0x200b)}
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(T[0-9]{2}:[0-9]{2}(:[0-9]{2}(\.[0-9]+)?)?(Z|[+-][0-9]{2}:[0-9]{2})?)?")


def bare(s):
    if not s or QCH.search(s) or s[0] in EDGE or s[-1] in EDGE:
        return False
    if DATE.fullmatch(s):
        return True
    return not (set(s) & set(":#[]{},&*!|>'\"%@`") or s[0] in "0123456789-?+.~"
                or s.translate({c: c + 32 for c in range(65, 91)}) in
                {"true", "false", "yes", "no", "on", "off", "y", "n", "null", "=", "<<"})


def q(s):
    m = {'"': '\\"', "\\": "\\\\", "\b": "\\b", "\f": "\\f", "\n": "\\n", "\r": "\\r", "\t": "\\t"}
    return '"' + "".join(m.get(c) or ("\\u%04x" % ord(c) if QCH.match(c) else c) for c in s) + '"'


def r(v):
    return {"null": lambda: "", "b": lambda: "true" if v[1] else "false", "n": lambda: cnum(v[1]),
            "s": lambda: v[1] if bare(v[1]) else q(v[1]),
            "list": lambda: "[" + ", ".join(r(x) for x in v[1]) + "]"}[v[0]]()


def canonical(header, body):
    d = dict((k, v) for k, v in header)
    first = [k for k in ("type", "id", "title", "kind", "status") if k in d]
    ls = ["---"] + [k + ":" + ((" " + r(d[k])) if r(d[k]) else "") for k in first + sorted(set(d) - set(first))]
    b = re.sub(r"\r\n?", "\n", body).split("\n")
    while b and not b[0].strip(WS):
        b.pop(0)
    while b and not b[-1].strip(WS):
        b.pop()
    return "\n".join(ls + ["---"]) + "\n" + ("\n" + "\n".join(b) + "\n" if b else "")


def content_hash(c):
    return hashlib.sha256(c.encode()).hexdigest()


def revision(slug, h):
    return hashlib.sha256((unicodedata.normalize("NFC", slug) + "\n" + h).encode()).hexdigest()


def external_id(vault, claim):
    """claim is named by the connector (no default); invalid input raises ValueError("bad-external-id")."""
    if not vault or "\0" in vault:
        raise ValueError("bad-vault-id")
    c = pair(claim)
    h = hashlib.sha256(b"pkf-external-id/1\0" + vault.encode() + b"\0" + c.encode()).digest()
    return "pk_" + base64.b32encode(h).decode().lower()[:20]


def pair(x):
    m = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9.+_-]{0,63}):([^\x00]+)", x, re.S)
    if not m or len(m.group(2).encode()) > 1024:
        raise ValueError("bad-external-id")
    return m.group(1).translate({k: k + 32 for k in range(65, 91)}) + ":" + m.group(2)


def record_id(vault, external_ids=(), claim=None, explicit_id=None):
    """explicit id > named claim > claim-required > "minted" (a fresh random id)."""
    if explicit_id is not None:
        return explicit_id
    if claim is not None:
        rid = external_id(vault, claim)
        if pair(claim) not in [pair(x) for x in external_ids]:
            raise ValueError("claim-not-in-external-ids")
        return rid
    if external_ids:
        [pair(x) for x in external_ids]
        raise ValueError("claim-required")
    return "minted"


# ------------------------------------------------------------------ the resolver
def pkey(p):
    return "/".join(name_key(c) for c in p.split("/"))


def strip_md(p):
    return p[:-3] if len(p) > 3 and p[-3:].lower() == ".md" else p


def folder(p):
    return p.rpartition("/")[0]


def hkey(t):
    return fold(re.sub(r"[ \t]+", " ", unicodedata.normalize("NFC", t).strip(WS)))


def frag(e, f):
    if not f:
        return "none"
    if e is None:
        return "broken-anchor" if f[0] == "^" else "broken-heading"
    if e["kind"] == "asset" or not e["path"].lower().endswith(".md"):
        return "not-checked"
    if f[0] == "^":
        return "ok" if f[1:] in (e.get("blocks") or []) else "broken-anchor"
    cs = [hkey(c) for c in f.split("#")]
    hs = e.get("headings") or []
    n = 0
    for i, (lv, t) in enumerate(hs):
        if hkey(t) != cs[-1]:
            continue
        chain, cur = [], lv
        for j in range(i - 1, -1, -1):
            if hs[j][0] < cur:
                chain.insert(0, hkey(hs[j][1]))
                cur = hs[j][0]
        it = iter(chain)
        n += all(c in it for c in cs[:-1])
    return ["broken-heading", "ok"][n] if n < 2 else "ambiguous-heading"


def occ(kind, text, status, target=None, eid=None, cands=(), reason=None, warns=(), fragment="none"):
    return {"kind": kind, "text": text, "status": status, "target": target, "id": eid,
            "candidates": sorted(set(cands)), "reason": reason, "warnings": sorted(set(warns)), "fragment": fragment}


class Inv:
    def __init__(self, inv):
        self.by = {e["path"]: e for e in inv}
        self.reg, self.files, self.spec = [], [], []
        for e in inv:
            np = strip_md(e["path"]) if e["kind"] != "asset" else e["path"]
            if e["kind"] in ("record", "unenrolled", "asset"):
                sc = pkey(e["scope"]) if e.get("scope") else ""
                self.reg.append((pkey(np), name_key(e.get("name") or np.split("/")[-1]), sc, e["path"], False))
                if e["kind"] == "record":
                    for a in e.get("aliases") or []:
                        ap = folder(e["path"]) + "/" + a if folder(e["path"]) else a
                        self.reg.append((pkey(ap), name_key(a), sc, e["path"], True))
            if e["kind"] in ("record", "unenrolled", "asset", "unmanaged"):
                self.files.append((pkey(e["path"]), e["path"]))
            if e["kind"] == "unmanaged":
                self.reg.append((pkey(np), None, None, e["path"], False))
            if e["kind"] in ("symlink", "other-volume"):
                self.spec.append((pkey(np), pkey(e["path"]), e["kind"]))


def done(kind, text, ix, hits, f, extra=()):
    t = {}
    for p, via in hits:
        t.setdefault(p, []).append(via)
    if len(t) > 1:
        return occ(kind, text, "ambiguous", cands=t, warns=[w for w in extra if w != "shadows-folder-scoped"])
    (p, vias), = t.items()
    e = ix.by[p]
    w = list(extra) + ["stale-link"] * all(vias) + ["not-enrolled"] * (e["kind"] == "unenrolled") \
        + ["unmanaged-target"] * (e["kind"] == "unmanaged")
    return occ(kind, text, "resolved", p, e.get("id"), warns=w, fragment=frag(e, f))


def resolve_wikilink(src, T, inv, kind="wikilink"):
    ix = Inv(inv)
    before = T.split("|", 1)[0]
    if "|" in T and before.endswith("\\"):
        before = before[:-1]
    P, _, F = before.partition("#")
    F = F if "#" in before else None
    P = P.strip(WS)
    if not P:
        s = ix.by.get(src)
        return occ(kind, T, "self", src, s.get("id") if s else None, fragment=frag(s, F))
    P2 = strip_md(P)

    def look(k, suffix, unmanaged):
        hits = [(p, a) for (npk, nk, sc, p, a) in ix.reg if (nk is not None or unmanaged)
                and (npk == k or (suffix and npk.endswith("/" + k)))]
        if hits:
            return done(kind, T, ix, hits, F)
        for npk, _, why in ix.spec:
            if npk == k or (suffix and npk.endswith("/" + k)):
                return occ(kind, T, "missing", reason=why)
        return occ(kind, T, "missing", reason="no-such-path")

    bad = lambda cs: any(c in ("", ".", "..") for c in cs)  # noqa: E731
    if P.startswith("/"):
        return occ(kind, T, "missing", reason="bad-path") if bad(P2[1:].split("/")) else look(pkey(P2[1:]), False, True)
    if P.startswith(("./", "../")):
        cs, base = P2.split("/"), (folder(src).split("/") if folder(src) else [])
        while cs and cs[0] in (".", ".."):
            if cs.pop(0) == "..":
                if not base:
                    return occ(kind, T, "missing", reason="outside-vault")
                base.pop()
        if not cs or bad(cs):
            return occ(kind, T, "missing", reason="bad-path")
        return look(pkey("/".join(base + cs)), False, True)
    if "/" in P2:
        return occ(kind, T, "missing", reason="bad-path") if bad(P2.split("/")) else look(pkey(P2), True, False)
    K = name_key(P2)
    c = [x for x in ix.reg if x[1] == K]
    s = ix.by.get(src)
    if s and s["kind"] in ("record", "unenrolled") and s.get("scope"):
        ss = [(p, a) for (_, _, sc, p, a) in c if sc == pkey(s["scope"])]
        if ss:
            return done(kind, T, ix, ss, F)
    vv = [(p, a) for (_, _, sc, p, a) in c if sc == ""]
    ff = {p for (_, _, sc, p, _) in c if sc}
    if vv:
        return done(kind, T, ix, vv, F, ["shadows-folder-scoped"] * bool(ff))
    if ff:
        return occ(kind, T, "missing", cands=ff, reason="needs-path")
    return occ(kind, T, "missing", reason="no-such-name")


def pct(seg):
    b = re.sub(rb"%([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), seg.encode())
    try:
        return b.decode()
    except UnicodeDecodeError:
        return None


def resolve_markdown(src, D, inv, kind="link"):
    if D == "":
        return None
    ix = Inv(inv)
    if D.startswith("//") or re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", D):
        return occ(kind, D, "external")
    rest, h, F = D.partition("#")
    F = (pct(F) if pct(F) is not None else F) if h else None
    path, qm, _ = rest.partition("?")
    w = ["query-ignored"] if qm else []
    if not path:
        s = ix.by.get(src)
        return occ(kind, D, "self", src, s.get("id") if s else None, warns=w, fragment=frag(s, F))
    segs = path[1:].split("/") if path[0] == "/" else path.split("/")
    stack = [] if path[0] == "/" else (folder(src).split("/") if folder(src) else [])
    dec = []
    for sg in segs:
        d = pct(sg)
        if d is None:
            return occ(kind, D, "missing", reason="bad-encoding", warns=w)
        if "/" in d or "\\" in d:
            return occ(kind, D, "missing", reason="bad-path", warns=w)
        dec.append(d)
    for i, d in enumerate(dec):
        if d == "":
            return occ(kind, D, "missing", reason="not-a-file" if i == len(dec) - 1 else "bad-path", warns=w)
        if d == "..":
            if not stack:
                return occ(kind, D, "missing", reason="outside-vault", warns=w)
            stack.pop()
        elif d != ".":
            stack.append(d)
    R = "/".join(stack)
    cands = [R] + ([R + ".md"] if not R.lower().endswith(".md") else [])
    hits, written = [], {}
    for c in cands:
        for fk, p in ix.files:
            if fk == pkey(c):
                hits.append((p, False))
                written.setdefault(p, c)
    if not hits:
        for c in cands:
            for _, fpk, why in ix.spec:
                if fpk == pkey(c):
                    return occ(kind, D, "missing", reason=why, warns=w)
        return occ(kind, D, "missing", reason="no-such-path", warns=w)
    o = done(kind, D, ix, hits, F, w)
    if o["status"] == "resolved" and written[o["target"]] != o["target"]:
        o["warnings"] = sorted(o["warnings"] + ["spelling-differs"])
    return o


# ------------------------------------------------------------------ globs
def _gm(pat, path):
    pc, sc = pat.rstrip("/").split("/"), path.split("/")

    def comp(p, s):
        rx = "".join(".*" if c == "*" else "." if c == "?" else re.escape(c) for c in name_key(p))
        return re.fullmatch(rx, name_key(s), re.S) is not None

    def go(i, j):
        if i == len(pc):
            return True
        if pc[i] == "**":
            return any(go(i + 1, k) for k in range(j, len(sc) + 1))
        return j < len(sc) and comp(pc[i], sc[j]) and go(i + 1, j + 1)
    return go(0, 0)


def classify(path, adopted, unmanaged):
    if path.split("/")[0] in ("types", "attachments", "plainkeep", "Home.md") or any(
            c.startswith(".") for c in path.split("/")):
        return "reserved"
    best = None
    for kind, pats in (("adopted", adopted), ("unmanaged", unmanaged)):
        for p in pats:
            if _gm(p, path):
                lit = 0
                for c in p.split("/"):
                    if "*" in c or "?" in c:
                        break
                    lit += 1
                score = (lit, kind == "unmanaged")
                if best is None or score > best[0]:
                    best = (score, kind)
    return best[1] if best else "stray"
