"""R8 · Grants with epochs, checked at dispatch; revocations replicated through a hash-chained log.

Model (proposed Core r7 §6.2):
- Requests, denies and revocations are OPERATIONS in each replica's log (synced). Approvals are
  device-local rows (grants.sqlite) and are never synced.
- epoch(module, cap, provider, sha) = the number of distinct revocation ids matching that key in the
  union of every log this replica holds. It is a grow-only set's size, so it only rises, merges by
  union, and needs no clock.
- An approval records the revocation ids it has seen (0.6, kept) and the digest of the provider's
  LOCAL configuration (endpoint, model, remote flag) it was approved for.
- enqueue() stamps a call with the epoch and the provider configuration digest at that moment.
- dispatch() re-checks EVERYTHING at the moment the call would run, and fails closed on any of:
  grant      no effective grant now (deny, no local approval, unseen revocation, new artifact hash)
  provider   the provider's configuration differs from the call's or the approval's
  epoch      a revocation matching the call arrived after it was queued (even if re-approved since)
  private    the call's inputs are private by kernel provenance, now, and the provider is remote
  lease      (opt-in) remote provider and some active member's log is not known up to a heartbeat
             newer than `lease` seconds: a revocation could be in flight
- Segments are hash-chained per replica; a receiver applies a member's segments only as a contiguous
  prefix, so holding member M's heartbeat at time t implies holding every revocation M made before t.
"""
import hashlib
import json
import sqlite3


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


class Segment:
    def __init__(self, owner, seq, prev, ops):
        self.owner, self.seq, self.prev, self.ops = owner, seq, prev, ops
        self.hash = digest([owner, seq, prev, ops])


class Replica:
    def __init__(self, name, providers, db_path=":memory:", lease=None):
        self.name = name
        self.now = 0.0
        self.providers = {k: dict(v) for k, v in providers.items()}  # local, per machine
        self.segments = {name: []}  # member -> contiguous list of segments held
        self.pending = {}  # member -> {seq: Segment} received out of order
        self.lease = lease
        self.members = {name}
        self.db = sqlite3.connect(db_path)
        self.db.execute("CREATE TABLE IF NOT EXISTS approvals (module, sha, cap, provider, cfg, origin, seen)")
        self.db.execute("CREATE TABLE IF NOT EXISTS queue (cid INTEGER PRIMARY KEY, call TEXT)")
        self.db.commit()

    # ---- the log ---------------------------------------------------------------------------------
    def append(self, *ops):
        mine = self.segments[self.name]
        prev = mine[-1].hash if mine else ""
        seg = Segment(self.name, len(mine), prev, [dict(o, at=self.now, by=self.name) for o in ops])
        mine.append(seg)
        return seg

    def receive(self, seg):
        """Apply a peer's segment; out-of-order segments wait; a broken chain is rejected."""
        self.members.add(seg.owner)
        held = self.segments.setdefault(seg.owner, [])
        self.pending.setdefault(seg.owner, {})[seg.seq] = seg
        while len(held) in self.pending[seg.owner]:
            s = self.pending[seg.owner].pop(len(held))
            if s.prev != (held[-1].hash if held else "") or s.hash != digest([s.owner, s.seq, s.prev, s.ops]):
                raise ValueError(f"broken chain from {s.owner} at {s.seq}")
            held.append(s)

    def ops(self):
        for segs in self.segments.values():
            for s in segs:
                yield from s.ops

    def revocations(self):
        return {o["id"]: o for o in self.ops() if o["op"] == "revoke"}

    def request_state(self, module, cap):
        st = None
        for o in self.ops():
            if o["op"] in ("request", "deny") and (o["module"], o["cap"]) == (module, cap):
                if o["op"] == "deny":
                    st = "denied"
                elif st != "denied":
                    st = "requested"
        return st

    @staticmethod
    def matches(rv, module, cap, provider, sha):
        return rv["module"] == module and rv["cap"] == cap and rv.get("provider") in (None, provider) \
            and rv.get("sha") in (None, sha)

    def epoch(self, module, cap, provider, sha):
        return sum(1 for rv in self.revocations().values() if self.matches(rv, module, cap, provider, sha))

    # ---- people's actions ------------------------------------------------------------------------
    def request(self, module, cap):
        self.append({"op": "request", "module": module, "cap": cap})

    def deny(self, module, cap):
        self.append({"op": "deny", "module": module, "cap": cap})

    def revoke(self, rid, module, cap, provider=None, sha=None):
        self.append({"op": "revoke", "id": rid, "module": module, "cap": cap, "provider": provider, "sha": sha})

    def heartbeat(self):
        self.append({"op": "heartbeat"})

    def cfg(self, provider):
        return digest(self.providers[provider])

    def approve(self, module, sha, cap, provider, origin="local"):
        seen = sorted(i for i, rv in self.revocations().items() if self.matches(rv, module, cap, provider, sha))
        self.db.execute("INSERT INTO approvals VALUES (?,?,?,?,?,?,?)",
                        (module, sha, cap, provider, self.cfg(provider), origin, json.dumps(seen)))
        self.db.commit()

    # ---- the checks ------------------------------------------------------------------------------
    def effective(self, module, sha, cap, provider):
        if self.request_state(module, cap) != "requested":
            return False
        revs = self.revocations()
        for m, s, c, p, cfg, origin, seen in self.db.execute("SELECT * FROM approvals"):
            if origin not in ("local", "policy-verified") or (m, s, c, p) != (module, sha, cap, provider):
                continue
            if cfg != self.cfg(provider):
                continue
            seen = set(json.loads(seen))
            if all(i in seen for i, rv in revs.items() if self.matches(rv, module, cap, provider, sha)):
                return True
        return False

    def lease_ok(self):
        if self.lease is None:
            return True
        for m in self.members - {self.name}:
            beats = [o["at"] for s in self.segments.get(m, []) for o in s.ops if o["op"] == "heartbeat"]
            if not beats or self.now - max(beats) > self.lease:
                return False
        return True

    def enqueue(self, module, sha, cap, provider, inputs=()):
        if not self.effective(module, sha, cap, provider):
            return None
        call = {"module": module, "sha": sha, "cap": cap, "provider": provider, "inputs": list(inputs),
                "epoch": self.epoch(module, cap, provider, sha), "cfg": self.cfg(provider)}
        cur = self.db.execute("INSERT INTO queue (call) VALUES (?)", (json.dumps(call),))
        self.db.commit()
        return cur.lastrowid

    def dispatch(self, cid, is_private=lambda inputs: False):
        row = self.db.execute("SELECT call FROM queue WHERE cid=?", (cid,)).fetchone()
        self.db.execute("DELETE FROM queue WHERE cid=?", (cid,))
        self.db.commit()
        c = json.loads(row[0])
        if not self.effective(c["module"], c["sha"], c["cap"], c["provider"]):
            return "refused:grant"
        if self.cfg(c["provider"]) != c["cfg"]:
            return "refused:provider"
        if self.epoch(c["module"], c["cap"], c["provider"], c["sha"]) != c["epoch"]:
            return "refused:epoch"
        remote = self.providers[c["provider"]]["remote"]
        if remote and is_private(c["inputs"]):
            return "refused:private"
        if remote and not self.lease_ok():
            return "refused:lease"
        return "ran"


class Carrier:
    """Delivers segments between replicas when told to: lag, loss and reordering are the test's choice."""

    def __init__(self, *replicas):
        self.r = {x.name: x for x in replicas}

    def sync(self, src, dst, upto=None):
        segs = self.r[src].segments[src]
        for s in segs[: upto if upto is not None else len(segs)]:
            self.r[dst].receive(s)

    def sync_all(self):
        for a in self.r:
            for b in self.r:
                if a != b:
                    self.sync(a, b)


# ---- the 0.6 behaviour, for the reproduction -----------------------------------------------------
class Queue06:
    """Core r6 §6.3 as written: the grant is checked when work is queued; dispatch just runs it."""

    def __init__(self, grants06):
        self.g, self.q = grants06, []

    def enqueue(self, call, **state):
        if self.g.effective(call["module"], call["sha"], call["cap"], call["provider"], **state):
            self.q.append(call)
            return True
        return False

    def dispatch(self, **state):
        ran = list(self.q)
        self.q = []
        return ran

    def dispatch_rechecked(self, **state):
        """0.6 plus a dispatch-time re-check, but no epoch."""
        ran = [c for c in self.q if self.g.effective(c["module"], c["sha"], c["cap"], c["provider"], **state)]
        self.q = []
        return ran
