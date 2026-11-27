#!/usr/bin/env python3
"""Reproductions 1a-1c on copied 0.6 code (v06/), then the same cases on the R2 custody protocol.

    python3 -B test_repro.py          (PK_QUICK=1 for fewer race iterations)
"""
import os
import random
import sqlite3
import statistics
import sys
import threading
import time
from pathlib import Path

import common
from common import say, scratch, drop, wr, bm, build_reloc_vault, bytes_anywhere, codec
import custody
import kernel as K06            # v06/kernel.py, untouched copy
import kernel_r2 as KR2
import pkwrites as PK06         # v06/pkwrites.py, untouched copy

QUICK = bool(os.environ.get("PK_QUICK"))
sys.setswitchinterval(1e-5)
RACE_N = 300 if QUICK else 1500
FAIL = []


def check(cond, what):
    if not cond:
        FAIL.append(what)
        say("   FAIL:", what)


def files_have(root, marker):
    m = marker.encode()
    for dp, _, fs in os.walk(root):
        for f in fs:
            if "vault.sqlite" in f or "txlog" in f:
                continue
            try:
                if m in Path(dp, f).read_bytes():
                    return os.path.relpath(os.path.join(dp, f), root)
            except OSError:
                pass
    return None


# ============================================================ 1a: held descriptor across files -> table
POINTS = ["verified", "moved-1", "moved-all", "pre-flip", "in-tx", "flipped", "mirrored", "done", "after+0ms",
          "after+100ms"]


def run_1a(mod, point, r2):
    root = scratch("1a")
    build_reloc_vault(root)
    target = root / "bookmarks/post/post-001.md"
    h, b, _, _ = bm(1)
    marker = f"EDIT-1a-{point}"
    edit = codec.canonical(h, b + f"\n{marker}\n").encode()
    fd = os.open(target, os.O_RDWR)
    fired = {}

    def write():
        os.ftruncate(fd, 0)
        os.pwrite(fd, edit, 0)
        fired["yes"] = True

    def hook(name, ch):
        if name == point and not fired:
            write()
    kw = {"retention": 0.3, "open_check": False} if r2 else {}
    k = mod.Kernel(root, hook=hook, **kw)
    res = k.transition("bookmark", "table")
    if point.startswith("after"):
        time.sleep(int(point[6:-2]) / 1000)
        write()
    in_inode = marker.encode() in os.pread(fd, 1 << 16, 0)
    os.close(fd)
    swept = None
    if r2:
        t_end = time.monotonic() + 3
        while time.monotonic() < t_end:
            swept = k.sweep()
            if not list(k.cust.items()) or k.cust.candidates():
                if not [i for i in k.cust.items() if k.cust.load_meta(*i)["state"] == "held"]:
                    break
            time.sleep(0.05)
    con = k.table.con
    in_rows = con.execute("SELECT count(*) FROM records WHERE body LIKE ?", (f"%{marker}%",)).fetchone()[0]
    in_cand = 0
    if r2:
        in_cand = con.execute("SELECT count(*) FROM candidates WHERE body LIKE ? AND id = 'pk_b001' "
                              "AND base_rev IS NOT NULL", (f"%{marker}%",)).fetchone()[0]
    in_file = files_have(root, marker)
    k.close()
    lost = bool(fired) and in_inode and not (in_rows or in_cand or in_file)
    drop(root)
    return {"state": res["state"], "wrote": bool(fired), "in_inode": in_inode, "rows": in_rows,
            "candidate": in_cand, "file": in_file, "lost": lost}


def test_1a():
    say("== 1a: descriptor opened before a files->table relocation, written at each checkpoint ==")
    say("   (relocation of 40 bookmarks; edit written through the held fd to pk_b001 at the named hook)")
    for label, mod, r2 in (("v06 kernel (review2 copy)", K06, False), ("R2 custody kernel", KR2, True)):
        lost = 0
        for p in POINTS:
            r = run_1a(mod, p, r2)
            lost += r["lost"]
            say(f"   {label:26s} {p:12s} transition={r['state']:7s} in_inode={r['in_inode']!s:5s} "
                f"row={r['rows']} candidate={r['candidate']} file={r['file'] or '-'}  LOST={r['lost']}")
        say(f"   {label}: lost {lost}/{len(POINTS)}")
        if r2:
            check(lost == 0, "1a R2 lost an edit")
        else:
            check(lost > 0, "1a v06 did not reproduce")


# ============================================================ 1b: rename plan vs a concurrent beta.md
def notes_vault(root, n=5):
    wr(root, "vault.md", {"type": "vault", "id": "pk_vault", "format": "0.5"}, "Test vault.")
    wr(root, "types/note.md", {"type": "type", "id": "pk_t_note", "name": "note", "collection": "notes"}, "A note.")
    wr(root, "notes/alpha.md", {"type": "note", "id": "pk_alpha", "title": "Alpha"}, "# Alpha\n\nThe record.\n")
    for i in range(n):
        wr(root, f"notes/n{i}.md", {"type": "note", "id": f"pk_n{i}", "title": f"N{i}"},
           f"# N{i}\n\nSee [[alpha]] and [[n{(i + 1) % n}]].\n")


def foreign(root, path):
    wr(root, path, {"type": "note", "id": "pk_other", "title": "Other beta"}, "# A different beta\n")


def count_links(root, text, want):
    idx = custody.Index(root)
    good = bad = 0
    for i in range(5):
        body = (Path(root) / f"notes/n{i}.md").read_text()
        for m in custody.LINK.finditer(body):
            if m.group(1) in (text, "alpha", "notes/beta"):
                if idx.resolve(m.group(1)) == want:
                    good += 1
                else:
                    bad += 1
    return good, bad, idx


def test_1b():
    say("== 1b: rename alpha -> beta plus 5 link rewrites; another writer creates a different beta.md "
        "after validation ==")
    # ---- v06: the commit protocol of core r6 4.4 (kernel.commit)
    root = scratch("1b")
    notes_vault(root)

    def hook(name, ch):
        if name == "after-intent":
            foreign(root, "notes/beta.md")
    k = K06.Kernel(root, hook=hook)
    recs, _ = k.index()
    a = recs["pk_alpha"]
    changes = [{"op": "put", "id": "pk_alpha", "slug": "beta", "path": "notes/beta.md", "header": a["header"],
                "body": a["body"], "base": None, "base_path": None, "gen": None},
               {"op": "delete", "id": "pk_alpha", "slug": "alpha", "path": "notes/alpha.md", "header": None,
                "body": None, "base": a["rev"], "base_path": None, "gen": None}]
    for i in range(5):
        r = recs[f"pk_n{i}"]
        changes.append(k.put(r, r["header"], r["body"].replace("[[alpha]]", "[[beta]]")))
    k.commit(changes)
    good, bad, idx = count_links(root, "beta", "pk_alpha")
    say(f"   v06: commit returned; report={k.report}")
    say(f"   v06: links that should reach pk_alpha: reach it={good}, reach another record={bad} "
        f"(resolve('beta') = {idx.resolve('beta')}); pk_alpha still exists: {'pk_alpha' in idx.by_id}")
    check(bad == 5, "1b v06 did not reproduce")
    k.close()
    drop(root)

    # ---- R2: plan graph
    cases = [("foreign beta.md after validation", "plan-logged", "notes/beta.md"),
             ("foreign other/beta.md after the move, before render", "step-mv-done", "other/beta.md"),
             ("foreign other/beta.md after render, before write", "step-rw-notes_n2.md-started", "other/beta.md"),
             ("editor edits n2 after the move (rewrite rebased)", "step-mv-done", "EDIT:notes/n2.md")]
    for label, at, where in cases:
        root = scratch("1b")
        notes_vault(root)
        hk = {"done": False}

        def hook(name):
            if name == at and not hk["done"]:
                hk["done"] = True
                if where.startswith("EDIT:"):
                    q = root / where[5:]
                    q.write_text(q.read_text() + "\nAn editor line, [[alpha]] again.\n")
                else:
                    foreign(root, where)
        eng = custody.Engine(custody.Store(root, hook=hook))
        plan = eng.apply(custody.rename_plan(str(root), "notes/alpha.md", "notes/beta.md"))
        idx = custody.Index(root)
        states = {}
        for s in plan["steps"]:
            states[s["state"]] = states.get(s["state"], 0) + 1
        wrong = 0
        for i in range(5):
            for m in custody.LINK.finditer((root / f"notes/n{i}.md").read_text()):
                if m.group(1) not in (f"n{(i + 1) % 5}",) and idx.resolve(m.group(1)) not in ("pk_alpha",):
                    wrong += 1
        say(f"   R2 [{label}]: plan={plan['state']} steps={states} problems={len(plan['problems'])} "
            f"{[(p['link'], p['got']) for p in plan['problems']][:2]} links-to-wrong-record-unreported="
            f"{max(0, wrong - len(plan['problems']))} " +
            (f"other beta intact={custody.record_id((root / where).read_bytes()) == 'pk_other'}"
             if not where.startswith("EDIT:") else
             f"editor line kept={'An editor line' in (root / where[5:]).read_text()} rebased="
             f"{[s['id'] for s in plan['steps'] if s.get('rebased')]}"))
        check(wrong - len(plan["problems"]) <= 0, f"1b R2 silent retarget in {label}")
        drop(root)


# ============================================================ 1c: delete by unlink; O_EXCL partial reads
def test_1c():
    say("== 1c(i): remove vs an editor that writes between the base check and the removal "
        "(deterministic injection) ==")
    for mode in ("fd-held in-place", "temp+rename"):
        root = scratch("1c")
        notes_vault(root, 1)
        rel = "notes/n0.md"
        p = root / rel
        base_bytes = p.read_bytes()
        h, b = codec.parse(base_bytes)
        marker = "EDIT-1c"
        edited = codec.canonical(h, b + f"\n{marker}\n").encode()
        fd = os.open(p, os.O_RDWR)

        def editor():
            if mode.startswith("fd"):
                os.ftruncate(fd, 0)
                os.pwrite(fd, edited, 0)
            else:
                tmp = root / "notes/.n0.tmp"
                tmp.write_bytes(edited)
                os.rename(tmp, p)
        fs = K06.FileStore(root)
        orig = fs.current_rev
        fs.current_rev = lambda path: (orig(path), editor())[0]
        ok = fs.cas({"op": "delete", "path": rel, "base": codec.revision("n0", h, b)})
        os.close(fd)
        v06_lost = ok and not files_have(root, marker)
        drop(root)
        # R2: the same injection between take-intent and the take
        root = scratch("1c")
        notes_vault(root, 1)
        p = root / rel
        fd = os.open(p, os.O_RDWR)
        st = custody.Store(root, hook=lambda n: editor() if n == "custody-intent" else None)
        r = st.remove(rel, custody.sha_bytes(base_bytes), "op", "k")
        os.close(fd)
        where = files_have(root, marker)
        say(f"   {mode:17s}: v06 FileStore.cas(delete) -> {ok}, editor bytes lost={v06_lost} | "
            f"R2 remove -> {r['outcome']} ({r.get('why')}), editor bytes at {where}")
        check(v06_lost, f"1c v06 {mode} did not reproduce")
        check(where is not None, f"1c R2 {mode} lost")
        drop(root)

    say(f"== 1c(ii): remove vs a racing editor, {RACE_N} races per cell, editor delay ~ U(0, 1.2 x remover "
        f"duration) ==")
    for mode in ("fdheld", "rename"):
        for impl in ("v06", "R2"):
            lost, kept_path, kept_custody, refused = race_remove(impl, mode)
            say(f"   editor={mode:6s} remover={impl:3s}: LOST={lost:4d}/{RACE_N}  editor bytes at path={kept_path} "
                f"in custody={kept_custody}  remove refused/put back={refused}")
            if impl == "R2":
                check(lost == 0, f"1c R2 race {mode} lost")

    say("== 1c(iii): create, reader polling the name: partial files seen (100 files x 4 MB) ==")
    for impl in ("v06 O_EXCL", "R2 temp+RENAME_EXCL"):
        partial, empty, complete = create_visibility(impl)
        say(f"   {impl:20s}: reads of an empty file={empty} of a partial file={partial} complete={complete}")
        if impl.startswith("R2"):
            check(partial + empty == 0, "1c R2 create exposed a partial file")


def race_remove(impl, mode):
    root = scratch("1c-race")
    (root / "notes").mkdir()
    rel = "notes/x.md"
    p = root / rel
    st = custody.Store(root, sync=False)
    fs = K06.FileStore(root)

    def remover(i, base_bytes, h, b):
        if impl == "v06":
            return fs.cas({"op": "delete", "path": rel, "base": codec.revision("x", h, b)})
        return st.remove(rel, custody.sha_bytes(base_bytes), f"r{i}", "x")["outcome"] == "applied"

    def fresh(i):
        h = {"type": "note", "id": f"pk_x{i}"}
        b = f"body {i}\n"
        data = codec.canonical(h, b).encode()
        p.write_bytes(data)
        return data, h, b
    durs = []
    for i in range(50):
        data, h, b = fresh(i)
        t = time.perf_counter()
        remover(10_000 + i, data, h, b)
        durs.append(time.perf_counter() - t)
    span = statistics.median(durs) * 1.2
    lost = kept_path = kept_custody = refused = 0
    for i in range(RACE_N):
        data, h, b = fresh(i)
        marker = f"EDIT-{i}-Z".encode()
        fd = os.open(p, os.O_RDWR) if mode == "fdheld" else None
        delay = random.uniform(0, span)
        bar = threading.Barrier(2)
        tmp = root / "notes" / f".x.{i}.tmp"
        if mode == "rename":
            tmp.write_bytes(data + marker)             # the editor's temp is ready; only its rename races

        def ed():
            bar.wait()
            common.spin(time.perf_counter() + delay)
            if mode == "fdheld":
                os.pwrite(fd, data + marker, 0)
            else:
                os.rename(tmp, p)
        th = threading.Thread(target=ed)
        th.start()
        bar.wait()
        ok = remover(i, data, h, b)
        th.join()
        if fd is not None:
            os.close(fd)
        if not ok:
            refused += 1
        if p.exists() and marker in p.read_bytes():
            kept_path += 1
        elif any(marker in (Path(d) / f).read_bytes() for d, _, fl in os.walk(st.custody) for f in fl
                 if not f.endswith(".json")):
            kept_custody += 1
        else:
            lost += 1
        if p.exists():
            p.unlink()
    drop(root)
    return lost, kept_path, kept_custody, refused


def create_visibility(impl, n=100, size=4 << 20):
    root = scratch("1c-create")
    (root / "notes").mkdir()
    st = custody.Store(root, sync=True)
    data = b"x" * size
    cur = {"p": None}
    stop = threading.Event()
    seen = {"partial": 0, "empty": 0, "complete": 0}

    def reader():
        while not stop.is_set():
            q = cur["p"]
            if q is None:
                continue
            try:
                s = os.stat(q).st_size
            except FileNotFoundError:
                continue
            if s == 0:
                seen["empty"] += 1
            elif s < size:
                seen["partial"] += 1
            else:
                seen["complete"] += 1
    th = threading.Thread(target=reader, daemon=True)
    th.start()
    for i in range(n):
        rel = f"notes/c{i}.md"
        cur["p"] = str(root / rel)
        if impl.startswith("v06"):
            PK06.create_excl(str(root / rel), data)
        else:
            st.create(rel, data, "c", str(i))
    stop.set()
    th.join()
    drop(root)
    return seen["partial"], seen["empty"], seen["complete"]


if __name__ == "__main__":
    t0 = time.time()
    try:
        test_1a()
        test_1b()
        test_1c()
    finally:
        for d in Path("/tmp").glob("pk-review3-mutation-1*"):
            drop(d)
    say(f"== test_repro: {'PASS' if not FAIL else 'FAIL ' + str(FAIL)}  ({time.time() - t0:.0f} s) ==")
    (common.HERE / "raw_repro.txt").write_text("\n".join(common.OUT) + "\n")
