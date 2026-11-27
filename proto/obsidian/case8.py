"""Case 8: writes under a live editor (the M3 exit test).

Unsaved text is produced through the editor's own transaction API (the same CodeMirror path keystrokes take), and the
competing write is issued N ms later, inside Obsidian's ~2 s save debounce or after it. Every trial uses a fresh file.
Verdict per trial: did the typed text survive, did the competing write survive (on disk and in the editor)?"""
import json
import drive

JS = r"""
const path = require('path'), cp = require('child_process');
const base = app.vault.adapter.getBasePath();
const HEAD = '---\ntype: note\nid: pk_x\ntitle: t\n---\n\n# Live\n\nLine one.\n';
const out = [];
let n = 0;
async function trial(kind, delay) {
  const p = `notes/trial-${kind}-${delay}-${n++}.md`;
  await app.vault.adapter.write(p, HEAD);
  await new Promise(r => setTimeout(r, 700));
  const f = app.vault.getAbstractFileByPath(p);
  const leaf = app.workspace.getLeaf('tab');
  await leaf.openFile(f, {state: {mode: 'source'}});
  await new Promise(r => setTimeout(r, 600));
  const ed = leaf.view.editor;
  const staleRead = await app.vault.read(f);                       // what a plugin read before the user typed
  ed.setCursor({line: ed.lineCount() - 1, ch: 0});
  ed.replaceSelection('USER-TYPED\n');
  await new Promise(r => setTimeout(r, delay));
  if (kind === 'process') await app.vault.process(f, d => d + 'PLUGIN-PROCESS\n');
  if (kind === 'modify_fresh') { const d = await app.vault.read(f); await app.vault.modify(f, d + 'PLUGIN-MODIFY\n'); }
  if (kind === 'modify_stale') await app.vault.modify(f, staleRead + 'PLUGIN-MODIFY\n');
  if (kind === 'external') cp.execFileSync('python3', ['-c', 'import sys;p=sys.argv[1];s=open(p).read();open(p,"w").write(s+"EXTERNAL\\n")', path.join(base, p)]);
  await new Promise(r => setTimeout(r, 5000));
  const disk = await app.vault.adapter.read(p), edv = ed.getValue();
  const mark = kind === 'external' ? 'EXTERNAL' : kind === 'process' ? 'PLUGIN-PROCESS' : 'PLUGIN-MODIFY';
  out.push({kind, delay_ms: delay, user_text_on_disk: disk.includes('USER-TYPED'), op_text_on_disk: disk.includes(mark),
            user_text_in_editor: edv.includes('USER-TYPED'), op_text_in_editor: edv.includes(mark), editor_equals_disk: edv === disk,
            disk_tail: disk.split('Line one.\n')[1]});
  leaf.detach();
}
for (const kind of ['process', 'modify_fresh', 'modify_stale', 'external'])
  for (const delay of [0, 800, 1800, 2600]) await trial(kind, delay);
return out;
"""

if __name__ == "__main__":
    res = drive.case("case8-live-editor", JS, timeout=300)
    json.dump(res, open(drive.RESULTS / "case8-result.json", "w"), indent=1)
    for t in res["result"]:
        print(t["kind"], t["delay_ms"], "user@disk", t["user_text_on_disk"], "op@disk", t["op_text_on_disk"], "user@ed", t["user_text_in_editor"], "op@ed", t["op_text_in_editor"], "ed==disk", t["editor_equals_disk"], repr(t["disk_tail"]))
