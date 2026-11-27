#!/usr/bin/env python3 -B
"""Rule 5 (disable / re-enable / uninstall). Counts pk-contract's tagged event handlers on vault, metadataCache
and workspace, its interval (window.__pkBeat), its Web Worker (window.__pkWorkerMsgs), its explorer styling and
commands, and its proposals/drafts on disk, across 5 disable/enable cycles and an uninstall."""
import time

import h

PROBE = r"""
const count = (ev) => { let n = 0; for (const arr of Object.values(ev._ || {})) for (const r of arr) if (r.fn && r.fn.__pk) n++; return n; };
const b0 = window.__pkBeat || 0, w0 = window.__pkWorkerMsgs || 0;
await new Promise(r => setTimeout(r, 1200));
const ls = async (d) => (await app.vault.adapter.exists(d)) ? (await app.vault.adapter.list(d)).files.length : null;
return {loaded: !!app.plugins.plugins['pk-contract'], enabled: app.plugins.enabledPlugins.has('pk-contract'),
  handlers: {vault: count(app.vault), metadataCache: count(app.metadataCache), workspace: count(app.workspace)},
  interval_ticks_1200ms: (window.__pkBeat || 0) - b0, worker_msgs_1200ms: (window.__pkWorkerMsgs || 0) - w0,
  style_elements: document.querySelectorAll('#pk-contract-style').length, body_class: document.body.classList.contains('pk-contract-hide-system'),
  commands: Object.keys(app.commands.commands).filter(c => c.startsWith('pk-contract:')).length,
  proposals: await ls('.plainkeep/proposals'), drafts: await ls('.plainkeep/drafts'),
  log_bytes: (await app.vault.adapter.exists('.plainkeep/pk-contract/log.jsonl')) ? (await app.vault.adapter.stat('.plainkeep/pk-contract/log.jsonl')).size : null,
  plugin_dir: await app.vault.adapter.exists('.obsidian/plugins/pk-contract/main.js')};
"""

TOUCH = r"""await app.vault.adapter.append('notes/gamma.md', '\nlifecycle touch ' + Date.now() + '\n'); await new Promise(r => setTimeout(r, 1500)); return 1"""


def main():
    o = h.obs()
    steps = [("enabled-initial", o.js(PROBE))]
    for c in range(5):
        o.js("await app.plugins.disablePlugin('pk-contract'); return 1")
        o.js(TOUCH)
        steps.append((f"disabled-{c}", o.js(PROBE)))
        o.js("await app.plugins.enablePlugin('pk-contract'); await new Promise(r => setTimeout(r, 1500)); return 1")
        steps.append((f"enabled-{c}", o.js(PROBE)))
    o.js(TOUCH)
    steps.append(("enabled-after-touch", o.js(PROBE)))
    o.js("await app.plugins.uninstallPlugin('pk-contract'); return 1")
    o.js(TOUCH)
    steps.append(("uninstalled", o.js(PROBE)))
    for k, v in steps:
        print(k, v, flush=True)
    h.save("t5_lifecycle", [{"step": k, **v} for k, v in steps])


if __name__ == "__main__":
    main()
