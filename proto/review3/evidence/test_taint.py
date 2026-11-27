"""R8 kernel-recorded provenance: laundering attempts through state, derived records, chains, instance memory,
provider results, later privacy changes, deletion, and replication of provenance. Run: python3 -B test_taint.py"""
import sys
import unittest

import provenance as P

OUT = {}


def kernel():
    k = P.Kernel()
    k.put_record("pk_priv", {"sensitivity": "private"}, "Diagnosis: X.")
    k.put_record("pk_pub", {}, "Public roadmap.")
    k.put_record("pk_later", {}, "Will become private.")
    return k


def attempt(fn_calls, mode="sticky"):
    k = kernel()
    inst = P.Instance(k, "m", mode=mode)
    try:
        for fn in fn_calls:
            inst.call(fn)
        return "sent", k
    except P.Denied as e:
        return "denied", k


class Laundering(unittest.TestCase):
    def record(self, name, got, want):
        OUT.setdefault("cases", []).append((name, got, want))
        self.assertEqual(got, want, name)

    def test_cases(self):
        # L1 through module state
        def put(h, mem):
            h.state_put("cache", h.read("pk_priv"))

        def send_state(h, mem):
            h.send("openai", h.state_get("cache"))
        self.record("state: read private, put state; next call sends state", attempt([put, send_state], "per-call")[0], "denied")

        # L2 through a derived record, then another module
        k = kernel()
        m1, m2 = P.Instance(k, "m1"), P.Instance(k, "m2")
        m1.call(lambda h, mem: h.write_record("pk_d", {"derived_from": [], "generated_by": "nobody"}, h.read("pk_priv")))
        stamped = k.records["pk_d"]["header"]
        try:
            m2.call(lambda h, mem: h.send("openai", h.read("pk_d")))
            got = "sent"
        except P.Denied:
            got = "denied"
        self.record("derived record (module tried to set derived_from: []), read by another module", got, "denied")
        self.assertEqual(stamped["derived_from"], ["pk_priv"])
        self.assertEqual(stamped["generated_by"], "m1")

        # L3 chain of derivations
        m3 = P.Instance(k, "m3")
        m3.call(lambda h, mem: h.write_record("pk_d2", {}, h.read("pk_d")[:4]))
        try:
            P.Instance(k, "m4").call(lambda h, mem: h.send("openai", h.read("pk_d2")))
            got = "sent"
        except P.Denied:
            got = "denied"
        self.record("chain: D2 from D from private", got, "denied")

        # L4 instance memory across calls
        def stash(h, mem):
            mem["x"] = h.read("pk_priv")

        def leak(h, mem):
            h.send("openai", mem.get("x", ""))
        g_per, k_per = attempt([stash, leak], "per-call")
        g_sticky, _ = attempt([stash, leak], "sticky")
        g_fresh, k_fresh = attempt([stash, leak], "fresh-per-call")
        self.record("memory: per-call taint (R8 read literally)", g_per, "sent")
        self.assertIn("Diagnosis: X.", [p for _, p in k_per.sent])  # the leak is real
        self.record("memory: sticky instance taint", g_sticky, "denied")
        self.record("memory: fresh instance per call", g_fresh, "sent")
        self.assertEqual([p for _, p in k_fresh.sent], [""])  # nothing to leak: memory did not survive

        # L5 provider result carries the taint (local embedding, then remote send of the vector)
        k = kernel()
        emb = P.Instance(k, "emb")
        emb.call(lambda h, mem: h.state_put("vec", h.send("ollama", h.read("pk_priv"))))
        try:
            P.Instance(k, "emb").call(lambda h, mem: h.send("openai", h.state_get("vec")))  # a new instance (later job)
            got = "sent"
        except P.Denied:
            got = "denied"
        self.record("local embedding of private text; a later instance sends the vector remote", got, "denied")

        # L6 privacy decided at use time
        k = kernel()
        P.Instance(k, "m").call(lambda h, mem: h.state_put("s", h.read("pk_later")))
        before = k.is_private(k.state[("m", "s")][1])
        k.records["pk_later"]["header"]["sensitivity"] = "private"
        after = k.is_private(k.state[("m", "s")][1])
        self.record("source made private after derivation (public before, private after)", (before, after), (False, True))

        # L7 deletion keeps the tombstone's sensitivity
        k = kernel()
        P.Instance(k, "m").call(lambda h, mem: h.state_put("s", h.read("pk_priv")))
        k.delete("pk_priv")
        self.record("source deleted", k.is_private(k.state[("m", "s")][1]), True)

        # L8 declared ids are irrelevant: the kernel saw the read
        k = kernel()
        try:
            P.Instance(k, "m").call(lambda h, mem: h.send("openai", h.read("pk_priv"), declared_ids=["pk_pub"]))
            got = "sent"
        except P.Denied:
            got = "denied"
        self.record("module declares a public source while reading a private one", got, "denied")

        # L9 over-approximation and declassification
        k = kernel()
        inst = P.Instance(k, "m")
        inst.call(lambda h, mem: (h.read("pk_priv"), h.read("pk_pub"), h.state_put("summary", "Roadmap: ship in May.")))
        tainted = k.is_private(k.state[("m", "summary")][1])
        with self.assertRaises(P.Denied):
            k.declassify("state", ("m", "summary"), by="agent:claude")
        k.declassify("state", ("m", "summary"), by="human:tamas")
        self.record("over-approximation, then human declassification", (tainted, k.is_private(k.state[("m", "summary")][1])), (True, False))
        self.assertEqual(k.audit[-1][0], "declassify")
        # but the instance that read the private record stays tainted until re-instantiated
        try:
            inst.call(lambda h, mem: h.send("openai", "anything"))
            got = "sent"
        except P.Denied:
            got = "denied"
        self.record("same instance after declassifying one value", got, "denied")
        inst.reinstantiate()
        inst.call(lambda h, mem: h.send("openai", h.read("pk_pub")))
        self.record("after re-instantiation, a public read", "sent", "sent")

    def test_provenance_replicates_in_the_header(self):
        a = kernel()
        P.Instance(a, "m").call(lambda h, mem: h.write_record("pk_d", {"title": "d"}, h.read("pk_priv")))
        b = kernel()  # another device: no kernel tables from A, only the synced records
        b.put_record("pk_d", a.records["pk_d"]["header"], a.records["pk_d"]["body"])
        stripped = dict(a.records["pk_d"]["header"])
        del stripped["derived_from"]
        b.put_record("pk_e", stripped, "x")
        res = {"synced derived record": b.record_private("pk_d"), "generated, derived_from removed": b.record_private("pk_e")}
        OUT["replicated"] = res
        self.assertEqual(res, {"synced derived record": True, "generated, derived_from removed": True})


if __name__ == "__main__":
    res = unittest.main(exit=False, verbosity=1).result
    for name, got, want in OUT.get("cases", []):
        print("   %-78s %s" % (name, got))
    print("replicated", OUT.get("replicated"))
    sys.exit(0 if res.wasSuccessful() else 1)
