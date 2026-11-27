"""Targeted R13 / R19 cases. python3 -B test_targeted.py   (a few seconds)"""
import json
import random
import unittest

import model as M
import wire
from model import PH, parse, rec_text, sha
from scenarios import delete_ops, quiet, rounds

NOTES = []


def note(s):
    NOTES.append(s)
    print("  " + s)


def carrier_vault(n=6, adapter=False, seed=11):
    sim = quiet(seed, "carrier", adapter=adapter)
    a = sim.reps[0]
    a.tick()
    for i in range(n):
        a.act_create(f"n{i}", f"text {i}", f"notes/n{i}.md")
    rounds(sim)
    return sim


class R13Carrier(unittest.TestCase):
    def test_finder_delete_is_a_review_then_one_confirmation(self):
        sim = carrier_vault()
        a, b, c = sim.reps
        sim.finder_intent.add("n1")
        sim.finder_t["n1"] = sim.t
        del a.tree["notes/n1.md"]
        rounds(sim, 6)
        before = delete_ops(sim, "n1")
        items = {r.name: sum(1 for k, key, rid in r.dev.review if rid == "n1") for r in sim.reps}
        sim.answer_reviews(a, everything=True)            # the person confirms on one device
        rounds(sim, 6)
        open_ = sum(1 for r in sim.reps for rid, m in r.dev.missing.items() if rid == "n1" and not m.get("answered"))
        note(f"R13 Finder delete, no adapter: delete ops before confirming {before}, review items per device {items}; "
             f"after one confirmation: delete ops {delete_ops(sim, 'n1')}, items still open {open_}")
        self.assertEqual(before, 0)
        self.assertEqual(delete_ops(sim, "n1"), 1)
        self.assertEqual(open_, 0)

    def test_adapter_deletes_moves_and_mass(self):
        sim = carrier_vault(n=40, adapter=True)
        a, b, c = sim.reps
        sim.finder_intent.update({"n1", "n2"})
        del a.tree["notes/n1.md"]
        a.write("inbox/n2.md", a.tree.pop("notes/n2.md"))   # a Finder move: delete + create for the carrier
        rounds(sim, 6)
        d1, d2 = delete_ops(sim, "n1"), delete_ops(sim, "n2")
        raised = sum(1 for r in sim.reps for k, key, rid in r.dev.review if rid in ("n1", "n2"))
        rev = sum(1 for r in sim.reps for rid in r.dev.missing if rid in ("n1", "n2"))
        gone = [f"notes/n{i}.md" for i in range(10, 35)]
        for p in gone:
            sim.finder_intent.add(parse(b.tree[p])[0])
            del b.tree[p]
        rounds(sim, 6)
        mass = sum(1 for r in sim.reps for k, key, rid in r.dev.review if k == "adapter-mass-delete")
        mass_deletes = sum(delete_ops(sim, f"n{i}") for i in range(10, 35))
        note(f"R13 adapter: Finder delete -> {d1} delete op, Finder move -> {d2} delete ops "
             f"(paired {sim.carrier.stats['adapter_rename_paired']}), review items raised {raised} (transient, before the "
             f"delete op arrived), still open {rev}; 25 deletes at once -> "
             f"{mass} review item(s), {mass_deletes} delete ops until confirmed")
        self.assertEqual((d1, d2, rev), (1, 0, 0))
        self.assertEqual((mass, mass_deletes), (1, 0))

    def test_exclusions_placeholders_never_delete(self):
        for adapter in (False, True):
            sim = carrier_vault(adapter=adapter)
            a, b, c = sim.reps
            for n in ("notes/n0.md", "notes/n1.md"):
                b.tree[n] = PH + b.tree[n]                 # iCloud eviction
            sim.carrier.sync(c)
            c.excluded.add("notes/")                       # selective sync of the whole folder
            for p in [p for p in c.tree if p.startswith("notes/")]:
                del c.tree[p]
            sim.carrier.base[c.name] = {p: t for p, t in sim.carrier.base[c.name].items() if not p.startswith("notes/")}
            rounds(sim, 8)
            dels = sum(delete_ops(sim, f"n{i}") for i in range(6))
            kinds = sorted({k for r in sim.reps for k, key, rid in r.dev.review})
            note(f"R13 placeholders on B + folder excluded on C (adapter {adapter}): delete ops {dels}, review kinds {kinds}")
            self.assertEqual(dels, 0)

    def test_carrier_conflicts_imported_and_cleaner(self):
        sim = carrier_vault(n=2)
        a, b, c = sim.reps
        a.write("notes/n0.md", rec_text("n0", "edit on A"))
        b.write("notes/n0.md", rec_text("n0", "edit on B"))
        rounds(sim, 4)
        sib = {r.name: len(r.dev.sib.get("n0", {})) for r in sim.reps}
        for r in sim.reps:                                 # a cleaner removes every conflict file
            for p in [p for p in r.tree if ".sync-conflict-" in p]:
                del r.tree[p]
        rounds(sim, 4)
        kept = {r.name: len(r.dev.sib.get("n0", {})) for r in sim.reps}
        removed = sum(1 for r in sim.reps for k, key, rid in r.dev.review if k == "conflict-copy-removed")
        survive = all(any(sha(rec_text("n0", x)) in r.dev.sib.get("n0", {}) or r.tree.get("notes/n0.md") == rec_text("n0", x)
                          for r in sim.reps) for x in ("edit on A", "edit on B"))
        puts = sum(1 for o, cx in sim.published.values() if o["rid"] == "n0" and o["kind"] == "put")
        seen = a.act_resolve("n0")
        rounds(sim, 4)
        cf = [t for r in sim.reps for p, t in r.tree.items() if "conflict_from" in t]
        note(f"R19 carrier conflict: siblings imported {sib}, after a cleaner removed the files still held {kept}, "
             f"'conflict-copy-removed' items {removed}, both values recoverable {survive}, put ops {puts}, "
             f"resolve named {len(seen or [])} values, conflict_from in carrier files {len(cf)}")
        self.assertTrue(survive)
        self.assertEqual((puts, len(cf)), (0, 0))


class R19Managed(unittest.TestCase):
    def managed(self, seed=21):
        sim = quiet(seed, "managed")
        a = sim.reps[0]
        a.tick()
        a.act_create("n1", "V0", "notes/n1.md")
        rounds(sim)
        return sim

    def test_base_only_when_known(self):
        out = {}
        for rule in ("strict", "heuristic", "r7"):
            sim = quiet(21, "managed", flags=dict(M.DESIGN, known_base=rule))
            a, b, c = sim.reps
            a.tick()
            a.act_create("n1", "V0", "notes/n1.md")
            rounds(sim)
            stale = a.tree["notes/n1.md"]                  # vim on A loads V0 ...
            a.write("notes/n1.md", rec_text("n1", "V1 by vim"))   # ... another editor saves V1, observed
            a.tick()
            a.write("notes/n1.md", rec_text("n1", "V2 from the stale V0 buffer"))   # vim saves its old buffer
            a.tick()
            b.plugin_edit("n1", "V3 by the plugin from V0", "V0")   # integrated, stale: names V0 exactly
            rounds(sim, 6)
            live = sorted(x for x, _ in a.dev.st.view("n1").live.get("body", {}).values())
            out[rule] = live
        note("R19 put base: live values after a stale non-integrated save and a stale plugin save -> "
             + json.dumps(out))
        self.assertIn("V1 by vim", out["strict"])
        self.assertNotIn("V1 by vim", out["r7"])

    def test_conflict_from_names_the_author(self):
        sim = self.managed()
        a, b, c = sim.reps
        a.plugin_edit("n1", "from A", "V0")
        b.plugin_edit("n1", "from B", "V0")
        rounds(sim, 6)
        cps = [t for p, t in a.tree.items() if "--conflict-" in p]
        names = [t.split("conflict_from: ")[1].split("\n")[0] for t in cps if "conflict_from: " in t]
        owner = {r.dev.member: r.name for r in sim.reps}
        note(f"conflict_from: {len(cps)} conflict copy, names {names} -> device {[owner.get(n) for n in names]}, "
             f"value {[parse(t)[1] for t in cps]}")
        self.assertTrue(all(owner.get(n) and parse(t)[1] == f"from {owner[n]}" for n, t in zip(names, cps)))

    def test_context_rename_and_reset(self):
        sim = self.managed()
        a, b, c = sim.reps
        for i in range(2, 5):
            a.act_create(f"n{i}", f"t{i}", f"notes/n{i}.md")
        rounds(sim)
        a.head = "trunk"                                   # git branch -m main trunk
        rounds(sim, 3)
        same = a.dev.member
        foreign = a.dev.stats.get("foreign_context_ignored", 0)
        for p in ("notes/n2.md", "notes/n3.md"):
            del a.tree[p]                                  # git reset --hard to a commit without them
        own = sorted(p for p in a.tree if p.startswith(f"plainkeep/log/{a.dev.member}/") and p.endswith(".pkj"))
        for p in own[-2:]:
            del a.tree[p]
        a.ref += 1
        rounds(sim, 8)
        dels = delete_ops(sim, "n2") + delete_ops(sim, "n3")
        back = all(p in a.tree for p in ("notes/n2.md", "notes/n3.md"))
        rev = sorted({k for k, key, rid in a.dev.review})
        note(f"context: branch rename keeps the context id (member {same} unchanged, foreign-context segments "
             f"{foreign}); reset on the same branch: delete ops {dels}, notes re-projected {back}, reviews {rev}")
        self.assertEqual((dels, back), (0, True))

    def test_delayed_observed_delete_keeps_first_seen_context(self):
        res = {}
        for flag in (True, False):
            sim = quiet(23, "managed", flags=dict(M.DESIGN, observed_ctx=flag))
            a, b, c = sim.reps
            a.tick()
            a.act_create("n1", "V0", "notes/n1.md")
            rounds(sim)
            sim.finder_intent.add("n1")
            del b.tree["notes/n1.md"]                      # B's person deletes it in Finder
            b.tick()
            sim.airplane.add("B")                          # B goes offline before its absence settles
            a.act_delete("n1")
            a.act_restore("n1")                            # meanwhile A deletes and deliberately restores
            rounds(sim, 3, reps=[a, c])
            a.act_put("n1", "edited after the restore")
            rounds(sim, 3, reps=[a, c])
            sim.airplane.clear()
            rounds(sim, 8)
            res[flag] = a.dev.st.view("n1").alive
        note(f"delayed observed delete: record alive after B's late observation, first-seen context {res[True]}, "
             f"current context (0.7) {res[False]}")
        self.assertTrue(res[True])

    def test_assets_lazy_and_verified(self):
        sim = quiet(31, "managed")
        a, b, c = sim.reps
        a.tick()
        rounds(sim, 2)
        sim.rng = random.Random(1)
        orig = sim.objects.upload

        def torn(rep, h, data, repair=False):
            sim.objects.obj[h] = data[:-3] if not repair else data
        sim.objects.upload = torn
        a.act_asset("a1", "IMAGE-BYTES-" + "x" * 30, "assets/a1.bin")
        rounds(sim, 3)
        before = {r.name: r.tree.get("assets/a1.bin", "")[:1] == PH[:1] for r in (b, c)}
        got = b.hydrate("a1")
        rej = b.dev.stats.get("asset_fetch_rejected", 0)
        a.hydrate()                                        # the author holds the verified blob: repairs the store
        got2 = b.hydrate("a1")
        ok = b.tree.get("assets/a1.bin") == "IMAGE-BYTES-" + "x" * 30
        sim.objects.upload = orig
        note(f"assets: placeholders before fetch {before}; torn object rejected ({rej}), hydrated {got}; after the "
             f"author re-uploaded: hydrated {got2}, bytes verified {ok}")
        self.assertEqual((got, got2, ok), (0, 1, True))
        self.assertTrue(all(before.values()))


class R19Custody(unittest.TestCase):
    def test_checkpoint_contents_and_receipts(self):
        sim = quiet(41, "managed")
        a, b, c = sim.reps
        a.tick()
        a.act_create("n1", "V0", "notes/n1.md")
        a.act_create("n2", "V0", "notes/n2.md")
        a.act_delete("n2")
        a.act_revoke("g1")
        rounds(sim)
        b.act_retire(c.dev.member)
        rounds(sim, 3)
        cid = a.checkpoint()
        rounds(sim, 3)
        base, man, seen = a.dev.ckpt[cid]
        data = wire.ckpt_read(a.tree, base + "manifest.json")[1]
        kinds = sorted({o["kind"] for o in data["live"].values()})
        acks = a.read_acks()
        cust = {m: len(x.get("custody", [])) for m, x in acks.items()}
        durable = {m: x.get("durable") for m, x in acks.items()}
        note(f"checkpoint {cid[:12]}: live op kinds {kinds}, removal context registers {sorted(data['sup'])}, "
             f"seen {len(data['seen'])}; custody receipts per member {cust}, durable {durable}")
        for k in ("delete", "join", "retire", "revoke"):
            self.assertIn(k, kinds)

    def test_compaction_actually_runs(self):
        sim = quiet(42, "managed")
        sim.auto_compact = True
        a, b, c = sim.reps
        a.tick()
        for i in range(30):
            r = sim.reps[i % 3]
            r.act_row(f"row{i % 5}", f"v{i}")
            rounds(sim, 1)
        rounds(sim, 6)
        st = {k: sum(d.stats.get(k, 0) for r in sim.reps for d in r.devs.values())
              for k in ("checkpoints", "custody_accepted", "segments_pruned", "ckpts_removed", "custody_released")}
        segs = sum(1 for p in sim.carrier.cloud if p.endswith(".pkj"))
        note(f"compaction: {json.dumps(st)}, segments left in the shared folder {segs}, ops dropped from state "
             f"{a.dev.st.dropped}, live {len(a.dev.st.live)} of {len(a.dev.st.seen)} seen")
        self.assertGreater(st["segments_pruned"], 10)


if __name__ == "__main__":
    unittest.main(verbosity=1, exit=False)
