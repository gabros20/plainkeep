#!/usr/bin/env python3 -B
"""Rule 1 (dirty buffers). Each trial: a fresh record is opened in pane A and in a second pane B; real key
events (CDP Input.dispatchKeyEvent) type unsaved text into pane A; `delay` ms later a competing write runs:

  process           the plugin's one narrow Vault.process transform (status: open -> done) through pk-contract
  process_conflict  the user types at the end of the body line `Line one.`; a transform whose precondition is
                    that exact line (`Line one.` -> `Line one, edited by pk.`) runs: does it see the typed text?
  external          another process rewrites the whole file on disk (status: open -> external)
  modify_stale      vault.modify with text read before the user typed (status: open -> modified)

then 5 s later (past Obsidian's ~2 s save debounce) disk and both panes are read.
    python3 -B t1_dirty.py [reps]
"""
import sys
import time

import h

KINDS = ["process", "process_conflict", "external", "modify_stale"]
DELAYS = [0, 500, 1500, 2500]
HEAD = "---\ntype: note\nid: {id}\ntitle: trial\nstatus: open\n---\n\n# Trial\n\nLine one.\n"

SETUP = r"""
const p = %(path)r, f0 = await app.vault.create(p, %(text)r);
await new Promise(r => setTimeout(r, 400));
const f = app.vault.getAbstractFileByPath(p);
const A = app.workspace.getLeaf('tab'); await A.openFile(f, {state: {mode: 'source'}});
const B = app.workspace.getLeaf('split', 'vertical'); await B.openFile(f, {state: {mode: 'source'}});
await new Promise(r => setTimeout(r, 500));
window.__t = {A, B, f, stale: await app.vault.read(f)};
app.workspace.setActiveLeaf(A, {focus: true});
const ed = A.view.editor;
if (%(on_status)s) { const ln = ed.getValue().split('\n').findIndex(l => l === 'Line one.'); ed.setCursor({line: ln, ch: ed.getLine(ln).length}); }
else ed.setCursor({line: ed.lineCount() - 1, ch: 0});
ed.focus();
return {active: document.activeElement && document.activeElement.className};
"""

OP = r"""
const {f, stale} = window.__t, pk = app.plugins.plugins['pk-contract'];
const kind = %(kind)r, t0 = performance.now();
let res = null;
let seen = null;
if (kind === 'process') { const r = await pk.narrowProcess(f, t => /^status: open$/m.test(t), t => t.replace(/^status: open$/m, 'status: done'), 'trial'); res = r.outcome; seen = r.before; }
if (kind === 'process_flushed') { const r = await pk.narrowProcess(f, t => /^status: open$/m.test(t), t => t.replace(/^status: open$/m, 'status: done'), 'trial', true); res = r.outcome; seen = r.before; }
if (kind === 'process_conflict_flushed') { const r = await pk.narrowProcess(f, t => /^Line one\.$/m.test(t), t => t.replace(/^Line one\.$/m, 'Line one, edited by pk.'), 'trial-conflict', true); res = r.outcome; seen = r.before; }
if (kind === 'process_conflict') { const r = await pk.narrowProcess(f, t => /^Line one\.$/m.test(t), t => t.replace(/^Line one\.$/m, 'Line one, edited by pk.'), 'trial-conflict'); res = r.outcome; seen = r.before; }
if (kind === 'external') require('child_process').execFileSync('/usr/bin/python3', ['-B', '-c',
  'import sys;p=sys.argv[1];s=open(p).read();open(p,"w").write(s.replace("status: open","status: external"))',
  require('path').join(app.vault.adapter.getBasePath(), f.path)]);
if (kind === 'modify_stale') await app.vault.modify(f, stale.replace('status: open', 'status: modified'));
return {res, ms: performance.now() - t0, seen, editorA: window.__t.A.view.editor.getValue()};
"""

READ = r"""
const {A, B, f} = window.__t;
const disk = await app.vault.adapter.read(f.path);
const out = {disk, edA: A.view.editor.getValue(), edB: B.view.editor.getValue()};
A.detach(); B.detach();
return out;
"""


def main(reps, kinds=KINDS, name="t1_dirty"):
    o = h.obs()
    o.js("if (await app.vault.adapter.exists('dirty')) await app.vault.adapter.rmdir('dirty', true); await new Promise(r => setTimeout(r, 800)); await app.vault.createFolder('dirty'); return 1")
    trials = []
    n = 0
    for rep in range(reps):
        for kind in kinds:
            for d in DELAYS:
                n += 1
                path = f"dirty/{name}-{kind}-{d}-{rep}-{n}.md"
                mark = f"USER{n:03d}"
                text = HEAD.format(id=f"pk_dirty{n:012d}")
                o.js(SETUP % {"path": path, "text": text, "on_status": "true" if kind.startswith("process_conflict") else "false"})
                t0 = time.time()
                o.type((" " + mark) if kind.startswith("process_conflict") else (mark + "\n"))
                typed_ms = (time.time() - t0) * 1000
                time.sleep(d / 1000)
                op = o.js(OP % {"kind": kind})
                time.sleep(5)
                r = o.js(READ)
                disk, a, b = r["disk"], r["edA"], r["edB"]
                opmark = {"process": "status: done", "process_flushed": "status: done", "process_conflict": "edited by pk", "process_conflict_flushed": "edited by pk", "external": "status: external", "modify_stale": "status: modified"}[kind]
                t = {"kind": kind, "delay_ms": d, "rep": rep, "path": path, "typed_ms": round(typed_ms), "op_result": op["res"],
                     "typed_in_editor_after_op": mark in op["editorA"], "process_saw_typed": (mark in op["seen"]) if op.get("seen") is not None else None,
                     "user_on_disk": mark in disk, "op_on_disk": opmark in disk, "user_in_A": mark in a, "op_in_A": opmark in a,
                     "A_eq_B": a == b, "A_eq_disk": a == disk, "status_line_disk": [l for l in disk.split("\n") if l.startswith("status:")],
                     "disk": disk}
                trials.append(t)
                print(kind, d, rep, "user@disk", t["user_on_disk"], "op@disk", t["op_on_disk"], "A==B", t["A_eq_B"], "A==disk", t["A_eq_disk"], op["res"], flush=True)
    summary = {}
    for t in trials:
        k = (t["kind"], t["delay_ms"])
        s = summary.setdefault(f"{k[0]}@{k[1]}", {"n": 0, "both_survive": 0, "user_lost": 0, "op_lost": 0, "panes_diverge": 0, "editor_ne_disk": 0, "refused": 0})
        s["n"] += 1
        s["both_survive"] += t["user_on_disk"] and t["op_on_disk"]
        s["user_lost"] += not t["user_on_disk"]
        s["op_lost"] += not t["op_on_disk"]
        s["panes_diverge"] += not t["A_eq_B"]
        s["editor_ne_disk"] += not t["A_eq_disk"]
        s["refused"] += t["op_result"] == "refused"
    h.save(name, {"trials": trials, "summary": summary})
    for k, v in summary.items():
        print(k, v)


if __name__ == "__main__":
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    if len(sys.argv) > 2:
        main(reps, sys.argv[2].split(","), "t1_dirty_" + sys.argv[3])
    else:
        main(reps)
