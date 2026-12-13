---
doc: product-pronto
title: "Product · Pronto"
kind: product
status: staged
date: 2026-12-13
---
# Product · Pronto

**Status:** staged design; nothing here has run · **Date:** 13 Dec 2026 · **Part of:** [Core r18 §14](../engine/core-r18.md) · **New in 0.18**; replaces the "pronto" row of [Page 28](../pages/28-landscape-review.md) and host-folder synchronisation in [Core r17 §6.6](../engine/core-r17.md)

**See also:** [Products](README.md) · [Records §6](../spec/pkf-0.18-records.md) · [Hosts §6](../spec/pkf-0.18-hosts.md) · [Conventions §6](../spec/pkf-0.18-conventions.md) · [Policy §5](../engine/policy-1.md) · [Application API §6](../engine/application-api-1.md) · [Agent context](agent-context.md) · [Page 39 · Decisions](../pages/39-review-response.md)

## 1. Purpose and users

Pronto is the owner's native macOS app for agent artifacts: prompts, skills, agent definitions and instructions,
kept in a vault and compiled into the folders Claude Code and Codex load. Before 0.18 it had its own engine (UUID +
slug + path identity, wikilinks, a rebuildable index outside the vault, reviewed proposals). In 0.18 it is an
application on Core, linked through the stable C ABI from Swift ([Application API §4](../engine/application-api-1.md)),
and one of the two M4 proof applications. Users: one person, or a team sharing a skills repository.

| Pronto before 0.18 | On Core |
|---|---|
| UUID identity | optional `id`, assigned when a durable reference first needs it ([Records §4](../spec/pkf-0.18-records.md)) |
| slug | the Agent Skills `name`, which equals the skill's folder name |
| path | path |
| index outside the vault | the rebuildable projection ([Storage §7](../spec/pkf-0.18-storage.md)) |
| reviewed proposals | Operations proposals and receipts ([Operations §6](../spec/pkf-0.18-operations.md)) |
| directory sync into host folders | the projection pipeline (§5) |

## 2. Packs and contracts

`org.plainkeep.pack.agent` ([Conventions §1.5, §6](../spec/pkf-0.18-conventions.md)) supplies the record family;
Pronto's own pack `io.pronto.pack.studio` adds one app-namespaced contract, templates and views. Neither runs code at
installation. Every `org.plainkeep.contract.*` below is a **candidate** (fields stated by Conventions §6, published only
through [Conformance §8](../spec/pkf-0.18-conformance.md)'s proposal process), so it is written without a version.

| Local type | Representation | Contract | Holds |
|---|---|---|---|
| `skill` | `bundle` (a native Agent Skill) | `org.plainkeep.contract.skill` (candidate) | `SKILL.md` and its members |
| `skill-entry` | `document` | `org.plainkeep.contract.catalog-entry` (candidate, proposed by this design) | A catalog record ([Records §6](../spec/pkf-0.18-records.md), "Catalog records and identity"): rating, tags, targets, notes |
| `prompt` | `document` | `org.plainkeep.contract.prompt` (candidate) | Reusable body, parameters, intended use |
| `instruction` | `document` | `org.plainkeep.contract.instruction` (candidate) | A scoped behavioural instruction |
| `agent` | `document` | `org.plainkeep.contract.agent` (candidate) | Description, instruction links, model preferences, requested capabilities |
| `evaluation` | `document` | `org.plainkeep.contract.evaluation` (candidate) | Inputs, expected properties, measured outcomes |
| `projection` | `document` | `org.plainkeep.contract.projection` (candidate) | The approved mapping of selected artifacts to a target |
| `target` | `document` | `io.pronto.contract.target`, version `1.0.0` (app-namespaced) | A named deployment target: host profile, scope, path alias, compilers |

**Recognition** ([Records §6](../spec/pkf-0.18-records.md), [Hosts §6](../spec/pkf-0.18-hosts.md)). A folder is a
skill bundle by, in descending authority: an active PKF bundle declaration on its main document; an explicit portable
descriptor; or a valid native Agent Skill under the enabled `agent-skills` profile. A native skill needs no PKF key.
Validity follows the [Agent Skills specification](https://agentskills.io/specification): `SKILL.md` with YAML
frontmatter; `name` 1–64 characters of lowercase `a–z`, `0–9` and `-`, not starting or ending with `-`, no `--`, equal
to the parent folder's name; `description` 1–1024 characters; optional `license`, `compatibility` (≤ 500 characters),
`metadata` (string map) and experimental `allowed-tools`. A folder that fails validation is not a skill: its files stay
ordinary files and the app shows why. Recognition reads; it never executes.

**Bundle inventory** (illustrative; Records §6 owns the format):

```text
main     SKILL.md                       100644  sha256:4be1…
file     scripts/inspect.py             100755  sha256:09c3…
file     references/principles.md       100644  sha256:77aa…
file     assets/example.svg             100644  sha256:e021…
file     agents/openai.yaml             100644  sha256:5d10…   Codex display metadata, an ordinary member
resource .prettierrc                    100644  sha256:a9f2…   a dot file the package declares; undeclared → projection incomplete
```

A catalog record links the bundle with the property `bundle` and never copies its `name`, `description` or
instructions. Core never adds a key to a `SKILL.md` (Hosts §6, `skill-key-foreign`); the owner's own metadata lives here:

```markdown
---
type: skill-entry
bundle: "[[/Agents/Skills/typography-review/SKILL.md]]"
rating: 5
tags: [design, review]
targets: ["[[Agents/Targets/Claude Code (user)]]", "[[Agents/Targets/Codex (user)]]"]
---
Use before any print handoff. Works best with the house style instruction.
```

## 3. Module set

| Module | Kind | Trust class | Effects |
|---|---|---|---|
| `org.plainkeep.pack.agent`, `io.pronto.pack.studio` | schema pack | declarative contribution | none |
| Core under `host:agent-skills` ([Hosts §6](../spec/pkf-0.18-hosts.md)) with `org.plainkeep.module.types`, `contracts` | validator | Core, first-party | `read`, `compute` (recognition, Agent Skills validation, dependency resolution) |
| `io.pronto.module.compile-claude-code`, `io.pronto.module.compile-codex` | processor | sandboxed | `compute` (target documents in a staging area; no vault writes) |
| `org.plainkeep.module.interop` (its host-bridge part, targets Claude Code and Codex) | `host-bridge` | trusted adapter | `install` into the named target folder only (`host.install`) |
| `io.pronto.module.evaluate` | workflow | sandboxed | `compute`, `egress` to a named model provider, `propose` evaluation results |
| `io.pronto.module.projector` | `agent-tool` | approved module | registers `io.pronto.skill.project@1` (§6) in `provides.operations` |

## 4. Privileges

Store, inspect, install and execute are four separate authorisations ([Policy §5](../engine/policy-1.md)). None
implies the next.

| Action | Effect | Who authorises | What it covers | Goes stale when |
|---|---|---|---|---|
| Store | `publish` | a vault write grant | the bytes in the vault | — |
| Inspect | `read` | read access | showing files, diffs, inventory | — |
| Install | `install` | the owner, per target scope | the exact projected artifact and its dependency closure, the compiler identity and the target | any script, instruction, dependency, compiler or target folder changes |
| Execute | none of plainkeep's | the target host's own permissions | — | — |

Plainkeep cannot sandbox what Claude Code or Codex later does with an installed skill. The install preview of
[Policy §5.2](../engine/policy-1.md) therefore lists what the host may run without a further
prompt: every member with the execute bit, and for Claude Code, line by line, each `` !`command` `` line (run when the
skill is invoked) and each tool `allowed-tools` pre-approves ([Claude Code skills](https://code.claude.com/docs/en/skills)).
A skill with any of these is executable content even without a `scripts/` folder; a change to any listed line after
approval makes the approval stale. A requested capability in an `agent` record (shell, network, a tool) grants nothing.

A vault received from someone else opens inert: inspectable, nothing installed, no evaluation run, no hook or CI job
enabled. Installing is a person-only action: `io.pronto.skill.project@1` is not offered on MCP, and an agent that
wants a skill deployed proposes a change to a `projection` record instead.

## 5. Physical representation and storage profile

```text
Agents/
  Skills/typography-review/SKILL.md  scripts/inspect.py  references/  assets/  agents/openai.yaml
  Catalog/Typography review.md               skill-entry
  Prompts/Weekly review.md
  Agents/Design reviewer.md
  Instructions/House style.md
  Evaluations/Typography review – contrast cases.md
  Targets/Claude Code (user).md  Codex (user).md  Claude Code (project plainkeep).md
plainkeep/types/ contracts/ bindings/ views/ proposals/
```

**Targets** are portable records; the path alias they name resolves per device (`device-preference`):

| Alias | Claude Code | Codex |
|---|---|---|
| user | `~/.claude/skills/<name>/` | `~/.agents/skills/<name>/` |
| project `<repo>` | `<repo>/.claude/skills/<name>/` | `<repo>/.agents/skills/<name>/` (Codex also scans parents up to the repository root) |

Locations from [Claude Code skills](https://code.claude.com/docs/en/skills) and [Codex skills](https://developers.openai.com/codex/skills/).

**The projection pipeline** ([Hosts §6](../spec/pkf-0.18-hosts.md)):

| Step | What happens | Refuses or holds when |
|---|---|---|
| 1. Select | approved artifacts named by a `projection` record | an artifact is not recognised or not approved |
| 2. Resolve | instructions, references and dependent skills into a closure | a dependency is missing, unapproved or cyclic (`skill-dependency-unresolved`) |
| 3. Validate | Agent Skills rules per target | invalid `name`, undeclared dot file needed by the package |
| 4. Compile | target documents into staging | the target lacks a feature the skill uses (inline commands for Codex, Codex `agents/openai.yaml` policy for Claude Code): reported per target (`skill-target-unsupported`), never silently dropped |
| 5. Compare | the staged inventory with the last recorded deployed inventory and the target folder as it is now | — |
| 6. Preview | additions, replacements, removals, executable content, collisions | two vault skills with one `name` in one scope (`skill-name-collision`; Codex would show both); an unrecognised folder of that name already in the target (`skill-install-unrecognised`) |
| 7. Apply | through the trusted host bridge, write aside then rename per skill folder | approval stale (§4; `skill-install-stale`, Policy's `install-approval-stale`) |
| 8. Verify and record | read the target back; write the deployment record | read-back differs: the deployment is recorded as `unknown` (`skill-install-unverified`) |

The **deployment record** is operational state kept by the bridge on the device (`operational-recovery`): source
bundle digest, source record revision, compiler identity and version, target profile and scope, previous deployed
inventory, new deployed inventory, approval evidence. The `projection` record in the vault holds only the intent.

| State of a target folder | Meaning | What Pronto does |
|---|---|---|
| in sync | bytes equal the recorded new inventory | nothing |
| divergent | the user edited the installed copy | shows the diff; offers import as a proposal against the vault skill, or keep; never overwrites |
| unrecognised | a folder of that name with no deployment record (another machine, a manual copy) | never overwrites; offers adoption after a diff |
| missing | the user deleted it | offers reinstall; records nothing until approved |

**Per level.** A0: the `Agents/` folder in Git; skills are usable by copying folders. A2–A3: Pronto embeds Core over
the `folder` profile; index and deployment records in device state. A4: a node can validate, compile and run
evaluations, but installation is local to the device whose folders change. A5 (`postgres-object`): `SKILL.md` and
other `.md` members as database rows, scripts and assets as bucket objects; installs still happen on a device through
its bridge.

## 6. API usage

| Operation | Read mode | Use |
|---|---|---|
| `org.plainkeep.op.query@1` | `eventual` | Library browsing, search by description |
| `org.plainkeep.op.read@1`, `read_part@1` | `current` | Open a skill or one member |
| `org.plainkeep.op.preview@1`, `submit@1`, `propose@1`, `review@1` | `current` | Edit a skill; agent edits arrive as branches |
| `org.plainkeep.op.enqueue@1`, `jobs@1` | — | Run evaluations |
| `org.plainkeep.op.export@1` (projection form, `install` is person-only) | `at-revision` | Core's own projection into a host folder ([Hosts §6](../spec/pkf-0.18-hosts.md)) |
| `io.pronto.skill.project@1` | `at-revision` (the source pinned at preview), `current` | Pronto's projection with its own compilers and targets |

**The fork extension** ([Application API §6](../engine/application-api-1.md), whose registration example is this
operation). Pronto registers one namespaced operation through its `agent-tool` module; it changes nothing in the kernel.
The summary below follows that descriptor; Application API §6 is authoritative.

```yaml
id: io.pronto.skill.project@1             # implementation: io.pronto.module.projector ^2.1; stability: experimental
request:  { projection: link, targets: [link], mode: preview | apply,
            source_revision: revision, approval: token? }
result:   { plan, staged_inventory, previous_inventory, findings: [ … ], deployment: receipt-id? }
effects:  [read, compute, install]          # the descriptor is authoritative; MCP hints cannot weaken it
authority: install grant for each target scope; apply needs an approval bound to the staged digest
consistency: read modes current, at-revision; the target is compared again at apply time
idempotency: key = projection digest + target + compiler identity; a repeated apply is a no-op
surfaces: rust, c, cli, http             # not mcp
errors:   [io-pronto-target-collision, io-pronto-profile-unsupported]   # plus the host profile's skill-install-* codes
```

Upstream path ([Application API §6](../engine/application-api-1.md), "The upstream path"): publish the contract and
fixtures; keep the implementation outside the kernel; once a second consumer by another author uses it, propose
standardisation. `org.plainkeep.op.project@1` is only the name this design would propose; it is **not** in the 0.18
catalog, where Core's own projection is a form of `export`. It would stay out of the kernel because the host bridge,
not the kernel, holds the privileged step.

## 7. Offline behaviour

Everything is local: editing, validation, compilation, installation and verification need no network. Evaluations that
call a hosted model wait in the job queue; nothing falls back to another provider. An A5 vault edited offline in Pronto
uses a local replica; changes reconcile on reconnection without discarding pending work
([Replication §4](../spec/pkf-0.18-replication.md)).

## 8. Take-out result

Every skill comes back as a native Agent Skill folder, byte-exact with execute bits, usable by copying it into a host
folder with no plainkeep present. Prompts, agents, instructions, evaluations, catalog entries, targets and projection
records come back as Markdown. Not included: deployment records (the recovery package), approvals and grants (never
exported), compiled outputs (reproducible from compiler identity) and the index.

## 9. What it proves

- Folder-shaped records are first-class and recognised without any PKF key (R186); bundles keep exact inventories.
- Executable content has a trust boundary that survives handing it to another application (R190).
- A projection into foreign folders is a checked, previewed, recorded effect that never overwrites a user's edit (R189).
- A fork adds API surface without touching the kernel, with a defined path upstream (R216).
- Milestone **M4**: Pronto and the design collection use only public Core interfaces, need no direct SQL and no change
  to the write engine, and removing both leaves useful vaults. Benchmark vault: 100 agent packages; journey step 6.
