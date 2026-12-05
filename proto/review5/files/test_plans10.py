"""R29: drafts are normal; a plan is refused only for faults it introduces.   python3 -B test_plans10.py"""
import sys
import unittest

import plans10 as P
import records10 as R

B = lambda s: s.encode()        # noqa: E731


def rec(t, i, body="", extra=""):
    return B(f"---\ntype: {t}\nid: {i}\n{extra}---\n{body}")


def vault(**kw):
    v = R.init_files()
    v.update({"notes/kitchen.md": rec("note", "pk_k", "Plan in [[Kitchen plan]] and [[cupboards]].\n"),
              "notes/cupboards.md": rec("note", "pk_c", "Cupboards.\n"),
              "notes/hub-x.md": rec("hub", "pk_hx", "# X\n"),
              "notes/child.md": rec("note", "pk_ch", "Child.\n", 'up: "[[hub-x]]"\n'),
              "notes/orphan.md": rec("note", "pk_o", "Old.\n", 'up: "[[gone-hub]]"\n')})
    v.update(kw)
    return v


SOURCE = {"sources/2026/paper.md": rec("source", "pk_s", "A paper about [[cupboards]].\n", "created: 2026-11-28\n")}


class Gate(unittest.TestCase):
    def test_sol1_fixed_unrelated_draft_link_does_not_block(self):
        v = vault()
        self.assertFalse(P.gate09(R.apply(v, SOURCE))["ok"])          # 0.9: refused by [[Kitchen plan]] elsewhere
        g = P.gate10(v, SOURCE)
        self.assertEqual((g["ok"], g["introduced"], g["diagnostics"]), (True, {}, {}))

    def test_a_draft_link_in_the_plan_is_a_diagnostic(self):
        w = {"notes/cupboards.md": rec("note", "pk_c", "Cupboards. Later: [[hinges]].\n")}
        g = P.gate10(vault(), w)
        self.assertEqual((g["ok"], g["diagnostics"]), (True, {"notes/cupboards.md": [("unresolved", "hinges")]}))

    def test_a_broken_relation_it_adds_is_refused(self):
        w = {"notes/cupboards.md": rec("note", "pk_c", "Cupboards.\n", 'up: "[[nowhere]]"\n')}
        g = P.gate10(vault(), w)
        self.assertEqual((g["ok"], g["introduced"]), (False, {"notes/cupboards.md": [("relation-missing", "nowhere")]}))

    def test_a_broken_relation_already_there_does_not_block_an_edit(self):
        w = {"notes/orphan.md": rec("note", "pk_o", "Old. Edited.\n", 'up: "[[gone-hub]]"\n')}
        self.assertTrue(P.gate10(vault(), w)["ok"])

    def test_a_duplicate_id_it_adds_is_refused(self):
        w = {"notes/new.md": rec("note", "pk_c", "Copy.\n")}
        self.assertEqual(P.gate10(vault(), w)["introduced"]["notes/new.md"], [("duplicate-id", "pk_c")])

    def test_F13_faults_on_records_it_does_not_change_staged_fails(self):
        w = {"notes/hub-x.md": None}                                   # delete a record another relates to
        st = P.gate10(vault(), w, staged=True)
        self.assertTrue(st["ok"])                                      # staged: only the records it changes count
        am = P.gate10(vault(), w)
        self.assertEqual((am["ok"], am["introduced"]), (False, {"notes/child.md": [("relation-missing", "hub-x")]}))

    def test_F13_a_name_that_makes_another_records_link_ambiguous_is_repaired_in_the_plan(self):
        v = vault(**{"plainkeep/vault.md": B("---\ntype: vault\nid: pk_v\nadopted: [\"legacy/**\"]\n---\n"),
                     "legacy/setup.md": rec("note", "pk_ls", "Old setup.\n"),
                     "legacy/guide.md": rec("note", "pk_lg", "Read [[setup]] first.\n")})
        w = {"notes/setup.md": rec("note", "pk_ns", "New setup.\n")}  # an agent creates it with this exact name
        st = P.gate10(v, w, staged=True)
        self.assertEqual((st["ok"], st["repairs"]), (True, {}))       # staged: silently ambiguous afterwards
        am = P.gate10(v, w)
        self.assertTrue(am["ok"])
        self.assertEqual(am["repairs"], {"legacy/guide.md": rec("note", "pk_lg", "Read [[legacy/setup]] first.\n")})


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=1).result
    sys.exit(0 if r.wasSuccessful() else 1)
