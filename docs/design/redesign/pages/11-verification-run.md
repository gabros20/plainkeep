---
doc: page-11
title: "Page 11 · Verification run"
kind: test
status: record
folded_into: [pkf-0.4, core-r4]
date: 2026-11-26
page: https://claude.ai/artifact/Fjr7WHHfHXTbskYbdJTZN7
---
# Page 11 · Verification run

**Status:** record, folded into [PKF 0.4](../spec/pkf-0.4.md) and [Core r4](../engine/core-r4.md) · **Date:** 26 Nov 2026

**See also:** [this page as a page](https://claude.ai/artifact/Fjr7WHHfHXTbskYbdJTZN7) · [PKF 0.3](../spec/pkf-0.3.md) · [Core r3](../engine/core-r3.md)

Core r3 and PKF 0.3 listed seven things as unverified. Each
one was built and run, or researched from primary sources. Seven agents ran in parallel, and the
main session checked their results. The findings changed the design, and the changes are in
[PKF 0.4](../spec/pkf-0.4.md) and [plainkeep-core r4](../engine/core-r4.md).
The previous versions are kept.

| Item | What was done | Where | Verdict |
|---|---|---|---|
| SQLite inside the Obsidian plugin on iOS | Research: Apple, WebKit, sqlite.org, Capacitor source, the Obsidian API, existing plugins | `scratchpad/research/` (summarised below) | Works read-only in memory; writing back is unsafe; write segments instead |
| Real Obsidian: Bases, Canvas backlinks, Excalidraw saves | The app driven through computer use and its CLI, with a test vault and an oracle plugin | `proto/obsidian/` | 13 differences, each now a spec rule |
| Rust speed | Codec, stores, index, commit protocol and benchmarks in Rust | `proto/rust/` | Every §4.7 target met; targets tightened and split by path; durability costs measured |
| Two physical machines syncing offline | This Mac and the Mac mini over Tailscale SSH | `proto/sync2/` | 13 scenarios pass; 4 bugs fixed; one silent-loss path closed |
| Real OCR and speech extraction | 34 fixtures with ground truth; Vision, tesseract, qwen3-vl, whisper, Apple speech, gemma4 | `proto/extract/` | Defaults chosen; never seal derived text |
| Module sandbox limits | wasmtime 51 components, 15 adversarial fixture modules | `proto/sandbox/` | All stopped while commits complete; 4 design fixes |
| (found on the way) Codec agreement | A 190,000-input differential corpus across Python, JavaScript and Rust | `proto/rust/diff/` | The Python and JavaScript codecs disagreed on 6%; character rules fixed it |

## 1. SQLite in the Obsidian plugin on iOS

**Runtime.** Obsidian mobile runs plugins as JavaScript in a WKWebView, through Capacitor. Node and
Electron APIs are absent (docs.obsidian.md, "Mobile development").
- WebAssembly works there. Plugins already ship sql.js and wa-sqlite on iOS (SQLSeal).
- The WebAssembly must be inlined in `main.js`, because `fetch` of a file in the plugin folder
  fails on iOS (forum 92393).

**Can a plugin use SQL? Yes, on a copy in memory.** sql.js or wa-sqlite give full SQL, FTS5
included, on a database loaded whole with `adapter.readBinary`.
- SQLite's "opfs" VFS needs SharedArrayBuffer, so cross-origin isolation headers an app cannot set.
- "opfs-sahpool" and wa-sqlite's IndexedDB VFS work without those headers. They keep the database
  inside browser storage, not as a vault file.
- WebKit calls that storage "best-effort", meaning it "can be evicted" (webkit.org/blog/14403).

**Can it write the file back safely? No.**
- Capacitor's `writeFile` truncates and writes.
- Its `rename` over an existing file is delete-then-move. Apple's `moveItem` refuses an existing
  destination.
- Apple gives an app about five seconds after it is backgrounded, then suspends it, and may kill it
  ("Extending your app's background execution time").
- iOS aborts IndexedDB transactions in flight on suspend (Self-hosted LiveSync #1366, November
  2026).
- Obsidian has no pause or resume event, and `onunload` may never run.

**What Apple allows.**
- App Review Guideline 2.5.2 forbids downloading code that changes an app's features. JavaScript
  run by WebKit inside the app is the accepted exception; it is how Obsidian plugins exist at all.
- 4.7.2 forbids exposing native APIs to such code without permission. That is Obsidian's concern,
  not a plugin's.
- Nothing forbids a plugin that bundles WebAssembly.
- A plugin cannot add native code, so iOS's own libsqlite3 is out of reach.

**Sync services.**
- Obsidian Sync skips dot-folders, syncs other file types only with "Sync all other types", and
  resolves non-Markdown conflicts as "last modified wins".
- SQLite's own docs say copying a database without its journal, or separating it from its `-wal`,
  corrupts it.

**Bases.** `registerBasesView` (since 1.10) renders rows that are files (`BasesEntry.file: TFile`).
There is no data-source API, so database rows can never appear in Bases.

**Design result.** On a phone the plugin reads `vault.sqlite` into memory and writes changes only as
new, self-checking segment files in `_sync/`. Every other copy applies them. `vault.sqlite` is
never synced as a file. See PKF 0.4 §18 and core r4 §4.2 and §8.

**Measured on a real iPhone** afterwards (`proto/ios-probe/`). The setup: an iPhone 13 mini, iOS 26.6.2,
Obsidian 1.15.1, a test vault "On My iPhone", and JavaScript run over USB through the Web Inspector protocol.

| Check | Result |
|---|---|
| A 26 MB `vault.sqlite` through `writeBinary` | 287 ms |
| The same file through `readBinary` | 21 ms, then opened in sql.js in 2 ms; bytes identical |
| sql.js | Starts in 26 ms. **No FTS5** in its default build |
| OPFS | **Works**, including `createSyncAccessHandle` in a worker. Not persisted; 10 GB quota |
| SharedArrayBuffer | Absent |
| `rename` onto an existing file | Refused |
| `copy` onto an existing file | **Overwrites silently** |
| Force-quit during the writes | `writeBinary` left a **torn file** (4 of 8 MB). The swap protocol and the segment files stayed complete |
| 52 s in the background | Timers stopped. IndexedDB survived (1,717 of 1,717 writes) |

The design rule, never rewrite `vault.sqlite` in place on a phone, is now measured as well as reasoned.

## 2. Real Obsidian 1.14.4

The test vault and oracle plugin were run in an isolated profile. The user's own Obsidian
configuration was not touched.

| Case | Result |
|---|---|
| Header typing | Dates arrive as strings, and header wikilinks count as links. **`12345678901234567890` became `12345678901234567000`.** The Properties panel shows `12.5` and treats a `Z` datetime as text |
| Re-serialising | Every write path rewrites the whole header: Properties, Bases, `processFrontMatter`, and renaming a linked file. All 6 results parsed under the strict grammar, with the hash unchanged where only the formatting changed. Large numbers lost digits |
| Links | 51 resolved edges in Obsidian against 50 in our prototype. Obsidian counts Markdown links, prefers the same-folder file among duplicate names, and does not resolve `[[alias]]` |
| Canvas | Card and file links count as backlinks (screenshot checked). Unknown keys survive. The file is reformatted and reordered on save |
| Excalidraw 2.29.4 | The PKF header stays byte-identical, and our sections, anchor and seal survive. It adds `# Excalidraw Data`, compresses the scene and drops the final newline. Links in text elements are plain wikilinks |
| Bases | Filters are correct. `_open/` files appear. Sorting is wrong beyond 2^53. `Z` datetimes are shifted to local time |
| Rename | Updates bodies, Markdown and header links, canvas and Excalidraw text. **`.base` files are not updated.** Every referencing header is re-serialised |
| Live editor | `Vault.process` merged with unsaved text 4 of 4 times. `vault.modify` after a stale read lost the text. An external write lost a race in 1 of 5 early attempts |
| Folders | `.pk/` is not indexed. `_open/` is indexed and shown. `vault.sqlite` is harmless |

The CLI (`obsidian-cli`) works as the oracle. It provides `links`, `backlinks`, `unresolved`,
`base:query` and `eval`. It needs the app running and one setting turned on.

## 3. Rust speed

These are medians of 5 fresh-process runs on an M3 Pro, with a machine load average of about 4.5.

| Measure (10,000 notes) | Target | Result |
|---|---|---|
| First index | < 2 s | 1.31 s (209 MB peak) |
| Reindex after a save | < 10 ms p95 | 2.1 ms |
| Commit, fsync-level durability | < 10 ms p95 | 2.8 ms |
| Commit, one full flush plus barriers | (new) < 15 ms p95 | 10.1 ms |
| Search, FTS5 | < 50 ms p95 | 6.0 ms |
| 100,000 rows, first index | (new) < 3 s | 1.96 s |
| Relocation of 20k records, both ways, hashes verified | — | 8.5 s and 5.9 s |

Against Python, the codec is 5.7–8.6× faster, and scanning and hashing are 11.6–20× faster.

The codec:
- Rust passes all vectors.
- It agrees with Python on **190,000 generated inputs** (160,000 documents and 30,000 row forms) on
  acceptance, error kind, canonical bytes, hash, revision and row JSON.
- The WebAssembly build is 70 KB (29 KB gzipped) and runs at about 125 MB/s under node. The PyO3 build
  runs at 367 MB/s.

The crash tests pass in Rust, and a commit killed in Python recovers in Rust and the reverse.

**fsync on macOS.**
- `fsync()` does not reach the disk. `F_FULLFSYNC` does, at 3 ms, and Rust's `sync_all` uses it.
- `F_BARRIERFSYNC` orders writes for 0.3 ms.
- So the commit protocol makes one full flush on the intent and orders the rest with barriers.

**Codec agreement.** The same corpus showed that the Python and JavaScript codecs disagreed on
9,137 of 146,885 documents, none of them in the 24 hand-written vectors. The causes:
- Unicode whitespace;
- `\d` matching Arabic-Indic digits;
- `re.I` folding;
- lone carriage returns.

PKF 0.4 §6.1 now fixes these as ASCII rules, and 10 new vectors cover them. With the rules applied:
- Every implementation passes all 34 vectors: Python, JavaScript, Rust native, the WebAssembly
  build and the PyO3 build.
- On a fresh corpus, Rust, WebAssembly and PyO3 each had 0 disagreements with Python over 160,000
  documents. JavaScript had 0 over 147,038.
- A sweep of all 1,112,064 Unicode code points finds no difference in whitespace, digits or case.

Python also had two bugs, now fixed: an `IndexError` on a list item ending in a backslash, and
accepting a lone-surrogate escape.

## 4. Two machines, offline

The machines were this Mac (ARM, Python 3.12) and the Mac mini (Intel, Python 3.9). Each scenario
edits real Markdown files with no exchange, then syncs over Tailscale SSH and compares digests.

**Results.**
- 13 scenarios pass with 0 lost writes:
  - disjoint edits;
  - key and body conflicts;
  - edit against delete;
  - append-only sections;
  - the relay A↔M↔C;
  - 8 corrupt bundles;
  - kills at three points;
  - restore from backup;
  - clock skew of years;
  - ssh killed mid-stream;
  - 160 random rounds against an independent oracle;
  - identical vector hashes on both machines.
- 10,000 records sync initially in 13 s, as an 8.4 MB bundle (1.1 MB gzipped).

**Found and fixed:**
- list values crashed materialisation;
- mixed value types did not compare;
- deletes took no dot, so version vectors could not see them;
- conflict-copy names were not cut to length.

The kernel prototype now has 20 tests.

**Found and designed:**
- A restored copy that keeps its old session reuses dots. When a reused dot names a different
  record, nothing detects it, and data is lost silently.
- Fixes: random sessions, range-set version vectors, and a digest check with a full-state fallback
  after each exchange.
- NFC file names: an NFD name deleted a record's own file on APFS.
- A crash journal for materialising files.

## 5. OCR and speech

| | Apple Vision | tesseract | qwen3-vl:4b |
|---|---|---|---|
| Clean and phone-photo text (CER) | 0.000 | 0.000, except an empty result on the hardest photo | 0.000 |
| Hungarian | ő→ö, ű→ú (no Hungarian) | 0.000 | 0.000 |
| Real scans (FUNSD, bag F1) | 0.92 | 0.64 | 0.95 |
| Cost | 0.2 s, 67 MB | 0.36 s, 80 MB | 7 s, 5 GB; silently dropped every price on a receipt |

| | English, human (WER) | Hungarian, human | Real-time factor | Memory |
|---|---|---|---|---|
| whisper large-v3-turbo | 0.006 | 0.170 | 0.1–0.2 | 0.9 GB |
| Apple SpeechTranscriber | 0.006 | not supported | 0.017 | 22 MB |
| gemma4:e4b (ollama, through `/v1/chat/completions` only) | 0.008 | 0.562 | 0.2 | 4.1 GB |

**Determinism.** Every engine gave the same bytes on a rerun (134 of 134 pairs). Different engines
or models gave different bytes, so **derived text is never sealed**.

**Changes to the format.** PKF 0.4 §16 adds:
- provenance keys;
- `extracted_sha256` and the re-extraction rule;
- fenced derived text, with fences made opaque.

The fence rule came from three reader bugs, now fixed: OCR text containing `# ` and `^t0001`
created phantom headings and anchors.

## 6. Module sandbox

15 fixture modules ran under wasmtime 51, on both the on-demand and the pooling allocator. In every
test, an unrelated commit loop completed while the module misbehaved. That is the M7 exit test.

**Four design fixes:**
- **An outer timeout.** An epoch deadline cannot interrupt a guest blocked in a host call: a 2 s
  sleep against a 300 ms limit.
- **Host-call and host-time budgets.** Fuel does not count host time.
- **Structural privacy.** Checking the record ids a module declared was bypassed by leaving them
  out.
- **A queued committer.** A module spamming commits slowed unrelated commits from 0.2 ms to up to
  159 ms.

**Costs:**
- compiling a module: 15–30 ms, once;
- instantiating: 9–13 µs;
- a call into the module: 0.9 µs;
- a call back to the host: about 0.1 µs;
- a tagging module: 600,000 records/s.

## 6b. Turso instead of SQLite (follow-up)

`proto/turso/`; rerun with `run_all.sh`. Turso 0.8.4 and 0.9.0-pre.6 (a Rust rewrite of SQLite) were tested against
rusqlite on the PKF table schema.

**What works:**
- It runs our schema, but only with an experimental flag for generated columns.
- File interop with SQLite holds in both directions: 20k rows, 0 hash mismatches.
- It is crash-safe: 90 kills with 0 torn transactions.

**What rules it out for `vault.sqlite`:**
- The planner ignores the NOCASE slug index: 14–16 ms against 3 µs.
- A compare-and-swap update takes 0.24 ms against 0.01–0.04 ms.
- It uses 2.4× the memory.
- A second Turso process cannot open the file. Its multi-process mode corrupted the database when mixed with
  rusqlite, in 6 of 6 runs.
- `BEGIN CONCURRENT` marks the file so that SQLite refuses to open it.

**Other roles:**
- **Full-text search** works only on the 0.9 pre-release.
  - Once its index exists, SQLite cannot open any table in that file.
  - Prefix queries return nothing.
- **The WebAssembly build** (11.6 MB) needs SharedArrayBuffer, so it cannot run in Obsidian on iOS.
- **Its change feed** works, but only while it is the sole writer.

**Verdict:** SQLite stays for `vault.sqlite`, for the index, and in the plugin. Turso is worth revisiting at 1.0, for a
separate full-text index file.

## 7. Still unverified

| Item | Why it is still open |
|---|---|
| FTS5 on the iPhone; memory above 26 MB; long backgrounding | Load time, OPFS and force-quit were measured on the device (§1); FTS5 needs a bundled build because sql.js has none |
| The mobile plugin's segment path end to end | Not built; the segment format is specified in PKF 0.4 §18 |
| The exchange folder carried by iCloud, Syncthing and Obsidian Sync | Only SSH bundles were run between the machines |
| Twin and binary files in sync | `pksync` moved records only |
| Linux and Windows (fsync, epochs, the Obsidian CLI) | macOS only |
| Real diarization, handwriting, complex tables | Not tried, or no engine produced results |
| Obsidian 1.15, and a GUI-typed editor race | 1.14.4 was tested; unsaved text was made through the editor API |
| Benchmarks on an idle machine, a truly cold disk cache, and real vaults rather than synthetic ones | Every run shared the machine with other jobs; numbers are upper bounds |
| Behaviour on real power loss, and the one-flush policy as the commit path's default | Only flush cost was measured; the policies ran as benchmark modes |
| SQLite and FTS5 inside the plugin's WebAssembly | Only the codec ran in WebAssembly |
| The FSEvents watcher, and more than two concurrent writers | Not built |
