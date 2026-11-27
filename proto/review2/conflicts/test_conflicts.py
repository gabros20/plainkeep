"""Tests for D6. Part A reproduces Codex finding 6 against the PKF 0.5 model (old_sync.py);
part B tests the D6 model (conflicts.py); part C is the seeded randomized check."""
import hashlib
import itertools
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conflicts as C
import old_sync as OLD

OUT = "/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/review2-conf/results_conflicts.txt"
MEAS = []


def note(s):
    MEAS.append(s)
    print(s)


def h(b):
    return hashlib.sha256(b.encode()).hexdigest()


# ======================================================================= A. reproduction

class Reproduce(unittest.TestCase):
    B1, B2 = "Body sample 15451\n", "Body sample 43761\n"

    def test_a1_prefix_collision(self):
        self.assertEqual(h(self.B1)[:8], "997eec9e")
        self.assertEqual(h(self.B2)[:8], "997eec9e")
        self.assertNotEqual(h(self.B1), h(self.B2))
        note(f"A1 REPRODUCED sha256 prefixes: 15451 -> {h(self.B1)[:16]}..., 43761 -> {h(self.B2)[:16]}...  (8-hex both 997eec9e; "
             f"16-hex differ: {h(self.B1)[:16] != h(self.B2)[:16]})")

    def _three(self):
        third = next(f"Body sample {i}\n" for i in itertools.count() if h(f"Body sample {i}\n") > h(self.B2))
        reps = [OLD.Replica(n) for n in "abc"]
        for r, b in zip(reps, (self.B1, self.B2, third)):
            r.save("n", header={"id": "n"}, body=b)
        a = reps[0]
        a.pull(reps[1])
        a.pull(reps[2])
        return a, third

    def test_a2_three_values_two_files(self):
        a, third = self._three()
        vals = set(a.recs["n"].body.values())
        files = a.files()
        self.assertEqual(len(vals), 3)
        self.assertEqual(len(files), 2)  # main + ONE conflict copy: the other copy overwrote it
        names = [k for k in files if "--conflict-" in k]
        self.assertEqual(names, ["n--conflict-997eec9e"])
        note(f"A2 REPRODUCED 3 register values -> {len(files)} visible files ({sorted(files)}); one sibling body is invisible")
        # the new model, same three bodies
        reps = [C.Replica(n) for n in "abc"]
        for r, b in zip(reps, (self.B1, self.B2, third)):
            r.save("n", {"body": b})
        a2 = reps[0]
        a2.pull(reps[1])
        a2.pull(reps[2])
        f = a2.files()
        self.assertEqual(len(f), 3)
        self.assertEqual(len({k for k in f}), 3)
        note(f"A2 D6 model: same 3 bodies -> {len(f)} visible files {sorted(f)}")

    def test_a3_ordinary_save_drops_sibling(self):
        a, b = OLD.Replica("a"), OLD.Replica("b")
        a.save("n", header={"id": "n"}, body="base\n")
        b.pull(a)
        a.save("n", body="alpha\n")
        b.save("n", body="beta\n")
        a.pull(b)
        self.assertEqual(len(a.files()), 2)
        main = a.view("n")[1]
        a.save("n", body=main.replace("a", "A"))  # an ordinary typo fix of the displayed text
        self.assertEqual(len(a.files()), 1)
        lost = {"alpha\n", "beta\n"} - {main}
        self.assertTrue(lost)
        note("A3 REPRODUCED ordinary save of the main record silently dropped the sibling (old model: 2 files -> 1, text of the other version gone from the state)")
        a2, b2 = C.Replica("a"), C.Replica("b")
        a2.save("n", {"body": "base\n"})
        b2.pull(a2)
        a2.save("n", {"body": "alpha\n"})
        b2.save("n", {"body": "beta\n"})
        a2.pull(b2)
        self.assertEqual(len(a2.files()), 2)
        a2.save("n", {"body": a2.files()["n"]["body"].replace("a", "A")})
        self.assertEqual(len(a2.files()), 2)
        note("A3 D6 model: same save leaves 2 files (sibling survives)")

    def test_a4_mixed_seal_and_kind_in_old_model(self):
        # old model: every header key and the body are separate registers
        mixed_seal = mixed_kind = 0
        for i in range(200):
            a, b = OLD.Replica("a"), OLD.Replica("b")
            base = "## Content\ncaptured\n## Notes\nn0\n"
            seal0 = h("Content\ncaptured")
            a.save("n", header={"id": "n", "kind": "clip", "sha256": seal0}, body=base)
            b.pull(a)
            # a accepts a new capture (Content and seal change); b only edits the free Notes section
            a.save("n", header={"sha256": h(f"Content\ncap{i}")}, body=f"## Content\ncap{i}\n## Notes\nn0\n")
            b.save("n", body=f"## Content\ncaptured\n## Notes\nedited {i}\n")
            a.pull(b)
            body = a.view("n")[1]
            content = body.split("## Content\n")[1].split("\n## Notes")[0]
            if dict(a.view("n")[0])["sha256"] != h("Content\n" + content):
                mixed_seal += 1
        for i in range(50):
            a, b = OLD.Replica("a"), OLD.Replica("b")
            a.save("n", header={"id": "n", "kind": "task", "status": "open"})
            b.save("n", header={"id": "n", "kind": "clip", "url": "u"})
            a.pull(b)
            hd = dict(a.view("n")[0])
            if hd["kind"] == "task" and "url" in hd:
                mixed_kind += 1
        self.assertGreater(mixed_seal, 0)
        self.assertGreater(mixed_kind, 0)
        note(f"A4 REPRODUCED old model: shown body with the OTHER editor's seal in {mixed_seal}/200 concurrent pairs; "
             f"kind=task carrying clip's url in {mixed_kind}/50")


# ======================================================================= B. D6 model

class D6(unittest.TestCase):
    def test_b1_ids_16hex_and_extension_on_forced_collision(self):
        a = C.Replica("a")
        a.save("n", {"body": "x"})
        reps = [C.Replica(f"r{i}") for i in range(30)]
        for i, r in enumerate(reps):
            r.save("n", {"body": f"body {i}"})
        for r in reps:
            a.pull(r)
        sib = a.siblings("n", "body")
        self.assertEqual(len(sib), 31)  # 30 plus a's own 'x'
        self.assertTrue(all(len(s[0]) == 16 for s in sib))  # default: 16 hex
        # force collisions with a tiny prefix length
        a.plen = 1
        sib = a.siblings("n", "body")
        ids = [s[0] for s in sib]
        self.assertEqual(len(set(ids)), 31)
        self.assertTrue(any(len(i) > 1 for i in ids))                # extended where a prefix collided
        for sid, hh, _ in sib:                                       # minimal: one char shorter would collide (or be plen)
            if len(sid) > 1:
                self.assertTrue(any(o != hh and o.startswith(sid[:-1]) for _, o, _ in sib))
        names = [C.conflict_name("n", i) for i in ids]
        self.assertEqual(len(set(names)), 31)
        f = a.files()
        self.assertEqual(len(f), 31)                                  # 30 values -> 30 visible files, none hidden
        # the same ids on every copy, whatever the join order
        b = C.Replica("b")
        b.plen = 1
        for r in reversed(reps):
            b.pull(r)
        b.pull(a)
        self.assertEqual(sorted(a.files()), sorted(b.files()))
        # ambiguity is refused: a short seen id that two siblings share
        two = [s for s in sib if len(s[0]) > 1]
        short = two[0][1][:1]
        with self.assertRaises(C.AmbiguousSeen):
            a.resolve("n", "body", "final", [short])
        # all ids seen -> resolves
        a.resolve("n", "body", "final", ids)
        self.assertEqual(len(a.files()), 1)
        mx = max(len(i) for i in ids)
        note(f"B1 id extension: 31 siblings at plen=1 -> {len(set(ids))} unique ids, longest {mx} hex; all 31 copies visible, identical on both join orders")

    def test_b2_names_outside_slug_grammar(self):
        self.assertTrue(C.valid_slug("my-note"))
        self.assertFalse(C.valid_slug("my--conflict-0123456789abcdef"))
        self.assertFalse(C.valid_slug("a--b"))
        long = ("abcdefgh-" * 10)[:80]
        for slug in ("x", "my-note", long, "a" * 80, "a" * 62 + "-bc" * 3):
            if not C.valid_slug(slug):
                continue
            name = C.conflict_name(slug, "0123456789abcdef")
            self.assertLessEqual(len(name), 80)
            self.assertFalse(C.valid_slug(name), name)
            self.assertIn("--conflict-", name)
        # a slug cut at a hyphen must not produce "---conflict-"
        s = "a" * 60 + "-" + "b" * 19
        n = C.conflict_name(s, "0123456789abcdef")
        self.assertNotIn("---", n)
        note("B2 conflict names '<slug>--conflict-<16hex>' are never valid slugs (grammar: single hyphens); 80-char cut leaves no '---'")
        note("B2 SPEC GAP: PKF 0.5 §10.1 says 'letters, digits and hyphens', which ALLOWS '--'. D6's claim that the grammar forbids '--conflict-' is only true if §10.1 adds 'no two consecutive hyphens, none at either end'.")

    def test_b3_save_main_supersedes_only_what_it_was_made_from(self):
        a, b = C.Replica("a"), C.Replica("b")
        a.save("n", {"body": "base"})
        b.pull(a)
        a.save("n", {"body": "alpha"})
        b.save("n", {"body": "beta"})
        a.pull(b)
        b.pull(a)
        sibs = {s[1] for s in a.siblings("n", "body")}
        self.assertEqual(len(sibs), 2)
        main = a.files()["n"]["body"]
        a.save("n", {"body": main + " fixed"})
        left = {s[1] for s in a.siblings("n", "body")}
        other = (sibs - {C.hid(main)}).pop()
        self.assertIn(other, left)
        self.assertEqual(len(left), 2)
        self.assertEqual(len(a.files()), 2)
        b.pull(a)
        a.pull(b)
        self.assertEqual(a.state(), b.state())
        note("B3 save of the main supersedes only its own value; sibling survives (2 files before and after), converges")
        # PROBLEM: the shown main is chosen by hash, not by who saved
        moved = 0
        for i in range(200):
            x, y = C.Replica("x"), C.Replica("y")
            x.save("n", {"body": f"p{i}"})
            y.pull(x)
            x.save("n", {"body": f"a{i}"})
            y.save("n", {"body": f"b{i}"})
            x.pull(y)
            main = x.files()["n"]["body"]
            x.save("n", {"body": main + " typo fixed"})
            if x.files()["n"]["body"] != main + " typo fixed":
                moved += 1
        note(f"B3 DESIGN PROBLEM: after the typo-fix save of the displayed main, the person's own edit is NOT the displayed main in {moved}/200 cases "
             f"(greatest-hash rule re-picks the other sibling and the edit moves to a conflict copy)")
        self.assertGreater(moved, 0)

    def test_b4_resolve_explicit_and_fails_on_unseen(self):
        a, b, c = C.Replica("a"), C.Replica("b"), C.Replica("c")
        a.save("n", {"body": "base"})
        b.pull(a)
        c.pull(a)
        a.save("n", {"body": "alpha"})
        b.save("n", {"body": "beta"})
        a.pull(b)
        seen = [s[0] for s in a.siblings("n", "body")]
        self.assertEqual(len(seen), 2)
        c.save("n", {"body": "gamma"})
        a.pull(c)  # a sibling arrives that the person did not see
        with self.assertRaises(C.UnseenSibling):
            a.resolve("n", "body", "merged", seen)
        self.assertEqual(len(a.siblings("n", "body")), 3)            # nothing lost by the failed resolve
        seen3 = [s[0] for s in a.siblings("n", "body")]
        a.resolve("n", "body", "merged", seen3)
        self.assertEqual(len(a.siblings("n", "body")), 1)
        self.assertEqual(list(a.files()), ["n"])
        with self.assertRaises((C.StaleSeen, C.NoConflict)):
            a.resolve("n", "body", "x", seen3)                       # a second resolve of an already-resolved set
        with self.assertRaises(C.NoConflict):
            a.resolve("n", "body", "x", [])
        # resolution propagates; a concurrent edit of one sibling made elsewhere survives it
        b.save("n", {"body": "beta2"})                               # b edits beta (supersedes beta only)
        b.pull(a)
        a.pull(b)
        self.assertEqual(sorted(s[2] for s in a.siblings("n", "body")), ["beta2", "merged"])
        note("B4 resolve: unseen sibling -> UnseenSibling (state untouched); stale ids -> StaleSeen; short ambiguous -> AmbiguousSeen; "
             "a concurrent edit of a resolved sibling is kept as a new sibling")

    def test_b5_coupled_units(self):
        a, b = C.Replica("a"), C.Replica("b")
        a.save("n", {"kind": {"kind": "note", "props": {"rev": 0}}})
        b.pull(a)
        a.save("n", {"kind": {"kind": "task", "props": {"rev": 1, "status": "open"}}})
        b.save("n", {"kind": {"kind": "clip", "props": {"rev": 2, "url": "u"}}, "seal": C.make_seal({"Content": "c"})})
        a.pull(b)
        f = a.files()["n"]
        # the shown kind unit is exactly one writer's unit
        self.assertIn((f["header"]["kind"], "url" in f["header"], "status" in f["header"]),
                      {("task", False, True), ("clip", True, False)})
        self.assertIn("kind", f["conflicts"])
        self.assertEqual(len(f["conflicts"]["kind"]), 2)
        # sealed section with sha256: concurrent edits never show one editor's text with the other's seal
        for i in range(100):
            x, y = C.Replica("x"), C.Replica("y")
            ux = C.make_seal({"Content": f"X{i}"})
            uy = C.make_seal({"Content": f"Y{i}"})
            x.save("n", {"kind": {"kind": "clip", "props": {"url": "u"}}, "seal": ux})
            y.save("n", {"kind": {"kind": "clip", "props": {"url": "u"}}, "seal": uy})
            x.pull(y)
            s = x.files()["n"]["seal"]
            self.assertEqual(s["sha256"], C.seal_of(s["sealed"], s["sections"]))
        # file unit
        x, y = C.Replica("x"), C.Replica("y")
        x.save("n", {"kind": {"kind": "photo", "props": {}}, "file": C.make_file("AAAA", "image/png")})
        y.save("n", {"kind": {"kind": "photo", "props": {}}, "file": C.make_file("BB", "image/jpeg")})
        x.pull(y)
        fl = x.files()["n"]["file"]
        self.assertEqual((fl["file_sha256"], fl["media_type"], fl["bytes"]),
                         (C.sha(fl["content"]), "image/png" if fl["content"] == "AAAA" else "image/jpeg", len(fl["content"])))
        note("B5 coupled units: kind+props, seal+sections, file+media_type+bytes always shown from one writer; conflict reported on the whole unit")

    def test_b6_post_merge_validation(self):
        a, b = C.Replica("a"), C.Replica("b")
        a.save("p", {"kind": {"kind": "photo", "props": {"rev": 0}}, "file": C.make_file("AAAA")})
        b.pull(a)
        # a retypes the photo to a note and drops the file; b concurrently replaces the file's bytes
        a.save("p", {"kind": {"kind": "note", "props": {"rev": 1}}, "file": None})
        b.save("p", {"file": C.make_file("CCCCCC")})
        a.pull(b)
        b.pull(a)
        self.assertEqual(a.state(), b.state())
        f = a.files()["p"]
        self.assertEqual(f["header"]["kind"], "note")
        self.assertIsNotNone(f["file"])
        self.assertIsNotNone(f["record_conflict"])
        self.assertTrue(any("has a file" in e for e in f["record_conflict"]["errors"]))
        # a stale record-level resolve fails; the right one works
        vid = f["record_conflict"]["id"]
        with self.assertRaises(C.UnseenSibling):
            a.resolve("p", "record", {}, ["deadbeef"])
        a.resolve("p", "record", {"kind": {"kind": "photo", "props": {"rev": 3}}, "file": C.make_file("CCCCCC")}, [vid])
        f = a.files()["p"]
        self.assertIsNone(f["record_conflict"])
        self.assertEqual(f["header"]["kind"], "photo")
        note("B6 post-merge validation: retype-and-drop-file vs edit-file merges to kind=note + file -> flagged record_conflict (no register had a sibling); explicit record resolve clears it")
        note("B6 NOTE: this conflict has NO sibling ids to name, so D6's 'seen' for it needs a record-view id (prototype: sha256 of the merged view).")

    def test_b7_canvas(self):
        a, b = C.Replica("a"), C.Replica("b")
        node = lambda i, **k: dict({"id": i, "x": 0, "y": 0, "text": i}, **k)
        a.save("canvas/c", {f"node:{i}": node(i) for i in "123"})
        a.save("canvas/c", {"order": ["1", "2", "3"]})
        b.pull(a)
        # a: move node 1 and bring 1 to front; b: add node 4 and edit node 2 text
        a.save("canvas/c", {"node:1": node("1", x=5), "order": ["2", "3", "1"]})
        b.save("canvas/c", {"node:4": node("4"), "node:2": node("2", text="two")})
        a.pull(b)
        b.pull(a)
        f = a.files()["canvas/c"]
        self.assertEqual(f["canvas"]["order"], ["2", "3", "1", "4"])      # new node on top; bring-to-front kept
        self.assertEqual(f["canvas"]["nodes"]["2"]["text"], "two")
        self.assertEqual(f["canvas"]["nodes"]["1"]["x"], 5)
        self.assertEqual(f["conflicts"], {})
        self.assertEqual(a.state(), b.state())
        # two concurrent re-orderings: conflict on the order register only, nodes untouched, nothing lost
        a.save("canvas/c", {"order": ["1", "2", "3", "4"]})
        b.save("canvas/c", {"order": ["4", "3", "2", "1"]})
        a.pull(b)
        b.pull(a)
        f = a.files()["canvas/c"]
        self.assertEqual(list(f["conflicts"]), ["order"])
        self.assertEqual(len(f["conflicts"]["order"]), 2)
        self.assertEqual(sorted(f["canvas"]["order"]), ["1", "2", "3", "4"])
        sids = [s[0] for s in a.siblings("canvas/c", "order")]
        a.resolve("canvas/c", "order", ["3", "1", "4", "2"], sids)
        self.assertEqual(a.files()["canvas/c"]["conflicts"], {})
        # a deleted node that was edited concurrently comes back (an edit wins), and is not in a stale position
        a.pull(b)
        b.pull(a)
        a.save("canvas/c", {"node:3": None})
        b.save("canvas/c", {"node:3": node("3", text="kept")})
        a.pull(b)
        self.assertEqual(a.files()["canvas/c"]["canvas"]["nodes"]["3"]["text"], "kept")
        note("B7 canvas: nodes merge by id, z-order is its own register; concurrent create+edit+bring-to-front -> no conflict; two concurrent reorders -> conflict on 'order' only")
        # PROBLEM probe: a node's position in the order register after a concurrent reorder + new node
        x, y = C.Replica("x"), C.Replica("y")
        x.save("canvas/c", {"node:1": node("1"), "node:2": node("2"), "order": ["1", "2"]})
        y.pull(x)
        x.save("canvas/c", {"order": ["2", "1"]})                              # x brings 1 to the back
        y.save("canvas/c", {"node:3": node("3"), "order": ["1", "2", "3"]})    # y adds 3 AND rewrites the full order
        x.pull(y)
        c = x.files()["canvas/c"]
        note(f"B7 DESIGN NOTE: a client that rewrites the whole order when it only adds a node conflicts with a reorder: conflicts={list(c['conflicts'])}. "
             f"Rule needed: adding a node MUST NOT write 'order' (absent nodes are on top).")


# ======================================================================= C. randomized

class Gen:
    def __init__(self, rng):
        self.rng, self.u = rng, 0

    def uid(self):
        self.u += 1
        return self.u

    def kind(self, k=None):
        u = self.uid()
        k = k or self.rng.choice(list(C.KINDS))
        props = {"rev": u}
        if k == "task":
            props["status"] = self.rng.choice(["open", "done"])
            if self.rng.random() < .4:
                props["due"] = f"d{u}"
        if k == "clip":
            props["url"] = f"u{u}"
        if k == "photo" and self.rng.random() < .5:
            props["taken"] = f"t{u}"
        return {"kind": k, "props": props}

    def seal(self):
        return C.make_seal({"Content": f"c{self.uid()}"})

    def file(self):
        return C.make_file(f"f{self.uid()}", self.rng.choice(["image/png", "image/jpeg"]))

    def coherent(self, k=None):
        ku = self.kind(k)
        sp = C.KINDS[ku["kind"]]
        return {"kind": ku, "seal": self.seal() if sp["seal"] else None, "file": self.file() if sp["file"] else None}


def unit_ok(f):
    """Each unit is internally consistent, whatever the other units say."""
    hd = f["header"]
    k = hd.get("kind")
    if k is not None:
        sp = C.KINDS[k]
        props = {p for p in hd if p not in ("id", "kind", "tags", "title")}
        if not props <= sp["props"] or not sp["req"] <= props:
            return False
    s = f["seal"]
    if s is not None and s["sha256"] != C.seal_of(s["sealed"], s["sections"]):
        return False
    fl = f["file"]
    if fl is not None and (fl["file_sha256"] != C.sha(fl["content"]) or fl["bytes"] != len(fl["content"].encode())):
        return False
    return True


def visible_ok(files):
    """No visible record fails validation without a conflict flag. Returns list of problems."""
    bad = []
    for name, f in files.items():
        if "canvas" in f:
            nodes, order = f["canvas"]["nodes"], f["canvas"]["order"]
            if sorted(order) != sorted(nodes) or len(set(order)) != len(order):
                bad.append((name, "canvas order is not a permutation of its nodes"))
            continue
        if f.get("copy"):
            if "conflict_of" not in f["header"]:
                bad.append((name, "copy without conflict_of"))
            if C.valid_slug(name):
                bad.append((name, "copy name inside slug grammar"))
            continue
        if not C.valid_slug(name):
            bad.append((name, "main name invalid slug"))
        view = {"kind": None, "seal": f["seal"], "file": f["file"]}
        hd = f["header"]
        if "kind" in hd:
            view["kind"] = {"kind": hd["kind"], "props": {p: v for p, v in hd.items() if p not in ("id", "kind", "tags", "title")}}
        errs = C.validate(view)
        if errs and not f["record_conflict"]:
            bad.append((name, f"invalid and unflagged: {errs}"))
        if not errs and f["record_conflict"]:
            bad.append((name, "flagged but valid"))
        if not unit_ok(f):
            bad.append((name, "units mixed"))
    return bad


def run_history(seed):
    rng = random.Random(seed)
    g = Gen(rng)
    reps = [C.Replica(n) for n in "abc"]
    rids = ["r1", "r2", "canvas/c1"]
    written, removed = {}, {}
    stats = dict(saves=0, resolves=0, resolve_fail_expected=0, record_resolves=0, retypes=0, deletes=0, pulls=0, restarts=0)
    epoch = [0]

    def tag(rid, reg, v):
        written.setdefault((rid, reg), set()).add(C.hid(v))

    def untag(rid, reg, hs):
        removed.setdefault((rid, reg), set()).update(hs)

    def do_save(rep, rid, parts, base=None):
        pre = {}
        for reg in parts:
            m = rep.recs[rid].regs.get(reg, {}) if rid in rep.recs else {}
            pre[reg] = (C.shown(reg, m), {s[1] for s in C.siblings(m)})
        rem = rep.save(rid, parts, base)
        for reg, v in parts.items():
            if v is not None:
                tag(rid, reg, v)
            hs = rem[reg]
            if not base or reg not in (base or {}):
                s = pre[reg][0]
                assert hs == ({C.hid(s)} if s is not None else set()), "default save must supersede only the shown value"
            assert len(hs) <= 1 or base, "plain save removed several values"
            untag(rid, reg, hs)
        stats["saves"] += 1

    def create(rep, rid):
        if is_canvas := C.is_canvas(rid):
            do_save(rep, rid, {f"node:n{g.uid()}": {"id": "x", "t": g.uid()}})
            return
        c = g.coherent()
        do_save(rep, rid, {"kind": c["kind"], "seal": c["seal"], "file": c["file"], "body": f"b{g.uid()}"})

    for _ in range(rng.randint(15, 40)):
        rep = rng.choice(reps)
        rid = rng.choice(rids)
        op = rng.random()
        have = rid in rep.recs
        if op < .13:
            other = rng.choice(reps)
            rep.pull(other)
            stats["pulls"] += 1
        elif not have or (rep.recs[rid].regs == {}):
            create(rep, rid)
        elif op < .17:
            rep.restart(rng.randint(1, 10 ** 9))
            stats["restarts"] += 1
        elif op < .20 and not C.is_canvas(rid):
            rep.delete(rid)
            stats["deletes"] += 1
        elif C.is_canvas(rid):
            ids = [k[5:] for k, m in rep.recs[rid].regs.items() if k.startswith("node:") and m]
            if op < .45 or not ids:
                nid = f"n{g.uid()}" if rng.random() < .6 or not ids else rng.choice(ids)
                do_save(rep, rid, {f"node:{nid}": {"id": nid, "t": g.uid()}})
            elif op < .6:
                do_save(rep, rid, {f"node:{rng.choice(ids)}": None})
            elif op < .8:
                cur = rep.files().get(rid)
                if cur:
                    order = list(cur["canvas"]["order"])
                    rng.shuffle(order)
                    if C.hid(order) not in written.get((rid, "order"), set()):
                        do_save(rep, rid, {"order": order})
            else:
                f = rep.files().get(rid)
                if f and f["conflicts"]:
                    reg = rng.choice(sorted(f["conflicts"]))
                    sibs = rep.siblings(rid, reg)
                    seen = [s[0] for s in sibs]
                    if rng.random() < .3:
                        seen = seen[:-1] if len(seen) > 1 else seen
                    val = ({"id": reg[5:], "t": g.uid()} if reg != "order" else sorted(f["canvas"]["nodes"], key=lambda _: rng.random()))
                    if reg == "order" and C.hid(val) in written.get((rid, "order"), set()):
                        continue
                    do_resolve(rep, rid, reg, val, seen, sibs, tag, untag, stats)
        else:
            f = rep.files().get(rid)
            view = C.record_view(rep.recs[rid])
            cur_kind = view["kind"]["kind"] if view["kind"] else "note"
            if op < .38:
                do_save(rep, rid, {"body": f"b{g.uid()}"})
            elif op < .44:                                    # edit a sibling's text (a conflict copy)
                sib = rep.siblings(rid, "body")
                if sib:
                    pick = rng.choice(sib)
                    do_save(rep, rid, {"body": f"b{g.uid()}"}, base={"body": {pick[1]}})
            elif op < .56:                                    # retype: kind unit plus the units its kind needs
                c = g.coherent()
                do_save(rep, rid, {"kind": c["kind"], "seal": c["seal"], "file": c["file"]})
                stats["retypes"] += 1
            elif op < .64:
                do_save(rep, rid, {"kind": g.kind(cur_kind)})  # same-kind property edit
            elif op < .72 and C.KINDS[cur_kind]["seal"]:
                do_save(rep, rid, {"seal": g.seal()})
            elif op < .80 and C.KINDS[cur_kind]["file"]:
                do_save(rep, rid, {"file": g.file()})
            elif op < .84:
                do_save(rep, rid, {"tags": [f"t{g.uid()}"]})
            elif f and (f["conflicts"] or f["record_conflict"]):
                if f["record_conflict"] and rng.random() < .5:
                    vid = f["record_conflict"]["id"]
                    c = g.coherent()
                    seen = [vid] if rng.random() > .3 else ["bogus"]
                    before = {reg: {s[1] for s in C.siblings(m)} for reg, m in rep.recs[rid].regs.items()}
                    try:
                        rep.resolve(rid, "record", {"kind": c["kind"], "seal": c["seal"], "file": c["file"], "body": f"b{g.uid()}"}, seen)
                        ok = True
                    except C.ResolveError:
                        ok = False
                    assert ok == (seen == [vid])
                    if ok:
                        stats["record_resolves"] += 1
                        for reg, hs in before.items():
                            untag(rid, reg, hs)
                        for reg, v in {"kind": c["kind"], "seal": c["seal"], "file": c["file"]}.items():
                            if v is not None:
                                tag(rid, reg, v)
                        # the body written by the record resolve
                        for v in rep.recs[rid].regs["body"].values():
                            tag(rid, "body", v)
                else:
                    reg = rng.choice(sorted(f["conflicts"])) if f["conflicts"] else None
                    if reg:
                        sibs = rep.siblings(rid, reg)
                        seen = [s[0] for s in sibs]
                        if rng.random() < .3 and len(seen) > 1:
                            seen = seen[:-1]
                        if reg == "body":
                            val = f"b{g.uid()}"
                        elif reg == "kind":
                            val = g.kind(cur_kind)
                        elif reg == "seal":
                            val = g.seal()
                        elif reg == "file":
                            val = g.file()
                        else:
                            val = [f"t{g.uid()}"]
                        do_resolve(rep, rid, reg, val, seen, sibs, tag, untag, stats)
        # intermittent validity check of what is visible
        if rng.random() < .15:
            bad = visible_ok(rep.files())
            assert not bad, (seed, bad)
    return reps, written, removed, stats


def do_resolve(rep, rid, reg, val, seen, sibs, tag, untag, stats):
    full = {s[1] for s in sibs}
    covered = {s[1] for s in sibs if s[0] in seen}
    try:
        rep.resolve(rid, reg, val, seen)
        ok = True
    except C.ResolveError:
        ok = False
    assert ok == (covered == full and len(sibs) > 1), "resolve must succeed iff every sibling was seen"
    if ok:
        stats["resolves"] += 1
        untag(rid, reg, full)
        if val is not None:
            tag(rid, reg, val)
    else:
        stats["resolve_fail_expected"] += 1


class Randomized(unittest.TestCase):
    N = 2400

    def test_c_random_histories(self):
        tot = dict(histories=0, saves=0, resolves=0, resolve_fail_expected=0, record_resolves=0, retypes=0, deletes=0, pulls=0, restarts=0)
        flagged_records = sibling_records = 0
        invalid_flagged = canvas_conf = 0
        unconverged_orders = 0
        for seed in range(self.N):
            reps, written, removed, st = run_history(seed)
            for k, v in st.items():
                tot[k] += v
            tot["histories"] += 1
            # converge: everyone pulls everyone, twice, in different orders
            rng = random.Random(seed ^ 0xABC)
            orders = []
            for r in reps:
                for o in rng.sample(reps, len(reps)):
                    r.pull(o)
            for r in reps:
                for o in reps:
                    r.pull(o)
            s0 = reps[0].state()
            for r in reps[1:]:
                self.assertEqual(r.state(), s0, f"state diverged seed {seed}")
            f0 = reps[0].files()
            for r in reps[1:]:
                self.assertEqual(r.files(), f0, f"materialisation diverged seed {seed}")
            # join order independence from the raw recs, with duplicated deliveries
            snap = [{rid: rec.copy() for rid, rec in r.recs.items()} for r in reps]
            for perm in rng.sample(list(itertools.permutations(range(3))), 3):
                x = C.Replica("z")
                for i in perm + perm:
                    for rid, rec in snap[i].items():
                        x.recs[rid] = x.recs[rid].join(rec) if rid in x.recs else rec.copy()
                self.assertEqual(x.state(), s0, f"order dependence seed {seed}")
            # no sibling lost until explicitly resolved; no resurrected value
            for (rid, reg), w in written.items():
                expect = w - removed.get((rid, reg), set())
                got = {hh for hh in (C.hid(v) for v in reps[0].recs[rid].regs.get(reg, {}).values())}
                self.assertEqual(got, expect, f"sibling set wrong seed {seed} {rid} {reg}")
            # visible validity and unit integrity
            bad = visible_ok(f0)
            self.assertFalse(bad, (seed, bad))
            for name, f in f0.items():
                if f.get("record_conflict"):
                    flagged_records += 1
                if f.get("conflicts") and "canvas" in f:
                    canvas_conf += 1
                if "body" in f["conflicts"] if "conflicts" in f else False:
                    sibling_records += 1
            # name uniqueness: as many visible copies as body siblings
            for rid, rec in reps[0].recs.items():
                if rec.alive and not C.is_canvas(rid):
                    n = len(C.siblings(rec.regs.get("body", {})))
                    copies = [k for k in f0 if k.startswith(rid + "--conflict-")]
                    self.assertEqual(len(copies), max(0, n - 1), f"hidden sibling seed {seed}")
        self.assertGreater(tot["resolves"], 100)
        self.assertGreater(tot["resolve_fail_expected"], 20)
        self.assertGreater(flagged_records, 0)
        note(f"C random histories: {tot['histories']} (seeded 0..{self.N - 1}), 3 replicas, 2 records + 1 canvas each")
        note(f"C ops: saves={tot['saves']} resolves_ok={tot['resolves']} resolves_refused(unseen/short)={tot['resolve_fail_expected']} "
             f"record_resolves={tot['record_resolves']} retypes={tot['retypes']} deletes={tot['deletes']} pulls={tot['pulls']} restarts={tot['restarts']}")
        note(f"C converged histories: {tot['histories']}/{tot['histories']} (state and files identical on 3 replicas; 3 join permutations with duplicate delivery identical)")
        note(f"C final invariants held in {tot['histories']}/{tot['histories']}: no sibling lost/resurrected (exact set equality per register), "
             f"no visible record invalid without flag, no unit mixed, #visible copies == #body siblings - 1")
        note(f"C final-state observations: record-level conflicts flagged={flagged_records}, records with body conflicts={sibling_records}, canvas with conflicts={canvas_conf}")


def tearDownModule():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as fh:
        fh.write("\n".join(MEAS) + "\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
