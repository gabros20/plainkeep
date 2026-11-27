//! T3: commit-protocol pattern (CAS + multi-row txn) and crash safety under SIGKILL, Turso vs rusqlite.
//! `t3_commit run` is the parent. `t3_commit writer ...` is the child that gets killed.
use pk_turso::*;
use serde_json::json;
use std::io::{BufRead, BufReader, Write};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicI64, Ordering};
use std::sync::Arc;

const TRACKED: usize = 100;
const BASE: usize = 2000;

fn tid(i: usize) -> String { format!("t{:03}", i) }

// ---------------------------------------------------------------- setup (both engines, same statements)
const INS: &str = "INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES (?,?,?,?,?,?,0)";

fn tracked_row(i: usize) -> Row {
    Row { id: tid(i), slug: format!("tracked-{i}"), path: format!("t/{i}.md"), header: "{\"type\":\"tracked\"}".into(), body: "gen 0".into(), rev: "r0".into(), hash: String::new() }
}

async fn setup(engine: &str, db: &str) {
    let base = gen_rows(BASE, 3, (30, 120));
    if engine == "turso" {
        let d = turso_builder(db).build().await.unwrap();
        let c = d.connect().unwrap();
        for (_, s) in SCHEMA_STMTS { c.execute(s, ()).await.unwrap(); }
        c.execute("INSERT INTO pkf_meta VALUES ('gen','0')", ()).await.unwrap();
        c.execute("BEGIN", ()).await.unwrap();
        for r in base.iter().cloned().chain((0..TRACKED).map(tracked_row)) {
            c.execute(INS, (r.id, r.slug, r.path, r.header, r.body, r.rev)).await.unwrap();
        }
        c.execute("INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES ('n0','n0','n/0','{}','x','r0',0)", ()).await.unwrap();
        c.execute("COMMIT", ()).await.unwrap();
    } else {
        let mut c = rusqlite::Connection::open(db).unwrap();
        c.pragma_update(None, "journal_mode", "WAL").unwrap();
        for (_, s) in SCHEMA_STMTS { c.execute_batch(s).unwrap(); }
        c.execute("INSERT INTO pkf_meta VALUES ('gen','0')", []).unwrap();
        let tx = c.transaction().unwrap();
        for r in base.iter().cloned().chain((0..TRACKED).map(tracked_row)) {
            tx.execute(INS, rusqlite::params![r.id, r.slug, r.path, r.header, r.body, r.rev]).unwrap();
        }
        tx.execute("INSERT INTO records(id,slug,path,header,body,rev,dirty) VALUES ('n0','n0','n/0','{}','x','r0',0)", []).unwrap();
        tx.commit().unwrap();
    }
}

// ---------------------------------------------------------------- the writer (child)
fn die() -> ! { unsafe { libc::kill(libc::getpid(), libc::SIGKILL); } loop {} }

async fn writer(engine: &str, db: &str, crash: &str, slow: bool) {
    // crash point: none | after-begin | mid-updates | before-commit | after-commit
    let crash_gen: i64 = std::env::var("PK_CRASH_GEN").ok().and_then(|x| x.parse().ok()).unwrap_or(3);
    let nap = || if slow { std::thread::sleep(std::time::Duration::from_micros(800)) };
    let out = std::io::stdout();
    macro_rules! say { ($($a:tt)*) => {{ let mut o = out.lock(); writeln!(o, $($a)*).unwrap(); o.flush().unwrap(); }} }
    if engine == "turso" {
        let d = turso_builder(db).build().await.unwrap();
        let c = d.connect().unwrap();
        say!("ready");
        let mut g: i64 = c.query("SELECT value FROM pkf_meta WHERE key='gen'", ()).await.unwrap().next().await.unwrap().unwrap().get::<String>(0).unwrap().parse().unwrap();
        loop {
            let ng = g + 1;
            let here = crash != "none" && ng == crash_gen;
            c.execute("BEGIN", ()).await.unwrap();
            if here && crash == "after-begin" { die(); }
            for i in 0..TRACKED {
                let n = c.execute("UPDATE records SET body=?, rev=?, dirty=0 WHERE id=? AND rev=?", (format!("gen {ng}"), format!("r{ng}"), tid(i), format!("r{g}"))).await.unwrap();
                assert_eq!(n, 1, "CAS must change exactly one row");
                if here && crash == "mid-updates" && i == TRACKED / 2 { die(); }
                nap();
            }
            c.execute(INS, (format!("n{ng}"), format!("n{ng}"), format!("n/{ng}"), "{}".to_string(), "x".to_string(), format!("r{ng}"))).await.unwrap();
            let n = c.execute("DELETE FROM records WHERE id=?", (format!("n{g}"),)).await.unwrap();
            assert_eq!(n, 1);
            c.execute("UPDATE pkf_meta SET value=? WHERE key='gen'", (ng.to_string(),)).await.unwrap();
            if here && crash == "before-commit" { die(); }
            c.execute("COMMIT", ()).await.unwrap();
            if here && crash == "after-commit" { die(); }
            say!("ack {ng}");
            g = ng;
        }
    } else {
        let mut c = rusqlite::Connection::open(db).unwrap();
        c.busy_timeout(std::time::Duration::from_secs(5)).unwrap();
        c.pragma_update(None, "synchronous", "NORMAL").unwrap();
        say!("ready");
        let mut g: i64 = c.query_row("SELECT value FROM pkf_meta WHERE key='gen'", [], |r| r.get::<_, String>(0)).unwrap().parse().unwrap();
        loop {
            let ng = g + 1;
            let here = crash != "none" && ng == crash_gen;
            let tx = c.transaction().unwrap();
            if here && crash == "after-begin" { die(); }
            for i in 0..TRACKED {
                let n = tx.execute("UPDATE records SET body=?, rev=?, dirty=0 WHERE id=? AND rev=?", rusqlite::params![format!("gen {ng}"), format!("r{ng}"), tid(i), format!("r{g}")]).unwrap();
                assert_eq!(n, 1);
                if here && crash == "mid-updates" && i == TRACKED / 2 { die(); }
                nap();
            }
            tx.execute(INS, rusqlite::params![format!("n{ng}"), format!("n{ng}"), format!("n/{ng}"), "{}", "x", format!("r{ng}")]).unwrap();
            tx.execute("DELETE FROM records WHERE id=?", [format!("n{g}")]).unwrap();
            tx.execute("UPDATE pkf_meta SET value=? WHERE key='gen'", [ng.to_string()]).unwrap();
            if here && crash == "before-commit" { die(); }
            tx.commit().unwrap();
            if here && crash == "after-commit" { die(); }
            say!("ack {ng}");
            g = ng;
        }
    }
}

// ---------------------------------------------------------------- the checker
#[derive(Debug)]
struct Check { rows: usize, gen_meta: i64, tracked_gens: Vec<i64>, n_rows: Vec<String>, base_ok: bool, errs: Vec<String> }

fn analyse(rows: Vec<(String, String, String, String)>, meta: i64) -> Check {
    // rows: (id, header, body, rev)
    let base = gen_rows(BASE, 3, (30, 120));
    let bmap: std::collections::HashMap<_, _> = base.iter().map(|r| (r.id.clone(), r)).collect();
    let mut c = Check { rows: rows.len(), gen_meta: meta, tracked_gens: vec![], n_rows: vec![], base_ok: true, errs: vec![] };
    let mut base_seen = 0;
    for (id, h, b, rev) in &rows {
        if id.starts_with('t') && id.len() == 4 && id[1..].chars().all(|x| x.is_ascii_digit()) {
            let g: i64 = b.strip_prefix("gen ").and_then(|x| x.parse().ok()).unwrap_or(-1);
            if rev != &format!("r{g}") { c.errs.push(format!("{id} rev {rev} != body gen {g}")); }
            c.tracked_gens.push(g);
        } else if id.starts_with('n') {
            c.n_rows.push(id.clone());
        } else if let Some(r) = bmap.get(id) {
            base_seen += 1;
            if hash_of(h, b) != r.hash || rev != &r.rev { c.base_ok = false; }
        } else { c.errs.push(format!("unknown row {id}")); }
    }
    if base_seen != BASE { c.base_ok = false; c.errs.push(format!("base rows {base_seen}/{BASE}")); }
    c
}

fn judge(c: &Check, min_ack: i64) -> (bool, String) {
    let mut why = vec![];
    c.errs.iter().for_each(|e| why.push(e.clone()));
    if !c.base_ok { why.push("base rows damaged/missing".into()); }
    if c.tracked_gens.len() != TRACKED { why.push(format!("tracked rows {}", c.tracked_gens.len())); }
    let first = c.tracked_gens.first().copied().unwrap_or(-9);
    if c.tracked_gens.iter().any(|g| *g != first) { why.push(format!("TORN: tracked rows disagree {:?}", &c.tracked_gens[..5.min(c.tracked_gens.len())])); }
    if first != c.gen_meta { why.push(format!("TORN: meta gen {} != rows gen {first}", c.gen_meta)); }
    if c.n_rows != vec![format!("n{first}")] { why.push(format!("TORN: n rows {:?} vs gen {first}", c.n_rows)); }
    if first < min_ack { why.push(format!("LOST ACKED COMMIT: gen {first} < acked {min_ack}")); }
    if first > min_ack + 1 { why.push(format!("gen {first} beyond acked+1 ({min_ack})")); }
    (why.is_empty(), why.join("; "))
}

async fn check_turso(db: &str) -> Result<Check, String> {
    let d = turso_builder(db).build().await.map_err(|e| format!("open: {e}"))?;
    let c = d.connect().map_err(|e| e.to_string())?;
    let rows = turso_rows(&c, "SELECT id,header,body,rev FROM records").await?;
    let meta = turso_rows(&c, "SELECT value FROM pkf_meta WHERE key='gen'").await?;
    let ic = turso_rows(&c, "PRAGMA integrity_check").await?;
    if ic != vec![vec!["ok".to_string()]] { return Err(format!("turso integrity_check: {ic:?}")); }
    Ok(analyse(rows.into_iter().map(|r| (r[0].clone(), r[1].clone(), r[2].clone(), r[3].clone())).collect(), meta[0][0].parse().unwrap()))
}
fn check_sqlite(db: &str) -> Result<Check, String> {
    let ic = sqlite3(std::path::Path::new(db), "PRAGMA integrity_check");
    if ic != "ok" { return Err(format!("sqlite3 integrity_check: {ic}")); }
    let c = rusqlite::Connection::open(db).map_err(|e| e.to_string())?;
    let mut st = c.prepare("SELECT id,header,body,rev FROM records").map_err(|e| e.to_string())?;
    let rows: Vec<_> = st.query_map([], |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?, r.get::<_, String>(2)?, r.get::<_, String>(3)?))).map_err(|e| e.to_string())?.collect::<Result<_, _>>().map_err(|e| e.to_string())?;
    let meta: String = c.query_row("SELECT value FROM pkf_meta WHERE key='gen'", [], |r| r.get(0)).map_err(|e| e.to_string())?;
    Ok(analyse(rows, meta.parse().unwrap()))
}

fn copy_db(src: &std::path::Path, dst: &std::path::Path) {
    rm_db(dst);
    for (n, _) in sidecars(src) {
        let suffix = n.strip_prefix(&src.file_name().unwrap().to_string_lossy().to_string()).unwrap().to_string();
        std::fs::copy(src.parent().unwrap().join(&n), format!("{}{}", dst.display(), suffix)).unwrap();
    }
}

// ---------------------------------------------------------------- the parent
async fn run_one(engine: &str, crash: &str, delay_ms: u64, slow: bool, tag: &str) -> serde_json::Value {
    let db = scratch(&format!("t3/{engine}-{tag}.db"));
    rm_db(&db);
    setup(engine, db.to_str().unwrap()).await;
    let exe = std::env::current_exe().unwrap();
    let mut child = Command::new(exe).args(["writer", engine, db.to_str().unwrap(), crash, if slow { "slow" } else { "fast" }])
        .stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    let acked = Arc::new(AtomicI64::new(0));
    let out = child.stdout.take().unwrap();
    let a2 = acked.clone();
    let th = std::thread::spawn(move || { for l in BufReader::new(out).lines().flatten() { if let Some(g) = l.strip_prefix("ack ") { a2.store(g.parse().unwrap(), Ordering::SeqCst); } } });
    if crash == "none" {
        std::thread::sleep(std::time::Duration::from_millis(delay_ms));
        child.kill().unwrap(); // SIGKILL
    }
    let status = child.wait().unwrap();
    th.join().unwrap();
    let mut errtxt = String::new();
    if let Some(mut e) = child.stderr.take() { use std::io::Read; e.read_to_string(&mut errtxt).ok(); }
    let min_ack = acked.load(Ordering::SeqCst);
    let sidecar_at_kill = sidecars(&db);
    // two copies so each reader sees the raw post-crash files
    let dir_a = scratch(&format!("t3/{engine}-{tag}-A.db"));
    let dir_b = scratch(&format!("t3/{engine}-{tag}-B.db"));
    copy_db(&db, &dir_a);
    copy_db(&db, &dir_b);
    // order 1: Turso first, then sqlite3 on the same files
    let t_first = check_turso(dir_a.to_str().unwrap()).await;
    let s_after_t = check_sqlite(dir_a.to_str().unwrap());
    // order 2: sqlite3 first, then Turso
    let s_first = check_sqlite(dir_b.to_str().unwrap());
    let t_after_s = check_turso(dir_b.to_str().unwrap()).await;
    let mut verdicts = serde_json::Map::new();
    let mut all_ok = true;
    let mut gens = vec![];
    for (k, r) in [("turso_first", t_first), ("sqlite3_after_turso", s_after_t), ("sqlite3_first", s_first), ("turso_after_sqlite3", t_after_s)] {
        match r {
            Ok(c) => { let (ok, why) = judge(&c, min_ack); all_ok &= ok; gens.push(c.gen_meta); verdicts.insert(k.into(), json!({"ok": ok, "gen": c.gen_meta, "why": why})); }
            Err(e) => { all_ok = false; verdicts.insert(k.into(), json!({"ok": false, "error": e})); }
        }
    }
    for p in [&db, &dir_a, &dir_b] { if all_ok { rm_db(p); } }
    json!({"engine": engine, "crash": crash, "delay_ms": delay_ms, "slow": slow, "killed_by_signal": format!("{status:?}"), "acked": min_ack,
           "writer_stderr": errtxt.chars().take(300).collect::<String>(), "sidecars_at_kill": sidecar_at_kill, "all_ok": all_ok, "gens": gens, "verdicts": verdicts})
}

#[tokio::main]
async fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a.get(1).map(|s| s.as_str()) == Some("writer") {
        writer(&a[2], &a[3], &a[4], a[5] == "slow").await;
        return;
    }
    // ---- part 1: CAS semantics on both engines
    let mut report = json!({});
    {
        let db = scratch("t3/cas.db"); rm_db(&db);
        setup("turso", db.to_str().unwrap()).await;
        let d = turso_builder(db.to_str().unwrap()).build().await.unwrap();
        let c = d.connect().unwrap();
        let ok = c.execute("UPDATE records SET body='x', rev='r1' WHERE id='t000' AND rev='r0'", ()).await.unwrap();
        let stale = c.execute("UPDATE records SET body='y', rev='r2' WHERE id='t000' AND rev='r0'", ()).await.unwrap();
        let missing = c.execute("UPDATE records SET body='y' WHERE id='nope' AND rev='r0'", ()).await.unwrap();
        let rolled = {
            c.execute("BEGIN", ()).await.unwrap();
            c.execute("UPDATE records SET body='tmp' WHERE id='t001'", ()).await.unwrap();
            c.execute("DELETE FROM records WHERE id='t002'", ()).await.unwrap();
            c.execute("ROLLBACK", ()).await.unwrap();
            turso_rows(&c, "SELECT (SELECT body FROM records WHERE id='t001'), (SELECT count(*) FROM records WHERE id='t002')").await.unwrap()
        };
        let constraint_mid_txn = {
            c.execute("BEGIN", ()).await.unwrap();
            c.execute("UPDATE records SET body='tmp' WHERE id='t003'", ()).await.unwrap();
            let e = c.execute("INSERT INTO records(id,slug,path,header,body,rev) VALUES ('dupslug','TRACKED-4','p','{}','b','r')", ()).await.err().map(|e| e.to_string());
            c.execute("ROLLBACK", ()).await.unwrap();
            json!({"dup_slug_error": e, "t003_body_after_rollback": turso_rows(&c, "SELECT body FROM records WHERE id='t003'").await.unwrap()})
        };
        let returning = turso_rows(&c, "UPDATE records SET body='z', rev='r9' WHERE id='t005' AND rev='r0' RETURNING id, rev").await;
        let stmt_changes = {
            let mut st = c.prepare("UPDATE records SET dirty=0 WHERE id='t006'").await.unwrap();
            let n = st.execute(()).await.unwrap();
            json!({"execute_return": n})
        };
        let nested = { let r = c.execute("BEGIN", ()).await; let r2 = c.execute("BEGIN", ()).await; let _ = c.execute("ROLLBACK", ()).await; format!("{:?} / {:?}", r.map_err(|e| e.to_string()), r2.map_err(|e| e.to_string())) };
        report["turso_cas"] = json!({"matching": ok, "stale": stale, "missing_row": missing, "rollback_restores": rolled, "constraint_in_txn": constraint_mid_txn, "update_returning": format!("{returning:?}"), "stmt": stmt_changes,
            "nested_begin": nested
        });
    }
    println!("{}", report["turso_cas"]);

    // ---- part 2: crash tests
    let mut runs = vec![];
    let points = ["after-begin", "mid-updates", "before-commit", "after-commit"];
    let mut n = 0;
    for engine in ["turso", "rusqlite"] {
        for p in points { for rep in 0..5 { n += 1; runs.push(run_one(engine, p, 0, true, &format!("det-{p}-{rep}")).await); } }
        // random timed kills, slow writer so most land mid-transaction, then fast writer
        let mut seed = 12345u64;
        let timed = if engine == "turso" { 70 } else { 25 };
        for k in 0..timed {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            let delay = if k % 7 == 6 { 1500 + (seed >> 33) % 2500 } else { 30 + (seed >> 33) % 600 };
            n += 1;
            runs.push(run_one(engine, "none", delay, k % 2 == 0, &format!("rand-{k}")).await);
        }
        eprintln!("{engine} done, {n} runs so far");
    }
    let summarise = |e: &str| {
        let rs: Vec<_> = runs.iter().filter(|r| r["engine"] == e).collect();
        let bad: Vec<_> = rs.iter().filter(|r| !r["all_ok"].as_bool().unwrap()).collect();
        json!({"runs": rs.len(), "failures": bad.len(), "failure_detail": bad.iter().take(8).collect::<Vec<_>>()})
    };
    report["crash_summary"] = json!({"turso": summarise("turso"), "rusqlite": summarise("rusqlite")});
    report["runs"] = json!(runs);
    write_result("t3_commit.json", &report);
    println!("{}", serde_json::to_string_pretty(&report["crash_summary"]).unwrap());
}
