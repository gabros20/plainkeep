"""6c. Does ONE Mac rewriting Markdown files rapidly produce iCloud conflicts by itself?
3 files x <period> s x <minutes>; records when NSURLUbiquitousItemHasUnresolvedConflictsKey turns true
and how many NSFileVersion conflict versions exist, then resolves them.
usage: python3 -B t6c_selfconflict.py <period_s> <minutes>"""
import json, os, sys, time
import common as c
import Foundation as F
period, minutes = float(sys.argv[1]), float(sys.argv[2])
D = c.TEST / "t6c"; os.makedirs(D, exist_ok=True)
fs = [D / f"s{i}.md" for i in range(3)]
for p in fs: c.write(p, b"# s\n\nv0\n")
for p in fs: c.wait_uploaded(p, 90)
t0, n, first = time.monotonic(), 0, {}
while time.monotonic() - t0 < minutes * 60:
    n += 1
    for p in fs:
        c.write(p, f"# s\n\nv{n}\n".encode())
        if p.name not in first and c.ubiq(p)["conflicts"]:
            first[p.name] = {"after_s": round(time.monotonic() - t0, 1), "write": n}
    time.sleep(period)
time.sleep(60)
res = {}
for p in fs:
    url = F.NSURL.fileURLWithPath_(str(p))
    vs = F.NSFileVersion.unresolvedConflictVersionsOfItemAtURL_(url) or []
    res[p.name] = {"conflicts_key": c.ubiq(p)["conflicts"], "versions": len(vs),
                   "devices": sorted({str(v.localizedNameOfSavingComputer()) for v in vs})}
    for v in vs: v.setResolved_(True)
    F.NSFileVersion.removeOtherVersionsOfItemAtURL_error_(url, None)
R = {"period_s": period, "minutes": minutes, "rounds": n, "first_conflict": first, "end": res,
     "listing": sorted(os.listdir(D))}
print(c.dump(f"t6c_selfconflict_{period}", R)); print(json.dumps(R, indent=1))
