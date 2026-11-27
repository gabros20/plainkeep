# Turso 0.8.4 vs rusqlite/SQLite 3.54 for vault.sqlite (data in the sibling *.json)
| Test | Result |
|---|---|
| Build | turso 0.8.4 default features (fts) do NOT compile on Rust 1.100 stable; use default-features=false. 0.9.0-pre.6 builds with fts. |
| T1 schema | Accepted only with Builder::experimental_generated_columns(true). Then 42/49 probes identical; diffs: error-text prefix, DDL changes(), EXPLAIN. Generated cols, trigger, json_valid CHECK, NOCASE unique all correct. |
| T2 interop | 20k rows both directions, 0 hash mismatches, integrity ok. Turso converts a rollback-journal db to WAL on open. Only -wal sidecar by default. |
| T3 crash | 90 kill -9 runs Turso + 45 rusqlite: 0 torn, 0 lost acked commits, read by Turso and sqlite3 in both orders. |
| T4 concurrency | Default: 2nd Turso process refused (file locked). multiprocess_wal (.tshm): 2 Turso procs fine; mixed with SQLite: corrupt/panic 6/6. Default Turso+SQLite: no failures 6/6 (unsupported). MVCC: file unreadable by SQLite (header 255/255), not multi-process. |
| T5 CDC | Works, per-connection only (see t5_cdc.json). |
| T6 speed | see t6_speed.json: CAS 0.24 ms vs 0.01-0.04; slug NOCASE lookup 14-16 ms (index unused) vs 3 us; RSS 2-3.4x. |
| T7 FTS | 0.9.0-pre.6 only. Works, p95 0.8 ms; prefix unsupported; SQLite cannot open the file afterwards. |
| T8 wasm | 11.6 MB (3.9 MB gz), needs shared memory + SAB + cross-origin isolation + Worker + OPFS. Plain Chrome page (no SAB): DataCloneError. |
