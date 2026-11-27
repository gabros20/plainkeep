"""R2 prototype: one custody protocol for every file mutation, and plans as dependency graphs.

Python 3 stdlib + ctypes, macOS (renamex_np, libproc). Linux renameat2 / Windows ReplaceFileW are
documented equivalents, not run here.

Store       replace / remove / move / create. The engine never destroys a file it did not create in
            this operation: a displaced or removed file is renamed into
            <vault>/.plainkeep/engine/custody/<op>/<key>, with a sidecar <key>.pkc.json.
            Custody is watched by signature (size, mtime_ns, ctime_ns). An item is released only when
            it has been unchanged for `retention` AND its bytes equal the expected ones
            (AND, with open_check, no process has it open: the amendment, see RESULTS.txt).
            Bytes that differ from the expected ones become a candidate against their base.
Engine      plans: steps with dependencies, journaled; a rewrite stores the target record id and is
            rendered at apply; a contested step suspends its dependents; post-validation resolves
            every touched link and checks it reaches the intended id. recover() is idempotent.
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
    _libproc = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
    _listpids = _libproc.proc_listpidspath
    _listpids.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_char_p, ctypes.c_uint32, ctypes.c_void_p,
                          ctypes.c_int]
    _listpids.restype = ctypes.c_int
except OSError:                                   # not macOS
    _listpids = None


def renamex(src, dst, flags):
    if _renamex(os.fsencode(src), os.fsencode(dst), flags) != 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e), dst)


def open_by_anyone(path):
    """True if any process this user can inspect has `path` open (by vnode, so a descriptor that
    followed the file into custody counts). None when the platform cannot tell."""
    if _listpids is None:
        return None
    buf = (ctypes.c_int * 4096)()
    n = _listpids(1, 0, os.fsencode(path), 0, buf, ctypes.sizeof(buf))     # PROC_ALL_PIDS
    if n < 0:
        return None
    return n > 0


def open_inodes():
    """One pass over every process this user can inspect: the set of (dev, ino) open as vnodes.
    Returns (set, pids_not_inspectable), or (None, None) when the platform cannot tell.
    The sweep calls this once, however many custody files are due (proc_listpidspath per file
    costs the same full pass each time)."""
    if _listpids is None:
        return None, None
    lp = _libproc
    lp.proc_listallpids.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lp.proc_pidinfo.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int]
    lp.proc_pidfdinfo.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
    pids = (ctypes.c_int * 16384)()
    n = lp.proc_listallpids(pids, ctypes.sizeof(pids))
    fdbuf = (ctypes.c_byte * (8 * 8192))()
    vbuf = (ctypes.c_byte * 1024)()
    out, denied = set(), 0
    for i in range(n):
        b = lp.proc_pidinfo(pids[i], 1, 0, fdbuf, ctypes.sizeof(fdbuf))          # PROC_PIDLISTFDS
        if b <= 0:
            denied += 1
            continue
        raw = bytes(fdbuf)[:b]
        for j in range(0, b, 8):
            fd, typ = struct.unpack_from("iI", raw, j)
            if typ != 1:                                                         # PROX_FDTYPE_VNODE
                continue
            r = lp.proc_pidfdinfo(pids[i], fd, 1, vbuf, ctypes.sizeof(vbuf))     # PROC_PIDFDVNODEINFO
            if r > 0:
                dev, _, _, ino = struct.unpack_from("IHHQ", bytes(vbuf), 24)    # vnode_fdinfo.pvi.vi_stat
                out.add((dev, ino))
    return out, denied


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha(path):
    with open(path, "rb") as f:
        return sha_bytes(f.read())


def sha_or_none(path):
    try:
        return sha(path)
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


def probe(directory):
    """Capability probe on the volume holding `directory`: exchange, no-replace rename onto a FREE
    name (FAT/exFAT answer EEXIST onto an existing name but ENOTSUP onto a free one), hard links."""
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


def _kill_hook():
    """Checkpoint hook from the environment: PK_KILL_AT=n kills this process (SIGKILL) at the n-th
    checkpoint; PK_TRACE=file appends checkpoint names."""
    at = int(os.environ.get("PK_KILL_AT", "0") or 0)
    trace = os.environ.get("PK_TRACE")
    state = {"n": 0}

    def hook(name):
        state["n"] += 1
        if trace:
            with open(trace, "a") as f:
                f.write(f"{state['n']} {name}\n")
        if at and state["n"] == at:
            os.kill(os.getpid(), signal.SIGKILL)
    return hook


# ======================================================================= custody store
class Store:
    def __init__(self, root, retention=600.0, clock=time.monotonic, caps=None, open_check=True,
                 hook=None, no_exchange=False, fallback="excl-write", sync=True):
        self.root = os.path.abspath(root)
        self.eng = os.path.join(self.root, ".plainkeep", "engine")
        self.custody = os.path.join(self.eng, "custody")
        self.plans = os.path.join(self.eng, "plans")
        for d in (self.custody, self.plans):
            os.makedirs(d, exist_ok=True)
        self.caps = dict(caps or probe(self.eng))
        if no_exchange:
            self.caps["exchange"] = False
        self.retention, self.clock, self.open_check = retention, clock, open_check
        self.hook = hook or (lambda name: None)
        self.fallback = fallback      # FAT/exFAT: "placeholder" | "excl-write" | "check-rename"
        self.sync = sync
        self.stats = {"busy_skips": 0, "fallback_contested": 0}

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
                if n.startswith("."):                   # AppleDouble "._x" companions on FAT/exFAT, probes
                    continue
                if n.endswith(".pkc.json"):
                    full = os.path.join(dirpath, n)[: -len(".pkc.json")]
                    rel = os.path.relpath(full, self.custody)
                    op, _, key = rel.partition(os.sep)
                    yield op, key

    # -- the no-replace primitive
    def place(self, src, rel, owned=True):
        """Rename `src` to `rel` without replacing anything.
        'placed' | 'copied' | 'exists' | 'contested'. Without RENAME_EXCL or link (FAT, exFAT) the bytes
        are COPIED with O_EXCL; a source the engine does not own (owned=False: a file being moved, or a
        custody file being put back) is then left in place for the caller, never unlinked."""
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
        """No exchange, no RENAME_EXCL, no link (FAT32, exFAT). There is no atomic no-replace here."""
        if self.fallback == "check-rename":
            if os.path.lexists(dst):
                return "exists"
            self.hook("fallback-checked")
            os.rename(src, dst)
            return "placed"
        if self.fallback == "excl-write":
            try:
                fd = os.open(dst, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            except FileExistsError:
                return "exists"
            try:
                self.hook("fallback-excl-open")
                with open(src, "rb") as f:
                    while blk := f.read(1 << 20):
                        os.write(fd, blk)
                if self.sync:
                    os.fsync(fd)
                self.hook("fallback-excl-written")
                mine = os.fstat(fd)
                try:
                    now = os.lstat(dst)
                except FileNotFoundError:
                    now = None
            finally:
                os.close(fd)
            if now is None or now.st_ino != mine.st_ino or now.st_size != mine.st_size:
                self.stats["fallback_contested"] += 1    # someone saved over our new file meanwhile
                return "contested"
            if not owned:
                return "copied"
            os.unlink(src)
            return "placed"
        # placeholder: reserve the name with an empty O_EXCL file, verify it is still ours, rename over it
        try:
            fd = os.open(dst, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            return "exists"
        try:
            mine = os.fstat(fd)
            self.hook("fallback-reserved")
            try:
                now = os.lstat(dst)
            except FileNotFoundError:
                now = None
            if now is None or now.st_ino != mine.st_ino or now.st_size != 0:
                self.stats["fallback_contested"] += 1
                return "contested"
            os.rename(src, dst)
            return "placed"
        finally:
            os.close(fd)

    # -- custody
    def take(self, op, key, rel, expected, **extra):
        """Rename `rel` into custody. Returns the sha of the held bytes, or None if `rel` was absent."""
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
                 cand_sha=None if h == m["expected"] else h)
        write_json(self.metap(op, key), m)
        return h

    def put_back(self, op, key):
        """A taken file whose bytes were not the expected ones goes back where it was, no-replace."""
        r = self.place(self.held(op, key), self.load_meta(op, key)["orig"], owned=False)
        if r == "placed":
            self._drop(op, key)
            return True
        if r == "copied":                              # FAT: a copy is back; the original stays watched
            m = self.load_meta(op, key)
            m.update(expected=sha(self.held(op, key)), state="taking")
            write_json(self.metap(op, key), m)
            self._settle(op, key)
            return True
        m = self.load_meta(op, key)
        m.update(state="candidate", cand_sha=sha(self.held(op, key)))
        write_json(self.metap(op, key), m)
        return False

    # -- operations
    def create(self, rel, data, op, key):
        self._write_tmp(op, key, data)
        self.hook("create-tmp")
        r = self.place(self.tmpp(op, key), rel)
        if r != "placed":
            os.unlink(self.tmpp(op, key))             # our own temporary
        return {"outcome": "applied" if r == "placed" else "contested", "why": r}

    def replace(self, rel, data, base, op, key):
        new = sha_bytes(data)
        if self.caps["exchange"]:
            # the new bytes are written at the custody name; after the exchange that name holds the
            # displaced file. state 'new' tells recovery which of the two it is.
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
            return {"outcome": "applied", "candidate": h != base}
        # no exchange: take the old file into custody, then place the new one no-replace
        self._write_tmp(op, key, data)
        self.hook("replace-tmp")
        if sha_or_none(self.p(rel)) != base:
            self._drop(op, key)
            return {"outcome": "refused", "why": "base"}
        h = self.take(op, key, rel, base, new_sha=new)
        if h is None:
            self._drop(op, key)
            return {"outcome": "refused", "why": "vanished"}
        if h != base:                                  # written between the check and the take
            self.put_back(op, key)
            os.unlink(self.tmpp(op, key))
            return {"outcome": "refused", "why": "changed-at-take"}
        r = self.place(self.tmpp(op, key), rel)
        self.hook("replace-placed")
        if r != "placed":                              # someone created the path while it was absent
            os.unlink(self.tmpp(op, key))
            return {"outcome": "contested", "why": r}
        return {"outcome": "applied", "candidate": False}

    def remove(self, rel, base, op, key):
        h = self.take(op, key, rel, base)
        if h is None:
            return {"outcome": "applied", "why": "absent"}
        if h != base:
            back = self.put_back(op, key)
            return {"outcome": "refused" if back else "contested", "why": "changed"}
        return {"outcome": "applied"}

    def move(self, src, dst, base, op, key):
        if sha_or_none(self.p(src)) != base:
            return {"outcome": "contested", "why": "base"}
        self.hook("move-checked")
        r = self.place(self.p(src), dst, owned=False)  # the inode moves; held descriptors follow it
        self.hook("move-placed")
        if r == "copied":                              # FAT/exFAT: the source goes to custody, not unlink
            self.take(op, key, src, base)              # a write that reached it meanwhile -> candidate
            return {"outcome": "applied", "why": "copied"}
        return {"outcome": "applied" if r == "placed" else "contested", "why": r}

    # -- watching custody
    def sweep(self, on_candidate=None):
        """Release what is safe to release; import late writes as candidates."""
        out = {"released": 0, "candidates": 0, "held": 0, "busy": 0}
        now = self.clock()
        opened = []                                     # computed once, only if something is due
        for op, key in list(self.items()):
            m = self.load_meta(op, key)
            held = self.held(op, key)
            if m is None or m["state"] in ("taking", "new"):
                continue                                # in flight; recover() settles these
            try:
                st = os.stat(held)
            except FileNotFoundError:
                self._drop(op, key)
                continue
            s = sig(st)
            if s != m.get("sig"):
                m["sig"], m["since"] = s, now
                h = sha(held)
                if h != m["expected"]:
                    if m["state"] != "candidate" or m.get("cand_sha") != h:
                        out["candidates"] += 1
                        m.update(state="candidate", cand_sha=h)
                        if on_candidate:
                            on_candidate(op, key, m, held)
                write_json(self.metap(op, key), m)
                out["held"] += 1
                continue
            if m["state"] != "held" or now - m["since"] < self.retention:
                out["held"] += 1
                continue
            if self.open_check:
                if not opened:
                    opened.append(open_inodes()[0])
                if opened[0] is None or ((st.st_dev & 0xFFFFFFFF), st.st_ino) in opened[0]:
                    self.stats["busy_skips"] += 1
                    out["busy"] += 1
                    continue
            h = sha(held)                               # the signature can miss a write (FAT: 2 s mtime)
            if h != m["expected"]:
                m.update(state="candidate", cand_sha=h, sig=s, since=now)
                write_json(self.metap(op, key), m)
                out["candidates"] += 1
                if on_candidate:
                    on_candidate(op, key, m, held)
                continue
            os.unlink(held)
            self._drop(op, key)
            out["released"] += 1
        return out

    def candidates(self):
        return [(op, key, self.load_meta(op, key)) for op, key in self.items()
                if (self.load_meta(op, key) or {}).get("state") == "candidate"]

    def recover(self):
        """Settle custody items a crash left in flight. Idempotent."""
        n = 0
        for op, key in list(self.items()):
            m = self.load_meta(op, key)
            held = self.held(op, key)
            if m["state"] == "new":                     # exchange path
                if not os.path.exists(held):
                    self._drop(op, key)
                elif sha_or_none(self.p(m["orig"])) == m["new_sha"] and sha(held) != m["new_sha"]:
                    self._settle(op, key)               # the exchange happened: held is the displaced file
                else:
                    os.unlink(held)                     # still our own new bytes: never displaced anything
                    self._drop(op, key)
                n += 1
            elif m["state"] == "taking":
                if not os.path.exists(held):
                    self._drop(op, key)                 # the take never happened; the plan redoes it
                else:
                    h = self._settle(op, key)
                    if h != m["expected"] and not os.path.lexists(self.p(m["orig"])):
                        self.put_back(op, key)
                n += 1
        return n


# ======================================================================= records and links
LINK = re.compile(r"\[\[([^\]|#]+)(?:[#|][^\]]*)?\]\]")
TEMPLATE = re.compile(r"\{\{link:([A-Za-z0-9_]+)\}\}")


def record_id(data):
    m = re.search(rb"^id: *(\S+)", data, re.M)
    return m.group(1).decode() if m else None


class Index:
    """A scan of every Markdown record outside dot folders: id -> path, and link resolution
    (bare name by file stem, case-insensitive, or a path-qualified name)."""
    def __init__(self, root):
        self.by_id, self.by_path, self.by_stem = {}, {}, {}
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for f in files:
                if not f.endswith(".md") or f.startswith("."):
                    continue
                full = os.path.join(dirpath, f)
                rel = os.path.relpath(full, root)
                try:
                    with open(full, "rb") as fh:
                        rid = record_id(fh.read())
                except FileNotFoundError:
                    continue
                self.by_id.setdefault(rid, []).append(rel)
                self.by_path[rel[:-3]] = rid
                self.by_stem.setdefault(f[:-3].lower(), []).append(rid)

    def resolve(self, text):
        t = text.strip()
        if "/" in t:
            return self.by_path.get(t, "missing")
        ids = self.by_stem.get(t.lower(), [])
        return ids[0] if len(ids) == 1 else ("ambiguous" if ids else "missing")

    def link_text(self, rid):
        paths = self.by_id.get(rid) or []
        if len(paths) != 1:
            return None
        stem = os.path.basename(paths[0])[:-3]
        return stem if len(self.by_stem.get(stem.lower(), [])) == 1 else paths[0][:-3]


def render(template, index):
    """Render {{link:ID}} with the name the id has NOW. Returns (text, [(link text, id)]) or None if a
    target cannot be named (gone or duplicated)."""
    links, bad = [], []

    def sub(m):
        t = index.link_text(m.group(1))
        if t is None:
            bad.append(m.group(1))
            return m.group(0)
        links.append((t, m.group(1)))
        return f"[[{t}]]"
    text = TEMPLATE.sub(sub, template)
    return (None, bad) if bad else (text, links)


# ======================================================================= plans
class Engine:
    """Applies plans. A plan is a list of steps:
       {id, kind: create|replace|remove|move, deps: [...], path | src/dst, base (sha), template,
        orig_links: [(text, id)] for steps that rewrite links}"""

    def __init__(self, store):
        self.s = store

    def _jpath(self, pid):
        return os.path.join(self.s.plans, pid + ".json")

    def _save(self, plan):
        write_json(self._jpath(plan["id"]), plan)

    def apply(self, steps, pid=None):
        plan = {"id": pid or "p" + uuid.uuid4().hex[:10], "state": "applying",
                "steps": [dict(st, state="pending") for st in steps]}
        self._save(plan)
        self.s.hook("plan-logged")
        return self._run(plan)

    def _run(self, plan):
        self._plan = plan
        by = {st["id"]: st for st in plan["steps"]}
        for st in self._order(plan["steps"]):
            if st["state"] in ("applied", "contested", "suspended"):
                continue
            if any(by[d]["state"] in ("contested", "suspended") for d in st.get("deps", [])):
                st["state"] = "suspended"
                self._save(plan)
                continue
            if st["state"] == "pending":
                if st["kind"] in ("create", "replace"):
                    text, links = render(st["template"], Index(self.s.root))
                    if text is None:
                        st.update(state="contested", why=f"cannot name {links}")
                        self._save(plan)
                        continue
                    st.update(rendered=text, target=sha_bytes(text.encode()), links=links)
                st["state"] = "started"
                self._save(plan)
                self.s.hook(f"step-{st['id']}-started")
            r = self._exec(plan["id"], st)
            st["state"] = "applied" if r["outcome"] == "applied" else "contested"
            st["why"] = r.get("why")
            self._save(plan)
            self.s.hook(f"step-{st['id']}-done")
        plan["problems"] = self.validate(plan)
        bad = [s for s in plan["steps"] if s["state"] != "applied"]
        plan["state"] = "partial" if bad else "done"
        self._cleanup(plan)
        self._save(plan)
        self.s.hook("plan-finished")
        return plan

    @staticmethod
    def _order(steps):
        seen, out, by = set(), [], {s["id"]: s for s in steps}

        def visit(s):
            if s["id"] in seen:
                return
            seen.add(s["id"])
            for d in s.get("deps", []):
                visit(by[d])
            out.append(s)
        for s in steps:
            visit(s)
        return out

    def _exec(self, pid, st):
        """Idempotent: first decide whether the step is already at its target, at its base, or
        neither (contested); then act."""
        s, k = self.s, st["id"]
        if st["kind"] == "create":
            cur = sha_or_none(s.p(st["path"]))
            if cur == st["target"]:
                return {"outcome": "applied"}
            if cur is not None and self._finish_copy(st["path"], st["rendered"].encode()):
                return {"outcome": "applied", "why": "finished-copy"}
            if cur is not None:
                return {"outcome": "contested", "why": "exists"}
            return s.create(st["path"], st["rendered"].encode(), pid, k)
        if st["kind"] == "replace":
            cur = sha_or_none(s.p(st["path"]))
            if cur == st["target"]:
                return {"outcome": "applied"}
            m = s.load_meta(pid, k)
            if cur is not None and cur != st["base"] and m and m["state"] in ("held", "candidate") and \
                    m["expected"] == st["base"] and self._finish_copy(st["path"], st["rendered"].encode()):
                return {"outcome": "applied", "why": "finished-copy"}
            if cur is None and m and m["state"] in ("held", "candidate") and m["expected"] == st["base"]:
                s._write_tmp(pid, k, st["rendered"].encode())         # crashed between take and place
                r = s.place(s.tmpp(pid, k), st["path"])
                if r != "placed":
                    os.unlink(s.tmpp(pid, k))
                    return {"outcome": "contested", "why": r}
                return {"outcome": "applied"}
            if cur != st["base"]:
                if not (cur and st.get("orig_links") and self._rebase(pid, st, cur)):
                    return {"outcome": "contested", "why": "base"}
            if m and m["state"] in ("held", "candidate"):             # an earlier attempt's custody
                k = k + "-r" + uuid.uuid4().hex[:4]
            r = s.replace(st["path"], st["rendered"].encode(), st["base"], pid, k)
            return r if r["outcome"] != "refused" else {"outcome": "contested", "why": r["why"]}
        if st["kind"] == "remove":
            cur = sha_or_none(s.p(st["path"]))
            if cur is None:
                return {"outcome": "applied", "why": "absent"}
            if cur != st["base"]:
                return {"outcome": "contested", "why": "base"}
            r = s.remove(st["path"], st["base"], pid, k)
            return r if r["outcome"] != "refused" else {"outcome": "contested", "why": r["why"]}
        if st["kind"] == "move":
            src, dst = s.p(st["src"]), s.p(st["dst"])
            if os.path.exists(src) and os.path.exists(dst) and os.stat(src).st_ino == os.stat(dst).st_ino:
                os.unlink(src)                              # link() fallback crashed before the unlink
                return {"outcome": "applied"}
            if not os.path.exists(src) and os.path.exists(dst):
                with open(dst, "rb") as f:
                    if record_id(f.read()) == st["record"]:
                        return {"outcome": "applied"}
            if os.path.exists(src) and os.path.exists(dst) and sha_or_none(src) == st["base"]:
                with open(src, "rb") as f:                  # FAT: copy done or interrupted, source not taken
                    want = f.read()
                if sha_or_none(dst) == st["base"] or self._finish_copy(st["dst"], want):
                    s.take(pid, k, st["src"], st["base"])
                    return {"outcome": "applied", "why": "finished-copy"}
            return s.move(st["src"], st["dst"], st["base"], pid, k)
        raise ValueError(st["kind"])

    def _rebase(self, pid, st, cur):
        """AMENDMENT: a link rewrite is semantic ("links that reach id X now name X"), so when its file
        changed after planning it is re-derived from the file's current bytes instead of being
        contested. Only links that resolve to the target id, or that use a name the plan saw for it and
        now resolve to nothing, are rewritten. The new base and target are journaled before the write."""
        ids = {rid for _, rid in st["orig_links"]}
        names = {t.lower() for t, _ in st["orig_links"]}
        idx = Index(self.s.root)
        with open(self.s.p(st["path"]), "rb") as f:
            data = f.read()
        if sha_bytes(data) != cur:
            return False

        def sub(m):
            got = idx.resolve(m.group(1))
            if got in ids:
                return "{{link:%s}}" % got
            if m.group(1).lower() in names and got == "missing" and len(ids) == 1:
                return "{{link:%s}}" % next(iter(ids))
            return m.group(0)
        tpl = LINK.sub(sub, data.decode())
        text, links = render(tpl, idx)
        if text is None:
            return False
        st.update(base=cur, template=tpl, rendered=text, target=sha_bytes(text.encode()), links=links,
                  rebased=st.get("rebased", 0) + 1)
        self._save(self._plan)
        self.s.hook(f"step-{st['id']}-rebased")
        return True

    def _finish_copy(self, rel, want):
        """Only where placement copies (no RENAME_EXCL, no link): a file at `rel` whose bytes are a
        proper prefix of what this step writes (empty included) is our own interrupted O_EXCL copy.
        Finish it in place. A foreign file that happens to be such a prefix would be overwritten:
        that residual risk is the empty or partial file such a volume already exposes."""
        if self.s.caps["excl"] or self.s.caps["link"]:
            return False
        p = self.s.p(rel)
        with open(p, "rb") as f:
            have = f.read()
        if len(have) >= len(want) or not want.startswith(have):
            return False
        fd = os.open(p, os.O_WRONLY)
        try:
            os.pwrite(fd, want[len(have):], len(have))
            if self.s.sync:
                os.fsync(fd)
        finally:
            os.close(fd)
        return sha(p) == sha_bytes(want)

    def _cleanup(self, plan):
        d = os.path.join(self.s.custody, plan["id"])
        if os.path.isdir(d):
            for n in os.listdir(d):
                if n.endswith(".pkc.new") and not n.startswith("."):
                    try:
                        os.unlink(os.path.join(d, n))   # our own temporaries only
                    except FileNotFoundError:
                        pass

    def validate(self, plan):
        """Resolve every link the plan touched; each must reach the intended id."""
        idx, problems = Index(self.s.root), []
        for st in plan["steps"]:
            pairs = st.get("links") if st["state"] == "applied" else st.get("orig_links")
            for text, rid in pairs or []:
                got = idx.resolve(text)
                if got != rid:
                    problems.append({"step": st["id"], "link": text, "want": rid, "got": got})
        return problems

    def recover(self):
        n = self.s.recover()
        for f in sorted(os.listdir(self.s.plans)):
            if f.startswith(".") or not f.endswith(".json"):     # AppleDouble "._p1.json" on FAT/exFAT
                continue
            with open(os.path.join(self.s.plans, f)) as fh:
                plan = json.load(fh)
            if plan["state"] == "applying":
                self._run(plan)
                n += 1
        return n


# ======================================================================= plan builders
def rename_plan(root, src, dst, extra=()):
    """Rename src -> dst and rewrite every link that resolves to the moved record. The rewrite steps
    store the target id ({{link:ID}}) and depend on the move."""
    idx = Index(root)
    with open(os.path.join(root, src), "rb") as f:
        data = f.read()
    rid = record_id(data)
    steps = [{"id": "mv", "kind": "move", "src": src, "dst": dst, "base": sha_bytes(data), "record": rid}]
    for path in sorted(p for ps in idx.by_id.values() for p in ps):
        if path == src:
            continue
        with open(os.path.join(root, path), "rb") as f:
            body = f.read()
        text, orig = body.decode(), []

        def sub(m):
            if idx.resolve(m.group(1)) == rid:
                orig.append((m.group(1), rid))
                return "{{link:%s}}" % rid
            return m.group(0)
        tpl = LINK.sub(sub, text)
        if orig:
            steps.append({"id": "rw-" + path.replace("/", "_"), "kind": "replace", "path": path,
                          "base": sha_bytes(body), "template": tpl, "deps": ["mv"], "orig_links": orig})
    return steps + list(extra)
