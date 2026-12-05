#!/usr/bin/env python3 -B
"""Reproduce the copied 0.11 bridge failures in an isolated real Obsidian fixture."""
import json
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path("/Users/tamas/Documents/Personal/Projects/plainkeep")
sys.path.insert(0, str(REPO / "proto/real/obsidian-mac"))
from vault_cdp import ObsForVault


BASE = "# Home\n\nPara A line.\n\nPara B line.\n\nPlan: [[Kitchen plan]]\n"


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: repro_v11.py <vault-path> <cdp-port>")
    vault = Path(sys.argv[1])
    port = int(sys.argv[2])
    o = ObsForVault(port, str(vault), timeout=60)
    result = {"app_version": o.js("return require('electron').ipcRenderer.sendSync('version')"), "trials": []}
    o.js("for(let i=0;!window.pkBridge&&i<50;i++)await new Promise(r=>setTimeout(r,200)); if(!window.pkBridge)throw new Error('0.11 plugin did not load'); return 1")

    def reset():
        o.js(
            "const p='Home.md'; let f=app.vault.getFileByPath(p); "
            "for(let i=0;!f&&i<50;i++){await new Promise(r=>setTimeout(r,200));f=app.vault.getFileByPath(p)} "
            "if(!f)throw new Error('fixture Home.md was not indexed'); "
            "await app.vault.modify(f,%s); await app.workspace.getLeaf(false).openFile(f,{state:{mode:'source'}}); "
            "await new Promise(r=>setTimeout(r,600)); return 1" % json.dumps(BASE)
        )

    for i in range(3):
        reset()
        mark = f"q{i}"
        o.js("const e=app.workspace.activeEditor.editor; e.focus(); e.setCursor(2,6); return 1")
        o.type(" " + mark)
        o.js("await app.vault.process(app.vault.getFileByPath('Home.md'), t=>t.replace('Para A line.','Para A edited.')); return 1")
        time.sleep(2.8)
        disk = (vault / "Home.md").read_text(encoding="utf-8")
        result["trials"].append({
            "case": "raw-process-overlap",
            "mark": mark,
            "moved": mark in disk and f"Para A {mark}" not in disk,
            "disk": disk,
        })

    reset()
    o.js("const e=app.workspace.activeEditor.editor; e.focus(); e.setCursor(2,6); return 1")
    o.type(" x-overlap")
    overlap = o.js("return await window.pkBridge.applyEdit({path:'Home.md',find:'Para A line.',replace:'Para A edited.'})")
    time.sleep(2.6)
    overlap_disk = (vault / "Home.md").read_text(encoding="utf-8")
    result["safe_overlap"] = {"response": overlap, "typed_kept": "Para A x-overlap line." in overlap_disk, "disk": overlap_disk}

    reset()
    o.js("const e=app.workspace.activeEditor.editor; e.focus(); e.setCursor(4,12); return 1")
    o.type(" y-apart")
    apart = o.js("return await window.pkBridge.applyEdit({path:'Home.md',find:'Para A line.',replace:'Para A edited.'})")
    time.sleep(2.6)
    apart_disk = (vault / "Home.md").read_text(encoding="utf-8")
    result["safe_apart"] = {
        "response": apart,
        "typing_kept_in_paragraph": "Para B line. y-apart" in apart_disk,
        "edit_applied": "Para A edited." in apart_disk,
        "disk": apart_disk,
    }

    capture = o.js(r"""
      const b=window.pkBridge;
      const original=app.vault.create.bind(app.vault);
      const notes=[];
      const offCreate=app.vault.on('create', f=>notes.push({kind:'create',path:f.path}));
      const offModify=app.vault.on('modify', f=>notes.push({kind:'modify',path:f.path}));
      let first=null;
      app.vault.create=async function(path,text,...rest){
        const f=await original(path,text,...rest);
        if(path.includes('W2-D3-baseline')) first=await app.vault.adapter.read(path);
        return f;
      };
      const c=b.contracts().find(x=>x.name==='task');
      const f=await b.createRecord(c,'W2-D3-baseline');
      const final=await app.vault.adapter.read(f.path);
      app.vault.create=original;
      app.vault.offref(offCreate); app.vault.offref(offModify);
      return {path:f.path,first,final,first_has_id:/^id:/m.test(first||''),final_id:(/^id:\s*(.+)$/m.exec(final)||[])[1]||null,events:notes};
    """)
    result["create_id_first_write"] = capture
    out = vault.parent / "evidence" / "repro_v11.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "app_version": result["app_version"],
        "raw_moved": sum(row["moved"] for row in result["trials"]),
        "raw_n": len(result["trials"]),
        "safe_overlap": result["safe_overlap"],
        "safe_apart": result["safe_apart"],
        "create_first_has_id": capture["first_has_id"],
        "evidence": str(out),
    }, indent=2))
    o.close()


if __name__ == "__main__":
    main()
