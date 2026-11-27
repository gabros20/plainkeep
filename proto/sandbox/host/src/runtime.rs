use crate::kernel::*;
use crate::manifest::*;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};
use wasmtime::component::{Component, HasSelf, Linker, ResourceTable};
use wasmtime::{CallHook, Config, Engine, InstanceAllocationStrategy, PoolingAllocationConfig, ResourceLimiter, Store, StoreHookState, Trap};
use wasmtime_wasi::p2::pipe::MemoryOutputPipe;
use wasmtime_wasi::{HostMonotonicClock, HostWallClock, WasiCtx, WasiCtxBuilder, WasiCtxView, WasiView};

pub mod bindings {
    wasmtime::component::bindgen!({
        path: "../wit",
        world: "module",
        imports: { default: trappable },
        exports: { default: async },
    });
}
use bindings::plainkeep::module::host as H;
use bindings::plainkeep::module::types as T;

pub const TICK_MS: u64 = 10;
pub const GRACE_MS: u64 = 250;
const LOG_CAP: usize = 64 * 1024;
const STATE_QUOTA: usize = 4 << 20;

// ---------------------------------------------------------------- errors

#[derive(Debug)]
pub struct BudgetError(pub String);
impl std::fmt::Display for BudgetError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { write!(f, "host budget exceeded: {}", self.0) }
}
impl std::error::Error for BudgetError {}

#[derive(Debug, Clone, PartialEq)]
pub enum Failure {
    OutOfFuel,
    EpochInterrupt,
    StackOverflow,
    /// `unreachable` = Rust panic / abort (includes allocator failure)
    Unreachable,
    /// Memory limiter refused growth (and the guest then aborted or we trapped)
    MemoryLimit(usize),
    HostBudget(String),
    /// tokio timeout fired while the guest was blocked inside a host call
    OuterTimeout,
    ResultTooLarge(usize),
    OtherTrap(String),
    Error(String),
}

// ---------------------------------------------------------------- virtual clocks

pub struct FrozenWall;
impl HostWallClock for FrozenWall {
    fn resolution(&self) -> Duration { Duration::from_secs(1) }
    fn now(&self) -> Duration { Duration::ZERO }
}
/// Logical monotonic clock: +1us per read. No information about real time, spin-waits still terminate.
#[derive(Default)]
pub struct LogicalMono(std::sync::atomic::AtomicU64);
impl HostMonotonicClock for LogicalMono {
    fn resolution(&self) -> u64 { 1_000 }
    fn now(&self) -> u64 { self.0.fetch_add(1_000, Ordering::Relaxed) }
}

// ---------------------------------------------------------------- limiter

pub struct Limiter {
    pub max_mem: usize,
    pub trap_on_grow_failure: bool,
    pub denied: Option<usize>,
    pub peak_mem: usize,
}
impl ResourceLimiter for Limiter {
    fn memory_growing(&mut self, _current: usize, desired: usize, _max: Option<usize>) -> wasmtime::Result<bool> {
        if desired > self.max_mem {
            self.denied = Some(desired);
            if self.trap_on_grow_failure {
                return Err(wasmtime::Error::new(BudgetError(format!("memory.grow to {desired} B exceeds cap {} B", self.max_mem))));
            }
            return Ok(false);
        }
        self.peak_mem = self.peak_mem.max(desired);
        Ok(true)
    }
    fn table_growing(&mut self, _c: usize, desired: usize, _m: Option<usize>) -> wasmtime::Result<bool> { Ok(desired <= 100_000) }
    fn instances(&self) -> usize { 8 }
    fn tables(&self) -> usize { 8 }
    fn memories(&self) -> usize { 4 }
}

// ---------------------------------------------------------------- store state

pub struct State {
    wasi: WasiCtx,
    table: ResourceTable,
    pub limiter: Limiter,
    kernel: Arc<Kernel>,
    manifest: Arc<Manifest>,
    pub logs: Vec<String>,
    log_bytes: usize,
    pub tainted: bool,
    // host-call accounting (reset per guest call)
    pub host_calls: u64,
    pub host_time: Duration,
    pub host_cost: u64,
    host_enter: Option<Instant>,
    pub hook_on: bool,
    pub stdout: MemoryOutputPipe,
    pub stderr: MemoryOutputPipe,
}
impl WasiView for State {
    fn ctx(&mut self) -> WasiCtxView<'_> { WasiCtxView { ctx: &mut self.wasi, table: &mut self.table } }
}

impl State {
    fn deny(&self, op: &str, detail: String) -> T::HostError {
        self.kernel.audit(&self.manifest.name, op, detail.clone(), "denied");
        T::HostError::Denied(detail)
    }
}

impl T::Host for State {}
impl H::Host for State {
    fn read(&mut self, rtype: String, id: String) -> wasmtime::Result<Result<T::Rec, T::HostError>> {
        if !self.manifest.reads.iter().any(|t| t == &rtype || t == "*") {
            return Ok(Err(self.deny("read", format!("{rtype}/{id}: type not in reads grant"))));
        }
        Ok(match self.kernel.get(&rtype, &id) {
            None => Err(T::HostError::NotFound(format!("{rtype}/{id}"))),
            Some(r) => {
                if r.sensitivity == "private" { self.tainted = true; }
                Ok(T::Rec { id: r.id, rtype: r.rtype, rev: r.rev, sensitivity: r.sensitivity, body: r.body })
            }
        })
    }
    fn query(&mut self, rtype: String, filter: String) -> wasmtime::Result<Result<Vec<String>, T::HostError>> {
        if !self.manifest.reads.iter().any(|t| t == &rtype || t == "*") {
            return Ok(Err(self.deny("query", format!("{rtype}: type not in reads grant"))));
        }
        Ok(Ok(self.kernel.query(&rtype, &filter, 100_000)))
    }
    fn stage_write(&mut self, key: String, changes: Vec<T::Change>) -> wasmtime::Result<Result<T::WriteReceipt, T::HostError>> {
        let w = &self.manifest.writes;
        if w.mode == WriteMode::None {
            return Ok(Err(self.deny("write", "module has writes = none".into())));
        }
        let bytes: usize = changes.iter().map(|c| c.body.len() + c.id.len()).sum();
        if bytes > self.manifest.budget.max_result_bytes {
            return Ok(Err(T::HostError::Budget(format!("changeset {bytes} B over cap"))));
        }
        for c in &changes {
            if !w.types.iter().any(|t| t == &c.rtype || t == "*") {
                return Ok(Err(self.deny("write", format!("{}/{}: type not in writes grant", c.rtype, c.id))));
            }
        }
        // Taint: a call that has read private data can only write private records.
        let sens = if self.tainted { "private" } else { "normal" };
        if w.mode == WriteMode::Propose {
            let mut p = self.kernel.proposals.lock().unwrap();
            let n = changes.len() as u32;
            for c in changes { p.push((self.manifest.name.clone(), format!("{}/{}", c.rtype, c.id), c.body)); }
            return Ok(Ok(T::WriteReceipt { committed: 0, deduped: 0, proposed: n, rev: 0 }));
        }
        let ch = changes.into_iter().map(|c| (c.rtype, c.id, c.base, c.body, sens.to_string())).collect();
        let k = format!("{}:{}", self.manifest.name, key);
        Ok(match self.kernel.commit(&k, ch) {
            Ok((ok, dup, rev)) => Ok(T::WriteReceipt { committed: ok, deduped: dup, proposed: 0, rev }),
            Err(e) => Err(T::HostError::Conflict(e)),
        })
    }
    fn send(&mut self, provider: String, payload: Vec<u8>, ids: Vec<T::RecordRef>) -> wasmtime::Result<Result<(), T::HostError>> {
        let ids: Vec<(String, String)> = ids.into_iter().map(|r| (r.rtype, r.id)).collect();
        if let Err(e) = self.kernel.check_send(&self.manifest, &provider, &ids, self.tainted) {
            return Ok(Err(self.deny("send", e)));
        }
        self.kernel.sent.lock().unwrap().push(Sent { module: self.manifest.name.clone(), provider, bytes: payload.len() });
        Ok(Ok(()))
    }
    fn state_get(&mut self, key: String) -> wasmtime::Result<Option<Vec<u8>>> {
        Ok(self.kernel.state_get(&self.manifest.name, &key))
    }
    fn state_put(&mut self, key: String, value: Vec<u8>) -> wasmtime::Result<Result<(), T::HostError>> {
        Ok(self.kernel.state_put(&self.manifest.name, &key, value, STATE_QUOTA).map_err(T::HostError::Budget))
    }
    fn log(&mut self, level: u8, msg: String) -> wasmtime::Result<()> {
        if self.log_bytes + msg.len() <= LOG_CAP {
            self.log_bytes += msg.len();
            self.logs.push(format!("[{level}] {msg}"));
        }
        Ok(())
    }
    fn now(&mut self) -> wasmtime::Result<Result<u64, T::HostError>> {
        if !self.manifest.clock {
            return Ok(Err(self.deny("now", "clock not granted".into())));
        }
        Ok(Ok(std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_millis() as u64))
    }
}

// ---------------------------------------------------------------- runtime

#[derive(Clone, Copy, Debug)]
pub struct RuntimeOpts {
    pub pooling: bool,
    pub fuel: bool,
    pub epoch: bool,
    pub call_hook: bool,
}
impl Default for RuntimeOpts {
    fn default() -> Self { RuntimeOpts { pooling: false, fuel: true, epoch: true, call_hook: true } }
}

pub struct Ticker { stop: Arc<AtomicBool>, th: Option<std::thread::JoinHandle<()>> }
impl Ticker {
    fn start(engine: Engine) -> Self {
        let stop = Arc::new(AtomicBool::new(false));
        let s2 = stop.clone();
        let th = std::thread::Builder::new().name("epoch-ticker".into()).spawn(move || {
            while !s2.load(Ordering::Relaxed) {
                std::thread::sleep(Duration::from_millis(TICK_MS));
                engine.increment_epoch();
            }
        }).unwrap();
        Ticker { stop, th: Some(th) }
    }
}
impl Drop for Ticker {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        if let Some(t) = self.th.take() { let _ = t.join(); }
    }
}

pub struct Runtime {
    pub engine: Engine,
    linker: Linker<State>,
    pub kernel: Arc<Kernel>,
    pub opts: RuntimeOpts,
    _ticker: Ticker,
}

pub fn engine_config(opts: RuntimeOpts) -> Config {
    let mut c = Config::new();
    c.consume_fuel(opts.fuel);
    c.epoch_interruption(opts.epoch);
    c.max_wasm_stack(512 * 1024);
    if opts.pooling {
        let mut p = PoolingAllocationConfig::new();
        p.total_component_instances(32);
        p.total_core_instances(32);
        p.total_memories(32);
        p.total_tables(32);
        p.total_stacks(32);
        p.max_memory_size(1 << 30);
        p.table_elements(100_000);
        c.allocation_strategy(InstanceAllocationStrategy::Pooling(p));
    }
    c
}

pub struct Loaded {
    pre: bindings::ModulePre<State>,
    pub manifest: Arc<Manifest>,
}

impl Runtime {
    pub fn new(kernel: Arc<Kernel>, opts: RuntimeOpts) -> wasmtime::Result<Self> {
        let engine = Engine::new(&engine_config(opts))?;
        let mut linker = Linker::<State>::new(&engine);
        wasmtime_wasi::p2::add_to_linker_async(&mut linker)?;
        bindings::Module::add_to_linker::<State, HasSelf<State>>(&mut linker, |s| s)?;
        let ticker = Ticker::start(engine.clone());
        Ok(Runtime { engine, linker, kernel, opts, _ticker: ticker })
    }

    pub fn load(&self, wasm_path: &str, manifest: Manifest) -> wasmtime::Result<Loaded> {
        let bytes = std::fs::read(wasm_path)?;
        let c = Component::new(&self.engine, bytes)?;
        self.loaded(c, manifest)
    }
    pub fn loaded(&self, c: Component, manifest: Manifest) -> wasmtime::Result<Loaded> {
        let pre = bindings::ModulePre::new(self.linker.instantiate_pre(&c)?)?;
        Ok(Loaded { pre, manifest: Arc::new(manifest) })
    }

    fn new_store(&self, m: &Arc<Manifest>) -> Store<State> {
        let stdout = MemoryOutputPipe::new(LOG_CAP);
        let stderr = MemoryOutputPipe::new(LOG_CAP);
        let mut b = WasiCtxBuilder::new();
        // No preopens, no env, no args, no sockets (defaults), stdio captured, stdin empty.
        b.stdout(stdout.clone()).stderr(stderr.clone());
        if !m.clock {
            b.wall_clock(FrozenWall).monotonic_clock(LogicalMono::default());
        }
        let wasi = b.build();
        let st = State {
            wasi, table: ResourceTable::new(),
            limiter: Limiter { max_mem: m.budget.memory_mb << 20, trap_on_grow_failure: m.budget.trap_on_grow_failure, denied: None, peak_mem: 0 },
            kernel: self.kernel.clone(), manifest: m.clone(), logs: vec![], log_bytes: 0, tainted: false,
            host_calls: 0, host_time: Duration::ZERO, host_cost: 0, host_enter: None, hook_on: self.opts.call_hook, stdout, stderr,
        };
        let mut store = Store::new(&self.engine, st);
        store.limiter(|s| &mut s.limiter);
        // Caps bytes copied guest->host per host call AND for the exported function's return value (default 128 MiB).
        store.set_hostcall_fuel(m.budget.max_result_bytes);
        if self.opts.call_hook {
            store.call_hook(call_hook);
        }
        store
    }

    pub async fn session(&self, loaded: &Loaded) -> wasmtime::Result<Session> {
        let mut store = self.new_store(&loaded.manifest);
        arm(&mut store, &loaded.manifest, self.opts);
        let instance = loaded.pre.instantiate_async(&mut store).await?;
        Ok(Session { store, instance, manifest: loaded.manifest.clone(), opts: self.opts, broken: false })
    }
}

fn arm(store: &mut Store<State>, m: &Manifest, opts: RuntimeOpts) {
    if opts.fuel { store.set_fuel(m.budget.fuel_per_call).unwrap(); }
    if opts.epoch {
        store.set_epoch_deadline(m.budget.wall_ms.div_ceil(TICK_MS) + 1);
        store.epoch_deadline_trap();
    }
    let s = store.data_mut();
    s.host_calls = 0;
    s.host_time = Duration::ZERO;
    s.host_cost = 0;
}

/// Meters every host import (WIT host functions AND WASI) because the hook sees all of them.
/// NOTE: wasmtime 51's `StoreHookState` is read-only (no `set_fuel`), and bindgen host fns have no store access,
/// so host time cannot be *charged to fuel*; we keep a parallel host-cost counter and trap on it instead.
fn call_hook(mut cx: StoreHookState<'_, State>, hook: CallHook) -> wasmtime::Result<()> {
    let s = cx.data_mut();
    match hook {
        CallHook::CallingHost => {
            s.host_enter = Some(Instant::now());
            s.host_calls += 1;
            if let Some(max) = s.manifest.budget.host_calls_per_call {
                if s.host_calls > max {
                    return Err(wasmtime::Error::new(BudgetError(format!("{} host calls > {max}", s.host_calls))));
                }
            }
        }
        CallHook::ReturningFromHost => {
            let d = s.host_enter.take().map(|t| t.elapsed()).unwrap_or_default();
            s.host_time += d;
            let b = &s.manifest.budget;
            if let Some(max) = b.host_ms_per_call {
                if s.host_time > Duration::from_millis(max) {
                    return Err(wasmtime::Error::new(BudgetError(format!("host time {:?} > {max}ms", s.host_time))));
                }
            }
            s.host_cost += b.host_call_fuel + b.host_fuel_per_us * d.as_micros() as u64;
            if let Some(max) = b.host_cost_per_call {
                if s.host_cost > max {
                    return Err(wasmtime::Error::new(BudgetError(format!("host cost {} > {max}", s.host_cost))));
                }
            }
        }
        _ => {}
    }
    Ok(())
}

#[derive(Debug)]
pub struct Outcome {
    pub result: Option<Result<String, String>>,
    pub failure: Option<Failure>,
    pub fuel_used: u64,
    pub wall: Duration,
    pub host_calls: u64,
    pub host_time: Duration,
    pub stdout: String,
    pub stderr: String,
    pub logs: Vec<String>,
    pub mem_denied: Option<usize>,
    pub peak_mem: usize,
}

pub struct Session {
    pub store: Store<State>,
    instance: bindings::Module,
    manifest: Arc<Manifest>,
    opts: RuntimeOpts,
    pub broken: bool,
}

fn classify(e: &wasmtime::Error, denied: Option<usize>) -> Failure {
    if let Some(b) = e.downcast_ref::<BudgetError>() {
        if let Some(d) = denied { return Failure::MemoryLimit(d); }
        return Failure::HostBudget(b.0.clone());
    }
    if let Some(t) = e.downcast_ref::<Trap>() {
        return match t {
            Trap::OutOfFuel => Failure::OutOfFuel,
            Trap::Interrupt => Failure::EpochInterrupt,
            Trap::StackOverflow => Failure::StackOverflow,
            Trap::HostcallFuelExhausted => Failure::ResultTooLarge(0),
            Trap::UnreachableCodeReached => match denied { Some(d) => Failure::MemoryLimit(d), None => Failure::Unreachable },
            other => Failure::OtherTrap(format!("{other:?}")),
        };
    }
    Failure::Error(format!("{e:#}").lines().next().unwrap_or("").to_string())
}

impl Session {
    fn finish(&mut self, t0: Instant, fuel0: u64, r: Result<Option<Result<String, String>>, Failure>) -> Outcome {
        let fuel_left = if self.opts.fuel && !self.broken { self.store.get_fuel().unwrap_or(0) } else { 0 };
        let s = self.store.data_mut();
        let (result, failure) = match r { Ok(v) => (v, None), Err(f) => (None, Some(f)) };
        let out = Outcome {
            result, failure, fuel_used: fuel0.saturating_sub(fuel_left), wall: t0.elapsed(),
            host_calls: s.host_calls, host_time: s.host_time,
            stdout: String::from_utf8_lossy(&s.stdout.contents()).into_owned(),
            stderr: String::from_utf8_lossy(&s.stderr.contents()).into_owned(),
            logs: std::mem::take(&mut s.logs), mem_denied: s.limiter.denied, peak_mem: s.limiter.peak_mem,
        };
        out
    }

    pub async fn run_job(&mut self, job_id: &str, key: &str, input: &str) -> Outcome {
        assert!(!self.broken, "session broken by an outer timeout");
        arm(&mut self.store, &self.manifest, self.opts);
        self.store.data_mut().limiter.denied = None;
        let fuel0 = self.manifest.budget.fuel_per_call;
        let t0 = Instant::now();
        let fut = self.instance.call_run_job(&mut self.store, job_id, key, input);
        let r = if self.manifest.budget.outer_timeout {
            match tokio::time::timeout(Duration::from_millis(self.manifest.budget.wall_ms + GRACE_MS), fut).await {
                Ok(r) => r.map_err(Some),
                Err(_) => Err(None),
            }
        } else {
            fut.await.map_err(Some)
        };
        let max = self.manifest.budget.max_result_bytes;
        let denied = self.store.data().limiter.denied;
        let r = match r {
            Ok(v) => {
                let n = match &v { Ok(s) | Err(s) => s.len() };
                if n > max { Err(Failure::ResultTooLarge(n)) } else { Ok(Some(v)) }
            }
            Err(Some(e)) => Err(classify(&e, denied)),
            Err(None) => { self.broken = true; Err(Failure::OuterTimeout) }
        };
        self.finish(t0, fuel0, r)
    }

    pub async fn on_event(&mut self, ev: T::Event) -> Outcome {
        assert!(!self.broken);
        arm(&mut self.store, &self.manifest, self.opts);
        let fuel0 = self.manifest.budget.fuel_per_call;
        let t0 = Instant::now();
        let r = self.instance.call_on_event(&mut self.store, &ev).await;
        let denied = self.store.data().limiter.denied;
        let r = r.map(|_| None).map_err(|e| classify(&e, denied));
        self.finish(t0, fuel0, r)
    }
}

pub use bindings::plainkeep::module::types::Event;

pub fn peak_rss_mb() -> f64 {
    let mut ru: libc::rusage = unsafe { std::mem::zeroed() };
    unsafe { libc::getrusage(libc::RUSAGE_SELF, &mut ru) };
    ru.ru_maxrss as f64 / (1024.0 * 1024.0) // macOS: bytes
}

pub fn _unused(_: &Mutex<()>) {}
