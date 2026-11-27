"""Record a workload's block writes through nbdlog.py, then rebuild the device at chosen crash states.

Crash model (what a power cut can leave on a device with a volatile write cache):
  - every write that completed before the last completed FLUSH is on the medium;
  - a write with FUA is on the medium once it completed;
  - of the other writes completed since that flush, ANY SUBSET may be on the medium;
  - nothing issued after the cut is on the medium.
State kinds generated per recording, for cuts after the "start" mark:
  flush   cut right after every FLUSH (and after every FUA write): the durable image at that instant
  prefix  cut after every write, all earlier writes kept (in-order loss: what dm-log-writes replay does)
  subset  cut at a random write, a random subset of the writes since the last flush dropped (reordering)
Writes are whole requests: torn sectors inside one request are NOT modelled.
"""
import json
import os
import random
import shutil
import socket
import struct
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SIZES = {"ext4": "64M", "xfs": "300M", "btrfs": "256M", "vfat": "64M", "exfat": "64M"}
MKFS = {"ext4": ["mkfs.ext4", "-q", "-F"], "xfs": ["mkfs.xfs", "-q", "-f"], "btrfs": ["mkfs.btrfs", "-q", "-f"],
        "vfat": ["mkfs.vfat", "-F", "32"], "exfat": ["mkfs.exfat"]}
MOUNT_OPTS = {"ext4": [], "xfs": ["-o", "nouuid"], "btrfs": [], "vfat": [], "exfat": []}


def sh(*a, check=True, **kw):
    return subprocess.run([str(x) for x in a], check=check, capture_output=True, text=True, **kw)


def mark(name):
    """Called by workloads: put a mark into the block log at this instant (after everything completed)."""
    p = os.environ.get("PK_MARK_SOCK")
    if not p:
        return
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(p)
    f = s.makefile("rwb", buffering=0)
    f.write(name.encode() + b"\n")
    assert f.readline().strip() == b"ok"
    s.close()


def mkfs(fs, img):
    if os.path.exists(img):
        os.unlink(img)
    sh("truncate", "-s", SIZES[fs], img)
    sh(*MKFS[fs], img)


def reflink(src, dst):
    sh("cp", "--reflink=always", src, dst)


def record(fs, work, workload, env=None, nbd="/dev/nbd0", port=10809, timeout=600):
    """mkfs -> base.img; serve a copy over NBD with logging; mount; run `workload` (argv) with the mount
    point as its last argument; mark 'end'; unmount; disconnect. Returns the record dir summary."""
    os.makedirs(work, exist_ok=True)
    base, live, logp, sock = (os.path.join(work, n) for n in ("base.img", "live.img", "blocks.log", "mark.sock"))
    mkfs(fs, base)
    reflink(base, live)
    if os.path.exists(logp):
        os.unlink(logp)
    srv = subprocess.Popen(["python3", "-B", os.path.join(HERE, "nbdlog.py"), live, logp, str(port), sock],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert srv.stdout.readline().strip() == "READY"
    mnt = os.path.join(work, "mnt")
    os.makedirs(mnt, exist_ok=True)
    res = {"fs": fs}
    try:
        sh("nbd-client", "127.0.0.1", str(port), nbd, "-N", "pk", "-b", "512", "-t", "600")
        if fs == "btrfs":
            sh("btrfs", "device", "scan", "--forget", check=False)
        sh("mount", *MOUNT_OPTS[fs], nbd, mnt)
        e = dict(os.environ, PK_MARK_SOCK=sock, **(env or {}))
        os.environ["PK_MARK_SOCK"] = sock
        mark("mounted")
        t0 = time.time()
        r = subprocess.run(list(workload) + [mnt], env=e, capture_output=True, text=True, timeout=timeout)
        res.update(rc=r.returncode, out=r.stdout[-3000:], err=r.stderr[-3000:], secs=round(time.time() - t0, 2))
        mark("end")
    finally:
        os.environ.pop("PK_MARK_SOCK", None)
        sh("umount", mnt, check=False)
        sh("nbd-client", "-d", nbd, check=False)
        if fs == "btrfs":
            sh("btrfs", "device", "scan", "--forget", check=False)
        srv.terminate()
        srv.wait()
    return res


def parse(logp):
    out = []
    with open(logp, "rb") as f:
        while True:
            k = f.read(1)
            if not k:
                break
            if k == b"W":
                fua, off, ln = struct.unpack("<BQI", f.read(13))
                out.append(("W", fua, off, f.read(ln)))
            elif k == b"F":
                out.append(("F",))
            elif k == b"M":
                (ln,) = struct.unpack("<I", f.read(4))
                out.append(("M", f.read(ln).decode()))
            else:
                raise ValueError(k)
    return out


def marks_of(entries):
    return {e[1]: i for i, e in enumerate(entries) if e[0] == "M"}


def states(entries, n_subset=60, max_prefix=400, seed=1, start="start", stop="end"):
    """Crash states as (kind, cut, dropped-set). cut = number of log entries considered issued."""
    m = marks_of(entries)
    lo, hi = m[start], m[stop]
    rng = random.Random(seed)
    out, seen = [], set()

    def add(kind, cut, drop=frozenset()):
        key = (cut, drop)
        if key not in seen:
            seen.add(key)
            out.append((kind, cut, drop))
    writes = [i for i in range(lo, hi) if entries[i][0] == "W"]
    for i in range(lo, hi + 1):
        if entries[i - 1][0] == "F" or (entries[i - 1][0] == "W" and entries[i - 1][1]):
            add("flush", i)
    pre = [i + 1 for i in writes]
    if len(pre) > max_prefix:
        step = len(pre) / max_prefix
        pre = sorted({pre[int(k * step)] for k in range(max_prefix)})
    for c in pre:
        add("prefix", c)
    add("prefix", hi)                                     # everything, at the end mark
    for _ in range(n_subset * 4):
        if sum(1 for k in out if k[0] == "subset") >= n_subset or not writes:
            break
        c = rng.choice(writes) + 1
        last_f = max([i for i in range(c) if entries[i][0] == "F"] or [0])
        cand = [i for i in range(last_f, c) if entries[i][0] == "W" and not entries[i][1]]
        if len(cand) < 1:
            continue
        drop = frozenset(i for i in cand if rng.random() < 0.5)
        if drop:
            add("subset", c, drop)
    return out


def materialize(base, entries, cut, drop, img):
    reflink(base, img)
    fd = os.open(img, os.O_RDWR)
    try:
        for i in range(cut):
            e = entries[i]
            if e[0] == "W" and i not in drop:
                os.pwrite(fd, e[3], e[2])
    finally:
        os.close(fd)


def acked(entries, cut):
    """Marks at or before the cut (a mark is placed after everything it acknowledges completed)."""
    return {e[1] for e in entries[:cut] if e[0] == "M"}


class Replay:
    """Mount a materialized crash image (journal / log recovery happens at mount), yield the mount point."""

    def __init__(self, fs, img, mnt):
        self.fs, self.img, self.mnt = fs, img, mnt

    def __enter__(self):
        os.makedirs(self.mnt, exist_ok=True)
        if self.fs == "btrfs":
            sh("btrfs", "device", "scan", "--forget", check=False)
        r = sh("mount", "-o", "loop", *(["-o", "nouuid"] if self.fs == "xfs" else []), self.img, self.mnt,
               check=False)
        self.mount_err = None if r.returncode == 0 else (r.stderr.strip() or f"rc={r.returncode}")
        return self

    def __exit__(self, *a):
        if self.mount_err is None:
            for _ in range(20):
                if sh("umount", self.mnt, check=False).returncode == 0:
                    break
                time.sleep(0.2)
        if self.fs == "btrfs":
            sh("btrfs", "device", "scan", "--forget", check=False)


FSCK = {"ext4": ["e2fsck", "-fn"], "xfs": ["xfs_repair", "-n"], "btrfs": ["btrfs", "check", "--readonly"],
        "vfat": ["fsck.vfat", "-n"], "exfat": ["fsck.exfat", "-n"]}


def fsck(fs, img):
    r = sh(*FSCK[fs], img, check=False)
    return r.returncode == 0, (r.stdout + r.stderr)[-400:]


def save_json(p, obj):
    with open(p, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True, default=str)


def rmtree(p):
    if os.path.exists(p):
        shutil.rmtree(p)
