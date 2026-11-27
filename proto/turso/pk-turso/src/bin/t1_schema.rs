//! T1: does Turso accept the PKF section 8 schema, and does it behave the same as SQLite?
use pk_turso::*;
use serde_json::{json, Value as J};

#[tokio::main]
async fn main() {
    let mut out = vec![];
    // ---------- DDL acceptance: Turso with no flags, Turso with generated_columns, rusqlite
    for (label, flags) in [("turso-default", false), ("turso+experimental_generated_columns", true)] {
        let p = scratch(&format!("t1/ddl-{label}.db"));
        let _ = std::fs::remove_file(&p);
        let _ = std::fs::remove_file(format!("{}-wal", p.display()));
        let b = if flags { turso_builder(p.to_str().unwrap()) } else { turso::Builder::new_local(p.to_str().unwrap()) };
        let db = b.build().await.unwrap();
        let c = db.connect().unwrap();
        for (name, sql) in SCHEMA_STMTS {
            let r = c.execute(sql, ()).await;
            out.push(json!({"engine": label, "step": name, "ok": r.is_ok(), "error": r.err().map(|e| e.to_string())}));
        }
    }
    {
        let c = rusqlite::Connection::open_in_memory().unwrap();
        for (name, sql) in SCHEMA_STMTS {
            let r = c.execute_batch(sql);
            out.push(json!({"engine": "rusqlite", "step": name, "ok": r.is_ok(), "error": r.err().map(|e| e.to_string())}));
        }
    }
    write_result("t1_ddl.json", &J::Array(out.clone()));
    for o in &out { println!("{o}"); }

    // ---------- behaviour: run the same script against both and compare outputs
    // Each step: (label, sql). Result is rows-as-strings or the error text.
    let script: Vec<(&str, &str)> = vec![
        ("insert-ok", "INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES ('a','Alpha','p/a','{\"type\":\"post\",\"title\":\"T1\",\"kind\":\"article\",\"status\":\"live\"}','b1','r1',0)"),
        ("gen-cols", "SELECT type,title,kind,status FROM records WHERE id='a'"),
        ("gen-cols-missing-key", "INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES ('m','Mu','p/m','{\"type\":\"post\"}','b','r',0)"),
        ("gen-cols-missing-read", "SELECT type,title,kind,status FROM records WHERE id='m'"),
        ("gen-col-filter", "SELECT id FROM records WHERE kind='article'"),
        ("gen-col-json-number", "INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES ('n','Nu','p/n','{\"type\":\"post\",\"title\":12.50,\"kind\":true}','b','r',0)"),
        ("gen-col-json-number-read", "SELECT title,typeof(title),kind,typeof(kind) FROM records WHERE id='n'"),
        ("check-rejects-bad-json", "INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES ('bad','Bad','p/b','{not json','b','r',0)"),
        ("check-rejects-bad-json-update", "UPDATE records SET header='[1,' WHERE id='a'"),
        ("nocase-unique-insert-dup", "INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES ('a2','ALPHA','p/a2','{}','b','r',0)"),
        ("nocase-unique-insert-dup2", "INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES ('a3','alpha','p/a3','{}','b','r',0)"),
        ("nocase-unique-nonascii-ok", "INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES ('e1','Éa','p/e1','{}','b','r',0)"),
        ("nocase-unique-nonascii-dup", "INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES ('e2','éa','p/e2','{}','b','r',0)"),
        ("count-after-rejections", "SELECT count(*) FROM records"),
        ("default-dirty-is-1", "INSERT INTO records(id,slug,path,header,body,rev) VALUES ('d','Dee','p/d','{}','b','r')"),
        ("default-dirty-read", "SELECT dirty FROM records WHERE id='d'"),
        // trigger: same rev + body change => dirty=1
        ("trg-body-same-rev", "UPDATE records SET body='b2' WHERE id='a'"),
        ("trg-body-same-rev-read", "SELECT dirty FROM records WHERE id='a'"),
        ("reset-dirty", "UPDATE records SET dirty=0 WHERE id='a'"),
        ("reset-dirty-read", "SELECT dirty FROM records WHERE id='a'"),
        ("trg-header-same-rev", "UPDATE records SET header='{\"type\":\"post\",\"title\":\"T9\",\"kind\":\"article\",\"status\":\"live\"}' WHERE id='a'"),
        ("trg-header-same-rev-read", "SELECT dirty,title FROM records WHERE id='a'"),
        ("reset-dirty2", "UPDATE records SET dirty=0 WHERE id='a'"),
        // different rev => no dirty
        ("trg-body-new-rev", "UPDATE records SET body='b3', rev='r2' WHERE id='a'"),
        ("trg-body-new-rev-read", "SELECT dirty,rev FROM records WHERE id='a'"),
        // updating an unrelated column must not fire
        ("trg-path-only", "UPDATE records SET path='p/a-moved' WHERE id='a'"),
        ("trg-path-only-read", "SELECT dirty FROM records WHERE id='a'"),
        ("trg-dirty-only-no-recursion", "UPDATE records SET dirty=0, body='b4' WHERE id='a'"),
        ("trg-dirty-only-read", "SELECT dirty FROM records WHERE id='a'"),
        // update with same value for body, same rev: SQLite fires (UPDATE OF lists columns in SET)
        ("trg-body-same-value", "UPDATE records SET dirty=0 WHERE id='a'"),
        ("trg-body-same-value2", "UPDATE records SET body='b4' WHERE id='a'"),
        ("trg-body-same-value-read", "SELECT dirty FROM records WHERE id='a'"),
        // multi-row update
        ("trg-multirow", "UPDATE records SET body=body||'x'"),
        ("trg-multirow-read", "SELECT id,dirty FROM records ORDER BY id"),
        ("index-on-generated", "CREATE INDEX records_type ON records(type, kind)"),
        ("index-on-generated-use", "SELECT id FROM records WHERE type='post' AND kind='article'"),
        ("explain-plan", "EXPLAIN QUERY PLAN SELECT id FROM records WHERE type='post' AND kind='article'"),
        ("explain-plan-slug-nocase", "EXPLAIN QUERY PLAN SELECT id FROM records WHERE slug='alpha' COLLATE NOCASE"),
        ("slug-lookup-nocase", "SELECT id FROM records WHERE slug='alpha' COLLATE NOCASE"),
        ("json_valid-fn", "SELECT json_valid('{\"a\":1}'), json_valid('{a'), json_valid(NULL)"),
        ("json_extract-number-exact", "SELECT json_extract('{\"p\":12345678901234567890.10}', '$.p'), json_extract('{\"p\":1.10}', '$.p')"),
        ("json_extract-array", "SELECT json_extract('{\"t\":[\"x\",\"y\"]}', '$.t'), json_extract('{\"t\":[\"x\",\"y\"]}', '$.t[1]')"),
        ("json_each", "SELECT value FROM json_each('{\"t\":[\"x\",\"y\"]}', '$.t')"),
        ("insert-or-ignore-meta", "INSERT OR IGNORE INTO pkf_meta VALUES ('format','0.4'),('encoding','table/1')"),
        ("meta-read", "SELECT key,value FROM pkf_meta ORDER BY key"),
        ("pragma-integrity", "PRAGMA integrity_check"),
        ("alter-add-col", "ALTER TABLE records ADD COLUMN extra TEXT GENERATED ALWAYS AS (json_extract(header,'$.extra')) VIRTUAL"),
        ("view-typed", "CREATE VIEW v_post AS SELECT id,slug,title FROM records WHERE type='post'"),
        ("view-read", "SELECT count(*) FROM v_post"),
    ];
    let mut results: Vec<(String, J, J)> = vec![];
    // rusqlite
    let rc = rusqlite::Connection::open_in_memory().unwrap();
    for (_, sql) in SCHEMA_STMTS { rc.execute_batch(sql).unwrap(); }
    let mut sq = vec![];
    for (name, sql) in &script {
        let upper = sql.trim_start().to_uppercase();
        let r: Result<Vec<Vec<String>>, String> = if upper.starts_with("SELECT") || upper.starts_with("EXPLAIN") || upper.starts_with("PRAGMA") {
            (|| {
                let mut st = rc.prepare(sql).map_err(|e| e.to_string())?;
                let n = st.column_count();
                let rows = st.query_map([], |r| {
                    Ok((0..n).map(|i| match r.get_ref(i).unwrap() {
                        rusqlite::types::ValueRef::Null => "NULL".to_string(),
                        rusqlite::types::ValueRef::Integer(x) => x.to_string(),
                        rusqlite::types::ValueRef::Real(x) => x.to_string(),
                        rusqlite::types::ValueRef::Text(t) => String::from_utf8_lossy(t).to_string(),
                        rusqlite::types::ValueRef::Blob(b) => format!("blob({})", b.len()),
                    }).collect::<Vec<_>>())
                }).map_err(|e| e.to_string())?;
                rows.collect::<Result<Vec<_>, _>>().map_err(|e| e.to_string())
            })()
        } else {
            rc.execute(sql, []).map(|n| vec![vec![format!("changes={n}")]]).map_err(|e| e.to_string())
        };
        sq.push((name.to_string(), r));
    }
    // turso
    let p = scratch("t1/behaviour.db");
    for suffix in ["", "-wal", "-shm", ".tshm"] { let _ = std::fs::remove_file(format!("{}{suffix}", p.display())); }
    let db = turso_builder(p.to_str().unwrap()).build().await.unwrap();
    let tc = db.connect().unwrap();
    for (name, sql) in SCHEMA_STMTS { if let Err(e) = tc.execute(sql, ()).await { println!("turso schema step {name} failed: {e}"); } }
    let mut tr = vec![];
    for (name, sql) in &script {
        let upper = sql.trim_start().to_uppercase();
        let r: Result<Vec<Vec<String>>, String> = if upper.starts_with("SELECT") || upper.starts_with("EXPLAIN") || upper.starts_with("PRAGMA") {
            turso_rows(&tc, sql).await
        } else {
            tc.execute(sql, ()).await.map(|n| vec![vec![format!("changes={n}")]]).map_err(|e| e.to_string())
        };
        tr.push((name.to_string(), r));
    }
    let mut diffs = 0;
    for ((n, s), (_, t)) in sq.iter().zip(tr.iter()) {
        let same = format!("{s:?}") == format!("{t:?}");
        if !same { diffs += 1; }
        println!("{} {n}\n    sqlite: {s:?}\n    turso : {t:?}", if same { "SAME" } else { "DIFF" });
        results.push((n.clone(), json!({"ok": s.is_ok(), "out": format!("{s:?}")}), json!({"ok": t.is_ok(), "out": format!("{t:?}")})));
    }
    println!("\nsteps={} diffs={diffs}", sq.len());
    write_result("t1_behaviour.json", &json!({"steps": results.iter().map(|(n,s,t)| json!({"step": n, "sqlite": s, "turso": t, "same": s==t})).collect::<Vec<_>>(), "diffs": diffs}));
}
