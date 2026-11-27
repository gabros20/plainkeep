"""7 (background half). Record every FSEvents event under the test folder for <minutes>, as JSONL, so
that changes applied by iCloud (from another device) can be compared with local tool changes.
usage: python3 -B t7_watch.py <minutes> <out.jsonl>"""
import json, sys, time
import common as c, fsev
w = fsev.Watcher(c.TEST, mark_self=True)
end = time.monotonic() + float(sys.argv[1]) * 60
with open(sys.argv[2], "a") as f:
    while time.monotonic() < end:
        for e in w.take(settle=1.0):
            if "/t6/" in e["path"] and e["path"].endswith(("pic.png", "note.md")) and e["flags"] in (
                    ["ItemModified", "ItemIsFile"], ["ItemInodeMetaMod", "ItemModified", "ItemIsFile"]):
                continue          # drop the t6 writer's own rewrites (noise); everything else is kept
            e["wall"] = time.strftime("%H:%M:%S")
            f.write(json.dumps(e) + "\n"); f.flush()
w.close()
