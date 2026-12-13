---
doc: pkf-0.18-files
title: "PKF 0.18 · Files"
kind: spec
status: current
supersedes: pkf-0.17-files
date: 2026-12-13
---
# PKF 0.18 · Files

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **Replaces:** [Files 0.17](pkf-0.17-files.md)

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Records](pkf-0.18-records.md) · [Types](pkf-0.18-types.md) · [Inventory](pkf-0.18-inventory.md) · [Operations](pkf-0.18-operations.md) · [Hosts](pkf-0.18-hosts.md) · [Conventions](pkf-0.18-conventions.md)

**Files** is the part of PKF that every implementation needs and every other part builds on. It defines the vault as
**physical files**: the layout and the manifest, what a note is, how a header is found and read and how its bytes are
changed, the three hashes, names, the two link functions, files that are not notes, the folders outside the vault that
notes may refer to, sections and anchors, the byte-level life of a note, and the rules every extension and every
writer obeys. It defines the exact bytes a writer produces, both when it creates a note and when it changes one. What
those files *mean* as records (identity, assets, bundles, datasets, parts, collections, provenance) is
[Records](pkf-0.18-records.md); the two parts together own "what bytes represent". An A0 vault (a folder, a Git
repository) needs nothing from this part beyond what [Essentials](pkf-essentials-0.18.md) says; a tool that reads or
writes a vault for someone else needs all of it. This part carries two conformance claims, `files-read` and
`files-write` (§14). Its version line is **Files 0.18**. MUST, SHOULD and MAY follow RFC 2119. The appendices are
normative, and so are the vectors in the kit's `vectors/files/` ([Conformance §4](pkf-0.18-conformance.md)): where
this text and a vector disagree, that is a defect in the suite.

---

## 1. Scope

PKF is an open format for personal, organisational and agent-maintained knowledge, work and records: notes, research,
tasks, people, sources, media, drawings, procedures, prompts, skills, workflows and data. **A PKF vault is a folder of
Markdown notes as Obsidian keeps them, together with any other files the person keeps beside them**: notes named by
their titles, an optional header of properties, connected by wikilinks or Markdown links; images, PDFs, recordings,
canvases, data files and skill folders as ordinary files. The same vault may be a folder on a laptop, a Git
repository, or notes in a database with binaries in a bucket ([Suite §3](pkf-0.18.md)). Files describes it in the
folder form; [Inventory](pkf-0.18-inventory.md) defines the logical vault that every form encodes, and
[Storage](pkf-0.18-storage.md) and [Transfer](pkf-0.18-transfer.md) map that vault to the other forms without loss.

**Where Files sits.** PKF has three layers ([Records §2](pkf-0.18-records.md)): the **physical inventory** (entries,
bytes, paths, modes, digests), **semantic records** and **application contracts**. Files and Inventory own the first:
Inventory owns the set of entries and their encoding, Files owns how the bytes of each file are read, named, linked and
changed. Nothing in this part depends on a type, a contract or a module.

**Goals.** Readable without tools; parseable without a bespoke SDK; identical in meaning whether Obsidian, plainkeep,
another editor, a script or an agent wrote it; usable from the first note without knowing the format; safe for agents
to change; the same vault at every adoption level, A0 to A5; ordinary files stay ordinary (opening a folder enrolls,
renames and writes nothing).

**Non-goals.** A fixed taxonomy; a naming scheme of its own; a universal schema of every domain's properties
([Records §2](pkf-0.18-records.md)); a query language for people (programs use [Query](pkf-0.18-query.md); saved views
are [Query §7](pkf-0.18-query.md)'s); an execution runtime; deciding what is private; access control
([Records §3](pkf-0.18-records.md)).

**What Files does not define, and where it is.**

| Topic | Part |
|---|---|
| What a record is; representations; ids, contested ids, external and derived ids; asset records; bundles and packages; datasets; parts, selectors and annotations; collections; actors and provenance; portable semantic state under `plainkeep/` | [Records](pkf-0.18-records.md) |
| Type notes, datatypes, the value grammar, defaults and the creation order of values, templates and generated names, type versions | [Types](pkf-0.18-types.md) |
| Contracts, bindings, packs and the lock | [Contracts](pkf-0.18-contracts.md) |
| Filtering and ordering records; saved views | [Query](pkf-0.18-query.md) |
| Reading, previewing and submitting changes; the three checks; outcomes; proposals; receipts | [Operations](pkf-0.18-operations.md) |
| The logical vault, `pkf-tree/2`, the folder encoding, host state, what a round trip keeps | [Inventory](pkf-0.18-inventory.md) |
| Revisions, where bytes are placed, publication, the decoded index | [Storage](pkf-0.18-storage.md) |
| Copy, move, archives, snapshots, backups, restore | [Transfer](pkf-0.18-transfer.md) |
| Independent changes between folder replicas; carriers | [Replication](pkf-0.18-replication.md) |
| Live co-editing | [Collaboration](pkf-0.18-collaboration.md) |
| What Obsidian, Git, other editors, mdbase tools and agent hosts do with these files, measured | [Hosts](pkf-0.18-hosts.md) |
| `knowledge`, `action`, `media`, `agent`, `collection` (and `evidence`, deferred) | [Conventions](pkf-0.18-conventions.md) |
| Device state, the index, the write owner, providers, modules | [Core r18](../engine/core-r18.md) |

Files depends on no other part. A rule of another part that changes how a file's bytes are read is a defect.

## 2. Terms

| Term | Meaning |
|---|---|
| Vault | A folder of notes and other files. Any folder is one; a manifest records activation (§4) |
| Note | A Markdown file in the vault outside dot names and `ignore` globs (§§3.3, 5) |
| Record | An independently addressable unit of meaning. Every note is a record of the representation `document` unless Records says otherwise; a **typed record** has an active type, an **identified record** an id ([Records §3](pkf-0.18-records.md)) |
| Header | The optional YAML block at the top of a note, between two lines that are exactly `---` (§6.1, App. H1) |
| Property | A key and value in a note's header (§6) |
| Body | Everything in a note after its header, or the whole note when it has none (§6.2) |
| Asset | A file in the vault that is not a note and not configuration (§10) |
| Configuration file | A file under `plainkeep/` (or in the approved templates folder) that an enabled feature defines (§3.1) |
| External root | A folder outside the vault that the manifest declares by a portable name, so notes can refer to files in it (§10.4) |
| Raw hash | The SHA-256 of a file's bytes (§7.1) |
| Content hash | The codec-versioned hash of what a note means, independent of any host (§7.2) |
| Tree hash | The `pkf-tree/2` hash of a set of entries: a bundle or a whole vault (§7.3; [Inventory §3](pkf-0.18-inventory.md)) |
| Byte precondition | The evidence a write carries that the bytes it was computed from are still on disk (§7.4) |
| Section | A heading and its own text, up to the next heading of any level (§11) |
| Feature | A part of the suite the vault's manifest enables: `types`, `contracts`, a convention, a representation or a native layout (§4) |
| Host | A program that opens the vault as its own: Obsidian, another editor, a Git host, an mdbase tool, an agent host. A **host profile** records what it does, measured ([Hosts §1](pkf-0.18-hosts.md)) |
| Writer | Any program that writes a vault's files: an editor, a script, an agent, plainkeep |
| PKF writer | A writer that claims `files-write` (§14.1) |
| Actor | Who did something: a person, an agent or a process ([Records §10](pkf-0.18-records.md)) |
| Carrier | A service that carries a vault's files between copies: Obsidian Sync, iCloud, Syncthing, Dropbox, Git ([Replication §8](pkf-0.18-replication.md)) |
| Physical inventory | Every entry of the logical vault with its exact path, kind, size and raw hash ([Inventory §2](pkf-0.18-inventory.md)) |
| Inventory of notes and assets | The paths links resolve against (App. L3) |
| Namespaced id | A reverse-DNS identifier such as `org.plainkeep.contract.asset` (§13.2) |
| Adoption level | A0 (files) to A5 (hosted service), reference configurations ([Suite §3](pkf-0.18.md)) |

Proposals, receipts and outcomes are defined in [Operations](pkf-0.18-operations.md); contexts and device state in
[Core r18 §3](../engine/core-r18.md); replicas in [Replication §2](pkf-0.18-replication.md).

## 3. Vault layout

```
Home.md                any note may be the home page; none is required
<your folders>/        notes, assets, skill folders and datasets, organised as the person likes
templates/             Obsidian's templates folder (its name is Obsidian's setting)
plainkeep/             shared PKF files after activation (§3.1): travels with the vault
.plainkeep/            this device's state, when it may live here (§3.2): never travels
```

**The folders are the person's.** PKF prescribes no folder at all. A type says where plainkeep *creates* new records
of that type ([Types §3](pkf-0.18-types.md)); nothing is ever moved because of its type, its representation or its
contract, and a note may live anywhere.

**Root files.** Plainkeep writes nothing at the vault root outside `plainkeep/` and `.plainkeep/`, except a file that a
host profile defines and the person approves in a preview: `mdbase.yaml` ([Hosts §5](pkf-0.18-hosts.md)), `AGENTS.md`
and `.gitattributes` ([Hosts §3](pkf-0.18-hosts.md)). Until it is approved, a file of that name is the person's, read
like any other file; afterwards it is regenerated only while its bytes still equal the bytes last generated. When the
vault is also a Git repository, an approved project-scope skill projection writes `.claude/skills/<name>/` or
`.agents/skills/<name>/` at the root ([Hosts §6](pkf-0.18-hosts.md)): dot folders, host state, never notes and never
recognised as bundles, written only with an install approval.

### 3.1 `plainkeep/`: shared by every copy

```
plainkeep/
  vault.md                   the manifest (§4)
  types/                     one type note per type, `<name>.type.md` (Types §3)
    versions/                type-note snapshots, `<name>@<version>.type.snapshot` (Types §9)
  contracts/                 installed contract artifacts, immutable, pinned by digest (Contracts §§2, 7)
  bindings/                  bindings from local types to contracts (Contracts §3)
  packs/                     the pack lock `lock.json`, pack baselines and migration records (Contracts §7)
  views/                     portable saved views (Query §7)
  identity/
    tombstones/              external-id tombstones (Records §11)
    resolutions/             resolutions of contested ids (Records §§4, 11)
  proposals/                 proposals and their per-step outcomes (Operations §6)
  modules/                   one request per module the vault asks for (Records §11)
  mirrors/<host>/            generated host files, with a host profile's mirror (Hosts §1)
  log/, members/             replication state that must travel, where Replication defines it (Replication §2)
```

- Shared configuration that plainkeep writes lives under `plainkeep/`. Before activation an existing folder of that
  name has the same meaning as any other ordinary folder.
- A confirmed manifest activates the **configuration lookup role** under `plainkeep/`. Preview that role for every
  existing file in the directory. Interpret a file as PKF configuration only if an enabled feature defines that path
  (the table below). Preserve unclaimed files byte for byte and leave their properties alone. The configured template
  directory takes the configuration lookup role when its feature and inventory are approved. A file in that directory
  becomes a PKF type template when a confirmed active type note names it. The other files remain native templates.
- Configuration files are visible to Obsidian, which still resolves links to them. Plainkeep addresses them by path
  and excludes them from bare-name action targeting and same-name diagnostics (§§8.2, 9.3). Type notes use
  `<name>.type.md` and library templates use `<Name> template.md` ([Types §§3, 7](pkf-0.18-types.md)).
- **Everything under `plainkeep/` travels.** It is part of the vault at every adoption level: every transfer, take-out
  and import keeps it byte for byte, pending proposals, tombstones and resolutions included
  ([Inventory §5](pkf-0.18-inventory.md)). Its state class is `portable-semantic`
  ([Records §11](pkf-0.18-records.md)).
- **Nothing operational goes here.** Receipts, acknowledgements, cursors, leases, journals, caches, indexes and
  credentials are never written under `plainkeep/`; they are device or service state (§3.2,
  [Records §11](pkf-0.18-records.md)).
- **PKF JSON files** under `plainkeep/` (contracts, bindings, views, identity files) are UTF-8 JSON. A writer that
  creates or rewrites one writes the canonical JSON file form of App. C7 and keeps every member it does not change,
  including members it does not know (§13.1).

Who defines each path, and when it is configuration:

| Path | Defined by | Configuration when |
|---|---|---|
| `plainkeep/vault.md` | §4 | it satisfies §4's recognition |
| `plainkeep/types/<name>.type.md`, `plainkeep/types/versions/**` | [Types §§3, 9](pkf-0.18-types.md) | `types` is enabled |
| `plainkeep/contracts/**`, `plainkeep/bindings/**`, `plainkeep/packs/**` | [Contracts §§2–3, 7](pkf-0.18-contracts.md) | `contracts` is enabled |
| `plainkeep/views/**` | [Query §7](pkf-0.18-query.md) | the manifest is recognised |
| `plainkeep/identity/tombstones/**`, `plainkeep/identity/resolutions/**` | [Records §11](pkf-0.18-records.md) | the vault's identity namespace is active ([Records §4](pkf-0.18-records.md)) |
| `plainkeep/proposals/**` | [Operations §6](pkf-0.18-operations.md) | the manifest is recognised |
| `plainkeep/modules/<name>.md` | [Records §11](pkf-0.18-records.md) | the manifest is recognised |
| `plainkeep/mirrors/<host>/**` | [Hosts §1](pkf-0.18-hosts.md) | the person approved that profile's mirror |
| `plainkeep/log/**`, `plainkeep/members/**` | [Replication §2](pkf-0.18-replication.md) | Replication defines them and the vault uses it |

### 3.2 `.plainkeep/`: this device only

**Rule: every file that the format or an engine produces or uses only on this device is device state, and device state
never travels.** It is never replicated as files by a carrier, never committed to Git, never part of a transfer, a
take-out, an import or a tree hash, and never published ([Inventory §2](pkf-0.18-inventory.md)). A copy of device state
made by another device (copied by a service, or restored from a backup) is never opened as this device's.

**It is not a cache.** Indexes and caches in it can be rebuilt from the files (state class `rebuildable`). Some device
state cannot: unfinished plans, receipts not yet published, outcomes a device has not yet reported, a replica's bases
(state class `operational-recovery`). It is backed up separately ([Core r18 §13](../engine/core-r18.md)) and never
deleted to "clean up". State classes are [Module SDK §7](../engine/module-sdk-1.md)'s.

**Where it lives is Core's choice**, made from what the system reports about the vault's folder (never guessed from its
path) and explained to the person the first time setup needs to write it ([Core r18 §3](../engine/core-r18.md), which
holds the placement rules, contexts and volume tests). Whatever the placement, these constraints hold:

1. Device state lives inside the vault folder, as `.plainkeep/`, only when every service that replicates the folder is
   **positively known to exclude it**, and no tool that routinely cleans the folder removes it.
2. **In a Git working tree it never lives in the working tree.** A `.gitignore` entry alone is not enough:
   `git clean -x` and `git clean -X` delete ignored files, `.plainkeep/` among them, without any sign, and tools that
   copy a working tree (archives, sync clients, other editors' backups) do not read `.gitignore`. It lives in the
   per-worktree Git directory or outside the vault.
3. **On iCloud Drive it always lives outside the vault.** iCloud uploads dot-folders, and its exclusions work only if
   they exist before the folder's first upload: excluding a folder that was already uploaded deletes it from the
   server, and so from every other device (3 of 3 in the test).
4. No database file ever lives in a replicated folder, and no engine state lives on a FAT32 or exFAT volume
   (measurements in [Core r18 §3](../engine/core-r18.md)).

Obsidian neither shows nor indexes dot-folders, and Obsidian Sync never syncs them.

### 3.3 What the tree contains

- **Dot names are hidden and reserved.** Files and folders whose names start with a dot are never notes or assets. This
  covers the `._<name>` companions macOS writes on FAT and exFAT volumes, which every reader and every inventory of
  notes and assets MUST ignore, and `.obsidian/`, `.trash/` and `.git/`. Whether a transfer carries dot entries as
  host state, and how a bundle declares the dot files its package needs, are
  [Inventory §2](pkf-0.18-inventory.md)'s and [Records §6](pkf-0.18-records.md)'s rules, not this one.
- **`ignore` globs** in the manifest (§4) exclude paths from indexing, validation and every plainkeep write. An ignored
  note is still a link target, as Obsidian's *Excluded files* are: ignoring never changes where a link goes (App. I).
  Ignoring never removes a file from the vault: Inventory carries ignored files like any other.
- **Discovery never follows** a symbolic link, a Windows reparse point, or a mount point onto another volume; each is
  listed and reported, and nothing is read through it (App. L7).
- **Names are read from the file system**, as stored. A name in NFD (as some tools write on macOS) is reported (§8.1)
  and never rewritten; Obsidian lists it under its NFC spelling, so a check that reads names from Obsidian's file list
  misses it (`proto/review6/bridge/`).
- **Scratch files are not notes.** Editors leave scratch files beside a note while saving (§12.7), and checked writers
  leave `.<name>.pkf-<16 hex>.tmp` ([Operations §2](pkf-0.18-operations.md)); these names are never notes or assets.
- **Finding a vault.** Open any folder as a vault. Use its PKF manifest only when it satisfies §4.
- **Two inventories.** The **inventory of notes and assets** (App. L3) is what readers resolve links against. The
  **physical inventory** (every entry with its exact path, kind, size and raw hash, empty directories included) is what
  Inventory encodes and Transfer moves ([Inventory §2](pkf-0.18-inventory.md)). Every note, asset and configuration file
  is in both.

## 4. The manifest: `plainkeep/vault.md`

**Opening a folder writes nothing.** No manifest, folders, settings or note edits. A writer creates the manifest with
the person's consent when activating PKF identity or a feature that needs shared configuration.

**Recognition.** A file at `plainkeep/vault.md` is a manifest when its header (§6) is a readable map with `type: vault`,
a valid vault `id` (the form of [Records §4](pkf-0.18-records.md)), and either `format: pkf` with a `suite` value, or (a
manifest written before 0.16) a `format` whose value is a PKF version string such as `"0.15"`, which is then its
suite. A file at that path that fails recognition stays as found, is reported (`manifest-unrecognized`) and blocks
activation there until the person resolves the collision. A recognized manifest whose suite the implementation cannot
write opens under the write fence of §13.

```yaml
---
type: vault
id: pk_vf2c4kaa7dqe5bjc2d4m
format: pkf
suite: "0.18"
features:
  - types
  - contracts
  - knowledge
  - action
  - media
  - dataset
  - agent-skills
templates: templates
links: wikilink
roots:
  - "files: ~/files"
ignore:
  - "Archive/Old export/**"
owner: human:tamas
timezone: Europe/Budapest
language: en
---
What this vault is for, in a few sentences, for any reader or agent.
```

The manifest is a note: its header follows §6, so every value is flat (text, a number, a boolean, null, or a list of
these). Keys:

| Key | Required | Meaning | Default |
|---|---|---|---|
| `type` | yes | `vault` | — |
| `id` | yes | The vault's id, `pk_` plus 20 lowercase base32 characters. It scopes every saved reference and every derived id ([Records §4](pkf-0.18-records.md)) | — |
| `format` | yes | `pkf` | — |
| `suite` | yes | The PKF suite version the vault was written for (`"0.18"`), quoted so YAML reads it as text ([Suite §7](pkf-0.18.md)) | — |
| `features` | no | The features the vault uses (below), each a name or `name@version` | none |
| `templates` | no | The templates folder, the one Obsidian's core Templates plugin uses | `templates` |
| `links` | no | `wikilink` or `markdown`: the form writers use for a new body link (§9.4) | `wikilink` |
| `roots` | no | Declared external roots, one `"<name>"` or `"<name>: <location>"` string each (§10.4) | none |
| `validation` | no | `error`, `warn` or `off`: how single-record validation failures act on a write ([Operations §5](pkf-0.18-operations.md)). Safety and request failures always block | `error` |
| `ignore` | no | Globs (App. I) | none |
| `files_sync` | no | `carrier`: a carrier, or nothing, moves the files ([Replication §8](pkf-0.18-replication.md)). The 0.16 value `plainkeep` (managed mode) and the 0.17 value `live` (cross-member live-document replication) are retired: a vault that names either opens read-only with `feature-unsupported` | `carrier` |
| `retire_after` | no | Kept as found; its meaning, if any, is [Replication §2](pkf-0.18-replication.md)'s | — |
| `owner` | no | An actor ([Records §10](pkf-0.18-records.md)), or an organisation `org:<name>`. Descriptive only: never access control ([Records §3](pkf-0.18-records.md)) | none |
| `timezone` | no | An IANA zone: what "today" means for daily notes, due dates, freshness and schedules, and the default zone a query captures ([Query §2](pkf-0.18-query.md)) | none: each implementation uses its own zone and states which |
| `language` | no | A BCP 47 tag | none |

Unknown keys are kept, like any unknown key (§5). A key whose value does not have the form above is
`manifest-value-invalid`: it is read as absent, its default applies, and a write that would depend on its value (a new
link under `links`, a reference through `roots`) is held until the person fixes it.

**Features.** Each item of `features` is a **feature name**, optionally followed by `@` and the version of the part
that defines it (`knowledge@0.18`; a bare name means the suite version). A feature name is either a suite name,
`[a-z][a-z0-9-]{0,63}`, or a namespaced id (§13.2) for a feature a published extension defines. An item of another form
is `manifest-value-invalid`. The suite defines these feature names:

| Feature | What it turns on | Defined in |
|---|---|---|
| `types` | Type notes and typed validation | [Types §2](pkf-0.18-types.md) |
| `contracts` | Installed contracts and bindings | [Contracts §2](pkf-0.18-contracts.md) |
| `knowledge`, `action`, `media`, `agent`, `collection` | The conventions; `evidence` when it ships | [Conventions](pkf-0.18-conventions.md) |
| `dataset` | The read-only `dataset` representation | [Records §7](pkf-0.18-records.md) |
| `dataset-row` | Keyed dataset rows as records (experimental) | [Records §7](pkf-0.18-records.md) |
| `agent-skills` | Recognising the Agent Skills native layout as bundles | [Records §6](pkf-0.18-records.md), [Hosts §6](pkf-0.18-hosts.md) |
| `replication` | Kept from 0.17 where [Replication §2](pkf-0.18-replication.md) defines it | [Replication §2](pkf-0.18-replication.md) |

A native layout (`agent-skills`) is the one kind of host profile that appears in `features`, because it changes which
folders are records. Every other host profile describes a program, not the vault: it is never a feature. A manifest
written for 0.15 may list `obsidian@0.15`; a 0.16 or later reader treats that entry as naming the Obsidian host profile
([Hosts §2](pkf-0.18-hosts.md)) and reports it once as `feature-unsupported`. 0.17's reserved names `records` and the
writable-bundle capability are retired: a vault that lists `records` opens read-only (`feature-unsupported`), as it
did in 0.17.

**Activation.** A manifest records the vault's PKF identity boundary and the enabled features. In an ordinary vault with
no recognized manifest, existing `id`, `type` and `status`, and the keys Records gives meaning to (`file`,
`representation`, `annotates`, `collection`, `item`, `items`, `view`, `bundle_main`, `provenance`, `external_ids`), are
ordinary properties, even when a value happens
to look like a PKF id, a type or a link. The states after activation are:

| Existing data | When PKF interprets it |
|---|---|
| Note `id` | After consent to activate the vault's PKF identity namespace ([Records §4](pkf-0.18-records.md)). Every recognized id is read from the approved header. Report malformed (`id-malformed`) and duplicate (`id-contested`) values |
| Note `type` | When `types` is enabled and the type has an active type note. Activating or installing a type note previews every note it would validate ([Types §2](pkf-0.18-types.md)) |
| Note `status` | When an active type note interprets it for the record's kind ([Types §5](pkf-0.18-types.md)). An unrecognized status stays in the file and is diagnosed |
| Records keys (`file`, `representation`, `annotates`, `collection` with `item`, `items`, `view`, `bundle_main`, `provenance`, `external_ids`) | When the manifest is recognized; `representation: dataset` when `dataset` is also enabled ([Records §§3–9](pkf-0.18-records.md)) |
| Folders that would become bundles | A type note's `bundle` key under `types`, a bundle descriptor, or a native layout under its feature ([Records §6](pkf-0.18-records.md)). The preview lists every such folder |
| Type notes with `implements`; files under `plainkeep/contracts/` and `plainkeep/bindings/` | When `contracts` is enabled ([Contracts §2](pkf-0.18-contracts.md)) |
| Existing templates directory | When the feature using it is enabled and the person approves the directory and its inventory, its files take the configuration lookup role. A template becomes a PKF type template only when an approved active type note names it |
| Existing `plainkeep/` | Preview and approve the directory's configuration lookup role when publishing the manifest. Only paths named by enabled features supply configuration (§3.1) |
| Declared `roots` | When the person binds each root on a device (§10.4). Until then references through it are reported, never resolved |

Before confirmation the writer MUST present every note whose meaning, validation, lookup or role would change, including
same-spelling keys from another system, malformed and duplicate ids, existing type notes, existing template files and
folders that would become bundles. Show proposed writes and any conflicting destination. The person may select another
template path, exclude data using `ignore`, explicitly resolve collisions, or defer activation. The confirmation
applies to what was previewed. If the affected inputs change, show a new preview. Preserve existing notes byte for byte
unless the person also approves a specific edit. Plainkeep can activate identity when an explicit operation first needs
a durable id ([Records §4](pkf-0.18-records.md)). That operation includes any necessary activation in its preview and
verifies the id before it writes a reference.

**Changing the suite.** Raising `suite` (for example from a 0.17 manifest to `"0.18"`) is an activation: its preview
lists every note whose reading or interpretation changes under the new suite, and the manifest is rewritten only after
confirmation ([Suite §7](pkf-0.18.md)). From 0.17 to 0.18 no note's bytes are read differently by Files; the preview
lists notes that carry a key Records 0.18 newly interprets (`representation`, `annotates`, `collection` with `item`),
type notes whose `implements` key Contracts now interprets, `external_ids` pairs whose system is now scoped by account
([Records §4](pkf-0.18-records.md)), and a `files_sync: live` value. (From 0.15 to 0.16 the preview listed every header
that a 0.15 reader closed at a line other than exactly `---`, which became `fence-disputed`, App. H1.) A reader MUST
read a vault written for an earlier 0.x suite and report what it could not interpret.

**What an implementation may write** to a vault depends on the suite, the features and the extensions it supports;
that is the write fence of §13.

## 5. Notes

**Every Markdown file is a note.** A `.md` file outside dot names, `ignore` globs and configuration is a note, whatever
it holds: an empty file, a file with no header, a file with an unreadable header, a file that is not valid UTF-8.
Nothing enrolls it, renames it, moves it or adds to it when it appears. Every note is also a record
([Records §3](pkf-0.18-records.md)): a bare note is returned to a program without gaining an id, a type or a header.

A note is a **path**, a **header** (its properties, possibly none) and a **body**.
- **Header**: an ordered map from keys to values, read by the value model of §6.1.
- **Body**: Markdown text (CommonMark plus wikilinks, embeds and block anchors), §6.2.

**Core properties.** None is required by Files. Each has one defining part:

| Key | Meaning | Defined in |
|---|---|---|
| `type` | Names a type. Without the `types` feature, or without that type note, it is an ordinary property (Types reports `type-absent`) | [Types §3](pkf-0.18-types.md) |
| `id` | A durable identifier in a vault with active PKF identity. Form `pk_` + 20 lowercase base32 characters | [Records §4](pkf-0.18-records.md) |
| `type_version` | The type version a record was written or migrated under | [Types §9](pkf-0.18-types.md) |
| `kind`, `status` | An active type's subtype and explicit lifecycle state. A type with no statuses has no lifecycle: `status` on its records is an ordinary property, and nothing is displayed for it | [Types §§3, 5](pkf-0.18-types.md) |
| `aliases`, `tags`, `cssclasses` | As Obsidian uses them: other names for search and suggestions (they never resolve a link, §9), facets, styling | here |
| `created`, `updated` | Dates or datetimes | here |
| `description` | One sentence | here |
| `author` | An actor | [Records §10](pkf-0.18-records.md) |
| `external_ids` | Identifiers of this record in other systems, namespaced by account | [Records §4](pkf-0.18-records.md) |
| `derived_from`, `generated_by`, `provenance` | Provenance, written by the engine on generated records | [Records §10](pkf-0.18-records.md) |
| `file`, `media_type`, `bytes` | An asset record's original, its IANA media type and its size | [Records §5](pkf-0.18-records.md) |
| `items`, `view` | A manual collection's members, in order; a dynamic collection's saved view | [Records §9](pkf-0.18-records.md) |
| `representation`, and the keys Records reads with a marker key | A note's representation; a dataset descriptor (`schema`); a bundle descriptor (`bundle_main`); annotations (`annotates`); membership records (`collection` with `item`) | [Records §§3, 6–9](pkf-0.18-records.md) |

The **title** of a note is its file name without `.md`, as Obsidian shows it (a bundle's title is its folder name,
[Records §6](pkf-0.18-records.md)). A `title` property and a first `# ` heading are the person's content; plainkeep
indexes them for search and never derives a name from them after creation.

Unknown keys MUST be preserved by every writer and MUST NOT make a note invalid. Where a new key comes from an extension,
§13.2 says how it is named.

**Host keys.** A key whose name starts with `_` (`_icon`, `_color`, `_order`, `_display`) belongs to the host that wrote
it: an editor's display settings, such as Tolaria's ([Hosts §4](pkf-0.18-hosts.md)). PKF defines no `_` key and gives
none a meaning. Their effects are fixed:
- every writer preserves them, and the codec reads them like any other key (§6). Structural faults in them (a duplicate
  key, an unreadable value) are reported as for any key;
- the content hash covers them (§7.2), so a host-key change is a content change. A review projection (`vp2`, §11)
  covers them too: a changed `_color` shows the review as not current. A later projection version may leave them out;
  `vp2` does not;
- a host key's value that is a link under App. L1's header rule (the whole value, or a whole list item, is one wikilink;
  `_display: "see [[Topic]]"` is text) is a link occurrence for `navigate` (§9.2), as Obsidian and Tolaria see it, and
  is shown by backlinks. It is never a typed relation, never produces an inverse ([Types §5](pkf-0.18-types.md)) and
  never authorizes an action (§9.3);
- a type note never declares, requires or defaults a `_` key (Types reports `reserved-key`), a contract never maps one
  ([Contracts §3](pkf-0.18-contracts.md)), and typed validation ignores them.

## 6. Properties

### 6.1 The header and its value model

**Where the header is.** A header opens on the first line of the file when that line is exactly `---`, ended by LF or
CRLF (a byte-order mark before it is set aside). It closes at the **first later line that is exactly `---`**, ended by
LF, CRLF or the end of the file. Nothing else closes a header: not `...`, not `--- ` with trailing space or tab, not
`----`, not `---x`. A file without both an opener and a closer has no header, and its entire text is the body. For
example, a leading blank line, an opener with trailing space, or an opener ended by a lone CR prevents header
recognition. App. H1 defines this exactly.

**Disputed fences.** Hosts read more liberally: Obsidian's metadata cache (what its Properties view shows) closes a
header at the first line that *starts with* `---` and accepts a lone CR as a line ending; YAML front-matter readers such
as Jekyll's also close at `...`. Where such a reading would find a different header than PKF's rule (closing earlier, or
finding a header where PKF finds none), the file is **`fence-disputed`**: it is read with PKF's rule, held for
structured edits, hashed by its raw bytes (§7.2), and reported. Every file a PKF writer writes uses exact fences, so it
is never disputed. The liberal reading is pinned in App. H1, so whether a file is disputed is the same for every
implementation, whatever host is installed. The fixture matrix that measures real hosts is App. H1's; until it runs,
host results are `staged`, and Obsidian's observed behaviour is recorded in [Hosts §2](pkf-0.18-hosts.md).

Two cases are read as a header by PKF and still held, because Obsidian's two header readers disagree on them and its
writer then damages the file: a header after a byte-order mark (`header-after-bom`), where `processFrontMatter`
prepended a second header, and a header that contains a lone CR (`header-lone-cr`). Plainkeep reports both and does not
write their headers (App. H4).

**The value model.** A header is a map from keys to values, read with the **YAML 1.2 core schema**, as Obsidian reads
it. Host probes used Obsidian 1.14.4 and 1.15.1 (`proto/review6/props/`: 184 header files and 3,134 probe strings
through Obsidian's own `parseYaml`); App. H and C define the codec.
- **keys** are text and case matters. A quoted key uses its decoded text. For a plain scalar key resolved as null,
  boolean or number, report `key-not-text` and use the empty string, `true` or `false`, or its exact decimal spelling
  from App. C2, respectively. These spellings retain the round-six scalar-key vectors. Report a duplicate when two
  entries project to the same key;
- **values** are null, true or false, numbers, text, or lists of these:
  - text: `yes`, `no`, `on`, `off`, `y`, `n` in any case, `1_000`, `0X1F`, `0b101`, `10:30`, dates (`2026-11-29`) and
    datetimes, `a#b`, and anything quoted. A date is text whose form a type's `date` datatype checks
    ([Types §4](pkf-0.18-types.md));
  - true and false: `true`, `True`, `TRUE`, `false`, `False`, `FALSE`;
  - null: `~`, `null`, `Null`, `NULL`, and nothing at all;
  - numbers: `12`, `-12`, `+1`, `017` (decimal 17), `12.50`, `.5`, `5.`, `1e3`, `0x1F`, `0o17`. The octal and
    hexadecimal prefixes are lowercase and unsigned. Signed prefixed scalars such as `-0x1F` are text. A number is an
    **exact decimal** in the model; it is **portable** when it has at most 15 significant digits, a magnitude whose
    integer part is at most 2^53 − 1, and either zero or a magnitude of at least 1e-300. A non-portable number
    (`12345678901234567890`, `1e400`) is `number-not-portable`: Obsidian's next write changes it (rounded, or `.inf`),
    so writers write such values as quoted text, which a `number` property accepts. Amounts that must stay exact
    (money, measurements) SHOULD be written as quoted decimal text ([Types §4](pkf-0.18-types.md));
- **outside the model** (`unsupported-value`, kept byte for byte, never written by a PKF writer): nested lists and maps,
  anchors and aliases, tags (`!!str`), `.inf` and `.nan`, and an unquoted `[[link]]`, which YAML reads as a nested
  list. A link in a header is always quoted: `up: "[[Kitchen renovation]]"`. (`v: [[a]], [[b]]` makes the whole header
  unreadable, in Obsidian too.) Mixed lists (`[a, 1, true]`) are in the model, but Obsidian cannot edit them in
  Properties, so writers do not write them. A native format's nested value (an Agent Skill's `metadata` map,
  [Records §6](pkf-0.18-records.md)) is such a value: kept, hashed by its source (App. C2), never written;
- **an unreadable header** (invalid YAML: `a: b` as a value, a tab before a key, an unclosed quote, a directive, a
  document marker, a top-level list or scalar) has **no properties**, as in Obsidian, and is `invalid-header`;
- **duplicate keys**: Obsidian shows no properties at all for the file, and neither does PKF (`duplicate-key`). Such a
  note has no readable `type` or `id` until the person fixes it.

**Multi-line text** (`|`, `>`) and quoted text with YAML escapes are read as YAML says. Obsidian's Properties widget type
is vault-wide per key name, which is why one key name has one physical value kind across every type
([Types §4](pkf-0.18-types.md)).

**How a writer changes a header** (App. H5). Measured: 2,430 edits read back by Obsidian, every edited key exactly as
intended, every untouched key unchanged, every untouched line, both fences and the body byte for byte.
- It changes only the keys it edits: a changed key is rewritten in place, a new key goes after the last one, a removed
  key's lines go.
- **A changed list keeps its style**: a flow list (`tags: [a, b]`) stays flow and a block list stays block. A new key's
  non-empty list is a block list, and an empty list is `[]`. A writer falls back to block only when an item cannot be
  written in flow (a null item), and says so in the preview (`list-style-changed`).
- Text is quoted with double quotes only where YAML needs it, and also where an older YAML reader would misread it
  (`yes`, `no`, `on`, `off`, `y`, `n`), so a PKF writer never quotes less than Obsidian does (3,080 strings: 2,974
  decided as Obsidian decides, 106 quoted where Obsidian does not, 0 the other way). Obsidian may remove YAML 1.1
  courtesy quotes on a later write. PKF still reads these words as text.
- Never through a host's whole-header rewriter, such as Obsidian's `processFrontMatter`, which rewrites the whole header
  (it changed 81 of 162 headers on a call that changed nothing: comments dropped, quotes and numbers re-printed, anchors
  expanded, flow lists turned into block lists) and damages the cases above.

**How a writer creates a note** is the canonical serialisation of App. H6 (§12.2): one byte sequence for a given header
and body, whatever program writes it.

### 6.2 Body

Everything after the header: **CommonMark 0.31.2**, plus wikilinks, embeds and block anchors (§§9, 11), parsed as
App. L1 says. A byte-order mark and CRLF line endings are accepted, and a lone CR is a line ending in the body, as in
CommonMark. (Only the header fences use the stricter LF-or-CRLF rule.) When a file has no header, its body is the whole
decoded text, a byte-order mark included.

**Fenced and indented code, code spans, autolinks and raw HTML are opaque.** Inside them, nothing counts: headings do not
start sections, ` ^id` endings are not anchors, `[[...]]` is not a link, and `## Name` does not end a sealed section.
Extracted text goes inside a fence ([Conventions §5](pkf-0.18-conventions.md)), so OCR text that contains `# ` or
`^t0001` cannot create phantom headings or anchors.

## 7. Hashes and the byte precondition

PKF has **three hashes of bytes**, each with one job. None of them depends on which host is installed. (Records adds
identities that are not hashes of one file's bytes: the interpretation digest and the derivation key,
[Records §4](pkf-0.18-records.md).)

| Hash | Over | Job | Defined |
|---|---|---|---|
| **Raw hash** | One file's bytes | Prove exact bytes: the byte precondition, Inventory's entries, Storage's objects, transfers, take-out | §7.1, App. C1 |
| **Content hash** | One note's meaning, under a named codec version | Detect meaningful change: indexes, change detection, the semantic revision, `derived_from` checks | §7.2, App. C2 |
| **Tree hash** | A set of entries: a bundle, or a whole vault | Prove a whole set: a bundle's state, the round-trip invariant of a vault | §7.3, [Inventory §3](pkf-0.18-inventory.md) |

### 7.1 Raw hash

The **raw hash** of a file is the SHA-256 of its exact bytes, as 64 lowercase hexadecimal digits: BOM, fences, line
endings, comments, key order and trailing bytes included. Every file has one: notes, assets, configuration. It is the
only hash that may authorize a write (§7.4) and the only one Inventory and Storage use to identify bytes
([Inventory §2](pkf-0.18-inventory.md), [Storage §3](pkf-0.18-storage.md)). Its value never depends on how a store
chunks or places the bytes.

### 7.2 Content hash

The **content hash** identifies what a note means. It is computed by a **codec version**; this part defines
**`pkf-content/2`** (App. C2). For every file whose reading did not change between 0.15 and 0.16, `pkf-content/2` gives
the same value as 0.15's semantic content hash; it differs only for files that 0.16 reads differently (App. H1). Files
0.17 and 0.18 change nothing in it. A content hash is meaningful only together with its codec version: every index,
database or record that stores one also stores the version ([Storage §7](pkf-0.18-storage.md)), and two hashes of
different codec versions are never compared; the newer one is recomputed from the bytes.

Its branches:
- a note with a **readable header**: the canonical JSON of its properties, one LF, and the normalized body;
- a note with **no header**: an empty object, one LF, and the normalized body (the whole text);
- the **raw-bytes branch**, the raw hash itself: a file that is not valid UTF-8 (`invalid-utf8`), a located header that
  is unreadable (`invalid-header`, `duplicate-key`), and every `fence-disputed` file. So no content hash depends on a
  contested reading of where a header ends;
- every **file that is not a note** (an asset, a configuration file other than a note): its raw hash. Files defines no
  codec for other formats; a convention MAY define a separate change-detection digest for a structured format (the
  `media` convention's canvas comparison, [Conventions §5](pkf-0.18-conventions.md)), which is never called the
  content hash and never replaces it.

The content hash is the same for two files that differ only in header style (quoting, a comment, flow or block lists,
CRLF or LF, a final newline, leading or trailing blank lines in the body) and differs for any change of a key, a value, a
list's order or any other byte of the body's text. A host-key change is a content change (§5).

A **semantic revision** combines the NFC vault-relative path and the content hash (App. C3). A rename changes the
revision while leaving the content hash intact. A header style change may leave both unchanged.

### 7.3 Tree hash

The **tree hash** is the `pkf-tree/2` hash of a set of entries, each a path, a kind and, for a file, its size and raw
hash. [Inventory §3](pkf-0.18-inventory.md) defines the encoding, the mode evidence and what a destination that cannot
record modes reports. Files uses it in two places:
- **a bundle** ([Records §6](pkf-0.18-records.md)): the tree hash over the bundle's members is the bundle's state, and
  the precondition a whole-bundle proposal carries. A bundle's content hash, for change detection only, is its main
  file's;
- **a whole vault**: the tree hash over the vault's physical inventory is the round-trip invariant. A vault moved to
  another encoding and back MUST give the same tree hash ([Inventory §5](pkf-0.18-inventory.md)).

A `files-read` implementation need not compute tree hashes; `store-folder` and `store-database` do
([Conformance §2](pkf-0.18-conformance.md)).

### 7.4 The byte precondition

A **byte precondition** is the evidence a write carries that the file it changes is still the one it read. It holds the
**raw hash** of the snapshot used to compute the edit, and the **file instance** where the host can tell (a native
host's device, inode and generation or birth time; [Core r18 §4](../engine/core-r18.md)). A writer checks it against the
bytes on disk at the moment of commit.
- A **body replacement**, a whole-file write and an asset write carry the whole-file raw hash.
- A **narrow edit** (a key patch, a list add or remove, a section append) is **rebaseable**: it carries its own
  precondition, the prior value of what it changes, and at commit the writer re-reads the file, recomputes the same edit
  against the fresh bytes (App. H5) and applies the byte check to those fresh bytes in the same step
  ([Operations §4](pkf-0.18-operations.md)). An edit whose prior value no longer holds is not applied.
- A **create** carries a free-destination precondition: no entry in the folder has the new name's collision key (§8.2).
- A whole-bundle proposal carries the bundle's tree hash (§7.3).

A content hash, a semantic revision or a matching text alone never authorizes a commit: style changes keep the content
hash, and a same-byte replacement at a reused path can defeat even a raw hash, which is why the instance is checked where
available ([Records §4](pkf-0.18-records.md)). The target check and the owner check that go with the byte check are
[Operations §5](pkf-0.18-operations.md)'s.

## 8. Names

**A note's name is its title.** The file name is what the person or the program that created the note chose:
`Buy milk.md`, `Weekly sync.md`, `2026-11-29.md`, `Résumé ideas.md`, `メモ.md`. PKF has no slug and no naming scheme of
its own. Keep inherited names as written.

### 8.1 Portable names

A name is **portable** when it works on every system a vault reaches (Windows, macOS, Linux, iOS, Android, Git on a
case-sensitive or case-insensitive disk, an object store) and in an Obsidian link. Per path component, file or folder:
- none of `< > : " / \ | ? *` or control characters U+0000–U+001F and U+007F. For a note or any folder component on its
  path, also avoid `# ^ [ ] |` and any percent sign followed by two ASCII hexadecimal digits;
- not a Windows device name (`CON`, `PRN`, `AUX`, `NUL`, `COM0`–`COM9`, `LPT0`–`LPT9`, `COM¹`, `COM²`, `COM³`, `LPT¹`,
  `LPT²`, `LPT³`), in any case, with or without an extension;
- no leading dot (§3.3), no trailing dot or space;
- at most 255 UTF-8 bytes; the vault-relative path at most 1023 UTF-8 bytes. Implementations warn (`path-long`) when the
  vault-relative path exceeds 200 UTF-16 code units (the Windows path limit with a typical root);
- written in NFC.

**The check reports and never renames.** A name that is not portable is `name-unportable`, with the reason (App. N1); it
stays as it is. Names plainkeep creates are always portable (§8.3). Whether a transfer can carry a non-portable name to
a given destination, and the path limits of each store, are [Inventory §4](pkf-0.18-inventory.md)'s and
[Storage §3](pkf-0.18-storage.md)'s rules.

Measured on this Mac (`proto/review6/names/`): APFS treated all 16 probe pairs as one file, including `ß`/`ss`,
`ﬁ`/`fi`, `İ`/`i̇` and two pairs new in Unicode 16.0; spaced and Unicode names (`Kitchen plan.md`, `Résumé ideas.md`,
`メモ.md`) stayed stable through every Git checkout, clone and branch switch.

### 8.2 Collisions

Two entries of one folder whose names have the same **collision key** (Unicode's canonical caseless match,
NFC(fold(NFD(name))), with the pinned Unicode 16.0 table, App. N2) are a `name-collision`: `Notes.md` and `notes.md`,
`Café.md` composed and decomposed, `Projects/` and `projects/`. A case-sensitive Git checkout can hold both; a Mac or a
Windows disk cannot. A collision is reported and never renamed, and nothing is deleted because one of the two
disappeared from a case-insensitive checkout. **In a Git checkout the check also reads the Git index, the tree being
left and the destination tree**: on the folder alone it never sees the pair, because the disk already merged it
([Hosts §3](pkf-0.18-hosts.md)). A transfer onto a case-insensitive destination refuses a collision pair
([Inventory §4](pkf-0.18-inventory.md)).

**Names need not be unique across the vault.** Two notes called `Ideas.md` in different folders are normal, as in
Obsidian; links to them follow §9. Plainkeep reports such a pair as `same-name` only where it matters: a bare link to
that name is then host-dependent for navigation and ambiguous for actions (§9.3). Configuration (§3.1) is never
reported.

### 8.3 Names plainkeep writes

When plainkeep creates a note it names it from the title, the type's `name_format` ([Types §7](pkf-0.18-types.md)) or,
for a materialised asset record, the original's file name ([Records §5](pkf-0.18-records.md)). Plainkeep applies the
same restrictions to each folder component it creates (App. N3):
- forbidden characters and percent escapes (§8.1) become spaces; runs of whitespace become one space; leading and
  trailing spaces, leading dots and trailing dots are removed; an empty result is `Untitled`; a device name gets ` note`
  after its device part (`CON` → `CON note`, `nul.txt` → `nul note.txt`: Windows reads a device name up to the first
  dot);
- written in NFC, cut to fit 255 bytes at a character boundary;
- when the name's collision key is taken in the folder, Obsidian's own suffix: ` 1`, ` 2`, … (`Weekly sync 1.md`).

`Re: budget / Q4?` becomes `Re budget Q4.md` (`proto/review6/bridge/`). The title the person typed stays in the note where
a template puts it (`# {{title}}`).

## 9. Links

PKF has two link functions, kept apart on purpose. **`navigate`** says what a host opens when a person clicks a link;
**`target`** says what a writer may act on. A link can navigate and still be refused as a target: refusing is safer for
an agent than a deterministic guess.

### 9.1 Forms and where links are

| Form | Meaning |
|---|---|
| `[[Name]]`, `[[Name\|label]]` | A note or asset by name |
| `[[folder/Name]]` | By a path suffix, or a full vault path |
| `[[/full/path]]`, `[[./x]]`, `[[../x]]` | Root-anchored or source-relative |
| `[[Name#Heading]]`, `[[Name#A#B]]`, `[[Name#^id]]` | A section (§11), a nested heading, or a block |
| `![[...]]` | An embed of any of the above |
| `[text](Note.md)`, `[text](../dir/Note%20one.md)`, `[text](<Note one.md>)`, `[text][ref]` | Markdown links, inline or reference-style |

Both forms are valid in every vault. Which form a writer uses for a new link is §9.4's rule. A reference to a part that
is not a section or a block (a PDF page, an image region, a dataset row) is a link to the record or asset together with
a selector ([Records §8](pkf-0.18-records.md)); Files does not extend the link syntax for it.

**Where links are** is defined on the parsed document (App. L1): header values that are exactly a quoted wikilink, then
body occurrences in document order. Text in code, autolinks and raw HTML is never a link. **Link text is parsed as
Obsidian parses it** (`proto/review6/links/`, every one of 297 cases equal to Obsidian's own parse): a wikilink splits at
its first `|` (not at position 0), a trailing `\` is dropped (Obsidian's table-cell escape), no-break spaces become
spaces, the text is trimmed and normalised to NFC, and the link path is everything before the first `#`. A Markdown link
destination is CommonMark's (`<...>`, or no spaces), external when it holds a `:` before any `/` and does not start with
`./` or `../`, and decoded as ECMAScript `decodeURI` decodes (which keeps `%2B`, `%3B`, `%23`, `%2F` escaped); **a
malformed `%` sequence is not a link** in Obsidian, and not in PKF. A `root:` reference (§10.4) is external to both link
functions.

**Case** is matched as Obsidian matches it: with ECMAScript `toLowerCase`, not a full case fold. `Straße` matches
`straße` but not `STRASSE`; the ﬁ ligature matches only itself; `İ` matches `i` + U+0307 and `ı` only itself; a final
sigma is not final once `.md` is appended (`ΟΔΟΣ` reaches `οδοσ.md`, `οδος` does not). Implementations pin the mapping
(`jscase.py`: 55 code points where it differs from Python's Unicode 15 tables, all new in Unicode 16). (Collisions on
disk use a full fold, §8.2, because that is what file systems do.) A link whose spelling differs from its target's path
only by this case mapping is reported `spelling-differs`, because case-sensitive renderers (GitHub, static site
generators) do not open it ([Hosts §§3–4](pkf-0.18-hosts.md)).

### 9.2 `navigate`: what Obsidian opens

`navigate(link, source)` is Obsidian's resolver, read from its code and checked against both versions on every case (225
resolved, 37 unresolved, 5 not a link: all equal to Obsidian):
1. **Candidates** are the files whose name, lowercased, equals the link's last component lowercased. When that component
   contains a dot it is looked up as written first, and `.md` is appended only if nothing has that name (so `[[a.b]]`
   opens an attachment `a.b` even when `a.b.md` exists; `[[poster.jpg]]` opens the image, never its asset record
   `poster.jpg.md`). No candidate: **unresolved**.
2. A bare name (no `/`) with exactly one candidate resolves to it.
3. `./` and `../` prefix the source's folder (`..` above the root is clamped to the root); an exact path wins; otherwise
   the rewritten path falls through to step 5.
4. A leading `/` is stripped; an exact vault path (case as in §9.1) wins over everything, a sibling included; a link that
   began with `/` and has no exact match is unresolved.
5. Otherwise the files whose lowercased path **ends with** the link, a plain string suffix not aligned to path
   components: first those whose path starts with the source's folder (a plain string prefix), then the rest; each group
   by path length in UTF-16 units.

**Ties.** When two candidates are equally ranked (same group, same length), Obsidian opens the one that comes first in
its internal file order, and **that order is not stable**: three fresh launches of one version on an identical vault
gave three different orders, and deleting and re-creating a file moved it to the end within one session. No version pin
can record it. `navigate` returns the candidates and `host-dependent`; Obsidian's choice is one of them.

**Aliases never resolve** (`[[Nick]]` for a note whose `aliases` has `Nick` is unresolved, in Obsidian too). A body link
to a page not yet written is **unresolved**, which is normal. Other hosts resolve differently (Tolaria by title, mdbase
tools by a deterministic tiebreak); their profiles record how they differ from `navigate`
([Hosts §§4–5](pkf-0.18-hosts.md)).

### 9.3 `target`: what a writer may act on

Typed relations, citations, link rewrites, contract fields that are links, and every write an agent derives from a link
use `target(link, source)`, which resolves only where the answer is stable and is the file Obsidian opens:
- a **bare name** with two or more note candidates returns `ambiguous same-name` even if one candidate is at the vault
  root. This covers a bare wikilink and a Markdown destination that contains only the basename. Use `[[/Topic]]` or a
  qualified path;
- an **explicit exact vault path**, with or without `.md`, can use a leading `/`;
- a `./` or `../` path that is exactly a file, else `missing no-such-path`; above the root, `missing outside-vault`
  (where Obsidian clamps);
- a **unique bare name** may resolve after the duplicate check;
- a **path suffix** that is aligned to path components **and is the only string-suffix match**: `[[b/x8]]` with
  `cmp/a/b/x8.md` and `cmp/ab/x8.md` has one aligned match, but Obsidian opens the shorter `cmp/ab/x8.md`, so it is
  `ambiguous unaligned-competitor`;
- a **Markdown link** only by its real relative (or root) path, `.` and `..` normalised, nothing appended, no name
  search;
- finally, an **agreement check**: an answer Obsidian would not open is `ambiguous host-differs`. (It fired on 2 of 297
  cases, both Markdown links shadowed by Obsidian's name search: `[m](mdshadow.md)` from `md/` opens the root
  `mdshadow.md`.)

A bare name whose candidates include a bundle's main file never targets, even when it is unique (`bundle-main`,
[Records §6](pkf-0.18-records.md)). Configuration (§3.1) is never a bare-name candidate of `target`.

Anything else is `ambiguous` (with candidates) or `missing` (`no-such-name`, `no-such-path`, `outside-vault`, `bad-path`,
`not-aligned`, `needs-extension`). Round six measured 176 resolved cases with host agreement in both tested versions.
Round seven changed the action rule for duplicate bare names. A typed relation whose link is not one `target` is a typed
fault ([Types §5](pkf-0.18-types.md)), and its repair writes the full form (§9.4).

**An id is not a link.** An action request may name its target by id ([Records §4](pkf-0.18-records.md)); that is
resolved through the identity namespace, never through these link rules. A wikilink whose text happens to be an id
(`[[pk_…]]`) is an ordinary name link, unresolved unless a file has that name. mdbase tools resolve `[[<id>]]` through
`id_field`, and break ties between bare names by same folder, fewest segments and code point; PKF adopts neither, and
the mdbase profile records both as divergences with fixtures ([Hosts §5](pkf-0.18-hosts.md)).

### 9.4 Bindings and written forms

**Bindings.** The index keeps each link's last `target`. When a change makes a link that had one become ambiguous or
reach another note (a same-name note appeared, a sync delivered one), plainkeep reports `became-ambiguous` or
`retargeted` once, with the old target and a repair (the path form). (These are link bindings; contract bindings are
[Contracts §3](pkf-0.18-contracts.md)'s.)

**The vault's link form.** The manifest's `links` key (§4) names the form writers use for a **new body link**:
`wikilink` (the default, matching Obsidian's default) or `markdown` (for a repository people read on GitHub, which does
not render wikilinks; [Hosts §3](pkf-0.18-hosts.md)). Both forms stay valid in every vault, and readers resolve both.
- **An edited link keeps its form.** A writer that changes an existing link (a rename's link update, a repair) writes it
  in the form it already has, wikilink or Markdown, whatever `links` says, and keeps its label and fragment.
- **Relations stay wikilinks.** A link stored in a property is always a quoted wikilink (App. L1 recognises no other form
  in a header), whatever `links` says.

**Written forms of a relation.** For a typed relation the writer writes an **explicit path**, then verifies both `target`
and host navigation from the source: a root-anchored full wikilink such as `"[[/Projects/Kitchen renovation]]"`. Keep
`.md` when a dotted filename would otherwise bind as an asset (an asset record `poster.jpg.md` is written
`"[[/Design/poster.jpg.md]]"`). A relation never stores a bare id or `[[pk_…]]`, which no host opens: the id is an action
handle ([Records §4](pkf-0.18-records.md)), and a citation carries both its clickable link and the target id
([Conventions §2](pkf-0.18-conventions.md)). An inherited filename may lack a verified spelling (a name no written form
reaches unambiguously): report `no-verified-spelling` and ask before acting.

**Written forms of a mention.** A body link in wikilink form may use the short native form `[[Name]]` when `target`
resolves it uniquely to the intended note and `navigate` agrees; otherwise the root-anchored path form. A body link in
Markdown form always uses a real relative path, as below.

**Markdown paths.** A Markdown link a writer produces uses the real relative path from the source note's folder to the
target, with its extension (`.md` included), `.` and `..` segments only where needed, and a same-folder basename
prefixed with `./`. Each path segment is written in NFC with these characters percent-encoded as UTF-8 (`%20` for a
space): space, `%`, `(`, `)`, `<`, `>`, `\`, `` ` ``, `"` and the control characters U+0000–U+001F and U+007F. Every
other character is written literally, non-ASCII included; in particular `+ ; , = & $ @` stay literal, because Obsidian
leaves their `decodeURI` escapes intact. A name that contains `#`, `?`, `[`, `]`, `^` or `|` has no verified Markdown
spelling (`no-verified-spelling`). After writing, the writer verifies that `target` and `navigate` both reach the
intended file from the source.

## 10. Files that are not notes

### 10.1 Assets

An **asset** is a file inside the vault that is not a note and not configuration: an image, a PDF, a recording, a
canvas, a data file, a script in a skill folder, a `.txt`. Assets have no header and no properties, and their bytes are
kept exactly. Where a store keeps them (database or bucket) is [Storage §3](pkf-0.18-storage.md)'s placement rule,
which never changes what they are.
- **Where they go** is Obsidian's *Default location for new attachments* when Obsidian adds them, or where the person or
  plainkeep put them. PKF prescribes no attachments folder.
- **Links to assets** resolve by §9 like links to notes, with their extension (`[[photo.jpg]]`, `![[diagram.png]]`).
- **What an asset means** to a program (its asset record, its media type, its captured digest, its place in a bundle or
  a dataset) is [Records §§5–7](pkf-0.18-records.md)'s. A note that describes an asset is an **asset record**; it refers
  to the asset through its `file` property, and an adjacent name such as `poster.jpg.md` is only a convention.
- **Renaming an asset** is the host's job, as for a note (§12.5).
- An asset's content hash is its raw hash (§7.2).

### 10.2 Canvases, drawings and other structured files

Some files are structured documents a host edits as a whole. Under Files they are assets or notes like any other; what a
vault understands of their links is the `media` convention's ([Conventions §5](pkf-0.18-conventions.md)).
- **JSON Canvas** (`.canvas`) is an **asset**. A reader MAY implement the canvas reader: parse the file as JSON Canvas 1.0
  and treat the vault path of each `file` node, and each link in a `text` node's Markdown, as a link occurrence for
  `navigate` and backlinks. These are mentions: never typed relations, never action targets that authorize a write
  inside the canvas. A file that does not parse as JSON Canvas is an opaque asset. A canvas is not a note and has no
  header; Inventory preserves its bytes like any file. A change to a canvas is a whole-file write with the whole-file
  byte precondition (§7.4), and concurrent changes to one canvas are a conflict of the whole document, never merged node
  by node. Its content hash is its raw hash (§7.2); the `media` convention's canonical-JSON comparison is a separate
  change-detection digest. (Obsidian rewrites a canvas's bytes when it opens it, so a canvas's raw hash can change with
  no change a person made; [Hosts §2](pkf-0.18-hosts.md).)
- **Excalidraw** drawings (`.excalidraw.md`) are notes, read like any note; their drawing links are the `media`
  convention's.
- **`.base` files** are the host's saved views (Obsidian Bases). Under Files they are assets; Files never evaluates them.
  Portable saved views are [Query §7](pkf-0.18-query.md)'s, which compiles supported views into `.base` and reports
  approximations. A store classes `.base` files with configuration (role `config`) so their small text bytes are kept
  with the notes ([Storage §3](pkf-0.18-storage.md)); that changes where their bytes live, not what they mean.

### 10.3 Data, package and configuration files

- **Data files** (`.csv`, `.jsonl`, `.json`, `.parquet` and any other) are assets. Files never parses them and never
  re-serialises them: a dataset's descriptor, schema and rows are [Records §7](pkf-0.18-records.md)'s, and the CSV a
  person edits in a spreadsheet keeps its exact bytes in every encoding.
- **Package members** (a skill folder's `scripts/`, `references/`, `assets/`) are assets or notes like any other file;
  that a folder is one bundle record is [Records §6](pkf-0.18-records.md)'s. Whether a file is executable is an entry
  kind (`x`, the owner execute bit, [Inventory §3](pkf-0.18-inventory.md)), never a property of its bytes. **Nothing in
  a file grants execution, installation or any other permission**: no extension, shebang, key or folder name. Storing,
  inspecting, installing and executing are separate authorisations ([Policy §5](../engine/policy-1.md)).
- **Configuration files** under `plainkeep/` that are not notes (contracts, bindings, views, identity files) are UTF-8
  JSON written in the canonical JSON file form (App. C7). Their schemas are their owners' (§3.1). Like every file, a
  configuration file whose bytes a reader cannot interpret is kept byte for byte and reported by its owner.

### 10.4 External roots

Large originals (recordings, scanned archives, a client's deliverables) may live outside the vault, in folders the
person already keeps. A vault may **declare** such folders as **external roots**, so a note can refer to a file in one by
a portable name, and so a whole-vault transfer can carry the referenced files with it
([Transfer §2](pkf-0.18-transfer.md)).

**Declaring a root.** The manifest's `roots` key lists one string per root (§4):

```yaml
roots:
  - "files: ~/files"
  - "archive"
```

- A **root name** is 1–32 characters: a lowercase ASCII letter, then lowercase ASCII letters, digits or `-`
  (`^[a-z][a-z0-9-]{0,31}$`). Names are unique within the manifest.
- An optional **location hint** follows `: `. It is where the root usually is on a device: a home-relative path
  (`~/files`), an absolute path (`/Volumes/Archive`, `D:\Archive`), or a path relative to the vault folder (`../files`).
  The hint is never authority: it is device-specific, and a device or service may keep the root elsewhere.
- A malformed entry, or a second entry with the same name, is `root-invalid` and is ignored.

**Binding a root.** Each device (or service) binds each root name to a real folder in its own state, never in the vault
([Core r18 §3](../engine/core-r18.md)). The first binding is made with the person's consent; the hint, expanded on that
device, is the suggested folder. A root that has no binding on a device is `root-unbound` there. At A5 a root is bound to
storage the service keeps for that vault ([Storage §3](pkf-0.18-storage.md)). A binding is never inferred from a path a
note happens to contain.

**Referring to a file under a root.** A **root reference** is the text `root:<name>/<path>` (App. L8):
- `<name>` is a root name; `<path>` is one or more segments separated by `/`, each non-empty, none `.` or `..`, with no
  `\`, no NUL and no control character. The path is relative to the root's folder and is matched there exactly as
  written (after the decoding below), on that device's file system.
- In a **property**, the whole string value is the reference: `file: "root:files/Clients/Acme/in/contract.pdf"`. It is
  not percent-decoded.
- In the **body**, a Markdown link or image whose whole destination is a root reference:
  `[contract](root:files/Clients/Acme/in/contract.pdf)`. The path is written with §9.4's percent-encoding and decoded
  with `decodeURI` semantics; a malformed `%` sequence is `root-reference-invalid`. Hosts show such a link as an
  external link they cannot open; tools that know the vault resolve it.
- A wikilink cannot hold a root reference (`[[root:files/x.pdf]]` is an ordinary name link).
- A reference to a root the manifest does not declare is `root-undeclared`; a reference whose text does not follow the
  grammar is `root-reference-invalid`.

A root reference is neither a `navigate` nor a `target` result: links resolve only inside the vault (App. L7).
`locate(reference, device)` returns the root, the path and, where the root is bound, the file, or one of `undeclared`,
`unbound`, `missing`, `placeholder` (App. L8). Files defines no writes under a root: a root is outside the vault's write
route, `ignore` globs and inventories. Whether an engine writes there is its policy ([Core r18 §6](../engine/core-r18.md)).
Files under a root are not assets of the vault and have no transient asset record; a note refers to one through a
materialised asset record or any `file` value ([Records §5](pkf-0.18-records.md)).

**File references and availability.** A **file reference** is a reference that says "this file belongs with this note":
a `file`-datatype property value or the core `file` key, an embed (`![[x]]`, `![](x)`), and every root reference. A body
link to a web page is not a file reference. A file reference is **available** when it resolves to an asset in the vault,
or to an existing, fully present file under a declared and bound root. Otherwise it is **`external-unavailable`**: an
absolute or home-relative path (`/Users/…`, `~/…`, `C:\…`), a `file:` URL, an `http:` or `https:` URL used as a file
reference, a root reference whose root is undeclared or unbound, a missing file, or an unhydrated cloud placeholder.
Reading reports it and changes nothing.

**Local fidelity and reference completeness are separate.** An unavailable reference never prevents taking out every
byte the vault holds locally: a vault-only take-out is always possible, and its receipt lists each unavailable reference.
Only the stronger claim, a transfer complete with every referenced file, is refused while one remains
([Transfer §2](pkf-0.18-transfer.md)).

**Transfer.** A whole-vault transfer captures every file that an available root reference names, as an object, with the
root name and path; on restore it places them under the destination's binding of the same root name. The references in
the notes do not change: they name the root, not the folder ([Transfer §2](pkf-0.18-transfer.md),
[Inventory §2](pkf-0.18-inventory.md)).

## 11. Sections and anchors

Citations, reviews, seals and annotations all depend on "the text of a section". Files names one function and three
projections. Selectors for parts that are not sections (pages, regions, time ranges, rows) are
[Records §8](pkf-0.18-records.md)'s; a section is one kind of part there.

**Headings.** A heading is an ATX heading (`#` to `######`, a space, the text, an optional closing run of `#`), indented
by at most three spaces, outside code. Setext headings, lines in block quotes or list items, and lines indented by four
spaces or a tab are **not** headings. Writers of PKF records write ATX headings.

**Own text** of a section: the lines after its heading up to the next heading of any level, so a parent's own text
excludes its children. Then:
1. block anchors are removed: a trailing ` ^id` outside code is dropped, and a line that is only `^id` is dropped.
   **Anchors are identity, not text**: without this, Obsidian adding a block link to a line changed every citation of its
   section;
2. NFC; CRLF and lone CR as LF; trailing spaces and tabs removed from each line (so two trailing spaces, a CommonMark hard
   break, do not count; a backslash break is text and does);
3. runs of empty lines outside code collapse to one; leading and trailing empty lines are removed.

**The three projections**, each defined once:

| Projection | Span | Used by |
|---|---|---|
| **Section selector** | the own text of one section, hashed (first 16 hex characters of SHA-256) | citations ([Conventions §2](pkf-0.18-conventions.md)); section parts ([Records §8](pkf-0.18-records.md)) |
| **Seal** | each sealed section's whole **subtree** (its own text and all its child sections), normalised as own text | the `media` convention's seal ([Conventions §5](pkf-0.18-conventions.md)) |
| **Review** (`vp2`) | the canonical record, with the lines of append-only sections removed **line by line** where they match the convention's line grammar; any other content under those headings is reviewed | review attestations, the `evidence` convention (deferred, [Conventions §4](pkf-0.18-conventions.md)) |

**Heading matching** for `[[Name#Heading]]` and nested paths: NFC, runs of whitespace collapsed, trimmed, the pinned case
fold. Nested paths name ancestors in order, not necessarily contiguous (App. L6). Two headings that match one link are
resolved by section selector when the link carries one, and are `ambiguous-heading` otherwise.

**Chunks** for retrieval are derived by engines from the same spans (one per section, plus text before the first
heading); they are an index, not part of a record, and token estimates live only there.

## 12. The life of a note

Every step, in one place. This section says what each step means for the files; how a writer performs it safely
(reading, previewing, the three checks, outcomes, proposals and receipts) is [Operations](pkf-0.18-operations.md). Each
step plainkeep takes is previewed where it changes more than the note in front of the person, applied through a checked
write, verified by re-reading, and reported.

### 12.1 Open

Opening a folder reads it and writes nothing: no manifest, no ids, no header, no asset records, no moves, no attention
items for ordinary notes. Diagnostics (non-portable names, collisions, same-name pairs, contested ids, unreadable and
disputed headers, unavailable file references) are shown on request and never acted on by themselves. The same holds for
a vault opened from any encoding: importing a folder into the database form opens it, and writes nothing into it
([Transfer §2](pkf-0.18-transfer.md)). A vault received from someone else is safe to open and inspect: opening enables no
skill, module, workflow, hook, CI job or editor plugin ([Records §6](pkf-0.18-records.md),
[Policy §5](../engine/policy-1.md)).

### 12.2 Create

**Anyone creates notes, anywhere**: Obsidian (Cmd+N, a click on a link to a page not yet written, the quick switcher, a
template, a daily note), another editor, a script, an agent, a sync, the hosted web app. Each is a note from its first
byte, named as its creator named it. Nothing renames, moves or rewrites it afterwards.

**Through a PKF writer** (plainkeep's command, the plugin's *New record*, an agent through MCP, the kit's `pkf` script,
the web app): **type and title in; path and bytes out.** The steps, in this order:
1. **Values.** Compute the header by Types' creation order ([Types §5](pkf-0.18-types.md)): the template's header with
   its empty values, then the type's defaults for keys the template leaves empty, then the caller's values (a caller's
   explicit null stays null, except `status`, which falls back), then the first applicable status if `status` is still
   absent or null. Resolve the scalar values and `kind` first. A type with no applicable status writes none. A record of
   a type with `ids: required` gets its id here ([Records §4](pkf-0.18-records.md)).
2. **Name and path.** Name the note from the title or the type's `name_format`, which may use a date property resolved
   in step 1 ([Types §7](pkf-0.18-types.md)); make the name portable and free in the type's `folder` (§8.3). This fixes
   the final path.
3. **Links.** Resolve every link value by `target` (§9.3) **from the final path**, and write each in the verified form of
   §9.4. A refused link holds the create; a relative link is never verified from a provisional path.
4. **Bytes.** Serialise the note canonically (App. H6): key order from the template, then the type's property order, then
   insertion order; block lists for non-empty lists and `[]` for empty ones; the quoting of App. H5; LF line endings;
   exactly one final newline; exact fences.
5. **Write.** Submit a create with a free-destination precondition (§7.4, [Operations §4](pkf-0.18-operations.md)). The
   written bytes re-read to the same properties and body, or the create is not committed.

A note a writer creates without a type (a script's plain note, a materialised asset record without an asset type)
follows steps 2, 4 and 5 with the caller's properties in insertion order, and with no header at all when it has none.

The same canonical bytes come out of every writer at every level: a note created in the web app, which keeps its exact
bytes and its decoded rows in the database, has exactly the bytes it will have in a folder
([Storage §3](pkf-0.18-storage.md)). Native *Insert template* leaves id and authoritative status assignment to the
record workflow.

### 12.3 Edit

An edit is a change a PKF writer submits ([Operations §4](pkf-0.18-operations.md)), or bytes another editor wrote. A PKF
writer's header edit is a narrow write (App. H5): it changes only the entries it names, keeps each changed list's style,
and leaves every other byte identical. A writer that cannot make an edit narrowly (a held header, App. H4) does not make
it: the edit is held or refused, never widened. A write through a contract is the same narrow write of the local keys
the binding maps ([Contracts §3](pkf-0.18-contracts.md)).

**A change is judged by what it introduces.** Validation runs on what an edit changes: an edit is refused only for a
fault it introduces on a note it writes, or on a typed relation of any other record (deleting a note another record
relates to by `up:` is refused; [Types §5](pkf-0.18-types.md)). Faults present before the edit never refuse it. A reader
MUST NOT reject a vault for unknown properties, unknown types or broken links; it reports them. Ordinary creation may
expose typed links whose bare names become ambiguous. Show the affected links and offer explicit repair. Do not add body
rewrites of other notes to the create. A body link to a page not yet written is normal (`unresolved`).

Bytes another editor wrote are read again, as they are. A content-hash match never makes them the bytes a pending edit
was computed from (§7.4).

### 12.4 Retype

Changing `type` is an ordinary edit of one property. The note is validated against the new type; a kind or status the
new type does not allow is shown, not dropped silently; **nothing moves**. A note in a frozen status cannot be retyped
([Types §8](pkf-0.18-types.md)). A retype that changes a record's representation (a type with `bundle`) takes the
bundle preview of [Records §6](pkf-0.18-records.md).

### 12.5 Rename and move

**The host renames, and updates the links.** In Obsidian, a rename or a move from the file explorer goes through
Obsidian, which rewrites every link to the note when *Automatically update internal links* is on (tested: every link
form, in header properties too, in milliseconds, through the editor of an open note;
`proto/review5/obsidian-linkfirst/`). Because names are titles, Obsidian's rewrite is exactly the right one:
`[[Kitchen plan]]` becomes `[[Kitchen renovation]]`. The same holds for an asset: moving `poster.jpg` in Obsidian
rewrites its asset record's `file: "[[…/poster.jpg]]"`.
- **When plainkeep renames** (a command, an agent) while Obsidian is open, it asks Obsidian to do it through the bridge
  ([Core r18 §14](../engine/core-r18.md)). Obsidian owns every inbound write made by its rename and link updater.
  Plainkeep observes those writes and waits to verify fresh bytes before proposing any repairs. A requested rename needs
  a verified target and exact read precondition at the host commit. When *Automatically update internal links* is off,
  Obsidian would stop and ask. Use a proposal when link updates are off or the required commit check cannot be made
  ([Hosts §2](pkf-0.18-hosts.md)).
- **Headless** (no host running), a PKF writer renames the file and rewrites the links itself, keeping each link's form
  and style (§9.4: a wikilink stays a wikilink, a short link stays short where it still resolves uniquely, a Markdown
  link keeps a real relative path), and verifies them by re-reading. The rename's result lists the links it updated
  ([Operations §4](pkf-0.18-operations.md)).
- **Not covered by any host**: `.base` files (Obsidian does not rewrite them), portable views under `plainkeep/views/`,
  canvases and Excalidraw files outside Obsidian, root references (§10.4), dataset schemas, and renames made in Finder, a
  shell or a Git checkout. Plainkeep reports the links that broke and offers the repair; for a note with an id it can
  show which note the link meant. An asset record whose `file` broke is never re-associated by name alone
  ([Records §5](pkf-0.18-records.md)).
- A note's `id` survives every rename. **Aliases are not added**: a rename is not a reason to keep the old name.
- A bundle's folder and members are renamed only by a person or a host; plainkeep proposes it
  ([Records §6](pkf-0.18-records.md)).

### 12.6 Supersede, archive, delete

- **Supersede**: `status: superseded` and `superseded_by`, where the type has them; the note is kept.
- **Archive**: a status the type lists (`archived`, `dropped`, `snapshot`), or a move the person makes.
- **Delete**: the person's or the host's act. Through a PKF writer, a note that a durable reference or a typed relation
  reaches is not deleted without showing what would break. A deleted record that carried `external_ids` leaves a
  tombstone, so a re-import does not resurrect it ([Records §4](pkf-0.18-records.md)). **A file that disappears is an
  observation, never a delete by itself**: not from a scan, not from a carrier, not from a case-insensitive checkout, not
  from a transfer that could not read it ([Replication §5](pkf-0.18-replication.md), [Inventory §5](pkf-0.18-inventory.md)).

### 12.7 Safe to edit anywhere

Editing a vault in any Markdown editor, with or without plainkeep, at any adoption level, is safe in this precise sense,
which every implementation MUST keep:
1. preserve bytes written by another editor. A content-hash match can still invalidate a byte precondition (§7.4);
2. nothing is deleted because a file failed to parse, was renamed, or disappeared from view;
3. no id is silently reassigned, and none is minted except as a step of an action that needs it
   ([Records §4](pkf-0.18-records.md));
4. **no note is renamed, moved or rewritten because it appeared**, or because of its type, representation or contract;
5. every operation that cannot proceed is explained, and any repair is shown before it is made;
6. **saves are not atomic for readers**: an editor can leave a file empty for a moment (in-place savers truncate, then
   write: Cursor, under a millisecond) or absent for a moment (savers that replace the file: Typora), and leave scratch
   files beside a note (`<name>.md.sb-*` from the macOS atomic write, `<name>~.md`, which Typora uses to hold the
   **old** bytes for about 20 ms, `.<name>.md.swp` from vim). Scratch names are never notes, and nothing acts on an
   empty or missing file while that observation is stale or incomplete. Core sets the rescan policy
   ([Core r18 §4](../engine/core-r18.md));
7. **only a note's bytes are part of it.** Extended attributes (Finder tags, custom attributes) are kept by Typora and
   Cursor and dropped by vim (29 of 29 saves) and Git, so nothing may depend on them.

## 13. Extensions and the write fence

PKF is extended by types, contracts, conventions, representations, native layouts, modules and host profiles, written
by people who never coordinate. This section is what every writer owes every extension it does not understand, how new
names are chosen, and how much of a vault an implementation must stop writing when it meets something it does not
support. The rule is: **preserve everything, and fence the smallest safe scope.**

### 13.1 What every writer preserves

- **Unknown keys** in any header, the manifest's and type notes' included (§5).
- **Unknown files**, anywhere, configuration paths included: a file under `plainkeep/` that no enabled feature defines is
  kept byte for byte (§3.1).
- **Unknown members** of a PKF JSON file (App. C7): a writer that rewrites a contract, binding, view or identity file
  keeps every member it does not change, at every depth, with its value.
- **Unknown feature names** in `features`, and unknown items of any list key: kept, never removed by a writer that does
  not understand them.
- **Unsupported values** (§6.1) and unreadable headers (App. H2): kept byte for byte.
- **Native formats' fields**: a native package's header (an Agent Skill's `metadata`, `allowed-tools`) is kept exactly
  as written ([Records §6](pkf-0.18-records.md)).

Removing a module, a pack or a host profile never removes these bytes: removing software may remove an experience, a
computation or an automation, never the owner's durable information ([Suite §2](pkf-0.18.md)).

### 13.2 Namespaces

**Namespaced ids** are reverse-DNS names, used for contracts, modules, operations, recipes, published features and
third-party keys:

```abnf
namespaced-id = label 1*( "." label )
label         = %x61-7A *62( %x61-7A / DIGIT / "-" )   ; lowercase ASCII letter first, 1-63 characters
```

- `org.plainkeep.*` is **reserved** for the suite and Core (`org.plainkeep.contract.asset`, `org.plainkeep.op.read@1`).
  Nobody else defines an id under it.
- An id whose first label is `local` (`local.gallery.palette`) is a **local development id**: it needs no registry, is
  never published, and a pack or module that ships one is refused by a registry ([Module SDK §8](../engine/module-sdk-1.md)).
- Every other id names its publisher by a domain the publisher controls (`io.pronto.contract.skill`,
  `com.example.gallery.palette`). Versions are appended as `@<version>` where the owner of the id says so.

**New portable keys.** A header key that an extension introduces into records it does not own is either:
1. a key the record's **local type** declares, so the vault owns the name and the extension reaches it through an
   explicit local mapping, a binding ([Contracts §§3, 6](pkf-0.18-contracts.md)); or
2. a **namespaced key**: a namespaced id followed by `.` and the key (`com.example.gallery.palette`). YAML and Obsidian
   store such a key as an ordinary text key; how Obsidian's Bases address a dotted key is `staged`
   ([Hosts §2](pkf-0.18-hosts.md)).

The core keys of §5, the keys Records and Types define, and every `_` host key are reserved: an extension never gives
them another meaning. Unknown portable extensions keep their bytes (§13.1).

### 13.3 The write fence

An implementation reads every vault under Files, whatever it lists, and SHOULD say which features and extensions it
ignores. What it may **write** depends on what it supports. Where it does not support something the vault uses, it fences
the smallest scope it can compute, says why, and writes everything else normally:

| Unsupported | Diagnostic | Scope fenced (no structured or semantic writes) | Still allowed |
|---|---|---|---|
| The vault's `suite` for writing | `suite-unsupported` | The whole vault: it opens read-only | Reading |
| `files_sync: plainkeep` or `files_sync: live`; the feature `records` | `feature-unsupported` | The whole vault: it opens read-only | Reading |
| `types` | `feature-unsupported` | Typed records (notes whose `type` names an active type note) and type notes | Other notes; a whole-file replacement a person approves |
| A convention | `feature-unsupported` | Records whose type note `uses` it | As above |
| `contracts`, or one installed contract | `feature-unsupported`, or the code [Contracts §10](pkf-0.18-contracts.md) names | Writes through a contract ([Contracts §3](pkf-0.18-contracts.md)) | Writes that go through no contract |
| A representation (`dataset`, `dataset-row`) | `representation-unsupported` ([Records §12](pkf-0.18-records.md)) | Semantic edits of the affected records: the dataset's descriptor, schema and data files | Whole-file writes a person approves |
| A native layout (`agent-skills`) | `feature-unsupported` | Every folder that has a direct child with the layout's anchor name (`SKILL.md`, [Hosts §6](pkf-0.18-hosts.md)), and everything in it | The rest of the vault |
| A feature name this implementation does not know (another suite's, or a namespaced one) | `feature-unknown` | The whole vault, because its scope is unknown: it opens read-only | Reading |
| A presentation hint (an unknown type-note hint, an unknown view presentation) | none | nothing: it is ignored | Everything |

- Listing a feature in `features` declares that the vault holds an invariant every writer must keep. An extension that
  only adds presentation, optional meaning or computation MUST NOT be listed there: it uses types, contracts, views or
  namespaced keys, which a non-implementing writer preserves (§13.1). A published extension that does define such an
  invariant states the scope a non-implementing writer must fence, and until that scope is computable from the files,
  `feature-unknown` fences the vault.
- "Fenced" means the implementation makes no structured or semantic write in that scope: no narrow header edit, no
  section edit, no create there, no write through a type or contract. Operations level 1 run by the person (a
  whole-file replacement the person approves, with the whole-file byte precondition) stays possible
  ([Operations §2](pkf-0.18-operations.md)).
- The fence binds PKF implementations, which read the manifest. Hosts that do not read it (Obsidian without the plugin,
  any Markdown editor, Git) keep editing files; their changes are outside changes that a PKF implementation reads again
  ([Replication §3](pkf-0.18-replication.md)).
- The suites and features an implementation supports for writing are the ones its claim record names
  ([Conformance §6](pkf-0.18-conformance.md)).

## 14. Claims and diagnostics

### 14.1 Claims

An implementation claims Files in its claim record ([Conformance §6](pkf-0.18-conformance.md)) with one or both of:

| Claim | An implementation that makes it |
|---|---|
| **`files-read`** | Finds and reads every header as App. H1–H4 say, the disputed fence included; reads values as App. H3 and §6.1 say; computes the raw hash, the `pkf-content/2` content hash and the semantic revision (App. C1–C3); checks names and collisions (App. N1–N2); computes both link functions, link occurrences, fragments and link bindings (§9, App. L); parses root references and reports file-reference availability (§10.4, App. L8); computes section text and the three projections (§11); reads the manifest, computes configuration roles and the write fence (§§3.1, 4, 13); applies `ignore` globs (App. I); reports every diagnostic of §14.3 it can observe; and returns the result shapes of App. R |
| **`files-write`** | Claims `files-read`, and: creates notes with the canonical serialisation (App. H6, §12.2); changes headers only by narrow writes that keep each changed list's style and every untouched byte (App. H5); never writes a value outside the model or a mixed list; holds or refuses writes to held headers (App. H4); names new notes as App. N3 says; writes links in the forms of §9.4, honouring `links` and keeping an edited link's form; writes PKF JSON files in the form of App. C7, keeping unknown members; keeps the fence of §13.3; writes nothing at the vault root except as §3 allows |

Reading ids, contests, external and derived ids, and everything else a record means, is `records-read`; minting ids and
writing asset records, tombstones and resolutions is `records-write` ([Records §12](pkf-0.18-records.md)). A Files claim
says nothing about the three checks, outcomes or proposals; those are Operations'
([Operations §1](pkf-0.18-operations.md)). An A1 repository's reference script claims `files-read`, `files-write` and
Operations level 1 ([Suite §3](pkf-0.18.md)).

A claim names its limits (for example "no canvas reader", "fragments not checked"). A claim without evidence from the
kit's runner is a statement of intent and MUST say so ([Conformance §6](pkf-0.18-conformance.md)).

### 14.2 Vectors and evidence

The vectors are normative. They migrate from the prototype folders into the kit's `vectors/files/` in M0
([Core r18 §18](../engine/core-r18.md)). A case marked `staged` is specified here but not yet run against both reference
readers and a real host; it becomes a normative vector when it has run.

| Vector set | Source | Checks |
|---|---|---|
| Header and hash | `proto/review7/props/vectors.json` (30 read cases, narrow writes); independent implementation in `proto/review7/cleanroom/`; 0.11 host captures in `proto/review6/props/` | Read branch, canonical values and body, content hash, raw hash, semantic revision; narrow-write bytes |
| Fence matrix (App. H1) | **staged** | PKF reading, `fence-disputed`, the raw-bytes branch, both reference readers, Obsidian's Properties, metadata cache, `processFrontMatter` and a Base |
| List style (App. H5.4) | **staged** | Flow and block lists with items containing `,`, `]`, `#`, `: `, quotes, empty strings and quoted wikilinks; inline and adjacent comments; CRLF; empty lists; null items; Obsidian's `parseYaml` value and untouched bytes |
| Canonical serialisation (App. H6) | **staged** | Created bytes from a template, defaults and caller values; key order; quoting; empty lists; body line endings and final newline; round trip |
| Canonical JSON files (App. C7) | New. **staged** | Key order, escapes, integers, unknown members kept on rewrite, final newline |
| Links | `proto/review6/links/` and `proto/review7/links/`; the pinned case table `jscase.py` | Saved host navigation and parse cases; round-seven cases for duplicate bare targets, explicit written paths, citation mismatch and ordinary-create impact |
| Link forms (§9.4) | **staged** | `links: markdown` and `wikilink` new links; an edited link keeping its form; Markdown path encoding; `spelling-differs`; an asset record's `.md` written form |
| Names | `proto/review6/names/` and `proto/review7/links/` | The Unicode 16.0 collision key, portability, generated link-safe components and the Git source, destination and index preflight. The saved APFS run records why the preflight includes the source tree |
| Roots (§10.4) | **staged** | Root declarations, root references in properties and Markdown links, `root-undeclared`, `root-unbound`, `external-unavailable`, a vault-only take-out that lists them |
| Write fence (§13.3) | New. **staged** | Each row of §13.3: the computed scope, the diagnostic, and that nothing outside the scope is fenced |
| Earlier vectors that still hold | `proto/review4/files/kit/` | Sections, anchors and projections, citations and drift, and the 0.10 kit's Markdown link-extraction cases (its header-grammar, slug, name-scope and resolution vectors are replaced by the ones above) |
| Host keys | Round-eight and round-nine list. **staged** | A `_color` change alters the content hash and leaves typed validation alone; a link only as a whole value |

Identity vectors (ids through a storage round trip, contests, external and derived ids) are Records'
([Records §12](pkf-0.18-records.md)). Every vector that names an Obsidian version is rerun on each new version before an
implementation relies on it ([Hosts §2](pkf-0.18-hosts.md)). The real-host records (`proto/real/`,
`proto/review6/bridge/`) are cited by the rules they ground.

### 14.3 Diagnostics

Files owns these codes ([Conformance §7](pkf-0.18-conformance.md)). **Effect**: `hold` means the affected write is not
applied and waits for a person (the outcome `held`, [Operations §5](pkf-0.18-operations.md)); `refuse` means the
affected operation is refused (`refused`); `report` means it is reported and nothing else changes. Reading is never
refused: every diagnostic leaves the file as it is.

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `invalid-utf8` | error | refuse | The file is not valid UTF-8. It has no header and no properties; its content hash is its raw hash. Structured edits are refused; a whole-file write the person approves is not (App. H4) |
| `invalid-header` | error | refuse | A header is located but is not exactly one readable YAML map: invalid YAML, a directive, a document marker, a top-level list or scalar. No properties; content hash is the raw hash. Header edits are refused (App. H2) |
| `duplicate-key` | error | refuse | Two entries project to one key. No properties; content hash is the raw hash. Header edits are refused (App. H2) |
| `key-not-text` | warning | report | A plain key resolved as null, boolean or number; it is projected to text (§6.1) |
| `unsupported-value` | warning | report | A value outside the model, kept byte for byte. An edit that would write such a value is refused; an edit that replaces it with a value in the model is allowed (§6.1, App. H5.5) |
| `number-not-portable` | warning | report | A number outside the portable range; writers write it as quoted text (§6.1) |
| `header-after-bom` | warning | hold | A byte-order mark precedes the opening fence. PKF reads the header; header writes are held, because Obsidian's writer prepends a second header (App. H4) |
| `header-lone-cr` | warning | hold | A header between exact fences contains a lone CR. PKF reads it; header writes are held (App. H4) |
| `fence-disputed` | warning | hold | The pinned liberal reading finds a different header than PKF's rule. Read with PKF's rule; content hash is the raw hash; every structured edit is held (App. H1) |
| `header-in-body` | warning | hold | The body holds a second header carrying `type` or `id` (App. H4). Every structured edit is held |
| `list-style-changed` | info | report | A narrow write rewrote a flow list in block style because an item cannot be written in flow; shown in the preview (App. H5.4) |
| `manifest-unrecognized` | error | hold | A file at `plainkeep/vault.md` fails recognition; activation is blocked until the person resolves it (§4) |
| `manifest-value-invalid` | warning | report | A manifest key has a value of the wrong form; it is read as absent, and writes that depend on it are held (§4) |
| `suite-unsupported` | error | refuse | The vault declares a suite this implementation cannot write; it opens read-only (§13.3) |
| `feature-unsupported` | warning | refuse | The manifest lists a suite feature this implementation does not implement, or a retired feature or `files_sync` value; writes in the scope of §13.3 are refused |
| `feature-unknown` | error | refuse | The manifest lists a feature name this implementation does not know; its scope is unknown, so the vault opens read-only (§13.3) |
| `name-unportable` | warning | report | A name is not portable, with one reason of App. N1 (§8.1) |
| `path-long` | info | report | The vault-relative path exceeds 200 UTF-16 code units (§8.1) |
| `name-collision` | warning | report | Two entries of one folder share a collision key (§8.2). A Git checkout that would merge them is held by the preflight ([Hosts §3](pkf-0.18-hosts.md)) |
| `same-name` | info | report | Two notes share a name in different folders and a bare link to it exists (§8.2) |
| `symlink-not-followed` | warning | report | A symbolic link or Windows reparse point was listed and not followed (App. L7) |
| `other-volume-not-followed` | warning | report | A mount point onto another volume was listed and not followed (App. L7) |
| `glob-invalid` | warning | report | An `ignore` pattern is invalid and is ignored (App. I) |
| `glob-ignored-reserved` | warning | report | An `ignore` pattern matches a dot folder or reserved configuration, and does not apply there (App. I) |
| `became-ambiguous` | warning | report | A link that had one `target` now has several; the repair is the path form (§9.4) |
| `retargeted` | warning | report | A link's `target` changed to another note; the repair is the path form (§9.4) |
| `spelling-differs` | info | report | A link's spelling differs from its target's path only by case mapping (§9.1) |
| `no-verified-spelling` | warning | hold | No written form reaches the intended file unambiguously; the writer asks before acting (§9.4) |
| `id-path-mismatch` | warning | hold | A link that carries an expected id (a citation) navigates to a note with another id (App. R; [Conventions §2](pkf-0.18-conventions.md)) |
| `broken-heading` | info | report | A fragment names a heading the target does not have (App. L6) |
| `broken-anchor` | info | report | A fragment names a block id the target does not have (App. L6) |
| `ambiguous-heading` | info | report | A fragment matches two or more headings and carries no section selector (§11, App. L6) |
| `root-invalid` | warning | report | A `roots` entry is malformed or repeats a name; it is ignored (§10.4) |
| `root-undeclared` | warning | report | A root reference names a root the manifest does not declare (§10.4) |
| `root-unbound` | info | report | A declared root has no binding on this device (§10.4) |
| `root-reference-invalid` | warning | report | A root reference does not follow the grammar, or its percent-encoding is malformed (§10.4) |
| `json-file-invalid` | warning | report | A PKF JSON file under `plainkeep/` is not valid UTF-8 JSON (RFC 8259) or has a duplicate member name; it is kept byte for byte and its owner treats it as unreadable (App. C7) |

Codes other parts own and Files refers to: `id-malformed`, `id-contested`, the `bundle-*` codes, `representation-unsupported`
(Records); `type-absent`, `reserved-key` (Types); the outcome names (Operations); transfer refusals (Transfer); inventory
refusals, including `external-unavailable` for a file reference a transfer cannot capture (Inventory). The result values of `navigate` and `target` (statuses such as `unresolved` and `host-dependent`,
reasons such as `same-name` and `unaligned-competitor`) are result vocabulary (App. R), not diagnostics.
`capability-unsupported` (0.17) is retired with the Capabilities part and never reused.

## 15. Changes from 0.17

Files 0.18 changes no rule about how a note's bytes are read, hashed or written. A vault valid under Files 0.17 is valid
under Files 0.18, byte for byte, except one whose manifest names `files_sync: live`, which opens read-only.

### Changed
- Files is the physical layer only. What files mean as records moved to the new part Records: identity, ids, contested
  ids, external and derived ids (0.17 §12, App. C5's construction), actors and provenance (0.17 §14.1), organisations,
  access and privacy (0.17 §§14.2–14.3), module requests (0.17 §14.4), the meaning of `file`, `media_type` and `bytes`
  (0.17 §10.1) (R169, R175, R177, R240).
- "Record" now means any independently addressable unit of meaning; every note is a record of the representation
  `document`. 0.17's "a note with an active type or PKF identity" is now a typed or identified record (R170, R171).
- §3.1 `plainkeep/` gains `contracts/`, `bindings/`, `views/`, `identity/tombstones/` and `identity/resolutions/`, with a
  table of the part that defines each path; nothing operational is written there (R176, R207).
- §4 `features` names `contracts`, the representations `dataset` and `dataset-row`, the conventions `agent` and
  `collection`, and the native layout `agent-skills`; a feature name has a grammar, and namespaced feature names are
  allowed. A native layout is the one host profile that is a feature (R186, R187, R237).
- §4 `files_sync`: `live` is retired with cross-member live-document replication (R234); `retire_after` is
  Replication's. Activation previews Records' marker keys and folders that would become bundles (R173, R186).
- §7.2 every file that is not a note has its raw hash as content hash; a convention's change-detection digest (the
  canvas comparison) is never called the content hash. This resolves 0.17's contradiction between Files §10.2 and
  Conventions §5.8 (R240).
- §10 is "Files that are not notes": assets, structured files, data, package and configuration files, external roots.
  Nothing in a file grants execution (R190). Local fidelity and reference completeness are separate: an unavailable
  reference never blocks a vault-only take-out (R199).
- The write fence (0.17 §4) is rewritten as §13.3, **fence the smallest safe scope**: only an unknown invariant of
  unknown scope fences the vault; a native layout fences only folders holding its anchor; an unsupported representation
  fences its records; an unsupported contract fences contract writes; presentation hints are ignored (R237).
- Cross-references follow the 0.18 parts: Inventory (logical vault, `pkf-tree/2`, round trip), Storage (placement,
  publication), Transfer, Replication, Conformance (claims, kit, registry), Core r18 (R191, R240).
- The version line says **Files 0.18**; 0.17's said Files 0.16 (R241, Astra M17).

### New
- §13 Extensions and the write fence: what every writer preserves, namespaced ids and keys (`org.plainkeep.*` reserved,
  `local.*` development ids), the fence table (R237).
- App. C7, the canonical JSON file form for PKF JSON files (R176).
- Diagnostics `feature-unknown`, `json-file-invalid` (R237, R176).
- Vectors: canonical JSON files, the write fence (R239).
- Restored: the normative appendices H, C, N, L, I and R, which Files 0.17 lost, updated to 0.18: references to Inventory,
  Transfer, Records and Core r18; App. L6 states the fragment dependency an index must track; App. L8's ABNF uses a
  case-sensitive literal for `root:` (R241, Astra M17, R205).

### Removed
- `capability-unsupported`: the Capabilities part is retired, and its features with it (R191). The code is never reused.
- The feature `records` (reserved in 0.17): dense data is the `dataset` representation (R160, R174); a vault listing
  `records` stays read-only.
- Moved to Records with their codes: `id-malformed`, `id-contested`, `external-id-overlap`, `claim-required`,
  `bad-external-id`, `bad-vault-id` (R175, R240).

---

## Appendix H. The header (normative)

The shared vectors (§14.2) settle disagreements between these rules and the reference implementations.

### H1. Location

The header is found from the file's bytes by these steps. Nothing in them depends on YAML or on a host.

1. **Decode.** Decode the bytes as UTF-8, strictly. On failure the file is `invalid-utf8`: it has no header, no
   properties and no body for link extraction, and its content hash is its raw hash (C2).
2. **Byte-order mark.** If the text begins with U+FEFF, set it aside; let *T* be the rest. Otherwise *T* is the text.
3. **Fence lines.** Split *T* into lines at each LF. A line's terminator is LF, or CR LF when a CR precedes the LF; the
   last line may have no terminator. A CR not followed by LF is an ordinary character in this step.
4. **Opener.** *T* has a header only if its first line is exactly `---` with the terminator LF or CR LF.
5. **Closer.** The closer is the first later line whose text, without its terminator, is exactly `---`. Its terminator
   is LF, CR LF, or none (the line ends the file).
6. **Result.** With an opener and a closer, the **header text** is the lines strictly between them, with their
   terminators, and the **body** is everything after the closer's terminator (empty when the closer ends the file).
   Otherwise the file has no header, and the body is the whole decoded text, a byte-order mark included.
7. **The liberal reading.** Compute a second reading, *L*, with these rules: a leading U+FEFF is set aside; lines end at
   LF, CR LF or a lone CR; the opener is a first line exactly `---` with any of those terminators; the closer is the
   first later line that **begins with** `---`, or that is `...` followed only by spaces or tabs. *L* is pinned. It is the
   union of the readings PKF has observed in hosts or knows from common front-matter readers: Obsidian's metadata cache
   (what Properties shows), PKF 0.15's own rule, and the YAML document end marker as Jekyll reads it. No implementation
   reads a vault with *L*; it only decides disputes, so that a dispute is the same for every implementation whatever
   host is installed.
8. **Disputed.** The file is **`fence-disputed`** when PKF's reading (steps 1–6) and *L* differ in whether the file has a
   header, or in where the header text ends. (*L* never closes later than PKF's rule.) A disputed file is read with steps
   1–6; its content hash is its raw hash (C2); every structured edit of it is held (H4); and it is reported. A PKF writer
   never produces a disputed file (H5, H6).
9. A file with an opener and no closer in either reading has no header and is not disputed.

When the matrix below shows a host reading that *L* does not cover, the next suite version widens *L* and adds the case
to the vectors.

**History.** 0.15 closed a header at the first later line beginning with `---` or at a line that is `...`, and reported
`fence-not-exact`. Its two reference readers disagreed: `proto/review7/props/props12.py` never treats `...` as a closer,
while `proto/review7/cleanroom/independent_codec.py` does, so on `---\nx: y\n...\nbody\n` the first finds no header
(content hash `efaaa595…`) and the second finds `{x: y}` (`8d89a544…`). The Obsidian fixture behind 0.15's `...` rule
(`proto/review6/props/fixture.py`, `dots-end`) had a real `---` line after the `...`, so `...` alone was never shown to
end a header in a host. 0.16 adopted the exact rule that mdbase 0.3.0 also uses, and gave the disputed case one expected
answer; 0.17 and 0.18 keep it unchanged.

**The fence matrix** (`staged`). Each case runs against both reference readers (updated to this rule) and against
Obsidian (Properties view, metadata cache frontmatter position, `processFrontMatter`, and a Base), on each supported
version, desktop and mobile, recording the body offset as well as the properties. It runs before M0 exits
([Core r18 §18](../engine/core-r18.md)); until then the host column is `staged`, and [Hosts §2](pkf-0.18-hosts.md)
records what Obsidian does. Inputs are written as escaped strings (`\n` LF, `\r` CR, `\t` tab, `﻿` the BOM).

| Case | Input | PKF reading | Diagnostics | Hash branch | 0.15 `props12` | 0.15 clean-room | Host |
|---|---|---|---|---|---|---|---|
| `dots-standalone` | `---\nx: y\n...\nbody\n` | No header; the body is the whole text | `fence-disputed` | raw-bytes | No header, `efaaa595…` | Header `{x: y}`, `8d89a544…` | staged |
| `dots-then-dashes` | `---\nx: y\n...\nz: 1\n---\nbody\n` | Header text `x: y\n...\nz: 1\n`: a document marker, so no properties | `fence-disputed`, `invalid-header` | raw-bytes | Header, unreadable (raw bytes) | Header `{x: y}` closed at `...` | staged (the shape of 0.11's `dots-end`) |
| `dash-space` | `---\nx: y\n--- \nbody\n` | No header | `fence-disputed` | raw-bytes | Header `{x: y}` | Header `{x: y}` | staged |
| `dash-tab` | `---\nx: y\n---\t\nbody\n` | No header | `fence-disputed` | raw-bytes | Header `{x: y}` | Header `{x: y}` | staged |
| `four-dashes` | `---\nx: y\n----\nbody\n` | No header | `fence-disputed` | raw-bytes | Header `{x: y}` | Header `{x: y}` | staged |
| `dash-x` | `---\nx: y\n---x\nbody\n` | No header | `fence-disputed` | raw-bytes | Header `{x: y}` | Header `{x: y}` | staged |
| `no-closer` | `---\nx: y\nbody\n` | No header | none | no-header | No header | No header | staged |
| `bom` | `﻿---\nx: y\n---\nbody\n` | Header `{x: y}`, body `body\n` | `header-after-bom` | readable-header | Header `{x: y}` | Header `{x: y}` | staged (0.11: Properties shows it; `processFrontMatter` prepended a second header) |
| `lone-cr` | `---\rx: y\r---\rbody\r` | No header: the first line is not `---` ended by LF or CR LF | `fence-disputed` | raw-bytes | Header `{x: y}` | Header `{x: y}` | staged (0.11: Properties shows a header) |
| `closer-at-eof` | `---\nx: y\n---` | Header `{x: y}`, empty body | none | readable-header | Header `{x: y}` | Header `{x: y}` | staged |
| `exact-crlf` (control) | `---\r\nx: y\r\n---\r\nbody\r\n` | Header `{x: y}`, body `body\r\n` | none | readable-header | Header `{x: y}` | Header `{x: y}` | measured (0.11) |

Expected hashes (raw hash, then content hash; computed with the rules of this part on 10 Dec 2026 and recomputed on
13 Dec 2026 with identical results; normative once the matrix has run):

```
dots-standalone   1321427299d81b3549d0c7be36d1d247d6dad27da5c486641f84a77554070bad
                  1321427299d81b3549d0c7be36d1d247d6dad27da5c486641f84a77554070bad
dots-then-dashes  f54bead6a19257615a8275b1d764c1225c37ce35afa1962cc7d75c727e72308c
                  f54bead6a19257615a8275b1d764c1225c37ce35afa1962cc7d75c727e72308c
dash-space        fd674a309f8f482f77fac874ca4a8166efd929571bf0de5de79468d46a90674c
                  fd674a309f8f482f77fac874ca4a8166efd929571bf0de5de79468d46a90674c
dash-tab          22471423e23a6ee94b7034e209c317a0cd06f2d7923c56a349e3357412ef794d
                  22471423e23a6ee94b7034e209c317a0cd06f2d7923c56a349e3357412ef794d
four-dashes       0f228e5fd74d5f3b64c8c1f4d5f9865a6dd0dd03a9e6cdcc3a0489447ee9a1dc
                  0f228e5fd74d5f3b64c8c1f4d5f9865a6dd0dd03a9e6cdcc3a0489447ee9a1dc
dash-x            05039666492bebc653d016a7a6fff6cf5648e7a07e547681920d1a1acafc6594
                  05039666492bebc653d016a7a6fff6cf5648e7a07e547681920d1a1acafc6594
no-closer         28579936d5a758fb037d287cbffe2f5113215a6093ce2d22c50275f0dcc1b0e0
                  8c4752e2dfc69b235c90ee2543efa83eaf914e6ff6bc93f491fa1cc5bcc89317
bom               db4cefc74acd4a8db63198cd4804bcb84bb8f321226167fe86ec486c0a95542c
                  8d89a544c3fdabde15100fe850405ff3212460dbdef75973baca74705b07c99c
lone-cr           ce3b4780d85fd636f02c9d4eca9253ba3d4acd6bc9576ee86c37988044ffc667
                  ce3b4780d85fd636f02c9d4eca9253ba3d4acd6bc9576ee86c37988044ffc667
closer-at-eof     95e0d62521d6751b9a77f78c1cb44e90ee8851eac265572ac2d6c4a399404677
                  9605e720bc465e00649a0c985fa513872bc4441d9b94c2cf185cb5e971b42370
exact-crlf        46383311358df813e70854d467143605eaf719bd2c45e82c89871eca8585edf4
                  8d89a544c3fdabde15100fe850405ff3212460dbdef75973baca74705b07c99c
```

`dots-standalone` is the case on which the two 0.15 readers disagree; its one expected answer is: no header,
`fence-disputed`, content hash equal to the raw hash `1321427299d8…0bad`. Both reference readers MUST be brought to this
answer before M0 exits.

### H2. Reading

The header text is read as YAML 1.2 with the core schema, as Obsidian reads it (§6.1), as exactly one YAML document. It
MUST be empty, only comments and blank lines (the empty map), or a block mapping at indentation zero. Anything else is
**`invalid-header`** and the note has no properties: a block sequence or a scalar at the root, a flow collection at the
root, invalid YAML (a value `a: b` inside a plain value, a tab before a key, an unclosed quote, a complex key), a
directive (a line beginning with `%`), or a document marker (a line beginning with `---` or `...` followed by a space, a
tab or the end of the line). Two entries whose keys project to the same key (H3) are **`duplicate-key`** and the note
has no properties. (Whether Obsidian shows properties for a flow mapping at the root is `staged`.)

A CR not followed by LF inside the header text is a line break for YAML. The header is read, and reported
`header-lone-cr` (H4). A header after a byte-order mark is read, and reported `header-after-bom`.

### H3. Value model

`null`; `true`/`false`; numbers as exact decimals (from the source text: `017` is 17, `0x1F` is 31, `0o17` is 15, `1e3`
is 1000, `12.50` equals `12.5`); text; lists of these. A plain scalar key that resolves as null, boolean or number is
projected to text as §6.1 says (`key-not-text`). Other values are `unsupported-value`. Keep their source bytes and encode
them with the tag in C2 for hashing.

### H4. Diagnostics and holds

The header diagnostics are a closed set: `invalid-utf8`, `invalid-header`, `duplicate-key`, `key-not-text`,
`unsupported-value`, `number-not-portable`, `header-after-bom`, `header-lone-cr`, `fence-disputed`, `header-in-body`.
Their effect on writes:

| Diagnostic | Header edits | Body (section) edits |
|---|---|---|
| `invalid-utf8` | refused | refused |
| `invalid-header`, `duplicate-key` | refused | allowed: they leave the header's bytes untouched |
| `header-after-bom`, `header-lone-cr` | held | allowed |
| `fence-disputed`, `header-in-body` | held | held: where the body begins, or which header is the note's, is disputed |
| `key-not-text`, `number-not-portable` | allowed (H5) | allowed |
| `unsupported-value` | allowed, except an edit that would write a value outside the model | allowed |

A whole-file replacement that a person approves is not a structured edit; it is always possible, with the whole-file byte
precondition ([Operations §4](pkf-0.18-operations.md)).

**`header-in-body`.** The body, outside fenced code, contains a line that is exactly `---`, a later line that is exactly
`---`, and at least one line between them; and those lines, read by H2–H3, are a map with a key `type` or `id`. Only the
first such block is reported. This is what native template insertion with the cursor at the very start of a note leaves
behind: the template is pasted before the existing header, which then becomes body text
([Types §7](pkf-0.18-types.md)). (`staged`: no vector yet.)

### H5. Narrow writes

A **narrow write** changes the entries of the keys it names and nothing else. It is a function of the current bytes and
the edit, so the same edit applied to fresh bytes gives a defined result ([Operations §4](pkf-0.18-operations.md)).

**H5.1 Entries.** Within the header text, split at LF or CR LF, an **entry** begins at a line at indentation zero that is
a key line (`key:` followed by a space, a tab or the end of the line) and extends over its continuation lines: the
following lines that are blank, begin with a space or tab, or begin with `-` followed by a space or the end of the line,
and comment lines (optional spaces, then `#`) that are followed by further continuation lines. Trailing blank and comment
lines are not part of the entry. Every line outside an entry is untouched by every narrow write.

**H5.2 Edits.**
- **Set an existing key**: the entry's lines are replaced by the written entry (H5.3, H5.4).
- **Set a new key**: the written entry goes immediately after the last line of the last entry, before any trailing blank
  or comment lines; in a header with no entries, at the start of the header text. Several new keys go in the order the
  edit gives them.
- **Remove a key**: the entry's lines are deleted.
- Written lines end with the terminator of the opening fence (LF or CR LF).
- Every other byte is kept: untouched lines and their line endings, both fences, the body. A comment inside a replaced
  entry is lost with it; the preview shows the lines removed.

**H5.3 Scalars and keys.** A text value *s* is written **plain** unless any of these holds, in which case it is written
**double-quoted**:
1. *s* is empty, begins or ends with a space or tab, or contains LF or CR;
2. *s* contains a character U+0000–U+001F, U+007F–U+009F, U+2028, U+2029 or U+FEFF;
3. read plain by H3, *s* would not be text (it would be null, a boolean or a number), or it matches `^[-+]?[0-9]+$`,
   `^[-+]?(\.[0-9]+|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?$` or a `.inf` / `.nan` spelling (`[-+]?\.(inf|Inf|INF)`,
   `\.(nan|NaN|NAN)`);
4. *s* begins with one of `, [ ] { } # & * ! | > ' " % @` or a backtick, or with `-`, `?` or `:` followed by a space, a
   tab or nothing;
5. *s* contains `: `, `:` followed by a tab, ` #`, a tab followed by `#`, or ends with `:`;
6. *s* is `---` or `...`, or begins with `--- ` or `... `;
7. *s*, ASCII-lowercased, is one of `yes`, `no`, `on`, `off`, `y`, `n` (YAML 1.1 booleans: Obsidian reads them as text
   either way; older YAML readers would not).

The **double-quoted form** is `"`, the characters of *s* with `"` written `\"`, `\` written `\\`, and U+0000–U+001F
written as `\b`, `\t`, `\n`, `\f`, `\r` for backspace, tab, LF, form feed and CR and as `\u00xx` (lowercase hex) for the
rest, then `"`. Every other character is written as itself (YAML 1.2 allows every other character inside double quotes).

A **number** is written in its exact decimal spelling (C2). A non-portable number is written as the double-quoted form of
that spelling. **Booleans** are `true` and `false`. **Null** is nothing: the entry is `key:` with no trailing space. A
**key** is written plain when it would be written plain as a value and contains neither `:` nor `#`; otherwise in the
double-quoted form. A written scalar entry is `key: value` (one space).

Reference: `needs_quotes`, `fmt_scalar` and `fmt_entry` in `proto/review7/props/props12.py`.

**H5.4 Lists and their style.**
- An **empty list** is written `key: []`, whatever the prior style.
- A non-empty list replacing a **block list** is written in block style: `key:` and then one line per item,
  `<indent>- <item>` (a null item is `<indent>-`). `<indent>` is the indentation of the first item of the list being
  replaced (zero or more spaces).
- A non-empty list replacing a non-empty **flow list** (`key: [a, b]`, on one line or several) is written in flow style on
  one line: `key: [` the items separated by `, ` `]`. An item is written as in H5.3, and is also double-quoted when it
  contains `,`, `[`, `]`, `{` or `}`. When an item cannot be written in flow (a null item, which flow style cannot hold),
  the list is written in block style with two-space indentation and the write reports `list-style-changed` in its
  preview.
- A non-empty list for a **new key**, or replacing a scalar, a null or an empty `[]`, is written in block style with
  two-space indentation (`  - a`).
- Spacing inside an existing flow list (`[ a,b ]`) is not kept; the style (flow or block) is.

Writers do not write mixed lists (a list whose items are of more than one kind). Obsidian's Properties editor rewrites
flow lists to block lists; that is a host write ([Hosts §2](pkf-0.18-hosts.md)), not a rule for PKF writers.

**H5.5 What a narrow write never does.**
- It never writes a value outside the model (H3), or a mixed list. It may replace an unsupported value with a value in
  the model when the edit names that key.
- It never writes a header that H4 holds or refuses; the edit is held or refused instead, never widened into a whole-file
  write.
- It never delegates to a host's whole-header rewriter, such as Obsidian's `processFrontMatter` (§6.1).
- It never changes a byte outside the entries it edits.

**H5.6 A file without a header.** Setting keys on a file that has no header creates one: `---`, the entries, `---`, each
line ended by the terminator of the file's first line if that is CR LF, else LF, placed before the first byte of the
file. Lists are written in block style (H5.4). The body bytes follow unchanged. A file that begins with a byte-order
mark, or that is `fence-disputed`, is held instead (H4).

**H5.7 Body edits.** Lines a body edit inserts end with the first line terminator found in the body (LF, CR LF or CR), or
else the opening fence's, or else LF. Untouched body bytes are identical. Section spans are §11's; the body edit
vocabulary is [Operations §4](pkf-0.18-operations.md)'s.

Evidence: 2,430 edits through this writer were read back by Obsidian with every edited key exactly as intended and every
untouched key, untouched line, both fences and the body byte for byte; the quoting rule decided 3,080 strings, 2,974 as
Obsidian decides, 106 quoted where Obsidian does not, 0 the other way (`proto/review6/props/`). The style rule of H5.4 is
`staged`.

### H6. Canonical serialisation of a new note

A PKF writer that creates a note writes exactly these bytes. The inputs are the header map *M* (values in the model, no
mixed lists, no unsupported values), the body *B*, and three key orders: the template's header order *T*, the type's
property order *P* ([Types §3](pkf-0.18-types.md)), and the insertion order *I*.

1. **Key order.** First every key of *T*, in *T*'s order, including keys whose value stays empty; then every key of *P*
   that is in *M* and not yet written, in *P*'s order; then every remaining key of *M* in *I*'s order. *I* is the
   caller's keys in the order the request gives them, then the keys the writer adds itself, in this order: `id`,
   `status`, `generated_by`, `derived_from`. A note with a type and no template has *T* = (`type`). A note with no type
   has empty *T* and *P*.
2. **No header when empty.** If *M* is empty the file is the body alone.
3. **Header.** Otherwise the file begins with `---` LF, then one entry per key in that order, then `---` LF. A scalar
   entry is written as H5.3 says; null is `key:`; an empty list is `key: []`; a non-empty list is block style, `key:` LF
   then `  - <item>` LF per item (a null item `  -`). Every line ends with LF.
4. **Body.** *B* with every CR LF and lone CR changed to LF. If the result is empty, nothing follows the header.
   Otherwise every trailing LF is removed and exactly one LF is appended. Nothing else in *B* changes: a template's
   leading blank line stays.
5. **Encoding.** UTF-8, no byte-order mark. Keys and values are written as given; the file name, not the content, is
   NFC-normalised (N3).
6. **Check.** Reading the result by H1–H3 MUST give back *M*, in key order, and the body; it is never `fence-disputed` and
   has no header diagnostic other than `key-not-text` or `number-not-portable`. A writer that cannot meet the check does
   not write.

Example: the Meeting template of [Types §7](pkf-0.18-types.md), with properties `start`, `people`, `projects`, the
statuses `scheduled`, `held`, `cancelled`, `ids: on-reference` and no defaults; the caller gives the title `Weekly sync`,
`start: 2026-12-10T09:00` and `people: ["[[/People/Anna]]"]`. The note is `Meetings/2026-12-10 Weekly sync.md` with
these bytes:

```
---
type: meeting
status: scheduled
start: 2026-12-10T09:00
people:
  - "[[/People/Anna]]"
projects: []
---

# Weekly sync

## Notes

## Actions
```

(`status` comes from the template's order with the first applicable status; `start` is plain because H5.3 does not quote
it; the wikilink is quoted because it begins with `[`; the template's blank line after the closing fence is kept; the file
ends with one LF.) `staged`: the vector set of §14.2.

A materialised asset record with no asset type is created the same way, with *T* and *P* empty and *I* the keys
[Records §5](pkf-0.18-records.md) gives, in its order.

## Appendix C. Hashes, revision, preconditions, ids (normative)

### C1. Raw hash

The raw hash of a file is the lowercase hexadecimal SHA-256 of its exact bytes, 64 characters. It is defined for every
file, whatever the content-hash branch, and it is the hash Inventory's entries, Storage's objects and every transfer use
([Inventory §2](pkf-0.18-inventory.md), [Storage §3](pkf-0.18-storage.md), [Transfer §2](pkf-0.18-transfer.md)).

### C2. Content hash, codec `pkf-content/2`

Strictly decode the file as UTF-8. On failure, report `invalid-utf8` and no header diagnostic; the branch is `raw-bytes`
and the content hash is the raw hash (C1). Otherwise locate the header under H1:
- if the file is `fence-disputed`, or the located header is unreadable (`invalid-header`, `duplicate-key`), the branch is
  `raw-bytes`, the content hash is the raw hash, and the diagnostics are reported;
- otherwise the branch is `readable-header` (the readable map; a readable empty header gives the empty object) or
  `no-header` (the empty object, with the whole decoded text as the body).

For `readable-header` and `no-header`, the content hash is the lowercase hex SHA-256 of these concatenated bytes:

1. The map as canonical JSON, encoded in UTF-8. Sort object keys by unsigned UTF-16 code units and keep list order. Emit
   no syntactic whitespace. Escape quote and backslash, and escape U+0000–U+001F using the JSON short escapes for
   backspace, tab, LF, form feed and CR, or lowercase `\u00xx` for the rest. Emit other Unicode scalar values directly.
   Preserve Unicode in keys and values.
2. One LF byte (`0x0a`).
3. The body encoded in UTF-8. Change CRLF and lone CR to LF. Strip leading and trailing lines made entirely of ASCII
   spaces or tabs, including empty lines. The remaining lines keep every other byte and end with exactly one final LF. An
   empty body contributes zero bytes.

For a number, derive its exact decimal coefficient and exponent from the YAML scalar. Convert octal and hexadecimal
integers exactly. Treat all forms of zero as `0`. For any other number, remove leading coefficient zeros and shift
trailing coefficient zeros into the exponent. Let `d` be the remaining digits and `e` the power of ten multiplying that
integer. Set `a = len(d) + e - 1`. Use fixed-point notation for `-6 <= a < 21`, placing the decimal point and zeros as
needed. Otherwise, write one digit, a point and the remaining digits if any, then `e` and the signed exponent `a` with no
leading zeros. A positive exponent has `+`. Prefix negative numbers with `-`. For example, `-0.00`, `0x1F`, `12.50`,
`1e-6` and `1e21` emit `0`, `31`, `12.5`, `0.000001` and `1e+21`. Use this rule for portable and non-portable numbers.
Never round the coefficient through a floating point conversion or decimal arithmetic context. This **exact decimal
spelling** is also what a writer writes for a number (H5.3), and what Records uses for a dataset's decimal cells
([Records §7](pkf-0.18-records.md)).

Encode an unsupported value as `{"$unsupported":"source"}` with the value's source in place of `source`. Use the
unsupported YAML node's spelling from its first through its last token, including its tag or anchor if present. Exclude
the parent key, colon, sequence marker, space before the first token, and any final YAML comment outside the node.
Preserve spelling, indentation and comment lines between the first and last tokens. Normalize line endings in this
source to LF and strip trailing ASCII spaces and tabs from each line. In a block sequence an unsupported item uses the
same tag in its list position. Encode a flow collection containing nested nodes or other unsupported items as one
unsupported value. An ordinary supported string goes through JSON string encoding, so its value cannot equal this
object.

`pkf-content/2` gives the same value as 0.15's semantic content hash for every file whose header H1 locates the same
way, including the 30 read cases of `proto/review7/props/vectors.json`. It differs for files that were read with a closer
other than an exact `---` line, or with a lone-CR opener, which are now `fence-disputed` or have no header.

### C3. Semantic revision

The semantic revision is the lowercase hex SHA-256 of the NFC vault-relative path in UTF-8, one LF, and the ASCII
lowercase hex content hash.

### C4. Byte precondition

The byte precondition is the raw hash (C1) of the bytes the edit was computed from, regardless of the content-hash
branch, plus the file instance evidence the host supplies. A rebaseable narrow edit adds the prior value of each key or
list item it changes, and at commit is recomputed against the fresh bytes and checked against their raw hash in the same
step ([Operations §4](pkf-0.18-operations.md)). A create's precondition is a free destination: no entry of the target
folder has the new name's collision key (N2).

### C5. External and derived ids

The construction of external and derived ids (`pkf-external-id/1`), the canonical claim and the ingestion order are
[Records §4](pkf-0.18-records.md)'s. They moved there in 0.18 unchanged in their bytes: an id derived under Files 0.17
from the same vault id and the same claim string is the same id.

### C6. Tree hash

The tree hash is `pkf-tree/2`, defined in [Inventory §3](pkf-0.18-inventory.md). Files fixes two things about it: the
hash of each file entry is its raw hash (C1), and each entry's path is the bytes the file system returned, not normalised
(unlike the semantic revision, which uses the NFC path).

### C7. Canonical JSON files

PKF JSON files (contracts, bindings, views and identity files under `plainkeep/`, and the JSON artifacts Records defines,
such as a dataset's `schema.json` and a provenance artifact) are read as UTF-8 JSON (RFC 8259) with a leading U+FEFF
set aside. A file that is not valid JSON, or that has two members with the same name in one object, is
`json-file-invalid`: it is kept byte for byte, and the part that owns it treats it as unreadable.

A PKF writer that creates or rewrites such a file writes exactly this form:
1. UTF-8, no byte-order mark, LF line endings, one final LF.
2. Two-space indentation. An object is `{`, LF, one member per line (`"name": value`, members separated by `,` at the end
   of the line), LF, `}`; an array likewise with `[` and `]`. An empty object is `{}`, an empty array `[]`.
3. Object members sorted by the unsigned UTF-16 code units of their names, as C2 sorts keys.
4. Strings escaped as C2 escapes them: `\"`, `\\`, the short escapes for backspace, tab, LF, form feed and CR, lowercase
   `\u00xx` for the rest of U+0000–U+001F, every other scalar value written directly.
5. Numbers only as integers whose magnitude is at most 2^53 − 1, written in plain decimal with no sign for zero, no
   leading zeros and no exponent. Every other number (a fraction, an amount, a large integer) is written as a string by
   the format that defines the member; a reader never turns such a string into a binary float.
6. `true`, `false` and `null` as themselves.
7. Members the writer does not know are kept with their values (§13.1), and placed by rule 3 like the others.

Two writers that write the same value write the same bytes, so two copies that record the same fact do not conflict.

## Appendix N. Names (normative)

N1. **Portable** (§8.1), per path component: no character in `< > : " / \ | ? *` or U+0000–U+001F, U+007F; in a note's
name and every folder component on its path also avoid `# ^ [ ] |` and `%[0-9A-Fa-f]{2}`. A name is not a Windows device
name (`CON PRN AUX NUL COM0–COM9 LPT0–LPT9 COM¹ COM² COM³ LPT¹ LPT² LPT³`, any case, compared on the part before the first
dot); no leading dot; no trailing dot or space; at most 255 UTF-8 bytes; NFC. Path at most 1023 UTF-8 bytes; `path-long`
above 200 UTF-16 code units. Diagnostic `name-unportable` with one of `forbidden-character`, `link-delimiter`,
`percent-escape`, `device-name`, `leading-dot`, `trailing-dot-or-space`, `too-long`, `not-nfc`.

N2. **Collision key**: NFC(full case fold(NFD(name))), Unicode's canonical caseless match (D145), with the pinned Unicode
16.0 tables. Two entries of one folder with equal keys: `name-collision`; in a Git checkout also the entries of the index
and of the source and destination trees, checked before checkout. (NFC(fold(NFC(x))) splits 60 classes of canonically
equivalent names in a 63,881-class sample; D145 splits none. Python 3.12 ships Unicode 15.0, which misses 27 mappings
this Mac's APFS applies.) (Link matching uses ECMAScript `toLowerCase` instead, §9.1: the two answer different
questions.) mdbase 0.3.0 pins Unicode 17.0; the difference is a divergence of the mdbase profile, with fixtures
([Hosts §5](pkf-0.18-hosts.md)).

N3. **Names plainkeep writes** (§8.3): replace each forbidden character or percent escape with a space; collapse
whitespace runs to one space; trim; remove leading and trailing dots; empty → `Untitled`; a device name → ` note`
inserted after the device part; NFC; cut to 255 bytes at a character boundary; while the collision key is taken in the
folder, append ` 1`, ` 2`, … before the extension (`Weekly sync 1.md`, `poster.jpg 1.md`).

N4. **Not distinguishable**: iCloud names a name collision between devices `name 2.md`, which is also how a person or
Obsidian may name a second note; plainkeep never treats a ` 2` name as a conflict by its name alone
([Replication §5](pkf-0.18-replication.md)).

## Appendix L. Links (normative)

### L1. Where links are (AST)

The body is parsed as **CommonMark 0.31.2** with two inline extensions, WIKILINK and EMBED, tried at a `[` (resp. `!`)
**before** the link and image rules. Constructs CommonMark tries first at an earlier position (code spans, autolinks,
raw HTML, backslash escapes, entity references) win by position, as in CommonMark: scanning is left to right.

```
WIKILINK = "[[" T "]]"          EMBED = "![[" T "]]"
T        = (!('[' / ']' / '`' / LF / CR) CHAR)+       ; no backtick, no line ending (D15)
```

(A parsing expression: `!x` is a negative look-ahead, `CHAR` any Unicode scalar value.)

- A `[` preceded by a backslash escape is text: `\[[a]]` is not a wikilink.
- A wikilink can appear inside the text of a Markdown link (`[see [[a]]](b.md)` gives two occurrences: the link to `b.md`
  and the wikilink `a`).
- `[[a]](b.md)` is the wikilink `a` followed by the text `(b.md)`.

For the CommonMark parse, CR LF and a lone CR are line endings (G-L1); tabs in block indentation expand to the next
multiple of 4 columns (G-L21). A link whose destination is empty (`[t]()`, `[t](<>)`, `[x]: <>`) is consumed as a link, so
its text is not re-scanned, but it is not an occurrence (G-L20). A full reference with a blank label (`[x][ ]`) is not a
link and does not fall back to a shortcut (G-L16).

Link **occurrences**, in this order:
1. header string values (scalars, and list items in order) whose whole text matches WIKILINK below (`source: "[[x]]"`, a
   block list of `"[[a]]"`, `"[[b]]"`), in file order of the keys. The body's WIKILINK grammar applies, so a header string
   `[[a`b]]` is not an occurrence (G-L18);
2. body occurrences in document order of their opening character: WIKILINK, EMBED, Markdown inline links and images,
   full/collapsed/shortcut reference links and images. A reference definition is not an occurrence; a definition that no
   link uses is ignored. Text inside fenced or indented code, code spans, autolinks and raw HTML (inline or block) is
   never a link.

With the optional canvas reader (§10.2), a canvas's `file` nodes and the links in its `text` nodes are occurrences too, in
the order of the canvas's `nodes` array.

For a Markdown link or image, the **destination** is the CommonMark destination after backslash escapes and entity
references are decoded (no percent-decoding yet, no URL normalisation). Reference labels are matched by: trim SP/TAB/LF,
collapse each run of them to one space, then the pinned full case fold, code point by code point, with no normalisation
(D16, G-L16; CommonMark says "Unicode case fold"; markdown-it and commonmark.js use `toLowerCase().toUpperCase()`, which
differ for U+0131 and U+0130). The first definition of a label wins.

### L2. Link text

As §9.1: a wikilink's text T splits at its first `|` (not at position 0) into path-and-fragment and label; a trailing `\`
of the first part is dropped; NBSP becomes a space; the result is trimmed and NFC-normalised; the link path is the part
before the first `#`, the fragment the rest. A Markdown destination is external when it contains `:` before any `/` and
does not start with `./` or `../`; otherwise it is decoded with ECMAScript `decodeURI` semantics, and a malformed `%`
sequence means there is no link. A destination that is a root reference is external here and is read by L8. Reference:
`resolver11.parse_link`.

### L3. The inventory

The inventory of notes and assets is the list of vault-relative paths of every note, asset and configuration file (NFC,
as §3.3), with ignored paths included (they still resolve) and configuration marked (§3.1). Files under external roots
are never in it. Case matching uses ECMAScript `toLowerCase` with the pinned deltas of `jscase.py`.

### L4. `navigate`

As §9.2, steps 1–5, with ties returned as `host-dependent` with the candidates in Obsidian's ranking (path-prefix group,
then UTF-16 length). Reference: `resolver11.navigate`.

### L5. `target`

As §9.3: reject bare duplicates before exact root matching. Then check explicit exact path, exact relative path, unique
name or unique aligned suffix with no string-suffix competitor. Markdown by real path only; then the agreement check
against L4 (`host-differs`). Reasons: `same-name`, `same-suffix`, `unaligned-competitor`, `host-differs`, `bundle-main`
(ambiguous); `no-such-name`, `no-such-path`, `outside-vault`, `bad-path`, `not-aligned`, `needs-extension` (missing).
Configuration is never a bare-name candidate. A bare name whose candidates include a bundle's main file never targets,
even when it is unique (`bundle-main`; [Records §6](pkf-0.18-records.md)). Written forms follow §9.4. An action by id
follows [Records §4](pkf-0.18-records.md), not these rules.

### L6. Fragments

F empty: no fragment. Assets, and any target whose path does not end in `.md`: `not-checked` (G-L15). A heading's text is
the inventory's text as given, with no inline Markdown processing (G-L17). The ancestor chain of a heading of level L is
the nearest earlier heading of lower level, then the nearest earlier one below that, and so on; c1..c(n-1) must be a not
necessarily contiguous subsequence of it, outermost first (G-L14). `^id`: the block id must exist in the target (exact
match): `ok` or `broken-anchor`. Otherwise F is split at `#` into a heading path c1..cn. A heading's key: NFC, runs of
whitespace collapsed to one space, trimmed, pinned full case fold. Matches for cn are the headings with key(cn) that have,
among their ancestors (by ATX level), headings matching c1..c(n-1) in that order. 0 → `broken-heading`, 1 → `ok`, 2+ →
`ambiguous-heading`. A fragment problem never changes the note target.

**Dependency.** A fragment's result depends on the target's headings and block ids, not only on the source's bytes: a
heading changed in `B.md` can break `[[B#old]]` in an unchanged `A.md`. An index that keeps fragment results MUST
invalidate them when the target's heading or block inventory changes, and fall back to a full rebuild when it cannot tell
([Storage §7](pkf-0.18-storage.md)).

### L7. Symlinks, volumes, the vault boundary

Inventory discovery never follows a symbolic link (file or folder), a Windows reparse point, or a mount point onto
another volume (`st_dev` differs). Each is listed as a `symlink` or `other-volume` entry and reported
(`symlink-not-followed`, `other-volume-not-followed`); it is never a note or an asset, and nothing is read through it.
Resolution is purely on vault-relative paths, so no link can reach outside the vault (D25). Root references (L8) are the
only way a note names a file outside the vault, and they are not links. Whether a transfer refuses a symbolic link is
[Inventory §5](pkf-0.18-inventory.md)'s rule.

### L8. Root references and file references

A **root reference** matches, in a property's whole string value or a Markdown destination's whole text:

```abnf
ROOTREF = %s"root:" NAME "/" SEGMENT *( "/" SEGMENT )
NAME    = %x61-7A *31( %x61-7A / %x30-39 / "-" )        ; ^[a-z][a-z0-9-]{0,31}$
SEGMENT = 1*( %x20-2E / %x30-5B / %x5D-7E / %x80-10FFFF ) ; no "/", "\", U+0000-U+001F or U+007F; not "." or ".."
```

`%s"root:"` is case-sensitive (RFC 7405): `Root:files/x` is not a root reference. In a Markdown destination the text
after `root:` is first decoded with `decodeURI` semantics; a malformed `%` sequence is `root-reference-invalid`. A
property value is used as written. A string that begins with `root:` and does not match ROOTREF is
`root-reference-invalid`.

`locate(ref, bindings)` returns `{root, path}` and one status: `available` (the root is declared and bound, and a
regular, fully present file exists at the path under the bound folder), `undeclared` (`root-undeclared`), `unbound`
(`root-unbound`), `missing` (no such file), or `placeholder` (an unhydrated cloud placeholder). Every status other than
`available` makes the reference `external-unavailable` for a reference-complete transfer.

A **file reference** (§10.4) is a `file`-datatype property value, the core `file` key, an embed (`![[...]]`,
`![...](...)`), or a root reference. It is available when it targets an asset of the inventory (by `target`, L5) or a root
reference whose status is `available`. Every other file reference is `external-unavailable`: a destination or value that
is an absolute path (beginning with `/`, `~/` or a drive letter and `:\` or `:/`), a `file:`, `http:` or `https:` URL, or
an unavailable root reference. A Markdown link that is not an embed and points to a URL is not a file reference.

## Appendix I. `ignore` globs (normative)

Patterns are vault-relative, `/`-separated, NFC. `*` matches any run of characters within one component, `?` one
character within one component, `**` (a whole component) zero or more components. `[`, `{`, a leading `/`, `.` or `..`
components are invalid patterns (`glob-invalid`, reported, ignored). Matching compares collision keys (N2) component by
component. A pattern also matches everything below a folder it matches (`Archive` == `Archive/**`). Dot folders and
reserved shared configuration (§3.1) cannot be ignored (`glob-ignored-reserved`). An ignored path is excluded from
indexing, validation and every plainkeep write, and still resolves as a link target. Ignoring does not remove a path from
the physical inventory a transfer carries ([Inventory §2](pkf-0.18-inventory.md)). The same glob syntax is used by
Inventory's host-state selection, a bundle's declared resources ([Records §6](pkf-0.18-records.md)) and a dataset's
table patterns ([Records §7](pkf-0.18-records.md)), each applied to its own set of paths.

## Appendix R. Result shapes (normative)

These shapes are shared by the implementations, the kit's runner and the vectors. Keys not listed are reserved.

**Header read.**

```
{"branch": "readable-header" | "no-header" | "raw-bytes",
 "properties": {key: value, ...} | null,
 "diagnostics": [[code, line], ...],
 "body": str | null,
 "raw_hash": hex, "content_hash": hex, "codec": "pkf-content/2"}
```

Values are JSON, with numbers as exact decimal text in `{"n": "12.5"}` and unsupported values as
`{"$unsupported": source}`. `properties` is `null` when there is no readable map (`invalid-utf8`, `invalid-header`,
`duplicate-key`); for a `fence-disputed` file it is PKF's reading (`{}` when PKF finds no header). `body` is `null` only
for `invalid-utf8`. `line` is the 1-based line of the file the diagnostic refers to, or `null`. The `semantic_revision`
is added when a path is given.

**Narrow write** (a vector or a preview):

```
{"input": str, "edits": [{"set": {key: value}} | {"unset": key}, ...],
 "outcome": "applied" | "held" | "refused",
 "expected_text": str | null, "expected_raw_hash": hex | null, "expected_content_hash": hex | null,
 "untouched_byte_slices": [str, ...], "diagnostics": [[code, line], ...]}
```

**Create** (App. H6):

```
{"template": str | null, "type_properties": [key, ...], "values": [[key, value], ...],
 "writer_keys": [[key, value], ...], "body": str,
 "expected_path": str, "expected_text": str, "expected_raw_hash": hex}
```

**Link occurrence.**

```
{"kind": "header"|"wikilink"|"embed"|"link"|"image"|"canvas",
 "text": the parsed link text,
 "navigate": {"status": "resolved"|"unresolved"|"host-dependent"|"external", "path": path or null,
              "candidates": [paths, in Obsidian's ranking]},
 "target":   {"status": "resolved"|"ambiguous"|"missing"|"external", "path": path or null, "id": id or null,
              "candidates": sorted paths, "reason": null or a reason of L5},
 "root":     null or {"root": name, "path": str, "status": a status of L8},
 "warnings": sorted subset of spelling-differs, unresolved, id-path-mismatch,
 "fragment": "none"|"ok"|"broken-heading"|"broken-anchor"|"ambiguous-heading"|"not-checked"}
```

**Inventory entry** (of the inventory of notes and assets, L3).

```
{"path", "kind": note|asset|config|ignored|symlink|other-volume, "raw_hash" or null, "id" or null,
 "type" or null, "aliases": [...], "headings": [[level, text], ...], "blocks": [...]}
```

**Write fence** (§13.3).

```
{"suite": str, "writable": true | false,
 "fences": [{"cause": "suite"|"feature"|"files_sync"|"representation"|"layout"|"contract",
             "name": str, "code": diagnostic code,
             "scope": "vault" | {"records": [path, ...]} | {"folders": [path, ...]} | "contract-writes"}, ...],
 "ignored": [feature or hint names, sorted]}
```

The operation result envelope (`valid`, `outcome`, `result`, `diagnostics`) is
[Operations §10](pkf-0.18-operations.md)'s; a Files result is the `result` member of that envelope when a Files function
is called through an operation surface. Record shapes (representations, identities, bundle inventories, selector states)
are [Records](pkf-0.18-records.md)'s.
