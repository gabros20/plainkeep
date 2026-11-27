"""7c. Is the carrier's own index (NSMetadataQuery over iCloud scopes) reachable from an unentitled
process? The predicate restricts results to the test folder, so nothing else is listed."""
import json, time
import common as c
import Foundation as F
R = {}
for scope in ("NSMetadataQueryUbiquitousDocumentsScope", "NSMetadataQueryUbiquitousDataScope",
              "NSMetadataQueryAccessibleUbiquitousExternalDocumentsScope"):
    q = F.NSMetadataQuery.alloc().init()
    q.setSearchScopes_([getattr(F, scope)])
    q.setPredicate_(F.NSPredicate.predicateWithFormat_("%K BEGINSWITH %@", "kMDItemPath", str(c.TEST)))
    started = bool(q.startQuery())
    t0 = time.monotonic()
    while time.monotonic() - t0 < 8:
        F.NSRunLoop.currentRunLoop().runUntilDate_(F.NSDate.dateWithTimeIntervalSinceNow_(0.5))
    q.disableUpdates()
    R[scope] = {"started": started, "results": int(q.resultCount()), "gathering": bool(q.isGathering())}
    q.stopQuery()
# The local Spotlight index with a path-restricted scope, for comparison
q = F.NSMetadataQuery.alloc().init()
q.setSearchScopes_([str(c.TEST)])
q.setPredicate_(F.NSPredicate.predicateWithFormat_("kMDItemFSName LIKE '*'"))
started = bool(q.startQuery()); t0 = time.monotonic()
while time.monotonic() - t0 < 8:
    F.NSRunLoop.currentRunLoop().runUntilDate_(F.NSDate.dateWithTimeIntervalSinceNow_(0.5))
R["local-scope:test-folder"] = {"started": started, "results": int(q.resultCount())}
q.stopQuery()
print(c.dump("t7c_mdquery", R)); print(json.dumps(R, indent=1))
