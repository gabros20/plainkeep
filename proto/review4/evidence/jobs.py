"""R23 · Side-effecting jobs with one owner, a durable pending receipt, provider dedupe or `unknown`.

R7Runner reproduces Core r7 §6.3/§6.5 as written: a job is idempotent by key, checkpoints in module state,
and the kernel dedupes STAGED WRITES by (module, key, change index). Nothing records a provider call
before it is made, so a worker that dies after the provider acted, before the checkpoint, repeats it.

Runner (R23), per job key, in a durable SQLite store (synchronous=FULL):
  1. OWN: take the job's lease; the fence (a counter) rises on every takeover. Exactly one owner.
  2. LOOK: a `done` receipt -> return its result, never call. A `pending` receipt left by an earlier
     attempt -> the call may or may not have happened:
        provider supports dedupe -> retry with the SAME provider key (the provider returns the first result);
        otherwise -> outcome `unknown`; never call again automatically (a person or a reconciler decides).
  3. PENDING: write {state: pending, provider_key, fence} and commit BEFORE calling.
  4. CALL the provider with provider_key. A timeout is `unknown`, not `failed` (it may have happened).
  5. DONE: write the result only if the fence is still ours (a stale owner's write is discarded).
Cancel: before step 3 -> cancelled (no call); after -> cancel-requested; the outcome is whatever 4 gives.
Invariant tested: provider effects <= 1 per job key, under every crash point, takeover and timeout;
and the outcome is never `failed` while an effect may exist.
"""
import hashlib
import sqlite3


class Crash(Exception):
    pass


class Timeout(Exception):
    pass


class Provider:
    def __init__(self, dedupe):
        self.dedupe = dedupe
        self.effects = []          # side effects that happened in the world
        self.by_key = {}
        self.crash_after_effect = False
        self.timeout_after_effect = False

    def call(self, key, payload):
        if self.dedupe and key in self.by_key:
            return self.by_key[key]
        self.effects.append((key, payload))
        res = f"result-{len(self.effects)}"
        if self.dedupe:
            self.by_key[key] = res
        if self.crash_after_effect:
            self.crash_after_effect = False
            raise Crash("worker died after the provider acted")
        if self.timeout_after_effect:
            self.timeout_after_effect = False
            raise Timeout("no answer")
        return res


# ---- Core r7 as written ----------------------------------------------------------------------------
class R7Runner:
    def __init__(self):
        self.state = {}            # module state: checkpoint per job key
        self.staged = set()        # (module, key, change index) deduped by the kernel
        self.writes = []

    def run(self, module, key, provider, payload, crash_point=None):
        if self.state.get(key) == "done":
            return "done"
        res = provider.call(key, payload)      # nothing durable says the call is in flight
        if crash_point == "after-call":
            raise Crash("worker died before the checkpoint")
        ck = (module, key, 0)
        if ck not in self.staged:
            self.staged.add(ck)
            self.writes.append((key, res))
        self.state[key] = "done"
        return "done"


# ---- R23 -------------------------------------------------------------------------------------------
class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS receipts (job TEXT PRIMARY KEY, owner TEXT, fence INTEGER, "
                        "lease_until REAL, state TEXT, provider_key TEXT, result TEXT, cancel INTEGER DEFAULT 0)")

    def row(self, job):
        r = self.db.execute("SELECT owner, fence, lease_until, state, provider_key, result, cancel FROM receipts "
                            "WHERE job=?", (job,)).fetchone()
        return None if r is None else dict(zip(("owner", "fence", "lease_until", "state", "provider_key",
                                                "result", "cancel"), r))

    def acquire(self, job, owner, now, lease):
        """Returns the new fence, or None if another owner holds a live lease."""
        self.db.execute("BEGIN IMMEDIATE")
        r = self.row(job)
        if r is None:
            self.db.execute("INSERT INTO receipts VALUES (?,?,?,?,?,?,?,0)", (job, owner, 1, now + lease, "new", None, None))
            self.db.execute("COMMIT")
            return 1
        if r["owner"] != owner and r["lease_until"] > now and r["state"] in ("new", "pending"):
            self.db.execute("ROLLBACK")
            return None
        fence = r["fence"] + 1
        self.db.execute("UPDATE receipts SET owner=?, fence=?, lease_until=? WHERE job=?", (owner, fence, now + lease, job))
        self.db.execute("COMMIT")
        return fence

    def set_if_fence(self, job, fence, **cols):
        sets = ", ".join(f"{k}=?" for k in cols)
        cur = self.db.execute(f"UPDATE receipts SET {sets} WHERE job=? AND fence=?", (*cols.values(), job, fence))
        return cur.rowcount == 1


class Runner:
    def __init__(self, store, owner, lease=30.0):
        self.s, self.owner, self.lease = store, owner, lease

    def run(self, job, provider, payload, now=0.0, crash_point=None, before_call=None):
        fence = self.s.acquire(job, self.owner, now, self.lease)
        if fence is None:
            return "owned-elsewhere"
        r = self.s.row(job)
        if r["state"] in ("done", "unknown", "cancelled"):
            return r["state"]
        if r["state"] == "pending":
            if not provider.dedupe:
                self.s.set_if_fence(job, fence, state="unknown")
                return "unknown"
            pkey = r["provider_key"]
        else:
            if r["cancel"]:
                self.s.set_if_fence(job, fence, state="cancelled")
                return "cancelled"
            if crash_point == "before-pending":
                raise Crash("before pending")
            pkey = hashlib.sha256(f"{job}".encode()).hexdigest()[:24]
            if not self.s.set_if_fence(job, fence, state="pending", provider_key=pkey):
                return "lost-ownership"
        if crash_point == "after-pending":
            raise Crash("after pending, before the call")
        if self.s.row(job)["fence"] != fence:        # re-check ownership immediately before the call
            return "lost-ownership"
        if before_call:                              # the window between that check and the call (a pause)
            before_call()
        try:
            res = provider.call(pkey, payload)
        except Timeout:
            if provider.dedupe:
                return "retry-later"          # the receipt stays pending; a retry is deduped
            self.s.set_if_fence(job, fence, state="unknown")
            return "unknown"
        if crash_point == "after-call":
            raise Crash("after the call, before the receipt")
        if not self.s.set_if_fence(job, fence, state="done", result=res):
            return "stale-owner"
        return "done"

    def cancel(self, job):
        r = self.s.row(job)
        if r is None:
            self.s.db.execute("INSERT INTO receipts VALUES (?,?,?,?,?,?,?,1)", (job, None, 0, 0, "cancelled", None, None))
            return "cancelled"
        if r["state"] == "new":
            self.s.db.execute("UPDATE receipts SET state='cancelled' WHERE job=?", (job,))
            return "cancelled"
        if r["state"] == "pending":
            self.s.db.execute("UPDATE receipts SET cancel=1 WHERE job=?", (job,))
            return "cancel-requested"
        return r["state"]
