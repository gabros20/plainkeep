#![allow(dead_code)]
use sandbox_host::kernel::*;
use sandbox_host::manifest::*;
use sandbox_host::runtime::*;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Duration;

pub fn wasm(name: &str) -> String {
    format!("{}/../target/wasm32-wasip2/release/{name}.wasm", env!("CARGO_MANIFEST_DIR"))
}

pub fn opts() -> RuntimeOpts {
    RuntimeOpts { pooling: std::env::var("PK_POOLING").is_ok_and(|v| v == "1"), ..Default::default() }
}

pub struct Env { pub rt: Arc<Runtime>, pub kernel: Arc<Kernel> }
pub fn env(notes: usize) -> Env { env_with(notes, opts()) }
pub fn env_with(notes: usize, o: RuntimeOpts) -> Env {
    let kernel = Arc::new(Kernel::new());
    kernel.seed(notes);
    let rt = Arc::new(Runtime::new(kernel.clone(), o).unwrap());
    Env { rt, kernel }
}

pub fn manifest(name: &str, f: impl FnOnce(&mut Manifest)) -> Manifest {
    let mut m = Manifest::parse(&format!(
        r#"
name = "{name}"
reads = ["note"]
[budget]
fuel_per_call = 50_000_000
wall_ms = 500
memory_mb = 64
"#
    )).unwrap();
    f(&mut m);
    m
}

pub struct Run { pub out: Outcome, pub commits: CommitStats }

/// Run `f` while an unrelated commit loop runs on another thread (the M7 exit-test shape).
/// Asserts that thread completed >= 3 commits and none took longer than `max_commit_ms`.
pub fn with_commits<R>(kernel: &Arc<Kernel>, max_commit_ms: u64, f: impl FnOnce() -> R) -> (R, CommitStats) {
    let stop = Arc::new(AtomicBool::new(false));
    let (k, s) = (kernel.clone(), stop.clone());
    static RUN: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    let tag = format!("unrelated{}", RUN.fetch_add(1, Ordering::Relaxed));
    let th = std::thread::spawn(move || commit_loop(&k, &s, &tag));
    let before = kernel.commits.load(Ordering::Relaxed);
    let r = f();
    // make sure the commit path demonstrably completed work during/around the misbehaviour
    let t = std::time::Instant::now();
    while kernel.commits.load(Ordering::Relaxed) < before + 3 && t.elapsed() < Duration::from_secs(3) {
        std::thread::sleep(Duration::from_millis(2));
    }
    stop.store(true, Ordering::Relaxed);
    let st = th.join().unwrap();
    assert!(st.n >= 3, "unrelated commits starved: only {} completed", st.n);
    assert!(st.max < Duration::from_millis(max_commit_ms), "unrelated commit stalled {:?}", st.max);
    (r, st)
}

pub fn run_job(e: &Env, bin: &str, m: Manifest, input: &str) -> Run {
    run_job_commit_limit(e, bin, m, input, 400)
}
pub fn run_job_commit_limit(e: &Env, bin: &str, m: Manifest, input: &str, max_commit_ms: u64) -> Run {
    let loaded = e.rt.load(&wasm(bin), m).unwrap();
    let rt = e.rt.clone();
    let tr = tokio::runtime::Builder::new_current_thread().enable_time().build().unwrap();
    let (out, commits) = with_commits(&e.kernel, max_commit_ms, || {
        tr.block_on(async {
            let mut s = rt.session(&loaded).await.unwrap();
            s.run_job("job-1", "key-1", input).await
        })
    });
    let r = Run { out, commits };
    r.print(bin);
    // host survived: a benign module still runs on the same runtime
    survive(e);
    r
}

impl Run {
    pub fn print(&self, name: &str) {
        let o = &self.out;
        println!(
            "[{name}] failure={:?} result={} fuel_used={} wall={:?} host_calls={} host_time={:?} mem_denied={:?} peak_mem={}MB | commits n={} p50={:?} max={:?}",
            o.failure,
            o.result.as_ref().map(|r| { let s = format!("{r:?}"); if s.len() > 100 { format!("{}...({}B)", &s[..100], s.len()) } else { s } }).unwrap_or("-".into()),
            o.fuel_used, o.wall, o.host_calls, o.host_time, o.mem_denied, o.peak_mem >> 20, self.commits.n, self.commits.p50, self.commits.max
        );
    }
}

pub fn survive(e: &Env) {
    let loaded = e.rt.load(&wasm("noop"), manifest("survivor", |_| {})).unwrap();
    let tr = tokio::runtime::Builder::new_current_thread().enable_time().build().unwrap();
    let o = tr.block_on(async { e.rt.session(&loaded).await.unwrap().run_job("j", "k", "").await });
    assert!(o.failure.is_none(), "host did not survive: {:?}", o.failure);
}
