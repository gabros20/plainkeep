//! T7: Turso FTS (turso 0.9.0-pre.6, because 0.8.4 does not compile with its `fts` feature on stable) vs SQLite FTS5.
use serde_json::json;
use std::time::Instant;

const S: &str = "/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/turso";

fn pct(v: &mut Vec<f64>, p: f64) -> f64 { if v.is_empty() { return 0.0; } v.sort_by(|a, b| a.partial_cmp(b).unwrap()); v[((v.len() - 1) as f64 * p).round() as usize] }
fn sqlite3(db: &str, sql: &str) -> String {
    let o = std::process::Command::new("sqlite3").arg(db).arg(sql).output().unwrap();
    format!("{}{}", String::from_utf8_lossy(&o.stdout), String::from_utf8_lossy(&o.stderr)).trim().to_string()
}
fn files(db: &str) -> Vec<(String, u64)> {
    let p = std::path::Path::new(db);
    let stem = p.file_name().unwrap().to_string_lossy().to_string();
    let mut v: Vec<_> = std::fs::read_dir(p.parent().unwrap()).unwrap().flatten().filter(|e| e.file_name().to_string_lossy().starts_with(&stem)).map(|e| (e.file_name().to_string_lossy().to_string(), e.metadata().unwrap().len())).collect();
    v.sort(); v
}
fn rm(db: &str) { for (n, _) in files(db) { let _ = std::fs::remove_file(std::path::Path::new(db).parent().unwrap().join(n)); } }

#[tokio::main]
async fn main() {
    let notes: Vec<(String, String)> = std::fs::read_to_string(format!("{S}/t7/notes.jsonl")).unwrap().lines().map(|l| { let j: serde_json::Value = serde_json::from_str(l).unwrap(); (j["title"].as_str().unwrap().to_string(), j["body"].as_str().unwrap().to_string()) }).collect();
    let queries: Vec<(String, String)> = std::fs::read_to_string(format!("{S}/t7/queries.tsv")).unwrap().lines().map(|l| { let (a, b) = l.split_once('\t').unwrap(); (a.to_string(), b.to_string()) }).collect();
    let mut rep = json!({"turso_version": "0.9.0-pre.6", "notes": notes.len(), "body_mb": notes.iter().map(|n| n.1.len()).sum::<usize>() as f64 / 1048576.0});

    // ---------------- Turso FTS
    let db = format!("{S}/t7/turso-fts.db");
    rm(&db);
    {
    let d = turso::Builder::new_local(&db).experimental_index_method(true).build().await.unwrap();
    let c = d.connect().unwrap();
    c.execute("CREATE TABLE notes(id INTEGER PRIMARY KEY, title TEXT, body TEXT)", ()).await.unwrap();
    c.execute("BEGIN", ()).await.unwrap();
    let mut st = c.prepare("INSERT INTO notes(id,title,body) VALUES (?,?,?)").await.unwrap();
    let t = Instant::now();
    for (i, (ti, bo)) in notes.iter().enumerate() { st.execute((i as i64, ti.as_str(), bo.as_str())).await.unwrap(); }
    c.execute("COMMIT", ()).await.unwrap();
    rep["turso_insert_10k_ms"] = json!(t.elapsed().as_secs_f64() * 1000.0);
    let t = Instant::now();
    let r = c.execute("CREATE INDEX notes_fts ON notes USING fts(body)", ()).await;
    rep["turso_create_fts_index"] = json!({"ok": r.is_ok(), "error": r.as_ref().err().map(|e| e.to_string()), "ms": t.elapsed().as_secs_f64() * 1000.0});
    let mut per_kind: std::collections::BTreeMap<String, Vec<f64>> = Default::default();
    let mut all = vec![]; let mut qrep = vec![];
    let mut cnt = c.prepare("SELECT count(*) FROM notes").await.unwrap();
    let _ = cnt.query(()).await;
    for (kind, q) in &queries {
        let sql = "SELECT id, fts_score(body, ?1) AS s FROM notes WHERE fts_match(body, ?1) ORDER BY s DESC LIMIT 20";
        let mut times = vec![]; let mut hits = 0i64; let mut err = None;
        for rep_i in 0..6 {
            let t = Instant::now();
            let res: Result<i64, String> = async {
                let mut rows = c.query(sql, (q.as_str(),)).await.map_err(|e| e.to_string())?;
                let mut n = 0; while let Some(_r) = rows.next().await.map_err(|e| e.to_string())? { n += 1; } Ok(n) }.await;
            let el = t.elapsed().as_secs_f64() * 1000.0;
            match res { Ok(n) => { hits = n; if rep_i > 0 { times.push(el); } } Err(e) => { err = Some(e); break; } }
        }
        if err.is_none() { per_kind.entry(kind.clone()).or_default().extend(times.iter().cloned()); all.extend(times.iter().cloned()); }
        qrep.push(json!({"kind": kind, "q": q, "hits_top20": hits, "p50_ms": pct(&mut times.clone(), 0.5), "error": err}));
    }
    rep["turso_queries"] = json!(qrep);
    rep["turso_query_p50_ms"] = json!(pct(&mut all.clone(), 0.5));
    rep["turso_query_p95_ms"] = json!(pct(&mut all.clone(), 0.95));
    rep["turso_query_p95_by_kind_ms"] = json!(per_kind.iter().map(|(k, v)| (k.clone(), pct(&mut v.clone(), 0.95))).collect::<std::collections::BTreeMap<_, _>>());
    // does the index follow writes? (insert + delete, then search)
    c.execute("INSERT INTO notes(id,title,body) VALUES (99999,'x','zzuniqueqq zzuniqueqq')", ()).await.unwrap();
    let mut rows = c.query("SELECT id FROM notes WHERE fts_match(body, 'zzuniqueqq')", ()).await.unwrap();
    let mut got = vec![]; while let Some(r) = rows.next().await.unwrap() { got.push(r.get::<i64>(0).unwrap()); }
    c.execute("DELETE FROM notes WHERE id=99999", ()).await.unwrap();
    let mut rows = c.query("SELECT id FROM notes WHERE fts_match(body, 'zzuniqueqq')", ()).await.unwrap();
    let mut got2 = vec![]; while let Some(r) = rows.next().await.unwrap() { got2.push(r.get::<i64>(0).unwrap()); }
    rep["turso_index_follows_insert_delete"] = json!({"after_insert": got, "after_delete": got2});
    // on a TEXT-PK table with generated columns (the PKF records schema)
    let t = c.execute("CREATE TABLE records(id TEXT PRIMARY KEY, body TEXT NOT NULL, header TEXT, kind TEXT GENERATED ALWAYS AS (json_extract(header,'$.kind')) VIRTUAL)", ()).await;
    let _ = t;
    let r = c.execute("CREATE INDEX records_fts ON records USING fts(body)", ()).await;
    rep["turso_fts_on_text_pk_table_with_generated_col"] = json!({"ok": r.is_ok(), "error": r.err().map(|e| e.to_string())});
    rep["turso_files_while_open"] = json!(files(&db));
    // plain SQLite reading while Turso still holds it open
    rep["sqlite3_while_turso_open_count"] = json!(sqlite3(&db, "SELECT count(*) FROM notes"));
    }
    rep["turso_files_after_close"] = json!(files(&db));
    rep["turso_db_mb_incl_wal"] = json!(files(&db).iter().map(|x| x.1).sum::<u64>() as f64 / 1048576.0);
    // ---------------- can plain SQLite open the file afterwards?
    rep["sqlite3_after"] = json!({
        "integrity_check": sqlite3(&db, "PRAGMA integrity_check"),
        "count_notes": sqlite3(&db, "SELECT count(*) FROM notes"),
        "schema": sqlite3(&db, "SELECT type,name,substr(sql,1,110) FROM sqlite_schema").replace('\n', " // "),
        "write_row": sqlite3(&db, "INSERT INTO notes(id,title,body) VALUES (123456,'t','sqlite wrote this')"),
        "journal_mode": sqlite3(&db, "PRAGMA journal_mode"),
    });
    // after SQLite wrote a row, does Turso still open the file, and does the FTS index see it?
    {
        let d = turso::Builder::new_local(&db).experimental_index_method(true).build().await;
        match d {
            Ok(d) => {
                let c = d.connect().unwrap();
                let mut rows = c.query("SELECT count(*) FROM notes", ()).await.unwrap();
                let n = rows.next().await.unwrap().map(|r| r.get::<i64>(0).unwrap());
                let mut rows = c.query("SELECT id FROM notes WHERE fts_match(body, 'wrote')", ()).await;
                let fts = match rows { Ok(ref mut rs) => { let mut v = vec![]; loop { match rs.next().await { Ok(Some(r)) => v.push(r.get::<i64>(0).unwrap()), Ok(None) => break, Err(e) => { v.push(-1); let _ = e; break } } } format!("{v:?}") } Err(e) => format!("err {e}") };
                rep["turso_reopen_after_sqlite_write"] = json!({"count": n, "fts_finds_sqlite_written_row": fts});
            }
            Err(e) => rep["turso_reopen_after_sqlite_write"] = json!({"open_error": e.to_string()}),
        }
    }
    // Same data, FTS in a *separate* Turso file, main data file written by plain SQLite
    let main_db = format!("{S}/t7/main-plain.db"); rm(&main_db);
    { let c = rusqlite::Connection::open(&main_db).unwrap(); c.execute_batch("CREATE TABLE notes(id INTEGER PRIMARY KEY, title TEXT, body TEXT)").unwrap(); }
    rep["separate_file_design_plain_sqlite_main_ok"] = json!(sqlite3(&main_db, "PRAGMA integrity_check"));

    // ---------------- SQLite FTS5 comparison on the same data
    let fdb = format!("{S}/t7/sqlite-fts5.db"); rm(&fdb);
    let c = rusqlite::Connection::open(&fdb).unwrap();
    c.pragma_update(None, "journal_mode", "WAL").unwrap();
    c.execute_batch("CREATE TABLE notes(id INTEGER PRIMARY KEY, title TEXT, body TEXT); CREATE VIRTUAL TABLE notes_fts USING fts5(body, content='notes', content_rowid='id');").unwrap();
    let t = Instant::now();
    { let tx = c.unchecked_transaction().unwrap();
      { let mut st = tx.prepare("INSERT INTO notes(id,title,body) VALUES (?,?,?)").unwrap(); for (i, (ti, bo)) in notes.iter().enumerate() { st.execute(rusqlite::params![i as i64, ti, bo]).unwrap(); } }
      tx.execute_batch("INSERT INTO notes_fts(rowid, body) SELECT id, body FROM notes").unwrap();
      tx.commit().unwrap(); }
    rep["sqlite_fts5_insert_and_index_10k_ms"] = json!(t.elapsed().as_secs_f64() * 1000.0);
    let mut all = vec![]; let mut per_kind: std::collections::BTreeMap<String, Vec<f64>> = Default::default(); let mut qrep = vec![];
    for (kind, q) in &queries {
        let mut times = vec![]; let mut hits = 0; let mut err = None;
        for rep_i in 0..6 {
            let t = Instant::now();
            let r: Result<i64, String> = (|| { let mut st = c.prepare_cached("SELECT rowid, bm25(notes_fts) FROM notes_fts WHERE notes_fts MATCH ?1 ORDER BY bm25(notes_fts) LIMIT 20").map_err(|e| e.to_string())?;
                let n = st.query_map([q], |_| Ok(())).map_err(|e| e.to_string())?.count() as i64; Ok(n) })();
            let el = t.elapsed().as_secs_f64() * 1000.0;
            match r { Ok(n) => { hits = n; if rep_i > 0 { times.push(el); } } Err(e) => { err = Some(e); break; } }
        }
        if err.is_none() { per_kind.entry(kind.clone()).or_default().extend(times.iter().cloned()); all.extend(times.iter().cloned()); }
        qrep.push(json!({"kind": kind, "q": q, "hits_top20": hits, "p50_ms": pct(&mut times.clone(), 0.5), "error": err}));
    }
    rep["sqlite_fts5_queries"] = json!(qrep);
    rep["sqlite_fts5_query_p50_ms"] = json!(pct(&mut all.clone(), 0.5));
    rep["sqlite_fts5_query_p95_ms"] = json!(pct(&mut all.clone(), 0.95));
    rep["sqlite_fts5_query_p95_by_kind_ms"] = json!(per_kind.iter().map(|(k, v)| (k.clone(), pct(&mut v.clone(), 0.95))).collect::<std::collections::BTreeMap<_, _>>());
    drop(c);
    rep["sqlite_fts5_db_mb"] = json!(files(&fdb).iter().map(|x| x.1).sum::<u64>() as f64 / 1048576.0);
    std::fs::write("../results/t7_fts.json", serde_json::to_string_pretty(&rep).unwrap()).unwrap();
    println!("{}", serde_json::to_string_pretty(&rep).unwrap());
}
