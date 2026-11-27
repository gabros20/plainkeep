//! pk-bench: corpus generators and the benchmarks for the design's §4.7 targets.
//! Every subcommand prints ONE JSON line on stdout (human notes go to stderr); bench.sh aggregates.
mod corpus;
use corpus::*;
use pk_kernel::durable::{Durability, FileSync};
use pk_kernel::model::{Change, Op, Store};
use pk_kernel::Kernel;
use pkf_codec::{self as codec, Header, Value};
use rayon::prelude::*;
use serde_json::{json, Value as J};
use std::path::{Path, PathBuf};
use std::time::Instant;

fn args() -> Vec<String> {
    std::env::args().skip(1).collect()
}
fn opt(a: &[String], name: &str) -> Option<String> {
    a.iter().position(|x| x == name).and_then(|i| a.get(i + 1)).cloned()
}
fn opt_n(a: &[String], name: &str, d: usize) -> usize {
    opt(a, name).and_then(|v| v.parse().ok()).unwrap_or(d)
}
fn ms(t: Instant) -> f64 {
    t.elapsed().as_secs_f64() * 1e3
}
fn rss_mb() -> f64 {
    let mut ru: libc::rusage = unsafe { std::mem::zeroed() };
    unsafe { libc::getrusage(libc::RUSAGE_SELF, &mut ru) };
    #[cfg(target_os = "macos")]
    {
        ru.ru_maxrss as f64 / 1048576.0
    }
    #[cfg(not(target_os = "macos"))]
    {
        ru.ru_maxrss as f64 / 1024.0
    }
}
fn pct(sorted: &[f64], p: f64) -> f64 {
    if sorted.is_empty() {
        return 0.0;
    }
    let i = ((sorted.len() as f64 - 1.0) * p).round() as usize;
    sorted[i]
}
fn lat(v: &[f64]) -> J {
    let mut s = v.to_vec();
    s.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let mean = s.iter().sum::<f64>() / s.len().max(1) as f64;
    json!({"n": s.len(), "p50_ms": r3(pct(&s, 0.5)), "p95_ms": r3(pct(&s, 0.95)), "p99_ms": r3(pct(&s, 0.99)), "max_ms": r3(*s.last().unwrap_or(&0.0)), "mean_ms": r3(mean)})
}
fn r3(x: f64) -> f64 {
    (x * 1000.0).round() / 1000.0
}
fn emit(bench: &str, mut j: J) {
    j["bench"] = json!(bench);
    j["rss_mb"] = json!(r3(rss_mb()));
    println!("{}", j);
}
fn dur_of(a: &[String]) -> Durability {
    Durability::named(&opt(a, "--dur").unwrap_or_else(|| "full".into()))
}
fn open(dir: &Path, d: Durability) -> Kernel {
    Kernel::open(dir, d).expect("open kernel")
}
fn ensure_index(k: &mut Kernel) {
    if k.index.count("records").unwrap() == 0 {
        k.rebuild_index().unwrap();
    } else {
        k.reconcile().unwrap();
    }
}
fn s(x: &str) -> Value {
    Value::Str(x.to_string())
}

fn main() {
    let a = args();
    let cmd = a.first().map(String::as_str).unwrap_or("");
    let dir = a.get(1).map(PathBuf::from).unwrap_or_default();
    match cmd {
        "gen-notes" => gen_notes_cmd(&dir, &a),
        "gen-table" => gen_table(&dir, &a),
        "first-index" => first_index(&dir, &a),
        "warm" => warm(&dir, &a),
        "update" => update(&dir, &a),
        "search" => search(&dir, &a),
        "commits" => commits(&dir, &a),
        "relocate" => relocate(&dir, &a),
        "codec" => codec_bench(&dir, &a),
        "scan" => scan(&dir, &a),
        "fsync" => fsync_bench(&dir, &a),
        _ => {
            eprintln!("usage: pk-bench gen-notes|gen-table|first-index|warm|update|search|commits|relocate|codec|scan|fsync DIR [opts]");
            std::process::exit(2);
        }
    }
}

// ------------------------------------------------------------------ generators
fn gen_notes_cmd(dir: &Path, a: &[String]) {
    let n = opt_n(a, "--n", 10_000);
    let seed = opt_n(a, "--seed", 7) as u64;
    if dir.exists() {
        std::fs::remove_dir_all(dir).unwrap();
    }
    std::fs::create_dir_all(dir).unwrap();
    let t = Instant::now();
    let bytes = corpus::gen_notes(dir, n, seed);
    emit("gen-notes", json!({"notes": n, "bytes": bytes, "mean_kb": r3(bytes as f64 / n as f64 / 1024.0), "ms": r3(ms(t))}));
}

fn event(i: usize, rng: &mut Rng, v: &Vocab) -> (Header, String, String) {
    let mut h = Header::new();
    h.set("type", s("event"));
    h.set("id", s(&format!("pk_e{:011x}", i)));
    h.set("title", s(&format!("Event {i} {}", v.pick(rng))));
    h.set("kind", s(["click", "view", "purchase", "login", "error"][rng.below(5)]));
    h.set("ts", s(&format!("2026-{:02}-{:02}T{:02}:{:02}:00Z", 1 + rng.below(11), 1 + rng.below(27), rng.below(24), rng.below(60))));
    h.set("user", s(&format!("user{}", rng.below(5000))));
    h.set("amount", Value::Num(format!("{}.{:02}", rng.below(5000), rng.below(100)).replace(".00", "")));
    h.set("tags", Value::List((0..rng.range(1, 3)).map(|_| s(v.at(100 + rng.below(200)))).collect()));
    let mut body = String::new();
    for _ in 0..rng.range(15, 50) {
        body.push_str(v.pick(rng));
        body.push(' ');
    }
    body.push('\n');
    (h, format!("event-{i}"), body)
}

/// A 100k-record table collection (type `event`, storage: table) written directly in one transaction.
fn gen_table(dir: &Path, a: &[String]) {
    let n = opt_n(a, "--n", 100_000);
    if dir.exists() {
        std::fs::remove_dir_all(dir).unwrap();
    }
    std::fs::create_dir_all(dir).unwrap();
    let t = Instant::now();
    corpus::write_vault_basics(dir, &[("event", "table")]);
    let k = open(dir, Durability::NONE);
    let v = Vocab::new(30_000, 11);
    let mut rng = Rng::new(11);
    k.table.con.execute_batch("BEGIN").unwrap();
    for i in 0..n {
        let (h, slug, body) = event(i, &mut rng, &v);
        let ch = Change { op: Op::Put, id: h.get_str("id").unwrap().into(), slug: slug.clone(), path: format!("events/{slug}.md"), header: Some(h), body: Some(body), base: None, store: Some(Store::Table) };
        k.table.cas(&ch).unwrap();
    }
    k.table.con.execute_batch("COMMIT").unwrap();
    emit("gen-table", json!({"rows": n, "ms": r3(ms(t))}));
}

// ------------------------------------------------------------------ first index
fn first_index(dir: &Path, a: &[String]) {
    let mut k = open(dir, Durability::NONE);
    let st = k.rebuild_index().unwrap();
    let stats = k.index.stats().unwrap();
    let idx_bytes = std::fs::metadata(dir.join(".pk/index.sqlite")).map(|m| m.len()).unwrap_or(0);
    let _ = a;
    emit("first-index", json!({"stats": serde_json::to_value(&st).unwrap(), "index": stats, "index_bytes": idx_bytes, "wall_ms": r3(st.total_ms)}));
}

/// Warm start: an existing index, a reconcile that finds nothing changed, and a first query.
fn warm(dir: &Path, _a: &[String]) {
    let t0 = Instant::now();
    let mut k = open(dir, Durability::NONE);
    let t_open = ms(t0);
    let t1 = Instant::now();
    let st = k.reconcile().unwrap();
    let t_rec = ms(t1);
    let t2 = Instant::now();
    let hits = k.index.search("the", None, 20).unwrap().len();
    emit("warm", json!({"open_ms": r3(t_open), "reconcile_ms": r3(t_rec), "first_query_ms": r3(ms(t2)), "files_seen": st.files_seen, "reindexed": st.reindexed, "removed": st.removed, "hits": hits, "total_ms": r3(ms(t0))}));
}

// ------------------------------------------------------------------ one update
fn note_paths(k: &Kernel) -> Vec<String> {
    let mut st = k.index.con.prepare("SELECT path FROM records WHERE type = 'note' ORDER BY rowid").unwrap();
    st.query_map([], |r| r.get::<_, String>(0)).unwrap().map(|x| x.unwrap()).collect()
}

fn edit(rec: &pk_kernel::model::Rec, id: &str, i: usize, other: &str, v: &Vocab, rng: &mut Rng) -> Change {
    let mut h = rec.header.clone();
    h.set("updated", s(&format!("2026-11-26T{:02}:{:02}:00Z", i % 24, i % 60)));
    let body = format!("{}\nUpdate {i}: revisited [[{other}]] with {} {} #{}.\n", rec.body, v.pick(rng), v.pick(rng), v.at(100 + rng.below(100)));
    Kernel::put(rec, id, h, &body)
}

fn update(dir: &Path, a: &[String]) {
    let n = opt_n(a, "--n", 1000);
    let d = dur_of(a);
    let mut k = open(dir, d);
    ensure_index(&mut k);
    let paths = note_paths(&k);
    let v = Vocab::new(30_000, 7);
    let mut rng = Rng::new(99);
    let (mut commit, mut total) = (Vec::new(), Vec::new());
    for i in 0..n + 20 {
        let path = &paths[rng.below(paths.len())];
        let other = paths[rng.below(paths.len())].rsplit('/').next().unwrap().trim_end_matches(".md").to_string();
        let t0 = Instant::now();
        let fr = k.files.read(path).unwrap();
        let id = fr.rec.header.get_str("id").unwrap().to_string();
        let ch = edit(&fr.rec, &id, i, &other, &v, &mut rng);
        let t1 = Instant::now();
        k.commit(vec![ch]).unwrap();
        if i >= 20 {
            commit.push(ms(t1));
            total.push(ms(t0));
        }
    }
    // watcher-style: an editor saved the file (no engine, no fsync); only the index follows
    let mut reindex = Vec::new();
    for i in 0..n + 20 {
        let path = &paths[rng.below(paths.len())];
        let other = paths[rng.below(paths.len())].rsplit('/').next().unwrap().trim_end_matches(".md").to_string();
        let fr = k.files.read(path).unwrap();
        let id = fr.rec.header.get_str("id").unwrap().to_string();
        let ch = edit(&fr.rec, &id, i, &other, &v, &mut rng);
        let text = codec::canonical(ch.header.as_ref().unwrap(), ch.body.as_deref().unwrap()).unwrap();
        std::fs::write(dir.join(path), text).unwrap();
        let t = Instant::now();
        k.index_file(path).unwrap();
        if i >= 20 {
            reindex.push(ms(t));
        }
    }
    emit("update", json!({"durability": d.label(), "commit_only": lat(&commit), "read_plan_commit": lat(&total), "index_only_after_outside_save": lat(&reindex)}));
}

// ------------------------------------------------------------------ search
fn search(dir: &Path, a: &[String]) {
    let n = opt_n(a, "--n", 1000);
    let mut k = open(dir, Durability::NONE);
    ensure_index(&mut k);
    let v = Vocab::new(30_000, 7);
    let mut rng = Rng::new(5);
    let total_recs = k.index.count("records").unwrap().max(1) as usize;
    let mut kinds: std::collections::BTreeMap<&str, Vec<f64>> = Default::default();
    let mut all = Vec::new();
    let mut hits_total = 0usize;
    for i in 0..n + 100 {
        let kind = ["common", "mid", "rare", "prefix", "phrase", "and", "or", "tag+text", "title"][i % 9];
        let (q, tag): (String, Option<String>) = match kind {
            "common" => (v.at(30 + rng.below(270)).to_string(), None),
            "mid" => (v.at(1000 + rng.below(5000)).to_string(), None),
            "rare" => (v.at(12000 + rng.below(15000)).to_string(), None),
            "prefix" => (format!("{}*", v.at(500 + rng.below(4000)).chars().take(3).collect::<String>()), None),
            "phrase" => {
                let rid = 1 + rng.below(total_recs) as i64;
                let text: String = k.index.con.query_row("SELECT body FROM fts WHERE rowid = ?", [rid], |r| r.get(0)).unwrap_or_default();
                let body: Vec<&str> = text.split_whitespace().filter(|w| w.chars().all(|c| c.is_ascii_alphabetic()) && w.len() > 2).collect();
                let j = rng.below(body.len().saturating_sub(3).max(1));
                (format!("\"{} {}\"", body.get(j).unwrap_or(&"the"), body.get(j + 1).unwrap_or(&"of")), None)
            }
            "and" => (format!("{} {}", v.at(300 + rng.below(2000)), v.at(300 + rng.below(2000))), None),
            "or" => (format!("{} OR {}", v.at(1000 + rng.below(3000)), v.at(1000 + rng.below(3000))), None),
            "tag+text" => (v.at(200 + rng.below(1500)).to_string(), Some(v.at(100 + rng.below(300)).to_string())),
            _ => (format!("title:{}", v.at(100 + rng.below(1500))), None),
        };
        let t = Instant::now();
        let hits = k.index.search(&q, tag.as_deref(), 20).unwrap();
        let e = ms(t);
        if i >= 100 {
            all.push(e);
            hits_total += hits.len();
            kinds.entry(kind).or_default().push(e);
        }
    }
    // with snippets for the page of results (the two-step form a UI would use)
    let mut snip = Vec::new();
    for i in 0..n.min(300) {
        let q = v.at(100 + (i * 7) % 3000).to_string();
        let t = Instant::now();
        let _ = k.index.search_snippets(&q, 20).unwrap();
        snip.push(ms(t));
    }
    let by_kind: serde_json::Map<String, J> = kinds.iter().map(|(k, v)| (k.to_string(), lat(v))).collect();
    emit("search", json!({"overall": lat(&all), "by_kind": by_kind, "with_snippets": lat(&snip), "avg_hits": r3(hits_total as f64 / all.len() as f64)}));
}

// ------------------------------------------------------------------ commits
fn commits(dir: &Path, a: &[String]) {
    let n = opt_n(a, "--n", 200);
    let d = dur_of(a);
    let mut k = open(dir, d);
    corpus::write_vault_basics(dir, &[("event", "table")]);
    ensure_index(&mut k);
    let v = Vocab::new(30_000, 7);
    let mut rng = Rng::new(3);
    let mut out = serde_json::Map::new();

    // 1000-record changesets: new files, new rows, then a mixed 500 + 500
    let existing_events: i64 = k.index.con.query_row("SELECT count(*) FROM records WHERE type = 'event'", [], |r| r.get(0)).unwrap();
    let base = 1_000_000 + existing_events as usize + opt_n(a, "--salt", 0);
    let mk_files = |from: usize, cnt: usize, rng: &mut Rng| -> Vec<Change> {
        (from..from + cnt)
            .map(|i| {
                let mut h = Header::new();
                h.set("type", s("note"));
                h.set("id", s(&format!("pk_bulk{:08x}", i)));
                h.set("title", s(&format!("Bulk {i}")));
                let mut body = String::new();
                for _ in 0..120 {
                    body.push_str(v.pick(rng));
                    body.push(' ');
                }
                Change { op: Op::Put, id: format!("pk_bulk{:08x}", i), slug: format!("bulk-{i}"), path: format!("notes/bulk/bulk-{i}.md"), header: Some(h), body: Some(body), base: None, store: None }
            })
            .collect()
    };
    let mk_rows = |from: usize, cnt: usize, rng: &mut Rng| -> Vec<Change> {
        (from..from + cnt)
            .map(|i| {
                let (h, slug, body) = event(i, rng, &v);
                Change { op: Op::Put, id: h.get_str("id").unwrap().into(), slug: slug.clone(), path: format!("events/{slug}.md"), header: Some(h), body: Some(body), base: None, store: None }
            })
            .collect()
    };
    let t = Instant::now();
    k.commit(mk_files(base, 1000, &mut rng)).unwrap();
    let e = ms(t);
    out.insert("changeset_1000_files".into(), json!({"ms": r3(e), "records_per_s": r3(1000.0 / (e / 1e3))}));
    let t = Instant::now();
    k.commit(mk_rows(base, 1000, &mut rng)).unwrap();
    let e = ms(t);
    out.insert("changeset_1000_rows".into(), json!({"ms": r3(e), "records_per_s": r3(1000.0 / (e / 1e3))}));
    let t = Instant::now();
    let mut mixed = mk_files(base + 2000, 500, &mut rng);
    mixed.extend(mk_rows(base + 2000, 500, &mut rng));
    k.commit(mixed).unwrap();
    let e = ms(t);
    out.insert("changeset_1000_mixed".into(), json!({"ms": r3(e), "records_per_s": r3(1000.0 / (e / 1e3))}));

    // single-record latencies
    let (mut f1, mut r1, mut m1) = (Vec::new(), Vec::new(), Vec::new());
    for i in 0..n + 10 {
        let fid = format!("pk_bulk{:08x}", base + rng.below(1000));
        let rid = format!("pk_e{:011x}", base + rng.below(1000));
        let frec = k.index.find_by_id(&fid).unwrap().unwrap();
        let fr = k.files.read(&frec.path).unwrap().rec;
        let tr = k.table.read(&rid).unwrap().unwrap().rec;
        let mut fh = fr.header.clone();
        fh.set("status", s(&format!("s{i}")));
        let mut th = tr.header.clone();
        th.set("status", s(&format!("s{i}")));
        let c_file = Kernel::put(&fr, &fid, fh.clone(), &format!("{}x{i}\n", fr.body));
        let c_row = Kernel::put(&tr, &rid, th.clone(), &format!("{}x{i}\n", tr.body));
        let mut c_row = c_row;
        c_row.store = Some(Store::Table);
        if i % 3 == 0 {
            let t = Instant::now();
            k.commit(vec![c_file]).unwrap();
            if i >= 10 {
                f1.push(ms(t));
            }
        } else if i % 3 == 1 {
            let t = Instant::now();
            k.commit(vec![c_row]).unwrap();
            if i >= 10 {
                r1.push(ms(t));
            }
        } else {
            let t = Instant::now();
            k.commit(vec![c_file, c_row]).unwrap();
            if i >= 10 {
                m1.push(ms(t));
            }
        }
    }
    out.insert("single_file".into(), lat(&f1));
    out.insert("single_row".into(), lat(&r1));
    out.insert("mixed_file_plus_row".into(), lat(&m1));
    emit("commits", json!({"durability": d.label(), "results": out}));
}

// ------------------------------------------------------------------ relocation
fn hash_map(k: &Kernel) -> (std::collections::HashMap<String, String>, usize) {
    let v = k.scan_all().unwrap();
    let errs = v.errors.len();
    let m = v.recs.par_iter().filter(|(_, c)| c.header.get_str("type") != Some("type")).map(|(id, c)| (id.clone(), codec::content_hash(&c.header, &c.body).unwrap())).collect();
    (m, errs)
}

fn relocate(dir: &Path, a: &[String]) {
    let ty = opt(a, "--type").unwrap_or_else(|| "source".into());
    let d = dur_of(a);
    let mut k = open(dir, d);
    let t = Instant::now();
    let (before, e0) = hash_map(&k);
    let t_scan = ms(t);
    let t = Instant::now();
    let n1 = k.relocate(&ty, Store::Table).unwrap();
    let t_to_table = ms(t);
    let (mid, e1) = hash_map(&k);
    let in_table: i64 = k.table.con.query_row("SELECT count(*) FROM records", [], |r| r.get(0)).unwrap();
    let t = Instant::now();
    let n2 = k.relocate(&ty, Store::Files).unwrap();
    let t_to_files = ms(t);
    let (after, e2) = hash_map(&k);
    emit("relocate", json!({
        "durability": d.label(), "records": n1, "moved_back": n2, "rows_in_table_after_first_move": in_table,
        "full_scan_hash_ms": r3(t_scan), "files_to_table_ms": r3(t_to_table), "table_to_files_ms": r3(t_to_files),
        "verified_table_hashes_equal": before == mid, "verified_roundtrip_hashes_equal": before == after,
        "records_hashed": before.len(), "scan_errors": [e0, e1, e2],
    }));
}

// ------------------------------------------------------------------ plain scan and codec
fn scan(dir: &Path, _a: &[String]) {
    let k = open(dir, Durability::NONE);
    let t = Instant::now();
    let (files, errs) = k.files.scan();
    let e = ms(t);
    let bytes: u64 = files.iter().map(|f| f.size as u64).sum();
    emit("scan", json!({"files": files.len(), "errors": errs.len(), "mb": r3(bytes as f64 / 1e6), "ms": r3(e)}));
}

fn codec_bench(dir: &Path, _a: &[String]) {
    let k = open(dir, Durability::NONE);
    let paths: Vec<String> = k.files.list().into_iter().map(|x| x.0).collect();
    let data: Vec<Vec<u8>> = paths.iter().map(|p| std::fs::read(dir.join(p)).unwrap()).collect();
    let total: usize = data.iter().map(|d| d.len()).sum();
    let mb = total as f64 / 1e6;
    let reps = 5;
    let run = |f: &dyn Fn(&[u8])| -> f64 {
        let mut best = f64::MAX;
        for _ in 0..reps {
            let t = Instant::now();
            for d in &data {
                f(d);
            }
            best = best.min(t.elapsed().as_secs_f64());
        }
        mb / best
    };
    let parse = run(&|d| {
        let _ = codec::parse(d).unwrap();
    });
    let canon = run(&|d| {
        let (h, b) = codec::parse(d).unwrap();
        let _ = codec::canonical(&h, &b).unwrap();
    });
    let full = run(&|d| {
        let (h, b) = codec::parse(d).unwrap();
        let _ = codec::revision("x", &h, &b).unwrap();
    });
    let sha = run(&|d| {
        let _ = codec::sha256_hex(d);
    });
    let mut best = f64::MAX;
    for _ in 0..reps {
        let t = Instant::now();
        data.par_iter().for_each(|d| {
            let (h, b) = codec::parse(d).unwrap();
            let _ = codec::revision("x", &h, &b).unwrap();
        });
        best = best.min(t.elapsed().as_secs_f64());
    }
    emit("codec", json!({"files": data.len(), "mb": r3(mb),
        "parse_mb_s": r3(parse), "parse_canonical_mb_s": r3(canon), "parse_canonical_sha256_revision_mb_s": r3(full),
        "sha256_only_mb_s": r3(sha), "revision_parallel_mb_s": r3(mb / best), "threads": rayon::current_num_threads()}));
}

// ------------------------------------------------------------------ fsync semantics on this Mac
fn fsync_bench(dir: &Path, a: &[String]) {
    use std::io::Write;
    use std::os::fd::AsRawFd;
    let n = opt_n(a, "--n", 200);
    std::fs::create_dir_all(dir).unwrap();
    let mut out = serde_json::Map::new();
    let buf = vec![7u8; 4096];
    type SyncFn = Box<dyn Fn(&std::fs::File)>;
    let modes: Vec<(&str, SyncFn)> = vec![
        ("no sync", Box::new(|_| {})),
        ("fsync() (python os.fsync)", Box::new(|f| unsafe { assert_eq!(libc::fsync(f.as_raw_fd()), 0) })),
        ("fcntl(F_FULLFSYNC)", Box::new(|f| unsafe { assert!(libc::fcntl(f.as_raw_fd(), libc::F_FULLFSYNC) != -1) })),
        ("fcntl(F_BARRIERFSYNC)", Box::new(|f| unsafe { assert!(libc::fcntl(f.as_raw_fd(), 85) != -1) })),
        ("std File::sync_all()", Box::new(|f| f.sync_all().unwrap())),
        ("std File::sync_data()", Box::new(|f| f.sync_data().unwrap())),
    ];
    for (name, sync) in &modes {
        let p = dir.join("fs.bin");
        let mut f = std::fs::File::create(&p).unwrap();
        let mut v = Vec::new();
        for _ in 0..n {
            let t = Instant::now();
            f.write_all(&buf).unwrap();
            sync(&f);
            v.push(ms(t));
        }
        out.insert(format!("append 4KB + {name}"), lat(&v));
    }
    // the file-commit shape: new temp file, write, sync, rename, sync the folder
    for (name, fm, dm) in [("none", FileSync::None, FileSync::None), ("fsync", FileSync::Fsync, FileSync::Fsync), ("full", FileSync::Full, FileSync::Full), ("tuned (file fsync, no dir)", FileSync::Fsync, FileSync::None)] {
        let mut v = Vec::new();
        for i in 0..n {
            let t = Instant::now();
            let tmp = dir.join(".x.tmp");
            let mut f = std::fs::File::create(&tmp).unwrap();
            f.write_all(&buf).unwrap();
            pk_kernel::durable::sync_file(&f, fm).unwrap();
            drop(f);
            std::fs::rename(&tmp, dir.join(format!("f{}.md", i % 8))).unwrap();
            pk_kernel::durable::sync_dir(dir, dm).unwrap();
            v.push(ms(t));
        }
        out.insert(format!("atomic file replace, sync={name}"), lat(&v));
    }
    // SQLite: one autocommit INSERT per iteration
    for (jm, sy, ff) in [("WAL", "OFF", 0), ("WAL", "NORMAL", 0), ("WAL", "FULL", 0), ("WAL", "FULL", 1), ("WAL", "EXTRA", 1), ("DELETE", "FULL", 0), ("DELETE", "FULL", 1)] {
        let p = dir.join(format!("t-{jm}-{sy}-{ff}.sqlite"));
        let _ = std::fs::remove_file(&p);
        let _ = std::fs::remove_file(format!("{}-wal", p.display()));
        let con = rusqlite::Connection::open(&p).unwrap();
        con.pragma_update(None, "journal_mode", jm).unwrap();
        con.pragma_update(None, "synchronous", sy).unwrap();
        con.pragma_update(None, "fullfsync", ff).unwrap();
        con.execute_batch("CREATE TABLE t(a INTEGER PRIMARY KEY, b BLOB)").unwrap();
        let mut v = Vec::new();
        for _ in 0..n {
            let t = Instant::now();
            con.execute("INSERT INTO t(b) VALUES (?)", [&buf]).unwrap();
            v.push(ms(t));
        }
        out.insert(format!("sqlite insert+commit, journal={jm} synchronous={sy} fullfsync={ff}"), lat(&v));
    }
    emit("fsync", json!({"n": n, "results": out}));
}
