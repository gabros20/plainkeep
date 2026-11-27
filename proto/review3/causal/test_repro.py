"""Part 1 and its rerun: the five 0.6 failures, then the same cases under R1/R4.
python3 -B test_repro.py"""
import json
import os
import random
import shutil
import unittest

import causal as K
import phone4 as P
import repro06 as R
from histories import Sim

NOTES = []


def note(s):
    NOTES.append(s)
    print("  " + s)


def r1_branch(extra, read_head=True):
    """A real git repo; the R1 engine (plainkeep mode) on the worktree; HEAD read from .git/HEAD."""
    root = R.tmpdir()
    try:
        R.make_branch_repo(root, extra=extra)
        sim = Sim(1, "plainkeep", K.AMENDED)
        a = sim.reps[0]

        def load():
            disk = R.disk_read(root)
            a.tree = {p: t for p, t in a.tree.items() if p.startswith("plainkeep/")}
            for p, t in disk.items():
                if not p.startswith("plainkeep/"):
                    a.write(p, t)
            if read_head:
                with open(os.path.join(root, ".git", "HEAD")) as f:
                    a.head = f.read().strip().rsplit("/", 1)[1]

        def ticks(n=4):
            for _ in range(n):
                sim.t += sim.settle
                a.tick()
            R.disk_write(root, {p: t for p, t in a.tree.items() if not p.endswith("/")})

        load()
        ticks()
        R.git(root, "switch", "-q", "maint")
        load()
        ticks()
        R.git(root, "switch", "-q", "main")
        load()
        ticks()
        main = a.devs["main"]
        deletes = sum(1 for o in main.store.ops.values() if o["kind"] == "delete")
        alive = sum(1 for r in main.store.rids() if main.store.view(r).alive)
        status = R.git(root, "status", "--porcelain")
        return {"tombstones_main": deletes, "alive_main": alive, "custody": len(main.custody),
                "contexts": sorted(a.devs), "git_status_deleted": sum(1 for l in status.splitlines() if l.startswith(" D")),
                "reviews": [x[0] for x in main.review]}
    finally:
        shutil.rmtree(root)


def r1_late_rename(flags, n=3, total=200):
    """Carrier mode, a vault of `total` notes. A moves n of them (move op logged first, then the rename).
    The carrier delivers to B the removal of the old paths first; then the new files; the log last."""
    sim = Sim(2, "carrier", flags)
    a, b, c = sim.reps
    a.tick()
    for i in range(total):
        a.act_create(f"m{i}", f"text {i}", f"inbox/m{i}.md")
    sim.settle_all()
    for i in range(n):
        a.act_move(f"m{i}", f"ref/m{i}.md")
    a.tick()
    sim.carrier.sync(a)
    base = sim.carrier.base[b.name]
    for i in range(n):                                   # 1. old paths removed on B
        b.tree.pop(f"inbox/m{i}.md", None)
        base.pop(f"inbox/m{i}.md", None)
    for _ in range(6):                                   # B and C keep running; A's log is not delivered to B
        sim.t += sim.settle
        b.tick()
        c.tick()
        sim.carrier.sync(c)
        for p, t in list(sim.carrier.cloud.items()):     # B receives acks and C's log, not A's segments
            if p.endswith("ack.json") or p.startswith("plainkeep/log/C"):
                b.tree[p] = t
                base[p] = t
        for p in list(b.tree):
            if p.startswith("plainkeep/log/B") and p not in sim.carrier.cloud:
                sim.carrier.cloud[p] = b.tree[p]
    tomb_b = sum(1 for o in b.dev.store.ops.values() if o["kind"] == "delete")
    for i in range(n):                                   # 2. the new files arrive, before A's log
        p = f"ref/m{i}.md"
        b.write(p, sim.carrier.cloud[p])
        base[p] = sim.carrier.cloud[p]
    sim.t += sim.settle
    b.tick()
    custody_b = b.dev.stats.get("old_bytes_custody", 0)
    sim.settle_all()                                     # 3. everything else
    present = sum(1 for i in range(n) if all(f"ref/m{i}.md" in r.tree for r in sim.reps))
    tombs = sum(1 for o in a.dev.store.ops.values() if o["kind"] == "delete")
    alive = sum(1 for i in range(n) if a.dev.store.view(f"m{i}").alive)
    return {"tombstones_on_B_before_log": tomb_b, "custody_on_B": custody_b, "tombstones_final": tombs,
            "records_alive": alive, "files_present_everywhere": present}


def r1_restore(mode, n=50):
    ok = 0
    for i in range(n):
        sim = Sim(300 + i, mode)
        a, b, c = sim.reps
        a.tick()
        a.act_create("x", f"exact old bytes {i}", "notes/x.md")
        sim.settle_all()
        old = a.tree["notes/x.md"]
        a.act_delete("x")
        sim.settle_all()
        assert all("notes/x.md" not in r.tree for r in sim.reps)
        b.act_restore("x")
        sim.settle_all()
        if all(r.tree.get("notes/x.md") == old and r.dev.store.view("x").alive for r in sim.reps):
            ok += 1
    return {"trials": n, "restored_everywhere_with_exact_bytes": ok}


def r1_display(n=200):
    moved = 0
    for i in range(n):
        sim = Sim(900 + i, "plainkeep")
        x, y, _ = sim.reps
        x.tick()
        x.act_create("n", f"p{i}", "notes/n.md")
        sim.settle_all()
        x.act_put("n", f"a{i}")
        y.act_put("n", f"b{i}")
        for _ in range(3):
            for r in (x, y):
                sim.carrier.sync(r)
                r.tick()
        v = x.dev.store.view("n")
        assert v.sibs, "expected a conflict"
        main = v.main
        x.act_put("n", main + " typo fixed")
        if x.dev.store.view("n").main != main + " typo fixed" or x.tree["notes/n.md"] != K.rec_text("n", main + " typo fixed"):
            moved += 1
        sim.settle_all()
        if y.dev.store.view("n").main != main + " typo fixed":
            moved += 1
    return {"trials": n, "moved_to_conflict_copy": moved}


def r4_phone(n=200):
    missing_runs = 0
    for i in range(n):
        rng = random.Random(i)
        fs = P.FS()
        lap = P.Device(fs, "laptop", flush=True).bootstrap()
        ph = P.Device(fs, "phone", flush=False).bootstrap()
        for k in range(12):
            who = rng.choice([lap, ph])
            who.save(f"r{rng.randrange(6)}", f"{who.device}-{k}")
            if rng.random() < 0.5:
                ph.sync()
            if rng.random() < 0.5:
                lap.sync()
            if k == 4:
                ph.sync()
                ph.checkpoint()
        ph.sync()
        lap.sync()
        expect = set(lap.store.ops) | set(ph.store.ops)
        fs.offline["phone"] = fs.clock
        fresh = P.Device(fs, "phone", flush=False).bootstrap()
        if expect - set(fresh.store.ops):
            missing_runs += 1
    return {"runs": n, "runs_missing_edits": missing_runs}


class Repro(unittest.TestCase):
    def test_1a_branch_switch(self):
        r06 = R.repro_a(100)
        note(f"1a REPRODUCED 0.6 (git repo, main has 100 more notes than maint): {r06}")
        self.assertEqual(r06["tombstones"], 100)
        r06s = R.repro_a(5)
        note(f"1a REPRODUCED 0.6 with 5 more notes: {r06s}")
        new = r1_branch(100)
        note(f"1a R1 (100): {new}")
        self.assertEqual((new["tombstones_main"], new["alive_main"], new["git_status_deleted"]), (0, 120, 0))
        new5 = r1_branch(5)
        note(f"1a R1 (5): {new5}")
        self.assertEqual((new5["tombstones_main"], new5["git_status_deleted"]), (0, 0))
        blind = r1_branch(2, read_head=False)
        note(f"1a R1 without reading .git/HEAD (context not keyed), 2 notes: tombstones {blind['tombstones_main']}; "
             f"5 and 100 notes are caught only by the mass guard: {r1_branch(5, read_head=False)['reviews'][:1]} "
             f"{r1_branch(100, read_head=False)['reviews'][:1]}")
        self.assertEqual(blind["tombstones_main"], 2)

    def test_1b_late_rename(self):
        r06 = R.repro_b(50)
        note(f"1b REPRODUCED 0.6: {r06}")
        self.assertEqual(r06["alive_after"], 0)
        asw = r1_late_rename(K.R1_AS_WRITTEN)
        note(f"1b R1 as written (time settle): {asw}")
        am = r1_late_rename(K.AMENDED)
        note(f"1b R1 amended (causal settle + suspect settle): {am}")
        self.assertGreater(asw["tombstones_on_B_before_log"], 0)
        self.assertEqual((am["tombstones_final"], am["files_present_everywhere"]), (0, 3))
        self.assertLess(asw["files_present_everywhere"], 3)

    def test_1c_restore(self):
        r06 = R.repro_c(50)
        note(f"1c REPRODUCED 0.6: {r06}")
        for mode in ("plainkeep", "carrier"):
            r = r1_restore(mode)
            note(f"1c R1 {mode}: {r}")
            self.assertEqual(r["restored_everywhere_with_exact_bytes"], 50)

    def test_1d_display(self):
        r06 = R.repro_d(200)
        note(f"1d REPRODUCED 0.6 display rule: {r06}")
        self.assertEqual(r06["moved_to_conflict_copy"], 67)
        r = r1_display(200)
        note(f"1d R1 deepest value: {r}")
        self.assertEqual(r["moved_to_conflict_copy"], 0)

    def test_1e_phone(self):
        r06 = R.repro_e(200)
        note(f"1e REPRODUCED 0.6 (Core r6 §9 rule: own unacknowledged segments only): {r06}")
        self.assertGreater(r06["runs_missing_edits"], 0)
        r = r4_phone(200)
        note(f"1e R4 (image + every retained op outside coverage): {r}")
        self.assertEqual(r["runs_missing_edits"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=1, exit=False)
