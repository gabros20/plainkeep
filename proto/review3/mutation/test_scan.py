#!/usr/bin/env python3
"""R11 measurement: 100,000 small Markdown files under /tmp.

  full scan      recursive os.scandir + lstat of every entry -> {path: (size, mtime_ns, ctime_ns, ino)}
  warm rescan    the same again, diffed against the previous inventory (0 changes)
  content scan   read + sha256 of every file (what an inventory that trusts no signature costs)
  dirty queue    1,000 files changed; the queue holds their paths (as a watcher would deliver them):
                 lstat each, and read + hash + parse the id of those whose signature changed
  rescan diff    the same 1,000 changes found by a full rescan instead of a queue

Python numbers are UPPER BOUNDS for the engine: a Rust scanner does the same system calls without the
interpreter (and on macOS can batch attributes with getattrlistbulk). The page cache is warm for every
run, since the files were just written and `purge` needs root: there is no true cold number here.

    python3 -B test_scan.py       (PK_N=20000 for a smaller tree)
"""
import hashlib
import os
import random
import re
import resource
import statistics
import time
from pathlib import Path

import common
from common import say, scratch, drop

N = int(os.environ.get("PK_N", 100_000))
DIRTY = 1000
REPS = 3
ID = re.compile(rb"^id: *(\S+)", re.M)


def build(root):
    t = time.perf_counter()
    per = 500
    for i in range(N):
        d = root / f"area{i // (per * 20):02d}" / f"f{(i // per) % 20:02d}"
        if i % per == 0:
            d.mkdir(parents=True, exist_ok=True)
        (d / f"note-{i:06d}.md").write_bytes(
            f"---\nid: pk_{i:06d}\ntype: note\ntitle: Note {i}\ntags: [a, b]\n---\n# Note {i}\n\n"
            f"Some text for note {i}, linking [[note-{(i * 7) % N:06d}]].\n".encode())
    return time.perf_counter() - t


def scan(root):
    out = {}
    stack = [str(root)]
    while stack:
        d = stack.pop()
        with os.scandir(d) as it:
            for e in it:
                if e.name.startswith("."):
                    continue
                if e.is_dir(follow_symlinks=False):
                    stack.append(e.path)
                elif e.name.endswith(".md"):
                    st = e.stat(follow_symlinks=False)
                    out[e.path] = (st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino)
    return out


def content_scan(inv):
    h = {}
    for p in inv:
        with open(p, "rb") as f:
            h[p] = hashlib.sha256(f.read()).hexdigest()
    return h


def timed(fn, *a):
    t = time.perf_counter()
    r = fn(*a)
    return time.perf_counter() - t, r


def main():
    t0 = time.time()
    root = scratch("scan")
    try:
        say(f"== R11: {N:,} Markdown files (~170 bytes each) in {N // 500} folders, APFS, Python "
            f"{os.sys.version.split()[0]} ==")
        say(f"   build: {build(root):.1f} s")
        full, inv = [], None
        for _ in range(REPS):
            dt, inv = timed(scan, root)
            full.append(dt)
        say(f"   full signature scan (scandir + lstat): first {full[0] * 1000:.0f} ms, median of {REPS} "
            f"{statistics.median(full) * 1000:.0f} ms, {len(inv):,} files")
        warm = []
        for _ in range(REPS):
            t = time.perf_counter()
            again = scan(root)
            changed = [p for p, s in again.items() if inv.get(p) != s]
            warm.append(time.perf_counter() - t)
        say(f"   warm rescan + diff: median {statistics.median(warm) * 1000:.0f} ms, changes found {len(changed)}")
        cs = []
        for _ in range(2):
            dt, hashes = timed(content_scan, inv)
            cs.append(dt)
        say(f"   content scan (read + sha256 every file): median {statistics.median(cs) * 1000:.0f} ms")
        # dirty queue catch-up
        rng = random.Random(7)
        q_times, r_times = [], []
        for rep in range(REPS):
            paths = rng.sample(sorted(inv), DIRTY)
            time.sleep(0.01)
            for p in paths:
                with open(p, "ab") as f:
                    f.write(f"edit {rep}\n".encode())
            t = time.perf_counter()
            index = {}
            for p in paths:                                     # the dirty-path queue
                st = os.lstat(p)
                s = (st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino)
                if s != inv[p]:
                    with open(p, "rb") as f:
                        data = f.read()
                    index[p] = (hashlib.sha256(data).hexdigest(), ID.search(data).group(1))
                    inv[p] = s
            q_times.append(time.perf_counter() - t)
            assert len(index) == DIRTY
            for p in paths[:DIRTY // 2]:                         # change again for the rescan variant
                with open(p, "ab") as f:
                    f.write(b"again\n")
            t = time.perf_counter()
            again = scan(root)
            ch = [p for p, s in again.items() if inv.get(p) != s]
            for p in ch:
                with open(p, "rb") as f:
                    data = f.read()
                hashlib.sha256(data).hexdigest()
            r_times.append(time.perf_counter() - t)
            inv = again
        say(f"   dirty-queue catch-up of {DIRTY:,} changed files (lstat + read + sha256 + id): median "
            f"{statistics.median(q_times) * 1000:.0f} ms")
        say(f"   the same kind of catch-up by full rescan + diff ({DIRTY // 2} changed): median "
            f"{statistics.median(r_times) * 1000:.0f} ms")
        say(f"   peak RSS of this process: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.0f} MB "
            f"(inventory + hashes of {N:,} files in Python dicts)")
    finally:
        t = time.perf_counter()
        drop(root)
        say(f"   cleanup {time.perf_counter() - t:.1f} s")
    say(f"== test_scan done ({time.time() - t0:.0f} s) ==")
    (common.HERE / "raw_scan.txt").write_text("\n".join(common.OUT) + "\n")


if __name__ == "__main__":
    main()
