"""R28: resolution never prefers. Sol 4 fixed, the tracker's reports, the forms the engine writes, and the
0.9 kit vectors and generated corpus re-run on the new resolver with every changed outcome classified.
    python3 -B test_links10.py
"""
import collections
import json
import os
import random
import sys
import unittest

import links10 as L

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "v09"))
import gen_links       # noqa: E402
import links_a as L09  # noqa: E402

REPORT = {}


def rec(p, i, scope="", aliases=()):
    return {"path": p, "kind": "record", "id": i, "scope": scope, "aliases": list(aliases), "headings": [], "blocks": []}


def unen(p, scope):
    return {"path": p, "kind": "unenrolled", "id": None, "scope": scope, "aliases": [], "headings": [], "blocks": []}


def docs(inv, bodies):
    by = {e["path"]: e for e in inv}
    return {p: (by[p].get("id"), [], b) for p, b in bodies.items()}


class Resolution(unittest.TestCase):
    INV = [rec("notes/setup.md", "pk_n"), rec("legacy/guide.md", "pk_g", "legacy")]

    def test_sol4_fixed_new_sibling_makes_it_ambiguous_and_says_so(self):
        t = L.Tracker()
        self.assertEqual(t.observe(docs(self.INV, {"legacy/guide.md": "Read [[setup]]."}), self.INV), [])
        inv2 = self.INV + [unen("legacy/setup.md", "legacy")]
        r = L.resolve_wikilink("legacy/guide.md", "setup", inv2)
        self.assertEqual((r["status"], r["candidates"]), ("ambiguous", ["legacy/setup.md", "notes/setup.md"]))
        rep = t.observe(docs(inv2, {"legacy/guide.md": "Read [[setup]]."}), inv2)
        self.assertEqual(rep, [{"code": "became-ambiguous", "source": "legacy/guide.md", "text": "setup",
                                "old": "notes/setup.md", "candidates": ["legacy/setup.md", "notes/setup.md"],
                                "repair": "[[notes/setup]]"}])
        fixed = L.resolve_wikilink("legacy/guide.md", "notes/setup", inv2)
        self.assertEqual(fixed["target"], "notes/setup.md")

    def test_reverse_direction_a_vault_note_cannot_take_an_adopted_wikis_link(self):
        inv = [rec("legacy/guide.md", "pk_g", "legacy"), rec("legacy/setup.md", "pk_l", "legacy")]
        t = L.Tracker()
        t.observe(docs(inv, {"legacy/guide.md": "[[setup]]"}), inv)
        inv2 = inv + [rec("notes/setup.md", "pk_n")]
        rep = t.observe(docs(inv2, {"legacy/guide.md": "[[setup]]"}), inv2)
        self.assertEqual((rep[0]["code"], rep[0]["old"], rep[0]["repair"]),
                         ("became-ambiguous", "legacy/setup.md", "[[legacy/setup]]"))
        r09 = L09.resolve_wikilink("legacy/guide.md", "setup", inv2)
        self.assertEqual(r09["target"], "legacy/setup.md")        # 0.9 kept it (own scope first): R28 gives this up

    def test_retargeted_by_an_out_of_band_rename(self):
        inv = [rec("notes/setup.md", "pk_n"), rec("notes/home-lab.md", "pk_h")]
        t = L.Tracker()
        t.observe(docs(inv, {"notes/home-lab.md": "[[setup]]"}), inv)
        inv2 = [rec("notes/setup-old.md", "pk_n"), rec("notes/install.md", "pk_i", aliases=["setup"]),
                rec("notes/home-lab.md", "pk_h")]                   # Finder rename; another note had the alias
        rep = t.observe(docs(inv2, {"notes/home-lab.md": "[[setup]]"}), inv2)
        self.assertEqual((rep[0]["code"], rep[0]["old"], rep[0]["new"], rep[0]["repair"]),
                         ("retargeted", "notes/setup.md", "notes/install.md", "[[notes/setup-old]]"))
        self.assertEqual(t.observe(docs(inv2, {"notes/home-lab.md": "[[setup]]"}), inv2), [])   # reported once

    def test_no_precedence_and_no_shadow_warning(self):
        inv = [rec("notes/setup.md", "pk_n"), rec("docs/infra/setup.md", "pk_d", "docs/infra"),
               rec("notes/a.md", "pk_a"), rec("docs/infra/b.md", "pk_b", "docs/infra")]
        r = L.resolve_wikilink("notes/a.md", "setup", inv)
        self.assertEqual((r["status"], r["warnings"]), ("resolved", []))
        self.assertEqual(L09.resolve_wikilink("notes/a.md", "setup", inv)["warnings"], ["shadows-folder-scoped"])
        self.assertEqual(L.resolve_wikilink("docs/infra/b.md", "setup", inv)["status"], "ambiguous")
        only = [rec("docs/infra/setup.md", "pk_d", "docs/infra"), rec("notes/a.md", "pk_a")]
        r = L.resolve_wikilink("notes/a.md", "setup", only)
        self.assertEqual((r["status"], r["reason"], r["candidates"]), ("missing", "needs-path", ["docs/infra/setup.md"]))

    def test_forms_the_engine_writes(self):
        inv = [rec("notes/setup.md", "pk_n"), rec("notes/a.md", "pk_a"), rec("legacy/guide.md", "pk_g", "legacy"),
               rec("archive/notes/setup.md", "pk_x")]
        self.assertEqual(L.link_text("legacy/guide.md", "notes/setup.md", inv), "/notes/setup")   # suffix is ambiguous
        inv = inv[:3]
        self.assertEqual(L.link_text("legacy/guide.md", "notes/setup.md", inv), "notes/setup")   # crosses scopes
        self.assertEqual(L.link_text("notes/a.md", "notes/setup.md", inv), "setup")              # same scope
        inv.append(unen("legacy/setup.md", "legacy"))
        self.assertEqual(L.link_text("legacy/guide.md", "legacy/setup.md", inv), "legacy/setup")  # bare is ambiguous

    def test_draft_links_are_quiet(self):
        inv = [rec("notes/a.md", "pk_a")]
        t = L.Tracker()
        self.assertEqual(t.observe(docs(inv, {"notes/a.md": "[[kitchen-plan]]"}), inv), [])
        inv2 = inv + [rec("notes/kitchen-plan.md", "pk_k")]
        self.assertEqual(t.observe(docs(inv2, {"notes/a.md": "[[kitchen-plan]]"}), inv2), [])    # missing -> resolved


def classify_change(source, text, inv, old, new):
    """Why a 0.9 outcome changed under R28. Anything not explained here is a regression."""
    if old["status"] == new["status"] == "resolved" and old["target"] == new["target"] \
            and "shadows-folder-scoped" in old["warnings"] and "shadows-folder-scoped" not in new["warnings"] \
            and dict(old, warnings=[]) == dict(new, warnings=[]) | {"warnings": []}:
        return "shadow-warning-dropped"
    if old["status"] == "resolved" and new["status"] == "ambiguous":
        src = next((e for e in inv if e["path"] == source), None)
        if src and src.get("scope") and old["target"] in new["candidates"]:
            return "own-scope-now-ambiguous-with-vault"
    if old["status"] == new["status"] == "ambiguous" and set(old["candidates"]) < set(new["candidates"]) \
            and dict(old, candidates=[]) == dict(new, candidates=[]):
        return "ambiguous-gains-vault-candidates"
    return "UNEXPLAINED"


def cmp(old, new, source, inv, text, counter, examples):
    if old == new:
        counter["same"] += 1
        return
    why = classify_change(source, text, inv, old, new)
    counter[why] += 1
    if len(examples[why]) < 2:
        examples[why].append({"source": source, "text": text, "old": [old["status"], old["target"], old["warnings"]],
                              "new": [new["status"], new["target"], new["candidates"]]})


class ZeroNineVectors(unittest.TestCase):
    def test_kit_link_vectors(self):
        with open(os.path.join(HERE, "v09", "kit", "vectors", "links.json"), encoding="utf-8") as f:
            vec = json.load(f)
        c, ex = collections.Counter(), collections.defaultdict(list)
        for v in vec["destination"]:
            if "wikilink" in v:
                cmp(v["expect"], L.resolve_wikilink(v["source"], v["wikilink"], v["inventory"]), v["source"],
                    v["inventory"], v["wikilink"], c, ex)
            else:
                self.assertEqual(L09.resolve_markdown(v["source"], v["markdown"], v["inventory"]), v["expect"])
                c["markdown-same"] += 1
        docs_changed = 0
        for v in vec["document"]:
            got = L.occurrences(v["source"], v["header"], v["body"], v["inventory"])
            self.assertEqual(len(got), len(v["expect"]))
            changed = False
            for o, n in zip(v["expect"], got):
                if o != n:
                    changed = True
                cmp(o, n, v["source"], v["inventory"], o["text"], c, ex)
            docs_changed += changed
        c["documents-changed"] = docs_changed
        c["documents"] = len(vec["document"])
        REPORT["kit"] = (dict(c), {k: v for k, v in ex.items()})
        self.assertEqual(c["UNEXPLAINED"], 0, ex["UNEXPLAINED"])

    def test_generated_corpus(self):
        r = random.Random(7)
        c, ex = collections.Counter(), collections.defaultdict(list)
        for _ in range(4000):
            k = gen_links.case(r)
            a = L09.occurrences(k["source"], k["header"], k["body"], k["inventory"])
            b = L.occurrences(k["source"], k["header"], k["body"], k["inventory"])
            self.assertEqual(len(a), len(b))
            for o, n in zip(a, b):
                cmp(o, n, k["source"], k["inventory"], o["text"], c, ex)
        for _ in range(6000):
            k = gen_links.dest_case(r)
            if "wikilink" in k:
                cmp(L09.resolve_wikilink(k["source"], k["wikilink"], k["inventory"]),
                    L.resolve_wikilink(k["source"], k["wikilink"], k["inventory"]), k["source"], k["inventory"],
                    k["wikilink"], c, ex)
        REPORT["generated"] = (dict(c), {})
        self.assertEqual(c["UNEXPLAINED"], 0, ex["UNEXPLAINED"])


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=1).result
    for k, (c, ex) in REPORT.items():
        print(k, json.dumps(c, sort_keys=True))
        for why, e in ex.items():
            print("  e.g.", why, json.dumps(e[0], ensure_ascii=False))
    sys.exit(0 if r.wasSuccessful() else 1)
