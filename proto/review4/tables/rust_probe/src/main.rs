use rusqlite::{functions::FunctionFlags, Connection};
fn main() {
    let path = std::env::args().nth(1).expect("db path");
    let mode = std::env::args().nth(2).unwrap_or("innocuous".into());
    let con = Connection::open(&path).unwrap();
    con.execute_batch("PRAGMA trusted_schema=OFF").unwrap();
    let ts: i64 = con.query_row("PRAGMA trusted_schema", [], |r| r.get(0)).unwrap();
    let mut flags = FunctionFlags::SQLITE_UTF8 | FunctionFlags::SQLITE_DETERMINISTIC;
    if mode == "innocuous" { flags |= FunctionFlags::SQLITE_INNOCUOUS; }
    con.create_scalar_function("write_through_pk_inbox", 0, flags, |_| Ok(1i64)).unwrap();
    let v: String = con.query_row("SELECT sqlite_version()", [], |r| r.get(0)).unwrap();
    let r = con.execute("UPDATE pkf_meta SET value=value WHERE key='epoch'", []);
    let fts = con.execute_batch("CREATE VIRTUAL TABLE temp.f USING fts5(x)").is_ok();
    println!("{{\"sqlite\":\"{}\",\"trusted_schema\":{},\"mode\":\"{}\",\"guarded_update\":\"{}\",\"fts5\":{}}}", v, ts, mode,
        match r { Ok(n) => format!("ok:{}", n), Err(e) => format!("err:{}", e) }, fts);
}
