"""Step 3, R17: random histories on the lineage model. Offline proposers, coordinator loss, joins and
retirements mid-transition, abort requests, foreign files in new projections, crashes at every phase.
PK_N scales the main run (default 1000). Each ablation switches one rule off on the same seeds."""
import collections
import json
import os
import time
import unittest

import lineage as L

N = int(os.environ.get("PK_N", 1000))
PHASES = ("propose", "promise", "withdraw", "admit", "decide", "abort-done", "revert", "abort-ack", "activate",
          "ack", "remove-old", "quarantine")
ABLATIONS = {
    "no fence (promise every proposal)": ("no-fence",),
    "0.7 rules (no fence, epoch-only ops, same-id activation, no successor, no frontier)":
        ("no-fence", "epoch-ops", "accept-same-id", "no-successor", "no-frontier"),
    "no successor (only the proposer ever decides)": ("no-successor",),
    "any survivor decides after the coordinator's retirement": ("any-survivor",),
    "no retirement frontier": ("no-frontier",),
    "activation accepts a same-id file": ("accept-same-id",),
    "excuse retired members at admission (no void rule)": ("excuse-admission",),
}


def result(name, **kw):
    print(f"RESULT {name} " + json.dumps(kw, sort_keys=True), flush=True)


def batch(seeds, ablate=(), target=None, **run_kw):
    bad, kinds, ex = 0, collections.Counter(), collections.Counter()
    phases = collections.Counter()
    for seed in seeds:
        S = L.Sim(seed, ablate=ablate, target=target)
        st = S.run(**run_kw)
        r = S.check()
        v = L.violations(r, st)
        if v:
            bad += 1
            kinds.update(v)
        for k, x in r.items():
            if k.startswith("h_") or k == "fenced_tokens":
                ex[k] += x
        ex.update({k: x for k, x in S.stats.items()})
        phases.update(S.crash_phases)
    return bad, dict(kinds), dict(ex), dict(phases)


class Random(unittest.TestCase):
    def test_main(self):
        t = time.time()
        bad, kinds, ex, ph = batch(range(N))
        result("r17-random-main", histories=N, violating=bad, kinds=kinds, exercised=ex, crash_phases=ph,
               seconds=round(time.time() - t, 1))
        self.assertEqual(bad, 0, kinds)

    def test_aborts(self):
        bad, kinds, ex, _ = batch(range(10000, 10000 + N // 3), abort_rate=0.08)
        result("r17-random-aborts", histories=N // 3, violating=bad, kinds=kinds, exercised=ex)
        self.assertEqual(bad, 0, kinds)

    def test_crash_at_every_phase(self):
        out, total_bad, n = {}, 0, max(20, N // 50)
        hits = collections.Counter()
        for ph in PHASES:
            ar = 0.3 if ph in ("revert", "abort-ack", "abort-done") else 0.03
            bad, kinds, ex, phases = batch(range(20000, 20000 + n), target=ph, abort_rate=ar)
            hits.update(phases)
            out[ph] = {"violating": bad, "crashes_here": phases.get(ph, 0)}
            total_bad += bad
        result("r17-random-crash-phases", histories=n * len(PHASES), per_phase=out)
        self.assertEqual(total_bad, 0)
        self.assertTrue(all(hits[p] > 0 for p in PHASES), hits)

    def test_ablations(self):
        n = min(N, 300)
        out = {}
        for name, ab in ABLATIONS.items():
            bad, kinds, _, _ = batch(range(n), ablate=ab)
            out[name] = {"violating": bad, "kinds": kinds}
        result("r17-random-ablations", histories_each=n, **out)
        self.assertGreater(out["no fence (promise every proposal)"]["violating"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
