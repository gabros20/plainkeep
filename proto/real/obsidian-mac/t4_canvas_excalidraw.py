#!/usr/bin/env python3 -B
"""Case 4. Canvas: open-only, then a node move, then a text edit, each saved by Obsidian; compare the file as
bytes and as a whole-document value (parsed JSON, nodes and edges keyed by id). Excalidraw: after t2's renames,
read `## Text Elements`, then REOPEN each drawing's scene and read its text elements through ExcalidrawAutomate."""
import json
import time

import h

CANVAS = "canvas/board.canvas"


def value(doc, ignore_pos_of=()):
    d = json.loads(doc)
    nodes = {n["id"]: {k: v for k, v in n.items() if not (n["id"] in ignore_pos_of and k in ("x", "y"))} for n in d.get("nodes", [])}
    edges = {e["id"]: e for e in d.get("edges", [])}
    top = {k: v for k, v in d.items() if k not in ("nodes", "edges")}
    return {"nodes": nodes, "edges": edges, "top": top}


def canvas_step(o, label, js):
    before = o.js("return await app.vault.adapter.read(%r)" % CANVAS)
    o.js(f"""for (const l of app.workspace.getLeavesOfType('canvas')) l.detach();
             const L = app.workspace.getLeaf(false); await L.openFile(app.vault.getAbstractFileByPath({CANVAS!r}));
             await new Promise(r => setTimeout(r, 1500)); window.__C = L.view.canvas; {js}
             await new Promise(r => setTimeout(r, 2500)); L.detach(); return 1""")
    time.sleep(1.5)
    after = o.js("return await app.vault.adapter.read(%r)" % CANVAS)
    vb, va = value(before), value(after)
    moved = ["a1"] if label == "move" else []
    vb2, va2 = value(before, moved), value(after, moved)
    order_b = [n["id"] for n in json.loads(before)["nodes"]]
    order_a = [n["id"] for n in json.loads(after)["nodes"]]
    r = {"step": label, "bytes_equal": before == after, "value_equal": vb == va, "value_equal_except_intended": vb2 == va2 if label != "edit-text" else None,
         "node_order_before": order_b, "node_order_after": order_a, "unknown_top_key_kept": "pk" in json.loads(after),
         "unknown_node_key_kept": any("pk_node" in n for n in json.loads(after)["nodes"]),
         "trailing_newline": after.endswith("\n"), "indent_before": before.split("\n")[1][:4], "indent_after": after.split("\n")[1][:4] if "\n" in after else None,
         "before": before, "after": after}
    if label == "edit-text":
        r["text_node_after"] = [n for n in json.loads(after)["nodes"] if n["id"] == "b2"]
        vb2["nodes"]["b2"].pop("text", None); va2["nodes"]["b2"].pop("text", None)
        r["value_equal_except_intended"] = vb2 == va2
    print(label, {k: v for k, v in r.items() if k not in ("before", "after")}, flush=True)
    return r


SCENE = r"""
const ea = app.plugins.plugins['obsidian-excalidraw-plugin'].ea;
const out = [];
for (const p of %s) {
  const f = app.vault.getAbstractFileByPath(p);
  if (!f) { out.push({path: p, missing: true}); continue; }
  const raw = await app.vault.adapter.read(p);
  const te = (raw.split('## Text Elements')[1] || '').split(/\n%%|\n## Drawing|\n## Embedded/)[0];
  for (const l of app.workspace.getLeavesOfType('excalidraw')) l.detach();
  const L = app.workspace.getLeaf(false); await L.openFile(f);
  await new Promise(r => setTimeout(r, 3000));
  let els = null, err = null;
  try { ea.setView(L.view); els = ea.getViewElements().filter(e => e.type === 'text').map(e => ({text: e.text, rawText: e.rawText, originalText: e.originalText, link: e.link})); }
  catch (e) { err = String(e); }
  L.detach();
  out.push({path: p, view_type: L.view && L.view.getViewType && L.view.getViewType(), text_elements_section: te.trim(), scene_text: els, err, compressed: raw.includes('compressed-json')});
}
return out;
"""


def main():
    o = h.obs()
    res = {"canvas": [canvas_step(o, "open-only", ""),
                      canvas_step(o, "move", "const n = window.__C.nodes.get('a1'); n.moveTo({x: n.x + 40, y: n.y + 20}); window.__C.requestSave();"),
                      canvas_step(o, "edit-text", "const n = window.__C.nodes.get('b2'); n.setText('second, edited'); window.__C.requestSave();")]}
    t2 = json.loads((h.RESULTS / "t2_rename.json").read_text())
    drawings = []
    for r in t2["runs"]:
        n = r["from"].split("/")[1][1:]
        p = f"rename/t{n}/draw-{n}.excalidraw.md"
        drawings.append({"i": r["i"], "how": r["how"], "path": p, "new_name": r["to"].split("/")[-1][:-3], "old_name": r["from"].split("/")[-1][:-3]})
    drawings = [d for d in drawings if d["i"] in (1, 2, 3, 7, 11)]
    scenes = o.js(SCENE % json.dumps([d["path"] for d in drawings]), timeout=120)
    for d, s in zip(drawings, scenes):
        d.update(s)
        st = json.dumps(s.get("scene_text"))
        d["text_elements_has_new"] = ("[[" + d["new_name"]) in (s.get("text_elements_section") or "")
        d["scene_has_new"] = ("[[" + d["new_name"]) in st
        d["scene_has_old_only"] = ("[[" + d["old_name"] + "]]") in st and not d["scene_has_new"]
        print("excalidraw", d["i"], d["how"], "textElements->new", d["text_elements_has_new"], "scene->new", d["scene_has_new"], s.get("err"), flush=True)
    res["excalidraw"] = drawings
    res["proposals"] = o.js("const l = await app.vault.adapter.list('.plainkeep/proposals'); return l.files")
    h.save("t4_canvas_excalidraw", res)


if __name__ == "__main__":
    main()
