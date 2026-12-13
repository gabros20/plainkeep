---
doc: page-37
title: "Page 37 · PKF 0.17 and Core r17 decisions"
kind: decision
status: record
folded_into: [pkf-0.17, core-r17]
date: 2026-12-10
page: 37
---
# Page 37 · PKF 0.17 and Core r17 decisions

**Status:** record, folded into [PKF 0.17](../spec/pkf-0.17.md) and [Core r17](../engine/core-r17.md) · **Date:** 10 Dec 2026

**See also:** [Page 34 · Decisions](34-review-response.md) · [PKF 0.16 · Storage](../spec/pkf-0.16-storage.md) · [PKF 0.16 · Operations](../spec/pkf-0.16-operations.md) · [Core r16](../engine/core-r16.md)

Two owner decisions after 0.16, taken the same day. No reviewer ran in this round.

1. **Notes live in the database; binaries live in the bucket.** 0.16 made the bucket the source of truth for every
   file, notes included, with the database as an index. The owner described the hosted service as "stores the data
   in db and binaries in a bucket", and live editing wants a note's current state in one transaction. 0.17 follows
   the owner's description.
2. **Several people, and agents, can edit one note at the same time,** following the local-first approach of
   [Ink & Switch](https://www.inkandswitch.com): [Automerge](https://automerge.org) documents, the automerge-repo
   sync protocol, and [Patchwork](https://www.inkandswitch.com/patchwork/notebook/)'s branches and diffs, where an AI
   bot's changes arrive on a branch a person merges in whole or in part. 0.16 had no locks but no co-editing either:
   a second writer of the same body got `contested`.

## Facts this round relied on (checked 10 Dec 2026)

| Fact | Source |
|---|---|
| Automerge 3.0 represents all collaborative strings as strings (the old `Text` class is gone) and cut memory use by over 10× | [Automerge 3.0](https://automerge.org/blog/automerge-3/) |
| Automerge text is edited with `splice`, or `updateText`, which diffs old and new text into splices and "merges less well than capturing the edits"; `fork`, `forkAt(heads)` and `merge` give branches and merges | Automerge API docs (`javascript/src/implementation.ts`, `automerge-wasm` README) |
| `samod` is a Rust implementation of automerge-repo, wire-compatible with the JS `@automerge/automerge-repo` (interop tests sync Rust and JS peers through each other's servers); its storage is a key/value trait with range loads | [samod](https://github.com/alexjg/samod) |
| `@automerge/automerge-codemirror` binds a CodeMirror 6 editor to a text field of an Automerge document; sync is left to automerge-repo. Obsidian's editor is CodeMirror 6 | [automerge-codemirror](https://github.com/automerge/automerge-codemirror) |
| Patchwork puts an AI bot's edits on a branch that a writer merges in whole or in part, like a human co-author's suggestions; Patchwork's first public release was announced in July 2026 | [Patchwork notebook 07](https://inkandswitch.com/patchwork/notebook/07), [Ink & Switch](https://inkandswitch.com/) |
| Keyhive, Automerge's access-control and end-to-end-encryption layer, is in the automerge-repo 2.6.0 alphas. **Corrected 13 Dec 2026** ([Collaboration 0.18 §14](../spec/pkf-0.18-collaboration.md)): the 2.6.0 alphas carry the repository hardening; Keyhive is still work in progress, and the November post describes repo 3.0 alpha on Subduction with Keyhive 0.6 | [This Month in Automerge, July 2026](https://automerge.org/blog/2026-july/) |

## Decisions

### Storage: notes in the database

| | Decision | Where |
|---|---|---|
| R140 | The 0.16 **objects form** becomes the **database form** (claim `store-database`, replacing `store-objects`). Every entry whose role is `note` or `config` (Markdown notes, type notes, templates, proposals, `.base`, the manifest, any text file Files reads) and whose size is at most 8 MiB has its **exact bytes in the database**, in a content-addressed `contents` table. Every other file (assets, binaries, larger files) has its bytes in the **bucket**, at `objects/sha256/<hex>`. `entries` records where each entry's bytes live (`db` or `bucket`) | Storage §§2, 5, App. S |
| R141 | **The database is the source of truth** for the inventory, the note bytes, the manifests and the head; the bucket holds binaries and is addressed only by hash. The head is a database row advanced by compare-and-swap (the 0.16 bucket-head option is removed). Decoded rows (`notes`, `note_props`, `links` …) stay an index: dropping them and rebuilding from `contents` MUST give the same rows | Storage §5 |
| R142 | **The independence test** for the database form: with plainkeep stopped, an independent program with SQL access (and bucket access for binaries) can read every entry and can publish an edit with the documented single-transaction procedure (insert the new `contents` row, update `entries`, insert the manifest, advance the head with compare-and-swap). Plainkeep, on restart, re-decodes every path whose decoded rows are older than its bytes. The schema stays portable SQL for SQLite and PostgreSQL | Storage §6 |
| R143 | **Snapshots to the bucket**: a store MAY export each published head (or one per period) to `snapshots/<seq>/` in the bucket as a manifest plus the note contents, making the bucket a complete, self-describing backup. A5 does this by default; take-out can be served from it | Storage §§5, 9 |

### Live documents and sessions

| | Decision | Where |
|---|---|---|
| R144 | A **live document** is an Automerge document for one note. Its root holds `source`: the note's **whole file text** (header and body, BOM and line endings included) as one collaborative string, and `pkf`: the path, the raw hash and Automerge heads of the last flush. Working on the file text, not on a parsed model, keeps every byte exact and keeps the format unchanged. The document id (`automerge:<id>`) is never written into the note; the engine maps path ↔ document and follows renames | Operations §8. Core §7 |
| R145 | A note can be live when its text is valid UTF-8 with no NUL and it is at most 2 MiB; it is not a bundle member (bundles stay read-only). Other notes reject live editing with `live-ineligible` and keep 0.16's checked writes | Operations §8 |
| R146 | **Sessions.** A live document is *open* while it has a participant or unflushed changes. While open, the live service is the path's **session writer**: it holds the path's write term ([Operations §8](../spec/pkf-0.17-operations.md)), and every other plainkeep write to the path goes through it. A submitted Operations edit is computed by the codec on the document's current text and applied as splices, so it is rebased by construction; a whole-body replacement is applied with Automerge's text diff and reported as `merge-coarse` | Operations §8 |
| R147 | **Flushing.** The session writes the merged text back as ordinary note bytes, through the checked write, with the last flushed raw hash as its precondition: after 2 s idle, at least every 30 s while edits arrive, when the last participant leaves, and before any transfer, backup or Git-bridge pin. In the database form a flush is one transaction (contents, entries, manifest, head, decoded rows). A submit to a live note returns `applied` with `flush: pending`; `status` later reports the flushed raw hash | Operations §§5, 8. Storage §5 |
| R148 | **Edits from outside the session** (Obsidian without the plugin via a carrier, a Git pull, an independent SQL edit, a folder edit on the node): the session sees the path's bytes change from the flushed `X` to `Y`, forks the document at the heads where `X` was flushed, applies the text diff `X → Y` there as actor `outside:<source>`, and merges the fork. That is a three-way merge with live edits made since `X`. Reported as `outside-edit-merged`. If the merged header no longer reads as YAML, structured edits hold (`header-merge-invalid`) until a person fixes it; text editing and flushing continue | Operations §8. Core §7 |
| R149 | **Agents.** An agent never needs the CRDT: it submits Operations and the session applies them. For a larger change it works on a **branch** (an Automerge fork, as in Patchwork): its changes are shown to people as a diff in the editor, merged in whole or by hunk, or discarded. A branch on a live note is how a **proposal** is carried there; the proposal file of Operations §6 records the branch and its steps, and because merging a branch is a CRDT merge, a branch proposal does not go stale when the note changes | Operations §6 |
| R150 | **Roles map onto live editing**: `read` can watch a live note; `propose` can edit only on a branch; `apply` edits the live text. The same levels as Core r16 §11.3 | Core §11.3 |
| R151 | **History and attribution.** Each Automerge actor maps to a PKF actor ([Files §14](../spec/pkf-0.16-files.md)). A flush's receipt lists the actors whose changes it contains, which the Git bridge uses for `PKF-Actor` trailers. Keystroke-level history is engine state, compacted to flushes after a retention period; take-out MAY include it as `.automerge` files in an opt-in host-state set, readable by any Automerge tool | Storage §§8–9. Core §7 |
| R152 | **Sync protocol and clients.** Live documents sync with the automerge-repo protocol. Core's live service uses `samod` (Rust) with a storage adapter on the same database; the web app uses `@automerge/automerge-repo` and `@automerge/automerge-codemirror` on a CodeMirror 6 editor; the web app keeps a local copy in IndexedDB and the app in its own device state (a SQLite file), so edits made offline merge on reconnect instead of returning `contested` | Core §§7, 11 |
| R153 | **Obsidian joins live sessions through the plugin**: when the vault is connected to a node or the cloud, the plugin binds Obsidian's CodeMirror 6 editor to the note's live document and writes the local file only from flushed states, so carriers always see coherent files. Desktop first; mobile and the editor binding are `staged` until tested | Hosts §2. Core §9 |
| R154 | **Replication.** Capabilities' experimental managed mode (siblings, `former` chains, checkpoints) is retired. Its successor is **live-document replication**: members (the app, the node, the cloud) sync notes' live documents with the automerge-repo protocol and binaries by hash; folders are materialised from flushed states. Carrier mode stays for A0–A4 file carriers. Experimental until M5 proves it | Capabilities §2 |
| R155 | **Access control and encryption.** Live access follows the vault's policy, enforced by the sync server (node or cloud), which can read the documents (it indexes them and runs agents). Keyhive is watched as the route to end-to-end encryption and local-first access control; nothing depends on it | Core §§11, 15 |

### What stays

| | Decision | Where |
|---|---|---|
| R156 | The Files format does not change: no CRDT data or document ids in notes, no new keys. A0 and A1 never see live documents. The Git bridge commits flushed states. Take-out exports flushed bytes (and, if asked, the history set of R151) | Suite §2 |
| R157 | **Build order.** M1 builds the database form instead of the objects form. M3 brings the database form and bucket into production with import and take-out. M5 (cloud) ships live sessions in the web app with branches for agents. The Obsidian plugin's live join follows on desktop (M5–M6), mobile later. The app (M6) is local-first on live documents. Live-document replication between members is M5+, experimental | Core §14 |

## Not tested in this round

Nothing ran. The live-document design rests on the Automerge, samod and automerge-codemirror documentation listed
above. The open risks are named in Core r17 §15: very large notes, text index units across JS and Rust, merged YAML
headers, showing branches inside Obsidian, compaction, and per-tenant storage.

## Refinements made while writing 0.17

The writers of the parts specified these where the decisions left room. They are recorded here so the decisions
and the specs can be read together; the specs are authoritative.

- **Known states** (Operations §8.2, Capabilities §2.6). The base of a three-way merge is a location's last known
  state (flushed, materialised, bound-save, merged, or a served state kept 10 minutes), which generalises R148's "last
  flushed bytes". A byte state equal to a known state is an echo and merges nothing. A save that deletes text the
  last materialisation inserted, or whose base is unknown, becomes `outside-edit-unbased` and a branch proposal.
- **Obsidian's autosaves** of a bound view are bound saves (whole states of the document), not outside edits; R153's
  "writes only flushed states" binds the plugin's own writes. Notes with a CR or a leading BOM are not bound
  (Hosts §2.5).
- **Actors** gain the form `outside:<name>` (Files §14.1).
- **Renaming a live note** gives it a new session term at the new path (Operations §8.2, Storage §5.7).
- **Snapshots** (R143) share bytes: a snapshot is `snapshots/<seq>/head.json` plus tree files, and note contents are
  exported into the shared `objects/sha256/` (Storage §5.13). Manifests may be stored as deltas.
- **`.base` files** are kept with configuration in the database (Storage §2.7); Files still treats them as assets.
- **Managed mode's** checkpoints, custody and durability rules that also served carrier mode moved into Capabilities
  §2.4; `applier-contested` was folded into Operations' `applier-conflict`.
- **Compaction** starts a new Automerge document (an epoch) and maps each kept flush to new heads (Core r17 §7).
