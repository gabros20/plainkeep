---
doc: pkf-0.18-inventory
title: "PKF 0.18 · Inventory"
kind: spec
status: current
date: 2026-12-13
---
# PKF 0.18 · Inventory

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **New in 0.18**; takes over the logical vault, `pkf-tree/2`, the folder encoding and what a round trip keeps from [Storage 0.17 §§2–4, 8](pkf-0.17-storage.md)

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Files](pkf-0.18-files.md) · [Storage](pkf-0.18-storage.md) · [Transfer](pkf-0.18-transfer.md) · [Store-SQL](pkf-0.18-store-sql.md) · [Hosts](pkf-0.18-hosts.md) · [Storage adapters](../engine/storage-adapters-1.md)

This part defines **one logical vault**: the inventory of entries a vault consists of, the host state a person may
carry beside it, and the folders outside it that it may name. It defines the byte-exact tree encoding `pkf-tree/2`
and the tree hash, how a vault is read from and written to a folder or a Git working tree, what any round trip keeps,
may change or must refuse, and how consistent a capture of a folder is. It is written for every program that stores,
moves, backs up or verifies a PKF vault: the plainkeep engine, the hosted service, an importer, a backup tool, and an
A1 repository script that verifies a take-out. It carries the claim `store-folder`. MUST, SHOULD and MAY follow
RFC 2119.

## 1. Scope

**The bytes are the vault.** Every encoding stores the exact bytes at each path. Everything decoded from those bytes
(headers, values, links, ids, every hash other than the raw hash) is an index, rebuilt from the bytes under a named
codec version. No encoding, transfer, import, export or backup:
- mints, removes or changes an id ([Records §4](pkf-0.18-records.md));
- rewrites a name, normalises a path to NFC or folds its case;
- changes line endings, a byte-order mark, header fences, quoting, key order, comments or list style;
- re-serialises a header from decoded values.

**The vault is the published bytes.** People and agents may edit one note together through a collaborative document
([Collaboration](pkf-0.18-collaboration.md)). What the vault holds is the bytes each document last **published**
through the checked write; the document itself, its unpublished changes and its history are working state outside
the vault. An inventory lists published bytes only.

### 1.1 What this part owns

| Owned here | Owned elsewhere |
|---|---|
| Entries, paths, roles, host state and its overlay, declared roots (§2) | What a note is, names and collision keys, `ignore` globs, links: [Files](pkf-0.18-files.md) |
| `pkf-tree/2`, the tree hash, mode evidence (§3) | Manifest deltas, placement, the object namespace and every store table: [Storage §3](pkf-0.18-storage.md), [Store-SQL](pkf-0.18-store-sql.md) |
| Reading and writing a folder and a Git working tree; destination probes (§4) | Copy, move, archives, snapshots, backups, restore: [Transfer](pkf-0.18-transfer.md) |
| What a round trip keeps, may change or must refuse (§5) | Store integrity refusals (`content-missing` …): [Storage §11](pkf-0.18-storage.md) |
| Capture consistency (§6) | How the filesystem adapter establishes it: [Storage adapters §4](../engine/storage-adapters-1.md) |

### 1.2 Terms

| Term | Meaning |
|---|---|
| **Logical vault** | The inventory of entries a vault consists of, with its host state and declared external roots (§2) |
| **Entry** | One path in an inventory: a directory (`d`), a regular file (`f`) or a regular file with its owner execute bit set (`x`) |
| **Role** | What an entry is to Files: `dir`, `note`, `config`, `ignored` or `asset` (§2.7) |
| **Raw hash** | SHA-256 of a file's bytes, 64 lowercase hexadecimal digits ([Files §7](pkf-0.18-files.md)) |
| **Manifest** | The `pkf-tree/2` encoding of a set of entries (§3) |
| **Tree hash** | SHA-256 of a manifest's bytes. The round-trip invariant |
| **Encoding** | A way to keep a logical vault: the **folder form** (§4) or a **database store** ([Storage §3](pkf-0.18-storage.md)) |
| **Host state** | Dot entries a person selected to carry beside the vault, outside its tree hash (§2.4) |
| **Host overlay** | The manifest of the selected host state together with its structural ancestors (§2.4) |
| **Structural ancestor** | A directory without a dot component that lies above a selected dot entry; listed in the host overlay so that it is prefix-closed (§2.4) |
| **Declared root** | A folder outside the vault that the vault manifest names, whose referenced files a transfer captures (§2.5) |
| **Selection** | What one transfer, export or backup carries: the vault inventory, a host overlay, captured roots (§2.8) |
| **Capture** | A pinned inventory of a folder with the raw hash of every file and a stated consistency (§6) |
| **Destination probe** | A recorded test of what a destination volume can store (§4.4) |

## 2. The logical vault

### 2.1 Entries

A logical vault is an **inventory**: a set of entries. Each entry has:

| Field | Value |
|---|---|
| `path` | The path relative to the vault root, as stored (§2.2) |
| `kind` | `d`, `f` or `x` |
| `size` | For `f` and `x`: the file's length in bytes |
| `hash` | For `f` and `x`: the raw hash |

Nothing else belongs to an entry: no timestamps, inode or file id, owner, other mode bits, extended attributes, ACLs
or resource forks. Where a store keeps an entry's bytes is physical form, never part of the entry
([Storage §3](pkf-0.18-storage.md)). Two entries with the same bytes remain two entries. Two paths that are hard
links to one file are two entries; a transfer may write them as two independent files (`hardlink-split`, info).

A directory is an entry even when it is empty, and every directory that contains an entry is itself an entry. A
directory whose only contents are dot entries (§2.3) is an empty directory of the inventory.

### 2.2 Paths

- A path is the sequence of names the file system returned, from the vault root down, joined by `/`. It is a Unicode
  string encoded in UTF-8, exactly as stored: **no NFC rewrite, no case folding**. A name in NFD stays in NFD;
  `Café.md` composed and `Café.md` decomposed are two different paths ([Files §8](pkf-0.18-files.md)).
- A POSIX file system returns bytes: they MUST be valid UTF-8. A Windows file system returns UTF-16: it is converted
  to UTF-8, and an unpaired surrogate makes the name unrepresentable. Git stores bytes: as POSIX.
- A **representable** name is valid UTF-8, is not empty, is not `.` or `..`, and contains no `/`, NUL (U+0000), LF
  (U+000A) or CR (U+000D). Anything else is `path-unrepresentable` with reason `encoding` or `control`, and holds every
  transfer that includes it. (A future raw-name archive profile could carry such names; none exists in 0.18.)
- A name that is representable but not portable ([Files §8](pkf-0.18-files.md) · Portable names: longer than 255
  bytes, a path longer than 1,023 bytes, or a character a common volume forbids) is carried as it is and reported
  `name-unportable` (a Files code). It is refused only by a destination that cannot store it (§4.4), and by a store
  profile whose limits it exceeds ([Store-SQL §6](pkf-0.18-store-sql.md)).
- The **collision key** of each name ([Files App. N](pkf-0.18-files.md)) is computed for checks and indexes. It is
  never an entry's identity: two entries whose keys are equal are both in the inventory, and neither is renamed.

### 2.3 What is in the inventory, and what is not

| Set | Examples | In the inventory | How it moves |
|---|---|---|---|
| Notes, assets, templates, unknown files | `Home.md`, `Projects/Roof.md`, `scan.pdf`, `board.canvas`, `notes.txt` | **yes** | As entries |
| Shared PKF configuration | everything under `plainkeep/`: `vault.md`, `types/`, `contracts/`, `bindings/`, `views/`, `identity/tombstones/`, `identity/resolutions/`, `proposals/`, `templates/`, `log/`, `mirrors/`, the library lock | **yes** | As entries |
| Paths matched by `ignore` globs | `Archive/Old export/**` | **yes**: `ignore` excludes paths from interpretation, validation and plainkeep's writes, never from the vault ([Files App. I](pkf-0.18-files.md)) | As entries |
| Root files outside `plainkeep/` | `AGENTS.md`, `README.md`, `mdbase.yaml` | **yes** | As entries |
| Undecodable files | a `.md` file with a 0xFF byte or a NUL | **yes** | As entries, as opaque bytes |
| Device state | `.plainkeep/` | never | Not moved. Core keeps it or rebuilds it ([Core r18 §3](../engine/core-r18.md)) |
| Collaborative working state | collaborative documents, their sync state, unpublished changes and history | never | Not moved; the published bytes are the vault. History and drafts MAY travel as packages beside the vault ([Transfer §8](pkf-0.18-transfer.md)) |
| Git repository internals | `.git/` (a directory, or the file a linked worktree has) | never | History travels as a repository or bundle ([Transfer §8](pkf-0.18-transfer.md)) |
| AppleDouble companions | `._<name>` on FAT and exFAT volumes | never | Every reader and every inventory MUST ignore them |
| Other dot entries | `.obsidian/`, `.trash/`, `.github/`, `.gitattributes`, `.gitignore`, `.DS_Store`, `.gitkeep`, `Projects/.settings/` | no | **Host state**, carried only when selected (§2.4) |
| Files in declared roots | `root:files/Clients/Acme/contract.pdf` | no | Captured into a root manifest by a whole-vault transfer (§2.5) |
| Symbolic links, reparse points, mount points, FIFOs, sockets, devices, Git submodules | | never | Refused (§5.3) |
| Unhydrated placeholders | an evicted iCloud file | yes, but its bytes are not present | Refused until hydrated (§5.3) |

**Dot names are hidden and reserved** ([Files §3](pkf-0.18-files.md)): a file or folder whose name starts with a dot
is never a note or an asset, and neither is anything under it. This holds at every depth: `Projects/.DS_Store` and a
bundle's `.git` are not entries.

**Discovery never follows** a symbolic link, a Windows reparse point or a mount point onto another volume
([Files App. L](pkf-0.18-files.md)). Each is listed and reported; nothing is read through it. Inside the inventory,
or inside selected host state, each one refuses a transfer.

### 2.4 Host state and the host overlay

**Host state** is the set of dot entries (and everything under them) that a person selects to carry beside the
vault, outside its tree hash. It exists so that an editor's configuration, a Git host's settings and a CI workflow
survive a move to a hosted store and back.

- **Opt-in.** A preview lists every dot entry found and which ones are selected; those left out are reported
  `host-state-excluded` (info).
- **Selection by globs** over the paths that have at least one dot component ([Files App. I](pkf-0.18-files.md)
  syntax). A glob may select a dot entry at any depth: `Projects/.settings/**` selects a nested dot folder. Host
  profiles propose defaults: `obsidian` proposes `.obsidian/` ([Hosts §2](pkf-0.18-hosts.md)); `git` proposes
  `.gitattributes`, `.gitignore` and `.github/` ([Hosts §3](pkf-0.18-hosts.md)).
- **Never host state**, whatever the selection: `.plainkeep/`, `.git/`, every `._*` entry, and any path under them.
- **Every rule of §2.2 and §5.3** applies to selected host state as it does to the inventory.

**The host overlay** is the `pkf-tree/2` manifest (§3) of the selected host state, with paths relative to the vault
root. It MUST be prefix-closed like any manifest, so it contains:
1. every selected dot entry and every entry under it;
2. every **structural ancestor**: each directory above a selected dot entry whose path has no dot component. For
   `Projects/.settings/x.json` these are `Projects` (and `Projects/.settings`, which is itself selected).

Every structural ancestor MUST also be a `d` entry of the vault manifest of the same capture; an overlay whose
structural ancestor is missing from the vault manifest, or is an `f` or `x` entry there, is `manifest-invalid` (reason
`overlay-ancestor`). Structural ancestors are listed in the overlay so that it hashes and validates on its own; they
add nothing to the vault, and materialising the overlay creates no directory the vault does not already have. Every
other overlay entry has a dot component. The overlay's tree hash is separate from the vault's: a change to host state
is not a change to the vault.

**Presets.** A selection is one of:

| Preset | Host state carried |
|---|---|
| `vault-only` (default) | None |
| `portable-with-settings` ("portable folder including editor settings") | The defaults every host profile enabled for the vault proposes; shown prominently in every take-out preview |
| `custom` | The person's globs |

**Executable host state is restored inert.** An overlay entry is **executable** when it is an `x` entry, or when a
host profile marks its path as code that the host loads or runs (for example `obsidian`: `.obsidian/plugins/**`;
`git`: `.github/workflows/**`, [Hosts](pkf-0.18-hosts.md)). Executable entries are carried and verified byte for byte
like any other, but a transfer that materialises the overlay into a **folder** holds them out of the destination
(`host-state-held`, info) and places them beside it, as [Transfer §8](pkf-0.18-transfer.md) places packages, until a
person approves them under executable-content trust ([Policy §5](../engine/policy-1.md)). On approval they are written
into place by the same no-replace procedure (§4.2), and the receipt records the approval. A store destination keeps
them as host state; nothing in a store runs them, and the hold applies again at the next materialisation into a
folder.

**Credentials are handled honestly.** Engine-managed credentials (device keys, connector tokens, the secret store)
are never in any inventory or overlay: they live outside the vault ([Core r18 §3](../engine/core-r18.md)). Bytes a
person chose to keep (a note, a plugin's settings file, a CI workflow) may contain credentials, and no transfer can
promise otherwise. Every preview that selects host state therefore runs an **inspection** of the selected overlay
under a named rule set and reports each matching path (`host-state-sensitive`, warning) so that the person can
exclude it; the person MAY extend the inspection to the vault. The inspection reports, it never edits a byte, and a
clean inspection is never presented as a guarantee. The 0.18 rule set `pkf-secrets/1` matches file names `.env`,
`.env.*`, `.netrc`, `.npmrc`, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `id_rsa*`, `id_ed25519*`, `credentials*.json`, and
JSON files under `.obsidian/plugins/` with a member name containing `token`, `secret`, `password` or `apikey`
(compared case-insensitively) (`staged`: the list is to be measured against real vaults).

**The combined destination namespace.** A vault manifest and a host overlay can each be valid while their union
cannot be materialised. Before any byte moves, the union of the vault paths, the overlay paths, every remapped root
path and every generated package path ([Transfer §8](pkf-0.18-transfer.md)) MUST be checked against the
destination's collision rules (§4.4). A pair whose collision keys are equal in one folder of the union is
`destination-collision` (reason `combined-namespace`), even when each set passes alone.

The collaborative history that 0.17 generated into the overlay as `.automerge/` is no longer host state: it travels
as the history package beside the vault ([Transfer §8](pkf-0.18-transfer.md)). A person's own `.automerge/` folder,
if one exists, is ordinary host state.

### 2.5 Declared external roots

Large originals may live outside the vault, in a folder such as `~/files`. The vault manifest MAY declare such folders
as **roots** with portable names, and a note refers to a file in one as `root:<name>/<path>`
([Files §§4, 10](pkf-0.18-files.md)).

- A **whole-vault transfer** captures every file in a declared root that a reference in the vault names (as Files §10
  recognises references), with the directories above it. The person MAY choose to capture a whole root instead.
- The captured files form a **root manifest** per root name: `pkf-tree/2`, paths relative to the root. A root's tree
  hash is separate from the vault's.
- On restore, the person maps each root name to a location on the destination (**remapping**). Notes are never
  rewritten: they name the root, not its location. Where the location is recorded is Files' and Core's concern; a
  remap never edits a note.
- **Reference completeness is separate from local fidelity.** A reference that a transfer cannot satisfy is
  `external-unavailable`: an undeclared absolute path, a `file:` URL, a web URL standing in for bytes, a digest with no
  bytes, a declared root's file that is missing, or one that is an unhydrated placeholder. It never prevents carrying
  every locally held byte: by default it is reported (warning) and listed path by path, and the result is still exact
  for the vault. A person who asks for a **complete-reference** transfer gets a refusal instead. Which result class
  each outcome gives is [Transfer §2](pkf-0.18-transfer.md)'s.

### 2.6 What is not in the logical vault

Device state, the engine's journals, custody folders and caches, receipts not yet published, connector cursors,
member identities and credentials are not in the logical vault ([Core r18 §3](../engine/core-r18.md)). Nor is
collaborative working state: a document, its sync state, changes not yet published, open branches and history
([Collaboration §2](pkf-0.18-collaboration.md)). Nor are memberships, roles and access control: they belong to the
service, the Git host or the engine's policy, and a take-out carries actors, never access. Nor is history
([Transfer §8](pkf-0.18-transfer.md)). Timestamps, inodes and the other fields §2.1 excludes are not content; a time
a person wrote into a note is content, because it is bytes.

### 2.7 Roles

Every entry has a **role**, derived from its path, the manifest's `ignore` globs and the vault's activation state by
the rules of Files. A role is decoded information: an index column, re-derived when the manifest `plainkeep/vault.md`
changes, and it never decides where bytes are kept ([Storage §3](pkf-0.18-storage.md)).

| Role | Entries | Defined by |
|---|---|---|
| `dir` | Every `d` entry | §2.1 |
| `note` | A file Files calls a note: a `.md` file outside `ignore` globs that is not configuration | [Files §5](pkf-0.18-files.md) |
| `config` | Configuration Files recognises under `plainkeep/` once the manifest is confirmed (the manifest, type notes, contracts, bindings, saved views, identity records, templates the configuration lookup covers, proposals, module requests, member records, logs, mirrors, the library lock), and `.base` files, which a host reads as its configuration | [Files §§3, 10](pkf-0.18-files.md) |
| `ignored` | A file an `ignore` glob matches that is not configuration | [Files App. I](pkf-0.18-files.md) |
| `asset` | Every other file: binaries, canvases, `.txt`, `.json`, root files that are not notes, files under `plainkeep/` that no enabled feature defines | [Files §10](pkf-0.18-files.md) |

### 2.8 Selections

Every transfer, export and backup carries a **selection**, stated in its preview and receipt:
1. the vault inventory, always whole;
2. a host overlay, by preset or globs (§2.4), possibly empty, plus the dot-path resources that bundles in the
   inventory declare ([Records §6](pkf-0.18-records.md)), which every selection includes so that a bundle travels
   whole;
3. for each declared root, nothing, the referenced files, or the whole root (§2.5);
4. packages beside the vault, which [Transfer §8](pkf-0.18-transfer.md) defines.

The guarantee of §5 is stated for a selection: what a selection leaves out is named, never silently missing.

## 3. Tree hashes: `pkf-tree/2`

### 3.1 Grammar

A manifest is a sequence of bytes. The grammar is ABNF ([RFC 5234](https://www.rfc-editor.org/rfc/rfc5234)); a quoted
string is case-insensitive in ABNF, so every literal that is case-sensitive is written with `%s`
([RFC 7405](https://www.rfc-editor.org/rfc/rfc7405)):

```abnf
manifest   = magic *entry
magic      = %s"pkf-tree/2" LF
entry      = dir-entry / file-entry
dir-entry  = %s"d" SP len ":" path LF
file-entry = ( %s"f" / %s"x" ) SP len ":" path SP size SP hash LF
len        = number                       ; the byte length of path
size       = number                       ; the byte length of the file, at most 2^63 - 1
number     = "0" / ( %x31-39 *DIGIT )     ; decimal, no leading zeros
hash       = 64( DIGIT / %x61-66 )        ; raw SHA-256, lowercase hex
path       = component *( "/" component )
component  = 1*name-char                  ; not "." and not ".."
name-char  = <any UTF-8 encoded Unicode scalar value except "/", NUL, LF and CR>
LF         = %x0A
SP         = %x20
DIGIT      = %x30-39
```

A reader takes `len` bytes after the `:` as the path, so spaces and any other permitted character in a path need no
escaping. The path's bytes are the UTF-8 the inventory holds (§2.2), never normalised.

### 3.2 Validity

A manifest is valid only when all of these hold. A reader MUST reject anything else as `manifest-invalid`, naming the
first offending byte offset:
1. It starts with the magic line and every line, the last included, ends with exactly one LF. Nothing follows the last
   entry.
2. Every `len` equals the byte length of the path that follows, and every component is representable (§2.2).
3. Entries are in **strictly ascending order of the bytes of their path** (unsigned byte comparison; a path that is a
   prefix of another comes first). So no path appears twice.
4. The set is **prefix-closed**: for every entry `a/b/c`, the entries `a` and `a/b` are present as `d`. The root itself
   is not listed.
5. No entry lies below an `f` or `x` entry.

Byte order is not Git's order and is not alphabetical: uppercase sorts before lowercase (`SKILL.md` before `scripts`),
and `Projects-old.md` sorts after `Projects` and before `Projects/Roof.md` because `-` (0x2D) is below `/` (0x2F). An
empty vault's manifest is the magic line alone.

### 3.3 Kinds and mode evidence

- `d` is a directory, listed even when empty. `f` is a regular file. `x` is a regular file whose **owner execute bit**
  is set. No other mode bit is encoded.
- **Only `d`, `f` and `x` exist.** A symbolic link, a reparse point, a mount point, a FIFO, a socket, a device node, a
  Git submodule (gitlink) or any other kind of entry cannot be encoded: the inventory is refused with `entry-symlink`,
  `entry-other-volume` or `entry-special` (§5.3).
- **Where a volume records execute bits**, the kind comes from the file system.
- **Where it does not** (FAT32, exFAT, a Windows volume, an SMB share without Unix extensions, as the destination probe
  of §4.4 finds), the volume cannot tell `f` from `x`. The kind of a regular file then comes from **mode evidence**, in
  this order:
  1. the **pinned manifest** this copy was last verified against (kept by the engine in device state, or shipped with
     an archive as `pkf-tree.txt`, [Transfer §4](pkf-0.18-transfer.md)): an entry at the same path with the same raw
     hash supplies its kind;
  2. in a Git working tree, the index entry for the path, when the blob it names has the same bytes as the file read
     with no filters (`100755` gives `x`, `100644` gives `f`);
  3. an explicit **assertion** by the person for listed paths, recorded in the receipt as asserted.

  A regular file with none of these has an **unknown mode**. An implementation MUST NOT invent `f` for it.

### 3.4 The tree hash and its states

The **tree hash** is the lowercase hexadecimal SHA-256 of the manifest's bytes. It is the round-trip invariant: folder
→ store → folder, and store → folder → store, MUST each reproduce it.

A tree hash computed from a folder has one of three states, and every receipt and report that shows a tree hash shows
its state:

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
| A whole vault | the vault root | §§2, 4; [Storage §3](pkf-0.18-storage.md) |
| A host overlay | the vault root (dot entries and their structural ancestors) | §2.4 |
| A declared root's captured files | that root | §2.5 |
| A package beside the vault (history, drafts, unresolved work) | the package folder | [Transfer §8](pkf-0.18-transfer.md) |
| A bundle (its main file and members) | the bundle folder; dot entries are not members | [Records §6](pkf-0.18-records.md) |
| A bundle's byte precondition | as above | [Operations §4](pkf-0.18-operations.md) |

A bundle's tree hash is computed from the vault inventory's entries under the bundle folder, with the folder prefix
removed; it is not a substring of the vault's manifest. A manifest delta is a way a store keeps a manifest
([Storage §3](pkf-0.18-storage.md)); it is never hashed, compared or exported in place of the manifest it stands for.

### 3.6 Worked example

A vault with these contents (`run.sh` is executable; `Projects/empty` is an empty folder; `Résumé ideas.md` is written
in NFC):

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
- `Résumé ideas.md` is 15 characters and **17 bytes**: each `é` is two bytes in UTF-8. Written in NFD, the same name is
  19 bytes, sorts differently, and gives a different manifest: it is a different path.
- `Projects-old.md` sits between `Projects` and `Projects/Roof.md`; `Projects/Roof.md` precedes `Projects/empty` because
  `R` (0x52) is below `e` (0x65).
- The **tree hash** is `7eb4bee500834f732829bcc7f485c1b8a7be8e7e69bd99ee99922364efb1d844`.
- If `run.sh` lost its execute bit, its line would start with `f` and the tree hash would be
  `c09007624b9aa3b37320f4cc1fbc8e55a8db3a41e287fb110743a72ade1018c0`. On an exFAT copy of this vault with no evidence,
  neither is computed: the state is `unverifiable`.
- The empty vault's manifest is `pkf-tree/2\n`, tree hash
  `c7a071be3eb34fa99a445b3c2fed5903ea99c6168b8fe61594fc3f072fc480fa`.
- In a `sqlite-directory` or `postgres-object` store, the four `.md` files have their bytes in the database and
  `scripts/run.sh` in the object namespace ([Storage §3](pkf-0.18-storage.md)).

These values are vector `inventory/tree-example`. The `pkf-store/3` run of this round reproduced the tree hash from a
store on SQLite and PostgreSQL ([Store-SQL §7](pkf-0.18-store-sql.md)).

## 4. The folder encoding

### 4.1 Reading a folder

1. **Walk** the vault root without following links: `lstat` (or the platform's equivalent) every name, never `stat`.
   Read names as the file system returns them (§2.2). Obsidian lists a name under its NFC spelling, so a check that
   reads names from Obsidian's file list misses an NFD name (`proto/review6/bridge/`); read the disk.
2. **Classify** each name by §2.3: an inventory entry, host state, never carried, or refused. A dot entry is not
   descended into unless it is selected host state.
3. **Establish the capture's consistency** by §6: in a Git working tree, no `index.lock` when the walk starts, and the
   same context and Git hint at its start and its end; otherwise discard and repeat.
4. **Read bytes** of each file to compute its raw hash and size, streaming: a file of any size is read in bounded
   buffers and hashed as it streams, never loaded whole. An unhydrated placeholder is listed and never read
   implicitly: the scanner runs with dataless materialisation off, and a read of an unavailable file is an explicit
   per-file request (about 1 s each, measured on iCloud Drive; [Storage adapters §4](../engine/storage-adapters-1.md)).
   An unread placeholder makes the inventory incomplete (`entry-unavailable`).
5. **Note dropped metadata.** Where the platform reports resource forks, extended attributes or ACLs on a file that a
   transfer will carry, list them; a transfer whose destination will not keep them reports `metadata-dropped`
   (warning) with the paths (§5.2).
6. **Assign kinds** by §3.3 and compute the manifest and its tree hash, with its state.

Reading writes nothing ([Files §12](pkf-0.18-files.md)). A folder that a collaborative node or plugin materialises is
written only from published states ([Collaboration §7](pkf-0.18-collaboration.md)), so a folder reader never sees a
state no publication produced.

### 4.2 Writing a folder

A folder is written only as a **fresh destination**: a directory that does not exist when the write begins. An
implementation MUST NOT merge a vault into an existing directory.

1. Create a **staging directory** beside the final location, on the same volume, named
   `.<final name>.pkf-staging-<random>`, with no-replace creation. Its leading dot hides it from Obsidian and from any
   inventory of an enclosing folder.
2. Create every `d` entry. Write every `f` and `x` entry's exact bytes, streaming, each to a temporary name and then a
   no-replace rename onto its name, or with one exclusive create. For `x`, set the owner execute bit; other mode bits
   are the destination's safe defaults (no group or world write).
3. Write the selected host overlay the same way, under its dot paths, leaving out executable entries that §2.4 holds.
4. **Flush like a segment**: fsync every file and directory, then rename the staging directory onto the final name with
   no replace (`renamex_np` with `RENAME_EXCL` on macOS, `renameat2` with `RENAME_NOREPLACE` on Linux, `MoveFileExW`
   without replace on Windows), then fsync the parent. Without the flushes, a published backup was missing after a
   simulated power cut in 27 of 272 states; with them, in none of 861 (W33, `proto/real/linux/`). How the filesystem
   adapter performs and verifies these calls is [Storage adapters §4](../engine/storage-adapters-1.md).

Before the final rename, verification reads the staging directory back ([Transfer §2](pkf-0.18-transfer.md)). A crash
before the rename leaves only the hidden staging directory, which recovery removes or resumes; the final name never
holds a partial vault.

### 4.3 Git working trees and Git trees

A Git working tree and a Git tree are **different sources**, and a capture states which one it read
(`source: working-tree`, or `source: git-tree` with the commit id). Filters, LFS, line-ending conversion, empty
directories, execute bits and `.gitkeep` can make the two inventories differ; a transfer verifies against the one it
captured.

**A working tree** is a folder, read by §4.1. In addition:
- **`.git` is never carried** (§2.3), whether a directory or the file a linked worktree has. Nothing under it is read
  by the inventory. Device state never lives in the working tree ([Core r18 §3](../engine/core-r18.md)).
- **Working-tree bytes are the vault's bytes.** Git can change bytes on checkout (`core.autocrlf`, `text` and `eol`
  attributes, `ident`, smudge filters), so the working tree can differ from the committed blob. The Git profile
  recommends `* -text` in `.gitattributes` so Git never rewrites line endings ([Hosts §3](pkf-0.18-hosts.md)).
- **Case collisions.** A Git tree can hold `Notes.md` and `notes.md`; a checkout on a case-insensitive volume holds one
  of them. Reading a working tree whose index or source tree lists a collision pair that the disk merged is
  `destination-collision` with reason `merged-on-checkout`: the inventory is incomplete and a transfer from it is
  refused. The name preflight reads the index and both trees, as [Files §8](pkf-0.18-files.md) requires.
- **Git LFS.** A file whose path a `filter=lfs` attribute matches, whose size is at most 1024 bytes, whose first line
  is exactly `version https://git-lfs.github.com/spec/v1`, and which has an `oid sha256:<64 hex>` line and a
  `size <n>` line, is an LFS pointer: its content is elsewhere. A complete transfer refuses it with `lfs-pointer` until
  the content is fetched (`git lfs pull`). The person MAY instead carry the pointer bytes as they are; the receipt then
  records `lfs: pointers-carried`. No import fetches LFS content without the person's consent, because a fetch is
  network access.

**Reading a commit directly** (an import from a remote with no checkout): the inventory comes from the commit's tree.
`040000` is `d`; `100644` is `f`; `100755` is `x`; `120000` is `entry-symlink`; `160000` is `entry-special` (reason
`submodule`). Blob bytes are taken as stored, with no filters. Dot entries follow §2.3 exactly as on disk. This
reading equals the working-tree reading exactly when no filter or line-ending conversion applies.

**Writing a commit** from a manifest (a Git destination, or history, [Transfer §8](pkf-0.18-transfer.md)): `d`
becomes a tree, `f` a `100644` blob, `x` a `100755` blob. Git cannot store an empty directory, so the writer adds a
zero-byte `.gitkeep` blob to each directory that would otherwise be empty. `.gitkeep` is a dot entry, outside the
inventory, so the directory reads back as an empty `d` and the tree hash is unchanged. A person's own `.gitkeep` files
are host state like any other. Git's tree hash is not the PKF tree hash: Git sorts directories as if their name ended
in `/`, and hashes objects differently. The PKF tree hash is always computed from the inventory.

### 4.4 Probing a destination

Before writing, a transfer probes what the destination can store, in a fresh probe directory beside the destination
that it removes afterwards, and records the results in the receipt:

| Probe | How | Consequence |
|---|---|---|
| Case sensitivity | Create `pkf-probe-A`; check whether `pkf-probe-a` exists | Case-insensitive: entries of one folder of the combined namespace (§2.4) whose collision keys are equal are `destination-collision` |
| Normalisation | Create a name in NFC and one in NFD; list them; compare the bytes returned | A volume that rewrites names (HFS+ stores NFD) cannot keep a path's spelling: `path-unrepresentable`, reason `normalization` |
| Execute bits | Create a file, set the owner execute bit, `stat` it | None: §3.3 mode evidence applies; `x` entries give `modes-unverifiable` unless the receipt carries evidence |
| Names | Platform rules: Windows forbids `< > : " \ \| ? *`, controls, trailing dots and spaces, device names; maximum name and path lengths | Each failing path is `path-unrepresentable` with the reason ([Files §8](pkf-0.18-files.md) reasons) |
| File size | The volume's largest file (FAT32: 4 GiB − 1 byte) | A larger file is `entry-too-large`; refused, never truncated or split |
| Metadata | Whether the volume keeps extended attributes, resource forks and ACLs | Listed metadata the volume drops is `metadata-dropped` (warning) |
| Free space | The selection's total size | Not enough: the transfer refuses before writing |

APFS treated all 16 probe pairs of the names test as one file, including `ß`/`ss`, `ﬁ`/`fi`, `İ`/`i̇` and two pairs new
in Unicode 16.0 (`proto/review6/names/`). A probe is evidence for one destination at one time; a later transfer probes
again. A store destination needs no file-system probe: it stores every representable path and every kind exactly,
within its profile's declared limits ([Store-SQL §6](pkf-0.18-store-sql.md)).

## 5. What a round trip keeps

**The guarantee.** For a verified, representable selection (§2.8) of a logical vault at a named revision or capture,
encoding and decoding preserve the inventory and every file's exact bytes. A complete transfer additionally preserves
each separately identified set it includes: the host overlay, captured roots and packages. The receipt names
everything outside that guarantee ([Transfer §2](pkf-0.18-transfer.md)).

### 5.1 Must survive

| Item | Required behaviour | Why it survives |
|---|---|---|
| Note contents | Exact bytes, including a byte-order mark, CRLF, lone CR, a final newline or its absence, YAML comments, quoting, key order, whitespace and unsupported syntax. Never parsed and re-serialised during a transfer | Bytes are copied, never decoded and re-encoded |
| Unknown files, binaries, ignored paths, canvases, PDFs, configuration | Exact bytes. `ignore` affects interpretation and engine writes, never preservation | Every file is an entry |
| Invalid UTF-8 and NUL in file contents | Opaque bytes; decoding limits reported separately ([Storage §7](pkf-0.18-storage.md)) | A store keeps bytes as byte strings, never text |
| Names and paths | The original UTF-8 spelling, case and normalisation. Collision keys are derived, never used to rename | Paths are stored strings (§2.2) |
| Empty directories | `d` entries; `.gitkeep` in Git (§4.3) | §2.1 |
| The owner execute bit | `x` entries, with the `recorded`, `evidenced` or `unverifiable` state (§3.4); other permissions are the destination's safe defaults | §3.3 |
| Ids, content hashes, revisions and seals | They follow from bytes and paths | No step mints, repairs or drops an id |
| An id-less note stays id-less; two notes contesting one id both arrive, still contested | | [Records §4](pkf-0.18-records.md) |
| Everything under `plainkeep/` | Ordinary entries | §2.3 |
| Bundles and their tree hashes | Their entries survive; the bundle hash is recomputed from them | §3.5 |
| Hard-linked paths | Each path's bytes; the loss of sharing is reported (`hardlink-split`, info) | §2.1 |
| Huge files | Streamed and hashed (§4.1); a destination that cannot store one refuses it explicitly (`entry-too-large`). A decoding limit never becomes a preservation limit | §4.4 |
| Declared roots' files, in a transfer that selects them | Separate root manifests, remapped explicitly, every selected file verified | §2.5 |
| Selected host state | Its own overlay manifest, with structural ancestors; executable entries restored inert | §2.4 |
| The published revision | A transfer carries one published revision of a store, or one capture of a folder. Earlier states travel only in a history package ([Transfer §8](pkf-0.18-transfer.md)) | |

### 5.2 May differ

| What | Why |
|---|---|
| Timestamps (modification, change, birth, access) | Not in an entry |
| Inodes, file ids, hard-link sharing (`hardlink-split`, info) | Not in an entry |
| Extended attributes, resource forks, ACLs, owner and group, mode bits other than the owner execute bit | Not in an entry. Meaningful loss is reported: `metadata-dropped` (warning) for resource forks, extended attributes and ACLs found at capture; `modes-unverifiable` for execute bits |
| Where a store keeps each entry's bytes, chunking, whether a manifest is stored whole or as a delta, compression, encryption at rest, versioning, the database's physical layout, row order and indexes | Physical form ([Storage §3](pkf-0.18-storage.md)) |
| `.plainkeep/` device state, journals, caches, member identity, engine-managed credentials | Never carried; a restore starts a new member identity |
| Collaborative working state: documents, unpublished changes, branches, history | Not in the vault; packages carry what the person asks for ([Transfer §8](pkf-0.18-transfer.md)) |
| Host state not selected (`.obsidian/`, `.trash/` …) | Opt-in (§2.4) |
| Index rows, when the codec or resolver version differs | Rebuilt from bytes; identical for the same versions ([Storage §7](pkf-0.18-storage.md)) |
| Which tied candidate Obsidian opens for a host-dependent link | Obsidian's order is not stable ([Files §9](pkf-0.18-files.md)) |

### 5.3 Must be refused

A transfer refuses these before any byte moves, naming each path, all at once. It never approximates: it does not
replace a symlink with a copy, drop a special file, rename a colliding file, truncate a large file or write `f` for
an unknown mode. This is the one refusal set; Transfer and Core reference it and add none of their own for inventory
conditions.

| Condition | Code | What the person can do |
|---|---|---|
| A symbolic link or Windows reparse point in the inventory or selected host state | `entry-symlink` | Replace it with the file, or move it out of the vault |
| A FIFO, socket, device node, Git submodule or other non-regular entry | `entry-special` | Remove it, or move it out of the vault |
| A mount point onto another volume | `entry-other-volume` | Unmount, or move the vault |
| A name that is not valid UTF-8, contains NUL, CR or LF, or is `.` or `..` | `path-unrepresentable` (`encoding`, `control`) | Rename it outside plainkeep |
| A name the destination cannot store or would rewrite | `path-unrepresentable` (`forbidden-character`, `device-name`, `trailing-dot-or-space`, `too-long`, `normalization`) | Rename it, or choose another destination |
| A file larger than the destination can store | `entry-too-large` | Choose another destination, or exclude the file (an incomplete result) |
| An unhydrated placeholder or an unreadable file | `entry-unavailable` | Download it (the transfer may request it per file with consent), or exclude it (an incomplete result) |
| Two entries of one folder of the combined namespace whose collision keys are equal, on a case- or normalisation-insensitive destination; or a pair a checkout already merged | `destination-collision` (`case`, `normalization`, `combined-namespace`, `merged-on-checkout`) | Rename one, or choose a case-sensitive destination |
| A Git LFS pointer whose content is not present | `lfs-pointer` | `git lfs pull`, or carry the pointers explicitly |
| An execute bit the destination cannot record, without accepted evidence | `modes-unverifiable` | Accept evidenced modes, or choose another destination |
| A manifest or overlay that is not valid `pkf-tree/2` | `manifest-invalid` | Repair the source; transfer from another copy |
| A reference a complete-reference transfer cannot satisfy | `external-unavailable` | Declare the root, fetch the file, or accept the local-fidelity result (§2.5) |

Integrity refusals that only a store can raise (`content-missing`, `content-corrupt`, `object-missing`,
`object-corrupt`, `manifest-missing`) are [Storage §11](pkf-0.18-storage.md)'s; refusals of the transfer itself
(`destination-not-fresh`, `tree-mismatch`, `capture-drift`) are [Transfer §10](pkf-0.18-transfer.md)'s.

## 6. Capture consistency

A **capture** pins an inventory: it records the manifest and the raw hash of every file. Hashing every file proves
that each file had those bytes when it was read; it does not by itself prove that the files coexisted at one
instant. Every capture therefore **states its consistency**, and every receipt and pin that names a capture records
it with its evidence ([Storage adapters §4](../engine/storage-adapters-1.md) establishes it):

| Consistency | Meaning | How it is established | Evidence recorded |
|---|---|---|---|
| `transactional` | One published revision of a store | A pin of the revision ([Storage §6](pkf-0.18-storage.md)) | The revision |
| `filesystem-snapshot` | Every file was read from one point-in-time image of the volume | A volume snapshot taken and authorised for this capture (an APFS snapshot, ZFS, LVM, VSS); the walk and every read run against it | The snapshot's identifier and time |
| `controlled-quiescence` | Every writer that could change the folder was stopped or fenced for the whole capture | The engine fenced its own writers ([Core r18 §5](../engine/core-r18.md)); the person confirmed every other writer stopped; a final walk found every entry with the same size, modification time and file id as at its read, and no change event arrived | The fenced roles, the confirmation, the start and end walks |
| `observed-inventory` | Every file was read whole and hashed, nothing more | The walk and reads of §4.1; drifting files are re-read by [Transfer §2](pkf-0.18-transfer.md)'s bounded retries | The read interval |

- **A folder fences cooperating writers only.** Plainkeep can stop its own engine, plugin and node; it cannot stop
  Obsidian, a text editor, a sync client or a script. `controlled-quiescence` therefore rests on the person's
  confirmation for those, and says so.
- An `observed-inventory` capture is still exact per file. Its receipt states that coexistence is not proven; a person
  who needs a point-in-time copy of a folder with an active outside writer uses a volume snapshot or pauses that
  writer.
- A capture of a Git working tree also records its source (§4.3) and the Git hints of §4.1 step 3.
- What a capture is used for, and how drift is retried and then failed (`capture-drift`), is
  [Transfer §2](pkf-0.18-transfer.md)'s.

## 7. Claims and diagnostics

### 7.1 Claims

| Claim | Requires | Limits a claim may name |
|---|---|---|
| `store-folder` | Reads a folder and a Git working tree into an inventory with host overlay and root manifests (§§2, 4.1, 4.3); computes `pkf-tree/2` exactly, with mode evidence and the three states (§3); writes a fresh folder (§4.2); probes destinations (§4.4); keeps everything §5.1 lists and refuses by §5.3, every refusal at once; states capture consistency (§6); passes the folder independence test ([Storage §9](pkf-0.18-storage.md)) | No Git; no Windows hosts; `observed-inventory` captures only (no volume snapshots) |

### 7.2 Diagnostics

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `entry-symlink` | error | refuse | A symbolic link or reparse point in the inventory or selected host state |
| `entry-special` | error | refuse | A FIFO, socket, device node, Git submodule or other entry outside `d`/`f`/`x` |
| `entry-other-volume` | error | refuse | A mount point onto another volume |
| `entry-unavailable` | error | refuse | An unhydrated placeholder or unreadable file: its bytes cannot be captured |
| `entry-too-large` | error | refuse | A file is larger than the destination can store (§4.4) |
| `path-unrepresentable` | error | refuse | A name that cannot be encoded (`encoding`, `control`) or that the destination cannot store or would rewrite (`forbidden-character`, `device-name`, `trailing-dot-or-space`, `too-long`, `normalization`) |
| `destination-collision` | error | refuse | Entries whose collision keys are equal in one folder on a case- or normalisation-insensitive destination (`case`, `normalization`), across the vault, overlay, roots and packages together (`combined-namespace`), or a pair a checkout merged (`merged-on-checkout`) |
| `modes-unverifiable` | warning | report | A tree hash cannot be computed because a regular file's mode is unknown, or the destination cannot record `x` |
| `manifest-invalid` | error | refuse | Bytes that are not a valid `pkf-tree/2` manifest (§3.2); an overlay whose structural ancestor is not a vault directory (`overlay-ancestor`); a stored manifest delta that is malformed or does not reconstruct to its tree ([Storage §3](pkf-0.18-storage.md)) |
| `lfs-pointer` | error | refuse | A Git LFS pointer whose content is not present |
| `external-unavailable` | warning | report; refuse in a complete-reference transfer | A reference the selection cannot satisfy (§2.5) |
| `host-state-excluded` | info | report | Dot entries were found and not selected |
| `host-state-sensitive` | warning | report | A selected host entry (or, when asked, a vault file) matches the credential inspection rule set (§2.4) |
| `host-state-held` | info | hold | An executable host entry was carried but held out of a folder destination until approved (§2.4) |
| `metadata-dropped` | warning | report | Resource forks, extended attributes or ACLs found at capture will not be kept (§§4.1, 5.2) |
| `hardlink-split` | info | report | Hard-linked paths were written as independent files |

Codes this part uses and does not own: `name-unportable` ([Files §14](pkf-0.18-files.md)); `capture-drift`,
`tree-mismatch`, `destination-not-fresh`, `transfer-incomplete` ([Transfer §10](pkf-0.18-transfer.md)).

Vectors: `inventory/tree-example` (§3.6); the `pkf-tree/2` validity cases (unsorted, duplicate, missing parent, entry
below a file, bad length, uppercase hex, uppercase `D` or `F` kind letters, missing final LF); overlay cases (a nested
dot folder with its structural ancestors, an ancestor missing from the vault); mode-evidence cases; the probe outcomes
of §4.4; the inspection rule set's positive and negative cases. All `staged` except `inventory/tree-example`, which
this round reproduced ([Store-SQL §7](pkf-0.18-store-sql.md)).

## 8. Changes from 0.17

This part is new; its rules come from Storage 0.17 §§2–4 and 8. Relative to those sections:

**Changed**
- Storage 0.17 is split; the logical vault, `pkf-tree/2`, the folder encoding and what survives live here (R191, R240).
- The `pkf-tree/2` grammar writes its case-sensitive literals with `%s` (the magic line and the kind letters `d`, `f`,
  `x`); an uppercase kind letter is invalid. The bytes of every valid manifest are unchanged (R241).
- Host state is a defined **overlay** with structural ancestors that must be vault directories, nested dot paths are
  selectable, and the combined destination namespace is checked (`destination-collision`, reason
  `combined-namespace`) (R199; fixes Astra 13b §2.2).
- Reference completeness is separate from local fidelity: `external-unavailable` reports by default and refuses only a
  complete-reference transfer (R199).
- A Git tree and a Git working tree are distinct sources, and a capture says which one it read (R199).
- "Every flushed state of a live note must survive" is withdrawn: a transfer carries one published revision (R199;
  Astra 13b §2.2).
- The refusal set is one table here; Transfer and Core reference it (R241).
- `external-unavailable` moves to this part; the vector `storage/tree-example` is now `inventory/tree-example` (R191).
- The claim `store-folder` belongs to this part (R167, R191).

**New**
- §2.4 presets `vault-only` and `portable-with-settings`; executable host state restored inert (`host-state-held`);
  credential inspection under `pkf-secrets/1` with `host-state-sensitive`; engine-managed credentials never carried
  (R199).
- §2.8 selections (R199).
- §4.1 streaming reads; §4.4 file-size and metadata probes with `entry-too-large` and `metadata-dropped` (R199).
- §6 capture consistency: `transactional`, `filesystem-snapshot`, `controlled-quiescence`, `observed-inventory`; a
  folder fences cooperating writers only (R198; fixes Astra M3).

**Removed**
- The history set as generated host state under `.automerge/` (it is the history package of Transfer §8) (R199, R200).
- Transfer, archives, snapshots, backups, history, fixtures and the store encoding, now in Transfer, Storage and
  Store-SQL (R191).
