//! Shared pieces for the Turso-vs-SQLite prototype: schema, deterministic PKF rows, hashing, stats.
use pkf_codec as codec;
use pkf_codec::{Header, Value};
use std::path::PathBuf;

pub const SCRATCH: &str = "/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/turso";

pub fn scratch(name: &str) -> PathBuf {
    let p = PathBuf::from(SCRATCH).join(name);
    std::fs::create_dir_all(p.parent().unwrap()).ok();
    p
}
pub fn results_dir() -> PathBuf {
    let p = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../results");
    std::fs::create_dir_all(&p).ok();
    p
}
pub fn write_result(name: &str, v: &serde_json::Value) {
    let p = results_dir().join(name);
    std::fs::write(&p, serde_json::to_string_pretty(v).unwrap()).unwrap();
    eprintln!("wrote {}", p.display());
}

/// The exact PKF 0.4 section 8 statements, one per entry so each can be tried alone.
pub const SCHEMA_STMTS: &[(&str, &str)] = &[
    ("pkf_meta", "CREATE TABLE pkf_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)"),
    ("records", "CREATE TABLE records(
  id     TEXT PRIMARY KEY,
  slug   TEXT NOT NULL,
  path   TEXT NOT NULL,
  header TEXT NOT NULL CHECK (json_valid(header)),
  body   TEXT NOT NULL,
  rev    TEXT NOT NULL,
  dirty  INTEGER NOT NULL DEFAULT 1,
  type   TEXT GENERATED ALWAYS AS (json_extract(header, '$.type'))   VIRTUAL,
  title  TEXT GENERATED ALWAYS AS (json_extract(header, '$.title'))  VIRTUAL,
  kind   TEXT GENERATED ALWAYS AS (json_extract(header, '$.kind'))   VIRTUAL,
  status TEXT GENERATED ALWAYS AS (json_extract(header, '$.status')) VIRTUAL)"),
    ("records_slug", "CREATE UNIQUE INDEX records_slug ON records(slug COLLATE NOCASE)"),
    ("records_external", "CREATE TRIGGER records_external AFTER UPDATE OF header, body ON records
  WHEN NEW.rev = OLD.rev BEGIN UPDATE records SET dirty = 1 WHERE id = NEW.id; END"),
];
pub const INDEX_TYPE: &str = "CREATE INDEX records_type ON records(type, kind)";

pub struct Rng(u64);
impl Rng {
    pub fn new(seed: u64) -> Rng {
        Rng(seed.wrapping_mul(0x9E3779B97F4A7C15) ^ 0xD1B54A32D192ED03)
    }
    pub fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }
    pub fn below(&mut self, n: usize) -> usize {
        (self.next() % n.max(1) as u64) as usize
    }
    pub fn range(&mut self, lo: usize, hi: usize) -> usize {
        lo + self.below(hi - lo + 1)
    }
}

pub struct Vocab(pub Vec<String>);
impl Vocab {
    pub fn new(n: usize) -> Vocab {
        let mut r = Rng::new(99);
        let syl = ["ba", "ke", "mi", "to", "ra", "su", "len", "dor", "an", "ix", "pho", "ne", "tal", "vo", "qui"];
        let mut seen = std::collections::HashSet::new();
        let mut w = Vec::new();
        while w.len() < n {
            let k = r.range(2, 5);
            let s: String = (0..k).map(|_| syl[r.below(syl.len())]).collect();
            if seen.insert(s.clone()) {
                w.push(s);
            }
        }
        Vocab(w)
    }
    /// Zipf-ish: squaring a uniform skews toward low ranks.
    pub fn pick(&self, r: &mut Rng) -> &str {
        let u = (r.next() >> 11) as f64 / (1u64 << 53) as f64;
        &self.0[((u * u * u) * self.0.len() as f64) as usize % self.0.len()]
    }
}

#[derive(Clone)]
pub struct Row {
    pub id: String,
    pub slug: String,
    pub path: String,
    pub header: String, // canonical JSON (row form)
    pub body: String,
    pub rev: String,
    pub hash: String, // canonical content hash
}

fn s(x: &str) -> Value {
    Value::Str(x.to_string())
}

/// A deterministic "post"/"event" row. `body_words` controls size: ~6 bytes per word.
pub fn make_row(i: usize, seed: u64, v: &Vocab, body_words: (usize, usize)) -> Row {
    let mut r = Rng::new(seed ^ (i as u64).wrapping_mul(0x517CC1B727220A95));
    let mut h = Header::new();
    let id = format!("pk_{:016x}", (i as u64).wrapping_mul(0x9E3779B97F4A7C15) >> 8);
    h.set("type", s("post"));
    h.set("id", s(&id));
    let uni = if i % 7 == 0 { " Ünï ✓ 日本語 😀" } else { "" };
    h.set("title", s(&format!("Post {i} {} {}{uni}", v.pick(&mut r), v.pick(&mut r))));
    h.set("kind", s(["article", "note", "link", "image", "video"][r.below(5)]));
    h.set("status", s(["draft", "live", "archived"][r.below(3)]));
    h.set("created", s(&format!("2026-{:02}-{:02}", 1 + r.below(11), 1 + r.below(27))));
    h.set("price", Value::Num(format!("{}.{:02}", r.below(5000), 1 + r.below(99))));
    h.set("tags", Value::List((0..r.range(1, 3)).map(|_| s(&v.0[r.below(200)])).collect()));
    let mut body = String::new();
    let n = r.range(body_words.0, body_words.1);
    for k in 0..n {
        body.push_str(v.pick(&mut r));
        body.push(if k % 14 == 13 { '\n' } else { ' ' });
    }
    if i % 7 == 0 {
        body.push_str("\nÜnïcode ✓ 日本語 😀 \\ \" tail\n");
    }
    body.push('\n');
    let slug = format!("post-{i}");
    let h = codec::from_json(&codec::to_json(&h)).unwrap(); // row form canonicalises numbers
    let body = codec::canon_body(&body);
    let hash = codec::content_hash(&h, &body).unwrap();
    let rev = codec::revision_from_hash(&slug, &hash);
    Row { path: format!("posts/{slug}.md"), header: codec::to_json(&h), id, slug, body, rev, hash }
}

pub fn gen_rows(n: usize, seed: u64, body_words: (usize, usize)) -> Vec<Row> {
    let v = Vocab::new(20000);
    (0..n).map(|i| make_row(i, seed, &v, body_words)).collect()
}

/// Recompute the canonical content hash of a stored (header-json, body) pair.
pub fn hash_of(header_json: &str, body: &str) -> String {
    let h = codec::from_json(header_json).expect("from_json");
    codec::content_hash(&h, body).expect("hash")
}

pub fn pct(v: &mut Vec<f64>, p: f64) -> f64 {
    if v.is_empty() {
        return 0.0;
    }
    v.sort_by(|a, b| a.partial_cmp(b).unwrap());
    v[(((v.len() - 1) as f64) * p).round() as usize]
}
pub fn median(v: &mut Vec<f64>) -> f64 {
    pct(v, 0.5)
}

/// Peak RSS of this process in MB (macOS reports bytes).
pub fn peak_rss_mb() -> f64 {
    unsafe {
        let mut ru: libc::rusage = std::mem::zeroed();
        libc::getrusage(libc::RUSAGE_SELF, &mut ru);
        ru.ru_maxrss as f64 / 1048576.0
    }
}

pub fn turso_builder(path: &str) -> turso::Builder {
    turso::Builder::new_local(path).experimental_generated_columns(true)
}

pub async fn turso_rows(conn: &turso::Connection, sql: &str) -> Result<Vec<Vec<String>>, String> {
    let mut rows = conn.query(sql, ()).await.map_err(|e| e.to_string())?;
    let mut out = vec![];
    while let Some(r) = rows.next().await.map_err(|e| e.to_string())? {
        let mut v = vec![];
        for i in 0..r.column_count() {
            v.push(match r.get_value(i).map_err(|e| e.to_string())? {
                turso::Value::Null => "NULL".into(),
                turso::Value::Integer(x) => x.to_string(),
                turso::Value::Real(x) => x.to_string(),
                turso::Value::Text(t) => t,
                turso::Value::Blob(b) => format!("blob({})", b.len()),
            });
        }
        out.push(v);
    }
    Ok(out)
}

/// Same row after an edit: new body text, recomputed hash and rev (what the engine would write).
pub fn edit_row(r: &Row, tag: &str) -> Row {
    let h = codec::from_json(&r.header).unwrap();
    let body = codec::canon_body(&format!("{}\nedited {tag}\n", r.body));
    let hash = codec::content_hash(&h, &body).unwrap();
    Row { rev: codec::revision_from_hash(&r.slug, &hash), hash, body, ..r.clone() }
}

pub const FILE_PREFIX: &[&str] = &["", "-wal", "-shm", "-journal", ".tshm", "-log", "-tshm", "-info"];
/// List every file next to `db` (same stem) with its size, so unknown sidecars show up.
pub fn sidecars(db: &std::path::Path) -> Vec<(String, u64)> {
    let dir = db.parent().unwrap();
    let stem = db.file_name().unwrap().to_string_lossy().to_string();
    let mut v: Vec<(String, u64)> = std::fs::read_dir(dir).unwrap().flatten()
        .filter(|e| e.file_name().to_string_lossy().starts_with(&stem))
        .map(|e| (e.file_name().to_string_lossy().to_string(), e.metadata().map(|m| m.len()).unwrap_or(0))).collect();
    v.sort();
    v
}
pub fn rm_db(db: &std::path::Path) {
    for (n, _) in sidecars(db) { let _ = std::fs::remove_file(db.parent().unwrap().join(n)); }
}
/// `sqlite3` CLI: run SQL, return stdout+stderr trimmed.
pub fn sqlite3(db: &std::path::Path, sql: &str) -> String {
    let o = std::process::Command::new("sqlite3").arg(db).arg(sql).output().unwrap();
    format!("{}{}", String::from_utf8_lossy(&o.stdout), String::from_utf8_lossy(&o.stderr)).trim().to_string()
}
/// SQLite header bytes 18/19: file format write/read version (1 = rollback journal, 2 = WAL).
pub fn header_versions(db: &std::path::Path) -> (u8, u8) {
    use std::io::Read;
    let mut b = [0u8; 100];
    std::fs::File::open(db).unwrap().read_exact(&mut b).unwrap();
    (b[18], b[19])
}
