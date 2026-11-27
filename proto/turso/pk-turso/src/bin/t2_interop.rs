//! T2: file interop in both directions, 20k PKF rows, content hash of every row checked.
use pk_turso::*;
use serde_json::json;
use std::collections::HashMap;

const N: usize = 20_000;

fn sqlite_schema(c: &rusqlite::Connection) {
    for (_, s) in SCHEMA_STMTS { c.execute_batch(s).unwrap(); }
    c.execute_batch("INSERT INTO pkf_meta VALUES ('format','0.4'),('encoding','table/1')").unwrap();
}
fn sqlite_insert_all(c: &mut rusqlite::Connection, rows: &[Row]) {
    let tx = c.transaction().unwrap();
    {
        let mut st = tx.prepare("INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES (?,?,?,?,?,?,0)").unwrap();
        for r in rows { st.execute(rusqlite::params![r.id, r.slug, r.path, r.header, r.body, r.rev]).unwrap(); }
    }
    tx.commit().unwrap();
}
/// Verify every row of `db` through rusqlite against `expect` (id -> hash, rev). Returns (rows, mismatches, dirty_rows).
fn verify_sqlite(db: &std::path::Path, expect: &HashMap<String, (String, String)>) -> serde_json::Value {
    let c = rusqlite::Connection::open_with_flags(db, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    let mut st = c.prepare("SELECT id, header, body, rev, dirty, type, title FROM records").unwrap();
    let mut rows = st.query([]).unwrap();
    let (mut n, mut bad, mut dirty, mut gen_bad) = (0, 0, 0, 0);
    let mut seen = std::collections::HashSet::new();
    while let Some(r) = rows.next().unwrap() {
        let id: String = r.get(0).unwrap();
        let h: String = r.get(1).unwrap();
        let b: String = r.get(2).unwrap();
        let rev: String = r.get(3).unwrap();
        let d: i64 = r.get(4).unwrap();
        let ty: Option<String> = r.get(5).unwrap();
        if ty.as_deref() != Some("post") { gen_bad += 1; }
        n += 1;
        if d != 0 { dirty += 1; }
        seen.insert(id.clone());
        match expect.get(&id) {
            Some((hash, erev)) => if &hash_of(&h, &b) != hash || &rev != erev { bad += 1 },
            None => bad += 1,
        }
    }
    let missing = expect.keys().filter(|k| !seen.contains(*k)).count();
    json!({"rows": n, "expected": expect.len(), "hash_or_rev_mismatch": bad, "missing": missing, "dirty_rows": dirty, "generated_col_bad": gen_bad})
}
async fn verify_turso(db: &std::path::Path, expect: &HashMap<String, (String, String)>) -> serde_json::Value {
    let d = turso_builder(db.to_str().unwrap()).build().await.unwrap();
    let c = d.connect().unwrap();
    let mut rows = c.query("SELECT id, header, body, rev, dirty, type FROM records", ()).await.unwrap();
    let (mut n, mut bad, mut dirty, mut gen_bad) = (0, 0, 0, 0);
    let mut seen = std::collections::HashSet::new();
    while let Some(r) = rows.next().await.unwrap() {
        let id: String = r.get(0).unwrap();
        let h: String = r.get(1).unwrap();
        let b: String = r.get(2).unwrap();
        let rev: String = r.get(3).unwrap();
        let dd: i64 = r.get(4).unwrap();
        let ty: Option<String> = r.get(5).ok();
        if ty.as_deref() != Some("post") { gen_bad += 1; }
        n += 1;
        if dd != 0 { dirty += 1; }
        seen.insert(id.clone());
        match expect.get(&id) {
            Some((hash, erev)) => if &hash_of(&h, &b) != hash || &rev != erev { bad += 1 },
            None => bad += 1,
        }
    }
    let missing = expect.keys().filter(|k| !seen.contains(*k)).count();
    json!({"rows": n, "expected": expect.len(), "hash_or_rev_mismatch": bad, "missing": missing, "dirty_rows": dirty, "generated_col_bad": gen_bad})
}
fn expect_of(rows: &[Row]) -> HashMap<String, (String, String)> {
    rows.iter().map(|r| (r.id.clone(), (r.hash.clone(), r.rev.clone()))).collect()
}

/// Turso modifies: update 1000 (CAS), insert 1000, delete 500, in several transactions. Returns the new expected state.
async fn turso_modify(db: &std::path::Path, rows: &[Row], clean_close: bool) -> (Vec<Row>, serde_json::Value) {
    let d = turso_builder(db.to_str().unwrap()).build().await.unwrap();
    let c = d.connect().unwrap();
    let mut state: Vec<Row> = rows.to_vec();
    let mut info = json!({});
    // 1000 CAS updates in one txn
    c.execute("BEGIN", ()).await.unwrap();
    let mut cas_ok = 0;
    for i in 0..1000 {
        let idx = i * 7 + 3;
        let old = state[idx].clone();
        let new = edit_row(&old, "turso");
        let n = c.execute("UPDATE records SET body=?, rev=?, dirty=0 WHERE id=? AND rev=?", (new.body.clone(), new.rev.clone(), old.id.clone(), old.rev.clone())).await.unwrap();
        if n == 1 { cas_ok += 1; state[idx] = new; }
    }
    // stale CAS must fail
    let stale = c.execute("UPDATE records SET body='x' WHERE id=? AND rev='stale'", (state[0].id.clone(),)).await.unwrap();
    c.execute("COMMIT", ()).await.unwrap();
    info["cas_ok"] = json!(cas_ok);
    info["stale_cas_changes"] = json!(stale);
    // 1000 inserts
    let extra = gen_rows(N + 1000, 1, (60, 400));
    c.execute("BEGIN", ()).await.unwrap();
    for r in &extra[N..] {
        c.execute("INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES (?,?,?,?,?,?,0)", (r.id.clone(), r.slug.clone(), r.path.clone(), r.header.clone(), r.body.clone(), r.rev.clone())).await.unwrap();
        state.push(r.clone());
    }
    c.execute("COMMIT", ()).await.unwrap();
    // 500 deletes
    c.execute("BEGIN", ()).await.unwrap();
    let mut gone = std::collections::HashSet::new();
    for i in 0..500 {
        let idx = i * 11 + 1;
        c.execute("DELETE FROM records WHERE id=?", (state[idx].id.clone(),)).await.unwrap();
        gone.insert(state[idx].id.clone());
    }
    c.execute("COMMIT", ()).await.unwrap();
    state.retain(|r| !gone.contains(&r.id));
    // external-style edit (header change without rev change) => trigger must mark dirty
    c.execute("UPDATE records SET header=json_set(header,'$.status','archived') WHERE id=?", (state[5].id.clone(),)).await.unwrap();
    let dirty_after = turso_rows(&c, &format!("SELECT dirty FROM records WHERE id='{}'", state[5].id)).await.unwrap();
    info["trigger_dirty_after_header_edit"] = json!(dirty_after);
    // restore that row to its true state so the expectation stays simple
    let orig = state[5].clone();
    c.execute("UPDATE records SET header=?, dirty=0 WHERE id=?", (orig.header.clone(), orig.id.clone())).await.unwrap();
    info["sidecars_while_open"] = json!(sidecars(db));
    info["header_versions_while_open"] = json!(header_versions(db));
    if clean_close { drop(c); drop(d); }
    else { std::mem::forget(c); std::mem::forget(d); }
    (state, info)
}

#[tokio::main]
async fn main() {
    let mut report = json!({});
    let rows = gen_rows(N, 1, (60, 400)); // ~0.5-2.5 KB bodies
    let expect0 = expect_of(&rows);

    // ================= Direction A: rusqlite/sqlite3 wrote, Turso modifies, sqlite3 checks
    for (label, wal) in [("A-rollback-journal-source", false), ("A-wal-source", true)] {
        let db = scratch(&format!("t2/{label}.db"));
        rm_db(&db);
        {
            let mut c = rusqlite::Connection::open(&db).unwrap();
            if wal { c.pragma_update(None, "journal_mode", "WAL").unwrap(); }
            sqlite_schema(&c);
            sqlite_insert_all(&mut c, &rows);
            if wal { c.pragma_update(None, "wal_checkpoint", "TRUNCATE").ok(); }
        }
        let mut r = json!({"source_header_versions": header_versions(&db), "source_sidecars": sidecars(&db)});
        r["turso_reads_untouched"] = verify_turso(&db, &expect0).await;
        r["sidecars_after_turso_read_only_open"] = json!(sidecars(&db));
        r["header_versions_after_turso_open"] = json!(header_versions(&db));
        let (state, info) = turso_modify(&db, &rows, true).await;
        r["turso_modify"] = info;
        r["sidecars_after_turso_close"] = json!(sidecars(&db));
        r["header_versions_after_turso_modify"] = json!(header_versions(&db));
        let ex = expect_of(&state);
        r["sqlite3_integrity_check"] = json!(sqlite3(&db, "PRAGMA integrity_check"));
        r["sqlite3_journal_mode"] = json!(sqlite3(&db, "PRAGMA journal_mode"));
        r["sqlite3_count"] = json!(sqlite3(&db, "SELECT count(*) FROM records"));
        r["sqlite3_schema_after"] = json!(sqlite3(&db, "SELECT name,type FROM sqlite_schema ORDER BY name").replace('\n', ","));
        r["rusqlite_verify_all_hashes"] = verify_sqlite(&db, &ex);
        r["sidecars_after_sqlite_open"] = json!(sidecars(&db));
        // and SQLite writes again, Turso must still read it
        {
            let c = rusqlite::Connection::open(&db).unwrap();
            c.execute("UPDATE records SET dirty=0 WHERE id=?", [&state[0].id]).unwrap();
        }
        r["sqlite_wrote_again_turso_reads"] = verify_turso(&db, &ex).await;
        r["sqlite3_integrity_final"] = json!(sqlite3(&db, "PRAGMA integrity_check"));
        report[label] = r;
    }

    // ================= Direction B: Turso wrote (cleanly closed), sqlite reads
    {
        let db = scratch("t2/B-turso-written.db");
        rm_db(&db);
        {
            let d = turso_builder(db.to_str().unwrap()).build().await.unwrap();
            let c = d.connect().unwrap();
            for (_, s) in SCHEMA_STMTS { c.execute(s, ()).await.unwrap(); }
            c.execute("INSERT INTO pkf_meta VALUES ('format','0.4'),('encoding','table/1')", ()).await.unwrap();
            c.execute("BEGIN", ()).await.unwrap();
            for r in &rows {
                c.execute("INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES (?,?,?,?,?,?,0)", (r.id.clone(), r.slug.clone(), r.path.clone(), r.header.clone(), r.body.clone(), r.rev.clone())).await.unwrap();
            }
            c.execute("COMMIT", ()).await.unwrap();
            let mut r = json!({});
            r["sidecars_while_open"] = json!(sidecars(&db));
            r["header_versions_while_open"] = json!(header_versions(&db));
            // can sqlite3 read it while Turso still has it open (uncheckpointed WAL)?
            r["sqlite3_while_turso_open_count"] = json!(sqlite3(&db, "SELECT count(*) FROM records"));
            r["sqlite3_while_turso_open_integrity"] = json!(sqlite3(&db, "PRAGMA integrity_check"));
            report["B-turso-written-live"] = r;
            drop(c); drop(d);
        }
        let mut r = json!({"sidecars_after_close": sidecars(&db), "header_versions": header_versions(&db)});
        r["sqlite3_integrity_check"] = json!(sqlite3(&db, "PRAGMA integrity_check"));
        r["sqlite3_journal_mode"] = json!(sqlite3(&db, "PRAGMA journal_mode"));
        r["sqlite3_schema_sql"] = json!(sqlite3(&db, "SELECT name,type FROM sqlite_schema ORDER BY name").replace('\n', ","));
        r["sqlite3_trigger_sql"] = json!(sqlite3(&db, "SELECT sql FROM sqlite_schema WHERE type='trigger'"));
        r["rusqlite_verify_all_hashes"] = verify_sqlite(&db, &expect0);
        // sqlite writes, trigger+generated cols operate natively
        {
            let c = rusqlite::Connection::open(&db).unwrap();
            c.execute("UPDATE records SET body=body||'z' WHERE id=?", [&rows[10].id]).unwrap();
            let d: i64 = c.query_row("SELECT dirty FROM records WHERE id=?", [&rows[10].id], |r| r.get(0)).unwrap();
            r["sqlite_trigger_fires_on_turso_made_trigger_dirty"] = json!(d);
            let dup = c.execute("INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES ('zz',?, 'p','{}','b','r',0)", [rows[3].slug.to_uppercase()]);
            r["sqlite_nocase_unique_rejects_dup"] = json!(dup.is_err());
        }
        r["sidecars_final"] = json!(sidecars(&db));
        report["B-turso-written-closed"] = r;
    }

    // ================= Direction B2: Turso writer killed with SIGKILL mid-session (WAL left behind), then sqlite3 reads
    {
        let db = scratch("t2/B2-turso-killed.db");
        rm_db(&db);
        let exe = std::env::current_exe().unwrap().with_file_name("t3_commit");
        let st = std::process::Command::new(&exe).args(["writer-open-and-spin", db.to_str().unwrap()]).status();
        let _ = st; // helper lives in t3; if absent, B2 is reported by T3 instead
    }
    report["note"] = json!("B2 (killed writer then sqlite3) is covered by T3 crash tests");
    write_result("t2_interop.json", &report);
    println!("{}", serde_json::to_string_pretty(&report).unwrap());
}
