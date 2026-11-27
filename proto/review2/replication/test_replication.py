"""Tests for D3 (one replication authority per encoding) and D4 (deletion ledger, restore).

Run: python3 test_replication.py   (stdlib only; prints measurements, writes results.json)
"""
import json
import os
import sys
import unittest
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from repl import Sim, is_conflict_name, mk, parse, sha  # noqa: E402

KINDS = ["obsidian", "syncthing", "icloud"]
MEASURE = {}


def two_edits(mode, kind, order=("laptop", "phone", "laptop", "phone"), **kw):
    s = Sim(mode, kind, **kw)
    L, P = s.reps["laptop"], s.reps["phone"]
    i = s.create(L)
    s.settle()
    s.edit(L, f"{i}.md")
    s.edit(P, f"{i}.md")
    for r in order:
        s.visit(s.reps[r])
    ok, rounds = s.settle()
    return s, i, ok, rounds


def ids_of(s, rep="laptop"):
    return [parse(t)[0] for t in s.md_view(s.reps[rep]).values()]


def note_with_history(mode, kind, **kw):
    """n1 exists on all replicas after two edits; phone takes a backup of that state."""
    s = Sim(mode, kind, **kw)
    L, P = s.reps["laptop"], s.reps["phone"]
    i = s.create(L)
    s.settle()
    s.edit(L, f"{i}.md")
    s.settle()
    s.backup(P)
    return s, i


def delete_everywhere(s, i):
    s.delete(s.reps["laptop"], f"{i}.md")
    s.settle()


class ReproduceR5(unittest.TestCase):
    """r5 rules: Markdown is carried AND sent as segments, no echo detection, no ledger."""

    def test_obsidian_merge_becomes_new_causal_writes(self):
        s, i, ok, rounds = two_edits("r5", "obsidian")
        files = sorted(s.md_view(s.reps["laptop"]))
        total_dots = sum(r.dev.stats["dots"] for r in s.reps.values())
        MEASURE["r5_obsidian"] = {"converged": ok, "rounds": rounds, "files": files,
                                  "dots_total": total_dots, "dots_for_carrier_text": len(s.nonuser),
                                  "user_edits": 2}
        self.assertGreater(len(s.nonuser), 0, "merged file was scanned as a new write")
        self.assertGreater(len(files), 1, "a stale/derived copy survives next to the merged note")
        # the stale conflict copies carry ids that exist as records of their own
        self.assertTrue(any("--" in x for x in ids_of(s)))

    def test_syncthing_conflict_file_duplicates_record(self):
        s, i, ok, rounds = two_edits("r5", "syncthing")
        MEASURE["r5_syncthing"] = {"converged": ok, "rounds": rounds,
                                   "files": sorted(s.md_view(s.reps["laptop"])),
                                   "dots_for_carrier_text": len(s.nonuser), "violations": s.check()}
        bad = s.check()
        self.assertTrue(bad or len(s.nonuser) > 0, "r5 must show a problem with a Syncthing conflict file")

    def test_r5_random_control(self):
        bad = Counter()
        n = 0
        for seed in range(300):
            for kind in KINDS:
                n += 1
                v, _ = history(seed, "r5", kind)
                for x in v:
                    bad[x.split(":")[0]] += 1
                if v:
                    bad["histories_with_any_violation"] += 1
        MEASURE["r5_random"] = {"histories": n, **bad}
        self.assertGreater(bad["histories_with_any_violation"], 0)

    def test_stale_restore_resurrects_without_ledger(self):
        for kind in KINDS:
            s, i = note_with_history("carrier", kind, ledger=False)
            delete_everywhere(s, i)
            s.restore(s.reps["phone"], s.reps["phone"].snaps[0], "overlay", False)
            s.settle()
            alive = [r for r in s.reps if f"{i}.md" in s.reps[r].files]
            MEASURE.setdefault("no_ledger_resurrection", {})[kind] = alive
            self.assertEqual(len(alive), 3, f"{kind}: without a ledger the restore resurrects the note")


class D3Carrier(unittest.TestCase):
    def test_concurrent_edits_no_double_decision(self):
        out = {}
        for kind in KINDS:
            s, i, ok, rounds = two_edits("carrier", kind)
            files = sorted(s.md_view(s.reps["laptop"]))
            segs = [p for r in s.reps.values() for p in r.files if p.startswith("plainkeep/sync/")]
            out[kind] = {"converged": ok, "rounds": rounds, "files": files,
                         "dots_for_files": sum(r.dev.stats["dots"] for r in s.reps.values()),
                         "file_segments": len(segs),
                         "unknown_observations": sum(r.dev.stats["unknown_obs"] for r in s.reps.values()),
                         "folded": sum(r.dev.stats["folded"] for r in s.reps.values()),
                         "carrier": dict(s.carrier.stats)}
            self.assertTrue(ok)
            self.assertEqual(s.check(), [])
            self.assertEqual(out[kind]["dots_for_files"], 0)
            self.assertEqual(segs, [], "carrier mode writes no segments for file records")
            ids = ids_of(s)
            self.assertEqual(len(ids), len(set(ids)))
            txt = "".join(s.md_view(s.reps["laptop"]).values())
            self.assertIn("T2", txt)
            self.assertIn("T3", txt)
            if kind == "obsidian":
                self.assertEqual(files, [f"{i}.md"])
            else:
                self.assertEqual(len(files), 2)                       # main + PKF conflict sibling
                self.assertTrue(all(not is_conflict_name(f) for f in files))
                sib = [parse(t)[0] for p, t in s.md_view(s.reps["laptop"]).items() if "--conflict-" in p]
                self.assertTrue(sib[0].startswith(f"{i}--"))
        MEASURE["d3_carrier_concurrent_edit"] = out

    def test_all_orders_of_three_replicas(self):
        import itertools
        n = bad = 0
        for kind in KINDS:
            for order in itertools.permutations(["laptop", "phone", "desktop"]):
                s = Sim("carrier", kind)
                i = s.create(s.reps["laptop"])
                s.settle()
                for r in s.reps.values():
                    s.edit(r, f"{i}.md")
                for r in list(order) * 2:
                    s.visit(s.reps[r])
                ok, _ = s.settle()
                n += 1
                if not ok or s.check():
                    bad += 1
        MEASURE["d3_three_way_orders"] = {"histories": n, "violations": bad}
        self.assertEqual(bad, 0)

    def test_echo_detection(self):
        s = Sim("carrier", "obsidian")
        L = s.reps["laptop"]
        i = s.create(L)
        s.settle()
        p = f"{i}.md"
        v1 = L.files[p]
        s.edit(L, p)
        L.tick()
        before = dict(L.dev.stats)
        L.write(p, v1)                      # old known bytes delivered again
        L.tick()
        self.assertEqual(L.dev.stats["unknown_obs"], before["unknown_obs"])
        self.assertEqual(L.dev.stats["echo"], before["echo"] + 1)
        self.assertEqual(L.dev.stats["dots"], 0)

    def test_plainkeep_mode_no_carrier(self):
        for kind in KINDS:
            s, i, ok, rounds = two_edits("plainkeep", kind)
            files = sorted(s.md_view(s.reps["laptop"]))
            MEASURE.setdefault("plainkeep_concurrent_edit", {})[kind] = {"converged": ok, "files": files,
                "dots": sum(r.dev.stats["dots"] for r in s.reps.values())}
            self.assertTrue(ok)
            self.assertEqual(s.check(), [])
            self.assertEqual(len(files), 2)
            self.assertEqual(sum(r.dev.stats["dots"] for r in s.reps.values()), 3)   # the create and the two user edits, nothing else


class D4Ledger(unittest.TestCase):
    MODES = [("carrier", k) for k in KINDS] + [("plainkeep", "obsidian")]

    def test_stale_restore_goes_to_trash(self):
        out = {}
        for mode, kind in self.MODES:
            s, i = note_with_history(mode, kind)
            delete_everywhere(s, i)
            P = s.reps["phone"]
            s.restore(P, P.snaps[0], "overlay", False)
            s.settle()
            self.assertEqual(s.check(), [], (mode, kind))
            for r in s.reps.values():
                self.assertNotIn(f"{i}.md", r.files, (mode, kind))
            self.assertTrue(any(k == "restored-old-bytes" for k, _, _ in P.dev.review), (mode, kind))
            self.assertEqual(len(P.dev.trash), 1)
            out[f"{mode}/{kind}"] = {"trash": len(P.dev.trash), "review": P.dev.review[0][0],
                                      "ledger_conflicts": s.carrier.stats["ledger_conflicts"]}
            self.assertEqual(s.carrier.stats["ledger_conflicts"], 0)
        MEASURE["d4_stale_restore"] = out

    def test_git_checkout_of_old_version(self):
        for mode, kind in self.MODES:
            s, i = note_with_history(mode, kind)
            delete_everywhere(s, i)
            P = s.reps["phone"]
            s.restore(P, P.snaps[0], "git", False)
            s.settle()
            self.assertEqual(s.check(), [], (mode, kind))
            self.assertTrue(all(f"{i}.md" not in r.files for r in s.reps.values()))

    def test_restore_with_old_mtime(self):
        for mode, kind in self.MODES:
            s, i = note_with_history(mode, kind)
            delete_everywhere(s, i)
            P = s.reps["phone"]
            s.restore(P, P.snaps[0], "overlay", True)
            s.settle()
            self.assertEqual(s.check(), [], (mode, kind))
            self.assertTrue(all(f"{i}.md" not in r.files for r in s.reps.values()))

    def test_edit_after_restore_is_kept_and_flagged(self):
        for mode, kind in self.MODES:
            s, i = note_with_history(mode, kind)
            delete_everywhere(s, i)
            P = s.reps["phone"]
            s.restore(P, P.snaps[0], "overlay", False)
            s.edit(P, f"{i}.md")                                   # edited before the engine looked
            s.settle()
            self.assertEqual(s.check(), [], (mode, kind))
            for r in s.reps.values():
                self.assertIn(f"{i}.md", r.files, (mode, kind))
                self.assertIn("T3", r.files[f"{i}.md"])
            flagged = [k for r in s.reps.values() for k, _, _ in r.dev.review]
            self.assertIn("edited-after-delete", flagged, (mode, kind))

    def test_device_state_lost(self):
        for mode, kind in self.MODES:
            s, i = note_with_history(mode, kind)
            P = s.reps["phone"]
            # phone goes away with the old note, loses its .plainkeep/ and the carrier forgets it too
            s.delete(s.reps["laptop"], f"{i}.md")
            for r in ("laptop", "desktop"):
                s.visit(s.reps[r])
            P.tick()
            P.lose_dev()
            s.carrier.forget(P)
            s.settle()
            self.assertEqual(s.check(), [], (mode, kind))
            self.assertTrue(all(f"{i}.md" not in r.files for r in s.reps.values()), (mode, kind))

    def test_device_state_lost_then_edit_is_not_overwritten(self):
        s, i = note_with_history("carrier", "obsidian")
        P = s.reps["phone"]
        s.delete(s.reps["laptop"], f"{i}.md")
        for r in ("laptop", "desktop"):
            s.visit(s.reps[r])
        P.lose_dev()
        s.edit(P, f"{i}.md")
        s.settle()
        self.assertEqual(s.check(), [])
        self.assertIn(f"{i}.md", s.reps["laptop"].files)             # an edit the ledger does not list is kept

    def test_ledger_regression_is_healed(self):
        # git checkout of an old tree rewinds a ledger file; the writer and every peer re-publish the lines
        for mode, kind in self.MODES:
            s = Sim(mode, kind)
            L, P = s.reps["laptop"], s.reps["phone"]
            a, b = s.create(L), s.create(L)
            s.settle()
            s.delete(L, f"{a}.md")
            s.settle()
            s.backup(P)                                              # holds laptop.jsonl with one line
            s.delete(L, f"{b}.md")
            s.settle()
            s.restore(P, P.snaps[0], "git", False)                   # rewinds laptop.jsonl + brings a.md? (deleted)
            s.settle()
            self.assertEqual(s.check(), [], (mode, kind))
            self.assertEqual(len(L.ledger_lines()), 2, (mode, kind))
            self.assertTrue(all(f"{b}.md" not in r.files for r in s.reps.values()))

    def test_known_gap_delete_not_seen_by_engine(self):
        """If the carrier undoes a delete before the engine ever scanned the absence, no ledger line exists."""
        for blind in (True, False):
            s, i = note_with_history("carrier", "obsidian")
            P = s.reps["phone"]
            s.delete(P, f"{i}.md")
            s.carrier.forget(P)                    # e.g. the carrier re-indexes and re-downloads from the cloud
            if not blind:
                P.tick()                           # a watcher saw the delete
            s.carrier.sync(P)
            s.settle()
            alive = f"{i}.md" in P.files
            MEASURE.setdefault("d4_gap_unseen_delete", {})["engine_blind" if blind else "engine_saw"] = \
                {"alive_after": alive, "ledger_lines": len(P.ledger_lines())}
            self.assertEqual(alive, blind)
            self.assertEqual(len(P.ledger_lines()) > 0, not blind)

    def test_concurrent_delete_and_restore(self):
        # phone restores old bytes while laptop's delete is still in flight: no resurrection
        for mode, kind in self.MODES:
            s, i = note_with_history(mode, kind)
            L, P = s.reps["laptop"], s.reps["phone"]
            s.delete(L, f"{i}.md")
            s.restore(P, P.snaps[0], "overlay", False)
            for r in ("phone", "laptop", "phone", "laptop", "desktop"):
                s.visit(s.reps[r])
            s.settle()
            self.assertEqual(s.check(), [], (mode, kind))
            self.assertTrue(all(f"{i}.md" not in r.files for r in s.reps.values()), (mode, kind))


# ---------------------------------------------------------------- property test
def history(seed, mode, kind):
    s = Sim(mode, kind, seed)
    rng, names = s.rng, sorted(s.reps)
    s.create(s.reps[names[0]])
    ops = Counter()
    w = [("create", 7), ("edit", 22), ("del", 6), ("row", 8), ("rowdel", 3), ("tick", 6), ("sync", 10),
         ("visit", 18), ("backup", 4), ("restore", 5), ("losedev", 1.5), ("forget", 1.5)]
    for _ in range(rng.randint(15, 45)):
        rep = s.reps[rng.choice(names)]
        a = rng.choices([x for x, _ in w], [y for _, y in w])[0]
        mains = s.main_files(rep)
        if a == "create":
            s.create(rep)
        elif a == "edit" and mains:
            s.edit(rep, rng.choice(mains))
        elif a == "del" and mains:
            s.delete(rep, rng.choice(mains))
        elif a == "row":
            rep.user_row(f"r{rng.randint(1, 3)}", s.rtoken())
        elif a == "rowdel":
            rep.user_row_del(f"r{rng.randint(1, 3)}")
        elif a == "tick":
            rep.tick()
        elif a == "sync":
            s.visit(rep)                                  # a watcher keeps the engine in step with the folder
        elif a == "visit":
            s.visit(rep)
        elif a == "backup":
            s.visit(rep)
            s.backup(rep)
        elif a == "restore" and rep.snaps:
            s.visit(rep)
            watcher = rng.random() < 0.6                 # a file watcher scans the restore at once
            s.restore(rep, rng.choice(rep.snaps), rng.choice(["overlay", "git"]), rng.random() < 0.3, watcher)
            if not watcher and rng.random() < 0.5 and s.main_files(rep):
                s.edit(rep, rng.choice(s.main_files(rep)))      # edit built on restored bytes, unscanned
        elif a == "losedev":
            rep.tick()
            rep.lose_dev()
        elif a == "forget":
            s.carrier.forget(rep)
        else:
            continue
        ops[a] += 1
    ok, rounds = s.settle()
    v = s.check()
    if not ok:
        v.append("no convergence")
    stats = Counter(ops)
    for r in s.reps.values():
        for k, x in r.dev.stats.items():
            stats["dev_" + k] += x
    stats.update({"carrier_" + k: x for k, x in s.carrier.stats.items()})
    stats["ledger_heals"] = s.heals
    alive = {parse(x)[0] for x in s.md_view(s.reps["laptop"]).values() if parse(x)}
    stats["user_deletes"] = len(s.deleted)
    stats["blind_deletes"] = len(s.blind)
    stats["blind_deletes_resurrected"] = len(s.blind & alive)
    stats["deleted_ids_alive_with_review"] = len((s.deleted - s.blind) & alive)
    stats["restore_overwritten_tokens_exempt"] = len(s.exempt_window)
    stats["rounds"] = rounds
    stats["max_rounds"] = rounds
    return v, stats


class Property(unittest.TestCase):
    def test_random_histories(self):
        total, fails, agg = 0, [], Counter()
        per = {}
        for mode, kind, n in [("carrier", "obsidian", 600), ("carrier", "syncthing", 600),
                              ("carrier", "icloud", 600), ("plainkeep", "obsidian", 600)]:
            bad, stats_all, maxr = 0, Counter(), 0
            for seed in range(n):
                v, st = history(seed, mode, kind)
                total += 1
                maxr = max(maxr, st.pop("max_rounds"))
                st.pop("rounds")
                stats_all.update(st)
                if v:
                    bad += 1
                    fails.append((mode, kind, seed, v[:2]))
            per[f"{mode}/{kind}"] = {"histories": n, "violations": bad, "max_settle_rounds": maxr,
                                      **{k: v for k, v in sorted(stats_all.items())}}
            agg.update(stats_all)
        MEASURE["property"] = {"total_histories": total, "failing": len(fails), "per_config": per}
        self.assertEqual(fails[:5], [], f"{len(fails)} of {total} histories violate an invariant")


if __name__ == "__main__":
    prog = unittest.main(exit=False, verbosity=2)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json"), "w") as f:
        json.dump(MEASURE, f, indent=1, sort_keys=True, default=str)
    print(json.dumps(MEASURE, indent=1, sort_keys=True, default=str))
    sys.exit(0 if prog.result.wasSuccessful() else 1)
