#!/usr/bin/env python3
"""A plan (rename alpha -> beta, 5 link rewrites, an edit, a removal, a create that links to the
moved record) run in a subprocess killed with SIGKILL at every checkpoint, then recovered twice.

Checks after recovery: the plan is done with no post-validation problems; every link reaches
pk_alpha; each record id is in exactly one vault file; every original file's bytes still exist (in
the vault or in custody); no engine temporaries are left; the second recovery changes nothing.

    python3 -B test_plan_kill.py      (APFS: with exchange, and with exchange disabled)
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import common
from common import say, scratch, drop
import custody

FAIL = []
WORKER = str(common.HERE / "plan_worker.py")


def build(root):
    def w(p, rid, body):
        q = Path(root) / p
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_text(f"---\nid: {rid}\n---\n{body}")
    w("notes/alpha.md", "pk_alpha", "# Alpha\n")
    for i in range(5):
        w(f"notes/n{i}.md", f"pk_n{i}", f"See [[alpha]] and [[n{(i + 1) % 5}]].\n")
    w("notes/x.md", "pk_x", "x body\n")
    w("notes/y.md", "pk_y", "y body\n")


def tree_digest(root):
    h = hashlib.sha256()
    for dp, ds, fs in sorted(os.walk(root)):
        ds.sort()
        for f in sorted(fs):
            if f.startswith("._"):                      # AppleDouble companions on FAT/exFAT
                continue
            p = os.path.join(dp, f)
            h.update(os.path.relpath(p, root).encode())
            h.update(Path(p).read_bytes())
    return h.hexdigest()


def run(root, action, mode, fallback, kill=None, trace=None):
    env = dict(os.environ)
    env.pop("PK_KILL_AT", None)
    if kill:
        env["PK_KILL_AT"] = str(kill)
    if trace:
        env["PK_TRACE"] = trace
    r = subprocess.run([sys.executable, "-B", WORKER, str(root), action, mode, fallback], env=env,
                       capture_output=True, text=True, timeout=60)
    return r.returncode, (json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None), r.stderr


def invariants(root, originals):
    errs = []
    idx = custody.Index(root)
    for rid, paths in idx.by_id.items():
        if len(paths) != 1:
            errs.append(f"{rid} at {paths}")
    if idx.by_id.get("pk_alpha") != ["notes/beta.md"]:
        errs.append(f"pk_alpha at {idx.by_id.get('pk_alpha')}")
    for i in range(5):
        body = (Path(root) / f"notes/n{i}.md").read_text()
        if "[[beta]]" not in body or "[[alpha]]" in body:
            errs.append(f"n{i} links: {body!r}")
    if idx.resolve("beta") != "pk_alpha":
        errs.append("beta does not resolve to pk_alpha")
    c = Path(root) / "notes/c.md"
    if not c.exists() or "[[beta]]" not in c.read_text():
        errs.append("c.md missing or wrong")
    if (Path(root) / "notes/y.md").exists():
        errs.append("y.md not removed")
    if "Edited by the plan" not in (Path(root) / "notes/x.md").read_text():
        errs.append("x.md not edited")
    every = set()
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.startswith("._"):
                continue
            if f.endswith(".pkc.new"):
                errs.append(f"temporary left: {f}")
            if not f.endswith(".json"):
                every.add(hashlib.sha256((Path(dp) / f).read_bytes()).hexdigest())
    for rel, h in originals.items():
        if h not in every:
            errs.append(f"original bytes of {rel} lost")
    return errs


def matrix(base, mode, fallback="excl-write", label=None):
    """Returns (checkpoints, failures). `base` is a directory on the volume under test."""
    label = label or mode
    tpl = Path(base) / "template"
    if tpl.exists():
        drop(tpl)
    build(tpl)
    originals = {str(p.relative_to(tpl)): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in tpl.rglob("*.md") if not p.name.startswith("._")}
    # count checkpoints with an uninterrupted run
    root = Path(base) / "run"
    trace = str(Path(base) / "trace.txt")
    if root.exists():
        drop(root)
    shutil.copytree(tpl, root, ignore=shutil.ignore_patterns('._*'))
    rc, out, err = run(root, "apply", mode, fallback, trace=trace)
    names = [ln.split(" ", 1)[1] for ln in Path(trace).read_text().splitlines()]
    os.unlink(trace)
    base_errs = invariants(root, originals) if rc == 0 else [f"rc={rc} {err[-300:]}"]
    if out and (out["state"] != "done" or out["problems"]):
        base_errs.append(f"uninterrupted plan {out}")
    fails = [("none", base_errs)] if base_errs else []
    kinds = {}
    for k in range(1, len(names) + 1):
        drop(root)
        shutil.copytree(tpl, root, ignore=shutil.ignore_patterns('._*'))
        rc, out, err = run(root, "apply", mode, fallback, kill=k)
        errs = []
        if rc != -9:
            errs.append(f"not killed (rc={rc}) {err[-200:]}")
        rc1, out1, err1 = run(root, "recover", mode, fallback)
        d1 = tree_digest(root)
        rc2, out2, err2 = run(root, "recover", mode, fallback)
        d2 = tree_digest(root)
        if rc1 != 0 or rc2 != 0:
            errs.append(f"recover failed {err1[-300:]} {err2[-300:]}")
        elif out1["state"] == "none":            # killed before the plan was journaled: nothing happened
            for r, h in originals.items():
                q = root / r
                if not q.exists() or hashlib.sha256(q.read_bytes()).hexdigest() != h:
                    errs.append(f"plan never journaled but {r} changed")
        else:
            if out1["state"] != "done" or out1["problems"]:
                errs.append(f"after recovery: {out1}")
            errs += invariants(root, originals)
        if d1 != d2:
            errs.append("second recovery changed the tree")
        kinds[names[k - 1].split("-")[0]] = kinds.get(names[k - 1].split("-")[0], 0) + 1
        if errs:
            fails.append((f"{k}:{names[k - 1]}", errs))
    drop(root)
    drop(tpl)
    say(f"   {label:28s}: {len(names)} checkpoints killed, recovered twice each; failures={len(fails)}")
    for f in fails[:5]:
        say(f"      FAIL at {f[0]}: {f[1][:3]}")
    return len(names), fails


def main():
    t0 = time.time()
    say("== plan kill matrix: SIGKILL at every checkpoint, recovery run twice ==")
    base = scratch("plankill")
    for mode in ("exchange", "noexchange"):
        n, fails = matrix(base, mode, label=f"APFS {mode}")
        if fails:
            FAIL.append(f"{mode}: {len(fails)}")
    drop(base)
    say(f"== test_plan_kill: {'PASS' if not FAIL else 'FAIL ' + str(FAIL)}  ({time.time() - t0:.0f} s) ==")
    (common.HERE / "raw_plan_kill.txt").write_text("\n".join(common.OUT) + "\n")


if __name__ == "__main__":
    main()
