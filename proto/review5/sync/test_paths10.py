"""R33 redesign: a path change is one ordinary plan; a late edit at a former path is recognised by its id.
Targeted scenarios (each against an ablation) and random carrier histories."""
import common  # noqa: F401
import unittest

common.deterministic()

import hist33 as H                        # noqa: E402
import scen33 as S                        # noqa: E402
from paths10 import R10, V09              # noqa: E402

raw = common.Raw("paths10")
KEYS = ("violating", "with_dups", "dups", "dup_items", "silent_dups", "misplaced", "with_misplaced", "plans",
        "refused")


def clean(o):
    return o["dup_ids"] == 0 and o["old_paths_back"] == 0 and o["edit_lost"] == 0 and o["n_violations"] == 0


class Paths(unittest.TestCase):
    def test_collection_rename(self):
        for adapter in (False, True):
            o = S.collection_rename(R10, adapter=adapter)
            raw(f"collection rename, 50 records, 5 late edits at docs/, 2 of them also edited at wiki/ "
                f"(adapter={adapter}); summed over A, B, C", o)
            self.assertTrue(clean(o))
            self.assertEqual(o["edit_as_sibling"], 6)            # 2 records x 3 replicas
            self.assertEqual(o["edit_not_in_record"], 6)         # exactly those: siblings, by design
            self.assertEqual(o["stats"]["late_edit_applied"], 9)  # 3 records x 3 replicas, as edits
            self.assertEqual(o["stats"]["path_plans"], 1)

    def test_renamed_again(self):
        o = S.renamed_again(R10)
        raw("docs->wiki->kb while the phone edits at docs/", o)
        self.assertTrue(clean(o))
        self.assertEqual(o["edit_not_in_record"], 0)
        o2 = S.renamed_again(dict(R10, chain=False))
        raw("  ablation: a move carries only its own source (no `former` chain)", o2)
        self.assertGreater(o2["dup_ids"], 0)

    def test_concurrent_renames(self):
        for af, bf in (("wiki", "notes"), ("notes", "wiki")):    # A's contract wins / B's contract wins
            o = S.concurrent_renames(R10, b_folder=bf, a_folder=af)
            raw(f"A docs->{af}, B docs->{bf} at once (+ B's d3->d3b, 3 edits by B after its rename)", o)
            self.assertTrue(clean(o))
            self.assertEqual(o["edit_not_in_record"], 0)
            folders = {k: v for k, v in o["folders_on_A"].items() if k != "types"}
            self.assertEqual(list(folders.values()), [30])      # one folder, the shown contract's
            self.assertEqual(list(folders), [o["contract_on_A"]])
            self.assertEqual([p.rsplit("/", 1)[1] for p in o["d3_paths_on_A"]], ["d3b.md"])
        o = S.concurrent_renames(dict(R10, rank=False, follow=False))
        raw("  ablation: 0.9's per-record choice, (depth, sha(path)), and no follow-up", o)
        self.assertGreater(o["misplaced"], 0)
        self.assertEqual(len([k for k in o["folders_on_A"] if k != "types"]), 2)   # the collection is split

    def test_months_offline(self):
        o = S.months_offline(R10)
        raw("phone offline 4 months with 5 edits at docs/; docs->wiki (m1), wiki->kb (m2); B edits 2; "
            "compaction on", o)
        self.assertTrue(clean(o))
        self.assertEqual(o["edit_as_sibling"], 6)
        self.assertGreater(o["ops_dropped_by_compaction"], 0)    # the docs->wiki moves are gone from state
        o2 = S.months_offline(dict(R10, chain=False))
        raw("  ablation: no `former` chain", o2)
        self.assertGreater(o2["dup_ids"], 0)

    def test_managed_mode_unchanged(self):
        o = S.managed_mode()
        raw("managed mode: the same plan of moves with the phone's integrated edits offline", o)
        self.assertEqual(o["edits_shown_at_new_path"], 5)
        self.assertEqual(o["n_violations"], 0)

    def test_random_histories(self):
        r = H.run_many(200, R10)
        raw("random carrier histories, redesign (200)", {k: r[k] for k in KEYS} | {"stats": r["stats"],
                                                                                  "examples": r["examples"]})
        self.assertEqual(r["violating"], 0)                     # 0.9 invariants incl. no lost write
        self.assertEqual(r["silent_dups"], 0)                   # every duplicate has a duplicate-id item
        self.assertEqual(r["misplaced"], 0)
        nf = H.run_many(100, R10, finder_moves=False)
        raw("  same, without Finder moves (100)", {k: nf[k] for k in KEYS})
        self.assertEqual(nf["dups"], 0)
        self.assertEqual(nf["violating"], 0)
        base = H.run_many(100, V09)
        raw("  0.9 baseline, same driver (100)", {k: base[k] for k in KEYS})
        self.assertGreater(base["silent_dups"], 0)
        for lab, f in (("no hold", dict(R10, hold=False)), ("no follow-up", dict(R10, follow=False)),
                       ("no contract siblings", dict(R10, contract_sibs=False)), ("no rank", dict(R10, rank=False)),
                       ("no chain", dict(R10, chain=False))):
            a = H.run_many(100, f)
            raw(f"  ablation {lab} (100)", {k: a[k] for k in KEYS})

    @classmethod
    def tearDownClass(cls):
        raw.save()


if __name__ == "__main__":
    unittest.main(verbosity=2)
