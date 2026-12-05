"""Seeded generator of link cases for the R20 differential: a small vault inventory, a source record, and
a Markdown body (plus sometimes a header) whose links exercise L1-L6.

The body grammar is restricted to what both implementations claim (GRAMMAR.md L1 and the brief to B):
paragraphs, ATX headings, fenced and indented code, link reference definitions; no lists, block quotes,
setext headings, thematic breaks, HTML blocks or tables.
"""
import random
import unicodedata
from urllib.parse import quote as _pq

NAMES = ["alpha", "beta", "Gamma", "my note", "My Note", "Äpfel", "äpfel", "straße", "STRASSE", "C# tips",
         "50% off", "a#b", "dotted.name", "ıi", "Ii", "日本", "x y", "index", "README", "q?x", "semi;colon",
         "paren(1)", "e\u0301te", "\u00e9te", "tab\tname", "plus+name", "ΣΑΣ", "σας", "Kelvin\u212a", "MAIN",
         "intro", "a[b]", "back`tick", "amp&co", "pct%41", "dash-name", "under_score", "trailing.", "x"]
HEADINGS = ["Top", "Sub", "C# tips", "Ünïcode", "Same", "Same", "  spaced   out ", "Intro", "ı", "I"]
BLOCKS = ["b1", "blk-2", "Ab3"]


def _nfd(s):
    return unicodedata.normalize("NFD", s)


def inventory(r):
    inv = []
    used = set()

    def add(e):
        if e["path"] not in used:
            used.add(e["path"])
            inv.append(e)

    def heads():
        hs = []
        for _ in range(r.randint(0, 4)):
            hs.append([r.choice([1, 2, 2, 3]), r.choice(HEADINGS)])
        return hs

    for _ in range(r.randint(2, 6)):
        n = r.choice(NAMES)
        add({"path": f"notes/{n}.md", "kind": "record", "id": f"pk_n{len(inv)}", "scope": "",
             "aliases": r.sample(NAMES, r.choice([0, 0, 0, 1, 2])), "headings": heads(),
             "blocks": r.sample(BLOCKS, r.randint(0, 2))})
    for _ in range(r.randint(0, 3)):
        n = r.choice(NAMES)
        f = r.choice(["docs/api", "docs/infra", "Docs/API"])
        add({"path": f"{f}/{n}.md", "kind": "record", "id": f"pk_f{len(inv)}", "scope": f,
             "aliases": r.sample(NAMES, r.choice([0, 0, 1])), "headings": heads(), "blocks": []})
    if r.random() < 0.5:
        pkg = r.choice(["book-a", "book-b", "Book-A"])
        add({"path": f"books/{pkg}/MAIN.md", "kind": "record", "id": f"pk_p{len(inv)}", "scope": "",
             "name": pkg, "aliases": [], "headings": heads(), "blocks": []})
        for _ in range(r.randint(1, 3)):
            n = r.choice(NAMES)
            add({"path": f"books/{pkg}/chapters/{n}.md", "kind": "record", "id": f"pk_m{len(inv)}",
                 "scope": f"books/{pkg}", "aliases": [], "headings": heads(), "blocks": []})
    for _ in range(r.randint(0, 3)):
        n = r.choice(NAMES)
        kind = r.choice(["unenrolled", "record"])
        add({"path": f"legacy/wiki/{n}.md", "kind": kind, "id": None if kind == "unenrolled" else f"pk_l{len(inv)}",
             "scope": "legacy/wiki", "aliases": [], "headings": heads(), "blocks": []})
    for _ in range(r.randint(0, 4)):
        n = r.choice(NAMES)
        ext = r.choice(["png", "pdf", "PNG", "canvas"])
        where = r.choice(["attachments", "notes", "docs/api"])
        add({"path": f"{where}/{n}.{ext}", "kind": "asset", "id": None,
             "scope": "docs/api" if where == "docs/api" else "", "aliases": [], "headings": [], "blocks": []})
    if r.random() < 0.4:
        add({"path": r.choice(["README.md", "ext/guide.md", "ext/My Note.md"]), "kind": "unmanaged", "id": None,
             "headings": [[1, "Top"]], "blocks": []})
    if r.random() < 0.3:
        add({"path": r.choice(["notes/link.md", "notes/alpha-link.md", "attachments/ln.png"]), "kind": "symlink",
             "id": None})
    if r.random() < 0.15:
        add({"path": "mnt/beta.md", "kind": "other-volume", "id": None})
    if r.random() < 0.1 and inv:                                 # a non-conformant duplicate (two copies)
        e = dict(r.choice([x for x in inv if x["kind"] == "record"] or inv))
        if e["kind"] == "record":
            e["path"] = "notes2/" + e["path"].rsplit("/", 1)[-1]
            e["id"] = e["id"] + "x" if e["id"] else None
            e["scope"] = "" if e.get("scope") == "" else e.get("scope")
            add(e)
    return inv


def stem(p):
    s = p.rsplit("/", 1)[-1]
    return s[:-3] if s.endswith(".md") else s


def pct(s, r):
    k = r.random()
    if k < 0.4:
        return _pq(s, safe="/")                       # spaces, '#', '%', non-ASCII encoded
    if k < 0.6:
        return s.replace(" ", "%20").replace("#", "%23")
    if k < 0.7:
        return s.replace(" ", "%20").replace("#", "%23").replace("%", "%25") if "%" in s else s
    return s


def relpath(src, dst):
    a = src.split("/")[:-1]
    b = dst.split("/")
    i = 0
    while i < len(a) and i < len(b) - 1 and a[i] == b[i]:
        i += 1
    return "/".join([".."] * (len(a) - i) + b[i:])


def case_jitter(s, r):
    k = r.random()
    if k < 0.15:
        return s.upper()
    if k < 0.3:
        return s.lower()
    if k < 0.4:
        return _nfd(s)
    return s


def wiki_form(src, e, r):
    p = e["path"]
    name = e.get("name") or stem(p)
    np = p[:-3] if p.endswith(".md") else p
    k = r.random()
    if k < 0.35:
        t = case_jitter(name, r)
    elif k < 0.45:
        t = name + r.choice([".md", ".md", ".MD", ".Md"])
    elif k < 0.6:
        t = "/".join(np.split("/")[-r.randint(1, len(np.split("/"))):])
    elif k < 0.67:
        t = "/" + np
    elif k < 0.75:
        t = relpath(src, np)
        if not t.startswith("."):
            t = "./" + t
    elif k < 0.8 and e.get("aliases"):
        t = r.choice(e["aliases"])
    else:
        t = r.choice(NAMES + ["", " alpha ", "../../x", "a//b", "./", "/notes/../x", "..", "notes/./alpha"])
    if r.random() < 0.3:
        hs = e.get("headings") or [[1, "Nope"]]
        t += "#" + r.choice([hs[0][1], "^" + r.choice(BLOCKS), "Top#Sub", "", "nope", r.choice(HEADINGS)])
    if r.random() < 0.25:
        t += r.choice(["|label", "\\|label", "|", "|a|b"])
    return t


def md_dest(src, e, r):
    p = e["path"]
    k = r.random()
    if k < 0.45:
        d = relpath(src, p)
    elif k < 0.6:
        d = "/" + p
    elif k < 0.7:
        d = relpath(src, p[:-3] if p.endswith(".md") else p)
    elif k < 0.75:
        d = "./" + relpath(src, p)
    else:
        d = r.choice(["https://ex.com/a b", "mailto:x@y", "C:/x.md", "//host/x", "#Top", "?q", "../../../x.md",
                      "a%2Fb.md", "dir/", "a//b.md", "%ff.md", "%zz.md", "x.md?y#Sub", "./", ".", "..", ""])
        if r.random() < 0.5:
            return d, r.choice(["plain", "angle"])
    if r.random() < 0.3:
        d = case_jitter(d, r)
    if r.random() < 0.25:
        hs = e.get("headings") or [[1, "Nope"]]
        d += "#" + r.choice([pct(hs[0][1], r), "^b1", "Top#Sub", "nope", ""])
    if r.random() < 0.1:
        d = d.replace(".md", ".md?x=1", 1)
    return d, r.choice(["pct", "pct", "angle", "plain", "escape", "entity"])


def render_dest(d, style, r):
    if style == "pct":
        return pct(d, r) if " " in d or "#" in d.split("#")[0] or "%" in d else d
    if style == "angle":
        return "<" + d.replace("<", "").replace(">", "") + ">"
    if style == "escape":
        return d.replace("(", "\\(").replace(")", "\\)").replace(" ", "%20")
    if style == "entity":
        return d.replace("#", "&#35;", 1).replace(" ", "%20") if "#" in d else d.replace(" ", "%20").replace("a", "&#97;", 1)
    return d


TEXTS = ["see", "the *note*", "x `code` y", "a [[nested]] b", "**bold**", "ünï", "", "t\\]", "1 2 3"]


def inline(src, inv, r, defs):
    e = r.choice(inv)
    k = r.random()
    if k < 0.35:
        w = wiki_form(src, e, r)
        pre = "!" if r.random() < 0.15 else ""
        if r.random() < 0.05:
            pre = "\\"
        return f"{pre}[[{w}]]"
    if k < 0.7:
        d, style = md_dest(src, e, r)
        dd = render_dest(d, style, r)
        title = r.choice(["", "", ' "t"', " 't'", " (t)"])
        img = "!" if r.random() < 0.15 else ""
        txt = r.choice(TEXTS)
        return f"{img}[{txt}]({dd}{title})"
    if k < 0.85:
        d, style = md_dest(src, e, r)
        label = r.choice(["ref", "Ref", "REF ONE", "ref  one", "ı", "I", "ß", "SS", "x" + str(r.randint(0, 3))])
        if r.random() < 0.8:
            defs.append(f"[{case_jitter(label, r)}]: {render_dest(d, style, r)}" + r.choice(["", ' "title"']))
        form = r.random()
        if form < 0.4:
            return f"[{r.choice(TEXTS)}][{label}]"
        if form < 0.7:
            return f"[{label}][]"
        return f"[{label}]"
    return r.choice(["`[[alpha]]`", "``a [[b]] ``", "[[a`b]]", "[[]]", "[[a]b]]", "[t](a b.md)", "<https://x/[[y]]>",
                     "x <span title=\"[[alpha]]\">", "[[alpha]](notes/beta.md)", "[x [[alpha]]](notes/beta.md)",
                     "\\[[alpha]]", "[[alpha|b]]x", "&#91;&#91;alpha]]", "[see [[beta]] too](x.md)", "![[alpha]]"])


def body(src, inv, r):
    blocks = []
    defs = []
    for _ in range(r.randint(1, 4)):
        k = r.random()
        if k < 0.6:
            lines = []
            for _ in range(r.randint(1, 3)):
                parts = [inline(src, inv, r, defs) if r.random() < 0.6 else r.choice(["text", "more words", "a"])
                         for _ in range(r.randint(1, 4))]
                lines.append(" ".join(parts))
            blocks.append("\n".join(lines))
        elif k < 0.72:
            blocks.append(r.choice(["#", "##", "###"]) + " " + r.choice(HEADINGS + ["[[alpha]] head"]))
        elif k < 0.84:
            f = r.choice(["```", "~~~", "````"])
            blocks.append(f + "\n" + inline(src, inv, r, []) + "\n" + r.choice([f, f, "```" if f == "~~~" else "~~~"]))
        else:
            blocks.append("    " + inline(src, inv, r, []))
    if defs:
        pos = r.randrange(len(blocks) + 1)
        blocks.insert(pos, "\n".join(defs))
    sep = r.choice(["\n\n", "\n\n", "\r\n\r\n", "\n\n\n"])
    return sep.join(blocks) + r.choice(["", "\n"])


def header(src, inv, r):
    if r.random() < 0.7:
        return None
    e = r.choice(inv)
    w = wiki_form(src, e, r)
    h = [["type", ["s", "note"]], ["id", ["s", "pk_src"]], ["up", ["s", f"[[{w}]]"]]]
    if r.random() < 0.5:
        h.append(["related", ["list", [["s", f"[[{wiki_form(src, r.choice(inv), r)}]]"]
                                       for _ in range(r.randint(1, 3))] + [["s", "plain"], ["n", "1"]]]])
    return h


def case(r):
    inv = inventory(r)
    srcs = [e for e in inv if e["kind"] in ("record", "unenrolled")]
    src = r.choice(srcs)["path"]
    return {"source": src, "inventory": inv, "header": header(src, inv, r), "body": body(src, inv, r)}


def dest_case(r):
    """A destination-level case: resolver only, no Markdown parsing."""
    inv = inventory(r)
    srcs = [e for e in inv if e["kind"] in ("record", "unenrolled")]
    src = r.choice(srcs)["path"]
    e = r.choice(inv)
    if r.random() < 0.5:
        return {"source": src, "inventory": inv, "wikilink": wiki_form(src, e, r)}
    d, style = md_dest(src, e, r)
    return {"source": src, "inventory": inv, "markdown": d}
