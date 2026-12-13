---
doc: pkf-0.17-hosts
title: "PKF 0.17 · Hosts"
kind: spec
status: superseded
superseded_by: pkf-0.18-hosts
supersedes: pkf-0.16-hosts
date: 2026-12-10
---
# PKF 0.17 · Hosts

**Status:** superseded by [Hosts 0.18](pkf-0.18-hosts.md) · **Date:** 10 Dec 2026 · **Part of:** [PKF 0.17](pkf-0.17.md) · **Replaces:** [Hosts 0.16](pkf-0.16-hosts.md)

**See also:** [PKF Essentials 0.17](pkf-essentials-0.17.md) · [Core r17](../engine/core-r17.md) · [Page 37 · Decisions](../pages/37-live-editing-decisions.md) · [Page 34 · Decisions](../pages/34-review-response.md) · [Files](pkf-0.17-files.md) · [Types](pkf-0.16-types.md) · [Operations](pkf-0.17-operations.md) · [Storage](pkf-0.17-storage.md) · [Conventions](pkf-0.17-conventions.md) · [Capabilities](pkf-0.17-capabilities.md)

This part records how real hosts treat a PKF vault: Obsidian, Git and GitHub, any Markdown editor, Tolaria, and
tools that read mdbase collections. A **host** is a program that people or agents use to open, edit, store or
share the vault without being a PKF implementation. The format's rules are in [Files](pkf-0.17-files.md) and the other
parts; they do not assume any host. This part says what each host was measured to do, where it differs from the
format, and what an implementation that claims the host's profile must do about it. It is for implementers of the
`obsidian`, `git`, `markdown`, `tolaria` and `mdbase` claims, for anyone choosing settings for a vault in one of these
hosts, and for authors of new profiles (§6).

Since 0.17 several people and agents can edit one note at the same time through its **live document**
([Operations §8](pkf-0.17-operations.md)). A host sees only files: live documents, their ids and their history are
never written into notes, and a host that never joins a session sees exactly the format of A0. A host either **joins
live sessions** through a binding to the note's live document (Obsidian, through the plainkeep plugin, §2.5), or its
saves are **outside edits**, which the session merges three-way with the live edits made since the last flush
(`outside-edit-merged`, Operations §8; across members, [Capabilities §2.6.6](pkf-0.17-capabilities.md)). MUST, SHOULD
and MAY follow RFC 2119.

## 1. What a host profile is

### 1.1 Profiles, evidence and claims

A **host profile** describes one host with the same fields as every other (§1.2), so supporting a new host is filling
in a profile and running its fixtures, not a new section of the format. A profile has four parts:

- **Rows.** Each row states one behaviour of the host, the versions and platforms it holds for, and its evidence
  state:
  - **measured**: run against the named versions, with the fixture that ran it (`proto/…`, migrating to the kit's
    `vectors/hosts/<profile>/`);
  - **documented**: read from the host's own documentation on a stated date, not run;
  - **staged**: the fixture is defined and has not yet run against the host.
- **Divergences.** Where the host's behaviour differs from a PKF rule, PKF keeps its rule and the profile records
  the difference, the consequence and the fixture that shows it. A divergence is never resolved by changing PKF to
  match an unmeasured host.
- **Settings.** What an implementation recommends to the person. Settings are **recommended, never forced**: an
  implementation changes a host setting only with the person's consent, and shows which settings differ.
- **The claim.** What an implementation that claims the profile ([Suite §3.2](pkf-0.17.md)) must do, and the limits
  it must state.

**A row holds only for the versions it was measured on.** An implementation MUST gate every write that depends on a
host behaviour on a measured row for the running host version, installer version and platform. A write that would
depend on a documented or staged row, or on a host version with no measured rows, is a proposal
([Operations §6](pkf-0.17-operations.md)) and is reported `host-unmeasured`. Reading, validation and export do not
depend on host rows. Every fixture that names a host version is rerun on each new version before an implementation
trusts it.

The format's **safe-to-edit-anywhere** guarantee ([Files §13.7](pkf-0.17-files.md)) holds for every host, profiled or
not.

### 1.2 The fields

| Field | States |
|---|---|
| Version and evidence | The versions and platforms measured, the fixtures, and which rows are documented or staged |
| Bytes | What the host does to bytes it saves: line endings, final newline, BOM, encoding, whether it replaces the file or writes in place, scratch files |
| Header | How it finds and reads the header, compared with [Files §6](pkf-0.17-files.md) and Files App. H |
| Title | Where it takes a note's title from (file name, first heading, a property), and whether it renames files |
| Links | Its link forms and resolution, compared with `navigate` ([Files §9.2](pkf-0.17-files.md)); whether it rewrites links on rename |
| Properties | What its property editor rewrites (quoting, key order, list style, comments, numbers, empty values) and which keys it reserves |
| Type definitions | Whether it has types, where it keeps them, and how an implementation mirrors PKF type notes ([Types §3](pkf-0.16-types.md)) into them |
| Presentation | Which hints ([Types §9](pkf-0.16-types.md)) it reads, and its own presentation keys (`_` keys, [Files §5](pkf-0.17-files.md)) |
| Relations | Which link properties it treats as relations, and its inverse rules compared with [Types §5](pkf-0.16-types.md) |
| Templates and new notes | Its template syntax and where new notes go, compared with [Types §7](pkf-0.16-types.md) |
| Views | Its saved queries and views (Obsidian's `.base`, Tolaria's saved views) compared with [Query](pkf-0.17-query.md) |
| Assets | Where it puts attachments and pasted media ([Files §10](pkf-0.17-files.md)) |
| Agent writes | How an agent writes through it, and its precondition compared with the raw-hash precondition ([Files §7](pkf-0.17-files.md), [Operations §5](pkf-0.17-operations.md)) |
| Live editing | Whether it can join a live session through a binding to the note's live document, and what the binding needs; otherwise how its saves arrive as outside edits: in place or replacing, stale buffers, reloading after an external change ([Operations §8](pkf-0.17-operations.md), [Capabilities §2.6.6](pkf-0.17-capabilities.md)) |
| History, proposals and sync | Its history, review and sync behaviour, compared with [Operations §6](pkf-0.17-operations.md), [Storage §9](pkf-0.17-storage.md) and [Capabilities §2](pkf-0.17-capabilities.md) |
| Settings | The settings an implementation recommends |
| Divergences | Every difference from a PKF rule, with its consequence and fixture |
| Claim | What a claiming implementation must do and the limits it states |

The `interop` module ([Core r17 §6.6](../engine/core-r17.md)) applies a profile's mirrors; the kit's runner runs its
fixtures ([Suite §4](pkf-0.17.md)).

### 1.3 Profiles are not vault features

A host profile describes a host; a vault does not enable it. The manifest's `features`
([Files §4](pkf-0.17-files.md)) lists types, conventions and capabilities only. 0.15 listed `obsidian@0.15` there; since
0.16 such an entry has no effect: a reader reads it as naming the Obsidian profile and reports it once as
`feature-unsupported` (Files §4). The settings a person
consented to and the mirrors an implementation generates are recorded by the engine ([Core r17 §6.6](../engine/core-r17.md))
and, for mirrors, by the generated files themselves (§5.5).

Mirrors are written only under `plainkeep/mirrors/<host>/`, with one exception: the mdbase profile's root
`mdbase.yaml`, written only with consent (§5.3). Files a person seeds once from the kit's templates (`AGENTS.md`,
`.gitattributes`, a CI workflow, §3) are the person's files, not mirrors: nothing regenerates them.

### 1.4 Claims and diagnostics

| Claim | Meaning |
|---|---|
| `obsidian` | §2.14 |
| `git` | §3.12 |
| `markdown` | §4.1 |
| `tolaria` | §4.3 (documented only: a claim states that it rests on documented rows) |
| `mdbase` | §5.7 |

Effects as in the suite: **hold** stops dependent structured writes or actions; **refuse** rejects the request;
**report** informs.

| Code | Profile | Severity | Effect | Meaning |
|---|---|---|---|---|
| `host-unmeasured` | any | info | hold | A write depends on a host row that is documented or staged, or on a host version with no measured rows; it becomes a proposal (§1.1) |
| `base-link-stale` | obsidian | warning | report | A `.base` file still names a path that a rename changed; the repair is offered (§2.9) |
| `live-bind-unsupported` | obsidian | info | report | A live note is not bound to Obsidian's editor on this device: its text holds a CR or starts with a BOM, the person's principal lacks `apply`, or another writer wrote its file while bound; details name the reason. The view is edited unbound and its saves are outside edits (§2.5.3) |
| `link-by-name-only` | obsidian | info | report | A Markdown link names a file by name only (`[x](Kitchen plan.md)` from another folder): Obsidian opens it, other tools do not; `target` does not resolve it; export makes it a real path (§2.8) |
| `git-bytes-converted` | git | warning | report | Git converts the bytes of a tracked path between the repository and the working tree (`core.autocrlf`, `text`, `eol`, `working-tree-encoding`, `ident`, or a `filter` other than `lfs`), so the working tree's raw hashes differ from the committed bytes (§3.2) |
| `lfs-pointer` | git | warning | hold | A tracked file is an unfetched Git LFS pointer: the content is unavailable; writes to the path hold; a transfer refuses it (§3.4) |
| `git-empty-dir` | git | info | report | A directory in the working tree is empty, and Git cannot record it (§3.4) |
| `git-submodule` | git | warning | report | A path is a Git submodule: another repository, outside this vault's inventory (§3.4) |
| `conflict-markers` | git | warning | hold | A note contains a complete Git conflict block (`<<<<<<<` … `=======` … `>>>>>>>` at line starts); structured edits hold until a person resolves it (§3.10) |
| `git-change` | git | info | report | A file went missing because of a Git operation (`checkout`, `reset`, `pull`, `clean` …); it is shown for review and nothing is deleted ([Core r17 §4.5](../engine/core-r17.md)) |
| `mdbase-root-occupied` | mdbase | warning | refuse | A root `mdbase.yaml` exists whose bytes the implementation did not generate; it is not replaced (§5.3) |
| `mdbase-nested-root` | mdbase | warning | report | A folder below the root holds its own `mdbase.yaml`; mdbase tools stop there, so the notes below it are outside the mirror's collection (§5.3) |
| `mdbase-mirror-edited` | mdbase | info | hold | A mirror file's bytes differ from the bytes last generated; regeneration of that file holds and a type-change proposal is offered (§5.5) |
| `mdbase-id-field-off` | mdbase | info | report | `id_field` is left out of `mdbase.yaml` because the id namespace has collisions; details list them (§5.3) |
| `mdbase-unmapped` | mdbase | info | report | A PKF rule or path cannot be expressed in the mirror (a kind-scoped starting status, an untranslatable glob, a path mdbase skips); details name it (§5.4, §5.6) |

Host-related codes owned by other parts: `fence-disputed`, `header-after-bom`, `header-lone-cr`, `duplicate-key`,
`number-not-portable`, `unsupported-value` ([Files §6](pkf-0.17-files.md)); `name-collision`, `name-unportable`,
`same-name` ([Files §8](pkf-0.17-files.md)); `ambiguous host-differs` and the other `target` results
([Files §9.3](pkf-0.17-files.md)); `spelling-differs` ([Files §9.1](pkf-0.17-files.md)), which the `git` profile relies
on (§3.8); `external-unavailable` ([Files §10.3](pkf-0.17-files.md)); the transfer refusals
([Storage §8](pkf-0.17-storage.md)); `live-ineligible`, `merge-coarse`, `outside-edit-merged` and
`header-merge-invalid` ([Operations §10](pkf-0.17-operations.md)); `carrier-overlap`, `outside-edit-unbased` and
`live-document-unavailable` ([Capabilities §1.3](pkf-0.17-capabilities.md)).

## 2. `obsidian`

What an implementation does in a vault that Obsidian also opens, and the places where Obsidian behaves in a way the
format accounts for.

### 2.1 Evidence

Host observations come from the real app (`proto/review6/`, `proto/review7/bridge/`,
`proto/review5/obsidian-linkfirst/`, `proto/real/obsidian-mac/`, `proto/obsidian/`) on **Obsidian 1.14.4 and 1.15.1
(installer 1.14.4), macOS desktop**, and earlier rules on Obsidian 1.15.1 on an iPhone (`proto/real/iphone/`). The
header corpus covered desktop 1.14.4 and 1.15.1, and every header result was identical on both versions, although
1.15.1 reads headers with a new built-in fast parser that falls back to the `yaml` library 1.14.4 uses alone. The
checked two-pane bridge probe used desktop 1.14.4. The phone fixture of the bridge and a production route with no
bridge remain unverified. These fixtures migrate to the kit's `vectors/hosts/obsidian/`.

**Live join.** No live-join fixture has run. The libraries the binding uses are **documented** (cited in §2.5.2); every
behaviour of Obsidian with a bound editor is **staged** (§2.5.9), and its fixtures go to
`vectors/hosts/obsidian/live/`.

### 2.2 Settings: recommended, never forced

`init` changes no Obsidian setting by itself. It recommends, and applies only with the person's consent:

- **Automatically update internal links: on.** With it off, a rename moves the file at once and then waits for an
  answer to *Update links?* (*Always update*, *Just once*, *Do not update*); `FileManager.renameFile` did not return
  for as long as nobody answered (more than 4 minutes in the test) and every later rename queued behind it
  (`proto/review5/obsidian-linkfirst/`). So while it is off, a rename an implementation wants is a **proposal** the
  person carries out, never a call that could stall.
- **The link form matches the manifest's `links`** ([Files §9.4](pkf-0.17-files.md)):
  - `links: wikilink` (the default): **Use [[Wikilinks]]: on** and **New link format: shortest path when possible**,
    both Obsidian's defaults;
  - `links: markdown`: **Use [[Wikilinks]]: off** and **New link format: relative path to file**, so Obsidian writes
    real relative paths that GitHub and other tools open. With *shortest path* and Markdown links, Obsidian writes link
    paths by file name only (`[x](Kitchen plan.md)` from another folder), which Obsidian resolves and nothing else
    does (`link-by-name-only`). The bytes Obsidian writes for a relative Markdown link (percent escapes, angle
    brackets) are **staged**.
- **Templates** (core plugin) pointed at the vault's templates folder, and **Daily notes** (core plugin) configured
  for the journal type (its folder, the format `YYYY-MM-DD`, its template) when the `action` convention is enabled
  ([Conventions §3.3](pkf-0.17-conventions.md)).

Everything else stays Obsidian's default and the person's: the inline title (on), where new notes go, the
attachments folder.

### 2.3 The plugin is a bridge; nothing is hooked

The plainkeep plugin intercepts no Obsidian action and renames nothing ([Core r17 §9](../engine/core-r17.md)). (0.10's
prototype wrapped `WorkspaceLeaf.openLinkText` to create `kitchen-plan.md` at the link click; it worked, 10 of 10, and
0.11 no longer needs it.) A click on a link to a page not yet written makes `Kitchen plan.md` where Obsidian puts new
notes, and it stays so (`proto/review6/bridge/`). The plugin does four things: it is the write owner for notes that
are not bound to a live document ([Core r17 §4.6](../engine/core-r17.md)); it shows what only the engine knows
(diagnostics, the attention queue, proposals); it offers commands (*New record*, *Check vault*, *Activate features*,
actions on the current note); and, when the vault is connected to a node or the hosted service and the person turned
it on, it **joins live sessions** (§2.5). Joining registers a CodeMirror 6 editor extension through Obsidian's public
plugin API; it intercepts no action either.

### 2.4 Writes while Obsidian is open

Who writes a note while Obsidian has the vault open depends on whether this Obsidian has joined the note's live
session (§2.5):

| The note, in this Obsidian | Writer | Route |
|---|---|---|
| **Bound**: live, and shown in a view the plugin bound to its live document (§2.5.3) | The session writer ([Operations §8](pkf-0.17-operations.md)) | Every change (the person's typing, an agent's submit, another person's edit) is an Automerge change in the document; the binding turns remote changes into editor changes in the view. Plainkeep writes nothing to the file while the view is bound; Obsidian's own saves of the view are bound saves (§2.5.4) |
| **Live, not bound here**: not open, or open in a view that cannot be bound (§2.5.3) | The session writer; the plugin materialises flushed states into the file ([Capabilities §2.6.5](pkf-0.17-capabilities.md)) | The checked route below, with the file's location state as the byte precondition (§2.5.5). A save Obsidian makes in an unbound view is an outside edit |
| **Not live**: ineligible (`live-ineligible`), no session, or the vault not connected to a node or the hosted service | The bridge, as in 0.16 | The checked route below |
| **Any note, with the plugin absent or disabled** | Obsidian alone | Obsidian's saves are outside edits: with a session open, the member that owns the folder merges them three-way (`outside-edit-merged`, Operations §8; Capabilities §2.6.6); with none, they are read on the next scan. Plainkeep's own writes become proposals while ownership is uncertain |

**The checked route.** The bridge owns plainkeep's file commits for every note that is not bound while Obsidian has the
vault open. It checks the target and the byte precondition inside the host transaction
([Operations §5](pkf-0.17-operations.md), Core r17 §§4.6, 9). An absent or unreachable bridge leaves an edit as a
proposal when ownership is uncertain. Obsidian owns the inbound link rewrites of a native rename; the implementation
checks the result after those writes.

The r11 unguarded `Vault.process` control moved unsaved typing to another paragraph in 10 of 10 trials on 1.15.1. Its
save-then-transform trial used an earlier precondition. Core r17 §9 and [Page 27](../pages/27-review-response.md) give
the checked route and its tests. Rebaseable narrow edits ([Operations §4](pkf-0.17-operations.md)) are what let an
agent's property change land while Obsidian autosaves the body of a note that is not bound; their live-typing fixture
is **staged**. On a bound note neither problem arises: an agent's edit is applied to the document as splices
(Operations §8), reaches the view as an editor change beside the person's cursor, and is never a file write racing an
unsaved buffer (**staged** until the fixtures of §2.5.9 run).

### 2.5 Joining live sessions

The plugin can bind Obsidian's own editor to a note's live document, so a person in Obsidian co-edits with people in
the web app, the app or another Obsidian, and with agents, without leaving Obsidian. It is **desktop first**; mobile
is **staged** (§2.5.8). Every rule below that depends on Obsidian's behaviour is **staged** until the fixtures of
§2.5.9 run.

#### 2.5.1 When the plugin joins

The plugin joins live sessions only when all of these hold:

- the vault uses live-document replication (`files_sync: live`) and is connected to a node (A4) or the hosted service
  (A5) that runs a live service ([Capabilities §2.6](pkf-0.17-capabilities.md), [Core r17 §§7, 11.2](../engine/core-r17.md));
- the person turned on *Join live sessions* for this device, after a preview of what it changes; the device then
  becomes a **live member** whose location is the folder Obsidian opens (Capabilities §2.6.2);
- the app runs on a desktop platform (§2.5.8);
- the device's folder is not in a carrier group with another location (§2.5.7).

In carrier mode the plugin does not join: a session on the node sees this Obsidian's saves, delivered by the carrier,
as outside edits ([Capabilities §2.5](pkf-0.17-capabilities.md)), and the plugin is the 0.16 bridge. Leaving live
sessions unbinds every view (§2.5.5); the device stops being a live member once its changes are synced.

#### 2.5.2 What the binding needs

| Piece | What it is | Source (read 10 Dec 2026) |
|---|---|---|
| A repo in the plugin | An automerge-repo `Repo` with a WebSocket client network adapter to the node or the hosted service, and a storage adapter for this device's copies (the documented browser adapter is IndexedDB). `Repo.find(id)` loads a document locally or from the network and fails if it cannot be loaded | [automerge-repo](https://github.com/automerge/automerge-repo) README: `Repo`, `WebSocketClientAdapter`, `IndexedDBStorageAdapter`, `Repo.find` |
| The editor binding | `automergeSyncPlugin({handle, path})` from `@automerge/automerge-codemirror` (0.2.0, 21 Jul 2025, built on Automerge 3.0.0): a CodeMirror 6 extension that keeps the editor and the text at `path` in the document behind `handle` in step, applying each editor transaction to the document and each remote change to the editor. It expects automerge-repo 2.0's `DocHandle` interface; the editor's initial text must be the field's text; sync is left to automerge-repo | [automerge-codemirror](https://github.com/automerge/automerge-codemirror) README |
| Registering it in Obsidian | `Plugin.registerEditorExtension`: registers a CodeMirror 6 extension; passing an array and changing it reconfigures the plugin's extensions on the fly. Obsidian's Markdown editor is CodeMirror 6 | Obsidian developer documentation: [registerEditorExtension](https://docs.obsidian.md/Reference/TypeScript+API/Plugin/registerEditorExtension), [Editor extensions](https://docs.obsidian.md/Plugins/Editor/Editor+extensions) |
| Line breaks in the editor | CodeMirror 6 splits lines at `\r\n`, `\r` and `\n` and joins them with `\n` unless `EditorState.lineSeparator` is set | [CodeMirror reference](https://codemirror.net/docs/ref/#state.EditorState^lineSeparator) |

The plugin binds `path: ["source"]`, the note's whole file text (Operations §8), so header and body are one text, as
Obsidian's source and live-preview editors show them. The extension is configured per view, for the file the view
shows; how the plugin learns that file from inside the editor (for example through Obsidian's editor info field) is
**staged**. The device's copies of live documents are device state outside the plugin folder
([Core r17 §3](../engine/core-r17.md)), so disabling or updating the plugin loses none. If they are lost anyway, the
file's last bound save still holds the text: it reaches the document as an outside edit, or, with no known base, as a
branch proposal (Capabilities §2.6.6).

#### 2.5.3 Binding a view

When a Markdown view opens the note at path `p`, the plugin:

1. **Looks `p` up** in the live map ([Capabilities §2.6.8](pkf-0.17-capabilities.md)). An eligible note with no
   document gets one when it is opened (the flusher creates it, Operations §8). An ineligible note
   (`live-ineligible`) is not bound; the bridge writes it by the checked route (§2.4).
2. **Checks that it can bind.** The view is bound only when:
   - the note's text contains no CR (U+000D) and does not start with U+FEFF. A CodeMirror 6 document cannot hold a CR
     (§2.5.2), so splices computed in the editor would land at other offsets than in the file text; how Obsidian's
     editor treats a BOM is not measured;
   - the running app version, installer version and platform have measured binding rows (otherwise
     `host-unmeasured`, §1.1);
   - the person's principal holds `apply` on the note ([Capabilities §2.6.12](pkf-0.17-capabilities.md)). Showing and
     editing branches inside Obsidian is an open risk ([Core r17 §15](../engine/core-r17.md)): until it is measured, a
     person with `propose` edits unbound and each save becomes a branch proposal, and a person with `read` sees the
     note read-only.

   Otherwise the view stays unbound and `live-bind-unsupported` names the reason; Obsidian's saves of it are outside
   edits.
3. **Gets the document** with `Repo.find`. If it cannot be loaded (offline, and never fetched on this device), the view
   stays unbound (`live-document-unavailable`) and is bound when the document arrives.
4. **Takes the file in first.** If the file's bytes differ from the location state, they are an outside edit and are
   taken in by Capabilities §2.6.6 (an echo, a three-way merge, or an unbased branch proposal) before binding.
5. **Aligns the view.** If the view's text differs from the document's current text, the plugin replaces it with one
   editor transaction carrying the minimal diff, marked as a remote change so that it is not recorded as the person's
   edit, and only then attaches `automergeSyncPlugin`.

A bound view is unbound when it closes, when it shows another file, when the principal's role changes, when another
writer writes its file (§2.5.6), and when the person leaves live sessions.

#### 2.5.4 Bound saves

Obsidian saves an open view's text to its file on its own schedule; the plugin hooks nothing and cannot stop it.
Whether and how soon Obsidian saves a view whose text changed only through remote changes is **staged**. Such a save
writes a state of the live document that may not be flushed yet: a **bound save**. A bound save is the whole text of
the document at some heads, never a mixture, so a carrier that carries it delivers a coherent file; the plugin makes
it a **known state** ([Capabilities §2.6.2](pkf-0.17-capabilities.md)) so that nobody mistakes it for an edit:

- For each bound view the plugin keeps its last 64 editor states with the document heads each one corresponds to
  (CodeMirror's document values are immutable and share structure, so this is cheap).
- On Obsidian's `modify` event for `p`, the plugin hashes the file. If the bytes equal one of those states encoded as
  UTF-8, it records them as the location state with that state's heads (kind `bound-save`) and sends the pair (raw
  hash, heads) to the sync server with its changes, so that any member that later receives the same bytes, from a
  carrier for example, recognises an echo (Capabilities §2.6.6). If they equal none of them, another writer changed
  the file (§2.5.6).
- A bound save is never a flush and is never published to the store; the flushed state replaces it when the binding
  ends (§2.5.5).

#### 2.5.5 Writing the local file

The plugin writes a live note's file **only from flushed states** (Capabilities §2.6.5), and never while a bound
view shows it:

- **Not open.** When a published head changes the note, the plugin writes the flushed bytes through the checked route
  (§2.4): one `Vault.process` whose callback checks that the file still has the location state's bytes. If it does
  not, the file is first taken in as an outside edit.
- **Open and bound.** The plugin writes nothing: the view already shows the merged text, and Obsidian's saves carry it.
- **When the binding ends**, the plugin waits for a flush whose heads include the view's last heads (a flush follows
  within 2 s of idle and when a participant leaves, Operations §8), then writes it by the checked route with the last
  bound save as the precondition. Offline, the file keeps its last bound save until the device reconnects and the flush
  arrives.
- The plugin never writes an unflushed text itself, and never writes a document id or any CRDT data into a file.

#### 2.5.6 Other writers inside Obsidian

On a bound note, what another writer's edit becomes depends on how it writes:

| Writer | Route | Becomes |
|---|---|---|
| The person typing; editor commands; Core Templates or Templater inserting at the cursor; Linter running on the editor; Properties when it edits the open view | An editor transaction | An Automerge change through the binding, attributed to this device's actor, the person ([Files §14](pkf-0.17-files.md)). A plugin's edit through the editor is indistinguishable from typing |
| `Vault.modify`, `Vault.process`, `processFrontMatter`, Properties or a Bases cell writing the file, a rename's link updater writing the file, another sync plugin | A file write | An outside edit at this location, taken in by Capabilities §2.6.6 (`outside-edit-merged`, or a branch proposal with `outside-edit-unbased`) |

Which route each writer takes on the measured versions is **staged**; the rules hold either way. Obsidian reloads a
view whose file changed on disk, which the binding would record as the person's edit. Until a fixture shows that the
plugin can tell that reload apart, a file write by another writer **unbinds** the view (`live-bind-unsupported`,
reason `file-written`), the write is taken in as an outside edit, and the view is bound again by §2.5.3. A merged
header that no longer parses shows no properties in Obsidian (§2.6) and holds structured edits (`header-merge-invalid`,
Operations §8) until a person fixes it; typing and flushing continue.

Renames, creates and deletes made in Obsidian are submitted by the plugin as requests to the applying member
(Capabilities §2.6.9): a rename with the observed path pair, after Obsidian's own link updates settle (§2.9); a new note
as a `create` with its bytes; a delete only when Obsidian's delete command was used. A file that is merely missing is
absence, never a delete.

#### 2.5.7 Obsidian Sync and other carriers

Obsidian Sync carries files between Obsidian copies; the live join carries live documents between live members. They
must never carry one change twice:

- On a joined device, Obsidian Sync MAY stay on only if no other device in the same Obsidian Sync vault has joined.
  The device's folder is then the only location in its carrier group (Capabilities §2.6.10), and the other Obsidian
  copies (a phone, a computer that has not joined) are non-member copies whose saves arrive here as outside edits.
  Because this device registers its bound saves, a phone's edit made on top of a bound save merges once, and a bound
  save carried back is an echo.
- A second device in the same Obsidian Sync vault that tries to join is refused with `carrier-overlap`. The plugin
  shows why and offers the two ways out: turn Obsidian Sync off on one of the two devices, or join on one of them only.
  The same holds for iCloud Drive, Syncthing or Dropbox carrying the folder between two joined devices.
- Whatever Obsidian Sync does with concurrent saves from its copies, the bytes it puts on this device are a carrier
  delivery: an outside edit.
- For a person who co-edits from two computers and also uses a phone, the plugin recommends: both computers joined,
  Obsidian Sync on for exactly one of them and the phone (§2.5.8).

#### 2.5.8 Mobile

Desktop first. The live join on Obsidian mobile (iPhone, iPad, Android) is **staged**: the mobile app has no flush
(the write states of [Capabilities §2.4](pkf-0.17-capabilities.md)), is suspended without notice, and its IndexedDB is
not relied on to survive ([Core r17 §9](../engine/core-r17.md)). Until the mobile join is measured, a phone is a
non-member copy in the carrier group of one joined desktop, whose saves are outside edits there, or uses the 0.16
bridge in a vault in carrier mode.

#### 2.5.9 Staged fixtures

Each runs on desktop macOS for every app version claimed, then Windows and Linux, in `vectors/hosts/obsidian/live/`:

1. Two-pane typing in a bound view while an agent submits edits and a person types in the web app: no lost or moved
   text, the cursor stays in place, undo and redo affect only the person's own edits.
2. When Obsidian saves a bound view, including after remote-only changes, and the bound-save registration of each save.
3. A bound save carried by Obsidian Sync and by iCloud to a phone, edited there and carried back: merged once, never
   duplicated; carried back unchanged: an echo.
4. The route of each writer of §2.5.6 (Core Templates, Templater, Linter, Properties, a Bases cell, the rename link
   updater, Excalidraw on a Markdown drawing), and Obsidian's reload of a bound view after a file write.
5. A BOM at the start of a note, and the editor info field that identifies a view's file.
6. A 2 MiB note; a merged header shown in Properties; a plugin disabled, updated and re-enabled while views are bound.
7. `carrier-overlap` on two joined devices in one Obsidian Sync vault.
8. Mobile: the same set on iPhone and Android before §2.5.8's staging is lifted.

### 2.6 How Obsidian reads headers

PKF's header rule is [Files §6](pkf-0.17-files.md) and Files App. H: the header opens on a first line that is exactly
`---` (after an optional BOM) and closes at the first later line that is exactly `---` (LF or CRLF). `...` does not
close. Obsidian has **two header readers**, and both are more liberal than PKF in some cases. What was measured
(`proto/review6/props/`, 184 header files: 134 scalar cases and 50 structural cases; 3,134 probe strings through
Obsidian's own `parseYaml`; identical on 1.14.4 and 1.15.1):

| Input | Metadata cache and Properties | `getFrontMatterInfo` and `processFrontMatter` |
|---|---|---|
| BOM before `---` | BOM dropped; header shown | header not seen; `processFrontMatter` **prepends a second header** before the BOM |
| Lone CR line endings | header shown | header not seen; a second header prepended |
| Closing line `--- ` (trailing space) or `----` | closes the header (first later line that **starts with** `---`); `v: 1` shown | throws "multiple documents" |
| `...` inside the header | ends the YAML document: `v: 1\n...` reads `v: 1` | not measured alone |
| `--- ` as the opening line, a leading blank line, no closing line | no header | no header |
| Empty, blank or comment-only header | no properties | no properties |

The `dots-end` fixture (`proto/review6/props/fixture.py`) placed a real `---` **after** the `...`, so it never showed
that `...` alone ends a header for Obsidian. The two PKF reference readers disagreed on `---\nx: y\n...\nbody\n`
(`proto/review7/props/props12.py` found no header; the clean-room reader `proto/review7/cleanroom/independent_codec.py`
found one). Since 0.16 both read no header there and report `fence-disputed` (Files §6).

**The fence matrix (staged).** Before M0 exits, each input below runs through both PKF readers and through Obsidian's
metadata cache (frontmatter position and body offset), the Properties view, `processFrontMatter` and a Base, on
desktop 1.14.4 and 1.15.1 and on mobile: standalone `...`; `... `; `...` followed by a later `---`; `--- `; `---\t`;
`----`; `---x`; no closer; a BOM; lone CR; a closer at end of file with no newline. Until it runs, the Obsidian column
of the matrix is `staged`. The table is published and sent to mdbase.

Other measured readings: duplicate keys make Obsidian show **no properties at all** for the file ("Map keys must be
unique"), as PKF reads none (`duplicate-key`); an unquoted `[[link]]` value is a nested list, and
`v: [[a]], [[b]]` makes the whole header unreadable, in Obsidian too; a mixed list (`[a, 1, true]`) is read but its
Properties widget is `unknown` (Properties cannot edit it); Properties' widget types are vault-wide per key name
(one shared key gave `text` on 1.14.4 and `checkbox` on 1.15.1 for the same files, by index order), which is why one
property name has one datatype ([Types §4](pkf-0.16-types.md)). Reading agreed with PKF's value model on every
measured case: 273 values agree, 41 classified `unsupported-value` (Obsidian reads a nested list or map, an anchor,
alias or tag result, or infinity or NaN), 24 files where both read no properties, 0 disagreements; through
`parseYaml`, 1,849 agree, 72 unsupported, 1,213 both invalid, 0 disagreements.

### 2.7 What Obsidian writes

**Properties and Bases cells** changed only the edited value, 7 of 7 (`proto/review7/bridge/`): two Properties edits
and one Bases cell edit kept a quoted 20-digit number and the id text. A duplicate-key header showed no Properties and
stayed unchanged. These are host writes: an implementation keeps their bytes and invalidates any earlier byte
precondition ([Operations §5](pkf-0.17-operations.md)).

**`processFrontMatter` rewrites the whole header** (184 files × no-op, `touched = 1`, change `v`;
`proto/review6/props/RESULTS.txt`):

- it refuses 17 (invalid YAML, duplicate keys, a closing line that is not exactly `---`) and leaves their bytes. Of
  the 5 files without a readable map, files with no closer, an opener with trailing space or a leading blank line get
  a new header prepended; a top-level list header is left alone; a top-level **scalar** header is **deleted** by a
  no-op call and replaced by `touched: 1`;
- a no-op call rewrites the header whenever its own serialisation differs: **81 of 162**;
- every comment line is dropped (0 of 5 kept), trailing comments too; **flow lists become block lists** with `  - `;
  `- a` at column 0 becomes `  - a`; quotes are minimised (`'single'` → `single`, `"yes"` → `yes`); numbers are
  re-printed (`12.50` → `12.5`, `1.0` → `1`, `-0` → `0`, `1e3` → `1000`, `0x1F` → `31`, `0o17` → `15`, big integers
  rounded, `1e400` → `.inf`); anchors and aliases are expanded and tags dropped (`!!str 123` → `"123"`); `>` folded
  becomes `|` literal; multi-line plain and quoted scalars become one line; null is written `key:`; `[]` stays `[]`;
  multi-line strings become `|-`; no line folding;
- on a CRLF file it writes header lines with LF and leaves the fences and body CRLF (mixed line endings);
- body bytes are unchanged except in the BOM and lone-CR corruption cases.

This output is evidence about the host, not a requirement for an independent writer. PKF's narrow writes keep a
list's flow or block style and every untouched byte (Files App. H5); an implementation never writes through
`processFrontMatter`. A Properties edit that turns a flow list into a block list is an external edit like any other.

**Numbers pass through JavaScript numbers.** `12345678901234567890` became `12345678901234567000` in a note the
person never opened; `9007199254740993` → `…992`; `1.0000000000000001` → `1`; `1e-400` → `0`. So PKF writers write
non-portable numbers as quoted text (`number-not-portable`, [Files §6](pkf-0.17-files.md)).

**How PKF's reference writer compares** (measured, both versions): 162 writable cases × 15 edits = 2,430 files read
back by Obsidian; 2,430 of 2,430 edited keys read exactly as intended, 2,756 of 2,756 untouched keys read as before,
every untouched header line, both fences and the body byte for byte (2,403 of 2,403 files, plus 27 whose last key was
deleted, read as no properties). Quoting made the same plain or quoted decision as Obsidian's `stringifyYaml` for
2,974 of 3,080 strings; the other 106 PKF quotes and Obsidian does not (tabs, U+2028, `...`, `---`, and YAML 1.1
words such as `yes`); there is no string Obsidian quotes and PKF leaves plain. Obsidian may remove YAML 1.1 courtesy
quotes on a later write; PKF still reads those words as text.

**Templates.** Native template insertion and the header merge are measured and specified in
[Types §7](pkf-0.16-types.md) (Obsidian 1.15.1, core plugins only, `proto/review6/library/`).

### 2.8 Names and links

**`navigate` is Obsidian's resolver** ([Files §9.2](pkf-0.17-files.md)), read from its code and checked against both
versions on every case: 225 resolved, 37 unresolved, 5 not a link, all equal to Obsidian. Link text is parsed as
Obsidian parses it: every one of 297 cases equal to Obsidian's own parse (`proto/review6/links/`).

- **Case** is matched with ECMAScript `toLowerCase`, not a full case fold: `Straße` matches `straße` but not
  `STRASSE`; the ﬁ ligature matches only itself; `İ` matches `i` + U+0307 and `ı` only itself; a final sigma is not
  final once `.md` is appended. The pinned table (`jscase.py`) differs from Python's Unicode 15 tables at 55 code
  points, all new in Unicode 16. Collisions on disk use a full fold ([Files §8](pkf-0.17-files.md)).
- **Ties.** Between equally ranked candidates Obsidian opens the one first in its internal file order, and that order
  is **not stable**: three fresh launches of one version on an identical vault gave three different orders, and
  deleting and re-creating a file moved it to the end within one session. No version pin can record it. `navigate`
  returns the candidates and `host-dependent`; `target` refuses (Files §9.3).
- **Aliases never resolve**: `[[Nick]]` for a note whose `aliases` has `Nick` is unresolved, in Obsidian too.
- **Agreement.** Round six measured 176 `target`-resolved cases with host agreement in both versions. The agreement
  check fired `ambiguous host-differs` on 2 of 297 cases, both Markdown links shadowed by Obsidian's name search:
  `[m](mdshadow.md)` from `md/` opens the root `mdshadow.md`.
- **Markdown links by name only** (`[x](Kitchen plan.md)` from another folder) are what Obsidian writes with Markdown
  links and *shortest path*: `navigate` finds them, `target` does not, and they are reported `link-by-name-only`;
  export makes them real paths ([Storage §7](pkf-0.17-storage.md)).
- **Names.** Obsidian lists an NFD name under its NFC spelling, so a check that reads names from Obsidian's file list
  misses it (`proto/review6/bridge/`). APFS treated all 16 probe pairs as one file, including `ß`/`ss`, `ﬁ`/`fi`,
  `İ`/`i̇` and two pairs new in Unicode 16.0; spaced and Unicode names (`Kitchen plan.md`, `Résumé ideas.md`,
  `メモ.md`) stayed stable through every Git checkout, clone and branch switch (`proto/review6/names/`). Obsidian's own
  collision suffix for a new note is ` 1`, ` 2`, … (`Weekly sync 1.md`), which PKF's generated names follow
  ([Files §8](pkf-0.17-files.md)).

### 2.9 Renames, canvases, drawings and Bases

- **A rename in Obsidian** rewrites links in note bodies, header properties, canvas file and text nodes and
  Excalidraw text elements, and does **not** rewrite `.base` files (12 of 12): an implementation reports the stale
  `.base` references (`base-link-stale`) and offers the repair. Canvas writes the canvas again about 500 ms after the
  rename. `Vault.rename` skips the link updater; `FileManager.renameFile` uses it and updated every link form in
  4–19 ms. An implementation waits until the new path appears in `resolvedLinks` and no file has been written for
  600 ms before checking the result (Core r17 §9).
- **Opening a canvas rewrites its bytes** (Obsidian's own indentation, no final newline), and moving a node reorders
  the file; unknown keys survive. So a canvas's raw hash changes on open; its content hash, over canonical JSON, does
  not ([Conventions §5.8](pkf-0.17-conventions.md)).
- **Excalidraw** rebuilds its text elements from `## Text Elements` when a drawing loads; an Excalidraw rename is
  complete when the scene reopens with the new link (5 of 5, Excalidraw 2.29.4).
- **Bases** reads file properties only, and compares a `datetime` with a zone as text (so type notes that need time
  ordering use `date`, or a UTC `datetime` with `Z`, [Types §4](pkf-0.16-types.md)). PKF does not evaluate the Bases
  dialect: a `.base` file and a ` ```base ` block are the host's views. An implementation that claims `query-1` MAY
  generate a Bases filter from a level-1 query ([Query §6](pkf-0.17-query.md)); which Bases features the generated
  filter may use is listed there.

### 2.10 Linter, Templater and other writers

Linter's default timestamp rule writes keys with spaces (`date created:`); they are ordinary properties. A Templater
template that carries its own header replaces properties when inserted; library templates are core-Templates files
and carry no id ([Types §7](pkf-0.16-types.md)). Properties, Bases cells, Linter, Templater, DataviewJS and other sync
plugins are external writers: a same-hash header can have different bytes; an implementation keeps those bytes and
invalidates any earlier byte precondition. A removed or duplicated `id`, a coerced value, a moved anchor or a changed
sealed section keeps the incoming bytes and raises a diagnostic naming the writer's rule; an id changed under a known
note (a Templater template carrying an id) becomes `id-contested` and a proposal to restore it
([Files §12](pkf-0.17-files.md)). DataviewJS and Templater scripts are host code. On a bound note (§2.5), what these
writers do through the editor is a live change attributed to the person, and what they write to the file is an outside
edit (§2.5.6).

### 2.11 The `plainkeep/` folder and configuration clutter

Hiding `plainkeep/` from the file explorer is a reversible, CSS-only preference with a command to reveal it. Adding it
to Obsidian's *Excluded files*, done only with the person's consent, removes it from search and the graph and demotes
it in the quick switcher; **link suggestions, link resolution and backlinks are unchanged**.

Type notes and templates use the file names of [Types §§3, 7](pkf-0.16-types.md) (`<name>.type.md`,
`<Name> template.md`). A Base that selects notes by `type` can also select matching templates: filter them in the
Base or, with the person's consent, add the approved templates path to *Excluded files*. Links still resolve. The
earlier desktop fixture still offered excluded files in link suggestions; the round-six library fixture dropped
templates from Bases and kept the Templates command usable.

### 2.12 Plugins

| Plugin or feature | Setting or behaviour | Evidence |
|---|---|---|
| Core Templates | Use id-free templates and empty optional values for insertion into existing notes ([Types §7](pkf-0.16-types.md)) | Native insertion and merge measured in `proto/review6/library/`. The round-seven 1.14.4 insertion had no id and a null status (`proto/review7/bridge/`) |
| Templater | Remove ids from creation templates. Use body-only snippets when adding to an existing record. Executable templates act as host code | Templater 2.27.0 replaced a record id on insertion in the earlier desktop fixture (`proto/real/obsidian-mac/`) |
| Linter | Preserve ids, quoted scalars that need their quotes, anchors and frozen sections. Treat lint-on-save and bulk lint as competing edits | Linter 1.35.0 tests measured a typical profile and timestamp writes (`proto/real/obsidian-mac/`). Other rule combinations untested |
| Dataview | Filter configuration in the query. Handle absent or null stored status explicitly. Treat DataviewJS writes as external edits | Dataview 0.5.68 rendered 14 blocks with zero file writes (`proto/real/obsidian-mac/`) |
| Tasks | Repeating checkbox tasks belong to Tasks; the `action` convention owns repeating task notes ([Conventions §3.2](pkf-0.17-conventions.md)) | Compatibility rule. Live interaction untested |
| Daily notes and Periodic Notes | Set the folder and file name for each period and use templates with the matching `kind`. Use the ISO week-year convention ([Conventions §3.3](pkf-0.17-conventions.md)). Daily notes creates nothing while its folder is missing, so enabling the journal creates the folder | Core Daily notes measured in `proto/review6/library/`. Periodic Notes and longer periods untested |
| QuickAdd | Use id-free templates and quoted link values. Use a checked action for a durable reference. Macros that change a note are external writes | Compatibility rule. Untested |
| Omnisearch | Apply its own filters for configuration. Plainkeep searches its own index | Compatibility rule. Untested |
| Obsidian Git | Commit-only backup while plainkeep writes. Run pull, reset, checkout and merge outside those writes and use the name preflight for tree changes ([Files §8](pkf-0.17-files.md), §3.3). Never use `merge=union` on notes (§3.10). On a device that joined live sessions its commits catch bound saves, which are unflushed states: prefer the Git bridge, which commits flushed states (§3.5); a pull into the folder is an outside edit (§3.10) | Git on APFS measured in `proto/review6/names/`. The plugin integration is untested |
| Obsidian Sync | Carries files between Obsidian copies. On a device that joined live sessions, on only while no other joined device shares the Sync vault (`carrier-overlap` otherwise, §2.5.7); what it delivers is an outside edit | Compatibility rule. Untested |
| Excalidraw | Let the plugin write drawings. Verify link changes by reopening the drawing after a rename | Five reopen checks with Excalidraw 2.29.4 (`proto/real/obsidian-mac/`) |
| Properties and Bases | Property edits are host writes. Bases reads file properties. Check `.base` links after renaming and filter configuration in the view | See §2.7 and §2.9 (`proto/review7/bridge/`, `proto/real/obsidian-mac/`) |
| Excluded files | Add the approved templates directory only with consent. Templates can drop from Bases and still appear in link suggestions | Bases and insertion in `proto/review6/library/`; link suggestions and resolution in `proto/real/obsidian-mac/` |

### 2.13 Divergences

| Obsidian does | PKF does | Consequence | Fixture |
|---|---|---|---|
| Closes a header at a line starting with `---` (Properties); ends YAML at `...` | Closes only at exactly `---` | The file is `fence-disputed`: read by PKF's rule, held for structured edits, hashed by raw bytes, reported | §2.6 matrix, staged |
| Reads a header after a BOM or with lone CRs in Properties, not in `processFrontMatter` | Reads it; never writes such a header through Obsidian | `header-after-bom`, `header-lone-cr` | `proto/review6/props/` |
| `processFrontMatter` rewrites flow lists to block and drops comments, even on a no-op | Keeps style and comments on narrow writes | Never write through `processFrontMatter`; Properties edits are external edits | `proto/review6/props/`; list-style fixtures staged |
| Rounds numbers through doubles | Exact decimals; non-portable numbers written quoted | `number-not-portable` | `proto/review6/props/` |
| Case-insensitive match by `toLowerCase` | `navigate` the same; collisions by full fold | Names that differ only in a full fold (`Straße`/`STRASSE`) collide on disk but not as links | `proto/review6/links/`, `proto/review6/names/` |
| Breaks ties by an unstable internal order | `navigate` reports candidates; `target` refuses | Agents never act on a tie | `proto/review6/links/` |
| Does not rewrite `.base` files on rename | Reports `base-link-stale` and offers repair | — | `proto/real/obsidian-mac/` (12 of 12) |
| Reformats a canvas on open | Content hash over canonical JSON | Opening is not a change; a stale write is a proposal | `proto/real/obsidian-mac/` |
| Its CodeMirror 6 editor joins lines with LF | A live document's text keeps every byte, CR and BOM included | A note with a CR or a leading BOM is not bound (`live-bind-unsupported`); its saves are outside edits | §2.5.9, staged |
| Saves an open view's text on its own schedule, whatever changed it | A file is written only from flushed states | Obsidian's saves of a bound view are bound saves, registered as known states, so a carrier's copy of one is an echo | §2.5.9, staged |

### 2.14 The claim

An implementation that claims `obsidian`:

- computes `navigate` equal to Obsidian on every measured link vector, and reports ties as `host-dependent`;
- while Obsidian has the vault open, writes a note that is not bound only through the bridge's checked route (§2.4)
  or makes the write a proposal; never through `processFrontMatter` or an unguarded `Vault.process`;
- when it joins live sessions (§2.5): binds a view only under the conditions of §2.5.3; registers bound saves (§2.5.4);
  writes a live note's file only from flushed states and never while a view of it is bound (§2.5.5); takes every other
  write of a bound note in as an outside edit (§2.5.6); refuses to join on `carrier-overlap` (§2.5.7); and joins only on
  desktop;
- recommends the settings of §2.2 and changes none without consent;
- treats every Obsidian and plugin write as an external edit (§2.10), or, on a bound note, as a live change or an outside edit (§2.5.6);
- gates every host-dependent write on a measured row for the running app version, installer version and platform
  (`host-unmeasured` otherwise);
- states its limits: the measured versions and platforms (in 0.17: desktop macOS 1.14.4 and 1.15.1; iPhone 1.15.1 for
  segment publication only), and the staged rows it does not rely on (the fence matrix, list-style fixtures, the
  phone bridge, Windows, Linux and Android, and every row of the live join, §2.5.9).

## 3. `git`

A vault can be a Git repository: a person's notes with history, or an organisation's home for its wiki and
procedures on GitHub or another Git host, edited in Obsidian, in any editor, in the host's web editor and by
agents. This profile is **new in 0.16**. Its Git rules on names and branches were measured on APFS
(`proto/review6/names/`); everything else in it is **staged** unless a row says otherwise.

### 3.1 The reference scenario

An organisation keeps its wiki and standard operating procedures in one repository (adoption level A0 or A1):

```
AGENTS.md                 how agents work here: read Essentials and the PKF skill; propose by pull request
README.md                 the home hub (type: hub, kind: home), shown first by GitHub
.gitattributes            "* -text" (§3.2), from the kit
.gitignore                device and host state (`.trash/`, `.obsidian/workspace*.json`), from the kit
.github/workflows/pkf.yml the CI check (§3.7), from the kit; a dot folder, never notes
pkf                       the kit's reference script (A1), or the organisation's own
plainkeep/vault.md        the manifest: links: markdown, timezone, features
plainkeep/types/          type notes (note, person, …) if types are on
templates/                Obsidian templates
Engineering/ People/ Policies/ Runbooks/ …   the organisation's folders
```

- `AGENTS.md`, `README.md`, `.gitattributes`, the CI workflow and `pkf` are seeded once from the kit's templates
  ([Suite §4](pkf-0.17.md)) at the person's request. They are the organisation's files from then on: no
  implementation regenerates them. `AGENTS.md` and `README.md` are notes under Files like any other `.md` file;
  dot folders (`.github/`, `.git/`) are never notes ([Files §3](pkf-0.17-files.md)).
- People edit in Obsidian (with the Git host as carrier or Obsidian Git as a committer), in any editor, or in the
  host's web editor (§3.9). Agents read `AGENTS.md`, use `pkf` for checked writes (Operations level 1) and propose
  changes as pull requests (§3.6). The CI check (§3.7) runs on every push and pull request.
- Wiki pages and procedures follow the `knowledge` convention with `owners` and freshness
  ([Conventions §2.5](pkf-0.17-conventions.md)). Who may merge is the Git host's permissions
  ([Suite §2](pkf-0.17.md), Organisations).
- The organisation can move up (plainkeep CLI, a node, the hosted service) and back down without loss
  ([Storage §7](pkf-0.17-storage.md)); a take-out from the hosted service is a folder it can commit to this
  repository again.

### 3.2 Byte fidelity

PKF's raw hash, byte precondition and tree hash are over the bytes in the working tree
([Files §7](pkf-0.17-files.md), [Storage §3](pkf-0.17-storage.md)). Git can change those bytes between the
repository and the working tree, differently on each clone:

- `core.autocrlf=true` (common on Windows) or `input`, or a `text`/`eol` attribute, converts line endings on checkout
  or commit, so a CRLF note becomes LF in the repository or the reverse, and two clones hash the same note
  differently;
- a `working-tree-encoding` attribute re-encodes the file; `ident` expands `$Id$`; a `filter` other than Git LFS runs
  arbitrary clean and smudge programs.

Rules:

- A repository that claims `git` SHOULD contain a root `.gitattributes` with the line `* -text`. Unsetting `text`
  tells Git never to convert line endings for any path; diffs and merges still work. The kit's template is exactly
  that line plus a comment. A repository MUST NOT set `working-tree-encoding`, `ident` or a non-LFS `filter` on notes
  or assets.
- An implementation checks `core.autocrlf` and `git check-attr text eol working-tree-encoding ident filter` for
  tracked paths, and reports `git-bytes-converted` for every path whose bytes Git converts. Transfers and tree hashes
  from such a working tree are taken from the working tree, as found, and the report names the conversion.
- Never use `merge=union` on notes: it can hide a header conflict by putting the second header in the body.

Measured on APFS: spaced and Unicode names stayed byte-stable through checkout, clone and branch switch
(`proto/review6/names/`). Line-ending conversion under each setting, on macOS, Windows and Linux clones, is
**staged**.

### 3.3 Names, case and Unicode

- **Case collisions.** A repository on a case-sensitive file system (a Linux CI runner, GitHub's storage) can hold
  `Notes.md` and `notes.md`; a clone on macOS or Windows holds one of them, and Git then shows the other as modified.
  A collision is reported and never renamed ([Files §8](pkf-0.17-files.md), `name-collision`), and nothing is
  deleted because one of the two disappeared from a case-insensitive checkout. **In a Git checkout the check also
  reads the Git index, the tree being left and the destination tree**: on the folder alone it never sees the pair,
  because the disk already merged it. A source case collision deleted the other branch's note in the APFS experiment
  (`proto/review6/names/`). Because the CI check (§3.7) runs on Linux, it catches a pull request that introduces a
  pair before a Mac or Windows clone receives it.
- **Branch switches, pulls, resets and merges are carrier events**: an implementation runs the name preflight on the
  index, the source tree and the destination tree before any of them, waits while `index.lock` exists, and never
  treats a path missing after a Git operation as a deletion ([Core r17 §7](../engine/core-r17.md)).
- **Unicode.** Names are read from the file system as stored ([Files §3](pkf-0.17-files.md)). Git on macOS converts
  NFD names to NFC in the index when `core.precomposeUnicode` is on; how a repository with NFD names made on Linux
  checks out on macOS is **staged**.

### 3.4 What Git cannot hold

| Entry | What Git does | Rule |
|---|---|---|
| Empty directory | Not recorded; a fresh clone lacks it | `git-empty-dir` (info). A transfer from a clone carries the directories Git has. A directory that must survive holds a file; `.gitkeep` is a dot file and never a note |
| Execute bit | Recorded as mode `100755`; ignored when `core.fileMode=false` | Mode evidence for `pkf-tree/2` comes from the Git index or tree (`git ls-files -s`), not the file system, when `core.fileMode=false` ([Storage §3](pkf-0.17-storage.md)) |
| Symbolic link | Recorded as mode `120000` | Refused by Storage ([Storage §8](pkf-0.17-storage.md)); discovery never follows it ([Files §3](pkf-0.17-files.md)) |
| Submodule | A gitlink (`160000`) and a directory holding another repository | Outside the vault's inventory; `git-submodule` (warning). A whole-vault transfer lists it as excluded |
| Git LFS file without its content | A small pointer file (`version https://git-lfs.github.com/spec/v1`, `oid sha256:<hex>`, `size <n>`) at the path | **Unavailable**, like a cloud placeholder: `lfs-pointer` (warning, hold). Its raw hash is not the content's; writes to the path hold; a transfer refuses it until the content is fetched ([Storage §8](pkf-0.17-storage.md)). The pointer's `oid` is the content's SHA-256, so a `file_sha256` can be compared without fetching ([Conventions §5.2](pkf-0.17-conventions.md)) |
| Large originals | Bloat the repository | Keep them in a declared external root ([Files §10](pkf-0.17-files.md)) or in LFS |

Pointer recognition: a file is an LFS pointer when its path has the `filter=lfs` attribute and its bytes match the
LFS pointer grammar (at most 1024 bytes; first line exactly `version https://git-lfs.github.com/spec/v1`; an
`oid sha256:` line with 64 lowercase hex digits; a `size` line). Measured behaviour of LFS clones is **staged**.

### 3.5 Commits as provenance

A commit records who changed what and when; PKF reads it as **provenance, not authority**.

- An agent or program that commits for a run adds the trailers `PKF-Run: <run id>`, `PKF-Actor: <actor>` (an actor
  of [Files §14](pkf-0.17-files.md), such as `agent:claude`) and, for each Operations request the commit contains,
  `PKF-Request: <request id>` (the request's idempotency key, [Operations §3.1](pkf-0.17-operations.md)). The
  commit's author and committer are the Git host's identities. Neither is authenticated unless the commit is signed
  and the signature verified.
- **The Git bridge commits flushed states** ([Core r17 §6.6](../engine/core-r17.md)). A live note enters a commit only
  with bytes a flush wrote ([Operations §8](pkf-0.17-operations.md)), never with an unflushed text or a bound save
  (§2.5.4); every open document is flushed before the bridge pins. Between the parent commit and the new one, each live
  path's flushes form one chain (one flusher, one sequence), so attribution is exact: the commit carries one
  `PKF-Actor` trailer for **each actor listed in those flushes' receipts**, one `PKF-Request` trailer for each request
  whose changes they contain, and one `PKF-Run` trailer for each run those requests belong to. Each kind is listed
  without duplicates, sorted by the UTF-8 bytes of its value, in the order `PKF-Run`, `PKF-Request`, `PKF-Actor`.
  Changes from outside edits have no PKF actor (Operations §8 attributes them to `outside:<source>`): the commit message
  lists their sources as observed and adds no trailer for them. Paths that are not live keep the receipt-chain rule of
  [Storage §9.4](pkf-0.17-storage.md).

  ```
  Update Roof and Kitchen plan

  Observed outside edits: git (Projects/Roof.md)

  PKF-Run: run-8z2k
  PKF-Request: fable-2026-12-10-0007
  PKF-Actor: agent:claude-fable-5.2
  PKF-Actor: human:tamas
  ```
- A commit made from a pinned capture by a node that keeps history under another carrier says "observed on
  <member> at <pin>", attributes a run only where its receipt matches the captured bytes, and carries unavailable files
  forward ([Storage §9](pkf-0.17-storage.md), [Core r17 §7](../engine/core-r17.md)).
- The receipt of a checked write ([Operations §6](pkf-0.17-operations.md)) names the commit that contains it when the
  writer commits.

### 3.6 Branches and pull requests as proposals

A proposal ([Operations §6](pkf-0.17-operations.md)) MAY be carried as a branch and a pull request. Operations §6
defines the proposal and its outcomes; this is how the `git` profile carries them:

| Proposal | In Git |
|---|---|
| Proposal uid | Branch `pkf/proposal/<uid>`; the pull request's description holds the proposal record (actor, targets, plan, preconditions) in a fenced `pkf-proposal` block |
| Base | The commit the proposer read; every precondition names bytes at that commit |
| The proposed edits | Commits on the branch, one per step where steps are separable |
| Preconditions | Checked by the CI check (§3.7) against the pull request's merge result: a whole-file edit needs the target's raw hash on the target branch to equal the base; a rebaseable narrow edit needs the key's prior value (Operations §4). A failing check is `stale` |
| Acceptance | The merge, by someone the Git host allows to merge. Squash or merge commit, either; the receipt names the resulting commit |
| Rejection | Closing without merge |
| Rebase | A stale narrow edit MAY be recomputed on the new target bytes and pushed again; a stale whole-file edit is a new proposal |
| Receipt and outcome | The merge commit and the new raw hashes. A Core-run vault also writes the outcome into `plainkeep/proposals/<uid>.md` (Operations §6) |

A proposal made at A2 and up is a file under `plainkeep/proposals/` first; the Git bridge module
([Core r17 §11](../engine/core-r17.md)) MAY also open it as a pull request, and records the pull request's address in
the proposal file. At A0–A1 the pull request alone is the proposal. A merge is acceptance only of the reviewed
commits: a push to the branch after review needs a new review, as the Git host's rules decide. This mapping is
specified and **staged**.

A **branch proposal on a live note** ([Operations §6](pkf-0.17-operations.md)) MAY also be opened as a pull request:
the bridge commits the branch's text at its heads on `pkf/proposal/<uid>`, from a base commit that holds a flushed
state of the note. When the pull request is merged, the merge arrives inbound as an outside edit whose base, the
parent's blob, is that flushed state (§3.10), so it merges three-way and is not stale because the note changed in the
meantime. **Staged.**

### 3.7 The CI check

The kit's CI workflow ([Suite §4](pkf-0.17.md)) runs `pkf lint` on every push and pull request, and MAY run it on a
schedule (for `freshness-due`, [Conventions §2.3](pkf-0.17-conventions.md)). `pkf lint`:

- reads the tree under [Files](pkf-0.17-files.md), and under [Types](pkf-0.16-types.md) and the claimed conventions
  when the manifest enables them;
- checks the repository rules of this profile: `.gitattributes` and `git-bytes-converted` (§3.2), name collisions over
  the index and tree (§3.3), `spelling-differs` (Files §9.1, §3.8), `lfs-pointer` and `git-submodule` (§3.4), `conflict-markers`
  (§3.10);
- on a pull request, checks the preconditions of a `pkf-proposal` block (§3.6);
- prints the result envelope ([Operations §10](pkf-0.17-operations.md)) as JSON and a summary for people;
- **fails** (exit status 1) when an `error`-severity diagnostic is present, or when the change introduces a diagnostic
  with effect `hold` or `refuse` on a path it touches; a plan is judged by what it introduces, so faults already in
  the vault never fail a change that does not touch them; exits 2 when it cannot read the vault (an unsupported
  `format`, [Files §4](pkf-0.17-files.md)); otherwise 0.

The kit's runner (`pkf-run`) tests implementations, not vaults: a repository that ships its own script runs the runner
against it to back that script's claim (A1).

### 3.8 Rendering on GitHub

| Item | On GitHub | Rule |
|---|---|---|
| `[[wikilinks]]` | Shown as literal text | A vault read on GitHub sets `links: markdown` ([Files §9.4](pkf-0.17-files.md)); writers use relative Markdown links with percent-escaped paths. An edited link keeps the form it had |
| Relative Markdown links | Open the file; paths are case-sensitive | A link whose spelling differs in case from the stored path is `spelling-differs` ([Files §9.1](pkf-0.17-files.md)) |
| Heading fragments | GitHub anchors are generated slugs (lower case, hyphens); Obsidian resolves `#Heading%20text` by heading text | The link opens the file on GitHub but may not scroll to the section. Citations keep Obsidian's fragment ([Conventions §2.2](pkf-0.17-conventions.md)). **Staged** |
| Block anchors ` ^id` | Shown as text | Harmless; they stay |
| Embeds `![[x]]` | Literal text | Use `![alt](path)` for images in `links: markdown` vaults |
| The YAML header | Shown as a table above the note | Flat values render; **staged** |
| `README.md` | Shown when the folder is opened | May be the home hub ([Conventions §2.5](pkf-0.17-conventions.md)) |

### 3.9 The host's web editor

GitHub's web editor (and github.dev) commits what is in the browser. What it does to bytes is **unmeasured**; until
the fixture runs, every row is **staged**, and an implementation treats a web-editor commit as an external edit
([Operations §5](pkf-0.17-operations.md)): line endings of a CRLF note; whether a final newline is added or removed;
whether a BOM is kept; trailing whitespace; NFC or NFD of a new file's name; a new file's name with characters that
are not portable ([Files §8](pkf-0.17-files.md)); an edit to a note whose header is `fence-disputed`. The fixture
commits each case through the web editor and compares the blob with the expected bytes.

### 3.10 Git as carrier, Git as history, and device state

- **Git as carrier**: every copy is a clone; pulls, merges and checkouts deliver changes. This is a carrier of
  [Capabilities §2](pkf-0.17-capabilities.md) carrier mode, with the rules of §3.3. A Git merge policy must preserve
  conflicts that need a person's review. A note with a complete conflict block (`<<<<<<<`, `=======`, `>>>>>>>` at line
  starts, in that order) is `conflict-markers`, and structured edits to it hold until a person resolves it. Under
  live-document replication, the clones of one remote are one carrier group, which may hold at most one live member's
  folder ([Capabilities §2.6.10](pkf-0.17-capabilities.md)).
- **A pull while a session is open is an outside edit.** A pull, merge, checkout or reset that changes a live note
  whose session is open is not a replacement of the note: the member that owns the folder takes the new bytes in with
  its location state as base (Capabilities §2.6.6), and the session merges them three-way with the live edits made
  since (`outside-edit-merged`, [Operations §8](pkf-0.17-operations.md)). The Git bridge's inbound commits are taken
  in the same way: their parent's blob is a flushed state, because the bridge commits flushed states (§3.5), so it is a
  known base. With no session open, 0.16's rule holds: a change whose base equals the vault's current raw hash applies,
  any other becomes a proposal ([Core r17 §6.6](../engine/core-r17.md)). A folder that is a live member's location
  MUST NOT also pull from the remote the Git bridge serves, or one commit enters twice (`carrier-overlap`).
- **Git as history** under another carrier (iCloud, Obsidian Sync, Syncthing) is not a carrier: the repository keeps
  its Git directory outside the carried folder, only records, never checks out, resets, pulls or merges into the
  carried folder, and commits from pinned captures ([Storage §9](pkf-0.17-storage.md), Core r17 §7). A `.git` folder
  inside a folder that iCloud or a sync service carries is not supported: the carrier would move a lock and an object
  store that only Git may write. Pushing history is egress and is checked against the engine's policy
  ([Core r17 §5](../engine/core-r17.md)).
- **Device state** never lives in the working tree: it lives in the per-worktree Git directory
  (`<git-dir>/plainkeep/`) or outside the vault, because `git clean -x` and `-X` delete ignored files without any sign;
  a `.gitignore` entry alone is not enough. Context ids are per branch in the repository's config
  ([Core r17 §3](../engine/core-r17.md)).

### 3.11 Divergences

| Git or GitHub does | PKF does | Consequence |
|---|---|---|
| Does not record empty directories | Storage carries them | A clone's tree hash lacks them: `git-empty-dir` |
| May convert bytes on checkout | Hashes working-tree bytes | `git-bytes-converted`; recommend `* -text` |
| Renders wikilinks as text, anchors as slugs | Both link forms valid | `links: markdown`; heading fragments may not scroll |
| Case-sensitive paths on the server, case-insensitive on clones | Collision key over index and trees | `name-collision`, `spelling-differs` |
| Commit identities are unauthenticated | Actors are provenance | Trailers name actors; authority is the host's permissions |

### 3.12 The claim

An implementation that claims `git`:

- reads a working tree and the Git index without changing either, and never writes while `index.lock` exists;
- runs the name preflight before every tree-changing Git operation it performs, and reports the codes of §1.4;
- takes mode evidence from Git when `core.fileMode=false`, and treats LFS pointers as unavailable;
- carries proposals as branches and pull requests as in §3.6 when it opens pull requests;
- adds the trailers of §3.5 to the commits it makes for a run, and commits only flushed states of live notes;
- takes a pull into a folder with an open session in as an outside edit (§3.10);
- provides or runs the CI check of §3.7;
- states its limits (for example `no LFS`, `no submodules`, the platforms of its clones).

## 4. `markdown` and `tolaria`

### 4.1 `markdown`: any editor without a plugin

The `markdown` profile covers every editor used on a vault with no PKF plugin: VS Code and its family, iA Writer,
Typora, vim, Zettlr, GitHub's web editor (§3.9) and others.

**What holds.** Every rule of [Files](pkf-0.17-files.md): any edit is read on the next scan; unknown keys, `_` keys
and bytes an editor does not touch stay as they are; the safe-to-edit-anywhere guarantee holds (Files §13.7); a note
never depends on plainkeep to be read. A person can follow Essentials and the conventions by hand. An agent can make
level-1 checked writes with the kit's `pkf` script ([Operations §2](pkf-0.17-operations.md)). While a live session is
open on a note, every save of it is an **outside edit**: the member that owns the folder merges it three-way against
the folder's last known state ([Capabilities §2.6.6](pkf-0.17-capabilities.md), `outside-edit-merged`), or carries it
as a branch proposal when it cannot (`outside-edit-unbased`).

**What does not hold.**

- **No write owner.** Nothing tells an implementation whether the editor holds unsaved text. A level-1 writer MUST
  refuse when the owner check is unknown and a host may be editing, unless the person runs it
  ([Operations §2](pkf-0.17-operations.md)); a level-2 writer makes such a write a proposal.
- **No link agreement.** The editor's link resolution is not measured, so `navigate` describes Obsidian, not this
  editor. Many editors show wikilinks as plain text. Relations written as explicit paths (Files §9.4) work everywhere.
- **No template behaviour, no property editor rules.** An editor's own templates and property panels are external
  writers.
- **Saves are not atomic for readers** (Files §13.7): in-place savers truncate then write, replacing savers leave the
  file absent for a moment, and scratch files appear beside notes. An outside edit is taken in only after two equal
  observations of the file's bytes, and never from a scratch file.
- **No live join.** No editor in this profile binds to a live document. Edits made meanwhile in the session reach the
  editor only when a flushed state is written into the file. An editor that then saves its old buffer over that file
  without reloading makes a **stale save**: it is held for a person as a branch proposal, never merged, so the newer
  text survives (Capabilities §2.6.6, reason `stale-save`).

An implementation that claims `markdown` keeps every byte an editor wrote, never acts on an empty or missing file
while that observation is stale, treats every editor save as an external edit (an outside edit while a session is
open), and applies the level-1 owner rule above.

### 4.2 Editors measured or documented

| Editor | How it fits |
|---|---|
| Typora 1.10.9 (run, `proto/real/gui-editors/`) | Keeps every byte outside the edited block (line endings, a missing final newline, trailing spaces, quotes, header formatting, link style) and keeps extended attributes; rewrites a lone-CR file to LF without its final line break. Saves by replacing the file, with a transient `name~.md` holding the **old** bytes for about 20 ms; autosaves when it loses focus. **Overwrites an external change made less than about a second before its save without asking**; later, it asks to reload, and its *Revert* answer can move the typed text into macOS Versions, outside the folder. Under a live session the overwrite is a stale save, held for a person (§4.1). Wikilinks are plain text |
| Cursor 3.24, VS Code family (Cursor run; VS Code not installed) | Keeps bytes and extended attributes and saves in place (the file is empty for under a millisecond); converts lone-CR files to CRLF. Refuses to save over any external change since its last read ("the content of the file is newer"); *Overwrite* drops the external change |
| vim (Apple vim 9.1, run, `proto/real/git-vim/`) | Writes in place under every `backupcopy` setting, keeps `.name.md.swp` beside the file, and drops extended attributes on every save (29 of 29) |
| VS Code with Foam (not run) | A good Files editor: wiki, section and block links. Its own ambiguity rules can pick a different file, and generated link definitions must not override PKF identity |
| iA Writer, Zettlr (not run) | Compatible Markdown and headers; their link-style options change bytes, which the engine re-reads |
| GitHub web editor, github.dev | §3.9 (staged) |
| Logseq, Bear, Ulysses (not run) | **Conversions with a receipt**, not hosts |
| MkDocs, Quartz | **Publish targets** of an export ([Storage §7](pkf-0.17-storage.md)), with links checked for case (`spelling-differs`) |
| Craft, Notion, Anytype (not run) | Their documents live in the app's own database, not in files: **conversions with a receipt** in both directions, never a host |

### 4.3 `tolaria`

Tolaria (refactoringhq/tolaria, AGPL-3.0) opens any folder of Markdown files as a vault, with optional Git. This
profile is **documented, not run**: its rows come from Tolaria's concept pages read on 4 Dec 2026, and a fixture run
on a real install must confirm each before the plugin or `interop` relies on it. Every write that depends on a row
below is a proposal (`host-unmeasured`). Tolaria does not join live sessions: its saves, its agents' writes and its Git
pulls are outside edits while a session is open ([Operations §8](pkf-0.17-operations.md)).

| Field | Tolaria (documented) | What an implementation does |
|---|---|---|
| Title | The first `# ` heading; the file name is separate. It can rename a new untitled note's file from its first heading, and has a manual rename-to-title action | Library templates write `# {{title}}`, so heading and file name agree at creation ([Types §7](pkf-0.16-types.md)). A Tolaria rename is a host rename. Recommend leaving auto-rename on only for untitled notes |
| Links | Wikilinks resolve by file name or title | Compare with `navigate` in the fixture run. Until Tolaria opens the path form at the same note (the host agreement check of [Files §9.3](pkf-0.17-files.md)), a write that depends on what Tolaria opens is held |
| Type definitions | Notes with `type: Type`, anywhere in the vault, named by their first heading; a value on a property is a default for new notes; a `template` key | `interop` MAY mirror each active type note as a Tolaria type note at `plainkeep/mirrors/tolaria/<name>.tolaria.md`: a configuration path ([Files §3](pkf-0.17-files.md)), outside record targeting and never a person's note. The dotted suffix keeps a bare `[[<name>]]` from ever reaching it. The mirror is keyed by the type `name`, and its heading is exactly `name`, the value records carry in `type`. `label` goes to `_sidebar_label`, and `icon`, `color`, `order`, `defaults` and the template to Tolaria's keys. Mirrors are created with no-replace, regenerated only while their bytes equal the last generated bytes, and otherwise offered as a diff ([Core r17 §6.6](../engine/core-r17.md)). **Off until the profile is measured** |
| Type values | `type:` names the type; capitalised by convention (`type: Project`) | A record's `type` is the type `name`, compared exactly. Whether Tolaria binds `type: project` to a type note headed `project` is the profile's first fixture; until it passes, the mirror is preview-only |
| Presentation | `_icon`, `_color`, `_order`, `_sidebar_label`, `_width`, `_pinned_properties`, `_list_properties_display`, `_display` | Preserved as host keys ([Files §5](pkf-0.17-files.md)). The mirror fills the type note's keys from the type's hints |
| Relations | Any wikilink-valued key is a relation; built-in inverses for `belongs_to`/`has` and `related_to` | PKF relations appear as relations. Declared inverses ([Types §5](pkf-0.16-types.md)) are not shown by Tolaria; its backlinks cover them |
| Inbox | A workflow over unorganised notes, not a folder (criterion not documented) | No conflict |
| Assets | Pasted web images go to `attachments/` | Ordinary assets ([Files §10](pkf-0.17-files.md)) |
| Agent writes | An MCP server with `update_note` (whole note, optional modification-time guard) and append | A modification time is weaker than the raw-hash precondition. Writes from Tolaria's agents are external edits: an implementation re-reads them, and merges them three-way as outside edits while a session is open |
| History and sync | Built-in Git client: commit, pull, push, conflict resolution; a vault may be a subfolder of a repository | Git as carrier or as history (§3.10). With a carrier other than Git, do not also use Tolaria's pull and push in the carried folder. A pull while a session is open is an outside edit (§3.10); its commits may catch an unflushed state, so prefer the Git bridge for history |

## 5. `mdbase`

[mdbase](https://mdbase.dev) 0.3.0 ("Typed Markdown Collections") defines how tools read, validate, query and write a
folder of Markdown records with types. A folder is an mdbase collection when it has an `mdbase.yaml` at its root. This
profile lets a generic mdbase tool read and validate a PKF vault **without changing PKF's notes or type notes**: an
implementation generates a **mirror**, the mdbase configuration and type files derived from PKF's type notes
([Types §3](pkf-0.16-types.md)). PKF remains the authority; the mirror is rebuildable output, like every mirror of
[Core r17 §6.6](../engine/core-r17.md).

### 5.1 When, and what it claims

- The profile is specified since 0.16 and built **after M2** (it needs types, [Core r17 §14](../engine/core-r17.md)). No
  mdbase implementation has been run against a PKF vault: every row of this section is **staged**.
- It targets mdbase spec version exactly `"0.3.0"`. A v0.3 tool rejects v0.2 and v0.4 collections, so a new mdbase
  minor version is a new profile version, measured before it is generated.
- The mirror is opt-in. Enabling it is a preview ([Operations §3](pkf-0.17-operations.md)) that lists every file it
  writes, the root `mdbase.yaml` among them, and the existing files that block it (§5.3).

### 5.2 The generated files

| Path | What | Written |
|---|---|---|
| `mdbase.yaml` | The collection configuration (§5.3) | At the vault root, only with consent: the **one root file outside `plainkeep/` that an implementation generates** |
| `plainkeep/mirrors/mdbase/types/<name>.mdbase.md` | One mdbase type file per active PKF type (§5.4) | Generated |
| `plainkeep/mirrors/mdbase/contracts/` | mdbase data contracts | Named in the configuration; created only when it has content. Empty in 0.17: contracts are deferred ([Types §10](pkf-0.16-types.md)) and first appear here as `implements` |

No `mdbase.lock.yaml` is written (PKF's library lock is [Types §10](pkf-0.16-types.md); mdbase's managed packs are not
adopted). mdbase tools keep derived state in `.mdbase/`, a dot folder that PKF never reads as content. The `.mdbase.md`
suffix keeps a bare `[[<name>]]` from reaching a mirror file in Obsidian.

### 5.3 `mdbase.yaml`

The generated configuration, for a vault whose manifest has `timezone: Europe/Budapest`, templates in `templates/`,
an `ignore` glob `Archive/Old export/**`, one bundle at `Agents/Summarize/` (main `SKILL.md`, member note
`Agents/Summarize/notes.md`), and whose `plainkeep/` holds `vault.md`, `types/`, `proposals/` and
`mirrors/{mdbase,tolaria}/`:

```yaml
# Generated by plainkeep from plainkeep/types/. Edit the type notes there; an edit here is offered back as a
# proposal and is never overwritten.
spec_version: "0.3.0"
settings:
  timezone: Europe/Budapest
  types_folder: plainkeep/mirrors/mdbase/types
  contracts_folder: plainkeep/mirrors/mdbase/contracts
  record_extensions: [md]
  validation: warn
  explicit_type_keys: [type]
  id_field: id
  exclude:
    - "plainkeep/*.md"
    - "plainkeep/types/**"
    - "plainkeep/proposals/**"
    - "plainkeep/mirrors/tolaria/**"
    - "templates/**"
    - "Archive/Old export/**"
    - "Agents/Summarize/notes.md"
```

Key by key:

| Key | Value | Why |
|---|---|---|
| `spec_version` | `"0.3.0"` | §5.1 |
| `settings.timezone` | The manifest's `timezone`; omitted when the manifest has none | mdbase needs a durable IANA zone; it reports `timezone_required` without one |
| `settings.types_folder` | `plainkeep/mirrors/mdbase/types` | Keeps every generated file under `plainkeep/` |
| `settings.contracts_folder` | `plainkeep/mirrors/mdbase/contracts` | Set explicitly so mdbase's default `_contracts` does not reserve a root folder name a person may use |
| `settings.record_extensions` | `[md]` | `.base` files stay the host's ([Query §1](pkf-0.17-query.md)); `.canvas` is an asset ([Files §10](pkf-0.17-files.md)) |
| `settings.validation` | `warn` | Validity is reported, never a reason to refuse an outside edit |
| `settings.explicit_type_keys` | `[type]` | Only the `type` property selects a type; mdbase's default `[type, types]` would let a `types` property select one |
| `settings.id_field` | `id`, **only when the id namespace has no collisions** (below) | mdbase then resolves a simple wikilink by id before file name |
| `settings.exclude` | Below | Keeps configuration, templates, ignored paths and bundle members out of the record set |

**`id_field: id` is written only when all of these hold**, and is otherwise left out and reported
`mdbase-id-field-off`: the vault's PKF identity is active ([Files §4](pkf-0.17-files.md)); no id is contested
([Files §12](pkf-0.17-files.md)); and no note's file name without `.md` equals any active id (mdbase tries an id before
a file name, so such a note would be shadowed). When a collision appears later, the next regeneration drops the key.

**`exclude`** lists, in this order, with mdbase's glob grammar (case-sensitive, `**` only as a whole component):

1. `plainkeep/*.md`, and `plainkeep/<child>/**` for each child folder of `plainkeep/` other than `mirrors`, and
   `plainkeep/mirrors/<host>/**` for each host folder other than `mdbase` (the types and contracts folders are skipped
   by mdbase itself). Not `plainkeep/**`: mdbase 0.3.0 does not say whether `exclude` also hides the types folder,
   and the profile does not depend on the answer;
2. the manifest's templates folder, `<templates>/**`;
3. each `ignore` glob of the manifest ([Files §4](pkf-0.17-files.md)) that mdbase's grammar can express; one it cannot
   is reported `mdbase-unmapped`;
4. for each recognised bundle ([Types §8](pkf-0.16-types.md)), each member note's path, and `<member dir>/**` for each
   member directory, so that the main file is the bundle's only record. A path containing `*`, `?`, `[` or `]` cannot
   be written literally in an mdbase glob and is reported `mdbase-unmapped`.

The list is regenerated when its inputs change (a new `plainkeep/` child, a new bundle, a changed manifest).

**The root file.** `mdbase.yaml` is the one exception to "nothing at the root" for generated files. It is written only
after the person consents in the enabling preview; later regenerations that keep the person's choices happen without
asking while its bytes match (§5.5); removing the profile deletes it, with a preview, while its bytes match. If a root
`mdbase.yaml` exists whose bytes the implementation never generated, the vault is already an mdbase collection: the
implementation reports `mdbase-root-occupied` and writes nothing at the root; the person may keep theirs or replace it
through a preview of the difference. A folder below the root with its own `mdbase.yaml` is `mdbase-nested-root`:
mdbase tools stop scanning there, so the notes below it are outside the mirror's collection.

### 5.4 Type files

One file per active type note, `plainkeep/mirrors/mdbase/types/<name>.mdbase.md`. For the library's `meeting`:

```markdown
---
kind: mdbase.type
name: meeting
schema:
  dialect: json-schema-2020-12
  value:
    $schema: "https://json-schema.org/draft/2020-12/schema"
    type: object
    additionalProperties: true
    required: [type, start]
    # … properties, allOf and x-pkf-* members: the Types §6 projection of meeting (abridged)
collection:
  links:
    people[]:
      target_type: person
      validate_exists: true
    projects[]:
      target_type: project
      validate_exists: true
  read_defaults:
    status: scheduled
x-plainkeep:
  source: plainkeep/types/meeting.type.md
---
# meeting

Generated from `plainkeep/types/meeting.type.md`. Edit that note, not this file.

## Meaning
…copied from the type note…

## Not this
…copied from the type note…
```

| mdbase key | From PKF | Rule |
|---|---|---|
| `kind` | — | `mdbase.type` |
| `name` | The type's `name` | A name that is not lower-case ASCII letters, digits, `_` and `-` is `mdbase-unmapped` and its type file is not generated |
| `version` | — | Left out. PKF type notes are not versioned in place; the library lock ([Types §10](pkf-0.16-types.md)) is the record of installed versions. (mdbase says SHOULD) |
| `match` | — | **Never written.** A folder never decides a type; records select their type by `type` alone |
| `schema` | The JSON Schema projection of [Types §6](pkf-0.16-types.md) | Embedded unchanged as `value` (it has `additionalProperties: true`, since unknown keys are valid in PKF). Its `x-pkf-*` members are annotations to an mdbase validator. The projection is a validator hint, not the authority; PKF numbers are exact decimals |
| `collection.links` | Each `link(t)` property as `<p>`, each `links(t)` as `<p>[]` | `target_type: t` when the vault has type `t`; no `target_type` for `link(any)` or an absent type. `validate_exists: true` (a typed relation must have one target). `file` properties are not listed: they point at assets, which are not mdbase records |
| `collection.read_defaults` | The type's first status | `status: <first status>` only when the type has statuses and the first applicable status is the same for every kind. Otherwise left out and reported `mdbase-unmapped` |
| `collection.unique` | Each `unique` property ([Types §9](pkf-0.16-types.md)) | `{field: <p>, scope: type, enforce: report}` |
| `collection.display` | The type's `icon` | `icon` only. PKF's `color`, `label`, `order` and `display` have no mdbase counterpart |
| `collection.path` | — | Not written. mdbase placeholders name header fields; PKF's `{title}` is the title the person typed, and its collision suffix is ` 1`, not ` (2)`. An mdbase tool creating a record supplies a path |
| `lifecycle` | — | Not written: no value is managed on every update |
| `implements` | — | Not written in 0.17 (contracts deferred) |
| `x-plainkeep` | The type note's path | `source`, so a person reading the mirror finds the authority |

The body copies the type note's `## Meaning` and `## Not this` sections, byte for byte, under a heading with the
type's name.

**Generated bytes.** Mirror files hold nested maps, which are outside PKF's value model
([Files §6](pkf-0.17-files.md)): PKF reads them as configuration with `unsupported-value` entries and never makes a
narrow write to them; they are only ever generated whole. Their bytes follow the layout of the examples above: exact
`---` fences around a type file's header; block maps with two-space indentation; keys in the order of the tables in
§§5.3–5.4, and the members of `schema.value` in the order of RFC 8785 canonical JSON (keys sorted by UTF-16 code
units, as [Types §6.1](pkf-0.16-types.md) serialises the projection); flow style for the
lists `record_extensions`, `explicit_type_keys`, `required` and the projection's `enum` lists, block style for every
other list; double quotes only where YAML 1.2 requires them; LF line endings; exactly one final newline. Two
implementations therefore generate identical mirrors from identical type notes, which is what lets each recognise the
other's output (§5.5).

### 5.5 Keeping the mirror in step

- The implementation keeps the bytes it last generated for each mirror file ([Core r17 §6.6](../engine/core-r17.md)).
  It regenerates a file **only while the file still has those bytes**, through a checked write with the raw-hash
  precondition; a missing mirror file is regenerated with no-replace.
- **The mirror is generated from flushed states.** Its inputs are the type notes' and the manifest's flushed bytes
  ([Operations §8](pkf-0.17-operations.md)): a type note edited live changes the mirror only after it flushes, so an
  mdbase tool never reads a mirror of a text that was never a file. Mirror files are generated whole and are never live
  documents; an edit to one is `mdbase-mirror-edited`, never merged.
- When a mirror file's bytes differ from the last generated bytes, an mdbase tool or a person edited it:
  `mdbase-mirror-edited`. The file is not regenerated, not overwritten and not merged. The implementation offers a
  **type-change proposal** ([Types §9](pkf-0.16-types.md), [Operations §6](pkf-0.17-operations.md)): it diffs the
  edited file against the last generated bytes and maps each change it can back to the type note (a property added to
  `schema.value.properties` in a form the projection produces → a `properties` entry; `required` → `required`;
  `collection.links` target types → `link(t)` or `links(t)`; `collection.unique` → `unique`; the body's sections →
  `## Meaning` and `## Not this`). A change it cannot map is shown in the proposal as a diff with no proposed edit. The
  proposal previews every record the type change would validate.
- Accepting the proposal changes the type note; the mirror is then regenerated from it. Rejecting it leaves the edited
  mirror in place, still held, until the person chooses to restore the generated bytes (a checked write with a preview)
  or to keep editing. An edit is never silently discarded.
- `generated_by` in a file never authorises replacing it.

### 5.6 Divergences

Each row is a fixture in `vectors/hosts/mdbase/`, run against an mdbase 0.3.0 implementation claiming `core_read`,
`collection_semantics` and `links`. All are **staged**.

| mdbase does | PKF does | Consequence |
|---|---|---|
| Resolves an ambiguous simple wikilink by same folder, fewest segments, then code-point order | `navigate` reports what Obsidian opens; `target` refuses ambiguity ([Files §9](pkf-0.17-files.md)) | An mdbase tool may resolve, and rewrite on rename, a link PKF holds ambiguous. Relations PKF writes are explicit paths, which both resolve alike |
| Compares link targets by path key: NFC, full case fold, Unicode 17.0 | `navigate` uses ECMAScript `toLowerCase`; collision keys a full fold with Unicode 16.0 | `[[STRASSE]]` reaches `Straße.md` in mdbase, not in Obsidian; characters new in Unicode 17 fold differently |
| Suffixes a colliding new path with ` (2)` | Suffixes with ` 1` (Obsidian's) | Names of records created by each differ |
| Leaves `[[/Topic]]` to its general rule (a wikilink containing `/` resolves from the root) | Root-anchored exact path | Expected equal; fixture needed |
| With `id_field`, resolves `[[pk_…]]` by id | `[[pk_…]]` is a bare name | A link by raw id works in mdbase, not in Obsidian. PKF writes ids in `cite:` and properties, not as link targets |
| Records created by an mdbase tool have no id until PKF first acts on them | `ids: required` types get an id when created or first acted on ([Files §12](pkf-0.17-files.md)) | Id-less records are valid; an id is added by the first PKF action that needs it |
| Applies read defaults to missing keys only | Displays the first status for missing **and** null | A `status:` null shows a status in PKF, null in mdbase |
| Compares type names case-insensitively | Compares `type` exactly | `type: Meeting` selects `meeting` in mdbase and then fails the projection's `type` const; in PKF it is type-absent |
| Excludes paths listed in `exclude` from discovery and links | An ignored note is still a link target ([Files §4](pkf-0.17-files.md)) | Links into ignored paths are unresolved in mdbase |
| Skips paths with invisible characters, NTFS short-name shapes (`GIT~1`), `node_modules` components | Reads them, reports names that are not portable ([Files §8](pkf-0.17-files.md)) | Such notes are invisible to mdbase; reported `mdbase-unmapped` when the mirror is generated |
| Extracts links from indented code; decodes only `%20` in Markdown destinations | CommonMark code is opaque; destinations decoded as `decodeURI` ([Files §9.1](pkf-0.17-files.md)) | Link sets differ on those inputs |
| Validates a JSON data model | Exact decimals; a non-portable number may be quoted text in a `number` property | The projection accepts both forms ([Types §6](pkf-0.16-types.md)) |
| Never blocks a write on a cross-record check | A plan that newly breaks another record's typed relation is refused ([Operations §5](pkf-0.17-operations.md)) | Writes through mdbase tools are external edits (outside edits, merged three-way while a session is open, [Operations §8](pkf-0.17-operations.md)); PKF reports what they break |

The header fence is no longer a divergence: both read a header closed by exactly `---`.

### 5.7 The claim, what it does not cover, and when to revisit

An implementation that claims `mdbase` generates the mirror of §§5.2–5.4, keeps it in step by §5.5, and shows that a
**generic mdbase 0.3.0 reader** claiming `core_read` and `collection_semantics` (and `links`, for relations) **can read
and validate the vault offline**, with only the divergences of §5.6. Its limits name the mdbase version and any
`mdbase-unmapped` findings.

Not claimed: that a specific mdbase application can use the vault. TaskNotes 1.0.12, for example, requests
`full_collection` and five contracts, among them `tasknotes.task`, `tasknotes.settings`, `obsidian.base` and
`mdbase.view`, and its documented folder route goes through its online copy; whether it completes a PKF task with the
intended status, recurrence and access is a **separate integration test**.

Why a generated mirror and not PKF type notes written as mdbase type files: an mdbase type file's `schema.value` is a
nested map, outside PKF's flat value model and not editable in Obsidian's Properties; every PKF key would move under
`x-pkf`; a type note would carry two identities (`type: type` and `kind: mdbase.type`); and PKF's type grammar would be
bound to a 0.x specification that rejects other minor versions. **Revisit** that choice (making PKF type notes valid
mdbase type files) if two independent mdbase-writing tools become part of the owner's setup, since two writers editing
generated type files would make the mirror's proposal route the common case.

## 6. Adding a profile

To support a new host:

1. Fill in every field of §1.2 for the host, each row with its versions and evidence state (measured, documented or
   staged).
2. Write the fixtures under the kit's `vectors/hosts/<profile>/`: at least the header matrix of §2.6, link resolution
   against `navigate` ([Files §9.2](pkf-0.17-files.md)) including ties and case, a property edit and its bytes, a
   rename, a save during an external change, and the host's byte behaviour (line endings, final newline, BOM, scratch
   files).
3. Run them on the named versions and platforms. Record results beside the fixture.
4. List the divergences, each with its consequence and fixture.
5. Define the claim: what a claiming implementation must do, and the limits it must state.
6. If the host keeps its own type definitions or settings, define the mirror: its paths under
   `plainkeep/mirrors/<host>/` (with a dotted file-name suffix so bare links never reach it), how it is generated, and
   how an edit made in the host becomes a proposal ([Core r17 §6.6](../engine/core-r17.md)). A mirror outside
   `plainkeep/` needs a decision recorded in the suite.
7. Say whether the host can join live sessions through a binding to the note's live document (as Obsidian does
   through the plugin, §2.5), what the binding needs, and how its saves are recognised as bound saves. A host without a
   binding is described by how its saves arrive as outside edits: in place or replacing, scratch files, whether it can
   save a stale buffer over a newer file, and whether it reloads after an external change
   ([Capabilities §2.6.6](pkf-0.17-capabilities.md)).
8. Until rows are measured, writes that depend on them are proposals (`host-unmeasured`), and a binding that depends
   on them is not made. Rerun the fixtures on each new host version before trusting it.

## 7. Changes from 0.16

**Changed**

- The introduction and §1.2: a host either joins live sessions through a binding or its saves are outside edits; the
  field *Live editing* is new in every profile (R146, R148, R153).
- §1.4: the `obsidian` claim is §2.14; host-related codes of Operations (`live-ineligible`, `merge-coarse`,
  `outside-edit-merged`, `header-merge-invalid`) and Capabilities (`carrier-overlap`, `outside-edit-unbased`,
  `live-document-unavailable`) are listed (R145, R146, R148, R154).
- §2.3: the plugin does four things; it is the write owner for notes that are not bound, and joins live sessions
  (R146, R153).
- §2.4 "Writes while Obsidian is open" is rewritten by the state of the note: bound, live but not bound, not live,
  and without the plugin. The bridge's checked route is kept for every note that is not bound; Obsidian's saves without
  the plugin are outside edits, three-way merged while a session is open (R146, R148, R153).
- §§2.5–2.13 of 0.16 are §§2.6–2.14.
- §2.10: on a bound note, editor edits by Linter, Templater and other plugins are live changes and their file writes
  outside edits (R148, R153).
- §2.12: Obsidian Git on a joined device; a new Obsidian Sync row (R153, R154).
- §2.13: two divergences of the live join (line breaks in the editor; Obsidian's own saves) (R153).
- §2.14: the claim covers the live join (R153).
- §3.5: commits carry `PKF-Request` trailers; the Git bridge commits flushed states, with one `PKF-Actor` trailer per
  actor in the flushes' receipts (R151, R156).
- §3.6: a branch proposal on a live note may be opened as a pull request (R149).
- §3.10: a pull while a session is open is an outside edit; the Git bridge's inbound commits merge from flushed bases;
  Git clones are one carrier group; a location must not pull from the bridge's remote (R148, R154).
- §3.12: the claim commits only flushed states and treats pulls with an open session as outside edits (R148, R156).
- §§4.1–4.3: saves from editors without a binding and from Tolaria are outside edits; stale saves are held (R148).
- §5.5: the mdbase mirror is generated from flushed states; mirror files are never live documents. §5.6: writes
  through mdbase tools are outside edits (R148, R156).
- §6: a new profile says whether and how it joins live sessions (R153).
- References updated to Operations 0.17 (§8 live documents and sessions, §10 envelope and diagnostics), Storage 0.17,
  Capabilities 0.17, Conventions 0.17 and Core r17.

**New**

- §2.5 Joining live sessions: when the plugin joins; what the binding needs (automerge-repo, automerge-codemirror,
  `registerEditorExtension`, cited); binding a view; bound saves registered as known states; writing the local file
  only from flushed states; other writers inside Obsidian; Obsidian Sync and other carriers; mobile staged; the staged
  fixtures (R152, R153, R154).
- Diagnostic `live-bind-unsupported` (R153).

**Removed**

- "The bridge owns plainkeep's file commits while Obsidian has the vault open" as a rule for every note: a bound note
  is written through its live document (R146, R153).
- The list of changes from 0.15; it stays in [Hosts 0.16](pkf-0.16-hosts.md).
