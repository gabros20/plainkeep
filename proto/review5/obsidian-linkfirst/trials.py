"""Repeat trials: in Home.md (Live Preview), type unsaved text at the end, then immediately click an unresolved
[[Trial N]] link with real mouse events. Checks: only notes/trial-n.md is created, the link is rewritten, the
typed text survives on disk, no 'Trial N.md' ever exists. Odd trials use Reading view (no typing there)."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "real" / "obsidian-mac"))
from cdp import Obs

VAULT = Path(sys.argv[1]); N = int(sys.argv[2]) if len(sys.argv) > 2 else 10
o = Obs(9555)
links = " ".join(f"[[Trial {i}]]" for i in range(1, N + 1))
(VAULT / "Home.md").write_text(f"# Home\n\n{links}\n\nTyped:\n")
time.sleep(1.5)
rows = []
for i in range(1, N + 1):
    mode = "source" if i % 2 else "preview"
    o.js(f"""const leaf = app.workspace.getLeaf(false); await leaf.openFile(app.vault.getFileByPath('Home.md'), {{state: {{mode: '{mode}'}}}});
      await new Promise(r => setTimeout(r, 1200)); return 1""")
    mark = f"t{i}"
    if mode == "source":
        o.js("const ed = app.workspace.activeEditor.editor; ed.focus(); ed.setCursor(ed.lastLine(), ed.getLine(ed.lastLine()).length); return 1")
        o.type(" " + mark)                         # real key events: unsaved in the editor (autosave is ~2 s)
    sel = ".cm-hmd-internal-link" if mode == "source" else "a.internal-link"
    box = o.js(f"""const el = [...document.querySelectorAll('.workspace-leaf.mod-active {sel}')].find(e => e.textContent.trim() === 'Trial {i}');
      if (!el) return null; const r = el.getClientRects()[0]; return {{x: r.left + r.width / 2, y: r.top + r.height / 2}}""")
    if not box:
        rows.append({"i": i, "mode": mode, "error": "no link element"}); continue
    for t in ("mouseMoved", "mousePressed", "mouseReleased"):
        o.call("Input.dispatchMouseEvent", {"type": t, "x": box["x"], "y": box["y"], "button": "left", "clickCount": 1})
    time.sleep(2.5)
    home = (VAULT / "Home.md").read_text()
    rows.append({"i": i, "mode": mode,
                 "active": o.js("return app.workspace.getActiveFile()?.path"),
                 "slug_file": (VAULT / f"notes/trial-{i}.md").exists(),
                 "raw_file": (VAULT / f"notes/Trial {i}.md").exists() or (VAULT / f"Trial {i}.md").exists(),
                 "link_rewritten": f"[[trial-{i}|Trial {i}]]" in home,
                 "typed_kept": (mark in home) if mode == "source" else None})
ok = [r for r in rows if r.get("slug_file") and not r.get("raw_file") and r.get("link_rewritten") and r.get("typed_kept") in (True, None)
      and r.get("active") == f"notes/trial-{r['i']}.md"]
res = {"passed": len(ok), "of": N, "rows": rows, "home_final": (VAULT / "Home.md").read_text()}
(Path(__file__).resolve().parent / "results" / "trials.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
