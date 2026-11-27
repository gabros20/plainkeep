# Two real machines, offline edits, then convergence (core design M5 exit test)

Run 2026-11-26, between this Mac (Apple M3 Pro, Python 3.12) and the Mac mini (Intel i3, macOS 15.7.9, system Python 3.9.6),
over Tailscale SSH. Written up by the main session from the agent's findings; the agent's own write of this file was refused
by the harness.

## What is here

| File | What it does |
|---|---|
| `pksync.py` | A persistent replica CLI: Python 3.9, stdlib only. Commands: `init`, `scan`, `export --since`, `import`, `materialize`, `digest`, `vv`, `inspect`, `verify` |
| `pkedit.py` | Edits files the way an editor does |
| `run_scenarios.py` | The driver: deploys to `mini:~/pk-sync-test/` with rsync and runs every scenario |
| `vectors_check.py` | Runs the 24 codec vectors on each machine |
| `test_sync_bugs.py` | Failing repros for the bugs found in `proto/kernel/sync.py`: 4 expected failures |
| `sync_fixed.py` | `kernel/sync.py` with the fixes, about 25 lines of diff |
| `results/*.json` | Run output. The final run is `results/1126-195555.json` |

How `pksync` works:
- State is kept in `.pk/state.json` with a crash journal, under an flock.
- `scan` diffs each file against the text last materialised. It checks a stat cache first, then a raw hash, then the
  canonical parse.
- `import` validates the whole bundle (count and SHA-256 trailer) before touching anything.
- `materialize` writes with temp file, fsync and rename.

`proto/kernel` is untouched, and its 17 tests still pass. `codec.py` runs unchanged on Python 3.9. The mini's
`~/pk-sync-test/` is left in place (141 MB).

Rerun: `cd proto/sync2 && python3 run_scenarios.py` (about 7 minutes), `python3 run_scenarios.py 9 11` for chosen
scenarios, and `python3 -m unittest -v test_sync_bugs` for the repros.

## Scenarios: all pass

Replica A runs on this Mac, M on the mini, and C in a second local folder.

| # | Scenario | Checks |
|---|---|---|
| 1 | Disjoint edits, including the same filename with different ids | 5/5 |
| 2 | Same record, different keys | 4/4 |
| 3 | Same key edited concurrently (string, number, bool, list, removal vs edit) | 9/9 |
| 3b | The same, on the unchanged `sync.py` | crashes as predicted, 5/5 |
| 4 | Concurrent bodies give one conflict copy, with the same name and bytes on both machines; resolved by saving the copy | 8/8 |
| 5 | Edit vs delete: the edit wins | 5/5 |
| 6 | Append-only sections: union | 5/5 |
| 7 | Relay A↔M↔C; A and C never exchange | 6/6 |
| 8 | 8 bad bundles refused with state unchanged; kill -9 before persist, after join and mid-materialize | 17/17 |
| 9 | Restore from backup (below) | 9/9 |
| 10 | Clock skew of years in mtimes and header values | 5/5 |
| 11 | Random: 160 rounds in 3 runs | 21/21 |
| 12 | Cross-platform determinism | 8/8 |
| 13 | ssh killed mid-stream, in both directions | 6/6 |

- **Scenario 11:**
  - Operations: 149 new records, 418 sets, 51 unsets, 149 body edits, 166 appends, 69 deletes, 154 pulls.
  - Every replica's registers matched an independent oracle, so 0 writes were lost.
  - Conflicts left at the end: 10 key, 7 body.
- **Scenario 12:** all 24 vectors give identical hashes on ARM/3.12 (Unicode 15) and Intel/3.9 (Unicode 13). The codec does
  not normalise, so NFC and NFD titles hash differently, and identically on both machines.

**Scenario 9, restore from backup:**
- **With a fresh session on restart,** as the design says, it converged and nothing was lost. Edits M made after the backup
  came back from A. M's title edits from before and after the restore both survived as a key conflict.
- **Without a restart,** meaning the session and counter were restored with the vault:
  - When the reused dot hits the **same record and field**, `DotReused` is detected. Every import is refused until M restarts
    with a new session, and nothing is touched before that. After the restart it converges.
  - When the reused dot names a **different record**, A's version vector says the dot was already seen. `export --since`
    then omits M's new record, and three delta syncs never converge. This is **silent loss**. A full export heals it.

## Measurements over Tailscale

| | Time | Bundle | Gzipped |
|---|---|---|---|
| Initial sync, 1,000 records | 1.4 s | 832 KB | 110 KB |
| Initial sync, 10,000 records | 13.1 s | 8.4 MB | 1.09 MB |
| Incremental, 1 or 100 edits, 1,000 records | 0.6–1.0 s | about 1 KB per edit | |
| Incremental, 1 or 100 edits, 10,000 records | 4.5–7.6 s | about 1 KB per edit | |

Whole record states ship, at about 0.9 KB per edit, rather than per-dot deltas. The 10,000-record latency comes from loading
and saving the 15 MB JSON state on every command, not from the network: the ssh round trip is 36 ms. A real store removes it.

## Bugs found in `proto/kernel/sync.py`

1. **List-valued keys crash materialize.** `sorted(set(...))` raises `TypeError: unhashable list` for `tags: [a, b]`, even
   without concurrency. After a join the replica is stuck.
   Fix: `uniq()` orders values by `vkey`, the canonical rendering, then code points, which is the order the spec gives.
2. **Concurrent values of mixed types crash.** `true` vs `"yes"`: bool, str and None do not compare.
   Fix: the same `vkey`.
3. **A delete mints no dot,** so no version-vector delta can carry it. The in-memory tests shipped whole states and missed it.
   Fix: `delete` adds a new dot to the record's context.
4. **Conflict-copy names are not cut to 80 characters** (§18).
   Fix: `conflict_name()`.
5. **Spec mismatches, not fixed in `sync_fixed.py`:**
   - Copies reuse the main record's `id` and have no `conflict_of`. `pksync` adds a derived id and `conflict_of` when it
     renders them.
   - The body winner is ordered by the 8-character hash, not as the spec says.

**Follow-up (main session):** fixes 1 to 4 and both spec mismatches in item 5 are now in `proto/kernel/sync.py`:
- conflict copies carry `conflict_of` and the derived id `<id>--<hash8>`;
- the body winner is the greatest full SHA-256.

Three regression tests were added to `proto/kernel/test_kernel.py`, which now runs 20 tests, all passing.
`proto/sync2/sync.py` stays a copy of the old module, so `test_sync_bugs.py` still shows the original failures.

## Against Format 0.3 §18 and core §7

**Confirmed across ARM/3.12 and Intel/3.9:**
- per-key and body registers;
- grow-only sections;
- enable-wins existence;
- a winner that is a pure function of state;
- byte-identical conflict copies;
- no clock read in the merge;
- 0 lost writes against an independent oracle.

**Contradicted or incomplete:**
- The value ordering in §18 cannot run on `sync.py` as written (bugs 1 and 2).
- A delete needs its own dot; otherwise version vectors cannot see it.
- A version vector must be a set of ranges per session, not a per-session maximum, because each record's context holds only
  that record's dots.
- "Fresh session" must mean an id drawn from randomness, never from anything inside the restorable vault.
- `DotReused` alone is not enough: a reused session can lose data silently. Every sync must end with a digest compare,
  falling back to a full-state exchange on mismatch.
- The format must say names are NFC. On APFS an NFD file and its NFC name are one file, and treating them as two deleted a
  record's own file.
- Materialize needs a crash journal. Without one, a crash between writing a file and recording it makes the next scan
  silently resolve a conflict.

## Not verified

- Binary and twin files. `pksync` has no owned-file path, so the §18 rule "an owned file behaves like a body" is untested.
- Continuous online editing on both sides (only discrete sync points were run).
- More than 10,000 records, and per-dot deltas.
- A real store in place of the JSON state.
- Subfolders, id edits, and case-sensitive filesystems.
- Unicode versions other than 13 and 15.
- Network faults other than a killed ssh client.
- Real clock skew (simulated through mtimes and header values).
- A stat-cache scan missing an edit that keeps both mtime and size.
