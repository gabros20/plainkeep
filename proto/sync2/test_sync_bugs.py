"""Failing repros for kernel/sync.py (unchanged). Each test states the behaviour the design requires.

  python3 -m unittest -v test_sync_bugs        # from proto/sync2 (stdlib only, python 3.9+)

Class Original runs them on kernel/sync.py and expects each to FAIL (unittest.expectedFailure, so the suite
is green while the bugs stand: if one starts passing, unittest reports an unexpected success).
Class Fixed runs the same tests on sync_fixed.py, where they must pass.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import codec  # noqa: E402
import sync as orig  # noqa: E402  (a copy of kernel/sync.py, byte-identical; run_scenarios checks that)
import sync_fixed  # noqa: E402


class Cases:
    S = None

    def pair(self):
        a, b = self.S.Replica("A"), self.S.Replica("B")
        a.save("r", {"type": "note", "id": "r", "title": "base"}, body="x")
        b.pull(a)
        return a, b

    def test_bug1_list_valued_header_key_materializes(self):
        """BUG 1: `tags: [a, b]` makes materialize raise TypeError (unhashable list) - with a single writer, no concurrency."""
        a, _ = self.pair()
        a.save("r", {"tags": ["a", "b"]})
        self.assertEqual(dict(a.view("r")[0])["tags"], ["a", "b"])

    def test_bug2_concurrent_values_of_different_types(self):
        """BUG 2: `true` against "yes" (or null, number, list) raises TypeError in sorted(); spec: greatest canonical rendering."""
        a, b = self.pair()
        a.save("r", {"flag": True})
        b.save("r", {"flag": "yes"})
        a.pull(b)
        b.pull(a)
        self.assertEqual(a.view("r"), b.view("r"))
        self.assertIs(dict(a.view("r")[0])["flag"], True)             # renders `true` > `"yes"` ('t' > '"')

    def test_bug3_delete_is_invisible_to_a_version_vector(self):
        """BUG 3: Replica.delete mints no dot, so the record's causal context does not change: a delta exchange driven by
        version vectors can never learn of a delete (the in-memory pull() ships whole states, so the prototype tests did not notice)."""
        a, b = self.pair()
        before = set(a.recs["r"].ctx)
        a.delete("r")
        self.assertNotEqual(set(a.recs["r"].ctx), before, "a delete left the causal context unchanged")

    def test_bug4_conflict_copy_name_over_80_characters(self):
        """BUG 4: the spec cuts the slug part so the conflict-copy name fits 80 characters; sync.py never cuts."""
        a, b = self.S.Replica("A"), self.S.Replica("B")
        slug = "s" * 70
        a.save(slug, {"type": "note", "id": slug}, body="one")
        b.pull(a)
        a.save(slug, body="two")
        b.save(slug, body="three")
        a.pull(b)
        names = self.S.materialize(slug, a.recs[slug])
        self.assertTrue(all(len(n) <= 80 for n in names), [len(n) for n in names])


def expect_fail(name):
    f = getattr(Cases, name)

    def wrapper(self):
        return f(self)
    wrapper.__doc__ = f.__doc__
    return unittest.expectedFailure(wrapper)


class Original(Cases, unittest.TestCase):
    S = orig
    test_bug1_list_valued_header_key_materializes = expect_fail("test_bug1_list_valued_header_key_materializes")
    test_bug2_concurrent_values_of_different_types = expect_fail("test_bug2_concurrent_values_of_different_types")
    test_bug3_delete_is_invisible_to_a_version_vector = expect_fail("test_bug3_delete_is_invisible_to_a_version_vector")
    test_bug4_conflict_copy_name_over_80_characters = expect_fail("test_bug4_conflict_copy_name_over_80_characters")


class Fixed(Cases, unittest.TestCase):
    S = sync_fixed


if __name__ == "__main__":
    unittest.main(verbosity=2)
