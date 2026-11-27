#!/usr/bin/env python3
"""Markdown files, database rows, or both: one record model, two encodings.

    python3 test_storage.py -v

Uses the media fixture (images, recordings, canvases, drawings, a SQLite dataset) and moves its
collections between Markdown files and rows in vault.sqlite, checking that nothing is lost and that
links, search, saved views, assets and validation work the same in a mixed vault.
"""
import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "media"))
import build_fixture  # noqa: E402
import pkstore  # noqa: E402
from pkstore import pk2, pkmedia, HybridVault, Refused  # noqa: E402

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


def snapshot(root):
    """Every record's canonical hash by id, wherever it is stored, plus every asset's bytes hash."""
    conts = pkstore.contracts(root)
    V = HybridVault(root)
    recs = {r.fm["id"]: pkstore.digest(pkstore.canonical(r.fm, r.body, conts[r.type]))
            for r in V.recs.values() if r.type != "type"}
    assets = {rel: pkmedia.sha_bytes(Path(root) / rel) for rel in V.assets.values() if rel != pkstore.DB}
    return recs, assets


class Encoding(unittest.TestCase):
    def test_every_record_round_trips_through_a_row(self):
        conts = pkstore.contracts(FIXTURE)
        d = Path(tempfile.mkdtemp())
        ts = pkstore.TableStore(d)
        n = 0
        for name, c in conts.items():
            for r in pkstore.FileStore(FIXTURE).records(c["collection"]):
                if r.header.get("type") != name:
                    continue
                ts.insert(r, c)
                n += 1
        ts.con.commit()
        back = {r.id: r for r in ts.records()}
        for name, c in conts.items():
            for r in pkstore.FileStore(FIXTURE).records(c["collection"]):
                if r.header.get("type") == name:
                    self.assertEqual(back[r.id].text(c), r.text(c), r.path)
        files = [p for p in FIXTURE.rglob("*.md") if p.parent.name != "types" and p.name not in ("vault.md", "Home.md")]
        self.assertEqual(n, len(files))

    def test_canonical_form_is_a_fixed_point(self):
        conts = pkstore.contracts(FIXTURE)
        for r in pkstore.FileStore(FIXTURE).records("sources"):
            c = conts["source"]
            once = r.text(c)
            fm, body = pk2.split_doc(once)
            self.assertEqual(pkstore.canonical(fm, body, c), once, r.path)


class Relocation(unittest.TestCase):
    def test_sources_to_table_and_back(self):
        d = copy()
        before = snapshot(d)
        md_before = sorted(p.name for p in (d / "sources").rglob("*.md"))
        self.assertEqual(pkstore.relocate(d, "source", "table"), len(md_before))
        self.assertEqual(list((d / "sources").rglob("*.md")), [])
        self.assertEqual(snapshot(d), before)          # every record and every asset unchanged
        pkstore.relocate(d, "source", "files")
        self.assertEqual(snapshot(d), before)
        self.assertEqual(sorted(p.name for p in (d / "sources").rglob("*.md")), md_before)
        first = {p: p.read_bytes() for p in (d / "sources").rglob("*.md")}
        pkstore.relocate(d, "source", "table")
        pkstore.relocate(d, "source", "files")
        self.assertEqual({p: p.read_bytes() for p in (d / "sources").rglob("*.md")}, first)  # byte-stable

    def test_mixed_vault_behaves_the_same(self):
        d = copy()
        base_E, base_W = pkmedia.lint(HybridVault(d))
        base_back = HybridVault(d).backlinks(NOTE)
        for t in ("source", "capture", "meeting"):
            pkstore.relocate(d, t, "table")
        V = HybridVault(d)
        E, W = pkmedia.lint(V)
        self.assertEqual(E, base_E)
        self.assertEqual(sorted(W), sorted(base_W))
        self.assertEqual(V.backlinks(NOTE), base_back)  # the meeting, now a row, still links the note
        self.assertEqual(V.search("kulturhaus", 1), ["brutalist-poster"])
        self.assertEqual(V.search("kleppmann", 1), ["design-review-2026-11-20-recording"])
        self.assertEqual(V.space("inspiration"), {"brutalist-poster", "ergonomic-chair", "llm-wiki-post"})

    def test_a_record_in_both_encodings_is_reported_not_hidden(self):
        d = copy()
        keep = (d / "sources/product/2026/ergonomic-chair.md").read_text()
        pkstore.relocate(d, "source", "table")
        (d / "sources/product/2026/ergonomic-chair.md").write_text(keep)      # a stray file copy comes back
        E, _ = pkmedia.lint(HybridVault(d))
        self.assertIn("duplicate-across-encodings", [k for k, _, _ in E])

    def test_numbers_stay_exact_in_rows(self):
        d = copy()
        p = d / "sources/product/2026/ergonomic-chair.md"
        p.write_text(p.read_text().replace("price: 1290", "price: 9007199254740993"))
        pkstore.relocate(d, "source", "table")
        con = sqlite3.connect(d / pkstore.DB)
        self.assertIn('"price":9007199254740993', con.execute(
            "SELECT header FROM records WHERE slug = 'ergonomic-chair'").fetchone()[0])
        pkstore.relocate(d, "source", "files")
        self.assertIn("price: 9007199254740993", p.read_text())

    def test_types_and_maps_stay_files(self):
        for t in ("type", "map"):
            with self.assertRaises(Refused):
                pkstore.relocate(copy(), t, "table")

    def test_a_bad_record_stops_the_move_before_anything_changes(self):
        d = copy()
        p = d / "sources/image/2026/brutalist-poster.md"
        dup = d / "sources/image/2026/brutalist-poster-copy.md"
        dup.write_text(p.read_text())                  # same id twice
        before = sorted(x.as_posix() for x in d.rglob("*"))
        with self.assertRaises(Refused) as cm:
            pkstore.relocate(d, "source", "table")
        self.assertIn("duplicate id", str(cm.exception))
        self.assertEqual(sorted(x.as_posix() for x in d.rglob("*") if x.name != pkstore.DB), before)
        self.assertNotIn("storage", pk2.split_doc((d / "types/source.md").read_text())[0])


class Operation(unittest.TestCase):
    def test_one_changeset_across_files_and_rows(self):
        d = copy()
        pkstore.relocate(d, "source", "table")
        V, conts = HybridVault(d), pkstore.contracts(d)

        def base(slug):
            r = V.recs[slug]
            return pkstore.digest(pkstore.canonical(r.fm, r.body, conts[r.type]))
        note, rec = V.recs[NOTE], V.recs["design-review-2026-11-20-recording"]
        rec_h = dict(rec.fm, tags=["sync"])
        note_body = note.body.replace("## Related\n", "## Related\n\nSee [[design-review-2026-11-20-recording]].\n")
        stale = [(NOTE, note.fm, note_body, base(NOTE)), (rec.slug, rec_h, rec.body, "0" * 64)]
        with self.assertRaises(Refused):
            pkstore.apply(d, stale)
        self.assertEqual(HybridVault(d).recs[NOTE].body, note.body)   # nothing written
        pkstore.apply(d, [(NOTE, note.fm, note_body, base(NOTE)), (rec.slug, rec_h, rec.body, base(rec.slug))])
        V2 = HybridVault(d)
        self.assertEqual(V2.recs[rec.slug].fm["tags"], ["sync"])
        self.assertIn(NOTE, V2.backlinks(rec.slug))
        self.assertEqual(pkmedia.lint(V2)[0], [])

    def test_sql_tools_see_ordinary_columns(self):
        d = copy()
        pkstore.relocate(d, "source", "table")
        con = sqlite3.connect(d / pkstore.DB)
        self.assertEqual(con.execute("SELECT slug, price, currency FROM source WHERE kind = 'product'").fetchall(),
                         [("ergonomic-chair", 1290, "EUR")])
        tagged = con.execute("SELECT r.slug FROM records r, json_each(r.header, '$.tags') t "
                             "WHERE r.type = 'source' AND t.value = 'poster'").fetchall()
        self.assertEqual(tagged, [("brutalist-poster",)])

    def test_an_edit_made_outside_the_engine_is_checked_like_a_hand_edit(self):
        d = copy()
        pkstore.relocate(d, "source", "table")
        con = sqlite3.connect(d / pkstore.DB)
        con.execute("UPDATE records SET body = replace(body, 'take away ownership', 'keep ownership') "
                    "WHERE slug = 'local-first-software'")
        con.commit()
        E, _ = pkmedia.lint(HybridVault(d))
        self.assertEqual([k for k, _, _ in E], ["sealed-changed"])


if __name__ == "__main__":
    unittest.main()
