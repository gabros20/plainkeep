#!/usr/bin/env python3
"""Offline checks of props11 against the saved real-Obsidian captures (raw/obsidian-<v>.json). No Obsidian.

    PYTHONDONTWRITEBYTECODE=1 python3 run_all.py       # report; writes raw/compare.json; exit 0 iff all hold
"""
import json
import math
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

import fixture
import props11 as P

HERE = Path(__file__).resolve().parent
VERSIONS = ["1.14.4", "1.15.1"]
FAIL = []


def check(c, msg):
    if not c:
        FAIL.append(msg)
    return c


def jsnum(d):
    try:
        f = float(d)
    except OverflowError:
        f = math.inf if d > 0 else -math.inf
    if math.isinf(f):
        return "Infinity" if f > 0 else "-Infinity"
    if f == 0:
        return "-0" if math.copysign(1, f) < 0 or str(d).startswith("-") else "0"
    return P.es_number(Decimal(repr(f)))


def expect(v):
    """What Obsidian should hold for a value of the model (numbers become JavaScript doubles)."""
    if v is None:
        return {"t": "null"}
    if v is True or v is False:
        return {"t": "bool", "v": v}
    if isinstance(v, Decimal):
        return {"t": "number", "s": jsnum(v)}
    if isinstance(v, str):
        return {"t": "str", "v": v}
    if isinstance(v, list):
        return {"t": "list", "v": [expect(x) for x in v]}
    return {"t": "UNSUPPORTED"}


def agree(mine, obs):
    if mine.get("t") == "UNSUPPORTED":
        return "unsupported"
    if mine.get("t") == "list" and obs and obs.get("t") == "list" and len(mine["v"]) == len(obs["v"]):
        r = [agree(a, b) for a, b in zip(mine["v"], obs["v"])]
        return "unsupported" if "unsupported" in r else "agree" if all(x == "agree" for x in r) else "differ"
    return "agree" if mine == obs else "differ"


def view(h):
    """Our reading in Obsidian's terms: 'absent' (no readable properties), or the map."""
    if not h.present or not h.ok or not h.props:
        return "absent"
    return h.props


def obs_value_from_written(v):
    """A value plainkeep writes, as Obsidian must read it back (large numbers are written as text)."""
    if isinstance(v, Decimal) and P._non_portable(v):
        return {"t": "str", "v": str(v)}
    if isinstance(v, list):
        return {"t": "list", "v": [obs_value_from_written(x) for x in v]}
    return expect(v)


def check_reads(raw):
    print("== reading: props11.parse against Obsidian's metadata cache (c/<case>.md)")
    out = {}
    for v in VERSIONS:
        r = raw[v]["read"]
        c = Counter()
        rows = []
        for name, text in fixture.CASES:
            o = r[f"c/{name}.md"]
            h = P.parse(text)
            fm = o["frontmatter"]
            mine = view(h)
            if mine == "absent":
                ok = fm["t"] == "absent"
                c["agree-absent" if ok else "DIFFER"] += 1
                check(ok, f"{v} {name}: we read no properties, Obsidian {json.dumps(fm)[:120]}")
                rows.append((name, "absent", ok, h.diagnostics))
                continue
            if not check(fm["t"] == "map", f"{v} {name}: we read {list(mine)}, Obsidian {fm['t']}"):
                c["DIFFER"] += 1
                continue
            check(set(fm["v"]) == set(mine), f"{v} {name}: keys {sorted(fm['v'])} != {sorted(mine)}")
            for k, val in mine.items():
                a = agree(expect(val), fm["v"].get(k))
                c["value-" + a] += 1
                check(a != "differ", f"{v} {name}: {k}: ours {val!r} Obsidian {fm['v'].get(k)}")
                ty = (o["types"] or {}).get(k)
                rows.append((name, k, a, P.to_jsonable(val), fm["v"].get(k), ty))
            for d in h.diagnostics:
                c["diag:" + d[0]] += 1
        print(f"  {v}: {dict(c)}")
        out[v] = rows
    return out


def check_probe(raw):
    print("== scalar probe: `v: <text>` through Obsidian's parseYaml (fixture scalars + 3000 random strings)")
    for v in VERSIONS:
        c = Counter()
        diffs = []
        for s, o in raw[v]["probe"]["parse"]:
            h = P.parse("---\nv: " + s + "\n---\n")
            if "error" in o:
                ok = not h.ok
                c["both-invalid" if ok else "OBSIDIAN-ERROR-WE-READ"] += 1
            elif not h.ok:
                ok = False
                c["WE-INVALID-OBSIDIAN-READS"] += 1
            else:
                a = agree(expect(h.props.get("v")), o["v"].get("v") if o.get("t") == "map" else None) if o.get("t") == "map" else "differ"
                ok = a != "differ"
                c[a] += 1
            if not ok:
                diffs.append((s, o, h.diagnostics, h.props.get("v") if h.ok else None))
        print(f"  {v}: {dict(c)}")
        for d in diffs[:25]:
            print("     ", repr(d[0]), json.dumps(d[1], ensure_ascii=False)[:90], d[2], repr(d[3])[:40])
        check(not diffs, f"{v}: {len(diffs)} scalar probe disagreements")


def check_quoting(raw):
    print("== writer quoting: props11.needs_quotes vs Obsidian's stringifyYaml, and readback of our written form")
    for v in VERSIONS:
        pr = raw[v]["probe"]
        c = Counter()
        over, under = [], []
        for s, y, back_ok in pr["stringify"]:
            plain = y == "v: " + s + "\n"
            ours = P.needs_quotes(s)
            if ours == (not plain):
                c["same-decision"] += 1
            elif ours:
                c["we-quote-obsidian-plain"] += 1
                over.append((s, y))
            else:
                c["obsidian-quotes-we-plain"] += 1
                under.append((s, y))
            c["obsidian-roundtrip-ok" if back_ok else "OBSIDIAN-OWN-ROUNDTRIP-LOST"] += 1
        bad = [(s, y, b) for s, y, ok, b in pr["mine"] if not ok]
        c["our-form-read-back-exactly"] = len(pr["mine"]) - len(bad)
        c["OUR-FORM-LOST"] = len(bad)
        print(f"  {v}: {dict(c)}")
        for s, y in under[:12]:
            print(f"     Obsidian quotes, we write plain: {s!r:16} Obsidian: {y.strip()!r}")
        for s, y in over[:12]:
            print(f"     we quote, Obsidian plain:        {s!r:16} Obsidian: {y.strip()!r}")
        for b in bad[:12]:
            print("     OUR FORM LOST:", b)
        check(not bad, f"{v}: {len(bad)} written strings not read back exactly")
    print("  stringifyYaml of other values:")
    for o, y in raw[VERSIONS[0]]["probe"]["other"]:
        print(f"     {o:28} -> {y!r}")


def entry_texts(text):
    h = P.parse(text)
    return h, {e.key: "".join(h.raw_lines[e.start:e.end]) for e in h.entries}


def check_round(raw):
    print("== Obsidian processFrontMatter round trips (rt-noop: fm => {}, rt-touch: fm.touched = 1, rt-change: a value)")
    out = {}
    for v in VERSIONS:
        c = Counter()
        fmt = Counter()
        notes = []
        for name, text in fixture.CASES:
            hb = P.parse(text)
            for rt in ["rt-noop", "rt-touch", "rt-change"]:
                x = raw[v]["round"][f"{rt}/{name}.md"]
                before, after, err = x["before"], x["after"], x["error"]
                if err:
                    c[f"{rt}:refused"] += 1
                    check(after == before, f"{v} {rt} {name}: refused but bytes changed")
                    continue
                if after == before:
                    c[f"{rt}:bytes-unchanged"] += 1
                    if rt == "rt-change":
                        notes.append(("rt-change-bytes-unchanged", name, before[:80]))
                ha = P.parse(after)
                if not (hb.present and hb.ok and not hb.read_only):
                    c[f"{rt}:on-header-we-do-not-write"] += 1
                    if after != before:
                        notes.append((rt, name, hb.diagnostics, before[:60], after[:90]))
                    continue
                if rt == "rt-noop":
                    want = P.content_hash(text)
                elif rt == "rt-touch":
                    want = P.model_hash(dict(hb.props, touched=Decimal(1)), hb.body)
                else:
                    want = None
                got = P.content_hash(after) if ha.ok else None
                unsupported = any(d[0] == "unsupported-value" for d in hb.diagnostics)
                nonport = any(d[0] == "number-not-portable" for d in hb.diagnostics)
                if want is not None:
                    if got == want:
                        c[f"{rt}:hash-kept"] += 1
                    else:
                        bug = [d[0] for d in hb.diagnostics if d[0] in ("header-after-bom", "header-lone-cr")]
                        why = ("obsidian-duplicates-header:" + bug[0]) if bug else "unsupported-value" if unsupported \
                            else "number-not-portable" if nonport else "OTHER"
                        c[f"{rt}:hash-changed:{why}"] += 1
                        check(why != "OTHER", f"{v} {rt} {name}: formatting-only rewrite changed the hash")
                        if why != "OTHER" and not why.startswith("number") and not why.startswith("unsupported"):
                            notes.append((rt, name, why, before[:40], after[:60]))
                        elif why != "OTHER":
                            notes.append((rt, name, why, _diff_keys(hb, ha)))
                else:
                    ok = got != P.content_hash(text)
                    c["rt-change:hash-changed" if ok else "RT-CHANGE-HASH-SAME"] += 1
                    check(ok, f"{v} {name}: a value change kept the hash")
                if rt == "rt-touch" and after != before:
                    _, eb = entry_texts(text)
                    _, ea = entry_texts(after)
                    for k, tb in eb.items():
                        ta = ea.get(k)
                        fmt["key-lines-identical" if ta == tb else "key-lines-rewritten"] += 1
                    blines = [ln for ln in hb.lines if ln.lstrip(" ").startswith("#")]
                    if blines:
                        fmt["comment-lines-before"] += len(blines)
                        fmt["comment-lines-kept"] += sum(1 for ln in blines if ln in P.parse(after).lines)
                    if hb.body != ha.body:
                        fmt["body-bytes-changed"] += 1
        print(f"  {v}: {dict(sorted(c.items()))}")
        print(f"  {v} rewrite detail (rt-touch, files Obsidian rewrote): {dict(fmt)}")
        out[v] = notes
    for n in out[VERSIONS[0]][:40]:
        print("     ", n)
    return out


def _diff_keys(hb, ha):
    out = []
    for k, vb in hb.props.items():
        va = ha.props.get(k)
        if P.canonical_json(vb) != P.canonical_json(va):
            out.append((k, P.to_jsonable(vb), P.to_jsonable(va)))
    return out


def rewrite_examples(raw):
    print("== what Obsidian writes (rt-touch, selected cases)")
    for name in ["rich", "comments", "tags-flow", "crlf", "bom", "lone-cr", "literal", "folded", "key-quoted", "s041",
                 "s046", "s048", "s036", "s019", "s001", "s076", "s064", "s085", "anchor-alias", "long-string"]:
        x = raw[VERSIONS[-1]]["round"].get(f"rt-touch/{name}.md")
        if x:
            print(f"  -- {name}: error={x['error']}")
            print("     before:", repr(x["before"][:300]))
            print("     after: ", repr(x["after"][:300]))


def check_writer(raw):
    print("== props11.write: Obsidian reads back exactly the intended values; untouched lines byte for byte")
    for v in VERSIONS:
        c = Counter()
        r = raw[v]["read"]
        files = raw[v]["files"]
        for name, text in fixture.CASES:
            hb = P.parse(text)
            if not hb.ok or hb.read_only or not hb.present:
                continue
            base_obs = r[f"c/{name}.md"]["frontmatter"]
            for wname, changes in fixture.WRITE_VALUES:
                p = f"w/{name}--{wname}.md"
                out = files[p]
                dele = ["v"] if wname == "delete-v" else []
                want = {k: val for k, val in hb.props.items() if k not in dele}
                want.update(changes)
                o = r[p]["frontmatter"]
                if not want:
                    check(o["t"] == "absent", f"{v} {p}: expected no properties, Obsidian {o}")
                    c["empty-ok"] += 1
                    continue
                if not check(o["t"] == "map", f"{v} {p}: Obsidian could not read our output: {o}"):
                    c["UNREADABLE"] += 1
                    continue
                for k, val in want.items():
                    if k in changes:
                        e = obs_value_from_written(val)
                        ok = o["v"].get(k) == e
                        c["edited-key-exact" if ok else "EDITED-KEY-WRONG"] += 1
                        check(ok, f"{v} {p}: {k} wrote {val!r}, Obsidian reads {o['v'].get(k)}")
                    else:
                        ok = o["v"].get(k) == (base_obs["v"].get(k) if base_obs.get("t") == "map" else None)
                        c["untouched-key-same-in-obsidian" if ok else "UNTOUCHED-KEY-CHANGED"] += 1
                        check(ok, f"{v} {p}: untouched {k} reads differently in Obsidian")
                check(set(o["v"]) == set(want), f"{v} {p}: key set {sorted(o['v'])} != {sorted(want)}")
                # byte check: every header line outside the edited entries is kept, in order
                ho = P.parse(out)
                edited = {e.start for e in hb.entries if e.key in changes or e.key in dele}
                keep = [ln for i, ln in enumerate(hb.raw_lines)
                        if not any(e.start <= i < e.end for e in hb.entries if e.start in edited)]
                it = iter(ho.raw_lines)
                ok = all(any(ln == y for y in it) for ln in keep) and ho.pre == hb.pre and ho.post == hb.post and ho.body == hb.body
                c["untouched-bytes-kept" if ok else "UNTOUCHED-BYTES-CHANGED"] += 1
                check(ok, f"{v} {p}: untouched bytes changed")
                if wname == "touch":
                    ob = raw[v]["round"][f"rt-touch/{name}.md"]["after"]
                    c["new-key-line-same-as-obsidian" if "\ntouched: 1\n" in ob.replace("\r\n", "\n") else "obsidian-touch-differs"] += 1
        print(f"  {v}: {dict(sorted(c.items()))}")


def check_hash_vectors():
    print("== hash vectors")
    a = P.content_hash("---\ntags: [a, b]\nprice: 12.50 # c\n---\n\nBody\n")
    b = P.content_hash("---\nprice: 12.5\ntags:\n  - a\n  - b\n---\nBody")
    d = P.content_hash("---\nprice: 12.51\ntags:\n  - a\n  - b\n---\nBody")
    print(f"  flow+comment+12.50 == block+12.5: {a == b}; value change differs: {a != d}")
    check(a == b and a != d, "hash vectors")
    k1 = P.canonical_json({"\uff01": Decimal(1), "\U0001f389": Decimal(2)})
    print(f"  key order (RFC 8785, UTF-16 code units): {k1}  (U+1F389 sorts before U+FF01 by UTF-16 units)")


def main():
    raw = {v: json.loads((HERE / "raw" / f"obsidian-{v}.json").read_text()) for v in VERSIONS}
    same = {k: raw[VERSIONS[0]][k] == raw[VERSIONS[1]][k] for k in ("read", "round", "probe")}
    print("== versions:", VERSIONS, "identical results per part:", same)
    reads = check_reads(raw)
    check_probe(raw)
    check_quoting(raw)
    rnd = check_round(raw)
    rewrite_examples(raw)
    check_writer(raw)
    check_hash_vectors()
    vec = []
    for name, text in fixture.CASES:
        h = P.parse(text)
        o = raw[VERSIONS[-1]]["read"][f"c/{name}.md"]
        vec.append({"name": name, "text": text, "present": h.present, "ok": h.ok, "read_only": h.read_only,
                    "diagnostics": h.diagnostics, "props": {k: P.to_jsonable(x) for k, x in h.props.items()},
                    "hash": P.content_hash(text) if h.ok else None,
                    "obsidian": {"frontmatter": o["frontmatter"], "types": o["types"]}})
    (HERE / "vectors.json").write_text(json.dumps({"format": "pkf-0.11 R42 property vectors", "versions": VERSIONS,
                                                   "cases": vec}, ensure_ascii=False, indent=1))
    (HERE / "raw" / "compare.json").write_text(json.dumps({"reads": reads, "round_notes": rnd}, ensure_ascii=False, indent=1, default=str))
    print("== failures:", len(FAIL))
    for f in FAIL[:60]:
        print("  ", f)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
