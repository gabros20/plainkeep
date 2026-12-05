#!/usr/bin/env python3
"""Live capture against real Obsidian (both versions). Builds the fixture vault fresh per version, launches an
isolated instance, records everything into raw/obsidian-<version>.json. Offline checks: run_all.py.

    PYTHONDONTWRITEBYTECODE=1 python3 capture.py [1.14.4 1.15.1]
"""
import json
import sys
import time
from pathlib import Path

import fixture
import harness
import resolver11 as R

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
# sources from which every file's written form is checked (root, shallow, deep, inside duplicate folders)
WF_SOURCES = ["s0.md", "src/s1.md", "dup/a/s.md", "dup/c/s.md", "rel/a/b/s.md", "md/s.md", "elsewhere/s.md",
              "sfx/p/s.md", "twin/x/s.md", "att/s.md", "case/s.md", "日本/メモ.md"]

JS_CASES = r"""
const inp = %s;
const mc = app.metadataCache, out = {sources: {}, direct: [], files: [], lookup: {}};
const pi = s => { const i = s.indexOf('#'); return i === -1 ? s : s.substring(0, i); };
const dest = (lp, src) => { const f = mc.getFirstLinkpathDest(lp, src); return f ? f.path : null; };
const all = (lp, src) => mc.getLinkpathDest(lp, src).map(f => f.path);
for (const f of app.vault.getAllLoadedFiles()) if (f.extension !== undefined) out.files.push(f.path);
for (const s of inp.sources) {
  const f = app.vault.getAbstractFileByPath(s);
  const c = f && mc.getFileCache(f);
  const ent = k => (c && c[k] || []).map(l => ({link: l.link, original: l.original, displayText: l.displayText,
       linkpath: pi(l.link), dest: dest(pi(l.link), s), order: all(pi(l.link), s), line: l.position.start.line}));
  out.sources[s] = {exists: !!f, links: ent('links'), embeds: ent('embeds'),
                    resolved: mc.resolvedLinks[s] || null, unresolved: mc.unresolvedLinks[s] || null};
}
for (const [s, lp, rawText] of inp.direct) {
  out.direct.push({source: s, linkpath: lp, dest: dest(lp, s), order: all(lp, s),
                   raw_dest: rawText === lp ? null : dest(rawText, s)});
}
for (const k of inp.lookup_keys) { const v = mc.uniqueFileLookup.get(k); out.lookup[k] = v ? v.map(f => f.path) : null; }
return out;
"""

JS_CASE_TABLE = r"""
const lower = {}, nfc = {}, nfd = {};
for (let cp = 0; cp <= 0x10FFFF; cp++) {
  if (cp >= 0xD800 && cp <= 0xDFFF) continue;
  const c = String.fromCodePoint(cp), l = c.toLowerCase();
  if (l !== c) lower[cp] = l;
  if (cp >= 0xAC00 && cp <= 0xD7A3) continue;            // Hangul syllables: algorithmic in both
  const a = c.normalize('NFC'), b = c.normalize('NFD');
  if (a !== c) nfc[cp] = a;
  if (b !== c) nfd[cp] = b;
}
const ctx = %s;
return {lower, nfc, nfd, ctx: ctx.map(s => [s, s.toLowerCase(), s.normalize('NFC')])};
"""

JS_WRITE = r"""
const inp = %s;
const mc = app.metadataCache, fm = app.fileManager, out = [];
const pi = s => { const i = s.indexOf('#'); return i === -1 ? s : s.substring(0, i); };
const jl = s => s.replace(/\u00a0/g, ' ').trim().normalize('NFC');
const dec = s => { try { return decodeURI(s); } catch (e) { return s; } };
const cfg0 = {fmt: app.vault.getConfig('newLinkFormat'), md: app.vault.getConfig('useMarkdownLinks')};
for (const [tp, src, wf, mdf] of inp.rows) {
  const file = app.vault.getAbstractFileByPath(tp);
  const w = mc.getFirstLinkpathDest(wf, src);
  const m = mc.getFirstLinkpathDest(pi(jl(dec(mdf))), src);
  out.push({target: tp, source: src, wiki: wf, wiki_dest: w ? w.path : null,
            md: mdf, md_dest: m ? m.path : null, obs_shortest: mc.fileToLinktext(file, src, true)});
}
app.vault.setConfig('newLinkFormat', 'relative'); app.vault.setConfig('useMarkdownLinks', true);
for (const r of out) r.obs_md_relative = fm.generateMarkdownLink(app.vault.getAbstractFileByPath(r.target), r.source);
app.vault.setConfig('newLinkFormat', 'shortest'); app.vault.setConfig('useMarkdownLinks', false);
for (const r of out) r.obs_wiki_shortest = fm.generateMarkdownLink(app.vault.getAbstractFileByPath(r.target), r.source);
app.vault.setConfig('newLinkFormat', cfg0.fmt); app.vault.setConfig('useMarkdownLinks', cfg0.md);
return out;
"""

# written forms placed in real notes, so Obsidian's own parser reads them (one note per checked folder)
JS_WRITE_NOTES = r"""
const inp = %s;
for (const [path, text] of inp) await app.vault.create(path, text);
const mc = app.metadataCache;
const t0 = Date.now();
while (Date.now() - t0 < 20000) {
  if (inp.every(([p]) => { const f = app.vault.getAbstractFileByPath(p); return f && mc.getFileCache(f) && mc.resolvedLinks[p]; })) break;
  await new Promise(r => setTimeout(r, 200));
}
await new Promise(r => setTimeout(r, 1500));
const out = {};
for (const [p] of inp) {
  const c = mc.getFileCache(app.vault.getAbstractFileByPath(p));
  out[p] = (c.links || []).concat(c.embeds || []).map(l => {
    const i = l.link.indexOf('#'), lp = i === -1 ? l.link : l.link.substring(0, i);
    const d = mc.getFirstLinkpathDest(lp, p); return [l.original, l.link, d ? d.path : null, l.position.start.line]; });
}
return out;
"""

# Obsidian's own written forms (fileToLinktext shortest; generateMarkdownLink relative), placed in real notes
JS_OBS_NOTES = r"""
const inp = %s;            // [[notePath, [targets...]], ...]
const mc = app.metadataCache, fm = app.fileManager, out = {};
const cfg0 = {fmt: app.vault.getConfig('newLinkFormat'), md: app.vault.getConfig('useMarkdownLinks')};
const texts = [];
for (const [p, targets] of inp) {
  const lines = [];
  for (const t of targets) {
    const f = app.vault.getAbstractFileByPath(t);
    lines.push('[[' + mc.fileToLinktext(f, p, true) + ']]');
    app.vault.setConfig('newLinkFormat', 'relative'); app.vault.setConfig('useMarkdownLinks', true);
    lines.push(fm.generateMarkdownLink(f, p));
    app.vault.setConfig('newLinkFormat', cfg0.fmt); app.vault.setConfig('useMarkdownLinks', cfg0.md);
  }
  texts.push([p, lines]);
  await app.vault.create(p, lines.join('\n\n') + '\n');
}
const t0 = Date.now();
while (Date.now() - t0 < 20000) {
  if (inp.every(([p]) => { const f = app.vault.getAbstractFileByPath(p); return f && mc.getFileCache(f) && mc.resolvedLinks[p]; })) break;
  await new Promise(r => setTimeout(r, 200));
}
await new Promise(r => setTimeout(r, 1500));
for (const [p, lines] of texts) {
  const c = mc.getFileCache(app.vault.getAbstractFileByPath(p));
  const ents = (c.links || []).concat(c.embeds || []).map(l => {
    const i = l.link.indexOf('#'), lp = i === -1 ? l.link : l.link.substring(0, i);
    const d = mc.getFirstLinkpathDest(lp, p); return [l.original, l.link, d ? d.path : null, l.position.start.line]; });
  out[p] = {lines, ents};
}
return out;
"""

# a tie created at run time: two equal-length paths, created zz first, then aa
JS_RUNTIME_TIE = r"""
await app.vault.createFolder('rt'); await app.vault.createFolder('rt/zz'); await app.vault.createFolder('rt/aa');
await app.vault.create('rt/zz/d10.md', '# x\n'); await new Promise(r => setTimeout(r, 300));
await app.vault.create('rt/aa/d10.md', '# x\n'); await new Promise(r => setTimeout(r, 800));
const mc = app.metadataCache, f = mc.getFirstLinkpathDest('d10', 's0.md');
const out = {created: ['rt/zz/d10.md', 'rt/aa/d10.md'], first: f && f.path,
             lookup: mc.uniqueFileLookup.get('d10.md').map(x => x.path)};
await app.vault.delete(app.vault.getAbstractFileByPath('rt/zz/d10.md'));
await app.vault.create('rt/zz/d10.md', '# x again\n'); await new Promise(r => setTimeout(r, 800));
const g = mc.getFirstLinkpathDest('d10', 's0.md');
out.after_recreate_zz = {first: g && g.path, lookup: mc.uniqueFileLookup.get('d10.md').map(x => x.path)};
return out;
"""

CTX = ["ΟΔΟΣ", "ΟΔΟΣ.md", "Σ", "ΑΣ", "ΑΣ.Β", "ΑΣ Β", "ΣΑ", "İ", "Iİ", "İstanbul", "\u1e9e", "Straße", "ﬁ", "\u212a",
       "\u2126", "Ǆ", "ǅ", "Ꭰ", "ꭰ", "ＡＢＣ", "Σ\u0308", "ΑΣ\u0308", "ΑΣ\u0301.md", "cafe\u0301", "Ä", "A\u0308"]


def wf_rows():
    rows = []
    for src in WF_SOURCES:
        for tp in fixture.INVENTORY:
            rows.append([tp, src, R.write_form(tp, src, fixture.INVENTORY), R.write_markdown_form(tp, src, fixture.INVENTORY)])
    return rows


def wf_notes():
    """One note per checked source folder holding every written form (wiki and Markdown) to every file."""
    notes = []
    paths = [((R.dirname(s) + "/") if R.dirname(s) else "") + "zz-wf-check.md" for s in WF_SOURCES]
    for src in WF_SOURCES:
        folder = R.dirname(src)
        path = (folder + "/" if folder else "") + "zz-wf-check.md"
        inv = sorted(fixture.INVENTORY + paths)
        lines = []
        for tp in fixture.INVENTORY:
            lines.append("[[%s]]" % R.write_form(tp, path, inv))
            lines.append("[m](%s)" % R.write_markdown_form(tp, path, inv))
        notes.append([path, "\n\n".join(lines) + "\n"])
    return notes


def capture(version, port=9561):
    vault = harness.SCRATCH / f"vault-links-{version}"
    harness.trash(vault)
    fixture.build(vault)
    direct, keys = [], set()
    for s, l, g in fixture.CASES:
        p = R.parse_link(l)
        if p.get("not_a_link"):
            continue
        rawlp = l.strip("![]") if p["kind"] == "wiki" else p["path"]
        direct.append([s, p["path"], rawlp.split("|")[0].split("#")[0]])
        keys.add(R._lookup(p["path"], fixture.INVENTORY)[1])
    inst = harness.Instance(vault, version, port)
    with inst as o:
        res = {"version": version, "status": inst.status, "captured": time.strftime("%Y-%m-%dT%H:%M:%S")}
        res["cases"] = o.js(JS_CASES % json.dumps({"sources": fixture.SOURCES, "direct": direct, "lookup_keys": sorted(keys)},
                                                 ensure_ascii=False))
        res["case_table"] = o.js(JS_CASE_TABLE % json.dumps(CTX, ensure_ascii=False), timeout=300)
        res["write"] = o.js(JS_WRITE % json.dumps({"rows": wf_rows()}, ensure_ascii=False), timeout=300)
        res["write_notes"] = o.js(JS_WRITE_NOTES % json.dumps(wf_notes(), ensure_ascii=False), timeout=120)
        obs_notes = [[((R.dirname(x) + "/") if R.dirname(x) else "") + "zz-obs-check.md", fixture.INVENTORY] for x in WF_SOURCES]
        res["obs_notes"] = o.js(JS_OBS_NOTES % json.dumps(obs_notes, ensure_ascii=False), timeout=120)
        res["runtime_tie"] = o.js(JS_RUNTIME_TIE)
        res["app"] = o.js("return {version: require('electron').ipcRenderer.sendSync('version'), ua: navigator.userAgent}")
    out = RAW / f"obsidian-{version}.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=0))
    print("wrote", out, "cases", len(direct))


def restarts(n=3, port=9561):
    """Fresh launches of the same vault: is Obsidian's internal order (the tie-breaker) stable?"""
    keys = ["d1.md", "d5.md", "d6.md", "n6.md"]
    out = []
    for v in ["1.14.4", "1.15.1"]:
        vault = harness.SCRATCH / f"vault-restart-{v}"
        harness.trash(vault)
        fixture.build(vault)
        for i in range(n):
            with harness.Instance(vault, v, port) as o:
                out.append({"version": v, "launch": i, **o.js(
                    "const mc = app.metadataCache; const k = %s; const lookup = {};"
                    "for (const x of k) lookup[x] = mc.uniqueFileLookup.get(x).map(f => f.path);"
                    "return {lookup, files: app.vault.getFiles().map(f => f.path)};" % json.dumps(keys))})
    (RAW / "restarts.json").write_text(json.dumps(out, ensure_ascii=False, indent=0))
    print("wrote restarts.json", len(out))


if __name__ == "__main__":
    if sys.argv[1:2] == ["restarts"]:
        restarts()
    else:
        for v in sys.argv[1:] or ["1.14.4", "1.15.1"]:
            capture(v)
