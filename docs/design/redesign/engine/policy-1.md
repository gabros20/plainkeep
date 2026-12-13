---
doc: policy-1
title: "Policy 1 · principals, grants, egress, executable content and sharing"
kind: engine
status: current
date: 2026-12-13
---
# Policy 1 · principals, grants, egress, executable content and sharing

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [Core r18](core-r18.md) · **New in r18**; takes over grants and their pins ([Core r17 §6.2](core-r17.md)), the egress policy ([§5](core-r17.md)), remote access ([§11.3](core-r17.md)) and the security row of [§10](core-r17.md)

**See also:** [PKF Essentials 0.18](../spec/pkf-essentials-0.18.md) · [Core r18](core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Operations](../spec/pkf-0.18-operations.md) · [Collaboration](../spec/pkf-0.18-collaboration.md) · [Conventions](../spec/pkf-0.18-conventions.md) · [Hosts](../spec/pkf-0.18-hosts.md) · [Transfer](../spec/pkf-0.18-transfer.md) · [Module SDK 1](module-sdk-1.md) · [Runtime 1](runtime-1.md) · [Application API 1](application-api-1.md)

**Policy** is who may do what to which records, with which software, toward which destination. It is engine and
service configuration, never part of the format: PKF carries actors, not access control, and a vault taken out keeps
no permissions ([PKF 0.18](../spec/pkf-0.18.md)). Operations fixes how authority meets a request and an operation's
effects ([Operations §§5, 9](../spec/pkf-0.18-operations.md)); this document says where that authority comes from.

Six rules carry it:
1. **Deny by default.** Nothing is readable, writable, executable or sendable without a grant.
2. **An actor name selects nothing.** Authority comes from the authenticated principal and its grants, never from a
   name in a request, a record or a manifest.
3. **Requests in the vault grant nothing.** Grants live on the device or in the service, outside every vault.
4. **Reading, taking out, reading history, executing, installing, sending to a provider and changing the outside world
   are separate capabilities.** None implies another.
5. **Data that leaves goes only where its labels allow**, including everything derived from it; when provenance is
   uncertain, it does not leave.
6. **Received content is inert.** A vault from someone else is safe to open and inspect and enables nothing.

The hosted service follows a **disclosed trusted-service model**: the service can read the content it stores; there is
no end-to-end encryption in the first service; strong tenant isolation and owner-held export are its guarantees, and
its terms say so plainly. An encrypted profile is investigated separately.

## 1. Scope

### 1.1 What this document owns

| Topic | Here | Owned elsewhere |
|---|---|---|
| Principals, roles, role defaults, agent principals | §2 | Agent modes and how they shape a request: [Operations §9](../spec/pkf-0.18-operations.md); live roles per role: [Collaboration §5](../spec/pkf-0.18-collaboration.md) |
| Capabilities, grants, pins, revocation, capability handles | §3 | Scope-entry evaluation (deny first, most specific, least access) and when authority is checked: [Operations §5](../spec/pkf-0.18-operations.md). Module capabilities and re-authorisation triggers: [Module SDK §§3, 8](module-sdk-1.md) |
| Who may authorise each effect; egress rules, destinations, draft-only actions | §4 | Effect definitions and the authoritative descriptor: [Operations §9](../spec/pkf-0.18-operations.md); label propagation: [Runtime §8](runtime-1.md) |
| Store, inspect, install, execute | §5 | Which records may carry instruction authority: [Conventions §6](../spec/pkf-0.18-conventions.md); the projection pipeline and deployment records: [Hosts §6](../spec/pkf-0.18-hosts.md) |
| Share, publish, collaborate; closures; dynamic shares; take-out scope | §6 | Publication mechanics: [Storage §8](../spec/pkf-0.18-storage.md), [Transfer §4](../spec/pkf-0.18-transfer.md) |
| Remote surfaces: SSH, tokens, the node | §7 | — |
| Audit | §8 | Run logs and private text: [Runtime §8](runtime-1.md) |

### 1.2 Decisions and what changed from Core r17

Decisions folded in: R224 (share, publish, collaborate; closures; roles; field-level permission; distinct
capabilities; agent modes), R213 (handles, effects, draft-only), R190 (store, inspect, install, execute), R187
(declarations grant nothing), R206 (historical reads and raw objects need explicit authority), R161 (trusted-service
model), R203 (request identity per principal and vault).

| Change | From r17 | Decision |
|---|---|---|
| **Changed.** Token scope levels (`none`, `read`, `propose`, `apply`) are now the per-entry levels of a grant; their evaluation moved to Operations, which owns it; this document keeps tokens, their binding and the worked examples | §11.3 | R224 |
| **Changed.** Live access per level becomes live access per role, with the levels mapped onto roles (§7.4) | §11.3 | R224 |
| **New.** Six roles; field-level permission only through projected representations; sharing closures; dynamic shares with reviewed membership | — | R224 |
| **New.** Take-out, raw history, historical reads, raw object retrieval, execution, installation and provider egress as separate capabilities | — | R224, R206 |
| **New.** Store, inspect, install and execute as four authorisations; install approvals bound to the exact artifact and its closure; received vaults inert | — | R190 |
| **New.** External mutation as an effect that is off by default; messages, posts and payments are drafts with no grant that changes that | — | R213 |
| **Removed.** Nothing from r17 §11.3 is removed; the scope algorithm is moved, not changed | — | — |

## 2. Principals and roles

### 2.1 Principals

A **principal** is who a surface authenticated. Every request has exactly one; it decides every grant that applies.
An **actor** ([Records §10](../spec/pkf-0.18-records.md)) is who a request says acted, and is attribution only.

| Principal kind | Id form | Authenticated by |
|---|---|---|
| Local person | `os:<user>@<device id>` | The operating-system account running the CLI, the app or the plugin |
| Token holder (an agent, a Shortcut, an extension) | `tok:<token name>@<node or service id>` | A bearer token (§7.2) |
| SSH key | `ssh:<key name>@<node id>` | The node's `authorized_keys` forced command (§7.1) |
| Organisation member | `org:<org id>/user:<user id>` | The hosted service's sign-in |
| Module instance | `module:<module id>@<artifact sha256 prefix>` | The host that instantiated it ([Module SDK §4](module-sdk-1.md)) |
| Replica | `replica:<replica id>` | Its registration with a store ([Replication §2](../spec/pkf-0.18-replication.md)) |
| Public reader | `public:<publication id>` | Holding a publication's address; reads that publication only (§6.4) |

A surface that cannot bind exactly one principal refuses the request with `principal-unbound`. A module instance's
authority is its grant, intersected with the authority of whoever started the job ([Module SDK §6](module-sdk-1.md)).

### 2.2 Roles

A **role** is a named bundle of default capabilities (§3.1). It is granted to a principal on a scope (a vault, a
folder, a collection, a contract, a record) and is further limited by vault, contract, record, operation, field and
destination. The scope levels each role implies, and how an agent's mode narrows a request, are applied by
[Operations §§5, 9](../spec/pkf-0.18-operations.md).

| Role | Default capabilities | Scope level | Not included unless granted separately |
|---|---|---|---|
| `viewer` | `read`, `query` over authorised published data | `read` | Comments, proposals, history, take-out, export |
| `commenter` | As viewer, plus `annotate`: comments and annotations as records ([Records §8](../spec/pkf-0.18-records.md)) | `read` on content; `apply` on its own annotations | Proposals to content |
| `contributor` | As commenter, plus `propose`: every change becomes a proposal or a branch | `propose` | Applying anything |
| `editor` | As contributor, plus `apply` within scope and `join-live` with role `edit` | `apply` | Publishing, sharing, membership |
| `publisher` | As editor, plus `publish` (reviewed releases), `export` of reviewed closures, `share` within scope | `apply` | Membership, policy, raw history |
| `administrator` | As publisher, plus `administer`: membership, roles, policy, grants, tokens, providers, restore, generations | `apply` | Nothing is implied for `raw-history`, `take-out` of others' drafts, `install`, `execute` or `egress:*`: an administrator grants them explicitly, to themselves included, and the grant is audited |

**Review authority** on a scope (accepting or rejecting proposals, merging branches, confirming or retiring
memories, [Conventions §6](../spec/pkf-0.18-conventions.md)) is held by persons with `editor` or above on that scope,
or by a run holding a review grant a person made for that scope explicitly.

The owner of a personal vault is its `administrator`. On a node, the node rule of
[Operations §5](../spec/pkf-0.18-operations.md) holds whatever the role: an edit of a person's note by the node's own
principals is a proposal.

### 2.3 Agents

An agent is a principal (a token, an SSH key or a module instance) with a role and an **agent mode**: `read`,
`checked-edit` or `branch` ([Operations §9](../spec/pkf-0.18-operations.md); on live notes,
[Collaboration §5](../spec/pkf-0.18-collaboration.md)). The mode is bounded by the role: `read` needs `viewer`,
`branch` needs `contributor`, `checked-edit` needs `editor`.

- **A new agent's default** is `contributor` on the folders the person names, in mode `branch`: it reads there and
  every change it makes waits for a person. Anything more is a separate grant.
- **Declarations grant nothing.** An agent record's model preferences and requested capabilities, and a skill's native
  capability fields, are shown and compared with grants ([Conventions §6](../spec/pkf-0.18-conventions.md)); they
  never become a grant.
- **An agent never accepts.** Accepting or rejecting proposals, merging branches, approving installs or publications
  and restoring are a person's acts ([Application API §2](application-api-1.md)), whatever role an agent token holds.
- **Instruction authority.** Which records may be supplied in the instruction role, and that untrusted content never
  gains it, is [Conventions §6](../spec/pkf-0.18-conventions.md)'s rule. Policy enforces the principal side: selecting
  a record as an instruction needs the `instruct` capability (§3.1), which only persons hold; an agent run cannot
  grant it, raise its own, or widen what its grants and effects allow by anything it reads.

## 3. Grants and capability handles

### 3.1 Capabilities

| Capability | Lets the principal | Notes |
|---|---|---|
| `read` | Read authorised records at the current revision | Through scope entries (§3.3) and field views (§3.5) |
| `query` | Query, search, count and traverse links over what it may read | Scope applies before traversal and counts |
| `annotate` | Create comments and annotations | As records, through Operations |
| `propose` | Submit changes as proposals or branch edits | |
| `apply` | Commit changes within scope | Subject to agent mode and the node rule |
| `join-live` | Join live documents with the role its scope level gives | [Collaboration §5](../spec/pkf-0.18-collaboration.md) |
| `history` | Read earlier revisions (`at-revision` reads of a revision other than the current one) | Separate from `read`; `history-not-authorised` otherwise |
| `raw-history` | Read collaborative document history, history packages, deleted text | Separate from `history`; needs stronger consent ([Collaboration](../spec/pkf-0.18-collaboration.md), [Transfer §8](../spec/pkf-0.18-transfer.md)) |
| `object-read` | Retrieve a stored object by digest | Only objects reachable from a record and revision the principal may read; knowing a SHA-256 grants nothing (`object-access-denied`) |
| `export` | Export a filtered snapshot to a destination | The destination must pass egress (§4) |
| `take-out` | Take the whole vault out ([Transfer](../spec/pkf-0.18-transfer.md)) | Others' drafts by §6.6 |
| `share`, `publish` | Create shares and publications within scope (§6) | Each publication needs a person's approval of its closure |
| `install` | Materialise an artifact into another application's managed location (§5) | Per artifact closure and target |
| `execute` | Run a module, workflow or recipe in plainkeep's runtime (§5) | A module grant ([Module SDK §4](module-sdk-1.md)) |
| `instruct` | Select records to be supplied to an agent in the instruction role, under [Conventions §6](../spec/pkf-0.18-conventions.md)'s conditions | Persons only (§2.3) |
| `accept` | Accept or reject a proposal, merge a branch | Persons only, in an interactive session or a Git merge; never through MCP; not included in `apply` ([Operations §9](../spec/pkf-0.18-operations.md)) |
| `egress:<destination>` | Release data to one registered destination (§4.3) | Per destination; subject to labels |
| `provider:<name>` | Hold a handle to a configured provider | Remote providers also need `egress:` |
| `external-mutation:<destination>` | Perform an outside action other than a message, post or payment (§4.2) | Off by default |
| `administer` | Manage membership, roles, policy, grants, tokens, providers, generations; restore | Audited |

Module principals hold the module capabilities of [Module SDK §3](module-sdk-1.md) (`record.read`,
`change.propose`, `provider.embedding` …) under the same grant record; each maps onto the capabilities above (for
example `change.propose` onto `propose`, a remote `provider.*` onto `provider:<name>` plus `egress:<destination>`).

### 3.2 Grants

A **grant** gives one principal one capability over a scope, for a time, pinned to what it was approved against.

```json
{"grant": "gr_01jf3m8q2r",
 "principal": "module:org.example.image-palette@3a489738",
 "capability": "change.propose",
 "scope": [{"folder": "Images/", "level": "propose"}, {"folder": "Images/Private/", "level": "none"}],
 "fields": ["colors"],
 "destinations": [],
 "budgets": {"provider_calls_per_day": 0},
 "pins": {"artifact": "sha256:3a48973877527eafe85efe99cd1442e83362adc2a7a1718a61b6ef24d0851c7e",
          "providers": {},
          "field_view": "sha256:5f0c…",
          "behaviour": {"contract:org.plainkeep.contract.asset@1": "sha256:9e12…"}},
 "issued_by": "os:tamas@dev_m4",
 "issued_at": "2026-12-13T10:20:00Z",
 "expires_at": null,
 "vault": "st_7k2m9q"}
```

- **Where grants live.** In the context's grant store in device state (the folder form), or in the organisation's
  service policy (the hosted form). Never in a vault, never carried by take-out, never replicated by a carrier.
- **Who makes them.** A local person, or a member whose role allows it in the service; later, a signed team policy.
  Grants are made after a preview ([Module SDK §4](module-sdk-1.md) for modules; §7.2 for tokens).
- **Requests sync; grants do not.** A module request in a vault ([Files §13](../spec/pkf-0.18-files.md)) is visible to
  every copy and grants nothing; each device or service decides.
- **Pins.** A grant is pinned to: the module artifact's SHA-256; the capability; each provider's configuration digest
  (endpoint, model, locality); the approved field view; and the PKF behaviour that can change the effect (type note
  content hashes whose behaviour keys the module acts on, contract digests and pack lock entries it writes through). A
  change to any pin suspends the grant until a person approves again; for modules the full list of triggers is
  [Module SDK §8](module-sdk-1.md)'s.
- **Scoped apply.** A person may grant `apply` for one scope instead of proposing (the records a hub links, one type's
  records, one project's records); everything outside it stays a proposal. **Types are proposed, not applied**: a
  change to `plainkeep/types/` or a contract binding by a module or agent is a proposal, with the type checks and the
  records it would leave invalid in its preview, unless the person granted `apply` on that folder.

### 3.3 Scope entries

A grant's scope is a list of entries, each naming a folder (a path prefix), a type, a contract, a collection or an id,
with a level `none`, `read`, `propose` or `apply`. Their evaluation (deny first; an id entry decides; the most specific
entry per dimension and the least access across dimensions; no entry means `none`), and the checks at submission,
dispatch, commit and response, are [Operations §5](../spec/pkf-0.18-operations.md)'s. Worked examples, carried from
r17:

| Entries | Record | Effective level |
|---|---|---|
| `Work/: read`, `type task: apply` | `Work/Roof.md`, `type: task` | `read`: both dimensions match; the lower wins |
| `Work/: apply`, `Work/Private/: none` | `Work/Private/Salary.md` | `none`: deny first |
| `Work/: propose`, `id pk_…: apply` | that note, in `Work/` | `apply`: an id entry decides; then, on a node, the node rule makes it `propose` |
| `Inbox/: apply`, `ops: [create]` | a new note in `Inbox/` | A create only |
| (no entry) | any record | `none` |

**Scope comes first.** A principal's scope, its field view and the egress policy for its destinations apply before link
traversal, aggregates, counts, search hits, context selection and provider dispatch, not after. A due-date module that
reads tasks receives tasks' `due` and `status`, never the journal bodies those tasks link to; a count it asks for
counts only records it may see; a result that would reveal a withheld record says only that something was withheld.

### 3.4 Checked when the call runs; revocation

- Every grant is checked at the point of effect: a provider call at dispatch, not when its job was queued; a write at
  commit; a stream at each event ([Operations §5](../spec/pkf-0.18-operations.md), [Runtime §3](runtime-1.md)).
- A grant's **epoch** is the number of matching revocations this device has applied. **Every revocation the device has
  seen, and how far it had read each member's log, is remembered outside the vault**, so restoring an old log together
  with an old grant store cannot bring a revoked grant back (in 0.7 it did, in 7 of 250 random restore sequences), and
  a rewound log is detected.
- A revocation made on another member takes effect when it arrives. A vault MAY opt in to a lease that requires a
  recent heartbeat from every active member before any remote call.
- Revocation fails queued and in-flight work at its next check with `authority-revoked`
  ([Operations §5](../spec/pkf-0.18-operations.md)); committed steps stay committed. A job never outlives the
  authority it started under.

### 3.5 Field views

A **field view** is the set of property keys a principal may read on records in a scope. Field-level permission is
enforceable only through a **projected representation**: the principal receives records through `read`, `query` or a
replica manifest that omits the fields, never the raw Markdown file that contains them. Any path that would hand the
raw bytes to such a principal (`read` with `document`, `object-read` of the file, a full-folder replica, `join-live` on
the note, a take-out) is refused with `field-projection-required`. A full-folder replica cannot enforce per-note or
per-field privileges against a person with unrestricted access to their file system; selective replicas receive scoped
manifests containing only authorised content ([Replication §2](../spec/pkf-0.18-replication.md)).

### 3.6 Capability handles

Inside the engine, authority travels as **capability-bearing handles**, not as ambient access:
- An extension receives a scoped snapshot, a permitted query interface, a staging interface or a named provider
  handle ([Module SDK §5](module-sdk-1.md)); never the file system, a raw database connection or a universal engine
  object.
- A handle is bound to a principal, the grant ids that justify it, a pinned revision and a scope. Every method
  re-checks the grant; a revoked grant fails the next use with `denied`.
- Handles **attenuate only**: a handle derived from another (a query cursor from a snapshot, a handle passed to a
  dependency) has at most the parent's scope ([Module SDK §6](module-sdk-1.md)).
- A handle never crosses a process or network boundary as a bearer value. Surfaces carry requests; the receiving
  engine creates its own handles from the authenticated principal.

### 3.7 Credentials

Credentials are **references** (an environment variable name, `op://vault/item/field`), resolved only by the host, at
dispatch, inside the effect gateway ([Runtime §3](runtime-1.md)). A resolved secret never enters a vault, a receipt, a
log, a transcript, a derivation key, a module's memory or an error message. Credential references and tokens are
`authority-secret` state ([Module SDK §7](module-sdk-1.md)).

## 4. Effects and egress

### 4.1 Who may authorise each effect

Effects are defined by [Operations §9](../spec/pkf-0.18-operations.md); an operation's descriptor names the effects it
may have, and no surface text, MCP annotation or manifest can narrow that set. Policy says what each needs:

| Effect | Needs | Default |
|---|---|---|
| `read` | `read` (plus `history`, `raw-history` or `object-read` where those apply) | Per role |
| `compute` | Nothing beyond the operation's own authority | On |
| `derive` | `execute` for the module or recipe; the derivation inherits the inputs' labels ([Runtime §8](runtime-1.md)) | On for granted modules |
| `propose` | `propose` | Per role |
| `publish` (apply a mutation) | `apply`, the agent mode allowing it, the node rule | Per role |
| `install` | `install` for the exact artifact closure and target, approved by a person (§5) | Off |
| `egress` | `egress:<destination>` and the labels of every item allowing that destination (§4.3) | Off for remote destinations |
| `external-mutation` | `external-mutation:<destination>` for the specific action; never for messages, posts or payments (§4.2) | Off |

### 4.2 Draft-only actions

Plainkeep never transmits a message, a post or a payment. A connector, module, agent tool or workflow that would send
an email or chat message, publish a social post, or move money produces a **draft**: a record the person sends
themselves, outside plainkeep or through an application of their choosing. A request for such an action is answered
with the draft and `external-mutation-draft`. No grant, role or approval turns a draft into a send.

Other external mutations (marking a message read at its source, archiving a bookmark in the service it came from,
creating a calendar hold in the person's own calendar) need `external-mutation:<destination>` for that action, are
dispatched through the effect gateway with an effect id and receipt ([Runtime §3](runtime-1.md)), and are refused
without the grant with `not-permitted`.

### 4.3 Destinations and the egress policy

**Every consumer is a destination.** A destination is anything data can leave plainkeep's control toward: a remote
provider (a hosted model, a search API), an MCP client, an export or backup target, a publication, a share, a replica
on another principal's device, a webhook. Each is registered with a name, a locality (`local` or `remote`) and an
owner. An MCP client is registered as `local` or `remote`; what reaches a remote one (a hosted model behind a local MCP
socket) passes the same policy. An unregistered destination is `remote`.

**The egress policy** is a set of rules the person (or the organisation) sets, kept with the grants, never in the
vault. A rule withholds records by any property, type, area link, tag or path, from all remote destinations or from
named ones:

```json
{"egress": 1,
 "rules": [
   {"withhold": {"area": "health"}, "from": "remote"},
   {"withhold": {"tag": "private"}, "from": "remote"},
   {"withhold": {"folder": "Finance/"}, "from": ["provider:hosted-llm", "mcp:remote-desktop"]}
 ]}
```

- **An area rule follows `projects` links transitively**: a project that names `health` as its area, and its tasks,
  are withheld with it ([Conventions §3](../spec/pkf-0.18-conventions.md)).
- The rules evaluate each record to a set of **labels** ([Runtime §8](runtime-1.md)); derived data carries the union of
  its inputs' labels; data whose provenance cannot be established is labelled `unknown`.
- **Release** to a destination requires every label to allow it. `unknown` allows no remote destination: release fails
  closed with `egress-provenance-unknown`. A withheld item is refused with `egress-withheld`; the request may proceed
  without it where the operation allows (an export of the rest, with the refusal list shown first).
- **Remote-capable module instances receive only egress-allowed data** on every input path, structurally
  ([Module SDK §5](module-sdk-1.md)); a module that needs withheld data runs local-only, as a separate instance.
- Every release is an effect with a receipt naming the destination, the item count and bytes, and the labels checked;
  never the content.
- **Push and publish from a pinned snapshot.** An export, a backup push, a Git push or a publication is computed from
  one pinned revision; if anything in it is withheld from the destination, the release is refused with the path that
  caused it ([Transfer](../spec/pkf-0.18-transfer.md)).

## 5. Executable content trust

### 5.1 Four authorisations

Skills, prompts, workflows, modules, hooks, CI files and editor plugins are content that can make software act.
Plainkeep separates four actions; authorisation for one does not authorise the next.

| Action | What it is | Needs | Binds to | Goes stale when |
|---|---|---|---|---|
| **Store** | Keeping the package or record in a vault or a package store | `propose` or `apply` where it is stored | — | — |
| **Inspect** | Reading it, listing its files, diffing, validating its native contract | `read` | — | — |
| **Install** | Materialising it into another application's executable or instruction-bearing location (a host's skills folder, an editor's plugin folder, a CI configuration) | `install`, approved by a person for this artifact closure and target | The exact projected artifact's digest and its dependency closure, the compiler identity and version, the target profile and location ([Hosts §6](../spec/pkf-0.18-hosts.md)) | Any file in the closure, the compiler, the target folder or the target profile changes (`install-approval-stale`) |
| **Execute** | Running it in plainkeep's runtime: a module, a recipe, a workflow | `execute`: a module grant ([Module SDK §4](module-sdk-1.md)), or activation of a workflow by a person | The module artifact digest and grant pins; the recipe's id and version | A pin changes ([Module SDK §8](module-sdk-1.md)) |

A request for an action without its authorisation is refused with `install-not-authorised` or
`execute-not-authorised`; the preview of the missing approval is offered.

### 5.2 The install preview

An install approval is given on a preview, and the preview MUST show everything that will let the installed content
act without a further prompt in its target application. For each artifact in the closure it lists: the target
location and profile; every file with its digest; added, replaced and removed files against the deployed inventory
([Hosts §6](../spec/pkf-0.18-hosts.md)); every script or executable file; and every capability the target application
will grant on the content's say-so. For Claude Code skills, two such features exist and the preview MUST show both,
line by line:

- **Shell commands run on load.** A line ``!`<command>` `` in a skill's body is executed by Claude Code when the skill
  is invoked, before its content reaches the model, and the output replaces the line
  ([Claude Code skills, "Inject dynamic context"](https://code.claude.com/docs/en/skills)). The preview lists each such
  command as a command that will run on the person's machine.
- **Pre-approved tools.** The `allowed-tools` field lets the model use the listed tools without asking while the skill
  is active, and Claude Code applies a project skill's `allowed-tools` even in a folder that was never trusted
  ([Claude Code skills, "Pre-approve tools for a skill"](https://code.claude.com/docs/en/skills)). The preview lists
  each pre-approved tool and its pattern.

Equivalent features of other targets are listed the same way by their host profiles. A change to any listed line or
field after approval makes the approval stale (`install-approval-stale`), because the approval binds the exact bytes.

### 5.3 Received content is inert

A vault, archive, bundle or package received from someone else, or imported from outside, is **safe to inspect**:
- opening, indexing, searching, rendering and transferring it run nothing it contains;
- it enables no skill, agent, workflow, recipe, module, hook, CI job or editor plugin it carries, and installs nothing
  into any host folder;
- its module requests are shown, never acted on ([Module SDK §3](module-sdk-1.md));
- its instruction-bearing records are supplied to agents only as [Conventions §6](../spec/pkf-0.18-conventions.md)
  allows; no approval made elsewhere carries over to this vault.

The engine reports what it found with `content-inert` (info): the count of executable or instruction-bearing items and
where they are, so the person can inspect them. Each item becomes installable or executable only through §5.1, one
approval at a time.

### 5.4 What plainkeep can and cannot enforce

A host states which safeguards it enforces:

| Where it runs | Enforced by plainkeep |
|---|---|
| A sandboxed module in plainkeep's runtime | Handles, grants, limits, egress ([Module SDK §5](module-sdk-1.md)) |
| A trusted adapter or native extension | Nothing beyond review and qualification; the preview says "fully trusted" ([Module SDK §2](module-sdk-1.md)) |
| A skill or plugin installed into another application | Only what was installed, and that it was approved and verified on install. What the application then lets it do is that application's; plainkeep does not claim to sandbox it |

An installed skill that a person edited in the host is a divergent working copy: shown, offered for import, never
overwritten ([Hosts §6](../spec/pkf-0.18-hosts.md)).

## 6. Sharing and closures

### 6.1 Three separate products

| Product | Gives | Built on |
|---|---|---|
| **Share** | Another principal authorised access to a changing set of records | Grants with roles (§§2–3) on a closure |
| **Publish** | A reviewed, independently consumable snapshot | The `publish` operation ([Application API §2](application-api-1.md)), a pinned revision, public read views ([Storage §8](../spec/pkf-0.18-storage.md)) |
| **Collaborate** | Exchange and reconciliation of edits to authorised working content | Proposals and live documents ([Collaboration](../spec/pkf-0.18-collaboration.md)) |

They coexist or are used alone. Sharing does not imply publishing, and collaborating on a note does not share
anything it links to.

### 6.2 Granularity

A share or publication selects one of: a record; a folder; a manual collection; a selected project (the project and
the records that link it through `projects`); a whole vault; a dynamic query result, under explicit policy (§6.5).

### 6.3 The sharing closure

Sharing a record does not grant access to everything it links to; sharing a collection does not grant access to every
attachment or source its members reference. What is shared is the **closure**, computed at a pinned revision:

```
closure = selected records
        + explicitly included attachments
        + required portable descriptors
        + permitted referenced records
        − withheld content
```

| Term | Rule |
|---|---|
| Selected records | The selection of §6.2, evaluated at the pinned revision |
| Explicitly included attachments | Attachments ([Records §3](../spec/pkf-0.18-records.md)) the sharer ticked, or that a selected relationship includes (for example "include originals of asset records"). An asset record without its original is shared as a description only |
| Required portable descriptors | Type notes, contract bindings and pack entries the shared records need to be read as typed; included automatically ([Records §11](../spec/pkf-0.18-records.md)) |
| Permitted referenced records | Records reached through relationships the sharer selected (a relation key and a depth, at most 2), each of which the sharer may share |
| Withheld content | Records and fields the egress rules withhold from the recipient's destination, and anything the sharer excluded. Field exclusions need a projected representation (§3.5) |

- **The preview** shows, before anything is shared or published: the closure's members by folder and type, the
  references that will be unavailable to recipients (links out of the closure, rendered as unavailable rather than
  broken), the withheld records the sharer can see and why, and the closure digest.
- **The approval binds the closure digest.** If the closure at publication time differs from the approved one, the
  publication is held with `share-closure-changed` and a new preview is shown.
- Withdrawing a share stops further access at the next check; content a recipient already received cannot be recalled,
  and the preview says so.

### 6.4 Publications

A publication is a reviewed snapshot of a closure at one revision, served through public read views
([Storage §8](../spec/pkf-0.18-storage.md)) or exported ([Transfer §4](../spec/pkf-0.18-transfer.md)). It needs
`publish` and a person's approval of its closure. Its readers are `public:<publication id>` principals, which may read
exactly that snapshot and nothing else: not later revisions, not history, not objects outside it.

### 6.5 Dynamic shares

A share defined by a query (every record tagged `team`) would otherwise expose a private note the moment someone tags
it. So:
- an **external** dynamic share (to a principal outside the organisation, or to a publication) defaults to **reviewed
  membership**: a record that newly matches is held with `share-member-pending` until the sharer approves it; a record
  that stops matching leaves at once;
- **automatic inclusion** is an explicit authorisation the sharer grants per share, audited, and still subject to the
  egress rules;
- an internal dynamic share (within the organisation, to a role) follows membership automatically, within the
  egress rules.

A live document's participants who lose access through a membership change are disconnected
([Collaboration §11](../spec/pkf-0.18-collaboration.md)).

### 6.6 Take-out, drafts and history

- `take-out` exports the whole vault a principal may read; it is distinct from `read` and from `export`.
- **Drafts** (unsubmitted proposals, branches, unpublished work) of other principals are included only when their
  authors shared them with the requester, or when the organisation's policy, set by an administrator and visible to
  members, assigns drafts to the organisation. By default a take-out carries the requester's own drafts only
  ([Transfer §8](../spec/pkf-0.18-transfer.md)).
- **History** (earlier revisions) needs `history`; **raw history** (collaborative document history, deleted text)
  needs `raw-history` and its own consent for an export. Neither is implied by `take-out` or by `administrator`.

## 7. Remote surfaces

### 7.1 One authorisation layer; SSH

A node (and the hosted service) serves remote callers through one authorisation layer, `plainkeep serve`. MCP over
HTTPS and the CLI over SSH both reach it.

**SSH forced command.** An agent's SSH key is restricted to a forced command with forwarding and terminals disabled:
`command="plainkeep serve --key <name>",restrict` in `authorized_keys` (no port, agent or X11 forwarding, no PTY).
- The key name is chosen by the node's administrator when the line is written; `plainkeep serve` binds the
  **server-selected principal** (`ssh:<name>@<node>`) from the node's own table and uses it for the whole session.
- It never takes a principal, a token or a scope from the client: `SSH_ORIGINAL_COMMAND` is parsed only as the
  request, and environment variables the client sends are ignored.
- `authorized_keys` and the key-to-principal table are writable only by the administrator, not by the account agents
  log into. A general shell account on the node is the person's own and outside what tokens guarantee.

### 7.2 Tokens

- Named and revocable by the person; stored on the node only as SHA-256 of the token (tokens are 256 random bits, so a
  plain hash suffices); never in the vault.
- Sent only inside an encrypted channel: SSH, TLS, or a private WireGuard network. Plain HTTP is accepted only on the
  loopback interface; the node's listener never binds a public address.
- Bound to an actor ([Records §10](../spec/pkf-0.18-records.md)): writes carry that actor and runs record the token's
  name. To every other copy the actor is attribution; the node's authentication grants nothing on another member.
- MAY carry an **operation allowlist** (`ops`). A capture-only token for a browser extension or a Shortcut is
  `ops: [submit]` restricted to creates (`"edits": ["create"]`), with `apply` on its inbox folder and nothing else.
- Carries a role and agent mode (§2.3) and scope entries (§3.3). Its effective scope is that scope intersected with the
  egress policy for its destination (a remote agent's token is a remote destination).
- Request ids and idempotency keys are scoped by principal and vault ([Operations §1](../spec/pkf-0.18-operations.md)).

**Issuing.** Tokens are issued only on the node's own terminal, or through the plugin or app with the person present.
Every new token, scope change and revocation is audited (§8) and written as one line in the node's own log note. A new
agent's default token is `contributor` in mode `branch` on the folders the person names (§2.3). In the hosted service,
tokens are issued by members whose role allows it, under the same grammar, and recorded in the organisation's audit
log.

### 7.3 Hosted sign-in

In the hosted service, people sign in through the organisation's identity provider; sessions are principals
`org:<org>/user:<id>` with the roles the organisation assigns. The protocol choices are `staged` (M7); whatever they
are, a session never carries a scope the service did not assign, and every request is evaluated against current
policy, never against claims cached in the client.

### 7.4 Live documents

A token's scope level maps onto a role for live documents, and [Collaboration §5](../spec/pkf-0.18-collaboration.md)
gives each role its live role:

| Effective level on the note | Role | Live role | Branches |
|---|---|---|---|
| `none` | — | Denied: the document is not even announced | None |
| `read` | `viewer` | `watch` | May read branches it can see |
| `propose` | `contributor` | `branch` | Read-write on its own branches only |
| `apply` | `editor` | `edit` | Its own branches; a person can review and merge others' branch proposals |

The node rule holds here too: an agent's token never edits a person's live note directly on the node; its edits go on
branches. A peer's identity is the principal the service authenticated, never a peer id a client claims. Joining needs
read access to the whole note; a share that withholds part of a note cannot be served as a live document (§3.5).

### 7.5 Revocation on remote surfaces

Revoking a token or a share fails its queued and in-flight writes at their next check with `authority-revoked`, stops
its subscriptions, ends its live connections ([Collaboration §5](../spec/pkf-0.18-collaboration.md); changes already
accepted stay, attributed), and is audited. Steps that committed before the revocation stay committed.

## 8. Audit

### 8.1 What is recorded

| Event | Recorded |
|---|---|
| Grants issued, changed, suspended, revoked; their pins | Principal, capability, scope summary, pins, by whom |
| Tokens issued, scope changes, revocations | Token name (never the token), scope, by whom |
| Module lifecycle transitions ([Module SDK §4](module-sdk-1.md)) | Module id, artifact digest, transition, grant ids |
| Install approvals and deployments; divergent copies found | Closure digest, target, compiler, approval evidence ([Hosts §6](../spec/pkf-0.18-hosts.md)) |
| Egress releases and external mutations | Destination, effect id, item count, bytes, labels checked; never content |
| Refusals for `egress-withheld`, `egress-provenance-unknown`, `object-access-denied`, `history-not-authorised` | Principal, operation, the rule; never the withheld path to the refused principal |
| Shares, closure approvals, publications, membership changes of dynamic shares | Closure digest, recipients, approver |
| Historical reads, raw-history reads and exports, raw object retrievals | Principal, revision range, count |
| Restores, new generations, policy changes, role changes | By whom, before and after digests |
| Live-document admission rejections ([Collaboration](../spec/pkf-0.18-collaboration.md)) | Connection principal, reason |

### 8.2 The log

- **Where.** Device state (folder form) or the service's audit store (hosted form); never the vault, never a carrier.
  The node also writes one human line per token or grant change in its own log note.
- **Shape.** Append-only JSON Lines, one event per line, each with `seq`, `time`, `principal`, `event`, `details` and
  `prev`, the SHA-256 of the previous line's bytes. A broken chain is reported at the next `verify`.
- **Content.** Never record text, property values of withheld records, secrets, tokens or credentials. Paths are
  recorded; the log is readable only by `administrator`s, and each principal may read the entries about itself.
- **Retention.** One year by default, configurable; audit entries are `operational-recovery` state
  ([Module SDK §7](module-sdk-1.md)) and go into the service recovery backup, not into take-out.

### 8.3 Diagnostics this document owns

Codes Policy decisions produce that other parts own keep their owners: `not-permitted`, `authority-revoked`,
`review-required` ([Operations](../spec/pkf-0.18-operations.md)); `instruction-demoted`, `privilege-requested`
([Conventions](../spec/pkf-0.18-conventions.md)).

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `principal-unbound` | error | refuse | The surface could not bind exactly one authenticated principal to the request |
| `egress-withheld` | error | refuse | An item's labels withhold it from this destination; the rest may proceed where the operation allows |
| `egress-provenance-unknown` | error | refuse | An item's provenance cannot be established, so it may not reach a remote destination |
| `external-mutation-draft` | info | report | A message, post or payment was produced as a draft; plainkeep does not send it |
| `install-not-authorised` | error | refuse | No approved install for this artifact closure and target |
| `install-approval-stale` | warning | hold | The artifact, its dependency closure, the compiler or the target changed since approval |
| `execute-not-authorised` | error | refuse | No grant to run this module, recipe or workflow |
| `content-inert` | info | report | A received vault or package contains executable or instruction-bearing content; none of it is enabled |
| `share-closure-changed` | warning | hold | The closure at publication differs from the approved closure digest |
| `share-member-pending` | info | hold | A record newly matches an external dynamic share and waits for the sharer's review |
| `field-projection-required` | error | refuse | A principal restricted by a field view asked for raw bytes, a full replica or a live document that would reveal withheld fields |
| `history-not-authorised` | error | refuse | A read of an earlier revision, or of raw history, without `history` or `raw-history` |
| `object-access-denied` | error | refuse | An object was requested by digest without `object-read`, or is not reachable from a record and revision the principal may read |
