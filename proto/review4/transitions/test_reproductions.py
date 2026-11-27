"""Step 1: the four failures, reproduced on COPIED 0.7 code (copy07/, unmodified)."""
import json
import unittest

import repro_07 as R


def result(name, **kw):
    print(f"RESULT {name} " + json.dumps(kw, sort_keys=True, default=sorted), flush=True)


class Reproduce07(unittest.TestCase):
    def test_1a_two_offline_transitions_same_epoch(self):
        r = R.repro_1a()
        self.assertEqual(r["laptop_active"], ["T-laptop"])
        self.assertEqual(r["desktop_active"], ["T-desktop"])
        self.assertEqual(r["laptop_epoch"], r["desktop_epoch"])
        self.assertEqual(r["late_op_candidates"], 2)            # an epoch-1 op names two transitions
        result("1a", **r)

    def test_1b_coordinator_lost(self):
        r = R.repro_1b()
        self.assertTrue(r["survivor_states_identical_across_variants"])
        for v in ("none", "retire", "abort"):
            self.assertFalse(r[v]["survivor_can_decide"])
            self.assertFalse(r[v]["survivors_see_retire"] or r[v]["survivors_see_abort"])
        result("1b", **r)

    def test_1c_foreign_file_satisfies_activation(self):
        r = R.repro_1c()
        self.assertTrue(r["desktop_activated"])
        self.assertFalse(r["foreign_hash_in_inventory"] or r["foreign_hash_in_log"])
        self.assertTrue(r["foreign_still_served"])
        result("1c", **r)

    def test_1d_inplace_edit_after_pin(self):
        r = R.repro_1d()
        self.assertTrue(r["edit"]["same_inode"] and r["edit"]["same_size"] and r["edit"]["same_mtime_ns"])
        self.assertTrue(r["manifest_verifies"])
        self.assertFalse(r["restored"]["consistent"])
        result("1d", **r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
