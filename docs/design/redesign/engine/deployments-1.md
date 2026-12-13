---
doc: deployments-1
title: "Deployments 1 · embedded, node, cloud and edge"
kind: engine
status: current
date: 2026-12-13
---
# Deployments 1 · embedded, node, cloud and edge

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [Core r18](core-r18.md) · **New in r18**; takes over the
hosts table of [Core r17 §4.2](core-r17.md), the topologies, node roles and cloud parts of
[Core r17 §11.2](core-r17.md), and the database-store backup recipe of [Core r17 §8.2](core-r17.md)

**See also:** [PKF Essentials 0.18](../spec/pkf-essentials-0.18.md) · [Core r18](core-r18.md) ·
[Page 39 · Decisions](../pages/39-review-response.md) · [Page 39 · Design proposal](../pages/39-design-proposal.md) ·
[Storage](../spec/pkf-0.18-storage.md) · [Store-SQL](../spec/pkf-0.18-store-sql.md) ·
[Transfer](../spec/pkf-0.18-transfer.md) · [Storage adapters 1](storage-adapters-1.md) · [Live 1](live-1.md) ·
[Replica 1](replica-1.md) · [Runtime 1](runtime-1.md) · [Policy 1](policy-1.md)

The same vault, with the same bytes, runs in four deployment shapes: inside an application on one device, on a
personal node, as a conventional cloud service, and (experimentally) on Cloudflare's edge. This document is how each
shape is assembled from Core's crates and adapters, what runs where, and how each is operated: backups, restores,
upgrades and schema migrations.

**Decisions.** R193 (profiles), R196 (collection), R200 (service recovery backups), R201 (fresh generations), R206
(hosting reservations), R208 (the edge profile), R214 (one coordinator per vault), R226 (one owner per document),
R230 (restores retire live documents), R236 (four version systems) and R242 (M6, M7, M11) of
[Page 39](../pages/39-review-response.md).

**What has run.** The carrier, backup and two-machine evidence cited here ran in earlier rounds. No deployment shape
has run as described. Embedded and local are `staged` until M1–M2, the node until M6, the cloud until M7 (with an
early PostgreSQL and S3 investigation in M1), the edge until M11 ([Core r18 §18](core-r18.md)). Platform facts are
cited from their documentation.

---

## 1. Scope

| Question | Owner |
|---|---|
| What each level A0–A5 is and which claims it makes | [Suite §3](../spec/pkf-0.18.md), [Conformance §2](../spec/pkf-0.18-conformance.md) |
| Profiles, publication, hosting reservations, the migration contract | [Storage §§3, 4, 10](../spec/pkf-0.18-storage.md) |
| Backups, service recovery backups, restore and generations | [Transfer §§6–7](../spec/pkf-0.18-transfer.md) |
| How each adapter keeps its promises | [Storage adapters 1](storage-adapters-1.md) |
| Document owners | [Live 1 §3](live-1.md) |
| Replicas, carriers and route qualification | [Replica 1 §5](replica-1.md) |
| Leases, jobs and budgets | [Runtime 1](runtime-1.md) |
| Authentication, remote surfaces, tenancy policy and audit | [Policy 1 §§7–8](policy-1.md) |
| **What runs where in each shape, and how it is operated** | **This document** |

**Topologies.** The topologies (Git home, laptop solo, laptop personal, personal node, hosted, edge), what each
copies, how files move, where history and backups live and how agents reach the vault are
[Core r18 §14](core-r18.md)'s. Each is assembled from the shapes below:

| Topology | Shape | Level |
|---|---|---|
| Git home | §2 where Core runs at all | A0–A1 (A2 optional) |
| Laptop: solo, Laptop: personal | §2 | A2/A3 |
| Personal node | §2 on the computer and phone, §3 on the node | A4 |
| Hosted | §4, with §2 on members' devices | A5 |
| Edge (experimental) | §5, with §2 on members' devices | A5 |

Moving from one topology to another is a change of hosts or a transfer ([Transfer §§2–3](../spec/pkf-0.18-transfer.md)),
never a change of the vault. r17's "live replication" topology is cut.

---

## 2. Embedded and local

Core is a library first. An application links the crates it needs; nothing requires a server.

```
   Application process (CLI, desktop app, MCP server, Obsidian bridge)
     ├── pkf-codec · pkf-tree · pkf-model · pkf-query           portable libraries
     ├── plainkeep-kernel                                        plans, authority, receipts, recovery
     ├── plainkeep-store-fs  (folder)  or  plainkeep-store-sql (sqlite-directory)
     ├── plainkeep-index      (optional)                         projections
     └── plainkeep-runtime    (optional, bounded)                jobs and modules
   Device state: index.sqlite · plans.sqlite · replica.sqlite · live.sqlite · custody/   (Core r18 §3)
```

**How each host supplies the kernel's interfaces** ([Core r18 §4](core-r18.md)):

| Host | Storage adapter and write route | `Lease` | `StateStore` |
|---|---|---|---|
| CLI, desktop app, MCP server (native) | `folder` with custody and the plan journal, or `sqlite-directory` for a local database application ([Storage adapters 1 §§4–5](storage-adapters-1.md)) | `flock` on `<device state>/engine/<context>/writer.lock` | rusqlite, WAL, in device state |
| Obsidian desktop | The native engine as a child process of the plugin; the bridge commits Markdown edits through `vault.process` with the precondition inside the callback, reports each save's loaded base, and leaves native rename side effects to Obsidian ([Hosts §2](../spec/pkf-0.18-hosts.md)) | The native engine's | The native engine's |
| Obsidian mobile | An in-process folder adapter: `vault.process` for single Markdown edits, new files as `.part` then rename, **no plans with dependent steps** (they become proposals for a desktop); `durability: written` ([Storage adapters 1 §4](storage-adapters-1.md)) | In-process (one process) | **Read-only** in-memory SQLite (WebAssembly, inlined in the plugin) built from Obsidian's file list and the files' bytes |
| Web app in a browser | Talks to a node or the cloud; a local copy of the collaborative documents it opened ([Live 1 §2](live-1.md)) and a read cache | — | SQLite WebAssembly on OPFS for the read cache, best-effort: browser storage can be evicted, and the app shows "not yet acknowledged" while changes exist only in the browser |

**Local placement rules** are Core's ([Core r18 §3](core-r18.md)): device state never in a replicated folder, never on
FAT32 or exFAT, inside a Git checkout only in the per-worktree Git directory, and explained to the person at the first
write. A local `sqlite-directory` store follows the same rules, so its database and object directory live in
Application Support (macOS), the app's data directory (Linux, Windows, iOS), never in a synced folder.

**Collaborative documents locally.** The desktop app embeds a document owner for documents it serves to itself and to
agents on the same machine ([Live 1 §3](live-1.md)), with working state in `live.sqlite`. Two devices of one person
co-editing need a node or the cloud as owner: there is no peer-to-peer ownership.

---

## 3. Personal node

The easiest self-hosted shape: one process on an always-on machine (a Mac mini, a small Linux server or VPS) that a
person runs for themselves or a small team. No distributed queue, no container orchestration, no external vector
database and no separate authentication service are needed (Astra 13c §4.6).

```
        HTTP · MCP · WebSocket (live) · replica protocol
                         │  (private network: Tailscale or SSH; never a public port)
                         ▼
   ┌───────────────── plainkeep node (one process) ─────────────────┐
   │  surfaces: plainkeep serve (MCP over HTTPS and SSH, HTTP API)   │
   │  kernel · policy and effect gateway · scheduler                  │
   │  document owners (Live 1 §3)      replica partner (Replica 1)    │
   │  bounded workers (Runtime 1): extraction, index, agents, Git     │
   └───────┬─────────────────────────────┬──────────────────────────┘
           ▼                             ▼
   SQLite: store metadata,        local object directory
   receipts, x_core_* state       objects/sha256/<hex>
   (sqlite-directory)             (or the folder itself, `folder` profile)
```

**Store.** Either profile:
- **`sqlite-directory`**: the node's store is SQLite plus an object directory on the node's disk; the person's laptop
  folder is a replica of it ([Replica 1](replica-1.md)). This is the shape the M6 proof targets.
- **`folder`**: the node holds one more carried copy of the folder (iCloud on a Mac node, Syncthing or Git otherwise),
  reconciled by the replica service, and indexes it; edits from the laptop arrive through the carrier.

**The node's authority** is Core's ([Core r18 §14](core-r18.md)): the node is a member of kind `server`; it writes its
own records (scheduled outputs, connector imports, history) and **proposes** every edit to the person's notes, which
the computer, the applying member, applies once the person accepts. On a collaborative note its agents work on
branches. It runs collaborative documents only for notes no carrier carries, until the M8 and M9 proofs have passed.

**Working state** (receipts, the outbox, collaborative working state, job checkpoints) is in the same SQLite database
as the store under `sqlite-directory`, so a publication and its receipt commit together; under `folder` it is in device
state on the node.

**Bounded workers.** Jobs run in a fixed pool, by default the number of cores minus one, at most four, each with the
memory and time budget [Runtime 1](runtime-1.md) gives it; long work never holds a database transaction. Heavy local
models (OCR, speech) run here when the node has them, otherwise on the computer.

**Security.** Agents and capture reach the node over a private network (Tailscale or SSH), never a public port, each
with a named, revocable token ([Policy §7](policy-1.md)). The node's tokens never leave it; its backups exclude
credentials.

**Where each part runs.** One engine, three places:

| Place | Role | What runs there |
|---|---|---|
| Computer (laptop) | Editor; applies proposals to the person's notes | Obsidian with the bridge (reports each save's loaded base); the desktop app; the CLI and terminal UI; local MCP for coding agents; the folder replica of the node's store; applies proposals from the node and phone once the person accepts them; heavy local models when the node has none |
| Phone | Capture, read, light edits | Obsidian mobile (single checked edits, proposals as files); share sheet and Shortcuts to capture (URL, text, photo, voice memo); on-device OCR and speech in the languages Apple supports; the web app or a remote MCP client to ask and search through the node |
| Node | Always on | The store or a carried copy; `plainkeep serve`; the scheduler; document owners for the web view and agents; the replica partner; jobs (daily runs, connectors, extraction, enrichment, index, embeddings); Git history from verified captures; backups to a second place |

| Job | Owner |
|---|---|
| Applying proposals to the person's notes, Obsidian writes | The computer, through its bridge |
| Scheduled workflows, agent runs, connectors | The node |
| History commits and pushes, vault backups | The node |
| Document owner and publications of notes edited in the node's web view or by its agents | The node ([Live 1 §3](live-1.md)) |
| The computer's device-state backup | The computer (§6.1) |
| Phone edits | Obsidian on the phone, over the carrier; agents on the phone reach the vault through the node |

**Bootstrap and restore.** A new node bootstraps its store from a verified copy ([Transfer §2](../spec/pkf-0.18-transfer.md))
or its carried copy, rebuilds its projections, and reports itself ready only after the delivery probe of
[Replica 1 §5](replica-1.md) has verified delivery for its carrier route. A node restored from backup starts a fresh
generation, serves read-only, reports its frontier, and writes only after the computer sponsors it as a new member;
its history repository is kept, and its first commit after restore says so.

**Freshness.** The node reports, per carrier route, the time of the last verified delivery and the number of
placeholders ([Replica 1 §5](replica-1.md)): "phone route last verified at …", never just "synced". With iCloud as the
carrier the node is a Mac; a Linux node uses Syncthing or Git, and an iCloud phone's route to it is relayed.

**Qualifying a carrier combination.** [Core r18 §14](core-r18.md) defines the six-step acceptance run (computer asleep
while the phone edits, wake and converge, an offline phone edit against a node proposal in both orders, an empty-peer
rebuild, a restore from an independent backup with the computer offline, a history commit under a live carrier write)
and the direct and relayed route classes. `plainkeep node qualify` (`staged`) runs it on the person's own devices:

| Step | How it is driven | What is recorded |
|---|---|---|
| 1 | The person puts the computer to sleep; the phone edits a probe note; the node polls its copy | The node's raw hash for the note and its route report, before the computer wakes |
| 2 | The computer wakes | Time to convergence on every copy; the freshness report clearing |
| 3 | The node raises a proposal on a probe note while the phone, offline, edits it; repeated in the other order | The proposal's terminal decision; both edits recoverable as versions |
| 4 | The delivery probe, on an empty peer on the node | File and feature-state delivery, separately |
| 5 | A restore of the node from its newest verified backup into a scratch location, computer offline | The backup's completeness; read-only serving; what the node's backup could not hold and whether the computer's device-state backup holds it |
| 6 | A history commit and push while the phone edits | The capture's verification; the egress check |

The result is a qualification record in the node's device state, named by the carrier combination and route class. A
node relying on a combination with no passing record reports `topology-unqualified` in `plainkeep doctor` and in its
description; it still works, without the recommendation.

---

## 4. Conventional cloud

The reference hosted implementation and where A5 starts (Astra 13c §4.6): PostgreSQL plus S3-compatible storage behind
one authenticated service.

```
                         Clients (web app, native app, MCP, HTTP, replicas)
                                         │
                                         ▼
                     Authenticated service (gateway: TLS, auth, routing)
        ┌──────────────────┬──────────────────┬──────────────────┬───────────────────┐
        ▼                  ▼                  ▼                  ▼
  publication          document owners    bounded job        policy and
  coordinator          (Live 1 §3)        workers            effect gateway
  (one per vault)                         (Runtime 1)        (Policy 1)
        └──────────────────┴─────────┬────────┴──────────────────┘
                                     ▼
                PostgreSQL (one schema per vault)  +  S3 (one prefix per vault)
```

| Part | What it is | Holds |
|---|---|---|
| **Gateway** | Terminates TLS, authenticates every request and connection ([Policy §7](policy-1.md)), routes a vault's requests to its coordinator and a document's WebSocket to its owner | Nothing durable |
| **Publication coordinator** | One per vault, holding the vault's writer lease (a row in the vault's schema with a generation-qualified term, [Runtime 1 §3](runtime-1.md)); runs every publication of that vault through the `postgres-object` adapter, groups due publications (grouping, [Live 1 §3](live-1.md)), assigns document owners | Leases and terms only |
| **Document owners** | `plainkeep-live` instances; each document has exactly one owner, found through its owner lease | Working state in the vault's `x_core_live_` tables |
| **Job workers** | Stateless processes that take job leases: indexing (decoding, full text, embeddings), agents and scheduled jobs, snapshots and Git-bridge runs, transfers. Long work never runs inside a publication transaction | Leases and checkpoints in the vault's schema |
| **Policy and effect gateway** | Checks grants, egress and budgets at the point of every effect ([Policy 1](policy-1.md), [Core r18 §9](core-r18.md)) | Audit records |
| **PostgreSQL** | One schema per vault: `pkf-store/3` and, beside it, `x_core_` tables (journal, receipts, outbox, working state, job state); `C` collation; synchronous commit | The source of truth for notes, the inventory and the head |
| **S3** | One prefix per vault under the published object layout; versioning on, with noncurrent versions expiring after more than the grace window; never publicly readable | Objects; vault snapshots |

**Tenancy.**
- **One schema and one bucket prefix per vault first.** A vault's tables are never mixed with another vault's.
- **Shared tables** (many vaults in one set of tables) are allowed only with a mandatory vault key on every row and
  every query, row security enabled and **forced**, a service role that owns none of the tables, and isolation tests
  against every query, relationship and object access. *"Table owners normally bypass row security as well, though a
  table owner can choose to be subject to row security with ALTER TABLE ... FORCE ROW LEVEL SECURITY"*
  ([PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)). Read views over shared
  tables are straightforward; inserts, deferred constraints and independent publication through them need their own
  qualification run (Astra 13b §7.3). How many schemas one database holds before catalog size, migrations and dumps
  become the limit is unmeasured; it is measured in M7 before shared tables are considered.
- **Raw bytes are served only after authorisation.** Knowing a SHA-256 grants nothing: no object URL is public, and a
  presigned URL is issued per object, after the caller's read of a revision that names it was authorised, and expires
  in minutes. Historical reads, exports and raw-object retrieval are separate grants ([Policy 1](policy-1.md)).
- **Full text and vectors** are derived extensions keyed by entry, raw hash, extraction version, chunk and model, in
  the vault's schema or a per-vault index; authorisation applies before any hit, snippet or count is returned.
- **The privileged independent-store interface** (direct SQL and bucket credentials for an independent reader or an
  exclusive publisher) is separate from application access, issued only to the vault's owner or an operator, and
  audited ([Storage §10](../spec/pkf-0.18-storage.md)).
- Organisations, members and roles are service policy, never written into the vault; writes carry the member as an
  actor, take-out carries actors and never roles.

**Bring your own bucket and database.** An organisation may give the service an S3-compatible bucket and a PostgreSQL
database it owns; the service then keeps nothing of the vault elsewhere except caches, and the `x_core_` tables live in
that database too. Migrations of such a database need the owner's approval (§6.3).

**Import and take-out** are [Transfer](../spec/pkf-0.18-transfer.md)'s copy and export, offered in the web app and the
API with the preview and the refusal list. Take-out is always available, complete, verified, and needs no support
request; it may be served from a vault snapshot.

**The independence test runs in the service's acceptance suite** against a bring-your-own store: with the service
stopped for that vault, an independent program reads every entry with SQL and the bucket, and publishes an edit with
Store-SQL's exclusive procedure; the service picks the edit up on restart. A second run makes the same edit while a
collaborative document on that note is open and expects the owner to take it in as a whole-file input with a proven
base ([Live 1 §3](live-1.md)).

**A cloud vault and a laptop folder.** One holds write authority, the service. The folder is a replica
([Replica 1](replica-1.md)), a take-out copy, or a `git-bridge` mirror whose changes arrive as checked plans or
proposals.

---

## 5. Cloudflare edge (experimental)

An experiment, not required for the first hosted release; a Durable Object investigation follows M1, and a
qualified adapter is M11's ([Core r18 §18](core-r18.md)). The adapter's design and the platform limits are
[Storage adapters 1 §7](storage-adapters-1.md).

```
                         Clients
                            │
                            ▼
                     Worker gateway  (auth, routing)
              ┌─────────────┼──────────────────────┐
              ▼             ▼                      ▼
     Vault Durable Object   Document owner DOs     Job queue DOs
     (one per vault)        (one per document)     (one per vault)
     ├── authoritative head and coordination
     ├── chunked note bytes
     ├── publication records and outbox
     └── references to R2 objects ──────────►  R2 (immutable objects, create-only)
              │
              ▼  (outbox envelopes)
     Optional D1 search and query projection  (derived; never owns the head)
```

- **The vault object is the publication boundary**: it serialises publication and nothing else. Document owners and
  work queues live in their own objects from the start, so a busy vault splits there before anything else (Astra 13c
  §4.6). A document owner publishes by calling the vault object, which rechecks revision and authority in its own
  synchronous commit.
- **Limits** that shape operations: a SQLite-backed Durable Object holds at most 10 GB; a row at most 8 MB; CPU per
  request 30 s by default, configurable to 5 minutes; a soft limit of about 1,000 requests per second per object
  ([Durable Objects limits](https://developers.cloudflare.com/durable-objects/platform/limits/)). A vault approaching
  10 GB of database-located bytes is moved to `postgres-object` by a transfer; there is no in-place split.
- **Backups and restore.** Durable Object storage offers point-in-time recovery to any moment in the last 30 days
  ([SQLite storage API](https://developers.cloudflare.com/durable-objects/api/sqlite-storage-api/)); D1 offers Time
  Travel for 30 days ([D1 limits](https://developers.cloudflare.com/d1/platform/limits/)). Either is a **restore**, so
  it starts a fresh generation, retires every collaborative document and quarantines stale peers, exactly as any other
  restore (§6.2). Service recovery backups are still taken (§6.1), because 30 days is a platform window, not a backup.
- **Independence.** Until an independent reader can read a vault without the Worker (an export of the object's tables
  plus R2 reads), the profile does not offer `independent-read`, and an A5 service on it makes that limit explicit in
  its claim record.

---

## 6. Operations, upgrades and migrations

### 6.1 Backups

What a backup must contain, verify and promise is [Transfer §6](../spec/pkf-0.18-transfer.md)'s (vault backups, service
recovery backups). How each shape takes them:

| Shape | Vault backup | Service recovery backup | Device-state backup |
|---|---|---|---|
| Embedded, `folder` | A pinned, verified capture of the folder to another disk ([Core r18 §13](core-r18.md)) | — | `plans.sqlite`, `replica.sqlite`, `live.sqlite`, custody, cursors, through the SQLite online backup API, to another disk |
| Embedded, `sqlite-directory` | The SQLite online backup API ([SQLite backup](https://www.sqlite.org/backup.html)) of a pinned revision plus the objects it reaches, copied by hash | The whole database (with `x_core_` tables) plus every reachable object | As above |
| Node | As the node's profile, to a second disk or a remote the person approved, on a schedule | The node's whole database plus objects | The computer keeps its own, on its own schedule: a node's backup cannot reconstruct a receipt the computer had not yet published |
| Cloud | Vault snapshots in the bucket under the per-generation namespace ([Transfer §5](../spec/pkf-0.18-transfer.md)) | A consistent copy of the vault's schema in one transaction snapshot (`pg_dump -n <schema>`, or a base backup with WAL for point-in-time recovery), plus every object the pinned manifests and the `x_core_` references reach, copied by hash and verified | — |
| Edge | Vault snapshots in R2 | An export of the vault object's tables at a pinned revision, plus the R2 objects; platform PITR as a supplement | — |

**Every service recovery backup is verified by restoring it**: into a fresh database, its head's tree hash recomputed
from the bytes and objects, compared with the pinned head's. Measured on `pkf-store/2`: a SQLite `VACUUM INTO` copy
passed `integrity_check` with equal rows; `pg_dump -n` restored into a fresh `C` database with equal rows. For folder
captures, 240 backups under adversarial writers gave 209 consistent restores, 31 loud failures and 0 silent
inconsistencies; a finished backup is published like a segment (fsync every file and directory, rename the attempt
folder, fsync the parent), without which a returned backup was missing after a simulated power cut in 27 of 272 states,
and with which in none of 861.

### 6.2 Restore

A restore always starts a **fresh generation** ([Core r18 §3](core-r18.md)); this runbook is the same in every
shape:

```
  stop or fence writers ──► restore into a fresh database / object prefix
          │                        │
          │                        ▼
          │             verify: tree hash of the restored head = backup's pinned head
          │                        │
          ▼                        ▼
  new generation recorded ──► retire every collaborative document (Live 1 §3)
          │                        │
          ▼                        ▼
  quarantine stale peers:   settle pending effects explicitly: each effect
  replicas bootstrap,       receipt without an outcome is shown, never
  clients get `retired`     re-run automatically (Runtime 1)
          │                        │
          └───────────┬────────────┘
                      ▼
          serve read-only, report the frontier ──► reopen for writing after a person confirms
```

- Snapshots, receipts, cursors, terms and collaborative documents of the old generation are evidence, never input
  ([Core r18 §3](core-r18.md)).
- A restore never restores credentials; tokens and provider configuration are re-issued.
- A device-state restore is never reopened in place: it is imported as evidence, and the device rejoins as new
  ([Replica 1 §2](replica-1.md)).

### 6.3 Upgrades

Plainkeep has four version systems: PKF (portable bytes and semantics), the Core API (operations and runtime
interfaces), module and contract versions, and store profile versions. An upgrade changes one or more; it never
changes how an unmodified vault is read.

| Upgrade | Embedded and node | Cloud | Edge |
|---|---|---|---|
| **Engine binary** (same store profile) | Stop, replace, start; recovery settles the plan journal | Rolling: a new instance takes leases as old ones release them. Coordinators hand off by lease expiry or release; document owners **drain** (final publication, `draining`, [Live 1 §3](live-1.md)) before releasing; job workers checkpoint | Deploy a new Worker version; objects pick it up on their next request |
| **Collaboration stack** ([Live 1 §2](live-1.md)) | As above, after requalification | Owners publish the new version matrix; clients outside it are refused at `hello` and update; a client never syncs with an owner outside its matrix | As Cloud |
| **Store profile** (`pkf-store/3` to a later version) | A schema migration (§6.4) | A schema migration per vault, in waves, never all at once | A migration of each vault object |
| **Extension state** (`x_core_` tables, module state) | A migration (§6.4) | Expand, migrate, contract (§6.4) | As Cloud |

A Core release declares the store profile versions it reads and writes. It refuses to write a store whose profile
version it does not support (Store-SQL's `schema-mismatch`), and it never migrates a store implicitly.

### 6.4 Schema migrations

[Storage §10](../spec/pkf-0.18-storage.md) owns the migration contract: what a migration must preserve and what
an independent reader can rely on during and after it. This is how Core carries one out.

**The journal.** Each database records migrations in its own table, beside the store:

```sql
CREATE TABLE x_core_migrations (
  migration_id   TEXT PRIMARY KEY,          -- e.g. 'org.plainkeep.store/3→4' or 'org.plainkeep.core.live/2→3'
  kind           TEXT NOT NULL CHECK (kind IN ('store-profile','extension')),
  from_version   TEXT NOT NULL,
  to_version     TEXT NOT NULL,
  script_sha256  BLOB NOT NULL,             -- the exact migration script applied
  backup_ref     TEXT,                      -- the verified backup taken before it (store-profile migrations)
  step           INTEGER NOT NULL DEFAULT 0,-- the last completed step
  state          TEXT NOT NULL CHECK (state IN ('planned','fenced','applying','verifying','done','rolled-back','interrupted')),
  started_at     TEXT, finished_at TEXT,
  approved_by    TEXT                       -- required for bring-your-own databases
);
```

**A store-profile migration** (`pkf-store/3` to a later version):

```
  preflight ──► verified backup ──► fence ──► apply ──► verify ──► record ──► unfence
  (schema =     (restore-tested,    (higher   (one       (schema    (pkf-store  (writers
   expected     §6.1)               term;     trans-     equals      version,    resume)
   version;                         Storage   action     target;     journal
   free space;                      §10's     where      independent done)
   approval)                        state)    possible)  read smoke)
```

1. **Preflight.** The live schema equals the expected source version (Store-SQL's schema verification); free space for
   a full copy; for a bring-your-own database, the owner's approval and a dry run against a restored copy.
2. **Backup.** A service recovery backup, verified by restore (§6.1). Its reference goes into the journal.
3. **Fence.** The coordinator takes the writer lease with a higher term and marks the store as Storage §10's migration
   contract requires, so plainkeep writers and an independent publisher both stop at the head. Document owners drain
   first.
4. **Apply.** On PostgreSQL and SQLite, DDL is transactional: the whole migration runs in one transaction where its
   size allows. A migration too large for one transaction (a backfill of decoded rows) runs in journaled batches, each
   idempotent, with `step` recording progress.
5. **Verify.** The schema equals the target version's definition; the head's tree hash is unchanged; an independent
   reader built for the target version reads the head; the public views `pkf_v1_*` (or their successor version) answer.
6. **Record and unfence.** The store's profile version is updated in the same transaction as the journal's `done`;
   writers resume under the new term.

An interrupted migration (a crash, a failed step) leaves the journal in `applying` or `interrupted`. The store is not
written until the migration is resumed from its last completed step or rolled back by restoring the backup; Core
reports `migration-interrupted` on every open until then. Bytes, manifests and the head are never rewritten by a
migration: the logical vault and its tree hashes are the same before and after.

**Extension migrations** (`x_core_` tables, module state) change only rebuildable or operational state, so they use
expand and contract without fencing the vault: add the new tables or columns, write both shapes, migrate in batches,
switch readers, then drop the old shape in a later release. A rebuildable table (projections) may instead be dropped
and rebuilt ([Core r18 §8](core-r18.md)).

### 6.5 What to watch

Per shape, the measures of [Core r18 §16](core-r18.md) that most often need a person: publication latency and head
contention per vault; publications per hour and store growth (Fable M8); admission rejections and owner count
([Live 1 §4](live-1.md)); replica freshness, `route-stale` and `reconcile-forced` counts ([Replica 1](replica-1.md));
backup age and the last successful restore test; for the cloud, schemas per database and the age of the oldest
unexpired noncurrent object version.

**Diagnostics owned by this document**

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `migration-interrupted` | error | refuse | A schema migration's journal shows it neither done nor rolled back; every write to the store is refused until it is resumed or rolled back (§6.4) |
| `topology-unqualified` | warning | report | The deployment relies on a carrier combination with no passing acceptance run; it works, without the recommendation (§3) |

---

## Changes from Core r17

**Changed**
- r17's host table (§4.2) becomes §2's, with storage adapters and a scoped `StateStore` in place of `Store` and
  `Database`.
- The cloud's "sync server" and "workers that are session writers" (r17 §11.2) become one document owner per document
  and one publication coordinator per vault (§4, R214, R226, Fable M7).
- The node becomes a replica partner for the person's folders, as well as a carried copy (§3, R225).
- Tenancy states the row-security and object-access rules explicitly (§4, R206).
- Restores, including the edge platform's point-in-time recovery, always start a fresh generation and retire
  collaborative documents (§6.2, R201, R230).

**New**
- The Cloudflare edge shape (§5, R208). The schema migration procedure and its journal (§6.4, R206). The upgrade
  matrix by version system (§6.3, R236). The qualification run driver for a node (§3). The diagnostics
  `migration-interrupted` and `topology-unqualified`.

**Removed**
- The live-replication topology and Obsidian's live join to a cloud vault (R234).
- The topologies table and the acceptance-run definition, which are [Core r18 §14](core-r18.md)'s; this document keeps
  only how each shape is assembled and how the run is driven.
- The snapshot period as engine policy: snapshots are [Transfer §5](../spec/pkf-0.18-transfer.md)'s.
