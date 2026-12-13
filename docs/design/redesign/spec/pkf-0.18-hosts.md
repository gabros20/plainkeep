---
doc: pkf-0.18-hosts
title: "PKF 0.18 · Hosts"
kind: spec
status: current
supersedes: pkf-0.17-hosts
date: 2026-12-13
---
# PKF 0.18 · Hosts

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **Replaces:** [Hosts 0.17](pkf-0.17-hosts.md)

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Files](pkf-0.18-files.md) · [Records](pkf-0.18-records.md) · [Types](pkf-0.18-types.md) · [Contracts](pkf-0.18-contracts.md) · [Operations](pkf-0.18-operations.md) · [Replication](pkf-0.18-replication.md) · [Collaboration](pkf-0.18-collaboration.md) · [Conventions](pkf-0.18-conventions.md) · [Policy 1](../engine/policy-1.md) · [Live 1](../engine/live-1.md) · [Product · Pronto](../products/pronto.md)

This part records how real hosts treat a PKF vault: Obsidian, Git and GitHub, any Markdown editor, Tolaria, tools
that read mdbase collections, and the agent hosts that load Agent Skills (Claude Code, Codex). A **host** is a program
that people or agents use to open, edit, store, share or run the vault's content without being a PKF implementation.
The format's rules are in [Files](pkf-0.18-files.md) and the other parts; they do not assume any host. This part says
what each host was measured or documented to do, where it differs from the format, and what an implementation that
claims the host's profile must do about it. It is for implementers of the `host:obsidian`, `host:git`, `host:markdown`,
`host:tolaria`, `host:mdbase` and `host:agent-skills` claim profiles (§1.4), for anyone choosing settings for a vault in one of these hosts, and for authors of
new profiles (§7).

Several people and agents can edit one note at the same time through a **collaborative document**
([Collaboration](pkf-0.18-collaboration.md)). A host sees only files: collaborative documents, their ids and their
history are never written into notes, and a host sees exactly the format. In 0.18 no host edits a collaborative
document through its own editor: binding Obsidian's editor to one is a research note (§2.5). A host's save of a live
note is a **whole-file input**: it reaches the document through [Replication](pkf-0.18-replication.md), is merged only
against a base Replication proves, and is otherwise kept as a proposal ([Collaboration §8](pkf-0.18-collaboration.md)).
MUST, SHOULD and MAY follow RFC 2119.

## 1. What a host profile is

### 1.1 Profiles, evidence and the claims they qualify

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
- **The profile.** Which claims it qualifies, what an implementation that names it must do, and the limits and
  evidence it must state. A host profile is **not a claim**: it qualifies claims of [Suite §4](pkf-0.18.md) and is
  written `host:<name>@<version>` in a claim record's `profiles` ([Conformance §2](pkf-0.18-conformance.md),
  [Conformance §6](pkf-0.18-conformance.md)), for example `files-write` with `host:obsidian@1.15.1`. The version is
  the measured host version, and is left out only for a profile resting on documented rows (`host:agent-skills`).

**A row holds only for the versions it was measured on.** An implementation MUST gate every write that depends on a
host behaviour on a measured row for the running host version, installer version and platform. A write that would
depend on a documented or staged row, or on a host version with no measured rows, is a proposal
([Operations §6](pkf-0.18-operations.md)) and is reported `host-unmeasured`. Reading, validation and export do not
depend on host rows. Every fixture that names a host version is rerun on each new version before an implementation
trusts it.

The format's **safe-to-edit-anywhere** guarantee ([Files · Safe to edit anywhere](pkf-0.18-files.md)) holds for every
host, profiled or not.

### 1.2 The fields

| Field | States |
|---|---|
| Version and evidence | The versions and platforms measured, the fixtures, and which rows are documented or staged |
| Bytes | What the host does to bytes it saves: line endings, final newline, BOM, encoding, whether it replaces the file or writes in place, scratch files |
| Header | How it finds and reads the header, compared with [Files §6](pkf-0.18-files.md) and Files App. H |
| Title | Where it takes a note's title from (file name, first heading, a property), and whether it renames files |
| Links | Its link forms and resolution, compared with `navigate` ([Files §9](pkf-0.18-files.md)); whether it rewrites links on rename |
| Properties | What its property editor rewrites (quoting, key order, list style, comments, numbers, empty values) and which keys it reserves |
| Type definitions | Whether it has types and contracts, where it keeps them, and how an implementation mirrors PKF type notes ([Types §3](pkf-0.18-types.md)) and contracts ([Contracts §2](pkf-0.18-contracts.md)) into them |
| Presentation | Which hints ([Types §8](pkf-0.18-types.md)) it reads, and its own presentation keys (`_` keys, [Files §5](pkf-0.18-files.md)) |
| Relations | Which link properties it treats as relations, and its inverse rules compared with [Types §5](pkf-0.18-types.md) |
| Templates and new notes | Its template syntax and where new notes go, compared with [Types §7](pkf-0.18-types.md) |
| Packages | Whether it has a native package layout (a folder with a main file), how [Records §6](pkf-0.18-records.md) recognises it, and whether PKF installs into the host (§6) |
| Views | Its saved queries and views (Obsidian's `.base`, Tolaria's saved views) compared with [Query §7](pkf-0.18-query.md) |
| Assets | Where it puts attachments and pasted media ([Files §10](pkf-0.18-files.md)) |
| Agent writes | How an agent writes through it, and its precondition compared with the raw-hash precondition ([Files §7](pkf-0.18-files.md), [Operations §5](pkf-0.18-operations.md)) |
| Live notes | How its saves of a live note arrive as whole-file inputs: in place or replacing, stale buffers, reloading after an external change, and what base evidence a bridge can give ([Collaboration §8](pkf-0.18-collaboration.md)); whether its editor could bind to a collaborative document ([Collaboration §3](pkf-0.18-collaboration.md)) |
| History, proposals and sync | Its history, review and sync behaviour, compared with [Operations §6](pkf-0.18-operations.md) and [Replication §8](pkf-0.18-replication.md) |
| Settings | The settings an implementation recommends |
| Divergences | Every difference from a PKF rule, with its consequence and fixture |
| Profile | Which claims it qualifies, what an implementation that names it must do, and the limits and evidence it states |

The `interop` module ([Core r18 §14](../engine/core-r18.md)) applies a profile's mirrors; the kit's runner runs its
fixtures ([Conformance §5](pkf-0.18-conformance.md)).

### 1.3 Profiles are not vault features

A host profile describes a host; a vault does not enable it. The manifest's `features`
([Files §4](pkf-0.18-files.md)) lists types, conventions, representations and native layouts ([Files §4](pkf-0.18-files.md)); a
host profile appears there only as a native layout: `agent-skills` (§6) is enabled **for recognition** by listing it
in `features`. 0.15 listed `obsidian@0.15` there; since
0.16 such an entry has no effect: a reader reads it as naming the Obsidian profile and reports it once as
`feature-unsupported` (Files §4). The settings a person
consented to and the mirrors an implementation generates are recorded by the engine ([Core r18 §14](../engine/core-r18.md))
and, for mirrors, by the generated files themselves (§5.5). Enabling `agent-skills` changes what [Records §6](pkf-0.18-records.md)
recognises as a bundle, never a file.

Mirrors are written only under `plainkeep/mirrors/<host>/`, with one exception: the mdbase profile's root
`mdbase.yaml`, written only with consent (§5.3). Files a person seeds once from the kit's templates (`AGENTS.md`,
`.gitattributes`, a CI workflow, §3) are the person's files, not mirrors: nothing regenerates them.

### 1.4 Claims and diagnostics

Host profiles are profiles of the claims of [Suite §4](pkf-0.18.md), not claims of their own:

| Profile | Of the claims | What it requires |
|---|---|---|
| `host:obsidian` | `files-write` | §2.14 |
| `host:git` | `files-write` | §3.12 |
| `host:markdown` | `files-write` | §4.1 |
| `host:tolaria` | `files-write` | §4.3 (documented only: the claim states that it rests on documented rows) |
| `host:mdbase` | `types`, and `contracts` where contracts are emitted | §5.7 |
| `host:agent-skills` | `records-read` (recognition); `records-write` where projection is claimed | §6.8 (documented only in 0.18) |

```yaml
claims:
  - claim: files-write
    profiles: ["host:obsidian@1.15.1", "host:git"]
    limits:
      - {id: host_platforms, value: "macOS desktop"}
  - claim: records-read
    profiles: ["host:agent-skills"]
    limits:
      - {id: host_evidence, value: documented}
```

Limits are `{id, value}` objects; each profile section (§§2.14, 3.12, 4.1, 4.3, 5.7, 6.8) names its own ids.

Claim records are [Conformance §6](pkf-0.18-conformance.md)'s. Effects as in the suite: **hold** stops dependent
structured writes or actions; **refuse** rejects the request; **report** informs.

| Code | Profile | Severity | Effect | Meaning |
|---|---|---|---|---|
| `host-unmeasured` | any | info | hold | A write depends on a host row that is documented or staged, or on a host version with no measured rows; it becomes a proposal (§1.1) |
| `base-link-stale` | obsidian | warning | report | A `.base` file still names a path that a rename changed; the repair is offered (§2.9) |
| `link-by-name-only` | obsidian | info | report | A Markdown link names a file by name only (`[x](Kitchen plan.md)` from another folder): Obsidian opens it, other tools do not; `target` does not resolve it; export makes it a real path (§2.8) |
| `git-bytes-converted` | git | warning | report | Git converts the bytes of a tracked path between the repository and the working tree (`core.autocrlf`, `text`, `eol`, `working-tree-encoding`, `ident`, or a `filter` other than `lfs`), so the working tree's raw hashes differ from the committed bytes (§3.2) |
| `git-empty-dir` | git | info | report | A directory in the working tree is empty, and Git cannot record it (§3.4) |
| `git-submodule` | git | warning | report | A path is a Git submodule: another repository, outside this vault's inventory (§3.4) |
| `conflict-markers` | git | warning | hold | A note contains a complete Git conflict block (`<<<<<<<` … `=======` … `>>>>>>>` at line starts); structured edits hold until a person resolves it (§3.10) |
| `git-change` | git | info | report | A file went missing because of a Git operation (`checkout`, `reset`, `pull`, `clean` …); it is shown for review and nothing is deleted ([Core r18 §5](../engine/core-r18.md)) |
| `mdbase-root-occupied` | mdbase | warning | refuse | A root `mdbase.yaml` exists whose bytes the implementation did not generate; it is not replaced (§5.3) |
| `mdbase-nested-root` | mdbase | warning | report | A folder below the root holds its own `mdbase.yaml`; mdbase tools stop there, so the notes below it are outside the mirror's collection (§5.3) |
| `mdbase-mirror-edited` | mdbase | info | hold | A mirror file's bytes differ from the bytes last generated; regeneration of that file holds and a type-change proposal is offered (§5.5) |
| `mdbase-id-field-off` | mdbase | info | report | `id_field` is left out of `mdbase.yaml` because the id namespace has collisions; details list them (§5.3) |
| `mdbase-unmapped` | mdbase | info | report | A PKF rule, path or binding cannot be expressed in the mirror (a kind-scoped starting status, an untranslatable glob, a path mdbase skips, a binding to a contract with no mdbase-compatible form); details name it (§§5.4, 5.6) |
| `skill-invalid` | agent-skills | info | report | A folder with a `SKILL.md` is not a valid Agent Skill; `details.reason` names the rule (§6.3). Its files stay ordinary files |
| `skill-field-invalid` | agent-skills | warning | report | An optional Agent Skills field (`license`, `compatibility`, `metadata`, `allowed-tools`) breaks the specification's rule; the skill is recognised, and projection to a target that validates the field holds (§6.3) |
| `skill-key-foreign` | agent-skills | error | refuse | A write would add a header key to a `SKILL.md` that the person did not write and the Agent Skills specification does not define (§6.3) |
| `skill-projection-incomplete` | agent-skills | warning | hold | A projection cannot include a member the skill may need: an undeclared dot file, a symbolic link, a file outside the bundle (§6.5) |
| `skill-dependency-unresolved` | agent-skills | warning | hold | A projection's dependency closure has a missing, unapproved or cyclic dependency (§6.5) |
| `skill-target-unsupported` | agent-skills | warning | report | A compiled skill uses a feature its target host does not support (§6.5); the preview names it and the approval covers the compiled bytes as shown |
| `skill-name-collision` | agent-skills | error | refuse | Two selected skills have one `name` in one target scope (§6.5) |
| `skill-install-stale` | agent-skills | warning | hold | An install approval no longer matches the compiled inventory, its dependency closure, the compiler or the target (§6.4) |
| `skill-install-divergent` | agent-skills | warning | hold | An installed copy differs from its deployment record's inventory: someone edited it. It is never overwritten (§6.6) |
| `skill-install-unrecognised` | agent-skills | warning | hold | The target already holds a folder with the skill's name and no deployment record. It is never overwritten (§6.6) |
| `skill-install-unverified` | agent-skills | warning | report | The read-back after an install differs from the compiled inventory; the deployment is recorded `unknown` (§6.6) |

An unfetched Git LFS pointer is [Inventory §7](pkf-0.18-inventory.md)'s `lfs-pointer`: under the `git` profile its
content is unavailable, writes to the path hold, and a transfer refuses it (§3.4).

Host-related codes owned by other parts: `fence-disputed`, `header-after-bom`, `header-lone-cr`, `duplicate-key`,
`number-not-portable`, `unsupported-value` ([Files §6](pkf-0.18-files.md)); `name-collision`, `name-unportable`,
`same-name` ([Files §8](pkf-0.18-files.md)); `ambiguous host-differs` and the other `target` results and
`spelling-differs` ([Files §9](pkf-0.18-files.md)), which the `git` profile relies on (§3.8); `external-unavailable`
([Files §10](pkf-0.18-files.md)); `id-contested` ([Records §4](pkf-0.18-records.md)); the transfer refusals
([Transfer §10](pkf-0.18-transfer.md)); `outside-edit-unbased` and the carrier codes
([Replication §9](pkf-0.18-replication.md)); `live-ineligible`, `live-bind-unsupported`, `live-document-unavailable`,
`outside-edit-merged`, `merge-coarse` and `header-merge-invalid` ([Collaboration §13](pkf-0.18-collaboration.md)).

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

**Live notes.** How Obsidian's saves of a live note reach the document, and the bridge's loaded-from digest, are
**staged** (§2.4, `vectors/hosts/obsidian/live-inputs/`). Binding Obsidian's editor to a collaborative document is
research (§2.5).

### 2.2 Settings: recommended, never forced

`init` changes no Obsidian setting by itself. It recommends, and applies only with the person's consent:

- **Automatically update internal links: on.** With it off, a rename moves the file at once and then waits for an
  answer to *Update links?* (*Always update*, *Just once*, *Do not update*); `FileManager.renameFile` did not return
  for as long as nobody answered (more than 4 minutes in the test) and every later rename queued behind it
  (`proto/review5/obsidian-linkfirst/`). So while it is off, a rename an implementation wants is a **proposal** the
  person carries out, never a call that could stall.
- **The link form matches the manifest's `links`** ([Files §9](pkf-0.18-files.md)):
  - `links: wikilink` (the default): **Use [[Wikilinks]]: on** and **New link format: shortest path when possible**,
    both Obsidian's defaults;
  - `links: markdown`: **Use [[Wikilinks]]: off** and **New link format: relative path to file**, so Obsidian writes
    real relative paths that GitHub and other tools open. With *shortest path* and Markdown links, Obsidian writes link
    paths by file name only (`[x](Kitchen plan.md)` from another folder), which Obsidian resolves and nothing else
    does (`link-by-name-only`). The bytes Obsidian writes for a relative Markdown link (percent escapes, angle
    brackets) are **staged**.
- **Templates** (core plugin) pointed at the vault's templates folder, and **Daily notes** (core plugin) configured
  for the journal type (its folder, the format `YYYY-MM-DD`, its template) when the `action` convention is enabled
  ([Conventions §3](pkf-0.18-conventions.md)).

Everything else stays Obsidian's default and the person's: the inline title (on), where new notes go, the
attachments folder.


### 2.3 The plugin is a bridge; nothing is hooked

The plainkeep plugin intercepts no Obsidian action and renames nothing ([Core r18 §14](../engine/core-r18.md)).
(0.10's prototype wrapped `WorkspaceLeaf.openLinkText` to create `kitchen-plan.md` at the link click; it worked, 10 of
10, and 0.11 no longer needs it.) A click on a link to a page not yet written makes `Kitchen plan.md` where Obsidian
puts new notes, and it stays so (`proto/review6/bridge/`). The plugin does three things: it is the write owner for
notes that have no open collaborative document ([Core r18 §5](../engine/core-r18.md)) and forwards plainkeep's edits
of a live note to its document owner (§2.4); it shows what only the engine knows (diagnostics, the attention queue,
proposals, which notes are live and who is in them); and it offers commands (*New record*, *Check vault*, *Activate
features*, actions on the current note, *Open in a live editor*). It binds no editor view to a collaborative document
(§2.5).

### 2.4 Writes while Obsidian is open

Who writes a note while Obsidian has the vault open depends on whether the note has an open collaborative document
([Collaboration §4](pkf-0.18-collaboration.md)):

| The note | Writer | Route |
|---|---|---|
| **Not live**: no open collaborative document, or ineligible (`live-ineligible`) | The bridge | The checked route below |
| **Live**: a collaborative document is open on it | Its document owner ([Collaboration §4](pkf-0.18-collaboration.md)) | Plainkeep changes the file only by publication ([Collaboration §7](pkf-0.18-collaboration.md)); the bridge never writes a live note and forwards plainkeep's edits of it to the owner. Every save Obsidian makes of the note (the person's typing, Properties, a Bases cell, any plugin) is a **whole-file input** ([Collaboration §8](pkf-0.18-collaboration.md)): the bridge reports it to Replication with the raw digest of the bytes the view last loaded (its **loaded-from digest**), which is base evidence; the document owner merges it against that base when Replication proves it, and otherwise it becomes a proposal |
| **Any note, with the plugin absent or disabled** | Obsidian alone | Obsidian's saves are external edits, read on the next scan; on a live note each is a whole-file input whose base Replication must prove from its own evidence, otherwise a proposal. Plainkeep's own writes become proposals while ownership is uncertain |

**The checked route.** The bridge owns plainkeep's file commits for every note that is not live while Obsidian has
the vault open. It checks the target and the byte precondition inside the host transaction
([Operations §5](pkf-0.18-operations.md), [Core r18 §§5, 14](../engine/core-r18.md)). An absent or unreachable bridge
leaves an edit as a proposal when ownership is uncertain. Obsidian owns the inbound link rewrites of a native rename;
the implementation checks the result after those writes.

The r11 unguarded `Vault.process` control moved unsaved typing to another paragraph in 10 of 10 trials on 1.15.1. Its
save-then-transform trial used an earlier precondition. [Core r18 §14](../engine/core-r18.md) and
[Page 27](../pages/27-review-response.md) give the checked route and its tests. Rebaseable narrow edits
([Operations §4](pkf-0.18-operations.md)) are what let an agent's property change land while Obsidian autosaves the
body of a note that is not live; their live-typing fixture is **staged**.

**A publication into an open view.** A publication of a live note is a file write that Obsidian sees as an external
change. How Obsidian reconciles it with unsaved typing in an open view of that note, and whether the bridge can record
the bytes each view loaded exactly (the loaded-from digest), are **staged**
(`vectors/hosts/obsidian/live-inputs/`). The rules above hold either way: a save of an older buffer is an input with
its own base, merged or proposed, never adopted as a replacement of the published text. Until the loaded-from digest
row is measured, the bridge supplies no base evidence (`host-unmeasured`) and Replication decides from its own. The
plugin SHOULD show that a note is live and offer *Open in a live editor*, so a person co-editing does so through a
`live-client` ([Collaboration §13](pkf-0.18-collaboration.md)).

### 2.5 Live joining (research note)

This section is **not normative**. Binding Obsidian's own editor to a collaborative document, so that a person in
Obsidian co-edits without leaving it, is research. Its findings and fixtures are kept so that the work can resume
once the probe of [Live 1 §7](../engine/live-1.md) has measured them; a binding that is made one day must meet
[Collaboration §3](pkf-0.18-collaboration.md) (qualification per editor, CR handling, BOM preservation, user-originated
transactions only, view identity) and be qualified like any other.

**What a binding would use** (read 10 Dec 2026; versions move, see [Live 1 §8](../engine/live-1.md)):

| Piece | What it is | Source |
|---|---|---|
| A repository in the plugin | An automerge-repo `Repo` with a WebSocket client network adapter and a storage adapter for the device's copies (IndexedDB in the browser adapter). `Repo.find(id)` loads a document locally or from the network and fails if it cannot | [automerge-repo](https://github.com/automerge/automerge-repo) README |
| The editor binding | `automergeSyncPlugin({handle, path})` from `@automerge/automerge-codemirror` (0.2.0, 21 Jul 2025, built on Automerge 3.0.0): a CodeMirror 6 extension that keeps the editor and the text at `path` in step. It expects automerge-repo 2.0's `DocHandle`; the editor's initial text must be the field's text | [automerge-codemirror](https://github.com/automerge/automerge-codemirror) README |
| Registering it in Obsidian | `Plugin.registerEditorExtension` registers a CodeMirror 6 extension; Obsidian's Markdown editor is CodeMirror 6 | Obsidian developer documentation: [registerEditorExtension](https://docs.obsidian.md/Reference/TypeScript+API/Plugin/registerEditorExtension), [Editor extensions](https://docs.obsidian.md/Plugins/Editor/Editor+extensions) |
| Line breaks in the editor | CodeMirror 6 splits lines at `\r\n`, `\r` and `\n` and joins them with `\n` unless `EditorState.lineSeparator` is set | [CodeMirror reference](https://codemirror.net/docs/ref/#state.EditorState^lineSeparator) |
| Telling typing from other changes | CodeMirror 6 transactions carry a `userEvent` annotation (`input.type`, `input.paste`, `delete.backward`, `undo`, …) and `Transaction.remote` for changes by another actor | [CodeMirror state reference](https://codemirror.net/docs/ref/#state.Transaction^userEvent) |

**Open questions the 0.17 design left unmeasured**, each of which a binding must answer:

1. **View reuse.** Obsidian reuses one editor view for another file; a binding that does not notice records the new
   file's text as the person's edit of the old note (Collaboration's view-identity rule).
2. **Reload after an external write.** Obsidian reloads a view whose file changed on disk; that reload must never be
   recorded as an edit. 0.17 unbound the view on every file write (`file-written`) until this could be told apart.
3. **Writers through the file versus the editor.** Properties, Bases cells, `processFrontMatter`, `Vault.modify`, a
   rename's link updater and sync plugins write the file; Templater, Linter on the editor and editor commands make
   editor transactions that carry no user event. Which route each takes on the measured versions is unknown.
4. **Obsidian's own saves of a bound view.** Obsidian saves an open view on its own schedule, including, possibly,
   after remote-only changes. 0.17 registered such saves as "bound saves" (known states) so that a carrier's copy was
   an echo. 0.18 removes known states: a binding's saves would be whole-file inputs with a loaded-from base, like any
   other save.
5. **CR and BOM.** A CodeMirror 6 document holds no CR unless `lineSeparator` is set; how Obsidian's editor treats a
   leading BOM is unmeasured.
6. **Carriers.** 0.17 allowed Obsidian Sync on a joined device only while no other joined device shared the Sync
   vault (`carrier-overlap`); with cross-member live replication cut, a joined device would be a participant of a
   hosted or node owner, and carried copies would reach the store as inputs.
7. **Mobile.** The mobile app has no durable flush, is suspended without notice, and its IndexedDB is not relied on
   to survive; a mobile binding is out of scope until measured.

**Research fixtures** (kept in `vectors/hosts/obsidian/research/live/`, not conformance): two-pane typing in a bound
view while an agent submits edits and a person types in the web app, with undo and redo; when Obsidian saves a bound
view; the route of each writer of item 3 and the reload of item 2; a BOM, CR and the editor info field that identifies
a view's file; a 2 MiB note; a merged header shown in Properties; a plugin disabled, updated and re-enabled while views
are bound; mobile on iPhone and Android.

### 2.6 How Obsidian reads headers

PKF's header rule is [Files §6](pkf-0.18-files.md) and Files App. H: the header opens on a first line that is exactly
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
property name has one datatype ([Types §4](pkf-0.18-types.md)). Reading agreed with PKF's value model on every
measured case: 273 values agree, 41 classified `unsupported-value` (Obsidian reads a nested list or map, an anchor,
alias or tag result, or infinity or NaN), 24 files where both read no properties, 0 disagreements; through
`parseYaml`, 1,849 agree, 72 unsupported, 1,213 both invalid, 0 disagreements.

### 2.7 What Obsidian writes

**Properties and Bases cells** changed only the edited value, 7 of 7 (`proto/review7/bridge/`): two Properties edits
and one Bases cell edit kept a quoted 20-digit number and the id text. A duplicate-key header showed no Properties and
stayed unchanged. These are host writes: an implementation keeps their bytes and invalidates any earlier byte
precondition ([Operations §5](pkf-0.18-operations.md)).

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
list's flow or block style and every untouched byte (Files App. H); an implementation never writes through
`processFrontMatter`. A Properties edit that turns a flow list into a block list is an external edit like any other.

**Numbers pass through JavaScript numbers.** `12345678901234567890` became `12345678901234567000` in a note the
person never opened; `9007199254740993` → `…992`; `1.0000000000000001` → `1`; `1e-400` → `0`. So PKF writers write
non-portable numbers as quoted text (`number-not-portable`, [Files §6](pkf-0.18-files.md)).

**How PKF's reference writer compares** (measured, both versions): 162 writable cases × 15 edits = 2,430 files read
back by Obsidian; 2,430 of 2,430 edited keys read exactly as intended, 2,756 of 2,756 untouched keys read as before,
every untouched header line, both fences and the body byte for byte (2,403 of 2,403 files, plus 27 whose last key was
deleted, read as no properties). Quoting made the same plain or quoted decision as Obsidian's `stringifyYaml` for
2,974 of 3,080 strings; the other 106 PKF quotes and Obsidian does not (tabs, U+2028, `...`, `---`, and YAML 1.1
words such as `yes`); there is no string Obsidian quotes and PKF leaves plain. Obsidian may remove YAML 1.1 courtesy
quotes on a later write; PKF still reads those words as text.

**Templates.** Native template insertion and the header merge are measured and specified in
[Types §7](pkf-0.18-types.md) (Obsidian 1.15.1, core plugins only, `proto/review6/library/`).

### 2.8 Names and links

**`navigate` is Obsidian's resolver** ([Files §9](pkf-0.18-files.md)), read from its code and checked against both
versions on every case: 225 resolved, 37 unresolved, 5 not a link, all equal to Obsidian. Link text is parsed as
Obsidian parses it: every one of 297 cases equal to Obsidian's own parse (`proto/review6/links/`).

- **Case** is matched with ECMAScript `toLowerCase`, not a full case fold: `Straße` matches `straße` but not
  `STRASSE`; the ﬁ ligature matches only itself; `İ` matches `i` + U+0307 and `ı` only itself; a final sigma is not
  final once `.md` is appended. The pinned table (`jscase.py`) differs from Python's Unicode 15 tables at 55 code
  points, all new in Unicode 16. Collisions on disk use a full fold ([Files §8](pkf-0.18-files.md)).
- **Ties.** Between equally ranked candidates Obsidian opens the one first in its internal file order, and that order
  is **not stable**: three fresh launches of one version on an identical vault gave three different orders, and
  deleting and re-creating a file moved it to the end within one session. No version pin can record it. `navigate`
  returns the candidates and `host-dependent`; `target` refuses (Files §9).
- **Aliases never resolve**: `[[Nick]]` for a note whose `aliases` has `Nick` is unresolved, in Obsidian too.
- **Agreement.** Round six measured 176 `target`-resolved cases with host agreement in both versions. The agreement
  check fired `ambiguous host-differs` on 2 of 297 cases, both Markdown links shadowed by Obsidian's name search:
  `[m](mdshadow.md)` from `md/` opens the root `mdshadow.md`.
- **Markdown links by name only** (`[x](Kitchen plan.md)` from another folder) are what Obsidian writes with Markdown
  links and *shortest path*: `navigate` finds them, `target` does not, and they are reported `link-by-name-only`;
  export makes them real paths ([Transfer §4](pkf-0.18-transfer.md)).
- **Names.** Obsidian lists an NFD name under its NFC spelling, so a check that reads names from Obsidian's file list
  misses it (`proto/review6/bridge/`). APFS treated all 16 probe pairs as one file, including `ß`/`ss`, `ﬁ`/`fi`,
  `İ`/`i̇` and two pairs new in Unicode 16.0; spaced and Unicode names (`Kitchen plan.md`, `Résumé ideas.md`,
  `メモ.md`) stayed stable through every Git checkout, clone and branch switch (`proto/review6/names/`). Obsidian's own
  collision suffix for a new note is ` 1`, ` 2`, … (`Weekly sync 1.md`), which PKF's generated names follow
  ([Files §8](pkf-0.18-files.md)).

### 2.9 Renames, canvases, drawings and Bases

- **A rename in Obsidian** rewrites links in note bodies, header properties, canvas file and text nodes and
  Excalidraw text elements, and does **not** rewrite `.base` files (12 of 12): an implementation reports the stale
  `.base` references (`base-link-stale`) and offers the repair. Canvas writes the canvas again about 500 ms after the
  rename. `Vault.rename` skips the link updater; `FileManager.renameFile` uses it and updated every link form in
  4–19 ms. An implementation waits until the new path appears in `resolvedLinks` and no file has been written for
  600 ms before checking the result (Core r18 §14).
- **Opening a canvas rewrites its bytes** (Obsidian's own indentation, no final newline), and moving a node reorders
  the file; unknown keys survive. So a canvas's raw hash changes on open; its content hash, over canonical JSON, does
  not ([Conventions §5](pkf-0.18-conventions.md)).
- **Excalidraw** rebuilds its text elements from `## Text Elements` when a drawing loads; an Excalidraw rename is
  complete when the scene reopens with the new link (5 of 5, Excalidraw 2.29.4).
- **Bases** reads file properties only, and compares a `datetime` with a zone as text (so type notes that need time
  ordering use `date`, or a UTC `datetime` with `Z`, [Types §4](pkf-0.18-types.md)). PKF does not evaluate the Bases
  dialect: a `.base` file and a ` ```base ` block are the host's views. An implementation that claims `query-1` MAY
  generate a Bases filter from a level-1 query ([Query §6](pkf-0.18-query.md)); which Bases features the generated
  filter may use is listed there.

### 2.10 Linter, Templater and other writers

Linter's default timestamp rule writes keys with spaces (`date created:`); they are ordinary properties. A Templater
template that carries its own header replaces properties when inserted; library templates are core-Templates files
and carry no id ([Types §7](pkf-0.18-types.md)). Properties, Bases cells, Linter, Templater, DataviewJS and other sync
plugins are external writers: a same-hash header can have different bytes; an implementation keeps those bytes and
invalidates any earlier byte precondition. A removed or duplicated `id`, a coerced value, a moved anchor or a changed
sealed section keeps the incoming bytes and raises a diagnostic naming the writer's rule; an id changed under a known
note (a Templater template carrying an id) becomes `id-contested` and a proposal to restore it
([Records §4](pkf-0.18-records.md)). DataviewJS and Templater scripts are host code. On a live note, every one of
these writes reaches the file through an Obsidian save, so it is a whole-file input (§2.4).

### 2.11 The `plainkeep/` folder and configuration clutter

Hiding `plainkeep/` from the file explorer is a reversible, CSS-only preference with a command to reveal it. Adding it
to Obsidian's *Excluded files*, done only with the person's consent, removes it from search and the graph and demotes
it in the quick switcher; **link suggestions, link resolution and backlinks are unchanged**.

Type notes and templates use the file names of [Types §§3, 7](pkf-0.18-types.md) (`<name>.type.md`,
`<Name> template.md`). A Base that selects notes by `type` can also select matching templates: filter them in the
Base or, with the person's consent, add the approved templates path to *Excluded files*. Links still resolve. The
earlier desktop fixture still offered excluded files in link suggestions; the round-six library fixture dropped
templates from Bases and kept the Templates command usable.

### 2.12 Plugins

| Plugin or feature | Setting or behaviour | Evidence |
|---|---|---|
| Core Templates | Use id-free templates and empty optional values for insertion into existing notes ([Types §7](pkf-0.18-types.md)) | Native insertion and merge measured in `proto/review6/library/`. The round-seven 1.14.4 insertion had no id and a null status (`proto/review7/bridge/`) |
| Templater | Remove ids from creation templates. Use body-only snippets when adding to an existing record. Executable templates act as host code | Templater 2.27.0 replaced a record id on insertion in the earlier desktop fixture (`proto/real/obsidian-mac/`) |
| Linter | Preserve ids, quoted scalars that need their quotes, anchors and frozen sections. Treat lint-on-save and bulk lint as competing edits | Linter 1.35.0 tests measured a typical profile and timestamp writes (`proto/real/obsidian-mac/`). Other rule combinations untested |
| Dataview | Filter configuration in the query. Handle absent or null stored status explicitly. Treat DataviewJS writes as external edits | Dataview 0.5.68 rendered 14 blocks with zero file writes (`proto/real/obsidian-mac/`) |
| Tasks | Repeating checkbox tasks belong to Tasks; the `action` convention owns repeating task notes ([Conventions §3](pkf-0.18-conventions.md)) | Compatibility rule. Live interaction untested |
| Daily notes and Periodic Notes | Set the folder and file name for each period and use templates with the matching `kind`. Use the ISO week-year convention ([Conventions §3](pkf-0.18-conventions.md)). Daily notes creates nothing while its folder is missing, so enabling the journal creates the folder | Core Daily notes measured in `proto/review6/library/`. Periodic Notes and longer periods untested |
| QuickAdd | Use id-free templates and quoted link values. Use a checked action for a durable reference. Macros that change a note are external writes | Compatibility rule. Untested |
| Omnisearch | Apply its own filters for configuration. Plainkeep searches its own index | Compatibility rule. Untested |
| Obsidian Git | Commit-only backup while plainkeep writes. Run pull, reset, checkout and merge outside those writes and use the name preflight for tree changes ([Files §8](pkf-0.18-files.md), §3.3). Never use `merge=union` on notes (§3.10). On a live note its commits catch whatever Obsidian last saved, which may be ahead of or behind the publication: prefer the Git bridge, which commits published states (§3.5); a pull into the folder that changes a live note is a whole-file input (§3.10) | Git on APFS measured in `proto/review6/names/`. The plugin integration is untested |
| Obsidian Sync | Carries files between Obsidian copies: a carrier ([Replication §8](pkf-0.18-replication.md)). What it delivers to a live note is a whole-file input; what it delivers elsewhere is reconciled by Replication | Compatibility rule. Untested |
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
| Saves an open view's text on its own schedule, whatever changed it | A live note's file is written only by publication | Each Obsidian save of a live note is a whole-file input, merged against a proven base or kept as a proposal ([Collaboration §8](pkf-0.18-collaboration.md)) | `vectors/hosts/obsidian/live-inputs/`, staged |

### 2.14 The profile

An implementation that claims the `host:obsidian` profile:

- computes `navigate` equal to Obsidian on every measured link vector, and reports ties as `host-dependent`;
- while Obsidian has the vault open, writes a note that is not live only through the bridge's checked route (§2.4) or
  makes the write a proposal; never through `processFrontMatter` or an unguarded `Vault.process`;
- never writes a live note's file itself: it forwards plainkeep's edits to the document owner, and reports each
  Obsidian save of a live note to Replication as a whole-file input, with the loaded-from digest once that row is
  measured (§2.4);
- binds no editor view to a collaborative document (§2.5);
- recommends the settings of §2.2 and changes none without consent;
- treats every Obsidian and plugin write as an external edit (§2.10), and on a live note as a whole-file input (§2.4);
- gates every host-dependent write on a measured row for the running app version, installer version and platform
  (`host-unmeasured` otherwise);
- states its limits: the measured versions and platforms (in 0.18: desktop macOS 1.14.4 and 1.15.1; iPhone 1.15.1 for
  segment publication only), and the staged rows it does not rely on (the fence matrix, list-style fixtures, the
  phone bridge, Windows, Linux and Android, and the live-input rows of §2.4).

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
  ([Suite §5](pkf-0.18.md)) at the person's request. They are the organisation's files from then on: no
  implementation regenerates them. `AGENTS.md` and `README.md` are notes under Files like any other `.md` file;
  dot folders (`.github/`, `.git/`) are never notes ([Files §3](pkf-0.18-files.md)).
- People edit in Obsidian (with the Git host as carrier or Obsidian Git as a committer), in any editor, or in the
  host's web editor (§3.9). Agents read `AGENTS.md`, use `pkf` for checked writes (Operations level 1) and propose
  changes as pull requests (§3.6). The CI check (§3.7) runs on every push and pull request.
- Wiki pages and procedures follow the `knowledge` convention with `owners` and freshness
  ([Conventions §2](pkf-0.18-conventions.md)). Who may merge is the Git host's permissions
  ([Suite §3](pkf-0.18.md)).
- The organisation can move up (plainkeep CLI, a node, the hosted service) and back down without loss
  ([Transfer §3](pkf-0.18-transfer.md)); a take-out from the hosted service is a folder it can commit to this
  repository again.

### 3.2 Byte fidelity

PKF's raw hash, byte precondition and tree hash are over the bytes in the working tree
([Files §7](pkf-0.18-files.md), [Inventory §3](pkf-0.18-inventory.md)). Git can change those bytes between the
repository and the working tree, differently on each clone:

- `core.autocrlf=true` (common on Windows) or `input`, or a `text`/`eol` attribute, converts line endings on checkout
  or commit, so a CRLF note becomes LF in the repository or the reverse, and two clones hash the same note
  differently;
- a `working-tree-encoding` attribute re-encodes the file; `ident` expands `$Id$`; a `filter` other than Git LFS runs
  arbitrary clean and smudge programs.

Rules:

- A repository used under the `host:git` profile SHOULD contain a root `.gitattributes` with the line `* -text`. Unsetting `text`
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
  A collision is reported and never renamed ([Files §8](pkf-0.18-files.md), `name-collision`), and nothing is
  deleted because one of the two disappeared from a case-insensitive checkout. **In a Git checkout the check also
  reads the Git index, the tree being left and the destination tree**: on the folder alone it never sees the pair,
  because the disk already merged it. A source case collision deleted the other branch's note in the APFS experiment
  (`proto/review6/names/`). Because the CI check (§3.7) runs on Linux, it catches a pull request that introduces a
  pair before a Mac or Windows clone receives it.
- **Branch switches, pulls, resets and merges are carrier events**: an implementation runs the name preflight on the
  index, the source tree and the destination tree before any of them, waits while `index.lock` exists, and never
  treats a path missing after a Git operation as a deletion ([Core r18 §5](../engine/core-r18.md)).
- **Unicode.** Names are read from the file system as stored ([Files §3](pkf-0.18-files.md)). Git on macOS converts
  NFD names to NFC in the index when `core.precomposeUnicode` is on; how a repository with NFD names made on Linux
  checks out on macOS is **staged**.

### 3.4 What Git cannot hold

| Entry | What Git does | Rule |
|---|---|---|
| Empty directory | Not recorded; a fresh clone lacks it | `git-empty-dir` (info). A transfer from a clone carries the directories Git has. A directory that must survive holds a file; `.gitkeep` is a dot file and never a note |
| Execute bit | Recorded as mode `100755`; ignored when `core.fileMode=false` | Mode evidence for `pkf-tree/2` comes from the Git index or tree (`git ls-files -s`), not the file system, when `core.fileMode=false` ([Inventory §3](pkf-0.18-inventory.md)) |
| Symbolic link | Recorded as mode `120000` | Refused by Storage ([Transfer §10](pkf-0.18-transfer.md)); discovery never follows it ([Files §3](pkf-0.18-files.md)) |
| Submodule | A gitlink (`160000`) and a directory holding another repository | Outside the vault's inventory; `git-submodule` (warning). A whole-vault transfer lists it as excluded |
| Git LFS file without its content | A small pointer file (`version https://git-lfs.github.com/spec/v1`, `oid sha256:<hex>`, `size <n>`) at the path | **Unavailable**, like a cloud placeholder: `lfs-pointer` (warning, hold). Its raw hash is not the content's; writes to the path hold; a transfer refuses it until the content is fetched ([Transfer §10](pkf-0.18-transfer.md)). The pointer's `oid` is the content's SHA-256, so a `file_sha256` can be compared without fetching ([Conventions §5](pkf-0.18-conventions.md)) |
| Large originals | Bloat the repository | Keep them in a declared external root ([Files §10](pkf-0.18-files.md)) or in LFS |

Pointer recognition: a file is an LFS pointer when its path has the `filter=lfs` attribute and its bytes match the
LFS pointer grammar (at most 1024 bytes; first line exactly `version https://git-lfs.github.com/spec/v1`; an
`oid sha256:` line with 64 lowercase hex digits; a `size` line). Measured behaviour of LFS clones is **staged**.

### 3.5 Commits as provenance

A commit records who changed what and when; PKF reads it as **provenance, not authority**.

- An agent or program that commits for a run adds the trailers `PKF-Run: <run id>`, `PKF-Actor: <actor>` (an actor
  of [Records §10](pkf-0.18-records.md), such as `agent:claude`) and, for each Operations step the commit contains,
  `PKF-Step: <step reference>` (the step's durable reference `pkf-step:…`, [Operations §7](pkf-0.18-operations.md);
  a bare request id is not unique across principals). The
  commit's author and committer are the Git host's identities. Neither is authenticated unless the commit is signed
  and the signature verified.
- **The Git bridge commits published states** ([Core r18 §14](../engine/core-r18.md)). A live note enters a commit
  only with bytes a publication wrote ([Collaboration §7](pkf-0.18-collaboration.md)), never with unpublished text;
  every open document publishes before the bridge pins (trigger `pin`). Between the parent commit and the new one, each
  live path's publications form one chain (one owner, one `seq`), so attribution is exact: the commit carries one
  `PKF-Actor` trailer for **each actor listed in those publication records' `actors`**, one `PKF-Step` trailer for
  each step reference in those records' `actors`, and one `PKF-Run` trailer for each run those steps belong to. Each
  kind is listed without duplicates, sorted by the UTF-8 bytes of its value, in the order `PKF-Run`, `PKF-Step`,
  `PKF-Actor`. Changes from whole-file inputs have no PKF actor (Collaboration attributes them to `outside:<source>`):
  the commit message lists their sources as observed and adds no trailer for them. Paths that are not live keep the
  receipt-chain rule of [Replication §8](pkf-0.18-replication.md).

  ```
  Update Roof and Kitchen plan

  Observed outside changes: git (Projects/Roof.md)

  PKF-Run: run-8z2k
  PKF-Step: pkf-step:3f9a0c5d81e24b7a9c06d2f1e8b4a271
  PKF-Actor: agent:claude-fable-5.2
  PKF-Actor: human:tamas
  ```
- A commit made from a pinned capture by a node that keeps history under another carrier says "observed on
  <member> at <pin>", attributes a run only where its receipt matches the captured bytes, and carries unavailable files
  forward ([Replication §8](pkf-0.18-replication.md), [Core r18 §11](../engine/core-r18.md)).
- The receipt of a checked write ([Operations §6](pkf-0.18-operations.md)) names the commit that contains it when the
  writer commits.

### 3.6 Branches and pull requests as proposals

A proposal ([Operations §6](pkf-0.18-operations.md)) MAY be carried as a branch and a pull request. Operations §6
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
([Core r18 §11](../engine/core-r18.md)) MAY also open it as a pull request, and records the pull request's address in
the proposal file. At A0–A1 the pull request alone is the proposal. A merge is acceptance only of the reviewed
commits: a push to the branch after review needs a new review, as the Git host's rules decide. This mapping is
specified and **staged**.

A **branch proposal on a live note** ([Collaboration §9](pkf-0.18-collaboration.md)) MAY also be opened as a pull
request: the bridge commits the branch's text at its proposed heads on `pkf/proposal/<uid>`, from a base commit that
holds a published state of the note. When the pull request is merged, the merge arrives inbound as a whole-file input
whose base, the parent's blob, is that publication: a base Replication proves (§3.10). It merges three-way against the
current text and is not stale because the note changed in the meantime. Merging the pull request is the acceptance;
the live branch is closed when the input is applied. **Staged.**

### 3.7 The CI check

The kit's CI workflow ([Suite §5](pkf-0.18.md)) runs `pkf lint` on every push and pull request, and MAY run it on a
schedule (for `freshness-due`, [Conventions §2](pkf-0.18-conventions.md)). `pkf lint`:

- reads the tree under [Files](pkf-0.18-files.md), and under [Types](pkf-0.18-types.md) and the claimed conventions
  when the manifest enables them;
- checks the repository rules of this profile: `.gitattributes` and `git-bytes-converted` (§3.2), name collisions over
  the index and tree (§3.3), `spelling-differs` (Files §9, §3.8), `lfs-pointer` and `git-submodule` (§3.4), `conflict-markers`
  (§3.10);
- on a pull request, checks the preconditions of a `pkf-proposal` block (§3.6);
- prints the result envelope ([Operations §10](pkf-0.18-operations.md)) as JSON and a summary for people;
- **fails** (exit status 1) when an `error`-severity diagnostic is present, or when the change introduces a diagnostic
  with effect `hold` or `refuse` on a path it touches; a plan is judged by what it introduces, so faults already in
  the vault never fail a change that does not touch them; exits 2 when it cannot read the vault (an unsupported
  `format`, [Files §4](pkf-0.18-files.md)); otherwise 0.

The kit's runner (`pkf-run`) tests implementations, not vaults: a repository that ships its own script runs the runner
against it to back that script's claim (A1).

### 3.8 Rendering on GitHub

| Item | On GitHub | Rule |
|---|---|---|
| `[[wikilinks]]` | Shown as literal text | A vault read on GitHub sets `links: markdown` ([Files §9](pkf-0.18-files.md)); writers use relative Markdown links with percent-escaped paths. An edited link keeps the form it had |
| Relative Markdown links | Open the file; paths are case-sensitive | A link whose spelling differs in case from the stored path is `spelling-differs` ([Files §9](pkf-0.18-files.md)) |
| Heading fragments | GitHub anchors are generated slugs (lower case, hyphens); Obsidian resolves `#Heading%20text` by heading text | The link opens the file on GitHub but may not scroll to the section. Citations keep Obsidian's fragment ([Conventions §2](pkf-0.18-conventions.md)). **Staged** |
| Block anchors ` ^id` | Shown as text | Harmless; they stay |
| Embeds `![[x]]` | Literal text | Use `![alt](path)` for images in `links: markdown` vaults |
| The YAML header | Shown as a table above the note | Flat values render; **staged** |
| `README.md` | Shown when the folder is opened | May be the home hub ([Conventions §2](pkf-0.18-conventions.md)) |

### 3.9 The host's web editor

GitHub's web editor (and github.dev) commits what is in the browser. What it does to bytes is **unmeasured**; until
the fixture runs, every row is **staged**, and an implementation treats a web-editor commit as an external edit
([Operations §5](pkf-0.18-operations.md)): line endings of a CRLF note; whether a final newline is added or removed;
whether a BOM is kept; trailing whitespace; NFC or NFD of a new file's name; a new file's name with characters that
are not portable ([Files §8](pkf-0.18-files.md)); an edit to a note whose header is `fence-disputed`. The fixture
commits each case through the web editor and compares the blob with the expected bytes.

### 3.10 Git as carrier, Git as history, and device state

- **Git as carrier**: every copy is a clone; pulls, merges and checkouts deliver changes. This is a carrier of
  [Replication §8](pkf-0.18-replication.md), with the rules of §3.3. A Git merge policy must preserve conflicts that
  need a person's review. A note with a complete conflict block (`<<<<<<<`, `=======`, `>>>>>>>` at line starts, in
  that order) is `conflict-markers`, and structured edits to it hold until a person resolves it.
- **A pull that changes a live note is a whole-file input.** A pull, merge, checkout or reset that changes a note
  with an open collaborative document is not a replacement of the note: Replication reconciles it, with the commit's
  parent blob as base evidence ([Replication §4](pkf-0.18-replication.md)), and the document owner merges it against
  the current text when the base is proven, or keeps it as a proposal ([Collaboration §8](pkf-0.18-collaboration.md),
  `outside-edit-merged` or `outside-edit-unbased`). The Git bridge's inbound commits have proven bases: their parent's
  blob is a publication, because the bridge commits published states (§3.5). A note with no open document follows
  Replication's rule: a change whose base equals the vault's current raw hash applies, any other is reconciled or
  becomes a proposal.
- **Git as history** under another carrier (iCloud, Obsidian Sync, Syncthing) is not a carrier: the repository keeps
  its Git directory outside the carried folder, only records, never checks out, resets, pulls or merges into the
  carried folder, and commits from pinned captures ([Replication §8](pkf-0.18-replication.md), Core r18 §11). A `.git` folder
  inside a folder that iCloud or a sync service carries is not supported: the carrier would move a lock and an object
  store that only Git may write. Pushing history is egress and is checked against the engine's policy
  ([Core r18 §6](../engine/core-r18.md)).
- **Device state** never lives in the working tree: it lives in the per-worktree Git directory
  (`<git-dir>/plainkeep/`) or outside the vault, because `git clean -x` and `-X` delete ignored files without any sign;
  a `.gitignore` entry alone is not enough. Context ids are per branch in the repository's config
  ([Core r18 §3](../engine/core-r18.md)).

### 3.11 Divergences

| Git or GitHub does | PKF does | Consequence |
|---|---|---|
| Does not record empty directories | Storage carries them | A clone's tree hash lacks them: `git-empty-dir` |
| May convert bytes on checkout | Hashes working-tree bytes | `git-bytes-converted`; recommend `* -text` |
| Renders wikilinks as text, anchors as slugs | Both link forms valid | `links: markdown`; heading fragments may not scroll |
| Case-sensitive paths on the server, case-insensitive on clones | Collision key over index and trees | `name-collision`, `spelling-differs` |
| Commit identities are unauthenticated | Actors are provenance | Trailers name actors; authority is the host's permissions |

### 3.12 The profile

An implementation that claims the `host:git` profile:

- reads a working tree and the Git index without changing either, and never writes while `index.lock` exists;
- runs the name preflight before every tree-changing Git operation it performs, and reports the codes of §1.4;
- takes mode evidence from Git when `core.fileMode=false`, and treats LFS pointers as unavailable;
- carries proposals as branches and pull requests as in §3.6 when it opens pull requests;
- adds the trailers of §3.5 to the commits it makes for a run, and commits only published states of live notes;
- hands a pull that changes a live note to Replication as a whole-file input (§3.10);
- provides or runs the CI check of §3.7;
- states its limits (for example `no LFS`, `no submodules`, the platforms of its clones).


## 4. `markdown` and `tolaria`

### 4.1 `markdown`: any editor without a plugin

The `markdown` profile covers every editor used on a vault with no PKF plugin: VS Code and its family, iA Writer,
Typora, vim, Zettlr, GitHub's web editor (§3.9) and others.

**What holds.** Every rule of [Files](pkf-0.18-files.md): any edit is read on the next scan; unknown keys, `_` keys
and bytes an editor does not touch stay as they are; the safe-to-edit-anywhere guarantee holds (Files · Safe to edit anywhere); a note
never depends on plainkeep to be read. A person can follow Essentials and the conventions by hand. An agent can make
level-1 checked writes with the kit's `pkf` script ([Operations §2](pkf-0.18-operations.md)). While a note has an
open collaborative document, every save of it is a **whole-file input**: merged against the current text when
Replication proves its base, otherwise kept as a proposal ([Collaboration §8](pkf-0.18-collaboration.md),
`outside-edit-merged` or `outside-edit-unbased`).

**What does not hold.**

- **No write owner.** Nothing tells an implementation whether the editor holds unsaved text. A level-1 writer MUST
  refuse when the owner check is unknown and a host may be editing, unless the person runs it
  ([Operations §2](pkf-0.18-operations.md)); a level-2 writer makes such a write a proposal.
- **No link agreement.** The editor's link resolution is not measured, so `navigate` describes Obsidian, not this
  editor. Many editors show wikilinks as plain text. Relations written as explicit paths (Files §9) work everywhere.
- **No template behaviour, no property editor rules.** An editor's own templates and property panels are external
  writers.
- **Saves are not atomic for readers** (Files · Safe to edit anywhere): in-place savers truncate then write, replacing savers leave the
  file absent for a moment, and scratch files appear beside notes. An external edit is taken in only after two equal
  observations of the file's bytes, and never from a scratch file.
- **No live join.** No editor in this profile binds to a collaborative document. Edits made meanwhile by
  participants reach the editor only when a publication writes the file. An editor that then saves its old buffer
  over that file without reloading saves text whose base is an earlier publication: with no bridge to say so, its base
  is uncertain, and the save is kept as a proposal, never merged and never adopted, so the newer text survives
  ([Collaboration §8](pkf-0.18-collaboration.md)).

An implementation that claims the `host:markdown` profile keeps every byte an editor wrote, never acts on an empty or missing file
while that observation is stale, treats every editor save as an external edit (a whole-file input on a live note), and applies the level-1 owner rule above.

### 4.2 Editors measured or documented

| Editor | How it fits |
|---|---|
| Typora 1.10.9 (run, `proto/real/gui-editors/`) | Keeps every byte outside the edited block (line endings, a missing final newline, trailing spaces, quotes, header formatting, link style) and keeps extended attributes; rewrites a lone-CR file to LF without its final line break. Saves by replacing the file, with a transient `name~.md` holding the **old** bytes for about 20 ms; autosaves when it loses focus. **Overwrites an external change made less than about a second before its save without asking**; later, it asks to reload, and its *Revert* answer can move the typed text into macOS Versions, outside the folder. On a live note the overwrite is a save with an uncertain base, kept as a proposal (§4.1). Wikilinks are plain text |
| Cursor 3.24, VS Code family (Cursor run; VS Code not installed) | Keeps bytes and extended attributes and saves in place (the file is empty for under a millisecond); converts lone-CR files to CRLF. Refuses to save over any external change since its last read ("the content of the file is newer"); *Overwrite* drops the external change |
| vim (Apple vim 9.1, run, `proto/real/git-vim/`) | Writes in place under every `backupcopy` setting, keeps `.name.md.swp` beside the file, and drops extended attributes on every save (29 of 29) |
| VS Code with Foam (not run) | A good Files editor: wiki, section and block links. Its own ambiguity rules can pick a different file, and generated link definitions must not override PKF identity |
| iA Writer, Zettlr (not run) | Compatible Markdown and headers; their link-style options change bytes, which the engine re-reads |
| GitHub web editor, github.dev | §3.9 (staged) |
| Logseq, Bear, Ulysses (not run) | **Conversions with a receipt**, not hosts |
| MkDocs, Quartz | **Publish targets** of an export ([Transfer §4](pkf-0.18-transfer.md)), with links checked for case (`spelling-differs`) |
| Craft, Notion, Anytype (not run) | Their documents live in the app's own database, not in files: **conversions with a receipt** in both directions, never a host |

### 4.3 `tolaria`

Tolaria (refactoringhq/tolaria, AGPL-3.0) opens any folder of Markdown files as a vault, with optional Git. This
profile is **documented, not run**: its rows come from Tolaria's concept pages read on 4 Dec 2026, and a fixture run
on a real install must confirm each before the plugin or `interop` relies on it. Every write that depends on a row
below is a proposal (`host-unmeasured`). Tolaria does not edit collaborative documents: on a live note its saves, its agents' writes and its
Git pulls are whole-file inputs ([Collaboration §8](pkf-0.18-collaboration.md)).

| Field | Tolaria (documented) | What an implementation does |
|---|---|---|
| Title | The first `# ` heading; the file name is separate. It can rename a new untitled note's file from its first heading, and has a manual rename-to-title action | Library templates write `# {{title}}`, so heading and file name agree at creation ([Types §7](pkf-0.18-types.md)). A Tolaria rename is a host rename. Recommend leaving auto-rename on only for untitled notes |
| Links | Wikilinks resolve by file name or title | Compare with `navigate` in the fixture run. Until Tolaria opens the path form at the same note (the host agreement check of [Files §9](pkf-0.18-files.md)), a write that depends on what Tolaria opens is held |
| Type definitions | Notes with `type: Type`, anywhere in the vault, named by their first heading; a value on a property is a default for new notes; a `template` key | `interop` MAY mirror each active type note as a Tolaria type note at `plainkeep/mirrors/tolaria/<name>.tolaria.md`: a configuration path ([Files §3](pkf-0.18-files.md)), outside record targeting and never a person's note. The dotted suffix keeps a bare `[[<name>]]` from ever reaching it. The mirror is keyed by the type `name`, and its heading is exactly `name`, the value records carry in `type`. `label` goes to `_sidebar_label`, and `icon`, `color`, `order`, `defaults` and the template to Tolaria's keys. Mirrors are created with no-replace, regenerated only while their bytes equal the last generated bytes, and otherwise offered as a diff ([Core r18 §14](../engine/core-r18.md)). **Off until the profile is measured** |
| Type values | `type:` names the type; capitalised by convention (`type: Project`) | A record's `type` is the type `name`, compared exactly. Whether Tolaria binds `type: project` to a type note headed `project` is the profile's first fixture; until it passes, the mirror is preview-only |
| Presentation | `_icon`, `_color`, `_order`, `_sidebar_label`, `_width`, `_pinned_properties`, `_list_properties_display`, `_display` | Preserved as host keys ([Files §5](pkf-0.18-files.md)). The mirror fills the type note's keys from the type's hints |
| Relations | Any wikilink-valued key is a relation; built-in inverses for `belongs_to`/`has` and `related_to` | PKF relations appear as relations. Declared inverses ([Types §5](pkf-0.18-types.md)) are not shown by Tolaria; its backlinks cover them |
| Inbox | A workflow over unorganised notes, not a folder (criterion not documented) | No conflict |
| Assets | Pasted web images go to `attachments/` | Ordinary assets ([Files §10](pkf-0.18-files.md)) |
| Agent writes | An MCP server with `update_note` (whole note, optional modification-time guard) and append | A modification time is weaker than the raw-hash precondition. Writes from Tolaria's agents are external edits: an implementation re-reads them; on a live note they are whole-file inputs |
| History and sync | Built-in Git client: commit, pull, push, conflict resolution; a vault may be a subfolder of a repository | Git as carrier or as history (§3.10). With a carrier other than Git, do not also use Tolaria's pull and push in the carried folder. A pull that changes a live note is a whole-file input (§3.10); its commits may catch a state that was never published, so prefer the Git bridge for history |


## 5. `mdbase`

[mdbase](https://mdbase.dev) 0.3.0 ("Typed Markdown Collections"; the first stable release, 15 Nov 2026, with data
contracts in its chapter 05A, [specification](https://mdbase.dev/spec/) read 13 Dec 2026) defines how tools read, validate, query and write a
folder of Markdown records with types. A folder is an mdbase collection when it has an `mdbase.yaml` at its root. This
profile lets a generic mdbase tool read and validate a PKF vault **without changing PKF's notes or type notes**: an
implementation generates a **mirror**, the mdbase configuration and type files derived from PKF's type notes
([Types §3](pkf-0.18-types.md)). PKF remains the authority; the mirror is rebuildable output, like every mirror of
[Core r18 §14](../engine/core-r18.md); Core builds the mdbase mirror as [Core r18 §10](../engine/core-r18.md) describes.

### 5.1 When, and what it covers

- The profile is specified since 0.16 and built **after M2** (it needs types, [Core r18 §18](../engine/core-r18.md)). No
  mdbase implementation has been run against a PKF vault: every row of this section is **staged**.
- It targets mdbase spec version exactly `"0.3.0"`. A v0.3 tool rejects v0.2 and v0.4 collections, so a new mdbase
  minor version is a new profile version, measured before it is generated.
- The mirror is opt-in. Enabling it is a preview ([Operations §3](pkf-0.18-operations.md)) that lists every file it
  writes, the root `mdbase.yaml` among them, and the existing files that block it (§5.3).

### 5.2 The generated files

| Path | What | Written |
|---|---|---|
| `mdbase.yaml` | The collection configuration (§5.3) | At the vault root, only with consent: the **one root file outside `plainkeep/` that an implementation generates** |
| `plainkeep/mirrors/mdbase/types/<name>.mdbase.md` | One mdbase type file per active PKF type (§5.4) | Generated |
| `plainkeep/mirrors/mdbase/contracts/<id>/<version>.md` | One mdbase contract file (`kind: mdbase.contract`) per PKF contract that [Contracts §9](pkf-0.18-contracts.md) marks mdbase-compatible and that an active type binds | Generated; the folder is created only when it has content. The file's content is Contracts §9's emission; this profile places it and keeps it in step (§5.5) |

No `mdbase.lock.yaml` is written (PKF's lock is [Contracts §7](pkf-0.18-contracts.md); mdbase's managed type packs are
not adopted). A native mdbase contract the vault already holds is used, not mirrored, as Contracts §9 says. mdbase tools keep derived state in `.mdbase/`, a dot folder that PKF never reads as content. The `.mdbase.md`
suffix keeps a bare `[[<name>]]` from reaching a mirror file in Obsidian.

### 5.3 `mdbase.yaml`

The generated configuration, for a vault whose manifest has `timezone: Europe/Budapest`, templates in `templates/`,
an `ignore` glob `Archive/Old export/**`, one bundle at `Agents/Skills/summarize/` (main `SKILL.md`, member note
`Agents/Skills/summarize/notes.md`), and whose `plainkeep/` holds `vault.md`, `types/`, `proposals/` and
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
    - "Agents/Skills/summarize/notes.md"
```

Key by key:

| Key | Value | Why |
|---|---|---|
| `spec_version` | `"0.3.0"` | §5.1 |
| `settings.timezone` | The manifest's `timezone`; omitted when the manifest has none | mdbase needs a durable IANA zone; it reports `timezone_required` without one |
| `settings.types_folder` | `plainkeep/mirrors/mdbase/types` | Keeps every generated file under `plainkeep/` |
| `settings.contracts_folder` | `plainkeep/mirrors/mdbase/contracts` | Set explicitly so mdbase's default `_contracts` does not reserve a root folder name a person may use |
| `settings.record_extensions` | `[md]` | `.base` files stay the host's ([Query §1](pkf-0.18-query.md)); `.canvas` is an asset ([Files §10](pkf-0.18-files.md)) |
| `settings.validation` | `warn` | Validity is reported, never a reason to refuse an external edit |
| `settings.explicit_type_keys` | `[type]` | Only the `type` property selects a type; mdbase's default `[type, types]` would let a `types` property select one |
| `settings.id_field` | `id`, **only when the id namespace has no collisions** (below) | mdbase then resolves a simple wikilink by id before file name |
| `settings.exclude` | Below | Keeps configuration, templates, ignored paths and bundle members out of the record set |

**`id_field: id` is written only when all of these hold**, and is otherwise left out and reported
`mdbase-id-field-off`: the vault's PKF identity is active ([Files §4](pkf-0.18-files.md)); no id is contested
([Records §4](pkf-0.18-records.md)); and no note's file name without `.md` equals any active id (mdbase tries an id before
a file name, so such a note would be shadowed). When a collision appears later, the next regeneration drops the key.

**`exclude`** lists, in this order, with mdbase's glob grammar (case-sensitive, `**` only as a whole component):

1. `plainkeep/*.md`, and `plainkeep/<child>/**` for each child folder of `plainkeep/` other than `mirrors`, and
   `plainkeep/mirrors/<host>/**` for each host folder other than `mdbase` (the types and contracts folders are skipped
   by mdbase itself). Not `plainkeep/**`: mdbase 0.3.0 does not say whether `exclude` also hides the types folder,
   and the profile does not depend on the answer;
2. the manifest's templates folder, `<templates>/**`;
3. each `ignore` glob of the manifest ([Files §4](pkf-0.18-files.md)) that mdbase's grammar can express; one it cannot
   is reported `mdbase-unmapped`;
4. for each recognised bundle ([Records §6](pkf-0.18-records.md)), Agent Skills included (§6), each member note's path, and `<member dir>/**` for each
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
| `version` | The type's version ([Types §9](pkf-0.18-types.md)) | Written when the type declares a version that is a positive integer, as mdbase's type `version` must be; otherwise left out (mdbase says SHOULD) |
| `match` | — | **Never written.** A folder never decides a type; records select their type by `type` alone |
| `schema` | The JSON Schema projection of [Types §6](pkf-0.18-types.md) | Embedded unchanged as `value` (it has `additionalProperties: true`, since unknown keys are valid in PKF). Its `x-pkf-*` members are annotations to an mdbase validator. The projection is a validator hint, not the authority; PKF numbers are exact decimals |
| `collection.links` | Each `link(t)` property as `<p>`, each `links(t)` as `<p>[]` | `target_type: t` when the vault has type `t`; no `target_type` for `link(any)` or an absent type. `validate_exists: true` (a typed relation must have one target). `file` properties are not listed: they point at assets, which are not mdbase records |
| `collection.read_defaults` | The type's first status | `status: <first status>` only when the type has statuses and the first applicable status is the same for every kind. Otherwise left out and reported `mdbase-unmapped` |
| `collection.unique` | Each `unique` property ([Types §8](pkf-0.18-types.md)) | `{field: <p>, scope: type, enforce: report}` |
| `collection.display` | The type's `icon` | `icon` only. PKF's `color`, `label`, `order` and `display` have no mdbase counterpart |
| `collection.path` | — | Not written. mdbase placeholders name header fields; PKF's `{title}` is the title the person typed, and its collision suffix is ` 1`, not ` (2)`. An mdbase tool creating a record supplies a path |
| `lifecycle` | — | Not written: no value is managed on every update |
| `implements` | The type's bindings ([Contracts §3](pkf-0.18-contracts.md)) | One entry per binding to a contract that Contracts §9 marks mdbase-compatible: `contract` (the mdbase id), `version` (the exact contract version), `fields` (the binding's field map, contract field to record field) and `binding` (the binding data the contract's binding schema validates), in Contracts §9's form. A binding to a contract with no mdbase-compatible form is `mdbase-unmapped` and left out. mdbase maps fields directly and never transforms values, so a binding that transforms values is never emitted |
| `x-plainkeep` | The type note's path | `source`, so a person reading the mirror finds the authority |

The body copies the type note's `## Meaning` and `## Not this` sections, byte for byte, under a heading with the
type's name.

**Generated bytes.** Mirror files hold nested maps, which are outside PKF's value model
([Files §6](pkf-0.18-files.md)): PKF reads them as configuration with `unsupported-value` entries and never makes a
narrow write to them; they are only ever generated whole. Their bytes follow the layout of the examples above: exact
`---` fences around a type file's header; block maps with two-space indentation; keys in the order of the tables in
§§5.3–5.4, and the members of `schema.value` in the order of RFC 8785 canonical JSON (keys sorted by UTF-16 code
units, as [Types §6](pkf-0.18-types.md) serialises the projection); flow style for the
lists `record_extensions`, `explicit_type_keys`, `required` and the projection's `enum` lists, block style for every
other list; double quotes only where YAML 1.2 requires them; LF line endings; exactly one final newline. Two
implementations therefore generate identical mirrors from identical type notes, which is what lets each recognise the
other's output (§5.5).

### 5.5 Keeping the mirror in step

- The implementation keeps the bytes it last generated for each mirror file ([Core r18 §10](../engine/core-r18.md)).
  It regenerates a file **only while the file still has those bytes**, through a checked write with the raw-hash
  precondition; a missing mirror file is regenerated with no-replace.
- **The mirror is generated from published states.** Its inputs are the published bytes of the type notes, the
  contracts, the bindings and the manifest: a type note edited in a collaborative document changes the mirror only
  after it is published ([Collaboration §7](pkf-0.18-collaboration.md)), so an mdbase tool never reads a mirror of a
  text that was never a file. Mirror files are under `plainkeep/`, so they are never live
  ([Collaboration §3](pkf-0.18-collaboration.md)); an edit to one is `mdbase-mirror-edited`, never merged.
- When a mirror file's bytes differ from the last generated bytes, an mdbase tool or a person edited it:
  `mdbase-mirror-edited`. The file is not regenerated, not overwritten and not merged. The implementation offers a
  **type-change proposal** ([Types §8](pkf-0.18-types.md), [Operations §6](pkf-0.18-operations.md)): it diffs the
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
| Resolves an ambiguous simple wikilink by same folder, fewest segments, then code-point order | `navigate` reports what Obsidian opens; `target` refuses ambiguity ([Files §9](pkf-0.18-files.md)) | An mdbase tool may resolve, and rewrite on rename, a link PKF holds ambiguous. Relations PKF writes are explicit paths, which both resolve alike |
| Compares link targets by path key: NFC, full case fold, Unicode 17.0 | `navigate` uses ECMAScript `toLowerCase`; collision keys a full fold with Unicode 16.0 | `[[STRASSE]]` reaches `Straße.md` in mdbase, not in Obsidian; characters new in Unicode 17 fold differently |
| Suffixes a colliding new path with ` (2)` | Suffixes with ` 1` (Obsidian's) | Names of records created by each differ |
| Leaves `[[/Topic]]` to its general rule (a wikilink containing `/` resolves from the root) | Root-anchored exact path | Expected equal; fixture needed |
| With `id_field`, resolves `[[pk_…]]` by id | `[[pk_…]]` is a bare name | A link by raw id works in mdbase, not in Obsidian. PKF writes ids in `cite:` and properties, not as link targets |
| Records created by an mdbase tool have no id until PKF first acts on them | `ids: required` types get an id when created or first acted on ([Records §4](pkf-0.18-records.md)) | Id-less records are valid; an id is added by the first PKF action that needs it |
| Applies read defaults to missing keys only | Displays the first status for missing **and** null | A `status:` null shows a status in PKF, null in mdbase |
| Compares type names case-insensitively | Compares `type` exactly | `type: Meeting` selects `meeting` in mdbase and then fails the projection's `type` const; in PKF it is type-absent |
| Excludes paths listed in `exclude` from discovery and links | An ignored note is still a link target ([Files §4](pkf-0.18-files.md)) | Links into ignored paths are unresolved in mdbase |
| Skips paths with invisible characters, NTFS short-name shapes (`GIT~1`), `node_modules` components | Reads them, reports names that are not portable ([Files §8](pkf-0.18-files.md)) | Such notes are invisible to mdbase; reported `mdbase-unmapped` when the mirror is generated |
| Extracts links from indented code; decodes only `%20` in Markdown destinations | CommonMark code is opaque; destinations decoded as `decodeURI` ([Files §9](pkf-0.18-files.md)) | Link sets differ on those inputs |
| Validates a JSON data model | Exact decimals; a non-portable number may be quoted text in a `number` property | The projection accepts both forms ([Types §6](pkf-0.18-types.md)) |
| Never blocks a write on a cross-record check | A plan that newly breaks another record's typed relation is refused ([Operations §5](pkf-0.18-operations.md)) | Writes through mdbase tools are external edits (on a live note, whole-file inputs, [Collaboration §8](pkf-0.18-collaboration.md)); PKF reports what they break |

The header fence is no longer a divergence: both read a header closed by exactly `---`.

### 5.7 The profile, what it does not cover, and when to revisit

An implementation that claims the `host:mdbase` profile generates the mirror of §§5.2–5.4, keeps it in step by §5.5, and shows that a
**generic mdbase 0.3.0 reader** claiming `core_read` and `collection_semantics` (and `links`, for relations; and data
contracts, where the mirror emits them) **can read and validate the vault offline**, with only the divergences of §5.6.
A record validated through an emitted `implements` entry gives the same verdict in PKF and in mdbase, or the
difference is a listed divergence. Its limits name the mdbase version and any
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


## 6. `agent-skills`

[Agent Skills](https://agentskills.io/specification) is an open format for packaging instructions, scripts and
resources that agent hosts load on demand: a folder with a `SKILL.md`. Claude Code and Codex both load it. This profile
says how a PKF vault holds skills as **native bundles** that need no PKF key ([Records §6](pkf-0.18-records.md)), how
an implementation recognises them without running anything, and how approved skills are **projected** into the
folders the hosts load and kept track of there. [Product · Pronto](../products/pronto.md) is the reference application
built on it. The profile is **new in 0.18** and **documented, not run**: every row comes from the sources of §6.2, and
every write that depends on a host row is a proposal (`host-unmeasured`) until a fixture runs.

### 6.1 What it covers

| Role | What happens | Effect ([Operations §9](pkf-0.18-operations.md)) |
|---|---|---|
| **Store** | A skill folder in the vault is a bundle: its files are vault files, versioned and moved like any other | `publish` (an ordinary vault write) |
| **Inspect** | An implementation recognises the folder as a skill (§6.3), lists its inventory, shows its files, validates it, diffs installed copies against it | `read`, `compute` |
| **Install** | The projection pipeline (§6.5) compiles approved skills and writes them into a host's skills folder through a trusted host bridge | `install` |
| **Execute** | The host loads and runs the skill under its own permissions | None of plainkeep's |

These are four separate authorisations (§6.4).

### 6.2 Evidence

All rows are **documented**, read on 13 Dec 2026. Fixtures go to `vectors/hosts/agent-skills/` and are **staged**.

| Row | Documented behaviour | Source |
|---|---|---|
| The format | A skill is a directory containing at least `SKILL.md`: YAML frontmatter followed by Markdown. Optional `scripts/`, `references/`, `assets/` and any other files. File references in a skill are relative to the skill root, one level deep. Recommended: `SKILL.md` under 500 lines, body under 5,000 tokens | [Agent Skills specification](https://agentskills.io/specification) |
| `name` | Required. 1–64 characters; lowercase `a-z`, digits and `-`; does not start or end with `-`; no `--`; must match the parent directory's name | Agent Skills specification |
| `description` | Required. 1–1,024 characters, non-empty; says what the skill does and when to use it | Agent Skills specification |
| Optional fields | `license`; `compatibility` (1–500 characters); `metadata` (a map from string keys to string values, where clients keep extra properties); `allowed-tools` (a space-separated list, experimental) | Agent Skills specification |
| Validation | The reference validator is `skills-ref validate <dir>` | Agent Skills specification; [skills-ref](https://github.com/agentskills/agentskills/tree/main/skills-ref) |
| Claude Code locations | Personal `~/.claude/skills/<name>/SKILL.md`; project `.claude/skills/<name>/SKILL.md`, loaded from the start directory up to the repository root, and nested `.claude/skills/` folders when files there are used; enterprise skills in the managed settings directory; plugin skills `<plugin>/skills/<name>/SKILL.md`. Symbolically linked skill folders are allowed. `.claude/commands/` is the older format | [Claude Code skills](https://code.claude.com/docs/en/skills) |
| Claude Code fields | Accepts fields beyond the specification (`when_to_use`, `argument-hint`, `disable-model-invocation`, `user-invocable`, `model`, `context`, `paths` and others); "ignores a field it doesn't recognize without reporting an error". All fields are optional; `name` defaults to the directory name. The frontmatter is read only when the opening `---` is the file's first line | Claude Code skills |
| Claude Code dynamic context | A body line `` !`command` `` is **dynamic context injection**: Claude Code runs the command and replaces the line with its output before the model sees the skill, under its permission checks; the `disableSkillShellExecution` setting stops it | Claude Code skills |
| Strict consumers | Packaging a skill or uploading it to claude.ai fails with a hard error on any frontmatter field outside the six of the specification ("Unexpected key(s) in SKILL.md frontmatter … Allowed properties are: allowed-tools, compatibility, description, license, metadata, name") | Claude Code skills |
| Codex locations | Repository: `.agents/skills` in the working directory, its parents, up to the repository root; user `$HOME/.agents/skills`; admin `/etc/codex/skills`; bundled system skills. Symbolic links are followed. Skills with the same name are not merged; both appear. A skill is disabled by a `[[skills.config]]` entry with `enabled = false` in `~/.codex/config.toml` | [Codex skills](https://developers.openai.com/codex/skills/) |
| Codex fields | `SKILL.md` must have `name` and `description`. An optional `agents/openai.yaml` holds display metadata (`interface`), invocation policy (`policy.allow_implicit_invocation`) and tool dependencies (`dependencies.tools`) | Codex skills |

### 6.3 Recognition

Recognition is how [Records §6](pkf-0.18-records.md) finds a bundle; Records owns the order of authority (an active
PKF bundle declaration, then an explicit portable descriptor, then a native layout under an enabled profile), the
bundle inventory and the descriptor. This profile defines the **native layout**: a folder `D` of the vault is an
Agent Skill when the manifest's `features` lists `agent-skills` (§1.3), and all of these hold. The layout's **anchor**
is `SKILL.md`: a reader that does not implement the profile fences only folders with a direct child of that name
([Files §13](pkf-0.18-files.md)).

| Rule | `skill-invalid` `details.reason` when it fails |
|---|---|
| `D` holds a regular file whose name is exactly `SKILL.md` (byte for byte; `skill.md` is not) | — (not a candidate; nothing is reported) |
| `D` is not inside a dot folder or under `plainkeep/`, and not inside another recognised bundle: a skill folder there is a member of the outer bundle, or a host's installed copy (§6.6) | — (not a candidate) |
| `SKILL.md` has a header that [Files App. H](pkf-0.18-files.md) reads as a map, opening on the file's first line | `no-header` |
| `name` is present and is a string | `name-missing` |
| `name` is 1–64 characters, each `a`–`z`, `0`–`9` or `-`, matching `^[a-z0-9]+(-[a-z0-9]+)*$` (so no leading, trailing or doubled hyphen) | `name-grammar` |
| `name` equals the last component of `D`'s path, byte for byte | `name-folder-mismatch` |
| `description` is present, is a string, and is 1–1,024 Unicode scalar values long, and not only white space | `description-invalid` |

- **Character counts** in this profile are Unicode scalar values, the specification's "characters". Every rule is
  checked on the header as Files reads it; nothing is normalised before checking.
- **Optional fields** are checked too: `compatibility` a string of 1–500 scalar values, `license` and `allowed-tools`
  strings, `metadata` a map whose keys and values are strings. A failure is `skill-field-invalid`: the skill is still
  recognised, and projection to a target that validates the field holds (§6.5). `metadata` is a nested map, outside
  the PKF value model: Files reads it as `unsupported-value` and keeps its bytes ([Files §6](pkf-0.18-files.md)).
- **No PKF key.** Recognition needs no `type`, `id` or other PKF key, and reads nothing else from the header.
- **Nothing executes.** Recognition reads bytes. It never runs a script, evaluates a `` !`command` `` line, follows a
  symbolic link, loads `agents/openai.yaml` as configuration, or contacts a network.
- A folder that fails a reported rule is not a skill: its files stay ordinary files (its `SKILL.md` an ordinary note),
  and `skill-invalid` names the rule once per folder.

**The inventory.** Records §6 owns the inventory's format: the main document and each member's kind, path, mode and
digest. For a skill: `SKILL.md` is the main document; every other file under `D` is a member, `agents/openai.yaml`
included; each member's mode records the execute bit. A dot file or dot folder inside `D` is a member only when the
bundle's descriptor declares it a **resource** (Records §6); an undeclared one is left out of the inventory and is
Records' `bundle-resource-undeclared`, which holds installation; every projection of the skill is
`skill-projection-incomplete` until the person declares it or removes it. A symbolic link
inside `D` is never followed; a projection of a skill that contains one is `skill-projection-incomplete` (reason
`symlink`).

**Foreign fields and bytes are kept.** Every header key an implementation does not define (Claude Code's
`when_to_use`, `disable-model-invocation`, a client's `metadata` entries) and every byte of `SKILL.md` and its members
stay as written ([Files §6](pkf-0.18-files.md), narrow writes). An implementation:

- MUST NOT add to a `SKILL.md` header any key the person did not write and the specification does not define: a
  write that would (a type default, an `id` assignment, a template's keys) is refused with `skill-key-foreign`. Strict
  consumers reject such keys (§6.2);
- keeps a skill's PKF identity, catalog data and approval state outside `SKILL.md`: in the bundle's descriptor or in
  a **catalog record** that references the bundle ([Records §6](pkf-0.18-records.md)). A catalog record never copies
  the skill's `name`, `description` or instructions; it links to the main document with the property
  `bundle: "[[/<path>/SKILL.md]]"`;
- treats the skill as read-only, as every bundle is ([Records §6](pkf-0.18-records.md)): a move, rename, archive or
  delete, and every edit to `SKILL.md` or a member, is a proposal with reason `bundle-read-only`, which a person
  carries out. An implementation MAY propose an edit of the keys the specification defines and the keys the person
  wrote; `skill-key-foreign` applies to what a proposal may contain.

### 6.4 Store, inspect, install, execute

The four are separate authorisations ([Policy 1 §5](../engine/policy-1.md)); none implies the next.

| Action | Who authorises | What it covers | Goes stale when |
|---|---|---|---|
| Store | A vault write grant | The bytes in the vault | — |
| Inspect | Read access | Recognition, inventory, validation, diffs, previews | — |
| Install | The owner of the target scope, per target | The exact compiled inventory of each selected skill (its digest), its **dependency closure** (§6.5), the compiler's identity and version, and the target (profile, scope, resolved folder) | Any of them changes: a member, an instruction or a dependency, the compiler, or the target folder's state since the preview. A stale approval holds the install (`skill-install-stale`) |
| Execute | The host's own permissions | — | — |

- **A received vault enables nothing.** A vault, take-out or bundle received from someone else is safe to inspect: no
  skill is installed, no projection is applied, and no hook, CI job, editor plugin or workflow it contains is enabled
  by receiving it. Installation needs a fresh approval on this device.
- **Executable content.** Plainkeep cannot sandbox what a host later does with an installed skill. The install preview
  names everything a host may run or pre-approve: every member with the execute bit; `allowed-tools`, which
  pre-approves tools in hosts that honour it; every body line of the form `` !`…` `` (Claude Code's dynamic context
  injection); `agents/openai.yaml` dependencies and invocation policy. A skill with any of these is executable content
  even without a `scripts/` folder.
- An agent may preview a projection (an `at-revision` read of the source); it never holds the `install` effect.

### 6.5 The projection pipeline

A **projection** compiles selected vault skills into a host's skills folder. The intent (which skills, for which
targets) is a vault record; the act is the pipeline; the result is a deployment record (§6.6).

| Step | What happens | Refuses or holds when |
|---|---|---|
| 1. Select | The approved skills a projection names, at a pinned source revision ([Storage §2](pkf-0.18-storage.md)) | A skill is not recognised (§6.3) or not approved |
| 2. Resolve | The dependency closure: the instruction and reference notes the skill links to outside its folder, and the skills it names as dependencies, each at the pinned revision | A dependency is missing, unapproved or cyclic: `skill-dependency-unresolved` |
| 3. Validate | §6.3 for every skill in the closure, and the target's own rules (a target that validates optional fields refuses `skill-field-invalid` skills) | Any skill fails: the projection holds and names it |
| 4. Compile | Per target, into a staging area, a **target document set** per skill: `SKILL.md` and the declared members. `SKILL.md`'s header bytes are copied unchanged. Links from the skill to vault notes in its closure are rewritten to relative paths inside the compiled folder, and those notes are written under `references/` | A member is undeclared or a symbolic link: `skill-projection-incomplete`. A feature the target does not support (Claude Code's dynamic context lines or `context` field for Codex; `agents/openai.yaml` policy for Claude Code): `skill-target-unsupported`, listed per target, never silently dropped |
| 5. Compare | The staged inventory with the last deployment record's inventory and with the target folder as it is now (§6.6) | — |
| 6. Preview | Additions, replacements, removals, executable content (§6.4), collisions, divergent and unrecognised installed copies | Two selected skills with one `name` in one target scope: `skill-name-collision`. A divergent or unrecognised folder in the way (§6.6) |
| 7. Apply | Through the target's trusted host bridge ([Policy 1 §5](../engine/policy-1.md)), per skill folder: write the compiled set into a staging folder on the same volume, outside the scanned skills folder where possible; move the installed folder (if any) aside; rename the staging folder into place; move the old folder to the trash | The approval is stale: `skill-install-stale` |
| 8. Verify and record | Read the target folder back, compute its inventory, compare with the staged inventory, and write the deployment record | The read-back differs: the deployment is recorded `unknown` (`skill-install-unverified`) |

**Targets.** A target names a host profile, a scope and a folder alias; the alias resolves per device
(`device-preference` state):

| Scope | Claude Code (`claude-code`) | Codex (`codex`) |
|---|---|---|
| `user` | `~/.claude/skills/<name>/` | `~/.agents/skills/<name>/` |
| `project` | `<repo>/.claude/skills/<name>/` | `<repo>/.agents/skills/<name>/` |

Enterprise, admin, plugin and bundled system locations are never targets: they belong to an administrator or to the
host. A project target inside the vault's own repository writes into a dot folder, which is never part of the vault's
notes ([Files §3](pkf-0.18-files.md)); recognition ignores it (§6.3).

- **Compilers** are processors with an identity and a version ([Module SDK §2](../engine/module-sdk-1.md)); they write
  only into the staging area. The host bridge alone writes the target, with the `install` effect, into the named target
  folder only.
- **Deterministic output.** One compiler version, one pinned source and one target produce the same bytes, so a
  re-run of an unchanged projection is a no-op at step 5.
- **Removal.** A skill dropped from a projection is removed from the target at its next apply, after the preview, only
  when the installed copy is in sync (§6.6); otherwise it is left and reported.

### 6.6 Deployment records and installed copies

A **deployment record** is what the bridge remembers about one installed skill. It is `operational-recovery` state
kept by the bridge on the device that holds the target folder ([Core r18 §3](../engine/core-r18.md)), never in the
vault and never in the target folder. The projection record in the vault holds only the intent.

```json
{"pkf_deployment": 1,
 "id": "dep_3kq7mzx5wb4cnae6ra2yjv7td2",
 "target": {"profile": "claude-code", "scope": "user", "alias": "Agents/Targets/Claude Code (user).md",
            "folder": "/Users/anna/.claude/skills/typography-review"},
 "skill": "typography-review",
 "source": {"vault": "vlt_handbook", "bundle": "Agents/Skills/typography-review", "bundle_digest": "sha256:9e02…41ab",
            "revision": {"store_id": "st_8m2k4q…", "generation": 4, "sequence": 2207}},
 "closure": [{"path": "Agents/Instructions/House style.md", "raw_digest": "sha256:77aa…0c3d"}],
 "compiler": {"id": "io.pronto.module.compile-claude-code", "version": "1.2.0"},
 "previous_inventory": "sha256:c41f…77e0",
 "inventory": {"digest": "sha256:5b1d…a9f2",
               "entries": [{"kind": "main", "path": "SKILL.md", "mode": "100644", "digest": "sha256:4be1…"},
                           {"kind": "file", "path": "scripts/inspect.py", "mode": "100755", "digest": "sha256:09c3…"}]},
 "approval": {"id": "apr_…", "by": "human:anna", "at": "2026-12-13T10:02:11Z", "covers": "sha256:5b1d…a9f2"},
 "state": "installed", "verified_at": "2026-12-13T10:02:12Z"}
```

| Member | Meaning |
|---|---|
| `target` | Host profile, scope, the target record that names the alias, and the resolved folder (device-local) |
| `source` | The source bundle, its **bundle digest** (the SHA-256 of the canonical JSON of the inventory's entries, [Records §6](pkf-0.18-records.md)) and the source revision it was read at |
| `closure` | The dependency closure's notes and their raw digests |
| `compiler` | The compiler's identity and version |
| `previous_inventory`, `inventory` | The deployed inventory before and after: entries in the format of Records §6, and the digest of their canonical JSON |
| `approval` | The approval evidence: who, when, and the compiled inventory digest it covers |
| `state` | `installed`, `unknown` (the read-back differed), or `removed` |

**The state of an installed copy.** Each time it previews or the person asks, the bridge compares each target folder
with its deployment record:

| State | Meaning | What an implementation does |
|---|---|---|
| in sync | The folder's inventory equals the record's `inventory` | Nothing |
| divergent | It differs: someone edited the installed copy | `skill-install-divergent`. Shows the diff; offers to import the change as a proposal against the vault skill ([Operations §6](pkf-0.18-operations.md)), or to keep it. **Never overwrites it**; the projection holds for this skill until the person chooses |
| unrecognised | A folder with the skill's name and no deployment record (another device, a manual copy) | `skill-install-unrecognised`. Never overwrites it; offers adoption after a diff, which writes a deployment record for the folder as it is |
| missing | The record exists and the folder does not | Offers reinstall; records nothing until approved |

A user-edited installed skill is a **divergent working copy**: the person's work, shown and offered for import, never
lost.

### 6.7 Divergences

| The hosts or the format do | PKF does | Consequence |
|---|---|---|
| A skill's folder name must equal its `name`, lowercase with hyphens | Names are titles ([Files §8](pkf-0.18-files.md)) | Skill folders do not follow title naming; renaming a skill folder without its `name` makes it `skill-invalid` (`name-folder-mismatch`) |
| `metadata` is a nested map | Flat value model | `metadata` is `unsupported-value`: read, kept, never narrow-written |
| Strict consumers reject unknown header keys; Claude Code ignores them | Types and contracts may add keys to records | No PKF key is ever added to `SKILL.md` (`skill-key-foreign`); identity and catalog data live in a descriptor or catalog record |
| Hosts load skills from dot folders (`.claude/`, `.agents/`) | Dot folders are never notes | Installed copies are invisible to the vault's index; the bridge inspects them (§6.6) |
| Codex shows same-name skills from several scopes side by side | One `name` per target scope | `skill-name-collision` within a scope; across scopes the preview lists both |
| Claude Code runs `` !`command` `` lines when a skill loads | Recognition and projection never execute | The install preview names such lines as executable content (§6.4) |

### 6.8 The profile

An implementation that claims the `host:agent-skills` profile:

- recognises skills by §6.3 without executing anything, and reports `skill-invalid` and `skill-field-invalid`;
- keeps every foreign key and byte of a skill, and never adds a key to a `SKILL.md` header (`skill-key-foreign`);
- keeps the four authorisations of §6.4 separate, and treats a received vault as inert;
- projects only through the pipeline of §6.5, with an install approval that covers the compiled inventory, its
  dependency closure, the compiler and the target, through a trusted host bridge;
- writes a deployment record for every install and never overwrites a divergent or unrecognised installed copy
  (§6.6);
- states its limits: the targets and scopes it supports, the compilers and their versions, and that its host rows are
  documented, not measured (in 0.18: Claude Code and Codex as documented on 13 Dec 2026).

## 7. Adding a profile

To support a new host:

1. Fill in every field of §1.2 for the host, each row with its versions and evidence state (measured, documented or
   staged).
2. Write the fixtures under the kit's `vectors/hosts/<profile>/`: at least the header matrix of §2.6, link resolution
   against `navigate` ([Files §9](pkf-0.18-files.md)) including ties and case, a property edit and its bytes, a
   rename, a save during an external change, and the host's byte behaviour (line endings, final newline, BOM, scratch
   files).
3. Run them on the named versions and platforms. Record results beside the fixture.
4. List the divergences, each with its consequence and fixture.
5. Define the profile: which claims it qualifies, what an implementation that names it must do, and the limits and
   evidence it must state.
6. If the host keeps its own type definitions or settings, define the mirror: its paths under
   `plainkeep/mirrors/<host>/` (with a dotted file-name suffix so bare links never reach it), how it is generated, and
   how an edit made in the host becomes a proposal ([Core r18 §14](../engine/core-r18.md)). A mirror outside
   `plainkeep/` needs a decision recorded in the suite.
7. Describe how the host's saves of a live note arrive as whole-file inputs ([Collaboration §8](pkf-0.18-collaboration.md)):
   in place or replacing, scratch files, whether it can save a stale buffer over a newer file, whether it reloads after
   an external change, and what base evidence a bridge can give (a loaded-from digest). A host that wants to edit a
   collaborative document through its own editor needs a binding qualified by
   [Collaboration §3](pkf-0.18-collaboration.md); until one is, that is research, as Obsidian's is (§2.5).
8. If the host has a native package layout (as Agent Skills does, §6), define its recognition predicate for
   [Records §6](pkf-0.18-records.md) (which files, which header rules, which reasons a candidate fails), which of its
   header keys PKF may write, and, if PKF installs into the host, its targets, compilers and installed-copy states by
   the pattern of §§6.4–6.6.
9. Until rows are measured, writes that depend on them are proposals (`host-unmeasured`). Rerun the fixtures on each
   new host version before trusting it.

## 8. Changes from 0.17

### Changed

- The introduction and §1.2: no host edits a collaborative document through its own editor in 0.18; a host's save of
  a live note is a whole-file input through Replication, merged only against a proven base, otherwise a proposal; the
  field *Live editing* becomes *Live notes* (R228, R234).
- §1.1, §1.4: host profiles are now profiles of claims, `host:<name>[@<version>]`, not claims of their own;
  `host:agent-skills` (§6.8) and its codes; `live-bind-unsupported` moved to Collaboration, which owns every
  live code now; the list of other parts' codes points at Files, Records, Transfer, Replication and Collaboration
  (R167, R186, R234, R240).
- §2.1, §2.3: the plugin does three things; it no longer joins live sessions and forwards plainkeep's edits of a live
  note to the document owner (R226, R234).
- §2.4 "Writes while Obsidian is open" is rewritten for two cases, not live and live: a live note is written only by
  publication; Obsidian's saves of it are whole-file inputs carrying the bridge's loaded-from digest as base evidence
  (staged) (R226, R228).
- §2.5 "Joining live sessions" is now a non-normative research note, with its sources, open questions and fixtures
  kept (R231, R234).
- §§2.10, 2.12, 2.13, 2.14: bound notes, bound saves, the Obsidian Sync joined-device rule and the live-join requirements
  are removed; Obsidian's saves of a live note are inputs (R228, R234).
- §3.5: the Git bridge commits **published** states; trailers come from publication records; `PKF-Step:` (the
  durable step reference) replaces `PKF-Request:` (R203, R227).
- §3.6: a branch proposal on a live note opened as a pull request comes back as an input whose base, the parent's
  blob, is a publication: a proven base (R228, R229).
- §3.10: a pull, merge, checkout or reset that changes a live note is a whole-file input through Replication; the
  Git bridge's inbound commits have proven bases; carrier groups and `carrier-overlap` are removed (R228, R234).
- §3.12: the profile commits only published states and hands pulls of live notes to Replication (R227, R228).
- §§4.1–4.3: editors without a binding, and Tolaria, save whole-file inputs; the stale-save heuristic is replaced by
  base proof (R228).
- §5.2, §5.4: the mdbase mirror's contracts folder is no longer empty: contracts that [Contracts §9](pkf-0.18-contracts.md)
  marks mdbase-compatible are emitted there, and type files carry `implements` for their bindings; `version` is
  written from an integer type version (R183).
- §5.5: the mirror is generated from published states. §5.6: writes through mdbase tools are external edits and, on
  a live note, inputs (R227, R228).
- §§6–7 of 0.17 are §§7–8. §7 step 7 describes a host's saves as whole-file inputs; step 8 is new (native package
  layouts) (R186, R228).
- References updated to the 0.18 parts (Records for identity, bundles and actors; Contracts for packs and the lock;
  Transfer; Replication for carriers and history; Collaboration for live notes) and to Core r18, citing other
  documents' subsections by title.

### New

- §1.3: `agent-skills` in the manifest's `features` enables recognition, the one host profile that is a feature
  (R186).
- §6.3: a skill is read-only like every bundle; edits to it are proposals (`bundle-read-only`, Records); an
  undeclared dot entry is Records' `bundle-resource-undeclared`; a catalog record links its bundle with `bundle:`
  (R186, R190).
- §§2.14, 3.12, 5.7, 6.8 "The claim" are "The profile": host profiles qualify the suite's claims as
  `host:<name>@<version>` (R167).
- §6 `agent-skills`: documented evidence for the Agent Skills specification, Claude Code and Codex (cited);
  recognition without a PKF key and without executing anything; foreign fields and bytes kept and no PKF key ever
  added to `SKILL.md`; store, inspect, install and execute as four authorisations; the projection pipeline; deployment
  records; divergent, unrecognised and missing installed copies; divergences; the profile (R186, R189, R190).
- Diagnostics `skill-invalid`, `skill-field-invalid`, `skill-key-foreign`, `skill-projection-incomplete`,
  `skill-dependency-unresolved`, `skill-target-unsupported`, `skill-name-collision`, `skill-install-stale`,
  `skill-install-divergent`, `skill-install-unrecognised`, `skill-install-unverified` (R186, R189, R190).

### Removed

- Obsidian live joining as a normative feature: binding conditions, bound saves, writing the local file from flushed
  states while bound, the joined-device Obsidian Sync rule, mobile staging (R234).
- Known states and the echo rule in host behaviour (bound saves, a carrier's copy of a bound save as an echo) (R228).
- Carrier groups, live members and `carrier-overlap` in the `git` and `obsidian` profiles (R234).
- Host profiles as claims of their own (`obsidian`, `git`, `markdown`, `tolaria`, `mdbase`): they are profiles of
  the claims of the suite (R167).
- The list of changes from 0.16; it stays in [Hosts 0.17](pkf-0.17-hosts.md).
