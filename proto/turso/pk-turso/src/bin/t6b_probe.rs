//! T6b: why is a NOCASE slug lookup ~14 ms and a CAS update ~0.24 ms in Turso? Probe variants on a copy of the 100k db.
use pk_turso::*;
use serde_json::json;
use std::time::Instant;

#[tokio::main]
async fn main() {
    let src = scratch("t6/turso-100000.db");
    let dst = scratch("t6b/probe.db");
    rm_db(&dst);
    for (n, _) in sidecars(&src) { let suf = n.strip_prefix("turso-100000.db").unwrap(); std::fs::copy(src.parent().unwrap().join(&n), format!("{}{}", dst.display(), suf)).unwrap(); }
    let d = turso_builder(dst.to_str().unwrap()).build().await.unwrap();
    let c = d.connect().unwrap();
    let n: i64 = turso_rows(&c, "SELECT count(*) FROM records").await.unwrap()[0][0].parse().unwrap();
    let mut rep = json!({"rows": n});
    let ids: Vec<String> = turso_rows(&c, "SELECT id||'|'||slug||'|'||rev FROM records LIMIT 400").await.unwrap().into_iter().map(|r| r[0].clone()).collect();
    async fn time_q(c: &turso::Connection, label: &str, sqls: Vec<String>, rep: &mut serde_json::Value) {
        let mut v = vec![];
        for q in &sqls {
            let t = Instant::now();
            let _ = c.execute(q, ()).await;
            v.push(t.elapsed().as_secs_f64() * 1000.0);
        }
        rep[label] = json!({"p50_ms": pct(&mut v, 0.5), "p95_ms": pct(&mut v, 0.95), "n": sqls.len()});
    }
    async fn time_sel(c: &turso::Connection, label: &str, sqls: Vec<String>, rep: &mut serde_json::Value) {
        let mut v = vec![];
        for q in &sqls {
            let t = Instant::now();
            let _ = turso_rows(c, q).await;
            v.push(t.elapsed().as_secs_f64() * 1000.0);
        }
        rep[label] = json!({"p50_ms": pct(&mut v, 0.5), "p95_ms": pct(&mut v, 0.95), "n": sqls.len()});
    }
    let split = |s: &String| { let p: Vec<&str> = s.split('|').collect(); (p[0].to_string(), p[1].to_string(), p[2].to_string()) };
    let sel = |f: &dyn Fn(&(String, String, String)) -> String| ids.iter().take(200).map(|s| f(&split(s))).collect::<Vec<_>>();
    time_sel(&c, "sel_slug_nocase_collate_on_param", sel(&|(_, sl, _)| format!("SELECT id FROM records WHERE slug = '{}' COLLATE NOCASE", sl.to_uppercase())), &mut rep).await;
    time_sel(&c, "sel_slug_collate_on_column", sel(&|(_, sl, _)| format!("SELECT id FROM records WHERE slug COLLATE NOCASE = '{}'", sl.to_uppercase())), &mut rep).await;
    time_sel(&c, "sel_slug_plain_binary_eq (no collate; cannot use nocase index)", sel(&|(_, sl, _)| format!("SELECT id FROM records WHERE slug = '{sl}'")), &mut rep).await;
    time_sel(&c, "sel_id_eq", sel(&|(id, _, _)| format!("SELECT slug FROM records WHERE id = '{id}'")), &mut rep).await;
    rep["explain_slug_nocase"] = json!(turso_rows(&c, "EXPLAIN SELECT id FROM records WHERE slug = 'post-5' COLLATE NOCASE").await.map(|r| r.iter().map(|x| x[1..3].join(" ")).collect::<Vec<_>>().join(" ; ")).unwrap_or_default().chars().take(900).collect::<String>());
    rep["explain_update_cas"] = json!(turso_rows(&c, "EXPLAIN UPDATE records SET body='x', rev='y', dirty=0 WHERE id='a' AND rev='b'").await.map(|r| r.iter().map(|x| x[1..2].join("")).collect::<Vec<_>>().join(" ")).unwrap_or_default().chars().take(900).collect::<String>());
    // updates
    time_sel(&c, "upd_cas_id_rev_with_trigger_and_nocase_index", ids.iter().take(200).enumerate().map(|(k, s)| { let (id, _, rev) = split(s); format!("UPDATE records SET body='e{k}', rev='nr{k}', dirty=0 WHERE id='{id}' AND rev='{rev}'") }).collect(), &mut rep).await;
    time_sel(&c, "upd_by_id_only", ids.iter().take(200).enumerate().map(|(k, s)| { let (id, _, _) = split(s); format!("UPDATE records SET body='f{k}' WHERE id='{id}'") }).collect(), &mut rep).await;
    time_sel(&c, "upd_dirty_only_no_body_no_trigger", ids.iter().take(200).map(|s| { let (id, _, _) = split(s); format!("UPDATE records SET dirty=0 WHERE id='{id}'") }).collect(), &mut rep).await;
    // drop trigger, then retest
    c.execute("DROP TRIGGER records_external", ()).await.unwrap();
    time_sel(&c, "upd_by_id_only_after_dropping_trigger", ids.iter().take(200).enumerate().map(|(k, s)| { let (id, _, _) = split(s); format!("UPDATE records SET body='g{k}' WHERE id='{id}'") }).collect(), &mut rep).await;
    c.execute("DROP INDEX records_slug", ()).await.unwrap();
    time_sel(&c, "upd_by_id_only_after_dropping_trigger_and_slug_index", ids.iter().take(200).enumerate().map(|(k, s)| { let (id, _, _) = split(s); format!("UPDATE records SET body='h{k}' WHERE id='{id}'") }).collect(), &mut rep).await;
    let _ = time_q;
    write_result("t6b_probe.json", &rep);
    println!("{}", serde_json::to_string_pretty(&rep).unwrap());
}
