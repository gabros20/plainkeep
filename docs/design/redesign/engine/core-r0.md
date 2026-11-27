---
doc: core-r0
title: "Core r0 · libplainkeep engine sketch"
kind: engine
status: superseded
superseded_by: core-r1
date: 2026-11-25
---
# Core r0 · libplainkeep engine sketch

**Status:** superseded by [Core r1](core-r1.md) · **Date:** 25 Nov 2026

**See also:** [PKF 0.1](../spec/pkf-0.1.md) · [Page 05 · Two primitives](https://claude.ai/artifact/JpVZcLaHmwEpqx15AnS22o)

Written when the engine was still called libplainkeep; r1 renamed it plainkeep-core.
The prototype `proto/pk2/pk2.py` is a first, single-file version of most of this.

## 1. What it is

An embeddable library that reads, validates, changes and maintains a PKF vault. It is to PKF what
libghostty is to Ghostty: the engine without the application. A CLI, an MCP server, an Obsidian
plugin, a web app or an agent's one-off script are all thin programs on top of it.

The format can be used without it, by hand or in any editor. The library exists so that nobody who
wants automation has to write the engine again.

## 2. Rules for the library

1. **The format is the contract.** The library implements PKF; it adds no meaning to files that the
   format does not define. Anything it remembers beyond the files is machine-local and rebuildable.
2. **Pure core, pluggable storage.** The core never touches a filesystem directly. It reads through
   a `Store` (list, read, stat) and returns a `Changeset` (files to write, move or delete). The
   filesystem, Obsidian's vault API, an in-memory store and a database are adapters. A host that
   wants to review or apply changes itself (Obsidian, a git-backed app) can.
3. **Policies are separate from invariants.** What the format requires (a note's evidence grammar,
   `max_words`, unique slugs) is always enforced. Heuristics (when two titles are duplicates, which
   notes must be considered, how review ranks) are named, configurable policies.
4. **Deterministic.** Same vault, same clock, same inputs, same output. The clock is an argument.
5. **No network, no model calls.** Embeddings and language models are optional providers the host
   passes in. The library works fully without them.

## 3. Modules

| Module | Responsibility | In the prototype |
|---|---|---|
| `codec` | Parse and serialize a record losslessly; flat-header reader and writer; body sections | `parse_fm`, `dump_fm`, `split_doc`, section helpers |
| `model` | `Vault`, `Record`, `Type`, `Property`; load contracts from `types/` | `Vault`, `Rec`, `Type` |
| `resolve` | Slugs, computed paths, link targets, backlinks, relation inverses | `compute_path`, `link_target`, `links` |
| `validate` | PKF conformance at the three levels; returns findings with codes | `lint` (errors) |
| `query` | Lexical search; optional embedding provider; same-idea lookup | `Index`, `related`, `same_idea` |
| `ops` | The closed operation set; plan validation; atomic changeset | `Applier`, `apply_plan` |
| `upkeep` | Freshness, review signals, theme mining (the dreaming loop) | `due`, `review` |
| `schedule` | Due workflows, run state, agent queue | `run_workflows`, queue |
| `export` | Catalog (JSONL), OKF bundle, database rows | `catalog` |

## 4. The public surface

```text
open(store, clock) -> Vault
vault.records(type?) -> Record[]          vault.get(slug | title) -> Record?
vault.path_for(type, props) -> path       vault.backlinks(slug) -> Record[]
vault.validate(level, only?) -> Finding[] vault.search(text, filter?) -> Hit[]
vault.lookup(text, title?) -> Hit[]       # same-idea candidates for a new note
vault.context(slug) -> Packet             # sections + existing notes, for an agent
vault.plan(ops) -> Plan                   # validated; refusals carry the op and reason
plan.changeset() -> Changeset             # nothing written yet
store.apply(changeset)                    # the host writes, or lets the store write
vault.due() -> Record[]                   vault.review(policy?) -> Item[]
vault.workflows_due(now) -> Workflow[]    vault.export(format) -> bytes
```

Operations (the only way the library changes a vault): `create`, `extend`, `confirm`,
`supersede`, `link`, `map_add`, `set`, `file_capture`. A plan is JSON, so an agent can write one
with no library at all and hand it to any implementation.

## 5. Policies (configurable, with defaults from the prototype)

| Policy | Default |
|---|---|
| `duplicate_title` | max(Jaccard, 0.9 × overlap coefficient) ≥ 0.7 refuses unless `why_new` |
| `must_consider` | existing notes whose headline shares ≥ 2 words with the new title, top 3 |
| `review.weights` | re-check notes 3.5 + days/60, documents 2.5 + days/60; at most 4 per kind |
| `themes` | bigrams in ≥ 3 records, ≤ 25% of records, operation-log lines excluded, merged by record overlap |
| `lookup.provider` | lexical; an embedding provider replaces or blends it when given |

## 6. Languages and distribution

- **Reference implementations:** Python (stdlib only, so an agent can use it with nothing
  installed, as one file if needed) and TypeScript (Node, Bun, browsers, Obsidian plugins).
- **One conformance suite drives all of them**: example vaults with expected findings, and plans
  with expected changesets or refusals, as data. Any language passes the same suite, the way
  CommonMark implementations share one spec test file.
- **Later, if speed or embedding needs it:** a Rust or Zig core compiled to a C ABI and WebAssembly,
  with the Python and TypeScript packages as bindings. Not before the format settles.

## 7. Consumers

| Consumer | Uses |
|---|---|
| `plainkeep` CLI | Every module; adds commands, output formatting, guardrails, installers |
| MCP server | `context`, `search`, `plan`, `validate`, `review` as tools |
| Obsidian plugin | `validate` on save, `review` view, `plan` from a command palette; applies changesets through Obsidian's API |
| Agent without tools | Writes plan JSON; any implementation applies it |
| Scheduler | `workflows_due` every 15 minutes from cron or launchd |

## 8. Open questions

- Locking for two writers at once (two agents filing in parallel created two maps for one topic).
- Whether the theme miner belongs in the library or in a separate upkeep package.
- How embedding providers declare themselves without the library taking a dependency.
