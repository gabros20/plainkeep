"""3. Dataless placeholders: detection, what a scanner sees, what reading costs, and what happens with
materialisation turned OFF for the scanning process (setiopolicy_np).

Runs the scanner side in child processes so each gets a fresh I/O policy:
  python3 -B t3_dataless.py            (parent: set up, evict, run children, report)
  python3 -B t3_dataless.py child <policy> <op> <path>
"""
import ctypes
import errno
import hashlib
import json
import os
import subprocess
import sys
import time

IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES = 3
IOPOL_SCOPE_PROCESS = 0
POL = {"default": 0, "off": 1, "on": 2}
SF_DATALESS = 0x40000000


def child(policy, op, path):
    libc = ctypes.CDLL(None, use_errno=True)
    if policy != "inherit":
        rc = libc.setiopolicy_np(IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES, IOPOL_SCOPE_PROCESS, POL[policy])
        if rc != 0:
            print(json.dumps({"setiopolicy_err": errno.errorcode.get(ctypes.get_errno())}))
            return
    out = {"policy": policy, "op": op}
    t0 = time.monotonic()
    try:
        if op == "stat":
            s = os.stat(path)
            out.update(size=s.st_size, blocks=s.st_blocks, flags=hex(s.st_flags), dataless=bool(s.st_flags & SF_DATALESS),
                       exists=os.path.exists(path), isfile=os.path.isfile(path))
        elif op == "scandir":
            ents = []
            with os.scandir(path) as it:
                for e in it:
                    s = e.stat(follow_symlinks=False)
                    ents.append({"name": e.name, "is_file": e.is_file(), "is_dir": e.is_dir(), "size": s.st_size,
                                 "dataless": bool(s.st_flags & SF_DATALESS)})
            out["entries"] = ents
        elif op == "open":
            fd = os.open(path, os.O_RDONLY)
            os.close(fd)
            out["opened"] = True
        elif op == "read":
            with open(path, "rb") as f:
                data = f.read()
            out.update(nbytes=len(data), sha=hashlib.sha256(data).hexdigest()[:16])
        elif op == "xattr":
            out["xattr"] = subprocess.run(["xattr", path], capture_output=True, text=True).stdout.split()
        elif op == "walk":
            out["walk"] = [(r, sorted(d), sorted(f)) for r, d, f in os.walk(path)]
    except OSError as e:
        out["error"] = errno.errorcode.get(e.errno, e.errno)
        out["strerror"] = e.strerror
    out["ms"] = round((time.monotonic() - t0) * 1000, 1)
    s = os.lstat(path)
    out["dataless_after"] = bool(s.st_flags & SF_DATALESS)
    print(json.dumps(out))


def run_child(policy, op, path):
    r = subprocess.run([sys.executable, "-B", __file__, "child", policy, op, str(path)], capture_output=True, text=True)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"raw": r.stdout + r.stderr}


def main():
    import common as c
    D = c.TEST / "t3"
    os.makedirs(D, exist_ok=True)
    small, big = D / "small.md", D / "big.bin"
    c.write(small, b"# small\n" * 20)
    c.write(big, os.urandom(1 << 20))
    sub = D / "dir"
    os.makedirs(sub, exist_ok=True)
    for i in range(3):
        c.write(sub / f"n{i}.md", f"note {i}\n".encode())
    for p in (small, big, sub / "n0.md", sub / "n1.md", sub / "n2.md"):
        c.wait_uploaded(p, 120)
    c.wait_uploaded(sub, 60)
    R = {}
    sig = lambda p: (lambda s: {"size": s["size"], "mtime_ns": s["mtime_ns"], "ctime_ns": s["ctime_ns"], "ino": s["ino"],
                                "blocks": s["blocks"], "flags": s["flags"], "dataless": s["dataless"]})(c.st(p))
    R["before"] = {"small": sig(small), "big": sig(big)}
    time.sleep(2)

    # --- files
    trials = []
    for rnd in range(3):
        rr = {}
        for name, p in (("small", small), ("big", big)):
            ok = c.evict(p)
            t0 = time.monotonic()
            while not c.st(p)["dataless"] and time.monotonic() - t0 < 20:
                time.sleep(0.1)
            rr[name] = {"evict": ok, "dataless_after_s": round(time.monotonic() - t0, 2), "sig_evicted": sig(p),
                        "ubiq_evicted": c.ubiq(p)["dl_status"]}
            rr[name]["stat_default"] = run_child("default", "stat", p)
            rr[name]["xattr_default"] = run_child("default", "xattr", p)
            rr[name]["open_default"] = run_child("default", "open", p)
            rr[name]["read_off"] = run_child("off", "read", p)
            rr[name]["read_default"] = run_child("default", "read", p)
            rr[name]["sig_materialised"] = sig(p)
        trials.append(rr)
    R["file_trials"] = trials

    # --- a dataless DIRECTORY
    dirres = {}
    dirres["evict_dir"] = c.evict(sub)
    t0 = time.monotonic()
    while not c.st(sub)["dataless"] and time.monotonic() - t0 < 30:
        time.sleep(0.2)
    dirres["dir_dataless_after_s"] = round(time.monotonic() - t0, 2)
    dirres["dir_stat"] = c.st(sub)
    dirres["scandir_off"] = run_child("off", "scandir", sub)
    dirres["walk_off_parent"] = run_child("off", "walk", D)
    dirres["scandir_default"] = run_child("default", "scandir", sub)
    dirres["dir_stat_after"] = c.st(sub)
    R["dir"] = dirres
    print(c.dump("t3_dataless", R))
    print(json.dumps(R, indent=1, default=str))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(*sys.argv[2:5])
    else:
        main()
