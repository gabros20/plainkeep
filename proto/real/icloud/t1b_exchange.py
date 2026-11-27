"""1b. Exchange in depth: repeated in-vault swaps and the r8 custody pattern where the held file lives
OUTSIDE the vault (device state outside an iCloud folder, PKF 3.2) on the same APFS volume.

For every trial: watch upload state at 50 ms for 10 s after the swap, then evict the vault file
(retrying until the provider allows it) and read it back from the server copy.
"""
import json
import os
import sys
import time

import common as c

D = c.TEST / "t1b"
os.makedirs(D, exist_ok=True)
OUTSIDE = "/tmp/pk-real-icloud-custody"
os.makedirs(OUTSIDE, exist_ok=True)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 4


def watch(p, secs=10.0):
    seen, t0 = [], time.monotonic()
    while time.monotonic() - t0 < secs:
        u = c.ubiq(p)
        key = (u["uploaded"], u["uploading"])
        if not seen or seen[-1][1] != key:
            seen.append((round(time.monotonic() - t0, 2), key))
        time.sleep(0.05)
    return seen


def evict_readback(p, timeout=90):
    t0 = time.monotonic()
    tries, last = 0, None
    while time.monotonic() - t0 < timeout:
        tries += 1
        ok, err = c.evict(p)
        if ok:
            time.sleep(1)
            dl = c.st(p)["dataless"]
            data = open(p, "rb").read()
            return {"evicted_after_s": round(time.monotonic() - t0, 1), "tries": tries, "dataless_seen": dl,
                    "data": data.decode()}
        last = err
        time.sleep(2)
    return {"evicted_after_s": None, "tries": tries, "last_err": last}


trials = []
for i in range(N):
    # (a) in-vault exchange of two uploaded files
    a, b = D / f"x{i}-a.md", D / f"x{i}-b.md"
    c.write(a, f"A{i}\n".encode())
    c.write(b, f"B{i}\n".encode())
    c.wait_uploaded(a, 90); c.wait_uploaded(b, 90)
    time.sleep(2)
    c.renamex(a, b, c.RENAME_SWAP)
    w = watch(a)
    ra, rb = evict_readback(a), evict_readback(b)
    t_in = {"kind": "in-vault", "watch_a": w, "read_a": ra, "read_b": rb,
            "correct": ra.get("data") == f"B{i}\n" and rb.get("data") == f"A{i}\n"}

    # (b) r8 replace: new bytes held OUTSIDE the vault, swapped into place, old bytes now held outside
    v = D / f"r{i}.md"
    c.write(v, f"old{i}\n".encode())
    c.wait_uploaded(v, 90)
    time.sleep(2)
    held = os.path.join(OUTSIDE, f"r{i}.held")
    with open(held, "wb") as f:
        f.write(f"new{i}\n".encode()); f.flush(); os.fsync(f.fileno())
    ino_before = c.st(v)["ino"]
    err = None
    try:
        c.renamex(held, v, c.RENAME_SWAP)
    except OSError as e:
        err = f"{e.errno} {e.strerror}"
    w2 = watch(v) if err is None else []
    rv = evict_readback(v) if err is None else None
    t_out = {"kind": "outside-custody", "swap_err": err, "ino_before": ino_before,
             "ino_after": c.st(v)["ino"], "held_now": open(held, "rb").read().decode() if os.path.exists(held) else None,
             "held_flags": hex(os.lstat(held).st_flags) if os.path.exists(held) else None,
             "watch": w2, "read": rv, "correct": bool(rv and rv.get("data") == f"new{i}\n")}
    trials.append({"in": t_in, "out": t_out})
    print(i, t_in["correct"], t_out["correct"], t_out["swap_err"], flush=True)

R = {"trials": trials,
     "in_vault_correct": sum(t["in"]["correct"] for t in trials),
     "outside_correct": sum(t["out"]["correct"] for t in trials), "n": N,
     "brctl": c.brctl_status_test()}
print(c.dump("t1b_exchange", R))
print(json.dumps(R, indent=1, default=str)[:6000])
