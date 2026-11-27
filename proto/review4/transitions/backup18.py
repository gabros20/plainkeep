"""R18: a backup is a pinned consistent read, not a transition.

Vault layout (one member):
  tasks/<id>.md                      user data (records)
  plainkeep/log/<member>/<n>.seg     user data (shared log: immutable segments, hash chain)
  plainkeep/log/<member>/ckpt.json   user data (a compaction checkpoint replaces old segments)
  .plainkeep/vault.sqlite            recoverable local state (rows: id, path, hash, counter)
  .plainkeep/device.json             recoverable local state (op count)
  .plainkeep/member.json             member identity (never restored: a restore is a new member)
  .plainkeep/credentials.json        machine credentials (never in a backup, named only)
  .plainkeep/custody/                recoverable local state (displaced originals)

pin():     under the writer lock, cheap work only: the op count, the log head (segment name + hash), a
           SQLite snapshot (online backup API), the device bytes. The rows in the snapshot carry each
           record's path and CONTENT HASH (the engine's index), so nothing is hashed under the lock.
           While a pin exists, custody release and log compaction are held.
capture(): outside the lock. Each pinned file is captured by clonefile(2) (APFS, copy-on-write, so the
           capture is immutable) or by copying, then HASHED and compared with the pinned hash. A file the
           engine replaced after the pin is found in custody by hash. Anything else that differs (an
           external in-place edit, a rename, an append, a torn copy) is drift: the attempt is discarded,
           the engine catches up on external changes, and the backup is retried, up to a bound; then it
           FAILS LOUDLY. Log segments are verified against the pinned head hash through the chain.
restore(): a fresh member identity; credentials are never restored; a receipt names the source.

`verify="signature"` reproduces 0.7 (inode, size, mtime_ns trusted instead of the content hash).
"""
import ctypes
import errno
import hashlib
import json
import os
import random
import shutil
import sqlite3
import threading
import time
import uuid
from pathlib import Path

_libc = ctypes.CDLL(None, use_errno=True)
RENAME_EXCL = 0x00000004
HAS_CLONE = hasattr(_libc, "clonefile")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    return sha(Path(p).read_bytes())


def clonefile(src, dst):
    if _libc.clonefile(os.fsencode(str(src)), os.fsencode(str(dst)), ctypes.c_uint32(0)) != 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e), str(src))


def create_noreplace(path, data):
    tmp = Path(str(path) + f".pk-tmp-{os.getpid()}-{threading.get_ident()}")
    tmp.write_bytes(data if isinstance(data, bytes) else data.encode())
    if _libc.renamex_np(os.fsencode(str(tmp)), os.fsencode(str(path)), RENAME_EXCL) != 0:
        e = ctypes.get_errno()
        os.unlink(tmp)
        raise FileExistsError(e, os.strerror(e), str(path))


class Drift(Exception):
    pass


class BackupFailed(Exception):
    pass


SLOT = "~" * 8          # external in-place edits fill same-size slots


def record_text(rid, counter, note=SLOT):
    return f"---\nid: {rid}\ncounter: {counter:06d}\nnote: {note}\n---\nbody {SLOT} {SLOT} {SLOT}\n"


class Engine:
    def __init__(self, root, n_records=40, member="laptop"):
        self.root = Path(root)
        self.lock = threading.RLock()
        self.pins = 0
        self.honour_pins = True
        self.member = member
        self.custody = self.root / ".plainkeep/custody"
        self.logdir = self.root / f"plainkeep/log/{member}"
        self.ops = 0
        self.verify_mode = "hash"                            # "signature" = 0.7
        self.head = ("", "")                                # (segment name, hash)
        self.custody_index = {}                              # hash -> custody path
        self.stats = {"compactions": 0, "released": 0, "imports": 0, "compaction_held": 0, "release_held": 0}
        self._init(n_records)

    # ---- storage
    def db(self):
        c = sqlite3.connect(self.root / ".plainkeep/vault.sqlite", isolation_level=None, timeout=60)
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _init(self, n):
        (self.root / "tasks").mkdir(parents=True)
        self.logdir.mkdir(parents=True)
        self.custody.mkdir(parents=True)
        c = self.db()
        c.execute("CREATE TABLE rows(id TEXT PRIMARY KEY, path TEXT NOT NULL, hash TEXT NOT NULL, counter INTEGER)")
        for i in range(n):
            rid = f"t{i:03d}"
            t = record_text(rid, 0).encode()
            (self.root / f"tasks/{rid}.md").write_bytes(t)
            c.execute("INSERT INTO rows VALUES(?,?,?,0)", (rid, f"tasks/{rid}.md", sha(t)))
        c.close()
        (self.root / ".plainkeep/member.json").write_text(json.dumps({"member": str(uuid.uuid4())}))
        (self.root / ".plainkeep/credentials.json").write_text(json.dumps({"token": "op://vault/item/secret"}))
        self._device()

    def _device(self):
        p = self.root / ".plainkeep/device.json"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps({"ops": self.ops, "head": list(self.head)}))
        os.replace(tmp, p)

    def _append(self, entry):
        self.ops += 1
        name = f"{self.ops:08d}.seg"
        body = json.dumps({"op": self.ops, "prev": self.head[1], **entry}, sort_keys=True).encode()
        create_noreplace(self.logdir / name, body)
        self.head = (name, sha(body))

    def _to_custody(self, path, expected_hash):
        d = self.custody / f"op{self.ops + 1:08d}-{random.random():.6f}"
        d.mkdir()
        dst = d / Path(path).name
        os.rename(path, dst)                                 # custody keeps the displaced inode
        self.custody_index[expected_hash] = dst
        return dst

    # ---- engine writes
    def op(self, c, rid):
        with self.lock:
            row = c.execute("SELECT path, hash, counter FROM rows WHERE id=?", (rid,)).fetchone()
            path, h, cnt = row
            src = self.root / path
            if not src.exists():
                self.catch_up(c)                             # moved externally: observe first
                return
            cur = src.read_bytes()
            if sha(cur) != h:
                self.catch_up(c)                             # external edit not yet observed: import first
                return
            note = cur.decode().split("note: ")[1][:8]
            new = record_text(rid, cnt + 1, note).encode()
            c.execute("BEGIN IMMEDIATE")
            try:
                self._append({"k": "put", "id": rid, "path": path, "hash": sha(new), "counter": cnt + 1})
                c.execute("UPDATE rows SET hash=?, counter=? WHERE id=?", (sha(new), cnt + 1, rid))
                self._to_custody(src, h)
                create_noreplace(src, new)
                c.execute("COMMIT")
            except BaseException:
                c.execute("ROLLBACK")
                raise
            self._device()

    def catch_up(self, c=None):
        """The watcher's job: import external changes (edits, renames, appends) as logged operations.
        Detection is by content hash, so a same-size edit with a restored mtime is seen."""
        own = c is None
        c = c or self.db()
        with self.lock:
            rows = {r[0]: (r[1], r[2]) for r in c.execute("SELECT id, path, hash FROM rows")}
            seen = {}
            for p in sorted((self.root / "tasks").iterdir()):
                if ".pk-tmp" in p.name:
                    continue
                try:
                    b = p.read_bytes()
                except FileNotFoundError:
                    continue
                try:
                    rid = b.decode().split("id: ")[1].split("\n")[0]
                except (IndexError, UnicodeDecodeError):
                    continue
                seen[rid] = (f"tasks/{p.name}", sha(b))
            for rid, (path, h) in sorted(seen.items()):
                if rid in rows and rows[rid] == (path, h):
                    continue
                c.execute("BEGIN IMMEDIATE")
                self._append({"k": "import", "id": rid, "path": path, "hash": h})
                c.execute("UPDATE rows SET path=?, hash=? WHERE id=?", (path, h, rid))
                c.execute("COMMIT")
                self.stats["imports"] += 1
            self._device()
        if own:
            c.close()

    # ---- maintenance (held by pins)
    def release_custody(self, keep=30):
        with self.lock:
            if self.pins and self.honour_pins:
                self.stats["release_held"] += 1
                return 0
            items = sorted(self.custody.iterdir())
            n = 0
            for d in items[:-keep] if keep else items:
                for f in d.iterdir():
                    self.custody_index = {k: v for k, v in self.custody_index.items() if v != f}
                    f.unlink()
                d.rmdir()
                n += 1
            self.stats["released"] += n
            return n

    def compact(self, keep=20):
        """Replace old segments with a checkpoint (last state per id up to op n)."""
        with self.lock:
            if self.pins and self.honour_pins:
                self.stats["compaction_held"] += 1
                return 0
            segs = sorted(p for p in self.logdir.iterdir() if p.name.endswith(".seg"))
            old = segs[:-keep]
            if not old:
                return 0
            ck = self.logdir / "ckpt.json"
            state = json.loads(ck.read_text()) if ck.exists() else {"upto": 0, "last": {}, "head": ""}
            for p in old:
                b = p.read_bytes()
                o = json.loads(b)
                state["last"][o["id"]] = [o["path"], o["hash"]]
                state["upto"] = o["op"]
                state["head"] = sha(b)
            tmp = ck.with_suffix(".tmp")
            tmp.write_text(json.dumps(state, sort_keys=True))
            os.replace(tmp, ck)
            for p in old:
                p.unlink()
            self.stats["compactions"] += 1
            return len(old)


# ============================================================================ backup
def pin(eng, staging, catch_up=False):
    if catch_up:
        eng.catch_up()                                       # observe external changes, then pin at once
    t0 = time.perf_counter()
    with eng.lock:
        eng.pins += 1
        snap = Path(staging) / "vault.sqlite"
        src = eng.db()
        dst = sqlite3.connect(snap)
        src.backup(dst)
        dst.close()
        src.close()
        p = {"ops": eng.ops, "head": list(eng.head), "device": (eng.root / ".plainkeep/device.json").read_bytes(),
             "snap": str(snap)}
        if eng.verify_mode == "signature":
            sigs = {}
            for f in (eng.root / "tasks").iterdir():
                if ".pk-tmp" not in f.name:
                    try:
                        st = os.stat(f)
                    except FileNotFoundError:
                        continue
                    sigs[f"tasks/{f.name}"] = [st.st_ino, st.st_size, st.st_mtime_ns]
            p["sigs"] = sigs
    p["lock_ms"] = (time.perf_counter() - t0) * 1000
    c = sqlite3.connect(snap)
    p["rows"] = {r[0]: (r[1], r[2]) for r in c.execute("SELECT id, path, hash FROM rows")}
    c.close()
    return p


def _capture(src, dst, mode):
    if mode == "clone":
        clonefile(src, dst)
    else:
        with open(src, "rb") as f:                           # a plain copy can tear under a writer
            data = f.read()
        Path(dst).write_bytes(data)


def capture(eng, p, out, mode, pool=None):
    """Two passes: first capture every pinned file (clone: instant and immutable afterwards), then hash
    the captures and compare with the pin. The drift window is pin -> end of the first pass.
    `pool`: captures are content-addressed across attempts (pool/<hash>), so a retry reuses every capture
    whose hash the new pin names and recaptures only what drifted (a narrower window each time)."""
    files, todo = {}, []
    for rid, (path, h) in sorted(p["rows"].items()):
        dst = out / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        src = eng.root / path
        if eng.verify_mode == "signature":                  # 0.7: trust (inode, size, mtime)
            ok = False
            try:
                with open(src, "rb") as f:
                    st = os.fstat(f.fileno())
                    if [st.st_ino, st.st_size, st.st_mtime_ns] == p["sigs"].get(path):
                        dst.write_bytes(f.read())
                        ok = True
            except FileNotFoundError:
                pass
            if not ok:
                c = eng.custody_index.get(h)
                if c is None or not Path(c).exists():
                    raise Drift(f"{path}: pinned bytes not found")
                dst.write_bytes(Path(c).read_bytes())
            files[path] = sha(dst.read_bytes())
            continue
        if pool is not None and (pool / h).exists():
            _capture(pool / h, dst, "clone" if HAS_CLONE else "copy")
            files[path] = h
            eng.stats["pool_reuse"] = eng.stats.get("pool_reuse", 0) + 1
            continue
        try:
            _capture(src, dst, mode)
            todo.append((path, h, dst))
        except FileNotFoundError:
            todo.append((path, h, None))
    for path, h, dst in todo:
        got = sha_file(dst) if dst is not None else None
        if pool is not None and got and not (pool / got).exists():
            _capture(dst, pool / got, "clone" if HAS_CLONE else "copy")   # a real content, maybe the next pin's
        ok = got == h
        if not ok:
            dst = out / path
            if dst.exists():
                dst.unlink()
            c = eng.custody_index.get(h)                     # replaced by the engine after the pin
            if c is not None:
                try:
                    _capture(c, dst, mode)
                    ok = sha_file(dst) == h
                except FileNotFoundError:
                    ok = False
            if not ok:
                raise Drift(f"{path}: captured bytes differ from the pin")
        files[path] = h
    return files


def capture_log(eng, p, out):
    """Segments up to the pinned head, plus the checkpoint; verified through the hash chain."""
    d = out / f"plainkeep/log/{eng.member}"
    d.mkdir(parents=True, exist_ok=True)
    got = {}
    ck = eng.logdir / "ckpt.json"
    prev = ""
    upto = 0
    if ck.exists():
        b = ck.read_bytes()
        (d / "ckpt.json").write_bytes(b)
        got[f"plainkeep/log/{eng.member}/ckpt.json"] = sha(b)
        s = json.loads(b)
        prev, upto = s["head"], s["upto"]
    for n in range(upto + 1, p["ops"] + 1):
        name = f"{n:08d}.seg"
        try:
            b = (eng.logdir / name).read_bytes()
        except FileNotFoundError:
            raise Drift(f"log segment {name} missing (compacted under a pin?)")
        if json.loads(b)["prev"] != prev:
            raise Drift(f"log chain broken at {name}")
        prev = sha(b)
        (d / name).write_bytes(b)
        got[f"plainkeep/log/{eng.member}/{name}"] = prev
    if p["ops"] and prev != p["head"][1]:
        raise Drift("log head differs from the pin")
    return got


def backup(eng, out, mode="clone", attempts=5, catch_up=True, after_pin=None, reuse=True):
    """Returns a report; raises BackupFailed (loud) after `attempts` drifted attempts."""
    out = Path(out)
    drifts = []
    pool = out.parent / f"{out.name}.pool" if reuse else None
    if pool:
        pool.mkdir(parents=True, exist_ok=True)
    for k in range(attempts):
        dest = out.parent / f"{out.name}.attempt{k}"
        staging = dest / ".staging"
        staging.mkdir(parents=True)
        p = pin(eng, staging, catch_up)
        if after_pin:
            after_pin(k)
        try:
            files = capture(eng, p, dest, mode, pool)
            log = capture_log(eng, p, dest)
        except Drift as e:
            drifts.append(str(e))
            continue
        finally:
            with eng.lock:
                eng.pins -= 1
        loc = dest / ".plainkeep"
        loc.mkdir(parents=True, exist_ok=True)
        os.replace(p["snap"], loc / "vault.sqlite")
        (loc / "device.json").write_bytes(p["device"])
        staging.rmdir()
        manifest = {
            "format": "pk-backup/1", "ops": p["ops"], "head": p["head"], "source_member":
                json.loads((eng.root / ".plainkeep/member.json").read_text())["member"],
            "user_data": dict(sorted({**files, **log}.items())),
            "local_state": {".plainkeep/vault.sqlite": sha_file(loc / "vault.sqlite"),
                            ".plainkeep/device.json": sha(p["device"])},
            "machine_credentials": {"excluded": [".plainkeep/credentials.json"]},
            "not_included": [".plainkeep/member.json", ".plainkeep/custody/"],
        }
        (dest / "backup-manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
        os.rename(dest, out)
        return {"attempts": k + 1, "drifts": drifts, "lock_ms": p["lock_ms"], "ops": p["ops"], "files": len(files)}
    raise BackupFailed(f"{attempts} attempts drifted: {drifts[-3:]}")


def verify_manifest(root):
    root = Path(root)
    m = json.loads((root / "backup-manifest.json").read_text())
    for sec in ("user_data", "local_state"):
        for rel, h in m[sec].items():
            if sha_file(root / rel) != h:
                return False
    return True


def restore(bk, target):
    """A restore is a new member: fresh identity, no credentials, a receipt naming the source."""
    bk, target = Path(bk), Path(target)
    m = json.loads((bk / "backup-manifest.json").read_text())
    for sec in ("user_data", "local_state"):
        for rel in m[sec]:
            d = target / rel
            d.parent.mkdir(parents=True, exist_ok=True)
            if HAS_CLONE:
                clonefile(bk / rel, d)
            else:
                shutil.copyfile(bk / rel, d)
    (target / ".plainkeep/member.json").write_text(json.dumps({"member": str(uuid.uuid4())}))
    (target / ".plainkeep/restore-receipt.json").write_text(json.dumps(
        {"restored_from_member": m["source_member"], "ops": m["ops"], "head": m["head"]}))
    return m


def check_generation(root):
    """One generation: rows, files and log agree; the chain verifies; device op count matches."""
    root = Path(root)
    c = sqlite3.connect(root / ".plainkeep/vault.sqlite")
    rows = {r[0]: (r[1], r[2]) for r in c.execute("SELECT id, path, hash FROM rows")}
    integrity = c.execute("PRAGMA integrity_check").fetchone()[0]
    c.close()
    bad = []
    for rid, (path, h) in rows.items():
        f = root / path
        if not f.exists() or sha_file(f) != h:
            bad.append(rid)
    extra = [p.name for p in (root / "tasks").iterdir() if f"tasks/{p.name}" not in {v[0] for v in rows.values()}]
    logs = list((root / "plainkeep/log").iterdir()) if (root / "plainkeep/log").exists() else []
    last, prev, n_ops, chain_ok = {}, "", 0, True
    for d in logs:
        ck = d / "ckpt.json"
        if ck.exists():
            s = json.loads(ck.read_text())
            last.update({k: tuple(v) for k, v in s["last"].items()})
            prev, n_ops = s["head"], s["upto"]
        for p in sorted(x for x in d.iterdir() if x.name.endswith(".seg")):
            b = p.read_bytes()
            o = json.loads(b)
            chain_ok &= o["prev"] == prev and o["op"] == n_ops + 1
            prev, n_ops = sha(b), o["op"]
            last[o["id"]] = (o["path"], o["hash"])
    log_bad = [rid for rid in rows if rid in last and last[rid] != rows[rid]]
    dev = json.loads((root / ".plainkeep/device.json").read_text())
    ok = not bad and not extra and not log_bad and chain_ok and dev["ops"] == n_ops and integrity == "ok"
    return {"consistent": ok, "file_row_mismatch": len(bad), "extra_files": len(extra), "log_row_mismatch": len(log_bad),
            "chain_ok": chain_ok, "device_vs_log": dev["ops"] - n_ops, "integrity": integrity}


# ============================================================================ writers
def engine_writer(eng, stop, seed, pause=0.0004, maint=True):
    rng = random.Random(seed)
    c = eng.db()
    ids = [r[0] for r in c.execute("SELECT id FROM rows")]
    k = 0
    while not stop.is_set():
        try:
            eng.op(c, rng.choice(ids))
        except (FileNotFoundError, FileExistsError, sqlite3.OperationalError):
            pass
        k += 1
        if maint and k % 20 == 0:
            eng.release_custody()
            eng.compact()
        time.sleep(pause)
    c.close()


def external_writer(eng, stop, seed, kinds=("inplace", "rename", "append"), pause=0.002):
    """Writes the engine does not make: an editor's in-place same-size edit with the mtime restored,
    a rename (Finder), an append (a sync tool, a script)."""
    rng = random.Random(seed)
    counts = {k: 0 for k in kinds}
    while not stop.is_set():
        files = [p for p in (eng.root / "tasks").iterdir() if ".pk-tmp" not in p.name]
        if not files:
            continue
        f = rng.choice(files)
        kind = rng.choice(kinds)
        try:
            if kind == "inplace":
                st = os.stat(f)
                b = f.read_bytes()
                i = b.find(b"note: ") + 6
                if i < 6:
                    continue
                with open(f, "r+b") as fh:
                    fh.seek(i)
                    fh.write(f"{rng.randrange(10**8):08d}".encode())
                os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))
            elif kind == "rename":
                n = f.name[:-3]
                new = f.with_name((n[:-1] if n.endswith("~") else n + "~") + ".md")
                if new.exists():
                    continue
                os.rename(f, new)
            else:
                with open(f, "ab") as fh:
                    fh.write(f"appended {rng.randrange(10**6)}\n".encode())
            counts[kind] += 1
        except (FileNotFoundError, ValueError):
            pass
        time.sleep(pause * rng.random() * 2)
    return counts


def trials(base, n, mode="clone", verify="hash", ext_pause=0.02, kinds=("inplace", "rename", "append"),
           records=40, honour_pins=True, attempts=5, engine_pause=0.0004, seed=1, reuse=True):
    """Backups under an engine writer and an adversarial external writer. Each backup is restored and
    checked: consistent, failed loudly, or silently inconsistent (reported success, restore disagrees)."""
    base = Path(base)
    eng = Engine(base / "vault", records)
    eng.verify_mode = verify
    eng.honour_pins = honour_pins
    stop = threading.Event()
    ext = {}
    th = [threading.Thread(target=engine_writer, args=(eng, stop, seed, engine_pause)),
          threading.Thread(target=lambda: ext.update(external_writer(eng, stop, seed + 1, kinds, ext_pause)))]
    out = {"consistent": 0, "loud_failure": 0, "silent_inconsistent": 0, "attempts": [], "lock_ms": [],
           "manifest_ok": 0, "fresh_identity": 0, "credentials_restored": 0}
    for t in th:
        t.start()
    try:
        time.sleep(0.1)
        for k in range(n):
            bk, rs = base / f"b{k}", base / f"r{k}"
            try:
                r = backup(eng, bk, mode=mode, attempts=attempts, reuse=reuse)
            except BackupFailed:
                out["loud_failure"] += 1
                continue
            out["attempts"].append(r["attempts"])
            out["lock_ms"].append(r["lock_ms"])
            out["manifest_ok"] += verify_manifest(bk)
            restore(bk, rs)
            g = check_generation(rs)
            if g["consistent"]:
                out["consistent"] += 1
            else:
                out["silent_inconsistent"] += 1
            src_m = json.loads((eng.root / ".plainkeep/member.json").read_text())["member"]
            out["fresh_identity"] += json.loads((rs / ".plainkeep/member.json").read_text())["member"] != src_m
            out["credentials_restored"] += (rs / ".plainkeep/credentials.json").exists()
    finally:
        stop.set()
        for t in th:
            t.join()
    a, l = out.pop("attempts"), out.pop("lock_ms")
    out["mean_attempts"] = round(sum(a) / len(a), 2) if a else None
    out["lock_ms_median"] = round(sorted(l)[len(l) // 2], 2) if l else None
    out["lock_ms_max"] = round(max(l), 2) if l else None
    out["external_writes"] = sum(ext.values())
    out["engine_ops"] = eng.ops
    out["held"] = {"custody_release": eng.stats["release_held"], "compaction": eng.stats["compaction_held"]}
    return out
