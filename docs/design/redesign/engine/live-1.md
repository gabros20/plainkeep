---
doc: live-1
title: "Live 1 · the collaborative document engine"
kind: engine
status: current
date: 2026-12-13
---
# Live 1 · the collaborative document engine

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [Core r18](core-r18.md) · **New in r18**; takes over the
live service, the live store, sessions, flushing, actors and retention from [Core r17 §§7.2–7.9](core-r17.md), and
the Automerge facts of [Page 37](../pages/37-live-editing-decisions.md)

**See also:** [PKF Essentials 0.18](../spec/pkf-essentials-0.18.md) · [Core r18](core-r18.md) ·
[Page 39 · Decisions](../pages/39-review-response.md) · [Page 39 · Reviews](../pages/39-advisor-review.md) ·
[Collaboration](../spec/pkf-0.18-collaboration.md) · [Replication](../spec/pkf-0.18-replication.md) ·
[Storage](../spec/pkf-0.18-storage.md) · [Replica 1](replica-1.md) · [Storage adapters 1](storage-adapters-1.md) ·
[Policy 1](policy-1.md) · [Runtime 1](runtime-1.md) · [Deployments 1](deployments-1.md)

[Collaboration](../spec/pkf-0.18-collaboration.md) says what a collaborative document is and what its owner must do.
This document is how `plainkeep-live` does it: which libraries, pinned to which versions; how the owner process is
built; the wire protocol and the implementation of admission; the CodeMirror binding; the tables that hold working
state, with their default limits and retention periods; and the spike that must pass before any of it ships.

**Decisions.** R226 (a separate engine, one owner per document, admission before persistence), R227 (the publication
record), R228 (inputs), R229 (whole-branch merge first), R230 (recovery and retirement), R231 (bindings and cadence),
R232 (authorisation and history), R233 (pin and qualify a stack here), R234 (what is cut), R235 (offline commitments)
and R242 (build order) of [Page 39](../pages/39-review-response.md).

**What has run.** Nothing in this document has run as Core. Library versions and behaviour are cited from registries,
source and release notes as of 13 Dec 2026; CodeMirror's line-separator and user-event behaviour from its reference
and source. Everything else is `staged` until the spike of §7 (the "Automerge admission and offsets" investigation in
M0–M1) and the multiplayer milestone M9 ([Core r18 §18](core-r18.md)).

---

## 1. Scope

| Question | Owner |
|---|---|
| The document and its record, eligibility, binding rules, client rules, index units, document states, admission rules, limit names, presence, roles, agents, the actor map, Operations in a live note, the publication procedure and record, the visibility policy, holds, inputs, branches, recovery, generations, authorisation, offline commitments, and every `live-*` code | [Collaboration](../spec/pkf-0.18-collaboration.md) |
| Change detection, base proof and the three-way merge for whole-file inputs | [Replication §4](../spec/pkf-0.18-replication.md), implemented in [Replica 1](replica-1.md) |
| Publication guarantees, path terms and fencing | [Storage §§4–5](../spec/pkf-0.18-storage.md) |
| Leases and structured concurrency | [Runtime 1](runtime-1.md) |
| Authentication, principals, grants, audit | [Policy 1](policy-1.md) |
| **The pinned stack and its ids; the owner process; the wire protocol; the admission implementation; the CodeMirror binding; working-state tables; default limits and retention periods; qualification** | **This document** |

**Out of scope** (cut): live replication between members, Obsidian live joining (a research note in
[Hosts §2](../spec/pkf-0.18-hosts.md); only spike D touches it), branch merging by hunk, and several servers owning one
document. Managed sync mode stays retired. Until the M0–M1 investigation and the M8 replication proof have passed, a
vault whose folder has a carrier runs no collaborative documents ([Core r18 §11](core-r18.md)).

```
   Web editor ──┐                                        ┌── x_core_live_* working state (§6)
   Native app ──┼── join (Operations) + WebSocket (§4) ──► Document owner ──┤
   Agents, scripts, modules ── Operations requests ─────►     (§3)          └── kernel publication ──► vault revision
   Replica service ── whole-file inputs (Replica 1) ─────►
                          admission → persist → merge → acknowledge → relay; publish later
```

---

## 2. The pinned stack

### 2.1 Where the ecosystem is (13 December 2026)

| Component | State | Source |
|---|---|---|
| `@automerge/automerge` (JS) | `latest` 3.5.0 (16 Sep 2026); `next` 3.6.0-alpha.0 (1 Dec 2026). Since 3.0 strings are collaborative text and memory use is more than ten times lower | npm registry; [Automerge 3.0](https://automerge.org/blog/automerge-3/) |
| `automerge` (Rust) | 0.12.0 (16 Sep 2026). `TextEncoding::platform_default` counts UTF-8 code units with feature `utf8-indexing`, UTF-16 code units with `utf16-indexing` (the build behind the JS package), code points otherwise; CI for `utf16-indexing` was added in November (#1630) | crates.io; `rust/automerge/src/text_value.rs`; [November 2026 report](https://automerge.org/blog/2026-november/) |
| Change inspection (Rust) | `Change::actor_id()`; `Change::decode()` returns an `ExpandedChange` whose public `operations` list the change's operations | `rust/automerge/src/change.rs` |
| Sync and storage (Rust) | `sync::SyncDoc::generate_sync_message(&mut State)` and `receive_sync_message(&mut State, Message)`, one `State` per peer; `AutoCommit::fork`, `get_changes(have_deps)`, `apply_changes`, `save`, `save_incremental`. A fork can receive a sync message (the crate's `sync.rs` tests do it) | `rust/automerge/src/sync.rs`, `autocommit.rs` |
| Authors | Stored in each actor's first change (`Automerge.init({author})`, `getAuthors`); signatures for provenance and revocation are the stated next step | [September 2026 report](https://automerge.org/blog/2026-september/) |
| Author masking | `maskAuthor(doc, author, heads)`, `revealAuthor`, `isAuthorMasked`: *"Masking doesn't delete anything or move the document's heads"*; on `main`, in the next release | [November 2026 report](https://automerge.org/blog/2026-november/) |
| `@automerge/automerge-repo` | Highest stable 2.5.6 (18 May 2026). Its `latest` dist-tag points at 2.6.0-alpha.3 (7 Aug 2026). `next` is 3.0.0-rc.1 (12 Dec 2026, on Automerge 3.5.0), after 3.0.0-alpha.3 (26 Nov), beta.0 (27 Nov) and beta.1 (7 Dec). 3.0 is rebuilt on Subduction (a "Sedimentree backend"); `v3.0.0-alpha.1` was announced as *"not ready for production"*. rc.1 adds Subduction and Keyhive backends, a `WebSocketListenerAdapter` and presence keyed by sender and origin. A compaction fix (#774) landed in November | npm registry; [November 2026 report](https://automerge.org/blog/2026-november/); rc.1 release notes |
| `samod` | 0.16.0 with `samod-core` 0.16.0 (23 Oct 2026), on `automerge ^0.12`. Its README: *"experimental implementation of automerge-repo in Rust … very much a work in progress. There are probably lots of things which are broken. Feel free to have fun, but don't use this anywhere serious yet."* 0.15.0 bound a transport to an authenticated peer id; an October commit replaced `AnnouncePolicy` with an asynchronous `SharePolicy` with read-only peers. Neither round-13 review found a per-change pre-admission hook (Astra: `samod/src/lib.rs`) | crates.io; [samod](https://github.com/alexjg/samod); [September 2026 report](https://automerge.org/blog/2026-september/) |
| `@automerge/automerge-codemirror` | 0.2.0 (21 Jul 2025), on `@automerge/automerge ^3.0.0`; `automergeSyncPlugin({handle, path})` over an automerge-repo `DocHandle`. It applies **every** document-changing transaction of the view except its own reconciliations, using editor offsets directly | npm registry; `src/plugin.ts` (Fable), `src/codeMirrorToAm.ts` (Astra) |
| Keyhive | Keyhive 0.6 (Keyline, causal encryption, a canonical codec, "World Public" removed). `keyhive_core` 0.14.1 and `@keyhive/keyhive` 0.10.1 (10 Dec 2026); `@automerge/automerge-repo-keyhive` `next` 0.9.0-alpha.1 (12 Dec 2026) while its `latest` tag is 0.0.0-alpha.53, so an exact version must be pinned. Described as alpha | crates.io, npm; [November 2026 report](https://automerge.org/blog/2026-november/); [ARK API guide](https://automerge.org/docs/keyhive/ark-api-guide/) |
| Subduction | `subduction_core` 0.22.0 (28 Nov 2026): the sync and storage layer of automerge-repo 3.0 | crates.io |
| Storage model | Incremental changes plus periodic snapshots; compaction rewrites storage, it does not remove history | [Automerge: storage](https://automerge.org/docs/reference/under-the-hood/storage/) |

**Wire compatibility** between automerge-repo 3.0 on Subduction, automerge-repo 2.x and samod is not established by
any source found. It is an open question, and the main reason the repository layer is not the boundary.

### 2.2 Stack ids

A **stack id** names everything a client and an owner must agree on to exchange changes. It is the value of
`describe.live.stack`, of `transport.stack` in a `join` result and of the `stack` limit in a `live-authority` claim
([Collaboration §§5, 13](../spec/pkf-0.18-collaboration.md)). One owner deployment serves exactly one stack id.

| Stack id | Server | Clients | Sync protocol and framing | Index units | Role |
|---|---|---|---|---|---|
| `pkf-automerge-sync@1` | `automerge` **=0.12.0**, feature `utf16-indexing`, inside `plainkeep-live` | `@automerge/automerge` **=3.5.0** with `@plainkeep/live-client` 1.x | Automerge's own sync protocol, one `sync::State` per channel, in the `org.plainkeep.live.1` WebSocket subprotocol (§4) | `utf16` | **Recommended for the spike (P)** |
| `automerge-repo-2` | arm S: `samod` =0.16.0; arm J: `@automerge/automerge-repo` =2.5.6 in a Node sidecar | `@automerge/automerge-repo` =2.5.6 | automerge-repo 2.x network protocol over its WebSocket adapter | `utf16` | Comparison arms and fallback |

### 2.3 Recommendation for the first spike: P

| Layer | Pin |
|---|---|
| CRDT, server | `automerge` =0.12.0 with `utf16-indexing`: the same units as JS peers and as CodeMirror (Fable m6). PKF positions (scalar values and lines, [Collaboration §3](../spec/pkf-0.18-collaboration.md)) are converted once, at the owner, through the codec's line index |
| Sync, server | `sync::SyncDoc` per channel inside the owner; no repository layer |
| Transport | `org.plainkeep.live.1` over WebSocket, behind Policy's authentication (§4) |
| Working state | `save()` snapshots and incremental chunks in the `x_core_live_` tables (§6) |
| CRDT, client | `@automerge/automerge` =3.5.0 |
| Client library | `@plainkeep/live-client`: sync loop, reconnection, a durable local copy (`saveIncremental` into IndexedDB in browsers, SQLite in the native app), drafts, presence |
| Binding | `codemirror6-pkf@1`, derived from automerge-codemirror 0.2.0, with `@codemirror/state` and `@codemirror/view` pinned exactly at M9 (§5) |
| Not used | automerge-repo, samod, Subduction, Keyhive |

**Why P.**
1. **Admission needs an inspection point** before a change becomes canonical, is persisted or is relayed
   ([Collaboration §4](../spec/pkf-0.18-collaboration.md)). In P the owner receives every sync message itself into a
   staging copy it controls, and `Change::decode()` exposes each change's actor and operations (§4.4). Samod's
   documented seams decide per connection and document (the share policy), not per change; r17 could only "check
   actors after the fact", which C5 showed is unsafe.
2. **Samod warns against serious use** in its own README, at 0.16.0, with a release every two to six weeks.
3. **The repository layer is between generations**: stable 2.5.6, a 2.6 alpha behind the `latest` tag, a 3.0 release
   candidate on a new sync system whose compatibility with 2.x and samod is undocumented. Pinning either generation
   pins the part Ink & Switch is replacing (Fable). The Automerge library, its sync protocol and its storage format
   sit below that churn; every repository generation and samod use them.
4. **Plainkeep needs little of a repository**: one document per note, one known owner, no peer discovery, its own
   authentication, authorisation and storage. Presence is ephemeral.
5. **One CRDT library at both ends**: `automerge` 0.12.0 and `@automerge/automerge` 3.5.0 were released together.

**What P costs.** Plainkeep owns reconnection, sync-state persistence, presence and the client's local copy, which
automerge-repo would provide. Spike A measures whether that is small. If P fails spike A and arm S or J passes, the
passing arm becomes the pinned stack, with admission enforced as far as its seams allow and the gap stated in its
`live-authority` claim (which it then cannot make in full). automerge-repo 3.0 is revisited when it is stable and its
wire compatibility is documented (§8).

### 2.4 Pin policy and the version matrix

- Versions are pinned **exactly** in the server's `Cargo.lock` and every client's lockfile. Changing any pinned
  component is a stack upgrade: it reruns §7.3 and, if the wire or storage format changes, gets a new stack id.
- The owner publishes its **version matrix** in `describe.live` and in `welcome` (§4.2):

  ```json
  {"stack": "pkf-automerge-sync@1", "automerge_rust": "0.12.0", "automerge_js": ["3.5.0"],
   "framing": 1, "index_units": "utf16", "bindings": ["codemirror6-pkf@1"]}
  ```

  A client outside it is refused at `hello` (§4.2) before it attaches any document. Old clients are therefore never
  admitted silently after an upgrade.
- **Masking is never used.** The owner's canonical view is unmasked; every publication record and preview binds the
  visibility policy of [Collaboration §7](../spec/pkf-0.18-collaboration.md), `{"pkf_visibility": 1, "masks": []}`.
  `@automerge/automerge` 3.5.0 has no masking API; a later pin that has one changes nothing here.

---

## 3. Document owner process

### 3.1 Placement

One logical owner per document ([Collaboration §4](../spec/pkf-0.18-collaboration.md)); one owner process hosts many
documents. The owner enforces the limits named in Collaboration §4 with this document's defaults
(§4, *Default limits*), and Storage's limits on every publication it makes.

| Deployment | Owner process | How a request or connection reaches the owner |
|---|---|---|
| Desktop app (M9) | The app's engine | In process, for the app's own editor and local agents |
| Personal node | `plainkeep-live` inside the node process | In process; the node holds every document lease |
| Hosted service | A pool of `plainkeep-live` instances | The gateway looks up the document's lease; with no live holder, the vault's publication coordinator assigns an instance, which takes the lease; the WebSocket and Operations requests are routed there ([Deployments 1 §4](deployments-1.md)) |
| Edge (experimental) | One Durable Object per document, named by the document reference | The Worker routes by name ([Deployments 1 §5](deployments-1.md)) |

An instance that receives a request or a connection for a document it does not own forwards it to the owner, or
answers `session-unavailable` while ownership moves.

### 3.2 Leases, terms and tasks

- **The document lease** is a [Runtime 1](runtime-1.md) lease keyed by (vault, store generation, document id), with a
  generation-qualified term ([Core r18 §3](core-r18.md)). It routes the document to one instance. It is necessary but
  not sufficient to write: the owner also acquires the **path term** at the store
  ([Storage §5](../spec/pkf-0.18-storage.md)) when the document opens, and presents both on every publication.
- **One task per open document.** Each open document is one task in the owner's structured-concurrency tree
  ([Runtime 1 §2](runtime-1.md)). The task exclusively owns the canonical `AutoCommit`, its connections' staging copies
  (§4.4) and its publication timers, and handles its inbox one message at a time: sync frames, Operations steps,
  whole-file inputs, branch requests, publication triggers, lease events. Nothing is locked across documents; a slow
  document blocks only itself.
- **Persistence** goes through the working store's transactions (§6) and never runs while the owner holds the store's
  publication step.

### 3.3 Opening

Collaboration's opening procedure, implemented:
1. Take the document lease; read the document record; refuse if its store generation is not the store's current one.
2. Acquire the path term.
3. Load the current document generation: the newest `snapshot` chunk and every `incremental` chunk after it (§6.1).
   Check that the loaded heads equal the record's `accepted` frontier. On a mismatch the document stays `opening`, a
   `live` attention item is raised ([Core r18 §4](core-r18.md)), and nothing is served: the owner never serves a
   document whose durable state it cannot account for.
4. Catch up: read the store's current bytes and revision; if the raw hash differs from the record's store state, hand
   the bytes to the replica service as a whole-file input from the store ([Replica 1 §3](replica-1.md)) and apply what
   it returns ([Collaboration §8](../spec/pkf-0.18-collaboration.md)).
5. Enter `open`; start the publication timers (§3.5).

A document that does not exist yet is created here: a new document id (`ld_` and 26 base32 characters from the
operating system's random source), generation 1, and the genesis change by `process:plainkeep-live`.

### 3.4 Operations steps, inputs and branches

The owner runs [Collaboration §6](../spec/pkf-0.18-collaboration.md)'s algorithm. The engine-specific parts:

| Step of the algorithm | Implementation |
|---|---|
| Find the base state S by heads | `AutoCommit::get_change_by_hash` for every head; the text at S from a fork at S. `fork_at` in Rust is `staged` (JS has `forkAt`); without it, the owner materialises S by loading the generation's changes up to S into a scratch document |
| Compute N from T | The codec computes N on the bytes of T exactly as a file write would |
| T → N as splices | Collaboration's splice rules; positions computed on the UTF-8 text are converted to UTF-16 code units with the codec's line index, once per step |
| One change, idempotent | `commit_with` a message `pkf-step:…`; before applying, look the step reference up in `x_core_live_steps` (§6.1); the row is written in the transaction that persists the change |
| Actor | The actor id minted per PKF actor, owner instance and generation (`x_core_live_actors`) |
| Verify | Re-read the text at the change's heads; compare with N byte for byte |

**Whole-file inputs** arrive from the replica service with a delivery id. The owner applies each delivery at most once
(`x_core_live_inputs`); the merge is Replication's, computed by the merge engine of [Replica 1 §4](replica-1.md), and
is applied as one change with the message `pkf-input:<delivery>`.

**Branches** are separate engine documents forked at the base heads, sharing history with the document, with ids
`lbr_` and 26 base32 characters (`x_core_live_branches`). Review merges the branch into a scratch fork of the document
at its current heads; the preview binds the result's raw hash; accepting repeats the merge on the document only if the
result still has that hash ([Collaboration §9](../spec/pkf-0.18-collaboration.md), fixes Astra M11).

### 3.5 Publication

[Collaboration §7](../spec/pkf-0.18-collaboration.md) owns the triggers, the procedure, the record and the holds. The
implementation:

- **Timers.** Per document, an idle deadline (last accepted change + `publication_idle_ms`) and a maximum deadline
  (first unpublished accepted change + `publication_max_ms`), on the runtime's timer wheel. Defaults 10,000 ms and
  60,000 ms, hypotheses that spike B tests.
- **Intent.** Collaboration's step 4 writes a `x_core_live_publications` row with `state = 'intent'`. In a database
  store, the kernel's publication and the committed record commit in one transaction; on the folder profile the intent
  is also in the context's plan journal ([Core r18 §5](core-r18.md)), and the store's custody evidence
  ([Storage adapters 1 §4](storage-adapters-1.md)) settles it.
- **Contention and conflict.** The kernel's publisher returns `Contended` when an unrelated publication moved the head:
  the kernel revalidates and retries, and this never counts as a conflict. `Conflict` (the store no longer holds X)
  becomes Collaboration's `contested` branch: the store's bytes go to the replica service as a whole-file input.
  `Fenced` stops the instance ([Storage adapters 1 §2](storage-adapters-1.md)).
- **Grouping.** Publications of one vault falling due within 1 s are submitted to the vault's publication coordinator
  as one multi-entry publication when the adapter declares atomic publication for it; each document gets its own record
  naming the shared revision. The coordinator serves documents round robin, so a busy note never starves another
  (Fable M8). Both are `staged` and measured by spike B.

### 3.6 Recovery and generations

- **Recovery** follows [Collaboration §10](../spec/pkf-0.18-collaboration.md): a successor takes the document lease and
  the path term with higher terms, loads the working state (every acknowledged change was persisted first), settles an
  open `intent` through the kernel's `Publisher::status` and `Recovery::settle`
  ([Storage adapters 1 §2](storage-adapters-1.md)), and holds an ambiguous outcome with `publication-held`. It never
  merges by distance between texts (Fable M1, Astra M10).
- **Restores and moves** retire every document of the store generation; the owner refuses their channels, and clients
  keep their drafts.
- **Document generations** (compaction, a clean generation for a restricted share, an administrative reset) are one
  transaction over `x_core_live_documents` and `x_core_live_generations`: a new engine document whose genesis inserts
  the chosen text, and the old generation retired with its grace deadline. The old generation's chunks are deleted
  when its grace period has ended and nothing in Collaboration's retention list still needs them (§6.3).

---

## 4. Wire protocol and admission

### 4.1 Connection

1. **Join.** The participant calls the Operations `join` ([Collaboration §5](../spec/pkf-0.18-collaboration.md)). The
   owner records the join (principal, document, generation, live role, branch, and a freshly minted engine actor id)
   and returns `transport`:

   ```json
   {"stack": "pkf-automerge-sync@1",
    "endpoint": "wss://node.example/pkf/v1/vaults/handbook/live/sync",
    "engine_id": "ld_q4m2x7c3k5tb6nz2wd7ra3yjv4/3",
    "attach": "lat_9x2mq7c3k5tb6nz2wd7ra3yjv4"}
   ```

   `attach` is a single-use attach token (`lat_` and 26 base32 characters), bound to the join, valid for 60 s. Only
   its SHA-256 is stored.
2. **Connect.** The client opens a WebSocket to `endpoint` with subprotocol `org.plainkeep.live.1`. Authentication is
   Policy's ([Policy 1 §7](policy-1.md)) and happens before the upgrade; the principal is the server's, never the
   client's claim. An attach token whose join belongs to another principal is refused.
3. One connection carries any number of attached documents and branches, each on a **channel** the owner assigns.

**Frames.**
- **Text frames** carry one JSON control message each (canonical JSON, at most 64 KiB).
- **Binary frames** carry one Automerge sync message, prefixed by the 4-byte big-endian channel number, at most
  `max_frame_bytes` (§4.3). A sync message never needs more, because no change exceeds `max_change_bytes` and the
  sender spreads many changes over several sync rounds.

### 4.2 Messages

| Direction | Message | Members | Meaning |
|---|---|---|---|
| client → owner | `hello` | `stack`, `automerge_js`, `binding`, `index_units`, `client_id` (random per device install) | First message |
| owner → client | `welcome` | `principal`, `matrix` (§2.4), `limits` (§4.3) | |
| owner → client | `refused` | `reason` (`stack`, `automerge_js`, `binding`, `index_units`, `framing`), `matrix` | The client is outside the version matrix; the connection closes |
| client → owner | `attach` | `attach` token, `have_heads` (optional) | Attach the joined document or branch |
| owner → client | `attached` | `channel`, `document`, `generation`, `branch`, `role`, `actor_id`, `accepted`, `store_state` | The client MUST load its local copy with `actor_id` before making a change |
| both | binary frame | channel, sync message | Automerge sync |
| owner → client | `ack` | `channel`, `accepted` | The acceptance frontier covers these heads: persisted and admitted |
| owner → client | `published` | `channel`, `publication`, `vault_revision`, `heads`, `raw_hash` | A publication record includes these heads |
| owner → client | `held` | `channel`, `reason` | `publication-held` with its reason |
| owner → client | `rejected` | `channel`, `code` (`live-change-rejected`, `live-draining`, `live-generation-retired`, `generation-retired`), `reason`, `changes`, `canonical_heads`, `generation` | The channel then closes |
| client → owner | `publish` | `channel` | Ask for a publication (role permitting) |
| both | `presence` | `channel`, `state`, `ttl_ms` | Ephemeral; never persisted |
| client → owner | `detach` | `channel` | |
| both | `ping`, `pong` | — | Keep a quiet connection within `idle_timeout_ms` |

From these messages a client shows the three kinds of done
([Collaboration §12](../spec/pkf-0.18-collaboration.md)): **saved on this device** (its local copy holds the change),
**acknowledged** (`ack` covers it) and **published** (`published` covers it).

### 4.3 Default limits

The names are Collaboration's; these are the defaults, all `staged` until spike A measures them.

| Limit | Default |
|---|---|
| `max_text_bytes` | 2,097,152 (Collaboration's eligibility limit) |
| `max_change_bytes` | 4,194,304 (a paste of the whole text, encoded) |
| `max_change_ops` | 2,200,000 |
| `max_pending_changes` | 1,000 |
| `max_changes_per_second` | 50, averaged over 10 s |
| `max_connections_per_document` | 64 |
| `max_staging_bytes` | 64 MiB per connection |
| `idle_timeout_ms` | 60,000 (fixed by Collaboration) |
| `max_frame_bytes` | 8,388,608 (this document's; the wire frame) |

### 4.4 The admission implementation

[Collaboration §4](../spec/pkf-0.18-collaboration.md)'s admission algorithm on stack P. The document task does this
for each binary frame on channel c, one frame at a time:

```
admit_frame(c, sync message m):
  0. frame size ≤ max_frame_bytes; c's change rate within max_changes_per_second;
     c's live role allows changes to this document or branch          -- else reject (limit / role)
  1. Bring c.staging up to date: apply every canonical change it lacks
     (canonical.get_changes(c.staging.get_heads()), then apply_changes).
     c.staging is a fork of the canonical document private to c, made at attach (AutoCommit::fork).
  2. c.staging.sync().receive_sync_message(&mut c.sync_state, m)
     -- changes with missing dependencies wait in the staging copy; more than max_pending_changes,
        or still waiting when c closes: rejected (missing-dependency)
  3. K = c.staging.get_changes(canonical.get_heads())      -- candidates, causally ordered
     drop every k in K already in canonical                 -- a duplicate is not an error
  4. for each k in K, in order:
       a. k.actor_id() == c.actor_id                                         (actor)
       b. every op in k.decode().operations targets record.source_obj and
          inserts or deletes characters; no put on the root, no new object,
          no mark, no increment                                              (shape)
       c. the text after k is a sequence of Unicode scalar values            (encoding)
       d. UTF-8 length of the text after k ≤ max_text_bytes                  (too-large)
          k's raw bytes ≤ max_change_bytes; its op count ≤ max_change_ops    (limit)
       e. the document is not draining, retired, or of a retired generation (draining / retired)
       f. c's grant is still valid                                           (revoked)
       a rejected k also rejects every change in K that depends on it
  5. if any change was accepted:
       BEGIN; insert one incremental chunk with the accepted changes' raw bytes,
              the admission row and the new accepted frontier; COMMIT          -- durable (§6)
       canonical.apply_changes(accepted)
       send ack(c, canonical.get_heads()); wake every other channel's sync loop (relay)
  6. if any change was rejected:
       send rejected(c, live-change-rejected, reason, hashes, canonical heads); close c;
       drop c.staging and c.sync_state; write the audit record (Policy 1 §8)
```

- **Nothing reaches the canonical document, the working store or another participant before step 5.** A rejected
  change lives only in the dropped staging copy and on the client.
- **The text after k** is read from the staging copy as K is applied in order. With `utf16-indexing`, a JS client that
  inserted half a surrogate pair is caught at 4c; what Automerge stores for a lone surrogate inserted from JS is
  recorded by spike A3.
- **Effect check, as defence in depth.** After step 5 the owner checks that the root still has exactly the key
  `source` with the same object id. A failure is a defect: the owner stops serving the document and raises an attention
  item.
- **Persisted before acknowledged.** `ack` is sent only after the commit: SQLite in WAL mode with `synchronous=FULL`,
  PostgreSQL with synchronous commit, a Durable Object after its output gate opens
  ([Storage adapters 1 §§5, 7](storage-adapters-1.md)). A change the client never saw acknowledged is resent after
  reconnection; applying it twice is a no-op.
- **Reset.** After `rejected`, the client reloads its copy at `canonical_heads` (a fresh join and attach), keeps its
  rejected changes as a draft, and never resends them.

### 4.5 What is not known yet

All `staged` until spike A:
- the exact shape of `ExpandedChange` operations at 0.12.0 (object id, key or element, action, value) and how a text
  splice appears in it, so that step 4b can be written as code;
- whether `sync::Message` exposes its changes, so that step 4 could run before step 2 without a staging copy; if it
  does, staging copies become an optimisation rather than a necessity;
- the memory of one staging copy per connection on a 2 MiB note with a long history, against `max_staging_bytes`. The
  fallback is one staging copy per document, reset after every frame, which serialises admission per document;
- whether `get_changes` on the staging copy returns causal order in every case, including after a reconnect that
  delivers a long offline history;
- whether a client can hide work in a change that passes 4b (deletions of elements the canonical document never had);
  the effect on the text, which is what people see and publish, is bounded by 4c–4d.

### 4.6 Presence

Presence messages are relayed only to connections allowed to see the document and are never persisted. The owner keeps,
per document, the participants (actor, role, kind, since) and the line ranges changed in the last 30 s, computed from
admitted changes, and returns them as the presence summary of a `live` read
([Collaboration §6](../spec/pkf-0.18-collaboration.md)).

---

## 5. Editor bindings

[Collaboration §3](../spec/pkf-0.18-collaboration.md) owns the binding rules and the qualification vectors. This is
the first binding, **`codemirror6-pkf@1`**, for CodeMirror 6 in the web app and the desktop app.

### 5.1 Offsets

- **Units.** CodeMirror positions are JavaScript string indices (UTF-16 code units). `@automerge/automerge` 3.5.0 and
  the owner (built with `utf16-indexing`) count text in UTF-16 code units, so an editor position is a document
  position whenever both hold the same string.
- **Line separators.** `EditorState.lineSeparator` defaults to undefined: CodeMirror then splits lines at `\r\n`,
  `\r` and `\n` (the pattern `/\r\n?|\n/`) and joins them with `\n`. When the facet is set, only that exact string
  separates lines ([`@codemirror/state`](https://github.com/codemirror/state);
  [reference](https://codemirror.net/docs/ref/#state.EditorState^lineSeparator)). With the default, a note containing
  CR has more code units in the document than in the editor, and every splice after the first CR lands early
  (Fable M5). So:
  - **Without the `cr` capability** the binding never binds a note whose text contains U+000D
    (`live-bind-unsupported`, reason `cr`). `codemirror6-pkf@1` ships this way.
  - **With `cr`** (a later qualification, `staged`): a note whose every line terminator is CRLF is bound with
    `lineSeparator: "\r\n"`, so the editor joins lines with CRLF and positions correspond. A note with a lone CR or
    with mixed terminators is never bound by this binding.
- **BOM.** A leading U+FEFF is one code unit in both, is preserved, and does not by itself prevent binding. The binding
  may hide it with a replacing decoration; it never deletes it.
- **Surrogate pairs.** A transaction whose changed range starts or ends between the halves of a surrogate pair is not
  recorded; it suspends the binding (§5.2).

### 5.2 Recording only what the person did

automerge-codemirror 0.2.0 applies every document-changing transaction except its own. `codemirror6-pkf@1` records a
transaction as a change only when **all** of these hold:
1. `tr.docChanged`;
2. `tr.isUserEvent(e)` for one of `input`, `delete`, `move`, `undo`, `redo`. These are CodeMirror's core user events;
   `isUserEvent` also matches their dotted refinements (`input.type`, `input.type.compose`, `input.paste`,
   `input.drop`, `input.complete`, `delete.selection`, `delete.forward`, `delete.backward`, `delete.cut`, `move.drop`);
3. the transaction carries neither `Transaction.remote` nor the binding's own reconciliation annotation;
4. the view still shows the bound note: the host's identity for the view's file equals the bound document's path at
   the moment of the transaction.

Remote changes are dispatched with `Transaction.remote.of(true)` and `Transaction.addToHistory.of(false)`, so a
person's undo never undoes someone else's typing.

**Suspension.** Any other document-changing transaction suspends the binding, as Collaboration requires: the binding
stops sending, re-reads the document, aligns the view to it with one transaction marked remote, and keeps the
divergent buffer text as a local draft, reporting `live-bind-unsupported` with reason `non-user-transaction` or
`view-changed`. The draft is offered to the person and never sent as their edit. A file switch, a reload from disk, a
Properties edit, a template insertion or another extension's dispatch therefore never reaches the document as
keystrokes (Fable M6).

**Initial alignment.** The binding attaches only when the view's text equals the document's text at the attached heads;
otherwise it replaces the view's text with one remote transaction and keeps the old view text as a local draft.

**Hosts.** The web app and the desktop app embed the binding. Obsidian is not bound; spike D measures whether its
editor could meet these conditions.

**Qualification record** for a binding row: `{"binding": "codemirror6-pkf@1", "editor": "codemirror6@<@codemirror/state
version>", "platform": "web-chromium-131", "capabilities": ["bom"], "vectors": "<kit version>", "report":
"sha256:…"}`.

---

## 6. Storage of working state

Working state is `operational-recovery` ([Core r18 §3](core-r18.md)): document records, the engine documents of every
retained generation, actor maps, joins, admissions, applied steps and inputs, publication intents and records,
branches and sync states. In a database store it lives in the vault's database, in `x_core_live_` tables beside
`pkf-store/3`, so a publication and its record commit in one transaction. On the folder profile it lives in
`live.sqlite` in device state ([Core r18 §3](core-r18.md)). It is never part of the logical vault, a manifest, a tree
hash, a copy or an ordinary take-out.

### 6.1 Tables

SQLite spelling. On PostgreSQL `BLOB` is `bytea`, `INTEGER` is `bigint`, timestamps are `timestamptz`, JSON is `jsonb`.

```sql
CREATE TABLE x_core_live_documents (          -- the document record of Collaboration §2
  document           TEXT PRIMARY KEY,         -- 'ld_' + 26 base32
  vault              TEXT NOT NULL,
  store_id           TEXT NOT NULL,
  store_generation   INTEGER NOT NULL,
  generation         INTEGER NOT NULL,         -- current document generation, from 1
  path               TEXT NOT NULL,
  record_id          TEXT,
  state              TEXT NOT NULL CHECK (state IN
                       ('closed','opening','open','publishing','closing','draining','recovering','retired')),
  owner_instance     TEXT,
  owner_term         INTEGER,                  -- the path term, compared as (store_generation, owner_term)
  source_obj         TEXT NOT NULL,            -- Automerge object id of root key 'source' in the current generation
  accepted           TEXT NOT NULL,            -- JSON: sorted change hashes
  store_raw_hash     BLOB NOT NULL,
  store_heads        TEXT,                     -- JSON, or NULL when the store state is not a document state
  store_publication  TEXT,
  last_publication   TEXT,
  pending_publication TEXT,
  visibility_digest  TEXT NOT NULL,            -- 'sha256:…' of {"pkf_visibility":1,"masks":[]}
  eligibility        TEXT NOT NULL,            -- JSON
  holds              TEXT NOT NULL DEFAULT '[]',
  retired_at         TEXT,
  retired_reason     TEXT,
  created_at         TEXT NOT NULL
);
CREATE UNIQUE INDEX x_core_live_documents_path ON x_core_live_documents (store_id, store_generation, path)
  WHERE state <> 'retired';

CREATE TABLE x_core_live_generations (
  document     TEXT NOT NULL REFERENCES x_core_live_documents(document),
  generation   INTEGER NOT NULL,
  stack        TEXT NOT NULL,                  -- the stack id (§2.2)
  engine_id    TEXT NOT NULL,
  reason       TEXT NOT NULL CHECK (reason IN ('genesis','compaction','clean-share','reset')),
  genesis_raw_hash BLOB NOT NULL,
  created_at   TEXT NOT NULL,
  retired_at   TEXT,
  grace_until  TEXT,
  PRIMARY KEY (document, generation)
);

CREATE TABLE x_core_live_chunks (              -- engine storage: snapshots and incremental changes
  owner_ref    TEXT NOT NULL,                  -- a document id, or a branch id for a branch's own engine document
  generation   INTEGER NOT NULL,
  seq          INTEGER NOT NULL,               -- strictly increasing per (owner_ref, generation)
  kind         TEXT NOT NULL CHECK (kind IN ('snapshot','incremental')),
  heads        TEXT NOT NULL,
  sha256       BLOB NOT NULL,
  data         BLOB NOT NULL,                  -- save(), or the accepted changes' raw bytes; within the row limit
  created_at   TEXT NOT NULL,
  PRIMARY KEY (owner_ref, generation, seq)
);

CREATE TABLE x_core_live_actors (              -- the actor map of Collaboration §5
  actor_id     TEXT PRIMARY KEY,               -- engine actor id, hex
  document     TEXT NOT NULL,
  generation   INTEGER NOT NULL,
  actor        TEXT NOT NULL,                  -- PKF actor: 'human:anna', 'agent:…', 'outside:git', 'process:plainkeep-live'
  principal    TEXT,
  surface      TEXT NOT NULL CHECK (surface IN ('connection','operations','input','owner')),
  via          TEXT,
  join_id      TEXT,                           -- for a participant's connection
  owner_instance TEXT NOT NULL,
  created_at   TEXT NOT NULL
);

CREATE TABLE x_core_live_joins (
  join_id      TEXT PRIMARY KEY,
  document     TEXT NOT NULL,
  generation   INTEGER NOT NULL,
  branch       TEXT,
  principal    TEXT NOT NULL,
  live_role    TEXT NOT NULL CHECK (live_role IN ('watch','branch','edit')),
  actor_id     TEXT NOT NULL,
  attach_token_sha256 BLOB NOT NULL,           -- the token itself is never stored
  attach_expires_at TEXT NOT NULL,
  attached_at  TEXT,
  left_at      TEXT
);

CREATE TABLE x_core_live_admissions (          -- one row per admitted frame and per rejection
  document     TEXT NOT NULL,
  generation   INTEGER NOT NULL,
  join_id      TEXT NOT NULL,
  chunk_seq    INTEGER,                        -- NULL for a rejection
  accepted     INTEGER NOT NULL,
  rejected     INTEGER NOT NULL,
  reason       TEXT,                           -- the live-change-rejected reason
  hashes       TEXT,                           -- JSON: rejected change hashes
  at           TEXT NOT NULL
);

CREATE TABLE x_core_live_steps (               -- Operations steps applied (idempotency)
  step_ref     TEXT PRIMARY KEY,               -- 'pkf-step:' + 32 hex (Collaboration §6)
  document     TEXT NOT NULL,
  generation   INTEGER NOT NULL,
  change_hash  TEXT NOT NULL,
  heads        TEXT NOT NULL,
  result       TEXT NOT NULL,                  -- JSON: the recorded step result
  publication  TEXT,                           -- set when a publication includes the change
  at           TEXT NOT NULL
);

CREATE TABLE x_core_live_inputs (              -- whole-file inputs, at most once per delivery
  delivery     TEXT PRIMARY KEY,
  document     TEXT NOT NULL,
  generation   INTEGER NOT NULL,
  source       TEXT NOT NULL,
  outcome      TEXT NOT NULL CHECK (outcome IN ('merged','proposed','nothing')),
  change_hash  TEXT,
  proposal     TEXT,
  at           TEXT NOT NULL
);

CREATE TABLE x_core_live_publications (        -- Collaboration's publication record, plus its state
  id           TEXT PRIMARY KEY,               -- 'lpub_' + 26 base32
  document     TEXT NOT NULL,
  generation   INTEGER NOT NULL,
  seq          INTEGER NOT NULL,               -- contiguous per document across generations
  state        TEXT NOT NULL CHECK (state IN ('intent','committed','not-committed','unknown','held')),
  heads        TEXT NOT NULL,
  base_raw_hash BLOB NOT NULL,                 -- X
  published_raw_hash BLOB NOT NULL,            -- sha256(N)
  vault_revision TEXT,                         -- 'rev:<store_id>/<generation>/<sequence>' once committed
  record       TEXT,                           -- the canonical JSON record (RFC 8785) once committed
  at           TEXT NOT NULL,
  UNIQUE (document, seq)
);

CREATE TABLE x_core_live_branches (
  branch       TEXT PRIMARY KEY,               -- 'lbr_' + 26 base32
  document     TEXT NOT NULL REFERENCES x_core_live_documents(document),
  generation   INTEGER NOT NULL,
  author       TEXT NOT NULL,                  -- PKF actor
  run_id       TEXT,                           -- one open branch per author, note and run
  base_heads   TEXT NOT NULL,
  base_raw_hash BLOB NOT NULL,
  engine_id    TEXT NOT NULL,
  proposed_heads TEXT,
  approved_result_raw_hash BLOB,               -- the merged result the person approved
  state        TEXT NOT NULL CHECK (state IN ('open','proposed','merged','discarded','retired')),
  created_at   TEXT NOT NULL,
  closed_at    TEXT
);
CREATE UNIQUE INDEX x_core_live_branches_open ON x_core_live_branches (document, author, COALESCE(run_id, ''))
  WHERE state = 'open';

CREATE TABLE x_core_live_sync_states (         -- optional: cheap reconnects per device install
  document     TEXT NOT NULL,
  client_id    TEXT NOT NULL,
  data         BLOB NOT NULL,                  -- the encoded sync::State
  at           TEXT NOT NULL,
  PRIMARY KEY (document, client_id)
);
```

### 6.2 Storage compaction

Storage compaction rewrites storage without touching history: when a generation has more than 256 incremental chunks,
or more than 4 MiB of them, since its last snapshot, the owner writes one `save()` snapshot and deletes the older
chunks of that generation in one transaction
([Automerge: storage](https://automerge.org/docs/reference/under-the-hood/storage/)). Both thresholds are `staged`.

### 6.3 Retention defaults

[Collaboration §10](../spec/pkf-0.18-collaboration.md) names the periods and what retention must keep. The defaults,
all `staged`:

| Period | Default | Governs |
|---|---|---|
| Keystroke history retention | 30 days | A closed document whose oldest change is older than this is eligible for a compaction generation |
| Publication history window | 365 days | How long publication records are kept, across generations |
| Grace period | 30 days | How long a retired generation's chunks are kept, so a returning client is told the new generation and can submit its text with a proven base |

When a retired generation's grace period has ended and none of its heads is the base of an open branch, a pending
branch proposal or a step whose publication is pending, its chunks are deleted. Its publication records stay for the
publication history window.

**History and authorisation.** No message or operation returns a `save()`, a chunk or a change history to a principal
that lacks the history grant ([Collaboration §11](../spec/pkf-0.18-collaboration.md)); `attached` hands a client the
document through the sync protocol, which a principal with read access may receive. A restricted share gets a clean
generation, so its participants never receive the unrestricted history.

**Backups** carry the `x_core_live_` tables with the vault database ([Deployments 1 §6](deployments-1.md)). A restore
starts a fresh store generation and retires every document (§3.6).

---

## 7. Qualification and the spike

### 7.1 The four-part spike

About two weeks for one developer with agents (Fable §7), run in M0–M1 as the "Automerge admission and offsets"
investigation. Each part ends in a number that decides something.

**A. Convergence, admission and cost**, on stack P, with arms S and J for comparison.

| Part | Build | Measure | Pass |
|---|---|---|---|
| A1 Convergence | The owner of §3 with a SQLite working store; a headless JS fuzz client on `@automerge/automerge` 3.5.0; the owner applying Operations splices | 500 random histories of 2–4 clients plus the owner: astral characters, combining marks, CRLF, lone CR, a BOM, U+FEFF inside the text, offline segments and reconnects | The UTF-8 of `source` is byte-identical on every peer at quiescence in 500 of 500 with the server on `utf16-indexing`; repeated with `utf8-indexing` as a control |
| A2 Offsets | The codec's line index converting PKF positions and UTF-8 offsets to UTF-16 | 10,000 random positions and ranges, including inside surrogate pairs and CRLF | 0 mismatches; a position inside a scalar value is refused, never rounded |
| A3 Admission | A malicious client | Each case of Collaboration's admission vectors: a foreign actor, an assignment of `source`, a new root key, a mark, a change to another participant's branch, each limit exceeded, a missing dependency, a lone surrogate from JS, a valid change after an invalid one in one frame | 100% rejected with the right reason before any write to the working store and before any relay (checked in the store and on two other peers); other channels unaffected; the client resets and converges; its draft is kept |
| A4 Cost | A 2 MiB note with 200,000 changes | Owner load time; owner memory per such document and per staging copy; `save()` size; admission latency per keystroke frame (p50, p95); first sync to a fresh browser; staging catch-up after a 1,000-change offline segment | Hypotheses deciding the 2 MiB limit and `max_staging_bytes`: load ≤ 1 s, ≤ 100 MiB per document, ≤ 64 MiB per staging copy, admission p95 ≤ 5 ms, browser first sync ≤ 3 s. If missed, the limit is lowered to the size that meets them, or the per-document staging copy of §4.5 is used |
| A5 Durability | Kill the owner between every two steps of §4.4 | Changes lost, duplicated, acknowledged but missing | No acknowledged change lost; none applied twice; every client converges after a successor loads |
| A6 Arms | A1 and A4 on S and J | Can a peer be held read-only? Can a change be inspected before it is stored or relayed? Do two server instances on one store see each other's changes? Can a document be cloned at given heads? | Recorded; decides whether S or J stays the fallback |

Decides: Fable m6 (index units), C5 and M3 (admission), M7 (one owner), the 2 MiB limit, P against S and J.

**B. Publication cost.**

| Build | Measure | Pass |
|---|---|---|
| The publication loop into `pkf-store/3` on SQLite and PostgreSQL, in a vault with a 10,000-entry manifest (a subset of the benchmark vault), driven by a typist replaying recorded typing with pauses | Cost per publication (time; bytes written: contents row, manifest delta, head, decoded rows, receipt and publication record); store growth per hour of typing at idle 2 s, 10 s and 15 s with a 60 s maximum; a concurrent 50-step batch from another writer (retries, completion time); ten notes typed at once with and without grouping; a kill at every step of a publication on both profiles and on a folder store | No publication lost or applied twice after a kill; the folder kill between write and record yields `publication-ambiguous`, never a duplicated insertion; the batch completes within its deadline with head-only losses not counted; growth and contention recorded per cadence. The defaults stay 10 s and 60 s unless growth or contention exceeds the budget of [Core r18 §16](core-r18.md) |

Decides: Fable M8 (cadence), grouping, the retry rule.

**C. Inputs from a lagging carrier.**

| Build | Measure | Pass |
|---|---|---|
| A scripted carrier delivering whole-file versions with 5–30 s lag and sometimes redelivering older versions, while live typing continues; every typed token unique. Three intake algorithms: (i) r17's fork at the last served state; (ii) Replication's merge with the candidate-base check, a proposal otherwise; (iii) a merge against the nearest retained state, as a control | Tokens lost, duplicated and parked in proposals over 1,000 histories, including a deliberate revert to a retained state and a recovery with an unsettled publication (Fable M1) | For (ii): zero lost and zero duplicated tokens; the revert survives as an edit or a proposal, never overwritten; the proposal rate is reported. If (ii) fails, collaborative documents never take whole-file inputs from carried folders |

Decides: C1, C2 and M1, and whether Collaboration's input table holds as written.

**D. The Obsidian probe.**

| Build | Measure | Pass |
|---|---|---|
| A 200-line Obsidian plugin, no server, logging every editor transaction: `docChanged`, the `userEvent` annotation, the view's file before and after | A file switch in one tab; an external file write; a Properties edit; a rename; a Templater insertion; undo after a file switch; a change delivered by Obsidian Sync; whether a programmatic dispatch triggers autosave | The four conditions of §5.2 separate typing from every other case in every logged transaction. Otherwise Obsidian live joining stays a research note |

**Exit.** A1 converges 500 of 500 under one index unit; A3 rejects 100% before persistence; C(ii) loses and duplicates
nothing; D shows a transaction-level test. B sets the cadence.

### 7.2 The multiplayer milestone

M9's proof: cross-language convergence, durable acknowledgement, authorisation, crash recovery, offline reconnect and
exact folder take-out on the chosen stack; Collaboration's vectors passing; and step 11 of the benchmark vault's
journey ("co-edit a document and resolve a delayed outside save") passing without loss.

### 7.3 Requalifying the stack

Changing any pinned version reruns A1–A5, B's kill tests, C(ii), the binding vectors for each qualified editor row and
the M9 suite, and publishes the new version matrix only after they pass. A release that changes the storage format or
the sync protocol also reruns loading of every chunk format the working store holds, and gets a new stack id.

---

## 8. Watched research

Nothing here is a dependency. Each row names what would make plainkeep revisit it.

| Item | What it is | Why it matters | Revisit when |
|---|---|---|---|
| **Eg-walker** | A collaborative text algorithm that keeps a plain event graph and builds CRDT state only to merge concurrent edits ([Kleppmann, 2 Apr 2025](https://martin.kleppmann.com/2025/04/02/eg-walker-collaborative-text.html)) | Load time, long histories and memory are where Automerge text costs most (A4) | A4 forces a lower eligibility limit, and an implementation with a sync protocol and Rust and JS bindings exists |
| **Keyhive** | Automerge's access control and end-to-end encryption layer (§2.1) | Cryptographic multi-party access is a later capability; server-mediated authority comes first | It leaves alpha, works without automerge-repo, or plainkeep needs end-to-end encryption |
| **Subduction** | The sync and storage system under automerge-repo 3.0 | It may become the only maintained repository layer, and may change the wire protocol | automerge-repo 3.0 is stable and documents its wire compatibility, or a Rust server supports it |
| **Signed changes** | Authors per actor now; signatures for provenance and revocation next | Attribution is a record, not proof; an authenticated connection is not proof of the author of every forwarded change | Signed changes ship: admission can then verify authorship, not only the channel's actor |
| **Author masking** | `maskAuthor` and its companions | Prohibited in the canonical view | Never for publication; a client may use it locally once a policy for that exists |
| **Cambria** | Ink & Switch's lenses between schema versions ([Cambria](https://www.inkandswitch.com/cambria/)) | The document root holds one key; a second document structure would need a migration of every working document | A second document structure is proposed |
| **Teamtype** (formerly Ethersync) | Co-editing of local text files from any editor, on Automerge ([teamtype](https://github.com/teamtype/teamtype)) | The nearest system to editor-agnostic co-editing of a folder (Fable §5) | Before Obsidian live joining or a non-CodeMirror binding is designed |
| **Patchwork** | Ink & Switch's branches and review | Whole-branch review follows it | Hunk acceptance is reopened |
| **Formal verification of local-first access control** | [arXiv 2604.23560](https://arxiv.org/abs/2604.23560) | These guarantees remain a hard systems problem; supports starting server-mediated | Keyhive is reconsidered |
| **Other implementations** | A Go implementation and `automerge-py` (November 2026 report) | Independent readers of an exported history | A history export format is specified |

Page 37's Keyhive and samod rows are corrected in [Collaboration §14](../spec/pkf-0.18-collaboration.md); Page 37's
choice of "the automerge-repo protocol on samod" is superseded by §2.3.

This document owns no diagnostic code. The codes it uses (`live-change-rejected`, `live-bind-unsupported`,
`publication-held`, `live-generation-retired`, `live-draining`, `session-unavailable`) are
[Collaboration §13](../spec/pkf-0.18-collaboration.md)'s; `generation-retired` is Transfer's.

---

## Changes from Core r17

**Changed**
- The live service on samod with automerge-repo clients (r17 §7.3) becomes a document owner on Automerge's own sync
  protocol, with samod and automerge-repo 2 as comparison arms; stacks are named by stack ids (§2, R233).
- Actor checks "after the fact" (r17 §7.8) become admission through a per-connection staging copy before persistence
  and relay (§4.4, R226; fixes C5 and Fable M3).
- The `pkf` flush record inside the document is removed; document records and publication records live in
  `x_core_live_` tables (§6, R226, R227).
- Flushes become publications with Collaboration's record and procedure; defaults move from 2 s / 30 s to
  10 s / 60 s, as hypotheses (§3.5, R227, R231).
- The session writer and the sync server become one owner process per document (§3, Fable M7).
- Server text units move from UTF-8 to UTF-16 code units (§2.3, Fable m6).
- Outside edits merged by forking at an inferred base become whole-file inputs from the replica service (§3.4, R228).
- Recovery settles from durable evidence and holds ambiguous outcomes (§3.6, R230; Fable M1, Astra M10).
- Epochs become document generations with retention defaults (§§3.6, 6.3, R230).

**New**
- Stack ids and the version matrix (§§2.2, 2.4). The `org.plainkeep.live.1` framing, joins with attach tokens, and the
  three kinds of done on the wire (§4, R235). Default limits (§4.3). The binding `codemirror6-pkf@1` with the
  user-event and view-identity conditions (§5, R231). Grouping and fairness (§3.5). The four-part spike (§7) and the
  watched research list (§8).

**Removed**
- Live-document replication between members, the side channel, live-map versions, member locations, the known-state
  kinds, and Obsidian live joining (R234). Merging a branch by hunk (R229).
- The tables `x_core_live_known`, `x_core_live_locations`, `x_core_live_epochs`, `x_core_live_map_versions`,
  `x_core_live_objects` and `x_core_live_flushes`.
