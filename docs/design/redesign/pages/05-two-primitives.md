---
doc: page-05
title: "Page 05 · Two primitives"
kind: proposal
status: superseded
superseded_by: page-12
supersedes: page-03
date: 2026-11-25
page: https://claude.ai/artifact/JpVZcLaHmwEpqx15AnS22o
---
# Page 05 · Two primitives

**Status:** superseded by [Page 12 · Names and layers](https://claude.ai/artifact/1wuzApWwNDhX5fMy3LgMCH) · **Date:** 25 Nov 2026 · **Supersedes:** [Page 03 · Everything is a record](https://claude.ai/artifact/9wk8YxxyVdmNzUGp3rXnoP)

**See also:** [this page as a page](https://claude.ai/artifact/JpVZcLaHmwEpqx15AnS22o) · [PKF 0.1](../spec/pkf-0.1.md) · [Core r0](../engine/core-r0.md)

## 1. The word

What OKF, JSON Canvas and CommonMark are is an **open file format specification**: a document
that says what valid files look like and what they mean, with no required software. Inside ours
are four things that are often named separately:

- **Schema**: the shape of a record's header and the datatypes of its properties.
- **Ontology**: the types, their kinds, and the relations between them.
- **Topology**: where records live (collections, computed paths) and how they connect (links, maps).
- **Conventions**: body sections with meaning, such as Evidence, and the journal line.

The program that operates files in that format is a **reference implementation**, packaged as an
embeddable **core library**: libghostty for Ghostty, the engine behind the app.

## 2. Names

| Layer | Name | What it is |
|---|---|---|
| The format | **Plainkeep Format (PKF)** | The specification: schema, ontology, topology, conventions, conformance levels |
| The engine | **libplainkeep** | The library that reads, validates, changes and maintains a PKF vault |
| The products | **plainkeep** (CLI), plainkeep MCP, plainkeep for Obsidian | Programs built on the library |

This mirrors Ghostty and libghostty. The format carries the brand for now. If it is ever meant for
wide adoption, it can take a neutral name at 1.0, the way Obsidian's canvas format became JSON
Canvas. "Commonplace" is not available: it is the name of an existing, closely related project
(`zby/commonplace`, an agent-operated Markdown knowledge framework with typed contracts).

## 3. The boundary

**If a person with a text editor can follow it, it is format. If it needs an algorithm, a
threshold, state or a clock, it is engine. If it is a command, a screen or an installer, it is
product.**

| Concept from drafts 1-4 | Layer | Why |
|---|---|---|
| Records, collections, types, kinds | Format | Definitions |
| Type contracts (syntactic header + semantic prose) | Format | The contract mechanism itself |
| Property datatypes, required properties, statuses | Format | Checkable by reading |
| Path templates | Format | A rule a person can apply; computing it is trivial |
| Slugs, links, renames, relations stored on one side | Format | Identity rules |
| Note anatomy: current text, Evidence grammar, Related | Format | A convention with meaning |
| `checked` + `volatility` and when a record is due | Format | A definition, like OKF's `stale_after` |
| Supersession, maps and their kinds, tags rule | Format | Meaning |
| Provenance actors, trust tiers | Format | Meaning |
| Workflow record shape | Format | A declaration; running it is engine |
| Conformance levels | Format | What "valid" means |
| Parsing, serializing, validating, resolving | Engine | Implements the format |
| Search, lookup, embeddings | Engine | Algorithms |
| Operations, plans, atomic changesets | Engine | Change mechanics |
| Duplicate and must-consider gates | Engine (policy) | Thresholds |
| Review ranking, theme mining (dreaming) | Engine (policy) | Heuristics |
| Running workflows, the agent queue | Engine | State and a clock |
| Catalog, OKF export | Engine | Generated output |
| Commands, MCP tools, Obsidian views, launchd install | Product | Interfaces |
| The agent playbook (operate skill) | Product | How an agent should use the product |

## 4. Second round: gaps found, and what changed

| Gap | Change, now in PKF 0.1 |
|---|---|
| Properties had no datatypes, so nothing could validate them generically or map them to columns | Contracts declare `name: datatype` (text, date, enum, link(type), links(type)…) |
| Relations were ad hoc and stored inconsistently | A relation is a link-valued property, stored on one side only; inverses are derived |
| Nothing declared which format version a vault uses | `vault.md` manifest with `format`, owner, timezone, language |
| Renames would break links | Former slugs go into `aliases`; `id` never changes |
| A type's meaning lived only in prose | Contracts have two halves: syntactic (checked) and semantic (read), after Commonplace |
| `author: agent` said nothing about which agent or person | Actor convention from OKF: `human:`, `agent:`, `process:`; trust derived |
| Images and binaries had no home | `attachments/`; binaries are never records; no machine paths in records |
| Tags had no rule | Free facets that must not encode type, status, kind, membership or topics |
| Recurring tasks and subtasks were undefined | `repeat` is an RFC 5545 RRULE; `parent` links a subtask |
| "Valid" was whatever the linter checked | Three conformance levels: Core, Typed, Knowledge |
| Records held absolute machine paths (seen in the real vault) | Outside locations must be URLs |

Gaps that are engine problems, not format problems: lexical duplicate detection, two writers
creating two maps for one topic, themes that are topics rather than ideas, scale.

## 5. Packaging: one repository, three products, two licences

```
plainkeep/
  format/                 the specification
    SPEC.md               normative text, versioned (0.1, 0.2, …)
    types/                the standard type library (optional to adopt)
    schema/               JSON Schema for headers and contracts, generated from SPEC
    examples/             a small example vault
    conformance/          valid and invalid vaults, plans, expected findings and changesets
  lib/
    python/               libplainkeep, stdlib only
    ts/                   @plainkeep/core
  apps/
    cli/                  plainkeep
    mcp/                  plainkeep MCP server
    obsidian/             plainkeep for Obsidian
  skills/
    operate-plainkeep/    the agent playbook
```

- The format and the library version independently. A library release states which format
  versions it supports.
- Licences, as Commonplace does: specification, types and docs under CC BY 4.0; code under MIT.
- The conformance suite is what lets the library exist in many languages: each implementation
  passes the same data-only tests.

## 6. Next steps

1. Review PKF 0.1 as a document, before more code.
2. Turn the prototype's tests into the first conformance cases.
3. Split `pk2.py` along the module lines in the libplainkeep design; give types typed properties.
4. Write the TypeScript reader and validator against the same suite.
