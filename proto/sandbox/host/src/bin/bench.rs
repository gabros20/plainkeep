use sandbox_host::kernel::*;
use sandbox_host::manifest::*;
use sandbox_host::runtime::*;
use std::sync::Arc;
use std::time::{Duration, Instant};
use wasmtime::component::Component;
use wasmtime::Engine;

fn wasm(name: &str) -> String { format!("{}/../target/wasm32-wasip2/release/{name}.wasm", env!("CARGO_MANIFEST_DIR")) }
fn med(v: &mut Vec<Duration>) -> Duration { v.sort(); v[v.len() / 2] }
fn us(d: Duration) -> String { if d.as_micros() < 1000 { format!("{:.1} us", d.as_nanos() as f64 / 1000.0) } else { format!("{:.2} ms", d.as_secs_f64() * 1000.0) } }
fn man(name: &str, f: impl FnOnce(&mut Manifest)) -> Manifest {
    let mut m = Manifest::parse(&format!("name=\"{name}\"\nreads=[\"note\"]\n[budget]\nfuel_per_call=9000000000000\nwall_ms=600000\nmemory_mb=256\n")).unwrap();
    f(&mut m);
    m
}
fn tr() -> tokio::runtime::Runtime { tokio::runtime::Builder::new_current_thread().enable_time().build().unwrap() }
fn rt(o: RuntimeOpts, notes: usize) -> Arc<Runtime> {
    let k = Arc::new(Kernel::new());
    k.seed(notes);
    Arc::new(Runtime::new(k, o).unwrap())
}
fn cpu() -> Duration {
    let mut ts = libc::timespec { tv_sec: 0, tv_nsec: 0 };
    unsafe { libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID, &mut ts) };
    Duration::new(ts.tv_sec as u64, ts.tv_nsec as u32)
}
fn mn(v: &[Duration]) -> Duration { *v.iter().min().unwrap() }
fn loadavg() -> String {
    let mut a = [0f64; 3];
    unsafe { libc::getloadavg(a.as_mut_ptr(), 3) };
    format!("{:.1} {:.1} {:.1}", a[0], a[1], a[2])
}

fn main() {
    println!("load average at start: {} (shared M3 Pro; other agents running)", loadavg());
    let def = RuntimeOpts::default();

    // ---- compile / precompile
    println!("\n## Component compile (Cranelift, default opt level, release host build)");
    let eng = Engine::new(&engine_config(def)).unwrap();
    for name in ["noop", "tagger", "probe"] {
        let bytes = std::fs::read(wasm(name)).unwrap();
        let mut c = vec![]; let mut ser = vec![]; let mut de = vec![]; let mut de_file = vec![];
        let mut serialized = vec![];
        for _ in 0..11 {
            let t = Instant::now(); let comp = Component::new(&eng, &bytes).unwrap(); c.push(t.elapsed());
            let t = Instant::now(); serialized = comp.serialize().unwrap(); ser.push(t.elapsed());
        }
        let p = std::env::temp_dir().join(format!("pk-bench-{name}.cwasm"));
        let scratch = format!("{}/../target/{name}.cwasm", env!("CARGO_MANIFEST_DIR"));
        let _ = p;
        std::fs::write(&scratch, &serialized).unwrap();
        for _ in 0..31 {
            let t = Instant::now(); let _c = unsafe { Component::deserialize(&eng, &serialized).unwrap() }; de.push(t.elapsed());
            let t = Instant::now(); let _c = unsafe { Component::deserialize_file(&eng, &scratch).unwrap() }; de_file.push(t.elapsed());
        }
        println!("{name:<8} wasm {:>4} KB -> cwasm {:>4} KB | compile {} | serialize {} | deserialize(bytes) {} | deserialize_file(mmap) {}",
            bytes.len() / 1024, serialized.len() / 1024, { let m = mn(&c); us(med(&mut c)) + &format!(" (min {})", us(m)) }, us(med(&mut ser)), us(med(&mut de)), us(med(&mut de_file)));
    }

    // ---- instantiate
    println!("\n## Instantiate (Store::new + WASI ctx + instantiate_async of `tagger`, 300 iterations)");
    for pooling in [false, true] {
        let r = rt(RuntimeOpts { pooling, ..def }, 10);
        let loaded = r.load(&wasm("tagger"), man("inst", |_| {})).unwrap();
        let t_rt = tr();
        let mut v = vec![]; let mut first = vec![];
        t_rt.block_on(async {
            for _ in 0..30 { let _ = r.session(&loaded).await.unwrap(); } // warm
            for _ in 0..300 {
                let t = Instant::now(); let s = r.session(&loaded).await.unwrap(); v.push(t.elapsed()); drop(s);
            }
            let l2 = r.load(&wasm("noop"), man("inst2", |_| {})).unwrap();
            for _ in 0..100 {
                let t = Instant::now(); let mut s = r.session(&l2).await.unwrap(); let _ = s.run_job("j", "k", "").await; first.push(t.elapsed());
            }
        });
        println!("{:<10} instantiate median {} | noop instantiate+first call median {}", if pooling { "pooling" } else { "on-demand" }, us(med(&mut v)), us(med(&mut first)));
    }

    // ---- per-call overhead
    println!("\n## Per-call overhead (persistent session, `noop`, release)");
    for hook in [false, true] {
        let r = rt(RuntimeOpts { call_hook: hook, ..def }, 10);
        let loaded = r.load(&wasm("noop"), man("pc", |m| m.clock = true)).unwrap();
        let t_rt = tr();
        t_rt.block_on(async {
            let mut s = r.session(&loaded).await.unwrap();
            for _ in 0..2000 { s.run_job("j", "k", "").await; }
            let mut v = vec![];
            for _ in 0..10 { let t = Instant::now(); for _ in 0..5000 { s.run_job("j", "k", "").await; } v.push(t.elapsed() / 5000); }
            let (h2g, h2g_min) = (med(&mut v.clone()), mn(&v));
            let mut ev = vec![];
            for _ in 0..10 { let t = Instant::now(); for i in 0..5000 { s.on_event(Event { kind: "changed".into(), rtype: "note".into(), id: format!("n{i}") }).await; } ev.push(t.elapsed() / 5000); }
            let (on_ev, on_ev_min) = (med(&mut ev.clone()), mn(&ev));
            let mut g2h = vec![];
            for _ in 0..7 {
                let t = Instant::now(); s.run_job("j", "k", "mode=ping,n=500000").await; g2h.push(t.elapsed());
            }
            let per = med(&mut g2h.clone()).as_nanos() as f64 / 500_000.0;
            let per_min = mn(&g2h).as_nanos() as f64 / 500_000.0;
            println!("call_hook={hook:<5} host->guest run-job {} (min {}) | host->guest on-event {} (min {}) | guest->host `now()` {:.0} ns/call (min {:.0})", us(h2g), us(h2g_min), us(on_ev), us(on_ev_min), per, per_min);
        });
    }

    // ---- fuel / epoch cost (interleaved rounds so machine load hits every config equally)
    println!("\n## Cost of fuel / epoch on a compute loop (`compute iters=100M`, 15 interleaved rounds, THREAD CPU time, hook off)");
    let cfgs = [("neither", false, false), ("fuel only", true, false), ("epoch only", false, true), ("fuel+epoch", true, true)];
    let rts: Vec<_> = cfgs.iter().map(|&(_, fuel, epoch)| {
        let r = rt(RuntimeOpts { fuel, epoch, call_hook: false, pooling: false }, 10);
        let l = r.load(&wasm("compute"), man("cpu", |_| {})).unwrap();
        (r, l)
    }).collect();
    let mut res: Vec<Vec<Duration>> = vec![vec![]; cfgs.len()];
    let t_rt = tr();
    t_rt.block_on(async {
        for _ in 0..15 {
            for (i, (r, l)) in rts.iter().enumerate() {
                let mut s = r.session(l).await.unwrap();
                let t = cpu(); let o = s.run_job("j", "k", "iters=100000000").await; res[i].push(cpu() - t);
                assert!(o.failure.is_none(), "{:?}", o.failure);
            }
        }
    });
    let mut base = Duration::ZERO; let mut base_min = Duration::ZERO;
    for (i, (label, _, _)) in cfgs.iter().enumerate() {
        res[i].sort();
        let (m, mn) = (res[i][res[i].len() / 2], res[i][0]);
        if i == 0 { base = m; base_min = mn; }
        println!("{label:<11} median {} ({:+.1}%) | min {} ({:+.1}%)", us(m), (m.as_secs_f64() / base.as_secs_f64() - 1.0) * 100.0, us(mn), (mn.as_secs_f64() / base_min.as_secs_f64() - 1.0) * 100.0);
    }

    // ---- tagger
    println!("\n## Realistic module: tagger over 10k notes (query + 10k reads + staged tag proposals, batch 100)");
    for (mode, hook) in [(WriteMode::Propose, true), (WriteMode::Propose, false), (WriteMode::Apply, true)] {
        let mk = || rt(RuntimeOpts { call_hook: hook, ..def }, 10_000);
        let mut r = mk();
        let loaded = r.load(&wasm("tagger"), man("tagger", |m| { m.reads = vec!["note".into()]; m.writes = Writes { mode: mode.clone(), types: vec!["tag".into()] }; })).unwrap();
        let man2 = || man("tagger", |m| { m.reads = vec!["note".into()]; m.writes = Writes { mode: WriteMode::Apply, types: vec!["tag".into()] }; });
        let mut loaded2 = r.load(&wasm("noop"), man("x", |_| {})).unwrap();
        let t_rt = tr();
        let mut v = vec![]; let mut wall = vec![]; let mut last = None;
        t_rt.block_on(async {
            for i in 0..5 {
                if mode == WriteMode::Apply { r = mk(); loaded2 = r.load(&wasm("tagger"), man2()).unwrap(); } // fresh store: tag ids are unique per run
                let ld = if mode == WriteMode::Apply { &loaded2 } else { &loaded };
                let mut s = r.session(ld).await.unwrap();
                let t = cpu(); let o = s.run_job("j", &format!("k{i}"), "batch=100").await; v.push(cpu() - t); wall.push(o.wall);
                assert!(o.failure.is_none() && matches!(o.result, Some(Ok(ref n)) if n == "10000"), "{:?} {:?}", o.failure, o.result);
                last = Some(o);
            }
        });
        let m = med(&mut v); let o = last.unwrap(); let wm = med(&mut wall);
        println!("writes={:<8} hook={hook:<5} CPU {} / wall {} (median of 5) -> {:.0} records/s CPU-bound ({:.1} us/record) | host calls {} (host time {} of last run) | fuel {}",
            format!("{mode:?}").to_lowercase(), us(m), us(wm), 10_000.0 / m.as_secs_f64(), m.as_secs_f64() * 1e6 / 10_000.0, o.host_calls, us(o.host_time), o.fuel_used);
    }
    println!("\nload average at end: {}", loadavg());
}
