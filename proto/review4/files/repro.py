"""R20 reproductions on copied 0.7 code (legacy/codec07.py is a copy of proto/kernel/codec.py).

    python3 -B repro.py            prints every reproduction with the readings that disagree

(a) header cases where two careful readers of PKF 0.7 §6 disagree;
(b) values a YAML 1.1 and a YAML 1.2 reader type differently, and what 0.7's quoting rule does with them;
(c) link cases where PKF 0.7 §9 gives no single answer;
(d) the checked-in differential corpus generator and vectors (0.3/0.4 rules) against the R20 rules.
"""
import hashlib
import json
import random
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urljoin

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "legacy"))
import codec07  # noqa: E402  (copy of the 0.7 reference codec)
import yaml  # noqa: E402  PyYAML 6.0.3: a YAML 1.1 reader

import header_a  # noqa: E402
import links_a  # noqa: E402


def old(data):
    """The 0.7 codec's reading: ('ok', header, body) or ('err', message)."""
    try:
        h, b = codec07.parse(data)
        return ("ok", {k: _plain(v) for k, v in h.items()}, b)
    except Exception as e:  # noqa: BLE001
        return ("err", str(e)[:60])


def _plain(v):
    if isinstance(v, list):
        return [_plain(x) for x in v]
    if isinstance(v, codec07.Num):
        return ("n", str(v))
    return v


def new(data):
    r = header_a.parse(data)
    if not r["ok"]:
        return ("err", r["code"], r["line"])
    return ("ok", {k: _newplain(v) for k, v in r["header"]}, r["body"])


def _newplain(v):
    t = v[0]
    if t == "s":
        return v[1]
    if t == "n":
        return ("n", v[1])
    if t == "b":
        return v[1]
    if t == "null":
        return None
    return [_newplain(x) for x in v[1]]


# ------------------------------------------------------------------ (a) header cases
HEADER_CASES = [
    ("comment after a flow list holding a quoted wikilink",
     b'---\ntype: note\nid: pk_1\nkey: [a, "[[b|c]]"] # comment\n---\n',
     "§6.1 strips a trailing ` #comment` only from scalars; YAML reads ['a', '[[b|c]]']"),
    ("comment glued to a closing quote",
     b'---\ntype: note\nid: pk_1\nkey: "a"# c\n---\n',
     "YAML: error (a comment needs preceding whitespace); 0.7 codec: accepted as 'a'"),
    ("bare wikilinks inside a flow list",
     b'---\ntype: note\nid: pk_1\nrel: [[[a]], [[b]]]\n---\n',
     "§6.1 table: `[[...]]` with no comma is a scalar, and a flow list holds scalars -> ['[[a]]','[[b]]']"),
    ("no-break space right after the colon",
     "---\ntype: note\nid: pk_1\nkey: x\n---\n".encode(),
     "§6.1 whitespace is SP/TAB, so `key:` is not followed by whitespace: YAML reads one plain scalar (error)"),
    ("trailing no-break space written bare by the 0.7 canonical form",
     "---\ntype: note\nid: pk_1\nkey: x \n---\n".encode(),
     "0.7 canonical writes `key: x ` bare; a JavaScript reader using String.trim() reads 'x'"),
    ("body ending in a lone CR: 0.7 canonical form is not a fixed point",
     b'---\r\ntype: note\r\nid: pk_1\r\n---\r\nbody\r',
     "C4 keeps a lone CR, then adds LF: CR+LF, which the next pass turns into LF"),
    ("header-only record without a final LF",
     b'---\ntype: note\nid: pk_1\n---',
     "'a header between two lines that are exactly ---': is an unterminated last line a line?"),
    ("whitespace-only body lines",
     b'---\ntype: note\nid: pk_1\n---\n  \n\t\nx\n  \n',
     "§7.5 'leading blank lines removed': CommonMark calls a whitespace-only line blank; 0.7 codec keeps it"),
    ("a whitespace-only body",
     b'---\ntype: note\nid: pk_1\n---\n   \n',
     "0.7 codec: body '   \\n' (non-empty); a blank-line reading: empty body"),
    ("colon-space inside a plain value",
     b'---\ntype: note\nid: pk_1\nkey: a: b\n---\n',
     "§6.1 table: 'anything else ... a string'; the 0.7 codec raises 'not a flat scalar'"),
    ("no space after the colon",
     b'---\ntype: note\nid: pk_1\nkey:value\n---\n',
     "0.7 codec: key='value'; YAML: the line is one plain scalar 'key:value' (error)"),
    ("zero-indented block list (PyYAML's default output)",
     b'---\ntype: note\nid: pk_1\ntags:\n- a\n- b\n---\n',
     "YAML: tags = ['a','b']; 0.7 codec: 'bad key line'; §6.1 shows only indented items"),
    ("trailing comma in a flow list",
     b'---\ntype: note\nid: pk_1\ntags: [a, b,]\n---\n',
     "YAML 1.2: ['a','b']; 0.7 codec: 'empty list item'"),
    ("comment inside a flow list",
     b'---\ntype: note\nid: pk_1\ntags: [a #c, b]\n---\n',
     "YAML: error (the comment eats the rest of the line); 0.7 codec: ['a','b']"),
    ("comment as the whole value, then block items",
     b'---\ntype: note\nid: pk_1\ntags: # my tags\n  - a\n---\n',
     "YAML: tags = ['a']; 0.7 codec: the string '# my tags', then a stray item (error)"),
    ("a value that is only a comment",
     b'---\ntype: note\nid: pk_1\nkey: #c\n---\n',
     "YAML: null; 0.7 codec: the string '#c'"),
    ("raw TAB inside a double-quoted string",
     b'---\ntype: note\nid: pk_1\nkey: "a\tb"\n---\n',
     "§6.1 'JSON escapes only': JSON forbids a raw TAB in a string, YAML allows it; 0.7 codec rejects"),
    ("a lone dash",
     b'---\ntype: note\nid: pk_1\nkey: -\n---\n',
     "YAML: error (a block sequence entry); 0.7 codec: the string '-'"),
    ("a value starting with ]",
     b'---\ntype: note\nid: pk_1\nkey: ]x\n---\n',
     "YAML: error (a flow indicator cannot start a plain scalar); 0.7 codec: the string ']x'"),
]


def run_a():
    out = []
    for name, data, why in HEADER_CASES:
        o, n = old(data), new(data)
        row = {"case": name, "input": data.decode("utf-8", "replace"), "codec07": repr(o), "r20": repr(n), "why": why}
        if o[0] == "ok":
            c1 = codec07.canonical(*codec07.parse(data))
            c2 = codec07.canonical(*codec07.parse(c1.encode()))
            row["codec07_fixed_point"] = c1 == c2
            row["codec07_canonical"] = c1
        if n[0] == "ok":
            r = header_a.parse(data)
            row["r20_canonical"] = header_a.canonical(r["header"], r["body"])
        out.append(row)
    return out


# ------------------------------------------------------------------ (b) YAML 1.1 vs 1.2
CORE12 = [  # YAML 1.2.2 core schema, §10.3.2 (tag resolution), as regular expressions
    ("null", r"null|Null|NULL|~|"),
    ("bool", r"true|True|TRUE|false|False|FALSE"),
    ("int", r"[-+]?[0-9]+"), ("int", r"0o[0-7]+"), ("int", r"0x[0-9a-fA-F]+"),
    ("float", r"[-+]?(\.[0-9]+|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?"),
    ("float", r"[-+]?(\.inf|\.Inf|\.INF)"), ("float", r"\.nan|\.NaN|\.NAN"),
]


def yaml12_type(s):
    for t, rx in CORE12:
        if re.fullmatch(rx, s):
            return t
    return "str"


def yaml11_type(s):
    try:
        v = yaml.safe_load("k: " + s)["k"]
    except Exception as e:  # noqa: BLE001
        return "error:" + type(e).__name__
    return {str: "str", int: "int", float: "float", bool: "bool", type(None): "null"}.get(type(v), type(v).__name__)


YAML_VALUES = ["yes", "No", "on", "OFF", "y", "n", "1e3", "1_000", "0b101", "0o17", "017", "1:20", "+0x1F", "0x_1F",
               "-0x1F", "1.2.3", ".", "=", "<<", "2026-11-25", ".5e3", "1.", "+5", "x y", "x\u0085y", "yEs"]


def run_b():
    rows = []
    for s in YAML_VALUES:
        rows.append({"value": s, "yaml11": yaml11_type(s), "yaml12": yaml12_type(s),
                     "codec07_bare": codec07.bare_ok(s), "r20_bare": header_a.bare(s)})
    return rows


def bare_sweep(n=200000, seed=3):
    """Every string R20 writes bare must load as that same string in PyYAML (1.1) and type as a string
    under the YAML 1.2 core schema, except DATE/DATETIME forms, which PKF writes bare on purpose."""
    r = random.Random(seed)
    alphabet = list("abcxyzABCYNO0123456789-+._~:#[]{},&*!|>'\"%@`=<?/\\ \t") + \
        [" ", " ", "\u0085", "﻿", "é", "ı", "日", "　", "​"]
    words = ["yes", "no", "on", "off", "true", "null", "y", "n", "inf", "nan", "=", "<<"]
    stats = Counter()
    bad = []
    for _ in range(n):
        k = r.random()
        if k < 0.3:
            s = "".join(r.choice(alphabet) for _ in range(r.randint(1, 6)))
        elif k < 0.5:
            w = r.choice(words)
            s = "".join(c.upper() if r.random() < .5 else c for c in w)
        else:
            s = r.choice(["", "-", "+", ".", "0", "1"]) + "".join(r.choice("0123456789._:eEoxb+-") for _ in range(r.randint(1, 5)))
        if not header_a.bare(s):
            stats["quoted"] += 1
            q = header_a.quote(s)
            try:
                v = yaml.safe_load("k: " + q)["k"]
                if v != s:
                    bad.append(("quoted-misread", s, v))
            except Exception as e:  # noqa: BLE001
                bad.append(("quoted-error", s, str(e)[:40]))
            continue
        stats["bare"] += 1
        if header_a.is_date(s) or header_a.is_datetime(s):
            stats["bare-date"] += 1
            continue
        try:
            v = yaml.safe_load("k: " + s)["k"]
        except Exception as e:  # noqa: BLE001
            bad.append(("bare-yaml11-error", s, str(e)[:40]))
            continue
        if v != s:
            bad.append(("bare-yaml11-misread", s, v))
        if yaml12_type(s) != "str":
            bad.append(("bare-yaml12-typed", s, yaml12_type(s)))
        stats["bare-checked"] += 1
    # the same sweep for the 0.7 rule, to count what it gets wrong
    old_bad = Counter()
    r = random.Random(seed)
    for _ in range(n // 4):
        s = "".join(r.choice(alphabet) for _ in range(r.randint(1, 6))) if r.random() < .5 else \
            r.choice(["", "-", "+", ".", "0", "1"]) + "".join(r.choice("0123456789._:eEoxb+-") for _ in range(r.randint(1, 5)))
        if codec07.bare_ok(s) and not (header_a.is_date(s) or header_a.is_datetime(s)):
            try:
                v = yaml.safe_load("k: " + s)["k"]
                if v != s:
                    old_bad["yaml11-misread"] += 1
            except Exception:  # noqa: BLE001
                old_bad["yaml11-error"] += 1
            if yaml12_type(s) != "str":
                old_bad["yaml12-typed"] += 1
    return stats, bad, old_bad


# ------------------------------------------------------------------ (c) links
def link_target_07(link):
    """COPY of proto/review3/tables/store.py link_target (the 0.7 prototype's tokeniser)."""
    t = link.strip()
    if t.startswith("![["):
        t = t[1:]
    if t.startswith("[[") and t.endswith("]]"):
        t = t[2:-2]
    for sep in ("|", "#"):
        t = t.split(sep, 1)[0]
    t = t.strip()
    if t.lower().endswith(".md"):
        t = t[:-3]
    return t


def resolve_07(t, paths):
    """The 0.7 prototype's path rule (store.py resolve, path branch): exact path first, else a unique
    suffix. `paths` are name paths without .md; comparison by name key."""
    k = links_a.pkey(t)
    exact = [p for p in paths if links_a.pkey(p) == k]
    if not exact:
        exact = [p for p in paths if links_a.pkey(p).endswith("/" + k)]
    return exact[0] if len(exact) == 1 else ("ambiguous" if exact else "missing")


NAIVE_MD = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")


def run_c():
    rows = []
    inv = [{"path": "notes/C# tips.md", "kind": "record", "id": "pk_c", "scope": ""},
           {"path": "notes/my note.md", "kind": "record", "id": "pk_m", "scope": ""},
           {"path": "notes/50% off.md", "kind": "record", "id": "pk_p", "scope": ""},
           {"path": "notes/a.md", "kind": "record", "id": "pk_a", "scope": ""},
           {"path": "x.md", "kind": "unmanaged", "id": None},
           {"path": "docs/api/index.md", "kind": "record", "id": "pk_d", "scope": "docs/api"}]
    src = "notes/a.md"

    def r20(body):
        return [(o["kind"], o["text"], o["status"], o["target"] or o["reason"]) for o in
                links_a.occurrences(src, None, body, inv)]

    def naive(body):
        return [m.group(2) for m in NAIVE_MD.finditer(body)]

    cases = [
        ("space in a Markdown destination", "[t](my note.md)",
         {"regex reader of the §9.3 table": naive("[t](my note.md)"), "CommonMark (R20)": r20("[t](my note.md)")}),
        ("percent-encoded space", "[t](my%20note.md)",
         {"no decoding (literal file name)": "notes/my%20note.md -> missing", "R20": r20("[t](my%20note.md)")}),
        ("literal # in a file name, wikilink", "[[C# tips]]",
         {"0.7 tokeniser": f"target {link_target_07('[[C# tips]]')!r}, heading ' tips'",
          "R20": r20("[[C# tips]]") + r20("[t](C%23%20tips.md)")}),
        ("percent in a wikilink", "[[50%25 off]]",
         {"decoded": "50% off -> notes/50% off.md", "R20 (wikilinks are never decoded)": r20("[[50%25 off]]")}),
        ("'..' above the root", "[t](../../x.md)",
         {"RFC 3986 / urljoin clamps at the root": unquote(urljoin("http://v/notes/a.md", "../../x.md"))[len("http://v/"):],
          "R20": r20("[t](../../x.md)")}),
        ("reference-style link", "[t][r]\n\n[r]: my%20note.md",
         {"§9.3 table (inline forms only)": naive("[t][r]\n\n[r]: my%20note.md"), "R20": r20("[t][r]\n\n[r]: my%20note.md")}),
        ("escaped pipe (table cell form)", "[[a\\|label]]",
         {"0.7 tokeniser": link_target_07("[[a\\|label]]"), "R20": r20("[[a\\|label]]")}),
        ("wikilink followed by a parenthesis", "[[a]](notes/my%20note.md)",
         {"CommonMark without the extension": "[ + link 'a' to my%20note.md + ]", "R20": r20("[[a]](my%20note.md)")}),
        ("reference label folding", "[ı][]\n\n[I]: my%20note.md",
         {"markdown-it / commonmark.js toLowerCase().toUpperCase()": "link to my note.md",
          "R20 (pinned full case fold)": r20("[ı][]\n\n[I]: my%20note.md")}),
    ]
    for name, body, readings in cases:
        rows.append({"case": name, "body": body, "readings": {k: repr(v) for k, v in readings.items()}})
    # full vs suffix path: the 0.7 prototype silently retargets when a new full-path match appears
    before = ["docs/api/index"]
    after = ["docs/api/index", "api/index"]
    rows.append({"case": "suffix path, then a full-path match appears", "body": "[[api/index]]", "readings": {
        "0.7 prototype before": resolve_07("api/index", before), "0.7 prototype after": resolve_07("api/index", after),
        "R20 after": links_a.resolve_wikilink(src, "api/index", inv + [
            {"path": "api/index.md", "kind": "record", "id": "pk_x", "scope": "api"}])["status"]}})
    return rows


# ------------------------------------------------------------------ (d) the checked-in corpus and vectors
def run_d(n_valid=20000, n_mut=20000, seed=42):
    import gen_cases  # legacy/gen_cases.py, the copied 0.3/0.4 corpus generator
    r = random.Random(seed)
    stats = Counter()
    examples = {}
    base = []
    docs = []
    for _ in range(n_valid):
        d = gen_cases.gen_doc(r)
        base.append(d)
        docs.append((d, gen_cases.gen_slug(r)))
    acc = [d for d in base if gen_cases.run_doc(d, "x")["ok"]]
    for _ in range(n_mut):
        src = r.choice(acc if acc and r.random() < 0.85 else base)
        docs.append((gen_cases.mutate(src, r), gen_cases.gen_slug(r)))
    for d, slug in docs:
        o = gen_cases.run_doc(d, slug)
        n = header_a.parse(d)
        stats["docs"] += 1
        if o["ok"] != n["ok"]:
            k = ("accept-differs", o.get("err", "ok"), n.get("code", "ok"))
            stats[k] += 1
            examples.setdefault(k, d)
            continue
        if not o["ok"]:
            stats["both-reject"] += 1
            continue
        can_new = header_a.canonical(n["header"], n["body"])
        can_old = bytes.fromhex(o["canonical"]).decode("utf-8")
        hn = header_a.content_hash(can_new)
        mo, mn = old(d), new(d)
        if mo[1] != mn[1]:
            cause = _value_cause(mo[1], mn[1], d)
            stats[("value-differs", cause)] += 1
            examples.setdefault(("value-differs", cause), d)
        elif can_new != can_old:
            cause = _cause(can_old, can_new)
            stats[("canonical-differs", cause)] += 1
            examples.setdefault(("canonical-differs", cause), d)
        else:
            stats["same-canonical"] += 1
        rev_new = header_a.revision(slug, hn)
        rev_old = o["rev"]
        old_style = hashlib.sha256(f"{slug.translate(codec07.ASCII_LOWER)}\n{hn}".encode()).hexdigest()
        if rev_new != old_style:
            stats["revision-differs-by-slug-rule"] += 1
        if can_new == can_old and rev_new != rev_old:
            stats["revision-differs-same-content"] += 1
    return stats, examples


def _value_cause(mo, mn, d):
    for k in mo:
        if mo[k] != mn.get(k):
            line = next((ln for ln in d.decode("utf-8").replace("\r\n", "\n").split("\n") if ln.startswith(k + ":")), "")
            head = d.decode("utf-8").split("\n---", 1)[0]
            if "\t#" in line or ("\t#" in head and isinstance(mo[k], list)):
                return "comment after a TAB (0.7 codec: part of the string)"
            if isinstance(mn[k], list) != isinstance(mo[k], list):
                return "bare wikilink inside a flow list"
            if mn[k] is None and isinstance(mo[k], str) and mo[k].lstrip().startswith("#"):
                return "value that is only a comment (0.7: string, R20: null)"
            return "other value difference"
    return "other value difference"


def _cause(a, b):
    """Values are equal here (value differences are classified first)."""
    ha, _, ba = a.partition("\n---\n")
    hb, _, bb = b.partition("\n---\n")
    if ha != hb:
        return "quoting only (same values)"
    if "\r" in ba:
        return "body: lone CR"
    return "body: whitespace-only lines"


def run_vectors():
    out = []
    for fname in ("codec_vectors_04.json", "rust_new_vectors.json"):
        vs = json.loads((HERE / "legacy" / fname).read_text(encoding="utf-8"))
        for v in vs:
            data = v["input"].encode("utf-8")
            n = header_a.parse(data)
            exp_err = v.get("error", False)
            if exp_err or "canonical" not in v:
                if n["ok"]:
                    out.append((fname, v["name"], "0.4 rejects, R20 accepts"))
                continue
            if not n["ok"]:
                out.append((fname, v["name"], f"0.4 accepts, R20 rejects: {n['code']}"))
                continue
            c = header_a.canonical(n["header"], n["body"])
            if c != v["canonical"]:
                out.append((fname, v["name"], "canonical differs: " + repr(v["canonical"])[:80] + " -> " + repr(c)[:80]))
    return out


def main():
    print("== (a) header cases")
    for r in run_a():
        print(json.dumps(r, ensure_ascii=False))
    print("== (b) YAML 1.1 vs 1.2")
    for r in run_b():
        print(json.dumps(r, ensure_ascii=False))
    st, bad, old_bad = bare_sweep()
    print("R20 BARE sweep:", dict(st), "violations:", len(bad), bad[:5])
    print("0.7 bare_ok on the same alphabet:", dict(old_bad))
    print("== (c) links")
    for r in run_c():
        print(json.dumps(r, ensure_ascii=False))
    print("== (d) the 0.3/0.4 corpus against R20")
    st, ex = run_d()
    for k, v in sorted(st.items(), key=lambda kv: -kv[1]):
        print(v, k, repr(ex.get(k, b""))[:160] if k in ex else "")
    print("== (d) checked-in vectors against R20")
    for row in run_vectors():
        print(row)


if __name__ == "__main__":
    main()
