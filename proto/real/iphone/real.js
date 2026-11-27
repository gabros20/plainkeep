// plainkeep real-iPhone checks (Core r8 §4.2, §9; PKF 0.8 §16.7). Runs inside Obsidian on the phone through
// phone_eval.py; derived from proto/ios-probe/probe.js (which is untouched).
// Defines window.pkReal. Every step calls guard(): the open vault must be "Test" or "pk-ios-probe", not in
// iCloud, and hold no files outside pk-real/. Every write goes through P_() which refuses any path outside
// pk-real/ and .pk-real/. No network: the SQLite WebAssembly build arrives over USB (window.__pkBlobs).
(() => {
  const A = () => app.vault.adapter;
  const now = () => performance.now();
  const ms = (t) => Math.round((now() - t) * 10) / 10;
  const sleep = (n) => new Promise((r) => setTimeout(r, n));
  const OK_ROOTS = ["pk-real/", ".pk-real/"];

  function guard() {
    const name = app.vault.getName(), base = A().basePath || "";
    if (!["Test", "pk-ios-probe"].includes(name)) throw new Error("refusing: open vault is " + name);
    if (/icloud|Mobile Documents/i.test(base)) throw new Error("refusing: vault is in iCloud: " + base);
    const foreign = app.vault.getAllLoadedFiles().map((f) => f.path)
      .filter((p) => p !== "/" && p !== "pk-real" && !p.startsWith("pk-real/"));
    if (foreign.length) throw new Error("refusing: vault has files not made by this probe: " + foreign.slice(0, 5));
    return { name, base };
  }
  function P_(p) {
    if (!OK_ROOTS.some((r) => p === r.slice(0, -1) || p.startsWith(r)) || p.includes("..")) throw new Error("refusing path " + p);
    return p;
  }
  const exists = (p) => A().exists(P_(p));
  async function ensureDir(p) {
    const parts = P_(p).split("/"); let cur = "";
    for (const part of parts) { cur = cur ? cur + "/" + part : part; if (!(await A().exists(cur))) await A().mkdir(cur); }
  }
  const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
  const sha = async (u8) => hex(await crypto.subtle.digest("SHA-256", u8));

  // ---- self-checking segment: payload + fixed 85-byte trailer "\nPKEND <len:12> <sha256:64>\n" ----
  const TRAILER = 85;
  let RAND = null;
  function rand(n) {
    if (RAND && RAND.length >= n) return RAND;
    RAND = new Uint8Array(Math.max(n, 4 * 1024 * 1024)); let x = 2463534242;
    for (let i = 0; i < RAND.length; i++) { x ^= x << 13; x ^= x >>> 17; x ^= x << 5; RAND[i] = x & 255; }
    return RAND;
  }
  async function makeSeg(size, gen) {
    const body = new Uint8Array(size); body.set(rand(size).subarray(0, size));
    new DataView(body.buffer).setUint32(0, gen); new DataView(body.buffer).setUint32(4, size);
    const tr = new TextEncoder().encode("\nPKEND " + String(size).padStart(12, "0") + " " + (await sha(body)) + "\n");
    const all = new Uint8Array(size + TRAILER); all.set(body); all.set(tr, size); return all;
  }
  async function checkSeg(u8) {
    if (u8.length < TRAILER + 8) return { ok: false, why: "short", bytes: u8.length };
    const tr = new TextDecoder().decode(u8.subarray(u8.length - TRAILER));
    const m = /^\nPKEND (\d{12}) ([0-9a-f]{64})\n$/.exec(tr);
    if (!m) return { ok: false, why: "no trailer", bytes: u8.length };
    const len = +m[1]; if (len !== u8.length - TRAILER) return { ok: false, why: "length", bytes: u8.length };
    const body = u8.subarray(0, len);
    if ((await sha(body)) !== m[2]) return { ok: false, why: "hash", bytes: u8.length };
    return { ok: true, gen: new DataView(body.buffer, body.byteOffset).getUint32(0), bytes: u8.length };
  }
  // Core r8 segment write: <name>.part, then rename onto the free final name.
  async function writeSegPart(path, u8) {
    await A().writeBinary(P_(path + ".part"), u8.buffer.byteLength === u8.length ? u8.buffer : u8.slice().buffer);
    await A().rename(P_(path + ".part"), P_(path));
  }

  // ---- vault event counter (do segment writes cause Obsidian vault events?) ----
  function countEvents() {
    const c = { create: 0, modify: 0, rename: 0, delete: 0, paths: [] };
    const refs = ["create", "modify", "rename", "delete"].map((ev) => app.vault.on(ev, (f) => { c[ev]++; if (c.paths.length < 8) c.paths.push(ev + " " + f.path); }));
    return { c, stop: () => refs.forEach((r) => app.vault.offref(r)) };
  }

  const R = {
    // 1. Environment and adapter surface
    async env() {
      const g = guard();
      const r = { vault: g, ua: navigator.userAgent, platform: window.Capacitor?.getPlatform?.() ?? null };
      try { r.obsidianApi = (typeof require === "function") ? require("obsidian").apiVersion : "no global require"; } catch (e) { r.obsidianApi = "require threw: " + e.message; }
      r.appVersionGuess = (navigator.userAgent.match(/obsidian\/([\d.]+)/) || [])[1] || null;
      const names = (o) => { const s = new Set(); let p = o; while (p && p !== Object.prototype) { Object.getOwnPropertyNames(p).forEach((n) => s.add(n)); p = Object.getPrototypeOf(p); } return [...s].sort(); };
      r.adapterClass = A().constructor?.name; r.adapterMembers = names(A());
      r.adapterFs = A().fs ? { cls: A().fs.constructor?.name, members: names(A().fs) } : null;
      const cap = window.Capacitor;
      r.capacitorPlugins = cap?.Plugins ? Object.keys(cap.Plugins).sort() : null;
      const fsPlug = cap?.Plugins?.Filesystem;
      r.capacitorFilesystem = fsPlug ? names(fsPlug).filter((n) => !n.startsWith("_")) : null;
      const all = [...r.adapterMembers, ...(r.adapterFs?.members || []), ...(r.capacitorFilesystem || [])];
      r.flushLike = all.filter((n) => /flush|fsync|sync|durab|commit/i.test(n));
      r.vaultMembers = names(app.vault).filter((n) => /process|modify|write|flush|sync|cached/i.test(n));
      try { r.persisted = await navigator.storage.persisted(); } catch (e) { r.persisted = String(e); }
      try { r.estimate = await navigator.storage.estimate(); } catch (e) { r.estimate = String(e); }
      r.performanceMemory = performance.memory ? { used: performance.memory.usedJSHeapSize } : "unavailable";
      r.measureUserAgentSpecificMemory = typeof performance.measureUserAgentSpecificMemory;
      r.compressionStream = typeof CompressionStream; r.decompressionStream = typeof DecompressionStream;
      r.textDecoderStream = typeof TextDecoderStream;
      r.crossOriginIsolated = self.crossOriginIsolated; r.sab = typeof SharedArrayBuffer;
      r.deviceMemory = navigator.deviceMemory ?? null; r.hw = navigator.hardwareConcurrency;
      // Find Obsidian's Component class (for the unload check) from a live object's prototype chain.
      r.component = !!findComponent();
      return r;
    },

    // 2a. Segment write cost: .part + rename vs direct new file vs in-place rewrite, visible vs dot folder
    async segBench(reps = 6) {
      guard();
      const r = { sizes: {}, renameOntoExisting: null, events: null };
      const ev = countEvents();
      for (const root of ["pk-real/bench", ".pk-real/bench"]) {
        await ensureDir(root);
        for (const size of [4096, 65536, 1048576, 4194304, 8388608]) {
          const rows = { part_rename: [], direct_new: [], inplace: [], rename_only: [] };
          for (let i = 0; i < reps; i++) {
            const seg = await makeSeg(size, i + 1);
            let t = now(); await A().writeBinary(P_(`${root}/s${size}-${i}.pkj.part`), seg.buffer); const tw = ms(t);
            t = now(); await A().rename(P_(`${root}/s${size}-${i}.pkj.part`), P_(`${root}/s${size}-${i}.pkj`)); const trn = ms(t);
            rows.part_rename.push(Math.round((tw + trn) * 10) / 10); rows.rename_only.push(trn);
            t = now(); await A().writeBinary(P_(`${root}/d${size}-${i}.pkj`), seg.buffer); rows.direct_new.push(ms(t));
            t = now(); await A().writeBinary(P_(`${root}/inplace-${size}.bin`), seg.buffer); rows.inplace.push(ms(t));
          }
          const med = (a) => { const s = [...a].sort((x, y) => x - y); return s[s.length >> 1]; };
          r.sizes[root + " " + size] = Object.fromEntries(Object.entries(rows).map(([k, v]) => [k, { median: med(v), max: Math.max(...v) }]));
          // verify every final segment
          let bad = 0;
          for (let i = 0; i < reps; i++) if (!(await checkSeg(new Uint8Array(await A().readBinary(`${root}/s${size}-${i}.pkj`)))).ok) bad++;
          r.sizes[root + " " + size].badAfterWrite = bad;
        }
      }
      await A().write(P_("pk-real/bench/x.txt"), "X"); await A().write(P_("pk-real/bench/y.txt"), "Y");
      try { await A().rename("pk-real/bench/x.txt", "pk-real/bench/y.txt"); r.renameOntoExisting = "no error"; } catch (e) { r.renameOntoExisting = "error: " + e.message; }
      r.renameOntoExistingAfter = { x: await exists("pk-real/bench/x.txt"), y: await A().read("pk-real/bench/y.txt") };
      await sleep(1500); ev.stop(); r.events = ev.c;
      r.tfilesUnderBench = app.vault.getAllLoadedFiles().filter((f) => f.path.startsWith("pk-real/bench/")).length;
      for (const root of ["pk-real/bench", ".pk-real/bench"]) await A().rmdir(P_(root), true);
      return r;
    },

    // 2b. Kill burst: A = .part+rename segments, B = direct new segment files, C = 4 MB in-place rewrite.
    async killStart(round, mode = "mixed") {
      guard();
      const root = "pk-real/kill";
      await ensureDir(root + "/A"); await ensureDir(root + "/B"); await ensureDir(root + "/C");
      await A().write(P_(root + "/round.txt"), String(round)); await A().write(P_(root + "/mode.txt"), mode);
      const K = window.__pkKill = { round, mode, running: true, gen: 0, phase: "", started: Date.now(), until: Date.now() + 20 * 60000 };
      rand(8 * 1024 * 1024);
      const prune = async (gen) => {
        const old = String(gen - 12).padStart(6, "0") + ".pkj";
        if (gen > 12) { for (const d of ["A", "B"]) if (await A().exists(`${root}/${d}/${old}`)) await A().remove(P_(`${root}/${d}/${old}`)); }
      };
      (async () => {
        let gen = 0;
        while (K.running && Date.now() < K.until) {
          gen++;
          const name = String(gen).padStart(6, "0") + ".pkj";
          if (mode === "mixed") {
            const size = [524288, 2097152, 4718592, 6291456, 8388608][gen % 5]; // spans Obsidian's 5 MB single-call limit
            const seg = await makeSeg(size, gen);
            K.phase = "A"; await writeSegPart(`${root}/A/${name}`, seg);
            K.phase = "B"; await A().writeBinary(P_(`${root}/B/${name}`), seg.buffer);
            K.phase = "C3"; await A().writeBinary(P_(`${root}/C/inplace-3mb.bin`), (await makeSeg(3145728 - TRAILER, gen)).buffer);
            K.phase = "C8"; await A().writeBinary(P_(`${root}/C/inplace-8mb.bin`), (await makeSeg(8388608 - TRAILER, gen)).buffer);
          } else {
            // single-operation bursts, so a kill at a random moment lands inside that write most of the time
            const big = mode.endsWith("8"), size = (big ? 8388608 : 3145728) - TRAILER;
            const seg = await makeSeg(size, gen);
            K.phase = mode;
            if (mode[0] === "A") await writeSegPart(`${root}/A/${name}`, seg);
            else if (mode[0] === "B") await A().writeBinary(P_(`${root}/B/${name}`), seg.buffer);
            else await A().writeBinary(P_(`${root}/C/inplace-${big ? "8mb" : "3mb"}.bin`), seg.buffer);
          }
          K.phase = "prune"; await prune(gen);
          K.gen = gen;
        }
        K.running = false;
      })().catch((e) => { K.error = String(e); K.running = false; });
      return { started: true, round, mode };
    },
    killStatus() { return window.__pkKill ? { ...window.__pkKill } : null; },
    killStop() { if (window.__pkKill) window.__pkKill.running = false; return R.killStatus(); },
    async killCheck() {
      guard();
      const root = "pk-real/kill";
      if (!(await exists(root + "/round.txt"))) return { none: true };
      const r = { round: +(await A().read(root + "/round.txt")), mode: (await exists(root + "/mode.txt")) ? await A().read(root + "/mode.txt") : "mixed" };
      for (const d of ["A", "B"]) {
        const files = (await A().list(P_(`${root}/${d}`))).files.sort();
        const res = { finals: 0, finalsWhole: 0, finalsTorn: [], parts: 0, partsWhole: 0, partsTorn: [], maxGen: 0 };
        for (const f of files) {
          const isPart = f.endsWith(".part");
          const c = await checkSeg(new Uint8Array(await A().readBinary(f)));
          const short = f.split("/").pop();
          if (isPart) { res.parts++; if (c.ok) res.partsWhole++; else res.partsTorn.push(short + " " + c.why + " " + c.bytes); }
          else { res.finals++; if (c.ok) { res.finalsWhole++; res.maxGen = Math.max(res.maxGen, c.gen); } else res.finalsTorn.push(short + " " + c.why + " " + c.bytes); }
        }
        r[d] = res;
      }
      for (const k of ["3mb", "8mb"]) {
        const cp = `${root}/C/inplace-${k}.bin`;
        const c = r["C" + k] = (await exists(cp)) ? await checkSeg(new Uint8Array(await A().readBinary(cp))) : { exists: false };
        if (!c.ok && c.bytes >= 8) { const u = new Uint8Array(await A().readBinary(cp)); c.genAtHead = new DataView(u.buffer).getUint32(0); c.sizeAtHead = new DataView(u.buffer).getUint32(4); }
      }
      r.lastPhase = null;
      return r;
    },
    async killReset() { guard(); if (await exists("pk-real/kill")) await A().rmdir(P_("pk-real/kill"), true); return { reset: true }; },

    // 3. Checkpoint: ~30,000 rows in <=4 MB decoded gzip chunks, with a manifest (hash + coverage)
    async ckptBuild(rows = 30000) {
      guard();
      const root = ".pk-real/ckpt"; await ensureDir(root);
      const W = "note link source vault record graph sync table index search media capture review plan task idea alpha beta gamma delta".split(" ");
      const words = (n, seed) => { let x = seed, o = []; for (let i = 0; i < n; i++) { x = (x * 1103515245 + 12345) & 0x7fffffff; o.push(W[x % W.length]); } return o.join(" "); };
      const LIMIT = 4 * 1024 * 1024, enc = new TextEncoder();
      const manifest = { version: 1, rows, chunks: [] };
      let buf = [], bytes = 0, uids = [], t0 = now();
      const flush = async () => {
        if (!buf.length) return;
        const decoded = new Uint8Array(bytes); let o = 0; for (const b of buf) { decoded.set(b, o); o += b.length; }
        const gz = new Uint8Array(await new Response(new Blob([decoded]).stream().pipeThrough(new CompressionStream("gzip"))).arrayBuffer());
        const n = manifest.chunks.length, path = `${root}/chunk-${String(n).padStart(3, "0")}.ndjson.gz`;
        await writeSegPart(path, gz);
        manifest.chunks.push({ path, sha256: await sha(gz), gzBytes: gz.length, decodedBytes: decoded.length, rows: uids.length, coverage: uids });
        buf = []; bytes = 0; uids = [];
      };
      for (let i = 0; i < rows; i++) {
        const uid = "pk_" + (0x10000000 + i * 7919).toString(16).padStart(20, "0");
        const row = { uid, type: i % 5 ? "note" : "task", title: "Record " + i + " " + words(5, i + 7), props: { status: i % 3 ? "open" : "done", tags: ["t" + (i % 17), "t" + (i % 29)], rev: (i * 31) % 997 }, body: words(90 + (i % 60), i + 1), hlc: [1764200000000 + i, i % 4, "m" + (i % 3)] };
        const line = enc.encode(JSON.stringify(row) + "\n");
        if (bytes + line.length > LIMIT) await flush();
        buf.push(line); bytes += line.length; uids.push(uid);
      }
      await flush();
      const mtext = JSON.stringify(manifest);
      await A().write(P_(`${root}/manifest.json.part`), mtext); await A().rename(P_(`${root}/manifest.json.part`), P_(`${root}/manifest.json`));
      return { build_ms: ms(t0), chunks: manifest.chunks.map((c) => ({ path: c.path, gz: c.gzBytes, decoded: c.decodedBytes, rows: c.rows })), manifestBytes: mtext.length };
    },

    async waLoad() {
      const B = window.__pkBlobs || {};
      if (!B.wajs || !B.wasm) throw new Error("inject wajs and wasm first");
      const t0 = now();
      if (!window.__pkWaModule) new Function(new TextDecoder().decode(Uint8Array.from(atob(B.wajs.join("")), (c) => c.charCodeAt(0))))();
      const wasm = Uint8Array.from(atob(B.wasm.join("")), (c) => c.charCodeAt(0));
      return { wasm, parse_ms: ms(t0) };
    },

    // mode "row": stream decompress, parse and insert each line as it arrives; mode "whole": decode the whole chunk first
    async ckptApply(mode = "row", fts = true, passes = 1) {
      guard();
      const { wasm, parse_ms } = await R.waLoad();
      let t = now();
      const M = await window.__pkWaModule({ wasmBinary: wasm });
      const s = window.__pkWaFactory(M);
      const r = { mode, fts, parse_ms, instantiate_ms: ms(t), heapStart: M.HEAPU8.buffer.byteLength, chunks: [], peakJsHeldBytes: 0 };
      const db = s.open_v2Sync(":memory:");
      const one = (sql) => s.exec(db, sql);
      one("CREATE TABLE records(uid TEXT PRIMARY KEY, type TEXT, title TEXT, props TEXT, body TEXT, hlc TEXT)");
      if (fts) one("CREATE VIRTUAL TABLE fts USING fts5(title, body)");
      const ins = s.statements(db, "INSERT OR REPLACE INTO records VALUES (?,?,?,?,?,?)", { unscoped: true })[0];
      const insF = fts ? s.statements(db, "INSERT INTO fts(rowid, title, body) VALUES (last_insert_rowid(), ?, ?)", { unscoped: true })[0] : 0;
      const put = (row) => {
        s.reset(ins); s.bind_collection(ins, [row.uid, row.type, row.title, JSON.stringify(row.props), row.body, JSON.stringify(row.hlc)]); s.step(ins);
        if (insF) { s.reset(insF); s.bind_collection(insF, [row.title, row.body]); s.step(insF); }
      };
      const manifest = JSON.parse(await A().read(P_(".pk-real/ckpt/manifest.json")));
      const T0 = now(); window.__pkApply = { mode, chunk: -1, started: Date.now() }; r.passMs = [];
      for (let pass = 0; pass < passes; pass++) {
      if (pass > 0 && fts) one("DELETE FROM fts");
      const TP = now();
      for (const [n, c] of manifest.chunks.entries()) {
        window.__pkApply.chunk = n;
        const tc = now();
        const gz = new Uint8Array(await A().readBinary(P_(c.path)));
        if ((await sha(gz)) !== c.sha256) throw new Error("hash mismatch " + c.path);
        let held = gz.length, peak = held, count = 0;
        one("BEGIN");
        if (mode === "row") {
          const reader = new Blob([gz]).stream().pipeThrough(new DecompressionStream("gzip")).pipeThrough(new TextDecoderStream()).getReader();
          let rest = "";
          for (;;) {
            const { value, done } = await reader.read();
            if (done) break;
            rest += value; peak = Math.max(peak, held + rest.length);
            let i;
            while ((i = rest.indexOf("\n")) >= 0) { const line = rest.slice(0, i); rest = rest.slice(i + 1); if (line) { put(JSON.parse(line)); count++; } }
          }
          if (rest.trim()) { put(JSON.parse(rest)); count++; }
        } else {
          const dec = new Uint8Array(await new Response(new Blob([gz]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
          const text = new TextDecoder().decode(dec);
          const lines = text.split("\n").filter(Boolean);
          const objs = lines.map((l) => JSON.parse(l));
          peak = held + dec.length + text.length + lines.reduce((a, l) => a + l.length, 0) + text.length; // bytes, objects ~ as large again
          for (const o of objs) { put(o); count++; }
        }
        one("COMMIT");
        r.peakJsHeldBytes = Math.max(r.peakJsHeldBytes, peak);
        if (pass === 0) r.chunks.push({ n, rows: count, ms: ms(tc), heap: M.HEAPU8.buffer.byteLength });
        await sleep(20);
      }
      r.passMs.push(ms(TP));
      }
      r.apply_ms = ms(T0);
      const q = (sql) => { let out = null; s.exec(db, sql, (row) => { out = row; }); return out; };
      r.count = q("SELECT count(*) FROM records")[0];
      // coverage: every uid the manifest names is present
      let missing = 0; const sel = s.statements(db, "SELECT 1 FROM records WHERE uid = ?", { unscoped: true })[0];
      for (const c of manifest.chunks) for (const u of c.coverage) { s.reset(sel); s.bind_collection(sel, [u]); if (s.step(sel) !== 100) missing++; }
      r.coverageMissing = missing;
      if (fts) { t = now(); r.ftsHits = q("SELECT count(*) FROM fts WHERE fts MATCH 'vault AND sync'")[0]; r.fts_ms = ms(t); }
      t = now(); r.likeHits = q("SELECT count(*) FROM records WHERE body LIKE '%vault sync%'")[0]; r.like_ms = ms(t);
      r.sqliteVersion = q("SELECT sqlite_version()")[0];
      r.compileFts5 = q("SELECT sqlite_compileoption_used('ENABLE_FTS5')")[0];
      r.heapEnd = M.HEAPU8.buffer.byteLength;
      s.finalize(ins); if (insF) s.finalize(insF); s.finalize(sel); s.close(db);
      window.__pkApply.done = Date.now();
      return r;
    },

    // 4. visibilitychange: checkpoint pending work when hidden
    async visStart() {
      guard();
      const root = "pk-real/vis"; await ensureDir(root);
      const V = window.__pkVis = { started: Date.now(), events: [], writes: [], pending: [] };
      for (let i = 0; i < 300; i++) V.pending.push({ uid: "pk_vis_" + i, op: "set", field: "title", value: "edit " + i + " " + "x".repeat(200) });
      const rel = () => Date.now() - V.started;
      V.handler = async () => {
        const st = document.visibilityState; V.events.push([rel(), "visibilitychange", st]);
        if (st !== "hidden") return;
        const n = V.writes.length; const hiddenAt = Date.now();
        // small checkpoint of the pending edits (one segment) then a large 8 MB one, in that order
        try {
          const small = new TextEncoder().encode(JSON.stringify({ n, pending: V.pending }) + "\n");
          const segS = await (async () => { const body = small; const tr = new TextEncoder().encode("\nPKEND " + String(body.length).padStart(12, "0") + " " + (await sha(body)) + "\n"); const a = new Uint8Array(body.length + TRAILER); a.set(body); a.set(tr, body.length); return a; })();
          await writeSegPart(`${root}/pending-${n}.pkj`, segS);
          V.writes.push({ n, kind: "small", bytes: segS.length, hiddenAt: hiddenAt - V.started, doneAfterMs: Date.now() - hiddenAt, stateAtDone: document.visibilityState });
          const big = await makeSeg(8 * 1024 * 1024, 1000 + n);
          await writeSegPart(`${root}/big-${n}.pkj`, big);
          V.writes.push({ n, kind: "big8MB", bytes: big.length, hiddenAt: hiddenAt - V.started, doneAfterMs: Date.now() - hiddenAt, stateAtDone: document.visibilityState });
          await A().write(P_(`${root}/log-${n}.json`), JSON.stringify({ events: V.events, writes: V.writes }));
        } catch (e) { V.writes.push({ n, error: String(e) }); }
      };
      V.other = (e) => V.events.push([rel(), e.type, document.visibilityState]);
      document.addEventListener("visibilitychange", V.handler);
      for (const t of ["pagehide", "pageshow", "freeze", "resume", "blur", "focus"]) window.addEventListener(t, V.other);
      document.addEventListener("freeze", V.other); document.addEventListener("resume", V.other);
      V.tick = setInterval(() => { V.lastTick = rel(); }, 250);
      try { new (findNotice())("pk-real: background Obsidian now (swipe home), wait ~20 s, then return", 8000); } catch (e) {}
      return { armed: true };
    },
    async visCheck() {
      guard();
      const V = window.__pkVis; if (!V) return { error: "no vis state (app was reloaded?)" };
      const root = "pk-real/vis", r = { events: V.events, writes: V.writes, files: {} };
      for (const f of (await A().list(P_(root))).files.sort()) {
        const short = f.split("/").pop();
        r.files[short] = f.endsWith(".pkj") ? await checkSeg(new Uint8Array(await A().readBinary(f))) : (await A().stat(f)).size;
      }
      return r;
    },
    visStop() {
      const V = window.__pkVis; if (!V) return null;
      document.removeEventListener("visibilitychange", V.handler);
      for (const t of ["pagehide", "pageshow", "freeze", "resume", "blur", "focus"]) window.removeEventListener(t, V.other);
      document.removeEventListener("freeze", V.other); document.removeEventListener("resume", V.other);
      clearInterval(V.tick); return { stopped: true };
    },

    // 5. An open note being typed in, and a plugin change at the same moment
    async editSetup() {
      guard();
      await ensureDir("pk-real/edit");
      const files = { "a-process.md": "Note A (Vault.process)\n\nType here:\n", "b-modify.md": "Note B (vault.modify after read)\n\nType here:\n", "c-editor.md": "Note C (editor transaction)\n\nType here:\n" };
      for (const [n, t] of Object.entries(files)) { const p = "pk-real/edit/" + n; const f = app.vault.getAbstractFileByPath(p); if (f) await app.vault.modify(f, t); else await app.vault.create(P_(p), t); }
      const E = window.__pkEdit = { started: Date.now(), runs: {}, tf: {} };
      for (const n of Object.keys(files)) E.tf[n] = app.vault.getAbstractFileByPath("pk-real/edit/" + n);
      const rel = () => Date.now() - E.started;
      const editorFor = (path) => { let ed = null; app.workspace.iterateAllLeaves((l) => { if (l.view?.file?.path === path && l.view.editor) ed = l.view.editor; }); return ed; };
      const how = {
        "a-process.md": async (f) => app.vault.process(f, (t) => t + "PLUGIN-PROCESS-LINE\n"),
        "b-modify.md": async (f) => { const t = await app.vault.read(f); await app.vault.modify(f, t + "PLUGIN-MODIFY-LINE\n"); },
        "c-editor.md": async (f, ed) => { const last = ed.lastLine(); ed.transaction({ changes: [{ from: { line: last, ch: ed.getLine(last).length }, text: (ed.getLine(last).length ? "\n" : "") + "PLUGIN-EDITOR-LINE\n" }] }); },
      };
      E.timer = setInterval(async () => {
        for (const n of Object.keys(files)) {
          if (E.runs[n]) continue;
          const tf = E.tf[n], ed = editorFor(tf.path); if (!ed) continue;
          const p = tf.path, buf = ed.getValue(), disk = await A().read(p);
          if (E.runs[n] || !(buf.length > disk.length && buf.startsWith(disk.trimEnd()))) continue;
          const run = E.runs[n] = { detectedAt: rel(), bufferAtDetect: buf, diskAtDetect: disk, samples: [] };
          try { await how[n](tf, ed); run.changeReturnedAt = rel(); } catch (e) { run.error = String(e); }
          for (const d of [0, 200, 1000, 3000, 6000, 10000]) {
            setTimeout(async () => { const e2 = editorFor(tf.path); run.samples.push({ at: d, path: tf.path, buffer: e2 ? e2.getValue() : null, disk: await A().read(tf.path) }); }, d);
          }
        }
      }, 40);
      try { new (findNotice())("pk-real: open pk-real/edit notes A, B, C in turn and type a few letters in each", 8000); } catch (e) {}
      return { armed: Object.keys(files) };
    },
    async editCheck() {
      guard();
      const E = window.__pkEdit; if (!E) return { error: "no edit state" };
      const out = {};
      for (const [n, run] of Object.entries(E.runs)) {
        const p = E.tf[n].path, finalDisk = await A().read(p);
        let finalBuf = null; app.workspace.iterateAllLeaves((l) => { if (l.view?.file?.path === p && l.view.editor) finalBuf = l.view.editor.getValue(); });
        const marker = { "a-process.md": "PLUGIN-PROCESS-LINE", "b-modify.md": "PLUGIN-MODIFY-LINE", "c-editor.md": "PLUGIN-EDITOR-LINE" }[n];
        const base = run.diskAtDetect, typedAtDetect = run.bufferAtDetect.replace(base.trimEnd(), "");
        out[n] = { ...run, finalDisk, finalBuffer: finalBuf, pluginLineOnDisk: finalDisk.includes(marker), pluginLineInBuffer: finalBuf?.includes(marker) ?? null, bufferEqualsDisk: finalBuf === finalDisk, typedAtDetect };
      }
      return out;
    },
    editStop() { const E = window.__pkEdit; if (E) clearInterval(E.timer); return { stopped: !!E }; },

    // 6. A Component (Plugin's base class) registers listeners, intervals, a DOM event and a worker; then unloads
    async unloadTest() {
      guard();
      const Comp = findComponent(); if (!Comp) return { error: "Component class not found" };
      const r = { componentClass: Comp.name || "(anonymous)", hasPluginGlobal: typeof window.Plugin };
      const cnt = { interval: 0, vault: 0, dom: 0, worker: 0, leaked: 0 };
      const vaultListeners = () => (app.vault._?.create || []).length;
      r.vaultListenersBefore = vaultListeners();
      const c = new Comp(); c.load();
      c.registerInterval(window.setInterval(() => cnt.interval++, 100));
      c.registerEvent(app.vault.on("create", (f) => { if (f.path.startsWith("pk-real/")) cnt.vault++; }));
      c.registerDomEvent(document, "pk-real-test", () => cnt.dom++);
      const w = new Worker(URL.createObjectURL(new Blob(["onmessage = (e) => postMessage(e.data)"], { type: "text/javascript" })));
      w.onmessage = () => cnt.worker++; c.register(() => w.terminate());
      const leak = window.setInterval(() => cnt.leaked++, 100); // control: never registered
      await ensureDir("pk-real/unload");
      await sleep(600); await A().write(P_("pk-real/unload/before.md"), "x"); await app.vault.create(P_("pk-real/unload/before2.md"), "x");
      document.dispatchEvent(new Event("pk-real-test")); w.postMessage(1); await sleep(400);
      r.whileLoaded = { ...cnt }; r.vaultListenersLoaded = vaultListeners();
      c.unload();
      const snap = { ...cnt };
      await sleep(800); await app.vault.create(P_("pk-real/unload/after.md"), "x");
      document.dispatchEvent(new Event("pk-real-test")); try { w.postMessage(2); } catch (e) {} await sleep(600);
      r.afterUnloadDelta = Object.fromEntries(Object.keys(cnt).map((k) => [k, cnt[k] - snap[k]]));
      r.vaultListenersAfter = vaultListeners();
      clearInterval(leak);
      r.verdict = r.afterUnloadDelta.interval === 0 && r.afterUnloadDelta.vault === 0 && r.afterUnloadDelta.dom === 0 && r.afterUnloadDelta.worker === 0 && r.afterUnloadDelta.leaked > 0 && r.vaultListenersAfter === r.vaultListenersBefore;
      return r;
    },

    // 7. Cleanup
    async cleanup() {
      guard();
      try { R.killStop(); } catch (e) {} try { R.visStop(); } catch (e) {} try { R.editStop(); } catch (e) {}
      const removed = [];
      for (const p of ["pk-real", ".pk-real"]) if (await A().exists(p)) { await A().rmdir(P_(p), true); removed.push(p); }
      await sleep(800);
      const left = { pkReal: await A().exists("pk-real"), dotPkReal: await A().exists(".pk-real"), tfiles: app.vault.getAllLoadedFiles().map((f) => f.path), root: (await A().list("")).files.concat((await A().list("")).folders) };
      for (const k of ["__pkBlobs", "__pkWaModule", "__pkWaConst", "__pkWaFactory", "__pkKill", "__pkVis", "__pkEdit", "__pkApply"]) delete window[k];
      return { removed, left };
    },
  };

  function findComponent() {
    const seen = new Set();
    const starts = [app.workspace.activeLeaf?.view, app.workspace, ...Object.values(app.internalPlugins?.plugins || {}).map((p) => p.instance)].filter(Boolean);
    for (const o of starts) {
      let p = Object.getPrototypeOf(o);
      while (p && p !== Object.prototype && !seen.has(p)) {
        seen.add(p);
        const own = Object.getOwnPropertyNames(p);
        if (["registerInterval", "registerEvent", "registerDomEvent", "addChild", "unload", "load", "register"].every((n) => own.includes(n))) return p.constructor;
        p = Object.getPrototypeOf(p);
      }
    }
    return null;
  }
  function findNotice() {
    // Obsidian's Notice constructor is not a global on mobile; find it via a live notice container if present
    if (window.Notice) return window.Notice;
    throw new Error("Notice not available");
  }

  window.pkReal = R;
  return "pkReal loaded";
})()
