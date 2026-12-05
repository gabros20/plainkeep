"""Case 8-9: renameFile with newLinkFormat 'relative' (8: rename in place, 9: move to a new folder)."""
import json, sys, time
from pathlib import Path
here = Path(__file__).resolve().parent
ns = {"__file__": str(here / "rename_test.py")}
sys.argv = [sys.argv[0], sys.argv[1]]
exec((here / "rename_test.py").read_text().split("slug = lambda")[0], ns)
o, fixture, VAULT = ns["o"], ns["fixture"], ns["VAULT"]
o.js("app.vault.setConfig('alwaysUpdateLinks', true); app.vault.setConfig('newLinkFormat', 'relative'); return 1")
res = {}
for n, dest in ((8, "notes/kitchen-plan-8.md"), (9, "projects/kitchen-plan-9.md")):
    r, t, _ = fixture(n)
    res[n] = {"to": f"{r}/{dest}", "result": o.js(f"""await app.vault.createFolder('{r}/projects').catch(() => {{}});
      try {{ await app.fileManager.renameFile(app.vault.getFileByPath('{r}/notes/{t}.md'), '{r}/{dest}'); return 'ok'; }} catch (e) {{ return String(e); }}""")}
    time.sleep(2.5)
    res[n]["Home.md"] = (VAULT / f"{r}/Home.md").read_text()
    res[n]["weekly.md"] = (VAULT / f"{r}/other/weekly.md").read_text()
o.js("app.vault.setConfig('newLinkFormat', 'shortest'); return 1")
(here / "results" / "rename_relative.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
for n, v in res.items():
    print(f"### {n} -> {v['to']} ({v['result']})\n{v['Home.md']}{v['weekly.md']}")
