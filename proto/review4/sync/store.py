"""The causal state, compacted (R19).

State = (live, seen, sup):
  live  uid -> op, for every op that is still a value of some register it writes, plus membership
        (join, retire, fence) and revocations, which are never superseded
  seen  every uid ever integrated
  sup   register -> set of uids named in some causal context (the removal context)
An op is dropped from `live` as soon as every register it writes is superseded; its uid stays in `seen` and
`sup`, so a late or duplicated copy is recognised and stays dead. Integration is a union of (seen, sup, live)
filtered by sup: commutative, associative, idempotent, independent of arrival order and of compaction.

The digest covers the whole causal state (live uids, seen, sup), tombstones included.
A checkpoint is exactly this state plus the chain heads.
"""
import json

from wire import canon, dot_member, dot_n, sha, uid, uid_dot

ALIVE, TOMB = "alive", "tomb"


class View:
    __slots__ = ("rid", "live", "alive", "tombs", "main", "sibs", "loc", "row", "blob", "known", "main_uids",
                 "main_depth")


def shown(vals):
    """vals: {uid: (value, depth)} -> (deepest value, greatest sha among equals), others, uids, depth."""
    best, uids = {}, {}
    for u, (v, dep) in vals.items():
        k = canon(v)
        best[k] = max(best.get(k, 0), dep)
        uids.setdefault(k, []).append(u)
    if not best:
        return None, [], [], 0
    order = sorted(best, key=lambda k: (best[k], sha(k)))
    top = order[-1]
    return json.loads(top), [json.loads(k) for k in order[:-1]], sorted(uids[top]), best[top]


class State:
    def __init__(self):
        self.live, self.seen, self.sup = {}, set(), {}
        self.by_rid, self.dots = {}, {}
        self.maxn = {}
        self.dropped = 0
        self.deleted_hashes = {}      # rid -> bytes any delete op listed (local index, survives a restore)
        self._cache = {}

    # ------------------------------------------------------------ integration
    def _keep(self, u, op):
        self.live[u] = op
        self.by_rid.setdefault(op["rid"], set()).add(u)
        self._cache.pop(op["rid"], None)
        if op["rid"].startswith("@"):
            self._cache.clear()

    def _dead(self, u, op):
        return bool(op["w"]) and all(u in self.sup.get(r, ()) for r in op["w"])

    def _drop(self, u):
        op = self.live.pop(u)
        self.by_rid[op["rid"]].discard(u)
        self._cache.pop(op["rid"], None)
        self.dropped += 1

    def _see(self, u):
        if u in self.seen:
            return False
        self.seen.add(u)
        d = uid_dot(u)
        self.dots.setdefault(d, set()).add(u)
        m = dot_member(d)
        self.maxn[m] = max(self.maxn.get(m, 0), dot_n(d))
        return True

    def _sup(self, reg, refs):
        s = self.sup.setdefault(reg, set())
        hit = set()
        for r in refs:
            if r not in s:
                s.add(r)
                if r in self.live:
                    hit.add(r)
        for r in hit:
            if r in self.live and self._dead(r, self.live[r]):
                self._drop(r)

    def add(self, op, u=None):
        u = u or uid(op)
        if not self._see(u):
            return False
        if op["kind"] == "delete":
            self.deleted_hashes.setdefault(op["rid"], set()).update(op.get("hashes", []))
        for reg, refs in op["ctx"].items():
            self._sup(reg, refs)
        if not self._dead(u, op):
            self._keep(u, op)
        return True

    def merge(self, data):
        """Integrate a checkpoint's state (another member's compacted state)."""
        got = 0
        for u in data["seen"]:
            if self._see(u):
                got += 1
        for reg, refs in data["sup"].items():
            self._sup(reg, refs)
        for u, op in data["live"].items():
            if op["kind"] == "delete":
                self.deleted_hashes.setdefault(op["rid"], set()).update(op.get("hashes", []))
            if u not in self.live and not self._dead(u, op):
                self._keep(u, op)
        return got

    # ------------------------------------------------------------ reading
    def forks(self):
        """dots carried by two different operations: member -> first such counter."""
        out = {}
        for d, us in self.dots.items():
            if len(us) > 1:
                m = dot_member(d)
                out[m] = min(out.get(m, 1 << 60), dot_n(d))
        return out

    def meta(self):
        joins, retired, fenced, revoked = {}, {}, {}, set()
        for u in self.by_rid.get("@m", ()):
            o = self.live[u]
            if o["kind"] == "join":
                joins[o["member"]] = o
            elif o["kind"] == "retire":
                retired[o["member"]] = max(retired.get(o["member"], 0), o["upto"])
            elif o["kind"] == "fence":
                fenced[o["member"]] = min(fenced.get(o["member"], 1 << 60), o["at"])
        for u in self.by_rid.get("@g", ()):
            revoked.add(self.live[u]["grant"])
        return joins, retired, fenced, revoked

    def members(self, cx):
        k = ("members", cx)
        if k not in self._cache:
            joins, retired, fenced, _ = self.meta()
            self._cache[k] = {m for m, o in joins.items() if o.get("cx") == cx} - set(retired) - set(fenced)
        return self._cache[k]

    def fenced(self):
        return self.meta()[2]

    def retired(self):
        return self.meta()[1]

    def view(self, rid):
        v = self._cache.get(rid)
        if v is not None:
            return v
        live = {}
        has_exist = False
        for u in self.by_rid.get(rid, ()):
            o = self.live[u]
            for reg, val in o["w"].items():
                if reg == "exist":
                    has_exist = True
                if u not in self.sup.get(reg, ()):
                    live.setdefault(reg, {})[u] = (val, o["depth"][reg])
        v = View()
        v.rid, v.live = rid, live
        ex = live.get("exist", {})
        v.tombs = sorted(u for u, (x, _) in ex.items() if x == TOMB)
        v.alive = any(x == ALIVE for x, _ in ex.values()) or \
            (not has_exist and bool(live.get("body") or live.get("row") or live.get("blob")))
        v.main, v.sibs, v.main_uids, v.main_depth = shown(live.get("body", {}))
        v.loc = shown(live.get("loc", {}))[0]
        v.row = shown(live.get("row", {}))[0]
        v.blob = shown(live.get("blob", {}))[0]
        v.known = bool(self.by_rid.get(rid))
        self._cache[rid] = v
        return v

    def rids(self):
        return sorted(r for r, us in self.by_rid.items() if us and not r.startswith("@"))

    def depth_of(self, u, reg):
        o = self.live.get(u)
        return o["depth"].get(reg, 0) if o else 0

    # ------------------------------------------------------------ digest and checkpoints
    def data(self):
        return {"pkstate": 1, "live": {u: self.live[u] for u in sorted(self.live)}, "seen": sorted(self.seen),
                "sup": {r: sorted(s) for r, s in sorted(self.sup.items())}}

    def digest(self):
        return sha(canon({"live": sorted(self.live), "seen": sorted(self.seen),
                          "sup": {r: sorted(s) for r, s in sorted(self.sup.items()) if s}}))

    def covers(self, uids):
        return all(u in self.seen for u in uids)
