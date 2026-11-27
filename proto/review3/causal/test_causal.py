"""R1 tests: targeted cases, then random 3-replica histories (amended rules), R1 as written, and ablations.
python3 -B test_causal.py            (about 2-4 minutes)"""
import json
import unittest

import causal as K
import histories as H
from histories import Sim

NOTES = []
N_RANDOM = 1500          # per mode, amended rules
N_ABLATE = 500           # per mode and per ablated amendment


def note(s):
    NOTES.append(s)
    print("  " + s)


def settle_pair(sim, rounds=4):
    for _ in range(rounds):
        sim.t += sim.settle
        for r in sim.reps:
            sim.carrier.sync(r)
            r.tick()


class Targeted(unittest.TestCase):
    def test_a_chain_detects_rewind_and_tamper(self):
        sim = Sim(1, "plainkeep")
        a, b, c = sim.reps
        a.tick()
        for i in range(6):
            a.act_create(f"n{i}", f"t{i}", f"notes/n{i}.md")
        settle_pair(sim)
        head = a.dev.seq
        sim.carrier.rewind(a.dev.member, 3)               # the carrier loses A's last three segments
        sim.carrier.sync(b)
        sim.carrier.sync(c)
        gone = sum(1 for s in range(1, head + 1) if K.seg_path(a.dev.member, s) not in b.tree)
        a.act_create("late", "after rewind", "notes/late.md")
        settle_pair(sim)
        rep = a.dev.stats.get("own_republished", 0)
        same = len({r.dev.store.digest() for r in sim.reps}) == 1
        # tamper: a segment replaced under the same name with different content (a forked writer)
        p = K.seg_path(a.dev.member, a.dev.seq + 1)
        fake = K.seg_text(a.dev.member, a.dev.seq + 1, "0" * 64, "main",
                          [{"dot": f"{a.dev.member}:999", "rid": "evil", "kind": "create",
                            "w": {"body": "x", "loc": "notes/evil.md", "exist": "alive"}, "ctx": {}, "depth": {"body": 1, "loc": 1, "exist": 1}}])
        b.tree[p] = fake
        b.tick()
        note(f"a rewind of 3 segments reached the other replicas ({gone} missing on B); owner republished {rep}; "
             f"converged {same}. A forged next segment (wrong previous hash) refused: "
             f"{b.dev.stats.get('chain_break_refused', 0)} refusals, record applied: {'evil' in b.dev.store.by_rid}")
        self.assertTrue(same)
        self.assertGreater(rep, 0)
        self.assertNotIn("evil", b.dev.store.by_rid)

    def test_b_absence_rules(self):
        sim = Sim(2, "plainkeep")
        a, b, c = sim.reps
        a.tick()
        for i in range(100):
            a.act_create(f"n{i}", f"t{i}", f"notes/n{i}.md")
        settle_pair(sim)
        del a.tree["notes/n0.md"]
        a.tick()                                          # first scan: missing, not yet a delete
        one = sum(1 for o in a.dev.store.ops.values() if o["kind"] == "delete")
        sim.t += sim.settle
        a.tick()
        two = sum(1 for o in a.dev.store.ops.values() if o["kind"] == "delete")
        for i in range(1, 26):
            del a.tree[f"notes/n{i}.md"]
        for _ in range(4):
            sim.t += sim.settle
            a.tick()
        mass = sum(1 for o in a.dev.store.ops.values() if o["kind"] == "delete") - two
        reviews = [x[0] for x in a.dev.review]
        note(f"b absence: deletes after 1 scan {one}, after 2 scans + settle {two}; 25 files gone at once in a "
             f"100-note vault: deletes {mass}, review items {reviews.count('mass-absence')}")
        self.assertEqual((one, two, mass), (0, 1, 0))
        # placeholders are unavailable, not absent
        sim = Sim(3, "carrier")
        a, b, c = sim.reps
        a.tick()
        for i in range(10):
            a.act_create(f"p{i}", f"t{i}", f"notes/p{i}.md")
        settle_pair(sim)
        for i in range(10):
            b.tree[f"notes/p{i}.md"] = K.PH + b.tree[f"notes/p{i}.md"]
        settle_pair(sim, 6)
        d = sum(1 for o in a.dev.store.ops.values() if o["kind"] == "delete")
        note(f"b 10 iCloud placeholders on B for 6 rounds: deletes {d}")
        self.assertEqual(d, 0)
        # the mass guard as written (2% of the vault) in a small vault
        for fl, name in ((K.R1_AS_WRITTEN, "as written"), (K.AMENDED, "with floor")):
            sim = Sim(4, "plainkeep", fl)
            a = sim.reps[0]
            a.tick()
            for i in range(30):
                a.act_create(f"n{i}", f"t{i}", f"notes/n{i}.md")
            settle_pair(sim)
            del a.tree["notes/n0.md"]
            settle_pair(sim, 4)
            dd = sum(1 for o in a.dev.store.ops.values() if o["kind"] == "delete")
            note(f"b one Finder delete in a 30-note vault, mass guard {name}: deletes {dd}, "
                 f"review items {sum(1 for x in a.dev.review if x[0] == 'mass-absence')}")

    def test_c_folder_exclusion(self):
        out = {}
        for fl, name in ((K.R1_AS_WRITTEN, "as written"), (K.AMENDED, "amended")):
            sim = Sim(5, "carrier", dict(fl, mass_floor=True))
            a, b, c = sim.reps
            a.tick()
            for i in range(100):
                a.act_create(f"n{i}", f"t{i}", f"{'proj' if i < 2 else 'notes'}/n{i}.md")
            settle_pair(sim)
            sim.carrier.sync(b)
            b.excluded.add("proj/")                       # Dropbox-style selective sync: folder removed locally
            for p in [p for p in b.tree if p.startswith("proj/")]:
                del b.tree[p]
            base = sim.carrier.base[b.name]
            for p in [p for p in base if p.startswith("proj/")]:
                del base[p]
            settle_pair(sim, 8)
            b.excluded.clear()
            settle_pair(sim, 8)
            tombs = sum(1 for o in a.dev.store.ops.values() if o["kind"] == "delete")
            present = sum(1 for i in range(2) if all(f"proj/n{i}.md" in r.tree for r in sim.reps))
            out[name] = (tombs, present)
            note(f"c selective sync removes a 2-note folder on B, {name}: tombstones {tombs}, notes present "
                 f"everywhere afterwards {present}/2, reviews {sum(1 for x in b.dev.review if x[0] == 'folder-gone')}")
        self.assertEqual(out["amended"], (0, 2))
        self.assertGreater(out["as written"][0], 0)

    def test_d_branch_switch_under_a_carrier(self):
        """A git worktree that is also carried by a file-sync service (carrier mode)."""
        for fl, name in ((K.R1_AS_WRITTEN, "as written"), (K.AMENDED, "amended")):
            sim = Sim(6, "carrier", dict(fl, mass_floor=True))
            a, b, c = sim.reps
            a.tick()
            for i in range(100):
                a.act_create(f"n{i}", f"t{i}", f"notes/n{i}.md")
            settle_pair(sim)
            for r in sim.reps:
                r.tick()
            a.git["main"] = dict(a.tree)
            a.tree = {p: t for p, t in a.tree.items() if p not in ("notes/n1.md", "notes/n2.md", "notes/n3.md")}
            a.git["m2"] = dict(a.tree)
            a.head = "m2"
            settle_pair(sim, 8)                           # the carrier spreads the checkout's removals
            tombs_away = sum(1 for o in b.dev.store.ops.values() if o["kind"] == "delete")
            a.tree = dict(a.git["main"])
            a.head = "main"
            settle_pair(sim, 8)
            present = sum(1 for i in (1, 2, 3) if all(f"notes/n{i}.md" in r.tree for r in sim.reps))
            tombs = sum(1 for o in b.dev.store.ops.values() if o["kind"] == "delete")
            note(f"d carrier mode, A switches to a branch without 3 notes for 8 rounds, {name}: tombstones on "
                 f"the others while away {tombs_away}, after switching back {tombs}; notes present everywhere {present}/3")
            if name == "amended":
                self.assertEqual(tombs, 0)

    def test_e_context_label(self):
        for label in (True, False):
            sim = Sim(7, "plainkeep", dict(K.AMENDED, context_label=label))
            a, b, c = sim.reps
            a.tick()
            a.act_create("n1", "main text", "notes/n1.md")
            settle_pair(sim)
            a.git["main"] = dict(a.tree)
            a.head = "m2"
            a.tick()                                      # the branch context bootstraps
            a.tree["notes/n1.md"] = K.rec_text("n1", "branch-only text")
            a.tick()                                      # an edit on the branch: an op in the m2 context
            settle_pair(sim, 4)
            leaked = b.dev.store.view("n1").main == "branch-only text" or \
                "branch-only text" in b.dev.store.view("n1").texts
            note(f"e a branch edit carried to main's replicas, segments {'labelled' if label else 'NOT labelled'} "
                 f"with their context: leaked into main {leaked}")
            if label:
                self.assertFalse(leaked)


class Random(unittest.TestCase):
    def test_f_random_histories(self):
        tot = 0
        for mode in ("plainkeep", "carrier"):
            r = H.run_many(N_RANDOM, mode, K.AMENDED, seed0=0)
            tot += r["histories"]
            s = r["stats"]
            keys = ["branch_switches", "branch_notes_absent", "carrier_rewinds", "carrier_dups", "carrier_torn",
                    "device_losses", "retires", "rejoined", "late_self_retire", "op_restore", "op_delete",
                    "observed_deletes", "mass_absence_reviews", "folder_gone_reviews", "folder_exclusions",
                    "absence_waiting_for_peers", "old_bytes_custody", "revived_by_unlisted_bytes",
                    "own_republished", "peer_republished", "gap_filled_from_snapshot", "orphan_segments_applied",
                    "snapshots", "snapshot_chunks", "segments_compacted", "bootstrap_from_snapshot",
                    "torn_ignored", "foreign_context_ignored", "chain_break_refused", "op_put_cand",
                    "op_create_cand", "observed_moves", "carrier_conflict_files", "double_fault_losses",
                    "blind_finder_delete_no_tombstone", "materialized_before_delete", "stale_files_written"]
            ex = {k: s.get(k, 0) for k in keys if s.get(k)}
            note(f"f {mode}: {r['histories']} histories (amended), violating {r['violating']} {r['violations']}, "
                 f"max settle rounds {r['max_rounds']}. Exercised: {json.dumps(ex)}")
            self.assertEqual(r["violating"], 0, r["examples"])
        note(f"f total random histories with the amended rules: {tot}, 0 violations")

    def test_g_as_written_and_ablations(self):
        for mode in ("plainkeep", "carrier"):
            r = H.run_many(N_ABLATE, mode, K.R1_AS_WRITTEN, seed0=50_000)
            note(f"g {mode} R1/R4 AS WRITTEN: {r['violating']}/{N_ABLATE} histories violate {r['violations']}")
            for f in K.AMENDED:
                if K.AMENDED[f] == K.R1_AS_WRITTEN[f]:
                    continue
                r = H.run_many(N_ABLATE, mode, dict(K.AMENDED, **{f: False}), seed0=50_000)
                note(f"g {mode} amended minus {f}: {r['violating']}/{N_ABLATE} {r['violations']}")


if __name__ == "__main__":
    unittest.main(verbosity=1, exit=False)
