#!/usr/bin/env python3
"""The same operations as pk-bench, on the Python prototype (proto/kernel/kernel.py, codec.py).

    python3 py_bench.py NOTES_DIR POSTS_DIR [--commits N] [--relocate]

Prints one JSON object. Python's durability is os.fsync + SQLite synchronous=FULL (no fullfsync), i.e.
the Rust `fsync` preset, so compare with that row.
"""
import json
import statistics
import sys
import time
from pathlib import Path

KERNEL = Path(__file__).resolve().parents[2] / "kernel"
sys.path.insert(0, str(KERNEL))
import codec  # noqa: E402
import kernel as K  # noqa: E402


def timed(f):
    t = time.perf_counter()
    r = f()
    return (time.perf_counter() - t) * 1e3, r


def lat(v):
    s = sorted(v)
    return {"n": len(s), "p50_ms": round(s[len(s) // 2], 3), "p95_ms": round(s[min(len(s) - 1, int(len(s) * 0.95))], 3),
            "max_ms": round(s[-1], 3), "mean_ms": round(statistics.mean(s), 3)}


def codec_throughput(root):
    files = [p.read_bytes() for p in sorted(Path(root).rglob("*.md")) if not any(x.startswith(".") for x in p.relative_to(root).parts)]
    mb = sum(map(len, files)) / 1e6
    out = {"files": len(files), "mb": round(mb, 2)}
    for name, fn in (("parse_mb_s", lambda d: codec.parse(d)),
                     ("parse_canonical_mb_s", lambda d: codec.canonical(*codec.parse(d))),
                     ("parse_canonical_sha256_revision_mb_s", lambda d: codec.revision("x", *codec.parse(d)))):
        best = 1e9
        for _ in range(3):
            t = time.perf_counter()
            for d in files:
                fn(d)
            best = min(best, time.perf_counter() - t)
        out[name] = round(mb / best, 2)
    return out


def main():
    a = sys.argv[1:]
    notes, posts = a[0], a[1]
    n_commits = int(a[a.index("--commits") + 1]) if "--commits" in a else 15
    out = {}
    out["codec_notes"] = codec_throughput(notes)

    # first index = full scan + parse + revision of every record (kernel.py has no full-text index)
    runs = []
    for _ in range(3):
        k = K.Kernel(notes)
        ms, (recs, errors) = timed(k.index)
        runs.append(ms)
    out["notes_first_index_ms"] = {"runs": [round(x, 1) for x in runs], "median": round(statistics.median(runs), 1),
                                   "records": len(recs), "errors": len(errors)}
    # a single-file commit (kernel.py validates against a FULL index() on every commit)
    k = K.Kernel(notes)
    recs, _ = k.index()
    ids = [rid for rid, c in recs.items() if c["header"].get("type") == "note"][:n_commits + 3]
    lats = []
    for i, rid in enumerate(ids):
        c = recs[rid]
        ch = k.put(c, c["header"], c["body"] + f"\nUpdate {i}: edited.\n")
        ms, _ = timed(lambda: k.commit([ch]))
        if i >= 3:
            lats.append(ms)
        recs, _ = k.index() if False else (recs, None)
    out["notes_single_file_commit"] = lat(lats)

    kp = K.Kernel(posts)
    runs = []
    for _ in range(3):
        ms, (precs, perr) = timed(kp.index)
        runs.append(ms)
    out["posts_scan_index_ms"] = {"runs": [round(x, 1) for x in runs], "median": round(statistics.median(runs), 1), "records": len(precs), "errors": len(perr)}
    if "--relocate" in a:
        before = {rid: codec.content_hash(c["header"], c["body"]) for rid, c in precs.items() if c["header"].get("type") != "type"}
        ms1, n1 = timed(lambda: kp.relocate("source", "table"))
        mid, _ = kp.index()
        ok_mid = {rid: codec.content_hash(c["header"], c["body"]) for rid, c in mid.items() if c["header"].get("type") != "type"} == before
        ms2, n2 = timed(lambda: kp.relocate("source", "files"))
        aft, _ = kp.index()
        ok_aft = {rid: codec.content_hash(c["header"], c["body"]) for rid, c in aft.items() if c["header"].get("type") != "type"} == before
        out["posts_relocate"] = {"records": n1, "files_to_table_ms": round(ms1, 1), "table_to_files_ms": round(ms2, 1),
                                 "verified_table_hashes_equal": ok_mid, "verified_roundtrip_hashes_equal": ok_aft}
    print(json.dumps(out))


if __name__ == "__main__":
    main()
