"""R22: vp2 (review), ev2 (evidence binding), seal1 (seal), redaction vs purge, whole-document Canvas and
Excalidraw. Run: python3 -B test_r22.py"""
import copy
import json
import random
import sys
import unittest

import canvas
import cite
import owntext
import projections as P
import redact

OUT = {}
H = {"type": "note", "id": "pk_rep", "title": "Rents in Mill Town rose after the closure"}

# ---- the researcher fixture (copied from proto/review3/evidence/test_cite.py) -------------------------
PAGE = lambda t: "```text\n" + t + "\n```"
P1 = "Mill Town field survey, autumn 2026.\nMethod: door-to-door, 212 households."
P2 = "Rents rose 12% since the factory closed.\nMost tenants on short leases near the café."
P3 = "Families moved to the city in 2025.\nSchool rolls fell by a third."


def source_body(p1=P1, p2=P2, p3=P3, extra2=""):
    return (f"## Text\n### Page 1\n{PAGE(p1)}\n### Page 2\n{PAGE(p2)}\n{extra2}### Page 3\n{PAGE(p3)}\n"
            "## Notes\nScanned at the library.\n")


INTERVIEW = ("## Transcript\n### Q&A\n- [00:00:05] **Q:** Consent? ^t0005\n- [00:00:09] **A:** Yes. ^t0009\n"
             "### Rents\n- [00:01:12] **A:** Rents rose since the factory closed. ^t0072\n- [00:01:20] **A:** Some moved away.\n"
             "### Q&A\n- [00:05:00] **Q:** Anything else? ^t0300\n- [00:05:04] **A:** The bus stopped running. ^t0304\n")


def vault0():
    v = cite.Vault()
    v.put(cite.Record("pk_src", "mill-town-survey", {"type": "source", "title": "Mill Town survey"}, source_body()))
    v.put(cite.Record("pk_int", "interview-anna", {"type": "source", "title": "Interview"}, INTERVIEW))
    return v


def report_lines(v):
    src, inter = v.by_id["pk_src"], v.by_id["pk_int"]
    return [cite.make_line("2026-11-20", src, "Text#Page 2", "rents rose after the closure",
                           quote="Rents rose 12% since the factory closed.", lid="e00001"),
            cite.make_line("2026-11-20", inter, "Rents", "a resident confirms", quote="Rents rose since the factory closed.",
                           lid="e00002"),
            cite.make_line("2026-11-20", inter, "^t0072", "the exact line", lid="e00003")]


def reviewed_report(v):
    body = "Rents rose about 12% after the factory closed.\n\n## Evidence\n" + "\n".join(report_lines(v)) + "\n"
    return P.add_line(body, "Reviews", P.attest("2026-11-25", "human:tamas", "reviewed", H, body, v, lid="r00001"))


def setb(rec, body):
    rec.body = body


def delete_and_reuse(v):
    body = v.by_id["pk_src"].body
    v.delete("pk_src")
    v.put(cite.Record("pk_new", "mill-town-survey", {"type": "source"}, body))


src = lambda v: v.by_id["pk_src"]
inter = lambda v: v.by_id["pk_int"]
CASES = [  # name, mutate, citation, expected code, expected flag prefix
    ("baseline", lambda v: None, "e00001", "ok", None),
    ("re-extract, identical bytes", lambda v: setb(src(v), source_body()), "e00001", "ok", None),
    ("re-extract, CRLF + NFD + trailing spaces", lambda v: setb(src(v), source_body(
        p2=P2.replace("\n", "  \n").replace("é", "é")).replace("\n", "\r\n")), "e00001", "ok", None),
    ("re-extract, reflowed", lambda v: setb(src(v), source_body(p2=P2.replace("\n", " ").replace("factory ", "factory\n"))),
     "e00001", "text-changed", "quote-present"),
    ("re-extract, words move to the next page", lambda v: setb(src(v), source_body(
        p2="Most tenants on short leases.", p3="Rents rose 12% since the factory closed.\n" + P3)),
     "e00001", "text-changed", "quote-moved:Text#Page 3"),
    ("re-extract, OCR changes the words", lambda v: setb(src(v), source_body(p2=P2.replace("12%", "1 2%"))),
     "e00001", "text-changed", "quote-gone"),
    ("rename target, wikilink not yet rewritten", lambda v: setattr(src(v), "slug", "mill-town-survey-2026"),
     "e00001", "ok", "relink:"),
    ("edit target title", lambda v: src(v).header.update(title="Mill Town survey (final)"), "e00001", "ok", None),
    ("edit another section of the target", lambda v: setb(src(v), source_body().replace("library", "town hall")),
     "e00001", "ok", None),
    ("add a child heading inside the cited section", lambda v: setb(src(v), source_body(extra2="#### Figure 3\nA chart.\n")),
     "e00001", "ok", None),
    ("rename the cited heading (link not rewritten)", lambda v: setb(src(v), source_body().replace("### Page 2", "### Page 2 (scanned)")),
     "e00001", "moved", "re-anchor:Text#Page 2 (scanned)"),
    ("reorder pages", lambda v: setb(src(v), source_body(p1=P3, p3=P1)), "e00001", "ok", None),
    ("target deleted, slug reused by a copy", delete_and_reuse, "e00001", "target-deleted", "link-reused:pk_new"),
    ("heading citation, transcript re-anchored", lambda v: setb(inter(v), INTERVIEW.replace("^t0072", "^t0071")),
     "e00002", "ok", None),
    ("block citation, transcript re-anchored", lambda v: setb(inter(v), INTERVIEW.replace("^t0072", "^t0071")),
     "e00003", "moved", "re-anchor:^t0071"),
    ("block citation, words of the line edited", lambda v: setb(inter(v), INTERVIEW.replace("Rents rose since", "Rents doubled since")),
     "e00003", "text-changed", "no-quote"),
    ("Obsidian appends ^id to a line in the cited section", lambda v: setb(inter(v), INTERVIEW.replace("Some moved away.", "Some moved away. ^a1b2c3")),
     "e00002", "ok", None),
]


class Review(unittest.TestCase):
    def test_researcher_cases_under_vp2(self):
        rows = []
        for name, mut, which, code, flag in CASES:
            v = vault0()
            body = reviewed_report(v)
            vp_before = P.vp2(H, body)
            mut(v)
            got = {c["id"]: cite.classify(c, v) for c in cite.live_citations(P.section_lines(body, "Evidence"))}[which]
            st = P.status(H, body, v)
            drift = got[0] in cite.DRIFT
            rows.append((name, which, got[0], ",".join(got[1]), st[0], ",".join(st[1]) or "-"))
            self.assertEqual(got[0], code, name)
            if flag:
                self.assertTrue(any(f.startswith(flag) for f in got[1]), (name, got))
            self.assertEqual(P.vp2(H, body), vp_before)
            self.assertEqual(st[0], "human-reviewed", name)
            self.assertEqual(st[1] == ["evidence-changed-since-review"], drift, (name, st))
        OUT["researcher cases (17)"] = rows

    def test_grammar_lines_are_excluded_line_by_line(self):
        v = vault0()
        base = "Rents rose.\n"
        ev = report_lines(v)
        att = P.attest("2026-11-25", "human:tamas", "reviewed", H, base, lid="r00001")
        log = "- 2026-11-26 09:10 · imported from capture ^l00001"
        red = cite.make_redaction("2026-11-27", "e00002", "wrong person", lid="x00001")
        cor = cite.make_line("2026-11-27", v.by_id["pk_src"], "Text#Page 1", "method", corrects="e00001", lid="c00001")
        same = {
            "first evidence line creates the section": "Rents rose.\n\n## Evidence\n" + ev[0] + "\n",
            "three evidence lines": "Rents rose.\n\n## Evidence\n" + "\n".join(ev) + "\n",
            "lines in another order, blank lines between": "Rents rose.\n\n## Evidence\n\n" + "\n\n".join(reversed(ev)) + "\n",
            "a review line": "Rents rose.\n\n## Reviews\n" + att + "\n",
            "a log line": "Rents rose.\n\n## Log\n" + log + "\n",
            "a redaction and a correction": "Rents rose.\n\n## Evidence\n" + red + "\n" + cor + "\n",
            "header: updated, checked": None,
        }
        v0 = P.vp2(H, base)
        res = {}
        for k, b in same.items():
            res[k] = (P.vp2(dict(H, updated="2026-11-27", checked="2026-11-27"), base) if b is None else P.vp2(H, b)) == v0
        changed = {
            "nested ### Claim under Evidence": "Rents rose.\n\n## Evidence\n" + ev[0] + "\n### Claim\nRents fell.\n",
            "prose under Evidence": "Rents rose.\n\n## Evidence\n" + ev[0] + "\nActually they fell.\n",
            "a fenced block under Reviews": "Rents rose.\n\n## Reviews\n```\n" + att + "\n```\n",
            "an indented continuation": "Rents rose.\n\n## Evidence\n" + ev[0] + "\n  (and more)\n",
            "a near-miss evidence line (no ^id)": "Rents rose.\n\n## Evidence\n" + ev[0].rsplit(" ^", 1)[0] + "\n",
            "an evidence line with trailing spaces": "Rents rose.\n\n## Evidence\n" + ev[0] + "  \n",
            "### Evidence (level 3) is not append-only": "Rents rose.\n\n### Evidence\n" + ev[0] + "\n",
            "a log line under Evidence (wrong grammar)": "Rents rose.\n\n## Evidence\n" + log + "\n",
            "the current text": "Rents fell.\n",
        }
        for k, b in changed.items():
            res[k] = P.vp2(H, b) != v0
        OUT["vp2 grammar (True = as intended)"] = res
        self.assertTrue(all(res.values()), res)

    def test_random_appends_never_change_vp2_and_other_content_always_does(self):
        rng = random.Random(22)
        v = vault0()
        appends = same = inserts = caught = 0
        for trial in range(1500):
            parts = ["Claim text %d.\n" % trial]
            secs = rng.sample(["Evidence", "Log", "Reviews", "Related", "Notes"], rng.randint(1, 4))
            body = parts[0]
            for s in secs:
                body += f"\n## {s}\n"
                if rng.random() < 0.5:
                    body += f"### Sub {s}\nnested words {rng.randint(0, 9)}\n"
            h = dict(H)
            d0 = P.vp2(h, body)
            # append grammar lines to append-only sections
            b2 = body
            for _ in range(rng.randint(1, 5)):
                s = rng.choice(["Evidence", "Log", "Reviews"])
                if s == "Evidence":
                    ln = cite.make_line("2026-11-%02d" % rng.randint(1, 28), v.by_id["pk_src"], "Text#Page 2", "w%d" % rng.randint(0, 99), lid=cite.new_id(rng))
                elif s == "Log":
                    ln = "- 2026-11-%02d · event %d ^%s" % (rng.randint(1, 28), rng.randint(0, 99), cite.new_id(rng))
                else:
                    ln = "- 2026-11-%02d · agent:x · checked · vp2:%016x ^%s" % (rng.randint(1, 28), rng.getrandbits(64), cite.new_id(rng))
                b2 = P.add_line(b2, s, ln)
            appends += 1
            same += P.vp2(h, b2) == d0
            # insert one non-grammar line somewhere under an append-only heading
            d = owntext.Doc(b2)
            targets = [k for k, (i, lvl, t) in enumerate(d.headings) if lvl == 2 and owntext.heading_key(t) in P.APPEND_ONLY]
            k = rng.choice(targets)
            a, b = d.subtree_span(k)
            pos = rng.randint(a + 1, b)
            lines = d.lines[:pos] + [rng.choice(["free prose %d" % trial, "### Claim %d" % trial, "  continued %d" % trial])] + d.lines[pos:]
            b3 = "\n".join(lines)
            inserts += 1
            caught += P.vp2(h, b3) != P.vp2(h, b2)
        OUT["vp2 fuzz"] = {"documents": appends, "grammar appends kept vp2": same,
                           "non-grammar inserts": inserts, "caught": caught}
        self.assertEqual(same, appends)
        self.assertEqual(caught, inserts)


class Evidence(unittest.TestCase):
    def test_ev2_cases(self):
        v = vault0()
        body = reviewed_report(v)
        res = {}
        red = P.add_line(body, "Evidence", cite.make_redaction("2026-11-27", "e00002", "wrong person", lid="x00001"))
        res["redaction"] = P.status(H, red, v)[1]
        cor = P.add_line(body, "Evidence", cite.make_line("2026-11-27", v.by_id["pk_src"], "Text#Page 1", "method",
                                                         corrects="e00001", lid="c00001"))
        res["correction"] = P.status(H, cor, v)[1]
        res["in-place edit of 'what it shows'"] = P.status(H, body.replace("a resident confirms", "a resident denies"), v)[1]
        # anchor stays, text changes twice: ev2 follows the current text
        v2 = vault0()
        e1 = P.ev2(body, v2)
        inter(v2).body = INTERVIEW.replace("Rents rose since", "Rents doubled since")
        e2 = P.ev2(body, v2)
        inter(v2).body = INTERVIEW.replace("Rents rose since", "Rents tripled since")
        e3 = P.ev2(body, v2)
        res["anchor kept, text changed twice: three distinct ev2"] = len({e1, e2, e3}) == 3
        # two blocks with the same text: cite one, delete it, the other matches -> moved, ambiguity flagged
        v3 = cite.Vault()
        v3.put(cite.Record("pk_d", "dup", {}, "## A\nSame words. ^b1\n\nSame words. ^b2\n"))
        ln = cite.make_line("2026-11-20", v3.by_id["pk_d"], "^b1", "x", lid="d00001")
        b = "Claim.\n\n## Evidence\n" + ln + "\n"
        e_a = P.ev2(b, v3)
        v3.by_id["pk_d"].body = "## A\nSame words. ^b2\n\nSame words. ^b3\n"
        c = cite.parse_line(ln)
        res["two blocks match after the cited anchor is gone"] = cite.classify(c, v3)
        res["  ev2 unchanged (the cited words still exist)"] = P.ev2(b, v3) == e_a
        OUT["ev2"] = res
        self.assertEqual(res["redaction"], ["evidence-changed-since-review"])
        self.assertEqual(res["correction"], ["evidence-changed-since-review"])
        self.assertEqual(res["in-place edit of 'what it shows'"], ["evidence-changed-since-review"])
        self.assertTrue(res["anchor kept, text changed twice: three distinct ev2"])
        self.assertEqual(res["two blocks match after the cited anchor is gone"][0], "moved")
        self.assertIn("selector-ambiguous", res["two blocks match after the cited anchor is gone"][1])


class Seal(unittest.TestCase):
    def test_seal_rules(self):
        body = "## Content\nIntro.\n```md\n## not a heading\n```\n### Page 1\nA ![[scan.png]]\n## Notes\nfree\n"
        res = {"fenced ## belongs to the section": "## not a heading" in P.seal_text(body, "Content"),
               "absent section": P.seal_text(body, "Missing") == "\0absent",
               "asset rename keeps the seal": P.seal(body, ["Content"], {"scan.png": "ab"}) ==
               P.seal(body.replace("scan.png", "scan-2026.png"), ["Content"], {"scan-2026.png": "ab"}),
               "asset bytes change breaks it": P.seal(body, ["Content"], {"scan.png": "ab"}) != P.seal(body, ["Content"], {"scan.png": "cd"}),
               "Notes edit keeps it": P.seal(body, ["Content"]) == P.seal(body.replace("free", "changed"), ["Content"])}
        OUT["seal"] = res
        self.assertTrue(all(res.values()), res)

    def test_seal_equals_own_text_without_children(self):
        rng = random.Random(7)
        n = same = prefix = 0
        for _ in range(2000):
            secs = []
            for i in range(rng.randint(1, 5)):
                lvl = rng.choice([1, 2, 2, 3, 4])
                txt = "\n".join(rng.choice(["alpha", "beta ^a%d" % i, "", "```", "## fenced", "gamma  ", "delta\r"])
                                for _ in range(rng.randint(0, 5)))
                secs.append("#" * lvl + f" S{i}\n" + txt)
            body = "\n".join(secs) + "\n"
            d = owntext.Doc(body)
            for k, (i, lvl, t) in enumerate(d.headings):
                if lvl != 2 or any(x[2] == t for x in d.headings[:k]):
                    continue
                n += 1
                st = P.seal_text(body, t)
                own = d.own_text(k)
                a, b = d.subtree_span(k)
                if b == d.own_span(k)[1]:
                    same += st == own
                else:
                    prefix += st.startswith(own)
        OUT["seal vs own text (random)"] = {"level-2 sections": n, "childless and equal": same, "with children, own text a prefix": prefix}
        self.assertEqual(same + prefix, n)


class Redaction(unittest.TestCase):
    def test_redact_then_purge(self):
        v = vault0()
        SECRET = "Anna Kovacs, 14 Mill Lane"
        sec = cite.make_line("2026-11-20", v.by_id["pk_int"], "Rents", "named " + SECRET, lid="s00001")
        good = report_lines(v)[0]
        note = "Claim.\n\n## Evidence\n" + good + "\n"
        A, B = redact.Replica("A"), redact.Replica("B")
        A.put(note)
        A.put(note.rstrip("\n") + "\n" + sec + "\n")
        B.receive(A.current)
        A.custody["notes/claim.md"] = A.current
        A.conflicts["notes/claim (conflict B).md"] = A.current + "extra\n"
        A.backups = [{"id": "b1", "reachable": True, "files": {"claim.md": A.current}},
                     {"id": "b2", "reachable": False, "files": {"claim.md": A.current}}]
        A.put(A.current)  # one more save (snapshot boundary)
        res = {"before redaction": len(A.holders(SECRET))}
        A.redact("2026-11-27", "s00001", "names a private person", "x00001")
        res["after redaction: current holds it"] = "current" in A.holders(SECRET)
        res["after redaction: other places"] = A.holders(SECRET)
        try:
            A.purge("e00001")
            res["purge of an unredacted line"] = "allowed"
        except ValueError:
            res["purge of an unredacted line"] = "refused"
        pending = A.purge("s00001")
        res["after purge"] = A.holders(SECRET)
        res["pending"] = pending
        res["chain verifies after purge"] = A.verify_chain()
        # a peer that has not purged sends its stale copy back
        stripped = A.receive(B.current)
        res["stale peer copy arrives: stripped on receipt"] = stripped
        res["after the stale copy"] = A.holders(SECRET)
        res["B still holds it until it applies the purge"] = len(B.holders(SECRET))
        B.redact("2026-11-27", "s00001", "names a private person", "x00001")
        B.purge("s00001")
        res["B after redaction + purge"] = B.holders(SECRET)
        # tampering is still detected
        A.log[0]["payload"] = "tampered"
        res["tampered payload detected"] = not A.verify_chain()
        OUT["redaction vs purge"] = res
        self.assertFalse(res["after redaction: current holds it"])
        self.assertTrue(len(res["after redaction: other places"]) >= 6)
        self.assertEqual(res["purge of an unredacted line"], "refused")
        self.assertEqual(res["after purge"], ["backup:b2:claim.md(offline)"])
        self.assertEqual(pending, ["backup:b2 (offline)"])
        self.assertTrue(res["chain verifies after purge"])
        self.assertTrue(stripped)
        self.assertEqual(res["after the stale copy"], ["backup:b2:claim.md(offline)"])
        self.assertEqual(res["B after redaction + purge"], [])
        self.assertTrue(res["tampered payload detected"])


# ---- Canvas ---------------------------------------------------------------------------------------
def rnd_node(rng, i):
    n = {"id": i, "type": rng.choice(["text", "file", "group"]), "x": rng.randint(0, 900), "y": rng.randint(0, 900),
         "width": 100, "height": 60}
    if n["type"] == "text":
        n["text"] = "t" + i
    elif n["type"] == "file":
        n["file"] = f"notes/{i}.md"
    if rng.random() < 0.3:
        n["pkUnknown"] = {"v": rng.randint(0, 9)}
    return n


def edit(rng, doc, counter):
    """One editor save: always produces a valid document (an editor never saves a dangling edge)."""
    d = copy.deepcopy(doc)
    ids = [n["id"] for n in d["nodes"]]
    op = rng.choice(["add", "del", "text", "edge", "elabel", "edel", "reorder", "unknown"])
    counter[0] += 1
    u = f"{counter[0]}"
    if op == "add" or not ids:
        d["nodes"].append(rnd_node(rng, "n" + u))
    elif op == "del":
        x = rng.choice(ids)
        d["nodes"] = [n for n in d["nodes"] if n["id"] != x]
        d["edges"] = [e for e in d["edges"] if x not in (e["fromNode"], e["toNode"])]
    elif op == "text":
        n = rng.choice(d["nodes"])
        n["x"] += 1
        n["text" if n["type"] == "text" else "label"] = "v" + u
    elif op == "edge" and len(ids) >= 2:
        a, b = rng.sample(ids, 2)
        d["edges"].append({"id": "e" + u, "fromNode": a, "toNode": b})
    elif op == "elabel" and d["edges"]:
        rng.choice(d["edges"])["label"] = "l" + u
    elif op == "edel" and d["edges"]:
        d["edges"].pop(rng.randrange(len(d["edges"])))
    elif op == "reorder" and len(ids) >= 2:
        n = d["nodes"].pop(rng.randrange(len(d["nodes"])))
        d["nodes"].insert(rng.randrange(len(d["nodes"]) + 1), n)
    else:
        d["pkTop"] = {"seen": u}
    return d


class Canvas(unittest.TestCase):
    def test_random_histories(self):
        rng = random.Random(2026)
        N = 2500
        whole_bad = conv_bad = invented = 0
        siblings_hist = {}
        pern_dangling = pern_order = pern_any = 0
        for h in range(N):
            k = rng.randint(2, 4)
            base = {"nodes": [rnd_node(rng, f"b{i}") for i in range(rng.randint(2, 6))], "edges": []}
            ids = [n["id"] for n in base["nodes"]]
            for i in range(rng.randint(0, 4)):
                a, b = rng.sample(ids, 2)
                base["edges"].append({"id": f"be{i}", "fromNode": a, "toNode": b})
            W = [canvas.WholeDoc(f"r{i}", base) for i in range(k)]
            PN = [canvas.PerNode(f"r{i}", base) for i in range(k)]
            view = [copy.deepcopy(base) for _ in range(k)]
            written = {canvas.canon(base)}
            counter = [0]
            for step in range(rng.randint(2, 10)):
                i = rng.randrange(k)
                if rng.random() < 0.65:
                    # editor on replica i edits what it shows (whole-doc: a sibling if several -> resolve to one)
                    cur = W[i].current()
                    if cur is None:
                        cur = json.loads(rng.choice(W[i].siblings()))
                    new = edit(rng, cur, counter)
                    W[i].write(new)
                    written.add(canvas.canon(new))
                    pv = PN[i].materialise()[0]
                    PN[i].apply(pv, edit(rng, pv, counter) if not canvas.valid(pv) else pv)
                else:
                    j = rng.randrange(k)
                    if i != j:
                        W[i].merge(W[j])
                        PN[i].merge(PN[j])
            for i in range(k):
                for j in range(k):
                    if i != j:
                        W[i].merge(W[j])
                        PN[i].merge(PN[j])
            sibs = W[0].siblings()
            siblings_hist[len(sibs)] = siblings_hist.get(len(sibs), 0) + 1
            for w in W:
                if w.siblings() != sibs:
                    conv_bad += 1
                for s in w.siblings():
                    if canvas.valid(json.loads(s)):
                        whole_bad += 1
                    if s not in written:
                        invented += 1
            doc, conf, order_ok = PN[0].materialise()
            probs = canvas.valid(doc)
            dang = any(p.startswith("dangling") for p in probs)
            pern_dangling += dang
            pern_order += not order_ok
            pern_any += bool(probs) or not order_ok
        OUT["canvas random histories"] = {
            "histories": N, "whole-doc invalid siblings": whole_bad, "whole-doc not converged": conv_bad,
            "whole-doc sibling no writer wrote": invented, "whole-doc sibling counts": dict(sorted(siblings_hist.items())),
            "per-node (0.7) dangling edge": pern_dangling, "per-node order register incomplete": pern_order,
            "per-node invalid in any way": pern_any}
        self.assertEqual((whole_bad, conv_bad, invented), (0, 0, 0))
        self.assertGreater(pern_dangling, 0)

    def test_obsidian_reformat_is_not_a_change(self):
        base = {"nodes": [{"id": "a", "type": "text", "text": "x", "x": 0, "y": 0, "width": 1, "height": 1}], "edges": []}
        reformatted = json.loads(json.dumps(base, indent="\t"))
        reformatted["nodes"][0] = dict(reversed(list(reformatted["nodes"][0].items())))
        W1, W2 = canvas.WholeDoc("A", base), canvas.WholeDoc("B", base)
        W1.write(reformatted)
        W2.write(base)
        W1.merge(W2)
        self.assertEqual(len(W1.siblings()), 1)


class Excalidraw(unittest.TestCase):
    def test_scene_whole_document(self):
        scene = {"type": "excalidraw", "elements": [
            {"id": "r1", "type": "rectangle", "boundElements": [{"id": "a1", "type": "arrow"}]},
            {"id": "a1", "type": "arrow", "startBinding": {"elementId": "r1"}, "endBinding": None}]}
        own = "---\nid: pk_x\n---\n## Notes\nA sketch.\n"
        f1, f2 = canvas.excalidraw_md(own, scene, 9), canvas.excalidraw_md(own, scene, 1)
        res = {"recompressed bytes differ": f1 != f2,
               "scenes equal": canvas.canon(canvas.excalidraw_scene(f1)) == canvas.canon(canvas.excalidraw_scene(f2))}
        sa = copy.deepcopy(scene)
        sa["elements"] = [sa["elements"][1]]                    # A deletes the rectangle and unbinds the arrow
        sa["elements"][0]["startBinding"] = None
        sb = copy.deepcopy(scene)
        sb["elements"][0]["boundElements"].append({"id": "t9", "type": "text"})
        sb["elements"].append({"id": "t9", "type": "text", "containerId": "r1"})
        W1, W2 = canvas.WholeDoc("A", scene), canvas.WholeDoc("B", scene)
        W1.write(sa)
        W2.write(sb)
        W1.merge(W2)
        res["concurrent scene edits -> siblings"] = len(W1.siblings())
        res["each sibling valid"] = [canvas.scene_valid(json.loads(s)) for s in W1.siblings()]
        # what an element-wise merge would produce
        merged = {e["id"]: e for e in sb["elements"]}
        merged.pop("r1")
        merged["a1"] = sa["elements"][0]
        res["element-wise merge would leave"] = canvas.scene_valid({"elements": list(merged.values())}) or \
            ["text t9 contained in deleted r1"] if any(e.get("containerId") == "r1" for e in merged.values()) else []
        OUT["excalidraw"] = res
        self.assertTrue(res["recompressed bytes differ"] and res["scenes equal"])
        self.assertEqual(res["concurrent scene edits -> siblings"], 2)
        self.assertEqual(res["each sibling valid"], [[], []])


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=1).result
    for k, v in OUT.items():
        print(f"{k}:")
        if isinstance(v, dict):
            for a, b in v.items():
                print(f"   {a}: {b}")
        elif isinstance(v, list):
            for row in v:
                print("   %-52s %-6s %-13s %-38s | %s %s" % row)
        else:
            print("  ", v)
    sys.exit(0 if r.wasSuccessful() else 1)
