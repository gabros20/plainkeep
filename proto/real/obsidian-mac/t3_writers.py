#!/usr/bin/env python3 -B
"""Rule 3 (external writers). Each writer touches its own record under writers/; disk is read before and after
and the change is classified with the kit reader (presentation-only = same PKF content hash), next to what
pk-contract's own listener classified and whether it raised a diagnostic or enrolled a fresh id.

  props-1..3      the Properties panel, driven by real key events (text, number, list)
  processfm-1     app.fileManager.processFrontMatter (the API behind Properties and Bases)
  bases-1..2      a Bases table cell edit (real key events into the cell editor)
  linter-1..3     Linter 1.35.0 lint-on-save, three rule profiles (typical / yaml-escape+timestamp / every rule on)
  tpl-insert-1    Templater 2.27.0: append a snippet, then a template that has its own header
  templater-new   Templater: three new notes from one template that carries an id
  dataview-1      Dataview 0.5.68: render DQL, DataviewJS and inline queries; nothing may be written
"""
import time

import h

READ = "return await app.vault.adapter.read(%r)"
PKLOG = "return app.plugins.plugins['pk-contract'].events.filter(e => e.t >= %d && (e.path === %r || %r === '*'))"
OPEN = r"""
const L = app.workspace.getLeaf(false);
for (const l of app.workspace.getLeavesOfType('markdown')) if (l !== L) l.detach();
const f = app.vault.getAbstractFileByPath(%r);
await L.openFile(f, {state: {mode: %r}}); app.workspace.setActiveLeaf(L, {focus: true});
await new Promise(r => setTimeout(r, 800)); window.__L = L; return 1;
"""


def now_ms(o):
    return o.js("return Date.now()")


def run_case(o, name, path, act, notes=""):
    before = o.js(READ % path)
    t0 = now_ms(o)
    info = act()
    time.sleep(3.5)
    after = o.js(READ % path)
    ev = o.js(PKLOG % (t0, path, path))
    ids = o.js(r"""const m = {}; for (const f of app.vault.getMarkdownFiles()) { const c = app.metadataCache.getFileCache(f);
                  const id = c && c.frontmatter && c.frontmatter.id; if (id) (m[id] = m[id] || []).push(f.path); } return m""")
    dup = {i for i, ps in ids.items() if len(ps) > 1}
    r = {"case": name, "path": path, "notes": notes, "act": info, "classes": h.classify(before, after, dup),
         "pk_events": ev, "before": before, "after": after}
    print(name, r["classes"], [(e["kind"], e.get("classes")) for e in ev if e["kind"] in ("modify", "diagnostic", "enrolled")], flush=True)
    return r


def props_text(o, path, key, value):
    o.js(OPEN % (path, "source"))
    o.js(f"""const el = window.__L.view.containerEl.querySelector('.metadata-property[data-property-key="{key}"] .metadata-property-value [contenteditable], .metadata-property[data-property-key="{key}"] .metadata-property-value input');
             el.focus(); if (el.select) el.select(); else document.getSelection().selectAllChildren(el); return el.outerHTML.slice(0, 200)""")
    o.type(value)
    o.key("\n")
    o.js("document.activeElement && document.activeElement.blur(); return 1")
    return {"key": key, "value": value}


def props_list_add(o, path, key, value):
    o.js(OPEN % (path, "source"))
    o.js(f"""const el = window.__L.view.containerEl.querySelector('.metadata-property[data-property-key="{key}"] .multi-select-input');
             el.focus(); return el.outerHTML.slice(0, 200)""")
    o.type(value)
    o.key("\n")
    o.js("document.activeElement && document.activeElement.blur(); return 1")
    return {"key": key, "added": value}


LINTER_PROFILES = {
    "typical": ["format-yaml-array", "yaml-key-sort", "trailing-spaces", "consecutive-blank-lines", "heading-blank-lines",
                "line-break-at-document-end", "capitalize-headings", "add-blank-line-after-yaml"],
    "yaml-escape-timestamp": ["yaml-timestamp", "escape-yaml-special-characters", "force-yaml-escape", "format-tags-in-yaml",
                              "dedupe-yaml-array-values", "sort-yaml-array-values"],
    "every-rule": "*",
}


def linter(o, path, profile):
    rules = LINTER_PROFILES[profile]
    o.js(f"""const L = app.plugins.plugins['obsidian-linter']; L.settings.lintOnSave = true;
             for (const [k, v] of Object.entries(L.settings.ruleConfigs)) v.enabled = {'true' if rules == '*' else 'false'} || {list(rules) if rules != '*' else []}.includes(k);
             await L.saveSettings(); return Object.entries(L.settings.ruleConfigs).filter(([k, v]) => v.enabled).length""")
    o.js(OPEN % (path, "source"))
    o.js("const ed = window.__L.view.editor; ed.setCursor({line: ed.lineCount() - 1, ch: ed.getLine(ed.lineCount() - 1).length}); ed.focus(); return 1")
    o.type(" x")
    o.key("s", modifiers=4)          # Cmd+S: Obsidian's save command, which Linter hooks for lint-on-save
    time.sleep(1.5)
    n = o.js("return window.__L.view.editor.getValue().length")
    return {"profile": profile, "rules": rules, "editor_len": n}


def reset(o):
    import make_vault
    o.js("for (const f of app.vault.getFiles().filter(f => /^writers\\/from-tpl/.test(f.path))) await app.vault.delete(f); return 1")
    for nm in make_vault.WRITERS:
        make_vault.writer_rec(h.VAULT, nm)
    time.sleep(3)


def main():
    o = h.obs()
    reset(o)
    out = []
    # --- Properties panel (real key events)
    out.append(run_case(o, "properties-text", "writers/props-1.md", lambda: props_text(o, "writers/props-1.md", "status", "closed")))
    out.append(run_case(o, "properties-number", "writers/props-2.md", lambda: props_text(o, "writers/props-2.md", "price", "13.75")))
    out.append(run_case(o, "properties-list", "writers/props-3.md", lambda: props_list_add(o, "writers/props-3.md", "tags", "gamma")))
    out.append(run_case(o, "processFrontMatter", "writers/processfm-1.md", lambda: o.js(
        "await app.fileManager.processFrontMatter(app.vault.getAbstractFileByPath('writers/processfm-1.md'), fm => { fm.status = 'closed'; }); return 1")))
    # --- Bases cell edit
    import t3_bases
    out += t3_bases.run(o, run_case)
    # --- Linter
    for i, prof in enumerate(LINTER_PROFILES, 1):
        p = f"writers/linter-{i}.md"
        out.append(run_case(o, f"linter-{prof}", p, lambda p=p, prof=prof: linter(o, p, prof)))
    o.js("const L = app.plugins.plugins['obsidian-linter']; L.settings.lintOnSave = false; await L.saveSettings(); return 1")
    # --- Templater: insert into an existing note
    def tpl_insert(tpl):
        o.js(OPEN % ("writers/tpl-insert-1.md", "source"))
        o.js("const ed = window.__L.view.editor; ed.setCursor({line: ed.lineCount() - 1, ch: 0}); ed.focus(); return 1")
        return o.js(f"""const T = app.plugins.plugins['templater-obsidian'].templater;
                        await T.append_template_to_active_file(app.vault.getAbstractFileByPath({tpl!r})); await new Promise(r => setTimeout(r, 800));
                        await window.__L.view.save(); return 1""")
    out.append(run_case(o, "templater-insert-snippet", "writers/tpl-insert-1.md", lambda: tpl_insert("templates/tpl-snippet.md")))
    out.append(run_case(o, "templater-insert-header-template", "writers/tpl-insert-1.md", lambda: tpl_insert("templates/tpl-with-header.md")))
    # --- Templater: new notes from a template that carries an id
    t0 = now_ms(o)
    made = o.js(r"""const T = app.plugins.plugins['templater-obsidian'].templater; const tf = app.vault.getAbstractFileByPath('templates/tpl-note.md');
                    const folder = app.vault.getAbstractFileByPath('writers') ; const out = [];
                    for (const n of ['from-tpl-1', 'from-tpl-2', 'from-tpl-3']) { const f = await T.create_new_note_from_template(tf, folder, n, false); out.push(f && f.path); await new Promise(r => setTimeout(r, 1500)); }
                    return out""", timeout=60)
    time.sleep(4)
    newfiles = {p: o.js(READ % p) for p in made if p}
    ev = o.js(PKLOG % (t0, "*", "*"))
    tpl_ids = {p: (h.header_dict(t) or {}).get("id") for p, t in newfiles.items()}
    out.append({"case": "templater-new-notes", "made": made, "ids": tpl_ids, "texts": newfiles,
                "template_id": "pk_template000000000001",
                "enrolled": [e for e in ev if e["kind"] == "enrolled"], "pk_events": [e for e in ev if e.get("path") in newfiles]})
    print("templater-new", tpl_ids, flush=True)
    # --- Dataview: read-only
    t0 = now_ms(o)
    snap = o.js(r"const o = {}; for (const f of app.vault.getFiles()) if (!f.path.startsWith('dirty/')) o[f.path] = f.stat.mtime; return o")
    o.js(OPEN % ("writers/dv.md", "preview"))
    time.sleep(2)
    rendered = o.js("return window.__L.view.containerEl.querySelectorAll('.dataview, .block-language-dataview, .block-language-dataviewjs').length")
    o.js(OPEN % ("writers/dv.md", "source"))   # live preview renders the queries too
    time.sleep(4)
    dv_api = o.js("const dv = app.plugins.plugins.dataview.api; return dv.pages('\"writers\"').length")
    snap2 = o.js(r"const o = {}; for (const f of app.vault.getFiles()) if (!f.path.startsWith('dirty/')) o[f.path] = f.stat.mtime; return o")
    ev = o.js(PKLOG % (t0, "*", "*"))
    out.append({"case": "dataview-read-only", "rendered_blocks": rendered, "api_pages": dv_api,
                "files_with_new_mtime": [p for p in snap2 if snap.get(p) != snap2[p]],
                "modify_events": [e for e in ev if e["kind"] in ("modify", "create", "delete")]})
    print("dataview", out[-1]["rendered_blocks"], out[-1]["files_with_new_mtime"], len(out[-1]["modify_events"]), flush=True)
    h.save("t3_writers", out)


if __name__ == "__main__":
    main()
