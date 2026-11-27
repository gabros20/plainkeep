#!/usr/bin/env python3
"""PKF 0.3 kernel: codec, one commit protocol over files and rows, crash recovery, replication.

    python3 test_kernel.py -v

The tests the independent review asked for:
  * two independent codecs agree on shared golden vectors (Python here, JavaScript in codec.mjs)
  * a real process killed at every commit and relocation checkpoint, then recovered twice
  * an editor saving between the base check and the write; a SQL tool writing during a commit
  * two writers on the same base
  * copies replicated under random schedules, duplicated and reordered deliveries, restores from backup
"""
import copy
import json
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import codec  # noqa: E402
import kernel  # noqa: E402
import sync  # noqa: E402
from kernel import Kernel, Refused  # noqa: E402


def write(root, path, header, body=""):
    p = Path(root) / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(codec.canonical(header, body), encoding="utf-8")


def make_vault():
    root = Path(tempfile.mkdtemp()) / "vault"
    write(root, "vault.md", {"type": "vault", "id": "pk_vault", "format": "0.3"}, "Test vault.")
    write(root, "types/note.md", {"type": "type", "id": "pk_t_note", "name": "note", "collection": "notes"},
          "One idea.")
    write(root, "types/bookmark.md", {"type": "type", "id": "pk_t_bm", "name": "bookmark", "collection": "bookmarks",
                                      "properties": ["origin: url", "price: number"]}, "A saved link.")
    write(root, "notes/first-idea.md", {"type": "note", "id": "pk_n1", "title": "First idea"},
          "# First idea\n\nSee [[post-1]].\n\n## Evidence\n\n- 2026-11-25 · [[post-2]] · shows it\n")
    for i in range(1, 4):
        write(root, f"bookmarks/post-{i}.md",
              {"type": "bookmark", "id": f"pk_b{i}", "title": f"Post {i}", "origin": f"https://x.com/a/{i}",
               "price": codec.Num("9007199254740993"), "tags": ["ai"]}, f"# Post {i}\n\nText {i}.\n")
    return root


def snapshot(root):
    recs, errors = Kernel(root).index()
    return {rid: (c["store"], c["path"], codec.content_hash(c["header"], c["body"])) for rid, c in recs.items()}, errors


CRASH_RUNNER = r"""
import sys; sys.path.insert(0, sys.argv[1])
from kernel import Kernel
k = Kernel(sys.argv[2])
what = sys.argv[3]
if what.startswith("relocate:"):
    k.relocate("bookmark", what.split(":")[1])
else:
    recs, _ = k.index()
    n, b = recs["pk_n1"], recs["pk_b1"]
    k.commit([k.put(n, n["header"], n["body"] + "\nAdded line.\n"),
              k.put(b, dict(b["header"], title="Post 1, renamed"), b["body"])])
"""


def crash(root, what, point):
    r = subprocess.run([sys.executable, "-c", CRASH_RUNNER, str(HERE), str(root), what],
                       env={"PK_CRASH_AT": point, "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
    return r.returncode


class Codec(unittest.TestCase):
    def test_python_reproduces_every_vector(self):
        for c in json.loads((HERE / "vectors/codec.json").read_text()):
            if c.get("error"):
                with self.assertRaises(codec.CodecError, msg=c["name"]):
                    codec.parse(c["input"])
                continue
            h, b = codec.parse(c["input"])
            self.assertEqual(codec.canonical(h, b), c["canonical"], c["name"])
            self.assertEqual(codec.content_hash(h, b), c["hash"], c["name"])
            self.assertEqual(codec.to_json(h), c["row_header"], c["name"])
            self.assertEqual(codec.canonical(codec.from_json(codec.to_json(h)), b), c["canonical"], c["name"])

    def test_an_independent_javascript_codec_agrees(self):
        if not shutil.which("node"):
            self.skipTest("node not installed")
        r = subprocess.run(["node", str(HERE / "codec.mjs"), str(HERE / "vectors/codec.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_large_integers_do_not_collide(self):
        a = codec.content_hash({"type": "x", "id": "1", "n": codec.Num("9007199254740992")}, "")
        b = codec.content_hash({"type": "x", "id": "1", "n": codec.Num("9007199254740993")}, "")
        self.assertNotEqual(a, b)

    def test_editing_a_contract_changes_no_hash(self):
        root = make_vault()
        before, _ = snapshot(root)
        write(root, "types/bookmark.md", {"type": "type", "id": "pk_t_bm", "name": "bookmark",
                                          "collection": "bookmarks", "properties": ["price: text", "origin: url"]},
              "Reordered and retyped.")
        after, _ = snapshot(root)
        self.assertEqual({k: v for k, v in after.items() if k != "pk_t_bm"},
                         {k: v for k, v in before.items() if k != "pk_t_bm"})


class Commit(unittest.TestCase):
    def test_a_stale_base_writes_nothing(self):
        root = make_vault()
        k = Kernel(root)
        recs, _ = k.index()
        n = recs["pk_n1"]
        stale = dict(k.put(n, n["header"], "changed"), base="0" * 64)
        before, _ = snapshot(root)
        with self.assertRaises(Refused):
            k.commit([k.put(recs["pk_b1"], recs["pk_b1"]["header"], "also changed"), stale])
        self.assertEqual(snapshot(root)[0], before)

    def test_mixed_changeset_survives_a_crash_at_every_point(self):
        for point in ("after-intent", "after-table", "after-file-1"):
            root = make_vault()
            Kernel(root).relocate("bookmark", "table")
            self.assertEqual(crash(root, "commit", point), 137, point)
            with self.assertRaises(Refused):
                Kernel(root).index()                       # readers see the interruption, not half of it
            self.assertEqual(Kernel(root).recover(), 1, point)
            first, errors = snapshot(root)
            self.assertEqual(Kernel(root).recover(), 0, point)
            self.assertEqual(snapshot(root), (first, errors), point)
            self.assertEqual(errors, [], point)
            recs, _ = Kernel(root).index()
            self.assertTrue(recs["pk_n1"]["body"].endswith("Added line.\n"), point)
            self.assertEqual(recs["pk_b1"]["header"]["title"], "Post 1, renamed", point)
            self.assertEqual(recs["pk_b1"]["store"], "table", point)

    def test_relocation_survives_a_crash_at_every_point_both_ways(self):
        for to, points in (("table", ["after-intent", "after-table"] + [f"after-file-{i}" for i in range(1, 5)]),
                           ("files", ["after-intent", "after-table"] + [f"after-file-{i}" for i in range(1, 5)])):
            for point in points:
                root = make_vault()
                if to == "files":
                    Kernel(root).relocate("bookmark", "table")
                before, _ = snapshot(root)
                self.assertEqual(crash(root, f"relocate:{to}", point), 137, f"{to} {point}")
                Kernel(root).recover()
                after, errors = snapshot(root)
                self.assertEqual(errors, [], f"{to} {point}")
                self.assertEqual(Kernel(root).storage("bookmark"), to, f"{to} {point}")
                for rid in ("pk_b1", "pk_b2", "pk_b3"):
                    self.assertEqual(after[rid][0], to, f"{to} {point}")
                    self.assertEqual(after[rid][2], before[rid][2], f"{to} {point}")   # content unchanged
                self.assertEqual(Kernel(root).recover(), 0)

    def test_an_editor_saving_mid_commit_keeps_both_versions(self):
        root = make_vault()
        editor = "# First idea\n\nTyped in the editor.\n"

        def hook(point, ch):
            if point == "before-rename" and ch and ch["id"] == "pk_n1":
                write(root, "notes/first-idea.md", ch["header"], editor)
        k = Kernel(root, hook=hook)
        recs, _ = k.index()
        k.commit([k.put(recs["pk_n1"], recs["pk_n1"]["header"], "# First idea\n\nWritten by the agent.\n")])
        recs, errors = Kernel(root).index()
        self.assertEqual(errors, [])
        self.assertEqual(recs["pk_n1"]["body"].strip(), editor.strip())
        copies = [c for c in recs.values() if c["header"].get("conflict_of") == "[[first-idea]]"]
        self.assertEqual(len(copies), 1)
        self.assertIn("Written by the agent.", copies[0]["body"])

    def test_a_sql_tool_writing_mid_commit_keeps_both_versions(self):
        root = make_vault()
        Kernel(root).relocate("bookmark", "table")

        def hook(point, ch):
            if point == "before-table":
                con = sqlite3.connect(root / kernel.DB)
                con.execute("UPDATE records SET body = 'From a SQL tool.\n' WHERE id = 'pk_b1'")
                con.commit()
                con.close()
        k = Kernel(root, hook=hook)
        recs, _ = k.index()
        b = recs["pk_b1"]
        k.commit([k.put(b, b["header"], "From the engine.\n")])
        recs, errors = Kernel(root).index()
        self.assertEqual(recs["pk_b1"]["body"], "From a SQL tool.\n")
        self.assertTrue(any(c["body"] == "From the engine.\n" and c["store"] == "table" for c in recs.values()))

    def test_an_edit_made_in_sql_is_noticed_and_old_bases_are_refused(self):
        root = make_vault()
        Kernel(root).relocate("bookmark", "table")
        k = Kernel(root)
        recs, _ = k.index()
        con = sqlite3.connect(root / kernel.DB)
        con.execute("UPDATE records SET header = json_set(header, '$.title', 'Edited in SQL') WHERE id = 'pk_b2'")
        con.commit()
        _, errors = Kernel(root).index()
        self.assertEqual([e[0] for e in errors], ["external-edit"])
        with self.assertRaises(Refused):
            k.commit([k.put(recs["pk_b2"], recs["pk_b2"]["header"], "stale")])

    def test_the_same_id_in_both_stores_is_reported_not_hidden(self):
        root = make_vault()
        k = Kernel(root)
        recs, _ = k.index()
        b = recs["pk_b1"]
        k.table.cas({"op": "put", "id": "pk_b1", "slug": "post-1-copy", "path": "bookmarks/post-1-copy.md",
                     "header": b["header"], "body": b["body"], "base": None})
        _, errors = Kernel(root).index()
        self.assertIn("duplicate-id", [e[0] for e in errors])

    def test_two_writers_on_the_same_base(self):
        root = make_vault()
        results, gate = [], threading.Barrier(2, timeout=20)

        def writer(text):
            k = Kernel(root)
            recs, _ = k.index()
            change = k.put(recs["pk_n1"], recs["pk_n1"]["header"], text)
            gate.wait()
            try:
                k.commit([change])
                results.append("ok")
            except Refused:
                results.append("refused")
        ts = [threading.Thread(target=writer, args=(t,)) for t in ("A", "B")]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(sorted(results), ["ok", "refused"])


class Replication(unittest.TestCase):
    def test_concurrent_body_edits_show_the_same_files_everywhere(self):
        a, b = sync.Replica("a"), sync.Replica("b")
        a.save("n1", {"title": "T"}, "base text")
        b.pull(a)
        a.save("n1", body="edited on a")
        b.save("n1", body="edited on b")
        a.pull(b)
        b.pull(a)
        self.assertEqual(a.files(), b.files())
        self.assertEqual(len([k for k in a.files() if "--conflict-" in k]), 1)
        a.save("n1", body="resolved")                         # saving the main file resolves it
        b.pull(a)
        self.assertEqual(sorted(b.files()), ["n1"])

    def test_different_keys_merge_and_an_edit_beats_a_concurrent_delete(self):
        a, b = sync.Replica("a"), sync.Replica("b")
        a.save("n1", {"title": "T", "tags": "x"}, "text", append={"Evidence": "- 2026-11-01 · one"})
        b.pull(a)
        a.save("n1", {"title": "T2"}, append={"Evidence": "- 2026-11-02 · two"})
        b.save("n1", {"tags": "y"}, append={"Evidence": "- 2026-11-03 · three"})
        a.pull(b)
        header, body, lines = a.files()["n1"]
        self.assertEqual(dict(header), {"title": "T2", "tags": "y"})
        self.assertEqual(len(dict(lines)["Evidence"]), 3)
        a.delete("n1")
        b.save("n1", body="still working on it")
        a.pull(b)
        b.pull(a)
        self.assertEqual(a.files()["n1"][1], "still working on it")
        self.assertEqual(a.files(), b.files())

    def test_random_schedules_converge_without_losing_writes(self):
        for seed in range(60):
            self._simulate(seed, restores=False)

    def test_restores_from_backup_converge_with_fresh_sessions(self):
        for seed in range(60):
            self._simulate(seed, restores=True)

    def test_reusing_a_session_after_a_restore_is_what_breaks(self):
        a, b = sync.Replica("a"), sync.Replica("b")
        a.save("n1", body="one")
        backup = copy.deepcopy(a)
        a.save("n1", body="two")
        b.pull(a)
        a = backup                                            # restored, same session: dot 2 reused
        a.save("n1", body="different two")
        with self.assertRaises(sync.DotReused):
            b.pull(a)

    # Found by the two-machine test (proto/sync2): each failed on the earlier sync.py.
    def test_list_values_and_mixed_types_order_by_canonical_rendering(self):
        a, b = sync.Replica("a"), sync.Replica("b")
        a.save("n1", {"type": "note", "id": "n1", "tags": ["a", "b"]}, "x")
        self.assertEqual(dict(a.view("n1")[0])["tags"], ["a", "b"])
        b.pull(a)
        a.save("n1", {"flag": True})
        b.save("n1", {"flag": "yes"})
        a.pull(b)
        b.pull(a)
        self.assertEqual(a.files(), b.files())
        self.assertIs(dict(a.view("n1")[0])["flag"], True)      # `true` renders after `"yes"`

    def test_a_delete_takes_a_dot_so_version_vectors_see_it(self):
        a = sync.Replica("a")
        a.save("n1", body="x")
        before = set(a.recs["n1"].ctx)
        a.delete("n1")
        self.assertNotEqual(a.recs["n1"].ctx, before)

    def test_conflict_copies_fit_80_characters_and_point_at_the_main_record(self):
        a, b = sync.Replica("a"), sync.Replica("b")
        slug = "s" * 75
        a.save(slug, {"type": "note", "id": "pk_1"}, "one")
        b.pull(a)
        a.save(slug, body="two")
        b.save(slug, body="three")
        a.pull(b)
        files = a.files()
        self.assertTrue(all(len(n) <= 80 for n in files))
        (copy_name,) = [n for n in files if "--conflict-" in n]
        header = dict(files[copy_name][0])
        self.assertEqual(header["conflict_of"], f"[[{slug}]]")
        self.assertTrue(header["id"].startswith("pk_1--"))

    def _simulate(self, seed, restores):
        rnd = random.Random(seed)
        reps = [sync.Replica(n) for n in "abc"]
        backups, epoch, writes, superseded = {}, 0, {}, set()
        for i in range(4):
            reps[0].save(f"r{i}", {"title": f"R{i}"}, f"body {i}")
        for r in reps[1:]:
            r.pull(reps[0])
        for step in range(250):
            r = rnd.choice(reps)
            act = rnd.random()
            rid = f"r{rnd.randrange(6)}"
            if act < 0.45:
                before = r.recs.get(rid)
                kind = rnd.choice(["title", "body", "evidence", "tag"])
                if kind == "body":
                    reg = ("body",)
                    prev = set(before.body) if before else set()
                    d = r.save(rid, body=f"{r.name} body {step}")
                elif kind == "evidence":
                    reg, prev = None, set()
                    d = r.save(rid, append={"Evidence": f"- {step} · {r.name}"})
                else:
                    reg = ("field", kind)
                    prev = set(before.fields.get(kind, {})) if before else set()
                    d = r.save(rid, {kind: f"{r.name}{step}"})
                if reg:
                    writes[(rid, reg, d)] = True
                    superseded |= {(rid, reg, p) for p in prev}
            elif act < 0.5:
                r.delete(rid)
            elif act < 0.95:
                o = rnd.choice([x for x in reps if x is not r])
                r.pull(o)
                if rnd.random() < 0.2:
                    r.pull(o)                                 # duplicated delivery
            elif restores:
                if r.name in backups and rnd.random() < 0.5:
                    j = reps.index(r)
                    epoch += 1
                    reps[j] = copy.deepcopy(backups[r.name])
                    reps[j].restart(epoch)                    # the rule under test: fresh session id
                else:
                    backups[r.name] = copy.deepcopy(r)
        for _ in range(3):                                    # quiescence: everyone hears everyone
            for x in reps:
                for y in reps:
                    if x is not y:
                        x.pull(y)
        states = [x.state() for x in reps]
        self.assertTrue(all(s == states[0] for s in states), f"seed {seed}: states differ")
        self.assertTrue(all(x.files() == reps[0].files() for x in reps), f"seed {seed}: files differ")
        if not restores:                                      # every write not overwritten is still there
            final = reps[0].recs
            for (rid, reg, d) in writes:
                live = final[rid].body if reg[0] == "body" else final[rid].fields.get(reg[1], {})
                if (rid, reg, d) in superseded:
                    self.assertNotIn(d, live, f"seed {seed}")
                else:
                    self.assertIn(d, live, f"seed {seed}: lost write {rid} {reg} {d}")


if __name__ == "__main__":
    unittest.main()
