#!/usr/bin/env python3
"""Reproductions 1a-1e on the copied 0.7 code (v07/), then the same cases on r8 (custody8 + plan8).

1a  writable shared mmap, descriptor closed, file removed through custody; sweep after retention;
    a later write through the mapping (+ msync)
1b  FAT32 / exFAT image: create interrupted after O_EXCL open; the path then holds a foreign file
    that is a prefix of the staged bytes (empty, or a stub); recovery
1c  at the move-checked hook alpha.md is replaced by a different record (the user renamed alpha.md
    to alpha-old.md and made a new alpha.md)
1d  after the rewrites, a reference is changed back to [[alpha]] and alpha.md is filled with another
    record; post-validation
1e  mixed plan: a row depends on a file move that becomes contested (a foreign file takes the
    destination after the journal)
R15 render: a folder-scoped name registered for another record ("beta" in projects/) whose file
    appears after the plan

    python3 -B test_repro.py        (PK_QUICK=1: fewer trials, no disk images)
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import common
from common import say, drop, w, build_links, find_marker, run_py
import custody8
import fixtures
import plan8

V07C, V07K = common.v07()
QUICK = bool(os.environ.get("PK_QUICK"))
TRIALS = 3 if QUICK else 5
FAIL = []


def check(cond, msg):
    if not cond:
        FAIL.append(msg)
        say("      !! " + msg)


# ======================================================================= 1a
def mmap_writer(path, delay, marker, hold=300):
    p = subprocess.Popen([sys.executable, "-B", str(common.HERE / "mmap_proc.py"), str(path), str(delay), marker,
                          str(hold)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "READY"
    return p


def go(p):
    p.stdin.write("GO\n")
    p.stdin.flush()
    line = p.stdout.readline().strip()
    p.wait()
    return line


def one_1a(impl, n, evidence="fd+map"):
    root = common.scratch(f"1a-{impl}-{evidence}-{n}")
    rel = "notes/x.md"
    w(root, rel, "pk_x", "body\n" + "." * 200 + "\n")
    marker = f"MMAP-{impl}-{n}"
    out = {}
    try:
        if impl == "v07":
            s = V07C.Store(root, retention=0.5, open_check=True)
        else:
            hf = (lambda t: custody8.holders(t, maps=False)) if evidence == "fd-only" else None
            s = custody8.Store(root, policy=custody8.RetentionPolicy(keep_seconds=0.5, budget_bytes=1 << 20),
                               holders_fn=hf)
        base = V07C.sha(root / rel)
        mm = mmap_writer(root / rel, 0, marker, hold=200)
        r = s.remove(rel, base, "op", "x")
        assert r["outcome"] == "applied", r
        released = busy = 0
        t_end = time.monotonic() + 1.5
        while time.monotonic() < t_end:
            o = s.sweep()
            released += o["released"]
            busy += o["busy"]
            time.sleep(0.05)
        out.update(sweep_released=released, sweep_busy=busy)
        if impl == "r8":
            a = s.cleanup(mode="auto")
            out["auto"] = a["refused"]
            e = s.cleanup(mode="explicit", approved=True)
            out["explicit_released"] = len(e["released"])
            out["explicit_kept"] = [k["why"] for k in e["kept"]]
            out["guarantee"] = e["guarantee"]
            out["scan_ms"] = e.get("holder_scan_ms")
        out["msync"] = go(mm)
        o = s.sweep()
        out["candidates_after"] = o["candidates"]
        out["found"] = find_marker(root, marker)
        if impl == "r8":
            e2 = s.cleanup(mode="explicit", approved=True)        # after the mapping is gone
            out["after_exit_kept"] = [k["why"] for k in e2["kept"]]
            out["after_exit_released"] = len(e2["released"])
            out["status"] = s.status()
        return out
    finally:
        drop(root)


def repro_1a():
    say("== 1a  writable shared mapping, descriptor closed, file removed through custody ==")
    for impl, ev in (("v07", "-"), ("r8", "fd+map"), ("r8", "fd-only")):
        lost = 0
        outs = [one_1a(impl, n, ev) for n in range(TRIALS)]
        lost = sum(o["found"] is None for o in outs)
        o = outs[0]
        if impl == "v07":
            say(f"   v07 (retention 0.5 s, holder gate = descriptors): sweep released={sum(x['sweep_released'] for x in outs)}"
                f" busy={sum(x['sweep_busy'] for x in outs)}; mmap write {o['msync']}; LOST {lost}/{TRIALS}")
            check(lost == TRIALS, "1a not reproduced on v07")
        elif ev == "fd+map":
            say(f"   r8  (keep 0.5 s, retention by default): sweep released={sum(x['sweep_released'] for x in outs)};"
                f" auto cleanup: {o['auto']!r}")
            say(f"       explicit approved cleanup while mapped: released={sum(x['explicit_released'] for x in outs)}"
                f" kept={o['explicit_kept']} (holder scan {o['scan_ms']} ms; {o['guarantee']})")
            say(f"       mmap write {o['msync']} -> candidates={o['candidates_after']} found in {o['found']}; LOST {lost}/{TRIALS};"
                f" after the writer exits cleanup keeps it: {o['after_exit_kept']}")
            check(lost == 0 and all(x["sweep_released"] == 0 and x["explicit_released"] == 0 for x in outs),
                  "1a r8 lost or released")
        else:
            rel_n = sum(x["explicit_released"] for x in outs)
            say(f"   r8 control, explicit cleanup with DESCRIPTOR-ONLY evidence (the v07 gate): released={rel_n}; "
                f"LOST {lost}/{TRIALS}  -> why release needs mapping evidence and is never automatic here")


# ======================================================================= 1b
TPL_BYTES = ("---\nid: pk_c\n---\n" + "Created by the plan. " * 40 + "\n").encode()


def repro_1b(label, mnt):
    worker = common.HERE / "fat_worker.py"
    res = {}
    for impl in ("v07", "r8"):
        for foreign in ("none", "editor-empty", "stub-prefix"):
            root = mnt / f"1b-{impl}-{foreign}"
            if root.exists():
                drop(root)
            (root / "notes").mkdir(parents=True)
            trace = mnt / "trace.txt"
            rc, out, err = run_py([worker, impl, root, "apply"], {"PK_TRACE": str(trace)})
            names = [ln.split(" ", 1)[1] for ln in trace.read_text().splitlines()]
            trace.unlink()
            k = names.index("fallback-excl-open") + 1
            drop(root)
            (root / "notes").mkdir(parents=True)
            rc, out, err = run_py([worker, impl, root, "apply"], {"PK_KILL_AT": str(k)})
            assert rc == -9, (rc, err[-300:])
            c = root / "notes/c.md"
            left = c.read_bytes()
            ed = None
            if foreign == "editor-empty":
                # an editor saves a NEW c.md: create, (holds the descriptor), writes its text after recovery
                c.unlink()
                ed = os.open(c, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o644)
            elif foreign == "stub-prefix":
                c.unlink()
                c.write_bytes(TPL_BYTES[:14])                         # "---\nid: pk_c\n" from another tool
            ino_foreign = os.lstat(c).st_ino
            rc1, out1, err1 = run_py([worker, impl, root, "recover"])
            assert rc1 == 0, err1[-500:]
            editor_text = b"My own new note, typed in an editor.\n"
            if ed is not None:
                os.pwrite(ed, editor_text, 0)
                os.close(ed)
            final = c.read_bytes()
            if foreign == "editor-empty":
                verdict = "editor's" if final == editor_text else ("engine's" if final == TPL_BYTES else "MIXED")
            elif foreign == "stub-prefix":
                verdict = "stub kept" if final == TPL_BYTES[:14] else ("TAKEN OVER (completed)" if final == TPL_BYTES
                                                                      else "other")
            else:
                verdict = "engine's" if final == TPL_BYTES else ("empty" if final == b"" else "other")
            payload_kept = any(TPL_BYTES == p.read_bytes() for p in root.rglob("*") if p.is_file()
                               and ".plainkeep" in p.parts and not p.name.startswith("._"))
            res[(impl, foreign)] = (out1["state"], out1["steps"]["new-c"], verdict, len(left), payload_kept)
            say(f"   {label:5s} {impl}  foreign={foreign:12s} left by kill={len(left)} B; recovery -> {out1['state']}"
                f" {out1['steps']['new-c']}; c.md is {verdict}; ino {ino_foreign}; planned bytes kept in engine state:"
                f" {payload_kept}")
            drop(root)
    check(res[("v07", "editor-empty")][0] == "done" and res[("v07", "editor-empty")][2] == "MIXED",
          f"1b {label} v07 editor case not reproduced {res[('v07', 'editor-empty')]}")
    check(res[("v07", "stub-prefix")][2].startswith("TAKEN"), f"1b {label} v07 stub not reproduced")
    for f in ("editor-empty", "stub-prefix", "none"):
        st, step, verdict, _, kept = res[("r8", f)]
        check(st == "partial" and step == ["contested", "unproven-file-at-path"] and kept,
              f"1b {label} r8 {f}: {res[('r8', f)]}")
    check(res[("r8", "editor-empty")][2] == "editor's" and res[("r8", "stub-prefix")][2] == "stub kept",
          f"1b {label} r8 foreign bytes not kept")


def fat_ids(label, mnt):
    """A10: what a file id is worth on this volume."""
    d = mnt / "ids"
    d.mkdir()
    p = d / "c.md"
    reuse, n = 0, 20
    for _ in range(n):
        p.write_bytes(b"x" * 100)
        a = os.stat(p).st_ino
        p.unlink()
        p.write_bytes(b"y" * 50)
        b = os.stat(p).st_ino
        p.unlink()
        reuse += a == b
    fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    e0 = os.fstat(fd).st_ino
    os.write(fd, b"z" * 10)
    e1 = os.fstat(fd).st_ino
    os.close(fd)
    say(f"   {label:5s} file ids: written file re-created after delete got the SAME id {reuse}/{n}; "
        f"an O_EXCL empty file's id {e0} becomes {e1} at its first write")
    common.drop(d)
    return reuse, e0 != e1


def remount_ids(label, mnt, dmg_base):
    p = mnt / "e.md"
    fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    a = os.fstat(fd).st_ino
    os.close(fd)
    subprocess.run(["hdiutil", "detach", str(mnt)], capture_output=True, check=True)
    subprocess.run(["hdiutil", "attach", "-nobrowse", "-mountpoint", str(mnt), str(dmg_base / f"{label}.dmg")],
                   capture_output=True, check=True)
    b = os.stat(p).st_ino
    p.unlink()
    say(f"   {label:5s} empty file id before / after remount: {a} / {b} ({'changed' if a != b else 'same'})")
    return a != b


# ======================================================================= 1c
def repro_1c():
    say("== 1c  a different record takes alpha.md between the move's check and the move ==")

    def inject(root):
        def f():
            os.rename(root / "notes/alpha.md", root / "notes/alpha-old.md")
            w(root, "notes/alpha.md", "pk_other", "# A new note the user created as alpha\n")
        return f

    # v07
    root = common.scratch("1c-v07")
    build_links(root)
    hit = inject(root)
    hooks = {"move-checked": hit}
    s = V07C.Store(root, hook=lambda n: hooks.pop(n, lambda: None)())
    plan = V07C.Engine(s).apply(V07C.rename_plan(str(root), "notes/alpha.md", "notes/beta.md"))
    idx = plan8.Index(root)
    n0 = (root / "notes/n0.md").read_text()
    say(f"   v07: plan {plan['state']}, problems {len(plan['problems'])}; notes/beta.md holds "
        f"{idx.by_path.get('notes/beta')}; pk_alpha at {idx.by_id.get('pk_alpha')}; n0 links {plan8.occurrences(n0)}")
    check(plan["state"] == "done" and idx.by_path.get("notes/beta") == "pk_other", "1c not reproduced on v07")
    drop(root)
    # r8: the same moment is after the token check, before the capture
    for when in ("move-intent", "move-taken"):
        root = common.scratch(f"1c-r8-{when}")
        build_links(root)
        hooks = {when: inject(root) if when == "move-intent" else
                 (lambda r=root: w(r, "notes/alpha.md", "pk_other", "# A new note created in the capture window\n"))}
        eng = plan8.Engine(root, hook=lambda n: hooks.pop(n, lambda: None)())
        plan = eng.apply(fixtures.rename_steps(str(root), "notes/alpha.md", "notes/beta.md"))
        eng.close()
        idx = plan8.Index(root)
        mv = [s for s in plan["steps"] if s["id"] == "mv"][0]
        sus = sum(s["state"] == "suspended" for s in plan["steps"])
        probs = plan["details"]["problems"]
        say(f"   r8 ({when:11s}): plan {plan['state']}; move {mv['state']} ({mv.get('why')}); {sus} rewrites suspended; "
            f"problems {len(probs)} {sorted({p['kind'] for p in probs})}; beta holds {idx.by_path.get('notes/beta')};"
            f" alpha holds {idx.by_path.get('notes/alpha')}; pk_alpha at {idx.by_id.get('pk_alpha')}")
        if when == "move-intent":
            check(plan["state"] == "partial" and mv["why"] == "wrong-record" and idx.by_path.get("notes/beta") is None,
                  "1c r8 wrong")
        else:
            check(plan["state"] == "done" and idx.by_path.get("notes/beta") == "pk_alpha" and not probs, "1c r8 window")
        drop(root)


# ======================================================================= 1d
def repro_1d():
    say("== 1d  after the rewrites: n0 changed back to [[alpha]], alpha.md filled with another record ==")

    def inject(root):
        def f():
            p = root / "notes/n0.md"
            p.write_text(p.read_text().replace("[[beta]]", "[[alpha]]"))
            w(root, "notes/alpha.md", "pk_other", "# Another record\n")
        return f
    root = common.scratch("1d-v07")
    build_links(root)
    hooks = {"step-rw-notes_n4.md-done": inject(root)}
    s = V07C.Store(root, hook=lambda n: hooks.pop(n, lambda: None)())
    plan = V07C.Engine(s).apply(V07C.rename_plan(str(root), "notes/alpha.md", "notes/beta.md"))
    idx = plan8.Index(root)
    occ = plan8.occurrences((root / "notes/n0.md").read_text())
    say(f"   v07: plan {plan['state']}, problems {len(plan['problems'])}; n0 on disk {occ} -> "
        f"{[idx.resolve(o) for o in occ]} (validator checked the planned text [[beta]])")
    check(plan["state"] == "done" and not plan["problems"] and idx.resolve("alpha") == "pk_other",
          "1d not reproduced on v07")
    drop(root)
    root = common.scratch("1d-r8")
    build_links(root)
    hooks = {"step-rw-notes_n4.md-done": inject(root)}
    eng = plan8.Engine(root, hook=lambda n: hooks.pop(n, lambda: None)())
    plan = eng.apply(fixtures.rename_steps(str(root), "notes/alpha.md", "notes/beta.md"))
    pid = plan["id"]
    eng.close()
    again = plan8.Engine(root).load(pid)                              # what a later process sees
    probs = again["details"]["problems"]
    say(f"   r8:  plan {plan['state']} (persisted: {again['state']}); problems {len(probs)}:")
    for p in probs:
        say(f"        {p['kind']}: {p['file']} {p.get('occurrence')!r} want {p['want']} got {p.get('got', '-')}")
    say(f"        recovery details persisted: {len(again['details']['recovery'])} entries")
    check(again["state"] == "partial" and {"occurrence-missing", "occurrence-changed"} <= {p["kind"] for p in probs},
          "1d r8 wrong")
    drop(root)


# ======================================================================= 1e
def repro_1e():
    say("== 1e  mixed plan; the twin's move becomes contested after the journal ==")
    import v07_mixed

    def foreign(root):
        return lambda: w(root, "archive/report-2026.md", "pk_foreign", "# Someone else's file\n")
    root = common.scratch("1e-v07")
    fixtures.build_mixed(root)
    steps = fixtures.mixed_steps(str(root))
    hooks = {"rows-committed": foreign(root)}
    r = v07_mixed.apply_r7(str(root), steps, V07C, hook=lambda n: hooks.pop(n, lambda: None)())
    eng = plan8.Engine(root)
    t1 = eng.row("pk_tx1")
    held = plan8.record_id(plan8.read_or_none(os.path.join(root, t1["fields"]["note"])))
    fp = r["files"]
    say(f"   v07 (§4.4 order): rows {r['rows']}; file plan {fp['state']} "
        f"({ {s['id']: s['state'] for s in fp['steps']} }); row pk_tx1 rev {t1['rev']} note={t1['fields']['note']} "
        f"-> holds {held}")
    check(r["rows"] == "committed" and fp["state"] == "partial" and held == "pk_foreign", "1e not reproduced")
    eng.close()
    drop(root)
    root = common.scratch("1e-r8")
    fixtures.build_mixed(root)
    hooks = {"journaled": foreign(root)}
    eng = plan8.Engine(root, hook=lambda n: hooks.pop(n, lambda: None)())
    plan = eng.apply(fixtures.mixed_steps(str(root)), run="run-1e")
    t1, t2 = eng.row("pk_tx1"), eng.row("pk_tx2")
    held = plan8.record_id(plan8.read_or_none(os.path.join(root, t1["fields"]["note"])))
    ob = [r[0] for r in eng.db.execute("SELECT step FROM pk_outbox ORDER BY seq")]
    say(f"   r8: plan {plan['state']} ({ {s['id']: (s['state'], s.get('why')) for s in plan['steps']} })")
    say(f"       row pk_tx1 rev {t1['rev']} note={t1['fields']['note']} -> holds {held}; pk_tx2 rev {t2['rev']};"
        f" outbox {ob}; run status {eng.run_status('run-1e')['status']}; recovery details "
        f"{len(plan['details']['recovery'])}")
    check(plan["state"] == "partial" and t1["rev"] == 1 and held == "pk_report" and sorted(ob) == ["r2", "rm"],
          "1e r8 wrong")
    eng.close()
    drop(root)


# ======================================================================= R15 rendering
def repro_names():
    say("== R15 render: 'beta' registered in projects/ for pk_proj; its file appears after the rename ==")
    for impl in ("v07", "r8", "r8-noclaim"):
        root = common.scratch(f"names-{impl}")
        build_links(root)
        if impl != "r8-noclaim":
            (root / ".plainkeep").mkdir(exist_ok=True)
            (root / ".plainkeep/names.json").write_text(json.dumps(
                {"claims": [{"name": "beta", "scope": "projects/", "id": "pk_proj"}]}))
        if impl == "v07":
            plan = V07C.Engine(V07C.Store(root)).apply(V07C.rename_plan(str(root), "notes/alpha.md", "notes/beta.md"))
        else:
            eng = plan8.Engine(root)
            plan = eng.apply(fixtures.rename_steps(str(root), "notes/alpha.md", "notes/beta.md"))
            eng.close()
        form = plan8.occurrences((root / "notes/n0.md").read_text())[0]
        if impl != "r8-noclaim":
            w(root, "projects/beta.md", "pk_proj", "# The project's own beta\n")
        idx = plan8.Index(root)
        bad = sum(idx.resolve(plan8.occurrences((root / f"notes/n{i}.md").read_text())[0]) != "pk_alpha"
                  for i in range(5))
        say(f"   {impl:10s}: plan {plan['state']}; rendered [[{form}]]; " +
            (f"after projects/beta.md appears: {bad}/5 links no longer reach pk_alpha" if impl != "r8-noclaim"
             else "nothing registered: the bare form stays the normal form"))
        if impl == "v07":
            check(bad == 5, "names not reproduced")
        elif impl == "r8":
            check(bad == 0 and form == "notes/beta", "names r8")
        else:
            check(form == "beta", "bare form not kept when nothing is registered")
        drop(root)


def main():
    t0 = time.time()
    repro_1a()
    repro_1c()
    repro_1d()
    repro_1e()
    repro_names()
    if not QUICK:
        say("== 1b  weak volumes: create interrupted after O_EXCL open; a foreign prefix takes the path ==")
        base = common.scratch("1b-img")
        for label in ("FAT32", "exFAT"):
            mnt = common.attach(base, label)
            try:
                fat_ids(label, mnt)
                remount_ids(label, mnt, base)
                repro_1b(label, mnt)
            finally:
                say(f"   {label} detached: {common.detach(mnt)}")
        drop(base)
    say(f"== test_repro: {'PASS' if not FAIL else 'FAIL ' + str(FAIL)}  ({time.time() - t0:.0f} s) ==")
    common.dump("repro")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
