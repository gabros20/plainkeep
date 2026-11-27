"""2. Dot-folders and exclusion. Is `.plainkeep/` uploaded? Do `.nosync`, the File Provider ignore xattr,
or NSURLUbiquitousItemIsExcludedFromSyncKey keep a folder off the server?

Evidence per item: NSURL upload keys polled for 60 s; an eviction attempt (only an item the server
holds can be evicted); the folder's own xattrs. Then the late case: exclude a folder that is ALREADY
uploaded, and see whether the server copy goes away (on another device that is a deletion).
"""
import json
import os
import subprocess
import time

import common as c
import Foundation as F

D = c.TEST / "t2"
os.makedirs(D, exist_ok=True)


def setx(p, name, val="1"):
    r = subprocess.run(["xattr", "-w", name, val, str(c.guard(p))], capture_output=True, text=True)
    return r.returncode, r.stderr.strip()


def set_excluded_key(p, v=True):
    url = F.NSURL.fileURLWithPath_(str(c.guard(p)))
    ok, err = url.setResourceValue_forKey_error_(v, "NSURLUbiquitousItemIsExcludedFromSyncKey", None)
    return bool(ok), str(err.localizedDescription()) if err else None


def mk(folder, how):
    os.makedirs(folder, exist_ok=True)
    pre = None
    if how == "xattr-fp-ignore":
        pre = setx(folder, "com.apple.fileprovider.ignore#P")
    elif how == "nsurl-excluded":
        pre = set_excluded_key(folder)
    c.write(folder / "f.txt", f"payload for {folder.name}\n".encode())
    return pre


cases = {
    ".plainkeep": "none",
    ".plainkeep.nosync": "none",
    "pk-xattr-ignore": "xattr-fp-ignore",
    "pk-nsurl-excluded": "nsurl-excluded",
    "plain-control": "none",
}
pre = {name: mk(D / name, how) for name, how in cases.items()}
# a single excluded FILE too
c.write(D / "solo.nosync", b"solo\n")

t0 = time.monotonic()
obs = {}
while time.monotonic() - t0 < 60:
    for name in list(cases) + ["solo.nosync"]:
        p = D / name / "f.txt" if name != "solo.nosync" else D / name
        u = c.ubiq(p)
        obs.setdefault(name, {"first_uploaded_s": None})
        if u["uploaded"] and obs[name]["first_uploaded_s"] is None:
            obs[name]["first_uploaded_s"] = round(time.monotonic() - t0, 1)
        obs[name]["last"] = u
        obs[name]["folder"] = c.ubiq(D / name)
    time.sleep(2)

for name in list(cases) + ["solo.nosync"]:
    p = D / name / "f.txt" if name != "solo.nosync" else D / name
    obs[name]["evict"] = c.evict(p)
    time.sleep(1)
    obs[name]["dataless_after_evict"] = c.st(p)["dataless"]
    obs[name]["xattrs_folder"] = subprocess.run(["xattr", str(D / name)], capture_output=True, text=True).stdout.split()
    obs[name]["setup"] = {"how": cases.get(name, "suffix"), "pre": pre.get(name)}

# Late exclusion: an uploaded control folder is excluded afterwards
late = {}
for how in ("xattr-fp-ignore", "nsurl-excluded", "rename-to-nosync"):
    f = D / f"late-{how}"
    os.makedirs(f, exist_ok=True)
    c.write(f / "f.txt", b"late\n")
    late[how] = {"uploaded_s": c.wait_uploaded(f / "f.txt", 90)[0]}
    if how == "xattr-fp-ignore":
        late[how]["set"] = setx(f, "com.apple.fileprovider.ignore#P")
        tgt = f
    elif how == "nsurl-excluded":
        late[how]["set"] = set_excluded_key(f)
        tgt = f
    else:
        tgt = D / f"late-{how}.nosync"
        os.rename(f, tgt)
    time.sleep(20)
    late[how]["after"] = {"folder": c.ubiq(tgt), "file": c.ubiq(tgt / "f.txt"), "evict": c.evict(tgt / "f.txt"),
                          "file_exists_locally": (tgt / "f.txt").exists()}

R = {"obs": obs, "late": late, "brctl": c.brctl_status_test()}
print(c.dump("t2_exclusion", R))
for k, v in obs.items():
    print(f"{k:22} uploaded_at={v['first_uploaded_s']} last_uploaded={v['last']['uploaded']} "
          f"excluded={v['last']['excluded']} ubiq={v['last']['ubiq']} evict={v['evict']} pre={v['setup']['pre']}")
for k, v in late.items():
    print("late", k, json.dumps(v, default=str))
