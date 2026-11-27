#!/usr/bin/env python3 -B
"""Rule 6/7 (hiding plainkeep/). Hide is a CSS-only, reversible preference with a reveal command; Excluded files
(userIgnoreFilters) only after the consent modal; and what Excluded files changes in search, the graph, the
quick switcher, link suggestions, the metadata cache and backlinks."""
import time

import h

STATE = r"""
const el = document.querySelector('.nav-folder-title[data-path="plainkeep"]');
const folder = el && el.closest('.nav-folder');
return {explorer_open: app.workspace.getLeavesOfType('file-explorer').length, folder_row: !!el,
        folder_displayed: folder ? getComputedStyle(folder).display !== 'none' : null,
        style_elements: document.querySelectorAll('#pk-contract-style').length, body_class: document.body.classList.contains('pk-contract-hide-system'),
        in_vault: !!app.vault.getAbstractFileByPath('plainkeep/vault.md'), filters: app.vault.getConfig('userIgnoreFilters'),
        app_json: await app.vault.adapter.read('.obsidian/app.json'), settings: await app.plugins.plugins['pk-contract'].loadData()};
"""

PROBE = r"""
const sleep = ms => new Promise(r => setTimeout(r, ms));
const res = {};
// global search
app.internalPlugins.getPluginById('global-search').instance.openGlobalSearch('zebracornsys');
await sleep(2500);
const sv = app.workspace.getLeavesOfType('search')[0].view;
res.search_sys = [...sv.dom.resultDomLookup.keys()].map(f => f.path).sort();
app.internalPlugins.getPluginById('global-search').instance.openGlobalSearch('zebracornout');
await sleep(2500);
res.search_out = [...sv.dom.resultDomLookup.keys()].map(f => f.path).sort();
// quick switcher
app.commands.executeCommandById('switcher:open'); await sleep(500);
const inp = document.querySelector('.prompt .prompt-input'); inp.value = 'vault'; inp.dispatchEvent(new Event('input')); await sleep(800);
res.switcher_vault = [...document.querySelectorAll('.prompt .suggestion-item')].map(e => e.innerText.replace(/\s+/g, ' ').trim()).slice(0, 12);
inp.value = 'zebracorn note contract'; inp.value = 'note'; inp.dispatchEvent(new Event('input')); await sleep(800);
res.switcher_note = [...document.querySelectorAll('.prompt .suggestion-item')].map(e => e.innerText.replace(/\s+/g, ' ').trim()).slice(0, 12);
document.querySelector('.prompt').closest('.modal-container').querySelector('.modal-bg')?.click();
for (const m of document.querySelectorAll('.modal-container')) m.remove();
await sleep(300);
// graph
for (const l of app.workspace.getLeavesOfType('graph')) l.detach();
app.commands.executeCommandById('graph:open'); await sleep(3500);
const gl = app.workspace.getLeavesOfType('graph')[0];
const nodes = gl ? gl.view.renderer.nodes.map(n => n.id) : null;
res.graph_nodes_total = nodes && nodes.length;
res.graph_has_plainkeep = nodes && nodes.filter(n => n.startsWith('plainkeep/'));
gl && gl.detach();
// metadata cache and backlinks
const mc = app.metadataCache;
res.resolved_probe = mc.resolvedLinks['probe/links-in.md'];
res.unresolved_probe = mc.unresolvedLinks['probe/links-in.md'];
const bl = mc.getBacklinksForFile(app.vault.getAbstractFileByPath('plainkeep/vault.md'));
res.backlinks_vault = [...(bl.data instanceof Map ? bl.data.keys() : Object.keys(bl.data))].sort();
res.dest_vault = (mc.getFirstLinkpathDest('vault', 'probe/links-in.md') || {}).path || null;
res.files_listed = app.vault.getFiles().filter(f => f.path.startsWith('plainkeep/')).map(f => f.path);
res.isUserIgnored = app.metadataCache.isUserIgnored ? app.metadataCache.isUserIgnored('plainkeep/vault.md') : 'n/a';
return res;
"""


def link_suggest(o):
    o.js(r"""for (const l of app.workspace.getLeavesOfType('markdown')) l.detach();
             const L = app.workspace.getLeaf(false); await L.openFile(app.vault.getAbstractFileByPath('probe/links-in.md'), {state: {mode: 'source'}});
             app.workspace.setActiveLeaf(L, {focus: true}); await new Promise(r => setTimeout(r, 600));
             window.__L = L; window.__orig = await app.vault.read(L.view.file);
             const ed = L.view.editor; ed.setCursor({line: ed.lineCount() - 1, ch: ed.getLine(ed.lineCount() - 1).length}); ed.focus(); return 1""")
    o.key("\n")
    o.type("[[vau")
    time.sleep(1.2)
    sug = o.js(r"""return [...document.querySelectorAll('.suggestion-container .suggestion-item')].map(e => e.innerText.replace(/\s+/g, ' ').trim()).slice(0, 10)""")
    o.key("Escape")
    o.js(r"""const L = window.__L; L.view.editor.setValue(window.__orig); await L.view.save(); L.detach(); return 1""")
    return sug


def main():
    o = h.obs()
    out = {}
    o.js("app.commands.executeCommandById('file-explorer:open'); await new Promise(r => setTimeout(r, 800)); return 1")
    out["initial"] = o.js(STATE)
    o.js("app.commands.executeCommandById('pk-contract:reveal-system'); await new Promise(r => setTimeout(r, 500)); return 1")
    out["after_reveal"] = o.js(STATE)
    o.js("app.commands.executeCommandById('pk-contract:hide-system'); await new Promise(r => setTimeout(r, 500)); return 1")
    out["after_hide"] = o.js(STATE)
    # hiding with no explorer open: the preference applies, nothing else is touched
    o.js("for (const l of app.workspace.getLeavesOfType('file-explorer')) l.detach(); await app.plugins.plugins['pk-contract'].setHidden(true); return 1")
    out["hide_without_explorer"] = o.js(STATE)
    o.js("app.commands.executeCommandById('file-explorer:open'); await new Promise(r => setTimeout(r, 800)); return 1")
    out["explorer_reopened"] = o.js(STATE)
    # a hiding failure: the explorer's DOM no longer matches our selector -> the folder stays visible
    o.js("document.querySelector('.nav-folder-title[data-path=\"plainkeep\"]').setAttribute('data-path', 'plainkeep-x'); return 1")
    out["selector_mismatch"] = o.js(STATE.replace('[data-path="plainkeep"]', '[data-path="plainkeep-x"]'))
    o.js("document.querySelector('.nav-folder-title[data-path=\"plainkeep-x\"]').setAttribute('data-path', 'plainkeep'); return 1")
    # search & co before exclusion
    out["probe_before"] = o.js(PROBE, timeout=60)
    out["suggest_before"] = link_suggest(o)
    # consent: cancel, then accept
    o.js("app.commands.executeCommandById('pk-contract:exclude-system'); await new Promise(r => setTimeout(r, 600)); document.querySelector('.pk-consent-no').click(); await new Promise(r => setTimeout(r, 600)); return 1")
    out["after_cancel"] = o.js(STATE)
    o.js("app.commands.executeCommandById('pk-contract:exclude-system'); await new Promise(r => setTimeout(r, 600)); document.querySelector('.pk-consent-yes').click(); await new Promise(r => setTimeout(r, 1500)); return 1")
    out["after_consent"] = o.js(STATE)
    out["probe_excluded"] = o.js(PROBE, timeout=60)
    out["suggest_excluded"] = link_suggest(o)
    o.js("app.commands.executeCommandById('pk-contract:unexclude-system'); await new Promise(r => setTimeout(r, 1500)); return 1")
    out["after_unexclude"] = o.js(STATE)
    out["probe_restored"] = o.js(PROBE, timeout=60)
    for k, v in out.items():
        if isinstance(v, dict):
            print(k, {kk: vv for kk, vv in v.items() if kk not in ("app_json",)}, flush=True)
        else:
            print(k, v, flush=True)
    h.save("t6_hide_exclude", out)


if __name__ == "__main__":
    main()
