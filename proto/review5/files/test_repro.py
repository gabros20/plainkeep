"""Round 5 reproductions on the COPIED 0.9 code (v09/, byte-identical to proto/review4/files and
proto/library). Every test asserts that the reviewer's failure IS present.   python3 -B test_repro.py

  Sol 3a  enrollment of a file that already has an id writes no byte; a fresh copy sees it unenrolled
  Sol 3b  a valid contract claiming an occupied folder silently changes an adopted file's status
  Sol 4   a bare [[setup]] in an adopted file is silently redirected by a newly discovered sibling
  Sol 1   a new untyped .md (Cmd+N, an agent) is a stray / an id-less record with no way in; and a plan
          is blocked by an unrelated broken body link (the Typed gate as 0.9 §14 states it)
"""
import os
import shutil
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "v09"))
sys.path.insert(0, os.path.join(HERE, "v09", "library"))
import adopt as A09        # noqa: E402
import links_a as L09      # noqa: E402
import check as CHK09      # noqa: E402
import catalog as CAT09    # noqa: E402

from common import scratch, mk, copy_tree  # noqa: E402

COUNTS = {}


def count(name):
    COUNTS[name] = COUNTS.get(name, 0) + 1


class Sol3a(unittest.TestCase):
    """Enrollment is device state: zero bytes written, and a fresh copy disagrees."""

    def test_enroll_existing_id_writes_nothing_and_fresh_copy_disagrees(self):
        man = {"collections": {"notes": "vault"}, "adopted": ["legacy/**"], "unmanaged": []}
        root = scratch("sol3a")
        mk(root, {"legacy/example.md": "---\ntype: note\nid: pk_legacyexample00001\ntitle: Example\n---\nText.\n",
                  "notes/a.md": "---\ntype: note\nid: pk_notea000000000001\n---\nA.\n"})
        v = A09.Vault(root, man)
        v.observe()
        pre = v.preview("legacy/example.md")
        res = v.enroll("legacy/example.md", pre["token"])
        self.assertTrue(res["ok"])
        self.assertFalse(res["written"])                  # zero Markdown bytes written
        self.assertEqual(v.writes, [])
        kinds = {e["path"]: e["kind"] for e in v.observe()["inventory"]}
        self.assertEqual(kinds["legacy/example.md"], "record")
        fresh = scratch("sol3a-fresh")
        copy_tree(root, fresh, skip_device_state=True)    # same Markdown + manifest, new device state
        kinds2 = {e["path"]: e["kind"] for e in A09.Vault(fresh, man).observe()["inventory"]}
        self.assertEqual(kinds2["legacy/example.md"], "unenrolled")   # the copies disagree
        count("sol3a")


class Sol3b(unittest.TestCase):
    """A new contract claiming an occupied folder flips an adopted file to managed, silently."""

    def test_occupied_folder_claim(self):
        recipe = CAT09.T("recipe", "vault", "recipes", "{slug}", "A dish and how to make it.",
                         {"note": "a note about food that is not a recipe"}, "## Ingredients\n## Steps",
                         properties=["serves: number"])
        findings = [f for f in CHK09.check(CAT09.LIB + [recipe]) if "recipe" in f[1]]
        self.assertEqual(findings, [])                    # the checker accepts the contract
        before = {"collections": {"notes": "vault"}, "adopted": ["recipes/**"], "unmanaged": []}
        after = {"collections": {"notes": "vault", "recipes": "vault"}, "adopted": ["recipes/**"], "unmanaged": []}
        self.assertEqual(A09.classify("recipes/soup.md", before), ("adopted", []))
        kind, diags = A09.classify("recipes/soup.md", after)
        self.assertEqual(kind, "managed")                 # status changed under the reader
        self.assertEqual(diags, ["glob-ignored-reserved"])  # the only trace: a glob diagnostic
        root = scratch("sol3b")
        mk(root, {"recipes/soup.md": "Soup. See [[bread]].\n", "recipes/bread.md": "Bread.\n"})
        v = A09.Vault(root, before)
        v.observe()
        tok = v.preview("recipes/soup.md")["token"]
        self.assertTrue(v.enroll("recipes/soup.md", tok)["ok"])
        v.manifest = after
        obs = v.observe()
        soup_diags = [d for d in obs["diagnostics"] if "recipes/soup.md" in str(d)]
        self.assertTrue(all(d[0] == "glob-ignored-reserved" for d in soup_diags), soup_diags)
        self.assertEqual(v.state["bound"][next(i for i, b in v.state["bound"].items()
                                               if b["path"] == "recipes/soup.md")]["kind"], "adopted")
        # bread.md (never enrolled) was a linkable unenrolled name; now it is a managed file with no id
        inv = {e["path"]: e for e in obs["inventory"]}
        self.assertEqual((inv["recipes/bread.md"]["kind"], inv["recipes/bread.md"]["id"]), ("record", None))
        count("sol3b")


class Sol4(unittest.TestCase):
    """Own-scope-first (L4 step 5, D30): a new sibling silently takes an existing link."""

    INV = [{"path": "notes/setup.md", "kind": "record", "id": "pk_n", "scope": ""},
           {"path": "legacy/guide.md", "kind": "record", "id": "pk_g", "scope": "legacy"}]
    SIB = {"path": "legacy/setup.md", "kind": "unenrolled", "id": None, "scope": "legacy"}

    def test_inventory_level(self):
        r1 = L09.resolve_wikilink("legacy/guide.md", "setup", self.INV)
        self.assertEqual((r1["status"], r1["target"], r1["warnings"]), ("resolved", "notes/setup.md", []))
        r2 = L09.resolve_wikilink("legacy/guide.md", "setup", self.INV + [self.SIB])
        self.assertEqual((r2["status"], r2["target"]), ("resolved", "legacy/setup.md"))
        self.assertEqual(r2["warnings"], ["not-enrolled"])     # nothing says the link moved
        r3 = L09.resolve_wikilink("legacy/guide.md", "/notes/setup", self.INV + [self.SIB])
        self.assertEqual(r3["target"], "notes/setup.md")       # the exact form stays bound
        count("sol4")

    def test_vault_level(self):
        man = {"collections": {"notes": "vault"}, "adopted": ["legacy/**"], "unmanaged": []}
        root = scratch("sol4")
        mk(root, {"notes/setup.md": "---\ntype: note\nid: pk_setup0000000000001\n---\nSetup.\n",
                  "legacy/guide.md": "Read [[setup]] first.\n"})
        v = A09.Vault(root, man)
        o1 = v.observe()
        t1 = v.links(o1["inventory"])["legacy/guide.md"][0]
        mk(root, {"legacy/setup.md": "Old setup notes.\n"})      # discovered later (a sync, a copy-in)
        o2 = v.observe()
        t2 = v.links(o2["inventory"])["legacy/guide.md"][0]
        self.assertEqual(t1["target"], "notes/setup.md")
        self.assertEqual(t2["target"], "legacy/setup.md")
        self.assertFalse(any("guide" in str(d) or "retarget" in str(d) for d in o2["diagnostics"]))
        count("sol4")


class Sol1(unittest.TestCase):
    """The ordinary creation path has no way in, and an unrelated draft link blocks a plan."""

    MAN = {"collections": {"notes": "vault", "sources": "vault"}, "adopted": ["legacy/**"], "unmanaged": []}

    def test_new_files_have_no_way_in(self):
        root = scratch("sol1")
        mk(root, {"Untitled.md": "",                                   # Obsidian Cmd+N, default location: root
                  "Untitled 3.md": "Kitchen plan\n\nCupboards.\n",
                  "notes/kitchen-plan.md": "# Kitchen plan\n\nAn agent wrote this.\n",
                  "notes/agent.md": "---\ntitle: Agent note\n---\nBody.\n"})
        v = A09.Vault(root, self.MAN)
        obs = v.observe()
        inv = {e["path"]: e for e in obs["inventory"]}
        for p in ("Untitled.md", "Untitled 3.md"):
            self.assertEqual(A09.classify(p, self.MAN)[0], "stray")
            self.assertEqual(inv[p]["kind"], "unmanaged")
            self.assertIn(["stray-markdown", p], obs["diagnostics"])
            self.assertIn("not-adoptable", v.preview(p)["diagnostics"])
            count("sol1-stray")
        for p in ("notes/kitchen-plan.md", "notes/agent.md"):
            self.assertEqual((inv[p]["kind"], inv[p]["id"]), ("record", None))   # an id-less "record"
            self.assertIn("not-adoptable", v.preview(p)["diagnostics"])          # and no act can give it one
            count("sol1-no-id")
        self.assertTrue(any(d[0] == "unparseable" and d[1] == "notes/kitchen-plan.md" for d in obs["diagnostics"]))
        self.assertTrue(any(d[0] == "missing-id" and d[1] == "notes/agent.md" for d in obs["diagnostics"]))
        self.assertEqual(v.writes, [])

    def test_unrelated_broken_link_blocks_a_plan(self):
        before = {"notes/kitchen.md": ("pk_k", "Plan in [[Kitchen plan]] and [[cupboards]]."),   # draft links
                  "notes/cupboards.md": ("pk_c", "Cupboards.")}
        after = dict(before, **{"sources/2026/paper.md": ("pk_s", "A paper about [[cupboards]].")})
        self.assertEqual(gate09(before)["ok"], False)
        res = gate09(after)
        self.assertFalse(res["ok"])                                   # filing the source is refused
        self.assertEqual(res["faults"], [("notes/kitchen.md", "Kitchen plan", "missing")])
        count("sol1-gate")


def gate09(records):
    """0.9 §14 Typed: 'every link resolves and none is ambiguous'; Core r9 §4.4 validates a plan's RESULT
    against Typed conformance. records: path -> (id, body)."""
    inv = [{"path": p, "kind": "record", "id": i, "scope": ""} for p, (i, _) in records.items()]
    faults = []
    for p, (_, body) in sorted(records.items()):
        for o in L09.occurrences(p, [], body, inv):
            if o["status"] in ("missing", "ambiguous"):
                faults.append((p, o["text"], o["status"]))
    return {"ok": not faults, "faults": faults}


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=1).result
    print("reproduced:", dict(sorted(COUNTS.items())))
    sys.exit(0 if r.wasSuccessful() else 1)
