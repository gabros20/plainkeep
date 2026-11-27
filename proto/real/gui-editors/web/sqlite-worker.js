// Worker: load the official sqlite-wasm build (jswasm/sqlite3.js, unmodified) and measure both OPFS VFSes.
const phase = new URLSearchParams(location.search).get("phase") || "unnamed";
const R = { phase };

function now() { return performance.now(); }
function step(name) { R.steps = (R.steps || []).concat([name + "@" + Math.round(now())]); postMessage({ partial: true, R }); }

function exercise(db, label) {
  const r = { label };
  const t0 = now();
  db.exec("PRAGMA journal_mode");
  db.exec("CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, phase TEXT, t TEXT)");
  r.rows_before = db.selectValue("SELECT count(*) FROM runs");
  r.phases_before = db.selectValues("SELECT phase FROM runs ORDER BY id");
  db.exec({ sql: "INSERT INTO runs(phase, t) VALUES (?, ?)", bind: [phase, new Date().toISOString()] });
  db.exec("CREATE TABLE IF NOT EXISTS bulk(id INTEGER PRIMARY KEY, body TEXT)");
  const t1 = now();
  db.exec("BEGIN");
  const st = db.prepare("INSERT INTO bulk(body) VALUES (?)");
  for (let i = 0; i < 1000; i++) { st.bind([`record ${i} of phase ${phase} lorem ipsum dolor sit amet`]).stepReset(); }
  st.finalize();
  db.exec("COMMIT");
  r.ms_1000_inserts_one_txn = +(now() - t1).toFixed(1);
  const t2 = now();
  db.exec("BEGIN");
  for (let i = 0; i < 20; i++) { db.exec({ sql: "INSERT INTO runs(phase, t) VALUES (?, ?)", bind: ["single-" + i, ""] }); db.exec("COMMIT"); db.exec("BEGIN"); }
  db.exec("COMMIT");
  r.ms_per_small_commit = +((now() - t2) / 20).toFixed(2);
  const t3 = now();
  r.bulk_rows = db.selectValue("SELECT count(*) FROM bulk");
  r.ms_count = +(now() - t3).toFixed(2);
  try {
    db.exec("CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(body)");
    db.exec({ sql: "INSERT INTO fts(body) VALUES (?)", bind: ["plainkeep records search with fts5 in safari " + phase] });
    r.fts5 = { ok: true, matches: db.selectValue("SELECT count(*) FROM fts WHERE fts MATCH 'safari'") };
  } catch (e) { r.fts5 = { ok: false, error: String(e) }; }
  r.ms_total = +(now() - t0).toFixed(1);
  return r;
}

(async () => {
  try {
    step("start");
    importScripts("jswasm/sqlite3.js");
    step("imported");
    const sqlite3 = await sqlite3InitModule({ print: () => {}, printErr: () => {} });
    step("initialised");
    R.version = sqlite3.version.libVersion;
    R.source_id = sqlite3.version.sourceId;
    R.fts5_compiled = !!sqlite3.capi.sqlite3_compileoption_used("ENABLE_FTS5");
    R.compile_options = [];
    for (let i = 0; ; i++) { const o = sqlite3.capi.sqlite3_compileoption_get(i); if (!o) break; R.compile_options.push(o); }
    R.vfs_list = sqlite3.capi.sqlite3_js_vfs_list();
    R.coi = self.crossOriginIsolated;
    R.createSyncAccessHandle = typeof FileSystemFileHandle !== "undefined" && "createSyncAccessHandle" in FileSystemFileHandle.prototype;
    // memory baseline
    try { const m = new sqlite3.oo1.DB(":memory:"); R.memory = exercise(m, "memory"); m.close(); } catch (e) { R.memory = { error: String(e) }; }
    step("memory-done");
    // "opfs" VFS (needs SharedArrayBuffer + Atomics => cross-origin isolation)
    if (sqlite3.oo1.OpfsDb) {
      try { const d = new sqlite3.oo1.OpfsDb("/pk-opfs.db"); R.opfs = exercise(d, "opfs"); d.close(); }
      catch (e) { R.opfs = { error: String(e) }; }
    } else { R.opfs = { error: "sqlite3.oo1.OpfsDb not installed (no SharedArrayBuffer/Atomics or no OPFS)" }; }
    step("opfs-done");
    // "opfs-sahpool" VFS (no cross-origin isolation needed)
    try {
      const pool = await sqlite3.installOpfsSAHPoolVfs({ name: "opfs-sahpool", directory: "/pk-sahpool" });
      const d = new pool.OpfsSAHPoolDb("/pk-sah.db");
      R.sahpool = exercise(d, "opfs-sahpool");
      R.sahpool.files = pool.getFileNames();
      d.close();
    } catch (e) { R.sahpool = { error: String(e) }; }
    step("sahpool-done");
  } catch (e) { R.fatal = String(e && e.stack || e); }
  postMessage(R);
})();
