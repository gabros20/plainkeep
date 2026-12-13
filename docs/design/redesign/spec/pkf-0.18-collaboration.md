---
doc: pkf-0.18-collaboration
title: "PKF 0.18 · Collaboration"
kind: spec
status: current
date: 2026-12-13
---
# PKF 0.18 · Collaboration

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **New in 0.18**; takes over live documents and sessions from [Operations 0.17 §8](pkf-0.17-operations.md) and its live rows of §§9–10, the live parts of [Core r17 §7](../engine/core-r17.md), and the live-member rules of [Capabilities 0.17 §2](pkf-0.17-capabilities.md) (live documents across members), which are cut to a research note (§1.4)

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Live 1](../engine/live-1.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Operations](pkf-0.18-operations.md) · [Replication](pkf-0.18-replication.md) · [Storage](pkf-0.18-storage.md) · [Transfer](pkf-0.18-transfer.md) · [Files](pkf-0.18-files.md) · [Hosts](pkf-0.18-hosts.md) · [Policy 1](../engine/policy-1.md)

This part lets several people and agents edit one note at the same time. While they do, the note's whole file text
is held in a **collaborative document**, a CRDT working copy that a single **document owner** admits changes into,
keeps durable, and **publishes** back into the vault as ordinary note bytes through a checked write. The format does
not change: no CRDT data, document id or key is ever written into a note. A vault without this part keeps every rule
of [Operations](pkf-0.18-operations.md): one writer at a time per path, and a writer whose base is stale gets
`contested`.

MUST, SHOULD and MAY follow RFC 2119. Everything in this part is **`staged`**: it is specified from the documentation
of the libraries [Live 1 §2](../engine/live-1.md) pins and from the round-13 reviews, and nothing in it has run
against a real implementation. The kit's live vectors (§13.5) and the spike of [Live 1 §7](../engine/live-1.md) are
its entry test.

## 1. Scope

### 1.1 What this part covers

- the collaborative document: what it holds, and the Core-owned metadata kept beside it, outside the CRDT (§2);
- which notes can be live, and what an editor binding must prove before it binds one (§3);
- the document owner: one logical owner per document, admission of changes before they become canonical, durable
  acceptance before acknowledgement (§4);
- participants, the six roles and the three agent modes as they apply to a live note (§5);
- Operations requests applied to a live note as validated splices (§6);
- publication into the vault, and the publication record that proves it (§7);
- whole-file inputs from outside the document, which arrive through [Replication](pkf-0.18-replication.md) (§8);
- branches and whole-branch review (§9);
- recovery, restore, move and document generations (§10);
- authorization and CRDT history (§11);
- what an application must do to call itself local-first (§12).

It does not cover: how a whole file that changed outside a document is detected and how its base is proven
([Replication §§3–4](pkf-0.18-replication.md)); the publication protocol itself
([Storage §4](pkf-0.18-storage.md)); path terms and fencing ([Storage §5](pkf-0.18-storage.md)); the proposal file
([Operations §6](pkf-0.18-operations.md)); principals, grants and sharing closures ([Policy 1](../engine/policy-1.md));
the pinned CRDT stack, its wire protocol and its storage ([Live 1](../engine/live-1.md)); how Core builds the owner
([Core r18 §12](../engine/core-r18.md)).

### 1.2 The promises

1. **The vault holds only published states.** The bytes of a live note in the vault are always the UTF-8 encoding of
   one state of its collaborative document, written by a checked publication whose base is the previous publication
   or a merged input (§7). Readers, Git, folder replicas, transfers and take-out see ordinary notes.
2. **No accepted change is silently lost.** A change the owner acknowledged is durable (§4.4). Concurrent edits merge;
   a whole file from outside is merged only against a proven base, and otherwise kept as a proposal (§8). Where a
   merge may have blended two people's edits of one line, it is reported (§6.8).
3. **One owner per document.** One logical owner admits every change, applies every Operations edit and makes every
   publication of a document, under a term the store checks ([Storage §5](pkf-0.18-storage.md)). Every plainkeep
   writer of the path goes through it. A writer outside plainkeep is never refused; its change arrives as an input
   (§8).
4. **Nothing is admitted unchecked.** A participant's change becomes canonical only after the owner authenticated its
   connection and validated the change (§4.3). A rejected change stays on the participant's private copy.
5. **Every change is attributed, as a record.** Every change maps to a PKF actor; every publication lists the actors
   it contains. Attribution is a record, not proof of authorship (§11.3).

**Three kinds of done.** A participant's edit is *locally durable* when its own client stored it, *accepted* when the
owner acknowledged it (§4.4), and *published* when a publication record includes it (§7.3). Every surface MUST keep
the three apart (§12).

### 1.3 Terms

| Term | Meaning |
|---|---|
| **Live note** | A note that has a collaborative document in the current store generation |
| **Collaborative document** (or document) | The CRDT document that holds a live note's whole file text (§2.2). Identified by a **document id** (§2.4) |
| **Document generation** | One CRDT history of a document. A new generation starts a fresh CRDT document from a text, with no history from earlier generations (§10.6). Distinct from the **store generation** of [Storage §2](pkf-0.18-storage.md) |
| **Document record** | The Core-owned metadata of a document: path, generation, owner term, publication state, policy. Kept outside the CRDT, never editable by a participant (§2.5) |
| **Document owner** (or owner) | The logical service that admits changes into a document, applies Operations edits to it and publishes it (§4). One owner process MAY host many documents |
| **Participant** | A client connected to a document through the sync transport: an editor, an app, a watcher (§5) |
| **Admission** | The owner's check of a participant's change before it becomes part of the canonical document (§4.3) |
| **Acceptance** | Admission followed by durable storage in the owner's working store. An accepted change is acknowledged (§4.4) |
| **Publication** | Writing the document's text at chosen heads into the vault as note bytes, through a checked write (§7). 0.17 called it a flush |
| **Publication record** | The durable evidence of one publication: which document, generation and heads, which bytes, which vault revision (§7.3) |
| **Store state** | The (raw hash, heads) pair the vault holds for the path now: the last publication, or the last whole-file input merged at the store (§8.3). It is the base of the next publication |
| **Input** | A change that reaches a document from outside its participants: an Operations edit (§6) or a whole file (§8) |
| **Branch** | A fork of a document on which an author's changes wait for whole-branch review (§9) |
| **Heads** | The CRDT's frontier: the hashes of the changes no other change depends on. A (raw hash, heads) pair names a state |

### 1.4 Out of scope, and research notes

These are **not normative** in 0.18. Each is kept as a research note with its fixtures, so the work is not lost:

- **Cross-member live replication.** 0.17's live-document replication between members (the app, a node, the cloud,
  an Obsidian desktop), with live-map versions, known-state batches, provisional documents, member materialisation and
  `carrier-overlap`, is cut. Devices exchange files through [Replication](pkf-0.18-replication.md); a hosted owner
  serves documents to participants. The live-member fixtures of [Capabilities 0.17 §2](pkf-0.17-capabilities.md) move to
  `vectors/collaboration/research/replication/` as research, not conformance.
- **Obsidian live joining.** Binding Obsidian's own editor to a document is a research note in
  [Hosts §2](pkf-0.18-hosts.md), under *Live joining (research note)*, until the probe of [Live 1 §7](../engine/live-1.md) has measured it.
- **Hunk acceptance.** Accepting part of a branch is deferred until per-hunk idempotency, accepted-region identity and
  later branch editing are solved (§9.7).
- **Multi-server document ownership.** A document has one logical owner at a time. Several servers sharing one
  document's admission is not specified.
- **Cryptographic multi-party access.** Access is server-mediated (§11). End-to-end encryption and signed authorship
  are watched in [Live 1 §8](../engine/live-1.md).

Managed sync mode stays retired.

## 2. The collaborative document

### 2.1 What it is for

A collaborative document is accepted work awaiting publication, not a second source of truth. The vault's published
bytes are the record; the document holds what participants typed since, durably, so that an acknowledged edit
survives a crash before it is published. When the two differ, the document is ahead and the next publication closes
the gap; nothing is ever read back from the document into the vault except by a publication.

### 2.2 The content: one text

The document's root holds exactly one key:

| Key | CRDT type | Holds |
|---|---|---|
| `source` | Collaborative text | The note's **whole file text**: header and body, a byte-order mark (as the character U+FEFF), every CR and LF, as one string |

- **Bytes and text.** The note's bytes are the UTF-8 encoding of `source`. Only valid UTF-8 can be live (§3.1), so
  decoding the bytes and encoding the text again gives the same bytes. Working on the file text, not on a parsed
  model, keeps every byte exact.
- **Genesis.** The owner creates the document, and only the owner: one change by the actor `process:plainkeep-live`
  that creates `source` and inserts the text of the bytes it was created from (the store state's bytes, or a chosen
  text for a new generation, §10.6).
- **Nothing else.** A change that writes any other root key, replaces `source`, creates another object, or adds marks
  is refused at admission (§4.3). The 0.17 `pkf` root map is removed: Core-owned metadata lives in the document record
  (§2.5).
- **Never in the note.** No document id, heads, actor id or generation is written into a note, and no key is added to
  any header.

### 2.3 Which engine

The first engine is [Automerge](https://automerge.org) text. The exact stack (Automerge version, sync library,
transport, storage layout, text index build) is pinned and qualified in [Live 1 §2](../engine/live-1.md). This part
names Automerge operations only where the rule depends on them (`splice`, `updateText`, `fork`, `merge`, heads,
actors); everything else is engine-neutral, and the PKF-facing interface of this part does not change when the pinned
stack does.

### 2.4 Document ids

A document id is `ld_` followed by 26 lowercase base32 characters (RFC 4648 alphabet, no padding) encoding 128
random bits, the last character carrying 2 bits plus 3 zero bits:

```abnf
document-id = %s"ld_" 26( %x61-7A / %x32-37 )   ; a-z, 2-7
```

The id is scoped by vault and store generation ([Storage §2](pkf-0.18-storage.md)): a reference to a document is the
triple (vault, store generation, document id) plus, where a state is meant, the document generation. The engine's own
document identifier (an Automerge URL, a repository document id) is recorded in the document record (`engine`) and is
never the PKF-facing reference. A document id is never reused, never derived from a path or from content, and never
written into a note.

### 2.5 The document record

The owner keeps one **document record** per document. It is Core-owned metadata: participants cannot read it as part
of the CRDT and cannot change it. It is operational-recovery state ([Module SDK §7](../engine/module-sdk-1.md)),
stored in the owner's working store ([Live 1 §6](../engine/live-1.md)), in the same transactional store as the vault
when the vault is a database store.

| Field | Meaning |
|---|---|
| `vault`, `store_id`, `store_generation` | The vault and store lineage the document belongs to ([Storage §2](pkf-0.18-storage.md)) |
| `document` | The document id (§2.4) |
| `generation` | The current document generation, from 1 (§10.6) |
| `engine` | `{"stack": "<stack id of Live 1 §2>", "id": "<engine document id>"}` for the current generation |
| `path` | The note's current path. Follows renames (§2.6) |
| `record_id` | The note's PKF id when it has one ([Records §4](pkf-0.18-records.md)), else `null` |
| `state` | The document's state (§4.2) |
| `owner` | `{"instance": "<owner instance id>", "term": n}`: the owner holding the document and the path term it holds ([Storage §5](pkf-0.18-storage.md)) |
| `accepted` | The acceptance frontier: the heads of every accepted change (§4.4) |
| `store_state` | `{"raw_hash", "heads", "publication": "<publication id or null>"}` (§1.3) |
| `last_publication` | The id of the last publication record (§7.3) |
| `pending_publication` | An open publication intent, or `null` (§7.2) |
| `visibility` | The canonical visibility policy and its digest (§7.4) |
| `eligibility` | `eligible`, or `ineligible` with a reason (§3.1) |
| `holds` | Active holds: `publication-held` with reasons, `header-merge-invalid`, `live-draining` |
| `actors` | The actor map (§5.4) |
| `branches` | The branches of this document (§9) |
| `retired` | `null`, or `{"at", "reason"}` (§2.7) |

A document read on its own (a history export, §11.2) is accompanied by a copy of its document record. When the
record and the CRDT disagree about anything but the text, the record is right.

### 2.6 Renames

The document follows its note when a rename is **established**: a rename made through Operations, a rename a host
reports through its bridge, a rename [Replication §5](pkf-0.18-replication.md) confirms (a verified id or an
acknowledged rename), or the note's id found in a header at a new path. The owner then updates `path` and moves the
document's path term to the new path, above any term that path has held ([Storage §5](pkf-0.18-storage.md)); the
receipt reports the new term. A path that merely disappears is an observation, never a rename or a delete: publication
holds (`publication-held`, reason `target-missing`) until the note reappears or a person decides (§7.2).

### 2.7 Retirement

A document is **retired** when:

| Event | Who retires it |
|---|---|
| Its note is deleted through Operations | The owner, after the final publication (§6.7) |
| Its note becomes ineligible (§3.1) | The owner, after the final publication if one is possible |
| A person ends live editing of the note | The owner, after the final publication |
| The store moves to another place ([Transfer §3](pkf-0.18-transfer.md)) | Transfer's drain, after the final publication (§10.4) |
| The store is restored, or forked into a new lineage ([Transfer §7](pkf-0.18-transfer.md)) | The restore: every document of the old store generation (§10.5) |
| A new document generation replaces the old one (§10.6) | The owner: the old **generation** is retired, the document continues |

A retired document admits no change, opens no session and is never published again. A note created later at the same
path gets a new document. Changes that reach a retired document are handled by §10.5 (a retired store generation) or
written as a proposal with reason `live-retired` (every other case): one `update` step with `document` set to the text
the late changes produce, based on the path's current bytes (or a `create` when the path is free). A person decides.

### 2.8 What a document is not

A document is not part of the logical vault: not an entry, not in an inventory, a tree hash, a copy, a snapshot or an
ordinary take-out ([Inventory §2](pkf-0.18-inventory.md)). It is operational-recovery state: a service recovery backup
includes it ([Transfer §6](pkf-0.18-transfer.md)); a take-out reports it (§10.7) and exports its history only on
explicit request with stronger consent (§11.2).

## 3. Eligibility and editor bindings

### 3.1 Eligibility

A note can be live when all of these hold:

| Condition | `details.reason` when it fails |
|---|---|
| Its bytes are valid UTF-8 ([Files App. H](pkf-0.18-files.md), decoding) | `not-utf8` |
| They contain no U+0000 | `nul` |
| They are at most 2 MiB (2,097,152 bytes). **Staged**: the spike of [Live 1 §7](../engine/live-1.md) measures load, memory and first sync at this size and may change it | `too-large` |
| It is a Markdown note ([Files §5](pkf-0.18-files.md)) | `not-a-note` |
| It is not a bundle member or main document ([Records §6](pkf-0.18-records.md)): bundles keep their custody rules | `bundle-member` |
| It is not under `plainkeep/`: the manifest, type notes, contracts, bindings, the lock and proposal files keep checked writes | `system-path` |
| The record's representation is `document` ([Records §3](pkf-0.18-records.md)) | `representation` |

A CR or a leading BOM does not make a note ineligible. It limits which **editor bindings** may bind it (§3.3).

- A request that needs a document for an ineligible note (`join`, `branch_open`, a `submit` with `branch`) is
  `refused` with `live-ineligible` and the reason. Every ordinary edit of that note keeps
  [Operations §§2–7](pkf-0.18-operations.md).
- **The text grows past 2 MiB.** Admission refuses a change whose result exceeds the limit (`live-change-rejected`,
  reason `too-large`, §4.5). An Operations edit whose result exceeds it is `refused` with `live-ineligible`, reason
  `too-large`.
- **The text gains a U+0000.** A change that inserts U+0000 is admitted: it is what a person typed. Publication holds
  (`publication-held`, reason `nul`) until no U+0000 remains; participants are told.
- **An input brings ineligible bytes** (§8.5): the document is retired after a final proposal of its unpublished
  text.

### 3.2 Who edits the text

The text changes only through these routes, each admitted by the owner:

| Route | Section |
|---|---|
| A participant's changes over the sync transport | §§4.3, 5 |
| An Operations request, applied by the owner as splices | §6 |
| A whole-file input with a proven base, applied by the owner as one change | §8.3 |
| A branch merge accepted by a person | §9.5 |

### 3.3 Editor bindings

An **editor binding** connects an editor's buffer to a document: it turns the person's editing into CRDT changes and
remote changes into editor changes. A binding is part of a `live-client` implementation (§13.1). Because a binding
maps editor positions onto text positions and decides which editor changes are the person's, a binding is trusted only
for the editors it was **qualified** for.

**Qualification.** A binding is qualified per (binding id and version, editor and version, platform) by passing the
kit's binding vectors (`vectors/collaboration/bindings/`), and its `live-client` claim lists each qualified editor version as a `binding:<editor>@<version>` profile. The
vectors cover:

1. **Offset mapping.** Splices made in the editor land at the same text positions in the document, on text with
   astral-plane characters, combining marks, a BOM, CRLF and lone CR, under the index units of §3.5.
2. **Line separators.** Whether the editor's buffer can hold CR. A CodeMirror 6 editor splits lines at `\r\n`, `\r`
   and `\n` and joins them with `\n` unless `EditorState.lineSeparator` is set
   ([CodeMirror reference](https://codemirror.net/docs/ref/#state.EditorState^lineSeparator)), so a binding that maps
   offsets one to one is wrong on any CR note.
3. **The BOM.** The binding preserves a leading U+FEFF, shown or hidden, with offsets mapped either way.
4. **User origin.** Only user-originated transactions become changes (below).
5. **View identity.** A transaction is recorded only while the view still shows the bound note (below).
6. **Reload.** The editor reloading the file from disk is never recorded as an edit.

A binding's qualification states two capabilities: `cr` (it maps CR and CRLF correctly) and `bom` (it preserves a
BOM). Every qualified binding MUST have `bom`.

**Rules for every binding.**

- **CR.** A binding without `cr` MUST NOT bind a note whose text contains U+000D anywhere. Such a view stays unbound
  (`live-bind-unsupported`, reason `cr`) and the person edits through Operations or another client.
- **BOM.** A binding MUST preserve a leading U+FEFF. A note that begins with a BOM is never ineligible for that reason.
- **User-originated transactions only.** A binding MUST turn into changes only the editor transactions that carry a
  user-input origin. For CodeMirror 6 that is a transaction whose `Transaction.userEvent` annotation is one of the
  user events the core libraries use (`input`, `delete`, `move`, `undo`, `redo` and their dotted refinements, such as
  `input.type`, `input.paste`, `delete.backward`) and which does not carry `Transaction.remote`
  ([CodeMirror state reference](https://codemirror.net/docs/ref/#state.Transaction^userEvent)). A transaction that
  changes the buffer without such an origin (a plugin's programmatic edit, a reload, a view reused for another file)
  **suspends** the binding: the binding stops sending, re-reads the document, and aligns the view to it with one
  transaction marked remote. The divergent buffer text is kept as a local draft (§10.7) and reported
  (`live-bind-unsupported`, reason `non-user-transaction`); it is never sent as the person's edit.
- **View identity.** Before recording a transaction, a binding MUST check that the view still shows the bound
  document's note. A transaction on a view that now shows another note suspends the binding as above (reason
  `view-changed`).
- **Initial alignment.** A binding attaches only when the view's text equals the document's text at known heads. If
  it differs, the binding replaces the view's text with one transaction marked remote, and the old view text becomes a
  local draft.
- **Writes to the file.** A binding never writes the note's file. A client that keeps a local file (a desktop editor
  over a folder) writes it only from published states, through the client's own checked write.

Whether Obsidian's editor can satisfy these rules (view reuse, Properties writing the file of an open view, reload
after an external write) is unmeasured; [Hosts §2](pkf-0.18-hosts.md) records the research under *Live joining (research note)*.

### 3.4 Client rules

A participant that edits:

1. edits `source` only with splices that capture the person's edits, and uses a diff-based update (Automerge's
   `updateText`) only where edits cannot be captured, because a diff merges less well than captured edits;
2. never assigns `source` or any other root key (admission refuses it, §4.3);
3. never splits a Unicode scalar value (in UTF-16 units, never leaves half of a surrogate pair);
4. uses only the actor id `join` assigned to its connection (§5.1);
5. keeps a durable local copy, so that edits made offline survive a restart and are offered on reconnect (§12);
6. after a rejection (§4.5), resets to the owner's canonical heads before it sends again, and keeps its rejected
   changes as a private draft.

### 3.5 Index units

PKF positions keep their meaning: `replace_range` offsets count Unicode scalar values from the start of the base
body, and line numbers are 1-based. Converting them to engine text positions is the owner's. Automerge counts text
positions in a unit fixed per build: the JavaScript package (built from `automerge-wasm` with UTF-16 indexing) counts
UTF-16 code units; the Rust crate counts code points by default, UTF-8 code units with its `utf8-indexing` feature
and UTF-16 code units with `utf16-indexing` (Automerge source: `rust/automerge/src/text_value.rs`,
`TextEncoding::platform_default`). An owner:

1. MUST convert every position to the units of its own build, and MUST state them in `describe.live.index_units`
   (`utf16`, `code-point` or `utf8`) and in its `live-authority` claim's limits;
2. MUST NOT begin or end a splice inside a Unicode scalar value;
3. MAY assume that peers counting in different units can edit one document, because changes address characters by
   their own identifiers, not by these indexes. **Staged** until the vectors run a JavaScript peer and a Rust peer on
   one document with astral-plane characters, combining marks, CRLF and a BOM (§13.5). Which build the owner uses is
   [Live 1 §2](../engine/live-1.md)'s choice.

## 4. The document owner and admission

### 4.1 One logical owner

Every document has **exactly one logical owner** at a time: the owner instance named in its document record, holding
the path's term ([Storage §5](pkf-0.18-storage.md)). The owner is the only party that:

- admits participants' changes into the canonical document (§4.3);
- relays canonical changes to participants;
- applies Operations edits, whole-file inputs and branch merges (§§6, 8, 9);
- publishes (§7).

The sync endpoint and the Operations route for a document reach **the same owner instance**: a request or a
connection that reaches another instance is forwarded to the owner, or refused with `session-unavailable` while
ownership moves. Shared storage is not a notification channel; two processes that share only storage are never both
owners. One owner instance MAY own many documents.

**The term.** Taking ownership acquires the path's term above every term the path has held, in a commit the store
records, with the store generation checked ([Storage §5](pkf-0.18-storage.md)). From then on every plainkeep write of
the path that does not present the owner's current term is refused (`term-stale`). Releasing ownership raises the term
again. A delayed publication from a former owner, even one of the same vault writer, is refused by the term and the
generation check.

### 4.2 Document states

| State | Meaning | Path term held by | Writes to the path |
|---|---|---|---|
| `closed` | No participant, nothing accepted beyond the store state. The document may exist (dormant) | Nobody: the path's ordinary writer ([Operations §5](pkf-0.18-operations.md)) | Ordinary checked writes |
| `opening` | The owner is acquiring the term and catching up (below) | Being acquired | Wait in the owner's queue (`effect-in-progress` if asked) |
| `open` | At least one participant, or accepted changes not yet published | The owner | Only through the owner |
| `publishing` | Open, with a publication in progress. Changes keep arriving after its heads | The owner | Through the owner |
| `closing` | No participant left; the final publication is running | The owner | Through the owner |
| `draining` | A transfer or an administrator stopped admission; the final publication is running (§10.4) | The owner | Through the owner; participant changes refused (`live-draining`) |
| `recovering` | The owner was lost; a successor is taking over (§10.1) | Being re-acquired with a higher term | `held` with `session-unavailable` |
| `retired` | §2.7 | Released | Ordinary checked writes |

| From | Event | To |
|---|---|---|
| `closed` | A participant joins; a branch is opened or merged; an Operations edit is routed to the document; late changes arrive | `opening` |
| `opening` | The term is held and the catch-up is done | `open` |
| `open` | A publication trigger (§7.1) | `publishing` |
| `publishing` | The publication committed, held or failed | `open`, or `closing` if no participant is left |
| `open` | The last participant leaves | `closing` |
| `closing` | A participant joins | `open` |
| `closing` | The final publication committed and nothing was accepted after its heads | `closed`: the term is released |
| `open`, `publishing`, `closing` | A drain begins (§10.4) | `draining` |
| `draining` | The final publication committed, or what could not be published was packaged (§10.4) | `retired` |
| any state holding the term | The owner's lease lapses | `recovering` |
| `recovering` | A successor holds a higher term and has recovered (§10.1) | `open`, or `closing` if no participant is left |
| any state | §2.7 | `retired` |

**Opening.**
1. Acquire the path's term (§4.1).
2. Load the document, or create it from the store's bytes (§2.2) with a new document id and generation 1.
3. **Catch up.** Read the store's current bytes `B` and revision for the path. If `B`'s raw hash is the store
   state's, nothing changed. Otherwise the path changed while the document was closed: hand the change to
   [Replication](pkf-0.18-replication.md) as a whole-file input from the store (§8.2) and apply its result by §8 before
   any participant sees the document.
4. Enter `open`.

**Routing.** While the path has an owner, every plainkeep write of that path (an Operations submit, an applier's
step, a module's write) is forwarded to the owner and returns its envelope. A writer that does not know of the owner
and commits to the path is refused by the store with `term-stale` and forwards.

### 4.3 Admission

Participants send changes over the sync transport ([Live 1 §4](../engine/live-1.md)). The owner never applies a
received change to the canonical document directly. For every batch of changes a connection delivers:

```
admit(connection c, candidate changes K):
 1. c must be authenticated and joined (§5.1): its principal, role, document (or branch) and assigned actor a_c are
    known. A connection that did not join is closed before any change is read.
 2. Receive K into c's staging copy: a fork of the canonical document private to c. Nothing in the staging copy is
    canonical, persisted as accepted, or relayed.
 3. Drop every change already in the canonical document (a duplicate is not an error).
 4. Order the rest causally. A change whose dependencies are neither canonical nor in K waits in c's bounded pending
    queue (§4.6); one that still waits when the queue is full or the connection closes is rejected (reason
    missing-dependency).
 5. Validate each change k, in causal order. k is rejected, with every change in K that depends on it, when:
    a. actor:     k's actor is not a_c                                     (reason actor)
    b. target:    c's role does not allow changes to this document;
                  a branch-role connection may change only its own branch (§5.2)  (reason role)
    c. shape:     k does anything but insert or delete characters of the `source` text object
                  (any other root key, an assignment of `source`, a new object, a mark, a counter) (reason shape)
    d. text:      the text after k is not a sequence of Unicode scalar values      (reason encoding)
    e. size:      the text after k exceeds the eligibility limit (§3.1),
                  or k exceeds the change limits (§4.6)                    (reason too-large / limit)
    f. state:     the document is draining, retired, or of a retired generation   (reason draining / retired)
    g. authority: c's grant was revoked or narrowed since it joined (§5.5)          (reason revoked)
 6. Persist the accepted changes in the owner's working store (§4.4). Only then:
 7. Merge them into the canonical document, acknowledge the new acceptance frontier to c, and relay them to every
    connection allowed to see this document or branch.
 8. Reject the rest (§4.5).
```

- **Validation is on the change, not on the result alone.** A change that passes 5.a–5.g is accepted whatever text it
  produces; the text is what people typed. Faults it introduces (a header that no longer parses) are handled after
  acceptance (§6.9).
- **The owner relays only canonical changes.** A participant never receives another participant's unadmitted change.
- **An inspection point is required.** An owner that cannot inspect a change before it becomes canonical cannot claim
  `live-authority`. Whether the pinned stack exposes one, or the owner implements the staging copy itself, is
  [Live 1 §4](../engine/live-1.md)'s, and is the first item of the spike (`staged`).

### 4.4 Acceptance and acknowledgement

- **Durable before acknowledged.** The owner MUST persist an accepted change in its working store, with the durability
  its store declares ([Storage adapters §3](../engine/storage-adapters-1.md)), before it acknowledges the change to
  the participant, before it relays it, and before it acknowledges an Operations request that made it.
- **The acceptance frontier** (`accepted` in the document record) is the heads of every accepted change. An
  acknowledgement names the frontier that covers the participant's changes. A participant MAY discard its own
  pending-send queue up to an acknowledged frontier; it keeps its local copy.
- **Acknowledgement is not publication.** An acknowledged change is safe in the owner's working store. It is in the
  vault only when a publication record includes it (§7.3). A publication can stay held indefinitely (§7.5); the
  acknowledgement stands.

### 4.5 Rejection and reset

A rejected change is never persisted as accepted, never merged into the canonical document and never relayed. The
owner:

1. sends the connection `live-change-rejected` with the rejected change hashes, the reason of §4.3 step 5 and the
   canonical heads;
2. closes the connection. The owner accepts no further change from that client until it has reset its copy to the
   canonical heads it was sent and joined again;
3. records the rejection in the document's audit trail ([Policy 1 §8](../engine/policy-1.md)) with the connection's
   principal.

The client keeps the rejected changes on its private fork as a **draft** (§10.7). It MAY rebase them: reset, then
redo the same edits as new changes under its assigned actor (for example after the person regains a role). A CRDT
cannot drop a change that a peer holds; the reset is how the client's copy converges again with the canonical one.

### 4.6 Limits

An owner states its limits in `describe.live.limits` and in its `live-authority` claim; [Live 1 §3](../engine/live-1.md)
gives the defaults, all `staged` until measured:

| Limit | Applies to |
|---|---|
| `max_text_bytes` | The UTF-8 length of `source` (the eligibility limit, §3.1) |
| `max_change_bytes`, `max_change_ops` | One change |
| `max_pending_changes` | A connection's pending queue (§4.3 step 4) |
| `max_changes_per_second` | One connection, averaged over 10 s |
| `max_connections_per_document` | Participants of one document |
| `max_staging_bytes` | Memory one connection's staging copy may hold |
| `idle_timeout_ms` | A connection that sends nothing, ephemeral messages included, for this long is closed: 60,000 |

A connection that exceeds a rate or memory limit is closed after `live-change-rejected` (reason `limit`); its client
resets and reconnects.

### 4.7 The journal

The owner journals, in the context's journal ([Operations §7](pkf-0.18-operations.md)): opening with its term; every
Operations step it applies, with the step's durable id (§6.2) and the change's heads; every whole-file input applied,
with its delivery id (§8.2); every publication intent before its commit and its outcome after (§7.2); every drain,
generation change and retirement; closing.

### 4.8 Presence

**Presence** (who is in a document, their cursors and selections) is ephemeral: it is carried over the sync transport
as ephemeral messages, never as changes, never persisted, never published. The owner relays a participant's presence
only to connections allowed to see the document, and only while the participant is connected. A `read` of a live note
(§6.1) returns a summary: the participants (actor, role, kind, since) and the line ranges changed in the last 30 s, so
an agent can stay out of the paragraph being typed.

## 5. Participants, roles and agents

### 5.1 Joining and leaving

A participant joins a document with a `join` request, then connects to the sync transport.

```json
{"pkf_ops": 1, "op": "join", "target": {"path": "Projects/Roof.md"}, "actor": "human:anna", "role": "edit"}
```

```json
{"pkf_ops": 1, "op": "join", "valid": true, "outcome": "applied",
 "result": {"document": "ld_q4m2x7c3k5tb6nz2wd7ra3yjv4",
            "generation": 3,
            "transport": {"stack": "automerge-repo-2", "endpoint": "wss://node.example/pkf/v1/vaults/handbook/live/sync",
                          "engine_id": "automerge:2pWqH8YbXk3sJ5mTcVf9rLzN4dA"},
            "role": "edit", "actor_id": "5e1b7c90d2a84f6e9b3c1a0d7f2e4b68",
            "state": "open", "accepted": ["0b8e4c…a1f2", "9d13f7…44c0"],
            "store_state": {"raw_hash": "sha256:77c3…02bd", "publication": "lpub_7m3kq2…"},
            "branch": null, "limits": {"max_text_bytes": 2097152, "max_changes_per_second": 50}},
 "diagnostics": []}
```

| Member | Meaning |
|---|---|
| `target` | The note, by path, id or link ([Operations §4](pkf-0.18-operations.md)) |
| `role` | `watch`, `branch` or `edit` (§5.2). Optional: the highest the caller's authority allows |
| `branch` | With role `branch`: an existing branch of the caller's own to join; omitted, the join opens or reuses the caller's open branch (§9.1) |
| result `transport` | Where and how to sync, as [Live 1 §4](../engine/live-1.md) names it. `stack` identifies the pinned stack; a client that does not speak it cannot join |
| result `actor_id` | The engine actor id the client MUST use for every change on this connection (§5.4) |
| result `accepted`, `store_state` | The acceptance frontier and the last published state, so the client can show the three kinds of done (§1.2) |

`leave` ends a participant's connection explicitly; closing the connection, or `idle_timeout_ms` of silence (§4.6),
is the same. An ineligible note is `refused` with `live-ineligible`.

### 5.2 Roles

Roles are [Policy 1 §2](../engine/policy-1.md)'s, further limited by vault, record, operation and field. On a live
note a principal's role gives it these live abilities:

| Role | Live role on `join` | May |
|---|---|---|
| `viewer` | `watch` | Receive the current text and changes of the document and of the branches it may see; send none. History needs a separate grant (§11.2) |
| `commenter` | `watch` | As `viewer`. Comments and annotations are records ([Records §8](pkf-0.18-records.md)), made through Operations, never text changes |
| `contributor` | `branch` | Change only its own branches; a submit to the live text becomes a branch edit (§9.1) |
| `editor` | `edit` | Change the live text; open, edit and propose branches; accept a branch proposal as a person (§9.5) |
| `publisher` | `edit` | As `editor`. Producing reviewed exports is Transfer's |
| `administrator` | `edit` | As `editor`; also end live editing of a note, start a new generation (§10.6), retire a document, drain |

A role above the caller's authority is `refused` with `not-permitted`; a lower one is granted as asked. Field-level
permission cannot be enforced on a whole-file text: a principal not allowed to see a field of a note is not allowed to
join its document at all ([Policy 1 §6](../engine/policy-1.md)).

### 5.3 Agents

An agent never needs the CRDT: it reads and submits Operations requests, and the owner applies them (§6). No MCP tool
joins, merges, accepts or rejects. An agent works in one of three **modes**, bounded by its role:

| Mode | Needs at least | What the agent's requests do on a live note |
|---|---|---|
| `read` | `viewer` | `read` (live text, heads, presence summary). Nothing else |
| `checked-edit` | `editor` | Rebaseable edits ([Operations §4](pkf-0.18-operations.md): header patches, section edits, reference rewrites) apply to the live text by §6. **Every edit that is not rebaseable (a `body` or `document` replacement, a `replace_range`) goes to the agent's branch while any human participant holds an `edit` connection to the document**, reported `live-edit-branched`, unless the request names `"branch": false` and the agent's grant allows non-rebaseable live edits. With no human editing, they apply to the live text by §6 |
| `branch` | `contributor` | Every edit goes to the agent's open branch for the note (§9.1); the agent proposes it with `branch_propose` |

A larger change by an agent (a rewrite, a restructure, changes across several notes) is a branch: reviewable as a
whole, with a named input state and explicit output (§9).

### 5.4 The actor map

Every engine actor id that makes a change to a document or a branch maps to exactly one PKF actor
([Records §10](pkf-0.18-records.md)). The map is part of the document record (§2.5):
`actor_id → {actor, principal, surface, via, created, generation}`.

| Who changes the document | Its engine actor id |
|---|---|
| A participant | The id `join` assigned to its connection: fresh per connection, never reused |
| An Operations edit | An id the owner mints per PKF actor, per owner instance and per generation; two instances never share one |
| A whole-file input (§8) | An id per source, per owner instance and per generation, mapped to `outside:<source>` |
| A branch merge (§9.5) | The branch's own changes keep their actors; the merge adds no change |
| Genesis and the owner's own changes | `process:plainkeep-live` |

- One actor id is never used by two writers; the rules above guarantee it, and admission enforces it (§4.3 step 5.a).
- A change whose actor id the map does not know (a document imported from elsewhere) is attributed to
  `outside:unknown` and reported; under §4.3 such a change from a participant is rejected.
- Each change made for an Operations step carries the step's reference (`pkf-step:…`) as its message (§6.2).

### 5.5 Revocation and leaving

- Revoking or narrowing a principal's grant closes its connections to documents it may no longer change; changes it
  sent before the revocation and the owner already accepted stay accepted (they were authorized when made). Changes it
  sends later are rejected (reason `revoked`).
- A revoked participant keeps its local copy. Where policy permits, it may export its own unaccepted draft (§10.7);
  the owner never deletes what a client already holds (§12).
- Watchers count as participants: a document stays `open` while anyone watches it.

## 6. Checked Operations in a live document

### 6.1 Reading a live note

A `read` of a live note in read mode `live` ([Core r18 §8](../engine/core-r18.md)) returns the live text, with a
`live` member: the document id and generation, the heads of the returned state, the acceptance frontier, the store
state, and the presence summary (§4.8). A `read` in read mode `current` returns the store's published bytes, with a
`live` member that states only the document id, the store state and whether accepted changes are ahead of it; an
`at-revision` read returns the bytes of that revision. The heads a `live` read returns are the base a later edit names
(§6.2); the owner keeps every state a `live` read returned addressable by its heads for as long as the generation is
retained (§10.6), so an agent that thinks for a long time does not lose its base. A base taken from a `current` read
names the store state, which is also a state of the document.

### 6.2 The three checks and the algorithm

Callers that do not speak the CRDT (agents, scripts, modules, the CLI) change a live note with ordinary Operations
requests ([Operations §§3–4](pkf-0.18-operations.md)). The note's writer forwards them to the owner (§4.2), which
makes the three checks of [Operations §5](pkf-0.18-operations.md) when it applies the edit:

| Check | In a live document |
|---|---|
| **Target** | As Operations, against the live text: an id is found in the live text's header; a path names the note through the document record, following renames; a link is resolved reading this note's live text. A base naming another document or a retired generation is `contested` with `target-changed` |
| **Bytes** | The base names a **state of the document**: heads, with or without a raw hash. Every named head must be in the current generation's history and the text there must have the base's raw hash if one is given (otherwise `contested`, `precondition-failed`, `details.reason: "heads-mismatch"`). A base with a raw hash and no heads matches only the current text or the store state. A base that names no state the owner can find: a rebaseable edit is recomputed on the current text; any other edit is `contested`, `precondition-failed` |
| **Owner** | The owner holds the path's term and the store's writer authority at the moment it applies the change; otherwise `term-stale` and it stops (§10.1) |

```
apply(step s of request r, actor A) on a live note:
 1. Run the target and owner checks. Find S, the base's state; let C be the current heads.
 2. Choose the text T to compute on:
    - a rebaseable edit (Operations §4): the current text at C; drop edits already satisfied; check each edit's own
      precondition there (failure: contested, self-precondition-failed);
    - any other edit: the text at S. If S was not found: contested, precondition-failed;
    - a request that binds a preview: the text at the previewed heads, never recomputed (§6.5).
 3. Compute N, the edit applied to T, by Operations §4 and Files App. H: exactly the bytes a file write would produce.
    If N == T: applied, already: true. Validate what N introduces (Operations §5) against T; a blocking fault refuses.
    Header edits on a header Files makes read-only are held (header-read-only); a body edit across a disputed
    boundary is held (boundary-disputed); while header-merge-invalid holds, every structured edit is held (§6.9).
 4. Apply the agent routing of §5.3: a non-rebaseable edit that must go to a branch is applied to the actor's branch
    instead, and the step reports live-edit-branched.
 5. Turn T → N into splices (§6.3).
 6. Apply them as ONE change under the actor id mapped to A (§5.4), with its step reference (`pkf-step:…`) as the change message:
    - computed at C: on the document directly;
    - computed at S ≠ C: on a fork of the document at S, then merge the fork.
    Before applying, look for a change with that message in the generation's history: if one exists, the step was
    already applied (a retry after a crash); return its recorded result.
 7. Persist the change (§4.4); journal the step reference and the change's heads (§4.7).
 8. Verify by re-reading: the text at the change's own heads equals N.
 9. Check overlaps (§6.8) and, after a merge, the header (§6.9).
10. Return applied with publication: "pending" (or "done" after a forced publication), checked = the state computed on,
    post = the text right after step 6 (raw hash and heads).
```

- The **step reference** is the durable per-step identity of [Operations §7](pkf-0.18-operations.md): `pkf-step:`
  followed by the first 32 hex digits of the SHA-256 of the canonical JSON `[principal, vault, request_id, step_id]`.
  It is scoped by vault and principal, never the bare request id. Step 6's look-up makes a retried step idempotent.
- **One change per step.** A participant receives a submitted edit whole, never half applied.
- **Rebased by construction.** An edit computed at an earlier state and merged keeps every change made since: the
  CRDT inserts concurrent text beside a deleted range rather than inside it, and never deletes a character the
  deleting change did not see. The byte check is never skipped: the owner proves the edit was computed on an actual
  state of the note.

### 6.3 Splices

The splices for `T → N` are a line diff, then a character diff inside each run of changed lines, with these rules:

- **Header entries are replaced whole.** A `patch`, `unset`, `add` or `remove` of key `K` deletes the whole lines of
  `K`'s entry (from its first character through the line terminator of its last line) and inserts the new entry's
  lines, as one deletion and one insertion. It never splices inside an entry. If a participant changes the same entry
  concurrently, both entries survive the merge and the header has a duplicate key: a header Files makes read-only,
  visible to the person, rather than a silently blended value (§6.9).
- **Section edits** insert or replace whole lines.
- **Character diffs** are used only inside `body` and `document` replacements, `replace_range`, and reference rewrites
  (where only the occurrence's text changes).
- **Line endings and the BOM** are characters like any other. Inserted text follows the line-ending rule of
  [Operations §4](pkf-0.18-operations.md).

### 6.4 Whole replacements

A `body` or `document` replacement is applied as the text diff from `T` to `N` (Automerge's `updateText`, or an
equivalent diff into splices) at `S`, and merged. Concurrent changes survive where the diff did not delete their
surroundings, but the result may interleave them with the replacement. The step is reported `merge-coarse` (warning,
report) every time, so its caller and the people in the document know a whole text was merged rather than a captured
edit. An agent's non-rebaseable edit during human editing goes to a branch (§5.3). `replace_range` is computed at `S`
with its offsets and applied at `S`: it is exact, not coarse.

### 6.5 Approval binds the actual result

A request that binds a preview ([Operations §3](pkf-0.18-operations.md)), and an accepted branch proposal (§9.5),
binds the **result the person saw**, not only the change's own heads:

- The preview records the live heads `L_r` it was computed at and `d_A`, the raw hash of the text it showed: the
  edit (or the branch) applied at `L_r`. The approval carries them as Operations' approval result
  (`approval.result = {raw_hash: d_A, heads: L_r}`, [Operations §6](pkf-0.18-operations.md)).
- At commit the owner computes the actual result: the edit (or the branch) applied to, or merged into, the current
  text at heads `L_c`. It proceeds only when the actual result's raw hash is `d_A`. That holds when `L_c = L_r`, and
  also when nothing accepted since `L_r` changed the text the person saw.
- Otherwise the change is not made:
  - for an accepted proposal (a proposal file, or a branch proposal, §9.5), Operations' `approval-stale` applies
    ([Operations §6](pkf-0.18-operations.md)); the fresh preview it renders shows the actual result and the overlaps
    of §6.8;
  - a caller's request that bound a preview is `contested` with `preview-stale`, with a fresh preview.

  Nothing is applied until a person approves the new result. On a note where people are typing, a surface SHOULD
  re-preview and ask again immediately rather than fail the person's acceptance.

### 6.6 Batches and plans

- **An atomic plan or batch that contains a live step is refused**: `refused` with `live-plan-refused`. Atomic means
  the request asks for all-or-nothing publication ([Operations §7](pkf-0.18-operations.md)). A CRDT change cannot be
  kept invisible to participants until a store commit decides the plan, and visible-then-undone edits let observers act
  on text that never committed. A prepared-change protocol that would lift this is future work.
- **A non-atomic plan may contain live steps** ([Operations §7](pkf-0.18-operations.md)):
  - a live step is applied by §6.2 as a checked live change, and its note is published at once (trigger `plan`,
    §7.1);
  - a later step that depends on it waits until that publication committed and was verified: the step's receipt then
    names the publication record and its vault revision, and the dependent step makes its own checks (its recheck)
    against that revision;
  - steps that do not depend on a live step proceed without waiting;
  - if the publication is held (§7.5), the dependent steps are `held` with `publication-held` and resume when it commits.
- **An independent batch** (not atomic): each step on a live note is applied by §6.2 on its own and reports its own
  outcome; steps on other paths run as Operations says.
- Several steps on one live note in one plan or batch chain their bases with `from_step`, which names the previous
  step's `post` (raw hash and heads).

### 6.7 Renames, deletes and creates

- A **rename** of a live note is routed to its owner. It publishes (trigger `rename`), then the rename runs as
  [Operations §4](pkf-0.18-operations.md) with the published raw hash as its base and under the owner's term. On
  commit the document record follows the new path, the term moves with it, and participants are told. Reference
  rewrites in other notes are ordinary steps; a referring note that is live goes through its own owner.
- A **delete** publishes (trigger `delete`), runs as Operations under the owner's term, then retires the document
  (§2.7). Participants are told.
- A **create** never makes a live note. A document can open on the note afterwards.

### 6.8 Overlaps

A CRDT merge never loses a character, but two people's edits of one line can blend. The owner reports where that may
have happened:

- **When.** A change merges with a change **concurrent** with it (neither in the other's history), and both changed
  the same line. This covers a submitted edit computed at an earlier state, a branch merge, and a whole-file input
  applied while participants type.
- **How.** For each side, the owner computes, with the engine's diff between heads, the lines that side changed
  relative to the state both started from (the fork's heads; for a participant's concurrent change, the heads it
  depended on). An **overlap** is a line both changed, numbered in the merged text.
- **What it does.** It reports `merge-overlap` (warning, report) with `details.lines` on the step's receipt or the
  outcome record, and raises an attention item for the people in the document. The step stays `applied`; nothing is
  undone. A preview-bound commit whose result changed is `approval-stale` or `preview-stale` instead (§6.5).

### 6.9 When a merge breaks the header

A merge can produce a header neither side wrote: both edited the fence line, or one changed an entry the other
deleted. Using the header rules of [Files App. H](pkf-0.18-files.md), for a text `t` let:

- `ok(t)` be true when Files reads `t` with **no header diagnostic that refuses or holds header edits** (App. H, its diagnostics:
  `invalid-header`, `duplicate-key`, `fence-disputed`, `header-in-body`, `header-after-bom`, `header-lone-cr`). A text
  with no header is `ok`;
- `has(t)` be true when `t` has a header (App. H, reading the header).

After merging a side `Y` into a live text `L` to give `M`, the merge **broke the header** when `ok(L)` and `ok(Y)`,
and either `not ok(M)`, or `has(L)` and `has(Y)` and `not has(M)`. `Y` is the edit's postimage for a submitted edit
merged from an earlier state, the branch's text for a branch merge, and the merged input text for a whole-file input.
If `Y` itself was not `ok`, its writer made the fault and Operations' `header-read-only` applies as for any file.
Participants' concurrent typing is checked the same way at each publication: if the text to publish is not `ok` and
the store state was, the hold below starts.

While `header-merge-invalid` holds:
- every **structured edit** of the note (`patch`, `unset`, `add`, `remove`, `assign_id`, `body_edits`, reference
  rewrites, a type change), including steps of an accepted proposal, is `held` with `header-merge-invalid`;
- `body` and `document` replacements by an `editor` are allowed, with `merge-coarse`: they are one way to fix it;
- participants keep editing and publications continue: the published bytes carry the broken header, and readers
  report the Files diagnostic, exactly as for a person's own typing;
- the owner raises an attention item naming the header lines, and `read` reports `live.header: "merge-invalid"`.

It clears when a later state of the text is `ok` (and has a header, when both sides had one). Held steps then resume
with fresh checks.

## 7. Publication and the publication record

### 7.1 When the owner publishes

| Trigger (`trigger`) | When |
|---|---|
| `idle` | 10 s after the last accepted change, if the text differs from the store state |
| `max` | 60 s after the first accepted change not yet published, while changes keep arriving |
| `leave` | When the last participant leaves |
| `pin` | Before a transfer, a backup, a take-out, a snapshot or a Git-bridge pin reads the store; the pin waits for it (§7.7) |
| `plan` | Before a step that depends on a live step runs (§6.6), and for a submit with `publication: "wait"` |
| `rename`, `delete` | Before a rename or a delete of the note (§6.7) |
| `close` | When the note becomes ineligible or a person ends live editing |
| `drain` | When a drain begins (§10.4) |

The idle and maximum times are `describe.live.publication_idle_ms` (default 10,000) and `publication_max_ms` (default 60,000).
They are **hypotheses**: each publication of a database store is a vault revision
([Storage §4](pkf-0.18-storage.md)), and the defaults are to be benchmarked against store growth, head contention and
fairness under concurrent writers ([Live 1 §7](../engine/live-1.md)). An owner MAY publish more often than the maximum
requires, and MAY wait longer than the idle time when it groups publications (§7.6); it MUST NOT let accepted changes
go unpublished for longer than `publication_max_ms` except while a hold applies (§7.5).

### 7.2 The procedure

```
publish(document D):
 1. Take H, the canonical heads, and T, the text there. Let N = the UTF-8 bytes of T, X = the store state's raw
    digest, R = the vault revision the store state was read at.
 2. If sha256(N) == X: a verified no-change publication. Write a publication record with no_change: true and the
    current vault revision, mark publication: "done" on every pending step receipt whose change H contains, set the store
    state's heads to H, and stop.
 3. If T contains U+0000: hold (publication-held, reason nul) and stop.
 4. Journal the intent: document, generation, publication id, H, sha256(N), X, R.
 5. Submit a checked single-file update of the note: document = N, base {raw_hash: X}, actor
    process:plainkeep-live, presenting the owner's path term and the store authority, through the store's publication
    protocol (Storage §4). On a store that supports it, the publication record (§7.3) is written in the same
    transaction as the revision.
 6. On the outcome:
    - applied: write the publication record (if not already written in step 5), make (sha256(N), H) the store state,
      complete the publication's receipt, and mark publication: "done" (with `published`) on every step receipt whose change H contains;
    - contested, precondition-failed: the store holds Y ≠ X. Hand Y to Replication as a whole-file input from the
      store (§8.2), apply its result by §8, then start again from 1;
    - held, target-unavailable (the path is missing): hold (publication-held, reason target-missing), tell participants.
      A person restores the note (the next publication is then a create with document N) or ends live editing;
    - refused, term-stale: this instance is no longer the owner; stop (§10.1);
    - unknown: recovery settles it from durable evidence (§10.2).
```

- **A publication writes the whole state at `H`**: every accepted change and every applied edit. Nothing chooses
  among changes.
- **A publication is never refused for validity.** The text is what people typed; refusing it would leave the vault
  behind the people. Faults it carries are reported, as for any writer ([Operations §5](pkf-0.18-operations.md)), and
  validation of submitted edits happens when they are applied (§6.2). Only the byte check, the terms and the holds of
  §7.5 stop a publication.
- **Receipts complete even with nothing to write**: step 2 completes every pending receipt the
  heads cover.
- **What a publication proves.** The stored bytes are exactly a state of the document, at known heads, and, through
  the precondition, were never written over a change the owner had not merged.

### 7.3 The publication record

Every publication, including a no-change publication, has a publication record: a canonical JSON object
(RFC 8785 canonical JSON) kept in the owner's working store and, in a database store,
committed in the publication's own transaction ([Storage §4](pkf-0.18-storage.md)).

```json
{"pkf_publication": 1,
 "id": "lpub_k3q7d2mzx5wb4cnae6ra2yjv7t",
 "vault": "vlt_handbook", "store_id": "st_8m2k4q…", "store_generation": 4,
 "document": "ld_q4m2x7c3k5tb6nz2wd7ra3yjv4", "generation": 3, "seq": 118,
 "path": "Projects/Roof.md", "record_id": "pk_q3m7c2xw5kaxrt2bn4dz",
 "owner": {"instance": "own_eu1_3", "term": 31},
 "trigger": "idle",
 "accepted_frontier": ["4d02b1…8e6a", "91ce07…3b1d"],
 "heads": ["4d02b1…8e6a"],
 "visibility_digest": "sha256:0f6e…91aa",
 "base_raw_hash": "sha256:4be1…c07a", "base_heads": ["5c20aa…19be"],
 "published_raw_hash": "sha256:9a4e…5f12",
 "no_change": false,
 "vault_revision": {"store_id": "st_8m2k4q…", "generation": 4, "sequence": 2207, "publication_id": "pub_…"},
 "published_at": "2026-12-13T09:14:08Z",
 "actors": [{"actor": "human:anna", "changes": 41},
            {"actor": "agent:claude-fable-5.2", "changes": 1, "steps": ["pkf-step:3f9a0c…e271"],
             "runs": ["run-8z2k"]},
            {"actor": "outside:git", "changes": 1}],
 "inputs": [{"source": "git", "delivery": "dlv_…", "from": "sha256:4be1…c07a", "to": "sha256:6d1c…aa03"}],
 "receipts": ["rcpt_…", "rcpt_…"],
 "effects": []}
```

| Member | Meaning |
|---|---|
| `id` | `lpub_` and 26 base32 characters (as §2.4). Unique per vault |
| `vault`, `store_id`, `store_generation`, `document`, `generation` | The document reference and generation (§2.4) |
| `seq` | The document's publication counter, contiguous from 1 across generations |
| `path`, `record_id` | The published record's identity: path at publication, and id when it has one |
| `owner` | The owner instance and the **authority term** it published under |
| `accepted_frontier` | The acceptance frontier at publication. Accepted changes outside `heads` are not in this publication |
| `heads` | The document heads whose text was published |
| `visibility_digest` | The canonical visibility policy digest (§7.4) |
| `base_raw_hash`, `base_heads` | The store state the publication replaced |
| `published_raw_hash` | The SHA-256 of the published bytes. Equals `base_raw_hash` when `no_change` |
| `vault_revision` | The revision that published it ([Storage §2](pkf-0.18-storage.md) fields). For `no_change`, the current revision |
| `actors` | Every PKF actor whose changes lie between `base_heads` and `heads`, once each, sorted by actor string, with the change count, step references and run ids of submitted edits among them |
| `inputs` | Whole-file inputs merged between the two heads (§8), with source, delivery id and digests |
| `receipts` | The step and request receipts this publication completes |
| `effects` | Effect receipts the publication carries ([Operations §9](pkf-0.18-operations.md)); empty for a text publication |

**Acknowledgement versus publication.** An acknowledged change is in the vault exactly when some publication record's
`heads` include it. `status` of a live step reports `publication: "pending"`, `"done"` (with `published`: the publication id and its vault revision) or
`"held"` (with the hold's reason).

**Git trailers.** The Git bridge turns each publication record's `actors` into commit trailers by
[Hosts §3](pkf-0.18-hosts.md) (*Commits as provenance*); `outside:…` actors get no trailer.

### 7.4 The canonical visibility policy

What a document's text "is" at given heads depends on which changes a replica shows. Automerge can now hide an
author's changes after a write frontier from one replica's view without changing the document's heads
(`maskAuthor`, `revealAuthor`; [This Month in Automerge, November 2026](https://automerge.org/blog/2026-november/)).
Heads alone then no longer identify the text being reviewed or published.

- The **canonical publication view** is the document's text at the given heads with **no masking**. Replica-specific
  masking is prohibited in the canonical view: the owner MUST NOT publish, preview for approval or review a branch from
  a masked view.
- The **visibility policy** is the canonical JSON `{"pkf_visibility": 1, "masks": []}`. Its digest is the SHA-256 of
  its canonical bytes, written `sha256:<hex>`. In 0.18 `masks` MUST be empty; every publication record, preview and
  branch review binds this digest.
- A future version that admits masks MUST pin each mask (author, write frontier) in the policy, and MUST verify that
  the published raw hash equals the masked text at the heads.

### 7.5 Holds

A publication can be held, and a held publication can stay held indefinitely; acceptance stands meanwhile.

| `publication-held` reason | Clears when |
|---|---|
| `nul` | No U+0000 remains in the text |
| `target-missing` | The note reappears, a person restores it, or live editing ends |
| `publication-ambiguous` | A person resolves the proposal of §10.2 |
| `draining-blocked` | The drain's packaging completes (§10.4) |
| `store-unavailable` | The store accepts writes again |

Participants and `status` show which accepted changes are not yet published and why.

### 7.6 Grouping and fairness

An owner MAY group the publications of several documents of one vault into one store publication (one revision) when
the store supports atomic multi-entry publication ([Storage adapters §3](../engine/storage-adapters-1.md)); each
document still gets its own publication record naming the shared revision. Head contention with unrelated writers is
the store's: it revalidates the read set and retries ([Storage §4](pkf-0.18-storage.md)); a publication is never
`contested` because another path changed. An owner MUST NOT hold the store's publication step while it waits on
participants, and MUST serve its documents' publications fairly (no document's trigger waits behind another's
repeated triggers for longer than `publication_max_ms`).

### 7.7 Pins, backups and other readers

- A pin (a transfer, a backup, a take-out, a snapshot, a Git-bridge pin) waits for each open document's publication,
  up to its own deadline. A document whose publication is held makes the pin report `publication-held` for that note; the
  pin then holds the note's last published bytes. A backup or a take-out holds published states only and says which
  notes were ahead (§10.7).
- A client that also keeps a local folder writes the note's file only from published states, through its own checked
  write.

## 8. Inputs from outside

### 8.1 What can change a document, and how

| Input | Arrives through | Treatment |
|---|---|---|
| Native changes from an admitted participant | The sync transport | Admitted by §4.3 and merged by the CRDT, keeping their causal identity |
| A checked Operations edit with an established live base | Operations, routed to the owner | Narrow validated splices by §6, preserving the request's consent conditions |
| A whole file with a **proven base** | [Replication](pkf-0.18-replication.md) | A conservative three-way text merge against the current text, applied as **one** checked live change (§8.3) |
| A whole file with an **uncertain base** | Replication | Preserved as a proposal; the document is not changed (§8.4) |
| Binary content, invalid text, ineligible bytes, or an uncertain structural overlap | Replication | Both versions kept for explicit resolution (§8.5) |

**Collaboration never infers causality for a file snapshot.** It does not choose a base by nearness, does not
classify bytes as an echo by equality, and does not fork at heads it guesses. Whole-file
inputs reach a document only through Replication, which owns change detection, delivery identity, echo recognition and
base proof ([Replication §§3–4](pkf-0.18-replication.md)).

### 8.2 The whole-file input

Replication hands the owner one **whole-file input** per changed path:

| Member | Meaning |
|---|---|
| `delivery` | Replication's delivery id. The owner applies each delivery at most once (journaled, §4.7) |
| `path`, `document`, `generation` | The live note and the document the input is for |
| `bytes` | `Y`, the new file bytes (or their raw hash and a way to read them) |
| `source` | Where it came from: `git`, `sql`, `folder`, `replica`, `obsidian`, `script`, `store` or `unknown`, optionally `.` and a detail (`replica.laptop`) |
| `base` | `{"status": "proven", "raw_hash", "publication": "<publication id>"}`, or `{"status": "uncertain", "candidates": [...]}`, each candidate as [Replication §6](pkf-0.18-replication.md)'s version-proposal entries (`base`, `origin`, `outcome`, `result`) |
| `evidence` | Replication's proof or the reason it could not prove one ([Replication §4](pkf-0.18-replication.md)) |

A base is **proven** only as Replication defines it: the writer's own evidence of the state it started from (a Git
parent blob, a replica's acknowledged base, a bridge's loaded-from digest, an independent SQL publication's parent
revision), matched to a publication record of this document. A base that is proven but whose publication's heads are
no longer retained (§10.6) is still proven: its bytes are in the store by digest.

### 8.3 A proven base: merge against the current text

```
apply_input(input I with proven base B_d) to document D:
 1. If sha256(Y) == the store state's raw hash: nothing to merge (Replication already acknowledged it); stop.
 2. Read B, the base bytes (the published bytes of digest B_d), and C, the current text at heads H_c.
 3. Compute M with Replication's conservative three-way text merge of (base B, ours C, theirs Y)
    (Replication §4): byte spelling, BOM and line terminators preserved; no UTF-8 sequence split; no conflict
    markers in YAML; the header and affected selectors revalidated.
 4. If the merge is not clean (an overlap, an uncertain structural change, or a header the merge newly breaks by
    §6.9): treat the input as unresolved — §8.4 with candidates [B], reason "overlap". Stop.
 5. Splice C → M (§6.3 rules) and apply it as ONE change at H_c under the actor id mapped to outside:<source>,
    with the message "pkf-input:<delivery>". Persist and journal it (§§4.4, 4.7).
 6. Verify: the text at the change's heads equals M.
 7. If the input arrived at the store (source store/sql/git/folder on the store itself), Y is what the store holds:
    the store state becomes (sha256(Y), heads of a fork at H_c with C → Y applied) only if M == Y; otherwise the
    store state stays Y's digest with heads null, and the next publication writes M with base Y.
 8. Report outside-edit-merged to participants and in the next publication record's inputs (§7.3). Check overlaps
    with changes accepted while the merge ran (§6.8).
```

- **A deliberate restore is an edit.** Bytes equal to an older publication, arriving with a proven base that is the
  latest publication, merge as a revert of the changes since that older state; accepted changes made after the base
  survive where they do not overlap.
- Step 7 keeps the store state honest: the next publication's precondition is always the bytes the store actually
  holds.

### 8.4 An uncertain base: a proposal

An input whose base Replication cannot prove, or whose proven-base merge is not clean, never changes the document. The
owner (or Replication, when no document is open) writes a proposal ([Operations §6](pkf-0.18-operations.md)) with
reason `outside-edit-unbased` and one step: an `update` with `document` set to `Y`, based on the current store state,
and with the candidates and their reasons shown to the reviewer ([Replication §6](pkf-0.18-replication.md)). The
document keeps going. The bytes `Y` stay where Replication found them (a replica keeps them in its folder; at the store
they are the current bytes, so publication holds with `publication-ambiguous` until a person decides, §7.5). A person
then accepts (the proposal's text is applied to the live text as a `document` replacement by §6.4, reported
`merge-coarse`) or rejects (the next publication writes the live text over `Y`, with `Y` as its base).

### 8.5 Binary, invalid or ineligible bytes

- **In a replica's folder**, Replication keeps the file and carries it as a whole-file proposal; the document is not
  touched.
- **At the store itself** the bytes are already the vault's, and a writer outside plainkeep is never refused. The
  owner holds publication, retires the document (`live-ineligible` with the reason of §3.1), and, if accepted changes
  were not yet published, writes a proposal with reason `live-retired` whose one step is an `update` with `document`
  set to the live text and base the new bytes' raw hash, so a person chooses between them.

## 9. Branches and review

### 9.1 Branches

A **branch** is a fork of a document on which an author's changes wait for a person: shown as a merged preview, then
merged whole or discarded, in the manner of [Patchwork](https://www.inkandswitch.com/patchwork/notebook/). A branch is
how an agent makes a larger change, how a `contributor` edits a live note, and how a proposal is carried on a live
note.

```json
{"pkf_ops": 1, "op": "branch_open", "actor": "agent:claude-fable-5.2",
 "target": {"path": "Projects/Roof.md"}, "base": {"heads": ["0b8e4c…a1f2"]},
 "summary": "Restructure the log into phases", "run": "run-8z2k"}
```

```json
{"pkf_ops": 1, "op": "branch_open", "valid": true, "outcome": "applied",
 "result": {"branch": "lbr_4kcn7tyq2wzp9xb3mvr8sldf6h", "document": "ld_q4m2x7c3k5tb6nz2wd7ra3yjv4",
            "generation": 3, "path": "Projects/Roof.md",
            "base_heads": ["0b8e4c…a1f2"], "heads": ["0b8e4c…a1f2"],
            "base_raw_hash": "sha256:77c3…02bd", "raw_hash": "sha256:77c3…02bd", "reused": false},
 "diagnostics": []}
```

- A branch id is `lbr_` and 26 base32 characters (as §2.4). The owner creates the branch as a fork of the document's
  current generation at the base state (the current heads when `base` is omitted), so the two share history and can be
  merged. It is recorded in the document record.
- **One open branch per author, note and run.** A `branch_open` (or a routed edit, §§5.3, 9.2) for an author that
  already has an open, unproposed branch of this note in the same run (or with no run) reuses it (`reused: true`),
  instead of making one branch per submit or per save.
- Opening a branch on a closed note opens the document (§4.2).
- A branch belongs to its author and its note. Everyone who may read the note sees it and its preview.
- A branch is working state: never published, never in the vault; it travels only as a proposal (§9.3) or in a
  history export (§11.2).

### 9.2 Editing on a branch

A `preview` or `submit` with `branch` set applies the edit to the branch by §6.2, reading "the document" as the
branch. Its result is `applied` and carries no `publication`: a branch is never published. A `read` with `branch` set
returns the branch's text with `live.branch`. A participant with the `branch` role edits its own branch through the
sync transport; admission (§4.3 step 5.b) refuses its changes to anything else.

A submit to the live text by a caller whose role is `contributor`, or by an agent in `branch` mode, is applied to the
caller's open branch (opened if needed) and reported `live-edit-branched`. It becomes a proposal only when the author
proposes the branch.

### 9.3 Proposing a branch

`branch_propose` writes a proposal file ([Operations §6](pkf-0.18-operations.md)) with reason `branch`, binding the
branch's current heads (or `heads` named in the request). Its result is `proposed`, with the proposal's uid. The
author MAY keep editing the branch: changes after the proposed heads are not part of that proposal (`branch-moved`).
Proposing again writes a new proposal that withdraws the earlier one.

The proposal record's **`branch` member** (this part defines it; Operations owns the file around it):

| Member | Meaning |
|---|---|
| `document`, `generation` | The document id and generation the branch forks |
| `branch` | The branch id |
| `path` | The note's path when proposed. The applier follows the document if the note was renamed |
| `base_heads`, `base_raw_hash` | The document state the branch was forked at, and its text's raw hash |
| `heads`, `raw_hash` | The branch heads this proposal binds, and the raw hash of the branch's text there |
| `text` | The branch's text at `heads`: a bytes object or a payload reference ([Operations §6](pkf-0.18-operations.md)) |
| `visibility_digest` | §7.4 |

The record's `batch` holds the branch's **steps**: a plan on the one path, each step `after` the previous one with
base `{"from_step": …}` (the first with base `{"raw_hash": base_raw_hash}`), in the order made on the branch. A
step submitted through Operations is recorded as its resolved edit, rebaseable where it was; text typed on the branch
between two submitted steps is folded into one `update` step with `document` set to the branch's text after it. The
steps make the proposal usable without the document (§9.6). The proposal file renders one `diff` of the whole note
from the base text to the branch text. 0.17's hunk list and hunk ids are removed (§9.7).

### 9.4 Review

A person reviews a branch proposal on a surface that shows the **merged preview**: the document's current text at
heads `L_r` with the branch at `heads` merged in, as a diff from the current text. The preview names `L_r`, the
branch heads, the merged text's raw hash `d_A`, the overlaps with live changes since `base_heads` (§6.8) and the
visibility digest. `review` (a catalog operation, [Operations §8](pkf-0.18-operations.md)) returns this preview for a
proposal uid.

**A branch proposal does not go stale mechanically**: a CRDT merge needs no byte precondition. It can go stale **in
meaning**: a week-old restructure merges cleanly into text that has moved on. So the merged preview is always computed
against the current text, and when the overlap check fires, the surface MUST show the overlapping lines and MUST
show the overlapping lines; acceptance binds the merged result (§6.5).

### 9.5 Accepting: whole-branch merge

Acceptance is a person's act ([Operations §6](pkf-0.18-operations.md)): no MCP tool and no agent accepts or rejects.
A person needs the `editor` role on the note. The acceptance binds the proposal uid, the branch heads (which MUST equal
the record's `heads`), and the reviewed preview as its approval result (`d_A`, `L_r`) with the visibility digest; one
that does not match is `refused` with `acceptance-mismatch`. The owner carries it out:

| At apply time | What happens |
|---|---|
| The document and the branch exist in the same generation | Merge the branch, at the reviewed heads, into the document, under the approval binding of §6.5: only when the merged result's raw hash is the approved `d_A`; otherwise the merge is not made; Operations' `approval-stale` applies ([Operations §6](pkf-0.18-operations.md)) |
| The note was renamed | Follow the document to its new path |
| The document was retired, the branch is missing, or the generation changed | Apply the record's steps as an ordinary proposal by [Operations §6](pkf-0.18-operations.md) (rebaseable steps rebase, others are stale) |

- **Idempotent.** Merging the same branch heads twice adds nothing: the branch's changes are already in the
  document. A retry after a crash between the merge and the outcome record finds the heads present and writes the
  outcome.
- The branch's changes keep their own actors, so the next publication attributes them to the branch's author (§5.4).
- The result is `applied` with `publication: "pending"`. The outcome record's `merge` member is Operations'
  (`{mode: "whole", heads_before, heads_after, result: {raw_hash}, actor, via}`), with the overlaps of §6.8. After a
  merge, the branch is closed.
- An acceptance that names hunks is refused with Operations' `hunk-unsupported` (§9.7).

### 9.6 Discarding and listing

`branch_discard` by its author discards a branch that has no pending proposal. A proposed branch is discarded by a
person's `reject` or by its author's withdrawal. A discarded or merged branch is retired: kept under the retention of
§10.6, never merged again.

`branches` lists the branches of a note, or of every note the caller may read:

```json
{"branch": "lbr_4kcn7tyq2wzp9xb3mvr8sldf6h", "document": "ld_q4m2x7c3k5tb6nz2wd7ra3yjv4", "generation": 3,
 "path": "Projects/Roof.md", "author": "agent:claude-fable-5.2", "run": "run-8z2k",
 "summary": "Restructure the log into phases", "base_heads": ["0b8e4c…a1f2"], "heads": ["7a01c2…e93b"],
 "state": "proposed", "proposal": "pkp-4h7qz2mxk3cw5tbn6rda2yjv7e"}
```

`state` is `open`, `proposed`, `merged` or `discarded`.

### 9.7 Hunk acceptance (deferred)

Accepting part of a branch is not in 0.18. It may return only with: a durable per-hunk idempotency
mark (a change message that a retry finds and refuses to repeat); an accepted-region identity, so a re-proposed branch
does not offer merged hunks again; and a rule for later branch edits to an accepted region (closing the branch after
any partial accept, and reopening the remainder as a fresh branch from current heads). Until then a person who wants
part of a branch asks for, or makes, a new branch with that part.

## 10. Recovery, restore and generations

### 10.1 Losing the owner

An owner can be lost without knowing it: a crash, a partition, a frozen process.

1. A successor instance acquires the path's term with a higher term (`recovering`). From then the store refuses the
   old owner's publications (`term-stale`); if the old owner still runs, it stops at its next publication or
   admission.
2. The successor loads the document from the working store. Every acknowledged change was persisted before
   acknowledgement (§4.4), so none is lost. Participants reconnect; changes they hold that the successor lacks are
   admitted by §4.3 (accepted ones arrive again as duplicates and are dropped at step 3).
3. The successor settles an open publication intent by §10.2.
4. It enters `open` (or `closing`). Requests held with `session-unavailable` resume with fresh checks.

While `recovering`, participants keep editing their local copies; their changes are admitted when the successor
serves them.

### 10.2 Settling an interrupted publication

Recovery decides from **durable publication evidence**, never from distance between texts:

| Store | Evidence | Settlement |
|---|---|---|
| Database store | The publication record committed in the revision's transaction (§7.3); the store's receipt for the publication id | Record present: the publication committed; complete it. Absent and the revision absent: it did not commit; retry from §7.2 step 1 |
| Folder store | The journaled intent (expected base `X`, expected bytes digest `N`), the store's own write receipt or custody evidence for that write ([Storage §4](pkf-0.18-storage.md)) | The path holds `N` and the write receipt exists: committed. The path holds `X` and no receipt: not committed; retry. **Anything else is ambiguous**: the bytes `Y` may sit on top of the publication or replace it |

An **ambiguous outcome is held**: the owner records the publication as `unknown`, holds publication of the note
(`publication-held`, reason `publication-ambiguous`), and hands `Y` to Replication as a whole-file input with an uncertain
base whose candidates are `X` and `N` (§8.4). A person decides. The owner never merges `Y` against a base it chose,
which is how 0.17's recovery could replay a published insertion twice.

### 10.3 Pending receipts

Every step receipt applied to a live note stays `publication: "pending"` until a publication record's heads include its
change; a no-change publication completes them too (§7.2 step 2). A receipt whose change can no longer be published
(the document was retired with the change unpublished) is completed with `publication: "held"` and the proposal that
carries the text.

### 10.4 Moves and drains

A move of the store ([Transfer §3](pkf-0.18-transfer.md)) drains live inputs before its final pin:

1. On the source's `draining`, every open document enters `draining`: participants' connections become read-only
   (their changes are rejected with `live-draining`, and clients keep them as drafts), Operations edits to live notes
   are `held` with `live-draining`, and a `drain` publication runs.
2. When every document's final publication committed, Transfer pins the source revision and freezes.
3. A document whose final publication is held, or whose clients hold rejected drafts the owner learns of, is
   **packaged**: its unpublished accepted text is written as a proposal with reason `live-retired` into the vault
   before the pin, or listed in the transfer's unresolved-work report ([Transfer §8](pkf-0.18-transfer.md)). Nothing
   accepted is left behind silently.
4. On `moved`, every document of the source is retired (§2.7). The destination starts with no documents; documents
   open there on demand with new ids. A participant still connected to the source is told the document is retired
   and where the note now lives; its drafts follow §10.7.
5. On `cancelled`, documents leave `draining` and return to `open`.

### 10.5 Restores and store generations

A restore, a point-in-time recovery or a deliberate fork starts a **new store generation**
([Storage §2](pkf-0.18-storage.md), [Transfer §7](pkf-0.18-transfer.md)). Every document of the old store generation
is retired by the restore:

- Participants, browsers, apps and replicas that still hold later changes of a retired generation are **quarantined**:
  their connection is refused, and their changes are inputs naming a retired store generation, which
  [Transfer §7](pkf-0.18-transfer.md) quarantines (`generation-retired`); they are never admitted into a document of
  the new generation.
- A quarantined client keeps its local copy. It MAY submit its text as a whole-file input through Replication; whether
  its base is proven against the new generation is Replication's question, and in general it is not (the restored
  generation does not contain the client's base), so it becomes a proposal (§8.4). A restore is never silently undone
  by returning work.
- The same holds for a transfer destination and for a vault imported from a history archive: importing never
  reconnects old participants (§11.2).

### 10.6 Document generations, compaction and retention

A document's history grows with every keystroke. The owner bounds it by starting a **new document generation**: a new
engine document whose genesis inserts a chosen text, with no history from earlier generations.

| Reason | Genesis text | Condition |
|---|---|---|
| Compaction | The store state's text | The document is `closed`; no branch or pending branch proposal bases on it; no step's publication is pending; the last publication equals the store's bytes; its oldest change is older than the retention period |
| A clean generation for a restricted share (§11.2) | The current text, published first | An administrator, or the sharing service, asks for it |
| Administrative reset | The current text, published first | An administrator asks for it |

Switching generations is one transaction of the document record: `generation` + 1, the new engine document, the old
generation recorded as retired with its grace period. During the **grace period** a client that connects to the old
generation is told the new one; changes it made beyond the old generation's last published heads are not admitted
into the new generation (they have no causal relation to it) — the client submits its text as a whole-file input
whose base is the last publication it holds, which Replication can prove from the old generation's publication record
(§8.2), so it merges by §8.3 or becomes a proposal. A client's unaccepted work is never discarded.

**What retention MUST keep**, within a generation: the heads of the store state and of every publication for at
least the retention period; the base heads of every open branch and pending branch proposal; every change made for a
step whose publication is pending. Publication records are kept for at least the publication history window, across
generations. The default periods (keystroke history, publication history window, grace period) are
[Live 1 §6](../engine/live-1.md)'s, all `staged`. How the pinned stack deletes an old generation's storage is
[Live 1 §6](../engine/live-1.md)'s; a store's collector treats every retained generation's objects as live
([Storage §6](pkf-0.18-storage.md)).

### 10.7 Drafts and what a take-out says

- **Drafts.** A client's unaccepted local changes (rejected, quarantined, made while revoked or offline) are a draft
  on the client. A `live-client` MUST let the person export a draft as text (a file the person chooses), and MAY
  submit it as a whole-file input or a branch where the person's role allows.
- **A take-out** ([Transfer §8](pkf-0.18-transfer.md)) carries published bytes. It reports, per live note: accepted
  changes not yet published and why (a hold), open and pending branches, and retired documents with unpublished
  text. **Draft recovery** (the unpublished text of each such note, as proposal files or a separate folder) is offered
  separately; **history** only by §11.2.

## 11. Authorization and history

### 11.1 Server-mediated authority

In 0.18 the owner is the authority: it authenticates connections, validates changes before admission (§4.3), and
reads every document (it publishes them, indexes published bytes, and runs agents). Documents are therefore not
end-to-end encrypted. A cryptographic multi-party access layer (Keyhive) is a separate later capability, watched in
[Live 1 §8](../engine/live-1.md); nothing here depends on it.

### 11.2 Current text is not history

- Reading a document's current text does not authorize reading its CRDT history, which holds deleted text and
  everyone's keystrokes. History (a document's changes, a history export, an `.automerge` file) needs the separate
  `raw-history` capability ([Policy 1 §3](../engine/policy-1.md)), and a history export needs stronger consent than a
  take-out.
- **A restricted share** (a principal who may read the current text but not its history, or not the whole history)
  gets a **clean document generation** (§10.6) or a separately projected working document; it never receives a
  document with unrestricted history on the assumption that the client shows only the current text.
- A history export ([Transfer §8](pkf-0.18-transfer.md)) carries, per document, the document record copy (§2.5), the
  engine document of each exported generation, its heads, path and source digests, and its branches. It is verified
  against the pinned revision, and changes after that revision are marked as later. **Importing it never reconnects
  old participants**: imported documents are retired generations of a retired store generation (§10.5).

### 11.3 Attribution is a record

An authenticated connection is not proof of the author of every change it carries. Admission (§4.3 step 5.a) refuses
a change whose actor is not the connection's assigned actor, so in server-mediated operation each change was at least
delivered by the principal its actor maps to; it does not prove that a person, rather than their software, typed it.
Attribution in publication records and Git trailers is a record, like every PKF actor. Signed authorship, as
Automerge's author provenance and Keyhive may provide, is watched ([Live 1 §8](../engine/live-1.md)).

### 11.4 Shares and documents

Sharing ([Policy 1 §6](../engine/policy-1.md)) decides which principals may join which documents. Joining needs read
access to the whole note; a share that withholds part of a note cannot be served as a document. A dynamic share whose
membership changes closes connections that lose access (§5.5).

## 12. Offline commitments

A hosted or local application that edits live notes may call itself **local-first** only when it meets all of these,
demonstrated by the `offline:local-first` profile of its `live-client` claim (§13.1):

1. **Readable without the service.** Authorized local data (published notes the person may read, and their own local
   copies of documents) is readable with the service unreachable.
2. **Offline changes survive restart.** Changes the person was permitted to make while offline are stored durably on
   the device and survive a restart of the app and the device.
3. **Three kinds of done are visible.** The interface distinguishes locally durable, accepted by the owner, and
   published into the vault (§1.2), per note.
4. **Reconnection never silently discards pending work.** Changes the owner rejects or quarantines remain a draft the
   person can see and export (§10.7).
5. **A revoked participant can recover their own draft** where policy permits: their unaccepted changes stay on their
   device and can be exported.
6. **Revocation is honest.** It prevents further access to the service; it cannot erase copies made earlier, and the
   application says so.

An application that meets these may claim `live-client` with profile `offline:local-first`. One that only offers a download
of the vault is **portable**, not local-first.

## 13. Claims and diagnostics

### 13.1 Claims

| Claim | An implementation that claims it |
|---|---|
| `live-authority` | Runs a document owner: admission before canonical persistence (§4.3), durable acceptance before acknowledgement (§4.4), one logical owner per document under the store's terms (§4.1), Operations edits as splices (§6), publication records (§7), whole-file inputs only through Replication (§8), whole-branch review (§9), recovery from durable evidence (§10), the authorization rules of §11. Requires `records-write` with Operations level 2 (profile `operations:level-2`, [Conformance §2](pkf-0.18-conformance.md)), and `store-folder` or `store-database`; whole-file inputs require `replica-folder` or the store's own change feed |
| `live-client` | Implements a participant: the client rules (§3.4), each editor binding it ships qualified by §3.3, reset after rejection (§4.5), drafts (§10.7). Requires `records-read`: a client never writes the vault; the document owner publishes. Profile `offline:local-first` adds §12; profiles `binding:<editor>@<version>` name its qualified bindings |

```yaml
claims:
  - claim: live-authority
    spec: "collaboration 0.18"
    limits:
      - {id: index_units, value: utf16}
      - {id: max_text_bytes, value: 2097152}
      - {id: publication_idle_ms, value: 10000}
      - {id: publication_max_ms, value: 60000}
      - {id: stack, value: "<Live 1 §2 stack id>"}
    implementation: {name: plainkeep-live, version: 0.1.0}
  - claim: live-client
    spec: "collaboration 0.18"
    profiles: ["offline:local-first", "binding:codemirror6@6.38"]
    limits:
      - {id: binding, value: "codemirror6-pkf@1 on web Chrome 131+ (cr, bom)"}
```

Claim records are [Conformance §6](pkf-0.18-conformance.md)'s. This part defines two profile kinds: `offline:` (only
`offline:local-first`, §12) and `binding:<editor>@<version>`, one per editor version a binding is qualified for
(§3.3). Its limits are `{id, value}` objects with the ids above and those of §4.6. A claim without runner evidence is a
statement of intent and says so.

### 13.2 `describe.live`

An owner's `describe` carries `live`: `stack` (Live 1 stack id), `index_units`, `publication_idle_ms`, `publication_max_ms`,
`limits` (§4.6), `visibility` (the policy and its digest, §7.4), `roles` (the live role per Policy role, §5.2),
`agent_modes`, `transport` (how to reach the sync endpoint).

### 13.3 Codes this part owns

Effect: **refuse** means the step is not applied (`refused` or `contested`, as the outcome column says); **hold**
means it is not applied now (`held` or `proposed`); **report** means it is reported and does not stop anything.

| Code | Severity | Effect | Outcome | Meaning |
|---|---|---|---|---|
| `live-ineligible` | error | refuse | refused | The note cannot be live (§3.1): `details.reason` is `not-utf8`, `nul`, `too-large`, `not-a-note`, `bundle-member`, `system-path` or `representation`. Also reported when an input or growth ends live editing of a note (§8.5) |
| `live-bind-unsupported` | info | report | — | An editor view is not bound, or a binding was suspended: `details.reason` is `cr` (the binding lacks `cr` and the text has a CR), `unqualified` (no qualified row for this editor, version and platform), `non-user-transaction`, `view-changed`, `role` (the principal lacks `edit`), or `file-written` (§3.3). The person edits without the binding; a divergent buffer is a draft |
| `live-document-unavailable` | info | report | — | A client cannot load the document (offline and never fetched); the note is shown as its published file until it can (§12) |
| `live-change-rejected` | error | refuse | — | A participant's change failed admission (§4.3): `details.reason` is `actor`, `role`, `shape`, `encoding`, `too-large`, `limit`, `missing-dependency`, `draining`, `retired` or `revoked`; `details.changes` lists the hashes. The connection must reset (§4.5) |
| `live-generation-retired` | warning | refuse | — | A client connected to, or sent changes for, a retired **document** generation (§10.6); it is told the current generation and submits its unaccepted text as a whole-file input. A retired **store** generation is Transfer's `generation-retired` (§10.5) |
| `live-draining` | warning | hold | held | The document is draining for a move or an administrator's stop; participant changes are refused and Operations edits held (§10.4) |
| `live-edit-branched` | info | report | applied | The edit was applied to the actor's branch, not the live text: a contributor, an agent in `branch` mode, or an agent's non-rebaseable edit during human editing (§§5.3, 9.2) |
| `merge-coarse` | warning | report | applied | A `body` or `document` replacement was applied as a text diff and merged, not as a captured edit; concurrent changes survive but may interleave (§6.4) |
| `merge-overlap` | warning | report | applied | A merged edit, branch or input changed a line a concurrent change also changed; `details.lines` numbers them in the merged text (§6.8) |
| `outside-edit-merged` | info | report | — | A whole-file input with a proven base was merged into the live text as one change by `outside:<source>` (§8.3) |
| `header-merge-invalid` | warning | hold | held | A merge, or concurrent typing, produced a header Files makes read-only, or lost the header, where neither side had that fault; structured edits hold; typing and publication continue (§6.9) |
| `publication-held` | warning | hold | held | Publication cannot proceed: `details.reason` is `nul`, `target-missing`, `publication-ambiguous`, `draining-blocked` or `store-unavailable` (§7.5). Reported to participants, on `publication: "wait"` submits at their deadline, and by pins |
| `session-unavailable` | warning | hold | held | The document's owner was lost or ownership is moving; the request resumes when the document is open (§10.1) |
| `live-retired` | warning | hold | proposed | Accepted changes reached a retired document or could not be published before retirement; they were written as a proposal (§§2.7, 8.5, 10.4) |
| `branch-unknown` | error | refuse | refused | No branch with that id, a branch the caller may not see, or a branch of another generation (§9) |
| `branch-moved` | info | report | — | The branch has changes after the heads a proposal binds; only the proposed changes were merged (§9.3) |
| `live-plan-refused` | error | refuse | refused | An atomic plan or batch contains a step on a live note (§6.6) |

**Codes of other parts that this part acts on.**

| Code | Part | What happens here |
|---|---|---|
| `term-stale` | Operations | A former owner's publication or admission is refused; it stops (§10.1) |
| `precondition-failed`, `self-precondition-failed`, `target-changed`, `preview-stale`, `approval-stale`, `acceptance-mismatch`, `hunk-unsupported`, `not-permitted`, `review-required` | Operations | As §§6.2, 6.5, 9.5 |
| `generation-retired` | Transfer | Changes from a retired store generation are quarantined (§10.5) |
| `header-read-only`, `boundary-disputed` | Operations | Header and body edits held as for any file (§6.2) |
| `fence-disputed`, the header read-only diagnostics of App. H, `invalid-utf8` | Files | Inputs to `ok(t)` (§6.9); `invalid-utf8` makes a note ineligible (§3.1) |
| `outside-edit-unbased` | Replication | The input's base is uncertain or its merge is not clean; it is a proposal (§8.4) |
| `host-unmeasured` | Hosts | A binding row is not measured for the running editor version (§3.3) |

### 13.4 Retired codes

`flush-unauthorised`, `live-document-duplicate` and `carrier-overlap` (Capabilities 0.17) are retired with
cross-member live replication (§1.4). They are not reused.

### 13.5 Vectors

All **staged** (`vectors/collaboration/`; specified from the pinned stack's documentation, not yet run):

- **round trip**: for each byte fixture of Files App. H (BOM, CRLF, lone CR, no final newline, astral-plane
  characters, combining marks), bytes → document → publication gives the same raw hash;
- **eligibility**: invalid UTF-8, U+0000, 2 MiB and 2 MiB + 1 byte, a bundle member, a file under `plainkeep/`;
- **admission**: a change under a foreign actor, a change assigning `source`, a new root key, a mark, a change to
  another participant's branch, a change exceeding each limit, a change with a missing dependency; each rejected, never
  relayed, the client reset and its draft kept; an honest change accepted, persisted before acknowledgement (kill
  between persist and acknowledge: the change is accepted on restart, and the client's resend is a duplicate);
- **positions**: `replace_range` and section edits on text with astral-plane characters and CRLF, applied by a
  JavaScript peer (UTF-16) and a Rust peer (code points and UTF-8) on one document, both giving the same bytes;
- **the live-typing test**: an agent's `status` patch while two participants type in the body: `applied`,
  `publication: "pending"`, then `"done"` with the typing intact;
- **the whole-entry rule**: an agent's `patch` of `status` while a participant edits the same entry: a duplicate key
  and `header-merge-invalid`, not a blended value; `merge-overlap` on two edits of one body line;
- **whole replacements**: `body` and `document` with concurrent typing: `merge-coarse`, every typed character
  present; an agent's non-rebaseable edit during human editing: `live-edit-branched`;
- **plans**: an atomic plan with a live step: `live-plan-refused`; a non-atomic plan whose second step depends on a
  live step: the dependent waits for the publication and rechecks against its revision; an independent step in the
  same plan does not wait; a held publication holds the dependent; an independent batch touching a live note and
  another note;
- **approval binding**: a proposal accepted, then no change to the text the person saw: applied; any change to it:
  the merge not made and Operations' `approval-stale` applied, with a
  fresh preview;
- **publication**: each trigger with a simulated clock; a publication whose precondition fails; one held by U+0000; a
  no-change publication completing pending receipts; a pin that waits; grouped publications under concurrent writers;
- **inputs**: a Git pull with its parent blob as proven base, during typing: merged as one change; a deliberate revert
  to an older publication: applied as an edit, later typing kept; a stale save with an uncertain base: a proposal,
  the document untouched; an independent SQL publication with its parent revision; an input making the note
  ineligible;
- **recovery**: kill between a publication's intent and its commit, and between its commit and its record, on a
  database store and a folder store; a folder publication followed by another writer's save before recovery:
  `publication-ambiguous` and a proposal, never a duplicated insertion; a partitioned former owner whose late
  publication is refused;
- **moves and restores**: typing during a drain (rejected with `live-draining`, drafts kept); a move with a held
  publication (packaged); a restore with connected clients holding later changes (quarantined, never admitted);
- **generations**: compaction under the conditions of §10.6; a client returning during the grace period with
  unpublished changes (merged by proven base or proposed);
- **branches**: open, coalesce (second open reuses), edit, propose, review, merge whole after the live text changed,
  a merge retried after a crash, discard, a branch proposal applied without the document;
- **attribution**: a publication record listing a person, an agent with its step references, and
  `outside:git`, and the Git trailers for it;
- **bindings** (per binding, editor and platform): offset mapping, CR handling, BOM, user-origin filtering, view
  identity, reload.

## 14. Changes from 0.17

New part. It takes over [Operations 0.17 §8](pkf-0.17-operations.md) and the live rows of its §§9–10, the live parts
of [Core r17 §7](../engine/core-r17.md), and the live parts of [Capabilities 0.17 §2](pkf-0.17-capabilities.md).
Relative to those:

### Changed

- **The session writer is the document owner**, one logical owner per document, which may host many documents; the
  sync endpoint and the Operations route reach the same owner instance (§4.1) (R226; fixes Fable M7).
- **Admission before canonical persistence.** Participants' changes are validated on a per-connection staging copy
  (actor, role, shape, encoding, size, state, authority) before they are persisted, merged or relayed; a rejected
  change stays on the client's fork, which resets (§§4.3–4.5) (R226; fixes Astra C5, Fable M3).
- **Core-owned metadata is outside the CRDT.** The document record holds path, generation, owner term, publication
  state and policy (§2.5); the document's root holds only `source` (§2.2) (R226).
- **Document references** are PKF ids (`ld_…`) with generations, scoped by vault and store generation; the engine's
  URL is an internal binding (§2.4) (R206, R233).
- **Flushing is publication with a publication record**: document and generation, record identity, authority term,
  accepted frontier, heads, visibility digest, base and published raw hashes, vault revision, receipts (§7.3)
  (R227). The 0.17 flush vocabulary is gone: receipts carry `publication` (`pending`, `done`, `held`) and
  `published`, a submit asks `publication: "wait"`, `flush-held` is `publication-held`, and the cadence limits are
  `publication_idle_ms` and `publication_max_ms` (R227, R240). Acknowledgement is distinct from publication, and a held publication can stay held (§§4.4, 7.5) (R227).
  Cadence defaults are 10 s idle and 60 s maximum, as hypotheses to benchmark, with grouping and fairness (§§7.1,
  7.6) (R231; fixes Fable M8). A no-change publication completes pending receipts (§7.2) (R230; fixes Astra M10).
- **Outside edits are inputs through Replication.** A whole file with a proven base is merged three-way against the
  current text and applied as one change; an uncertain base is a proposal; no echo by equality, no nearest base, no
  fork at guessed heads (§8) (R228; fixes Fable C1, C2, M1, m7, Astra C1, C2).
- **Recovery** settles an interrupted publication from durable evidence and holds ambiguous outcomes
  (`publication-ambiguous`) (§10.2) (R230; fixes Fable M1, Astra M10).
- **Branches**: whole-branch review and merge only; one open branch per author, note and run; review shows a merged
  preview bound to its result digest (§9) (R229; fixes Fable M4, m4).
- **Approval binds the actual result**, for previews and branch acceptances (§6.5) (R229; fixes Astra M11).
- **Atomic plans and batches with a live step are refused** (`live-plan-refused`); a non-atomic plan may contain
  live steps, and a dependent step waits for the live step's publication and rechecks against its revision (§6.6)
  (R229; fixes Astra M12, Fable m2).
- **Roles** are Policy's six; their live abilities are §5.2's. Agents have three modes; an agent's non-rebaseable edit
  during human editing goes to its branch (§5.3) (R224).
- **Eligibility**: a CR or a BOM no longer affects eligibility; it decides which bindings may bind (§§3.1, 3.3)
  (R231; Fable M5).
- **Editor bindings** are qualified per editor; record only user-originated transactions; check view identity
  (§3.3) (R231; Fable M5, M6).
- **The base of an edit** is named by heads that every live read returns; the 10-minute served-state memory is
  removed (§§6.1, 6.2) (Fable m3).
- **Change messages** carry the durable step reference (`pkf-step:…`), not the bare request id (§6.2) (R203; fixes
  Astra M9).
- **Retirement** covers moves, restores and store generations; stale peers are quarantined (§§2.7, 10.4–10.5)
  (R230; fixes Fable M2, M9, Astra M2, M15).
- **Epochs are document generations** (§10.6), also used for clean restricted shares (§11.2) (R232).
- **Claims** `live-authority` and `live-client` replace `live-session` (§13.1). `live-authority` requires
  `records-write` with `operations:level-2`; `live-client` requires only `records-read`, since a client never writes
  the vault, so a thin editor can claim it (R167).
- **Diagnostic codes moved here**: `live-ineligible`, `merge-coarse`, `merge-overlap`, `outside-edit-merged`,
  `header-merge-invalid`, `flush-held` (renamed `publication-held`), `session-unavailable`, `live-retired`, `branch-unknown`, `branch-moved` from
  Operations; `live-bind-unsupported` from Hosts; `live-document-unavailable` from Capabilities. `outside-edit-merged`
  now means a merge against a proven base (§8.3). `publication-held` gains reasons `publication-ambiguous`,
  `draining-blocked`, `store-unavailable`; `live-ineligible` gains `representation` (R240).

### New

- §1.2 the three kinds of done; §1.4 research notes for what is cut (R234).
- §4.3 the admission algorithm; §4.6 limits on the sync endpoint; §4.8 presence (R226; Fable §4, §6 item 5).
- §7.3 the publication record and §7.4 the canonical visibility policy, with replica masking prohibited (R227).
- §8.2 the whole-file input interface with Replication (R228).
- §10.4 drains for moves; §10.5 quarantine of retired generations; §10.7 drafts and what a take-out reports (R197,
  R200, R230, R235).
- §11 authorization and history: current text does not authorize history; clean generations for restricted shares;
  attribution is a record; server-mediated authority first (R232).
- §12 offline commitments and the `offline:local-first` profile (R235).
- Diagnostics `live-change-rejected`, `live-generation-retired`, `live-draining`, `live-edit-branched`,
  `live-plan-refused`.

### Removed

- The `pkf` root map and the flush record inside the document (R226).
- Known states (`flush`, `materialised`, `bound-save`, `merged`, `served`) and the echo rule (R225, R228).
- Outside-edit intake by forking at the location's last known state, and the stale-save heuristic (R228).
- Merge by hunk, hunk ids and per-hunk outcome records (R229).
- Cross-member live-document replication: live members, the flusher role across members, live-map versions,
  provisional documents, materialisation, carrier groups and `carrier-overlap`, the side channel; and codes
  `flush-unauthorised`, `live-document-duplicate`, `carrier-overlap` (R234).
- Obsidian live joining as a normative feature (R234).
- `samod` and a particular automerge-repo generation as the architectural boundary (R233).
- Building the live service around one library's seams; the stack is pinned in [Live 1](../engine/live-1.md) (R233).

### Correction to Page 37

[Page 37](../pages/37-live-editing-decisions.md)'s facts table said Keyhive "is in the automerge-repo 2.6.0 alphas".
The source ([This Month in Automerge, July 2026](https://automerge.org/blog/2026-july/), read again 13 Dec 2026)
says that the **hardening** work on automerge-repo for long-running sync servers is in the 2.6.0 alphas; Keyhive is
"our work-in-progress access control layer", with automerge-repo being refactored to support it; the same post
introduces **Subduction** as "our new sync system" and says author provenance in Automerge has begun. Since then the
[November 2026 report](https://automerge.org/blog/2026-november/) announced automerge-repo 3.0 as an alpha rebuilt on
Subduction, Keyhive 0.6 running in automerge-repo-keyhive, and author masking on Automerge's main branch (R233).
