#!/usr/bin/env python3
"""Can the Plainkeep Format and engine hold a mymind-style collection and stay Obsidian-compatible?

    python3 test_media_fit.py -v

Builds a vault with images, a local and an online video, a PDF, a post, an article, a product, a
meeting recording with transcript, a voice memo, an Excalidraw drawing, a tldraw board, a JSON
Canvas and a SQLite database, then checks it three ways:
  Format02  what the current spec (0.2, enforced by pk2) rejects: the gaps
  Format03  the proposed additions, as lint rules
  Engine    what an app built on the core needs: backlinks, search, saved views, grid images,
            rename, merge and binary conflicts
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_fixture  # noqa: E402
import pkmedia  # noqa: E402
from pkmedia import pk2  # noqa: E402

NOTE = build_fixture.NOTE
FIXTURE = None


def setUpModule():
    global FIXTURE
    FIXTURE = Path(tempfile.mkdtemp()) / "vault"
    build_fixture.build(FIXTURE)


def tearDownModule():
    shutil.rmtree(FIXTURE.parent, ignore_errors=True)


def copy():
    d = Path(tempfile.mkdtemp()) / "vault"
    shutil.copytree(FIXTURE, d)
    return d


class Format02(unittest.TestCase):
    """The current spec, enforced by the pk2 reference prototype, against the same vault."""

    def test_asset_links_are_broken_under_02(self):
        E, _ = pk2.lint_all(pk2.Vault(FIXTURE))
        broken = {d.split(" ")[0] for k, _, d in E if k == "broken-link"}
        for name in ("brutalist-poster.png", "kitchen-timelapse.mp4", "research-map.canvas", "reading-log.sqlite"):
            self.assertIn(name, broken)

    def test_notes_and_highlights_break_the_02_source_hash(self):
        E, _ = pk2.lint_all(pk2.Vault(FIXTURE))
        changed = {Path(r).stem for k, r, _ in E if k == "source-changed"}
        self.assertIn("local-first-software", changed)
        self.assertIn("attention-is-all-you-need", changed)

    def test_02_slug_grammar_rejects_excalidraw_and_its_own_conflict_names(self):
        self.assertFalse(pkmedia.slug_02("system-sketch.excalidraw"))
        self.assertFalse(pkmedia.slug_02("reading-log.conflict-laptop-20261125T1200"))

    def test_02_cannot_see_links_inside_a_canvas(self):
        v = pk2.Vault(FIXTURE)
        seen = {r.slug for r in v.recs.values() if NOTE in r.links()}
        self.assertNotIn("research-map", seen)


class Format03(unittest.TestCase):
    def test_vault_is_clean(self):
        E, W = pkmedia.lint(pkmedia.Vault(FIXTURE))
        self.assertEqual(E, [])
        self.assertEqual(sorted(k for k, _, _ in W), ["needs-plugin", "needs-plugin"])

    def test_every_file_opens_in_obsidian_or_is_flagged(self):
        _, W = pkmedia.lint(pkmedia.Vault(FIXTURE))
        flagged = {Path(r).suffix for k, r, _ in W if k == "needs-plugin"}
        self.assertEqual(flagged, {".tldr", ".sqlite"})

    def test_headers_stay_flat(self):
        for p in FIXTURE.rglob("*.md"):
            head = p.read_text(encoding="utf-8").split("\n---", 1)[0]
            for ln in head.splitlines()[1:]:
                self.assertFalse(ln.startswith("  ") and not ln.strip().startswith("- "), f"nested key in {p}")

    def test_captured_originals_are_sealed_working_files_are_not(self):
        V = pkmedia.Vault(FIXTURE)
        sealed = {r.slug for r in V.recs.values() if r.fm.get("file_sha256")}
        working = {r.slug for r in V.recs.values() if r.fm.get("file") and not r.fm.get("file_sha256")}
        self.assertEqual(len(sealed), 6)
        self.assertEqual(working, {"research-map", "board-flow", "reading-log"})
        d = copy()
        (d / "sources/image/2026/brutalist-poster.png").write_bytes(b"not the same picture")
        E, _ = pkmedia.lint(pkmedia.Vault(d))
        self.assertIn(("file-changed", "sources/image/2026/brutalist-poster.md"), [(k, r) for k, r, _ in E])

    def test_highlights_and_notes_do_not_touch_the_seal(self):
        d = copy()
        p = d / "sources/article/2026/local-first-software.md"
        s = p.read_text(encoding="utf-8")
        s = s.replace("## Notes\n", "## Notes\n\nMy own thought.\n")
        s = pk2.append_to_section(s, "Highlights", ["- 2026-11-25 · syncs in the background"])
        p.write_text(s, encoding="utf-8")
        self.assertEqual(pkmedia.lint(pkmedia.Vault(d))[0], [])
        p.write_text(s.replace("take away ownership", "keep ownership"), encoding="utf-8")
        E, _ = pkmedia.lint(pkmedia.Vault(d))
        self.assertEqual([k for k, _, _ in E], ["sealed-changed"])

    def test_renaming_a_file_inside_sealed_content_keeps_the_seal(self):
        d = copy()
        moves = pkmedia.rename(pkmedia.Vault(d), "local-first-software", "local-first-essay")
        self.assertEqual(moves, {"local-first-software-1.png": "local-first-essay-1.png"})
        self.assertIn("![[local-first-essay-1.png]]", (d / "sources/article/2026/local-first-essay.md").read_text())
        self.assertEqual(pkmedia.lint(pkmedia.Vault(d))[0], [])

    def test_deleting_a_sealed_section_is_detected(self):
        d = copy()
        p = d / "sources/pdf/2026/attention-is-all-you-need.md"
        s = p.read_text(encoding="utf-8")
        start, end = s.index("## Content"), s.index("## Highlights")
        p.write_text(s[:start] + s[end:], encoding="utf-8")
        self.assertEqual([k for k, _, _ in pkmedia.lint(pkmedia.Vault(d))[0]], ["sealed-changed"])

    def test_swapping_a_picture_inside_sealed_content_is_detected(self):
        d = copy()
        (d / "sources/article/2026/local-first-software-1.png").write_bytes(b"another picture")
        self.assertEqual([k for k, _, _ in pkmedia.lint(pkmedia.Vault(d))[0]], ["sealed-changed"])

    def test_kind_scoped_property(self):
        d = copy()
        p = d / "sources/image/2026/brutalist-poster.md"
        p.write_text(p.read_text(encoding="utf-8").replace("kind: image\n", "kind: image\nprice: 12\n"), encoding="utf-8")
        E, _ = pkmedia.lint(pkmedia.Vault(d))
        self.assertEqual([k for k, _, _ in E], ["property-not-for-kind"])

    def test_block_anchor_must_exist(self):
        d = copy()
        p = d / f"notes/{NOTE}.md"
        p.write_text(p.read_text(encoding="utf-8").replace("#^t0112", "#^t9999"), encoding="utf-8")
        E, _ = pkmedia.lint(pkmedia.Vault(d))
        self.assertEqual([k for k, _, _ in E], ["broken-anchor"])

    def test_canvas_is_valid_json_canvas(self):
        got = pkmedia.read_canvas(FIXTURE / "canvases/research-map.canvas")
        self.assertEqual(got["errors"], [])
        d = copy()
        c = d / "canvases/research-map.canvas"
        j = json.loads(c.read_text())
        j["edges"][0]["toNode"] = "missing"
        c.write_text(json.dumps(j))
        self.assertIn("bad-part", [k for k, _, _ in pkmedia.lint(pkmedia.Vault(d))[0]])

    def test_excalidraw_file_keeps_the_plugin_shape(self):
        s = (FIXTURE / "drawings/system-sketch.excalidraw.md").read_text(encoding="utf-8")
        fm, body = pk2.split_doc(s)
        self.assertEqual(fm["excalidraw-plugin"], "parsed")
        self.assertEqual((fm["type"], fm["kind"]), ("drawing", "excalidraw"))
        for part in ("# Excalidraw Data", "## Text Elements", "%%\n## Drawing\n```json"):
            self.assertIn(part, body)


class Engine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.V = pkmedia.Vault(FIXTURE)

    def test_backlinks_from_every_kind_of_thing(self):
        self.assertTrue({"research-map", "system-sketch.excalidraw", "2026-11-20-design-review", "local-first"}
                        <= self.V.backlinks(NOTE))
        self.assertTrue({"research-map", "board-flow", NOTE, "local-first"}
                        <= self.V.backlinks("local-first-software"))

    def test_search_reaches_derived_text_transcripts_and_parts(self):
        cases = {"kulturhaus": "brutalist-poster",           # text in an image
                 "relay owner": "local-first-talk",          # video transcript
                 "kleppmann": "design-review-2026-11-20-recording",  # meeting transcript
                 "serendipity": "voice-2026-11-24-0812",     # voice memo
                 "ownership research": "research-map",       # canvas group label
                 "share sheet": "board-flow",                # tldraw text shape
                 "rating finished": "reading-log"}           # sqlite schema
        for q, want in cases.items():
            self.assertEqual(self.V.search(q, 1), [want], q)

    def test_smart_space_is_an_obsidian_bases_block(self):
        self.assertEqual(self.V.space("inspiration"), {"brutalist-poster", "ergonomic-chair", "llm-wiki-post"})

    def test_grid_has_an_image_for_visual_cards(self):
        got = {r.slug: self.V.card_image(r) for r in self.V.recs.values() if r.type in ("source", "capture")}
        for s in ("brutalist-poster", "ergonomic-chair", "llm-wiki-post", "local-first-software", "local-first-talk"):
            self.assertIsNotNone(got[s], s)
        for s in ("attention-is-all-you-need", "kitchen-timelapse", "design-review-2026-11-20-recording"):
            self.assertIsNone(got[s], f"{s}: needs a generated preview from the engine, not the vault")

    def test_cited_transcript_moment_gives_a_seek_time(self):
        rec = self.V.recs["design-review-2026-11-20-recording"]
        line = next(ln for ln in rec.body.split("\n") if ln.endswith("^t0009"))
        self.assertEqual(line[3:11], "00:00:09")

    def test_dataset_header_matches_the_file(self):
        r = self.V.recs["reading-log"]
        got = pkmedia.read_sqlite(FIXTURE / "datasets/reading-log.sqlite")
        self.assertEqual(pk2.as_list(r.fm["tables"]), got["meta"]["tables"])

    def test_rename_moves_twins_and_rewrites_references(self):
        d = copy()
        moves = pkmedia.rename(pkmedia.Vault(d), "brutalist-poster", "beton-poster")
        self.assertEqual(moves, {"brutalist-poster.png": "beton-poster.png"})
        V = pkmedia.Vault(d)
        self.assertEqual(pkmedia.lint(V)[0], [])
        self.assertIn("[[beton-poster.png]]", (d / "drawings/system-sketch.excalidraw.md").read_text())
        self.assertIn("beton-poster.png", (d / "canvases/research-map.canvas").read_text())
        self.assertEqual(V.resolve("brutalist-poster")[1].slug, "beton-poster")

    def test_derived_keys_merge_without_conflict(self):
        base = {"title": "Poster", "colors": ["#000"]}
        merged, conflicts = pkmedia.merge_header(base, {"title": "Poster A", "colors": ["#111"]},
                                                 {"title": "Poster B", "colors": ["#222"]},
                                                 derived={"colors"}, ours_replica="laptop", theirs_replica="phone")
        self.assertEqual(conflicts, ["title"])
        self.assertEqual(merged["colors"], ["#222"])

    def test_binary_conflict_leaves_a_valid_vault(self):
        d = copy()
        cslug = pkmedia.binary_conflict(pkmedia.Vault(d), "reading-log", b"SQLite format 3\x00 other copy",
                                        "phone", "20261125t1200")
        self.assertTrue(pkmedia.slug_02(cslug))
        V = pkmedia.Vault(d)
        E, W = pkmedia.lint(V)
        self.assertEqual([k for k, _, _ in E], ["bad-part"])  # their bytes are not a real database: reported
        self.assertEqual(V.recs[cslug].fm["conflict_of"], "[[reading-log]]")


if __name__ == "__main__":
    unittest.main()
