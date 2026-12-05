"""Invariant tests for carrier11.py (PKF 0.11 R43 identity, R48 carrier mode). Run: python3 -B test_carrier11.py"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import carrier11 as c  # noqa: E402

FILE_SYNC = ("syncthing", "dropbox", "obsidian-copy", "obsidian-merge", "icloud")
# The only pre-resolution outcome where an id reference reaches another note: a note copied outside plainkeep
# (Finder, a template) whose original was deleted outside plainkeep; no observer can tell it from a rename.
ALLOWED_MISDIRECT = ("Finder copy holds the id", "template instances share the id")
_BATCH = {}


def batch(name="default", profile="adversarial", **pol):
    key = (name, profile)
    if key not in _BATCH:
        _BATCH[key] = c.random_batch(seeds=range(1, 51), policy_fn=lambda: c.Policy(**pol), profile=profile)
    return _BATCH[key]


class Inv1NoDeleteFromAbsence(unittest.TestCase):
    def test_random(self):
        for kind, a in batch().items():
            self.assertEqual(a["scan_mutations"], 0, kind)
            self.assertEqual(a["engine_deletes"], 0, kind)
            self.assertEqual(a["automatic_id_rewrites"], 0, kind)

    def test_absence_kinds_are_distinct(self):
        for kind in c.KINDS:
            r = c.scenario_absence(kind)
            self.assertEqual(r["engine_deletes"], 0)
            self.assertEqual(r["scan_mutations"], 0)
            self.assertEqual(r["B"], {"X.md": "missing", "Y.md": "ok", "Z.md": "deleted"}, kind)
            self.assertEqual(r["C"]["Y.md"], "ok-unavailable", kind)
            self.assertEqual(r["F"]["Y.md"], "pending-unavailable", kind)
            self.assertEqual(r["F"]["Z.md"], "deleted", kind)


class Inv2RenameEdit(unittest.TestCase):
    def test_offline_rename_and_edit(self):
        for kind in c.KINDS:
            r = c.scenario_rename_edit(kind)
            self.assertEqual(r["misdirect"], 0, kind)
            self.assertTrue(r["phone_edit_kept"], kind)
            if kind == "git":
                self.assertEqual(set(r["resolve"].values()), {"ok"})
            else:
                self.assertEqual(set(r["resolve"].values()), {"held-contested"}, kind)

    def test_concurrent_rename(self):
        for kind in c.KINDS:
            r = c.scenario_concurrent_rename(kind)
            self.assertEqual(r["misdirect"], 0, kind)
            self.assertEqual(set(r["resolve"].values()), {"held-contested"}, kind)

    def test_random_no_silent_misdirect_outside_the_copy_class(self):
        for prof in ("adversarial", "calm"):
            for kind, a in batch(profile=prof).items():
                for cause in a["misdirect_cause_pre"]:
                    self.assertTrue(cause.startswith(ALLOWED_MISDIRECT), (prof, kind, cause))
                for cause in a["misdirect_cause_post"]:   # obsidian-merge: a carrier merge of two notes
                    self.assertTrue(cause.startswith(ALLOWED_MISDIRECT) or kind == "obsidian-merge",
                                    (prof, kind, cause))

    def test_naive_binding_ablation_misdirects(self):
        for kind in c.KINDS:
            self.assertEqual(c.scenario_naive_binding(kind, False)["wrote_to_other_note"], 0)
            self.assertEqual(c.scenario_naive_binding(kind, True)["wrote_to_other_note"], 1)


class Inv3FirstAssignmentRace(unittest.TestCase):
    def test_race(self):
        for kind in c.KINDS:
            for last in "CA":
                for mode in ("none", "detect"):
                    r = c.scenario_race(kind, mode, last)
                    self.assertEqual(r["misdirect"], 0, (kind, mode, last))
                    self.assertEqual(r["ids_distinct"], 2)
                for mode in ("create-with-id", "derived"):
                    r = c.scenario_race(kind, mode, last)
                    self.assertEqual(r["ids_distinct"], 1, (kind, mode))
                    self.assertEqual(set(r["refs"].values()), {"ok"}, (kind, mode))
                r = c.scenario_race(kind, "detect", last)
                self.assertTrue(r["detected_on"], (kind, last))
                if kind != "git":                          # git: detected only on the assigning device
                    self.assertNotIn("missing", r["refs"].values(), (kind, last))
                r = c.scenario_race(kind, "derived", last, phone_edits=True)
                self.assertEqual(r["ids_distinct"], 2, kind)       # derived ids need identical bytes

    def test_detection_then_person(self):
        for kind in FILE_SYNC:
            r = c.scenario_race(kind, "detect", "C")
            self.assertEqual(r["after_person_on_B"], {"ok": 6}, kind)


class Inv4PathReuse(unittest.TestCase):
    def test_distinct_bytes_refused(self):
        for kind in c.KINDS:
            for rev in ("hash", "hash+inode"):
                for where in ("local", "remote"):
                    r = c.scenario_path_reuse(kind, rev, False, where)
                    self.assertEqual(r["agent_write"], "refused-stale", (kind, rev, where))
                    self.assertEqual(r["edit_landed_in_new_Untitled_on"], [])

    def test_identical_bytes_is_a_violation_path_refs_cannot_prevent(self):
        for kind in c.KINDS:
            self.assertEqual(c.scenario_path_reuse(kind, "hash", True, "local")["agent_write"], "written")
            self.assertEqual(c.scenario_path_reuse(kind, "hash", True, "remote")["agent_write"], "written")
            self.assertEqual(c.scenario_path_reuse(kind, "hash+inode", True, "local")["agent_write"],
                             "refused-stale")
            r = c.scenario_path_reuse(kind, "hash+inode", True, "remote")
            self.assertEqual(r["agent_write"], "written", kind)       # nothing changed on A: undecidable
            self.assertEqual(r["edit_landed_in_new_Untitled_on"], ["A", "B", "C"])

    def test_inode_false_refusal(self):
        for kind in c.KINDS:
            self.assertEqual(c.scenario_false_refusal(kind, "hash")["agent_write"], "written")
            self.assertEqual(c.scenario_false_refusal(kind, "hash+inode")["agent_write"], "refused-stale")


class Inv5Duplicates(unittest.TestCase):
    def test_duplicates(self):
        for kind in c.KINDS:
            for v in ("finder-copy", "finder-copy-hold0", "template", "copy-then-obsidian-delete"):
                r = c.scenario_duplicates(kind, v)
                self.assertEqual(r["to_other_note"], 0, (kind, v))
                self.assertEqual(r["engine_rewrites"], 0, (kind, v))
                self.assertEqual(r["scan_mutations"], 0)
                self.assertEqual(set(r["resolve"].values()), {"held-contested"}, (kind, v))
            self.assertIn("template-has-id", c.scenario_duplicates(kind, "template")["items_B"])
            self.assertIn("id-reappeared", c.scenario_duplicates(kind, "copy-then-obsidian-delete")["items_B"])
            r = c.scenario_duplicates(kind, "copy-then-finder-delete")    # the residual: looks like a rename
            self.assertEqual(r["to_other_note"], 3, kind)
            self.assertEqual(r["engine_rewrites"], 0)


class Inv6Rows(unittest.TestCase):
    def test_fresh_peer(self):
        for kind in c.KINDS:
            r = c.scenario_fresh_peer(kind)
            self.assertEqual(r["missing_ops"], 0, kind)
            self.assertEqual(r["ops_applied"], r["ops_generated"], kind)
            self.assertTrue(r["table_equal_B"] and r["tables_equal_all"], kind)
            self.assertEqual(r["markdown_ops_in_log"], 0)
            self.assertGreater(r["dup_skips"], 0)

    def test_random(self):
        for kind, a in batch().items():
            self.assertEqual(a["fresh_missing_ops"], 0, kind)
            self.assertEqual(a["fresh_table_unequal"], 0, kind)
            self.assertEqual(a["tables_unequal"], 0, kind)
            self.assertEqual(a["markdown_ops_in_log"], 0, kind)
            self.assertEqual(a["not_converged"], 0, kind)


class Inv7Versus010(unittest.TestCase):
    def test_reported_not_recovered(self):
        for kind in FILE_SYNC:
            self.assertEqual(c.scenario_rename_edit(kind)["resolve"]["B"], "held-contested")  # 0.10: recovered
            self.assertEqual(c.scenario_concurrent_rename(kind)["resolve"]["B"], "held-contested")
        v10 = {}
        for a in batch().values():
            for k, n in a["v10"].items():
                v10[k] = v10.get(k, 0) + n
        self.assertTrue(any(k.startswith("missing (absent") for k in v10))


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":
        os.execve(sys.executable, [sys.executable, "-B"] + sys.argv,
                  dict(os.environ, PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1"))
    unittest.main(verbosity=1)
