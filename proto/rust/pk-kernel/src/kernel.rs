//! The commit protocol, port of kernel.py's `Kernel`:
//!   1 lock  2 recover  3 validate + check base revisions  4 log the intent  5 table CAS in one
//!   SQLite transaction  6 file CAS one by one  7 mark done (+ update the index).
//! A change that loses its compare-and-swap after step 4 becomes a conflict copy, never an overwrite.
use crate::durable::{crash_point, Durability, FileLock};
use crate::index::{Index, Indexed};
use crate::model::*;
use crate::store::*;
use pkf_codec::{self as codec, Header, Value};
use rayon::prelude::*;
use rusqlite::Connection;
use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::rc::Rc;

pub const ALWAYS_FILES: [&str; 3] = ["type", "vault", "map"];

pub type Hook = Rc<dyn Fn(&str, Option<&Change>)>;

pub struct Kernel {
    pub root: PathBuf,
    pub files: FileStore,
    pub table: TableStore,
    pub log: Connection,
    pub index: Index,
    pub dur: Durability,
    pub hook: Option<Hook>,
    pub report: Vec<(String, String, String)>,
    /// The last txlog sequence number this process has synced its index to; None = never synced.
    seen_tx: Option<i64>,
}

/// The full two-store view: every record by id, plus the errors that must be reported, not hidden.
pub struct View {
    pub recs: HashMap<String, Rec>,
    pub errors: Vec<(String, String, String)>,
}

impl Kernel {
    pub fn open(root: &Path, dur: Durability) -> KResult<Kernel> {
        let root = std::fs::canonicalize(root)?;
        std::fs::create_dir_all(root.join(".pk"))?;
        // creating or upgrading the stores is a write: do it under the lease
        let _lock = FileLock::acquire(&root.join(".pk/writer.lock"))?;
        let files = FileStore::new(&root);
        let table = TableStore::open(&root, &dur)?;
        let log = Connection::open(root.join(".pk/txlog.sqlite"))?;
        crate::store::apply_pragmas(&log, &dur)?;
        log.execute("CREATE TABLE IF NOT EXISTS intents(tx INTEGER PRIMARY KEY, state TEXT, body TEXT)", [])?;
        let index = Index::open(&root.join(".pk/index.sqlite"))?;
        Ok(Kernel { root, files, table, log, index, dur, hook: None, report: Vec::new(), seen_tx: None })
    }

    pub fn set_hook(&mut self, h: impl Fn(&str, Option<&Change>) + 'static) {
        self.hook = Some(Rc::new(h));
    }
    fn fire(&self, point: &str, ch: Option<&Change>) {
        if let Some(h) = &self.hook {
            h(point, ch);
        }
    }

    // ------------------------------------------------------------ reading
    pub fn storage(&self, type_name: &str) -> KResult<Store> {
        if ALWAYS_FILES.contains(&type_name) {
            return Ok(Store::Files);
        }
        let p = self.root.join("types").join(format!("{type_name}.md"));
        if !p.exists() {
            return Ok(Store::Files);
        }
        let (h, _) = codec::parse(&std::fs::read(p)?)?;
        Ok(match h.get_str("storage") {
            Some(s) if !s.is_empty() => Store::parse(s),
            _ => Store::Files,
        })
    }

    pub fn pending(&self) -> KResult<bool> {
        Ok(self.log.query_row("SELECT 1 FROM intents WHERE state = 'pending'", [], |_| Ok(())).is_ok())
    }

    /// One view of every record from both stores (kernel.py `index()`): a full scan, refused while an
    /// interrupted commit is pending. Duplicates are errors, never silently merged.
    pub fn scan_all(&self) -> KResult<View> {
        if self.pending()? {
            return Err(KError::Refused("a commit is in progress or was interrupted; run recovery".into()));
        }
        let (files, fe) = self.files.scan();
        let (rows, te) = self.table.scan()?;
        let mut errors: Vec<(String, String, String)> = fe.into_iter().chain(te).map(|e| (e.0, e.1, e.2)).collect();
        let mut recs: HashMap<String, Rec> = HashMap::new();
        let mut slugs: HashMap<String, String> = HashMap::new();
        let mut with_id = Vec::with_capacity(files.len());
        for f in files {
            match f.rec.header.get_str("id") {
                Some(id) => with_id.push((id.to_string(), f.rec)),
                None => errors.push(("missing-id".into(), f.rec.path.clone(), "no string `id` in the header".into())),
            }
        }
        let all = with_id.into_iter().chain(rows.into_iter().map(|r| (r.id, r.rec)));
        for (rid, c) in all {
            if let Some(prev) = recs.get(&rid) {
                errors.push(("duplicate-id".into(), c.path.clone(), format!("{rid} also at {}", prev.path)));
                continue;
            }
            if let Some(p) = slugs.get(&c.slug) {
                errors.push(("duplicate-slug".into(), c.path.clone(), format!("also {p}")));
            }
            slugs.insert(c.slug.clone(), c.path.clone());
            recs.insert(rid, c);
        }
        let mut cache: HashMap<String, Store> = HashMap::new();
        for c in recs.values() {
            let t = c.header.get_str("type").unwrap_or("").to_string();
            let want = match cache.get(&t) {
                Some(w) => *w,
                None => {
                    let w = self.storage(&t)?;
                    cache.insert(t.clone(), w);
                    w
                }
            };
            if c.store != want {
                errors.push(("wrong-store".into(), c.path.clone(), format!("{t} is stored as {}", want.as_str())));
            }
        }
        Ok(View { recs, errors })
    }

    // ------------------------------------------------------------ the index
    /// Reconcile the index with the stores: stat every file (size + mtime), re-read the changed ones,
    /// drop the vanished, compare table revisions. Cheap when nothing changed.
    pub fn reconcile(&mut self) -> KResult<ReconcileStats> {
        let mut st = ReconcileStats::default();
        let known = self.index.file_state()?;
        let list = self.files.list();
        st.files_seen = list.len();
        let changed: Vec<&String> = list.iter().filter(|(p, m, s)| known.get(p).map_or(true, |k| k.0 != *m || k.1 != *s)).map(|x| &x.0).collect();
        let present: HashSet<&String> = list.iter().map(|x| &x.0).collect();
        let parsed: Vec<_> = changed.par_iter().map(|p| self.files.read(p)).collect();
        for r in parsed {
            if let Ok(f) = r {
                if let Some(ix) = Indexed::from_file(f) {
                    self.index.upsert(&ix)?;
                    st.reindexed += 1;
                }
            }
        }
        for (p, (_, _, id)) in &known {
            if !present.contains(p) {
                self.index.remove_id(id)?;
                st.removed += 1;
            }
        }
        // table rows: re-read the ones whose rev differs or that are flagged dirty
        let tstate = self.index.table_state()?;
        let mut stmt = self.table.con.prepare("SELECT id, rev, dirty FROM records")?;
        let rows: Vec<(String, String, i64)> = stmt.query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))?.collect::<Result<_, _>>()?;
        drop(stmt);
        let mut seen = HashSet::new();
        for (id, rev, dirty) in rows {
            seen.insert(id.clone());
            if dirty != 0 || tstate.get(&id) != Some(&rev) {
                if let Some(row) = self.table.read(&id)? {
                    if row.dirty {
                        self.report.push(("external-edit".into(), row.rec.path.clone(), "changed outside the engine; re-indexed".into()));
                    }
                    self.index.upsert(&Indexed::from_row(row))?;
                    st.reindexed += 1;
                }
            }
        }
        for id in tstate.keys() {
            if !seen.contains(id) {
                self.index.remove_id(id)?;
                st.removed += 1;
            }
        }
        Ok(st)
    }

    /// Full rebuild into a fresh index (the "first index"). Returns timings.
    pub fn rebuild_index(&mut self) -> KResult<RebuildStats> {
        use std::time::Instant;
        let t0 = Instant::now();
        let (files, fe) = self.files.scan();
        let (rows, te) = self.table.scan()?;
        let t_scan = t0.elapsed();
        let nfiles = files.len();
        let nrows = rows.len();
        let mut items: Vec<Indexed> = files.into_par_iter().filter_map(Indexed::from_file).collect();
        items.par_extend(rows.into_par_iter().map(Indexed::from_row));
        let t_extract = t0.elapsed();
        let path = self.root.join(".pk/index.sqlite");
        let mut ix = Index::create_fresh(&path)?;
        let (n, dups) = ix.bulk_load(items)?;
        ix.finish_bulk()?;
        self.index = ix;
        Ok(RebuildStats {
            files: nfiles,
            rows: nrows,
            indexed: n,
            duplicate_ids: dups,
            unreadable: fe.len() + te.len(),
            scan_ms: t_scan.as_secs_f64() * 1e3,
            extract_ms: (t_extract - t_scan).as_secs_f64() * 1e3,
            load_ms: (t0.elapsed() - t_extract).as_secs_f64() * 1e3,
            total_ms: t0.elapsed().as_secs_f64() * 1e3,
        })
    }

    /// Bring the index up to date for exactly these records (after a commit or recovery): the FINAL
    /// state of each id (a delete followed by a put is just a put), applied in one index transaction.
    fn sync_index(&mut self, changes: &[Change], extra: &[(Store, String, String)]) -> KResult<()> {
        // key -> final target; None = the record is gone
        let mut order: Vec<String> = Vec::new();
        let mut fin: HashMap<String, Option<(Store, String, String)>> = HashMap::new();
        let mut note = |key: String, v: Option<(Store, String, String)>| {
            if !fin.contains_key(&key) {
                order.push(key.clone());
            }
            fin.insert(key, v);
        };
        for c in changes {
            let key = c.id.clone();
            match c.op {
                Op::Put => note(key, Some((c.store(), c.path.clone(), c.id.clone()))),
                Op::Delete => note(key, None),
            }
        }
        for (st, path, id) in extra {
            let key = if id.is_empty() { path.clone() } else { id.clone() };
            note(key, Some((*st, path.clone(), id.clone())));
        }
        let old: Vec<(String, Option<(Store, String, String)>)> = order.into_iter().map(|k| { let v = fin.remove(&k).unwrap(); (k, v) }).collect();
        let (files, table) = (&self.files, &self.table);
        self.index.batch(|ix| {
            for (key, target) in old {
                match target {
                    None => {
                        ix.remove_id(&key)?;
                    }
                    Some((Store::Files, path, _)) => match files.read(&path) {
                        Ok(f) => {
                            if let Some(i) = Indexed::from_file(f) {
                                ix.upsert(&i)?;
                            }
                        }
                        Err(KError::Io(_)) => {
                            if let Some(rec) = ix.find_file(&path)? {
                                ix.remove_id(&rec.id)?;
                            }
                        }
                        Err(e) => return Err(e),
                    },
                    Some((Store::Table, _, id)) => match table.read(&id)? {
                        Some(row) => ix.upsert(&Indexed::from_row(row))?,
                        None => {
                            ix.remove_id(&id)?;
                        }
                    },
                }
            }
            Ok(())
        })
    }

    /// Re-index one file after an outside save (what a file-watcher event triggers).
    pub fn index_file(&mut self, rel: &str) -> KResult<()> {
        self.sync_index(&[], &[(Store::Files, rel.to_string(), String::new())])
    }

    // ------------------------------------------------------------ writing
    fn lock(&self) -> KResult<FileLock> {
        Ok(FileLock::acquire(&self.root.join(".pk/writer.lock"))?)
    }

    pub fn commit(&mut self, mut changes: Vec<Change>) -> KResult<()> {
        let prof = std::env::var("PK_PROFILE").is_ok();
        let t0 = std::time::Instant::now();
        let _lock = self.lock()?;
        self.recover_locked()?;
        // other processes advance the txlog; when it moved (or we never synced) refresh the index first
        let head: i64 = self.log.query_row("SELECT coalesce(max(tx), 0) FROM intents", [], |r| r.get(0))?;
        if self.seen_tx != Some(head) {
            self.reconcile()?;
            self.seen_tx = Some(head);
        }
        let leaving: HashSet<String> = changes.iter().filter(|c| c.op == Op::Delete).map(|c| c.id.clone()).collect();
        let mut storage_cache: HashMap<String, Store> = HashMap::new();
        for ch in changes.iter_mut() {
            let cur = self.index.find_by_id(&ch.id)?;
            if ch.store.is_none() {
                ch.store = Some(if ch.op == Op::Put {
                    let t = ch.header.as_ref().and_then(|h| h.get_str("type")).unwrap_or("").to_string();
                    match storage_cache.get(&t) {
                        Some(s) => *s,
                        None => {
                            let s = self.storage(&t)?;
                            storage_cache.insert(t, s);
                            s
                        }
                    }
                } else {
                    cur.as_ref().map(|c| c.store).unwrap_or(Store::Files)
                });
            }
            if ch.base.is_none() && ch.op == Op::Put {
                if cur.is_some() && !leaving.contains(&ch.id) {
                    return Err(KError::Refused(format!("{} already exists", ch.id)));
                }
                if let Some(owner) = self.index.slug_owner(&ch.slug)? {
                    if owner != ch.id {
                        return Err(KError::Refused(format!("slug {} is taken", ch.slug)));
                    }
                }
                if ch.store() == Store::Files && self.root.join(&ch.path).exists() {
                    let same = cur.as_ref().map_or(false, |c| c.path == ch.path) && leaving.contains(&ch.id);
                    if !same {
                        return Err(KError::Refused(format!("{} exists", ch.path)));
                    }
                }
            } else {
                // the base is checked against the stores themselves, not the index cache
                let ok = match &cur {
                    None => false,
                    Some(c) if c.store != ch.store() => false,
                    Some(c) => {
                        let actual = match c.store {
                            Store::Files => self.files.current_rev(&c.path)?,
                            Store::Table => self.table.current_rev(&c.id)?,
                        };
                        actual.is_some() && actual == ch.base
                    }
                };
                if !ok {
                    return Err(KError::Refused(format!("{} changed since it was read", ch.slug)));
                }
            }
        }
        let t_val = t0.elapsed();
        let body = serde_json::to_string(&changes.iter().map(|c| c.to_intent()).collect::<Vec<_>>())?;
        self.log.execute("INSERT INTO intents(state, body) VALUES ('pending', ?)", [&body])?;
        let tx = self.log.last_insert_rowid();
        let t_int = t0.elapsed();
        crash_point("after-intent");
        let extra = self.apply(tx, &changes)?;
        let t_app = t0.elapsed();
        self.sync_index(&changes, &extra)?;
        if prof && changes.len() > 100 {
            eprintln!("commit profile ({} changes): validate {:.0}ms, intent {:.0}ms, apply {:.0}ms, index {:.0}ms", changes.len(), t_val.as_secs_f64() * 1e3, (t_int - t_val).as_secs_f64() * 1e3, (t_app - t_int).as_secs_f64() * 1e3, (t0.elapsed() - t_app).as_secs_f64() * 1e3);
        }
        self.seen_tx = Some(tx);
        Ok(())
    }

    fn apply(&mut self, tx: i64, changes: &[Change]) -> KResult<Vec<(Store, String, String)>> {
        let mut extra = Vec::new();
        self.fire("before-table", None);
        if changes.iter().any(|c| c.store() == Store::Table) {
            self.table.con.execute_batch("BEGIN IMMEDIATE")?;
            for ch in changes.iter().filter(|c| c.store() == Store::Table) {
                self.cas_or_copy(ch, false, &mut extra)?;
            }
            self.table.con.execute_batch("COMMIT")?;
        }
        crash_point("after-table");
        for (i, ch) in changes.iter().filter(|c| c.store() == Store::Files).enumerate() {
            self.cas_or_copy(ch, false, &mut extra)?;
            crash_point(&format!("after-file-{}", i + 1));
        }
        self.mark_done(tx)?;
        Ok(extra)
    }

    fn mark_done(&self, tx: i64) -> KResult<()> {
        if self.dur.done_unsynced && self.dur.sqlite_synchronous != "OFF" {
            self.log.pragma_update(None, "synchronous", "OFF")?;
            let r = self.log.execute("UPDATE intents SET state = 'done' WHERE tx = ?", [tx]);
            self.log.pragma_update(None, "synchronous", self.dur.sqlite_synchronous)?;
            r?;
        } else {
            self.log.execute("UPDATE intents SET state = 'done' WHERE tx = ?", [tx])?;
        }
        Ok(())
    }

    fn target_rev(ch: &Change) -> KResult<Option<String>> {
        if ch.op == Op::Delete {
            return Ok(None);
        }
        Ok(Some(codec::revision(&ch.slug, ch.header.as_ref().unwrap(), ch.body.as_deref().unwrap_or(""))?))
    }

    fn current(&self, ch: &Change) -> KResult<Option<String>> {
        match ch.store() {
            Store::Table => self.table.current_rev(&ch.id),
            Store::Files => self.files.current_rev(&ch.path),
        }
    }

    fn cas_or_copy(&mut self, ch: &Change, recovering: bool, extra: &mut Vec<(Store, String, String)>) -> KResult<()> {
        if recovering && self.current(ch)? == Self::target_rev(ch)? {
            return Ok(()); // already applied before the crash
        }
        let hook = self.hook.clone();
        let hook_ref = hook.as_deref().map(|h| h as &dyn Fn(&str, Option<&Change>));
        let ok = match ch.store() {
            Store::Table => self.table.cas(ch)?,
            Store::Files => self.files.cas(ch, &self.dur, hook_ref)?,
        };
        if ok {
            return Ok(());
        }
        if ch.op == Op::Delete {
            self.report.push(("delete-skipped".into(), ch.path.clone(), "changed since it was read; kept".into()));
            return Ok(());
        }
        let copy = conflict_copy(ch)?;
        let exists = match ch.store() {
            Store::Table => self.table.current_rev(&copy.id)?,
            Store::Files => self.files.current_rev(&copy.path)?,
        };
        if exists.is_some() {
            return Ok(()); // the same conflict copy already exists
        }
        match ch.store() {
            Store::Table => self.table.cas(&copy)?,
            Store::Files => self.files.cas(&copy, &self.dur, None)?,
        };
        extra.push((ch.store(), copy.path.clone(), copy.id.clone()));
        self.report.push(("conflict".into(), ch.path.clone(), format!("kept the other version; ours is {}", copy.path)));
        Ok(())
    }

    pub fn recover(&mut self) -> KResult<usize> {
        let _lock = self.lock()?;
        self.recover_locked()
    }

    fn recover_locked(&mut self) -> KResult<usize> {
        let pending: Vec<(i64, String)> = {
            let mut st = self.log.prepare("SELECT tx, body FROM intents WHERE state = 'pending' ORDER BY tx")?;
            let rows = st.query_map([], |r| Ok((r.get(0)?, r.get(1)?)))?;
            rows.collect::<Result<_, _>>()?
        };
        let mut done = 0;
        for (tx, body) in pending {
            let changes: Vec<Change> = serde_json::from_str::<Vec<IntentChange>>(&body)?.into_iter().map(Change::from_intent).collect::<KResult<_>>()?;
            let mut extra = Vec::new();
            self.table.con.execute_batch("BEGIN IMMEDIATE")?;
            for ch in changes.iter().filter(|c| c.store() == Store::Table) {
                self.cas_or_copy(ch, true, &mut extra)?;
            }
            self.table.con.execute_batch("COMMIT")?;
            for ch in changes.iter().filter(|c| c.store() == Store::Files) {
                self.cas_or_copy(ch, true, &mut extra)?;
            }
            self.mark_done(tx)?;
            self.sync_index(&changes, &extra)?;
            done += 1;
        }
        Ok(done)
    }

    // ------------------------------------------------------------ operations built on commit
    pub fn put(rec: &Rec, id: &str, header: Header, body: &str) -> Change {
        Change { op: Op::Put, id: id.to_string(), slug: rec.slug.clone(), path: rec.path.clone(), header: Some(header), body: Some(body.to_string()), base: Some(rec.rev.clone()), store: None }
    }

    /// Move every record of a type to the other store as ONE changeset together with the contract switch.
    pub fn relocate(&mut self, type_name: &str, to: Store) -> KResult<usize> {
        if ALWAYS_FILES.contains(&type_name) {
            return Err(KError::Refused(format!("{type_name} records are always files")));
        }
        let view = self.scan_all()?;
        if !view.errors.is_empty() {
            return Err(KError::Refused(format!("fix these first: {:?}", &view.errors[..view.errors.len().min(3)])));
        }
        let from = self.storage(type_name)?;
        if from == to {
            return Err(KError::Refused(format!("{type_name} is already {}", to.as_str())));
        }
        let tpath = format!("types/{type_name}.md");
        let (tid, trec) = view.recs.iter().find(|(_, c)| c.path == tpath).ok_or_else(|| KError::Refused("no type record".into()))?;
        let mut th = trec.header.clone();
        th.remove("storage");
        if to == Store::Table {
            th.set("storage", Value::Str("table".into()));
        }
        let mut put = Self::put(trec, tid, th, &trec.body);
        put.store = Some(Store::Files);
        let mut changes = vec![put];
        // deterministic order (the Python version iterates a dict in scan order: files sorted by path)
        let mut ids: Vec<(&String, &Rec)> = view.recs.iter().filter(|(_, c)| c.header.get_str("type") == Some(type_name)).collect();
        ids.sort_by(|a, b| a.1.path.cmp(&b.1.path));
        let n = ids.len();
        for (rid, c) in ids {
            changes.push(Change { op: Op::Delete, id: rid.clone(), slug: c.slug.clone(), path: c.path.clone(), header: None, body: None, base: Some(c.rev.clone()), store: Some(from) });
            changes.push(Change { op: Op::Put, id: rid.clone(), slug: c.slug.clone(), path: c.path.clone(), header: Some(c.header.clone()), body: Some(c.body.clone()), base: None, store: Some(to) });
        }
        self.commit(changes)?;
        Ok(n)
    }
}

#[derive(Debug, Default, Clone)]
pub struct ReconcileStats {
    pub files_seen: usize,
    pub reindexed: usize,
    pub removed: usize,
}

#[derive(Debug, Clone, serde::Serialize)]
pub struct RebuildStats {
    pub files: usize,
    pub rows: usize,
    pub indexed: usize,
    pub duplicate_ids: usize,
    pub unreadable: usize,
    pub scan_ms: f64,
    pub extract_ms: f64,
    pub load_ms: f64,
    pub total_ms: f64,
}

/// Deterministic name and id for a change that lost a compare-and-swap.
pub fn conflict_copy(ch: &Change) -> KResult<Change> {
    let header = ch.header.as_ref().unwrap();
    let body = ch.body.as_deref().unwrap_or("");
    let h = codec::content_hash(header, body)?;
    let slug_part: String = ch.slug.chars().take(60).collect();
    let slug = format!("{slug_part}--conflict-{}", &h[..8]);
    let id = format!("pk_{}", &codec::sha256_hex(format!("{}\n{}", ch.id, h).as_bytes())[..20]);
    let mut nh = header.clone();
    nh.set("id", Value::Str(id.clone()));
    nh.set("conflict_of", Value::Str(format!("[[{}]]", ch.slug)));
    let path = match ch.path.rfind('/') {
        Some(i) => format!("{}/{}.md", &ch.path[..i], slug),
        None => format!("{slug}.md"),
    };
    Ok(Change { op: Op::Put, id, slug, path, header: Some(nh), body: ch.body.clone(), base: None, store: ch.store })
}
