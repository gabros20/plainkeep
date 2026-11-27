"""R13 + R19 model (review4/sync). Adapted from a COPY of proto/review3/causal/causal.py.

Two modes:
  carrier  (files_sync: carrier)  the file-sync service owns Markdown bytes and paths. The log holds only
           explicit intents (create, move, delete, restore, resolve from the engine or plugin; deletes from an
           authoritative carrier adapter or a person's confirmation) and table rows. Arrivals update the index,
           never the log. A missing file is a review item and nothing else (R13).
  managed  (files_sync: plainkeep) the log carries bytes; files are projections. Assets are content-addressed
           blobs in an object store, fetched lazily and verified (size + sha256) before they are shown.

R19: segments in the PKJ1 wire format (wire.py); identity of an op = dot + hash, so a fork never makes a causal
reference ambiguous; a fork (one dot, two ops) is kept (both branches apply by uid, segments never pruned),
the member id is fenced, and its device rejoins under a new id; checkpoints are exact hashed states and a
segment is pruned only when a checkpoint covering it is held by a peer that accepted custody durably.
"""
import copy
import json
import random

import wire
from store import ALIVE, TOMB, State
from wire import canon, sha, uid

PH = "\0placeholder\0"
FOLDERS = ("inbox", "notes", "proj", "ref")
VAULT = "v1"

DESIGN = dict(fence=True, lock_check=True, custody_gate=True, known_base="strict", git_hint=True, mass_floor=True,
              folder_guard=True, peer_repair=True, digest_exchange=True, observed_ctx=True,
              state_marker=True)


def rec_text(rid, body, extra=""):
    return f"---\nid: {rid}\n{extra}---\n{body}"


def parse(text):
    if not text or not text.startswith("---\n"):
        return None
    ls = text.split("\n")
    try:
        end = ls.index("---", 1)
    except ValueError:
        return None
    hdr = dict(x.split(": ", 1) for x in ls[1:end] if ": " in x)
    if "id" not in hdr:
        return None
    return hdr["id"], "\n".join(ls[end + 1:])


def folder(p):
    return p.rsplit("/", 1)[0] + "/" if "/" in p else ""


def is_conflict(p):
    return "--conflict-" in p or ".sync-conflict-" in p


def is_note(p):
    return p.endswith(".md") and not p.startswith("plainkeep/") and not p.startswith("~")


class Dev:
    """Device state for one (lock key, context id). Desktop: durable. Phone: in memory + local image."""

    def __init__(self, member, cx, devid, lockkey):
        self.member, self.cx, self.devid, self.lockkey = member, cx, devid, lockkey
        self.n, self.head = 0, ""
        self.st = State()
        self.applied = {}            # author -> [to, hash] chain head
        self.cache = {}              # segment path -> verified text (own and peers), for republish
        self.pruned = set()          # own segment paths pruned under custody
        self.held = {}               # checkpoint id -> {path: text}: custody accepted (durable members)
        self.ckpt = {}               # checkpoint id -> (base, manifest, seen frozenset)
        self.loaded = set()
        self.proj = {}               # path -> (rid, hash)
        self.based = {}              # rid -> [text, uids, depth, projected]
        self.text_uids = {}          # rid -> {text: [uids]} (local, every uid that carried a text)
        self.ktext = {}              # rid -> {hash: text} (carrier: bytes seen)
        self.sib = {}                # rid -> {hash: text} carrier conflict files imported (custody)
        self.index = {}              # carrier: rid -> path where last seen
        self.missing = {}            # carrier: rid -> review item
        self.suspect = {}            # carrier: path -> hash
        self.pending = {}            # managed: absences
        self.dormant = {}            # managed: absences paused while the record was deleted
        self.blobs = {}              # sha -> data (verified)
        self.review, self.custody = [], []
        self.reviewed = set()
        self.self_removed = set()
        self.scans = 0
        self.baseline = True
        self.hint = None
        self.bootstrapped = False
        self.img_gen = 0
        self.own = set()             # own checkpoints still on disk
        self.stats = {}

    def stat(self, k, n=1):
        self.stats[k] = self.stats.get(k, 0) + n


class Replica:
    def __init__(self, sim, name, kind="desktop"):
        self.sim, self.name, self.kind = sim, name, kind
        self.devid = f"d{sim.rng.getrandbits(32):08x}"   # this machine
        self.path = f"{self.devid}:/vaults/{name}"      # the local lock key: machine + worktree path
        self.tree = {}
        self.head, self.ref = "main", 0
        self.git = {}
        self.devs = {}
        self.online = True
        self.mounted = True
        self.excluded = set()
        self.adapter = False
        self.adapter_q = []
        self.unflushed = {}
        self.marker = {}                  # cx -> (member, n): kept outside .plainkeep/ (not restored with it)
        self._in_rejoin = False
        self.lost_devs = []
        self.dev_backups = []
        self.gen = 0
        self.tree["plainkeep/context.json"] = canon({"id": sim.main_cx})

    # ------------------------------------------------------------ helpers
    @property
    def fl(self):
        return self.sim.flags

    @property
    def mode(self):
        return self.sim.mode

    def cx(self):
        try:
            return json.loads(self.tree.get("plainkeep/context.json", ""))["id"]
        except (ValueError, KeyError):
            return None

    @property
    def dev(self):
        cx = self.cx()
        d = self.devs[cx]
        if self.fl["lock_check"] and d.lockkey != self.path:     # a .plainkeep/ made elsewhere: set aside
            d.stat("copied_state_set_aside")
            self.lost_devs.append(d)
            d = self.new_dev(cx)
            self.bootstrap(d)
        mk = self.marker.get(cx)
        if self.fl["state_marker"] and mk and mk[0] == d.member and mk[1] > d.n and not self._in_rejoin:
            d.stat("rollback_detected_by_marker")                 # state older than what this machine wrote
            self._in_rejoin = True
            try:
                self.publish([self.mk("@m", "fence", {}, {}, member=d.member, at=d.n + 1, evidence=[])])
                self.rejoin("rolled_back")
            finally:
                self._in_rejoin = False
            d = self.devs[cx]
        return d

    def wfile(self, p, t):
        """An engine write: written aside and renamed; on a phone it stays unflushed until write-back."""
        if self.kind == "phone" and p not in self.unflushed:
            self.unflushed[p] = self.tree.get(p)
        self.tree[p] = t

    def rmfile(self, p):
        if self.kind == "phone" and p not in self.unflushed:
            self.unflushed[p] = self.tree.get(p)
        self.tree.pop(p, None)

    def write(self, p, t):
        self.tree[p] = t
        f = folder(p)
        if f and not p.startswith("plainkeep/"):
            self.tree[f] = ""

    def new_member_id(self):
        self.gen += 1
        return f"{self.name}{self.gen}{self.sim.rng.choice('abcdefgh')}"

    def new_dev(self, cx):
        d = Dev(self.new_member_id(), cx, self.devid, self.path)
        self.devs[cx] = d
        return d

    def mk(self, rid, kind, w, ctx, depth=None, **kw):
        d = self.dev
        ctx = {k: sorted(set(v)) for k, v in ctx.items() if v}
        if depth is None:
            depth = {}
            for reg in w:
                ds = [d.st.depth_of(c, reg) for c in ctx.get(reg, ())]
                depth[reg] = 1 + max(ds, default=0)
        o = {"kind": kind, "rid": rid, "w": w, "ctx": ctx, "depth": depth}
        o.update(kw)
        return o

    def publish(self, ops):
        d = self.dev
        frm = d.n + 1
        for i, o in enumerate(ops):
            o["dot"] = f"{d.member}:{frm + i}"
        text = wire.encode(VAULT, d.cx, d.member, frm, d.head, 1, ops)
        to = frm + len(ops) - 1
        p = wire.seg_name(d.member, frm, to, text)
        self.wfile(p, text)
        d.cache[p] = text
        d.n, d.head = to, sha(text)
        d.applied[d.member] = [to, d.head]
        self.marker[d.cx] = (d.member, d.n)
        us = []
        for o in ops:
            u = uid(o)
            us.append(u)
            d.st.add(o, u)
            self.note_text(o, u)
            self.sim.on_op(self, o, u)
        self.sim.on_seg(d.member, frm, to, sha(text), us, d.cx)
        return us

    def note_text(self, o, u):
        b = o["w"].get("body")
        if b is not None:
            self.dev.text_uids.setdefault(o["rid"], {}).setdefault(b, []).append(u)

    def ex_ctx(self, v):
        return {"exist": list(v.live.get("exist", {}))}

    # ------------------------------------------------------------ bootstrap, membership
    def bootstrap(self, d=None):
        d = d or self.dev
        self.ingest()
        prior = self.own_former(d)
        ops = [self.mk("@m", "join", {}, {}, member=d.member, device=self.devid, cx=d.cx)]
        for m in prior:
            ops.append(self.mk("@m", "retire", {}, {}, member=m, upto=d.st.maxn.get(m, 0)))
        self.publish(ops)
        d.bootstrapped = True

    def own_former(self, d):
        joins, retired, fenced, _ = d.st.meta()
        return sorted(m for m, o in joins.items() if o.get("device") == self.devid and o.get("cx") == d.cx
                      and m != d.member and m not in retired and m not in fenced)

    def rejoin(self, reason):
        """Continue under a new member id with the same knowledge (state, custody, projection)."""
        old = self.dev
        self.lost_devs.append(copy.copy(old))
        d = copy.copy(old)
        d.member = self.new_member_id()
        d.n, d.head = 0, ""
        d.stats = dict(old.stats)
        d.stat("rejoined_" + reason)
        d.baseline = True                             # the projection map may be stale: re-baseline
        d.pending = {r: dict(pd, git=True) for r, pd in old.pending.items()}
        self.devs[old.cx] = d
        self.bootstrap(d)

    # ------------------------------------------------------------ the engine tick
    def tick(self):
        if not self.online:
            return
        cx = self.cx()
        if cx not in self.devs:
            self.new_dev(cx)
        d = self.dev
        if not d.bootstrapped:
            self.bootstrap()
            d = self.dev
        self.repair()
        self.ingest()
        self.fork_check()
        d = self.dev
        if d.member in d.st.retired():
            self.rejoin("retired")
            d = self.dev
        self.retire_own_former()
        self.scan()
        if self.mode == "managed":
            self.project()
        if self.kind == "desktop":
            self.accept_custody()
        if self.fl["digest_exchange"]:
            self.agreement_check()
        if self.sim.auto_compact:
            if self.sim.rng.random() < 0.35:
                self.checkpoint()
            self.prune()
        self.write_ack()

    def agreement_check(self):
        """Peers that applied the same chain heads must hold the same causal state (tombstones included).
        On a mismatch, publish a checkpoint: the full state, which the peer merges."""
        d = self.dev
        mine = {m: v[0] for m, v in d.applied.items()}
        for m, a in self.read_acks().items():
            if m == d.member or a.get("applied") != mine:
                continue
            if a.get("digest") and a["digest"] != d.st.digest():
                d.stat("digest_mismatch_exchanges")
                self.checkpoint()
                return

    def retire_own_former(self):
        d = self.dev
        stale = self.own_former(d)
        if stale:
            self.publish([self.mk("@m", "retire", {}, {}, member=m, upto=d.st.maxn.get(m, 0)) for m in stale])
            d.stat("late_self_retire", len(stale))

    # ------------------------------------------------------------ segments: ingest, forks, repair
    def segs_by_author(self):
        out = {}
        for p in self.tree:
            f = wire.name_fields(p)
            if f:
                out.setdefault(f[0], []).append((f[1], f[2], p))
        return out

    def decode(self, p):
        try:
            h, ops = wire.decode(self.tree.get(p), VAULT)
        except wire.WireError as e:
            self.dev.stat("wire_refused_" + e.code)
            return None
        if wire.sha(self.tree[p])[:16] != p.rsplit("-", 1)[1][:16]:
            self.dev.stat("wire_refused_name")
            return None
        return h, ops

    def apply_seg(self, p, ops):
        d = self.dev
        new = False
        for o in ops:
            u = uid(o)
            if d.st.add(o, u):
                new = True
                self.note_text(o, u)
        d.cache[p] = self.tree[p]
        return new

    def ingest(self):
        d = self.dev
        progress = True
        while progress:
            progress = self.load_ckpts()
            _, retired, fenced, _ = d.st.meta()
            for m, segs in sorted(self.segs_by_author().items()):
                if m == d.member:
                    continue
                segs.sort()
                if m in fenced or m in retired:            # evidence / orphans: each segment on its own
                    for frm, to, p in segs:
                        if p in d.cache:
                            continue
                        r = self.decode(p)
                        if r and r[0]["ctx"] == d.cx and self.apply_seg(p, r[1]):
                            progress = True
                            d.stat("orphan_or_evidence_segments")
                    continue
                to0, h0 = d.applied.get(m, [0, ""])
                for frm, to, p in segs:
                    if p in d.cache:
                        continue
                    if frm > to0 + 1:
                        d.stat("gap_waiting")
                        continue
                    r = self.decode(p)
                    if r is None:
                        continue
                    hd, ops = r
                    if hd["ctx"] != d.cx:
                        d.stat("foreign_context_ignored")
                        continue
                    if wire.extends(hd, to0, h0):
                        self.apply_seg(p, ops)
                        d.applied[m] = [to, sha(self.tree[p])]
                        to0, h0 = d.applied[m]
                        progress = True
                    elif frm <= to0:                       # overlaps what we applied
                        if all(uid(o) in d.st.seen for o in ops):
                            d.cache[p] = self.tree[p]          # an old copy brought back: nothing new
                            d.stat("duplicate_segment")
                        else:
                            self.apply_seg(p, ops)         # same dots, other ops: a fork; keep as evidence
                            d.stat("fork_segments_seen")
                            progress = True
                    else:
                        d.stat("chain_break_refused")

    def fork_check(self):
        """Fork rule: one dot carried by two different ops. Fence the member id; its device rejoins."""
        d = self.dev
        forks = d.st.forks()
        foreign_own = None
        for frm, to, p in self.segs_by_author().get(d.member, []):
            if p in d.cache or p in d.pruned:
                continue
            r = self.decode(p)
            if r and r[0]["ctx"] == d.cx and any(uid(o) not in d.st.seen for o in r[1]):
                foreign_own = min(foreign_own or 1 << 60, frm)    # my id, ops I never wrote: a copy or my past
                self.apply_seg(p, r[1])
        for m, a in self.read_acks().items():                     # A9: a peer saw more of me than I have
            if m != d.member and a.get("applied", {}).get(d.member, 0) > d.n:
                foreign_own = min(foreign_own or 1 << 60, d.n + 1)
        if foreign_own is not None:
            forks.setdefault(d.member, foreign_own)
        if not self.fl["fence"]:
            if forks:
                d.stat("forks_unfenced")
            return
        fenced = d.st.fenced()
        new = [(m, at) for m, at in sorted(forks.items()) if m not in fenced]
        if new:
            ops = []
            for m, at in new:
                ev = sorted(u for dd, us in d.st.dots.items() if dd.rsplit(":", 1)[0] == m and len(us) > 1
                            for u in us)[:8]
                ops.append(self.mk("@m", "fence", {}, {}, member=m, at=at, evidence=ev))
            self.publish(ops)
            d.stat("fences", len(new))
        if d.member in d.st.fenced():
            self.rejoin("fenced")

    def repair(self):
        d = self.dev
        safe = self.safe_ckpts()
        for p, t in d.cache.items():
            if p in d.pruned or self.tree.get(p) == t:
                continue
            m = wire.name_fields(p)[0]
            if m == d.member:
                self.wfile(p, t)
                d.stat("own_republished")
            elif self.fl["peer_repair"] and not self.covered(p, safe):
                self.wfile(p, t)
                d.stat("peer_republished")
        for cid, files in list(d.held.items()):                   # custody: republish what we hold
            if all(self.tree.get(p) == t for p, t in files.items()):
                continue
            mine = d.ckpt.get(cid)
            if mine and any(c != cid and c in d.ckpt and d.ckpt[c][2] >= mine[2] for c in d.held):
                if cid not in d.own:
                    del d.held[cid]                        # this member holds a newer checkpoint covering it
                    d.stat("custody_released")
                continue
            for p, t in files.items():
                if self.tree.get(p) != t:
                    self.wfile(p, t)
            d.stat("ckpt_republished")

    def covered(self, p, safe):
        d = self.dev
        r = d.cache.get(p)
        if r is None:
            return False
        try:
            _, ops = wire.decode(r)
        except wire.WireError:
            return False
        us = {uid(o) for o in ops}
        return any(us <= seen for seen in safe.values())

    # ------------------------------------------------------------ acks, checkpoints, custody, pruning
    def read_acks(self):
        d = self.dev
        out = {}
        for m in d.st.members(d.cx):
            try:
                out[m] = json.loads(self.tree.get(f"plainkeep/log/{m}/ack.json") or "")
            except ValueError:
                pass
        return out

    def write_ack(self):
        d = self.dev
        a = {"member": d.member, "cx": d.cx, "applied": {m: v[0] for m, v in d.applied.items()},
             "custody": sorted(d.held) if self.kind == "desktop" else [], "durable": self.kind == "desktop",
             "digest": d.st.digest(), "received": sorted(c for c in d.loaded)}
        p = f"plainkeep/log/{d.member}/ack.json"
        t = canon(a)
        if self.tree.get(p) != t:
            self.wfile(p, t)

    def load_ckpts(self):
        d = self.dev
        got = False
        for p in [p for p in self.tree if p.startswith("plainkeep/ckpt/") and p.endswith("/manifest.json")]:
            try:
                cid_short = p.split("/")[3]
            except IndexError:
                continue
            if any(c.startswith(cid_short) for c in d.loaded):
                continue
            r = wire.ckpt_read(self.tree, p)
            if r is None:
                d.stat("ckpt_unverified")
                continue
            man, data = r
            if man.get("cx") != d.cx or man.get("vault") != VAULT:
                continue
            new = d.st.merge(data)
            fenced = d.st.fenced()
            for m, (to, h) in man["heads"].items():
                if m != d.member and m not in fenced and to > d.applied.get(m, [0, ""])[0]:
                    d.applied[m] = [to, h]
            d.loaded.add(man["id"])
            d.ckpt[man["id"]] = (p[:-len("manifest.json")], man, frozenset(data["seen"]))
            if new:
                d.stat("ckpt_gap_filled")
                got = True
        return got

    def checkpoint(self):
        d = self.dev
        data = d.st.data()
        cid, base, files = wire.ckpt_files(d.member, data, {"vault": VAULT, "cx": d.cx,
                                                             "heads": {m: v for m, v in sorted(d.applied.items())}})
        if all(self.tree.get(p) == t for p, t in files.items()):
            return cid
        for p in sorted(files, key=lambda x: x.endswith("manifest.json")):   # chunks first, manifest last
            self.wfile(p, files[p])
        d.ckpt[cid] = (base, json.loads(files[base + "manifest.json"]), frozenset(data["seen"]))
        d.loaded.add(cid)
        d.own.add(cid)
        if self.kind == "desktop":
            d.held[cid] = files                    # the author's own durable copy
        d.stat("checkpoints")
        return cid

    def accept_custody(self):
        """A durable member accepts custody of a verified checkpoint: it stores the exact bytes durably and
        only then lists the id in its acknowledgement."""
        d = self.dev
        mine = set().union(*[s for _, _, s in [d.ckpt[c] for c in d.held if c in d.ckpt]]) if d.held else set()
        for cid, (base, man, seen) in list(d.ckpt.items()):
            if cid in d.held or man["owner"] == d.member:
                continue
            files = {p: t for p, t in self.tree.items() if p.startswith(base)}
            if wire.ckpt_read(self.tree, base + "manifest.json") is None:
                continue
            upgrade = any(h in d.ckpt and seen >= d.ckpt[h][2] for h in d.held)
            if seen <= mine and not upgrade:
                continue
            d.held[cid] = files
            mine |= seen
            d.stat("custody_accepted")

    def safe_ckpts(self):
        """Checkpoints still on disk and verified, with custody accepted by an active durable member:
        cid -> (custodians, seen)."""
        d = self.dev
        acks = self.read_acks()
        out = {}
        for cid, (base, man, seen) in d.ckpt.items():
            if self.tree.get(base + "manifest.json") is None:
                continue
            cust = {m for m, a in acks.items() if a.get("durable") and cid in a.get("custody", [])}
            if self.fl["custody_gate"]:
                if cust - {d.member}:
                    out[cid] = seen
            else:                                   # PKF 0.7: every active member acknowledged receiving it
                others = set(acks) - {man["owner"]}
                if others and all(cid in acks[m].get("received", []) for m in others) and \
                        set(d.st.members(d.cx)) - {man["owner"]} <= set(acks):
                    out[cid] = seen
        return out

    def prune(self):
        d = self.dev
        safe = self.safe_ckpts()
        if not safe:
            return
        fenced = d.st.fenced()
        for frm, to, p in sorted(self.segs_by_author().get(d.member, [])):
            t = d.cache.get(p)
            if t is None or p in d.pruned:
                continue
            try:
                _, ops = wire.decode(t)
            except wire.WireError:
                continue
            us = {uid(o) for o in ops}
            hit = [c for c, seen in safe.items() if us <= seen]
            if hit and d.member not in fenced:
                self.rmfile(p)
                d.pruned.add(p)
                d.stat("segments_pruned")
                self.sim.on_prune(self, p, us, hit)
        own = [c for c in d.own if c in d.ckpt]
        for cid in own:
            base, man, seen = d.ckpt[cid]
            if self.tree.get(base + "manifest.json") is None:
                continue
            if any(c != cid and seen <= s for c, s in safe.items()):
                for p in [p for p in self.tree if p.startswith(base)]:
                    self.rmfile(p)
                d.own.discard(cid)
                d.held.pop(cid, None)
                d.stat("ckpts_removed")

    # ------------------------------------------------------------ phone: image, kill, power loss
    def persist_image(self):
        if self.kind != "phone":
            return
        d = self.dev
        d.img_gen += 1
        img = {"member": d.member, "n": d.n, "head": d.head, "applied": d.applied, "state": d.st.data(),
               "proj": d.proj, "based": d.based, "cache": d.cache, "pruned": sorted(d.pruned),
               "own": sorted(d.own), "gen": d.img_gen, "devid": self.devid,
               "lockkey": d.lockkey, "index": d.index, "ktext": d.ktext, "sib": d.sib}
        data = canon(img)
        base = f"~dev/{d.cx}/img/{d.img_gen:06d}/"
        chunks = [data[i:i + 4000] for i in range(0, len(data), 4000)]
        for i, c in enumerate(chunks):
            self.wfile(base + f"c{i:04d}", c)
        self.wfile(base + "manifest.json", canon({"chunks": [sha(c) for c in chunks], "sha": sha(data)}))
        for p in [p for p in self.tree if p.startswith(f"~dev/{d.cx}/img/") and int(p.split("/")[3]) < d.img_gen - 1]:
            self.rmfile(p)

    def load_image(self, cx):
        gens = sorted({int(p.split("/")[3]) for p in self.tree if p.startswith(f"~dev/{cx}/img/")}, reverse=True)
        for g in gens:
            base = f"~dev/{cx}/img/{g:06d}/"
            try:
                man = json.loads(self.tree.get(base + "manifest.json") or "")
            except ValueError:
                continue
            parts = [self.tree.get(base + f"c{i:04d}") for i in range(len(man["chunks"]))]
            if any(x is None or sha(x) != h for x, h in zip(parts, man["chunks"])):
                continue
            data = "".join(parts)
            if sha(data) != man["sha"]:
                continue
            return json.loads(data)
        return None

    def restart(self):
        """Process restart: a desktop keeps its durable state; a phone rebuilds from its newest verified
        local image plus everything retained in the shared folder (checkpoints and segments)."""
        if self.kind != "phone":
            return
        old = self.devs
        self.lost_devs.extend(old.values())
        self.devs = {}
        cx = self.cx()
        img = self.load_image(cx)
        if img is None:
            return                                   # a fresh member at the next tick
        d = Dev(img["member"], cx, self.devid, img["lockkey"])
        d.n, d.head, d.applied = img["n"], img["head"], {m: list(v) for m, v in img["applied"].items()}
        d.st.merge(img["state"])
        d.proj = {p: tuple(v) for p, v in img["proj"].items()}
        d.based = img["based"]
        d.cache = img["cache"]
        d.pruned = set(img["pruned"])
        d.own = set(img["own"])
        d.index, d.ktext, d.sib = img["index"], img["ktext"], img["sib"]
        d.img_gen = img["gen"]
        d.bootstrapped = True
        self.devs[cx] = d
        # own segments written after the image, still chained: they are this member's own
        progress = True
        while progress:
            progress = False
            for frm, to, p in sorted(self.segs_by_author().get(d.member, [])):
                if p in d.cache:
                    continue
                r = self.decode(p)
                if r and wire.extends(r[0], d.n, d.head):
                    self.apply_seg(p, r[1])
                    d.n, d.head = to, sha(self.tree[p])
                    d.applied[d.member] = [d.n, d.head]
                    progress = True
                    d.stat("own_segments_recovered")

    def power_loss(self, rng):
        """Unflushed engine files: each kept, torn, or back to its previous content. Then a restart."""
        torn = 0
        for p, prev in list(self.unflushed.items()):
            x = rng.random()
            if x < 0.35:
                continue
            if x < 0.7 and p in self.tree and self.tree[p]:
                self.tree[p] = self.tree[p][:rng.randrange(0, len(self.tree[p]))]
                torn += 1
            elif prev is None:
                self.tree.pop(p, None)
            else:
                self.tree[p] = prev
        self.unflushed = {}
        self.restart()
        return torn

    # ------------------------------------------------------------ scanning
    def inventory(self):
        files, ph, dirs = {}, {}, set()
        for p, t in self.tree.items():
            if p.startswith("plainkeep/") or p.startswith("~"):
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

    def git_hint(self):
        return (self.head, self.ref) if self.fl["git_hint"] else (self.head,)

    def scan(self):
        d = self.dev
        files, ph, dirs = self.inventory()
        d.scans += 1
        if not self.mounted:
            d.stat("scan_incomplete")
            return
        hint = self.git_hint()
        git_changed = d.hint is not None and hint != d.hint
        d.hint = hint
        by_rid = {}
        for p, (fid, t) in files.items():
            if not is_conflict(p):
                by_rid.setdefault(fid, []).append(p)
        if self.mode == "carrier":
            self.scan_carrier(files, ph, dirs, by_rid)
        else:
            for p, (fid, t) in sorted(files.items()):
                if d.proj.get(p, (None, None))[1] == sha(t):
                    continue
                if is_conflict(p):
                    self.observe_sibling(p, fid, t)
                else:
                    self.observe_pk(p, fid, t, by_rid)
            self.absences(files, ph, dirs, by_rid, git_changed)
        d.baseline = False

    def review(self, kind, key, rid=None):
        d = self.dev
        if (kind, key) in d.reviewed:
            return
        d.reviewed.add((kind, key))
        d.review.append((kind, key, rid))
        self.sim.on_review(self, kind, key, rid)

    # ------------------------------------------------------------ carrier mode: the index (R13)
    def tomb_hashes(self, v):
        out = set()
        for u in v.tombs:
            out |= set(self.dev.st.live[u].get("hashes", []))
        return out

    def scan_carrier(self, files, ph, dirs, by_rid):
        d = self.dev
        for p, (rid, t) in sorted(files.items()):
            h = sha(t)
            if is_conflict(p):
                if h not in d.sib.setdefault(rid, {}):
                    d.sib[rid][h] = t                       # imported as a sibling, held in custody
                    d.stat("carrier_conflicts_imported")
                    self.review("conflict", rid + ":" + h[:8], rid)
                continue
            d.ktext.setdefault(rid, {})[h] = t
            d.proj[p] = (rid, h)
            v = d.st.view(rid)
            if not v.alive and v.tombs and h in self.tomb_hashes(v):
                if d.index.get(rid) == p:
                    d.index.pop(rid)                        # never shown while a live tombstone lists it
                if d.suspect.get(p) != h:
                    d.suspect[p] = h
                    d.stat("suspect_bytes_held")
                    self.review("deleted-record-came-back", p + ":" + h[:8], rid)
                continue
            d.suspect.pop(p, None)
            d.index[rid] = p
            if rid in d.missing:
                d.missing.pop(rid)
                d.stat("missing_cleared_by_return")
        present = set(by_rid) | {parse(t)[0] for t in ph.values() if parse(t)}
        absent = [rid for rid in list(d.index) if rid not in present]
        gone_folders = {}
        for rid in absent:
            p = d.index[rid]
            v = d.st.view(rid)
            if not v.alive and v.tombs:
                d.index.pop(rid)
                d.missing.pop(rid, None)
                continue
            if rid in d.missing:
                continue
            d.missing[rid] = {"path": p, "scan": d.scans}
            if self.fl["folder_guard"] and folder(p) and folder(p) not in dirs:
                gone_folders.setdefault(folder(p), []).append(rid)
            else:
                gone_folders.setdefault(None, []).append(rid)
        for f, rids in gone_folders.items():
            if f is not None:
                self.review("folder-gone", f + "@" + str(d.scans), tuple(rids))
            elif len(rids) > self.mass_limit():
                self.review("mass-absence", str(d.scans), tuple(rids))
            else:
                for rid in rids:
                    self.review("missing", rid + "@" + str(d.scans), rid)
        for rid, hs in d.sib.items():                       # a conflict copy removed without a resolve
            for h in hs:
                if not any(is_conflict(p) and sha(t) == h for p, (r, t) in files.items() if r == rid):
                    if not self.resolved(rid, h):
                        self.review("conflict-copy-removed", rid + ":" + h[:8], rid)
        self.adapter_events(files, by_rid)

    def resolved(self, rid, h):
        st = self.dev.st
        return any(st.live[u]["kind"] == "resolve" and h in st.live[u].get("seen", [])
                   for u in st.by_rid.get(rid, ()))

    def mass_limit(self):
        n = sum(1 for r in self.dev.st.rids() if not r.startswith("row"))
        return min(20, max(3, 0.02 * n)) if self.fl["mass_floor"] else min(20, 0.02 * n)

    def adapter_events(self, files, by_rid):
        """An adapter that reports authoritative per-file deletions (the carrier's own local deletion record,
        never an exclusion, eviction or remote change)."""
        d = self.dev
        q, self.adapter_q = self.adapter_q, []
        batch = []
        for p, last in q:
            if p in d.self_removed:
                d.self_removed.discard(p)
                continue
            pr = parse(last)
            if not pr:
                continue
            rid = pr[0]
            if rid in by_rid or self.sim.carrier.global_has(rid):   # the id lives on elsewhere: a move
                d.stat("adapter_delete_was_move")
                continue
            v = d.st.view(rid)
            if not v.alive and v.tombs:
                continue
            if sha(last) in d.st.deleted_hashes.get(rid, ()):     # a deletion the log already records
                d.stat("adapter_delete_already_logged")
                continue
            batch.append((rid, last))
        if len(batch) > self.mass_limit():
            self.review("adapter-mass-delete", str(d.scans), tuple(r for r, _ in batch))
            d.stat("adapter_mass_reviews")
            return
        for rid, last in batch:
            d.ktext.setdefault(rid, {})[sha(last)] = last
            self.delete_op(rid, via="adapter", removed=sha(last))
            d.index.pop(rid, None)
            d.missing.pop(rid, None)

    def delete_op(self, rid, via, removed=None, ctx=None):
        """ctx: the existence values the deleter saw. A delayed observation uses what was live when the
        absence was first seen, so it never supersedes a restore or edit it did not see."""
        d = self.dev
        v = d.st.view(rid)
        hashes = set(d.ktext.get(rid, {})) | set(d.sib.get(rid, {}))
        hashes |= {sha(rec_text(rid, x)) for x in d.text_uids.get(rid, {})}
        us = self.publish([self.mk(rid, "delete", {"exist": TOMB}, ctx if ctx is not None else self.ex_ctx(v),
                                   hashes=sorted(hashes),
                                   removed=removed, via=via)])
        d.stat("deletes_" + via)
        self.sim.on_delete(self, rid, via)
        return us

    # ------------------------------------------------------------ managed mode: observations (from causal.py)
    def observe_sibling(self, p, sid, t):
        d = self.dev
        d.proj[p] = (sid.split("--")[0], sha(t))

    def base_of(self, rid, text):
        d = self.dev
        return list(d.text_uids.get(rid, {}).get(text, []))

    def observe_pk(self, p, rid, t, by_rid):
        d = self.dev
        body, h = parse(t)[1], sha(t)
        d.pending.pop(rid, None)
        v = d.st.view(rid)
        if not v.known:
            us = self.publish([self.mk(rid, "create", {"body": body, "loc": p, "exist": ALIVE}, {})])
            d.proj[p], d.based[rid] = (rid, h), [body, us, 1, False]
            return
        known_path = d.proj.get(p, (None,))[0] == rid
        moved = v.alive and v.loc != p and not known_path and v.loc not in by_rid.get(rid, [])
        if v.alive and v.loc != p and not known_path and not moved:
            self.review("duplicate-id", p, rid)
            d.proj[p] = (rid, h)
            return
        if moved:
            self.publish([self.mk(rid, "move", {"loc": p, "exist": ALIVE},
                                  {"loc": list(v.live.get("loc", {})), **self.ex_ctx(v)})])
            d.stat("observed_moves")
            v = d.st.view(rid)
        live_bodies = {x for x, _ in v.live.get("body", {}).values()}
        if body in live_bodies:
            if body == v.main and v.alive:
                d.proj[p] = (rid, h)
                d.based[rid] = [body, list(v.main_uids), v.main_depth, False]
                return
        if body in d.text_uids.get(rid, {}) and body != v.main:
            d.custody.append((p, t))                        # old bytes: not intent
            self.review("old-bytes", rid + ":" + h[:8], rid)
            d.stat("old_bytes_custody")
            if not v.alive:
                self.tree.pop(p, None)
            d.proj[p] = (rid, h)
            return
        if not v.alive:
            self.publish([self.mk(rid, "put", {"body": body}, {}, cand=True)])
            self.review("edited-after-delete", rid + ":" + h[:8], rid)
            d.custody.append((p, t))
            self.tree.pop(p, None)
            d.stat("candidates_after_delete")
            return
        b = d.based.get(rid)
        rule = self.fl["known_base"]
        if rule == "strict":                                # R19: only the engine or an integrated editor
            known = False                                   # knows a base; Finder, vim, git do not
        elif rule == "heuristic":
            known = b is not None and not b[3]              # last observed bytes, unless the engine wrote since
        else:
            known = b is not None                           # Core r7: diff against the known value
        if known:
            ctx = {"body": b[1], **self.ex_ctx(v)}
            depth = None
        else:
            ctx = {**self.ex_ctx(v)}                        # base unknown: supersede nothing (a sibling)
            depth = {"body": (b[2] if b else v.main_depth) + 1, "exist": 1}
            d.stat("unknown_base_values")
        w = {"body": body, "exist": ALIVE}
        if depth is not None:
            depth["exist"] = 1 + max([d.st.depth_of(c, "exist") for c in ctx.get("exist", [])], default=0)
        us = self.publish([self.mk(rid, "put", w, ctx, depth=depth)])
        dep = self.dev.st.live[us[0]]["depth"]["body"] if us[0] in self.dev.st.live else 1
        d.proj[p], d.based[rid] = (rid, h), [body, us, dep, False]

    def plugin_edit(self, rid, body, base_text):
        """An integrated editor (the plugin's Vault.process) reports the exact value it started from."""
        d = self.dev
        v = d.st.view(rid)
        if not v.alive or v.loc is None:
            return False
        ctx = {"body": self.base_of(rid, base_text), **self.ex_ctx(v)}
        us = self.publish([self.mk(rid, "put", {"body": body, "exist": ALIVE}, ctx)])
        self.project()
        return us

    def absences(self, files, ph, dirs, by_rid, git_changed):
        d, sim = self.dev, self.sim
        for p, (rid, h) in list(d.proj.items()):
            if p in files or p in ph or not p.endswith(".md"):
                continue
            if is_conflict(p) or rid in by_rid:
                d.proj.pop(p)
                continue
            v = d.st.view(rid)
            if not v.alive or (v.loc is not None and v.loc != p):
                d.proj.pop(p)
                continue
            if rid in by_rid:
                d.dormant.pop(rid, None)
            if rid not in d.pending:
                old = d.dormant.pop(rid, None) if self.fl["observed_ctx"] else None
                d.pending[rid] = {"scan": d.scans, "t": sim.t, "path": p, "mass": False, "git": False,
                                  "ctx": old["ctx"] if old and old["path"] == p else
                                  (self.ex_ctx(v) if self.fl["observed_ctx"] else None)}
        for rid in list(d.pending):
            pd = d.pending[rid]
            if rid in by_rid or pd["path"] in ph or not d.st.view(rid).alive:
                d.pending.pop(rid)
                if not d.st.view(rid).alive:
                    d.dormant[rid] = pd                    # still absent: remember when it was first seen
                    d.proj.pop(pd["path"], None)
        if git_changed or self.dev.baseline:
            for rid, pd in d.pending.items():
                if not pd["git"]:
                    pd["git"] = True                       # absent at a git change: never a delete
                    self.review("git-change" if git_changed else "rebaseline", rid + "@" + str(d.scans), rid)
            return
        open_ = [r for r, pd in d.pending.items() if not pd["mass"] and not pd["git"]]
        if len(open_) > self.mass_limit():
            for r in open_:
                d.pending[r]["mass"] = True
            self.review("mass-absence", str(d.scans), tuple(open_))
            return
        for rid in sorted(open_):
            pd = d.pending[rid]
            if d.scans - pd["scan"] < 1 or sim.t - pd["t"] < sim.settle:
                continue
            if self.fl["folder_guard"] and folder(pd["path"]) and folder(pd["path"]) not in dirs:
                pd["mass"] = True
                self.review("folder-gone", folder(pd["path"]), rid)
                continue
            self.delete_op(rid, via="observed", ctx=pd["ctx"])
            d.pending.pop(rid)
            d.proj.pop(pd["path"], None)

    # ------------------------------------------------------------ managed mode: projection
    def desired(self):
        d = self.dev
        out = {}
        for rid in d.st.rids():
            v = d.st.view(rid)
            if not v.alive or v.loc is None:
                continue
            pd = d.pending.get(rid)
            if pd and not pd["git"]:
                continue
            if v.blob is not None:
                b = v.blob
                data = d.blobs.get(b["sha"])
                out[v.loc] = (rid, data if data is not None else PH + "asset:" + b["sha"], "asset")
                continue
            if v.main is None:
                continue
            out[v.loc] = (rid, rec_text(rid, v.main), "main")
            for s in v.sibs:
                us = [u for u, (x, _) in v.live["body"].items() if x == s]
                authors = sorted({u.split(":")[0] for u in us})
                extra = f"conflict_of: [[{rid}]]\n" + (f"conflict_from: {authors[0]}\n" if len(authors) == 1 else "")
                cp = f"{folder(v.loc)}{rid}--conflict-{sha(s)[:12]}.md"
                out[cp] = (rid, rec_text(f"{rid}--{sha(s)[:12]}", s, extra), "sib")
        return out

    def project(self):
        d = self.dev
        if self.mounted:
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
        for p, (rid, t, kind) in want.items():
            cur = self.tree.get(p)
            if cur != t:
                if cur is not None and kind != "asset" and d.proj.get(p, (0, 0))[1] != sha(cur):
                    d.custody.append((p, cur))
                    d.stat("projection_custody")
                self.write(p, t)
                if kind == "main":
                    v = d.st.view(rid)
                    d.based[rid] = [v.main, list(v.main_uids), v.main_depth, True]
            d.proj[p] = (rid, sha(t))
            if kind == "main" and rid not in d.based:
                v = d.st.view(rid)
                d.based[rid] = [v.main, list(v.main_uids), v.main_depth, False]

    # ------------------------------------------------------------ explicit intents (verbs)
    def act_put(self, rid, body):
        d = self.dev
        v = d.st.view(rid)
        if not v.alive or self.mode != "managed":
            return False
        b = d.based.get(rid) or [v.main, list(v.main_uids), v.main_depth, False]
        self.publish([self.mk(rid, "put", {"body": body, "exist": ALIVE}, {"body": b[1], **self.ex_ctx(v)})])
        self.project()
        return True

    def act_create(self, rid, body, loc):
        if self.mode == "carrier":
            self.publish([self.mk(rid, "create", {"loc": loc, "exist": ALIVE}, {})])
            t = rec_text(rid, body)
            self.write(loc, t)
            d = self.dev
            d.proj[loc] = (rid, sha(t))
            d.index[rid] = loc
            d.ktext.setdefault(rid, {})[sha(t)] = t
        else:
            self.publish([self.mk(rid, "create", {"body": body, "loc": loc, "exist": ALIVE}, {})])
            self.project()

    def act_delete(self, rid, via="engine"):
        d = self.dev
        v = d.st.view(rid)
        if self.mode == "carrier":
            ps = [p for p, (r, h) in d.proj.items() if r == rid and p in self.tree] + \
                 [p for p, t in self.tree.items() if is_conflict(p) and parse(t) and parse(t)[0] == rid]
            if not v.alive and not ps:
                return False
            removed = None
            for p in ps:
                t = self.tree[p]
                if t.startswith(PH):
                    t = self.tree[p] = t[len(PH):]           # downloaded before a verb removes it
                    d.stat("materialized_before_delete")
                d.ktext.setdefault(rid, {})[sha(t)] = t
                if not is_conflict(p):
                    removed = sha(t)
            self.delete_op(rid, via=via, removed=removed)
            for p in ps:
                d.custody.append((p, self.tree.pop(p)))
                d.self_removed.add(p)
                d.proj.pop(p, None)
            d.index.pop(rid, None)
            d.missing.pop(rid, None)
            return True
        if not v.alive:
            return False
        self.delete_op(rid, via=via)
        self.project()
        return True

    def plugin_delete(self, rid, path, last):
        """Deleted in Obsidian with the plugin running: the plugin saw the delete event and its bytes."""
        d = self.dev
        d.ktext.setdefault(rid, {})[sha(last)] = last
        d.self_removed.add(path)
        self.delete_op(rid, via="plugin", removed=sha(last))
        d.proj.pop(path, None)
        d.index.pop(rid, None)
        d.missing.pop(rid, None)

    def act_move(self, rid, loc):
        d = self.dev
        v = d.st.view(rid)
        if self.mode == "carrier":
            old = d.index.get(rid)
            if old is None or old not in self.tree or old == loc or self.tree.get(loc) is not None or not v.alive:
                return False
            if self.tree[old].startswith(PH):
                self.tree[old] = self.tree[old][len(PH):]
                d.stat("materialized_before_move")
            self.publish([self.mk(rid, "move", {"loc": loc, "exist": ALIVE},
                                  {"loc": list(v.live.get("loc", {})), **self.ex_ctx(v)})])
            t = self.tree.pop(old)
            d.self_removed.add(old)
            d.proj.pop(old, None)
            self.write(loc, t)
            d.proj[loc] = (rid, sha(t))
            d.index[rid] = loc
            return True
        if not v.alive or v.loc == loc or v.loc is None or self.tree.get(loc) is not None:
            return False
        self.publish([self.mk(rid, "move", {"loc": loc, "exist": ALIVE},
                              {"loc": list(v.live.get("loc", {})), **self.ex_ctx(v)})])
        self.project()
        return True

    def act_restore(self, rid):
        d = self.dev
        v = d.st.view(rid)
        if v.alive or not v.tombs:
            return None
        if self.mode == "carrier":
            texts = {h: t for h, t in d.ktext.get(rid, {}).items() if parse(t)}
            if not texts:
                return None
            removed = [d.st.live[u].get("removed") for u in v.tombs]
            pick = [h for h in removed if h in texts]
            t = texts[pick[0]] if pick else sorted(texts.values())[-1]
            loc = v.loc or d.index.get(rid) or f"notes/{rid}.md"
            self.publish([self.mk(rid, "restore", {"exist": ALIVE}, self.ex_ctx(v), restores=v.tombs)])
            if self.tree.get(loc) is not None:
                d.stat("restore_kept_present_file")
                return parse(self.tree[loc])[1] if parse(self.tree[loc]) else None
            self.write(loc, t)
            d.proj[loc] = (rid, sha(t))
            d.index[rid] = loc
            d.suspect.pop(loc, None)
            return parse(t)[1]
        self.publish([self.mk(rid, "restore", {"exist": ALIVE}, self.ex_ctx(v), restores=v.tombs)])
        self.project()
        return d.st.view(rid).main

    def act_resolve(self, rid):
        d = self.dev
        v = d.st.view(rid)
        if self.mode == "carrier":
            p = d.index.get(rid)
            sibs = d.sib.get(rid, {})
            if not v.alive or p is None or p not in self.tree or not sibs or self.tree[p].startswith(PH):
                return None
            cur = self.tree[p]
            seen = sorted(set(sibs) | {sha(cur)})
            choice = sorted([cur] + list(sibs.values()))[0]
            self.publish([self.mk(rid, "resolve", {}, {}, seen=seen)])
            if choice != cur:
                self.write(p, choice)
            for q in [q for q, t in self.tree.items() if is_conflict(q) and parse(t) and parse(t)[0] == rid]:
                d.custody.append((q, self.tree.pop(q)))
                d.self_removed.add(q)
            seen_texts = [parse(x)[1] for x in [cur] + list(sibs.values()) if parse(x)]
            d.sib[rid] = {}
            return seen_texts
        if not v.alive or not v.sibs:
            return None
        choice = sorted([v.main] + v.sibs)[0]
        self.publish([self.mk(rid, "resolve", {"body": choice, "exist": ALIVE},
                              {"body": list(v.live.get("body", {})), **self.ex_ctx(v)})])
        self.project()
        return [v.main] + v.sibs

    def act_revert(self, rid):
        d = self.dev
        v = d.st.view(rid)
        old = sorted(x for x in d.text_uids.get(rid, {}) if x != v.main)
        if not v.alive or not old or self.mode != "managed":
            return None
        self.publish([self.mk(rid, "revert", {"body": old[0], "exist": ALIVE},
                              {"body": list(v.main_uids), **self.ex_ctx(v)})])    # like a save: only what it saw
        self.project()
        return v.main

    def act_row(self, rid, val):
        v = self.dev.st.view(rid)
        self.publish([self.mk(rid, "put", {"row": val, "exist": ALIVE},
                              {"row": list(v.live.get("row", {})), **self.ex_ctx(v)})])

    def act_row_delete(self, rid):
        v = self.dev.st.view(rid)
        if not v.alive:
            return False
        self.publish([self.mk(rid, "delete", {"exist": TOMB}, self.ex_ctx(v), via="engine")])
        self.sim.on_delete(self, rid, "engine")
        return True

    def act_retire(self, m):
        self.publish([self.mk("@m", "retire", {}, {}, member=m, upto=self.dev.st.maxn.get(m, 0))])

    def act_revoke(self, g):
        self.publish([self.mk("@g", "revoke", {}, {}, grant=g)])

    # ------------------------------------------------------------ assets (managed): content-addressed, lazy
    def act_asset(self, rid, data, loc):
        d = self.dev
        h = sha(data)
        d.blobs[h] = data
        self.sim.objects.upload(self, h, data)
        v = d.st.view(rid)
        ctx = {"blob": list(v.live.get("blob", {}))} if v.known else {}
        if v.known:
            ctx.update(self.ex_ctx(v))
        w = {"blob": {"sha": h, "size": len(data)}, "exist": ALIVE}
        if not v.known:
            w["loc"] = loc
        self.publish([self.mk(rid, "create" if not v.known else "put", w, ctx)])
        self.project()

    def hydrate(self, rid=None):
        """Fetch on demand (or pinned for offline): verified by size and digest before it is shown."""
        d = self.dev
        n = 0
        for r in ([rid] if rid else d.st.rids()):
            v = d.st.view(r)
            if v.blob is None or v.blob["sha"] in d.blobs:
                continue
            data = self.sim.objects.get(v.blob["sha"])
            if data is None:
                d.stat("asset_fetch_missing")
                continue
            if len(data) != v.blob["size"] or sha(data) != v.blob["sha"]:
                d.stat("asset_fetch_rejected")
                continue
            d.blobs[v.blob["sha"]] = data
            d.stat("asset_hydrated")
            n += 1
        for h, data in d.blobs.items():                    # custody of blobs: re-upload what the store lost
            if self.sim.objects.get(h) != data:
                self.sim.objects.upload(self, h, data, repair=True)
        if n and self.mode == "managed":
            self.project()
        return n


# ---------------------------------------------------------------- the carrier
class Carrier:
    """3-way per path with a per-replica base (Syncthing-like): concurrent Markdown changes keep both (conflict
    file), modify beats delete. Torn deliveries of log/checkpoint files; rewinds; duplicates; adapter events."""

    def __init__(self, sim, scope):
        self.sim, self.scope = sim, scope
        self.cloud, self.base, self.history = {}, {}, {}
        self.stats = {"conflict_files": 0, "torn": 0, "rewinds": 0, "dups": 0, "adapter_events": 0,
                      "adapter_rename_paired": 0}

    def carried(self, rep, p):
        if p.endswith("/") or p.startswith("~") or p == "plainkeep/context.json":
            return False                                  # the context file travels with the checkout only
        if self.scope == "log" and not p.startswith("plainkeep/"):
            return False
        return not any(p == f or (f.endswith("/") and p.startswith(f)) for f in rep.excluded)

    def sync(self, rep, frac=1.0, torn=0.0):
        rng = self.sim.rng
        base = self.base.setdefault(rep.name, {})
        paths = sorted(p for p in set(rep.tree) | set(self.cloud) | set(base) if self.carried(rep, p))
        rng.shuffle(paths)
        if frac < 1.0:
            paths = paths[:int(len(paths) * frac)]
        for p in paths:
            L, C, B = rep.tree.get(p), self.cloud.get(p), base.get(p)
            if L is not None and L.startswith(PH):
                continue
            if L == C:
                self._b(base, p, L)
            elif L == B:
                if C is not None and torn and rng.random() < torn and (p.endswith(".pkj") or "/ckpt/" in p):
                    part = C[:rng.randrange(1, len(C))]
                    rep.tree[p] = part
                    base[p] = part
                    self.stats["torn"] += 1
                    continue
                if C is None:
                    rep.tree.pop(p, None)
                else:
                    rep.write(p, C)
                self._b(base, p, C)
            elif C == B:
                if L is None and rep.adapter and is_note(p) and not is_conflict(p) and B is not None:
                    rid = parse(B)[0] if parse(B) else None
                    renamed = rid and any(is_note(q) and not is_conflict(q) and q != p and parse(t.replace(PH, "", 1))
                                          and parse(t.replace(PH, "", 1))[0] == rid for q, t in rep.tree.items())
                    if renamed:
                        self.stats["adapter_rename_paired"] += 1  # the delete half of a local rename
                    else:
                        rep.adapter_q.append((p, B))          # the carrier's own local-deletion record
                        self.stats["adapter_events"] += 1
                self._push(p, L)
                self._b(base, p, L)
            else:
                self._conflict(rep, base, p, L, C)

    def _b(self, base, p, t):
        if t is None:
            base.pop(p, None)
        else:
            base[p] = t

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
        if is_note(p):
            cp = p[:-3] + f".sync-conflict-{sha(lose)[:7].upper()}.md"
            rep.write(cp, lose)
            self._push(cp, lose)
            base[cp] = lose
            self.stats["conflict_files"] += 1

    def global_has(self, rid):
        """The carrier's global index (every device's files, including paths one device excludes)."""
        return any(is_note(p) and not is_conflict(p) and parse(t) and parse(t)[0] == rid
                   for p, t in self.cloud.items())

    def rewind(self, member, k):
        segs = sorted(p for p in self.cloud if p.startswith(f"plainkeep/log/{member}/") and p.endswith(".pkj"))
        for p in segs[-k:]:
            del self.cloud[p]
        self.stats["rewinds"] += 1

    def dup(self, rng):
        gone = sorted(p for p in self.history if p not in self.cloud and p.endswith(".pkj"))
        if gone:
            p = rng.choice(gone)
            self.cloud[p] = sorted(self.history[p])[0]
            self.stats["dups"] += 1


class Objects:
    """A content-addressed object store (plainkeep server or SSH): uploads can tear, objects can be lost."""

    def __init__(self, sim):
        self.sim, self.obj, self.stats = sim, {}, {"uploads": 0, "torn_uploads": 0, "lost": 0, "repairs": 0}

    def upload(self, rep, h, data, repair=False):
        if not rep.online or rep.name in self.sim.airplane:
            return
        if self.sim.rng.random() < 0.15 and not repair:
            self.obj[h] = data[:max(0, len(data) - 3)]
            self.stats["torn_uploads"] += 1
            return
        self.obj[h] = data
        self.stats["repairs" if repair else "uploads"] += 1

    def get(self, h):
        return self.obj.get(h)

    def lose(self, rng):
        if self.obj:
            del self.obj[rng.choice(sorted(self.obj))]
            self.stats["lost"] += 1
