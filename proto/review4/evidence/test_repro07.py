"""1a-1g reproduced on COPIED 0.7 code (verify07, egress07, provenance07, publish07 = proto/review3/evidence
files, unmodified except import names), each rerun on R22/R23. Run: python3 -B test_repro07.py"""
import copy
import json
import os
import sqlite3
import sys
import tempfile
import unittest

import canvas
import cite
import jobs
import owntext
import policy
import projections as P
import provenance07
import revocations
import verify07

OUT = {}
TMP = tempfile.mkdtemp(prefix="pk-review4-evidence-", dir="/tmp")
H = {"type": "note", "id": "pk_rep", "title": "The bridge is safe"}


def vault():
    v = cite.Vault()
    page = "## Findings\nLoad test passed at 40 t.\n"
    v.put(cite.Record("pk_src", "bridge-test", {"type": "source"}, page))
    v.put(cite.Record("pk_oth", "forum-post", {"type": "source"}, page))   # equal text, another source
    return v


def nested_body(claim, v):
    ev = cite.make_line("2026-11-20", v.by_id["pk_src"], "Findings", "load test", lid="e00001")
    return f"The bridge is safe for traffic.\n\n## Evidence\n{ev}\n### Claim\n{claim}\n"


class Repro(unittest.TestCase):
    # ---- 1a ------------------------------------------------------------------------------------
    def test_1a_nested_claim(self):
        v = vault()
        b0, b1 = nested_body("The bridge holds", v), nested_body("The bridge failed", v)
        r07 = verify07.add_line(b0, "Reviews", verify07.attest("2026-11-25", "human:tamas", "reviewed", H, b0, lid="r00001"))
        r07b = r07.replace("The bridge holds", "The bridge failed")
        res = {"0.7 vp1 holds": verify07.vp1(H, b0), "0.7 vp1 failed": verify07.vp1(H, b1),
               "0.7 status after edit": verify07.status(H, r07b)[0],
               "vp2 holds": P.vp2(H, b0), "vp2 failed": P.vp2(H, b1)}
        r2 = P.add_line(b0, "Reviews", P.attest("2026-11-25", "human:tamas", "reviewed", H, b0, lid="r00002"))
        res["R22 status before edit"] = P.status(H, r2)[0]
        res["R22 status after edit"] = P.status(H, r2.replace("The bridge holds", "The bridge failed"))[0]
        res["R22 legacy vp1 attestation on this record"] = P.status(H, r07, vp1_fn=verify07.vp1)[0]
        res["vp2 keeps under append-only headings"] = P.unreviewed_content(b0)
        OUT["1a"] = res
        self.assertEqual(res["0.7 vp1 holds"], res["0.7 vp1 failed"])
        self.assertEqual(res["0.7 status after edit"], "human-reviewed")
        self.assertNotEqual(res["vp2 holds"], res["vp2 failed"])
        self.assertEqual(res["R22 status before edit"], "human-reviewed")
        self.assertEqual(res["R22 status after edit"], "reviewed-earlier-version")
        self.assertEqual(res["R22 legacy vp1 attestation on this record"], "reviewed-earlier-version")

    # ---- 1b ------------------------------------------------------------------------------------
    def test_1b_evidence_swapped_source(self):
        v = vault()
        body = "The bridge is safe for traffic.\n\n## Evidence\n" + \
            cite.make_line("2026-11-20", v.by_id["pk_src"], "Findings", "load test", lid="e00001") + "\n"
        r07 = verify07.add_line(body, "Reviews", verify07.attest("2026-11-25", "human:tamas", "reviewed", H, body, v, lid="r00001"))
        swapped = r07.replace("[[bridge-test#", "[[forum-post#").replace("id:pk_src", "id:pk_oth")
        e_before, e_after = verify07.ev1(r07, v), verify07.ev1(swapped, v)
        r2 = P.add_line(body, "Reviews", P.attest("2026-11-25", "human:tamas", "reviewed", H, body, v, lid="r00002"))
        sw2 = r2.replace("[[bridge-test#", "[[forum-post#").replace("id:pk_src", "id:pk_oth")
        res = {"0.7 ev1 before": e_before, "0.7 ev1 after": e_after,
               "0.7 vp1 same": verify07.vp1(H, r07) == verify07.vp1(H, swapped),
               "0.7 status after": verify07.status(H, swapped, v),
               "ev2 before": P.ev2(r2, v), "ev2 after": P.ev2(sw2, v),
               "ev2 rows after": P.ev2_rows(sw2, v),
               "R22 status after": P.status(H, sw2, v)}
        # fields alone (without the line digest) also change, because the target id is bound
        res["ev2 target-id field changes"] = [r.split("\t")[2] for r in P.ev2_rows(r2, v)] != \
            [r.split("\t")[2] for r in P.ev2_rows(sw2, v)]
        OUT["1b"] = res
        self.assertEqual(e_before, e_after)
        self.assertEqual(res["0.7 status after"], ("human-reviewed", []))
        self.assertNotEqual(res["ev2 before"], res["ev2 after"])
        self.assertEqual(res["R22 status after"], ("human-reviewed", ["evidence-changed-since-review"]))
        self.assertTrue(res["ev2 target-id field changes"])

    # ---- 1c ------------------------------------------------------------------------------------
    def test_1c_seal_span(self):
        doc = "## Content\nIntro line.\n### Page 1\nAlpha.\n### Page 2\nBeta.\n## Notes\nfree\n"

        def seal07_text(body, name):
            """PKF 0.7 §18 literally: lines after '## name' up to the next level-1/2 heading, trimmed."""
            d = owntext.Doc(body)
            for k, (i, lvl, t) in enumerate(d.headings):
                if lvl == 2 and t == name:
                    end = next((j for j, l2, _ in d.headings[k + 1:] if l2 <= 2), len(d.lines))
                    return "\n".join(d.lines[i + 1:end]).strip()
        own = owntext.own_text(doc, "Content")
        lit = seal07_text(doc, "Content")
        edited = doc.replace("Beta.", "Gamma.")
        anchored = doc.replace("Beta.", "Beta. ^b1")
        res = {"§11 own text": own, "§18 seal text": lit,
               "own sel": owntext.sel(own), "own sel after Page 2 edit": owntext.sel(owntext.own_text(edited, "Content")),
               "§18 seal changes on Page 2 edit": seal07_text(doc, "Content") != seal07_text(edited, "Content"),
               "§18 seal changes on an Obsidian block anchor": seal07_text(doc, "Content") != seal07_text(anchored, "Content"),
               "own text changes on the anchor": owntext.own_text(doc, "Content") != owntext.own_text(anchored, "Content")}
        s = lambda b: P.seal(b, ["Content"])
        res["R22 seal changes on Page 2 edit"] = s(doc) != s(edited)
        res["R22 seal changes on the anchor"] = s(doc) != s(anchored)
        res["R22 seal changes on CRLF + trailing spaces"] = s(doc) != s(doc.replace("\n", "  \r\n"))
        res["R22 seal text == subtree"] = P.seal_text(doc, "Content")
        exc = doc + "\n# Excalidraw Data\n## Drawing\nxyz\n"
        res["R22 seal unchanged by an appended level-1 plugin heading"] = s(doc) == s(exc)
        OUT["1c"] = res
        self.assertNotEqual(own, lit)
        self.assertEqual(res["own sel"], res["own sel after Page 2 edit"])
        self.assertTrue(res["§18 seal changes on Page 2 edit"])
        self.assertTrue(res["§18 seal changes on an Obsidian block anchor"])
        self.assertFalse(res["own text changes on the anchor"])
        self.assertTrue(res["R22 seal changes on Page 2 edit"])
        self.assertFalse(res["R22 seal changes on the anchor"])
        self.assertFalse(res["R22 seal changes on CRLF + trailing spaces"])
        self.assertTrue(res["R22 seal unchanged by an appended level-1 plugin heading"])

    # ---- 1d ------------------------------------------------------------------------------------
    def test_1d_canvas(self):
        def node(i, x=0, **kw):
            return dict({"id": i, "type": "text", "text": i, "x": x, "y": 0, "width": 100, "height": 50}, **kw)
        base = {"nodes": [node("a"), node("b", 200), node("c", 400)],
                "edges": [{"id": "e1", "fromNode": "a", "toNode": "b"}], "pkUnknown": {"keep": 1}}
        # dangling edge
        A, B = canvas.PerNode("A", base), canvas.PerNode("B", base)
        a1 = {"nodes": [node("a"), node("c", 400)], "edges": [], "pkUnknown": {"keep": 1}}
        A.apply(base, a1)
        b1 = copy.deepcopy(base)
        b1["edges"][0]["label"] = "depends on"
        B.apply(base, b1)
        A.merge(B)
        doc, conf, order_ok = A.materialise()
        res = {"per-node: delete b || edit e1": canvas.valid(doc), "conflicts": conf}
        # concurrent reorders, and a reorder concurrent with an add
        A, B = canvas.PerNode("A", base), canvas.PerNode("B", base)
        ra = {"nodes": [node("b", 200), node("a"), node("c", 400)], "edges": base["edges"], "pkUnknown": {"keep": 1}}
        rb = {"nodes": [node("c", 400), node("a"), node("b", 200), node("d", 600)], "edges": base["edges"], "pkUnknown": {"keep": 1}}
        A.apply(base, ra)
        B.apply(base, rb)
        A.merge(B)
        B.merge(A)
        da, ca, oka = A.materialise()
        db, cb, okb = B.materialise()
        res["per-node: concurrent reorders -> order values"] = len({v for v, _ in A.order.values.values()})
        res["per-node: z-order shown"] = [n["id"] for n in da["nodes"]]
        res["per-node: an order a writer wrote?"] = [n["id"] for n in da["nodes"]] in (["b", "a", "c"], ["c", "a", "b", "d"])
        # whole document
        W1, W2 = canvas.WholeDoc("A", base), canvas.WholeDoc("B", base)
        W1.write(a1)
        W2.write(b1)
        W1.merge(W2)
        res["whole-doc: siblings"] = len(W1.siblings())
        res["whole-doc: each sibling valid"] = [canvas.valid(json.loads(s)) for s in W1.siblings()]
        W1.write(json.loads(W1.siblings()[0]))       # a person picks one
        W2.merge(W1)
        res["whole-doc: after resolve"] = (len(W1.siblings()), len(W2.siblings()))
        OUT["1d"] = res
        self.assertIn("dangling edge e1", res["per-node: delete b || edit e1"])
        self.assertEqual(res["per-node: concurrent reorders -> order values"], 2)
        self.assertFalse(res["per-node: an order a writer wrote?"])
        self.assertEqual(res["whole-doc: siblings"], 2)
        self.assertEqual(res["whole-doc: each sibling valid"], [[], []])
        self.assertEqual(res["whole-doc: after resolve"], (1, 1))

    # ---- 1e ------------------------------------------------------------------------------------
    def test_1e_fresh_instance_leak(self):
        res = {}
        man = {"reads": ["journal", "note"], "providers": {"embedding": {"send": ["note"], "remote_ok": True}}}
        res["manifest verdicts (r7 §6.2, r7 §6.5, R23)"] = policy.manifest_verdicts(man, {"journal"})
        # path A, copied provenance07 unmodified: a job's progress (Core r7 §6.3/§6.4) carries a chunk to a
        # FRESH send instance as an argument; arguments are not labelled
        k = provenance07.Kernel()
        k.put_record("pk_j", {"sensitivity": "private"}, "Divorce hearing on Monday; passport X1234567.")
        k.put_record("pk_n", {}, "Public note about bridges.")
        inst = provenance07.Instance(k, "semantic-search", remote_providers=("openai",), mode="fresh-per-call")
        progress = [inst.call(lambda h, mem, rid: h.read(rid)[:40], rid) for rid in ("pk_n", "pk_j")]
        for chunk in progress:
            inst.call(lambda h, mem, t: h.send("openai", t), chunk)
        res["0.7 path A (job progress -> fresh instance) sent"] = [p for _, p in k.sent]

        # path B: r7 §6.5 lists a `query` host call (snapshot read of the index); nothing in r7 labels its
        # results. provenance07 has no query, so it is added here as r7 describes it.
        class Host07(provenance07.Host):
            def query(self, q):
                return [r["body"][:60] for r in self.k.records.values() if q.lower() in r["body"].lower()]
        k2 = provenance07.Kernel()
        k2.put_record("pk_j", {"sensitivity": "private"}, "Divorce hearing on Monday; passport X1234567.")
        inst2 = provenance07.Instance(k2, "semantic-search", remote_providers=("openai",), mode="fresh-per-call")
        orig = provenance07.Host
        provenance07.Host = Host07
        try:
            inst2.call(lambda h, mem: [h.send("openai", s) for s in h.query("hearing")])
        finally:
            provenance07.Host = orig
        res["0.7 path B (index query -> send) sent"] = [p for _, p in k2.sent]

        # rerun on R23
        K = policy.Kernel()
        K.put_record("pk_j", {"sensitivity": "private"}, "Divorce hearing on Monday; passport X1234567.")
        K.put_record("pk_n", {}, "Public note about bridges.")
        for rid in ("pk_n", "pk_j"):
            h = policy.Host(K.instance("semantic-search", "local"))
            h.enqueue(h.read(rid)[:40])
        done, refused = K.run_job("semantic-search", lambda h, t: h.send("embed-remote", t), "remote")
        remote = policy.Host(K.instance("semantic-search", "remote"))
        q = remote.query("hearing")
        for _, s in q:
            remote.send("embed-remote", s)
        try:
            policy.Host(K.instance("semantic-search", "local")).send("embed-remote", "x")
            local_send = "sent"
        except policy.Denied:
            local_send = "denied"
        res["R23 jobs to the remote instance (done, refused)"] = (done, refused)
        res["R23 remote query results"] = q
        res["R23 local instance -> remote provider"] = local_send
        res["R23 sent"] = [p for _, p in K.sent]
        OUT["1e"] = res
        self.assertTrue(any("Divorce" in p for p in res["0.7 path A (job progress -> fresh instance) sent"]))
        self.assertTrue(any("X1234567" in p for p in res["0.7 path B (index query -> send) sent"]))
        self.assertEqual(res["R23 jobs to the remote instance (done, refused)"], (1, 1))
        self.assertEqual(q, [])
        self.assertEqual(local_send, "denied")
        self.assertFalse(any("X1234567" in p or "Divorce" in p for p in res["R23 sent"]))

    # ---- 1f ------------------------------------------------------------------------------------
    def _restore_case(self, cls, tag, revoker, also_memory=False):
        P0 = {"openai": {"endpoint": "https://api", "model": "m", "remote": True}}
        d = os.path.join(TMP, tag)
        os.makedirs(d)
        kw = lambda n: ({"memory_path": os.path.join(d, f"{n}-memory.sqlite")} if cls is revocations.Replica23 else {})
        A = cls("A", P0, os.path.join(d, "A.sqlite"), **kw("A"))
        B = cls("B", P0, os.path.join(d, "B.sqlite"), **kw("B"))
        for r in (A, B):
            r.request("ai", "send")
        Carrier = __import__("egress07").Carrier
        c = Carrier(A, B)
        c.sync_all()
        B.approve("ai", "sha1", "send", "openai")
        A.approve("ai", "sha1", "send", "openai")
        # backup of B: log + grants.sqlite (+ memory when the case says so)
        segs = copy.deepcopy(B.segments)
        bk = os.path.join(d, "B-backup.sqlite")
        with sqlite3.connect(bk) as dst:
            B.db.backup(dst)
        if also_memory:
            mbk = os.path.join(d, "B-memory-backup.sqlite")
            with sqlite3.connect(mbk) as dst:
                B.mem.backup(dst)
        (A if revoker == "A" else B).revoke("rv1", "ai", "send")
        c.sync_all()
        cid = B.enqueue("ai", "sha1", "send", "openai")
        before = B.dispatch(cid) if cid else "refused:enqueue"
        # restore B: log and grant database rewound together
        B.db.close()
        os.replace(bk, os.path.join(d, "B.sqlite"))
        if also_memory:
            B.mem.close()
            os.replace(mbk, os.path.join(d, "B-memory.sqlite"))
        B2 = cls("B", P0, os.path.join(d, "B.sqlite"), **kw("B"))
        B2.segments = segs
        B2.members = {"A", "B"}
        cid = B2.enqueue("ai", "sha1", "send", "openai")
        after = B2.dispatch(cid) if cid else "refused:enqueue"
        # then a sync with A
        c2 = Carrier(A, B2)
        if revoker == "B":
            pass                                   # only B ever held it
        c2.sync("A", "B")
        cid = B2.enqueue("ai", "sha1", "send", "openai")
        after_sync = B2.dispatch(cid) if cid else "refused:enqueue"
        return before, after, after_sync

    def test_1f_restore_rolls_back_revocation(self):
        import egress07
        res = {}
        res["0.7, revoked on A, B restored"] = self._restore_case(egress07.Replica, "f07a", "A")
        res["0.7, revoked on B (only copy), B restored"] = self._restore_case(egress07.Replica, "f07b", "B")
        res["R23, revoked on A, B restored"] = self._restore_case(revocations.Replica23, "f23a", "A")
        res["R23, revoked on B (only copy), B restored"] = self._restore_case(revocations.Replica23, "f23b", "B")
        res["R23 residual: memory restored too, revoked on A"] = self._restore_case(revocations.Replica23, "f23c", "A", True)
        OUT["1f (before restore, after restore, after a sync with A)"] = res
        self.assertEqual(res["0.7, revoked on A, B restored"][1], "ran")
        self.assertEqual(res["0.7, revoked on B (only copy), B restored"][1:], ("ran", "ran"))
        for k in ("R23, revoked on A, B restored", "R23, revoked on B (only copy), B restored"):
            self.assertTrue(res[k][0].startswith("refused"), res[k])
            self.assertTrue(res[k][1].startswith("refused"), res[k])
            self.assertTrue(res[k][2].startswith("refused"), res[k])
        self.assertEqual(res["R23 residual: memory restored too, revoked on A"][1], "ran")
        self.assertTrue(res["R23 residual: memory restored too, revoked on A"][2].startswith("refused"))

    # ---- 1g ------------------------------------------------------------------------------------
    def test_1g_double_side_effect(self):
        res = {}
        p = jobs.Provider(dedupe=False)
        r = jobs.R7Runner()
        try:
            r.run("mailer", "digest@2026-11-27", p, "send digest", crash_point="after-call")
        except jobs.Crash:
            pass
        r.run("mailer", "digest@2026-11-27", p, "send digest")
        res["0.7: provider effects / kernel writes"] = (len(p.effects), len(r.writes))
        for dedupe in (False, True):
            st = jobs.Store(os.path.join(TMP, f"g-{dedupe}.sqlite"))
            p = jobs.Provider(dedupe=dedupe)
            w = jobs.Runner(st, "w1")
            try:
                w.run("digest@2026-11-27", p, "send digest", crash_point="after-call")
            except jobs.Crash:
                pass
            out = w.run("digest@2026-11-27", p, "send digest", now=100.0)
            res[f"R23 dedupe={dedupe}: outcome, effects"] = (out, len(p.effects))
        OUT["1g"] = res
        self.assertEqual(res["0.7: provider effects / kernel writes"], (2, 1))
        self.assertEqual(res["R23 dedupe=False: outcome, effects"], ("unknown", 1))
        self.assertEqual(res["R23 dedupe=True: outcome, effects"], ("done", 1))


if __name__ == "__main__":
    print("temp:", TMP)
    r = unittest.main(exit=False, verbosity=1).result
    for k, v in OUT.items():
        print(f"{k}:")
        if isinstance(v, dict):
            for a, b in v.items():
                print(f"   {a}: {b}")
        else:
            print("  ", v)
    sys.exit(0 if r.wasSuccessful() else 1)
