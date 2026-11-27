//! `.pk/index.sqlite`: a rebuildable projection of both stores (design §4.7).
//! records, links (resolved + unresolved + ambiguous), backlinks, tags, properties, FTS5 full text.
use crate::extract::{extract, Extracted};
use crate::model::*;
use crate::store::{FileRec, TableRow};
use rusqlite::{params, Connection, OptionalExtension};
use std::collections::HashMap;
use std::path::Path;

const TABLES: &str = "
CREATE TABLE IF NOT EXISTS records(
  rowid INTEGER PRIMARY KEY,
  id TEXT NOT NULL UNIQUE,
  path TEXT NOT NULL,
  slug TEXT NOT NULL,
  store TEXT NOT NULL,
  type TEXT, title TEXT, kind TEXT, status TEXT,
  rev TEXT NOT NULL,
  mtime_ns INTEGER NOT NULL DEFAULT 0,
  size INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS links(src INTEGER NOT NULL, target TEXT NOT NULL, frag TEXT, dst INTEGER);
CREATE TABLE IF NOT EXISTS tags(rec INTEGER NOT NULL, tag TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS props(rec INTEGER NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(title, body, tags, tokenize='unicode61 remove_diacritics 2');
";

const SECONDARY: &str = "
CREATE INDEX IF NOT EXISTS records_slug ON records(slug);
CREATE INDEX IF NOT EXISTS records_path ON records(path);
CREATE INDEX IF NOT EXISTS records_type ON records(type);
CREATE INDEX IF NOT EXISTS links_src ON links(src);
CREATE INDEX IF NOT EXISTS links_dst ON links(dst);
CREATE INDEX IF NOT EXISTS links_target ON links(target);
CREATE INDEX IF NOT EXISTS tags_tag ON tags(tag, rec);
CREATE INDEX IF NOT EXISTS tags_rec ON tags(rec);
CREATE INDEX IF NOT EXISTS props_kv ON props(key, value);
CREATE INDEX IF NOT EXISTS props_rec ON props(rec);
";

pub struct Indexed {
    pub id: String,
    pub path: String,
    pub slug: String,
    pub store: Store,
    pub rev: String,
    pub mtime_ns: i64,
    pub size: i64,
    pub typ: Option<String>,
    pub kind: Option<String>,
    pub status: Option<String>,
    pub body: String,
    pub ex: Extracted,
}

impl Indexed {
    pub fn from_file(f: FileRec) -> Option<Indexed> {
        let id = f.rec.header.get_str("id")?.to_string();
        Some(Self::build(id, f.rec, f.mtime_ns, f.size))
    }
    pub fn from_row(r: TableRow) -> Indexed {
        Self::build(r.id, r.rec, 0, 0)
    }
    fn build(id: String, r: Rec, mtime_ns: i64, size: i64) -> Indexed {
        let ex = extract(&r.header, &r.body);
        Indexed {
            id,
            typ: r.header.get_str("type").map(String::from),
            kind: r.header.get_str("kind").map(String::from),
            status: r.header.get_str("status").map(String::from),
            path: r.path,
            slug: r.slug,
            store: r.store,
            rev: r.rev,
            mtime_ns,
            size,
            body: r.body,
            ex,
        }
    }
}

#[derive(Debug, Clone)]
pub struct IdxRec {
    pub rowid: i64,
    pub id: String,
    pub path: String,
    pub slug: String,
    pub store: Store,
    pub rev: String,
    pub mtime_ns: i64,
    pub size: i64,
}

pub struct Index {
    pub con: Connection,
}

#[derive(Debug, Default)]
pub struct Hit {
    pub rowid: i64,
    pub path: String,
    pub title: Option<String>,
    pub rank: f64,
}

impl Index {
    /// Open (creating if needed) the index at `path`. `bulk` relaxes durability for a rebuild.
    pub fn open(path: &Path) -> KResult<Index> {
        let con = Connection::open(path)?;
        con.busy_timeout(std::time::Duration::from_secs(30))?;
        con.pragma_update(None, "journal_mode", "WAL")?;
        con.pragma_update(None, "synchronous", "OFF")?; // a rebuildable cache: never worth an fsync
        con.pragma_update(None, "cache_size", -65536)?;
        con.pragma_update(None, "temp_store", "MEMORY")?;
        con.execute_batch(TABLES)?;
        let ix = Index { con };
        ix.con.execute_batch(SECONDARY)?;
        Ok(ix)
    }

    /// Delete any existing index files and make a fresh empty one (no secondary indexes yet).
    pub fn create_fresh(path: &Path) -> KResult<Index> {
        for ext in ["", "-wal", "-shm"] {
            let _ = std::fs::remove_file(format!("{}{}", path.display(), ext));
        }
        let con = Connection::open(path)?;
        con.pragma_update(None, "journal_mode", "OFF")?;
        con.pragma_update(None, "synchronous", "OFF")?;
        con.pragma_update(None, "cache_size", -262144)?;
        con.pragma_update(None, "temp_store", "MEMORY")?;
        con.pragma_update(None, "locking_mode", "EXCLUSIVE")?;
        con.execute_batch(TABLES)?;
        Ok(Index { con })
    }

    /// Bulk load (fresh index only): insert everything in one transaction, then build the secondary
    /// indexes and resolve links. Returns (records, duplicate ids skipped).
    pub fn bulk_load(&mut self, recs: Vec<Indexed>) -> KResult<(usize, usize)> {
        let tx = self.con.transaction()?;
        let mut dups = 0;
        let mut n = 0;
        {
            let mut ins = tx.prepare("INSERT OR IGNORE INTO records(id,path,slug,store,type,title,kind,status,rev,mtime_ns,size) VALUES (?,?,?,?,?,?,?,?,?,?,?)")?;
            let mut fts = tx.prepare("INSERT INTO fts(rowid,title,body,tags) VALUES (?,?,?,?)")?;
            let mut lk = tx.prepare("INSERT INTO links(src,target,frag,dst) VALUES (?,?,?,NULL)")?;
            let mut tg = tx.prepare("INSERT INTO tags(rec,tag) VALUES (?,?)")?;
            let mut pr = tx.prepare("INSERT INTO props(rec,key,value) VALUES (?,?,?)")?;
            let prof = std::env::var("PK_PROFILE").is_ok();
            let mut tm = [0f64; 5];
            for r in &recs {
                let t0 = std::time::Instant::now();
                let changed = ins.execute(params![r.id, r.path, r.slug, r.store.as_str(), r.typ, r.ex.title, r.kind, r.status, r.rev, r.mtime_ns, r.size])?;
                if changed == 0 {
                    dups += 1;
                    continue;
                }
                n += 1;
                let rowid = tx.last_insert_rowid();
                let t1 = std::time::Instant::now();
                fts.execute(params![rowid, r.ex.title, r.body, r.ex.tags_text])?;
                let t2 = std::time::Instant::now();
                for (t, f) in &r.ex.links {
                    lk.execute(params![rowid, t, f])?;
                }
                let t3 = std::time::Instant::now();
                for t in &r.ex.tags {
                    tg.execute(params![rowid, t])?;
                }
                for (k, v) in &r.ex.props {
                    pr.execute(params![rowid, k, v])?;
                }
                if prof {
                    let t4 = std::time::Instant::now();
                    tm[0] += (t1 - t0).as_secs_f64();
                    tm[1] += (t2 - t1).as_secs_f64();
                    tm[2] += (t3 - t2).as_secs_f64();
                    tm[3] += (t4 - t3).as_secs_f64();
                }
            }
            if prof {
                eprintln!("profile: records {:.0}ms fts {:.0}ms links {:.0}ms tags+props {:.0}ms", tm[0] * 1e3, tm[1] * 1e3, tm[2] * 1e3, tm[3] * 1e3);
            }
        }
        let t_c = std::time::Instant::now();
        tx.commit()?;
        let t_i = std::time::Instant::now();
        self.con.execute_batch(SECONDARY)?;
        let t_r = std::time::Instant::now();
        self.con.execute_batch(
            "UPDATE links SET dst = (SELECT r.rowid FROM records r WHERE r.slug = links.target ORDER BY r.path LIMIT 1);",
        )?;
        if std::env::var("PK_PROFILE").is_ok() {
            eprintln!("profile: commit {:.0}ms indexes {:.0}ms resolve {:.0}ms", (t_i - t_c).as_secs_f64() * 1e3, (t_r - t_i).as_secs_f64() * 1e3, t_r.elapsed().as_secs_f64() * 1e3);
        }
        Ok((n, dups))
    }

    /// After a bulk load: back to a normal, concurrent-reader-friendly mode.
    pub fn finish_bulk(&mut self) -> KResult<()> {
        self.con.pragma_update(None, "locking_mode", "NORMAL")?;
        self.con.pragma_update(None, "journal_mode", "WAL")?;
        self.con.pragma_update(None, "synchronous", "OFF")?;
        Ok(())
    }

    /// Group many incremental updates into one transaction (upsert/remove nest as savepoints).
    pub fn batch<T>(&mut self, f: impl FnOnce(&mut Index) -> KResult<T>) -> KResult<T> {
        self.con.execute_batch("BEGIN")?;
        match f(self) {
            Ok(v) => {
                self.con.execute_batch("COMMIT")?;
                Ok(v)
            }
            Err(e) => {
                let _ = self.con.execute_batch("ROLLBACK");
                Err(e)
            }
        }
    }

    pub fn find_by_id(&self, id: &str) -> KResult<Option<IdxRec>> {
        self.one("WHERE id = ?1", id)
    }
    pub fn find_file(&self, path: &str) -> KResult<Option<IdxRec>> {
        self.one("WHERE path = ?1 AND store = 'files'", path)
    }
    fn one(&self, cond: &str, arg: &str) -> KResult<Option<IdxRec>> {
        let sql = format!("SELECT rowid,id,path,slug,store,rev,mtime_ns,size FROM records {cond}");
        Ok(self
            .con
            .prepare_cached(&sql)?
            .query_row([arg], |r| {
                Ok(IdxRec { rowid: r.get(0)?, id: r.get(1)?, path: r.get(2)?, slug: r.get(3)?, store: Store::parse(&r.get::<_, String>(4)?), rev: r.get(5)?, mtime_ns: r.get(6)?, size: r.get(7)? })
            })
            .optional()?)
    }
    /// The id of a record using this slug, if any (case-insensitive: slugs are stored lowercased).
    pub fn slug_owner(&self, slug: &str) -> KResult<Option<String>> {
        Ok(self
            .con
            .prepare_cached("SELECT id FROM records WHERE slug = ? ORDER BY path LIMIT 1")?
            .query_row([slug.to_lowercase()], |r| r.get(0))
            .optional()?)
    }

    fn resolve(&self, slug: &str) -> KResult<()> {
        self.con.prepare_cached(
            "UPDATE links SET dst = (SELECT r.rowid FROM records r WHERE r.slug = ?1 ORDER BY r.path LIMIT 1) WHERE target = ?1",
        )?.execute([slug])?;
        Ok(())
    }

    /// Incrementally (re)index one record: its record row, FTS row, links, tags and properties,
    /// then re-resolve the links that point at its slug (before and after a rename).
    pub fn upsert(&mut self, r: &Indexed) -> KResult<()> {
        let tx = self.con.savepoint()?;
        let old: Option<(i64, String)> = tx
            .prepare_cached("SELECT rowid, slug FROM records WHERE id = ?")?
            .query_row([&r.id], |x| Ok((x.get(0)?, x.get(1)?)))
            .optional()?;
        let rowid = match &old {
            Some((rowid, _)) => {
                tx.prepare_cached("DELETE FROM fts WHERE rowid = ?")?.execute([rowid])?;
                tx.prepare_cached("DELETE FROM links WHERE src = ?")?.execute([rowid])?;
                tx.prepare_cached("DELETE FROM tags WHERE rec = ?")?.execute([rowid])?;
                tx.prepare_cached("DELETE FROM props WHERE rec = ?")?.execute([rowid])?;
                tx.prepare_cached("UPDATE records SET path=?,slug=?,store=?,type=?,title=?,kind=?,status=?,rev=?,mtime_ns=?,size=? WHERE rowid=?")?
                    .execute(params![r.path, r.slug, r.store.as_str(), r.typ, r.ex.title, r.kind, r.status, r.rev, r.mtime_ns, r.size, rowid])?;
                *rowid
            }
            None => {
                tx.prepare_cached("INSERT INTO records(id,path,slug,store,type,title,kind,status,rev,mtime_ns,size) VALUES (?,?,?,?,?,?,?,?,?,?,?)")?
                    .execute(params![r.id, r.path, r.slug, r.store.as_str(), r.typ, r.ex.title, r.kind, r.status, r.rev, r.mtime_ns, r.size])?;
                tx.last_insert_rowid()
            }
        };
        tx.prepare_cached("INSERT INTO fts(rowid,title,body,tags) VALUES (?,?,?,?)")?.execute(params![rowid, r.ex.title, r.body, r.ex.tags_text])?;
        {
            let mut lk = tx.prepare_cached(
                "INSERT INTO links(src,target,frag,dst) VALUES (?1,?2,?3,(SELECT x.rowid FROM records x WHERE x.slug = ?2 ORDER BY x.path LIMIT 1))",
            )?;
            for (t, f) in &r.ex.links {
                lk.execute(params![rowid, t, f])?;
            }
            let mut tg = tx.prepare_cached("INSERT INTO tags(rec,tag) VALUES (?,?)")?;
            for t in &r.ex.tags {
                tg.execute(params![rowid, t])?;
            }
            let mut pr = tx.prepare_cached("INSERT INTO props(rec,key,value) VALUES (?,?,?)")?;
            for (k, v) in &r.ex.props {
                pr.execute(params![rowid, k, v])?;
            }
        }
        tx.commit()?;
        match old {
            Some((_, os)) if os != r.slug => {
                self.resolve(&os)?;
                self.resolve(&r.slug)?;
            }
            None => self.resolve(&r.slug)?,
            _ => {}
        }
        Ok(())
    }

    pub fn remove_id(&mut self, id: &str) -> KResult<bool> {
        let Some(rec) = self.find_by_id(id)? else { return Ok(false) };
        let tx = self.con.savepoint()?;
        for sql in [
            "DELETE FROM fts WHERE rowid = ?",
            "DELETE FROM links WHERE src = ?",
            "DELETE FROM tags WHERE rec = ?",
            "DELETE FROM props WHERE rec = ?",
            "DELETE FROM records WHERE rowid = ?",
        ] {
            tx.prepare_cached(sql)?.execute([rec.rowid])?;
        }
        tx.commit()?;
        self.con.prepare_cached("UPDATE links SET dst = NULL WHERE dst = ?")?.execute([rec.rowid])?;
        self.resolve(&rec.slug)?;
        Ok(true)
    }

    /// path -> (mtime, size, id) of every file-store record, for the cheap reconcile.
    pub fn file_state(&self) -> KResult<HashMap<String, (i64, i64, String)>> {
        let mut st = self.con.prepare("SELECT path, mtime_ns, size, id FROM records WHERE store = 'files'")?;
        let rows = st.query_map([], |r| Ok((r.get::<_, String>(0)?, (r.get::<_, i64>(1)?, r.get::<_, i64>(2)?, r.get::<_, String>(3)?))))?;
        Ok(rows.collect::<Result<_, _>>()?)
    }
    /// id -> rev of every table-store record.
    pub fn table_state(&self) -> KResult<HashMap<String, String>> {
        let mut st = self.con.prepare("SELECT id, rev FROM records WHERE store = 'table'")?;
        let rows = st.query_map([], |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?)))?;
        Ok(rows.collect::<Result<_, _>>()?)
    }

    // ---- queries
    pub fn count(&self, table: &str) -> KResult<i64> {
        Ok(self.con.query_row(&format!("SELECT count(*) FROM {table}"), [], |r| r.get(0))?)
    }

    pub fn stats(&self) -> KResult<serde_json::Value> {
        let q = |sql: &str| -> i64 { self.con.query_row(sql, [], |r| r.get(0)).unwrap_or(-1) };
        Ok(serde_json::json!({
            "records": q("SELECT count(*) FROM records"),
            "links": q("SELECT count(*) FROM links"),
            "resolved": q("SELECT count(*) FROM links WHERE dst IS NOT NULL"),
            "unresolved": q("SELECT count(*) FROM links WHERE dst IS NULL"),
            "ambiguous": q("SELECT count(*) FROM links l WHERE (SELECT count(*) FROM records r WHERE r.slug = l.target) > 1"),
            "tags": q("SELECT count(*) FROM tags"),
            "props": q("SELECT count(*) FROM props"),
            "fts_rows": q("SELECT count(*) FROM fts"),
        }))
    }

    pub fn backlinks(&self, id: &str) -> KResult<Vec<String>> {
        let mut st = self.con.prepare_cached("SELECT s.path FROM links l JOIN records s ON s.rowid = l.src JOIN records d ON d.rowid = l.dst WHERE d.id = ? ORDER BY s.path")?;
        let rows = st.query_map([id], |r| r.get(0))?;
        Ok(rows.collect::<Result<_, _>>()?)
    }
    pub fn unresolved(&self, limit: usize) -> KResult<Vec<(String, String)>> {
        let mut st = self.con.prepare_cached("SELECT s.path, l.target FROM links l JOIN records s ON s.rowid = l.src WHERE l.dst IS NULL LIMIT ?")?;
        let rows = st.query_map([limit as i64], |r| Ok((r.get(0)?, r.get(1)?)))?;
        Ok(rows.collect::<Result<_, _>>()?)
    }

    /// Ranked full-text search: `q` is an FTS5 query (terms, prefixes `foo*`, phrases, column filters
    /// like `tags:rust`). Optional exact-tag filter joins the tags table.
    pub fn search(&self, q: &str, tag: Option<&str>, limit: usize) -> KResult<Vec<Hit>> {
        let map = |r: &rusqlite::Row| -> rusqlite::Result<Hit> { Ok(Hit { rowid: r.get(3)?, path: r.get(0)?, title: r.get(1)?, rank: r.get(2)? }) };
        let rows: Vec<Hit> = match tag {
            None => {
                let mut st = self.con.prepare_cached(
                    "SELECT r.path, r.title, f.rank, f.rowid FROM (SELECT rowid, rank FROM fts WHERE fts MATCH ?1 ORDER BY rank LIMIT ?2) f JOIN records r ON r.rowid = f.rowid ORDER BY f.rank",
                )?;
                let it = st.query_map(params![q, limit as i64], map)?;
                it.collect::<Result<_, _>>()?
            }
            Some(t) => {
                let mut st = self.con.prepare_cached(
                    "SELECT r.path, r.title, f.rank, f.rowid FROM (SELECT fts.rowid AS rowid, fts.rank AS rank FROM fts JOIN tags g ON g.rec = fts.rowid WHERE fts MATCH ?1 AND g.tag = ?3 ORDER BY fts.rank LIMIT ?2) f JOIN records r ON r.rowid = f.rowid ORDER BY f.rank",
                )?;
                let it = st.query_map(params![q, limit as i64, t], map)?;
                it.collect::<Result<_, _>>()?
            }
        };
        Ok(rows)
    }

    /// Top hits with highlighted snippets (two steps: rank first, then snippet only for the page).
    pub fn search_snippets(&self, q: &str, limit: usize) -> KResult<Vec<(String, String)>> {
        let hits = self.search(q, None, limit)?;
        let mut out = Vec::with_capacity(hits.len());
        let mut st = self.con.prepare_cached(
            "SELECT snippet(fts, 1, '[', ']', '…', 12) FROM fts WHERE fts MATCH ?1 AND fts.rowid = ?2",
        )?;
        for h in hits {
            let s: String = st.query_row(params![q, h.rowid], |r| r.get(0)).unwrap_or_default();
            out.push((h.path, s));
        }
        Ok(out)
    }
}
