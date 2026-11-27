"""1a-1d: reproduce the 0.6 failures with the copied 0.6 code, then rerun each case on R7/R8.
Run: python3 -B test_repro06.py   (prints the numbers recorded in RESULTS.txt)"""
import hashlib
import sys
import unicodedata
import unittest

import codec
import egress
import owntext
import owntext_b
import publish
import scenarios
import verify
from legacy import cite06, fences, grants06

NUM = {}
SHA1, SHA2 = "a" * 64, "b" * 64


def spec06_pin(body, heading):
    """PKF 0.6 §15 read literally: lines under the heading up to the next heading of ANY level, NFC, CRLF as
    LF, trailing whitespace removed per line, trailing blank lines removed (fences opaque, §6.2)."""
    body = unicodedata.normalize("NFC", body.replace("\r\n", "\n"))
    lines = body.split("\n")
    fl = [f for _, f in fences.fenced_lines(body)]
    heads = [i for i, ln in enumerate(lines) if not fl[i] and cite06.HEAD.match(ln)]
    for n, i in enumerate(heads):
        if cite06.norm_heading(cite06.HEAD.match(lines[i]).group(2)) == cite06.norm_heading(heading):
            end = heads[n + 1] if n + 1 < len(heads) else len(lines)
            own = [ln.rstrip() for ln in lines[i + 1:end]]
            while own and not own[-1]:
                own.pop()
            return hashlib.sha256("\n".join(own).encode()).hexdigest()[:16]


BODY_1A = "## Findings\nThe rate rose 4%.\n\n### Method\nSurvey of 200 households.\n"


class R1a(unittest.TestCase):
    def test_reproduce(self):
        t, _ = cite06.section_text(BODY_1A, "Findings")
        proto, spec = cite06.pin_of(t), spec06_pin(BODY_1A, "Findings")
        NUM["1a"] = (proto, spec)
        self.assertNotEqual(proto, spec)
        # and the prototype's pin moves when only the CHILD section is edited
        t2, _ = cite06.section_text(BODY_1A.replace("200", "300"), "Findings")
        self.assertNotEqual(cite06.pin_of(t2), proto)

    def test_rerun(self):
        a = owntext.sel(owntext.own_text(BODY_1A, "Findings"))
        b = owntext_b.sel(owntext_b.own_text(BODY_1A, "Findings"))
        NUM["1a-r7"] = (a, b)
        self.assertEqual(a, b)
        self.assertEqual(a, spec06_pin(BODY_1A, "Findings"))  # R7 keeps 0.6's span rule; the prototype was wrong
        self.assertEqual(owntext.sel(owntext.own_text(BODY_1A.replace("200", "300"), "Findings")), a)


HEADER = {"type": "note", "id": "pk_n1", "title": "Rates rose in 2026", "verified_by": ["human:tamas"],
          "verified_at": "2026-11-27"}
BODY = "Rates rose 4% in 2026.\n\n## Evidence\n- 2026-11-01 · [[survey#Findings]] · the rate · pin:0123456789abcdef ^e00001\n"


def literal_12(header, body):
    """PKF 0.6 §12 read literally: the record's revision without its append-only sections."""
    kept = cite06.sections(body)
    lines, secs = kept
    drop = set()
    for lvl, h, i, end in secs:
        if cite06.norm_heading(h) == "evidence":
            drop.update(range(i, end))
    b = "\n".join(ln for n, ln in enumerate(lines) if n not in drop)
    return hashlib.sha256(codec.canonical(header, b).encode()).hexdigest()[:16]


class R1b(unittest.TestCase):
    def test_reproduce_body_only(self):
        rev = cite06.revision(BODY, ("Evidence",))
        h = dict(HEADER, verified_rev=rev)
        retitled = dict(h, title="Rates FELL in 2026")
        s1 = cite06.verification_status(h, cite06.revision(BODY, ("Evidence",)))
        s2 = cite06.verification_status(retitled, cite06.revision(BODY, ("Evidence",)))
        NUM["1b-body"] = (rev, s1, s2)
        self.assertEqual(s2, "human-reviewed")  # the title changed meaning, the review still shows fresh

    def test_reproduce_self_inclusion(self):
        r0 = literal_12(HEADER, BODY)
        h = dict(HEADER, verified_rev=r0)
        r1 = literal_12(h, BODY)
        NUM["1b-self"] = (r0, r1)
        self.assertNotEqual(r0, r1)  # writing verified_rev changes the revision it records: stale at once

    def test_rerun(self):
        h = {k: v for k, v in HEADER.items()}
        body = verify.add_line(BODY, "Reviews", verify.attest("2026-11-27", "human:tamas", "reviewed", h, BODY, lid="r00001"))
        st0 = verify.status(h, body)
        v0 = verify.vp1(h, BODY)
        v1 = verify.vp1(h, body)  # after adding the attestation itself
        h2 = dict(h, verified_rev="ffff", verified_at="2027-01-01", checked="2027-01-01", updated="2027-01-02")
        st_meta = verify.status(h2, body)
        st_title = verify.status(dict(h, title="Rates FELL in 2026"), body)
        NUM["1b-r7"] = (v0, v1, st0[0], st_meta[0], st_title[0])
        self.assertEqual(v0, v1)
        self.assertEqual(st0[0], "human-reviewed")
        self.assertEqual(st_meta[0], "human-reviewed")
        self.assertEqual(st_title[0], "reviewed-earlier-version")


class R1c(unittest.TestCase):
    req = [{"device": "A", "module": "m", "cap": "net", "verdict": "request"}]
    rv = {"id": "r1", "module": "m", "cap": "net", "provider": None, "sha": None}

    def test_reproduce(self):
        q = egress.Queue06(grants06)
        appr = [{"module": "m", "sha": SHA1, "cap": "net", "provider": "openai", "origin": "local", "seen_revocations": set()}]
        call = {"module": "m", "sha": SHA1, "cap": "net", "provider": "openai"}
        self.assertTrue(q.enqueue(call, requests=self.req, approvals=appr, revocations=[]))
        # device B revokes; the revocation syncs to A before A's worker runs the queue
        ran = q.dispatch(requests=self.req, approvals=appr, revocations=[self.rv])
        # even with a dispatch-time re-check, a re-approval on A lets the stale queued call run
        q.enqueue(call, requests=self.req, approvals=appr, revocations=[])
        appr2 = appr + [dict(appr[0], seen_revocations={"r1"})]
        ran2 = q.dispatch_rechecked(requests=self.req, approvals=appr2, revocations=[self.rv])
        NUM["1c"] = (len(ran), len(ran2))
        self.assertEqual((len(ran), len(ran2)), (1, 1))

    def test_rerun(self):
        prov = {"openai": {"endpoint": "https://api.openai.example", "model": "m1", "remote": True}}
        A, B = egress.Replica("A", prov), egress.Replica("B", prov)
        car = egress.Carrier(A, B)
        A.request("m", "net")
        car.sync_all()
        A.approve("m", SHA1, "net", "openai")
        c1 = A.enqueue("m", SHA1, "net", "openai")
        c2 = A.enqueue("m", SHA1, "net", "openai")
        B.revoke("r1", "m", "net")
        car.sync("B", "A")
        out1 = A.dispatch(c1)
        A.approve("m", SHA1, "net", "openai")  # the person re-approves on A after seeing the revocation
        out2 = A.dispatch(c2)
        c3 = A.enqueue("m", SHA1, "net", "openai")
        out3 = A.dispatch(c3)  # new work under the new epoch runs
        NUM["1c-r8"] = (out1, out2, out3)
        self.assertEqual((out1, out2, out3), ("refused:grant", "refused:epoch", "ran"))


class R1d(unittest.TestCase):
    def test_reproduce(self):
        k, site, declared = scenarios.build_publish_vault()
        out = publish.publish06(site, ["project-site"], declared, grants06.effective_private)
        lk = scenarios.leaks(out)
        NUM["1d"] = lk
        kinds = {s for _, s in lk}
        self.assertIn("anna-passport-scan", kinds)   # canvas background filename (0.6 links omit it)
        self.assertIn("mood from journal", kinds)    # embedded chart, module claimed a public source
        self.assertIn("divorce", kinds)              # cached summary rendered by the template

    def test_rerun(self):
        k, site, _ = scenarios.build_publish_vault()
        inc, ref = publish.closure(site, ["project-site"])
        NUM["1d-r8"] = ref
        self.assertTrue(ref)
        reasons = " | ".join(" -> ".join(p) + " :: " + r for p, r in ref)
        for needle in ("node g1 background -> embed anna-passport-scan.png", "embed chart.png", "cached summary",
                       "embed meeting-digest", "result anna-1on1"):
            self.assertIn(needle, reasons)
        strict, _ = publish.render(site, inc, ref, "strict")
        omit, hits = publish.render(site, inc, ref, "omit")
        naive = {n: (k.assets[n]["bytes"] if t == "asset" else k.records[site.slugs[n]]["body"]) for t, n in inc}
        NUM["1d-r8-output"] = {"strict": strict, "omit-files": sorted(omit), "omit-leaks": scenarios.leaks(omit),
                               "name-hits": hits, "unrewritten-leaks": scenarios.leaks(naive)}
        self.assertIsNone(strict)
        self.assertEqual(scenarios.leaks(omit), [])
        self.assertEqual(hits, [])
        self.assertTrue(scenarios.leaks(naive))  # without rewriting, the allowed canvas still names the scan


if __name__ == "__main__":
    res = unittest.main(exit=False, verbosity=1).result
    for key in sorted(NUM):
        v = NUM[key]
        if key == "1d-r8":
            print(key)
            for p, r in v:
                print("   ", " -> ".join(p), "::", r)
        else:
            print(key, v)
    sys.exit(0 if res.wasSuccessful() else 1)
