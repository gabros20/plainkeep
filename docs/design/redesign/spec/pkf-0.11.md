---
doc: pkf-0.11
title: "PKF 0.11 · Plainkeep Format specification"
kind: spec
status: superseded
superseded_by: pkf-0.12
supersedes: pkf-0.10
date: 2026-11-29
---
# PKF 0.11 · Plainkeep Format specification

**Status:** superseded by [PKF 0.12](pkf-0.12.md) · **Date:** 29 Nov 2026 · **Supersedes:** [PKF 0.10](pkf-0.10.md)

**See also:** [Core r11](../engine/core-r11.md) · [Page 25 · The Obsidian-native format: decisions](../pages/25-plan-response.md) · [Page 26 · Format 0.11](https://claude.ai/artifact/3P1vzcWBdCsVUfNXR6qGC8)

**Status:** x

0.11 makes the format **Obsidian-native**. Until 0.10, PKF had its own idea of a name (a kebab-case slug),
of a link (its own resolver), of a header (its own grammar) and of when a file becomes a record (enrollment),
and the plugin and the engine spent much of their effort translating between that idea and what Obsidian,
phones, other editors and agents actually do. The prototypes showed the cost: making `[[Kitchen plan]]`
end up as `kitchen-plan.md` needed a hook on Obsidian's link click, a second rule for every other way a
note is born, a rename while the person might still be typing, and a link rewrite after it, and all of it
bought a different spelling of the same file name. The owner's decision ([Page 25](../pages/25-plan-response.md)):
**if it does not matter for the system and its processing, do not fight Obsidian.**

**The principle.** Any folder Obsidian opens is already a valid PKF vault. plainkeep adds meaning only where
it is asked to, and never renames or rewrites a note behind the person's back. Where PKF and Obsidian
differ, PKF does what Obsidian does, unless that would lose data or break on another system.

What that changes:
- **names are titles** (`Buy milk.md`), checked for portability, never renamed (§8);
- **links resolve as Obsidian resolves them** for navigation, while anything plainkeep *acts* on (a typed
  relation, a citation, an agent's write) needs one unambiguous target (§9);
- **the header is the YAML Obsidian's Properties read and write**, and the content hash is computed from
  values, not bytes, so a plainkeep write and an Obsidian write look the same (§6–7);
- **every Markdown file is a note**: `type` and `id` are optional, an `id` is written only when something
  needs a reference that survives renames, and nothing happens when a note appears (§5, §12, §13);
- **types are an optional layer**: a type is where new records go, which template makes them and what they
  must hold; it never moves a file (Part II). Templates are ordinary Obsidian template files, so Obsidian
  itself creates typed records;
- **opening a folder writes nothing**; the manifest appears when a feature that needs it is enabled (§4);
- **when another service carries the files** (Obsidian Sync, iCloud, git), it owns them, and plainkeep
  promises less, and says so (§28.3).

Each change cites its decision (R40–R50) on [Page 25](../pages/25-plan-response.md) and the test behind it in
`proto/review6/`. §34 lists every change and how a 0.10 vault converts. MUST, SHOULD and MAY follow RFC 2119.

Reference implementation and tests:
- `proto/review6/`: this round: `links/` (both resolution functions against Obsidian 1.14.4 and 1.15.1),
  `props/` (the header value model against Obsidian), `library/` (the 0.11 catalogue and Obsidian's own
  Templates and Daily notes), `carrier/` (identity and carrier mode), `names/` (portable names and git),
  `bridge/` (the plugin as a bridge, and the safe write route);
- `proto/review5/obsidian-linkfirst/`: the experiments that led here (creating the page at the link click,
  `FileManager.renameFile`, the 0.2 test plugin);
- `proto/review5/`, `proto/review4/`, `proto/real/` and older folders: the evidence behind the rules 0.11 keeps.

## How this document is built

| Part | What it is | Who needs it |
|---|---|---|
| **I · Files** | The vault, notes and records, properties, names, links, assets, sections, identity, the life of a note, conformance. **Appendix A** is its normative grammar | Every implementation |
| **II · Types** | Contracts, datatypes and the property vocabulary, templates and generated names, parts and wholes, behaviour keys, adding and changing a type, the library | Implementations that validate types (the `types` feature) |
| **III · Conventions** | `knowledge`, `evidence`, `media`, `action`, `obsidian`: what particular keys and sections mean | Implementations that offer those features |
| **IV · Capabilities** | `replication`, `tables` (with **Appendix B**), transitions: how a vault is stored and carried | Implementations that sync or keep rows |
| **V · Around the format** | Versions, exports, conversion and backups, the conformance suite, the changes | Everyone |

A **feature** is Part II (`types`), one convention or one capability; a vault lists the features it enables in
its manifest (§4). A vault with no manifest uses Part I only, and is fully valid.

**What an ordinary vault uses.** A person who wants a wiki, a knowledge base, tasks and a journal, in Obsidian
today and in plainkeep's own app later, and an agent that helps, use:

| Uses | Never needs to know about |
|---|---|
| Part I; `types` with the starter set; `knowledge`, `action` and `obsidian`; Obsidian's own Templates and Daily notes | `evidence`, `tables`, managed replication, transitions, the module sandbox, Appendix B |

Everything in the right column is opt-in, and no rule in the left column depends on it. A vault that only
ever uses Obsidian, with no plainkeep at all, is a Part I vault and needs nothing from anyone.

**What belongs in the format.** The format defines data, its meaning, and the **deterministic functions** every
implementation must compute identically: the header value model, the content hash, ids, portable-name and
collision checks, both link functions, section text, the projections, validation, and how replicas'
operations combine. Each is specified by rules **and** by shared test vectors (§33), and the vectors are
normative. Anything that depends on time, state or policy (scheduling, indexing, ranking, gates, retention,
what may leave the machine, the transport) is the engine's ([Core r11](../engine/core-r11.md)).

---

# Part I — PKF Files

## 1. Scope

PKF is an open format for personal and agent-maintained knowledge, work and records: notes, research,
tasks, people, sources, media, drawings, prompts, skills, workflows and data. **A PKF vault is a folder of
Markdown notes as Obsidian keeps them**: files named by their titles, an optional header of properties,
connected by wikilinks. plainkeep adds meaning (types, durable ids, conventions, sync, rows) only where a
vault enables it. (With the `tables` capability, dense record sets may be rows in one SQLite file, §29.)

Goals: readable without tools; parseable without a bespoke SDK; identical in meaning whether Obsidian,
plainkeep, another editor or an agent wrote it; usable from the first note without knowing the format;
safe for agents to change; copies that converge.

Non-goals: a fixed taxonomy; a naming scheme of its own; a query language of its own; an execution runtime;
deciding what is private.

## 2. Terms

| Term | Meaning |
|---|---|
| Vault | A folder of notes and assets. Any folder is one; a manifest is needed only for features (§4) |
| Note | Any Markdown file in the vault outside dot-folders and `ignore` globs (§5) |
| Record | A note that has a `type`, an `id`, or both; the word used where Part II or a feature applies |
| Property | A key and value in a note's header (§6) |
| Type | A contract that notes of one kind follow, kept in `plainkeep/types/` (Part II) |
| Template | An ordinary Obsidian template file that a type names; it creates notes of that type (§18) |
| Durable reference | A reference that must survive renames: by `id` (§12) |
| Asset | A non-Markdown file in the vault (§10) |
| Section | A heading and its own text, up to the next heading of any level (§11) |
| Plan | A set of changes the engine applies together, previewed and verified (§13; Core r11 §4.4) |
| Feature | Part II (`types`), a convention (Part III) or a capability (Part IV), enabled in the manifest |
| Library | The catalogue of types a vault installs from (§22) |
| Carrier | A service that carries the vault's files between copies: Obsidian Sync, iCloud, Syncthing, Dropbox, git (§28) |
| Context | Where a copy of the vault lives: its worktree folder and, in a git repository, its branch (§3.2) |

Terms of the capabilities (member, operation, epoch, encoding, transition) are defined in Part IV.

## 3. Vault layout

```
Home.md                any note may be the home page; none is required
<your folders>/        notes and assets, organised as the person likes
templates/             Obsidian's templates folder (its name is Obsidian's setting)
plainkeep/             the format's shared files, only when a feature is enabled (§3.1)
.plainkeep/            this device's files, here or outside the vault: never synced (§3.2)
```

**The folders are the person's.** PKF prescribes no folder at all. A type says where plainkeep *creates* new
records of that type (§16); nothing is ever moved because of its type, and a note may live anywhere.

### 3.1 `plainkeep/`: shared by every copy

```
plainkeep/
  vault.md          the manifest (§4)
  types/            one contract per type (`<name>.type.md`), with the types feature (§16)
  modules/          one record per module the vault requests (§14.3)
  members/          one record per member, with replication (§28.1)
  transitions/      one record per transition (§30)
  log/<member-id>/  each member's operation log, with replication (§28.2)
```

- `plainkeep/` exists only when a feature that needs shared files is enabled. Every file that the format or an
  engine produces for the vault, and that every copy must have, lives under it; nothing of plainkeep's is
  placed at the root or among the person's folders.
- It is an ordinary, visible folder, so every carrier carries it (Obsidian Sync never syncs a dot-folder other
  than its own configuration folder). An Obsidian plugin MAY hide it from the file explorer as a reversible
  preference.
- **Files under `plainkeep/`, and in the templates folder, are configuration**: they are notes Obsidian shows
  and resolves, but plainkeep addresses them by path. They are never candidates of a bare-name `target` (§9.3)
  and never reported as duplicate names (§8.2). Their names keep bare links away from them: contracts are
  `<name>.type.md`, templates `<Name> template.md` (§16, §18). (`proto/review6/`: with contracts in a root `types/`
  folder, `types/task.md` and `templates/Task.md` were a duplicate name; the quick switcher ranked both above the
  person's own `Meeting.md`; and `[[Task]]`, with no note of that name, silently opened `templates/Task.md` instead of
  offering to create the note.)

### 3.2 `.plainkeep/`: this device only

```
.plainkeep/
  vault.sqlite      records of every type stored as table (§29), if any
  engine/           engine state, one folder per context: index, journals, custody, caches
```

- **Rule: every file that the format or an engine produces or uses only on this device is device
  state.** It is never replicated as files.
- **It is not a cache.** On a device with table records, `vault.sqlite` holds them. A copy
  builds it from the other copies' operations (§28), never by copying the file.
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
  variant (§28.8); a vault on such a volume keeps its device state elsewhere and promises *written*.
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
  so a restored state is caught before it reuses one (§28.2).
- Obsidian neither shows nor indexes dot-folders, and Obsidian Sync never syncs them.

### 3.3 What the tree contains

- **Dot names are hidden and reserved.** Files and folders whose names start with a dot are never notes or
  assets. This covers the `._<name>` companions macOS writes on FAT and exFAT volumes, which every reader and
  every inventory MUST ignore, and `.obsidian/`, `.trash/` and `.git/`.
- **`ignore` globs** in the manifest (§4) exclude paths from indexing, validation and every plainkeep write.
  An ignored note is still a link target, as Obsidian's *Excluded files* are: ignoring never changes where a
  link goes (Appendix A, I).
- **Discovery never follows** a symbolic link, a Windows reparse point, or a mount point onto another volume;
  each is listed and reported, and nothing is read through it (Appendix A L7).
- **Names are read from the file system**, as stored. A name in NFD (as some tools write on macOS) is reported
  (§8.1) and never rewritten; Obsidian lists it under its NFC spelling, so a check that reads names from
  Obsidian's file list misses it (`proto/review6/bridge/`).
- **Finding a vault:** any folder is one. A folder with `plainkeep/vault.md` whose header has `type: vault` is a
  vault with features.

## 4. The manifest: `plainkeep/vault.md`

**Opening a folder writes nothing.** No manifest, no starter folders, no setting. The manifest is written,
with the person's consent, when they enable a feature that needs vault identity or shared configuration:
`types`, a convention, `replication` or `tables`. Part I needs no manifest.

```yaml
---
type: vault
id: pk_9f2c41aa07d3e5b1c2d4
format: "0.11"
features:
  - types
  - knowledge@0.11
  - action@0.11
  - obsidian@0.11
templates: templates
ignore:
  - "Archive/Old export/**"
owner: human:tamas
timezone: Europe/Budapest
language: en
---
What this vault is for, in a few sentences, for any reader or agent.
```

`format` and `id` are REQUIRED. The other keys:
- `features`: Part II (`types`), each convention and capability the vault uses, with its version
  (`knowledge@0.11`). A bare name means the version of `format`.
- `templates`: the templates folder, the one Obsidian's core Templates plugin uses (default `templates`).
- `ignore`: globs (Appendix A, I).
- `files_sync`: `carrier` (default) when a carrier moves the files, `plainkeep` when only the engine does (§28).
- `epoch`: the transition counter, with `tables` or transitions (§30). Default 1.
- `retire_after`: days after which a member not heard from may be retired (§28.1). Default 90.
- `owner`, `timezone` (what "today" means for daily notes, due dates, freshness and schedules), `language`.

**When a feature gives `type` or `id` a meaning** in a folder whose notes already use those keys for something
else, enabling it shows the collisions first (`proto/review6/` conversion cases); nothing is rewritten.

**Write fence.** An implementation MUST NOT write to a vault whose `format` it does not support, or that lists
a **capability** it does not implement (`replication`, `tables`); it opens such a vault read-only and says why.
A **convention** or `types` it does not implement fences only the notes whose contract uses it. During a
transition that changes the format, `format` is `migrating` (§30). A reader that does not implement a listed
feature MUST still read the vault under Part I and SHOULD say which features it ignores.

## 5. Notes and records

**Every Markdown file is a note.** A `.md` file outside dot-folders and `ignore` globs is a note, whatever it
holds: an empty file, a file with no header, a file with an unparseable header. Nothing enrolls it, renames it,
moves it or adds to it when it appears. A note is called a **record** where it has a `type`, an `id`, or both.

A note is a **path**, a **header** (its properties, possibly none) and a **body**.
- **Header**: an ordered map from keys to values, read by the value model of §6.
- **Body**: Markdown text (CommonMark plus wikilinks, embeds and block anchors), §6.2.

Core properties. None is required by Part I:

| Key | Meaning |
|---|---|
| `type` | Names a contract (Part II). Without the `types` feature, or without that contract, it is an ordinary property (`type-absent`, a diagnostic) |
| `id` | A durable identifier, never reused and never changed (§12). Form `pk_` + 20 lowercase base32 characters |
| `kind`, `status` | A subtype and a lifecycle state the contract allows |
| `aliases`, `tags`, `cssclasses` | As Obsidian uses them: other names for search and suggestions (they never resolve a link, §9), facets, styling |
| `created`, `updated` | Dates or datetimes |
| `description` | One sentence |
| `author` | An actor (§14) |
| `external_ids` | `system:id` strings identifying this note in other systems (§12.4) |
| `derived_from`, `generated_by` | Written by the kernel on generated notes (§14.1) |

The **title** of a note is its file name without `.md`, as Obsidian shows it. A `title` property and a first
`# ` heading are the person's content; plainkeep indexes them for search and never derives a name from them
after creation.

Unknown keys MUST be preserved by every writer and MUST NOT make a note invalid.

## 6. Properties

### 6.1 The header and its value model

**The header is YAML, as Obsidian's Properties read it.** Every rule below was measured on Obsidian 1.14.4 and 1.15.1,
identically on both (`proto/review6/props/`: 184 header files and 3,134 probe strings through Obsidian's own
`parseYaml`, 0 disagreements); the reference reader is `props11.py` and its vectors are normative (Appendix A, H).

**Where the header is.** A header opens on the first line of the file when that line is exactly `---` (a byte-order mark
before it is dropped, and LF, CRLF or a lone CR end the line), and closes at the first later line that starts with `---`
or is `...`. A file with no such opening (a leading blank line, `--- ` with a trailing space) has no header. Obsidian has
two readers that disagree on three inputs, and its writer then damages the file, so plainkeep reads as Properties shows,
reports the case, and never writes that header: a header after a byte-order mark (`header-after-bom`) or with lone CRs
(`header-lone-cr`), where `processFrontMatter` prepended a second header; a closing line that is not exactly `---`
(`fence-not-exact`), where it threw.

**The value model.** A header is a map from keys to values:
- **keys** are text; spaces are allowed (`date created`), case matters, a quoted key is its text; a plain key YAML would
  type (`1:`, `true:`) is read as its text with the diagnostic `key-not-text`;
- **values** are null, true or false, numbers, text, or lists of these, read by the **YAML 1.2 core schema**, as Obsidian
  reads them:
  - text: `yes`, `no`, `on`, `off`, `y`, `n` in any case, `1_000`, `0X1F`, `0b101`, `10:30`, dates (`2026-11-29`) and
    datetimes, `a#b`, and anything quoted. A date is text whose form a contract's `date` datatype checks;
  - true and false: `true`, `True`, `TRUE`, `false`, `False`, `FALSE`;
  - null: `~`, `null`, `Null`, `NULL`, and nothing at all;
  - numbers: `12`, `-12`, `+1`, `017` (decimal 17), `12.50`, `.5`, `5.`, `1e3`, `0x1F`, `0o17`. A number is an **exact
    decimal** in the model; it is **portable** when it has at most 15 significant digits and an integer part of at most
    2^53 − 1. A non-portable number (`12345678901234567890`, `1e400`) is `number-not-portable`: Obsidian's next write
    changes it (rounded, or `.inf`), so writers write such values as quoted text, which a `number` property accepts;
- **outside the model** (`unsupported-value`, kept byte for byte, never written by plainkeep): nested lists and maps,
  anchors and aliases, tags (`!!str`), `.inf` and `.nan`, and an unquoted `[[link]]`, which YAML reads as a nested list.
  A link in a header is always quoted: `up: "[[Kitchen renovation]]"`. (`v: [[a]], [[b]]` makes the whole header
  unreadable, in Obsidian too.) Mixed lists (`[a, 1, true]`) are in the model, but Obsidian cannot edit them in
  Properties, so writers do not write them;
- **an unreadable header** (invalid YAML: `a: b` as a value, a tab before a key, an unclosed quote, a directive, a
  top-level list or scalar) has **no properties**, as in Obsidian, and is `invalid-header`;
- **duplicate keys**: Obsidian shows no properties at all for the file, and neither does PKF (`duplicate-key`). Such a
  note has no readable `type` or `id` until the person fixes it.

**Multi-line text** (`|`, `>`) and quoted text with YAML escapes are read as YAML says. Properties' widget types are
vault-wide per key name, which is why one name has one datatype (§17).

**How plainkeep writes a header** (measured: 2,430 edits read back by Obsidian, every edited key exactly as intended,
every untouched key unchanged, every untouched line, both fences and the body byte for byte):
- only the keys it changes; a changed key is rewritten in place, a new key goes after the last one, a removed key's
  lines go;
- lists as block lists (`  - a`); text quoted with double quotes only where YAML needs it, and also where an older YAML
  reader would misread it (`yes`, `no`, `on`, `off`, `y`, `n`), so plainkeep never quotes less than Obsidian does
  (3,080 strings: 2,974 decided as Obsidian decides, 106 quoted where Obsidian does not, 0 the other way);
- never through Obsidian's `processFrontMatter`, which rewrites the whole header (it changed 81 of 162 headers on a
  call that changed nothing: comments dropped, quotes and numbers re-printed, anchors expanded) and damages the three
  cases above.

### 6.2 Body

Everything after the header: **CommonMark 0.31.2**, plus wikilinks, embeds and block anchors (§9, §11),
parsed as Appendix A L1 says. A byte-order mark and CRLF line endings are accepted, and a lone CR is a line
ending, as in CommonMark.

**Fenced and indented code, code spans, autolinks and raw HTML are opaque.** Inside them, nothing counts:
headings do not start sections, ` ^id` endings are not anchors, `[[...]]` is not a link, and `## Name` does not
end a sealed section. Extracted text goes inside a fence (§25), so OCR text that contains `# ` or `^t0001`
cannot create phantom headings or anchors.

## 7. Content hash and revision

**The content hash is computed from values, not bytes** (Appendix A, C; reference `props11.content_hash`):
1. the header's value model (§6.1) as canonical JSON (RFC 8785: keys ordered by UTF-16 code units, numbers in
   ECMAScript form), with two PKF rules: a non-portable number is written with every digit, and a value outside the
   model is hashed by its source text;
2. the body: every CR LF and lone CR becomes LF; blank lines are removed at both ends; a non-empty body ends with
   exactly one LF; everything else is kept byte for byte, with no Unicode normalisation;
3. the hash is the lowercase hex SHA-256 of the JSON, a LF, and the body.

Measured against Obsidian's own rewrites (`proto/review6/props/`): a call that changed nothing kept the hash in 140 of
162 headers it rewrote or left; every one that changed is explained (6 numbers Obsidian really changed, 16 values outside
the model, 2 headers it damaged); a real change of a value changed the hash in 162 of 162.

A header that Obsidian rewrote (block lists for flow lists, other quotes, dropped comments) has the same hash,
so **the same hash means no change**, whoever wrote the bytes. A note whose header cannot be read
(`duplicate-key`, a parse error) is hashed over its raw bytes, and is read-only for plainkeep's header writes.

**Revision**: SHA-256 of the vault-relative path as written (NFC), a LF, and the content hash. A rename is a
new revision of the same content.

**Writers keep the bytes they do not change.** plainkeep never rewrites a header into a canonical form: lines
of untouched keys stay byte for byte, a changed key is written in place, new keys go at the end, and values are
written as Obsidian writes them (block lists, `"[[links]]"` quoted, strings quoted only when YAML needs it).
(0.10 required writers to sort and restyle every header, which made every plainkeep write a visible diff.)

## 8. Names

**A note's name is its title.** The file name is what the person or the program that created the note chose:
`Buy milk.md`, `Weekly sync.md`, `2026-11-29.md`, `Résumé ideas.md`, `メモ.md`. PKF has no slug and no naming
scheme of its own. Names in a vault from 0.10, which are slugs, are valid names and are kept.

### 8.1 Portable names

A name is **portable** when it works on every system a vault reaches (Windows, macOS, Linux, iOS, Android, git
on a case-sensitive or case-insensitive disk) and in an Obsidian link. Per path component, file or folder:
- none of `< > : " / \ | ? *` or control characters U+0000–U+001F and U+007F; in a note's name also none of
  Obsidian's link breakers `# ^ [ ] |`;
- not a Windows device name (`CON`, `PRN`, `AUX`, `NUL`, `COM0`–`COM9`, `LPT0`–`LPT9`, `COM¹`, `COM²`, `COM³`,
  `LPT¹`, `LPT²`, `LPT³`), in any case, with or without an extension;
- no leading dot (§3.3), no trailing dot or space;
- at most 255 UTF-8 bytes; the vault-relative path at most 1023 UTF-8 bytes. Implementations warn when the
  vault-relative path exceeds 200 UTF-16 code units (the Windows path limit with a typical root);
- written in NFC.

**The check reports and never renames.** A name that is not portable is `name-unportable`, with the reason; it
stays as it is. Names plainkeep creates are always portable (§8.3).

Measured on this Mac (`proto/review6/names/`): APFS treated all 16 probe pairs as one file, including `ß`/`ss`,
`ﬁ`/`fi`, `İ`/`i̇` and two pairs new in Unicode 16.0; spaced and Unicode names (`Kitchen plan.md`, `Résumé ideas.md`,
`メモ.md`) stayed stable through every git checkout, clone and branch switch.

### 8.2 Collisions

Two entries of one folder whose names have the same **collision key** (Unicode's canonical caseless match,
NFC(fold(NFD(name))), with the pinned Unicode 16.0 table, Appendix A N) are a `name-collision`: `Notes.md` and `notes.md`, `Café.md` composed and
decomposed, `Projects/` and `projects/`. A case-sensitive git checkout can hold both; a Mac or a Windows disk
cannot. A collision is reported and never renamed, and nothing is deleted because one of the two disappeared
from a case-insensitive checkout. **In a git checkout the check also reads the git index and the branch being checked
out**: on the folder alone it never sees the pair, because the disk already merged it (§28.3).

**Names need not be unique across the vault.** Two notes called `Ideas.md` in different folders are normal, as
in Obsidian; links to them follow §9. plainkeep reports such a pair as `same-name` only where it matters: a bare
link to that name is then host-dependent for navigation and ambiguous for actions (§9.3). Configuration
(§3.1) is never reported.

### 8.3 Names plainkeep writes

When plainkeep creates a note it names it from the title (or from the type's `name_format`, §18):
- forbidden characters (§8.1) become spaces; runs of whitespace become one space; leading and trailing spaces,
  leading dots and trailing dots are removed; an empty result is `Untitled`; a device name gets ` note` after its
  device part (`CON` → `CON note`, `nul.txt` → `nul note.txt`: Windows reads a device name up to the first dot);
- written in NFC, cut to fit 255 bytes at a character boundary;
- when the name's collision key is taken in the folder, Obsidian's own suffix: ` 1`, ` 2`, … (`Weekly sync 1.md`).

`Re: budget / Q4?` becomes `Re budget Q4.md` (`proto/review6/bridge/`). The title the person typed stays in the
note where a template puts it (`# {{title}}`).

## 9. Links

### 9.1 Forms and where links are

| Form | Meaning |
|---|---|
| `[[Name]]`, `[[Name\|label]]` | A note or asset by name |
| `[[folder/Name]]` | By a path suffix, or a full vault path |
| `[[/full/path]]`, `[[./x]]`, `[[../x]]` | Root-anchored or source-relative |
| `[[Name#Heading]]`, `[[Name#A#B]]`, `[[Name#^id]]` | A section (§11), a nested heading, or a block |
| `![[...]]` | An embed of any of the above |
| `[text](Note.md)`, `[text](../dir/Note%20one.md)`, `[text](<Note one.md>)`, `[text][ref]` | Markdown links, inline or reference-style |

**Where links are** is defined on the parsed document (Appendix A L1): header values that are exactly a quoted wikilink,
then body occurrences in document order. Text in code, autolinks and raw HTML is never a link. **Link text is parsed as
Obsidian parses it** (`proto/review6/links/`, every one of 297 cases equal to Obsidian's own parse): a wikilink splits at
its first `|` (not at position 0), a trailing `\` is dropped (Obsidian's table-cell escape), no-break spaces become
spaces, the text is trimmed and normalised to NFC, and the link path is everything before the first `#`. A Markdown link
destination is CommonMark's (`<...>`, or no spaces), external when it holds a `:` without a leading `./` or `../`, and
decoded as `decodeURI` decodes (which keeps `%2B`, `%3B`, `%23`, `%2F` escaped); **a malformed `%` sequence is not a
link** in Obsidian, and not in PKF.

**Case** is matched as Obsidian matches it: with ECMAScript `toLowerCase`, not a full case fold. `Straße` matches
`straße` but not `STRASSE`; the ﬁ ligature matches only itself; `İ` matches `i` + U+0307 and `ı` only itself; a final
sigma is not final once `.md` is appended (`ΟΔΟΣ` reaches `οδοσ.md`, `οδος` does not). Implementations pin the
mapping (`jscase.py`: 55 code points where it differs from Python's Unicode 15 tables, all new in Unicode 16).
(Collisions on disk use a full fold, §8.2, because that is what file systems do.)

### 9.2 `navigate`: what Obsidian opens

`navigate(link, source)` is Obsidian's resolver, read from its code and checked against both versions on every case
(225 resolved, 37 unresolved, 5 not a link: all equal to Obsidian):
1. **Candidates** are the files whose name, lowercased, equals the link's last component lowercased. When that component
   contains a dot it is looked up as written first, and `.md` is appended only if nothing has that name (so `[[a.b]]`
   opens an attachment `a.b` even when `a.b.md` exists). No candidate: **unresolved**.
2. A bare name (no `/`) with exactly one candidate resolves to it.
3. `./` and `../` prefix the source's folder (`..` above the root is clamped to the root); an exact path wins; otherwise
   the rewritten path falls through to step 5.
4. A leading `/` is stripped; an exact vault path (case as in §9.1) wins over everything, a sibling included; a link that
   began with `/` and has no exact match is unresolved.
5. Otherwise the files whose lowercased path **ends with** the link, a plain string suffix not aligned to path
   components: first those whose path starts with the source's folder (a plain string prefix), then the rest; each group
   by path length in UTF-16 units.

**Ties.** When two candidates are equally ranked (same group, same length), Obsidian opens the one that comes first in its
internal file order, and **that order is not stable**: three fresh launches of one version on an identical vault gave
three different orders, and deleting and re-creating a file moved it to the end within one session. No version pin can
record it. `navigate` returns the candidates and `host-dependent`; Obsidian's choice is one of them.

**Aliases never resolve** (`[[Nick]]` for a note whose `aliases` has `Nick` is unresolved, in Obsidian too). A body link to
a page not yet written is **unresolved**, which is normal.

### 9.3 `target`: what plainkeep may act on

Typed relations, citations, link rewrites and every write an agent derives from a link use `target(link, source)`, which
resolves only where the answer is stable and is the file Obsidian opens:
- an **exact vault path**, with or without `.md`, a leading `/` allowed;
- a `./` or `../` path that is exactly a file, else `missing no-such-path`; above the root, `missing outside-vault`
  (where Obsidian clamps);
- a **unique name**: exactly one candidate; two or more is `ambiguous same-name`, with the candidates;
- a **path suffix** that is aligned to path components **and is the only string-suffix match**: `[[b/x8]]` with
  `cmp/a/b/x8.md` and `cmp/ab/x8.md` has one aligned match, but Obsidian opens the shorter `cmp/ab/x8.md`, so it is
  `ambiguous unaligned-competitor`;
- a **Markdown link** only by its real relative (or root) path, `.` and `..` normalised, nothing appended, no name search;
- finally, an **agreement check**: an answer Obsidian would not open is `ambiguous host-differs`. (It fired on 2 of 297
  cases, both Markdown links shadowed by Obsidian's name search: `[m](mdshadow.md)` from `md/` opens the root
  `mdshadow.md`.)

Anything else is `ambiguous` (with candidates) or `missing` (`no-such-name`, `no-such-path`, `outside-vault`, `bad-path`,
`not-aligned`, `needs-extension`). Measured: 176 resolved, 58 ambiguous, 58 missing; **wherever `target` resolved, both
Obsidian versions opened that same file** (0 disagreements). A typed relation whose link is not one `target` is a Typed
fault, and its repair writes the full form (§9.4). Configuration (§3.1) is never a bare-name candidate of `target`.

### 9.4 Bindings and the forms plainkeep writes

**Bindings.** The index keeps each link's last `target`. When a change makes a link that had one become ambiguous or
reach another note (a same-name note appeared, a sync delivered one), plainkeep reports `became-ambiguous` or
`retargeted` once, with the old target and a repair (the path form).

**Forms plainkeep writes**, in this order: the **bare name** when `target` resolves it from the source; else the
**shortest component-aligned path suffix** that `target` resolves; else the **full vault path**; `.md` is kept when the
name has a dot (`a.b.md`, because `a.b` would name an attachment). Every form was checked: 1,308 wikilink forms from 12
source folders, each resolving back to its target in both versions, also when written into real notes. Obsidian's own
"shortest path" writes only the bare name or the full path; it agrees with plainkeep in 1,080 of 1,308, and in three cases
its own form does not reach its target (`dot/a.b`, `100%%20done.md`, a bare Markdown name shadowed by a root file), which
plainkeep's forms avoid.

**Markdown links**, written only when the person's setting asks for them, are real relative paths: each segment
percent-encoded as UTF-8 except `+ ; , = & $ @`, which stay literal (Obsidian's `decodeURI` would keep `%2B` escaped),
and `./` written when a bare relative name would be shadowed.

## 10. Assets

An asset is a non-Markdown file inside the vault. Assets are not notes.
- **Where they go** is Obsidian's *Default location for new attachments* when Obsidian adds them, or where the
  person or plainkeep put them. PKF prescribes no attachments folder.
- **Links to assets** resolve by §9 like links to notes, with their extension (`[[photo.jpg]]`,
  `![[diagram.png]]`).
- **Properties** of a note that owns a file: `file` (datatype `file`, the note's main asset), `media_type`
  (IANA), `bytes`.
- **Files whose links a vault understands** (JSON Canvas, Excalidraw) are the `media` convention's (§25).
  Under Part I alone they are opaque assets.
- Renaming an asset is the host's job, as for a note (§13.5).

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
| **Selector** | the own text of one section, hashed (first 16 hex characters of SHA-256) | citations (§23) |
| **Seal** | each sealed section's whole **subtree** (its own text and all its child sections), normalised as own text | the `media` convention's seal (§25) |
| **Review** (`vp2`) | the canonical record, with the lines of append-only sections removed **line by line** where they match the convention's line grammar; any other content under those headings is reviewed | review attestations, `evidence` (§24) |

**Heading matching** for `[[Name#Heading]]` and nested paths: NFC, runs of whitespace collapsed,
trimmed, the pinned case fold. Nested paths name ancestors in order, not necessarily contiguous
(Appendix A L6). Two headings that match one link are resolved by selector when the link carries one,
and are `ambiguous-heading` otherwise.

**Chunks** for retrieval are derived by engines from the same spans (one per section, plus text before
the first heading); they are an index, not part of a record, and token estimates live only there.

## 12. Identity

### 12.1 Paths and ids

**A note is addressed by its path within one operation.** Ordinary operations (open, edit, link, search) name a note
by its vault-relative path, and a write carries the revision it was read at (§7) as its precondition; a write against a
path whose revision changed is refused. **A path and revision never outlive one operation**: when another note takes a
renamed note's old path with the same bytes (an empty `Untitled.md` is the common case), the revision matches and the
write would land in the wrong note (12 of 12 in `proto/review6/carrier/`; with different bytes it was refused 24 of 24).
Anything kept longer (an agent that will come back to "that note") is a durable reference, by id (§12.2).

**An `id` is a durable identifier**: it travels with the file through renames and moves, and is never reused or
changed. It is **optional**. A note without one is fully valid and works everywhere: in Obsidian, in plainkeep,
for agents.

### 12.2 Durable references need an id

Some references must survive the note being renamed or moved, by the person, by Obsidian, or on another device:
- a **citation**'s target (§23.1);
- a **saved agent reference** (an agent that will come back to "that note" later);
- a **table row linked to a note** (§29);
- a note carried by **managed replication** (§28.4);
- a note of a type whose contract says `id: required` (§16): records plainkeep tracks, such as tasks and
  invoices.

**An id is written only by an explicit, verified step of the action that needs it.** Creating a citation to a
note that has no id first writes the id into the target, through the safe write route (Core r11 §4.6), and
verifies it by re-reading the file, and only then writes the citation. Nothing assigns ids in the background,
and opening, editing or moving a note never adds one. A note of a type with `id: required` gets its id when
plainkeep creates it; one made by Obsidian's own template gets it the first time plainkeep acts on it as a
record, as a step of that action.

**Form.** `pk_` plus 20 lowercase base32 characters (RFC 4648 alphabet), random unless derived (§12.4). Ids
carry no time.

### 12.3 Contested ids

**Two files with one id** (a Finder copy, a template that carried an id, two devices that each assigned an id
and a carrier that merged them) are `id-contested`. Both files are kept; references to that id are held, shown
with both candidates, and act on neither until a person chooses; nothing is rewritten or renumbered by itself.
Templates never carry an id (§18), so a note made from one never inherits one.

**The first-assignment race.** In carrier mode, a laptop and an offline phone can each give the same note a
different id and each create a reference to their own. The carrier keeps one header; the other reference then
names an id no note has and is `missing`, never redirected to another note. Where a workflow promises shared
identity at once, it creates the note with its id before the note syncs, or lets one writer assign ids
(`proto/review6/carrier/`).

**How ids are kept straight** (`proto/review6/carrier/`: six modelled carriers, 15 scenarios and 4,200 random histories;
E1–E8 name the rules the runs needed):
- **An id is resolved only by reading headers**, never from a remembered binding (E1: resolving by the last binding
  misdirected 611 references in 300 histories, 13 agent writes into another note).
- **Two paths with one id are `settling` for four scans** (references held, no item), then `id-contested` until a person
  answers (E2). The hold trades items for safety: with no hold, 420 more items and 5 instead of 23 misdirects per 300
  adversarial histories, all in the class below.
- **Holds, resolutions and confirmed deletes travel in the log** as feature state (§28.3), so every device holds the same
  ids and a person's answer reaches references saved on other devices (E3, E8).
- **A confirmed delete remembers the note's id**: if that id shows up again on any file, it is held as `id-reappeared` (E4).
- **An id that leaves a note that is still there** while another file holds it is held as `id-left-note` (E5): a carrier
  that keeps the last writer can drop plainkeep's id line when another device edits the note at the same moment.
- **The engine that wrote an id remembers it** (path, id, body); if the id is nowhere for four scans and the note still
  looks like that body, references to it are held as `id-competing` (E6). Conflict copies and iCloud's hidden versions are
  read for competing ids with the same similarity check.
- **An evicted placeholder keeps its remembered id only while its metadata is unchanged** (E7).

**The one case no observer can tell apart:** a note copied outside plainkeep (a Finder copy, a template that carried an id)
whose original is then deleted outside plainkeep. The copy now holds the id alone, exactly as a rename would, and
references follow it (23 of 13,063 resolutions in 300 adversarial histories; 0 in ordinary ones). A delete through
Obsidian with the plugin, or through plainkeep, is caught (`id-reappeared`).

**Mitigations, measured.** Giving plainkeep-made records their id at creation removes the race for them (6 of 6 references
resolved on every carrier). Deriving ids from bytes, as 0.10 did, gave one id to two different notes with identical bytes
at one path (6 misdirects), so 0.11 does not use it.

### 12.4 External and derived ids

`external_ids: ["gmail:18c2f…", "x:1795…"]`. Within one vault, a `system:id` pair belongs to at most one
record.

**A note created from an external object has a deterministic id** (Appendix A C5):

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

**Ids derived inside the vault** use the same construction with a claim of their own, so that two copies
that give the same record an id give it one id: a journal entry named by `{period}` (§19) gets, when it needs
an id, the claim `pkf-period:<type>:<period>`. (0.10 also derived ids for arrivals from their bytes; there are
no arrivals in 0.11.)

Ids that are not derived are opaque random values (`pk_` plus 20 lowercase base32 or hex
characters). They carry no time: a creation time inside an id travels everywhere and misleads after
imports and clock drift.

## 13. The life of a note

Every step, in one place. Each step plainkeep takes is a **plan** (Core r11 §4.4): previewed where it changes
more than the note in front of the person, applied through the safe write route, verified by re-reading, and
reported.

### 13.1 Open

Opening a folder reads it and writes nothing: no manifest, no ids, no header, no moves, no attention items for
ordinary notes. Diagnostics (non-portable names, collisions, same-name pairs, contested ids, unreadable headers)
are shown on request and never acted on by themselves.

### 13.2 Create

**Anyone creates notes, anywhere**: Obsidian (Cmd+N, a click on a link to a page not yet written, the quick
switcher, a template, a daily note), another editor, a script, an agent, a sync. Each is a note from its first
byte, named as its creator named it. Nothing renames, moves or rewrites it afterwards.

**Through plainkeep** (a command, the plugin's *New record*, an agent through MCP): **type and title in; path
out.** The note goes in the type's `folder`; its name comes from §8.3 and the type's `name_format`; its content
is the type's template filled in (§18); it gets an id only if the type requires one (§12.2). The same result
comes from Obsidian's own *Insert template* on a note the person named, except for the id.

### 13.3 Edit

An edit is a plan of `put` steps from the engine, or bytes another editor wrote. Validation runs on what a plan
changes (§15): **a plan is refused only for a fault it introduces** on a note it writes, or on a typed relation
of any other record (deleting a note another record relates to by `up:` is refused). Faults present before the
plan never refuse it. A body link to a page not yet written is normal (`unresolved`).

### 13.4 Retype

Changing `type` is an ordinary edit of one property. The note is validated against the new contract; a kind or
status the new type does not allow is shown, not dropped silently; **nothing moves**. A note in a frozen status
cannot be retyped (§20).

### 13.5 Rename and move

**The host renames, and updates the links.** In Obsidian, a rename or a move from the file explorer goes through
Obsidian, which rewrites every link to the note when *Automatically update internal links* is on (tested: every
link form, in header properties too, in milliseconds, through the editor of an open note;
`proto/review5/obsidian-linkfirst/`). Because names are titles, Obsidian's rewrite is exactly the right one:
`[[Kitchen plan]]` becomes `[[Kitchen renovation]]`.
- **When plainkeep renames** (a command, an agent) while Obsidian is open, it asks Obsidian to do it through the
  bridge (Core r11 §9), so the result is Obsidian's. When *Automatically update internal links* is off, Obsidian
  would stop and ask, so plainkeep's rename becomes a **proposal** the person carries out (§27).
- **Headless** (no Obsidian), plainkeep renames the file and rewrites the links itself, in the form Obsidian
  would write (§9.4), and verifies them by re-reading.
- **Not covered by any host**: `.base` files (Obsidian does not rewrite them), canvases and Excalidraw files
  outside Obsidian, and renames made in Finder or a shell. plainkeep reports the links that broke and offers the
  repair; for a note with an id it can show which note the link meant.
- A note's `id` survives every rename. **Aliases are not added**: a rename is not a reason to keep the old name.

### 13.6 Supersede, archive, delete

- **Supersede**: `status: superseded` and `superseded_by`, where the type has them; the note is kept.
- **Archive**: a status the contract lists (`archived`, `dropped`, `snapshot`), or a move the person makes.
- **Delete**: the person's or the host's act. Through plainkeep, a note that a durable reference or a typed
  relation reaches is not deleted without showing what would break. A file that disappears is an observation,
  never a delete by itself (§28).

### 13.7 Convert from 0.10

`plainkeep convert` (Core r11 §11.1) previews and, on request, applies the changes a 0.10 vault needs (§34.1).
Nothing converts by itself, and a 0.10 vault opens read-only for writes that would depend on a converted rule.

## 14. Provenance

### 14.1 Actors and provenance

An actor is `human:<id>`, `agent:<name>` (e.g. `agent:claude-fable-5.2`) or `process:<id>`. `author`
names who wrote a record. An actor is **attribution, not authentication**: until membership carries
authenticated keys (§28.1), anyone who can write the vault can write any actor's name.

**Generated records carry their provenance.** A record written by a module carries
`generated_by: <module>@<version>` and `derived_from: [<id>, …]`, the records the module read to produce
it. These keys are written by the kernel, never by the module. A generated record without `derived_from`
cannot be traced, and engines treat it as derived from everything its module could read.

### 14.2 Privacy is not part of the format

PKF does not classify records as private or public. What a program may send off the machine, publish or
export is the policy of the engine or tool that reads the vault (Core r11 §5, §6.2). Such a policy may
match anything a record has: a tag, a type, a link to an area such as `health`, a path. Every key is
preserved (§5), so a vault may keep a key such as `sensitivity` for its tools to read; the format gives it
no meaning. Whatever the policy, a vault in a synced folder is as private as the service that carries it.

### 14.3 Requests, grants and revocations

`plainkeep/modules/<name>.md` records what the vault asks a module to be allowed: the module, a version
range, the artifact's SHA-256 and the capabilities. Requests from different copies combine with **deny
on conflict**, and a removal is a revocation. A request **grants nothing by itself**: each member decides,
and checks a grant **when the call runs**, bound to the provider's local configuration. Revocations are
operations in the log (§28), and each device remembers every revocation it has seen, and how far it had
read each member's log, outside the vault: restoring an old log and an old grant database together
cannot bring a revoked grant back.

## 15. Conformance

| Level | A vault conforms when |
|---|---|
| **Files** | Every note's header is readable by §6 (or reported); names are portable and collision-free (§8), or reported; every id is unique, or `id-contested` is reported. Nothing else: an empty folder of Markdown files conforms |
| **Typed** | Files, plus, with the `types` feature: every `type` names a contract; required properties are present; statuses, kinds, datatypes and kind scopes match; the behaviour keys hold (§20); every typed relation and `file` link has one `target` (§9.3); every number is portable (§6.1). Body links that are unresolved, host-dependent or ambiguous are diagnostics, never faults |
| **Feature** | Typed, plus the rules of each convention and capability the manifest lists |

An implementation states the level and the features it supports, and proves Files conformance with the
**conformance suite** (§33). **A plan is judged by what it introduces** (§13.3): faults already in the vault
never refuse it. A reader MUST NOT reject a vault for unknown properties, unknown types or broken links; it
reports them.

**Safe to edit anywhere.** Editing a vault in any Markdown editor, with or without plainkeep, is safe in this
precise sense, which every implementation MUST keep:
1. bytes written by another editor are preserved, never normalised back; a same-hash header is no change (§7);
2. nothing is deleted because a file failed to parse, was renamed, or disappeared from view;
3. no id is silently reassigned, and none is minted except as a step of an action that needs it (§12.2);
4. **no note is renamed, moved or rewritten because it appeared**, or because of its type;
5. every operation that cannot proceed is explained, and any repair is shown before it is made;
6. **saves are not atomic for readers**: an editor can leave a file empty for a moment (in-place savers
   truncate, then write: Cursor, under a millisecond) or absent for a moment (savers that replace the file:
   Typora), and leave scratch files beside a note (`<name>.md.sb-*` from the macOS atomic write, `<name>~.md`,
   which Typora uses to hold the **old** bytes for about 20 ms, `.<name>.md.swp` from vim). Scratch names are
   never notes, and nothing acts on an empty or missing file until a re-read after a settle interval agrees;
7. **only a note's bytes are part of it.** Extended attributes (Finder tags, custom attributes) are kept by
   Typora and Cursor and dropped by vim (29 of 29 saves) and git, so nothing may depend on them.

---

# Part II — Types (the `types` feature)

Part I knows that a note may name a type. Part II says what a type is: a contract that records of one kind
follow, kept in `plainkeep/types/`. It is a feature: a vault enables it in its manifest, and a vault without it
is complete.

**A type never moves a file.** It says where plainkeep *creates* new records of the type, which template
makes them, what they must hold, and which parts lock in which status. A record may live in any folder; moving
it, or changing its `type`, is an edit and nothing else (§13.4). (0.10's collections claimed their folders, placed
records at computed paths, reported misplaced ones and moved them on retype; all of that is gone.)

**A contract is data, and it is valid on its own.** Everything a type does is a key in its contract, defined once
here, so another implementation reads the same contract and enforces the same things. Conventions (Part III) give
some keys their meaning (`max_words`, `sealed`, `derived`); a contract that uses such a key lists the convention
in `uses`.

## 16. Contracts

A type is a note at `plainkeep/types/<name>.type.md` with `type: type` (the dotted suffix, like Excalidraw's
`.excalidraw.md`, keeps a bare `[[Meeting]]` from ever reaching the contract), in two halves: a **syntactic contract** (the
header, which programs check) and a **semantic contract** (the body, which explains to people and agents what the
type means).

```yaml
---
type: type
name: meeting
folder: Meetings
template: "[[templates/Meeting template]]"
name_format: "{date} {title}"
ids: on-reference
statuses:
  - scheduled
  - held
  - cancelled
required:
  - start
properties:
  - "start: datetime"
  - "people: links(person)"
  - "projects: links(project)"
uses:
  - action
library: meeting@2
---
```

| Key | Meaning |
|---|---|
| `name` | The type's name, the value records carry in `type` |
| `folder` | Where plainkeep creates new records of the type. Several types may share one; nothing is ever moved into or out of it |
| `template` | The type's template file, in path form (§18) |
| `name_format` | How plainkeep names a new record (§18). Default `{title}` |
| `ids` | `required`: plainkeep gives each record an id when it creates or first acts on it; `on-reference` (default): only when a durable reference needs one (§12.2). (Not `id`: a contract is a note, and `id` in its header is its own identity) |
| `statuses`, `kinds` | Allowed `status` and `kind` values. A status may be scoped to kinds (`archived @area`). **A record without `status` is in the first status** |
| `required` | Properties every record MUST have; `name @kind` requires it only for those kinds |
| `properties` | `"name: datatype"`, optionally `@kind1,kind2` to allow it only for those kinds (§17) |
| `append_only` | Body sections whose lines are only ever added (§20) |
| `frozen`, `frozen_from` | Sections and keys that a status locks (§20) |
| `unique` | Properties whose value is unique among the type's records where present (§20) |
| `suffixes` | Dotted suffixes in names that plugins write (`excalidraw`, §25) |
| `uses` | The conventions whose keys the contract uses (Part III) |
| `library` | Where the contract came from (`meeting@2`), when it came from the library (§22) |
| `storage` | `files` (default) or `table`, with the `tables` capability (§29) |

Conventions add keys of their own. A key a reader does not know is kept and ignored, like any unknown key (§5).
(0.10's `collection`, `path`, `slug`, `names`, `stable` and `status: draft|active` are gone; `plainkeep convert`
maps them, §34.1.)

**Kinds are metadata.** A kind shares the whole contract. A different lifecycle is a different type (§21).

**The semantic contract.** The body has two sections, and a contract without them is refused (§21):
- `## Meaning`: what a record of this type is;
- `## Not this`: each neighbouring type, and when to use it instead.

These are how a reader, and above all an agent, chooses a type: it reads `plainkeep/types/` and picks by
`## Meaning` and `## Not this`, instead of making a near-copy. (0.10's `## Template` section is gone: the template
is one ordinary file, §18.)

## 17. Datatypes and the property vocabulary

`text`, `number`, `boolean`, `date`, `datetime`, `url`, `enum(a, b, …)`, `link(type)`, `links(type)`, `file` (a
link to an asset), `list` (of text). `type` MAY be `any`. Datatypes **validate**: they never change how a value is
stored or hashed. A `text` property accepts any scalar.
- A `number` property accepts a number, or a quoted string whose text is a number that is not portable (§6.1).
  Any other quoted string in a `number` property is a validation error, and the string is kept.
- A `datetime` with a zone is compared as text by Obsidian's Bases (§27). Contracts that need time ordering
  SHOULD use `date`, or a `datetime` in UTC with `Z`.
- **`link(t)` to a type the vault does not have** validates as `link(any)` and is reported as `type-absent`. A
  contract never fails because another type is missing, so any type installs alone (§22).

**One name, one datatype.** A property name has the same datatype in every contract of the vault that uses it
(`vocabulary-conflict` otherwise): `client` is a link to an organization everywhere, `start` a datetime. This
matches Obsidian, whose property types are global to a vault.

**Typed relations and body links.** A link-valued property is a typed relation, stored on one side only, written
as a quoted wikilink (`up: "[[Kitchen renovation]]"`), and MUST have one `target` (§9.3) at the Typed level: a
relation whose bare name became ambiguous is a fault, and its repair is the path form. A link in the body is a
mention: it may point at a page not yet written, and navigates as Obsidian does.

## 18. Templates and generated names

**A type's template is an ordinary Obsidian template file** in the vault's templates folder (§4), named
`<Name> template.md` (so a bare `[[Meeting]]` never reaches it), in the syntax of Obsidian's core Templates plugin:
`{{title}}`, `{{date}}`, `{{time}}`, `{{date:YYYY-MM-DD}}`, `{{time:HH:mm}}`. **Its header gives a value only to
`type`** (and `kind` for a journal entry); every other key it lists is present and **empty: a bare `key:` (null) for a
scalar, `[]` for a list**, never `""`, which Obsidian treats as a value and writes over the note's own; and it **never carries an
`id`** (an id in a template would make every note made from it a duplicate). Empty values are what make a template
safe to insert into a note that already has properties: Obsidian then keeps the note's values (below).

```markdown
---
type: meeting
status:
start:
people: []
projects: []
---

# {{title}}

## Notes

## Actions
```

So **Obsidian itself creates typed records**: the person names a note and runs *Insert template*, or opens
today's daily note; no plugin is involved. plainkeep's *New record* does the same in one step and also applies
the type's `folder`, `name_format` and `id` rule.

**What Obsidian does with a template** (Obsidian 1.15.1, core plugins only, real key events; `proto/review6/library/`):
- **A new, empty note** named by the person, then *Insert template*: the filled template is pasted byte for byte
  (`{{title}}`, `{{date}}`, `{{time}}` and `{{date:FMT}}` filled; `{{ title }}` with spaces and unknown placeholders stay
  literal). Obsidian applies neither the type's `folder` nor its `name_format`: that is what *New record* adds.
- **A note that already has properties**: Obsidian merges headers. A value in the template **replaces** the note's
  value (an empty string `""` too), an empty value (`key:` or `[]`) leaves the note's value alone, lists are combined, new
  keys go at the end, `id` and unknown keys are kept. With safe templates, inserting the Meeting template into a held
  meeting kept its status, start, people, id and custom keys and only added `type` and `projects: []`: a retype, nothing
  else. Obsidian still rewrites that header (comments dropped, numbers re-printed), so a header holding a non-portable
  number loses precision, and a header Obsidian cannot read is replaced by the template's.
- **In Source mode with the cursor at the very start**, the template is pasted before the existing header, which then
  becomes body text. No template can prevent it; plainkeep reports a second header in the body (`header-in-body`).
- **Daily notes** creates nothing while its folder is missing ("Folder not found"), so enabling the journal creates the
  folder (§4: a feature-enable write). For another day's note `{{date}}` is still today, so the journal's template carries
  no date (`template-date-in-journal`, a warning).
- Obsidian leaves contracts and templates byte for byte. Renaming a template rewrites the contract's link to the short
  form (`[[Team meeting template]]`); `check_type` accepts a basename unique among template files.

**A record without `status` is in its contract's first status** that applies to its kind (a new task is `inbox`, an area
`active`, a goal `idea`), so templates need not set one.

**Generated names.** `name_format` names a record plainkeep creates, then §8.3 makes the result portable:
- `{title}`: the title the person typed;
- `{date}`: the creation date, `YYYY-MM-DD`; `{<p>:date}` the date of a required `date` or `datetime` property;
- `{period}`: a journal period (`2026-11-29`, `2026-W48`, `2026-11`, `2026-Q4`, `2026`; §26), never suffixed:
  there is one entry per period.

`Weekly sync` on 5 December with `{date} {title}` is `2026-12-05 Weekly sync.md`; the second one that day is
`2026-12-05 Weekly sync 1.md`. A name is a name, not data: later edits to the title or the date do not rename the
record.

## 19. Parts and wholes

A record that belongs to a larger one names it with a link property: a chapter has `manuscript: "[[My novel]]"`
(required) and an `order`. Where the parts live is the person's choice, like any other note. Two manuscripts that both
have a chapter called `Introduction` hold `Introduction.md` and `Introduction 1.md` in a shared folder, or each keeps
its chapters in a folder of its own; links follow §9 either way. (0.10's packages placed parts inside a package folder
by a path template and scoped their names to it; with neither paths nor name scopes, a part is an ordinary record. A
folder layout that a tool expects, such as an agent skill's `SKILL.md` folder, is an export, §32.)

## 20. Behaviour keys

- **`append_only: [Log, "Evidence @claim"]`**: lines in these sections are only ever added. An edit that changes
  or removes a line keeps the bytes and raises `append-only-changed`. In replication, concurrent additions combine
  as a union (§28.6).
- **`frozen` and `frozen_from`**: from the status `frozen_from` on, in the order of `statuses`, the listed sections
  (`"## Decision"`) and keys (`total`) are not changed. An edit that changes one keeps its bytes and raises
  `changed-after-<status>`; changing the status itself, or a key not listed, is allowed (an issued invoice can be
  marked `paid`). **Retyping a record in a frozen status is a frozen edit.**
- **`unique: [number]`**: among the vault's records of the type that have a value, each value occurs once; a second
  raises `duplicate-<key>`. Drafts without a value are not counted.
- **`name_format`**: §18.

Each is checked by Typed validation on the records a plan changes (§15), and reported, never enforced by
rewriting bytes. A note edited in Obsidian that breaks one is reported; nothing reverts it.

## 21. Adding and changing a type

**When a new type is justified.** Only when its records need a different lifecycle, storage or treatment. Different
fields alone are a kind with kind-scoped properties, and a different length is not a different type.

Anyone may add a type: a person writing `plainkeep/types/<name>.type.md` in any editor, a command that installs a library
type (§22), or an agent's proposal. A type exists when its file is a valid note whose header is a valid contract;
nothing else registers it.

**Every new or changed contract is checked** before plainkeep creates records with it (`check_type`, Core r11 §11.1;
`proto/review6/library/check11.py` is the reference):
- **errors**, which stop the contract being used: its `name` is unique; its properties are well-formed, never a core
  key (§5), and keep the vault's datatype for their name (§17); its `template` resolves to a file in the templates
  folder (by path, or by a basename unique among template files, because Obsidian shortens the link when a template is
  renamed) whose header has `type` equal to the contract's `name`, no `id`, and no value other than `type` and `kind`; its `name_format` uses only the
  placeholders of §18, and `{period}` only for the journal; its `folder` is a portable name (§8.1); `frozen`,
  `frozen_from` and `unique` name things the contract has; its kind scopes name its own kinds; it has `## Meaning`
  and `## Not this`;
- **warnings**, which never stop it: a link type or a part type the vault lacks (`type-absent`), a neighbour in
  `## Not this` the vault lacks, a **near-duplicate** (statuses and properties overlapping another contract's by 80%
  or more).

**What a change does.**
- **Adding** a type creates its contract and its template, and changes nothing else. Records that already carry
  that `type` are validated by it from then on; the preview lists them first.
- **A change that only validates** (a new property, kind or status) applies at once. A record the changed contract
  no longer accepts keeps its bytes and gets a diagnostic.
- **Renaming a type** rewrites `type:` in its records, in one previewed plan of edits; nothing moves. A change of
  `folder` affects only where new records go.
- **Merging two types**, or removing a kind or status still in use, is one plan of edits, previewed first.
- **A change of `storage`** is a transition (§30).
- **Dropping a type** that still has records is refused until a plan retypes them, or the person keeps the records as
  plain notes (their `type` property then stays, `type-absent`).
- Editing a contract never changes a record's hash (§7).

## 22. The library

The library is a **catalogue of types**, separate from the format and versioned on its own: each type is one
installable item, with its template and the conventions it uses. **Installing** a type writes the vault's own
contract into `plainkeep/types/` and its template into the templates folder, with `library: <name>@<version>`.
**The copies are authoritative**: a vault may edit them, and a newer library version is offered as a diff, never
applied by itself.

**The starter set**, installed when the person enables `types`: `note`, `source`, `capture`, `task`, `project`, `entry`,
`person`, plus the built-in `hub`. Other types are added when first used (a command that makes a meeting installs
`meeting`), or as a pack: `people` (person, organization), `meetings` (meeting, decision), `writing` (manuscript,
chapter), `invoicing` (invoice, organization), `agents` (prompt, instruction, skill, agent, workflow), `media` (drawing,
canvas, dataset), `tools` (tool).

**Folders are the person's**, so the library names them as a person would, in Title Case plurals (`Notes`, `People`,
`Journal`, `Meetings`); configuration stays lowercase (`plainkeep/`, `templates/`). Two folders are shared: `Writing`
(manuscript, chapter) and `Agents`. A vault may change any `folder`: it decides only where new records go.

The reference is `proto/review6/library/` (`catalog11.py`, `check11.py`, `names11.py`, the rendered
`plainkeep/types/*.type.md` and `templates/* template.md`): every type installs alone, every pack alone and 3,000 random
subsets pass with no error, and the complete library has no error and no warning (95 checks); in real Obsidian its
templates make typed records with the core plugins alone (30 checks). The shared vocabulary has 47 property names, one
datatype each, also written as Obsidian's `.obsidian/types.json`, which Obsidian honours.

| Type | Folder | Name | Ids | Kinds | Statuses | Uses | Packs |
|---|---|---|---|---|---|---|---|
| `note` | `Notes/` | `{title}` | on-reference | topic · concept · guide · reference · howto · claim · question · answer · research · spec · runbook · policy | draft · active · snapshot · superseded | knowledge | starter |
| `source` | `Sources/` | `{title}` | on-reference | bookmark · article · post · paper · book · image · video · podcast · course · pdf · product · recording · email · chat | queued · reading · read · dropped | knowledge, media | starter |
| `capture` | `Captures/` | `{title}` | on-reference | text · voice · screenshot | inbox · processed | knowledge | starter |
| `person` | `People/` | `{title}` | on-reference | — | — | knowledge | starter, people |
| `organization` | `Organizations/` | `{title}` | on-reference | company · institution · nonprofit · community · government | — | knowledge | people, invoicing |
| `tool` | `Tools/` | `{title}` | on-reference | — | evaluating · using · dropped | knowledge | tools |
| `drawing` | `Drawings/` | `{title}` | on-reference | excalidraw · tldraw | — | media | media |
| `canvas` | `Canvases/` | `{title}` | on-reference | — | — | media | media |
| `dataset` | `Datasets/` | `{title}` | on-reference | — | — | media | media |
| `task` | `Tasks/` | `{title}` | required | — | inbox · active · waiting · done · dropped | action | starter |
| `project` | `Projects/` | `{title}` | required | project · area · goal | idea @project,goal · active · paused · done @project,goal · dropped @project,goal · archived @area | action | starter |
| `entry` | `Journal/` | `{period}` | on-reference | day · week · month · quarter · year | — | journal | starter |
| `meeting` | `Meetings/` | `{date} {title}` | on-reference | — | scheduled · held · cancelled | action | meetings |
| `decision` | `Decisions/` | `{title}` | required | — | proposed · accepted · rejected · superseded | action | meetings |
| `manuscript` | `Writing/` | `{title}` | on-reference | book · paper · article · essay · post · newsletter · talk · proposal · letter | idea · drafting · revising · final · published | action | writing |
| `chapter` | `Writing/` | `{title}` | on-reference | chapter · scene · appendix · front · back | drafting · revising · final | action | writing |
| `invoice` | `Invoices/` | `{number}` | required | invoice · credit-note | draft · issued · paid · void | action | invoicing |
| `workflow` | `Agents/` | `{title}` | required | — | active · paused | action | agents |
| `prompt` | `Agents/` | `{title}` | on-reference | — | — | — | agents |
| `skill` | `Agents/` | `{title}` | on-reference | — | draft · stable | — | agents |
| `agent` | `Agents/` | `{title}` | on-reference | — | draft · stable | — | agents |
| `instruction` | `Agents/` | `{title}` | on-reference | — | — | — | agents |

---

# Part III — Conventions

A convention gives meaning to contract keys and body sections that some types use, and adds checks an
implementation runs on those records. It adds no types: the library's types name the conventions they use
(§22). A vault lists its conventions in the manifest's `features` (§4), and a reader that does not implement
one still reads every note under Part I.

## 23. Convention `knowledge`

Pages, sources, citations, freshness and hubs: what a personal wiki, a knowledge base and an LLM wiki need.

**Pages.** A `note` is a page of your own and grows by editing: one line or many sections, a topic, a guide,
an answer. Nothing about its length or shape changes its type. The convention adds one strict form, the kind
**`claim`**: one idea, titled as a sentence that states it; its current text (everything before the first
`## `) is rewritten in place and stays within the contract's `max_words` (`250 @claim` in the library); it has
an append-only `## Evidence`, and `## Related` links in sentences. A note may become a claim, and a claim a
note, by changing its kind; neither moves the file. `max_words` without a kind scope applies to every record
of the type.

**Supersession** (notes, decisions and any type with `superseded_by`): `status: superseded` plus
`superseded_by: "[[Name]]"`; the record is kept.

### 23.1 Citations

```
- 2026-11-27 · [[AI report#Results]] · revenue grew 12% · cite:pk_7d2e91c04ab35f6e8d21/3f2a9c1e5b7d0a42 · "grew 12% year on year" ^e7k2m9
```

- the **wikilink**, readable and rewritten on rename; it MUST name a section or block that exists;
- **`cite:<target id>/<selector>`**: the target's id, which survives anything the wikilink does not, and the
  selector of the cited section (§11) when it was cited. **Writing a citation to a note without an id first gives
  the note one**, as a verified step of the same plan (§13.1);
- an optional exact **quote**, matched with whitespace collapsed;
- the trailing ` ^id`, the line's identity.

A citation line is written in an append-only section (`## Evidence`, or any section a contract lists).
Correcting or retracting one is the `evidence` convention's business (§24); without it, a writer simply adds
a new line.

**Drift.** For each citation the engine reports: `ok`; `moved` (the selector was found in another section
or block of the target); `text-changed`, with `quote-present`, `quote-moved`, `quote-gone` or `no-quote`;
`section-gone`; `target-deleted`; `target-missing`. Renames, title edits, child sections and block anchors
never drift.

### 23.2 Freshness and hubs

**Freshness.** `checked` (date) and `volatility`. The default windows are `stable` (never due), `slow` 365
days, `medium` 180, `fast` 90 and `live` 30. A record is due when `checked` plus its window is on or before
today; `snapshot` and `superseded` records are never due.

**Hubs** (`type: hub`, built in) are records whose job is to link. Kinds: `home`
(the home page), `type` (lists one type's records), `topic`, and `space` (a saved view in Obsidian's Bases syntax, evaluated in the
portable subset of §27). A note SHOULD be linked from at least one topic hub. **Tags** SHOULD NOT encode what
the format already encodes.

### 23.3 The LLM wiki

An agent-maintained wiki uses only the types above, so it works in any vault that has them and opens in
Obsidian as ordinary pages:
- **the wiki** is a topic hub, linked from `Home.md`, with a `## Index` the agent maintains (one line per page,
  grouped by topic) and an append-only `## Log`: one line per compile run, `- 2026-11-28 · run:<id> · 3 sources
  · 2 pages created, 5 extended · [[page]] … ^id`;
- **inputs** are `source` records, each with the version it was captured from (`captured`, a sealed
  `## Content` or a `file_sha256` twin, §25);
- **pages** are `note` records that cite sections of their sources (§23.1), linked from the index;
- **a run** searches before it creates, extends a page rather than duplicating it, and cites what it used.
  It is **proposed** by default; a person may grant routine apply rights for that hub's scope (Core r11
  §6.2). The engine's run receipt (Core r11 §11.1) is the machine record; the `## Log` line is the one a
  person reads.

## 24. Convention `evidence`

Opt-in, for vaults where people or agents attest to records and corrections must be traceable. It depends on
`knowledge`.

### 24.1 Reviews

A review is a line in `## Reviews`:

```
- 2026-11-27 · human:tamas · reviewed · vp2:3f2a9c1e5b7d0a42 · ev2:0c1d2e3f4a5b6c7d ^r1a2b3
```

- The verbs are `reviewed`, `checked` and `disputed`.
- **`vp2` is the review projection** (§11): the canonical record, with the lines of `## Evidence`,
  `## Log` and `## Reviews` removed **one by one, only where they match this convention's line grammar**,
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

### 24.2 Corrections, redactions and purge

A writer MUST NOT edit or remove an evidence line. **Corrections are new lines**: `corrects:^e7k2m9`
replaces the display of the line it names (chains are followed; concurrent corrections are a
`correction-conflict`). `redacts:^e7k2m9` **removes the named line from the current projection**, on every
copy. Removing it from history (the log, checkpoints, custody, conflict copies, backups) is a separate
**purge** operation: it requires a prior redaction, the log commits to payload digests so the purge can be
verified, and stale copies are stripped when they arrive. A purge reports what it could not reach, such as an
offline backup or a git history.

**Contested.** A record with a current `disputed` attestation is shown as *contested*; it is derived, not a
status.

## 25. Convention `media`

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

**Excalidraw drawings** are records named `<name>.excalidraw.md` (suffix `excalidraw`, §16). The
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
  one whole-document value (§28.6). Obsidian reformats the file and reorders nodes on every save, and keeps
  unknown keys, so `pk`-prefixed keys may carry engine data;
- other formats (tldraw, Excalidraw JSON, SQLite schemas, EPUB) MAY be read by engine modules; their links
  are then reported the same way.

(0.9 defined canvases in Part I; a reader of Files alone treats a `.canvas` file as an opaque asset.)

## 26. Convention `action`

What you do and track, at work and in the rest of life. **One vault holds a person's whole life**, work and
personal together. A meeting with a client and coffee with a friend are both meetings; what part of life a
record belongs to is an **area** (a project of kind `area`: `health`, `family`, `home`, `finances`, a client)
that it links in `projects`. A project names its area, or its parent project, the same way, so everything
under an area is reachable from it by `projects` links (the engine's egress policy follows them, Core r11
§5). Folders never divide a vault by part of life, and no type is personal or professional.

**Recurrence.** `repeat` is an RFC 5545 RRULE. When a repeating task is done, the engine creates the next
one with a fresh id and links it as `parent`; the done task is kept.

**Periods and the journal.** `entry` records (kinds `day`, `week`, `month`, `quarter`, `year`) are named by
`{period}` (§18): `2026-11-27`, `2026-W48` (ISO week), `2026-11`, `2026-Q4`, `2026`. **Daily entries are
Obsidian daily notes**: the `obsidian` convention configures the core Daily notes plugin with the journal's folder,
the format `YYYY-MM-DD` and the entry template, so *Open today's daily note* creates the day's entry with no
plugin. A name that does not match its kind is `period-name`. An entry's `created` is its period's first day, so
an entry written late still belongs to its period (an ISO week that starts in December, such as `2026-W01`,
belongs to that December). When an entry needs an id, it is derived from its period (§12.4), so two copies that
each assign one assign the same.

**The journal line.** A program that changes the vault MAY append one line per **run** to the day's entry,
in its append-only `## Log`: `- HH:MM <what the run did> | [[Name]] … | run:<id> ^id`. A deletion's line
includes the record's id for people to read. It is a person's record of what agents did; the machine record
is the run receipt and, with replication, the operation log (§28), neither of which depends on this
convention. (0.9 put a line per change in the kernel's own plan; round five, R35.)

**Locks and numbers.** Decisions lock `## Decision` once accepted, and invoices lock their lines, amounts and
parties once issued, with `frozen` and `frozen_from`; invoice numbers are `unique` (§20). A changed decision
is a new record that supersedes the old one; a corrected invoice is a credit note that `corrects` it. Sending
an invoice, posting a manuscript and every other act that leaves the vault stay a person's.

**Workflows** declare `schedule` (`hourly`, `daily HH:MM`, `weekly <day> HH:MM`) and `steps`; which steps exist
is the engine's business. **Agent records** (`prompt`, `instruction`, `skill`, `agent`) are what agents
already load; writing them into an agent's own folders is a mapping (§32).

## 27. Convention `obsidian`

What plainkeep does in a vault that Obsidian also opens, and the few places where Obsidian behaves in a way the
format has to account for. In 0.11 most of 0.10's rules here are gone, because the format now does what Obsidian
does: names are titles, links resolve as Obsidian resolves them, the header is what Properties writes, and nothing
renames a new note. Every rule left was tested in the real app (`proto/review6/`, `proto/review5/obsidian-linkfirst/`,
`proto/real/obsidian-mac/`, `proto/obsidian/`) on **Obsidian 1.14.4 and 1.15.1 (installer 1.14.4), macOS desktop**,
and earlier rules on Obsidian 1.15.1 on an iPhone (`proto/real/iphone/`). A rule holds only for the versions it was
tested on; the plugin gates anything that depends on host behaviour on app version, installer version and platform.

**Settings: recommended, never forced.** `init` changes no Obsidian setting by itself. It recommends, and applies
only with the person's consent:
- **Automatically update internal links: on.** With it off, a rename moves the file at once and then waits for an
  answer to *Update links?* (*Always update*, *Just once*, *Do not update*); `FileManager.renameFile` did not return
  for as long as nobody answered (more than 4 minutes in the test) and every later rename queued behind it
  (`proto/review5/obsidian-linkfirst/`). So while it is off, a rename plainkeep wants is a **proposal** the person
  carries out, never a call that could stall;
- **Use [[Wikilinks]]: on**, and **New link format: shortest path when possible** (both Obsidian's defaults). With
  Markdown links, Obsidian writes link paths by file name only (`[x](Kitchen plan.md)` from another folder), which
  Obsidian resolves and nothing else does: plainkeep reports such links (`navigate` finds them, `target` does not,
  §9) and the export makes them real paths (§32);
- **Templates** (core plugin) pointed at the vault's templates folder, and **Daily notes** (core plugin) configured
  for the journal type (folder, `YYYY-MM-DD`, its template) when the `action` convention is enabled.

Everything else stays Obsidian's default and the person's: the inline title (on), where new notes go, the
attachments folder.

**Nothing is hooked.** The plainkeep plugin intercepts no Obsidian action and renames nothing (0.10's prototype
wrapped `WorkspaceLeaf.openLinkText` to create `kitchen-plan.md` at the link click; it worked, 10 of 10, and 0.11 no
longer needs it). A click on a link to a page not yet written makes `Kitchen plan.md` where Obsidian puts new notes,
and it stays so (`proto/review6/bridge/`).

**The editor and the file are two versions.** `Vault.process` reads the file on disk, not the editor. With the
person's unsaved typing inside the text a program replaced, Obsidian 1.15.1 applied the change and **moved the typed
text into another paragraph**, silently, in 10 of 10 trials (`proto/review6/bridge/`; 0.9 measured 30 of 30 garbled
on 1.14). The **safe write route** (Core r11 §4.6) saves the open views of the file, then checks its precondition
inside one `Vault.process` transform: with typing inside the target it refused 20 of 20 and kept the typing; with
typing elsewhere it applied 20 of 20 and kept the typing. An external rewrite merged with unsaved text 40 of 40
times in 0.9's test; two panes on one file never diverged (240 of 240). **Every write plainkeep or an agent makes
while Obsidian has the vault open goes through the bridge**; when Obsidian is open and the bridge does not answer,
the write becomes a proposal.

**What Obsidian rewrites, and what it does not.**
- Every Obsidian write re-serialises the whole header: flow lists become block lists, quotes change, comments are
  dropped. The content hash is computed from values, so these rewrites are no change (§7). Numbers pass through
  JavaScript numbers: `12345678901234567890` became `12345678901234567000` in a note the person never opened, so
  large numbers are written as quoted text (§6.1).
- **Obsidian's two header readers disagree** on a header after a byte-order mark, a header with lone CRs, and a closing
  line that is not exactly `---`: Properties shows the header, while `processFrontMatter` prepends a second header or
  throws. On a CRLF file it writes header lines with LF and leaves the fences CRLF; on a top-level scalar header a call
  that changes nothing deletes its text. plainkeep reports these cases and never writes such a header (§6.1).
- A note with duplicate keys shows no properties at all in Obsidian; it has none in PKF either.
- **A rename in Obsidian** rewrites links in note bodies, header properties, canvas file and text nodes and
  Excalidraw text elements, and does **not** rewrite `.base` files (12 of 12): plainkeep reports the broken `.base`
  references and offers the repair. Canvas writes the canvas again about 500 ms after the rename. `Vault.rename`
  skips the link updater; `FileManager.renameFile` uses it.
- **Opening a canvas rewrites its bytes** (Obsidian's own indentation, no final newline), and moving a node
  reorders the file; unknown keys survive. Excalidraw rebuilds its text elements from `## Text Elements` when a
  drawing loads.
- Linter's default timestamp rule writes keys with spaces (`date created:`); they are ordinary properties in 0.11.
  A Templater template that carries its own header replaces properties when inserted; the library's templates are
  core-Templates files and carry no id (§18).

**Link resolution.** PKF's `navigate` is Obsidian's resolver (§9.2), equal to both tested versions on every case that
is not a tie. Between equally ranked candidates Obsidian's choice depends on its internal file order, which changed
between launches of one version and when a file was deleted and re-created, so no version pin can record it: `navigate`
returns the candidates and `target` refuses to act on the link (§9.3). Obsidian does not resolve `[[alias]]`, and neither
does PKF.

**Bases.** A `.base` file, or a ` ```base ` block in a hub, is evaluated by implementations in a portable subset
(strings, portable numbers, booleans, bare dates and lists of these; datetimes compare as text); views outside it
stay native and are reported as unavailable to other tools. Bases rows are files only.

**The `plainkeep/` folder.** Hiding it from the explorer is a reversible, CSS-only preference with a command to
reveal it. Adding it to Obsidian's *Excluded files*, done only with the person's consent, removes it from search and
the graph and demotes it in the quick switcher; **link suggestions, link resolution and backlinks are unchanged**.

**Configuration and clutter.** With contracts named `<name>.type.md` and templates `<Name> template.md`, a bare
`[[Meeting]]` or `[[Task]]` stays unresolved until the person writes that note, and clicking it creates the note, as
Obsidian always does; the quick switcher ranks the person's `Meeting.md` first. Two places still show configuration:
link suggestions list `task.type` and `Task template` after the person's notes, and a Base filtering
`type == "meeting"` lists the Meeting template. `init` therefore proposes adding `plainkeep/` and the templates folder to
*Excluded files*, which removes both from suggestions, search, the graph and Bases, while *Insert template* and link
resolution keep working (`proto/review6/library/`).

### 27.1 Other editors

Part I's **safe-to-edit-anywhere** guarantee (§15) holds for every editor. What else each gives:

| Editor | How it fits |
|---|---|
| Typora 1.10.9 (run, `proto/real/gui-editors/`) | Keeps every byte outside the edited block (line endings, a missing final newline, trailing spaces, quotes, header formatting, link style) and keeps extended attributes; rewrites a lone-CR file to LF without its final line break. Saves by replacing the file, with a transient `name~.md`; autosaves when it loses focus. **Overwrites an external change made less than about a second before its save without asking**; later, it asks to reload, and its *Revert* answer can move the typed text into macOS Versions, outside the folder. Wikilinks are plain text |
| Cursor 3.24, VS Code family (Cursor run; VS Code not installed) | Keeps bytes and extended attributes and saves in place (the file is empty for under a millisecond); converts lone-CR files to CRLF. Refuses to save over any external change since its last read ("the content of the file is newer"); *Overwrite* drops the external change |
| vim (Apple vim 9.1, run, `proto/real/git-vim/`) | Writes in place under every `backupcopy` setting, keeps `.name.md.swp` beside the file, and drops extended attributes on every save |
| VS Code with Foam | A good Files editor: wiki, section and block links. Its own ambiguity rules can pick a different file, and generated link definitions must not override PKF identity (not run) |
| iA Writer, Zettlr | Compatible Markdown and frontmatter; their link-style options change bytes, which the engine re-reads (not run) |
| Logseq, Bear, Ulysses | **Conversions with a receipt** (not run) |
| GitHub, MkDocs, Quartz | **Targets of the portable export** (§32), with links checked for case (`spelling-differs`) |

---

# Part IV — Capabilities

A capability changes how a vault is stored or carried. An implementation that does not have a capability
the manifest lists opens the vault read-only (§4). An ordinary vault needs none: a carrier moves its files.
`replication` in carrier mode adds only what files cannot carry (§28.3).

| Term | Meaning |
|---|---|
| Member | One copy of the vault that takes part in replication: a device, or a server (§28.1) |
| Operation | One recorded intent: a put, create, move, delete, restore, resolve, revert or transition (§28.2) |
| Encoding | How records of a type are stored: `files` (Part I) or `table` (§29) |
| Epoch | The vault's transition counter; every operation is made under one (§30) |
| Transition | A change of how records are stored or read: files ↔ rows, a format upgrade (§30) |

## 28. Capability `replication`

Copies of a vault (two machines, a phone, a server) converge. This capability fixes **what** copies record and agree
on. How they move it is the engine's.

**Two modes.** In `files_sync: carrier`, **the default and what nearly every vault uses**, a carrier (Obsidian Sync,
iCloud, Syncthing, Dropbox, git) carries the files and **owns them**: their bytes and their paths. plainkeep's log
carries only what files cannot: table rows and the state of features that live in the log (§28.3). In
`files_sync: plainkeep` (**managed**, an option no ordinary vault needs), the engine carries everything, and every
note it carries has an id (§28.4). Carrier mode promises less, and §28.3 says exactly what.

### 28.1 Members

Each copy that replicates is a **member**, recorded in `plainkeep/members/<member-id>.md` with its kind
(device, server), its portable context id and its state, `active` or `retired`.
- A member id is drawn from a random source when the copy joins. A join counts only if the sponsoring
  member's join operation is within that sponsor's accepted operations.
- **Retiring a member is a ceremony**: every other active member must be reachable and in sync, so all of
  them agree on the retiree's last accepted operation (its **frontier**). Operations beyond the frontier
  are refused everywhere and kept as evidence. With two members, retirement is unilateral; two devices
  retiring each other is a **fork** that halts both until a person chooses.
- A retired member, a member whose log forked (§28.2), and a member whose state was restored or rolled
  back all **rejoin as a new member**; their unpublished operations are imported as candidates, and the
  copy rebuilds its view of the vault.

### 28.2 Operations, segments and forks

Every change is an **operation** in its author's log, `plainkeep/log/<member-id>/`. The operations are
`create`, `put`, `move`, `delete`, `restore`, `resolve`, `revert`, `transition`, `retire` and `join`.

- **An operation is identified by its uid: its dot `(member, counter)` and the hash of its canonical
  bytes.** Causal contexts name operations by uid. Identifying them by dot alone, as in 0.7, made two
  operations that shared a dot indistinguishable after a fork: two copies diverged while their digests
  reported agreement.
- Every operation carries the epoch it was made under (§30) and its **causal context**: the uids of the
  values it supersedes. A save, and a revert, supersede only the value they were made from.
- **The wire format is versioned** (Appendix C of Core r11): canonical bytes, maximum operation and segment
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

### 28.3 Carrier mode

**The carrier owns Markdown bytes and paths.** plainkeep never writes a Markdown operation into the log, never
replays one, and never deletes, moves or restores a file because of what another copy did: the carrier already
did it. Each copy's engine reads the files the carrier delivers, as any editor would.

| | Carried by |
|---|---|
| Notes and assets: bytes, creates, edits, renames, moves, deletes | The carrier |
| Table rows (§29) | Operations in the log |
| Feature state the log owns: id holds and their resolutions, confirmed deletes of notes with ids (§12.3), module requests and revocations, members, transitions | Operations in the log |
| Reviews, citations, evidence lines | The notes that hold them (Markdown, so the carrier) |

**What a copy observes, and what it does.**
- **A missing file is an observation, never a delete.** The carrier has already removed it everywhere; plainkeep
  drops it from its index and keeps its last content hash. Durable references to its id become `missing`, shown,
  never redirected. A file that comes back is simply present again. A delete made through Obsidian with the plugin, or
  through plainkeep, is **confirmed**: it travels in the log with the note's ids, so the id is never silently reused.
- **An evicted file** (iCloud's *Optimise Storage*, `SF_DATALESS` on APFS) is *unavailable*, never missing.
- **An unreadable file** (a git conflict marker in its header, a half-written file) is `unreadable`, never missing;
  a body with a complete git conflict block raises `conflict-markers`.
- **A carrier conflict file** (`Kitchen plan (conflict).md`, iCloud's `Kitchen plan 2.md`, Syncthing
  `*.sync-conflict-*`, Dropbox `* (… conflicted copy …)`) is an ordinary note. When it carries the id of another
  note, the two are `id-contested` (§12.3) and shown together; nothing merges or deletes either.
- **iCloud keeps the losing side of a conflict as a hidden file version** (`NSFileVersion`), not as a file. On iCloud
  the engine checks the item's unresolved-conflicts flag when a note's attributes change and offers each hidden
  version as a conflict to look at; it marks the conflict resolved only after the person chose.
- **git's `merge=union` is unsupported on notes**: it turns a header conflict into a valid note with the other
  side's header lines in its body, and no markers.
- **A path whose revision changed is never written by an old precondition** (§12.1): an agent that saved a path
  reference and comes back after the note was renamed and another took its path is refused.

**The weaker promise, stated.** Compared with managed mode and with 0.10's carrier mode, which logged every create,
move and delete as intent:
- an offline edit saved at a note's old path after a rename on another device is **two files with one id**, shown as
  `id-contested`; 0.10's `former` chain applied the edit at the new path;
- a stale copy coming back, concurrent renames and carrier conflict copies are **kept as files** and reported, never
  cleared or merged; references to their id are held until a person answers;
- iCloud's hidden conflict versions are read only to detect a competing id; plainkeep does not import them;
- a plainkeep header write can be lost to a concurrent edit on a carrier that keeps the last writer; the engine notices
  its own lost id (E6) and holds references;
- **a missing note stays `missing`**: plainkeep logs no delete for it. An attention item exists only where a durable
  reference or a typed relation reaches it, and closes after 30 days unanswered, logging nothing; the reference stays
  `missing`, and a note that comes back is simply present again;
- **git branch switches are carrier events**: with a case-only name pair committed on one branch, switching back to
  another branch on a case-insensitive Mac **deleted the other branch's `Notes.md` from the working folder** (git removed
  `notes.md`, the same file on APFS), and an NFC/NFD pair made checkout refuse (`proto/review6/names/`). plainkeep checks
  collisions in the git index as well as the folder (§8.2) and warns before a checkout that would do this; a deletion git
  makes is a carrier deletion and reaches every device.

Measured (`proto/review6/carrier/`): 0 deletes by the engine, 0 file changes during scans and 0 automatic id rewrites in all
4,200 histories; a Finder delete, an evicted placeholder, a never-downloaded file and an Obsidian delete gave four distinct
states on all six carriers; table rows reached a fresh peer exactly once under duplicated, shuffled and evicted segments.

### 28.4 Managed mode: who carries what

In `files_sync: plainkeep` the engine carries everything: operations and file bytes, through the log and an object
transport.
- **Every note it carries has an id.** Enabling managed mode for a vault, or a folder of it, first assigns ids to
  the notes it will carry, in one previewed plan (§12.2); a note without an id is not carried.
- **A causal base only from a writer that knew it.** A `put` carries the value it supersedes only when the engine
  or the bridge actually read that value. Finder, vim, git and every other writer that is not integrated never carry
  a base: their bytes become a sibling, never an overwrite. Looser rules ("the last bytes the engine saw") lost
  writes when a stale editor buffer saved, in 4 to 9 of 300 test histories.
- **Assets** travel as content-addressed objects: a file not yet fetched is *unavailable*, and is verified by size
  and digest when it is.

### 28.5 Managed mode: absence

The engine owns the bytes, so an absence can become a delete, under these conditions: a stable context and a
stable inventory (Core r11 §4.7), the id missing from a complete inventory, settled, not a folder that vanished,
not a mass absence (more than min(20, max(3, 2% of the notes))). The delete carries the causal context of the
moment the absence was **first seen**, so it never deletes a restore or an edit it never saw. A replicated
`delete` otherwise comes only from **explicit intent**: a delete through the engine, or one the bridge sees happen
in Obsidian. Old bytes coming back that a live tombstone lists leave the index and wait as suspect.

### 28.6 Managed mode: how values combine

| Part | Combines as |
|---|---|
| A header key | Keeps every concurrent value; a value whose context covers them replaces them all |
| A **coupled unit** | One register: `kind` with the properties scoped to kinds; each sealed section with `sha256`; `file` with `file_sha256`, `media_type` and `bytes` |
| The body | Concurrent bodies are all kept |
| An `append_only` section | The union of its lines, each identified by its trailing ` ^id`, ordered by leading date or time, then id |
| **A canvas, a drawing** (JSON Canvas, Excalidraw) | **One whole-document value**; concurrent versions are siblings. Per-node merging produced 1,017 invalid canvases in 2,500 random histories (215 dangling edges); whole documents produced none, and ended with 2 to 4 siblings in most of them, which a person resolves |
| Existence | `create`, `put` and `move` keep a note alive; a `delete` removes the values it names; a value it did not see survives it; a `restore` supersedes the delete it names |
| An owned file | Its bytes behave like a body |

After combining, the record is **validated**; a combined record that would be invalid is a record-level
conflict.

### 28.7 Managed mode: what a copy shows, and how conflicts end

What a copy shows is a pure function of the combined values, identical on every copy.
- **Each value has a depth**: one more than the deepest value it supersedes. A copy shows the deepest,
  and among equals the greatest by canonical rendering (header keys) or by SHA-256 (bodies), so a person
  who fixes a typo in the shown version keeps seeing their edit.
- Every other value is a **sibling**, shown as a conflict copy beside the note, named `<name> (conflict <sid>)`, with
  `conflict_of: "[[<name>]]"`, the id `<id>--<sid>`, and `conflict_from: <member>` **only** when an
  authoring dot establishes where it came from (a carrier's conflict file never gets one, and device
  names are not written into shared metadata). `sid` is the first 16 hex characters of the value's
  SHA-256, extended by 4 while it collides. The conflict name must be portable (§8.1).
- **Saving resolves nothing.** A conflict ends only through `resolve`, which names the siblings the
  person saw. Deleting a conflict copy through the engine is a resolve; a conflict file removed by a
  cleaner or a sync exclusion is not.

### 28.8 Checkpoints and pruning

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
- A retired member's segments are removed under the same custody rule.

### 28.9 Managed mode: moves and late edits

A move is a value in the log, like any other. A folder renamed by the person is one plan of verified moves; nothing
waits for a phone in a drawer. What makes it safe is that every carried note has an id and every move remembers
where the note was. (Tested in `proto/review5/sync/`; S1, S3 and S4 name the amendments the tests made.)

**The `former` chain** (S1). Every move of a note carries `former`: the note's earlier paths, each with the SHA-256
of the bytes moved away from it (at most 16, oldest dropped first), copied forward by every later move and kept in
checkpoints. A file whose id names a live note and that sits at a path in its `former`, or at the destination of a
concurrent move, is judged against the note's copy at its current path:
- bytes equal to the hash recorded **for that path**, or to the current copy: a **stray** (an old copy came back);
- otherwise, when the current copy still has the bytes recorded for that path: an **edit** of the note, applied at
  its current path (an offline device saved the old file after the move);
- otherwise: a **sibling** (§28.7), because both sides changed.

In every case the stray path is cleared through custody. The base is the hash recorded for that path, not the
note's current base, or an edit made between two moves would be overwritten. Measured: 50 notes moved from
`docs/` to `wiki/` while a phone held 5 offline edits at `docs/`: without `former`, every edited note twice on every
replica; with it, 0 duplicates, 0 old paths, 0 lost; A→B→C offline, four months offline with compaction, and
concurrent renames in both directions were all clean. **Concurrent moves of one note** are combined like any other
value (§28.7): the shown location wins, the other path is cleared. (0.10's rule for a whole collection's location,
S2, is gone with collections.)

**A copy the log does not explain yet is held** (S3) for a settle interval (four scans) before it becomes an
`id-contested` item, and the item closes itself when the log later explains the copy.

**Size** (S4). A plan's outbox spans as many consecutive segments as it needs, and a peer may apply part of a move
plan before the rest; each move is judged per note. A delete lists the hashes of the note's last 32 values and its
live siblings, not every hash ever seen.

### 28.10 Defaults that age out

Every outcome that waits for a person is an attention item (Core r11 §4.8). **A sibling nobody looked at for 30
days** closes its item and logs nothing: the shown version stays shown and the sibling stays a value in custody. No
default may log a `resolve`, because a resolve states that a person saw the siblings (S9). (0.10's 30-day default for
absences in carrier mode is gone: carrier mode logs no deletes, §28.3.)

## 29. Capability `tables`

Records of a type whose contract says `storage: table` are rows in `vault.sqlite`, a SQLite 3 database
that each copy keeps for itself as device state (§3.2). A reader without this capability reads every
note and reports table records as unavailable.

**When to use it.** Files, with a rebuildable SQLite index, is the default for every type, and it
carries the format's strongest promise: any editor, any tool, any backup. Authoritative tables are a
**narrow opt-in** for dense record sets that are imported or generated and queried as data (saved posts,
transactions, measurements, logs), where editing in a Markdown editor is secondary. Notes, tasks,
research, projects, captures with important files, and manuscripts stay files. Converting a type's records
in either direction is a transition (§30), and a verified portable export (§32) always exists.

### 29.1 Schema

**Appendix B is the complete schema** (`tables/2`): there is no other DDL. In summary:
- `records(id, name, path, path_key, header, body, hash, rev, …)` with generated `type`, `kind` and
  `status` columns; a row's title is its `name`, as a file's is (§5). **Every row has an id** (§13.1). **Identity is enforced by the schema**: `id` is immutable,
  and the header's `id` is text and equals the row's.
- `path_key` is the collision key of the row's path (§8.2), unique across rows, and `pk_folders` holds the folder
  keys, so a row and a file can never claim one path. (`tables/1`'s name registry is gone with name scopes.)
- `pk_external`: external ids, their claims and their tombstones (§12.4).
- `pkf_meta`: the database's identity and state, as data: profile `tables/2`, format, vault id, epoch,
  and the intake policy. SQLite's `application_id` and `user_version` are advisory only: a `.dump` drops
  them, and changing them is invisible to an open engine.
- `pk_inbox`, `pk_tokens`, `pk_status`: the interchange (§29.2).
- Views: `pk_fields` (convenience SQL values; numbers may become floating point above 2^53) and
  `pk_fields_exact` (exact decimal text, never passed through a binary float), plus `t_<type>` and
  `t_<type>_exact` per type. In 0.7, `json_extract` turned `12345678901234567890` into a float.
- **The content hash and the revision are the same in both encodings**, tested on vectors shared by two
  implementations.

### 29.2 Only the engine writes; everyone can submit

Every engine-owned table is guarded by triggers that call `write_through_pk_inbox()`, a function only the
engine's connection registers, as an innocuous function (`SQLITE_INNOCUOUS`). Any other connection reads
everything, and any statement that would write an engine table fails before it runs.

**Other tools write through the inbox**, with nothing but SQL:
1. read the record's token from `pk_tokens`;
2. insert a row into `pk_inbox`: `op` is `create`, `put`, `delete` or `move`; `request` is one JSON object
   (`create {name, folder?, header, body?, claim?}`, `put {header, body?}`, `delete {}`,
   `move {name?, folder?}`), at most 1 MiB; unknown request keys are refused, so a misspelt field never
   drops data silently;
3. read the outcome from `pk_status`, by inbox number or by idempotency key: `pending`, `applied` with the
   new token, or `rejected` with a reason and the current token.

- **A `put` never changes placement**; a new name or folder is a `move`. Plans that span rows and Markdown files are not offered through the inbox.
- **Idempotency** is scoped to a principal and a key: the same request again is ignored when it is
  inserted, and a different request with the same key is refused when it is inserted. Across devices,
  duplicates are prevented by deterministic ids (§12.4). `principal` is a label, not an identity.
- **Intake is an explicit local policy**, off by default and allowed per operation. While it is off,
  requests stay pending and visible.
- In the test, the `sqlite3` command-line tool alone could create, put, move and delete records.

### 29.3 Tokens

A token names the record's id, its revision, its placement and the vault's epoch. A write whose token is
stale is refused with the current token. A path-only change (a move, a relocation) makes a token stale
even when the revision did not change. An operation that arrives through replication (§28) is never
refused for its epoch: it is imported (§30.3).

### 29.4 Verification and repair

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

## 30. Transitions

A **transition** changes how records are stored or read, all at once: moving a type's records between files
and rows (with `tables`), and upgrading the format or a feature. **Renaming or merging types, retyping and
moving notes are plans, not transitions** (§21, §28.9): they need no cohort of devices to agree. (0.9 made them transitions; a phone in a drawer could block a folder rename, and
in carrier mode the collection vanished from editors during the cutover. Round five, R33.)

### 30.1 Transitions

A backup is not a transition: it changes nothing (§32). A transition is a record in `plainkeep/transitions/<id>.md` plus `transition` operations in
the log, and carries the new epoch, the inventory, the preconditions, the mapping and its coordinator.

### 30.2 One lineage per vault

- **Transitions form one chain.** Each names its **predecessor** transition and the **frontier** of
  operations it was planned against. A member refuses to propose a transition while its predecessor has
  anything in flight.
- **Admission.** A proposal becomes the next transition when every member of its cohort (frozen when it is
  planned) has promised it, each promise read back from that member's own log. A proposal whose cohort
  lost a member that never promised is void and is planned again.
- **Two proposals made offline**: an admitted proposal wins; otherwise the lower transition id wins. The
  other coordinator withdraws and members promise again. In 0.7, two disconnected members could each
  activate a different epoch-4 transition.
- **A lost coordinator**: once it is retired (§28.1, which fixes its frontier), the lowest-named member of
  the cohort becomes the successor and decides activation or abort **from published state only**.
  Without a fixed frontier, a late decision of the old coordinator could contradict its successor.

### 30.3 Phases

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

### 30.4 Abort, and carrier mode

- Before anything was written under the new epoch, rollback restores every source and removes only what
  the transition created, byte for byte. After that, an abort is itself a transition, decided by the
  coordinator or its successor.
- **Live transitions need values in the log**, because activation recomputes the target state. In
  `files_sync: carrier` the bytes are not in the log, so transitions there are **conversions**: first an
  exclusive cutover (every file of the type is moved into a conversion area in one plan), then export and
  verification from the cutover copy, then the new projection; edits that arrive late come back as
  siblings. Exporting first and cutting over second failed loudly under a steady writer in every trial;
  cutover first converted 45 of 45 with nothing lost. During the cutover the type's notes are not
  visible in editors.

# Part V — Around the format

## 31. Versions

`<major>.<minor>` for Files and separately for each feature and for each library type (`note@2`). From 1.0,
minor versions only add. Before 1.0 a minor version MAY move or rename, and lists how to migrate (§34).

## 32. Mappings, exports and backups

- **To OKF** (v0.3): `type` maps to `type`; review attestations map to verification events with their
  projection digest, so a copied review is never presented as current for a changed record; citations
  map to `sources`, with the target id; wikilinks become bundle-absolute Markdown links; `checked` +
  `volatility` map to `stale_after`.
- **JSONL**: one record per line, `{"header": {...}, "body": "...", "path": "..."}`, lines sorted by `id`.
- **Bundles**: a zip or SQLite Archive holding records as files plus their assets.
- **Three exports**, each with a restore test in the suite:
  - **portable**: the notes as a plain Markdown tree, table records included, wikilinks optionally
    turned into relative Markdown links with percent-encoded paths (`Kitchen%20plan.md`), and Markdown links
    that Obsidian wrote by name made into real relative paths. It opens in any editor and renders on GitHub,
    MkDocs or Quartz. Clean or permanent URLs, when a site wants them, are the publisher's: assigned at
    export, checked for collisions there, never written back as file names;
  - **backup** (§32.1);
  - **publish**: a chosen subset, rendered **from one pinned snapshot**. Publishing computes the
    dependency closure (embeds, assets, canvas nodes and backgrounds, transclusions, query results,
    header values, cached summaries) and re-checks the records it includes as well as those it excludes.
    By default it is all or nothing: anything in the closure that the engine's policy withholds (Core r11
    §5) refuses the whole publish, with the path that reached it. Content that can emit references at render time (Dataview queries, Templater
    templates, iframes) refuses the publish unless it is resolved first.

### 32.1 Backups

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

## 33. The conformance suite

Shipped with the format and normative.

- **Header vectors** (`proto/review6/props/vectors.json`): 184 header files and 3,134 scalar probes with Obsidian's own
  reading as the expected value (Obsidian 1.14.4 and 1.15.1 agreed on every one), the content hash of each, and 2,430
  writer edits with their expected bytes.
- **Link vectors** (`proto/review6/links/vectors.json`): an inventory of 109 files and 297 link cases with their parse,
  `navigate` (Obsidian's observed result per version, and the candidates for ties), `target`, and 1,308 written forms from
  12 source folders; the pinned ECMAScript case table (`jscase.py`).
- **Name vectors** (`proto/review6/names/`, `proto/review6/library/names11.py`): portability reasons, collision keys
  (NFC(fold(NFD)), Unicode 16.0) against this Mac's APFS, names plainkeep writes, and the git checkout cases.
- **Library** (`proto/review6/library/`): every type as a contract and a template, checked alone, in every pack and in
  random subsets; the Obsidian template and Daily notes checks.
- **Carrier histories** (`proto/review6/carrier/`): 15 scenarios and 14 batches of 300 random histories over six
  modelled carriers, with the invariants and the identity rules E1–E8.
- **The bridge** (`proto/review6/bridge/`): the safe write route under unsaved typing, and the control.
- **Obsidian fixtures**: every vector above that names an Obsidian version is rerun on each new version before the plugin
  trusts it (§27).
- **Earlier vectors that still hold**: sections, anchors and projections, citations and drift, external ids, and the
  0.10 kit's Markdown link-extraction cases (`proto/review4/files/kit/`); its header-grammar, slug, name-scope and
  resolution vectors are replaced by the ones above.
- **Histories** with their expected outcome: operation logs (forks, rewinds, carrier exclusions, phone kills,
  compaction), managed-mode moves with late edits, write-owner races, transitions, backups under adversarial
  writers, canvas conflicts, review projections and drift cases (`proto/review4/`, `proto/review5/sync/`).
- **Table vectors**: Appendix B (`tables/2`) as executable DDL (`proto/review6/tables2_check.py`), inbox requests
  with their expected outcomes, revision and external-id vectors.
- **Export restore tests** for portable, backup and publish.
- **Real-host records** (`proto/real/`, `proto/review6/bridge/`), cited by the rules they ground.

## 34. Changes from 0.10

All follow the owner's decision to make the format Obsidian-native and the review of that plan
([Page 25](../pages/25-plan-response.md), decisions R40–R50); the evidence is in `proto/review6/`.

| Change | Why |
|---|---|
| **Names are titles** (§8): no slugs; a portable-name check and collision keys that report and never rename; Obsidian's ` 1`, ` 2` suffix for names plainkeep writes (R40) | Making `[[Kitchen plan]]` end up as `kitchen-plan.md` needed a click hook, an arrival rule for every other path, a rename and a link rewrite; all of it bought a different spelling of one name |
| **Two link functions** (§9): `navigate` is Obsidian's resolver; `target` acts only on one unambiguous target. Aliases never resolve. No name scopes, no `needs-path` (R41) | Obsidian picked different files for one link in 1.14.4 and 1.15.1; an agent must not edit the wrong note after an upgrade (Sol, D4) |
| **The header is Obsidian's YAML** (§6) with a pinned value model; the content hash is computed from values; writers keep untouched bytes; no canonical rewrite (R42) | Obsidian rewrites every header it touches; 0.10's own grammar and canonical form made every plainkeep write a visible diff and read `source: [[x]]` differently from Obsidian |
| **Every Markdown file is a note**; `type` and `id` are optional; ids only for durable references, written as a verified step; contested ids are shown, never fixed silently; no arrival, enrollment or inbox (R43) | Requiring ids on every note brought enrollment back; a note made on a phone with no plugin must simply work |
| **Types are a feature** (Part II): contracts in `plainkeep/types/`, a creation `folder`, an Obsidian `template` file, `name_format`, an `id` rule; nothing claims folders, places, moves or reports misplaced records; retype is an edit (R44) | A type that moves files turns a retype on an offline phone into a rename conflict |
| **The life of a note** (§13) is open, create, edit, retype, rename, retire; renames are the host's (R45) | Obsidian's rename already rewrites every link form correctly once names are titles |
| **Opening writes nothing**; the manifest appears with a feature; `ignore` globs; a previewed conversion from 0.10 (R46) | Adopt-and-forget starts with a folder the person already has |
| **The `obsidian` convention recommends, never forces** settings; renames become proposals while link updates are off; the plugin is a bridge (R47) | With link updates off, a rename stalled behind a dialog for minutes and queued every later rename |
| **Carrier mode**: the carrier owns bytes and paths; the log carries rows and feature state only; absence is an observation; the weaker promise is stated (§28.3; R48) | Replaying Markdown intent over a carrier that already moved the files was the source of most of 0.10's carrier rules |
| **The safe write route** is part of the format's Obsidian rules (§27; R49) | Obsidian's plain route moved unsaved typing into another paragraph 10 of 10 times on 1.15.1 |
| **Tables** move to `tables/2` (Appendix B): rows have names and path keys; the name registry is gone (R40) | No name scopes |

### 34.1 How a 0.10 vault converts

`plainkeep convert` (Core r11 §11.1) previews, then applies on request, as one plan:
- **headers**: unquoted wikilink values (`source: [[x]]`, which YAML reads as a nested list) are quoted; flow lists may
  stay (both forms are valid YAML), and nothing else is restyled;
- **links that resolved only through an alias** are rewritten to their target, because 0.11 does not resolve aliases;
  the alias stays in `aliases` for search;
- **names**: slug file names are valid 0.11 names and are **kept**; a `title` property stays as the person's content.
  Renaming slugs to titles is offered as a separate, previewed plan, never applied with the conversion;
- **contracts** move from `types/` to `plainkeep/types/`; `collection` becomes `folder`, `slug` becomes `name_format`,
  `path`, `names`, `stable` and `status: draft|active` are dropped, and each `## Template` section becomes a file in
  the templates folder (without any id);
- **the manifest**: `profiles` becomes `features`; `inbox`, `adopted` and `unmanaged` are dropped (an `unmanaged` glob
  becomes an `ignore` glob only if the person wants it);
- **records keep their ids**; nothing gets a new one, and nothing moves.

A 0.10 vault opened by a 0.11 implementation is read under 0.11 at once (every file is a note); writes that depend on a
converted rule wait for the conversion.

---

## Changes from 0.9 (in 0.10)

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

## Appendix A. The PKF Files rules (normative)

Where this appendix and the reference implementations disagree, the **vectors** decide (§33): they are normative, and
the reference implementations pass them. References: `proto/review6/props/props11.py` (H, C), `proto/review6/names/`
and `proto/review6/library/names11.py` (N), `proto/review6/links/resolver11.py` with `jscase.py` (L).

### H. The header

H1. **Location.** The header exists when the file's first line, after an optional byte-order mark, is exactly `---`
(ended by LF, CRLF or a lone CR). It ends at the first later line that starts with `---`, or that is `...`. Otherwise the
file has no header and its whole text is the body.

H2. **Reading.** The header text is read as YAML 1.2 with the core schema, as Obsidian reads it (§6.1). The result must be
a map; a list, a scalar or invalid YAML is `invalid-header` and the note has no properties. Duplicate keys:
`duplicate-key`, no properties.

H3. **Value model.** `null`; `true`/`false`; numbers as exact decimals (from the source text: `017` is 17, `0x1F` is 31,
`0o17` is 15, `1e3` is 1000, `12.50` equals `12.5`); text; lists of these. Keys: text (a non-text plain key is its source
text, `key-not-text`). Anything else is `unsupported-value`: kept, hashed by its source text, never written.

H4. **Diagnostics** (closed set): `invalid-header`, `duplicate-key`, `key-not-text`, `unsupported-value`,
`number-not-portable`, `header-after-bom`, `header-lone-cr`, `fence-not-exact`, `header-in-body`. The last four make the
header read-only for plainkeep's writes.

H5. **Writing** changes only the keys it edits: an edited key's lines are replaced in place, a new key is appended after
the last entry, a removed key's lines are deleted; every other byte (other lines, both fences, the line endings, the
body) is kept. Lists are block lists with two-space indentation; text is double-quoted exactly when `needs_quotes`
(props11) says so, which includes the YAML 1.1 words `yes no on off y n` in any case; a non-portable number is written as
quoted text; null as `key:`.

### C. Content hash, revision, external ids

C1. `content_hash = lowercase hex SHA-256( canonical_json(model) || 0x0A || body' )`, where `canonical_json` is RFC 8785
with two PKF rules (a non-portable number is written with every digit of its exact decimal; an unsupported value is its
source text as a JSON string) and `body'` is the body with CR LF and lone CR as LF, blank lines removed at both ends,
and, when not empty, exactly one final LF.

C2. `revision = lowercase hex SHA-256( NFC(vault-relative path) || 0x0A || content_hash )`.

C3. External and derived ids: §12.4. `pk_` + the first 20 characters of lowercase base32 (RFC 4648, no padding) of
SHA-256(`"pkf-external-id/1"` 0x00 vault id 0x00 claim); a claim's canonical form as in §12.4.

### N. Names

N1. **Portable** (§8.1), per path component: no character in `< > : " / \ | ? *` or U+0000–U+001F, U+007F; in a note's
name also none of `# ^ [ ] |`; not a Windows device name (`CON PRN AUX NUL COM0–COM9 LPT0–LPT9 COM¹ COM² COM³ LPT¹ LPT²
LPT³`, any case, compared on the part before the first dot); no leading dot; no trailing dot or space; at most 255 UTF-8
bytes; NFC. Path at most 1023 UTF-8 bytes; a warning above 200 UTF-16 code units. Diagnostic `name-unportable` with one
of `forbidden-character`, `device-name`, `leading-dot`, `trailing-dot-or-space`, `too-long`, `not-nfc`.

N2. **Collision key**: NFC(full case fold(NFD(name))), Unicode's canonical caseless match (D145), with the pinned Unicode 16.0
tables. Two entries of one folder with equal keys: `name-collision`; in a git checkout also the entries of the index and of
a branch being checked out. (NFC(fold(NFC(x))) splits 60 classes of canonically equivalent names in a 63,881-class sample;
D145 splits none. Python 3.12 ships Unicode 15.0, which misses 27 mappings this Mac's APFS applies.) (Link matching uses ECMAScript `toLowerCase` instead, §9.1: the two answer different questions.)

N3. **Names plainkeep writes** (§8.3): replace each forbidden character by a space; collapse whitespace runs to one space;
trim; remove leading and trailing dots; empty → `Untitled`; a device name → ` note` inserted after the device part; NFC;
cut to 255 bytes at a character boundary; while the collision key is taken in the folder, append ` 1`, ` 2`, ….

N4. **Not distinguishable**: iCloud names a name collision between devices `name 2.md`, which is also how a person or
Obsidian may name a second note; plainkeep never treats a ` 2` name as a conflict by its name alone (§28.3).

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
   (`source: "[[x]]"`, a block list of `"[[a]]"`, `"[[b]]"`), in file order of the keys. The body's WIKILINK
   grammar applies, so a header string `[[a`b]]` is not an occurrence (G-L18);
2. body occurrences in document order of their opening character: WIKILINK, EMBED, Markdown inline
   links and images, full/collapsed/shortcut reference links and images. A reference definition is not
   an occurrence; a definition that no link uses is ignored. Text inside fenced or indented code, code
   spans, autolinks and raw HTML (inline or block) is never a link.

For a Markdown link or image, the **destination** is the CommonMark destination after backslash
escapes and entity references are decoded (no percent-decoding yet, no URL normalisation). Reference
labels are matched by: trim SP/TAB/LF, collapse each run of them to one space, then the pinned full
case fold, code point by code point, with no normalisation (D16, G-L16; CommonMark says "Unicode case fold"; markdown-it and commonmark.js use
`toLowerCase().toUpperCase()`, which differ for U+0131 and U+0130). The first definition of a label wins.

#### L2. Link text

As §9.1: a wikilink's text T splits at its first `|` (not at position 0) into path-and-fragment and label; a trailing `\`
of the first part is dropped; NBSP becomes a space; the result is trimmed and NFC-normalised; the link path is the part
before the first `#`, the fragment the rest. A Markdown destination is external when it contains `:` before any `/` and
does not start with `./` or `../`; otherwise it is decoded with ECMAScript `decodeURI` semantics, and a malformed `%`
sequence means there is no link. Reference: `resolver11.parse_link`.

#### L3. The inventory

The inventory is the list of vault-relative paths of every note and asset (NFC, as §3.3), with ignored paths included
(they still resolve) and configuration marked (§3.1). Case matching uses ECMAScript `toLowerCase` with the pinned deltas of
`jscase.py`.

#### L4. `navigate`

As §9.2, steps 1–5, with ties returned as `host-dependent` with the candidates in Obsidian's ranking (path-prefix group,
then UTF-16 length). Reference: `resolver11.navigate`.

#### L5. `target`

As §9.3: exact path; exact relative path; unique name; unique aligned suffix with no string-suffix competitor; Markdown by
real path only; then the agreement check against L4 (`host-differs`). Reasons: `same-name`, `same-suffix`,
`unaligned-competitor`, `host-differs` (ambiguous); `no-such-name`, `no-such-path`, `outside-vault`, `bad-path`,
`not-aligned`, `needs-extension` (missing). Configuration is never a bare-name candidate. Written forms: §9.4,
`resolver11.write_form` and `write_markdown_form`.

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
the note target.

#### L7. Symlinks, volumes, the vault boundary

Inventory discovery never follows a symbolic link (file or folder), a Windows reparse point, or a mount
point onto another volume (`st_dev` differs). Each is listed as a `symlink` or `other-volume` entry and
reported; it is never a note or an asset, and nothing is read through it. Resolution is purely on
vault-relative paths, so no link can reach outside the vault (D25).

### I. `ignore` globs

Patterns are vault-relative, `/`-separated, NFC. `*` matches any run of characters within one component, `?` one
character within one component, `**` (a whole component) zero or more components. `[`, `{`, a leading `/`, `.` or `..`
components are invalid patterns (reported, ignored). Matching compares collision keys (N2) component by component. A
pattern also matches everything below a folder it matches (`Archive` == `Archive/**`). Paths under `plainkeep/` and dot
folders cannot be ignored (`glob-ignored-reserved`). An ignored path is excluded from indexing, validation and every
plainkeep write, and still resolves as a link target.

### R. Result shapes (shared by the implementations and the vectors)

Header read: `{"properties": {key: value, ...} | null, "diagnostics": [[code, line], ...], "body": str}` with values as
JSON (numbers as exact decimal text in `{"n": "12.5"}`), unsupported values as `{"unsupported": source}`.

Link occurrence:
```
{"kind": "header"|"wikilink"|"embed"|"link"|"image",
 "text": the parsed link text,
 "navigate": {"status": "resolved"|"unresolved"|"host-dependent"|"external", "path": path or null,
              "candidates": [paths, in Obsidian's ranking]},
 "target":   {"status": "resolved"|"ambiguous"|"missing"|"external", "path": path or null, "id": id or null,
              "candidates": sorted paths, "reason": null or a reason of L5},
 "warnings": sorted subset of spelling-differs, unresolved,
 "fragment": "none"|"ok"|"broken-heading"|"broken-anchor"|"ambiguous-heading"|"not-checked"}
```

Inventory entry: `{"path", "kind": note|asset|config|ignored|symlink|other-volume, "id" or null, "type" or null,
"aliases": [...], "headings": [[level, text], ...], "blocks": [...]}`.

---

## Appendix B. The `tables/2` schema (normative)

The complete schema of a table database for the `tables` capability (§29). An engine executes it as
written (statements separated by a line holding only `;;`), then the per-type views from
`tables-1-views.sql.tmpl` (`t_<type>` and `t_<type>_exact`), both in `proto/review4/tables/`. `tables/2` differs from `tables/1` (below): a `name` and a path key in place of
the name registry, and no package column (parts name their whole by a link property, §19); checked by
`proto/review6/tables2_check.py`.

```sql
-- PKF 0.11 capability `tables`, schema version tables/2: the COMPLETE schema of a table database.
-- The engine executes this file as written (statements separated by a line holding only ";;"), then
-- the per-type views from tables-1-views.sql.tmpl, then sets PRAGMA application_id = 1347110449
-- ('PKF1') and PRAGMA user_version = 1 (advisory: .dump drops them and changing them does not move
-- schema_version). Schema verification compares sqlite_master with a database built from these two
-- files, and pkf_meta('profile') with 'tables/2'. There is no other DDL.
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
  name      TEXT NOT NULL CHECK (typeof(name) = 'text' AND length(name) > 0),  -- the title, as written, NFC (PKF 8)
  path      TEXT NOT NULL,                  -- the path the record would have as a file
  path_key  TEXT NOT NULL,                  -- collision key of the path (PKF 8.2), computed by the engine
  header    TEXT NOT NULL CHECK (json_valid(header) AND json_type(header) = 'object'),
  body      TEXT NOT NULL,                  -- the canonical body (PKF 7 step 5)
  hash      TEXT NOT NULL,                  -- content hash (PKF 7)
  rev       TEXT NOT NULL,                  -- SHA-256(NFC(path) || 0x0A || hash), lowercase hex (PKF 7)
  type      TEXT GENERATED ALWAYS AS (json_extract(header, '$.type'))   VIRTUAL,
  kind      TEXT GENERATED ALWAYS AS (json_extract(header, '$.kind'))   VIRTUAL,
  status    TEXT GENERATED ALWAYS AS (json_extract(header, '$.status')) VIRTUAL,
  CHECK (json_type(header, '$.id') IS 'text' AND json_extract(header, '$.id') IS id)
)
;;
CREATE UNIQUE INDEX records_path ON records(path_key)
;;
CREATE INDEX records_type ON records(type)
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
