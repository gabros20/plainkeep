---
doc: product-organization-wiki
title: "Product · Organization wiki"
kind: product
status: staged
date: 2026-12-13
---
# Product · Organization wiki

**Status:** staged design; nothing here has run · **Date:** 13 Dec 2026 · **Part of:** [Core r18 §14](../engine/core-r18.md) · **New in 0.18**; replaces the A0/A1 handbook and A5 walkthroughs of [Page 36](../pages/36-every-level.html)

**See also:** [Products](README.md) · [Conventions §2](../spec/pkf-0.18-conventions.md) · [Hosts §3](../spec/pkf-0.18-hosts.md) · [Collaboration §5](../spec/pkf-0.18-collaboration.md) · [Collaboration §12](../spec/pkf-0.18-collaboration.md) · [Policy §6](../engine/policy-1.md) · [Deployments §4](../engine/deployments-1.md) · [Page 39 · Decisions](../pages/39-review-response.md)

## 1. Purpose and users

A team's handbook, wiki and standard operating procedures, plus an agent-maintained knowledge base the team's agents
read. Members edit in Obsidian, in GitHub's web editor or in the hosted web app; page owners review changes; agents
propose. An organisation can start as a Git repository (A0/A1), move into the hosted service (A5) and take it back
out, with the same files throughout.

Users: members (most read, many contribute), page owners (answer for a page's truth), communications (publish a
reviewed snapshot), an administrator, and agents acting for members.

Three separate products are involved, usable together or alone ([Policy §6](../engine/policy-1.md)): **share** (give
members access to a changing set of records), **publish** (produce a reviewed, independently consumable snapshot,
such as a public help site) and **collaborate** (co-edit working content live).

## 2. Packs and contracts

`org.plainkeep.pack.knowledge`, `org.plainkeep.pack.action` (projects) and two more packs of the PKF catalogue, `org.plainkeep.pack.people` and
`org.plainkeep.pack.meetings` ([Conventions §1.5](../spec/pkf-0.18-conventions.md),
[Contracts §7.9](../spec/pkf-0.18-contracts.md)). There is no handbook pack: procedures are notes of the kinds the
knowledge pack already has. Contracts marked (candidate) have stated fields and no published version yet.

| Local type | Kinds | Contract | Pack |
|---|---|---|---|
| `note` | `topic`, `concept`, `guide`, `reference` | `org.plainkeep.contract.page` (candidate) | knowledge |
| `note` | `howto`, `runbook`, `policy` | `org.plainkeep.contract.page` (candidate) | knowledge |
| `hub` | `home`, `topic`, `space` | `org.plainkeep.contract.hub` (candidate) | knowledge |
| `person` | — | `mdbase.person@2.0.0` | knowledge, people |
| `organization` | `company`, `community` | none | people |
| `project` | `project`, `area` (a team is an `area`), `goal` | `org.plainkeep.contract.project` (candidate) | action |
| `decision` | — (statuses `proposed · accepted · rejected · superseded`) | none | meetings |

The `page` contract already carries `owners`, `checked` and `volatility`; the organisation's own rule lives in its
`note` type note: `owners` (links to people) is required for the kinds `runbook` and `policy`, and `checked` and
`volatility` drive the freshness windows of [Conventions §2](../spec/pkf-0.18-conventions.md). `owners` is content: it names who reviews, and grants
nothing. Who may merge or apply is the Git host's rule or the service's policy.

A replaced policy is a new record; the old one gets `status: superseded` and `superseded_by`, and stays.

## 3. Module set

| Module | Kind | Trust class | Effects |
|---|---|---|---|
| `org.plainkeep.pack.knowledge`, `.action`, `.people`, `.meetings` | schema packs | declarative contribution | none |
| `org.plainkeep.module.knowledge` | validator + workflow | first-party | `compute` freshness and owners; `propose` LLM-wiki runs |
| `org.plainkeep.module.git-bridge` | `host-bridge` | trusted adapter | `egress` (push), `propose` inbound changes |
| collaboration engine ([Live §3](../engine/live-1.md)) | runtime component | Core | live working state; publication through the checked write |
| `org.plainkeep.module.review` (proposed; not in Module SDK §2.4's first-party table) | view | declarative contribution | presents proposals and branches |
| `org.plainkeep.module.publish-site` (proposed, as above; releases through the `publish` operation) | processor | sandboxed | `publish` a static snapshot, `egress` to the named hosting destination |
| `org.plainkeep.module.full-text-search`, `semantic-search` | processor (index) | first-party | `derive`; authorisation applied before hits |
| policy service | — | trusted (service) | roles, grants, closures, audit |

## 4. Privileges

| Role | Who | Default authority |
|---|---|---|
| `viewer` | every member | read and query authorised published data |
| `commenter` | contractors | add comments and annotations |
| `contributor` | most members; agents | propose changes (pull requests at A0/A1, proposals or branches at A5) |
| `editor` | page owners, team leads | apply changes, join live sessions on pages they may edit |
| `publisher` | communications | release reviewed snapshots |
| `administrator` | IT | membership, policy, roots, storage, take-out |

Roles are further limited by folder, contract, record, operation and destination. `People/Compensation/` is visible to
HR only. Two limits are stated rather than hidden:

- **Raw files carry all their fields.** A member who may not see a field cannot be given the Markdown file that holds
  it; field-level permission needs a projected representation the service serves.
- **A Git mirror cannot enforce per-note privileges** on whoever clones it. The Git bridge mirrors only a scoped
  manifest: the closure every repository reader may see. Restricted folders never reach the repository.

Agents: `read` for questions; `checked-edit` for a small fix with exact preconditions; `branch` for restructuring a
section. An LLM-wiki run is proposed by default; a routine apply right for one hub's scope is an explicit grant. In a
live session an agent's larger change is a branch, reviewed whole; hunk acceptance is not offered. Reading the current
text of a live document does not authorise its edit history; a restricted share gets a clean document generation
([Collaboration §11](../spec/pkf-0.18-collaboration.md)). Take-out, raw history, installation and provider egress are
separate capabilities from reading.

## 5. Physical representation and storage profile

```text
handbook/                        A0/A1: one Git repository
  README.md                      home hub, shown first by GitHub
  AGENTS.md  .gitattributes (* -text)  .github/workflows/pkf.yml  pkf
  Engineering/  People/  Policies/  Runbooks/  Decisions/
  plainkeep/vault.md (links: markdown)  types/  contracts/  bindings/  views/
```

| Level | Store | Notes | Binaries | Live working state | Mirror |
|---|---|---|---|---|---|
| A0/A1 | Git working trees ([Hosts §3](../spec/pkf-0.18-hosts.md)) | files | files or Git LFS (a pointer without content is unavailable) | none | the repository itself |
| A4 | `folder` on a team node | files | files | optional, single owner on the node | Git bridge |
| A5 | `postgres-object`, one schema and one bucket prefix per vault | `.md` ≤ 8 MiB as rows | bucket objects | document owners hold accepted changes durably until publication; part of the service recovery backup | Git bridge, scoped manifest |

The hosted service is a trusted service with disclosed operator access; it does not promise end-to-end encryption.
An organisation may bring its own PostgreSQL database and S3-compatible bucket and revoke the service at any time.

## 6. API usage

| Operation | Read mode | Use |
|---|---|---|
| `org.plainkeep.op.query@1` | `eventual` for browsing and search; `current` before an edit | Pages, due reviews (`freshness`), owners |
| `org.plainkeep.op.join@1`, `leave@1` | `live` | Co-editing a page |
| `org.plainkeep.op.propose@1`, `review@1` | `current` | Branches and proposals; whole-branch merge; approval binds the resulting text |
| `org.plainkeep.op.preview@1`, `submit@1` | `current` | Small checked edits; an atomic plan with live steps is refused |
| `org.plainkeep.op.publish@1` | `at-revision` | A reviewed snapshot for the help site |
| `org.plainkeep.op.replicate@1` | — | The Git bridge in both directions |
| `org.plainkeep.op.export@1`, `backup@1`, `restore@1` | `at-revision` | Take-out; service recovery into a fresh generation |

Surfaces: the web app over HTTP/RPC, remote MCP for agents with scoped tokens, the CLI against the service.

## 7. Offline behaviour

The commitments of [Collaboration §12](../spec/pkf-0.18-collaboration.md), concretely:

- A member with the desktop app or a local replica reads authorised pages without the service.
- Offline edits survive a restart, and the UI shows three different states: saved on this device, accepted by the
  service, published into the vault.
- Reconnecting never discards pending work; an uncertain base becomes a proposal.
- A member whose access is revoked can recover their own unaccepted draft where policy permits; revocation cannot
  erase copies made earlier.
- The browser-only client caches best-effort; it is portable, not local-first.

## 8. Take-out result

A folder, a tar or ZIP archive, or a Git repository, verified against the tree hash. Git history is included only
with the stronger consent history export needs, and importing it never reconnects old participants
([Transfer §8](../spec/pkf-0.18-transfer.md)). Actors travel as attribution; roles, grants and tokens do not. Unpublished
live drafts are listed in the unresolved-work report and exported explicitly if asked. The service recovery backup,
used to restore the service itself, is a separate artifact and is not a take-out.

## 9. What it proves

- Sharing, publishing and collaboration are separate, and each states what it cannot enforce (R224, R232).
- One vault moves between a Git repository and a hosted database and back without conversion (R197, R199).
- Live collaboration publishes ordinary file revisions; the collaborative state is never a second source of truth
  (R226, R227).
- Milestones **M6** (node), **M7** (production database and move), **M9** (multiplayer).
