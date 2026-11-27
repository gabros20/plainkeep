"""R1 (one operation log, absence as observation) and R4 (snapshots, coverage, membership) for review3.

Everything is in memory. A replica has a tree (path -> text, the vault folder including plainkeep/) and
device state (.plainkeep/) keyed by CONTEXT (the branch in .git/HEAD). A carrier moves tree files.

Operations (one per user intent, one dot each):
  {dot "member:n", rid, kind, w: {register: value}, ctx: {register: [superseded dots]}, depth: {register: d}}
  registers: body (record text), loc (path), exist ("alive" | "tomb"), row (table row value)
  kinds: create put move delete restore resolve revert | join retire (rid "@m")
Combining is a union of operations; what a copy shows is a pure function of that set:
  live value = written and not named in any ctx; shown = deepest, greatest sha256 among equals;
  a record exists while some live exist value is "alive" (an edit beats a concurrent delete);
  ops of a retired member beyond its retire point are read as candidates (ctx dropped, depth 1).

Log: plainkeep/log/<member>/<seq>.seg, immutable, one writer, each with the sha256 of the previous one.
Snapshot (R4): plainkeep/snap/<member>/<gen>/c<i> chunks + manifest.json written last (hashes, heads, cover).
"""
import hashlib
import json
import random

ALIVE, TOMB = "alive", "tomb"
PH = "\0placeholder\0"
FOLDERS = ("inbox", "notes", "proj", "ref")
CHUNK = 1500          # model chunk size (the design: at most 4 MB)


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"))


def rec_text(rid, body, extra=""):
    return f"---\nid: {rid}\n{extra}---\n{body}"


def parse(text):
    if not text.startswith("---\n"):
        return None
    ls = text.split("\n")
    try:
        end = ls.index("---", 1)
    except ValueError:
        return None
    hdr = dict(l.split(": ", 1) for l in ls[1:end] if ": " in l)
    if "id" not in hdr:
        return None
    return hdr["id"], "\n".join(ls[end + 1:])


def folder(p):
    return p.rsplit("/", 1)[0] + "/" if "/" in p else ""


def cpath(loc, rid, body):
    return f"{folder(loc)}{rid}--conflict-{sha(body)[:12]}.md"


def is_conflict(p):
    return "--conflict-" in p or ".sync-conflict-" in p


def dot_member(d):
    return d.rsplit(":", 1)[0]


def dot_n(d):
    return int(d.rsplit(":", 1)[1])


# ---------------------------------------------------------------- segments and snapshots
def seg_path(m, seq):
    return f"plainkeep/log/{m}/{seq:06d}.seg"


def seg_text(m, seq, prev, cx, ops):
    body = canon({"m": m, "seq": seq, "prev": prev, "cx": cx, "ops": ops})
    return body + "\n" + canon({"sha256": sha(body)}) + "\n"


def seg_parse(t):
    if t is None or not t.endswith("\n"):
        return None
    ls = t[:-1].split("\n")
    if len(ls) != 2:
        return None
    try:
        tr = json.loads(ls[1])
        if tr.get("sha256") != sha(ls[0]):
            return None
        return json.loads(ls[0])
    except ValueError:
        return None


def ranges(ns):
    out = []
    for n in sorted(ns):
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


# ---------------------------------------------------------------- the causal store
class View:
    __slots__ = ("rid", "live", "alive", "tombs", "main", "sibs", "loc", "row", "texts", "known")


def shown(vals):
    """vals: {dot: (value, depth)} -> the deepest value, greatest sha256 among equals."""
    best = {}
    for d, (v, dep) in vals.items():
        k = canon(v)
        best[k] = max(best.get(k, 0), dep)
    if not best:
        return None, []
    order = sorted(best, key=lambda k: (best[k], sha(k)))
    return json.loads(order[-1]), [json.loads(k) for k in order[:-1]]


class Store:
    def __init__(self):
        self.ops, self.by_rid, self.retired, self.reused = {}, {}, {}, 0
        self._cache = {}
        self.maxn = {}

    def add(self, op):
        d = op["dot"]
        if d in self.ops:
            if canon(self.ops[d]) != canon(op):
                self.reused += 1
            return False
        self.ops[d] = op
        self.by_rid.setdefault(op["rid"], set()).add(d)
        m, n = dot_member(d), dot_n(d)
        self.maxn[m] = max(self.maxn.get(m, 0), n)
        if op["kind"] == "retire":
            self.retired[op["member"]] = max(self.retired.get(op["member"], 0), op["upto"])
            self._cache.clear()
        else:
            self._cache.pop(op["rid"], None)
        return True

    def interp(self, op):
        m = dot_member(op["dot"])
        up = self.retired.get(m)
        if up is None or dot_n(op["dot"]) <= up or op["rid"] == "@m":
            return op
        w = {r: v for r, v in op["w"].items() if r in ("body", "row")}
        if not w:
            return None                              # a retired member's late delete/move/restore: review only
        return dict(op, w=w, ctx={}, depth={r: 1 for r in w}, cand=True)

    def view(self, rid):
        v = self._cache.get(rid)
        if v is not None:
            return v
        ops, sup = [], {}
        for d in self.by_rid.get(rid, ()):
            o = self.interp(self.ops[d])
            if o is None:
                continue
            ops.append(o)
            for reg, ds in o["ctx"].items():
                sup.setdefault(reg, set()).update(ds)
        live = {}
        texts = set()
        for o in ops:
            for reg, val in o["w"].items():
                if reg == "body":
                    texts.add(val)
                if o["dot"] not in sup.get(reg, ()):
                    live.setdefault(reg, {})[o["dot"]] = (val, o["depth"][reg])
        v = View()
        v.rid, v.live, v.texts = rid, live, texts
        ex = live.get("exist", {})
        v.tombs = sorted(d for d, (x, _) in ex.items() if x == TOMB)
        has_exist = any("exist" in o["w"] for o in ops)
        v.alive = any(x == ALIVE for x, _ in ex.values()) or (not has_exist and bool(live.get("body") or live.get("row")))
        v.main, v.sibs = shown(live.get("body", {}))
        v.loc, _ = shown(live.get("loc", {}))
        v.row, _ = shown(live.get("row", {}))
        v.known = bool(ops)
        self._cache[rid] = v
        return v

    def rids(self):
        return sorted(r for r in self.by_rid if r != "@m")

    def members(self, cx):
        """Active members of a context: joined and not retired."""
        out = set()
        for d in self.by_rid.get("@m", ()):
            o = self.ops[d]
            if o["kind"] == "join" and o.get("cx") == cx:
                out.add(o["member"])
        return out - set(self.retired)

    def digest(self):
        return sha(canon(sorted(self.ops)))


# ---------------------------------------------------------------- device state (one per context)
class Dev:
    def __init__(self, member, cx, device):
        self.member, self.cx, self.device = member, cx, device
        self.n = self.seq = 0
        self.head_hash = ""
        self.store = Store()
        self.applied = {}         # member -> [seq, hash]
        self.cache = {}           # seg path -> verified text (own and peers), for republish
        self.proj = {}            # path -> (rid, hash) last written or observed by this engine
        self.based = {}           # rid -> body text last shown at its main path
        self.ktext = {}           # rid -> {hash: text} (carrier mode content knowledge)
        self.pending = {}         # rid -> absence record
        self.suspect = {}         # path -> old-bytes record (carrier mode)
        self.scans = 0
        self.baseline = True
        self.review, self.custody = [], []
        self.probe = 0
        self.peer_probe = {}      # member -> my probe value it has acknowledged
        self.peer_head = {}       # member -> its own seq when it wrote that ack
        self.snap_gen = 0
        self.compacted = 0        # own segments <= this were compacted
        self.bootstrapped = False
        self.loaded_manifests = set()
        self.stats = {}

    def stat(self, k, n=1):
        self.stats[k] = self.stats.get(k, 0) + n


# R1/R4 as written in page 17, and the amendments this prototype found necessary (RESULTS.txt).
R1_AS_WRITTEN = dict(causal_settle=False, folder_guard=False, mass_floor=False, peer_repair=False,
                     suspect_settle=False, context_label=True, gap_snapshots=False,
                     orphans_after_retire=False, self_retire=False)
AMENDED = dict(causal_settle=True, folder_guard=True, mass_floor=True, peer_repair=True,
               suspect_settle=True, context_label=True, gap_snapshots=True,
               orphans_after_retire=True, self_retire=True)


class Replica:
    def __init__(self, sim, name):
        self.sim, self.name = sim, name
        self.tree = {}
        self.head = "main"
        self.git = {}
        self.devs = {}
        self.gen = 0
        self.online = True
        self.mounted = True
        self.excluded = set()
        self.last_scan_head = "main"
        self.backups = []
        self.lost_devs = []
        self.new_dev("main")

    # ------------------------------------------------------------ helpers
    @property
    def dev(self):
        return self.devs[self.head]

    def new_dev(self, cx):
        self.gen += 1
        m = f"{self.name}{self.gen}" if cx == "main" else f"{self.name}{self.gen}~{cx}"
        d = Dev(m, cx, self.name)
        self.devs[cx] = d
        return d

    def write(self, p, t):
        self.tree[p] = t
        f = folder(p)
        if f and not p.startswith("plainkeep/"):
            self.tree[f] = ""

    def flags(self):
        return self.sim.flags

    def mk(self, rid, kind, w, ctx, **kw):
        d = self.dev
        d.n += 1
        dot = f"{d.member}:{d.n}"
        depth = {}
        for reg in w:
            ds = [d.store.ops[c]["depth"].get(reg, 0) for c in ctx.get(reg, ()) if c in d.store.ops]
            depth[reg] = 1 + max(ds, default=0)
        o = {"dot": dot, "rid": rid, "kind": kind, "w": w,
             "ctx": {k: sorted(v) for k, v in ctx.items() if v}, "depth": depth}
        o.update(kw)
        return o

    def publish(self, ops):
        """One immutable segment per intent: written aside and renamed (atomic in this model)."""
        d = self.dev
        for o in ops:
            d.store.add(o)
            if o["rid"] != "@m":
                self.sim.record_op(self, o)
        d.seq += 1
        t = seg_text(d.member, d.seq, d.head_hash, d.cx, ops)
        p = seg_path(d.member, d.seq)
        self.tree[p] = t
        d.cache[p] = t
        d.head_hash = sha(t)
        d.applied[d.member] = [d.seq, d.head_hash]

    def ex_ctx(self, v):
        return {"exist": list(v.live.get("exist", {}))}

    def body_dots(self, rid, text):
        st = self.dev.store
        return [d for d in st.by_rid.get(rid, ()) if st.ops[d]["w"].get("body") == text]

    # ------------------------------------------------------------ bootstrap, ingest, repair
    def load_snapshots(self):
        """Union of every verified snapshot that covers more of some member's log than this replica has."""
        d = self.dev
        loaded = 0
        for p, t in sorted(self.tree.items()):
            if not (p.startswith("plainkeep/snap/") and p.endswith("/manifest.json")):
                continue
            try:
                man = json.loads(t)
            except ValueError:
                continue
            if man.get("cx") != d.cx or sha(t) in d.loaded_manifests:
                continue
            if not any(s > d.applied.get(m, [0, ""])[0] for m, (s, _) in man["heads"].items() if m != d.member):
                continue
            parts = [self.tree.get(p[:-len("manifest.json")] + f"c{i:03d}") for i in range(len(man["chunks"]))]
            if any(x is None or sha(x) != h for x, h in zip(parts, man["chunks"])):
                d.stat("snapshot_unverified")
                continue
            data = "".join(parts)
            if sha(data) != man["sha256"]:
                continue
            for o in json.loads(data):
                d.store.add(o)
            for m, (s, h) in man["heads"].items():
                if m != d.member and s > d.applied.get(m, [0, ""])[0]:
                    d.applied[m] = [s, h]
            d.loaded_manifests.add(sha(t))
            loaded += 1
        return loaded

    def bootstrap(self):
        """Loaded image = newest verified snapshot + every retained segment outside its coverage."""
        d = self.dev
        if self.load_snapshots():
            d.stat("bootstrap_from_snapshot")
        own = d.applied.get(d.member)
        if own:
            d.seq, d.head_hash = own
        self.ingest()
        d.bootstrapped = True
        prior = [m for m in d.store.members(d.cx) if m != d.member and
                 any(d.store.ops[x].get("device") == self.name and d.store.ops[x]["member"] == m
                     for x in d.store.by_rid.get("@m", ()) if d.store.ops[x]["kind"] == "join")]
        ops = [self.mk("@m", "join", {}, {}, member=d.member, device=self.name, cx=d.cx)]
        for m in prior:                                # this device's earlier member: retire it here
            ops.append(self.mk("@m", "retire", {}, {}, member=m, upto=d.store.maxn.get(m, 0)))
        self.publish(ops)

    def members_in_tree(self):
        return sorted({p.split("/")[2] for p in self.tree if p.startswith("plainkeep/log/") and p.count("/") == 3})

    def ingest(self):
        d = self.dev
        progress = True
        while progress:
            progress = False
            if self.flags()["gap_snapshots"] and self.load_snapshots():   # a snapshot covering a gap fills it
                d.stat("gap_filled_from_snapshot")
            for m in self.members_in_tree():
                if m == d.member:
                    continue
                if m in d.store.retired and self.flags()["orphans_after_retire"]:
                    progress |= self.ingest_retired(m)
                    continue
                seq, hh = d.applied.get(m, [0, ""])
                p = seg_path(m, seq + 1)
                t = self.tree.get(p)
                if t is None:
                    if any(self.tree.get(seg_path(m, s)) for s in range(seq + 2, seq + 400)):
                        d.stat("gap_waiting")
                    continue
                s = seg_parse(t)
                if s is None:
                    d.stat("torn_ignored")
                    continue
                if self.flags()["context_label"] and s["cx"] != d.cx:
                    d.stat("foreign_context_ignored")
                    continue
                if s["prev"] != hh:
                    d.stat("chain_break_refused")
                    continue
                for o in s["ops"]:
                    d.store.add(o)
                d.applied[m] = [seq + 1, sha(t)]
                d.cache[p] = t
                progress = True

    def ingest_retired(self, m):
        """A retired member can no longer repair its chain: every surviving segment is applied on its own
        trailer; Store.interp reads ops beyond the retire point as candidates."""
        d = self.dev
        got = False
        for p in sorted(x for x in self.tree if x.startswith(f"plainkeep/log/{m}/") and x.endswith(".seg")):
            if p in d.cache:
                continue
            sg = seg_parse(self.tree[p])
            if sg is None or sg["cx"] != d.cx:
                continue
            for o in sg["ops"]:
                if d.store.add(o):
                    got = True
            d.cache[p] = self.tree[p]
            d.stat("orphan_segments_applied")
        return got

    def repair(self):
        """A carrier that rewinds or drops a segment is detected; the log is republished verbatim."""
        d = self.dev
        for s in range(d.compacted + 1, d.seq + 1):
            p = seg_path(d.member, s)
            if self.tree.get(p) != d.cache.get(p) and p in d.cache:
                self.tree[p] = d.cache[p]
                d.stat("own_republished")
        if self.flags()["peer_repair"]:
            floor = self.snapshot_floor()
            for p, t in d.cache.items():
                m = p.split("/")[2]
                if m == d.member or int(p.rsplit("/", 1)[1][:6]) <= floor.get(m, 0):
                    continue
                if self.tree.get(p) != t:
                    self.tree[p] = t
                    d.stat("peer_republished")

    def snapshot_floor(self):
        """Segments at or below a member's head in a snapshot that every active member acknowledged."""
        d = self.dev
        floor = {}
        for p, t in self.tree.items():
            if p.startswith("plainkeep/snap/") and p.endswith("/manifest.json"):
                try:
                    man = json.loads(t)
                except ValueError:
                    continue
                if man.get("cx") == d.cx and self.all_acked(man["owner"], man["gen"]):
                    for m, (s, _) in man["heads"].items():
                        floor[m] = max(floor.get(m, 0), s)
        return floor

    # ------------------------------------------------------------ acks, snapshots, compaction (R4)
    def read_ack(self, m):
        try:
            return json.loads(self.tree.get(f"plainkeep/log/{m}/ack.json", ""))
        except ValueError:
            return None

    def write_ack(self):
        d = self.dev
        snaps = {}
        for p, t in self.tree.items():
            if p.startswith("plainkeep/snap/") and p.endswith("/manifest.json"):
                try:
                    man = json.loads(t)
                except ValueError:
                    continue
                if man.get("cx") != d.cx:
                    continue
                if all(d.applied.get(m, [0])[0] >= s for m, (s, _) in man["heads"].items()):
                    snaps[man["owner"]] = max(snaps.get(man["owner"], 0), man["gen"])
        probes = {}
        for m in d.store.members(d.cx):
            a = self.read_ack(m)
            if a and m != d.member:
                probes[m] = a.get("probe", 0)
        ack = {"seen": {m: s for m, (s, _) in d.applied.items()}, "snap": snaps, "probe": d.probe,
               "probes": probes, "head": d.seq, "cx": d.cx, "member": d.member}
        p = f"plainkeep/log/{d.member}/ack.json"
        t = canon(ack)
        if self.tree.get(p) != t:
            self.tree[p] = t

    def all_acked(self, owner, gen):
        d = self.dev
        for m in d.store.members(d.cx):
            if m == owner:
                continue
            a = self.read_ack(m)
            if not a or a.get("snap", {}).get(owner, 0) < gen:
                return False
        return True

    def snapshot(self):
        d = self.dev
        d.snap_gen += 1
        data = canon(sorted(d.store.ops.values(), key=lambda o: o["dot"]))
        chunks = [data[i:i + CHUNK] for i in range(0, len(data), CHUNK)] or [""]
        base = f"plainkeep/snap/{d.member}/{d.snap_gen:04d}/"
        for i, c in enumerate(chunks):
            self.tree[base + f"c{i:03d}"] = c
        heads = {m: list(v) for m, v in d.applied.items()}
        cover = {}
        for dt in d.store.ops:
            cover.setdefault(dot_member(dt), set()).add(dot_n(dt))
        man = {"owner": d.member, "gen": d.snap_gen, "cx": d.cx, "chunks": [sha(c) for c in chunks],
               "sha256": sha(data), "heads": heads, "cover": {m: ranges(v) for m, v in cover.items()}}
        self.tree[base + "manifest.json"] = canon(man)      # the manifest last: chunks first
        d.stat("snapshots")
        d.stat("snapshot_chunks", len(chunks))

    def compact(self):
        """Remove own segments covered by an own snapshot that every active member acknowledged.
        Keep the newest verified snapshot and the one before it."""
        d = self.dev
        gens = sorted({int(p.split("/")[3]) for p in self.tree
                       if p.startswith(f"plainkeep/snap/{d.member}/") and p.endswith("manifest.json")})
        for g in reversed(gens):
            if self.all_acked(d.member, g):
                man = json.loads(self.tree[f"plainkeep/snap/{d.member}/{g:04d}/manifest.json"])
                upto = man["heads"].get(d.member, [0])[0]
                for s in range(1, upto + 1):
                    if self.tree.pop(seg_path(d.member, s), None) is not None:
                        d.stat("segments_compacted")
                d.compacted = max(d.compacted, upto)
                for old in gens:
                    if old < g - 1:
                        for p in [p for p in self.tree if p.startswith(f"plainkeep/snap/{d.member}/{old:04d}/")]:
                            del self.tree[p]
                return

    # ------------------------------------------------------------ the engine tick
    def tick(self):
        if not self.online:
            return
        if self.head not in self.devs:
            self.new_dev(self.head)
        d = self.dev
        if not d.bootstrapped:
            self.bootstrap()
            d = self.dev
        if d.member in d.store.retired:                  # this member was retired: rejoin as a new member
            self.rejoin()
            d = self.dev
        self.repair()
        for s in range(1, d.compacted + 1):              # a carrier that brings back compacted segments
            self.tree.pop(seg_path(d.member, s), None)
        self.ingest()
        if d.member in d.store.retired:
            self.rejoin()
            d = self.dev
        self.retire_own_former()
        for m in d.store.members(d.cx):
            a = self.read_ack(m)
            if a and m != d.member:
                d.peer_probe[m] = a.get("probes", {}).get(d.member, 0)
                d.peer_head[m] = a.get("head", 0)
        self.scan()
        if self.sim.mode == "plainkeep":
            self.project()
        self.write_ack()
        self.last_scan_head = self.head

    def retire_own_former(self):
        """A device retires its own earlier members of this context as soon as it learns of them."""
        d = self.dev
        st = d.store
        if not self.flags()["self_retire"]:
            return
        mine = [st.ops[x]["member"] for x in st.by_rid.get("@m", ())
                if st.ops[x]["kind"] == "join" and st.ops[x].get("device") == self.name and st.ops[x].get("cx") == d.cx]
        stale = [m for m in mine if m != d.member and m not in st.retired]
        if stale:
            self.publish([self.mk("@m", "retire", {}, {}, member=m, upto=st.maxn.get(m, 0)) for m in stale])
            d.stat("late_self_retire", len(stale))

    def rejoin(self):
        old = self.dev
        self.lost_devs.append(old)
        d = self.new_dev(old.cx)
        d.stat("rejoined")
        self.bootstrap()
        # unpublished local operations of the old member come back as candidates: in this model every
        # intent is published at once, so they are exactly the old member's segments beyond its retire
        # point, which every replica reads as candidates (Store.interp). Files are rescanned below.

    # ------------------------------------------------------------ scanning: observations
    def inventory(self):
        files, ph, dirs = {}, {}, set()
        for p, t in self.tree.items():
            if p.startswith("plainkeep/"):
                continue
            if p.endswith("/"):
                dirs.add(p)
                continue
            if not p.endswith(".md"):
                continue
            if t.startswith(PH):
                ph[p] = t[len(PH):]
                continue
            pr = parse(t)
            if pr:
                files[p] = (pr[0], t)
        return files, ph, dirs

    def stable(self):
        return self.mounted and self.last_scan_head == self.head and not self.dev.baseline

    def scan(self):
        d, sim = self.dev, self.sim
        files, ph, dirs = self.inventory()
        d.scans += 1
        stable = self.stable()
        by_rid = {}
        for p, (fid, t) in files.items():
            if not is_conflict(p):
                by_rid.setdefault(fid, []).append(p)
        if not self.mounted:
            d.stat("scan_incomplete")
            return
        for p, (fid, t) in sorted(files.items()):
            h = sha(t)
            if d.proj.get(p, (None, None))[1] == h:
                continue
            if is_conflict(p):
                self.observe_sibling(p, fid, t)
            elif sim.mode == "plainkeep":
                self.observe_pk(p, fid, t, by_rid)
            else:
                self.observe_carrier(p, fid, t, by_rid)
        if sim.mode == "carrier":
            self.settle_suspects(files)
        self.absences(files, ph, dirs, by_rid, stable)
        d.baseline = False

    def observe_sibling(self, p, sid, t):
        d = self.dev
        if self.sim.mode != "plainkeep" or "--conflict-" not in p:
            d.proj[p] = (sid.split("--")[0], sha(t))
            return
        rid = sid.split("--")[0]
        old = d.proj.get(p)
        body = parse(t)[1]
        v = d.store.view(rid)
        if body in v.texts:
            d.proj[p] = (rid, sha(t))
            return
        base = None
        if old:
            for x in v.texts:
                if sha(rec_text(f"{rid}--{sha(x)[:12]}", x, f"conflict_of: [[{rid}]]\n")) == old[1]:
                    base = x
        ctx = {"body": self.body_dots(rid, base) if base is not None else []}
        self.publish([self.mk(rid, "put", {"body": body}, ctx)])
        d.proj[p] = (rid, sha(t))

    def observe_pk(self, p, rid, t, by_rid):
        d = self.dev
        body, h = parse(t)[1], sha(t)
        d.pending.pop(rid, None)
        v = d.store.view(rid)
        if not v.known:
            self.publish([self.mk(rid, "create", {"body": body, "loc": p, "exist": ALIVE}, {})])
            d.proj[p], d.based[rid] = (rid, h), body
            return
        known_path = d.proj.get(p, (None,))[0] == rid
        moved = v.alive and v.loc != p and not known_path and v.loc not in by_rid.get(rid, [])
        if v.alive and v.loc != p and not known_path and not moved:
            d.review.append(("duplicate-id", rid, p))
            d.proj[p] = (rid, h)
            return
        if body in v.texts:
            if moved:
                self.publish([self.mk(rid, "move", {"loc": p, "exist": ALIVE},
                                      {"loc": list(v.live.get("loc", {})), **self.ex_ctx(v)})])
                d.stat("observed_moves")
            if body == v.main and v.alive:
                d.proj[p], d.based[rid] = (rid, h), body
                return
            # old bytes: not intent. Into custody; the projection shows the current state again.
            d.custody.append((p, t))
            d.review.append(("old-bytes" if v.alive else "restored-old-bytes", rid, h[:8]))
            d.stat("old_bytes_custody")
            if not v.alive:
                self.tree.pop(p, None)
            d.proj[p] = (rid, h)
            return
        if not v.alive:
            ctx = {}
            self.publish([self.mk(rid, "put", {"body": body}, ctx, cand=True)])
            d.review.append(("edited-after-delete", rid, h[:8]))
            d.custody.append((p, t))
            self.tree.pop(p, None)
            d.stat("candidates_after_delete")
            return
        base = d.based.get(rid)
        ctx = {"body": self.body_dots(rid, base) if base is not None else [], **self.ex_ctx(v)}
        w = {"body": body, "exist": ALIVE}
        if moved:
            w["loc"] = p
            ctx["loc"] = list(v.live.get("loc", {}))
        if base is None:
            d.stat("candidates_fresh")
        self.publish([self.mk(rid, "put", w, ctx)])
        d.proj[p], d.based[rid] = (rid, h), body

    def observe_carrier(self, p, rid, t, by_rid):
        """Carrier mode: the carrier owns bytes. The engine logs only intents (move) and guards
        against old bytes of a deleted record coming back."""
        d, fl = self.dev, self.flags()
        h = sha(t)
        d.pending.pop(rid, None)
        d.ktext.setdefault(rid, {})[h] = t
        v = d.store.view(rid)
        if not v.alive and v.tombs:
            listed = set()
            for td in v.tombs:
                listed |= set(d.store.ops[td].get("hashes", []))
            if h in listed:
                if fl["suspect_settle"]:
                    d.suspect.setdefault(p, {"h": h, "probe": self.new_probe(), "scan": d.scans})
                    return
                self.custody_carrier(p, t, rid)
                return
            # bytes the delete did not list: an edit the delete did not see. Edit beats delete; the
            # observation is logged as a candidate 'alive' concurrent with the tombstone.
            d.review.append(("edited-after-delete", rid, h[:8]))
            self.publish([self.mk(rid, "put", {"exist": ALIVE}, {}, cand=True, observed=True)])
            d.stat("revived_by_unlisted_bytes")
            d.proj[p] = (rid, h)
            return
        known_path = d.proj.get(p, (None,))[0] == rid
        if v.known and v.loc is not None and v.loc != p and not known_path and v.loc not in by_rid.get(rid, []):
            self.publish([self.mk(rid, "move", {"loc": p, "exist": ALIVE},
                                  {"loc": list(v.live.get("loc", {})), **self.ex_ctx(v)})])
            d.stat("observed_moves")
        elif not v.known:
            self.publish([self.mk(rid, "create", {"loc": p, "exist": ALIVE}, {})])
        d.proj[p] = (rid, h)

    def custody_carrier(self, p, t, rid):
        d = self.dev
        d.custody.append((p, t))
        d.review.append(("restored-old-bytes", rid, sha(t)[:8]))
        d.stat("old_bytes_custody")
        self.tree.pop(p, None)
        d.proj.pop(p, None)

    def settle_suspects(self, files):
        d = self.dev
        for p, s in list(d.suspect.items()):
            if p not in files or sha(files[p][1]) != s["h"]:
                d.suspect.pop(p)
                continue
            rid = files[p][0]
            v = d.store.view(rid)
            if v.alive:                                  # a restore arrived: the bytes are legitimate
                d.suspect.pop(p)
                d.proj[p] = (rid, s["h"])
                continue
            if self.causally_settled(s["probe"]) and d.scans - s["scan"] >= 1:
                d.suspect.pop(p)
                self.custody_carrier(p, files[p][1], rid)

    def new_probe(self):
        d = self.dev
        d.probe += 1
        return d.probe

    def causally_settled(self, k):
        """Every other active member has scanned after seeing my probe k, and I hold its log up to that ack."""
        d = self.dev
        for m in d.store.members(d.cx):
            if m == d.member:
                continue
            if d.peer_probe.get(m, 0) < k or d.applied.get(m, [0])[0] < d.peer_head.get(m, 1 << 30):
                return False
        return True

    def mass_limit(self, nrec):
        if self.flags()["mass_floor"]:
            return min(20, max(3, 0.02 * nrec))
        return min(20, 0.02 * nrec)

    def absences(self, files, ph, dirs, by_rid, stable):
        d, sim, fl = self.dev, self.sim, self.flags()
        for p, (rid, h) in list(d.proj.items()):
            if p in files or p in ph:
                continue
            if is_conflict(p):
                d.proj.pop(p)
                continue
            if rid in by_rid:
                d.proj.pop(p)
                continue
            v = d.store.view(rid)
            if not v.alive or (v.loc is not None and v.loc != p):
                d.proj.pop(p)                            # deleted or moved by an operation
                continue
            if rid not in d.pending:
                d.pending[rid] = {"scan": d.scans, "t": sim.t, "path": p, "mass": False,
                                  "probe": self.new_probe() if fl["causal_settle"] and sim.mode == "carrier" else 0}
        for rid in list(d.pending):
            pd = d.pending[rid]
            if rid in by_rid or pd["path"] in ph:
                d.pending.pop(rid)
                continue
            v = d.store.view(rid)
            if not v.alive:
                d.pending.pop(rid)
                d.proj.pop(pd["path"], None)
        if not stable:
            for pd in d.pending.values():                # a context change: settling starts again
                pd["scan"], pd["t"] = d.scans, sim.t
            if d.pending:
                d.stat("absence_unstable_context")
            return
        open_ = [r for r, pd in d.pending.items() if not pd["mass"]]
        nrec = sum(1 for r in d.store.rids() if d.store.view(r).alive and d.store.view(r).loc)
        if len(open_) > self.mass_limit(nrec):
            for r in open_:
                d.pending[r]["mass"] = True
            d.review.append(("mass-absence", tuple(sorted(open_))))
            d.stat("mass_absence_reviews")
            sim.note_mass(self, open_)
            return
        for rid in sorted(open_):
            pd = d.pending[rid]
            if d.scans - pd["scan"] < 1 or sim.t - pd["t"] < sim.settle:
                continue
            if fl["folder_guard"] and folder(pd["path"]) and folder(pd["path"]) not in dirs:
                pd["mass"] = True
                d.review.append(("folder-gone", folder(pd["path"]), rid))
                d.stat("folder_gone_reviews")
                sim.note_mass(self, [rid])
                continue
            if fl["causal_settle"] and sim.mode == "carrier" and not self.causally_settled(pd["probe"]):
                d.stat("absence_waiting_for_peers")
                continue
            self.delete_op(rid, observed=True)
            d.pending.pop(rid)
            d.proj.pop(pd["path"], None)

    def delete_op(self, rid, observed=False, removed=None):
        d = self.dev
        v = d.store.view(rid)
        hashes = sorted(set(d.ktext.get(rid, {})) | {sha(rec_text(rid, x)) for x in v.texts})
        self.publish([self.mk(rid, "delete", {"exist": TOMB}, self.ex_ctx(v), hashes=hashes,
                              observed=observed, removed=removed, seen_body=sorted(v.live.get("body", {})))])
        d.stat("observed_deletes" if observed else "explicit_deletes")

    # ------------------------------------------------------------ projection (plainkeep mode)
    def desired(self):
        d = self.dev
        out = {}
        for rid in d.store.rids():
            v = d.store.view(rid)
            if not v.alive or v.loc is None or v.main is None or rid in d.pending:
                continue
            out[v.loc] = (rid, rec_text(rid, v.main), True)
            for s in v.sibs:
                sid = f"{rid}--{sha(s)[:12]}"
                out[cpath(v.loc, rid, s)] = (rid, rec_text(sid, s, f"conflict_of: [[{rid}]]\n"), False)
        return out

    def import_changed(self):
        """Before the engine writes any file, bytes it did not write are imported (never overwritten)."""
        d = self.dev
        files, ph, dirs = self.inventory()
        by_rid = {}
        for p, (fid, t) in files.items():
            if not is_conflict(p):
                by_rid.setdefault(fid, []).append(p)
        for p, (fid, t) in sorted(files.items()):
            if d.proj.get(p, (None, None))[1] == sha(t):
                continue
            if is_conflict(p):
                self.observe_sibling(p, fid, t)
            else:
                self.observe_pk(p, fid, t, by_rid)

    def project(self):
        d = self.dev
        if self.mounted:
            self.import_changed()
        want = self.desired()
        for p, (rid, h) in list(d.proj.items()):
            if p in want:
                continue
            t = self.tree.get(p)
            if t is not None and not t.startswith(PH):
                if sha(t) != h:
                    d.custody.append((p, t))
                self.tree.pop(p)
            d.proj.pop(p)
        for p, (rid, t, main) in want.items():
            cur = self.tree.get(p)
            if cur != t:
                if cur is not None and d.proj.get(p, (0, 0))[1] != sha(cur):
                    d.custody.append((p, cur))           # never destroy bytes the engine did not write
                    d.stat("projection_custody")
                self.write(p, t)
            d.proj[p] = (rid, sha(t))
            if main:
                d.based[rid] = parse(t)[1]

    # ------------------------------------------------------------ explicit intents (the verbs)
    def act_put(self, rid, body):
        d = self.dev
        v = d.store.view(rid)
        if not v.alive:
            return False
        base = d.based.get(rid, v.main)
        self.publish([self.mk(rid, "put", {"body": body, "exist": ALIVE},
                              {"body": self.body_dots(rid, base), **self.ex_ctx(v)})])
        self.project()
        return True

    def act_create(self, rid, body, loc):
        self.publish([self.mk(rid, "create", {"body": body, "loc": loc, "exist": ALIVE}, {})])
        if self.sim.mode == "carrier":
            self.write(loc, rec_text(rid, body))
            self.dev.proj[loc] = (rid, sha(rec_text(rid, body)))
        else:
            self.project()

    def act_delete(self, rid):
        d = self.dev
        v = d.store.view(rid)
        if not v.alive and not (self.sim.mode == "carrier" and any(r == rid for r, _ in d.proj.values())):
            return False
        removed = None
        if self.sim.mode == "carrier":
            for p, (r, h) in list(d.proj.items()):
                if r == rid and p in self.tree:
                    if self.tree[p].startswith(PH):       # materialize before custody: never delete unseen bytes
                        self.tree[p] = self.tree[p][len(PH):]
                        d.stat("materialized_before_delete")
                    d.ktext.setdefault(rid, {})[sha(self.tree[p])] = self.tree[p]
                    if not is_conflict(p):
                        removed = sha(self.tree[p])
        self.delete_op(rid, removed=removed)
        if self.sim.mode == "carrier":
            for p, (r, h) in list(d.proj.items()):
                if r == rid:
                    if p in self.tree:
                        d.custody.append((p, self.tree.pop(p)))
                    d.proj.pop(p)
        else:
            self.project()
        return True

    def act_move(self, rid, loc):
        d = self.dev
        v = d.store.view(rid)
        if not v.alive or v.loc == loc or v.loc is None:
            return False
        old = v.loc
        if self.tree.get(loc) is not None:               # no-replace: an occupied destination refuses the move
            d.stat("move_refused_occupied")
            return False
        if self.tree.get(old, "").startswith(PH):
            self.tree[old] = self.tree[old][len(PH):]   # an unavailable file is downloaded before a verb moves it
            d.stat("materialized_before_move")
        self.publish([self.mk(rid, "move", {"loc": loc, "exist": ALIVE},
                              {"loc": list(v.live.get("loc", {})), **self.ex_ctx(v)})])
        if self.sim.mode == "carrier":
            t = self.tree.pop(old, None)
            d.proj.pop(old, None)
            if t is not None and not t.startswith(PH):
                self.write(loc, t)
                d.proj[loc] = (rid, sha(t))
        else:
            self.project()
        return True

    def act_restore(self, rid):
        """Restore names the delete it undoes; exact old bytes are then unambiguous."""
        d = self.dev
        v = d.store.view(rid)
        if v.alive or not v.tombs:
            return False
        w = {"exist": ALIVE}
        if self.sim.mode == "carrier":
            texts = {h: t for h, t in d.ktext.get(rid, {}).items() if parse(t)}
            if not texts:
                return False
            removed = [d.store.ops[x].get("removed") for x in v.tombs]
            pick = [h for h in removed if h in texts]
            t = texts[pick[0]] if pick else sorted(texts.values())[-1]   # the bytes the delete removed
            loc = v.loc or f"notes/{rid}.md"
            self.publish([self.mk(rid, "restore", w, self.ex_ctx(v), restores=v.tombs)])
            if self.tree.get(loc) is not None:           # a file is there already (an edit beat the delete)
                d.stat("restore_kept_present_file")
                self.sim.truth_restored(rid, None)
                return True
            self.write(loc, t)
            d.proj[loc] = (rid, sha(t))
            d.suspect.pop(loc, None)
            self.sim.truth_restored(rid, parse(t)[1])
        else:
            self.publish([self.mk(rid, "restore", w, self.ex_ctx(v), restores=v.tombs)])
            self.project()
            self.sim.truth_restored(rid, d.store.view(rid).main)
        return True

    def act_revert(self, rid):
        d = self.dev
        v = d.store.view(rid)
        old = sorted(x for x in v.texts if x != v.main)
        if not v.alive or not old:
            return False
        body = old[0]
        self.publish([self.mk(rid, "revert", {"body": body, "exist": ALIVE},
                              {"body": list(v.live.get("body", {})), **self.ex_ctx(v)})])
        self.project()
        return True

    def act_resolve(self, rid):
        d = self.dev
        v = d.store.view(rid)
        if not v.alive or not v.sibs:
            return False
        choice = sorted([v.main] + v.sibs)[0]
        self.publish([self.mk(rid, "resolve", {"body": choice, "exist": ALIVE},
                              {"body": list(v.live.get("body", {})), **self.ex_ctx(v)})])
        self.project()
        return True

    def act_row(self, rid, val):
        d = self.dev
        v = d.store.view(rid)
        self.publish([self.mk(rid, "put", {"row": val, "exist": ALIVE},
                              {"row": list(v.live.get("row", {})), **self.ex_ctx(v)})])

    def act_row_delete(self, rid):
        d = self.dev
        v = d.store.view(rid)
        if not v.alive:
            return False
        self.publish([self.mk(rid, "delete", {"exist": TOMB}, self.ex_ctx(v),
                              seen_row=sorted(v.live.get("row", {})))])
        return True

    def act_retire(self, m):
        d = self.dev
        self.publish([self.mk("@m", "retire", {}, {}, member=m, upto=d.store.maxn.get(m, 0))])


# ---------------------------------------------------------------- the carrier
class Carrier:
    """A file-sync service: 3-way per path with a per-replica base. Concurrent changes to a Markdown
    file keep both (Syncthing-style conflict file); modify beats delete. Torn deliveries are transient."""

    def __init__(self, sim, scope):
        self.sim, self.scope = sim, scope
        self.cloud, self.base, self.history = {}, {}, {}
        self.stats = {"conflict_files": 0, "torn": 0, "rewinds": 0, "dups": 0}

    def carried(self, rep, p):
        if p.endswith("/"):
            return False
        if self.scope == "log" and not p.startswith("plainkeep/"):
            return False
        return not any(p.startswith(f) for f in rep.excluded)

    def sync(self, rep, frac=1.0, torn=0.0):
        rng = self.sim.rng
        base = self.base.setdefault(rep.name, {})
        paths = [p for p in set(rep.tree) | set(self.cloud) | set(base) if self.carried(rep, p)]
        paths.sort()
        rng.shuffle(paths)
        if frac < 1.0:
            paths = paths[:int(len(paths) * frac)]
        for p in paths:
            L, C, B = rep.tree.get(p), self.cloud.get(p), base.get(p)
            if L is not None and L.startswith(PH):
                continue                                  # a placeholder: not local, not synced
            if L == C:
                self._b(base, p, L)
            elif L == B:
                if C is not None and torn and rng.random() < torn and p.endswith(".seg"):
                    part = C[:rng.randrange(1, len(C))]
                    rep.tree[p] = part
                    base[p] = part
                    self.stats["torn"] += 1
                    continue
                self._local(rep, p, C)
                self._b(base, p, C)
            elif C == B:
                self._push(p, L)
                self._b(base, p, L)
            else:
                self._conflict(rep, base, p, L, C)

    def _b(self, base, p, t):
        if t is None:
            base.pop(p, None)
        else:
            base[p] = t

    def _local(self, rep, p, t):
        if t is None:
            rep.tree.pop(p, None)
        else:
            rep.write(p, t)

    def _push(self, p, t):
        if t is None:
            self.cloud.pop(p, None)
        else:
            self.cloud[p] = t
            self.history.setdefault(p, set()).add(t)

    def _conflict(self, rep, base, p, L, C):
        if L is None or C is None:                       # modify beats delete
            t = L if C is None else C
            rep.write(p, t)
            self._push(p, t)
            base[p] = t
            return
        win, lose = (L, C) if sha(L) > sha(C) else (C, L)
        rep.write(p, win)
        self._push(p, win)
        base[p] = win
        if p.endswith(".md") and not p.startswith("plainkeep/"):
            cp = p[:-3] + f".sync-conflict-{sha(lose)[:7].upper()}.md"
            rep.write(cp, lose)
            self._push(cp, lose)
            base[cp] = lose
            self.stats["conflict_files"] += 1

    def rewind(self, member, k):
        segs = sorted(p for p in self.cloud if p.startswith(f"plainkeep/log/{member}/") and p.endswith(".seg"))
        for p in segs[-k:]:
            del self.cloud[p]
        self.stats["rewinds"] += 1

    def dup(self, rng):
        gone = sorted(p for p in self.history if p not in self.cloud and p.endswith(".seg"))
        if gone:
            p = rng.choice(gone)
            self.cloud[p] = sorted(self.history[p])[0]
            self.stats["dups"] += 1
