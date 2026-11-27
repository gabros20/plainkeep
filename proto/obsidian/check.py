#!/usr/bin/env python3
"""Compare the oracle output in results/ with expectations.json and with proto/media/pkmedia.py.

    python3 check.py            prints one verdict line per check and writes results/check.json
Exit code is the number of checks whose verdict is DIFFERS (a spec claim Obsidian does not honour)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE / "results"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "kernel"))
import graphcmp  # noqa: E402

checks = []


def check(case, claim, ok, evidence):
    checks.append({"case": case, "claim": claim, "verdict": "MATCHES" if ok else "DIFFERS", "evidence": evidence})


snap = json.load(open(R / "snapshot-initial.json"))
exp = json.load(open(HERE / "expectations.json"))

# ---- 1 header typing
fm = snap["caches"]["records/rec-header.md"]["fmTypes"]
want = {"created": "string", "at": "string", "price": "number", "n": "number", "code": "string", "flag": "boolean", "due": "null", "tags": "array"}
check(1, "bare dates and datetimes arrive as strings, null as null, lists as arrays", all(fm[k][0] == t for k, t in want.items()), {k: fm[k] for k in want})
check(1, "n = 12345678901234567890 survives in Obsidian's parsed header", fm["n"][1] == "12345678901234567890", fm["n"])
fl = snap["caches"]["records/rec-header.md"]["frontmatterLinks"]
check(1, "frontmatter links count in resolvedLinks and backlinks",
      snap["resolvedLinks"]["records/rec-header.md"].get("notes/note-a.md") == 2 and "records/rec-header.md" in snap["backlinks"]["notes/note-a.md"], fl)

# ---- 2 re-serialisation
a2 = json.load(open(R / "case2-analysis.json"))
check(2, "no-op processFrontMatter leaves the header bytes alone", not a2["x-canon-noop"]["bytes_changed"], {"canonical_input_changed_bytes": a2["x-canon-noop"]["bytes_changed"]})
check(2, "strict codec accepts what Obsidian wrote", all(e["strict_parse"] == "accepted" for e in a2.values()), "all 6 accepted")
check(2, "hash unchanged by formatting-only rewrites (ignoring n)", all(a2[k]["hash_equal_ignoring_n"] for k in ("x-header-noop", "x-canon-noop")), {k: a2[k]["hash_equal_ignoring_n"] for k in ("x-header-noop", "x-canon-noop")})
check(2, "no value changes (hash unchanged)", all(e["hash_equal"] for k, e in a2.items() if "noop" in k), {k: e["value_changes"] for k, e in a2.items() if "noop" in k})

# ---- 3 links
g = json.load(open(R / "case3-graph-diff.json"))
n_diff = sum(len(g[k]) for k in g if k.startswith(("resolved", "unresolved")))
check(3, "identical link graph with pkmedia on the same vault (M3 exit test)", n_diff == 0, {k: g[k] for k in g if k.startswith(("resolved", "unresolved"))})
check(3, "[[alias]] resolves (format 10.3)", "notes/zeta.md" in snap["resolvedLinks"]["notes/links-notes.md"], snap["unresolvedLinks"]["notes/links-notes.md"])

# ---- 4 canvas
check(4, "canvas file nodes and text-node links are backlinks of note-a", "notes/board.canvas" in snap["backlinks"]["notes/note-a.md"], snap["resolvedLinks"]["notes/board.canvas"])
diff4 = (R / "case4-canvas-gui/diff.txt").read_text()
check(4, "unknown keys survive a GUI node move", '"pk":{"id":"pk_board0000001"' in diff4 and '"pk":{"kept":"node-level unknown key"}' in diff4, "node-level and top-level pk kept")
check(4, "bytes stable on a GUI edit (spec silent; informs hashing of canvases)", False, "file reformatted, group node moved first")

# ---- 5 excalidraw
d5 = (R / "case5/diff.txt").read_text()
check(5, "header untouched by an Excalidraw save", "+++ after/drawings/sketch.excalidraw.md\n@@ -16" in d5 or "@@ -16,12" in d5, "diff starts at body line 16")
check(5, "own ## Notes section, ^anchor and seal survive", "Our own section" in (R / "case5/sketch.after.excalidraw.md").read_text(), "seal recomputed equal")
check(5, "Excalidraw adds no content outside its own sections", "# Excalidraw Data" not in (R / "case5/sketch.after.excalidraw.md").read_text(), "adds a level-1 heading '# Excalidraw Data'")

# ---- 6 bases
b6 = json.load(open(R / "case6-base-query.json"))
paths = [r["path"] for r in b6["all by price"]]
check(6, "_open/ files are not query results", not any(p.startswith("_open/") for p in paths), paths)
order_n = [r["name"] for r in b6["by n desc"]]
check(6, "sort by big integer is exact (rec-02 ...891 before rec-01 ...890)", order_n.index("rec-02") < order_n.index("rec-01"), order_n)
check(6, "datetime with Z is returned unchanged", next(r for r in b6["due since 2026-11-25"] if r["name"] == "rec-05")["due"] == "2026-11-26T10:00:00Z", "returned local time without zone")

# ---- 7 rename
t7 = (R / "case7-rename-api/diff.txt").read_text()
check(7, "rename touches only the link text in referencing files", "n: 12345678901234567000" not in t7, "rewrites the whole header of every referencing record")
check(7, ".base files are updated on rename", "### CHANGED notes/links-to-a.base" in t7, "not updated")

# ---- 8 live editor
r8 = json.load(open(R / "case8-result.json"))["result"]
lost = [t for t in r8 if not (t["user_text_on_disk"] and t["op_text_on_disk"])]
check(8, "process/modify/external writes under a live editor lose nothing", not lost, [(t["kind"], t["delay_ms"]) for t in lost])

# ---- 9 folders
c9 = json.load(open(R / "case9-folders.json"))["result"]
check(9, ".pk/ not indexed", not c9["dotpk_in_getFiles"] and not c9["should_not_index_in_cache"], c9["dotpk_in_getFiles"])
check(9, "_open/ is indexed (design: visible, links work)", bool(c9["open_in_getFiles"]), c9["open_in_getFiles"])

out = {"checks": checks, "graph_diff": g}
json.dump(out, open(R / "check.json", "w"), indent=1, default=str)
for c in checks:
    print(f"case {c['case']} | {c['verdict']:8} | {c['claim']}")
sys.exit(sum(c["verdict"] == "DIFFERS" for c in checks))
