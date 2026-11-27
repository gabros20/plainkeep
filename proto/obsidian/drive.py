"""Helpers to drive the pk-oracle plugin by dropping job files into the vault, and to snapshot the vault around a job.

    python3 drive.py job <name> <file.js>        run a JS job, print its JSON result
    python3 drive.py eval '<js body>'            run an ad-hoc job
Library use: from drive import run_job, snap, diff_trees
"""
import difflib
import json
import shutil
import sys
import time
from pathlib import Path

SP = Path("/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad")
VAULT = SP / "obsidian-oracle-vault"
ORA = VAULT / ".pk" / "oracle"
HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"


def run_job(name, code, timeout=60):
    out = ORA / "out" / f"{name}.json"
    out.unlink(missing_ok=True)
    (HERE / "jobs" / f"{name}.js").write_text(code)         # mirror of every job, kept with the results
    tmp = ORA / "jobs" / f"{name}.tmp"
    tmp.write_text(code)
    tmp.rename(ORA / "jobs" / f"{name}.js")
    t0 = time.time()
    while time.time() - t0 < timeout:
        if out.exists():
            time.sleep(0.2)
            try:
                return json.loads(out.read_text())
            except json.JSONDecodeError:
                continue
        time.sleep(0.3)
    raise TimeoutError(f"job {name} produced no output in {timeout}s")


def snap(dest):
    """Copy the vault (minus .obsidian and .pk/oracle) to dest."""
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(VAULT, dest, ignore=lambda d, names: [n for n in names if n == ".obsidian" or (n == "oracle" and Path(d).name == ".pk")])


def tree(root):
    return {p.relative_to(root).as_posix(): p for p in sorted(Path(root).rglob("*")) if p.is_file()}


def diff_trees(a, b):
    """Unified diffs of every file that differs between two snapshot dirs (text), or a size note (binary)."""
    ta, tb = tree(a), tree(b)
    out = []
    for rel in sorted(set(ta) | set(tb)):
        if rel not in tb:
            out.append(f"### DELETED {rel}\n")
        elif rel not in ta:
            out.append(f"### CREATED {rel}\n")
        elif ta[rel].read_bytes() != tb[rel].read_bytes():
            try:
                x, y = ta[rel].read_text(encoding="utf-8"), tb[rel].read_text(encoding="utf-8")
                out.append(f"### CHANGED {rel}\n" + "".join(difflib.unified_diff(x.splitlines(True), y.splitlines(True), "before/" + rel, "after/" + rel)) + "\n")
            except UnicodeDecodeError:
                out.append(f"### CHANGED (binary) {rel}\n")
    return "".join(out) or "(no differences)\n"


def case(name, code, timeout=60):
    """Snapshot before, run the job, snapshot after, write results/<name>/{before,after,job.js,result.json,diff.txt}."""
    d = RESULTS / name
    d.mkdir(parents=True, exist_ok=True)
    snap(d / "before")
    res = run_job(name, code, timeout)
    time.sleep(2.5)                      # let Obsidian's own debounced writes land
    snap(d / "after")
    (d / "result.json").write_text(json.dumps(res, indent=1))
    (d / "diff.txt").write_text(diff_trees(d / "before", d / "after"))
    return res


if __name__ == "__main__":
    if sys.argv[1] == "eval":
        print(json.dumps(run_job("adhoc", sys.argv[2]), indent=1))
    elif sys.argv[1] == "job":
        print(json.dumps(run_job(sys.argv[2], Path(sys.argv[3]).read_text()), indent=1))


def reset():
    """Rebuild the fixture vault in place (keeps .obsidian) and wait for Obsidian to re-index."""
    sys.path.insert(0, str(HERE))
    import make_vault
    make_vault.build(VAULT)
    time.sleep(4)
