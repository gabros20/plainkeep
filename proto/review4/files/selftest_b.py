"""Hand-written sanity checks for implementation B (run: python3 -B selftest_b.py)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import header_b as H  # noqa: E402
import links_b as L  # noqa: E402

FAILS = []


def check(name, got, want):
    if got != want:
        FAILS.append(name)
        print("FAIL %s\n  got:  %r\n  want: %r" % (name, got, want))


def err(b):
    r = H.parse(b)
    return (r["code"], r["line"]) if not r["ok"] else r


def ok(b):
    r = H.parse(b)
    return r["header"] if r["ok"] else (r["code"], r["line"])


# ---- header ---------------------------------------------------------------
check("encoding", err(b"---\n\xff\n---\n"), ("encoding", -1))
check("no-header empty", err(b""), ("no-header", -1))
check("no-header no LF", err(b"---"), ("no-header", -1))
check("unclosed", err(b"---\na: 1\n"), ("unclosed-header", -1))
check("bom + header-only", H.parse(b"\xef\xbb\xbf---\na: 1\n---"),
      {"ok": True, "header": [["a", ["n", "1"]]], "body": ""})
check("numbers", ok(b"---\na: 12.50\nb: -0.0\nc: 007\n---\n"),
      [["a", ["n", "12.5"]], ["b", ["n", "0"]], ["c", ["s", "007"]]])
check("typing", ok(b"---\na: ~\nb: True\nc: \"12\"\nd: 'it''s'\n---\n"),
      [["a", ["null"]], ["b", ["b", True]], ["c", ["s", "12"]], ["d", ["s", "it's"]]])
check("block list", ok(b"---\ntags:\n  - a\n# c\n- 2\nx:\n---\n"),
      [["tags", ["list", [["s", "a"], ["n", "2"]]]], ["x", ["null"]]])
check("flow list", ok(b"---\nr: [\"[[a]]\", [[b]], c, 1.0,] # c\n---\n"),
      [["r", ["list", [["s", "[[a]]"], ["s", "[[b]]"], ["s", "c"], ["n", "1"]]]]])
check("bare wiki", ok(b"---\ns: [[a]]\n---\n"), [["s", ["s", "[[a]]"]]])
check("wiki comma", err(b"---\ns: [[a, b]]\n---\n"), ("nested-list", 1))
check("stray", err(b"---\n- a\n---\n"), ("stray-line", 1))
check("bad key", err(b"---\nkey:value\n---\n"), ("bad-key-line", 1))
check("dup", err(b"---\na: 1\na: {\n---\n"), ("duplicate-key", 2))
check("ctrl", err(b"---\na: x\rb\n---\n"), ("control-char", 1))
check("crlf ok", ok(b"---\r\na: x\r\n---\r\nbody"), [["a", ["s", "x"]]])
check("lone surrogate", err(b'---\na: "\\ud800x"\n---\n'), ("lone-surrogate", 1))
check("surrogate pair", ok(b'---\na: "\\ud83d\\ude00"\n---\n'), [["a", ["s", "\U0001F600"]]])
check("bad dq", err(b'---\na: "\\x"\n---\n'), ("bad-double-quoted", 1))
check("after quoted", err(b'---\na: "x"y\n---\n'), ("text-after-quoted", 1))
check("nfs map", err(b"---\na: b: c\n---\n"), ("not-flat-scalar", 1))
check("flow nfs before nested", err(b"---\na: [a: b, {\n---\n"), ("not-flat-scalar", 1))
check("flow nested", err(b"---\na: [a, {\n---\n"), ("nested-list", 1))
check("flow empty", err(b"---\na: [a,,b]\n---\n"), ("empty-list-item", 1))
check("flow null", err(b"---\na: [a, null]\n---\n"), ("null-list-item", 1))
check("flow comment", err(b"---\na: [a #x]\n---\n"), ("comment-in-flow-list", 1))
check("flow unclosed", err(b"---\na: [a, b\n---\n"), ("unclosed-list", 1))
check("text after list", err(b"---\na: [a] b\n---\n"), ("text-after-list", 1))
check("item null", err(b"---\na:\n  -\n---\n"), ("null-list-item", 2))

# ---- canonical ------------------------------------------------------------
hdr = [["zeta", ["s", "2024-01-02"]], ["title", ["s", "Hello: world"]],
       ["id", ["s", "abc"]], ["n", ["null"]], ["l", ["list", [["s", "yes"], ["n", "1.50"]]]],
       ["t", ["s", "a\tb\u2028"]]]
check("canonical", H.canonical(hdr, "\r\n  \nline1\r\nline2 \n\n"),
      '---\nid: abc\ntitle: "Hello: world"\nl: ["yes", 1.5]\nn:\nt: "a\\tb\\u2028"\n'
      'zeta: 2024-01-02\n---\n\nline1\nline2 \n')
check("canonical empty body", H.canonical([], " \n\t\n"), "---\n---\n")
check("bare", [H.bare(x) for x in ["abc", "No", "-a", "a b", " a", "2024-01-01T10:00Z", "1a", "é"]],
      [True, False, False, True, False, True, False, True])
check("ext id case", H.external_id("v", "GitHub:B"), H.external_id("v", "github:B"))
check("claim canon", H.canon_claim("Gmail:a:b"), "gmail:a:b")
for bad in ["nocolon", ":x", "g:", "-g:x", "g\u00e9:x", "g:a\x00", "a" * 65 + ":x", "g:" + "x" * 1025]:
    try:
        H.external_id("v", bad)
        check("bad claim " + repr(bad)[:20], "no error", "bad-external-id")
    except ValueError as e:
        check("bad claim " + repr(bad)[:20], str(e), "bad-external-id")
check("name_key", H.name_key("Stra\u00dfe"), "strasse")

# ---- links ----------------------------------------------------------------
inv = [
    {"path": "notes/a.md", "kind": "record", "id": "A", "scope": "", "aliases": ["Old A"],
     "headings": [[1, "Top"], [2, "Sub"], [1, "Other"], [2, "Sub"]], "blocks": ["b1"]},
    {"path": "notes/b.md", "kind": "record", "id": "B", "scope": "", "aliases": [],
     "headings": [], "blocks": []},
    {"path": "proj/x/c.md", "kind": "record", "id": "C", "scope": "proj/x", "aliases": [],
     "headings": [], "blocks": []},
    {"path": "proj/y/c.md", "kind": "record", "id": "C2", "scope": "proj/y", "aliases": [],
     "headings": [], "blocks": []},
    {"path": "img/p.png", "kind": "asset", "id": None, "scope": "", "aliases": [],
     "headings": [], "blocks": []},
    {"path": "raw/u.md", "kind": "unmanaged", "id": None, "aliases": [], "headings": [], "blocks": []},
    {"path": "link.md", "kind": "symlink", "id": None, "aliases": [], "headings": [], "blocks": []},
]


def brief(o):
    return (o["kind"], o["text"], o["status"], o["target"], o["reason"], o["warnings"],
            o["fragment"], o["candidates"])


body = ("# H [[a]]\n\n[see [[b]]](b.md) and ![[p.png]] `[[no]]` \\[[no]]\n"
        "[r][ref] [[a]](x.md) <http://[[no]]>\n\n[ref]: ./a.md#Top#Sub\n\n"
        "```\n[[no]]\n```\n    [[no]]\n")
got = [brief(o) for o in L.occurrences("notes/b.md", [["source", ["s", "[[Old A]]"]]], body, inv)]
check("occurrences", got, [
    ("header", "[[Old A]]"[2:-2], "resolved", "notes/a.md", None, ["stale-link"], "none", []),
    ("wikilink", "a", "resolved", "notes/a.md", None, [], "none", []),
    ("link", "b.md", "resolved", "notes/b.md", None, [], "none", []),
    ("wikilink", "b", "resolved", "notes/b.md", None, [], "none", []),
    ("embed", "p.png", "resolved", "img/p.png", None, [], "none", []),
    ("link", "./a.md#Top#Sub", "resolved", "notes/a.md", None, [], "ok", []),
    ("wikilink", "a", "resolved", "notes/a.md", None, [], "none", []),
])
check("wiki ambiguous heading", brief(L.resolve_wikilink("notes/b.md", "a#Sub", inv))[6],
      "ambiguous-heading")
check("wiki needs-path", brief(L.resolve_wikilink("notes/b.md", "c", inv))[2:5],
      ("missing", None, "needs-path"))
check("wiki own scope", brief(L.resolve_wikilink("proj/x/c.md", "C", inv))[3], "proj/x/c.md")
check("wiki suffix", brief(L.resolve_wikilink("notes/b.md", "x/c", inv))[3], "proj/x/c.md")
check("wiki root unmanaged", brief(L.resolve_wikilink("notes/b.md", "/raw/u", inv))[5],
      ["unmanaged-target"])
check("wiki bare unmanaged", brief(L.resolve_wikilink("notes/b.md", "u", inv))[4], "no-such-name")
check("wiki outside", brief(L.resolve_wikilink("notes/b.md", "../../x", inv))[4], "outside-vault")
check("wiki self", brief(L.resolve_wikilink("notes/a.md", "#^b1|lbl", inv))[2::4],
      ("self", "ok"))
check("md external", brief(L.resolve_markdown("notes/b.md", "C:/x", inv))[2], "external")
check("md query+case", brief(L.resolve_markdown("notes/b.md", "/Notes/A?x=1", inv))[3:6],
      ("notes/a.md", None, ["query-ignored", "spelling-differs"]))
check("md pct", brief(L.resolve_markdown("notes/b.md", "a%2Fb.md", inv))[4], "bad-path")
check("md bad enc", brief(L.resolve_markdown("notes/b.md", "%FF.md", inv))[4], "bad-encoding")
check("md dir", brief(L.resolve_markdown("notes/b.md", "sub/", inv))[4], "not-a-file")
check("md symlink", brief(L.resolve_markdown("notes/b.md", "/link.md", inv))[4], "symlink")
check("md empty", L.resolve_markdown("notes/b.md", "", inv), None)
check("md alias never", brief(L.resolve_markdown("notes/b.md", "Old%20A", inv))[4], "no-such-path")
check("ref shortcut + bracket", [t[1:] for t in L.body_occurrence_texts(
    "[a [[w]]] [a] [x [y](z)](q)\n\n[a]: d1\n")],
    [("wikilink", "w"), ("link", "d1"), ("link", "z")])
check("code wins", [t[1:] for t in L.body_occurrence_texts("[not `a](b)` x](c)\n")], [("link", "c")])
check("escape+entity dest", [t[1:] for t in L.body_occurrence_texts("[a](x\\_y&amp;.md)\n")],
      [("link", "x_y&.md")])

print("%d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
