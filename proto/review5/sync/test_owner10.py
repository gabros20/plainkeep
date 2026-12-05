"""R34 redesign: one write owner per context, against the staged wording and two weaker variants."""
import common  # noqa: F401
import unittest

common.deterministic()

import owner10 as O                       # noqa: E402

raw = common.Raw("owner10")
N = 300
SCEN = ("healthy", "crash", "hang", "race", "exit_mid_plan", "none", "no_plugin")


class Owner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = {}
        for pol in ("staged", "hb", "atomic_only", "amended"):
            for sc in SCEN:
                cls.r[pol, sc] = res = O.run(pol, sc, N)
                raw(f"{pol:11s} {sc:13s}", {k: v for k, v in res.items() if k not in ("trials",)})
        cls.noid = O.run("amended", "exit_mid_plan", N, request_ids=False)
        raw("amended     exit_mid_plan, resubmitted WITHOUT a request id", cls.noid)

    def test_amended_never_garbles_loses_or_doubles(self):
        for sc in SCEN:
            if sc == "no_plugin":
                continue
            r = self.r["amended", sc]
            self.assertEqual(r["garbled"], 0, sc)
            self.assertEqual(r["user_text_lost"], 0, sc)
            self.assertEqual(r["engine_change_lost"], 0, sc)
            self.assertEqual(r["double_applied"], 0, sc)
        self.assertEqual(self.r["amended", "crash"]["done"], N)               # a dead owner is no owner
        self.assertEqual(self.r["amended", "hang"]["stats"].get("applied_after_it_became_a_proposal", 0), 0)
        self.assertEqual(self.r["amended", "exit_mid_plan"]["stats"].get("recovered_steps"), N)

    def test_staged_wording_fails(self):
        self.assertEqual(self.r["staged", "crash"]["proposal"], N)            # stuck until Obsidian restarts
        self.assertGreater(self.r["staged", "hang"]["stats"].get("applied_after_it_became_a_proposal", 0), 0)
        self.assertGreater(self.r["staged", "race"]["garbled"], 0)            # two owners
        self.assertGreater(self.r["hb", "hang"]["garbled"], 0)                # stale heartbeat taken as gone
        self.assertGreater(self.r["atomic_only", "race"]["garbled"], 0)       # one owner, a second host's views
        self.assertGreater(self.noid["double_applied"], 0)

    def test_no_plugin_is_still_the_09_risk(self):
        for pol in ("staged", "amended"):
            self.assertGreater(self.r[pol, "no_plugin"]["garbled"], 0)

    @classmethod
    def tearDownClass(cls):
        raw.save()


if __name__ == "__main__":
    unittest.main(verbosity=2)
