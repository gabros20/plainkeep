"""R7: citations by id + selector, drift classes, the researcher scenario, corrects/redacts with union merge,
verification projection v1 and attestations. Run: python3 -B test_cite.py"""
import random
import sys
import unittest

import cite
import owntext
import verify
from legacy import cite06

OUT = {}

PAGE = lambda t: "```text\n" + t + "\n```"
P1 = "Mill Town field survey, autumn 2026.\nMethod: door-to-door, 212 households."
P2 = "Rents rose 12% since the factory closed.\nMost tenants on short leases near the caf\u00e9."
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


def report(v, rng):
    src, inter = v.by_id["pk_src"], v.by_id["pk_int"]
    lines = [
        cite.make_line("2026-11-20", src, "Text#Page 2", "rents rose after the closure",
                       quote="Rents rose 12% since the factory closed.", lid="e00001"),
        cite.make_line("2026-11-20", inter, "Rents", "a resident confirms", quote="Rents rose since the factory closed.",
                       lid="e00002"),
        cite.make_line("2026-11-20", inter, "^t0072", "the exact line", lid="e00003"),
    ]
    return lines


class Grammar(unittest.TestCase):
    def test_roundtrip(self):
        v = vault0()
        ln = cite.make_line("2026-11-20", v.by_id["pk_src"], "Text#Page 2", "what · it shows",
                            quote="Rents rose 12%", lid="abc123")
        p = cite.parse_line(ln)
        self.assertEqual((p["slug"], p["frag"], p["text"], p["quote"], p["target_id"], p["id"]),
                         ("mill-town-survey", "Text#Page 2", "what · it shows", "Rents rose 12%", "pk_src", "abc123"))
        with self.assertRaises(ValueError):
            cite.make_line("2026-11-20", v.by_id["pk_src"], "Text#Page 2", "x", quote="not there")
        r = cite.parse_line(cite.make_redaction("2026-11-22", "abc123", "names a private person", lid="zzz999"))
        self.assertEqual((r["kind"], r["target"]), ("redact", "abc123"))


class Drift(unittest.TestCase):
    """The researcher scenario: one change at a time from the same baseline."""

    def run_case(self, mutate, which="e00001"):
        rng = random.Random(1)
        v = vault0()
        lines = report(v, rng)
        p = {c["id"]: c for c in map(cite.parse_line, lines)}[which]
        frag06 = p["frag"].split("#")[-1] if not p["frag"].startswith("^") else p["frag"]
        t06, _ = cite06.cited_text(v.by_id[p["target_id"]].body, frag06)
        line06 = (f"- 2026-11-20 · [[{p['slug']}#{frag06}]] · x" + (f' · "{p["quote"]}"' if p["quote"] else "")
                  + f" · pin:{cite06.pin_of(t06)} ^{which}")
        mutate(v)
        res = {lid: (code, flags) for lid, code, flags in cite.check_note(lines, v)}

        def lookup(slug):
            hits = v.by_slug(slug)
            return hits[0].body if hits else None
        old = [c for c, _ in cite06.check_evidence("## Evidence\n" + line06 + "\n", lookup)]
        return res[which] + (",".join(old) or "pass",)

    def expect(self, name, mutate, code, flag_prefix=None, which="e00001"):
        got = self.run_case(mutate, which)
        OUT.setdefault("drift", []).append((name, which, got[0], got[1], "DRIFT" if got[0] in cite.DRIFT else "no drift", got[2]))
        self.assertEqual(got[0], code, (name, got))
        if flag_prefix:
            self.assertTrue(any(f.startswith(flag_prefix) for f in got[1]), (name, got))

    def test_cases(self):
        src = lambda v: v.by_id["pk_src"]
        inter = lambda v: v.by_id["pk_int"]

        def setb(rec, body):
            rec.body = body

        self.expect("baseline", lambda v: None, "ok")
        self.expect("re-extract, identical bytes", lambda v: setb(src(v), source_body()), "ok")
        self.expect("re-extract, CRLF + NFD + trailing spaces",
                    lambda v: setb(src(v), source_body(p2=P2.replace("\n", "  \n").replace("\u00e9", "e\u0301"))
                                   .replace("\n", "\r\n")), "ok")
        self.expect("re-extract, reflowed (same words, new line breaks)",
                    lambda v: setb(src(v), source_body(p2=P2.replace("\n", " ").replace("factory ", "factory\n"))),
                    "text-changed", "quote-present")
        self.expect("re-extract, words move to the next page",
                    lambda v: setb(src(v), source_body(p2="Most tenants on short leases.",
                                                      p3="Rents rose 12% since the factory closed.\n" + P3)),
                    "text-changed", "quote-moved:Text#Page 3")
        self.expect("re-extract, OCR changes the words",
                    lambda v: setb(src(v), source_body(p2=P2.replace("12%", "1 2%"))), "text-changed", "quote-gone")
        self.expect("rename target, wikilink not yet rewritten",
                    lambda v: setattr(src(v), "slug", "mill-town-survey-2026"), "ok", "relink:")
        self.expect("edit target title", lambda v: src(v).header.update(title="Mill Town survey (final)"), "ok")
        self.expect("edit another section of the target",
                    lambda v: setb(src(v), source_body().replace("library", "town hall")), "ok")
        self.expect("add a child heading inside the cited section",
                    lambda v: setb(src(v), source_body(extra2="#### Figure 3\nA chart of rents.\n")), "ok")
        self.expect("rename the cited heading (link not rewritten)",
                    lambda v: setb(src(v), source_body().replace("### Page 2", "### Page 2 (scanned)")),
                    "moved", "re-anchor:Text#Page 2 (scanned)")
        self.expect("reorder pages", lambda v: setb(src(v), source_body(p1=P3, p3=P1)), "ok")

        def delete_and_reuse(v):
            body = v.by_id["pk_src"].body
            v.delete("pk_src")
            v.put(cite.Record("pk_new", "mill-town-survey", {"type": "source"}, body))
        self.expect("target deleted, slug reused by a copy with the same text", delete_and_reuse,
                    "target-deleted", "link-reused:pk_new")
        # transcript citations
        self.expect("heading citation, transcript re-anchored", lambda v: setb(inter(v), INTERVIEW.replace("^t0072", "^t0071")),
                    "ok", None, "e00002")
        self.expect("block citation, transcript re-anchored", lambda v: setb(inter(v), INTERVIEW.replace("^t0072", "^t0071")),
                    "moved", "re-anchor:^t0071", "e00003")
        self.expect("block citation, words of the line edited",
                    lambda v: setb(inter(v), INTERVIEW.replace("Rents rose since", "Rents doubled since")), "text-changed",
                    "no-quote", "e00003")
        self.expect("someone links a line in the cited section (Obsidian appends ^id)",
                    lambda v: setb(inter(v), INTERVIEW.replace("Some moved away.", "Some moved away. ^a1b2c3")), "ok", None, "e00002")

    def test_obsidian_block_link_does_not_drift(self):
        body = "## Findings\nRents rose 12%.\nTenants left.\n"
        s0 = owntext.sel(owntext.own_text(body, "Findings"))
        s1 = owntext.sel(owntext.own_text(body.replace("Tenants left.", "Tenants left. ^a1b2c3"), "Findings"))
        t06 = [cite06.pin_of(cite06.section_text(b, "Findings")[0]) for b in (body, body.replace("Tenants left.", "Tenants left. ^a1b2c3"))]
        OUT["block-link"] = {"r7": (s0, s1), "0.6": tuple(t06)}
        self.assertEqual(s0, s1)
        self.assertNotEqual(*t06)

    def test_duplicate_heading_resolved_by_selector(self):
        v = vault0()
        ln = cite.make_line("2026-11-20", v.by_id["pk_int"], "Q&A", "x", lid="dup001")
        # cite the SECOND Q&A by building its selector by hand
        d = owntext.Doc(INTERVIEW)
        second = [k for k in d.find("Q&A")][1]
        ln2 = ln.replace(cite.parse_line(ln)["sel"], owntext.sel(d.own_text(second)))
        got = cite.classify(cite.parse_line(ln2), v)
        old = cite06.check_evidence("## Evidence\n- 2026-11-20 · [[interview-anna#Q&A]] · x · pin:"
                                    + owntext.sel(d.own_text(second)) + " ^dup001\n", lambda s: INTERVIEW)
        OUT["duplicate"] = {"r7": got, "0.6": [c for c, _ in old]}
        self.assertEqual(got[0], "ok")
        self.assertIn("duplicate-heading-resolved-by-selector", got[1])
        self.assertTrue(any(c.startswith("citation-drift") for c, _ in old))

    def test_reused_slug_passes_in_06(self):
        """0.6: a content-only pin passes when another record takes the name with the same text."""
        body = source_body()
        t, _ = cite06.section_text(body, "Page 2")
        line06 = f"- 2026-11-20 · [[mill-town-survey#Page 2]] · x · pin:{cite06.pin_of(t)} ^e00001"
        findings = cite06.check_evidence("## Evidence\n" + line06 + "\n", lambda s: body)  # a different record now
        OUT["reuse-0.6-findings"] = findings
        self.assertEqual(findings, [])


class Merge(unittest.TestCase):
    def lines(self):
        v = vault0()
        src = v.by_id["pk_src"]
        a = cite.make_line("2026-11-20", src, "Text#Page 2", "claim A", lid="aaaaa1")
        b = cite.make_line("2026-11-21", src, "Text#Page 3", "claim A, corrected", corrects="aaaaa1", lid="bbbbb2")
        c = cite.make_line("2026-11-21", src, "Text#Page 1", "names a private person", lid="ccccc3")
        d = cite.make_redaction("2026-11-22", "ccccc3", "private person", lid="ddddd4")
        e = cite.make_line("2026-11-22", src, "Text#Page 3", "claim A, corrected again", corrects="bbbbb2", lid="eeeee5")
        f1 = cite.make_line("2026-11-23", src, "Text#Page 1", "concurrent fix 1", corrects="ggggg7", lid="fffff6")
        g = cite.make_line("2026-11-20", src, "Text#Page 1", "claim G", lid="ggggg7")
        f2 = cite.make_line("2026-11-23", src, "Text#Page 2", "concurrent fix 2", corrects="ggggg7", lid="hhhhh8")
        return [a, b, c, d, e, f1, g, f2]

    def test_display_rules(self):
        merged, conflicts = cite.merge(self.lines())
        st = {lid: s for lid, s, _ in cite.view(merged)}
        OUT["view"] = st
        self.assertEqual(conflicts, [])
        self.assertNotIn("ccccc3", st)                      # redacted: bytes dropped by the merge
        self.assertEqual(st["ddddd4"], "redaction")
        self.assertEqual(st["aaaaa1"], "superseded-by:bbbbb2")
        self.assertEqual(st["bbbbb2"], "superseded-by:eeeee5")
        self.assertEqual(st["eeeee5"], "shown")
        self.assertEqual(st["ggggg7"], "correction-conflict")
        live = {c["id"] for c in cite.live_citations(merged)}
        self.assertEqual(live, {"eeeee5", "fffff6", "hhhhh8", "ggggg7"})

    def test_union_merge_is_order_independent(self):
        rng = random.Random(7)
        L = self.lines()
        want, _ = cite.merge(L)
        trials = 0
        for _ in range(3000):
            reps = [[ln for ln in L if rng.random() < 0.6] for _ in range(3)]
            for ln in L:  # every line reaches at least one replica
                if not any(ln in r for r in reps):
                    rng.choice(reps).append(ln)
            order = rng.sample(range(3), 3)
            step, _ = cite.merge(reps[order[0]], reps[order[1]])
            got, _ = cite.merge(step, reps[order[2]])
            again, _ = cite.merge(got, got, *reps)
            self.assertEqual(got, want)
            self.assertEqual(again, want)
            trials += 1
        # a redaction that arrives BEFORE its target still removes it
        early, _ = cite.merge([L[3]])
        late, _ = cite.merge(early, [L[2]])
        self.assertNotIn(L[2], late)
        OUT["merge-trials"] = trials

    def test_redaction_of_redaction_refused(self):
        L = self.lines()
        rr = cite.make_redaction("2026-11-24", "ddddd4", "undo", lid="iiiii9")
        merged, _ = cite.merge(L, [rr])
        self.assertIn(L[3], merged)
        self.assertNotIn(L[2], merged)


class Verification(unittest.TestCase):
    H = {"type": "note", "id": "pk_rep", "title": "Rents in Mill Town rose after the closure"}

    def body(self, v):
        return "Rents rose about 12% after the factory closed.\n\n## Evidence\n" + "\n".join(report(v, None)) + "\n"

    def test_attestation_and_evidence_qualifier(self):
        v = vault0()
        body = self.body(v)
        body = verify.add_line(body, "Reviews", verify.attest("2026-11-25", "human:tamas", "reviewed", self.H, body, v, lid="r00001"))
        res = {"reviewed": verify.status(self.H, body, v)}
        b2 = verify.add_line(body, "Evidence", cite.make_line("2026-11-26", v.by_id["pk_src"], "Text#Page 1", "method", lid="e00009"))
        res["evidence line added"] = verify.status(self.H, b2, v)
        v.by_id["pk_src"].header["title"] = "Mill Town survey (final)"
        res["target title edited"] = verify.status(self.H, body, v)
        v.by_id["pk_src"].body = source_body(p2="Most tenants on short leases.", p3="Rents rose 12% since the factory closed.\n" + P3)
        res["cited source re-extracted, words moved"] = verify.status(self.H, body, v)
        res["own title edited"] = verify.status(dict(self.H, title="Rents in Mill Town fell"), body, v)
        res["hard break added in own text"] = verify.status(self.H, body.replace("12% after", "12%  \nafter"), v)
        res["machine check only"] = verify.status(self.H, verify.add_line(self.body(vault0()), "Reviews",
                                                  verify.attest("2026-11-25", "agent:claude-fable-5.2", "checked", self.H, self.body(vault0()))))
        OUT["verification"] = res
        self.assertEqual(res["reviewed"], ("human-reviewed", []))
        self.assertEqual(res["evidence line added"], ("human-reviewed", ["evidence-changed-since-review"]))
        self.assertEqual(res["target title edited"], ("human-reviewed", []))
        self.assertEqual(res["cited source re-extracted, words moved"], ("human-reviewed", ["evidence-changed-since-review"]))
        self.assertEqual(res["own title edited"][0], "reviewed-earlier-version")
        self.assertEqual(res["hard break added in own text"][0], "reviewed-earlier-version")
        self.assertEqual(res["machine check only"][0], "machine-checked")

    def test_projection_excludes_itself_and_fenced_lookalikes(self):
        body = "Claim.\n\n```md\n## Reviews\nnot a section\n```\n\n## Evidence\n- x\n## Log\n- y\n## Reviews\n- z\n### sub\nw\n## Tail\nt\n"
        pb = verify.projected_body(body)
        self.assertIn("not a section", pb)
        self.assertNotIn("- z", pb)
        self.assertNotIn("\nw", pb)
        self.assertIn("## Tail", pb)

    def test_contract_edit_can_not_hide_an_edit(self):
        """A contract-dependent projection lets a contract edit hide content edits; vp1 does not."""
        body = "## Claim\nRents rose 12%.\n## Evidence\n- e\n"
        edited = body.replace("12%", "2%")

        def contract_projection(b, append_only):
            d = owntext.Doc(b)
            keep = []
            drop = set()
            for k, (i, lvl, t) in enumerate(d.headings):
                if owntext.heading_key(t) in append_only:
                    drop.update(range(*d.subtree_span(k)))
            return "\n".join(ln for n, ln in enumerate(d.lines) if n not in drop)
        hid = contract_projection(body, {"evidence", "claim"}) == contract_projection(edited, {"evidence", "claim"})
        vp = verify.vp1(self.H, body) != verify.vp1(self.H, edited)
        OUT["contract-edit"] = {"contract-dependent projection hides edit": hid, "vp1 sees edit": vp}
        self.assertTrue(hid)
        self.assertTrue(vp)

    def test_hard_break_decision(self):
        a = "## H\nroses are red\nviolets are blue\n"
        b = a.replace("red\n", "red  \n")
        same_sel = owntext.sel(owntext.own_text(a, "H")) == owntext.sel(owntext.own_text(b, "H"))
        diff_vp = verify.vp1(self.H, a) != verify.vp1(self.H, b)
        OUT["hard-break"] = {"selector unchanged": same_sel, "vp1 changed": diff_vp}
        self.assertTrue(same_sel and diff_vp)


if __name__ == "__main__":
    res = unittest.main(exit=False, verbosity=1).result
    for k, v in OUT.items():
        if k == "drift":
            print("drift cases:")
            for row in v:
                print("   %-58s %-15s %-9s %-34s | 0.6: %s" % (row[0], row[2], row[4], ",".join(row[3]), row[5]))
        else:
            print(k, v)
    sys.exit(0 if res.wasSuccessful() else 1)
