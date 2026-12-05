"""R36: attention items per month by class over a year of ordinary carrier-mode use, with and without age-out."""
import common  # noqa: F401
import unittest

common.deterministic()

import attention as T                    # noqa: E402

raw = common.Raw("attention")


def mean(v):
    return round(sum(v) / len(v), 1)


class Attention(unittest.TestCase):
    def test_weekly_person(self):
        r = T.run(2, None, persona="weekly")
        raw("YEAR x2, person answers on A on Sundays (80 %), no age-out", r)
        self.assertEqual(r["n_violations"], 0)
        raw("  mean per month raised on A", {c: mean(v) for c, v in r["raised_on_A"].items()})
        raw("  mean per month records with an item on A", {c: mean(v) for c, v in r["records_with_an_item_on_A"].items()})
        raw("  mean per month person actions on A", {c: mean(v) for c, v in r["person_actions_on_A"].items()})

    def test_nobody_answers(self):
        out = {}
        for lab, mode, ca in (("no age-out", None, False), ("age-out as staged (logs a delete)", "delete", False),
                              ("age-out guarded (S8) + conflict items close (S9)", "guarded", True)):
            r = T.run(1, mode, persona="never", conflict_age=ca)
            out[lab] = r
            raw(f"YEAR, nobody ever opens the queue: {lab}", r)
            self.assertEqual(r["n_violations"], 0)
            raw("  open on A at month end", {k: v for k, v in r["open_at_month_end"].items() if k.startswith("A:")})
        self.assertGreater(out["no age-out"]["open_at_month_end"]["A:absence"][-1], 20)       # it only grows
        self.assertGreaterEqual(out["age-out as staged (logs a delete)"]["ageout_deletes_not_intended"], 1)
        g = out["age-out guarded (S8) + conflict items close (S9)"]
        self.assertEqual(g["ageout_deletes_not_intended"], 0)
        self.assertLessEqual(max(g["open_at_month_end"]["A:absence"]), 10)

    @classmethod
    def tearDownClass(cls):
        raw.save()


if __name__ == "__main__":
    unittest.main(verbosity=2)
