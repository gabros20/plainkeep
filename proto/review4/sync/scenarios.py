"""The four reproductions (1a-1d) rerun on the R13/R19 model, plus targeted scenarios used by the tests.
Each function returns a dict of numbers."""
import copy
import random

import model as M
import wire
from histories import Sim
from model import ALIVE, TOMB, parse, rec_text, sha


def rounds(sim, n=6, reps=None, answer=False):
    for _ in range(n):
        sim.t += sim.settle
        for r in reps or sim.reps:
            sim.carrier.sync(r)
            r.tick()
            if answer:
                sim.answer_reviews(r, everything=True)


def tombs(rep, rid):
    st = rep.dev.st
    return sum(1 for o in st.live.values() if o["rid"] == rid and o["w"].get("exist") == TOMB)


def delete_ops(sim, rid):
    return sum(1 for o, cx in sim.published.values() if o["rid"] == rid and o["kind"] == "delete")


def quiet(seed, mode, **kw):
    sim = Sim(seed, mode, auto_compact=False, **kw)
    return sim


# ---------------------------------------------------------------- 1a: one-file exclusion (R13)
def new_a(adapter=False, seed=1):
    sim = quiet(seed, "carrier", adapter=adapter)
    a, b, c = sim.reps
    a.tick()
    a.act_create("n1", "first note", "notes/n1.md")
    a.act_create("n2", "second note", "notes/n2.md")
    rounds(sim)
    sim.carrier.sync(b)
    b.excluded.add("notes/n2.md")
    b.tree.pop("notes/n2.md", None)
    sim.carrier.base[b.name].pop("notes/n2.md", None)
    rounds(sim, 10)
    out = {"delete_ops": delete_ops(sim, "n2"), "tombstones_per_replica": {r.name: tombs(r, "n2") for r in sim.reps},
           "file_present": {r.name: "notes/n2.md" in r.tree for r in sim.reps},
           "review_items": {r.name: [k for k, key, rid in r.dev.review if rid == "n2"] for r in sim.reps},
           "adapter_events": sim.carrier.stats["adapter_events"]}
    b.excluded.clear()
    rounds(sim, 4)
    out["after_include_present_everywhere"] = all("notes/n2.md" in r.tree for r in sim.reps)
    out["missing_items_open_after_include"] = sum(1 for r in sim.reps if "n2" in r.dev.missing)
    return out


# ---------------------------------------------------------------- 1b: copied / rolled back state (R19)
def new_b_copy(lock_check=True, seed=2):
    sim = quiet(seed, "managed", flags=dict(M.DESIGN, lock_check=lock_check))
    a, b, c = sim.reps
    a.tick()
    for i in range(4):
        a.act_create(f"n{i}", f"text {i}", f"notes/n{i}.md")
    rounds(sim)
    c.devs = copy.deepcopy(a.devs)                      # a copy of A's .plainkeep/ arrives on C's machine
    c.marker = dict(a.marker)
    a.act_create("fa", "written on A", "notes/fa.md")
    c.act_create("fc", "written on the copy", "notes/fc.md")
    rounds(sim, 12)
    a.act_create("fa2", "second on A", "notes/fa2.md")
    c.act_create("fc2", "second on the copy", "notes/fc2.md")
    rounds(sim, 12)
    st = a.dev.st
    forked = {m for (m, n), us in sim.seg_dots.items() if len(us) > 1}
    return {"set_aside": sum(r.dev.stats.get("copied_state_set_aside", 0) for r in sim.reps)
            + sum(d.stats.get("copied_state_set_aside", 0) for r in sim.reps for d in r.lost_devs),
            "forked_members": sorted(forked), "fenced": sorted(st.fenced()),
            "records_alive_everywhere": all(r.dev.st.view(x).alive for r in sim.reps for x in ("fa", "fc", "fa2", "fc2")),
            "distinct_digests": len({r.dev.st.digest() for r in sim.reps}),
            "members_now": sorted(r.dev.member for r in sim.reps),
            "chain_breaks": sum(r.dev.stats.get("chain_break_refused", 0) for r in sim.reps)}


def new_b_rollback(vm=True, seed=3, fence=True):
    """A's device state (and with vm=True also the machine-local marker) goes back to before B acknowledged."""
    sim = quiet(seed, "managed", flags=dict(M.DESIGN, fence=fence))
    a, b, c = sim.reps
    a.tick()
    for i in range(3):
        a.act_create(f"n{i}", f"text {i}", f"notes/n{i}.md")
    rounds(sim)
    saved, marker = copy.deepcopy(a.devs), dict(a.marker)
    m, k = a.dev.member, a.dev.n
    a.act_create("lost", "written before the rollback", "notes/lost.md")
    sim.carrier.sync(a)
    sim.carrier.sync(b)
    b.tick()
    a.devs = saved
    if vm:
        a.marker = marker
    for p in [p for p in a.tree if p.startswith(f"plainkeep/log/{m}/") and p.endswith(".pkj")
              and wire.name_fields(p)[1] > k]:
        del a.tree[p]
    a.tree.pop("notes/lost.md", None)
    a.act_create("after", "written after the rollback", "notes/after.md")
    dots = sorted({o["dot"] for o, cx in sim.published.values() if o["rid"] in ("lost", "after")})
    rounds(sim, 14)
    a.act_create("after2", "a later write on A", "notes/after2.md")
    rounds(sim, 10)
    st = b.dev.st
    return {"member": m, "dots": dots, "same_dot": len(dots) == 1,
            "fenced": sorted(st.fenced()), "a_member_now": a.dev.member,
            "alive_everywhere": {x: all(r.dev.st.view(x).alive for r in sim.reps) for x in ("lost", "after", "after2")},
            "chain_breaks": sum(r.dev.stats.get("chain_break_refused", 0) for r in sim.reps),
            "distinct_digests": len({r.dev.st.digest() for r in sim.reps}),
            "detected_by_marker": sum(d.stats.get("rollback_detected_by_marker", 0)
                                      for r in sim.reps for d in list(r.devs.values()) + r.lost_devs)}


# ---------------------------------------------------------------- 1c: phone checkpoint and pruning (R19)
def new_c(trials=50, peer_kind="desktop", gate=True):
    lost, pruned_total, retained, states = 0, 0, 0, {}
    for t in range(trials):
        rng = random.Random(t)
        sim = quiet(t, "managed", flags=dict(M.DESIGN, custody_gate=gate))
        lap, b, ph = sim.reps
        lap.kind = peer_kind
        b.online = False                                  # two members only: the laptop and the phone
        sim.airplane.add("B")
        lap.tick()
        ph.tick()
        for i in range(5):
            ph.act_row(f"r{i}", f"v{i}")
        for _ in range(2):
            for r in (ph, lap):
                sim.carrier.sync(r)
                r.tick()
        ph.unflushed, lap.unflushed = {}, {}              # the OS wrote the segments back
        ph.checkpoint()                                   # written, not flushed
        for _ in range(3):
            for r in (ph, lap):
                sim.carrier.sync(r)
                r.tick()
        ph.prune()
        pruned = ph.dev.stats.get("segments_pruned", 0)
        pruned_total += pruned
        retained += sum(1 for p in ph.tree if p.startswith(f"plainkeep/log/{ph.dev.member}/") and p.endswith(".pkj"))
        for p in list(ph.unflushed):                      # power loss: every unflushed file torn or gone
            if p in ph.tree and ph.tree[p] and rng.random() < 0.5:
                ph.tree[p] = ph.tree[p][:rng.randrange(0, len(ph.tree[p]))]
            else:
                ph.tree.pop(p, None)
        ph.unflushed = {}
        ph.restart()
        lap.restart()                                     # an ordinary restart (a phone peer loses memory)
        for _ in range(4):
            for r in (ph, lap):
                sim.carrier.sync(r)
                r.tick()
        have = {x for r in (ph, lap) for x in r.dev.st.rids() if x.startswith("r") and r.dev.st.view(x).alive}
        lost += sum(1 for i in range(5) if f"r{i}" not in have)
    return {"trials": trials, "peer": peer_kind, "custody_gate": gate, "rows_lost": lost,
            "rows_written": 5 * trials, "segments_pruned": pruned_total, "own_segments_retained": retained}


# ---------------------------------------------------------------- 1d: carrier arrivals never become puts (R19)
def new_d(trials=200):
    puts, lost, imported, superseded = 0, 0, 0, 0
    for t in range(trials):
        rng = random.Random(t)
        sim = quiet(t, "carrier")
        a, b, c = sim.reps
        a.tick()
        a.act_create("n1", "V0", "notes/n1.md")
        a.act_create("n2", "other", "notes/n2.md")
        rounds(sim, 4)
        x, y = f"X{t}", f"Y{t}"
        a.write("notes/n1.md", rec_text("n1", x))
        a.tick()
        b.write("notes/n1.md", rec_text("n1", y))
        b.tick()
        order = [a, b]
        rng.shuffle(order)
        for r in order:
            sim.carrier.sync(r)
        for _ in range(4):
            for r in rng.sample(sim.reps, 3):
                sim.carrier.sync(r, frac=rng.choice([0.3, 0.5]))
                r.tick()
        rounds(sim, 8)
        puts += sum(1 for o, cx in sim.published.values() if o["rid"] == "n1" and "body" in o["w"])
        for val in (x, y):
            tx = rec_text("n1", val)
            if not any(t_ == tx for r in sim.reps for t_ in r.tree.values()) and \
                    not any(sha(tx) in r.dev.sib.get("n1", {}) for r in sim.reps):
                lost += 1
        imported += sum(len(r.dev.sib.get("n1", {})) for r in sim.reps)
        superseded += sum(1 for o, cx in sim.published.values() if o["rid"] == "n1" and o["ctx"].get("body"))
    return {"trials": trials, "body_ops_logged_for_arrivals": puts, "values_lost": lost,
            "ops_superseding_a_body": superseded, "conflict_siblings_imported": imported}


if __name__ == "__main__":
    import json
    for f in (new_a, lambda: new_a(adapter=True), new_b_copy, lambda: new_b_copy(lock_check=False),
              new_b_rollback, lambda: new_b_rollback(vm=False), new_c, lambda: new_c(peer_kind="phone"),
              lambda: new_c(peer_kind="phone", gate=False), new_d):
        print(json.dumps(f(), sort_keys=True))
