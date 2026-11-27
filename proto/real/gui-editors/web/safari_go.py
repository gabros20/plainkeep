"""Point MY Safari window (pid, window_id) at a URL through accessibility only: set the window's own
address field and confirm it. No keystrokes (cua refuses process-scoped keys while the user's Safari windows
exist, rightly), no AppleScript.   python3 -B safari_go.py <pid> <window_id> <url>"""
import json
import subprocess
import sys

pid, wid, url = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
d = json.loads(subprocess.run(["cua-driver", "get_window_state", json.dumps(
    {"pid": pid, "window_id": wid, "include_screenshot": False, "max_elements": 400})],
    capture_output=True, text=True).stdout)
tok = [e["element_token"] for e in d["elements"] if e["role"] == "AXTextField"
       and "smart search" in (e.get("label") or "")][0]
for tool, args in (("set_value", {"pid": pid, "element_token": tok, "value": url}),
                   ("click", {"pid": pid, "element_token": tok, "action": "confirm"})):
    r = subprocess.run(["cua-driver", tool, json.dumps(args)], capture_output=True, text=True)
    print(tool, r.stdout.replace("\n", "")[:120])
