---
doc: core-r2
title: "Core r2 · plainkeep-core engine design"
kind: engine
status: superseded
superseded_by: core-r3
supersedes: core-r1
date: 2026-11-25
---
# Core r2 · plainkeep-core engine design

**Status:** superseded by [Core r3](core-r3.md) · **Date:** 25 Nov 2026 · **Supersedes:** [Core r1](core-r1.md)

**See also:** [PKF 0.2](../spec/pkf-0.2.md) · [Page 06 · The engine](https://claude.ai/artifact/FiCGECKvchYshaYpF266Nx) · [Page 07 · Modules and sync](https://claude.ai/artifact/GtK3qEEePKtMzkYvCitBoo)

Reference prototype: `proto/pk2/`.

## 1. Purpose

One engine that runs a Plainkeep vault completely, for anyone: a person in an editor, an agent, a
scheduled process, the CLI, an Obsidian plugin, our own app. They all embed the same engine, so
they behave the same. The kernel is small and always on; every advanced feature is an opt-in module.

## 2. Three concepts

| Concept | What it is | Who supplies it |
|---|---|---|
| **Kernel** | The engine every host runs: parse, index, link, validate, change. Always on. | plainkeep-core |
| **Module** | An opt-in feature built on the kernel: search, semantic search, AI assistance, sync, review… | plainkeep-core (first party) or anyone (third party) |
| **Provider** | A swappable outside service a module uses: an embedding model, a language model, a sync remote, a file format | Configured by the user, per machine |

The kernel also has one interface to the outside, the **host interface** (§4.2): the storage,
file events and clock that whatever program embeds the engine must supply. That is not a provider;
it is how the kernel runs inside a CLI, inside Obsidian or inside an app.

### 2.1 Dependency rules

```
host ──supplies──▶ host interface ──▶ KERNEL ◀──uses── MODULE ──uses──▶ PROVIDER
```

- The kernel depends on nothing but the host interface. It never imports a module.
- A module depends on the kernel's public API and on the provider kinds it declares. It does not
  call another module directly; if it needs another module's result, it declares that dependency and
  reads it through the kernel.
- A provider knows nothing about vaults. It implements one narrow interface (embed text, complete a
  prompt, store and fetch changes).

These rules are what keep the kernel small, let modules ship separately, and let any provider be
swapped without touching a module.

## 3. Context

- **Obsidian is a host, not a foundation.** Its CLI needs the desktop app running; its parser and
  index are closed source.
- **Speed comes from a metadata cache, not the language.** Parse each file once, keep and save the
  result, re-parse only what changed. The kernel works this way; the prototype does not.
- **Rust**, because one codebase reaches every host (native library for Python and Node,
  WebAssembly for Obsidian and browsers, a C interface for the rest), and the hard parts exist:
  Markdown parsing, tantivy search, file watching, PyO3, napi-rs, wasm-bindgen.

## 4. Kernel

### 4.1 Responsibilities

| Component | Does |
|---|---|
| Codec | Read a record into header, body, sections, links, headings, evidence lines; write canonical form (PKF §5.4) |
| Model | Vault, record, type contract, property and datatype |
| Index | The metadata cache: parse once, persist, update one record per event, reconcile on start by size, time and hash |
| Graph | Links, backlinks, relation inverses, unresolved links |
| Lookup | Exact lookups: by id, slug, title, alias, type, property value, path |
| Validation | The format's conformance levels, incrementally, as records change |
| Operations | The closed operation set, plans, gates, changesets with base hashes |
| Rules runtime | Runs rules (§6.5) on events, in propose, apply or off mode |
| Module host | Loads enabled modules, passes them events, enforces their declared capabilities |
| Journal | One line per applied change in the day's journal entry |

Full-text search is deliberately not in the kernel: it is the first module (§6.6). The kernel's
lookup covers exact matches, which validation and operations need.

### 4.2 Host interface

| Interface | Contract |
|---|---|
| `Store` | `list(prefix)`, `read(path) -> bytes`, `stat(path) -> size, mtime`, `apply(changeset) -> result`. `apply` writes all or nothing, or reports exactly which files failed. |
| `EventSource` | Delivers created, changed, deleted, renamed, folder-created. At least once; duplicates allowed; order within one path preserved. The kernel de-duplicates by content hash. |
| `Clock` | `now()`. The kernel never reads system time itself, so every run can be replayed in tests. |

A host that cannot deliver events (a one-shot CLI command) asks the kernel to reconcile against the
store instead; the result is the same.

### 4.3 Guarantees

- Nothing reaches the files except a changeset that passed validation and the gates.
- A changeset carries the content hash each file had when it was planned; if any file changed
  since, nothing is written.
- One writer per vault at a time (a lock); reads never wait.
- Same files, same clock, same inputs: same output.

## 5. Providers

### 5.1 Kinds

| Kind | Interface (sketch) | Examples |
|---|---|---|
| Embedding | `embed(texts) -> vectors`, `dimensions`, `model_id` | fastembed (local), Ollama (local), hosted APIs |
| Language model | `complete(messages, json_schema?) -> text or JSON`, `model_id` | Ollama, LM Studio, hosted APIs |
| Remote | `changes_since(cursor)`, `get(ids)`, `put(changes)`, `ack(cursor)` | another machine over SSH, S3, SQLite, Postgres, plainkeep server |
| Format | `import(source) -> records`, `export(records) -> target` | Obsidian vault, Notion export, OKF bundle, JSONL |
| Extractor | `extract(binary) -> text` | PDF to Markdown, speech to text, OCR |

### 5.2 Rules

- Providers are configured per machine, not in the vault: a laptop may use a local model and a
  server a hosted one, against the same vault.
- Credentials are never stored in the vault or in `.pk/`; a provider holds a reference
  (an environment variable name or an `op://` reference) and resolves it itself.
- A provider records its identity on what it produces (`model_id` on stored vectors), so results
  from a different provider are never mixed silently; changing the embedding model means re-embedding.
- A provider that is unreachable fails its module's call, never the kernel.

## 6. Modules

### 6.1 What a module can do

| Capability | Example |
|---|---|
| Read the vault through the kernel API | every module |
| Subscribe to events | semantic search re-embeds a changed note |
| Answer queries | search returns hits; review returns its queue |
| Propose operations | AI assistance drafts notes from a report; review proposes map fixes |
| Apply operations (through the kernel) | sync applies merged changes |
| Run on a schedule | upkeep runs nightly |
| Contribute rules | sync contributes "a conflict record appeared" |
| Keep state in `.pk/<module>/` | the search index, sync's base versions |
| Use providers | semantic search uses an embedding provider |
| Reach the network | only through a provider, and only when declared |

### 6.2 Manifest

Every module declares, and the host shows before the user enables it:

```yaml
name: semantic-search
version: 0.1.0
kernel_api: ">=1,<2"
needs_providers: [embedding]
depends_on: [full-text-search]
reads: true
writes: false            # true means it may apply operations
network: via-provider    # none | via-provider
state: rebuildable       # none | rebuildable | durable
events: [created, changed, deleted, renamed]
config: { blend_weight: number, chunk_words: number }
```

### 6.3 Lifecycle

`init(kernel, config, providers)` → `on_event(event)` / `on_schedule(now)` / queries →
`shutdown()`. Long work (embedding a thousand notes) runs in the background and never blocks the
kernel's index or a write.

### 6.4 State

| Class | Meaning | Example |
|---|---|---|
| Rebuildable | Deleting it costs time, not data | search index, vectors |
| Durable | Deleting it loses information the files do not hold | sync's base versions and tombstones |

Durable state is kept to the minimum, and a module that has it must be able to rebuild a safe
starting point from the files (sync falls back to a full comparison).

### 6.5 Rules

A rule is event, condition, action, mode. The kernel ships identity rules (fill in a missing `id`,
keep old slugs in `aliases` on rename). Modules contribute their own. Each rule's mode is set per
vault: propose, apply or off. Defaults: identity fixes apply; anything that creates or rewrites
content proposes.

### 6.6 First-party modules

| Module | Purpose | Providers | Writes | State |
|---|---|---|---|---|
| full-text-search | Ranked keyword search | none | no | rebuildable |
| semantic-search | Meaning-based search, blended with full-text | embedding | no | rebuildable |
| ai-assist | Distill reports into notes, triage captures, describe records | language model | proposes | none |
| upkeep | Freshness, review queue, recurring themes | none | proposes | rebuildable |
| schedule | Due workflows, the agent queue | none | no | durable (run times) |
| sync | Copies of a vault on machines and databases (§7) | remote | yes | durable |
| bridge | Keep a database in step with the files, one way or both | remote (database) | yes when both ways | durable |
| interop | Import and export | format, extractor | yes on import | none |

### 6.7 Third-party modules

Third-party modules run as sandboxed WebAssembly components. They get only the capabilities their
manifest declares, the host shows that list before enabling, and an update that asks for more needs
the user's approval again. First-party modules compile into the engine as optional features.

## 7. The sync module

The format fixes what copies must agree on (PKF 0.2 §18). This module moves changes between them,
so a vault does not depend on Obsidian Sync, iCloud or git to live on several machines.

- **Ordering.** Every copy has an id; each change gets a hybrid logical clock timestamp, so changes
  order the same way everywhere without trusting machine clocks.
- **Base.** A copy keeps, per record and per remote, the last version both agreed on. Merges are
  three-way against it.
- **Round.** Pull the remote's changes; take one-sided changes; merge two-sided changes by the
  format's rules (properties per key, lists by union, append-only sections by union of lines, other
  text three-way); turn what cannot merge into a conflict record; apply locally as one changeset;
  push; advance the base.
- **Renames** follow `id`. **Deletions** are kept as tombstones until every remote has seen them.
- **Remotes** are providers: another machine, object storage, SQLite or Postgres (the canonical row
  form, PKF 0.2 §17.1), a plainkeep server. A database remote is also how a vault gets into an
  app's database and back down to files.

## 8. Cross-cutting engineering

| Concern | Decision |
|---|---|
| Configuration | Two places. Portable, in the vault: which modules a vault expects and rule modes. Machine-local, in `.pk/` or the user's config: providers, credentials references, performance settings. |
| Persistence | `.pk/` holds the index cache, module state (rebuildable or durable), the lock, the queue. Never committed, never synced as files. |
| Errors | Two kinds, never mixed: a **refusal** (the request breaks a rule; the message says which and how to fix it) and a **failure** (something broke; the message says what). |
| Versioning | Format version, kernel API version and module API version move independently. A module states the kernel API range it supports; the kernel states the format versions it reads and writes. |
| Security | Nothing reaches the network except a provider a module declared. Third-party modules are sandboxed. Credentials stay outside the vault. |
| Observability | Vault changes go to the journal (human-readable, in the vault). Engine activity goes to a machine-local log. |
| Performance | The kernel's index and writes are the hot path; modules work off it in the background. Targets to measure: first index of 10,000 notes under 2 s, one update under 10 ms, search under 50 ms. |
| Testing | The kernel passes the format's conformance suite. Each provider kind has a fake for tests. Each module is tested against the kernel with fake providers and a fixed clock. |

## 9. Hosts

| Host | Supplies | Notes |
|---|---|---|
| CLI | filesystem store, file watcher or reconcile, system clock | Every module available |
| Obsidian plugin | Obsidian's vault API and events | WebAssembly build; writes through Obsidian so its editor stays in sync |
| Own app | filesystem store, file watcher | Tauri: the Rust engine in the backend, a web editor in front |
| MCP server | through the CLI or a binding | Search, context, plan, validate, review as tools |
| Agent with nothing installed | — | Writes plan JSON; any host applies it |
| Scheduler | — | Calls the CLI's due-workflow command every 15 minutes |

## 10. Names and packaging

| Name | What it is |
|---|---|
| Plainkeep Format | The specification |
| plainkeep-core | The Rust project: kernel plus first-party modules as optional features |
| libplainkeep | The compiled C library |
| plainkeep-core (PyPI), @plainkeep/core (npm) | Bindings; npm has native and WebAssembly builds |
| plainkeep (`plainkeep-cli`), plainkeep-mcp, plainkeep-skill, plainkeep-obsidian | Products |
| plainkeep-app, plainkeep-server | Later products |

## 11. Correctness

The Python prototype is the reference. The engine and the prototype pass the same conformance
suite: example vaults with expected findings, plans with expected changesets or refusals, all as
data. The prototype's 26 behavioural tests are the first cases. The prototype maps onto this design
as: codec, model, index-less lookup, validation and operations (kernel); `review` and `due`
(upkeep); `run_workflows` (schedule); `Index` and `related` (full-text-search).

## 12. Open questions

| Question | Kind |
|---|---|
| Does tantivy run in WebAssembly, or does Obsidian mobile need a lighter search backend? | research |
| What do Obsidian plugins allow for WebAssembly size, threads and storage? | research |
| How does the kernel's index stay in step with Obsidian's own cache? | research |
| A Rust codec and index over the pilot vault, timed against the prototype | prototype |
| Round trip: vault to Postgres to a fresh vault, byte-identical | prototype |
| Two machines editing offline, then syncing, measured for conflicts | prototype |
| Sync: hybrid clocks plus three-way merge, or a CRDT library such as Automerge for bodies | decision |
| The exact shapes of events, store calls and changesets | decision |
| The kernel API surface modules may use, and how it is versioned | decision |
| Which module settings are portable (in the vault) and which are machine-local | decision |
| Phones: a server, or object storage only | decision |
