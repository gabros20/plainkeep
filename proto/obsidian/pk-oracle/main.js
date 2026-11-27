// pk-oracle: test-only plugin. Plain JS, no build step.
// Writes JSON to <vault>/.pk/oracle/ (a dot-folder: Obsidian does not index it).
//   - on load, once metadataCache fires 'resolved': out/onload.json (full metadata snapshot)
//   - polls .pk/oracle/jobs/*.js : each file is the body of an async function(app, obsidian, plugin);
//     its return value is written to out/<name>.json, and the job file is moved to done/
//   - commands: "PK Oracle: dump metadata" (out/gui-dump.json), "PK Oracle: run pending jobs"
const obsidian = require('obsidian');
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
const DIR = '.pk/oracle';

function typeOf(v) {
  if (v === null) return 'null';
  if (Array.isArray(v)) return 'array';
  return typeof v;
}

module.exports = class PkOracle extends obsidian.Plugin {
  async onload() {
    this.busy = false;
    const a = this.app.vault.adapter;
    for (const d of ['.pk', DIR, DIR + '/jobs', DIR + '/out', DIR + '/done']) {
      if (!(await a.exists(d))) await a.mkdir(d);
    }
    this.addCommand({ id: 'dump', name: 'Dump metadata', callback: () => this.writeOut('gui-dump', this.snapshot()) });
    this.addCommand({ id: 'run-jobs', name: 'Run pending jobs', callback: () => this.poll() });
    this.registerInterval(window.setInterval(() => this.poll(), 600));
    this.app.workspace.onLayoutReady(() => {
      const go = async () => {
        await this.writeOut('onload', { ...this.snapshot(), note: 'written on layout-ready + resolved' });
      };
      if (this.app.metadataCache.resolvedLinks && Object.keys(this.app.metadataCache.resolvedLinks).length) setTimeout(go, 1500);
      else this.registerEvent(this.app.metadataCache.on('resolved', () => setTimeout(go, 1500)));
    });
    await this.writeOut('loaded', { ok: true, version: obsidian.apiVersion, appVersion: (this.app.appVersion || null), time: Date.now() });
  }

  async writeOut(name, data) {
    const a = this.app.vault.adapter;
    for (const d of ['.pk', DIR, DIR + '/out', DIR + '/done']) if (!(await a.exists(d))) await a.mkdir(d);
    await a.write(`${DIR}/out/${name}.json`, JSON.stringify(data, null, 1));
  }

  async poll() {
    if (this.busy) return;
    const a = this.app.vault.adapter;
    let listing;
    try { listing = await a.list(DIR + '/jobs'); } catch (e) { return; }
    const jobs = listing.files.filter((f) => f.endsWith('.js')).sort();
    if (!jobs.length) return;
    this.busy = true;
    try {
      for (const f of jobs) {
        const name = f.split('/').pop().replace(/\.js$/, '');
        const code = await a.read(f);
        const dst = `${DIR}/done/${name}.js`;
        if (await a.exists(dst)) await a.remove(dst);
        await a.rename(f, dst);
        let res;
        try {
          const fn = new AsyncFunction('app', 'obsidian', 'plugin', code);
          res = { ok: true, result: await fn(this.app, obsidian, this) };
        } catch (e) {
          res = { ok: false, error: String(e && e.stack || e) };
        }
        await this.writeOut(name, res);
      }
    } finally { this.busy = false; }
  }

  // everything Obsidian knows about the vault's files and links
  snapshot() {
    const app = this.app, mc = app.metadataCache, v = app.vault;
    const files = v.getFiles().map((f) => f.path).sort();
    const caches = {};
    for (const f of v.getFiles()) {
      const c = mc.getFileCache(f);
      if (!c) { if (f.extension === 'md') caches[f.path] = null; continue; }
      const fm = c.frontmatter || null;
      const fmTypes = {};
      if (fm) for (const k of Object.keys(fm)) fmTypes[k] = [typeOf(fm[k]), String(fm[k])];
      const lk = (l) => ({ link: l.link, original: l.original, displayText: l.displayText });
      caches[f.path] = {
        frontmatter: fm, fmTypes,
        links: (c.links || []).map(lk), embeds: (c.embeds || []).map(lk),
        frontmatterLinks: (c.frontmatterLinks || []).map((l) => ({ key: l.key, link: l.link, original: l.original })),
        tags: (c.tags || []).map((t) => t.tag), headings: (c.headings || []).map((h) => h.heading),
        blocks: Object.keys(c.blocks || {}),
      };
    }
    const backlinks = {};
    for (const f of v.getFiles()) {
      try {
        const b = mc.getBacklinksForFile ? mc.getBacklinksForFile(f) : null;
        if (!b) continue;
        const d = b.data instanceof Map ? Object.fromEntries(b.data) : (b.data || {});
        backlinks[f.path] = Object.keys(d).sort();
      } catch (e) { backlinks[f.path] = 'ERR ' + e; }
    }
    return {
      apiVersion: obsidian.apiVersion, files,
      hasGetBacklinksForFile: typeof mc.getBacklinksForFile,
      resolvedLinks: mc.resolvedLinks, unresolvedLinks: mc.unresolvedLinks, caches, backlinks,
    };
  }
};
