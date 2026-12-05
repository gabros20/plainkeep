"""Drives the six try-this scenarios against plugin 0.2 in an isolated Obsidian (CDP 9555) with real key and mouse events."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "real" / "obsidian-mac"))
from cdp import Obs

V = Path(sys.argv[1]); OUT = Path(__file__).resolve().parent / "results"
o = Obs(9555, timeout=40)
time.sleep(2)
res = {"app": o.js("return require('electron').ipcRenderer.sendSync('version')"), "plugin": o.js("return app.plugins.plugins['pk-linkfirst']?.manifest.version")}
md = lambda: sorted(str(p.relative_to(V)) for p in V.rglob("*.md") if ".obsidian" not in p.parts)
rd = lambda p: (V / p).read_text() if (V / p).exists() else None

def open_note(path, mode="source"):
    o.js(f"await app.workspace.getLeaf(false).openFile(app.vault.getFileByPath('{path}'), {{state: {{mode: '{mode}'}}}}); await new Promise(r => setTimeout(r, 1200)); return 1")

def click_text(text, sel=".cm-hmd-internal-link"):
    b = o.js(f"""const el = [...document.querySelectorAll('.workspace-leaf.mod-active {sel}')].find(e => e.textContent.trim() === {json.dumps(text)});
      if (!el) return null; const r = el.getClientRects()[0]; return {{x: r.left + r.width / 2, y: r.top + r.height / 2}}""")
    if not b: return False
    for t in ("mouseMoved", "mousePressed", "mouseReleased"):
        o.call("Input.dispatchMouseEvent", {"type": t, "x": b["x"], "y": b["y"], "button": "left", "clickCount": 1})
    return True

def cmd(cid):
    o.js(f"app.commands.executeCommandById('{cid}'); await new Promise(r => setTimeout(r, 800)); return 1")

# 1. link click
open_note("try-this.md")
res["1_clicked"] = click_text("Bathroom plan"); time.sleep(2.5)
res["1"] = {"active": o.js("return app.workspace.getActiveFile()?.path"), "new": rd("notes/bathroom-plan.md"),
            "link": "[[bathroom-plan|Bathroom plan]]" in rd("try-this.md"), "raw": (V / "notes/Bathroom plan.md").exists()}

# 2. Cmd+N, type, stay, then leave
cmd("file-explorer:new-file")
res["2_created"] = o.js("return app.workspace.getActiveFile()?.path")
o.type("# Buy milk\nand eggs")
time.sleep(4.5)
res["2_while_in_it"] = md()
open_note("try-this.md"); time.sleep(4.5)
res["2"] = {"files": md(), "new": rd("notes/buy-milk.md")}

# 3. quick switcher create
cmd("switcher:open"); o.type("Holiday ideas"); o.key("\n", modifiers=8); time.sleep(1.5)
res["3_created"] = o.js("return app.workspace.getActiveFile()?.path")
o.type("Somewhere warm"); time.sleep(1)
open_note("try-this.md"); time.sleep(4.5)
res["3"] = {"files": md(), "new": rd("notes/holiday-ideas.md")}

# 4. a file written from outside Obsidian, while try-this.md (which links to it) is open
(V / "notes/Shopping list.md").write_text("milk\nbread\n")
time.sleep(6)
t = rd("try-this.md")
res["4"] = {"files": md(), "new": rd("notes/shopping-list.md"),
            "wikilink": "[[shopping-list|Shopping list]]" in t, "mdlink": "(notes/shopping-list.md)" in t,
            "editor_has_it": "[[shopping-list|Shopping list]]" in (o.js("return app.workspace.activeEditor?.editor?.getValue()") or "")}

# 5. you rename a note (the file list's Rename uses FileManager.renameFile)
o.js("await app.fileManager.renameFile(app.vault.getFileByPath('notes/kitchen-plan.md'), 'notes/kitchen-renovation.md'); return 1")
time.sleep(4)
t = rd("try-this.md")
res["5"] = {"mdlink_fixed": "(notes/kitchen-renovation.md)" in t, "mdlink_line": [l for l in t.splitlines() if "Markdown link" in l and "plan" in l],
            "home": rd("Home.md")}

# 6. New record command
cmd("pk-linkfirst:new-record"); o.type("Paint colours"); o.key("\n"); time.sleep(2)
res["6"] = {"active": o.js("return app.workspace.getActiveFile()?.path"), "new": rd("notes/paint-colours.md")}

res["log"] = [e["msg"] for e in o.js("return window.pkPrototype.log")]
res["final_files"] = md()
res["try_this"] = rd("try-this.md")
(OUT / "v2_test.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps(res, indent=1, ensure_ascii=False))
