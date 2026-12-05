const http = require("http");
const crypto = require("crypto");
const { Plugin, MarkdownView, parseYaml } = require("obsidian");

function bytesOf(value) {
  if (Buffer.isBuffer(value)) return value;
  if (value instanceof ArrayBuffer) return Buffer.from(value);
  if (ArrayBuffer.isView(value)) return Buffer.from(value.buffer, value.byteOffset, value.byteLength);
  return Buffer.from(value || "");
}

function sha256(bytes) {
  return crypto.createHash("sha256").update(bytes).digest("hex");
}

function response(res, status, body) {
  res.writeHead(status, { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" });
  res.end(JSON.stringify(body));
}

function parseId(text) {
  const match = /^(?:\uFEFF)?---\r?\n([\s\S]*?)\r?\n---(?:[ \t]*(?:\r?\n|$))/.exec(text);
  if (!match) return { ok: false, reason: "unreadable-header" };
  try {
    const header = parseYaml(match[1]);
    if (!header || typeof header !== "object" || Array.isArray(header)) return { ok: false, reason: "unreadable-header" };
    return { ok: true, id: typeof header.id === "string" ? header.id : null, header };
  } catch (_) {
    return { ok: false, reason: "unreadable-header" };
  }
}

function occurrenceCount(text, needle) {
  if (typeof needle !== "string" || needle.length === 0) return 0;
  let count = 0;
  let offset = 0;
  while ((offset = text.indexOf(needle, offset)) !== -1) {
    count += 1;
    offset += needle.length;
  }
  return count;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

module.exports = class HostProbe extends Plugin {
  async onload() {
    const settings = (await this.loadData()) || {};
    this.port = Number(settings.port || 9742);
    this.epoch = crypto.randomBytes(16).toString("hex");
    this.instanceCounter = 0;
    this.instanceTokens = new WeakMap();
    this.instancesByToken = new Map();
    this.pathGenerations = new Map();
    this.events = [];
    this.vaultWrites = [];
    this.registerEvent(this.app.vault.on("modify", (file) => {
      if (file && file.path) this.vaultWrites.push({ kind: "modify", path: file.path, at: Date.now() });
      if (this.renamePending) this.scheduleRenameClear();
    }));
    this.registerEvent(this.app.vault.on("create", (file) => {
      if (file && file.path) this.bumpPathGeneration(file.path);
      if (file && file.path) this.vaultWrites.push({ kind: "create", path: file.path, at: Date.now() });
    }));
    this.registerEvent(this.app.vault.on("delete", (file) => {
      if (file && file.path) this.bumpPathGeneration(file.path);
    }));
    this.registerEvent(this.app.vault.on("rename", (file, oldPath) => {
      this.renamePending = true;
      if (oldPath) this.bumpPathGeneration(oldPath);
      if (file && file.path) this.bumpPathGeneration(file.path);
      this.events.push({ kind: "rename-observed", request_id: this.activeRenameRequestId || null, from: oldPath, to: file && file.path, at: Date.now() });
      this.scheduleRenameClear();
    }));
    this.server = http.createServer((req, res) => {
      this.dispatch(req, res).catch((error) => response(res, 500, { error: String(error && error.message || error) }));
    });
    await new Promise((resolve, reject) => {
      this.server.once("error", reject);
      this.server.listen(this.port, "127.0.0.1", resolve);
    });
    window.pkHostProbe = this;
  }

  onunload() {
    if (this.renameTimer) clearTimeout(this.renameTimer);
    if (this.server) this.server.close();
    if (window.pkHostProbe === this) delete window.pkHostProbe;
  }

  scheduleRenameClear() {
    if (this.renameTimer) clearTimeout(this.renameTimer);
    this.renameTimer = setTimeout(() => {
      this.renamePending = false;
      this.renameTimer = null;
      this.events.push({ kind: "rename-quiescent", at: Date.now() });
    }, 600);
  }

  bumpPathGeneration(path) {
    this.pathGenerations.set(path, (this.pathGenerations.get(path) || 0) + 1);
  }

  pathGeneration(path) {
    return this.pathGenerations.get(path) || 0;
  }

  instanceToken(file) {
    const generation = this.pathGeneration(file.path);
    let known = this.instanceTokens.get(file);
    if (!known || known.path !== file.path || known.generation !== generation) {
      const token = `${this.epoch}:${++this.instanceCounter}`;
      known = { token, file, path: file.path, generation };
      this.instanceTokens.set(file, known);
      this.instancesByToken.set(token, known);
    }
    return known.token;
  }

  openViews(path) {
    const views = [];
    this.app.workspace.iterateAllLeaves((leaf) => {
      const view = leaf.view;
      if (view instanceof MarkdownView && view.file && view.file.path === path) views.push(view);
    });
    return views;
  }

  async rawBytes(path) {
    return bytesOf(await this.app.vault.adapter.readBinary(path));
  }

  async readNote(path) {
    const file = this.app.vault.getFileByPath(path);
    if (!file || !file.extension || file.extension.toLowerCase() !== "md") return null;
    const bytes = await this.rawBytes(path);
    const text = bytes.toString("utf8");
    const parsed = parseId(text);
    return {
      path,
      id: parsed.ok ? parsed.id : null,
      parse: parsed.ok ? "readable" : parsed.reason,
      byte_sha256: sha256(bytes),
      file_instance: this.instanceToken(file),
      text,
    };
  }

  async readBody(req) {
    const parts = [];
    let total = 0;
    for await (const part of req) {
      total += part.length;
      if (total > 1024 * 1024) throw new Error("request too large");
      parts.push(part);
    }
    return JSON.parse(Buffer.concat(parts).toString("utf8") || "{}");
  }

  async dispatch(req, res) {
    const remote = req.socket.remoteAddress;
    if (remote !== "127.0.0.1" && remote !== "::ffff:127.0.0.1") return response(res, 403, { error: "loopback only" });
    const url = new URL(req.url, "http://127.0.0.1");
    if (req.method === "GET" && url.pathname === "/health") {
      return response(res, 200, { owner: { kind: "bridge", epoch: this.epoch }, listening: true, vault: this.app.vault.getName() });
    }
    if (req.method === "GET" && url.pathname === "/read") {
      const path = url.searchParams.get("path");
      const note = await this.readNote(path);
      return note ? response(res, 200, { note, owner: { kind: "bridge", epoch: this.epoch } }) : response(res, 404, { error: "missing-note" });
    }
    if (req.method === "GET" && url.pathname === "/events") {
      const events = this.events.splice(0);
      return response(res, 200, { events });
    }
    if (req.method === "GET" && url.pathname === "/write-events") {
      return response(res, 200, { events: this.vaultWrites.slice() });
    }
    if (req.method === "POST" && url.pathname === "/mutate") {
      return response(res, 200, await this.mutate(await this.readBody(req)));
    }
    if (req.method === "POST" && url.pathname === "/create") {
      return response(res, 200, await this.create(await this.readBody(req)));
    }
    if (req.method === "POST" && url.pathname === "/native-rename") {
      const body = await this.readBody(req);
      const from = this.app.vault.getFileByPath(body.from);
      if (!from || this.app.vault.getAbstractFileByPath(body.to)) return response(res, 200, { status: "proposal", reason: "rename-target-unavailable" });
      const before = await this.rawBytes(body.from);
      this.activeRenameRequestId = body.request_id || null;
      const renamePromise = this.app.fileManager.renameFile(from, body.to);
      this.events.push({ kind: "native-rename-started", request_id: body.request_id || null, from: body.from, to: body.to, at: Date.now() });
      if (body.test_hold_ms) await sleep(Math.min(Number(body.test_hold_ms), 1500));
      await renamePromise;
      this.events.push({ kind: "native-rename-finished", from: body.from, to: body.to, at: Date.now() });
      this.activeRenameRequestId = null;
      const changed = await this.app.vault.adapter.read(body.to);
      return response(res, 200, { status: "applied", from: body.from, to: body.to, before_sha256: sha256(before), target_exists: !!this.app.vault.getFileByPath(body.to), new_path: body.to, new_text: changed });
    }
    return response(res, 404, { error: "not-found" });
  }

  baseResult(envelope, status, reason, observed = {}) {
    return {
      status,
      request_id: envelope && envelope.request_id,
      reason,
      observed,
      owner: { kind: "bridge", epoch: this.epoch },
      semantic_revision: envelope && envelope.semantic_revision,
    };
  }

  async mutate(envelope) {
    if (!envelope || !envelope.request_id || !envelope.target || !envelope.precondition || !envelope.owner) {
      return this.baseResult(envelope, "refused", "bad-envelope");
    }
    if (envelope.owner.kind !== "bridge" || envelope.owner.epoch !== this.epoch) {
      return this.baseResult(envelope, "proposal", "owner-unknown-or-stale");
    }
    const target = envelope.target;
    const path = target.path;
    const operation = envelope.operation || {};
    if (operation.kind !== "replace_text" || typeof path !== "string") return this.baseResult(envelope, "refused", "unsupported-operation");
    if (this.renamePending) return this.baseResult(envelope, "proposal", "native-rename-in-progress", { path });
    const processFile = this.app.vault.getFileByPath(path);
    if (!processFile) return this.baseResult(envelope, "proposal", "target-missing", { path });

    const views = this.openViews(path);
    const saves = views.map((view) => view.save());
    if (envelope.test_pause_after_save_ms) {
      this.events.push({ kind: "save-started", request_id: envelope.request_id, path, panes: views.length, at: Date.now() });
      await sleep(Math.min(Number(envelope.test_pause_after_save_ms), 1500));
    }
    await Promise.all(saves);

    let outcome = { status: "refused", reason: "transform-not-run" };
    let observed = {};
    const capturedInstance = this.instancesByToken.get(envelope.precondition.file_instance);
    const expectedHash = envelope.precondition.byte_sha256;
    await this.app.vault.process(processFile, (text) => {
      const current = this.app.vault.getFileByPath(path);
      const parsed = parseId(text);
      const textHash = sha256(Buffer.from(text, "utf8"));
      const info = {
        path: current && current.path,
        id: parsed.ok ? parsed.id : null,
        byte_sha256: textHash,
        file_instance: current ? this.instanceToken(current) : null,
        same_object_as_process_file: current === processFile,
        same_object_as_read_instance: current === (capturedInstance && capturedInstance.file),
        expected_generation: capturedInstance && capturedInstance.generation,
        observed_generation: current ? this.pathGeneration(path) : null,
      };
      observed = info;
      if (current !== processFile || current !== (capturedInstance && capturedInstance.file) ||
          !capturedInstance || capturedInstance.path !== path || capturedInstance.generation !== this.pathGeneration(path) ||
          info.file_instance !== envelope.precondition.file_instance) {
        outcome = { status: "proposal", reason: "file-instance-changed" };
        return text;
      }
      if (!parsed.ok || parsed.id !== target.id) {
        outcome = { status: "proposal", reason: parsed.ok ? "target-id-mismatch" : parsed.reason };
        return text;
      }
      if (textHash !== expectedHash) {
        outcome = { status: "proposal", reason: "bytes-changed" };
        return text;
      }
      const liveViews = this.openViews(path);
      const live = liveViews.map((view) => view.editor.getValue());
      if (live.some((value) => value !== text)) {
        outcome = { status: "proposal", reason: "open-editor-changed" };
        observed.live_editor_sha256 = live.map((value) => sha256(Buffer.from(value, "utf8")));
        return text;
      }
      const count = occurrenceCount(text, operation.find);
      if (count !== 1) {
        outcome = { status: "proposal", reason: count === 0 ? "target-changed" : "target-ambiguous" };
        return text;
      }
      const at = text.indexOf(operation.find);
      const next = text.slice(0, at) + operation.replace + text.slice(at + operation.find.length);
      outcome = { status: "applied", reason: "applied", next };
      return next;
    });

    if (outcome.status !== "applied") return this.baseResult(envelope, outcome.status, outcome.reason, observed);
    const finalBytes = await this.rawBytes(path);
    const committed = sha256(finalBytes);
    const receipt = {
      request_id: envelope.request_id,
      owner: { kind: "bridge", epoch: this.epoch },
      target: { ...target },
      precondition: { ...envelope.precondition },
      committed_byte_sha256: committed,
    };
    return { status: "applied", receipt, observed };
  }

  async create(envelope) {
    if (!envelope || !envelope.request_id || !envelope.target || !envelope.owner || !envelope.operation) {
      return this.baseResult(envelope, "refused", "bad-envelope");
    }
    if (envelope.owner.kind !== "bridge" || envelope.owner.epoch !== this.epoch) {
      return this.baseResult(envelope, "proposal", "owner-unknown-or-stale");
    }
    if (envelope.operation.kind !== "create") return this.baseResult(envelope, "refused", "unsupported-operation");
    const path = envelope.target.path;
    const payload = envelope.operation.payload || {};
    const initialBytes = payload.initial_bytes;
    if (typeof path !== "string" || typeof initialBytes !== "string") return this.baseResult(envelope, "refused", "incomplete-create-payload");
    if (this.app.vault.getAbstractFileByPath(path)) return this.baseResult(envelope, "proposal", "create-path-occupied", { path });
    const parsed = parseId(initialBytes);
    if (!parsed.ok || parsed.id !== envelope.target.id) return this.baseResult(envelope, "refused", "create-id-not-in-initial-bytes", { id: parsed.id || null });
    const f = await this.app.vault.create(path, initialBytes);
    const firstBytes = await this.rawBytes(path);
    const firstHash = sha256(firstBytes);
    const receipt = {
      request_id: envelope.request_id,
      owner: { kind: "bridge", epoch: this.epoch },
      target: { ...envelope.target },
      precondition: { ...envelope.precondition },
      committed_byte_sha256: firstHash,
    };
    return { status: "applied", receipt, first_write: { id: parseId(firstBytes.toString("utf8")).id, byte_sha256: firstHash, text: firstBytes.toString("utf8"), file_instance: this.instanceToken(f) } };
  }
};
