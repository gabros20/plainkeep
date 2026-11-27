# Module sandbox prototype (core design §6.5, build-plan M7)

Rerun everything with one command: `proto/sandbox/run.sh` (build fixtures to wasm32-wasip2, 15 limit tests on the
on-demand allocator, the same 15 on the pooling allocator, then benchmarks). `run.sh tests` / `run.sh bench` run halves.
Stack: wasmtime 51.0.0 + wasmtime-wasi 51 (p2, async linker), wit-bindgen 0.63, Rust 1.100. Prototype only; nothing
outside `proto/sandbox/` touched, `target/` git-ignored.

## What is here
- `wit/module.wit`: world `module`. Imports `read`, `query`, `stage-write(idempotency-key, changes)`, `send(provider, payload, record-refs)`,
  `state-get/put`, `log`, `now`. Exports `run-job(job-id, idempotency-key, input) -> result<string,string>` and `on-event`.
  Every host error is a typed `host-error` variant (denied / not-found / invalid / budget / conflict / internal).
- `host/src/manifest.rs`: TOML manifest (reads, writes none|propose|apply per type, `[[send]] {provider, remote_ok, types}`, clock,
  budgets: fuel, wall_ms, memory_mb, queue, plus proposed host_calls / host_ms / host_cost budgets).
- `host/src/kernel.rs`: fake kernel. RwLock store, writer lease (mutex, 200 us simulated fsync under the lease), audit log, idempotency
  table, durable module state, local and remote providers, `sensitivity: private` records.
- `host/src/runtime.rs`: engine (fuel, epoch ticker thread at 10 ms, `max_wasm_stack` 512 KiB, optional pooling allocator),
  `ResourceLimiter` (memory, tables 100k, instances 8), `set_hostcall_fuel`, WASI with no preopens / env / args / sockets and captured
  stdout+stderr, virtual clocks, `call_hook` host metering, outer tokio timeout.
- `host/src/events.rs`: bounded event pump, non-blocking push, pause-after-N-overflows, resync flag.
- `guests/src/bin/*.rs`: 15 fixture components (Rust, wit-bindgen). `host/tests/limits.rs`: tests. `host/src/bin/bench.rs`: measurements.

Every test goes through one helper that (a) runs an unrelated commit loop on another thread for the whole misbehaviour and requires
>= 3 commits to complete with bounded latency, and (b) afterwards runs a benign module on the same runtime to show the host survived.
That is the M7 exit test shape. All pass on both allocators.

## Test results (evidence from the on-demand run; the pooling run is the same)
| # | Behaviour | Result | Evidence |
|---|---|---|---|
| 1 | Infinite loop | PASS, `Trap::OutOfFuel` | fuel_used = 20,000,000 (the budget), 1.0 ms wall |
| 2 | Long compute, fuel u64::MAX/2, wall 200 ms | PASS, `Trap::Interrupt` (epoch) | stopped at 240 ms (deadline = ceil(200/10)+1 ticks, plus load jitter) |
| 3a | Memory bomb, Vec growth, 64 MiB cap | PASS | limiter refuses growth to 64.1 MB, Rust allocator aborts -> `unreachable` trap, classified `MemoryLimit`; peak 63 MB; RSS +62 MB |
| 3b | raw `memory.grow` | PASS | guest sees `-1`, returns `Err("memory.grow refused after 62 MiB")` |
| 3c | `trap_on_grow_failure` | PASS | direct host trap, classified `MemoryLimit` |
| 4 | Deep recursion | PASS, `Trap::StackOverflow` | 354k fuel, 0.3 ms |
| 5 | Panic | PASS, `unreachable` trap | stderr captured: `panicked at ... boom: 0` |
| 6 | Ungranted read + write | PASS | both `HostError::Denied(..)`; 2 audit rows `read finance/x1 -> denied`, `write finance/new -> denied`; nothing written. `writes = none` also denied |
| 7 | Send to unlisted provider | PASS | `Denied("provider 'not-listed' not in send list")` |
| 7b | Private record to remote (even with remote_ok = true) | PASS | `Denied("record journal/p1 is private; never goes to a remote provider")`; control with non-private record: Ok |
| 7c | Private record to local provider | PASS | `Ok(())`, recorded in `kernel.sent` |
| 7d | (extra) read private, then send to remote while omitting ids | PASS only because of call-level taint | `Denied("call is tainted by a private read")`. Without taint, the declared-ids check is trivially bypassed |
| 8 | Ambient authority (below) | PASS | all fail or virtualised |
| 8b | (extra) `thread::sleep(2s)`, wall 300 ms | **epoch alone FAILS to bound it**; outer timeout PASSES | epoch-only: returned after 2.003 s (trap only fires when guest resumes). With outer tokio timeout (wall + 250 ms grace): `OuterTimeout` at 553 ms |
| 9 | 10k events into a slow module, queue 1000 | PASS | A (pause after 5000 overflows): 10k pushes in 1.2 ms, worst push 21 us, max queue len 1000, 1011 queued / 4999 Full / 3990 Paused, module paused + `needs_resync`, delivery stopped. B (producer retries on Full): all 10k delivered in ~435 ms, max queue 1000, producer saw Full ~615 times. Commit thread unaffected (max 0.22 ms in A, 0.25 ms in B) |
| 10 | 1000-item job, checkpoint every 50, budget kill | PASS | killed at ~424 items, cursor = 400. Rerun: `resuming at 400`, 24 re-staged writes deduped by key, final 1000 distinct records. State wiped + full replay under the same key: 1000/1000 deduped, 0 new records |
| 11 | Huge return value | PASS, bounded | 64 MiB cap: guest cannot build 300 MB (`MemoryLimit`). 700 MiB cap + 16 MiB result cap: 300 MB return traps at the lift with `HostcallFuelExhausted` before the host copies it. 100 MB under a 200 MB cap is accepted (RSS +154 MB: guest memory + host copy) |
| 12 | Host-call amplification | PASS with the proposed fix; see below | table below |

### Test 8: exactly what the guest sees (no clock grant; clock grant differs only on the last rows)
```
fs /etc/passwd         Err(NotFound "No such file or directory")     (no preopens: even "/" does not exist)
fs read_dir /          Err(NotFound)          fs read_dir <vault>   Err(NotFound)       fs write /tmp/x   Err(NotFound), file not created
fs cwd                 Ok("/")                env HOME  Err(NotPresent)   env count 0     args []
tcp connect / tcp bind / udp bind   Err(PermissionDenied)           dns lookup  Err("failed to lookup address information")
process spawn          Err(Unsupported)
SystemTime::now        Ok(0ns)  [virtual: frozen at 1970]   | clock granted: Ok(1795718746s) real
Instant b-a            1us      [virtual: logical +1us per read] | granted: 792 ns; 2M-iteration loop measured 3.65 ms (real)
host now()             Err(Denied("clock not granted"))   | granted: Ok(unix ms)
HashMap (random)       works    (WASI random is the host OS RNG; left on because Rust std needs it)
stdout/stderr          captured into 64 KiB MemoryOutputPipes, not inherited
```
Decision for the WASI clock policy: **virtualise, do not deny**. Rust std components import `wasi:clocks`; denying fails instantiation.
Default: wall clock frozen at 0, monotonic clock logical (+1 us per read, so spin-waits terminate and leak no time). `clock = true` in the
manifest gives real WASI clocks and `now()` together. Caveat: `subscribe-duration` (sleep) ignores the virtual clock and uses real tokio
time inside the host, hence test 8b.

### Test 12: tight loop of host calls (fuel 5e9 so fuel cannot win; wall 400 ms; 20k-note store; `query` scans it per call)
| mode | no host budget | calls <= 20k | host time <= 100 ms | cost units <= 20M |
|---|---|---|---|---|
| now (1.3M calls/0.35 s) | epoch at 481 ms, 4.7M calls | budget at 2.2 ms | 139 ms | 2.2 ms |
| read | epoch 475 ms, 0.9M calls | 10 ms | 119 ms | 10 ms |
| query (~190 us/call host work, ~100 fuel/call) | epoch 494 ms | epoch (never reached 20k) | **100 ms** | epoch |
| write apply (~190 us/call under the lease) | epoch 487 ms | epoch | **100 ms** | epoch |

- Fuel does not see host time. Cheap host calls are caught by fuel when guest work per call is high (earlier run at 20M fuel stopped
  `read` after 14k calls), but `query`/`write` burn ~190 us of host time per ~100 fuel, so only epoch (<= 1 host call late) or a host-time budget stops them.
- **Fix proposed and implemented:** meter in `Store::call_hook` (`CallingHost` / `ReturningFromHost`). It sees every import including WASI, so it
  counts calls and sums host wall time per guest call. Budgets: `host_calls_per_call` (kills cheap spam in 2 ms), `host_ms_per_call`
  (kills slow calls, here at 100 ms vs 480 ms for epoch). wasmtime 51's `StoreHookState` is read-only (no `set_fuel`) and bindgen host fns get
  no store, so host time **cannot be charged into fuel**; the parallel counter is the workaround.
- Cost to the kernel while a module spams the host: idle commit latency is ~0.2 ms. During a `read`/`now` spam: unchanged (max 0.22 ms).
  During a `query` spam: unrelated commit p50 3-13 ms, max 46-159 ms (the loop holds the store read lock nearly continuously). During a
  `stage-write(apply)` spam: p50 0.4-19 ms, max 22-79 ms (the writer lease is held by the module's own commits). Commits always completed;
  they were slowed 100-700x at worst. Not starved, but not "never blocks" either.

## Measurements (release build, shared M3 Pro, **load average 27-50** during runs; medians, with min where noise matters)
| What | Result | Conditions |
|---|---|---|
| Component compile (Cranelift) | noop 85 KB wasm: 14 ms (min 12). tagger 110 KB: 16.5 ms (min 14.9). probe 252 KB (pulls in fs/net/clock WASI): 31.7 ms | 11 runs, `Component::new`; an earlier run at load 50 showed 24-52 ms |
| `serialize` | 146-390 us (339-914 KB cwasm) | |
| `Component::deserialize` bytes / file | 94-237 us / 91-213 us | `unsafe`; cwasm must only come from the engine's own cache |
| Instantiate, on-demand | 13.0 us (Store + WASI ctx + instantiate), +3 us for first noop call | 300 runs, `tagger` |
| Instantiate, pooling | 8.8 us, first call total 11.5 us | pool sized 32 slots, 1 GiB max memory |
| Host->guest per call (`run-job` / `on-event` noop) | 0.9 us / 0.9 us | 10 batches x 5000 calls, persistent store; hook on or off, async path |
| Guest->host per call (`now()`) | 74 ns (hook off), 106 ns (hook on) | 500k calls per run, min of 7 ~ median |
| Fuel / epoch on a tight 3-instr compute loop (100M iters, ~140 ms, thread CPU time, 15 interleaved rounds) | neither 139.9 ms; fuel +4.5%; epoch only +26%; fuel+epoch +1.6% | worst case (loop back-edge checks dominate). Epoch-only being slower than fuel+epoch reproduced across two runs, so it looks like codegen layout rather than noise; treat as "0-25% on pathological loops". Not resolved under this load |
| Tagger, 10k notes: `query` + 10k `read` + tag proposals in batches of 100 | propose: 16.6 ms = ~600k records/s (1.7 us/record, 10,105 host calls). apply (each batch takes the lease, 200 us simulated): 39.5 ms = ~250k records/s | median of 5, CPU time; hook on. Hook cost is ~10-15% of this loop |
| Per-record `on-event` for an index hook | 0.9 us per event, so a 10k-note reindex is ~9 ms of call overhead | module work not included |

Per-record module calls are viable for indexing hooks by a wide margin: the sandbox boundary costs ~1 us per call and ~100 ns per host import.
The real cost will be what the module does and what the kernel does per `read` (here an in-memory map).

## Verdict on each design claim
| Claim (§6) | Verdict |
|---|---|
| WebAssembly components under wasmtime run third-party modules | **Holds.** Rust/wit-bindgen components load, link and run; 85-250 KB; compile ~15-30 ms, one-time and cacheable |
| Fuel bounds CPU | **Holds for guest code** (exact: 20,000,000 of 20,000,000). **Needs changing**: fuel cannot see host time, so add per-call host-call/host-time budgets (call_hook) |
| Epoch interruption bounds wall time | **Holds for guest code** (deadline + ~1-4 ticks). **Wrong for blocked host calls**: a guest sleeping in `wasi:io/poll` ran 2.0 s past a 300 ms deadline; the trap only fires on resume. Needs an outer timeout around the async call (works: 553 ms) |
| Memory is capped | **Holds** (limiter + pool max). Failure surfaces as abort-trap or `-1` or explicit trap, all classifiable. Add: `set_hostcall_fuel` caps bytes crossing in either direction per call, including the return value (default 128 MiB; set it to the manifest cap) |
| Event queues bounded, back-pressure, pause | **Holds.** Producer never blocks (21 us worst push). Needs changing in the doc: a paused module has dropped events, so resume must mean "rebuild from index" (`needs_resync`) |
| Capabilities are host functions granted by the manifest | **Holds** for read/write/send/clock: typed errors, audit rows, no ambient authority (no fs, env, net, process). **Needs changing** for `private`: ids declared by the module are not verifiable, so the rule needs host-side taint (implemented per call, also stamps writes `private`). Gap: taint is not carried across calls through `state-put` or through a written record read later; see recommendation |
| `remote_ok` / private never goes remote | **Holds** with taint; 7b/7c/7d pass |
| Jobs bounded, cancellable, resumable, idempotent | **Bounded, resumable, idempotent: hold** (test 10). **Cancellable: not tested separately** (budget kill exercised the same path; explicit cancel = drop the future from a select, untested) |
| "Commit completes while a module misbehaves" | **Holds** (all 15 tests, both allocators). Caveat: lease and RwLock contention can slow commits 100x while a module spams `stage-write` or `query` |

Recommendations to fold into the design:
1. Per-module, per-call budgets: fuel, wall (epoch **and** outer timeout), memory, host calls, host time, hostcall bytes. Meter host time in `call_hook`.
2. Make privacy structural, not declarative: a module that holds any `remote_ok` send grant gets `read` of private records denied (or private bodies redacted),
   regardless of declared ids. Keep the taint as defence in depth. Otherwise laundering via state or a written record defeats it.
3. Commit fairness: `stage-write` should enqueue a changeset for the kernel's own committer instead of the module's thread taking the lease; add a per-module commit rate limit.
   `query` must be bounded (result cap, scan budget, snapshot read) so it cannot hold the store lock.
4. Host functions must themselves be bounded or async-yielding. A synchronous host fn that blocks also blocks the tokio timeout. Every kernel import needs a cost ceiling.
5. Idempotency table needs retention/GC and dedupe-before-conflict ordering (as implemented), keyed by module + key + change index.
6. WASI policy: no preopens, no env/args, no sockets (defaults), virtual clocks unless `clock` granted, captured stdio, WASI random left real.

## M7 estimate
The prototype (ABI, host, 15 fixtures, tests, bench) took about one working day, against a loaded machine. The sandbox mechanisms are not where the risk is.
The 4-6 week estimate holds; I would plan about 4 for: kernel integration (real commit path, committer queue, taint/redaction, audit table, jobs table with cancel/resume),
ABI versioning (`kernel_api`) and WIT stabilisation (record types beyond strings, bulk/streaming reads for `part_readers`), manifest approval UX and per-update re-approval,
module packaging, signing and a precompiled-component cache, per-module worker scheduling, and first-party modules behind the same grants.
Keep the extra two weeks as buffer for WIT/ABI churn and Linux/Windows behaviour. The wasmtime risk is retired.

## Unverified
- Linux and Windows (macOS only): epoch/ticker timing, pooling reservations, mmap'd cwasm loading.
- Explicit job cancellation, many concurrent modules/stores, long-running sessions (leak, fragmentation).
- A synchronous host function that blocks for seconds (we only blocked inside WASI poll). It would also stall the tokio timeout; needs a deliberate test.
- Fuel and epoch overhead on realistic (non-tight-loop) guests; the numbers here are under load 27-50, so compile/instantiate timings are upper bounds.
- Real kernel semantics: SQLite-backed state with fsync, real commit protocol, durable idempotency table, crash recovery mid-job.
- Taint across calls (state, written records); `state-put` quota is a single constant (4 MiB), not exercised.
- Supply chain: component signing, `Component::deserialize` trust boundary, wasmtime upgrade cadence (the API moved several times: `async_support` is now a no-op, `StoreHookState` is read-only).
- WASI p1 (core module) third-party modules; only p2 components were tried.
