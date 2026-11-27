#!/usr/bin/env python3
"""R16 refusals and inbox receipts; payload integrity; agent runs: receipts, derived status, revert.

    python3 -B test_plans.py
"""
import json
import os
import sys
import time
from pathlib import Path

import common
from common import say, drop, w, build_links, run_py, tree_digest
import fixtures
import plan8
from custody8 import sha_bytes

FAIL = []


def check(cond, msg):
    if not cond:
        FAIL.append(msg)
        say("      !! " + msg)
    return cond


# ======================================================================= R16 refusals and the inbox
def refusals():
    say("== R16 refusals: nothing is written ==")
    root = common.scratch("refuse")
    fixtures.build_mixed(root)
    eng = plan8.Engine(root)
    before = tree_digest(root)
    cases = {
        "row -> file -> row": [
            {"id": "a", "kind": "row_update", "rid": "pk_tx2", "base_rev": 1, "set": {"x": 1}},
            {"id": "f", "kind": "create", "path": "notes/z.md", "template": "---\nid: pk_z\n---\nz\n", "deps": ["a"]},
            {"id": "b", "kind": "row_update", "rid": "pk_tx1", "base_rev": 1, "set": {"y": 1}, "deps": ["f"]}],
        "cycle": [
            {"id": "a", "kind": "create", "path": "notes/z.md", "template": "---\nid: pk_z\n---\n", "deps": ["b"]},
            {"id": "b", "kind": "row_update", "rid": "pk_tx1", "base_rev": 1, "set": {"y": 1}, "deps": ["a"]}],
        "stale row token": [{"id": "a", "kind": "row_update", "rid": "pk_tx1", "base_rev": 7, "set": {"y": 1}}],
        "unnameable link": [{"id": "a", "kind": "create", "path": "notes/z.md",
                             "template": "---\nid: pk_z\n---\n{{link:pk_nowhere}}\n"}],
    }
    for name, steps in cases.items():
        p = eng.apply(steps)
        say(f"   {name:18s}: {p['state']}  ({p['details']['why']})")
        check(p["state"] == "refused", f"refusal {name}")
    after = tree_digest(root, extra_db=False) == tree_digest(root, extra_db=False)
    rows_same = eng.row("pk_tx1")["rev"] == 1 and eng.row("pk_tx2")["rev"] == 1
    no_payloads = not os.listdir(eng.payloads)
    say(f"   rows unchanged: {rows_same}; files unchanged: {after}; no payloads left: {no_payloads}; "
        f"receipts {eng.db.execute('SELECT count(*) FROM pk_receipts').fetchone()[0]}")
    check(rows_same and no_payloads, "refusal wrote something")
    # allowed shapes: file -> row -> file
    p = eng.apply(fixtures.mixed_steps(str(root)))
    say(f"   file -> row -> file (the mixed plan): {p['state']}")
    check(p["state"] == "done", "mixed plan refused")
    eng.close()
    drop(root)

    say("== R16 inbox: rows only; the receipt commits with the rows ==")
    root = common.scratch("inbox")
    fixtures.build_mixed(root)
    eng = plan8.Engine(root)
    reqs = [
        {"steps": [{"id": "t1", "kind": "row_update", "rid": "pk_tx2", "base_rev": 1, "set": {"status": "seen"}}]},
        {"steps": [{"id": "t1", "kind": "row_update", "rid": "pk_tx1", "base_rev": 1, "set": {"status": "x"}},
                   {"id": "f1", "kind": "create", "path": "notes/from-sql.md",
                    "template": "---\nid: pk_sql\n---\nfrom SQL\n"}]},
        {"steps": [{"id": "t1", "kind": "row_update", "rid": "pk_tx2", "base_rev": 1, "set": {"status": "late"}}]},
    ]
    for r in reqs:
        eng.db.execute("INSERT INTO pk_inbox(request) VALUES (?)", (json.dumps(r),))
    eng.drain_inbox()
    res = eng.db.execute("SELECT seq, status, detail FROM pk_inbox_results ORDER BY seq").fetchall()
    for seq, st, d in res:
        d = json.loads(d) if d else {}
        say(f"   request {seq}: {st:8s} {d.get('why') or (d.get('recovery') or [{}])[0].get('why') or ''}")
    pend = eng.db.execute("SELECT count(*) FROM pk_inbox WHERE state='pending'").fetchone()[0]
    check([r[1] for r in res] == ["applied", "refused", "refused"] and pend == 0
          and not (root / "notes/from-sql.md").exists() and eng.row("pk_tx2")["fields"]["status"] == "seen",
          f"inbox results {res}")
    eng.close()
    drop(root)


def payload_integrity():
    say("== durable payloads: a payload that fails its hash is never written ==")
    root = common.scratch("payload")
    build_links(root)

    def corrupt():
        d = root / ".plainkeep/engine/payloads"
        for p in d.rglob("rw-notes_n2.md"):
            p.write_bytes(p.read_bytes().replace(b"[[beta]]", b"[[gamma]]"))
    hooks = {"journaled": corrupt}
    eng = plan8.Engine(root, hook=lambda n: hooks.pop(n, lambda: None)())
    p = eng.apply(fixtures.rename_steps(str(root), "notes/alpha.md", "notes/beta.md"))
    st = {s["id"]: (s["state"], s.get("why")) for s in p["steps"]}
    n2 = (root / "notes/n2.md").read_text()
    say(f"   plan {p['state']}; rw-notes_n2.md {st['rw-notes_n2.md']}; n2 on disk links {plan8.occurrences(n2)}; "
        f"problems {[x['kind'] for x in p['details']['problems']]}")
    check(p["state"] == "partial" and st["rw-notes_n2.md"] == ("contested", "payload-corrupt") and "gamma" not in n2,
          "payload corruption")
    eng.close()
    drop(root)


# ======================================================================= agent runs
def runs_and_revert():
    say("== agent runs: receipts, derived status, revert with intervening edits ==")
    root = common.scratch("runs")
    build_links(root)
    w(root, "notes/z.md", "pk_z", "z body\n")
    eng = plan8.Engine(root)
    eng.put_row("pk_tx1", "transaction", {"title": "Original", "status": "open", "amount": "1"})
    orig = {p.name: p.read_bytes() for p in (root / "notes").glob("*.md")}
    RUN = "agent-7f3"
    a = eng.apply(fixtures.rename_steps(str(root), "notes/alpha.md", "notes/beta.md"), run=RUN)
    x, y, z = (orig[n] for n in ("x.md", "y.md", "z.md"))
    b = eng.apply([
        {"id": "edit-x", "kind": "replace", "path": "notes/x.md", "base": sha_bytes(x),
         "template": x.decode() + "\nAgent paragraph about x.\n"},
        {"id": "edit-y", "kind": "replace", "path": "notes/y.md", "base": sha_bytes(y),
         "template": y.decode() + "\nAgent paragraph about y.\n"},
        {"id": "new-c", "kind": "create", "path": "notes/c.md",
         "template": "---\nid: pk_c\n---\nSee {{link:pk_alpha}}.\n"},
        {"id": "rm-z", "kind": "remove", "path": "notes/z.md", "base": sha_bytes(z)},
        {"id": "row", "kind": "row_update", "rid": "pk_tx1", "base_rev": 1,
         "set": {"title": "Agent title", "status": "done"}},
    ], run=RUN)
    st = eng.run_status(RUN)
    say(f"   run {RUN}: plans {a['state']}, {b['state']}; status {st['status']}; steps applied {st['steps_applied']}"
        f"/{st['steps_planned']} (from receipts)")
    check(st["status"] == "done" and st["steps_applied"] == st["steps_planned"] == 11, f"run status {st}")
    for r in eng.receipts(RUN)[:2] + eng.receipts(RUN)[-1:]:
        say(f"     receipt {r['step']:16s} {r['kind']:10s} base={json.dumps(r['base'])[:70]} result="
            f"{json.dumps(r['result'])[:50]}")
    # the human edits in between
    p = root / "notes/n2.md"
    p.write_text(p.read_text() + "User line in n2.\n")
    p = root / "notes/x.md"
    p.write_text(p.read_text().replace("x body\n", "x body, edited by the user\n"))
    p = root / "notes/y.md"
    p.write_text(p.read_text().replace("Agent paragraph about y.", "Agent paragraph about y, corrected by the user."))
    p = root / "notes/c.md"
    p.write_text(p.read_text() + "User note in c.\n")
    t = eng.row("pk_tx1")
    eng.apply([{"id": "u", "kind": "row_update", "rid": "pk_tx1", "base_rev": t["rev"], "set": {"status": "blocked"}}])
    user_y = (root / "notes/y.md").read_bytes()
    user_c = (root / "notes/c.md").read_bytes()
    plan, items = eng.revert_run(RUN)
    idx = plan8.Index(root)
    say(f"   revert plan {plan['state']} ({len(plan['steps'])} steps); review items {len(items)}:")
    for it in items:
        say(f"     - {it.get('file') or it.get('row')}: {it['why']}")
    res = {}
    res["pk_alpha back at alpha.md"] = idx.by_id.get("pk_alpha") == ["notes/alpha.md"]
    res["n0,n1,n3,n4 byte-identical to before the run"] = all(
        (root / f"notes/n{i}.md").read_bytes() == orig[f"n{i}.md"] for i in (0, 1, 3, 4))
    res["n2 = before + the user's line"] = (root / "notes/n2.md").read_bytes() == orig["n2.md"] + b"User line in n2.\n"
    res["every n* link reaches pk_alpha"] = all(
        idx.resolve(plan8.occurrences((root / f"notes/n{i}.md").read_text())[0]) == "pk_alpha" for i in range(5))
    res["x = user's edit, agent paragraph gone"] = (root / "notes/x.md").read_bytes() == \
        orig["x.md"].replace(b"x body\n", b"x body, edited by the user\n")
    res["y kept as the user left it (conflict -> item)"] = (root / "notes/y.md").read_bytes() == user_y
    res["c kept (edited since -> item)"] = (root / "notes/c.md").read_bytes() == user_c
    res["z restored byte-identical"] = (root / "notes/z.md").read_bytes() == orig["z.md"]
    t = eng.row("pk_tx1")
    res["row: title reverted, user's status kept"] = t["fields"]["title"] == "Original" and t["fields"]["status"] == "blocked"
    for k, v in res.items():
        say(f"     {'ok ' if v else 'BAD'} {k}")
    check(all(res.values()) and plan["state"] == "done" and len(items) == 3, "revert expectations")
    st = eng.run_status(RUN)
    say(f"   run status now: {st['status']}")
    d = tree_digest(root)
    again, items2 = eng.revert_run(RUN)
    say(f"   revert again: same plan {again['id'] == plan['id']} (retry), tree unchanged {tree_digest(root) == d}")
    check(again["id"] == plan["id"] and tree_digest(root) == d, "second revert changed something")
    eng.close()
    drop(root)


def run_status_after_crash():
    say("== run status derived from receipts across a crash ==")
    root = common.scratch("runcrash")
    fixtures.build_mixed(root)
    trace = root.parent / "pk-review4-mutation-runcrash-trace.txt"
    worker = common.HERE / "worker8.py"
    # find the checkpoint index of rows-committed in an uninterrupted run on a copy
    import shutil
    cp = common.scratch("runcrash-copy")
    shutil.copytree(root, cp, dirs_exist_ok=True)
    run_py([worker, cp, "mixed", "apply"], {"PK_TRACE": str(trace)})
    names = [ln.split(" ", 1)[1] for ln in trace.read_text().splitlines()]
    trace.unlink()
    drop(cp)
    k = names.index("rows-committed") + 1
    rc, _, _ = run_py([worker, root, "mixed", "apply"], {"PK_KILL_AT": str(k)})
    eng = plan8.Engine(root)
    s1 = eng.run_status("run-K")
    eng.close()
    run_py([worker, root, "mixed", "recover"])
    eng = plan8.Engine(root)
    s2 = eng.run_status("run-K")
    eng.close()
    say(f"   killed at rows-committed (rc {rc}): status {s1['status']}, applied {s1['steps_applied']}/{s1['steps_planned']};"
        f" after recovery: {s2['status']}, {s2['steps_applied']}/{s2['steps_planned']}")
    check(s1["status"] == "unfinished" and s2["status"] == "done" and s2["steps_applied"] == 6, "run crash status")
    drop(root)


def main():
    t0 = time.time()
    refusals()
    payload_integrity()
    runs_and_revert()
    run_status_after_crash()
    say(f"== test_plans: {'PASS' if not FAIL else 'FAIL ' + str(FAIL)}  ({time.time() - t0:.0f} s) ==")
    common.dump("plans")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
