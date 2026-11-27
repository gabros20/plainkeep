"""Scripted multi-replica scenarios for findings 1 (relocation in carrier mode) and 4 (an offline
old device writing through a migration), run under the 0.6 rules and under R3."""
import sim


def _counts(S):
    res = S.check()
    return res


def relocation_with_offline_phone(engine, seed=1, carrier="syncthing"):
    """Finding 1. The laptop moves `task` from files to the table while the phone is offline editing
    three task files. The carrier delivers the laptop's file changes to the desktop BEFORE its log
    segments. The desktop then edits a task that is now a row. The phone comes back."""
    S = sim.Sim(seed, kind="f2r", engine=engine, carrier=carrier)
    lap, desk, phone = S.reps["laptop"], S.reps["desktop"], S.reps["phone"]
    C = S.carrier
    phone.online = False
    phone_toks = []
    for i in ("t1", "t2", "t3"):
        t = S.newtok()
        assert phone.u_edit(i, t)
        S.tok_id[t] = i
        phone_toks.append(t)
    phone.tick()
    S.do_plan(lap, "task")
    for _ in range(3):
        lap.tick()
    C.upload(lap)
    C.deliver_where(desk, lambda p: not p.startswith("plainkeep/log/"))   # files first
    for _ in range(3):
        desk.tick()
    S.check_two_auth()
    early_dels = len(S.absence_dels)
    C.deliver_where(desk, lambda p: True)                                  # then the log
    for _ in range(2):
        desk.tick()
    S.check_two_auth()
    desk_tok = S.newtok()
    if desk.u_edit("t4", desk_tok):
        S.tok_id[desk_tok] = "t4"
    for _ in range(2):
        desk.tick()
    C.upload(desk)
    phone.online = True
    C.upload(phone)
    settled = S.settle()
    res = S.check()
    lost = set(res["lost"])
    return {
        "engine": engine, "settled": settled,
        "peer_deletes_before_rows": early_dels,
        "false_deletes": res["false_deletes"],
        "phone_edits_lost": sorted(lost & set(phone_toks)),
        "desktop_row_edit_lost": desk_tok in lost,
        "lost_total": sorted(lost),
        "records_missing_at_end": sorted({"t1", "t2", "t3", "t4", "t5"} - set(S.reps["laptop"].view())),
        "two_auth_observations": res["two_auth"], "vanished": res["vanished"],
        "retired": res.get("retired"), "late_imports": S.stats["late_imports"],
        "multi_valued_records": res["multi_valued"], "diverged": res["diverged"],
    }


def rename_with_offline_old_device(engine, seed=2, carrier="syncthing", upgrade_phone=True):
    """Finding 4. The laptop renames type map -> hub (maps/ -> hubs/, links rewritten in notes) while
    the phone, offline and running an old app (no engine: it never sees or acknowledges the
    transition), edits maps/m1.md and notes/n1.md (which links [[maps/m1]])."""
    S = sim.Sim(seed, kind="rename", engine=engine, carrier=carrier)
    lap, desk, phone = S.reps["laptop"], S.reps["desktop"], S.reps["phone"]
    C = S.carrier
    phone.online = False
    phone.legacy = engine == "r3"
    toks = {}
    for i in ("m1", "n1"):
        t = S.newtok()
        assert phone.u_edit(i, t)
        S.tok_id[t] = i
        toks[i] = t
    S.do_plan(lap, "map")
    for _ in range(3):
        lap.tick()
    C.upload(lap)
    C.flush_all(desk)
    for _ in range(3):
        desk.tick()
    C.upload(desk)
    C.flush_all(lap)
    lap.tick()
    C.upload(lap)
    phone.online = True
    C.upload(phone)
    settled = S.settle()
    res = S.check()
    lap_view = lap.view()
    m1_vals = lap_view.get("m1", {}).get("vals", {})
    m1_in_new = any(toks["m1"] in t and "type: hub" in t for t in m1_vals.values())
    stranded = sorted(p for p, t in lap.files.items() if (" " + toks["m1"]) in t and p.startswith("maps/"))
    n1_old_links = sorted(p for p, t in lap.files.items() if p.startswith("notes/n1") and "[[maps/" in t)
    out = {
        "engine": engine, "carrier": carrier, "settled": settled,
        "lost": res["lost"], "phone_m1_edit_in_new_projection": m1_in_new,
        "phone_m1_edit_stranded_at_old_path": stranded,
        "n1_files_with_old_links": n1_old_links,
        "two_auth_observations": res["two_auth"], "false_deletes": res["false_deletes"],
        "retired_before_upgrade": res.get("retired"), "diverged": res["diverged"],
        "m1_values": len(m1_vals),
    }
    if engine == "r3" and upgrade_phone:
        phone.legacy = False
        S.settle()
        res2 = S.check()
        out["retired_after_upgrade"] = res2.get("retired")
        out["lost_after_upgrade"] = res2["lost"]
        out["old_paths_left_after_retire"] = sorted(p for p in lap.files if p.startswith("maps/"))
    return out
