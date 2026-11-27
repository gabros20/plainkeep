"""R14 + R15 (store half): custody as retention by default, verified moves, weak-volume creates.

Derived from proto/review3/mutation/custody.py (copied unchanged to v07/custody.py). What changed:

R14  Retention by default.
     - Store.sweep() never releases. It watches custody (signature, re-hash on change), imports late
       writes as candidates, and reports the policy status (items, bytes, budget, oldest age).
       It releases only if policy.auto_release is on AND the host establishes its guarantees
       (holders(): every process inspectable, descriptors AND mapped regions); on macOS as a normal
       user it never does (root and other users' processes cannot be inspected).
     - RetentionPolicy(keep_seconds, budget_bytes, auto_release=False) is visible: status() and
       every cleanup report state it.
     - holders(): one pass over descriptors (PROC_PIDLISTFDS + PROC_PIDFDVNODEINFO) AND mapped
       regions (PROC_PIDREGIONPATHINFO2). A holder is a reason to KEEP; no holder is not a proof.
     - cleanup(): a separate command. mode="auto" is refused unless guarantees are complete;
       mode="explicit" needs approved=True (a human). Order per run: holder scan once, then per item
       re-hash, then unlink. Writes a report file (.plainkeep/engine/custody-reports/) listing what was
       released, what was kept and why, and the guarantee level.
     - Weak volumes (no RENAME_EXCL onto a free name, no link: FAT32, exFAT): a create is O_EXCL +
       ONE write() of the whole payload + fsync. Recovery never extends a file in place
       (v07 _finish_copy is gone): bytes equal to the payload -> applied (nothing written); anything
       else (empty, prefix, other) -> contested with details. The instance (ino, birthtime) is
       recorded as evidence only: measured, FAT32/exFAT give an empty file a synthetic id that is
       reassigned at every mount, and a written FAT32 file's id is its start cluster, reused after a
       delete. See RESULTS.txt A10.
R15  Verified move (move_verified): take the source into custody, read its header id and hash, then
     place no-replace; a different record (or changed bytes) is put back and the step is contested.
"""
import ctypes
import ctypes.util
import errno
import hashlib
import json
import os
import re
import signal
import struct
import time
import uuid

RENAME_SWAP, RENAME_EXCL = 0x2, 0x4
_libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
_renamex = _libc.renamex_np
_renamex.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
_renamex.restype = ctypes.c_int
try:
    _lp = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
    _lp.proc_listallpids.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _lp.proc_pidinfo.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int]
    _lp.proc_pidfdinfo.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
    _lp.proc_listpidspath.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_char_p, ctypes.c_uint32,
                                      ctypes.c_void_p, ctypes.c_int]
except OSError:
    _lp = None


def renamex(src, dst, flags):
    if _renamex(os.fsencode(src), os.fsencode(dst), flags) != 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e), dst)


def dev_ino(st):
    return (st.st_dev & 0xFFFFFFFF, st.st_ino)


# ======================================================================= holder evidence
_REGION_SZ = 1272          # sizeof(struct proc_regionwithpathinfo) on Darwin (96 + 1176)


def holders(targets, fds=True, maps=True):
    """One pass over every process this user can inspect.
    targets: set of (dev32, ino). Returns
      {"found": {(dev, ino): [(pid, "fd"|"map", writable)]}, "pids": n, "denied": n, "complete": bool, "ms": t}
    complete is True only if every process was inspected for both descriptors and mappings: on macOS
    as a normal user it is always False (root and other users' processes cannot be read)."""
    t0 = time.perf_counter()
    if _lp is None:
        return {"found": {}, "pids": 0, "denied": None, "complete": False, "ms": 0.0, "why": "no libproc"}
    pids = (ctypes.c_int * 16384)()
    n = _lp.proc_listallpids(pids, ctypes.sizeof(pids))
    fdbuf = (ctypes.c_byte * (8 * 8192))()
    vbuf = (ctypes.c_byte * 1024)()
    rbuf = (ctypes.c_byte * _REGION_SZ)()
    found, denied = {}, 0
    for i in range(n):
        pid = pids[i]
        seen_any = False
        if fds:
            b = _lp.proc_pidinfo(pid, 1, 0, fdbuf, ctypes.sizeof(fdbuf))          # PROC_PIDLISTFDS
            if b > 0:
                seen_any = True
                raw = bytes(fdbuf)[:b]
                for j in range(0, b, 8):
                    fd, typ = struct.unpack_from("iI", raw, j)
                    if typ != 1:                                                  # PROX_FDTYPE_VNODE
                        continue
                    r = _lp.proc_pidfdinfo(pid, fd, 1, vbuf, ctypes.sizeof(vbuf))  # PROC_PIDFDVNODEINFO
                    if r > 0:
                        vb = bytes(vbuf)
                        oflags = struct.unpack_from("I", vb, 0)[0]
                        dev, _, _, ino = struct.unpack_from("IHHQ", vb, 24)
                        if (dev, ino) in targets:
                            found.setdefault((dev, ino), []).append((pid, "fd", bool(oflags & 0x2)))
        if maps:
            addr = 0
            while True:
                r = _lp.proc_pidinfo(pid, 22, addr, rbuf, _REGION_SZ)            # PROC_PIDREGIONPATHINFO2
                if r <= 0:
                    break
                seen_any = True
                raw = bytes(rbuf)
                prot = struct.unpack_from("I", raw, 0)[0]
                a, s = struct.unpack_from("QQ", raw, 80)
                dev, _, _, ino = struct.unpack_from("IHHQ", raw, 96)
                if (dev, ino) in targets:
                    found.setdefault((dev, ino), []).append((pid, "map", bool(prot & 0x2)))
                if s == 0:
                    break
                addr = a + s
        if not seen_any:
            denied += 1
    return {"found": found, "pids": n, "denied": denied, "complete": denied == 0 and fds and maps,
            "ms": (time.perf_counter() - t0) * 1000}


def holders_by_path(path):
    """libproc's own proc_listpidspath (descriptors, mapped text/regions, cwd): a cross-check."""
    if _lp is None:
        return None
    buf = (ctypes.c_int * 4096)()
    n = _lp.proc_listpidspath(1, 0, os.fsencode(path), 0, buf, ctypes.sizeof(buf))
    return None if n < 0 else n // 4


# ======================================================================= helpers
def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha(path):
    with open(path, "rb") as f:
        return sha_bytes(f.read())


def sha_or_none(path):
    try:
        return sha(path)
    except (FileNotFoundError, IsADirectoryError):
        return None


def read_or_none(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def sig(st):
    return [st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def write_file(path, data, sync=True):
    fd = os.open(path, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o644)
    try:
        os.write(fd, data)
        if sync:
            os.fsync(fd)
    finally:
        os.close(fd)


def write_json(path, obj):
    tmp = path + ".w"
    write_file(tmp, json.dumps(obj, sort_keys=True).encode())
    os.replace(tmp, path)                    # engine-owned file: a plain replace is fine


def record_id(data):
    m = re.search(rb"^id: *(\S+)", data or b"", re.M)
    return m.group(1).decode() if m else None


def probe(directory):
    """Capability probe: exchange, no-replace rename onto a FREE name, hard links."""
    a, b, c, d = (os.path.join(directory, f".pk-probe-{x}") for x in "abcd")
    caps = {}
    try:
        for p, v in ((a, b"a"), (b, b"b")):
            write_file(p, v, sync=False)
        try:
            renamex(a, b, RENAME_SWAP)
            caps["exchange"] = open(a, "rb").read() == b"b"
        except OSError:
            caps["exchange"] = False
        try:
            renamex(a, c, RENAME_EXCL)
            caps["excl"] = os.path.exists(c) and not os.path.exists(a)
        except OSError:
            caps["excl"] = False
        try:
            os.link(b, d)
            caps["link"] = True
        except OSError:
            caps["link"] = False
    finally:
        for p in (a, b, c, d):
            try:
                os.unlink(p)
            except OSError:
                pass
    return caps


def kill_hook(extra=None):
    """PK_KILL_AT=n kills this process (SIGKILL) at the n-th checkpoint; PK_TRACE=file appends names.
    `extra(name)` runs first (fault injection)."""
    at = int(os.environ.get("PK_KILL_AT", "0") or 0)
    trace = os.environ.get("PK_TRACE")
    state = {"n": 0}

    def hook(name):
        if extra:
            extra(name)
        state["n"] += 1
        if trace:
            with open(trace, "a") as f:
                f.write(f"{state['n']} {name}\n")
        if at and state["n"] == at:
            os.kill(os.getpid(), signal.SIGKILL)
    return hook


class RetentionPolicy:
    def __init__(self, keep_seconds=30 * 86400, budget_bytes=2 << 30, auto_release=False):
        self.keep_seconds, self.budget_bytes, self.auto_release = keep_seconds, budget_bytes, auto_release

    def as_dict(self):
        return {"keep_seconds": self.keep_seconds, "budget_bytes": self.budget_bytes,
                "auto_release": self.auto_release}


# ======================================================================= custody store
class Store:
    def __init__(self, root, retention=None, clock=time.monotonic, caps=None, open_check=True,
                 hook=None, no_exchange=False, fallback="excl-write", sync=True, policy=None, holders_fn=None):
        self.root = os.path.abspath(root)
        self.eng = os.path.join(self.root, ".plainkeep", "engine")
        self.custody = os.path.join(self.eng, "custody")
        self.reports = os.path.join(self.eng, "custody-reports")
        self.plans = os.path.join(self.eng, "plans")
        for d in (self.custody, self.plans, self.reports):
            os.makedirs(d, exist_ok=True)
        self.caps = dict(caps or probe(self.eng))
        if no_exchange:
            self.caps["exchange"] = False
        self.policy = policy or RetentionPolicy()
        if retention is not None:                    # v07 signature compatibility: retention = keep age
            self.policy.keep_seconds = retention
        self.clock, self.open_check = clock, open_check
        self.hook = hook or (lambda name: None)
        self.fallback = fallback
        self.sync = sync
        self.holders_fn = holders_fn or holders
        self.stats = {"busy_skips": 0, "fallback_contested": 0}
        self.last_instance = None

    @property
    def weak(self):
        return not (self.caps["excl"] or self.caps["link"])

    # -- paths
    def p(self, rel):
        return os.path.join(self.root, rel)

    def held(self, op, key):
        return os.path.join(self.custody, op, key)

    def metap(self, op, key):
        return self.held(op, key) + ".pkc.json"

    def tmpp(self, op, key):
        return self.held(op, key) + ".pkc.new"

    def _meta(self, op, key, **m):
        os.makedirs(os.path.dirname(self.held(op, key)), exist_ok=True)
        write_json(self.metap(op, key), m)
        return m

    def load_meta(self, op, key):
        try:
            with open(self.metap(op, key)) as f:
                return json.load(f)
        except FileNotFoundError:
            return None

    def _drop(self, op, key):
        for p in (self.metap(op, key), self.tmpp(op, key)):
            try:
                os.unlink(p)
            except FileNotFoundError:
                pass

    def _write_tmp(self, op, key, data):
        os.makedirs(os.path.dirname(self.tmpp(op, key)), exist_ok=True)
        write_file(self.tmpp(op, key), data, self.sync)

    def items(self):
        for dirpath, _, names in os.walk(self.custody):
            for n in names:
                if n.startswith("."):
                    continue
                if n.endswith(".pkc.json"):
                    full = os.path.join(dirpath, n)[: -len(".pkc.json")]
                    rel = os.path.relpath(full, self.custody)
                    op, _, key = rel.partition(os.sep)
                    yield op, key

    # -- the no-replace primitive
    def place(self, src, rel, owned=True):
        """'placed' | 'copied' | 'exists' | 'contested'."""
        dst = self.p(rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if self.caps["excl"]:
            try:
                renamex(src, dst, RENAME_EXCL)
                return "placed"
            except OSError as e:
                if e.errno == errno.EEXIST:
                    return "exists"
                raise
        if self.caps["link"]:
            try:
                os.link(src, dst)
            except FileExistsError:
                return "exists"
            os.unlink(src)
            return "placed"
        return self._place_fallback(src, dst, owned)

    def _place_fallback(self, src, dst, owned=True):
        """FAT32/exFAT: O_EXCL, then ONE write() of the whole payload (a SIGKILL cannot split it),
        fsync, then the ownership check. The instance seen at each stage is recorded as evidence
        (self.last_instance); it is never used as proof (A10)."""
        with open(src, "rb") as f:
            data = f.read()
        try:
            fd = os.open(dst, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            return "exists"
        try:
            st0 = os.fstat(fd)
            self.last_instance = {"empty_ino": st0.st_ino, "birth": st0.st_birthtime}
            self.hook("fallback-excl-open")
            n = os.write(fd, data)
            if n != len(data):                         # never seen; refuse rather than loop
                raise OSError(errno.EIO, "short write", dst)
            if self.sync:
                os.fsync(fd)
            mine = os.fstat(fd)
            self.last_instance.update(ino=mine.st_ino, size=mine.st_size)
            self.hook("fallback-excl-written")
            try:
                now = os.lstat(dst)
            except FileNotFoundError:
                now = None
        finally:
            os.close(fd)
        if now is None or now.st_ino != mine.st_ino or now.st_size != mine.st_size:
            self.stats["fallback_contested"] += 1
            return "contested"
        if not owned:
            return "copied"
        os.unlink(src)
        return "placed"

    # -- custody
    def take(self, op, key, rel, expected, **extra):
        self._meta(op, key, orig=rel, expected=expected, state="taking", **extra)
        self.hook("custody-intent")
        try:
            os.rename(self.p(rel), self.held(op, key))
        except FileNotFoundError:
            self._drop(op, key)
            return None
        self.hook("custody-taken")
        return self._settle(op, key)

    def _settle(self, op, key):
        m = self.load_meta(op, key)
        h = sha(self.held(op, key))
        st = os.stat(self.held(op, key))
        m.update(state="held" if h == m["expected"] else "candidate", sig=sig(st), since=self.clock(),
                 wall=time.time(), size=st.st_size, cand_sha=None if h == m["expected"] else h)
        write_json(self.metap(op, key), m)
        return h

    def put_back(self, op, key):
        r = self.place(self.held(op, key), self.load_meta(op, key)["orig"], owned=False)
        if r == "placed":
            self._drop(op, key)
            return True
        if r == "copied":
            m = self.load_meta(op, key)
            m.update(expected=sha(self.held(op, key)), state="taking")
            write_json(self.metap(op, key), m)
            self._settle(op, key)
            return True
        m = self.load_meta(op, key)
        m.update(state="candidate", cand_sha=sha(self.held(op, key)), why="put-back-blocked")
        write_json(self.metap(op, key), m)
        return False

    # -- operations
    def create(self, rel, data, op, key):
        self._write_tmp(op, key, data)
        self.hook("create-tmp")
        r = self.place(self.tmpp(op, key), rel)
        if r != "placed":
            try:
                os.unlink(self.tmpp(op, key))
            except FileNotFoundError:
                pass
        return {"outcome": "applied" if r == "placed" else "contested", "why": r,
                "instance": self.last_instance if self.weak else None}

    def replace(self, rel, data, base, op, key):
        new = sha_bytes(data)
        if self.caps["exchange"]:
            self._meta(op, key, orig=rel, expected=base, state="new", new_sha=new)
            write_file(self.held(op, key), data, self.sync)
            self.hook("replace-tmp")
            if sha_or_none(self.p(rel)) != base:
                os.unlink(self.held(op, key))
                self._drop(op, key)
                return {"outcome": "refused", "why": "base"}
            try:
                renamex(self.held(op, key), self.p(rel), RENAME_SWAP)
            except FileNotFoundError:
                os.unlink(self.held(op, key))
                self._drop(op, key)
                return {"outcome": "refused", "why": "vanished"}
            self.hook("replace-swapped")
            h = self._settle(op, key)
            return {"outcome": "applied", "candidate": h != base, "custody": [op, key]}
        self._write_tmp(op, key, data)
        self.hook("replace-tmp")
        if sha_or_none(self.p(rel)) != base:
            self._drop(op, key)
            return {"outcome": "refused", "why": "base"}
        h = self.take(op, key, rel, base, new_sha=new)
        if h is None:
            self._drop(op, key)
            return {"outcome": "refused", "why": "vanished"}
        if h != base:
            self.put_back(op, key)
            try:  # the temp may already be gone (found by proto/real/git-vim: 19 of 960 races)
                os.unlink(self.tmpp(op, key))
            except FileNotFoundError:
                pass
            return {"outcome": "refused", "why": "changed-at-take"}
        r = self.place(self.tmpp(op, key), rel)
        self.hook("replace-placed")
        if r != "placed":
            try:
                os.unlink(self.tmpp(op, key))
            except FileNotFoundError:
                pass
            return {"outcome": "contested", "why": r, "custody": [op, key]}
        return {"outcome": "applied", "candidate": False, "custody": [op, key]}

    def remove(self, rel, base, op, key):
        h = self.take(op, key, rel, base)
        if h is None:
            return {"outcome": "applied", "why": "absent"}
        if h != base:
            back = self.put_back(op, key)
            return {"outcome": "refused" if back else "contested", "why": "changed"}
        return {"outcome": "applied", "custody": [op, key]}

    def move(self, src, dst, base, op, key, record=None):
        """R15 verified move: capture, verify the captured object, then place."""
        self._meta(op, key, orig=src, dst=dst, expected=base, record=record, state="moving")
        self.hook("move-intent")
        try:
            os.rename(self.p(src), self.held(op, key))           # capture: the object is now engine-private
        except FileNotFoundError:
            self._drop(op, key)
            return {"outcome": "contested", "why": "source-absent"}
        self.hook("move-taken")
        return self._finish_move(op, key)

    def _finish_move(self, op, key):
        m = self.load_meta(op, key)
        data = read_or_none(self.held(op, key))
        got_id, h = record_id(data), sha_bytes(data)
        if got_id != m.get("record") or h != m["expected"]:
            why = "wrong-record" if got_id != m.get("record") else "changed"
            m.update(state="taking", found_id=got_id)
            write_json(self.metap(op, key), m)
            self._settle(op, key)
            back = self.put_back(op, key)
            return {"outcome": "contested", "why": why, "found_id": got_id, "put_back": back}
        self.hook("move-verified")
        r = self.place(self.held(op, key), m["dst"], owned=False)
        self.hook("move-placed")
        if r == "placed":
            self._drop(op, key)
            return {"outcome": "applied"}
        if r == "copied":                                     # weak volume: the source stays in custody
            m.update(state="taking")
            write_json(self.metap(op, key), m)
            self._settle(op, key)
            return {"outcome": "applied", "why": "copied", "custody": [op, key],
                    "instance": self.last_instance}
        m.update(state="taking")
        write_json(self.metap(op, key), m)
        self._settle(op, key)
        back = self.put_back(op, key)
        return {"outcome": "contested", "why": "destination-" + r, "put_back": back}

    # -- watching custody (never releases by default)
    def custody_bytes(self):
        total = 0
        for op, key in self.items():
            try:
                total += os.stat(self.held(op, key)).st_size
            except FileNotFoundError:
                pass
        return total

    def status(self):
        now, items, cands, oldest = self.clock(), 0, 0, 0.0
        for op, key in self.items():
            m = self.load_meta(op, key) or {}
            if m.get("state") not in ("held", "candidate"):
                continue
            items += 1
            cands += m["state"] == "candidate"
            oldest = max(oldest, now - m.get("since", now))
        b = self.custody_bytes()
        return {"items": items, "candidates": cands, "bytes": b, "oldest_s": round(oldest, 3),
                "over_budget": b > self.policy.budget_bytes, "policy": self.policy.as_dict()}

    def sweep(self, on_candidate=None):
        """Watch custody: signature change -> re-hash; changed bytes -> candidate. Releases nothing
        unless policy.auto_release AND the holder scan is complete (never, as a normal user on macOS)."""
        out = {"released": 0, "candidates": 0, "held": 0, "busy": 0}
        now = self.clock()
        for op, key in list(self.items()):
            m = self.load_meta(op, key)
            held = self.held(op, key)
            if m is None or m["state"] not in ("held", "candidate"):
                continue
            try:
                st = os.stat(held)
            except FileNotFoundError:
                continue
            s = sig(st)
            if s != m.get("sig"):
                m["sig"], m["since"] = s, now
                h = sha(held)
                if h != m["expected"] and (m["state"] != "candidate" or m.get("cand_sha") != h):
                    out["candidates"] += 1
                    m.update(state="candidate", cand_sha=h)
                    if on_candidate:
                        on_candidate(op, key, m, held)
                write_json(self.metap(op, key), m)
            out["held"] += 1
        if self.policy.auto_release:
            rep = self.cleanup(mode="auto")
            out["released"] = len(rep["released"])
            out["auto"] = rep["refused"] or "ran"
        return out

    def candidates(self):
        return [(op, key, self.load_meta(op, key)) for op, key in self.items()
                if (self.load_meta(op, key) or {}).get("state") == "candidate"]

    def cleanup(self, mode="explicit", approved=False, to_budget=False, on_candidate=None, keep_ops=()):
        """The separate cleanup command. Returns (and writes) a report."""
        rep = {"mode": mode, "policy": self.policy.as_dict(), "released": [], "kept": [], "refused": None,
               "bytes_before": self.custody_bytes(), "at": time.time()}
        due = []
        now = self.clock()
        for op, key in list(self.items()):
            m = self.load_meta(op, key)
            if m is None:
                continue
            if m["state"] != "held":
                rep["kept"].append({"key": f"{op}/{key}", "orig": m.get("orig"), "why": m["state"]})
                continue
            if op in keep_ops:
                rep["kept"].append({"key": f"{op}/{key}", "orig": m.get("orig"), "why": "pinned"})
                continue
            if now - m["since"] < self.policy.keep_seconds:
                rep["kept"].append({"key": f"{op}/{key}", "orig": m.get("orig"), "why": "younger than policy"})
                continue
            due.append((m["since"], op, key, m))
        if not due:
            rep["guarantee"] = "not needed"
            return self._report(rep)
        try:
            targets = {dev_ino(os.stat(self.held(op, key))) for _, op, key, _ in due}
        except FileNotFoundError:
            targets = set()
        scan = self.holders_fn(targets) if self.open_check else {"found": {}, "complete": False, "denied": None,
                                                                 "pids": 0, "ms": 0, "why": "check off"}
        rep["guarantee"] = "complete" if scan["complete"] else \
            f"incomplete: {scan.get('denied')} of {scan.get('pids')} processes not inspectable" + \
            ("" if self.open_check else "; holder check off")
        rep["holder_scan_ms"] = round(scan["ms"], 1)
        if mode == "auto" and not scan["complete"]:
            rep["refused"] = "automatic release needs complete holder evidence: " + rep["guarantee"]
            rep["kept"] += [{"key": f"{op}/{key}", "orig": m.get("orig"), "why": "auto refused"}
                            for _, op, key, m in due]
            return self._report(rep)
        if mode == "explicit" and not approved:
            rep["refused"] = "explicit cleanup needs a human approval"
            return self._report(rep)
        size = rep["bytes_before"]
        for _, op, key, m in sorted(due, key=lambda x: x[0]):
            held = self.held(op, key)
            if to_budget and size <= self.policy.budget_bytes:
                rep["kept"].append({"key": f"{op}/{key}", "orig": m.get("orig"), "why": "under budget"})
                continue
            st = os.stat(held)
            hs = scan["found"].get(dev_ino(st))
            if hs:
                self.stats["busy_skips"] += 1
                rep["kept"].append({"key": f"{op}/{key}", "orig": m.get("orig"),
                                    "why": "held: " + ",".join(f"{pid}:{k}{'(w)' if w else ''}" for pid, k, w in hs)})
                continue
            h = sha(held)
            if h != m["expected"]:
                m.update(state="candidate", cand_sha=h, sig=sig(st), since=now)
                write_json(self.metap(op, key), m)
                if on_candidate:
                    on_candidate(op, key, m, held)
                rep["kept"].append({"key": f"{op}/{key}", "orig": m.get("orig"), "why": "changed: candidate"})
                continue
            os.unlink(held)
            self._drop(op, key)
            size -= st.st_size
            rep["released"].append({"key": f"{op}/{key}", "orig": m.get("orig"), "sha": h, "size": st.st_size,
                                    "age_s": round(now - m["since"], 3)})
        return self._report(rep)

    def _report(self, rep):
        rep["bytes_after"] = self.custody_bytes()
        path = os.path.join(self.reports, f"{int(rep['at'] * 1e6)}-{uuid.uuid4().hex[:4]}.json")
        write_json(path, rep)
        rep["file"] = path
        return rep

    def recover(self):
        """Settle custody items a crash left in flight. Idempotent."""
        n = 0
        for op, key in list(self.items()):
            m = self.load_meta(op, key)
            held = self.held(op, key)
            if m["state"] == "new":
                if not os.path.exists(held):
                    self._drop(op, key)
                elif sha_or_none(self.p(m["orig"])) == m["new_sha"] and sha(held) != m["new_sha"]:
                    self._settle(op, key)
                else:
                    os.unlink(held)
                    self._drop(op, key)
                n += 1
            elif m["state"] == "taking":
                if not os.path.exists(held):
                    self._drop(op, key)
                else:
                    h = self._settle(op, key)
                    if h != m["expected"] and not os.path.lexists(self.p(m["orig"])):
                        self.put_back(op, key)
                n += 1
            elif m["state"] == "moving":
                if not os.path.exists(held):
                    self._drop(op, key)                        # never taken, or placed: the plan decides
                elif self.weak and os.path.lexists(self.p(m["dst"])):
                    # weak volume: the copy started. Bytes equal -> the copy is done; else contested and
                    # the source goes back; the file at dst is reported, never extended (A10).
                    if sha_or_none(self.p(m["dst"])) == m["expected"]:
                        m.update(state="taking")
                        write_json(self.metap(op, key), m)
                        self._settle(op, key)
                    else:
                        m.update(state="taking", why="unproven-copy-at-dst")
                        write_json(self.metap(op, key), m)
                        self._settle(op, key)
                        self.put_back(op, key)
                else:
                    self._finish_move(op, key)
                n += 1
        return n
