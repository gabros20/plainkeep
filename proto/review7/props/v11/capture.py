#!/usr/bin/env python3
"""Live capture of Obsidian's property reading and writing (both versions) into raw/obsidian-<v>.json.
Offline checks: run_all.py.

    PYTHONDONTWRITEBYTECODE=1 python3 capture.py [1.14.4 1.15.1]
"""
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "links"))
import harness  # noqa: E402

import fixture  # noqa: E402
import props11 as P  # noqa: E402

RAW = HERE / "raw"
ROUND_TRIPS = {"rt-noop": "", "rt-touch": "fm.touched = 1;",
               "rt-change": "if (Object.hasOwn(fm, 'v')) fm.v = 'changed'; else fm.pk_changed = 'changed';"}

JS_COMMON = r"""
const ser = v => v === null ? {t: 'null'} : v === undefined ? {t: 'undefined'}
  : typeof v === 'number' ? {t: 'number', s: Object.is(v, -0) ? '-0' : String(v)}
  : typeof v === 'boolean' ? {t: 'bool', v} : typeof v === 'string' ? {t: 'str', v}
  : Array.isArray(v) ? {t: 'list', v: v.map(ser)} : v instanceof Date ? {t: 'date', s: v.toISOString()}
  : typeof v === 'object' ? {t: 'map', v: Object.fromEntries(Object.entries(v).map(([k, x]) => [k, ser(x)]))}
  : {t: typeof v, s: String(v)};
if (!window.pkObsidian) { await app.plugins.setEnable(true); await app.plugins.loadManifests(); await app.plugins.enablePlugin('pk-probe'); }
const O = window.pkObsidian;
const mc = app.metadataCache, tm = app.metadataTypeManager;
const typeOf = (k, v) => { try { const i = tm.getTypeInfo(k, v); return [i.inferred && i.inferred.type, i.expected && i.expected.type]; } catch (e) { return ['err:' + e.message]; } };
"""

JS_READ = JS_COMMON + r"""
const inp = %s, out = {};
for (const p of inp) {
  const f = app.vault.getAbstractFileByPath(p);
  if (!f) { out[p] = {missing: true}; continue; }
  const text = await app.vault.read(f), raw = await app.vault.adapter.read(p);
  const c = mc.getFileCache(f) || {};
  const fmi = O.getFrontMatterInfo(text);
  let py; try { py = ser(O.parseYaml(fmi.frontmatter)); } catch (e) { py = {error: String(e.message).split('\n')[0]}; }
  const fm = c.frontmatter;
  out[p] = {bom_seen: text.charCodeAt(0) === 0xFEFF, raw_bom: raw.charCodeAt(0) === 0xFEFF,
            frontmatter: fm === undefined ? {t: 'absent'} : ser(fm), position: c.frontmatterPosition || null,
            fm_links: (c.frontmatterLinks || []).map(l => [l.key, l.link, l.original]),
            fmi: {exists: fmi.exists, from: fmi.from, to: fmi.to, contentStart: fmi.contentStart, frontmatter: fmi.frontmatter},
            parseYaml: py, types: fm ? Object.fromEntries(Object.keys(fm).map(k => [k, typeOf(k, fm[k])])) : null};
}
return out;
"""

JS_ROUND = JS_COMMON + r"""
const inp = %s, out = {};
for (const [p, code] of inp) {
  const f = app.vault.getAbstractFileByPath(p);
  const before = await app.vault.adapter.read(p);
  let err = null;
  try { await app.fileManager.processFrontMatter(f, new Function('fm', code)); } catch (e) { err = String(e.message).split('\n')[0]; }
  await new Promise(r => setTimeout(r, 30));
  const after = await app.vault.adapter.read(p);
  out[p] = {before, after, error: err};
}
await new Promise(r => setTimeout(r, 1500));
for (const [p] of inp) {
  const c = mc.getFileCache(app.vault.getAbstractFileByPath(p)) || {};
  out[p].frontmatter_after = c.frontmatter === undefined ? {t: 'absent'} : ser(c.frontmatter);
}
return out;
"""

JS_PROBE = JS_COMMON + r"""
const inp = %s;
const parse = inp.parse.map(s => { try { return [s, ser(O.parseYaml('v: ' + s))]; } catch (e) { return [s, {error: String(e.message).split('\n')[0]}]; } });
const mine = inp.mine.map(([s, y]) => { let back; try { back = O.parseYaml(y).v; } catch (e) { return [s, y, false, 'error: ' + e.message.split('\n')[0]]; } return [s, y, back === s, ser(back)]; });
const str = inp.stringify.map(s => { const y = O.stringifyYaml({v: s}); let back; try { back = O.parseYaml(y).v; } catch (e) { back = {error: e.message}; } return [s, y, back === s]; });
const other = [[{v: 12.5}], [{v: -0}], [{v: 1e21}], [{v: 1e-7}], [{v: 123456789012345680000}], [{v: [1, 'a', null, true]}], [{v: []}],
  [{v: null}], [{v: true}], [{v: {a: 1}}], [{'date created': 1}], [{'a: b': 1}], [{'#k': 1}], [{'1': 1}], [{'': 1}], [{v: 'x\ny'}], [{v: 'x\ny\n'}],
  [{v: ' lead\nx'}], [{v: 0.1 + 0.2}], [{v: [['a']]}], [{v: '[[x]]'}], [{v: ['[[x]]', '[[y]]']}]].map(([o]) => [JSON.stringify(o), O.stringifyYaml(o)]);
return {parse, stringify: str, other, mine};
"""


def files():
    out = {}
    for name, text in fixture.CASES:
        out[f"c/{name}.md"] = text
        for rt in ROUND_TRIPS:
            out[f"{rt}/{name}.md"] = text
    for name, text in fixture.CASES:
        h = P.parse(text)
        if not h.ok or h.read_only or not h.present:
            continue
        for wname, changes in fixture.WRITE_VALUES:
            dele = ["v"] if wname == "delete-v" else []
            out[f"w/{name}--{wname}.md"] = P.write(text, set=changes, delete=dele)
    return out


def build(vault):
    vault.mkdir(parents=True)
    ob = vault / ".obsidian"
    (ob / "plugins").mkdir(parents=True)
    shutil.copytree(HERE / "pk-probe", ob / "plugins" / "pk-probe")
    (ob / "community-plugins.json").write_text('["pk-probe"]')
    (ob / "core-plugins.json").write_text(json.dumps(["file-explorer", "properties", "backlink"]))
    fs = files()
    for p, text in fs.items():
        f = vault / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(text.encode("utf-8"))
    return fs


def capture(version, port=9561):
    vault = harness.SCRATCH / f"vault-props-{version}"
    harness.trash(vault)
    fs = build(vault)
    inst = harness.Instance(vault, version, port)
    with inst as o:
        res = {"version": version, "status": inst.status, "captured": time.strftime("%Y-%m-%dT%H:%M:%S"), "files": fs}
        reads = [p for p in fs if p.startswith(("c/", "w/"))]
        res["read"] = o.js(JS_READ % json.dumps(reads, ensure_ascii=False), timeout=300)
        rts = [[f"{rt}/{n}.md", code] for rt, code in ROUND_TRIPS.items() for n, _ in fixture.CASES]
        res["round"] = o.js(JS_ROUND % json.dumps(rts, ensure_ascii=False), timeout=300)
        strs = fixture.QUOTE_PROBE + fixture.random_strings(3000, 12)
        probe = {"parse": fixture.SCALARS + fixture.random_strings(3000), "stringify": strs,
                 "mine": [[x, "\n".join(P.fmt_entry("v", x))] for x in strs]}
        res["probe"] = o.js(JS_PROBE % json.dumps(probe, ensure_ascii=False), timeout=300)
        res["properties"] = o.js("return app.metadataTypeManager.properties")
    (RAW / f"obsidian-{version}.json").write_text(json.dumps(res, ensure_ascii=False, indent=0))
    print("wrote", version, len(res["read"]), "reads", len(res["round"]), "round trips")


if __name__ == "__main__":
    for v in sys.argv[1:] or ["1.14.4", "1.15.1"]:
        capture(v)
