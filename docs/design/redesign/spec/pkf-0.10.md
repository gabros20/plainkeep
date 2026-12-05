---
doc: pkf-0.10
title: "PKF 0.10 · Plainkeep Format specification"
kind: spec
status: superseded
superseded_by: pkf-0.11
supersedes: pkf-0.9
date: 2026-11-28
---
# PKF 0.10 · Plainkeep Format specification

**Status:** superseded by [PKF 0.11](pkf-0.11.md) · **Date:** 28 Nov 2026 · **Supersedes:** [PKF 0.9](pkf-0.9.md)

**See also:** [Core r10](../engine/core-r10.md) · [Page 23 · Response to the fifth review](../pages/23-review-response.md) · [Page 24 · Format 0.10](https://claude.ai/artifact/S2JaVxqbJYks19rVGjJohR)

0.10 answers the [fifth review round](../pages/23-review-response.md), in which Sol 6.2 and Fable 5.2 both
judged 0.9 the right foundation, with changes: the rare, hard problems were solved in depth and the daily,
easy ones were not, and the optional machinery read as foundation. 0.10 is **rebuilt, not amended**. The
record model, the header grammar, the canonical form, names and the safe-to-edit rules are unchanged; what
changed is how the parts relate:
- **tiers**: Files (Part I), Types (Part II), Conventions (Part III), Capabilities (Part IV), each depending
  only on the ones before it, with a table of what an ordinary vault uses (below);
- **the life of a record** is one section (§12): create, arrive from an editor, enroll, edit, retype, move,
  retire. A new file from Obsidian or an agent is a record from the start;
- **the file says what it is**: a file is a record when its header has a `type` and an `id`, and nothing
  else decides it: not device state, not history, not whether the contract has arrived yet (§12.1). **Resolution never prefers** one scope over another (§9).
  **A path change is a plan**, not a transition (§20, §27);
- **types are data**: behaviour that was prose about particular types is four contract keys (§19), a
  contract is valid on its own, and the **library** is a catalogue of types installed one at a time, with a
  starter set (§21). `note` absorbs `doc`; `kind_fixed` is gone; nothing is a reserved name;
- **conventions and capabilities are separate**: `knowledge`, `evidence` (split from `knowledge`), `media`,
  `action` and `obsidian` give meaning to content; `replication`, `tables` and transitions change how a
  vault is stored and carried.

Each change cites its decision (R26–R39) on [Page 23](../pages/23-review-response.md) and the test behind it
in `proto/review5/`. §33 lists every change and how a 0.9 vault migrates. MUST, SHOULD and MAY follow
RFC 2119.

Reference implementation and tests:
- `proto/review5/`: round five: `library/` (the catalogue and the contract checks), `files/` (records,
  arrival, naming and resolution), `sync/` (path changes as plans, the write owner, attention counts);
- `proto/review4/files/`: the two Files implementations, the differential corpora and the conformance kit;
- `proto/review4/sync/`, `mutation/`, `transitions/`, `tables/`, `evidence/`; `proto/real/` (the real-world
  test run); `proto/review3/`, `proto/review2/`, `proto/kernel/`, `proto/rust/`, `proto/obsidian/`,
  `proto/sync2/`, `proto/extract/`, `proto/media/`, `proto/storage/`, `proto/pk2/`.

## How this document is built

| Part | What it is | Who needs it |
|---|---|---|
| **I · Files** | The vault, records, the header, names, links, assets, sections, the life of a record, conformance. **Appendix A** is its normative grammar | Every implementation |
| **II · Types** | Contracts, datatypes and the property vocabulary, paths and slugs, packages, behaviour keys, adding and changing a type, the library | Every implementation that validates (the Typed level) |
| **III · Conventions** | `knowledge`, `evidence`, `media`, `action`, `obsidian`: what particular keys and sections mean | Implementations that offer those features |
| **IV · Capabilities** | `replication`, `tables` (with **Appendix B**), transitions: how a vault is stored and carried | Implementations that sync or keep rows |
| **V · Around the format** | Versions, exports and backups, the conformance suite, the changes | Everyone |

A **profile** is one convention or one capability; a vault lists the ones it uses (§4). Types are not
profiles: they live in `types/` and come from the library (§21).

**What an ordinary vault uses.** A person who wants a wiki, a knowledge base, tasks and a journal, in
Obsidian today and in plainkeep's own app later, and an agent that helps, use:

| Uses | Never needs to know about |
|---|---|
| Part I; Part II with the starter set (`note`, `source`, `capture`, `task`, `project`, `entry`, `person`, `hub`); `knowledge`, `action` and `obsidian`; `replication` in carrier mode when it has more than one device | `evidence`, `tables`, managed replication, transitions, the module sandbox, Appendix B |

Everything in the right column is opt-in, and no rule in the left column depends on it.

**What belongs in the format.** The format defines data, its meaning, and the **deterministic functions**
every implementation must compute identically: parsing, the canonical form, hashes, ids, name keys, slugs,
link resolution, section text, the projections, validation, and how replicas' operations combine. Each is
specified by rules **and** by shared test vectors (§32), and the vectors are normative. Anything that depends
on time, state or policy (scheduling, indexing, ranking, gates, retention, what may leave the machine, the
wire protocol's transport, retries) is the engine's ([Core r10](../engine/core-r10.md)).

---

# Part I — PKF Files

## 1. Scope

PKF is an open format for personal and agent-maintained knowledge, work and records: notes, research,
tasks, people, sources, media, drawings, prompts, skills, workflows and data. Records are Markdown files
with a flat header, organised by type into folders and connected by links. (With the `tables` capability,
dense collections may be rows in one SQLite file, §28.)

Goals: readable without tools; parseable without a bespoke SDK; diffable; navigable in Obsidian and any
Markdown editor; operable by an agent with shell tools alone; usable from the first note without knowing
the format; copies that converge.

Non-goals: a fixed taxonomy; a query language of its own; an execution runtime; deciding what is private.

## 2. Terms

| Term | Meaning |
|---|---|
| Vault | A directory tree that conforms to this format |
| Record | One thing: id, type, header and body (§5). A file is a record when its header has a string `type` and a string `id` (§12.1) |
| Candidate | A Markdown file that is not yet a record: new, imported or adopted, without a `type` and an `id` (§12.1) |
| Type | The contract that records of one kind follow; itself a record in `types/` (Part II) |
| Collection | All records of one type, and the folder that holds them |
| Package | A record whose file is the fixed main file of its own folder; it may own parts (§18) |
| Part | A record that belongs to one package and lives in its folder (§18) |
| Asset | A non-Markdown file in the vault (§10) |
| Twin | An asset a record owns, stored beside it under the record's name |
| Slug | A record's name: its file name without `.md` (§8.1) |
| Name scope | Where a name must be unique: the vault, or one folder (§8.2) |
| Section | A heading and its own text, up to the next heading of any level (§11) |
| Plan | A set of changes the engine applies together, previewed and verified (§12; Core r10 §4.4) |
| Profile | One optional rule set: a **convention** (Part III) or a **capability** (Part IV) |
| Library | The catalogue of types a vault installs from (§21) |
| Context | Where a copy of the vault lives: its worktree folder and, in a git repository, its branch (§3.2) |

Terms of the capabilities (member, operation, epoch, encoding, transition) are defined in Part IV.

## 3. Vault layout

```
Home.md           the top hub; the only file at the root                always a file
types/            one contract per type (§15)                           always files
<collection>/     records of a type stored as files, and every type's twins
attachments/      assets no record owns (§10)
plainkeep/        the format's shared files: every copy has the same ones (§3.1)
.plainkeep/       this device's files, here or outside the vault: never synced (§3.2)
```

### 3.1 `plainkeep/`: shared by every copy

```
plainkeep/
  vault.md          the manifest (§4)                                  always a file
  modules/          one record per module the vault requests (§13.4)
  members/          one record per member of the vault (§27.1)
  transitions/      one record per transition, with the transitions capability (§29)
  log/<member-id>/  each member's operation log, with replication (§27.2)
```

- **Rule: every file that the format or an engine produces or uses for the vault, and that every
  copy of the vault must have, lives under `plainkeep/`.** Later versions add subfolders here;
  nothing of theirs is placed at the root.
- `plainkeep/` is an ordinary, visible folder, so every file-sync service carries it, Obsidian Sync
  included. Obsidian Sync never syncs a folder whose name starts with a dot (except Obsidian's own
  configuration folder), which is why shared files cannot be hidden in a dot-folder.
- **Under `plainkeep/`, exactly these are records:** `vault.md`, `modules/*.md`, `members/*.md` and
  `transitions/*.md`. `log/` holds operation segments, which are not records. Nothing else may be
  placed under `plainkeep/` by a module: module state that every copy needs is records in a
  collection of the module's own type, or operations in the log.
- 0.6's `ledger/`, `sync/` and `open/` folders are gone: deletions and row changes are operations
  in the log (§27), and rows are no longer checked out as files (§28).
- An Obsidian plugin MAY hide `plainkeep/` from the file explorer, as a reversible preference.
  Without one, Obsidian lists it among the other folders by name.

### 3.2 `.plainkeep/`: this device only

```
.plainkeep/
  vault.sqlite      records of every type stored as table (§28), if any
  engine/           engine state, one folder per context: index, journals, custody, caches
```

- **Rule: every file that the format or an engine produces or uses only on this device is device
  state.** It is never replicated as files.
- **It is not a cache.** On a device with table collections, `vault.sqlite` holds those records. A copy
  builds it from the other copies' operations (§27), never by copying the file.
- **Where device state lives depends on who replicates or cleans the vault folder.** It lives inside the
  vault, in `.plainkeep/`, only when every service that replicates the folder is **positively known to
  exclude it**, and no tool that routinely cleans the folder removes it:
  - Obsidian Sync, which never syncs dot-folders;
  - Syncthing, with a `.stignore` line the engine can evaluate;
  - Dropbox, with the `com.dropbox.ignored` (or File Provider `com.apple.fileprovider.ignore#P`)
    attribute set on the folder.

  **In a git checkout**, device state lives in the per-worktree git directory, `<git-dir>/plainkeep/`
  (`git rev-parse --git-dir`; in a linked worktree `.git` is a file that names it), or outside the vault,
  never in the worktree: `git clean -x` and `-X` delete ignored files, `.plainkeep/` among them, without
  any sign.

  **On iCloud Drive**, device state always lives outside the vault. iCloud uploads dot-folders, and its
  exclusions (a `.nosync` name, the `com.apple.fileprovider.ignore#P` attribute) work only if they exist
  before the folder's first upload: excluding a folder that was already uploaded deletes it from the
  server, and so from every other device (3 of 3 in the test). A fixed name cannot carry `.nosync`, and
  any tool that copies without attributes loses the other.

  **Outside the vault** means a folder no service replicates (on macOS
  `~/Library/Application Support/plainkeep/`, on iOS the app's Application Support, excluded from
  backup) on **the vault's volume** (custody exchanges fail across volumes), keyed by the vault id, the
  context id and a local key.
- **Whether a folder is replicated is asked of the system, never guessed from its path.** On macOS a vault
  root whose `NSURLIsUbiquitousItemKey` is true, or that resolves under `~/Library/Mobile Documents` or
  `~/Library/CloudStorage`, is replicated by iCloud or a cloud provider; `~/Desktop` and `~/Documents` are
  replicated only when iCloud's Desktop & Documents setting says so. Only when the system cannot be asked
  does the path decide, and then it decides "outside". (On the test Mac, `~/Documents` was not synced,
  which the 0.8 detector, reading the path, could not tell.)
- **No database file ever lives in a replicated folder.** Measured on iCloud: `-wal` and `-shm` were
  uploaded as separate files, the `-wal` as snapshots taken in the middle of an append, and a hot
  rollback journal reached the server while its transaction was open. The database uses WAL everywhere.
- **No engine state on FAT32 or exFAT.** Under simulated power loss both lost acknowledged data in every
  variant (§27.7); a vault on such a volume keeps its device state elsewhere and promises *written*.
- **State is keyed by context.** A context is a worktree and, in a git repository, its branch. The
  **portable context id** is stored where no carrier carries it and no cleaner removes it:
  - for a branch, in the repository's config as `branch.<name>.plainkeepContext`: git moves it with
    `git branch -m`, does not copy it on `checkout -b`, and never pushes or clones it; an id found under
    two branch names (as `git branch -c` makes) stays with the older branch and is minted anew for the
    other;
  - for a detached HEAD, in `<git-dir>/plainkeep-context`, except during a rebase, whose context is the
    branch being rebased (`rebase-merge/head-name` or `rebase-apply/head-name`);
  - never in git's common directory, which every worktree shares;
  - outside git, in `context-id` beside the device state.

  The **local lock key** is the machine id plus the worktree path, because two machines can share a home
  path. Switching branch switches context and a branch rename does not; the engine never reads one
  context's state as another's, and a branch switch is never a batch of deletions.
- A copy of device state made by another member (copied by a service, or restored from a backup) is
  never opened. A machine-local marker kept outside the vault records the last counter this member used,
  so a restored state is caught before it reuses one (§27.2).
- Obsidian neither shows nor indexes dot-folders, and Obsidian Sync never syncs them.

### 3.3 What the tree contains

- **Reserved at the root:** the file `Home.md` and the folders `types/`, `attachments/`, `plainkeep/`
  and `.plainkeep/`. None of these folders is ever a collection. The name `plainkeep` is reserved only
  as a root folder: a record MAY have the slug `plainkeep`.
- **Dot names are reserved.** Files and folders whose names start with a dot are never records, assets or
  slugs. This covers the `._<name>` companions macOS writes on FAT and exFAT volumes, which every reader
  and every inventory MUST ignore.
- **Discovery never follows** a symbolic link, a Windows reparse point, or a mount point onto another
  volume; each is listed and reported, and nothing is read through it (Appendix A L7).
- File and folder names are compared after Unicode NFC normalisation, and writers MUST write NFC names.
- **What a Markdown file is** (a record, unmanaged, or a candidate) is read from its bytes alone, and
  where a record sits (managed in a collection, kept under an `adopted` glob, or misplaced) is a second
  fact: §12.1. A path matched by both glob lists goes to the pattern with more leading literal components;
  on a tie, `unmanaged` wins, because it is the state that never writes (Appendix A A2).
- A collection folder MAY be divided into subfolders only as its type's `path` template says (§17).
- A reader MUST be able to find every type and every hub before opening any database: the manifest,
  Home, types and hubs are always files.
- **Finding a vault:** a folder is a PKF vault when `plainkeep/vault.md` exists and its header has
  `type: vault`.

## 4. The manifest: `plainkeep/vault.md`

```yaml
---
type: vault
id: pk_9f2c41aa07d3e5b1c2d4
title: Tamas's vault
format: "0.10"
profiles: [knowledge@0.10, action@0.10, obsidian@0.10, replication@0.10]
inbox: notes
files_sync: carrier
adopted: ["projects/legacy-wiki/**"]
unmanaged: [README.md, AGENTS.md, CLAUDE.md, GEMINI.md, CONTRIBUTING.md, CHANGELOG.md, LICENSE.md, templates]
owner: human:tamas
timezone: Europe/Budapest
language: en
---
What this vault is for, in a few sentences, for any reader or agent.
```

It is a record, so it is parsed, hashed and merged like any other. It is Markdown rather than JSON or
YAML for that reason, and because Obsidian Sync carries Markdown by default.

`format` and `id` are REQUIRED. The other keys:
- `profiles`: each convention and capability the vault uses, with its version (`knowledge@0.10`). A bare
  name means the version of `format`. Types are not listed: they are the contracts in `types/` (§21).
- `inbox`: the collection a new file at the root, or in the host's new-note folder, goes to (§12.4).
  Default `notes`.
- `epoch`: the vault's transition counter, with the `tables` capability or transitions (§29). Default 1.
- `files_sync`: who carries file records between copies (§27.3): `carrier` when a file-sync service
  (Obsidian Sync, iCloud, Syncthing, Dropbox, git) carries the vault, `plainkeep` when only the
  engine does. Default `carrier`.
- `adopted` and `unmanaged`: globs (§3.3).
- `retire_after`: days after which a member that has not been heard from may be retired (§27.1).
  Default 90.
- `owner`, `timezone` (what "today" means for journal entries, due dates, freshness and schedules),
  `language`.

**Write fence.** An implementation MUST NOT write to a vault whose `format` it does not support, or that
lists a **capability** it does not implement (`replication`, `tables`); it opens such a vault read-only and
says why. A **convention** it does not implement fences only the records whose contract's `uses` names it:
everything else stays writable (0.9 fenced the whole vault for any profile). During a transition that
changes the format, `format` is `migrating`, which every implementation treats as unsupported for writing
(§29). A reader that does not implement a listed profile MUST still read the vault under Parts I and II and
SHOULD say which profiles it ignores.

## 5. The record model

A record is an **id**, a **type**, a **header** and a **body**.

- **Header**: an ordered map from keys to values. Keys match `[A-Za-z_][A-Za-z0-9_-]*`, are
  case-sensitive, and appear once.
- **Values**: string, number, boolean, null, or a list of strings, numbers and booleans (no
  nulls, no nested lists, no maps).
- **Numbers** are exact decimals: `-?(0|[1-9][0-9]*)(\.[0-9]+)?`, any number of digits. An
  implementation MUST NOT pass a number through binary floating point. `1290.50` and `1290.5` are
  the same number; `9007199254740992` and `9007199254740993` are different numbers.
- **Portable numbers.** A number is *portable* when its integer part is at most 2^53 − 1 in absolute
  value and it has at most 15 significant digits. Writers MUST write a non-portable numeric value as
  a quoted string (`n: "12345678901234567890"`); a `number` property accepts such a string (§16).
  The reason was observed in Obsidian 1.14:
  - every Obsidian write passes the whole header through JavaScript numbers, including a Properties
    edit, a Bases edit, and renaming a file that the record links to;
  - `12345678901234567890` became `12345678901234567000` in records the user never opened;
  - Bases also sorts such numbers wrongly.
- **Dates and datetimes are strings** whose text has the form `YYYY-MM-DD` or RFC 3339
  `YYYY-MM-DDTHH:MM[:SS[.fff]][Z|±HH:MM]`. A contract's `date` and `datetime` datatypes validate
  the form; the value stays a string.
- **Body**: Markdown text (CommonMark plus wikilinks, embeds and block anchors, §8).

Core properties, valid on every record:

| Key | Required | Meaning |
|---|---|---|
| `type` | yes | Names a contract in `types/` |
| `id` | yes | Stable identifier, unique across every copy, never reused, never changed. Recommended form `pk_` + 20 lowercase hex or base32 characters |
| `title` | no | Display name; defaults to the first `# ` heading, then the slug |
| `kind` | no | A subtype the contract allows |
| `status` | no | A lifecycle state the contract allows |
| `created`, `updated` | recommended / no | Dates |
| `aliases` | no | Former slugs and other names (§12.8) |
| `tags` | no | Free facets |
| `description` | no | One sentence |
| `author` | no | An actor (§13) |
| `external_ids` | no | `system:id` strings identifying this record in other systems (§13.2) |
| `derived_from`, `generated_by` | written by the kernel | Provenance of a generated record (§13.1) |

Unknown keys MUST be preserved by every writer and MUST NOT make a record invalid.

## 6. The Markdown encoding

A record stored as a file is UTF-8 text: a header between two lines that are exactly `---`, then the
body. **Appendix A, part H, is the normative grammar of the header**: bytes, lines and delimiters, a
closed error precedence, line classification, the six value forms, scalars, flow lists, the value model
and a closed set of 18 error codes. This section explains it.

### 6.1 The header

- The header grammar is **PKF's own**. It reads like YAML and canonical output is valid YAML 1.1 and 1.2,
  but it is not a subset of YAML: a bare wikilink (`source: [[x]]`) is a string, which no YAML reader
  would produce.
- A header line is blank, a comment (`#` after optional spaces), a list item (`- value`, at any
  indentation, including column 0 as PyYAML writes it) or a key line (`key: value`). Anything else is an
  error, and a reader MUST NOT guess at an erroneous record: it reports the error code and line and
  leaves the bytes alone.
- **A value takes one of six forms**, decided by its first character: empty (null, or a block list that
  follows), double-quoted (JSON string syntax), single-quoted, a bare wikilink, a flow list `[a, b]`, or
  plain text. Plain text is typed: `null`, `true`, `false` in three spellings each, and exact decimal
  numbers (`-?(0|[1-9][0-9]*)(\.[0-9]+)?`). Everything else is a string, so `yes`, `1e3`, `0x1F` and
  `1_000` are strings.
- **Whitespace is space and tab only, digits are ASCII, and there are no regular-expression classes**: no
  result depends on a Unicode version or a regex flavour. The Python and JavaScript codecs disagreed on
  9,137 of 146,885 documents in 0.4 until these rules were fixed.
- Comments end a plain value only after whitespace (`a#b` is a string, `a #b` is `a`). Inside a flow
  list, a comment is an error (`comment-in-flow-list`), and an item starting with `#` is an error.
- **Headers written by Obsidian** (flow lists turned into block lists, quotes changed, `12.50` written as
  `12.5`, comments dropped) all parse, and formatting-only rewrites keep the content hash (§7).

### 6.2 Body

Everything after the closing `---` line: **CommonMark 0.31.2**, plus wikilinks, embeds and block anchors
(§9, §11), parsed as Appendix A L1 says. A byte-order mark and CRLF line endings are accepted, and a
lone CR is a line ending, as in CommonMark.

**Fenced and indented code, code spans, autolinks and raw HTML are opaque.** Inside them, nothing
counts: headings do not start sections, ` ^id` endings are not anchors, `[[...]]` is not a link, and
`## Name` does not end a sealed section. Extracted text goes inside a fence (§24), so OCR text that
contains `# ` or `^t0001` cannot create phantom headings or anchors.

## 7. Canonical form, content hash, revision

Every implementation produces the same bytes for the same record (Appendix A, part C). The canonical form
depends only on the record, **never on its type contract**, so editing a contract never changes a hash.

1. UTF-8, no byte-order mark, LF line endings.
2. `---`, then one line per key, then `---`.
3. **Key order**: `type`, `id`, `title`, `kind`, `status` (those present), then every other key in
   ascending code-point order.
4. **Values**: null as `key:`; `true` and `false`; numbers in shortest exact form; lists as flow lists
   `[a, b]`, `[]` when empty; a string **bare** when the lexical rule BARE holds, otherwise in JSON double
   quotes with minimal escaping.
   - **BARE is purely lexical** (Appendix A C2): the string is not empty; it has no control, line or
     paragraph separators and no byte-order marks; it does not start or end with any of 16 listed space
     characters; and either it is a date or a datetime, or it contains none of
     `` : # [ ] { } , & * ! | > ' " % @ ` ``, does not start with a digit or one of `- ? + . ~`, and is
     not, ignoring ASCII case, one of `true false yes no on off y n null = <<`. 0.7 asked instead what "a
     YAML 1.1 or 1.2 reader would type", and wrote 8 values bare that YAML 1.1 misreads (`1_000`,
     `0b101`, `+0x1F`, `=`, `<<`, U+2028 among them); the lexical rule gave 0 misreads against both YAML
     versions on 200,000 random strings.
5. **Body**: every CR LF and every lone CR becomes LF; blank lines are removed at both ends; a non-empty
   body is preceded by one blank line and ends with exactly one LF; everything else is kept byte for
   byte, with no Unicode normalisation. 0.7 kept a lone CR, so a body ending in one was not a fixed point.

- **Content hash**: lowercase hex SHA-256 of the canonical form.
- **Revision**: SHA-256 of the NFC slug **as written**, a LF, and the content hash. The slug is not case
  folded: renaming `Alpha` to `alpha` is a new revision in both encodings. In 0.7 the Files codec
  lowercased the slug and the table store did not, so the same record had two revisions.

Writers MUST write canonical form. Readers MUST accept any valid form (§6.1). Other writers produce
non-canonical bytes, and Obsidian does on every save: an engine MUST treat "same content hash, different
bytes" as no change, and MUST NOT rewrite a file only to restore canonical bytes.

## 8. Names

### 8.1 Slugs

A slug is a record's name. It is 1 to 200 UTF-8 bytes in NFC, made of:
- letters, combining marks and decimal digits of any script (Unicode general categories L, Mn, Mc
  and Nd), the first character a letter or a digit;
- hyphens, never two in a row and never at the start or end;
- the joiners U+200C and U+200D, only between two letters or marks, which Persian and Indic writing
  need; and the separators U+00B7 and U+30FB (`メモ・ノート`);
- optionally one dotted suffix that its type lists (`system-sketch.excalidraw`).

**Every character rule and the case folding come from one pinned table, Unicode 15.0**, shipped in
the conformance suite. Validity never depends on the platform's Unicode version: a runtime with
Unicode 16.0 tables would otherwise accept letters that 15.0 does not have. Writers SHOULD lowercase
letters in scripts that have case.

These are invalid on every platform, because some file system rejects them:
- the Windows device names `con`, `prn`, `aux`, `nul`, `com0`–`com9`, `lpt0`–`lpt9`, and `com¹`,
  `com²`, `com³`, `lpt¹`, `lpt²`, `lpt³`, in any case and with or without a suffix;
- a trailing dot or space;
- the characters `< > : " / \ | ? *` and control characters.

**Adopted files keep their names.** In an adopted scope a file name need only obey the character rules
above (no device name, no trailing dot or space, none of `< > : " / \ | ? *`); a name that is not a slug
is reported once, as `adopted-name`, and never renamed (0.9 made such a file a Files fault while §8.2
forbade renaming it). New names, from the engine or an arrival, are always slugs (§12, §17).

Conflict copies are named `<slug>--conflict-<sid>` (§27.6). The double hyphen keeps them outside the
slug grammar.

### 8.2 Name scopes and the name registry

**A name key** is the NFC form of a name under Unicode full case folding with the pinned 15.0 table.
`Äpfel` and `äpfel` have one key, as they are one file on a macOS disk; so do `straße` and `strasse`.
Implementations SHOULD also warn when two names are confusable under the Unicode security skeleton
(UTS #39).

**A name scope** is where a key must be unique:
- `names: vault` (the default): unique across the whole vault, in both encodings;
- `names: folder`: unique within the record's folder. The scope key is the folder path with every
  component name-keyed;
- parts of a package are scoped to the package folder (§18); adopted records to their folder
  (§12.1).

**One registry holds every name**: record slugs in both encodings, aliases, and assets (§10). A name
is taken when its key is taken in its scope, by any of them. The full path is unique too: two scopes
can never both claim `docs/api/index.md`.

- **No name is reserved by a type**: `types/` is folder-scoped (§15), and a collection's hub is an ordinary
  hub. The slug `vault` belongs to the manifest. (0.9 reserved every type and collection name.)
- **An alias reserves its key** while any link uses it. In a replicated vault an alias is released
  only when no link uses it and a checkpoint covering that state is in a durable peer's custody
  (§27.7).
- Two adopted files whose names share a key (`notes.md` and `Notes.md`, brought from a
  case-sensitive disk) are reported for review, and links to that name are `ambiguous`. The engine
  never renames an adopted file.

## 9. Links

| Form | Target |
|---|---|
| `[[slug]]`, `[[slug\|label]]` | A record by name (§8.2) |
| `[[folder/slug]]` | A record by a path suffix: required for folder-scoped records and package parts |
| `[[/full/path]]`, `[[./x]]`, `[[../x]]` | A record by a root-anchored or source-relative path |
| `[[slug#Heading]]`, `[[slug#A#B]]`, `[[slug#^id]]` | A section (§11), a nested heading, or a block |
| `[[folder/MAIN]]` | The main file of a package; `[[folder]]` from inside the package |
| `[[name.ext]]`, `![[folder/name.ext]]` | An asset (§10), linked or embedded |
| `[text](note.md)`, `[text](../dir/note%20one.md)`, `[text][ref]` | A record by a Markdown link: inline or reference-style, percent-decoded |

**Where links are** is defined on the parsed document (Appendix A L1): header values that are exactly a
wikilink, then body occurrences in document order: wikilinks, embeds, and Markdown inline and reference
links and images. Text in code, autolinks and raw HTML is never a link. A wikilink is never split by
percent-decoding or escapes, except that `[[a\|b]]` (Obsidian's table-cell escape) is the link `a` with
the label `b`. Reference labels are matched with the pinned case fold, not with a library's own: a widely
used Markdown library matched `ı` with `I`.

**Resolution** gives exactly one of three results, defined by Appendix A L4–L6:
- **a target**, when the link names exactly one record or asset;
- **`ambiguous`**, with the candidates, when it names more than one. An implementation MUST NOT pick
  one. A path suffix has no precedence over a full path: 0.7's prototype silently retargeted
  `[[api/index]]` when a full-path match appeared;
- **`missing`**, with a reason: `no-such-name`, `needs-path` (the only candidates are folder-scoped, and
  a bare link never resolves to one), `no-such-path`, `bad-path`, `outside-vault`, `bad-encoding`,
  `not-a-file`, `symlink` or `other-volume`.

**Resolution never prefers.** A bare name's candidates are **every registry entry** whose name key matches
(records, aliases, adopted files not yet records, assets) **in a scope the link can see**: the vault scope,
and the linking record's own folder scope when it has one (an adopted folder, a package). One distinct
target is resolved; more than one is `ambiguous`; none in a visible scope but some folder-scoped elsewhere is
`missing needs-path`. No scope has precedence over another, just as no path suffix has over a full path.
(0.9 looked in the linking record's own folder scope first, so discovering `legacy/setup.md` silently
switched `[[setup]]` in `legacy/guide.md` away from `notes/setup.md`; round five, R28.) Warnings
(`stale-link`, `not-enrolled`, `unmanaged-target`, `query-ignored`, `spelling-differs`) never change the
result; `shadows-folder-scoped` is gone. A Markdown path that matches only by case is resolved with the
warning `spelling-differs`, because it breaks on a case-sensitive host such as GitHub. Where Obsidian would
show a different file, the `obsidian` convention (§26) reports it; the PKF result is what conformance is
judged on, and what the engine's graph uses.

**Bindings.** An engine keeps, in its index, the target id each link last resolved to. When a change makes
a link that resolved become `ambiguous` or reach another record, it reports **`became-ambiguous`** or
**`retargeted`** once, with the old target and a repair: the link's path form, or for a record renamed
outside the engine, its new name. A plan that would cause this itself rewrites the link in the same plan
(§12.6). **The forms the engine writes**: a bare name within one scope, the shortest unambiguous path form
across scopes, and `[[/root/path]]` when even that is ambiguous.

**Unresolved is normal.** A body link to a page not yet written is `missing no-such-name`, reported as the
diagnostic `unresolved`, as Obsidian shows it; a typed relation must resolve (§14, §16).

A link to a missing heading or block still links the record, reported as `broken-heading`,
`broken-anchor` or `ambiguous-heading`. A link in the body is a mention; a link-valued property is a typed
relation, stored on one side only. A header value written as a Markdown link (`up: "[b](b.md)"`) is not a
relation, and is reported as such rather than dropped.

## 10. Assets

An asset is a non-Markdown file inside the vault. Assets are not records.

- **Asset names are in the name registry** (§8.2). A twin shares its owner's scope: twins of a
  folder-scoped record or of a package part are scoped to that folder, so `api/index.png` and
  `infra/index.png` coexist, and links to them carry the path. Twins of a vault-scoped record share
  the vault scope with unowned assets, so `notes/index.png` and `attachments/index.png` collide.
- **Twins.** An asset a record owns sits next to the record's path, named `<slug>.<ext>` or
  `<slug>-<n>.<ext>`. It stays there whichever encoding the record uses. Renaming the record renames
  its twins and rewrites every link to them. Unowned assets live in `attachments/`.
- **Properties**: `file` (datatype `file`, the record's main asset), `media_type` (IANA), `bytes`.
- **Files whose links a vault understands** (JSON Canvas, Excalidraw) are the `media` convention's (§24).
  Under Part I alone they are opaque assets.

## 11. Sections, anchors and projections

Citations, reviews and seals all depend on "the text of a section", and in 0.7 they used three
different spans without saying so. 0.8 names one function and three projections.

**Headings.** A heading is an ATX heading (`#` to `######`, a space, the text, an optional closing run
of `#`), indented by at most three spaces, outside code. Setext headings, lines in block quotes or list
items, and lines indented by four spaces or a tab are **not** headings. Writers of PKF records write ATX
headings.

**Own text** of a section: the lines after its heading up to the next heading of any level, so a
parent's own text excludes its children. Then:
1. block anchors are removed: a trailing ` ^id` outside code is dropped, and a line that is only `^id`
   is dropped. **Anchors are identity, not text**: without this, Obsidian adding a block link to a line
   changed every citation of its section;
2. NFC; CRLF and lone CR as LF; trailing spaces and tabs removed from each line (so two trailing spaces,
   a CommonMark hard break, do not count; a backslash break is text and does);
3. runs of empty lines outside code collapse to one; leading and trailing empty lines are removed.

**The three projections**, each defined once:

| Projection | Span | Used by |
|---|---|---|
| **Selector** | the own text of one section, hashed (first 16 hex characters of SHA-256) | citations (§22) |
| **Seal** | each sealed section's whole **subtree** (its own text and all its child sections), normalised as own text | the `media` convention's seal (§24) |
| **Review** (`vp2`) | the canonical record, with the lines of append-only sections removed **line by line** where they match the profile's line grammar; any other content under those headings is reviewed | review attestations, `evidence` (§23) |

**Heading matching** for `[[slug#Heading]]` and nested paths: NFC, runs of whitespace collapsed,
trimmed, the pinned case fold. Nested paths name ancestors in order, not necessarily contiguous
(Appendix A L6). Two headings that match one link are resolved by selector when the link carries one,
and are `ambiguous-heading` otherwise.

**Chunks** for retrieval are derived by engines from the same spans (one per section, plus text before
the first heading); they are an index, not part of a record, and token estimates live only there.

## 12. The life of a record

Every step from a new file to a retired record, in one place. Each step is a **plan** (Core r10 §4.4):
previewed, applied through custody, verified by re-reading, and reported. The tests are in
`proto/review5/files/` and `proto/review5/library/`; F1–F16 and L1–L3 name the amendments the tests made.

### 12.1 What a file is

**The file says what it is.** A Markdown file outside dot-folders and `plainkeep/` is:
- **a record** when no winning `unmanaged` glob covers it (Appendix A A2) and its header parses and has a
  string `type` and a string `id`. Nothing else decides it: not device state, not history, and not whether
  the type has a contract. A record whose type has no contract is `type-absent`, a Typed fault (§14), so
  deleting `types/meeting.md` in Finder, or a sync that delivers `types/` last, never de-records a meeting
  (F1). Every copy of the vault, and a fresh clone with no device state, agrees;
- **unmanaged** when a winning `unmanaged` glob covers it: never validated, indexed as a record or
  rewritten; reachable only by root-anchored and Markdown links;
- **a candidate** otherwise: a file that is not yet a record. A candidate is either an **arrival** (§12.4),
  which the engine enrolls, or waits as an attention item for an explicit, previewed enrollment (§12.5).

**Placement** is a second, separate fact. A record in a collection folder is **managed**: its type's rules
place, name and move it (§17). A record under an `adopted` glob is **kept**: it is never moved or renamed by
placement rules, and its names are scoped to its folder (§8.2). A record elsewhere is **misplaced**, reported
with a proposal to move it, and nothing moves by itself.

**Duplicate ids.** Two files with one id (a Finder copy, a template carrying an id) are one `duplicate-id`
group. The proposed **keeper** is the file at its computed path, then the one with the earliest `created`,
then the smallest path by code point, so every copy proposes the same keeper (F2). Every other file gets a
new id when a person confirms; nothing changes before.

**A collection folder is claimed only by an active contract.** A contract claims its folder when its header
says `status: active`, which the engine writes once the folder holds nothing but the type's records (after a
batch enrollment, if needed). A contract without it is a **draft**: it validates records of its type and
claims no folder (F3). The activation preview also lists every record outside the folder whose header names
the type: they are validated by it from activation on (F12).

### 12.2 First run

`init` writes `plainkeep/vault.md`, `Home.md`, the starter set into `types/` (all `status: active`, over empty
folders), and the `unmanaged` list above. With the `obsidian` profile, and with the person's consent, it sets
Obsidian's new-note location to the inbox folder and turns its inline title off, so a page's title is its `# `
heading and its file name is its slug.

### 12.3 Create

Through the engine (a command, the plugin, an agent through MCP): **type, title and body in; id, slug and
path out.**
- the id is random (§13.2), except for a type named by `{period}`, whose id is derived from the period, so two
  copies that each create today's entry create one record (L3);
- the slug comes from the contract's `slug` template and the fold (§17);
- **a name the engine chooses is free only when no registry entry in a scope that could see it holds its
  key**: for a vault-scope name, no scope at all; for a folder-scope name, neither its folder nor the vault.
  Otherwise the smallest free `-2`, `-3`… is appended; the title is unchanged (F15: without it, naming a new
  note `ideas` made an adopted wiki's own `[[ideas]]` ambiguous);
- the body is the contract's `## Template`; required properties without a value are asked for.

### 12.4 Arrive

A file an editor or an agent writes without the engine **arrives**: it becomes a record by one engine plan,
with no question asked, when it is, from its bytes alone:
- a `.md` file with no `id`, not a record and not unmanaged, located **directly in an active collection
  folder** (or in a folder its path template makes): it is enrolled with that collection's type. Because a
  contract only becomes active over a folder holding nothing but its own records (§12.1), every id-less file
  there arrived after activation; no device has to remember what it saw;
- or **at the root, or in the host's new-note folder** when that is set to a folder: it is enrolled with the
  type of the manifest's `inbox` collection (default `notes/`) and moved there (F9).

Anything else stays where it is, as an attention item whose default is a previewed enrollment: an id-less
file in a folder the person made outside collections (`stray-new`), or in a collection subfolder the path
template never makes (`import-subfolder`). With Obsidian's "same folder as current file", new files anywhere
are `stray-new`. A file moved into a collection folder is an arrival exactly like one created there.

**Events decide when, never what.** One device's watcher may hold an arrival back: an empty file is never
enrolled, a file changed within the settle interval (2 s) is `settling`, a file open in the host's editor
with a placeholder name waits until it is named or closed, and more than 3 arrivals into one folder within
5 s, or on a cold scan, are a **burst**: an import, offered as one previewed batch enrollment (§12.5).

**What enrollment writes.** `type` and `id` are added to the header (a file with no header gets one);
`created` when the type's path needs it; every other byte is kept. **An arrival's id is derived from its
bytes**: `pk_` plus the first 20 lowercase base32 characters of SHA-256(`"pkf-arrival/1"` 0x00 vault id
0x00 path 0x00 bytes 0x00 *n*), with *n* the smallest number from 0 that gives an id no record has. Two
devices that enroll the same synced arrival write identical bytes instead of a conflict (F4).

**Its title** is the `title` key, else the first `# ` heading, else the file name unless it is an editor
placeholder (`Untitled`, `Untitled N`, and the forms the host reports), else the first non-empty line
without list, quote or heading markers. When the title came from the file name and the file is renamed,
`title` is written (F7: Obsidian's inline title is the file name, so typing "Kitchen plan" there must not be
lost).

**Its name.** An arrival keeps its file name only when the name is already its own fold (§17) and free in its
target scope; otherwise it is named from its title by the rules of §12.3: `Untitled 3.md` titled "Buy milk
and eggs" becomes `notes/buy-milk-and-eggs.md`, and `Kitchen-Plan.md` beside an existing `kitchen-plan.md`
becomes `kitchen-plan-2.md` (F10). **When an arrival is renamed**, its former name, unless a placeholder,
becomes an alias, and every wikilink that names it is rewritten in the same plan to the new name with the
former text as its label (`[[kitchen-plan|Kitchen plan]]`), in path form when the source is in another scope.
A file where the same text also appears outside a link (in code) is not rewritten; the alias carries it (F11:
in Obsidian's ordinary flow a link `[[Kitchen plan]]` is written first and clicking it creates the file).

**Files plugins write.** A file whose name ends in a dotted suffix that a contract or the host lists
(`.excalidraw.md`), or whose header has a host plugin's marker key (`excalidraw-plugin`, `kanban-plugin`),
arrives only as the type that lists the suffix, titled by its file name; with no such type it is not an
arrival (F8).

**What `init` leaves alone.** `init` writes `unmanaged: [README.md, AGENTS.md, CLAUDE.md, GEMINI.md,
CONTRIBUTING.md, CHANGELOG.md, LICENSE.md]`, so a repository's convention files are never filed as notes (F5),
and with the `obsidian` profile it adds the host's template folder (F14, §26).

### 12.5 Enroll a batch

Files that were **not** new (an imported folder, an adopted glob, a burst, a `stray-new` or `import-subfolder`
item) become records through one explicit, previewed **batch enrollment**:
- the preview is pure: no byte, mtime or index change. It returns, per file, the header it would get, the
  name and path it would have, the diagnostics, and a token (the SHA-256 of the file's bytes);
- enrolling refuses a file whose bytes changed since the preview (`stale-preview`);
- a file that already has an `id` keeps it when no record has it (a taken id needs an explicit new id), and a
  file with an id and no `type` is enrolled by writing `type`;
- adopted files keep their names and places; files for a collection are placed and named as arrivals are.

### 12.6 Edit

An edit is a plan of `put` steps, from the engine, or an observation of bytes another editor wrote (§14,
"safe to edit anywhere"). Validation runs on what the plan changes (§14): **a plan is refused only for a
fault it introduces** on a record it writes, or on a typed relation of any other record (deleting a hub that
another record relates to by `up:` is refused). A body link of another record that the plan would make
ambiguous or point elsewhere is rewritten, in the same plan and shown in its preview, to the path form of its
old target. Faults present before the plan never refuse it (F13). A body link to a page not yet written is a
diagnostic, `unresolved`.

### 12.7 Retype

`retype(id, type)` is one plan: the record is validated against the new contract; its id, slug and every key
the new contract does not forbid are kept; a kind or status the new type does not allow is dropped (shown in
the preview), and the new type's first status is proposed; a kind the new type requires is asked for; the
record is moved when placed. Turning a capture into a note, a note into a decision, or a source of kind `pdf`
into `paper` (an edit, not a retype, since the kind changes no path) are ordinary acts. **A record in a frozen
status cannot be retyped** (§19, L1).

### 12.8 Rename, move and links that follow

- A rename keeps `id`, adds the former name to `aliases`, moves the record's twins with it (§10), and
  rewrites every link to it in Markdown bodies and headers. **A rewrite is held by id**: it means "every
  link that reaches this id names it", and the engine renders it before the change is acknowledged and
  verifies it afterwards by re-reading the files (Core r10 §4.4). Rewriting links inside `.base` files,
  Excalidraw text elements and canvases is the duty of the `obsidian` and `media` conventions.
- Aliases are a fallback for links from outside the vault. The engine resolves `[[old-slug]]` through an
  alias and reports it as `stale-link`.
- **Renaming a heading rewrites links to it**, including citations (§22).
- **A record that other records cite, or link by relation, is not deleted.** It is superseded or
  archived, so no link ever comes to point at a different record.
- When two copies each created a record with the same name in the same scope (§27), links to that name
  are `ambiguous` until one is renamed.

**A path change of many records** (a collection renamed, a path template changed, two types merged) is one
plan of verified moves (§20). Copies follow by id; an edit an offline copy saved at a former path is
reconciled by id (§27.8).

### 12.9 Supersede, archive, delete

- **Supersede**: `status: superseded` and `superseded_by`, where the type has them; the record is kept.
- **Archive**: a status the contract lists (`archived`, `dropped`, `snapshot`); nothing moves.
- **Delete**: only a record that nothing cites and no typed relation reaches. A deletion through the engine
  is replicated as intent (§27); a file that disappears is an observation, never a deletion by itself (§27.4).

## 13. Provenance and identity

### 13.1 Actors and provenance

An actor is `human:<id>`, `agent:<name>` (e.g. `agent:claude-fable-5.2`) or `process:<id>`. `author`
names who wrote a record. An actor is **attribution, not authentication**: until membership carries
authenticated keys (§27.1), anyone who can write the vault can write any actor's name.

**Generated records carry their provenance.** A record written by a module carries
`generated_by: <module>@<version>` and `derived_from: [<id>, …]`, the records the module read to produce
it. These keys are written by the kernel, never by the module. A generated record without `derived_from`
cannot be traced, and engines treat it as derived from everything its module could read.

### 13.2 External and derived ids

`external_ids: ["gmail:18c2f…", "x:1795…"]`. Within one vault, a `system:id` pair belongs to at most one
record.

**A record created from an external object has a deterministic id** (Appendix A C5):

```
pk_ + first 20 characters of lowercase base32 (RFC 4648, no padding) of
SHA-256( "pkf-external-id/1" 0x00 vault-id 0x00 claim )
```

- **The claim is named by the importer**: the one `system:id` pair the record is derived from. It must be
  among the record's `external_ids`, and it is recorded. A request with `external_ids`, no claim and no
  explicit id is refused with `claim-required`. 0.7's rule, "the smallest pair", gave one email two ids
  when two devices had seen different aliases of it.
- A claim is canonical when its system part (up to the first `:`) is 1–64 ASCII letters, digits or
  `. + _ -`, starting with a letter or digit, and is ASCII-lowercased; the id part is 1–1,024 UTF-8 bytes,
  without U+0000, and is used **byte for byte**, so the NFC and NFD spellings of an external id are
  different objects. Anything else is `bad-external-id`; an empty vault id is `bad-vault-id`.
- **Ingestion order**: an explicit id wins; then a named claim; then `claim-required` if there are
  external ids; otherwise a fresh random id.
- An external id outlives its record as a tombstone, so a re-import does not resurrect a deliberately
  deleted record. The same object imported through two systems gets two ids; when records with
  overlapping `external_ids` meet, both are kept and reported.

**Ids derived inside the vault** use the same construction with claims of their own, so that two copies
that make the same record make one id:
- a record named by `{period}` (a journal entry): the claim `pkf-period:<type>:<period>` (§17, L3);
- an arrival or a batch enrollment: `"pkf-arrival/1"` over the vault id, the path, the bytes and a
  counter (§12.4, F4).

Record ids that are not derived are opaque random values (`pk_` plus 20 lowercase base32 or hex
characters). They carry no time: a creation time inside an id travels everywhere and misleads after
imports and clock drift.

### 13.3 Privacy is not part of the format

PKF does not classify records as private or public. What a program may send off the machine, publish or
export is the policy of the engine or tool that reads the vault (Core r10 §5, §6.2). Such a policy may
match anything a record has: a tag, a type, a link to an area such as `health`, a path. Every key is
preserved (§5), so a vault may keep a key such as `sensitivity` for its tools to read; the format gives it
no meaning. Whatever the policy, a vault in a synced folder is as private as the service that carries it.

### 13.4 Requests, grants and revocations

`plainkeep/modules/<name>.md` records what the vault asks a module to be allowed: the module, a version
range, the artifact's SHA-256 and the capabilities. Requests from different copies combine with **deny
on conflict**, and a removal is a revocation. A request **grants nothing by itself**: each member decides,
and checks a grant **when the call runs**, bound to the provider's local configuration. Revocations are
operations in the log (§27), and each device remembers every revocation it has seen, and how far it had
read each member's log, outside the vault: restoring an old log and an old grant database together
cannot bring a revoked grant back.

## 14. Conformance

| Level | A vault conforms when |
|---|---|
| **Files** | The manifest exists with `format`, `id` and `epoch`. Every record parses (Appendix A H), has `type` and a unique `id`, and has a valid name, unique in its scope (§8) |
| **Typed** | Files, plus: every type has a contract (Part II); required properties are present; statuses, kinds, datatypes and kind scopes match; the behaviour keys hold (§19); managed records sit at their computed paths; every typed relation, twin and `file` link resolves and none is ambiguous; every number is portable (§5). Body links that are unresolved or ambiguous are diagnostics, never faults |
| **Profile** | Typed, plus the rules of each convention and capability the manifest lists |

An implementation states the level and the profiles it supports, and proves Files conformance with the
**conformance kit** (§32): 1,340 vectors with expected outputs as data. A reader that supports only Files
reads every file-encoded collection and reports table-encoded ones as unavailable, not invalid.

Bootstrap: `plainkeep/vault.md`, `Home.md`, the contracts, members and transitions are exempt from the
computed-path rule. **A plan is judged by what it introduces** (§12.6): faults already in the vault never
refuse it. A reader MUST NOT reject a vault for unknown properties, unknown types or broken
links; it reports them.

**Safe to edit anywhere.** Editing a vault in any Markdown editor, with or without plainkeep, is safe in
this precise sense, which every implementation MUST keep:
1. bytes written by another editor are preserved, never normalised back;
2. nothing is deleted because a file failed to parse, left a scope, or disappeared from view;
3. no id is silently reassigned or minted for an existing record;
4. every operation that cannot proceed is explained, and any repair is shown before it is made;
5. **saves are not atomic for readers**: an editor can leave a file empty for a moment (in-place savers
   truncate, then write: Cursor, under a millisecond) or absent for a moment (savers that replace the
   file: Typora), and leave scratch files beside a record (`<name>.md.sb-*` from the macOS atomic write,
   `<name>~.md`, which Typora uses to hold the **old** bytes for about 20 ms, `.<name>.md.swp` from vim).
   Scratch names are never records, and nothing acts on an empty or missing file until a re-read after a
   settle interval agrees;
6. **only a record's bytes are part of it.** Extended attributes (Finder tags, custom attributes) are kept
   by Typora and Cursor and dropped by vim (29 of 29 saves) and git, so nothing may depend on them.

---

# Part II — Types

Part I knows that a record names a type. Part II says what a type is: a contract that records of one kind
follow, kept as a record in `types/`. A vault that conforms at the **Typed** level (§14) has a contract for
every type its records name.

**A contract is data, and it is valid on its own.** Everything a type does (where its records live, what
they are called, what they hold, which sections a status locks) is a key in its contract, defined once
here. No type has rules that exist only in prose, so another implementation reads the same contract and
enforces the same things. Conventions (Part III) give some keys their meaning (`max_words`, `sealed`,
`derived`); a contract that uses such a key lists the convention in `uses`.

## 15. Contracts

A type is a record at `types/<name>.md` with `type: type`, in two halves: a **syntactic contract** (the
header, which programs check) and a **semantic contract** (the body, which explains to people and agents
what the type means).

**`types/` is folder-scoped** (§8.2): a contract is linked as `[[types/task]]`, and its name takes nothing
from the vault's names, so a vault about agents can have notes named `agent`, `skill` and `prompt`. (0.9
reserved every type and collection name, 48 common words with the library; round five, R32.)

### 15.1 Syntactic contract

```yaml
---
type: type
id: pk_2b7e1f0c9a4d3e6f8a1b
name: meeting
collection: meetings
path: "{created:yyyy}/{slug}"
slug: "{start:date}-{title}"
statuses: [scheduled, held, cancelled]
required: [title, start]
properties: ["start: datetime", "people: links(person)", "organizations: links(organization)", "projects: links(project)", "file: file"]
status: active                       # claims meetings/ (§12.1)
uses: [action]
library: meeting@1
---
```

| Key | Meaning |
|---|---|
| `name`, `collection` | The type's name and its collection folder |
| `path` | Where a record goes inside the collection (§17) |
| `slug` | How a new record is named (§17). Default `{title}` |
| `names` | The name scope of its records: `vault` (default) or `folder` (§8.2) |
| `statuses`, `kinds` | Allowed `status` and `kind` values. A status may be scoped to kinds (`archived @area`) |
| `required` | Properties every record MUST have; `name @kind` requires it only for those kinds |
| `properties` | `"name: datatype"`, optionally `@kind1,kind2` to allow it only for those kinds (§16) |
| `append_only` | Body sections whose lines are only ever added (§19); `Evidence @claim` for some kinds |
| `frozen`, `frozen_from` | Sections and keys that a status locks (§19) |
| `unique` | Properties whose value is unique in the vault where present (§19) |
| `stable` | Properties whose value never changes after creation; only these may appear in `path` |
| `parts` | For a package type: the types of the records it may own (§18) |
| `suffixes` | Dotted suffixes allowed in slugs, for files that plugins name (`excalidraw`) |
| `uses` | The conventions whose keys the contract uses (Part III) |
| `library` | Where the contract came from (`meeting@1`), when it came from the library (§21) |
| `storage` | `files` (default) or `table`, with the `tables` capability (§28) |
| `status` | `draft` or `active`. Only an active contract claims its collection folder; the engine writes `active` (§12.1) |

Conventions add keys of their own (`max_words`, `volatility` defaults, `sealed`, `derived`). A key a reader
does not know is kept and ignored, like any unknown key (§5).

**Kinds are metadata.** A kind shares the whole contract and never decides where a record lives: 0.9's
`kind_fixed` and the `{kind}` path placeholder are removed, so correcting a source from `pdf` to `paper`
is an edit, not a move, and a wrong first guess is never permanent. A different lifecycle is a different
type (§20).

### 15.2 Semantic contract

The body has three sections, and a contract without them is refused (§20):
- `## Meaning`: what a record of this type is;
- `## Not this`: each neighbouring type, and when to use it instead;
- `## Template`: the starting body for a new record. It may be empty.

These are how a reader, and above all an agent, chooses a type: it reads `types/` (always files) and picks
by `## Meaning` and `## Not this`, instead of making a near-copy.

## 16. Datatypes and the property vocabulary

`text`, `number`, `boolean`, `date`, `datetime`, `url`, `enum(a, b, …)`, `link(type)`, `links(type)`,
`file` (a link to an asset), `list` (of text). `type` MAY be `any`. Datatypes **validate**: they never change
how a value is stored or hashed. A `text` property accepts any scalar.
- A `number` property accepts a number, or a quoted string whose text matches the number grammar and is
  not portable (§5). Any other quoted string in a `number` property is a validation error, and the string
  is kept.
- A `datetime` with a zone is compared as text by Obsidian's Bases (§26). Contracts that need time ordering
  SHOULD use `date`, or a `datetime` in UTC with `Z`.
- **`link(t)` to a type the vault does not have** validates as `link(any)` and is reported as `type-absent`.
  A contract never fails because another type is missing, so any type installs alone (§21).

**One name, one datatype.** A property name has the same datatype in every contract of the vault that uses
it (`vocabulary-conflict` otherwise): `client` is a link to an organization everywhere, `start` a datetime.
This matches Obsidian, whose property types are global to a vault. The shared vocabulary of the library is
in §21.

**Typed relations and body links.** A link-valued property is a typed relation, stored on one side only,
and MUST resolve at the Typed level. A link in the body is a mention: it may point at a page not yet
written (§9).

## 17. Paths and slugs

**Paths.** A managed record's path is `<collection>/<path>.md`, with placeholders filled from the record:
`{slug}`, `{created:yyyy}`, `{created:mm}`, `{created:date}`, and `{<property>}` for a single-valued property
listed in the contract's `stable` key. **A path uses only stable values**, so editing a status, a title, a
kind or a tag never moves a file. Every path ends in `{slug}` or a package's main file, so two records never
get one path.

Every expanded path is checked:
- each component is a valid name (§8.1), at most 255 UTF-8 bytes and at most 255 UTF-16 code units;
- a value containing `/` or `\`, or equal to `.` or `..`, is refused (it would invent or climb a folder
  level);
- the vault-relative path is at most 1023 UTF-8 bytes. Implementations warn above 200 UTF-16 code units
  (the Windows path limit with a typical root) and when the NFD form of a component exceeds 255 UTF-16
  units (HFS+);
- every folder component is name-keyed (§8.2), so two records cannot create `Acme/` and `acme/`.

**Slugs.** A new record's name comes from its contract's `slug` template (default `{title}`), computed **once**,
when the record is created or enrolled (§12):
- `{title}` is the title folded to the slug grammar (§8.1): letters, marks and digits of any script kept,
  everything else a single hyphen, lowercased where the script has case, cut at a hyphen to fit 200 bytes;
  `Meeting with Anna Kovács` becomes `meeting-with-anna-kovács`;
- `{period}` is a journal period (`2026-11-28`, `2026-W48`, `2026-11`, `2026-Q4`, `2026`; §25);
- `{created:date}`, `{created:yyyy}`, and `{<p>:date}` for a property `p` the contract requires as a `date` or
  `datetime`.

**When the name is taken** in its scope, the smallest free `-2`, `-3`… is appended: the second `Weekly sync`
on one day is `2026-12-05-weekly-sync-2`. A `{period}` name is never suffixed: there is one entry per period,
and its id is derived from the period (§13.2), so two copies that each create today's entry create one
record. A slug is a name, not data: later edits to the title or the date do not rename the record; a rename
is an explicit act (§12.8).

## 18. Packages and parts

A package type's path ends in its fixed main file, e.g. `{slug}/SKILL`; its slug is the folder name. It MAY
list `parts: [chapter]`. A **part** is a record that belongs to one package:
- **where it goes**: `<package folder>/<part collection>/<part path>.md`, with its twins beside it. A
  manuscript keeps its chapters and figures together, and every record is still typed. A type named in some
  package's `parts` is placed only inside a package;
- **its name scope is the package folder**, whatever its type declares, so two manuscripts can both have a
  chapter named `introduction`;
- **how it records its package**: in placement, never in the header: the folder for a file, the `package`
  column for a row (§28). Moving a part between encodings never changes its hash;
- **links to a part carry the package**: `[[my-novel/chapters/introduction]]`. Links to the package itself
  are written `[[my-novel/MAIN]]`, the form Obsidian also resolves; from inside the package, `[[my-novel]]`
  resolves too, because a package's registry name is its folder name.

Moving a package moves its parts with it, in one plan.

## 19. Behaviour keys

Four keys carry what 0.9 kept as rules of particular types in profile prose (`decision-changed-after-accept`,
`invoice-changed-after-issue`, `duplicate-invoice-number`, the journal's period names). Any type may use them.

- **`append_only: [Log, "Evidence @claim"]`**: lines in these sections are only ever added. An edit that
  changes or removes a line keeps the bytes and raises `append-only-changed`. In replication, concurrent
  additions combine as a union (§27.5).
- **`frozen` and `frozen_from`**: from the status `frozen_from` on, in the order of `statuses`, the listed
  sections (`"## Decision"`) and keys (`total`) are not changed. An edit that changes one keeps its bytes
  and raises `changed-after-<status>`; changing the status itself, or a key not listed, is allowed (an
  issued invoice can be marked `paid`). **Retyping a record in a frozen status is a frozen edit** (round five,
  L1: as first written, a retype moved an issued invoice into `note` and escaped its lock).
- **`unique: [number]`**: among the vault's records of the type that have a value, each value occurs once;
  a second raises `duplicate-<key>`. Drafts without a value are not counted.
- **`slug`**: the naming template (§17).

Each is checked by Typed validation on the records a plan changes (§14), and reported, never enforced by
rewriting bytes.

## 20. Adding and changing a type

**When a new type is justified.** Only when its records need a different lifecycle, storage or treatment.
Different fields alone are a kind with kind-scoped properties, and a different length is not a different
type: 0.9's `note` (at most 250 words) and `doc` (longer) were one lifecycle and are one type in 0.10.

Anyone may add a type: a person writing `types/<name>.md` in any editor, a command that installs a library
type (§21), or an agent's proposal. A type exists when its file is a valid record whose header is a valid
contract; nothing else registers it.

**Every new or changed contract is checked** before any record is placed by it (`check_type`, Core r10
§11.1; `proto/review5/library/check10.py` is the reference). The checks are split in two:
- **errors**, which stop the contract being used, and are about the contract itself or about the two things
  that span contracts: its `name` and `collection` are unique and the collection is not a reserved folder
  (§3.3); its properties are well-formed, never a core key (§5), and keep the vault's datatype for their
  name (§16); its path uses only the placeholders of §17 and ends in `{slug}` or a package's main file; its
  `slug`, `frozen`, `frozen_from` and `unique` name things the contract has; its kind scopes name its own
  kinds; no kind names another type; it has `## Meaning`, `## Not this` and `## Template`, and the template
  carries no `id` (a template with an id makes every record made from it a duplicate, F14);
- **warnings**, which never stop it: a link type or a part type the vault lacks (`type-absent`), a neighbour
  in `## Not this` the vault lacks, and a **near-duplicate** (statuses and properties overlapping another
  contract's by 80% or more, advice to say how they differ).

A contract that fails is reported and not used, and its records stay where they are.

**What a change does.**
- **Adding** a type creates one record, a **draft**, and moves nothing: it validates records of its type and
  claims no folder. The engine **activates** it (writes `status: active`) once its collection folder holds
  nothing but the type's records; when the folder holds other files (adopted, unmanaged, candidates), a
  previewed batch enrollment takes them over first, or the contract names another folder (§12.1; round five,
  R27, F3: in 0.9 a new `recipe` contract silently turned an adopted `recipes/soup.md` managed). Installing
  a library type over an empty folder activates it at once.
- **A change that only validates** (a new property, kind, status or template) applies at once. A record
  the changed contract no longer accepts keeps its bytes and gets a diagnostic; nothing rewrites it.
- **A change of `name`, `collection` or `path`**, a merge of two types, or removing a kind or status still in
  use, is **one ordinary plan**: the records it moves or retypes are steps of that plan, previewed first,
  verified after (§12.8). Ids are stable, so other copies follow by id (§27). (0.9 made this a transition,
  with every member's promise; round five, R33.)
- **A change of `storage`** is a transition (§29).
- **Dropping a type** that still has records is refused until a plan retypes them.
- Editing a contract never changes a record's hash (§7).

## 21. The library

The library is a **catalogue of types**, separate from the format and versioned on its own: each type is
one installable item, with the conventions it uses. **Installing** a type writes the vault's own copy into
`types/`, with `library: <name>@<version>`. **The copy is authoritative**: a vault may edit it, and a newer
library version is offered as a diff, never applied by itself. A vault MAY add, rename or drop types: the
format is the contract mechanism, not the list.

**The starter set**, written by `init` (§12.2): `note`, `source`, `capture`, `task`, `project`, `entry`,
`person`, plus the built-in `hub`. The other types are added when first used (a command that makes a
meeting installs `meeting`), or as a pack.

The reference is `proto/review5/library/` (`catalog10.py`, `check10.py`, `types/*.md`): every type installs
alone, every pack alone and 3,000 random subsets pass with no error, and the complete library has no error
and no warning.

| Type | Folder | Path | Slug | Kinds | Statuses | Uses | Packs |
|---|---|---|---|---|---|---|---|
| `note` | `notes/` | `{slug}` | `{title}` | topic · concept · guide · reference · howto · claim · question · answer · research · spec · runbook · policy | draft · active · snapshot · superseded | knowledge | starter |
| `source` | `sources/` | `{created:yyyy}/{slug}` | `{title}` | bookmark · article · post · paper · book · image · video · podcast · course · pdf · product · recording · email · chat | queued · reading · read · dropped | knowledge, media | starter |
| `capture` | `captures/` | `{created:yyyy}/{slug}` | `{title}` | text · voice · screenshot | inbox · processed | knowledge | starter |
| `person` | `people/` | `{slug}` | `{title}` | — | — | knowledge | starter, people |
| `organization` | `organizations/` | `{slug}` | `{title}` | company · institution · nonprofit · community · government | — | knowledge | people, invoicing |
| `tool` | `tools/` | `{slug}` | `{title}` | — | evaluating · using · dropped | knowledge | tools |
| `drawing` | `drawings/` | `{slug}` | `{title}` | excalidraw · tldraw | — | media | media |
| `canvas` | `canvases/` | `{slug}` | `{title}` | — | — | media | media |
| `dataset` | `datasets/` | `{slug}` | `{title}` | — | — | media | media |
| `task` | `tasks/` | `{created:yyyy}/{slug}` | `{title}` | — | inbox · active · waiting · done · dropped | action | starter |
| `project` | `projects/` | `{slug}` | `{title}` | project · area · goal | idea @project,goal · active · paused · done @project,goal · dropped @project,goal · archived @area | action | starter |
| `entry` | `journal/` | `{created:yyyy}/{slug}` | `{period}` | day · week · month · quarter · year | — | action | starter |
| `meeting` | `meetings/` | `{created:yyyy}/{slug}` | `{start:date}-{title}` | — | scheduled · held · cancelled | action | meetings |
| `decision` | `decisions/` | `{slug}` | `{title}` | — | proposed · accepted · rejected · superseded | action | meetings |
| `manuscript` | `manuscripts/` | `{slug}/MAIN` | `{title}` | book · paper · article · essay · post · newsletter · talk · proposal · letter | idea · drafting · revising · final · published | action | writing |
| `chapter` | `chapters/` | `{slug}` | `{title}` | chapter · scene · appendix · front · back | drafting · revising · final | action | writing |
| `invoice` | `invoices/` | `{created:yyyy}/{slug}` | `{title}` | invoice · credit-note | draft · issued · paid · void | action | invoicing |
| `workflow` | `workflows/` | `{slug}` | `{title}` | — | active · paused | action | agents |
| `prompt` | `prompts/` | `{slug}` | `{title}` | — | — | — | agents |
| `skill` | `skills/` | `{slug}/SKILL` | `{title}` | — | draft · stable | — | agents |
| `agent` | `agents/` | `{slug}/AGENT` | `{title}` | — | draft · stable | — | agents |
| `instruction` | `instructions/` | `{slug}` | `{title}` | — | — | — | agents |

Built into Part I: `vault`, `type`, `hub` (kinds `home`, `collection`, `topic`, `space`), and, with the
capabilities, `member` and `transition`. `chapter` is placed only inside a manuscript (§18). Behaviour
keys in the library: `decision` freezes `## Decision` from `accepted`; `invoice` freezes `## Lines`,
`number`, `client`, `currency`, `issued`, `total` and `tax` from `issued` and keeps `number` unique; a
`project` of kind `area` is `active`, `paused` or `archived`; a `note` of kind `claim` has `max_words`
250 and an append-only `## Evidence`.

**Packs** are named sets for installing several types at once; they carry no rules:

| Pack | Types |
|---|---|
| `starter` | `note`, `source`, `capture`, `task`, `project`, `entry`, `person` |
| `people` | `person`, `organization` |
| `meetings` | `meeting`, `decision` |
| `writing` | `manuscript`, `chapter` |
| `invoicing` | `invoice`, `organization` |
| `agents` | `prompt`, `instruction`, `skill`, `agent`, `workflow` |
| `media` | `drawing`, `canvas`, `dataset` |
| `tools` | `tool` |

**Shared properties.** One name, one datatype, in every contract that uses it; a vault's own type that
reuses a name keeps the datatype (§16).

| Property | Datatype | Used by |
|---|---|---|
| `projects` | `links(project)` | note, source, capture, person, organization, tool, drawing, canvas, dataset, task, project, meeting, decision, manuscript, invoice |
| `file` | `file` | source, capture, canvas, dataset, meeting |
| `due` | `date` | task, project, manuscript, invoice |
| `client` | `link(organization)` | project, manuscript, invoice |
| `owner` | `link(person)` | note, task, project |
| `people` | `links(person)` | project, meeting, decision |
| `website` | `url` | person, organization, tool |
| `checked` | `date` | note, tool |
| `organizations` | `links(organization)` | person, meeting |
| `origin` | `url` | source, dataset |
| `published` | `date` | source, manuscript |
| `relationship` | `list` | person, organization |
| `superseded_by` | `link(any)` | note, decision |
| `volatility` | `enum(stable, slow, medium, fast, live)` | note, tool |

`relationship` values are free; the library uses `client`, `prospect`, `vendor`, `partner`, `employer`
and `colleague`.

**Considered and left out.** Each candidate collides with a type above or has no lifecycle of its own
(§20):

| Candidate | Where it goes | Why |
|---|---|---|
| `doc`, `report` | `note` (kinds `guide`, `reference`, `spec`, `research`, `answer` …) | A page that grew is the same page: 0.9's `note` (at most 250 words) and `doc` (longer) were one lifecycle, and growing meant a new type and folder (round five) |
| `book` as a type | `source` kind `book` (one you read); `manuscript` kind `book` (one you write) | One name held two lifecycles: Page 22 used `books/` for both |
| `company` | `organization` | Institutions, nonprofits, communities and public bodies are organisations too |
| `client`, `vendor`, `prospect` | `relationship` on an organization or a person | One organisation can be several at once; a folder per relationship would move files when it changes |
| `idea` | `capture`, project status `idea`, note kind `question` | No lifecycle of its own |
| `glossary`, `term` | note kind `concept`, hub kind `collection` | A definition is one page |
| `goal`, OKR | project kind `goal` | A project's lifecycle with a target |
| weekly or monthly review | entry kinds `week`, `month`, `quarter`, `year` | A period's entry |
| spec, runbook, guide, policy, wiki page | note kinds | One lifecycle: draft, active, snapshot, superseded |
| ADR | `decision`; one in a code repository stays there | |
| email, chat thread, podcast, course, paper | source kinds | The same capture and reading lifecycle |
| event, calendar | `meeting` for conversations; calendars stay in calendar apps | Mapped to iCalendar |
| contact | `person` | |
| quote, estimate | a vault's own type | Sent, accepted, declined and expired is not an invoice's lifecycle |
| habit, recipe, place, trip | a vault's own type | Personal rather than knowledge work; §20 checks it the same way |
| snippet, code | its code repository; a note of kind `reference` describes it | |
| template | each type's `## Template` | Not a record |
| report kind `log` | dropped | The word already names `## Log` sections and the operation log |
| `kind_fixed`, `{kind}` in paths | removed | A kind is metadata; a correction must not move a file (round five) |
| profiles that bundle types | types installed one at a time, packs as named sets | A profile installed alone failed its own checks (round five) |
| a `wiki` or `page` type for the LLM wiki | a topic hub with `## Index` and `## Log`, and notes (§22.3) | No lifecycle of its own |
| package key `members` | `parts` | `member` is the built-in replication type and `plainkeep/members/` |
| separate work and personal vaults, or types | one vault; an `area` says which part of life a record belongs to | A meeting, a task or a decision has the same lifecycle at work and at home |
| privacy levels (`sensitivity`) | the engine's policy, which may match any key, type or area link | What may leave the machine is a decision of the tool reading the vault, not a property of the format |

**Mappings** (connectors, §31):

| Type | Standard |
|---|---|
| `source` | CSL-JSON and BibTeX: `creators` → author, `published` → issued, `doi`, `isbn`, `publisher`, `origin` → URL, `citekey` → id |
| `person`, `organization` | vCard 4 (RFC 6350): FN, ORG, TITLE from `role`, EMAIL, URL |
| `task` | iCalendar VTODO (RFC 5545): status, DUE, RRULE |
| `meeting` | iCalendar VEVENT: DTSTART from `start`, ATTENDEE from `people` |
| `invoice` | EN 16931 and UBL e-invoices, through a connector |
| `skill`, `agent`, `prompt`, `instruction` | Agent Skills `SKILL.md`, subagent files, slash commands, `AGENTS.md` |

---

# Part III — Conventions

A convention gives meaning to contract keys and body sections that some types use, and adds checks an
implementation runs on those records. It adds no types: the library's types name the conventions they use
(§21). A vault lists its conventions in the manifest's `profiles` (§4), and a reader that does not implement
one still reads every record under Parts I and II.

## 22. Convention `knowledge`

Pages, sources, citations, freshness and hubs: what a personal wiki, a knowledge base and an LLM wiki need.

**Pages.** A `note` is a page of your own and grows by editing: one line or many sections, a topic, a guide,
an answer. Nothing about its length or shape changes its type. The convention adds one strict form, the kind
**`claim`**: one idea, titled as a sentence that states it; its current text (everything before the first
`## `) is rewritten in place and stays within the contract's `max_words` (`250 @claim` in the library); it has
an append-only `## Evidence`, and `## Related` links in sentences. A note may become a claim, and a claim a
note, by changing its kind; neither moves the file. `max_words` without a kind scope applies to every record
of the type.

**Supersession** (notes, decisions and any type with `superseded_by`): `status: superseded` plus
`superseded_by: "[[slug]]"`; the record is kept.

### 22.1 Citations

```
- 2026-11-27 · [[ai-report#Results]] · revenue grew 12% · cite:pk_7d2e91c04ab35f6e8d21/3f2a9c1e5b7d0a42 · "grew 12% year on year" ^e7k2m9
```

- the **wikilink**, readable and rewritten on rename; it MUST name a section or block that exists;
- **`cite:<target id>/<selector>`**: the target's id, which survives anything the wikilink does not, and the
  selector of the cited section (§11) when it was cited;
- an optional exact **quote**, matched with whitespace collapsed;
- the trailing ` ^id`, the line's identity.

A citation line is written in an append-only section (`## Evidence`, or any section a contract lists).
Correcting or retracting one is the `evidence` convention's business (§23); without it, a writer simply adds
a new line.

**Drift.** For each citation the engine reports: `ok`; `moved` (the selector was found in another section
or block of the target); `text-changed`, with `quote-present`, `quote-moved`, `quote-gone` or `no-quote`;
`section-gone`; `target-deleted`; `target-missing`. Renames, title edits, child sections and block anchors
never drift.

### 22.2 Freshness and hubs

**Freshness.** `checked` (date) and `volatility`. The default windows are `stable` (never due), `slow` 365
days, `medium` 180, `fast` 90 and `live` 30. A record is due when `checked` plus its window is on or before
today; `snapshot` and `superseded` records are never due.

**Hubs** (`type: hub`, built in, collection `hubs/`) are records whose job is to link. Kinds: `home`
(`Home.md`), `collection`, `topic`, and `space` (a saved view in Obsidian's Bases syntax, evaluated in the
portable subset of §26). A note SHOULD be linked from at least one topic hub. **Tags** SHOULD NOT encode what
the format already encodes.

### 22.3 The LLM wiki

An agent-maintained wiki uses only the types above, so it works in any vault that has them and opens in
Obsidian as ordinary pages:
- **the wiki** is a topic hub, linked from `Home.md`, with a `## Index` the agent maintains (one line per page,
  grouped by topic) and an append-only `## Log`: one line per compile run, `- 2026-11-28 · run:<id> · 3 sources
  · 2 pages created, 5 extended · [[page]] … ^id`;
- **inputs** are `source` records, each with the version it was captured from (`captured`, a sealed
  `## Content` or a `file_sha256` twin, §24);
- **pages** are `note` records that cite sections of their sources (§22.1), linked from the index;
- **a run** searches before it creates, extends a page rather than duplicating it, and cites what it used.
  It is **proposed** by default; a person may grant routine apply rights for that hub's scope (Core r10
  §6.2). The engine's run receipt (Core r10 §11.1) is the machine record; the `## Log` line is the one a
  person reads.

## 23. Convention `evidence`

Opt-in, for vaults where people or agents attest to records and corrections must be traceable. It depends on
`knowledge`.

### 23.1 Reviews

A review is a line in `## Reviews`:

```
- 2026-11-27 · human:tamas · reviewed · vp2:3f2a9c1e5b7d0a42 · ev2:0c1d2e3f4a5b6c7d ^r1a2b3
```

- The verbs are `reviewed`, `checked` and `disputed`.
- **`vp2` is the review projection** (§11): the canonical record, with the lines of `## Evidence`,
  `## Log` and `## Reviews` removed **one by one, only where they match this profile's line grammar**,
  then blank lines removed, and a heading removed when nothing else is left under it. Anything else
  under those headings (a nested `### Claim`, free text) is reviewed: in 0.7 a nested claim changed from
  "The bridge holds" to "The bridge failed" left the review current. The projection also leaves out the
  keys `verified_rev`, `verified_by`, `verified_at`, `checked` and `updated`. **What it leaves out is
  fixed by its version**, never read from a type contract.
- **`ev2`**, optional, is a digest over every live citation: its line id, the **whole evidence line**
  (its free text is a claim too), the target id, the selector and the match status. When it changes,
  the record shows `evidence-changed-since-review` without losing its review.
- **Trust is derived**: among attestations whose digest equals the current projection, any human
  `reviewed` makes the record *human-reviewed*, unless a `disputed` exists at the same or a later date;
  only agent or process attestations make it *machine-checked*; none matching makes it
  *reviewed-earlier-version*. Adding an attestation, or an evidence line, never changes the projection.
- 0.7's `vp1` attestations still count, but only while nothing other than valid lines sits under
  `## Evidence`, `## Log` and `## Reviews`. `verified_*` keys from 0.6 are read as one legacy
  attestation.
- Sixteen hex characters detect accidental change; attestations relied on between people SHOULD use 32.

### 23.2 Corrections, redactions and purge

A writer MUST NOT edit or remove an evidence line. **Corrections are new lines**: `corrects:^e7k2m9`
replaces the display of the line it names (chains are followed; concurrent corrections are a
`correction-conflict`). `redacts:^e7k2m9` **removes the named line from the current projection**, on every
copy. Removing it from history (the log, checkpoints, custody, conflict copies, backups) is a separate
**purge** operation: it requires a prior redaction, the log commits to payload digests so the purge can be
verified, and stale copies are stripped when they arrive. A purge reports what it could not reach, such as an
offline backup or a git history.

**Contested.** A record with a current `disputed` attestation is shown as *contested*; it is derived, not a
status.

## 24. Convention `media`

Seals, captured and derived data, and the files whose links a vault understands: canvases, drawings,
transcripts and PDF pages.

**Sealed sections.** A record that keeps something captured has `sealed: [Content]` (the sections
it seals, in order) and `sha256`, the **seal**:

```
for each name in `sealed`:  part = name + "\n" + text
  text = the section's seal projection (§11): its whole subtree, normalised as own text,
         or the marker "\0absent" if the section is missing,
         with every link to an asset inside it ([[x.ext]], ![[x.ext]]) replaced by [[sha256:<file hash>]]
         when the asset resolves
seal = sha256( parts joined by "\n\0\n" )
```

Renaming a file keeps the seal. Replacing the file's bytes, editing the text, or deleting a sealed
section breaks it. Sections not named (`Notes`, `Highlights`) are free. Fenced blocks inside a
sealed section belong to it, including any `## ` lines inside them (§6.2).

**Seal only what was captured or accepted, never what a program extracted.** A seal pins exact
bytes, and extraction output depends on the engine, the model and the version:
- Every extractor tested gave identical bytes when rerun (134 of 134 pairs).
- Different engines, models or versions gave different bytes. Vision and tesseract agreed on 0 of
  15 inputs, and whisper turbo and small on 4 of 16.

So a sealed machine transcript stops verifying the first time it is re-extracted. Sealable sections
are text captured as it was (an article snapshot, a platform's own captions) and a transcript a
person has accepted.

**Captured and working files.** `file_sha256` (the SHA-256 of the bytes) seals a captured
original, such as a photo, PDF or recording. A working file (canvas, drawing, database) has none,
because it is meant to change.

**Derived data.** A contract's `derived: [colors, duration, "## Text", "## Transcript"]` names
properties and sections that a process writes from the record's files and may rewrite. Derived text
is written inside a fenced `text` block, with a longer fence if the text contains one.

**Provenance of derived text** sits in the derived section itself, in the info string of its fence, so it
travels with the text it describes and never clutters the header (0.9 used eight header keys, which Obsidian's
Properties panel shows on every record):

````
## Text

```text pk-derived by="tesseract 5.3.4" model=hun digest=sha256:9c1e… params="route=ocr" at=2026-11-28T10:02Z lang=hu confidence=0.93 sha256=3f2a…
…the extracted text…
```
````

- the info string is `text`, the word `pk-derived`, then `key=value` pairs separated by spaces; a value is
  bare (no space, no `"`) or a JSON string in double quotes;
- keys: `by` (extractor name and version; for Apple frameworks, the OS version), `model`, `digest` (the
  model file's SHA-256, the ollama digest, or the tesseract data hashes), `params` (temperature, seed,
  `route=text-layer|ocr`, language mode), `at`, `lang` (BCP 47), `confidence` (0 to 1) and `sha256`, the
  SHA-256 of the text inside the fence as written;
- unknown keys are kept. A reader without this convention sees an ordinary code block.

**Re-extraction.** If the fenced text still hashes to its `sha256`, a new extraction may replace it and its
info string. If it does not, a person has edited it: the new text is written beside it as
`## Transcript (<extractor>)`, and the edited section is kept.

**Kinds of source**: `bookmark`, `article`, `post`, `paper`, `book`, `image`, `video`, `podcast`, `course`, `pdf`, `product`, `recording`, `email`, `chat`. The most specific kind
wins: a paper received as a PDF is `paper`, a podcast episode is `podcast`. A source you are reading or plan
to has status `queued`, `reading`, `read` or `dropped`; one you only keep has none. Its makers are
`creators`, a list of names; `author` is the core key for who wrote the record (§5).

**Transcripts.** Transcript lines carry their time and an anchor: `- [00:01:12] **Anna:** … ^t0072`.
- The anchor is `t` plus the start second, at least 4 digits, with more allowed past 2.8 hours.
- A second line starting in the same second takes a letter suffix (`^t0072b`).
- One line is one recogniser segment: whisper's segments averaged 11.5 s on a 10-minute talk.
- Speaker labels are optional. None of the tested engines produced them reliably.
- Word timings are engine data in `.plainkeep/engine/`, not vault content.

**PDF pages** are `### Page N` headings, linked as `[[doc#Page 2]]`.

**Excalidraw drawings** are records named `<slug>.excalidraw.md` (suffix `excalidraw`, §8.1). The
record's own header and sections come first, then the plugin's sections. Saving through Excalidraw
2.29.4 behaves as follows (tested):
- The header stays byte-identical, and the record's own sections, anchors and seal survive.
- The plugin adds a level-1 `# Excalidraw Data` heading, which ends any section before it.
- It may compress the scene and drop the final newline.
- Links on the drawing are written as plain wikilinks under `## Text Elements`, so a reader needs
  no Excalidraw parser to see them.

**JSON Canvas 1.0** (`.canvas`). An asset in a format whose links the vault understands contributes links to
its record:
- a canvas's file nodes, its node backgrounds and the wikilinks in its text nodes are links of the record that
  owns it;
- a canvas is compared and hashed for change detection as **parsed JSON**, never as bytes, and replicated as
  one whole-document value (§27.5). Obsidian reformats the file and reorders nodes on every save, and keeps
  unknown keys, so `pk`-prefixed keys may carry engine data;
- other formats (tldraw, Excalidraw JSON, SQLite schemas, EPUB) MAY be read by engine modules; their links
  are then reported the same way.

(0.9 defined canvases in Part I; a reader of Files alone treats a `.canvas` file as an opaque asset.)

## 25. Convention `action`

What you do and track, at work and in the rest of life. **One vault holds a person's whole life**, work and
personal together. A meeting with a client and coffee with a friend are both meetings; what part of life a
record belongs to is an **area** (a project of kind `area`: `health`, `family`, `home`, `finances`, a client)
that it links in `projects`. A project names its area, or its parent project, the same way, so everything
under an area is reachable from it by `projects` links (the engine's egress policy follows them, Core r10
§5). Folders never divide a vault by part of life, and no type is personal or professional.

**Recurrence.** `repeat` is an RFC 5545 RRULE. When a repeating task is done, the engine creates the next
one with a fresh id and links it as `parent`; the done task is kept.

**Periods and the journal.** `entry` records (kinds `day`, `week`, `month`, `quarter`, `year`) are named by
`{period}` (§17): `2026-11-27`, `2026-W48` (ISO week), `2026-11`, `2026-Q4`, `2026`, at
`journal/{created:yyyy}/{slug}`. A slug that does not match its kind is `period-slug`. An entry's `created`
is its period's first day, so an entry written late still lands in its period's year (an ISO week that
starts in December, such as `2026-W01`, sits in that December's year). Its id is derived from its period
(§13.2).

**The journal line.** A program that changes the vault MAY append one line per **run** to the day's entry,
in its append-only `## Log`: `- HH:MM <what the run did> | [[slug]] … | run:<id> ^id`. A deletion's line
includes the record's id for people to read. It is a person's record of what agents did; the machine record
is the run receipt and, with replication, the operation log (§27), neither of which depends on this
convention. (0.9 put a line per change in the kernel's own plan; round five, R35.)

**Locks and numbers.** Decisions lock `## Decision` once accepted, and invoices lock their lines, amounts and
parties once issued, with `frozen` and `frozen_from`; invoice numbers are `unique` (§19). A changed decision
is a new record that supersedes the old one; a corrected invoice is a credit note that `corrects` it. Sending
an invoice, posting a manuscript and every other act that leaves the vault stay a person's.

**Workflows** declare `schedule` (`hourly`, `daily HH:MM`, `weekly <day> HH:MM`) and `steps`; which steps exist
is the engine's business. **Agent records** (`prompt`, `instruction`, `skill`, `agent`) are what agents
already load; writing them into an agent's own folders is a mapping (§31).

## 26. Convention `obsidian`

What a vault needs to work in Obsidian, every place where Obsidian behaves differently from PKF, and what
other editors may rely on. Every rule here was tested in the real app (`proto/obsidian/`,
`proto/real/obsidian-mac/`) on **Obsidian 1.14.4 and 1.15.1, both on installer 1.14.4, macOS desktop**,
and on Obsidian 1.15.1 on an iPhone (`proto/real/iphone/`). A rule holds only for the versions it was
tested on; the plugin gates automatic changes on app version, installer version and platform.

**New notes, titles and names.** In Obsidian a new note is a file first (Cmd+N makes `Untitled.md`; clicking
a link to a page not yet written makes `Kitchen plan.md`), and its inline title *is* its file name. PKF file
names are slugs (§8.1), and the two meet in §12.4: the file arrives, is enrolled, and is named from its title,
with its former name kept as an alias and the links to it rewritten to `[[kitchen-plan|Kitchen plan]]`. So:
- `init`, with the person's consent, sets **Default location for new notes** to the inbox folder (`notes/`)
  and turns **Show inline title** off. A page's title is then its `# ` heading, which Obsidian shows in the
  note and the plainkeep plugin shows in the explorer, tabs and switcher; the file name stays a slug. With
  inline title on, the title the person types there is kept as `title` when the file is renamed (F7);
- the plugin holds an arrival that is open in the editor with a placeholder name until it is named or
  closed, so a rename never happens under the person's cursor;
- the plugin offers its own **New record** command (type, title, then the template), which goes straight
  through §12.3 and needs no rename;
- `init` adds Obsidian's template folder (Templates or Templater) to `unmanaged`, so a template is never a
  record and a note made from one never inherits its id (F14).

**The editor and the file are two versions.** `Vault.process` reads the file on disk, not the editor:
with unsaved text it saw none of it (0 of 30), and Obsidian merged its result into the editor character
by character, garbling overlapping edits (30 of 30). Saving the open views of the file first made a
precondition refuse every overlapping edit (40 of 40) and apply every other (40 of 40). An external
rewrite merged with unsaved text 40 of 40 times; two panes on one file never diverged (240 of 240).
`vault.modify` after a stale read lost the user's text 10 of 10 times once the editor had saved.

**Writes Obsidian makes.**
- Every Obsidian write re-serialises the whole header: flow lists become block lists, quotes change,
  `12.50` becomes `12.5`, comments are dropped. Formatting-only rewrites keep the content hash (§7).
- Properties, `processFrontMatter` and Bases cell edits change only the edited value; everything else
  they rewrite is presentation-only.
- **A rename in Obsidian** rewrites Markdown links, header links, canvas file and text nodes and
  Excalidraw text elements, and does **not** rewrite `.base` files (12 of 12). It re-serialises every
  record that links to the renamed file, so a non-portable number in one of them is corrupted (§5).
  Canvas writes the canvas again about 500 ms after the rename. `Vault.rename` skips the Markdown link
  updater but not Canvas's file-node update.
- **Opening a canvas rewrites its bytes** (Obsidian's own indentation, no final newline), and moving a node
  reorders the file; unknown keys survive. Excalidraw rebuilds its text elements from `## Text Elements`
  when a drawing loads, so a rename that patches that section is complete once the scene reopens with the
  new link.
- Linter's default timestamp rule writes keys with spaces (`date created:`), which are not PKF keys, so
  the record becomes unreadable. A Templater template that carries its own header replaces the record's id
  when inserted.

**Resolution differences.** Where PKF says `ambiguous` or `missing`, Obsidian picks or finds a file. Its
rule, read from its resolver and matching every fixture:
1. candidates are files whose name matches with JavaScript's `toLowerCase` (`.md` added where needed); a
   unique name resolves directly;
2. `./` and `../` links match an exact path only, and a `..` above the root is clamped to the root;
3. a leading `/` is stripped, and an exact full path wins over everything, a same-folder file included;
4. otherwise, files whose lowercased path **ends with** the link text, a plain string suffix not aligned
   to path components (`[[ne/n9]]` reaches `only/one/n9.md`); among them, those under the linking
   note's folder (a string prefix, subfolders included) first, then the shortest path; equal lengths fall
   in an internal order that changed between versions;
5. Markdown links use the same search, so `[m](dup1.md)` reaches a `dup1.md` in another folder.

So Obsidian resolves what PKF reports missing: suffixes not aligned to a component, `../` above the root,
Markdown links by file name, and bare links to folder-scoped names. Its case matching differs from PKF's
full fold for `ß`/`ss`, ligatures and the Greek final sigma, and agrees for `İ`, `ı`, the Kelvin sign,
NFC and NFD, and `Ä`. 41 of 70 fixtures agreed. The engine's graph uses PKF's result; Obsidian's choice is
a diagnostic of this convention, and the engine writes path-form links wherever the two would differ. Obsidian does not resolve `[[alias]]`.

**Bases.** A space hub's ` ```base ` block is evaluated by implementations in a portable subset (strings,
portable numbers, booleans, bare dates and lists of these; datetimes compare as text); views outside it
stay native and are reported as unavailable to other tools. Bases rows are files only.

**The vault root.** Obsidian lists folders before files, so the plainkeep plugin opens `Home.md` on start.
Hiding `plainkeep/` from the explorer is a reversible, CSS-only preference with a command to reveal it.
Adding it to Obsidian's *Excluded files*, done only with the user's consent, removes it from search and the
graph and demotes it in the quick switcher; **link suggestions, link resolution and backlinks are
unchanged**.

### 26.1 Other editors

Part I's **safe-to-edit-anywhere** guarantee (§14) holds for every editor. What else each gives:

| Editor | How it fits |
|---|---|
| Typora 1.10.9 (run, `proto/real/gui-editors/`) | Keeps every byte outside the edited block (line endings, a missing final newline, trailing spaces, quotes, header formatting, link style) and keeps extended attributes; rewrites a lone-CR file to LF without its final line break. Saves by replacing the file, with a transient `name~.md`; autosaves when it loses focus. **Overwrites an external change made less than about a second before its save without asking**; later, it asks to reload, and its *Revert* answer can move the typed text into macOS Versions, outside the folder. Wikilinks are plain text |
| Cursor 3.24, VS Code family (Cursor run; VS Code not installed) | Keeps bytes and extended attributes and saves in place (the file is empty for under a millisecond); converts lone-CR files to CRLF. Refuses to save over any external change since its last read ("the content of the file is newer"); *Overwrite* drops the external change |
| vim (Apple vim 9.1, run, `proto/real/git-vim/`) | Writes in place under every `backupcopy` setting, keeps `.name.md.swp` beside the file, and drops extended attributes on every save |
| VS Code with Foam | A good Files editor: wiki, section and block links. Its own ambiguity rules can pick a different file, and generated link definitions must not override PKF identity (not run) |
| iA Writer, Zettlr | Compatible Markdown and frontmatter; their link-style options change bytes, which the engine re-reads (not run) |
| Logseq, Bear, Ulysses | **Conversions with a receipt** (not run) |
| GitHub, MkDocs, Quartz | **Targets of the portable export** (§31), with links checked for case (`spelling-differs`) |

---

# Part IV — Capabilities

A capability changes how a vault is stored or carried. An implementation that does not have a capability
the manifest lists opens the vault read-only (§4). An ordinary vault uses at most one: `replication` in
carrier mode, when it has more than one device.

| Term | Meaning |
|---|---|
| Member | One copy of the vault that takes part in replication: a device, or a server (§27.1) |
| Operation | One recorded intent: a put, create, move, delete, restore, resolve, revert or transition (§27.2) |
| Encoding | How records of a type are stored: `files` (Part I) or `table` (§28) |
| Epoch | The vault's transition counter; every operation is made under one (§29) |
| Transition | A change of how records are stored or read: files ↔ rows, a format upgrade (§29) |

## 27. Capability `replication`

Copies of a vault (two machines, a phone, a server) converge on the same records. This capability fixes
**what** copies record and agree on. How they move it is the engine's.

**Two modes, one log.** In `files_sync: carrier`, **the default and the mode every real-host test ran**, a
sync service (Obsidian Sync, iCloud, Syncthing, Dropbox, git) carries the file bytes and owns them; the log
carries **intent** (create, move, delete, restore, resolve, revert, retire, transitions) and every operation
on rows. In `files_sync: plainkeep` (**managed**, an option no ordinary vault needs), the engine carries
everything: operations and file bytes, through the log and an object transport. Carrier mode promises less,
and says so: it cannot recover a concurrent save the carrier never delivered, and it has no live
transitions (§29.4). Path changes are plans in both modes (§27.8).

### 27.1 Members

Each copy that replicates is a **member**, recorded in `plainkeep/members/<member-id>.md` with its kind
(device, server), its portable context id and its state, `active` or `retired`.
- A member id is drawn from a random source when the copy joins. A join counts only if the sponsoring
  member's join operation is within that sponsor's accepted operations.
- **Retiring a member is a ceremony**: every other active member must be reachable and in sync, so all of
  them agree on the retiree's last accepted operation (its **frontier**). Operations beyond the frontier
  are refused everywhere and kept as evidence. With two members, retirement is unilateral; two devices
  retiring each other is a **fork** that halts both until a person chooses.
- A retired member, a member whose log forked (§27.2), and a member whose state was restored or rolled
  back all **rejoin as a new member**; their unpublished operations are imported as candidates, and the
  copy rebuilds its view of the vault.

### 27.2 Operations, segments and forks

Every change is an **operation** in its author's log, `plainkeep/log/<member-id>/`. The operations are
`create`, `put`, `move`, `delete`, `restore`, `resolve`, `revert`, `transition`, `retire` and `join`.

- **An operation is identified by its uid: its dot `(member, counter)` and the hash of its canonical
  bytes.** Causal contexts name operations by uid. Identifying them by dot alone, as in 0.7, made two
  operations that shared a dot indistinguishable after a fork: two copies diverged while their digests
  reported agreement.
- Every operation carries the epoch it was made under (§29) and its **causal context**: the uids of the
  values it supersedes. A save, and a revert, supersede only the value they were made from.
- **The wire format is versioned** (Appendix C of Core r10): canonical bytes, maximum operation and segment
  sizes, counter ranges, and segments `<counter-start>-<counter-end>-<hash8>.pkj` written aside, flushed
  where the host can flush, renamed, and ending in a trailer with the count, the SHA-256 and the hash of
  the member's previous segment. Naming a segment by its counter range makes republication idempotent.
- **Peer repair**: any member that applied a verified segment may republish it verbatim into the author's
  folder; the bytes are identical, so a carrier has nothing to resolve.
- **Forks.** A member that finds two valid segments for one of its dots, valid segments under its own id
  that it never wrote, or a peer acknowledging more of its log than it has, **fences** that member id:
  both branches are kept as evidence, the id writes no more, and the device rejoins as a new member. A
  machine-local marker (§3.2) catches a restored state before it can reuse a counter; a restored virtual
  machine, whose marker was restored too, is caught by the fork rule.

### 27.3 Who carries what

| | `files_sync: carrier` | `files_sync: plainkeep` |
|---|---|---|
| Markdown records and assets: bytes | The sync service; arrivals update the index, **never the log** | Operations and content-addressed objects in the log |
| Markdown records: intent (`create`, `move`, `delete`, `restore`, `resolve`, `revert`) | Operations in the log | Operations in the log |
| Table records | Operations in the log | Operations in the log |

- **A causal base only from a writer that knew it.** A `put` carries the value it supersedes only when the
  engine or an integrated editor actually read that value. Finder, vim, git and every other writer that
  is not integrated never carry a base: their bytes become a sibling, never an overwrite. Looser rules
  ("the last bytes the engine saw") lost writes when a stale editor buffer saved, in 4 to 9 of 300 test
  histories. The cost is visible: an edit made in another tool, concurrently with another device, shows
  as a conflict.
- **Carrier conflict files** (Syncthing `*.sync-conflict-*`, Dropbox `* (… conflicted copy …)`, and the
  others the suite lists) that carry the id of an existing record become values of that record, kept in
  custody, so a cleaner or a sync exclusion that removes the visible file leaves the value intact.
- **iCloud Drive keeps the losing side of a conflict as a hidden file version** (`NSFileVersion`), not as a
  file: nothing appears in the folder, and the only local signs are the item's unresolved-conflicts flag
  and an attribute change. One Mac rewriting one file every 0.5 s produced such a conflict twice. On
  iCloud the engine checks that flag whenever a record's attributes change, imports each unresolved
  version as a sibling held in custody, and only then marks it resolved. iCloud's `* 2.md` files are name
  collisions between devices and are handled like any other carrier conflict file.
- **git's `merge=union` is unsupported on record files**: it turns a header conflict into a valid record
  with the other side's header lines in its body, and no markers.
- **Assets in managed mode** travel as content-addressed objects: a file not yet fetched is
  *unavailable*, and is verified by size and digest when it is.
- A carrier that keeps only the last version of a file loses concurrent edits whatever the format does;
  the suite names which services keep concurrent versions.

### 27.4 Absence is an observation

A file that is gone is **missing**.
- **In carrier mode, a missing file never becomes a delete.** It is a review item. The sync service has
  already removed the file on every device, so nothing stays visible; what a person confirms is only that
  the record stays deleted. An acknowledgement that a peer scanned says nothing about what it found, and
  Finder, git, Obsidian with the plugin off and the carrier itself all move bytes without logging anything
  first: in 0.7 a one-file sync exclusion produced a tombstone on every member while two of them still had
  the file.
- **One item per record per absence episode.** A record that comes back and leaves again with the same
  last bytes reopens its item rather than adding one.
- **An unreadable file is not an absence.** A file that no longer parses (a git conflict marker in its
  header, a half-written file) at the path that last held record X still holds X: X is neither missing nor
  deleted, and the item is `unreadable`. A body that holds a complete git conflict block (lines beginning
  `<<<<<<< `, `=======` and `>>>>>>> `, after removing a trailing CR) parses, and raises a
  `conflict-markers` item; a lone `=======` is a setext underline.
- **A placeholder is present, never missing.** A file that a cloud provider evicted (`SF_DATALESS` on
  APFS, iCloud's Optimise Storage) is *unavailable* (Core r10 §4.7).
- A replicated `delete` comes only from **explicit intent**: a delete through the engine or a plugin that
  sees it happen (Obsidian's own delete event counts), or a **carrier adapter** that reports
  authoritative per-file deletion events. An adapter pairs the two halves of a rename when it sees them,
  treats a removal as a move when the id survives in the carrier's own index, skips events whose bytes a
  delete already lists, and turns a batch above the mass limit into one review item.
  - **iCloud Drive has no adapter.** It gives an ordinary process no actor on file events and no readable
  index, so on iCloud every missing file is a review item. A Finder delete there is a move into iCloud's
  trash (one rename event, the same inode), so **a rename event alone is never a delete**, nor a rename.
  Excluding a folder from iCloud after its first upload deletes it on every other device, where it arrives
  as an ordinary absence; the engine warns before that happens.
  - **git** offers an adapter as an open question: `D` entries of `git diff --name-status` between the
  old and new commit of the same branch (a pull, a merge) as authoritative deletions, `R` entries as moves.
  A branch switch stays a context switch either way.
- **In managed mode** the engine owns the bytes, so an absence can become a delete under these
  conditions: a stable context and a stable inventory (Core r10 §4.7), the id missing from a complete
  inventory, settled, not a folder that vanished, not a mass absence (more than min(20, max(3, 2% of the
  records))). The delete carries the causal context of the moment the absence was **first seen**, so it
  never deletes a restore or an edit it never saw.
- **Old bytes coming back** that a live tombstone lists leave the index and wait as suspect.
- Measured cost: about 2.4 review items per history with four Finder deletes (model); 37 items over 23 git
  scenarios with the stable-inventory rule, against 113 without it.

### 27.5 How values combine

| Part | Combines as |
|---|---|
| A header key | Keeps every concurrent value; a value whose context covers them replaces them all |
| A **coupled unit** | One register: `kind` with the properties scoped to kinds; each sealed section with `sha256`; `file` with `file_sha256`, `media_type` and `bytes` |
| The body | Concurrent bodies are all kept |
| An `append_only` section | The union of its lines, each identified by its trailing ` ^id`, ordered by leading date or time, then id |
| **A canvas, a drawing** (JSON Canvas, Excalidraw) | **One whole-document value**; concurrent versions are siblings. Per-node merging produced 1,017 invalid canvases in 2,500 random histories (215 dangling edges); whole documents produced none, and ended with 2 to 4 siblings in most of them, which a person resolves |
| Existence | `create`, `put` and `move` keep a record alive; a `delete` removes the values it names; a value it did not see survives it; a `restore` supersedes the delete it names |
| An owned file | Its bytes behave like a body |

After combining, the record is **validated**; a combined record that would be invalid is a record-level
conflict.

### 27.6 What a copy shows, and how conflicts end

What a copy shows is a pure function of the combined values, identical on every copy.
- **Each value has a depth**: one more than the deepest value it supersedes. A copy shows the deepest,
  and among equals the greatest by canonical rendering (header keys) or by SHA-256 (bodies), so a person
  who fixes a typo in the shown version keeps seeing their edit.
- Every other value is a **sibling**, shown as a conflict copy at `<slug>--conflict-<sid>` with
  `conflict_of: "[[slug]]"`, the id `<id>--<sid>`, and `conflict_from: <member>` **only** when an
  authoring dot establishes where it came from (a carrier's conflict file never gets one, and device
  names are not written into shared metadata). `sid` is the first 16 hex characters of the value's
  SHA-256, extended by 4 while it collides. The conflict path must fit the path limits of §17.
- **Saving resolves nothing.** A conflict ends only through `resolve`, which names the siblings the
  person saw. Deleting a conflict copy through the engine is a resolve; a conflict file removed by a
  cleaner or a sync exclusion is not.

### 27.7 Checkpoints and pruning

- A **checkpoint** is a set of chunks of at most 4 MB **decoded**, applied row by row as they decompress,
  with a manifest naming each chunk's hash and its coverage: the uids it contains. A checkpoint holds
  live values, removal context, tombstones, membership and revocations.
- **The loaded image** of a copy is the newest verified checkpoint of each member, plus every retained
  operation outside its coverage.
- **Custody.** A member takes custody of a checkpoint when it holds it durably, and releases custody of
  one only when it holds a newer checkpoint that covers it. **Segments are pruned once a checkpoint that
  covers them is in the custody of one durable, active peer**; members that lag behind fill their gaps
  from that checkpoint. A phone never counts as a custodian, so a vault of phones alone never prunes. In
  0.7, pruning waited for receipts from every member, which almost never happened (16 compactions in
  3,000 histories), and a receipt from a phone that then lost its snapshot lost 250 of 250 rows; with
  custody, compaction ran tens of thousands of times and lost nothing.
- **A save has four states**: *written*, *durable*, *received* by a peer, and *checkpointed* (inside a
  checkpoint in a durable peer's custody). *Durable* means the file's bytes **and its name** reached the
  medium: on Linux the file and the directories its rename touched were fsynced (on btrfs a file fsync
  does not make a rename durable: acknowledged steps came back after simulated power cuts until the
  directories were synced); on macOS a full flush (`F_FULLFSYNC`) and the same directory syncs. A host
  without a flush (Obsidian's mobile adapter has none) promises *written*, and says so, as does any vault
  on FAT32 or exFAT, which lost acknowledged data under every variant of the power-loss test.
- **Segments and checkpoint chunks are written as `<name>.part`** and renamed; readers never open a
  `.part` file. On an iPhone, 23 kills (8 in the middle of a write) never tore a final name.
- **Agreement**: copies exchange a digest of their causal state, tombstones included; a mismatch triggers
  an exchange of checkpoints.
- Aliases are released, and a retired member's segments removed, under the same custody rule.

### 27.8 Path changes and late edits

A change of path for many records (a collection renamed, a path template changed, types merged, a retype)
is **one ordinary plan of verified moves**, in both modes (§20). No cohort promises it and nothing waits for a
phone in a drawer. What makes it safe is that ids are stable and every move remembers where the record was.
Tested in `proto/review5/sync/`; S1–S9 name the amendments the tests made.

**The `former` chain** (S1). Every move of a record carries `former`: the record's earlier paths, each with
the SHA-256 of the bytes moved away from it (at most 16, oldest dropped first), copied forward by every later
move and kept in checkpoints. A file whose id names a live record and that sits at a path in its `former`, or
at the destination of a concurrent move, is judged against the record's copy at its current path:
- bytes equal to the hash recorded **for that path**, or to the current copy: a **stray** (the carrier
  brought an old copy back);
- otherwise, when the current copy still has the bytes recorded for that path: an **edit** of the record,
  applied at its current path (an offline device saved the old file after the move);
- otherwise: a **sibling** (§27.6), because both sides changed.

In every case the stray path is cleared through custody. The base is the hash recorded for that path, not
the record's current base, or an edit made between two moves would be overwritten. Measured: 50 records moved
from `docs/` to `wiki/` while a phone held 5 offline edits at `docs/`. 0.9's rules applied to plain moves left
every edited record twice on every replica (15 duplicate ids), `docs/` back, and no attention item. With
`former`: 0 duplicates, 0 old paths, 0 lost. 3 late edits applied as edits, and the 2 records another device
had also edited came back as siblings. A→B→C while offline, four months offline with compaction, and
concurrent renames in both directions were all clean.

**Concurrent locations are resolved for the collection, not the record** (S2). The folder is the one the
shown contract names. The slug is the one a move changed relative to the paths both histories share (ties:
the greater plan id). The engine that resolves them logs one move superseding all. A record of the type in
one of the contract's former folders, whose location the log does not dispute, is moved by a follow-up plan
by any engine that sees it, and the folder of every conflicting version of the contract counts as a former
folder. Resolving a conflict on a contract's path is itself a path plan. (Resolving per record, as 0.9 did,
split one collection 16 and 14 between two folders and left 834 records misplaced in 80 of 100 histories.)

**A copy the log does not explain yet is held** (S3). In carrier mode the bytes and the log travel
separately, so a copy of a record that the log does not explain is held for a settle interval (four scans)
before it becomes a `duplicate-id` item, and the item closes itself when the log later explains the copy.
Without the hold, 308 of 473 such items were for copies the log explained a few scans later.

**Size** (S4). A plan's outbox spans as many consecutive segments as it needs, and a peer may apply part of a
path plan before the rest; this is safe because each move is judged per record (a 100-record rename exceeded
one segment's 64 operations). A delete lists the hashes of the record's last 32 values and its live
siblings, not every hash ever seen (a record saved about 100 times could not be deleted under the 4 KiB
operation limit).

Measured over 200 random histories: 0 violations, 0 silent duplicates, 0 misplaced records. 249 duplicates
remain, each with a `duplicate-id` item, all from Finder moves racing engine moves (0.9's baseline: 1,770
silent ones). Managed mode needed nothing new: its moves are already values in the log.

### 27.9 Defaults that age out

Every outcome that waits for a person is an attention item (Core r10 §4.8). Two of them have defaults that
apply when nobody answers, and **a default never states something a person did not see**:
- **An absence in carrier mode** ages out to *stays deleted* (a logged delete) after 30 days **only when no
  other member has reported the record present since the absence began**. Members publish the ids they hold
  (present, not missing) with their acknowledgement. Otherwise the item closes on that device and logs nothing
  (S8: as first written, a file one device had excluded from sync for 50 days aged out and was deleted on every
  device).
- **A sibling nobody looked at for 30 days** closes its item and logs nothing: the shown version stays shown
  and the sibling stays a value in custody. No default may log a `resolve`, because a resolve states that a
  person saw the siblings (S9).

Measured over a year of ordinary carrier use (about 400 records, a person answering weekly), items raised
per month on the main desktop: absences 4.0, conflicts 22.0 (on 14.8 records), duplicate ids 0.1. With weekly
answers the queue stays at 0–5 open. With nobody answering, open items grow to 41 absences and 163 conflicts by
year end without ageing; with these two defaults absences stay at 3–5, conflicts at 5–40, and nothing is
deleted that a member still had.

## 28. Capability `tables`

Records of a type whose contract says `storage: table` are rows in `vault.sqlite`, a SQLite 3 database
that each copy keeps for itself as device state (§3.2). A reader without this profile reads every file
collection and reports table collections as unavailable.

**When to use it.** Files, with a rebuildable SQLite index, is the default for every collection, and it
carries the format's strongest promise: any editor, any tool, any backup. Authoritative tables are a
**narrow opt-in** for dense collections that are imported or generated and queried as data (saved posts,
transactions, measurements, logs), where editing in a Markdown editor is secondary. Notes, tasks,
research, projects, captures with important files, and manuscripts stay files. Converting a collection
in either direction is a transition (§29), and a verified portable export (§31) always exists.

### 28.1 Schema

**Appendix B is the complete schema** (`tables/1`): there is no other DDL. In summary:
- `records(id, slug, path, scope_key, name_key, package, header, body, hash, rev, …)` with generated
  `type`, `title`, `kind` and `status` columns. **Identity is enforced by the schema**: `id` is immutable,
  and the header's `id` is text and equals the row's. **A part's package is placement**, a column,
  never a header key, so moving a record between encodings never changes its hash or revision.
- `pk_names` and `pk_folders`: the name registry of §8.2 for both encodings, with aliases and assets.
- `pk_external`: external ids, their claims and their tombstones (§13.2).
- `pkf_meta`: the database's identity and state, as data: profile `tables/1`, format, vault id, epoch,
  and the intake policy. SQLite's `application_id` and `user_version` are advisory only: a `.dump` drops
  them, and changing them is invisible to an open engine.
- `pk_inbox`, `pk_tokens`, `pk_status`: the interchange (§28.2).
- Views: `pk_fields` (convenience SQL values; numbers may become floating point above 2^53) and
  `pk_fields_exact` (exact decimal text, never passed through a binary float), plus `t_<type>` and
  `t_<type>_exact` per type. In 0.7, `json_extract` turned `12345678901234567890` into a float.
- **The content hash and the revision are the same in both encodings**, tested on vectors shared by two
  implementations.

### 28.2 Only the engine writes; everyone can submit

Every engine-owned table is guarded by triggers that call `write_through_pk_inbox()`, a function only the
engine's connection registers, as an innocuous function (`SQLITE_INNOCUOUS`). Any other connection reads
everything, and any statement that would write an engine table fails before it runs.

**Other tools write through the inbox**, with nothing but SQL:
1. read the record's token from `pk_tokens`;
2. insert a row into `pk_inbox`: `op` is `create`, `put`, `delete` or `move`; `request` is one JSON object
   (`create {slug, header, body?, package?, claim?}`, `put {header, body?}`, `delete {}`,
   `move {slug?, package?}`), at most 1 MiB; unknown request keys are refused, so a misspelt field never
   drops data silently;
3. read the outcome from `pk_status`, by inbox number or by idempotency key: `pending`, `applied` with the
   new token, or `rejected` with a reason and the current token.

- **A `put` never changes placement**; a new slug or package is a `move`, and the old name becomes an
  alias. Plans that span rows and Markdown files are not offered through the inbox.
- **Idempotency** is scoped to a principal and a key: the same request again is ignored when it is
  inserted, and a different request with the same key is refused when it is inserted. Across devices,
  duplicates are prevented by deterministic ids (§13.2). `principal` is a label, not an identity.
- **Intake is an explicit local policy**, off by default and allowed per operation. While it is off,
  requests stay pending and visible.
- In the test, the `sqlite3` command-line tool alone could create, put, move and delete records.

### 28.3 Tokens

A token names the record's id, its revision, its placement and the vault's epoch. A write whose token is
stale is refused with the current token. A path-only change (a move, a relocation) makes a token stale
even when the revision did not change. An operation that arrives through replication (§27) is never
refused for its epoch: it is imported (§29.3).

### 28.4 Verification and repair

- On open, **before** registering its function, the engine compares the database's schema with a
  database it builds itself from its own copy of Appendix B, and repeats the check whenever SQLite's
  `schema_version` changes during a write. A stored fingerprint is not enough: a tool, or a careless
  recovery, can re-bless one, and in 0.7 a row re-hash left a dropped guard missing.
- Any difference makes the database read-only until **repair**: a fresh database built from the
  expected schema, data copied and re-validated, the damaged file kept beside it, the epoch raised so
  every earlier token is stale, and rows whose stored hash no longer matches their content reported as
  "changed outside the engine".
- A host that cannot register an innocuous function may enable `trusted_schema` on the engine's
  connection only after verification passed: with an unverified schema, a planted trigger rewrote a
  record in the test.
- **Feature probe**: JSON functions, the `->` operator (SQLite 3.38 or later), generated columns and FTS5.
  A build without them opens the database read-only and says why.
- The guard stops accidents, not tampering. A tool that impersonates the engine and recomputes every
  revision is indistinguishable from it.

## 29. Transitions

A **transition** changes how records are stored or read, all at once: moving a collection between files
and rows (with `tables`), and upgrading the format or a profile. **A change of a type's name, folder or path,
a merge of types, and a retype are plans, not transitions** (§20, §27.8): ids are stable, so they need no
cohort of devices to agree. (0.9 made them transitions; a phone in a drawer could block a folder rename, and
in carrier mode the collection vanished from editors during the cutover. Round five, R33.)

### 29.1 Transitions

A backup is not a transition: it changes nothing (§31). A transition is a record in `plainkeep/transitions/<id>.md` plus `transition` operations in
the log, and carries the new epoch, the inventory, the preconditions, the mapping and its coordinator.

### 29.2 One lineage per vault

- **Transitions form one chain.** Each names its **predecessor** transition and the **frontier** of
  operations it was planned against. A member refuses to propose a transition while its predecessor has
  anything in flight.
- **Admission.** A proposal becomes the next transition when every member of its cohort (frozen when it is
  planned) has promised it, each promise read back from that member's own log. A proposal whose cohort
  lost a member that never promised is void and is planned again.
- **Two proposals made offline**: an admitted proposal wins; otherwise the lower transition id wins. The
  other coordinator withdraws and members promise again. In 0.7, two disconnected members could each
  activate a different epoch-4 transition.
- **A lost coordinator**: once it is retired (§27.1, which fixes its frontier), the lowest-named member of
  the cohort becomes the successor and decides activation or abort **from published state only**.
  Without a fixed frontier, a late decision of the old coordinator could contradict its successor.

### 29.3 Phases

1. **Plan**: scan every reference; check every precondition. A destination that exists is a refusal
   before anything moves.
2. **Stage**: write the new objects with no-replace; nothing staged is live. A format upgrade sets
   `format: migrating`.
3. **Activate**, on each member, only when it holds **every operation up to the frontier** and recomputes
   the target state's digest. A file of the same id in the new projection does not count: its content
   must be the transition's (in 0.7 a foreign file satisfied the inventory and was served). Late values
   are imported before the member flips; which projection a member serves is its own durable state.
4. **Retire the old projection** only after every cohort member acknowledged activation.
5. For a format upgrade, **set the new `format` last**.

**Late edits.** An edit made under an older epoch that arrives after activation is mapped and imported:
an operation against the base it names; file bytes as a sibling that supersedes nothing.

### 29.4 Abort, and carrier mode

- Before anything was written under the new epoch, rollback restores every source and removes only what
  the transition created, byte for byte. After that, an abort is itself a transition, decided by the
  coordinator or its successor.
- **Live transitions need values in the log**, because activation recomputes the target state. In
  `files_sync: carrier` the bytes are not in the log, so transitions there are **conversions**: first an
  exclusive cutover (the collection folder is renamed into a conversion area in one step), then export and
  verification from the cutover copy, then the new projection; edits that arrive late come back as
  siblings. Exporting first and cutting over second failed loudly under a steady writer in every trial;
  cutover first converted 45 of 45 with nothing lost. During the cutover the collection is not visible in
  editors.

# Part V — Around the format

## 30. Versions

`<major>.<minor>` for Files and separately for each profile and for each library type (`note@1`). From 1.0,
minor versions only add. Before 1.0 a minor version MAY move or rename, and lists how to migrate (§33).

## 31. Mappings, exports and backups

- **To OKF** (v0.3): `type` maps to `type`; review attestations map to verification events with their
  projection digest, so a copied review is never presented as current for a changed record; citations
  map to `sources`, with the target id; wikilinks become bundle-absolute Markdown links; `checked` +
  `volatility` map to `stale_after`.
- **JSONL**: one record per line, `{"header": {...}, "body": "...", "path": "..."}`, lines sorted by `id`.
- **Bundles**: a zip or SQLite Archive holding records as files plus their assets.
- **Three exports**, each with a restore test in the suite:
  - **portable**: the records as a plain Markdown tree, table records included, wikilinks optionally
    turned into relative Markdown links, which opens in any editor and renders on GitHub, MkDocs or
    Quartz;
  - **backup** (§31.1);
  - **publish**: a chosen subset, rendered **from one pinned snapshot**. Publishing computes the
    dependency closure (embeds, assets, canvas nodes and backgrounds, transclusions, query results,
    header values, cached summaries) and re-checks the records it includes as well as those it excludes.
    By default it is all or nothing: anything in the closure that the engine's policy withholds (Core r10
    §5) refuses the whole publish, with the path that reached it. Content that can emit references at render time (Dataview queries, Templater
    templates, iframes) refuses the publish unless it is resolved first.

### 31.1 Backups

A backup is a **pinned, verified read**, not a transition: it changes nothing shared.
1. **Pin** after the engine has caught up (its queue of observed changes drained), recording the index's
   hash of every file and row, and the log frontier. Log pruning and custody release wait while the pin
   exists.
2. **Capture** every file, then verify each capture **against the pinned index hash**, not against the
   file's size and timestamps: an in-place edit that kept the size and restored the modification time
   passed 0.7's checks, and so did an append. Captures are content-addressed, so a retry reuses every
   capture whose hash the new pin still names and re-reads only what drifted. Clones (`clonefile` on APFS)
   make capture of large files instant; they are not a snapshot of the whole set.
3. A bounded number of retries, then **a loud failure**. Never a silently inconsistent backup: in the
   test, 240 backups under adversarial writers gave 209 consistent restores, 31 loud failures and no
   silent inconsistency, against 27 silent ones in 120 under 0.7's rule. A vault with a constant external
   writer needs that writer paused, or a volume snapshot, to back up.
4. **The backup is published like a segment**: every captured file and directory fsynced, the attempt
   folder renamed to its final name, the parent fsynced. Without those flushes a returned backup was
   missing after a simulated power cut in 27 of 272 states, once present under its final name without
   verifying; with them, in none of 861.
5. The manifest separates user data, recoverable local state and machine credentials, with a checksummed
   inventory in the manner of BagIt (RFC 8493). **A restore verifies the manifest first, starts a new
   member identity, and restores no credentials.**

## 32. The conformance suite

Shipped with the format and normative.

- **The Files conformance kit** (`proto/review4/files/kit/`): 1,340 vectors with expected outputs as data,
  covering the header grammar (all 18 error codes), the canonical form, revisions and external ids, name keys,
  link extraction and resolution, fragments, globs and adoption. Two independently written implementations and
  a minimal standalone reader pass it; the standalone reader has no Markdown parser and covers the 1,171
  vectors that need none. The kit refuses to build unless both implementations agree on every vector.
- **Round five's vectors** (`proto/review5/`): the slug fold (§17; `Grandma's Soup` → `grandmas-soup`, `???` →
  `untitled`, `CON` → `con-2`), arrival ids, duplicate-id keepers, membership from bytes, arrival and naming
  cases, bare-name resolution without precedence, bindings, the plan gate, the library's contract checks,
  behaviour keys, retype and period ids.
- **Differential corpora**: 240,000 generated headers and 224,281 generated link cases with 0 disagreements
  between the two implementations; deliberately injected bugs are caught.
- **The pinned Unicode 15.0 table** for slug characters and case folding, and name vectors across scripts.
- **Table vectors**: Appendix B as executable DDL, inbox requests with their expected outcomes, revision and
  external-id vectors checked in two languages.
- **Obsidian fixtures** (the `obsidian` convention): link resolution and write fixtures produced by the
  Obsidian CLI on the version named.
- **Histories** with their expected outcome: operation logs (forks, rewinds, carrier exclusions, phone kills,
  compaction), path-change plans with late edits, write-owner races, transitions, backups under adversarial
  writers, canvas conflicts, review projections and drift cases.
- **Export restore tests** for portable, backup and publish.
- **The library** (`proto/review5/library/`): every library type as a type record, checked alone, in every
  pack and in random subsets.
- **Real-host records** (`proto/real/`), cited by the rules they ground.
- **To regenerate before 0.10 is final**: the kit's expected outputs for the 35 link vectors whose outcome R28
  changes (29 lose `shadows-folder-scoped`, 5 resolved in their own folder scope are now `ambiguous` with a
  vault-scope record of the same key, 1 ambiguous result gains vault candidates; every change is classified in
  `proto/review5/files/RESULTS.txt`), and the header vectors for lone-CR headers (W49).

## 33. Changes from 0.9

All of these answer the [fifth review round](../pages/23-review-response.md); the R-numbers name its
decisions, and F1–F16, L1–L3 and S-numbers the amendments its tests made (`proto/review5/`).

| Change | Evidence |
|---|---|
| **Rebuilt in tiers**: Files, Types, Conventions, Capabilities, Around; a table of what an ordinary vault uses; *profile* means one convention or one capability, and types are not profiles (R37) | Both reviewers: the optional machinery read as foundation, and *profile* meant three things |
| **§12, the life of a record**: what a file is, first run, create, arrive, enroll a batch, edit, retype, rename and move, retire (R26) | Sol 1, Fable F1, F6: Cmd+N and an agent's file were strays with no way in (reproduced: 5 failures on 0.9) |
| **A file is a record when its header has a string `type` and `id`**, read from bytes alone; a missing contract is `type-absent`; one duplicate-id keeper rule; a contract claims its folder only when `status: active` (R27, F1–F3, F12) | Sol 3: a fresh copy saw an enrolled file as unenrolled, and a new contract turned an adopted file managed (reproduced) |
| **Arrivals** in active collection folders, at the root or in the new-note folder are enrolled by one plan; ids derived from bytes; titles from `title`, `# `, the file name or the first line; renamed arrivals keep their old name as an alias and their links are rewritten; plugin files and repository convention files left alone; everything else waits as an attention item (R26, F4–F11, F14) | 24 record tests; without F11, Obsidian's link-first flow broke the link; without F4, two devices conflicted |
| **One slug fold**, with vectors; a contract's `slug` template; the smallest free `-2`; engine-chosen names free in every scope that could see them (R26, F6, F15) | Fable F8: a second `Weekly sync` had no name; an engine-chosen `ideas` made an adopted wiki's links ambiguous |
| **Resolution never prefers a scope**; bindings report `became-ambiguous` and `retargeted` with a repair; the engine writes path forms across scopes; `shadows-folder-scoped` removed (R28, F16) | Sol 4: a discovered sibling silently took a link (reproduced); 35 of the kit's link vectors change outcome, each classified |
| **Drafts are normal**: unresolved body links are diagnostics; a plan is refused only for faults it introduces, on records it writes or on typed relations (R29, F13) | Sol 1: an unrelated draft link refused filing a source (reproduced) |
| **Types are data**: behaviour keys `slug`, `frozen`/`frozen_from`, `unique`; kind scopes on statuses, required, `append_only` and `max_words`; `kind_fixed` and `{kind}` removed; a contract is valid on its own, with `type-absent` and near-duplicates as warnings; a frozen record cannot be retyped (R30, L1) | Decision and invoice rules lived only in prose; correcting a source's kind moved it; every 0.9 type failed alone |
| **The library**: a catalogue installed a type at a time, with a starter set and packs; vault copies authoritative, upstream offered as diffs; `note` absorbs `doc`; areas through `projects` on project, person and organization; area statuses without `done` (R31) | Each 0.9 profile failed alone (knowledge 11 findings, action 19, media 4); 0.10: every type, pack and 3,000 random subsets pass |
| **No reserved names**: `types/` is folder-scoped (R32) | 48 words were reserved, among them `agent`, `skill`, `prompt`, `tool` |
| **Journal entries** named by `{period}` with ids derived from the period (L3) | A laptop and a phone each creating today's entry offline made two records with one name |
| **A path change is a plan**, with the `former` chain, collection-level resolution of concurrent locations, a hold for copies the log does not explain yet, and multi-segment plans; transitions only for files ↔ rows and format upgrades (R33, S1–S4) | 0.9's rules: 15 silent duplicate ids for 5 late edits; a transition blocked 300 of 300 rounds by one silent member. 0.10: 0 silent duplicates in 200 histories |
| **Defaults that age out** without stating what nobody saw (R36, S8, S9) | The staged 30-day default deleted a record on every device that one device had only excluded; conflicts grew to 163 unanswered |
| **Conventions split from types**: `evidence` split from `knowledge`; `note` kind `claim` holds the atomic-note discipline; JSON Canvas moves to `media`; derived-text provenance in the fence's info string; the journal line is one per run (R35, R37) | Fable §4: eight header keys per extracted record; the kernel wrote the journal |
| **The LLM wiki** as a recipe on existing types (R38) | Sol 7 |
| **The write fence**: an unknown capability fences the vault; an unknown convention fences only records whose type uses it (R37) | Sol 6 |
| **Adopted files keep their names** (§8.1) | Fable F2: 0.9 required a valid slug and forbade renaming |

**Migrating a 0.9 vault.** Set `format: "0.10"` and the profile versions; add `inbox` if the inbox is not
`notes`. Content hashes, revisions and ids do not change.
- **Contracts**: write `status: active` into every contract whose folder holds only its records; merge `doc`
  into `note` (a plan that retypes every doc, `docs/` → `notes/`, kinds kept, statuses kept, `contested` dropped
  in favour of the derived state); remove `kind_fixed` and `{kind}` (sources move from
  `sources/<kind>/<yyyy>/` to `sources/<yyyy>/`); add `slug`, `frozen`, `frozen_from`, `unique` and the kind
  scopes from the library; add `library:` to each contract that came from it. Each is one plan, previewed.
- **Records**: none change. Files 0.9 called adopted-but-unenrolled that already have a `type` and an `id` are
  records now; the migration lists them. Journal entries keep their ids (a derived id is only for new ones).
- **Links**: run the bindings once; each link 0.9 resolved in its own folder scope and 0.10 finds `ambiguous`
  is reported with its path-form repair.
- **Manifest**: `epoch` becomes optional; the `unmanaged` list gains the repository convention files and the
  host's template folder.

## Changes from 0.8 (in 0.9)

All of these come from the [real-world test run](../pages/21-real-world-tests.md) (`proto/real/`); the
W-numbers name the findings.

| Change | Evidence |
|---|---|
| Device state in a git checkout lives in `<git-dir>/plainkeep/`; the context id in `branch.<name>.plainkeepContext`, a detached HEAD's in the git directory, a rebase's in the branch being rebased (W37, W38) | `git clean -x` deleted `.plainkeep/` with no sign; a branch rename and every rebase step became a new context |
| On iCloud, device state always lives outside the vault; exclusions only before the first upload (W22) | Excluding an uploaded folder deleted it from the server, 3 of 3 |
| Whether a folder is replicated is asked of the system (W23); no database in a replicated folder (W24); no engine state on FAT32 or exFAT (W34); outside means the vault's volume (W21) | `~/Documents` was not synced but the path said "outside"; iCloud uploaded `-wal` mid-append; FAT and exFAT lost data under every power-loss variant; custody fails across volumes |
| §14: scratch files are never records, and nothing acts on an empty or missing file until a settled re-read; extended attributes are never part of a record (W44, W47) | Typora parks the old bytes as `name~.md`; Cursor's file is empty for under a millisecond; vim dropped attributes 29 of 29 |
| §16.3: iCloud's hidden conflict versions become siblings; `merge=union` unsupported (W26, W42) | A real iCloud conflict left no file in the folder; `merge=union` made valid records with the other side's header in the body |
| §16.4: unreadable files and conflict markers are not absences; one item per episode; placeholders are present; no iCloud adapter; a rename event alone is never a delete (W25, W27, W41) | git conflicts and half-written files looked like absences; iCloud gives no actor and its trash is a rename |
| §16.7: *durable* includes the directory sync; segments and checkpoint chunks written as `.part` (W14, W30, W32) | btrfs brought acknowledged steps back after power cuts; 23 kills on an iPhone never tore a final name |
| §20: Obsidian's editor, renames, Canvas, Excalidraw, Linter, Templater, Properties, Bases and resolver as measured on 1.14.4 and 1.15.1; Excluded files still offers link suggestions (W1–W12) | Saving first turned 30 of 30 garbled merges into 40 of 40 clean refusals; 41 of 70 resolution fixtures agree |
| §20.1: measured rows for Typora, Cursor and vim (W48, W49, W52) | Typora overwrote engine changes 24 of 24 within a second of its save |
| §22.1: backups published with flushes; a restore verifies first (W33) | 27 of 272 crash states lost a returned backup; 0 of 861 with flushes |
| Appendix A H1: a lone CR ends a line (W49) | Editors normalise lone-CR files, which under 0.8 had no header |
| **The type library completed** (folded in on 28 Nov): every type has a meaning, neighbours and a template; `doc` replaces `report`, `organization` replaces `company`, `book` becomes a source kind; `decision`, `manuscript` with `chapter` parts, and `invoice` added; `meeting` moves to the `action` profile (formerly `work`); new source and journal kinds; shared properties; §8.6, adding and changing a type; the package key `members` becomes `parts` | `proto/library/`: the first 0.9 library had 8 collisions (`book` both read and written, `author` shadowing a core key, a day and a week entry on one path, an undefined `doc`, `members` reusing a built-in word, `superseded_by` with two datatypes), and 16 of 21 types stated no meaning; the amended library has none |
| **One vault for all of life**: the `work` profile renamed `action`; areas say which part of life a record belongs to; the `sensitivity` key and §12.2's privacy rules removed from the format and left to engines (folded in on 28 Nov) | The owner's decision: a meeting or a task has the same lifecycle at work and at home, and what may leave the machine is the reading tool's policy |

**Migrating a 0.8 vault**: set `format: "0.9"` and the profile versions. Content hashes, revisions and
records do not change. Device state moves where §3.2 now says (into the git directory in a git checkout;
out of the vault on iCloud, on FAT32 or exFAT, or wherever the system reports replication), and the
context id moves into git's config. A file with lone-CR line endings, which 0.8 reported as `no-header`,
is now read as a record.

**The library changes** are transitions (§21) in a vault that uses them: `reports/` to `docs/` (`type:
doc`; a report of kind `log` becomes an entry or a doc of kind `reference`), `companies/` to
`organizations/` (a person's `company:` becomes `organizations:`), `books/` to `sources/book/<yyyy>/`
(a book's `author` becomes `creators`), journal entries from `<yyyy>/<mm>/<date>` to `<yyyy>/<slug>`, and
the contract key `members:` to `parts:`. The profile `work@0.8` becomes `action@0.9`. A `sensitivity` key
stays as an ordinary key, which an engine's policy may match.

## Changes from 0.7 (in 0.8)

All of these answer the [fourth review](../pages/19-codex-review.md); the decisions and tests are in the
[response](../pages/19-review-response.md) and `proto/review4/`.

| Change | Evidence |
|---|---|
| **PKF Files closed**: Appendix A grammar, a purely lexical BARE rule, an AST link resolver, adoption as a state machine, glob precedence, symlink and volume policy; Part I shrinks; the conformance kit | 0.7 and its own codec disagreed on 19 header cases; the YAML-reader quoting rule wrote 8 values YAML 1.1 misreads; 10 link cases had no single answer. Two implementations now agree on 464,281 cases |
| **Revision uses the slug as written (NFC)**; **one external-id formula** with a named claim (`claim-required`) | The same record had two revisions; the spec and the prototype computed two ids for one email |
| **Carrier mode never turns absence into deletes**; carrier bytes never become log operations; bases only from integrated writers | A one-file exclusion produced a tombstone everywhere; 60 of 200 trials lost a value to an arrival logged as `put` |
| **Operation uids** (dot + content hash), fork fencing, a machine-local marker, custody-based pruning, decoded-size chunks | Copied state made two valid chains that digests called equal; a phone's lost snapshot lost 250 of 250 rows |
| **Retirement as a ceremony**; **one transition lineage** with admission, a tie rule and a successor; activation by recomputed target state, so live transitions only in managed mode; carrier conversion with cutover first | Two offline transitions both activated; a lost coordinator left nobody able to decide; 0.7's rules broke 154 of 300 random histories |
| **Backups as pinned reads** verified against the index hash, content-addressed retries, new member on restore | 27 of 120 backups were silently inconsistent; now 0 of 240 |
| **Tables as a narrow opt-in**, Appendix B as the complete schema, the inbox any SQL tool can use, tokens and status views, exact views, verification against the engine's own schema, repair | No SQL client could use 0.7's published inbox; a dropped guard survived recovery |
| **Device state outside any folder a sync service replicates**; context id and lock key split | `~/Documents` and iCloud Drive cannot exclude `.plainkeep/` |
| **Three named projections**; `vp2` and `ev2`; redaction and purge; canvases and drawings as whole documents | A nested claim changed without un-reviewing; 1,017 of 2,500 per-node canvas merges were invalid |
| **Remote-capable modules get only public input**; revocations remembered outside the vault; publish from a pinned snapshot | Private text leaked through a "fresh instance"; a restore brought a revoked grant back |
| The `obsidian` profile names the version it was tested on; Excluded files only with consent; other editors listed | 0.7 claimed a 1.15.1 run that did not happen |

**Migrating a 0.7 vault**, as a transition in managed mode or a conversion in carrier mode:
1. Set `format: migrating`.
2. Recompute revisions with the slug as written; content hashes do not change.
3. Tables: rebuild into the Appendix B schema; move `package` from headers into placement; record the
   claim of every derived id (where the claim cannot be determined, keep the id and record it as explicit).
4. Device state: move `.plainkeep/` outside the vault where a sync service cannot exclude it.
5. Replace Canvas and Excalidraw node-level siblings with whole-document siblings.
6. Keep `vp1` attestations (they count while §17.2's condition holds); write `vp2` on the next review.
7. Set `format: "0.8"`.

## Changes from 0.6 (in 0.7)

All of these answer the [third review](../pages/17-codex-review.md); the decisions and tests are in
the [response](../pages/17-review-response.md) and `proto/review3/`.

| Change | Evidence |
|---|---|
| **One operation log** per member in `plainkeep/log/`, with dots, epochs, causal context and hash-chained segments; the deletion ledger and row segments are folded into it; delete names what it deletes, restore names the delete it undoes; peer repair of segments | A git branch switch logged 100 tombstones in 0.6, 0 in 0.7; a deliberate restore was blocked 50 of 50 times in 0.6, honoured in 0.7; 3,000 random histories with 0 violations |
| **Absence is an observation**: deletes need a stable context, a complete inventory, every member's acknowledgement in carrier mode, and no folder or mass absence | A late rename lost 50 of 50 notes in 0.6; with a fixed settle time, still 3 of 3; with acknowledgement, 0 |
| **Depth** decides what a copy shows | A typo fix went to a conflict copy in 67 of 200 trials in 0.6, in 0 of 200 now |
| **Members** as records, retirement as an operation, rejoin as a new member; chunked snapshots with coverage; four save states | A phone that loaded an older image missed edits in 200 of 200 runs in 0.6, in 0 now |
| **One transition mechanism** in `plainkeep/transitions/`: epochs, inventories, preconditions, mappings, per-member activation, acknowledged retirement, late edits as siblings, abort as a transition; backups as pinned generations | 0.6 overwrote an occupied destination, failed its own schema upgrade, and broke an invariant in 300 of 300 random histories; 0.7 broke none in 2,640, and backups restore consistently in 25 of 25 |
| **Tables**: identity CHECK, engine name keys and one name registry, engine-only writes with an inbox for other tools, tokens with placement and epoch; `dirty`, `seq` and the external-edit trigger removed | 0.6's index refused allowed names and accepted colliding ones; a key change went unnoticed; two imports of one email made two records |
| **Name scopes** (`names: vault \| folder`), packages with members, adopted folders, assets in their owner's scope, `needs-path`, stable path values, path limits, Unicode 15.0 pinned for characters too | 24 collision pairs agree with the Mac's disk; two books can each have an `introduction` |
| **Deterministic ids** for records from other systems | Two offline imports of one email make one record |
| **Sections defined as a function**; citations carry the target id and a selector; corrections and redactions as new lines; drift classes | The prototype and the spec disagreed on one section in 0.6; two implementations agree on 6,000 documents now |
| **Reviews as attestations** over a fixed projection `vp1`; `verified_rev`, `verified_by` and `verified_at` retired | In 0.6 a record went stale the moment it was verified |
| **Provenance written by the kernel**; grants checked at dispatch with epochs; publish all-or-nothing over the dependency closure | A queued call ran after a revocation, and publishing leaked three private items in 0.6 |
| **PKF Files** as the small core; `tables`, `replication` and `obsidian` as profiles; PKF's own header grammar; CommonMark 0.31.2 | The review: a smaller standard an independent reader can implement |
| `plainkeep/ledger/`, `plainkeep/sync/` and `plainkeep/open/` removed; `members/`, `transitions/` and `log/` added; device state keyed by context | One log, explicit members and transitions; no row drafts in the shared tree |

**Migrating a 0.6 vault** is itself a transition (§21):
1. Set `format: migrating`; add `epoch: 1` and the 0.7 profile versions.
2. Write one member record per replica id found in `plainkeep/sync/` and `plainkeep/ledger/`.
3. Convert each ledger line into a `delete` operation and each sync segment into log operations,
   re-chained per member; then remove `plainkeep/ledger/` and `plainkeep/sync/`. Commit any open
   checkout in `plainkeep/open/` and remove the folder.
4. Rebuild each table with the 0.7 schema: drop 0.6's trigger before the rebuild, compute `name_key`
   and `scope_key`, create `pk_names` and `pk_inbox`, and install the guard.
5. Contracts: `qualified_names: true` becomes `names: folder`; a `path` that uses `{kind}` needs
   `kind_fixed: true` or a path change, which is part of the same transition.
6. Evidence: each `pin:` is checked with 0.6's function; where it still matches, the line is rewritten
   as `cite:<target id>/<selector>` with 0.7's function; where it does not, it is kept and reported
   as drift. `verified_*` keys are read as one legacy attestation until the next review.
7. Set `format: "0.7"`.

Content hashes change only for the manifest, contracts that change, and records whose evidence lines
are rewritten.

## Changes from 0.5 (in 0.6)

All of these answer the [second review](../pages/15-codex-review.md); the tests are in
`proto/review2/`.

| Change | Evidence |
|---|---|
| `files_sync: carrier \| plainkeep`: one owner for file records; rows and the ledger always travel as segments; echo detection; carrier conflict files become siblings | Carrying files both ways broke an invariant in 497 of 900 random histories; with one owner, 0 of 2,400 |
| Deletion ledger in `plainkeep/ledger/`; files equal to a known revision are not resurrected and do not beat a delete; explicit restore, revert and retirement; a scan before each exchange | Without a ledger a restored note came back on all 3 replicas; with it, none did. Deletes made while the engine was off were missed until the scan was added |
| Saving resolves nothing; explicit resolve with the siblings seen; 16-hex sibling ids extended on collision; the shown body is the one that superseded the previous; coupled units; validation after merge; canvas order as a register | Two real bodies share the 8-hex prefix `997eec9e`. Per-field merge paired a body with another editor's seal in 200 of 200 trials. 2,400 random histories passed |
| Segments written aside and renamed; snapshots keep the previous generation; dead replicas can be retired | Written in place, 2 of 155 kill points diverged. With a dead replica, compaction never finished |
| Unicode slugs (L, Mn, Mc, Nd, two joiners, two separators) pinned to Unicode 15.0; full case folding; Windows device names and unsafe characters invalid; confusable warnings; `qualified_names`; `ambiguous` as a result; releasable aliases; no double hyphen | 20 valid and 36 invalid vectors across 9 scripts. `Äpfel`/`äpfel` and `ß`/`ss` collide, as they do on disk |
| Evidence pins and `citation-drift`; `verified_rev` without append-only sections; ids on append-only lines; heading renames rewrite evidence | A set merge dropped one of two identical lines. Without excluding evidence, every new line voided a review |
| Synced module requests grant nothing; sensitivity propagates to everything derived | A 480-row truth table |
| Table authority in `pkf_meta` with a generation; a `seq` column; the trigger also watches `slug` and `path`; derived row paths | A path-only SQL edit left `dirty = 0`; relocation was tested over 1,240 crash and edit cases |
| Profile versions, the write fence, `format: migrating`, migration plans, `unmanaged` globs, three exports | A naive type rename left 10 unresolved links; the plan left 0 and rolled back byte for byte |
| Conformance classes Files and Tables | A reader without SQLite can conform |

**Migrating a 0.5 vault**: set `format: "0.6"` and the profile versions, and add `files_sync`.
Nothing moves, and no record's content hash changes. Conflict copies named with 8 hex characters are
renamed with 16.

## Changes from 0.4 (in 0.5)

| Change | Why |
|---|---|
| All of the format's own files move into two root folders: `plainkeep/` (shared by every copy) and `.plainkeep/` (this device only). New files follow the same rule | The root of the vault, which Obsidian's file explorer shows, held up to five system items beside the user's folders |
| The manifest moves from `vault.md` to `plainkeep/vault.md` | It must reach every copy, and Obsidian Sync never syncs dot-folders, so it cannot be hidden; it does not need to be at the root |
| `_sync/` becomes `plainkeep/sync/`; `_open/` becomes `plainkeep/open/` | Both must be visible to Obsidian and carried by Obsidian Sync. A name starting with `_` sorted above every other folder in Obsidian's explorer, which compares names with Unicode collation (punctuation and symbols first) |
| `vault.sqlite` moves to `.plainkeep/vault.sqlite`; the engine's `.pk/` becomes `.plainkeep/engine/` | Both belong to one device. Obsidian Sync now skips the database without any setting |
| Only the root folder name `plainkeep` is reserved; slugs may use it | Users keep every ordinary name for their own folders and records |
| The linking type `map` (folder `maps/`) is renamed `hub` (`hubs/`); its kinds are unchanged | "Map" also means a geographic map, and a format-owned `map` type would block that word from every vault. "Hub" is the network-science and link-analysis term for a node valued for its outgoing links, and Zettelkasten's "hub note". `map` and `maps/` are now free |
| `Home.md` is the only file at the root | Obsidian lists folders before files, so no file name can put Home at the top; the plugin opens it instead (engine r5) |
| A vault is found by `plainkeep/vault.md` | The manifest moved |
| Before 1.0 a minor version may move things | 0.5 does |

**Migrating a 0.4 vault**: move `vault.md` to `plainkeep/vault.md` and set `format: "0.5"`; move
`maps/` to `hubs/` and change `type: map` to `type: hub` there, in `Home.md`, and in `types/map.md`
(renamed `types/hub.md`); move `_sync/` to `plainkeep/sync/`; delete `_open/` after committing any
open checkouts; move `vault.sqlite` and its companions into `.plainkeep/`, and `.pk/` to
`.plainkeep/engine/`. Links do not change; hubs' hashes change with their `type` line.

## Changes from 0.3 (in 0.4)

All of these come from the [verification run](../pages/11-verification-run.md).

| Change | Evidence |
|---|---|
| Character rules: ASCII whitespace, digits and case; raw control characters and lone surrogates in a header are errors; DEL escaped | Python and JavaScript codecs disagreed on 9,137 of 146,885 random documents; 0 after the rules |
| Non-portable numbers (beyond 2^53, or more than 15 significant digits) MUST be quoted strings; `number` accepts them | Obsidian corrupted `12345678901234567890` on a rename in records nobody opened |
| Bare `yes`/`no`/`on`/`off` are strings; Obsidian's header rewrites are expected and are not changes | Obsidian writes `yes: yes`; all 6 rewritten headers parsed, with hashes unchanged |
| Engines never rewrite a file only to restore canonical bytes | It fights the editor and Obsidian |
| Fenced blocks are opaque | OCR text with `# ` and `^t0001` created phantom headings and anchors in three readers |
| Markdown links and header wikilinks count as links | Obsidian counts both; the prototype did not (51 against 50 edges) |
| Renames rewrite links everywhere, including `.base` files; aliases are a fallback that reports `stale-link` | Obsidian leaves `[[old-slug]]` unresolved and does not update `.base` files |
| Canvases compared and merged as parsed JSON keyed by node id | Obsidian reformats and reorders on save, keeping unknown keys |
| Excalidraw behaviour specified | The plugin keeps the header and our sections, and adds `# Excalidraw Data` |
| Portable Bases subset; `_open/` (now `plainkeep/open/`) excluded; table collections never in Bases | Bases sorts big integers wrongly, shifts `Z` datetimes, lists `_open/` files, and has file rows only |
| Never seal derived text; provenance keys; re-extraction rule; transcript anchors | Different extractors differ in their bytes; reruns of the same one are identical |
| Deletions take dots; random sessions; version vectors as ranges; digest check after exchange | Two-machine test: invisible deletes, silent loss with a reused session |
| Values ordered by canonical rendering; conflict copies get `<id>--<hash8>` | List values and mixed types crashed the prototype |
| NFC names | An NFD name deleted a record's own file on APFS |
| The exchange folder `_sync/` (now `plainkeep/sync/`) with immutable per-copy segments; `vault.sqlite` never synced as a file | Obsidian Sync and iCloud keep the last modified copy, and iOS cannot rewrite a file atomically |

## Changes from 0.2 (in 0.3)

| Change | Why |
|---|---|
| Core and profiles | Rules 1-17 mixed serialization fixes with media and replication choices (review) |
| A precise header grammar, errors listed | "YAML restricted to flat keys" left ambiguous inputs (review) |
| Canonical form independent of contracts; key order fixed then alphabetical | A contract edit changed every hash (review) |
| Exact decimal numbers; date-like strings; quoting rule covers YAML number and boolean forms | Distinct integers collided through floats (review, reproduced) |
| Revision = slug + content hash | A rename kept the content hash (review) |
| The table encoding, generated columns, dirty flag, links derived | Database storage as a first-class encoding; stale denormalised columns (review) |
| `storage` per type; manifest, Home, types and maps always files | Bootstrap without the database |
| Assets, twins, `file` datatype, unique asset names, JSON Canvas part links | Media fit test |
| Kind-scoped properties, slug suffixes, block anchors | Media fit test |
| Seals name their sections in the record; file links inside them hashed by content; a missing section breaks the seal | Rename broke seals; deleting a section evaded them (review, reproduced) |
| Aliases reserve slugs; cited records are never deleted; slug collisions after merge are reported | Links could silently retarget (review) |
| Link resolution is Obsidian's; packages linked as `folder/MAIN` | Package links did not match Obsidian (review) |
| Replication: register semantics, deterministic conflict copies, deletions in the journal | "Each copy keeps its own version" let copies diverge (review) |
| Evidence must name a heading or block | Anchorless citations were accepted (review, reproduced) |
| `sensitivity`, `external_ids` | Module data grants; connectors (review) |
| Manifest example says `0.3`; Core conformance requires `id` | 0.2 contradicted itself (review) |
| Tag rule is SHOULD NOT | Plugins write tags |

## Appendix A. The PKF Files grammar (normative)

This appendix is normative for Part I. It is the text the two reference implementations, the
differential corpora and the conformance kit in `proto/review4/files/` were built from. D- and G-numbers
refer to decisions and closed gaps recorded in `proto/review4/files/RESULTS.txt`.

Notation: PEG-style. `/` is ordered choice, `*` `+` `?` as usual, `!x` negative look-ahead, `&x` positive
look-ahead, `'c'` a literal character, `U+XXXX` a code point. All matching is on Unicode code points of
the decoded text. There are no regular-expression classes: every class is listed.

```
WS      = U+0020 / U+0009                       ; the only whitespace (D1)
DIGIT   = '0'..'9'                              ; ASCII only
ALPHA   = 'A'..'Z' / 'a'..'z'                   ; ASCII only
CTRL    = U+0000..U+0008 / U+000A..U+001F / U+007F   ; TAB is not CTRL
```

### H. The header

#### H1. Bytes, lines and delimiters

1. The file is decoded as UTF-8. Any invalid sequence (including encoded surrogates and overlong forms)
   is the error `encoding`.
2. One U+FEFF at the very start is removed. Any other U+FEFF is an ordinary character.
3. The text is split into **lines** at every CRLF, every LF and every CR that is not followed by LF. A
   line's **terminator** is that CRLF, LF or CR. The last line has no terminator when the text does not
   end with one. A **line's content** is the line without its terminator. (0.8 treated a lone CR as
   content, so a file with lone-CR line endings had no header until an editor normalised it; 0.9, W49.)
4. **Opener.** Line 0 must have content exactly `---` and a terminator. Otherwise: `no-header`.
   (`---` alone with no LF, `--- `, `----` and an empty file are `no-header`.)
5. **Closer.** The first line i >= 1 whose content is exactly `---`. It may be the last, unterminated
   line (a header-only file without a final LF is valid, D2). If there is none: `unclosed-header`.
6. **Header lines** are lines 1 .. i-1. **Body** is all text after the closer's terminator; it is the
   empty string when the closer has no terminator.

```
document    = BOM? "---" EOL header-line* "---" (EOL body / EOF)
EOL         = U+000D U+000A / U+000A / U+000D
header-line = !("---" (EOL / EOF)) line-content EOL
```

#### H2. Error precedence

Errors are found in this order, and the first one found is the result (code + line number, line 0 being
the opener):

1. `encoding`
2. `no-header`
3. `unclosed-header`
4. header lines **in file order**; within one line, in this order:
   a. `control-char`: the line content contains a CTRL character;
   b. line classification (H3): `stray-line`, `bad-key-line`;
   c. `duplicate-key`;
   d. the value, scanned left to right (H4-H6); the first problem met is the error.

A reader MUST NOT guess at an erroneous record: it reports `code` and `line` and leaves the bytes alone.

#### H3. Line classification (in this order)

1. **Blank**: the content is empty or only WS. Ignored.
2. **Comment**: after any leading WS, the first character is `#`. Ignored.
3. **Item**: the content is `WS* '-'` followed by WS or the end of the content. (Zero-indented items
   `- a` are items, D3.) An item is valid only while a **block list is open**; otherwise `stray-line`.
4. **Indented other**: the content starts with WS and is not blank, comment or item: `stray-line`.
5. **Key line**: `KEY ':' (WS / end)`, where `KEY = ('_' / ALPHA) ('_' / '-' / ALPHA / DIGIT)*`.
   Anything else is `bad-key-line` (this includes `key:value`, `key :`, `Kéy:` and a column-0 `-x`, D4).
   A key seen before is `duplicate-key` (case-sensitive).

A key line **closes** any open block list. If its value is *empty* (H4 form E) it **opens** a block list
for that key. Blank and comment lines never close a list. A key whose list received no items is `null`.

#### H4. Values: which form

`V` is the rest of the key line after `':' WS*`, or of the item line after `'-' WS*`. The first matching
form is used.

| Form | Test on V | Context |
|---|---|---|
| E empty | V is empty, or V starts with `#` (it is preceded by WS or by the `:`/`-` and WS) | key: null or list opener; item: `null-list-item` |
| Q double-quoted | V starts with `"` | all |
| S single-quoted | V starts with `'` | all |
| W bare wikilink | V starts with `[[` and `WIKI` matches at the start of V, followed by `TAIL` | key, item |
| L flow list | V starts with `[` | key only; in an item: `nested-list` |
| P plain | anything else | all |

```
WIKI  = "[[" (!('[' / ']' / ',') CHAR)+ "]]"           ; CHAR = any non-CTRL character
TAIL  = WS* END / WS+ '#' CHAR*                          ; END = end of the line content
```

If V starts with `[[` but W does not match, a key value falls through to L (and then usually
`nested-list`); an item value is `nested-list`. `[[a]]` alone is the **string** `[[a]]`, never a list
holding a list (D5). `[[a, b]]` is not W (a comma) and is therefore `nested-list` (0.7 rule kept).

#### H5. Scalars

**Q, double-quoted** (JSON string syntax, with a raw TAB allowed, D6):

```
dq      = '"' (dq-char / escape)* '"'
dq-char = !('"' / '\' / CTRL) CHAR            ; TAB is allowed raw
escape  = '\' ('"' / '\' / '/' / 'b' / 'f' / 'n' / 'r' / 't' / 'u' HEX HEX HEX HEX)
HEX     = DIGIT / 'A'..'F' / 'a'..'f'
```

- A `\` followed by anything else, or a missing closing `"`: `bad-double-quoted`.
- `\uD800`-`\uDBFF` must be followed immediately by `\uDC00`-`\uDFFF` (the pair is one code point);
  a high escape without that, or a low escape alone: `lone-surrogate`. Scanning is left to right: the
  first problem decides between `bad-double-quoted` and `lone-surrogate`.
- After the closing quote (key or item context): `TAIL` must follow, else `text-after-quoted`.
- A high escape not followed by `\u` + a low escape is `lone-surrogate` even when what follows is
  itself malformed or the end of the value (`"\uD800\uZZ"`, `"\uD800`): the problem is met at the
  high escape (B's G-H2).

**S, single-quoted**: `"'" ( "''" / !"'" CHAR )* "'"`; `''` is one `'`. PEG semantics: no
backtracking, so `'task''` is unterminated (`bad-single-quoted`), not the string `task` plus a stray quote
(a backtracking regex reads the latter; the kit reader had this bug until a vector caught it). A missing closing quote:
`bad-single-quoted`. Then `TAIL`, else `text-after-quoted`.

**W, bare wikilink**: the value is the string `[[T]]` exactly as written.

**P, plain** (key and item context): the text up to (not including) the first `#` that is immediately
preceded by WS, with trailing WS removed. Call it `s` (never empty here). Checks, in order:

1. first character is one of `{ } [ ] , & * ! | > % @` or a backtick, or, for a flow-list item, `#`:
   `not-flat-scalar` (D7; amendment A2: `[#a]` is an error, as in YAML, not the string `#a`);
2. `s` is `-`, `?` or `:`, or starts with one of them followed by WS: `not-flat-scalar`;
3. `s` contains `:` followed by WS, or ends with `:`: `not-flat-scalar` (a nested map in YAML);
4. typing, case-sensitive:
   - `~`, `null`, `Null`, `NULL` -> null (`null-list-item` inside a list);
   - `true`, `True`, `TRUE` -> true; `false`, `False`, `FALSE` -> false;
   - `NUMBER = '-'? ('0' / '1'..'9' DIGIT*) ('.' DIGIT+)?` -> the number (exact decimal);
   - anything else -> the string `s`.

Typing never applies to Q, S or W: `"12"` is a string.

#### H6. Flow lists (form L, key context only)

Scanning starts after the `[`. "Skip WS" means skip SP and TAB.

```
loop:
  skip WS
  END            -> unclosed-list
  ']'            -> if the previous token was ',' and no item preceded it: empty-list-item
                    (that is `[,]`); otherwise the list ends (a single trailing comma is allowed, D8)
  ','            -> if no item since the last ',' (or since '['): empty-list-item
  '"'  -> Q ; "'" -> S
  '[' and WIKI matches here -> W
  '[' / '{' / '}' -> nested-list
  otherwise plain item: scan to the first of ',' ']' '[' '{' '}' END, or '#' preceded by WS
       stopped at '[' '{' '}'        -> nested-list
       stopped at '#' after WS       -> comment-in-flow-list
       stopped at END                -> unclosed-list
       item = scanned text with trailing WS removed; apply P checks 1-4 -> not-flat-scalar / null-list-item
  after a Q, S or W item: skip WS; then ',' or ']' continue;
       END -> unclosed-list; '#' (after WS) -> comment-in-flow-list; anything else -> text-after-quoted
after ']': the rest must be TAIL, else text-after-list
```

A plain item is checked when it ends (at its `,` or `]`), so `[a: b, {` is `not-flat-scalar` and
`[a, {` is `nested-list`. A flow list never spans lines (D9). After a W item the error code is
`text-after-quoted` too. "`#` preceded by WS" tests the character just before the `#` in the line, so
`[ #a]` is `comment-in-flow-list` and `[#a]` is `not-flat-scalar` (A2).

#### H7. The value model

`string | number | true | false | null | list of (string | number | true | false)`. Numbers are kept as
exact decimal text. Lists never hold null or lists.

#### H8. Error codes (closed set)

`encoding no-header unclosed-header control-char stray-line bad-key-line duplicate-key
bad-double-quoted lone-surrogate bad-single-quoted text-after-quoted text-after-list unclosed-list
nested-list empty-list-item null-list-item comment-in-flow-list not-flat-scalar`

### C. Canonical form, content hash, revision, external id

#### C1. Document

```
canonical = "---" LF (key-line LF)* "---" LF (LF body-text)?
key-line  = KEY ':' (' ' rendered)?          ; null renders as nothing: `key:`
```

Key order: `type`, `id`, `title`, `kind`, `status` (those present), then the rest in ascending code-point
order.

#### C2. Values

- null: `key:`; booleans: `true`, `false`; list: `[` items joined by `, ` `]`, empty list `[]`.
- number: no leading `+` (none can occur), fractional trailing zeros removed, a `.` with no digits after
  it removed, `-0` -> `0`.
- string: **bare** when BARE(s) holds, else double-quoted (C3).

**BARE(s)**, purely lexical (D10). All of:

1. `s` is not empty;
2. `s` contains none of QCHARS: U+0000..U+001F, U+007F, U+0080..U+009F, U+2028, U+2029, U+FEFF,
   U+FFFE, U+FFFF;
3. the first and the last character are not in EDGE: U+0009, U+0020, U+00A0, U+1680, U+180E,
   U+2000..U+200A, U+202F, U+205F, U+3000;
4. then: if `s` matches DATE or DATETIME, BARE holds;
   ```
   DATE     = D D D D '-' D D '-' D D                       ; D = DIGIT
   DATETIME = DATE 'T' D D ':' D D (':' D D ('.' D+)?)? ('Z' / ('+' / '-') D D ':' D D)?
   ```
5. otherwise all of:
   - `s` contains none of `: # [ ] { } , & * ! | > ' " % @` and backtick;
   - the first character is not a DIGIT and not one of `- ? + . ~`;
   - `s` with A-Z mapped to a-z is not one of `true false yes no on off y n null = <<`.

No clause refers to what a YAML reader would do. Every YAML 1.1 and 1.2 number, timestamp, `.inf` and
`.nan` starts with a digit, a sign or a dot, so clause 5 covers all of them without listing them.

#### C3. Double-quoted output

`"` then each character: `"` -> `\"`, `\` -> `\\`, U+0008 -> `\b`, U+000C -> `\f`, LF -> `\n`, CR -> `\r`,
TAB -> `\t`, any other QCHARS character -> `\u` + 4 lowercase hex digits; every other character raw.
Then `"`.

#### C4. Body

1. Every CR LF becomes LF, **and so does every other CR** (amendment A1: PKF 0.7 kept a lone CR, so a
   body ending in a lone CR became CR LF after the final LF was added, and the canonical form was not a
   fixed point; CommonMark already treats a lone CR as a line ending).
2. Split at LF into lines. A line is **blank** if it is empty or only WS.
3. Remove blank lines from the start and from the end (D11).
4. If no line is left, the body is empty and the canonical form ends after the closing `---` LF.
   Otherwise: LF, the lines joined with LF, LF. No Unicode normalisation; everything else byte for byte.

#### C5. Hashes and ids

- content hash = lowercase hex SHA-256 of the UTF-8 canonical form.
- revision = lowercase hex SHA-256 of UTF-8( NFC(slug as written) + LF + content hash ) (R21, D12).
- external id = `pk_` + the first 20 characters of lowercase RFC 4648 base32 (no padding) of
  SHA-256( `pkf-external-id/1` 0x00 vault-id 0x00 claim ). The **claim is named by the connector at
  ingestion**; there is no default ("smallest pair", 0.7's rule, gave two ids when devices had seen different aliases). external_ids without a claim and without an explicit id is `claim-required`.
  claim = system `:` id split at the first `:`; system matches `[A-Za-z0-9][A-Za-z0-9.+_-]{0,63}` and is
  ASCII-lowercased; id is 1..1024 UTF-8 bytes, byte-exact (no folding, no NFC), without U+0000; the vault
  id is non-empty without U+0000 (else `bad-vault-id`, checked first). Anything else is `bad-external-id`;
  a claim not among the record's external_ids is `claim-not-in-external-ids` (D13). Vectors:
  `kit/vectors/external_id.json` (the tables profile's 13 id vectors imported, plus ingestion and refusal cases) and
  `revision_vectors.json` (copied from `proto/review4/tables/`).

### N. Names

`name_key(s) = NFC( fold( NFD(s) ) )`, fold = Unicode 15.0 full case folding from the pinned table
(`casefold_pinned.json` in the conformance kit). A path key is the path with every component name-keyed. Order: the
input may be in any normalisation form; NFD first, then fold, then NFC (D14).

### L. Links

#### L1. Where links are (AST)

The body is parsed as **CommonMark 0.31.2** with two inline extensions, WIKILINK and EMBED, tried at a
`[` (resp. `!`) **before** the link and image rules. Constructs CommonMark tries first at an earlier
position (code spans, autolinks, raw HTML, backslash escapes, entity references) win by position, as in
CommonMark: scanning is left to right.

```
WIKILINK = "[[" T "]]"          EMBED = "![[" T "]]"
T        = (!('[' / ']' / '`' / LF / CR) CHAR)+       ; no backtick, no line ending (D15)
```

- A `[` preceded by a backslash escape is text: `\[[a]]` is not a wikilink.
- A wikilink can appear inside the text of a Markdown link (`[see [[a]]](b.md)` gives two
  occurrences: the link to `b.md` and the wikilink `a`).
- `[[a]](b.md)` is the wikilink `a` followed by the text `(b.md)`.

For the CommonMark parse, CR LF and a lone CR are line endings (B's G-L1); tabs in block indentation
expand to the next multiple of 4 columns (G-L21). A link whose destination is empty (`[t]()`, `[t](<>)`,
`[x]: <>`) is consumed as a link, so its text is not re-scanned, but it is not an occurrence (G-L20). A
full reference with a blank label (`[x][ ]`) is not a link and does not fall back to a shortcut (G-L16).

Link **occurrences**, in this order:
1. header string values (scalars, and list items in order) whose whole text matches WIKILINK below
   (`source: "[[x]]"`, `related: ["[[a]]", "[[b]]"]`), in file order of the keys. The body's WIKILINK
   grammar applies, so a header string `[[a`b]]` (valid as header form W) is not an occurrence (G-L18);
2. body occurrences in document order of their opening character: WIKILINK, EMBED, Markdown inline
   links and images, full/collapsed/shortcut reference links and images. A reference definition is not
   an occurrence; a definition that no link uses is ignored. Text inside fenced or indented code, code
   spans, autolinks and raw HTML (inline or block) is never a link.

For a Markdown link or image, the **destination** is the CommonMark destination after backslash
escapes and entity references are decoded (no percent-decoding yet, no URL normalisation). Reference
labels are matched by: trim SP/TAB/LF, collapse each run of them to one space, then the pinned full
case fold, code point by code point, with no normalisation (D16, G-L16; CommonMark says "Unicode case fold"; markdown-it and commonmark.js use
`toLowerCase().toUpperCase()`, which differ for U+0131 and U+0130). The first definition of a label wins.

#### L2. Wikilink text

`T` is split: **label** after the first `|`; if the text before that `|` ends in `\`, that `\` is
dropped (the table-cell escape `[[a\|b]]`, D17). The rest is split at the first `#` into **path** P and
**fragment** F. P is trimmed of WS. No escapes, entities or percent-decoding apply to wikilink text (D18).

#### L3. The inventory

Resolution works on an inventory of entries, each with a vault-relative NFC `path` and, for entries in
the name registry, a **scope**: `""` for the vault scope, else the folder path of its folder scope (the
record's own folder for `names: folder` types and adopted files, the package folder for package
members; a twin has its owner's scope):

| kind | in name registry | matched by |
|---|---|---|
| `record` (managed or enrolled adopted) | yes, by slug, scope `vault` or `folder` | names and paths |
| (package main file) | its registry name is the entry's `name`, the package folder name, not `MAIN` (A3) | `[[my-novel]]` by name, `[[my-novel/MAIN]]` by path |
| `unenrolled` (adopted, discovered, no id yet) | yes, as a pending name | names and paths; result carries `not-enrolled` |
| `asset` | yes, by file name, scope `vault` or `folder` | names and paths |
| `alias` (of a record) | yes, in the record's scope; its path is `<record folder>/<alias>` | names and wikilink paths |
| `unmanaged` file | no | Markdown paths and root-anchored wikilinks only (`unmanaged-target`) |
| `symlink`, `other-volume` | no | never: `missing` with that reason |

A record's (or unenrolled file's) **name path** is its path without a final `.md` (ASCII
case-insensitive); an asset's is its full path; an unmanaged, symlink or other-volume entry uses the
record rule when it ends in `.md`, else its full path (G-L3). Only `record` entries contribute aliases
(G-L2). An entry without `scope` is in the vault scope. A source's own scope counts only when the source
is a registry kind (G-L4). Scopes are compared by path key (A4).

#### L4. Wikilink resolution

Let P' = P with a final `.md` removed (ASCII case-insensitive). Then, in this order:

1. P empty: a link to the **source record itself** (status `self`), fragment checked against it.
2. P starts with `/`: **root-anchored**. The rest, split at `/`, must have no empty, `.` or `..`
   component (else `missing bad-path`). Candidates: entries whose name path key equals the key of P'
   (unmanaged files included, warning `unmanaged-target`).
3. P starts with `./` or `../`: **source-relative**. Leading `.`/`..` components are applied to the
   source's folder; a `..` above the vault root is `missing outside-vault`; `.`/`..` after a normal
   component, or an empty component, is `missing bad-path`. Then as root-anchored.
4. P contains `/`: **suffix path**. No empty, `.` or `..` component (else `missing bad-path`).
   Candidates: every entry whose name-path key equals the key of P' or ends with `/` + key of P'
   (component-aligned). **There is no precedence between a full match and a suffix match** (D19).
5. Otherwise a **bare name** K = name_key(P'):
   - Vis = registry entries with key K (records, unenrolled, assets, aliases) whose scope is the vault
     scope, or, when the source itself has a folder scope S, has the same **path key** as S (A4). No scope
     has precedence (R28; 0.9's D30 looked in S first);
   - Ff = folder-scope registry entries outside Vis whose last name component has key K;
   - one distinct target in Vis: resolved; warning `stale-link` if only an alias matched;
   - two or more distinct targets in Vis: `ambiguous` (a live slug and another record's alias are both
     candidates: no alias precedence, D20);
   - none in Vis, some in Ff: `missing needs-path`, hints = Ff paths;
   - none: `missing no-such-name`.

For 2-4: one distinct target: resolved (`stale-link` if only through an alias); several: `ambiguous`
with the sorted candidate paths; none: `missing no-such-path`, or `missing symlink` / `missing
other-volume` when such an entry matches by the same rule (key equality, plus component-aligned suffix
for 4; the first in inventory order decides, G-L8). Root-anchored and source-relative forms include
unmanaged files (G-L6); suffix and bare forms never do. Path checks run in one left-to-right pass and the
first problem wins (`../../x//y` from a root-level source is `outside-vault`, G-L7). `stale-link` and
`not-enrolled` apply in every step (G-L5). Candidates and hints are distinct target paths (an alias contributes its
record's path), sorted by code point. A final `.md` is removed only when something remains (`.md` alone
stays `.md`).

#### L5. Markdown link resolution (inline, reference, image)

Destination D (L1). In this order:

1. D is empty: not an occurrence (D21).
2. D starts with `//`, or with a scheme `ALPHA (ALPHA / DIGIT / '+' / '.' / '-')* ':'`: `external`.
   (`C:/x` is therefore external, D22.)
3. Split D at the first `#`: fragment F (percent-decoded as in 5; if that is not UTF-8 the raw text
   is used, G-L13) and the rest; split the rest at the first `?`: the query is ignored with warning
   `query-ignored`, which is kept on every result, `self` included, even for an empty query (G-L10).
4. Path part empty: `self` with F.
5. Leading `/`: base is the vault root; else the source's folder. Split the path at `/`. All segments
   are decoded and checked first (bad-encoding, then bad-path), then step 6 runs. Every segment
   is percent-decoded: each `%` followed by two HEX is one byte; a `%` not followed by two HEX is kept
   as `%`; the bytes must be valid UTF-8, else `missing bad-encoding`. A decoded segment containing `/`
   or `\` is `missing bad-path` (an encoded separator is never a separator, D23).
6. An empty segment (`a//b`) is `missing bad-path`; a final empty segment (`dir/`) is
   `missing not-a-file`. Decoded `.` is skipped and decoded `..` removes one component; going above the
   root is `missing outside-vault` (never clamped, D24).
7. R = the resulting path (`a/..`, `x/.` are looked up like any other path, G-L12). Candidates: entries whose file path key equals key(R), and, when R does
   not end in `.md` (ASCII case-insensitive), entries whose file path key equals key(R + `.md`). Aliases
   never match a Markdown path. Several distinct targets: `ambiguous`; none: `missing no-such-path`
   (or `symlink`/`other-volume`).
8. When the target's path differs byte for byte from R **as written** (decoded, dot segments applied,
   not NFC-normalised; plus `.md` when only R + `.md` matched), warning `spelling-differs` (it would
   break on a case-sensitive host such as GitHub, G-L11).

#### L6. Fragments

F empty: no fragment. Assets, and any target whose path does not end in `.md`: `not-checked`
(G-L15). A heading's text is the inventory's text as given, with no inline Markdown processing (G-L17).
The ancestor chain of a heading of level L is the nearest earlier heading of lower level, then the
nearest earlier one below that, and so on; c1..c(n-1) must be a not necessarily contiguous subsequence
of it, outermost first (G-L14). `^id`: the block id must exist in the target (exact
match): `ok` or `broken-anchor`. Otherwise F is split at `#` into a heading path c1..cn. A heading's
key: NFC, runs of WS collapsed to one space, trimmed, pinned full case fold. Matches for cn are the
headings with key(cn) that have, among their ancestors (by ATX level), headings matching c1..c(n-1) in
that order. 0 -> `broken-heading`, 1 -> `ok`, 2+ -> `ambiguous-heading`. A fragment problem never changes
the record target.

#### L7. Symlinks, volumes, the vault boundary

Inventory discovery never follows a symbolic link (file or folder), a Windows reparse point, or a mount
point onto another volume (`st_dev` differs). Each is listed as a `symlink` or `other-volume` entry and
reported; it is never a record or an asset, and nothing is read through it. Resolution is purely on
vault-relative paths, so no link can reach outside the vault (D25).

### A. Adoption and globs

#### A1. Globs

Patterns in `adopted` and `unmanaged` are vault-relative, `/`-separated, NFC. `*` matches any run of
characters within one component, `?` one character within one component, `**` (a whole component) zero
or more components. `[`, `{`, a leading `/`, `.` or `..` components are invalid patterns (reported,
ignored). Matching compares name keys (case-insensitive) component by component. A pattern also matches
everything below a folder it matches (`legacy` == `legacy/**`).

#### A2. Precedence (D26)

For a path matched by both lists, the pattern with more **leading literal components** (components
before the first one containing `*`, `?`) wins; on a tie, `unmanaged` wins (it is the state that never
writes). Paths under a type's collection folder, under `types/`, `plainkeep/`, dot folders and `Home.md`
are never adopted or unmanaged (`glob-ignored-reserved`). A Markdown file outside collections and outside
every glob that is not a record is a candidate (§12.1).

#### A3. Records, candidates and enrollment (D27, amended in 0.10)

```
            preview(paths)                    enroll(paths, tokens, ids?)
candidate ───────────────▶ previewed ───────────────────────────────▶ record
    ▲   bytes changed           │                                       │ observed: id removed, header broken,
    └───────────────────────────┘                                       │ path left the adopted scope, file absent
                                                                        ▼
                                                      id-lost / unparseable / out-of-scope / absent
                                                      (the id stays bound; repair is an explicit act)
```

- **A record is read from bytes**: a parsed header with a string `type` and a string `id`, under no winning
  `unmanaged` glob (§12.1, F1). No device state takes part; 0.9's "an `id` already in its header does not
  enroll it" is gone, and with it the reproduction in which a fresh copy saw an enrolled file as unenrolled.
- **headerless files** (D31): Markdown with no header reads as an empty header plus the whole text as body; a
  file whose first line is `---` must parse, or it is `unparseable` (no guessing).
- **arrivals** (§12.4) are enrolled by one engine plan without a preview; every other candidate goes through
  the batch (§12.5): **preview** is pure (no byte, mtime or index change) and returns the proposed header,
  name and path, diagnostics, and a token = SHA-256 of the file bytes; **enroll** refuses when the bytes
  changed since the preview (`stale-preview`) and writes `type` and `id` (a file's existing `id` when no
  record has it; a taken id needs an explicit new one, D28).
- A candidate's name takes part in collisions from the moment it is discovered, so links do not retarget when
  it becomes a record.
- After enrollment, an observed change never mints or moves an id: a removed `id` is `id-lost` with a repair
  preview (re-insert the bound id), a broken header is `unparseable` (bytes kept, id still bound), a path
  outside the adopted scope is `out-of-scope`, a missing file is `absent` (a review item, never a delete).
- Contract paths may use `{p}` only when `p` is listed in the contract's `stable:` key (D29).
- A header value written as a Markdown link (`up: "[b](b.md)"`) is not a relation; observation reports
  it as `header-markdown-link` rather than dropping it silently (D32).

### R. Result shapes (shared by both implementations, the kit and the corpora)

Header parse: `{"ok": true, "header": [[key, value], ...] (file order), "body": str}` or
`{"ok": false, "code": <H8 code>, "line": <line index, opener = 0; -1 for encoding/no-header/
unclosed-header>}`. Values: `["s", text]`, `["n", canonical decimal text]`, `["b", true|false]`,
`["null"]`, `["list", [value, ...]]`.

Link occurrence:
```
{"kind": "header"|"wikilink"|"embed"|"link"|"image",
 "text": T (wikilinks, header) or D (Markdown, after escapes/entities),
 "status": "resolved"|"self"|"ambiguous"|"missing"|"external",
 "target": path or null, "id": id or null,
 "candidates": sorted paths ([] unless ambiguous, or the hints of needs-path),
 "reason": null or one of no-such-name needs-path no-such-path bad-path outside-vault bad-encoding
           not-a-file symlink other-volume,
 "warnings": sorted subset of stale-link unmanaged-target not-enrolled
             query-ignored spelling-differs,
 "fragment": "none"|"ok"|"broken-heading"|"broken-anchor"|"ambiguous-heading"|"not-checked"}
```
`target` is the record's path for an alias match; `self` has the source path as target and the source's
id (G-L19); `id` is the target entry's `id` field, null when absent. `external` and
`missing` have `target: null` and fragment `none`.

Inventory entry: `{"path", "kind": record|unenrolled|asset|unmanaged|symlink|other-volume, "id",
"scope" ("" or folder path; registry kinds only), "aliases": [...], "headings": [[level, text], ...],
"blocks": [...]}`.

## Appendix B. The `tables/1` schema (normative)

The complete schema of a table database for the `tables` profile (§28). An engine executes it as
written (statements separated by a line holding only `;;`), then the per-type views from
`tables-1-views.sql.tmpl` (`t_<type>` and `t_<type>_exact`), both in `proto/review4/tables/`.

```sql
-- PKF 0.8 profile `tables`, schema version tables/1: the COMPLETE schema of a table database.
-- The engine executes this file as written (statements separated by a line holding only ";;"), then
-- the per-type views from tables-1-views.sql.tmpl, then sets PRAGMA application_id = 1347110449
-- ('PKF1') and PRAGMA user_version = 1 (advisory: .dump drops them and changing them does not move
-- schema_version). Schema verification compares sqlite_master with a database built from these two
-- files, and pkf_meta('profile') with 'tables/1'. There is no other DDL.
--
-- Engine-owned tables are guarded: a write needs write_through_pk_inbox(), which only the engine's
-- connection registers (SQLITE_INNOCUOUS, or trusted_schema=ON after verification). Every other
-- connection reads everything, writes pk_inbox rows only, and acquires tokens from pk_tokens.

CREATE TABLE pkf_meta(
  key   TEXT PRIMARY KEY NOT NULL,          -- format, profile, vault_id, epoch, intake
  value TEXT NOT NULL
) WITHOUT ROWID
;;
CREATE TABLE records(
  id        TEXT PRIMARY KEY NOT NULL CHECK (typeof(id) = 'text' AND id GLOB 'pk_?*'),
  slug      TEXT NOT NULL CHECK (typeof(slug) = 'text' AND length(slug) > 0),  -- as written, NFC
  path      TEXT NOT NULL,                  -- the path the record would have as a file (PKF 8.3)
  scope_key TEXT NOT NULL,                  -- '' = vault scope, else the name-keyed folder
  name_key  TEXT NOT NULL,                  -- PKF 9.2, computed by the engine
  package   TEXT CHECK (package IS NULL OR package GLOB 'pk_?*'),  -- placement, never a header key
  header    TEXT NOT NULL CHECK (json_valid(header) AND json_type(header) = 'object'),
  body      TEXT NOT NULL,                  -- the canonical body (PKF 7 step 5)
  hash      TEXT NOT NULL,                  -- content hash (PKF 7)
  rev       TEXT NOT NULL,                  -- SHA-256(NFC(slug) || 0x0A || hash), lowercase hex
  type      TEXT GENERATED ALWAYS AS (json_extract(header, '$.type'))   VIRTUAL,
  title     TEXT GENERATED ALWAYS AS (CASE WHEN json_type(header, '$.title') IN ('integer', 'real')
                 THEN header -> '$.title' ELSE json_extract(header, '$.title') END)  VIRTUAL,
  kind      TEXT GENERATED ALWAYS AS (json_extract(header, '$.kind'))   VIRTUAL,
  status    TEXT GENERATED ALWAYS AS (json_extract(header, '$.status')) VIRTUAL,
  CHECK (json_type(header, '$.id') IS 'text' AND json_extract(header, '$.id') IS id)
)
;;
CREATE UNIQUE INDEX records_name ON records(scope_key, name_key)
;;
CREATE INDEX records_type ON records(type)
;;
CREATE INDEX records_package ON records(package) WHERE package IS NOT NULL
;;
CREATE TABLE pk_names(
  scope_key TEXT NOT NULL,
  name_key  TEXT NOT NULL,
  kind      TEXT NOT NULL CHECK (kind IN ('record', 'alias', 'asset')),
  target    TEXT NOT NULL,                  -- record id, or the asset path
  raw       TEXT NOT NULL,                  -- the name as written
  path      TEXT NOT NULL,
  stem_key  TEXT NOT NULL,                  -- the name-keyed path without .md
  leaf_key  TEXT NOT NULL,
  file      INTEGER NOT NULL CHECK (file IN (0, 1)),
  PRIMARY KEY (scope_key, name_key)
) WITHOUT ROWID
;;
CREATE INDEX pk_names_target ON pk_names(target)
;;
CREATE INDEX pk_names_leaf ON pk_names(leaf_key)
;;
CREATE UNIQUE INDEX pk_names_path ON pk_names(stem_key) WHERE kind <> 'alias'
;;
CREATE TABLE pk_folders(key TEXT PRIMARY KEY NOT NULL, raw TEXT NOT NULL) WITHOUT ROWID
;;
CREATE TABLE pk_external(
  system_id TEXT PRIMARY KEY NOT NULL,      -- canonical pair: ASCII-lowercased system ':' id as written
  id        TEXT NOT NULL,
  claim     INTEGER NOT NULL DEFAULT 0 CHECK (claim IN (0, 1)),  -- 1 = the pair the id was derived from
  deleted   INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1))
) WITHOUT ROWID
;;
CREATE INDEX pk_external_id ON pk_external(id)
;;
CREATE TABLE pk_inbox(
  n               INTEGER PRIMARY KEY AUTOINCREMENT,
  principal       TEXT NOT NULL DEFAULT '' CHECK (typeof(principal) = 'text' AND length(principal) <= 200),
  op              TEXT NOT NULL CHECK (op IN ('create', 'put', 'delete', 'move')),
  request         TEXT NOT NULL CHECK (typeof(request) = 'text' AND length(CAST(request AS BLOB)) <= 1048576
                                       AND json_valid(request) AND json_type(request) = 'object'),
  token           TEXT CHECK (token IS NULL OR (typeof(token) = 'text' AND length(token) <= 4096)),
  idempotency_key TEXT CHECK (idempotency_key IS NULL OR (typeof(idempotency_key) = 'text'
                                       AND length(idempotency_key) BETWEEN 1 AND 200)),
  state           TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'applied', 'rejected')),
  result          TEXT CHECK (result IS NULL OR json_valid(result)),
  submitted       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  done            TEXT
)
;;
CREATE UNIQUE INDEX pk_inbox_idem ON pk_inbox(principal, idempotency_key) WHERE idempotency_key IS NOT NULL
;;
CREATE INDEX pk_inbox_pending ON pk_inbox(n) WHERE state = 'pending'
;;
CREATE TRIGGER pk_inbox_submit BEFORE INSERT ON pk_inbox
BEGIN
  SELECT RAISE(ABORT, 'pk_inbox: submit-shape: insert pending rows without a result')
   WHERE NEW.state IS NOT 'pending' OR NEW.result IS NOT NULL OR NEW.done IS NOT NULL;
  SELECT RAISE(ABORT, 'pk_inbox: queue-full')
   WHERE (SELECT count(*) FROM (SELECT 1 FROM pk_inbox WHERE state = 'pending' LIMIT 10000)) >= 10000;
  SELECT RAISE(ABORT, 'pk_inbox: idempotency-key-reused: same principal and key, different request')
   WHERE NEW.idempotency_key IS NOT NULL AND EXISTS (
     SELECT 1 FROM pk_inbox o WHERE o.principal = NEW.principal AND o.idempotency_key = NEW.idempotency_key
        AND (o.op IS NOT NEW.op OR o.token IS NOT NEW.token OR json(o.request) IS NOT json(NEW.request)));
  SELECT RAISE(IGNORE)
   WHERE NEW.idempotency_key IS NOT NULL AND EXISTS (
     SELECT 1 FROM pk_inbox o WHERE o.principal = NEW.principal AND o.idempotency_key = NEW.idempotency_key);
END
;;
CREATE TRIGGER records_id_immutable BEFORE UPDATE OF id ON records WHEN NEW.id IS NOT OLD.id
BEGIN SELECT RAISE(ABORT, 'records.id is immutable'); END
;;
CREATE TRIGGER pkf_meta_guard_i BEFORE INSERT ON pkf_meta BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pkf_meta_guard_u BEFORE UPDATE ON pkf_meta BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pkf_meta_guard_d BEFORE DELETE ON pkf_meta BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER records_guard_i BEFORE INSERT ON records BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER records_guard_u BEFORE UPDATE ON records BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER records_guard_d BEFORE DELETE ON records BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_names_guard_i BEFORE INSERT ON pk_names BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_names_guard_u BEFORE UPDATE ON pk_names BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_names_guard_d BEFORE DELETE ON pk_names BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_folders_guard_i BEFORE INSERT ON pk_folders BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_folders_guard_u BEFORE UPDATE ON pk_folders BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_folders_guard_d BEFORE DELETE ON pk_folders BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_external_guard_i BEFORE INSERT ON pk_external BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_external_guard_u BEFORE UPDATE ON pk_external BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_external_guard_d BEFORE DELETE ON pk_external BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_inbox_guard_u BEFORE UPDATE ON pk_inbox BEGIN SELECT write_through_pk_inbox(); END
;;
CREATE TRIGGER pk_inbox_guard_d BEFORE DELETE ON pk_inbox BEGIN SELECT write_through_pk_inbox(); END
;;
-- Tokens for every row, readable by any tool. Opaque to tools; the engine parses them.
CREATE VIEW pk_tokens(id, token) AS
  SELECT r.id, 'pkt1.t.' || m.value || '.' || r.id || '.' || r.rev || '.' || lower(hex(r.path))
  FROM records r JOIN pkf_meta m ON m.key = 'epoch'
;;
-- Operation status, by inbox number or by (principal, idempotency_key): pending | applied | rejected.
CREATE VIEW pk_status(n, principal, idempotency_key, op, state, error, id, token, result) AS
  SELECT n, principal, idempotency_key, op, state, json_extract(result, '$.error'),
         json_extract(result, '$.id'), json_extract(result, '$.token'), result
  FROM pk_inbox
;;
-- Convenience values: SQL types, numbers may be REAL (lossy above 2^63 and for long decimals).
CREATE VIEW pk_fields(id, key, type, value) AS
  SELECT r.id, j.key, j.type, j.value FROM records r, json_each(r.header) j
;;
-- Exact values: TEXT. Strings decoded; numbers as their exact decimal text from the header; true/false
-- as text; null as NULL; lists as their JSON text. Never passes a number through a binary float.
CREATE VIEW pk_fields_exact(id, key, type, value) AS
  SELECT r.id, j.key, j.type,
         CASE j.type WHEN 'text' THEN j.value WHEN 'null' THEN NULL WHEN 'true' THEN 'true'
                     WHEN 'false' THEN 'false' ELSE r.header -> j.fullkey END
  FROM records r, json_each(r.header) j
```
