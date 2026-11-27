//! T5: can Turso's CDC give the sync module an ordered row-change feed for `records`?
use pk_turso::*;
use serde_json::{json, Value as J};

async fn dump(c: &turso::Connection, sql: &str) -> Vec<Vec<String>> {
    match turso_rows(c, sql).await { Ok(r) => r, Err(e) => vec![vec![format!("ERR {e}")]] }
}

#[tokio::main]
async fn main() {
    let p = scratch("t5/cdc.db");
    rm_db(&p);
    let ps = p.to_str().unwrap();
    let d = turso_builder(ps).build().await.unwrap();
    let a = d.connect().unwrap(); // capturing connection
    let b = d.connect().unwrap(); // plain connection, same process
    for (_, s) in SCHEMA_STMTS { a.execute(s, ()).await.unwrap(); }
    let mut rep = json!({});
    for pragma in ["PRAGMA capture_data_changes_conn('full')", "PRAGMA capture_data_changes_conn('off')"] {
        let r = turso_rows(&a, pragma).await;
        rep["pragma_probe"][pragma] = json!(format!("{r:?}"));
    }
    rep["enable"] = json!(format!("{:?}", turso_rows(&a, "PRAGMA capture_data_changes_conn('full')").await));
    rep["cdc_table_schema"] = json!(dump(&a, "SELECT sql FROM sqlite_schema WHERE name LIKE 'turso_cdc%'").await);
    rep["pragma_read_back"] = json!(dump(&a, "PRAGMA capture_data_changes_conn").await);

    let r = gen_rows(6, 5, (5, 10));
    let ins = "INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES (?,?,?,?,?,?,0)";
    // 1: single insert (autocommit)
    a.execute(ins, (r[0].id.clone(), r[0].slug.clone(), r[0].path.clone(), r[0].header.clone(), r[0].body.clone(), r[0].rev.clone())).await.unwrap();
    // 2: multi-row txn: 2 inserts + update + delete
    a.execute("BEGIN", ()).await.unwrap();
    for x in &r[1..3] { a.execute(ins, (x.id.clone(), x.slug.clone(), x.path.clone(), x.header.clone(), x.body.clone(), x.rev.clone())).await.unwrap(); }
    a.execute("UPDATE records SET body='edited', rev='r-new' WHERE id=?", (r[0].id.clone(),)).await.unwrap();
    a.execute("DELETE FROM records WHERE id=?", (r[1].id.clone(),)).await.unwrap();
    a.execute("COMMIT", ()).await.unwrap();
    // 3: rolled-back txn must not appear
    a.execute("BEGIN", ()).await.unwrap();
    a.execute(ins, (r[3].id.clone(), r[3].slug.clone(), r[3].path.clone(), r[3].header.clone(), r[3].body.clone(), r[3].rev.clone())).await.unwrap();
    a.execute("ROLLBACK", ()).await.unwrap();
    // 4: external-style edit, trigger fires a nested UPDATE dirty=1
    a.execute("UPDATE records SET header=json_set(header,'$.status','archived') WHERE id=?", (r[0].id.clone(),)).await.unwrap();
    // 5: write through the other connection (not capturing)
    b.execute(ins, (r[4].id.clone(), r[4].slug.clone(), r[4].path.clone(), r[4].header.clone(), r[4].body.clone(), r[4].rev.clone())).await.unwrap();
    // 6: constraint failure statement inside a txn
    a.execute("BEGIN", ()).await.unwrap();
    let _ = a.execute(ins, (r[5].id.clone(), r[0].slug.clone(), "p".to_string(), "{}".to_string(), "b".to_string(), "r".to_string())).await;
    a.execute("COMMIT", ()).await.unwrap();
    // 7: bulk update of many rows
    a.execute("UPDATE records SET path='moved/'||path", ()).await.unwrap();

    let cols = dump(&a, "SELECT name FROM pragma_table_info('turso_cdc')").await;
    rep["cdc_columns"] = json!(cols);
    let rows = dump(&a, "SELECT change_id, change_txn_id, change_type, table_name, id, typeof(before), typeof(after), typeof(updates) FROM turso_cdc ORDER BY change_id").await;
    rep["feed_raw"] = json!(rows);
    for r in &rows { println!("{r:?}"); }
    // decoded images
    rep["decode_with_table_columns_json_array_on_generated_table"] = json!(dump(&a, "SELECT bin_record_json_object(table_columns_json_array('records'), after) FROM turso_cdc WHERE change_type=1 LIMIT 1").await);
    rep["table_columns_json_array"] = json!(dump(&a, "SELECT table_columns_json_array('records')").await);
    let dec = dump(&a, "SELECT change_id, change_type, id, bin_record_json_object('[\"id\",\"slug\",\"path\",\"header\",\"body\",\"rev\",\"dirty\"]', before), bin_record_json_object('[\"id\",\"slug\",\"path\",\"header\",\"body\",\"rev\",\"dirty\"]', after) FROM turso_cdc WHERE table_name='records' ORDER BY change_id").await;
    println!("DECRAW {dec:?}");
    rep["feed_decoded_before_after"] = json!(dec.iter().filter(|r| r.len() >= 5).map(|r| json!({"change_id": r[0], "type": r[1], "id": r[2], "before": r[3].chars().take(220).collect::<String>(), "after": r[4].chars().take(220).collect::<String>()})).collect::<Vec<_>>());
    rep["decode_raw_first"] = json!(dec.first().map(|r| r.join(" | ")));

    let upd = dump(&a, "SELECT change_id, bin_record_json_object('[\"id\",\"slug\",\"path\",\"header\",\"body\",\"rev\",\"dirty\"]', updates) FROM turso_cdc WHERE change_type=0 AND updates IS NOT NULL ORDER BY change_id").await;
    rep["feed_updates_column"] = json!(upd.iter().map(|r| json!([r[0], r[1].chars().take(200).collect::<String>()])).collect::<Vec<_>>());
    // does the plain (non-capturing) connection also see the feed table? yes, it is an ordinary table
    rep["plain_conn_sees_feed"] = json!(dump(&b, "SELECT count(*) FROM turso_cdc").await);
    // pragma is per-connection: a new connection captures nothing until enabled
    let cnew = d.connect().unwrap();
    cnew.execute("UPDATE records SET dirty=0 WHERE id=?", (r[0].id.clone(),)).await.unwrap();
    rep["new_connection_write_captured"] = json!(dump(&b, "SELECT count(*) FROM turso_cdc").await);
    // consumer pattern: read after a cursor, then prune
    let cursor = dump(&a, "SELECT max(change_id) FROM turso_cdc").await;
    rep["max_change_id"] = json!(cursor);
    // plain SQLite can read the feed table (rows from a closed copy)
    drop(a); drop(b); drop(cnew); drop(d);
    rep["sqlite3_reads_feed_after_close"] = json!(sqlite3(&p, "SELECT count(*), group_concat(DISTINCT change_type) FROM turso_cdc"));
    rep["sqlite3_integrity"] = json!(sqlite3(&p, "PRAGMA integrity_check"));
    rep["sqlite3_schema_cdc_tables"] = json!(sqlite3(&p, "SELECT name FROM sqlite_schema WHERE name LIKE 'turso%'").replace('\n', ","));
    // a sqlite3 write is NOT captured, and sqlite3-side deletes/inserts of the feed table are possible
    let before = sqlite3(&p, "SELECT count(*) FROM turso_cdc");
    let _ = sqlite3(&p, "UPDATE records SET body='by sqlite3' WHERE id=(SELECT id FROM records LIMIT 1)");
    let after = sqlite3(&p, "SELECT count(*) FROM turso_cdc");
    rep["sqlite3_write_captured"] = json!({"feed_rows_before": before, "feed_rows_after": after});
    // reopen with Turso: feed persists, capture is off by default on the new connection
    let d2 = turso_builder(ps).build().await.unwrap();
    let c2 = d2.connect().unwrap();
    c2.execute("UPDATE records SET dirty=0 WHERE id=(SELECT id FROM records LIMIT 1)", ()).await.unwrap();
    let after2 = dump(&c2, "SELECT count(*) FROM turso_cdc").await;
    rep["reopen_new_conn_capture_default_off"] = json!({"rows_before": after, "rows_after": after2});
    // throughput cost of capture: 5000 single-row updates with and without
    let n = 3000usize;
    let c3 = d2.connect().unwrap();
    let t = std::time::Instant::now();
    c3.execute("BEGIN", ()).await.unwrap();
    for i in 0..n { c3.execute("UPDATE records SET dirty=0 WHERE id=(SELECT id FROM records LIMIT 1 OFFSET ?)", (i as i64 % 2,)).await.unwrap(); }
    c3.execute("COMMIT", ()).await.unwrap();
    let off = t.elapsed().as_secs_f64();
    let _ = turso_rows(&c3, "PRAGMA capture_data_changes_conn('full')").await;
    let t = std::time::Instant::now();
    c3.execute("BEGIN", ()).await.unwrap();
    for i in 0..n { c3.execute("UPDATE records SET dirty=0 WHERE id=(SELECT id FROM records LIMIT 1 OFFSET ?)", (i as i64 % 2,)).await.unwrap(); }
    c3.execute("COMMIT", ()).await.unwrap();
    let on = t.elapsed().as_secs_f64();
    rep["capture_overhead_3000_updates_one_txn_s"] = json!({"off": off, "on_full": on});
    write_result("t5_cdc.json", &rep);
    println!("{}", serde_json::to_string_pretty(&rep).unwrap());
}
