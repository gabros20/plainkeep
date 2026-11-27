"""Step 2/3, R17: scripted reruns of 1a-1c on the lineage model, the two-member membership fork, the
ablations that show each rule is needed, and carrier conversion on a real file system."""
import collections
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

import convert as C
import lineage as L

TMP = "pk-review4-transitions-"


def result(name, **kw):
    print(f"RESULT {name} " + json.dumps(kw, sort_keys=True, default=sorted), flush=True)


def puts_tids(v):
    return collections.Counter(op.get("tid") for op in v.ops if op["k"] == "put")


# ============================================================================ 1a
def scenario_1a(ablate=()):
    S = L.Sim(11, ablate=ablate)
    a, b, c = S.ms["a"], S.ms["b"], S.ms["c"]
    S.user_write(a, "r1")
    S.sync_all()
    b.online = False                                          # a+c on one side, b alone
    Ta = a.propose(S.rng)
    Tb = b.propose(S.rng)
    for _ in range(4):
        a.tick(); c.tick(); S.sync(a, c); b.tick()
    before = {"active": {n: m.active for n, m in S.ms.items()},
              "admitted": sorted(T for T in (Ta, Tb) if a.v().admitted(T) or b.v().admitted(T))}
    S.user_write(b, "r2")                                     # offline edits under the old projection
    S.user_write(c, "r3")
    st = S.settle()
    v = a.v()
    res = S.check()
    return {"Ta": Ta, "Tb": Tb, "before_reconnect": before, "settled": st,
            "admitted": sorted(T for T in (Ta, Tb) if v.admitted(T)),
            "withdrawn": sorted(T for T in (Ta, Tb) if T in v.withdrawn),
            "active_after": {n: m.active for n, m in S.ms.items()},
            "put_tids": dict(puts_tids(v)), "check": res, "violations": L.violations(res, st)}


# ============================================================================ 1b
def scenario_1b(variant, ablate=()):
    """The coordinator a is lost right after it decided (or not), with its decision on its own disk only
    ('none', 'retire', 'abort') or published to b alone ('published-abort'). The survivors retire a
    (ceremony), the successor decides; later a comes back."""
    S = L.Sim(12, ablate=ablate)
    a, b, c = S.ms["a"], S.ms["b"], S.ms["c"]
    S.user_write(a, "r1")
    S.sync_all()
    T = a.propose(S.rng)
    a.tick(); S.sync_all(); b.tick(); c.tick(); S.sync_all()
    a.tick(); S.sync_all(); b.tick(); c.tick()               # admitted, everyone activated and acked
    S.sync(a, b); S.sync(a, c)
    if variant in ("abort", "published-abort"):
        a.emit({"k": "abort-request", "T": T})
    if variant != "none":
        a.tick()                                              # the coordinator decides
    local = a.v().decision(T)
    if variant == "published-abort":
        S.sync(a, b)
    a.lost = True
    a.online = False
    S.user_write(c, "r2")
    retired = S.retire("b", ["a"])
    st = S.settle()
    v = b.v()
    mid = {"successor": v.successor(T), "decision": v.decision(T), "deciders": sorted({d["by"] for d in v.decisions.get(T, [])}),
           "stuck": S.check()["stuck"], "active": {n: S.ms[n].active for n in ("b", "c")}}
    a.lost = False                                            # the old coordinator comes back
    a.online = True
    st2 = S.settle()
    res = S.check()
    decisions = {n: S.ms[n].v().decision(T) for n in ("b", "c")}
    return {"variant": variant, "coordinator_local_decision": local, "ceremony": retired, "settled": [st, st2],
            "after_takeover": mid, "after_return": decisions, "a_fenced": a.fenced(),
            "rejected_ops_kept_as_evidence": len(b.evidence),
            "check": res, "violations": L.violations(res, st2)}


def scenario_any_survivor(ablate=()):
    """Four members; the coordinator is lost after every ack; it is retired; c (offline) has a local
    abort request while b sees all acks. Only the successor may decide."""
    S = L.Sim(13, ablate=ablate, members=("a", "b", "c", "d"))
    a, b, c, d = (S.ms[n] for n in "abcd")
    S.user_write(a, "r1")
    S.sync_all()
    T = a.propose(S.rng)
    for _ in range(3):
        for m in (a, b, c, d):
            m.tick()
        S.sync_all()
    for m in (b, c, d):
        m.tick()
    S.sync_all()
    a.lost = True
    a.online = False
    # every ack is published, a decided nothing
    S.retire("b", ["a"])
    c.online = False
    c.emit({"k": "abort-request", "T": T})
    c.tick()
    b.tick()
    d.tick()
    st = S.settle()
    res = S.check()
    deciders = sorted({(x["by"], x["what"]) for x in b.v().decisions.get(T, [])} |
                      {(x["by"], x["what"]) for x in c.v().decisions.get(T, [])})
    return {"deciders": deciders, "decision_b": b.v().decision(T), "decision_c": c.v().decision(T),
            "check": res, "violations": L.violations(res, st)}


# ============================================================================ 1c
def scenario_1c(ablate=()):
    S = L.Sim(14, ablate=ablate)
    a, b, c = S.ms["a"], S.ms["b"], S.ms["c"]
    S.user_write(a, "r1")
    S.sync_all()
    T = a.propose(S.rng)
    a.tick(); S.sync_all(); b.tick(); c.tick(); S.sync_all(); a.tick()
    S.sync(a, c)
    assert c.v().admitted(T) and c.active == L.GENESIS
    c.staging.setdefault(T, {})["r1"] = ["FOREIGN-bytes-with-id-r1"]   # a foreign writer, same id
    c.tick()
    st = S.settle()
    res = S.check()
    return {"c_activated": c.active == T or T in c.v().chain(c.active) if c.active != L.GENESIS else False,
            "review_items": [x[:3] for x in c.review], "foreign_activations": S.foreign_activations,
            "check": res, "violations": L.violations(res, st)}


# ============================================================================ membership fork
def scenario_mutual_retirement():
    S = L.Sim(15, members=("a", "b"))
    a, b = S.ms["a"], S.ms["b"]
    S.user_write(a, "r1")
    S.sync_all()
    b.online = False
    ra = S.retire("a", ["b"])                                 # a believes b is lost
    a.online, b.online = False, True
    rb = S.retire("b", ["a"])                                 # b believes a is lost
    a.online = True
    S.sync(a, b)
    Ta = a.propose(S.rng)
    S.user_write(a, "r2")
    return {"retire_a": ra, "retire_b": rb, "fork_seen": [a.v().fork, b.v().fork],
            "fenced": [a.fenced(), b.fenced()], "proposal_after_fork": Ta, "check_fork": S.check()["fork"]}


class LineageScenarios(unittest.TestCase):
    def test_1a_one_winner(self):
        r = scenario_1a()
        self.assertEqual(r["before_reconnect"]["admitted"], [])
        self.assertTrue(all(x == L.GENESIS for x in r["before_reconnect"]["active"].values()))
        self.assertEqual(len(r["admitted"]), 1)
        self.assertEqual(r["admitted"], [min(r["Ta"], r["Tb"])])
        self.assertEqual(r["withdrawn"], [max(r["Ta"], r["Tb"])])
        self.assertEqual(set(r["active_after"].values()), set(r["admitted"]))
        self.assertEqual(r["violations"], [])
        ab = scenario_1a(("no-fence", "epoch-ops"))
        result("r17-1a", **r, ablation_no_fence_epoch_ops={k: ab[k] for k in ("admitted", "active_after", "violations")},
               ablation_check=ab["check"])
        self.assertIn("double_admit", ab["violations"])

    def test_1b_takeover(self):
        out = {}
        for variant in ("none", "retire", "abort", "published-abort"):
            r = scenario_1b(variant)
            self.assertEqual(r["violations"], [], r)
            want = "abort" if variant == "published-abort" else "retire"
            self.assertEqual(r["after_takeover"]["decision"], want)
            self.assertEqual(set(r["after_return"].values()), {want})
            self.assertTrue(r["a_fenced"])
            out[variant] = r
        abl = {}
        for ab in (("no-frontier",), ("no-successor",)):
            rr = {v: scenario_1b(v, ab)["violations"] for v in ("none", "retire", "abort", "published-abort")}
            abl["+".join(ab)] = rr
        self.assertIn("conflicting_decisions", abl["no-frontier"]["abort"])
        self.assertIn("stuck", abl["no-successor"]["none"])
        sv = scenario_any_survivor()
        sva = scenario_any_survivor(("any-survivor",))
        self.assertEqual(sv["violations"], [])
        self.assertIn("conflicting_decisions", sva["violations"])
        result("r17-1b", **out, ablations=abl, any_survivor_r17=sv, any_survivor_ablation=sva)

    def test_1c_foreign_refused(self):
        r = scenario_1c()
        self.assertEqual(r["violations"], [])
        self.assertEqual(len(r["review_items"]), 1)
        self.assertEqual(r["foreign_activations"], [])
        ab = scenario_1c(("accept-same-id",))
        self.assertEqual(len(ab["foreign_activations"]), 1)
        result("r17-1c", **r, ablation_accept_same_id=ab["foreign_activations"])

    def test_mutual_retirement_is_an_explicit_fork(self):
        r = scenario_mutual_retirement()
        self.assertTrue(all(r["fork_seen"]) and all(r["fenced"]) and r["check_fork"])
        self.assertIsNone(r["proposal_after_fork"])
        result("r17-membership-fork", **r)


class Conversion(unittest.TestCase):
    def test_conversion_under_writers(self):
        base = Path(tempfile.mkdtemp(prefix=TMP, dir="/tmp"))
        table = {}
        for order in ("verify-first", "cutover-first"):
            for pause in (0.0005, 0.002, 0.02):
                agg = collections.Counter()
                for k in range(int(os.environ.get("PK_CONV", 15))):
                    r = C.trial(base / f"{order}-{pause}-{k}", pause=pause, seed=k + 1, order=order)
                    agg[r["outcome"]] += 1
                    agg["tokens_checked"] += r["checked"]
                    agg["tokens_lost"] += r["lost"]
                    agg["late_imported"] += r.get("late_imported", 0)
                    agg["reimported"] += r.get("late_imported_again", 0)
                table[f"{order} writer~{int(1 / pause)}/s"] = dict(agg)
                self.assertEqual(agg["tokens_lost"], 0)
                self.assertEqual(agg["reimported"], 0)
        result("r17-conversion", **table)

    def test_late_edit_between_verify_and_cutover_and_after(self):
        base = Path(tempfile.mkdtemp(prefix=TMP, dir="/tmp"))
        C.make_collection(base)

        def race():
            p = base / "tasks/t003.md"
            p.write_text(p.read_text() + "slot RACE0001\n")      # after verify, before the rename
        r = C.convert(base, after_verify=race)
        (base / "tasks").mkdir()
        (base / "tasks/t004.md").write_text("---\nid: t004\n---\nslot LATE0001\n")   # carrier, after cutover
        n = C.import_late(base)
        c = sqlite3.connect(base / ".plainkeep/tasks.sqlite")
        rows = c.execute("SELECT id, origin FROM rows WHERE origin != 'export' ORDER BY id").fetchall()
        exported = c.execute("SELECT COUNT(*) FROM rows WHERE origin='export'").fetchone()[0]
        c.close()
        self.assertEqual(rows, [("t003", "late:held-or-race"), ("t004", "late:carrier")])
        self.assertEqual(exported, 60)
        result("r17-conversion-late", convert=r, late_imported=n, late_rows=rows, exported=exported)


if __name__ == "__main__":
    unittest.main(verbosity=2)
