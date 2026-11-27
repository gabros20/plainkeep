"""R8 grants: the 0.6 480-row truth table extended with dispatch-time dimensions (epochs, late revocations
across replicas, provider configuration, inputs that became private, remote/local, heartbeat lease);
replica scenarios; chain integrity; persistence across restart and restore.
Run: python3 -B test_egress.py   (leaves one temporary dir /tmp/pk-review3-evidence-*; delete it with the shell rm)"""
import itertools
import os
import shutil
import sys
import tempfile
import unittest

import egress
from legacy import grants06

SHA1, SHA2 = "a" * 64, "b" * 64
OUT = {}
TMP = []


def providers(remote):
    return {"p": {"endpoint": "https://p.example/v1", "model": "m1", "remote": remote},
            "q": {"endpoint": "http://localhost:11434", "model": "m2", "remote": remote}}


def row(req, appr, shaok, provok, capok, rev, late, cfg_changed, private_input, remote, lease_expired):
    A = egress.Replica("A", providers(remote), lease=100)
    B = egress.Replica("B", providers(remote))
    car = egress.Carrier(A, B)
    B.heartbeat()
    car.sync("B", "A")
    if req != "none":
        A.request("m", "net")
    if req == "denied":
        B.deny("m", "net")
        car.sync("B", "A")

    def approve():
        if appr == "none":
            return
        origin = {"synced": "synced", "local": "local", "policy": "policy-verified"}[appr]
        A.approve("m", SHA1 if shaok else SHA2, "net" if capok else "fs", "p" if provok else "q", origin)

    if rev == "seen":
        B.revoke("r1", "m", "net")
        car.sync("B", "A")
        approve()
    else:
        approve()
        if rev == "unseen":
            B.revoke("r1", "m", "net")
        elif rev == "other-module":
            B.revoke("r2", "zzz", "net")
        elif rev == "other-provider":
            B.revoke("r3", "m", "net", provider="other")
        car.sync("B", "A")
    cid = A.enqueue("m", SHA1, "net", "p", inputs=["pk_x"])
    if cid is None:
        return "not-queued"
    if late != "none":
        B.revoke("r9", "m", "net")
        if late in ("arrived", "arrived+reapproved"):
            car.sync("B", "A")
        if late == "arrived+reapproved":
            A.approve("m", SHA1, "net", "p")
    if cfg_changed:
        A.providers["p"]["endpoint"] = "https://elsewhere.example/v1"
    A.now = 500 if lease_expired else 50
    return A.dispatch(cid, is_private=lambda inputs: private_input)


def oracle(req, appr, shaok, provok, capok, rev, late, cfg_changed, private_input, remote, lease_expired):
    """Written from the rule, not from the code."""
    if not (req == "requested" and appr in ("local", "policy") and shaok and provok and capok and rev != "unseen"):
        return False, "not-queued"
    if late == "arrived":
        return False, "refused:grant"
    if cfg_changed:
        return False, "refused:grant"  # every approval (a re-approval too) is bound to the old configuration
    if late == "arrived+reapproved":
        return False, "refused:epoch"
    if remote and private_input:
        return False, "refused:private"
    if remote and lease_expired:
        return False, "refused:lease"
    return True, "ran"  # includes late == "in-flight": the revocation has not reached this replica


class TruthTable(unittest.TestCase):
    def test_extended_table(self):
        dims = (["none", "requested", "denied"], ["none", "synced", "local", "policy"], [True, False], [True, False],
                [True, False], ["none", "unseen", "seen", "other-module", "other-provider"],
                ["none", "arrived", "arrived+reapproved", "in-flight"], [False, True], [False, True], [True, False],
                [False, True])
        n, ran, reasons, bad = 0, 0, {}, []
        for args in itertools.product(*dims):
            got = row(*args)
            want_ran, want = oracle(*args)
            if got != want:
                bad.append((args, got, want))
            n += 1
            ran += got == "ran"
            reasons[got] = reasons.get(got, 0) + 1
        OUT["table"] = {"rows": n, "ran": ran, "outcomes": reasons, "mismatches": len(bad)}
        self.assertEqual(n, 480 * 4 * 2 * 2 * 2 * 2)
        self.assertEqual(bad[:3], [])

    def test_base_480_agrees_with_06(self):
        """The enqueue-time verdict equals grants06.effective on the original 480 rows."""
        n = 0
        for req, appr, shaok, provok, capok, rev in itertools.product(
                ["none", "requested", "denied"], ["none", "synced", "local", "policy"], [True, False], [True, False],
                [True, False], ["none", "unseen", "seen", "other-module", "other-provider"]):
            got = row(req, appr, shaok, provok, capok, rev, "none", False, False, True, False) == "ran"
            requests = [] if req == "none" else [{"device": "A", "module": "m", "cap": "net", "verdict": "request"}]
            if req == "denied":
                requests.append({"device": "B", "module": "m", "cap": "net", "verdict": "deny"})
            approvals = [] if appr == "none" else [{"module": "m", "sha": SHA1 if shaok else SHA2, "cap": "net" if capok else "fs",
                                                   "provider": "p" if provok else "q",
                                                   "origin": {"synced": "synced", "local": "local", "policy": "policy-verified"}[appr],
                                                   "seen_revocations": {"r1"} if rev == "seen" else set()}]
            revs = {"unseen": [{"id": "r1", "module": "m", "cap": "net", "provider": None, "sha": None}],
                    "seen": [{"id": "r1", "module": "m", "cap": "net", "provider": None, "sha": None}],
                    "other-module": [{"id": "r2", "module": "zzz", "cap": "net", "provider": None, "sha": None}],
                    "other-provider": [{"id": "r3", "module": "m", "cap": "net", "provider": "other", "sha": None}]}.get(rev, [])
            self.assertEqual(got, grants06.effective("m", SHA1, "net", "p", requests=requests, approvals=approvals, revocations=revs))
            n += 1
        OUT["base-480-agree"] = n


class Replicas(unittest.TestCase):
    def setUp(self):
        self.A = egress.Replica("A", providers(True), lease=100)
        self.B = egress.Replica("B", providers(True))
        self.car = egress.Carrier(self.A, self.B)
        self.A.request("m", "net")
        self.B.heartbeat()
        self.car.sync_all()
        self.A.approve("m", SHA1, "net", "p")

    def test_window_and_lease(self):
        A, B, car = self.A, self.B, self.car
        c1, c2, c3 = (A.enqueue("m", SHA1, "net", "p") for _ in range(3))
        B.now = 10
        B.revoke("r1", "m", "net")
        B.heartbeat()
        A.now = 60
        in_window = A.dispatch(c1)          # revocation in flight, heartbeat at 0 still within the lease
        A.now = 150
        stale = A.dispatch(c2)              # in flight, no news from B for > lease: fail closed
        car.sync("B", "A")
        after = A.dispatch(c3)
        OUT["replicas"] = {"in-flight within lease": in_window, "in-flight past lease": stale, "after delivery": after}
        self.assertEqual((in_window, stale, after), ("ran", "refused:lease", "refused:grant"))

    def test_heartbeat_implies_revocation(self):
        A, B, car = self.A, self.B, self.car
        c = A.enqueue("m", SHA1, "net", "p")
        B.now = 200
        B.revoke("r1", "m", "net")          # segment 2
        B.heartbeat()                       # segment 3
        A.receive(B.segments["B"][2])       # the carrier delivers the heartbeat but drops the revocation
        A.now = 210
        got = A.dispatch(c)
        OUT["dropped-segment"] = got
        self.assertEqual(got, "refused:lease")  # held, not applied: the chain has a gap

    def test_tampered_segment_rejected(self):
        B = self.B
        B.revoke("r1", "m", "net")
        seg = B.segments["B"][-1]
        forged = egress.Segment("B", seg.seq, seg.prev, [])
        forged.hash = seg.hash  # claims the old hash with the revocation removed
        A2 = egress.Replica("A2", providers(True))
        A2.receive(B.segments["B"][0])
        with self.assertRaises(ValueError):
            A2.receive(forged)

    def test_granularity(self):
        A, B, car = self.A, self.B, self.car
        A.approve("m", SHA2, "net", "p")
        cs = {"sha1": A.enqueue("m", SHA1, "net", "p"), "sha2": A.enqueue("m", SHA2, "net", "p")}
        B.revoke("r5", "m", "net", sha=SHA1)  # revoke one artifact version only
        car.sync("B", "A")
        got = {k: A.dispatch(c) for k, c in cs.items()}
        OUT["granularity"] = got
        self.assertEqual(got, {"sha1": "refused:grant", "sha2": "ran"})

    def test_provider_reconfigured_after_reapproval(self):
        A = self.A
        c = A.enqueue("m", SHA1, "net", "p")
        A.providers["p"]["remote"] = True
        A.providers["p"]["endpoint"] = "https://other.example"
        A.approve("m", SHA1, "net", "p")  # approved for the new configuration
        got = A.dispatch(c)
        OUT["reconfigured"] = got
        self.assertEqual(got, "refused:provider")


class Persistence(unittest.TestCase):
    def test_restart_and_restore(self):
        d = tempfile.mkdtemp(prefix="pk-review3-evidence-", dir="/tmp")
        TMP.append(d)
        db = os.path.join(d, "grants.sqlite")
        A = egress.Replica("A", providers(True), db_path=db)
        B = egress.Replica("B", providers(True))
        car = egress.Carrier(A, B)
        A.request("m", "net")
        car.sync_all()
        A.approve("m", SHA1, "net", "p")
        c = A.enqueue("m", SHA1, "net", "p")
        A.db.close()
        shutil.copy(db, db + ".backup")      # a backup taken before the revocation
        B.revoke("r1", "m", "net")
        # restart A: the log is re-read (A's own and B's), approvals and queue come from sqlite
        A2 = egress.Replica("A", providers(True), db_path=db)
        A2.segments["A"] = A.segments["A"]
        for s in B.segments["B"]:
            A2.receive(s)
        restarted = A2.dispatch(c)
        A2.db.close()
        shutil.copy(db + ".backup", db)      # restore the old grants.sqlite
        A3 = egress.Replica("A", providers(True), db_path=db)
        A3.segments["A"] = A.segments["A"]
        for s in B.segments["B"]:
            A3.receive(s)
        restored = A3.dispatch(c)
        epoch = A3.epoch("m", "net", "p", SHA1)
        A3.db.close()
        OUT["persistence"] = {"after restart": restarted, "after restoring an old grants.sqlite": restored, "epoch": epoch}
        self.assertEqual(restarted, "refused:grant")
        self.assertEqual(restored, "refused:grant")  # epochs come from the replicated log, not the device file
        self.assertEqual(epoch, 1)


if __name__ == "__main__":
    res = unittest.main(exit=False, verbosity=1).result
    for d in TMP:  # not deleted here: remove with the shell's rm (the user's safe-delete wrapper)
        print("tmp left for rm:", d)
    for k, v in OUT.items():
        print(k, v)
    sys.exit(0 if res.wasSuccessful() else 1)
