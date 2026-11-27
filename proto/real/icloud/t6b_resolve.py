"""6b. Resolve the conflict on t6/pic.png the way an integrated app must (NSFileVersion), and show what
a plain file scanner sees before and after: the loser is never a file in the folder."""
import json, os, time
import common as c
import Foundation as F
p = c.TEST / "t6" / "pic.png"
url = F.NSURL.fileURLWithPath_(str(p))
before = {"listing": sorted(os.listdir(p.parent)), "conflicts_key": c.ubiq(p)["conflicts"],
          "versions": [str(v.URL().path()) for v in (F.NSFileVersion.unresolvedConflictVersionsOfItemAtURL_(url) or [])]}
for v in F.NSFileVersion.unresolvedConflictVersionsOfItemAtURL_(url) or []:
    v.setResolved_(True)
ok, err = F.NSFileVersion.removeOtherVersionsOfItemAtURL_error_(url, None)
time.sleep(10)
after = {"listing": sorted(os.listdir(p.parent)), "conflicts_key": c.ubiq(p)["conflicts"],
         "versions": len(F.NSFileVersion.unresolvedConflictVersionsOfItemAtURL_(url) or []),
         "remove_other_versions": [bool(ok), str(err) if err else None]}
R = {"before": before, "after": after}
print(c.dump("t6b_resolve", R)); print(json.dumps(R, indent=1))
