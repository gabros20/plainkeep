"""R20 implementation A of PKF link extraction and resolution (GRAMMAR.md L1-L7).

Extraction is AST-based: markdown-it-py 3.0.0 (a port of markdown-it 13.0.1, CommonMark 0.30) with two
inline rules added before `link` and `image` for WIKILINK and EMBED. Three markdown-it behaviours are
overridden so that the AST carries PKF's values, not a renderer's:
  - normalizeLink is the identity (markdown-it percent-encodes hrefs for HTML output);
  - validateLink accepts everything (markdown-it drops javascript: and similar for safety);
  - reference labels are keyed with the pinned Unicode 15.0 full case fold (markdown-it uses
    toLowerCase().toUpperCase(), which differs from case folding for U+0131 and U+0130).
Resolution is a direct transcription of L2-L6. Implementation B (links_b.py) has its own CommonMark
inline scanner and resolver; diff_links.py compares the two.
"""
import unicodedata

import sys
import unicodedata  # noqa: F811

import markdown_it
from markdown_it import MarkdownIt
import markdown_it.rules_block.reference  # noqa: F401
import markdown_it.rules_inline.image  # noqa: F401
import markdown_it.rules_inline.link  # noqa: F401
import markdown_it.rules_inline.backticks  # noqa: F401

# `import a.b.link as m` would bind the FUNCTION `link` that rules_inline/__init__ re-exports, so the
# modules are taken from sys.modules (the first version of this file patched the function by mistake
# and markdown-it silently kept matching `[ı]` with `[I]`).
_mi_ref = sys.modules["markdown_it.rules_block.reference"]
_mi_img = sys.modules["markdown_it.rules_inline.image"]
_mi_link = sys.modules["markdown_it.rules_inline.link"]
_mi_backtick = sys.modules["markdown_it.rules_inline.backticks"].backtick

import header_a as H

WS = " \t"
HEX = "0123456789ABCDEFabcdef"
ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
SCHEME_REST = set(ALPHA + "0123456789+.-")
REGISTRY = ("record", "unenrolled", "asset")


# ------------------------------------------------------------------ markdown-it set-up
def _norm_ref(label):
    s = label.strip(" \t\n")
    out, sp = [], False
    for c in s:
        if c in " \t\n":
            if not sp:
                out.append(" ")
            sp = True
        else:
            out.append(c)
            sp = False
    return H.fold("".join(out))


for _m in (_mi_ref, _mi_img, _mi_link):
    _m.normalizeReference = _norm_ref


def _wiki_text_end(src, start, maximum):
    """src[start] is just after '[['. Return index of the closing ']]' or -1."""
    j = start
    while j < maximum and src[j] not in "[]`\n\r":
        j += 1
    if j == start or src[j:j + 2] != "]]" or j + 2 > maximum:
        return -1
    return j


def _wikilink_rule(embed):
    opener = "![[" if embed else "[["

    def rule(state, silent):
        if silent:
            return False          # nested in a link label: count the brackets as CommonMark does
        src, pos = state.src, state.pos
        if not src.startswith(opener, pos):
            return False
        t0 = pos + len(opener)
        end = _wiki_text_end(src, t0, state.posMax)
        if end < 0:
            return False
        tok = state.push("pk_embed" if embed else "pk_wikilink", "", 0)
        tok.meta = {"T": src[t0:end]}
        state.pos = end + 2
        return True
    return rule


def _backtick_no_cache(state, silent):
    """markdown-it's backtick rule caches "no closer after here" (backticksScanned) during a speculative
    link-label scan that started LATER in the line, then applies it to an earlier opener: `[a`b] x `z`
    renders with no code span at all, where CommonMark 0.31.2 gives `[a<code>b] x </code>z``. Found by the
    differential against implementation B; worked around by clearing the cache on every call."""
    state.backticksScanned = False
    state.backticks = {}
    return _mi_backtick(state, silent)


def make_md():
    md = MarkdownIt("commonmark")
    md.inline.ruler.at("backticks", _backtick_no_cache)
    md.normalizeLink = lambda url: url
    md.validateLink = lambda url: True
    md.inline.ruler.before("link", "pk_wikilink", _wikilink_rule(False))
    md.inline.ruler.before("image", "pk_embed", _wikilink_rule(True))
    return md


MD = make_md()


def extract(body):
    """Body occurrences in document order: (kind, text)."""
    out = []

    def walk(children):
        for t in children or []:
            if t.type == "pk_wikilink":
                out.append(("wikilink", t.meta["T"]))
            elif t.type == "pk_embed":
                out.append(("embed", t.meta["T"]))
            elif t.type == "link_open":
                if t.markup == "autolink" or t.info == "auto":
                    continue
                href = t.attrs.get("href", "")
                if href != "":
                    out.append(("link", href))
            elif t.type == "image":
                src = t.attrs.get("src", "")
                if src != "":
                    out.append(("image", src))
                walk(t.children)

    for tok in MD.parse(body, {}):
        if tok.type == "inline":
            walk(tok.children)
    return out


def is_wikilink_string(s):
    if not (s.startswith("[[") and s.endswith("]]")) or len(s) < 5:
        return False
    return _wiki_text_end(s, 2, len(s)) == len(s) - 2


# ------------------------------------------------------------------ inventory index
def strip_md(p):
    return p[:-3] if len(p) > 3 and p[-3:].lower() == ".md" else p


def folder(p):
    return p.rsplit("/", 1)[0] if "/" in p else ""


def pkey(p):
    return "/".join(H.name_key(c) for c in p.split("/"))


class Index:
    def __init__(self, inventory):
        self.by_path = {e["path"]: e for e in inventory}
        self.names = []          # (name_path_key, last_key, scope_key or "", target_path, via_alias)
        self.files = []          # (file_path_key, entry)
        self.special = []        # (name_path_key, file_path_key, reason)
        for e in inventory:
            k = e["kind"]
            p = e["path"]
            if k in ("record", "unenrolled"):
                np = strip_md(p)
            elif k == "asset":
                np = p
            else:
                np = strip_md(p)
            if k in REGISTRY:
                sc = pkey(e.get("scope") or "") if e.get("scope") else ""
                last = e.get("name") or np.rsplit("/", 1)[-1]      # a package's name is its folder name
                self.names.append((pkey(np), H.name_key(last), sc, p, False))
                if k == "record":
                    for a in e.get("aliases") or []:
                        ap = (folder(p) + "/" + a) if folder(p) else a
                        self.names.append((pkey(ap), H.name_key(a), sc, p, True))
            if k in REGISTRY or k == "unmanaged":
                self.files.append((pkey(p), e))
            if k == "unmanaged":
                self.unmanaged_names = getattr(self, "unmanaged_names", [])
                self.unmanaged_names.append((pkey(np), p))
            if k in ("symlink", "other-volume"):
                self.special.append((pkey(np), pkey(p), k))
        if not hasattr(self, "unmanaged_names"):
            self.unmanaged_names = []


# ------------------------------------------------------------------ results
def occ(kind, text, status, target=None, eid=None, candidates=(), reason=None, warnings=(), fragment="none"):
    return {"kind": kind, "text": text, "status": status, "target": target, "id": eid,
            "candidates": sorted(set(candidates)), "reason": reason, "warnings": sorted(set(warnings)),
            "fragment": fragment}


def heading_key(t):
    t = unicodedata.normalize("NFC", t)
    out, sp = [], False
    for c in t.strip(WS):
        if c in WS:
            if not sp:
                out.append(" ")
            sp = True
        else:
            out.append(c)
            sp = False
    return H.fold("".join(out))


def check_fragment(entry, f):
    if f is None or f == "":
        return "none"
    if entry is None:
        return "broken-anchor" if f.startswith("^") else "broken-heading"
    if entry["kind"] == "asset" or not entry["path"].lower().endswith(".md"):
        return "not-checked"
    if f.startswith("^"):
        return "ok" if f[1:] in (entry.get("blocks") or []) else "broken-anchor"
    comps = [heading_key(c) for c in f.split("#")]
    hs = entry.get("headings") or []
    keys = [heading_key(t) for _, t in hs]
    n = 0
    for i, (lvl, _) in enumerate(hs):
        if keys[i] != comps[-1]:
            continue
        chain, cur = [], lvl
        for j in range(i - 1, -1, -1):
            if hs[j][0] < cur:
                chain.append(keys[j])
                cur = hs[j][0]
        chain.reverse()
        need, k = comps[:-1], 0
        for c in chain:
            if k < len(need) and c == need[k]:
                k += 1
        if k == len(need):
            n += 1
    return "broken-heading" if n == 0 else ("ok" if n == 1 else "ambiguous-heading")


def finish(kind, text, ix, hits, frag, extra_warn=()):
    """hits: list of (target_path, via_alias)."""
    targets = {}
    for t, via in hits:
        targets.setdefault(t, []).append(via)
    if len(targets) > 1:
        return occ(kind, text, "ambiguous", candidates=targets,
                   warnings=[w for w in extra_warn if w != "shadows-folder-scoped"])
    (t, vias), = targets.items()
    e = ix.by_path[t]
    w = list(extra_warn)
    if all(vias):
        w.append("stale-link")
    if e["kind"] == "unenrolled":
        w.append("not-enrolled")
    if e["kind"] == "unmanaged":
        w.append("unmanaged-target")
    return occ(kind, text, "resolved", t, e.get("id"), warnings=w, fragment=check_fragment(e, frag))


def bad_comp(comps):
    return any(c in ("", ".", "..") for c in comps)


def resolve_wikilink(source, T, inventory, kind="wikilink", ix=None):
    ix = ix or Index(inventory)
    bar = T.find("|")
    before = T if bar < 0 else T[:bar]
    if bar >= 0 and before.endswith("\\"):
        before = before[:-1]
    hashpos = before.find("#")
    P = (before if hashpos < 0 else before[:hashpos]).strip(WS)
    F = None if hashpos < 0 else before[hashpos + 1:]
    if P == "":
        src = ix.by_path.get(source)
        return occ(kind, T, "self", source, src.get("id") if src else None, fragment=check_fragment(src, F))
    P2 = strip_md(P)

    def by_full(full):
        k = pkey(full)
        hits = [(t, via) for (npk, _, _, t, via) in ix.names if npk == k]
        hits += [(p, False) for (npk, p) in ix.unmanaged_names if npk == k]
        if hits:
            return finish(kind, T, ix, hits, F)
        for npk, _, r in ix.special:
            if npk == k:
                return occ(kind, T, "missing", reason=r)
        return occ(kind, T, "missing", reason="no-such-path")

    if P.startswith("/"):
        rest = P2[1:]
        if bad_comp(rest.split("/")):
            return occ(kind, T, "missing", reason="bad-path")
        return by_full(rest)
    if P.startswith("./") or P.startswith("../"):
        comps = P2.split("/")
        base = folder(source).split("/") if folder(source) else []
        i = 0
        while i < len(comps) and comps[i] in (".", ".."):
            if comps[i] == "..":
                if not base:
                    return occ(kind, T, "missing", reason="outside-vault")
                base.pop()
            i += 1
        rest = comps[i:]
        if bad_comp(rest) or not rest:
            return occ(kind, T, "missing", reason="bad-path")
        return by_full("/".join(base + rest))
    if "/" in P2:
        comps = P2.split("/")
        if bad_comp(comps):
            return occ(kind, T, "missing", reason="bad-path")
        k = pkey(P2)
        hits = [(t, via) for (npk, _, _, t, via) in ix.names if npk == k or npk.endswith("/" + k)]
        if hits:
            return finish(kind, T, ix, hits, F)
        for npk, _, r in ix.special:
            if npk == k or npk.endswith("/" + k):
                return occ(kind, T, "missing", reason=r)
        return occ(kind, T, "missing", reason="no-such-path")
    K = H.name_key(P2)
    cands = [n for n in ix.names if n[1] == K]
    src = ix.by_path.get(source)
    if src and src["kind"] in ("record", "unenrolled") and src.get("scope"):
        S = pkey(src["scope"])
        ss = [(t, via) for (_, _, sc, t, via) in cands if sc == S]
        if ss:
            return finish(kind, T, ix, ss, F)
    vv = [(t, via) for (_, _, sc, t, via) in cands if sc == ""]
    ff = sorted({t for (_, _, sc, t, _) in cands if sc != ""})
    if vv:
        return finish(kind, T, ix, vv, F, ["shadows-folder-scoped"] if ff else [])
    if ff:
        return occ(kind, T, "missing", candidates=ff, reason="needs-path")
    return occ(kind, T, "missing", reason="no-such-name")


def pct_decode(seg):
    """-> str, or None when the bytes are not UTF-8."""
    b = bytearray()
    i = 0
    raw = seg.encode("utf-8")
    while i < len(raw):
        if raw[i] == 0x25 and i + 3 <= len(raw) and all(chr(x) in HEX for x in raw[i + 1:i + 3]):
            b.append(int(raw[i + 1:i + 3], 16))
            i += 3
        else:
            b.append(raw[i])
            i += 1
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return None


def is_external(d):
    if d.startswith("//"):
        return True
    if not d or d[0] not in ALPHA:
        return False
    i = 1
    while i < len(d) and d[i] in SCHEME_REST:
        i += 1
    return i < len(d) and d[i] == ":"


def resolve_markdown(source, D, inventory, kind="link", ix=None):
    if D == "":
        return None
    ix = ix or Index(inventory)
    if is_external(D):
        return occ(kind, D, "external")
    h = D.find("#")
    rest, F = (D, None) if h < 0 else (D[:h], D[h + 1:])
    if F is not None:
        dec = pct_decode(F)
        F = F if dec is None else dec
    warn = []
    q = rest.find("?")
    if q >= 0:
        rest = rest[:q]
        warn.append("query-ignored")
    if rest == "":
        src = ix.by_path.get(source)
        return occ(kind, D, "self", source, src.get("id") if src else None, warnings=warn,
                   fragment=check_fragment(src, F))
    if rest.startswith("/"):
        base, segs = [], rest[1:].split("/")
    else:
        base, segs = (folder(source).split("/") if folder(source) else []), rest.split("/")
    dec = []
    for s in segs:
        d = pct_decode(s)
        if d is None:
            return occ(kind, D, "missing", reason="bad-encoding", warnings=warn)
        if "/" in d or "\\" in d:
            return occ(kind, D, "missing", reason="bad-path", warnings=warn)
        dec.append(d)
    stack = list(base)
    for i, s in enumerate(dec):
        if s == "":
            return occ(kind, D, "missing", reason="not-a-file" if i == len(dec) - 1 else "bad-path", warnings=warn)
        if s == ".":
            continue
        if s == "..":
            if not stack:
                return occ(kind, D, "missing", reason="outside-vault", warnings=warn)
            stack.pop()
            continue
        stack.append(s)
    R = "/".join(stack)
    keys = [(pkey(R), R)]
    if not R.lower().endswith(".md"):
        keys.append((pkey(R + ".md"), R + ".md"))
    hits, written = [], {}
    for k, w in keys:
        for fk, e in ix.files:
            if fk == k:
                hits.append((e["path"], False))
                written.setdefault(e["path"], w)
    if not hits:
        for k, _ in keys:
            for _, fpk, r in ix.special:
                if fpk == k:
                    return occ(kind, D, "missing", reason=r, warnings=warn)
        return occ(kind, D, "missing", reason="no-such-path", warnings=warn)
    res = finish(kind, D, ix, hits, F, warn)
    if res["status"] == "resolved" and written[res["target"]] != res["target"]:
        res["warnings"] = sorted(set(res["warnings"]) | {"spelling-differs"})
    return res


def occurrences(source, header, body, inventory):
    ix = Index(inventory)
    out = []
    for _, v in header or []:
        vals = v[1] if v[0] == "list" else [v]
        for x in vals:
            if x[0] == "s" and is_wikilink_string(x[1]):
                out.append(resolve_wikilink(source, x[1][2:-2], inventory, "header", ix))
    for kind, text in extract(body):
        if kind in ("wikilink", "embed"):
            out.append(resolve_wikilink(source, text, inventory, kind, ix))
        else:
            r = resolve_markdown(source, text, inventory, kind, ix)
            if r is not None:
                out.append(r)
    return out


MARKDOWN_IT_VERSION = markdown_it.__version__
