"""R27 (membership from bytes) and R26 (arrive, naming): the repros now behave, plus edge cases.
Where a test is named `*_staged_fails`, it shows the staged rule failing and the amendment (F-number) fixing it.
    python3 -B test_records10.py
"""
import json
import random
import sys
import unittest

import links10 as L
import records10 as R

B = lambda s: s.encode()        # noqa: E731


def rec(t, i, body="", extra=""):
    return B(f"---\ntype: {t}\nid: {i}\n{extra}---\n{body}")


def V(**files):
    v = R.init_files()
    v.update({k.replace("__", "/").replace("_SP_", " "): (B(x) if isinstance(x, str) else x) for k, x in files.items()})
    return v


def with_files(base, files):
    v = dict(base)
    v.update({k: (B(x) if isinstance(x, str) else x) for k, x in files.items()})
    return v


def kinds(files, staged=False):
    return {p: e["kind"] for p, e in R.Snap(files, staged).entries.items()}


def run(files, **kw):
    plan = R.arrivals(files, **kw)
    return plan, R.apply(files, plan["writes"])


# ======================================================================== R27
class Membership(unittest.TestCase):
    def test_sol3a_fixed_bytes_decide_on_every_copy(self):
        v = with_files(R.init_files(), {"legacy/example.md": rec("note", "pk_legacyexample00001", "Text.\n")})
        self.assertEqual(kinds(v)["legacy/example.md"], "record")
        lying = with_files(v, {".plainkeep/engine/state.json": B(json.dumps({"bound": {}}))})
        self.assertEqual(kinds(lying)["legacy/example.md"], "record")     # device state is never read
        self.assertEqual(kinds(dict(v))["legacy/example.md"], "record")   # a fresh copy agrees

    def test_adopted_with_id_but_no_type_enrolls_by_writing_type(self):
        v = with_files(R.init_files(), {"legacy/old.md": B("---\nid: pk_old00000000000000001\n---\nOld.\n")})
        self.assertEqual(kinds(v)["legacy/old.md"], "candidate")
        prev = R.batch_preview(v, ["legacy/old.md"], "note")
        self.assertEqual(prev[0]["keys"], [("type", "note"), ("id", "pk_old00000000000000001")])   # id kept (D28)
        w, stale = R.batch_enroll(v, prev)
        v2 = R.apply(v, w)
        self.assertEqual((kinds(v2)["legacy/old.md"], stale), ("record", []))
        self.assertTrue(v2["legacy/old.md"].endswith(b"id: pk_old00000000000000001\n---\nOld.\n"))
        changed = R.apply(v, {"legacy/old.md": v["legacy/old.md"] + b"edit\n"})
        self.assertEqual(R.batch_enroll(changed, prev), ({}, ["legacy/old.md"]))             # stale-preview

    def test_sol3b_fixed_occupied_folder_refused_until_batch(self):
        v = with_files(R.init_files(), {
            "plainkeep/vault.md": B("---\ntype: vault\nid: pk_v\nadopted: [\"recipes/**\"]\n---\n"),
            "recipes/soup.md": B("Soup. See [[bread]].\n"), "recipes/bread.md": rec("note", "pk_bread")})
        v["types/recipe.md"] = R.contract_file("recipe", "recipes")          # hand-written: no status = draft
        s = R.Snap(v)
        self.assertEqual(s.location("recipes/soup.md"), "adopted")           # a draft claims nothing
        a = R.activate(v, "recipe")
        self.assertEqual((a["ok"], a["code"], a["occupants"]), (False, "collection-occupied",
                                                                 ["recipes/bread.md", "recipes/soup.md"]))
        self.assertEqual(R.Snap(v).location("recipes/soup.md"), "adopted")   # nothing changed under the reader
        blocked = [p for p in a["preview"] if "blocked" in p]
        self.assertEqual([p["path"] for p in blocked], ["recipes/bread.md"])  # a note record: retype or move first
        w, _ = R.batch_enroll(v, a["preview"])
        v2 = R.apply(v, w)
        v2 = R.apply(v2, {"notes/bread.md": v2["recipes/bread.md"], "recipes/bread.md": None})   # moved out
        a2 = R.activate(v2, "recipe")
        self.assertTrue(a2["ok"])
        v3 = R.apply(v2, a2["writes"])
        self.assertIn(b"status: active", v3["types/recipe.md"])
        s3 = R.Snap(v3)
        self.assertEqual((s3.location("recipes/soup.md"), s3.entries["recipes/soup.md"]["type"]), ("collection", "recipe"))

    def test_F3_activation_must_be_a_byte_not_a_pure_occupancy_test(self):
        """Without a byte, 'active' must be recomputed as 'the folder holds only its records'. Then one
        Cmd+N in the collection deactivates the type on every copy, and nobody ever enrolls the file."""
        v = with_files(R.init_files(), {"notes/Untitled.md": B("Kitchen plan\n")})
        pure = R.activate(v, "note")                       # the occupancy test, run as a pure rule
        self.assertFalse(pure["ok"])                       # -> `note` would lose its folder
        self.assertEqual(pure["occupants"], ["notes/Untitled.md"])
        plan, v2 = run(v)                                  # with the byte: the file is an arrival
        self.assertEqual([e["new_path"] for e in plan["enroll"]], ["notes/kitchen-plan.md"])

    def test_F1_membership_must_not_depend_on_another_file_staged_fails(self):
        v = with_files(R.init_files(), {"types/meeting.md": R.contract_file("meeting", "meetings", status="active"),
                                        "meetings/weekly-sync.md": rec("meeting", "pk_m1"),
                                        "notes/a.md": rec("note", "pk_a", "See [[weekly-sync]].\n")})
        gone = R.apply(v, {"types/meeting.md": None})      # Finder delete, or a sync that delivers types/ last
        self.assertEqual(kinds(gone, staged=True)["meetings/weekly-sync.md"], "candidate")   # silently de-recorded
        inv = R.Snap(gone, staged=True).inventory()
        self.assertEqual(L.resolve_wikilink("notes/a.md", "weekly-sync", inv)["status"], "missing")
        self.assertEqual(kinds(gone)["meetings/weekly-sync.md"], "record")                   # F1
        self.assertIn(("type-absent", "meetings/weekly-sync.md", "meeting"), R.diagnose(gone))
        fresh = {p: d for p, d in v.items() if not p.startswith("types/")}                    # sync order
        self.assertEqual(sum(e["kind"] == "record" for e in R.Snap(fresh, True).entries.values()), 1)   # Home only
        self.assertEqual(sum(e["kind"] == "record" for e in R.Snap(fresh).entries.values()), 3)

    def test_F12_adding_a_contract_must_show_files_elsewhere_that_name_it(self):
        v0 = with_files(R.init_files(), {"legacy/standup.md": rec("meeting", "m-2019-04-01", "Old tool export.\n")})
        self.assertEqual(kinds(v0, staged=True)["legacy/standup.md"], "candidate")
        v = with_files(v0, {"types/meeting.md": R.contract_file("meeting", "meetings")})
        a = R.activate(v, "meeting", staged=True)
        self.assertTrue(a["ok"])                                             # meetings/ is empty: no occupants
        self.assertEqual(kinds(v, staged=True)["legacy/standup.md"], "record")    # staged: flipped silently, outside the check
        self.assertEqual(kinds(v)["legacy/standup.md"], "record")                 # F1: it already was one
        self.assertEqual(a["elsewhere"], ["legacy/standup.md"])                   # F12: and the preview says so

    def test_F2_duplicate_id_keeper_is_chosen_from_bytes(self):
        v = with_files(R.init_files(), {"notes/setup.md": rec("note", "pk_s", "Setup.\n", "created: 2026-01-02\n")})
        v["notes/setup copy.md"] = v["notes/setup.md"]                       # Finder: Duplicate
        v["notes/setup 1.md"] = v["notes/setup.md"]                          # Obsidian: Make a copy
        keepers = set()
        for seed in range(5):                                                # any order, any device
            items = list(v.items())
            random.Random(seed).shuffle(items)
            g = R.duplicates(R.Snap(dict(items)))
            keepers.add((g[0]["keeper"], g[0]["why"]))
        self.assertEqual(keepers, {("notes/setup.md", "computed-path")})
        self.assertEqual(R.resolve_duplicate(v, "pk_s", confirm=False), {})  # a review item: nothing without consent
        w = R.resolve_duplicate(v, "pk_s", confirm=True)
        self.assertEqual(sorted(w), ["notes/setup 1.md", "notes/setup copy.md"])
        self.assertEqual([d for d in R.diagnose(R.apply(v, w)) if d[0] == "duplicate-id"], [])
        same = {"notes/a-1.md": v["notes/setup.md"], "notes/a.md": v["notes/setup.md"]}   # bytes cannot tell
        ks = {R.duplicates(R.Snap(with_files(R.init_files(), dict(sorted(same.items(), reverse=r)))))[0]["keeper"]
              for r in (False, True)}
        self.assertEqual(ks, {"notes/a-1.md"})                               # still one answer on every device

    def test_template_with_an_id(self):
        tmpl = rec("note", "pk_tmpl", "## Summary\n", "created: 2026-01-01\n")
        v = with_files(R.init_files(), {"templates/note.md": tmpl,
                                        "notes/a.md": tmpl.replace(b"2026-01-01", b"2026-11-20"),
                                        "notes/b.md": tmpl.replace(b"2026-01-01", b"2026-11-21")})
        g = R.duplicates(R.Snap(v))
        self.assertEqual((g[0]["paths"], g[0]["keeper"], g[0]["why"]),
                         (["notes/a.md", "notes/b.md", "templates/note.md"], "notes/a.md", "earliest-created"))
        self.assertIn(("misplaced", "templates/note.md", "notes/note.md"), R.diagnose(v))
        # obsidian profile (F14): the host's template folder is unmanaged, so the template is no record
        v2 = with_files(v, {"plainkeep/vault.md": B("---\ntype: vault\nid: pk_v\nunmanaged: [\"templates/**\"]\n---\n")})
        self.assertEqual(kinds(v2)["templates/note.md"], "unmanaged")
        self.assertEqual(R.duplicates(R.Snap(v2))[0]["paths"], ["notes/a.md", "notes/b.md"])
        # a template inserted into a NEW note before it has a type: never auto-enrolled with a taken id
        v3 = with_files(v, {"Untitled.md": B("---\nid: pk_tmpl\n---\nText.\n")})
        self.assertIn(("Untitled.md", "id-taken"), R.arrivals(v3)["hold"])

    def test_copied_from_another_vault_with_its_id(self):
        v = with_files(R.init_files(), {"Garden.md": rec("note", "pk_other_vault_0001", "# Garden\n"),
                                        "Recipe.md": rec("recipe", "pk_other_vault_0002", "# Soup\n")})
        k = kinds(v)
        self.assertEqual((k["Garden.md"], k["Recipe.md"]), ("record", "record"))   # it says what it is
        plan = R.arrivals(v)
        self.assertEqual(plan["enroll"], [])                                       # not an arrival: it has an id
        d = R.diagnose(v)
        self.assertIn(("misplaced", "Garden.md", "notes/Garden.md"), d)            # a move is proposed, not made
        self.assertIn(("type-absent", "Recipe.md", "recipe"), d)


# ======================================================================== R26
class Arrive(unittest.TestCase):
    def test_sol1_fixed_cmd_n_and_agent_files_become_records(self):
        v = with_files(R.init_files(), {"Untitled.md": B(""), "Untitled 3.md": B("buy milk and eggs\n"),
                                        "notes/kitchen-plan.md": B("# Kitchen plan\n\nAn agent wrote this.\n"),
                                        "notes/agent.md": B("---\ntitle: Agent note\n---\nBody.\n")})
        plan, v2 = run(v)
        moved = {e["path"]: e["new_path"] for e in plan["enroll"]}
        self.assertEqual(moved, {"Untitled 3.md": "notes/buy-milk-and-eggs.md",
                                 "notes/kitchen-plan.md": "notes/kitchen-plan.md", "notes/agent.md": "notes/agent.md"})
        self.assertIn(("Untitled.md", "empty"), plan["hold"])                      # nothing acts on an empty file
        k = kinds(v2)
        for p in moved.values():
            self.assertEqual(k[p], "record")
        self.assertTrue(v2["notes/kitchen-plan.md"].endswith(b"---\n# Kitchen plan\n\nAn agent wrote this.\n"))
        self.assertIn(b"title: Agent note", v2["notes/agent.md"])                  # every byte kept
        self.assertEqual(R.arrivals(v2)["enroll"], [])                             # idempotent

    def test_F7_title_from_the_file_name_staged_fails(self):
        """Cmd+N, then the inline title is typed: Obsidian renames Untitled.md to `Kitchen plan.md`."""
        v = with_files(R.init_files(), {"Kitchen plan.md": B("Cupboards along the north wall.\n")})
        st = R.arrivals(v, staged=True)["enroll"][0]
        self.assertEqual((st["new_path"], st["title"]), ("notes/cupboards-along-the-north-wall.md",
                                                         "Cupboards along the north wall."))   # the title is lost
        am = R.arrivals(v)["enroll"][0]
        self.assertEqual((am["new_path"], am["title"], am["title_from"]), ("notes/kitchen-plan.md", "Kitchen plan", "file-name"))
        out = R.apply(v, R.arrivals(v)["writes"])["notes/kitchen-plan.md"]
        self.assertIn(b"title: Kitchen plan\n", out)
        self.assertIn(b"aliases: [Kitchen plan]\n", out)

    def test_F11_click_to_create_link_follows_the_rename_staged_fails(self):
        """Home links [[Kitchen plan]] (a page not written yet); clicking it creates `Kitchen plan.md`."""
        base = with_files(R.init_files(), {"Home.md": rec("hub", "pk_home", "# Home\n- [[Kitchen plan]]\n- `[[Kitchen plan]]`\n")})
        v = with_files(base, {"Kitchen plan.md": B("Cupboards.\n")})
        for staged, want in ((True, "missing"), (False, "resolved")):
            plan = R.arrivals(v, staged=staged)
            v2 = R.apply(v, plan["writes"])
            s = R.Snap(v2)
            o = L.occurrences("Home.md", s.entries["Home.md"]["parsed"]["header"], s.entries["Home.md"]["parsed"]["body"], s.inventory())
            self.assertEqual(o[0]["status"], want, staged)
        self.assertEqual(plan["enroll"][0]["rewrote"], [])          # the copy in a code span blocks a blind rewrite
        self.assertEqual(o[0]["warnings"], ["stale-link"])          # ... and the alias carries the link
        v = with_files(R.init_files(), {"Home.md": rec("hub", "pk_home", "# Home\n- [[Kitchen plan]] and [[Kitchen plan#Budget|money]]\n"),
                                        "Kitchen plan.md": B("Cupboards.\n")})
        v2 = R.apply(v, R.arrivals(v)["writes"])
        self.assertIn(b"[[kitchen-plan|Kitchen plan]] and [[kitchen-plan#Budget|money]]", v2["Home.md"])

    def test_naming_collisions_and_case(self):
        v = with_files(R.init_files(), {"notes/groceries.md": rec("note", "pk_g"), "notes/kitchen-plan.md": rec("note", "pk_k"),
                                        "Untitled.md": B("# Groceries\n"), "Untitled 1.md": B("# Groceries\n\nmore\n"),
                                        "Untitled 2.md": B("# groceries\n\nother\n")})
        plan = R.arrivals(v)
        self.assertEqual(sorted(e["new_path"] for e in plan["enroll"]),
                         ["notes/groceries-2.md", "notes/groceries-3.md", "notes/groceries-4.md"])
        # case-only: a valid but non-folded name that collides by key
        v = with_files(R.init_files(), {"notes/kitchen-plan.md": rec("note", "pk_k"), "Kitchen-Plan.md": B("Other.\n")})
        st = R.arrivals(v, staged=True)
        v2 = R.apply(v, st["writes"])
        self.assertEqual(st["enroll"][0]["new_path"], "notes/Kitchen-Plan.md")      # staged keeps a valid slug ...
        r = L.resolve_wikilink("Home.md", "kitchen-plan", R.Snap(v2).inventory())
        self.assertEqual(r["status"], "ambiguous")                                  # ... two names, one key (one file on APFS)
        self.assertEqual(R.arrivals(v)["enroll"][0]["new_path"], "notes/kitchen-plan-2.md")   # F10
        # a valid slug that is taken in the inbox: staged has no rule
        v = with_files(R.init_files(), {"notes/setup.md": rec("note", "pk_s"), "setup.md": B("Root setup.\n")})
        self.assertIn(("setup.md", "path-taken"), R.arrivals(v, staged=True)["hold"])
        self.assertEqual(R.arrivals(v)["enroll"][0]["new_path"], "notes/setup-2.md")

    def test_F15_an_engine_chosen_name_never_breaks_an_adopted_wiki_staged_fails(self):
        v = with_files(R.init_files(), {"legacy/ideas.md": B("Old ideas.\n"), "legacy/index.md": B("See [[ideas]].\n"),
                                        "Untitled.md": B("# Ideas\n\nNew ones.\n")})
        before = L.resolve_wikilink("legacy/index.md", "ideas", R.Snap(v).inventory())
        self.assertEqual(before["target"], "legacy/ideas.md")
        for staged, path, status in ((True, "notes/ideas.md", "ambiguous"), (False, "notes/ideas-2.md", "resolved")):
            plan = R.arrivals(v, staged=staged)
            self.assertEqual(plan["enroll"][0]["new_path"], path)
            after = L.resolve_wikilink("legacy/index.md", "ideas", R.Snap(R.apply(v, plan["writes"])).inventory())
            self.assertEqual(after["status"], status, staged)

    def test_declared_type_kept_and_misplaced_reported(self):
        v = with_files(R.init_files(), {"notes/paper.md": B("---\ntype: source\n---\nA paper.\n")})
        plan, v2 = run(v)
        self.assertEqual((plan["enroll"][0]["type"], plan["enroll"][0]["new_path"]), ("source", "notes/paper.md"))
        self.assertIn(("misplaced", "notes/paper.md", "sources/2026/paper.md"), R.diagnose(v2))

    def test_template_path_and_created(self):
        v = with_files(R.init_files(), {"sources/Untitled.md": B("# Attention is all you need\n")})
        plan, v2 = run(v)
        self.assertEqual(plan["enroll"][0]["new_path"], "sources/2026/attention-is-all-you-need.md")
        self.assertIn(b"created: 2026-11-28\n", v2["sources/2026/attention-is-all-you-need.md"])
        v = with_files(R.init_files(), {"sources/2025/x.md": B("Old.\n"), "sources/misc/y.md": B("Odd.\n")})
        plan = R.arrivals(v)
        self.assertEqual([e["path"] for e in plan["enroll"]], ["sources/2025/x.md"])   # a folder the template makes
        self.assertIn(("sources/misc/y.md", "import-subfolder"), plan["hold"])

    def test_F4_two_devices_enroll_the_same_arrival(self):
        v = with_files(R.init_files(), {"Untitled.md": B("# Groceries\n")})
        a1, a2 = R.arrivals(dict(v), staged=True), R.arrivals(dict(v), staged=True)
        self.assertNotEqual(a1["writes"], a2["writes"])          # random ids: a sync conflict on the header
        b1, b2 = R.arrivals(dict(v)), R.arrivals(dict(v))
        self.assertEqual(b1["writes"], b2["writes"])             # derived ids: the same bytes, nothing to merge
        v2 = R.apply(v, b1["writes"])
        v3 = with_files(v2, {"Untitled.md": B("# Groceries\n")})  # the same template, the same placeholder, later
        b3 = R.arrivals(v3)["enroll"][0]
        self.assertNotEqual(b3["id"], b1["enroll"][0]["id"])     # the derived id is taken: the next n
        self.assertEqual(b3["new_path"], "notes/groceries-2.md")

    def test_settle_and_burst(self):
        v = with_files(R.init_files(), {"notes/a.md": B("A.\n")})
        self.assertIn(("notes/a.md", "settling"), R.arrivals(v, events={"notes/a.md": 9.5}, now=10.0)["hold"])
        self.assertEqual(len(R.arrivals(v, events={"notes/a.md": 5.0}, now=10.0)["enroll"]), 1)
        drop = {f"notes/Export {i}.md": B(f"# Page {i}\n") for i in range(6)}
        v = with_files(R.init_files(), drop)
        ev = {p: 1.0 + i * 0.1 for i, p in enumerate(drop)}
        plan = R.arrivals(v, events=ev, now=20.0)
        self.assertEqual((len(plan["enroll"]), sum(r == "burst-batch" for _, r in plan["hold"])), (0, 6))
        self.assertEqual(len(R.arrivals(v)["enroll"]), 0)                          # a cold scan sees the same burst
        ev_slow = {p: 1.0 + i * 60 for i, p in enumerate(drop)}                    # one at a time, a minute apart
        self.assertEqual(len(R.arrivals(v, events=ev_slow, now=1000.0)["enroll"]), 6)

    def test_moved_into_a_collection_vs_created_there(self):
        """A move is an arrival like a creation (the folder says what it is); links that reached the
        file under its old name follow it (F11), across scopes in path form (R28)."""
        base = with_files(R.init_files(), {"legacy/menu.md": B("Tonight: [[Grandma's Soup]].\n")})
        moved = with_files(base, {"notes/Grandma's Soup.md": B("Leeks, potatoes.\n")})
        created = with_files(base, {"notes/Grandma's Soup.md": B("Leeks, potatoes.\n")})
        legacy = with_files(base, {"legacy/Grandma's Soup.md": B("Leeks, potatoes.\n")})
        r0 = L.resolve_wikilink("legacy/menu.md", "Grandma's Soup", R.Snap(legacy).inventory())
        self.assertEqual(r0["target"], "legacy/Grandma's Soup.md")
        p1, p2 = R.arrivals(moved), R.arrivals(created)
        self.assertEqual(p1["writes"], p2["writes"])                       # bytes cannot tell them apart, and need not
        v2 = R.apply(moved, p1["writes"])
        self.assertIn(b"[[notes/grandmas-soup|Grandma's Soup]]", v2["legacy/menu.md"])
        r = L.resolve_wikilink("legacy/menu.md", "notes/grandmas-soup", R.Snap(v2).inventory())
        self.assertEqual(r["target"], "notes/grandmas-soup.md")
        st = R.apply(moved, R.arrivals(moved, staged=True)["writes"])
        self.assertEqual(L.resolve_wikilink("legacy/menu.md", "Grandma's Soup", R.Snap(st).inventory())["status"], "missing")

    def test_F5_root_convention_files_staged_fails(self):
        v = R.init_files(staged=True)
        v["AGENTS.md"] = B("# Agents\nRead the manual.\n")
        v["README.md"] = B("# My vault\n")
        st = R.arrivals(v, staged=True)
        self.assertEqual(sorted(e["new_path"] for e in st["enroll"]), ["notes/AGENTS.md", "notes/README.md"])
        v = R.init_files()
        v["AGENTS.md"] = B("# Agents\n")
        self.assertEqual((R.arrivals(v)["enroll"], kinds(v)["AGENTS.md"]), ([], "unmanaged"))

    def test_F9_folders_the_person_made_staged_fails(self):
        v = with_files(R.init_files(), {"Projects/Kitchen/plan.md": B("# Plan\n"), "notes/Old export/a.md": B("# A\n")})
        st = {e["path"]: e["new_path"] for e in R.arrivals(v, staged=True)["enroll"]}
        self.assertEqual(st, {"Projects/Kitchen/plan.md": "notes/plan.md", "notes/Old export/a.md": "notes/a.md"})
        hold = dict(R.arrivals(v)["hold"])
        self.assertEqual((hold["Projects/Kitchen/plan.md"], hold["notes/Old export/a.md"]), ("stray-new", "import-subfolder"))
        cfg = with_files(v, {".obsidian/app.json": B(json.dumps({"newFileLocation": "folder", "newFileFolderPath": "Capture"})),
                             "Capture/Untitled.md": B("# Call the plumber\n")})
        e = {x["path"]: x["new_path"] for x in R.arrivals(cfg)["enroll"]}
        self.assertEqual(e, {"Capture/Untitled.md": "notes/call-the-plumber.md"})   # the host's new-note folder
        cur = with_files(v, {".obsidian/app.json": B(json.dumps({"newFileLocation": "current"}))})
        self.assertIn(("Projects/Kitchen/plan.md", "stray-new"), R.arrivals(cur)["hold"])

    def test_F8_plugin_files_staged_fails(self):
        draw = B("---\nexcalidraw-plugin: parsed\n---\n# Excalidraw Data\n## Text Elements\nbox\n")
        v = with_files(R.init_files(), {"Drawing 2026-11-28 10.15.42.excalidraw.md": draw,
                                        "Drawing 2026-11-28 10.16.07.excalidraw.md": draw})
        st = sorted(e["new_path"] for e in R.arrivals(v, staged=True)["enroll"])
        self.assertEqual(st, ["notes/excalidraw-data-2.md", "notes/excalidraw-data.md"])     # drawings as notes
        self.assertEqual(sorted(r for _, r in R.arrivals(v)["hold"]), ["host-file", "host-file"])
        v["types/drawing.md"] = R.contract_file("drawing", "drawings", suffixes=["excalidraw"], status="active")
        am = sorted(e["new_path"] for e in R.arrivals(v)["enroll"])
        self.assertEqual(am, ["drawings/drawing-2026-11-28-10-15-42.excalidraw.md",
                              "drawings/drawing-2026-11-28-10-16-07.excalidraw.md"])
        v2 = with_files(R.init_files(), {"Meeting 10.15.md": B("Notes.\n")})          # a dot is not a suffix
        self.assertEqual(R.arrivals(v2)["enroll"][0]["new_path"], "notes/meeting-10-15.md")


class ZeroNineGlobs(unittest.TestCase):
    def test_glob_vectors_on_the_new_location_rule(self):
        """The 48 0.9 glob vectors (v09/kit/vectors/globs.json): adopted/unmanaged/stray/reserved unchanged."""
        import os
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "v09", "kit", "vectors", "globs.json")) as f:
            vecs = json.load(f)
        for v in vecs:
            man = B("---\ntype: vault\nid: pk_v\nadopted: " + json.dumps(v["adopted"]) + "\nunmanaged: "
                    + json.dumps(v["unmanaged"]) + "\n---\n")
            s = R.Snap({R.VAULT: man})
            p = v["path"]
            if p.startswith("plainkeep/") or any(c.startswith(".") for c in p.split("/")):
                got = "reserved"
            else:
                got = {"root": "stray", "folder": "stray"}.get(s.location(p), s.location(p))
            self.assertEqual(got, v["expect"], p)


class Fold(unittest.TestCase):
    def test_F6_fold_vectors(self):
        cases = {"Grandma's Soup": "grandmas-soup", "C# tips": "c-tips", "50% off": "50-off",
                 "Ärger über Straße": "ärger-über-straße", "日本語メモ": "日本語メモ", "🚀 Launch!": "launch",
                 "???": "untitled", "Café": "café", "  -- a -- b --  ": "a-b", "メモ・ノート": "メモ・ノート",
                 "Kitchen plan": "kitchen-plan", "İstanbul": "i̇stanbul", "CON": "con"}
        for t, want in cases.items():
            self.assertEqual(R.fold_slug(t), want, t)
        for t in cases:
            if t != "CON":
                self.assertTrue(R.valid_slug(R.fold_slug(t)), t)
        self.assertFalse(R.valid_slug("con"))
        long = R.fold_slug("This is the first line of a long paragraph that someone typed without a heading at all")
        self.assertLessEqual(len(long), 60)
        self.assertTrue(R.valid_slug(long) and not long.endswith("-"))
        v = with_files(R.init_files(), {"Untitled.md": B("CON\n")})
        self.assertEqual(R.arrivals(v)["enroll"][0]["new_path"], "notes/con-2.md")


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=1).result
    sys.exit(0 if r.wasSuccessful() else 1)
