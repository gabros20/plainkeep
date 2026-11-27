"""7. Deletion evidence, local half. For each way a file can leave the folder (or look like it did),
record the FSEvents a carrier adapter would see, and the provider job the unified log shows.

  unlink        a tool deletes the file (rm, git, a script)
  move-out      a tool moves the file out of the vault (same volume)
  rename-in     a rename inside the vault (the two halves an adapter must pair)
  evict         iCloud drops the local bytes (Optimise Storage): NOT a delete
  exclude-late  the folder gets the File Provider ignore xattr after upload: a server delete,
                but the local file stays
Names are <= 5 characters so the provider log does not obfuscate them.
"""
import json
import os
import subprocess
import time

import common as c
import fsev

D = c.TEST / "t7" / "local"
os.makedirs(D, exist_ok=True)
OUTSIDE = "/tmp/pk-real-icloud-moved"
os.makedirs(OUTSIDE, exist_ok=True)


def mk(rel, data=b"x\n"):
    p = D / rel
    os.makedirs(p.parent, exist_ok=True)
    c.write(p, data)
    c.wait_uploaded(p, 90)
    return p


files = {"unlink": mk("a1.md"), "move-out": mk("a2.md"), "rename-in": mk("a3.md"), "evict": mk("a4.md"),
         "exclude-late": mk("ex/a5.md")}
time.sleep(3)
w = fsev.Watcher(D, mark_self=True)
w.take(settle=2)
R = {}
start = time.strftime("%Y-%m-%d %H:%M:%S")
for kind, p in files.items():
    ino = os.lstat(p).st_ino
    if kind == "unlink":
        os.unlink(p)
    elif kind == "move-out":
        os.rename(p, os.path.join(OUTSIDE, "a2.md"))
    elif kind == "rename-in":
        os.rename(p, D / "b3.md")
    elif kind == "evict":
        c.evict(p)
    elif kind == "exclude-late":
        subprocess.run(["xattr", "-w", "com.apple.fileprovider.ignore#P", "1", str(p.parent)], check=True)
    ev = w.take(settle=8)
    R[kind] = {"ino": ino, "events": [{k: e[k] for k in ("t", "path", "ino", "flags")} for e in ev],
               "local_exists_after": os.path.exists(p)}
    print(kind, json.dumps(R[kind]["events"], default=str)[:900], flush=True)
w.close()
time.sleep(10)
R["log_start"] = start
log = subprocess.run(
    ["/usr/bin/log", "show", "--start", start, "--style", "compact", "--predicate",
     'subsystem BEGINSWITH "com.apple.FileProvider"'], capture_output=True, text=True, timeout=240).stdout
jobs = []
for ln in log.splitlines():
    if "done executing" not in ln:
        continue
    if not any(f'n:"{n}' in ln for n in ("a1.md", "a2.md", "a3.md", "b3.md", "a4.md", "a5.md", "ex/", 'ex"')) and \
            "delete-item" not in ln:
        continue
    import re
    m = re.search(r"^\S+ (\S+).*?done executing <(\S+) \S+\s+([a-z-]+)\(([^ )]+)", ln)
    why = re.search(r"why:([A-Za-z|]+)", ln)
    nm = re.search(r'n:"([^"]*)"', ln)
    if m:
        jobs.append({"time": m.group(1), "job": m.group(2), "op": m.group(3), "item": m.group(4),
                     "name": nm.group(1) if nm else None, "why": why.group(1) if why else None})
R["provider_jobs"] = jobs
print(c.dump("t7_deletes", R))
for j in jobs:
    print(j)
