"""Minimal Chrome DevTools Protocol client for the ISOLATED Obsidian instance (launched with
--remote-debugging-port). Every input event goes to that instance's renderer only: no OS-level
keystrokes, so the user's own Obsidian window can never receive them.

    from cdp import Obs
    o = Obs(port)            # attaches to the app://obsidian.md page target
    o.js("return app.vault.getName()")      # body of an async function; returns by value
    o.type("hello\\n")                       # real key events (keyDown/char/keyUp) into the focused element
"""
import json
import time
import urllib.request

from websockets.sync.client import connect

KEYS = {"\n": ("Enter", "Enter", 13, "\r"), "\t": ("Tab", "Tab", 9, "\t"), "Escape": ("Escape", "Escape", 27, ""),
        "Backspace": ("Backspace", "Backspace", 8, ""), "ArrowDown": ("ArrowDown", "ArrowDown", 40, ""),
        "End": ("End", "End", 35, ""), "Home": ("Home", "Home", 36, "")}


class Obs:
    def __init__(self, port, timeout=30):
        t0 = time.time()
        while True:
            try:
                ts = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=2).read())
                page = [t for t in ts if t.get("type") == "page" and t.get("url", "").startswith("app://obsidian.md")]
                if page:
                    break
            except OSError:
                pass
            if time.time() - t0 > timeout:
                raise TimeoutError("no Obsidian page target on port %d" % port)
            time.sleep(0.5)
        self.target = page[0]
        self.ws = connect(page[0]["webSocketDebuggerUrl"], max_size=None, open_timeout=10)
        self.n = 0
        self.call("Runtime.enable")
        self.call("Emulation.setFocusEmulationEnabled", {"enabled": True})   # page believes it has focus

    def call(self, method, params=None, timeout=120):
        self.n += 1
        mid = self.n
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        t0 = time.time()
        while True:
            msg = json.loads(self.ws.recv(timeout=max(1, timeout - (time.time() - t0))))
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def js(self, body, timeout=120):
        expr = "(async () => { const obsidian = window.pkObsidian; %s\n})()" % body
        r = self.call("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True,
                                           "timeout": int(timeout * 1000)}, timeout=timeout + 5)
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            raise RuntimeError("JS: " + str(d.get("exception", {}).get("description") or d.get("text")))
        return r.get("result", {}).get("value")

    def key(self, name, modifiers=0):
        if name in KEYS:
            key, code, vk, text = KEYS[name]
        elif len(name) == 1 and name.isascii() and name.isalpha():
            key, code, vk, text = name, "Key" + name.upper(), ord(name.upper()), name
        elif len(name) == 1 and name.isdigit():
            key, code, vk, text = name, "Digit" + name, ord(name), name
        else:   # punctuation and non-ASCII: no virtual key code (46 would be Delete, 45 Insert)
            key, code, vk, text = name, "", 0, name
        down = {"type": "keyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk, "modifiers": modifiers}
        if text and not modifiers:
            down.update(text=text, unmodifiedText=text)
        self.call("Input.dispatchKeyEvent", down)
        self.call("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "windowsVirtualKeyCode": vk, "modifiers": modifiers})

    def type(self, s):
        for ch in s:
            self.key(ch)

    def insert(self, s):
        self.call("Input.insertText", {"text": s})

    def close(self):
        self.ws.close()
