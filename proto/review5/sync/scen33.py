"""R33 scenarios, run on the 0.9 model (V09 flags: plain moves, no late-edit rule) and on the redesign (R10)."""
from paths10 import R10, V09, Sim10, copies, measure, path_plan  # noqa: I001
from model import parse, rec_text


def rounds(sim, n=8, reps=None):
    for _ in range(n):
        sim.t += sim.settle
        for r in reps or sim.reps:
            if r.name not in sim.airplane:
                sim.carrier.sync(r)
            r.tick()


def setup(seed, r10, n, compact=False, adapter=False):
    sim = Sim10(seed, "carrier", r10, auto_compact=compact, adapter=adapter)
    a = sim.reps[0]
    a.tick()
    a.act_create("type-doc", "folder: docs", "types/doc.md")
    rids = [f"d{i}" for i in range(n)]
    for rid in rids:
        a.act_create(rid, sim.new_text(rid, "A"), f"docs/{rid}.md")
    rounds(sim, 6)
    return sim, rids


def late_edit(sim, rep, rid, path):
    t = rep.tree[path]
    sim.supersede(rid, parse(t)[1])
    txt = sim.new_text(rid, rep.name)
    rep.write(path, rec_text(rid, txt))
    return txt


def finish(sim, rids, edits, old_dir):
    sim.airplane.clear()
    rounds(sim, 10)
    r = sim.settle_all()
    viol = sim.check(r)
    out = measure(sim, rids, edits, old_dir)
    out["violations"] = viol[:4]
    out["n_violations"] = len(viol)
    st = sim.stats()
    out["stats"] = {k: st.get(k, 0) for k in ("late_edit_applied", "late_edit_sibling", "stray_unchanged_to_custody",
                                               "stray_path_cleared", "late_copy_moved_to_target",
                                               "unexplained_copy_held", "concurrent_locations_settled",
                                               "path_plans", "path_plan_moves", "carrier_conflict_files")}
    return out


def collection_rename(r10=R10, seed=1, n=50, late=5, later=2, adapter=False):
    """docs/ -> wiki/ (50 records) while the phone C is offline and edits `late` records at docs/; afterwards
    desktop B edits `later` of those same records at wiki/ (so they must come back as siblings)."""
    sim, rids = setup(seed, r10, n, adapter=adapter)
    a, b, c = sim.reps
    sim.airplane.add("C")
    edits = {rid: late_edit(sim, c, rid, f"docs/{rid}.md") for rid in rids[:late]}
    rounds(sim, 2, [c])
    path_plan(a, [(rid, f"wiki/{rid}.md") for rid in rids], contract="wiki")
    rounds(sim, 6, [a, b])
    for rid in rids[:later]:
        late_edit(sim, b, rid, f"wiki/{rid}.md")
    rounds(sim, 6, [a, b])
    return finish(sim, rids, edits, "docs")


def renamed_again(r10=R10, seed=2, n=20, late=5, compact=False):
    """docs/ -> wiki/ -> kb/ while C is offline with edits at docs/."""
    sim, rids = setup(seed, r10, n, compact=compact)
    a, b, c = sim.reps
    sim.airplane.add("C")
    edits = {rid: late_edit(sim, c, rid, f"docs/{rid}.md") for rid in rids[:late]}
    rounds(sim, 2, [c])
    path_plan(a, [(rid, f"wiki/{rid}.md") for rid in rids], contract="wiki")
    rounds(sim, 6, [a, b])
    path_plan(b, [(rid, f"kb/{rid}.md") for rid in rids], contract="kb")
    rounds(sim, 12 if compact else 6, [a, b])
    return finish(sim, rids, edits, "docs")


def concurrent_renames(r10=R10, seed=3, n=30, b_edits=3, b_folder="notes", a_folder="wiki"):
    """A renames docs/ -> wiki/ while B, disconnected, renames docs/ -> notes/; B also renamed d3 -> d3b first
    and edited `b_edits` records in notes/ afterwards. Then everyone meets. (The carrier keeps one contract
    version by its own rule, here the greater SHA-256: "wiki" beats "notes".)"""
    sim, rids = setup(seed, r10, n)
    a, b, c = sim.reps
    sim.airplane.update({"B", "C"})
    path_plan(a, [(rid, f"{a_folder}/{rid}.md") for rid in rids], contract=a_folder)
    rounds(sim, 3, [a])
    b.act_move("d3", "docs/d3b.md")
    path_plan(b, [(rid, f"{b_folder}/{rid}{'b' if rid == 'd3' else ''}.md") for rid in rids], contract=b_folder)
    edits = {rid: late_edit(sim, b, rid, f"{b_folder}/{rid}.md") for rid in rids[5:5 + b_edits]}
    rounds(sim, 3, [b])
    sim.airplane.discard("B")
    out = finish(sim, rids, edits, "docs")
    folders = {}
    for p in copies(a).values():
        for q in p:
            f = q.split("/")[0]
            folders[f] = folders.get(f, 0) + 1
    out["folders_on_A"] = dict(sorted(folders.items()))
    out["d3_paths_on_A"] = sorted(copies(a).get("d3", []))
    out["contract_on_A"] = a.contract_folder() if hasattr(a, "contract_folder") else \
        (parse(a.tree.get("types/doc.md", "")) or (None, None))[1]
    return out


def months_offline(r10=R10, seed=4, n=40, late=5, later=2, months=4, days_per_month=30):
    """The phone stays offline for months with 5 edits at docs/; meanwhile docs/ -> wiki/ (month 1) and
    wiki/ -> kb/ (month 2), B edits 2 of those records, ordinary edits elsewhere, compaction on."""
    sim, rids = setup(seed, r10, n, compact=True)
    a, b, c = sim.reps
    sim.airplane.add("C")
    edits = {rid: late_edit(sim, c, rid, f"docs/{rid}.md") for rid in rids[:late]}
    rng = sim.rng
    for day in range(months * days_per_month):
        if day == days_per_month:
            path_plan(a, [(rid, f"wiki/{rid}.md") for rid in rids], contract="wiki")
        if day == 2 * days_per_month:
            path_plan(a, [(rid, f"kb/{rid}.md") for rid in rids], contract="kb")
        if day == 2 * days_per_month + 5:
            for rid in rids[:later]:
                late_edit(sim, b, rid, f"kb/{rid}.md")
        r = rng.choice([a, b])
        others = sorted(p for p in r.tree if p.endswith(".md") and parse(r.tree[p]) and
                        parse(r.tree[p])[0] in rids[late:] and "--" not in p and ".sync-" not in p)
        if others:
            p = rng.choice(others)
            late_edit(sim, r, parse(r.tree[p])[0], p)
        rounds(sim, 1, [a, b])
    st = sim.stats()
    pruned = st.get("segments_pruned", 0) + st.get("pruned", 0)
    out = finish(sim, rids, edits, "docs")
    st = sim.stats()
    out["compaction"] = {k: v for k, v in st.items() if any(x in k for x in ("prune", "ckpt", "checkpoint", "gap"))
                         and v}
    out["ops_dropped_by_compaction"] = st.get("ops_dropped_by_compaction", 0)
    return out


def managed_mode(seed=5, n=20, late=5):
    """0.9 managed mode, unchanged: the phone's integrated (plugin) edits made offline at the old paths, while A
    moves every record. The log carries the values, so a path change is already an ordinary set of moves."""
    import model as M
    from histories import Sim
    sim = Sim(seed, "managed", auto_compact=False)
    a, b, c = sim.reps
    a.tick()
    rids = [f"d{i}" for i in range(n)]
    for rid in rids:
        a.act_create(rid, sim.new_text(rid, "A"), f"docs/{rid}.md")
    rounds(sim, 6)
    sim.airplane.add("C")
    edits = {}
    for rid in rids[:late]:
        base = c.dev.st.view(rid).main
        sim.supersede(rid, base)
        txt = sim.new_text(rid, "C")
        c.plugin_edit(rid, txt, M.rec_text(rid, base) if False else base)
        edits[rid] = txt
    for rid in rids:
        a.act_move(rid, f"wiki/{rid}.md")
    rounds(sim, 6, [a, b])
    sim.airplane.clear()
    r = sim.settle_all()
    viol = sim.check(r)
    st = a.dev.st
    shown = sum(1 for rid, t in edits.items() if st.view(rid).main == t and st.view(rid).loc == f"wiki/{rid}.md")
    dup = sum(1 for rid, ps in copies(a).items() if len(ps) > 1)
    old = sum(1 for p in a.tree if p.startswith("docs/") and p.endswith(".md"))
    return {"edits_shown_at_new_path": shown, "late": late, "dup_ids": dup, "old_paths_back": old,
            "violations": viol[:3], "n_violations": len(viol)}
