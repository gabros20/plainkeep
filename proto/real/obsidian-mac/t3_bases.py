"""Bases cell edits for t3_writers.py: real key events into a Bases table cell (text cell, then number cell)."""
import time

OPEN_BASE = r"""
const L = app.workspace.getLeaf(false); await L.openFile(app.vault.getAbstractFileByPath('writers/table.base'));
await new Promise(r => setTimeout(r, 2500)); window.__B = L; return 1;
"""

FOCUS = r"""
const row = [...window.__B.view.containerEl.querySelectorAll('.bases-tr')].find(r => r.querySelector('[data-href="%s"]'));
const el = row.querySelector('.bases-td[data-property="note.%s"] [contenteditable], .bases-td[data-property="note.%s"] input');
el.focus(); if (el.select) el.select(); else document.getSelection().selectAllChildren(el);
return {tag: el.tagName, value: el.value === undefined ? el.textContent : el.value};
"""


def edit(o, path, prop, value):
    o.js(OPEN_BASE)
    info = o.js(FOCUS % (path, prop, prop))
    o.type(value)
    o.key("\n")
    o.js("document.activeElement && document.activeElement.blur(); return 1")
    time.sleep(0.5)
    return {"prop": prop, "typed": value, "cell_before": info}


def run(o, run_case):
    return [run_case(o, "bases-cell-text", "writers/bases-1.md", lambda: edit(o, "writers/bases-1.md", "status", "closed")),
            run_case(o, "bases-cell-number", "writers/bases-2.md", lambda: edit(o, "writers/bases-2.md", "count", "4"))]
