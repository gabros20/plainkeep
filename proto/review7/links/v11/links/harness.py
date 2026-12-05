"""Launch an ISOLATED Obsidian (own --user-data-dir under the scratch dir, never the user's profile) on a
throwaway vault, wait for the index, hand back a CDP client. Shared by links/capture.py and props/capture.py.

    with Instance(vault, "1.15.1", 9561) as o:
        o.js("return app.vault.getName()")
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "proto" / "real" / "obsidian-mac"))
from cdp import Obs  # noqa: E402

SCRATCH = Path(os.environ.get("R6_SCRATCH", "/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/"
                                            "a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/r6-links"))
APP = "/Applications/Obsidian.app/Contents/MacOS/Obsidian"
ASAR = {"1.15.1": Path.home() / "Library/Application Support/obsidian/obsidian-1.15.1.asar"}

WAIT_JS = r"""
const mc = app.metadataCache;
const md = app.vault.getMarkdownFiles();
let cached = 0; for (const f of md) if (mc.getFileCache(f)) cached++;
return {layout: app.workspace.layoutReady, md: md.length, cached, resolved: Object.keys(mc.resolvedLinks).length,
        inprog: mc.inProgressTaskCount || 0, all: app.vault.getFiles().length,
        version: require('electron').ipcRenderer.sendSync('version'), api: (() => { try { return require('obsidian').apiVersion; } catch (e) { return 'n/a:' + e.message; } })()};
"""


def trash(p):
    p = Path(p)
    if p.exists():
        subprocess.run(["trash", str(p)], check=True)


class Instance:
    def __init__(self, vault, version, port, tag="r6"):
        self.vault, self.version, self.port, self.tag = Path(vault), version, port, tag
        self.ud = SCRATCH / f"ud-{tag}-{version}"
        self.proc = None

    def __enter__(self):
        trash(self.ud)
        self.ud.mkdir(parents=True)
        (self.ud / "obsidian.json").write_text(json.dumps({"vaults": {"r6a11ce5f00d0000" if self.tag == "r6" else "r6b0b5f00d000000":
                                                                      {"path": str(self.vault), "ts": int(time.time() * 1000), "open": True}},
                                                           "updateDisabled": True}))
        if self.version in ASAR:
            shutil.copy(ASAR[self.version], self.ud / ASAR[self.version].name)
        self.log = open(self.ud / "stdout.log", "w")
        self.proc = subprocess.Popen([APP, f"--user-data-dir={self.ud}", f"--remote-debugging-port={self.port}"],
                                     stdout=self.log, stderr=subprocess.STDOUT, start_new_session=True)
        self.o = Obs(self.port, timeout=90)
        t0, last = time.time(), None
        while True:
            try:
                st = self.o.js(WAIT_JS)
            except Exception:
                st = None
            if st and st["layout"] and st["cached"] == st["md"] and st["inprog"] == 0 and st["resolved"] >= st["md"]:
                if last == st:
                    break
                last = st
            if time.time() - t0 > 120:
                raise TimeoutError(f"index not ready: {st}")
            time.sleep(1)
        self.status = st
        if st["version"] != self.version and not st["api"].startswith(self.version):
            raise RuntimeError(f"wanted {self.version}, got {st}")
        return self.o

    def __exit__(self, *a):
        try:
            self.o.close()
        except Exception:
            pass
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(10)
        subprocess.run(["pkill", "-f", f"remote-debugging-port={self.port}"], check=False)
        time.sleep(1)
