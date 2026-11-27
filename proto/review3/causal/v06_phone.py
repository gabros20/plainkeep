"""D5 prototype: the phone persistence protocol, modelled over a fault-injecting file system.

Layout (one shared exchange folder, one private folder per device):
  sync/<dev>/seg-<start>-<end>-<hash8>.pkj   segment: JSON lines + trailer {"count","sha256"}
  sync/<dev>/snap-<gen>.pkj                  snapshot: JSON lines + trailer {"count","sha256","vv","gen"}
  sync/<dev>/ack.json                        {"vv": {...}, "snaps": {<owner>: <gen incorporated>}}
  local/<dev>/image.json                     the local database image (a cache: never authoritative)

States: fresh -> bootstrapping -> ready <-> compacting.
The model state is last-writer-wins per record id (stamp = (lamport, device)); Part 1 covers real merge.
A change counter per device orders segments; segments apply only in contiguous order per device.
"""
import hashlib
import json
import re

SEG_RE = re.compile(r"^seg-(\d+)-(\d+)-([0-9a-f]{8})\.pkj$")
SNAP_RE = re.compile(r"^snap-(\d+)\.pkj$")


class Killed(Exception):
    pass


def sha(t):
    return hashlib.sha256(t.encode()).hexdigest()


class FS:
    """Files are byte buffers. Un-fsynced data may be cut at a random point by a crash (power-loss model).
    Every mutating call is one numbered step; the process can be killed before any step."""

    def __init__(self, seed=0):
        import random
        self.files, self.synced, self.steps = {}, {}, 0
        self.kill_at = set()
        self.rng = random.Random(seed)
        self.silent = False
        self.on_kill = None
        self.audit_delete = None
        self.audit_rename = None
        self.vis = lambda viewer, path: True
        self.kills = 0
        self.record = None

    def _step(self, what):
        if self.silent:
            return
        self.steps += 1
        if self.record is not None:
            self.record.append(what)
        if self.steps in self.kill_at:
            self.kills += 1
            self._crash()
            raise Killed(what)

    def _crash(self):
        if self.on_kill:
            self.silent = True
            try:
                self.on_kill(self)          # peers read the page cache before power is lost
            finally:
                self.silent = False
        for p, b in self.files.items():
            if not self.synced.get(p, True):
                del b[self.rng.randint(0, len(b)):]
                self.synced[p] = True

    def append(self, p, data):
        self._step(("append", p, b'"count"' in bytes(data)))
        self.files.setdefault(p, bytearray()).extend(data)
        self.synced[p] = False

    def fsync(self, p):
        self._step(("fsync", p))
        if p in self.files:
            self.synced[p] = True

    def rename(self, a, b):
        self._step(("rename", a, b))
        self.files[b] = self.files.pop(a)
        self.synced[b] = self.synced.pop(a, True)
        if self.audit_rename:
            self.audit_rename(b)

    def delete(self, p):
        self._step(("delete", p))
        if self.audit_delete and not self.silent:
            self.audit_delete(self, p)
        self.files.pop(p, None)
        self.synced.pop(p, None)

    def read(self, p):
        return bytes(self.files[p]) if p in self.files else None

    def ls(self, prefix):
        return sorted(p[len(prefix):] for p in self.files if p.startswith(prefix) and "/" not in p[len(prefix):])

    def devices(self):
        return sorted({p.split("/")[1] for p in self.files if p.startswith("sync/")})


def parse(data):
    """-> (items, trailer) or None. A file without a whole, matching trailer is not valid."""
    if data is None:
        return None
    try:
        text = data.decode()
    except UnicodeDecodeError:
        return None
    if not text.endswith("\n"):
        return None
    ls = text[:-1].split("\n")
    try:
        tr = json.loads(ls[-1])
        body = ls[:-1]
        items = [json.loads(x) for x in body]
    except ValueError:
        return None
    if not isinstance(tr, dict) or tr.get("count") != len(body) or tr.get("sha256") != sha("\n".join(body)):
        return None
    return items, tr


LEGAL = {("fresh", "bootstrapping"), ("bootstrapping", "ready"), ("bootstrapping", "compacting"),
         ("ready", "compacting"), ("compacting", "ready")}


class Device:
    def __init__(self, fs, name, durable=True, threshold=3):
        self.fs, self.name, self.durable, self.threshold = fs, name, durable, threshold
        self.mode, self.trail = "fresh", ["fresh"]
        self.state, self.vv, self.lamport = {}, {}, 0
        self.last_ack = None

    # ---- helpers
    def _go(self, m):
        assert (self.mode, m) in LEGAL, (self.mode, m)
        self.mode = m
        self.trail.append(m)

    @property
    def dir(self):
        return f"sync/{self.name}/"

    def _vis(self, d, fname):
        return d == self.name or self.fs.vis(self.name, f"sync/{d}/{fname}")

    def _apply(self, c):
        st = tuple(c["stamp"])
        self.lamport = max(self.lamport, st[0])
        cur = self.state.get(c["rid"])
        if cur is None or st > cur[0]:
            self.state[c["rid"]] = (st, c["value"])

    def _put(self, path, lines, trailer):
        tmp = path + ".tmp"
        for ln in lines:
            self.fs.append(tmp, (ln + "\n").encode())
        self.fs.append(tmp, (json.dumps(trailer, sort_keys=True) + "\n").encode())
        self.fs.fsync(tmp)
        self.fs.rename(tmp, path)

    def _items(self):
        return [json.dumps({"rid": r, "stamp": list(s), "value": v}, sort_keys=True) for r, (s, v) in sorted(self.state.items())]

    # ---- bootstrap (fresh -> bootstrapping -> ready)
    def bootstrap(self, scope="all", readonly=False):
        self._go("bootstrapping")
        fs = self.fs
        if not readonly:
            if f"sync/{self.name}/ack.json" not in fs.files:
                fs.append(self.dir + "ack.json.tmp", json.dumps({"vv": {}, "snaps": {}}).encode())
                fs.fsync(self.dir + "ack.json.tmp")
                fs.rename(self.dir + "ack.json.tmp", self.dir + "ack.json")
            for n in fs.ls(self.dir):
                p = self.dir + n
                if n.endswith(".tmp") or n.endswith(".part"):
                    fs.delete(p)
                elif SEG_RE.match(n) and parse(fs.read(p)) is None:
                    fs.delete(p)                     # own torn segment: never acknowledged, never trusted
            for n in fs.ls(f"local/{self.name}/"):
                if n.endswith(".tmp"):
                    fs.delete(f"local/{self.name}/{n}")
        self._load_image()
        self._load_snapshots(scope)
        self._replay(scope)
        if not readonly:
            self._go("compacting" if self._compaction_pending() else "ready")
        else:
            self._go("ready")
        return self

    def _load_image(self):
        r = parse(self.fs.read(f"local/{self.name}/image.json"))
        if r:
            items, tr = r
            for c in items:
                self._apply(c)
            for d, n in tr["vv"].items():
                self.vv[d] = max(self.vv.get(d, 0), n)
            self.lamport = max(self.lamport, tr.get("lamport", 0))

    def _snaps(self, d):
        """[(gen, items, trailer)] valid snapshots of device d, newest first."""
        out = []
        for n in self.fs.ls(f"sync/{d}/"):
            m = SNAP_RE.match(n)
            if m and self._vis(d, n):
                r = parse(self.fs.read(f"sync/{d}/{n}"))
                if r:
                    out.append((int(m.group(1)), r[0], r[1]))
        return sorted(out, key=lambda x: -x[0])

    def _load_snapshots(self, scope="all"):
        for d in ([self.name] if scope == "own" else self.fs.devices()):
            sn = self._snaps(d)
            if sn:
                _, items, tr = sn[0]
                if any(n > self.vv.get(x, 0) for x, n in tr["vv"].items()):
                    for c in items:
                        self._apply(c)
                    for x, n in tr["vv"].items():
                        self.vv[x] = max(self.vv.get(x, 0), n)

    def _segs(self, d):
        out = []
        for n in self.fs.ls(f"sync/{d}/"):
            m = SEG_RE.match(n)
            if m and self._vis(d, n):
                out.append((int(m.group(1)), int(m.group(2)), n))
        return sorted(out)

    def _replay(self, scope="all"):
        dirs = [self.name] if scope == "own" else self.fs.devices()
        progress = True
        while progress:
            progress = False
            for d in dirs:
                for s, e, n in self._segs(d):
                    if e <= self.vv.get(d, 0) or s != self.vv.get(d, 0) + 1:
                        continue
                    r = parse(self.fs.read(f"sync/{d}/{n}"))
                    if not r:
                        continue                      # torn or incomplete: ignored until whole
                    for c in r[0]:
                        self._apply(c)
                    self.vv[d] = e
                    progress = True
        return progress

    # ---- save (locally durable == segment published whole)
    def save(self, rid, value):
        assert self.mode in ("ready", "compacting"), self.mode
        self.lamport += 1
        c = {"rid": rid, "stamp": [self.lamport, self.name], "value": value}
        line = json.dumps(c, sort_keys=True)
        seq = self.vv.get(self.name, 0) + 1
        name = f"seg-{seq:06d}-{seq:06d}-{sha(line)[:8]}.pkj"
        tr = json.dumps({"count": 1, "sha256": sha(line)}, sort_keys=True)
        path = self.dir + name
        if self.durable:
            part = path + ".part"
            self.fs.append(part, (line + "\n").encode())
            self.fs.append(part, (tr + "\n").encode())
            self.fs.fsync(part)
            self.fs.rename(part, path)               # visible to peers only once whole and durable
        else:
            self.fs.append(path, (line + "\n").encode())
            self.fs.append(path, (tr + "\n").encode())
            self.fs.fsync(path)
        self._apply(c)
        self.vv[self.name] = seq
        return tuple(c["stamp"])                     # acknowledged: locally durable

    # ---- exchange
    def sync(self):
        self._load_snapshots("all")
        self._replay("all")
        self._ack()

    def _ack(self):
        snaps = {}
        for d in self.fs.devices():
            if d == self.name:
                continue
            sn = self._snaps(d)
            if sn and all(self.vv.get(x, 0) >= n for x, n in sn[0][2]["vv"].items()):
                snaps[d] = sn[0][0]
        ack = {"vv": dict(self.vv), "snaps": snaps}
        if ack != self.last_ack:
            p = self.dir + "ack.json"
            self.fs.append(p + ".tmp", json.dumps(ack, sort_keys=True).encode())
            self.fs.fsync(p + ".tmp")
            self.fs.rename(p + ".tmp", p)
            self.last_ack = ack

    def checkpoint(self):
        """Persist the local image. A cache only: nothing else depends on it."""
        self._put(f"local/{self.name}/image.json", self._items(),
                  {"count": len(self.state), "sha256": sha("\n".join(self._items())), "vv": dict(self.vv), "lamport": self.lamport})

    # ---- compaction
    def own_segments(self):
        return [x for x in self._segs(self.name) if parse(self.fs.read(f"sync/{self.name}/{x[2]}"))]

    def _compaction_pending(self):
        sn = self._snaps(self.name)
        if not sn:
            return False
        newest_vv = sn[0][2]["vv"].get(self.name, 0)
        return len(sn) > 1 or any(e <= newest_vv for _, e, _ in self.own_segments())

    def compact(self, force=False):
        """ready: publish a snapshot; compacting: remove old segments once every known replica acked it."""
        if self.mode == "ready":
            if not (force or len(self.own_segments()) >= self.threshold):
                return
            sn = self._snaps(self.name)
            gen = (sn[0][0] + 1) if sn else 1
            items = self._items()
            tr = {"count": len(items), "sha256": sha("\n".join(items)), "vv": dict(self.vv), "gen": gen}
            path = f"{self.dir}snap-{gen}.pkj"
            self._put(path, items, tr)
            if parse(self.fs.read(path)) is None:       # read back and verify before relying on it
                self.fs.delete(path)
                return
            self._go("compacting")
        elif self.mode == "compacting":
            self._finalise()

    def _acked_by_all(self, gen):
        for d in self.fs.devices():
            if d == self.name:
                continue
            raw = self.fs.read(f"sync/{d}/ack.json")
            try:
                ok = json.loads(raw)["snaps"].get(self.name, 0) >= gen
            except (TypeError, ValueError, KeyError):
                ok = False
            if not ok or not self.fs.vis(self.name, f"sync/{d}/ack.json"):
                return False
        return True

    def _finalise(self):
        sn = self._snaps(self.name)
        if not sn:
            self._go("ready")
            return
        gen, _, tr = sn[0]
        if not self._acked_by_all(gen):
            return
        for s, e, n in self.own_segments():
            if e <= tr["vv"].get(self.name, 0):
                self.fs.delete(self.dir + n)
        for g, _, _ in sn[1:]:
            self.fs.delete(f"{self.dir}snap-{g}.pkj")
        self._go("ready")

    def tick(self):
        self.sync()
        self.compact()
