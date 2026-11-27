---
doc: core-r1
title: "Core r1 · plainkeep-core engine design"
kind: engine
status: superseded
superseded_by: core-r2
supersedes: core-r0
date: 2026-11-25
---
# Core r1 · plainkeep-core engine design

**Status:** superseded by [Core r2](core-r2.md) · **Date:** 25 Nov 2026 · **Supersedes:** [Core r0](core-r0.md)

**See also:** [PKF 0.2](../spec/pkf-0.2.md) · [Page 06 · The engine](https://claude.ai/artifact/FiCGECKvchYshaYpF266Nx)

Reference prototype: `proto/pk2/` (Python).

## 1. What it is

One engine that runs a Plainkeep vault completely: parsing, indexing, links, search, validation,
operations, rules and upkeep. Every way of driving a vault is a host around it: a person in an
editor, an agent, a scheduled process, the CLI, an Obsidian plugin, our own app. Because they all
embed the same engine, they all behave the same.

The format stays usable without the engine. The engine exists so nobody has to write it again.

The goal is universal: one format, one engine and one extension surface that any person, agent or
app can use, with every advanced feature (semantic search, AI assistance, sync, databases) added as
an opt-in module rather than built into the kernel.

## 2. Names

| Name | What it is |
|---|---|
| **Plainkeep Format** | The specification |
| **plainkeep-core** | The engine: a Rust project (crate) |
| **libplainkeep** | The compiled C library plainkeep-core produces, for any language with a C interface |
| **plainkeep-core** (PyPI) | Python binding |
| **@plainkeep/core** (npm) | JavaScript binding: native for Node, Bun and Electron; WebAssembly for Obsidian and browsers |
| **plainkeep** | The CLI (package `plainkeep-cli`, command `plainkeep`) |
| **plainkeep-mcp** | MCP server |
| **plainkeep-skill** | The agent playbook |
| **plainkeep-obsidian** | Obsidian plugin (plugin id `plainkeep`) |
| **plainkeep-app**, **plainkeep-server** | Later products |

`plainkeep-core` and `libplainkeep` are both right, for different things: the first is the
project, the second the compiled artifact.

## 3. Why not Obsidian as the engine

- Obsidian's CLI requires the desktop app to be running and starts it if it is not
  (obsidian.md/help/cli). There is no headless mode.
- Obsidian is closed source and offers no library for its parser or index.

So Obsidian is a host to integrate with, not a foundation to build on.

## 4. Where Obsidian's speed comes from

Obsidian is an Electron app. Its speed comes from a **metadata cache**: each file is parsed once
into links, headings and properties; the result is kept and saved; a change re-parses one file.
The prototype does the opposite: it re-reads the whole vault on every command. The engine adopts
Obsidian's model. That decision matters more than the language.

## 5. Why Rust

- **One codebase, every host.** Native library for Python and Node, WebAssembly for Obsidian
  plugins (mobile Obsidian cannot load native modules) and browsers, a C interface for the rest.
- **The hard parts exist.** Markdown parsing (comrak, pulldown-cmark), full-text search (tantivy),
  file watching (notify), bindings (PyO3, napi-rs, wasm-bindgen).
- **Speed where it counts.** The first index of a large vault, and search.

Zig, the language behind libghostty, would mean writing the parser, search and bindings ourselves.

## 6. The boundary between host and core

The host supplies three things. The core does everything else.

| Host supplies | Interface |
|---|---|
| Storage | `Store`: list, read, stat, and apply a changeset |
| Events | created, changed, deleted, renamed, folder created |
| Clock | the current time, passed in, never read by the core itself |

Optional providers a host may pass in: an embedding model for semantic search. The core never calls
a network or a language model on its own.

## 7. Architecture

```
          host: Store · Events · Clock · (embedding provider)
                              │
   ┌──────────────────────────▼───────────────────────────┐
   │ parser → index (cache) → graph · search               │
   │            │                                          │
   │            ├→ validate     (conformance, on change)   │
   │            ├→ rules        (event → proposal/change)  │
   │            ├→ upkeep       (freshness, review, themes)│
   │            └→ schedule     (due workflows, queue)     │
   │ ops: plan → changeset (all or nothing)                │
   │ export: catalog · OKF · database rows                 │
   └───────────────────────────────────────────────────────┘
```

| Module | Does |
|---|---|
| Parser | One record into header, links, headings, sections, evidence lines; lossless writing back |
| Index | The metadata cache: parse once, persist in `.pk/`, update one file per event; reconcile on start by size, time and hash |
| Graph | Links, backlinks, relation inverses; updated by the index |
| Search | Full-text (tantivy); optional embeddings blended in |
| Validate | The format's conformance levels, recomputed for records that change |
| Ops | Typed operations into a plan, then a changeset; the gates |
| Rules | Event to action (§8) |
| Upkeep | Freshness, review signals, recurring themes |
| Schedule | Due workflows, run state, the agent queue |
| Export | Catalog, OKF bundle, database rows |

## 8. Rules: events that cause work

A rule reacts to an event and produces a proposal or a changeset. Examples:

| Event | Rule |
|---|---|
| A folder is created with no matching type | Draft a type contract for it |
| A record is created without `id` or `created` | Fill them in |
| A record is renamed | Add the former slug to `aliases`; rewrite links |
| A note is superseded | Flag maps that still link it |
| A source's body changes | Report it; sources never change |

Each rule has a mode set per vault: **propose** (queue it for review), **apply** (write it), or
**off**. Defaults: identity fixes apply; anything that creates or rewrites content proposes.

## 9. Concurrency

- A changeset records the content hash each file had when the plan was made. Applying fails for any
  file that changed since, and nothing is written. Two agents filing at once cannot silently
  overwrite each other; the second re-plans against the new state.
- One writer at a time per vault, through a lock in `.pk/`.

## 10. Hosts

| Host | Store | Events | Notes |
|---|---|---|---|
| CLI | filesystem | file watcher, or a scan on start | Every module; commands and output |
| Obsidian plugin | Obsidian's vault API | Obsidian's vault events | WebAssembly build; applies changesets through Obsidian so its editor stays in sync |
| Own app | filesystem | file watcher | Tauri: the Rust core in the backend, a web editor in front |
| MCP server | through the CLI or a binding | — | Exposes context, search, plan, validate, review |
| Agent with no install | — | — | Writes plan JSON; any host applies it |
| Scheduler | — | — | Calls the CLI's due-workflow command every 15 minutes |

## 11. Correctness

- The Python prototype is the reference. plainkeep-core and the prototype pass the same
  conformance suite: example vaults with expected findings, plans with expected changesets or
  refusals, all as data.
- The prototype's 26 behavioural tests become the first conformance cases.

## 12. Performance targets

Hypotheses to measure, not results: first index of 10,000 notes under 2 seconds; one file update
under 10 ms; search under 50 ms; memory under 200 MB at 10,000 notes.

## 13. Kernel, modules and adapters

The engine is a small **kernel** plus opt-in **modules**. Modules talk to the outside world only
through **adapters**, so the same module works with any provider.

| Layer | Contents | Always on |
|---|---|---|
| Kernel | Parser, canonical writer, index, graph, validation, operations and changesets, rules runtime | yes |
| Modules | Full-text search, semantic search, AI assistance, upkeep and review, scheduling, sync, database bridge, OKF export, importers | no, each opt-in |
| Adapters | The interfaces modules use to reach providers and places | per module |

| Adapter kind | Examples |
|---|---|
| Store | filesystem, Obsidian vault API, in-memory, SQLite |
| Event source | file watcher, Obsidian events, a database change feed |
| Embedding provider | local (fastembed, Ollama), hosted APIs |
| Language model provider | local or hosted; used only by the AI module, only when enabled |
| Remote (for sync) | another folder or machine over SSH, object storage (S3), a Postgres or SQLite database, a plainkeep server |
| Importer, exporter | Obsidian vault, Notion export, OKF bundle, JSONL catalog |

Rules for modules:

- A module declares what it needs: which adapters, whether it reads only or also writes, whether it
  reaches the network. The host shows that and the user enables it. Nothing is on by default except
  the kernel.
- Modules write only through the kernel's operations and changesets, so validation, gates and the
  journal apply to them like to anyone else.
- First-party modules are compiled in as optional features. Third-party modules run as sandboxed
  WebAssembly components with only the capabilities they declared.

## 14. Sync

Sync is a module, so a vault does not depend on Obsidian Sync, iCloud or git to exist on several
machines, though any of those can still be used instead. The format fixes what copies must agree
on (PKF 0.2 §18); this module moves changes between them.

### 14.1 Model

- Every copy (replica) has an id. Each change to a record gets a hybrid logical clock timestamp and
  the replica's id, so changes order consistently across machines without trusting their clocks.
- A copy keeps, per record, the content hash and body of the last version it agreed on with each
  remote (the base), in `.pk/`. Three-way merges use it.
- Deletions are kept as tombstones (id, time) until every known remote has seen them.

### 14.2 A sync round

1. Pull the remote's changes since the last round.
2. For each record: unchanged on one side, take the other; changed on both, merge by the format's
   rules (properties per key, lists by union, append-only sections by union of lines, other text
   three-way); what cannot merge becomes a conflict record.
3. Apply the result locally as one changeset, through the kernel.
4. Push local changes the remote has not seen. Advance the base.

Renames follow `id`, so a rename on one machine and an edit on another merge into one record at the
new path.

### 14.3 Remotes

| Remote | What it stores |
|---|---|
| Folder or machine (SSH) | Another vault; both sides run the engine |
| Object storage | Records as canonical files plus a change log |
| Database (SQLite, Postgres) | The canonical row form (PKF 0.2 §17.1), plus a change log table |
| plainkeep server | The same, behind an API, for phones and many devices |

The database remote is also the way to put a vault into a database for querying or for an app, and
to bring it back down to files on another machine. Files to rows and rows to files are lossless by
the format's definition.

### 14.4 What the format design buys

The format was shaped before sync was a goal, and it makes sync unusually safe: flat headers merge
per key, Evidence and Log sections only grow and merge by union, records are identified by `id`
across renames, and the canonical form makes "same version" a hash comparison. Most concurrent
edits merge with no conflict.

## 15. Open questions

| Question | Kind |
|---|---|
| Does tantivy work in WebAssembly, or does Obsidian mobile need a lighter search backend? | research |
| What do Obsidian plugins allow for WebAssembly size, threads and storage? | research |
| How does the core's index stay in step with Obsidian's own cache, never disagreeing? | research |
| Rust parser and index over the pilot vault, timed against the prototype | prototype |
| Where rule modes and policies live: the manifest, or a settings record | decision |
| The exact host interface: events, store and changeset shapes | decision |
| Sync: hybrid logical clocks plus three-way merge, or a CRDT library such as Automerge for bodies | decision |
| What a third-party module may declare, and how the host shows it | decision |
| Sync with a phone: a server, or object storage only | decision |
| Round-trip test: vault to Postgres to a fresh vault, byte-identical | prototype |
