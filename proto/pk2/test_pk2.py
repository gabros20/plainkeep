"""Behavioural tests for pk2. Each test states the design claim it checks.  python3 -m unittest test_pk2"""
import contextlib, io, json, os, shutil, tempfile, unittest
from pathlib import Path

import pk2

D0 = "2026-06-01"


class Base(unittest.TestCase):
    def setUp(self):
        os.environ["PK_TODAY"] = D0
        os.environ.pop("PK_NOW", None)
        self.dir = Path(tempfile.mkdtemp())
        pk2.init(self.dir)
        self.write("reports/stt-survey.md", {"type": "report", "kind": "research", "title": "Hungarian STT survey",
                   "status": "active", "checked": D0, "description": "Which STT models handle Hungarian."},
                   "# Hungarian STT survey\n\n## Whisper\n\nWhisper large v3 handles Hungarian at 9 percent word error rate.\n\n"
                   "## Parakeet\n\nParakeet has no Hungarian support yet.\n")

    def tearDown(self):
        shutil.rmtree(self.dir)
        os.environ.pop("PK_TODAY", None)
        os.environ.pop("PK_NOW", None)

    def write(self, rel, fm, body):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(pk2.dump_fm(fm) + "\n" + body, encoding="utf-8")

    def v(self):
        return pk2.Vault(self.dir)

    def apply(self, *ops):
        return pk2.apply_plan(self.v(), {"ops": list(ops)})

    def refused(self, *ops):
        with self.assertRaises(pk2.PlanError) as cm:
            self.apply(*ops)
        return str(cm.exception)

    def note(self, title, **kw):
        o = {"op": "create", "type": "note", "kind": "fact", "title": title, "body": kw.pop("body", "Short claim."),
             "evidence": [{"cite": "[[stt-survey#Whisper]]", "text": "measured WER"}], "considered": kw.pop("considered", [])}
        o.update(kw)
        return o


class Paths(Base):
    def test_path_is_a_lookup_on_type(self):
        """The folder follows from the type; the verb computes it."""
        self.apply(self.note("Whisper handles Hungarian well enough for triage"),
                   {"op": "create", "type": "task", "title": "Benchmark Parakeet", "props": {"status": "inbox"}},
                   {"op": "create", "type": "skill", "title": "Web research"})
        v = self.v()
        self.assertEqual(v.get("whisper-handles-hungarian-well-enough-for-triage").rel, "notes/whisper-handles-hungarian-well-enough-for-triage.md")
        self.assertEqual(v.get("benchmark-parakeet").rel, "tasks/2026/benchmark-parakeet.md")
        self.assertEqual(v.get("web-research").rel, "skills/web-research/SKILL.md")

    def test_fresh_vault_lints_clean(self):
        E, W = pk2.lint(self.v())
        self.assertEqual(E, [])


class LookupBeforeWrite(Base):
    def test_note_must_cite_evidence(self):
        o = self.note("Parakeet cannot transcribe Hungarian")
        o["evidence"] = []
        self.assertIn("at least one evidence", self.refused(o))

    def test_cite_must_name_a_section(self):
        o = self.note("Parakeet cannot transcribe Hungarian")
        o["evidence"] = [{"cite": "[[stt-survey]]", "text": "x"}]
        self.assertIn("must cite a section", self.refused(o))

    def test_cite_must_resolve_to_existing_heading(self):
        o = self.note("Parakeet cannot transcribe Hungarian")
        o["evidence"] = [{"cite": "[[stt-survey#Benchmarks]]", "text": "x"}]
        self.assertIn("missing heading", self.refused(o))

    def test_near_duplicate_title_is_refused(self):
        self.apply(self.note("Whisper handles Hungarian well"))
        msg = self.refused(self.note("Whisper handles Hungarian very well", considered=["whisper-handles-hungarian-well"]))
        self.assertIn("too close to existing note", msg)

    def test_restated_short_title_is_a_duplicate_even_when_considered(self):
        """Found on real data: listing the existing note as considered must not let a restatement in."""
        self.apply(self.note("Memory bandwidth sets local token speed, memory size only sets what fits"))
        msg = self.refused(self.note("Memory bandwidth decides local token speed",
                                     considered=["memory-bandwidth-sets-local-token-speed-memory-size-only-sets-what-fits"]))
        self.assertIn("too close", msg)
        self.apply(self.note("Clustering machines adds capacity, not speed",
                             considered=["memory-bandwidth-sets-local-token-speed-memory-size-only-sets-what-fits"]))

    def test_related_existing_note_must_be_considered(self):
        """The agent must show it looked up what exists before creating."""
        self.apply(self.note("Whisper large v3 is the best Hungarian STT model",
                             body="Whisper large v3 transcribes Hungarian speech with low word error rate."))
        o = self.note("Hungarian speech transcription quality depends on the model",
                      body="Whisper large v3 Hungarian word error rate beats other Hungarian STT models.")
        self.assertIn("not considered", self.refused(o))
        o["considered"] = ["whisper-large-v3-is-the-best-hungarian-stt-model"]
        self.apply(o)

    def test_note_over_word_limit_is_refused(self):
        self.assertIn("limit is 400", self.refused(self.note("A long idea", body="word " * 450)))

    def test_plan_is_all_or_nothing(self):
        before = sorted(p.relative_to(self.dir).as_posix() for p in self.dir.rglob("*.md"))
        self.refused(self.note("Parakeet cannot transcribe Hungarian"), {"op": "extend", "target": "nope", "evidence": []})
        after = sorted(p.relative_to(self.dir).as_posix() for p in self.dir.rglob("*.md"))
        self.assertEqual(before, after)

    def test_unknown_op_and_property_are_refused(self):
        self.assertIn("unknown op", self.refused({"op": "delete", "target": "stt-survey"}))
        self.assertIn("not defined", self.refused(self.note("Parakeet lacks Hungarian", props={"mood": "x"})))


class Updating(Base):
    def setUp(self):
        super().setUp()
        self.apply(self.note("Whisper handles Hungarian well enough for triage", props={"volatility": "fast"},
                             body="Word error rate is about 9 percent."))
        self.slug = "whisper-handles-hungarian-well-enough-for-triage"

    def test_extend_appends_evidence_and_rewrites_current(self):
        os.environ["PK_TODAY"] = "2026-07-01"
        self.apply({"op": "extend", "target": self.slug, "current": "Word error rate is about 7 percent after the July release.",
                    "evidence": [{"cite": "stt-survey#Parakeet", "text": "newer comparison"}]})
        r = self.v().get(self.slug)
        ev = pk2.evidence_lines(r.body)
        self.assertEqual(len(ev), 2)
        self.assertTrue(ev[0].startswith("- 2026-06-01"))
        self.assertIn("7 percent", pk2.current_text(r.body))
        self.assertNotIn("9 percent", pk2.current_text(r.body))
        self.assertEqual(r.fm["checked"], "2026-07-01")

    def test_rewrite_without_evidence_is_refused(self):
        self.assertIn("needs an evidence line", self.refused({"op": "extend", "target": self.slug, "current": "Changed."}))

    def test_fast_note_becomes_due_and_confirm_clears_it(self):
        """Freshness: a fast-moving fact is due 90 days after it was last checked."""
        os.environ["PK_TODAY"] = "2026-09-15"
        self.assertTrue(any(c == "due" for c, _, _ in pk2.lint(self.v())[1]))
        self.assertTrue(any(k == "re-check" and s == self.slug for _, k, s, _ in pk2.review(self.v())))
        self.apply({"op": "confirm", "target": self.slug, "cite": "stt-survey#Whisper", "text": "still the best"})
        self.assertFalse(any(c == "due" for c, _, _ in pk2.lint(self.v())[1]))
        self.assertIn("re-checked; unchanged", self.v().get(self.slug).body)

    def test_supersede_keeps_the_old_note(self):
        self.apply(self.note("Parakeet now transcribes Hungarian", considered=[self.slug]),
                   {"op": "supersede", "target": self.slug, "by": "parakeet-now-transcribes-hungarian"})
        r = self.v().get(self.slug)
        self.assertEqual((r.fm["status"], r.fm["superseded_by"]), ("superseded", "[[parakeet-now-transcribes-hungarian]]"))


class AgentFeedback(Base):
    """Flaws two test agents hit while filing a real report."""
    def test_create_can_make_its_map_and_later_ops_use_titles(self):
        long = "SWE-bench Verified is saturated and SWE-bench Pro was retracted after an audit found broken tasks in it"
        self.apply(self.note(long, maps=[{"map": "agent-evals", "create_map": "Agent evals",
                                          "sentence": f"Read [[{pk2.slugify(long)}]] first."}]),
                   {"op": "link", "from": long, "to": "stt-survey", "sentence": "Same audit habit as [[stt-survey]]."})
        v = self.v()
        self.assertIn(pk2.slugify(long), v.get("agent-evals").links())

    def test_same_plan_creates_need_not_be_considered(self):
        self.apply(self.note("Benchmark scores depend on the harness used"),
                   self.note("Benchmark harness choice changes agent scores a lot"))

    def test_lint_can_be_limited_to_records(self):
        self.apply(self.note("Whisper handles Hungarian well"))
        E, W = pk2.lint(self.v(), only=["whisper-handles-hungarian-well"])
        self.assertEqual({c for c, _, _ in W}, {"orphan"})


class Navigation(Base):
    def test_orphan_until_added_to_a_map_and_map_lands_on_home(self):
        self.apply(self.note("Whisper handles Hungarian well"))
        self.assertTrue(any(c == "orphan" for c, _, _ in pk2.lint(self.v())[1]))
        self.apply({"op": "map_add", "map": "speech", "create_map": "Speech recognition", "target": "whisper-handles-hungarian-well",
                    "sentence": "For Hungarian, [[whisper-handles-hungarian-well]] is the baseline."})
        v = self.v()
        self.assertFalse(any(c == "orphan" for c, _, _ in pk2.lint(v)[1]))
        self.assertIn("speech", v.get("home").links())
        self.assertEqual(pk2.lint(v)[0], [])

    def test_link_sentence_must_name_the_target(self):
        self.apply(self.note("Whisper handles Hungarian well"))
        self.assertIn("must contain", self.refused({"op": "link", "from": "whisper-handles-hungarian-well", "to": "stt-survey",
                                                     "sentence": "see the survey"}))


class Review(Base):
    def test_recurring_theme_is_proposed_then_disappears_once_covered(self):
        """Dreaming: a phrase recurring across days with no note is proposed for distillation."""
        for d in ("2026-05-20", "2026-05-25", "2026-05-30"):
            self.write(f"journal/2026/05/{d}.md", {"type": "entry", "kind": "day", "created": d}, f"# {d}\n\n- looked at vector database pricing again\n")
        themes = [s for _, k, s, _ in pk2.review(self.v()) if k == "theme"]
        self.assertEqual(len(themes), 1, themes)          # one theme, not one per bigram
        self.assertIn(themes[0], "vector database pricing")
        self.write("reports/vdb.md", {"type": "report", "kind": "analysis", "title": "VDB", "status": "active", "checked": D0},
                   "# VDB\n\n## Costs\n\nVector database pricing per million vectors.\n")
        self.apply({"op": "create", "type": "note", "kind": "trend", "title": "Vector database pricing keeps falling",
                    "body": "Down every quarter.", "evidence": [{"cite": "vdb#Costs", "text": "price table"}]})
        self.assertFalse(any(k == "theme" for _, k, s, _ in pk2.review(self.v())))

    def test_long_report_nobody_cites_is_a_distill_candidate(self):
        self.write("reports/big.md", {"type": "report", "kind": "research", "title": "Big", "status": "active", "checked": D0},
                   "# Big\n\n" + "model hardware memory " * 400)
        self.assertTrue(any(k == "distill" and s == "big" for _, k, s, _ in pk2.review(self.v())))

    def test_triage_capture_into_existing_note(self):
        os.environ["PK_NOW"] = "2026-06-01T09:00"
        cap = pk2.capture(self.v(), "whisper turbo is faster on M4").stem
        os.environ.pop("PK_NOW")
        self.apply(self.note("Whisper handles Hungarian well"))
        self.apply({"op": "file_capture", "capture": cap, "as": {"op": "extend", "target": "whisper-handles-hungarian-well",
                    "evidence": [{"cite": "stt-survey#Whisper", "text": "turbo is faster on M4"}]}})
        self.assertIsNone(self.v().get(cap))
        self.assertEqual(len(pk2.evidence_lines(self.v().get("whisper-handles-hungarian-well").body)), 2)


class Sources(Base):
    def test_source_is_immutable(self):
        f = self.dir / "in.txt"
        f.write_text("# Model card\n\nWhisper large v3 supports 99 languages.\n")
        rel = pk2.ingest(self.v(), f, "article", origin="https://example.com")
        self.assertEqual(pk2.lint(self.v())[0], [])
        p = self.dir / rel
        p.write_text(p.read_text().replace("99", "100"))
        self.assertTrue(any(c == "source-changed" for c, _, _ in pk2.lint(self.v())[0]))


class Workflows(Base):
    def test_due_schedule_and_agent_steps_are_queued(self):
        self.write("workflows/nightly.md", {"type": "workflow", "title": "Nightly", "schedule": "daily 07:00",
                   "steps": ["catalog", "lint", "agent: triage the inbox", "rm -rf /"], "status": "active"}, "# Nightly\n")
        out = []
        os.environ["PK_NOW"] = "2026-06-01T08:00"
        self.assertEqual(pk2.run_workflows(self.v(), due_only=True, out=out.append), ["nightly"])
        self.assertTrue(any("queued for an agent" in x for x in out) and any("refused step" in x for x in out))
        os.environ["PK_NOW"] = "2026-06-02T06:59"
        self.assertEqual(pk2.run_workflows(self.v(), due_only=True, out=out.append), [])
        os.environ["PK_NOW"] = "2026-06-02T07:00"
        self.assertEqual(pk2.run_workflows(self.v(), due_only=True, out=out.append), ["nightly"])
        queued = (self.dir / ".pk" / "queue.jsonl").read_text().splitlines()
        self.assertEqual(len(queued), 2)          # persisted for the next agent session, once per run


class Format(Base):
    def test_header_round_trips_and_links_in_properties_are_quoted(self):
        fm = {"type": "note", "title": "A: tricky, title", "projects": ["[[plainkeep]]", "[[other]]"], "tags": ["a", "b"]}
        self.assertEqual(pk2.parse_fm(pk2.dump_fm(fm)[4:-5]), fm)
        self.assertIn('"[[plainkeep]]"', pk2.dump_fm(fm))

    def test_catalog_has_one_line_per_record(self):
        v = self.v()
        lines = pk2.catalog(v).read_text().splitlines()
        self.assertEqual(len(lines), len(v.recs))
        self.assertEqual({"slug", "type", "path", "links"} - set(json.loads(lines[0])), set())


if __name__ == "__main__":
    unittest.main()
