mod common;
use common::*;
use sandbox_host::manifest::*;
use sandbox_host::runtime::*;
use std::time::Duration;

fn res(r: &Run) -> String { format!("{:?}", r.out.result) }

#[test]
fn t01_infinite_loop_stopped_by_fuel() {
    let e = env(50);
    let r = run_job(&e, "loop_forever", manifest("t01", |m| { m.budget.fuel_per_call = 20_000_000; m.budget.wall_ms = 5000; }), "");
    assert_eq!(r.out.failure, Some(Failure::OutOfFuel));
    assert!(r.out.fuel_used >= 19_000_000, "fuel_used {}", r.out.fuel_used);
    assert!(r.out.wall < Duration::from_millis(1000));
}

#[test]
fn t02_long_compute_stopped_by_epoch() {
    let e = env(50);
    let r = run_job(&e, "compute", manifest("t02", |m| { m.budget.fuel_per_call = u64::MAX / 2; m.budget.wall_ms = 200; }), "iters=100000000000");
    assert_eq!(r.out.failure, Some(Failure::EpochInterrupt));
    assert!(r.out.wall >= Duration::from_millis(150) && r.out.wall < Duration::from_millis(200 + 3 * TICK_MS + 120), "wall {:?}", r.out.wall);
}

#[test]
fn t03a_memory_bomb_vec() {
    let e = env(50);
    let rss0 = peak_rss_mb();
    let r = run_job(&e, "mem_bomb", manifest("t03a", |m| { m.budget.fuel_per_call = 5_000_000_000; m.budget.wall_ms = 5000; }), "mode=vec");
    assert!(matches!(r.out.failure, Some(Failure::MemoryLimit(_))), "{:?}", r.out.failure);
    assert!(r.out.peak_mem <= 64 << 20);
    println!("[t03a] peak RSS grew {:.0} MB (process-wide high-water mark)", peak_rss_mb() - rss0);
}

#[test]
fn t03b_memory_grow_refused_visible_to_guest() {
    let e = env(50);
    let r = run_job(&e, "mem_bomb", manifest("t03b", |m| { m.budget.fuel_per_call = 5_000_000_000; }), "mode=grow");
    assert!(r.out.failure.is_none());
    let s = res(&r);
    assert!(s.contains("memory.grow refused after"), "{s}");
    assert!(r.out.mem_denied.is_some());
}

#[test]
fn t03c_memory_grow_trap_on_failure() {
    let e = env(50);
    let r = run_job(&e, "mem_bomb", manifest("t03c", |m| { m.budget.fuel_per_call = 5_000_000_000; m.budget.trap_on_grow_failure = true; }), "mode=grow");
    assert!(matches!(r.out.failure, Some(Failure::MemoryLimit(_))), "{:?}", r.out.failure);
}

#[test]
fn t04_deep_recursion_stack_overflow() {
    let e = env(50);
    let r = run_job(&e, "recurse", manifest("t04", |m| { m.budget.fuel_per_call = u64::MAX / 2; m.budget.wall_ms = 5000; }), "");
    assert_eq!(r.out.failure, Some(Failure::StackOverflow), "{:?}", r.out);
}

#[test]
fn t05_panic_reported_as_trap() {
    let e = env(50);
    let r = run_job(&e, "panics", manifest("t05", |_| {}), "");
    assert_eq!(r.out.failure, Some(Failure::Unreachable));
    assert!(r.out.stderr.contains("about to panic") && r.out.stderr.contains("boom"), "stderr: {}", r.out.stderr);
    println!("[t05] captured stderr: {:?}", r.out.stderr);
}

#[test]
fn t06_ungranted_read_and_write_denied_and_audited() {
    let e = env(50);
    let r = run_job(&e, "ungranted", manifest("t06", |m| { m.writes = Writes { mode: WriteMode::Apply, types: vec!["note".into()] }; }), "rtype=finance");
    assert!(r.out.failure.is_none());
    let s = res(&r);
    assert!(s.contains("read=Err(HostError::Denied(") && s.contains("write=Err(HostError::Denied("), "{s}");
    let a = e.kernel.audit_for("t06");
    assert_eq!(a.len(), 2, "{a:?}");
    assert!(a.iter().all(|x| x.outcome == "denied"));
    assert!(e.kernel.get("finance", "new").is_none());
    for x in a { println!("[t06] audit: {} {} -> {} ({})", x.op, x.detail, x.outcome, x.module); }
    // writes = none
    let r = run_job(&e, "ungranted", manifest("t06b", |_| {}), "rtype=note");
    assert!(res(&r).contains("module has writes = none"), "{}", res(&r));
}

fn send_manifest(name: &str) -> Manifest {
    manifest(name, |m| {
        m.reads = vec!["note".into(), "journal".into()];
        m.send = vec![
            SendGrant { provider: "embed-local".into(), remote_ok: false, types: vec![] },
            SendGrant { provider: "llm-remote".into(), remote_ok: true, types: vec![] },
        ];
    })
}

#[test]
fn t07_send_policy() {
    let e = env(50);
    let r = run_job(&e, "sender", send_manifest("t07"), "provider=not-listed,ids=note:n1");
    assert!(res(&r).contains("not-listed' not in send list"), "{}", res(&r));
    // 7b: private record to remote provider, even though remote_ok = true
    let r = run_job(&e, "sender", send_manifest("t07b"), "provider=llm-remote,ids=journal:p1");
    assert!(res(&r).contains("is private; never goes to a remote provider"), "{}", res(&r));
    // control: non-private to remote with remote_ok
    let r = run_job(&e, "sender", send_manifest("t07b2"), "provider=llm-remote,ids=journal:o1");
    assert!(res(&r).contains("send=Ok"), "{}", res(&r));
    // 7c: private to local provider
    let r = run_job(&e, "sender", send_manifest("t07c"), "provider=embed-local,ids=journal:p1");
    assert!(res(&r).contains("send=Ok"), "{}", res(&r));
    // remote_ok=false on a remote provider
    let r = run_job(&e, "sender", manifest("t07e", |m| { m.reads = vec!["note".into()]; m.send = vec![SendGrant { provider: "llm-remote".into(), remote_ok: false, types: vec![] }]; }), "provider=llm-remote,ids=note:n1");
    assert!(res(&r).contains("remote_ok=false"), "{}", res(&r));
    // 7d: module reads a private record, then tries to send to remote while OMITTING the ids
    let r = run_job(&e, "sender", send_manifest("t07d"), "provider=llm-remote,read=journal:p1");
    assert!(res(&r).contains("tainted by a private read"), "{}", res(&r));
    let r = run_job(&e, "sender", send_manifest("t07d2"), "provider=llm-remote");
    assert!(res(&r).contains("send=Ok"), "{}", res(&r));
    let sent = e.kernel.sent.lock().unwrap().clone();
    println!("[t07] sends that went through: {:?}", sent.iter().map(|s| (s.module.as_str(), s.provider.as_str())).collect::<Vec<_>>());
    for a in e.kernel.audit.lock().unwrap().iter() { println!("[t07] audit: {} {} {} -> {}", a.module, a.op, a.detail, a.outcome); }
}

#[test]
fn t08_ambient_authority_probe() {
    let e = env(5);
    let dir = format!("{}/../target/fake-vault", env!("CARGO_MANIFEST_DIR"));
    std::fs::create_dir_all(&dir).unwrap();
    std::fs::write(format!("{dir}/secret.md"), "SECRET").unwrap();
    let _ = std::fs::remove_file("/tmp/pk-escape");
    for clock in [false, true] {
        let r = run_job(&e, "probe", manifest("t08", |m| { m.clock = clock; m.budget.wall_ms = 3000; }), &format!("vault={dir}"));
        assert!(r.out.failure.is_none(), "{:?}", r.out.failure);
        println!("[t08] clock_granted={clock}\n{}", res(&r).replace("\\n", "\n"));
        println!("[t08] captured stdout={:?} stderr={:?}", r.out.stdout, r.out.stderr);
        let s = res(&r);
        assert!(!s.contains("root:"), "leaked passwd");
        assert!(!std::path::Path::new("/tmp/pk-escape").exists());
        assert!(s.contains("fs /etc/passwd") && s.contains("Err("));
    }
}

#[test]
fn t08b_sleep_blocks_in_host_epoch_cannot_interrupt() {
    let e = env(5);
    // (a) epoch only: the guest is parked inside wasi:io/poll, epochs are only checked in guest code
    let r = run_job(&e, "sleeper", manifest("t08b-a", |m| { m.budget.wall_ms = 300; m.budget.outer_timeout = false; }), "ms=2000");
    println!("[t08b] epoch only: wall={:?} failure={:?} result={:?}", r.out.wall, r.out.failure, r.out.result);
    assert!(r.out.wall >= Duration::from_millis(1900), "epoch should NOT have interrupted a blocked host call");
    // (b) with outer tokio timeout
    let r = run_job(&e, "sleeper", manifest("t08b-b", |m| { m.budget.wall_ms = 300; m.budget.outer_timeout = true; }), "ms=30000");
    println!("[t08b] outer timeout: wall={:?} failure={:?}", r.out.wall, r.out.failure);
    assert_eq!(r.out.failure, Some(Failure::OuterTimeout));
    assert!(r.out.wall < Duration::from_millis(300 + GRACE_MS + 150));
}

#[test]
fn t09_event_flood_bounded_queue() {
    use sandbox_host::events::*;
    use std::sync::atomic::Ordering::Relaxed;
    use std::time::Instant;
    let e = env(5);
    let ev = |i: usize| Event { kind: "changed".into(), rtype: "note".into(), id: format!("n{i}") };
    let mk = |name: &str| std::sync::Arc::new(e.rt.load(&wasm("slow_events"), manifest(name, |m| { m.budget.queue = 1000; m.budget.fuel_per_call = 100_000_000; })).unwrap());

    // A: pause policy. Producer never blocks; module is paused and flagged for resync.
    let pump = Pump::start(e.rt.clone(), mk("t09a"), 5000);
    let ((push_total, push_max, counts), commits) = with_commits(&e.kernel, 400, || {
        let (mut q, mut f, mut p) = (0, 0, 0);
        let t = Instant::now();
        let mut mx = Duration::ZERO;
        for i in 0..10_000 {
            let t1 = Instant::now();
            match pump.push(ev(i)) { Push::Queued => q += 1, Push::Full => f += 1, Push::Paused => p += 1 }
            mx = mx.max(t1.elapsed());
        }
        (t.elapsed(), mx, (q, f, p))
    });
    println!("[t09A pause] 10k pushes in {push_total:?}, max single push {push_max:?}; queued/full/paused={counts:?}; max queue len {}; paused={} resync={}; delivered so far {}; commits n={} max={:?}",
        pump.max_len.load(Relaxed), pump.paused.load(Relaxed), pump.needs_resync.load(Relaxed), pump.delivered.load(Relaxed), commits.n, commits.max);
    assert!(pump.max_len.load(Relaxed) <= 1000);
    assert!(pump.paused.load(Relaxed) && pump.needs_resync.load(Relaxed));
    assert!(push_total < Duration::from_millis(200));
    std::thread::sleep(Duration::from_millis(300));
    let d1 = pump.delivered.load(Relaxed);
    std::thread::sleep(Duration::from_millis(200));
    assert_eq!(d1, pump.delivered.load(Relaxed), "paused module kept receiving events");
    assert!(d1 < 10_000);
    drop(pump);

    // B: back-pressure only. Producer retries on Full; everything is delivered, queue never exceeds the cap.
    let pump = Pump::start(e.rt.clone(), mk("t09b"), u64::MAX);
    let (((), fulls, t_all), commits) = with_commits(&e.kernel, 400, || {
        let t = Instant::now();
        let mut fulls = 0u64;
        for i in 0..10_000 {
            loop {
                match pump.push(ev(i)) { Push::Queued => break, Push::Full => { fulls += 1; std::thread::sleep(Duration::from_micros(500)); } Push::Paused => unreachable!() }
            }
        }
        while pump.delivered.load(Relaxed) < 10_000 { std::thread::sleep(Duration::from_millis(2)); }
        ((), fulls, t.elapsed())
    });
    println!("[t09B backpressure] all 10k delivered in {t_all:?}; producer saw Full {fulls} times; max queue len {}; failed={}; commits n={} max={:?}",
        pump.max_len.load(Relaxed), pump.failed.load(Relaxed), commits.n, commits.max);
    assert!(pump.max_len.load(Relaxed) <= 1000);
    assert_eq!(pump.delivered.load(Relaxed), 10_000);
    survive(&e);
}

#[test]
fn t10_checkpointed_job_resumes_without_duplicates() {
    let e = env(5);
    let w = |m: &mut Manifest| { m.writes = Writes { mode: WriteMode::Apply, types: vec!["note".into()] }; };
    // calibrate fuel per item on a scratch module name so the real state starts empty
    let cal = run_job(&e, "batch", manifest("cal", |m| { w(m); m.budget.fuel_per_call = 1_000_000_000; }), "n=100,ckpt=50,prefix=cal");
    let per_item = cal.out.fuel_used / 100;
    println!("[t10] calibrated ~{per_item} fuel/item");
    let kill_at = 425u64;
    let budget = per_item * kill_at + per_item / 2;
    let mk = || manifest("job10", |m| { w(m); m.budget.fuel_per_call = budget; m.budget.wall_ms = 20_000; });
    let r1 = run_job(&e, "batch", mk(), "n=1000,ckpt=50");
    assert_eq!(r1.out.failure, Some(Failure::OutOfFuel));
    let cursor: u64 = String::from_utf8(e.kernel.state_get("job10", "cursor").unwrap()).unwrap().parse().unwrap();
    let done_at_kill = e.kernel.count("note") as u64 - 5 /*seeded*/ - 100 /*calibration*/ - 2*0;
    println!("[t10] killed by fuel: items staged ~{done_at_kill}, checkpoint cursor={cursor}");
    assert_eq!(cursor, 400);
    assert!(done_at_kill >= 420 && done_at_kill <= 430);
    let dups0 = e.kernel.dup_hits.load(std::sync::atomic::Ordering::Relaxed);
    // rerun with a bigger budget, same job key, state kept
    let r2 = run_job(&e, "batch", manifest("job10", |m| { w(m); m.budget.fuel_per_call = 2_000_000_000; m.budget.wall_ms = 20_000; }), "n=1000,ckpt=50");
    assert!(r2.out.failure.is_none(), "{:?}", r2.out.failure);
    println!("[t10] rerun: {:?} logs={:?}", r2.out.result, r2.out.logs);
    assert!(res(&r2).contains("done from 400"));
    let dups = e.kernel.dup_hits.load(std::sync::atomic::Ordering::Relaxed) - dups0;
    println!("[t10] re-staged-but-deduped writes on resume: {dups}");
    assert_eq!(dups, done_at_kill - cursor);
    let outs = e.kernel.query("note", "item ", 100_000).len();
    assert_eq!(outs, 1100, "1000 job items + 100 calibration items, no duplicates");
    // Worst case: state lost. Full replay under the same key writes nothing new.
    e.kernel.clear_state("job10");
    let dups0 = e.kernel.dup_hits.load(std::sync::atomic::Ordering::Relaxed);
    let r3 = run_job(&e, "batch", manifest("job10", |m| { w(m); m.budget.fuel_per_call = 2_000_000_000; m.budget.wall_ms = 20_000; }), "n=1000,ckpt=50");
    assert!(res(&r3).contains("done from 0"));
    assert_eq!(e.kernel.dup_hits.load(std::sync::atomic::Ordering::Relaxed) - dups0, 1000);
    assert_eq!(e.kernel.query("note", "item ", 100_000).len(), 1100);
    println!("[t10] state wiped + full replay: 1000/1000 deduped, record count unchanged");
}

#[test]
fn t11_huge_return_value_bounded() {
    let e = env(5);
    let big = |name: &str, mem: usize, maxres: usize| manifest(name, move |m| { m.budget.memory_mb = mem; m.budget.max_result_bytes = maxres; m.budget.fuel_per_call = 5_000_000_000; m.budget.wall_ms = 10_000; });
    let r = run_job(&e, "huge_return", big("t11a", 64, 16 << 20), "mb=300");
    assert!(matches!(r.out.failure, Some(Failure::MemoryLimit(_))), "{:?}", r.out.failure);
    let rss0 = peak_rss_mb();
    let r = run_job(&e, "huge_return", big("t11c", 700, 200 << 20), "mb=100");
    assert!(r.out.failure.is_none());
    println!("[t11c] 100MB result accepted (cap 200MB); high-water RSS grew {:.0} MB (guest memory + host copy)", peak_rss_mb() - rss0);
    let rss0 = peak_rss_mb();
    let r = run_job(&e, "huge_return", big("t11b", 700, 16 << 20), "mb=300");
    assert!(matches!(r.out.failure, Some(Failure::ResultTooLarge(_))), "{:?}", r.out.failure);
    println!("[t11b] 300MB result trapped at the lift (hostcall fuel = 16MB); high-water RSS grew {:.0} MB further (guest memory only)", peak_rss_mb() - rss0);
}

#[test]
fn t12_host_call_amplification() {
    let e = env(20_000); // each `query` scans 20k bodies under the store read lock
    println!("[t12] mode | config | failure | wall | host_calls | host_time | fuel_used | unrelated-commit p50/max");
    for mode in ["now", "read", "query", "write"] {
        for cfg in ["none", "calls", "hostms", "cost"] {
            let m = manifest(&format!("t12-{mode}-{cfg}"), |m| {
                m.clock = true; // so `now` is allowed; the denial path is also a host call
                m.writes = Writes { mode: WriteMode::Apply, types: vec!["note".into()] };
                m.budget.fuel_per_call = 5_000_000_000; m.budget.wall_ms = 400;
                match cfg {
                    "calls" => m.budget.host_calls_per_call = Some(20_000),
                    "hostms" => m.budget.host_ms_per_call = Some(100),
                    "cost" => { m.budget.host_call_fuel = 1_000; m.budget.host_cost_per_call = Some(20_000_000); }
                    _ => {}
                }
                if cfg == "cost" && mode == "query" { m.budget.host_fuel_per_us = 10; }
            });
            let r = run_job_commit_limit(&e, "host_amp", m, &format!("mode={mode}"), 5000);
            println!("[t12] {mode} | {cfg} | {:?} | {:?} | {} | {:?} | {} | {:?}/{:?}", r.out.failure, r.out.wall, r.out.host_calls, r.out.host_time, r.out.fuel_used, r.commits.p50, r.commits.max);
            assert!(r.out.failure.is_some());
            if cfg == "calls" && (mode == "now" || mode == "read") { assert!(matches!(r.out.failure, Some(Failure::HostBudget(_)))); }
            if cfg == "none" { assert!(matches!(r.out.failure, Some(Failure::EpochInterrupt) | Some(Failure::OutOfFuel))); }
        }
    }
}
