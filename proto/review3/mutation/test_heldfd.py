#!/usr/bin/env python3
"""Held-descriptor writers at many delays against the R2 custody protocol.

A separate editor process opens the note, the engine mutates it (replace with exchange, replace
without exchange, remove, or a files->table relocation), and the editor writes through its descriptor
D ms after the engine returned. A sweeper runs every 20 ms with a retention of 0.5 s (scaled down
from a real retention of minutes). Two release gates:
  as-written  R2 text: unchanged for the retention AND bytes equal the expected ones
  amended     the same AND no process has the custody file open (proc_listpidspath)

    python3 -B test_heldfd.py        (PK_QUICK=1: 3 trials per cell instead of 6)
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import common
from common import say, scratch, drop, codec, build_reloc_vault
import custody
import kernel_r2 as KR2

QUICK = bool(os.environ.get("PK_QUICK"))
TRIALS = 3 if QUICK else 6
RET = 0.5
DELAYS = [0, 10, 50, 250, 600, 1000, 2000]
HOLD_AFTER = 300           # ms the editor keeps its descriptor after writing
FAIL = []


def editor(path, delay, marker, hold=HOLD_AFTER):
    p = subprocess.Popen([sys.executable, "-B", str(common.HERE / "editor_proc.py"), str(path), str(delay), marker,
                          str(hold)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "READY"
    return p


def find(root, marker):
    m = marker.encode()
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.endswith((".json", ".sqlite", ".sqlite-wal", ".sqlite-shm")):
                continue
            try:
                if m in (Path(dp) / f).read_bytes():
                    return os.path.relpath(os.path.join(dp, f), root)
            except OSError:
                pass
    return None


def trial(op, delay, gate, n):
    root = scratch(f"heldfd-{op}-{delay}-{gate}-{n}")
    marker = f"LATE-{op}-{delay}-{n}"
    oc = gate == "amended"
    try:
        if op == "relocation":
            build_reloc_vault(root, 8)
            rel = "bookmarks/post/post-001.md"
            ed = editor(root / rel, delay, marker)
            k = KR2.Kernel(root, retention=RET, open_check=oc)
            k.transition("bookmark", "table")
            sweep = k.sweep
            store = k.cust
        else:
            rel = "notes/x.md"
            common.wr(root, rel, {"type": "note", "id": "pk_x"}, "body\n")
            store = custody.Store(root, retention=RET, open_check=oc, no_exchange=(op == "replace-noexch"))
            base = custody.sha(root / rel)
            ed = editor(root / rel, delay, marker)
            if op.startswith("replace"):
                r = store.replace(rel, b"---\nid: pk_x\n---\nengine version\n", base, "op", "x")
            else:
                r = store.remove(rel, base, "op", "x")
            assert r["outcome"] == "applied", r
            sweep = store.sweep
        ed.stdin.write("GO\n")
        ed.stdin.flush()
        t_end = time.monotonic() + delay / 1000 + RET + 1.5
        released = 0
        while time.monotonic() < t_end:
            released += sweep()["released"]
            time.sleep(0.02)
        ed.wait()
        for _ in range(3):
            released += sweep()["released"]
        where = find(root, marker)
        cands = len(store.candidates())
        if op == "relocation":
            k.close()
        lost = where is None
        return lost, cands, released
    finally:
        drop(root)


def main():
    t0 = time.time()
    ops = ["replace-exch", "replace-noexch", "remove", "relocation"]
    say(f"== held-descriptor grid: retention {RET} s, sweep every 20 ms, editor keeps fd {HOLD_AFTER} ms after "
        f"writing; cell = lost/{TRIALS} ==")
    jobs = {}
    with ThreadPoolExecutor(8) as ex:
        for op in ops:
            for gate in ("as-written", "amended"):
                for d in DELAYS:
                    for n in range(TRIALS):
                        jobs[(op, gate, d, n)] = ex.submit(trial, op, d, gate, n)
    say("   op             gate        " + " ".join(f"{d:>6}ms" for d in DELAYS) + "   candidates")
    for op in ops:
        for gate in ("as-written", "amended"):
            cells, cands = [], 0
            for d in DELAYS:
                lost = 0
                for n in range(TRIALS):
                    lo, c, _ = jobs[(op, gate, d, n)].result()
                    lost += lo
                    cands += c
                cells.append(lost)
            say(f"   {op:14s} {gate:10s} " + " ".join(f"{c:>8}" for c in cells) + f"   {cands}")
            if gate == "amended" and sum(cells):
                FAIL.append(f"{op} amended lost {sum(cells)}")
    # cost of the open-descriptor check
    root = scratch("heldfd-cost")
    p = root / "f"
    p.write_bytes(b"x")
    n = 200
    t = time.perf_counter()
    for _ in range(n):
        custody.open_by_anyone(str(p))
    per = (time.perf_counter() - t) / n * 1000
    nproc = len(subprocess.run(["ps", "-A", "-o", "pid="], capture_output=True, text=True).stdout.split())
    t = time.perf_counter()
    for _ in range(20):
        s, denied = custody.open_inodes()
    one = (time.perf_counter() - t) / 20 * 1000
    say(f"== open-descriptor check: proc_listpidspath {per:.1f} ms per custody file; one open_inodes() pass "
        f"{one:.1f} ms per sweep for any number of files ({len(s)} open vnodes; {nproc} processes, "
        f"{denied} not inspectable by this user) ==")
    drop(root)
    say(f"== test_heldfd: {'PASS' if not FAIL else 'FAIL ' + str(FAIL)}  ({time.time() - t0:.0f} s) ==")
    (common.HERE / "raw_heldfd.txt").write_text("\n".join(common.OUT) + "\n")


if __name__ == "__main__":
    main()
