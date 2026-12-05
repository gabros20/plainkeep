"""Run the carrier11 tests (foreground), then every scenario and the random batches; write raw_carrier11.txt.
Usage: python3 -B run_all.py   (about 1 minute)"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if os.environ.get("PYTHONHASHSEED") != "0":
    os.execve(sys.executable, [sys.executable, "-B"] + sys.argv,
              dict(os.environ, PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1"))
sys.path.insert(0, HERE)
import carrier11 as c  # noqa: E402

OUT = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    OUT.append(s)


def j(o):
    return json.dumps(o, sort_keys=True, default=str)


def tests():
    t0 = time.time()
    p = subprocess.run([sys.executable, "-B", os.path.join(HERE, "test_carrier11.py")], cwd=HERE,
                       capture_output=True, text=True,
                       env=dict(os.environ, PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1"))
    tail = [x for x in p.stderr.splitlines() if x.startswith(("Ran ", "OK", "FAILED"))]
    say(f"test_carrier11.py {' '.join(tail)} {time.time() - t0:.1f} s")
    if p.returncode:
        say(p.stderr[-3000:])
    return p.returncode


def scenarios():
    say("\n== S1 offline rename (A, Obsidian) + edit at the old path (phone C offline) ==")
    for k in c.KINDS:
        r = c.scenario_rename_edit(k)
        say(f"  {k:15s} id paths on B {r['id_paths_B']}  refs {sorted(set(r['resolve'].values()))}  misdirect "
            f"{r['misdirect']}  phone edit kept {r['phone_edit_kept']}  items B {r['items_B']}")
    say("\n== S2 concurrent renames (A: Kitchen.md, offline C: Kitchen ideas.md) ==")
    for k in c.KINDS:
        r = c.scenario_concurrent_rename(k)
        say(f"  {k:15s} id paths on B {r['id_paths_B']}  refs {sorted(set(r['resolve'].values()))}  misdirect "
            f"{r['misdirect']}")
    say("\n== S3 first-assignment race: A and offline C each give id-less Trip.md an id and cite it ==")
    for k in c.KINDS:
        for last in "CA":
            for mode in ("none", "detect", "create-with-id", "derived"):
                r = c.scenario_race(k, mode, last)
                say(f"  {k:15s} last={last} {mode:15s} ids {r['ids_distinct']}  B files {j(r['files_B'])}")
                say(f"  {'':15s} refs {j(r['refs'])}  misdirect {r['misdirect']}  detected on "
                    f"{r['detected_on']}  after a person on B {j(r['after_person_on_B'])}")
            r = c.scenario_race(k, "derived", last, phone_edits=True)
            say(f"  {k:15s} last={last} derived+phone-edit ids {r['ids_distinct']} refs {j(r['refs'])} "
                f"detected on {r['detected_on']}")
    say("\n== S4 path reuse: agent saved Untitled.md by path+revision; renamed; a new Untitled.md ==")
    for k in c.KINDS:
        for rev in ("hash", "hash+inode"):
            for same in (True, False):
                for where in ("local", "remote"):
                    r = c.scenario_path_reuse(k, rev, same, where)
                    say(f"  {k:15s} rev={rev:10s} bytes={'identical' if same else 'distinct':9s} "
                        f"rename+create {where:6s}: {r['agent_write']:13s} edit landed in the new note on "
                        f"{r['edit_landed_in_new_Untitled_on']}")
            say(f"  {k:15s} rev={rev:10s} carrier re-downloads identical bytes (new inode): "
                f"{c.scenario_false_refusal(k, rev)['agent_write']}")
    say("\n== S5 duplicate ids ==")
    for k in c.KINDS:
        for v in ("finder-copy", "finder-copy-hold0", "template", "copy-then-obsidian-delete",
                  "copy-then-finder-delete"):
            r = c.scenario_duplicates(k, v)
            say(f"  {k:15s} {v:26s} B paths {r['id_paths_B']} refs {sorted(set(r['resolve'].values()))} "
                f"to another note {r['to_other_note']} engine rewrites {r['engine_rewrites']} items B {r['items_B']}")
    say("\n== S6 table rows to a fresh peer (duplicated segments, shuffled arrival, evicted segments, offline) ==")
    for k in c.KINDS:
        say(f"  {k:15s} {j(c.scenario_fresh_peer(k))}")
    say("\n== S7 absence: X Finder-deleted on A, Y evicted on C (and never downloaded on fresh F), "
        "Z deleted in Obsidian on A ==")
    for k in c.KINDS:
        say(f"  {k:15s} {j(c.scenario_absence(k))}")
    say("\n== S8 ablation: resolve an id through the last binding without reading the header ==")
    for k in c.KINDS:
        say(f"  {k:15s} engine {j(c.scenario_naive_binding(k, False))}  naive {j(c.scenario_naive_binding(k, True))}")


KEYS = ("scan_mutations", "engine_deletes", "automatic_id_rewrites", "misdirect_pre", "misdirect_pre_silent",
        "misdirect_post", "race_truths", "race_lost_ids", "agent_misdirect_path", "agent_misdirect_id",
        "fresh_missing_ops", "fresh_table_unequal", "tables_unequal", "markdown_ops_in_log", "fresh_dup_skips",
        "ops_total", "not_converged", "settled_without_item", "lost_citation_lines")


def summarize(agg):
    tot = {k: 0 for k in KEYS}
    refs, items, race_pre, race_post, causes, causes_post, agent, v10, dels = {}, {}, {}, {}, {}, {}, {}, {}, {}
    for a in agg.values():
        for k in KEYS:
            tot[k] += a[k]
        for src, dst in ((a["refs_pre"], refs), (a["items"], items), (a["race_refs_pre"], race_pre),
                         (a["race_refs_post"], race_post), (a["misdirect_cause_pre"], causes),
                         (a["misdirect_cause_post"], causes_post), (a["agent"], agent), (a["v10"], v10),
                         (a["del_causes"], dels)):
            for k, v in src.items():
                dst[k] = dst.get(k, 0) + v
    return tot, refs, items, race_pre, race_post, causes, causes_post, agent, v10, dels


def batches():
    runs = [("default", "adversarial", {}), ("default", "calm", {}),
            ("hold_scans=0", "adversarial", {"hold_scans": 0}),
            ("no tombstone ids, no id-left", "adversarial", {"tombstone_ids": False, "id_left": False}),
            ("no placeholder metadata check", "adversarial", {"placeholder_meta": False}),
            ("detection off (receipts, conflict copies)", "adversarial",
             {"detect_receipt": False, "detect_copy": False}),
            ("create with id (plainkeep-made notes)", "adversarial", {"create_with_id": True}),
            ("create with id (plainkeep-made notes)", "calm", {"create_with_id": True}),
            ("derived ids (0.10 F4)", "adversarial", {"id_mode": "derived"}),
            ("derived ids + create with id", "calm", {"id_mode": "derived", "create_with_id": True}),
            ("items not replicated (device-local)", "adversarial", {"replicate_items": False}),
            ("not sticky", "adversarial", {"sticky": False}),
            ("naive binding", "adversarial", {"naive_binding": True}),
            ("path revision = hash only", "adversarial", {"revision": "hash"})]
    for name, prof, pol in runs:
        t0 = time.time()
        agg = c.random_batch(seeds=range(1, 51), policy_fn=lambda pol=pol: c.Policy(**pol), profile=prof)
        tot, refs, items, race_pre, race_post, causes, causes_post, agent, v10, dels = summarize(agg)
        n = sum(a["histories"] for a in agg.values())
        say(f"\n== RANDOM {name} / {prof}: {n} histories (50 seeds x {len(agg)} carriers), {time.time() - t0:.1f} s ==")
        say("  totals " + j(tot))
        say("  refs at quiescence, before any person answers (all devices) " + j(refs))
        say("  refs to ids that lost a first-assignment race: before " + j(race_pre) + " after a person on B " +
            j(race_post))
        say("  misdirect causes before " + j(causes) + " after " + j(causes_post))
        say("  attention items raised (all devices) " + j(items))
        say("  agent writes " + j(agent))
        say("  deletes by cause " + j(dels))
        if name == "default":
            say("  0.10 oracle over B's open items " + j(v10))
            for k, a in agg.items():
                rp = a["refs_pre"]
                tr = sum(rp.values()) or 1
                say(f"   {k:15s} ok {100 * rp.get('ok', 0) / tr:4.1f}%  held {100 * sum(v for x, v in rp.items() if x.startswith(('held', 'agent-held'))) / tr:4.1f}%"
                    f"  missing/deleted {100 * (rp.get('missing', 0) + rp.get('deleted', 0)) / tr:4.1f}%  merged-by-carrier"
                    f" {rp.get('merged-by-carrier', 0)}  misdirect {a['misdirect_pre']}  races {a['race_truths']}"
                    f" lost ids {a['race_lost_ids']}  items/history "
                    f"{sum(a['items'].values()) / a['histories']:.1f}  conflicts {a['stats'].get('carrier-conflict', 0)}")


if __name__ == "__main__":
    rc = tests()
    scenarios()
    batches()
    with open(os.path.join(HERE, "raw_carrier11.txt"), "w") as f:
        f.write("\n".join(OUT) + "\n")
    say("\nALL OK" if rc == 0 else "\nTESTS FAILED")
    sys.exit(rc)
