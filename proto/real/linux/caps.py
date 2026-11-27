#!/usr/bin/env python3
"""Part 1: volume capabilities per Linux file system, measured on loop devices (tmpfs: a tmpfs mount).

Probes: renameat2 RENAME_EXCHANGE / RENAME_NOREPLACE, link(), O_EXCL, O_TMPFILE + linkat, FICLONE,
ctime (and mtime) change on every write observed by stat, timestamp granularity, inode stability
(write, rename in and across directories, remount, delete + re-create), statx btime, and whether the
device number in /proc/self/maps matches stat()'s st_dev (holder evidence matching).
Usage: caps.py [fs ...]  -> out/caps.json + a table on stdout."""
import ctypes
import errno
import fcntl
import json
import mmap
import os
import struct
import subprocess
import sys
import time

libc = ctypes.CDLL(None, use_errno=True)
AT_FDCWD, RENAME_NOREPLACE, RENAME_EXCHANGE = -100, 1, 2
O_TMPFILE = 0o20000000 | os.O_DIRECTORY
AT_EMPTY_PATH, AT_SYMLINK_FOLLOW = 0x1000, 0x400
STATX_BTIME, STATX_ALL = 0x800, 0xFFF
FICLONE = 0x40049409
FS_IOC_GETVERSION = 0x80087601
SIZES = {"ext4": "64M", "xfs": "300M", "btrfs": "256M", "vfat": "64M", "exfat": "64M"}
MKFS = {"ext4": ["mkfs.ext4", "-q", "-F"], "xfs": ["mkfs.xfs", "-q", "-f"], "btrfs": ["mkfs.btrfs", "-q", "-f"],
        "vfat": ["mkfs.vfat", "-F", "32"], "exfat": ["mkfs.exfat"]}


def sh(*a, check=True):
    return subprocess.run([str(x) for x in a], check=check, capture_output=True, text=True)


def err(f):
    try:
        r = f()
        return "yes" if r is None or r is True else str(r)
    except OSError as e:
        return f"no ({errno.errorcode.get(e.errno, e.errno)})"


def renameat2(a, b, flags):
    if libc.renameat2(AT_FDCWD, os.fsencode(a), AT_FDCWD, os.fsencode(b), flags) != 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e))


def statx(p):
    buf = ctypes.create_string_buffer(256)
    if libc.statx(AT_FDCWD, os.fsencode(p), 0, STATX_ALL, buf) != 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e))
    raw = buf.raw
    mask = struct.unpack_from("<I", raw, 0)[0]
    ino = struct.unpack_from("<Q", raw, 32)[0]
    bsec, bns = struct.unpack_from("<qI", raw, 80)
    return {"mask": mask, "btime": (bsec, bns) if mask & STATX_BTIME else None, "ino": ino}


def wfile(p, data):
    fd = os.open(p, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o644)
    os.write(fd, data)
    os.close(fd)


def probe(fs, mnt, remount):
    d = os.path.join(mnt, "probe")
    os.makedirs(d, exist_ok=True)
    os.makedirs(os.path.join(d, "sub"), exist_ok=True)
    P = lambda n: os.path.join(d, n)        # noqa: E731
    r = {}
    wfile(P("a"), b"a")
    wfile(P("b"), b"b")

    def exch():
        renameat2(P("a"), P("b"), RENAME_EXCHANGE)
        assert open(P("a"), "rb").read() == b"b"
    r["exchange"] = err(exch)

    def norep_free():
        renameat2(P("a"), P("c"), RENAME_NOREPLACE)
        assert os.path.exists(P("c")) and not os.path.exists(P("a"))
    r["noreplace_free"] = err(norep_free)

    def norep_taken():
        try:
            renameat2(P("c"), P("b"), RENAME_NOREPLACE)
        except OSError as e:
            if e.errno == errno.EEXIST:
                return True
            raise
        return "REPLACED"
    r["noreplace_taken_EEXIST"] = err(norep_taken) if os.path.exists(P("c")) else "n/a"
    r["link"] = err(lambda: os.link(P("b"), P("l")))

    def excl():
        fd = os.open(P("x"), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
        try:
            os.open(P("x"), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return True
        return "second O_EXCL succeeded"
    r["o_excl"] = err(excl)

    def tmpfile():
        fd = os.open(d, O_TMPFILE | os.O_WRONLY, 0o644)
        os.write(fd, b"tmpfile payload")
        os.fsync(fd)
        if libc.linkat(fd, b"", AT_FDCWD, os.fsencode(P("t1")), AT_EMPTY_PATH) != 0:
            e = ctypes.get_errno()
            # unprivileged path: /proc/self/fd/N with AT_SYMLINK_FOLLOW
            if libc.linkat(AT_FDCWD, f"/proc/self/fd/{fd}".encode(), AT_FDCWD, os.fsencode(P("t1")),
                           AT_SYMLINK_FOLLOW) != 0:
                os.close(fd)
                raise OSError(ctypes.get_errno() or e, "linkat")
        os.close(fd)
        assert open(P("t1"), "rb").read() == b"tmpfile payload"
    r["o_tmpfile_linkat"] = err(tmpfile)

    def ficlone():
        wfile(P("src"), b"clone me" * 1000)
        s, t = os.open(P("src"), os.O_RDONLY), os.open(P("dst"), os.O_CREAT | os.O_WRONLY, 0o644)
        try:
            fcntl.ioctl(t, FICLONE, s)
        finally:
            os.close(s)
            os.close(t)
    r["ficlone"] = err(ficlone)
    def fsync_dir():
        fd = os.open(d, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    r["fsync_dir"] = err(fsync_dir)

    # ctime / mtime on every write, as seen by a stat between writes
    p = P("w")
    wfile(p, b"0" * 64)
    fd = os.open(p, os.O_WRONLY)
    st0 = os.stat(p)
    n, cchg, mchg, deltas = 400, 0, 0, []
    prev = st0
    for i in range(n):
        os.pwrite(fd, b"1", 0)                          # same size, same position, often same byte
        st = os.stat(p)
        cchg += st.st_ctime_ns != prev.st_ctime_ns
        mchg += st.st_mtime_ns != prev.st_mtime_ns
        if st.st_ctime_ns != prev.st_ctime_ns:
            deltas.append(st.st_ctime_ns - prev.st_ctime_ns)
        prev = st
    os.close(fd)
    r["ctime_changed_of_writes"] = f"{cchg}/{n}"
    r["mtime_changed_of_writes"] = f"{mchg}/{n}"
    r["ctime_min_step_ns"] = min(deltas) if deltas else None
    sub = [os.stat(p).st_ctime_ns for _ in range(1)]
    r["ctime_ns_sample"] = sub[0] % 10**9
    # a write 1.1 s later is always visible?
    fd = os.open(p, os.O_WRONLY)
    a = os.stat(p).st_ctime_ns
    time.sleep(2.1)
    os.pwrite(fd, b"2", 0)
    os.close(fd)
    r["ctime_after_2.1s"] = "changes" if os.stat(p).st_ctime_ns != a else "SAME"
    r["mtime_ns_sample_after"] = os.stat(p).st_mtime_ns % 10**9
    # ctime on a rename
    a = os.stat(p).st_ctime_ns
    time.sleep(0.02)
    os.rename(p, P("w2"))
    r["ctime_on_rename"] = "changes" if os.stat(P("w2")).st_ctime_ns != a else "same"

    # inode stability
    wfile(P("i"), b"inode probe")
    i0 = os.stat(P("i")).st_ino
    wfile(P("i"), b"rewritten in place")
    i1 = os.stat(P("i")).st_ino
    os.rename(P("i"), P("i2"))
    i2 = os.stat(P("i2")).st_ino
    os.rename(P("i2"), os.path.join(d, "sub", "i3"))
    i3 = os.stat(os.path.join(d, "sub", "i3")).st_ino
    r["ino_same_after_write"] = i0 == i1
    r["ino_same_after_rename"] = i0 == i2
    r["ino_same_after_dir_move"] = i0 == i3
    # empty O_EXCL file: does the id change at its first write?
    fd = os.open(P("e"), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    e0 = os.fstat(fd).st_ino
    os.write(fd, b"payload")
    os.fsync(fd)
    e1 = os.fstat(fd).st_ino
    os.close(fd)
    e2 = os.stat(P("e")).st_ino
    r["empty_file_ino_stable_at_first_write"] = e0 == e1 == e2
    # delete + re-create: same id?
    same = same_gen = same_bt = 0
    gen_ok = True

    def ident(q):
        g = None
        try:
            fd = os.open(q, os.O_RDONLY)
            try:
                g = struct.unpack("l", fcntl.ioctl(fd, FS_IOC_GETVERSION, b"\0" * 8))[0]
            finally:
                os.close(fd)
        except OSError:
            pass
        try:
            bt = statx(q)["btime"]
        except OSError:
            bt = None
        return os.stat(q).st_ino, g, bt
    for k in range(20):
        wfile(P("r"), b"recreate %d" % k)
        a = ident(P("r"))
        os.unlink(P("r"))
        time.sleep(0.002)
        wfile(P("r"), b"recreate %d" % k)
        b = ident(P("r"))
        same += a[0] == b[0]
        gen_ok &= a[1] is not None
        same_gen += a[:2] == b[:2]
        same_bt += (a[0], a[2]) == (b[0], b[2])
        os.unlink(P("r"))
    r["recreated_same_ino_of_20"] = same
    r["recreated_same_ino_and_generation_of_20"] = same_gen if gen_ok else "no FS_IOC_GETVERSION"
    r["recreated_same_ino_and_btime_of_20"] = same_bt
    # statx btime
    try:
        sx = statx(P("e"))
        r["statx_btime"] = "yes" if sx["btime"] else "no (not in mask)"
        if sx["btime"]:
            b0 = sx["btime"]
            time.sleep(0.02)
            wfile(P("e"), b"more")
            r["btime_stable_after_write"] = statx(P("e"))["btime"] == b0
            os.rename(P("e"), P("e2"))
            r["btime_stable_after_rename"] = statx(P("e2"))["btime"] == b0
    except OSError as e:
        r["statx_btime"] = f"no ({e})"
    # /proc/self/maps device == stat st_dev ?
    wfile(P("m"), b"m" * 8192)
    f = open(P("m"), "r+b")
    mm = mmap.mmap(f.fileno(), 8192, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE)
    st = os.stat(P("m"))
    hit = None
    for line in open("/proc/self/maps"):
        parts = line.split()
        if len(parts) >= 6 and parts[5] == P("m"):
            mj, mn = (int(x, 16) for x in parts[3].split(":"))
            hit = {"maps_dev": f"{mj}:{mn}", "maps_ino": int(parts[4]),
                   "stat_dev": f"{os.major(st.st_dev)}:{os.minor(st.st_dev)}", "stat_ino": st.st_ino}
    mm.close()
    f.close()
    r["maps_dev_ino_match_stat"] = (hit["maps_dev"] == hit["stat_dev"] and hit["maps_ino"] == hit["stat_ino"]) \
        if hit else "mapping not listed"
    r["maps_vs_stat"] = hit
    # inode numbers across a remount
    inos = {n: os.stat(P(n)).st_ino for n in ("b", "x", "e2", "t1") if os.path.exists(P(n))}
    if remount:
        remount()
        r["ino_same_after_remount"] = {n: os.stat(P(n)).st_ino == i for n, i in inos.items()}
        try:
            sx = statx(P("e2"))
            r["btime_after_remount_present"] = bool(sx["btime"])
        except OSError:
            pass
    return r


def main():
    fss = sys.argv[1:] or ["ext4", "xfs", "btrfs", "tmpfs", "vfat", "exfat"]
    out = {}
    base = "/root/caps"
    os.makedirs(base, exist_ok=True)
    for fs in fss:
        mnt = os.path.join(base, f"mnt-{fs}")
        os.makedirs(mnt, exist_ok=True)
        if fs == "tmpfs":
            sh("mount", "-t", "tmpfs", "-o", "size=64m", "tmpfs", mnt)
            remount = None
        else:
            img = os.path.join(base, f"{fs}.img")
            if os.path.exists(img):
                os.unlink(img)
            sh("truncate", "-s", SIZES[fs], img)
            sh(*MKFS[fs], img)
            sh("mount", "-o", "loop", img, mnt)

            def remount(img=img, mnt=mnt):
                sh("umount", mnt)
                sh("mount", "-o", "loop", img, mnt)
        try:
            out[fs] = probe(fs, mnt, remount)
            out[fs]["mount"] = [ln for ln in open("/proc/mounts") if f" {mnt} " in ln][0].split()[3]
        finally:
            sh("umount", mnt, check=False)
            if fs != "tmpfs":
                os.unlink(os.path.join(base, f"{fs}.img"))
        print(fs, json.dumps(out[fs], default=str), flush=True)
    os.makedirs("/root/pk/out", exist_ok=True)
    with open("/root/pk/out/caps.json", "w") as f:
        json.dump(out, f, indent=1, default=str)


if __name__ == "__main__":
    main()
