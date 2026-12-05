// plainkeep bridge prototype 0.3 — the PKF 0.11 plugin: a bridge with no hooks.
//
// It never intercepts Obsidian, never renames, never rewrites a note by itself. It only:
//   1. applies edits that the engine or an agent asks for, safely (R49): save the open views of the file, then
//      check the precondition inside one Vault.process transform; refuse when it does not hold;
//   2. offers "New record": pick a type, type a title; the note is created from the type's ordinary Obsidian
//      template, named by its title (R40), in the type's folder, with an id only if the type requires one (R43);
//   3. offers "Check vault": names that break on other systems, names that collide by case or Unicode form,
//      duplicate names that make links depend on Obsidian's choice, duplicate ids, and the recommended settings.
const { Plugin, Notice, MarkdownView, Modal, Setting, SuggestModal, TFile, normalizePath } = require("obsidian");

const RECOMMENDED = [["alwaysUpdateLinks", true, "Automatically update internal links: on"]];

// ---------- R40 names ----------
const FORBIDDEN = /[<>:"/\\|?*\u0000-\u001f\u007f#^[\]]/g;
const DEVICE = /^(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])(\..*)?$/i;
function nameProblems(name, isNote = true) {
  const p = [];
  const chars = isNote ? FORBIDDEN : /[<>:"/\\|?*\u0000-\u001f\u007f]/g;
  if (name.match(chars)) p.push("forbidden character");
  if (DEVICE.test(name)) p.push("Windows device name");
  if (name.startsWith(".")) p.push("leading dot");
  if (/[. ]$/.test(name.replace(/\.md$/i, "")) || /[. ]$/.test(name)) p.push("trailing dot or space");
  if (new TextEncoder().encode(name).length > 255) p.push("longer than 255 bytes");
  if (name !== name.normalize("NFC")) p.push("not NFC");
  return p;
}
const collisionKey = (s) => s.normalize("NFC").toLowerCase(); // prototype: JS lowercasing; the spec pins full case folding
function nameFor(title) {
  let n = title.normalize("NFC").replace(FORBIDDEN, " ").replace(/\s+/g, " ").trim().replace(/[. ]+$/, "");
  if (!n || DEVICE.test(n)) n = n ? n + " note" : "Untitled";
  return n;
}
function freePath(app, folder, base) {
  const pre = folder ? folder + "/" : "";
  const taken = (p) => app.vault.getFiles().some((f) => collisionKey(f.path) === collisionKey(p));
  let p = normalizePath(`${pre}${base}.md`);
  for (let n = 1; taken(p); n++) p = normalizePath(`${pre}${base} ${n}.md`);
  return p;
}
function newId() {
  const abc = "abcdefghijklmnopqrstuvwxyz234567";
  let s = "pk_";
  for (const b of crypto.getRandomValues(new Uint8Array(20))) s += abc[b & 31];
  return s;
}
async function sha256(text) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
function addHeaderLine(text, line) {
  const m = /^---\r?\n([\s\S]*?)\r?\n---[ \t]*(\r?\n|$)/.exec(text);
  if (!m) return `---\n${line}\n---\n` + text;
  const end = m.index + 4 + m[1].length;          // just before the closing ---
  return text.slice(0, end) + "\n" + line + text.slice(end);
}
function fillTemplate(text, title) {
  const now = window.moment();
  return text
    .replace(/{{\s*title\s*}}/g, title)
    .replace(/{{\s*date:([^}]+)}}/g, (_, f) => now.format(f.trim()))
    .replace(/{{\s*time:([^}]+)}}/g, (_, f) => now.format(f.trim()))
    .replace(/{{\s*date\s*}}/g, now.format("YYYY-MM-DD"))
    .replace(/{{\s*time\s*}}/g, now.format("HH:mm"));
}

module.exports = class PlainkeepBridge extends Plugin {
  async onload() {
    this.log = [];
    window.pkBridge = this;
    this.addCommand({ id: "new-record", name: "New record", callback: () => this.newRecord() });
    this.addCommand({ id: "check-vault", name: "Check vault", callback: () => this.checkVault(true) });
  }

  say(msg) { this.log.push({ at: Date.now(), msg }); console.log("[plainkeep]", msg); new Notice(msg, 5000); }

  // ---------- 1. the safe write route (R49) ----------
  // edit = { path, find, replace, expectedText? }. `find` must occur exactly once in the current text.
  // Returns { ok, reason }. Never writes when the precondition fails.
  async applyEdit(edit) {
    const file = this.app.vault.getFileByPath(edit.path);
    if (!file) return { ok: false, reason: "missing" };
    // Save every open view of the file first, so the transform sees what the person typed.
    const views = [];
    this.app.workspace.iterateAllLeaves((l) => { if (l.view instanceof MarkdownView && l.view.file && l.view.file.path === edit.path) views.push(l.view); });
    for (const v of views) await v.save();
    let result = { ok: false, reason: "not-run" };
    await this.app.vault.process(file, (text) => {
      // Whole-file precondition (optional): the file must still be exactly what the caller read.
      if (edit.expectedText !== undefined && edit.expectedText !== text) { result = { ok: false, reason: "changed-since-read" }; return text; }
      const first = text.indexOf(edit.find);
      if (first < 0) { result = { ok: false, reason: "target-changed" }; return text; }
      if (text.indexOf(edit.find, first + 1) >= 0) { result = { ok: false, reason: "target-ambiguous" }; return text; }
      result = { ok: true, reason: "applied" };
      return text.slice(0, first) + edit.replace + text.slice(first + edit.find.length);
    });
    this.log.push({ at: Date.now(), edit: edit.path, result });
    return result;
  }

  // ---------- 2. New record ----------
  contracts() {
    const out = [];
    for (const f of this.app.vault.getMarkdownFiles()) {
      const fm = (this.app.metadataCache.getFileCache(f) || {}).frontmatter;
      // Contracts live in plainkeep/types/ (PKF 0.11 §16).
      if (f.path.startsWith("plainkeep/types/") && fm && fm.type === "type" && typeof fm.name === "string") out.push({ file: f, ...fm });
    }
    if (!out.length) out.push({ name: "note", folder: "", template: null, ids: "on-reference" });
    return out.sort((a, b) => a.name.localeCompare(b.name));
  }

  async createRecord(contract, title) {
    let body = "";
    const tplLink = typeof contract.template === "string" ? contract.template.replace(/^\[\[|\]\]$/g, "").split("|")[0] : null;
    const tpl = tplLink ? this.app.metadataCache.getFirstLinkpathDest(tplLink, contract.file ? contract.file.path : "") : null;
    if (tpl) body = fillTemplate(await this.app.vault.read(tpl), title);
    else body = contract.name === "note" ? "" : `---\ntype: ${contract.name}\n---\n`;
    const folder = (contract.folder || "").replace(/^\/+|\/+$/g, "");
    if (folder && !this.app.vault.getAbstractFileByPath(folder)) await this.app.vault.createFolder(folder);
    const path = freePath(this.app, folder, nameFor(title));
    const f = await this.app.vault.create(path, body);
    // A narrow header edit inside one transform (never processFrontMatter, which re-serialises every value).
    if (contract.ids === "required") await this.app.vault.process(f, (text) => addHeaderLine(text, `id: ${newId()}`));
    return f;
  }

  newRecord() {
    const plugin = this;
    class TypePicker extends SuggestModal {
      getSuggestions(q) { return plugin.contracts().filter((c) => c.name.toLowerCase().includes(q.toLowerCase())); }
      renderSuggestion(c, el) { el.createEl("div", { text: c.name }); el.createEl("small", { text: c.folder ? `→ ${c.folder}/` : "" }); }
      onChooseSuggestion(c) {
        new TitleModal(plugin.app, async (title) => {
          const f = await plugin.createRecord(c, title);
          await plugin.app.workspace.getLeaf(false).openFile(f);
          plugin.say(`Created ${f.path}`);
        }).open();
      }
    }
    new TypePicker(this.app).open();
  }

  // ---------- 3. Check vault ----------
  async checkVault(show) {
    const items = [];
    const files = this.app.vault.getAllLoadedFiles();
    const byKey = new Map();
    for (const f of files) {
      if (!f.path || f.path === "/") continue;
      const probs = nameProblems(f.name, f instanceof TFile && f.extension === "md");
      if (probs.length) items.push(`Name breaks on other systems: ${f.path} (${probs.join(", ")})`);
      const k = collisionKey(f.path);
      if (byKey.has(k)) items.push(`Names collide by case or Unicode form: ${byKey.get(k)} and ${f.path}`);
      else byKey.set(k, f.path);
    }
    const byBase = new Map();
    // Configuration (plainkeep/ and the templates folder) is addressed by path: never a duplicate-name case.
    const tplFolder = ((this.app.internalPlugins && this.app.internalPlugins.getPluginById && this.app.internalPlugins.getPluginById("templates")
      && this.app.internalPlugins.getPluginById("templates").instance.options.folder) || "templates").replace(/^\/+|\/+$/g, "");
    const isConfig = (p) => p.startsWith("plainkeep/") || p.startsWith(tplFolder + "/");
    for (const f of this.app.vault.getMarkdownFiles()) {
      if (isConfig(f.path)) continue;
      const k = f.basename.toLowerCase();
      byBase.set(k, (byBase.get(k) || []).concat(f.path));
    }
    for (const [, paths] of byBase) if (paths.length > 1) items.push(`Same name in several folders (a bare link opens Obsidian's pick; plainkeep asks for a path before acting): ${paths.join(", ")}`);
    const ids = new Map();
    for (const f of this.app.vault.getMarkdownFiles()) {
      const id = ((this.app.metadataCache.getFileCache(f) || {}).frontmatter || {}).id;
      if (typeof id === "string") ids.set(id, (ids.get(id) || []).concat(f.path));
    }
    for (const [id, paths] of ids) if (paths.length > 1) items.push(`Two notes share the id ${id}: ${paths.join(", ")}`);
    for (const [k, v, label] of RECOMMENDED) if (this.app.vault.getConfig(k) !== v) items.push(`Recommended setting: ${label}`);
    if (show) new ReportModal(this.app, items).open();
    return items;
  }
};

class TitleModal extends Modal {
  constructor(app, onSubmit) { super(app); this.onSubmit = onSubmit; }
  onOpen() {
    this.titleEl.setText("Title");
    let value = "";
    const go = () => { if (value.trim()) { this.close(); this.onSubmit(value.trim()); } };
    new Setting(this.contentEl).setName("Title").addText((t) => {
      t.setPlaceholder("Weekly sync").onChange((v) => { value = v; });
      t.inputEl.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
      setTimeout(() => t.inputEl.focus(), 0);
    });
  }
  onClose() { this.contentEl.empty(); }
}

class ReportModal extends Modal {
  constructor(app, items) { super(app); this.items = items; }
  onOpen() {
    this.titleEl.setText("plainkeep: vault check");
    if (!this.items.length) this.contentEl.createEl("p", { text: "Nothing to report." });
    const ul = this.contentEl.createEl("ul");
    for (const i of this.items) ul.createEl("li", { text: i });
  }
  onClose() { this.contentEl.empty(); }
}
