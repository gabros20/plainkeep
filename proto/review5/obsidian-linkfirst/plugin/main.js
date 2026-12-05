// plainkeep Obsidian prototype 0.2 — the 0.11 proposal, for trying out by hand.
//
// The rule: a hook may only make the arrival rule invisible; it never carries correctness.
//   1. Link click: clicking [[Kitchen plan]] (no such page) creates notes/kitchen-plan.md directly and rewrites
//      every link that named it to [[kitchen-plan|Kitchen plan]]. One wrapper around the public
//      WorkspaceLeaf.openLinkText. If it ever stops working, rule 2 still names the page.
//   2. Arrival rule: any other new note (Cmd+N, quick switcher, another plugin, an agent, sync) in the vault root
//      or the new-note folder is enrolled once it is settled and you have moved away from it: it gets type and
//      id, a "# Title" heading if it has none, its slug name, its old name as an alias, and every link to it is
//      rewritten. An "Untitled" note waits while it is open. Official events only.
//   3. Settings: "Automatically update internal links" must be on (else every rename waits behind a dialog).
//   4. After a rename you do in Obsidian, Markdown links Obsidian wrote by name ([x](kitchen-plan.md)) are corrected
//      to real relative paths. Official rename event.
//   5. No title display in the file list or tabs (that needs patching Obsidian's internal views).
//   + "New record" command: asks for the title first, so nothing is ever renamed. Bind it to Cmd+N if you like.
const {
  Plugin, Notice, MarkdownView, WorkspaceLeaf, Modal, Setting, PluginSettingTab, TFile, normalizePath, parseLinktext,
} = require("obsidian");

const DEFAULTS = { linkFirst: true, enroll: true, fixMarkdownLinks: true, notices: true, recordType: "note" };
const RECOMMENDED = [
  ["newFileLocation", "folder", "Default location for new notes: In the folder specified below"],
  ["newFileFolderPath", "notes", "Folder to create new notes in: notes"],
  ["showInlineTitle", false, "Show inline title: off (the title is the # heading)"],
  ["alwaysUpdateLinks", true, "Automatically update internal links: on"],
];
const PLACEHOLDER = /^Untitled( \d+)?$/;
const SETTLE_MS = 2000;

// PKF F6 slug fold: NFC, lowercase, drop apostrophes, runs of anything else become one hyphen, cut at 60.
function fold(title) {
  let s = title.normalize("NFC").toLowerCase().replace(/['’]/g, "");
  s = s.replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-+|-+$/g, "");
  if (s.length > 60) s = s.slice(0, 60).replace(/-+$/, "");
  return s || "untitled";
}
function newId() {
  const abc = "abcdefghijklmnopqrstuvwxyz234567";
  let s = "pk_";
  for (const b of crypto.getRandomValues(new Uint8Array(20))) s += abc[b & 31];
  return s;
}
const yamlScalar = (s) => (/^[\p{L}\p{N}][\p{L}\p{N} .\-]*$/u.test(s) && !/^(true|false|null|yes|no|~)$/i.test(s) ? s : JSON.stringify(s));
const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const dirOf = (p) => (p.includes("/") ? p.slice(0, p.lastIndexOf("/")) : "");
const baseOf = (p) => p.slice(p.lastIndexOf("/") + 1).replace(/\.md$/i, "");
function joinPath(dir, rel) {
  const parts = rel.startsWith("/") ? [] : dir ? dir.split("/") : [];
  for (const seg of rel.replace(/^\/+/, "").split("/")) {
    if (seg === "" || seg === ".") continue;
    if (seg === "..") parts.pop();
    else parts.push(seg);
  }
  return parts.join("/");
}
function relPath(fromDir, toPath) {
  const a = fromDir ? fromDir.split("/") : [];
  const b = toPath.split("/");
  let i = 0;
  while (i < a.length && i < b.length - 1 && a[i] === b[i]) i++;
  return [...Array(a.length - i).fill(".."), ...b.slice(i)].join("/");
}
const encodeMd = (p) => p.split("/").map((s) => encodeURIComponent(s)).join("/");
function safeDecode(s) { try { return decodeURIComponent(s); } catch (e) { return s; } }
function inCode(text, offset) {
  const before = text.slice(0, offset);
  if (((before.match(/^(```|~~~)/gm) || []).length) % 2) return true;
  const line = before.slice(before.lastIndexOf("\n") + 1);
  return ((line.match(/`/g) || []).length % 2) === 1;
}
function splitHeader(text) {
  const m = /^---\r?\n[\s\S]*?\r?\n---[ \t]*(\r?\n|$)/.exec(text);
  return m ? [m[0], text.slice(m[0].length)] : ["", text];
}

module.exports = class PlainkeepPrototype extends Plugin {
  async onload() {
    this.settings = Object.assign({}, DEFAULTS, await this.loadData());
    this.log = [];
    this.pending = new Map();   // path -> first seen: notes that arrived and are not records yet
    this.ours = new Set();      // paths of renames the plugin itself makes
    window.pkPrototype = this;
    this.addSettingTab(new PkSettingTab(this.app, this));
    this.hookLinkClick();

    this.addCommand({
      id: "new-record", name: "New record (asks for the title first)",
      callback: () => new TitleModal(this.app, async (title) => {
        const active = this.app.workspace.getActiveFile();
        const f = await this.createRecord(title, active ? active.path : "", false);
        await this.app.workspace.getLeaf(false).openFile(f, { state: { mode: "source" } });
        this.cursorToEnd(f);
        this.say(`Created ${f.path}`);
      }).open(),
    });
    this.addCommand({ id: "apply-settings", name: "Apply recommended Obsidian settings", callback: () => this.applyRecommended() });

    this.app.workspace.onLayoutReady(() => {
      // Registered after load so the startup "create" events for existing files are not arrivals.
      this.registerEvent(this.app.vault.on("create", (f) => this.onCreate(f)));
      this.registerEvent(this.app.vault.on("modify", (f) => { if (this.pending.has(f.path)) this.schedule(SETTLE_MS + 100); }));
      this.registerEvent(this.app.vault.on("delete", (f) => this.pending.delete(f.path)));
      this.registerEvent(this.app.vault.on("rename", (f, old) => this.onRename(f, old)));
      this.registerEvent(this.app.workspace.on("active-leaf-change", () => this.schedule()));
      this.registerEvent(this.app.workspace.on("layout-change", () => this.schedule()));
      const off = RECOMMENDED.filter(([k, v]) => this.app.vault.getConfig(k) !== v);
      if (off.length) new Notice(`plainkeep: ${off.length} Obsidian setting(s) differ from the recommended ones. See Settings → plainkeep prototype.`, 8000);
    });
  }

  onunload() { clearTimeout(this.timer); }

  say(msg) { this.log.push({ at: Date.now(), msg }); console.log("[plainkeep]", msg); if (this.settings.notices) new Notice(msg, 5000); }

  // ---------- 1. link click ----------
  hookLinkClick() {
    const proto = WorkspaceLeaf.prototype;
    const orig = proto.openLinkText;
    const self = this;
    proto.openLinkText = async function (linktext, sourcePath, openState) {
      if (self.settings.linkFirst) {
        try {
          const { path, subpath } = parseLinktext(linktext);
          if (path && !path.includes("/") && !/\.(?!md$)[A-Za-z0-9]+$/.test(path) &&
              !self.app.metadataCache.getFirstLinkpathDest(path, sourcePath)) {
            const f = await self.createFromLink(path.replace(/\.md$/i, ""), sourcePath);
            openState = Object.assign({}, openState);
            openState.state = Object.assign({ mode: "source" }, openState.state);
            const r = await orig.call(this, f.path + (subpath || ""), sourcePath, openState);
            self.cursorToEnd(f);
            return r;
          }
        } catch (e) { console.error("[plainkeep]", e); }
      }
      return orig.call(this, linktext, sourcePath, openState);
    };
    this.register(() => { proto.openLinkText = orig; });
  }

  async createFromLink(title, sourcePath) {
    const unresolved = this.app.metadataCache.unresolvedLinks;
    const sources = Object.keys(unresolved).filter((src) => Object.keys(unresolved[src]).some((k) => k.toLowerCase() === title.toLowerCase()));
    if (sourcePath && !sources.includes(sourcePath)) sources.push(sourcePath);
    const f = await this.createRecord(title, sourcePath, true);
    let n = 0;
    for (const src of sources) n += await this.rewriteLinks(src, title, null, f);
    this.say(`Created ${f.path}` + (n ? `, ${n} link(s) updated` : ""));
    return f;
  }

  async createRecord(title, sourcePath, withAlias) {
    const parent = this.app.fileManager.getNewFileParent(sourcePath || "");
    const path = this.freePath(parent.isRoot() ? "" : parent.path, fold(title));
    const alias = withAlias ? `aliases:\n  - ${yamlScalar(title)}\n` : "";
    return this.app.vault.create(path, `---\ntype: ${this.settings.recordType}\nid: ${newId()}\n${alias}---\n\n# ${title}\n\n`);
  }

  freePath(folder, base, own) {
    const pre = folder ? folder + "/" : "";
    let p = normalizePath(`${pre}${base}.md`);
    for (let n = 2; ; n++) {
      const hit = this.app.vault.getAbstractFileByPath(p);
      if (!hit || p === own) return p;
      p = normalizePath(`${pre}${base}-${n}.md`);
    }
  }

  cursorToEnd(file) {
    setTimeout(() => {
      const v = this.app.workspace.getActiveViewOfType(MarkdownView);
      if (v && v.file && v.file.path === file.path && v.getMode() === "source") {
        const ed = v.editor; ed.setCursor(ed.lastLine(), ed.getLine(ed.lastLine()).length); ed.focus();
      }
    }, 50);
  }

  // ---------- writing a note that may be open in an editor ----------
  async editText(path, fn) {
    let view = null;
    this.app.workspace.iterateAllLeaves((leaf) => {
      if (!view && leaf.view instanceof MarkdownView && leaf.view.file && leaf.view.file.path === path) view = leaf.view;
    });
    if (view && view.getMode() === "source") {     // an open note changes through its editor, never under it
      const ed = view.editor;
      const { out, count } = fn(ed.getValue());
      if (count) { const cur = ed.getCursor(); ed.setValue(out); ed.setCursor(cur); await view.save(); }
      return count;
    }
    if (view) await view.save();
    const f = this.app.vault.getFileByPath(path);
    if (!f) return 0;
    let total = 0;
    await this.app.vault.process(f, (t) => { const { out, count } = fn(t); total = count; return out; });
    return total;
  }

  // Rewrite links in `src` that named `oldName` (wikilinks) or pointed at `oldPath` (Markdown links) to `file`.
  async rewriteLinks(src, oldName, oldPath, file) {
    const wiki = new RegExp(`(!?)\\[\\[\\s*${escapeRe(oldName)}(?:\\.md)?\\s*(#[^\\]|]*)?(?:\\|([^\\]]*))?\\]\\]`, "giu");
    const target = this.app.metadataCache.fileToLinktext(file, src, true);
    return this.editText(src, (text) => {
      let count = 0;
      let out = text.replace(wiki, (m, bang, sub, label, off) => {
        if (inCode(text, off)) return m;
        count++;
        if (bang) return `![[${target}${sub || ""}]]`;
        return `[[${target}${sub || ""}|${label !== undefined ? label : m.slice(2, -2).split("#")[0].trim()}]]`;
      });
      out = out.replace(/(!?)\[([^\]]*)\]\(([^)\s]+)\)/g, (m, bang, label, url, off) => {
        if (/^[a-z][a-z0-9+.-]*:/i.test(url) || url.startsWith("#") || inCode(out, off)) return m;
        const [p, ...anchor] = url.split("#");
        const dec = safeDecode(p);
        const hits = (oldPath && joinPath(dirOf(src), dec) === oldPath) || baseOf(dec).toLowerCase() === oldName.toLowerCase();
        if (!hits) return m;
        count++;
        return `${bang}[${label}](${encodeMd(relPath(dirOf(src), file.path))}${anchor.length ? "#" + anchor.join("#") : ""})`;
      });
      return { out, count };
    });
  }

  // ---------- 2. arrival rule ----------
  inboxFolder() { return this.app.vault.getConfig("newFileFolderPath") || "notes"; }

  onCreate(file) {
    if (!this.settings.enroll || !(file instanceof TFile) || file.extension !== "md") return;
    const dir = dirOf(file.path);
    if (dir !== "" && dir !== this.inboxFolder()) return;   // F9: only the root and the new-note folder
    this.pending.set(file.path, Date.now());
    this.schedule(SETTLE_MS + 100);
  }

  schedule(ms = 300) { clearTimeout(this.timer); this.timer = setTimeout(() => this.sweep(), ms); }

  heldReason(file) {
    if (Date.now() - file.stat.mtime < SETTLE_MS) return "settling";
    const active = this.app.workspace.getActiveFile();
    if (active && active.path === file.path) return "you are in it";
    let open = false;
    this.app.workspace.iterateAllLeaves((l) => { if (l.view instanceof MarkdownView && l.view.file && l.view.file.path === file.path) open = true; });
    if (open && PLACEHOLDER.test(file.basename)) return "open and still Untitled";
    return null;
  }

  async sweep() {
    if (this.sweeping) return this.schedule(500);
    this.sweeping = true;
    try {
      for (const path of [...this.pending.keys()]) {
        const f = this.app.vault.getFileByPath(path);
        if (!f) { this.pending.delete(path); continue; }
        const why = this.heldReason(f);
        if (why === "settling") { this.schedule(SETTLE_MS + 100); continue; }
        if (why) continue;
        await this.enroll(f);
      }
    } catch (e) { console.error("[plainkeep]", e); } finally { this.sweeping = false; }
  }

  async enroll(file) {
    const text = await this.app.vault.read(file);
    if (!text.trim()) return;                                   // an empty note is never enrolled (it stays pending)
    this.pending.delete(file.path);
    const [head, body] = splitHeader(text);
    if (/^id:\s*\S/m.test(head)) return;                        // already a record
    const fm = (this.app.metadataCache.getFileCache(file) || {}).frontmatter || {};
    const oldName = file.basename, oldPath = file.path, placeholder = PLACEHOLDER.test(oldName);
    const h = /^#[ \t]+(.+?)[ \t]*#*[ \t]*$/m.exec(body);
    const firstLine = (body.split("\n").map((l) => l.replace(/^\s*(?:[-*+]\s+(?:\[.\]\s+)?|>\s*|#+\s+|\d+[.)]\s+)/, "").trim()).find(Boolean) || "").slice(0, 80);
    const title = (typeof fm.title === "string" && fm.title) || (h && h[1]) || (!placeholder ? oldName.replace(/^#+\s*/, "") : firstLine) || "Untitled";
    const keep = fold(oldName) === oldName;
    const folder = this.inboxFolder();
    const newPath = this.freePath(folder, keep ? oldName : fold(title), dirOf(oldPath) === folder ? oldPath : undefined);
    const renamed = newPath !== oldPath;

    // Who links to it, before the name changes.
    const resolved = this.app.metadataCache.resolvedLinks;
    const sources = Object.keys(resolved).filter((s) => resolved[s][oldPath] && s !== oldPath);

    await this.app.fileManager.processFrontMatter(file, (m) => {
      if (!m.type) m.type = this.settings.recordType;
      m.id = newId();
      if (renamed && !placeholder && baseOf(newPath) !== oldName) {
        const a = Array.isArray(m.aliases) ? m.aliases : m.aliases ? [m.aliases] : [];
        if (!a.includes(oldName)) a.push(oldName);
        m.aliases = a;
      }
    });
    const addHeading = !h && !(typeof fm.title === "string" && fm.title);
    if (addHeading) await this.app.vault.process(file, (t) => { const [hd, bd] = splitHeader(t); return `${hd}${hd ? "\n" : ""}# ${title}\n\n${bd.replace(/^\n+/, "")}`; });

    let n = 0;
    if (renamed) {
      if (folder && !this.app.vault.getAbstractFileByPath(folder)) await this.app.vault.createFolder(folder);
      this.ours.add(newPath);
      await this.app.vault.rename(file, newPath);              // Vault.rename: Obsidian's own link updater stays out
      for (const s of sources) n += await this.rewriteLinks(s, oldName, oldPath, file);
    }
    this.say(`Enrolled "${title}"` + (renamed ? ` as ${newPath}` : "") + (addHeading ? ", heading added" : "") + (n ? `, ${n} link(s) updated` : ""));
  }

  // ---------- 4. Markdown links after a rename you did in Obsidian ----------
  onRename(file, oldPath) {
    if (this.ours.delete(file.path)) return;
    if (this.pending.has(oldPath)) { this.pending.delete(oldPath); this.pending.set(file.path, Date.now()); return this.schedule(SETTLE_MS + 100); }
    if (!this.settings.fixMarkdownLinks || !(file instanceof TFile) || file.extension !== "md") return;
    setTimeout(() => this.fixMarkdownLinks(file), 1500);       // after Obsidian's own link update has landed
  }

  async fixMarkdownLinks(file) {
    const resolved = this.app.metadataCache.resolvedLinks;
    const sources = new Set(Object.keys(resolved).filter((s) => resolved[s][file.path]));
    sources.add(file.path);
    let n = 0;
    for (const src of sources) {
      n += await this.editText(src, (text) => {
        let count = 0;
        const out = text.replace(/(!?)\[([^\]]*)\]\(([^)\s]+)\)/g, (m, bang, label, url, off) => {
          if (/^[a-z][a-z0-9+.-]*:/i.test(url) || url.startsWith("#") || inCode(text, off)) return m;
          const [p, ...anchor] = url.split("#");
          const dec = safeDecode(p);
          if (!/\.md$/i.test(dec)) return m;
          if (this.app.vault.getFileByPath(joinPath(dirOf(src), dec))) return m;     // already a real path
          const dest = this.app.metadataCache.getFirstLinkpathDest(dec, src);      // what Obsidian meant
          if (!dest) return m;
          count++;
          return `${bang}[${label}](${encodeMd(relPath(dirOf(src), dest.path))}${anchor.length ? "#" + anchor.join("#") : ""})`;
        });
        return { out, count };
      });
    }
    if (n) this.say(`Fixed ${n} Markdown link(s) after renaming ${file.path}`);
  }

  // ---------- 3. settings ----------
  applyRecommended() {
    for (const [k, v] of RECOMMENDED) this.app.vault.setConfig(k, v);   // prototype shortcut; the real init writes app.json
    this.say("Applied the recommended Obsidian settings");
  }
};

class TitleModal extends Modal {
  constructor(app, onSubmit) { super(app); this.onSubmit = onSubmit; }
  onOpen() {
    this.titleEl.setText("New record");
    let value = "";
    const go = () => { if (value.trim()) { this.close(); this.onSubmit(value.trim()); } };
    new Setting(this.contentEl).setName("Title").addText((t) => {
      t.setPlaceholder("Kitchen plan").onChange((v) => { value = v; });
      t.inputEl.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
      setTimeout(() => t.inputEl.focus(), 0);
    });
    new Setting(this.contentEl).addButton((b) => b.setButtonText("Create").setCta().onClick(go));
  }
  onClose() { this.contentEl.empty(); }
}

class PkSettingTab extends PluginSettingTab {
  constructor(app, plugin) { super(app, plugin); this.plugin = plugin; }
  display() {
    const { containerEl } = this;
    const p = this.plugin;
    containerEl.empty();
    containerEl.createEl("h3", { text: "What the prototype does" });
    const toggle = (key, name, desc) => new Setting(containerEl).setName(name).setDesc(desc).addToggle((t) =>
      t.setValue(p.settings[key]).onChange(async (v) => { p.settings[key] = v; await p.saveData(p.settings); }));
    toggle("linkFirst", "Create the page when a link is clicked", "Clicking [[Kitchen plan]] makes notes/kitchen-plan.md and updates the links. Off: Obsidian makes 'Kitchen plan.md' and the arrival rule names it later.");
    toggle("enroll", "Arrival rule", "New notes in the vault root or the new-note folder get type, id, a heading and their slug name once you move away from them.");
    toggle("fixMarkdownLinks", "Fix Markdown links after a rename", "Obsidian writes [x](name.md) by name; this rewrites them to real relative paths.");
    toggle("notices", "Show what happened", "A short notice after each action.");
    containerEl.createEl("h3", { text: "Obsidian settings" });
    for (const [k, v, label] of RECOMMENDED) {
      const cur = p.app.vault.getConfig(k);
      new Setting(containerEl).setName(label).setDesc(cur === v ? "✓ set" : `now: ${JSON.stringify(cur)}`);
    }
    new Setting(containerEl).addButton((b) => b.setButtonText("Apply recommended settings").onClick(() => { p.applyRecommended(); this.display(); }));
    containerEl.createEl("p", { text: "Tip: Settings → Hotkeys → 'plainkeep prototype: New record' → Cmd+N, to name a note before it exists." });
  }
}
