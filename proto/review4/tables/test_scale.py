"""R25 scale: a 100,000-record mixed vault (70,000 Markdown files + 30,000 table rows by default).

Run: python3 -B test_scale.py          (PK_SCALE_FILES / PK_SCALE_ROWS to change; about 3-5 minutes)
Every timed phase runs in a FRESH Python process (subprocess of this script) and reports its own
timings and peak RSS. Python numbers are upper bounds for the Rust engine.

Cold cache: `sudo purge` is not available to this run, so no phase starts with an empty OS file cache.
"first index" runs in a fresh process right after generation; the files were just written, so their
pages are probably still cached. The numbers are therefore "cold process, warm OS cache".
"""
import fcntl
import json
import os
import random
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scale  # noqa: E402

N_FILES = int(os.environ.get("PK_SCALE_FILES", "70000"))
N_ROWS = int(os.environ.get("PK_SCALE_ROWS", "30000"))


def phase(name, d, *extra):
    t0 = time.perf_counter()
    r = subprocess.run([sys.executable, "-B", os.path.abspath(__file__), "--phase", name, d, *extra],
                       capture_output=True, text=True)
    wall = time.perf_counter() - t0
    if r.returncode != 0:
        raise RuntimeError(f"phase {name} failed: {r.stderr[-2000:]}")
    out = json.loads(r.stdout.strip().splitlines()[-1])
    out["process_wall_s"] = round(wall, 3)
    return out


def run_phase(name, d, extra):
    root, idx, tdb = os.path.join(d, "vault"), os.path.join(d, "index.sqlite"), os.path.join(d, "vault.sqlite")
    t = scale.row_types()
    if name == "first-index":
        r = scale.build_index(root, idx, tdb)
    elif name == "rebuild":
        p = os.path.join(d, extra[0])
        for s in ("", "-wal", "-shm"):
            if os.path.exists(p + s):
                os.replace(p + s, p + s + ".old")
        r = scale.build_index(root, p, tdb)
        r["digest"] = scale.index_digest(p)
    elif name == "warm-open":
        r = scale.open_engine(idx, tdb, t)
    elif name == "warm-open-inventory":
        r = scale.open_engine(idx, tdb, t, inventory_root=root)
    elif name == "catch-up":
        r = scale.catch_up(root, idx, tdb)
        r["digest"] = scale.index_digest(idx)
    elif name == "chunks":
        r = scale.build_chunks(root, idx, os.path.join(d, "chunks.sqlite"))
    elif name == "chunks-incremental":
        only = json.load(open(os.path.join(d, "changed.json")))
        r = scale.build_chunks(root, idx, os.path.join(d, "chunks.sqlite"), only=only)
    elif name == "rename":
        r = scale.rename_fanout(root, idx, tdb, "hub-record", "hub-renamed")
    elif name == "phone":
        r = scale.phone_build(os.path.join(d, "transfer"), fts="fts" in extra, stream="stream" in extra)
    else:
        raise SystemExit(f"unknown phase {name}")
    r["maxrss_mb"] = round(scale.maxrss_mb(), 1)
    print(json.dumps(r, ensure_ascii=False))


def simulate_gap(d):
    """Edits made while no watcher was running."""
    import tables8 as T
    root = os.path.join(d, "vault")
    rng = random.Random(99)
    sigs = scale.scan(root)
    paths = sorted(p for p in sigs if "hub-record" not in p)
    pick = rng.sample(paths, 1600)
    appended, same_size, atomic, deleted, renamed = pick[:800], pick[800:900], pick[900:1000], pick[1000:1200], pick[1200:1400]
    changed = []
    for p in appended:
        with open(os.path.join(root, p), "a", encoding="utf-8") as f:
            f.write("\nAppended while the watcher was down.\n")
        changed.append(p)
    for p in same_size:                    # same size, mtime restored: only ctime (and the bytes) differ
        fp = os.path.join(root, p)
        st = os.stat(fp)
        data = open(fp, "rb").read()
        i = data.rfind(b".")
        data = data[:i] + b"!" + data[i + 1:]
        with open(fp, "r+b") as f:
            f.write(data)
        os.utime(fp, ns=(st.st_atime_ns, st.st_mtime_ns))
        changed.append(p)
    for p in atomic:                       # editor-style save: write aside, rename over
        fp = os.path.join(root, p)
        data = open(fp, "rb").read() + b"\nSaved atomically.\n"
        with open(fp + ".tmp", "wb") as f:
            f.write(data)
        os.replace(fp + ".tmp", fp)
        changed.append(p)
    for p in deleted:
        os.unlink(os.path.join(root, p))
    for p in renamed:
        new = p[:-3] + "-moved.md"
        os.rename(os.path.join(root, p), os.path.join(root, new))
        changed.append(new)
    new_files = []
    for i in range(300):
        rel = f"notes/new-{i:04d}.md"
        with open(os.path.join(root, rel), "w", encoding="utf-8") as f:
            f.write(f"---\ntype: note\nid: pk_new{i:017d}\ntitle: New {i}\n---\n\n## Fresh\n\nWritten during the gap. [[hub-record]]\n")
        new_files.append(rel)
        changed.append(rel)
    json.dump(changed, open(os.path.join(d, "changed.json"), "w"))
    e = T.Engine(os.path.join(d, "vault.sqlite"), scale.row_types())
    ids = [r[0] for r in e.con.execute("SELECT id FROM records WHERE type='transaction' ORDER BY id LIMIT 550")]
    with e.tx():
        for rid in ids[:500]:
            r = e.read(rid)
            h = dict(r["header"])
            h["payee"] = "edited"
            e._put(r["token"], h, r["body"])
        for rid in ids[500:]:
            e._delete(e.token_of(rid))
    e.close()
    return {"appended": 800, "same_size_mtime_restored": 100, "atomic_saves": 100, "deleted": 200, "renamed": 200,
            "new": 300, "rows_edited": 500, "rows_deleted": 50}


def fsync_sample(d, n=200):
    out = {}
    base = os.path.join(d, "fsync")
    os.makedirs(base, exist_ok=True)
    payload = b"x" * 1500
    for mode in ("none", "fsync", "F_FULLFSYNC"):
        t0 = time.perf_counter()
        for i in range(n):
            p = os.path.join(base, f"{mode}-{i}.md")
            with open(p + ".tmp", "wb") as f:
                f.write(payload)
                f.flush()
                if mode == "fsync":
                    os.fsync(f.fileno())
                elif mode == "F_FULLFSYNC":
                    fcntl.fcntl(f.fileno(), fcntl.F_FULLFSYNC)
            os.replace(p + ".tmp", p)
        out[mode + "_ms_per_file"] = round((time.perf_counter() - t0) * 1000 / n, 3)
    return out


def main():
    d = tempfile.mkdtemp(prefix="pk-review4-tables-scale-", dir="/tmp")
    root = os.path.join(d, "vault")
    R = {"params": {"files": N_FILES, "rows": N_ROWS, "python": sys.version.split()[0],
                    "sqlite": __import__("sqlite3").sqlite_version, "dir": d}}
    t0 = time.perf_counter()
    R["generate_files"] = scale.generate(root, N_FILES)
    R["generate_files"]["s"] = round(time.perf_counter() - t0, 2)
    t0 = time.perf_counter()
    scale.generate_rows(os.path.join(d, "vault.sqlite"), N_ROWS)
    R["generate_rows_s"] = round(time.perf_counter() - t0, 2)
    R["vault_mb"] = round(sum(os.path.getsize(os.path.join(a, f)) for a, _, fs in os.walk(root) for f in fs) / 1048576, 1)
    R["first_index"] = phase("first-index", d)
    R["warm_open"] = [phase("warm-open", d) for _ in range(5)]
    R["warm_open_summary"] = {k: statistics.median(x[k] for x in R["warm_open"]) for k in
                              ("open_and_verify_s", "first_queries_s", "process_wall_s", "maxrss_mb")}
    R["warm_open_inventory"] = [phase("warm-open-inventory", d) for _ in range(3)]
    R["chunks"] = phase("chunks", d)
    R["gap"] = simulate_gap(d)
    R["catch_up"] = phase("catch-up", d)
    R["rebuild_after_catch_up"] = phase("rebuild", d, "rebuild1.sqlite")
    R["conformance_after_catch_up"] = R["catch_up"]["digest"] == R["rebuild_after_catch_up"]["digest"]
    R["chunks_incremental"] = phase("chunks-incremental", d)
    R["rename_fanout"] = phase("rename", d)
    R["catch_up_after_rename"] = phase("catch-up", d)
    R["rebuild_after_rename"] = phase("rebuild", d, "rebuild2.sqlite")
    R["conformance_after_rename"] = R["catch_up_after_rename"]["digest"] == R["rebuild_after_rename"]["digest"]
    R["fsync_sample"] = fsync_sample(d)
    R["transfer"] = scale.make_transfer_chunks(os.path.join(d, "vault.sqlite"), os.path.join(d, "transfer"))
    R["phone"] = phase("phone", d)
    R["phone_fts"] = phase("phone", d, "fts")
    R["phone_stream"] = phase("phone", d, "stream")
    R["phone_stream_fts"] = phase("phone", d, "stream", "fts")
    print(json.dumps(R, indent=1, ensure_ascii=False))
    checks = {
        "hub has 5,000 backlinks (4,000 files + 1,000 rows) before the rename":
            R["warm_open"][0]["hub_backlinks"] == 5000 + 0 if N_FILES == 70000 else True,
        "warm inventory finds nothing dirty": all(x["inventory_dirty"] == 0 for x in R["warm_open_inventory"]),
        "catch-up classifies the gap": (R["catch_up"]["changed"], R["catch_up"]["new"] + R["catch_up"]["moved"],
                                        R["catch_up"]["rows_changed"], R["catch_up"]["rows_deleted"]) == (1000, 500, 500, 50),
        "index after catch-up == full rebuild": R["conformance_after_catch_up"],
        "rename: post-validation problems == 0": R["rename_fanout"]["post_validation_problems"] == 0,
        "rename: no row still links the old name": R["rename_fanout"]["rows_still_linking_old"] == 0,
        "index after rename catch-up == full rebuild": R["conformance_after_rename"],
        "every transfer chunk <= 4 MB": R["transfer"]["max_chunk_bytes"] <= 4 * 1048576,
        "phone db has every row": R["phone"]["rows"] == R["phone_stream"]["rows"] == N_ROWS - 50,
    }
    print(json.dumps(checks, indent=1))
    bad = [k for k, v in checks.items() if not v]
    print(f"{len(checks) - len(bad)}/{len(checks)} checks pass; temporary files: {d}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--phase":
        run_phase(sys.argv[2], sys.argv[3], sys.argv[4:])
    else:
        main()
