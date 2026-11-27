"""Step 3: random multi-replica histories in carrier mode.

R3 must hold every invariant on every history: converge, no edit lost (late edits imported), no edit
misdirected, no deletion caused by a transition, no record in two authorities on any replica, no record
vanishing from a replica's view without a user delete, every transition retired or abort-retired once
everyone is back, and an aborted transition leaving untouched folders byte-identical.

The carrier reorders, delays, duplicates and drops-then-redelivers; the phone is offline for long
stretches; crashes hit every engine phase. Contrasts show what each R3 rule buys.
Set PK_N to scale (default 400 histories per transition kind for the main run)."""
import collections
import json
import os
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import sim  # noqa: E402

N = int(os.environ.get("PK_N", "400"))
KINDS = ("f2r", "r2f", "rename")
PHASES = ["ingest", "flush", "plan-publish", "stage", "activate", "ack", "late-import", "inplace", "retire-decide",
          "retire-remove", "abort", "deactivate", "reverse-import", "abort-ack", "abort-remove", "tomb-remove",
          "fold-copy", "absence", "custody-import"]
ABORT_PHASES = {"abort", "deactivate", "reverse-import", "abort-ack", "abort-remove"}


def _keys(o):
    if isinstance(o, dict):
        return {("/".join(map(str, k)) if isinstance(k, tuple) else str(k)): _keys(v) for k, v in o.items()}
    return o


def result(name, **kw):
    print(f"RESULT {name} " + json.dumps(_keys(kw), sort_keys=True, default=str), flush=True)


def one(seed, kind, run_kw=None, ablate=(), target=None, **sim_kw):
    S = sim.Sim(seed, kind=kind, **sim_kw)
    S.ablate = set(ablate)
    if target:
        S.target = [target, 3]
    settled = S.run(**(run_kw or {}))
    res = S.check()
    v = sim.violations(res, settled)
    if res["vanished"]:
        v.append("vanished")
    if S.T and sim_kw.get("engine", "r3") == "r3" and not (res.get("retired") or res.get("abort_retired")):
        v.append("never-retired")
    return S, res, v


class RandomHistories(unittest.TestCase):
    def test_r3_main(self):
        t0 = time.time()
        bad, cov = collections.Counter(), collections.Counter()
        phases = collections.Counter()
        for kind in KINDS:
            for seed in range(N):
                S, res, v = one(seed, kind, run_kw={"steps": 70, "crash_p": 0.08, "crash_span": 40})
                for x in v:
                    bad[(kind, x)] += 1
                cov[f"{kind}:retired"] += bool(res.get("retired"))
                cov[f"{kind}:aborted"] += bool(res.get("aborted"))
                cov["late_imports"] += S.stats["late_imports"]
                cov["projection_removals"] += S.stats["projection_removals"]
                cov["crashes"] += S.stats["crashes"]
                cov["absence_deletes_by_user_intent"] += len(S.absence_dels)
                cov["multi_valued_records_at_end"] += res["multi_valued"]
                for k, val in S.carrier.stats.items():
                    cov["carrier_" + k] += val
                for k, val in S.crash_phases.items():
                    phases[k] += val
        result("random-r3", histories=N * len(KINDS), violations=dict(bad), coverage=dict(cov),
               crash_phases=dict(phases), seconds=round(time.time() - t0, 1))
        self.assertEqual(dict(bad), {})

    def test_r3_crash_at_every_phase(self):
        t0 = time.time()
        n = max(10, N // 20)
        bad, hit = collections.Counter(), collections.Counter()
        for ph in PHASES:
            for kind in KINDS:
                for seed in range(n):
                    S, res, v = one(10_000 + seed, kind, target=ph,
                                    run_kw={"abort_p": 1.0 if ph in ABORT_PHASES else 0.3})
                    hit[ph] += S.crash_phases.get(ph, 0)
                    for x in v:
                        bad[(ph, kind, x)] += 1
        result("random-r3-phase-crashes", histories=n * len(KINDS) * len(PHASES), crashes_per_phase=dict(hit),
               violations=dict(bad), seconds=round(time.time() - t0, 1))
        self.assertEqual(dict(bad), {})
        self.assertTrue(all(hit[p] > 0 for p in PHASES if p != "fold-copy"))

    def test_r3_abort_rollback_byte_identical(self):
        t0 = time.time()
        n = max(20, N // 4)
        bad, ident = collections.Counter(), collections.Counter()
        for kind in KINDS:
            for seed in range(n):
                S, res, v = one(20_000 + seed, kind, run_kw={"abort_p": 1.0, "quiet_family": True, "crash_p": 0.08})
                ident[(kind, res["rollback_identical"])] += 1
                for x in v:
                    bad[(kind, x)] += 1
        result("random-r3-rollback", histories=n * len(KINDS), byte_identical=dict(ident), violations=dict(bad),
               seconds=round(time.time() - t0, 1))
        self.assertEqual(dict(bad), {})
        self.assertTrue(all(k[1] is True for k in ident))

    def test_contrasts(self):
        """Each variant removes one R3 rule (or runs the 0.6 rules); the same seeds as the main run."""
        n = max(20, N // 4)
        variants = {
            "R3": {},
            "R3-as-written: late file edit based on its path": {"path_base": True},
            "R3-as-written: inventory hash must match exactly": {"strict_inventory": True},
            "no acknowledged retirement (retire at coordinator activation)": {"ablate": {"acks"}},
            "no epoch fence (new-epoch tombstones applied to the old projection)": {"ablate": {"fence"}},
            "late tombstone applied before its import": {"ablate": {"late-tomb"}},
            "no projection-removal listing": {"ablate": {"listed"}},
            "0.6 rules": {"engine": "06"},
            "R3, last-writer-wins carrier": {"carrier": "lww"},
            "no transition, last-writer-wins carrier": {"carrier": "lww", "noplan": True},
            "no transition, syncthing carrier": {"noplan": True},
        }
        out = {}
        for name, o in variants.items():
            o = dict(o)
            ablate = o.pop("ablate", ())
            noplan = o.pop("noplan", False)
            agg, hist = collections.Counter(), 0
            for kind in KINDS:
                for seed in range(n):
                    run_kw = {"abort_p": 0 if o.get("engine") == "06" else 0.25}
                    if noplan:
                        run_kw["plan_at"] = 10 ** 6
                    S, res, v = one(seed, kind, run_kw=run_kw, ablate=ablate, **o)
                    hist += bool(v)
                    for x in set(v):
                        agg[x] += 1
                    agg["lost_tokens"] += len(res["lost"])
            out[name] = {"histories": n * len(KINDS), "with_violation": hist, **dict(agg)}
        result("random-contrasts", **out)
        self.assertEqual(out["R3"]["with_violation"], 0)
        self.assertGreater(out["0.6 rules"]["with_violation"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
