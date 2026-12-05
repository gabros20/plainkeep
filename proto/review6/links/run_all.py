#!/usr/bin/env python3
"""Offline checks of resolver11 against the saved real-Obsidian captures (raw/obsidian-<v>.json). No Obsidian.

    PYTHONDONTWRITEBYTECODE=1 python3 run_all.py          # prints the report, writes vectors.json + raw/compare.json
Exit status 0 only when every check holds.
"""
import json
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import fixture
import resolver11 as R

HERE = Path(__file__).resolve().parent
VERSIONS = ["1.14.4", "1.15.1"]
INV = fixture.INVENTORY
FAIL = []


def check(cond, msg):
    if not cond:
        FAIL.append(msg)
    return cond


def load():
    return {v: json.loads((HERE / "raw" / f"obsidian-{v}.json").read_text()) for v in VERSIONS}


def case_table(raw):
    print("== case mapping and normalisation (JS in Obsidian vs Python %s, unicodedata %s)" % (sys.version.split()[0], unicodedata.unidata_version))
    for v in VERSIONS:
        t = raw[v]["case_table"]
        js = {int(k): s for k, s in t["lower"].items()}
        diffs = []
        for cp in range(0x110000):
            if 0xD800 <= cp <= 0xDFFF:
                continue
            c = chr(cp)
            py = c.lower()
            j = js.get(cp, c)
            if py != j:
                diffs.append((hex(cp), unicodedata.name(c, "?"), py, j))
        nfc_d = [cp for cp in range(0x110000) if not (0xD800 <= cp <= 0xDFFF or 0xAC00 <= cp <= 0xD7A3)
                 and unicodedata.normalize("NFC", chr(cp)) != t["nfc"].get(str(cp), chr(cp))]
        nfd_d = [cp for cp in range(0x110000) if not (0xD800 <= cp <= 0xDFFF or 0xAC00 <= cp <= 0xD7A3)
                 and unicodedata.normalize("NFD", chr(cp)) != t["nfd"].get(str(cp), chr(cp))]
        ctx = [(s, l, py) for s, l, n in t["ctx"] for py in [s.lower()] if py != l]
        print(f"  {v}: toLowerCase maps {len(js)} code points; differs from str.lower() at {len(diffs)}; "
              f"single-code-point NFC diffs {len(nfc_d)}, NFD diffs {len(nfd_d)}; context strings differing {len(ctx)}")
        for d in diffs[:20]:
            print("     ", d)
        for d in ctx:
            print("      ctx", d)
        check(not diffs or all(R.CASE_PATCH.get(chr(int(h, 16))) == j for h, _, _, j in diffs), f"{v}: CASE_PATCH incomplete")
        check(not ctx, f"{v}: contextual lowercase differs")
        pinned = set(R.jscase.NFC_RECOMPOSE.values())
        check(not nfc_d and {chr(cp) for cp in nfd_d} == pinned, f"{v}: normalisation deltas not pinned")
        check(all(R.js_nfc(t["nfd"][str(cp)]) == chr(cp) for cp in nfd_d), f"{v}: js_nfc does not recompose the Unicode 16 deltas")
    sigma = [(s, l) for s, l, n in raw[VERSIONS[0]]["case_table"]["ctx"] if "Σ" in s]
    print("  final sigma (JS):", sigma)


def obs_entry(src_rec, raw_link, used):
    """The metadata-cache entry Obsidian made for this written link (links or embeds), in order."""
    key = (id(src_rec), raw_link)
    i = used.get(key, 0)
    pool = [e for e in src_rec["links"] + src_rec["embeds"] if e["original"] == raw_link]
    used[key] = i + 1
    return pool[i] if i < len(pool) else None


def same_up_to_ties(mine, obs, source):
    if sorted(mine) != sorted(obs):
        return False
    lo = R.js_lower(R.dirname(source))

    def cls(p):
        return (R.u16len(p),)
    return all(cls(a) == cls(b) for a, b in zip(mine, obs))


def compare_cases(raw):
    rows = []
    direct_ix = {v: {} for v in VERSIONS}
    for v in VERSIONS:
        for d in raw[v]["cases"]["direct"]:
            direct_ix[v].setdefault((d["source"], d["linkpath"]), d)
    used = {v: {} for v in VERSIONS}
    for s, link, group in fixture.CASES:
        p = R.parse_link(link)
        nav = R.navigate(p, s, INV)
        tgt = R.target(p, s, INV)
        row = {"source": s, "link": link, "group": group, "parse": {k: p.get(k) for k in ("kind", "link", "path", "subpath", "label", "not_a_link")
                                                                    if k in p},
               "navigate": nav, "target": tgt, "obsidian": {}}
        for v in VERSIONS:
            src = raw[v]["cases"]["sources"][s]
            e = obs_entry(src, link, used[v])
            d = direct_ix[v].get((s, p.get("path"))) if not p.get("not_a_link") else None
            row["obsidian"][v] = {"cached": e and {"link": e["link"], "linkpath": e["linkpath"], "dest": e["dest"], "order": e["order"]},
                                  "direct": d and {"dest": d["dest"], "order": d["order"], "raw_dest": d["raw_dest"]}}
        rows.append(row)
    return rows


def verdicts(rows):
    stats = Counter()
    ties, problems, tgt_stats, guard = [], [], Counter(), []
    for r in rows:
        nav, tgt = r["navigate"], r["target"]
        obsv = {}
        for v in VERSIONS:
            o = r["obsidian"][v]
            c, d = o["cached"], o["direct"]
            if nav["status"] == "not-a-link":
                check(c is None, f"{v} {r['source']} {r['link']}: Obsidian made a link entry where the model says not-a-link: {c}")
                obsv[v] = None
                continue
            if not check(c is not None, f"{v} {r['source']} {r['link']}: no cache entry"):
                continue
            check(c["link"] == r["parse"]["link"], f"{v} {r['source']} {r['link']}: parsed link {c['link']!r} != model {r['parse']['link']!r}")
            check(d is not None and d["dest"] == c["dest"], f"{v} {r['source']} {r['link']}: direct {d and d['dest']} != cached {c['dest']}")
            obsv[v] = c["dest"]
            mine = R.linkpath_dest(r["parse"]["path"], r["source"], INV)[0]
            check(same_up_to_ties(mine, c["order"], r["source"]), f"{v} {r['source']} {r['link']}: order {c['order']} != model {mine}")
            if nav["status"] == "resolved":
                check(c["dest"] == nav["path"], f"{v} {r['source']} {r['link']}: Obsidian {c['dest']} != navigate {nav['path']}")
            elif nav["status"] == "unresolved":
                check(c["dest"] is None, f"{v} {r['source']} {r['link']}: Obsidian {c['dest']} but navigate unresolved")
            else:
                check(c["dest"] in nav["candidates"], f"{v} {r['source']} {r['link']}: Obsidian {c['dest']} not among tie {nav['candidates']}")
        r["observed"] = obsv
        stats[nav["status"]] += 1
        tgt_stats[tgt["status"] + (":" + tgt.get("reason", "") if tgt["status"] != "resolved" else "")] += 1
        if nav["status"] == "host-dependent":
            ties.append(r)
        if tgt["status"] == "resolved":
            for v in VERSIONS:
                if nav["status"] != "not-a-link":
                    check(obsv.get(v) == tgt["path"], f"TARGET {v} {r['source']} {r['link']}: target {tgt['path']} but Obsidian {obsv.get(v)}")
        if tgt.get("reason") == "host-differs":
            guard.append(r)
    return stats, tgt_stats, ties, guard


def check_writes(raw):
    print("== written forms")
    res = {}
    for v in VERSIONS:
        rows = raw[v]["write"]
        c = Counter()
        diffs = []
        for w in rows:
            c["rows"] += 1
            check(w["wiki_dest"] == w["target"], f"{v} wiki form {w['wiki']!r} from {w['source']} -> {w['wiki_dest']} != {w['target']}")
            check(w["md_dest"] == w["target"], f"{v} md form {w['md']!r} from {w['source']} -> {w['md_dest']} != {w['target']}")
            mine = R.write_form(w["target"], w["source"], INV)
            mine_md = R.write_markdown_form(w["target"], w["source"], INV)
            check(mine == w["wiki"] and mine_md == w["md"], f"write_form changed since capture: {w['target']}")
            obs = w["obs_shortest"]
            obs_dest_ok = R.navigate("[[%s]]" % obs, w["source"], INV)
            if obs == mine:
                c["same-as-obsidian"] += 1
            else:
                c["differs"] += 1
                kind = "obsidian-bare-by-folder" if "/" not in obs else "obsidian-full-path" if obs == R.strip_md(w["target"]) or obs == w["target"] else "other"
                c["differs:" + kind] += 1
                diffs.append((w["source"], w["target"], mine, obs, kind))
            if not (obs_dest_ok["status"] == "resolved" and obs_dest_ok["path"] == w["target"]):
                c["obsidian-own-form-does-not-resolve-back"] += 1
                diffs.append((w["source"], w["target"], mine, obs, "OBSIDIAN-FORM-BROKEN:" + json.dumps(obs_dest_ok, ensure_ascii=False)))
            omd = w["obs_md_relative"]
            odest = omd[omd.index("](") + 2:-1]
            if odest == w["md"]:
                c["md-same-bytes"] += 1
            elif R.decode_uri(odest) == R.decode_uri(w["md"]):
                c["md-same-after-decoding"] += 1
            elif R.decode_uri(odest) is None:
                c["md-obsidian-undecodable"] += 1
            else:
                c["md-differs"] += 1
                diffs.append((w["source"], w["target"], w["md"], odest, "md-differs"))
        n_ok = n_all = 0
        for path, ents in raw[v]["write_notes"].items():
            by_line = {e[3]: e for e in ents}
            for k in range(2 * len(INV)):
                tp = INV[k // 2]
                e = by_line.get(2 * k)
                n_all += 1
                n_ok += bool(e and e[2] == tp)
                check(e and e[2] == tp, f"{v} note {path}: line {2 * k} {e} != {tp}")
        c["in-note-links"] = n_all
        c["in-note-links-resolving-back"] = n_ok
        o_ok = o_all = 0
        broken = []
        for path, rec in raw[v]["obs_notes"].items():
            by_line = {e[3]: e for e in rec["ents"]}
            for k, text in enumerate(rec["lines"]):
                tp = INV[k // 2]
                e = by_line.get(2 * k)
                o_all += 1
                if e and e[2] == tp:
                    o_ok += 1
                else:
                    broken.append((path, tp, text, e and e[2]))
        c["obsidian-own-forms-in-notes"] = o_all
        c["obsidian-own-forms-resolving-back"] = o_ok
        res.setdefault("obsidian_broken", {})[v] = broken
        for b in sorted({(x[1], x[2].split("](")[-1] if "](" in x[2] else x[2], x[3]) for x in broken}):
            print(f"    {v} Obsidian's own form does not reach {b[0]!r}: {b[1]!r} -> {b[2]}")
        print(f"  {v}: {dict(c)}")
        res[v] = {"counts": dict(c), "diffs": diffs}
    return res


def main():
    raw = load()
    case_table(raw)
    rows = compare_cases(raw)
    stats, tgt_stats, ties, guard = verdicts(rows)
    print(f"== {len(rows)} link cases, {len(INV)} files, versions {VERSIONS}")
    print("  navigate:", dict(stats))
    print("  target:  ", dict(sorted(tgt_stats.items())))
    print(f"  ties (host-dependent): {len(ties)}")
    for r in ties:
        print(f"    {r['source']:18} {r['link']:22} candidates={r['navigate']['candidates']} " +
              " ".join(f"{v}->{r['observed'].get(v)}" for v in VERSIONS))
    lk = {v: raw[v]["cases"]["lookup"] for v in VERSIONS}
    print("  Obsidian's internal order for tied names (uniqueFileLookup):")
    for k in sorted({R.js_lower(R.basename(r["navigate"]["candidates"][0])) for r in ties}):
        print(f"    {k:10} " + "  ".join(f"{v}: {lk[v].get(k)}" for v in VERSIONS))
    print("  load order (getAllLoadedFiles) differs between versions:", raw[VERSIONS[0]]["cases"]["files"] != raw[VERSIONS[1]]["cases"]["files"])
    for v in VERSIONS:
        print(f"  runtime tie {v}: {raw[v]['runtime_tie']}")
    rp = HERE / "raw" / "restarts.json"
    if rp.exists():
        rs = json.loads(rp.read_text())
        print("  tie order across fresh launches (uniqueFileLookup order per launch):")
        for k in sorted(rs[0]["lookup"]):
            orders = [(x["version"], tuple(x["lookup"][k])) for x in rs]
            print(f"    {k:8} " + "; ".join(f"{v}:{'|'.join(p.rsplit('/', 1)[0] for p in o)}" for v, o in orders))
        for v in VERSIONS:
            n = len({json.dumps(x["files"]) for x in rs if x["version"] == v})
            print(f"    {v}: {sum(1 for x in rs if x['version'] == v)} launches, {n} distinct load orders")
    print(f"  target agreement guard fired (stable rule would pick a file Obsidian does not open): {len(guard)}")
    for r in guard:
        print(f"    {r['source']:18} {r['link']:22} stable={r['target']['candidates']} host={r['target']['host']}")
    nd = [r for r in rows if r["navigate"]["status"] != "external" and len({json.dumps(r["observed"].get(v)) for v in VERSIONS}) > 1]
    print(f"  cases where the two versions open different files: {len(nd)} (all ties: {all(r['navigate']['status'] == 'host-dependent' for r in nd)})")
    check(all(r["navigate"]["status"] == "host-dependent" for r in nd), "a version difference outside a tie")
    wr = check_writes(raw)

    vectors = {"format": "pkf-0.11 R41 link vectors", "versions": VERSIONS, "inventory": INV,
               "note": "navigate.observed is what real Obsidian opened (getFirstLinkpathDest on the metadata-cache link); "
                       "navigate.model is resolver11.navigate; target is resolver11.target",
               "cases": [{"source": r["source"], "link": r["link"], "group": r["group"], "parse": r["parse"],
                          "navigate": {"model": r["navigate"], "observed": r.get("observed")}, "target": r["target"]} for r in rows],
               "write_forms": [{"target": w["target"], "source": w["source"], "wiki": w["wiki"], "markdown": w["md"],
                                "obsidian_shortest": {v: next(x["obs_shortest"] for x in raw[v]["write"]
                                                              if x["target"] == w["target"] and x["source"] == w["source"]) for v in VERSIONS}}
                               for w in raw[VERSIONS[0]]["write"]]}
    (HERE / "vectors.json").write_text(json.dumps(vectors, ensure_ascii=False, indent=1))
    (HERE / "raw" / "compare.json").write_text(json.dumps({"rows": rows, "writes": wr}, ensure_ascii=False, indent=1))
    print("== failures:", len(FAIL))
    for f in FAIL[:80]:
        print("  ", f)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
