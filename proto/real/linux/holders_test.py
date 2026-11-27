#!/usr/bin/env python3
"""Part 2: holder evidence on Linux (/proc/*/fd and /proc/*/maps) with the ported custody8.Store.

H1  The reviewer's case, per file system: a writer maps a custody file MAP_SHARED|PROT_WRITE and CLOSES its
    descriptor; an explicit, approved cleanup runs; then the writer writes through the mapping and msyncs.
    Evidence modes: fd-only (the v07 gate) | fd+maps matched by (dev, ino) (r8 as written) | fd+maps by ino.
    Lost = the marker is in no file under the vault afterwards (it went into an unlinked inode).
H2  Census and cost as a normal user: N same-user and M root-owned sleepers, one non-dumpable same-user
    process; scan time for fd-only and fd+maps; how many processes cannot be inspected.
H3  What "complete" cannot see: (a) the engine inside a child PID namespace (as a Flatpak or container
    would run it) while the writer is outside; (b) /proc mounted with hidepid=invisible. Both report
    complete=True and miss the holder.
Runs as root, dropping to user `pkuser` (setpriv) for the user-level parts. Writes out/holders.json."""
import json
import os
import pwd
import statistics
import subprocess
import sys
import time

sys.path.insert(0, "/root/pk/lx")
LX = "/root/pk/lx"
OUT = "/root/pk/out"
SIZES = {"ext4": "64M", "xfs": "300M", "btrfs": "256M"}
MKFS = {"ext4": ["mkfs.ext4", "-q", "-F"], "xfs": ["mkfs.xfs", "-q", "-f"], "btrfs": ["mkfs.btrfs", "-q", "-f"]}


def sh(*a, check=True, **kw):
    return subprocess.run([str(x) for x in a], check=check, capture_output=True, text=True, **kw)


def as_user(argv):
    return ["setpriv", "--reuid=pkuser", "--regid=pkuser", "--init-groups", "--"] + argv


H1_CHILD = r'''
import json, os, subprocess, sys, time
sys.path.insert(0, "/root/pk/lx")
import custody8
root, mode, trials = sys.argv[1], sys.argv[2], int(sys.argv[3])
custody8.MATCH = "devino" if mode == "maps-devino" else "ino"
lost, kept, why = 0, 0, []
for t in range(trials):
    os.makedirs(os.path.join(root, "notes"), exist_ok=True)
    rel = f"notes/m{t}.md"
    data = (f"---\nid: pk_m{t}\n---\n" + "x" * 8000 + "\n").encode() + b" " * 64
    with open(os.path.join(root, rel), "wb") as f:
        f.write(data)
    st = custody8.Store(root, policy=custody8.RetentionPolicy(keep_seconds=0))
    if mode == "fd-only":
        st.holders_fn = lambda targets: custody8.holders(targets, maps=False)
    r = st.remove(rel, custody8.sha_bytes(data), "p1", f"k{t}-{mode}")
    held = st.held("p1", f"k{t}-{mode}")
    marker = f"MARK-{mode}-{t}"
    w = subprocess.Popen([sys.executable, "-B", "/root/pk/lx/mmap_linux.py", held, "0", marker, "300"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert w.stdout.readline().strip() == "READY"
    rep = st.cleanup(mode="explicit", approved=True)
    w.stdin.write("GO\n"); w.stdin.flush()
    wrote = w.stdout.readline().strip()
    w.wait()
    found = False
    for dp, _, fs in os.walk(root):
        for n in fs:
            try:
                if marker.encode() in open(os.path.join(dp, n), "rb").read():
                    found = True
            except OSError:
                pass
    lost += not found
    kept += bool(rep["kept"])
    why.append({"released": len(rep["released"]), "kept": [k["why"] for k in rep["kept"]][:1], "wrote": wrote,
                "scan_ms": rep.get("holder_scan_ms"), "guarantee": rep.get("guarantee")})
print(json.dumps({"mode": mode, "lost": lost, "trials": trials, "kept": kept, "detail": why[:2]}))
'''

CENSUS_CHILD = r'''
import json, os, statistics, sys, time
sys.path.insert(0, "/root/pk/lx")
import custody8
target = sys.argv[1]
st = os.stat(target)
key = custody8.dev_ino(st)
res = {}
for label, kw in (("fd+maps", {}), ("fd-only", {"maps": False})):
    ts, last = [], None
    for _ in range(7):
        last = custody8.holders({key}, **kw)
        ts.append(last["ms"])
    res[label] = {"median_ms": round(statistics.median(ts), 1), "pids": last["pids"], "denied": last["denied"],
                  "complete": last["complete"], "found": [list(v) for v in last["found"].values()]}
print(json.dumps(res))
'''

NS_CHILD = r'''
import json, os, sys
sys.path.insert(0, "/root/pk/lx")
import custody8
key = custody8.dev_ino(os.stat(sys.argv[1]))
h = custody8.holders({key})
print(json.dumps({"pids": h["pids"], "denied": h["denied"], "complete": h["complete"],
                  "found": [list(v) for v in h["found"].values()]}))
'''


def write(p, s):
    with open(p, "w") as f:
        f.write(s)


def main():
    os.makedirs(OUT, exist_ok=True)
    try:
        pwd.getpwnam("pkuser")
    except KeyError:
        sh("useradd", "-m", "pkuser")
    write("/root/pk/h1_child.py", H1_CHILD)
    write("/root/pk/census_child.py", CENSUS_CHILD)
    write("/root/pk/ns_child.py", NS_CHILD)
    for p in ("/root/pk/h1_child.py", "/root/pk/census_child.py", "/root/pk/ns_child.py"):
        os.chmod(p, 0o644)
    os.chmod("/root", 0o755)
    res = {"H1": {}, "H2": {}, "H3": {}}
    # ---------------------------------------------------------------- H1 per fs, as pkuser
    for fs in ("ext4", "xfs", "btrfs", "tmpfs"):
        mnt = f"/mnt/h-{fs}"
        os.makedirs(mnt, exist_ok=True)
        img = f"/root/scratch/h-{fs}.img"
        if fs == "tmpfs":
            sh("mount", "-t", "tmpfs", "-o", "size=64m", "tmpfs", mnt)
        else:
            sh("truncate", "-s", SIZES[fs], img)
            sh(*MKFS[fs], img)
            sh("mount", "-o", "loop", img, mnt)
        try:
            sh("chown", "pkuser:pkuser", mnt)
            res["H1"][fs] = {}
            for mode in ("fd-only", "maps-devino", "maps-ino"):
                root = os.path.join(mnt, mode)
                r = sh(*as_user(["python3", "-B", "/root/pk/h1_child.py", root, mode, "5"]), timeout=300)
                res["H1"][fs][mode] = json.loads(r.stdout.strip().splitlines()[-1])
                print("H1", fs, mode, res["H1"][fs][mode]["lost"], "/5 lost", res["H1"][fs][mode]["detail"][0],
                      flush=True)
        finally:
            sh("umount", mnt, check=False)
            if os.path.exists(img):
                os.unlink(img)
    # ---------------------------------------------------------------- H2 census and cost, as pkuser
    target = "/home/pkuser/target.md"
    sh("bash", "-c", f"head -c 65536 /dev/urandom > {target}; chown pkuser {target}")
    procs = []
    for n_user, n_root in ((0, 0), (300, 300), (600, 600)):
        for p in procs:
            p.kill()
        for p in procs:
            p.wait()
        procs = []
        for _ in range(n_user):
            procs.append(subprocess.Popen(as_user(["sleep", "600"])))
        for _ in range(n_root):
            procs.append(subprocess.Popen(["sleep", "600"]))
        nd = subprocess.Popen(as_user(["python3", "-B", "/root/pk/lx/nodump.py", target, "600"]),
                              stdout=subprocess.PIPE, text=True)
        assert nd.stdout.readline().strip() == "READY"
        procs.append(nd)
        time.sleep(0.5)
        r = sh(*as_user(["python3", "-B", "/root/pk/census_child.py", target]), timeout=300)
        cen = json.loads(r.stdout.strip().splitlines()[-1])
        rr = sh("python3", "-B", "/root/pk/census_child.py", target, timeout=300)
        cen_root = json.loads(rr.stdout.strip().splitlines()[-1])
        res["H2"][f"{n_user}+{n_root}"] = {"user": cen, "root": cen_root, "nondumpable_pid": nd.pid}
        print("H2", n_user, n_root, "user:", cen, "root:", {k: v["denied"] for k, v in cen_root.items()}, flush=True)
    # ---------------------------------------------------------------- H3 invisible holders
    # (a) engine in a child PID namespace; the writer (non-dumpable is irrelevant here) outside
    r = sh("unshare", "--pid", "--fork", "--mount-proc", "python3", "-B", "/root/pk/ns_child.py", target)
    res["H3"]["pid-namespace"] = json.loads(r.stdout.strip().splitlines()[-1])
    r = sh("python3", "-B", "/root/pk/ns_child.py", target)
    res["H3"]["same-namespace-root"] = json.loads(r.stdout.strip().splitlines()[-1])
    # (b) hidepid=invisible: a private /proc in a mount namespace, scan as pkuser
    r = sh("unshare", "--mount", "--fork", "bash", "-c",
           "mount -t proc -o hidepid=invisible proc /proc && "
           "setpriv --reuid=pkuser --regid=pkuser --init-groups -- python3 -B /root/pk/ns_child.py " + target)
    res["H3"]["hidepid"] = json.loads(r.stdout.strip().splitlines()[-1])
    print("H3", res["H3"], flush=True)
    for p in procs:
        p.kill()
    for p in procs:
        p.wait()
    with open(os.path.join(OUT, "holders.json"), "w") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
