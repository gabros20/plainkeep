# Obsidian on a real iPhone: SQLite, storage and file semantics (core design r4 §4.2, §8, §9)

Run 2026-11-26 on an iPhone 13 mini running iOS 26.6.2 (the web view reports iOS 18_7) with Obsidian 1.15.1. Every check
ran in a test vault named "Test", stored "On My iPhone" (`Documents/Test`, not iCloud). The user's own vaults were not
opened. The probe files were removed at the end (`results/cleanup.json`).

## How

iPhone Mirroring does not open on this Mac: it quits at once, most likely because the feature is unavailable to EU
accounts. So agent-phone's real-iPhone mode was not usable, and the checks don't drive the screen at all. Instead, the
Mac runs JavaScript directly in Obsidian's web view over USB, through Safari's Web Inspector protocol. Obsidian's iOS web
view is inspectable once Web Inspector is turned on in the iPhone's Safari settings.

| File | Contents |
|---|---|
| `phone_eval.py` | Evaluate an expression or a file in Obsidian on the phone; `--wait` polls a promise to its result. It uses pymobiledevice3 11.65 in `.venv` |
| `probe.js` | Defines `window.pkProbe`, whose steps are `env`, `adapter`, `sqlite(MB)`, `killStart`, `killCheck`, `suspendStart`, `suspendSaved` and `cleanup` |
| `results/*.json` | Raw results |
| `agent-phone.json` | The policy written for agent-phone (taps only in Obsidian; destructive words held for a human). Unused, because Mirroring was unavailable |

**Safety.**
- Every probe step refuses to run unless all of these hold:
  - the open vault is named "Test" or "pk-ios-probe";
  - its path is not in iCloud;
  - it holds no files the probe did not create.
- Writes go only to `pk-probe/` and `.pk-probe/`.
- The user did the force-quit and backgrounding by hand.

Rerun: connect the phone by USB, open the Test vault, then:

```sh
.venv/bin/python phone_eval.py -f probe.js
.venv/bin/python phone_eval.py --wait 'pkProbe.env()'
```

## Results

**Environment** (`env.json`):

| Check | Result |
|---|---|
| Origin | `capacitor://localhost`, a secure context |
| Cross-origin isolation | Off: `crossOriginIsolated` is false, and `SharedArrayBuffer` is undefined |
| WebAssembly | Available. Workers from a `blob:` URL also work |
| OPFS | Works in Obsidian's web view: `createWritable` on the main thread, and `createSyncAccessHandle` in a worker. Storage is **not persisted** (`persisted()` returns false). The quota is 10.3 GB |
| IndexedDB | Works |

**SQLite (sql.js 1.10.3).** The WebAssembly is 655 KB: 152 ms to fetch and 26 ms to instantiate.

| Database | Build | Export | `writeBinary` | `readBinary` | Open | Bytes equal after round trip |
|---|---|---|---|---|---|---|
| 4.4 MB, 3,495 rows | 80 ms | 2 ms | 92 ms | 49 ms | 1 ms | yes |
| 26.3 MB, 20,972 rows | 294 ms | 7 ms | 287 ms | 21 ms | 2 ms | yes |

- A `LIKE` scan over 21k rows takes 48 ms.
- **This sql.js build has no FTS5** ("no such module: fts5").
- Testing SQLite's official WebAssembly build, which ships FTS5, would have meant importing a remote ES module into
  Obsidian. Claude Code's safety classifier blocked that, and it was not attempted another way.

**Obsidian's file functions** (`adapter.json`):

| Call | Result |
|---|---|
| `adapter.rename` onto an existing file | **Refused**: "Destination file already exists!" Both files are unchanged |
| `adapter.copy` onto an existing file | **Overwrites silently** |
| Dot-folders (`.pk-probe/`) | Readable, writable and listable |
| `append` | Works; `appendBinary` exists |
| `.sqlite` files | Never become `TFile`s, so Obsidian does not index them |

**Force-quit while writing** (`kill-check-2.json`). A loop kept rewriting two 8 MB files and adding new segment files,
then the user force-quit Obsidian from the app switcher.

| File | How it was written | After the force-quit |
|---|---|---|
| `direct.bin` | `writeBinary` over the same file | **Torn: 4,194,304 of 8,388,608 bytes.** It held the beginning of generation 698, the write in progress |
| `swap.bin` | Write `.next`, remove the old file, rename | Complete: generation 697, 8 MB, consistent |
| Segment files | New immutable files with a trailer | All complete |

The first attempt (`kill-check-1.json`) is not evidence: the loop had already reached its time limit before the
force-quit.

**Background** (`suspend.json`). A 200 ms timer wrote to IndexedDB on each tick while the app went to the background for
52 s and came back.
- Timers stopped completely in the background: the longest gap was 50.6 s.
- All 1,717 IndexedDB writes succeeded, with 0 errors after resuming.
- `visibilitychange` fired on each transition.
- The Self-hosted LiveSync failure (a connection that closes after resuming) did not reproduce after this short absence.

## What this means for the design

1. **Confirmed: never rewrite `vault.sqlite` in place on a phone** (core r4 §4.2). `writeBinary` tore on the first
   force-quit taken mid-write. Two writes that cannot tear:
   - new segment files with a trailer;
   - the swap protocol (`.next`, then remove, then rename).
2. **The swap protocol works on iOS as specified,** and recovery has to handle the window between "remove" and
   "rename". `rename` refuses to overwrite, which is why the remove step is needed. `copy` overwrites silently, so the
   engine must never use `copy` as a commit step.
3. **The whole-file approach is fast enough.** A 26 MB database writes in under 0.3 s and reads and opens in under
   25 ms. The 5-second background window is enough for a flush of tens of megabytes.
4. **OPFS is available, but not durable.** A faster local working copy could live in OPFS, or in SQLite's
   `opfs-sahpool` VFS (which needs no SharedArrayBuffer), with the vault files as the truth. Storage is not persisted,
   so it stays a cache.
5. **Full-text search on the phone needs a SQLite build with FTS5,** bundled inside the plugin: the official sqlite-wasm
   or wa-sqlite build, about 0.9 MB. sql.js's default build lacks FTS5. The bundled build must still be measured on the
   device.
6. **Background:** timers stop, so flush on `visibilitychange: hidden` (it fired reliably here). IndexedDB survived a
   short absence; the long-absence failure that LiveSync reports remains possible.

## Not verified

- FTS5 on the device (the import was blocked).
- Databases larger than 26 MB, and memory limits.
- A force-quit landing between "remove" and "rename" in the swap protocol (recovery handles it by design).
- Long backgrounding (minutes to hours).
- Older iPhones and Android.
