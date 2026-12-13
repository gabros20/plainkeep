---
doc: runtime-1
title: "Runtime 1 · jobs, effects, recipes and processing"
kind: engine
status: current
date: 2026-12-13
---
# Runtime 1 · jobs, effects, recipes and processing

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [Core r18](core-r18.md) · **New in r18**; takes over jobs, effect receipts and schedules ([Core r17 §6.3](core-r17.md)), providers ([§5](core-r17.md)), ingestion and extraction ([§6.8](core-r17.md)) and chunks ([§4.7](core-r17.md)) from Core r17

**See also:** [PKF Essentials 0.18](../spec/pkf-essentials-0.18.md) · [Core r18](core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Module SDK 1](module-sdk-1.md) · [Policy 1](policy-1.md) · [Application API 1](application-api-1.md) · [Operations](../spec/pkf-0.18-operations.md) · [Records](../spec/pkf-0.18-records.md) · [Storage](../spec/pkf-0.18-storage.md) · [Conventions](../spec/pkf-0.18-conventions.md)

The **runtime** is the part of Core that does work over time: it runs jobs, calls providers, executes recipes, keeps
derived data, schedules, and recovers after a crash. It never decides what a mutation means (that is
[Operations](../spec/pkf-0.18-operations.md)) or what a publication guarantees (that is
[Storage](../spec/pkf-0.18-storage.md)); it submits plans like any other caller and records what happened outside the
vault so that nothing happens twice and nothing is lost silently.

Five rules carry it:
1. **Every piece of work has an owner, a deadline and a way to be cancelled** (§2).
2. **An effect id is stable across retries and lease changes; a lease term is checked at dispatch and is never part of
   a deduplication key** (§3). This fixes r17 §6.3, which put the term into the provider key and so defeated
   deduplication when a job changed owner.
3. **An external call whose completion cannot be proved is `unknown`, and is never blindly repeated** (§§3, 9).
4. **The original is captured before expensive work; re-extraction never replaces a person's correction** (§6).
5. **Privacy follows derived data, and remote release fails closed when provenance is uncertain** (§8).

Nothing here has run against Core yet; every rule is `staged` unless a row cites a run. Evidence carried from r17:
`proto/sandbox/` test 10 (resumable, deduplicated jobs), the 30-case effect grid of 0.7–r17 (at most one effect per
kill point), the Europe/Budapest schedule tests, and the extraction test in `proto/extract/`.

## 1. Scope

### 1.1 What this document owns

| Topic | Here | Owned elsewhere |
|---|---|---|
| Scopes, executors, queues, cancellation | §2 | Model-checking programme: [Core r18 §17](core-r18.md) |
| Job, effect, attempt and lease identifiers; effect receipts; the deduplication rule; schedules | §3 | The `unknown` outcome and `effect-unknown`, `term-stale`: [Operations §§5, 9](../spec/pkf-0.18-operations.md) |
| Recipes: format, schema, validation, execution | §4 | Workflow records that carry recipes: [Conventions §6](../spec/pkf-0.18-conventions.md) |
| Derivation keys and caching | §5 | Provenance records and the interpretation digest: [Records §§4, 10](../spec/pkf-0.18-records.md) |
| The processing pipeline and media artifacts | §6 | Selector grammar and states: [Records §8](../spec/pkf-0.18-records.md); the `media` convention: [Conventions §5](../spec/pkf-0.18-conventions.md) |
| Search and AI providers | §7 | FTS and vector extension tables: [Storage §10](../spec/pkf-0.18-storage.md) |
| Budgets, cost reservation, privacy propagation | §8 | Egress decisions: [Policy §4](policy-1.md) |
| Failure semantics and recovery of runtime state | §9 | Plan recovery: [Operations §7](../spec/pkf-0.18-operations.md) |

### 1.2 Decisions and what changed from Core r17

Decisions folded in: R214 (structured concurrency), R223 (processing model, recipes, identifiers, derivation keys,
media, search and AI, budgets, privacy), R212 (read modes, used here), R206 (derived extensions keyed by entry, raw
hash, extraction version, chunk and model), R177 (provenance), R213 (effects).

| Change | From r17 | Decision |
|---|---|---|
| **Changed.** The provider deduplication key is the effect id, stable across retries and owners; the lease term is checked at dispatch and, where a provider supports it, sent as a separate condition. r17's key `<job>:<term>:<step>` is retired | §6.3 | R223 |
| **Changed.** Ingestion's six steps become the general pipeline input → capture → identify and register → extract → enrich → index → present, each with its own recovery boundary | §6.8 | R223 |
| **Changed.** Providers gain fingerprints, search providers become separate (exact, full text, vectors, hybrid ranking) and results carry source, revision, ranges and method | §5 | R223 |
| **New.** Structured concurrency: scopes, bounded queues, executors, the short serial publication step | — | R214 |
| **New.** Recipes (`pkf-recipe/1`): bounded DAGs with typed inputs and versioned steps | — | R223 |
| **New.** Derivation keys (`pkf-derivation/1`, defined by Records §4) used for reuse, and caches scoped by authorisation domain | — | R223 |
| **New.** Budgets at operation, job, module, vault and organisation level, with cost reserved before dispatch | — | R223 |
| **New.** Explicit privacy-label propagation through derived data; remote release fails closed | §6.2 (principle only) | R223 |
| **Removed.** A general workflow language, a distributed workflow platform and arbitrary scheduler semantics in PKF | §6.1 ("durable workflow runtime deferred") | R223 |

## 2. Structured concurrency

### 2.1 Scopes

Every unit of work belongs to exactly one **scope**, and every scope has an **owner**, a **deadline** and a
**cancellation route**.

| Scope | Opened by | Owner | Deadline | Children |
|---|---|---|---|---|
| **Request** | A catalog operation arriving on any surface ([Application API §2](application-api-1.md)) | The principal's session | The request's `deadline`, else the surface default (30 s interactive, 10 min for CLI batch) | Reads, a plan, enqueued jobs (which become job scopes and outlive the request) |
| **Job** | `enqueue`, a trigger, a schedule, a recipe step | The holder of the job's lease (§3.5) | The job's budget `wall_ms` | Attempts, module calls, provider calls, sub-steps |
| **Service** | Host start: the coordinator, watchers, the scheduler, the committer | The host process | None; ends at shutdown | Request and job scopes it accepts |

Rules:
- **A child never outlives its parent's deadline** unless it is a job, which has its own deadline and lease; a request
  that enqueues a job returns the job id and does not wait.
- **Cancellation flows down.** Cancelling a scope cancels its children; each child reports `not-started`,
  `cancelled` (stopped before any external dispatch), `completed` (it finished first) or `unknown` (an external
  dispatch happened and completion cannot be proved).
- **Scope termination never discards a committed result.** A receipt is durable before it is acknowledged; a scope
  that ends after a commit and before the acknowledgement leaves the receipt, and `status` returns it.
- **No orphan work.** At service shutdown every job scope is either checkpointed and released (§3.5) or left with a
  lease that expires; nothing runs without an owner.

### 2.2 Executors

| Executor | Runs | Concurrency | Never runs |
|---|---|---|---|
| **Coordinator** (one per active vault) | Request admission, plan building, the choice of what to publish next | One logical task per vault | Parsing, hashing, extraction, module code |
| **Committer** (one per vault) | The short serial publication step ([Storage §4](../spec/pkf-0.18-storage.md), [Operations §7](../spec/pkf-0.18-operations.md)) | Serial | Anything that can block on a provider, a module or a large read |
| **CPU pool** | Parsing, hashing, decoding, indexing, local extraction | One worker per core, bounded queue | Publication |
| **Sandbox pool** | Component calls ([Module SDK §5](module-sdk-1.md)) | `concurrent_jobs` per module; a host ceiling overall | Publication; a component never holds a lock |
| **I/O pool** | Provider calls, object-store transfers, network | Bounded per provider | Publication |

**One short serial step.** Everything before publication (reading inputs, rendering payloads, hashing, staging
objects) runs in parallel and holds no publication lock. The committer takes prepared plans in order and performs only
the recheck-and-publish step. Long work never holds the writer lease: a job that wants to write prepares a plan and
queues it, exactly as a person's request does. Fairness between modules is a per-module commit rate
(`commits_per_minute`, [Module SDK §5.4](module-sdk-1.md)) and round-robin among queued plans of different principals.

### 2.3 Bounded queues

Every queue has a bound and a behaviour when full. Defaults (configurable per host):

| Queue | Bound | When full |
|---|---|---|
| Request admission per vault | 256 | The surface returns its transport's back-pressure (HTTP 429, an MCP error, CLI exit 11 with `deadline-expired` after the deadline); no request is half-admitted and no new diagnostic is needed |
| Committer per vault | 1,024 prepared plans | The submitting scope waits up to its deadline, then `deadline-expired` ([Operations §10](../spec/pkf-0.18-operations.md)) |
| Job queue per vault | 100,000 | `enqueue` is held (`budget-reservation-failed` with `details.dimension: "queue"`) |
| Module event queue | `limits.queue` (1,000) | Pause and `resync` ([Module SDK §4.5](module-sdk-1.md)) |
| Watcher dirty-path queue | Durable, unbounded on disk, 10,000 in memory | Spill to disk; after a gap, full reconciliation |
| Provider dispatch per provider | 32 in flight | Wait; the wait counts against the job's deadline |

### 2.4 Fault injection

Every durability boundary the runtime crosses has a named injection point, used by the kit's crash histories
([Conformance §4](../spec/pkf-0.18-conformance.md)) and by Core's failure tests ([Core r18 §17](core-r18.md)):

| Point | Between |
|---|---|
| `job.enqueued` | Job row written / enqueue acknowledged |
| `lease.acquired` | Lease row written / attempt started |
| `effect.pending` | Pending receipt durable / provider dispatch |
| `effect.dispatched` | Provider dispatch / provider response |
| `effect.recorded` | Provider response / result receipt durable |
| `derivation.staged` | Derived bytes written aside / derivation row committed |
| `checkpoint` | Module checkpoint written / job progress acknowledged |
| `plan.queued` | Plan handed to the committer / committer accepted it |
| `cost.reserved` | Reservation committed / dispatch |
| `cost.reconciled` | Actual cost known / reservation released |

The job, effect and lease state machines (§3) are model-checked before they get a second production implementation
(the hosted worker beside the local runtime), as R214 requires for publication, move, lease and collection.

## 3. Jobs, effects, attempts and leases

### 3.1 Identifiers

| Identifier | Names | Lifetime | Form | Deduplicates |
|---|---|---|---|---|
| **Job id** | One logical processing request | Until its terminal state plus retention | `j_` + 26 lowercase base32 characters (RFC 4648 alphabet, no padding) of 128 random bits; or, for a triggered job, of the first 130 bits of a job key (§3.2) | Duplicate enqueues and duplicate triggers |
| **Effect id** | One intended externally observable action of a job | Across every retry, attempt and lease change of that job | `e_` + 26 base32 characters of SHA-256 over `pkf-effect-id/1` (§3.2) | Provider-side duplicates; the runtime's own replays |
| **Attempt id** | One execution attempt of a job | One lease holding | `a_` + 26 base32 characters of 128 random bits | Nothing: it names evidence |
| **Lease term** | The current authority to execute a job | Until the next holder | Unsigned 64-bit integer, strictly increasing per job | Nothing: it **fences** (§3.5) |

Every identifier is scoped to `(store_id, generation)` of the vault it belongs to ([Storage §2](../spec/pkf-0.18-storage.md));
a restore into a new generation never reuses a job or effect id from the old one as live.

### 3.2 Deterministic ids

Canonical JSON here is the compact canonical JSON of [Files](../spec/pkf-0.18-files.md) Appendix C (keys sorted by
UTF-16 code units, no whitespace, every number in its source spelling); the objects below hold only strings and small
integers. `C(…)` below denotes it.

```
job key    = SHA-256( C({"v": "pkf-job-key/1",
                           "vault": "<store_id>/<generation>",
                           "source": "<module id or recipe id>@<version>",
                           "trigger": "<trigger>",
                           "subject": "<record id, or path when it has none>",
                           "subject_digest": "sha256:…"}) )
effect id  = SHA-256( C({"v": "pkf-effect-id/1",
                           "job": "<job id>",
                           "step": "<recipe step id, or \"\">",
                           "ordinal": <n, the effect's 0-based position within the step>}) )
```

- Two deliveries of the same trigger for the same bytes of the same subject produce the same job id, so the second
  `enqueue` returns the first job (`replayed`).
- The effect id does **not** include the payload. The pending receipt records an **intent digest** (SHA-256 of the
  canonical provider request: operation, destination, payload digest). A retry whose intent digest differs from the
  recorded one is refused with `effect-intent-changed` and the job is held: the same effect id must never carry two
  different actions.

### 3.3 Job states

```
queued ──lease──▶ running ──checkpoint──▶ running ─┬─▶ succeeded
   ▲                 │                             ├─▶ failed        (a refusal or failure, recorded)
   │                 │ lease lost / expired        ├─▶ cancelled     (no external dispatch, or all dispatched effects resolved)
   └──── resume ◀────┘                             └─▶ unknown       (an effect whose completion cannot be proved)
```

| State | Durable record | Next |
|---|---|---|
| `queued` | Job row: id, source, inputs (refs and digests), recipe step, budget reservation id, requester, deadline | `running` when a holder takes the lease |
| `running` | Lease row (§3.5), attempt id, last checkpoint | Terminal, or `queued` again when the lease is lost |
| `succeeded` | Outputs: derivation keys, plan receipts, effect receipts | — |
| `failed` | The refusal or failure and its diagnostics | — (a new job may be enqueued) |
| `cancelled` | Who cancelled, at which checkpoint, the effects already resolved | — |
| `unknown` | The effects in `unknown` and the evidence | Reconciled by the runtime (§9.2) or a person, then terminal |

A job is **resumable**: progress lives in module state or the job row; a new attempt starts from the last checkpoint.
Evidence (prototype test 10): a 1,000-item job checkpointing every 50 items, killed at item 424 by its budget, resumed
at 400; the 24 re-staged writes deduplicated by key; 1,000 distinct records. Replaying from scratch under the same key
deduplicated 1,000 of 1,000.

### 3.4 Effects and their receipts

Every call that can have an effect beyond computing in memory (a provider call with data, a remote model, an
external mutation, an object upload outside the vault's store) goes through the **effect gateway**:

```
intended ─▶ pending (receipt durable) ─▶ dispatched ─▶ confirmed
                                              │      ├─▶ failed      (the provider says it did not happen)
                                              │      └─▶ unknown     (timeout, crash, lost response)
                                              └─▶ refused (term stale, authority revoked, egress withheld, budget)
```

1. **Before dispatch**, under the job's lease, the gateway writes a durable **pending receipt**: effect id, attempt
   id, lease term, intent digest, destination, budget reservation id. It then checks, in this order: the lease term is
   current (`term-stale` otherwise, [Operations §9](../spec/pkf-0.18-operations.md)); the grant and authority are
   current (`authority-revoked`); the egress policy allows the data's labels to reach this destination
   ([Policy §4](policy-1.md)); the budget reservation covers the call (§8).
2. **Dispatch** carries the effect id as the provider's deduplication key when the provider has one. Where the provider
   supports conditional requests, the lease term goes into the **condition**, never into the key.
3. **After** the response, the result receipt: outcome, provider request id, actual cost, output digest.
4. A crash or timeout between 1 and 3 leaves the effect `unknown`. A provider timeout is `unknown`, not failed.

**The fixed deduplication rule.** For any external effect:
- the deduplication key presented to the provider is the effect id, and nothing else varies it;
- the lease term is checked by the gateway immediately before dispatch, under the lease, and sent to the provider
  only as a separate condition where one exists;
- a new owner of a job after a lease change dispatches a pending effect **with the same effect id**, so a provider
  with deduplication collapses the two; a provider without deduplication gets no second call (§3.6).

The term in the key was wrong because a lease change made the key different and the provider saw two distinct
requests, which is exactly the duplicate the key was meant to prevent.

Evidence: in 0.7 a call that succeeded just before the worker died was made again; with pending receipts, a kill at
any point of the 30-case grid gave at most one effect (carried from r17 §6.3; re-run under the effect-id rule is an M5
exit test).

### 3.5 Leases

A job's lease is a durable row in the runtime's state (device state or the service database, never the vault):
`(job id, term, holder, attempt id, expires_at)`.
- **Acquire** creates the row with `term = previous + 1` by compare-and-swap; the holder starts an attempt.
- **Renew** extends `expires_at` (default lease 60 s, renewed every 20 s) by compare-and-swap on the same term.
- **Release** at checkpoint or completion clears the holder; the job returns to `queued` or terminal.
- **Expiry** lets another holder acquire with a higher term. The old holder learns it lost the lease at its next
  renew or dispatch check, stops, and leaves its pending receipts for the new holder.
- **Every effect and every plan the job submits carries its term**; the effect gateway and the committer refuse a
  stale term with `term-stale` at the point of effect ([Operations §7](../spec/pkf-0.18-operations.md)).

A worker on another machine whose lease expired (a disconnected laptop that still thinks it runs the morning job)
cannot write through the node's store, and its carried writes arrive as outside edits made under a stale term
([Replication §4](../spec/pkf-0.18-replication.md)).

### 3.6 What may be retried

| Step | On failure or crash | Rule |
|---|---|---|
| Pure, deterministic computation (parse, hash, decode, local deterministic module call) | Retry | Same inputs give the same output; nothing escaped |
| Staged write (a plan) | Resume | By the plan's durable journal and its request and step ids ([Operations §7](../spec/pkf-0.18-operations.md)); a replay returns the recorded receipt |
| External call to a provider with a verified deduplication protocol | Retry with the same effect id, within the provider's documented deduplication window | The provider collapses duplicates; outside the window the effect is `unknown` |
| External call without one, completion unknown | `unknown`; never repeated by the runtime | Reconciled by querying the provider by effect id where it can be asked (§9.2), else a person decides (`effect-retry-unsafe`) |
| Non-deterministic local computation (a local model) | Retry is a new computation | Its output gets a new digest and a new run record; a previously recorded output is not replaced (§5.4) |
| Agent loop | Not retried as a whole | Agent loops are separate budgeted activities; their writes are plans in a run ([Operations §7](../spec/pkf-0.18-operations.md)) |

A provider "verified" for deduplication is one whose provider record states a deduplication window and whose
behaviour was qualified with the duplicate-delivery fixture of the kit; a claim in documentation alone is not enough.

### 3.7 Cancellation

`cancel` ([Application API §2](application-api-1.md)) on a job:
- before any dispatch: the job ends `cancelled`, the reservation is released;
- after a dispatch whose effect is `confirmed` or `failed`: the job ends `cancelled` and the receipt lists those
  effects;
- with any effect `unknown`: the job ends `unknown` until reconciled; cancelling never turns an unknown effect into a
  known one;
- a module call in progress is interrupted by the outer timeout path ([Module SDK §5.4](module-sdk-1.md)); explicit
  cancellation of a running component call is `staged` (untested in the prototype).

### 3.8 Schedules

A schedule is a job source: `(recipe or module, cron-like slots, time zone, missed-run rule)`.
- It **names a time zone** (IANA name). A daily slot that does not exist on the spring daylight-saving change runs at
  the next valid local time; a slot that occurs twice in autumn runs once, at its first occurrence. An hourly schedule
  has 23 or 25 slots on change days. Tested for Europe/Budapest (carried from r17).
- **Missed runs** (the host was asleep or down) are `collapse` (one run for all missed slots) or `skip`, as the
  schedule declares; default `collapse`.
- A scheduled job's id is the job key of §3.2 with `trigger: "schedule:<slot instant in UTC>"`, so a scheduler that
  restarts and re-evaluates a slot does not run it twice.

An illustrative node timetable (times set per vault):

| Job | When | Modules | Writes |
|---|---|---|---|
| Morning start | 07:00 daily | schedule, action, journal | The node's own log line; the due list; a proposal to today's entry |
| Connectors | hourly | connectors | New source records |
| Extraction queue | continuous, budgeted | media, extractors | Derived text and transcripts |
| Enrich and embed | after extraction | ai-assist, semantic-search | Proposed summaries and keywords; vectors (rebuildable) |
| Index check | nightly | kernel index | Device state only (incremental equals full rebuild) |
| Knowledge freshness | nightly | knowledge | Stale and orphan proposals |
| Evening close | 21:00 daily | schedule, journal | The node's own log line; a proposal to today's entry |
| Backup | nightly, verified | backup | A verified backup ([Transfer §6](../spec/pkf-0.18-transfer.md)) |
| Weekly review | Sunday 18:00 | schedule, action, knowledge | A summary, as a proposal |

## 4. Recipes

### 4.1 What a recipe is

A **recipe** is a portable declaration of a bounded processing graph: named, typed inputs and a list of versioned
steps, each of which names an **interface** ([Module SDK §6](module-sdk-1.md)) rather than a module. The runtime binds
each step to an authorised implementation when it runs. A recipe is data (a declarative contribution): it can be
inspected, diffed, carried in a pack or a module package, and kept in a vault as an attachment of a `workflow` record
([Conventions §6](../spec/pkf-0.18-conventions.md)). It never contains code and **grants nothing**: a recipe that asks
for an embedding step cannot give a hosted model access to anything.

Recipes are directed acyclic graphs with bounded fan-out and explicit joins. Agent loops are not recipes: they are
separate activities with their own budgets, whose writes are plans. PKF has no general workflow language, no
distributed workflow platform and no arbitrary scheduler semantics.

### 4.2 Format: `pkf-recipe/1`

A recipe is a JSON document (RFC 8259, UTF-8) named `<id>.recipe.json`.

| Member | Required | Meaning |
|---|---|---|
| `recipe` | yes | `1` |
| `id` | yes | Reverse-DNS id |
| `version` | yes | Positive integer; any change to steps, params or budgets is a new version |
| `title` | no | For people |
| `inputs` | yes | 1–16 named inputs; each may constrain `representation`, `media_types`, `contract`; `many: true` for a set |
| `steps` | yes | 1–64 steps, in an order where each step reads only inputs and **earlier** steps |
| `steps[].id` | yes | Unique among inputs and steps |
| `steps[].use` | yes | An interface id with major version (`org.plainkeep.iface.document-extract@1`) |
| `steps[].input` | yes | 1–16 names of inputs or earlier steps; several names are an explicit **join** |
| `steps[].output` | yes | `derivation` (a derived artifact), `proposal` (staged changes as a proposal), `change` (staged changes, applied only within an `apply` grant), `index` (an index projection), `diagnostic` |
| `steps[].params` | no | Parameters, validated against the interface's params schema |
| `steps[].optional` | no | A failed or unbound optional step does not fail the recipe; dependants see it absent |
| `steps[].when` | no | Run only for inputs with these media types or this representation |
| `steps[].for_each` | no | Fan out over one input or step that yields many items: `{over, max}`, `max` ≤ 1,000 |
| `steps[].reuse` | no | `key` (default: reuse a derivation with the same key, §5) or `never` (always compute; for non-deterministic steps whose fresh output is the point) |
| `steps[].budget`, `budget` | no | Step and recipe budgets (§8) |

### 4.3 Schema and validation

The schema is in the kit as `schemas/recipe-1.json`. It was checked with `jsonschema` 4.26 against the example of §4.4.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:org.plainkeep:schema:recipe:1",
  "title": "plainkeep recipe, version 1 (pkf-recipe/1)",
  "type": "object",
  "required": ["recipe", "id", "version", "inputs", "steps"],
  "additionalProperties": false,
  "properties": {
    "recipe": {"const": 1},
    "id": {"type": "string", "pattern": "^[a-z][a-z0-9-]*(\\.[a-z0-9][a-z0-9-]*){2,}$", "maxLength": 200},
    "version": {"type": "integer", "minimum": 1},
    "title": {"type": "string", "maxLength": 200},
    "inputs": {
      "type": "object", "minProperties": 1, "maxProperties": 16,
      "propertyNames": {"pattern": "^[a-z][a-z0-9-]{0,39}$"},
      "additionalProperties": {
        "type": "object", "additionalProperties": false,
        "properties": {
          "representation": {"enum": ["document", "asset-record", "bundle", "dataset", "dataset-row"]},
          "media_types": {"type": "array", "uniqueItems": true, "items": {"type": "string"}},
          "contract": {"type": "string", "pattern": "^[a-z][a-z0-9-]*(\\.[a-z0-9][a-z0-9-]*){2,}@[1-9][0-9]*$"},
          "many": {"type": "boolean", "default": false}
        }
      }
    },
    "steps": {
      "type": "array", "minItems": 1, "maxItems": 64,
      "items": {
        "type": "object", "required": ["id", "use", "input", "output"], "additionalProperties": false,
        "properties": {
          "id": {"type": "string", "pattern": "^[a-z][a-z0-9-]{0,39}$"},
          "use": {"type": "string", "pattern": "^[a-z][a-z0-9-]*(\\.[a-z0-9][a-z0-9-]*){2,}@[1-9][0-9]*$"},
          "input": {"type": "array", "minItems": 1, "maxItems": 16, "uniqueItems": true, "items": {"type": "string", "pattern": "^[a-z][a-z0-9-]{0,39}$"}},
          "output": {"enum": ["derivation", "proposal", "change", "index", "diagnostic"]},
          "params": {"type": "object"},
          "optional": {"type": "boolean", "default": false},
          "when": {
            "type": "object", "additionalProperties": false, "minProperties": 1,
            "properties": {"media_types": {"type": "array", "minItems": 1, "items": {"type": "string"}}, "representation": {"enum": ["document", "asset-record", "bundle", "dataset", "dataset-row"]}}
          },
          "for_each": {
            "type": "object", "required": ["over", "max"], "additionalProperties": false,
            "properties": {"over": {"type": "string", "pattern": "^[a-z][a-z0-9-]{0,39}$"}, "max": {"type": "integer", "minimum": 1, "maximum": 1000}}
          },
          "reuse": {"enum": ["key", "never"], "default": "key"},
          "budget": {"$ref": "#/$defs/budget"}
        }
      }
    },
    "budget": {"$ref": "#/$defs/budget"}
  },
  "$defs": {
    "budget": {
      "type": "object", "additionalProperties": false,
      "properties": {
        "wall_ms": {"type": "integer", "minimum": 1},
        "provider_calls": {"type": "integer", "minimum": 0},
        "tokens": {"type": "integer", "minimum": 0},
        "media_seconds": {"type": "integer", "minimum": 0},
        "input_bytes": {"type": "integer", "minimum": 0},
        "output_bytes": {"type": "integer", "minimum": 0},
        "cost": {"type": "string", "pattern": "^(0|[1-9][0-9]*)(\\.[0-9]{1,6})? [A-Z]{3}$"}
      }
    }
  }
}
```

Checks beyond the schema, each refused with `recipe-invalid` and `details.rule`:
1. Step ids are unique among themselves and distinct from input names.
2. Every name in a step's `input` is a recipe input or an **earlier** step. This makes every valid recipe acyclic by
   construction; there is no separate cycle check. (A checker for rules 1–3 refused a recipe whose first step read the
   last, and one with a duplicate step id.)
3. `for_each.over` is one of the step's inputs and yields many items.
4. Each step's params validate against its interface's params schema; each step's input types are accepted by its
   interface (a `document-extract@1` step takes an asset-record or bytes, not a `proposal`).
5. A `change` output requires that the recipe run under an `apply` grant for the target scope; otherwise it is run as
   `proposal`, and the preview says so.
6. Fan-out product: the largest number of step executions a single recipe run can cause (inputs × `for_each.max`
   along every path) is at most 10,000.

### 4.4 Example

```json
{
  "recipe": 1,
  "id": "org.example.research-ingest",
  "version": 1,
  "title": "Research PDF: text, summary proposal, search and optional embeddings",
  "inputs": {"original": {"representation": "asset-record", "media_types": ["application/pdf"], "contract": "org.plainkeep.contract.asset@1"}},
  "steps": [
    {"id": "text", "use": "org.plainkeep.iface.document-extract@1", "input": ["original"], "output": "derivation"},
    {"id": "pages", "use": "org.plainkeep.iface.ocr@1", "input": ["original"], "output": "derivation", "optional": true,
     "when": {"media_types": ["application/pdf"]}, "for_each": {"over": "original", "max": 500}, "params": {"only_if_text_layer_below_chars": 40, "languages": ["eng", "hun"]}},
    {"id": "summary", "use": "org.plainkeep.iface.text-summarize@1", "input": ["text", "pages"], "output": "proposal",
     "reuse": "never", "params": {"max_words": 150}, "budget": {"tokens": 20000, "provider_calls": 4, "cost": "0.05 EUR"}},
    {"id": "search", "use": "org.plainkeep.iface.search-index@1", "input": ["text", "pages"], "output": "index"},
    {"id": "embedding", "use": "org.plainkeep.iface.embedding-generate@1", "input": ["text", "pages"], "output": "index", "optional": true}
  ],
  "budget": {"wall_ms": 600000, "provider_calls": 520, "cost": "0.20 EUR"}
}
```

`pages` fans out over the PDF's pages (one OCR job per page whose text layer has fewer than 40 characters, the r17
rule); `summary` joins `text` and `pages` and is a proposal, never an edit; `embedding` is optional, so a vault whose
person has not bound an embedding provider still completes the recipe.

### 4.5 Binding and running

1. **Bind.** For each step, resolve `use` to an active implementation by [Module SDK §6.2](module-sdk-1.md). An
   unbound required step is `recipe-step-unbound` and the run is held; an unbound optional step is skipped and
   reported.
2. **Authorise.** Check that the requester's authority and each bound module's grant cover the inputs, and that the
   egress policy allows every remote provider the bound modules hold to receive what they would read
   ([Policy §4](policy-1.md)). A recipe never widens a grant.
3. **Reserve** the recipe budget (§8).
4. **Run** steps in list order as their inputs complete; independent steps run in parallel. Each step execution is a
   job (§3) whose key includes the recipe id, version and step id; each `for_each` item is its own job.
5. **Reuse.** A step with `reuse: key` whose derivation key (§5) matches an existing derivation in the same
   authorisation domain takes that derivation instead of running (`derivation-reused`).
6. **Outcome.** The run's outcome is the Operations aggregation over its steps' outcomes
   ([Operations §5](../spec/pkf-0.18-operations.md)), with optional steps' failures reported, not aggregated.

## 5. Derivations and caching

### 5.1 The derivation key

A **derivation key** identifies a reusable computation. Its members, encoding and worked example (`pkf-derivation/1`)
are [Records · The derivation key](../spec/pkf-0.18-records.md)'s; the interpretation digest (`pkf-interp/1`) is [Records · The interpretation digest](../spec/pkf-0.18-records.md)'s. Retries,
attempts and lease terms are never part of it. This section owns what surrounds the key:

- **When it is computed.** Before a step runs: the runtime computes the key from the step's bound implementation, its
  parameters with defaults filled in from the interface's params schema, and the digests of the inputs as read through the job's handles. A module never supplies its own key
  ([Module SDK §5](module-sdk-1.md)). For a direct `derive` or module call outside a recipe the recipe member is null.
- **What it decides.** A step with `reuse: key` whose key matches an existing derivation in the same domain takes it
  instead of running (`derivation-reused`, §4.5); a step with `reuse: never` runs and records a new candidate (§5.4).
- **The provider fingerprint** that enters it is §7.1's.
- **The domain** that enters it is §5.2's.

Any change to an input's bytes, a selector, the module build, the recipe step, a parameter, the provider's model or
configuration, or the way the inputs were interpreted gives a new key. Nothing about time or the attempt enters it.

### 5.2 Caches are scoped by authorisation domain

The key's `domain` member makes it unshareable across boundaries:
- The default domain is `vault:<vault id>` (the manifest's `id`, [Files §4](../spec/pkf-0.18-files.md), so reuse survives
  a move between stores), or the hosted service's domain id for one tenant's vault: one vault in
  one deployment. Identical source bytes in two vaults, two tenants or two organisations never share a derivation, because knowing that a computation ran over
  certain bytes is itself information.
- Within a vault, a derivation inherits the privacy labels of its inputs (§8.3). A principal sees a derivation only if
  it may read every input it was derived from; knowing a derivation key or output digest grants nothing
  ([Policy §3](policy-1.md)).
- A deployment MAY declare a **shared domain** for inputs that are public by construction (an installed public pack's
  example files, a published dataset); the declaration names the domain and the rule that admits inputs to it, and is
  audited.

### 5.3 Where derived artifacts live

| Kind | Class ([Module SDK §7](module-sdk-1.md)) | Stored | Survives take-out |
|---|---|---|---|
| A derived artifact nobody accepted (a transcript candidate, a palette, a thumbnail, a vector) | `rebuildable` | The runtime's derivation store, by key; bytes in the content store under their digest | No |
| A derived artifact a person or a scoped grant accepted into a record | `portable-data` | The vault, through a checked plan, with concise provenance beside it and a larger provenance artifact where needed ([Records §10](../spec/pkf-0.18-records.md)) | Yes |
| Index projections (full text, vectors, facets) | `rebuildable` | Derived extensions keyed by entry, raw hash, extraction version, chunk and model ([Storage §10](../spec/pkf-0.18-storage.md)) | No |

A derivation row records: key, output digest, size, media type, the producing job and attempt, the effect receipts it
used, time, and review state (`candidate`, `accepted`, `superseded`). Provenance written into the vault follows W3C
PROV's entity, activity and agent ([Records §10](../spec/pkf-0.18-records.md)); it never contains private paths or
credentials.

### 5.4 Non-deterministic computation

A matching key identifies a computation that *can* be reused, not a value that *must* recur. For a non-deterministic
step (a language model, a sampled transcription), the recorded output digest and the run that produced it are the
evidence; a cache hit returns that recorded output with its run, never a regenerated one under the old record. A step
with `reuse: never` always computes; its new output is a new candidate beside the old, never a replacement of an
accepted one.

### 5.5 Invalidation

Derivations are never edited. When an input changes, its new bytes give a new key and the step runs again (if a
trigger or recipe says so); the old derivation stays until collection ([Storage §6](../spec/pkf-0.18-storage.md)).
When the interpretation digest changes (a codec or resolver upgrade), derivations keyed by the old digest are
re-derived lazily on first use, or eagerly by `rebuild`. Accepted outputs in the vault are never touched by
invalidation: they are the person's data now.

## 6. Media processing

### 6.1 The pipeline

Everything a person saves takes the same stages; only the extractor changes. Each stage has its own recovery boundary,
so a failure later never loses what an earlier stage secured.

```
Input ─▶ Capture original ─▶ Identify and register ─▶ Extract ─▶ Enrich ─▶ Index ─▶ Present
              │                                                                         │
              └──────────────────────── immutable evidence ◀────────────────────────────┘
```

| Stage | Does | Recovery boundary | Who |
|---|---|---|---|
| **Input** | Browser extension, share sheet, Shortcut, connector, CLI, editor, drag into an app, email (later) | The capture request's id: a second delivery returns the first result | `capture` importer, connectors |
| **Capture original** | Writes the exact original bytes (photo, PDF, recording, HTML snapshot) before any expensive work | The original's raw digest; the bytes are durable before the request is acknowledged | Kernel, through a plan |
| **Identify and register** | Creates or finds the source record; its id is derived from the external id so a second clip, a rerun or two offline devices make one record ([Records §4](../spec/pkf-0.18-records.md)); an asset record is materialised only when R159 says so ([Records §5](../spec/pkf-0.18-records.md)) | The plan's receipt | Kernel |
| **Extract** | Text, segments and metadata per medium (§6.2) | Each extraction is a job with a derivation key; a failed OCR job leaves the original and the record intact | Extractors |
| **Enrich** | Summaries, entities, labels, links; as proposals | Each enrichment is a job; outputs are proposals, never edits | Processors, `ai-assist` |
| **Index** | Full text, vectors, facets, thumbnails | Rebuildable; incremental equals full ([Storage §7](../spec/pkf-0.18-storage.md)) | Index processors |
| **Present** | Views, review queue, workflows | Nothing durable beyond reviewed changes | Views, the attention queue |

A later model upgrade never forces the original to be recaptured: it re-runs Extract and later stages from the kept
original.

### 6.2 Derived artifacts per medium

| Input | Derived artifacts | Default extractor (measured, `proto/extract/`) | Fallback |
|---|---|---|---|
| Image | Dimensions, preview, orientation, palette, OCR, perceptual similarity | Apple Vision: 0.2 s and 67 MB per page; CER 0.000 on clean text and phone photos | tesseract `eng+hun` (Vision has no Hungarian). Vision splits receipt columns, so line boxes decide the layout |
| PDF | Text layer, page images, OCR, sections, tables, annotations | The text layer, when a page has 40 or more characters | OCR per page |
| Voice | Transcript, language, timestamps, speaker segments | whisper.cpp large-v3-turbo: WER 0.006 English, 0.17 Hungarian, real-time factor 0.1–0.2 | Apple on-device speech for fast English (WER 0.006, RTF 0.017); no Hungarian |
| Video | Technical metadata, keyframes, captions, audio transcript, time anchors | Platform captions when present, captured as originals | Audio through speech to text, with line anchors (`^t0072`) |
| Web page | Original snapshot, readable article, metadata, highlights, canonical URL evidence | readability | The raw HTML kept as the original |
| Design file | Preview, dimensions, format-specific parts | Format part readers (tldraw, Excalidraw JSON, Canvas JSON) | Preview only |
| Vision language model (qwen3-vl:4b) | — | Opt-in provider only | 7 s and 5 GB per page in the test, and it silently dropped every price on a receipt |

On a phone, capture keeps the original and extracts on the device only in languages the platform supports; the node or
a desktop extracts the rest after the record arrives.

### 6.3 Selectors and re-anchoring

Selectors (Markdown sections, text quotes with context, text positions, PDF pages and regions, image rectangles, media
time ranges, dataset rows) follow W3C Web Annotation's selector model, whose selector types include
`TextQuoteSelector`, `TextPositionSelector`, `FragmentSelector`, `DataPositionSelector`, `SvgSelector` and
`RangeSelector` ([Web Annotation Data Model](https://www.w3.org/TR/annotation-model/)). Their grammar, the revision
evidence each carries and the states **current, moved, changed, ambiguous, unavailable** are defined in
[Records §8](../spec/pkf-0.18-records.md).

The runtime's part: when a record a selector points into gets a new revision, a **re-anchoring job** (keyed by the
selector's owner and the new raw digest) evaluates the selector against the new bytes by Records' rules and records
the new state. A selector that became `changed` or `ambiguous` raises a review item; a citation whose selector moved
is updated only through a plan, never silently.

### 6.4 Corrections are never replaced

Re-extraction never replaces a person's correction ([Conventions §5](../spec/pkf-0.18-conventions.md)):
- An extracted transcript the person edited is authored content with a derivation relationship to the original; it
  is `portable-data`.
- A new extraction of the same original (a better model) is another candidate: a new derivation beside the edited
  text (for example `## Transcript (whisper)`), never written over it. The runtime reports `correction-preserved`.
- A citation into the edited transcript keeps pointing at the edited text; a citation into a superseded candidate is
  re-anchored (§6.3) or flagged.

### 6.5 The complete example (acceptance test for M5)

1. A person saves a PDF from a phone. The node records the original and a source record.
2. Text extraction runs locally (`document-extract@1`).
3. A searchable projection becomes available (`search-index@1`).
4. A model proposes a summary and three topic links (`text-summarize@1`, proposals).
5. The person accepts two links and edits the summary.
6. An agent cites a page in the project wiki (a page selector into the source).
7. A new extractor later changes the transcript (a new candidate derivation).
8. The engine flags the affected citation (re-anchoring) and preserves the person's edited summary
   (`correction-preserved`).
9. The owner takes the vault back to a folder ([Transfer §3](../spec/pkf-0.18-transfer.md)).
10. The PDF, the source record, the edited summary, the citations and the meaningful provenance remain usable without
    the processing service; rebuildable derivations are absent and nothing references them as required.

Then the vault moves to the other storage form and the same steps run again (carried from r17 §6.8).

## 7. Search and AI providers

### 7.1 Providers

A **provider** is a configured service a module or the runtime calls through a handle. Providers know nothing about
vaults.

| Kind | Interface (sketch) | Examples |
|---|---|---|
| `embedding` | `embed(texts or images) → vectors`, `dimensions`, `model` | fastembed, Ollama, hosted APIs |
| `language-model` | `complete(messages, json_schema?) → output`, `model` | Ollama, LM Studio, hosted APIs |
| `extractor` | `extract(bytes, media_type) → text, segments, metadata` | OCR, speech to text, PDF text, readability, media probe |
| `search` | `index(entries)`, `query(text, filter) → hits` | SQLite FTS5, PostgreSQL full-text search, a vector index, a reranker |
| `remote` | `exchange`, `put`, `ack` against an external account | An X API, IMAP, a calendar (connectors) |
| `format` | `import(source) → records and files`, `export(records and files) → target` | Notion, Craft and Anytype exports, OKF, JSONL |

A bucket, a database and a replication carrier are not providers: they are storage and replication adapters
([Storage adapters](storage-adapters-1.md), [Replication §8](../spec/pkf-0.18-replication.md)).

Rules (carried from r17 §5):
- Providers are configured per device, or per organisation in a hosted service, **never in the vault**.
- Credentials are references (an environment variable name, `op://…`), resolved only by the host at dispatch
  ([Policy §3](policy-1.md)).
- Every result carries the provider's **fingerprint**: `sha256:` and the hex SHA-256 of the canonical JSON (§3.2) of
  `{"id", "locality": "local"|"remote", "endpoint_class", "model", "model_version" (or the weights digest),
  "config_digest"}`. The fingerprint enters derivation keys
  (§5.1) and grants' pins ([Policy §3](policy-1.md)).
- A provider that fails fails the calling job's step, never the kernel.
- Every provider effect is fenced and receipted (§3.4).
- Data leaves the device only through a grant checked at dispatch and the egress policy ([Policy §4](policy-1.md)).

### 7.2 Search is several providers

| Provider | Answers | Index | Status |
|---|---|---|---|
| Exact and structured | Query level 1 ([Query §3](../spec/pkf-0.18-query.md)) | The decoded index | Core (M2) |
| Full text | Ranked text matches, part text included | SQLite FTS5 locally; PostgreSQL full-text search hosted (comparison `staged` until M7) | `full-text-search` (M2) |
| Vectors | Nearest neighbours over chunk embeddings | A vector extension keyed by entry, raw hash, extraction version, chunk and model | `semantic-search` (M5) |
| Hybrid ranking and reranking | A fused ranking over the above | None of its own | Optional (M5) |

Every search result carries: the record ref and its revision (raw digest), the matched ranges (selectors), the
retrieval method (`exact`, `full-text`, `vector`, `hybrid`), the score as the method defines it, and enough evidence to
explain the result (`explain`, [Application API §2](application-api-1.md)). **Authorisation applies before hits,
snippets, counts or related objects** ([Policy §3](policy-1.md)): a hit the caller may not see is not counted.

**Chunks** serve search and agent context: one chunk per section plus the text before the first heading; keyed by
record ref, raw digest and sequence; UTF-8 byte offsets into the canonical body; the section's selector; a token
estimate. Measured at 100,000 records (r17, Python, upper bounds): 321,597 chunks in 16–42 s.

### 7.3 What is processed, and who decides

- **Nothing embeds the whole vault by default.** Embedding, transcription and remote enrichment run only over scopes a
  person chose, with the provider, cost, retention and reprocessing policy the person set.
- An AI output used to change durable information is a proposal or a plan, subject to the same review and permission
  rules as any write ([Operations §6](../spec/pkf-0.18-operations.md)).
- Re-processing after a model change is a recipe run over a chosen scope, budgeted, never automatic across the vault.

## 8. Budgets, cost and privacy

### 8.1 Budget dimensions and levels

| Dimension | Unit |
|---|---|
| Input bytes, output bytes | bytes |
| CPU time, elapsed time | ms |
| Provider calls | count |
| Tokens; media duration | count; seconds |
| Cost, estimated and actual | exact decimal with an ISO 4217 code (`"0.20 EUR"`) |
| Concurrency | jobs in flight |

Budgets exist at five levels; a dispatch must fit **every** level that applies:

| Level | Set by | Example |
|---|---|---|
| Operation | The request (`budget` member) | One `derive` call: 4 provider calls, 20,000 tokens |
| Job | The recipe step or the enqueuer | One OCR page: 30 s, 1 call |
| Module | The grant ([Policy §3](policy-1.md)) | `ai-assist`: 2,000 calls a day, 5 EUR a month |
| Vault | The owner's settings | 20 EUR a month across all remote providers |
| Organisation | The hosted service's policy | Per-tenant monthly ceiling |

### 8.2 Reservation

Cost and quota are **reserved before dispatch**, never checked after:
1. **Estimate** the call's cost from the provider record (price per token, per page, per second) and the input size.
2. **Reserve** atomically against every applicable level's remaining budget, in one transaction of the runtime's
   ledger; a reservation that does not fit any level is refused (`budget-exhausted`), or held when the level renews
   on a schedule (`budget-reservation-failed`).
3. **Dispatch** (§3.4); the pending receipt names the reservation.
4. **Reconcile** with the actual cost the provider reports; release the difference, or charge the overrun to the
   levels (an overrun beyond 10 % of the estimate is reported).
5. **Uncertain bills**: when the effect is `unknown` or the provider does not report a cost, the reservation stays
   held as `unreconciled` (`cost-unreconciled`) until reconciliation or a person settles it; it is never released as
   if nothing was spent.

### 8.3 Privacy follows derived data

A summary, a vector, a thumbnail, a progress message, a log line or a citation can disclose its source. So every
artifact the runtime produces carries the **privacy labels** of everything it was derived from:

- **Labels.** The egress policy ([Policy §4](policy-1.md)) evaluates each record to a label set (for example
  `{withheld: [area:health]}` or `{}`). Labels are computed by the policy and never written in the vault: PKF has no
  privacy markers.
- **Propagation.** The labels of a derivation, a job output, a progress note, a log line, a search hit, an index chunk
  and a cache entry are the **union** of the labels of every input read through the job's handles. A module instance's
  outputs carry the union of everything that instance read in the job (the runtime cannot see inside the module, so it
  assumes every output depends on every input of the call).
- **Provenance uncertain → withheld.** An artifact whose inputs the runtime cannot enumerate (a derivation from before
  labels were recorded, an imported cache, a module call whose read set was lost in a crash) has label `unknown`.
- **Release.** Releasing data to a destination (a remote provider, an MCP client registered as remote, an export to a
  shared place, a publication) requires that every label permits that destination. `unknown` permits no remote
  destination: **remote release fails closed** (`egress-provenance-unknown`, [Policy §4](policy-1.md)).
- **Local processing stays possible.** A withheld or unknown-labelled input can still be processed by local providers
  and local module instances; only release is blocked.
- **Logs.** Machine logs are device-local JSONL with rotation; private text is withheld when a line is written, not
  when it is read (in the r17 test, 0 of 112 private texts reached disk).

## 9. Failure semantics and recovery

### 9.1 Kinds of failure

| Kind | Meaning | Outcome ([Operations §5](../spec/pkf-0.18-operations.md)) | Runtime action |
|---|---|---|---|
| Refusal | A rule was broken (no authority, egress withheld, budget exhausted, invalid recipe) | `refused` | Record; no retry |
| Failure | Something broke and it is known nothing happened (a provider returned an error before acting, a module trapped) | `refused` with the failure's code, or the step `failed` | Retry only if §3.6 allows |
| Contested | A precondition failed on evidence of another change | `contested` | Re-read and re-plan as a new request, if the job is designed to |
| Held | Waiting for a condition (an unbound step, a choice, a renewed budget) | `held` | Wait; re-decide when the condition clears |
| Partial | Some steps done, some not | `partial` | Persist per-step outcomes; resume held ones |
| Unknown | It cannot be established whether an effect happened | `unknown` | Reconcile (§9.2); never repeat blindly |

These are never mixed: a refusal is never reported as a failure, an unknown never as either.

### 9.2 Recovery at start

When a runtime starts (or a worker takes over a vault), it recovers in this order, idempotently:
1. **Leases.** Expired leases are released; their jobs return to `queued` with their last checkpoint.
2. **Pending effects.** For each pending receipt without a result: if the provider supports lookup by effect id, ask
   and record `confirmed` or `failed`; if it has a verified deduplication window still open, redispatch with the same
   effect id; otherwise mark `unknown`, hold the job and raise a review item (`effect-retry-unsafe`).
3. **Staged writes.** Plans the runtime queued are recovered by Operations' plan recovery
   ([Operations §7](../spec/pkf-0.18-operations.md)); the runtime reads their receipts and advances its jobs.
4. **Derivations.** Derived bytes written aside without a committed derivation row are verified against their digest
   and either committed (if the job's receipt says it finished) or discarded.
5. **Reservations.** Reservations whose job is terminal are reconciled or released; those of `unknown` jobs stay held.
6. **Schedules.** Missed slots are evaluated by their missed-run rule (§3.8); deterministic job ids prevent doubles.

Unreadable runtime files are evidence, never fatal: torn checkpoints or receipts are kept and reported, and only the
runtime's own temporaries are removed.

### 9.3 Provider outages

A provider that fails repeatedly (5 failures in 60 s, configurable) is marked unavailable for a back-off period
(`provider-unavailable`); jobs that need it are held, not failed, and resume when it returns. There is no fallback to
another provider unless a person bound one explicitly ([Module SDK §6.2](module-sdk-1.md)); in particular, never from a
local provider to a remote one.

### 9.4 Diagnostics this document owns

Codes of other parts the runtime uses keep their owners: `effect-unknown`, `term-stale`, `authority-revoked`,
`deadline-expired`, `replayed` (Operations); `egress-withheld`, `egress-provenance-unknown` (Policy 1).

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `job-lease-lost` | warning | hold | The job's holder lost its lease; the job returns to the queue at its last checkpoint |
| `job-cancelled` | info | report | A job was cancelled; `details` lists effects that had already resolved |
| `effect-intent-changed` | error | refuse | A retry of an effect id carried a different intent digest than the pending receipt (§3.2) |
| `effect-retry-unsafe` | warning | hold | An effect's completion is unknown and the provider offers no verified deduplication or lookup; a person decides |
| `recipe-invalid` | error | refuse | A recipe fails the schema or a rule of §4.3; `details.rule` names it |
| `recipe-step-unbound` | error | hold | A required recipe step has no bound implementation |
| `budget-exhausted` | error | refuse | A dispatch does not fit a budget level that does not renew; `details.level`, `details.dimension` |
| `budget-reservation-failed` | warning | hold | A dispatch does not fit now; the level renews (a daily or monthly budget, a full queue) |
| `cost-unreconciled` | warning | hold | A reservation stays held because the actual cost is unknown |
| `derivation-reused` | info | report | A step took an existing derivation with the same key instead of running |
| `correction-preserved` | info | report | A re-extraction wrote a new candidate beside a person's correction instead of replacing it |
| `provider-unavailable` | warning | hold | A provider is in back-off after repeated failures |
