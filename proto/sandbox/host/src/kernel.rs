//! Fake kernel: in-memory record store with a writer lease (commit lock), audit log,
//! idempotency table, durable module state, providers.
use crate::manifest::*;
use std::collections::{BTreeMap, HashMap, HashSet};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Mutex, RwLock};
use std::time::{Duration, Instant};

#[derive(Clone, Debug)]
pub struct Rec {
    pub id: String,
    pub rtype: String,
    pub rev: u64,
    pub sensitivity: String,
    pub body: String,
}

#[derive(Clone, Debug)]
pub struct Audit {
    pub module: String,
    pub op: String,
    pub detail: String,
    pub outcome: String,
}

#[derive(Clone, Debug)]
pub struct Sent {
    pub module: String,
    pub provider: String,
    pub bytes: usize,
}

pub struct Kernel {
    records: RwLock<HashMap<String, BTreeMap<String, Rec>>>,
    /// The writer lease. Held only inside `commit`.
    commit_lock: Mutex<()>,
    pub audit: Mutex<Vec<Audit>>,
    applied: Mutex<HashSet<String>>,
    pub proposals: Mutex<Vec<(String, String, String)>>,
    pub sent: Mutex<Vec<Sent>>,
    state: Mutex<HashMap<String, HashMap<String, Vec<u8>>>>,
    /// provider name -> is_remote
    pub providers: HashMap<String, bool>,
    pub commits: AtomicU64,
    pub dup_hits: AtomicU64,
    pub rev: AtomicU64,
    /// Simulated fsync/rename cost held under the lease.
    pub commit_cost: Duration,
}

pub struct CommitStats {
    pub n: usize,
    pub max: Duration,
    pub p50: Duration,
    pub total: Duration,
}

impl Kernel {
    pub fn new() -> Self {
        let mut providers = HashMap::new();
        providers.insert("embed-local".to_string(), false);
        providers.insert("llm-remote".to_string(), true);
        Kernel {
            records: Default::default(),
            commit_lock: Mutex::new(()),
            audit: Default::default(),
            applied: Default::default(),
            proposals: Default::default(),
            sent: Default::default(),
            state: Default::default(),
            providers,
            commits: AtomicU64::new(0),
            dup_hits: AtomicU64::new(0),
            rev: AtomicU64::new(1),
            commit_cost: Duration::from_micros(200),
        }
    }

    pub fn seed(&self, n_notes: usize) {
        let mut g = self.records.write().unwrap();
        let notes = g.entry("note".into()).or_default();
        for i in 0..n_notes {
            let body = format!(
                "note {i} about {} with some words to count {}",
                if i % 7 == 0 { "rust" } else { "gardening" },
                "lorem ipsum dolor sit amet ".repeat(i % 5)
            );
            notes.insert(format!("n{i}"), Rec { id: format!("n{i}"), rtype: "note".into(), rev: 1, sensitivity: "normal".into(), body });
        }
        g.entry("finance".into()).or_default().insert(
            "x1".into(),
            Rec { id: "x1".into(), rtype: "finance".into(), rev: 1, sensitivity: "normal".into(), body: "tax return".into() },
        );
        let j = g.entry("journal".into()).or_default();
        j.insert("p1".into(), Rec { id: "p1".into(), rtype: "journal".into(), rev: 1, sensitivity: "private".into(), body: "diary entry, secret".into() });
        j.insert("o1".into(), Rec { id: "o1".into(), rtype: "journal".into(), rev: 1, sensitivity: "normal".into(), body: "public log".into() });
    }

    pub fn audit(&self, module: &str, op: &str, detail: String, outcome: &str) {
        self.audit.lock().unwrap().push(Audit { module: module.into(), op: op.into(), detail, outcome: outcome.into() });
    }

    pub fn get(&self, rtype: &str, id: &str) -> Option<Rec> {
        self.records.read().unwrap().get(rtype)?.get(id).cloned()
    }

    pub fn query(&self, rtype: &str, filter: &str, limit: usize) -> Vec<String> {
        let g = self.records.read().unwrap();
        let Some(t) = g.get(rtype) else { return vec![] };
        t.values().filter(|r| filter.is_empty() || r.body.contains(filter)).take(limit).map(|r| r.id.clone()).collect()
    }

    pub fn count(&self, rtype: &str) -> usize {
        self.records.read().unwrap().get(rtype).map_or(0, |t| t.len())
    }

    /// The kernel's own commit path (also used directly by "unrelated" commit threads).
    /// Takes the writer lease, validates in memory, applies. Idempotent per `key`.
    pub fn commit(&self, key: &str, changes: Vec<(String, String, Option<u64>, String, String)>) -> Result<(u32, u32, u64), String> {
        let _lease = self.commit_lock.lock().unwrap();
        if !self.commit_cost.is_zero() {
            let t = Instant::now();
            while t.elapsed() < self.commit_cost { std::hint::spin_loop(); }
        }
        let mut applied = self.applied.lock().unwrap();
        let mut g = self.records.write().unwrap();
        let (mut ok, mut dup) = (0, 0);
        for (i, (rtype, id, base, body, sens)) in changes.into_iter().enumerate() {
            let k = format!("{key}#{i}");
            if !applied.insert(k) { dup += 1; self.dup_hits.fetch_add(1, Ordering::Relaxed); continue; }
            let t = g.entry(rtype.clone()).or_default();
            let cur = t.get(&id).map(|r| r.rev);
            if cur != base {
                return Err(format!("conflict on {rtype}/{id}: base {base:?}, current {cur:?}"));
            }
            let rev = self.rev.fetch_add(1, Ordering::SeqCst) + 1;
            t.insert(id.clone(), Rec { id, rtype, rev, sensitivity: sens, body });
            ok += 1;
        }
        self.commits.fetch_add(1, Ordering::Relaxed);
        Ok((ok, dup, self.rev.load(Ordering::SeqCst)))
    }

    pub fn state_get(&self, module: &str, key: &str) -> Option<Vec<u8>> {
        self.state.lock().unwrap().get(module)?.get(key).cloned()
    }
    pub fn state_put(&self, module: &str, key: &str, v: Vec<u8>, quota: usize) -> Result<(), String> {
        let mut g = self.state.lock().unwrap();
        let m = g.entry(module.into()).or_default();
        let used: usize = m.iter().filter(|(k, _)| k.as_str() != key).map(|(_, v)| v.len()).sum();
        if used + v.len() > quota { return Err(format!("state quota {quota} exceeded")); }
        m.insert(key.into(), v);
        Ok(())
    }
    pub fn clear_state(&self, module: &str) { self.state.lock().unwrap().remove(module); }

    pub fn audit_for(&self, module: &str) -> Vec<Audit> {
        self.audit.lock().unwrap().iter().filter(|a| a.module == module).cloned().collect()
    }
    pub fn applied_count(&self) -> usize { self.applied.lock().unwrap().len() }

    /// Policy check for `send`. Returns Err(reason) on denial.
    pub fn check_send(&self, m: &Manifest, provider: &str, ids: &[(String, String)], tainted: bool) -> Result<(), String> {
        let Some(grant) = m.send.iter().find(|g| g.provider == provider) else {
            return Err(format!("provider '{provider}' not in send list"));
        };
        let Some(&remote) = self.providers.get(provider) else { return Err(format!("unknown provider '{provider}'")) };
        if remote && !grant.remote_ok { return Err(format!("'{provider}' is remote and remote_ok=false")); }
        if remote && tainted { return Err("call is tainted by a private read; remote send refused".into()); }
        for (t, i) in ids {
            if !m.reads.contains(t) { return Err(format!("record {t}/{i}: type not readable by module")); }
            if !grant.types.is_empty() && !grant.types.contains(t) { return Err(format!("type '{t}' not in send types for '{provider}'")); }
            let Some(r) = self.get(t, i) else { return Err(format!("record {t}/{i} not found")) };
            if remote && r.sensitivity == "private" { return Err(format!("record {t}/{i} is private; never goes to a remote provider")); }
        }
        Ok(())
    }
}

/// Run unrelated commits on the current thread until `stop` is set; return latency stats.
pub fn commit_loop(k: &Kernel, stop: &std::sync::atomic::AtomicBool, tag: &str) -> CommitStats {
    let mut lat = Vec::new();
    let mut i = 0u64;
    let t0 = Instant::now();
    while !stop.load(Ordering::Relaxed) {
        let t = Instant::now();
        k.commit(&format!("{tag}:{i}"), vec![("unrelated".into(), format!("u-{tag}-{i}"), None, "v".into(), "normal".into())]).unwrap();
        lat.push(t.elapsed());
        i += 1;
        std::thread::sleep(Duration::from_millis(1));
    }
    lat.sort();
    CommitStats { n: lat.len(), max: lat.last().copied().unwrap_or_default(), p50: lat.get(lat.len() / 2).copied().unwrap_or_default(), total: t0.elapsed() }
}
