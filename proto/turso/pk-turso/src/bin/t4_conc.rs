//! T4: concurrency. Several writer processes on one database file; count busy errors, lost writes, corruption.
//! Worker: `t4_conc worker <engine> <db> <begin|concurrent|immediate> <id> <n> <busy_ms> <multiproc 0|1> <tasks>`
use pk_turso::*;
use serde_json::{json, Value as J};
use std::collections::BTreeMap;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

fn classify(e: &str) -> String {
    let l = e.to_lowercase();
    if l.contains("busy") { "busy".into() }
    else if l.contains("conflict") { "conflict".into() }
    else if l.contains("locked") || l.contains("lock") { "locked".into() }
    else { format!("other: {}", e.chars().take(140).collect::<String>()) }
}

async fn turso_worker(db: &str, mode: &str, id: usize, n: usize, busy_ms: u64, multiproc: bool, tasks: usize) -> J {
    let mut b = turso_builder(db);
    if multiproc { b = b.experimental_multiprocess_wal(true); }
    let d = match b.build().await { Ok(d) => d, Err(e) => return json!({"open_error": e.to_string()}) };
    let mut hs = vec![];
    for t in 0..tasks {
        let c = match d.connect() { Ok(c) => c, Err(e) => return json!({"connect_error": e.to_string()}) };
        if busy_ms > 0 { let _ = c.busy_timeout(Duration::from_millis(busy_ms)); }
        let mode = mode.to_string();
        hs.push(tokio::spawn(async move {
            let (mut acked, mut errs, mut retries): (usize, BTreeMap<String, usize>, usize) = (0, BTreeMap::new(), 0);
            let begin = match mode.as_str() { "concurrent" => "BEGIN CONCURRENT", "immediate" => "BEGIN IMMEDIATE", _ => "BEGIN" };
            for k in 0..n {
                let mut tries = 0;
                loop {
                    tries += 1;
                    let r: Result<(), String> = async {
                        c.execute(begin, ()).await.map_err(|e| e.to_string())?;
                        c.execute("UPDATE ctr SET v=v+1 WHERE id=1", ()).await.map_err(|e| e.to_string())?;
                        c.execute("INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES (?,?,?,?,?,?,0)",
                            (format!("w{id}-{t}-{k}"), format!("w{id}-{t}-{k}"), "p".to_string(), "{}".to_string(), "b".to_string(), "r".to_string())).await.map_err(|e| e.to_string())?;
                        c.execute("COMMIT", ()).await.map_err(|e| e.to_string())?;
                        Ok(())
                    }.await;
                    match r {
                        Ok(()) => { acked += 1; break; }
                        Err(e) => {
                            *errs.entry(classify(&e)).or_default() += 1;
                            let _ = c.execute("ROLLBACK", ()).await;
                            retries += 1;
                            if tries > 400 { break; }
                            tokio::time::sleep(Duration::from_micros(500 + (k as u64 * 37 + t as u64 * 11) % 2500)).await;
                        }
                    }
                }
            }
            (acked, errs, retries)
        }));
    }
    let (mut acked, mut errs, mut retries) = (0, BTreeMap::<String, usize>::new(), 0);
    for h in hs { let (a, e, r) = h.await.unwrap(); acked += a; retries += r; for (k, v) in e { *errs.entry(k).or_default() += v; } }
    json!({"acked": acked, "retries": retries, "errors": errs})
}

fn sqlite_worker(db: &str, mode: &str, id: usize, n: usize, busy_ms: u64) -> J {
    let mut c = match rusqlite::Connection::open(db) { Ok(c) => c, Err(e) => return json!({"open_error": e.to_string()}) };
    c.busy_timeout(Duration::from_millis(busy_ms)).unwrap();
    let (mut acked, mut errs, mut retries): (usize, BTreeMap<String, usize>, usize) = (0, BTreeMap::new(), 0);
    let beh = if mode == "immediate" { rusqlite::TransactionBehavior::Immediate } else { rusqlite::TransactionBehavior::Deferred };
    for k in 0..n {
        let mut tries = 0;
        loop {
            tries += 1;
            let r: Result<(), String> = (|| {
                let tx = c.transaction_with_behavior(beh).map_err(|e| e.to_string())?;
                tx.execute("UPDATE ctr SET v=v+1 WHERE id=1", []).map_err(|e| e.to_string())?;
                tx.execute("INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES (?,?,?,?,?,?,0)",
                    rusqlite::params![format!("w{id}-0-{k}"), format!("w{id}-0-{k}"), "p", "{}", "b", "r"]).map_err(|e| e.to_string())?;
                tx.commit().map_err(|e| e.to_string())
            })();
            match r {
                Ok(()) => { acked += 1; break; }
                Err(e) => { *errs.entry(classify(&e)).or_default() += 1; retries += 1; if tries > 400 { break; } std::thread::sleep(Duration::from_micros(500 + (k as u64 * 37) % 2500)); }
            }
        }
    }
    json!({"acked": acked, "retries": retries, "errors": errs})
}

async fn create(engine: &str, db: &str, mvcc: bool, multiproc: bool) -> Result<(), String> {
    let stmts: Vec<&str> = SCHEMA_STMTS.iter().map(|x| x.1).chain(["CREATE TABLE ctr(id INTEGER PRIMARY KEY, v INTEGER)", "INSERT INTO ctr VALUES (1,0)"]).collect();
    if engine == "turso" {
        let mut b = turso_builder(db);
        if multiproc { b = b.experimental_multiprocess_wal(true); }
        let d = b.build().await.map_err(|e| e.to_string())?;
        let c = d.connect().map_err(|e| e.to_string())?;
        if mvcc { c.pragma_update("journal_mode", "'mvcc'").await.map_err(|e| format!("pragma mvcc: {e}"))?; }
        for s in stmts { c.execute(s, ()).await.map_err(|e| format!("{s}: {e}"))?; }
    } else {
        let c = rusqlite::Connection::open(db).map_err(|e| e.to_string())?;
        c.pragma_update(None, "journal_mode", "WAL").map_err(|e| e.to_string())?;
        for s in stmts { c.execute_batch(s).map_err(|e| e.to_string())?; }
    }
    Ok(())
}

struct Spec { engine: &'static str, mode: &'static str, busy_ms: u64, multiproc: bool, tasks: usize }

async fn scenario(name: &str, create_engine: &str, mvcc: bool, create_multiproc: bool, specs: Vec<Spec>, n: usize, stagger_ms: u64) -> J {
    let db = scratch(&format!("t4/{name}.db"));
    rm_db(&db);
    let dbs = db.to_str().unwrap().to_string();
    if let Err(e) = create(create_engine, &dbs, mvcc, create_multiproc).await { return json!({"scenario": name, "create_error": e}); }
    let exe = std::env::current_exe().unwrap();
    let t0 = Instant::now();
    let mut kids = vec![];
    for (i, s) in specs.iter().enumerate() {
        let k = Command::new(&exe).args(["worker", s.engine, &dbs, s.mode, &i.to_string(), &n.to_string(), &s.busy_ms.to_string(), if s.multiproc { "1" } else { "0" }, &s.tasks.to_string()])
            .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        kids.push(k);
        std::thread::sleep(Duration::from_millis(stagger_ms));
    }
    let mut outs = vec![];
    let mut hung = false;
    let deadline = Instant::now() + Duration::from_secs(30);
    for mut k in kids {
        loop {
            match k.try_wait().unwrap() {
                Some(_) => break,
                None if Instant::now() > deadline => { hung = true; let _ = k.kill(); let _ = k.wait(); break; }
                None => std::thread::sleep(Duration::from_millis(20)),
            }
        }
        let o = k.wait_with_output().unwrap();
        let line = String::from_utf8_lossy(&o.stdout).lines().last().unwrap_or("").to_string();
        let w: J = serde_json::from_str(&line).unwrap_or(json!({"raw_stdout": line, "stderr": String::from_utf8_lossy(&o.stderr).chars().take(300).collect::<String>(), "exit": o.status.code()}));
        outs.push(w);
    }
    let wall = t0.elapsed().as_secs_f64();
    let acked: usize = outs.iter().filter_map(|o| o["acked"].as_u64()).sum::<u64>() as usize;
    // verification through sqlite3 and through rusqlite; and Turso where it can open
    let sidecars_found = sidecars(&db);
    let integrity = sqlite3(&db, "PRAGMA integrity_check");
    let ctr = sqlite3(&db, "SELECT v FROM ctr WHERE id=1");
    let rows = sqlite3(&db, "SELECT count(*) FROM records");
    let sq_err = if integrity != "ok" || ctr.parse::<usize>().is_err() { Some(format!("sqlite3 could not read: integrity={integrity:?} ctr={ctr:?} rows={rows:?}")) } else { None };
    let mut turso_view = json!(null);
    {
        let mut b = turso_builder(&dbs);
        if specs.iter().any(|s| s.multiproc) { b = b.experimental_multiprocess_wal(true); }
        match b.build().await {
            Ok(d) => {
                let c = d.connect().unwrap();
                let ctr = turso_rows(&c, "SELECT v FROM ctr").await;
                let rows = turso_rows(&c, "SELECT count(*) FROM records").await;
                let ic = turso_rows(&c, "PRAGMA integrity_check").await;
                turso_view = json!({"ctr": format!("{ctr:?}"), "rows": format!("{rows:?}"), "integrity": format!("{ic:?}")});
            }
            Err(e) => turso_view = json!({"open_error": e.to_string()}),
        }
    }
    let ok_ctr = ctr.parse::<usize>().ok() == Some(acked) && rows.parse::<usize>().ok() == Some(acked);
    json!({"scenario": name, "workers": specs.iter().map(|s| format!("{} {} busy={}ms multiproc={} tasks={}", s.engine, s.mode, s.busy_ms, s.multiproc, s.tasks)).collect::<Vec<_>>(),
           "txns_each_requested": n, "total_acked": acked, "wall_s": (wall * 100.0).round() / 100.0, "hung_and_killed": hung,
           "sqlite3_integrity": integrity, "sqlite3_ctr": ctr, "sqlite3_rows": rows, "no_lost_writes": ok_ctr, "sqlite3_read_problem": sq_err,
           "turso_view_after": turso_view, "sidecars": sidecars_found, "workers_out": outs})
}

#[tokio::main]
async fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a.get(1).map(|s| s.as_str()) == Some("worker") {
        let (engine, db, mode, id, n, busy, mp, tasks) = (&a[2], &a[3], &a[4], a[5].parse().unwrap(), a[6].parse().unwrap(), a[7].parse().unwrap(), a[8] == "1", a[9].parse().unwrap());
        let t0 = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_millis() as u64;
        let mut r = if engine == "turso" { turso_worker(db, mode, id, n, busy, mp, tasks).await } else { sqlite_worker(db, mode, id, n, busy) };
        let t1 = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_millis() as u64;
        r["start_ms"] = json!(t0 % 1_000_000); r["end_ms"] = json!(t1 % 1_000_000);
        println!("{r}");
        return;
    }
    if a.get(1).map(|s| s.as_str()) == Some("mixed") {
        let reps: usize = a.get(2).and_then(|x| x.parse().ok()).unwrap_or(12);
        let n = 1500;
        let t = |mode, busy_ms, multiproc, tasks| Spec { engine: "turso", mode, busy_ms, multiproc, tasks };
        let s = |mode, busy_ms| Spec { engine: "rusqlite", mode, busy_ms, multiproc: false, tasks: 1 };
        let mut summary = serde_json::Map::new();
        for (label, mp, order_turso_first) in [("turso-multiproc+turso-multiproc", true, true), ("turso-default+rusqlite", false, true), ("rusqlite+turso-default", false, false), ("turso-multiproc+rusqlite", true, true), ("rusqlite+turso-multiproc", true, false)] {
            let mut res = vec![];
            for k in 0..reps {
                let specs = if label == "turso-multiproc+turso-multiproc" { vec![t("immediate", 5000, true, 1), t("immediate", 5000, true, 1)] } else if order_turso_first { vec![t("immediate", 5000, mp, 1), s("immediate", 5000)] } else { vec![s("immediate", 5000), t("immediate", 5000, mp, 1)] };
                let r = scenario(&format!("mixed-{label}-{k}"), "turso", false, mp, specs, n, 5).await;
                let outs = r["workers_out"].as_array().cloned().unwrap_or_default();
                let panic = outs.iter().any(|o| o["exit"] == 101 || o["stderr"].as_str().map(|x| x.contains("panicked")).unwrap_or(false));
                let open_err = outs.iter().filter_map(|o| o["open_error"].as_str()).next().map(|x| x.chars().take(90).collect::<String>());
                let corrupt = r["sqlite3_integrity"] != "ok";
                res.push(json!({"acked": r["total_acked"], "requested_total": 2 * n, "lost_or_dup": !r["no_lost_writes"].as_bool().unwrap_or(false), "sqlite3_integrity_ok": !corrupt, "worker_panic": panic, "open_error": open_err, "sqlite3_first_line": r["sqlite3_integrity"].as_str().unwrap_or("").lines().next(), "errors": outs.iter().map(|o| o["errors"].clone()).collect::<Vec<_>>()}));
                println!("{label} #{k}: {}", res.last().unwrap());
            }
            let bad = res.iter().filter(|r| r["lost_or_dup"] == true || r["worker_panic"] == true).count();
            let corrupt = res.iter().filter(|r| r["sqlite3_integrity_ok"] == false).count();
            let refused = res.iter().filter(|r| r["open_error"].is_string()).count();
            summary.insert(label.into(), json!({"runs": reps, "runs_with_lost_writes_or_panic": bad, "runs_corrupt_per_sqlite3": corrupt, "runs_where_one_side_refused_to_open": refused, "detail": res}));
        }
        write_result("t4_mixed_repeat.json", &J::Object(summary));
        return;
    }
    let n = 1500;
    let t = |mode, busy_ms, multiproc, tasks| Spec { engine: "turso", mode, busy_ms, multiproc, tasks };
    let s = |mode, busy_ms| Spec { engine: "rusqlite", mode, busy_ms, multiproc: false, tasks: 1 };
    let mut all = vec![];
    // control
    all.push(scenario("ctl-rusqlite-x2-busy5s", "rusqlite", false, false, vec![s("immediate", 5000), s("immediate", 5000)], n, 0).await);
    // Turso default, two processes
    all.push(scenario("turso-default-x2-nobusy", "turso", false, false, vec![t("begin", 0, false, 1), t("begin", 0, false, 1)], n, 20).await);
    all.push(scenario("turso-default-x2-busy5s", "turso", false, false, vec![t("begin", 5000, false, 1), t("begin", 5000, false, 1)], n, 20).await);
    all.push(scenario("turso-default-x2-immediate-busy5s", "turso", false, false, vec![t("immediate", 5000, false, 1), t("immediate", 5000, false, 1)], n, 20).await);
    // Turso multiprocess WAL (.tshm)
    all.push(scenario("turso-multiproc-x2-immediate-busy5s", "turso", false, true, vec![t("immediate", 5000, true, 1), t("immediate", 5000, true, 1)], n, 20).await);
    all.push(scenario("turso-multiproc-x2-begin", "turso", false, true, vec![t("begin", 0, true, 1), t("begin", 0, true, 1)], n, 20).await);
    // MVCC / BEGIN CONCURRENT: in-process (one Database, 4 tasks) and two processes
    all.push(scenario("turso-mvcc-concurrent-1proc-4tasks", "turso", true, false, vec![t("concurrent", 0, false, 4)], n, 0).await);
    all.push(scenario("turso-mvcc-concurrent-x2-procs", "turso", true, false, vec![t("concurrent", 0, false, 1), t("concurrent", 0, false, 1)], n, 20).await);
    all.push(scenario("turso-mvcc-concurrent-x2-procs-multiproc", "turso", true, true, vec![t("concurrent", 0, true, 1), t("concurrent", 0, true, 1)], n, 20).await);
    // mixed Turso + rusqlite on the same file
    all.push(scenario("mixed-turso-then-rusqlite", "turso", false, false, vec![t("immediate", 5000, false, 1), s("immediate", 5000)], n, 20).await);
    all.push(scenario("mixed-rusqlite-then-turso", "turso", false, false, vec![s("immediate", 5000), t("immediate", 5000, false, 1)], n, 20).await);
    all.push(scenario("mixed-turso-multiproc-and-rusqlite", "turso", false, true, vec![t("immediate", 5000, true, 1), s("immediate", 5000)], n, 20).await);
    for r in &all {
        println!("{} acked={} lost_ok={} sqlite3={} hung={} workers={}", r["scenario"], r["total_acked"], r["no_lost_writes"], r["sqlite3_integrity"], r["hung_and_killed"],
            serde_json::to_string(&r["workers_out"]).unwrap().chars().take(420).collect::<String>());
    }
    write_result("t4_concurrency.json", &J::Array(all));
}
