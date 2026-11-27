"""Part 1: real git as a carrier, observed by observer.py (PKF 0.8 carrier rules).

python3 -B git_scenarios.py   -> raw_git.json, raw_git.txt

Every scenario runs in its own throwaway repo /tmp/pk-real-git-<name>-<pid>. Two observers watch each
worktree: GUARDED (the rules as proposed: defer while index.lock exists, discard a scan whose context or
H2 hint changed between its start and end) and UNGUARDED (scans whatever it sees), each with its own
device-state namespace. While a git command runs, both are polled in a tight loop, so they also see the
tree mid-operation.
"""
import json
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import observer as O  # noqa: E402

PID = os.getpid()
N = 300
BODY = "Lorem ipsum dolor sit amet, consectetur adipiscing elit. " * 70   # ~4 KB per note
FOLDERS = ("notes", "proj", "ref")
ROOTS = []
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
           GIT_COMMITTER_EMAIL="t@example.invalid", GIT_EDITOR="true", GIT_CONFIG_NOSYSTEM="1",
           HOME=os.environ.get("HOME", "/tmp"), GIT_CONFIG_GLOBAL="/dev/null")


def git(repo, *a, check=True):
    r = subprocess.run(["git", "-C", repo, *a], env=ENV, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(a)}: {r.returncode}\n{r.stdout}\n{r.stderr}")
    return r


def note_path(i):
    return f"{FOLDERS[i % 3]}/n{i:03d}.md"


def note(i, title=None, body=None):
    return (f"---\ntype: note\nid: pk_n{i:03d}\ntitle: {title or f'Note {i}'}\n---\n# Note {i}\n\n"
            f"{body or BODY}\n")


def write(repo, rel, text):
    p = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)


def mkroot(name):
    r = f"/tmp/pk-real-git-{name}-{PID}"
    ROOTS.append(r)
    os.makedirs(r)
    return r


def make_vault(name, n=N):
    r = mkroot(name)
    git(r, "init", "-q", "-b", "main")
    write(r, ".gitignore", ".plainkeep/\n")
    write(r, "plainkeep/vault.md", "---\ntype: vault\nid: pk_vault\nformat: pkf/0.8\nfiles_sync: carrier\n---\n")
    for i in range(n):
        write(r, note_path(i), note(i))
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "init")
    return r


class Pair:
    """A guarded and an unguarded observer on one worktree."""

    def __init__(self, root, machine="m-A", ctx_home="gitdir", naive=False):
        self.g = O.Observer(root, machine, ctx_home=ctx_home, naive_git=naive, guard=True, ns="engine")
        self.u = O.Observer(root, machine, ctx_home=ctx_home, naive_git=naive, guard=False, ns="unguarded")
        self.outcomes = {"g": {}, "u": {}}

    def scan(self, n=1):
        for _ in range(n):
            for tag, ob in (("g", self.g), ("u", self.u)):
                r = ob.scan()
                self.outcomes[tag][r] = self.outcomes[tag].get(r, 0) + 1

    def during(self, fn):
        """Run fn (git commands) in a thread while both observers scan in a tight loop."""
        err = []

        def run():
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                err.append(e)
        t = threading.Thread(target=run)
        t.start()
        polls = 0
        while t.is_alive():
            self.scan()
            polls += 1
        t.join()
        if err:
            raise err[0]
        self.scan(3)
        return polls


def items(ob, key=None):
    if key is None:
        key, _ = ob.context(create=False)
    return list(ob.load(key)["review"])


def all_contexts(ob):
    out = {}
    d = ob.state_dir()
    if not os.path.isdir(d):
        return out
    for h in os.listdir(d):
        p = os.path.join(d, h, "state.json")
        if os.path.exists(p):
            with open(p) as f:
                st = json.load(f)
            out[json.dumps(st["key"])] = st
    return out


def total_items(ob):
    return sum(len(st["review"]) for st in all_contexts(ob).values())


def kinds(ob):
    k = {}
    for st in all_contexts(ob).values():
        for kind, _, _ in st["review"]:
            kk = kind.split(":")[0] if kind.startswith("unparseable") else kind
            k[kk] = k.get(kk, 0) + 1
    return k


def would(ob):
    w = {"H0": 0, "H1": 0, "H2": 0}
    for st in all_contexts(ob).values():
        for H in w:
            w[H] += len(st["would"][H])
    return w


def invariants(pair, root, label):
    """Quiescent checks on the guarded observer (and the unguarded one for comparison)."""
    out = {}
    before = O.tree_hash(root)
    stats_before = {p: os.lstat(os.path.join(root, p)).st_mtime_ns for p in before}
    pair.scan(3)
    after = O.tree_hash(root)
    out["bytes_rewritten_by_scans"] = sum(1 for p in before if after.get(p) != before[p]) + \
        sum(1 for p in after if p not in before)
    out["mtimes_touched_by_scans"] = sum(1 for p, m in stats_before.items()
                                         if os.path.exists(os.path.join(root, p))
                                         and os.lstat(os.path.join(root, p)).st_mtime_ns != m)
    for tag, ob in (("guarded", pair.g), ("unguarded", pair.u)):
        ctxs = all_contexts(ob)
        dels = sum(1 for st in ctxs.values() for op in st["ops"] if op["kind"] == "delete" and not op.get("intent"))
        unexplained = 0
        for st in ctxs.values():
            covered = set()
            for kind, k, rid in st["review"]:
                if isinstance(rid, list):
                    covered |= set(rid)
                elif rid:
                    covered.add(rid)
            unexplained += sum(1 for r in st["missing"] if r not in covered)
        # the current context's index must equal a rebuild from the checkout
        key, _ = ob.context(create=False)
        st = ob.load(key)
        fresh = O.Observer(root, "m-rebuild", ctx_home="vault", ns="rebuild-" + str(time.time_ns()))
        files, _ = fresh.inventory({})
        rebuilt = {}
        for p, rec in files.items():
            if rec[2] and not rec[3]:
                rebuilt.setdefault(rec[2], p)
        cur = {r: p for r, p in st["index"].items() if r not in st["missing"]}
        # unreadable (conflicted) files keep their record but are not in a parse-only rebuild
        unread = {r for r, p in cur.items() if p in st["unparseable"]}
        mismatch = sum(1 for r in set(cur) | set(rebuilt) if r not in unread and cur.get(r) != rebuilt.get(r))
        recs = set()
        for st in ctxs.values():
            for kind, k, rid in st["review"]:
                recs |= set(rid) if isinstance(rid, list) else ({rid} if rid else {k})
        out[tag] = {"items": total_items(ob), "records_or_paths_with_items": len(recs), "kinds": kinds(ob), "observed_delete_ops": dels,
                    "absences_without_item": unexplained, "index_vs_rebuild_mismatch": mismatch,
                    "would_delete_managed": would(ob), "contexts": len(ctxs), "stats": dict(ob.stats)}
    out["scan_outcomes"] = pair.outcomes
    return out


def id_check(root):
    """Every note on disk still carries the id it was created with (nobody reassigned one)."""
    bad = 0
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in (".git", ".plainkeep")]
        for fn in fns:
            if fn.endswith(".md") and fn.startswith("n"):
                with open(os.path.join(dp, fn), "rb") as f:
                    data = f.read()
                if b"<<<<<<<" in data:
                    continue
                if f"id: pk_{fn[:-3]}".encode() not in data:
                    bad += 1
    return bad


RESULTS = {}


def record(name, pair, root, extra=None):
    inv = invariants(pair, root, name)
    inv["ids_reassigned_on_disk"] = id_check(root)
    if extra:
        inv.update(extra)
    last = getattr(pair, "last", None) or {"g": 0, "u": 0, "w": {"H0": 0, "H1": 0, "H2": 0}}
    inv["delta"] = {"items_guarded": inv["guarded"]["items"] - last["g"],
                    "items_unguarded": inv["unguarded"]["items"] - last["u"],
                    "would_guarded": {H: inv["guarded"]["would_delete_managed"][H] - last["w"][H] for H in last["w"]}}
    pair.last = {"g": inv["guarded"]["items"], "u": inv["unguarded"]["items"],
                 "w": dict(inv["guarded"]["would_delete_managed"])}
    RESULTS[name] = inv
    g = inv["guarded"]
    print(f"{name:34s} +items {inv['delta']['items_guarded']:3d} (unguarded +{inv['delta']['items_unguarded']}) "
          f"would+ {inv['delta']['would_guarded']}  |cum items {g['items']:3d} {g['kinds']}  dels {g['observed_delete_ops']}  "
          f"unexplained {g['absences_without_item']}  idxΔ {g['index_vs_rebuild_mismatch']}  "
          f"would {g['would_delete_managed']}  | unguarded items {inv['unguarded']['items']} "
          f"idxΔ {inv['unguarded']['index_vs_rebuild_mismatch']} would {inv['unguarded']['would_delete_managed']}",
          flush=True)


# ============================================================================ scenarios
def s01_branch_switch():
    r = make_vault("branch")
    p = Pair(r)
    p.scan(2)
    git(r, "checkout", "-q", "-b", "feature")
    p.scan(2)
    for i in range(10):
        git(r, "rm", "-q", note_path(i))
    for i in range(10, 160):
        write(r, note_path(i), note(i, body="feature edit " + BODY))
    for i in range(N, N + 5):
        write(r, note_path(i), note(i))
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "feature")
    p.scan(2)
    polls = []
    for b in ("main", "feature", "main", "feature", "main"):
        polls.append(p.during(lambda b=b: git(r, "checkout", "-q", b)))
    record("01 branch switch x5", p, r, {"polls_during_checkout": polls})
    # branch rename: is it a new context?
    git(r, "checkout", "-q", "feature")
    p.scan(2)
    k0, _ = p.g.context(create=False)
    m0 = p.g.load(k0)["member"]
    git(r, "branch", "-m", "feature", "feat2")
    p.scan(2)
    k1, _ = p.g.context(create=False)
    m1 = p.g.load(k1)["member"]
    record("01b branch rename", p, r, {"context_changed": k0 != k1, "member_changed": m0 != m1})


def s02_reset_hard():
    r = make_vault("reset")
    p = Pair(r)
    p.scan(2)
    # (a) staged new notes, then reset --hard: HEAD file AND commit unchanged
    for i in range(N, N + 3):
        write(r, note_path(i), note(i))
    git(r, "add", "-A")
    p.scan(2)
    h_before = open(os.path.join(r, ".git/HEAD")).read()
    c_before = git(r, "rev-parse", "HEAD").stdout
    p.during(lambda: git(r, "reset", "-q", "--hard"))
    same = (open(os.path.join(r, ".git/HEAD")).read() == h_before, git(r, "rev-parse", "HEAD").stdout == c_before)
    record("02a reset --hard, staged new x3", p, r, {"HEAD_file_same, commit_same": same})
    # (b) user rm of 3 tracked + 2 edits (an absence the person made), then reset --hard restores
    for i in range(20, 23):
        os.unlink(os.path.join(r, note_path(i)))
    for i in range(23, 25):
        write(r, note_path(i), note(i, body="local edit"))
    p.scan(2)
    p.during(lambda: git(r, "reset", "-q", "--hard"))
    record("02b rm x3 then reset --hard", p, r)
    # (c) reset --hard HEAD~1 where the last commit added 4 notes: HEAD file unchanged, commit changed
    for i in range(N + 10, N + 14):
        write(r, note_path(i), note(i))
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "four")
    p.scan(2)
    p.during(lambda: git(r, "reset", "-q", "--hard", "HEAD~1"))
    record("02c reset --hard HEAD~1 (4 notes)", p, r)


def s03_checkout_file():
    r = make_vault("cofile")
    p = Pair(r)
    p.scan(2)
    sigs = {}
    for i in (30, 31):
        write(r, note_path(i), note(i, body="unsaved idea"))
        sigs[i] = os.lstat(os.path.join(r, note_path(i))).st_ino
    p.scan(2)
    idx0 = open(os.path.join(r, ".git/index"), "rb").read()[-20:]
    p.during(lambda: git(r, "checkout", "--", note_path(30), note_path(31)))
    idx1 = open(os.path.join(r, ".git/index"), "rb").read()[-20:]
    ino_changed = sum(1 for i in (30, 31) if os.lstat(os.path.join(r, note_path(i))).st_ino != sigs[i])
    p.during(lambda: (write(r, note_path(32), note(32, body="x")), git(r, "restore", note_path(32))))
    record("03 checkout -- file x2, restore x1", p, r, {"inode_changed_by_checkout": ino_changed,
                                                        "index_checksum_changed": idx0 != idx1})


def s04_stash():
    r = make_vault("stash")
    p = Pair(r)
    p.scan(2)
    for i in (40, 41, 42):
        write(r, note_path(i), note(i, body="wip"))
    for i in (43, 44):
        os.unlink(os.path.join(r, note_path(i)))
    for i in (N + 20, N + 21):
        write(r, note_path(i), note(i))
    seg = p.g.intent("create", f"pk_n{N + 20:03d}", intent=True)      # an untracked log segment
    p.scan(2)
    p.during(lambda: git(r, "stash", "-q"))
    after_stash = total_items(p.g)
    p.during(lambda: git(r, "stash", "pop", "-q"))
    record("04a stash / pop (tracked only)", p, r, {"items_after_stash": after_stash})
    p.during(lambda: git(r, "stash", "-q", "-u"))
    seg_back = os.path.exists(os.path.join(r, seg))
    pop = git(r, "stash", "pop", "-q", check=False)
    p.scan(3)
    record("04b stash -u / pop (+untracked, +log segment)", p, r,
           {"segment_republished_while_stashed": seg_back, "pop_rc": pop.returncode,
            "pop_stderr": pop.stderr.strip()[-300:], "stash_list_after": git(r, "stash", "list").stdout.strip()})


def s05_rebase_conflict():
    r = make_vault("rebase")
    p = Pair(r)
    git(r, "checkout", "-q", "-b", "topic")
    write(r, note_path(50), note(50, title="Topic title"))
    write(r, note_path(51), note(51, body="topic body line"))
    git(r, "commit", "-q", "-am", "topic")
    git(r, "checkout", "-q", "main")
    write(r, note_path(50), note(50, title="Main title"))
    write(r, note_path(51), note(51, body="main body line"))
    git(r, "commit", "-q", "-am", "main")
    git(r, "checkout", "-q", "topic")
    p.scan(2)
    res = {}
    p.during(lambda: res.setdefault("rc", git(r, "rebase", "main", check=False).returncode))
    conflicted = sorted(git(r, "diff", "--name-only", "--diff-filter=U").stdout.split())
    k, gs = p.g.context(create=False)
    for f in conflicted:
        with open(os.path.join(r, f), "rb") as fh:
            res.setdefault("parse", {})[f] = O.parse_bytes(fh.read())[:4]
    record("05a rebase, conflicts open", p, r, {"rebase_rc": res["rc"], "conflicted": conflicted,
                                               "context_during": k[1][:20], "markers": gs.get("markers")})
    write(r, note_path(50), note(50, title="Merged title"))
    write(r, note_path(51), note(51, body="main body line\ntopic body line"))
    git(r, "add", "-A")
    p.during(lambda: git(r, "rebase", "--continue"))
    record("05b rebase resolved + continue", p, r)


def s06_merge_conflict():
    r = make_vault("merge")
    p = Pair(r)
    git(r, "checkout", "-q", "-b", "topic")
    write(r, note_path(60), note(60, title="Topic title"))
    write(r, note_path(61), note(61, body="topic body"))
    git(r, "rm", "-q", note_path(62))
    git(r, "commit", "-q", "-am", "topic")
    git(r, "checkout", "-q", "main")
    write(r, note_path(60), note(60, title="Main title"))
    write(r, note_path(61), note(61, body="main body"))
    write(r, note_path(62), note(62, body="main edits a note topic deleted"))
    git(r, "commit", "-q", "-am", "main")
    p.scan(2)
    rc = {}
    p.during(lambda: rc.setdefault("m", git(r, "merge", "topic", check=False).returncode))
    st = git(r, "status", "--porcelain").stdout
    record("06a merge, conflicts open (incl modify/delete)", p, r, {"merge_rc": rc["m"], "status": st.strip()})
    p.during(lambda: git(r, "merge", "--abort"))
    record("06b merge --abort", p, r)
    p.during(lambda: git(r, "merge", "topic", check=False))
    write(r, note_path(60), note(60, title="Merged"))
    write(r, note_path(61), note(61, body="main body\ntopic body"))
    git(r, "rm", "-q", note_path(62))                 # the person chose the delete
    git(r, "add", "-A")
    p.during(lambda: git(r, "commit", "-q", "--no-edit"))
    record("06c merge resolved (delete chosen)", p, r)


def s07_worktree():
    r = make_vault("wt")
    p = Pair(r)
    p.scan(2)
    wt = f"/tmp/pk-real-git-wt2-{PID}"
    ROOTS.append(wt)
    git(r, "worktree", "add", "-q", "-b", "wtb", wt)
    res = {"dotgit_is_file": os.path.isfile(os.path.join(wt, ".git"))}
    naive = O.Observer(wt, "m-A", ctx_home="gitdir", naive_git=True)
    k, gs = naive.context()
    res["naive_context"] = k[1]
    res["naive_hint"] = O.hints(gs)["H2"]
    keys = {}
    for home in ("vault", "gitdir", "common"):
        a = O.Observer(r, "m-A", ctx_home=home, ns="h-" + home)
        b = O.Observer(wt, "m-A", ctx_home=home, ns="h-" + home)
        a.scan(), b.scan()
        ka, kb = a.context(create=False)[0], b.context(create=False)[0]
        keys[home] = {"same_portable_id": ka[0] == kb[0], "main": ka[1], "wt": kb[1]}
    # both detached at the same commit: the context key then differs ONLY by the portable id
    git(r, "checkout", "-q", "--detach")
    git(wt, "checkout", "-q", "--detach", "main")
    for home in ("vault", "gitdir", "common"):
        a = O.Observer(r, "m-A", ctx_home=home, ns="h-" + home)
        b = O.Observer(wt, "m-A", ctx_home=home, ns="h-" + home)
        keys[home]["both_detached_same_key"] = a.context(create=False)[0] == b.context(create=False)[0]
    res["ctx_home"] = keys
    pw = Pair(wt)
    pw.scan(2)
    git(r, "checkout", "-q", "main")
    git(wt, "checkout", "-q", "wtb")
    pw.scan(2)
    # moving a linked worktree changes the lock key (machine id + path)
    wt3 = f"/tmp/pk-real-git-wt3-{PID}"
    ROOTS.append(wt3)
    git(r, "worktree", "move", wt, wt3)
    mv = O.Observer(wt3, "m-A", ctx_home="gitdir", ns="engine")
    mv.scan()
    res["after_worktree_move"] = dict(mv.stats)
    pw3 = Pair(wt3)
    pw3.scan(2)
    record("07 linked worktree", pw3, wt3, res)


def s08_clean():
    r = make_vault("clean")
    res = {}
    for home in ("vault", "gitdir"):
        p = Pair(r, ctx_home=home)
        p.scan(2)
        for i in range(N + 30, N + 33):
            write(r, note_path(i), note(i))            # never added to git
        p.scan(2)
        k0 = p.g.context(create=False)[0]
        p.during(lambda: git(r, "clean", "-q", "-fd"))
        res[home + ": clean -fd items"] = total_items(p.g)
        for i in range(N + 40, N + 43):
            write(r, note_path(i), note(i))
        p.scan(2)
        res[home + ": items before clean -fdx"] = total_items(p.g)
        rc = {}
        p.during(lambda: rc.setdefault("x", git(r, "clean", "-q", "-fdx", check=False)))
        res[home + ": clean -fdx rc"] = rc["x"].returncode
        res[home + ": clean -fdx stderr"] = rc["x"].stderr.strip()[-200:]
        res[home + ": items right after clean -fdx"] = total_items(p.g)
        k1 = p.g.context(create=False)[0]
        res[home + ": clean -fdx removed .plainkeep"] = not os.path.exists(os.path.join(r, ".plainkeep", "engine"))
        res[home + ": portable id survived -fdx"] = k0[0] == k1[0]
        p.scan(2)
        res[home + ": contexts_bootstrapped"] = p.g.stats.get("contexts_bootstrapped")
        if home == "vault":
            record("08a git clean -fd / -fdx (ctx id in .plainkeep)", p, r, dict(res))
        else:
            record("08b git clean -fd / -fdx (ctx id in gitdir)", p, r, dict(res))


def s09_sparse():
    r = make_vault("sparse")
    p = Pair(r)
    p.scan(2)
    p.during(lambda: git(r, "sparse-checkout", "set", "notes", "plainkeep"))
    present = sum(1 for i in range(N) if os.path.exists(os.path.join(r, note_path(i))))
    lsf = git(r, "ls-files", "-t").stdout.split("\n")
    skip = sum(1 for x in lsf if x.startswith("S "))
    record("09a sparse-checkout set notes", p, r, {"notes_present": present, "skip_worktree_entries": skip})
    p.during(lambda: git(r, "sparse-checkout", "disable"))
    record("09b sparse-checkout disable", p, r)
    # non-cone: exclude 5 single files inside a present folder
    p.during(lambda: git(r, "sparse-checkout", "set", "--no-cone", "/*",
                         *[f"!/{note_path(i)}" for i in (0, 3, 6, 9, 12)]))
    record("09c sparse non-cone, 5 files", p, r)


def s10_two_devices():
    a = make_vault("devA")
    origin = mkroot("origin")
    git(origin, "init", "-q", "--bare", "-b", "main")
    git(a, "remote", "add", "origin", origin)
    git(a, "push", "-q", "-u", "origin", "main")
    b = f"/tmp/pk-real-git-devB-{PID}"
    ROOTS.append(b)
    subprocess.run(["git", "clone", "-q", origin, b], env=ENV, check=True)
    pa, pb = Pair(a, "m-A"), Pair(b, "m-B")
    pa.scan(2)
    pb.scan(2)
    res = {"B_portable_id_differs": pa.g.context(create=False)[0][0] != pb.g.context(create=False)[0][0]}
    # A: 4 deletes (plain git), 3 edits, 2 renames, push; B pulls
    for i in (70, 71, 72, 73):
        git(a, "rm", "-q", note_path(i))
    for i in (74, 75, 76):
        write(a, note_path(i), note(i, body="A edit"))
    git(a, "mv", note_path(77), "notes/renamed-77.md")
    git(a, "mv", note_path(78), "ref/renamed-78.md")
    git(a, "commit", "-q", "-am", "A changes")
    pa.scan(2)
    git(a, "push", "-q")
    pb.during(lambda: git(b, "pull", "-q", "--no-rebase"))
    record("10a B pulls 4 git-rm, 3 edits, 2 git-mv", pb, b, res)
    # A deletes one through the engine: intent in the log, carried by git
    git(a, "rm", "-q", note_path(80))
    pa.g.intent("delete", "pk_n080", intent=True)
    pa.scan(2)
    git(a, "add", "-A")
    git(a, "commit", "-q", "-m", "engine delete")
    git(a, "push", "-q")
    before = total_items(pb.g)
    pb.during(lambda: git(b, "pull", "-q", "--no-rebase"))
    record("10b B pulls an engine delete (intent in log)", pb, b, {"new_items_on_B": total_items(pb.g) - before})
    # concurrent edits of one note -> pull conflict on B
    write(a, note_path(90), note(90, title="A title"))
    git(a, "commit", "-q", "-am", "A90")
    git(a, "push", "-q")
    write(b, note_path(90), note(90, title="B title"))
    git(b, "commit", "-q", "-am", "B90")
    pb.scan(2)
    rc = {}
    pb.during(lambda: rc.setdefault("p", git(b, "pull", "-q", "--no-rebase", check=False).returncode))
    record("10c B pull conflicts (header)", pb, b, {"pull_rc": rc["p"]})
    write(b, note_path(90), note(90, title="A and B title"))
    git(b, "add", "-A")
    git(b, "commit", "-q", "--no-edit")
    git(b, "push", "-q")
    pb.scan(2)
    pa.during(lambda: git(a, "pull", "-q", "--no-rebase"))
    # A rolls back its own last commit (which held its own log segment): own segment vanished
    pa.last = {"g": total_items(pa.g), "u": total_items(pa.u), "w": would(pa.g)}
    pa.during(lambda: git(a, "reset", "-q", "--hard", "HEAD~3"))
    record("10d A reset --hard HEAD~3 (own segment rolled back)", pa, a,
           {"A_status_after": git(a, "status", "--porcelain").stdout.strip()})


def main():
    t0 = time.time()
    for fn in (s01_branch_switch, s02_reset_hard, s03_checkout_file, s04_stash, s05_rebase_conflict,
               s06_merge_conflict, s07_worktree, s08_clean, s09_sparse, s10_two_devices):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            RESULTS[fn.__name__] = {"error": repr(e)}
    with open(os.path.join(HERE, "raw_git.json"), "w") as f:
        json.dump(RESULTS, f, indent=1, default=str)
    with open(os.path.join(HERE, "roots.txt"), "w") as f:
        f.write("\n".join(ROOTS) + "\n")
    print(f"done in {time.time() - t0:.1f}s; roots in roots.txt")


if __name__ == "__main__":
    main()
