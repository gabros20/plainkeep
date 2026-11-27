"""3b. Materialisation cost and what eviction / materialisation do to the r8 inventory signature
(size, mtime_ns, ctime_ns, inode). Reads run in child processes with NO policy call ("inherit"),
which is what an ordinary tool does, and with policy OFF (what a scanner should do).
"""
import json
import os
import subprocess
import sys
import time

import common as c

D = c.TEST / "t3"
HERE = os.path.dirname(os.path.abspath(__file__))


def child(policy, op, p):
    r = subprocess.run([sys.executable, "-B", os.path.join(HERE, "t3_dataless.py"), "child", policy, op, str(p)],
                       capture_output=True, text=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def sig(p):
    s = c.st(p)
    return (s["size"], s["mtime_ns"], s["ctime_ns"], s["ino"])


rows = []
for rnd in range(5):
    for name in ("small.md", "big.bin"):
        p = D / name
        c.wait_uploaded(p, 120)
        s0 = sig(p)
        ok = c.evict(p)
        t0 = time.monotonic()
        while not c.st(p)["dataless"] and time.monotonic() - t0 < 20:
            time.sleep(0.05)
        s1 = sig(p)
        off = child("off", "read", p)
        r = child("inherit", "read", p)
        s2 = sig(p)
        rows.append({"round": rnd, "file": name, "evict_ok": ok[0], "read_off": off.get("error"),
                     "materialise_ms": r.get("ms"), "nbytes": r.get("nbytes"),
                     "evict_changes": [k for k, a, b in zip(("size", "mtime", "ctime", "ino"), s0, s1) if a != b],
                     "materialise_changes": [k for k, a, b in zip(("size", "mtime", "ctime", "ino"), s1, s2) if a != b]})
        print(rows[-1], flush=True)
        time.sleep(1)
print(c.dump("t3b_materialise", rows))
