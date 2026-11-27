#!/usr/bin/env python3
"""The custody protocol on APFS, HFS+, FAT32 and exFAT disk images (hdiutil, under /tmp).

Per file system:
  caps        exchange (RENAME_SWAP), no-replace rename onto a free name (RENAME_EXCL), link()
  create      two threads creating the same 300 names: double winners, damaged files
  fallback    FAT/exFAT only (no RENAME_EXCL, no link): an engine create racing an editor that saves
              the same new name by temp+rename; three fallbacks compared
  missing     2,000 replaces of one note while a reader polls the path: how often it is missing
  late        a held-descriptor write of the SAME size with mtime restored, into custody: is it still
              imported (signature misses it on FAT/exFAT; the release hash must catch it)
  plan kill   the kill matrix of test_plan_kill.py on the image

    python3 -B test_fs.py         (PK_QUICK=1 for fewer iterations)
"""
import os
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

import common
from common import say, scratch, drop
import custody
import test_plan_kill

sys.setswitchinterval(1e-5)
QUICK = bool(os.environ.get("PK_QUICK"))
N_MISS = 500 if QUICK else 2000
N_RACE = 150 if QUICK else 500
BASE = None
FAIL = []
IMAGES = [("APFS", "APFS"), ("HFS+", "HFS+"), ("FAT32", "MS-DOS FAT32"), ("exFAT", "ExFAT")]


def attach(label, fs):
    dmg = BASE / f"{label}.dmg"
    mnt = BASE / f"mnt-{label}"
    mnt.mkdir()
    subprocess.run(["hdiutil", "create", "-size", "64m", "-fs", fs, "-volname", "PKT", "-o", str(dmg)], check=True,
                   capture_output=True, timeout=120)
    subprocess.run(["hdiutil", "attach", "-nobrowse", "-mountpoint", str(mnt), str(dmg)], check=True,
                   capture_output=True, timeout=120)
    return mnt


def detach(mnt):
    r = subprocess.run(["hdiutil", "detach", str(mnt)], capture_output=True, text=True)
    if r.returncode:
        r = subprocess.run(["hdiutil", "detach", "-force", str(mnt)], capture_output=True, text=True)
    return r.returncode == 0


def fresh(d):
    d = Path(d)
    if d.exists():
        common.drop(d)
    d.mkdir(parents=True)
    return d


def create_race(root):
    """Two threads create the same names through the store."""
    root = fresh(root)
    s1, s2 = custody.Store(root, sync=False), custody.Store(root, sync=False)
    names = [f"notes/c{i}.md" for i in range(300)]
    res = {1: [], 2: []}

    def go(k, st):
        for n in names:
            res[k].append(st.create(n, f"writer {k} {n}\n".encode() * 20, f"w{k}", n.replace("/", "_"))["outcome"])
    t = [threading.Thread(target=go, args=(k, s)) for k, s in ((1, s1), (2, s2))]
    [x.start() for x in t]
    [x.join() for x in t]
    both = sum(1 for a, b in zip(res[1], res[2]) if a == b == "applied")
    damaged = 0
    for n in names:
        data = (root / n).read_bytes()
        if data not in (f"writer 1 {n}\n".encode() * 20, f"writer 2 {n}\n".encode() * 20):
            damaged += 1
    return both, damaged


def fallback_race(root, mode):
    """Engine creates a new note; an editor saves the same new name (temp + rename) at a random
    moment. editor_lost = the editor's saved bytes destroyed by the engine; engine_silent = the engine
    reported 'applied' but its bytes are nowhere; empty = a reader saw an empty file."""
    root = fresh(root)
    st = custody.Store(root, sync=False, fallback=mode if mode != "native" else "excl-write")
    (root / "notes").mkdir(exist_ok=True)
    durs = []
    for i in range(30):
        t = time.perf_counter()
        st.create(f"notes/warm{i}.md", b"x" * 4096, "warm", str(i))
        durs.append(time.perf_counter() - t)
    span = sorted(durs)[len(durs) // 2] * 1.2
    out = dict(editor_lost=0, engine_silent=0, contested=0, empty=0, partial=0)
    stop = threading.Event()
    cur = {"p": None}

    def reader():
        while not stop.is_set():
            q = cur["p"]
            if q:
                try:
                    z = os.stat(q).st_size
                    if z == 0:
                        out["empty"] += 1
                    elif z < 1800:                # smallest complete file is 1,800 bytes
                        out["partial"] += 1
                except FileNotFoundError:
                    pass
    rt = threading.Thread(target=reader, daemon=True)
    rt.start()
    for i in range(N_RACE):
        rel = f"notes/n{i}.md"
        p = root / rel
        cur["p"] = str(p)
        etmp = root / "notes" / f".ed{i}.tmp"
        edata = f"EDITOR {i}\n".encode() * 200
        etmp.write_bytes(edata)
        engine = f"ENGINE {i}\n".encode() * 200
        delay = random.uniform(0, span)
        bar = threading.Barrier(2)

        def ed():
            bar.wait()
            common.spin(time.perf_counter() + delay)
            os.rename(etmp, p)
        th = threading.Thread(target=ed)
        th.start()
        bar.wait()
        r = st.create(rel, engine, "c", str(i))
        th.join()
        final = p.read_bytes()
        if r["outcome"] != "applied":
            out["contested"] += 1
        # the editor renamed last if its bytes are at the path; otherwise the engine destroyed them
        if final != edata and not etmp.exists():          # the editor saved, and its bytes are not at the path
            out["editor_lost"] += 1
        if r["outcome"] == "applied" and final != engine:
            out["engine_silent"] += 1                   # the editor saved over it afterwards, or we lost it
    stop.set()
    rt.join()
    return out


def missing_count(root, no_exchange=False):
    root = fresh(root)
    st = custody.Store(root, sync=False, no_exchange=no_exchange, retention=0, open_check=False)
    rel = "notes/x.md"
    (root / "notes").mkdir()
    (root / rel).write_bytes(b"---\nid: pk_x\n---\nv0\n")
    stop = threading.Event()
    seen = {"missing": 0, "polls": 0, "empty": 0}
    p = str(root / rel)

    def reader():
        while not stop.is_set():
            seen["polls"] += 1
            try:
                if os.stat(p).st_size == 0:
                    seen["empty"] += 1
            except FileNotFoundError:
                seen["missing"] += 1
    th = threading.Thread(target=reader, daemon=True)
    th.start()
    t = time.perf_counter()
    applied = 0
    for i in range(N_MISS):
        base = custody.sha(p)
        r = st.replace(rel, f"---\nid: pk_x\n---\nv{i + 1}\n".encode(), base, "m", str(i))
        applied += r["outcome"] == "applied"
        if i % 200 == 199:
            st.sweep()
    dt = time.perf_counter() - t
    stop.set()
    th.join()
    return seen, applied, dt / N_MISS * 1e6


def late_same_size(root, no_exchange=False, n=10):
    """Write into custody through a held descriptor: same size, mtime restored. Imported?"""
    root = fresh(root)
    t = {"now": 0.0}
    st = custody.Store(root, sync=False, retention=5, open_check=False, clock=lambda: t["now"],
                       no_exchange=no_exchange)
    (root / "notes").mkdir()
    imported = sig_missed = 0
    for i in range(n):
        rel = f"notes/l{i}.md"
        p = root / rel
        p.write_bytes(b"---\nid: pk_l\n---\nAAAA\n")
        fd = os.open(p, os.O_RDWR)
        r = st.replace(rel, b"---\nid: pk_l\n---\nengine\n", custody.sha(p), "late", str(i))
        assert r["outcome"] == "applied", r
        held = st.held("late", str(i))
        before = os.stat(held)
        os.pwrite(fd, b"BBBB", len(b"---\nid: pk_l\n---\n"))           # same size
        os.close(fd)
        os.utime(held, ns=(before.st_atime_ns, before.st_mtime_ns))    # mtime restored
        after = os.stat(held)
        if custody.sig(after) == custody.sig(before):
            sig_missed += 1
        for step in range(4):                                           # sweeps across the retention
            t["now"] += 2.5
            st.sweep()
        m = st.load_meta("late", str(i))
        if m and m["state"] == "candidate":
            imported += 1
    return imported, sig_missed, n


def held_move(root, n=10):
    """A descriptor held on a note while the engine moves it, written after the move. Where the move is a
    rename the bytes follow the inode to the new path; where it is a copy (FAT/exFAT) the source is in
    custody and the write must come back as a candidate."""
    root = fresh(root)
    t = {"now": 0.0}
    st = custody.Store(root, sync=False, retention=5, open_check=False, clock=lambda: t["now"])
    (root / "notes").mkdir()
    at_dst = cand = lost = 0
    for i in range(n):
        src, dst = f"notes/m{i}.md", f"notes/moved{i}.md"
        (root / src).write_bytes(b"---\nid: pk_m\n---\nbody\n")
        fd = os.open(root / src, os.O_RDWR)
        r = st.move(src, dst, custody.sha(root / src), "mv", str(i))
        assert r["outcome"] == "applied", r
        os.pwrite(fd, b"---\nid: pk_m\n---\nbody LATE\n", 0)
        os.close(fd)
        for _ in range(4):
            t["now"] += 2.5
            st.sweep()
        if b"LATE" in (root / dst).read_bytes():
            at_dst += 1
        elif any(m["state"] == "candidate" and b"LATE" in open(st.held(o, k), "rb").read()
                 for o, k, m in st.candidates()):
            cand += 1
        else:
            lost += 1
    return at_dst, cand, lost, n


def per_fs(label, root, sys_root=False):
    caps = custody.probe(str(root))
    say(f"-- {label}: exchange={caps['exchange']} RENAME_EXCL={caps['excl']} link={caps['link']}")
    both, damaged = create_race(root / "cr")
    say(f"   create race (2 writers x 300 names): double winners={both} damaged files={damaged}")
    if both or damaged:
        FAIL.append(f"{label} create race")
    modes = ["native"] if (caps["excl"] or caps["link"]) else ["placeholder", "check-rename", "excl-write"]
    for mode in modes:
        o = fallback_race(root / "fb", mode)
        say(f"   create={mode:12s} vs an editor saving the same new name ({N_RACE} races): editor bytes "
            f"destroyed by the engine={o['editor_lost']}  engine said applied, other bytes at path="
            f"{o['engine_silent']}  contested={o['contested']}  reads: empty={o['empty']} partial={o['partial']}")
        if mode in ("native", "excl-write") and o["editor_lost"]:
            FAIL.append(f"{label} create {mode} destroyed editor bytes")
    seen, applied, us = missing_count(root / "mi")
    say(f"   missing path: {seen['missing']} of {seen['polls']} reader polls during {N_MISS} replaces "
        f"({applied} applied, {us:.0f} us each); empty reads={seen['empty']}")
    if caps["exchange"]:
        seen, applied, us = missing_count(root / "mi", no_exchange=True)
        say(f"   missing path, exchange disabled: {seen['missing']} of {seen['polls']} polls "
            f"({applied} applied, {us:.0f} us each)")
    imp, missed, n = late_same_size(root / "late")
    say(f"   late same-size write into custody, mtime restored: signature unchanged in {missed}/{n}; "
        f"imported as candidate {imp}/{n}")
    if imp != n:
        FAIL.append(f"{label} late write not imported")
    a, c, lo, n = held_move(root / "hm")
    say(f"   descriptor held across a move, written after it: followed to the new path {a}/{n}, "
        f"imported from custody {c}/{n}, lost {lo}/{n}")
    if lo:
        FAIL.append(f"{label} held move lost")
    kb = root / "pk"
    kb.mkdir(exist_ok=True)
    nck, fails = test_plan_kill.matrix(kb, "exchange", label=f"{label} plan kill matrix")
    if fails:
        FAIL.append(f"{label} plan kill {len(fails)}")
    common.drop(kb)


def main():
    global BASE
    t0 = time.time()
    BASE = scratch("fs")
    mounted = []
    try:
        say("== R2 custody protocol per file system (disk images under /tmp) ==")
        for label, fs in IMAGES:
            try:
                mnt = attach(label, fs)
                mounted.append(mnt)
            except Exception as e:
                say(f"-- {label}: could not create or attach the image ({e}); UNTESTED")
                continue
            per_fs(label + " image", mnt)
    finally:
        left = [str(m) for m in mounted if not detach(m)]
        for f in BASE.glob("*.dmg"):
            f.unlink()
        drop(BASE)
        say(f"   images detached: {len(mounted) - len(left)}/{len(mounted)}" + (f"; STILL ATTACHED {left}" if left else ""))
    say(f"== test_fs: {'PASS' if not FAIL else 'FAIL ' + str(FAIL)}  ({time.time() - t0:.0f} s) ==")
    (common.HERE / "raw_fs.txt").write_text("\n".join(common.OUT) + "\n")


if __name__ == "__main__":
    main()
