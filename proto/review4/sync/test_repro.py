"""Part 1 and its rerun: the four failures on copied 0.7 code (v07/), then on the R13/R19 model.
python3 -B test_repro.py   (about 10 s)"""
import json
import unittest

import repro07 as R
import scenarios as S

NOTES = []


def note(s):
    NOTES.append(s)
    print("  " + s)


class Reproduce07(unittest.TestCase):
    def test_1a_one_file_exclusion(self):
        r = R.repro_a()
        note("1a 0.7: " + json.dumps(r, sort_keys=True))
        self.assertEqual(r["replicas_with_tombstone"], 3)

    def test_1b_copy_and_rollback(self):
        r = R.repro_b_copy()
        note("1b 0.7 copied .plainkeep/: " + json.dumps(r, sort_keys=True))
        self.assertTrue(r["same_dot"] and r["both_chains_valid"])
        self.assertGreater(r["distinct_store_digests"], 1)
        r = R.repro_b_rollback()
        note("1b 0.7 rollback: " + json.dumps(r, sort_keys=True))
        self.assertTrue(r["same_dot"])
        self.assertEqual(r["distinct_store_digests"], 1)    # the 0.7 digest cannot even see the divergence

    def test_1c_phone_checkpoint(self):
        r = R.repro_c()
        note("1c 0.7: " + json.dumps(r, sort_keys=True))
        self.assertEqual(r["runs_losing_rows"], r["trials"])

    def test_1d_arrival_put(self):
        r = R.repro_d()
        note("1d Core r7 §7 rule on 0.7 code: " + json.dumps(r, sort_keys=True))
        self.assertGreater(r["superseded_by_arrival_put_of_unseen"], 0)


class RerunR13R19(unittest.TestCase):
    def test_1a(self):
        for ad in (False, True):
            r = S.new_a(adapter=ad)
            note(f"1a R13 (adapter {ad}): " + json.dumps(r, sort_keys=True))
            self.assertEqual(r["delete_ops"], 0)
            self.assertTrue(r["file_present"]["A"] and r["file_present"]["C"])
            self.assertTrue(r["after_include_present_everywhere"])

    def test_1b(self):
        r = S.new_b_copy()
        note("1b R19 copied .plainkeep/, lock key checked: " + json.dumps(r, sort_keys=True))
        self.assertEqual((r["forked_members"], r["distinct_digests"]), ([], 1))
        self.assertTrue(r["records_alive_everywhere"])
        r = S.new_b_copy(lock_check=False)
        note("1b R19 copied .plainkeep/, same lock key (fork rule): " + json.dumps(r, sort_keys=True))
        self.assertEqual(r["forked_members"], r["fenced"])
        self.assertTrue(r["records_alive_everywhere"] and r["distinct_digests"] == 1)
        r = S.new_b_rollback(vm=True)
        note("1b R19 VM restore (marker restored too, fork rule): " + json.dumps(r, sort_keys=True))
        self.assertTrue(r["same_dot"] and r["fenced"] == [r["member"]] and all(r["alive_everywhere"].values()))
        r = S.new_b_rollback(vm=False)
        note("1b R19 state rollback, machine marker kept: " + json.dumps(r, sort_keys=True))
        self.assertTrue(not r["same_dot"] and all(r["alive_everywhere"].values()))
        r = S.new_b_rollback(vm=True, fence=False)
        note("1b ablation, fork detected but not fenced: " + json.dumps(r, sort_keys=True))
        self.assertFalse(all(r["alive_everywhere"].values()))

    def test_1c(self):
        for kind, gate in (("desktop", True), ("phone", True), ("phone", False)):
            r = S.new_c(peer_kind=kind, gate=gate)
            note(f"1c R19 phone + {kind} peer, {'custody gate' if gate else '0.7 received gate'}: "
                 + json.dumps(r, sort_keys=True))
            if gate:
                self.assertEqual(r["rows_lost"], 0)
            else:
                self.assertGreater(r["rows_lost"], 0)

    def test_1d(self):
        r = S.new_d()
        note("1d R19 carrier owns bytes: " + json.dumps(r, sort_keys=True))
        self.assertEqual((r["body_ops_logged_for_arrivals"], r["values_lost"], r["ops_superseding_a_body"]), (0, 0, 0))


if __name__ == "__main__":
    unittest.main(verbosity=1, exit=False)
