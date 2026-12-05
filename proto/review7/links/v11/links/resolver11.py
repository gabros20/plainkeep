"""PKF 0.11 R41 reference link resolver: two pure functions over an inventory.

    navigate(link, source, inventory)  what Obsidian opens (its MetadataCache.getLinkpathDest, read from
                                       app.js of 1.14.4 and 1.15.1, which are identical in logic)
    target(link, source, inventory)    what plainkeep may act on: the stable subset only
    write_form(target, source, inv)    the wikilink text plainkeep writes
    write_markdown_form(...)           the Markdown destination plainkeep writes (relative, percent-encoded)

`link` is the link as written in the note: `[[x#h|label]]`, `![[img.png]]`, `[text](a%20b.md)`,
`![alt](img.png)`. `inventory` is the list of vault-relative file paths (NFC, as Obsidian holds them: its
adapter normalises every path it lists to NFC). Every comparison uses `js_lower`, the ECMAScript
String.prototype.toLowerCase that Obsidian calls (pinned to V8/ICU of Obsidian's Electron, see
CASE_PATCH), and every length is in UTF-16 code units, as JavaScript's `.length`.
"""
import re
import unicodedata

import jscase

# ---------------------------------------------------------------- text primitives (as JavaScript does them)

# Where CPython's str.lower()/NFC differ from V8's toLowerCase()/normalize('NFC') in Obsidian (Electron 43,
# Chrome 150, Unicode 16): measured over every code point by capture.py, pinned in jscase.py by
# make_jscase.py, re-checked by run_all.py. Only characters new in Unicode 16 differ.
CASE_PATCH = jscase.LOWER
_RECOMPOSE = sorted(jscase.NFC_RECOMPOSE.items(), key=lambda kv: -len(kv[0]))

# ECMAScript WhiteSpace + LineTerminator (String.prototype.trim)
_JS_WS = ("\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
          "\u2028\u2029\u202f\u205f\u3000\ufeff")


def js_lower(s):
    if CASE_PATCH and any(c in CASE_PATCH for c in s):
        return "".join(CASE_PATCH.get(c, c.lower()) for c in s)
    return s.lower()       # CPython implements the contextual Final_Sigma rule exactly like ECMA-262


def js_trim(s):
    return s.strip(_JS_WS)


def u16len(s):
    return len(s.encode("utf-16-le")) // 2


def basename(p):            # Obsidian Tl()
    i = p.rfind("/")
    return p if i == -1 else p[i + 1:]


def dirname(p):             # Obsidian Dl()
    i = p.rfind("/")
    return "" if i == -1 else p[:i]


def strip_md(p):            # Obsidian Ci(): drop the last extension
    i = p.rfind(".")
    return p if i in (-1, len(p) - 1, 0) else p[:i]


def ext(p):
    b = basename(p)
    i = b.rfind(".")
    return "" if i in (-1, len(b) - 1, 0) else b[i + 1:].lower()


def js_nfc(s):
    s = unicodedata.normalize("NFC", s)
    for seq, c in _RECOMPOSE:
        if seq in s:
            s = s.replace(seq, c)
    return s


def link_norm(s):           # Obsidian Jl(): NBSP -> space, trim, NFC
    return js_nfc(js_trim(s.replace("\u00a0", " ")))


_URI_RESERVED = set(";/?:@&=+$,#")


def decode_uri(s):
    """ECMAScript decodeURI: decodes %XX UTF-8 sequences except those that decode to a reserved
    character (; / ? : @ & = + $ , #), which stay escaped. A malformed sequence -> None (URIError: in a
    note body Obsidian then records no link at all; in a property value it keeps the undecoded text)."""
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c != "%":
            out.append(c)
            i += 1
            continue
        m = re.match(r"%([0-9A-Fa-f]{2})", s[i:])
        if not m:
            return None
        b = int(m.group(1), 16)
        if b < 0x80:
            ch = chr(b)
            out.append(s[i:i + 3] if ch in _URI_RESERVED else ch)
            i += 3
            continue
        k = 2 if b & 0xE0 == 0xC0 else 3 if b & 0xF0 == 0xE0 else 4 if b & 0xF8 == 0xF0 else 0
        if not k:
            return None
        bs = [b]
        for j in range(1, k):
            m2 = re.match(r"%([0-9A-Fa-f]{2})", s[i + 3 * j:])
            if not m2:
                return None
            bs.append(int(m2.group(1), 16))
        try:
            out.append(bytes(bs).decode("utf-8"))
        except UnicodeDecodeError:
            return None
        i += 3 * k
    return "".join(out)


# ---------------------------------------------------------------- parsing a written link

def _md_destination(inner):
    """CommonMark inline-link destination (+ optional title) inside `(...)`. -> dest or None."""
    t = inner.strip(" \t\n")
    if t.startswith("<"):
        j = t.find(">")
        if j == -1 or "\n" in t[:j] or "<" in t[1:j]:
            return None
        dest, rest = t[1:j], t[j + 1:]
    else:
        depth, j = 0, 0
        while j < len(t):
            c = t[j]
            if c == "\\" and j + 1 < len(t):
                j += 2
                continue
            if c in " \t\n" or ord(c) < 0x20 or c == "\x7f":
                break
            if c == "(":
                depth += 1
            elif c == ")":
                if depth == 0:
                    break
                depth -= 1
            j += 1
        if depth:
            return None
        dest, rest = t[:j], t[j:]
        if not dest:
            return None
    rest = rest.strip(" \t\n")
    if rest and not (len(rest) >= 2 and ((rest[0] == rest[-1] and rest[0] in "\"'") or (rest[0] == "(" and rest[-1] == ")"))):
        return None
    if rest and t[len(t) - len(rest) - 1] not in " \t\n":
        return None
    return dest


def parse_link(raw):
    """-> dict(kind wiki|markdown, embed, link (Obsidian's cached `link`), path, subpath, label), or
    dict(kind, not_a_link=reason) where Obsidian records no link: an external or `scheme:` destination,
    text that is not CommonMark link syntax, or a percent-encoding decodeURI rejects (Obsidian drops it)."""
    embed = raw.startswith("!")
    body = raw[1:] if embed else raw
    if body.startswith("[[") and body.endswith("]]"):          # Obsidian sd()
        inner = body[2:-2]
        i = inner.find("|")
        if i > 0:
            label, o = js_trim(inner[i + 1:]), js_trim(inner[:i])
        else:
            o, label = js_trim(inner), None
        if o.endswith("\\"):
            o = o[:-1]
        o = link_norm(o)
        kind = "wiki"
    else:
        k = body.find("](")
        if not (body.startswith("[") and k > 0 and body.endswith(")")):
            return {"kind": "markdown", "embed": embed, "not_a_link": "syntax"}
        label, dest = body[1:k], _md_destination(body[k + 2:-1])
        if dest is None:
            return {"kind": "markdown", "embed": embed, "not_a_link": "syntax"}
        if not (dest.startswith("./") or dest.startswith("../") or ":" not in dest):   # Obsidian On()
            return {"kind": "markdown", "embed": embed, "not_a_link": "external", "dest": dest}
        dec = decode_uri(dest)
        if dec is None:
            return {"kind": "markdown", "embed": embed, "not_a_link": "bad-encoding", "dest": dest}
        o = link_norm(dec)
        kind = "markdown"
    h = o.find("#")                                             # Obsidian pi() / kt()
    return {"kind": kind, "embed": embed, "link": o,
            "path": o if h == -1 else o[:h], "subpath": "" if h == -1 else o[h:], "label": label}


# ---------------------------------------------------------------- navigate: Obsidian's resolver

def _lookup(e, inventory):
    """Obsidian's candidate step: files whose lowercased name equals the link's lowercased last
    component; when that component has a dot it is tried as written first, then with `.md`."""
    o = js_lower(e)
    a = basename(o)
    s = []
    if "." in a:
        s = [p for p in inventory if js_lower(basename(p)) == a]
    if not s:
        o = js_lower(e + ".md")
        a = basename(o)
        s = [p for p in inventory if js_lower(basename(p)) == a]
    return o, a, s


def linkpath_dest(e, source, inventory):
    """Emulates MetadataCache.getLinkpathDest(e, source). Returns (ordered list, tie) where `tie` is the
    list of paths that share the first place (Obsidian keeps them in its internal file order) or None."""
    if e == "" and source in inventory:
        return [source], None
    if e.startswith("file:") or source.startswith("file:"):
        return [], None
    o, a, s = _lookup(e, inventory)
    if not s:
        return [], None
    if a == o and len(s) == 1:
        return list(s), None
    lo = js_lower(dirname(source))
    if o.startswith("./") or o.startswith("../"):
        if o.startswith("./../"):
            o = o[2:]
        if o.startswith("./"):
            if lo != "":
                lo += "/"
            o = lo + o[2:]
        else:
            while o.startswith("../"):
                o = o[3:]
                lo = dirname(lo)
            if lo != "":
                lo += "/"
            o = lo + o
        ex = [p for p in s if js_lower(p) == o]
        if ex:
            return ex[:1], (ex if len(ex) > 1 else None)
    if o.startswith("/"):
        o = o[1:]
    ex = [p for p in s if js_lower(p) == o]
    if ex:
        return ex[:1], (ex if len(ex) > 1 else None)
    if e.startswith("/"):
        return [], None
    d = [p for p in s if js_lower(p).endswith(o) and js_lower(p).startswith(lo)]
    f = [p for p in s if js_lower(p).endswith(o) and not js_lower(p).startswith(lo)]
    d.sort(key=u16len)
    f.sort(key=u16len)
    out = d + f
    if not out:
        return [], None
    top = d if d else f
    tie = [p for p in top if u16len(p) == u16len(top[0])]
    return out, (tie if len(tie) > 1 else None)


def navigate(link, source, inventory):
    """What Obsidian opens for `link` written in `source`.
    -> {"status": "resolved", "path", "subpath"} | {"status": "host-dependent", "candidates", "order"}
       | {"status": "unresolved", "linkpath"} | {"status": "not-a-link", "reason"}"""
    p = parse_link(link) if isinstance(link, str) else link
    if p.get("not_a_link"):
        return {"status": "not-a-link", "reason": p["not_a_link"]}
    order, tie = linkpath_dest(p["path"], source, inventory)
    if tie:
        return {"status": "host-dependent", "candidates": tie, "order": order, "subpath": p["subpath"]}
    if order:
        return {"status": "resolved", "path": order[0], "subpath": p["subpath"]}
    return {"status": "unresolved", "linkpath": p["path"]}


# ---------------------------------------------------------------- target: the stable subset

def _rel_components(base_dir, rel):
    """Join `rel` (./ ../ segments anywhere, URL semantics) onto base_dir. None when it leaves the vault."""
    parts = [x for x in base_dir.split("/") if x] if base_dir else []
    for seg in rel.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(seg)
    return "/".join(parts)


def _miss(reason, **kw):
    return dict({"status": "missing", "reason": reason}, **kw)


def _target_wiki(e, source, inventory):
    if e == "":
        return {"status": "resolved", "path": source}
    o, a, s = _lookup(e, inventory)
    segs = e.split("/")
    rel = e.startswith("./") or e.startswith("../")
    # `.` and `..` are only meaningful as a leading run; Obsidian does not normalise them elsewhere
    lead = 0
    while lead < len(segs) and segs[lead] in (".", ".."):
        lead += 1
    # Obsidian rewrites only a leading `./`, `./../` or run of `../`; any other dot segment is literal
    if any(x in (".", "..") for x in segs[lead:]) or (lead and not rel) or "." in segs[1:lead]:
        return _miss("bad-path")
    if rel:
        want = _rel_components(dirname(source), "/".join(segs[:lead]))
        if want is None:
            return _miss("outside-vault")
        rest = "/".join(segs[lead:])
        want = (want + "/" + rest) if want else rest
        cand = [p for p in s if js_lower(p) in (js_lower(want), js_lower(want + ".md"))]
        # the name lookup already chose between `x.ext` and `x.ext.md`; honour its choice
        cand = [p for p in cand if js_lower(basename(p)) == a]
        if len(cand) == 1:
            return {"status": "resolved", "path": cand[0]}
        if len(cand) > 1:
            return {"status": "ambiguous", "reason": "case-only-duplicates", "candidates": cand}
        return _miss("no-such-path")
    if e.startswith("/"):
        ex = [p for p in s if js_lower(p) == o[1:]]
        if len(ex) == 1:
            return {"status": "resolved", "path": ex[0]}
        if ex:
            return {"status": "ambiguous", "reason": "case-only-duplicates", "candidates": ex}
        return _miss("no-such-path")
    if not s:
        return _miss("no-such-path" if "/" in e else "no-such-name")
    ex = [p for p in s if js_lower(p) == o]
    if len(ex) == 1:
        return {"status": "resolved", "path": ex[0]}
    if len(ex) > 1:
        return {"status": "ambiguous", "reason": "case-only-duplicates", "candidates": ex}
    if "/" not in o:
        if len(s) == 1:
            return {"status": "resolved", "path": s[0]}
        return {"status": "ambiguous", "reason": "same-name", "candidates": sorted(s)}
    aligned = [p for p in s if js_lower(p).endswith("/" + o)]
    stringsfx = [p for p in s if js_lower(p).endswith(o)]
    if len(aligned) == 1 and len(stringsfx) == 1:
        return {"status": "resolved", "path": aligned[0]}
    if aligned:
        return {"status": "ambiguous", "reason": "same-suffix" if len(aligned) > 1 else "unaligned-competitor",
                "candidates": sorted(stringsfx)}
    if stringsfx:
        return _miss("not-aligned", host_candidates=sorted(stringsfx))
    return _miss("no-such-path")


def _target_markdown(e, source, inventory):
    """A Markdown destination is a real path: relative to the source's folder (or the vault root with a
    leading `/`), `.` and `..` normalised, no `.md` added, no search by name."""
    if e == "":
        return {"status": "resolved", "path": source}
    if e.startswith("/"):
        want = _rel_components("", e[1:])
    else:
        want = _rel_components(dirname(source), e)
    if want is None:
        return _miss("outside-vault")
    hit = [p for p in inventory if js_lower(p) == js_lower(want)]
    if len(hit) == 1:
        r = {"status": "resolved", "path": hit[0]}
        if hit[0] != want:
            r["warnings"] = ["spelling-differs"]
        return r
    if len(hit) > 1:
        return {"status": "ambiguous", "reason": "case-only-duplicates", "candidates": hit}
    if any(js_lower(p) == js_lower(want + ".md") for p in inventory):
        return _miss("needs-extension")
    return _miss("no-such-path")


def target(link, source, inventory):
    """What plainkeep may act on. -> {"status": "resolved", "path", "subpath"[, "warnings"]} |
    {"status": "ambiguous", "reason", "candidates"} | {"status": "missing", "reason"} | {"status": "not-a-link", "reason"}.
    Last step (the agreement guard): a stable answer that Obsidian would not open becomes ambiguous
    (`host-differs`), so target never acts on a file other than the one the person sees."""
    p = parse_link(link) if isinstance(link, str) else link
    if p.get("not_a_link"):
        return {"status": "not-a-link", "reason": p["not_a_link"]}
    e = p["path"]
    r = _target_wiki(e, source, inventory) if p["kind"] == "wiki" else _target_markdown(e, source, inventory)
    if r["status"] == "resolved":
        nav = navigate(p, source, inventory)
        if nav["status"] != "resolved" or nav["path"] != r["path"]:
            got = nav.get("path") or nav.get("candidates") or None
            return {"status": "ambiguous", "reason": "host-differs", "candidates": [r["path"]],
                    "host": got, "host_status": nav["status"]}
        r["subpath"] = p["subpath"]
        if p["kind"] == "wiki" and r["path"] != source and _case_differs(e, r["path"]):
            r.setdefault("warnings", []).append("spelling-differs")
    return r


def _case_differs(e, path):
    last = basename(e)
    return last not in (basename(path), strip_md(basename(path)))


# ---------------------------------------------------------------- the forms plainkeep writes

def write_form(target_path, source, inventory):
    """Wikilink text: the bare name when target() resolves it, else the shortest aligned suffix that
    target() resolves, else the full path. `.md` is dropped for notes, and added back only when the
    shorter spelling would reach a different file (a note `a.b.md` next to an attachment `a.b`)."""
    is_md = target_path.lower().endswith(".md")
    comps = target_path.split("/")
    for k in range(1, len(comps) + 1):
        sfx = "/".join(comps[-k:])
        tries = [strip_md(sfx), sfx] if is_md else [sfx]
        for t in tries:
            r = target("[[%s]]" % t, source, inventory)
            if r["status"] == "resolved" and r["path"] == target_path:
                return t
    return target_path                                          # unreachable with distinct paths


_SAFE = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~!$&'*+,;=:@/")


def _pct(seg):
    out = []
    for ch in seg:
        if ch in _SAFE and ch not in "()":
            out.append(ch)
        else:
            out.extend("%%%02X" % b for b in ch.encode("utf-8"))
    return "".join(out)


def write_markdown_form(target_path, source, inventory):
    """Markdown destination: the real relative path, each segment percent-encoded (UTF-8). Characters
    that decodeURI keeps escaped (; / ? : @ & = + $ , #) are left literal so Obsidian reads them back.
    When the bare relative form would open another file in Obsidian (a same-named note at the vault
    root wins over the sibling), `./` is prepended, which Obsidian resolves as an exact path."""
    src = [x for x in dirname(source).split("/") if x]
    dst = target_path.split("/")
    i = 0
    while i < len(src) and i < len(dst) - 1 and src[i] == dst[i]:
        i += 1
    rel = [".."] * (len(src) - i) + dst[i:]
    form = "/".join(_pct(x) if x != ".." else x for x in rel)
    if ":" in form.split("/")[0] and not form.startswith("../"):
        form = "./" + form
    r = target("[m](%s)" % form, source, inventory)
    if not (r["status"] == "resolved" and r["path"] == target_path):
        form2 = form if form.startswith("../") else "./" + form
        r2 = target("[m](%s)" % form2, source, inventory)
        if r2["status"] == "resolved" and r2["path"] == target_path:
            return form2
    return form
