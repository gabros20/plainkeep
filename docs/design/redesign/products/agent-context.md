---
doc: product-agent-context
title: "Product · Agent context"
kind: product
status: staged
date: 2026-12-13
---
# Product · Agent context

**Status:** staged design; nothing here has run · **Date:** 13 Dec 2026 · **Part of:** [Core r18 §14](../engine/core-r18.md) · **New in 0.18**; replaces the context-token sketch of [Core r17 §6.7](../engine/core-r17.md) and the agent-record line of [Conventions 0.17 §3.6](../spec/pkf-0.17-conventions.md)

**See also:** [Products](README.md) · [Conventions §6](../spec/pkf-0.18-conventions.md) · [Application API §5](../engine/application-api-1.md) · [Records §10](../spec/pkf-0.18-records.md) · [Policy §4](../engine/policy-1.md) · [Pronto](pronto.md) · [Personal wiki](personal-wiki.md) · [Page 39 · Decisions](../pages/39-review-response.md)

## 1. Purpose and users

Shared memory and context for several agents working over one vault: coding agents (Claude Code, Codex), a node's
scheduled runs, a hosted assistant, and a team's agents at A5. Each agent asks for context for a task and gets a
bounded, cited, versioned set of records; each agent can propose what it learned; a person decides what becomes
remembered. Users: the owner and their agents; in an organisation, members and the agents acting for them.

Three problems it solves:

1. **Memory that does not rot.** A newer model output never silently replaces an earlier assertion.
2. **Content that cannot become instructions.** Web text, OCR, email, memories and ordinary notes stay content
   however imperative their wording.
3. **Context that can be audited.** The engine can say exactly which records and ranges it supplied, under which
   revision and budget, without claiming to know what the model understood.

## 2. Packs and contracts

The `agent` convention ([Conventions §6](../spec/pkf-0.18-conventions.md)) and its starter pack
`org.plainkeep.pack.agent` (shared with [Pronto](pronto.md)). Contracts marked (candidate) have their fields stated by
Conventions §6 and no published version yet.

| Local type | Contract | Purpose |
|---|---|---|
| `memory` | `mdbase.memory@1.0.0`, through a binding; PKF defines no memory contract | One scoped assertion with evidence and a lifecycle |
| `context-collection` | `org.plainkeep.contract.context-collection` (candidate) | A curated (`items`) or queried (saved view) set of records for a purpose |
| `instruction` | `org.plainkeep.contract.instruction` (candidate) | A scoped behavioural instruction |
| `agent` | `org.plainkeep.contract.agent` (candidate) | An agent's description, instruction links and requested capabilities |
| `evaluation` | `org.plainkeep.contract.evaluation` (candidate) | Checks that a context collection still finds what it should |

**A memory.** The binding to `mdbase.memory@1.0.0` carries its `name`, `description`, `kind` and `by` and the body;
mdbase's `kind` (`user · feedback · project · reference`) maps from a local property, read-only where the mapping is
not one to one. The lifecycle fields are **local properties of the `memory` type under `uses: agent`**
(Conventions §6.5), never written through the mdbase contract:

| Key | Datatype | Meaning |
|---|---|---|
| current text | (body before the first `## `) | The assertion; `max_words` 120 in the agent pack |
| `subject` | `links(any)` | What it is about |
| `scope`, `scope_ref` | `enum(private, team, project, application)`; the project or application id | Who it is meant for; the narrower of scope and policy applies |
| `status` | `enum(proposed, confirmed, contradicted, retired)` | Review state |
| `origin` | `text` | The originating actor (`agent:claude-code`, `human:owner`, `process:<module id>`) |
| `observed` | `datetime` | When it was collected or observed |
| `valid_from`, `valid_until` | `date` or `datetime` | When it holds; past `valid_until` it is reported `memory-expired`, a derived state |
| `superseded_by`, `contradicts` | `link(memory)`, `links(memory)` | Replacement and disagreement |
| `checked` | `date` | When a reviewer last confirmed it |
| `## Evidence` | append-only citation lines | Where it comes from |

```markdown
---
type: memory
subject: ["[[Projects/Plainkeep]]"]
scope: project
scope_ref: "[[Projects/Plainkeep]]"
status: confirmed
origin: "agent:claude-code"
observed: 2026-12-10T09:14Z
checked: 2026-12-11
---
New vaults start on the `folder` profile; database stores are opt-in.

## Evidence
- [[Decisions/Storage default#Decision]]
```

**Lifecycle** ([Conventions §6.5](../spec/pkf-0.18-conventions.md) owns the table).

| From | Event | To | Who |
|---|---|---|---|
| — | an agent infers it, or a person proposes it | `proposed` | any principal with `propose` on the scope |
| `proposed` | confirmed | `confirmed` | a principal with review authority on the scope, or a run holding an approved review grant |
| `confirmed` | a later confirmed memory `contradicts` it, or the reviewer finds it false | `contradicted` | a reviewer |
| `contradicted` | re-confirmed | `confirmed` | a reviewer |
| any | replaced or no longer wanted | `retired` (`superseded_by` when a successor exists) | a reviewer; the origin for its own `proposed` or `private` memory |

A memory is never edited into a different assertion: a changed assertion is a new `proposed` memory that
`contradicts` the old one. Retired memories stay as records, so history and evidence remain citable. Recall returns
`confirmed`, unexpired, unsuperseded memories in scopes the requester may read; `proposed` only when asked for, marked
as unconfirmed; `contradicted` and `retired` never by default.

**Instruction and content roles** ([Conventions §6.3](../spec/pkf-0.18-conventions.md)). A record is supplied in the
**instruction** role only when it is a `prompt`, `instruction`, `agent` or a skill's main document, a principal with
authority to instruct that agent selected it (an approved projection, an approved agent definition, or explicitly in
the request), and its bytes still match any digest the approval bound. Everything else is **content**, memories
included, with a provenance class (`authored`, `imported`, `derived`, `generated`); a request for an ineligible
instruction gets it as content with `instruction-demoted`.

## 3. Module set

| Module | Kind | Trust class | Effects |
|---|---|---|---|
| `org.plainkeep.pack.agent` | schema pack | declarative contribution | none |
| context assembler (Core optional service, [Application API §5](../engine/application-api-1.md)) | — | Core | `read`, `compute` |
| `org.plainkeep.module.full-text-search`, `semantic-search` | processor (index, search provider) | first-party; embeddings from a named provider | `derive`; `egress` only for a hosted embedding provider |
| `org.plainkeep.module.knowledge` (memory recall and gates) with `org.plainkeep.module.ai-assist` (distil) | processor | first-party | `propose` memories and contradictions from run outputs; never confirms |
| `org.plainkeep.module.types`, `contracts` | validator | first-party | `compute`: scope validity (`memory-scope-invalid`), statuses, the `mdbase.memory` binding |
| MCP and HTTP surfaces | host | product | expose the catalog subset an agent's grant allows |

## 4. Privileges

| Principal | Role | Agent mode | May |
|---|---|---|---|
| Owner | `administrator` | — | everything, including confirm and retire; install approvals for projected skills |
| Coding agent (per tool, per device) | `contributor` | `read`, or `checked-edit` for creating `proposed` memories in `Agents/Memory/` | request context, propose memories, cite |
| Node's scheduled run | `contributor` with a named grant | `branch` for a memory clean-up | propose bulk retirements as one reviewable branch |
| Team member at A5 | `editor` in team scope | — | confirm team memories |
| Hosted assistant | `viewer` + `propose` | `read` | read authorised context; propose |

`scope` states the intended audience; who may actually read a memory is decided by
[Policy §2](../engine/policy-1.md), and the narrower of the two applies (a `private` memory is served to its origin
only; a memory without a valid scope is served to nobody else). Supplying a context to a hosted model is **egress**: the context manifest is the
record of what was released, and records in withheld areas (health, by default) are never included for a remote model
([Policy §4](../engine/policy-1.md)). MCP tool annotations cannot weaken the descriptor's effect class.

An instruction that reaches Claude Code as a skill is a separate act: a projection ([Hosts §6](../spec/pkf-0.18-hosts.md))
approved on the install preview of [Policy §5](../engine/policy-1.md), which lists every `` !`command` `` line and every
`allowed-tools` entry because Claude Code acts on them without a further prompt. Core never adds a key to a `SKILL.md`
to record that approval ([Pronto](pronto.md) §4).

## 5. Physical representation and storage profile

```text
Agents/
  Memory/private/  Memory/project/  Memory/team/      memory records (.md)
  Context/Plainkeep design.md                          context-collection (items or a view)
  Instructions/House style.md                          instruction
plainkeep/views/open-memories.view.json                memories awaiting review
```

| Information | Lives in | State class |
|---|---|---|
| Memories, collections, instructions | Markdown records | `portable-data` |
| Proposed memories not yet reviewed | `plainkeep/proposals/` | `portable-semantic` |
| Context manifests (`pkf-context/1`, 30 days by default, retrievable through `explain`) | engine state, outside the vault | `operational-recovery` |
| Full-text and vector indexes | projection | `rebuildable` |
| An agent's grant, tokens | device or service policy | `authority-secret` |

Per level: A0, agents read `AGENTS.md` and search with text tools, and write a memory as a proposal file; A2–A3, the
local MCP server serves `context` over the `folder` profile; A4, the node answers remote agents through
`plainkeep serve` with scoped tokens; A5 (`postgres-object`), memory records are database rows, manifests sit in the
service's receipt tables, and embeddings are derived extensions keyed by entry, raw hash, chunk and model, with
authorisation applied before any hit, snippet or count ([Storage §10](../spec/pkf-0.18-storage.md)).

## 6. API usage

`org.plainkeep.op.context@1` ([Application API §5](../engine/application-api-1.md) owns the request and the
`pkf-context/1` manifest; the shapes below are abridged from it):

```json
{"pkf_ops": 2, "op": "context", "request_id": "ctx-2026-12-13-0107", "agent": "agent:claude-code",
 "purpose": "Refactor the storage adapter", "collection": {"id": "pk_…"},
 "query": {"text": "storage adapter publication"}, "memories": {"include": true, "statuses": ["confirmed"]},
 "instructions": [{"id": "pk_…"}], "token_budget": 12000, "tokenizer": "o200k_base", "read_mode": "current"}
```

```json
{"manifest": "pkf-context/1", "id": "ctxm_…",
 "snapshot": {"revision": "rev:…", "read_mode": "current"},
 "budget": {"requested": 12000, "used": 11240, "tokenizer": "o200k_base", "exact": true},
 "items": [
   {"label": "i1", "ref": {"path": "Agents/Instructions/House style.md", "durable": true}, "raw_hash": "sha256:…",
    "role": "instruction", "provenance_class": "authored", "tokens": 410},
   {"label": "c1", "ref": {"path": "Agents/Memory/project/Folder default.md", "durable": true}, "raw_hash": "sha256:…",
    "role": "content", "provenance_class": "authored", "memory_status": "confirmed", "tokens": 60},
   {"label": "c2", "ref": {"path": "Sources/2026-12-05 Agent memory.md", "durable": false}, "raw_hash": "sha256:…",
    "ranges": [{"section": ["Content"]}], "role": "content", "provenance_class": "imported", "tokens": 2300}],
 "omitted": [{"ref": {"path": "Decisions/Old storage.md"}, "reason": "budget"}],
 "withheld": true, "rendering": "pkf-context-render/1"}
```

A model cites `[c1]`; the manifest maps the label to the reference, raw hash and range. `withheld` is a boolean and
never a count, because a count of what one may not read is itself a disclosure. When rendered for a model, content
items are fenced with a per-rendering nonce so no content can forge the end of its block.

| Operation | Read mode | Use |
|---|---|---|
| `org.plainkeep.op.context@1` | `current` by default; `at-revision` for reproducible evaluations | Assemble context; the manifest id is the context token a knowledge-gated `create` carries |
| `org.plainkeep.op.query@1` | `eventual` | Memories about a subject, open proposals |
| `org.plainkeep.op.propose@1`, `review@1` | `current` | New memory, contradiction, retirement; review is a person's |
| `org.plainkeep.op.explain@1` | — | A context manifest by id; why an item was included (never withheld detail) |

An agent action based on a context rechecks its inputs at `current` before it writes
([Operations §5](../spec/pkf-0.18-operations.md)).

## 7. Offline behaviour

Local agents work offline against the local folder and index. A remote agent reaching an offline node gets nothing,
not stale context. Memories proposed on two disconnected devices are two proposals; nothing merges assertions.
Semantic search waits for its embedding provider, and the manifest says full-text only was used.

## 8. Take-out result

Every memory (all statuses, with evidence links and supersession chains), context collection, instruction and agent
record comes back as Markdown, readable by any agent that reads files. Context manifests travel in the recovery
package when asked for; indexes and embeddings are dropped and rebuilt.

## 9. What it proves

- Memory is records with a lifecycle, never overwritten by a newer model output (R188); disagreement is preserved
  (invariant 7).
- Instruction authority comes from record type, an authorised selection and a bound digest, never from wording.
- A context is an auditable manifest with revision, citations and budget; effect classes cannot be weakened by a
  surface (R213, R215).
- Milestones **M3** (records, contracts, query) and **M5** (search providers, budgets); team memory at A5 with M6–M7.
