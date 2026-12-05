"""Follow-ups: (a) update-links OFF — what holds renameFile's promise (screenshot of any dialog while pending);
(b) move into a folder that does not exist yet, after creating it first."""
import base64, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = [sys.argv[0], sys.argv[1]]
import importlib.util
spec = importlib.util.spec_from_file_location("rt", Path(__file__).resolve().parent / "rename_test.py")
src = (Path(__file__).resolve().parent / "rename_test.py").read_text().split("slug = lambda")[0]
ns = {"__file__": str(Path(__file__).resolve().parent / "rename_test.py")}
exec(src, ns)
o, fixture, VAULT = ns["o"], ns["fixture"], ns["VAULT"]
OUT = Path(__file__).resolve().parent / "results"
res = {}

# (a) OFF, start the rename without awaiting it, then look at the screen
r, t, paths = fixture(6)
o.js("app.vault.setConfig('alwaysUpdateLinks', false); return 1")
o.js(f"""window.__rn = {{done: false}}; const f = app.vault.getFileByPath('{r}/notes/{t}.md');
  app.fileManager.renameFile(f, '{r}/notes/kitchen-plan-6.md').then(() => window.__rn.done = true, e => window.__rn.err = String(e)); return 1""")
time.sleep(2)
res["off_pending"] = o.js("return {done: window.__rn.done, err: window.__rn.err || null, modals: [...document.querySelectorAll('.modal-container .modal')].map(m => m.innerText)}")
(OUT / "rename-off-dialog.png").write_bytes(base64.b64decode(o.call("Page.captureScreenshot", {"format": "png"})["data"]))
res["off_disk_while_pending"] = (VAULT / f"{r}/Home.md").read_text()
res["off_buttons"] = o.js("return [...document.querySelectorAll('.modal-container .modal button')].map(b => b.innerText)")
o.js("app.vault.setConfig('alwaysUpdateLinks', true); return 1")

# (b) move into a new folder: create it first
r, t, paths = fixture(7)
res["move_new_folder"] = o.js(f"""await app.vault.createFolder('{r}/projects').catch(() => {{}});
  const f = app.vault.getFileByPath('{r}/notes/{t}.md');
  try {{ await app.fileManager.renameFile(f, '{r}/projects/kitchen-plan-7.md'); return 'ok'; }} catch (e) {{ return String(e); }}""")
time.sleep(2.5)
res["move_new_folder_home"] = (VAULT / f"{r}/Home.md").read_text()
res["move_new_folder_weekly"] = (VAULT / f"{r}/other/weekly.md").read_text()
(OUT / "rename_followup.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps(res, indent=1, ensure_ascii=False))
