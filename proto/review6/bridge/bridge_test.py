"""PKF 0.11 bridge prototype in real Obsidian 1.15.1 (isolated, CDP 9555, real key and mouse events).
W: the safe write route (R49) against unsaved typing: N overlapping and N non-overlapping edits through the bridge,
   plus a control of the raw Vault.process route (no save first).
N: with no hooks, clicking a missing link is pure Obsidian: the file keeps Obsidian's name, nothing renames it.
R: New record from ordinary Obsidian templates (R40, R43, R44).
C: Check vault diagnostics."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "real" / "obsidian-mac"))
from cdp import Obs

V = Path(sys.argv[1]); N = int(sys.argv[2]) if len(sys.argv) > 2 else 20
OUT = Path(__file__).resolve().parent / "results"
o = Obs(9555, timeout=40)
time.sleep(2)
res = {"app": o.js("return require('electron').ipcRenderer.sendSync('version')"),
       "plugin": o.js("return app.plugins.plugins['pk-linkfirst']?.manifest.version")}
BASE = "# Home\n\nPara A line.\n\nPara B line.\n\nPlan: [[Kitchen plan]]\n"

def reset():
    o.js(f"""const f = app.vault.getFileByPath('Home.md'); await app.vault.modify(f, {json.dumps(BASE)});
      const leaf = app.workspace.getLeaf(false); await leaf.openFile(f, {{state: {{mode: 'source'}}}});
      await new Promise(r => setTimeout(r, 900)); return 1""")

def type_at(line, ch, text):
    o.js(f"const ed = app.workspace.activeEditor.editor; ed.focus(); ed.setCursor({line}, {ch}); return 1")
    o.type(text)

def state():
    time.sleep(2.6)   # Obsidian autosaves about 2 s after the last keystroke
    return {"editor": o.js("return app.workspace.activeEditor.editor.getValue()"), "disk": (V / "Home.md").read_text()}

rows = {"bridge_overlap": [], "bridge_apart": [], "raw_overlap": []}
for i in range(N):
    # overlapping: type inside "Para A line." then ask the bridge to replace exactly that text
    reset(); mark = f"x{i}"
    type_at(2, 6, " " + mark)            # "Para A x3 line."
    r = o.js("return await window.pkBridge.applyEdit({path: 'Home.md', find: 'Para A line.', replace: 'Para A edited.'})")
    s = state()
    rows["bridge_overlap"].append({"result": r, "typed_kept": f"Para A {mark} line." in s["editor"] and f"Para A {mark} line." in s["disk"],
                                   "not_applied": "edited" not in s["disk"], "disk_eq_editor": s["disk"] == s["editor"]})
    # apart: type in Para B, edit Para A
    reset(); mark = f"y{i}"
    type_at(4, 12, " " + mark)           # "Para B line. y3"
    r = o.js("return await window.pkBridge.applyEdit({path: 'Home.md', find: 'Para A line.', replace: 'Para A edited.'})")
    s = state()
    rows["bridge_apart"].append({"result": r, "typed_kept": f"Para B line. {mark}" in s["editor"] and f"Para B line. {mark}" in s["disk"],
                                 "applied": "Para A edited." in s["disk"] and "Para A edited." in s["editor"], "disk_eq_editor": s["disk"] == s["editor"]})
for i in range(min(5, N)):
    # control: the raw route, Vault.process without saving the open view first
    reset(); mark = f"z{i}"
    type_at(2, 6, " " + mark)
    o.js("await app.vault.process(app.vault.getFileByPath('Home.md'), t => t.replace('Para A line.', 'Para A edited.')); return 1")
    s = state()
    rows["raw_overlap"].append({"typed_kept": f"Para A {mark}" in s["disk"] or f"{mark} line." in s["disk"].split("Para B")[0],
                                "typed_moved_elsewhere": mark in s["disk"] and f"Para A {mark}" not in s["disk"], "editor_line": [l for l in s["editor"].splitlines() if l.startswith("Para A")],
                                "disk_line": [l for l in s["disk"].splitlines() if l.startswith("Para A")]})

def count(rs, *keys):
    return sum(all(r.get(k) for k in keys) for r in rs)
res["W"] = {
    "bridge_overlap_refused_and_typing_kept": f"{count([dict(r, ok=not r['result']['ok']) for r in rows['bridge_overlap']], 'ok', 'typed_kept', 'not_applied', 'disk_eq_editor')}/{N}",
    "bridge_apart_applied_and_typing_kept": f"{count([dict(r, ok=r['result']['ok']) for r in rows['bridge_apart']], 'ok', 'typed_kept', 'applied', 'disk_eq_editor')}/{N}",
    "raw_overlap_typing_kept_in_place": f"{sum(r['typed_kept'] for r in rows['raw_overlap'])}/{len(rows['raw_overlap'])}",
    "raw_overlap_typing_moved_elsewhere": f"{sum(r['typed_moved_elsewhere'] for r in rows['raw_overlap'])}/{len(rows['raw_overlap'])}",
    "raw_examples": rows["raw_overlap"][:3], "refusal_reasons": sorted({r['result']['reason'] for r in rows['bridge_overlap']})}

# N: native link click, no hooks
reset()
o.js("await app.workspace.activeEditor.editor.setCursor(0, 0); return 1")
b = o.js("""const el = [...document.querySelectorAll('.workspace-leaf.mod-active .cm-hmd-internal-link')].find(e => e.textContent.trim() === 'Kitchen plan');
  const r = el.getClientRects()[0]; return {x: r.left + r.width / 2, y: r.top + r.height / 2}""")
for t in ("mouseMoved", "mousePressed", "mouseReleased"):
    o.call("Input.dispatchMouseEvent", {"type": t, "x": b["x"], "y": b["y"], "button": "left", "clickCount": 1})
time.sleep(1.5)
o.type("Measure the walls")
time.sleep(5)
res["N"] = {"active": o.js("return app.workspace.getActiveFile()?.path"), "exists": (V / "Kitchen plan.md").exists(),
            "content": (V / "Kitchen plan.md").read_text() if (V / "Kitchen plan.md").exists() else None,
            "home_link_unchanged": "[[Kitchen plan]]" in (V / "Home.md").read_text(),
            "md_files": sorted(str(p.relative_to(V)) for p in V.rglob("*.md") if ".obsidian" not in p.parts)}

# R: New record
res["R"] = o.js("""const b = window.pkBridge; const cs = b.contracts(); const by = n => cs.find(c => c.name === n);
  const m = await b.createRecord(by('meeting'), 'Weekly sync'); const m2 = await b.createRecord(by('meeting'), 'Weekly sync');
  const t = await b.createRecord(by('task'), 'Re: budget / Q4?');
  return {contracts: cs.map(c => c.name), meeting: m.path, meeting2: m2.path, task: t.path,
          meeting_text: await app.vault.read(m), task_text: await app.vault.read(t)}""")

# C: Check vault
res["C"] = o.js("return await window.pkBridge.checkVault(false)")
(OUT / "bridge_test.json").write_text(json.dumps({"summary": res, "rows": rows}, indent=1, ensure_ascii=False))
print(json.dumps(res, indent=1, ensure_ascii=False))
