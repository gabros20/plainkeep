"""Control for the write route: Obsidian's raw Vault.process with unsaved typing inside the edited text (no save first).
Records the editor before, right after and 3 s after, and the disk."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "real" / "obsidian-mac"))
from cdp import Obs
V = Path(sys.argv[1]); N = int(sys.argv[2]) if len(sys.argv) > 2 else 10
o = Obs(9555)
BASE = "# Home\n\nPara A line.\n\nPara B line.\n\nPlan: [[Kitchen plan]]\n"
rows = []
for i in range(N):
    o.js(f"""const f = app.vault.getFileByPath('Home.md'); await app.vault.modify(f, {json.dumps(BASE)});
      await app.workspace.getLeaf(false).openFile(f, {{state: {{mode: 'source'}}}}); await new Promise(r => setTimeout(r, 900)); return 1""")
    o.js("const ed = app.workspace.activeEditor.editor; ed.focus(); ed.setCursor(2, 6); return 1")
    mark = f"q{i}"
    o.type(" " + mark)
    o.js("await app.vault.process(app.vault.getFileByPath('Home.md'), t => t.replace('Para A line.', 'Para A edited.')); return 1")
    time.sleep(3)
    disk = (V / "Home.md").read_text()
    lines = [l for l in disk.splitlines() if l.startswith("Para")]
    rows.append({"lines": lines, "in_place": f"Para A {mark}" in disk, "moved": mark in disk and f"Para A {mark}" not in disk, "lost": mark not in disk})
res = {"n": N, "in_place": sum(r["in_place"] for r in rows), "moved_to_other_text": sum(r["moved"] for r in rows),
       "lost": sum(r["lost"] for r in rows), "examples": rows[:3]}
(Path(__file__).resolve().parent / "results" / "raw_control.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
