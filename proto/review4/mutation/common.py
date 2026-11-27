"""Shared helpers. Scratch space is /tmp/pk-review4-mutation-* only."""
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
V07 = HERE / "v07"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(V07 / "v06"))

OUT = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    OUT.append(s)


def dump(name):
    (HERE / f"raw_{name}.txt").write_text("\n".join(OUT) + "\n")


def scratch(name, base=None):
    p = Path(base or "/tmp") / (f"pk-review4-mutation-{name}" if base is None else name)
    if p.exists():
        drop(p)
    p.mkdir(parents=True)
    return Path(os.path.realpath(p))


def drop(p):
    """rmtree of OUR OWN scratch folders only (asserted), tolerating AppleDouble companions."""
    s = str(os.path.realpath(p))
    assert "/pk-review4-mutation-" in s, s
    for _ in range(5):
        shutil.rmtree(p, ignore_errors=True)
        if not os.path.exists(p):
            return


def v07():
    """The 0.7 prototype, imported unchanged from v07/ under distinct module names."""
    import importlib.util
    sys.path.insert(0, str(V07))
    mods = {}
    for name in ("custody", "kernel_r2"):
        spec = importlib.util.spec_from_file_location(f"v07_{name}" if name != "custody" else "custody",
                                                      V07 / f"{name}.py")
        m = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = m
        spec.loader.exec_module(m)
        mods[name] = m
    sys.path.remove(str(V07))
    return mods["custody"], mods["kernel_r2"]


def w(root, rel, rid, body):
    q = Path(root) / rel
    q.parent.mkdir(parents=True, exist_ok=True)
    q.write_text(f"---\nid: {rid}\n---\n{body}")


def build_links(root):
    """alpha + five notes linking to it, plus x and y (the review3 kill-matrix vault)."""
    w(root, "notes/alpha.md", "pk_alpha", "# Alpha\n")
    for i in range(5):
        w(root, f"notes/n{i}.md", f"pk_n{i}", f"See [[alpha]] and [[n{(i + 1) % 5}]].\n")
    w(root, "notes/x.md", "pk_x", "x body\n")
    w(root, "notes/y.md", "pk_y", "y body\n")


def tree_digest(root, extra_db=True):
    h = hashlib.sha256()
    for dp, ds, fs in sorted(os.walk(root)):
        ds.sort()
        for f in sorted(fs):
            if f.startswith("._") or f.endswith((".sqlite", ".sqlite-wal", ".sqlite-shm", ".lock")):
                continue
            if "custody-reports" in dp:
                continue
            p = os.path.join(dp, f)
            h.update(os.path.relpath(p, root).encode())
            h.update(Path(p).read_bytes())
    if extra_db:
        for db, qs in ((".plainkeep/vault.sqlite", ["SELECT * FROM records ORDER BY id",
                                                    "SELECT plan, step, run, store, kind, target, base, result "
                                                    "FROM pk_receipts ORDER BY plan, step",
                                                    "SELECT plan, step, op, published FROM pk_outbox ORDER BY plan, step",
                                                    "SELECT * FROM pk_inbox_results ORDER BY seq"]),
                       (".plainkeep/engine/plans.sqlite", ["SELECT id, state, steps, details FROM plans ORDER BY id"])):
            p = Path(root) / db
            if p.exists():
                c = sqlite3.connect(str(p))
                for q in qs:
                    try:
                        h.update(json.dumps(c.execute(q).fetchall()).encode())
                    except sqlite3.OperationalError:
                        pass
                c.close()
    return h.hexdigest()


def all_bytes(root):
    out = set()
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.startswith("._"):
                continue
            try:
                out.add(hashlib.sha256((Path(dp) / f).read_bytes()).hexdigest())
            except OSError:
                pass
    return out


def find_marker(root, marker):
    m = marker.encode()
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.endswith((".json", ".sqlite", ".sqlite-wal", ".sqlite-shm")):
                continue
            try:
                if m in (Path(dp) / f).read_bytes():
                    return os.path.relpath(os.path.join(dp, f), root)
            except OSError:
                pass
    return None


# ---------------------------------------------------------------- disk images
IMAGES = {"APFS": "APFS", "HFS+": "HFS+", "FAT32": "MS-DOS FAT32", "exFAT": "ExFAT"}


def attach(base, label, size="64m"):
    dmg = Path(base) / f"{label}.dmg"
    mnt = Path(base) / f"mnt-{label}"
    mnt.mkdir()
    subprocess.run(["hdiutil", "create", "-size", size, "-fs", IMAGES[label], "-volname", "PKT", "-o", str(dmg)],
                   check=True, capture_output=True, timeout=120)
    subprocess.run(["hdiutil", "attach", "-nobrowse", "-mountpoint", str(mnt), str(dmg)], check=True,
                   capture_output=True, timeout=120)
    return mnt


def detach(mnt):
    r = subprocess.run(["hdiutil", "detach", str(mnt)], capture_output=True, text=True)
    if r.returncode:
        time.sleep(1)
        r = subprocess.run(["hdiutil", "detach", "-force", str(mnt)], capture_output=True, text=True)
    return r.returncode == 0


def run_py(args, env_extra=None, timeout=120):
    env = dict(os.environ)
    env.pop("PK_KILL_AT", None)
    env.pop("PK_TRACE", None)
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, "-B"] + [str(a) for a in args], env=env, capture_output=True, text=True,
                       timeout=timeout)
    out = None
    if r.returncode == 0 and r.stdout.strip():
        try:
            out = json.loads(r.stdout.strip().splitlines()[-1])
        except json.JSONDecodeError:
            out = None
    return r.returncode, out, r.stderr
