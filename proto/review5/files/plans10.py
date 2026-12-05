"""R29: drafts are normal. A plan is judged by the faults it INTRODUCES, not by the vault's state.

faults(files)  per record: typed-relation faults (a header value that is exactly a wikilink and does not
               resolve to one target), duplicate ids. Body links are DIAGNOSTICS: `unresolved`, `ambiguous`.
gate09         0.9 §14 as stated: the plan's result must be Typed, so every link anywhere must resolve.
gate10         R29 as staged (staged=True): refused only for faults it introduces on the records it changes.
               Amended (F13): also for typed-relation faults it introduces on records it does NOT change
               (a delete or move of a related record), and body links of unchanged records that the plan
               would make ambiguous or retarget are repaired IN the plan (path form), shown in its preview.
"""
from collections import Counter

import links10 as L
import records10 as R


def _docs(s):
    return {e["path"]: e for e in s.records() if e["parsed"].get("ok")}


def faults(files):
    s = R.Snap(files)
    inv = s.inventory()
    out, diags = {}, {}
    for p, e in _docs(s).items():
        f, d = [], []
        for o in L.occurrences(p, e["parsed"]["header"], e["parsed"]["body"], inv):
            if o["kind"] == "header" and o["status"] in ("missing", "ambiguous"):
                f.append(("relation-" + o["status"], o["text"]))
            elif o["status"] == "missing":
                d.append(("unresolved", o["text"]))
            elif o["status"] == "ambiguous":
                d.append(("ambiguous", o["text"]))
        out[p], diags[p] = Counter(f), d
    for g in R.duplicates(s):
        for p in g["paths"]:
            out.setdefault(p, Counter())[("duplicate-id", g["id"])] += 1
    return out, diags


def gate09(after):
    s = R.Snap(after)
    inv = s.inventory()
    bad = []
    for p, e in sorted(_docs(s).items()):
        for o in L.occurrences(p, e["parsed"]["header"], e["parsed"]["body"], inv):
            if o["status"] in ("missing", "ambiguous"):
                bad.append((p, o["text"], o["status"]))
    return {"ok": not bad, "faults": bad}


def gate10(before, writes, staged=False):
    after = R.apply(before, writes)
    changed = set(writes)
    fb, _ = faults(before)
    fa, da = faults(after)
    introduced = {}
    for p, c in fa.items():
        if staged and p not in changed:
            continue
        if not staged and p not in changed:
            c = Counter({k: v for k, v in c.items() if k[0].startswith("relation-")})
        new = c - fb.get(p, Counter())
        if new:
            introduced[p] = sorted(new)
    repairs = {} if staged else body_repairs(before, after, changed)
    diagnostics = {p: d for p, d in da.items() if p in changed and d}
    return {"ok": not introduced, "introduced": introduced, "repairs": repairs, "diagnostics": diagnostics}


def body_repairs(before, after, changed):
    """Body links of records the plan does not change that resolved before and would not resolve to the
    same target after: rewritten, in the plan, to the shortest path form of the old target."""
    sb, sa = R.Snap(before), R.Snap(after)
    ib, ia = sb.inventory(), sa.inventory()
    out = {}
    for p, e in _docs(sa).items():
        if p in changed or p not in before:
            continue
        ob = {(o["kind"], o["text"]): o for o in L.occurrences(p, e["parsed"]["header"], sb.entries[p]["parsed"]["body"], ib)}
        raw = after[p].decode()
        new = raw
        for o in L.occurrences(p, e["parsed"]["header"], e["parsed"]["body"], ia):
            prev = ob.get((o["kind"], o["text"]))
            if not prev or prev["status"] != "resolved" or o["kind"] not in ("wikilink", "embed"):
                continue
            if o["status"] == "resolved" and o["target"] == prev["target"]:
                continue
            if prev["target"] not in after:
                continue
            form = L.path_form(p, prev["target"], ia)
            P, _ = L.split(o["text"])
            new = new.replace("[[" + o["text"] + "]]", "[[" + o["text"].replace(P, form, 1) + "]]")
        if new != raw:
            out[p] = new.encode()
    return out
