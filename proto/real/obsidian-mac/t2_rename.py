#!/usr/bin/env python3 -B
"""Rule 2 (rename ownership).

Obsidian-owned renames (t01-t06): t01-t02 by typing a new name into the inline title (real key events),
t03-t06 through app.fileManager.renameFile (the explorer/command path). pk-contract's rename listener
captures inbound links first, lets Obsidian rewrite, waits for the metadata cache to settle, verifies, and
writes a proposal for the rest (.base, canvas, Excalidraw).

plainkeep-owned renames (t07-t12): pk-contract.pkRename(): t07-t10 with vault.rename (Obsidian should not
rewrite) and the plugin's own narrow rewrite; t11-t12 with fileManager.renameFile AND the plugin rewrite,
a deliberate double owner, to show the detector works.

Every file is read from disk before and after each rename; changed files are classified with the kit reader.
"""
import json
import time

import h

FILES = r"""
const out = {};
for (const f of app.vault.getFiles()) if (/\.(md|base|canvas)$/.test(f.path) && !f.path.startsWith('dirty/')) out[f.path] = await app.vault.adapter.read(f.path);
return out;
"""

MK_DRAWINGS = r"""
const ea = app.plugins.plugins['obsidian-excalidraw-plugin'].ea;
const made = [];
for (const i of %s) {
  const n = String(i).padStart(2, '0');
  if (app.vault.getAbstractFileByPath(`rename/t${n}/draw-${n}.excalidraw.md`)) continue;
  ea.reset(); ea.addText(0, 0, `see [[target-${n}]]`);
  made.push(await ea.create({filename: `draw-${n}`, foldername: `rename/t${n}`, onNewPane: false, silent: true}));
}
await new Promise(r => setTimeout(r, 2500));
for (const l of app.workspace.getLeavesOfType('excalidraw')) l.detach();
return made;
"""


def diff(before, after):
    out = {}
    ids = {}
    for p, t in after.items():
        d = h.header_dict(t) if p.endswith(".md") else None
        if d and "id" in d:
            ids.setdefault(d["id"][1], []).append(p)
    for p in sorted(set(before) | set(after)):
        a, b = before.get(p), after.get(p)
        if a == b:
            continue
        if a is None or b is None:
            out[p] = "created" if a is None else "deleted"
            continue
        if p.endswith(".md"):
            hd = h.header_dict(b)
            others = {i for i, ps in ids.items() if len(ps) > 1} if hd else set()
            out[p] = h.classify(a, b, others)
        else:
            out[p] = ["changed-bytes"]
    return out


def reset(o):
    """Rebuild rename/ from the fixture (on disk, as an external writer), then let Obsidian index it."""
    import make_vault
    o.js("for (const l of app.workspace.getLeavesOfType('markdown')) l.detach(); if (await app.vault.adapter.exists('rename')) await app.vault.adapter.rmdir('rename', true); return 1")
    time.sleep(2)
    for i in range(1, 13):
        make_vault.rename_fixture(h.VAULT, i)
    time.sleep(4)
    return o.js("return app.vault.getFiles().filter(f => f.path.startsWith('rename/')).length")


def main():
    o = h.obs()
    print("reset", reset(o), flush=True)
    o.js("for (const l of app.workspace.getLeavesOfType('markdown')) l.detach(); return 1")
    made = o.js(MK_DRAWINGS % json.dumps([1, 2, 3, 7, 11]), timeout=90)
    time.sleep(2)
    runs = []
    for i in range(1, 13):
        n = f"{i:02d}"
        old, new = f"rename/t{n}/target-{n}.md", f"rename/t{n}/target-{n}-renamed.md"
        before = o.js(FILES)
        nrep = o.js("return app.plugins.plugins['pk-contract'].renameReports.length")
        t0 = time.time()
        if i <= 2:
            how = "obsidian-inline-title"
            o.js(f"""const f = app.vault.getAbstractFileByPath({old!r}); const L = app.workspace.getLeaf(false); await L.openFile(f);
                     await new Promise(r => setTimeout(r, 500)); const el = L.view.inlineTitleEl; el.focus();
                     const s = document.getSelection(); s.selectAllChildren(el); return el.textContent""")
            o.type(f"target-{n}-renamed")
            o.key("\n")
        elif i <= 6:
            how = "obsidian-fileManager.renameFile"
            o.js(f"await app.fileManager.renameFile(app.vault.getAbstractFileByPath({old!r}), {new!r}); return 1")
        else:
            via = "vault" if i <= 10 else "fileManager"
            how = f"plainkeep-pkRename-via-{via}"
            rep = o.js(f"return await app.plugins.plugins['pk-contract'].pkRename({old!r}, {new!r}, {via!r}, true)", timeout=60)
        if how.startswith("obsidian"):
            for _ in range(200):
                if o.js("return app.plugins.plugins['pk-contract'].renameReports.length") > nrep:
                    break
                time.sleep(0.1)
            rep = o.js("const r = app.plugins.plugins['pk-contract'].renameReports; return r[r.length - 1]")
        wall = time.time() - t0
        time.sleep(3)
        after = o.js(FILES)
        d = diff(before, after)
        runs.append({"i": i, "how": how, "from": old, "to": new, "wall_s": round(wall, 2), "report": rep, "disk_changes": d})
        print(i, how, "settle", rep and rep.get("settle"), "double", rep and rep.get("double_rewrite"), "changed", list(d)[:8], flush=True)
        o.js("for (const l of app.workspace.getLeavesOfType('markdown')) l.detach(); return 1")
    h.save("t2_rename", {"drawings": made, "runs": runs})


if __name__ == "__main__":
    main()
