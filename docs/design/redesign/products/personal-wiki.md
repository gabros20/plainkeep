---
doc: product-personal-wiki
title: "Product · Personal wiki"
kind: product
status: staged
date: 2026-12-13
---
# Product · Personal wiki

**Status:** staged design; nothing here has run · **Date:** 13 Dec 2026 · **Part of:** [Core r18 §14](../engine/core-r18.md) · **New in 0.18**; replaces the walkthroughs A0–A4 of [Page 36](../pages/36-every-level.html) and "what today's verbs become" in [Page 33](../pages/33-building-on-core.html)

**See also:** [Products](README.md) · [PKF Essentials 0.18](../spec/pkf-essentials-0.18.md) · [Conventions §2](../spec/pkf-0.18-conventions.md) · [Conventions §3](../spec/pkf-0.18-conventions.md) · [Hosts §2](../spec/pkf-0.18-hosts.md) · [Operations §6](../spec/pkf-0.18-operations.md) · [Agent context](agent-context.md) · [Page 39 · Decisions](../pages/39-review-response.md)

## 1. Purpose and users

One person's whole life in one vault: wiki pages, sources, tasks, projects and areas, people, and a daily journal,
work and personal together. The person edits in Obsidian on a laptop and a phone. Agents (Claude Code, Codex, a
node's scheduled runs) search, file, triage and maintain an LLM wiki through the `plainkeep` command surface and MCP.
This is how plainkeep is used today; 0.18 rebuilds it on Core without changing a byte of the notes. It is the baseline
beside which Pronto and the design collection prove the architecture.

What the person gets: notes that are ordinary files at every level; tasks and journal that agents keep tidy; an LLM
wiki that cites its sources; and the ability to stop using plainkeep at any time with nothing to convert.

## 2. Packs and contracts

Two first-party packs, `org.plainkeep.pack.knowledge` and `org.plainkeep.pack.action`
([Conventions §1.5](../spec/pkf-0.18-conventions.md)), seed the types into `plainkeep/types/`, where they then belong
to the vault ([Contracts §7](../spec/pkf-0.18-contracts.md)). Contracts marked (candidate) have their fields stated by
the conventions but no published version yet; they are written without one.

| Local type | Kinds (examples) | Contract | Convention |
|---|---|---|---|
| `note` | `concept`, `topic`, `guide`, `claim` | `org.plainkeep.contract.page` (candidate) | knowledge |
| `hub` | `home`, `topic`, `type`, `space` | `org.plainkeep.contract.hub` (candidate) | knowledge |
| `source` | `article`, `bookmark`, `pdf`, `video`, `post` | `org.plainkeep.contract.source` (candidate) | media |
| `person` | — | `mdbase.person@2.0.0` | knowledge |
| `project` | `project`, `area`, `goal` (a client is a `project` with a tag) | `org.plainkeep.contract.project` (candidate) | action |
| `task` | — | `org.plainkeep.contract.task@1.0.0` | action |
| `entry` | `day`, `week`, `month`, `quarter`, `year` | `mdbase.daily-note@1.0.0` (kind `day`); `org.plainkeep.contract.entry` (candidate) for the rest | action |

Where a published mdbase contract already has the meaning (a person, a day entry), the pack's type implements it
through a binding and PKF defines no competing contract ([Contracts §9](../spec/pkf-0.18-contracts.md)); richer local
fields stay properties of the local type and are not written through the external contract.

A record is an ordinary note. No id, no type is required; a type adds meaning when the vault turns types on:

```markdown
---
type: task
status: active
due: 2026-12-20
projects: ["[[Projects/Plainkeep]]"]
---
# Write the products README
```

```text
plainkeep/
  vault.md                         manifest: features, timezone, roots ("files: ~/files")
  types/  note.type.md  task.type.md  …
  contracts/org.plainkeep.contract.task/1.0.0.json
  bindings/task-task.json          file names illustrative; Contracts §3 owns them
  views/  due-this-week.view.json
  proposals/                       edits waiting for the person
  identity/tombstones/  identity/resolutions/
templates/
```

## 3. Module set

| Module | Kind | Trust class | Effects | Milestone |
|---|---|---|---|---|
| types, contracts, query | Core optional services | Core | `read`, `compute` | M2–M3 |
| `org.plainkeep.module.knowledge` | validator + processor (freshness, citations, the LLM-wiki run) | first-party, same interface as sandboxed | `propose`, `publish` under a grant | M2–M4 |
| `org.plainkeep.module.action` | processor (recurrence, periods) | first-party | `publish` (one successor per completion) | M2 |
| `org.plainkeep.module.media` | processor (seals, derived text) | first-party | `derive`, `propose` | M4–M5 |
| `org.plainkeep.module.capture` | importer | sandboxed | `propose` new records | M5 |
| `org.plainkeep.module.journal` | processor | first-party | `publish` a line to the day's entry | M4 |
| `org.plainkeep.module.full-text-search`, `semantic-search` | processor (index) | first-party | `derive`; `egress` for hosted embeddings only | M2, M5 |
| `org.plainkeep.module.schedule` | workflow | first-party | `propose` | M6 |
| Obsidian plugin (`host:obsidian`, [Hosts](../spec/pkf-0.18-hosts.md)) | host bridge | trusted adapter (proposed; not in Module SDK §2.4's first-party table) | applies checked edits inside Obsidian | M2 |

## 4. Privileges

| Principal | Role | Agent mode | Grants |
|---|---|---|---|
| The person | `administrator` | — | everything; the only one who accepts proposals |
| Obsidian plugin | host bridge | — | applies plans the kernel approved; holds no authority of its own |
| Coding agent through MCP | `contributor` | `read`; `checked-edit` for small edits with exact preconditions; `branch` for rewrites | read; propose; create new records in `Inbox/` |
| Node's daily run | `contributor` with named grants | `checked-edit` | create its own records; propose every edit to a person's note |
| Phone Shortcut | capture-only token | — | create in `Inbox/` |

Effects outside the vault stay off: messages, posts, invoices and payments are drafts the person sends. Egress to a
model provider passes the policy at dispatch; a rule on the `health` area follows `projects` links, so its tasks and
notes are withheld too ([Policy §4](../engine/policy-1.md)). A declared root's append-only `in/` folders take new
originals and never change existing ones. No MCP tool accepts a proposal.

## 5. Physical representation and storage profile

```text
Vault/                              opened by Obsidian; carried by iCloud Drive or Syncthing
  Home.md  Wiki/  Sources/  Tasks/  Projects/  People/  Journal/2026-12-13.md  Inbox/
  AGENTS.md                          how agents work here
  plainkeep/                         appears only once a feature is turned on
  .obsidian/                         host state, never notes
~/files/Clients/<client>/in/         declared root "files": originals, append-only, sealed by file_sha256
```

Everything the person keeps is Markdown or an original file. Nothing needs a sidecar.

| Information | Lives in |
|---|---|
| Titles, properties, bodies, links, citations, journal lines | Markdown |
| Originals | the vault or the declared root |
| Backlinks, inverses, contract membership, due lists | the rebuildable index |
| Embeddings, previews | derived cache |
| Proposals, tombstones, identity resolutions | `plainkeep/` |
| Plan journal, receipts, custody, job state | device state outside the vault's inventory |
| Tokens and grants | device policy |

| Level | Hosts | Store | Where the bytes are |
|---|---|---|---|
| A0 | Obsidian, any editor, agents with `AGENTS.md` | folder | the folder |
| A1 | the kit's `pkf` script, a CI check | folder or Git working tree | the folder |
| A2 | `plainkeep` CLI, local MCP, Obsidian bridge | `folder` profile | the folder; index and journal in device state |
| A3 | the desktop app | `folder` profile | same; the app and CLI share one store, so moving between them is not a transfer |
| A4 | the node, `plainkeep serve` | `folder`, carried; `replica-folder` | one more full copy; replica state per device ([Replication §2](../spec/pkf-0.18-replication.md)) |
| A5 | hosted service (optional) | `postgres-object` | `.md` and `plainkeep/` files ≤ 8 MiB as rows; originals and root files as bucket objects |

## 6. API usage

| Today | Operation | Read mode |
|---|---|---|
| `plainkeep search` | search provider, then `org.plainkeep.op.query@1` | `eventual`, with the indexed revision returned |
| `plainkeep target "[[Kitchen]]"` | `org.plainkeep.op.resolve@1` (an ambiguous link resolves to nothing, with both candidates) | `current` |
| `plainkeep read` | `org.plainkeep.op.read@1` | `current` |
| `plainkeep update … --prior` | `org.plainkeep.op.preview@1`, `submit@1` | `current`; the prior value is a precondition |
| an agent's rewrite | `org.plainkeep.op.propose@1` (a branch) | `current` |
| `plainkeep proposals accept` | `org.plainkeep.op.review@1`, the person's session only | `current` |
| the daily run | `org.plainkeep.op.enqueue@1`, `jobs@1` | — |
| an agent starting a task | `org.plainkeep.op.context@1` ([Agent context](agent-context.md)) | `current` |
| `plainkeep doctor` | `org.plainkeep.op.verify@1`, `rebuild@1` | `current` |

Existing verb names stay where they make sense; each now calls the catalog instead of writing files itself.

## 7. Offline behaviour

The vault is local at every level up to A4; nothing needs a network except model providers and carriers. Obsidian
edits always work. Proposals from the node or phone wait as files until the person reviews them on the laptop. Two
devices that edited the same note while apart reconcile with proven bases; anything uncertain is kept as a proposal,
never dropped ([Replication §4](../spec/pkf-0.18-replication.md)). When a provider is unreachable, jobs wait; no hidden
fallback to another remote.

## 8. Take-out result

At A0–A4 there is nothing to take out: the folder is the vault. Removing plainkeep means deleting device state; the
index is rebuildable and no note changes. From A5, take-out gives the folder back byte-exact with its `plainkeep/`
folder, declared root files remapped, and optionally `.obsidian/` as selected host state
([Transfer §4](../spec/pkf-0.18-transfer.md)). Receipts and job state are in a separate recovery package; grants and
tokens are never exported.

## 9. What it proves

- Ordinary files stay ordinary at every level (invariant 2), and removing software leaves the information useful
  (invariant 8).
- Agents work through one checked boundary with three modes; uncertainty becomes a proposal (R211, R224).
- Milestones: A0 behaviour at **M0** (opening writes nothing), the CLI and MCP at **M2**, types and contracts at
  **M3**, the node at **M6**. Benchmark vault: 5,000 notes and 5,000 tasks, contacts, projects and journal entries.
