#!/usr/bin/env python3
"""Part 3: the review4 kill matrices (SIGKILL at every checkpoint, recover twice, retry) on Linux file systems.
Runs the UNCHANGED test_mixed_kill.matrix / worker8 / plan8 / fixtures on top of lx/custody8.py (the port).
Usage: run_kill.py <fs> [--mutants]   (one fs per process; the caller runs several in parallel)"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, "/root/pk/lx")
import common  # noqa: E402  (lx/common.py, the Linux helpers)
import custody8  # noqa: E402
import test_mixed_kill as T  # noqa: E402

SIZES = {"ext4": "128M", "xfs": "300M", "btrfs": "256M", "vfat": "128M", "exfat": "128M"}
MKFS = {"ext4": ["mkfs.ext4", "-q", "-F"], "xfs": ["mkfs.xfs", "-q", "-f"], "btrfs": ["mkfs.btrfs", "-q", "-f"],
        "vfat": ["mkfs.vfat", "-F", "32"], "exfat": ["mkfs.exfat"]}


def sh(*a, check=True):
    return subprocess.run([str(x) for x in a], check=check, capture_output=True, text=True)


def main():
    fs = sys.argv[1]
    mut = "--mutants" in sys.argv
    mnt = f"/mnt/kill-{fs}"
    os.makedirs(mnt, exist_ok=True)
    img = f"/root/scratch/kill-{fs}.img"
    os.makedirs("/root/scratch", exist_ok=True)
    if fs == "tmpfs":
        sh("mount", "-t", "tmpfs", "-o", "size=128m", "tmpfs", mnt)
    else:
        if os.path.exists(img):
            os.unlink(img)
        sh("truncate", "-s", SIZES[fs], img)
        sh(*MKFS[fs], img)
        sh("mount", "-o", "loop", img, mnt)
    t0 = time.time()
    res = {"fs": fs}
    try:
        base = os.path.join(mnt, "k")
        os.makedirs(base, exist_ok=True)
        caps = custody8.probe(base)
        res["caps"] = caps
        weak = not (caps["excl"] or caps["link"])
        common.say(f"== {fs}: probe {caps} weak={weak}")
        runs = [("mixed", "exchange"), ("mixed", "noexchange"), ("files", "exchange"), ("files", "noexchange"),
                ("inbox", "exchange")]
        if not caps["exchange"]:
            runs = [r for r in runs if r[1] == "noexchange" or r[0] == "inbox"]
        for scenario, mode in runs:
            names, fails = T.matrix(base, scenario, mode, f"{fs} {mode}", weak=weak)
            res[f"{scenario}/{mode}"] = {"points": len(names), "failures": len(fails),
                                         "first": [(f[0], f[1][:2]) for f in fails[:3]]}
        if mut:
            for m in ("payload-after-journal", "outbox-outside-txn", "move-no-target-check"):
                os.environ["PK_MUTANT"] = m
                names, fails = T.matrix(base, "mixed", "exchange", f"{fs} mutant {m}", weak=weak)
                os.environ.pop("PK_MUTANT")
                res[f"mutant/{m}"] = {"points": len(names), "failures": len(fails), "detected": bool(fails)}
    finally:
        sh("umount", mnt, check=False)
        if os.path.exists(img):
            os.unlink(img)
    res["secs"] = round(time.time() - t0)
    os.makedirs("/root/pk/out", exist_ok=True)
    with open(f"/root/pk/out/kill-{fs}.json", "w") as f:
        json.dump(res, f, indent=1)
    with open(f"/root/pk/out/kill-{fs}.txt", "w") as f:
        f.write("\n".join(common.OUT) + "\n")


if __name__ == "__main__":
    main()
