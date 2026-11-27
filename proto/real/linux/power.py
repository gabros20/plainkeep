#!/usr/bin/env python3
"""Part 4 workloads and crash-state checkers.

  power.py work  <scenario> <variant> <mnt>        run under the block recorder (marks via crashlib.mark)
  power.py check <scenario> <variant> <mnt> <acked-json>   on a mounted crash image: recover, check, print JSON

Scenarios
  custody   (a) Store.replace x, Store.remove y, Store.create c, each followed by a journal commit
            (SQLite, WAL, synchronous=FULL), then mark ack-<op>.  variants: plain | dirsync | noexch | noexch-dirsync
  plan      (b) the review4 mixed plan through plan8.Engine.apply: move + link rewrite + row txn (2 rows,
            receipts, outbox) + create from the row + remove, then the outbox segment.
            marks: ack (= journaled), rows-committed, plan-finished, outbox-marked, returned.  variants: plain | dirsync
  files     (b2) the review3 file plan (rename + 5 rewrites + edit + remove + create).  variants as plan
  segment   (c) 12 log segments, Appendix C shape, written <name>.part -> rename; mark seg-<k> after each.
            variants: full (fsync file, rename, fsync dir) | nodir (no directory fsync) | nofsync (none)
  backup    (d) transitions/backup18 pin + capture of a 40-record vault, 3 engine ops after the pin, then
            the attempt directory renamed to its final name; mark returned.  variants: plain (as prototyped,
            no fsync) | durable (fsync every captured file and directory, rename, fsync the parent)
"""
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LX = os.path.join(HERE, "lx")
sys.path.insert(0, HERE)
sys.path.insert(0, LX)
from crashlib import mark  # noqa: E402

OLD_X = b"---\nid: pk_x\n---\n" + b"x original line\n" * 300
NEW_X = b"---\nid: pk_x\n---\n" + b"x REPLACED line\n" * 320
OLD_Y = b"---\nid: pk_y\n---\n" + b"y original line\n" * 280
NEW_C = b"---\nid: pk_c\n---\n" + b"c created line\n" * 260


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fsync_dir(d):
    fd = os.open(d, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


# =============================================================================== (a) custody
def journal_db(root):
    c = sqlite3.connect(os.path.join(root, ".plainkeep", "engine", "ack.sqlite"), isolation_level=None)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=FULL")
    c.execute("CREATE TABLE IF NOT EXISTS acks(op TEXT PRIMARY KEY)")
    return c


def work_custody(variant, mnt):
    if "dirsync" in variant:
        os.environ["PK_DIRSYNC"] = "1"
    import custody8
    custody8.DIRSYNC = "dirsync" in variant
    root = os.path.join(mnt, "v")
    os.makedirs(os.path.join(root, "notes"))
    for rel, data in (("notes/x.md", OLD_X), ("notes/y.md", OLD_Y)):
        with open(os.path.join(root, rel), "wb") as f:
            f.write(data)
    st = custody8.Store(root, no_exchange="noexch" in variant)
    j = journal_db(root)
    os.sync()
    mark("start")
    r = st.replace("notes/x.md", NEW_X, sha(OLD_X), "p1", "rx")
    assert r["outcome"] == "applied", r
    j.execute("INSERT INTO acks VALUES ('replace')")
    mark("ack-replace")
    r = st.remove("notes/y.md", sha(OLD_Y), "p1", "ry")
    assert r["outcome"] == "applied", r
    j.execute("INSERT INTO acks VALUES ('remove')")
    mark("ack-remove")
    r = st.create("notes/c.md", NEW_C, "p1", "rc")
    assert r["outcome"] == "applied", r
    j.execute("INSERT INTO acks VALUES ('create')")
    mark("ack-create")


def _custody_recover(root, variant):
    code = ("import sys; sys.path.insert(0, %r); import custody8; "
            "s = custody8.Store(%r, no_exchange=%r); print(s.recover())") % (LX, root, "noexch" in variant)
    r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=60)
    return r.returncode, r.stderr[-300:]


def tree_state(root):
    out = {}
    for dp, ds, fs in os.walk(root):
        ds.sort()
        for n in sorted(fs):
            p = os.path.join(dp, n)
            rel = os.path.relpath(p, root)
            if rel.endswith((".sqlite", ".sqlite-wal", ".sqlite-shm", ".lock")) or "custody-reports" in rel:
                continue
            try:
                out[rel] = sha(open(p, "rb").read())
            except OSError as e:
                out[rel] = f"ERR{e.errno}"
    return out


def check_custody(variant, mnt, acked):
    root = os.path.join(mnt, "v")
    errs, notes = [], []
    if not os.path.isdir(os.path.join(root, ".plainkeep", "engine", "custody")):
        return {"errs": ["engine state missing"], "kind": "setup-lost"}
    rc, err = _custody_recover(root, variant)
    if rc:
        return {"errs": [f"recover crashed: {err}"], "kind": "recover-crash"}
    s1 = tree_state(root)
    rc, err = _custody_recover(root, variant)
    if rc:
        return {"errs": [f"second recover crashed: {err}"], "kind": "recover-crash"}
    if tree_state(root) != s1:
        errs.append("second recovery changed the tree")
    known = {sha(OLD_X): "OLD_X", sha(NEW_X): "NEW_X", sha(OLD_Y): "OLD_Y", sha(NEW_C): "NEW_C"}
    where = {}
    for rel, h in s1.items():
        if rel.endswith(".pkc.json.w"):                   # write_json's temporary: whole or not, never read
            notes.append(f"leftover {os.path.basename(rel)}")
            continue
        if rel.startswith(".plainkeep/") and rel.endswith(".pkc.json"):
            try:
                json.load(open(os.path.join(root, rel)))
            except ValueError:
                errs.append(f"custody metadata torn: {rel}")
            continue
        if rel.startswith(".plainkeep/") and "/custody/" not in "/" + rel:
            continue
        if h in known:
            where.setdefault(known[h], []).append(rel)
        else:
            errs.append(f"HALF FILE {rel} ({h[:8]})")
    get = lambda rel: next((k for k, v in where.items() if rel in v), None)   # noqa: E731
    x, y, c = get("notes/x.md"), get("notes/y.md"), get("notes/c.md")
    for name in ("OLD_X", "OLD_Y"):
        if name not in where:
            errs.append(f"original {name} lost (in no file)")
    if "ack-replace" in acked and x != "NEW_X":
        errs.append(f"ACKED replace lost: x.md is {x}")
    if "ack-remove" in acked and (y is not None or "OLD_Y" not in where):
        errs.append(f"ACKED remove lost: y.md is {y}")
    if "ack-create" in acked and c != "NEW_C":
        errs.append(f"ACKED create lost: c.md is {c}")
    if x is None and "OLD_X" in where and "ack-replace" not in acked:
        notes.append("x absent, original in custody")
    for name, paths in where.items():
        vault = [p for p in paths if not p.startswith(".plainkeep/")]
        if len(vault) > 1:
            errs.append(f"{name} at {vault}")
    try:
        ok = sqlite3.connect(os.path.join(root, ".plainkeep/engine/ack.sqlite")).execute(
            "PRAGMA integrity_check").fetchone()[0]
        if ok != "ok":
            errs.append(f"journal integrity {ok}")
    except sqlite3.Error as e:
        errs.append(f"journal {e}")
    return {"errs": errs, "kind": "ok" if not errs else "fail", "state": {"x": x, "y": y, "c": c}, "notes": notes}


# =============================================================================== (b) plans
PLAN_MARKS = {"journaled": "ack", "rows-committed": "rows-committed", "plan-finished": "plan-finished",
              "outbox-marked": "outbox-marked"}


def work_plan(scenario, variant, mnt):
    if variant == "dirsync":
        os.environ["PK_DIRSYNC"] = "1"
    import custody8
    custody8.DIRSYNC = variant == "dirsync"
    import common
    import fixtures
    import plan8
    root = os.path.join(mnt, "v")
    os.makedirs(root)
    if scenario == "plan":
        fixtures.build_mixed(root)
        steps = fixtures.mixed_steps(root)
    else:
        common.build_links(root)
        plan8.Engine(root).close()
        steps = fixtures.files_steps(root)
    os.sync()
    mark("start")

    def hook(name):
        if name in PLAN_MARKS:
            mark(PLAN_MARKS[name])
    eng = plan8.Engine(root, hook=hook)
    plan = eng.apply(steps, run="run-K" if scenario == "plan" else None, idem="K1")
    assert plan["state"] == "done", plan["state"]
    mark("returned")


def _template(scenario):
    """The same vault, built on tmpfs, for the originals (fixtures are deterministic in bytes)."""
    import common
    import fixtures
    import plan8
    t = f"/dev/shm/pk-template-{scenario}-{os.getpid()}"
    shutil.rmtree(t, ignore_errors=True)
    os.makedirs(t)
    if scenario == "plan":
        fixtures.build_mixed(t)
    else:
        common.build_links(t)
        plan8.Engine(t).close()
    return t


def _known(scenario):
    """Hashes of every vault file an uninterrupted run starts from or ends with (built once, on tmpfs)."""
    cache = f"/dev/shm/pk-known-{scenario}.json"
    if os.path.exists(cache):
        return set(json.load(open(cache)))
    from common import run_py
    t = _template(scenario)
    hs = set()

    def add(root):
        for dp, _, fs in os.walk(root):
            if "/.plainkeep" in dp:
                continue
            for n in fs:
                hs.add(sha(open(os.path.join(dp, n), "rb").read()))
    add(t)
    rc, out, err = run_py([os.path.join(LX, "worker8.py"), t, "mixed" if scenario == "plan" else "files", "apply"])
    assert rc == 0 and out["state"] == "done", err
    add(t)
    shutil.rmtree(t, ignore_errors=True)
    tmp = cache + f".{os.getpid()}"
    json.dump(sorted(hs), open(tmp, "w"))
    os.replace(tmp, cache)
    return hs


def check_plan(scenario, variant, mnt, acked):
    sys.argv = [sys.argv[0]]
    import test_mixed_kill as T
    import plan8
    from common import run_py, tree_digest
    root = os.path.join(mnt, "v")
    if not os.path.exists(os.path.join(root, ".plainkeep", "engine", "plans.sqlite")):
        return {"errs": ["engine state missing after start"], "kind": "setup-lost"}
    t = _template(scenario)
    originals = T.originals_of(t)
    shutil.rmtree(t, ignore_errors=True)
    env = {"PK_DIRSYNC": "1"} if variant == "dirsync" else {}
    worker = os.path.join(LX, "worker8.py")
    sc = "mixed" if scenario == "plan" else "files"
    errs = []
    rc1, out1, e1 = run_py([worker, root, sc, "recover"], env)
    d1 = tree_digest(root) if rc1 == 0 else None
    rc2, out2, e2 = run_py([worker, root, sc, "recover"], env)
    if rc1 or rc2:
        return {"errs": [f"recover crashed: {(e1 or e2)[-400:]}"], "kind": "recover-crash"}
    if tree_digest(root) != d1:
        errs.append("second recovery changed the tree")
    kind = "done"
    if out1["state"] == "none":
        kind = "not-journaled"
        if "ack" in acked:
            errs.append("ACKED plan (journaled) missing from the journal after the cut")
        if T.originals_of(root) != originals:
            errs.append("plan not in the journal but files changed")
        rc3, out3, e3 = run_py([worker, root, sc, "retry"], env)
        if rc3:
            errs.append(f"retry failed {e3[-300:]}")
        else:
            e, _ = T.invariants(root, sc, out3, originals, False)
            errs += e
            out1 = out3
    else:
        e, kind = T.invariants(root, sc, out1, originals, False)
        errs += e
    if "returned" in acked and out1["state"] != "done":
        errs.append(f"RETURNED done, recovered {out1['state']}")
    # no half files: every file under the vault (outside .plainkeep) is an original or a final result
    known = _known(scenario)
    nfiles = 0
    for dp, _, fs in os.walk(root):
        if "/.plainkeep" in dp:
            continue
        for n in fs:
            p = os.path.join(dp, n)
            nfiles += 1
            try:
                h = sha(open(p, "rb").read())
            except OSError as e:
                errs.append(f"unreadable {p}: {e}")
                continue
            if h not in known:
                errs.append(f"HALF FILE {os.path.relpath(p, root)} ({h[:8]})")
    for db in (".plainkeep/vault.sqlite", ".plainkeep/engine/plans.sqlite"):
        try:
            ok = sqlite3.connect(os.path.join(root, db)).execute("PRAGMA integrity_check").fetchone()[0]
            if ok != "ok":
                errs.append(f"{db} integrity {ok}")
        except sqlite3.Error as e:
            errs.append(f"{db}: {e}")
    return {"errs": errs, "kind": kind if not errs else "fail", "state": out1["state"], "files": nfiles}


# =============================================================================== (c) segments
def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def segment(k, prev):
    ops = [canon({"vault": "v1", "ctx": "c1", "member": "m1", "counter": 3 * (k - 1) + i + 1, "epoch": 1,
                  "kind": "put", "rid": f"pk_{k}_{i}", "parts": {"body": "word " * 200}, "ctx_uids": [],
                  "depth": 1}) for i in range(3)]
    body = "".join(o + "\n" for o in ops)
    trailer = canon({"count": 3, "sha256": sha(body.encode()), "prev": prev})
    text = (body + trailer + "\n").encode()
    name = f"{3 * (k - 1) + 1:010d}-{3 * k:010d}-{sha(text)[:8]}.pkj"
    return name, text


def read_segment(p):
    """-> 'valid' | 'torn:<why>'"""
    try:
        b = open(p, "rb").read()
    except OSError as e:
        return f"torn:EIO{e.errno}"
    name = os.path.basename(p)
    if not b.endswith(b"\n"):
        return "torn:no-final-lf" if b.strip(b"\0") else ("torn:empty" if not b else "torn:zeros")
    lines = b[:-1].split(b"\n")
    try:
        tr = json.loads(lines[-1])
    except ValueError:
        return "torn:trailer"
    body = b"".join(x + b"\n" for x in lines[:-1])
    if tr.get("sha256") != sha(body) or tr.get("count") != len(lines) - 1:
        return "torn:hash"
    if name.rsplit("-", 1)[1] != sha(b)[:8] + ".pkj":
        return "torn:name"
    return "valid"


def work_segment(variant, mnt):
    d = os.path.join(mnt, "plainkeep", "log", "m1")
    os.makedirs(d)
    os.sync()
    mark("start")
    prev = ""
    for k in range(1, 13):
        name, text = segment(k, prev)
        part = os.path.join(d, name + ".part")
        fd = os.open(part, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        os.write(fd, text)
        if variant in ("full", "nodir"):
            os.fsync(fd)
        os.close(fd)
        os.rename(part, os.path.join(d, name))
        if variant == "full":
            fsync_dir(d)
        prev = sha(text)
        mark(f"seg-{k}")


def check_segment(variant, mnt, acked):
    d = os.path.join(mnt, "plainkeep", "log", "m1")
    errs, names = [], {}
    if not os.path.isdir(d):
        return {"errs": ["log dir missing"], "kind": "setup-lost"}
    expect = {}
    prev = ""
    for k in range(1, 13):
        n, t = segment(k, prev)
        expect[k] = n
        prev = sha(t)
    present = sorted(os.listdir(d))
    for n in present:
        if n.endswith(".part"):
            continue
        st = read_segment(os.path.join(d, n))
        names[n] = st
        if st != "valid":
            errs.append(f"TORN SEGMENT UNDER ITS FINAL NAME {n}: {st}")
    acked_k = [int(m.split("-")[1]) for m in acked if m.startswith("seg-")]
    for k in acked_k:
        if names.get(expect[k]) != "valid":
            errs.append(f"ACKED segment {k} {'missing' if expect[k] not in names else names[expect[k]]}")
    valid = [k for k in range(1, 13) if names.get(expect[k]) == "valid"]
    gaps = [k for k in valid if k > 1 and k - 1 not in valid]
    if gaps:
        errs.append(f"chain gap before {gaps}")
    return {"errs": errs, "kind": "ok" if not errs else "fail", "valid": len(valid), "acked": len(acked_k),
            "parts": sum(n.endswith(".part") for n in present)}


# =============================================================================== (d) backup
def _backup_mod(variant):
    sys.path.insert(0, os.path.join(HERE, "transitions"))
    import ctypes
    import fcntl
    import threading
    from pathlib import Path
    import backup18 as B
    libc = ctypes.CDLL(None, use_errno=True)

    def create_noreplace(path, data):                 # renameat2(RENAME_NOREPLACE) for renamex_np
        tmp = Path(str(path) + f".pk-tmp-{os.getpid()}-{threading.get_ident()}")
        tmp.write_bytes(data if isinstance(data, bytes) else data.encode())
        if libc.renameat2(-100, os.fsencode(str(tmp)), -100, os.fsencode(str(path)), 1) != 0:
            e = ctypes.get_errno()
            os.unlink(tmp)
            raise FileExistsError(e, os.strerror(e), str(path))

    def clonefile(src, dst):                          # FICLONE for clonefile(2)
        s, t = os.open(src, os.O_RDONLY), os.open(dst, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        try:
            fcntl.ioctl(t, 0x40049409, s)
        finally:
            os.close(s)
            os.close(t)
    B.create_noreplace = create_noreplace
    B.clonefile = clonefile
    if variant == "durable":
        real = os.rename

        class _OS:
            def __getattr__(self, k):
                return getattr(os, k)

            @staticmethod
            def rename(src, dst):                     # the publish of a finished backup: fsync tree, rename, fsync parent
                for dp, ds, fs in os.walk(src):
                    for n in fs:
                        fd = os.open(os.path.join(dp, n), os.O_RDONLY)
                        os.fsync(fd)
                        os.close(fd)
                    fsync_dir(dp)
                real(src, dst)
                fsync_dir(os.path.dirname(os.path.abspath(str(dst))))
        B.os = _OS()
    return B


def work_backup(variant, mnt):
    B = _backup_mod(variant)
    probe = os.path.join(mnt, ".clone-probe")
    with open(probe, "wb") as f:
        f.write(b"x")
    try:
        B.clonefile(probe, probe + "2")
        B.HAS_CLONE = True
        os.unlink(probe + "2")
    except OSError:
        B.HAS_CLONE = False
    os.unlink(probe)
    eng = B.Engine(os.path.join(mnt, "vault"), n_records=40)
    c = eng.db()
    for i in range(10):
        eng.op(c, f"t{i:03d}")
    os.sync()
    mark("start")

    def after_pin(k):
        for i in range(3):
            eng.op(c, f"t{10 + i:03d}")
    rep = B.backup(eng, os.path.join(mnt, "bk"), mode="clone" if B.HAS_CLONE else "copy", after_pin=after_pin)
    mark("returned")
    print(json.dumps(rep))


def check_backup(variant, mnt, acked):
    B = _backup_mod(variant)
    errs, src_torn = [], 0
    bk = os.path.join(mnt, "bk")
    if not os.path.isdir(os.path.join(mnt, "vault")):
        return {"errs": ["vault missing"], "kind": "setup-lost"}
    if os.path.isdir(bk):
        try:
            if not B.verify_manifest(bk):
                errs.append("HALF BACKUP under its final name: manifest does not verify")
        except (OSError, ValueError) as e:
            errs.append(f"HALF BACKUP under its final name: {type(e).__name__} {e}")
    elif "returned" in acked:
        errs.append("ACKED backup missing")
    tasks = os.path.join(mnt, "vault", "tasks")
    for n in os.listdir(tasks):
        if ".pk-tmp" in n:
            continue
        b = open(os.path.join(tasks, n), "rb").read()
        try:
            rid = b.decode().split("id: ")[1].split("\n")[0]
            cnt = int(b.decode().split("counter: ")[1].split("\n")[0])
            if b != B.record_text(rid, cnt).encode():
                raise ValueError
        except (IndexError, ValueError, UnicodeDecodeError):
            src_torn += 1
    return {"errs": errs, "kind": "ok" if not errs else "fail", "bk": os.path.isdir(bk),
            "attempt_dirs": sum(n.startswith("bk.attempt") for n in os.listdir(mnt)),
            "source_half_files": src_torn}


# =============================================================================== dispatch
def main():
    act, scenario, variant, mnt = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    if act == "work":
        {"custody": lambda: work_custody(variant, mnt), "plan": lambda: work_plan("plan", variant, mnt),
         "files": lambda: work_plan("files", variant, mnt), "segment": lambda: work_segment(variant, mnt),
         "backup": lambda: work_backup(variant, mnt)}[scenario]()
        return
    acked = set(json.loads(sys.argv[5]))
    try:
        r = {"custody": lambda: check_custody(variant, mnt, acked),
             "plan": lambda: check_plan("plan", variant, mnt, acked),
             "files": lambda: check_plan("files", variant, mnt, acked),
             "segment": lambda: check_segment(variant, mnt, acked),
             "backup": lambda: check_backup(variant, mnt, acked)}[scenario]()
    except Exception as e:                                # a checker crash is a finding, not a harness stop
        import traceback
        r = {"errs": [f"checker exception {type(e).__name__}: {e}", traceback.format_exc()[-600:]], "kind": "crash"}
    print(json.dumps(r, default=str))


if __name__ == "__main__":
    main()
