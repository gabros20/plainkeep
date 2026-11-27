---
doc: page-21
title: "Page 21 · Real-world test run"
kind: test
status: record
folded_into: [pkf-0.9, core-r9]
date: 2026-11-27
---
# Page 21 · Real-world test run

**Status:** record, folded into [PKF 0.9](../spec/pkf-0.9.md) and [Core r9](../engine/core-r9.md) · **Date:** 27 Nov 2026

**See also:** [PKF 0.8](../spec/pkf-0.8.md) · [Core r8](../engine/core-r8.md) · [Page 20 · Format 0.8](https://claude.ai/artifact/GmviPX6dtszvp5SLGLneLB)

Rounds three and four tested the design in prototypes against simulated hosts. This round ran it
against the real ones: the Obsidian app on this Mac, Obsidian on an iPhone, iCloud Drive, Linux file
systems under simulated power loss, git and vim, Typora, Cursor and Safari. Six agents ran the tests in
`proto/real/`, each in a throwaway vault, profile, folder or virtual machine, and removed everything
afterwards. The person helped with the steps only a hand can do: force-quitting Obsidian on the phone,
sending it to the background, typing into a note, and two edits in iCloud Drive.

Every result below was folded into PKF 0.9 and Core r9. Each fix has an id (W1–W52) so the spec and the
engine can cite it.

## What was tested, and the verdict

| Area | Folder | Ran on | Verdict |
|---|---|---|---|
| Obsidian plugin safety contract | `obsidian-mac/` | Obsidian 1.14.4 and 1.15.1 (installer 1.14.4), macOS, isolated profile | Rules 4, 5 and 8 held; **rule 1 was wrong as written**; rules 2, 3, 6 and the link rules needed changes |
| Obsidian on a phone | `iphone/` | iPhone 13 mini, iOS 26.6.2, Obsidian 1.15.1, Test vault | Write-aside segments survived 23 kills; background save works; no flush exists |
| iCloud Drive | `icloud/` | macOS, one test folder | Safe writes work; exclusion works only before the first upload; conflicts are hidden versions; no deletion evidence |
| Linux and power loss | `linux/` | OrbStack, Linux 7.2: ext4, XFS, btrfs, tmpfs, FAT32, exFAT | **Directory syncs were missing**: btrfs brought acknowledged steps back; FAT and exFAT cannot hold engine state |
| git and vim | `git-vim/` | git 2.x, Apple vim 9.1 | No delete, no id change, no rewritten byte; scans must wait for git; context storage moves into git |
| Typora, Cursor, Safari | `gui-editors/` | Typora 1.10.9, Cursor 3.24.18, Safari 27.2 | Editors never lost their text, but **overwrote engine changes**; Safari runs SQLite with FTS5 on OPFS without persistence |

The person's own Obsidian, Cursor and Safari windows, and their Obsidian settings (checked byte for
byte), were not touched. Two incidents are recorded in the folders' results: one keystroke may have
reached a Cursor window the person had open, and a Safari private window that a tab from elsewhere
joined was left open for the person to close.

## The fixes

### Obsidian, on this Mac (`proto/real/obsidian-mac/`)

| Id | Finding | Fix | Where |
|---|---|---|---|
| W1 | `Vault.process` reads the file on disk, not the editor: with unsaved text it saw none of it (0 of 30), and Obsidian merged its result into the dirty editor, garbling overlapping lines (30 of 30) | **Save every open view of the file first** (`MarkdownView.save()`), then one narrowly scoped `Vault.process` whose precondition (the token) is checked inside the callback; a failed precondition is a refusal with a sibling draft. Overlapping edits were then refused 40 of 40, others applied 40 of 40 | Core r9 §9; PKF 0.9 §20 |
| W2 | `vault.modify` after a stale read lost the user's text 10 of 10 once the editor had saved | Kept: never `vault.modify` after a read, never `processFrontMatter` on PKF records | Core r9 §9 |
| W3 | A rename in Obsidian rewrites Markdown links, header links, canvas file and text nodes and Excalidraw text elements, never `.base` files (12 of 12); Canvas writes again about 500 ms later | Capture inbound ids, let Obsidian rewrite, **verify only after the new path appears and no file has been written for 600 ms**, then propose the `.base` rest | Core r9 §9; PKF 0.9 §20 |
| W4 | `Vault.rename` skips Obsidian's Markdown updater but Canvas still rewrites file nodes, so canvases got two writers (8 of 8) | A plainkeep rename uses `Vault.rename` (never `FileManager.renameFile`), narrow Markdown transforms, leaves canvas file nodes to Canvas and patches text nodes only after Canvas's write; never a second automatic rewrite of one span; no sibling draft when a refusal only means the link is already right | Core r9 §9 |
| W5 | Linter's timestamp rule writes `date created:`, a key with a space, so the record becomes unreadable; a Templater template with a header replaced the record's id | Diagnostics name the writer's rule; an id changed under a known record becomes a proposal to restore it; templates get fresh ids on enrollment (3 of 3) | Core r9 §9; PKF 0.9 §20 |
| W6 | Properties, `processFrontMatter` and Bases cells change only the edited value; the rest is presentation-only | Recorded as Obsidian behaviour; no churn, no write-back | PKF 0.9 §20 |
| W7 | A simplified anchor check reported a moved anchor when only its parent heading changed | Compare anchors by their own section's folded key (as the kit does) | Core r9 §9 |
| W8 | Opening a canvas rewrites its bytes; moving a node reorders the file; Excalidraw rebuilds its text elements from `## Text Elements` on load | Canvas stays a whole-document value; patching `## Text Elements` is enough for Excalidraw, verified by reopening | Core r9 §9; PKF 0.9 §20 |
| W9 | Uninstalling deletes the plugin folder, its `data.json` included | Proposals, drafts and recovery state live outside the plugin folder (device state) | Core r9 §9 |
| W10 | Excluded files removes search and graph entries and demotes the switcher, but **still offers link suggestions** | PKF §20 text corrected | PKF 0.9 §20 |
| W11 | Obsidian's resolver, read from `app.js`, matches every fixture: an exact path first, `./`/`../` exact only (clamped above the root), a leading `/` stripped, then a plain string suffix (not component-aligned), files under the source folder first (string prefix), shortest path, unstable ties; Markdown links by file name from any folder; `toLowerCase` matching (ß/ss, ligatures, final sigma differ; İ, ı, Kelvin sign, NFC/NFD, Ä agree). 41 of 70 fixtures agree with PKF | The `obsidian` profile describes this algorithm exactly, and the engine's `resolve` under that profile implements it; writers write path-form links wherever the two differ | PKF 0.9 §20; Core r9 §11.1 |
| W12 | Every rule above held on both versions except one unstable tie | Version gating keys on app version, installer version and platform (`apiVersion`, the installer version); verified: 1.14.4 and 1.15.1 on installer 1.14.4, macOS | Core r9 §9; PKF 0.9 §20 |

### Obsidian on an iPhone (`proto/real/iphone/`)

| Id | Finding | Fix | Where |
|---|---|---|---|
| W13 | The adapter writes in place; `writeBinary` of 5 MB or more truncates, then appends 1 MB pieces; in-place and direct-to-final-name writes tore 4 of 4 times under SIGKILL | Recorded as the reason for write-aside | Core r9 §4.2 |
| W14 | `.part` then rename survived 23 kills (8 mid-write): no final name ever torn; what remained was a torn `.part` or a whole one never renamed | **Recovery rule**: a `.part` whose trailer fails is deleted; one that verifies is renamed if its final name is free, otherwise deleted; readers never open `.part` files | Core r9 §4.2; PKF 0.9 §16.7 |
| W15 | No flush exists anywhere in Obsidian's mobile file layer (1.15.1) | Unchanged: a phone promises *written*; power loss on a phone untested | Core r9 §4.2 |
| W16 | Each segment in a visible folder fires two Obsidian file events | The plugin filters events for its own segments | Core r9 §4.2, §9 |
| W17 | `visibilitychange: hidden` fires (after blur); `pagehide` and `freeze` never do; an 8 MB segment was done 199 ms after hidden | The checkpoint starts on `visibilitychange: hidden` only | Core r9 §9 |
| W18 | The in-memory database costs about 2.5–3.5 KB per row with FTS5 (about 100 MB for 30,000 rows; 35 MB without) | A row budget, checked before the image is built, with search without FTS5 above it | Core r9 §9 |
| W19 | SQLite with FTS5 loaded on the phone from a local copy | FTS5 on iOS is possible (an earlier open question) | Core r9 §15 |

### iCloud Drive (`proto/real/icloud/`)

| Id | Finding | Fix | Where |
|---|---|---|---|
| W20 | Exchange (8 of 8, server copies verified), no-replace rename, `O_EXCL` and clones work; hard links make both names impossible to evict; upload state lags a write by up to 0.26 s | A File Provider column in the capability table; never link inside a File Provider domain; upload state is never an acknowledgement | Core r9 §4.2 |
| W21 | Custody exchange from another volume fails with `EXDEV` | Custody lives on the vault's volume, outside replicated folders; across volumes replace falls back to two renames | Core r9 §4.2, §4.4 |
| W22 | `.plainkeep/` is uploaded; `.nosync` or `com.apple.fileprovider.ignore#P` exclude a folder **only before its first upload** (10 of 10); excluding it afterwards deletes it from the server and every other device (3 of 3) | On iCloud, device state lives outside the vault; exclusion attributes are set before the first upload or not at all | PKF 0.9 §3.2 |
| W23 | `~/Documents` on this Mac is not synced; the 0.8 detector still said "outside" because it read the path | The detector **asks the system** (`NSURLIsUbiquitousItemKey`, Desktop & Documents settings); only when it cannot does the path decide, and then it decides "outside" | PKF 0.9 §3.2 |
| W24 | A live SQLite database in iCloud uploads `-wal` and `-shm` separately, mid-append, and a hot rollback journal | No database file ever lives in a replicated folder (evidence recorded) | PKF 0.9 §3.2 |
| W25 | Evicted files carry `SF_DATALESS`, are always present, and a plain read downloads them (about 1 s each); eviction and download change ctime | **Scan with dataless materialisation off**; a dataless file is *unavailable*, never missing, never hashed; it keeps its last hash while size and inode match; a dataless transition never schedules a hash; reading is an explicit per-file request | Core r9 §4.7 |
| W26 | A real conflict left no `name 2` copy: iCloud keeps the losing side as a hidden file version (`NSFileVersion`), signalled only by a flag | On iCloud the engine checks the unresolved-conflicts flag on attribute changes, imports each version as a sibling held in custody, then marks it resolved; `* 2.md` files are name collisions | PKF 0.9 §16.3; Core r9 §7 |
| W27 | File events carry no actor and iCloud's index is not readable by an ordinary app; a Finder delete is a move into iCloud's trash (one rename event, same inode) | **No iCloud deletion adapter**: every missing file is a review item; a rename event alone is never a delete; excluded-from-sync is a warning (it deletes elsewhere) | PKF 0.9 §16.4; Core r9 §7 |

### Linux and power loss (`proto/real/linux/`)

The usual write logger (`dm-log-writes`) is not in OrbStack's kernel, so the test recorded every write,
flush and FUA through a network block device of its own and rebuilt the disk at each crash point:
13,175 crash states in all, plus 1,173 kill points on six file systems.

| Id | Finding | Fix | Where |
|---|---|---|---|
| W28 | ext4, XFS, btrfs and tmpfs have every capability; Linux FAT32 has exchange and no-replace, exFAT no-replace only; neither has hard links; their inode numbers change at mount; ext4 gave a re-created file the same inode number 20 of 20 times | A Linux column; a file instance is (device, inode, generation) or (device, inode, birth time), never (device, inode) | Core r9 §4.2 |
| W29 | Holder evidence: descriptors alone lost 5 of 5 mapped writes; `/proc/*/maps` lost 0, except on btrfs, where maps report another device than `stat()` | Match mappings by inode number; other users', non-dumpable, other PID namespaces' and hidepid-hidden processes are invisible, the last two without any sign | Core r9 §4.2, §4.4 |
| W30 | **On btrfs, acknowledged custody steps and plans came back after a cut** (28 of 118, 85 of 243, 60 of 389 states) because a file fsync does not commit a rename there; fsyncing the destination directory first left a file at both names | **Every rename, exchange, link or unlink is followed by an fsync of the directories it touched, source first**, before the journal records the step; with that, 0 of 1,056 | Core r9 §4.4 |
| W31 | A rename of a file whose data was not fsynced left an empty or zero-filled file on ext4, XFS and btrfs | Every payload and custody file is fsynced before it is renamed | Core r9 §4.4 |
| W32 | Log segments without the directory fsync were missing after a cut in 79 of 111 (ext4), 34 of 50 (XFS) and 93 of 124 (btrfs) states | A segment counts as published only after its directory is fsynced; 0 of 401 with it | Core r9 App. C |
| W33 | A returned backup was missing after a cut in 4 of 123, 8 of 50 and 15 of 99 states, once present under its final name without verifying | A backup is published like a segment: files and directories fsynced, the attempt renamed, the parent fsynced; a restore verifies the manifest; 0 of 861 | Core r9 §8; PKF 0.9 §22.1 |
| W34 | **FAT32 and exFAT failed in every variant**: files reading EIO, SQLite I/O errors, records at neither path, recovery crashing on torn engine files; `sync` sends no cache flush there | Engine state and `vault.sqlite` never live on FAT32 or exFAT; a vault there promises *written*, like a phone | Core r9 §4.2; PKF 0.9 §16.7 |
| W35 | Recovery crashed on torn engine metadata and segments | Recovery treats unreadable engine files as evidence, never as fatal: keep, report, remove only the engine's own temporaries | Core r9 §4.4 |
| W36 | On Linux `fsync()` is the full flush (FLUSH and FUA measured), unlike macOS | The durability text states both platforms; **APFS's need for directory fsyncs is untested, so the same rule applies there** | Core r9 §4.4 |

### git and vim (`proto/real/git-vim/`)

| Id | Finding | Fix | Where |
|---|---|---|---|
| W37 | **`git clean -x` deletes the ignored `.plainkeep/`** | In a git checkout, device state lives in the per-worktree git directory (`<git-dir>/plainkeep/`) or outside the vault, never in the worktree | PKF 0.9 §3.2 |
| W38 | Keying context by branch name made a branch rename, and every rebase step, a new context and member; in a linked worktree `.git` is a file | The context id lives in git's config as `branch.<name>.plainkeepContext` (follows `git branch -m`, never pushed); detached HEAD in `<git-dir>/plainkeep-context`; during a rebase, the branch being rebased; the git directory found through the `.git` file | PKF 0.9 §3.2; Core r9 §7 |
| W39 | Scans during a checkout read 5 half-written files and tripled the review items (113 against 37); `reset --hard` on the same commit, `stash -u` and non-cone sparse checkout are visible only through the index checksum | **An inventory counts only if stable**: no `index.lock` when it starts, the same context and git hint at start and end (HEAD, its commit, the index checksum, `refs/stash`, merge and rebase markers); otherwise discarded and repeated | Core r9 §4.7 |
| W40 | A path whose inode changed is a rewrite (git always writes a new inode), not a move | Moves are matched by inode only for local renames, by id otherwise | Core r9 §4.7 |
| W41 | A record that left and came back got a second review item; an unparseable file (a conflict marker, a half-written file) looked like an absence | One item per record **per absence episode**; an unparseable file at a record's path still holds that record (`unreadable`); a complete git conflict block in a body raises `conflict-markers` | PKF 0.9 §16.4 |
| W42 | `merge=union` makes valid records with the other side's header lines in the body and no markers | Unsupported on record files | PKF 0.9 §16.3 |
| W43 | Republishing a segment that vanished during `git stash -u` made `git stash pop` fail | Republication waits while git may restore the file (a stash entry, an operation in progress) | Core r9 §7 |
| W44 | vim always writes in place and dropped Finder tags and other extended attributes on 29 of 29 saves | Extended attributes are never part of a record | PKF 0.9 §14 |
| W45 | A vim save that landed after a plan wrote the file overwrote the plan's payload (454 of 675) | Post-validation that finds other bytes imports the payload as a candidate and reports `partial` (see W48) | Core r9 §4.4, §4.5 |
| W46 | A double unlink in the custody prototype raised an error in 19 of 960 races (`custody8.py:459`) | Fixed in `proto/review4/mutation/`; the three suites pass again | prototype |

### Typora, Cursor and Safari (`proto/real/gui-editors/`)

| Id | Finding | Fix | Where |
|---|---|---|---|
| W47 | Saves are not atomic for readers: Cursor empties the file for about 0.7 ms; Typora parks the old bytes as `name~.md` for about 20 ms beside a `.sb-*` file; vim keeps `.name.md.swp` | Scratch names are never records; an empty or missing file is re-read after a settle interval before anything acts on it | PKF 0.9 §14 |
| W48 | **Typora silently overwrote an engine change made up to 0.65 s before its save (24 of 24)**; later it asks "Reload?", and either answer can lose one side (Revert moved the typed text into macOS Versions, outside the folder); Cursor detected every engine change (13 of 13), but *Overwrite* drops it | **Applied but unconfirmed**: after applying a change to a file, the engine keeps its base and payload until it observes the payload or a descendant; if the next bytes lack it (a three-way diff against the base), it records `overwritten-after-apply` with both values for review and does not re-apply | Core r9 §4.4, §4.5 |
| W49 | Typora keeps every byte outside the edited block and keeps attributes; Cursor saves in place; both normalise lone-CR files (Typora to LF without the final line break, Cursor to CRLF) | Measured rows in the editors table; **CR, LF and CRLF all end a line in the header grammar too**, so a lone-CR file is a record before and after an editor touches it | PKF 0.9 §20.1, App. A H1 |
| W50 | Opening a file in Typora adds `com.apple.lastuseddate#PS`, changing ctime but not bytes | Expected: a re-hash finds no change | Core r9 §4.7 |
| W51 | Safari 27.2: OPFS kept files and databases through reloads and window restarts; `persist()` is false; no folder pickers; `<input webkitdirectory>` imports read-only; SQLite 3.54.1 with FTS5 works on both OPFS backends (`opfs-sahpool` 0.34 ms per commit without isolation, `opfs` 7 ms with COOP/COEP) | The web host prefers `opfs-sahpool`, shows the persistence answer, treats OPFS as never the only copy, writes folders only in Chromium-based browsers, and imports read-only in Safari | Core r9 §11 |
| W52 | Typora autosaves when it loses focus | Recorded in the editors table | PKF 0.9 §20.1 |

## Still untested after this round

- Windows and Android (no device); Syncthing, Obsidian Sync and Dropbox (not enabled).
- A change or delete arriving **from another device** through iCloud: two windows were opened, and no
  phone-side change arrived.
- Power loss on APFS and HFS+ (no block-level logger on macOS) and on real disks; torn sectors inside one
  write.
- Human-speed typing, input methods (CJK) and mouse edits in Obsidian; other sync plugins.
- A Safari quit, private windows and WebKit's seven-day storage eviction; the web host on iOS.
- A cold-cache 100,000-record vault in Rust.
