//! T6: speed against rusqlite. `t6_speed one <engine> <n> <rep>` prints one JSON line (fresh process, own peak RSS).
//! `t6_speed run` drives every engine x size x 5 reps and writes medians.
use pk_turso::*;
use serde_json::{json, Value as J};
use std::time::Instant;

fn ms(t: Instant) -> f64 { t.elapsed().as_secs_f64() * 1000.0 }

struct Out(serde_json::Map<String, J>);
impl Out { fn put(&mut self, k: &str, v: f64) { self.0.insert(k.into(), json!((v * 1000.0).round() / 1000.0)); } }

fn lat(mut v: Vec<f64>) -> (f64, f64) { (pct(&mut v, 0.5), pct(&mut v, 0.95)) }

const INS: &str = "INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES (?,?,?,?,?,?,0)";
const CAS: &str = "UPDATE records SET body=?, rev=?, dirty=0 WHERE id=? AND rev=?";
const Q_JSON: &str = "SELECT count(*) FROM records WHERE json_extract(header,'$.status')='live' AND json_extract(header,'$.kind')='note'";
const Q_GEN: &str = "SELECT count(*) FROM records WHERE status='live' AND kind='note'";

async fn one_turso(n: usize, rows: &[Row], o: &mut Out) {
    let p = scratch(&format!("t6/turso-{n}.db"));
    rm_db(&p);
    let d = turso_builder(p.to_str().unwrap()).build().await.unwrap();
    let c = d.connect().unwrap();
    for (_, s) in SCHEMA_STMTS { c.execute(s, ()).await.unwrap(); }
    let t = Instant::now();
    c.execute("BEGIN", ()).await.unwrap();
    let mut st = c.prepare(INS).await.unwrap();
    for r in rows { st.execute((r.id.as_str(), r.slug.as_str(), r.path.as_str(), r.header.as_str(), r.body.as_str(), r.rev.as_str())).await.unwrap(); }
    c.execute("COMMIT", ()).await.unwrap();
    o.put("insert_one_txn_ms", ms(t));
    o.put("insert_rows_per_s", n as f64 / (ms(t) / 1000.0));
    let sz: u64 = sidecars(&p).iter().map(|x| x.1).sum();
    o.put("size_mb_db_plus_wal_after_insert", sz as f64 / 1048576.0);
    let _ = turso_rows(&c, "PRAGMA wal_checkpoint(TRUNCATE)").await;
    let sz: u64 = sidecars(&p).iter().map(|x| x.1).sum();
    o.put("size_mb_after_checkpoint_attempt", sz as f64 / 1048576.0);
    // point reads by id
    let mut rng = Rng::new(7);
    let mut st = c.prepare("SELECT header, body, rev, dirty FROM records WHERE id = ?").await.unwrap();
    let mut v = vec![];
    for _ in 0..10_000 {
        let r = &rows[rng.below(n)];
        let t = Instant::now();
        let mut rs = st.query((r.id.as_str(),)).await.unwrap();
        let row = rs.next().await.unwrap().unwrap();
        let _h: String = row.get(0).unwrap(); let _b: String = row.get(1).unwrap();
        while rs.next().await.unwrap().is_some() {}
        v.push(ms(t) * 1000.0);
    }
    let (a, b) = lat(v); o.put("point_read_id_p50_us", a); o.put("point_read_id_p95_us", b);
    // by slug NOCASE
    let mut st = c.prepare("SELECT id FROM records WHERE slug = ? COLLATE NOCASE").await.unwrap();
    let mut v = vec![];
    for _ in 0..300 {
        let r = &rows[rng.below(n)];
        let up = r.slug.to_uppercase();
        let t = Instant::now();
        let mut rs = st.query((up.as_str(),)).await.unwrap();
        let _ = rs.next().await.unwrap().unwrap();
        while rs.next().await.unwrap().is_some() {}
        v.push(ms(t) * 1000.0);
    }
    let (a, b) = lat(v); o.put("point_read_slug_nocase_p50_us", a); o.put("point_read_slug_nocase_p95_us", b);
    // CAS, each its own autocommit transaction
    let mut st = c.prepare(CAS).await.unwrap();
    let mut v = vec![];
    let mut cur: Vec<String> = rows.iter().map(|r| r.rev.clone()).collect();
    for k in 0..2_000 {
        let i = rng.below(n);
        let nr = format!("rev{k}-{i}");
        let t = Instant::now();
        let ch = st.execute((format!("edited {k}"), nr.clone(), rows[i].id.as_str(), cur[i].as_str())).await.unwrap();
        v.push(ms(t));
        assert_eq!(ch, 1);
        cur[i] = nr;
    }
    let (a, b) = lat(v); o.put("cas_autocommit_p50_ms", a); o.put("cas_autocommit_p95_ms", b);
    // CAS 5000 in one txn
    let t = Instant::now();
    c.execute("BEGIN", ()).await.unwrap();
    for k in 0..5_000 {
        let i = rng.below(n);
        let nr = format!("rev-b{k}-{i}");
        let ch = st.execute((format!("edited b{k}"), nr.clone(), rows[i].id.as_str(), cur[i].as_str())).await.unwrap();
        if ch == 1 { cur[i] = nr; }
    }
    c.execute("COMMIT", ()).await.unwrap();
    o.put("cas_5000_one_txn_ms", ms(t));
    // scans
    for (k, q) in [("scan_json_extract_filter_ms", Q_JSON), ("scan_generated_col_filter_ms", Q_GEN)] {
        let t = Instant::now();
        let r = turso_rows(&c, q).await.unwrap();
        o.put(k, ms(t));
        o.0.insert(format!("{k}_count"), json!(r[0][0]));
    }
    let t = Instant::now();
    let mut rs = c.query("SELECT id, slug, path, header, body, rev, dirty FROM records", ()).await.unwrap();
    let (mut cnt, mut bytes) = (0usize, 0usize);
    while let Some(r) = rs.next().await.unwrap() { let h: String = r.get(3).unwrap(); let b: String = r.get(4).unwrap(); bytes += h.len() + b.len(); cnt += 1; }
    o.put("full_scan_read_all_rows_ms", ms(t));
    assert_eq!(cnt, n);
    o.put("full_scan_mb", bytes as f64 / 1048576.0);
    o.put("peak_rss_mb", peak_rss_mb());
    drop(st); drop(c); drop(d);
    let sz: u64 = sidecars(&p).iter().map(|x| x.1).sum();
    o.put("size_mb_after_close", sz as f64 / 1048576.0);
}

fn one_sqlite(n: usize, rows: &[Row], sync: &str, o: &mut Out) {
    let p = scratch(&format!("t6/sqlite-{sync}-{n}.db"));
    rm_db(&p);
    let mut c = rusqlite::Connection::open(&p).unwrap();
    c.pragma_update(None, "journal_mode", "WAL").unwrap();
    c.pragma_update(None, "synchronous", sync).unwrap();
    for (_, s) in SCHEMA_STMTS { c.execute_batch(s).unwrap(); }
    let t = Instant::now();
    {
        let tx = c.transaction().unwrap();
        { let mut st = tx.prepare(INS).unwrap(); for r in rows { st.execute(rusqlite::params![r.id, r.slug, r.path, r.header, r.body, r.rev]).unwrap(); } }
        tx.commit().unwrap();
    }
    o.put("insert_one_txn_ms", ms(t));
    o.put("insert_rows_per_s", n as f64 / (ms(t) / 1000.0));
    let sz: u64 = sidecars(&p).iter().map(|x| x.1).sum();
    o.put("size_mb_db_plus_wal_after_insert", sz as f64 / 1048576.0);
    let _ = c.query_row("PRAGMA wal_checkpoint(TRUNCATE)", [], |_| Ok(()));
    let sz: u64 = sidecars(&p).iter().map(|x| x.1).sum();
    o.put("size_mb_after_checkpoint_attempt", sz as f64 / 1048576.0);
    let mut rng = Rng::new(7);
    let mut v = vec![];
    { let mut st = c.prepare("SELECT header, body, rev, dirty FROM records WHERE id = ?").unwrap();
    for _ in 0..10_000 {
        let r = &rows[rng.below(n)];
        let t = Instant::now();
        let (_h, _b): (String, String) = st.query_row([&r.id], |x| Ok((x.get(0)?, x.get(1)?))).unwrap();
        v.push(ms(t) * 1000.0);
    } }
    let (a, b) = lat(v); o.put("point_read_id_p50_us", a); o.put("point_read_id_p95_us", b);
    let mut v = vec![];
    { let mut st = c.prepare("SELECT id FROM records WHERE slug = ? COLLATE NOCASE").unwrap();
    for _ in 0..300 {
        let r = &rows[rng.below(n)];
        let up = r.slug.to_uppercase();
        let t = Instant::now();
        let _: String = st.query_row([&up], |x| x.get(0)).unwrap();
        v.push(ms(t) * 1000.0);
    } }
    let (a, b) = lat(v); o.put("point_read_slug_nocase_p50_us", a); o.put("point_read_slug_nocase_p95_us", b);
    let mut v = vec![];
    let mut cur: Vec<String> = rows.iter().map(|r| r.rev.clone()).collect();
    { let mut st = c.prepare(CAS).unwrap();
    for k in 0..2_000 {
        let i = rng.below(n);
        let nr = format!("rev{k}-{i}");
        let t = Instant::now();
        let ch = st.execute(rusqlite::params![format!("edited {k}"), nr, rows[i].id, cur[i]]).unwrap();
        v.push(ms(t));
        assert_eq!(ch, 1);
        cur[i] = nr;
    } }
    let (a, b) = lat(v); o.put("cas_autocommit_p50_ms", a); o.put("cas_autocommit_p95_ms", b);
    let t = Instant::now();
    {
        let tx = c.transaction().unwrap();
        { let mut st = tx.prepare(CAS).unwrap();
          for k in 0..5_000 { let i = rng.below(n); let nr = format!("rev-b{k}-{i}"); let ch = st.execute(rusqlite::params![format!("edited b{k}"), nr, rows[i].id, cur[i]]).unwrap(); if ch == 1 { cur[i] = nr; } } }
        tx.commit().unwrap();
    }
    o.put("cas_5000_one_txn_ms", ms(t));
    for (k, q) in [("scan_json_extract_filter_ms", Q_JSON), ("scan_generated_col_filter_ms", Q_GEN)] {
        let t = Instant::now();
        let r: i64 = c.query_row(q, [], |x| x.get(0)).unwrap();
        o.put(k, ms(t));
        o.0.insert(format!("{k}_count"), json!(r.to_string()));
    }
    let t = Instant::now();
    let mut st = c.prepare("SELECT id, slug, path, header, body, rev, dirty FROM records").unwrap();
    let mut rs = st.query([]).unwrap();
    let (mut cnt, mut bytes) = (0usize, 0usize);
    while let Some(r) = rs.next().unwrap() { let h: String = r.get(3).unwrap(); let b: String = r.get(4).unwrap(); bytes += h.len() + b.len(); cnt += 1; }
    o.put("full_scan_read_all_rows_ms", ms(t));
    assert_eq!(cnt, n);
    o.put("full_scan_mb", bytes as f64 / 1048576.0);
    o.put("peak_rss_mb", peak_rss_mb());
    drop(rs); drop(st); drop(c);
    let sz: u64 = sidecars(&p).iter().map(|x| x.1).sum();
    o.put("size_mb_after_close", sz as f64 / 1048576.0);
}

#[tokio::main]
async fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a.get(1).map(|s| s.as_str()) == Some("one") {
        let engine = a[2].as_str();
        let n: usize = a[3].parse().unwrap();
        let rows = if n <= 20_000 { gen_rows(n, 11, (60, 400)) } else { gen_rows(n, 11, (15, 50)) };
        let mut o = Out(Default::default());
        match engine {
            "turso" => one_turso(n, &rows, &mut o).await,
            "sqlite-normal" => one_sqlite(n, &rows, "NORMAL", &mut o),
            "sqlite-full" => one_sqlite(n, &rows, "FULL", &mut o),
            _ => panic!(),
        }
        println!("{}", J::Object(o.0));
        return;
    }
    let exe = std::env::current_exe().unwrap();
    let reps: usize = a.get(2).and_then(|x| x.parse().ok()).unwrap_or(5);
    let mut report = json!({"machine": "see REPORT of proto/rust", "reps": reps, "results": {}});
    for n in [20_000usize, 100_000] {
        let reps = if n > 20_000 { reps.min(3) } else { reps };
        for engine in ["sqlite-normal", "sqlite-full", "turso"] {
            let mut runs: Vec<serde_json::Map<String, J>> = vec![];
            for _ in 0..reps {
                let o = std::process::Command::new(&exe).args(["one", engine, &n.to_string()]).output().unwrap();
                let line = String::from_utf8_lossy(&o.stdout).lines().last().unwrap_or("").to_string();
                match serde_json::from_str::<J>(&line) {
                    Ok(J::Object(m)) => runs.push(m),
                    _ => { eprintln!("{engine} {n}: run failed: {}", String::from_utf8_lossy(&o.stderr).chars().take(400).collect::<String>()); }
                }
            }
            let mut med = serde_json::Map::new();
            if let Some(first) = runs.first() {
                for k in first.keys() {
                    let mut vs: Vec<f64> = runs.iter().filter_map(|m| m[k].as_f64()).collect();
                    if vs.len() == runs.len() { med.insert(k.clone(), json!((median(&mut vs) * 1000.0).round() / 1000.0)); } else { med.insert(k.clone(), first[k].clone()); }
                }
            }
            println!("{engine} n={n} ok_runs={}/{reps}: {}", runs.len(), J::Object(med.clone()));
            report["results"][format!("{engine}/{n}")] = json!({"ok_runs": runs.len(), "median": med, "runs": runs});
        }
    }
    write_result("t6_speed.json", &report);
}
