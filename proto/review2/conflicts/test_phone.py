"""Tests for D5: kill the process at every write point, restart, and check the protocol's promises."""
import os
import random
import re
import sys
import unittest
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phone as P

OUT = "/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/review2-conf/results_phone.txt"
MEAS = []


def note(s):
    MEAS.append(s)
    print(s)


class Audit:
    """Watches the file system, not the devices: every delete is judged by what is on disk."""

    def __init__(self, fs):
        self.violations, self.published, self.deletes = [], set(), Counter()
        fs.audit_delete, fs.audit_rename = self.on_delete, self.on_rename

    def on_rename(self, dst):
        m = re.match(r"sync/([^/]+)/snap-(\d+)\.pkj$", dst)
        if m:
            self.published.add(m.group(1))

    @staticmethod
    def valid_snaps(fs, owner, skip=None):
        out = []
        for n in fs.ls(f"sync/{owner}/"):
            m = P.SNAP_RE.match(n)
            if m and f"sync/{owner}/{n}" != skip:
                r = P.parse(fs.read(f"sync/{owner}/{n}"))
                if r:
                    out.append((int(m.group(1)), r[1]))
        return out

    @staticmethod
    def acked(fs, owner, gen):
        import json
        for d in fs.devices():
            if d == owner:
                continue
            try:
                if json.loads(fs.read(f"sync/{d}/ack.json"))["snaps"].get(owner, 0) < gen:
                    return False
            except (TypeError, ValueError, KeyError):
                return False
        return True

    def on_delete(self, fs, p):
        m = re.match(r"sync/([^/]+)/(seg-(\d+)-(\d+)-[0-9a-f]{8}\.pkj|snap-(\d+)\.pkj)$", p)
        if not m or P.parse(fs.read(p)) is None:
            return                                       # not a segment/snapshot, or an invalid file
        owner = m.group(1)
        sn = self.valid_snaps(fs, owner, skip=p)
        if m.group(3):                                   # a segment
            e = int(m.group(4))
            self.deletes["segment"] += 1
            if not any(tr["vv"].get(owner, 0) >= e and self.acked(fs, owner, g) for g, tr in sn):
                self.violations.append(f"segment {p} deleted before a verified covering snapshot was acknowledged by every known replica")
        else:
            g0 = int(m.group(5))
            self.deletes["snapshot"] += 1
            if not any(g > g0 and self.acked(fs, owner, g) for g, tr in sn):
                self.violations.append(f"snapshot {p} deleted before a newer verified generation was acknowledged by every replica")


class World:
    def __init__(self, seed=0, durable=True, names=("A", "B", "C"), kills=(), lag=None, record=False):
        self.fs = P.FS(seed)
        self.fs.kill_at = set(kills)
        if record:
            self.fs.record = []
        self.audit = Audit(self.fs)
        self.durable, self.devs, self.acked, self.problems = durable, {}, [], []
        self.current, self.kills_seen, self.crash_checks, self.ryw_checks = None, 0, 0, 0
        self.fs.on_kill = self.peek
        if lag is not None:
            rng, arrived = random.Random(lag[0]), set()

            def vis(viewer, path):
                if (viewer, path) in arrived:
                    return True
                if rng.random() < lag[1]:
                    arrived.add((viewer, path))
                    return True
                return False
            self.fs.vis = vis
        for n in names:
            self.add(n)

    def mk(self, n):
        return P.Device(self.fs, n, durable=self.durable, threshold=3)

    def add(self, n):
        self.devs[n] = self.mk(n)
        self.guard(n, "bootstrap")

    def peek(self, fs):
        """At the moment of the crash, the other devices read whatever is on disk (page cache)."""
        for n, d in list(self.devs.items()):
            if n != self.current and d.mode in ("ready", "compacting"):
                d.sync()

    def guard(self, n, method, *a):
        self.current = n
        try:
            return getattr(self.devs[n], method)(*a)
        except P.Killed:
            self.recover(n)
        finally:
            self.current = None

    def save(self, n, rid, val):
        st = self.guard(n, "save", rid, val)
        if st is not None:
            self.acked.append((n, rid, st, val))

    def sync_all(self):
        for n in list(self.devs):
            self.guard(n, "sync")

    # ---- crash recovery and the checks that run at every kill point
    def ro_state(self, name, scope):
        fs = self.fs
        fs.silent, vis = True, fs.vis
        fs.vis = lambda v, p: True                       # the check sees everything on disk, whatever the lag
        try:
            d = P.Device(fs, name)
            d.bootstrap(scope=scope, readonly=True)
            return d.state
        finally:
            fs.silent, fs.vis = False, vis

    def check_acked(self, state, who, rids_of=None):
        for n, rid, st, val in self.acked:
            if rids_of and n != rids_of:
                continue
            cur = state.get(rid)
            if cur is None or cur[0] < st:
                self.problems.append(f"{who}: acknowledged save {n}/{rid}@{st} missing")

    def recover(self, n):
        self.kills_seen += 1
        # 1. straight after the crash, a brand-new device must see every acknowledged save
        self.check_acked(self.ro_state("__fresh__", "all"), "fresh-after-crash")
        self.crash_checks += 1
        # 2. every generation: at least one valid snapshot remains for each owner that published
        for owner in self.audit.published:
            if not Audit.valid_snaps(self.fs, owner):
                self.problems.append(f"owner {owner} has no valid snapshot after crash")
        # 3. read-your-writes from the device's own files alone (image + own snapshot + own segments)
        self.check_acked(self.ro_state(n, "own"), f"ryw-own-after-restart({n})", rids_of=n)
        self.ryw_checks += 1
        while True:
            d = self.mk(n)
            self.devs[n] = d
            self.current = n
            try:
                d.bootstrap()
                break
            except P.Killed:
                self.kills_seen += 1
                self.check_acked(self.ro_state("__fresh__", "all"), "fresh-after-crash-in-bootstrap")
            finally:
                self.current = None
        self.check_acked(d.state, f"live-state-after-restart({n})", rids_of=n)

    def quiesce(self):
        self.fs.kill_at = set()
        self.fs.vis = lambda v, p: True
        prev = None
        for _ in range(40):
            for n in list(self.devs):
                self.guard(n, "tick")
            cur = sorted((p, bytes(b)) for p, b in self.fs.files.items())
            if cur == prev:
                return True
            prev = cur
        return False

    def final_checks(self):
        ok = self.quiesce()
        probs = list(self.problems) + list(self.audit.violations)
        if not ok:
            probs.append("did not quiesce")
        states = {n: d.state for n, d in self.devs.items()}
        ref = next(iter(states.values()))
        for n, s in states.items():
            if s != ref:
                probs.append(f"device {n} state differs")
        fresh = self.ro_state("__fresh__", "all")
        if fresh != ref:
            probs.append("fresh bootstrap differs from live devices")
        self.check_acked(ref, "final")
        self.problems = []
        probs += self.problems
        return probs


def script(w):
    s = w.save
    s("A", "k1", "a1"); s("A", "k2", "a2"); s("A", "k1", "a3")
    w.sync_all()
    s("B", "k3", "b1"); s("C", "k2", "c1")
    w.sync_all()
    w.guard("A", "checkpoint")
    w.guard("A", "compact", True)          # publish generation 1
    w.sync_all()                           # peers acknowledge it
    w.guard("A", "compact")                # finalise: remove old segments
    s("A", "k4", "a4"); s("B", "k1", "b2")
    w.sync_all()
    w.guard("A", "compact", True)          # generation 2: previous generation must be kept until verified+acked
    w.sync_all()
    w.guard("A", "compact")
    w.guard("A", "checkpoint")
    w.add("D")                             # a fresh device joins and bootstraps from snapshot + segments
    w.sync_all()
    s("D", "k5", "d1")
    w.sync_all()
    w.guard("B", "compact", True)
    w.sync_all()
    w.guard("B", "compact")
    s("A", "k2", "a5")                     # after the dust settles


def classify(what):
    kind, path = what[0], what[1]
    if kind == "append":
        if "/seg-" in path:
            return "segment trailer write" if what[2] else "segment line write (before trailer)"
        if "/snap-" in path:
            return "snapshot trailer write" if what[2] else "snapshot line write (mid-publication)"
        if "image" in path:
            return "image write"
        return "ack/ack-tmp write"
    if kind == "fsync":
        return "fsync " + ("segment" if "/seg-" in path else "snapshot" if "/snap-" in path else "image" if "image" in path else "ack")
    if kind == "rename":
        return "rename " + ("segment (publish)" if "/seg-" in path else "snapshot (publish)" if "/snap-" in path else "image" if "image" in path else "ack")
    if kind == "delete":
        return "delete " + ("old segment (compaction)" if "/seg-" in path else "old snapshot gen" if "/snap-" in path else "leftover tmp/part")
    return kind


class Sweep(unittest.TestCase):
    def test_kill_at_every_write_point(self):
        dry = World(record=True)
        script(dry)
        self.assertEqual(dry.final_checks(), [])
        N = dry.fs.steps
        log = dry.fs.record
        # the dry run ran quiesce too; script steps only are those before quiesce started, so use all
        classes = Counter(classify(w) for w in log)
        bad, bad_by_class, kills = [], Counter(), 0
        ryw = crash = 0
        for k in range(1, N + 1):
            w = World(kills={k})
            script(w)
            probs = w.final_checks()
            kills += w.kills_seen
            ryw += w.ryw_checks
            crash += w.crash_checks
            if probs:
                bad.append((k, probs[:2]))
                bad_by_class[classify(log[k - 1]) if k - 1 < len(log) else "?"] += 1
        note(f"D5 kill sweep (durable publish: part+fsync+rename): {N} write points in the script, one kill at each ({kills} kills taken, "
             f"{crash} fresh-device checks, {ryw} read-your-writes checks); failures: {len(bad)}")
        note("D5 write points by kind: " + ", ".join(f"{c}={n}" for c, n in sorted(classes.items())))
        if bad:
            note("D5 FAILURES: " + str(bad[:5]))
        self.assertEqual(bad, [])
        # double kills: random pairs, including a second kill during recovery
        rng = random.Random(7)
        dbad = 0
        T = 600
        for _ in range(T):
            ks = {rng.randint(1, N), rng.randint(1, N + 40)}
            w = World(rng.randint(0, 10 ** 6), kills=ks)
            script(w)
            if w.final_checks():
                dbad += 1
        note(f"D5 double-kill sample: {T} runs with two kill points (second can land inside recovery); failures: {dbad}")
        self.assertEqual(dbad, 0)

    def test_nondurable_variant_diverges(self):
        """Same sweep with a segment written straight to its final name (no part+rename): the model's
        power-loss case, where a peer reads the unsynced file and the writer then reuses its counter."""
        dry = World(durable=False)
        script(dry)
        self.assertEqual(dry.final_checks(), [])
        N = dry.fs.steps
        bad = 0
        sample = []
        for k in range(1, N + 1):
            w = World(durable=False, kills={k})
            script(w)
            pr = w.final_checks()
            if pr:
                bad += 1
                sample.append((k, pr[0]))
        note(f"D5 variant WITHOUT fsync-before-visible (segment written in place): {bad}/{N} kill points end in lost or diverged state; e.g. {sample[:2]}")
        self.assertGreater(bad, 0)


class Rand(unittest.TestCase):
    def test_randomized(self):
        T = 400
        fails, kills, saves, joins, compactions, lagged_runs = [], 0, 0, 0, 0, 0
        for seed in range(T):
            rng = random.Random(1000 + seed)
            lag = (seed, rng.choice([.3, .6])) if seed % 2 else None
            lagged_runs += 1 if lag else 0
            w = World(seed, kills={rng.randint(1, 350) for _ in range(rng.randint(0, 3))}, lag=lag, names=("A", "B", "C")[:rng.randint(2, 3)])
            for _ in range(rng.randint(20, 60)):
                n = rng.choice(list(w.devs))
                op = rng.random()
                if op < .35:
                    w.save(n, f"k{rng.randint(1, 5)}", f"v{rng.randint(0, 10 ** 6)}")
                    saves += 1
                elif op < .6:
                    w.guard(n, "sync")
                elif op < .7:
                    w.guard(n, "checkpoint")
                elif op < .85:
                    w.guard(n, "compact", rng.random() < .5)
                elif op < .9 and len(w.devs) < 5:
                    w.add(f"N{len(w.devs)}")
                    joins += 1
                else:
                    w.guard(n, "tick")
            compactions += w.audit.deletes["segment"]
            pr = w.final_checks()
            kills += w.kills_seen
            if pr:
                fails.append((seed, pr[:2]))
        note(f"D5 randomized: {T} histories ({lagged_runs} with random file-sync lag, i.e. out-of-order/late segment arrival), {saves} saves, "
             f"{kills} kills taken, {joins} mid-run joins, {compactions} segment deletions audited; failures: {len(fails)}")
        if fails:
            note("D5 randomized FAILURES: " + str(fails[:3]))
        self.assertEqual(fails, [])

    def test_dead_replica_blocks_compaction(self):
        """A replica that joined and never came back: nothing is ever deleted."""
        for dead in (False, True):
            w = World(names=("A", "B"))
            if dead:
                w.add("Z")
            for cycle in range(12):
                for i in range(4):
                    w.save("A", f"k{i}", f"v{cycle}-{i}")
                w.guard("A", "sync"); w.guard("B", "sync")
                w.guard("A", "compact", True)
                w.guard("A", "sync"); w.guard("B", "sync")
                w.guard("A", "compact")
            segs = len(w.devs["A"].own_segments())
            snaps = len(w.devs["A"]._snaps("A"))
            mode = w.devs["A"].mode
            note(f"D5 {'with a dead replica' if dead else 'all replicas live'}: after 12 cycles of 4 saves, A keeps {segs} segments, {snaps} snapshot generations, mode={mode}")
            if dead:
                self.assertGreater(segs, 40)
                self.assertEqual(mode, "compacting")
            else:
                self.assertLess(segs, 8)

    def test_trail_legal(self):
        w = World(kills={5, 30, 60})
        script(w)
        w.final_checks()
        trails = Counter(tuple(d.trail) for d in w.devs.values())
        note("D5 state trails seen (all transitions asserted legal): " + "; ".join(">".join(t) for t in sorted(trails)))


def tearDownModule():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as fh:
        fh.write("\n".join(MEAS) + "\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
