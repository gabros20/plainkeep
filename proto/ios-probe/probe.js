// plainkeep iOS probe: run inside Obsidian on an iPhone through phone_eval.py.
// Defines window.pkProbe. Every step refuses to run unless the open vault is the test vault
// (name "Test" or "pk-ios-probe", stored in the app's own Documents folder, not iCloud).
// It only writes under pk-probe/ and .pk-probe/ in that vault.
(() => {
  const SQLJS = "https://cdnjs.cloudflare.com/ajax/libs/sql.js/1.10.3/";
  const A = () => app.vault.adapter;
  const now = () => performance.now();
  const ms = (t) => Math.round((now() - t) * 10) / 10;

  function guard() {
    const name = app.vault.getName(), base = A().basePath || "";
    if (!["Test", "pk-ios-probe"].includes(name)) throw new Error("refusing: open vault is " + name);
    if (/icloud|Mobile Documents/i.test(base)) throw new Error("refusing: vault is in iCloud: " + base);
    const foreign = app.vault.getAllLoadedFiles().map(f => f.path)
      .filter(p => p !== "/" && !p.startsWith("pk-probe"));
    if (foreign.length) throw new Error("refusing: vault has files not made by the probe: " + foreign.slice(0, 5));
    return { name, base };
  }

  async function sha(buf) {
    const d = await crypto.subtle.digest("SHA-256", buf);
    return [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, "0")).join("");
  }

  async function ensureDir(p) { if (!(await A().exists(p))) await A().mkdir(p); }

  let SQL = null;
  async function loadSql() {
    if (SQL) return { cached: true };
    const t0 = now();
    const js = await (await fetch(SQLJS + "sql-wasm.js")).text();
    const wasm = new Uint8Array(await (await fetch(SQLJS + "sql-wasm.wasm")).arrayBuffer());
    const tFetch = ms(t0);
    const t1 = now();
    const mod = { exports: {} };
    new Function("module", "exports", js)(mod, mod.exports);
    const init = mod.exports.default || mod.exports;
    SQL = await init({ wasmBinary: wasm });
    return { fetch_ms: tFetch, instantiate_ms: ms(t1), wasm_bytes: wasm.length };
  }

  function words(n, seed) {
    const W = "note link source vault record graph sync table index search media capture review plan task idea alpha beta gamma delta".split(" ");
    let x = seed, out = [];
    for (let i = 0; i < n; i++) { x = (x * 1103515245 + 12345) & 0x7fffffff; out.push(W[x % W.length]); }
    return out.join(" ");
  }

  const P = {
    async env() {
      const g = guard();
      const r = { vault: g, ua: navigator.userAgent, href: location.href, secure: isSecureContext,
        crossOriginIsolated: self.crossOriginIsolated, sab: typeof SharedArrayBuffer, wasm: typeof WebAssembly,
        deviceMemory: navigator.deviceMemory ?? null, hw: navigator.hardwareConcurrency };
      try { r.estimate = await navigator.storage.estimate(); } catch (e) { r.estimate = String(e); }
      try { r.persisted = await navigator.storage.persisted(); } catch (e) { r.persisted = String(e); }
      try {
        const w = new Worker(URL.createObjectURL(new Blob(["postMessage(typeof FileSystemSyncAccessHandle)"], { type: "text/javascript" })));
        r.blobWorker = await new Promise((res) => { w.onmessage = (e) => res("ok; worker sees FileSystemSyncAccessHandle: " + e.data); w.onerror = (e) => res("error: " + e.message); setTimeout(() => res("timeout"), 3000); });
        w.terminate();
      } catch (e) { r.blobWorker = "throws: " + e; }
      try {
        const root = await navigator.storage.getDirectory();
        const fh = await root.getFileHandle("pk-probe-opfs.txt", { create: true });
        let how = "none";
        if (fh.createWritable) { const w = await fh.createWritable(); await w.write("hello"); await w.close(); how = "createWritable"; }
        const txt = await (await fh.getFile()).text();
        r.opfs = { ok: true, write: how, readBack: txt };
        const code = `onmessage = async () => { try { const root = await navigator.storage.getDirectory(); const fh = await root.getFileHandle("pk-probe-sync.bin", {create:true}); const h = await fh.createSyncAccessHandle(); h.write(new Uint8Array([1,2,3]), {at:0}); h.flush(); const n = h.getSize(); h.close(); postMessage("ok size " + n); } catch (e) { postMessage("error: " + e); } }`;
        const w2 = new Worker(URL.createObjectURL(new Blob([code], { type: "text/javascript" })));
        r.opfs.syncAccessHandle = await new Promise((res) => { w2.onmessage = (e) => res(e.data); w2.onerror = (e) => res("worker error " + e.message); w2.postMessage(1); setTimeout(() => res("timeout"), 4000); });
        w2.terminate();
        await root.removeEntry("pk-probe-opfs.txt").catch(() => {});
        await root.removeEntry("pk-probe-sync.bin").catch(() => {});
      } catch (e) { r.opfs = { ok: false, error: String(e) }; }
      try {
        r.indexedDB = await new Promise((res) => { const q = indexedDB.open("pk-probe-idb", 1); q.onupgradeneeded = () => q.result.createObjectStore("s"); q.onsuccess = () => { q.result.close(); res("ok"); }; q.onerror = () => res("error " + q.error); });
      } catch (e) { r.indexedDB = "throws " + e; }
      return r;
    },

    async sqlite(targetMB) {
      guard();
      const r = { targetMB, load: await loadSql() };
      const db = new SQL.Database();
      let t = now();
      db.run("PRAGMA journal_mode=OFF; CREATE TABLE records(id TEXT PRIMARY KEY, slug TEXT, header TEXT, body TEXT)");
      try { db.run("CREATE VIRTUAL TABLE fts USING fts5(title, body)"); r.fts5 = true; } catch (e) { r.fts5 = "no: " + e.message; }
      const rows = Math.round(targetMB * 1024 * 1024 / 1500);
      db.run("BEGIN");
      const ins = db.prepare("INSERT INTO records VALUES (?,?,?,?)");
      const insF = r.fts5 === true ? db.prepare("INSERT INTO fts VALUES (?,?)") : null;
      for (let i = 0; i < rows; i++) {
        const body = words(120 + (i % 80), i + 1);
        ins.run(["pk_" + i, "post-" + i, JSON.stringify({ type: "post", id: "pk_" + i, title: "Post " + i, tags: ["a", "b"] }), body]);
        if (insF) insF.run(["Post " + i, body]);
      }
      ins.free(); if (insF) insF.free();
      db.run("COMMIT");
      r.rows = rows; r.build_ms = ms(t);
      t = now(); const bytes = db.export(); r.export_ms = ms(t); r.bytes = bytes.length; db.close();
      const h1 = await sha(bytes);
      await ensureDir("pk-probe");
      t = now(); await A().writeBinary("pk-probe/vault.sqlite", bytes.buffer); r.writeBinary_ms = ms(t);
      t = now(); const back = await A().readBinary("pk-probe/vault.sqlite"); r.readBinary_ms = ms(t);
      r.sameBytes = (await sha(back)) === h1;
      t = now(); const db2 = new SQL.Database(new Uint8Array(back)); r.open_ms = ms(t);
      t = now(); r.count = db2.exec("SELECT count(*) FROM records")[0].values[0][0]; r.count_ms = ms(t);
      t = now(); r.likeHits = db2.exec("SELECT count(*) FROM records WHERE body LIKE '%vault sync%'")[0].values[0][0]; r.like_ms = ms(t);
      if (r.fts5 === true) { t = now(); r.ftsHits = db2.exec("SELECT count(*) FROM fts WHERE fts MATCH 'vault AND sync'")[0].values[0][0]; r.fts_ms = ms(t); }
      t = now(); db2.run("UPDATE records SET body = body || ' edited' WHERE id = 'pk_7'"); r.update_ms = ms(t);
      db2.close();
      return r;
    },

    async adapter() {
      guard();
      const d = "pk-probe/adapter", r = {};
      await ensureDir("pk-probe"); await ensureDir(d);
      await A().write(d + "/a.txt", "A"); await A().write(d + "/b.txt", "B");
      try { await A().rename(d + "/a.txt", d + "/b.txt"); r.renameOntoExisting = "no error"; } catch (e) { r.renameOntoExisting = "error: " + e; }
      r.afterRename = { a: await A().exists(d + "/a.txt"), b: (await A().exists(d + "/b.txt")) ? await A().read(d + "/b.txt") : null };
      await A().write(d + "/c.txt", "C");
      try { await A().copy(d + "/c.txt", d + "/b.txt"); r.copyOntoExisting = "no error"; } catch (e) { r.copyOntoExisting = "error: " + e; }
      r.afterCopy = (await A().exists(d + "/b.txt")) ? await A().read(d + "/b.txt") : null;
      try { await ensureDir(".pk-probe"); await A().write(".pk-probe/x.json", "{}"); r.dotFolder = { write: "ok", read: await A().read(".pk-probe/x.json"), list: (await A().list(".pk-probe")).files }; } catch (e) { r.dotFolder = "error: " + e; }
      try { r.stat = await A().stat(d + "/c.txt"); } catch (e) { r.stat = "error " + e; }
      r.appendBinary = typeof A().appendBinary;
      try { await A().append(d + "/log.txt", "1\n"); await A().append(d + "/log.txt", "2\n"); r.append = await A().read(d + "/log.txt"); } catch (e) { r.append = "error: " + e; }
      r.sqliteIsTFile = !!app.vault.getAbstractFileByPath("pk-probe/vault.sqlite");
      return r;
    },

    // Kill test: loop rewriting files until the app is force-quit, then check() after relaunch.
    // A: writeBinary over the same file (is it ever torn?). B: our swap protocol (.next, remove, rename).
    // C: new immutable segment files with a trailer (is a partial one detectable?).
    async killStart(mb = 8) {
      guard();
      await ensureDir("pk-probe"); await ensureDir("pk-probe/kill"); await ensureDir("pk-probe/kill/segments");
      const size = mb * 1024 * 1024;
      const make = (gen) => { const b = new Uint8Array(size); b.fill(gen % 251); new DataView(b.buffer).setUint32(0, gen); return b; };
      window.__pkKill = { running: true, gen: 0, until: Date.now() + 600000 };
      (async () => {
        let gen = 0;
        while (window.__pkKill.running && Date.now() < window.__pkKill.until) {
          gen++;
          const b = make(gen);
          await A().writeBinary("pk-probe/kill/direct.bin", b.buffer);
          await A().writeBinary("pk-probe/kill/swap.bin.next", b.buffer);
          if (await A().exists("pk-probe/kill/swap.bin")) await A().remove("pk-probe/kill/swap.bin");
          await A().rename("pk-probe/kill/swap.bin.next", "pk-probe/kill/swap.bin");
          const seg = new TextEncoder().encode(JSON.stringify({ gen, pad: "x".repeat(200000) }) + "\n");
          const trailer = new TextEncoder().encode(JSON.stringify({ count: 1, sha256: await sha(seg) }) + "\n");
          const all = new Uint8Array(seg.length + trailer.length); all.set(seg); all.set(trailer, seg.length);
          await A().writeBinary(`pk-probe/kill/segments/${String(gen).padStart(6, "0")}.pkj`, all.buffer);
          const old = `pk-probe/kill/segments/${String(gen - 20).padStart(6, "0")}.pkj`;
          if (gen > 20 && await A().exists(old)) await A().remove(old);
          window.__pkKill.gen = gen;
        }
      })();
      return { started: true, mb };
    },
    killStatus() { return window.__pkKill || null; },
    killStop() { if (window.__pkKill) window.__pkKill.running = false; return window.__pkKill; },
    async killCheck(mb = 8) {
      guard();
      const check = async (p) => {
        if (!(await A().exists(p))) return { exists: false };
        const b = new Uint8Array(await A().readBinary(p));
        if (b.length < 4) return { exists: true, bytes: b.length, torn: true };
        const gen = new DataView(b.buffer).getUint32(0), fill = gen % 251;
        let bad = 0; for (let i = 4; i < b.length; i += 4093) if (b[i] !== fill) bad++;
        return { exists: true, bytes: b.length, gen, consistent: bad === 0 && b.length === mb * 1024 * 1024 };
      };
      const r = { direct: await check("pk-probe/kill/direct.bin"), swap: await check("pk-probe/kill/swap.bin"), swapNext: await check("pk-probe/kill/swap.bin.next") };
      const segs = (await A().list("pk-probe/kill/segments")).files.sort();
      let complete = 0, incomplete = [];
      for (const s of segs.slice(-5)) {
        const txt = await A().read(s); const lines = txt.split("\n").filter(Boolean);
        let ok = false;
        try { const t = JSON.parse(lines[lines.length - 1]); ok = t.count === 1 && t.sha256 === await sha(new TextEncoder().encode(lines[0] + "\n")); } catch (e) {}
        if (ok) complete++; else incomplete.push(s.split("/").pop() + " (" + txt.length + " bytes)");
      }
      r.segments = { total: segs.length, lastChecked: Math.min(5, segs.length), complete, incomplete };
      return r;
    },

    // Suspend test: an IndexedDB write and a timer every 200 ms; background the app, come back, read status.
    async suspendStart() {
      guard();
      const db = await new Promise((res, rej) => { const q = indexedDB.open("pk-probe-idb", 1); q.onupgradeneeded = () => q.result.createObjectStore("s"); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
      const S = window.__pkSusp = { started: Date.now(), ticks: 0, idbOk: 0, idbErr: [], maxGapMs: 0, last: Date.now(), visibility: [] };
      document.addEventListener("visibilitychange", () => S.visibility.push([Date.now() - S.started, document.visibilityState]));
      S.saver = setInterval(() => { const { timer, saver, ...rest } = S; A().write("pk-probe/suspend.json", JSON.stringify({ ...rest, idbErr: rest.idbErr.slice(0, 5), idbErrCount: rest.idbErr.length, savedAt: Date.now() - S.started })).catch(() => {}); }, 1000);
      S.timer = setInterval(() => {
        const n = Date.now(); S.maxGapMs = Math.max(S.maxGapMs, n - S.last); S.last = n; S.ticks++;
        try {
          const tx = db.transaction("s", "readwrite"); tx.objectStore("s").put(n, "t");
          tx.oncomplete = () => S.idbOk++; tx.onerror = () => S.idbErr.push(String(tx.error)); tx.onabort = () => S.idbErr.push("abort " + String(tx.error));
        } catch (e) { if (S.idbErr.length < 20) S.idbErr.push("throw " + e.name + ": " + e.message); }
      }, 200);
      return { started: true };
    },
    suspendStatus() { const S = window.__pkSusp; if (!S) return null; const { timer, saver, ...rest } = S; return { ...rest, idbErr: rest.idbErr.slice(0, 5), idbErrCount: rest.idbErr.length, elapsedMs: Date.now() - S.started }; },
    suspendStop() { const S = window.__pkSusp; if (S) { clearInterval(S.timer); clearInterval(S.saver); } return P.suspendStatus(); },
    async suspendSaved() { return (await A().exists("pk-probe/suspend.json")) ? JSON.parse(await A().read("pk-probe/suspend.json")) : null; },

    async cleanup() {
      guard();
      for (const p of ["pk-probe", ".pk-probe"]) if (await A().exists(p)) await A().rmdir(p, true);
      try { indexedDB.deleteDatabase("pk-probe-idb"); } catch (e) {}
      return { cleaned: true, left: app.vault.getAllLoadedFiles().map(f => f.path) };
    },
  };
  window.pkProbe = P;
  return "pkProbe loaded";
})()
