"""fsync litmus tests: what an fsync of a file and of its directory guarantee for rename-based writes.

Each test runs on a fresh file system through the block recorder. Setup is made durable with sync(1),
then mark "start", the operation, the durability step, mark "ack". The check runs on every crash state
cut at or after "ack" (with every allowed subset of unflushed writes dropped): a property is GUARANTEED
on a file system only if it holds in all of them. Before "ack" only the no-torn-file check applies.

Usage (workload): litmus.py <test> <mnt>
"""
import ctypes
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crashlib import mark  # noqa: E402

libc = ctypes.CDLL(None, use_errno=True)
RENAME_NOREPLACE, RENAME_EXCHANGE = 1, 2
OLD = b"old version " * 700                      # 8.4 KB, several blocks
NEW = b"NEW VERSION " * 900                      # 10.8 KB
J = b"journal commit " * 100


def renameat2(a, b, flags):
    if libc.renameat2(-100, os.fsencode(a), -100, os.fsencode(b), flags) != 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e))


def write(p, data, fsync=True):
    fd = os.open(p, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o644)
    os.write(fd, data)
    if fsync:
        os.fsync(fd)
    os.close(fd)


def fsync_dir(d):
    fd = os.open(d, os.O_RDONLY)
    os.fsync(fd)
    os.close(fd)


def fsync_file(p):
    fd = os.open(p, os.O_RDONLY)
    os.fsync(fd)
    os.close(fd)


def syncfs(d):
    fd = os.open(d, os.O_RDONLY)
    if libc.syncfs(fd) != 0:
        raise OSError(ctypes.get_errno(), "syncfs")
    os.close(fd)


def journal(m):
    """Stand-in for the engine's journal commit: append + fsync a file in another directory."""
    fd = os.open(os.path.join(m, "eng", "j"), os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o644)
    os.write(fd, J)
    os.fsync(fd)
    os.close(fd)


TESTS = {
    # name: (description, setup, op)  -- op does the change AND its durability step
    "new-fsync-file": "write f.part, fsync(f.part), rename f.part -> f (new name). No directory fsync",
    "new-fsync-file-dir": "as above, then fsync(dir)",
    "new-nofsync-dir": "write f.part (NO fsync), rename -> f, fsync(dir)",
    "over-fsync-file": "f exists (old). write t, fsync(t), rename t over f. No directory fsync",
    "over-fsync-file-dir": "as above, then fsync(dir)",
    "over-nofsync-dir": "f exists (old). write t (NO fsync), rename over f, fsync(dir)",
    "xdir-journal": "rename v/x -> c/x (into custody), then only an fsync of an unrelated file (the journal)",
    "xdir-both-dirs": "rename v/x -> c/x, fsync(c), fsync(v)",
    "xdir-dst-dir": "rename v/x -> c/x, fsync(c) only (the destination directory)",
    "exchange-journal": "c/x.new (fsynced) RENAME_EXCHANGE v/x, then only the journal fsync",
    "exchange-both-dirs": "c/x.new (fsynced) RENAME_EXCHANGE v/x, fsync(v), fsync(c)",
    "noreplace-dir": "write t, fsync(t), renameat2(t, f, RENAME_NOREPLACE), fsync(dir)",
    "link-dir": "write t, fsync(t), link(t, f), unlink(t), fsync(dir)",
    "new-fsync-file-syncfs": "write f.part, fsync(f.part), rename -> f, syncfs()",
    "xdir-syncfs": "rename v/x -> c/x, syncfs()",
    "new-rename-fsyncfile": "write f.part, fsync, rename -> f, then fsync(f) again (the file, by its new name)",
    "xdir-fsync-all": "rename v/x -> c/x, fsync(c/x) (the moved file), fsync(c), fsync(v)",
    "xdir-src-first": "rename v/x -> c/x, fsync(v) then fsync(c) (source directory first)",
    "xdir-fsync-file": "rename v/x -> c/x, fsync(c/x) only (the moved file)",
}


def setup(t, m):
    for d in ("v", "c", "eng"):
        os.makedirs(os.path.join(m, d), exist_ok=True)
    write(os.path.join(m, "eng", "j"), J)
    if t.startswith(("over", "xdir", "exchange")):
        write(os.path.join(m, "v", "f" if t.startswith("over") else "x"), OLD)
    if t.startswith("exchange"):
        write(os.path.join(m, "c", "x.new"), NEW)


def op(t, m):
    v, c = os.path.join(m, "v"), os.path.join(m, "c")
    if t.startswith("new"):
        write(os.path.join(v, "f.part"), NEW, fsync=t != "new-nofsync-dir")
        os.rename(os.path.join(v, "f.part"), os.path.join(v, "f"))
        if t.endswith("dir"):
            fsync_dir(v)
        if t.endswith("syncfs"):
            syncfs(v)
        if t == "new-rename-fsyncfile":
            fsync_file(os.path.join(v, "f"))
    elif t.startswith("over"):
        write(os.path.join(v, "t"), NEW, fsync=t != "over-nofsync-dir")
        os.rename(os.path.join(v, "t"), os.path.join(v, "f"))
        if t.endswith("dir"):
            fsync_dir(v)
    elif t.startswith("xdir"):
        os.rename(os.path.join(v, "x"), os.path.join(c, "x"))
        if t == "xdir-journal":
            journal(m)
        elif t == "xdir-syncfs":
            syncfs(v)
        elif t == "xdir-src-first":
            fsync_dir(v)
            fsync_dir(c)
        elif t == "xdir-fsync-file":
            fsync_file(os.path.join(c, "x"))
        elif t == "xdir-fsync-all":
            fsync_file(os.path.join(c, "x"))
            fsync_dir(c)
            fsync_dir(v)
        elif t == "xdir-both-dirs":
            fsync_dir(c)
            fsync_dir(v)
        else:
            fsync_dir(c)
    elif t.startswith("exchange"):
        renameat2(os.path.join(c, "x.new"), os.path.join(v, "x"), RENAME_EXCHANGE)
        if t == "exchange-journal":
            journal(m)
        else:
            fsync_dir(v)
            fsync_dir(c)
    elif t == "noreplace-dir":
        write(os.path.join(v, "t"), NEW)
        renameat2(os.path.join(v, "t"), os.path.join(v, "f"), RENAME_NOREPLACE)
        fsync_dir(v)
    elif t == "link-dir":
        write(os.path.join(v, "t"), NEW)
        os.link(os.path.join(v, "t"), os.path.join(v, "f"))
        os.unlink(os.path.join(v, "t"))
        fsync_dir(v)


def rd(p):
    try:
        with open(p, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None
    except OSError as e:                         # a damaged FAT after a cut: EIO on read
        return ("ERR", e.errno)


def h(b):
    return None if b is None else (len(b), hashlib.sha256(b).hexdigest()[:8])


def classify(b):
    if b is None:
        return "absent"
    if isinstance(b, tuple):
        return f"EIO{b[1]}"
    if b == NEW:
        return "new"
    if b == OLD:
        return "old"
    if len(b) == 0:
        return "EMPTY"
    if set(b) == {0}:
        return "ZEROS"
    return "TORN"


def check(t, m):
    """-> (observation string, durable: bool, torn: bool)"""
    v, c = os.path.join(m, "v"), os.path.join(m, "c")
    if t.startswith(("new", "over", "noreplace", "link")):
        f = classify(rd(os.path.join(v, "f")))
        return f"f={f}", f == "new", f in ("EMPTY", "ZEROS", "TORN") or f.startswith("EIO")
    if t.startswith("xdir"):
        a, b = classify(rd(os.path.join(v, "x"))), classify(rd(os.path.join(c, "x")))
        return f"v/x={a} c/x={b}", a == "absent" and b == "old", \
            "TORN" in (a, b) or (a == b == "absent") or (a == b == "old") or "EIO" in a + b
    if t.startswith("exchange"):
        a, b = classify(rd(os.path.join(v, "x"))), classify(rd(os.path.join(c, "x.new")))
        return f"v/x={a} c/x.new={b}", a == "new" and b == "old", \
            "TORN" in (a, b) or a == "absent" or a == b
    raise ValueError(t)


if __name__ == "__main__":
    t, m = sys.argv[1], sys.argv[-1]
    setup(t, m)
    os.sync()
    mark("start")
    op(t, m)
    mark("ack")
