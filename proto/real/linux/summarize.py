#!/usr/bin/env python3 -B
"""Print the measured tables from raw/*.json (run on the Mac: python3 -B summarize.py > raw/tables.txt)."""
import glob
import json
import os

RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw")
FSS = ["ext4", "xfs", "btrfs", "tmpfs", "vfat", "exfat"]


def caps():
    d = json.load(open(os.path.join(RAW, "caps.json")))
    rows = [("RENAME_EXCHANGE", "exchange"), ("RENAME_NOREPLACE (free name)", "noreplace_free"),
            ("NOREPLACE onto taken -> EEXIST", "noreplace_taken_EEXIST"), ("link()", "link"), ("O_EXCL", "o_excl"),
            ("O_TMPFILE + linkat", "o_tmpfile_linkat"), ("FICLONE (reflink)", "ficlone"),
            ("ctime changes, 400 rapid writes", "ctime_changed_of_writes"), ("ctime min step (ns)", "ctime_min_step_ns"),
            ("ctime changes after 2.1 s", "ctime_after_2.1s"), ("ino same after write/rename/dir move",
                                                                 None), ("ino same after remount", "ino_same_after_remount"),
            ("re-created file: same ino /20", "recreated_same_ino_of_20"),
            ("  same ino+generation /20", "recreated_same_ino_and_generation_of_20"),
            ("  same ino+btime /20", "recreated_same_ino_and_btime_of_20"),
            ("statx btime", "statx_btime"), ("/proc maps dev:ino == stat()", "maps_dev_ino_match_stat")]
    print("%-38s" % "probe" + "".join("%-14s" % f for f in FSS))
    for label, k in rows:
        cells = []
        for f in FSS:
            v = d[f]
            if k is None:
                x = all(v[q] for q in ("ino_same_after_write", "ino_same_after_rename", "ino_same_after_dir_move"))
            elif k == "ino_same_after_remount":
                x = "n/a" if k not in v else ("yes" if all(v[k].values()) else "NO")
            else:
                x = v.get(k)
            if x is True:
                x = "yes"
            elif x is False:
                x = "NO"
            cells.append(str(x).replace("no (", "no(")[:13])
        print("%-38s" % label + "".join("%-14s" % c for c in cells))


def litmus():
    d = json.load(open(os.path.join(RAW, "litmus.json")))
    fss = ["ext4", "xfs", "btrfs", "vfat", "exfat"]
    tests = []
    for k in d:
        t = k.split("/")[1]
        if t not in tests:
            tests.append(t)
    print("%-24s" % "litmus (durable at ack?)" + "".join("%-8s" % f for f in fss) + "  what")
    for t in tests:
        cells, desc = [], ""
        for f in fss:
            v = d.get(f"{f}/{t}", {})
            if "error" in v or not v:
                cells.append("n/a")
                continue
            desc = v["desc"]
            bad_before = any(("absent c/x=absent" in o) or ("v/x=old c/x=old" in o) or
                             any(z in o for z in ("EMPTY", "ZEROS", "TORN", "EIO")) for o in v["before_ack"])
            cells.append(("YES" if v["guaranteed"] else "no") + ("!" if v["torn_after_ack"] else "") +
                         ("~" if bad_before else ""))
        print("%-24s" % t + "".join("%-8s" % c for c in cells) + "  " + desc)
    print("  YES = holds in every crash state at the ack; ! = a torn/empty/zero/EIO file or the record at both")
    print("  or neither path after the ack; ~ = such a state exists before the ack (inside the operation)")
    print()
    print("flushes per durability step (FLUSH / FUA writes between start and ack):")
    for t in ("new-fsync-file-dir", "xdir-both-dirs", "exchange-both-dirs", "xdir-journal"):
        print("  %-22s" % t + "  ".join(f"{f}:{d[f'{f}/{t}']['flushes']}/{d[f'{f}/{t}']['fua']}"
                                        for f in fss if "error" not in d.get(f"{f}/{t}", {"error": 1})))


def kill():
    print("%-8s %-22s %7s %9s" % ("fs", "matrix", "points", "failures"))
    for f in FSS:
        p = os.path.join(RAW, f"kill-{f}.json")
        if not os.path.exists(p):
            continue
        d = json.load(open(p))
        for k, v in d.items():
            if isinstance(v, dict) and "points" in v:
                print("%-8s %-22s %7d %9d" % (f, k, v["points"], v["failures"]) +
                      (f"   detected={v['detected']}" if "detected" in v else ""))


def power():
    files = sorted(glob.glob(os.path.join(RAW, "power", "*.json")))
    print("%-8s %-24s %6s %5s %4s | %5s %6s %6s | %5s %5s  %s" % ("fs", "scenario/variant", "writes", "flush", "fua",
                                                                  "flush", "prefix", "subset", "fail", "fsck",
                                                                  "failure kinds"))
    order = {f: i for i, f in enumerate(FSS)}
    rows = []
    for p in files:
        d = json.load(open(p))
        if "workload_error" in d:
            rows.append((d["tag"], "WORKLOAD FAILED: " + d["workload_error"].strip().splitlines()[-1][:90]))
            continue
        rows.append((d["tag"], d))
    rows.sort(key=lambda r: (order.get(r[0].split("-")[0], 9), r[0]))
    for tag, d in rows:
        fs, rest = tag.split("-", 1)
        if isinstance(d, str):
            print("%-8s %-24s %s" % (fs, rest, d))
            continue
        s, lg = d["states"], d["log"]
        kinds = "; ".join(f"{k} x{n}" for k, n in sorted(d["fail_kinds"].items(), key=lambda x: -x[1]))
        print("%-8s %-24s %6d %5d %4d | %5d %6d %6d | %5d %5d  %s" % (
            fs, rest.replace("-", "/", 1), lg["writes"], lg["flushes"], lg["fua"], s.get("flush", 0),
            s.get("prefix", 0), s.get("subset", 0), d["failures"], d["fsck_failures"], kinds[:150]))


def holders():
    d = json.load(open(os.path.join(RAW, "holders.json")))
    print("H1 reviewer's case (writable shared mapping, descriptor closed, explicit approved cleanup), lost/5:")
    print("   %-8s %-9s %-12s %-9s" % ("fs", "fd-only", "maps dev+ino", "maps ino"))
    for f, v in d["H1"].items():
        print("   %-8s %-9s %-12s %-9s" % (f, v["fd-only"]["lost"], v["maps-devino"]["lost"], v["maps-ino"]["lost"]))
    print("H2 census as user pkuser / as root (median of 7 scans):")
    for k, v in d["H2"].items():
        u, r = v["user"], v["root"]
        print(f"   {k:9s} sleepers(user+root): pids={u['fd+maps']['pids']} user: denied={u['fd+maps']['denied']} "
              f"fd+maps={u['fd+maps']['median_ms']} ms fd-only={u['fd-only']['median_ms']} ms "
              f"found={len(u['fd+maps']['found'])} | root: denied={r['fd+maps']['denied']} "
              f"fd+maps={r['fd+maps']['median_ms']} ms found={len(r['fd+maps']['found'])}")
    print("H3 invisible holders (a non-dumpable same-user process holds the target by fd AND writable mapping):")
    for k, v in d["H3"].items():
        print(f"   {k:20s} pids={v['pids']} denied={v['denied']} complete={v['complete']} found={len(v['found'])}")


if __name__ == "__main__":
    for title, f in (("CAPABILITIES", caps), ("FSYNC LITMUS", litmus), ("KILL MATRICES", kill),
                     ("HOLDERS", holders), ("POWER LOSS", power)):
        print("=" * 30, title)
        try:
            f()
        except FileNotFoundError as e:
            print("missing", e)
        print()
