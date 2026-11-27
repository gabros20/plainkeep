#!/usr/bin/env python3
"""Runs every benchmark REPS times (fresh process each, wrapped in /usr/bin/time -l), keeps the raw
JSON, and writes results/bench-<timestamp>.json and .md with medians, spreads and target verdicts.

    python3 run.py --dir CORPUS_DIR [--reps 5] [--quick] [--no-python] [--long]
"""
import argparse
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
BIN = RUST / "target" / "release" / "pk-bench"


def load():
    return os.getloadavg()[0]


def sh(cmd, label, raw):
    """Run a pk-bench command under /usr/bin/time -l; append the parsed record to raw."""
    l0 = load()
    t = time.perf_counter()
    p = subprocess.run(["/usr/bin/time", "-l"] + [str(c) for c in cmd], capture_output=True, text=True)
    wall = time.perf_counter() - t
    if p.returncode != 0:
        print(f"FAILED {label}: {p.stderr[-800:]}", file=sys.stderr)
        return None
    m = re.search(r"(\d+)\s+maximum resident set size", p.stderr)
    f = re.search(r"(\d+)\s+peak memory footprint", p.stderr)
    last = [ln for ln in p.stdout.strip().splitlines() if ln.startswith("{")][-1]
    rec = json.loads(last)
    rec["label"] = label
    rec["time_l"] = {"wall_s": round(wall, 3), "max_rss_mb": round(int(m.group(1)) / 1048576, 1) if m else None,
                     "peak_footprint_mb": round(int(f.group(1)) / 1048576, 1) if f else None}
    rec["load_avg_1m_before"] = round(l0, 2)
    raw.append(rec)
    print(f"  ok {label}  (load {l0:.1f}, {wall:.1f}s)", file=sys.stderr)
    return rec


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def spread(xs):
    xs = [x for x in xs if x is not None]
    return (min(xs), max(xs)) if xs else (None, None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--no-python", action="store_true")
    ap.add_argument("--long", action="store_true", help="also run the F_FULLFSYNC relocation (minutes)")
    a = ap.parse_args()
    C = Path(a.dir)
    C.mkdir(parents=True, exist_ok=True)
    reps = 2 if a.quick else a.reps
    n_upd = 100 if a.quick else 1000
    n_srch = 200 if a.quick else 1000
    raw = []
    notes, posts, table, work = C / "notes10k", C / "posts20k", C / "table100k", C / "work"

    def gen(path, cmd):
        if not (path / "vault.md").exists() and not (path / "types").exists():
            print(f"generating {path.name}", file=sys.stderr)
            subprocess.run(cmd, check=True, capture_output=True)
    gen(notes, [BIN, "gen-notes", notes, "--n", "10000"])
    gen(posts, [sys.executable, HERE / "gen_posts.py", posts])
    gen(table, [BIN, "gen-table", table, "--n", "100000"])
    for lbl, cmd in (("first-index", ["first-index"]),):
        pass

    meta = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "machine": platform.platform(),
            "cpu": subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip(),
            "ncpu": os.cpu_count(), "reps": reps, "load_avg_at_start": [round(x, 2) for x in os.getloadavg()],
            "rustc": subprocess.run(["rustc", "--version"], capture_output=True, text=True).stdout.strip()}

    print("first index (fresh process, new index file, OS cache warm)", file=sys.stderr)
    for i in range(reps):
        sh([BIN, "first-index", notes], "first-index/notes10k", raw)
    for i in range(max(2, reps - 2)):
        sh([BIN, "first-index", posts], "first-index/posts20k", raw)
    for i in range(max(2, reps - 2)):
        sh([BIN, "first-index", table], "first-index/table100k", raw)
    print("warm start", file=sys.stderr)
    for i in range(reps):
        sh([BIN, "warm", notes], "warm/notes10k", raw)
        sh([BIN, "warm", table], "warm/table100k", raw)
    print("search", file=sys.stderr)
    for i in range(reps):
        sh([BIN, "search", notes, "--n", n_srch], "search/notes10k", raw)
    for i in range(max(2, reps - 2)):
        sh([BIN, "search", table, "--n", n_srch], "search/table100k", raw)
    print("scan + codec", file=sys.stderr)
    for i in range(reps):
        sh([BIN, "scan", notes], "scan/notes10k", raw)
        sh([BIN, "scan", posts], "scan/posts20k", raw)
    for i in range(max(2, reps - 2)):
        sh([BIN, "codec", notes], "codec/notes10k", raw)
    print("fsync", file=sys.stderr)
    sh([BIN, "fsync", C / "fsync-scratch", "--n", 100 if a.quick else 300], "fsync", raw)
    print("updates and commits (each durability on a fresh copy of the corpus)", file=sys.stderr)
    for dur in ("none", "fsync", "tuned", "full"):
        r = reps if dur != "full" else max(2, reps - 2)
        for i in range(r):
            subprocess.run([BIN, "gen-notes", work, "--n", "10000"], check=True, capture_output=True)
            sh([BIN, "update", work, "--n", n_upd if dur != "full" else min(n_upd, 300), "--dur", dur], f"update/{dur}", raw)
        for i in range(r):
            subprocess.run([BIN, "gen-notes", work, "--n", "10000"], check=True, capture_output=True)
            sh([BIN, "commits", work, "--n", 100 if a.quick else 200, "--dur", dur], f"commits/{dur}", raw)
    print("commits on the 100k-row table collection", file=sys.stderr)
    for dur in ("none", "tuned", "full"):
        sh([BIN, "commits", table, "--n", 60 if a.quick else 150, "--dur", dur, "--salt", int(time.time()) % 100000], f"commits/table100k/{dur}", raw)
    print("relocation 20k records files -> table -> files (hash-verified)", file=sys.stderr)
    rel = C / "posts20k-reloc"
    for dur, r in (("none", max(2, reps - 2)), ("fsync", 1), ("tuned", 1)) + ((("full", 1),) if a.long else ()):
        for i in range(r):
            subprocess.run([sys.executable, HERE / "gen_posts.py", rel], check=True, capture_output=True)
            sh([BIN, "relocate", rel, "--dur", dur], f"relocate/{dur}", raw)

    py = None
    if not a.no_python:
        print("python prototype (same operations)", file=sys.stderr)
        t = time.perf_counter()
        pw = C / "pywork"
        subprocess.run([BIN, "gen-notes", pw, "--n", "10000"], check=True, capture_output=True)
        pyposts = C / "posts20k-py"
        subprocess.run([sys.executable, HERE / "gen_posts.py", pyposts], check=True, capture_output=True)
        p = subprocess.run([sys.executable, HERE / "py_bench.py", pw, pyposts, "--commits", "6" if a.quick else "15", "--relocate"], capture_output=True, text=True)
        if p.returncode == 0:
            py = json.loads(p.stdout.strip().splitlines()[-1])
            py["load_avg_1m_before"] = round(load(), 2)
        else:
            print(p.stderr[-800:], file=sys.stderr)

    meta["load_avg_at_end"] = [round(x, 2) for x in os.getloadavg()]
    loads = [r["load_avg_1m_before"] for r in raw]
    meta["load_avg_during_runs"] = {"min": min(loads), "median": statistics.median(loads), "max": max(loads)}

    out = {"meta": meta, "raw": raw, "python": py}
    out["summary"] = summarize(raw, py)
    RES = RUST / "results"
    RES.mkdir(exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    (RES / f"bench-{ts}.json").write_text(json.dumps(out, indent=1))
    md = markdown(out)
    (RES / f"bench-{ts}.md").write_text(md)
    print(md)


def pick(raw, label):
    return [r for r in raw if r["label"] == label]


def summarize(raw, py):
    S = {}
    fi = pick(raw, "first-index/notes10k")
    S["first_index_10k_ms"] = {"median": med([r["wall_ms"] for r in fi]), "spread": spread([r["wall_ms"] for r in fi]),
                               "phases_ms": {k: med([r["stats"][k] for r in fi]) for k in ("scan_ms", "extract_ms", "load_ms")},
                               "peak_rss_mb": round(med([r["time_l"]["max_rss_mb"] for r in fi]), 0), "index_mb": round(med([r["index_bytes"] for r in fi]) / 1e6, 1)}
    for lbl, key in (("first-index/posts20k", "first_index_20k_posts_ms"), ("first-index/table100k", "first_index_100k_rows_ms")):
        v = pick(raw, lbl)
        S[key] = {"median": med([r["wall_ms"] for r in v]), "spread": spread([r["wall_ms"] for r in v]),
                  "peak_rss_mb": round(med([r["time_l"]["max_rss_mb"] for r in v]), 0),
                  "phases_ms": {k: med([r["stats"][k] for r in v]) for k in ("scan_ms", "extract_ms", "load_ms")}}
    for lbl, key in (("warm/notes10k", "warm_10k"), ("warm/table100k", "warm_100k_rows")):
        v = pick(raw, lbl)
        S[key] = {k: med([r[k] for r in v]) for k in ("open_ms", "reconcile_ms", "first_query_ms", "total_ms")}
    for lbl, key in (("search/notes10k", "search_10k"), ("search/table100k", "search_100k_rows")):
        v = pick(raw, lbl)
        S[key] = {"p50_ms": med([r["overall"]["p50_ms"] for r in v]), "p95_ms": med([r["overall"]["p95_ms"] for r in v]),
                  "p95_spread": spread([r["overall"]["p95_ms"] for r in v]), "max_ms": med([r["overall"]["max_ms"] for r in v]),
                  "snippets_p95_ms": med([r["with_snippets"]["p95_ms"] for r in v]),
                  "by_kind_p95_ms": {k: med([r["by_kind"][k]["p95_ms"] for r in v]) for k in (v[0]["by_kind"] if v else {})}}
    S["update"] = {}
    for dur in ("none", "fsync", "tuned", "full"):
        v = pick(raw, f"update/{dur}")
        if not v:
            continue
        S["update"][dur] = {k: {"p50_ms": med([r[k]["p50_ms"] for r in v]), "p95_ms": med([r[k]["p95_ms"] for r in v]), "p95_spread": spread([r[k]["p95_ms"] for r in v])}
                            for k in ("commit_only", "read_plan_commit", "index_only_after_outside_save")}
    S["commits"] = {}
    for lbl in [f"commits/{d}" for d in ("none", "fsync", "tuned", "full")] + [f"commits/table100k/{d}" for d in ("none", "tuned", "full")]:
        v = pick(raw, lbl)
        if not v:
            continue
        res = {}
        for k in ("single_file", "single_row", "mixed_file_plus_row"):
            res[k] = {"p50_ms": med([r["results"][k]["p50_ms"] for r in v]), "p95_ms": med([r["results"][k]["p95_ms"] for r in v])}
        for k in ("changeset_1000_files", "changeset_1000_rows", "changeset_1000_mixed"):
            res[k] = {"ms": med([r["results"][k]["ms"] for r in v]), "records_per_s": med([r["results"][k]["records_per_s"] for r in v])}
        S["commits"][lbl.split("/", 1)[1]] = res
    S["relocate"] = {}
    for dur in ("none", "fsync", "tuned", "full"):
        v = pick(raw, f"relocate/{dur}")
        if v:
            S["relocate"][dur] = {"files_to_table_ms": med([r["files_to_table_ms"] for r in v]), "table_to_files_ms": med([r["table_to_files_ms"] for r in v]),
                                  "records": v[0]["records"], "hash_verified": all(r["verified_table_hashes_equal"] and r["verified_roundtrip_hashes_equal"] for r in v),
                                  "peak_rss_mb": round(med([r["time_l"]["max_rss_mb"] for r in v]), 0), "runs": len(v)}
    c = pick(raw, "codec/notes10k")
    if c:
        S["codec_mb_s"] = {k: med([r[k] for r in c]) for k in ("parse_mb_s", "parse_canonical_mb_s", "parse_canonical_sha256_revision_mb_s", "sha256_only_mb_s", "revision_parallel_mb_s")}
    sc = pick(raw, "scan/notes10k")
    S["scan_10k_ms"] = med([r["ms"] for r in sc])
    S["scan_20k_posts_ms"] = med([r["ms"] for r in pick(raw, "scan/posts20k")])
    f = pick(raw, "fsync")
    if f:
        S["fsync"] = {k: {"p50_ms": v["p50_ms"], "p95_ms": v["p95_ms"]} for k, v in f[-1]["results"].items()}
    if py:
        S["python"] = py
    return S


def verdict(x, limit):
    return "PASS" if x is not None and x < limit else "FAIL"


def markdown(out):
    S, M = out["summary"], out["meta"]
    L = []
    L.append(f"# plainkeep Rust kernel benchmark, {M['date']}\n")
    L.append(f"{M['cpu']} ({M['ncpu']} cores), {M['machine']}, {M['rustc']}. {M['reps']} repetitions, fresh process per run, medians. "
             f"**Machine load average (1 min) during the runs: min {M['load_avg_during_runs']['min']}, median {M['load_avg_during_runs']['median']}, max {M['load_avg_during_runs']['max']}** "
             f"on {M['ncpu']} cores, shared with other agents (ollama, a wasmtime build, Obsidian): treat every number as an upper bound.\n")
    fi = S["first_index_10k_ms"]
    L.append("## Targets from design 4.7 (10,000 notes, ~40 MB, ~5.6 links per note)\n")
    L.append("| Measure | Target | Result (median; min-max across runs) | Verdict |\n|---|---|---|---|")
    L.append(f"| First index, fresh process, new index | < 2000 ms | {fi['median']:.0f} ms ({fi['spread'][0]:.0f}-{fi['spread'][1]:.0f}); scan+hash {fi['phases_ms']['scan_ms']:.0f}, extract {fi['phases_ms']['extract_ms']:.0f}, SQLite load {fi['phases_ms']['load_ms']:.0f}; RSS {fi["peak_rss_mb"]:.0f} MB | {verdict(fi['median'], 2000)} |")
    w = S["warm_10k"]
    L.append(f"| Warm start (open + reconcile 10k files + first query) | n/a (cheap) | {w['total_ms']:.0f} ms (reconcile {w['reconcile_ms']:.0f}) | - |")
    for dur, lab in (("none", "no fsync"), ("fsync", "fsync() = Python-equivalent"), ("tuned", "tuned: one F_FULLFSYNC (the intent)"), ("full", "F_FULLFSYNC on every step")):
        u = S["update"].get(dur)
        if u:
            c = u["commit_only"]
            L.append(f"| One update through the commit protocol, {lab} | p95 < 10 ms | p50 {c['p50_ms']:.2f}, **p95 {c['p95_ms']:.2f} ms** (runs {c['p95_spread'][0]:.1f}-{c['p95_spread'][1]:.1f}) | {verdict(c['p95_ms'], 10)} |")
    u = S["update"].get("none")
    if u:
        c = u["index_only_after_outside_save"]
        L.append(f"| Reindex one file after an outside save (links, tags, props, FTS) | p95 < 10 ms | p50 {c['p50_ms']:.2f}, p95 {c['p95_ms']:.2f} ms | {verdict(c['p95_ms'], 10)} |")
    s = S["search_10k"]
    L.append(f"| Search (FTS5 terms, prefixes, phrases, AND/OR, tag+text), top 20 | p95 < 50 ms | p50 {s['p50_ms']:.2f}, **p95 {s['p95_ms']:.2f} ms** (runs {s['p95_spread'][0]:.1f}-{s['p95_spread'][1]:.1f}), max {s['max_ms']:.1f}; with snippets p95 {s['snippets_p95_ms']:.1f} | {verdict(s['p95_ms'], 50)} |")
    s2 = S.get("search_100k_rows")
    if s2 and s2["p95_ms"] is not None:
        L.append(f"| Search over the 100k-row collection | p95 < 50 ms | p50 {s2['p50_ms']:.2f}, p95 {s2['p95_ms']:.2f} ms | {verdict(s2['p95_ms'], 50)} |")
    L.append("")
    L.append("Search p95 by query kind (ms): " + ", ".join(f"{k} {v:.2f}" for k, v in s["by_kind_p95_ms"].items()) + "\n")
    L.append("## Larger collections (M4)\n")
    L.append("| Collection | First index | Peak RSS | Warm open + reconcile |\n|---|---|---|---|")
    for key, lab, wk in (("first_index_20k_posts_ms", "20,000 posts (files)", None), ("first_index_100k_rows_ms", "100,000 rows (table)", "warm_100k_rows")):
        v = S[key]
        wm = f"{S[wk]['total_ms']:.0f} ms" if wk else "-"
        L.append(f"| {lab} | {v['median']:.0f} ms (scan+hash {v['phases_ms']['scan_ms']:.0f}, load {v['phases_ms']['load_ms']:.0f}) | {v['peak_rss_mb']:.0f} MB | {wm} |")
    L.append("")
    L.append("## Commit latency and throughput (ms)\n")
    L.append("| Durability | single file p50/p95 | single row p50/p95 | file+row p50/p95 | 1000 files | 1000 rows | 1000 mixed |\n|---|---|---|---|---|---|---|")
    for k, v in S["commits"].items():
        L.append(f"| {k} | {v['single_file']['p50_ms']:.2f} / {v['single_file']['p95_ms']:.2f} | {v['single_row']['p50_ms']:.2f} / {v['single_row']['p95_ms']:.2f} | "
                 f"{v['mixed_file_plus_row']['p50_ms']:.2f} / {v['mixed_file_plus_row']['p95_ms']:.2f} | {v['changeset_1000_files']['ms']:.0f} ms ({v['changeset_1000_files']['records_per_s']:.0f}/s) | "
                 f"{v['changeset_1000_rows']['ms']:.0f} ms ({v['changeset_1000_rows']['records_per_s']:.0f}/s) | {v['changeset_1000_mixed']['ms']:.0f} ms ({v['changeset_1000_mixed']['records_per_s']:.0f}/s) |")
    L.append("")
    L.append("## Relocation, 20,000 records files -> table -> files, every content hash verified\n")
    L.append("| Durability | files -> table | table -> files | hashes equal | peak RSS |\n|---|---|---|---|---|")
    for d, v in S["relocate"].items():
        L.append(f"| {d} | {v['files_to_table_ms']/1e3:.1f} s | {v['table_to_files_ms']/1e3:.1f} s | {v['hash_verified']} | {v['peak_rss_mb']:.0f} MB |")
    L.append("")
    if "codec_mb_s" in S:
        c = S["codec_mb_s"]
        L.append(f"## Codec throughput (single thread unless noted)\n\nparse {c['parse_mb_s']:.0f} MB/s, parse+canonical {c['parse_canonical_mb_s']:.0f} MB/s, parse+canonical+SHA-256 revision {c['parse_canonical_sha256_revision_mb_s']:.0f} MB/s, SHA-256 alone {c['sha256_only_mb_s']:.0f} MB/s; revision on all cores {c['revision_parallel_mb_s']:.0f} MB/s. Scan (read+parse+hash, parallel) of 10k notes {S['scan_10k_ms']:.0f} ms, of 20k posts {S['scan_20k_posts_ms']:.0f} ms.\n")
    if "fsync" in S:
        L.append("## fsync on this Mac (ms per operation)\n\n| Operation | p50 | p95 |\n|---|---|---|")
        for k, v in sorted(S["fsync"].items()):
            L.append(f"| {k} | {v['p50_ms']:.3f} | {v['p95_ms']:.3f} |")
        L.append("")
    py = S.get("python")
    if py:
        rs = S["first_index_10k_ms"]["median"]
        L.append("## Python prototype vs Rust (same machine, same session)\n")
        L.append("| Operation | Python | Rust | Ratio |\n|---|---|---|---|")
        pc = py["codec_notes"]
        rc = S.get("codec_mb_s", {})
        for k, lab in (("parse_mb_s", "codec parse"), ("parse_canonical_mb_s", "codec parse+canonical"), ("parse_canonical_sha256_revision_mb_s", "codec parse+canonical+revision")):
            if k in rc:
                L.append(f"| {lab}, MB/s (1 thread) | {pc[k]:.0f} | {rc[k]:.0f} | {rc[k]/pc[k]:.1f}x |")
        L.append(f"| Scan + parse + hash 10k notes (kernel.index vs parallel scan) | {py['notes_first_index_ms']['median']:.0f} ms | {S['scan_10k_ms']:.0f} ms | {py['notes_first_index_ms']['median']/S['scan_10k_ms']:.1f}x |")
        L.append(f"| First index incl. links, tags, props, FTS (Python has none) | {py['notes_first_index_ms']['median']:.0f} ms (scan only) | {rs:.0f} ms | - |")
        sc = S["commits"].get("fsync")
        if sc:
            L.append(f"| Single-file commit (Python validates with a full index() each time; durability = fsync) | p50 {py['notes_single_file_commit']['p50_ms']:.0f} ms | p50 {sc['single_file']['p50_ms']:.2f} ms | {py['notes_single_file_commit']['p50_ms']/sc['single_file']['p50_ms']:.0f}x |")
        L.append(f"| Scan 20k posts (parse + hash) | {py['posts_scan_index_ms']['median']:.0f} ms | {S['scan_20k_posts_ms']:.0f} ms | {py['posts_scan_index_ms']['median']/S['scan_20k_posts_ms']:.1f}x |")
        if "posts_relocate" in py and "none" in S["relocate"]:
            pr, rr = py["posts_relocate"], S["relocate"]["fsync"] if "fsync" in S["relocate"] else S["relocate"]["none"]
            L.append(f"| Relocate 20k posts files -> table | {pr['files_to_table_ms']/1e3:.1f} s | {rr['files_to_table_ms']/1e3:.1f} s | {pr['files_to_table_ms']/rr['files_to_table_ms']:.1f}x |")
            L.append(f"| Relocate 20k posts table -> files | {pr['table_to_files_ms']/1e3:.1f} s | {rr['table_to_files_ms']/1e3:.1f} s | {pr['table_to_files_ms']/rr['table_to_files_ms']:.1f}x |")
        L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    main()
