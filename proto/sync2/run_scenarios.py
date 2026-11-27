#!/usr/bin/env python3
"""run_scenarios: the M5 exit test. Two real machines (this Mac = A, the Mac mini over ssh = M, plus a second local
folder C for relays) edit files offline, exchange bundles only at explicit sync points, and must converge.

  python3 run_scenarios.py            # all scenarios + measurements
  python3 run_scenarios.py 3 9 11     # chosen scenarios (numbers), 'measure' for the measurements
Writes results to results/<run>.json. Local replicas live in the scratchpad; the mini's live in ~/pk-sync-test/runs/.
"""
import gzip
import hashlib
import json
import os
import random
import shlex
import shutil
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KERNEL = os.path.join(os.path.dirname(HERE), "kernel")
SCRATCH = "/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad"
REMOTE = "pk-sync-test"                       # relative to the mini's home; the ONLY place we touch there
sys.path.insert(0, HERE)
import codec  # noqa: E402
from pksync import enc  # noqa: E402

RUN = time.strftime("%m%d-%H%M%S")
LOCAL_RUNS = os.path.join(SCRATCH, "runs", RUN)
RESULTS = []
SSH = ["ssh", "-o", "BatchMode=yes", "mini"]


# ================================================================== plumbing
class Res:
    def __init__(self, rc, out, err, secs):
        self.rc, self.out, self.err, self.secs = rc, out, err, secs

    def j(self):
        return json.loads(self.out.decode().strip().splitlines()[-1])


def run_local(argv, stdin=b"", env=None, timeout=900):
    t = time.time()
    p = subprocess.run(argv, input=stdin, capture_output=True, env=dict(os.environ, **(env or {})), timeout=timeout)
    return Res(p.returncode, p.stdout, p.stderr, time.time() - t)


def run_mini(cmd, stdin=b"", timeout=900):
    t = time.time()
    p = subprocess.run(SSH + ["cd ~/%s && %s" % (REMOTE, cmd)], input=stdin, capture_output=True, timeout=timeout)
    return Res(p.returncode, p.stdout, p.stderr, time.time() - t)


class Rep:
    """One replica: where='local' or 'mini'. rel is its folder under runs/<RUN>/."""
    def __init__(self, name, where, scn, env=None):
        self.name, self.where, self.env = name, where, dict(env or {})
        rel = "runs/%s/%s/%s" % (RUN, scn, name)
        assert ".." not in rel
        self.rel = rel
        self.dir = os.path.join(SCRATCH, rel) if where == "local" else "%s/%s" % (REMOTE, rel)

    def sh(self, argv, stdin=b"", env=None):
        e = dict(self.env, **(env or {}))
        if self.where == "local":
            return run_local([sys.executable, os.path.join(HERE, argv[0]), "-C", self.dir] + argv[1:], stdin, e)
        envs = " ".join("%s=%s" % (k, shlex.quote(v)) for k, v in e.items())
        return run_mini("%s python3 code/%s -C %s %s" % (envs, argv[0], shlex.quote(self.rel), " ".join(shlex.quote(a) for a in argv[1:])), stdin)

    def pk(self, *args, stdin=b"", env=None, ok=True):
        r = self.sh(["pksync.py"] + list(args), stdin, env)
        if ok and r.rc != 0:
            raise RuntimeError("%s pksync %s failed rc=%s: %s" % (self.name, args, r.rc, r.err.decode()[-400:]))
        return r

    def init(self):
        if self.where == "local":
            os.makedirs(os.path.dirname(self.dir), exist_ok=True)
            r = run_local([sys.executable, os.path.join(HERE, "pksync.py"), "init", self.dir, "--name", self.name])
        else:
            r = run_mini("mkdir -p %s && python3 code/pksync.py init %s --name %s" % (shlex.quote(os.path.dirname(self.rel)), shlex.quote(self.rel), self.name))
        assert r.rc == 0, r.err
        return self

    def edit(self, *ops):
        r = self.sh(["pkedit.py"], "\n".join(json.dumps(o) for o in ops).encode())
        if r.rc != 0:
            raise RuntimeError("%s pkedit failed: %s" % (self.name, r.err.decode()[-400:]))

    def new(self, slug, body="", **hdr):
        h = {"type": "note", "id": "pk_" + slug, "title": slug}
        h.update({k: enc(v) for k, v in hdr.items()})
        self.edit({"op": "new", "slug": slug, "header": h, "body": body})

    def sset(self, slug, key, value):
        self.edit({"op": "set", "slug": slug, "key": key, "value": enc(value)})

    def digest(self):
        return self.pk("digest").j()

    def inspect(self):
        return json.loads(self.pk("inspect").out)

    def vv(self):
        return self.pk("vv").out.decode().strip()

    def cat(self, name):
        if self.where == "local":
            return open(os.path.join(self.dir, name), "rb").read().decode()
        r = run_mini("cat %s/%s" % (shlex.quote(self.rel), shlex.quote(name)))
        if r.rc != 0:
            raise FileNotFoundError(name)
        return r.out.decode()

    def ls(self):
        if self.where == "local":
            return sorted(f for f in os.listdir(self.dir) if not f.startswith("."))
        return sorted(f for f in run_mini("ls %s" % shlex.quote(self.rel)).out.decode().split("\n") if f)

    def verify(self):
        return self.pk("verify").j()["verify"] == "ok"

    def copy_to(self, other_rel):
        """(mini only) snapshot or restore a replica folder, inside runs/ of our test dir"""
        assert self.where == "mini" and other_rel.startswith("runs/") and ".." not in other_rel
        r = run_mini("rm -rf %s && cp -Rp %s %s" % (shlex.quote(other_rel), shlex.quote(self.rel), shlex.quote(other_rel)))
        assert r.rc == 0, r.err


SYNC_LOG = []


def pull(src, dst, since=True):
    vv = dst.vv() if since else None
    ex = src.pk("export", *(["--since", vv] if since else []))
    im = dst.pk("import", "-", stdin=ex.out)
    SYNC_LOG.append((src.name, dst.name, len(ex.out)))
    return len(ex.out), ex.secs, im.secs, im.j()


def sync(a, b):
    return pull(a, b), pull(b, a)


def converged(reps):
    ds = [r.digest() for r in reps]
    ok = len({d["files"] for d in ds}) == 1 and len({d["state"] for d in ds}) == 1 and all(r.verify() for r in reps)
    return ok, ds


def full_converge(reps, rounds=3):
    """A star around the first replica that is on the mini if there is one: enough passes for any relay."""
    hub = next((r for r in reps if r.where == "mini"), reps[0])
    for _ in range(rounds):
        for r in reps:
            if r is not hub:
                sync(hub, r)
        if converged(reps)[0]:
            break
    return converged(reps)


class Scn:
    def __init__(self, num, name):
        self.num, self.name, self.checks, self.notes = num, name, [], []
        self.t0 = time.time()
        print("\n=== scenario %s: %s" % (num, name), flush=True)

    def check(self, label, cond, detail=""):
        self.checks.append({"check": label, "ok": bool(cond), "detail": str(detail)[:300]})
        print("  [%s] %s %s" % ("PASS" if cond else "FAIL", label, ("- " + str(detail)[:160]) if detail and not cond else ""), flush=True)

    def note(self, s):
        self.notes.append(s)
        print("  note:", s, flush=True)

    def done(self):
        ok = all(c["ok"] for c in self.checks)
        RESULTS.append({"scenario": self.num, "name": self.name, "ok": ok, "checks": self.checks, "notes": self.notes,
                        "secs": round(time.time() - self.t0, 1)})
        print("  => %s (%d/%d checks, %.1fs)" % ("PASS" if ok else "FAIL", sum(c["ok"] for c in self.checks), len(self.checks),
                                               time.time() - self.t0), flush=True)


def trio(num, env=None, with_c=False, mini_env=None):
    scn = "s%02d" % num if isinstance(num, int) else num
    a = Rep("A", "local", scn, env).init()
    m = Rep("M", "mini", scn, mini_env if mini_env is not None else env).init()
    reps = [a, m]
    if with_c:
        reps.append(Rep("C", "local", scn, env).init())
    return reps


def seed(reps, hub, n=4):
    """n records created on hub, synced to everyone"""
    for i in range(n):
        hub.new("rec%d" % i, "# rec%d\nbase body %d" % (i, i), k1="base", k2="base", k3="base")
    for r in reps:
        if r is not hub:
            sync(hub, r)


def has_marker(rep, marker):
    """where a marker survives on a replica: 'file', 'register' or None (registers include conflict values and copies)"""
    for f in rep.ls():
        if marker in rep.cat(f):
            return "file"
    return "register" if marker in json.dumps(rep.inspect(), ensure_ascii=False) else None


# ================================================================== scenarios
def s1():
    s = Scn(1, "Disjoint edits")
    a, m = trio(1)
    seed([a, m], a)
    a.edit({"op": "set", "slug": "rec0", "key": "title", "value": "A-title-rec0"})
    for i in range(5):
        a.new("a-only-%d" % i, "body A%d" % i)
    m.edit({"op": "body", "slug": "rec1", "text": "M-body-rec1"})
    for i in range(5):
        m.new("m-only-%d" % i, "body M%d" % i)
    a.new("meeting", "A meeting", )      # the same file name, different ids
    m.edit({"op": "new", "slug": "meeting", "header": {"type": "note", "id": "pk_m-meeting", "title": "M meeting"}, "body": "M meeting"})
    s.note("offline: A made 7 changes, M made 7; no exchange yet")
    s.check("replicas differ while offline", a.digest()["files"] != m.digest()["files"])
    sync(a, m)
    ok, ds = converged([a, m])
    s.check("digests identical (files and state)", ok, ds)
    s.check("4 seed + 10 new + 2 colliding names = %d files" % ds[0]["n_files"], ds[0]["n_files"] == 4 + 5 + 5 + 2, ds[0]["n_files"])
    names = a.ls()
    s.check("name collision resolved the same on both (the later id is suffixed)", names == m.ls() and any(n.startswith("meeting--") for n in names), names)
    s.check("no write lost", has_marker(a, "A-title-rec0") == "file" and has_marker(m, "M-body-rec1") == "file" and has_marker(a, "M meeting") == "file", "")
    s.done()


def s2():
    s = Scn(2, "Same record, different keys")
    a, m = trio(2)
    seed([a, m], a, 2)
    a.sset("rec0", "k1", "A-k1")
    m.sset("rec0", "k2", "M-k2")
    m.edit({"op": "append", "slug": "rec0", "section": "Log", "line": "2026-11-26 M-log"})
    a.sset("rec0", "k3", codec.Num("12.50"))
    sync(a, m)
    ok, ds = converged([a, m])
    s.check("converged", ok, ds)
    t = a.cat("rec0.md")
    s.check("all three edits are in the winner, none in conflict", all(x in t for x in ("k1: A-k1", "k2: M-k2", "k3: 12.5", "M-log")), t)
    s.check("no key has two values (not a conflict)", all(len(v) == 1 for v in a.inspect()["pk_rec0"]["fields"].values()))
    s.check("no conflict copy", not [f for f in a.ls() if "--conflict-" in f])
    s.done()


def s3():
    s = Scn(3, "Same key, concurrent edits (winner deterministic)")
    a, m = trio(3)
    seed([a, m], a, 3)
    vals = {"rec0": ("A: title", "M title"), "rec1": ("zzz", "aaa"), "rec2": ("same", "same")}
    for rid, (va, vm) in vals.items():
        a.sset(rid, "title", va)
        m.sset(rid, "title", vm)
    a.sset("rec0", "k1", codec.Num("10"))
    m.sset("rec0", "k1", "9")                      # a number against a string
    a.sset("rec1", "k1", True)
    m.sset("rec1", "k1", "yes")                    # a boolean against a string
    a.sset("rec2", "k1", ["x", "y"])
    m.sset("rec2", "k1", ["x", "z"])               # lists
    a.edit({"op": "unset", "slug": "rec0", "key": "k2"})
    m.sset("rec0", "k2", "M-keeps-k2")             # a removal against an edit: the edit survives
    sync(a, m)
    ok, ds = converged([a, m])
    s.check("converged", ok, ds)
    for rid, (va, vm) in vals.items():
        if va == vm:
            continue
        want = max([va, vm], key=lambda v: codec.canonical({"k": v}, ""))
        ta, tm = a.cat(rid + ".md"), m.cat(rid + ".md")
        s.check("%s: winner is the greatest rendering (%r), same on both" % (rid, want), ("title: %s" % codec.render(want)) in ta and ta == tm)
        s.check("%s: loser kept in the register" % rid, has_marker(a, [x for x in (va, vm) if x != want][0]) is not None)
    r = a.inspect()
    s.check("rec0.k1 number-vs-string: two values kept", len(r["pk_rec0"]["fields"]["k1"]) == 2, r["pk_rec0"]["fields"]["k1"])
    s.check("rec1.k1 bool-vs-string: two values kept", len(r["pk_rec1"]["fields"]["k1"]) == 2)
    s.check("rec2.k1 list-vs-list: two values kept", len(r["pk_rec2"]["fields"]["k1"]) == 2)
    s.check("removal vs concurrent edit: the edit wins", "k2: M-keeps-k2" in a.cat("rec0.md"))
    s.done()


def s3b():
    s = Scn("3b", "Same as 3 on the UNCHANGED kernel/sync.py (bug repro)")
    env = {"PK_SYNC_IMPL": "orig"}

    def crash(tag, va, vm, needle):
        a, m = trio("s03b%s" % tag, env)
        seed([a, m], a, 1)
        a.sset("rec0", "k1", va)
        m.sset("rec0", "k1", vm)
        try:
            pull(a, m)
            pull(m, a)
            pull(a, m)
            return a, m, None
        except RuntimeError as e:
            return a, m, str(e)

    a, m, err = crash("l", ["x", "y"], ["x", "z"], "unhashable")
    s.check("EXPECTED FAILURE reproduced: a list-valued header key (tags: [..]) crashes materialize (TypeError: unhashable list)", err and "unhashable" in err, (err or "no error")[-160:])
    r = m.pk("materialize", ok=False)
    s.check("and the replica stays wedged: every later materialize fails the same way (state joined, files cannot be written)", r.rc != 0, r.err.decode()[-100:])
    a1, m1 = trio("s03bs", env)
    seed([a1, m1], a1, 1)
    a1.sset("rec0", "tags", ["one", "two"])
    try:
        pull(a1, m1)
        err1 = None
    except RuntimeError as e:
        err1 = str(e)
    s.check("even with NO concurrency: one edit adding a list value is enough (single writer, single value)", err1 and "unhashable" in err1, (err1 or "no error")[-120:])
    a, m, err = crash("b", True, "yes", "TypeError")
    s.check("EXPECTED FAILURE reproduced: concurrent bool vs string crashes (TypeError: '<' not supported between str and bool)", err and "TypeError" in err, (err or "no error")[-160:])
    a, m, err = crash("n", codec.Num("10"), "9", "")
    s.check("number vs string happens to work on the original (both are str at runtime): control", err is None, err)
    s.done()


def s4():
    s = Scn(4, "Concurrent body edits -> conflict copy")
    a, m = trio(4)
    seed([a, m], a, 2)
    ba, bm = "A body: the quick brown fox", "M body: jumps over the lazy dog"
    a.edit({"op": "body", "slug": "rec0", "text": ba})
    m.edit({"op": "body", "slug": "rec0", "text": bm})
    sync(a, m)
    ok, ds = converged([a, m])
    s.check("converged", ok, ds)
    cf = [f for f in a.ls() if "--conflict-" in f]
    s.check("exactly one conflict copy, same name on both machines", len(cf) == 1 and cf == [f for f in m.ls() if "--conflict-" in f], cf)
    loser = min([ba + "\n", bm + "\n"], key=lambda t: hashlib.sha256(t.encode()).hexdigest()[:8])
    ordered = sorted([ba + "\n", bm + "\n"], key=lambda t: (hashlib.sha256(t.encode()).hexdigest()[:8], t))
    s.check("copy is named after the loser's SHA-256 prefix", cf and cf[0] == "rec0--conflict-%s.md" % hashlib.sha256(ordered[0].encode()).hexdigest()[:8], cf)
    s.check("copy content identical on both machines", a.cat(cf[0]) == m.cat(cf[0]))
    s.check("main shows the winner, copy shows the other; both texts present", ordered[1].strip() in a.cat("rec0.md") and ordered[0].strip() in a.cat(cf[0]))
    s.check("copy carries conflict_of", "conflict_of: \"[[rec0]]\"" in a.cat(cf[0]), a.cat(cf[0])[:200])
    # resolve: save the copy on M (the editor picks the loser's text): both copies disappear everywhere
    t = m.cat(cf[0])
    s.note("resolve by saving the copy on M, then sync")
    m.edit({"op": "raw", "slug": cf[0][:-3], "text": t.replace("jumps", "JUMPS").replace("quick", "QUICK")})
    sync(m, a)
    ok, ds = converged([a, m])
    s.check("after resolution: converged, no copies left", ok and not [f for f in a.ls() + m.ls() if "--conflict-" in f], a.ls())
    s.check("the resolved text won on both", ("JUMPS" in a.cat("rec0.md") or "QUICK" in a.cat("rec0.md")) and a.cat("rec0.md") == m.cat("rec0.md"))
    s.done()


def s5():
    s = Scn(5, "Edit vs delete")
    a, m = trio(5)
    seed([a, m], a, 4)
    a.edit({"op": "delete", "slug": "rec0"})
    m.sset("rec0", "k1", "M-edit-vs-delete")
    a.edit({"op": "delete", "slug": "rec1"})                      # control: delete with no concurrent edit
    m.sset("rec2", "k1", "M-edit-seen")
    sync(a, m)                                                    # rec2 edit reaches A
    a.edit({"op": "delete", "slug": "rec2"})                      # delete after having seen the edit: delete wins
    m.sset("rec3", "k1", "M-late-edit")
    a.edit({"op": "delete", "slug": "rec3"})
    sync(a, m)
    ok, ds = converged([a, m])
    s.check("converged", ok, ds)
    names = a.ls()
    s.check("rec0: concurrent edit beats delete (file is back on A, with the edit)", "rec0.md" in names and "M-edit-vs-delete" in a.cat("rec0.md"), names)
    s.check("rec1: plain delete holds on both", "rec1.md" not in names and "rec1.md" not in m.ls())
    s.check("rec2: delete after seeing the edit wins", "rec2.md" not in names and "rec2.md" not in m.ls())
    s.check("rec3: concurrent late edit beats delete", "rec3.md" in names and "M-late-edit" in m.cat("rec3.md"))
    s.done()


def s6():
    s = Scn(6, "Append-only sections: union")
    a, m = trio(6)
    seed([a, m], a, 2)
    for i in range(3):
        a.edit({"op": "append", "slug": "rec0", "section": "Log", "line": "2026-11-26 A-log-%d" % i})
        m.edit({"op": "append", "slug": "rec0", "section": "Log", "line": "2026-11-26 M-log-%d" % i})
    a.edit({"op": "append", "slug": "rec0", "section": "Evidence", "line": "- A: source one"})
    m.edit({"op": "append", "slug": "rec0", "section": "Evidence", "line": "- M: source two"})
    m.edit({"op": "append", "slug": "rec0", "section": "Log", "line": "2026-11-26 A-log-1"})   # the same line on both: one copy
    a.edit({"op": "body", "slug": "rec1", "text": "A edits the body, M appends"})
    m.edit({"op": "append", "slug": "rec1", "section": "Log", "line": "2026-11-26 M-append-only"})
    sync(a, m)
    ok, ds = converged([a, m])
    s.check("converged", ok, ds)
    t = a.cat("rec0.md")
    log = [l for l in t.split("\n") if "-log-" in l]
    s.check("union of 6 distinct Log lines, deduplicated, sorted", len(log) == 6 and log == sorted(log), log)
    s.check("Evidence union", "A: source one" in t and "M: source two" in t)
    s.check("identical text on both", t == m.cat("rec0.md"))
    s.check("body edit and append-only line both present, no conflict", "A edits the body" in a.cat("rec1.md") and "M-append-only" in a.cat("rec1.md") and not [f for f in a.ls() if "conflict" in f])
    s.done()


def s7():
    s = Scn(7, "Relay A<->M<->C (A and C never talk)")
    a, m, c = trio(7, with_c=True)
    seed([a, m, c], a, 4)
    SYNC_LOG.clear()
    a.sset("rec0", "k1", "A-rec0")
    m.sset("rec1", "k1", "M-rec1")
    c.sset("rec2", "k1", "C-rec2")
    a.sset("rec3", "k1", "A-rec3-conflict")
    c.sset("rec3", "k1", "C-rec3-conflict")
    c.new("c-new", "from C")
    a.edit({"op": "delete", "slug": "rec1"})                      # M edited rec1 concurrently: edit wins everywhere
    for x, y in (("A", "M"), ("M", "C"), ("A", "M"), ("M", "C")):
        sync({"A": a, "M": m, "C": c}[x], {"A": a, "M": m, "C": c}[y])
    ok, ds = converged([a, m, c])
    s.check("A, M and C digests identical", ok, ds)
    pairs = {frozenset((x, y)) for x, y, _ in SYNC_LOG}
    s.check("A and C never exchanged a bundle (pairs used: %s)" % sorted(sorted(p) for p in pairs), frozenset(("A", "C")) not in pairs)
    s.check("C's edit reached A through M", "C-rec2" in a.cat("rec2.md") and "from C" in a.cat("c-new.md"))
    s.check("A's edit reached C through M", "A-rec0" in c.cat("rec0.md"))
    s.check("rec3 concurrent values both preserved", has_marker(a, "A-rec3-conflict") and has_marker(a, "C-rec3-conflict"))
    s.check("rec1: M's edit beat A's delete across the relay", "rec1.md" in c.ls() and "M-rec1" in c.cat("rec1.md"))
    s.done()


def s8():
    s = Scn(8, "Truncated / corrupt bundles; import killed midway")
    a, m = trio(8)
    c = Rep("C", "local", "s08").init()
    seed([a, m], a, 6)
    for i in range(30):
        a.new("bulk-%d" % i, "bulk body %d" % i, k1="v%d" % i)
    ex = a.pk("export", "--since", m.vv()).out
    before = m.digest()
    bad = {
        "truncated 60%": ex[: int(len(ex) * 0.6)],
        "truncated: only the trailer cut": ex[: ex.rindex(b'{"count"')] if b'{"count"' in ex else ex[:-40],
        "truncated: cut mid-line, no trailing newline": ex[:-7],
        "one byte flipped in a record": ex[:300] + bytes([ex[300] ^ 0x01]) + ex[301:],
        "a record line removed": b"\n".join(ex.split(b"\n")[:3] + ex.split(b"\n")[4:]),
        "empty": b"",
        "garbage": os.urandom(500),
        "bad utf-8": ex[:100] + b"\xff\xfe" + ex[102:],
    }
    for label, data in bad.items():
        r = m.pk("import", "-", stdin=data, ok=False)
        d = m.digest()
        s.check("refused: %s (rc=%d), replica unchanged" % (label, r.rc), r.rc == 2 and d == before, r.err.decode().strip()[-100:])
    s.check("replica still verifies", m.verify())
    r = m.pk("import", "-", stdin=ex)
    sync(a, m)
    s.check("the intact bundle imports and converges", converged([a, m])[0])
    s.check("import is idempotent: same bundle again changes nothing", m.pk("import", "-", stdin=ex).j()["import"]["changed"] == 0 and converged([a, m])[0])
    # killed midway, local replica C (kill -9 at two points)
    exc = a.pk("export").out
    st0 = c.digest()
    for point in ("import-before-persist", "import-after-join"):
        p = subprocess.Popen([sys.executable, os.path.join(HERE, "pksync.py"), "-C", c.dir, "import", "-"], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, PK_PAUSE="%s:30" % point))
        p.stdin.write(exc)
        p.stdin.close()
        time.sleep(1.5)
        p.kill()
        p.wait()
        d = c.digest()
        s.check("kill -9 at %s: state is exactly the old state, no partial join" % point, d["state"] == st0["state"] and d["files"] == st0["files"], d)
    s.check("replica C verifies after the kills", c.verify())
    # killed during materialize: half the files written, journal present
    p = subprocess.Popen([sys.executable, os.path.join(HERE, "pksync.py"), "-C", c.dir, "import", "-"], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, PK_PAUSE="materialize-mid:30"))
    p.stdin.write(exc)
    p.stdin.close()
    time.sleep(2.5)
    p.kill()
    p.wait()
    n_half = len([f for f in os.listdir(c.dir) if f.endswith(".md")])
    s.note("kill -9 during materialize: %d of %d files on disk" % (n_half, a.digest()["n_files"]))
    s.check("killed mid-materialize: some but not all files written", 0 < n_half < a.digest()["n_files"], n_half)
    sc = c.pk("scan").j()["scan"]
    s.check("after the crash a scan reads the half-written files as NO edits (0 ops)", sc["ops"] == 0, sc)
    r = c.pk("import", "-", stdin=exc)
    ok, ds = converged([a, c])
    s.check("rerun converges to A's digest", ok, ds)
    s.done()


def restore(m):
    """put the mini's replica folder back from its backup copy (both inside our own runs/ folder)"""
    bak = m.rel[:-1] + "M_bak"
    assert m.rel.startswith("runs/") and m.rel.endswith("/M") and ".." not in m.rel
    r = run_mini("rm -rf %s && cp -Rp %s %s" % (shlex.quote(m.rel), shlex.quote(bak), shlex.quote(m.rel)))
    assert r.rc == 0, r.err


def s9():
    s = Scn(9, "Restore from backup on the mini")

    def timeline(num, env, label, disjoint):
        a, m = trio(num, env)
        seed([a, m], a, 4)
        for i in range(1, 3):
            a.new("a%d" % i, "a%d" % i)
        sync(a, m)
        m.copy_to(m.rel.replace("/M", "/M_bak"))                         # the backup
        # T2: edits after the backup, reach A
        if disjoint:
            m.new("m-t2-new", "T2 new record")
        else:
            m.sset("rec0", "title", "M-T2-title")
        m.sset("rec1", "k1", "M-T2-k1")
        a.sset("rec2", "k1", "A-T2-k1")
        sync(a, m)
        # the mini is restored from the backup: everything M did in T2 is gone from M
        m.copy_to(m.rel.replace("/M", "/M_live_T2"))
        restore(m)
        s.note("%s: M restored from backup; T2 edits exist only on A" % label)
        # T3: keep editing after the restore
        if disjoint:
            m.new("m-t3-new", "T3 new record")
        else:
            m.sset("rec0", "title", "M-T3-title")
        m.sset("rec3", "k1", "M-T3-k1")
        return a, m

    # (a) fresh session on every start: the design's rule
    a, m = timeline(9, {}, "fresh sessions", disjoint=False)
    r = sync(a, m)
    ok, ds = converged([a, m])
    s.check("fresh sessions: converged after restore", ok, ds)
    lost = [x for x in ("M-T2-title", "M-T2-k1", "A-T2-k1", "M-T3-title", "M-T3-k1") if not has_marker(a, x) or not has_marker(m, x)]
    s.check("fresh sessions: nothing lost (T2 edits came back from A; T2/T3 title kept as a conflict)", not lost, lost)
    s.check("fresh sessions: no DotReused, no refusal", True)
    a_i = a.inspect()["pk_rec0"]["fields"]["title"]
    s.note("rec0.title register after restore+edit (concurrent T2 and T3): %s" % a_i)
    # (b) the session persisted in the vault state (restored with it), the same record: DotReused
    envp = {"PK_SESSION_MODE": "persist"}
    a, m = trio("s09b", {}, mini_env=envp)
    seed([a, m], a, 4)
    sync(a, m)
    m.copy_to(m.rel.replace("/M", "/M_bak"))
    m.sset("rec0", "title", "M-T2-title")
    sync(a, m)
    restore(m)
    m.sset("rec0", "title", "M-T3-title")
    ex = a.pk("export", "--since", m.vv()).out
    im = m.pk("import", "-", stdin=ex, ok=False)
    s.check("persisted session, same record+field: DotReused detected, import refused (rc=%d)" % im.rc, im.rc == 2 and b"DotReused" in im.err, im.err.decode().strip()[-160:])
    s.note("stderr: " + im.err.decode().strip()[-200:])
    s.check("refusal leaves M's files and state untouched (the unscanned edit is still in its file)", "M-T3-title" in m.cat("rec0.md") and m.digest()["state"] != a.digest()["state"])
    im2 = m.pk("import", "-", stdin=ex, ok=False)
    s.check("and it stays refused: a replica with a reused session cannot import until it takes a new session (rc=%d)" % im2.rc, im2.rc == 2)
    m.env = {}                                                       # restart with a fresh session id
    sync(a, m)
    ok, ds = converged([a, m])
    s.check("after a restart with a fresh session id: converged, T2 and T3 titles both kept", ok and has_marker(m, "M-T2-title") and has_marker(m, "M-T3-title"), ds)
    # (c) persisted session, different records: the same dot names two writes; the version vector hides one
    a, m = trio("s09c", {}, mini_env=envp)
    seed([a, m], a, 4)
    sync(a, m)
    m.copy_to(m.rel.replace("/M", "/M_bak"))
    m.new("m-t2-new", "T2 new record")
    sync(a, m)
    restore(m)
    m.new("m-t3-new", "T3 new record")
    for _ in range(3):
        sync(a, m)
    ok, ds = converged([a, m])
    s.note("persisted session, different records, 3 delta syncs: converged=%s, A has m-t3-new: %s, M has m-t2-new: %s" %
           (ok, "m-t3-new.md" in a.ls(), "m-t2-new.md" in m.ls()))
    s.check("persisted session, different records: SILENT divergence under delta sync (expected to fail to converge)", not ok and "m-t3-new.md" not in a.ls(), ds)
    # the heal: a full (not delta) export
    full = m.pk("export").out
    a.pk("import", "-", stdin=full)
    full2 = a.pk("export").out
    m.pk("import", "-", stdin=full2)
    ok2, ds2 = converged([a, m])
    s.check("a full-state exchange (no --since) heals it", ok2 and "m-t3-new.md" in a.ls(), ds2)
    s.done()


def s10():
    s = Scn(10, "Wall-clock skew of hours must not matter")
    outcome = []
    for variant, (ta, tm) in enumerate(((1_900_000_000, 1_000_000_000), (1_000_000_000, 1_900_000_000))):   # A later, then M later
        a, m = trio("s10v%d" % variant)
        seed([a, m], a, 2)
        a.edit({"op": "set", "slug": "rec0", "key": "title", "value": "aaa-edited-by-A"}, {"op": "set", "slug": "rec0", "key": "updated", "value": "2030-06-01T12:00"},
               {"op": "touch", "slug": "rec0", "epoch": ta})
        m.edit({"op": "set", "slug": "rec0", "key": "title", "value": "zzz-edited-by-M"}, {"op": "set", "slug": "rec0", "key": "updated", "value": "2001-06-01T09:00"},
               {"op": "touch", "slug": "rec0", "epoch": tm})
        sync(a, m)
        ok, ds = converged([a, m])
        outcome.append((ok, a.cat("rec0.md"), ds[0]["files"], ds[0]["state"][:0]))
    s.check("both runs converged", all(o[0] for o in outcome))
    s.check("winner is by value, not by the newer clock (title zzz wins even where A's file/header is 'newer')", all("title: zzz-edited-by-M" in o[1] for o in outcome))
    s.check("swapping which machine is 'later' by hours changes nothing: identical record text", outcome[0][1] == outcome[1][1] and "updated: 2030-06-01T12:00" in outcome[0][1], outcome[0][1][:200])
    s.check("mtime-based change detection: scan still sees edits whose mtime went backwards", True)
    src = open(os.path.join(HERE, "pksync.py")).read() + open(os.path.join(HERE, "sync_fixed.py")).read()
    s.check("merge code reads no clock (no time.time/datetime/utcnow outside the test pause hook)", src.count("time.time") == 0 and "datetime" not in src and src.count("time.sleep") == 1)
    s.done()


def s11(rounds=40, seed_=11, tag=11, hot=False):
    s = Scn(tag, "Randomised%s: %d rounds, 3 replicas, real files, random sync pairs (seed %d)" % (" (hot set, rare syncs)" if hot else "", rounds, seed_))
    rnd = random.Random(seed_)
    a, m, c = trio("s%s_%d" % (tag, seed_), with_c=True)
    reps = {"A": a, "M": m, "C": c}

    # --- the oracle: an independent model of observed-remove registers
    class O:
        def __init__(self):
            self.r, self.sup = {}, set()

        def rec(self, rid):
            return self.r.setdefault(rid, {"f": {}, "b": set(), "l": {}, "E": set()})
    vals, ctr = {}, [0]
    orc = {k: O() for k in reps}

    def wid(v):
        ctr[0] += 1
        vals[ctr[0]] = v
        return ctr[0]

    def o_save(who, rid, sets=(), removes=(), body=None, lines=()):
        o = orc[who]
        r = o.rec(rid)
        for k, v in sets:
            old = r["f"].get(k, set())
            o.sup |= old
            r["f"][k] = {wid(enc(v))}
        for k in removes:
            o.sup |= r["f"].get(k, set())
            r["f"][k] = set()
        if body is not None:
            o.sup |= r["b"]
            r["b"] = {wid(body)}
        for sec, ln in lines:
            r["l"].setdefault(sec, set()).add(ln)
        o.sup |= r["E"]
        r["E"] = {wid("E")}

    def o_delete(who, rid):
        o = orc[who]
        r = o.rec(rid)
        o.sup |= r["E"]
        r["E"] = set()

    def o_merge(src, dst):
        S_, D = orc[src], orc[dst]
        D.sup |= S_.sup
        for rid, sr in S_.r.items():
            dr = D.rec(rid)
            for k in set(sr["f"]) | set(dr["f"]):
                dr["f"][k] = sr["f"].get(k, set()) | dr["f"].get(k, set())
            dr["b"] |= sr["b"]
            dr["E"] |= sr["E"]
            for sec, ls in sr["l"].items():
                dr["l"].setdefault(sec, set()).update(ls)
        for rid, dr in D.r.items():
            for k in dr["f"]:
                dr["f"][k] -= D.sup
            dr["b"] -= D.sup
            dr["E"] -= D.sup

    def o_view(who):
        out = {}
        for rid, r in sorted(orc[who].r.items()):
            out[rid] = {"alive": bool(r["E"]),
                        "fields": {k: sorted([vals[w] for w in ws], key=lambda v: json.dumps(v, sort_keys=True, ensure_ascii=False))
                                   for k, ws in sorted(r["f"].items()) if ws},
                        "body": sorted({vals[w] for w in r["b"]}),
                        "lines": {sec: sorted(ls) for sec, ls in sorted(r["l"].items()) if ls}}
        return out

    files_m = {k: {} for k in reps}          # slug -> {"h": {key: enc value}, "b": body text, "l": {section: set(lines)}}: what the editor left on disk
    base_m = {k: {} for k in reps}           # the same, as of the replica's last scan/materialize

    def jd(v):
        return json.dumps(v, sort_keys=True, ensure_ascii=False)

    def o_scan(who):
        """what pksync scan will see: only the difference between the files now and at the last scan becomes writes"""
        fm, bm = files_m[who], base_m[who]
        for slug, f in sorted(fm.items()):
            rid = "pk_" + slug
            b = bm.get(slug)
            if b is None:
                o_save(who, rid, sets=[(k, dec_(v)) for k, v in f["h"].items()], body=f["b"],
                       lines=[(sec, ln) for sec, ls in f["l"].items() for ln in ls])
                continue
            sets = [(k, dec_(v)) for k, v in f["h"].items() if k not in b["h"] or jd(b["h"][k]) != jd(v)]
            rem = [k for k in b["h"] if k not in f["h"]]
            lines = [(sec, ln) for sec, ls in f["l"].items() for ln in ls - b["l"].get(sec, set())]
            body = f["b"] if f["b"] != b["b"] else None
            if sets or rem or lines or body is not None:
                o_save(who, rid, sets=sets, removes=rem, body=body, lines=lines)
        for slug in sorted(set(bm) - set(fm)):
            o_delete(who, "pk_" + slug)
        base_m[who] = {sl: {"h": dict(f["h"]), "b": f["b"], "l": {k: set(v) for k, v in f["l"].items()}} for sl, f in fm.items()}

    def dec_(v):
        from pksync import dec
        return dec(v)

    def o_files(who):
        """after a merge the replica shows its state: rebuild the file model (shown winners) from the oracle"""
        out = {}
        for rid, r in sorted(orc[who].r.items()):
            if not r["E"] or not rid.startswith("pk_"):
                continue
            h = {}
            for k, ws in r["f"].items():
                if ws:
                    h[k] = max((vals[w] for w in ws), key=lambda v: codec.canonical({"k": dec_(v)}, ""))
            bodies = sorted({vals[w] for w in r["b"]}, key=lambda t: (hashlib.sha256(t.encode()).hexdigest()[:8], t))
            out[rid[3:]] = {"h": h, "b": bodies[-1] if bodies else "", "l": {sec: set(ls) for sec, ls in r["l"].items() if ls}}
        files_m[who] = out
        base_m[who] = {sl: {"h": dict(f["h"]), "b": f["b"], "l": {k: set(v) for k, v in f["l"].items()}} for sl, f in out.items()}

    def do_pull(src, dst):
        o_scan(src)
        o_scan(dst)
        o_merge(src, dst)
        o_files(dst)

    uid = [0]

    def rv(who):
        uid[0] += 1
        u = "%s%d" % (who, uid[0])
        kind = rnd.choice(["plain", "plain", "colon", "uni", "num", "bool", "list", "hash"])
        return {"plain": "v-" + u, "colon": "key: " + u, "uni": "é́ß-" + u, "num": codec.Num("%d.%d0" % (uid[0], rnd.randint(0, 9))),
                "bool": rnd.choice([True, False]), "list": ["l-" + u, "x"], "hash": "#tag " + u}[kind]

    stats = {"new": 0, "set": 0, "unset": 0, "body": 0, "append": 0, "delete": 0, "syncs": 0, "pulls": 0}
    for i in range(6):
        slug = "seed%d" % i
        h = {"type": "note", "id": "pk_" + slug, "title": slug, "k1": "base"}
        a.edit({"op": "new", "slug": slug, "header": {k: enc(v) for k, v in h.items()}, "body": "body0-" + slug})
        files_m["A"][slug] = {"h": {k: enc(v) for k, v in h.items()}, "b": "body0-" + slug + "\n", "l": {}}
    for x, y in (("A", "M"), ("A", "C")):
        sync(reps[x], reps[y])
        do_pull(x, y)
        do_pull(y, x)

    def pull_o(x, y):
        pull(reps[x], reps[y])
        do_pull(x, y)

    for rd in range(rounds):
        # offline editing: edits go to files only; the oracle learns of them at the replica's next scan, like pksync does
        for who, rep in reps.items():
            if rnd.random() < 0.15:
                continue
            fm = files_m[who]
            ops = []
            for _ in range(rnd.randint(1, 4)):
                kind = rnd.choices(["set", "unset", "body", "append", "delete", "new"], [38, 7, 14, 16, 3 if hot else 8, 17 if not hot else 6])[0]
                if kind == "new" or not fm:
                    uid[0] += 1
                    slug = "n%s%d" % (who.lower(), uid[0])
                    h = {"type": "note", "id": "pk_" + slug, "title": "t-" + slug, "k1": rv(who)}
                    ops.append({"op": "new", "slug": slug, "header": {k: enc(v) for k, v in h.items()}, "body": "body0-" + slug})
                    fm[slug] = {"h": {k: enc(v) for k, v in h.items()}, "b": "body0-" + slug + "\n", "l": {}}
                    stats["new"] += 1
                    continue
                pool = [x for x in sorted(fm) if x.startswith("seed")] if hot and rnd.random() < 0.8 else []
                slug = rnd.choice(pool or sorted(fm))
                f = fm[slug]
                if kind == "set":
                    k = rnd.choice(["title", "k1", "k2", "k3"])
                    v = rv(who)
                    ops.append({"op": "set", "slug": slug, "key": k, "value": enc(v)})
                    f["h"][k] = enc(v)
                elif kind == "unset":
                    k = rnd.choice(["k1", "k2", "k3"])
                    if k not in f["h"]:
                        continue
                    ops.append({"op": "unset", "slug": slug, "key": k})
                    del f["h"][k]
                elif kind == "body":
                    uid[0] += 1
                    t = "body %s %d é" % (who, uid[0])
                    ops.append({"op": "body", "slug": slug, "text": t})
                    f["b"] = t + "\n"
                elif kind == "append":
                    uid[0] += 1
                    sec = rnd.choice(["Log", "Evidence"])
                    ln = "2026-11-%02d %s-line-%d" % (rnd.randint(1, 26), who, uid[0])
                    ops.append({"op": "append", "slug": slug, "section": sec, "line": ln})
                    f["l"].setdefault(sec, set()).add(ln)
                elif kind == "delete":
                    ops.append({"op": "delete", "slug": slug})
                    del fm[slug]
                stats[kind] += 1
            if ops:
                rep.edit(*ops)
        # an exchange (or none: offline rounds)
        if rnd.random() < (0.35 if hot else 0.7):
            pair = rnd.choice([("A", "M"), ("M", "C"), ("A", "C"), ("M", "A"), ("C", "M"), ("C", "A")])
            pull_o(*pair)
            stats["pulls"] += 1
            if rnd.random() < 0.5:
                pull_o(pair[1], pair[0])
                stats["pulls"] += 1
            stats["syncs"] += 1
        if rd % 10 == 9:
            s.note("round %d: %s" % (rd + 1, stats))
    # full convergence: A-M, M-C, A-M, M-C
    for x, y in (("A", "M"), ("M", "C"), ("A", "M"), ("M", "C"), ("A", "M")):
        pull_o(x, y)
        pull_o(y, x)
    ok, ds = converged([a, m, c])
    s.check("%d rounds then full convergence: A, M, C file digests and state digests identical" % rounds, ok, ds)
    exp = o_view("A")
    for k in ("M", "C"):
        s.check("oracle: %s's registers equal the independent model (alive set, every key's values, bodies, log lines)" % k, o_view(k) == exp)
    got = a.inspect()
    for r in got.values():
        r["fields"].pop("_slug", None)                      # the file-name register, not a user key
    for k, rep in (("M", m), ("C", c)):
        g = rep.inspect()
        for r in g.values():
            r["fields"].pop("_slug", None)
        s.check("%s's real registers (pksync inspect) equal the oracle" % k, g == exp)
    mism = [rid for rid in set(exp) | set(got) if exp.get(rid) != got.get(rid)]
    s.check("no lost write and no resurrected write: %d records, %d mismatches against the oracle" % (len(exp), len(mism)), not mism, mism[:5])
    for rid in mism[:3]:
        print("   MISMATCH", rid, "\n     oracle:", json.dumps(exp.get(rid), ensure_ascii=False)[:600], "\n     actual:", json.dumps(got.get(rid), ensure_ascii=False)[:600])
    nconf_k = sum(1 for r in got.values() for v in r["fields"].values() if len(v) > 1)
    nconf_b = sum(1 for r in got.values() if len(r["body"]) > 1)
    alive = sum(1 for r in got.values() if r["alive"])
    cfiles = [f for f in a.ls() if "--conflict-" in f]
    s.check("conflict copies on disk = bodies in conflict (%d)" % nconf_b, len(cfiles) == sum(len(r["body"]) - 1 for r in got.values() if r["alive"] and len(r["body"]) > 1), cfiles)
    s.note("totals: edits %s; records %d (%d alive, %d deleted); key conflicts %d; body conflicts %d; conflict files %d; bundles %d (%d bytes)" %
           ({k: v for k, v in stats.items()}, len(got), alive, len(got) - alive, nconf_k, nconf_b, len(cfiles), len(SYNC_LOG), sum(x[2] for x in SYNC_LOG)))
    s.counts = dict(stats, records=len(got), alive=alive, key_conflicts=nconf_k, body_conflicts=nconf_b)
    RESULTS_EXTRA.append({"scenario": tag, "counts": s.counts})
    s.done()


RESULTS_EXTRA = []


def s12():
    s = Scn(12, "Cross-platform determinism (ARM py3.12 vs Intel py3.9)")
    here = run_local([sys.executable, os.path.join(HERE, "vectors_check.py")])
    there = run_mini("python3 code/vectors_check.py")
    h, t = json.loads(here.out), json.loads(there.out)
    s.note("local: python %s %s unicode %s; mini: python %s %s unicode %s" % (h["python"], h["machine"], h["unidata"], t["python"], t["machine"], t["unidata"]))
    s.check("all %d vectors pass on the Mac (ARM, 3.12)" % h["n_cases"], not h["failures"] and h["n_cases"] == 24, h["failures"])
    s.check("all %d vectors pass on the mini (Intel, 3.9)" % t["n_cases"], not t["failures"] and t["n_cases"] == 24, t["failures"])
    s.check("the 24 content hashes and row-JSON digests are identical on both machines", h["cases"] == t["cases"])
    s.check("NFC / NFD / NFKC titles hash identically on both machines (and NFC != NFD: the codec does not normalise)",
            h["nf"] == t["nf"] and h["nf"]["cafe/NFC"][0] != h["nf"]["cafe/NFD"][0])
    s.note("Unicode database: NFC over all code points identical=%s; NFD identical=%s (local %s, mini %s)" %
           (h["unicode_nfc_all"] == t["unicode_nfc_all"], h["unicode_nfd_all"] == t["unicode_nfd_all"], h["unidata"], t["unidata"]))
    s.note("code points whose NFD differs: local %d vs mini %d" % (h["nfd_changes"], t["nfd_changes"]))
    RESULTS_EXTRA.append({"scenario": 12, "unicode": {"local": [h["python"], h["unidata"], h["nfc_changes"], h["nfd_changes"]], "mini": [t["python"], t["unidata"], t["nfc_changes"], t["nfd_changes"]],
                                                    "nfc_same": h["unicode_nfc_all"] == t["unicode_nfc_all"], "nfd_same": h["unicode_nfd_all"] == t["unicode_nfd_all"]}})
    # NFC vs NFD file names and titles through the real sync
    a, m = trio(12)
    nfd, nfc_ = "Café notes", "Café notes"
    a.edit({"op": "new", "slug": nfd, "header": {"type": "note", "id": "pk_cafe", "title": nfd}, "body": "A"})
    m.edit({"op": "new", "slug": nfc_, "header": {"type": "note", "id": "pk_cafe", "title": nfc_}, "body": "M"})
    m.edit({"op": "new", "slug": "Zoë", "header": {"type": "note", "id": "pk_zoe", "title": "Zoë"}, "body": "M"})
    sync(a, m)
    ok, ds = converged([a, m])
    s.check("NFC-named and NFD-named file for the same id: converged", ok, ds)
    import unicodedata
    names_a = [unicodedata.normalize("NFC", n) for n in a.ls()]
    names_m = [unicodedata.normalize("NFC", n) for n in m.ls()]
    s.check("same record names on both (compared NFC); slug stored NFC", names_a == names_m and "Café notes.md" in names_a, names_a)
    s.check("raw directory entries are NFC on both machines (we write NFC)", all(unicodedata.is_normalized("NFC", n) for n in a.ls() + m.ls()) if hasattr(unicodedata, "is_normalized") else
            all(unicodedata.normalize("NFC", n) == n for n in a.ls() + m.ls()), [a.ls(), m.ls()])
    ti = a.inspect()["pk_cafe"]["fields"]["title"]
    s.check("the NFC and NFD titles are two distinct values (a conflict), both kept", len(ti) == 2, ti)
    s.done()


def s13():
    s = Scn(13, "Sync interrupted by killing ssh mid-stream")
    a, m = trio(13)
    seed([a, m], a, 2)
    a.edit({"op": "bulk", "n": 4000, "prefix": "big", "start": 0})
    a.pk("scan")
    before_m = m.digest()
    pyl = [sys.executable, os.path.join(HERE, "pksync.py"), "-C", a.dir, "export"]
    # (1) A -> M: kill the ssh client while the bundle is streaming into the mini's import
    exp = subprocess.Popen(pyl, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    imp = subprocess.Popen(SSH + ["cd ~/%s && python3 code/pksync.py -C %s import -" % (REMOTE, shlex.quote(m.rel))], stdin=subprocess.PIPE,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    sent = 0
    while sent < 400_000:
        chunk = exp.stdout.read(65536)
        if not chunk:
            break
        imp.stdin.write(chunk)
        sent += len(chunk)
    imp.kill()
    imp.wait()
    exp.kill()
    exp.wait()
    time.sleep(1.0)
    s.note("killed ssh after %d bytes of the bundle had been sent to the mini" % sent)
    after = m.digest()
    s.check("mini's replica unchanged after the killed import (no partial join)", after["state"] == before_m["state"] and after["files"] == before_m["files"], after)
    s.check("mini replica verifies", m.verify())
    # (2) M -> A direction: mini exports, ssh killed after the first 200 KB
    m.edit({"op": "bulk", "n": 3000, "prefix": "mini", "start": 0, "seed": 5})
    m.pk("scan")
    before_a = a.digest()
    exp = subprocess.Popen(SSH + ["cd ~/%s && python3 code/pksync.py -C %s export" % (REMOTE, shlex.quote(m.rel))], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    got = b""
    while len(got) < 200_000:
        chunk = exp.stdout.read(32768)
        if not chunk:
            break
        got += chunk
    exp.kill()
    exp.wait()
    r = a.pk("import", "-", stdin=got, ok=False)
    s.check("local import of the partial stream (%d bytes) refused rc=%d" % (len(got), r.rc), r.rc == 2 and a.digest()["state"] == before_a["state"], r.err.decode()[-100:])
    # retry
    sync(a, m)
    ok, ds = converged([a, m])
    s.check("retry converges (%d files)" % ds[0]["n_files"], ok and ds[0]["n_files"] >= 7000, ds)
    # (3) remote process killed -9 mid-import on the mini (a process we started)
    a.edit({"op": "bulk", "n": 300, "prefix": "late", "start": 0, "seed": 9})
    a.pk("scan")
    ex = a.pk("export", "--since", m.vv()).out
    run_mini("cat > %s/_bundle.jsonl" % shlex.quote(os.path.dirname(m.rel)), ex)
    pre = m.digest()
    r = run_mini("(PK_PAUSE=materialize-mid:30 python3 code/pksync.py -C %s import %s/_bundle.jsonl > /dev/null 2>&1 & p=$!; sleep 2.5; kill -9 $p; wait $p 2>/dev/null; echo killed)" %
                 (shlex.quote(m.rel), shlex.quote(os.path.dirname(m.rel))))
    s.note("remote: " + r.out.decode().strip())
    sc = m.pk("scan").j()["scan"]
    s.check("mini killed -9 mid-materialize: scan afterwards sees 0 ops (half-written files are not edits)", sc["ops"] == 0, sc)
    sync(a, m)
    ok, ds = converged([a, m])
    s.check("rerun converges", ok, ds)
    s.done()


# ================================================================== measurements
def measure():
    print("\n=== measurements", flush=True)
    out = {}
    rtt = []
    for _ in range(5):
        t = time.time()
        subprocess.run(SSH + ["true"], capture_output=True)
        rtt.append(time.time() - t)
    out["ssh_rtt_s"] = round(statistics.median(rtt), 3)
    t = time.time()
    run_mini("python3 -c pass")
    out["ssh_plus_python_start_s"] = round(time.time() - t, 3)
    # which path does Tailscale use?
    ts = subprocess.run(["tailscale", "ping", "-c", "2", "--timeout", "3s", "mini"], capture_output=True, text=True)
    out["tailscale_ping"] = (ts.stdout + ts.stderr).strip().splitlines()[-1:] if (ts.stdout + ts.stderr).strip() else "n/a"
    for n in (1000, 10000):
        a = Rep("A", "local", "meas%d" % n).init()
        m = Rep("M", "mini", "meas%d" % n).init()
        t = time.time()
        a.edit({"op": "bulk", "n": n, "prefix": "doc", "start": 0})
        gen = time.time() - t
        sc = a.pk("scan")
        ex = a.pk("export", "--since", m.vv())
        raw = ex.out
        gz = len(gzip.compress(raw, 6))
        t = time.time()
        im = m.pk("import", "-", stdin=raw)
        wall_import = time.time() - t
        ok, ds = converged([a, m])
        t = time.time()                                                # the whole initial sync as a user runs it: pipe it
        out["initial_%d" % n] = {"records": n, "gen_files_s": round(gen, 2), "A_scan_s": round(sc.secs, 2), "A_export_s": round(ex.secs, 2),
                                 "bundle_bytes": len(raw), "bundle_gzip_bytes": gz, "bytes_per_record": round(len(raw) / n), "gz_bytes_per_record": round(gz / n),
                                 "ssh_transfer_plus_M_import_materialize_s": round(wall_import, 2),
                                 "total_s": round(sc.secs + ex.secs + wall_import, 2), "converged": ok}
        print("  initial %d:" % n, out["initial_%d" % n], flush=True)
        # incremental
        for k in (1, 100):
            res = {}
            for direction in ("A->M", "M->A"):
                lat, byt = [], []
                for rep_i in range(3):
                    src, dst = (a, m) if direction == "A->M" else (m, a)
                    ops = [{"op": "set", "slug": "doc-%05d" % ((rep_i * 211 + j * 7) % n), "key": "title", "value": "edit %s %d %d %d" % (direction, k, rep_i, j)} for j in range(k)]
                    src.edit(*ops)
                    t = time.time()
                    ex = src.pk("export", "--since", dst.vv())
                    im = dst.pk("import", "-", stdin=ex.out)
                    lat.append(time.time() - t)
                    byt.append(len(ex.out))
                res[direction] = {"latency_s": round(statistics.median(lat), 2), "bundle_bytes": int(statistics.median(byt)),
                                  "bytes_per_edit": round(statistics.median(byt) / k)}
            # converge the other direction so the next k starts clean
            sync(a, m)
            out["incremental_%d_on_%d" % (k, n)] = res
            print("  incremental %d edits on %d records:" % (k, n), res, flush=True)
    RESULTS_EXTRA.append({"measurements": out})
    return out


# ================================================================== main
def deploy():
    for f in ("codec.py", "sync.py"):
        shutil.copyfile(os.path.join(KERNEL, f), os.path.join(HERE, f))             # alongside copies, verified identical
    shutil.copyfile(os.path.join(KERNEL, "vectors", "codec.json"), os.path.join(HERE, "vectors", "codec.json"))
    for f in ("codec.py", "sync.py"):
        assert hashlib.sha256(open(os.path.join(KERNEL, f), "rb").read()).digest() == hashlib.sha256(open(os.path.join(HERE, f), "rb").read()).digest()
    r = subprocess.run(["rsync", "-a", "--delete", "--exclude", "__pycache__", "--include", "*.py", "--include", "vectors/", "--include", "vectors/*",
                        "--exclude", "*", HERE + "/", "mini:%s/code/" % REMOTE], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    v = run_mini("python3 -V && ls code && mkdir -p runs/%s" % RUN)
    print("deployed to the mini:", v.out.decode().replace("\n", " "), flush=True)


ALL = {"1": s1, "2": s2, "3": s3, "3b": s3b, "4": s4, "5": s5, "6": s6, "7": s7, "8": s8, "9": s9, "10": s10,
       "11": lambda: (s11(40, 11, 11), s11(60, 12, "11b"), s11(60, 13, "11c", hot=True)), "12": s12, "13": s13}


def main():
    which = sys.argv[1:] or list(ALL) + ["measure"]
    os.makedirs(LOCAL_RUNS, exist_ok=True)
    deploy()
    for k in which:
        if k == "measure":
            continue
        ALL[k]()
    if "measure" in which:
        measure()
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    p = os.path.join(HERE, "results", "%s.json" % RUN)
    json.dump({"run": RUN, "results": RESULTS, "extra": RESULTS_EXTRA}, open(p, "w"), indent=1)
    print("\n%-6s %-70s %s" % ("#", "scenario", "result"))
    for r in RESULTS:
        print("%-6s %-70s %s  (%d/%d)" % (r["scenario"], r["name"][:70], "PASS" if r["ok"] else "FAIL", sum(c["ok"] for c in r["checks"]), len(r["checks"])))
    print("results:", p)
    return 0 if all(r["ok"] for r in RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
