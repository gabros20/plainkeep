"""R4: the phone's guarantees, modelled over a fault-injecting file system.

Shared exchange folder (carried by a file-sync service, here: one file system with per-reader visibility):
  log/<member>/<seq>.seg              immutable segment, hash-chained (causal.seg_text)
  log/<member>/ack.json               {"seen": {member: seq}, "snap": {owner: gen}, "aliases_ok": [...]}
  snap/<member>/<gen>/c<i>, manifest.json   chunked snapshot, manifest written last
Device-private (never synced):
  local/<device>/img/<gen>/c<i>, manifest.json   the loaded image, chunked, with coverage
  local/<device>/member.json          this device's current member id

Rules under test (R4): chunks of at most CHUNK bytes; loaded image = local image + EVERY retained op
outside its coverage; four save states (written, durable, received, covered); explicit membership with
retire and rejoin-as-new-member; causal context (Store) instead of last-writer-wins.
"""
import json
import random

from causal import ALIVE, TOMB, Store, canon, dot_member, dot_n, ranges, seg_parse, seg_text, sha

CHUNK = 64            # small, so images have many chunks (the design: 4 MB)


class Killed(Exception):
    pass


class FS:
    def __init__(self):
        self.files = {}           # path -> [text, ctime, writer]
        self.unsynced = set()
        self.clock = 0
        self.offline = {}         # reader -> time it went offline (sees nothing newer from others)

    def visible(self, reader, path):
        f = self.files.get(path)
        if f is None:
            return False
        since = self.offline.get(reader)
        return since is None or f[2] == reader or f[1] <= since

    def read(self, reader, path):
        return self.files[path][0] if self.visible(reader, path) else None

    def ls(self, reader, prefix):
        return sorted(p for p in self.files if p.startswith(prefix) and self.visible(reader, p))


class Proc:
    """One process's handle on the file system. Every mutation is a numbered write point; the process
    can be killed before any of them. power=True also loses data that was not flushed."""

    def __init__(self, fs, who, kill_at=None, power=False, rng=None):
        self.fs, self.who, self.kill_at, self.power = fs, who, kill_at, power
        self.steps = 0
        self.rng = rng or random.Random(0)
        self.points = []

    def _step(self, what):
        self.steps += 1
        self.points.append(what)
        if self.kill_at is not None and self.steps == self.kill_at:
            if self.power:
                for p in list(self.fs.unsynced):
                    if p in self.fs.files and self.fs.files[p][2] == self.who:
                        t = self.fs.files[p][0]
                        self.fs.files[p][0] = t[:self.rng.randint(0, len(t))]
                self.fs.unsynced = {p for p in self.fs.unsynced if self.fs.files.get(p, [0, 0, None])[2] != self.who}
            raise Killed(what)

    def put(self, path, text, flush):
        """Written aside (path.part), optionally flushed, renamed into place."""
        fs = self.fs
        part = path + ".part"
        self._step(("write-half", path))
        fs.clock += 1
        fs.files[part] = [text[:len(text) // 2], fs.clock, self.who]
        fs.unsynced.add(part)
        self._step(("write-rest", path))
        fs.files[part][0] = text
        if flush:
            self._step(("fsync", path))
            fs.unsynced.discard(part)
        self._step(("rename", path))
        fs.files[path] = fs.files.pop(part)
        fs.files[path][1] = fs.clock
        if part in fs.unsynced:
            fs.unsynced.discard(part)
            fs.unsynced.add(path)

    def delete(self, path):
        self._step(("delete", path))
        self.fs.files.pop(path, None)
        self.fs.unsynced.discard(path)


class Device:
    def __init__(self, fs, device, flush, proc=None):
        self.fs, self.device, self.flush = fs, device, flush
        self.proc = proc or Proc(fs, device)
        self.store = Store()
        self.applied = {}
        self.seq, self.head, self.n = 0, "", 0
        self.member = None
        self.img_gen = self.snap_gen = 0
        self.mode = "fresh"
        self.saves = {}          # dot -> (member, seq) of the segment that holds it
        self.loaded_from = None

    # ------------------------------------------------------------ io
    def rd(self, p):
        return self.fs.read(self.device, p)

    def own_dir(self):
        return f"log/{self.member}/"

    # ------------------------------------------------------------ chunked images
    def write_chunked(self, base, ops, extra):
        data = canon(sorted(ops, key=lambda o: o["dot"]))
        chunks = [data[i:i + CHUNK] for i in range(0, len(data), CHUNK)] or [""]
        for i, c in enumerate(chunks):
            self.proc.put(f"{base}c{i:04d}", c, self.flush)
        cover = {}
        for o in ops:
            cover.setdefault(dot_member(o["dot"]), set()).add(dot_n(o["dot"]))
        man = dict(extra, chunks=[sha(c) for c in chunks], sha256=sha(data),
                   cover={m: ranges(v) for m, v in cover.items()}, heads={m: list(v) for m, v in self.applied.items()})
        self.proc.put(base + "manifest.json", canon(man), self.flush)    # the manifest last
        return man

    def read_chunked(self, base):
        try:
            man = json.loads(self.rd(base + "manifest.json") or "")
        except ValueError:
            return None
        parts = [self.rd(f"{base}c{i:04d}") for i in range(len(man["chunks"]))]
        if any(p is None or sha(p) != h for p, h in zip(parts, man["chunks"])):
            return None
        data = "".join(parts)
        if sha(data) != man["sha256"]:
            return None
        return man, json.loads(data)

    # ------------------------------------------------------------ bootstrap: the loaded image
    def bootstrap(self):
        self.mode = "bootstrapping"
        fs = self.fs
        try:
            self.member = json.loads(self.rd(f"local/{self.device}/member.json") or "")["member"]
        except ValueError:
            self.member = None
        for p in fs.ls(self.device, f"local/{self.device}/"):
            if p.endswith(".part"):
                self.proc.delete(p)
        if self.member:
            for p in fs.ls(self.device, self.own_dir()):
                if p.endswith(".part"):
                    self.proc.delete(p)
        imgs = sorted({int(p.split("/")[3]) for p in fs.ls(self.device, f"local/{self.device}/img/")}, reverse=True)
        for g in imgs:                                  # newest verified local image
            r = self.read_chunked(f"local/{self.device}/img/{g:06d}/")
            if r:
                man, ops = r
                for o in ops:
                    self.store.add(o)
                for m, (s, h) in man["heads"].items():
                    self.applied[m] = [s, h]
                self.img_gen = g
                self.loaded_from = g
                break
        self.load_snapshots()
        self.ingest()                                    # every retained op outside the coverage
        if self.member:
            self.seq, self.head = self.applied.get(self.member, [0, ""])
        if self.member and self.amend_new_member_after_loss and self.log_regressed():
            self.new_member()                            # never continue a log that lost written segments
            self.regressions = getattr(self, "regressions", 0) + 1
        elif not self.member or self.member in self.store.retired:
            self.new_member()
        elif self.member not in {self.store.ops[x]["member"] for x in self.store.by_rid.get("@m", ())
                                 if self.store.ops[x]["kind"] == "join"}:
            self.publish([self.op("@m", "join", {}, {}, member=self.member, device=self.device, cx="main")])
        self.mode = "ready"
        return self

    amend_new_member_after_loss = True

    def log_regressed(self):
        """Own log shorter than what was written: a torn or missing own segment, or a peer that acknowledged
        more of this member than this device can read."""
        own = [p for p in self.fs.ls(self.device, self.own_dir()) if p.endswith(".seg")]
        if any(int(p.rsplit("/", 1)[1][:6]) > self.seq for p in own):
            return True
        for m, a in self.acks().items():
            if a and m != self.member and a["seen"].get(self.member, 0) > self.seq:
                return True
        return False

    def new_member(self):
        known = {self.store.ops[x]["member"] for x in self.store.by_rid.get("@m", ())} | {self.member or ""}
        known |= {p.split("/")[1] for p in self.fs.ls(self.device, "log/")}
        nums = [int(m[len(self.device):]) for m in known if m.startswith(self.device) and m[len(self.device):].isdigit()]
        k = max(nums, default=0) + 1
        old = self.member
        self.member = f"{self.device}{k}"
        self.seq, self.head = 0, ""
        self.proc.put(f"local/{self.device}/member.json", canon({"member": self.member}), self.flush)
        ops = [self.op("@m", "join", {}, {}, member=self.member, device=self.device, cx="main")]
        mine = {self.store.ops[x]["member"] for x in self.store.by_rid.get("@m", ())
                if self.store.ops[x]["kind"] == "join" and self.store.ops[x].get("device") == self.device}
        for m in sorted((mine | ({old} if old else set())) - set(self.store.retired) - {self.member}):
            ops.append(self.op("@m", "retire", {}, {}, member=m, upto=self.store.maxn.get(m, 0)))
        self.publish(ops)

    def load_snapshots(self):
        for owner in sorted({p.split("/")[1] for p in self.fs.ls(self.device, "snap/")}):
            gens = sorted({int(p.split("/")[2]) for p in self.fs.ls(self.device, f"snap/{owner}/")}, reverse=True)
            for g in gens:
                r = self.read_chunked(f"snap/{owner}/{g:06d}/")
                if r:
                    man, ops = r
                    if any(s > self.applied.get(m, [0, ""])[0] for m, (s, _) in man["heads"].items()):
                        for o in ops:
                            self.store.add(o)
                        for m, (s, h) in man["heads"].items():
                            if s > self.applied.get(m, [0, ""])[0]:
                                self.applied[m] = [s, h]
                    break

    def ingest(self):
        progress = True
        while progress:
            progress = False
            for m in sorted({p.split("/")[1] for p in self.fs.ls(self.device, "log/")}):
                seq, hh = self.applied.get(m, [0, ""])
                t = self.rd(f"log/{m}/{seq + 1:06d}.seg")
                sg = seg_parse(t)
                if sg is None or sg["prev"] != hh:
                    continue
                for o in sg["ops"]:
                    self.store.add(o)
                self.applied[m] = [seq + 1, sha(t)]
                progress = True

    # ------------------------------------------------------------ writes
    def op(self, rid, kind, w, ctx, **kw):
        self.n = max(self.n, self.store.maxn.get(self.member, 0)) + 1
        dot = f"{self.member}:{self.n}"
        depth = {r: 1 + max([self.store.ops[c]["depth"].get(r, 0) for c in ctx.get(r, ()) if c in self.store.ops],
                            default=0) for r in w}
        o = {"dot": dot, "rid": rid, "kind": kind, "w": w, "ctx": {k: sorted(v) for k, v in ctx.items() if v},
             "depth": depth}
        o.update(kw)
        return o

    def publish(self, ops):
        t = seg_text(self.member, self.seq + 1, self.head, "main", ops)
        self.proc.put(f"{self.own_dir()}{self.seq + 1:06d}.seg", t, self.flush)
        self.seq += 1
        self.head = sha(t)
        self.applied[self.member] = [self.seq, self.head]
        for o in ops:
            self.store.add(o)
            self.saves[o["dot"]] = self.seq

    def save(self, rid, val):
        v = self.store.view(rid)
        o = self.op(rid, "put", {"row": val, "exist": ALIVE},
                    {"row": list(v.live.get("row", {})), "exist": list(v.live.get("exist", {}))})
        self.publish([o])
        return o["dot"], ("durable" if self.flush else "written")

    def delete(self, rid):
        v = self.store.view(rid)
        o = self.op(rid, "delete", {"exist": TOMB}, {"exist": list(v.live.get("exist", {}))})
        self.publish([o])
        return o["dot"]

    def rename_with_alias(self, rid, alias):
        o = self.op(rid, "move", {"loc": f"{rid}.md", "exist": ALIVE},
                    {"exist": list(self.store.view(rid).live.get("exist", {}))}, alias=alias)
        self.publish([o])
        return o["dot"]

    # ------------------------------------------------------------ exchange
    def sync(self, links_to=()):
        self.load_snapshots()
        self.ingest()
        if self.member in self.store.retired:
            self.new_member()
        snaps = {}
        for owner in sorted({p.split("/")[1] for p in self.fs.ls(self.device, "snap/")}):
            for g in sorted({int(p.split("/")[2]) for p in self.fs.ls(self.device, f"snap/{owner}/")}, reverse=True):
                r = self.read_chunked(f"snap/{owner}/{g:06d}/")
                if r and all(self.applied.get(m, [0])[0] >= s for m, (s, _) in r[0]["heads"].items()):
                    snaps[owner] = g
                    break
        ack = {"seen": {m: s for m, (s, _) in self.applied.items()}, "snap": snaps, "links": sorted(links_to)}
        p = f"{self.own_dir()}ack.json"
        if self.rd(p) != canon(ack):
            self.proc.put(p, canon(ack), self.flush)

    def checkpoint(self):
        """Persist the loaded image (a cache: coverage says what it holds)."""
        self.img_gen += 1
        self.write_chunked(f"local/{self.device}/img/{self.img_gen:06d}/", list(self.store.ops.values()),
                           {"gen": self.img_gen})
        for p in self.fs.ls(self.device, f"local/{self.device}/img/"):
            if int(p.split("/")[3]) < self.img_gen - 1:
                self.proc.delete(p)

    def active(self):
        return self.store.members("main")

    def acks(self):
        out = {}
        for m in self.active():
            try:
                out[m] = json.loads(self.rd(f"log/{m}/ack.json") or "")
            except ValueError:
                out[m] = None
        return out

    def snapshot(self):
        self.snap_gen += 1
        self.write_chunked(f"snap/{self.member}/{self.snap_gen:06d}/", list(self.store.ops.values()),
                           {"gen": self.snap_gen, "owner": self.member})

    def compact(self):
        """Remove own segments covered by an own snapshot that every active member acknowledged."""
        gens = sorted({int(p.split("/")[2]) for p in self.fs.ls(self.device, f"snap/{self.member}/")}, reverse=True)
        acks = self.acks()
        for g in gens:
            r = self.read_chunked(f"snap/{self.member}/{g:06d}/")
            if not r:
                continue
            if all(a and a["snap"].get(self.member, 0) >= g for m, a in acks.items() if m != self.member):
                upto = r[0]["heads"].get(self.member, [0])[0]
                for s in range(1, upto + 1):
                    p = f"{self.own_dir()}{s:06d}.seg"
                    if p in self.fs.files:
                        self.proc.delete(p)
                for p in self.fs.ls(self.device, f"snap/{self.member}/"):
                    if int(p.split("/")[2]) < g - 1:
                        self.proc.delete(p)
            return

    # ------------------------------------------------------------ the four save states
    def save_state(self, dot):
        m = dot_member(dot)
        seq = self.saves.get(dot)
        if seq is None or seg_parse(self.rd(f"log/{m}/{seq:06d}.seg")) is None:
            st = "covered-only" if dot in self.store.ops else "unknown"
            return st
        states = ["written"]
        p = f"log/{m}/{seq:06d}.seg"
        states.append("written-not-flushed" if p in self.fs.unsynced else "durable")
        acks = self.acks()
        if any(a and a["seen"].get(m, 0) >= seq for k, a in acks.items() if k != self.member):
            states.append("received")
        n = dot_n(dot)
        for owner in sorted({p.split("/")[1] for p in self.fs.ls(self.device, "snap/")}):
            for g in sorted({int(p.split("/")[2]) for p in self.fs.ls(self.device, f"snap/{owner}/")}):
                r = self.read_chunked(f"snap/{owner}/{g:06d}/")
                if r and any(a <= n <= b for a, b in r[0]["cover"].get(m, [])) and \
                        all(x and x["snap"].get(owner, 0) >= g for k, x in acks.items() if k != owner):
                    states.append("covered")
                    return states
        return states

    # ------------------------------------------------------------ aliases (R6: released after all acknowledge)
    def alias_releasable(self, move_dot, alias):
        m, seq = dot_member(move_dot), None
        for x in self.store.ops.values():
            if x["dot"] == move_dot:
                seq = self.saves.get(move_dot)
        acks = self.acks()
        for k, a in acks.items():
            if k == self.member:
                continue
            if not a:
                return False
            if a["seen"].get(m, 0) < (seq or 1 << 30) or alias in a.get("links", []):
                return False
        return True

    def rows(self):
        out = {}
        for rid in self.store.rids():
            v = self.store.view(rid)
            if v.alive and v.row is not None:
                out[rid] = v.row
        return out
