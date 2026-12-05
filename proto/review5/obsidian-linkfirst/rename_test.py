"""What does Obsidian's public FileManager.renameFile do to links? Real Obsidian, isolated profile, CDP port 9555.
Each case gets its own folder rN/ and page name "Kitchen plan N" (so bare names never collide across cases).
Records every source file right after the promise resolves and again 3 s later, plus any dialog shown."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "real" / "obsidian-mac"))
from cdp import Obs

VAULT = Path(sys.argv[1])
o = Obs(9555, timeout=40)
ver = o.js("return require('electron').ipcRenderer.sendSync('version')")

def fixture(n):
    r, t = f"r{n}", f"Kitchen plan {n}"
    files = {
        f"{r}/notes/{t}.md": f"# {t}\n\n## Budget\n\nText. ^b{n}\n",
        f"{r}/Home.md": (f'---\nup: "[[{t}]]"\nrelated:\n  - "[[{t}|label in a property]]"\n---\n\n# Home {n}\n\n'
                         f"- A bare [[{t}]]\n- B labelled [[{t}|my label]]\n- C heading [[{t}#Budget]]\n"
                         f"- D block [[{t}#^b{n}]]\n- E embed ![[{t}]]\n- F path [[{r}/notes/{t}]]\n"
                         f"- G markdown [md]({t.replace(' ', '%20')}.md)\n- H code `[[{t}]]`\n- Typed:\n"),
        f"{r}/other/weekly.md": f"# Weekly {n}\n\nSee [[{t}]] and [[{t}#Budget|the budget]].\n",
    }
    # Home.md's markdown link is relative to Home.md's folder: point it at notes/.
    files[f"{r}/Home.md"] = files[f"{r}/Home.md"].replace(f"[md]({t.replace(' ', '%20')}.md)", f"[md](notes/{t.replace(' ', '%20')}.md)")
    for p, s in files.items():
        (VAULT / p).parent.mkdir(parents=True, exist_ok=True)
        (VAULT / p).write_text(s)
    target = f"{r}/notes/{t}.md"
    for _ in range(40):   # wait until Obsidian has indexed the links to the target
        n_in = o.js(f"const rl = app.metadataCache.resolvedLinks; return Object.values(rl).reduce((a, m) => a + (m[{json.dumps(target)}] || 0), 0)")
        if n_in and n_in >= 3:
            break
        time.sleep(0.25)
    return r, t, list(files)

def snapshot(paths):
    return {p: (VAULT / p).read_text() if (VAULT / p).exists() else None for p in paths}

def run(n, label, update_links, new_path_fn, dirty=False, folder_move=None):
    r, t, paths = fixture(n)
    o.js(f"app.vault.setConfig('alwaysUpdateLinks', {json.dumps(update_links)}); return 1")
    typed = None
    if dirty:   # Home open in Live Preview with unsaved typed text when the rename happens
        o.js(f"""await app.workspace.getLeaf(false).openFile(app.vault.getFileByPath('{r}/Home.md'), {{state: {{mode: 'source'}}}});
          await new Promise(r => setTimeout(r, 1000)); const ed = app.workspace.activeEditor.editor; ed.focus();
          ed.setCursor(ed.lastLine(), ed.getLine(ed.lastLine()).length); return 1""")
        typed = f" unsaved{n}"
        o.type(typed)
    src = f"{r}/notes/{t}.md"
    if folder_move:
        old, new = folder_move
        res = o.js(f"""const f = app.vault.getAbstractFileByPath('{r}/{old}'); const t0 = performance.now();
          try {{ await app.fileManager.renameFile(f, '{r}/{new}'); }} catch (e) {{ return {{error: String(e)}}; }}
          return {{ms: Math.round(performance.now() - t0), modal: [...document.querySelectorAll('.modal-container .modal')].map(m => m.innerText.slice(0, 300))}}""")
        moved = src.replace(f"{r}/{old}/", f"{r}/{new}/")
        paths = [p.replace(f"{r}/{old}/", f"{r}/{new}/") for p in paths]
    else:
        newp = new_path_fn(r, t)
        res = o.js(f"""const f = app.vault.getFileByPath({json.dumps(src)}); const t0 = performance.now();
          try {{ await app.fileManager.renameFile(f, {json.dumps(newp)}); }} catch (e) {{ return {{error: String(e)}}; }}
          return {{ms: Math.round(performance.now() - t0), modal: [...document.querySelectorAll('.modal-container .modal')].map(m => m.innerText.slice(0, 300))}}""")
        moved = newp
        paths = [newp if p == src else p for p in paths]
    at_resolve = snapshot(paths)
    time.sleep(3)
    later = snapshot(paths)
    modal_later = o.js("return [...document.querySelectorAll('.modal-container .modal')].map(m => m.innerText.slice(0, 300))")
    o.js("document.querySelectorAll('.modal-container .modal-close-button').forEach(b => b.click()); return 1")
    editor_text = o.js("return app.workspace.activeEditor?.editor?.getValue() ?? null") if dirty else None
    return {"case": n, "label": label, "alwaysUpdateLinks": update_links, "renamed_to": moved, "result": res,
            "modal_after_3s": modal_later, "typed": typed, "editor_text": editor_text,
            "files_at_resolve": at_resolve, "files_after_3s": later,
            "changed_after_resolve": [p for p in paths if at_resolve[p] != later[p]],
            "unresolved_after": o.js(f"const u = app.metadataCache.unresolvedLinks; return Object.fromEntries(Object.entries(u).filter(([k, v]) => k.startsWith('{r}/') && Object.keys(v).length))")}

slug = lambda t: t.lower().replace(" ", "-")
out = {"app": ver, "newLinkFormat": o.js("return app.vault.getConfig('newLinkFormat') ?? 'shortest (default)'"), "cases": []}
out["cases"].append(run(1, "rename in place, update links ON", True, lambda r, t: f"{r}/notes/{slug(t)}.md"))
out["cases"].append(run(2, "rename in place, update links OFF", False, lambda r, t: f"{r}/notes/{slug(t)}.md"))
out["cases"].append(run(3, "rename while Home has unsaved typing, ON", True, lambda r, t: f"{r}/notes/{slug(t)}.md", dirty=True))
out["cases"].append(run(4, "move to another folder + rename, ON", True, lambda r, t: f"{r}/projects/{slug(t)}.md"))
out["cases"].append(run(5, "move the whole folder notes -> archive, ON", True, None, folder_move=("notes", "archive")))
o.js("app.vault.setConfig('alwaysUpdateLinks', true); return 1")
(Path(__file__).resolve().parent / "results" / "rename_test.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print("written")
