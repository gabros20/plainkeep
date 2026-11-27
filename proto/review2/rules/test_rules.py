import itertools
import json
import shutil
import sys
import unicodedata
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cite
import grants
import migrate as mg
import names

SCRATCH = Path("/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/review2-rules")
VEC = json.loads((Path(__file__).parent / "names_vectors.json").read_text(encoding="utf-8"))


# ============================== D8 ==============================
class D8Names(unittest.TestCase):
    def test_valid_slugs(self):
        for s in VEC["slug_valid"]:
            self.assertEqual(names.validate_slug(s), [], s)

    def test_invalid_slugs(self):
        for s, code in VEC["slug_invalid"].items():
            self.assertIn(code, names.validate_slug(s), repr(s))

    def test_suffix_allowed_only_when_declared(self):
        self.assertEqual(names.validate_slug("sketch.excalidraw", suffixes=("excalidraw",)), [])
        self.assertTrue(names.validate_slug("sketch.excalidraw"))
        self.assertIn("windows-device-name", names.validate_slug("con.excalidraw", suffixes=("excalidraw",)))

    def test_collisions(self):
        for v in VEC["collisions"]:
            self.assertEqual(names.ukey(v["a"]) == names.ukey(v["b"]), v["collide"], v)

    def test_pinned_version_recorded_and_independent(self):
        t = names.pinned()
        self.assertEqual(t["unidata_version"], unicodedata.unidata_version)
        self.assertGreater(len(t["fold"]), 1000)
        saved = dict(t["fold"])
        t["fold"]["ß"] = "B"
        try:
            self.assertNotEqual(names.ukey("ß"), "ss")  # key comes from the shipped table, not the runtime
        finally:
            t["fold"].clear()
            t["fold"].update(saved)
        self.assertEqual(names.ukey("ß"), "ss")
        for ch in "ÄäßıİΣςŐő":
            self.assertEqual(names.fold_pinned(ch), unicodedata.normalize("NFC", unicodedata.normalize("NFD", ch.casefold())))

    def recs(self):
        return [names.Rec("docs/api/index.md", "doc"), names.Rec("docs/infra/index.md", "doc"),
                names.Rec("docs/api/auth.md", "doc"), names.Rec("notes/apples.md", "note", ["old-apples"]),
                names.Rec("notes/index.md", "note"), names.Rec("Home.md", "hub")]

    def test_qualified_resolution(self):
        R, Q = self.recs(), ("doc",)
        a = names.resolve("[[docs/api/index]]", R, Q)
        self.assertEqual((a["status"], a["candidates"]), ("resolved", ["docs/api/index.md"]))
        self.assertEqual(names.resolve("[[docs/infra/index]]", R, Q)["candidates"], ["docs/infra/index.md"])
        self.assertEqual(names.resolve("[[api/index]]", R, Q)["candidates"], ["docs/api/index.md"])
        amb = names.resolve("[[index]]", R, Q)
        self.assertEqual(amb["status"], "ambiguous")
        self.assertEqual(amb["candidates"], ["docs/api/index.md", "docs/infra/index.md", "notes/index.md"])
        self.assertEqual(names.resolve("[[Index#Heading|label]]", R, Q)["status"], "ambiguous")
        u = names.resolve("[[auth]]", R, Q)
        self.assertEqual(u["status"], "resolved")
        self.assertIn("unqualified-link-to-qualified-type", u["warnings"])
        self.assertEqual(names.resolve("[[nothing]]", R, Q)["status"], "missing")
        self.assertEqual(names.resolve("[[old-apples]]", R, Q)["status"], "alias")

    def test_uniqueness_rules(self):
        Q = ("doc",)
        self.assertEqual(names.check_uniqueness(self.recs(), Q), [])
        self.assertTrue(names.check_uniqueness(self.recs() + [names.Rec("notes2/Apples.md", "note")], Q))
        self.assertTrue(names.check_uniqueness(self.recs() + [names.Rec("x/Old-Apples.md", "note")], Q))  # alias reserves
        self.assertTrue(names.check_uniqueness(self.recs() + [names.Rec("docs/api/INDEX.md", "doc")], Q))

    def test_alias_release(self):
        R, Q = self.recs(), ("doc",)
        apples = R[3]
        r = names.release_alias(apples, "old-apples", [("a.md", "[[old-apples]]"), ("b.md", "[[apples]]")], R, Q)
        self.assertFalse(r["released"])
        self.assertEqual(r["used_by"], ["a.md"])
        self.assertEqual(apples.aliases, ("old-apples",))
        r = names.release_alias(apples, "old-apples", [("b.md", "[[apples]]")], R, Q)
        self.assertTrue(r["released"])
        self.assertEqual(apples.aliases, ())
        self.assertEqual(names.resolve("[[old-apples]]", R, Q)["status"], "missing")
        self.assertEqual(names.check_uniqueness(R + [names.Rec("n/old-apples.md", "note")], Q), [])


# ============================== D9 ==============================
NOTE = "# Report\nintro\n\n## Results\nAccuracy was 91%.  \r\nSecond line.\n\n```\n## Not a heading\n```\n### Detail\nsub text\n\n## Other\nelsewhere\n"


class D9Cite(unittest.TestCase):
    def test_section_extraction_fence_aware(self):
        t, n = cite.section_text(NOTE, "Results")
        self.assertEqual(n, 1)
        self.assertIn("## Not a heading", t)
        self.assertIn("sub text", t)
        self.assertNotIn("elsewhere", t)
        t2, _ = cite.section_text(NOTE, "detail")
        self.assertEqual(cite.normalise(t2), "sub text")
        self.assertIsNone(cite.section_text(NOTE, "Not a heading")[0])
        self.assertEqual(cite.section_text(NOTE + "\n## Results\nx\n", "Results")[1], 2)

    def test_normalisation(self):
        base = "Line one\nLine two"
        for v in ["Line one  \nLine two\t", "Line one\r\nLine two\r\n", "\n\nLine one\nLine two\n\n\n", "Line one\rLine two"]:
            self.assertEqual(cite.pin_of(v), cite.pin_of(base), repr(v))
        self.assertEqual(cite.pin_of("é"), cite.pin_of("é"))
        self.assertNotEqual(cite.pin_of("Line one\n\nLine two"), cite.pin_of(base))
        self.assertNotEqual(cite.pin_of("  Line one\nLine two"), cite.pin_of(base))
        self.assertNotEqual(cite.pin_of("Line one\nLine 2"), cite.pin_of(base))
        self.assertEqual(len(cite.pin_of(base)), 16)
        crlf = NOTE.replace("\r", "").replace("\n", "\r\n")
        self.assertEqual(cite.pin_of(cite.section_text(NOTE, "Results")[0]), cite.pin_of(cite.section_text(crlf, "Results")[0]))

    def test_evidence_grammar(self):
        pin = cite.pin_of(cite.section_text(NOTE, "Results")[0])
        L = f'- 2026-11-20 · [[report#Results]] · what it shows · "Accuracy was 91%." · pin:{pin} ^a1b2c3'
        e = cite.parse_evidence(L)
        self.assertEqual((e["date"], e["slug"], e["frag"], e["text"], e["quote"], e["pin"], e["id"]),
                         ("2026-11-20", "report", "Results", "what it shows", "Accuracy was 91%.", pin, "a1b2c3"))
        e = cite.parse_evidence("- 2026-11-20 · [[report#Results]] · what it shows")
        self.assertEqual((e["pin"], e["quote"], e["id"]), (None, None, None))
        e = cite.parse_evidence(f"- 2026-11-20 · [[report#^blk]] · a · b with dot · pin:{pin}")
        self.assertEqual((e["frag"], e["text"]), ("^blk", "a · b with dot"))
        for bad in ["2026-11-20 · [[r#H]] · t", "- 2026-1-20 · [[r#H]] · t", "- 2026-11-20 · r#H · t", "- 2026-11-20 · [[r#H]]"]:
            self.assertIsNone(cite.parse_evidence(bad), bad)
        made = cite.make_evidence("2026-11-20", "report", "Results", "x", NOTE, quote="Accuracy was 91%.", eid="zz9999")
        self.assertTrue(made.endswith(f"pin:{pin} ^zz9999"))
        with self.assertRaises(ValueError):
            cite.make_evidence("2026-11-20", "report", "Results", "x", NOTE, quote="not there")

    def note_with(self, line):
        return f"Current text.\n\n## Evidence\n{line}\n\n## Related\nnone\n"

    def codes(self, note, body):
        return [c for c, _ in cite.check_evidence(note, lambda s: body)]

    def test_drift(self):
        line = cite.make_evidence("2026-11-20", "report", "Results", "shows", NOTE, quote="Second line.", eid="a1b2c3")
        note = self.note_with(line)
        self.assertEqual(self.codes(note, NOTE), [])
        self.assertEqual(self.codes(note, NOTE.replace("\r", "").replace("Accuracy was 91%.  ", "Accuracy was 91%.")), [])
        self.assertEqual(self.codes(note, NOTE.replace("91%", "42%")), ["citation-drift:quote-still-present"])
        self.assertEqual(self.codes(note, NOTE.replace("Second line.", "Rewritten.")), ["citation-drift:quote-gone"])
        self.assertEqual(self.codes(note, NOTE.replace("sub text", "sub text\nmore")), ["citation-drift:quote-still-present"])
        self.assertEqual(self.codes(note, NOTE.replace("## Results", "## Findings")), ["broken-heading"])
        self.assertEqual([c for c, _ in cite.check_evidence(note, lambda s: None)], ["broken-link"])
        self.assertEqual(self.codes(self.note_with("- 2026-11-20 · [[report#Results]] · shows"), NOTE), ["unpinned"])
        self.assertEqual(self.codes(note, NOTE.replace("elsewhere", "changed")), [])

    def test_block_citation(self):
        body = "para one\nline two ^blk123\n\nother\n"
        line = cite.make_evidence("2026-11-20", "r", "^blk123", "x", body, eid="q1w2e3")
        self.assertEqual(self.codes(self.note_with(line), body), [])
        self.assertEqual(len(self.codes(self.note_with(line), body.replace("para one", "para ONE"))), 1)

    def test_verified_rev(self):
        body = "Current.\n\n## Evidence\n- 2026-01-01 · [[r#A]] · x\n\n## Related\nsee\n"
        rev = cite.revision(body, ["Evidence"])
        fm = {"verified_by": ["human:tamas"], "verified_rev": rev}
        self.assertEqual(cite.verification_status(fm, rev), "human-reviewed")
        appended = body.replace("\n\n## Related", "\n- 2026-02-02 · [[r#B]] · y\n\n## Related")
        self.assertEqual(cite.verification_status(fm, cite.revision(appended, ["Evidence"])), "human-reviewed")
        self.assertNotEqual(cite.revision(appended), cite.revision(body))  # a whole-body revision would go stale on every append
        edited = body.replace("Current.", "Current, changed.")
        self.assertEqual(cite.verification_status(fm, cite.revision(edited, ["Evidence"])), "verified-earlier-revision")
        self.assertEqual(cite.verification_status({"verified_by": ["agent:x"]}, rev), "machine-checked")
        self.assertEqual(cite.verification_status({}, rev), "unverified")
        self.assertEqual(cite.verification_status({"verified_by": ["human:t"]}, rev), "human-reviewed-unbound")

    def test_line_identities_and_merge(self):
        a = "- 10:30 edit | [[x]] | detail ^aaaaaa"
        b = "- 10:30 edit | [[x]] | detail ^bbbbbb"
        base = ["- 09:00 create | [[x]] | d ^000001"]
        merged, conf = cite.merge_lines(base + [a], base + [b])
        self.assertEqual(merged, base + [a, b])
        self.assertEqual(conf, [])
        m2, _ = cite.merge_lines(base + [a], base + [a])
        self.assertEqual(len(m2), 2)
        raw = "- 10:30 edit | [[x]] | detail"
        self.assertEqual(len(cite.naive_set_merge([raw], [raw])), 1)  # the bug the ids fix
        L = ["- 2026-01-02 b ^000002", "- 2026-01-01 z ^000009", "- 2026-01-02 a ^000001", "- 2026-01-01T08:00 q ^000005"]
        self.assertEqual([x.split()[-1] for x in sorted(L, key=cite.order_key)], ["^000009", "^000005", "^000001", "^000002"])
        m3, c3 = cite.merge_lines(["- 10:00 x ^abcdef"], ["- 10:00 y ^abcdef"])
        self.assertEqual((len(m3), len(c3)), (2, 1))
        ids = {cite.new_id() for _ in range(5000)}
        self.assertEqual(len(ids), 5000)

    def test_section_placement(self):
        lines = ["- 2026-01-01 a ^000001", "- 2026-01-02 b ^000002"]
        win = "Body\n\n## Evidence\n- old ^000000\n\n## Related\nx\n"
        self.assertEqual(cite.place_section(win, "Evidence", lines), "Body\n\n## Evidence\n" + "\n".join(lines) + "\n\n## Related\nx\n")
        miss = cite.place_section("Body\n\n## Related\nx\n", "Evidence", lines)
        self.assertTrue(miss.endswith("## Evidence\n" + "\n".join(lines) + "\n"))
        fenced = "Body\n```\n## Evidence\n```\n"
        self.assertEqual(cite.place_section(fenced, "Evidence", lines).count("## Evidence"), 2)


# ============================== D7 ==============================
SHA1, SHA2 = "a" * 64, "b" * 64


class D7Grants(unittest.TestCase):
    def test_combine_requests(self):
        R = lambda d, v, c="net": {"device": d, "module": "m", "cap": c, "verdict": v}
        self.assertEqual(grants.combine_requests([R("A", "request"), R("B", "request")]), {("m", "net"): "requested"})
        self.assertEqual(grants.combine_requests([R("A", "request"), R("B", "deny")]), {("m", "net"): "denied"})
        self.assertEqual(grants.combine_requests([R("B", "deny"), R("A", "request")]), {("m", "net"): "denied"})
        self.assertEqual(grants.combine_requests([R("A", "deny"), R("B", "request", "fs")]), {("m", "net"): "denied", ("m", "fs"): "requested"})

    def test_truth_table(self):
        n = 0
        for req, appr, shaok, provok, capok, rev in itertools.product(
                ["none", "requested", "denied"], ["none", "synced", "local", "policy"], [True, False], [True, False], [True, False],
                ["none", "unseen", "seen", "other-module", "other-provider"]):
            requests = []
            if req != "none":
                requests.append({"device": "A", "module": "m", "cap": "net", "verdict": "request"})
            if req == "denied":
                requests.append({"device": "B", "module": "m", "cap": "net", "verdict": "deny"})
            approvals = []
            if appr != "none":
                approvals.append({"module": "m", "sha": SHA1 if shaok else SHA2, "cap": "net" if capok else "fs",
                                  "provider": "openai" if provok else "anthropic",
                                  "origin": {"synced": "synced", "local": "local", "policy": "policy-verified"}[appr],
                                  "seen_revocations": {"r1"} if rev == "seen" else set()})
            revs = []
            if rev in ("unseen", "seen"):
                revs.append({"id": "r1", "module": "m", "cap": "net", "provider": None, "sha": None})
            if rev == "other-module":
                revs.append({"id": "r2", "module": "zzz", "cap": "net", "provider": None, "sha": None})
            if rev == "other-provider":
                revs.append({"id": "r3", "module": "m", "cap": "net", "provider": "other", "sha": None})
            got = grants.effective("m", SHA1, "net", "openai", requests=requests, approvals=approvals, revocations=revs)
            want = req == "requested" and appr in ("local", "policy") and shaok and provok and capok and rev != "unseen"
            self.assertEqual(got, want, (req, appr, shaok, provok, capok, rev))
            n += 1
        self.assertEqual(n, 3 * 4 * 2 * 2 * 2 * 5)

    def test_named_scenarios(self):
        req = [{"device": "A", "module": "m", "cap": "net", "verdict": "request"}]
        ap = lambda **k: [dict({"module": "m", "sha": SHA1, "cap": "net", "provider": "openai", "origin": "local", "seen_revocations": set()}, **k)]
        eff = lambda sha, prov, a, rv=(), rq=req: grants.effective("m", sha, "net", prov, requests=rq, approvals=a, revocations=list(rv))
        self.assertFalse(eff(SHA1, "openai", []))
        self.assertTrue(eff(SHA1, "openai", ap()))
        self.assertFalse(eff(SHA2, "openai", ap()))
        self.assertFalse(eff(SHA1, "anthropic", ap()))
        rv = {"id": "r9", "module": "m", "cap": "net", "provider": None, "sha": None}
        self.assertFalse(eff(SHA1, "openai", ap(), [rv]))
        self.assertTrue(eff(SHA1, "openai", ap(seen_revocations={"r9"}), [rv]))
        self.assertFalse(eff(SHA1, "openai", ap(), rq=req + [{"device": "B", "module": "m", "cap": "net", "verdict": "deny"}]))
        self.assertFalse(eff(SHA1, "openai", ap(origin="synced")))

    def test_sensitivity_propagation(self):
        def N(priv=False, src=None, derived=None):
            return {"private": priv, "derived": bool(src) if derived is None else derived, "derived_from": src or []}
        g = {
            "rec-private": N(True), "rec-public": N(),
            "extract": N(src=["rec-private"]), "summary": N(src=["extract"]), "embedding": N(src=["summary"]),
            "snippet": N(src=["extract"]), "export": N(src=["rec-private", "rec-public"]), "segment": N(src=["rec-private"]),
            "pub-summary": N(src=["rec-public"]), "pub-embedding": N(src=["pub-summary"]),
            "mix": N(src=["pub-summary", "snippet"]),
            "orphan-derived": N(derived=True), "dangling": N(src=["missing-node"]),
            "cycle-a": N(src=["cycle-b"]), "cycle-b": N(src=["cycle-a", "rec-private"]),
        }
        p = grants.effective_private(g)
        for k in ["rec-private", "extract", "summary", "embedding", "snippet", "export", "segment", "mix", "orphan-derived", "dangling", "cycle-a", "cycle-b"]:
            self.assertTrue(p[k], k)
        for k in ["rec-public", "pub-summary", "pub-embedding"]:
            self.assertFalse(p[k], k)
        self.assertTrue(grants.may_send_external("pub-embedding", g))
        self.assertFalse(grants.may_send_external("embedding", g))


# ============================== D12 ==============================
def fresh(name):
    root = SCRATCH / name
    mg.build_fixture(root)
    return root


class D12Migrate(unittest.TestCase):
    ctx = mg.Rename()

    def test_fixture_is_clean_before(self):
        root = fresh("fx0")
        v = mg.verify(root)
        self.assertEqual(v["unresolved"], [])
        self.assertEqual(v["unmanaged_unresolved"], [])
        self.assertEqual(mg.check_records(root), [])

    def test_scan_finds_every_reference(self):
        root = fresh("fx1")
        s = mg.scan(root, self.ctx)
        aff = [r for r in s["refs"] if r["affected"]]
        for f, sub in mg.EXPECTED:
            self.assertTrue(any(r["file"] == f and sub in r["before"] for r in aff), (f, sub))
        kinds = {r["kind"] for r in aff}
        for k in ["type-field", "header-link-path", "wikilink-path", "wikilink-bare-slug", "mdlink", "contract-type-ref", "contract-name",
                  "contract-collection", "base-filter-type", "base-filter-folder", "canvas-file", "canvas-text-wikilink-path"]:
            self.assertIn(k, kinds)
        gpt = [r for r in aff if r["file"] == "notes/gpt-note.md"]
        self.assertEqual(len(gpt), 6)  # header + 2 path wikilinks + embed + 2 md links; fence and code span excluded
        self.assertFalse([r for r in aff if r["file"] == "views/ai.base" and "table" in r["before"]])
        self.assertFalse([r for r in aff if "city" in r["before"]])
        self.assertTrue(any(r["file"] == "notes/gpt-note.md" and not r["affected"] and r["before"] == "[[ai-models]]" for r in s["refs"]))
        self.assertEqual(sorted(s["moves"]), sorted([("Home.md", "Home.md")][:0] + [
            ("maps/ai-models.md", "hubs/ai-models.md"), ("maps/ai-space.md", "hubs/ai-space.md"),
            ("maps/maps.md", "hubs/hubs.md"), ("types/map.md", "types/hub.md")]))
        # unmanaged files: refs reported separately, not changed by default
        um = [r for r in aff if r["scope"] == "unmanaged"]
        self.assertEqual(sorted((r["file"], r["kind"]) for r in um),
                         [("README.md", "mdlink"), ("README.md", "wikilink-path"), ("docs/guide.md", "mdlink"), ("docs/guide.md", "wikilink-path")])
        self.assertFalse([r for r in aff if r["file"] == "docs/guide.md" and r["kind"] == "type-field"])

    def test_naive_move_breaks_links_scan_prevents_it(self):
        root = fresh("fx2")
        shutil.move(str(root / "maps"), str(root / "hubs"))
        shutil.move(str(root / "types/map.md"), str(root / "types/hub.md"))
        v = mg.verify(root)
        kinds = {k for _, k, _, _ in v["unresolved"]}
        self.assertTrue({"wikilink", "mdlink", "collection", "canvas-file", "base-filter-folder"} <= kinds, kinds)
        self.assertGreaterEqual(len(v["unresolved"]), 10)

    def test_plan_apply_verify_rollback(self):
        root = fresh("fx3")
        before = mg.tree_digest(root)
        plan = mg.make_plan(root, self.ctx)
        self.assertEqual(mg.tree_digest(root), before)  # planning writes nothing
        self.assertEqual(plan["old_format"], "0.5-draft")
        mg.apply(root, plan)
        v = mg.verify(root)
        self.assertEqual(v["unresolved"], [], v)
        self.assertGreater(v["checked"], 30)
        self.assertEqual(mg.header_get((root / "plainkeep/vault.md").read_text(), "format"), '"0.5"')
        files = {p for p in mg.all_files(root)}
        self.assertIn("hubs/ai-models.md", files)
        self.assertIn("types/hub.md", files)
        self.assertNotIn("maps/ai-models.md", files)
        self.assertFalse((root / "maps").exists())
        g = (root / "notes/gpt-note.md").read_text()
        self.assertIn('topic: "[[hubs/ai-models]]"', g)
        self.assertIn("[x](../hubs/ai-models.md#Heading)", g)
        self.assertIn("[[types/hub]]", g)
        self.assertIn("`[[maps/ai-models]]`", g)                         # code span untouched
        self.assertIn("[[maps/ai-models]] and [z](../maps/ai-models.md) in a fence", g)  # fence untouched
        self.assertIn("A map of the city", g)
        self.assertIn('type == "hub"', (root / "views/ai.base").read_text())
        self.assertIn("type: table", (root / "views/ai.base").read_text())
        self.assertIn('inFolder("hubs")', (root / "hubs/ai-space.md").read_text())
        # unmanaged untouched by default and now dangling: reported, not silently broken
        self.assertEqual((root / "README.md").read_text(), mg.FILES["README.md"])
        self.assertEqual((root / "docs/guide.md").read_text(), mg.FILES["docs/guide.md"])
        self.assertEqual(len(v["unmanaged_unresolved"]), 4)
        # roll back: byte-identical
        mg.rollback(root, plan)
        after = mg.tree_digest(root)
        self.assertEqual(after["files"], before["files"])
        self.assertEqual(after["dirs"], before["dirs"])
        self.assertEqual(mg.verify(root)["unresolved"], [])

    def test_opt_in_unmanaged_rewrite(self):
        root = fresh("fx4")
        plan = mg.make_plan(root, self.ctx, rewrite_unmanaged=True)
        mg.apply(root, plan)
        v = mg.verify(root)
        self.assertEqual((v["unresolved"], v["unmanaged_unresolved"]), ([], []))
        self.assertIn("type: map", (root / "docs/guide.md").read_text())  # still not treated as a record

    def test_fence_and_resume(self):
        root = fresh("fx5")
        before = mg.tree_digest(root)
        plan = mg.make_plan(root, self.ctx)
        self.assertTrue(mg.can_write(root, {"0.5-draft"}))
        with self.assertRaises(mg.Interrupted):
            mg.apply(root, plan, stop_after=3)
        self.assertFalse(mg.can_write(root, {"0.5-draft"}))  # a stale writer is already fenced out mid-migration
        self.assertFalse(mg.can_write(root, {"0.5"}))
        self.assertEqual(mg.verify(root)["unresolved"] != [], True)  # half-migrated vault is not consistent
        mg.apply(root, plan)  # resume
        self.assertEqual(mg.verify(root)["unresolved"], [])
        self.assertTrue(mg.can_write(root, {"0.5"}))
        self.assertFalse(mg.can_write(root, {"0.5-draft"}))  # old engine stays read-only afterwards
        mg.rollback(root, plan)
        after = mg.tree_digest(root)
        self.assertEqual((after["files"], after["dirs"]), (before["files"], before["dirs"]))

    def test_rollback_from_partial(self):
        root = fresh("fx6")
        before = mg.tree_digest(root)
        plan = mg.make_plan(root, self.ctx)
        with self.assertRaises(mg.Interrupted):
            mg.apply(root, plan, stop_after=5)
        mg.rollback(root, plan)
        after = mg.tree_digest(root)
        self.assertEqual((after["files"], after["dirs"]), (before["files"], before["dirs"]))

    def test_changed_file_aborts(self):
        root = fresh("fx7")
        plan = mg.make_plan(root, self.ctx)
        (root / "Home.md").write_text("edited meanwhile\n")
        with self.assertRaises(RuntimeError):
            mg.apply(root, plan)

    def test_unmanaged_scope(self):
        root = fresh("fx8")
        self.assertEqual(mg.unmanaged_globs(root), ["README.md", "docs/**"])
        g = mg.unmanaged_globs(root)
        self.assertEqual(mg.classify("README.md", g), "unmanaged")
        self.assertEqual(mg.classify("docs/a/b/c.md", g), "unmanaged")
        self.assertEqual(mg.classify("docs/guide.md", g), "unmanaged")
        self.assertEqual(mg.classify("sub/README.md", g), "record")  # anchored at the vault root
        self.assertEqual(mg.classify("notes/gpt-note.md", g), "record")
        self.assertEqual(mg.classify("mydocs/x.md", g), "record")
        self.assertEqual(mg.classify("x/README.md", ["**/README.md"]), "unmanaged")
        # README without a header is fine inside the scope, an error outside it
        self.assertEqual(mg.check_records(root), [])
        (root / "stray.md").write_text("no header\n")
        self.assertEqual(mg.check_records(root), [("not-a-record", "stray.md")])
        # unmanaged files are not records: not in the type check, not in names
        recs, types = mg._records(root, g)
        self.assertEqual({r.type for r in recs if r.path.startswith("docs/")}, {"unmanaged"})
        self.assertEqual(mg.validate_unmanaged(["README.md", "types/**", "plainkeep/x.md", "**"]),
                         [("unmanaged-overlaps-reserved", "types/**"), ("unmanaged-overlaps-reserved", "plainkeep/x.md"), ("unmanaged-overlaps-reserved", "**")])


if __name__ == "__main__":
    unittest.main(verbosity=1)
