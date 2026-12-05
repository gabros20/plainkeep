"""Real-click test of the pk-linkfirst prototype in an isolated Obsidian (CDP port 9555).
Opens Home.md, clicks the unresolved [[Kitchen plan]] link with real mouse events (Live Preview, then Reading
view on a second link), and records the files on disk, the open tab and the plugin log."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "real" / "obsidian-mac"))
from cdp import Obs

VAULT = Path(sys.argv[1])
OUT = Path(__file__).resolve().parent / "results"
o = Obs(9555, timeout=40)
ver = o.js("return require('electron').ipcRenderer.sendSync('version')")

def shot(name):
    import base64
    r = o.call("Page.captureScreenshot", {"format": "png"})
    (OUT / f"{name}.png").write_bytes(base64.b64decode(r["data"]))

def click_link(text, mode):
    o.js(f"""const f = app.vault.getFileByPath('Home.md');
      const leaf = app.workspace.getLeaf(false); await leaf.openFile(f, {{state: {{mode: '{mode}'}}}});
      await new Promise(r => setTimeout(r, 1500)); return 1""")
    sel = ".cm-hmd-internal-link" if mode == "source" else "a.internal-link"
    box = o.js(f"""const els = [...document.querySelectorAll('.workspace-leaf.mod-active {sel}')].filter(e => e.textContent.trim() === {json.dumps(text)});
      if (!els.length) return null; const r = els[0].getClientRects()[0];
      return {{x: r.left + r.width / 2, y: r.top + r.height / 2, unresolved: !!els[0].closest('.is-unresolved') || els[0].classList.contains('is-unresolved')}}""")
    if not box:
        return {"error": "link element not found", "mode": mode}
    shot(f"before-{mode}")
    for t in ("mouseMoved", "mousePressed", "mouseReleased"):
        o.call("Input.dispatchMouseEvent", {"type": t, "x": box["x"], "y": box["y"], "button": "left", "clickCount": 1})
    time.sleep(2)
    shot(f"after-{mode}")
    return {"mode": mode, "unresolved_before": box["unresolved"],
            "active": o.js("return app.workspace.getActiveFile()?.path"),
            "files": sorted(o.js("return app.vault.getMarkdownFiles().map(f => f.path)"))}

res = {"app": ver, "hook": o.js("return window.pkLinkFirst?.hook")}
res["live_preview"] = click_link("Kitchen plan", "source")
res["reading_view"] = click_link("Garden ideas", "preview")
time.sleep(1.5)
res["log"] = o.js("return window.pkLinkFirst.log")
res["disk"] = {str(p.relative_to(VAULT)): p.read_text() for p in sorted(VAULT.rglob("*.md")) if ".obsidian" not in p.parts}
res["unresolved_after"] = o.js("return app.metadataCache.unresolvedLinks")
(OUT / "click_test.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps(res, indent=1, ensure_ascii=False))
