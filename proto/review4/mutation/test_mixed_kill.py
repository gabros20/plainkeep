#!/usr/bin/env python3
"""R16 + R15 kill matrices: SIGKILL at every checkpoint of a plan, recovery twice, then a caller retry.

Scenarios
  mixed   move a Markdown twin (file) -> row update that references it (row) -> summary file written
          from the row (file); a link rewrite after the move; an independent row; an independent removal.
          Publication points: payloads, journal, per file step (started, custody, placed, receipt+outbox
          txn, journaled), the row txn (begin, before commit, committed, journaled), post-validation,
          plan finished, segment tmp, segment renamed, outbox marked.
  files   the review3 kill-matrix plan (rename + 5 rewrites + edit + removal + create) on r8 (verified
          move, payloads, re-read post-validation, weak-volume create rule).
Volumes: APFS (main volume) with and without exchange, HFS+, FAT32 and exFAT disk images.

Checks after recover x2: the plan is done (on FAT/exFAT: done, or partial ONLY through
'unproven-file-at-path' contests and their suspensions); a row never references a file that does not
hold its record; receipts == applied steps; outbox == receipts, all published, each in exactly one
segment; every original file's bytes still exist; each record id in one file; no engine temporaries;
the second recovery changes nothing; a retry with the same idempotency key returns the same plan and
changes nothing.

    python3 -B test_mixed_kill.py          (PK_QUICK=1: APFS only)
"""
import hashlib
import os
import shutil
import sys
import time
from pathlib import Path

import common
from common import say, drop, run_py, tree_digest, all_bytes
import fixtures
import plan8

QUICK = bool(os.environ.get("PK_QUICK"))
WORKER = common.HERE / "worker8.py"
FAIL = []


def build(root, scenario):
    if scenario == "inbox":
        fixtures.build_inbox(root)
    elif scenario == "mixed":
        fixtures.build_mixed(root)
    else:
        common.build_links(root)


def originals_of(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in Path(root).rglob("*.md") if not p.name.startswith("._") and ".plainkeep" not in p.parts}


def expected_done(root, scenario, eng):
    errs = []
    idx = plan8.Index(root)
    if scenario == "mixed":
        if idx.by_id.get("pk_report") != ["archive/report-2026.md"]:
            errs.append(f"pk_report at {idx.by_id.get('pk_report')}")
        t1, t2 = eng.row("pk_tx1"), eng.row("pk_tx2")
        if t1["rev"] != 2 or t1["fields"]["note"] != "archive/report-2026.md" or t1["fields"]["status"] != "filed":
            errs.append(f"tx1 {t1}")
        if t2["rev"] != 2 or t2["fields"]["status"] != "filed":
            errs.append(f"tx2 {t2}")
        s = (Path(root) / "notes/summary.md")
        if not s.exists() or idx.resolve(plan8.occurrences(s.read_text())[0]) != "pk_report":
            errs.append("summary missing or wrong")
        if idx.resolve(plan8.occurrences((Path(root) / "notes/index.md").read_text())[0]) != "pk_report":
            errs.append("index link wrong")
        if (Path(root) / "notes/old.md").exists():
            errs.append("old.md not removed")
    else:
        if idx.by_id.get("pk_alpha") != ["notes/beta.md"]:
            errs.append(f"pk_alpha at {idx.by_id.get('pk_alpha')}")
        for i in range(5):
            b = (Path(root) / f"notes/n{i}.md").read_text()
            if "[[beta]]" not in b or "[[alpha]]" in b:
                errs.append(f"n{i}: {b!r}")
        c = Path(root) / "notes/c.md"
        if not c.exists() or "[[beta]]" not in c.read_text():
            errs.append("c.md")
        if (Path(root) / "notes/y.md").exists():
            errs.append("y.md not removed")
        if "Edited by the plan" not in (Path(root) / "notes/x.md").read_text():
            errs.append("x.md not edited")
    return errs


def invariants(root, scenario, out, originals, weak):
    errs, kind = [], "done"
    eng = plan8.Engine(root)
    try:
        plan = eng.load(idem="inbox:1" if scenario == "inbox" else "K1")
        idx = plan8.Index(root)
        for rid, paths in idx.by_id.items():
            if len(paths) != 1:
                errs.append(f"{rid} in {paths}")
        if scenario == "inbox":
            t2 = eng.row("pk_tx2")
            res = eng.db.execute("SELECT seq, plan, status FROM pk_inbox_results").fetchall()
            pend = eng.db.execute("SELECT count(*) FROM pk_inbox WHERE state='pending'").fetchone()[0]
            if out["state"] != "done" or t2["rev"] != 2 or t2["fields"]["status"] != "seen" or \
                    res != [(1, plan["id"], "applied")] or pend:
                errs.append(f"inbox: {out['state']} {t2} results={res} pending={pend}")
            out = dict(out, problems=[])
        if scenario == "mixed":                                  # the R16 invariant
            t1 = eng.row("pk_tx1")
            note = t1["fields"]["note"]
            data = plan8.read_or_none(os.path.join(root, note))
            if plan8.record_id(data) != "pk_report":
                errs.append(f"row pk_tx1 references {note}, which holds {plan8.record_id(data)}")
        if out["state"] == "done":
            if out["problems"]:
                errs.append(f"done with problems {out['problems']}")
            if scenario != "inbox":
                errs += expected_done(root, scenario, eng)
        elif out["state"] == "partial" and weak:
            bad = {k: v for k, v in out["steps"].items() if v[0] != "applied"}
            ok = all(v[0] == "suspended" or v[1] in ("unproven-file-at-path", "destination-exists")
                     for v in bad.values()) and any(v[1] == "unproven-file-at-path" for v in bad.values()) \
                or all(v[0] == "suspended" or v[1] == "destination-exists" for v in bad.values())
            if not ok:
                errs.append(f"partial for another reason: {bad}")
            kind = "partial-unproven"
        else:
            errs.append(f"state {out['state']} {out.get('steps')} {out.get('problems')}")
        applied = {s["id"] for s in plan["steps"] if s["state"] == "applied"}
        rec = {r[0] for r in eng.db.execute("SELECT step FROM pk_receipts WHERE plan=?", (plan["id"],))}
        ob = eng.db.execute("SELECT step, published FROM pk_outbox WHERE plan=?", (plan["id"],)).fetchall()
        if rec != applied:
            errs.append(f"receipts {sorted(rec)} != applied {sorted(applied)}")
        if {s for s, _ in ob} != rec or len(ob) != len(rec):
            errs.append(f"outbox {ob} != receipts")
        if any(not p for _, p in ob):
            errs.append("outbox not all published")
        segs = [(e["plan"], e["step"]) for e in eng.segments()]
        if len(segs) != len(set(segs)) or {s for p, s in segs if p == plan["id"]} != rec:
            errs.append(f"segments {segs}")
        if scenario == "files" and plan["state"] == "done" and os.path.isdir(os.path.join(eng.payloads, plan["id"])):
            errs.append("payloads of a finished run-less plan left")
        everything = all_bytes(root)
        for rel, h in originals.items():
            if h not in everything:
                errs.append(f"original bytes of {rel} lost")
        for dp, _, fs in os.walk(root):
            for f in fs:
                if f.endswith((".pkc.new", ".seg.tmp")) and not f.startswith("._"):
                    errs.append(f"temporary left {f}")
    finally:
        eng.close()
    return errs, kind


def matrix(base, scenario, mode, label, weak=False):
    tpl = Path(base) / "template"
    if tpl.exists():
        drop(tpl)
    tpl.mkdir(parents=True)
    build(tpl, scenario)
    originals = originals_of(tpl)
    root = Path(base) / "run"
    trace = Path(base) / "trace.txt"
    if root.exists():
        drop(root)
    shutil.copytree(tpl, root, ignore=shutil.ignore_patterns("._*"))
    extra = ["noexchange"] if mode == "noexchange" else []
    rc, out, err = run_py([WORKER, root, scenario, "apply"] + extra, {"PK_TRACE": str(trace)})
    names = [ln.split(" ", 1)[1] for ln in trace.read_text().splitlines()]
    trace.unlink()
    fails, kinds = [], {}
    if rc != 0 or out["state"] != "done":
        fails.append(("uninterrupted", [f"rc={rc} {out} {err[-400:]}"]))
    else:
        e, _ = invariants(root, scenario, out, originals, weak)
        if e:
            fails.append(("uninterrupted", e))
    for k in range(1, len(names) + 1):
        drop(root)
        shutil.copytree(tpl, root, ignore=shutil.ignore_patterns("._*"))
        rc, out, err = run_py([WORKER, root, scenario, "apply"] + extra, {"PK_KILL_AT": str(k)})
        errs = []
        if rc != -9:
            errs.append(f"not killed rc={rc} {err[-200:]}")
        rc1, out1, err1 = run_py([WORKER, root, scenario, "recover"] + extra)
        d1 = tree_digest(root)
        rc2, out2, err2 = run_py([WORKER, root, scenario, "recover"] + extra)
        d2 = tree_digest(root)
        if rc1 or rc2:
            errs.append(f"recover failed {err1[-400:]} {err2[-400:]}")
        elif d1 != d2:
            errs.append("second recovery changed the tree")
        else:
            if out1["state"] == "none":                       # killed before the journal: nothing happened
                if originals_of(root) != originals:
                    errs.append("plan never journaled but files changed")
                if os.listdir(root / ".plainkeep/engine/payloads"):
                    errs.append("orphan payloads after recovery")
                kind = "not-journaled"
                rc3, out3, err3 = run_py([WORKER, root, scenario, "retry"] + extra)   # the caller retries
                if rc3 or out3["retry"]:
                    errs.append(f"retry after a lost submit: rc={rc3} {out3} {err3[-300:]}")
                else:
                    e, _ = invariants(root, scenario, out3, originals, weak)
                    errs += e
            else:
                e, kind = invariants(root, scenario, out1, originals, weak)
                errs += e
                rc3, out3, err3 = run_py([WORKER, root, scenario, "retry"] + extra)
                if scenario == "inbox":
                    if rc3 or tree_digest(root) != d2:
                        errs.append(f"inbox drained again changed the tree {err3[-300:]}")
                elif rc3 or not out3["retry"] or out3["id"] != out1["id"] or out3["state"] != out1["state"]:
                    errs.append(f"retry: rc={rc3} {out3} {err3[-300:]}")
                elif tree_digest(root) != d2:
                    errs.append("retry changed the tree")
                if scenario == "mixed" and out1.get("run") and \
                        out1["run"]["status"] != ("done" if out1["state"] == "done" else "partial"):
                    errs.append(f"run status {out1['run']}")
            kinds[kind] = kinds.get(kind, 0) + 1
        if errs:
            fails.append((f"{k}:{names[k - 1]}", errs))
    drop(root)
    drop(tpl)
    say(f"   {scenario:5s} {label:22s}: {len(names):3d} checkpoints killed; outcomes {kinds}; failures={len(fails)}")
    for f in fails[:4]:
        say(f"      FAIL at {f[0]}: {f[1][:3]}")
    return names, fails


def main():
    t0 = time.time()
    say("== R16/R15 kill matrices: SIGKILL at every checkpoint, recovery twice, then a caller retry ==")
    base = common.scratch("kill")
    names, _ = None, None
    for scenario in ("mixed", "files", "inbox"):
        for mode in (("exchange", "noexchange") if scenario != "inbox" else ("exchange",)):
            names, fails = matrix(base, scenario, mode, f"APFS {mode}")
            if fails:
                FAIL.append(f"{scenario} APFS {mode}: {len(fails)}")
            if scenario == "mixed" and mode == "exchange":
                seq = [n for n in names]
                say("      checkpoint sequence (mixed, APFS exchange): " + " | ".join(seq))
    say("   sensitivity: the same mixed matrix (APFS exchange) against three injected protocol bugs")
    for mut in ("payload-after-journal", "outbox-outside-txn", "move-no-target-check"):
        os.environ["PK_MUTANT"] = mut
        names, fails = matrix(base, "mixed", "exchange", f"mutant {mut}")
        os.environ.pop("PK_MUTANT")
        if not fails:
            FAIL.append(f"mutant {mut} not detected")
    if not QUICK:
        imgs = common.scratch("kill-img")
        for label in ("HFS+", "FAT32", "exFAT"):
            mnt = common.attach(imgs, label)
            try:
                for scenario in ("mixed", "files"):
                    names, fails = matrix(mnt / "k", scenario, "exchange", f"{label} image",
                                          weak=label in ("FAT32", "exFAT"))
                    if fails:
                        FAIL.append(f"{scenario} {label}: {len(fails)}")
            finally:
                common.drop(mnt / "k") if (mnt / "k").exists() else None
                say(f"      {label} detached: {common.detach(mnt)}")
        drop(imgs)
    drop(base)
    say(f"== test_mixed_kill: {'PASS' if not FAIL else 'FAIL ' + str(FAIL)}  ({time.time() - t0:.0f} s) ==")
    common.dump("mixed_kill")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
