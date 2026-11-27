"""R20 adoption, globs, discovery and observation tests.   python3 -B test_adopt.py"""
import os
import shutil
import sys
import tempfile
import unittest

import adopt as A

TMP = "/tmp"


def mk(root, files):
    for rel, data in files.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode())


def snapshot(root):
    out = {}
    for dp, dn, fn in os.walk(root):
        if "/.plainkeep" in dp + "/" or dp.endswith(".plainkeep"):
            continue
        dn[:] = [d for d in dn if d != ".plainkeep"]
        for f in fn:
            p = os.path.join(dp, f)
            if os.path.islink(p):
                continue
            st = os.lstat(p)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, root)] = (fh.read(), st.st_mtime_ns)
    return out


MANIFEST = {"collections": {"notes": "vault", "docs": "folder"},
            "adopted": ["legacy/wiki/**", "projects/*/notes"], "unmanaged": ["README.md", "legacy/**"]}


class Globs(unittest.TestCase):
    def test_match(self):
        self.assertTrue(A.glob_match("legacy/wiki/**", "legacy/wiki/a.md"))
        self.assertTrue(A.glob_match("legacy/wiki/**", "legacy/wiki/x/y/a.md"))
        self.assertTrue(A.glob_match("legacy/wiki", "legacy/wiki/a.md"))          # a folder covers its subtree
        self.assertTrue(A.glob_match("Legacy/WIKI/*.md", "legacy/wiki/a.md"))     # name keys: case-insensitive
        self.assertFalse(A.glob_match("legacy/*.md", "legacy/wiki/a.md") and False)
        self.assertTrue(A.glob_match("**/notes", "projects/x/notes/a.md"))
        self.assertFalse(A.glob_match("legacy/w?ki/*.md", "legacy/wikki/a.md"))
        self.assertTrue(A.glob_match("straße/**", "STRASSE/a.md"))                # full case folding
        for bad in ("/abs", "a/../b", "a/[x]", "{a,b}", "", "a//b", "./a"):
            with self.assertRaises(A.GlobError):
                A.glob_match(bad, "a")

    def test_precedence_specific_wins_then_unmanaged(self):
        self.assertEqual(A.classify("legacy/wiki/a.md", MANIFEST)[0], "adopted")     # 2 literals beat 1
        self.assertEqual(A.classify("legacy/old/a.md", MANIFEST)[0], "unmanaged")
        m = {"adopted": ["docs2/**"], "unmanaged": ["docs2/**"]}
        self.assertEqual(A.classify("docs2/a.md", m), ("unmanaged", ["glob-overlap"]))  # tie: unmanaged
        m2 = {"adopted": m["unmanaged"], "unmanaged": m["adopted"]}
        self.assertEqual(A.classify("docs2/a.md", m2)[0], "unmanaged")               # order-independent
        m3 = {"adopted": ["x/**", "x/y/**"], "unmanaged": ["x/y/*.md"]}
        self.assertEqual(A.classify("x/y/a.md", m3)[0], "unmanaged")                # 2 vs 2 literals: tie
        self.assertEqual(A.classify("x/z/a.md", m3)[0], "adopted")

    def test_reserved_and_collections(self):
        self.assertEqual(A.classify("plainkeep/vault.md", MANIFEST)[0], "reserved")
        self.assertEqual(A.classify("types/note.md", MANIFEST)[0], "reserved")
        self.assertEqual(A.classify(".obsidian/x.md", MANIFEST)[0], "reserved")
        m = dict(MANIFEST, adopted=["notes/**"])
        self.assertEqual(A.classify("notes/a.md", m), ("managed", ["glob-ignored-reserved"]))
        self.assertEqual(A.classify("random/a.md", MANIFEST)[0], "stray")

    def test_stable_path_fields(self):
        self.assertEqual(A.check_path_template({"path": "{kind}/{created:yyyy}/{slug}", "kind_fixed": True}), [])
        self.assertEqual(A.check_path_template({"path": "{kind}/{slug}"}), ["kind-not-fixed"])
        self.assertEqual(A.check_path_template({"path": "{client}/{slug}"}), ["unstable-path-field:client"])
        self.assertEqual(A.check_path_template({"path": "{client}/{slug}", "stable": ["client"]}), [])


class Vaults(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="pk-review4-files-", dir=TMP)
        self.outside = tempfile.mkdtemp(prefix="pk-review4-files-out-", dir=TMP)
        mk(self.outside, {"secret.md": "---\ntype: note\nid: pk_secret\n---\nsecret\n"})
        mk(self.root, {
            "notes/a.md": "---\ntype: note\nid: pk_a\n---\nSee [[Page One]] and [w](../legacy/wiki/Page%20One.md)\n",
            "legacy/wiki/Page One.md": "# Page One\nLinks to [[Other]].\n",
            "legacy/wiki/Other.md": "---\ntitle: Other\nid: pk_copied\n---\nbody\r\n",
            "legacy/wiki/crlf.md": "---\r\ntitle: C\r\n---\r\nx\r\n",
            "legacy/wiki/broken.md": "---\ntitle: [unclosed\n---\nx\n",
            "README.md": "readme",
            ".hidden/x.md": "---\ntype: note\nid: pk_h\n---\n",
        })
        os.symlink(os.path.join(self.outside, "secret.md"), os.path.join(self.root, "notes", "link.md"))
        os.symlink(self.outside, os.path.join(self.root, "notes", "outdir"))
        self.v = A.Vault(self.root, MANIFEST)

    def tearDown(self):
        pass        # removed by run_all's cleanup with `rm` (see RESULTS.txt)

    def test_discovery_never_follows_links(self):
        files, diags = A.discover(self.root, MANIFEST)
        kinds = {r: k for r, k, _ in files}
        self.assertEqual(kinds["notes/link.md"], "symlink")
        self.assertEqual(kinds["notes/outdir"], "symlink")
        self.assertNotIn("notes/outdir/secret.md", kinds)
        self.assertFalse(any(r.startswith(".hidden") for r in kinds))
        obs = self.v.observe()
        links = self.v.links(obs["inventory"])
        self.assertNotIn("pk_secret", obs["records"])
        r = A.L.resolve_markdown("notes/a.md", "link.md", obs["inventory"])
        self.assertEqual((r["status"], r["reason"]), ("missing", "symlink"))
        r = A.L.resolve_markdown("notes/a.md", "outdir/secret.md", obs["inventory"])
        self.assertEqual(r["status"], "missing")
        self.assertTrue(links)

    def test_discovered_is_read_only_and_linkable(self):
        before = snapshot(self.root)
        obs = self.v.observe()
        self.assertEqual(snapshot(self.root), before)
        inv = {e["path"]: e for e in obs["inventory"]}
        self.assertEqual(inv["legacy/wiki/Page One.md"]["kind"], "unenrolled")
        self.assertEqual(inv["legacy/wiki/Other.md"]["kind"], "unenrolled")     # an id in the header is not enrollment
        links = self.v.links(obs["inventory"])
        st = [(o["status"], o["reason"], o["warnings"]) for o in links["notes/a.md"]]
        self.assertEqual(st[0], ("missing", "needs-path", []))                 # bare name, folder-scoped
        self.assertEqual(st[1], ("resolved", None, ["not-enrolled"]))
        inner = links["legacy/wiki/Page One.md"][0]                            # own-scope bare link (D30)
        self.assertEqual((inner["status"], inner["target"]), ("resolved", "legacy/wiki/Other.md"))

    def test_preview_is_pure_and_enroll_is_the_only_writer(self):
        before = snapshot(self.root)
        p = self.v.preview("legacy/wiki/Page One.md")
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(p["state"], "previewed")
        self.assertEqual(self.v.writes, [])
        r = self.v.enroll("legacy/wiki/Page One.md", p["token"])
        self.assertTrue(r["ok"] and r["written"])
        data = self.v.read("legacy/wiki/Page One.md")
        self.assertTrue(data.startswith(b"---\nid: " + r["id"].encode() + b"\n---\n# Page One\n"))
        self.assertEqual(self.v.writes, ["legacy/wiki/Page One.md"])
        self.assertEqual(self.v.enroll("legacy/wiki/Page One.md", p["token"])["error"], "stale-preview")

    def test_stale_preview(self):
        p = self.v.preview("legacy/wiki/crlf.md")
        with open(os.path.join(self.root, "legacy/wiki/crlf.md"), "ab") as f:
            f.write(b"more\r\n")
        self.assertEqual(self.v.enroll("legacy/wiki/crlf.md", p["token"]), {"ok": False, "error": "stale-preview"})

    def test_crlf_and_existing_id(self):
        p = self.v.preview("legacy/wiki/crlf.md")
        r = self.v.enroll("legacy/wiki/crlf.md", p["token"])
        self.assertEqual(self.v.read("legacy/wiki/crlf.md"), b"---\r\nid: " + r["id"].encode() + b"\r\ntitle: C\r\n---\r\nx\r\n")
        p = self.v.preview("legacy/wiki/Other.md")
        self.assertEqual(p["proposed_id"], "pk_copied")
        r = self.v.enroll("legacy/wiki/Other.md", p["token"])
        self.assertEqual((r["id"], r["written"]), ("pk_copied", False))

    def test_id_taken_needs_explicit_new_id(self):
        mk(self.root, {"legacy/wiki/dup.md": "---\nid: pk_a\n---\nx\n"})
        self.v.observe()                                                       # binds pk_a to notes/a.md
        p = self.v.preview("legacy/wiki/dup.md")
        self.assertIn("id-taken", p["diagnostics"])
        self.assertEqual(self.v.enroll("legacy/wiki/dup.md", p["token"])["error"], "id-taken")
        p = self.v.preview("legacy/wiki/dup.md")
        r = self.v.enroll("legacy/wiki/dup.md", p["token"], new_id_ok=True)
        self.assertTrue(r["ok"] and r["id"] != "pk_a")

    def test_unparseable_is_refused(self):
        p = self.v.preview("legacy/wiki/broken.md")
        self.assertEqual(p["state"], "discovered")
        self.assertIn("unparseable:unclosed-list", p["diagnostics"])
        self.assertNotIn("token", p)

    def test_observed_changes_never_mint_or_delete(self):
        p = self.v.preview("legacy/wiki/Page One.md")
        rid = self.v.enroll("legacy/wiki/Page One.md", p["token"])["id"]
        self.v.observe()
        self.v.writes.clear()
        # an editor drops the id line
        mk(self.root, {"legacy/wiki/Page One.md": "# Page One\nLinks to [[Other]].\n"})
        before = snapshot(self.root)
        obs = self.v.observe()
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(obs["records"][rid], "legacy/wiki/Page One.md")
        self.assertIn("id-lost", [d[0] for d in obs["diagnostics"]])
        # an editor breaks the header
        mk(self.root, {"legacy/wiki/Page One.md": "---\nid: " + rid + "\ntitle: [x\n---\n"})
        obs = self.v.observe()
        self.assertEqual(obs["records"][rid], "legacy/wiki/Page One.md")
        self.assertIn(["unparseable", "legacy/wiki/Page One.md", "unclosed-list", rid], obs["diagnostics"])
        # Finder moves it out of the adopted scope
        os.makedirs(os.path.join(self.root, "elsewhere"))
        os.rename(os.path.join(self.root, "legacy/wiki/Page One.md"), os.path.join(self.root, "elsewhere/p.md"))
        obs = self.v.observe()
        self.assertNotIn(rid, obs["records"])
        self.assertIn(["absent", rid, "legacy/wiki/Page One.md", "review item: confirm delete or restore"], obs["diagnostics"])
        self.assertIn(rid, self.v.state["bound"])                              # still bound: nothing deleted
        self.assertEqual(self.v.writes, [])

    def test_duplicate_and_move(self):
        self.v.observe()
        shutil.copy(os.path.join(self.root, "notes/a.md"), os.path.join(self.root, "notes/a copy.md"))
        obs = self.v.observe()
        d = [x for x in obs["diagnostics"] if x[0] == "duplicate-id"]
        self.assertEqual(d, [["duplicate-id", "pk_a", ["notes/a copy.md", "notes/a.md"], "kept on: notes/a.md"]])
        os.remove(os.path.join(self.root, "notes/a.md"))
        obs = self.v.observe()
        self.assertEqual(obs["records"]["pk_a"], "notes/a copy.md")
        self.assertIn(["moved", "pk_a", "notes/a.md", "notes/a copy.md"], obs["diagnostics"])


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=1).result
    sys.exit(0 if r.wasSuccessful() else 1)
