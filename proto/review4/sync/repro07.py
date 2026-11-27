"""Part 1: the four reviewer failures (gap 4, gap 7, S4/S5/N3/N5) reproduced on COPIED 0.7 code (v07/,
verbatim copies of proto/review3/causal/causal.py, histories.py and phone4.py; never edited).

  a  one replica's carrier scope excludes ONE file of a normal two-note folder; the other two keep it and
     exchange logs; all three acquire a tombstone (PKF 0.7 §16.4 rule 3, amendment A1)
  b  a member whose .plainkeep/ was copied, or rolled back before an acknowledgement, extends the same head
     with the same dot: two valid chains, no fork rule (PKF 0.7 §16.2)
  c  a phone snapshot acknowledged as written (and even 'covered') is lost on restart after peers pruned the
     segments it covered (PKF 0.7 §16.7)
  d  Core r7 §7: a carrier arrival diffed against a stale known value and logged as `put` supersedes a
     concurrent value its writer never saw. The 0.7 prototype never implemented this rule (the reviewer's
     S3 note), so R7Replica below implements Core r7 §7 exactly as written, on top of the copied Replica.

Each function returns a dict of numbers; test_repro.py runs them and the new-model counterparts.
"""
import copy
import json
import os
import random
import sys

import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, alias):
    """Load a verbatim v07 copy without shadowing this folder's own modules (histories.py exists in both)."""
    spec = importlib.util.spec_from_file_location(alias, os.path.join(HERE, "v07", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


K = _load("causal", "causal")            # v07 histories and phone4 import it under this name
H = _load("histories", "v07_histories")
P4 = _load("phone4", "v07_phone4")


def _settle(sim, rounds=6):
    for _ in range(rounds):
        sim.t += sim.settle
        for r in sim.reps:
            sim.carrier.sync(r)
            r.tick()


def _tombs(rep, rid):
    st = rep.dev.store
    return sum(1 for o in st.ops.values() if o["rid"] == rid and o["w"].get("exist") == K.TOMB)


# ---------------------------------------------------------------- a: one-file exclusion
def repro_a(seed=1):
    sim = H.Sim(seed, "carrier")
    a, b, c = sim.reps
    a.tick()
    a.act_create("n1", "first note", "notes/n1.md")
    a.act_create("n2", "second note", "notes/n2.md")
    _settle(sim)
    before = {r.name: sorted(p for p in r.tree if p.startswith("notes/") and p.endswith(".md")) for r in sim.reps}
    sim.carrier.sync(b)
    b.excluded.add("notes/n2.md")                       # one file out of B's carrier scope (per-device exclusion)
    b.tree.pop("notes/n2.md", None)                     # and its local copy removed (Dropbox/Obsidian Sync style)
    sim.carrier.base[b.name].pop("notes/n2.md", None)
    _settle(sim, 10)
    tomb = {r.name: _tombs(r, "n2") for r in sim.reps}
    present = {r.name: "notes/n2.md" in r.tree for r in sim.reps}
    custody = {r.name: sum(1 for p, _ in r.dev.custody if p == "notes/n2.md") for r in sim.reps}
    folder_reviews = sum(1 for r in sim.reps for x in r.dev.review if x[0] == "folder-gone")
    return {"files_before": before, "tombstones_per_replica": tomb, "file_present_after": present,
            "custody_copies": custody, "folder_reviews": folder_reviews,
            "replicas_with_tombstone": sum(1 for v in tomb.values() if v)}


# ---------------------------------------------------------------- b: copied / rolled-back .plainkeep/
def _seg_versions(sim, member, seq):
    seen = set()
    for r in sim.reps:
        t = r.tree.get(K.seg_path(member, seq))
        if t is not None:
            seen.add(t)
    for t in sim.carrier.history.get(K.seg_path(member, seq), ()):
        seen.add(t)
    return seen


def repro_b_copy(seed=2):
    """C's vault folder and .plainkeep/ are replaced by a copy of A's (a new machine set up from a copy)."""
    sim = H.Sim(seed, "plainkeep")
    a, b, c = sim.reps
    a.tick()
    for i in range(4):
        a.act_create(f"n{i}", f"text {i}", f"notes/n{i}.md")
    _settle(sim)
    c.devs = copy.deepcopy(a.devs)                      # copy of A's .plainkeep/ (device state)
    c.tree = copy.deepcopy(a.tree)
    sim.carrier.base[c.name] = dict(sim.carrier.base[a.name])
    m, k = a.dev.member, a.dev.seq
    a.act_create("fa", "written on A", "notes/fa.md")   # both extend the same head with the same dot
    c.act_create("fc", "written on the copy", "notes/fc.md")
    dot_a = [o["dot"] for o in a.dev.store.ops.values() if o["rid"] == "fa"][0]
    dot_c = [o["dot"] for o in c.dev.store.ops.values() if o["rid"] == "fc"][0]
    va, vc = a.tree[K.seg_path(m, k + 1)], c.tree[K.seg_path(m, k + 1)]
    prev = K.sha(a.dev.cache[K.seg_path(m, k)])
    both_valid = va != vc and all(K.seg_parse(t) is not None and K.seg_parse(t)["prev"] == prev for t in (va, vc))
    _settle(sim, 12)
    a.act_create("fa2", "second on A", "notes/fa2.md")
    c.act_create("fc2", "second on the copy", "notes/fc2.md")
    _settle(sim, 12)
    have = {r.name: sorted(x for x in ("fa", "fc", "fa2", "fc2") if r.dev.store.view(x).alive) for r in sim.reps}
    digests = len({r.dev.store.digest() for r in sim.reps})
    return {"member": m, "same_dot": dot_a == dot_c, "dot": dot_a, "both_chains_valid": both_valid,
            "segment_versions_seen": len(_seg_versions(sim, m, k + 1)),
            "records_alive_per_replica": have, "distinct_store_digests": digests,
            "dot_reused_detected": sum(r.dev.store.reused for r in sim.reps),
            "chain_breaks_refused": sum(r.dev.stats.get("chain_break_refused", 0) for r in sim.reps),
            "fork_rule": "none (0.7 has none)"}


def repro_b_rollback(seed=3):
    """A's .plainkeep/ and its own log folder are rolled back to before B acknowledged A's last segment."""
    sim = H.Sim(seed, "plainkeep")
    a, b, c = sim.reps
    a.tick()
    for i in range(3):
        a.act_create(f"n{i}", f"text {i}", f"notes/n{i}.md")
    _settle(sim)
    saved_dev = copy.deepcopy(a.devs)                   # the backup / VM snapshot
    m, k = a.dev.member, a.dev.seq
    a.act_create("lost", "written before the rollback", "notes/lost.md")
    sim.carrier.sync(a)
    sim.carrier.sync(b)
    b.tick()                                            # B applied it; its acknowledgement has not reached A
    a.devs = saved_dev                                  # roll back
    a.tree.pop(K.seg_path(m, k + 1), None)
    a.tree.pop("notes/lost.md", None)
    a.act_create("after", "written after the rollback", "notes/after.md")
    dots = sorted({o["dot"] for r in (a, b) for o in r.dev.store.ops.values() if o["rid"] in ("lost", "after")})
    _settle(sim, 12)
    have = {r.name: sorted(x for x in ("lost", "after") if r.dev.store.view(x).alive) for r in sim.reps}
    return {"member": m, "dots_of_the_two_writes": dots, "same_dot": len(dots) == 1,
            "segment_versions_seen": len(_seg_versions(sim, m, k + 1)),
            "records_alive_per_replica": have,
            "distinct_store_digests": len({r.dev.store.digest() for r in sim.reps}),
            "dot_reused_detected": sum(r.dev.store.reused for r in sim.reps),
            "chain_breaks_refused": sum(r.dev.stats.get("chain_break_refused", 0) for r in sim.reps)}


# ---------------------------------------------------------------- c: phone checkpoint lost after pruning
def _tear_unflushed(fs, who, rng):
    torn = 0
    for p in list(fs.unsynced):
        f = fs.files.get(p)
        if f and f[2] == who:
            f[0] = f[0][:rng.randint(0, max(0, len(f[0]) - 1))]
            torn += 1
    fs.unsynced = {p for p in fs.unsynced if fs.files.get(p, [0, 0, None])[2] != who}
    return torn


def repro_c(trials=50):
    lost_rows, runs_lost, states = 0, 0, {}
    for t in range(trials):
        rng = random.Random(t)
        fs = P4.FS()
        lap = P4.Device(fs, "laptop", flush=True).bootstrap()
        lap.checkpoint()                                # the laptop's durable image (before the phone's rows)
        ph = P4.Device(fs, "phone", flush=False).bootstrap()
        dots = [ph.save(f"r{i}", f"v{i}")[0] for i in range(5)]
        ph.sync()
        lap.sync()                                      # laptop applies and acknowledges (in memory)
        ph.snapshot()                                   # phone snapshot: written, not flushed
        lap.sync()                                      # laptop verifies it and acknowledges the snapshot
        ph.sync()
        st = tuple(ph.save_state(dots[0]))
        states[st] = states.get(st, 0) + 1
        ph.compact()                                    # every active member acknowledged: own segments pruned
        pruned = sum(1 for i in range(1, 8) if f"log/{ph.member}/{i:06d}.seg" not in fs.files)
        _tear_unflushed(fs, "phone", rng)               # power loss: the unflushed snapshot is torn
        ph2 = P4.Device(fs, "phone", flush=False).bootstrap()
        lap2 = P4.Device(fs, "laptop", flush=True).bootstrap()   # an ordinary laptop restart
        for _ in range(2):
            ph2.sync()
            lap2.sync()
        have = set(ph2.rows()) | set(lap2.rows())
        miss = sum(1 for i in range(5) if f"r{i}" not in have)
        lost_rows += miss
        runs_lost += 1 if miss else 0
    return {"trials": trials, "runs_losing_rows": runs_lost, "rows_lost": lost_rows,
            "rows_written": 5 * trials, "segments_pruned_per_run": pruned,
            "save_state_reported_before_loss": {"+".join(k): v for k, v in states.items()}}


# ---------------------------------------------------------------- d: carrier arrival logged as put (Core r7 §7)
class R7Replica(K.Replica):
    """Core r7 §7 as written: 'an edit ... arriving from a carrier is diffed against the record's known value
    and logged as a put with a new dot (echoes are not)'. Everything else is the copied 0.7 Replica."""

    def observe_carrier(self, p, rid, t, by_rid):
        d = self.dev
        v = d.store.view(rid)
        body = K.parse(t)[1]
        if v.known and v.alive and body not in v.texts:     # not an echo: diff against the known value
            ctx = {"body": list(v.live.get("body", {})), **self.ex_ctx(v)}
            self.publish([self.mk(rid, "put", {"body": body, "exist": K.ALIVE}, ctx, arrival=True)])
            d.proj[p] = (rid, K.sha(t))
            d.stat("arrival_puts")
            return
        super().observe_carrier(p, rid, t, by_rid)


def _r7_sim(seed):
    sim = H.Sim(seed, "carrier")
    sim.reps = [R7Replica(sim, n) for n in "ABC"]
    return sim


def repro_d(trials=200):
    """A and B edit one note concurrently (both through the engine, so each value's writer is known). The
    carrier picks a winner at the path and keeps the loser as a conflict file. C receives A's log before the
    winning bytes. Count trials where a user's value is superseded by an op whose writer never saw it."""
    lost, superseded_unseen, arrival_puts = 0, 0, 0
    for t in range(trials):
        rng = random.Random(t)
        sim = _r7_sim(t)
        a, b, c = sim.reps
        a.tick()
        a.act_create("n1", "V0", "notes/n1.md")
        a.act_create("n2", "other", "notes/n2.md")
        _settle(sim, 4)
        x, y = f"X{t}", f"Y{t}"
        for r, val in ((a, x), (b, y)):                 # engine-mediated edits: base V0 is known
            r.write("notes/n1.md", K.rec_text("n1", val))
            r.tick()                                    # the writer's own engine logs its edit (arrival rule)
        order = [a, b]
        rng.shuffle(order)
        for r in order:
            sim.carrier.sync(r)                         # the carrier: one wins at the path, a conflict file
        # the carrier delivers files in any order: partial syncs, each engine scanning in between
        for _ in range(4):
            for r in rng.sample(sim.reps, 3):
                sim.carrier.sync(r, frac=rng.choice([0.3, 0.5]))
                r.tick()
        _settle(sim, 8)
        st = a.dev.store
        live = {v for v, _ in st.view("n1").live.get("body", {}).values()}
        for val, writer in ((x, a), (y, b)):
            if val not in live:
                lost += 1
                killers = [o for o in st.ops.values() if o["rid"] == "n1" and o.get("arrival")
                           and any(st.ops[d]["w"].get("body") == val for d in o["ctx"].get("body", []) if d in st.ops)]
                if killers:
                    superseded_unseen += 1
        arrival_puts += sum(r.dev.stats.get("arrival_puts", 0) for r in sim.reps)
    return {"trials": trials, "user_values_not_live": lost, "superseded_by_arrival_put_of_unseen": superseded_unseen,
            "arrival_puts_logged": arrival_puts}


if __name__ == "__main__":
    for f in (repro_a, repro_b_copy, repro_b_rollback, repro_c, repro_d):
        print(f.__name__, json.dumps(f(), sort_keys=True))
