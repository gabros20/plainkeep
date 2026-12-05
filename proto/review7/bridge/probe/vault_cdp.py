"""Select the isolated Obsidian page for one fixture, then reuse cdp.py's input helpers."""
import json
import time
import urllib.request

from websockets.sync.client import connect

from cdp import Obs


class ObsForVault(Obs):
    def __init__(self, port: int, vault_path: str, timeout: float = 45):
        expected = vault_path.rstrip("/")
        started = time.monotonic()
        last_error = None
        while time.monotonic() - started < timeout:
            try:
                targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=2).read())
            except OSError as error:
                last_error = str(error)
                time.sleep(0.25)
                continue
            for target in targets:
                if target.get("type") != "page" or not target.get("url", "").startswith("app://obsidian.md"):
                    continue
                ws = None
                try:
                    ws = connect(target["webSocketDebuggerUrl"], max_size=None, open_timeout=5)
                    ws.send(json.dumps({
                        "id": 1,
                        "method": "Runtime.evaluate",
                        "params": {
                            "expression": "(() => { const a=window.app; if(!a||!a.workspace||!a.vault) return null; "
                                          "const p=String(a.vault.adapter.basePath||'').replace(/\\/+$/,''); "
                                          "return {layoutReady:!!a.workspace.layoutReady,basePath:p}; })()",
                            "returnByValue": True,
                        },
                    }))
                    data = None
                    deadline = time.monotonic() + 2
                    while time.monotonic() < deadline:
                        message = json.loads(ws.recv(timeout=max(0.5, deadline - time.monotonic())))
                        if message.get("id") == 1:
                            data = message.get("result", {}).get("result", {}).get("value")
                            break
                    if data and data.get("layoutReady") and data.get("basePath", "").rstrip("/") == expected:
                        self.target = target
                        self.ws = ws
                        self.n = 1
                        self.call("Runtime.enable")
                        self.call("Emulation.setFocusEmulationEnabled", {"enabled": True})
                        return
                except Exception as error:
                    last_error = str(error)
                if ws:
                    ws.close()
            time.sleep(0.25)
        raise TimeoutError(f"no ready Obsidian page for fixture {expected}; last error={last_error}")
