"""Part 1: reproduce the five 0.6 failures with the copied 0.6 code (v06_*.py are verbatim copies of
proto/review2/replication/repl.py, conflicts/conflicts.py and conflicts/phone.py; nothing in them is edited).

Each repro_* returns a dict of numbers. test_repro.py asserts them and reruns the same cases on R1/R4.
"""
import os
import random
import shutil
import subprocess
import tempfile

import v06_conflicts as C6
import v06_phone as P6
import v06_repl as R6

GIT_ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
               GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null")


def tmpdir():
    return tempfile.mkdtemp(prefix="pk-review3-causal-", dir="/tmp")


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV, check=True, capture_output=True, text=True).stdout


def make_branch_repo(root, base=20, extra=100):
    """main has `extra` more notes than the maintenance branch `maint`."""
    git(root, "init", "-q", "-b", "maint")
    os.makedirs(os.path.join(root, "notes"))
    for i in range(base):
        with open(os.path.join(root, "notes", f"n{i:03d}.md"), "w") as f:
            f.write(R6.mk(f"n{i:03d}", f"base note {i}\n"))
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    git(root, "checkout", "-q", "-b", "main")
    for i in range(base, base + extra):
        with open(os.path.join(root, "notes", f"n{i:03d}.md"), "w") as f:
            f.write(R6.mk(f"n{i:03d}", f"main-only note {i}\n"))
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "main notes")


def disk_read(root):
    out = {}
    for dp, dn, fn in os.walk(root):
        if ".git" in dp.split(os.sep):
            continue
        for n in fn:
            full = os.path.join(dp, n)
            rel = os.path.relpath(full, root)
            with open(full) as f:
                out[rel] = f.read()
    return out


def disk_write(root, files):
    """Mirror the in-memory vault to disk (what the engine wrote or removed)."""
    cur = disk_read(root)
    for p in cur:
        if p not in files:
            os.remove(os.path.join(root, p))
    for p, t in files.items():
        if cur.get(p) != t:
            os.makedirs(os.path.dirname(os.path.join(root, p)) or root, exist_ok=True)
            with open(os.path.join(root, p), "w") as f:
                f.write(t)


def load(rep, root):
    rep.files.clear()
    for p, t in disk_read(root).items():
        rep.write(p, t)


# ---------------------------------------------------------------- 1a branch switch
def repro_a(extra=100):
    root = tmpdir()
    try:
        make_branch_repo(root, extra=extra)
        sim = R6.Sim("carrier", "syncthing", seed=1)
        rep = sim.reps["laptop"]
        load(rep, root)
        rep.tick()
        rep.tick()
        disk_write(root, rep.files)
        git(root, "switch", "-q", "maint")
        load(rep, root)
        rep.tick()                                   # 0.6: scan before exchange logs every missing record
        disk_write(root, rep.files)
        led = rep.ledger_lines()
        git(root, "switch", "-q", "main")
        load(rep, root)
        rep.tick()                                   # the notes come back with bytes the ledger lists
        disk_write(root, rep.files)
        status = git(root, "status", "--porcelain")
        deleted_on_disk = sum(1 for l in status.splitlines() if l.startswith(" D"))
        return {"tombstones": len(led), "trashed_on_return": rep.dev.stats["trashed"],
                "git_status_deleted": deleted_on_disk}
    finally:
        shutil.rmtree(root)


# ---------------------------------------------------------------- 1b late rename
def repro_b(n=50):
    sim = R6.Sim("carrier", "syncthing", seed=2)
    lap, ph = sim.reps["laptop"], sim.reps["phone"]
    for i in range(n):
        t = R6.mk(f"r{i}", f"text {i}\n")
        lap.write(f"a/r{i}.md", t)
        ph.write(f"a/r{i}.md", t)
    lap.tick()
    ph.tick()
    ph.tick()
    for i in range(n):                                # laptop renames a/rI.md -> b/rI.md; the carrier
        ph.remove(f"a/r{i}.md")                       # delivers the removal of the old path first
    ph.tick()
    tomb = len(ph.ledger_lines())
    for i in range(n):                                # the new path arrives late, same bytes
        ph.write(f"b/r{i}.md", R6.mk(f"r{i}", f"text {i}\n"))
    ph.tick()
    alive = sum(1 for p in ph.files if p.startswith("b/"))
    return {"renames": n, "tombstones": tomb, "trashed": ph.dev.stats["trashed"], "alive_after": alive}


# ---------------------------------------------------------------- 1c restore blocked
def repro_c(n=50):
    blocked = blocked_peers = 0
    for i in range(n):
        sim = R6.Sim("carrier", "syncthing", seed=100 + i)
        a, b, c = sim.reps["laptop"], sim.reps["phone"], sim.reps["desktop"]
        p = sim.create(a) + ".md"
        sim.settle()
        old = a.files[p]
        sim.delete(a, p)
        sim.settle()
        b.write(p, old)                               # the person restores the exact old bytes, on purpose
        b.tick()
        if p not in b.files:
            blocked += 1
        # 0.6 has no replicated event that makes these bytes legitimate; the nearest thing is the
        # device-local 'revived' mark. Grant it on b and let the carrier deliver.
        sim2 = R6.Sim("carrier", "syncthing", seed=100 + i)
        a, b, c = sim2.reps["laptop"], sim2.reps["phone"], sim2.reps["desktop"]
        p = sim2.create(a) + ".md"
        sim2.settle()
        old = a.files[p]
        sim2.delete(a, p)
        sim2.settle()
        b.dev.revived.add(R6.parse(old)[0])
        b.write(p, old)
        sim2.settle()
        if not any(p in r.files for r in (a, b, c)):
            blocked_peers += 1
    return {"trials": n, "blocked_on_restorer": blocked, "gone_everywhere_with_local_mark": blocked_peers}


# ---------------------------------------------------------------- 1d typo fix moves to a conflict copy
def repro_d(n=200):
    moved = 0
    for i in range(n):
        x, y = C6.Replica("x"), C6.Replica("y")
        x.save("n", {"body": f"p{i}"})
        y.pull(x)
        x.save("n", {"body": f"a{i}"})
        y.save("n", {"body": f"b{i}"})
        x.pull(y)
        main = x.files()["n"]["body"]
        x.save("n", {"body": main + " typo fixed"})
        if x.files()["n"]["body"] != main + " typo fixed":
            moved += 1
    return {"trials": n, "moved_to_conflict_copy": moved}


# ---------------------------------------------------------------- 1e phone replays only its own unacknowledged segments
class R6RulePhone(P6.Device):
    """Core r6 §9 as written: 'the loaded image with this device's unacknowledged segments replayed on top'."""

    def bootstrap_r6(self):
        self._go("bootstrapping")
        self._load_image()
        acked = 0
        for d in self.fs.devices():
            if d == self.name:
                continue
            try:
                import json
                acked = max(acked, json.loads(self.fs.read(f"sync/{d}/ack.json"))["vv"].get(self.name, 0))
            except (TypeError, ValueError, KeyError):
                pass
        for s, e, n in self._segs(self.name):
            if e > acked and s == self.vv.get(self.name, 0) + 1:
                r = P6.parse(self.fs.read(f"sync/{self.name}/{n}"))
                if r:
                    for c in r[0]:
                        self._apply(c)
                    self.vv[self.name] = e
        self._go("ready")
        return self


def phone_scenario(fs, rng, steps=12):
    """Phone checkpoints an image, then saves and receives more; a peer acknowledges; the phone restarts
    from the older image. Returns (expected state, phone device factory)."""
    lap = P6.Device(fs, "laptop").bootstrap()
    ph = P6.Device(fs, "phone").bootstrap()
    expect = {}
    for k in range(steps):
        who = rng.choice([lap, ph])
        rid = f"r{rng.randrange(6)}"
        val = f"{who.name}-{k}"
        who.save(rid, val)
        if rng.random() < 0.5:
            ph.sync()
        if rng.random() < 0.5:
            lap.sync()
        if k == steps // 3:
            ph.sync()
            ph.checkpoint()                         # the older local image
    lap.sync()
    ph.sync()                                       # everything delivered to the phone's folder
    lap.sync()                                      # the laptop acknowledges the phone's segments
    for r in (lap, ph):
        for rid, (st, v) in r.state.items():
            if rid not in expect or st > expect[rid][0]:
                expect[rid] = (st, v)
    return {k: v for k, (s, v) in expect.items()}


def repro_e(n=200):
    missed_runs = missed_edits = 0
    model_missed = 0
    for i in range(n):
        rng = random.Random(i)
        fs = P6.FS(seed=i)
        expect = phone_scenario(fs, rng)
        fresh = R6RulePhone(fs, "phone").bootstrap_r6()
        got = {k: v for k, (s, v) in fresh.state.items()}
        miss = sum(1 for k, v in expect.items() if got.get(k) != v)
        if miss:
            missed_runs += 1
            missed_edits += miss
        ref = P6.Device(fs, "phone").bootstrap(scope="all", readonly=True)
        if {k: v for k, (s, v) in ref.state.items()} != expect:
            model_missed += 1
    return {"runs": n, "runs_missing_edits": missed_runs, "edits_missing": missed_edits,
            "review2_model_full_replay_missing": model_missed}


if __name__ == "__main__":
    for f in (repro_a, repro_b, repro_c, repro_d, repro_e):
        print(f.__name__, f())
