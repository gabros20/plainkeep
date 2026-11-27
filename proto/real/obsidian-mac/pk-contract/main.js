// pk-contract: test-only plugin. Plain JS, no build step.
// Implements the Core r8 §9 safety contract rules and records what real Obsidian does under them.
// Device-only state lives in <vault>/.plainkeep/ (a dot folder: Obsidian does not index it):
//   .plainkeep/pk-contract/log.jsonl   event log (append-only)
//   .plainkeep/proposals/*.json        rename leftovers and other proposals (kept across unload/uninstall)
//   .plainkeep/drafts/*.md             refused changes kept as siblings (kept across unload/uninstall)
// The harness drives it through `app.plugins.plugins['pk-contract']` over CDP (see ../cdp.py).
'use strict';
const obsidian = require('obsidian');
const crypto = require('crypto');

// ------------------------------------------------------------------ PKF header codec (from proto/kernel/codec.mjs)
// Used only for the plugin's own diagnostics; the harness re-derives every verdict with the R20 kit reader.
const FIRST = ['type', 'id', 'title', 'kind', 'status'];
const KEY = /^[A-Za-z_][A-Za-z0-9_-]*$/;
const NUMBER = /^-?(0|[1-9][0-9]*)(\.[0-9]+)?$/;
const trim = (s) => s.replace(/^[ \t]+|[ \t]+$/g, '');
class CodecError extends Error {}
class Num { constructor(t) { this.t = canonNumber(t); } }
function canonNumber(text) {
  const neg = text.startsWith('-'); const t = neg ? text.slice(1) : text;
  let [whole, frac = ''] = t.split('.'); frac = frac.replace(/0+$/, '');
  const out = whole + (frac ? '.' + frac : '');
  return out === '0' ? '0' : (neg ? '-' + out : out);
}
function scalar(raw) {
  let s = trim(raw);
  if (s.startsWith('"')) {
    let end = -1;
    for (let i = 1; i < s.length; i++) { if (s[i] === '\\') { i++; continue; } if (s[i] === '"') { end = i + 1; break; } }
    if (end < 0) throw new CodecError('unterminated string');
    return JSON.parse(s.slice(0, end));
  }
  if (s.startsWith("'")) {
    const m = s.match(/^'((?:[^']|'')*)'[ \t]*(#[\s\S]*)?$/);
    if (!m) throw new CodecError('bad single-quoted string');
    return m[1].replaceAll("''", "'");
  }
  if (s.includes(' #')) s = s.split(' #')[0].replace(/[ \t]+$/, '');
  if (s.startsWith('[[') && s.endsWith(']]') && !s.includes(',')) return s;
  if (['', '~', 'null', 'Null', 'NULL'].includes(s)) return null;
  if (['true', 'True', 'TRUE'].includes(s)) return true;
  if (['false', 'False', 'FALSE'].includes(s)) return false;
  if (NUMBER.test(s)) return new Num(s);
  return s;
}
function flowItems(inner) {
  const items = []; let cur = '', q = null;
  for (let i = 0; i < inner.length; i++) {
    const ch = inner[i];
    if (q === '"') { cur += ch; if (ch === '\\') cur += inner[++i]; else if (ch === '"') q = null; }
    else if (q === "'") { cur += ch; if (ch === "'") q = null; }
    else if (ch === '"' || ch === "'") { q = ch; cur += ch; }
    else if (ch === ',') { items.push(cur); cur = ''; }
    else cur += ch;
  }
  if (trim(cur) || items.length) items.push(cur);
  return items.map(scalar);
}
function parse(text) {
  text = text.replace(/^﻿/, '').replaceAll('\r\n', '\n');
  if (!text.startsWith('---\n')) throw new CodecError('no header');
  const lines = text.split('\n'); const end = lines.indexOf('---', 1);
  if (end < 0) throw new CodecError('header not closed');
  const header = new Map(); let key = null;
  for (const ln of lines.slice(1, end)) {
    if (!trim(ln) || trim(ln).startsWith('#')) continue;
    const item = ln.match(/^[ \t]*- ([\s\S]*)$/) || (ln.match(/^[ \t]*-$/) ? [ln, ''] : null);
    if (item) {
      if (key === null) throw new CodecError('stray list item');
      if (!Array.isArray(header.get(key))) header.set(key, []);
      header.get(key).push(scalar(item[1])); continue;
    }
    const i = ln.indexOf(':'); const k = i < 0 ? '' : ln.slice(0, i);
    if (i < 0 || !KEY.test(k)) throw new CodecError('bad key line: ' + ln);
    if (header.has(k)) throw new CodecError('duplicate key: ' + k);
    const rest = trim(ln.slice(i + 1));
    const bareLink = rest.startsWith('[[') && rest.endsWith(']]') && !rest.includes(',');
    if (rest.startsWith('[') && !bareLink) header.set(k, flowItems(rest.slice(1, -1)));
    else header.set(k, rest === '' ? null : scalar(rest));
    key = k;
  }
  return [header, lines.slice(end + 1).join('\n')];
}
const jv = (v) => Array.isArray(v) ? '[' + v.map(jv).join(',') + ']'
  : v === null ? 'null' : v === true ? 'true' : v === false ? 'false' : v instanceof Num ? 'n:' + v.t : JSON.stringify(v);
const vtype = (v) => Array.isArray(v) ? 'list' : v === null ? 'null' : v instanceof Num ? 'number' : typeof v;
function canonBody(body) {
  body = body.replaceAll('\r\n', '\n').replace(/^[ \t]*\n+/, '').replace(/\n+[ \t]*$/, '');
  return body.trim() ? body.replace(/^\n+/, '') + '\n' : '';
}
function contentHash(h, body) {
  const keys = [...FIRST.filter((k) => h.has(k)), ...[...h.keys()].filter((k) => !FIRST.includes(k)).sort()];
  const s = keys.map((k) => k + '=' + jv(h.get(k))).join('\n') + '\n--\n' + canonBody(body);
  return crypto.createHash('sha256').update(s, 'utf8').digest('hex');
}
const sha = (s) => crypto.createHash('sha256').update(s, 'utf8').digest('hex');

// ------------------------------------------------------------------ sections, anchors, seals (PKF §11, simplified)
function sections(body) {
  // [{level, heading, path:[...], start, end}] outside fenced code; text before first heading is path []
  const lines = body.split('\n'); const out = []; const stack = []; let fence = null;
  for (let i = 0; i < lines.length; i++) {
    const ln = lines[i];
    const f = ln.match(/^ {0,3}(`{3,}|~{3,})/);
    if (f) { if (!fence) fence = f[1][0]; else if (f[1][0] === fence) fence = null; continue; }
    if (fence) continue;
    const m = ln.match(/^ {0,3}(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$/);
    if (!m) continue;
    const level = m[1].length;
    while (stack.length && stack[stack.length - 1].level >= level) stack.pop();
    const s = { level, heading: m[2], line: i, path: [...stack.map((x) => x.heading), m[2]] };
    stack.push(s); out.push(s);
  }
  return { lines, heads: out };
}
function anchors(body) {
  const { lines, heads } = sections(body); const res = {};
  let fence = null;
  for (let i = 0; i < lines.length; i++) {
    const f = lines[i].match(/^ {0,3}(`{3,}|~{3,})/);
    if (f) { if (!fence) fence = f[1][0]; else if (f[1][0] === fence) fence = null; continue; }
    if (fence) continue;
    const m = lines[i].match(/(?:^|[ \t])\^([A-Za-z0-9-]+)[ \t]*$/);
    if (!m) continue;
    let owner = null; for (const h of heads) if (h.line < i) owner = h;
    res[m[1]] = { section: owner ? owner.path.join(' > ') : '', text: sha(lines[i].replace(/[ \t]*\^[A-Za-z0-9-]+[ \t]*$/, '').trim()).slice(0, 12) };
  }
  return res;
}
function sealText(body, name) {
  const { lines, heads } = sections(body);
  const h = heads.find((x) => x.heading.trim() === name);
  if (!h) return '\0absent';
  const next = heads.find((x) => x.line > h.line && x.level <= h.level);
  const sub = lines.slice(h.line + 1, next ? next.line : lines.length)
    .map((l) => l.replace(/[ \t]*\^[A-Za-z0-9-]+[ \t]*$/, '').replace(/[ \t]+$/, ''))
    .filter((l) => !/^\^[A-Za-z0-9-]+$/.test(l.trim()));
  return sub.join('\n').replace(/\n{3,}/g, '\n\n').trim();
}

// ------------------------------------------------------------------ the plugin
const DIR = '.plainkeep/pk-contract';
const PROPOSALS = '.plainkeep/proposals';
const DRAFTS = '.plainkeep/drafts';
const STYLE_ID = 'pk-contract-style';
const BODY_CLASS = 'pk-contract-hide-system';
const tag = (fn) => { fn.__pk = true; return fn; };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const now = () => performance.now();

const DEFAULTS = { hideSystem: true, excludeConsented: false };

class ConsentModal extends obsidian.Modal {
  constructor(app, onChoose) { super(app); this.onChoose = onChoose; this.chosen = false; }
  onOpen() {
    this.modalEl.addClass('pk-consent-modal');
    this.contentEl.createEl('h3', { text: 'Exclude plainkeep/ from Obsidian?' });
    this.contentEl.createEl('p', { text: 'Adding plainkeep/ to Excluded files also hides it from search, the graph, the quick switcher and link suggestions. You can undo this.' });
    const row = this.contentEl.createDiv();
    const yes = row.createEl('button', { text: 'Exclude', cls: 'mod-cta pk-consent-yes' });
    const no = row.createEl('button', { text: 'Cancel', cls: 'pk-consent-no' });
    yes.onclick = () => { this.chosen = true; this.close(); this.onChoose(true); };
    no.onclick = () => { this.chosen = true; this.close(); this.onChoose(false); };
  }
  onClose() { if (!this.chosen) this.onChoose(false); }
}

module.exports = class PkContract extends obsidian.Plugin {
  async onload() {
    this.t0 = Date.now();
    window.pkObsidian = obsidian;          // for the harness (require('obsidian') only resolves inside plugins)
    this.settings = Object.assign({}, DEFAULTS, (await this.loadData()) || {});
    this.events = [];           // in-memory event log (also appended to log.jsonl)
    this.texts = new Map();     // path -> last text seen (for classification)
    this.created = new Map();   // path -> ms timestamp of create event
    this.modCount = new Map();  // path -> number of modify events
    this.modLog = [];           // [{t, path}]
    this.changedLog = [];       // metadataCache 'changed' timestamps
    this.inbound = new Map();   // target path -> Set(source paths), from resolvedLinks
    this.ownWrites = new Map(); // path -> expected text of our own pending write
    this.pkRenaming = new Set();
    this.renameReports = [];
    this.enrolled = [];
    const a = this.app.vault.adapter;
    for (const d of ['.plainkeep', DIR, PROPOSALS, DRAFTS]) if (!(await a.exists(d))) await a.mkdir(d);

    // worker + interval (to prove they stop on unload)
    window.__pkBeat = window.__pkBeat || 0;
    this.registerInterval(window.setInterval(tag(() => { window.__pkBeat++; }), 200));
    const src = 'setInterval(() => postMessage(Date.now()), 200);';
    this.workerUrl = URL.createObjectURL(new Blob([src], { type: 'text/javascript' }));
    this.worker = new Worker(this.workerUrl);
    this.worker.onmessage = (e) => { window.__pkWorkerBeat = e.data; window.__pkWorkerMsgs = (window.__pkWorkerMsgs || 0) + 1; };

    const v = this.app.vault, mc = this.app.metadataCache;
    this.registerEvent(v.on('modify', tag((f) => this.onModify(f))));
    this.registerEvent(v.on('delete', tag((f) => this.log('delete', { path: f.path }))));
    this.registerEvent(v.on('rename', tag((f, old) => this.onRename(f, old))));
    this.registerEvent(mc.on('changed', tag((f) => { this.changedLog.push({ t: now(), path: f.path }); this.rebuildInbound(); })));
    this.registerEvent(mc.on('resolved', tag(() => this.rebuildInbound())));

    this.addCommand({ id: 'reveal-system', name: 'Reveal plainkeep/ in the file explorer', callback: () => this.setHidden(false) });
    this.addCommand({ id: 'hide-system', name: 'Hide plainkeep/ in the file explorer', callback: () => this.setHidden(true) });
    this.addCommand({ id: 'exclude-system', name: 'Add plainkeep/ to Excluded files (asks first)', callback: () => this.askExclude() });
    this.addCommand({ id: 'unexclude-system', name: 'Remove plainkeep/ from Excluded files', callback: () => this.setExcluded(false) });

    this.app.workspace.onLayoutReady(async () => {
      for (const f of v.getMarkdownFiles()) { try { this.texts.set(f.path, await v.cachedRead(f)); } catch (e) { /* */ } }
      this.rebuildInbound();
      // 'create' fires for every file while the vault loads, so it is registered only once the layout is ready
      this.registerEvent(v.on('create', tag((f) => this.onCreate(f))));
      this.applyHidden();
      this.ready = true;
      this.log('ready', { files: this.texts.size });
    });
    this.log('loaded', { apiVersion: obsidian.apiVersion });
  }

  onunload() {
    // registerEvent / registerInterval are released by Obsidian; the rest is ours to remove.
    try { this.worker && this.worker.terminate(); } catch (e) { /* */ }
    try { this.workerUrl && URL.revokeObjectURL(this.workerUrl); } catch (e) { /* */ }
    this.removeHiddenStyle();
    this.log('unloaded', {});
    // proposals and drafts in .plainkeep/ are deliberately left in place
  }

  // ---------------------------------------------------------------- logging
  log(kind, data) {
    const ev = Object.assign({ t: Date.now(), kind }, data);
    this.events.push(ev);
    this.app.vault.adapter.append(DIR + '/log.jsonl', JSON.stringify(ev) + '\n').catch(() => {});
    return ev;
  }

  // ---------------------------------------------------------------- index
  rebuildInbound() {
    const rl = this.app.metadataCache.resolvedLinks || {};
    const inv = new Map();
    for (const [src, tg] of Object.entries(rl)) for (const t of Object.keys(tg)) {
      if (!inv.has(t)) inv.set(t, new Set()); inv.get(t).add(src);
    }
    this.inbound = inv;
  }
  idOf(text) { try { const [h] = parse(text); const id = h.get('id'); return typeof id === 'string' ? id : null; } catch (e) { return null; } }
  idHolders(id, except) {
    const out = [];
    for (const [p, t] of this.texts) if (p !== except && this.idOf(t) === id) out.push(p);
    return out;
  }

  // ---------------------------------------------------------------- rule 1: one narrow Vault.process transform
  // expect(cur) -> bool : the precondition (the token). transform(cur) -> new text.
  // flush: first save every open editor of this file, so the precondition is checked against the text the
  // user sees. Without it Vault.process reads the DISK text and Obsidian 3-way-merges the result into a dirty
  // editor (measured: t1 process_conflict), so a precondition can pass on stale text.
  async narrowProcess(file, expect, transform, label, flush = false) {
    let outcome = 'refused', before = null, after = null;
    const t = now();
    let flushed = 0;
    if (flush) {
      const views = [];
      this.app.workspace.iterateAllLeaves((l) => { if (l.view instanceof obsidian.MarkdownView && l.view.file && l.view.file.path === file.path) views.push(l.view); });
      for (const vw of views) { await vw.save(); flushed++; }
    }
    await this.app.vault.process(file, (cur) => {
      before = cur;
      if (!expect(cur)) { after = cur; return cur; }
      after = transform(cur); outcome = 'applied';
      this.ownWrites.set(file.path, after);
      return after;
    });
    if (outcome === 'refused') {
      const draft = `${DRAFTS}/${Date.now()}-${file.basename}.md`;
      await this.app.vault.adapter.write(draft, transform(before));
      this.log('refused', { path: file.path, label, draft });
    } else this.log('applied', { path: file.path, label, ms: now() - t, flushed });
    return { outcome, before, after, flushed };
  }

  // ---------------------------------------------------------------- rule 3: external writers
  onCreate(f) {
    if (!(f instanceof obsidian.TFile)) return;
    this.created.set(f.path, Date.now());
    this.log('create', { path: f.path });
    if (f.extension === 'md') this.app.vault.cachedRead(f).then((t) => this.afterChange(f, t, true)).catch(() => {});
  }
  async onModify(f) {
    if (!(f instanceof obsidian.TFile)) return;
    this.modCount.set(f.path, (this.modCount.get(f.path) || 0) + 1);
    this.modLog.push({ t: now(), path: f.path });
    if (f.extension !== 'md') { this.log('modify', { path: f.path }); return; }
    let cur; try { cur = await this.app.vault.read(f); } catch (e) { return; }
    await this.afterChange(f, cur, false);
  }
  async afterChange(f, cur, isCreate) {
    const prev = this.texts.get(f.path);
    const own = this.ownWrites.get(f.path) === cur;
    if (own) this.ownWrites.delete(f.path);
    const cls = prev === undefined ? ['new'] : this.classify(f.path, prev, cur);
    this.texts.set(f.path, cur);
    const ev = this.log(isCreate ? 'create-text' : 'modify', { path: f.path, writer: own ? 'pk' : 'external', classes: cls });
    if (!own && cls.some((c) => /^(id-|property-coerced|anchor-|sealed-|unparseable)/.test(c))) this.log('diagnostic', { path: f.path, classes: cls, kept: 'incoming bytes' });
    await this.maybeEnroll(f, cur);
    return ev;
  }
  async maybeEnroll(f, cur) {
    // A new note (created in the last 30 s, outside templates/) whose id is missing-but-templated or
    // duplicates another file's id gets a fresh id: "templates get fresh ids when the note is enrolled".
    const c = this.created.get(f.path);
    if (!c || Date.now() - c > 30000 || f.path.startsWith('templates/')) return;
    const id = this.idOf(cur);
    if (!id) return;
    const holders = this.idHolders(id, f.path);
    if (!holders.length) return;
    const fresh = 'pk_' + crypto.randomBytes(10).toString('hex');
    const res = await this.narrowProcess(f, (t) => this.idOf(t) === id,
      (t) => t.replace(new RegExp('^id:[ \\t]*' + id.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '[ \\t]*$', 'm'), 'id: ' + fresh), 'enroll-fresh-id');
    this.enrolled.push({ path: f.path, old: id, fresh, holders, outcome: res.outcome });
    this.log('enrolled', { path: f.path, old: id, fresh, holders, outcome: res.outcome });
  }
  classify(path, prev, cur) {
    if (prev === cur) return ['unchanged-bytes'];
    let hp, bp, hc, bc;
    try { [hp, bp] = parse(prev); } catch (e) { return ['prev-unparseable']; }
    try { [hc, bc] = parse(cur); } catch (e) { return ['unparseable:' + e.message]; }
    if (contentHash(hp, bp) === contentHash(hc, bc)) return ['presentation-only'];
    const out = [];
    const idp = hp.get('id'), idc = hc.get('id');
    if (idp && !idc) out.push('id-removed');
    else if (idp && idc && jv(idp) !== jv(idc)) out.push('id-changed');
    if (typeof idc === 'string' && this.idHolders(idc, path).length) out.push('id-duplicated');
    for (const k of new Set([...hp.keys(), ...hc.keys()])) {
      if (k === 'id') continue;
      if (!hc.has(k)) { out.push('property-removed:' + k); continue; }
      if (!hp.has(k)) { out.push('property-added:' + k); continue; }
      const a = hp.get(k), b = hc.get(k);
      if (jv(a) === jv(b)) continue;
      const lossy = a instanceof Num && b instanceof Num && Number(a.t) === Number(b.t);
      if (vtype(a) !== vtype(b) || lossy) out.push('property-coerced:' + k + ':' + jv(a) + '->' + jv(b));
      else out.push('property-edited:' + k);
    }
    const ap = anchors(bp), ac = anchors(bc);
    for (const id of Object.keys(ap)) {
      if (!ac[id]) out.push('anchor-removed:' + id);
      else if (ac[id].section !== ap[id].section) out.push('anchor-moved:' + id);
      else if (ac[id].text !== ap[id].text) out.push('anchor-text-edited:' + id);
    }
    const sealed = hp.get('sealed');
    if (Array.isArray(sealed)) for (const s of sealed) {
      if (typeof s === 'string' && sealText(bp, s) !== sealText(bc, s)) out.push('sealed-changed:' + s);
    }
    if (canonBody(bp) !== canonBody(bc) && !out.some((c) => /^(anchor|sealed)/.test(c))) out.push('body-edited');
    return out.length ? out : ['content-changed'];
  }

  // ---------------------------------------------------------------- rule 2: rename ownership
  inboundOf(path) { return [...(this.inbound.get(path) || [])].sort(); }

  async waitSettled(newPath, oldPath, sources, timeout = 15000, quiet = 400) {
    const t0 = now(); let linkedAt = null;
    const mc = this.app.metadataCache;
    while (now() - t0 < timeout) {
      const ok = sources.every((s) => { const r = mc.resolvedLinks[s]; return r && r[newPath] && !r[oldPath]; });
      if (ok && linkedAt === null) linkedAt = now() - t0;
      const lastChange = Math.max(0, ...this.changedLog.map((c) => c.t), ...this.modLog.map((m) => m.t));
      if (ok && now() - lastChange > quiet) return { settled: true, links_updated_ms: Math.round(linkedAt), settled_ms: Math.round(now() - t0 - quiet) };
      await sleep(25);
    }
    return { settled: false, links_updated_ms: linkedAt === null ? null : Math.round(linkedAt), settled_ms: null };
  }

  async scanLeftovers(oldPath, newPath) {
    // what Obsidian's own rewrite does not cover: .base files, canvases, Excalidraw scenes.
    // Matches are exact names (a renamed `target-01-renamed` must not match `target-01`).
    const oldName = oldPath.split('/').pop().replace(/\.md$/, '');
    const esc = oldName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const wiki = new RegExp('\\[\\[(?:[^\\]|#\\n]*/)?' + esc + '(?=[\\]|#])');
    const quoted = new RegExp('"' + esc + '(\\.md)?"');
    const rest = [];
    for (const f of this.app.vault.getFiles()) {
      if (f.extension === 'base') {
        const t = await this.app.vault.read(f);
        if (quoted.test(t) || wiki.test(t)) rest.push({ path: f.path, kind: 'base', needle: oldName, lines: t.split('\n').filter((l) => quoted.test(l) || wiki.test(l)) });
      } else if (f.extension === 'canvas') {
        const t = await this.app.vault.read(f);
        if (t.includes('"' + oldPath + '"') || wiki.test(t)) rest.push({ path: f.path, kind: 'canvas', needle: oldName });
      } else if (f.extension === 'md' && f.path.endsWith('.excalidraw.md')) {
        const t = await this.app.vault.read(f);
        const te = (t.split('## Text Elements')[1] || '').split('%%')[0];
        if (wiki.test(te)) rest.push({ path: f.path, kind: 'excalidraw-text-elements', needle: oldName });
        if (wiki.test(te) || te.includes('[[' + newPath.split('/').pop().replace(/\.md$/, ''))) rest.push({ path: f.path, kind: 'excalidraw-scene-needs-reopen', needle: oldName });
      }
    }
    return rest;
  }

  async onRename(file, oldPath) {
    if (!(file instanceof obsidian.TFile)) return;
    if (this.pkRenaming.has(oldPath)) { this.log('rename-own', { from: oldPath, to: file.path }); return; }
    // An Obsidian-initiated rename: Obsidian owns the rewrite. Capture inbound first (our index is
    // still the pre-rename one at this point), let Obsidian rewrite, wait, verify, propose the rest.
    const t0 = Date.now();
    const sources = this.inboundOf(oldPath).filter((s) => s !== oldPath);
    const ids = {}; for (const s of sources) ids[s] = this.idOf(this.texts.get(s) || '');
    const modBefore = {}; for (const s of sources) modBefore[s] = this.modCount.get(s) || 0;
    if (this.texts.has(oldPath)) { this.texts.set(file.path, this.texts.get(oldPath)); this.texts.delete(oldPath); }
    this.log('rename-obsidian', { from: oldPath, to: file.path, captured: sources });
    const settle = await this.waitSettled(file.path, oldPath, sources);
    const verify = {};
    for (const s of sources) {
      const r = this.app.metadataCache.resolvedLinks[s] || {};
      verify[s] = { links_new: !!r[file.path], links_old: !!r[oldPath], id_kept: this.idOf(this.texts.get(s) || '') === ids[s],
        writes: (this.modCount.get(s) || 0) - modBefore[s] };
    }
    const rest = await this.scanLeftovers(oldPath, file.path);
    const report = { owner: 'obsidian', from: oldPath, to: file.path, at: t0, captured: sources, ids, settle, verify, proposal: rest,
      double_rewrite: Object.values(verify).some((x) => x.writes > 1) };
    if (rest.length) await this.app.vault.adapter.write(`${PROPOSALS}/${t0}-rename-${file.basename}.json`, JSON.stringify(report, null, 1));
    this.renameReports.push(report);
    this.log('rename-report', { from: oldPath, to: file.path, settle, double_rewrite: report.double_rewrite, leftovers: rest.length });
    return report;
  }

  // A plainkeep rename: the plugin is the one rewrite owner. Check open buffers first, apply, verify.
  // via: 'vault' (vault.rename: Obsidian should not rewrite) | 'fileManager' (fileManager.renameFile: Obsidian rewrites too)
  async pkRename(path, newPath, via = 'vault', rewrite = true) {
    const v = this.app.vault; const file = v.getAbstractFileByPath(path);
    const oldName = file.basename; const newName = newPath.split('/').pop().replace(/\.md$/, '');
    const sources = this.inboundOf(path).filter((s) => s !== path);
    const open = [];
    this.app.workspace.iterateAllLeaves((leaf) => {
      const vw = leaf.view;
      if (vw instanceof obsidian.MarkdownView && vw.file && (vw.file.path === path || sources.includes(vw.file.path)))
        open.push({ path: vw.file.path, editor_text_differs: vw.editor.getValue() !== (this.texts.get(vw.file.path) || '') });
    });
    const modBefore = {}; for (const s of sources) modBefore[s] = this.modCount.get(s) || 0;
    this.pkRenaming.add(path);
    const t0 = now();
    if (via === 'fileManager') await this.app.fileManager.renameFile(file, newPath); else await v.rename(file, newPath);
    if (this.texts.has(path)) { this.texts.set(newPath, this.texts.get(path)); this.texts.delete(path); }
    await sleep(1200); // give Obsidian's own link updater (if any) a chance to act before we look
    const obsidianTouched = sources.filter((s) => (this.modCount.get(s) || 0) > modBefore[s]);
    const plan = [];
    if (rewrite) for (const s of sources) {
      const f = v.getAbstractFileByPath(s);
      const esc = oldName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      const re = new RegExp('(\\[\\[(?:[^\\]|#\\n]*/)?)' + esc + '(?=[\\]|#])', 'g');
      const reMd = new RegExp('\\]\\(' + encodeURI(oldName).replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\.md', 'g');
      const res = await this.narrowProcess(f, (t) => re.test(t) || reMd.test(t),
        (t) => t.replace(re, '$1' + newName).replace(reMd, '](' + encodeURI(newName) + '.md'), 'pk-rename-rewrite');
      plan.push({ path: s, outcome: res.outcome });
    }
    const settle = await this.waitSettled(newPath, path, sources);
    this.pkRenaming.delete(path);
    const verify = {};
    for (const s of sources) {
      const r = this.app.metadataCache.resolvedLinks[s] || {};
      verify[s] = { links_new: !!r[newPath], links_old: !!r[path], writes: (this.modCount.get(s) || 0) - modBefore[s] };
    }
    const rest = await this.scanLeftovers(path, newPath);
    const report = { owner: 'plainkeep', via, rewrite, from: path, to: newPath, captured: sources, open_buffers: open,
      obsidian_rewrote: obsidianTouched, plan, settle, verify, proposal: rest, ms: Math.round(now() - t0),
      double_rewrite: Object.values(verify).some((x) => x.writes > 1) };
    this.renameReports.push(report);
    this.log('pk-rename-report', { from: path, to: newPath, via, double_rewrite: report.double_rewrite });
    return report;
  }

  // ---------------------------------------------------------------- rule 7: hiding plainkeep/
  applyHidden() {
    this.removeHiddenStyle();
    if (!this.settings.hideSystem) return;
    const st = document.createElement('style'); st.id = STYLE_ID;
    st.textContent = `body.${BODY_CLASS} .nav-folder:has(> .nav-folder-title[data-path="plainkeep"]) { display: none; }`;
    document.head.appendChild(st);
    document.body.classList.add(BODY_CLASS);
  }
  removeHiddenStyle() {
    document.getElementById(STYLE_ID)?.remove();
    document.body.classList.remove(BODY_CLASS);
  }
  async setHidden(on) { this.settings.hideSystem = on; await this.saveData(this.settings); this.applyHidden(); this.log('hidden', { on }); }
  askExclude() {
    return new Promise((resolve) => new ConsentModal(this.app, async (yes) => {
      this.log('exclude-consent', { yes });
      if (yes) await this.setExcluded(true);
      resolve(yes);
    }).open());
  }
  async setExcluded(on) {
    const cur = this.app.vault.getConfig('userIgnoreFilters') || [];
    const next = on ? [...new Set([...cur, 'plainkeep/'])] : cur.filter((x) => x !== 'plainkeep/');
    this.app.vault.setConfig('userIgnoreFilters', next);
    this.settings.excludeConsented = on; await this.saveData(this.settings);
    this.log('excluded', { on, filters: next });
  }
};
