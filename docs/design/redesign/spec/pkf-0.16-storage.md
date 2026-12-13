---
doc: pkf-0.16-storage
title: "PKF 0.16 · Storage"
kind: spec
status: current
supersedes: pkf-0.15
date: 2026-12-10
---
# PKF 0.16 · Storage

**Status:** current · **Date:** 10 Dec 2026 · **Part of:** [PKF 0.16](pkf-0.16.md) · **Replaces:** [PKF 0.15](pkf-0.15.md) §§19.1 (`pkf-tree/1`), 29, 32, Appendix B

**See also:** [PKF Essentials 0.16](pkf-essentials-0.16.md) · [Core r16](../engine/core-r16.md) · [Page 34 · Decisions](../pages/34-review-response.md) · [Files](pkf-0.16-files.md) · [Operations](pkf-0.16-operations.md) · [Query](pkf-0.16-query.md) · [Hosts](pkf-0.16-hosts.md) · [Capabilities](pkf-0.16-capabilities.md)

This part defines **one logical vault** and the ways it is stored: as a **folder** (a directory, or a Git working
tree) and as **objects** (content-addressed bytes in a bucket, with a database as an index). It defines the
byte-exact tree encoding `pkf-tree/2`, the bucket layout, the `pkf-store/1` database schema (Appendix S), the
independence test, transfer between encodings in both directions, what a transfer keeps, may change or must refuse,
and history, snapshots and backups. It is written for anyone who stores a PKF vault, moves one, backs one up or
takes one out of a hosted service: the plainkeep engine, the hosted web app (A5), an importer, a backup tool, and an
A1 repository script that wants to verify a take-out. It carries the claims `store-folder`, `store-objects` and
`transfer` ([Suite §3.2](pkf-0.16.md)). MUST, SHOULD and MAY follow RFC 2119.

## 1. Scope

**The bytes are the vault.** Every encoding stores the exact bytes at each path. Everything decoded from those
bytes (headers, values, links, ids, hashes other than the raw hash) is an index, rebuilt from the bytes under a
named codec version. No encoding, transfer, import, export or backup:
- mints, removes or changes an id ([Files §12](pkf-0.16-files.md));
- rewrites a name, normalises a path to NFC or folds its case;
- changes line endings, a byte-order mark, header fences, quoting, key order, comments or list style;
- re-serialises a header from decoded values.

Storage does not define where the engine keeps device state ([Core r16 §3](../engine/core-r16.md)), how the
engine backs up its own unfinished work ([Core r16 §8](../engine/core-r16.md)), or replication between live copies
([Capabilities §2](pkf-0.16-capabilities.md)).

| Term | Meaning |
|---|---|
| **Logical vault** | The inventory of entries a vault consists of, with its host state and declared external roots (§2) |
| **Entry** | One path in the inventory: a directory (`d`), a regular file (`f`) or a regular file with its execute bit set (`x`) |
| **Raw hash** | SHA-256 of a file's bytes, 64 lowercase hexadecimal digits ([Files §7](pkf-0.16-files.md)) |
| **Manifest** | The `pkf-tree/2` encoding of a set of entries (§3) |
| **Tree hash** | SHA-256 of a manifest's bytes. The round-trip invariant |
| **Encoding** | A way to store a logical vault: the **folder form** (§4) or the **objects form** (§5) |
| **Store** | One objects-form vault: a store root in a bucket or a directory, and optionally a `pkf-store/1` database |
| **Object** | The raw bytes of one file, stored under its raw hash |
| **Head** | The store's current manifest, named by the newest **head record** (§5.3) |
| **Authority** | Where the head is decided: the bucket or the database (§5.4) |
| **Term** | A number in every head record. A writer whose term is older than the store's is fenced (§5.4) |
| **Pin** | A record that keeps a manifest and its objects from garbage collection (§5.7) |
| **Transfer** | A verified move or copy of a logical vault between encodings or locations (§7) |
| **Host state** | Dot-named entries a person chose to carry beside the vault (§2.4) |
| **Declared root** | A folder outside the vault that the vault manifest names, whose referenced files a transfer captures (§2.5) |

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
resource forks. Two entries with the same bytes remain two entries. Two paths that are hard links to one file are two
entries; a transfer may write them as two independent files (`hardlink-split`, info).

A directory is an entry even when it is empty, and every directory that contains an entry is itself an entry. A
directory whose only contents are dot entries (§2.3) is an empty directory of the inventory.

### 2.2 Paths

- A path is the sequence of names the file system returned, from the vault root down, joined by `/`. It is a
  Unicode string encoded in UTF-8, exactly as stored: **no NFC rewrite, no case folding**. A name in NFD stays in
  NFD; `Café.md` composed and `Café.md` decomposed are two different paths ([Files §8](pkf-0.16-files.md)).
- A POSIX file system returns bytes: they MUST be valid UTF-8. A Windows file system returns UTF-16: it is converted
  to UTF-8, and an unpaired surrogate makes the name unrepresentable. Git stores bytes: as POSIX.
- A **representable** name is valid UTF-8, is not empty, is not `.` or `..`, and contains no `/`, NUL (U+0000),
  LF (U+000A) or CR (U+000D). Anything else is `path-unrepresentable` with reason `encoding` or `control`, and holds
  every transfer that includes it.
- A name that is representable but not portable ([Files §8.1](pkf-0.16-files.md)) is carried as it is and reported
  `name-unportable` (a Files code). It is refused only by a destination that cannot store it (§4.4).
- The **collision key** of each name ([Files §8.2](pkf-0.16-files.md), Appendix N) is computed for checks and
  indexes. It is never an entry's identity: two entries whose keys are equal are both in the inventory.

### 2.3 What is in the inventory, and what is not

| Set | Examples | In the inventory | How it moves |
|---|---|---|---|
| Notes, assets, templates, unknown files | `Home.md`, `Projects/Roof.md`, `scan.pdf`, `board.canvas`, `notes.txt` | **yes** | As entries |
| Shared PKF configuration | everything under `plainkeep/`: `vault.md`, `types/`, `proposals/`, `log/`, `mirrors/`, the library lock | **yes** | As entries |
| Paths matched by `ignore` globs | `Archive/Old export/**` | **yes**: `ignore` excludes paths from indexing, validation and plainkeep's writes, not from the vault ([Files App. I](pkf-0.16-files.md)) | As entries |
| Root files outside `plainkeep/` | `AGENTS.md`, `README.md`, `mdbase.yaml` | **yes** | As entries |
| Device state | `.plainkeep/` | never | Not moved. Core keeps it, or rebuilds it ([Core r16 §3](../engine/core-r16.md)) |
| Git repository internals | `.git/` (a directory, or the file a linked worktree has) | never | History travels as a repository (§9.4) |
| AppleDouble companions | `._<name>` on FAT and exFAT volumes | never | Every reader and every inventory MUST ignore them |
| Other dot entries | `.obsidian/`, `.trash/`, `.github/`, `.gitattributes`, `.gitignore`, `.DS_Store`, `.gitkeep` | no | **Host state**, carried only when selected (§2.4) |
| Files in declared roots | `root:files/Clients/Acme/contract.pdf` | no | Captured into a root manifest by a whole-vault transfer (§2.5) |
| Symbolic links, reparse points, mount points, FIFOs, sockets, devices, Git submodules | | never | Refused (§8.3) |
| Unhydrated placeholders | an evicted iCloud file | yes, but its bytes are not present | Refused until hydrated (§8.3) |

**Dot names are hidden and reserved** ([Files §3](pkf-0.16-files.md)): a file or folder whose name starts with a dot
is never a note or an asset, and neither is anything under it. This holds at every depth: `Projects/.DS_Store` and a
bundle's `.git` are not entries.

**Discovery never follows** a symbolic link, a Windows reparse point or a mount point onto another volume
([Files App. L7](pkf-0.16-files.md)). Each is listed and reported; nothing is read through it. Inside the
inventory, or inside selected host state, each one refuses a transfer.

### 2.4 Host state

**Host state** is the set of dot entries (and everything under them) that a person selects to carry beside the
vault, outside its tree hash. It exists so that an editor's configuration, a Git host's settings and a CI workflow
survive a move to A5 and back.

- Host state is **opt-in**. A transfer preview lists every dot entry it found and which ones are selected; those
  left out are reported `host-state-excluded` (info).
- The selection is a list of globs over dot paths ([Files App. I](pkf-0.16-files.md) syntax, applied to the dot
  entries only). Host profiles propose defaults: `obsidian` proposes `.obsidian/` ([Hosts §2](pkf-0.16-hosts.md));
  `git` proposes `.gitattributes`, `.gitignore` and `.github/` ([Hosts §3](pkf-0.16-hosts.md)).
- `.plainkeep/`, `.git/` and `._*` are never host state, whatever the selection.
- Host state has its own manifest, in the same `pkf-tree/2` encoding, with paths relative to the vault root. Its
  tree hash is separate from the vault's. A change to host state is not a change to the vault.
- Every rule of §2.2 and §8.3 applies to selected host state as it does to the inventory.

### 2.5 Declared external roots

Large originals may live outside the vault, in a folder such as `~/files`. The vault manifest MAY declare such
folders as **roots** with portable names, and a note refers to a file in one as `root:<name>/<path>`
([Files §§4, 10](pkf-0.16-files.md)).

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
member identities and credentials are not in the logical vault ([Core r16 §§3, 8](../engine/core-r16.md)). Nor are
memberships, roles and access control: they belong to the service, the Git host or the engine's policy, and a
take-out carries actors, never access ([Suite §2](pkf-0.16.md)). Nor is history (§9). Timestamps, inodes and the
other fields §2.1 excludes are not content; a time a person wrote into a note is content, because it is bytes.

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
folder → objects → folder, and objects → folder → objects, MUST each reproduce it.

A tree hash computed from a folder has one of three states, and every receipt and report that shows a tree hash
shows its state:

| State | Meaning |
|---|---|
| `recorded` | Every kind came from a volume that records execute bits |
| `evidenced` | Some kinds came from mode evidence (§3.3); the receipt names the evidence (a manifest's tree hash, the Git index, or an assertion) |
| `unverifiable` | At least one regular file has an unknown mode. No tree hash is computed; the report lists the paths (`modes-unverifiable`, warning) |

A fresh copy on a mode-less volume, with no evidence, therefore reports `unverifiable` where a copy with evidence
reports `evidenced` with the same tree hash. Two copies never compute two different hashes for the same bytes
(the round-ten finding this rule fixes). Per-file byte verification is unaffected by modes.

### 3.5 Where `pkf-tree/2` is used

| Use | Paths relative to | Defined in |
|---|---|---|
| A whole vault | the vault root | §§4–5 |
| Selected host state | the vault root (dot paths only) | §2.4 |
| A declared root's captured files | that root | §2.5 |
| A bundle (its main file and members) | the bundle folder; dot entries are not members | [Types §8](pkf-0.16-types.md) |
| A bundle's byte precondition | as above | [Operations §4](pkf-0.16-operations.md) |

A bundle's tree hash is computed from the vault inventory's entries under the bundle folder, with the folder prefix
removed; it is not a substring of the vault's manifest.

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

These values are vector `storage/tree-example` ([§10.2](#102-vectors-and-evidence)).

## 4. The folder encoding

### 4.1 Reading a folder

1. **Walk** the vault root without following links: `lstat` (or the platform's equivalent) every name, never
   `stat`. Read names as the file system returns them (§2.2). Obsidian lists a name under its NFC spelling, so a
   check that reads names from Obsidian's file list misses an NFD name (`proto/review6/bridge/`); read the disk.
2. **Classify** each name by §2.3: an inventory entry, host state, never carried, or refused. A dot entry is not
   descended into unless it is selected host state.
3. **Wait for a stable inventory** ([Core r16 §4.7](../engine/core-r16.md)): in a Git working tree, no `index.lock`
   when the walk starts, and the same context and Git hint at its start and its end; otherwise discard and repeat.
4. **Read bytes** of each file to compute its raw hash and size. An unhydrated placeholder is listed and never
   read implicitly: the scanner runs with dataless materialisation off, and a read of an unavailable file is an
   explicit per-file request (about 1 s each, measured on iCloud Drive; [Core r16 §4.7](../engine/core-r16.md)).
   An unread placeholder makes the inventory incomplete (`entry-unavailable`).
5. **Assign kinds** by §3.3 and compute the manifest and its tree hash, with its state.

Reading writes nothing (Files rule 1).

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
4. **Flush** like a segment ([Core r16 §8](../engine/core-r16.md)): fsync every file and directory, then rename the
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
  read by the inventory. Device state never lives in the working tree ([Core r16 §3](../engine/core-r16.md)).
- **Working-tree bytes are the vault's bytes.** Git can change bytes on checkout (`core.autocrlf`, `text` and `eol`
  attributes, `ident`, smudge filters), so the working tree can differ from the committed blob. The Git profile
  recommends `* -text` in `.gitattributes` so Git never rewrites line endings ([Hosts §3](pkf-0.16-hosts.md)).
- **Case collisions.** A Git tree can hold `Notes.md` and `notes.md`; a checkout on a case-insensitive volume holds
  one of them. Reading a working tree whose index or source tree lists a collision pair that the disk merged is
  `destination-collision` with reason `merged-on-checkout`: the inventory is incomplete and a transfer from it is
  refused. The name preflight reads the index and both trees, as [Files §8.2](pkf-0.16-files.md) requires.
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
| Names | Platform rules: Windows forbids `< > : " \ \| ? *`, controls, trailing dots and spaces, device names; maximum name and path lengths | Each failing path is `path-unrepresentable` with the reason ([Files §8.1](pkf-0.16-files.md) reasons) |
| Free space | The inventory's total size | Not enough: the transfer refuses before writing |

APFS treated all 16 probe pairs of the names test as one file, including `ß`/`ss`, `ﬁ`/`fi`, `İ`/`i̇` and two pairs
new in Unicode 16.0 (`proto/review6/names/`). A probe is evidence for one destination at one time; a later transfer
probes again.

## 5. The objects encoding

In the objects form **the bucket is the vault and the database is an index.** The bucket holds every byte; the
database holds decoded rows for queries and the coordination a hosted service needs. Dropping the database and
rebuilding it from the bucket gives the same index rows (§5.8).

### 5.1 Bucket layout

A store lives at a **store root**: a bucket, a prefix in a bucket (`s3://acme-vaults/handbook/`), or a local
directory (§5.10). Under it:

```
pkf-store.json               the descriptor (§5.2)
objects/sha256/<hex>         one object per distinct file content: the raw bytes, nothing else
manifests/sha256/<hex>       one pkf-tree/2 manifest per distinct tree: vault, host and root manifests alike
head/<seq>                   head records (§5.3); <seq> is 20 decimal digits, zero-padded
pins/<pin-id>.json           pins (§5.7)
```

- `<hex>` is the lowercase hexadecimal SHA-256 of the stored bytes. A reader MUST verify it on every read before
  trusting the bytes (`object-corrupt` on a mismatch).
- An object is stored as exactly the file's bytes. The store may compress or encrypt at rest only where a read
  returns the exact bytes (§5.11).
- Keys are fixed. An implementation MUST NOT shard, rename or add a suffix to them, so that any program can find an
  object from a manifest line alone.

### 5.2 The descriptor

`pkf-store.json` at the store root names everything a program needs to read and write the store without plainkeep:

```json
{
  "pkf_store": 1,
  "storage": "0.16",
  "store_id": "st_q7m2c4kaa7dqe5bjc2d4",
  "vault_id": "pk_vf2c4kaa7dqe5bjc2d4m",
  "hash": "sha256",
  "head_authority": "bucket",
  "database": {
    "schema": "pkf-store/1",
    "engine": "postgresql",
    "location": "op://Acme/handbook-db/connection"
  },
  "retention": { "keep_last": 100, "keep_days": 90, "grace_hours": 24 },
  "created": "2026-12-10T09:00:00Z"
}
```

| Field | Rule |
|---|---|
| `pkf_store` | `1`. A reader that does not know the value MUST NOT write the store and SHOULD NOT read it (`store-unsupported`) |
| `storage` | The Storage part version that defines the layout |
| `store_id` | `st_` and 20 lowercase base32 characters, random. It names the store, never a note; it is not a PKF id |
| `vault_id` | The vault manifest's `id` when the vault has one, else `null`. Informational: the vault's own manifest wins |
| `hash` | `sha256` |
| `head_authority` | `bucket` or `database` (§5.4) |
| `database` | `null`, or the schema version, the engine (`postgresql` or `sqlite`) and a **location**: a description or a secret reference, **never a credential** |
| `retention` | The retention policy garbage collection follows (§5.7). `grace_hours` is at least 24 |
| `created` | RFC 3339 UTC |

The descriptor is written once, with a create-only put. Only `retention` and `database.location` may change later,
by a conditional replace; any other change is a migration to a new store (§7).

### 5.3 Head records

A **head record** is a JSON object stored at `head/<seq>`, at most 64 KiB:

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
  "actor": "human:anna",
  "at": "2026-12-10T09:30:00Z",
  "receipt": "rq_5d2…",
  "from": null,
  "moved_to": null
}
```

| Field | Rule |
|---|---|
| `seq` | Equals the key's number. The first head of a store is 1; each publication adds exactly 1 |
| `tree` | The vault manifest's tree hash |
| `host`, `roots` | The host manifest's tree hash or `null`; a map from declared root name to root manifest tree hash (`{}` when none) |
| `previous` | The `tree` of head `seq − 1`, `null` for seq 1 |
| `term` | The publishing writer's term (§5.4) |
| `state` | `active`; `frozen` (no publication is accepted until a head with a higher term says `active`); or `moved` (authority has moved to `moved_to`; no further publication) |
| `writer` | The publishing program instance. A label, not a credential |
| `actor` | The actor the change is attributed to ([Files §14](pkf-0.16-files.md)), or `null` |
| `at` | RFC 3339 UTC time of publication, by the writer's clock |
| `receipt` | The operation receipt id the publication applied ([Operations §6](pkf-0.16-operations.md)), or `null` |
| `from` | On the first head of a transfer destination: `{store or location, seq, tree}` of the pinned source; else `null` |
| `moved_to` | With `state: moved`: a location description of the new authority (no credentials) |
| `device` | Optional, backups only: the tree hash of the engine's recovery manifest ([Core r16 §8](../engine/core-r16.md)) |

Head records are immutable. Readers ignore fields they do not know. The **current head** is the head record with
the greatest `seq`.

### 5.4 Authority, terms and fencing

**Bucket authority.** A publication creates `head/<seq + 1>` with a **create-only put** (S3 `If-None-Match: *`,
Google Cloud Storage `ifGenerationMatch=0`, Azure `If-None-Match: *`, a local `link()` or exclusive create). Exactly
one writer can create a given key, so the put is the compare-and-swap. The current head is found by listing
`head/` and taking the greatest key. Bucket authority needs a store whose create-only put and listing are strongly
consistent; setup probes both, and a store without them is `conditional-put-unsupported` and must use database
authority.

**Database authority.** The head is the `store_head` row of the `pkf-store/1` database (Appendix S). A publication
advances it in one transaction:

```sql
UPDATE store_head
   SET seq = :expected_seq + 1, tree = :tree, term = :term, state = :state, updated_at = :at
 WHERE one_row = 1 AND seq = :expected_seq AND term <= :term AND state = 'active';
```

One updated row means the publication won; zero rows means the head moved, the term is stale or the store is not
active. In the same transaction the writer inserts the `store_heads` row and MAY update the index rows. After commit
it **mirrors** the head record to `head/<seq>` in the bucket with a create-only put, and only then acknowledges the
publication. Recovery mirrors every `store_heads` row newer than the bucket's greatest head record before accepting
work. So the bucket alone always holds every acknowledged head; a crash between commit and mirror leaves an
unacknowledged publication whose outcome the caller sees as `unknown` until it reads the receipt.

**Terms.** Every head record carries a term. A writer MUST NOT publish when the current head's term is greater than
its own, or when its state is not `active` (`head-fenced`). A writer or a transfer that takes authority publishes a
head with a higher term (and, during a switch, `state: frozen`), so every writer that read an older head loses its
compare-and-swap and then sees the newer term. This is the store's **fencing at the point of effect**: Operations
level 2 presents the writer's term ([Operations §7](pkf-0.16-operations.md)) and the store refuses a stale one.
How a writer obtains a term (a lease on a node, the hosted service's scheduler) is Core's
([Core r16 §§4.6, 11.2](../engine/core-r16.md)).

### 5.5 The commit protocol

A publication applies one plan's changes ([Operations §§4, 7](pkf-0.16-operations.md)) to the current head:

1. **Read the head**: `seq` N, tree T, term, state. Refuse with `head-fenced` if the writer's term is older or the
   state is not `active`.
2. **Compute** the new vault manifest from T's manifest and the plan's new bytes (§5.9), and its tree hash T′.
3. **Put objects.** For each file entry of T′ whose object T does not reference, put the object **unconditionally**
   (a put of identical bytes is harmless and refreshes the object's age for §5.7). An object T references needs no
   put.
4. **Verify** every object put in step 3: its size and its SHA-256, by reading it back or from a full-object
   SHA-256 checksum the store computes and guarantees.
5. **Put the manifest** at `manifests/sha256/<T′>` with a create-only put. If it exists, verify its bytes hash to T′.
6. **Swap the head** by §5.4: create `head/<N+1>` (bucket authority), or run the conditional update and mirror
   (database authority).
7. **Catch the index up** to N+1 (bucket authority), or it was updated in step 6's transaction.

Steps 3–6 MUST finish within half of `grace_hours` from step 1; otherwise the writer restarts from step 1 and
re-verifies its objects. On a lost swap (`head-stale`, info) the writer reads the new head N′: an edit that
[Operations §4](pkf-0.16-operations.md) declares rebaseable is recomputed against N′'s bytes and retried from
step 2, reusing its objects; any other edit ends with the outcome Operations §5 gives (`contested`). Retries are
bounded (default 5).

A crash before step 6 publishes nothing: readers keep seeing N, and the objects and manifest left behind are
collected by §5.7. A crash after step 6 has published: recovery finds the head record (and its `receipt`), and a
retry of the same request returns the recorded outcome ([Operations §6](pkf-0.16-operations.md)). Every reader
therefore sees either the old head or the complete new one.

### 5.6 Reading the objects form

A reader reads the current head (§5.4), fetches `manifests/sha256/<tree>`, verifies its SHA-256 and validity (§3.2),
and fetches objects as it needs them, verifying each. A reader never treats a manifest as current unless a head
record or a pin names it. With database authority, a reader with bucket access only reads the bucket's mirrored
head records, which are never ahead of the database and contain every acknowledged publication.

### 5.7 Retention, pins and garbage collection

**Pins.** A pin is `pins/<pin-id>.json`, created with a create-only put and removed by deleting it:

```json
{ "pkf_pin": 1, "id": "transfer-2026-12-10-a", "trees": ["7eb4…"], "reason": "transfer", "until": null, "by": "human:anna" }
```

`reason` is one of `transfer`, `backup`, `history`, `person`, `retention`. A pin with an `until` in the past is
ignored. Transfers (§7) and backups (§9.3) pin their source manifests.

**Retained heads.** The current head; the newest `keep_last` head records; every head record whose `at` is within
`keep_days`; and every head record superseded less than `grace_hours` ago. Head records outside retention MAY be
deleted, oldest first; the newest head record is never deleted.

**Live set.** Every manifest named by a retained head record (`tree`, `host`, `roots`, `device`) or by a pin, and
every object those manifests name.

**Collection.** A collector MAY delete an object or a manifest only when it is outside the live set **and** the
store reports it older than `grace_hours`. It reads the current head before and after computing the live set, and
recomputes if the head moved. A collector does not need writer authority. Together with §5.5's deadline and
unconditional puts, this keeps every object a publication relies on: an object referenced by the head the writer
read stays live for at least `grace_hours` after that head is superseded, and an object the writer put is younger
than `grace_hours` when its head is published.

### 5.8 The database: `pkf-store/1`

The database is a relational index of one store, defined by the executable SQL of **Appendix S**, which runs
unchanged on SQLite and on PostgreSQL. One schema instance holds one vault: one SQLite file, or one PostgreSQL
schema. A service that keeps many vaults in one database MUST present each vault as exactly this schema (for
example one PostgreSQL schema per vault) for take-out and for the independence test.

**What it holds.**

| Tables | Kind | Rebuilt from the bucket? |
|---|---|---|
| `store_meta` | Configuration: schema version, store id, vault id, head authority, codec and resolver versions | yes, from the descriptor and the index settings |
| `store_head` | The head. **Authoritative** with database authority; a cache with bucket authority | yes after mirror recovery (§5.4) |
| `store_heads`, `head_roots` | Head records | yes, from `head/` |
| `store_pins` | Index of `pins/` | yes |
| `store_receipts` | Coordination: operation receipts and idempotency keys for requests the service accepted | **no**. An applied receipt's id survives in its head record; held, refused and proposed receipts do not. Back it up with the database ([Core r16 §8](../engine/core-r16.md)) |
| `store_index` | Which head and which codec and resolver versions the index rows reflect | yes |
| `manifests`, `entries` | The manifests known to retained heads; the current head's inventory | yes |
| `notes`, `note_props`, `note_items`, `diagnostics` | Each note decoded by the Files codec | yes |
| `links`, `link_candidates` | Each link occurrence with both link functions | yes |

**The rebuild rule (normative).** Dropping the database, creating Appendix S afresh and rebuilding from the bucket's
current head and head records, with the same codec and resolver versions, MUST give **identical rows** in every
rebuildable table: compared as sorted multisets of rows, column by column, with `NULL` distinct from every value,
excluding only `store_index.indexed_at`. This is conformance vector `storage/rebuild-identity` (§10.1). A difference
is `index-diverged`: the index is untrusted until rebuilt.

**Untrusted until reconciled.** An independent program may publish a head without touching the database (§6.2).
When `store_index.seq` is lower than the current head's `seq`, the index is stale (`index-stale`, info): the reader
updates the rows of every entry whose path or raw hash changed, and until then answers queries from the bytes or
says the index is behind. The database's decoded rows never feed back into the bytes: an `UPDATE` of `notes` or
`note_props` by any program changes nothing in the vault and is overwritten at the next reconcile.

**Rows.** The columns are listed in Appendix S. In summary:
- `entries`: one row per inventory entry of the current head: `path` (as stored), `kind`, `size`, `sha256` (the raw
  hash), `parent`, `name`, `path_key` (the collision key of the whole path, Files App. N), and `role`: `dir`,
  `note` (a `.md` file outside `ignore` globs and configuration), `config` (configuration under `plainkeep/` that
  Files §3 recognises), `ignored`, or `asset`.
- `notes`: one row per entry whose role is `note` or `config`. `id` is the note's id as Files §12 recognises it
  (`NULL` when absent, malformed, or the vault's identity namespace is not active): **the id is nullable** and an
  id-less note is first-class. `type` is the header's `type` value when it is text. `header_json` is the canonical
  JSON of the readable header map (Files App. C step 1), `NULL` when there is no readable map; `body` is the body's
  decoded text, exactly as in the file; `header_start`, `header_end` and `body_start` are byte offsets into the raw
  bytes, so an edit can patch the original source range (§5.9). `content_hash` and `revision` are Files §7's;
  `raw_hash` equals the entry's `sha256`. A file that is not valid UTF-8, or whose text contains U+0000 (which
  PostgreSQL text cannot hold), has `text_state` `invalid-utf8` or `contains-nul`, `header_state` `undecodable`, and
  `NULL` header and body: its bytes are in the bucket like any other.
- `note_props` and `note_items`: one row per header key, and one per list item, with exact values: `v_text`,
  `v_bool`, `v_exact` (the exact decimal text of Files App. C1), `v_num` (the nearest binary64, ties to even; may
  round) and `v_num_key` (an order-preserving text key for exact numbers, Appendix S.3). An unsupported value has
  kind `unsupported` and its source spelling in `v_text`.
- `links` and `link_candidates`: Files App. R's link occurrence result, one row per occurrence in document order.
- Views: `ids_contested` (ids that two or more notes carry), `path_collisions` (collision keys shared by two or
  more entries), `objects_referenced`.

[Query §6](pkf-0.16-query.md) compiles level-1 filters to these tables and columns.

**Placement and verification.**
- A SQLite `pkf-store/1` database lives outside every folder a sync service replicates and never on FAT32 or exFAT;
  it uses WAL. On iCloud, `-wal` and `-shm` were uploaded as separate files, the `-wal` as snapshots taken in the
  middle of an append, and a hot rollback journal reached the server while its transaction was open
  ([Core r16 §3](../engine/core-r16.md)).
- A PostgreSQL database for `pkf-store/1` MUST use the `C` collation, so that text compares by code point as in
  SQLite. The probe `SELECT CASE WHEN 'B' < 'a' THEN 1 ELSE 0 END` returns 1 under `C`; any other result is
  `collation-not-c` and the database is not used.
- Before writing index rows, an implementation compares the live schema with one built from Appendix S (tables,
  columns, types, constraints, indexes and views). Any difference is `schema-mismatch`: the index is untrusted, and
  repair builds a fresh schema, rebuilds it from the bucket, and keeps the damaged one for inspection.
- An implementation MAY add its own tables and views named with the prefix `x_`. It MUST NOT add columns to, or
  remove columns from, Appendix S's tables.

### 5.9 Notes written in the objects form

The database never invents a representation of a note. Every change is new bytes:
- **A new note** is written with the **canonical serialisation** of [Files §13.2](pkf-0.16-files.md) (key order
  from the template, then the type's property order, then insertion order; block lists for non-empty lists, `[]`
  for empty ones; Appendix H's quoting; LF; exactly one final newline; exact fences).
- **A structured edit** (a key patch, a list add or remove, a section append) reads the object's exact bytes,
  applies the Files narrow write ([Files App. H5](pkf-0.16-files.md)) at the original source range, and stores the
  new exact bytes as a new object. Untouched lines, comments, line endings, the byte-order mark and the list style
  of the key are kept. A rebaseable edit's precondition and recomputation follow
  [Operations §4](pkf-0.16-operations.md).
- **A body replacement** carries the whole-file raw-hash precondition ([Operations §4](pkf-0.16-operations.md)).
- The rows of `notes`, `note_props`, `note_items` and `links` are then derived from the new bytes, never the
  reverse.

A folder editor that later receives the vault sees exactly the patched bytes.

### 5.10 A directory as a bucket

A store root MAY be a local directory: the layout of §5.1 as files. This is how backups (§9.3), tests and the kit's
reference script use the objects form. A create-only put is an exclusive create or a `link()` of a fully written
and fsynced temporary file onto the final name; an object or manifest is published by writing a temporary file,
fsyncing it and renaming it with no replace, then fsyncing the directory.

### 5.11 What the store may change

The store's physical form is free where a read returns the exact bytes: object compression and encryption at rest
by the storage service, bucket versioning, replication across regions, and the database's physical layout, row
order and indexes. **Client-side encryption of objects is outside `pkf-store/1`**: it would stop an independent
program reading the store, so it needs its own profile and its own independence test.

## 6. The independence test

The movement at [interoperable.md](https://interoperable.md) counts a format only when it is the tool's working
data, in a location the user chooses, readable and writable by other programs, with a published schema for any
database ([Suite §2](pkf-0.16.md)). PKF makes that a test. An implementation claiming `store-folder` or
`store-objects` MUST pass the matching part, and its claim document names the run ([Suite §3.2](pkf-0.16.md)).

### 6.1 The folder form

1. Stop every plainkeep process for the vault: no engine, no bridge, no node, no lease held.
2. With programs that contain no plainkeep code (a text editor, a shell, Obsidian without the plugin), and in the
   person's chosen location: edit a note's body, add a property to another note's header, add an asset, delete a
   note, create an empty folder, and rename a note.
3. Restart plainkeep. It MUST observe each change as an outside edit ([Core r16 §4.5](../engine/core-r16.md)), with
   no write of its own to any changed file, no id minted, and no rename; after catch-up its index MUST equal a
   rebuild ([Core r16 §4.7](../engine/core-r16.md)).

### 6.2 The objects form

1. Stop plainkeep and, for A5, the hosted service's writers for the store.
2. Using only the published layout (§5.1–5.3), `pkf-tree/2` (§3), an object-store client (or file tools for a
   directory store) and a SHA-256 tool, with no plainkeep code and no plainkeep service:
   - **read**: find the current head, fetch and verify its manifest, fetch and verify every object, and materialise
     the vault into a fresh folder whose tree hash equals the head's `tree`;
   - **write**: change one note's bytes, add one file and delete one file: put the new objects, write and put the
     new manifest, and publish head `seq + 1` with a term no lower than the current one, by a create-only put
     (bucket authority) or by Appendix S's `UPDATE store_head` and `INSERT INTO store_heads` (database authority).
     The program need not touch any index table.
3. Restart plainkeep. It MUST pick up the new head, reconcile its index (`index-stale` until then), serve the edit,
   and its index rows MUST then equal a rebuild (§5.8).

A sketch of step 2's write for a directory store (a bucket differs only in the put commands, for example
`aws s3api put-object --if-none-match '*'`):

```bash
S=/Volumes/Archive/handbook-store
seq=$(ls "$S/head" | tail -n 1)                       # greatest head record
tree=$(jq -r .tree "$S/head/$seq")
cp "$S/manifests/sha256/$tree" old.txt
h=$(shasum -a 256 Roof.md | cut -c1-64)
cp Roof.md "$S/objects/sha256/$h"                     # the edited note's new bytes
# rewrite the entry's line in old.txt with the new size and hash, keeping byte order -> new.txt
t=$(shasum -a 256 new.txt | cut -c1-64)
cp new.txt "$S/manifests/sha256/$t"
next=$(printf '%020d' $((10#$seq + 1)))
jq -n --argjson s "$((10#$seq + 1))" --arg t "$t" --arg p "$tree" \
  '{pkf_head:1, seq:$s, tree:$t, host:null, roots:{}, previous:$p, term:3, state:"active",
    writer:"shell", actor:null, at:(now|todate), receipt:null, from:null, moved_to:null}' > rec.json
ln rec.json "$S/head/$next"                           # create-only: fails if another writer took $next
```

### 6.3 What A5 must offer

The hosted service (A5) meets the movement's rule in two ways, and MUST offer both to every organisation:
- **A store the customer owns, as an option.** The organisation supplies a bucket, and optionally a database, that
  it controls. The service writes `pkf-store/1` there. The organisation can run §6.2 at any time, can revoke the
  service's access at any time, and keeps a complete vault when it does. The service MUST NOT require an encryption
  key the organisation cannot use for this option.
- **Complete take-out at any time** (§7.1), self-service, with no support request: as an archive (§7.5), as a Git
  repository (§4.3, with history if asked, §9.4), or as a copy of the store into the organisation's own bucket. A
  take-out is verified against the tree hash and does not depend on the service continuing to run once it is in
  hand: an archive verifies with standard tools.

## 7. Transfer

### 7.1 Kinds of transfer

| Transfer | From → to | Authority |
|---|---|---|
| **Import** | folder or Git (A0–A4) → objects (A5) | moves, or copies if the person keeps working in the folder |
| **Export** | objects → folder, Git or archive | copies |
| **Take-out** | A5 → anything the organisation chooses (§6.3) | copies by default; moves when the organisation leaves A5 |
| **Migrate** | between two stores (the service's bucket → the customer's), two folders, two machines | moves |
| **Backup** and **restore** | any → a backup store (§9.3); a backup store → a fresh folder or store | copies |

A **copy** leaves the source authoritative; the destination is a verified snapshot. A **move** switches write
authority to the destination (§7.3). A live folder and a live store that both accept disconnected changes need the
replication capability ([Capabilities §2](pkf-0.16-capabilities.md)); a transfer never creates that situation.

### 7.2 The protocol

Every transfer follows these steps. A transfer that cannot complete a step stops, reports the diagnostic, and leaves
the source as it was.

1. **Preflight.** Read the source's inventory (§4.1 or §5.6) and probe the destination (§4.4). Report every
   refusal of §8.3 at once, before any byte moves, with each path. Show the preview: entry counts and bytes, the
   selected and excluded host state, declared roots and unavailable references, the destination's probes, and
   whether modes will be `recorded`, `evidenced` or `unverifiable`. The person confirms the preview; it applies to
   what was previewed.
2. **Pin the source.**
   - A folder: the engine catches up (its queue of observed changes drained) and **no plan is partial**
     (`source-busy` otherwise; [Core r16 §4.4](../engine/core-r16.md)). It records the raw hash of every entry and
     the manifest, then captures every file and verifies each capture **against the pinned hash**, not against size
     and timestamps. A bounded number of retries re-read only what drifted; then the transfer fails loudly with
     `capture-drift` (§9.3 has the evidence).
   - A store: read the current head and create a pin (§5.7) on its manifests.
3. **Verify every object.** Each file's bytes are read and hashed (a store's objects are fetched and verified).
   `object-missing` and `object-corrupt` refuse.
4. **Stage into a fresh destination.** A folder: §4.2's staging directory. A store: a new store root with no head
   record, or an existing empty store root (`destination-not-fresh` otherwise). An archive: §7.5. Nothing staged
   is live.
5. **Verify the full inventory.** Read the staged destination back independently (a fresh walk and a hash of every
   file, or a fresh fetch of the manifest and every object) and compute its manifest. It MUST equal the pinned
   manifest byte for byte (`tree-mismatch` otherwise), and likewise the host and root manifests. Where the
   destination cannot record modes, the tree hash is `evidenced` from the pinned manifest only if the person
   accepted that in the preview; otherwise the transfer stops with `modes-unverifiable`.
6. **Switch authority** (a move only), with fencing (§7.3).
7. **Keep the source until accepted.** The source is not deleted, overwritten or garbage-collected by the transfer.
   Its pin stays until the person accepts the destination. Deleting the source afterwards is a separate, explicit
   action.
8. **Record the receipt** (§7.8).

### 7.3 Switching authority

A move switches write authority only after step 5 passed, and fences the source at the point of effect
([Operations §7](pkf-0.16-operations.md)):

1. **Freeze the source.** A store: publish a head with `state: frozen` and a term one higher than the current,
   whose compare-and-swap expects the pinned `seq`. If the head moved since the pin, the swap fails and the
   transfer re-pins and stages the changed entries again (the destination is not live yet). A folder: the engine's
   write owner stops accepting plainkeep writes for the context. Editors that plainkeep does not control (Obsidian)
   cannot be fenced: the source is walked again, and if its manifest differs from the pinned one the transfer
   re-pins and re-stages (`source-changed`, warning), up to a bounded number of rounds, then fails loudly.
2. **Activate the destination.** A folder: the no-replace rename of §4.2. A store: publish head 1 with `from` naming
   the pinned source, `state: active` and a term higher than the source's last.
3. **Mark the source moved.** A store: publish a head with `state: moved` and `moved_to`. A folder: the engine
   records the context as moved in device state and refuses plainkeep writes there.

If step 2 fails, the source is unfrozen by publishing an `active` head with a higher term, or step 2 is retried; a
staged destination is never activated twice. An edit that a person makes in a moved folder afterwards is reported
`edited-after-move` (warning) the next time the engine sees it, so nothing is lost silently; carrying it over is a
new transfer of the changed entries.

### 7.4 External roots in a transfer

A whole-vault transfer captures each declared root's referenced files (§2.5) into a root manifest and its objects,
pinned and verified like the vault's. On restore the person maps each root name to a destination, and the root's
files are staged and verified there by steps 4–5. A vault-only transfer (`transfer-incomplete`) lists every
reference it could not carry.

### 7.5 Archives

An archive delivers a folder and its manifest as one file, for a take-out, a hand-over or an air-gapped move. It is
a transport for the folder form, not a third encoding:

```
pkf-archive.json             {"pkf_archive": 1, "storage": "0.16", "tree": "…", "host": "…"|null,
                              "roots": {"files": "…"}, "modes": "recorded"|"evidenced"|"unverifiable",
                              "source": {…}, "created": "…"}
pkf-tree.txt                 the vault manifest; its SHA-256 is "tree"
vault/…                      the inventory
host.pkf-tree.txt, host/…    selected host state, when present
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
archive with standard tools: hash `pkf-tree.txt`, then check each line's hash against the file.

### 7.6 History beside a transfer

A transfer carries the vault, not its history. Git history travels as a repository: the person MAY ask for a Git
bundle (`git bundle create … --all`) or a push to a remote, delivered beside the folder or archive, never as host
state. A store's head chain (§9.2) travels only in a store-to-store migration that copies the head records it
retains; the destination's first head names the source in `from`.

### 7.7 Exports that are not transfers

These produce a different vault or a projection of one. They are previewed, never verified against the source's
tree hash, and never switch authority:
- **Portable**: the notes as a plain Markdown tree, wikilinks optionally turned into relative Markdown links with
  percent-encoded paths (`Kitchen%20plan.md`), and Markdown links that Obsidian wrote by name made into real
  relative paths. It opens in any editor and renders on GitHub, MkDocs or Quartz. Clean or permanent URLs, when a
  site wants them, are the publisher's: assigned at export, checked for collisions there, never written back as file
  names. A bundle exports as its folder, unchanged, so a tool that expects `SKILL.md` folders can read it. A vault
  that already declares `links: markdown` ([Files §9.4](pkf-0.16-files.md)) needs no conversion.
- **JSONL**: one note per line, `{"path": "...", "id": "..." | null, "header": {...}, "body": "..."}`, lines sorted
  by the bytes of `path`. The header is the canonical JSON of Files App. C step 1; a note without a readable header
  has `"header": null` and its body is the whole text.
- **OKF** (v0.3): `type` maps to `type`; citations map to `sources`, with the target id; wikilinks become
  bundle-absolute Markdown links; `checked` and `volatility` map to `stale_after`. With the `evidence` convention
  enabled ([Conventions §4](pkf-0.16-conventions.md)), review attestations map to verification events with their
  projection digest, so a copied review is never presented as current for a changed record.
- **Publish**: a chosen subset, rendered **from one pinned snapshot**. Publishing computes the dependency closure
  (embeds, assets, canvas nodes and backgrounds, transclusions, query results, header values, cached summaries)
  and re-checks the records it includes as well as those it excludes. By default it is all or nothing: anything in
  the closure that the engine's policy withholds ([Core r16 §5](../engine/core-r16.md)) refuses the whole publish,
  with the path that reached it. Content that can emit references at render time (Dataview queries, Templater
  templates, iframes) refuses the publish unless it is resolved first.

Portable, backup (§9.3) and publish each have a restore or render test in the kit (§10.2).

### 7.8 The transfer receipt

A transfer receipt is a JSON object kept by the engine or service that ran it, written into an archive as
`pkf-archive.json`'s `source` and as the destination store's first head `from`. It records: the kind (copy or
move), source and destination (locations, no credentials), the pinned `seq` or folder pin, the vault, host and root
tree hashes and their mode states with the evidence, the destination probes, every diagnostic, every assertion or
acceptance the person made (modes, LFS pointers carried, vault-only), the switch steps reached, and timestamps. It
never enters the vault's inventory: writing it there would change the tree hash.

## 8. What survives, what may differ, what is refused

### 8.1 Must survive

| What | Why it survives |
|---|---|
| Every file's exact bytes: notes, assets, templates, configuration, canvases, PDFs, unknown files | Objects are raw bytes, and no codec runs on the path |
| Each path's spelling as stored: NFD stays NFD, case stays as written | Paths are stored strings (§2.2) |
| Empty directories | `d` entries; `.gitkeep` in Git (§4.3) |
| The execute bit | `x` entries; `evidenced` on a mode-less volume (§3.3) |
| A byte-order mark, CRLF and lone CR, header fences, YAML comments, key order, quoting, flow or block list style, trailing bytes | They are bytes |
| Ids, content hashes, revisions and seals | They follow from bytes and paths |
| An id-less note stays id-less; two notes contesting one id both arrive, still contested | No step mints, repairs or drops an id |
| Everything under `plainkeep/`: the manifest, types, proposals, logs, mirrors, the library lock | Ordinary entries |
| Paths matched by `ignore` globs | In the inventory (§2.3) |
| Bundles and their tree hashes | Their entries survive; the bundle hash is recomputed from them |
| Declared roots' referenced files, in a complete transfer | Root manifests (§2.5) |
| Selected host state | Its own manifest (§2.4) |

### 8.2 May differ

| What | Why |
|---|---|
| Timestamps (modification, change, birth, access) | Not in an entry |
| Inodes, file ids, hard-link sharing (`hardlink-split`, info) | Not in an entry |
| Extended attributes, resource forks, ACLs, owner and group, mode bits other than the owner execute bit | Not in an entry |
| The object key prefix, compression, encryption at rest, bucket versioning; the database's physical layout, row order and indexes | Physical form (§5.11) |
| `.plainkeep/` device state, journals, caches, member identity, credentials | Never carried; a restore starts a new member identity |
| Host state not selected (`.obsidian/`, `.trash/` …) | Opt-in (§2.4) |
| Index rows, when the codec or resolver version differs | Rebuilt from bytes; identical for the same versions (§5.8) |
| Which tied candidate Obsidian opens for a host-dependent link | Obsidian's order is not stable ([Files §9.2](pkf-0.16-files.md)) |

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
| A manifest naming an object the store does not hold | `object-missing` | Restore the object from a backup or another store |
| An object whose bytes do not hash to its key | `object-corrupt` | As above |
| A Git LFS pointer whose content is not present | `lfs-pointer` | `git lfs pull`, or carry the pointers explicitly |
| A reference a complete transfer cannot satisfy | `external-unavailable` | Declare the root, fetch the file, or accept a vault-only transfer |
| An execute bit the destination cannot record, without accepted evidence | `modes-unverifiable` | Accept evidenced modes, or choose another destination |
| A destination that is not fresh | `destination-not-fresh` | Choose a new location |

## 9. History, snapshots and backups

### 9.1 Snapshots and retention

A manifest is one point in time. Every manifest a retained head record or a pin names is a **snapshot**, free in a
store because unchanged objects are shared. A snapshot can be materialised into a fresh folder by §7 and opened
read-only. Which snapshots are kept is **policy**: the descriptor's `retention` (§5.2) for a store, the engine's or
the service's settings otherwise. A snapshot in the same bucket as the vault is not a backup: it is lost with the
bucket.

### 9.2 The head chain as history

In the objects form, each publication is one head record naming its plan's receipt, writer, actor and time, and the
manifest before (`previous`) and after (`tree`). The retained head chain is therefore a history with exact
attribution: the change from `previous` to `tree` is exactly what the receipt applied. A head published by an
independent program (§6.2) has no receipt: its change is an **observed** change (`attribution-observed`, info). On
request, the chain exports to Git: one commit per head record, its tree written by §4.3, its author from `actor`,
and trailers `Plainkeep-Seq` and `Plainkeep-Receipt`.

### 9.3 Backups

A backup is a **pinned, verified copy** of the logical vault into a backup store (a local directory, §5.10, or a
bucket). It is a transfer that never switches authority, and it changes nothing shared:

1. **Pin** after the engine has caught up (its queue of observed changes drained) and with no plan partial,
   recording the index's raw hash of every entry and, with replication, the log frontier
   ([Capabilities §2](pkf-0.16-capabilities.md)). Log pruning and custody release wait while the pin exists.
2. **Capture** every file into the backup store's `objects/sha256/`, and verify each capture **against the pinned
   hash**, not against the file's size and timestamps: an in-place edit that kept the size and restored the
   modification time passed 0.7's checks, and so did an append. Captures are content-addressed, so a retry reuses
   every capture whose hash the new pin still names and re-reads only what drifted, and a second backup into the
   same store uploads only new contents. Clones (`clonefile` on APFS) make capture of large files instant; they are
   not a snapshot of the whole set: `clonefile` was no faster than a copy for notes (1.03 s against 1.00 s for
   10,000) and 27 times faster for large files.
3. A bounded number of retries, then **a loud failure** (`capture-drift`). Never a silently inconsistent backup: in
   the test, 240 backups under adversarial writers gave 209 consistent restores, 31 loud failures and no silent
   inconsistency, against 27 silent ones in 120 under 0.7's signature check (`proto/review4/transitions/`,
   `backup18.py`). A vault with a constant external writer needs that writer paused, or a volume snapshot, to back
   up.
4. **Publish like a segment**: every captured object and the manifests fsynced, then the head record created with
   no replace, then the parent directories fsynced. Without those flushes a returned backup was missing after a
   simulated power cut in 27 of 272 states, once present under its final name without verifying; with them, in
   none of 861 (W33, `proto/real/linux/`). On a bucket, the successful create-only head put is the publication.
5. **Separate what is restored how.** The head record names the vault manifest (user data), the host manifest if
   host state was selected, the root manifests, and optionally `device`: the engine's recoverable local state,
   defined and verified by [Core r16 §8](../engine/core-r16.md). **Credentials are never in a backup.**

**An incomplete capture is a failed backup.** A file that is unavailable at capture (`entry-unavailable`) fails
the backup loudly. The person may accept an incomplete backup instead; it is labelled `transfer-incomplete`, lists
what it lacks, and is never reported as a verified complete backup.

**Restore** verifies the head record, every manifest and every object first, materialises into a fresh
destination by §7, **starts a new member identity**, and restores no credentials. A restored node serves its copy
read-only until sponsored ([Core r16 §11.2](../engine/core-r16.md)).

### 9.4 Git history

**Git as history is separate from Git as carrier.** When another carrier (iCloud, Obsidian Sync, Syncthing) moves
the files, a Git repository MAY record the vault's history on one member, the node
([Core r16 §11.2](../engine/core-r16.md)). That repository:
- keeps its Git directory **outside the carried folder** (a separate `--git-dir`, or a working copy that only the
  node has). A `.git` folder inside a folder that iCloud or a sync service carries is not supported: the carrier
  would move a lock and an object store that only Git may write;
- **only records**: it never checks out, resets, pulls into or merges into the carried folder. Restoring content
  from history is a plan that writes the chosen bytes through the write route
  ([Operations §5](pkf-0.16-operations.md)). Feature state and device state are restored by §9.3, never from
  history;
- **commits from a pinned capture**: steps 1–3 of §9.3, then a Git tree built from the verified captures only (with
  a temporary index outside the carried folder, by §4.3's mapping), never by staging the live folder, so a carrier
  write between two files cannot produce a commit that mixes two states;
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
  result's bytes are available to commit (they are, in the objects form); otherwise it is observed. Every other
  change is observed (`attribution-observed`, info). Observed changes are committed first, in a commit with no run
  trailer; then each run's attributed changes are committed with `PKF-Run: <run id>` and
  `PKF-Actor: <actor>` trailers ([Files §14](pkf-0.16-files.md)). Only the last commit of such a sequence
  represents the pin;
- commits at most every few minutes and at the end of each agent run, and never while a plan is partial;
- respects `ignore` globs and never commits `.plainkeep/`.

**Pushing history is egress.** Before a push, the node checks everything the remote would receive, every reachable
commit and blob it does not already have, earlier versions and feature-log payloads included, against the egress
policy ([Core r16 §5](../engine/core-r16.md)). If anything is withheld, the push is refused with the path and the
commit that reached it. An approval binds to **the exact ref update**: the remote, the ref, the old commit id and
the new commit id. A different update needs a new check. Approving a remote's address does not approve its
contents.

When Git is the carrier (every copy is a clone), history and carrier are the same repository, and the Git host
profile's rules apply ([Hosts §3](pkf-0.16-hosts.md)).

### 9.5 Proposals

A pending proposal is a file under `plainkeep/proposals/` ([Operations §6](pkf-0.16-operations.md)), so every
transfer, backup and snapshot carries it, and it stays pending at the destination. A proposal carried as a Git
branch and pull request ([Hosts §3](pkf-0.16-hosts.md)) is a Git object: it travels only with history (§7.6).

### 9.6 Device-local unfinished work

The engine's journals, custody folders, receipts not yet published, connector cursors and member keys are device
state. They are backed up and restored by the engine, separately verified ([Core r16 §8](../engine/core-r16.md)),
and the applying member keeps its own verified backup. A transfer or a backup pins only a quiescent source
(`source-busy` while a plan is partial), so no unfinished plan is half inside a snapshot.

## 10. Round-trip fixtures, claims and diagnostics

### 10.1 Round-trip fixtures

Each fixture runs **folder → objects → fresh folder** and **objects → folder → fresh store**, compares every
manifest byte for byte and then the decoded rows, makes one real edit in each working form with plainkeep stopped
(§6), and checks the stated result. All are `staged`: none ran in this round.

| Fixture | Content | Expected |
|---|---|---|
| `id-less-note` | A note with no header, one with a header and no `id` | Bytes equal both ways; `notes.id` is NULL; no id written anywhere |
| `contested-ids` | Two notes carrying the same `id` | Both carried; `ids_contested` shows the id with `copies` 2; nothing repaired |
| `comments-crlf` | A header with YAML comments, CRLF line endings and `tags: [a, b]` | Bytes equal; then a `status` patch in the objects form changes only that key's line; comments, CRLF and the flow list stay (Files App. H5) |
| `bom` | A UTF-8 byte-order mark before the opening fence | Bytes equal; `header_start` is 3 |
| `sealed-pdf` | A `media` record with `file_sha256` and its PDF | Bytes equal; the seal and `file_sha256` verify after each direction |
| `empty-bundle-dir` | A bundle (`SKILL.md`, `scripts/run.sh` as `x`, an empty `assets/`) | The empty directory and the `x` survive folder, Git (`.gitkeep`) and objects; the bundle tree hash is equal |
| `unknown-control-file` | `plainkeep/unknown.json` that no feature defines | Carried byte for byte; role `config` or `asset` as Files §3 says; never interpreted |
| `object-missing` | A manifest whose object was deleted from the bucket | Export refuses `object-missing` with path and hash; nothing staged becomes live |
| `interrupted-before-head` | A crash after objects and manifest, before the head swap | Readers see the old head; a retry publishes once; GC removes the orphans after `grace_hours` |
| `interrupted-after-head` | A crash after the head swap, before the index update or mirror | Restart mirrors and catches up; the index equals a rebuild; a retry returns the recorded outcome |
| `case-collision` | `Notes.md` and `notes.md` in one folder of a store | Export to APFS refuses `destination-collision` before staging; to ext4 it succeeds |
| `lfs-pointer` | A Git working tree with an LFS pointer and no content | Import refuses `lfs-pointer`; succeeds after `git lfs pull`; with explicit carry, the pointer bytes arrive and the receipt says so |
| `nfd-name` | A file named in NFD | Survives as NFD on ext4 and in objects; an HFS+ destination refuses `path-unrepresentable` (`normalization`) |
| `exec-modeless` | An `x` script exported to exFAT | `modes-unverifiable` in preflight; with acceptance, `evidenced`; a fresh reader with no evidence reports `unverifiable`, never `f` |
| `symlink` | A symbolic link inside the vault | `entry-symlink`; nothing staged |
| `placeholder` | An evicted iCloud file | `entry-unavailable`; succeeds after a consented download |
| `external-root` | A note citing `root:files/a.pdf`, and one with an absolute path | The root file is captured and remapped; the absolute path is `external-unavailable` |
| `host-state` | `.obsidian/` and `.github/` | Excluded by default (`host-state-excluded`); when selected, the host manifest round-trips; the vault tree hash is the same either way |
| `source-changed` | A folder edited during a move | `source-changed`; re-pinned and re-staged; the destination equals the final source |
| `rebuild-identity` | Any of the above in a store with a database | Drop, recreate and rebuild: identical rows (§5.8) |
| `independent-publish` | §6.2's write, then plainkeep restarted | `index-stale`, then the edit is served and the index equals a rebuild |

### 10.2 Vectors and evidence

The kit's `vectors/storage/` holds: `tree-example` (§3.6), `pkf-tree/2` validity cases (unsorted, duplicate, missing
parent, entry below a file, bad length, uppercase hex, missing final LF), mode-evidence cases, the number-key cases
of Appendix S.3, the fixtures of §10.1, and the restore tests of the portable, backup and publish exports. They
replace the `pkf-tree/1` vectors that 0.15 listed as to be written. Evidence carried from earlier rounds, migrating
into the kit in M0 ([Core r16 §14](../engine/core-r16.md)):

| Rule | Evidence |
|---|---|
| Backups verified against the pinned hash; loud failure | `proto/review4/transitions/` (`backup18.py`, `RESULTS.txt`): 240 backups, 209 consistent, 31 loud, 0 silent |
| Publishing like a segment | `proto/real/linux/RESULTS.txt` (W33): 27 of 272 without flushes, 0 of 861 with |
| Case and normalisation collisions on APFS | `proto/review6/names/`: 16 of 16 probe pairs merged |
| Placeholders, dataless reads | `proto/real/icloud/` (W25) |
| No database in a replicated folder | `proto/real/icloud/` |
| Appendix S runs on both engines | Executed on SQLite 3.42.0 and PostgreSQL 17 (C collation) on 10 Dec 2026, with the compare-and-swap `UPDATE` and the collation probe; the probe returned 0 under `en_US.utf8`. Everything else in this part is `staged` |

### 10.3 Claims

| Claim | Requires | Limits a claim may name |
|---|---|---|
| `store-folder` | Reads a folder and a Git working tree into an inventory (§§2, 4.1, 4.3); computes `pkf-tree/2` exactly, with mode evidence and the three states (§3); writes a fresh folder (§4.2); probes destinations (§4.4); refuses by §8.3; passes §6.1 | No Git; no Windows hosts |
| `store-objects` | Reads and writes the layout, descriptor, head records and pins exactly (§§5.1–5.3, 5.7); the commit protocol and fencing (§§5.4–5.5); garbage collection by §5.7; Appendix S exactly, with the rebuild rule and schema verification (§5.8); new notes and structured edits by §5.9; passes §6.2 | Bucket authority only, or database authority only; SQLite only, or PostgreSQL only; no database (bucket-only) |
| `transfer` | The protocol of §7.2 with switching (§7.3), external roots (§7.4), archives (§7.5), receipts (§7.8), every refusal with its code (§8.3), backups and restores (§9.3), and the fixtures of §10.1 for each pair of encodings it claims | The encoding pairs and archive containers supported; copy only (no move) |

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
| `manifest-invalid` | error | refuse | Bytes that are not a valid `pkf-tree/2` manifest (§3.2) |
| `object-missing` | error | refuse | A manifest names an object the store does not hold |
| `object-corrupt` | error | refuse | Stored bytes do not hash to their key, or their size differs |
| `tree-mismatch` | error | refuse | The staged destination's manifest differs from the pinned source's |
| `capture-drift` | error | refuse | Captures kept drifting from the pin after the bounded retries |
| `source-busy` | warning | hold | The source has a partial plan or has not caught up; the pin waits |
| `source-changed` | warning | hold | The source changed after the pin; the transfer re-pins and re-stages |
| `edited-after-move` | warning | report | A moved folder source was edited after the switch |
| `destination-not-fresh` | error | refuse | The destination directory exists, or the store root already has a head |
| `head-stale` | info | report | A publication lost its compare-and-swap; it is rebased or ends as Operations says |
| `head-fenced` | error | refuse | The writer's term is older than the store's, or the store is `frozen` or `moved` |
| `store-unsupported` | error | refuse | No descriptor, or an unknown `pkf_store`, `storage` or `hash` value: the store is not written |
| `conditional-put-unsupported` | error | refuse | The bucket lacks a strongly consistent create-only put or listing; bucket authority is unavailable |
| `index-stale` | info | report | The database index is behind the current head and is being reconciled |
| `index-diverged` | error | hold | Index rows differ from a rebuild; the index is untrusted until rebuilt |
| `schema-mismatch` | error | hold | The live database schema differs from Appendix S |
| `collation-not-c` | error | refuse | A PostgreSQL database for `pkf-store/1` does not use the `C` collation |
| `host-state-excluded` | info | report | Dot entries were found and not selected as host state |
| `hardlink-split` | info | report | Hard-linked paths were written as independent files |
| `attribution-observed` | info | report | A change in history has no unique receipt chain and is recorded as observed |
| `history-carried-forward` | info | report | An unavailable file kept its previous blob in a history commit |
| `history-never-held` | info | report | An unavailable file that history never held is absent from the commit |

## 11. Changes from 0.15

**Changed**
- `pkf-tree/1` became `pkf-tree/2` (R125, R103): a magic line naming the version; a size field on every file line;
  validity rules, including prefix closure and strict byte order; mode evidence from the pinned manifest, the Git
  index or an assertion, with the three states `recorded`, `evidenced` and `unverifiable`; entries outside
  `d`/`f`/`x` are refused with registered codes. It now hashes whole vaults, host state and declared roots as well
  as bundles.
- 0.15 §32's exports moved to §7.7 (R120). JSONL lines are sorted by path and carry a nullable `id`, because an
  id-less note is first-class (R106). The OKF mapping of review attestations applies only with `evidence` enabled
  (R133). "Table records included" was dropped from the portable export with the tables capability (R131). Bundle
  export as "a zip or SQLite Archive" became the archive transport of §7.5, which keeps both containers and adds tar.
- 0.15 §32.1 backups became a transfer into a backup store in the objects form (§9.3), keeping the pinned algorithm,
  its retries, loud failure, segment-style publication and measured evidence; the BagIt-style inventory became the
  `pkf-tree/2` manifests and head record; an incomplete capture is a failed backup unless labelled; the engine's
  recoverable state is Core's (R120, R126, R138).
- 0.15 §32.2 history kept every rule and gained the unique receipt chain for attribution and an egress approval bound
  to the exact ref update (R126; round ten, Page 32 §D).

**New**
- The logical vault: entries, paths as stored, the included and excluded sets, host state, declared external roots
  (R120, R123).
- The folder encoding with Git working trees and Git trees, `.gitkeep` for empty directories, LFS pointers, and
  destination probes (R120, R127).
- The objects encoding: the bucket layout, descriptor, head records, bucket or database authority, terms and
  fencing, the commit protocol, pins, retention and garbage collection (R120, R137).
- `pkf-store/1` (Appendix S): portable SQL for SQLite and PostgreSQL, a nullable id, exact values and an
  order-preserving number key, the rebuild rule (R120, R124).
- Notes written in the objects form use the canonical serialisation and narrow writes (R124).
- The independence test and what A5 must offer (R121).
- The transfer protocol with fencing, archives, the transfer receipt, and the must-survive, may-differ and
  must-refuse tables (R122, R123).
- History as a head chain; snapshots and retention as policy; proposals as files (R126, R118).
- Round-trip fixtures, the claims `store-folder`, `store-objects` and `transfer`, and the diagnostics of §10.4
  (R100, R122).

**Removed**
- 0.15 §29 (the `tables` capability) and Appendix B (`tables/2`): `records` with its required `pk_` id and
  canonical-JSON header, `pk_folders`, `pk_external`, `pk_inbox`, `pk_tokens`, `pk_status`, `pkf_meta`, the guard
  function `write_through_pk_inbox()` and its triggers, the row byte precondition `pkf-row-precondition/1`, the
  `pk_fields` and `pk_fields_exact` views and the generated `t_<type>` views (R120, R131). Their useful parts
  carried into Appendix S: exact decimal values kept apart from binary floats, the collision key column, the content
  hash and revision columns, and schema verification before writing. Dense records are reserved in
  [Capabilities §3](pkf-0.16-capabilities.md).
- 0.15 §30 transitions (R131).
- The 0.15 rule that, on a volume with no execute bits, an entry keeps the last verified tree's mode and a new entry
  is `f` (R125).

## Appendix S. `pkf-store/1` (normative)

### S.1 How to execute it

Execute the SQL below, statement by statement (each ends with `;` at the end of a line). It runs unchanged on
SQLite 3 and on PostgreSQL; it was executed on SQLite 3.42.0 and PostgreSQL 17. It uses only portable types
(`TEXT`, `INTEGER`, `BIGINT`, `DOUBLE PRECISION`), `CHECK` constraints, primary and foreign keys, a partial unique
index and plain views: no JSON functions, no generated columns, no triggers. On PostgreSQL, create the database with
the `C` collation (`CREATE DATABASE … LOCALE 'C' TEMPLATE template0`) and set the schema with `search_path`; on
SQLite, enable WAL and `PRAGMA foreign_keys = ON`. Hashes are lowercase hexadecimal text; times are RFC 3339 UTC
text; booleans are `0` and `1`.

```sql
-- PKF Storage 0.16, Appendix S: the pkf-store/1 schema.
-- Portable baseline SQL: runs unchanged on SQLite 3 and on PostgreSQL.
-- One schema instance holds one vault. Every statement ends with ';' at the end of a line.
-- PostgreSQL: create the database with the C collation (LOCALE 'C', TEMPLATE template0).

-- Part 1. Configuration and coordination state ------------------------------------------

CREATE TABLE store_meta (
  name  TEXT NOT NULL PRIMARY KEY,
  val   TEXT NOT NULL
);

CREATE TABLE store_head (
  one_row     INTEGER NOT NULL PRIMARY KEY CHECK (one_row = 1),
  seq         BIGINT  NOT NULL CHECK (seq >= 1),
  tree        TEXT    NOT NULL CHECK (length(tree) = 64),
  term        BIGINT  NOT NULL CHECK (term >= 1),
  state       TEXT    NOT NULL CHECK (state IN ('active', 'frozen', 'moved')),
  updated_at  TEXT    NOT NULL
);

CREATE TABLE store_heads (
  seq            BIGINT NOT NULL PRIMARY KEY CHECK (seq >= 1),
  tree           TEXT   NOT NULL CHECK (length(tree) = 64),
  host_tree      TEXT   CHECK (host_tree IS NULL OR length(host_tree) = 64),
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
  tree       TEXT   NOT NULL CHECK (length(tree) = 64),
  PRIMARY KEY (seq, root_name)
);

CREATE TABLE store_pins (
  pin_id    TEXT NOT NULL,
  tree      TEXT NOT NULL CHECK (length(tree) = 64),
  reason    TEXT NOT NULL CHECK (reason IN ('transfer', 'backup', 'history', 'person', 'retention')),
  until_at  TEXT,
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

-- Part 2. The index: rebuildable from the bucket -----------------------------------------

CREATE TABLE store_index (
  one_row     INTEGER NOT NULL PRIMARY KEY CHECK (one_row = 1),
  seq         BIGINT  NOT NULL CHECK (seq >= 1),
  tree        TEXT    NOT NULL CHECK (length(tree) = 64),
  codec       TEXT    NOT NULL,
  resolver    TEXT    NOT NULL,
  indexed_at  TEXT    NOT NULL
);

CREATE TABLE manifests (
  tree            TEXT   NOT NULL PRIMARY KEY CHECK (length(tree) = 64),
  manifest_bytes  BIGINT NOT NULL CHECK (manifest_bytes >= 11),
  entry_count     BIGINT NOT NULL CHECK (entry_count >= 0),
  file_bytes      BIGINT NOT NULL CHECK (file_bytes >= 0)
);

CREATE TABLE entries (
  path      TEXT   NOT NULL PRIMARY KEY,
  kind      TEXT   NOT NULL CHECK (kind IN ('d', 'f', 'x')),
  size      BIGINT,
  sha256    TEXT,
  parent    TEXT,
  name      TEXT   NOT NULL,
  path_key  TEXT   NOT NULL,
  role      TEXT   NOT NULL CHECK (role IN ('dir', 'note', 'asset', 'config', 'ignored')),
  CHECK ((kind = 'd' AND size IS NULL AND sha256 IS NULL AND role = 'dir')
      OR (kind <> 'd' AND size >= 0 AND length(sha256) = 64 AND role <> 'dir'))
);

CREATE INDEX entries_sha256 ON entries (sha256);
CREATE INDEX entries_parent ON entries (parent);
CREATE INDEX entries_path_key ON entries (path_key);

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

-- Part 3. Views ---------------------------------------------------------------------------

CREATE VIEW ids_contested AS
  SELECT id, COUNT(*) AS copies FROM notes WHERE id IS NOT NULL GROUP BY id HAVING COUNT(*) > 1;

CREATE VIEW path_collisions AS
  SELECT path_key, COUNT(*) AS copies FROM entries GROUP BY path_key HAVING COUNT(*) > 1;

CREATE VIEW objects_referenced AS
  SELECT DISTINCT sha256 FROM entries WHERE sha256 IS NOT NULL;
```

### S.2 Column rules

| Table, column | Rule |
|---|---|
| `store_meta` | Rows `schema` = `pkf-store/1`, `store_id`, `head_authority`, `codec` (the Files codec version), `resolver` (the link resolver version); `vault_id` when the vault has one |
| `store_head` | One row. With database authority, written only by §5.4's conditional `UPDATE` (and the `INSERT` of seq 1 that creates a store) |
| `store_heads.record` | The head record's JSON exactly as stored in `head/<seq>` |
| `store_receipts.receipt` | The receipt as [Operations §6](pkf-0.16-operations.md) defines it, as JSON text |
| `entries.parent` | The parent directory's path, `NULL` at the root. `name` is the last component |
| `entries.path_key` | The collision keys of the path's components (Files App. N2) joined by `/` |
| `notes.title` | The file name without `.md` ([Files §5](pkf-0.16-files.md)) |
| `notes.header_state` | `none` (no header), `readable`, `unreadable` (a located header that is not a readable map), `disputed` (`fence-disputed`, [Files §6](pkf-0.16-files.md)), `undecodable` (the text could not be decoded) |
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
