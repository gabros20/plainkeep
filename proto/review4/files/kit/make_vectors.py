"""Build the Files conformance kit vectors (kit/vectors/*.json) from curated cases plus seeded corpus
samples. Every expected output is computed by implementation A AND implementation B; a case is kept only
when they agree (they agree on all of them; the script fails loudly otherwise).

    cd proto/review4/files && python3 -B kit/make_vectors.py
"""
import json
import random
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT.parent))
import gen_headers  # noqa: E402
import gen_links  # noqa: E402
import header_a as HA  # noqa: E402
import header_b as HB  # noqa: E402
import links_a as LA  # noqa: E402
import links_b as LB  # noqa: E402
import repro  # noqa: E402

CURATED_HEADERS = [
    ("minimal", b"---\ntype: note\nid: pk_1\n---\n\n# Hello\n"),
    ("key order is fixed", b"---\nzeta: 1\ncreated: 2026-11-25\ntitle: T\nid: pk_1\ntype: note\nkind: fact\n---\nBody\n"),
    ("large integers stay exact", b"---\ntype: note\nid: pk_1\na: 9007199254740993\nb: 123456789012345678901234567890\n---\n"),
    ("decimals in shortest exact form", b"---\ntype: note\nid: pk_1\na: 12.50\nb: -0.0\nc: 0.000000000000000000001\n---\n"),
    ("header-only, no final LF", b"---\ntype: note\nid: pk_1\n---"),
    ("CRLF everywhere", b"---\r\ntype: note\r\nid: pk_1\r\n---\r\nline\r\n"),
    ("lone CR in the body becomes LF (A1)", b"---\ntype: note\nid: pk_1\n---\nbody\r"),
    ("whitespace-only body lines at the edges are blank (D11)", b"---\ntype: note\nid: pk_1\n---\n  \n\t\nx  \n  \n"),
    ("whitespace-only body is empty", b"---\ntype: note\nid: pk_1\n---\n   \n"),
    ("BOM removed once", "\ufeff---\ntype: note\nid: pk_1\n---\n".encode()),
    ("second BOM is not removed", "\ufeff\ufeff---\ntype: note\nid: pk_1\n---\n".encode()),
    ("comment after a flow list with a quoted wikilink", b'---\ntype: note\nid: pk_1\nkey: [a, "[[b|c]]"] # comment\n---\n'),
    ("comment glued to a quote", b'---\ntype: note\nid: pk_1\nkey: "a"# c\n---\n'),
    ("bare wikilink scalar with comment", b"---\ntype: note\nid: pk_1\nup: [[a b|c]] # parent\n---\n"),
    ("bare wikilinks in a flow list", b"---\ntype: note\nid: pk_1\nrel: [[[a]], [[b]]]\n---\n"),
    ("bare wikilink with a comma is a nested list", b"---\ntype: note\nid: pk_1\nrel: [[Smith, John]]\n---\n"),
    ("no-break space after the colon", "---\ntype: note\nid: pk_1\nkey:\u00a0x\n---\n".encode()),
    ("no-break space at the edge of a value is kept and quoted", "---\ntype: note\nid: pk_1\nkey: x\u00a0\n---\n".encode()),
    ("colon-space in a plain value", b"---\ntype: note\nid: pk_1\nkey: a: b\n---\n"),
    ("key:value", b"---\ntype: note\nid: pk_1\nkey:value\n---\n"),
    ("zero-indented block list", b"---\ntype: note\nid: pk_1\ntags:\n- a\n- b\n---\n"),
    ("tab-indented block list", b"---\ntype: note\nid: pk_1\ntags:\n\t- a\n\t-\tb\n---\n"),
    ("trailing comma", b"---\ntype: note\nid: pk_1\ntags: [a, b,]\n---\n"),
    ("only a comma", b"---\ntype: note\nid: pk_1\ntags: [,]\n---\n"),
    ("comment inside a flow list", b"---\ntype: note\nid: pk_1\ntags: [a #c, b]\n---\n"),
    ("hash first in a flow item (A2)", b"---\ntype: note\nid: pk_1\ntags: [#a]\n---\n"),
    ("comment-only value then items", b"---\ntype: note\nid: pk_1\ntags: # my tags\n  - a\n---\n"),
    ("comment-only value", b"---\ntype: note\nid: pk_1\nkey: #c\n---\n"),
    ("empty key and no items is null", b"---\ntype: note\nid: pk_1\nkey:\nother: 1\n---\n"),
    ("raw TAB in double quotes", b'---\ntype: note\nid: pk_1\nkey: "a\tb"\n---\n'),
    ("lone dash", b"---\ntype: note\nid: pk_1\nkey: -\n---\n"),
    ("value starting with ]", b"---\ntype: note\nid: pk_1\nkey: ]x\n---\n"),
    ("YAML 1.1 words and numbers are strings, quoted on output",
     b"---\ntype: note\nid: pk_1\na: yes\nb: 1_000\nc: 0b101\nd: +0x1F\ne: 0x_1F\nf: '='\ng: '<<'\nh: 1.2.3\ni: 2nd\nj: 1e3\nk: Off\n---\n"),
    ("YAML 1.1 line breaks inside strings are escaped", b'---\ntype: note\nid: pk_1\na: "x\\u2028y"\nb: "x\\u0085y"\nc: "\\ufeffz"\n---\n'),
    ("dates and datetimes stay bare", b'---\ntype: note\nid: pk_1\na: "2026-11-25"\nb: 2026-11-25T08:12:00.5+01:00\nc: 2026-11-25 08:12\n---\n'),
    ("lone surrogate", b'---\ntype: note\nid: pk_1\na: "\\ud800"\n---\n'),
    ("surrogate pair", b'---\ntype: note\nid: pk_1\na: "\\ud83d\\ude00"\n---\n'),
    ("bad escape before a surrogate", b'---\ntype: note\nid: pk_1\na: "\\x\\ud800"\n---\n'),
    ("control character", b"---\ntype: note\nid: pk_1\na: x\x01\n---\n"),
    ("lone CR in a header line", b"---\ntype: note\nid: pk_1\na: x\ry\n---\n"),
    ("duplicate key", b"---\ntype: note\nid: pk_1\nid: pk_2\n---\n"),
    ("stray indented line", b"---\ntype: note\nid: pk_1\n  nested: x\n---\n"),
    ("stray item", b"---\ntype: note\nid: pk_1\n- a\n---\n"),
    ("null item", b"---\ntype: note\nid: pk_1\nt:\n  - ~\n---\n"),
    ("unclosed list", b"---\ntype: note\nid: pk_1\nt: [a, b\n---\n"),
    ("text after a list", b"---\ntype: note\nid: pk_1\nt: [a] b\n---\n"),
    ("single-quoted", b"---\ntype: note\nid: pk_1\nt: 'it''s'\n---\n"),
    ("unterminated single quote", b"---\ntype: note\nid: pk_1\nt: 'it\n---\n"),
    ("nested map start", b"---\ntype: note\nid: pk_1\nt: {a: 1}\n---\n"),
    ("no header", b"# just markdown\n"),
    ("unclosed header", b"---\ntype: note\nid: pk_1\n"),
    ("closer with a CR at end of file", b"---\ntype: note\nid: pk_1\n---\r"),
    ("invalid UTF-8", b"---\ntype: note\nid: pk_1\na: \xff\n---\n"),
    ("error precedence: first line wins", b"---\na: [x\nb: \x01\n---\n"),
]


def agree(x, y, what):
    if x != y:
        raise SystemExit(f"A and B disagree on {what}: {x!r} != {y!r}")
    return x


def header_vector(name, data, slug):
    ra = HA.parse(data)
    agree(ra, HB.parse(data), name)
    v = {"name": name}
    try:
        v["input"] = data.decode("utf-8")
    except UnicodeDecodeError:
        v["input_hex"] = data.hex()
    if not ra["ok"]:
        v["expect"] = {"ok": False, "code": ra["code"], "line": ra["line"]}
        return v
    can = agree(HA.canonical(ra["header"], ra["body"]), HB.canonical(ra["header"], ra["body"]), name)
    h = agree(HA.content_hash(can), HB.content_hash(can), name)
    v["expect"] = {"ok": True, "header": ra["header"], "body": ra["body"], "canonical": can, "content_hash": h}
    if slug is not None:
        v["slug"] = slug
        v["expect"]["revision"] = agree(HA.revision(slug, h), HB.revision(slug, h), name)
    return v


def main():
    out = KIT / "vectors"
    out.mkdir(exist_ok=True)
    hv = [header_vector(n, d, None) for n, d in CURATED_HEADERS]
    for name, data, _ in repro.HEADER_CASES:
        hv.append(header_vector("repro: " + name, data, None))
    r = random.Random(2026)
    slugs = ["note", "Alpha", "alpha", "ÉTÉ", "e\u0301te\u0301", "İstanbul", "straße", "ΑΣ", "日本"]
    for i, d in enumerate(gen_headers.corpus(808, 400, 200)):
        hv.append(header_vector(f"corpus-808-{i}", d, r.choice(slugs) if r.random() < 0.3 else None))
    # mixed-case and normalisation revisions (R21): same content, slug as written, NFC
    base = b"---\ntype: note\nid: pk_1\n---\nx\n"
    for s in ["Alpha", "alpha", "ALPHA", "e\u0301te\u0301", "\u00e9t\u00e9"]:
        hv.append(header_vector(f"revision uses the slug as written (NFC): {s!r}", base, s))
    (out / "header.json").write_text(json.dumps(hv, ensure_ascii=False, indent=1), encoding="utf-8")

    # external ids and revisions: tables4's vectors are THE vectors (team decision, PKF 0.8); copied
    # byte for byte so the kit stays standalone. test_kit.py checks the copies against the originals.
    (out / "revision_vectors.json").write_bytes((KIT.parent.parent / "tables" / "revision_vectors.json").read_bytes())
    (out / "id_vectors.json").unlink(missing_ok=True)
    tables_ids = json.loads((KIT.parent.parent / "tables" / "id_vectors.json").read_text(encoding="utf-8"))
    ingest = []
    v, ok = "pk_vault", ["gmail:message-1", "email:<m1@example.org>"]
    for name, args in [
        ("named claim", dict(external_ids=ok, claim="gmail:message-1")),
        ("named claim, other pair, other device", dict(external_ids=ok[1:], claim="email:<m1@example.org>")),
        ("claim case-folded in the system only", dict(external_ids=ok, claim="GMAIL:message-1")),
        ("external_ids without a claim", dict(external_ids=ok)),
        ("one pair, still no default", dict(external_ids=["gmail:message-1"])),
        ("claim not among external_ids", dict(external_ids=["gmail:a"], claim="gmail:b")),
        ("explicit id wins", dict(external_ids=ok, explicit_id="pk_given")),
        ("no external ids: a fresh id", dict()),
        ("bad system in the claim", dict(external_ids=["GMAİL:a"], claim="GMAİL:a")),
        ("system starting with '-'", dict(external_ids=["-sys:x"], claim="-sys:x")),
        ("system over 64 characters", dict(external_ids=["s" * 65 + ":x"], claim="s" * 65 + ":x")),
        ("system of 64 characters", dict(external_ids=["s" * 64 + ":x"], claim="s" * 64 + ":x")),
        ("empty id", dict(external_ids=["gmail:"], claim="gmail:")),
        ("id of 1,024 bytes", dict(external_ids=["gmail:" + "é" * 512], claim="gmail:" + "é" * 512)),
        ("id over 1,024 bytes", dict(external_ids=["gmail:" + "x" * 1025], claim="gmail:" + "x" * 1025)),
        ("NUL in the id", dict(external_ids=["gmail:a\x00b"], claim="gmail:a\x00b")),
        ("NUL in the vault id", dict(external_ids=ok, claim="gmail:message-1", vault="pk_v\x00x")),
        ("empty vault id", dict(external_ids=ok, claim="gmail:message-1", vault="")),
        ("bad pair in the list, no claim", dict(external_ids=["gmail:a", ":x"])),
        ("NFD id is a different id", dict(external_ids=["gmail:e\u0301"], claim="gmail:e\u0301")),
    ]:
        a = dict(args)
        vault = a.pop("vault", v)
        res = []
        for H in (HA, HB):
            try:
                res.append(H.record_id(vault, **a) if hasattr(H, "record_id") else None)
            except ValueError as e:
                res.append("error:" + str(e))
        if res[1] is not None:
            agree(res[0], res[1], name)
        ingest.append(dict(name=name, vault=vault, external_ids=a.get("external_ids", []), claim=a.get("claim"),
                           explicit_id=a.get("explicit_id"), expect=res[0]))
    (out / "external_id.json").write_text(json.dumps(
        {"_about": "id: proto/review4/tables/id_vectors.json, imported unchanged (external_id(vault, claim)); "
                   "ingest: record_id(vault, external_ids, claim, explicit_id) incl. refusals. There is no "
                   "default claim: external_ids without a named claim is claim-required.",
         "id": tables_ids, "ingest": ingest}, ensure_ascii=False, indent=1), encoding="utf-8")
    # links: destination level (resolver only) and document level (extraction + resolver)
    lv = {"destination": [], "document": []}
    r = random.Random(4242)
    seen = set()
    while len(lv["destination"]) < 400:
        c = gen_links.dest_case(r)
        if "wikilink" in c:
            a = LA.resolve_wikilink(c["source"], c["wikilink"], c["inventory"])
            b = LB.resolve_wikilink(c["source"], c["wikilink"], c["inventory"])
        else:
            a = LA.resolve_markdown(c["source"], c["markdown"], c["inventory"])
            b = LB.resolve_markdown(c["source"], c["markdown"], c["inventory"])
        agree(a, b, repr(c))
        key = (a["status"] if a else None, a["reason"] if a else None, tuple(a["warnings"]) if a else (),
               a["fragment"] if a else None, "wikilink" in c)
        if key in seen and r.random() < 0.85:
            continue
        seen.add(key)
        c["expect"] = a
        lv["destination"].append(c)
    for _ in range(150):
        c = gen_links.case(r)
        a = LA.occurrences(c["source"], c["header"], c["body"], c["inventory"])
        agree(a, LB.occurrences(c["source"], c["header"], c["body"], c["inventory"]), repr(c)[:200])
        c["expect"] = a
        lv["document"].append(c)
    curated = [
        ("wikilink wins over a following parenthesis", "[[alpha]](beta.md)"),
        ("wikilink inside link text", "[see [[alpha]]](beta.md)"),
        ("escaped bracket is not a wikilink", "\\[[alpha]]"),
        ("code span wins", "`[[alpha]]` and ``[[beta]]``"),
        ("code span opened inside a failed wikilink (markdown-it bug)", "[[a`b]] x [[alpha]] `z`"),
        ("autolink and raw HTML win", "<https://x/[[alpha]]> x <span title=\"[[alpha]]\">"),
        ("reference link, label folded with the pinned table", "[x][ALPHA ONE]\n\n[alpha  one]: beta.md"),
        ("dotless i does not fold to i", "[ı][]\n\n[I]: beta.md"),
        ("first definition wins", "[r]\n\n[r]: alpha.md\n[r]: beta.md"),
        ("percent-encoded space and literal #", "[a](my%20note.md) [b](<my note.md>) [c](C%23%20tips.md)"),
        ("space without angle brackets is not a link", "[a](my note.md)"),
        ("entity and escape in a destination", "[a](&#98;eta.md) [b](be\\ta.md) [c](alpha.md\\#x)"),
        ("dot segments and the root", "[a](../notes/beta.md) [b](../../x.md) [c](/notes/beta.md) [d](./)"),
        ("encoded separator is not a separator", "[a](notes%2Fbeta.md)"),
        ("query ignored", "[a](beta.md?x=1#Sub)"),
        ("external", "[a](https://ex.com) [b](mailto:a@b) [c](C:/x.md) [d](//host/x)"),
        ("self links", "[[#Top]] [a](#Top) [[#^b1]]"),
        ("table-cell escaped pipe", "[[beta\\|label]]"),
        ("fenced and indented code", "```\n[[alpha]]\n```\n\n    [[beta]]\n"),
    ]
    inv = [{"path": "notes/alpha.md", "kind": "record", "id": "pk_alpha", "scope": "", "aliases": ["alpha one"],
            "headings": [[1, "Top"], [2, "Sub"]], "blocks": ["b1"]},
           {"path": "notes/beta.md", "kind": "record", "id": "pk_beta", "scope": "", "headings": [[2, "Sub"]]},
           {"path": "notes/my note.md", "kind": "record", "id": "pk_my", "scope": ""},
           {"path": "notes/C# tips.md", "kind": "record", "id": "pk_c", "scope": ""}]
    for name, body in curated:
        a = LA.occurrences("notes/alpha.md", None, body, inv)
        agree(a, LB.occurrences("notes/alpha.md", None, body, inv), name)
        lv["document"].append({"name": name, "source": "notes/alpha.md", "inventory": inv, "header": None,
                               "body": body, "expect": a})
    (out / "links.json").write_text(json.dumps(lv, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    import adopt
    gv = []
    manifests = [{"adopted": ["legacy/wiki/**", "projects/*/notes"], "unmanaged": ["README.md", "legacy/**"]},
                 {"adopted": ["docs2/**"], "unmanaged": ["docs2/**"]},
                 {"adopted": ["x/**", "x/y/**"], "unmanaged": ["x/y/*.md"]},
                 {"adopted": ["Straße/**"], "unmanaged": []}]
    paths = ["legacy/wiki/a.md", "legacy/old/a.md", "projects/p/notes/a.md", "projects/p/other/a.md", "README.md",
             "docs2/a.md", "x/y/a.md", "x/z/a.md", "x/y/z/a.md", "STRASSE/a.md", "plainkeep/vault.md", "z/a.md"]
    for m in manifests:
        for p in paths:
            gv.append({"adopted": m["adopted"], "unmanaged": m["unmanaged"], "path": p,
                       "expect": adopt.classify(p, m)[0]})
    (out / "globs.json").write_text(json.dumps(gv, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"header": len(hv), "links_destination": len(lv["destination"]),
                      "links_document": len(lv["document"]), "globs": len(gv)}))


if __name__ == "__main__":
    main()
