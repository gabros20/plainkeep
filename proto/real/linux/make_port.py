#!/usr/bin/env python3 -B
"""Generate port/custody8.py (Linux) from proto/review4/mutation/custody8.py by exact, listed edits, and
write port/custody8.diff. Every other line of the protocol is unchanged; plan8.py, fixtures.py, worker8.py
and test_mixed_kill.py run UNCHANGED on top of it (copied into the VM by sync_in.sh).
Run on the Mac: python3 -B make_port.py"""
import difflib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "..", "review4", "mutation", "custody8.py")

EDITS = [
    # 1. renameat2 instead of renamex_np: RENAME_EXCHANGE = 2, RENAME_NOREPLACE = 1
    ('''RENAME_SWAP, RENAME_EXCL = 0x2, 0x4
_libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
_renamex = _libc.renamex_np
_renamex.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
_renamex.restype = ctypes.c_int
''', '''RENAME_SWAP, RENAME_EXCL = 0x2, 0x1          # Linux: RENAME_EXCHANGE, RENAME_NOREPLACE (renameat2)
_libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
_renameat2 = _libc.renameat2
_renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
_renameat2.restype = ctypes.c_int
AT_FDCWD = -100
DIRSYNC = os.environ.get("PK_DIRSYNC", "0") == "1"     # durability variant, see _ns()
MATCH = os.environ.get("PK_HOLDER_MATCH", "ino")       # holder matching: "devino" (r8 as written) | "ino"
'''),
    ('''def renamex(src, dst, flags):
    if _renamex(os.fsencode(src), os.fsencode(dst), flags) != 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e), dst)
''', '''def renamex(src, dst, flags):
    if _renameat2(AT_FDCWD, os.fsencode(src), AT_FDCWD, os.fsencode(dst), flags) != 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e), dst)


def _ns(*paths):
    """PK_DIRSYNC=1: after a namespace change, fsync the parent directory of every path involved, the
    SOURCE directory first (callers pass the destination first). Measured on btrfs: destination first
    leaves the file at BOTH names if the cut falls between the two fsyncs; source first never does.
    Off = the macOS prototype as written (no directory fsync in custody)."""
    if not DIRSYNC:
        return
    seen = []
    for p in paths:
        d = os.path.dirname(os.path.abspath(p))
        if d not in seen:
            seen.append(d)
    for d in reversed(seen):
        fd = os.open(d, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def birthtime(fd):
    """statx(2) btime of an open file (Linux has no st_birthtime); None where the fs does not report it."""
    buf = ctypes.create_string_buffer(256)
    if _libc.statx(fd, b"", 0x1000, 0x800, buf) != 0:          # AT_EMPTY_PATH, STATX_BTIME
        return None
    mask = struct.unpack_from("<I", buf.raw, 0)[0]
    if not mask & 0x800:
        return None
    s, ns = struct.unpack_from("<qI", buf.raw, 80)
    return s + ns / 1e9
'''),
    # 2. holder evidence from /proc instead of libproc
    ('''def holders(targets, fds=True, maps=True):''', '''def holders_macos(targets, fds=True, maps=True):'''),
    ('''def holders_by_path(path):''', '''def holders(targets, fds=True, maps=True):
    """Linux: one pass over /proc/<pid>/fd (stat of each descriptor link: st_dev, st_ino; fdinfo flags) and
    /proc/<pid>/maps (dev, inode, perms of each file mapping). targets: set of dev_ino(). A process whose fd
    directory or maps cannot be read counts as not inspected. Matching of mappings: PK_HOLDER_MATCH=devino
    compares (device, inode) as stat() reports them -- this MISSES btrfs mappings, whose maps device is the
    file system's anonymous device, not the subvolume's st_dev (measured: 0:66 vs 0:67); "ino" (default)
    matches the inode number alone, any device: a false positive only keeps a file longer."""
    t0 = time.perf_counter()
    inos = {i for _, i in targets}
    found, denied, n = {}, 0, 0
    me = os.getpid()
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        pid = int(name)
        if pid == me:
            continue
        n += 1
        seen_fd = seen_map = False
        if fds:
            try:
                for fd in os.listdir(f"/proc/{pid}/fd"):
                    try:
                        st = os.stat(f"/proc/{pid}/fd/{fd}")
                    except OSError:
                        continue
                    key = dev_ino(st)
                    if key in targets:
                        w = False
                        try:
                            for ln in open(f"/proc/{pid}/fdinfo/{fd}"):
                                if ln.startswith("flags:"):
                                    w = int(ln.split()[1], 8) & 0o3 != 0
                        except OSError:
                            pass
                        found.setdefault(key, []).append((pid, "fd", w))
                seen_fd = True
            except (PermissionError, FileNotFoundError, ProcessLookupError):
                pass
        if maps:
            try:
                with open(f"/proc/{pid}/maps") as f:
                    for ln in f:
                        parts = ln.split(None, 5)
                        if len(parts) < 6 or parts[4] == "0":
                            continue
                        ino = int(parts[4])
                        if ino not in inos:
                            continue
                        mj, mn = (int(x, 16) for x in parts[3].split(":"))
                        dev = os.makedev(mj, mn) & 0xFFFFFFFF
                        for key in targets:
                            if key[1] == ino and (MATCH == "ino" or key[0] == dev):
                                found.setdefault(key, []).append((pid, "map", parts[1][1] == "w" and parts[1][3] == "s"))
                seen_map = True
            except (PermissionError, FileNotFoundError, ProcessLookupError):
                pass
        if not ((seen_fd or not fds) and (seen_map or not maps)):
            denied += 1
    return {"found": found, "pids": n, "denied": denied, "complete": denied == 0 and fds and maps,
            "ms": (time.perf_counter() - t0) * 1000}


def holders_by_path(path):'''),
    # 3. no st_birthtime on Linux
    ('''            self.last_instance = {"empty_ino": st0.st_ino, "birth": st0.st_birthtime}''',
     '''            self.last_instance = {"empty_ino": st0.st_ino, "birth": birthtime(fd)}'''),
    # 4. durability variant: directory fsync after every namespace change in custody
    ('''    os.replace(tmp, path)                    # engine-owned file: a plain replace is fine
''', '''    os.replace(tmp, path)                    # engine-owned file: a plain replace is fine
    _ns(path)
'''),
    ('''                renamex(src, dst, RENAME_EXCL)
                return "placed"''', '''                renamex(src, dst, RENAME_EXCL)
                _ns(dst, src)
                return "placed"'''),
    ('''            os.unlink(src)
            return "placed"
        return self._place_fallback(src, dst, owned)''', '''            os.unlink(src)
            _ns(dst, src)
            return "placed"
        return self._place_fallback(src, dst, owned)'''),
    ('''            if self.sync:
                os.fsync(fd)
            mine = os.fstat(fd)''', '''            if self.sync:
                os.fsync(fd)
            _ns(dst)
            mine = os.fstat(fd)'''),
    ('''            os.rename(self.p(rel), self.held(op, key))
        except FileNotFoundError:
            self._drop(op, key)
            return None''', '''            os.rename(self.p(rel), self.held(op, key))
            _ns(self.held(op, key), self.p(rel))
        except FileNotFoundError:
            self._drop(op, key)
            return None'''),
    ('''                renamex(self.held(op, key), self.p(rel), RENAME_SWAP)
            except FileNotFoundError:''', '''                renamex(self.held(op, key), self.p(rel), RENAME_SWAP)
                _ns(self.p(rel), self.held(op, key))
            except FileNotFoundError:'''),
    ('''            os.rename(self.p(src), self.held(op, key))           # capture: the object is now engine-private
''', '''            os.rename(self.p(src), self.held(op, key))           # capture: the object is now engine-private
            _ns(self.held(op, key), self.p(src))
'''),
]

HEADER = '''"""LINUX PORT of proto/review4/mutation/custody8.py, generated by proto/real/linux/make_port.py.
Changes (see custody8.diff): renameat2 for renamex_np; /proc holder evidence; statx btime; and an optional
durability variant PK_DIRSYNC=1 that fsyncs the affected directories after every namespace change.
"""
'''


def main():
    src = open(SRC).read()
    out = src
    for old, new in EDITS:
        assert out.count(old) == 1, old[:80]
        out = out.replace(old, new)
    out = HEADER + out
    os.makedirs(os.path.join(HERE, "port"), exist_ok=True)
    open(os.path.join(HERE, "port", "custody8.py"), "w").write(out)
    d = difflib.unified_diff(src.splitlines(True), out.splitlines(True), "review4/mutation/custody8.py",
                             "real/linux/port/custody8.py")
    open(os.path.join(HERE, "port", "custody8.diff"), "w").writelines(d)
    print("wrote port/custody8.py and port/custody8.diff")


if __name__ == "__main__":
    main()
