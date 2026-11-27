"""Case 3: compare Obsidian's link graph (from the pk-oracle snapshot) with proto/media/pkmedia.py on the same vault."""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "media"))
sys.path.insert(0, str(HERE.parent / "pk2"))
import pkmedia  # noqa: E402


def pk_graph(vault_root):
    V = pkmedia.Vault(vault_root)
    res, unres = Counter(), Counter()
    for r in V.recs.values():
        for t, anchor, where in V.links(r):
            src = where[5:] if where.startswith("part:") else r.rel      # a part's links belong to the part file in Obsidian
            kind, x = V.resolve(t)
            if kind == "record":
                res[(src, x.rel)] += 1
            elif kind == "asset":
                res[(src, x)] += 1
            else:
                unres[(src, t.split("#")[0])] += 1
    return res, unres, V


def ob_graph(snap):
    res, unres = Counter(), Counter()
    for s, d in snap["resolvedLinks"].items():
        for k, n in d.items():
            res[(s, k)] += n
    for s, d in snap["unresolvedLinks"].items():
        for k, n in d.items():
            unres[(s, k)] += n
    return res, unres


def compare(snap, vault_root):
    pres, punres, V = pk_graph(vault_root)
    ores, ounres = ob_graph(snap)
    out = {"pkmedia_dupes_dropped": V.v.dupes, "pkmedia_asset_dupes": V.asset_dupes}
    out["resolved_only_obsidian"] = sorted(f"{s} -> {d} x{n}" for (s, d), n in (ores - pres).items())
    out["resolved_only_pkmedia"] = sorted(f"{s} -> {d} x{n}" for (s, d), n in (pres - ores).items())
    out["unresolved_only_obsidian"] = sorted(f"{s} -> {d} x{n}" for (s, d), n in (ounres - punres).items())
    out["unresolved_only_pkmedia"] = sorted(f"{s} -> {d} x{n}" for (s, d), n in (punres - ounres).items())
    out["counts"] = {"obsidian_resolved_edges": sum(ores.values()), "pkmedia_resolved_edges": sum(pres.values()),
                     "obsidian_unresolved": sum(ounres.values()), "pkmedia_unresolved": sum(punres.values())}
    return out


if __name__ == "__main__":
    snap = json.load(open(HERE / "results" / "snapshot-initial.json"))
    root = "/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/obsidian-oracle-vault"
    r = compare(snap, root)
    (HERE / "results" / "case3-graph-diff.json").write_text(json.dumps(r, indent=1))
    print(json.dumps(r, indent=1))
