#!/usr/bin/env python3
"""The review3 held-descriptor grid, rerun on r8 custody, plus a mapping-only writer.

A separate writer process opens the note (a descriptor, or a writable shared mapping whose
descriptor it closed), the engine mutates it (replace with exchange, replace without exchange,
remove, a files->table relocation through kernel_r8; mmap-remove = remove with the mapping writer),
and the writer writes D ms after the engine returned. Retention / keep age 0.5 s (scaled down).
Gates:
  v07-amended  the 0.7 sweep: unchanged for the retention AND bytes equal AND no DESCRIPTOR open
  r8-sweep     r8 default: the sweep watches custody and never releases (retention by default)
  r8-cleanup   r8 sweep + the explicit, approved cleanup command run every 200 ms (keep 0.5 s;
               holder evidence = descriptors AND mappings)
Cell = writes lost / trials.

    python3 -B test_heldfd.py        (PK_QUICK=1: 3 trials per cell instead of 6)
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import common
from common import say, drop, find_marker
import custody8
import kernel_r8

V07C, V07K = common.v07()
QUICK = bool(os.environ.get("PK_QUICK"))
TRIALS = 3 if QUICK else 6
RET = 0.5
DELAYS = [0, 10, 50, 250, 600, 1000, 2000]
HOLD_AFTER = 300
OPS = ["replace-exch", "replace-noexch", "remove", "relocation", "mmap-remove"]
GATES = ["v07-amended", "r8-sweep", "r8-cleanup"]
FAIL = []


def writer(path, delay, marker, mmap=False):
    prog = "mmap_proc.py" if mmap else "editor_proc.py"
    p = subprocess.Popen([sys.executable, "-B", str(common.HERE / prog), str(path), str(delay), marker,
                          str(HOLD_AFTER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "READY"
    return p


def bm_vault(root, n=8):
    """The review2/review3 relocation vault (bookmarks as files)."""
    sys.path.insert(0, str(common.V07 / "v06"))
    import codec

    def wr(path, header, body=""):
        p = root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(codec.canonical(header, body), encoding="utf-8")
    wr("vault.md", {"type": "vault", "id": "pk_vault", "format": "0.5"}, "Test vault.")
    wr("types/note.md", {"type": "type", "id": "pk_t_note", "name": "note", "collection": "notes"}, "A note.")
    wr("types/bookmark.md", {"type": "type", "id": "pk_t_bm", "name": "bookmark", "collection": "bookmarks",
                             "path": "{kind}/{slug}", "kinds": ["post", "article"]}, "A saved link.")
    for i in range(n):
        kind = "post" if i % 2 else "article"
        wr(f"bookmarks/{kind}/post-{i:03d}.md",
           {"type": "bookmark", "id": f"pk_b{i:03d}", "title": f"Post {i}", "kind": kind,
            "origin": f"https://x.com/a/{i}", "tags": ["ai"]}, f"# Post {i}\n\nText {i}.\n" + "." * 120 + "\n")


def trial(op, delay, gate, n):
    root = common.scratch(f"hfd-{op}-{delay}-{gate}-{n}")
    marker = f"LATE-{op}-{delay}-{n}"
    mm = op == "mmap-remove"
    k = None
    try:
        if op == "relocation":
            bm_vault(root)
            rel = "bookmarks/post/post-001.md"
            ed = writer(root / rel, delay, marker)
            K = V07K if gate == "v07-amended" else kernel_r8
            k = K.Kernel(root, retention=RET, open_check=True)
            k.transition("bookmark", "table")
            store, sweep = k.cust, k.sweep
        else:
            rel = "notes/x.md"
            common.w(root, rel, "pk_x", "body\n" + "." * 200 + "\n")
            if gate == "v07-amended":
                store = V07C.Store(root, retention=RET, open_check=True, no_exchange=(op == "replace-noexch"))
            else:
                store = custody8.Store(root, retention=RET, no_exchange=(op == "replace-noexch"))
            base = custody8.sha(root / rel)
            ed = writer(root / rel, delay, marker, mmap=mm)
            if op.startswith("replace"):
                r = store.replace(rel, b"---\nid: pk_x\n---\nengine version\n", base, "op", "x")
            else:
                r = store.remove(rel, base, "op", "x")
            assert r["outcome"] == "applied", r
            sweep = store.sweep
        ed.stdin.write("GO\n")
        ed.stdin.flush()
        t_end = time.monotonic() + delay / 1000 + RET + 1.5
        released, last_clean = 0, 0.0
        while time.monotonic() < t_end:
            released += sweep()["released"]
            if gate == "r8-cleanup" and time.monotonic() - last_clean > 0.2:
                released += len(store.cleanup(mode="explicit", approved=True)["released"])
                last_clean = time.monotonic()
            time.sleep(0.02)
        ed.wait()
        for _ in range(3):
            released += sweep()["released"]
        if gate == "r8-cleanup":                 # the writer is gone: what the cleanup command now does
            released += len(store.cleanup(mode="explicit", approved=True)["released"])
        where = find_marker(root, marker)
        return where is None, released
    finally:
        if k is not None:
            k.close()
        drop(root)


def main():
    t0 = time.time()
    say(f"== held-descriptor grid on r8: keep {RET} s, sweep every 20 ms, writer keeps its handle {HOLD_AFTER} ms "
        f"after writing; cell = lost/{TRIALS} ==")
    jobs = {}
    with ThreadPoolExecutor(8) as ex:
        for op in OPS:
            for gate in GATES:
                for d in DELAYS:
                    for n in range(TRIALS):
                        jobs[(op, gate, d, n)] = ex.submit(trial, op, d, gate, n)
    say("   op             gate         " + " ".join(f"{d:>6}ms" for d in DELAYS) + "   released")
    for op in OPS:
        for gate in GATES:
            cells, rel = [], 0
            for d in DELAYS:
                lost = 0
                for n in range(TRIALS):
                    lo, r = jobs[(op, gate, d, n)].result()
                    lost += lo
                    rel += r
                cells.append(lost)
            say(f"   {op:14s} {gate:12s} " + " ".join(f"{c:>8}" for c in cells) + f"   {rel}")
            if gate != "v07-amended" and sum(cells):
                FAIL.append(f"{op} {gate} lost {sum(cells)}")
    # cost of the holder evidence
    root = common.scratch("hfd-cost")
    p = root / "f"
    p.write_bytes(b"x")
    st = os.stat(p)
    ts = []
    for _ in range(10):
        r = custody8.holders({custody8.dev_ino(st)})
        ts.append(r["ms"])
    tf = []
    for _ in range(10):
        tf.append(custody8.holders({custody8.dev_ino(st)}, maps=False)["ms"])
    t = time.perf_counter()
    for _ in range(10):
        custody8.holders_by_path(str(p))
    per = (time.perf_counter() - t) / 10 * 1000
    say(f"== holder evidence: one pass, descriptors + mappings {sorted(ts)[5]:.0f} ms (median of 10); descriptors only "
        f"{sorted(tf)[5]:.0f} ms; proc_listpidspath {per:.0f} ms PER FILE; {r['pids']} processes, {r['denied']} not "
        f"inspectable -> complete={r['complete']} ==")
    drop(root)
    say(f"== test_heldfd: {'PASS' if not FAIL else 'FAIL ' + str(FAIL)}  ({time.time() - t0:.0f} s) ==")
    common.dump("heldfd")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
