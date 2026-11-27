"""Backup as a transition with no mapping: one epoch and one inventory over files, rows, the log and
the device state, so a restore recovers one consistent generation.

A small engine writes under one writer lock. Each operation bumps one record's counter in all four
places: a new immutable log segment, the row in .plainkeep/vault.sqlite (WAL), the record's file
(replaced through custody, R2) and .plainkeep/device.json (the op count).

pin():   under the writer lock, only cheap work: the epoch (op count), the log head, a SQLite snapshot
         (online backup API into a temp file: consistent because no writer holds the lock), the device
         state bytes, and each file's signature (inode, size, mtime_ns). No hashing under the lock.
copy():  outside the lock. A file whose signature changed since the pin is found in custody by its
         inode (a replace renames the old inode into custody), so the pinned bytes are still there.
         Custody release is held while a pin exists.
"""
import hashlib
import json
import os
import random
import shutil
import sqlite3
import threading
import time
from pathlib import Path

import pkt


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Engine:
    def __init__(self, root, n_records=40):
        self.root = Path(root)
        self.lock = threading.Lock()
        self.pins = 0
        self.custody = self.root / ".plainkeep/engine/custody"
        self.ops = 0
        self.released = 0
        self.honour_pins = True
        self.keep = 50
        self.release_every = 25
        if not (self.root / ".plainkeep/device.json").exists():
            self._init(n_records)
        else:
            self.ops = json.loads((self.root / ".plainkeep/device.json").read_text())["ops"]

    def db(self):
        c = sqlite3.connect(self.root / ".plainkeep/vault.sqlite", isolation_level=None, timeout=30)
        c.execute("PRAGMA journal_mode=WAL")
        return c

    def _init(self, n):
        (self.root / "tasks").mkdir(parents=True)
        (self.root / "plainkeep/log/laptop").mkdir(parents=True)
        (self.root / ".plainkeep").mkdir(parents=True, exist_ok=True)
        c = self.db()
        c.execute("CREATE TABLE rows(id TEXT PRIMARY KEY, counter INTEGER NOT NULL)")
        for i in range(n):
            rid = f"t{i:03d}"
            c.execute("INSERT INTO rows VALUES(?, 0)", (rid,))
            (self.root / f"tasks/{rid}.md").write_text(f"---\nid: {rid}\ncounter: 0\n---\nbody\n")
        c.close()
        self._device()

    def _device(self):
        p = self.root / ".plainkeep/device.json"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps({"ops": self.ops}))
        os.replace(tmp, p)

    def op(self, c, rid):
        with self.lock:
            self.ops += 1
            n = self.ops
            cnt = c.execute("SELECT counter FROM rows WHERE id=?", (rid,)).fetchone()[0] + 1
            seg = self.root / f"plainkeep/log/laptop/{n:08d}.seg"
            pkt.create_noreplace(seg, json.dumps({"op": n, "id": rid, "counter": cnt}))
            c.execute("UPDATE rows SET counter=? WHERE id=?", (cnt, rid))
            f = self.root / f"tasks/{rid}.md"
            cdir = self.custody / f"op{n:08d}"
            cdir.mkdir(parents=True)
            os.rename(f, cdir / f"{rid}.md")                  # custody keeps the displaced inode
            pkt.create_noreplace(f, f"---\nid: {rid}\ncounter: {cnt}\n---\nbody\n")
            self._device()

    def release_custody(self, keep=50):
        """Retention: keep the newest `keep` custody entries; never release while a backup pin exists."""
        with self.lock:
            if self.pins and self.honour_pins:
                return 0
            items = sorted(self.custody.iterdir()) if self.custody.exists() else []
            n = 0
            for d in items[:-keep] if keep else items:
                shutil.rmtree(d)
                n += 1
            self.released += n
            return n


def writer(eng, stop, seed, pause=0.0):
    rng = random.Random(seed)
    c = eng.db()
    ids = [r[0] for r in c.execute("SELECT id FROM rows")]
    k = 0
    while not stop.is_set():
        eng.op(c, rng.choice(ids))
        k += 1
        if k % eng.release_every == 0:
            eng.release_custody(eng.keep)
        if pause:
            time.sleep(pause)
    c.close()


# ------------------------------------------------------------------ naive: file copy + SQLite online backup at different instants
def naive_backup(eng, out, gap=0.003):
    out = Path(out)
    for sub in ("tasks", "plainkeep/log/laptop"):        # like cp -R / rsync: whatever is there while it walks
        (out / sub).mkdir(parents=True)
        for p in sorted((eng.root / sub).iterdir()):
            if ".pk-tmp" in p.name:
                continue
            try:
                (out / sub / p.name).write_bytes(p.read_bytes())
            except FileNotFoundError:
                pass
    (out / ".plainkeep").mkdir(parents=True)
    time.sleep(gap)
    src = eng.db()
    dst = sqlite3.connect(out / ".plainkeep/vault.sqlite")
    src.backup(dst)                                       # a consistent SQLite snapshot, of a later instant
    dst.close()
    src.close()
    time.sleep(gap)
    shutil.copy2(eng.root / ".plainkeep/device.json", out / ".plainkeep/device.json")


# ------------------------------------------------------------------ R3: backup transition
def pin(eng, tmpdir):
    t0 = time.perf_counter()
    with eng.lock:
        eng.pins += 1
        epoch = eng.ops
        log = sorted(p.name for p in (eng.root / "plainkeep/log/laptop").iterdir() if p.name.endswith(".seg") and ".pk-tmp" not in p.name)
        snap = Path(tmpdir) / "vault.sqlite"
        src = eng.db()
        dst = sqlite3.connect(snap)
        src.backup(dst)
        dst.close()
        src.close()
        device = (eng.root / ".plainkeep/device.json").read_bytes()
        files = {}
        for p in sorted((eng.root / "tasks").iterdir()):
            if ".pk-tmp" in p.name:
                continue
            st = os.stat(p)
            files[f"tasks/{p.name}"] = [st.st_ino, st.st_size, st.st_mtime_ns]
    held = time.perf_counter() - t0
    return {"epoch": epoch, "log": log, "snap": str(snap), "device": device, "files": files, "lock_ms": held * 1000}


def _find_in_custody(eng, ino):
    for d in sorted(eng.custody.iterdir()):
        for f in d.iterdir():
            if os.stat(f).st_ino == ino:
                return f
    return None


def copy_pinned(eng, p, out):
    out = Path(out)
    (out / ".plainkeep").mkdir(parents=True)
    inv, from_custody = {}, 0
    try:
        for rel, sig in p["files"].items():
            dst = out / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            src = eng.root / rel
            data = None
            try:
                with open(src, "rb") as f:                # the descriptor pins one inode; check it is the pinned one
                    st = os.fstat(f.fileno())
                    if [st.st_ino, st.st_size, st.st_mtime_ns] == sig:
                        data = f.read()
            except FileNotFoundError:
                pass                                      # replaced: the pinned inode is in custody now
            if data is None:
                c = _find_in_custody(eng, sig[0])
                if c is None:
                    raise RuntimeError(f"pinned bytes of {rel} not found (custody released under a pin?)")
                data = c.read_bytes()
                from_custody += 1
            dst.write_bytes(data)
            inv[rel] = sha(data)
        (out / "plainkeep/log/laptop").mkdir(parents=True)
        for name in p["log"]:
            b = (eng.root / "plainkeep/log/laptop" / name).read_bytes()   # immutable segments
            (out / "plainkeep/log/laptop" / name).write_bytes(b)
            inv[f"plainkeep/log/laptop/{name}"] = sha(b)
        shutil.copy2(p["snap"], out / ".plainkeep/vault.sqlite")
        inv[".plainkeep/vault.sqlite"] = sha((out / ".plainkeep/vault.sqlite").read_bytes())
        (out / ".plainkeep/device.json").write_bytes(p["device"])
        inv[".plainkeep/device.json"] = sha(p["device"])
        manifest = "".join(f"{h}  {r}\n" for r, h in sorted(inv.items()))
        (out / "manifest-sha256.txt").write_text(manifest)
        (out / "backup.json").write_text(json.dumps({"epoch": p["epoch"], "objects": len(inv)}))
    finally:
        with eng.lock:
            eng.pins -= 1
    return {"objects": len(inv), "from_custody": from_custody}


def r3_backup(eng, out, tmpdir):
    p = pin(eng, tmpdir)
    r = copy_pinned(eng, p, out)
    r["lock_ms"] = p["lock_ms"]
    r["epoch"] = p["epoch"]
    return r


# ------------------------------------------------------------------ restore check: one generation?
def check_generation(root):
    root = Path(root)
    c = sqlite3.connect(root / ".plainkeep/vault.sqlite")
    rows = dict(c.execute("SELECT id, counter FROM rows"))
    c.close()
    files = {}
    for p in (root / "tasks").iterdir():
        t = p.read_text()
        files[p.stem] = int(t.split("counter: ")[1].split("\n")[0])
    log_last, n_ops = {}, 0
    for p in sorted((root / "plainkeep/log/laptop").iterdir()):
        if ".pk-tmp" in p.name:
            continue
        o = json.loads(p.read_text())
        log_last[o["id"]] = o["counter"]
        n_ops = max(n_ops, o["op"])
    nseg = len(list((root / "plainkeep/log/laptop").iterdir()))
    dev = json.loads((root / ".plainkeep/device.json").read_text())["ops"]
    bad = [r for r in rows if not (rows[r] == files.get(r) == log_last.get(r, 0))]
    gaps = nseg != n_ops
    return {"records": len(rows), "inconsistent_records": len(bad), "device_vs_log": dev - n_ops, "log_gaps": gaps,
            "consistent": not bad and dev == n_ops and not gaps}


def verify_manifest(root):
    root = Path(root)
    for line in (root / "manifest-sha256.txt").read_text().splitlines():
        h, rel = line.split("  ", 1)
        if sha((root / rel).read_bytes()) != h:
            return False
    return True
