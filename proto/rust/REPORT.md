# Rust prototype: codec, kernel and speed (core design M0, M1, M4)

Run 2026-11-26 on an Apple M3 Pro (11 cores) with rustc 1.100.0. The main session wrote this report from the agent's
findings, because the harness refused the agent's own write of this file.

- Full benchmark tables: `results/bench-20261126-202603.md`; raw data in the matching `.json`.
- Corpora are generated into the scratchpad (`bench-final/`, `pk-diff2/`) and are not kept in the repo.

## What is here

| Crate | Contents |
|---|---|
| `pkf-codec` | An exact port of `proto/kernel/codec.py`: error kinds and exact decimals. Its binaries are `pkf-diff` (the differential runner) and `unicode-sweep` |
| `pk-kernel` | See below |
| `pk-bench` | Corpus generators (10k notes, the 20k posts from `proto/storage/bench.py`, 100k table rows) and every benchmark |
| `pkf-wasm` | The codec built for WebAssembly, run under node |
| `pkf-py` | A PyO3 binding of the codec |
| `diff/` | `gen_cases.py`, the corpus generator using the Python reference; `js_vs_py.mjs`; `unicode_sweep.py`; `make_new_vectors.py` |

`pk-kernel` contains:
- a FileStore with a parallel scan (rayon);
- a TableStore with the same schema as `kernel.py`;
- an index in `.pk/index.sqlite`: records, links, backlinks, unresolved links, tags, properties and FTS5;
- the commit protocol, with the same `PK_CRASH_AT` points.

Rerun everything from `proto/rust/`:
- `cargo test --release`
- `./diff/run_diff.sh`
- `./bench.sh` (add `--long` for the full-flush relocation)
- `./pkf-wasm/build.sh`
- `pkf-py/test_binding.py`

## Codec (M0)

**Before the change**, against PKF 0.3 behaviour:
- All 24 vectors passed.
- Rust and Python had 0 disagreements over 160,000 generated documents and 30,000 row-form inputs. They agreed on
  accept/reject, error kind, canonical bytes, hash, revision and row JSON.
- Deliberately injected bugs made the harness fail, which shows it can catch them.

**The finding.** On the same corpus, the JavaScript port disagreed with Python on 9,137 of 146,885 documents, none
of them in the 24 vectors. The causes:
- Unicode whitespace;
- `\d` matching non-ASCII digits;
- `re.I` folding;
- lone CR.

Python also had two bugs:
- an `IndexError` on a list item ending in a backslash;
- it accepted a `"\ud800"` lone surrogate escape.

**PKF 0.4 §6.1 character rules,** applied to all three codecs:
- whitespace is space and tab only;
- digits are ASCII;
- case is ASCII;
- a raw control character in a header line is an error;
- a lone surrogate is an error;
- one leading BOM is removed;
- DEL is escaped in the canonical form;
- the slug in the revision is lowercased ASCII-only.

**After the change:**
- All 34 vectors pass (the old 24 unchanged, plus 10 new) in Python, JavaScript, Rust and the WebAssembly build.
- On a fresh corpus (seed 42), Rust against Python had **0 disagreements** over 160,000 documents (70,508 accepted,
  89,492 rejected) and 30,000 row forms. That includes 8,716 control-character and 156 lone-surrogate rejections.
- The WebAssembly build had 0 disagreements over 160,000 documents. The PyO3 build had 0 over 160,000. The JavaScript
  port had 0 over 147,038 valid-UTF-8 documents.
- A sweep of all 1,112,064 Unicode code points found 0 differences in whitespace, digits, lowercasing and folding.
- The WebAssembly build is 70,265 bytes (28,920 gzipped) and runs at about 125 MB/s under node. The PyO3 build runs
  at 367 MB/s, against 58 MB/s for the Python codec.

## Crash tests (13 pass)

**Kill points:**
- A real process is killed at `after-intent`, `after-table` and `after-file-1` of a mixed commit.
- It is killed at all 6 points of relocation, in both directions.

After each kill, recovery runs twice, and these invariants hold:
- all or nothing;
- no duplicates;
- the second recovery is a no-op;
- hashes are unchanged.

**Races:** in both the editor race and the SQL-tool race, both versions are kept.

**Across implementations:**
- A commit killed in Python recovers in Rust, and the reverse.
- Relocation gives identical snapshots in both.

## Benchmarks

Medians of 5 fresh-process runs. The machine's load average had a median of 4.5 and a maximum of 7.7 on 11 cores,
shared with other jobs, so the numbers are upper bounds.

| Measure (10k notes, 40 MB) | Target (§4.7 r3) | Result | Verdict |
|---|---|---|---|
| First index | < 2 s | 1,308 ms (scan+hash 118, SQLite+FTS5 load 1,180); 209 MB peak | PASS |
| Warm start (open, reconcile, first query) | — | 42 ms | — |
| One update, commit without flush, or with plain `fsync` | p95 < 10 ms | 2.7 ms, 2.8 ms | PASS |
| One update, commit with one `F_FULLFSYNC` (the intent) | p95 < 10 ms | 10.1 ms | borderline |
| One update, `F_FULLFSYNC` at every step | p95 < 10 ms | 20.1 ms | FAIL |
| Reindex one file after an outside save | p95 < 10 ms | 2.1 ms | PASS |
| Search, FTS5 (terms, prefixes, phrases, AND/OR, tag+text) | p95 < 50 ms | 6.0 ms (prefix 11.9, phrase 8.3) | PASS |
| Search, 100k rows | p95 < 50 ms | 5.2 ms | PASS |

**Larger collections:**
- 20,000 posts index in 679 ms (175 MB peak).
- 100,000 table rows index in 1,962 ms (502 MB peak); a warm open with reconcile takes 1,956 ms.

**Relocation** of 20,000 records, files → table → files, with every hash verified:

| Flushing | Files → table | Table → files |
|---|---|---|
| None | 9.1 s | 5.6 s |
| Plain `fsync` | 8.5 s | 6.3 s |
| One flush plus barriers | 8.3 s | 5.9 s |
| Full flush at every step | 8.6 s | **137.5 s** |

**Commits,** p50 / p95 in ms, with throughput for 1,000-record changesets:

| Durability | Single file | Single row | File + row | 1,000 files | 1,000 rows | 1,000 mixed |
|---|---|---|---|---|---|---|
| None | 0.45 / 0.56 | 0.33 / 1.25 | 0.65 / 0.81 | 383 ms | 179 ms | 277 ms |
| fsync | 0.54 / 0.64 | 0.42 / 1.32 | 0.77 / 0.92 | 414 ms | 183 ms | 289 ms |
| One full flush | 3.9 / 6.2 | 6.7 / 10.4 | 7.2 / 10.8 | 517 ms | 224 ms | 347 ms |
| Full flush on every step | 13.3 / 17.5 | 10.2 / 13.6 | 15.7 / 19.9 | 6,293 ms | 215 ms | 3,400 ms |

**Python against Rust:**
- The codec is 5.7–8.6× faster: parse 180 → 1,546 MB/s; parse and canonical 87 → 594 MB/s; with the revision
  82 → 472 MB/s.
- Scan and hash are 11.6× faster on 10k notes (1,375 → 118 ms) and 20× faster on 20k posts (4,698 → 235 ms).
- Relocation is only about 2× faster, because it is I/O-bound.
- The 2,554× single-commit ratio is mostly because `kernel.py` re-scans every file on each commit.

## fsync on macOS

- Rust's `File::sync_all` and `sync_data` both issue `F_FULLFSYNC`, at about 3.0 ms each.
- Python's `os.fsync` takes 0.03 ms and does not flush the drive cache. So the Python prototype's commits were never
  power-loss durable.
- `F_BARRIERFSYNC` takes 0.3 ms and only orders writes.
- SQLite in WAL mode with `synchronous=FULL` commits in 0.07 ms with `fullfsync` off and 3.0 ms with it on. The
  rollback journal with `fullfsync` takes 9.9 ms.

Conclusion: flush the intent once, order everything else with barriers, and flush a bulk changeset once at the end.

## What this says about the design

- **§4.7 targets.**
  - First index under 2 s holds.
  - Search under 50 ms is about 8× too loose; 10–15 ms is realistic.
  - "One update under 10 ms" needs splitting by path:
    - reindex after a watcher event: under 5 ms;
    - a durable engine commit on macOS: under 15 ms.
- **§14 estimates.**
  - M0 is closer to 1 week. Its exit test should be "agree on a generated corpus", not only the vectors.
  - M1's 10k-note benchmark is already met; what remains is contract validation, the CLI, the watcher and
    platform locks.
  - M4 is feasible. Watch the 502 MB peak and the 2 s reconcile at 100k rows, and group flushes for bulk moves.
- **Policy question.** `kernel.py` reports duplicate basenames as `duplicate-slug` errors (161 in the corpus), while
  the index treats them as ambiguous links. PKF 0.4 settles it: in a non-conformant vault, a duplicate name resolves
  as Obsidian resolves it and is reported as `ambiguous-name`.

## Not verified

- Behaviour on real power loss; only the cost of flushing was measured.
- The one-flush policy and grouped flushes as the commit path's default; they were measured as benchmark modes.
- A truly cold disk cache (which needs `purge`).
- Real vaults; the corpora are synthetic.
- SQLite and FTS5 inside Obsidian's WebAssembly; only the codec ran in WebAssembly.
- More than two concurrent writers.
- FSEvents watcher behaviour.
- File systems other than macOS's.
