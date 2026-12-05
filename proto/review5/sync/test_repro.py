"""Reproductions on the copied 0.9 code (v09/, unchanged) and a 0.9-faithful editor model.

R33a  carrier mode, a collection rename done as plain verified moves (what 0.9 allows a person to do instead
      of a transition): 50 records docs/ -> wiki/, the phone offline with 5 edits at docs/, then desktop B edits 2
      of those 5 at wiki/. Also with a deletion adapter, A->B->C, and two devices renaming at once.
R33b  the 0.9 way: a transition (lineage model copied from review4/transitions): blocked while one member
      (the phone in a drawer) never promises; unblocked only by a retirement ceremony, after which the phone's
      offline edit is evidence, not an edit.
R34   an independent engine (CLI/MCP) commits plans to an open note through the writer lease while the editor
      holds unsaved text (policy v09), against 0.9's only covered route, the plugin's own save-first plan.
"""
import common  # noqa: F401  (paths)
import unittest

common.deterministic()

import lineage as L                      # noqa: E402
import owner10 as O                      # noqa: E402
import scen33 as S                       # noqa: E402
from paths10 import V09                  # noqa: E402

raw = common.Raw("repro")


def per_replica(o):
    return {k: (v / 3 if isinstance(v, int) and k not in ("n_violations",) else v) for k, v in o.items()
            if k not in ("stats", "violations")}


class Repro(unittest.TestCase):
    def test_r33a_plain_moves_with_a_late_edit(self):
        for adapter in (False, True):
            o = S.collection_rename(V09, adapter=adapter)
            raw(f"R33a 0.9 plain moves, 50 records, 5 late edits at docs/, 2 also edited at wiki/ "
                f"(adapter={adapter}); counts summed over A, B, C", o)
            self.assertEqual(o["dup_ids"], 15)                 # 5 records twice, on each of 3 replicas
            self.assertEqual(o["old_paths_back"], 15)          # docs/ is back with those 5 files
            self.assertEqual(o["edit_not_in_record"], 15)      # the record the engine indexes lacks the edit
            self.assertEqual(o["edit_lost"], 0)                # bytes still exist, at the stray path
            self.assertEqual(o["review_items"], [])            # nothing tells the person
        o = S.renamed_again(V09)
        raw("R33a 0.9 renamed twice (docs->wiki->kb) while the phone edits at docs/", o)
        self.assertEqual(o["dup_ids"], 15)
        o = S.concurrent_renames(V09)
        raw("R33a 0.9 A renames docs->wiki while B renames docs->notes (+ d3->d3b, 3 edits in notes/)", o)
        self.assertEqual(o["folders_on_A"].get("wiki"), 30)
        self.assertEqual(o["folders_on_A"].get("notes"), 30)   # every record twice
        o = S.months_offline(V09)
        raw("R33a 0.9 phone offline 4 months (5 late edits), docs->wiki->kb, B edits 2, compaction on", o)
        self.assertGreater(o["dup_ids"], 0)
        o = S.managed_mode()
        raw("R33a 0.9 MANAGED mode, phone's plugin edits offline + 20 moves (already fine)", o)
        self.assertEqual(o["edits_shown_at_new_path"], 5)
        self.assertEqual(o["dup_ids"], 0)

    def test_r33b_transition_blocks(self):
        sim = L.Sim(1)
        a, b, c = sim.ms["a"], sim.ms["b"], sim.ms["c"]
        sim.sync_all()
        c.online = False                                       # the phone in a drawer
        sim.user_write(c, "r1")                                # its offline edit
        T = a.propose(sim.rng)
        blocked = 0
        for _ in range(300):
            for m in (a, b):
                m.tick()
            sim.sync_all()
            blocked += not a.v().admitted(T)
        ok = sim.retire("a", ["c"])                           # the ceremony: every other member online
        for _ in range(5):
            for m in (a, b):
                m.tick()
            sim.sync_all()
        void = T in a.v().withdrawn
        T2 = a.propose(sim.rng)
        for _ in range(30):
            for m in (a, b):
                m.tick()
            sim.sync_all()
        c.online = True
        sim.sync_all()
        res = {"rounds_blocked_of_300": blocked, "retired_by_ceremony": ok, "first_proposal_void": void,
               "replanned_and_admitted": a.v().admitted(T2), "active_on_a_b": [a.active == T2, b.active == T2],
               "phone_fenced": c.fenced(), "phone_edit_kept_as_evidence_not_value": len(a.evidence)}
        raw("R33b 0.9 transition with a member that never promises", res)
        self.assertEqual(blocked, 300)
        self.assertTrue(ok and void and res["replanned_and_admitted"])
        self.assertEqual(res["phone_edit_kept_as_evidence_not_value"], 1)

    def test_r34_independent_engine_and_editor_buffer(self):
        v = O.run("v09", "healthy", 300)
        raw("R34 0.9: CLI/MCP engine takes the writer lease and writes an open note with unsaved text (300 "
            "trials, half overlapping the typed line)", v)
        p = O.run("v09_plugin", "healthy", 300)
        raw("R34 0.9: the same plans routed by the plugin (save views, then Vault.process with the token)", p)
        n = O.run("v09", "no_plugin", 300)
        raw("R34 0.9: Obsidian open with the plugin disabled", n)
        self.assertGreater(v["garbled"], 0.9 * v["overlapping"])
        self.assertEqual(p["garbled"], 0)
        self.assertEqual(p["refused"] + p["done"], 300)

    @classmethod
    def tearDownClass(cls):
        raw.save()


if __name__ == "__main__":
    unittest.main(verbosity=2)
