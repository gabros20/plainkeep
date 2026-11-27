"""Helpers for the D1 / D13 prototype. Python 3 stdlib only, macOS focused."""
import ctypes, ctypes.util, errno, fcntl, hashlib, itertools, os, stat, time

RENAME_SWAP = 0x2      # <sys/stdio.h> RENAME_SWAP
RENAME_EXCL = 0x4
SF_DATALESS = 0x40000000   # <sys/stat.h>; macOS 10.15+. File/dir is a placeholder, content not local.

_libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
_renamex = _libc.renamex_np
_renamex.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
_renamex.restype = ctypes.c_int


def renamex(src, dst, flags):
    if _renamex(os.fsencode(src), os.fsencode(dst), flags) != 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e), dst)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def write_tmp(tmp, data):
    fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)


def naive_replace(path, new, base_hash, tmp, tight=False):
    """r5: check base, then temp+rename. Window between check and rename is undetectable."""
    if tight:
        write_tmp(tmp, new)
    try:
        if sha(path) != base_hash:
            if tight: os.unlink(tmp)
            return {"outcome": "aborted"}
    except FileNotFoundError:
        if tight: os.unlink(tmp)
        return {"outcome": "aborted"}
    if not tight:
        write_tmp(tmp, new)
    os.rename(tmp, path)
    return {"outcome": "committed"}


def _conflict_name(path):
    return f"{path}.conflict-{time.time_ns()}"


def swap_replace(path, new, base_hash, tmp, grace=0.05, tight=False):
    """D1: check base, atomic exchange, hash the displaced bytes, keep them if they differ."""
    if tight:
        write_tmp(tmp, new)
    try:
        if sha(path) != base_hash:
            if tight: os.unlink(tmp)
            return {"outcome": "aborted"}
    except FileNotFoundError:
        if tight: os.unlink(tmp)
        return {"outcome": "aborted"}
    if not tight:
        write_tmp(tmp, new)
    try:
        renamex(tmp, path, RENAME_SWAP)
    except FileNotFoundError:          # path deleted after the check: nothing was displaced
        os.unlink(tmp)
        return {"outcome": "aborted"}
    # displaced bytes are now at `tmp`
    if sha(tmp) != base_hash:
        c = _conflict_name(path); os.rename(tmp, c)
        return {"outcome": "conflict", "sibling": c}
    if grace:
        time.sleep(grace)
        if sha(tmp) != base_hash:      # a writer with an open fd wrote into the displaced inode
            c = _conflict_name(path); os.rename(tmp, c)
            return {"outcome": "conflict_late", "sibling": c}
    os.unlink(tmp)
    return {"outcome": "committed"}


def swap_supported(directory):
    """Real probe: try an exchange of two scratch files in `directory`."""
    a, b = os.path.join(directory, ".pk-probe-a"), os.path.join(directory, ".pk-probe-b")
    try:
        for p, d in ((a, b"a"), (b, b"b")):
            with open(p, "wb") as f: f.write(d)
        renamex(a, b, RENAME_SWAP)
        with open(a, "rb") as fa, open(b, "rb") as fb:
            return fa.read() == b"b" and fb.read() == b"a"
    except OSError as e:
        return f"no:{errno.errorcode.get(e.errno, e.errno)}"
    finally:
        for p in (a, b):
            try: os.unlink(p)
            except OSError: pass


def create_excl(path, data):
    """Create-if-absent by O_EXCL. Readers can see an empty/partial file."""
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)   # FileExistsError if present
    try:
        os.write(fd, data); os.fsync(fd)
    finally:
        os.close(fd)


def create_link(path, data, tmp):
    """Create-if-absent by link() from a complete temp. Readers see nothing or everything."""
    write_tmp(tmp, data)
    try:
        os.link(tmp, path)             # FileExistsError if present
    finally:
        os.unlink(tmp)


class WriterLock:
    """One advisory writer lock (flock). Released by the kernel when the process dies."""
    def __init__(self, path):
        self.path, self.fd = path, None

    def acquire(self, timeout=None, poll=0.002):
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_CLOEXEC, 0o644)
        end = None if timeout is None else time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.fd = fd
                return True
            except BlockingIOError:
                if end is not None and time.monotonic() >= end:
                    os.close(fd); return False
                time.sleep(poll)

    def release(self):
        if self.fd is not None:
            fcntl.flock(self.fd, fcntl.LOCK_UN); os.close(self.fd); self.fd = None

    def __enter__(self): self.acquire(); return self
    def __exit__(self, *a): self.release()


# ---- D13 ----
PRESENT, UNAVAILABLE, MISSING = "present", "unavailable", "missing"
_UNAVAIL_ERRNO = {errno.EIO, errno.ETIMEDOUT, errno.ENOTCONN, errno.EHOSTDOWN, errno.EHOSTUNREACH,
                  errno.ENXIO, errno.ENODEV, errno.EACCES, errno.EPERM, errno.ESTALE, errno.EBUSY}


def icloud_stub_name(path):
    d, b = os.path.split(path)
    return os.path.join(d, "." + b + ".icloud")


def availability(path, root=None, expected_dev=None, _lstat=os.lstat):
    """present | unavailable | missing.  Only `missing` may become a delete.

    unavailable = dataless placeholder (st_flags & SF_DATALESS), an iCloud `.<name>.icloud` stub
    (either the path IS the stub, or the stub sits where the file should be), an unmounted/changed
    root, or any error that does not prove absence (I/O, timeout, permission).
    `_lstat` is injectable so the dataless flag can be unit-tested (real ones cannot be created).
    """
    base = os.path.basename(path)
    if base.startswith(".") and base.endswith(".icloud"):
        return UNAVAILABLE
    if root is not None:
        try:
            st = _lstat(root)
            if expected_dev is not None and st.st_dev != expected_dev:
                return UNAVAILABLE                       # something else is mounted there
        except FileNotFoundError:
            return UNAVAILABLE                           # root vanished: unmounted, not deleted
        except OSError:
            return UNAVAILABLE
    try:
        st = _lstat(path)
    except FileNotFoundError:
        try:
            _lstat(icloud_stub_name(path)); return UNAVAILABLE
        except FileNotFoundError:
            pass
        except OSError:
            return UNAVAILABLE
        # an ancestor that is a dataless dir or a stub also means "not here yet"
        cur = os.path.dirname(path)
        while cur and cur != os.path.dirname(cur) and (root is None or cur.startswith(root)):
            try:
                if getattr(_lstat(cur), "st_flags", 0) & SF_DATALESS: return UNAVAILABLE
                break
            except FileNotFoundError:
                try:
                    _lstat(icloud_stub_name(cur)); return UNAVAILABLE
                except OSError:
                    pass
                cur = os.path.dirname(cur)
            except OSError:
                return UNAVAILABLE
        return MISSING
    except OSError as e:
        return UNAVAILABLE if e.errno in _UNAVAIL_ERRNO else UNAVAILABLE
    if getattr(st, "st_flags", 0) & SF_DATALESS:
        return UNAVAILABLE
    return PRESENT


def change_sig(st):
    """D13 signature: size + mtime_ns + ctime_ns + ino (all ns, never the float fields)."""
    return (st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino)
