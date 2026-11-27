"""R19 wire contract and causal-state store. python3 -B test_wire.py"""
import json
import os
import random
import sys
import unittest

import wire
from store import State

HERE = os.path.dirname(os.path.abspath(__file__))
NOTES = []


def note(s):
    NOTES.append(s)
    print("  " + s)


def op(m, n, rid="r1", body="x", ctx=None, kind="put"):
    ctx = ctx or {}
    return {"dot": f"{m}:{n}", "kind": kind, "rid": rid, "w": {"body": body},
            "ctx": {k: sorted(v) for k, v in ctx.items()}, "depth": {"body": 1}}


class Wire(unittest.TestCase):
    def seg(self, ops=None, frm=1, prev=""):
        ops = ops or [op("A1", frm), op("A1", frm + 1, body="y")]
        return wire.encode("v1", "cx1", "A1", frm, prev, 1, ops)

    def test_roundtrip_and_name(self):
        t = self.seg()
        h, ops = wire.decode(t, "v1")
        self.assertEqual((h["from"], h["to"], len(ops)), (1, 2, 2))
        p = wire.seg_name("A1", 1, 2, t)
        self.assertEqual(wire.name_fields(p)[:3], ("A1", 1, 2))

    def test_refusals(self):
        t = self.seg()
        cases = {}
        lines = t[:-1].split("\n")
        # non-canonical: whitespace in a line (trailer recomputed so only canonicality fails)
        body = lines[0] + "\n" + lines[1].replace(",", ", ", 1) + "\n" + lines[2] + "\n"
        cases["noncanonical"] = body + wire.canon({"count": 2, "sha256": wire.sha(body)}) + "\n"
        body = lines[0] + "\n" + lines[1][:-1] + ',"rid":"r2"}\n' + lines[2] + "\n"
        cases["dup_key"] = body + wire.canon({"count": 2, "sha256": wire.sha(body)}) + "\n"
        o = json.loads(lines[1])
        o["w"]["body"] = 1.5
        body = lines[0] + "\n" + json.dumps(o, sort_keys=True, separators=(",", ":")) + "\n" + lines[2] + "\n"
        cases["float"] = body + wire.canon({"count": 2, "sha256": wire.sha(body)}) + "\n"
        cases["trailer_tamper"] = t.replace('"x"', '"z"', 1)
        cases["truncated"] = t[:len(t) // 2]
        hd = json.loads(lines[0])
        hd["to"] = 3
        body = wire.canon(hd) + "\n" + lines[1] + "\n" + lines[2] + "\n"
        cases["range_count"] = body + wire.canon({"count": 2, "sha256": wire.sha(body)}) + "\n"
        hd = json.loads(lines[0])
        hd["pkj"] = 2
        body = wire.canon(hd) + "\n" + lines[1] + "\n" + lines[2] + "\n"
        cases["version"] = body + wire.canon({"count": 2, "sha256": wire.sha(body)}) + "\n"
        body = lines[0] + "\n" + lines[2] + "\n" + lines[1] + "\n"
        cases["dot_order"] = body + wire.canon({"count": 2, "sha256": wire.sha(body)}) + "\n"
        hd = json.loads(lines[0])
        hd["author"] = "B1"
        body = wire.canon(hd) + "\n" + lines[1] + "\n" + lines[2] + "\n"
        cases["wrong_author"] = body + wire.canon({"count": 2, "sha256": wire.sha(body)}) + "\n"
        hd = json.loads(lines[0])
        hd["prev"] = "abc"
        body = wire.canon(hd) + "\n" + lines[1] + "\n" + lines[2] + "\n"
        cases["first_with_prev"] = body + wire.canon({"count": 2, "sha256": wire.sha(body)}) + "\n"
        o = json.loads(lines[1])
        o["ctx"] = {"body": ["A1:1"]}                    # a bare dot, not a uid
        body = lines[0] + "\n" + wire.canon(o) + "\n" + lines[2] + "\n"
        cases["ctx_not_uid"] = body + wire.canon({"count": 2, "sha256": wire.sha(body)}) + "\n"
        refused = {}
        for k, x in cases.items():
            try:
                wire.decode(x, "v1")
                refused[k] = "ACCEPTED"
            except wire.WireError as e:
                refused[k] = e.code
        note("wire refusals: " + json.dumps(refused))
        self.assertNotIn("ACCEPTED", refused.values())
        with self.assertRaises(wire.WireError):
            wire.encode("v1", "cx1", "A1", 1, "", 1, [op("A1", 1, body="x" * (wire.MAX_OP + 10))])
        with self.assertRaises(wire.WireError):
            wire.encode("v1", "cx1", "A1", 1, "", 1, [op("A1", i + 1) for i in range(wire.MAX_OPS + 1)])

    def test_nfc_one_byte_string(self):
        a = wire.canon({"t": "é"})
        b = wire.canon({"t": "é"})
        self.assertEqual(a, b)

    def test_head_and_fork_rule(self):
        s1 = self.seg()
        h1, _ = wire.decode(s1)
        s2a = wire.encode("v1", "cx1", "A1", 3, wire.sha(s1), 1, [op("A1", 3, body="branch a")])
        s2b = wire.encode("v1", "cx1", "A1", 3, wire.sha(s1), 1, [op("A1", 3, body="branch b")])
        ha, oa = wire.decode(s2a)
        hb, ob = wire.decode(s2b)
        self.assertTrue(wire.extends(ha, 2, wire.sha(s1)) and wire.extends(hb, 2, wire.sha(s1)))
        st = State()
        for o in wire.decode(s1)[1] + oa + ob:
            st.add(o)
        self.assertEqual(st.forks(), {"A1": 3})
        self.assertEqual(len({wire.uid(oa[0]), wire.uid(ob[0])}), 2)
        note("fork rule: two valid segments extend one head with dot A1:3; both kept by uid, fork at counter 3")


class Store(unittest.TestCase):
    def random_ops(self, rng, n=40):
        ops, live = [], {}
        for i in range(n):
            m = rng.choice("ABC") + "1"
            k = sum(1 for o in ops if o["dot"].startswith(m + ":")) + 1
            rid = rng.choice(["r1", "r2"])
            seen = [u for u in live.get(rid, []) if rng.random() < 0.7]
            reg = rng.choice(["body", "exist"])
            val = f"v{i}" if reg == "body" else rng.choice(["alive", "tomb"])
            o = {"dot": f"{m}:{k}", "kind": "put", "rid": rid, "w": {reg: val}, "ctx": {reg: sorted(seen)} if seen else {},
                 "depth": {reg: 1}}
            ops.append(o)
            u = wire.uid(o)
            live[rid] = [x for x in live.get(rid, []) if x not in seen] + [u]
        return ops

    def test_order_compaction_and_merge_independence(self):
        rng = random.Random(5)
        bad = 0
        for trial in range(300):
            ops = self.random_ops(rng)
            digs = set()
            for _ in range(4):
                st = State()
                for o in rng.sample(ops, len(ops)):
                    st.add(o)
                    st.add(o)                             # duplicates
                digs.add(st.digest())
            a, b = State(), State()                       # two halves merged through checkpoint data
            half = rng.sample(ops, len(ops) // 2)
            for o in half:
                a.add(o)
            for o in ops:
                if o not in half:
                    b.add(o)
            a.merge(json.loads(wire.canon(b.data())))
            digs.add(a.digest())
            if len(digs) != 1:
                bad += 1
        note(f"store: 300 random op sets, 4 orders each with duplicates plus a checkpoint merge: {bad} disagree")
        self.assertEqual(bad, 0)

    def test_digest_covers_tombstones_and_op_content(self):
        base = op("A1", 1, body="x")
        tomb = {"dot": "B1:1", "kind": "delete", "rid": "r1", "w": {"exist": "tomb"}, "ctx": {}, "depth": {"exist": 1}}
        s1, s2 = State(), State()
        s1.add(base)
        s2.add(base)
        s2.add(tomb)
        fork_a, fork_b = op("A1", 2, body="a"), op("A1", 2, body="b")
        s3, s4 = State(), State()
        s3.add(fork_a)
        s4.add(fork_b)
        from repro07 import K
        k3, k4 = K.Store(), K.Store()
        k3.add(fork_a)
        k4.add(fork_b)
        note(f"digest: tombstone-only difference detected {s1.digest() != s2.digest()}; same dot, other op: "
             f"R19 digest differs {s3.digest() != s4.digest()}, 0.7 prototype digest differs {k3.digest() != k4.digest()}")
        self.assertNotEqual(s1.digest(), s2.digest())
        self.assertNotEqual(s3.digest(), s4.digest())
        self.assertEqual(k3.digest(), k4.digest())


if __name__ == "__main__":
    unittest.main(verbosity=1, exit=False)
