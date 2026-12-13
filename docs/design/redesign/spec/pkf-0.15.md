---
doc: pkf-0.15
title: "PKF 0.15 · Plainkeep Format specification"
kind: spec
status: superseded
superseded_by: pkf-0.16
supersedes: pkf-0.14
date: 2026-12-05
---
# PKF 0.15 · Plainkeep Format specification

**Status:** superseded by [PKF 0.16](pkf-0.16.md) · **Date:** 5 Dec 2026 · **Supersedes:** [PKF 0.14](pkf-0.14.md)

**See also:** [PKF Essentials 0.15](pkf-essentials-0.15.md) · [Core r15](../engine/core-r15.md) · [Page 30 · Decisions](../pages/30-review-response.md) · [Page 30 · Review](../pages/30-codex-review.md)

PKF defines Markdown vaults that work in Obsidian, in other Markdown editors and in plainkeep. It keeps
ordinary filenames, Markdown and YAML. Opening an existing vault writes nothing. Features add meaning only
after activation (§4).

PKF 0.15 closes the round-nine review of 0.14 for the parts M0–M2 build on: one creation order for status (§16),
declared forward properties for inverses (§17), one value grammar for `enum` and `set`, a byte-exact `pkf-tree/1`
(§19.1), bundle claims that wait for a preview, history entries for unavailable files (§32.2), and the applying
member's handoff (§28.2). Failover of a lost applying member is an open problem for the sync milestone (Core r15
§15). [PKF Essentials](pkf-essentials-0.15.md) states the rules a vault follows on one page; this document is the
full specification behind it. Read §34 for the changes in this version and [PKF 0.14](pkf-0.14.md) for earlier
changes. MUST, SHOULD and MAY follow RFC 2119.

Round-seven prototypes are in `proto/review7/`. Earlier Obsidian captures and fixtures are in
`proto/review6/`, `proto/review5/obsidian-linkfirst/` and `proto/real/`. §33 lists the conformance checks.

## How this document is built

| Part | What it is | Who needs it |
|---|---|---|
| **I · Files** | The vault, notes and records, properties, names, links, assets, sections, identity, the life of a note, conformance. **Appendix A** is its normative grammar | Every implementation |
| **II · Types** | Contracts, datatypes and the property vocabulary, templates and generated names, parts and wholes, behaviour keys, adding and changing a type, the library | Implementations that validate types (the `types` feature) |
| **III · Conventions** | `knowledge`, `evidence`, `media`, `action`, `obsidian`: what particular keys and sections mean | Implementations that offer those features |
| **IV · Capabilities** | `replication`, `tables` (with **Appendix B**), transitions: how a vault is stored and carried | Implementations that sync or keep rows |
| **V · Around the format** | Versions, exports and backups, the conformance suite, the changes | Everyone |

A **feature** is Part II (`types`), one convention or one capability; a vault lists the features it enables in
its manifest (§4). A vault with no manifest uses Part I only, and is fully valid.

**What an ordinary vault uses.** A person who wants a wiki, a knowledge base, tasks and a journal, in Obsidian
today and in plainkeep's own app later, and an agent that helps, use:

| Uses | Never needs to know about |
|---|---|
| Part I; `types` with the starter set; `knowledge`, `action` and `obsidian`; Obsidian's own Templates and Daily notes | `evidence`, `tables`, managed replication, transitions, the module sandbox, Appendix B |

Everything in the right column is opt-in, and no rule in the left column depends on it. A vault that only
ever uses Obsidian, with no plainkeep at all, is a Part I vault and needs nothing from anyone.

**Essentials.** [PKF Essentials](pkf-essentials-0.15.md) is the one-page form of Part I and the parts of
Part II an ordinary vault uses. A person or an agent adopting PKF reads it first; a vault that follows it is
valid under this document. Where the two differ, this document is normative.

**What belongs in the format.** The format defines data, its meaning, and the **deterministic functions** every
implementation must compute identically: the header value model, the content hash, ids, portable-name and
collision checks, both link functions, section text, the projections, validation, and how replicas'
operations combine. Each is specified by rules **and** by shared test vectors (§33), and the vectors are
normative. Anything that depends on time, state or policy (scheduling, indexing, ranking, gates, retention,
what may leave the machine, the transport) is the engine's ([Core r15](../engine/core-r15.md)).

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
| Vault | A folder of notes and assets. Any folder is one; a manifest records activation (§4) |
| Note | Any Markdown file in the vault outside dot-folders and `ignore` globs (§5) |
| Record | A note with an active type or PKF identity (§4–5) |
| Property | A key and value in a note's header (§6) |
| Type | A contract that notes of one kind follow, kept in `plainkeep/types/` (Part II) |
| Template | An ordinary Obsidian template file that a type names; it creates notes of that type (§18) |
| Durable reference | A reference that must survive renames: by `id` (§12) |
| Asset | A non-Markdown file in the vault (§10) |
| Section | A heading and its own text, up to the next heading of any level (§11) |
| Plan | A set of changes the engine applies together, previewed and verified (§13; Core r15 §4.4) |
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
plainkeep/             shared PKF files after activation (§3.1)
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
  mirrors/<host>/   generated host settings, with a host profile's mirror (§27.1)
```

- Shared configuration that plainkeep writes lives under `plainkeep/`. Before activation an existing
  folder of that name has the same meaning as any other ordinary folder.
- A confirmed manifest activates the configuration lookup role under `plainkeep/`. Preview that
  role for every existing note in the directory. Interpret a file as PKF configuration only if an
  enabled feature defines that path. Preserve unclaimed files and leave their properties alone.
  The configured template directory takes the configuration lookup role when its feature and
  inventory are approved. A file in that directory becomes a PKF type
  template when a confirmed active type contract names it. The other files remain native templates.
- Configuration files are visible to Obsidian, which still resolves links to them. Plainkeep addresses
  them by path and excludes them from bare-name action targeting and same-name diagnostics (§§8–9).
  Contracts use `<name>.type.md` and library templates use `<Name> template.md` (§§16, 18).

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
- **Finding a vault.** Open any folder as a vault. Use its PKF manifest only when it satisfies §4.

## 4. The manifest: `plainkeep/vault.md`

**Opening a folder writes nothing.** No manifest, folders, settings or note edits. A writer creates the
manifest with the person's consent when activating PKF identity or a feature that needs shared
configuration. The manifest is a readable YAML map with `type: vault`, a valid vault `id` and a
`format` that identifies PKF. A file at that path which fails recognition stays as found and blocks
activation there until the person resolves the collision. A recognized unsupported PKF format opens
under the write fence below.

```yaml
---
type: vault
id: pk_vf2c4kaa7dqe5bjc2d4m
format: "0.15"
features:
  - types
  - knowledge@0.15
  - action@0.15
  - obsidian@0.15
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
  (`knowledge@0.15`). A bare name means the version of `format`.
- `templates`: the templates folder, the one Obsidian's core Templates plugin uses (default `templates`).
- `ignore`: globs (Appendix A, I).
- `files_sync`: `carrier` (default) when a carrier moves the files, `plainkeep` when only the engine does (§28).
- `epoch`: the transition counter, with `tables` or transitions (§30). Default 1.
- `retire_after`: days after which a member not heard from may be retired (§28.1). Default 90.
- `owner`, `timezone` (what "today" means for daily notes, due dates, freshness and schedules), `language`.

**Activation.** A manifest records the vault's PKF identity boundary and the enabled features. In an
ordinary vault with no recognized manifest, existing `id`, `type` and `status` are ordinary
properties, even when a value happens to look like a PKF id or type. The states after activation are:

| Existing data | When PKF interprets it |
|---|---|
| Note `id` | After consent to activate the vault's PKF identity namespace (§12). Every recognized id is read from the approved header. Report malformed and duplicate values. |
| Note `type` | When `types` is enabled and the type has an active contract. Activating or installing a contract previews every note it would validate. |
| Note `status` | When an active type contract interprets it for the record's kind (§§16, 18, 20). An unrecognized status stays in the file and is diagnosed. |
| Existing templates directory | When the feature using it is enabled and the person approves the directory and its inventory, its files take the configuration lookup role. A template becomes a PKF type template only when an approved active contract names it. |
| Existing `plainkeep/` | Preview and approve the directory's configuration lookup role when publishing the manifest. Only paths named by enabled features supply configuration (§3.1). |

Before confirmation the writer MUST present every note whose meaning, validation, lookup or role
would change, including same-spelling keys from another system, malformed and duplicate ids, existing
contracts, and existing template files. Show proposed writes and any conflicting destination. The
person may select another template path, exclude data using `ignore`, explicitly resolve collisions,
or defer activation. The confirmation applies to what was previewed. If the affected inputs change,
show a new preview. Preserve existing notes byte for byte unless the person also approves a specific
edit. Plainkeep can activate identity when an explicit operation first needs a durable id (§12.2).
That operation includes any necessary activation in its preview and verifies the id before it writes
a reference.

**Write fence.** An implementation MUST NOT write to a vault whose `format` it does not support, or that lists
a **capability** it does not implement (`replication`, `tables`); it opens such a vault read-only and says why.
A **convention** or `types` it does not implement fences only the notes whose contract uses it. During a
transition that changes the format, `format` is `migrating` (§30). A reader that does not implement a listed
feature MUST still read the vault under Part I and SHOULD say which features it ignores.

## 5. Notes and records

**Every Markdown file is a note.** A `.md` file outside dot-folders and `ignore` globs is a note, whatever it
holds: an empty file, a file with no header, a file with an unparseable header. Nothing enrolls it, renames it,
moves it or adds to it when it appears. A note is called a **record** where it has an active type or PKF identity (§4).

A note is a **path**, a **header** (its properties, possibly none) and a **body**.
- **Header**: an ordered map from keys to values, read by the value model of §6.
- **Body**: Markdown text (CommonMark plus wikilinks, embeds and block anchors), §6.2.

Core properties. None is required by Part I:

| Key | Meaning |
|---|---|
| `type` | Names a contract (Part II). Without the `types` feature, or without that contract, it is an ordinary property (`type-absent`, a diagnostic) |
| `id` | A durable identifier in a vault with active PKF identity (§4, §12). Form `pk_` + 20 lowercase base32 characters |
| `kind`, `status` | An active contract’s subtype and explicit lifecycle state (§16) |
| `aliases`, `tags`, `cssclasses` | As Obsidian uses them: other names for search and suggestions (they never resolve a link, §9), facets, styling |
| `created`, `updated` | Dates or datetimes |
| `description` | One sentence |
| `author` | An actor (§14) |
| `external_ids` | `system:id` strings identifying this note in other systems (§12.4) |
| `derived_from`, `generated_by` | Written by the kernel on generated notes (§14.1) |

The **title** of a note is its file name without `.md`, as Obsidian shows it (a bundle's title is its folder
name, §19.1). A `title` property and a first
`# ` heading are the person's content; plainkeep indexes them for search and never derives a name from them
after creation.

Unknown keys MUST be preserved by every writer and MUST NOT make a note invalid.

**Host keys.** A key whose name starts with `_` (`_icon`, `_color`, `_order`, `_display`) belongs to the host
that wrote it: an editor's display settings, such as Tolaria's (§27.2). PKF defines no `_` key and gives none a
meaning. Their effects are fixed:
- every writer preserves them, and the codec reads them like any other key (§6). Structural faults in them
  (a duplicate key, an unreadable value) are reported as for any key;
- the semantic content hash covers them (§7), so a host-key change is a content change. A review projection
  (`vp2`, §24.1) covers them too: a changed `_color` shows the review as not current. A later projection version
  may leave them out; `vp2` does not;
- a host key's value that is a link under Appendix A's header rule (the whole value, or a whole list item, is one
  wikilink; `_display: "see [[Topic]]"` is text) is a link occurrence for `navigate` (§9.2), as Obsidian and Tolaria
  see it, and is shown by backlinks. It is never a typed relation, never produces an inverse (§17) and never
  authorizes an action (§9.3);
- a contract never declares, requires or defaults a `_` key (`reserved-key`, §21), and typed validation
  ignores them.

## 6. Properties

### 6.1 The header and its value model

**The header is YAML, read with the YAML 1.2 core schema.** The earlier host probes used Obsidian 1.14.4 and 1.15.1 (`proto/review6/props/`: 184 header files and 3,134 probe strings through Obsidian's own
`parseYaml`). This describes host observations. Appendix A H and C define the codec.

**Where the header is.** A header opens on the first line of the file when that line is exactly `---` (a byte-order mark
before it is dropped, and LF, CRLF or a lone CR end the line). The first later line beginning
with `---` closes the header, as does a line that is exactly `...`. Any closing line other than
exact `---` raises `fence-not-exact`. A file without both an opener and a closer has no header.
Its entire text is the body. For example, a leading blank line or an opener with trailing
space prevents header recognition. Obsidian has
two readers that disagree on three inputs, and its writer then damages the file, so plainkeep reads as Properties shows,
reports the case, and never writes that header: a header after a byte-order mark (`header-after-bom`) or with lone CRs
(`header-lone-cr`), where `processFrontMatter` prepended a second header; a closing line that is not exactly `---`
(`fence-not-exact`), where it threw.

**The value model.** A header is a map from keys to values:
- **keys** are text and case matters. A quoted key uses its decoded text. For a plain scalar key
  resolved as null, boolean or number, report `key-not-text` and use the empty string, `true` or
  `false`, or its exact decimal spelling from Appendix A C, respectively. These spellings retain
  the round-six scalar-key vectors. Report a duplicate when two entries project to the same key;
- **values** are null, true or false, numbers, text, or lists of these, read by the **YAML 1.2 core schema**, as Obsidian
  reads them:
  - text: `yes`, `no`, `on`, `off`, `y`, `n` in any case, `1_000`, `0X1F`, `0b101`, `10:30`, dates (`2026-11-29`) and
    datetimes, `a#b`, and anything quoted. A date is text whose form a contract's `date` datatype checks;
  - true and false: `true`, `True`, `TRUE`, `false`, `False`, `FALSE`;
  - null: `~`, `null`, `Null`, `NULL`, and nothing at all;
  - numbers: `12`, `-12`, `+1`, `017` (decimal 17), `12.50`, `.5`, `5.`, `1e3`, `0x1F`, `0o17`. The octal and hexadecimal prefixes are lowercase and unsigned. Signed prefixed scalars
    such as `-0x1F` are text. A number is an **exact
    decimal** in the model; it is **portable** when it has at most 15 significant digits, a magnitude whose integer part is at most 2^53 − 1, and either
    zero or a magnitude of at least 1e-300. A non-portable number (`12345678901234567890`, `1e400`) is `number-not-portable`: Obsidian's next write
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
  (3,080 strings: 2,974 decided as Obsidian decides, 106 quoted where Obsidian does not, 0 the other way).
  Obsidian may remove YAML 1.1 courtesy quotes on a later write. PKF still reads these words as text.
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

## 7. Semantic content hash and byte precondition

The **semantic content hash** identifies the parsed content. Appendix A C defines its bytes. With a
readable header, hash the canonical JSON value model, one LF, and the normalized body. With no header,
use an empty object and the whole file as the body. With an unreadable header, hash the entire original
file as bytes. An unreadable header includes a duplicate key or an invalid YAML map. Keep its bytes and
report the diagnostic.

A **semantic revision** combines the NFC vault-relative path and the semantic content hash. A rename
changes this revision while leaving the content hash intact. A header style change may leave both
unchanged.

A **byte precondition** carries the exact byte hash of the snapshot used to compute a file edit and the
file instance where the host can tell. The byte hash covers the full file, including its BOM, fences,
line endings and trailing bytes. A writer checks the target and byte precondition at commit. A semantic
revision or a text match alone cannot authorize that commit. Core r15 §4.6 defines the owner check
and what happens when a check cannot be made.

## 8. Names

**A note's name is its title.** The file name is what the person or the program that created the note chose:
`Buy milk.md`, `Weekly sync.md`, `2026-11-29.md`, `Résumé ideas.md`, `メモ.md`. PKF has no slug and no naming
scheme of its own. Keep inherited names as written.

### 8.1 Portable names

A name is **portable** when it works on every system a vault reaches (Windows, macOS, Linux, iOS, Android, git
on a case-sensitive or case-insensitive disk) and in an Obsidian link. Per path component, file or folder:
- none of `< > : " / \ | ? *` or control characters U+0000–U+001F and U+007F. For a note or any folder component on its path, also avoid
  `# ^ [ ] |` and any percent sign followed by two ASCII hexadecimal digits;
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
from a case-insensitive checkout. **In a git checkout the check also reads the git index, the tree being left and the destination tree**: on the folder alone it never sees the pair, because the disk already merged it (§28.3).

**Names need not be unique across the vault.** Two notes called `Ideas.md` in different folders are normal, as
in Obsidian; links to them follow §9. plainkeep reports such a pair as `same-name` only where it matters: a bare
link to that name is then host-dependent for navigation and ambiguous for actions (§9.3). Configuration
(§3.1) is never reported.

### 8.3 Names plainkeep writes

When plainkeep creates a note it names it from the title or the type’s `name_format` (§18). Plainkeep applies the same restrictions to each folder component it creates.
- forbidden characters and percent escapes (§8.1) become spaces; runs of whitespace become one space; leading and trailing spaces,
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
- a **bare name** with two or more note candidates returns `ambiguous same-name` even if one
  candidate is at the vault root. This covers a bare wikilink and a Markdown destination that
  contains only the basename. Use `[[/Topic]]`, a qualified path or the id;
- an **explicit exact vault path**, with or without `.md`, can use a leading `/`;
- a `./` or `../` path that is exactly a file, else `missing no-such-path`; above the root, `missing outside-vault`
  (where Obsidian clamps);
- a **unique bare name** may resolve after the duplicate check;
- a **path suffix** that is aligned to path components **and is the only string-suffix match**: `[[b/x8]]` with
  `cmp/a/b/x8.md` and `cmp/ab/x8.md` has one aligned match, but Obsidian opens the shorter `cmp/ab/x8.md`, so it is
  `ambiguous unaligned-competitor`;
- a **Markdown link** only by its real relative (or root) path, `.` and `..` normalised, nothing appended, no name search;
- finally, an **agreement check**: an answer Obsidian would not open is `ambiguous host-differs`. (It fired on 2 of 297
  cases, both Markdown links shadowed by Obsidian's name search: `[m](mdshadow.md)` from `md/` opens the root
  `mdshadow.md`.)

A PKF id can independently identify an action target under §12. A clicked file path still uses the link rules.

Anything else is `ambiguous` (with candidates) or `missing` (`no-such-name`, `no-such-path`, `outside-vault`, `bad-path`,
`not-aligned`, `needs-extension`). Round six measured 176 resolved cases with host agreement in both tested versions. Round seven changes the action rule for duplicate bare names. A typed relation whose link is not one `target` is a Typed
fault, and its repair writes the full form (§9.4). Configuration (§3.1) is never a bare-name candidate of `target`.

### 9.4 Bindings and the forms plainkeep writes

**Bindings.** The index keeps each link's last `target`. When a change makes a link that had one become ambiguous or
reach another note (a same-name note appeared, a sync delivered one), plainkeep reports `became-ambiguous` or
`retargeted` once, with the old target and a repair (the path form).

**Written forms.** A mention can use a short native link if it resolves. For a typed relation plainkeep
writes an explicit path, then verifies both `target` and host navigation from the source. Use a
root-anchored full wikilink such as `[[/Topic]]` or a verified explicit Markdown path. Keep `.md`
when a dotted filename would otherwise bind as an asset. An inherited filename may lack a verified
spelling. Report the problem and ask before acting. A citation carries the target id in addition to
its clickable link (§23.1).

Markdown links written for the person's link setting use real relative paths. Encode each segment as
UTF-8 percent escapes where required. Keep `+ ; , = & $ @` literal because Obsidian leaves their
`decodeURI` escapes intact. Prefix a same-folder basename with `./`. Verify the rendered link.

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

A path names a note within one operation. A saved reference uses an id (§12.2). A mutation carries
the target, the byte precondition (§7) and its write owner (Core r15 §4.6). A writer verifies target
evidence at commit. A same-byte replacement at a reused path can defeat a hash check alone.

An `id` is a durable identifier in the active PKF identity namespace (§4). It travels with the
header on rename or move. Writers must not reuse an issued id or replace it outside explicit
identity repair (§12.3). Ids are optional in Part I.

### 12.2 Durable references need an id

Some references must survive the note being renamed or moved, by the person, by Obsidian, or on another device:
- a **citation**'s target (§23.1);
- a **saved agent reference** (an agent that will come back to "that note" later);
- a **table row linked to a note** (§29);
- a note carried by **managed replication** (§28.4);
- a note of a type whose contract says `ids: required` (§16): records plainkeep tracks, such as tasks and
  invoices.

**An id is written only by an explicit, verified step of the action that needs it.** Creating a citation to a
note that has no id first writes the id into the target, through the safe write route (Core r15 §4.6), and
verifies it by re-reading the file, and only then writes the citation. Nothing assigns ids in the background,
and opening, editing or moving a note never adds one. A note of a type with `ids: required` gets its id when
plainkeep creates it, in the initial bytes. One made by Obsidian's own template gets it the first time plainkeep acts on it as a
record, as a step of that action.

**Form.** `pk_` plus 20 lowercase base32 characters (RFC 4648 alphabet), random unless derived (§12.4). Ids
carry no time.

### 12.3 Contested ids

A current readable header supplies a file's id. A remembered path, hidden version, placeholder
or similar body supplies evidence for repair. It cannot identify a target for a write. Two
observed files with one id are `id-contested`. Keep both and hold references as soon as the
duplicate is seen. Losing sight of one copy leaves the contest open. Where a copy and the
original were never seen together, and there is no explicit deletion or other contradictory
evidence, the surviving header carries the id as it would after a rename.

A first-assignment race can leave one of two ids absent, present on a conflict copy, or
unavailable. Hold or report the affected reference according to the evidence. A saved id
reference never silently changes to a different id. Templates carry no id (§18).

An explicit identity resolution identifies the contested id, the candidates the person examined
and the approved id for each resulting file. Candidate evidence names the path, header id and
exact whole-file byte hash before and after the repair. The keeper retains the contested id.
Each split file gets a distinct new id. The resolving writer verifies the chosen candidates under
the write contract. Keep a reference held until the
resolution and the expected header outcomes can both be verified. In replicated vaults, the
resolution travels as feature state and does not rewrite Markdown on receiving peers (§28.3).
A saved reference known to point to a split candidate stays held until the person approves an
explicit repair for that reference. An id-only reference uses the verified keeper.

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
an id, the claim `pkf-period:<type>:<period>`. 

Ids that are not derived are opaque random values (`pk_` plus 20 lowercase base32
characters, RFC 4648 alphabet `a`–`z` and `2`–`7`). They carry no time: a creation time inside an id travels everywhere and misleads after
imports and clock drift.

## 13. The life of a note

Every step, in one place. Each step plainkeep takes is a **plan** (Core r15 §4.4): previewed where it changes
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
is the filled template (§18). Plainkeep includes any required id and the status that §16's creation order gives
(a type default, otherwise the first applicable status) in the initial bytes. Native *Insert template* leaves id and authoritative status assignment to the
record workflow.

### 13.3 Edit

An edit is a plan of `put` steps from the engine, or bytes another editor wrote. Validation runs on what a plan
changes (§15): **a plan is refused only for a fault it introduces** on a note it writes, or on a typed relation
of any other record (deleting a note another record relates to by `up:` is refused). Faults present before the
plan never refuse it. Ordinary creation may expose typed links whose bare names become ambiguous.
Show the affected links and offer explicit repair. Do not add body rewrites of other notes to the
create. A body link to a page not yet written is normal (`unresolved`).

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
  bridge (Core r15 §9). Obsidian owns every inbound write made by its rename and link updater.
  Plainkeep observes those writes and waits to verify fresh bytes before proposing any repairs.
  A requested rename needs a verified target and exact read precondition at the host commit. When *Automatically update internal links* is off, Obsidian
  would stop and ask. Use a proposal when link updates are off or the required commit check
  cannot be made (§27).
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

### 13.7 Reserved

Vault activation is defined in §4.

## 14. Provenance

### 14.1 Actors and provenance

An actor is `human:<id>`, `agent:<name>` (e.g. `agent:claude-fable-5.2`) or `process:<id>`. `author`
names who wrote a record. An actor is **attribution, not authentication**: until membership carries
authenticated keys (§28.1), anyone who can write the vault can write any actor's name. A node's access
tokens (Core r15 §11.3) authenticate a caller at that node, which then writes the actor the token names; to
every other copy that name is still attribution.

**Generated records carry their provenance.** A record written by a module carries
`generated_by: <module>@<version>` and `derived_from: [<id>, …]`, the records the module read to produce
it. These keys are written by the kernel, never by the module. A generated record without `derived_from`
cannot be traced, and engines treat it as derived from everything its module could read.

### 14.2 Privacy is not part of the format

PKF does not classify records as private or public. What a program may send off the machine, publish or
export is the policy of the engine or tool that reads the vault (Core r15 §5, §6.2). Such a policy may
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
| **Files** | Every note's header is readable by §6 (or reported); names are portable and collision-free (§8), or reported; every active PKF id is unique, or `id-contested` is reported. Nothing else: an empty folder of Markdown files conforms |
| **Typed** | Files, plus, with the `types` feature: every `type` names a contract; required properties are present; statuses, kinds, datatypes and kind scopes match; the behaviour keys hold (§20); every typed relation and `file` link has one `target` (§9.3); every number is portable (§6.1). Body links that are unresolved, host-dependent or ambiguous are diagnostics, never faults |
| **Feature** | Typed, plus the rules of each convention and capability the manifest lists |

An implementation states the level and the features it supports, and proves Files conformance with the
**conformance suite** (§33). **A plan is judged by what it introduces** (§13.3): faults already in the vault
never refuse it. A reader MUST NOT reject a vault for unknown properties, unknown types or broken links. It reports
them. Ordinary creates handle existing typed links as in §13.3.

**Safe to edit anywhere.** Editing a vault in any Markdown editor, with or without plainkeep, is safe in this
precise sense, which every implementation MUST keep:
1. preserve bytes written by another editor. A semantic match can still invalidate a byte precondition (§7);
2. nothing is deleted because a file failed to parse, was renamed, or disappeared from view;
3. no id is silently reassigned, and none is minted except as a step of an action that needs it (§12.2);
4. **no note is renamed, moved or rewritten because it appeared**, or because of its type;
5. every operation that cannot proceed is explained, and any repair is shown before it is made;
6. **saves are not atomic for readers**: an editor can leave a file empty for a moment (in-place savers
   truncate, then write: Cursor, under a millisecond) or absent for a moment (savers that replace the file:
   Typora), and leave scratch files beside a note (`<name>.md.sb-*` from the macOS atomic write, `<name>~.md`,
   which Typora uses to hold the **old** bytes for about 20 ms, `.<name>.md.swp` from vim). Scratch names are
   never notes, and nothing acts on an empty or missing file while that observation is stale or incomplete. Core sets the rescan policy;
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
template: "[[/templates/Meeting template]]"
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
| `statuses`, `kinds` | Allowed `status` and `kind` values. A status may be scoped to kinds (`archived @area`). Plainkeep displays the first applicable status for missing or null `status`. The default has no lifecycle effects |
| `required` | Properties every record MUST have; `name @kind` requires it only for those kinds |
| `properties` | `"name: datatype"`, optionally `@kind1,kind2` to allow it only for those kinds (§17) |
| `append_only` | Body sections whose lines are only ever added (§20) |
| `frozen`, `frozen_from` | Sections and keys that a status locks (§20) |
| `unique` | Properties whose value is unique among the type's records where present (§20) |
| `suffixes` | Dotted suffixes in names that plugins write (`excalidraw`, §25) |
| `uses` | The conventions whose keys the contract uses (Part III) |
| `library` | Where the contract came from (`meeting@2`), when it came from the library (§22) |
| `storage` | `files` (default) or `table`, with the `tables` capability (§29) |
| `bundle` | The main file name that makes a folder one record of this type (`SKILL.md`), §19.1 |
| `inverses` | `"<property>: <inverse name>"` pairs naming the computed inverse of a link property (§17) |
| `defaults` | `"<key>: <value>"` creation values for records plainkeep creates (below) |
| `icon`, `color`, `label`, `order` | Presentation hints for any host: an icon name (Lucide or Phosphor, kebab case), a color name, the plural label for lists and sidebars, a sort position among types |
| `display` | The properties a list or table view of the type shows, in order |

Conventions add keys of their own. A key a reader does not know is kept and ignored, like any unknown key (§5).

**Presentation hints describe, never decide.** `icon`, `color`, `label`, `order` and `display` tell a host how
the type may look. They have no effect on validation, identity, placement or the hash of any record, and a host
may ignore them. A host profile (§27.1) says which of them the host reads, and how plainkeep mirrors them into
the host's own settings when the host keeps them elsewhere.

Editing a hint, a default or an inverse changes the contract note's own content hash. It changes no record of
the type.

**Defaults are creation values.** `defaults: ["status: active", "area: \"[[/Areas/Work]]\""]`. Each entry is a key,
`: `, and a value read by the header value model (§6.1) as a YAML flow node. When plainkeep creates a record
(§13.2), the first bytes are computed in this order:
1. the template's header (§18), with its empty values: a bare `key:` (null) or `[]`;
2. each default whose key the template leaves empty (null or `[]`) or omits;
3. each value the caller gives, which replaces steps 1–2 for that key. An explicit null from the caller stays null,
   except for `status`: a null `status` from the caller means "the type's starting status" and goes to step 4;
4. if `status` is still absent or null, the first status that applies to the record's resolved `kind` (§18).

This order is the only one: §13.2, §18 and every engine API that creates records refer to it. A contract may give
each key one default (`default-duplicate` otherwise), only for a property it declares or a core key that is not
reserved (`default-undeclared`).

The result is validated before it is written, including a default status (it must be allowed for the kind) and
default links (each resolved by `target`, §9.3, from the new record's final path, and written in the verified form of
§9.4; a refused link holds the create).
`id`, `type`, `kind`, `generated_by`, `derived_from`, `author` and `_` keys cannot be defaults
(`reserved-default`). Defaults never apply to an existing note, to a note created by a host's own template
insertion (Obsidian's Templates keeps the template's empty values), or to a missing key on any note: a missing
key is never read as its default.

**Kinds are metadata.** A kind shares the whole contract. A different lifecycle is a different type (§21).

**The semantic contract.** The body has two sections, and a contract without them is refused (§21):
- `## Meaning`: what a record of this type is;
- `## Not this`: each neighbouring type, and when to use it instead.

These are how a reader, and above all an agent, chooses a type: it reads `plainkeep/types/` and picks by
`## Meaning` and `## Not this`, instead of making a near-copy. (0.10's `## Template` section is gone: the template
is one ordinary file, §18.)

## 17. Datatypes and the property vocabulary

`text`, `number`, `boolean`, `date`, `datetime`, `url`, `email`, `enum(a, b, …)`, `set(a, b, …)`, `link(type)`,
`links(type)`, `file` (a link to an asset), `list` (of text).
- **Values of `enum(…)` and `set(…)`** are separated by `, `. Each value is 1 to 64 characters of letters, digits,
  space, `_`, `-`, `.` and `/`, with no leading or trailing space. Anything else in the declaration is a contract
  error (`value-grammar`).
- **`set(a, b, …)`** is a multi-select: a list whose items are strings from the declared values. Items compare by
  exact string after the value model (no case folding or trimming). A repeated item is `set-duplicate`, and an
  undeclared item is `set-value`; both keep the bytes. Stored order is kept and is part of the content hash, but
  validation and queries treat the value as a set.
- **`email`** is one string of at most 254 bytes in UTF-8 with exactly one `@`, no whitespace or control characters,
  a non-empty local part, and a domain part that contains a `.` and does not start or end with one. Nothing else
  is checked: not deliverability and not internationalized-domain rules. `type` MAY be `any`. Datatypes **validate**: they never change how a value is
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

**Inverse names.** A relation is stored on one side. A contract may name its computed inverse:
`inverses: ["up: children", "member_of: members"]`. The engine shows the inverse on the target (a record's
`children` are the records whose `up` names it) and answers queries on it. It never writes the inverse into a
file. Inverse names form one vault-wide namespace, checked whenever a contract is installed or changed,
including contracts installed later:
- the forward property is a `link` or `links` property that the same contract declares (`inverse-undeclared`
  otherwise);
- one forward property has at most one inverse name, and **one inverse name belongs to exactly one forward
  property** (`up → children` and `parent → children` together are `inverse-conflict`);
- an inverse name is never a property name in the vocabulary, a core key (§5) or a `_` key
  (`inverse-conflict`). A later contract that declares a stored property with an existing inverse name is
  refused the same way;
- an inverse applies to every target the forward property may name, including all types for `link(any)`;
- inverse edges come only from links with a verified `target` (§9.3), never from `navigate`. An ambiguous or
  missing link adds no inverse edge and is reported where the forward property is.

The check runs over the set of contracts present, so its result does not depend on the order in which contracts
arrived: when two contracts conflict, both are held (their records keep their last validation) and the conflict is
reported until a person changes one. A record that stores a key with an inverse's name (`children:` written by
hand) keeps it; the key is reported as `inverse-shadowed`, and queries on the inverse use the computed edges.

A property without a declared inverse is still found by backlinks.

## 18. Templates and generated names

**A type's template is an ordinary Obsidian template file** in the vault's templates folder (§4), named
`<Name> template.md` (so a bare `[[Meeting]]` never reaches it), in the syntax of Obsidian's core Templates plugin:
`{{title}}`, `{{date}}`, `{{time}}`, `{{date:YYYY-MM-DD}}`, `{{time:HH:mm}}`. **Its header gives a value only to
`type`** (and `kind` for a journal entry); every other key it lists is present and **empty: a bare `key:` (null) for a
scalar, `[]` for a list**, never `""`, which Obsidian treats as a value and writes over the note's own; and it **never carries an
`id`** (an id in a template would make every note made from it a duplicate). Empty values are what make a template
safe to insert into a note that already has properties: Obsidian then keeps the note's values (below).

A library template's body SHOULD start with `# {{title}}`, so hosts that take the title from the first heading
(§27.2) agree with the file name at creation.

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
the type's `folder`, `name_format` and `ids` rule. It writes the status of §16's creation order in the initial bytes.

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

**Status.** When the stored status is absent or null, plainkeep displays the first applicable
status for the record's kind, if one exists. A consumer of file properties still sees absence or null. New plainkeep
records store the status that §16's creation order gives: a type default, otherwise the first applicable status. Templates for native insertion leave
status empty. Actions, locks, freezes, transitions and recurrence require explicit valid status.

**Generated names.** `name_format` names a record plainkeep creates, then §8.3 makes the result portable:
- `{title}`: the title the person typed;
- `{date}`: the creation date, `YYYY-MM-DD`; `{<p>:date}` the date of a required `date` or `datetime` property;
- `{period}`: a journal period (`2026-11-29`, `2026-W48`, `2026-11`, `2026-Q4`, `2026`; §26), never suffixed:
  there is one entry per period.

`Weekly sync` on 5 December with `{date} {title}` is `2026-12-05 Weekly sync.md`; the second one that day is
`2026-12-05 Weekly sync 1.md`. A name is a name, not data: later edits to the title or the date do not rename the
record.

## 19. Parts, wholes, bundles and collections

A record that belongs to a larger one names it with a link property: a chapter has `manuscript: "[[My novel]]"`
(required) and an `order`. Where the parts live is the person's choice, like any other note. Two manuscripts that both
have a chapter called `Introduction` hold `Introduction.md` and `Introduction 1.md` in a shared folder, or each keeps
its chapters in a folder of its own; links follow §9 either way. (0.10's packages placed parts inside a package folder
by a path template and scoped their names to it; with neither paths nor name scopes, a part is an ordinary record.)

### 19.1 Bundles

Some records are folders: an agent skill is `SKILL.md` with `scripts/`, `references/` and `assets/` beside it,
and the agent that runs it needs that shape. A type whose contract has `bundle: SKILL.md` makes such a folder
one record. Bundles are opt-in, file-only (`storage: table` with `bundle` is a contract error), and part of the
`types` feature.

**What is a bundle.** A folder is a bundle of type *T* when all of these hold:
- it has a direct child file whose name is the main name that *T*'s active contract declares, and that file's
  header has `type: T`;
- it is not the vault root, not under `plainkeep/` or `.plainkeep/`, not the templates folder (§4) and not
  inside an `ignore` glob (`bundle-forbidden` otherwise);
- no other active contract's main name also has a qualifying file in it. Two qualifying mains are
  `bundle-competing`, and the folder is no bundle until a person removes one or changes a contract;
- no folder above it is a bundle. The outermost qualifying folder is the bundle; a qualifying main deeper inside
  is a member and is reported (`bundle-nested`).

**Members.** Every other entry inside the folder is a member: an asset of the record, never a record of its own,
whatever its extension. Entries whose name starts with `.` (`.DS_Store`, `.git`) and everything under them are not
members: they are outside the tree hash, but they are in the physical inventory that a whole-folder write checks and
carries (Core r15 §4.3). A descendant that matches an `ignore` glob, a Windows reparse point or a mount point also
holds every whole-folder write. A symbolic link inside a bundle is
`bundle-symlink`, and an unhydrated placeholder (§28.3) makes the inventory incomplete. Either one holds every
whole-folder write (move, rename, archive, delete) until it is resolved.

**Navigation stays physical.** Every Markdown file in a bundle, the main file and member notes alike, stays in the
navigation inventory (§9.2), because Obsidian still sees and opens it. Bundles change only what plainkeep may act
on (§9.3):
- a bundle's title is its folder name (§5), and §8 applies to the folder name;
- a link to the main file's path (`[[/Skills/Summarize/SKILL]]`) or the bundle's id targets the bundle. A bare
  main name (`[[SKILL]]`) never targets a bundle, **even when only one exists**: the next bundle would make the
  same link ambiguous;
- a link to a member note navigates as usual but is not an action target: member changes are edits of the bundle.

**Tree encoding and hashes.** `pkf-tree/1` encodes a bundle's members and main file as bytes:

```
pkf-tree/1 LF
then one line per entry, sorted by the bytes of its path:
  d SP <n> : <path> LF
  f SP <n> : <path> SP <hash> LF
  x SP <n> : <path> SP <hash> LF
```

- `<path>` is the entry's path relative to the bundle folder, with `/` between components, in the bytes the file system
  returned (no normalization). `<n>` is the number of bytes in `<path>`, in decimal without leading zeros. A name that
  is not valid UTF-8 or that contains LF, CR or NUL cannot be encoded: the bundle is `bundle-unrepresentable` and holds
  every whole-folder write.
- `d` is a directory, listed even when empty. `f` is a regular file. `x` is a regular file whose owner execute bit is
  set. `<hash>` is the SHA-256 of the file's raw bytes in 64 lowercase hexadecimal digits.
- Every line, the last included, ends with one LF. Nothing else is encoded: no other mode bits, times, sizes or
  extended attributes.
- On a volume with no execute bits (FAT, exFAT, Windows), an entry whose bytes match the engine's last verified tree
  keeps that tree's `f` or `x`; a new entry is `f`. The receipt says the modes were inferred.

The **tree hash** is the SHA-256 of the encoding. It is the bundle's byte precondition (§7): a whole-folder write
carries the tree hash it read and, where the host can tell, the instance of every entry. A write to one member carries
that member's byte precondition and the tree hash. The bundle's **semantic content hash** is its main file's (§7),
for change detection only.

**Activation, contract change and retype.** Making a folder a bundle changes records, so it is previewed like any
activation (§4). The preview lists each folder that would become a bundle, each member note that stops being a
record, each **id in a member's header** (it stops being a record id and is reported as `bundle-member-id`), each
**inbound durable reference and typed relation** to a member (held until a person points it at the bundle's id or
path, or excludes the folder), and each folder that is forbidden, competing or nested. Confirmation applies only
to the previewed inventory and is checked again at commit. A contract change that adds, removes or renames `bundle`,
and a retype of a main file, take the same preview. So does the reverse: removing `bundle` from a contract, or a main
file losing its type, previews the member notes that become records again, their ids and any collisions those ids
make. A main file that arrives from another copy or another tool does not make a bundle by itself: the claim is
`bundle-pending`, the folder stays as it was, and actions on its members are held until a person confirms the preview.

**Exports.** A bundle exports as its folder, unchanged, so a tool that expects `SKILL.md` folders can read an
export or a projection of the vault (§32) without a second copy in the vault.

### 19.2 Collections

A **collection** is a record that lists other records by hand, in an order a person chose: a reading list, the
notes for a talk, a project's key documents. It is not a folder (a record may be in many collections, and
leaving one never moves or deletes it) and not a query (its members do not follow from their properties).

- **One property.** `items` has the datatype `links(any)` in every contract that uses it. A collection type lists
  `"items: links(any)"` and MAY constrain its members with `item_types: [book, source]`, which validates without
  changing the vocabulary (`item-type` when a member's type is outside the list).
- **Order and repeats.** The order of `items` is the collection's order. A target listed twice is
  `collection-duplicate`; the bytes are kept.
- **Missing and ambiguous items** are faults of a typed relation (§17): reported, kept, repaired by the path or id
  form. An item whose target is a table row (§29) is `row-target-in-link`, because a host cannot open it.
- **Concurrent reorders** are concurrent edits of one property: a carrier conflict in carrier mode, siblings in
  managed mode (§28.6).

A saved **query** is not part of the format: each host keeps its own (Obsidian's `.base` files, Tolaria's saved
views). The `interop` module (Core r15 §6.6) may generate one per type: a filter `type == <name>`, the `display`
properties as columns, and nothing else.

## 20. Behaviour keys

- **`append_only: [Log, "Evidence @claim"]`**: lines in these sections are only ever added. An edit that changes
  or removes a line keeps the bytes and raises `append-only-changed`. In replication, concurrent additions combine
  as a union (§28.6).
- **`frozen` and `frozen_from`**. An explicit valid status at or after `frozen_from` in the status
  order freezes the listed keys and sections. Plainkeep checks edits against the prior explicit
  state and any recorded freeze. Unlisted keys may change. Stepping back or clearing the status
  leaves an established freeze in effect until an explicit, checked unfreeze. Retyping a frozen
  record is a frozen edit. Report `changed-after-<status>` for external edits where there is evidence of the
  freeze and the prior protected value. Keep the incoming bytes and offer repair.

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

**Every new or changed contract is checked** before plainkeep creates records with it (`check_type`, Core r15 §11.1;
`proto/review6/library/check11.py` is the 0.11 baseline; it predates `set`, `email`, inverses, defaults, bundles and
`items`, whose cases are in §33):
- **errors**, which stop the contract being used: its `name` is unique; its properties are well-formed, never a core
  key (§5), and keep the vault's datatype for their name (§17); its `template` resolves to a file in the templates
  folder (by path, or by a basename unique among template files, because Obsidian shortens the link when a template is
  renamed) whose header has `type` equal to the contract's `name`, no `id`, and no value other than `type` and `kind`; its `name_format` uses only the
  placeholders of §18, and `{period}` only for the journal; its `folder` is a portable name (§8.1); `frozen`,
  `frozen_from` and `unique` name things the contract has; its kind scopes name its own kinds; it has `## Meaning`
  and `## Not this`; it declares, requires or defaults no `_` key (`reserved-key`) and no reserved default
  (`reserved-default`, §16); its `inverses` pass §17 against every installed contract (`inverse-conflict`); a `bundle`
  main name is a portable file name ending in `.md` and the contract has no `storage: table`; a collection's `items`
  is `links(any)`;
- **warnings**, which never stop it: a link type or a part type the vault lacks (`type-absent`), a neighbour in
  `## Not this` the vault lacks, a **near-duplicate** (statuses and properties overlapping another contract's by 80%
  or more).

**What a change does.**
- **Adding** a type creates its contract and its template, and changes nothing else. Records that already carry
  that `type` are validated by it from then on; the preview lists them first.
- **A change that only validates** may apply without editing records. A record the contract no
  longer accepts keeps its bytes and gets a diagnostic. Contract reordering can change the display
  default. Show affected records if changing status order or scope changes a display default or
  assigned protection. Contract edits cannot trigger lifecycle effects by themselves.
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
- 2026-11-27 · [[/AI report#Results]] · revenue grew 12% · cite:pk_7d2ewkcq4ab35f6exd2k/3f2a9c1e5b7d0a42 · "grew 12% year on year" ^e7k2m9
```

- the **wikilink**, readable and rewritten on rename; it MUST name a section or block that exists;
- **`cite:<target id>/<selector>`**: the target's id, which survives anything the wikilink does not, and the
  selector of the cited section (§11) when it was cited. Compare the clickable path against the id.
  Use `navigate` to check what the link opens. If it opens a different id, report `id-path-mismatch`
  with the expected id, actual id and observed path. Hold ambiguous navigation for review. The
  citation keeps its durable id, and any change to the visible link is an explicit repair. **Writing a citation to a note without an id first gives
  the note one**, as a verified step of the same plan (§12.2);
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
  It is **proposed** by default; a person may grant routine apply rights for that hub's scope (Core r15
  §6.2). The engine's run receipt (Core r15 §11.1) is the machine record; the `## Log` line is the one a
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
under an area is reachable from it by `projects` links (the engine's egress policy follows them, Core r15
§5). Folders never divide a vault by part of life, and no type is personal or professional.

**Recurrence.** The enabled `action` convention owns repeating task notes with an RFC 5545
`repeat` RRULE. On checked completion with an explicit applicable status, it creates one successor
with a fresh id and a `parent` link. The done task is kept. The Tasks plugin owns repeating checkbox
tasks. Each task has one recurrence owner. Where ownership overlaps or is unclear, plainkeep holds
its recurrence and asks the person to choose.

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
format has to account for. Host observations come from the real app (`proto/review6/`, `proto/review5/obsidian-linkfirst/`,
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

**Writes while Obsidian is open.** Its bridge owns plainkeep file commits. The bridge checks the
target and byte precondition at the host transaction (Core r15 §4.6). An absent or unreachable
bridge leaves an edit as a proposal when ownership is uncertain. Obsidian owns the inbound
rewrites from a native rename. Plainkeep checks the result after those writes.

The r11 unguarded `Vault.process` control moved unsaved typing to another paragraph in 10 of 10
trials on 1.15.1. Its save-then-transform trial used an earlier precondition. See Core r15 §9 and
[Page 27](../pages/27-review-response.md) for the checked route and its tests.

**What Obsidian rewrites, and what it does not.**
- An Obsidian property rewrite can reserialize the whole header: flow lists become block lists, quotes change, comments are
  dropped. Style changes can leave the semantic content hash equal while changing the bytes (§7). Numbers pass through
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

**Configuration and clutter.** Use the contract and template filenames in §§16 and 18. A Base
that selects notes by `type` can also select matching templates. Filter them in the Base or, with
the person's consent, add the approved template path to Obsidian's *Excluded files*. Links still
resolve. The earlier desktop fixture still offered excluded files in link suggestions. The
round-six library fixture dropped templates from Bases and kept the Templates command usable.

| Plugin or feature | Setting or behavior | Evidence |
|---|---|---|
| Core Templates | Use ID-free templates and empty optional values for insertion into existing notes (§18). | Native insertion and merge measured in `proto/review6/library/`. The round-seven 1.14.4 insertion had no id and a null status (`proto/review7/bridge/`). |
| Templater | Remove ids from creation templates. Use body-only snippets when adding to an existing record. Executable templates act as host code. | Templater 2.27.0 replaced a record id on insertion in the earlier desktop fixture (`proto/real/obsidian-mac/`). |
| Linter | Preserve ids, quoted scalars that need their quotes, anchors and frozen sections. Treat lint-on-save and bulk lint as competing edits. | Earlier Linter 1.35.0 tests measured a typical profile and timestamp writes (`proto/real/obsidian-mac/`). Other rule combinations remain untested. |
| Dataview | Filter configuration in the query. Handle absent or null stored status explicitly. Treat any DataviewJS writes as external edits. | Earlier Dataview 0.5.68 test rendered 14 blocks with zero file writes (`proto/real/obsidian-mac/`). |
| Tasks | Use repeating checkbox tasks in Tasks. The `action` convention owns repeating task notes (§26). | Compatibility rule. Live interaction untested. |
| Daily notes and Periodic Notes | Set the folder and filename for each period and use templates with matching `kind`. Use the ISO week-year convention (§26). | Core Daily notes measured in `proto/review6/library/`. Periodic Notes and longer periods untested. |
| QuickAdd | Use ID-free templates and quoted link values. Use a checked plainkeep action for a durable reference. Macros changing a note are external writes. | Compatibility rule. Untested. |
| Omnisearch | Apply its own filters for configuration. Plainkeep searches SQLite rows. | Compatibility rule. Untested. |
| Obsidian Git | Commit-only backup while plainkeep writes. Run pull, reset, checkout and merge outside those writes and use plainkeep preflight for tree changes (§8.2). Avoid `merge=union` on note headers. | Git on APFS measured in `proto/review6/names/`. The plugin integration is untested. |
| Excalidraw | Let the plugin write drawings. Verify link changes by opening the drawing after a rename. | Five reopen checks with Excalidraw 2.29.4 (`proto/real/obsidian-mac/`). |
| Properties and Bases | Treat property edits as host writes. Bases reads file properties. Check `.base` links after renaming and filter configuration in the view. | Two Properties edits and one Bases cell edit in round seven kept a quoted 20-digit number and the id text. A duplicate-key header showed no Properties and stayed unchanged. A native rename updated the dirty Markdown note and left the `.base` file unchanged (`proto/review7/bridge/`). Earlier `.base` limit measured in 12 renames (`proto/real/obsidian-mac/`). |
| Excluded files | Add the approved templates directory only with consent. Templates can drop from Bases and still appear in link suggestions. | Bases and insertion measured in `proto/review6/library/`; link suggestions and resolution measured in `proto/real/obsidian-mac/`. |

### 27.1 Host profiles and other editors

Part I's **safe-to-edit-anywhere** guarantee (§15) holds for every editor. Beyond it, each editor that people
use as a vault's main app is described by a **host profile**: the same fields for every host, so supporting a
new one is filling in a profile and running its tests, not a new section of this specification. Obsidian's
profile is this section (§27); Tolaria's is §27.2.

| Field | States |
|---|---|
| Version and evidence | The versions measured, the fixtures, and which rows are documented only (not run) |
| Title | Where the host takes a note's title from (file name, first heading, a property), and whether it renames files |
| Links | Its link forms and resolution, compared with `navigate` (§9.2); whether it rewrites links on rename |
| Properties | What its property editor rewrites (quoting, key order, list style, empty values) and which keys it reserves |
| Type definitions | Whether it has types, where it keeps them, and how plainkeep mirrors PKF contracts (§16) into them |
| Presentation | Which hints (§16) it reads, and its own presentation keys (`_` keys, §5) |
| Relations | Which link properties it treats as relations, and its inverse rules compared with §17 |
| Templates and new notes | Its template syntax and where new notes go, compared with §18 |
| Views | Its saved queries and views (Obsidian's `.base`, Tolaria's saved views), §19.2 |
| Assets | Where it puts attachments and pasted media (§10) |
| Agent writes | How an agent writes through it, and its precondition compared with the byte precondition (§7) |
| History and sync | Its Git and sync behaviour, compared with §§28 and 32.2 |
| Settings | The settings plainkeep recommends, as in §27 |

A profile is evidence, like §27: a row holds only for the versions it was measured on. The `interop` module
(Core r15 §6.6) applies a profile's mirrors; the conformance suite (§33) runs its fixtures.

Editors used beside a main app, rather than as one:

| Editor | How it fits |
|---|---|
| Typora 1.10.9 (run, `proto/real/gui-editors/`) | Keeps every byte outside the edited block (line endings, a missing final newline, trailing spaces, quotes, header formatting, link style) and keeps extended attributes; rewrites a lone-CR file to LF without its final line break. Saves by replacing the file, with a transient `name~.md`; autosaves when it loses focus. **Overwrites an external change made less than about a second before its save without asking**; later, it asks to reload, and its *Revert* answer can move the typed text into macOS Versions, outside the folder. Wikilinks are plain text |
| Cursor 3.24, VS Code family (Cursor run; VS Code not installed) | Keeps bytes and extended attributes and saves in place (the file is empty for under a millisecond); converts lone-CR files to CRLF. Refuses to save over any external change since its last read ("the content of the file is newer"); *Overwrite* drops the external change |
| vim (Apple vim 9.1, run, `proto/real/git-vim/`) | Writes in place under every `backupcopy` setting, keeps `.name.md.swp` beside the file, and drops extended attributes on every save |
| VS Code with Foam | A good Files editor: wiki, section and block links. Its own ambiguity rules can pick a different file, and generated link definitions must not override PKF identity (not run) |
| iA Writer, Zettlr | Compatible Markdown and frontmatter; their link-style options change bytes, which the engine re-reads (not run) |
| Logseq, Bear, Ulysses | **Conversions with a receipt** (not run) |
| GitHub, MkDocs, Quartz | **Targets of the portable export** (§32), with links checked for case (`spelling-differs`) |
| Craft, Notion, Anytype | Their documents live in the app's own database, not in files. **Conversions with a receipt** in both directions, never a host (not run) |

### 27.2 Tolaria

Tolaria (refactoringhq/tolaria, AGPL-3.0) opens any folder of Markdown files as a vault, with optional Git. This
profile is **documented, not run**: its rows come from Tolaria's concept pages read on 4 Dec 2026, and a fixture
run on a real install must confirm each before the plugin or `interop` relies on it.

| Field | Tolaria (documented) | What plainkeep does |
|---|---|---|
| Title | The first `# ` heading; the file name is separate. It can rename a new untitled note's file from its first heading, and has a manual rename-to-title action | PKF templates write `# {{title}}`, so heading and file name agree at creation. A Tolaria rename is a host rename (§13.5). Recommend leaving auto-rename on only for untitled notes |
| Links | Wikilinks resolve by file name or title | Compare with `navigate` in the fixture run. Until Tolaria opens the path form at the same note (the host agreement check of §9.3), a plainkeep write that depends on what Tolaria opens is held |
| Type definitions | Notes with `type: Type`, anywhere in the vault, named by their first heading; a value on a property is a default for new notes; a `template` key | `interop` MAY mirror each active contract as a Tolaria type note at `plainkeep/mirrors/tolaria/<name>.md`: a configuration path (§3.1), outside record targeting and never a person's note. The mirror is keyed by the contract `name`, and its heading is exactly `name`, the value records carry in `type`. `label` goes to `_sidebar_label`, and `icon`, `color`, `order`, `defaults` and the template to Tolaria's keys. Mirrors are created with no-replace, regenerated only while their bytes equal the last generated bytes, and otherwise offered as a diff (Core r15 §6.6). **Off until the profile is measured** |
| Type values | `type:` names the type; capitalized by convention (`type: Project`) | A record's `type` is the contract `name`, compared exactly. Whether Tolaria binds `type: project` to a type note headed `project` is the first fixture of the profile; until it passes, the mirror is preview-only |
| Presentation | `_icon`, `_color`, `_order`, `_sidebar_label`, `_width`, `_pinned_properties`, `_list_properties_display`, `_display` | Preserved as host keys (§5). The mirror fills the type note's keys from the contract hints |
| Relations | Any wikilink-valued key is a relation; built-in inverses for `belongs_to`/`has` and `related_to` | PKF relations appear as relations. Declared `inverses` (§17) are not shown by Tolaria; its backlinks cover them |
| Inbox | A workflow over unorganized notes, not a folder (criterion not documented) | No conflict |
| Assets | Pasted web images go to `attachments/` | Ordinary assets (§10) |
| Agent writes | An MCP server with `update_note` (whole note, optional modification-time guard) and append | A modification time is weaker than the byte precondition (§7). Writes from Tolaria's agents are external edits (§13.3): plainkeep re-reads them |
| History and sync | Built-in Git client: commit, pull, push, conflict resolution; a vault may be a subfolder of a repository | Git as carrier (§28.3) or as history (§32.2). With a carrier other than Git, do not also use Tolaria's pull/push in the carried folder |

---

# Part IV — Capabilities

A capability changes how a vault is stored or carried. An implementation that does not have a capability
the manifest lists opens the vault read-only (§4). An ordinary vault needs none: a carrier moves its files.
`replication` in carrier mode adds only what files cannot carry (§28.3).

| Term | Meaning |
|---|---|
| Member | One copy of the vault that takes part in replication: a device, or a server (§28.1) |
| Operation | One recorded intent: a put, create, move, delete, restore, resolve, revert, transition, propose or outcome (§28.2) |
| Encoding | How records of a type are stored: `files` (Part I) or `table` (§29) |
| Epoch | The vault's transition counter; every operation is made under one (§30) |
| Transition | A change of how records are stored or read: files ↔ rows, a format upgrade (§30) |

## 28. Capability `replication`

Copies of a vault (two machines, a phone, a server) converge. This capability fixes **what** copies record and agree
on. How they move it is the engine's.

**Two modes.** In `files_sync: carrier`, the default, a carrier (Obsidian Sync,
iCloud, Syncthing, Dropbox, git) carries the files and **owns them**: their bytes and their paths. plainkeep's log
carries only what files cannot: table rows and the state of features that live in the log (§28.3). In
`files_sync: plainkeep` (managed), the engine carries explicitly admitted records (§28.4).

### 28.1 Members

Each copy that replicates is a **member**, recorded in `plainkeep/members/<member-id>.md` with its kind
(device, server; an always-on server that agents reach is a *node*, Core r15 §11.2), its portable context id and its state, `active` or `retired`.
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

Each logged change is an **operation** in its author's log, `plainkeep/log/<member-id>/`. The operations are
`create`, `put`, `move`, `delete`, `restore`, `resolve`, `revert`, `transition`, `retire`, `join`, `propose` and
`outcome`.
- **`propose`** records a change a member asks another member to make: the target (an id; a path only when the
  proposal asks a person to choose the target), the byte hash the proposer read, the plan, the actor and the
  authority it was made under. A proposal changes no record by itself.
- **`outcome`** records what the **applying member** did with one proposal, named by the proposal's uid:
  `applied` (with the new byte hash), `rejected`, `stale` (the bytes differ) or `held` (with the reason). Exactly
  one active member is the applying member at a time, named in its member record (`applies_proposals: true`) and
  changed by an operation. Two members that both claim it fence proposal application until a person chooses.
  An `outcome` from any other member is refused and kept as evidence.
- **Changing the applying member.** The current applying member hands off: it stops applying, writes the outcomes it
  has, and writes a member-record operation that names its successor and its last outcome. The successor starts
  only after it holds that operation and every outcome up to it. A member that is lost cannot hand off. It is
  retired by the ceremony of §28.1, which fixes its frontier. Its proposals without an outcome within that frontier
  are held for a person to reconcile against the files, and are never applied again automatically. How to recover
  faster when the lost member cannot be reached is open (Core r15 §15).

- **An operation is identified by its uid: its dot `(member, counter)` and the hash of its canonical
  bytes.** Causal contexts name operations by uid. Identifying them by dot alone, as in 0.7, made two
  operations that shared a dot indistinguishable after a fork: two copies diverged while their digests
  reported agreement.
- Every operation carries the epoch it was made under (§30) and its **causal context**: the uids of the
  values it supersedes. A save, and a revert, supersede only the value they were made from.
  An identity resolution names the accepted hold evidence it addresses and the candidates it
  resolves (§12.3). Concurrent incompatible resolutions remain held until an explicit decision
  covers the competing choices.
- **The wire format is versioned** (Appendix C of Core r15): canonical bytes, maximum operation and segment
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

The carrier owns note and asset paths and bytes. It delivers creates, edits, moves and deletes.
Plainkeep logs table rows and feature state, including proposals and their outcomes, identity holds and resolutions, explicit
delete confirmations for known ids, module requests and revocations, membership and transitions.
A receiving peer reads Markdown changes from the carrier. It does not apply Markdown mutations
from the feature log.

A complete local scan can establish that a path is missing on this device. It cannot establish
deletion or absence elsewhere. A placeholder gives no evidence of the current header, id or deletion. A remembered id may
hold a local action while the file is unavailable. It cannot serve as the second observed
header in a shared contest.
An unreadable file is present and unreadable. A foreign file with the same id remains a candidate
in a contest. Conflicting or late carrier bytes remain as delivered until the person makes a
checked repair. A complete git conflict block in a body is reported as `conflict-markers`.

An identity hold persists through local absence. On receiving a resolution before its checked
header changes, keep the hold and wait for those headers. On receiving the headers first, keep
the hold until the resolution arrives. Require all named postimages and a single current keeper. A
  mismatch, unhydrated candidate or reused path keeps the hold open. An unlisted duplicate that
  arrives after confirmation reopens the hold. An
explicit delete confirmation reports the observed intent, never global removal. It cannot
authorize deletion of a file on a receiving peer.

A carrier has verified feature-log delivery only when a fresh peer with no local engine state
has rebuilt the expected state using segments and checkpoints obtained through that carrier.
Check the applied operation ids and resulting rows and feature state. Publication on the first
peer and a visible shared directory do not establish delivery. An omitted or unhydrated segment
leaves delivery unverified. The carrier may deliver a note while its feature state is still
missing. A Markdown citation is carried with its containing file and can be lost in a carrier
conflict.

Git used to keep the vault's **history** on a node is not a carrier (§32.2). Git branch switches are carrier events. Run the name preflight on both trees and the index
(§8.2). A Git merge policy must preserve conflicts that need a person's review. `merge=union`
can hide a header conflict by putting the second header in the body.

### 28.4 Managed mode: who carries what

In `files_sync: plainkeep` the engine carries operations and active file bytes through the log and
an object transport.
- **Admission is explicit.** A person approves which records enter the managed profile. Bundles are not admissible
  (`bundle-not-admissible`): they stay carrier files (§19.1). A preview
  lists them and assigns required ids where needed (§12.2). An existing or newly assigned id alone
  leaves the note outside the managed profile until approval. An admitted record has a verified id.
- **A causal base only from a writer that knew it.** A `put` carries the value it supersedes only when the engine
  or the bridge actually read that value. Finder, vim, git and every other writer that is not integrated never carry
  a base: their bytes become a sibling, never an overwrite. Looser rules ("the last bytes the engine saw") lost
  writes when a stale editor buffer saved, in 4 to 9 of 300 test histories.
- **Assets** travel as content-addressed objects: a file not yet fetched is *unavailable*, and is verified by size
  and digest when it is.

### 28.5 Managed mode: absence

The first managed profile logs a delete only for explicit intent. A checked delete command or a
bridge-confirmed user delete supplies the admitted id and observed causal bases. An id
outside the approved managed set cannot produce a managed tombstone. A stable absence, a missing
folder and a placeholder cannot create a tombstone. An old copy that reappears under a live
tombstone stays held for inspection. Restore or delete it through a checked operation.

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
  live values and rows, removal context, tombstones, membership, revocations, and identity holds
  with pending or verified resolution evidence.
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

Hold a copy the log does not explain. Authenticated move evidence can identify a managed stray
under the rules above. Scan counts and attention display are Core policy.

**Size** (S4). A plan's outbox spans as many consecutive segments as it needs, and a peer may apply part of a move
plan before the rest; each move is judged per note. A delete lists the hashes of the note's last 32 values and its
live siblings, not every hash ever seen.

### 28.10 Defaults that age out

Closing an attention item is engine policy. It changes no file, identity hold or replica state.
Each resolution or delete still requires its own explicit operation.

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
- `records(id, name, path, path_key, header, body, hash, rev, byte_hash, …)` with generated `type`, `kind` and
  `status` columns; a row's title is its `name`, as a file's is (§5). **Every row has an id** (§12). **Identity is enforced by the schema**: `id` is immutable,
  and the header's `id` is text and equals the row's.
- `path_key` is the collision key of the row's logical path (§8.2), unique across rows.
  The engine checks the same namespace against the file inventory before a write (Core r15 §4.3).
  A row-only record is an engine target by id. Its logical path is not a Markdown link target.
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

The canonical header remains the source for an exact value under an unknown key whose name
SQLite cannot address in a JSON path. In SQLite 3.42, an embedded double quote can make the
base exact view return NULL for a number that is present.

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

A token names the row id, placement, vault epoch and exact row byte precondition. Check it in
the SQLite write transaction. A change to the stored bytes or placement can invalidate it without
a change to semantic content. Refuse a stale token and return the current token. Replicated
operations follow the separate epoch and causal rules in §§28, 30.3.

For `byte_hash`, hash the stored SQLite TEXT fields in this order: `id`, `name`, `path`,
`path_key`, `header`, `body`, `hash`, `rev`. Start the SHA-256 input with the ASCII string
`pkf-row-precondition/1` followed by one zero byte. For each field append its UTF-8 byte length
as an unsigned 64-bit big-endian integer and then its UTF-8 bytes. Store the digest in lowercase
hex. Compute it in the transaction that writes the row. The SQL-readable token uses the
`pkt2.t` prefix and includes the digest. Recheck the id, placement, epoch and the exact stored
fields against the token before publishing a row edit.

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

**Links into rows.** A host cannot open a row. Moving files to rows therefore previews every inbound wikilink and
Markdown link to the records it moves, in bodies and in properties, and **refuses by default** while any exists. The
person may approve the listed links becoming `row-target-in-link` reports, recorded in the transition record
with each link. Storage is per type, so one record cannot be excluded while its type moves: the person repairs those
links first or does not convert the type. The preview also shows, for every bare link into the type, which note it
would open once the records leave the file inventory, and revalidates every inbound typed relation and durable
reference. Ids and citations are unaffected. Bundles never become rows (§19.1).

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
    By default it is all or nothing: anything in the closure that the engine's policy withholds (Core r15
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

### 32.2 History

**Git as history is separate from Git as carrier.** When another carrier (iCloud, Obsidian Sync, Syncthing) moves
the files, a Git repository MAY record the vault's history on one member, the node (Core r15 §11.2). That
repository:
- keeps its Git directory **outside the carried folder** (a separate `--git-dir`, or a working copy that only the
  node has). A `.git` folder inside a folder that iCloud or a sync service carries is not supported: the carrier
  would move a lock and object store that only Git may write;
- **only records**: it never checks out, resets, pulls into or merges into the carried folder. Restoring content
  from history is a plan that writes the chosen bytes through the write route (§13). Membership, the log and
  device state are restored by the backup protocol (§32.1), never from history;
- **commits from a pinned capture.** A commit follows steps 1–3 of §32.1: pin, capture each file, verify each
  capture against the pinned index hash, retry a bounded number of times, then fail loudly. The Git tree is built
  from the verified captures only, never by staging the live folder, so a carrier write between two files cannot
  produce a commit that mixes two states;
- **records local observations only** (§28.3). The commit message says so: "observed on <member> at <pin>". A file the
  node's complete scan finds missing is removed from the next tree. An unavailable file (a placeholder, an
  unreadable file) that history already holds keeps its previous blob, listed in the message as carried forward
  with the commit it came from. One that history never held is absent from the tree and listed as unavailable.
  Unavailable files never make the commit fail: this is where history differs from a backup (§32.1), which fails
  loudly;
- **attributes only what receipts match.** Changes that arrived through the carrier are committed first, in a
  commit with no run trailer. Then each agent run's changes are committed with `Plainkeep-Run: <run id>` and `Plainkeep-Actor: <actor>`
  trailers (§14.1), but only where the receipt's target, base hash and result hash match the captured bytes and the
  run finished inside the capture interval. Any other change is an observed change. Only the last commit of such a
  sequence represents the pin;
- respects `ignore` globs and never commits `.plainkeep/`.

**Pushing history is egress.** Before a push, the node checks everything the remote would receive, every
reachable commit and blob it does not already have, earlier versions and feature-log payloads included, against
the egress policy (Core r15 §5). If anything is withheld, the push is refused with the path and commit that reached
it. Approving a remote's address does not approve its contents.

When Git is the carrier (every copy is a clone), history and carrier are the same repository, and §28.3's Git
rules apply.

## 33. The conformance suite

Shipped with the format and normative.

- **Header and hash vectors** (`proto/review7/props/vectors.json`). Compare read branch, canonical
  values and body, semantic content hash, byte hash and semantic revision. Check narrow writes.
  The independent implementation is in `proto/review7/cleanroom/`. The 0.11 captures in
  `proto/review6/props/` supply earlier host reads and writes.
- **Link vectors** (`proto/review6/links/` and `proto/review7/links/`). Keep the saved host
  navigation and parse cases. Use round-seven cases for duplicate bare targets, explicit written
  paths, citation mismatch and ordinary-create impact. The pinned case table is `jscase.py`.
- **Name vectors** (`proto/review6/names/` and `proto/review7/links/`). Check the Unicode 16.0
  collision key, portability, generated link-safe components and the Git source/destination/index
  preflight. The saved APFS run records why the latter check includes the source tree.
- **Library** (`proto/review6/library/` and `proto/review7/library/`). Check type contracts,
  templates and the native journal fixture. Check activation, current preview inputs, lifecycle
  effects and initial payloads.
- **Carrier histories** (`proto/review6/carrier/`): 15 scenarios and 14 batches of 300 random histories over six
  modelled carriers. Round-seven checks are in `proto/review7/carrier/`. Live carrier verification requires a fresh peer (§28.3).
- **Checked writes and the bridge** (`proto/review7/write/`, `proto/review7/bridge/` and
  `proto/review6/bridge/`). Separate owner policy models from actual host runs.
- **Obsidian fixtures**: every vector above that names an Obsidian version is rerun on each new version before the plugin
  trusts it (§27).
- **Earlier vectors that still hold**: sections, anchors and projections, citations and drift, external ids, and the
  0.10 kit's Markdown link-extraction cases (`proto/review4/files/kit/`); its header-grammar, slug, name-scope and
  resolution vectors are replaced by the ones above.
- **Histories** with their expected outcome: operation logs (forks, rewinds, carrier exclusions, phone kills,
  compaction), managed-mode moves with late edits, write-owner races, transitions, backups under adversarial
  writers, canvas conflicts, review projections and drift cases (`proto/review4/`, `proto/review5/sync/`).
- **Table vectors**: Appendix B (`tables/2`) as executable DDL and all generated views
  (`proto/review7/tables/`), inbox requests
  with their expected outcomes, revision and external-id vectors.
- **Round-eight and round-nine vectors** (to be written with M2 and M5, normative once written): `pkf-tree/1` bytes
  (non-ASCII and invalid names, empty directories, execute bits, inferred modes, sort order, final LF, a comment-only
  change to a main file); bundle eligibility (forbidden, competing, nested, pending) and `bundle-main` targeting;
  creation order (type default, caller null status, reserved and undeclared defaults); `enum`/`set` grammar, `set`
  duplicates and order, `email`; inverse namespace in both arrival orders, `inverse-undeclared`, `inverse-shadowed`;
  `_` keys (a `_color` change alters the hash and leaves typed validation alone; a link only as a whole value);
  history entries for carried-forward and never-held unavailable files.
- **Export restore tests** for portable, backup and publish.
- **Real-host records** (`proto/real/`, `proto/review6/bridge/`), cited by the rules they ground.

## 34. Changes from 0.14

[PKF 0.14](pkf-0.14.md) records earlier changes. [Page 30](../pages/30-review-response.md) records the
decisions for this version, answering the [round-nine review](../pages/30-codex-review.md).

| Decision | Sections |
|---|---|
| R85. §16's creation order is the only one; a caller's null status falls back; defaults are unique and declared. | §§13.2, 16, 18 |
| R86. Inverses need a declared forward link; conflicts are order-independent and hold both contracts; stored inverse-named keys are `inverse-shadowed`. | §17 |
| R87. One value grammar for `enum` and `set`; `email` length in UTF-8 bytes. | §17 |
| R88. `pkf-tree/1` is byte-exact; unrepresentable names, ignored descendants and mounts hold whole-folder writes; dot entries are carried and checked. | §19.1 |
| R89. Bundle claims from outside wait as `bundle-pending`; un-bundling previews too; bare main names never target. | §19.1, Appendix A L5 |
| R90. The applying member hands off explicitly; a lost one is retired and its unknown outcomes are reconciled by a person. | §28.2 |
| R91. Bundles are not admissible to managed mode; type conversion with live links is all or nothing, with bare-link destinations previewed. | §§28.4, 30.1 |
| R92. History records unavailable files as carried forward or absent, labels commits as local observations, and attributes runs only on full receipt matches. | §32.2 |
| R93. Host-key links follow Appendix A's whole-value rule; Tolaria-dependent writes wait for its link agreement. | §§5, 27.2 |
| R94. The 0.11 library checker is a baseline; the new cases are normative vectors in §33. | §§21, 33 |

### 34.1 Reserved

Vault activation is defined in §4.

## Appendix A. The PKF Files rules (normative)

The shared conformance vectors are normative (§33) and settle disagreements between these rules
and the reference implementations. Round-six fixtures record earlier host behavior. Use the
round-seven cases for the changed rules in §34.

### H. The header

H1. **Location.** The header exists when the file's first line, after an optional byte-order mark, is exactly `---`
(ended by LF, CRLF or a lone CR). It ends at the first later line that starts with `---`, or that is `...`. Otherwise the
file has no header and its whole text is the body.

H2. **Reading.** The header text is read as YAML 1.2 with the core schema, as Obsidian reads it (§6.1). The result must be
a map; a list, a scalar or invalid YAML is `invalid-header` and the note has no properties. Duplicate keys:
`duplicate-key`, no properties.

H3. **Value model.** `null`; `true`/`false`; numbers as exact decimals (from the source text: `017` is 17, `0x1F` is 31,
`0o17` is 15, `1e3` is 1000, `12.50` equals `12.5`); text; lists of these. Convert non-text plain scalar keys as defined in §6.1. Other values are `unsupported-value`. Keep their source bytes and encode
them with the tag in C1 for hashing.

H4. **Diagnostics** (closed set): `invalid-header`, `duplicate-key`, `key-not-text`, `unsupported-value`,
`number-not-portable`, `header-after-bom`, `header-lone-cr`, `fence-not-exact`, `header-in-body`. The last four make the
header read-only for plainkeep's writes.

H5. **Writing** changes only the keys it edits: an edited key's lines are replaced in place, a new key is appended after
the last entry, a removed key's lines are deleted; every other byte (other lines, both fences, the line endings, the
body) is kept. Write block lists with two-space indentation and double quotes when a plain YAML
spelling would change the value or syntax. Quote the YAML 1.1 words `yes no on off y n` in any case.
Obsidian may later unquote them. Write non-portable numbers as quoted text and null as `key:`.

### C. Content hash, revision, external ids

C1. Strictly decode the file as UTF-8. On failure, report the file unreadable with reason
`invalid-utf8` and no header diagnostic. Return lowercase hex SHA-256 over the original bytes.
Otherwise locate the header under §6.1. A located unreadable header also uses the original bytes
and reports its header diagnostic. A readable empty header and a
file without a header supply the empty object. Otherwise use the readable map. Compute the semantic
content hash as lowercase hex SHA-256 of these concatenated bytes:

1. The map as canonical JSON, encoded in UTF-8. Sort object keys by unsigned UTF-16 code units and keep
   list order. Emit no syntactic whitespace. Escape quote and backslash, and escape U+0000–U+001F using
   the JSON short escapes for backspace, tab, LF, form feed and CR, or lowercase `\u00xx` for the rest.
   Emit other Unicode scalar values directly. Preserve Unicode in keys and values.
2. One LF byte (`0x0a`).
3. The body encoded in UTF-8. Change CRLF and lone CR to LF. Strip leading and trailing lines made
   entirely of ASCII spaces or tabs, including empty lines. The remaining lines keep every other
   byte and end with exactly one final LF. An empty body contributes zero bytes.

For a number, derive its exact decimal coefficient and exponent from the YAML scalar. Convert octal
and hexadecimal integers exactly. Treat all forms of zero as `0`. For any other number, remove
leading coefficient zeros and shift trailing coefficient zeros into the exponent. Let `d` be the
remaining digits and `e` the power of ten multiplying that integer. Set `a = len(d) + e - 1`.
Use fixed-point notation for `-6 <= a < 21`, placing the decimal point and zeros as needed. Otherwise,
write one digit, a point and the remaining digits if any, then `e` and the signed exponent `a` with
no leading zeros. A positive exponent has `+`. Prefix negative numbers with `-`. For example,
`-0.00`, `0x1F`, `12.50`, `1e-6` and `1e21` emit `0`, `31`, `12.5`, `0.000001` and `1e+21`.
Use this rule for portable and non-portable numbers. Never round the coefficient through a floating
point conversion or decimal arithmetic context.

Encode an unsupported value as `{"$unsupported":"source"}` with the value's source in place of
`source`. Use the unsupported YAML node's spelling from its first through its last token, including
its tag or anchor if present. Exclude the parent key, colon, sequence marker, space before the
first token, and any final YAML comment outside the node. Preserve spelling, indentation and
comment lines between the first and last tokens. Normalize line endings in this
source to LF and strip trailing ASCII spaces and tabs from each line. In a block sequence an
unsupported item uses the same tag in its list position. Encode a flow collection containing nested
nodes or other unsupported items as one unsupported value. An ordinary supported string goes through
JSON string encoding, so its value cannot equal this object.

C2. The semantic revision is lowercase hex SHA-256 of the NFC vault-relative path in UTF-8, one LF,
and the ASCII lowercase hex semantic content hash. The byte hash used in the byte precondition is
lowercase hex SHA-256 of the original file bytes, regardless of the content hash branch. File
instance evidence belongs to the byte precondition and is supplied by the host.

C3. External and derived ids follow §12.4. Use `pk_` and the first 20 characters of lowercase base32
with no padding, per RFC 4648, of
SHA-256(`"pkf-external-id/1"` `0x00` vault id `0x00` claim). Canonicalize the claim per §12.4.

### N. Names

N1. **Portable** (§8.1), per path component: no character in `< > : " / \ | ? *` or U+0000–U+001F, U+007F; in a note's
name and every folder component on its path also avoid `# ^ [ ] |` and `%[0-9A-Fa-f]{2}`. A name is not a Windows device name (`CON PRN AUX NUL COM0–COM9 LPT0–LPT9 COM¹ COM² COM³ LPT¹ LPT²
LPT³`, any case, compared on the part before the first dot); no leading dot; no trailing dot or space; at most 255 UTF-8
bytes; NFC. Path at most 1023 UTF-8 bytes; a warning above 200 UTF-16 code units. Diagnostic `name-unportable` with one
of `forbidden-character`, `link-delimiter`, `percent-escape`, `device-name`, `leading-dot`, `trailing-dot-or-space`, `too-long`, `not-nfc`.

N2. **Collision key**: NFC(full case fold(NFD(name))), Unicode's canonical caseless match (D145), with the pinned Unicode 16.0
tables. Two entries of one folder with equal keys: `name-collision`; in a git checkout also the entries of the index and of
the source and destination trees, checked before checkout. (NFC(fold(NFC(x))) splits 60 classes of canonically equivalent names in a 63,881-class sample;
D145 splits none. Python 3.12 ships Unicode 15.0, which misses 27 mappings this Mac's APFS applies.) (Link matching uses ECMAScript `toLowerCase` instead, §9.1: the two answer different questions.)

N3. **Names plainkeep writes** (§8.3): replace each forbidden character or percent escape with a space; collapse whitespace runs to one space;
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

As §9.3: reject bare duplicates before exact root matching. Then check explicit exact path, exact
relative path, unique name or unique aligned suffix with no string-suffix competitor. Markdown by
real path only; then the agreement check against L4 (`host-differs`). Reasons: `same-name`, `same-suffix`,
`unaligned-competitor`, `host-differs` (ambiguous); `no-such-name`, `no-such-path`, `outside-vault`, `bad-path`,
`not-aligned`, `needs-extension` (missing). Configuration is never a bare-name candidate. A bare name whose candidates include a bundle's main file never
targets, even when it is unique (`bundle-main`, ambiguous; §19.1). Written forms follow §9.4. An id action follows §12.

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
pattern also matches everything below a folder it matches (`Archive` == `Archive/**`). Dot folders and
reserved shared configuration (§3.1) cannot be ignored (`glob-ignored-reserved`). An ignored path is excluded from indexing, validation and every
plainkeep write, and still resolves as a link target.

### R. Result shapes (shared by the implementations and the vectors)

Header read: `{"properties": {key: value, ...} | null, "diagnostics": [[code, line], ...], "body": str}` with values as
JSON (numbers as exact decimal text in `{"n": "12.5"}`), unsupported values as `{"$unsupported": source}`.

Link occurrence:
```
{"kind": "header"|"wikilink"|"embed"|"link"|"image",
 "text": the parsed link text,
 "navigate": {"status": "resolved"|"unresolved"|"host-dependent"|"external", "path": path or null,
              "candidates": [paths, in Obsidian's ranking]},
 "target":   {"status": "resolved"|"ambiguous"|"missing"|"external", "path": path or null, "id": id or null,
              "candidates": sorted paths, "reason": null or a reason of L5},
 "warnings": sorted subset of spelling-differs, unresolved, id-path-mismatch,
 "fragment": "none"|"ok"|"broken-heading"|"broken-anchor"|"ambiguous-heading"|"not-checked"}
```

Inventory entry: `{"path", "kind": note|asset|config|ignored|symlink|other-volume, "id" or null, "type" or null,
"aliases": [...], "headings": [[level, text], ...], "blocks": [...]}`.

---

## Appendix B. The `tables/2` schema (normative)

Execute the fixed SQL below and the generated per-type views that follow, splitting statements at
a line containing only `;;`. Verify the resulting schema before enabling writes (§29.4). The table
check executes and queries each fixed and generated view.

```sql
-- PKF 0.15 capability `tables`, schema version tables/2. Execute this SQL and the generated
-- per-type views below, then set PRAGMA application_id = 1347110449
-- ('PKF1') and PRAGMA user_version = 1 (advisory: .dump drops them and changing them does not move
-- schema_version). Schema verification compares sqlite_master with a database built from these two
-- parts of Appendix B, and pkf_meta('profile') with 'tables/2'.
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
  byte_hash TEXT NOT NULL CHECK (typeof(byte_hash) = 'text' AND length(byte_hash) = 64
                                 AND byte_hash NOT GLOB '*[^0-9a-f]*'), -- engine row-byte precondition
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
  SELECT r.id, 'pkt2.t.' || m.value || '.' || r.id || '.' || r.rev || '.' || lower(hex(r.path)) || '.' || r.byte_hash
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


### Generated views

Generate both views for each table-backed type. Process types and their declared properties in
ascending Unicode code-point order. Use the table type name `[a-z][a-z0-9_]*` as `{type}`
and its SQL string literal as `{type_literal}`. Both projections start with `id, name, path, rev`.
Check the entire set of generated view names before activation. For example, table types `task` and
`task_exact` would both generate `t_task_exact`. Report the collision and hold the schema change.
Validate declared property names under the type contract grammar `[A-Za-z_][A-Za-z0-9_-]*`.
Reject a name that collides with a fixed projection column or another declared name under
SQLite's ASCII case-insensitive matching. This is part of table type validation. Preserve unknown
header keys in the row's canonical header.

For each declared property `p`, let `P` be the SQL expression `'$.' || json_quote(<literal p>)`.
Use the standard SQL string literal for `p` and the double-quoted SQL identifier as its output
alias. Build `{cols}` and `{exact_cols}` by appending a comma and one expression per property. A type
with no declared properties supplies empty lists.

- Convenience expression: `json_extract(header, P) AS <identifier p>`.
- Exact expression: the following SQL. An absent value and an explicit null return SQL NULL.
  The exact projection leaves number digits in text. The convenience projection can round.

```sql
CASE json_type(header, P)
  WHEN 'text' THEN json_extract(header, P)
  WHEN 'null' THEN NULL
  WHEN 'true' THEN 'true'
  WHEN 'false' THEN 'false'
  ELSE header -> (P)
END AS <identifier p>
```

```sql
CREATE VIEW "t_{type}" AS
  SELECT id, name, path, rev{cols}
  FROM records WHERE type = {type_literal}
;;
CREATE VIEW "t_{type}_exact" AS
  SELECT id, name, path, rev{exact_cols}
  FROM records WHERE type = {type_literal}
```
