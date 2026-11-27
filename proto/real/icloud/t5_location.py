"""5. The PKF 3.2 detector (proto/review4/tables/carrier.py) on this Mac's real paths, plus the
evidence that decides the one case it cannot decide by name: is ~/Documents synced by iCloud
'Desktop & Documents'? Only metadata of the folders THEMSELVES is read (no listing)."""
import json, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../review4/tables"))
import carrier
import common as c

HOME = os.path.expanduser("~")
REPO = os.path.join(HOME, "Documents/Personal/Projects/plainkeep")
R = {"detector": {p: carrier.detect(p) for p in (REPO, str(c.TEST))}}

def d(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()

ev = {}
for k in ("FXICloudDriveEnabled", "FXICloudDriveDesktop", "FXICloudDriveDocuments"):
    ev[f"defaults com.apple.finder {k}"] = d(["defaults", "read", "com.apple.finder", k])
for p in (os.path.join(HOME, "Documents"), os.path.join(HOME, "Desktop"), REPO, str(c.TEST)):
    u = c.ubiq(p)
    s = os.stat(p)
    ev[p] = {"NSURLIsUbiquitousItem": u["ubiq"], "excluded": u["excluded"], "realpath": os.path.realpath(p),
             "st_dev": s.st_dev, "st_flags": hex(s.st_flags),
             "xattr_names": d(["xattr", p]).split()}
ev["CloudDocs/Documents exists"] = os.path.exists(os.path.join(HOME, "Library/Mobile Documents/com~apple~CloudDocs/Documents"))
ev["CloudDocs/Desktop exists"] = os.path.exists(os.path.join(HOME, "Library/Mobile Documents/com~apple~CloudDocs/Desktop"))
R["evidence"] = ev
R["git_check_ignore_repo"] = subprocess.run(["git", "-C", REPO, "check-ignore", "-q", ".plainkeep/"]).returncode
print(c.dump("t5_location", R))
print(json.dumps(R, indent=1))
