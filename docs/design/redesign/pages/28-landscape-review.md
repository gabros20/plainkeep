---
doc: page-28
title: "Page 28 · Landscape review: Tolaria, Anytype, Allume, pronto, utopia"
kind: review
status: record
folded_into: [pkf-0.13, core-r13]
date: 2026-12-04
page: 28
---
# Page 28 · Landscape review: Tolaria, Anytype, Allume, pronto, utopia

**Status:** record, decided in [Page 28 · Decisions](28-review-response.md) and folded into [PKF 0.13](../spec/pkf-0.13.md) and [Core r13](../engine/core-r13.md) · **Date:** 4 Dec 2026

**See also:** [PKF 0.12](../spec/pkf-0.12.md) · [Core r12](../engine/core-r12.md) · [Page 27 · Decisions](27-review-response.md)

This page checks PKF 0.12 and Core r12 against five outside references and one question about server-side
access. The question is whether the design is ready to build on, or whether the references show gaps.

**Verdict.** The format is right, and the references confirm its direction. The engine design is ready for
M0–M2. None of the gaps blocks the codec, the kernel or the CLI. There are two real gaps: the vault has no
defined always-on node, and folder-shaped records such as agent skills have no defined form. There is also
one adoption risk: the spec is too long for anyone to adopt as a pattern. Four smaller additions come from
Anytype and Tolaria. Each is listed below with where it would go.

## 1. What the references are

| Reference | What it is | Relation to PKF |
|---|---|---|
| **Tolaria** (refactoringhq/tolaria, AGPL-3.0, Tauri + React + Rust) | A desktop app over a folder of Markdown files with optional Git. Type notes (`type: Type`), wikilink relations in frontmatter, Git client, agent panel and an MCP server | **The closest neighbour.** It is the same file model with a different app on top. A PKF vault should open in it |
| **Anytype** | A local-first object database with Types, Properties, Queries (sets), Collections and Layouts, synced as signed CRDT change graphs (any-sync) | **The best data model, in a closed store.** Its Markdown export is lossy. Learn the model, not the storage |
| **Allume (Muse)** (owner's case study, `wiki/research/muse-allume-reverse-engineering-case-study.md`) | Nested boards. An SQLite operation log of attribute writes, merged last-writer-wins, synced per scope. An agent CLI that talks to the running app | **Validates the engine's choices.** The cases are agents writing through the running app, content separated from placement, blobs loaded lazily and the log kept internal |
| **pronto** (owner's project) | A native macOS vault of agent artifacts (prompts, skills, agents) compiled into Claude Code and Codex folders. Uses UUID + slug + path identity, wikilinks, a rebuildable index outside the vault and reviewed proposals | **A second user of the same core.** It needs folder-shaped records and projection into host folders |
| **utopia** (deeplethe/utopia) | An enterprise "world model": a Rust server on Postgres that extracts a bitemporal fact graph from documents, with MCP per knowledge base | **Mostly off topic.** Server-first, no file vault. It contributes scoped agent tokens and supersede-instead-of-overwrite |

## 2. What the references confirm

| PKF/Core choice | Evidence from the references |
|---|---|
| Folder of Markdown + YAML frontmatter + wikilinks as the source of truth; caches are derived | Tolaria ("the filesystem is the source of truth"), pronto (principle 6.1, index outside the vault). Anytype is the counter-example: its export loses the model, which is why people feel locked in |
| `type` key names the kind; a folder never decides type | Tolaria: type from `type:`, "moving a file does not change its type". Anytype: one Type per Object |
| Typed relations are wikilinks in properties, stored on one side, inverses computed | Tolaria detects any wikilink-valued key as a relation. pronto stores only outgoing links and computes backlinks |
| A type is itself a note (contract + meaning) | Tolaria's `type: Type` notes. Anytype "types are objects". PKF goes further with `## Meaning` / `## Not this` for agents |
| Durable id separate from the title | Anytype (stable ids, rejected content hashes as ids), pronto (UUID + slug), Allume (time-ordered 128-bit ids) |
| Agents write through the editor that is open (the bridge as write owner) | Allume's CLI talks to the running app "so every write goes through the same merge and sync path". Tolaria's MCP only guards by modification time, which PKF measured as weaker than a byte precondition |
| Agent writes become proposals when uncertain | pronto (AI output is a reviewed diff, apply refused if the base changed), utopia (agent writes queue for review) |
| Device-only state outside the shared folder | pronto (§9.2/9.3 split), Tolaria (vault state vs app state), PKF `plainkeep/` vs `.plainkeep/` |
| Logs internal, export flat | Allume exports a flat snapshot of its log. PKF keeps files as truth and logs only rows and feature state |

## 3. Gaps

### G1 · The always-on node (Core, deployment)

Agents now run when the laptop is closed: a Telegram bot, a scheduled job, a phone assistant. They need the
vault on a machine that is always on, reachable from the phone, with history and backup. The design has the parts
(members of kind `server`, carrier and managed modes, §32.1 backups, `plainkeep-server` as a later product)
but no defined topology. It has no authenticated remote surface either: "Authenticated members and actors" is
still an open question in Core §15.

What is missing:

1. **Reference topologies**, in Core, not PKF. A person picks one, and each states its carrier, history,
   backup and agent surface:

   | Topology | Devices | Files move by | History | Agents reach it by |
   |---|---|---|---|---|
   | Solo | one Mac | — | local Git, optional | local CLI / MCP |
   | Personal | Mac + iPhone | iCloud or Obsidian Sync | the node, if added | local CLI on the Mac |
   | **Personal + node** (recommended default) | Mac + iPhone + an always-on node (Mac mini or VPS) | iCloud / Obsidian Sync / Syncthing to the node | **the node commits Git** and pushes to a private remote the owner approves | remote MCP on the node with scoped tokens |
   | Managed | several people or many devices | plainkeep managed mode | the node | remote MCP |

2. **Git as history, separate from Git as carrier.** On iCloud a `.git` folder inside the synced vault is unsafe.
   The node keeps history: it commits its copy at quiet points, records agent runs as commit trailers and
   pushes to a backup remote. Devices need no Git. The design treats Git only as a carrier (PKF §28.3, Core §7).
3. **Remote agent access with scoped tokens**: read, propose, or write per scope. Each token is named and
   revocable, as in Anytype's local API and utopia's per-base MCP. This settles Core §15's open question.
4. **Cross-device proposals.** An agent on the node edits a note that a person is typing in on the Mac. Today the
   node writes its own copy, and the carrier either merges the edit or leaves a conflict file. Rule: the node
   *creates* new notes and appends to its own records freely. Its edits to existing person-owned notes travel as
   proposals that the bridge on the person's device applies under the checked-commit route (R51). The
   proposals ride the feature log, which the design already has. They do not need a new mechanism.

**Format impact: none.** PKF is already carrier- and host-neutral. Members already have a `server` kind.

### G2 · Folder-shaped records (PKF, Part II)

0.11 removed packages. PKF §19 says "a folder layout that a tool expects, such as an agent skill's `SKILL.md`
folder, is an export". pronto shows that this is the wrong call for an agent-era vault: skills, agents and
templates are first-class content, and their native shape *is* a folder (`SKILL.md` + `scripts/` +
`references/`). PKF §1 lists prompts, skills and workflows in scope, yet a skill cannot live in the vault in
the shape its own agent runs.

Proposal: a **bundle**. A folder is one record when its main note has a name that a contract declares
(`SKILL.md`, `AGENT.md`, `index.md`). The folder name is the title. The other files are the record's parts and
assets: hashed, moved and trashed as one unit, with executable bits kept. It is opt-in per type. Links to it use
the path or id form, because every bundle's main note has the same name. PKF already refuses duplicate bare names
for action targets (R52), so the many `SKILL.md` files are safe. Pronto can then project bundles into
`.claude/skills/` and Codex folders as an export, instead of the vault holding a second copy.

### G3 · The spec is too long to adopt as a pattern (documents)

PKF 0.12 is 2,329 lines and Core r12 is 1,000. Almost all of that length is engine safety: byte preconditions,
carrier proofs, holds and forks. That material belongs in the engine's conformance, not in what a person or an
agent needs in order to adopt the pattern. A "gold standard" that people recommend has to fit on one page,
the way CommonMark sits beside its extensions.

Proposal:
- **PKF Essentials** (about one page, normative): the ten rules a vault follows. They cover a folder of Markdown
  named by title, an optional frontmatter header, the core keys, typed wikilink relations, `id` for durable
  references, type notes with Meaning / Not this, ordinary templates, `plainkeep/` vs `.plainkeep/`, unknown keys
  preserved, and nothing renamed or moved silently.
- A **starter vault** and an **agent skill** that teaches Essentials. This is the "ask your agent to adopt it"
  path.
- The current PKF becomes the full specification behind Essentials. Its section numbers stay unchanged.

### G4 · Host profiles as one structure (PKF Part III, Core interop)

§27 covers Obsidian in depth. §27.1 covers the other editors in one table. Tolaria shows that a second real host
exists now, and more will come. Each host should get the same profile, so adding one is a filled-in form plus
tests, not a new section of the spec:

| Profile field | Obsidian (§27) | Tolaria (from its docs, not yet measured) |
|---|---|---|
| Title | file name | first H1 (filename separate; auto-rename optional) |
| Type definitions | PKF contracts in `plainkeep/types/` | `type: Type` notes anywhere, carrying `_icon`, `_color`, `_order`, `template`, default values |
| Relations | any link property; Bases queries | any wikilink key; inverses only for `belongs_to`/`has`/`related_to` |
| Host-only keys | `cssclasses` | `_`-prefixed keys, hidden in its panel |
| Views | `.base` files | saved views (location not documented) |
| Agent write | the bridge (checked commit) | its MCP `update_note` with an mtime guard (whole-note replace) |
| Git | Obsidian Git plugin settings | built-in client; commit/pull/push scoped to the vault |

For Tolaria, PKF templates already write `# {{title}}`, so the H1 and the title agree. The `interop` module would
mirror PKF contracts as Tolaria type notes, or Tolaria could read the contracts directly if it accepted
`type: type`. PKF should **reserve `_`-prefixed keys as host presentation keys**: they are preserved, never
semantic, and plainkeep never defines one.

**Cloud editors** (Craft, Notion, Anytype) keep their documents in a database, not files. They are
**conversions with a receipt** (§27.1), not hosts. An agent can write that conversion. It cannot replace a host
profile for a live editor, because live interop depends on the deterministic functions (link `target`, the
codec, the byte precondition), and those must come from the shared library, not from improvised code.

## 4. Smaller additions (from Anytype and Tolaria)

| # | Addition | Source | Where | When |
|---|---|---|---|---|
| A1 | `set(a, b, …)` datatype (multi-select); `email` optional | Anytype's format list | PKF §17 | with M2 (`types`) |
| A2 | **Presentation keys in contracts**: `icon`, `color`, `order`, `label`, `display` (the properties a list view shows), `defaults` (values for new records) | Tolaria type notes, Anytype layouts | PKF §16 | with M2; needed by plainkeep's own app |
| A3 | **Declared inverse names** on link properties (`up` ↔ `children`), shown, never written | Tolaria's `belongs_to`/`has`, Anytype | PKF §17, Core graph | with M2 |
| A4 | **Collection** convention: a record with an ordered `items: links(any)` list, distinct from folders and from queries. Saved **queries** stay host-native (Bases, Tolaria views), and the `interop` module generates them from a tiny host-neutral filter (type + property equality + sort) | Anytype sets vs collections | PKF Part III | after M3 |
| A5 | Optional `valid_from` / `valid_to` / `supersedes` for claims in `knowledge` | utopia's bitemporal facts | PKF §23 | later; only if asked |

Not taken: Allume's attribute-level last-writer-wins and scopes (managed mode keeps record-level siblings, which
suit one person), Anytype's CRDT store and per-space keys (lock-in), utopia's server-first Postgres graph.

## 5. Readiness

| Milestone | Ready? | Affected by |
|---|---|---|
| M0 codec + vectors | **Yes**, build now | — |
| M1 kernel on files + CLI | **Yes** | G2 only adds a unit-move rule to the store; it can land in M2 |
| M2 `types`, library, knowledge, skill, MCP | Yes, after A1–A3 and the G2 decision are folded (small) | G2, A1–A3, G3's skill |
| M3 Obsidian bridge | Yes | G4 profile structure (documentation) |
| M5 sync | **No**: G1's topology, Git-as-history and scoped tokens need deciding first | G1 |

## 6. Proposed next round

One short round (PKF 0.13 / Core r13), much lighter than rounds 5–7:
1. G1 into Core: the topologies, Git as history on the node, scoped remote tokens, node edits as proposals.
2. G2 into PKF Part II: bundles.
3. A1–A3 into PKF §§16–17. `_`-key reservation into Part I.
4. G4: rewrite §27 / §27.1 as host profiles, with Obsidian measured and Tolaria marked "documented, not run".
5. G3: write PKF Essentials and the starter vault, after 1–4, so they describe the final shape.

Then build M0–M2 in Rust, without another review round in between.
