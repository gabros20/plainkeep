---
doc: pkf-0.17-storage
title: "PKF 0.17 · Storage"
kind: spec
status: superseded
superseded_by: [pkf-0.18-inventory, pkf-0.18-storage, pkf-0.18-transfer, pkf-0.18-store-sql]
supersedes: pkf-0.16-storage
date: 2026-12-10
---
# PKF 0.17 · Storage

**Status:** superseded by [Inventory, Storage, Transfer and Store-SQL 0.18](pkf-0.18.md) · **Date:** 10 Dec 2026 · **Part of:** [PKF 0.17](pkf-0.17.md) · **Replaces:** [Storage 0.16](pkf-0.16-storage.md)

**See also:** [PKF Essentials 0.17](pkf-essentials-0.17.md) · [Core r17](../engine/core-r17.md) · [Page 37 · Decisions](../pages/37-live-editing-decisions.md) · [Files](pkf-0.17-files.md) · [Operations](pkf-0.17-operations.md) · [Query](pkf-0.17-query.md) · [Hosts](pkf-0.17-hosts.md) · [Capabilities](pkf-0.17-capabilities.md)

This part defines **one logical vault** and the ways it is stored: as a **folder** (a directory, or a Git working
tree) and in the **database form** (the exact bytes of notes and configuration in a database, the bytes of every
other file in a bucket, the database the source of truth). It defines the byte-exact tree encoding `pkf-tree/2`, the
`pkf-store/2` database schema (Appendix S), the bucket layout and bucket snapshots, the independence test, transfer
between encodings in both directions, what a transfer keeps, may change or must refuse, and history, snapshots and
backups. It is written for anyone who stores a PKF vault, moves one, backs one up or takes one out of a hosted
service: the plainkeep engine, the hosted web app (A5), an importer, a backup tool, and an A1 repository script that
wants to verify a take-out. It carries the claims `store-folder`, `store-database` and `transfer`
([Suite §3.2](pkf-0.17.md)). MUST, SHOULD and MAY follow RFC 2119.

## 1. Scope

**The bytes are the vault.** Every encoding stores the exact bytes at each path. Everything decoded from those
bytes (headers, values, links, ids, hashes other than the raw hash) is an index, rebuilt from the bytes under a
named codec version. No encoding, transfer, import, export or backup:
- mints, removes or changes an id ([Files §12](pkf-0.17-files.md));
- rewrites a name, normalises a path to NFC or folds its case;
- changes line endings, a byte-order mark, header fences, quoting, key order, comments or list style;
- re-serialises a header from decoded values.

**The vault is the flushed bytes.** Several people and agents can edit one note at the same time through a **live
document** ([Operations §8](pkf-0.17-operations.md)). What the vault holds is the bytes each live document last
**flushed** through the checked write; the live document itself, its unflushed changes and its keystroke history are
host state outside the vault (§5.15). Storage stores, moves and backs up flushed bytes.

Storage does not define where the engine keeps device state ([Core r17 §3](../engine/core-r17.md)), how the engine
backs up its own unfinished work ([Core r17 §8](../engine/core-r17.md)), live documents and sessions
([Operations §8](pkf-0.17-operations.md), [Core r17 §7](../engine/core-r17.md)), or replication between live copies
([Capabilities §2](pkf-0.17-capabilities.md)).

| Term | Meaning |
|---|---|
| **Logical vault** | The inventory of entries a vault consists of, with its host state and declared external roots (§2) |
| **Entry** | One path in the inventory: a directory (`d`), a regular file (`f`) or a regular file with its execute bit set (`x`) |
| **Role** | What an entry is to Files: `dir`, `note`, `config`, `ignored` or `asset` (§2.7) |
| **Raw hash** | SHA-256 of a file's bytes, 64 lowercase hexadecimal digits ([Files §7](pkf-0.17-files.md)) |
| **Manifest** | The `pkf-tree/2` encoding of a set of entries (§3) |
| **Manifest delta** | A stored form of a manifest as changes to another manifest (§5.5). Never a manifest itself |
| **Tree hash** | SHA-256 of a manifest's bytes. The round-trip invariant |
| **Encoding** | A way to store a logical vault: the **folder form** (§4) or the **database form** (§5) |
| **Store** | One database-form vault: a `pkf-store/2` database schema instance and a bucket (§5) |
| **Content** | The exact bytes of one entry kept in the database: a row of `contents`, keyed by its raw hash (§5.2) |
| **Object** | The exact bytes of one file kept in the bucket, at `objects/sha256/<raw hash>` (§5.3) |
| **Location** | Where an entry's bytes are kept in a store: `db` (a content) or `bucket` (an object) (§5.2) |
| **Head** | The store's current state: the `store_head` row, naming a manifest (§5.6) |
| **Head record** | The immutable description of one published head: a row of `store_heads` (§5.6) |
| **Term** | A number in every head (the **store term**). A writer whose term is older than the store's is fenced (§5.7) |
| **Session term** | The term of a live note's path while a session writer holds it; checked in every publication (§5.7) |
| **Pin** | A record that keeps a manifest and its bytes from garbage collection (§5.10) |
| **Bucket snapshot** | A published head exported to `snapshots/<seq>/` in the bucket, with every byte it needs (§5.13) |
| **Transfer** | A verified move or copy of a logical vault between encodings or locations (§7) |
| **Host state** | Dot-named entries a person chose to carry beside the vault (§2.4) |
| **History set** | The opt-in host state that carries live documents' change history as `.automerge` files (§2.4) |
| **Declared root** | A folder outside the vault that the vault manifest names, whose referenced files a transfer captures (§2.5) |
| **Live document** | The Automerge document of one note that people and agents edit together ([Operations §8](pkf-0.17-operations.md)) |
| **Flush** | A live document's write of its merged text back to the vault as ordinary note bytes ([Operations §8](pkf-0.17-operations.md)); in the database form, one publication (§5.8) |

## 2. The logical vault

### 2.1 Entries

A logical vault is an **inventory**: a set of entries. Each entry has:

| Field | Value |
|---|---|
| `path` | The path relative to the vault root, as stored (§2.2) |
| `kind` | `d`, `f` or `x` |
| `size` | For `f` and `x`: the file's length in bytes |
| `hash` | For `f` and `x`: the raw hash |

Nothing else belongs to an entry: no timestamps, inode or file id, owner, other mode bits, extended attributes or
resource forks. Where a store keeps an entry's bytes (its location, §5.2) is physical form, not part of the entry. Two
entries with the same bytes remain two entries. Two paths that are hard links to one file are two entries; a transfer
may write them as two independent files (`hardlink-split`, info).

A directory is an entry even when it is empty, and every directory that contains an entry is itself an entry. A
directory whose only contents are dot entries (§2.3) is an empty directory of the inventory.

### 2.2 Paths

- A path is the sequence of names the file system returned, from the vault root down, joined by `/`. It is a
  Unicode string encoded in UTF-8, exactly as stored: **no NFC rewrite, no case folding**. A name in NFD stays in
  NFD; `Café.md` composed and `Café.md` decomposed are two different paths ([Files §8](pkf-0.17-files.md)).
- A POSIX file system returns bytes: they MUST be valid UTF-8. A Windows file system returns UTF-16: it is converted
  to UTF-8, and an unpaired surrogate makes the name unrepresentable. Git stores bytes: as POSIX.
- A **representable** name is valid UTF-8, is not empty, is not `.` or `..`, and contains no `/`, NUL (U+0000),
  LF (U+000A) or CR (U+000D). Anything else is `path-unrepresentable` with reason `encoding` or `control`, and holds
  every transfer that includes it.
- A name that is representable but not portable ([Files §8.1](pkf-0.17-files.md)) is carried as it is and reported
  `name-unportable` (a Files code). It is refused only by a destination that cannot store it (§4.4).
- The **collision key** of each name ([Files §8.2](pkf-0.17-files.md), Appendix N) is computed for checks and
  indexes. It is never an entry's identity: two entries whose keys are equal are both in the inventory.

### 2.3 What is in the inventory, and what is not

| Set | Examples | In the inventory | How it moves |
|---|---|---|---|
| Notes, assets, templates, unknown files | `Home.md`, `Projects/Roof.md`, `scan.pdf`, `board.canvas`, `notes.txt` | **yes** | As entries |
| Shared PKF configuration | everything under `plainkeep/`: `vault.md`, `types/`, `proposals/`, `log/`, `mirrors/`, the library lock | **yes** | As entries |
| Paths matched by `ignore` globs | `Archive/Old export/**` | **yes**: `ignore` excludes paths from indexing, validation and plainkeep's writes, not from the vault ([Files App. I](pkf-0.17-files.md)) | As entries |
| Root files outside `plainkeep/` | `AGENTS.md`, `README.md`, `mdbase.yaml` | **yes** | As entries |
| Device state | `.plainkeep/` | never | Not moved. Core keeps it, or rebuilds it ([Core r17 §3](../engine/core-r17.md)) |
| Live-document state | Automerge documents, their sync state, unflushed changes and keystroke history | never | Not moved; the flushed bytes are the vault. Its change history MAY be carried as the opt-in history set (§2.4) |
| Git repository internals | `.git/` (a directory, or the file a linked worktree has) | never | History travels as a repository (§9.4) |
| AppleDouble companions | `._<name>` on FAT and exFAT volumes | never | Every reader and every inventory MUST ignore them |
| Other dot entries | `.obsidian/`, `.trash/`, `.github/`, `.gitattributes`, `.gitignore`, `.DS_Store`, `.gitkeep`, `.automerge/` | no | **Host state**, carried only when selected (§2.4) |
| Files in declared roots | `root:files/Clients/Acme/contract.pdf` | no | Captured into a root manifest by a whole-vault transfer (§2.5) |
| Symbolic links, reparse points, mount points, FIFOs, sockets, devices, Git submodules | | never | Refused (§8.3) |
| Unhydrated placeholders | an evicted iCloud file | yes, but its bytes are not present | Refused until hydrated (§8.3) |

**Dot names are hidden and reserved** ([Files §3](pkf-0.17-files.md)): a file or folder whose name starts with a dot
is never a note or an asset, and neither is anything under it. This holds at every depth: `Projects/.DS_Store` and a
bundle's `.git` are not entries.

**Discovery never follows** a symbolic link, a Windows reparse point or a mount point onto another volume
([Files App. L7](pkf-0.17-files.md)). Each is listed and reported; nothing is read through it. Inside the
inventory, or inside selected host state, each one refuses a transfer.

### 2.4 Host state and the history set

**Host state** is the set of dot entries (and everything under them) that a person selects to carry beside the
vault, outside its tree hash. It exists so that an editor's configuration, a Git host's settings and a CI workflow
survive a move to A5 and back.

- Host state is **opt-in**. A transfer preview lists every dot entry it found and which ones are selected; those
  left out are reported `host-state-excluded` (info).
- The selection is a list of globs over dot paths ([Files App. I](pkf-0.17-files.md) syntax, applied to the dot
  entries only). Host profiles propose defaults: `obsidian` proposes `.obsidian/` ([Hosts §2](pkf-0.17-hosts.md));
  `git` proposes `.gitattributes`, `.gitignore` and `.github/` ([Hosts §3](pkf-0.17-hosts.md)).
- `.plainkeep/`, `.git/` and `._*` are never host state, whatever the selection.
- Host state has its own manifest, in the same `pkf-tree/2` encoding, with paths relative to the vault root. Its
  tree hash is separate from the vault's. A change to host state is not a change to the vault.
- Every rule of §2.2 and §8.3 applies to selected host state as it does to the inventory.

**The history set.** A store whose notes were edited live keeps each live document's change history as host-side
state (§5.15). An export or take-out from such a store MAY include that history, only when the person asks for it,
as the **history set**: host state under the dot folder `.automerge/`, generated at export time.
- It holds one file per note that has a live document: `.automerge/<path>.automerge`, where `<path>` is the note's
  vault path (`.automerge/Projects/Roof.md.automerge`). The file's bytes are the Automerge document saved whole
  (Automerge `save()`): a compact binary format that includes the document's change history and that Automerge's
  `load()` reads ([automerge-wasm README](https://github.com/automerge/automerge/blob/main/rust/automerge-wasm/README.md)).
  Any Automerge tool can therefore read it; no PKF code is needed.
- Each open branch of a live note ([Operations §8.10](pkf-0.17-operations.md)) is saved the same way beside it, as
  `.automerge/<path>.branches/<id>.automerge`, where `<id>` is the branch's document id without its `automerge:`
  prefix. Retired documents are not carried.
- It is generated after the export's flush (§7.2), so each note document's `source` text at the heads its `pkf` field
  records as the last flush ([Operations §8.2](pkf-0.17-operations.md)) is the note's exported bytes, decoded as UTF-8.
  The exporter MUST check this for every file it writes and MUST leave out a document for which it does not hold.
- It is reported in the preview with its size, travels in the host manifest like any selected host state, and is
  never part of the vault's tree hash. A history set that is not asked for is not generated. Keystroke-level history
  that Core has already compacted ([Core r17 §7](../engine/core-r17.md)) is carried as it remains.
- Brought back into a store by an import (the person selecting `.automerge/` as host state), it is stored as host
  state like any other. Whether Core seeds live documents from it is Core's choice ([Core r17 §7](../engine/core-r17.md));
  a note's bytes always come from the vault, never from a history file.
- If stored host state already has entries under `.automerge/`, the preview shows both and the person chooses which
  to carry; nothing is merged.

### 2.5 Declared external roots

Large originals may live outside the vault, in a folder such as `~/files`. The vault manifest MAY declare such
folders as **roots** with portable names, and a note refers to a file in one as `root:<name>/<path>`
([Files §§4, 10](pkf-0.17-files.md)).

- A **whole-vault transfer** captures every file in a declared root that a reference in the vault names (as Files
  §10 recognises references), with the directories above it. The person MAY choose to capture a whole root instead.
- The captured files form a **root manifest** per root name: `pkf-tree/2`, paths relative to the root. A root's
  tree hash is separate from the vault's.
- On restore, the person maps each root name to a location on the destination (**remapping**). Notes are never
  rewritten: they name the root, not its location. Where the location is recorded is Files' and Core's concern;
  a remap never edits a note.
- A reference that a complete transfer cannot satisfy is `external-unavailable`: an undeclared absolute path, a
  `file:` URL, a web URL standing in for bytes, a digest with no bytes, a declared root's file that is missing, or
  one that is an unhydrated placeholder. By default the transfer refuses. The person MAY accept a **vault-only**
  transfer instead; its receipt lists each unavailable reference and it is reported `transfer-incomplete`. The
  vault's own bytes are exact either way.

### 2.6 What is not in the logical vault

Device state, the engine's journals, custody folders and caches, receipts not yet published, connector cursors,
member identities and credentials are not in the logical vault ([Core r17 §§3, 8](../engine/core-r17.md)). Nor is
live-document state: a live document, its sync state, changes not yet flushed, branches an agent works on, and
keystroke history (§5.15). Nor are memberships, roles and access control: they belong to the service, the Git host
or the engine's policy, and a take-out carries actors, never access ([Suite §2](pkf-0.17.md)). Nor is history (§9).
Timestamps, inodes and the other fields §2.1 excludes are not content; a time a person wrote into a note is content,
because it is bytes.

### 2.7 Roles

Every entry has a **role**, derived from its path, the manifest's `ignore` globs and the vault's activation state by
the rules of Files. A role is decoded information: it is an index column (`entries.role`, Appendix S), re-derived
when the manifest `plainkeep/vault.md` changes, and never decides where bytes are kept (§5.2).

| Role | Entries | Defined by |
|---|---|---|
| `dir` | Every `d` entry | §2.1 |
| `note` | A file Files calls a note: a `.md` file outside `ignore` globs that is not configuration | [Files §5](pkf-0.17-files.md) |
| `config` | Configuration Files recognises under `plainkeep/` once the manifest is confirmed (the manifest, type notes, templates the configuration lookup role covers, proposals, module requests, member records, logs, mirrors, the library lock), and `.base` files, which a host reads as its configuration | [Files §§3.1, 10.2](pkf-0.17-files.md) |
| `ignored` | A file an `ignore` glob matches that is not configuration | [Files App. I](pkf-0.17-files.md) |
| `asset` | Every other file: binaries, canvases, `.txt`, `.json`, root files that are not notes, files under `plainkeep/` that no enabled feature defines | [Files §10](pkf-0.17-files.md) |

A file whose role is `note` or `config` and whose size is at most 8 MiB always has its exact bytes in the database
of a store (§5.2).

## 3. Tree hashes: `pkf-tree/2`

### 3.1 Grammar

A manifest is a sequence of bytes:

```abnf
manifest   = magic *entry
magic      = %s"pkf-tree/2" LF
entry      = dir-entry / file-entry
dir-entry  = "d" SP len ":" path LF
file-entry = ( "f" / "x" ) SP len ":" path SP size SP hash LF
len        = number                       ; the byte length of path
size       = number                       ; the byte length of the file, at most 2^63 - 1
number     = "0" / ( %x31-39 *DIGIT )     ; decimal, no leading zeros
hash       = 64( DIGIT / %x61-66 )        ; raw SHA-256, lowercase hex
path       = component *( "/" component )
component  = 1*name-char                  ; not "." and not ".."
name-char  = <any UTF-8 encoded Unicode scalar value except "/", NUL, LF and CR>
LF         = %x0A
SP         = %x20
```

A reader takes `len` bytes after the `:` as the path, so spaces and any other permitted character in a path need no
escaping. The path's bytes are the UTF-8 the inventory holds (§2.2), never normalised.

### 3.2 Validity

A manifest is valid only when all of these hold. A reader MUST reject anything else as `manifest-invalid`, naming
the first offending byte offset:
1. It starts with the magic line and every line, the last included, ends with exactly one LF. Nothing follows the
   last entry.
2. Every `len` equals the byte length of the path that follows, and every component is representable (§2.2).
3. Entries are in **strictly ascending order of the bytes of their path** (unsigned byte comparison; a path that is
   a prefix of another comes first). So no path appears twice.
4. The set is **prefix-closed**: for every entry `a/b/c`, the entries `a` and `a/b` are present as `d`. The root
   itself is not listed.
5. No entry lies below an `f` or `x` entry.

Byte order is not Git's order and is not alphabetical: uppercase sorts before lowercase (`SKILL.md` before
`scripts`), and `Projects-old.md` sorts after `Projects` and before `Projects/Roof.md` because `-` (0x2D) is below
`/` (0x2F). An empty vault's manifest is the magic line alone.

### 3.3 Kinds and mode evidence

- `d` is a directory, listed even when empty. `f` is a regular file. `x` is a regular file whose **owner execute
  bit** is set. No other mode bit is encoded.
- **Only `d`, `f` and `x` exist.** A symbolic link, a reparse point, a mount point, a FIFO, a socket, a device
  node, a Git submodule (gitlink) or any other kind of entry cannot be encoded: the inventory is refused with
  `entry-symlink`, `entry-other-volume` or `entry-special` (§8.3).
- **Where a volume records execute bits**, the kind comes from the file system.
- **Where it does not** (FAT32, exFAT, a Windows volume, an SMB share without Unix extensions, as the destination
  probe of §4.4 finds), the volume cannot tell `f` from `x`. The kind of a regular file then comes from **mode
  evidence**, in this order:
  1. the **pinned manifest** this copy was last verified against (kept by the engine in device state, or shipped
     with an archive as `pkf-tree.txt`, §7.5): an entry at the same path with the same raw hash supplies its kind;
  2. in a Git working tree, the index entry for the path, when the blob it names has the same bytes as the file
     read with no filters (`100755` gives `x`, `100644` gives `f`);
  3. an explicit **assertion** by the person for listed paths, recorded in the receipt as asserted.

  A regular file with none of these has an **unknown mode**. An implementation MUST NOT invent `f` for it.

### 3.4 The tree hash and its states

The **tree hash** is the lowercase hexadecimal SHA-256 of the manifest's bytes. It is the round-trip invariant:
folder → database → folder, and database → folder → database, MUST each reproduce it.

A tree hash computed from a folder has one of three states, and every receipt and report that shows a tree hash
shows its state:

| State | Meaning |
|---|---|
| `recorded` | Every kind came from a volume that records execute bits |
| `evidenced` | Some kinds came from mode evidence (§3.3); the receipt names the evidence (a manifest's tree hash, the Git index, or an assertion) |
| `unverifiable` | At least one regular file has an unknown mode. No tree hash is computed; the report lists the paths (`modes-unverifiable`, warning) |

A fresh copy on a mode-less volume, with no evidence, therefore reports `unverifiable` where a copy with evidence
reports `evidenced` with the same tree hash. Two copies never compute two different hashes for the same bytes.
Per-file byte verification is unaffected by modes. A store records kinds exactly, so a tree hash read from a store is
always `recorded`.

### 3.5 Where `pkf-tree/2` is used

| Use | Paths relative to | Defined in |
|---|---|---|
| A whole vault | the vault root | §§4–5 |
| Selected host state, the history set included | the vault root (dot paths only) | §2.4 |
| A declared root's captured files | that root | §2.5 |
| A bundle (its main file and members) | the bundle folder; dot entries are not members | [Types §8](pkf-0.16-types.md) |
| A bundle's byte precondition | as above | [Operations §4](pkf-0.17-operations.md) |

A bundle's tree hash is computed from the vault inventory's entries under the bundle folder, with the folder prefix
removed; it is not a substring of the vault's manifest. A manifest delta (§5.5) is a way a store keeps a manifest; it
is never hashed, compared or exported in place of the manifest it stands for.

### 3.6 Worked example

A vault with these contents (`run.sh` is executable; `Projects/empty` is an empty folder; `Résumé ideas.md` is
written in NFC):

| Path | Bytes |
|---|---|
| `Home.md` | `# Home\n` |
| `Projects-old.md` | `Old list.\n` |
| `Projects/Roof.md` | `---\ntype: project\nstatus: active\n---\nFix the roof.\n` |
| `Projects/empty/` | (directory) |
| `Résumé ideas.md` | `Ideas.\n` |
| `scripts/run.sh` | `#!/bin/sh\necho hi\n` |

Its manifest, byte for byte (each line ends with one LF):

```
pkf-tree/2
f 7:Home.md 7 7d48eefbcff2495cc4b0cd99ea783bbc46184d78af064c56e1a7dc7ae9dba3aa
d 8:Projects
f 15:Projects-old.md 10 6384600418814a2395eb97b946cc1af728f351b29073bcbaee13edb812cb1ed1
f 16:Projects/Roof.md 51 c49291c68ea2da28e63aa3d59697d7dd5eabe476798189c3676be507da04b70e
d 14:Projects/empty
f 17:Résumé ideas.md 7 ba8603cd7204243945a4163e81e9ccd9e856f2309060c29398b5d9a80a57fbb0
d 7:scripts
x 14:scripts/run.sh 18 299001868fb8c02fd431c336c6d058f5558c5dff5b5af5e6fe04b870a6a9cbba
```

- Each 64-digit value is the SHA-256 of the file's bytes in the table above; `7`, `10`, `51` … are their lengths.
- `Résumé ideas.md` is 15 characters and **17 bytes**: each `é` is two bytes in UTF-8. Written in NFD, the same
  name is 19 bytes, sorts differently, and gives a different manifest: it is a different path.
- `Projects-old.md` sits between `Projects` and `Projects/Roof.md`; `Projects/Roof.md` precedes `Projects/empty`
  because `R` (0x52) is below `e` (0x65).
- The **tree hash** is `7eb4bee500834f732829bcc7f485c1b8a7be8e7e69bd99ee99922364efb1d844`.
- If `run.sh` lost its execute bit, its line would start with `f` and the tree hash would be
  `c09007624b9aa3b37320f4cc1fbc8e55a8db3a41e287fb110743a72ade1018c0`. On an exFAT copy of this vault with no
  evidence, neither is computed: the state is `unverifiable`.
- The empty vault's manifest is `pkf-tree/2\n`, tree hash
  `c7a071be3eb34fa99a445b3c2fed5903ea99c6168b8fe61594fc3f072fc480fa`.
- In a store, the four `.md` files have their bytes in the database and `scripts/run.sh` in the bucket (§5.2).

These values are vector `storage/tree-example` ([§10.2](#102-vectors-and-evidence)); this round's Appendix S run
reproduced the tree hash from a store (§10.2).

## 4. The folder encoding

### 4.1 Reading a folder

1. **Walk** the vault root without following links: `lstat` (or the platform's equivalent) every name, never
   `stat`. Read names as the file system returns them (§2.2). Obsidian lists a name under its NFC spelling, so a
   check that reads names from Obsidian's file list misses an NFD name (`proto/review6/bridge/`); read the disk.
2. **Classify** each name by §2.3: an inventory entry, host state, never carried, or refused. A dot entry is not
   descended into unless it is selected host state.
3. **Wait for a stable inventory** ([Core r17 §4.7](../engine/core-r17.md)): in a Git working tree, no `index.lock`
   when the walk starts, and the same context and Git hint at its start and its end; otherwise discard and repeat.
4. **Read bytes** of each file to compute its raw hash and size. An unhydrated placeholder is listed and never
   read implicitly: the scanner runs with dataless materialisation off, and a read of an unavailable file is an
   explicit per-file request (about 1 s each, measured on iCloud Drive; [Core r17 §4.7](../engine/core-r17.md)).
   An unread placeholder makes the inventory incomplete (`entry-unavailable`).
5. **Assign kinds** by §3.3 and compute the manifest and its tree hash, with its state.

Reading writes nothing (Files rule 1). A folder that a live session's node or plugin materialises is written only from
flushed states ([Operations §8.7](pkf-0.17-operations.md), [Hosts §2](pkf-0.17-hosts.md)), so a folder reader never sees
a state no flush produced.

### 4.2 Writing a folder

A folder is written only as a **fresh destination** (§7.2): a directory that does not exist when the write begins.
An implementation MUST NOT merge a vault into an existing directory.

1. Create a **staging directory** beside the final location, on the same volume, named
   `.<final name>.pkf-staging-<random>`, with no-replace creation. Its leading dot hides it from Obsidian and from
   any inventory of an enclosing folder.
2. Create every `d` entry. Write every `f` and `x` entry's exact bytes, each to a temporary name and then a
   no-replace rename onto its name, or with one exclusive create. For `x`, set the owner execute bit; other mode
   bits are the destination's defaults.
3. Write selected host state the same way, under its dot paths.
4. **Flush** like a segment ([Core r17 §8](../engine/core-r17.md)): fsync every file and directory, then rename the
   staging directory onto the final name with no replace (`renamex_np` with `RENAME_EXCL` on macOS, `renameat2`
   with `RENAME_NOREPLACE` on Linux, `MoveFileExW` without replace on Windows), then fsync the parent. Without the
   flushes, a published backup was missing after a simulated power cut in 27 of 272 states; with them, in none of
   861 (W33, `proto/real/linux/`).

Before the final rename, verification (§7.2 step 5) reads the staging directory back. A crash before the rename
leaves only the hidden staging directory, which recovery removes or resumes; the final name never holds a partial
vault.

### 4.3 Git working trees and Git trees

A Git working tree is a folder, read by §4.1. In addition:
- **`.git` is never carried** (§2.3), whether a directory or the file a linked worktree has. Nothing under it is
  read by the inventory. Device state never lives in the working tree ([Core r17 §3](../engine/core-r17.md)).
- **Working-tree bytes are the vault's bytes.** Git can change bytes on checkout (`core.autocrlf`, `text` and `eol`
  attributes, `ident`, smudge filters), so the working tree can differ from the committed blob. The Git profile
  recommends `* -text` in `.gitattributes` so Git never rewrites line endings ([Hosts §3](pkf-0.17-hosts.md)).
- **Case collisions.** A Git tree can hold `Notes.md` and `notes.md`; a checkout on a case-insensitive volume holds
  one of them. Reading a working tree whose index or source tree lists a collision pair that the disk merged is
  `destination-collision` with reason `merged-on-checkout`: the inventory is incomplete and a transfer from it is
  refused. The name preflight reads the index and both trees, as [Files §8.2](pkf-0.17-files.md) requires.
- **Git LFS.** A file whose path a `filter=lfs` attribute matches, whose size is at most 1024 bytes, whose first
  line is exactly `version https://git-lfs.github.com/spec/v1`, and which has an `oid sha256:<64 hex>` line and a
  `size <n>` line, is an LFS pointer: its content is elsewhere. A complete transfer refuses it with `lfs-pointer`
  until the content is fetched (`git lfs pull`). The person MAY instead carry the pointer bytes as they are; the
  receipt then records `lfs: pointers-carried`. No import fetches LFS content without the person's consent, because
  a fetch is network access.

**Reading a commit directly** (an import from a remote with no checkout): the inventory comes from the commit's
tree. `040000` is `d`; `100644` is `f`; `100755` is `x`; `120000` is `entry-symlink`; `160000` is `entry-special`
(reason `submodule`). Blob bytes are taken as stored, with no filters. Dot entries follow §2.3 exactly as on disk.
This reading equals the working-tree reading exactly when no filter or line-ending conversion applies.

**Writing a commit** from a manifest (a Git destination, or history, §9.4): `d` becomes a tree, `f` a `100644` blob,
`x` a `100755` blob. Git cannot store an empty directory, so the writer adds a zero-byte `.gitkeep` blob to each
directory that would otherwise be empty. `.gitkeep` is a dot entry, outside the inventory, so the directory reads
back as an empty `d` and the tree hash is unchanged. A person's own `.gitkeep` files are host state like any other.
Git's tree hash is not the PKF tree hash: Git sorts directories as if their name ended in `/`, and hashes objects
differently. The PKF tree hash is always computed from the inventory.

### 4.4 Probing a destination

Before writing, a transfer probes what the destination can store, in a fresh probe directory beside the destination
that it removes afterwards, and records the results in the receipt:

| Probe | How | Consequence |
|---|---|---|
| Case sensitivity | Create `pkf-probe-A`; check whether `pkf-probe-a` exists | Case-insensitive: entries of one folder whose collision keys are equal are `destination-collision` |
| Normalisation | Create a name in NFC and one in NFD; list them; compare the bytes returned | A volume that rewrites names (HFS+ stores NFD) cannot keep a path's spelling: `path-unrepresentable`, reason `normalization` |
| Execute bits | Create a file, set the owner execute bit, `stat` it | None: §3.3 mode evidence applies; `x` entries give `modes-unverifiable` unless the receipt carries evidence |
| Names | Platform rules: Windows forbids `< > : " \ \| ? *`, controls, trailing dots and spaces, device names; maximum name and path lengths | Each failing path is `path-unrepresentable` with the reason ([Files §8.1](pkf-0.17-files.md) reasons) |
| Free space | The inventory's total size | Not enough: the transfer refuses before writing |

APFS treated all 16 probe pairs of the names test as one file, including `ß`/`ss`, `ﬁ`/`fi`, `İ`/`i̇` and two pairs
new in Unicode 16.0 (`proto/review6/names/`). A probe is evidence for one destination at one time; a later transfer
probes again. A store destination needs no file-system probe: it stores every representable path and every kind
exactly; the database probes of §5.11 apply instead.

## 5. The database encoding

In the database form **the database is the vault's source of truth.** It holds the inventory, the exact bytes of
every note and configuration file, the manifests and the head, in one `pkf-store/2` schema instance (Appendix S). The
bucket holds the bytes of every other file, addressed only by raw hash, and the optional bucket snapshots (§5.13).
The rows decoded from note bytes (`notes`, `note_props`, `links` …) are an index: dropping them and rebuilding from
the stored bytes gives the same rows (§5.11).

### 5.1 What lives where

| What | Where | Authoritative? |
|---|---|---|
| The descriptor | `store_meta` row `descriptor`; a copy at `pkf-store.json` in the bucket (§5.4) | the database row |
| The head | the `store_head` row (§5.6) | yes |
| Published heads | `store_heads` and `head_roots` (§5.6) | yes |
| Manifests: vault, host state, declared roots | `manifests`, whole or as deltas (§5.5) | yes |
| The current inventory | `entries`: one row per entry of the head's vault manifest (§5.2) | yes; it MUST equal the head's manifest |
| Bytes of notes and configuration (≤ 8 MiB) | `contents`, keyed by raw hash (§5.2) | yes |
| Bytes of every other file, host state and root files | bucket objects `objects/sha256/<hex>` (§5.3) | yes |
| Path terms of live notes | `store_path_terms` (§5.7) | yes; coordination, not rebuildable |
| Pins | `store_pins` (§5.10) | yes |
| Receipts and idempotency keys | `store_receipts` (§5.8) | yes; not rebuildable (§9.3) |
| Bucket snapshots | `snapshots/<seq>/` in the bucket (§5.13), indexed by `store_snapshots` | the bucket |
| Decoded rows | `store_index`, `notes`, `note_props`, `note_items`, `diagnostics`, `links`, `link_candidates`, and `entries.role` and `entries.path_key` (§5.11) | no: an index |
| Live-document state | outside `pkf-store/2` (§5.15) | not part of the vault |

### 5.2 The location rule and `contents`

**Where an entry's bytes are kept** follows from its path and size alone, so that every program computes the same
answer and a change of `ignore` globs or activation never moves bytes. A file entry is **database-located**
(`location = 'db'`) when its size is at most **8 MiB (8,388,608 bytes)** and at least one of these holds:
1. its name ends in `.md`;
2. its path starts with `plainkeep/`;
3. its name ends in `.base`.

Every other file entry is **bucket-located** (`location = 'bucket'`). The comparisons are on the stored bytes and
case-sensitive: `Scan.MD` and `board.canvas` are bucket-located. Directories have no location.

So every entry whose role (§2.7) is `note` or `config` and whose size is at most 8 MiB is database-located, and so
are ignored files and files under `plainkeep/` of those shapes, because roles can change while bytes stay where
they are. A note over 8 MiB is bucket-located; its decoded rows are built from the bucket (§5.11). The rule is also
the view `location_expected` of Appendix S, written in portable SQL.

**`contents`.** One row per distinct database-located byte string: `sha256` (the raw hash), `size`, `data` (the
exact bytes, as a byte string, never text) and `touched_at` (§5.10). A row is immutable apart from `touched_at`;
its key is its hash, so a writer inserts with `ON CONFLICT (sha256) DO UPDATE SET touched_at = excluded.touched_at`
and two entries with the same bytes share one row. A reader MUST verify a row's SHA-256 and size before trusting it
(`content-corrupt` on a mismatch). `data` holds bytes, not text: a note that is not valid UTF-8, or that contains
U+0000, is stored exactly like any other.

**`entries.location`** records where each file entry's bytes are. Readers MUST read from the recorded location. A
writer MUST record the location the rule gives; a recorded location that differs from it (an independent program
put a note in the bucket) is still read, and is reported `location-unexpected` (warning). Plainkeep then
**relocates** the bytes: it copies them to the expected location, verifies them, and runs
`UPDATE entries SET location = :expected WHERE path = :p AND sha256 = :h AND location = :found` in a transaction.
A relocation changes no byte, manifest or head: it is not a publication.

**Old manifests** do not record locations. A reader looking for a hash an older manifest names looks in the location
the rule gives for that path and size, and then in the other; because both are keyed by the raw hash, the bytes it
finds are the bytes the manifest names.

### 5.3 The bucket

A store's bucket lives at a **bucket root**: a bucket, a prefix in a bucket (`s3://acme-vaults/handbook/`), or a
local directory (§5.14). Under it:

```
pkf-store.json               a copy of the descriptor (§5.4)
objects/sha256/<hex>         one object per distinct byte string: bucket-located entries, host state, root files,
                             and the note contents that bucket snapshots export (§5.13)
snapshots/<seq>/             bucket snapshots (§5.13); <seq> is 20 decimal digits, zero-padded
```

- `<hex>` is the lowercase hexadecimal SHA-256 of the stored bytes. A reader MUST verify it, and the size the
  manifest gives, on every read before trusting the bytes (`object-corrupt` on a mismatch).
- An object is stored as exactly the file's bytes. The storage service may compress or encrypt at rest only where a
  read returns the exact bytes (§5.16).
- Keys are fixed. An implementation MUST NOT shard, rename or add a suffix to them, so that any program can find an
  object from a manifest line alone.
- The bucket is **addressed only by hash**. No program needs to list it to find the vault: hashes come from the
  database's manifests, or from a bucket snapshot's.
- Each store has its own bucket root. A service MAY share physical storage beneath (§5.16), but reads through one
  store's root MUST return that store's objects, and a take-out or independence test of one vault MUST NOT need
  access to another's.
- Host state (§2.4) and declared roots' captured files (§2.5) are always bucket-located: they are not vault entries,
  and only vault entries are kept in `contents`.

### 5.4 The descriptor

The **descriptor** names everything a program needs to read and write the store without plainkeep. Its JSON text is
the `store_meta` row `descriptor` (Appendix S.2); a copy is kept at `pkf-store.json` at the bucket root:

```json
{
  "pkf_store": 2,
  "storage": "0.17",
  "store_id": "st_q7m2c4kaa7dqe5bjc2d4",
  "vault_id": "pk_vf2c4kaa7dqe5bjc2d4m",
  "hash": "sha256",
  "database": {
    "schema": "pkf-store/2",
    "engine": "postgresql",
    "location": "op://Acme/handbook-db/connection"
  },
  "bucket": {
    "location": "s3://acme-vaults/handbook/",
    "access": "op://Acme/handbook-bucket/credentials"
  },
  "retention": { "keep_last": 100, "keep_days": 90, "keep_every_minutes": 60, "grace_hours": 24 },
  "snapshots": { "every_minutes": 15, "keep_last": 96, "keep_days": 90, "keep_every_minutes": 1440 },
  "created": "2026-12-10T09:00:00Z"
}
```

| Field | Rule |
|---|---|
| `pkf_store` | `2`. A reader that does not know the value MUST NOT write the store and SHOULD NOT read it (`store-unsupported`) |
| `storage` | The Storage part version that defines the layout |
| `store_id` | `st_` and 20 lowercase base32 characters, random. It names the store, never a note; it is not a PKF id |
| `vault_id` | The vault manifest's `id` when the vault has one, else `null`. Informational: the vault's own manifest wins |
| `hash` | `sha256` |
| `database` | The schema version, the engine (`postgresql` or `sqlite`) and a **location**: a description or a secret reference, **never a credential**. `null` only in a snapshot-only store (a backup store, §9.3), which has no database |
| `bucket` | The bucket root's **location** (a URL: `s3://`, `gs://`, `az://` or `file://`) and an optional `access`: a secret reference, **never a credential**. Required |
| `retention` | The head retention policy (§5.10). `grace_hours` is at least 24; `keep_every_minutes` is 0 (keep every head within `keep_days`) or more |
| `snapshots` | `null` (bucket snapshots off), or the snapshot policy (§5.13) |
| `created` | RFC 3339 UTC |

**Discovery.** A program that starts from the database reads `store_meta` and finds the bucket in
`bucket.location`. A program that starts from the bucket reads `pkf-store.json` and finds the database in
`database.location`, and the bucket snapshots under `snapshots/` (§5.13), which it can read without the database.

**Changes.** The descriptor is written once, when the store is created, and the bucket copy with a create-only put.
Only `retention`, `snapshots`, `database.location`, `bucket.access` and `bucket.location` may change later; any other
change is a migration to a new store (§7). `bucket.location` changes only after every object the live set (§5.10)
names has been copied to the new root and verified there. A change is an `UPDATE` of the `store_meta` row, then a
replace of the bucket copy conditional on its previous version. **The database row wins**: a bucket copy that differs
from it is reported `descriptor-mismatch` (warning) and rewritten.

### 5.5 Manifests in the database

Every manifest the store needs (the vault manifest of each retained head, its host manifest, its root manifests,
and every pinned manifest) is a row of `manifests`, keyed by its tree hash. A row stores the manifest in one of two
forms:

- **whole**: `base` is `NULL`, `depth` is 0, and `data` is the manifest's exact bytes;
- **delta**: `base` names another row, `depth` is the base's depth plus one, and `data` is a manifest delta:

```abnf
delta   = dmagic *change
dmagic  = %s"pkf-tree-delta/1" LF
change  = put / drop
put     = "+" ( dir-entry / file-entry )      ; §3.1: adds the entry, or replaces the base's entry at that path
drop    = "-" len ":" path LF                  ; removes the base's entry at that path
```

Changes are in strictly ascending byte order of their paths, each path at most once, and a `drop` names a path the
base has. **Applying** a delta takes the base manifest's entries (itself reconstructed if it is a delta), applies the
changes, and writes the result in §3.1's form. The result MUST be a valid manifest (§3.2) whose SHA-256 is the row's
`tree`; anything else is `manifest-invalid`. `manifest_bytes`, `entry_count` and `file_bytes` describe the whole
manifest, not the stored form.

- A reader MUST support both forms. A writer MAY store either; it MUST store a whole manifest when a delta's depth
  would exceed 32 (`CHECK (depth <= 32)`).
- A delta exists because flushes publish often (§5.12). A vault of 10,000 notes has a manifest of roughly 1 MB
  (about 100 bytes a line); a delta for one changed note is a few hundred bytes. (Estimates, not measurements. In this
  round's exercise, a delta that changed one entry, added one and removed one was 218 bytes against a 492-byte
  manifest.)
- The form is physical (§5.16). Every manifest a store exports, snapshots, compares or hashes is the whole manifest.
- A manifest a row names as `base` cannot be deleted while that row exists (a foreign key), so a chain is always
  complete. A missing manifest (a head, pin or base names a tree no row holds) is `manifest-missing`.

### 5.6 The head and head records

The **head** is the single `store_head` row: `seq`, `tree`, `term`, `state` and `updated_at`. Its `seq` names the
`store_heads` row that describes it. The head is the database's; there is no head in the bucket.

A **head record** describes one published head. It is the `store_heads` row with that `seq` (columns for the fields
programs query, and the full JSON object in `record`), plus a `head_roots` row per declared root. Its JSON form is
the same in a bucket snapshot's `head.json` (§5.13):

```json
{
  "pkf_head": 1,
  "seq": 42,
  "tree": "7eb4bee500834f732829bcc7f485c1b8a7be8e7e69bd99ee99922364efb1d844",
  "host": null,
  "roots": { "files": "0d1f…" },
  "previous": "c09007624b9aa3b37320f4cc1fbc8e55a8db3a41e287fb110743a72ade1018c0",
  "term": 3,
  "state": "active",
  "writer": "cloud-eu-1/worker-7",
  "actor": null,
  "actors": ["human:anna", "agent:claude-fable-5.2"],
  "at": "2026-12-10T09:30:00Z",
  "receipt": "rq_5d2…",
  "from": null,
  "moved_to": null
}
```

| Field | Rule |
|---|---|
| `seq` | The head's number. The first head of a store is 1; each publication adds exactly 1 |
| `tree` | The vault manifest's tree hash |
| `host`, `roots` | The host manifest's tree hash or `null`; a map from declared root name to root manifest tree hash (`{}` when none) |
| `previous` | The `tree` of head `seq − 1`, `null` for seq 1 |
| `term` | The publishing writer's term (§5.7) |
| `state` | `active`; `frozen` (no publication is accepted until a head with a higher term says `active`); or `moved` (authority has moved to `moved_to`; no further publication) |
| `writer` | The publishing program instance. A label, not a credential |
| `actor` | The one actor the change is attributed to ([Files §14](pkf-0.17-files.md)), or `null` |
| `actors` | Optional. Every actor whose changes the publication contains, ordered by actor string; set by a flush, whose receipt lists them ([Operations §8.11](pkf-0.17-operations.md)). When it has exactly one member, `actor` equals it |
| `at` | RFC 3339 UTC time of publication, by the writer's clock |
| `receipt` | The operation receipt id the publication applied ([Operations §6](pkf-0.17-operations.md)), or `null` |
| `from` | On the first head of a transfer destination: `{store or location, seq, tree}` of the pinned source; else `null` |
| `moved_to` | With `state: moved`: a location description of the new authority (no credentials) |
| `device` | Optional, bucket snapshots of a backup only: the tree hash of the engine's recovery manifest ([Core r17 §8](../engine/core-r17.md)) |

Head records are immutable. Readers ignore fields they do not know. The current head is the `store_head` row; the
head record with the greatest `seq` is always the current head's.

### 5.7 Authority, terms and fencing

**The database is the authority.** A publication advances the head in one transaction (§5.8) with a
compare-and-swap:

```sql
UPDATE store_head
   SET seq = :expected_seq + 1, tree = :tree, term = :term, state = :state, updated_at = :at
 WHERE one_row = 1 AND seq = :expected_seq AND term <= :term AND state = 'active'
RETURNING seq;
```

One returned row means the publication won; none means the head moved, the term is stale or the store is not
active, and the writer rolls back. A writer that takes authority with a state other than `active` (a freeze or a move,
§7.3) uses the same statement with `:state`. On PostgreSQL, under the default `READ COMMITTED` isolation, a second
writer's `UPDATE` waits for the first writer's transaction and then re-checks its `WHERE` against the committed
row; on SQLite a writer opens the transaction with `BEGIN IMMEDIATE`, so writers queue on the database lock. Both
behaviours were exercised in this round (§10.2).

**Terms.** Every head carries a term, the **store term**. A writer MUST NOT publish when the current head's term is greater than its
own, or when its state is not `active` (`head-fenced`). A writer or a transfer that takes authority publishes a head
with a higher term (and, during a switch, `state: frozen`), so every writer that read an older head loses its
compare-and-swap and then sees the newer term. This is the store's **fencing at the point of effect**: Operations
level 2 presents the writer's term ([Operations §7.8](pkf-0.17-operations.md)) and the store refuses a stale one
(`head-fenced` here; Operations reports it as `term-stale`). How a writer obtains a term (a lease on a node, the
hosted service's scheduler) is Core's ([Core r17 §§4.6, 11.2](../engine/core-r17.md)).

**Path terms.** While a live note's session is open, its path is an authority with its own term, the **session
term**, held by the live service as the path's session writer ([Operations §§7.8, 8.4](pkf-0.17-operations.md)). In
the database form the path terms are rows of `store_path_terms`: `path`, `term`, `state` (`session` while a session
writer holds the path, `released` after) and `holder` (the session writer's label, `NULL` when released). A row is
never deleted, so a path's term only grows.
- **Grant** (opening a session, or a successor taking over a lost one). The context's owner runs, in one transaction,
  the **head lock** and an increment:

  ```sql
  UPDATE store_head SET term = term WHERE one_row = 1 AND term <= :store_term AND state = 'active' RETURNING seq;
  INSERT INTO store_path_terms (path, term, state, holder, changed_at) VALUES (:path, 1, 'session', :holder, :at)
    ON CONFLICT (path) DO UPDATE SET term = store_path_terms.term + 1, state = 'session',
                                     holder = excluded.holder, changed_at = excluded.changed_at
  RETURNING term;
  ```

  The head lock changes nothing but takes the head row's lock (and, on SQLite, `BEGIN IMMEDIATE` the database lock),
  so grants and publications serialise; no returned row from it is `head-fenced`. The returned `term` is the session
  term. A take-over is the same statement: the term rises and the old holder is fenced.
- **Release** (closing a session) by the holder, under its term; no returned row means the term is stale:

  ```sql
  UPDATE store_path_terms SET term = term + 1, state = 'released', holder = NULL, changed_at = :at
   WHERE path = :path AND term = :session_term AND state = 'session' RETURNING term;
  ```

- **Check.** Every publication (§5.8), after its compare-and-swap and in the same transaction, reads
  `SELECT path, term FROM store_path_terms WHERE state = 'session' AND path IN (…)` for every path it writes (each
  created, changed or deleted entry, and both paths of a rename). For each returned row the writer MUST present that
  path's term; otherwise it rolls back and the outcome is `term-stale`, and a level-2 writer forwards the write to the
  session writer ([Operations §8.4](pkf-0.17-operations.md)). A path with no row, or a `released` row, needs no path
  term. A flush presents both the store term and the path's session term.
- **Rename** of a held note by its session writer releases the old path's row (term + 1) and moves the session to the
  new path with a term above both the session term and any earlier term at the new path, in the rename's own
  publication; the receipt reports the term now held:

  ```sql
  UPDATE store_path_terms SET term = term + 1, state = 'released', holder = NULL, changed_at = :at
   WHERE path = :old AND term = :session_term AND state = 'session' RETURNING term;
  INSERT INTO store_path_terms (path, term, state, holder, changed_at) VALUES (:new, :session_term + 1, 'session', :holder, :at)
    ON CONFLICT (path) DO UPDATE SET term = CASE WHEN store_path_terms.term >= excluded.term
                                                 THEN store_path_terms.term + 1 ELSE excluded.term END,
                                     state = 'session', holder = excluded.holder, changed_at = excluded.changed_at
  RETURNING term;
  ```

Path terms are coordination state, like `store_receipts`: not part of the logical vault, never transferred, and kept
by the database backup (§9.3). An independent program (§6.2) does not read them: it runs with plainkeep and the live
service stopped, and if a session is open anyway its write is an outside edit, which the session merges
([Operations §8.8](pkf-0.17-operations.md)). On a folder store the path terms are Core's lease state
([Core r17 §§4.6, 7](../engine/core-r17.md)). These statements ran on both engines in this round (§10.2).

### 5.8 The commit protocol

A **publication** applies one plan's changes ([Operations §§4, 7](pkf-0.17-operations.md)), or one flush of a live
document ([Operations §8.7](pkf-0.17-operations.md)), to the current head. It is the database-store commit of
[Operations §7.4](pkf-0.17-operations.md):

1. **Read the head**: `seq` N, tree T, term, state. Refuse with `head-fenced` if the writer's term is older or the
   state is not `active`.
2. **Compute** the new vault manifest T′ from T's manifest and the plan's new bytes (§5.12), and the location of
   every new or changed file entry (§5.2).
3. **Put bucket objects.** For each bucket-located file entry of T′ whose object T does not reference, put the
   object **unconditionally** (a put of identical bytes is harmless and refreshes the object's age for §5.10), and
   verify it: its size and its SHA-256, by reading it back or from a full-object SHA-256 checksum the storage service
   computes and guarantees. An object T references needs no put.
4. **Commit one transaction** (SQLite: `BEGIN IMMEDIATE`; PostgreSQL: `BEGIN`), in this order:
   1. the compare-and-swap of §5.7, first, so a lost swap fails before any other work and concurrent writers queue
      on the head row; no returned row: roll back and go to the lost-swap rule below;
   2. the path-term check of §5.7 for every path the publication writes; a missing or stale path term: roll back
      (`term-stale`);
   3. the bytes check of every step ([Operations §§5.3, 7.4](pkf-0.17-operations.md)): each step's path still has
      its base raw hash in `entries`; otherwise roll back and rebase or contest, as for a lost swap;
   4. insert each new database-located byte string into `contents` (or refresh `touched_at` of an existing row);
   5. update `entries`: insert, update or delete the rows that changed, with their `location`;
   6. insert T′ into `manifests` (whole or as a delta, §5.5), with `ON CONFLICT (tree) DO NOTHING`; likewise a new
      host or root manifest;
   7. insert the head record N+1 into `store_heads`, and its `head_roots` rows;
   8. **plainkeep:** update the decoded rows of every changed path, recompute the rows that depend on the inventory
      (§5.11), and set `store_index` to N+1. An independent program MAY leave this out (§6.2);
   9. **plainkeep:** insert the request's receipt into `store_receipts`, so an applied outcome and its publication
      commit together;
   10. commit.
5. **Acknowledge** the publication. A bucket snapshot of N+1, if policy asks for one, follows asynchronously (§5.13).

Step 3 and the transaction MUST finish within half of `grace_hours` from step 1; otherwise the writer restarts from
step 1 and re-verifies its objects. On a **lost swap** (`head-stale`, info) the writer reads the new head N′: an edit
that [Operations §4](pkf-0.17-operations.md) declares rebaseable is recomputed against N′'s bytes and retried from
step 2, reusing its objects; any other edit ends with the outcome Operations §5 gives (`contested`). Retries are
bounded (default 5). A live document's flush is a checked write whose precondition is the raw hash of the store
state (the last flush, or an outside edit merged since); a flush whose bytes check fails meets an outside edit, which
the session merges before it flushes again ([Operations §§8.7–8.8](pkf-0.17-operations.md)).

**A flush is one transaction.** Contents, entries, manifest, head and decoded rows of a flush commit together or not
at all. A reader therefore never sees a flushed note whose decoded rows describe other bytes, and a crash during a
flush leaves the previous head and its rows.

**Crashes.** A crash before the commit publishes nothing: readers keep seeing N; the bucket objects left behind are
collected by §5.10. A crash after the commit has published: the head, the record and (for plainkeep) the receipt are
in the database, and a retry of the same request returns the recorded outcome
([Operations §6](pkf-0.17-operations.md)). The one uncertain case is a commit whose acknowledgement the writer did not
receive: it reads `store_receipts` (or, for an independent program, `store_heads`) to learn which. Every reader
therefore sees either the old head or the complete new one.

### 5.9 Reading the database form

A reader reads `store_head` and the head's `store_heads` row, reconstructs the vault manifest from `manifests`
(applying deltas, §5.5), verifies its SHA-256 and validity (§3.2), and reads bytes as it needs them: a
database-located entry from `contents` by its hash, a bucket-located one from `objects/sha256/<hex>`, verifying each.
Manifests and bytes are immutable and keyed by hash, so a reader that works from the manifest reads one consistent
state whatever its isolation level; the retention grace (§5.10) keeps them while it reads.

A reader that reads the mutable tables (`entries` and the decoded rows) instead MUST read them and `store_head` in one
read transaction with snapshot isolation: on PostgreSQL `REPEATABLE READ` or `SERIALIZABLE`; on SQLite one read
transaction in WAL mode. Otherwise it can see rows of two heads. A reader never treats a manifest as current unless
the head or a pin names it.

### 5.10 Retention, pins and garbage collection

**Pins.** A pin is a set of `store_pins` rows with one `pin_id` (one row per pinned tree), inserted in one
transaction and removed by deleting them. `reason` is one of `transfer`, `backup`, `history`, `person`, `retention`,
`snapshot`; `pin_by` names the actor or program; a pin whose `until_at` is in the past is ignored. Transfers (§7),
backups (§9.3) and bucket snapshots in progress (§5.13) pin their source manifests.

**Retained heads.** Given the descriptor's `retention`:
1. the current head;
2. the newest `keep_last` head records;
3. among head records whose `at` is within `keep_days`, the newest in each interval of `keep_every_minutes`
   (intervals aligned to 00:00 UTC; with `keep_every_minutes` 0, every one);
4. every head record superseded less than `grace_hours` ago.

The third rule exists because flushes publish often (§5.12): at one flush every 30 seconds, a busy day publishes
thousands of heads. Head records outside retention MAY be deleted, oldest first; the current head's record never is.
Deleting a head record deletes its `head_roots` rows.

**Live set.**
- *Manifests*: every manifest a retained head record names (`tree`, `host_tree`, `head_roots`, `device`), every
  manifest a pin names, and every manifest in the `base` chain of one of those.
- *Contents*: every hash that a file entry of a live vault manifest names, and every hash in `entries`.
- *Objects*: every hash that a file entry of a live manifest (vault, host or root) names, every hash in `entries`,
  and every hash that the manifests of a retained bucket snapshot (§5.13) name.

**Collection.** A collector MAY delete a manifest row, a `contents` row or a bucket object only when it is outside the
live set **and** older than `grace_hours`: for a `contents` row, by `touched_at`; for an object, by the age the
storage service reports. It reads the current head before and after computing the live set, and recomputes if the
head moved. It deletes a `contents` row with a statement that re-checks its condition under the row lock:

```sql
DELETE FROM contents
 WHERE sha256 = :h AND touched_at < :cutoff
   AND NOT EXISTS (SELECT 1 FROM entries WHERE sha256 = :h);
```

A writer that reuses a byte string refreshes `touched_at` in its own transaction (§5.8 step 4.4), so a collector and a
writer that meet on one row serialise on it: on PostgreSQL the later statement waits and re-checks; on SQLite they
cannot overlap. Manifests are deleted after the head records that name them (foreign keys enforce the order). A
collector does not need writer authority. Together with §5.8's deadline and unconditional puts, this keeps every byte
a publication relies on: a byte string referenced by the head the writer read stays live for at least `grace_hours`
after that head is superseded, and one the writer put or touched is younger than `grace_hours` when its head is
published. (The race between a collector and a writer is reasoned here, not yet tested: `staged`.)

### 5.11 The decoded index

The decoded rows are a relational index of the current head, defined by Part 4 of **Appendix S**. One schema instance
holds one vault: one SQLite file, or one PostgreSQL schema. A service that keeps many vaults in one database MUST
present each vault as exactly this schema (for example one PostgreSQL schema per vault) for take-out and for the
independence test.

**What is decoded.**

| Tables and columns | What they hold |
|---|---|
| `store_index` | Which head the decoded rows as a whole reflect, and the codec and resolver versions |
| `entries.role`, `entries.path_key` | The role (§2.7) and the collision key of each entry. `NULL` means not yet decoded |
| `notes`, `note_props`, `note_items`, `diagnostics` | Each note and configuration file decoded by the Files codec |
| `links`, `link_candidates` | Each link occurrence with both link functions |

**The rebuild rule (normative).** Dropping the decoded tables, creating Part 4 of Appendix S afresh, setting
`entries.role` and `entries.path_key` to `NULL`, and rebuilding from the head's stored bytes (`contents`, and the
bucket for notes and configuration over 8 MiB) with the same codec and resolver versions, MUST give **identical
rows** in every decoded table and column: compared as sorted multisets of rows, column by column, with `NULL`
distinct from every value, excluding only `store_index.indexed_at`. This is conformance vector
`storage/rebuild-identity` (§10.1). A difference is `index-diverged`: the index is untrusted until rebuilt. The
decoded rows never feed back into the bytes: an `UPDATE` of `notes` or `note_props` by any program changes nothing in
the vault and is overwritten at the next reconcile.

**When decoded rows are older than their bytes.** A program that publishes without plainkeep (§6.2) changes
`contents`, `entries`, `manifests` and the head, and may leave the decoded rows as they were. Staleness is detected
from the rows themselves:
- **per path**: `notes.raw_hash` is the raw hash of the bytes the row was decoded from. A row whose `raw_hash`
  differs from `entries.sha256` for its path is **stale**; an entry whose `role` or `path_key` is `NULL` is
  **undecoded**; a `note` or `config` entry with no `notes` row is **missing**; a `notes` row whose path is no longer
  a `note` or `config` entry is an **orphan**. The view `decode_pending` (Appendix S) lists them all;
- **for the inventory**: `store_index.seq` lower than the head's `seq` means rows that depend on the whole inventory
  (link resolutions, link candidates, roles, name-collision diagnostics) may be stale (`index-stale`, info).

**The reconcile rule (normative).** On start, and whenever the head's `seq` is greater than `store_index.seq`,
plainkeep reconciles before it serves decoded rows as current:
1. **Verify the head.** Reconstruct and verify its manifest (§5.5). Compare `entries` with it (path, kind, size,
   hash). A difference is `inventory-diverged`: the manifest wins, `entries` is rewritten from it with the locations
   where the bytes are found, and the paths are reported.
2. **Verify the changed bytes.** For every entry that differs between the manifest of `store_index.tree` and the
   head's: its `contents` row or bucket object exists and hashes to its key. A missing one is `content-missing` or
   `object-missing`, a wrong one `content-corrupt` or `object-corrupt`; each holds adoption of the head until
   repaired, and queries say the index is behind.
3. **Check locations** (`location_expected`): each difference is `location-unexpected`, and is relocated (§5.2).
4. **Re-derive roles.** If `plainkeep/vault.md` changed between the two heads, re-derive every entry's role (its
   `ignore` globs and activation decide roles); if the codec or resolver version changed, rebuild by the rebuild rule.
5. **Re-decode** every path in `decode_pending` (`decode-stale`, info, per path): delete orphans, set `role` and
   `path_key` of undecoded entries, and decode stale and missing ones from their bytes.
6. **Recompute inventory-dependent rows** for every entry an added, removed or renamed path can affect: at least each
   link occurrence whose link text could now resolve to an added path or did resolve to a removed one
   ([Files App. L](pkf-0.17-files.md)), and each name-collision diagnostic in a folder that gained or lost an entry.
   An implementation MAY recompute every such row.
7. **Set `store_index`** to the head, in the same transaction as the last rows of step 6.

After step 7 the decoded rows MUST equal a rebuild. The change is an outside edit to plainkeep: it invalidates
pending preconditions on the changed entries ([Core r17 §4.5](../engine/core-r17.md)), an open live document of a
changed note merges it ([Operations §8.8](pkf-0.17-operations.md), `outside-edit-merged`), and a head with no receipt is
an observed change (`attribution-observed`, §9.2). Step 6 is not optional: this round's exercise showed that
re-decoding only the pending paths leaves a link in an unchanged note unresolved after its target was added, where a
rebuild resolves it (§10.2).

**Rows.** The columns are listed in Appendix S. In summary:
- `entries`: one row per inventory entry of the current head: `path` (as stored), `kind`, `size`, `sha256` (the raw
  hash), `location` (§5.2), `parent`, `name`, `path_key` (the collision key of the whole path, Files App. N) and
  `role` (§2.7). `path`, `kind`, `size`, `sha256`, `location`, `parent` and `name` are part of the publication;
  `path_key` and `role` are decoded.
- `notes`: one row per entry whose role is `note` or `config`. `id` is the note's id as Files §12 recognises it
  (`NULL` when absent, malformed, or the vault's identity namespace is not active): **the id is nullable** and an
  id-less note is first-class. `type` is the header's `type` value when it is text. `header_json` is the canonical
  JSON of the readable header map (Files App. C step 1), `NULL` when there is no readable map; `body` is the body's
  decoded text, exactly as in the file; `header_start`, `header_end` and `body_start` are byte offsets into the raw
  bytes, so an edit can patch the original source range (§5.12). `content_hash` and `revision` are Files §7's;
  `raw_hash` is the hash of the bytes the row was decoded from, equal to the entry's `sha256` once reconciled. A file
  that is not valid UTF-8, or whose text contains U+0000 (which PostgreSQL text cannot hold), has `text_state`
  `invalid-utf8` or `contains-nul`, `header_state` `undecodable`, and `NULL` header and body: its exact bytes are in
  `contents` like any other.
- `note_props` and `note_items`: one row per header key, and one per list item, with exact values: `v_text`,
  `v_bool`, `v_exact` (the exact decimal text of Files App. C1), `v_num` (the nearest binary64, ties to even; may
  round) and `v_num_key` (an order-preserving text key for exact numbers, Appendix S.3). An unsupported value has
  kind `unsupported` and its source spelling in `v_text`.
- `links` and `link_candidates`: Files App. R's link occurrence result, one row per occurrence in document order.
- Views: `ids_contested` (ids that two or more notes carry), `path_collisions` (collision keys shared by two or
  more entries), `objects_referenced` (hashes of bucket-located entries), `contents_missing`, `location_expected`
  and `decode_pending`.

[Query §6](pkf-0.17-query.md) compiles level-1 filters to these tables and columns. Every table and column Query
0.16 read from `pkf-store/1` is unchanged in name, type and meaning, except that `entries.role` may be `NULL` while
an entry is undecoded; an evaluator answers only from rows reconciled to its snapshot ([Query §2.1](pkf-0.17-query.md)).
The changes from `pkf-store/1` are listed in Appendix S.4.

**Placement and verification.**
- A SQLite `pkf-store/2` database lives outside every folder a sync service replicates and never on FAT32 or exFAT;
  it uses WAL. On iCloud, `-wal` and `-shm` were uploaded as separate files, the `-wal` as snapshots taken in the
  middle of an append, and a hot rollback journal reached the server while its transaction was open
  ([Core r17 §3](../engine/core-r17.md)). Now that the database holds the notes, this rule protects the vault itself.
- A PostgreSQL database for `pkf-store/2` MUST use the `C` collation, so that text compares by code point as in
  SQLite. The probe `SELECT CASE WHEN 'B' < 'a' THEN 1 ELSE 0 END` returns 1 under `C`; any other result is
  `collation-not-c` and the database is not used. (This round: 1 under `C`, 0 under `en_US.utf8`.)
- Before writing, an implementation compares the live schema with one built from Appendix S (tables, columns, types,
  constraints, indexes and views). Any difference is `schema-mismatch`. In the decoded tables (Part 4) the index is
  untrusted, and repair builds them afresh, rebuilds them, and keeps the damaged ones for inspection. In Parts 1–3 the
  store is not written at all until a person repairs or migrates it: those tables are the vault.
- An implementation MAY add its own tables and views named with the prefix `x_`; Core's engine tables carry the
  prefix `x_core_` ([Core r17 §4.7](../engine/core-r17.md)), live-document state the prefix `x_core_live_` (§5.15). It
  MUST NOT add columns to, or remove columns from, Appendix S's tables. Schema verification ignores prefixed tables.
- Core's index of a folder-form vault reuses `entries` and the decoded tables (Parts 3–4 of Appendix S) and the views
  over them, without the byte, manifest and head tables; there, `entries.location` is `NULL`
  ([Core r17 §4.7](../engine/core-r17.md)). In a store, every file entry has a location.

### 5.12 Notes written in the database form

The database never invents a representation of a note. Every change is new bytes:
- **A new note** is written with the **canonical serialisation** of [Files §13.2](pkf-0.17-files.md) (key order
  from the template, then the type's property order, then insertion order; block lists for non-empty lists, `[]`
  for empty ones; Appendix H's quoting; LF; exactly one final newline; exact fences).
- **A structured edit** (a key patch, a list add or remove, a section append) reads the note's exact bytes, applies
  the Files narrow write ([Files App. H5](pkf-0.17-files.md)) at the original source range, and stores the new exact
  bytes as a new `contents` row. Untouched lines, comments, line endings, the byte-order mark and the list style of
  the key are kept. A rebaseable edit's precondition and recomputation follow [Operations §4](pkf-0.17-operations.md).
- **A body replacement** carries the whole-file raw-hash precondition ([Operations §4](pkf-0.17-operations.md)).
- **A flush** of a live document writes the document's whole file text as the note's new bytes, through the checked
  write, with the store state's raw hash as its precondition ([Operations §8.7](pkf-0.17-operations.md)). The session
  flushes after 2 s idle, at least every 30 s while edits arrive, when the last participant leaves, and before any
  transfer, backup, bucket snapshot or Git-bridge pin. Each flush is one publication (§5.8).
- The rows of `notes`, `note_props`, `note_items` and `links` are then derived from the new bytes, never the
  reverse.

A folder editor that later receives the vault sees exactly the patched or flushed bytes.

### 5.13 Snapshots to the bucket

A store MAY export a published head to the bucket as a **bucket snapshot**: the head's manifests and every byte they
name, in a layout that needs neither the database nor plainkeep to read. With the bucket snapshots alone, a program
can restore the vault as it was at each snapshot.

**Layout.** Under the bucket root (§5.3):

```
snapshots/<seq>/head.json              the head record of <seq> (§5.6), exactly as store_heads.record holds it
snapshots/<seq>/vault.pkf-tree         the vault manifest, whole; its SHA-256 is head.json's "tree"
snapshots/<seq>/host.pkf-tree          the host manifest, when "host" is not null
snapshots/<seq>/roots/<name>.pkf-tree  each declared root's manifest
objects/sha256/<hex>                   every file those manifests name: notes and configuration included
```

`<seq>` is the head's `seq` in 20 decimal digits, zero-padded. Note contents are exported into the same
`objects/sha256/` namespace as the bucket-located files, so snapshots share every unchanged byte string with each
other and with the store. Manifests are always whole in a snapshot, never deltas.

**Export.** To snapshot head N:
1. Pin N's manifests (`reason: snapshot`).
2. For every file entry of N's manifests, ensure the object exists in `objects/sha256/`: put each database-located
   byte string from `contents` that is not yet there, unconditionally, and verify it (size and SHA-256); check that
   each bucket-located object exists with the manifest's size.
3. Put each manifest file with a create-only put, and verify it.
4. Put `head.json` **last**, with a create-only put. Its presence publishes the snapshot.
5. Insert the `store_snapshots` row and remove the pin.

A snapshot directory without `head.json` is incomplete: readers ignore it, and a collector removes it after
`grace_hours`. Two exporters of the same head write identical bytes, so a lost race is harmless. Live documents of
the store are flushed before an export (§5.12); a snapshot holds flushed bytes only.

**Reading a snapshot.** List `snapshots/`, take the greatest `<seq>` (or the one wanted) that has `head.json`, read
`vault.pkf-tree`, verify that its SHA-256 equals `tree` and that it is valid (§3.2), then fetch and verify every object
it names. This is the whole procedure; the descriptor copy `pkf-store.json` says which store the snapshots belong to.
A snapshot is a complete, self-describing copy of the vault at that head, and a take-out (§7.1) MAY be served from it.

**Policy.** The descriptor's `snapshots` member (§5.4): `every_minutes` (export the current head when it changed and
the newest snapshot is at least this old), and `keep_last`, `keep_days`, `keep_every_minutes` with the meaning of
§5.10's rules 2–3 applied to snapshots. A transfer, a take-out or a backup MAY also export the head it pins. **A5
exports bucket snapshots by default** with the policy shown in §5.4: at most every 15 minutes while the vault
changes, and before every take-out and transfer. Removing a snapshot deletes `head.json` first, then its manifest
files; its objects are then collected by §5.10.

A bucket snapshot protects the vault against loss of the database, not against loss of the bucket (§9.1).

### 5.14 A directory as a bucket

A bucket root MAY be a local directory: the layout of §5.3 as files. This is how local stores, backups (§9.3),
tests and the kit's reference script use the database form. A create-only put is an exclusive create or a `link()` of
a fully written and fsynced temporary file onto the final name; an object, a manifest file or a `head.json` is
published by writing a temporary file, fsyncing it and renaming it with no replace, then fsyncing the directory.

### 5.15 Live-document state

A store whose notes are edited live has **live-document state**: for each live note, its Automerge document (the
whole file text as one collaborative string, and the last flush's path, raw hash and heads), the automerge-repo
sync state, changes not yet flushed, agents' branches, keystroke-level history, and the **live map**: for each live
note, the path, the document's URL, the session state and term, the last flush and the store state
([Operations §§8.2, 8.4, 8.11](pkf-0.17-operations.md), [Core r17 §7](../engine/core-r17.md)). It is host state of
Core's live service, not part of `pkf-store/2`:
- **Where it lives.** In the database form, in the same database as the store: the live map and the documents'
  storage (Core's live service uses `samod`, whose storage is a key/value interface with range loads,
  [Core r17 §7](../engine/core-r17.md)) in tables whose names start with `x_core_live_`, or in a separate PostgreSQL
  schema of the same database. Never in an Appendix S table, and never under an unprefixed name. Schema verification
  and every `pkf-store/2` reader ignore it. The session terms themselves are the store's (`store_path_terms`, §5.7),
  because publications check them; the live map records the term it holds.
- **Never part of the logical vault.** The vault is the flushed bytes. A reader, an independent program, a transfer, a
  bucket snapshot, a PKF backup and a take-out see flushed bytes only. No note carries a document id or any CRDT data
  ([Files §5](pkf-0.17-files.md)).
- **What its loss costs.** Dropping it loses the changes made since each note's last flush (bounded by the flush rule
  of §5.12) and the keystroke history; the vault is intact. A database backup (§9.3) captures it with the store, so a
  restore of the whole database restores it too.
- **What may leave.** Only the opt-in history set (§2.4), at export or take-out.

### 5.16 What the store may change

The store's physical form is free where a read returns the exact bytes: compression and encryption at rest by the
storage service or the database (bucket server-side encryption, PostgreSQL TOAST compression, an encrypted volume),
bucket versioning, replication across regions, physical deduplication beneath the bucket roots, the database's
physical layout, row order and indexes, whether a manifest row is whole or a delta (§5.5), and the relocation of an
entry between `contents` and the bucket (§5.2). **Client-side encryption of objects or of `contents` is outside
`pkf-store/2`**: it would stop an independent program reading the store, so it needs its own profile and its own
independence test.

## 6. The independence test

The movement at [interoperable.md](https://interoperable.md) counts a format only when it is the tool's working
data, in a location the user chooses, readable and writable by other programs, with a published schema for any
database ([Suite §2](pkf-0.17.md)). PKF makes that a test. An implementation claiming `store-folder` or
`store-database` MUST pass the matching part, and its claim document names the run ([Suite §3.2](pkf-0.17.md)).

### 6.1 The folder form

1. Stop every plainkeep process for the vault: no engine, no bridge, no node, no lease held, no live session.
2. With programs that contain no plainkeep code (a text editor, a shell, Obsidian without the plugin), and in the
   person's chosen location: edit a note's body, add a property to another note's header, add an asset, delete a
   note, create an empty folder, and rename a note.
3. Restart plainkeep. It MUST observe each change as an outside edit ([Core r17 §4.5](../engine/core-r17.md)), with
   no write of its own to any changed file, no id minted, and no rename; after catch-up its index MUST equal a
   rebuild ([Core r17 §4.7](../engine/core-r17.md)).

### 6.2 The database form

1. Stop plainkeep and, for A5, the hosted service's writers and live sessions for the store. Live sessions flush
   when they close (§5.12).
2. Using only Appendix S, §§5.2–5.7, `pkf-tree/2` (§3), an SQL client for the database, an object-store client (or
   file tools for a directory bucket) and a SHA-256 tool, with no plainkeep code and no plainkeep service:
   - **read**: read the head, reconstruct and verify its manifest, read and verify every entry's bytes from
     `contents` or the bucket, and materialise the vault into a fresh folder whose tree hash equals the head's
     `tree`;
   - **write**: change one note's bytes, add one file and delete one file, and publish head `seq + 1` with a term
     no lower than the current one, by the single-transaction procedure below. The program need not touch any
     decoded table, and leaves `role` and `path_key` of new entries `NULL`.
3. Restart plainkeep. It MUST pick up the new head, reconcile by §5.11 (`index-stale` and `decode-stale` until then),
   serve the edit, and its decoded rows MUST then equal a rebuild.

**Reading, in SQL** (inside one read transaction, §5.9):

```sql
SELECT h.seq, h.tree, r.host_tree FROM store_head h JOIN store_heads r ON r.seq = h.seq;
SELECT tree, base, data FROM manifests WHERE tree = :tree;   -- follow base until NULL, then apply the deltas (§5.5)
SELECT path, kind, size, sha256, location FROM entries ORDER BY path;
SELECT data FROM contents WHERE sha256 = :h;                 -- location 'db'; 'bucket': objects/sha256/<h>
```

**Writing, in SQL.** The new bytes of a bucket-located file are put and verified first (§5.8 step 3); here, a PDF.
Then, as one transaction, with every value bound as a parameter (`:bytes` and `:manifest` as byte strings):

```sql
BEGIN;                                       -- SQLite: BEGIN IMMEDIATE;
-- 1. Advance the head first. No row returned: ROLLBACK, re-read the head and start again.
UPDATE store_head
   SET seq = :n + 1, tree = :new_tree, term = :term, state = 'active', updated_at = :at
 WHERE one_row = 1 AND seq = :n AND term <= :term AND state = 'active'
RETURNING seq;
-- 2. The note's new exact bytes.
INSERT INTO contents (sha256, size, data, touched_at) VALUES (:h, :size, :bytes, :at)
  ON CONFLICT (sha256) DO UPDATE SET touched_at = excluded.touched_at;
-- 3. The inventory: the changed note, the added file, the deleted file.
UPDATE entries SET size = :size, sha256 = :h, location = 'db' WHERE path = 'Projects/Roof.md';
INSERT INTO entries (path, kind, size, sha256, location, parent, name, path_key, role)
  VALUES ('Projects/plan.pdf', 'f', :pdf_size, :pdf_hash, 'bucket', 'Projects', 'plan.pdf', NULL, NULL);
DELETE FROM entries WHERE path = 'Projects-old.md';
-- 4. The new manifest, whole (or a delta on :old_tree with depth + 1, section 5.5).
INSERT INTO manifests (tree, base, depth, data, manifest_bytes, entry_count, file_bytes)
  VALUES (:new_tree, NULL, 0, :manifest, :manifest_len, :entry_count, :file_bytes)
  ON CONFLICT (tree) DO NOTHING;
-- 5. The head record, carrying the host and root manifests forward.
INSERT INTO store_heads (seq, tree, host_tree, previous_tree, term, state, writer, actor, at, receipt, record)
  SELECT :n + 1, :new_tree, host_tree, tree, :term, 'active', 'shell', NULL, :at, NULL, :record_json
    FROM store_heads WHERE seq = :n;
INSERT INTO head_roots (seq, root_name, tree) SELECT :n + 1, root_name, tree FROM head_roots WHERE seq = :n;
COMMIT;
```

The new manifest is computed by the program: the head's manifest with the note's line changed (new size and hash),
the PDF's line added and the deleted file's line removed, in byte order (§3.1); `:new_tree` is its SHA-256.
`:record_json` is the head record of §5.6. The foreign keys from `store_head` and `store_heads` to their rows are
deferred to the commit, so the order inside the transaction is free; the order above is the recommended one. On
SQLite, a program that does not set `PRAGMA foreign_keys = ON` leaves the decoded rows of the deleted note behind;
the reconcile rule removes them as orphans. This procedure, with a delta manifest, a stale compare-and-swap and the
restart that follows, ran on SQLite 3.54.0 and PostgreSQL 17.11 in this round, and so did the listing above exactly
as printed, with its parameters bound (§10.2).

**The restart rule** is §5.11's reconcile rule: plainkeep finds the head ahead of `store_index`, verifies it,
re-decodes every path whose decoded rows are older than its bytes (`notes.raw_hash` differs from `entries.sha256`),
decodes undecoded and missing entries, removes orphans, recomputes the inventory-dependent rows, and then equals a
rebuild.

### 6.3 What A5 must offer

The hosted service (A5) meets the movement's rule in two ways, and MUST offer both to every organisation:
- **A store the customer owns, as an option.** The organisation supplies a database (PostgreSQL) and a bucket that it
  controls. The service writes `pkf-store/2` there, its live-document state in prefixed tables or a separate schema
  (§5.15). The organisation can run §6.2 at any time, can revoke the service's access at any time, and keeps a
  complete vault when it does: every flushed note is in its database, every other file in its bucket. The service
  MUST NOT require an encryption key the organisation cannot use for this option.
- **Complete take-out at any time** (§7.1), self-service, with no support request: as an archive (§7.5), as a Git
  repository (§4.3, with history if asked, §9.4), as a copy of the store into the organisation's own database and
  bucket, or as a copy of the bucket snapshots (§5.13). A take-out is verified against the tree hash and does not
  depend on the service continuing to run once it is in hand: an archive and a bucket snapshot verify with standard
  tools.

## 7. Transfer

### 7.1 Kinds of transfer

| Transfer | From → to | Authority |
|---|---|---|
| **Import** | folder or Git (A0–A4) → database form (A5) | moves, or copies if the person keeps working in the folder |
| **Export** | database form → folder, Git or archive | copies |
| **Take-out** | A5 → anything the organisation chooses (§6.3); MAY be served from a bucket snapshot (§5.13) | copies by default; moves when the organisation leaves A5 |
| **Migrate** | between two stores (the service's database and bucket → the customer's), two folders, two machines | moves |
| **Backup** and **restore** | any → a backup store (§9.3); a backup store or a bucket snapshot → a fresh folder or store | copies |

A **copy** leaves the source authoritative; the destination is a verified snapshot. A **move** switches write
authority to the destination (§7.3). A live folder and a live store that both accept disconnected changes need the
replication capability ([Capabilities §2](pkf-0.17-capabilities.md)); a transfer never creates that situation. Every
transfer carries flushed bytes (§1); the history set (§2.4) only when the person asks for it.

### 7.2 The protocol

Every transfer follows these steps. A transfer that cannot complete a step stops, reports the diagnostic, and leaves
the source as it was.

1. **Preflight.** Read the source's inventory (§4.1, §5.9 or §5.13) and probe the destination (§4.4, or §5.11 for a
   store). Report every refusal of §8.3 at once, before any byte moves, with each path. Show the preview: entry counts
   and bytes, the selected and excluded host state (the history set among it, with its size), declared roots and
   unavailable references, the destination's probes, and whether modes will be `recorded`, `evidenced` or
   `unverifiable`. The person confirms the preview; it applies to what was previewed.
2. **Pin the source.**
   - A folder: the engine catches up (its queue of observed changes drained) and **no plan is partial**
     (`source-busy` otherwise; [Core r17 §4.4](../engine/core-r17.md)). It records the raw hash of every entry and
     the manifest, then captures every file and verifies each capture **against the pinned hash**, not against size
     and timestamps. A bounded number of retries re-read only what drifted; then the transfer fails loudly with
     `capture-drift` (§9.3 has the evidence).
   - A store: ask the live service to **flush** every open live document (trigger `pin`,
     [Operations §8.7](pkf-0.17-operations.md)), wait for the flushes to commit, then read the current head and
     insert a pin (§5.10) on its manifests. A note whose flushes are held (`flush-held`) or whose session writer is
     unavailable (`session-unavailable`) is pinned at its last flushed bytes, and the preview and receipt list it with
     that Operations code; the person confirms or waits.
   - A bucket snapshot: its `head.json` and manifests, verified (§5.13).
3. **Verify every byte.** Each file's bytes are read and hashed: a store's `contents` rows and bucket objects, a
   snapshot's objects. `content-missing`, `content-corrupt`, `object-missing` and `object-corrupt` refuse.
4. **Stage into a fresh destination.** A folder: §4.2's staging directory. A store: a new schema instance with
   Appendix S and no `store_head` row, and a bucket root with no objects and no snapshots (`destination-not-fresh`
   otherwise); `contents`, bucket objects, `manifests`, `entries` and the decoded rows are staged there. An archive:
   §7.5. Nothing staged is live: a store has no head until step 6 (a move) or until the copy is activated after step
   5, by inserting its first `store_heads` and `store_head` rows in one transaction.
5. **Verify the full inventory.** Read the staged destination back independently (a fresh walk and a hash of every
   file, or a fresh reconstruction of the manifest from the staged `manifests` and a hash of every `contents` row and
   object) and compute its manifest. It MUST equal the pinned manifest byte for byte (`tree-mismatch` otherwise), and
   likewise the host and root manifests. Where the destination cannot record modes, the tree hash is `evidenced` from
   the pinned manifest only if the person accepted that in the preview; otherwise the transfer stops with
   `modes-unverifiable`.
6. **Switch authority** (a move only), with fencing (§7.3).
7. **Keep the source until accepted.** The source is not deleted, overwritten or garbage-collected by the transfer.
   Its pin stays until the person accepts the destination. Deleting the source afterwards is a separate, explicit
   action.
8. **Record the receipt** (§7.8).

An import places every entry by the location rule (§5.2): notes and configuration into `contents`, every other file
into the bucket. An export writes every entry's exact bytes wherever the store kept them. Neither changes a byte.

### 7.3 Switching authority

A move switches write authority only after step 5 passed, and fences the source at the point of effect
([Operations §7](pkf-0.17-operations.md)):

1. **Freeze the source.** A store: publish a head with `state: frozen` and a term one higher than the current, whose
   compare-and-swap expects the pinned `seq`. If the head moved since the pin, the swap fails and the transfer
   re-pins and stages the changed entries again (the destination is not live yet). The higher term fences every
   writer of the source, live session writers included: a later flush is refused with `head-fenced`, and its changes
   stay in the source's live-document state ([Operations §8.4](pkf-0.17-operations.md)) for its participants to see. A
   folder: the engine's write owner stops accepting plainkeep writes for the context. Editors that plainkeep does not
   control (Obsidian) cannot be fenced: the source is walked again, and if its manifest differs from the pinned one
   the transfer re-pins and re-stages (`source-changed`, warning), up to a bounded number of rounds, then fails
   loudly.
2. **Activate the destination.** A folder: the no-replace rename of §4.2. A store: insert head 1 (its `store_heads`
   row with `from` naming the pinned source, and the `store_head` row) with `state: active` and a term higher than
   the source's last, in one transaction.
3. **Mark the source moved.** A store: publish a head with `state: moved` and `moved_to`. A folder: the engine
   records the context as moved in device state and refuses plainkeep writes there.

If step 2 fails, the source is unfrozen by publishing an `active` head with a higher term, or step 2 is retried; a
staged destination is never activated twice. An edit that a person makes in a moved folder afterwards is reported
`edited-after-move` (warning) the next time the engine sees it, so nothing is lost silently; carrying it over is a
new transfer of the changed entries.

### 7.4 External roots in a transfer

A whole-vault transfer captures each declared root's referenced files (§2.5) into a root manifest and its bucket
objects, pinned and verified like the vault's. On restore the person maps each root name to a destination, and the
root's files are staged and verified there by steps 4–5. A vault-only transfer (`transfer-incomplete`) lists every
reference it could not carry.

### 7.5 Archives

An archive delivers a folder and its manifest as one file, for a take-out, a hand-over or an air-gapped move. It is
a transport for the folder form, not a third encoding:

```
pkf-archive.json             {"pkf_archive": 1, "storage": "0.17", "tree": "…", "host": "…"|null,
                              "roots": {"files": "…"}, "modes": "recorded"|"evidenced"|"unverifiable",
                              "source": {…}, "created": "…"}
pkf-tree.txt                 the vault manifest; its SHA-256 is "tree"
vault/…                      the inventory
host.pkf-tree.txt, host/…    selected host state, when present; the history set is here, under host/.automerge/
roots/<name>.pkf-tree.txt    each captured root's manifest
roots/<name>/…               each captured root's files
```

- **tar**: POSIX pax format; pax headers carry every path whose bytes do not fit ustar, so paths are exact UTF-8;
  directory entries for every `d`, empty ones included; regular files only; mode `0755` for `x` and `0644` for `f`.
- **zip**: the UTF-8 name flag (general-purpose bit 11) on every entry; a directory entry (`name/`) for every `d`;
  the Unix mode in the external attributes.
- **SQLite Archive** (`sqlar`): `name` the path, `mode` with the directory or regular-file type and `0755` or
  `0644`, `data` as `sqlar` stores it.

Unpacking is a transfer from the archive: it stages into a fresh folder and verifies it against `pkf-tree.txt`. An
unpacker that drops modes (common with zip) gives `evidenced` modes from `pkf-tree.txt`. A person can verify an
archive with standard tools: hash `pkf-tree.txt`, then check each line's hash against the file. The format is
unchanged from 0.16: an archive of a store holds the store's flushed bytes, and nothing about where the store kept
them.

### 7.6 History beside a transfer

A transfer carries the vault, not its history. Git history travels as a repository: the person MAY ask for a Git
bundle (`git bundle create … --all`) or a push to a remote, delivered beside the folder or archive, never as host
state. A store's head chain (§9.2) travels only in a store-to-store migration that copies the head records and
manifests it retains; the destination's first head names the source in `from`. Live-document history travels only as
the opt-in history set (§2.4).

### 7.7 Exports that are not transfers

These produce a different vault or a projection of one. They are previewed, never verified against the source's
tree hash, and never switch authority:
- **Portable**: the notes as a plain Markdown tree, wikilinks optionally turned into relative Markdown links with
  percent-encoded paths (`Kitchen%20plan.md`), and Markdown links that Obsidian wrote by name made into real
  relative paths. It opens in any editor and renders on GitHub, MkDocs or Quartz. Clean or permanent URLs, when a
  site wants them, are the publisher's: assigned at export, checked for collisions there, never written back as file
  names. A bundle exports as its folder, unchanged, so a tool that expects `SKILL.md` folders can read it. A vault
  that already declares `links: markdown` ([Files §9.4](pkf-0.17-files.md)) needs no conversion.
- **JSONL**: one note per line, `{"path": "...", "id": "..." | null, "header": {...}, "body": "..."}`, lines sorted
  by the bytes of `path`. The header is the canonical JSON of Files App. C step 1; a note without a readable header
  has `"header": null` and its body is the whole text.
- **OKF** (v0.3): `type` maps to `type`; citations map to `sources`, with the target id; wikilinks become
  bundle-absolute Markdown links; `checked` and `volatility` map to `stale_after`. With the `evidence` convention
  enabled ([Conventions §4](pkf-0.17-conventions.md)), review attestations map to verification events with their
  projection digest, so a copied review is never presented as current for a changed record.
- **Publish**: a chosen subset, rendered **from one pinned snapshot**. Publishing computes the dependency closure
  (embeds, assets, canvas nodes and backgrounds, transclusions, query results, header values, cached summaries)
  and re-checks the records it includes as well as those it excludes. By default it is all or nothing: anything in
  the closure that the engine's policy withholds ([Core r17 §5](../engine/core-r17.md)) refuses the whole publish,
  with the path that reached it. Content that can emit references at render time (Dataview queries, Templater
  templates, iframes) refuses the publish unless it is resolved first.

Portable, backup (§9.3) and publish each have a restore or render test in the kit (§10.2). Each export reads flushed
bytes from a pinned head.

### 7.8 The transfer receipt

A transfer receipt is a JSON object kept by the engine or service that ran it, written into an archive as
`pkf-archive.json`'s `source` and as the destination store's first head `from`. It records: the kind (copy or
move), source and destination (locations, no credentials), the pinned `seq` or folder pin, the vault, host and root
tree hashes and their mode states with the evidence, whether live documents were flushed before the pin (and, with
`flush-held` or `session-unavailable`, which notes were not), whether the history set was carried, the destination probes, every
diagnostic, every assertion or acceptance the person made (modes, LFS pointers carried, vault-only), the switch
steps reached, and timestamps. It never enters the vault's inventory: writing it there would change the tree hash.

## 8. What survives, what may differ, what is refused

### 8.1 Must survive

| What | Why it survives |
|---|---|
| Every file's exact bytes: notes, assets, templates, configuration, canvases, PDFs, unknown files | `contents` rows and objects are raw bytes, and no codec runs on the path |
| Each path's spelling as stored: NFD stays NFD, case stays as written | Paths are stored strings (§2.2) |
| Empty directories | `d` entries; `.gitkeep` in Git (§4.3) |
| The execute bit | `x` entries; `evidenced` on a mode-less volume (§3.3) |
| A byte-order mark, CRLF and lone CR, header fences, YAML comments, key order, quoting, flow or block list style, trailing bytes, invalid UTF-8 and NUL bytes | They are bytes; `contents.data` is a byte string, never text |
| Ids, content hashes, revisions and seals | They follow from bytes and paths |
| An id-less note stays id-less; two notes contesting one id both arrive, still contested | No step mints, repairs or drops an id |
| Everything under `plainkeep/`: the manifest, types, proposals, logs, mirrors, the library lock | Ordinary entries |
| Paths matched by `ignore` globs | In the inventory (§2.3) |
| Bundles and their tree hashes | Their entries survive; the bundle hash is recomputed from them |
| Declared roots' referenced files, in a complete transfer | Root manifests (§2.5) |
| Selected host state, the history set when asked for | Its own manifest (§2.4) |
| Every flushed state of a live note | The flush is a publication (§5.8); the pin follows a flush (§7.2) |

### 8.2 May differ

| What | Why |
|---|---|
| Timestamps (modification, change, birth, access) | Not in an entry |
| Inodes, file ids, hard-link sharing (`hardlink-split`, info) | Not in an entry |
| Extended attributes, resource forks, ACLs, owner and group, mode bits other than the owner execute bit | Not in an entry |
| Where a store keeps each entry's bytes (`contents` or the bucket), whether a manifest row is whole or a delta, compression, encryption at rest, bucket versioning; the database's physical layout, row order and indexes | Physical form (§5.16) |
| `.plainkeep/` device state, journals, caches, member identity, credentials | Never carried; a restore starts a new member identity |
| Live-document state: Automerge documents, unflushed changes, branches, keystroke history (except the history set when asked for) | Not in the vault (§5.15) |
| Host state not selected (`.obsidian/`, `.trash/` …) | Opt-in (§2.4) |
| Index rows, when the codec or resolver version differs | Rebuilt from bytes; identical for the same versions (§5.11) |
| Which tied candidate Obsidian opens for a host-dependent link | Obsidian's order is not stable ([Files §9.2](pkf-0.17-files.md)) |

### 8.3 Must be refused

A transfer refuses these before staging (§7.2 step 1), naming each path. It never approximates: it does not
replace a symlink with a copy, drop a special file, rename a colliding file or write `f` for an unknown mode.

| Condition | Code | What the person can do |
|---|---|---|
| A symbolic link or Windows reparse point in the inventory or selected host state | `entry-symlink` | Replace it with the file, or move it out of the vault |
| A FIFO, socket, device node, Git submodule or other non-regular entry | `entry-special` | Remove it, or move it out of the vault |
| A mount point onto another volume | `entry-other-volume` | Unmount, or move the vault |
| A name that is not valid UTF-8, contains NUL, CR or LF, or is `.` or `..` | `path-unrepresentable` (`encoding`, `control`) | Rename it outside plainkeep |
| A name the destination cannot store or would rewrite | `path-unrepresentable` (`forbidden-character`, `device-name`, `trailing-dot-or-space`, `too-long`, `normalization`) | Rename it, or choose another destination |
| An unhydrated placeholder or an unreadable file | `entry-unavailable` | Download it (the transfer may request it per file with consent), or exclude it by a vault-only transfer if it is a root file |
| Two entries of one folder whose collision keys are equal, on a case- or normalisation-insensitive destination; or a pair a checkout already merged | `destination-collision` | Rename one, or choose a case-sensitive destination |
| A manifest naming a database-located entry whose `contents` row the store does not hold | `content-missing` | Restore the row from a database backup, a bucket snapshot or another store |
| A `contents` row whose bytes do not hash to its key | `content-corrupt` | As above |
| A manifest naming an object the bucket does not hold | `object-missing` | Restore the object from a backup or another store |
| An object whose bytes do not hash to its key | `object-corrupt` | As above |
| A head, pin or delta naming a manifest the store does not hold | `manifest-missing` | Restore it from a database backup, or transfer from a bucket snapshot |
| A Git LFS pointer whose content is not present | `lfs-pointer` | `git lfs pull`, or carry the pointers explicitly |
| A reference a complete transfer cannot satisfy | `external-unavailable` | Declare the root, fetch the file, or accept a vault-only transfer |
| An execute bit the destination cannot record, without accepted evidence | `modes-unverifiable` | Accept evidenced modes, or choose another destination |
| A destination that is not fresh | `destination-not-fresh` | Choose a new location |

## 9. History, snapshots and backups

### 9.1 Snapshots and retention

A manifest is one point in time. Every manifest a retained head record or a pin names is a **snapshot**, cheap in a
store because unchanged contents and objects are shared and manifests can be deltas. A snapshot can be materialised
into a fresh folder by §7 and opened read-only. Which snapshots are kept is **policy**: the descriptor's `retention`
(§5.4) for a store, the engine's or the service's settings otherwise.

A snapshot kept only in the database is lost with the database, and a bucket snapshot (§5.13) is lost with the
bucket. A bucket snapshot is therefore a backup of the vault against loss of the database, and neither alone is a
backup against loss of both (§9.3).

### 9.2 The head chain as history

In the database form, each publication is one head record naming its plan's receipt, writer, actor (or a flush's
actors) and time, and the manifest before (`previous`) and after (`tree`). The retained head chain is therefore a
history with exact attribution: the change from `previous` to `tree` is exactly what the receipt applied. A head
published by an independent program (§6.2) has no receipt: its change is an **observed** change
(`attribution-observed`, info). On request, the chain exports to Git: one commit per head record, its tree written
by §4.3, its author from `actor` (or, for a flush, the first of `actors`), and trailers `Plainkeep-Seq`,
`Plainkeep-Receipt` and one `PKF-Actor` per member of `actors` ([Files §14](pkf-0.17-files.md)). Retention thins the
chain (§5.10): an exported chain has one commit per retained head, and a commit that spans several thinned flushes
lists every actor of those flushes.

### 9.3 Backups

**The database must be backed up.** In the database form the database holds the only copy of every note between
bucket snapshots, of the head chain and of the coordination state no byte can rebuild: `store_receipts` (receipts
and idempotency keys of held, refused, proposed and applied requests), `store_pins` and `store_path_terms`. A
store MUST have:
1. **a database backup**: continuous archiving with point-in-time recovery (PostgreSQL), or periodic copies taken
   with the engine's consistent backup (`pg_dump` of the vault's schema; SQLite's online backup or `VACUUM INTO`);
   and
2. **a backup of the bucket's objects**: bucket versioning or replication to a second bucket, or a PKF backup (below).

The A5 service MUST run both, MUST state its recovery point, and SHOULD also export bucket snapshots (§5.13), which
let a vault be restored with the database lost. A database backup is **verified** by restoring it into a fresh
database and checking: schema verification (§5.11), the head's manifest reconstructs and hashes to its tree, and every
`contents` row hashes to its key. A database backup also captures live-document state kept in the same database
(§5.15). In this round, a SQLite `VACUUM INTO` copy and a `pg_dump` of the schema restored into a fresh `C` database
both gave rows equal to the live ones (§10.2).

**A PKF backup** is a **pinned, verified copy** of the logical vault into a **backup store**: a directory (§5.14) or a
bucket holding the bucket-snapshot layout of §5.13 and a descriptor `pkf-store.json` whose `database` is `null`. It is
a transfer that never switches authority, and it changes nothing shared. It carries the vault, not `store_receipts`,
pins or live-document state, so it complements a database backup and does not replace it:

1. **Pin** after the engine has caught up (its queue of observed changes drained), with live documents flushed
   (§7.2) and no plan partial, recording the index's raw hash of every entry and, with replication, the log frontier
   ([Capabilities §2](pkf-0.17-capabilities.md)). Log pruning and custody release wait while the pin exists.
2. **Capture** every file into the backup store's `objects/sha256/`, and verify each capture **against the pinned
   hash**, not against the file's size and timestamps: an in-place edit that kept the size and restored the
   modification time passed 0.7's checks, and so did an append. Captures are content-addressed, so a retry reuses
   every capture whose hash the new pin still names and re-reads only what drifted, and a second backup into the
   same store uploads only new contents. Clones (`clonefile` on APFS) make capture of large files instant; they are
   not a snapshot of the whole set: `clonefile` was no faster than a copy for notes (1.03 s against 1.00 s for
   10,000) and 27 times faster for large files. From a store, capture copies `contents` rows and objects, which
   cannot drift: they are keyed by hash.
3. A bounded number of retries, then **a loud failure** (`capture-drift`). Never a silently inconsistent backup: in
   the test, 240 backups under adversarial writers gave 209 consistent restores, 31 loud failures and no silent
   inconsistency, against 27 silent ones in 120 under 0.7's signature check (`proto/review4/transitions/`,
   `backup18.py`). A vault with a constant external writer needs that writer paused, or a volume snapshot, to back
   up.
4. **Publish like a segment**: every captured object and the manifest files fsynced, then `snapshots/<seq>/head.json`
   created with no replace, then the parent directories fsynced. Without those flushes a returned backup was missing
   after a simulated power cut in 27 of 272 states, once present under its final name without verifying; with them,
   in none of 861 (W33, `proto/real/linux/`). On a bucket, the successful create-only put of `head.json` is the
   publication.
5. **Separate what is restored how.** The head record names the vault manifest (user data), the host manifest if
   host state was selected (the history set among it, if asked for), the root manifests, and optionally `device`: the
   engine's recoverable local state, defined and verified by [Core r17 §8](../engine/core-r17.md).
   **Credentials are never in a backup.**

**An incomplete capture is a failed backup.** A file that is unavailable at capture (`entry-unavailable`) fails
the backup loudly. The person may accept an incomplete backup instead; it is labelled `transfer-incomplete`, lists
what it lacks, and is never reported as a verified complete backup.

**Restore** verifies the head record, every manifest and every object first, materialises into a fresh
destination by §7 (a folder, or a new store whose first head names the backup in `from`), **starts a new member
identity**, and restores no credentials. A restored node serves its copy read-only until sponsored
([Core r17 §11.2](../engine/core-r17.md)). A database restored from a database backup is a restored writer: it takes a
new term before it publishes ([Operations §7](pkf-0.17-operations.md)).

### 9.4 Git history

**Git as history is separate from Git as carrier.** When another carrier (iCloud, Obsidian Sync, Syncthing) moves
the files, a Git repository MAY record the vault's history on one member, the node
([Core r17 §11.2](../engine/core-r17.md)), or the Git bridge of a store ([Core r17 §11](../engine/core-r17.md)). That
repository:
- keeps its Git directory **outside the carried folder** (a separate `--git-dir`, or a working copy that only the
  node has). A `.git` folder inside a folder that iCloud or a sync service carries is not supported: the carrier
  would move a lock and an object store that only Git may write;
- **only records**: it never checks out, resets, pulls into or merges into the carried folder. Restoring content
  from history is a plan that writes the chosen bytes through the write route
  ([Operations §5](pkf-0.17-operations.md)). Feature state and device state are restored by §9.3, never from
  history;
- **commits from a pinned capture**: steps 1–3 of §9.3, then a Git tree built from the verified captures only (with
  a temporary index outside the carried folder, by §4.3's mapping), never by staging the live folder, so a carrier
  write between two files cannot produce a commit that mixes two states. Live documents are flushed before the pin,
  so a commit holds **flushed states only**, never live text no flush produced;
- **records local observations only**. The commit message says so: "observed on <member> at <pin>". A file the
  node's complete scan finds missing is removed from the next tree. An unavailable file that history already holds
  keeps its previous blob, listed in the message as carried forward with the commit it came from
  (`history-carried-forward`, info). One that history never held is absent from the tree and listed as unavailable
  (`history-never-held`, info). Unavailable files never make the commit fail: this is where history differs from a
  backup, which fails loudly;
- **attributes only a unique receipt chain.** For each path that differs between the parent commit's tree P and
  the captured tree C, the change is attributed to run R only when there is **exactly one** chain of receipts
  r₁ … rₖ, every one from run R and finished inside the capture interval, with r₁'s base equal to the path's bytes
  in P, each rᵢ₊₁'s base equal to rᵢ's result, and rₖ's result equal to the path's bytes in C (absence counts as a
  state, for creates and deletes). A chain that mixes runs is attributed run by run only when every intermediate
  result's bytes are available to commit (they are, in the database form, while the heads are retained); otherwise it
  is observed. Every other change is observed (`attribution-observed`, info). Observed changes are committed first, in
  a commit with no run trailer; then each run's attributed changes are committed with `PKF-Run: <run id>` and
  `PKF-Actor: <actor>` trailers ([Files §14](pkf-0.17-files.md)). A flush's receipt lists the actors whose changes it
  contains; a commit of a flushed change carries one `PKF-Actor` trailer per actor. Only the last commit of such a
  sequence represents the pin;
- commits at most every few minutes and at the end of each agent run, and never while a plan is partial;
- respects `ignore` globs and never commits `.plainkeep/` or live-document state.

**Pushing history is egress.** Before a push, the node checks everything the remote would receive, every reachable
commit and blob it does not already have, earlier versions and feature-log payloads included, against the egress
policy ([Core r17 §5](../engine/core-r17.md)). If anything is withheld, the push is refused with the path and the
commit that reached it. An approval binds to **the exact ref update**: the remote, the ref, the old commit id and
the new commit id. A different update needs a new check. Approving a remote's address does not approve its
contents.

When Git is the carrier (every copy is a clone), history and carrier are the same repository, and the Git host
profile's rules apply ([Hosts §3](pkf-0.17-hosts.md)).

### 9.5 Proposals

A pending proposal is a file under `plainkeep/proposals/` ([Operations §6](pkf-0.17-operations.md)), so every
transfer, backup and snapshot carries it, and it stays pending at the destination. A proposal carried as a Git
branch and pull request ([Hosts §3](pkf-0.17-hosts.md)) is a Git object: it travels only with history (§7.6). A
proposal carried as a **branch of a live note** ([Operations §6](pkf-0.17-operations.md)) has two parts: its file,
which records the branch and its steps and travels like any proposal file, and the branch's Automerge changes, which
are live-document state (§5.15) and travel only in the history set. At a destination without them, the proposal is
decided from the steps its file records.

### 9.6 Device-local unfinished work

The engine's journals, custody folders, receipts not yet published, connector cursors and member keys are device
state. They are backed up and restored by the engine, separately verified ([Core r17 §8](../engine/core-r17.md)),
and the applying member keeps its own verified backup. Live-document state is the live service's (§5.15), backed up
with the database that holds it. A transfer or a backup pins only a quiescent source (`source-busy` while a plan is
partial) after flushing live documents, so no unfinished plan and no unflushed edit is half inside a snapshot.

## 10. Round-trip fixtures, claims and diagnostics

### 10.1 Round-trip fixtures

Each fixture runs **folder → database → fresh folder** and **database → folder → fresh store**, compares every
manifest byte for byte and then the decoded rows, makes one real edit in each working form with plainkeep stopped
(§6), and checks the stated result. All are `staged` unless §10.2 names a run: none ran against an implementation in
this round.

| Fixture | Content | Expected |
|---|---|---|
| `id-less-note` | A note with no header, one with a header and no `id` | Bytes equal both ways; `notes.id` is NULL; no id written anywhere |
| `contested-ids` | Two notes carrying the same `id` | Both carried; `ids_contested` shows the id with `copies` 2; nothing repaired |
| `comments-crlf` | A header with YAML comments, CRLF line endings and `tags: [a, b]` | Bytes equal; then a `status` patch in the database form changes only that key's line; comments, CRLF and the flow list stay (Files App. H5) |
| `bom` | A UTF-8 byte-order mark before the opening fence | Bytes equal; `header_start` is 3 |
| `invalid-utf8-note` | A `.md` file with a 0xFF byte, and one with a NUL | Database-located; bytes equal; `text_state` `invalid-utf8` and `contains-nul` |
| `sealed-pdf` | A `media` record with `file_sha256` and its PDF | The note in `contents`, the PDF in the bucket; the seal and `file_sha256` verify after each direction |
| `empty-bundle-dir` | A bundle (`SKILL.md`, `scripts/run.sh` as `x`, an empty `assets/`) | The empty directory and the `x` survive folder, Git (`.gitkeep`) and database; the bundle tree hash is equal |
| `unknown-control-file` | `plainkeep/unknown.json` that no feature defines | Carried byte for byte, database-located; role `config` or `asset` as Files §3 says; never interpreted |
| `large-note` | A 9 MiB `.md` file and one of exactly 8,388,608 bytes | The first bucket-located, the second database-located; decoded rows for both; bytes equal both ways |
| `location-unexpected` | A store in which an independent program put a note in the bucket | Read correctly; `location-unexpected`; relocated without a new head |
| `delta-chain` | 40 publications stored as deltas | Every manifest reconstructs and hashes to its tree; no row deeper than 32; export writes whole manifests |
| `content-missing` | A `contents` row deleted under a retained manifest | Export refuses `content-missing` with path and hash; nothing staged becomes live |
| `object-missing` | A manifest whose bucket object was deleted | Export refuses `object-missing` with path and hash; nothing staged becomes live |
| `interrupted-before-commit` | A crash after the bucket puts, before the transaction commits | Readers see the old head; a retry publishes once; GC removes the orphaned objects after `grace_hours` |
| `interrupted-after-commit` | A crash after the commit, before the acknowledgement | A retry returns the recorded outcome from `store_receipts`; the decoded rows equal a rebuild |
| `flush-transaction` | A live flush killed at every statement of its transaction | Either the previous head with its rows, or the new head with its rows; never bytes without matching rows |
| `gc-race` | A collector and a writer reusing an old `contents` row at the same time | The row survives, or the writer re-inserts it; the published head never names a missing row |
| `case-collision` | `Notes.md` and `notes.md` in one folder of a store | Export to APFS refuses `destination-collision` before staging; to ext4 it succeeds |
| `lfs-pointer` | A Git working tree with an LFS pointer and no content | Import refuses `lfs-pointer`; succeeds after `git lfs pull`; with explicit carry, the pointer bytes arrive and the receipt says so |
| `nfd-name` | A file named in NFD | Survives as NFD on ext4 and in the database; an HFS+ destination refuses `path-unrepresentable` (`normalization`) |
| `exec-modeless` | An `x` script exported to exFAT | `modes-unverifiable` in preflight; with acceptance, `evidenced`; a fresh reader with no evidence reports `unverifiable`, never `f` |
| `symlink` | A symbolic link inside the vault | `entry-symlink`; nothing staged |
| `placeholder` | An evicted iCloud file | `entry-unavailable`; succeeds after a consented download |
| `external-root` | A note citing `root:files/a.pdf`, and one with an absolute path | The root file is captured and remapped; the absolute path is `external-unavailable` |
| `host-state` | `.obsidian/` and `.github/` | Excluded by default (`host-state-excluded`); when selected, the host manifest round-trips; the vault tree hash is the same either way |
| `history-set` | A store with two live-edited notes, taken out with the history set | `.automerge/` holds two files that Automerge `load()` reads; each document's text at its last flush equals the note's bytes; the vault tree hash equals a take-out without the set |
| `path-term-fence` | A writer that is not the session writer commits to a live note; then the session writer is taken over | The first is refused `term-stale` by the path-term check and forwarded; the old session writer's next flush is refused `term-stale` |
| `pin-flush-held` | A take-out while a live session's flushes are held | The receipt lists the note with `flush-held`; the archive holds its last flushed bytes |
| `source-changed` | A folder edited during a move | `source-changed`; re-pinned and re-staged; the destination equals the final source |
| `snapshot-restore` | A store with bucket snapshots; the database dropped | A transfer from the newest snapshot into a fresh store gives the snapshot's tree hash with the database alone lost |
| `take-out-from-snapshot` | A take-out served from a bucket snapshot | The archive verifies against the snapshot's tree; the database is read only for the descriptor |
| `rebuild-identity` | Any of the above in a store | Drop, recreate and rebuild: identical rows (§5.11) |
| `independent-publish` | §6.2's procedure, then plainkeep restarted | `index-stale` and `decode-stale`, then the edit is served and the decoded rows equal a rebuild |
| `link-re-resolution` | An independent publication that only adds the target of an existing unresolved link | The unchanged note's link resolves after reconcile, as in a rebuild |

### 10.2 Vectors and evidence

The kit's `vectors/storage/` holds: `tree-example` (§3.6), `pkf-tree/2` validity cases (unsorted, duplicate, missing
parent, entry below a file, bad length, uppercase hex, missing final LF), `pkf-tree-delta/1` cases (a valid chain,
an unsorted delta, a drop of an absent path, a result that does not hash to its tree), mode-evidence cases, the
location-rule cases of §5.2 (`Notes.MD`, `board.canvas`, `plainkeep/x.json`, `views.base`, 8,388,608 and 8,388,609
bytes), the number-key cases of Appendix S.3, the fixtures of §10.1, and the restore tests of the portable, backup
and publish exports. Evidence carried from earlier rounds, migrating into the kit in M0
([Core r17 §14](../engine/core-r17.md)):

| Rule | Evidence |
|---|---|
| Backups verified against the pinned hash; loud failure | `proto/review4/transitions/` (`backup18.py`, `RESULTS.txt`): 240 backups, 209 consistent, 31 loud, 0 silent |
| Publishing like a segment | `proto/real/linux/RESULTS.txt` (W33): 27 of 272 without flushes, 0 of 861 with |
| Case and normalisation collisions on APFS | `proto/review6/names/`: 16 of 16 probe pairs merged |
| Placeholders, dataless reads | `proto/real/icloud/` (W25) |
| No database in a replicated folder | `proto/real/icloud/` |

**Appendix S ran on both engines in this round** (10 Dec 2026), on SQLite 3.54.0 (`/usr/bin/sqlite3`, macOS) and on
PostgreSQL 17.11 (the `postgres:17` Docker image, a database created with `LOCALE 'C'`), from scripts that drove
each engine's command-line client (`sqlite3`, `psql`), in two runs: the second added `store_path_terms` and ran
everything again. The scripts are throwaways, not yet in the repository; M0 moves them into the kit. They used a
**stand-in decoder** for the decoded rows (a minimal header reader and wikilink resolver, stand-in content hashes,
`path_key` as lower case): they exercised the schema and the mechanisms, not the Files codec. Every check passed on
both engines:

| Check | Result |
|---|---|
| Appendix S executes as written on PostgreSQL, and with `BYTEA` replaced by `BLOB` on SQLite | 18 tables, 6 views, 13 secondary indexes on each; `contents.data` is `bytea` and `BLOB` |
| A store of the §3.6 vault, published by one transaction | The tree hash read back from the database is `7eb4bee5…d844`, the vector's; the four `.md` files database-located, `scripts/run.sh` in a directory bucket; `location_expected` agrees |
| §6.2's procedure without plainkeep (a changed note, an added note, a deleted note), its manifest as a delta | The compare-and-swap returned `seq` 2; the delta (218 bytes, against a 492-byte manifest) reconstructed and hashed to the new tree; a second compare-and-swap expecting the old `seq` returned no row and the head stayed 2 |
| A second independent publication on top (a delta of depth 2) | Reconstructed and verified |
| `decode_pending` after the first publication | SQLite (foreign keys off in the independent session): the changed note `stale`, the added note `undecoded`, the deleted note `orphan`. PostgreSQL: the same without the orphan, which the cascade removed |
| Reconcile, then drop and rebuild the decoded tables from `contents` | Identical rows (entries, notes, properties, links, index), at seq 2 and at seq 3; and identical between SQLite and PostgreSQL |
| Re-decoding only `decode_pending` at seq 3, where the publication only added `Later.md` | Differs from a rebuild in one row: `Projects/Roof.md`'s `[[Later]]` still `missing`. With §5.11 step 6, equal |
| Constraints | Refused: a `contents` row of 8,388,609 bytes; a row whose `size` differs from `length(data)`; a database location for a 9,000,000-byte entry; a commit whose head names a missing manifest (deferred foreign key, refused at `COMMIT`). Accepted and returned exactly: bytes `00 FF FE 2D 2D 2D 0D 0A 00`; a row of 8,388,608 bytes |
| The §6.2 listing, exactly as printed, its parameters bound by the script, on a fresh store of the §3.6 vault | Returned `seq` 2; the head read back with its manifest and every byte (the note in `contents`, the PDF in the directory bucket); `store_heads` row 2 carried `previous_tree` and `host_tree` forward |
| Path terms (§5.7): grant, take-over, release, rename, on a second run with `store_path_terms` added (18 tables) | Grant gave term 1 under the head lock; a take-over gave 2; a release under the stale term 1 changed nothing, under 2 gave 3; a new grant gave 4 and the commit check listed the path with 4; a rename onto a path with a released term 7 released the old path at 5 and moved the session to 8; a `session` row without a holder was refused. Every check of the first run passed again on the 18-table schema |
| Two writers racing for one head | SQLite, `BEGIN IMMEDIATE` and a busy timeout: the second waited 2.0 s for the first to commit, then its compare-and-swap returned no row. PostgreSQL, `READ COMMITTED`: the second `UPDATE` waited 2.1 s, re-checked and updated no row. The head was the first writer's on both |
| Backups | SQLite `VACUUM INTO` copy: `integrity_check` ok, rows equal. `pg_dump -n` of the schema restored into a fresh `C` database: rows equal |
| Collation probe | 1 in the `C` database, 0 in the image's default `en_US.utf8` database |
| Why SQLite needs `BLOB` (S.1) | A column declared `BYTEA` on SQLite has numeric affinity: the text `'0012'` was stored as the integer 12; under `BLOB` it stayed `'0012'`. A blob literal stayed a blob under both |

Not run: the Files codec on a store, the reconcile of a real codec's rows, the collector and the `gc-race` fixture,
bucket snapshots against a real object store, a live flush, the history set, a publication refused by the path-term
check, and every fixture of §10.1. `pkf-store/1`
ran on SQLite 3.42.0 and PostgreSQL 17 in the 0.16 round; that run is superseded.

### 10.3 Claims

| Claim | Requires | Limits a claim may name |
|---|---|---|
| `store-folder` | Reads a folder and a Git working tree into an inventory (§§2, 4.1, 4.3); computes `pkf-tree/2` exactly, with mode evidence and the three states (§3); writes a fresh folder (§4.2); probes destinations (§4.4); refuses by §8.3; passes §6.1 | No Git; no Windows hosts |
| `store-database` | Appendix S exactly, with schema verification and the collation probe (§5.11); the location rule and `contents` (§5.2); the bucket layout and descriptor (§§5.3–5.4); manifests whole and as deltas (§5.5); the head, head records, terms, path terms and fencing (§§5.6–5.7); the one-transaction commit protocol, flushes included (§5.8); consistent reads (§5.9); retention, pins and garbage collection (§5.10); the rebuild and reconcile rules (§5.11); new notes, structured edits and flushes by §5.12; live-document state kept out of `pkf-store/2` (§5.15); passes §6.2 | SQLite only, or PostgreSQL only; a directory bucket only; no bucket snapshots (§5.13); writes whole manifests only (it MUST still read deltas) |
| `transfer` | The protocol of §7.2 with switching (§7.3), external roots (§7.4), archives (§7.5), receipts (§7.8), every refusal with its code (§8.3), backups and restores (§9.3), and the fixtures of §10.1 for each pair of encodings it claims | The encoding pairs and archive containers supported; copy only (no move); no history set |

### 10.4 Diagnostics

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `entry-symlink` | error | refuse | A symbolic link or reparse point in the inventory or selected host state |
| `entry-special` | error | refuse | A FIFO, socket, device node, Git submodule or other entry outside `d`/`f`/`x` |
| `entry-other-volume` | error | refuse | A mount point onto another volume |
| `entry-unavailable` | error | refuse | An unhydrated placeholder or unreadable file: its bytes cannot be captured |
| `path-unrepresentable` | error | refuse | A name that cannot be encoded (`encoding`, `control`) or that the destination cannot store or would rewrite (`forbidden-character`, `device-name`, `trailing-dot-or-space`, `too-long`, `normalization`) |
| `destination-collision` | error | refuse | Entries whose collision keys are equal on a case- or normalisation-insensitive destination, or a pair a checkout merged (`merged-on-checkout`) |
| `transfer-incomplete` | warning | report | The person accepted a vault-only transfer or an incomplete backup; the receipt lists what is missing |
| `modes-unverifiable` | warning | report | A tree hash cannot be computed because a regular file's mode is unknown, or the destination cannot record `x` |
| `manifest-invalid` | error | refuse | Bytes that are not a valid `pkf-tree/2` manifest (§3.2), or a manifest delta that is malformed or does not reconstruct to its tree (§5.5) |
| `manifest-missing` | error | refuse | A head, pin or delta names a manifest the store does not hold |
| `content-missing` | error | refuse | A database-located entry's `contents` row is not in the store; adoption of a head that needs it is held |
| `content-corrupt` | error | refuse | A `contents` row's bytes do not hash to its key, or their size differs |
| `object-missing` | error | refuse | A manifest names a bucket object the bucket does not hold; adoption of a head that needs it is held |
| `object-corrupt` | error | refuse | A bucket object's bytes do not hash to its key, or their size differs |
| `location-unexpected` | warning | report | A file entry's recorded location differs from the location rule (§5.2); it is read where it is and relocated |
| `inventory-diverged` | error | hold | `entries` differs from the head's vault manifest; the manifest wins and `entries` is rewritten |
| `descriptor-mismatch` | warning | report | The bucket's `pkf-store.json` differs from the database's descriptor; the database wins and the copy is rewritten |
| `tree-mismatch` | error | refuse | The staged destination's manifest differs from the pinned source's |
| `capture-drift` | error | refuse | Captures kept drifting from the pin after the bounded retries |
| `source-busy` | warning | hold | The source has a partial plan or has not caught up; the pin waits |
| `source-changed` | warning | hold | The source changed after the pin; the transfer re-pins and re-stages |
| `edited-after-move` | warning | report | A moved folder source was edited after the switch |
| `destination-not-fresh` | error | refuse | The destination directory exists, or the destination store already has a head, objects or snapshots |
| `head-stale` | info | report | A publication lost its compare-and-swap; it is rebased or ends as Operations says |
| `head-fenced` | error | refuse | The writer's term is older than the store's, or the store is `frozen` or `moved` |
| `store-unsupported` | error | refuse | No descriptor, or an unknown `pkf_store`, `storage` or `hash` value: the store is not written |
| `index-stale` | info | report | The decoded rows reflect an older head than the current one (`store_index.seq` is behind) and are being reconciled |
| `decode-stale` | info | report | A path's decoded rows are older than its bytes, or it is undecoded, missing or orphaned (`decode_pending`); it is being re-decoded |
| `index-diverged` | error | hold | Decoded rows differ from a rebuild; the index is untrusted until rebuilt |
| `schema-mismatch` | error | hold | The live database schema differs from Appendix S |
| `collation-not-c` | error | refuse | A PostgreSQL database for `pkf-store/2` does not use the `C` collation |
| `host-state-excluded` | info | report | Dot entries were found and not selected as host state |
| `hardlink-split` | info | report | Hard-linked paths were written as independent files |
| `attribution-observed` | info | report | A change in history has no unique receipt chain and is recorded as observed |
| `history-carried-forward` | info | report | An unavailable file kept its previous blob in a history commit |
| `history-never-held` | info | report | An unavailable file that history never held is absent from the commit |

## 11. Changes from 0.16

**Changed**
- §5: the objects encoding became the **database encoding** (R140, R141). The database is the source of truth for
  the inventory, the bytes of notes and configuration, the manifests and the head; the bucket holds every other
  file's bytes, addressed only by hash. The decoded rows stay an index with the same rebuild rule, now from
  `contents` (R141).
- The head is the `store_head` row, advanced by compare-and-swap; head records are `store_heads` rows (R141).
  Terms, fencing, `frozen` and `moved` are unchanged.
- The commit protocol is one database transaction after the bucket puts, with the compare-and-swap first; plainkeep
  puts decoded rows and the receipt in the same transaction. A flush is one such transaction (R141, R147).
- The descriptor moved into the database (`store_meta` row `descriptor`), with a copy at `pkf-store.json` in the
  bucket; it now names the bucket, the snapshot policy and the retention thinning; `pkf_store` is 2;
  `head_authority` is gone (R141, R143).
- Pins moved from `pins/<id>.json` in the bucket to `store_pins`, with the reason `snapshot` (R141, R143).
- Retention gained `keep_every_minutes`, because flushes publish often; the live set and collection now cover
  `contents` rows (by `touched_at`), manifest rows and their delta chains, and bucket objects that snapshots name
  (R140, R143, R147).
- `pkf-store/1` became `pkf-store/2` (Appendix S, R140–R142); every change is listed in Appendix S.4. The tables and
  columns Query reads keep their names and meanings.
- §6.2: the independence test for the database form is the single-transaction SQL procedure, and the restart rule
  is §5.11's reconcile rule, detecting stale rows by `notes.raw_hash` and `decode_pending` (R142).
- §6.3: the store an organisation owns is a database and a bucket; take-out MAY be a copy of the bucket snapshots
  (R141, R143).
- §7: transfers pin a store after flushing live documents; staging, activation and switching use database rows
  (R140, R141, R147). The archive format is unchanged; take-out exports flushed bytes (R156).
- §8: what may differ includes where a store keeps bytes and live-document state; refusals add `content-missing`,
  `content-corrupt` and `manifest-missing` (R140, R151).
- §9.3: a store MUST back up its database (it holds the notes, `store_receipts` and pins) and its bucket; a PKF backup
  writes the bucket-snapshot layout (R141, R143).
- §9.2, §9.4: history holds flushed states only; a flush's actors become `actors` in the head record and `PKF-Actor`
  trailers (R147, R151, R156).
- The claim `store-objects` became `store-database` (R140).

**New**
- §2.7 roles, and §5.2 the location rule: notes and configuration up to 8 MiB in `contents`, everything else in the
  bucket, decided by path and size alone (R140).
- §5.5 manifest deltas (`pkf-tree-delta/1`) with a depth limit of 32 (R147).
- §5.13 bucket snapshots: `snapshots/<seq>/` with `head.json`, whole manifests, and note contents exported to
  `objects/sha256/`; complete and self-describing; take-out may be served from them; on by default at A5 (R143).
- §5.15 live-document state: outside `pkf-store/2`, in `x_core_live_` tables or a separate schema, never part of the
  logical vault (R144, R151, R152).
- §2.4 the opt-in history set: `.automerge/<path>.automerge` files carried as host state at export (R151).
- §5.11 the reconcile rule, the views `decode_pending`, `contents_missing` and `location_expected`, and the
  recomputation of inventory-dependent rows (R142).
- §5.7 path terms: `store_path_terms`, granted under the head lock, checked in every publication's transaction, so
  only a live note's session writer commits to it while its session is open (R146).
- The head record field `actors` (R151).
- Diagnostics `content-missing`, `content-corrupt`, `manifest-missing`, `location-unexpected`, `inventory-diverged`,
  `descriptor-mismatch` and `decode-stale` (R140–R142).
- This round's run of Appendix S on SQLite 3.54.0 and PostgreSQL 17.11 (§10.2).

**Removed**
- The bucket as the source of truth, and the bucket's `manifests/`, `head/` and `pins/` (R141).
- Bucket head authority: the create-only put of `head/<seq>` as the compare-and-swap, the `head_authority` setting,
  mirroring head records from the database to the bucket, and the code `conditional-put-unsupported` (R141).
- The claim `store-objects` and its limits "bucket authority only", "database authority only" and "no database"
  (R140, R141).

## Appendix S. `pkf-store/2` (normative)

### S.1 How to execute it

Execute the SQL below, statement by statement (each ends with `;` at the end of a line). It uses only portable types
(`TEXT`, `INTEGER`, `BIGINT`, `DOUBLE PRECISION`, and a byte type), `CHECK` constraints, primary and foreign keys
(some deferred), a partial unique index and plain views: no JSON functions, no generated columns, no triggers.

**The byte type.** SQLite and PostgreSQL share no name for a byte string. The text below spells it `BYTEA`:
- **PostgreSQL** runs the text exactly as written.
- **SQLite** runs it with each of the two type names `BYTEA` (`contents.data`, `manifests.data`) replaced by `BLOB`.
  This substitution is the only difference between the two engines, and schema verification on SQLite expects
  `BLOB`. (SQLite would accept `BYTEA`, but gives it numeric affinity, which turns text that looks like a number into
  an integer; §10.2.)

On PostgreSQL, create the database with the `C` collation (`CREATE DATABASE … LOCALE 'C' TEMPLATE template0`) and
set the schema with `search_path`; on SQLite, enable WAL and `PRAGMA foreign_keys = ON` on every connection that
writes. Hashes are lowercase hexadecimal text; times are RFC 3339 UTC text; booleans are `0` and `1`. Byte strings
are bound as byte parameters (SQLite blobs, PostgreSQL `bytea`), never as text. It was executed on SQLite 3.54.0 and
PostgreSQL 17.11 (§10.2).

```sql
-- PKF Storage 0.17, Appendix S: the pkf-store/2 schema.
-- Portable SQL for SQLite 3 and PostgreSQL. One schema instance holds one vault.
-- Every statement ends with ';' at the end of a line.
-- Bytes are spelled BYTEA. PostgreSQL runs this text as written. SQLite runs it with every
-- type name BYTEA replaced by BLOB (S.1).
-- PostgreSQL: create the database with the C collation (LOCALE 'C', TEMPLATE template0).

-- Part 1. Bytes and manifests: the source of truth -----------------------------------------

CREATE TABLE contents (
  sha256      TEXT   NOT NULL PRIMARY KEY CHECK (length(sha256) = 64),
  size        BIGINT NOT NULL CHECK (size >= 0 AND size <= 8388608),
  data        BYTEA  NOT NULL,
  touched_at  TEXT   NOT NULL,
  CHECK (length(data) = size)
);

CREATE TABLE manifests (
  tree            TEXT    NOT NULL PRIMARY KEY CHECK (length(tree) = 64),
  base            TEXT    REFERENCES manifests (tree),
  depth           INTEGER NOT NULL CHECK (depth >= 0 AND depth <= 32),
  data            BYTEA   NOT NULL,
  manifest_bytes  BIGINT  NOT NULL CHECK (manifest_bytes >= 11),
  entry_count     BIGINT  NOT NULL CHECK (entry_count >= 0),
  file_bytes      BIGINT  NOT NULL CHECK (file_bytes >= 0),
  CHECK ((base IS NULL AND depth = 0) OR (base IS NOT NULL AND depth >= 1))
);

-- Part 2. The head, its history and coordination --------------------------------------------

CREATE TABLE store_meta (
  name  TEXT NOT NULL PRIMARY KEY,
  val   TEXT NOT NULL
);

CREATE TABLE store_heads (
  seq            BIGINT NOT NULL PRIMARY KEY CHECK (seq >= 1),
  tree           TEXT   NOT NULL REFERENCES manifests (tree) DEFERRABLE INITIALLY DEFERRED,
  host_tree      TEXT   REFERENCES manifests (tree) DEFERRABLE INITIALLY DEFERRED,
  previous_tree  TEXT   CHECK (previous_tree IS NULL OR length(previous_tree) = 64),
  term           BIGINT NOT NULL CHECK (term >= 1),
  state          TEXT   NOT NULL CHECK (state IN ('active', 'frozen', 'moved')),
  writer         TEXT   NOT NULL,
  actor          TEXT,
  at             TEXT   NOT NULL,
  receipt        TEXT,
  record         TEXT   NOT NULL
);

CREATE TABLE head_roots (
  seq        BIGINT NOT NULL REFERENCES store_heads (seq) ON DELETE CASCADE,
  root_name  TEXT   NOT NULL,
  tree       TEXT   NOT NULL REFERENCES manifests (tree) DEFERRABLE INITIALLY DEFERRED,
  PRIMARY KEY (seq, root_name)
);

CREATE TABLE store_head (
  one_row     INTEGER NOT NULL PRIMARY KEY CHECK (one_row = 1),
  seq         BIGINT  NOT NULL REFERENCES store_heads (seq) DEFERRABLE INITIALLY DEFERRED,
  tree        TEXT    NOT NULL CHECK (length(tree) = 64),
  term        BIGINT  NOT NULL CHECK (term >= 1),
  state       TEXT    NOT NULL CHECK (state IN ('active', 'frozen', 'moved')),
  updated_at  TEXT    NOT NULL
);

CREATE TABLE store_path_terms (
  path        TEXT   NOT NULL PRIMARY KEY,
  term        BIGINT NOT NULL CHECK (term >= 1),
  state       TEXT   NOT NULL CHECK (state IN ('session', 'released')),
  holder      TEXT,
  changed_at  TEXT   NOT NULL,
  CHECK ((state = 'session' AND holder IS NOT NULL) OR (state = 'released' AND holder IS NULL))
);

CREATE TABLE store_pins (
  pin_id      TEXT NOT NULL,
  tree        TEXT NOT NULL CHECK (length(tree) = 64),
  reason      TEXT NOT NULL CHECK (reason IN ('transfer', 'backup', 'history', 'person', 'retention', 'snapshot')),
  until_at    TEXT,
  pin_by      TEXT,
  created_at  TEXT NOT NULL,
  PRIMARY KEY (pin_id, tree)
);

CREATE TABLE store_receipts (
  request_id       TEXT   NOT NULL PRIMARY KEY,
  principal        TEXT   NOT NULL DEFAULT '',
  idempotency_key  TEXT,
  outcome          TEXT   NOT NULL CHECK (outcome IN ('applied', 'proposed', 'held', 'contested', 'refused', 'partial', 'unknown')),
  seq              BIGINT,
  receipt          TEXT   NOT NULL,
  at               TEXT   NOT NULL
);

CREATE UNIQUE INDEX store_receipts_idem ON store_receipts (principal, idempotency_key) WHERE idempotency_key IS NOT NULL;

CREATE TABLE store_snapshots (
  seq   BIGINT NOT NULL PRIMARY KEY CHECK (seq >= 1),
  tree  TEXT   NOT NULL CHECK (length(tree) = 64),
  at    TEXT   NOT NULL
);

-- Part 3. The current inventory -----------------------------------------------------------

CREATE TABLE entries (
  path      TEXT   NOT NULL PRIMARY KEY,
  kind      TEXT   NOT NULL CHECK (kind IN ('d', 'f', 'x')),
  size      BIGINT,
  sha256    TEXT,
  location  TEXT   CHECK (location IS NULL OR location IN ('db', 'bucket')),
  parent    TEXT,
  name      TEXT   NOT NULL,
  path_key  TEXT,
  role      TEXT   CHECK (role IS NULL OR role IN ('dir', 'note', 'asset', 'config', 'ignored')),
  CHECK ((kind = 'd' AND size IS NULL AND sha256 IS NULL AND location IS NULL AND (role IS NULL OR role = 'dir'))
      OR (kind <> 'd' AND size >= 0 AND length(sha256) = 64 AND (role IS NULL OR role <> 'dir'))),
  CHECK (location IS NULL OR location = 'bucket' OR size <= 8388608)
);

CREATE INDEX entries_sha256 ON entries (sha256);
CREATE INDEX entries_parent ON entries (parent);
CREATE INDEX entries_path_key ON entries (path_key);

-- Part 4. The decoded index: rebuildable from the bytes -------------------------------------

CREATE TABLE store_index (
  one_row     INTEGER NOT NULL PRIMARY KEY CHECK (one_row = 1),
  seq         BIGINT  NOT NULL CHECK (seq >= 1),
  tree        TEXT    NOT NULL CHECK (length(tree) = 64),
  codec       TEXT    NOT NULL,
  resolver    TEXT    NOT NULL,
  indexed_at  TEXT    NOT NULL
);

CREATE TABLE notes (
  path          TEXT   NOT NULL PRIMARY KEY REFERENCES entries (path) ON DELETE CASCADE,
  title         TEXT   NOT NULL,
  id            TEXT,
  type          TEXT,
  text_state    TEXT   NOT NULL CHECK (text_state IN ('utf8', 'invalid-utf8', 'contains-nul')),
  header_state  TEXT   NOT NULL CHECK (header_state IN ('none', 'readable', 'unreadable', 'disputed', 'undecodable')),
  header_json   TEXT,
  body          TEXT,
  header_start  BIGINT,
  header_end    BIGINT,
  body_start    BIGINT,
  content_hash  TEXT   NOT NULL CHECK (length(content_hash) = 64),
  raw_hash      TEXT   NOT NULL CHECK (length(raw_hash) = 64),
  revision      TEXT   NOT NULL CHECK (length(revision) = 64),
  CHECK ((text_state = 'utf8' AND header_state <> 'undecodable' AND body IS NOT NULL AND body_start IS NOT NULL)
      OR (text_state <> 'utf8' AND header_state = 'undecodable' AND header_json IS NULL AND body IS NULL)),
  CHECK (header_json IS NULL OR header_state IN ('readable', 'disputed'))
);

CREATE INDEX notes_id ON notes (id);
CREATE INDEX notes_type ON notes (type);
CREATE INDEX notes_content_hash ON notes (content_hash);

CREATE TABLE note_props (
  path       TEXT    NOT NULL REFERENCES notes (path) ON DELETE CASCADE,
  prop       TEXT    NOT NULL,
  prop_pos   INTEGER NOT NULL CHECK (prop_pos >= 0),
  kind       TEXT    NOT NULL CHECK (kind IN ('null', 'bool', 'number', 'text', 'list', 'unsupported')),
  v_text     TEXT,
  v_bool     INTEGER CHECK (v_bool IS NULL OR v_bool IN (0, 1)),
  v_exact    TEXT,
  v_num      DOUBLE PRECISION,
  v_num_key  TEXT    CHECK (v_num_key IS NULL OR length(v_num_key) = 51),
  items      INTEGER CHECK (items IS NULL OR items >= 0),
  PRIMARY KEY (path, prop),
  CHECK ((kind = 'list') = (items IS NOT NULL))
);

CREATE INDEX note_props_prop ON note_props (prop, kind);

CREATE TABLE note_items (
  path       TEXT    NOT NULL,
  prop       TEXT    NOT NULL,
  item_pos   INTEGER NOT NULL CHECK (item_pos >= 0),
  kind       TEXT    NOT NULL CHECK (kind IN ('null', 'bool', 'number', 'text', 'unsupported')),
  v_text     TEXT,
  v_bool     INTEGER CHECK (v_bool IS NULL OR v_bool IN (0, 1)),
  v_exact    TEXT,
  v_num      DOUBLE PRECISION,
  v_num_key  TEXT    CHECK (v_num_key IS NULL OR length(v_num_key) = 51),
  PRIMARY KEY (path, prop, item_pos),
  FOREIGN KEY (path, prop) REFERENCES note_props (path, prop) ON DELETE CASCADE
);

CREATE INDEX note_items_prop ON note_items (prop, kind);

CREATE TABLE diagnostics (
  path      TEXT    NOT NULL REFERENCES entries (path) ON DELETE CASCADE,
  diag_pos  INTEGER NOT NULL CHECK (diag_pos >= 0),
  code      TEXT    NOT NULL,
  line_no   INTEGER CHECK (line_no IS NULL OR line_no >= 1),
  detail    TEXT    NOT NULL DEFAULT '',
  PRIMARY KEY (path, diag_pos)
);

CREATE INDEX diagnostics_code ON diagnostics (code);

CREATE TABLE links (
  source           TEXT    NOT NULL REFERENCES notes (path) ON DELETE CASCADE,
  occ              INTEGER NOT NULL CHECK (occ >= 0),
  form             TEXT    NOT NULL CHECK (form IN ('header', 'wikilink', 'embed', 'link', 'image')),
  link_text        TEXT    NOT NULL,
  link_path        TEXT    NOT NULL,
  fragment         TEXT,
  nav_status       TEXT    NOT NULL CHECK (nav_status IN ('resolved', 'unresolved', 'host-dependent', 'external')),
  nav_path         TEXT,
  target_status    TEXT    NOT NULL CHECK (target_status IN ('resolved', 'ambiguous', 'missing', 'external')),
  target_path      TEXT,
  target_id        TEXT,
  target_reason    TEXT,
  fragment_status  TEXT    NOT NULL CHECK (fragment_status IN ('none', 'ok', 'broken-heading', 'broken-anchor', 'ambiguous-heading', 'not-checked')),
  warnings         TEXT    NOT NULL DEFAULT '',
  PRIMARY KEY (source, occ)
);

CREATE INDEX links_target_path ON links (target_path);
CREATE INDEX links_nav_path ON links (nav_path);
CREATE INDEX links_target_id ON links (target_id);

CREATE TABLE link_candidates (
  source    TEXT    NOT NULL,
  occ       INTEGER NOT NULL,
  fn        TEXT    NOT NULL CHECK (fn IN ('navigate', 'target')),
  cand_pos  INTEGER NOT NULL CHECK (cand_pos >= 0),
  path      TEXT    NOT NULL,
  PRIMARY KEY (source, occ, fn, cand_pos),
  FOREIGN KEY (source, occ) REFERENCES links (source, occ) ON DELETE CASCADE
);

-- Part 5. Views ---------------------------------------------------------------------------

CREATE VIEW ids_contested AS
  SELECT id, COUNT(*) AS copies FROM notes WHERE id IS NOT NULL GROUP BY id HAVING COUNT(*) > 1;

CREATE VIEW path_collisions AS
  SELECT path_key, COUNT(*) AS copies FROM entries WHERE path_key IS NOT NULL GROUP BY path_key HAVING COUNT(*) > 1;

CREATE VIEW objects_referenced AS
  SELECT DISTINCT sha256 FROM entries WHERE location = 'bucket';

CREATE VIEW contents_missing AS
  SELECT e.path, e.sha256 FROM entries e
   WHERE e.location = 'db' AND NOT EXISTS (SELECT 1 FROM contents c WHERE c.sha256 = e.sha256);

CREATE VIEW location_expected AS
  SELECT e.path, e.location,
         CASE WHEN e.size <= 8388608
                AND (substr(e.name, length(e.name) - 2) = '.md'
                  OR substr(e.name, length(e.name) - 4) = '.base'
                  OR substr(e.path, 1, 10) = 'plainkeep/')
              THEN 'db' ELSE 'bucket' END AS expected
    FROM entries e WHERE e.kind <> 'd';

CREATE VIEW decode_pending AS
  SELECT e.path AS path, 'undecoded' AS reason FROM entries e
   WHERE e.role IS NULL OR e.path_key IS NULL
  UNION ALL
  SELECT e.path, 'stale' FROM entries e JOIN notes n ON n.path = e.path
   WHERE n.raw_hash <> e.sha256
  UNION ALL
  SELECT e.path, 'missing' FROM entries e
   WHERE e.role IN ('note', 'config') AND NOT EXISTS (SELECT 1 FROM notes n WHERE n.path = e.path)
  UNION ALL
  SELECT n.path, 'orphan' FROM notes n
   WHERE NOT EXISTS (SELECT 1 FROM entries e WHERE e.path = n.path AND e.role IN ('note', 'config'));
```

### S.2 Column rules

| Table, column | Rule |
|---|---|
| `contents` | One row per distinct database-located byte string (§5.2). `sha256` is the SHA-256 of `data`; `size` is `length(data)` and at most 8,388,608; `data` is a byte string (on SQLite, `typeof(data)` is `blob`; a text value there is `content-corrupt`); `touched_at` is set on insert and refreshed by every writer that reuses the row (§5.10) |
| `manifests` | One row per manifest the store holds (§5.5). `data` is the whole manifest when `base` is `NULL` (`depth` 0), else a `pkf-tree-delta/1` delta on `base` (`depth` = the base's + 1, at most 32). `manifest_bytes`, `entry_count` and `file_bytes` describe the whole manifest: its length, its number of entries, and the sum of its file sizes |
| `store_meta` | Rows `schema` = `pkf-store/2`, `store_id`, `descriptor` (the descriptor's JSON text, §5.4), `codec` (the Files codec version), `resolver` (the link resolver version); `vault_id` when the vault has one |
| `store_heads` | One row per retained head record (§5.6); `host_tree` and `previous_tree` as the record's `host` and `previous`; `record` is the head record's JSON exactly as a bucket snapshot's `head.json` holds it |
| `head_roots` | One row per declared root of a head record |
| `store_head` | One row, created by the `INSERT` of seq 1 that activates a store; then written only by §5.7's compare-and-swap (and locked, unchanged, by its head lock). `seq` names its `store_heads` row |
| `store_path_terms` | One row per path that has ever had a session term (§5.7). `term` only grows; `state` is `session` with a `holder`, or `released` with none. Never deleted, never transferred |
| `store_pins` | One row per pinned tree of each pin (§5.10); `created_at` RFC 3339 UTC |
| `store_receipts.receipt` | The receipt as [Operations §6](pkf-0.17-operations.md) defines it, as JSON text; `seq` the head it published, when it published one |
| `store_snapshots` | One row per bucket snapshot published (§5.13): an index of the bucket, rebuilt by listing `snapshots/*/head.json` |
| `entries` | One row per entry of the head's vault manifest. `location` is `db` or `bucket` for every file entry of a store, `NULL` for directories (and for files only in Core's folder index, §5.11) |
| `entries.parent` | The parent directory's path, `NULL` at the root. `name` is the last component |
| `entries.path_key` | The collision keys of the path's components (Files App. N2) joined by `/`; `NULL` until decoded |
| `entries.role` | §2.7; `NULL` until decoded |
| `store_index` | The head the decoded rows as a whole reflect (§5.11), and the codec and resolver versions |
| `notes.title` | The file name without `.md` ([Files §5](pkf-0.17-files.md)) |
| `notes.raw_hash` | The raw hash of the bytes the row was decoded from; equal to `entries.sha256` once reconciled |
| `notes.header_state` | `none` (no header), `readable`, `unreadable` (a located header that is not a readable map), `disputed` (`fence-disputed`, [Files §6](pkf-0.17-files.md)), `undecodable` (the text could not be decoded) |
| `notes.header_start`, `header_end` | Byte offsets of the first byte of the opening fence line and the byte after the closing fence line's ending; `NULL` without a header |
| `notes.body_start`, `body` | The byte offset where the body starts, and the decoded text from there to the end, line endings unchanged |
| `note_props.prop`, `prop_pos` | The key as decoded, and its 0-based position in the header |
| `note_props.kind`, `items` | `list` with `items` = the number of items, which are rows of `note_items` with `item_pos` 0, 1, … |
| `v_text` | A text value; for `unsupported`, the source spelling Files App. C1 encodes |
| `v_bool` | `0` or `1` for `bool` |
| `v_exact`, `v_num`, `v_num_key` | For `number`: the exact decimal text (Files App. C1); the nearest binary64, ties to even, `NULL` when out of range; the key of S.3, `NULL` when S.3 gives none |
| `diagnostics` | Every Files diagnostic for the entry, in the order the codec reports them, `diag_pos` from 0 |
| `links` | One row per occurrence in Files App. L1 order, `occ` from 0; `link_path` and `fragment` from App. L2; `warnings` is the sorted warning codes joined by single spaces, empty when none |
| `link_candidates` | For `host-dependent` navigation, the candidates in Obsidian's ranking; for `ambiguous` targets, the candidates sorted by path bytes |
| `location_expected` | The location rule of §5.2 in SQL, for every file entry: `expected` beside the recorded `location` |
| `decode_pending` | Every path the reconcile rule must re-decode (§5.11), with `reason` `undecoded`, `stale`, `missing` or `orphan`; a path may appear with two reasons |

### S.3 The number key

`v_num_key` orders exact numbers correctly under any byte-wise or `C` comparison of text. For a number with the
canonical decimal of Files App. C1, let `d` be its significant digits (no leading or trailing zeros) and `a` its
adjusted exponent (`a = len(d) + e − 1`, as in App. C1). The key is 51 ASCII digits:

| Number | Key |
|---|---|
| zero | `1` followed by 50 `0` |
| positive | `2`, then `a + 1000000000` as 10 digits, then `d` padded on the right with `0` to 40 digits |
| negative | `0`, then `999999999 − a` as 10 digits, then each digit of `d` padded to 40 digits replaced by 9 minus itself |

There is no key (`NULL`) when `d` has more than 40 digits or `|a|` exceeds 999,999,999. Examples: `12.5` and
`12.50` give `2` `1000000001` `125` + 37 × `0`; `-12.5` gives `0` `0999999998` `874` + 37 × `9`; `1e21` gives
`2` `1000000021` `1` + 39 × `0`. Checked on 20,000 random pairs: the key order equals the numeric order.

### S.4 Changes from `pkf-store/1`

| Change | Tables and columns |
|---|---|
| New tables | `contents` (sha256, size, data, touched_at); `store_path_terms` (path, term, state, holder, changed_at); `store_snapshots` (seq, tree, at) |
| New columns | `manifests.base`, `manifests.depth`, `manifests.data` (the manifest is stored, not only described); `entries.location`; `store_pins.pin_by`, `store_pins.created_at` |
| Columns now nullable | `entries.path_key` and `entries.role`: `NULL` until decoded (§5.11) |
| New constraints | `store_head.seq` references `store_heads`; `store_heads.tree`, `store_heads.host_tree` and `head_roots.tree` reference `manifests`, all deferred to commit; `manifests.base` references `manifests`; `entries` limits a database location to 8,388,608 bytes |
| Meaning changed | `store_head` is always authoritative (no bucket authority); `store_heads` holds the head records (no bucket copy); `store_pins` is authoritative (no `pins/`); `notes.raw_hash` is defined as the hash the row was decoded from; `store_pins.reason` gains `snapshot`; `store_meta` loses `head_authority` and gains `descriptor`; `objects_referenced` lists bucket-located entries only; `path_collisions` skips undecoded entries |
| New views | `contents_missing`, `location_expected`, `decode_pending` |
| Order of creation | Byte and manifest tables first, then the head tables, the inventory, the decoded index and the views, so that every foreign key names an existing table on PostgreSQL |
| Unchanged | Every column of `notes`, `note_props`, `note_items`, `diagnostics`, `links`, `link_candidates`, `store_index`, `store_receipts`, and the `path`, `kind`, `size`, `sha256`, `parent` and `name` of `entries`: Query's derived tables ([Query §6.1](pkf-0.17-query.md)) compile unchanged |
