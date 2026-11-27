//! The two record stores behind one interface: Markdown files and rows in vault.sqlite.
use crate::durable::{sync_dir, sync_file, Durability, FileSync};
use crate::model::*;
use pkf_codec as codec;
use rayon::prelude::*;
use rusqlite::{params, Connection, OptionalExtension};
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::time::UNIX_EPOCH;

pub const DB: &str = "vault.sqlite";

/// Identical to kernel.py's SCHEMA: generated columns, a unique slug index, and the `dirty` trigger.
pub const SCHEMA: &str = "
CREATE TABLE IF NOT EXISTS pkf_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS records(
  id TEXT PRIMARY KEY,
  slug TEXT NOT NULL,
  path TEXT NOT NULL,
  header TEXT NOT NULL CHECK (json_valid(header)),
  body TEXT NOT NULL,
  rev TEXT NOT NULL,
  dirty INTEGER NOT NULL DEFAULT 1,
  type TEXT GENERATED ALWAYS AS (json_extract(header, '$.type')) VIRTUAL,
  title TEXT GENERATED ALWAYS AS (json_extract(header, '$.title')) VIRTUAL,
  kind TEXT GENERATED ALWAYS AS (json_extract(header, '$.kind')) VIRTUAL,
  status TEXT GENERATED ALWAYS AS (json_extract(header, '$.status')) VIRTUAL);
CREATE UNIQUE INDEX IF NOT EXISTS records_slug ON records(slug COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS records_type ON records(type, kind);
CREATE TRIGGER IF NOT EXISTS records_external AFTER UPDATE OF header, body ON records
  WHEN NEW.rev = OLD.rev BEGIN UPDATE records SET dirty = 1 WHERE id = NEW.id; END;
";

pub fn apply_pragmas(con: &Connection, d: &Durability) -> rusqlite::Result<()> {
    con.busy_timeout(std::time::Duration::from_secs(30))?;
    con.pragma_update(None, "journal_mode", "WAL")?;
    con.pragma_update(None, "synchronous", d.sqlite_synchronous)?;
    con.pragma_update(None, "fullfsync", d.sqlite_fullfsync)?;
    con.pragma_update(None, "checkpoint_fullfsync", d.sqlite_fullfsync)?;
    Ok(())
}

// ---------------------------------------------------------------- files

pub struct ScanError(pub String, pub String, pub String);

/// One parsed file, with the facts the index needs.
pub struct FileRec {
    pub rec: Rec,
    pub mtime_ns: i64,
    pub size: i64,
}

#[derive(Clone)]
pub struct FileStore {
    pub root: PathBuf,
}

pub fn mtime_ns(md: &fs::Metadata) -> i64 {
    md.modified().ok().and_then(|t| t.duration_since(UNIX_EPOCH).ok()).map(|d| d.as_nanos() as i64).unwrap_or(0)
}

fn visible(name: &std::ffi::OsStr) -> bool {
    !name.to_string_lossy().starts_with('.')
}

impl FileStore {
    pub fn new(root: &Path) -> Self {
        FileStore { root: root.to_path_buf() }
    }

    /// Every *.md path (relative, '/'-separated) with mtime and size, skipping dot files and dot folders.
    pub fn list(&self) -> Vec<(String, i64, i64)> {
        let mut out = Vec::new();
        let mut stack = vec![self.root.clone()];
        while let Some(dir) = stack.pop() {
            let Ok(rd) = fs::read_dir(&dir) else { continue };
            for e in rd.flatten() {
                let name = e.file_name();
                if !visible(&name) {
                    continue;
                }
                let Ok(ft) = e.file_type() else { continue };
                if ft.is_dir() {
                    stack.push(e.path());
                } else if ft.is_file() && name.to_string_lossy().ends_with(".md") {
                    if let Ok(md) = e.metadata() {
                        let rel = e.path().strip_prefix(&self.root).unwrap().to_string_lossy().replace('\\', "/");
                        out.push((rel, mtime_ns(&md), md.len() as i64));
                    }
                }
            }
        }
        out.sort_by(|a, b| a.0.cmp(&b.0));
        out
    }

    pub fn read(&self, rel: &str) -> KResult<FileRec> {
        let p = self.root.join(rel);
        let data = fs::read(&p)?;
        let md = fs::metadata(&p)?;
        let (h, b) = codec::parse(&data)?;
        let slug = slug_of(rel);
        let rev = codec::revision(&slug, &h, &b)?;
        Ok(FileRec {
            rec: Rec { store: Store::Files, path: rel.to_string(), slug, header: h, body: b, rev },
            mtime_ns: mtime_ns(&md),
            size: md.len() as i64,
        })
    }

    /// Parallel read + parse + hash of every file. Unparseable files become errors, as in kernel.py.
    pub fn scan(&self) -> (Vec<FileRec>, Vec<ScanError>) {
        let list = self.list();
        let res: Vec<Result<FileRec, ScanError>> = list
            .par_iter()
            .map(|(rel, _, _)| self.read(rel).map_err(|e| ScanError("unreadable".into(), rel.clone(), e.to_string())))
            .collect();
        let (mut ok, mut errs) = (Vec::with_capacity(res.len()), Vec::new());
        for r in res {
            match r {
                Ok(x) => ok.push(x),
                Err(e) => errs.push(e),
            }
        }
        (ok, errs)
    }

    pub fn current_rev(&self, rel: &str) -> KResult<Option<String>> {
        let p = self.root.join(rel);
        let data = match fs::read(&p) {
            Ok(d) => d,
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(e) => return Err(e.into()),
        };
        let (h, b) = codec::parse(&data)?;
        Ok(Some(codec::revision(&slug_of(rel), &h, &b)?))
    }

    /// Compare-and-swap one file: temp file, fsync, re-check the base, atomic rename, fsync the folder.
    pub fn cas(&self, ch: &Change, d: &Durability, hook: Option<&dyn Fn(&str, Option<&Change>)>) -> KResult<bool> {
        let p = self.root.join(&ch.path);
        if ch.op == Op::Delete {
            if self.current_rev(&ch.path)? != ch.base {
                return Ok(false);
            }
            fs::remove_file(&p)?;
            return Ok(true);
        }
        let parent = p.parent().unwrap();
        fs::create_dir_all(parent)?;
        let name = p.file_name().unwrap().to_string_lossy().to_string();
        let tmp = parent.join(format!(".{name}.pk-tmp"));
        let data = codec::canonical(ch.header.as_ref().unwrap(), ch.body.as_deref().unwrap_or(""))?;
        {
            let mut f = fs::File::create(&tmp)?;
            f.write_all(data.as_bytes())?;
            sync_file(&f, d.file)?;
        }
        if let Some(h) = hook {
            h("before-rename", Some(ch));
        }
        if self.current_rev(&ch.path)? != ch.base {
            let _ = fs::remove_file(&tmp);
            return Ok(false);
        }
        fs::rename(&tmp, &p)?;
        sync_dir(parent, d.dir)?;
        Ok(true)
    }
}

// ---------------------------------------------------------------- table

pub struct TableRow {
    pub id: String,
    pub rec: Rec,
    pub dirty: bool,
}

pub struct TableStore {
    pub con: Connection,
}

impl TableStore {
    pub fn open(root: &Path, d: &Durability) -> KResult<Self> {
        let con = Connection::open(root.join(DB))?;
        apply_pragmas(&con, d)?;
        con.execute_batch(SCHEMA)?;
        con.execute("INSERT OR IGNORE INTO pkf_meta VALUES ('format','0.3'),('encoding','table/1')", [])?;
        Ok(TableStore { con })
    }

    /// Read every row, recompute each revision in parallel (external edits are noticed), kernel.py's scan().
    pub fn scan(&self) -> KResult<(Vec<TableRow>, Vec<ScanError>)> {
        let mut st = self.con.prepare("SELECT id, slug, path, header, body, rev, dirty FROM records")?;
        let raw: Vec<(String, String, String, String, String, String, i64)> = st
            .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?, r.get(4)?, r.get(5)?, r.get(6)?)))?
            .collect::<Result<_, _>>()?;
        let res: Vec<Result<(TableRow, bool), KError>> = raw
            .into_par_iter()
            .map(|(id, slug, path, h, b, rev, dirty)| {
                let header = codec::from_json(&h)?;
                let real = codec::revision(&slug, &header, &b)?;
                let ext = dirty != 0 || real != rev;
                Ok((TableRow { id, rec: Rec { store: Store::Table, path, slug, header, body: b, rev: real }, dirty: ext }, ext))
            })
            .collect();
        let mut rows = Vec::with_capacity(res.len());
        let mut errs = Vec::new();
        for r in res {
            let (row, ext) = r?;
            if ext {
                errs.push(ScanError("external-edit".into(), row.rec.path.clone(), "changed outside the engine; re-indexed".into()));
            }
            rows.push(row);
        }
        Ok((rows, errs))
    }

    pub fn read(&self, id: &str) -> KResult<Option<TableRow>> {
        let row = self
            .con
            .query_row("SELECT slug, path, header, body, rev, dirty FROM records WHERE id = ?", [id], |r| {
                Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?, r.get::<_, String>(2)?, r.get::<_, String>(3)?, r.get::<_, String>(4)?, r.get::<_, i64>(5)?))
            })
            .optional()?;
        match row {
            None => Ok(None),
            Some((slug, path, h, b, rev, dirty)) => {
                let header = codec::from_json(&h)?;
                let real = codec::revision(&slug, &header, &b)?;
                Ok(Some(TableRow { id: id.to_string(), dirty: dirty != 0 || real != rev, rec: Rec { store: Store::Table, path, slug, header, body: b, rev: real } }))
            }
        }
    }

    pub fn current_rev(&self, id: &str) -> KResult<Option<String>> {
        let row = self
            .con
            .query_row("SELECT slug, header, body FROM records WHERE id = ?", [id], |r| {
                Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?, r.get::<_, String>(2)?))
            })
            .optional()?;
        match row {
            None => Ok(None),
            Some((slug, h, b)) => Ok(Some(codec::revision(&slug, &codec::from_json(&h)?, &b)?)),
        }
    }

    pub fn cas(&self, ch: &Change) -> KResult<bool> {
        if self.current_rev(&ch.id)? != ch.base {
            return Ok(false);
        }
        if ch.op == Op::Delete {
            self.con.prepare_cached("DELETE FROM records WHERE id = ?")?.execute([&ch.id])?;
            return Ok(true);
        }
        let header = ch.header.as_ref().unwrap();
        let body_in = ch.body.as_deref().unwrap_or("");
        let rev = codec::revision(&ch.slug, header, body_in)?;
        if Some(&rev) == ch.base.as_ref() {
            return Ok(true); // nothing to change
        }
        let hj = codec::to_json(header);
        let body = codec::canon_body(body_in);
        if ch.base.is_none() {
            self.con
                .prepare_cached("INSERT INTO records(id, slug, path, header, body, rev, dirty) VALUES (?,?,?,?,?,?,0)")?
                .execute(params![ch.id, ch.slug, ch.path, hj, body, rev])?;
        } else {
            self.con
                .prepare_cached("UPDATE records SET slug=?, path=?, header=?, body=?, rev=?, dirty=0 WHERE id=?")?
                .execute(params![ch.slug, ch.path, hj, body, rev, ch.id])?;
        }
        Ok(true)
    }
}

pub fn file_sync_label(f: FileSync) -> &'static str {
    match f {
        FileSync::None => "none",
        FileSync::Fsync => "fsync",
        FileSync::Full => "F_FULLFSYNC",
    }
}
