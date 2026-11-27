"""Reproductions 1a-1d on COPIED 0.7 code (copy07/ = proto/review3/transitions, unmodified).

1a two disconnected members each plan a different next-epoch transition from the same epoch; both
   activate locally; a late operation carrying the new epoch is ambiguous.
1b the coordinator is lost mid-transition; the survivors cannot decide activate vs abort.
1c activation accepts "a file of the same id in the new projection" whose content does not belong to
   the transition.
1d after a backup pin, an in-place same-length edit with a restored mtime: the pinned copy verifies its
   checksums and restores file and row values that disagree.

The copied simulation numbers epochs per family from 0, so "epoch 3 -> 4" is "epoch 0 -> 1" here.
"""
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "copy07"))
import sim  # noqa: E402  (copied 0.7)
import backup  # noqa: E402  (copied 0.7)

TMP_PREFIX = "pk-review4-transitions-"


def _settle(S, members, rounds=40):
    C = S.carrier
    for _ in range(rounds):
        for n in members:
            C.upload(S.reps[n])
        for n in members:
            C.flush_all(S.reps[n])
        for n in members:
            S.reps[n].tick()
            S.reps[n].tick()


# ---------------------------------------------------------------------------- 1a
def repro_1a(seed=3):
    S = sim.Sim(seed, kind="f2r")
    lap, desk, phone = S.reps["laptop"], S.reps["desktop"], S.reps["phone"]
    C = S.carrier
    desk.online = False                                   # disconnected from each other
    # the desktop edits t1 while offline, then plans its own relocation of `task`
    tok = S.newtok()
    desk.u_edit("t1", tok)
    S.tok_id[tok] = "t1"
    desk.tick()
    op_l = lap.plan("f2r", "task", "T-laptop")
    op_d = desk.plan("f2r", "task", "T-desktop")
    for _ in range(4):
        lap.tick()
        desk.tick()
    C.upload(lap)
    C.flush_all(phone)                                    # the phone is with the laptop
    for _ in range(3):
        phone.tick()
    C.upload(phone)
    C.flush_all(lap)
    lap.tick()
    local = {
        "laptop_active": sorted(T for T, a in lap.dev["active"].items() if a),
        "desktop_active": sorted(T for T, a in desk.dev["active"].items() if a),
        "laptop_epoch": lap.epoch("task"), "desktop_epoch": desk.epoch("task"),
        "both_claim_epoch": [op_l["epoch_to"], op_d["epoch_to"]],
    }
    # a late operation made by the phone under "epoch 1" (it only knows T-laptop)
    late = {"k": "del", "id": "t2", "fam": "task", "rm": [], "ep": phone.epoch("task"), "origin": "user"}
    desk.online = True
    _settle(S, S.names)
    d = lap.derived()
    claim = [T for T, t in d.trs.items() if t["fam"] == "task" and t["epoch_to"] == late["ep"]]
    res = S.check()
    rows = lap.rows_live("task")
    staged_twice = sorted(i for i in rows if sum(1 for T in ("T-laptop", "T-desktop")
                                                 for v, x in d.stage.get(T, {}).items() if sim.parse(x)[0] == i) > 1)
    return {
        **local,
        "transitions_claiming_epoch_after_merge": claim,
        "late_op_epoch": late["ep"], "late_op_candidates": len(claim),
        "retired": sorted(T for T in ("T-laptop", "T-desktop") if T in d.retire),
        "ids_staged_by_both": staged_twice,
        "multi_valued_records": res["multi_valued"],
        "lost": res["lost"], "diverged": res["diverged"],
    }


# ---------------------------------------------------------------------------- 1b
def repro_1b(seed=5):
    out = {}
    states = {}
    for variant in ("none", "retire", "abort"):
        S = sim.Sim(seed, kind="f2r")
        lap, desk, phone = S.reps["laptop"], S.reps["desktop"], S.reps["phone"]
        C = S.carrier
        lap.plan("f2r", "task", "T1")
        # publish the plan and the stage, then let the others activate and ack; the laptop does not run its
        # coordinator step after the acks arrive (it is lost at that moment)
        lap.tick()
        lap.tick()
        C.upload(lap)
        for R in (desk, phone):
            C.flush_all(R)
            R.tick()
            R.tick()
            C.upload(R)
        C.flush_all(lap)
        lap.ingest()
        # the laptop's last act, durable on its own disk only
        if variant == "retire":
            lap.emit({"k": "retire", "T": "T1"})
            lap.flush()
        elif variant == "abort":
            lap.emit({"k": "abort", "T": "T1"})
            lap.flush()
        lap.online = False                                # lost: never uploads again
        for _ in range(30):
            for R in (desk, phone):
                C.upload(R)
            for R in (desk, phone):
                C.flush_all(R)
            for R in (desk, phone):
                R.tick()
        dd = desk.derived()
        surv = {n: S.reps[n] for n in ("desktop", "phone")}
        sig = hashlib.sha256(json.dumps({n: {"files": sorted(R.files.items()),
                                              "retire": sorted(R.derived().retire),
                                              "abort": sorted(R.derived().abort),
                                              "acks": sorted(R.derived().acks.get("T1", set()))}
                                          for n, R in surv.items()}, sort_keys=True).encode()).hexdigest()[:16]
        states[variant] = sig
        out[variant] = {
            "coordinator_decided": variant,
            "survivor_state_digest": sig,
            "survivors_see_retire": "T1" in dd.retire, "survivors_see_abort": "T1" in dd.abort,
            "acks_in_survivor_log": sorted(dd.acks.get("T1", set())),
            "old_projection_files_on_desktop": sum(1 for p in desk.files if p.startswith("tasks/")),
            "survivor_can_decide": any("T1" in R.dev["coord"] for R in surv.values()),
            "laptop_local_decision": ("retire" if "T1" in lap.derived().retire else
                                      "abort" if "T1" in lap.derived().abort else "none"),
        }
    out["survivor_states_identical_across_variants"] = len(set(states.values())) == 1
    return out


# ---------------------------------------------------------------------------- 1c
def repro_1c(seed=7):
    S = sim.Sim(seed, kind="rename")
    lap, desk, phone = S.reps["laptop"], S.reps["desktop"], S.reps["phone"]
    C = S.carrier
    phone.online = False
    op = lap.plan("rename", "map", "T1")
    for _ in range(3):
        lap.tick()
    C.upload(lap)
    # a foreign writer (another tool, an agent, a template) puts a file with id m1 into hubs/ on the desktop
    foreign = sim.mk("m1", "hub", "FOREIGN content, not a value of m1 at any point")
    desk.files["hubs/m1.md"] = foreign
    # the carrier delivers the log and the other staged objects, not the staged hubs/m1.md yet
    C.deliver_where(desk, lambda p: p != "hubs/m1.md")
    desk.ingest()
    inv = desk.derived().trs["T1"]["inv"]
    inv_hashes = {v for _, v in inv.values()}
    ready = desk.inventory_ready(desk.derived().trs["T1"])
    desk.tick()
    activated = bool(desk.dev["active"].get("T1"))
    view_m1 = desk.view().get("m1", {})
    logged = {sim.vh(a["text"]) for a in desk.derived().adds.values()}
    foreign_h = sim.vh(foreign)
    res = {
        "inventory_ready_with_foreign_file": ready,
        "desktop_activated": activated,
        "desktop_acked": "desktop" in desk.derived().acks.get("T1", set()),
        "foreign_hash_in_inventory": foreign_h in inv_hashes,
        "foreign_hash_in_log": foreign_h in logged,
        "desktop_serves_m1": [x for x in view_m1.get("vals", {}).values()],
    }
    _settle(S, ["laptop", "desktop"], rounds=20)
    vals = sorted(desk.view().get("m1", {}).get("vals", {}).values())
    res["after_settle_m1_values_on_desktop"] = vals
    res["foreign_still_served"] = foreign in vals
    res["main_m1_on_desktop_is_foreign"] = desk.files.get("hubs/m1.md") == foreign
    return res


# ---------------------------------------------------------------------------- 1d
def inplace_same_size_edit(path, old, new, keep_mtime=True):
    assert len(old) == len(new)
    st = os.stat(path)
    data = Path(path).read_bytes()
    i = data.index(old)
    with open(path, "r+b") as f:
        f.seek(i)
        f.write(new)
    if keep_mtime:
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
    st2 = os.stat(path)
    return {"same_inode": st.st_ino == st2.st_ino, "same_size": st.st_size == st2.st_size,
            "same_mtime_ns": st.st_mtime_ns == st2.st_mtime_ns, "ctime_changed": st.st_ctime_ns != st2.st_ctime_ns}


def repro_1d(base=None):
    base = Path(base or tempfile.mkdtemp(prefix=TMP_PREFIX, dir="/tmp"))
    eng = backup.Engine(base / "vault", n_records=10)
    c = eng.db()
    for i in range(30):
        eng.op(c, f"t{i % 10:03d}")
    c.close()
    td = base / "pin"
    td.mkdir()
    p = backup.pin(eng, td)
    f = eng.root / "tasks/t005.md"
    before = f.read_text()
    sig = inplace_same_size_edit(f, b"counter: 3", b"counter: 9")
    r = backup.copy_pinned(eng, p, base / "backup")
    return {"edit": sig, "file_before": before.split("\n")[2], "copy_from_custody": r["from_custody"],
            "manifest_verifies": backup.verify_manifest(base / "backup"),
            "restored": backup.check_generation(base / "backup"), "tmp": str(base)}


if __name__ == "__main__":
    for name, fn in (("1a", repro_1a), ("1b", repro_1b), ("1c", repro_1c), ("1d", repro_1d)):
        print(name, json.dumps(fn(), indent=1, sort_keys=True, default=sorted))
