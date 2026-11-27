#!/usr/bin/env python3
"""Part 4 driver: record each scenario through the NBD block logger, then rebuild, mount (journal / log
recovery), recover with the engine, check and fsck every chosen crash state.
Usage: run_power.py <fs> <scenario> <variant> [--prefix N] [--subset N] [--jobs N]
Writes out/power/<fs>-<scenario>-<variant>.json"""
import argparse
import collections
import json
import os
import queue
import subprocess
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crashlib as C  # noqa: E402

PORTS = {"ext4": 10810, "xfs": 10820, "btrfs": 10830, "vfat": 10840, "exfat": 10850}
NBD = {"ext4": "/dev/nbd0", "xfs": "/dev/nbd1", "btrfs": "/dev/nbd2", "vfat": "/dev/nbd3", "exfat": "/dev/nbd3"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fs")
    ap.add_argument("scenario")
    ap.add_argument("variant")
    ap.add_argument("--prefix", type=int, default=160)
    ap.add_argument("--subset", type=int, default=50)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--fsck", type=int, default=1)
    a = ap.parse_args()
    tag = f"{a.fs}-{a.scenario}-{a.variant}"
    work = f"/root/rec/power/{tag}"
    C.rmtree(work)
    t0 = time.time()
    r = C.record(a.fs, work, ["python3", "-B", os.path.join(C.HERE, "power.py"), "work", a.scenario, a.variant],
                 nbd=NBD[a.fs], port=PORTS[a.fs] + zlib.crc32((a.scenario + a.variant).encode()) % 9)
    if r["rc"]:
        print(tag, "WORKLOAD FAILED", r["err"][-1500:], flush=True)
        C.save_json(f"/root/pk/out/power/{tag}.json", {"tag": tag, "workload_error": r["err"][-3000:]})
        return
    e = C.parse(os.path.join(work, "blocks.log"))
    m = C.marks_of(e)
    lo, hi = m["start"], m["end"]
    seg = e[lo:hi]
    stats = {"writes": sum(1 for x in seg if x[0] == "W"), "flushes": sum(1 for x in seg if x[0] == "F"),
             "fua": sum(1 for x in seg if x[0] == "W" and x[1]), "bytes": sum(len(x[3]) for x in seg if x[0] == "W"),
             "marks": [x[1] for x in seg if x[0] == "M"], "workload_secs": r["secs"]}
    sts = C.states(e, n_subset=a.subset, max_prefix=a.prefix, seed=zlib.crc32(tag.encode()) % 1000)
    jobs = 1 if a.fs == "btrfs" else a.jobs
    base = os.path.join(work, "base.img")

    slots = queue.Queue()
    for k in range(jobs):
        slots.put(k)

    def one(idx_state):
        slot = slots.get()
        try:
            return _one(idx_state, slot)
        finally:
            slots.put(slot)

    def _one(idx_state, slot):
        idx, (kind, cut, drop) = idx_state
        img, mnt = os.path.join(work, f"crash{slot}.img"), os.path.join(work, f"rmnt{slot}")
        C.materialize(base, e, cut, drop, img)
        acked = sorted(C.acked(e, cut) - {"mounted", "start"})
        with C.Replay(a.fs, img, mnt) as rp:
            if rp.mount_err:
                res = {"errs": [f"MOUNT FAILED {rp.mount_err[:200]}"], "kind": "mount-fail"}
            else:
                p = subprocess.run(["python3", "-B", os.path.join(C.HERE, "power.py"), "check", a.scenario, a.variant,
                                    mnt, json.dumps(acked)], capture_output=True, text=True, timeout=600)
                try:
                    res = json.loads(p.stdout.strip().splitlines()[-1])
                except (IndexError, ValueError):
                    res = {"errs": [f"checker died rc={p.returncode} {p.stderr[-400:]}"], "kind": "crash"}
        if a.fsck and not res.get("kind") == "mount-fail":
            ok, txt = C.fsck(a.fs, img)
            if not ok:
                res.setdefault("fsck", txt[-300:])
        os.unlink(img)
        res.update(state_kind=kind, cut=cut, dropped=len(drop), acked=acked)
        return res

    if jobs == 1:
        results = [one(x) for x in enumerate(sts)]
    else:
        with ThreadPoolExecutor(jobs) as ex:
            results = list(ex.map(one, enumerate(sts)))
    by_kind = collections.Counter(x["state_kind"] for x in results)
    fails = [x for x in results if x.get("errs")]
    fsck_bad = [x for x in results if x.get("fsck")]
    outcome = collections.Counter(x.get("kind") for x in results)
    summary = {"tag": tag, "fs": a.fs, "scenario": a.scenario, "variant": a.variant, "log": stats,
               "states": dict(by_kind), "total": len(results), "outcomes": dict(outcome),
               "failures": len(fails), "fsck_failures": len(fsck_bad),
               "fail_kinds": dict(collections.Counter(err.split(":")[0][:60] for x in fails for err in x["errs"][:1])),
               "first_failures": [{k: x.get(k) for k in ("state_kind", "cut", "dropped", "acked", "errs")}
                                  for x in fails[:6]],
               "secs": round(time.time() - t0)}
    os.makedirs("/root/pk/out/power", exist_ok=True)
    C.save_json(f"/root/pk/out/power/{tag}.json", dict(summary, results=results))
    for n in ("base.img", "live.img", "blocks.log"):
        p = os.path.join(work, n)
        if os.path.exists(p):
            os.unlink(p)
    print(json.dumps({k: summary[k] for k in ("tag", "log", "states", "outcomes", "failures", "fsck_failures",
                                              "fail_kinds", "secs")}), flush=True)
    for f in summary["first_failures"][:3]:
        print("   FAIL", json.dumps(f)[:600], flush=True)


if __name__ == "__main__":
    main()
