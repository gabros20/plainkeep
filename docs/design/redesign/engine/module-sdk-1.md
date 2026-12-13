---
doc: module-sdk-1
title: "Module SDK 1 · modules, WIT worlds and the developer kit"
kind: engine
status: current
date: 2026-12-13
---
# Module SDK 1 · modules, WIT worlds and the developer kit

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [Core r18](core-r18.md) · **New in r18**; takes over modules, manifests, grants' lifecycle, state classes and sandboxing from [Core r17 §6](core-r17.md) (§§6.1–6.6, 6.9)

**See also:** [PKF Essentials 0.18](../spec/pkf-essentials-0.18.md) · [Core r18](core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Application API 1](application-api-1.md) · [Runtime 1](runtime-1.md) · [Policy 1](policy-1.md) · [Storage adapters 1](storage-adapters-1.md) · [Operations](../spec/pkf-0.18-operations.md) · [Records](../spec/pkf-0.18-records.md) · [Contracts](../spec/pkf-0.18-contracts.md) · [Conformance](../spec/pkf-0.18-conformance.md)

A **module** is software that adds behaviour to plainkeep without changing the format or the kernel: an importer that
reads bookmarks, an extractor that turns a PDF into text, a processor that finds an image's colours, a validator for a
convention, a custom view, a tool an agent calls. This document is the contract between Core and a module's author:
what a module may be (§2), how it describes itself (§3), how it is installed and removed (§4), how it runs and what it
can reach (§5), how modules depend on each other (§6), how they keep state (§7), how they are distributed (§8), and how
a developer builds and tests one (§9).

Four rules carry the whole design:
1. **Opening a vault never downloads or runs code.** A vault can ask for a module; only a person or an organisation's
   policy installs and grants one (§4).
2. **A module holds handles, not ambient authority.** It receives a scoped snapshot, a query cursor, a staging
   interface or a named provider handle; never the file system, a database connection or the engine (§5).
3. **First-party modules use the same interface and pass the same tests as third-party ones** (§5.6). There is no
   private, better interface inside the official distribution.
4. **Every durable output is classified**: portable, operational, rebuildable, device preference or secret (§7).
   Removing a module removes its software, never the person's information.

Everything here is `staged` unless a row says what ran. Two things ran: the r17 sandbox prototype (`proto/sandbox/`,
wasmtime 51, 15 limit tests, [REPORT.md](../../../../proto/sandbox/REPORT.md)), and, for this document, the WIT of
§5.3 (parsed and resolved by `wit-parser` 0.263.0), the palette processor of §9.6 (compiled against it to a
`wasm32-wasip2` component with `wit-bindgen` 0.63.0) and a mock host on wasmtime 51.0.0 that ran it (§9.6).

## 1. Scope

### 1.1 What this document owns

| Topic | Here | Owned elsewhere |
|---|---|---|
| Trust classes, the twelve module kinds, first-party modules | §2 | — |
| `module.json` and its JSON Schema; module capabilities | §3 | Module requests in a vault: [Files §13](../spec/pkf-0.18-files.md) |
| Lifecycle states and transitions | §4 | Grants, their pins and revocation: [Policy §3](policy-1.md) |
| The WIT packages, worlds and sandbox limits | §5 | Effects and their definitions: [Operations §9](../spec/pkf-0.18-operations.md) |
| Composition by capability dependency | §6 | — |
| State classes | §7 | What survives take-out: [Inventory §5](../spec/pkf-0.18-inventory.md), [Transfer §6](../spec/pkf-0.18-transfer.md) |
| Packages, the install lock, registries, re-authorisation | §8 | Install of executable content into other applications: [Policy §5](policy-1.md) |
| SDK kit, mock host, fixtures, walkthrough | §9 | The kit's runner protocol: [Conformance §5](../spec/pkf-0.18-conformance.md) |

Jobs, effect receipts, recipes, derivation reuse and budgets are [Runtime 1](runtime-1.md)'s (the derivation key itself is [Records §4](../spec/pkf-0.18-records.md)'s); this document says what a
module sees of them. Operations a module registers enter the catalog of [Application API §6](application-api-1.md).
Trusted adapters (storage, replication, host bridges) implement the Rust interfaces of
[Storage adapters §2](storage-adapters-1.md), [Replica 1](replica-1.md) and [Hosts §6](../spec/pkf-0.18-hosts.md); §2.1
says only how they differ from sandboxed modules.

### 1.2 Decisions and what changed from Core r17

Decisions folded in: R213 (handles and effects), R217 (trust classes, kinds), R218 (manifest and lifecycle), R219
(WebAssembly components, WIT, same interface for first-party), R220 (composition), R221 (state classes), R222
(distribution, SDK, products as compositions), R190 (store, inspect, install, execute are separate), R237
(namespaces), R242 (the unfamiliar-developer investigation, M2–M3; the public ecosystem, M10).

| Change | From r17 | Decision |
|---|---|---|
| **Changed.** Modules may depend on other modules' interfaces through the runtime; r17 said modules never call each other | §2 dependency rules | R220 |
| **Changed.** The YAML manifest (`name`, `kernel_api`, `reads`, `fields`, `writes`, `providers`, `state`, `budget`, `clock`, `events`, `config`) becomes `module.json` with namespaced id, kind, runtime, world, artifact digest, contracts, capabilities, interfaces, inputs, outputs, triggers, classified state and limits. Every r17 key has a home: `reads`/`fields` → `requires.capabilities` + `inputs.fields` + the grant's field view; `providers` → `requires.providers`; `budget` → `limits`; `events` → `triggers` | §6.2 | R218 |
| **Changed.** The WebAssembly ABI is the first portable interface, brought forward from "deferred"; broad third-party distribution stays gated on M10 | §6.5 | R219, R242 |
| **Changed.** `state: none \| rebuildable \| durable` becomes six state classes, declared per output and per state name | §6.4 | R221 |
| **Changed.** The prototype's `send(provider, payload, record-ids)` with declared ids is replaced by provider handles and structural privacy: declared ids were bypassable (test 7d) | §6.5, `proto/sandbox` | R213, R219 |
| **New.** Twelve module kinds in three trust classes; six WIT worlds; capability dependency resolution; packages, install lock, TUF registry; SDK kit and fixture format | — | R217–R222 |
| **Removed.** "First-party only, for now" and "first-party modules compile in under grants without the sandbox interface": first-party modules implement the same WIT interface and pass the same vectors | §6.1 | R219 |
| **Removed.** `live` and `sync` as modules: the collaboration engine is a separate runtime component ([Collaboration §2](../spec/pkf-0.18-collaboration.md)), folder replication a protocol of its own ([Replication](../spec/pkf-0.18-replication.md)) | §6.6 | R225, R226 |

## 2. Trust classes and module kinds

### 2.1 Three trust classes

| Class | What it is | Runs as | Installed by | Can reach | When it misbehaves |
|---|---|---|---|---|---|
| **Declarative contribution** | Data Core interprets: types, contracts, bindings, templates, saved views, recipes | Nothing runs. Core reads it with the same parsers it uses for the vault | A pack install ([Contracts §7](../spec/pkf-0.18-contracts.md)) or a module package's `contributes` | Nothing: it is read, validated and used | It fails validation and is not used; the rest of the vault is unaffected |
| **Sandboxed module** | A WebAssembly component in one of the worlds of §5.3 | A component instance in Wasmtime with the limits of §5.4 | §4: preview, install inactive, grant, activate | Only the handles the host passes for one call | It traps, exhausts a budget or returns an error; the host classifies it (§5.4) and the kernel keeps committing |
| **Trusted adapter** | Native code in the trusted computing base: storage adapters, replication adapters, host bridges, authentication, native media APIs | In the engine's process, with the engine's privileges | Built into a host, or installed as a trusted adapter package the host has qualified (§2.5) | Whatever its interface needs; a storage adapter necessarily sees every byte | Whatever native code can do. It is qualified by its own suite ([Storage adapters §8](storage-adapters-1.md)) before a host ships it |

A trusted adapter never goes through the sandbox interface, and a sandboxed module never becomes trusted by asking.
Moving software from one class to another is a new package and a new approval.

### 2.2 The twelve kinds

`kind` in the manifest (§3) is one of these. The world column names the WIT world of §5.3 a sandboxed kind implements.

| Kind | Class | Receives | Produces | World | Writes at most |
|---|---|---|---|---|---|
| `schema-pack` | declarative | An installation preview | Types, contracts, bindings, templates, views ([Contracts §7](../spec/pkf-0.18-contracts.md)) | — | Through the pack install's checked plan |
| `importer` | sandboxed | A scoped source stream | Candidate records and assets, staged | `importer` | `propose`, or `apply` for new records in a granted folder |
| `extractor` | sandboxed | A content stream and its media type | Text, segments, metadata; large output as a derivation | `extractor` | Nothing: its output is a derivation the runtime stores |
| `processor` | sandboxed | Authorised inputs in a pinned snapshot | Derived artifacts, staged changes | `processor` | `propose`, or `apply` in a granted scope |
| `validator` | sandboxed | A candidate record or plan in a snapshot | Deterministic diagnostics | `validator` | Nothing |
| `view` | declarative or sandboxed | Query results and actions | A declarative presentation (`pkf-presentation/1`) | `view` | Nothing; its actions submit catalog operations as the person |
| `connector` | sandboxed | A named provider capability (an account, an API) | Imported events or staged changes | `importer` | As `importer`; outbound actions are drafts ([Policy §4](policy-1.md)) |
| `workflow` | declarative | Typed inputs and step results | A bounded job graph: a recipe ([Runtime §4](runtime-1.md)) | — | What its steps' modules may write |
| `agent-tool` | sandboxed | A typed operation request | A checked result or a proposal | `agent-tool` | `propose`, or `apply` in a granted scope |
| `host-bridge` | trusted | An explicitly managed host location | A verified projection ([Hosts §6](../spec/pkf-0.18-hosts.md)) | — | `install` effects only, under [Policy §5](policy-1.md) |
| `replication-adapter` | trusted | Revision streams and acknowledgements | Replica changes ([Replication §8](../spec/pkf-0.18-replication.md)) | — | Through Replication's checked propagation |
| `storage-adapter` | trusted | Trusted content and publication interfaces | A qualified store ([Storage adapters §2](storage-adapters-1.md)) | — | It is the store |

A sandboxed `view` renders presentation documents; a declarative `view` is a saved view ([Query §7](../spec/pkf-0.18-query.md))
and needs no code. A `connector` is an importer whose source is a provider (§5.3, `sources`); everything outbound it
could do is an `external-mutation` effect, off by default.

### 2.3 What a module can and cannot do

A module can, through handles the host passes (§5):
- read records, bodies, assets and query results within its granted scope and field view, at a pinned revision;
- answer queries and render presentations;
- stage changes, which the host compiles into one Operations request and hands to the kernel's committer queue
  ([Operations §§3–7](../spec/pkf-0.18-operations.md)); the request is a proposal unless the grant says `apply` for that
  scope;
- write derived artifacts, whose derivation key and provenance the host records ([Runtime §5](runtime-1.md));
- call providers it declared, through the effect gateway ([Runtime §3](runtime-1.md));
- keep state under the names and classes it declared (§7);
- emit diagnostics in the registry's shape, and log.

A module never:
- writes files, objects or rows itself. Every write is a staged change the kernel validates and commits;
- writes provenance about itself. `generated_by`, `derived_from` and the provenance record are written by the engine
  from what the module actually read through its handles ([Records §10](../spec/pkf-0.18-records.md)). A derivation
  whose declared inputs were not read through the job's handles is refused (§5.3, `derivations.begin`);
- writes anything under `plainkeep/` except through a staged change the kernel accepts. Type and contract changes a
  module stages are proposals unless a person granted `apply` on that folder ([Policy §3](policy-1.md));
- learns that something exists outside its scope. A withheld record returns `withheld`, with no detail;
- opens a socket, a file, a process or an environment variable (§5.4).

### 2.4 First-party modules

First-party modules are built by the plainkeep project and shipped in hosts. They implement the same worlds, declare the
same manifests, hold the same grants and pass the same `vectors/modules/` fixtures (§9.4) as any third-party module.
Statically linked first-party modules use the Rust traits generated from the same WIT (§5.6).

| Module (`org.plainkeep.module.…`) | Kind | Purpose | Providers | Writes | State classes | Milestone |
|---|---|---|---|---|---|---|
| `types` | declarative + `validator` | Activation, validation, defaults and inverses, the JSON Schema projection, templates, behaviour keys ([Types](../spec/pkf-0.18-types.md)) | — | Through the pack install's checked plan | `rebuildable` | M3 |
| `contracts` | `validator` | Binding resolution and contract validation ([Contracts §§4–5](../spec/pkf-0.18-contracts.md)) | — | — | `rebuildable` | M3 |
| `knowledge` | `processor`, `validator` | The `knowledge` convention: extend, confirm, supersede, link, hubs, claims and their gates, citations and drift, freshness ([Conventions §2](../spec/pkf-0.18-conventions.md)) | semantic gate when `semantic-search` is on | `propose`; `apply` in a granted hub scope | `rebuildable` | M3 (operations), M5 (freshness jobs) |
| `action` | `processor`, `validator` | The `action` convention: statuses, recurrence, periods, due and overdue ([Conventions §3](../spec/pkf-0.18-conventions.md)) | — | `apply` (successor tasks keyed by the completion receipt) | — | M3 (validation), M6 (jobs) |
| `media` | `processor`, `extractor` | The `media` convention: originals, derived data with provenance, re-extraction beside corrections, part readers (tldraw, Excalidraw JSON, Canvas JSON, SQLite schema, EPUB, STL) ([Conventions §5](../spec/pkf-0.18-conventions.md)) | extractor | `propose` | `rebuildable` | M5 |
| `capture` | `importer` | A share-sheet, Shortcut or browser-extension bundle becomes one new source record ([Runtime §6](runtime-1.md)) | extractor | `apply` (new records in the inbox folder only) | `operational-recovery` (pending captures) | M5 |
| `journal` | `processor` | One line per run in the day's entry, or the node's own log note ([Conventions §3](../spec/pkf-0.18-conventions.md)) | — | `apply` on the applying copy; `propose` from a node | — | M6 |
| `full-text-search` | `processor` (index) | Ranked search over the index, part text included ([Runtime §7](runtime-1.md)) | search | — | `rebuildable` | M2 |
| `semantic-search` | `processor` (index) | Vector search blended with full text, images included | embedding | — | `rebuildable` | M5 |
| `ai-assist` | `processor` | Distil, triage, describe, summarise | language model | `propose` | — | M5 |
| `schedule` | `workflow` host | Due workflows and the agent queue ([Runtime §3](runtime-1.md)) | — | `propose` | `operational-recovery` (last runs) | M6 |
| `git-bridge` | `host-bridge` | Mirrors a vault to and from a Git remote; proposals as pull requests ([Hosts §3](../spec/pkf-0.18-hosts.md)) | remote | `apply` when both ways; proposals otherwise | `operational-recovery` | M6 |
| `interop` | `importer`, `host-bridge` | Host-profile mirrors (mdbase), projections of bundles into tool folders, conversions from Notion, Craft, Anytype, OKF and JSONL ([Hosts](../spec/pkf-0.18-hosts.md)) | format, extractor | `propose` mirrors and projections; `apply` on conversion | `operational-recovery` (last generated bytes) | M4 (projections for pronto), later (mdbase) |
| `evidence` | `processor` | The `evidence` convention (deferred, [Conventions §4](../spec/pkf-0.18-conventions.md)) | — | `propose` | `rebuildable` | deferred |
| Connectors: calendar, email, X bookmarks, readers | `connector` | Records with deterministic ids from external ids; cursors as state; never transmit | remote, format | `apply` (new records) | `operational-recovery` (cursors) | M5 |

r17's `live` and `sync` are not modules any more (§1.2). The owner's own scripts that touch `~/work` and `~/files`
(invoice, new repository, archive) are modules of their own behind manifests and grants, outside PKF; invoices and
messages stay drafts.

### 2.5 Native extensions

A fork or a custom host MAY link native code into its own build (a Rust crate in the fork's workspace). Such code is
part of that host's trusted computing base, not an installable module: it is not distributed as a package, it has no
`module.json`, and none of §5.4's limits apply. It registers what it adds through the host's Rust API: operations
through the catalog's registration ([Application API §6](application-api-1.md)), with the same descriptor a module
would declare, and state areas with their classes (§7). It still stages changes through the kernel's public
interfaces. A host that offers this tells its users, in those words, that the code is fully trusted. Hosted services
MUST NOT load native code from anyone but their operator; the only installable native packages are the three trusted
adapter kinds (§2.2).

## 3. The manifest

### 3.1 `module.json`

Every module package carries one `module.json` (RFC 8259 JSON, UTF-8, no byte order mark). It is machine
configuration, not a note: nesting is allowed and its schema is versioned separately from PKF (`manifest: 1`). A host
MUST validate it against the schema of §3.3 and the checks of §3.4 before anything else; a manifest that fails is
`module-manifest-invalid` and the package is not installed.

| Member | Required | Meaning |
|---|---|---|
| `manifest` | yes | `1` |
| `id` | yes | Reverse-DNS id with at least three labels (`org.example.image-palette`). `org.plainkeep.*` is reserved for the plainkeep project; local development ids (`local.<name>.<name>`) need no registry ([Conformance §8](../spec/pkf-0.18-conformance.md)) |
| `version` | yes | Semantic version of this module |
| `name`, `description`, `license`, `publisher` | no | For people. `publisher.keys` names the keys that may sign its releases (§8.4) |
| `kind` | yes | One of the twelve kinds (§2.2) |
| `runtime` | yes | `declarative`, `wasm-component` or `native-trusted`; fixed by `kind` except for `view` |
| `api` | yes | The Core API range it was built against, as `^MAJOR.MINOR` ([Application API §7](application-api-1.md)) |
| `world` | for components | `plainkeep:module/<world>@<version>` |
| `artifact` | for components | `{path, sha256, size}` of the component, exact |
| `contributes` | no | Paths of declarative contributions in the package: `packs`, `recipes`, `views` |
| `requires.contracts` | no | Contracts the module reads or writes through, with major version (`org.plainkeep.contract.asset@1`) |
| `requires.capabilities` | no | Capabilities it asks for (§3.2) |
| `requires.interfaces` | no | Interfaces it depends on (§6), each optional or not |
| `requires.providers` | no | Provider handles by local name, kind and locality (`local`, `remote`, `either`) |
| `provides.interfaces` | no | Interfaces it implements, with major version |
| `provides.operations` | agent tools | Catalog operations it registers: id, request and result schema paths, effects ([Application API §6](application-api-1.md)) |
| `inputs` | no | Representations, media types, contracts and the property keys (`fields`) it reads. The grant's field view is at most this |
| `outputs` | no | Each output's name, form (`derivation`, `proposal`, `change`, `diagnostic`, `presentation`, `operation-result`) and **state class** (§7) |
| `triggers` | no | `record.created`, `record.changed`, `record.deleted`, `record.renamed`, `asset.created`, `asset.content-changed`, `manual`, `recipe`, `schedule` |
| `state` | yes | Each named state area and its class (§7); `[]` for none |
| `network` | yes | `none` or `providers`. There is no third value: a sandboxed module never opens a connection; `providers` means it may hold provider handles whose locality is `remote` |
| `writes` | yes | `none`, `propose` or `apply`: the most it will ever ask for. The grant decides per scope |
| `clock` | no | `true` to ask for real time (`clock.real`); default `false`, virtual clocks (§5.4) |
| `config` | no | A JSON Schema (2020-12) for per-device configuration |
| `limits` | yes | Per-call and per-module limits (§5.4); absent members take the host's defaults; each is capped by the host's ceilings |
| `fixtures` | no | The folder of conformance fixtures shipped in the package (§9.3) |

### 3.2 Capabilities

A capability is what a module asks for; a grant is what a person or policy gives ([Policy §3](policy-1.md)); a handle
is what the host passes at a call (§5). Every capability maps to the effects of
[Operations §9](../spec/pkf-0.18-operations.md); the descriptor's effects, not the manifest's wording, decide what is
checked.

| Capability | Handle (§5.3) | Effect | Notes |
|---|---|---|---|
| `record.read` | `snapshot`, `record-view` | read | Properties limited to the grant's field view |
| `record.query` | `query-cursor` | read | Result cap, scan budget, snapshot read holding no lock |
| `body.read` | `record-view.body` | read | Without it a body read is `denied` |
| `asset.read` | `record-view.asset` | read | Ranged, streamed reads only |
| `source.read` | `source` | read | Importers and connectors |
| `event.subscribe` | `event-handler` export | read | Events are hints (§4.5) |
| `derivation.write` | `derivations` | derive | Output stored by the runtime under its derivation key |
| `change.propose` | `staging` | propose | Every submit becomes a proposal |
| `change.apply` | `staging` | publish | Applied only inside the grant's `apply` scope; elsewhere a proposal |
| `state.module` | `state` | compute | Under declared state names only |
| `provider.<kind>` | `job.provider` | compute (local) or egress (remote) | Kinds: `embedding`, `language-model`, `extractor`, `search`, `remote`, `format` |
| `clock.real` | `clock`, real WASI clocks | compute | Otherwise virtual clocks |
| `presentation.emit` | `presenting` export | read | Views only |
| `host.install` | host-bridge interfaces | install | Trusted class only; [Policy §5](policy-1.md) |
| `external.mutation` | provider handle with a mutating operation | external-mutation | Off by default; drafts only ([Policy §4](policy-1.md)) |

A grant of a module capability is a Policy grant whose `capability` is the name in this table, held by the
module's principal ([Policy §3](policy-1.md)). Importing a WIT interface grants nothing. A component that imports `snapshot` but is never passed a snapshot handle
can read nothing: resources in the component model have no constructor the guest can call here, so a handle exists
only when the host creates one.

### 3.3 The JSON Schema

The schema lives in the kit as `schemas/module-1.json`. It was checked with `jsonschema` 4.26 (draft 2020-12): the
example of §3.5 validates, and these are rejected: a validator with `writes: propose`; a processor with
`runtime: native-trusted`; an unknown capability (`fs.write`); a remote provider with `network: none`; a two-label id;
a state class `cache`; a component without `artifact`; an artifact path `../x.wasm`; a workflow with an artifact.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:org.plainkeep:schema:module:1",
  "title": "plainkeep module manifest, version 1",
  "type": "object",
  "required": ["manifest", "id", "version", "kind", "runtime", "api", "requires", "provides", "state", "network", "writes", "limits"],
  "additionalProperties": false,
  "properties": {
    "manifest": {"const": 1},
    "id": {"$ref": "#/$defs/nsid"},
    "version": {"$ref": "#/$defs/semver"},
    "name": {"type": "string", "maxLength": 120},
    "description": {"type": "string", "maxLength": 2000},
    "license": {"type": "string", "maxLength": 200},
    "publisher": {
      "type": "object", "required": ["name"], "additionalProperties": false,
      "properties": {"name": {"type": "string", "maxLength": 200}, "keys": {"type": "array", "items": {"type": "string", "pattern": "^[A-Za-z0-9._:-]{1,200}$"}}}
    },
    "kind": {"enum": ["schema-pack", "importer", "extractor", "processor", "validator", "view", "connector", "workflow", "agent-tool", "host-bridge", "replication-adapter", "storage-adapter"]},
    "runtime": {"enum": ["declarative", "wasm-component", "native-trusted"]},
    "api": {"type": "string", "pattern": "^\\^[0-9]+\\.[0-9]+$"},
    "world": {"type": "string", "pattern": "^plainkeep:module/(processor|extractor|importer|validator|view|agent-tool)@[0-9]+\\.[0-9]+\\.[0-9]+$"},
    "artifact": {
      "type": "object", "required": ["path", "sha256", "size"], "additionalProperties": false,
      "properties": {
        "path": {"type": "string", "pattern": "^[a-z0-9][a-z0-9._-]{0,99}\\.wasm$"},
        "sha256": {"$ref": "#/$defs/sha256"},
        "size": {"type": "integer", "minimum": 1, "maximum": 268435456}
      }
    },
    "contributes": {
      "type": "object", "additionalProperties": false,
      "properties": {
        "packs": {"type": "array", "items": {"$ref": "#/$defs/relpath"}},
        "recipes": {"type": "array", "items": {"$ref": "#/$defs/relpath"}},
        "views": {"type": "array", "items": {"$ref": "#/$defs/relpath"}}
      }
    },
    "requires": {
      "type": "object", "additionalProperties": false,
      "properties": {
        "contracts": {"type": "array", "uniqueItems": true, "items": {"$ref": "#/$defs/nsid-major"}},
        "capabilities": {"type": "array", "uniqueItems": true, "items": {"$ref": "#/$defs/capability"}},
        "interfaces": {
          "type": "array",
          "items": {
            "type": "object", "required": ["id"], "additionalProperties": false,
            "properties": {"id": {"$ref": "#/$defs/nsid-major"}, "optional": {"type": "boolean", "default": false}}
          }
        },
        "providers": {
          "type": "array",
          "items": {
            "type": "object", "required": ["name", "kind", "locality"], "additionalProperties": false,
            "properties": {
              "name": {"type": "string", "pattern": "^[a-z][a-z0-9-]{0,39}$"},
              "kind": {"enum": ["embedding", "language-model", "extractor", "search", "remote", "format"]},
              "locality": {"enum": ["local", "remote", "either"]}
            }
          }
        }
      }
    },
    "provides": {
      "type": "object", "additionalProperties": false,
      "properties": {
        "interfaces": {"type": "array", "uniqueItems": true, "items": {"$ref": "#/$defs/nsid-major"}},
        "operations": {
          "type": "array",
          "items": {
            "type": "object", "required": ["id", "request", "result", "effects"], "additionalProperties": false,
            "properties": {
              "id": {"$ref": "#/$defs/nsid-major"},
              "request": {"$ref": "#/$defs/relpath"},
              "result": {"$ref": "#/$defs/relpath"},
              "effects": {"type": "array", "minItems": 1, "uniqueItems": true, "items": {"$ref": "#/$defs/effect"}}
            }
          }
        }
      }
    },
    "inputs": {
      "type": "object", "additionalProperties": false,
      "properties": {
        "representations": {"type": "array", "uniqueItems": true, "items": {"enum": ["document", "asset-record", "bundle", "dataset", "dataset-row"]}},
        "media_types": {"type": "array", "uniqueItems": true, "items": {"type": "string", "pattern": "^[a-z0-9!#$&^_.+-]+/[a-z0-9!#$&^_.+*-]+$"}},
        "contracts": {"type": "array", "uniqueItems": true, "items": {"$ref": "#/$defs/nsid-major"}},
        "fields": {"type": "array", "uniqueItems": true, "items": {"type": "string", "minLength": 1, "maxLength": 200}}
      }
    },
    "outputs": {
      "type": "array",
      "items": {
        "type": "object", "required": ["name", "as", "class"], "additionalProperties": false,
        "properties": {
          "name": {"type": "string", "pattern": "^[a-z][a-z0-9-]{0,39}$"},
          "as": {"enum": ["derivation", "proposal", "change", "diagnostic", "presentation", "operation-result"]},
          "class": {"$ref": "#/$defs/state-class"},
          "media_type": {"type": "string"}
        }
      }
    },
    "triggers": {
      "type": "array", "uniqueItems": true,
      "items": {"type": "string", "pattern": "^((record|asset)\\.(created|changed|content-changed|deleted|renamed)|manual|recipe|schedule)$"}
    },
    "state": {
      "type": "array",
      "items": {
        "type": "object", "required": ["name", "class"], "additionalProperties": false,
        "properties": {
          "name": {"type": "string", "pattern": "^[a-z][a-z0-9-]{0,39}$"},
          "class": {"$ref": "#/$defs/state-class"},
          "max_mib": {"type": "integer", "minimum": 1, "maximum": 1024},
          "description": {"type": "string", "maxLength": 500}
        }
      }
    },
    "network": {"enum": ["none", "providers"]},
    "writes": {"enum": ["none", "propose", "apply"]},
    "clock": {"type": "boolean", "default": false},
    "config": {"type": "object", "description": "A JSON Schema (2020-12) for the module's per-device configuration."},
    "limits": {
      "type": "object", "additionalProperties": false,
      "properties": {
        "fuel": {"type": "integer", "minimum": 1000, "maximum": 100000000000},
        "wall_ms": {"type": "integer", "minimum": 1, "maximum": 600000},
        "memory_mib": {"type": "integer", "minimum": 1, "maximum": 4096},
        "stack_kib": {"type": "integer", "minimum": 64, "maximum": 8192},
        "host_calls_per_call": {"type": "integer", "minimum": 1, "maximum": 100000000},
        "host_ms_per_call": {"type": "integer", "minimum": 1, "maximum": 600000},
        "hostcall_mib": {"type": "integer", "minimum": 1, "maximum": 1024},
        "input_mib": {"type": "integer", "minimum": 1, "maximum": 65536},
        "results": {"type": "integer", "minimum": 1, "maximum": 10000000},
        "queue": {"type": "integer", "minimum": 1, "maximum": 1000000},
        "concurrent_jobs": {"type": "integer", "minimum": 1, "maximum": 256},
        "commits_per_minute": {"type": "integer", "minimum": 0, "maximum": 100000},
        "state_mib": {"type": "integer", "minimum": 0, "maximum": 4096}
      }
    },
    "fixtures": {"$ref": "#/$defs/relpath"}
  },
  "allOf": [
    {"if": {"properties": {"kind": {"enum": ["schema-pack", "workflow"]}}}, "then": {"properties": {"runtime": {"const": "declarative"}}, "not": {"required": ["artifact"]}}},
    {"if": {"properties": {"kind": {"enum": ["host-bridge", "replication-adapter", "storage-adapter"]}}}, "then": {"properties": {"runtime": {"const": "native-trusted"}}}},
    {"if": {"properties": {"kind": {"enum": ["importer", "extractor", "processor", "validator", "agent-tool", "connector"]}}}, "then": {"properties": {"runtime": {"const": "wasm-component"}}}},
    {"if": {"properties": {"runtime": {"const": "wasm-component"}}}, "then": {"required": ["world", "artifact"]}},
    {"if": {"properties": {"kind": {"const": "validator"}}}, "then": {"properties": {"writes": {"const": "none"}, "network": {"const": "none"}, "clock": {"const": false}}}},
    {"if": {"properties": {"kind": {"const": "view"}}}, "then": {"properties": {"writes": {"const": "none"}, "network": {"const": "none"}}}},
    {"if": {"properties": {"network": {"const": "none"}}}, "then": {"properties": {"requires": {"properties": {"providers": {"items": {"properties": {"locality": {"const": "local"}}}}}}}}}
  ],
  "$defs": {
    "nsid": {"type": "string", "pattern": "^[a-z][a-z0-9-]*(\\.[a-z0-9][a-z0-9-]*){2,}$", "maxLength": 200},
    "nsid-major": {"type": "string", "pattern": "^[a-z][a-z0-9-]*(\\.[a-z0-9][a-z0-9-]*){2,}@[1-9][0-9]*$", "maxLength": 210},
    "semver": {"type": "string", "pattern": "^(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)(-[0-9A-Za-z.-]+)?$"},
    "sha256": {"type": "string", "pattern": "^sha256:[0-9a-f]{64}$"},
    "relpath": {"type": "string", "pattern": "^(?!/)(?!.*(^|/)\\.\\.(/|$))[A-Za-z0-9._/-]{1,200}$"},
    "state-class": {"enum": ["portable-data", "portable-semantic", "operational-recovery", "rebuildable", "device-preference", "authority-secret"]},
    "effect": {"enum": ["read", "compute", "derive", "propose", "publish", "install", "egress", "external-mutation"]},
    "capability": {
      "type": "string",
      "pattern": "^(record\\.read|record\\.query|body\\.read|asset\\.read|source\\.read|event\\.subscribe|derivation\\.write|change\\.propose|change\\.apply|state\\.module|clock\\.real|presentation\\.emit|host\\.install|external\\.mutation|provider\\.(embedding|language-model|extractor|search|remote|format))$"
    }
  }
}
```

### 3.4 Checks beyond the schema

A host MUST also check, and refuse with `module-manifest-invalid` naming the rule:
1. `writes: none` and no `change.*` capability; `writes: propose` and no `change.apply`; `change.apply` only with
   `writes: apply`.
2. `network: none` and no provider with locality `remote` or `either` (also in the schema); `provider.remote` only with
   `network: providers`.
3. Every output's class is consistent with its form: a `proposal` or `change` output is `portable-data` or
   `portable-semantic`; a `derivation` output is `rebuildable` unless the module also stages its acceptance; no output
   is `authority-secret`.
4. A world matches the kind: `processor` → `processor`; `extractor` → `extractor`; `importer` and `connector` →
   `importer`; `validator` → `validator`; `view` → `view`; `agent-tool` → `agent-tool`.
5. `provides.operations` only for `agent-tool`, each id outside `org.plainkeep.*` unless the publisher is the plainkeep
   project, each with request and result schemas present in the package (§8.1).
6. `host.install` only for `host-bridge`; `external.mutation` only for `connector` and `agent-tool`.
7. Every `limits` member at or below the host's ceiling; above it, the host clamps and the preview says so.
8. `artifact.sha256` and `size` equal the bytes at `artifact.path` (§4, step 2).

### 3.5 Example

The palette processor of §9.6. The digest and size are those of the component built for this document.

```json
{
  "manifest": 1,
  "id": "org.example.image-palette",
  "version": "1.2.0",
  "name": "Image palette",
  "description": "Extracts up to 16 dominant colours from an image and proposes them as the record's colors.",
  "license": "MIT",
  "publisher": {"name": "Example Studio", "keys": ["ed25519:example-2026"]},
  "kind": "processor",
  "runtime": "wasm-component",
  "api": "^1.0",
  "world": "plainkeep:module/processor@1.0.0",
  "artifact": {"path": "component.wasm", "sha256": "sha256:3a48973877527eafe85efe99cd1442e83362adc2a7a1718a61b6ef24d0851c7e", "size": 119044},
  "requires": {
    "contracts": ["org.plainkeep.contract.asset@1"],
    "capabilities": ["record.read", "asset.read", "derivation.write", "change.propose"]
  },
  "provides": {"interfaces": ["org.example.iface.palette-extract@1"]},
  "inputs": {"representations": ["asset-record"], "media_types": ["image/png", "image/jpeg"], "contracts": ["org.plainkeep.contract.asset@1"], "fields": ["colors"]},
  "outputs": [
    {"name": "palette", "as": "derivation", "class": "rebuildable", "media_type": "application/json"},
    {"name": "colors", "as": "proposal", "class": "portable-data"}
  ],
  "triggers": ["asset.created", "asset.content-changed", "manual"],
  "state": [],
  "network": "none",
  "writes": "propose",
  "clock": false,
  "config": {"type": "object", "properties": {"k": {"type": "integer", "minimum": 1, "maximum": 16, "default": 5}}, "additionalProperties": false},
  "limits": {"fuel": 200000000, "wall_ms": 5000, "memory_mib": 128, "input_mib": 64, "concurrent_jobs": 2, "host_calls_per_call": 20000, "host_ms_per_call": 100},
  "fixtures": "fixtures"
}
```

### 3.6 A request in the vault is not a grant

A vault MAY say which modules it wants, as a module request ([Files §13](../spec/pkf-0.18-files.md)): the
id, a version range, the artifact's SHA-256 and the capabilities. Requests from different copies combine with **deny on
conflict**, and removing a request is a revocation (`module-request-conflict` reports a conflict). A request **grants
nothing**: a device or a service decides, through §4, and checks the grant when the call runs
([Policy §3](policy-1.md)). A request never causes a download; it can only make a host *offer* the preview of §4.

## 4. Lifecycle

### 4.1 States

```
discovered → authenticated → compatible → resolved → previewed → installed (inactive) → granted → active
                                                                        ▲                  │         │
                                                                        │                  ▼         ▼
                                                                        └──── updating ◀── suspended ◀┘
                                                                                             │
                                                                                             ▼
                                                                                        uninstalled
```

| Step | Checks | On failure |
|---|---|---|
| **Discover** | A package found in a local directory, an offline archive or a registry (§8.2), or offered because a vault requests it. Nothing is downloaded until a person or policy starts an install | — |
| **Authenticate artifact** | Every file's SHA-256 against the package `checksums`; the checksums' signature against the publisher's keys (§8.4); for a registry, the TUF chain (§8.5); `artifact.sha256` equals the component bytes | `module-artifact-unverified`; nothing is stored beyond the quarantined download |
| **Validate compatibility** | Manifest schema and §3.4; `api` against the host's Core API; the component's imports are a subset of the world it names; the WIT package versions are served (§5.5) | `module-manifest-invalid`, `module-api-incompatible` |
| **Resolve dependencies** | Required contracts installed (or offered as a pack install); required interfaces resolved (§6); no cycle; no ambiguity left unchosen | `module-capability-unresolved`, `module-capability-ambiguous` (held for a choice), `module-capability-cycle` |
| **Preview authority** | The person or policy sees: kind and trust class; capabilities and the scope they would cover on *this* vault (counts per folder and type, never content); providers and their locality; whether any remote provider could receive data, and which egress rules apply ([Policy §4](policy-1.md)); `writes`; state classes and sizes; limits after clamping; dependencies and which module serves each | — |
| **Install inactive** | Files stored in device state under the artifact digest; the install lock entry written (§8.3); the precompiled component cached (§5.4). Nothing runs | — |
| **Grant** | A grant per capability and scope, pinned as [Policy §3](policy-1.md) says | Without a grant the module stays inactive |
| **Activate** | Instantiate once with no inputs to check linking; register triggers and event subscriptions; record activation | `module-trapped` if instantiation fails |
| **Checkpoint** | During operation: jobs checkpoint in module state ([Runtime §3](runtime-1.md)); the host records last good run per trigger | — |
| **Update** | A new version is a new install (inactive) beside the old; the preview shows the capability diff; the old version stays active until the new one is granted, unless the update is a security suspension | Old version keeps running |
| **Suspend** | Automatic on: a grant gone stale (§8.6), a revocation, the trap rate above 10 traps in 100 calls, three budget overruns of the same kind in 10 minutes, a failed re-authentication; manual at any time. Queued jobs are held, not lost | `module-grant-stale`, `module-inactive` for calls while suspended |
| **Uninstall** | Removes the component and `rebuildable` state; asks about each `operational-recovery` state area (export to the recovery package, keep, or delete); `portable-*` outputs are already in the vault and stay; `device-preference` state is offered for removal; `authority-secret` state is deleted with its grants | — |

Every transition is written to the audit log ([Policy §8](policy-1.md)) with the artifact digest, the actor and the
grant ids.

### 4.2 What opening a vault does

Opening a vault, local or received, reads module requests and may show "this vault asks for 3 modules". It never
downloads, installs, activates or runs one, and never enables a skill, workflow, hook, CI job or editor plugin the
vault carries ([Policy §5](policy-1.md)). A module already installed and granted on this device runs on the vault only
if its grant's scope names this vault.

### 4.3 Uninstall leaves the information

A module's removal test is part of its fixtures (§9.3): install, run, accept some outputs, uninstall; every accepted
output is still a valid record readable without the module, and nothing else in the vault changed. A module whose
removal loses information the person accepted has misclassified that output (§7).

### 4.4 Activation per vault and per host

Installation is per device or per service; activation is per vault. The same installed artifact may be active on two
vaults with different grants. A hosted service installs modules per organisation from its own registry and activates
them per vault under the organisation's policy.

### 4.5 Events

Event delivery is at least once, ordered per record, through a bounded queue per module (`limits.queue`, default 1,000).
Pushing never blocks the host (worst push 21 µs in the prototype, test 9). After a configurable number of overflows
(default 5,000) the module is paused and receives a `resync` event when it resumes: it has missed events and MUST
rebuild what it needs from a snapshot, never assume continuity. An event is a hint; a module that acts on one reads the
record at a pinned snapshot first. `module-events-dropped` reports the pause.

## 5. Execution: WebAssembly components and WIT

### 5.1 Why components

A sandboxed module is a WebAssembly component that implements one world of the `plainkeep:module` package and imports
interfaces of the `plainkeep:host` package. WIT (the Wasm Interface Type language) declares typed interfaces and worlds
and nothing about behaviour; a world lists the interfaces a component imports and exports; resources are handles to
host entities passed as `own` or `borrow` ([WIT reference](https://component-model.bytecodealliance.org/design/wit.html)).
Wasmtime runs components with no ambient access to the host
([Wasmtime security](https://docs.wasmtime.dev/security.html)). Components are the first portable execution interface;
the interface is the stable part, the runtime an implementation choice.

**Target.** Components are built for WASI 0.2 (`wasm32-wasip2`). `async func`, `stream<T>` and `future<T>` belong to
WASI 0.3 ([WIT reference](https://component-model.bytecodealliance.org/design/wit.html)); version 1.0 of the packages
does not use them. Bulk data moves through `byte-reader` and `derivation-writer` resources in bounded chunks. A 1.x
minor release MAY add async variants behind `@unstable` gates once Wasmtime and the bindings generators the SDK uses
support them; until then they are `staged`.

### 5.2 Package layout

```
wit/
  module.wit              package plainkeep:module@1.0.0  (worlds and exported interfaces)
  deps/
    host/host.wit         package plainkeep:host@1.0.0    (imported interfaces)
```

The kit ships both packages. A module author vendors them (`wit/deps/host/`) and generates bindings with the SDK's
generator. Both packages are version 1.0.0 for Core API 1; every item carries `@since(version = 1.0.0)` so later
minors can add items without breaking components built against 1.0.

### 5.3 The WIT

Checked: both files below parse and resolve with `wit-parser` 0.263.0; the resolved worlds import and export exactly
what the table after them lists. The palette component (§9.6) was generated from them with `wit-bindgen` 0.63.0 and
its imports, decoded from the built component, are the host interfaces it uses plus the WASI interfaces Rust's
standard library imports (`wasi:cli/*`, `wasi:io/*`, `wasi:clocks/monotonic-clock`, all `0.2.12`); no
`wasi:filesystem` and no `wasi:sockets`.

`wit/deps/host/host.wit`:

```wit
package plainkeep:host@1.0.0;

/// Types every other interface shares. Everything the host returns is typed:
/// a refusal is a value, never a trap.
@since(version = 1.0.0)
interface types {
    /// "sha256:" followed by 64 lowercase hexadecimal digits.
    type digest = string;

    /// Why a host call refused. `withheld` carries no detail on purpose:
    /// the scope hides even what was withheld.
    variant host-error {
        denied(string),
        withheld,
        not-found(string),
        invalid(string),
        budget(budget-kind),
        conflict(string),
        unavailable(string),
        cancelled,
        internal(string),
    }

    /// The budget that ran out (Module SDK §5.4).
    enum budget-kind {
        fuel,
        wall-time,
        memory,
        host-calls,
        host-time,
        payload,
        results,
        scan,
        commits,
        state,
        cost,
    }

    /// The published revision a snapshot is pinned to (Storage §2).
    record revision {
        store-id: string,
        generation: u64,
        sequence: u64,
        vault-tree: digest,
    }

    /// A record reference (Application API §3.2). `durable` is true only when
    /// `id` is present; a path-only reference is transient.
    record record-ref {
        id: option<string>,
        path: string,
        member: option<string>,
        durable: bool,
    }

    enum representation {
        document,
        asset-record,
        bundle,
        dataset,
        dataset-row,
    }

    /// One PKF value (Files · Properties). Exact decimals keep their spelling.
    variant scalar {
        null,
        boolean(bool),
        integer(s64),
        decimal(string),
        text(string),
        date(string),
        datetime(string),
        link(string),
    }

    variant value {
        one(scalar),
        many(list<scalar>),
        /// A value outside the PKF value model, as its raw YAML. Read-only.
        unsupported(string),
    }

    record property {
        key: string,
        value: value,
    }

    /// Selectors follow W3C Web Annotation (Records §8). Offsets are UTF-8 bytes.
    variant selector {
        section(string),
        text-quote(text-quote),
        text-position(span),
        page(u32),
        region(region),
        time-range(time-range),
        row(string),
    }

    record text-quote {
        exact: string,
        prefix: string,
        suffix: string,
    }

    record span {
        start: u64,
        end: u64,
    }

    record region {
        page: option<u32>,
        x: u32,
        y: u32,
        width: u32,
        height: u32,
    }

    record time-range {
        start-ms: u64,
        end-ms: u64,
    }

    enum severity {
        error,
        warning,
        info,
    }

    /// A diagnostic in the registry's shape; `details` is canonical JSON.
    record diagnostic {
        code: string,
        severity: severity,
        target: option<record-ref>,
        message: string,
        details: option<string>,
    }
}

/// Pinned, scoped reads. A module holds no handle until the host passes one.
@since(version = 1.0.0)
interface snapshot {
    use types.{digest, host-error, revision, record-ref, representation, property};

    /// Bounded sequential reads of exact bytes; never the whole object at once.
    resource byte-reader {
        size: func() -> u64;
        digest: func() -> digest;
        media-type: func() -> string;
        /// At most `max` bytes from the current position; an empty list is the end.
        read: func(max: u32) -> result<list<u8>, host-error>;
        seek: func(offset: u64) -> result<_, host-error>;
    }

    record record-summary {
        ref: record-ref,
        representation: representation,
        type-name: option<string>,
        raw-digest: digest,
        properties: list<property>,
    }

    /// One record, loaded lazily: nothing is read until a method asks.
    resource record-view {
        ref: func() -> record-ref;
        representation: func() -> representation;
        raw-digest: func() -> digest;
        type-name: func() -> option<string>;
        /// Only keys in the granted field view are returned; others are `withheld`.
        properties: func(keys: list<string>) -> result<list<property>, host-error>;
        body: func() -> result<byte-reader, host-error>;
        /// For an asset record: the asset's own bytes.
        asset: func() -> result<byte-reader, host-error>;
        attachments: func() -> result<list<record-ref>, host-error>;
    }

    resource query-cursor {
        /// Up to `max` results; an empty list is the end. Bounded by the result cap and scan budget.
        next: func(max: u32) -> result<list<record-summary>, host-error>;
    }

    resource snapshot {
        revision: func() -> revision;
        open: func(ref: record-ref) -> result<record-view, host-error>;
        /// `filter` and `order` are Query level-1 JSON (Query §§3-4); `keys` is the projection.
        query: func(filter: string, order: string, keys: list<string>) -> result<query-cursor, host-error>;
    }
}

/// Staged changes. The host compiles them into one Operations request and
/// hands it to the kernel's committer queue; a module never takes the writer lease.
@since(version = 1.0.0)
interface staging {
    use types.{host-error, record-ref, scalar, value, property, diagnostic};
    use snapshot.{snapshot};

    enum outcome {
        applied,
        proposed,
        held,
        contested,
        refused,
        partial,
        unknown,
    }

    record receipt {
        request-id: string,
        outcome: outcome,
        proposal: option<string>,
        diagnostics: list<diagnostic>,
    }

    resource change-set {
        /// Narrow edits carry their own preconditions (Operations §4).
        patch: func(target: record-ref, key: string, prior: option<value>, next: value) -> result<_, host-error>;
        unset: func(target: record-ref, key: string, prior: value) -> result<_, host-error>;
        add: func(target: record-ref, key: string, item: scalar) -> result<_, host-error>;
        remove: func(target: record-ref, key: string, item: scalar) -> result<_, host-error>;
        append-section: func(target: record-ref, heading: string, text: string) -> result<_, host-error>;
        /// A new record of a type; `external-id` gives a deterministic id (Records §4).
        create: func(type-name: string, title: string, external-id: option<string>, properties: list<property>, body: string) -> result<record-ref, host-error>;
        /// Hands the set to the committer; returns the receipt. The key is scoped to module, job and effect.
        submit: func(idempotency-key: string) -> result<receipt, host-error>;
    }

    /// Opens a change set whose reads are pinned to `base`.
    open: func(base: borrow<snapshot>, summary: string) -> result<change-set, host-error>;
}

/// Derived artifacts. The host computes the derivation key (Runtime §5) and
/// records provenance; the module states only what it read.
@since(version = 1.0.0)
interface derivations {
    use types.{digest, host-error, record-ref, selector};

    record derivation-input {
        ref: record-ref,
        digest: digest,
        selector: option<selector>,
    }

    record derivation-ref {
        key: digest,
        output: digest,
        media-type: string,
        size: u64,
    }

    resource derivation-writer {
        write: func(bytes: list<u8>) -> result<_, host-error>;
        finish: func() -> result<derivation-ref, host-error>;
    }

    /// Every input must have been read through this job's handles, or the call is `denied`.
    begin: func(name: string, media-type: string, inputs: list<derivation-input>) -> result<derivation-writer, host-error>;
}

/// Named providers (embedding, language model, extractor ...), reached only through a handle.
@since(version = 1.0.0)
interface providers {
    use types.{digest, host-error};

    enum locality {
        local,
        remote,
    }

    resource provider {
        name: func() -> string;
        fingerprint: func() -> digest;
        locality: func() -> locality;
        /// One call through the effect gateway. The payload schema is the provider interface's.
        call: func(operation: string, payload: list<u8>) -> result<list<u8>, host-error>;
    }
}

/// The job a call belongs to: identity, cancellation, checkpoints and provider handles.
@since(version = 1.0.0)
interface jobs {
    use types.{host-error};
    use providers.{provider};

    record job-info {
        job-id: string,
        attempt-id: string,
        recipe: option<string>,
        step: option<string>,
        deadline-ms: u64,
    }

    resource job {
        info: func() -> job-info;
        cancelled: func() -> bool;
        checkpoint: func(cursor: list<u8>) -> result<_, host-error>;
        resume-cursor: func() -> option<list<u8>>;
        /// Progress text is filtered by the egress policy like any other output.
        progress: func(done: u64, total: option<u64>, note: string);
        /// A handle for a provider the manifest names and a grant allows.
        provider: func(name: string) -> result<provider, host-error>;
    }
}

/// Module state, keyed under the state names the manifest declares (Module SDK §7).
@since(version = 1.0.0)
interface state {
    use types.{host-error};

    get: func(key: string) -> result<option<list<u8>>, host-error>;
    put: func(key: string, value: list<u8>) -> result<_, host-error>;
    delete: func(key: string) -> result<_, host-error>;
}

/// Scoped sources for importers and connectors.
@since(version = 1.0.0)
interface sources {
    use types.{host-error, property};
    use snapshot.{byte-reader};

    record source-item {
        external-id: string,
        media-type: string,
        metadata: list<property>,
    }

    resource source {
        /// The next item, or none at the end. Cursors live in module state.
        next: func() -> result<option<source-item>, host-error>;
        /// The bytes of the item `next` returned last.
        content: func() -> result<byte-reader, host-error>;
    }
}

@since(version = 1.0.0)
interface events {
    use types.{record-ref, revision};

    enum event-kind {
        created,
        changed,
        deleted,
        renamed,
        asset-created,
        asset-content-changed,
        /// Events were dropped while the module was paused: rebuild from the snapshot.
        resync,
    }

    record event {
        kind: event-kind,
        ref: record-ref,
        revision: revision,
    }
}

@since(version = 1.0.0)
interface log {
    enum level {
        trace,
        debug,
        info,
        warn,
        error,
    }

    write: func(level: level, message: string);
}

/// Real time only with the `clock.real` capability; otherwise `denied`.
@since(version = 1.0.0)
interface clock {
    use types.{host-error};

    now-ms: func() -> result<u64, host-error>;
}
```

`wit/module.wit`:

```wit
package plainkeep:module@1.0.0;

/// Processor: authorised inputs in, derived artifacts or staged changes out.
interface processing {
    use plainkeep:host/types@1.0.0.{host-error, record-ref, diagnostic};
    use plainkeep:host/snapshot@1.0.0.{snapshot};
    use plainkeep:host/jobs@1.0.0.{job};
    use plainkeep:host/derivations@1.0.0.{derivation-ref};
    use plainkeep:host/staging@1.0.0.{receipt};

    record processed {
        derived: list<derivation-ref>,
        receipts: list<receipt>,
        diagnostics: list<diagnostic>,
    }

    /// `params` is the step's normalised parameters as canonical JSON.
    run: func(job: borrow<job>, base: borrow<snapshot>, inputs: list<record-ref>, params: string) -> result<processed, host-error>;
}

/// Optional event hook. Events are hints; `resync` means rebuild from a snapshot.
interface event-handler {
    use plainkeep:host/events@1.0.0.{event};

    on-event: func(ev: event);
}

/// Extractor: a content stream and its media type in; text, segments and metadata out.
interface extraction {
    use plainkeep:host/types@1.0.0.{host-error, selector, property, diagnostic};
    use plainkeep:host/snapshot@1.0.0.{byte-reader};
    use plainkeep:host/jobs@1.0.0.{job};
    use plainkeep:host/derivations@1.0.0.{derivation-ref};

    record segment {
        selector: selector,
        text: string,
        confidence: option<f32>,
    }

    record extracted {
        /// Small results inline; large ones as a derived artifact.
        segments: list<segment>,
        artifact: option<derivation-ref>,
        metadata: list<property>,
        language: option<string>,
        diagnostics: list<diagnostic>,
    }

    extract: func(job: borrow<job>, content: borrow<byte-reader>, media-type: string, params: string) -> result<extracted, host-error>;
}

/// Importer (and connector): a scoped source in; candidate records and assets out, staged.
interface importing {
    use plainkeep:host/types@1.0.0.{host-error, diagnostic};
    use plainkeep:host/snapshot@1.0.0.{snapshot};
    use plainkeep:host/jobs@1.0.0.{job};
    use plainkeep:host/sources@1.0.0.{source};
    use plainkeep:host/staging@1.0.0.{receipt};

    record imported {
        seen: u64,
        receipts: list<receipt>,
        diagnostics: list<diagnostic>,
    }

    run: func(job: borrow<job>, base: borrow<snapshot>, src: borrow<source>, params: string) -> result<imported, host-error>;
}

/// Validator: deterministic diagnostics for a candidate record or plan. No providers, no clock, no state.
interface validation {
    use plainkeep:host/types@1.0.0.{diagnostic};
    use plainkeep:host/snapshot@1.0.0.{snapshot, record-view};

    validate: func(base: borrow<snapshot>, candidate: borrow<record-view>, params: string) -> list<diagnostic>;
}

/// View: query results in; a declarative presentation out.
interface presenting {
    use plainkeep:host/types@1.0.0.{host-error, record-ref};
    use plainkeep:host/snapshot@1.0.0.{snapshot, record-summary};

    record action {
        id: string,
        label: string,
        /// The catalog operation the action submits (Application API §2).
        operation: string,
        targets: list<record-ref>,
    }

    record presentation {
        /// "pkf-presentation/1"
        format: string,
        /// Canonical JSON of the presentation document.
        document: string,
        actions: list<action>,
    }

    render: func(base: borrow<snapshot>, rows: list<record-summary>, params: string) -> result<presentation, host-error>;
}

/// Agent tool: a namespaced catalog operation (Application API §6).
interface tool {
    use plainkeep:host/types@1.0.0.{host-error};
    use plainkeep:host/snapshot@1.0.0.{snapshot};
    use plainkeep:host/jobs@1.0.0.{job};

    /// `operation` is the registered id, e.g. "io.pronto.skill.project@1";
    /// `request` and the returned value are JSON valid against its schemas.
    invoke: func(job: borrow<job>, base: borrow<snapshot>, operation: string, request: string) -> result<string, host-error>;
}

/// The imports every executing world shares.
world base {
    import plainkeep:host/types@1.0.0;
    import plainkeep:host/snapshot@1.0.0;
    import plainkeep:host/jobs@1.0.0;
    import plainkeep:host/log@1.0.0;
    import plainkeep:host/clock@1.0.0;
}

world processor {
    include base;
    import plainkeep:host/derivations@1.0.0;
    import plainkeep:host/staging@1.0.0;
    import plainkeep:host/state@1.0.0;
    export processing;
    export event-handler;
}

world extractor {
    include base;
    import plainkeep:host/derivations@1.0.0;
    export extraction;
}

world importer {
    include base;
    import plainkeep:host/sources@1.0.0;
    import plainkeep:host/staging@1.0.0;
    import plainkeep:host/state@1.0.0;
    export importing;
}

/// Validators import nothing that can carry information out or vary between runs.
world validator {
    import plainkeep:host/types@1.0.0;
    import plainkeep:host/snapshot@1.0.0;
    import plainkeep:host/log@1.0.0;
    export validation;
}

world view {
    import plainkeep:host/types@1.0.0;
    import plainkeep:host/snapshot@1.0.0;
    import plainkeep:host/log@1.0.0;
    export presenting;
}

world agent-tool {
    include base;
    import plainkeep:host/staging@1.0.0;
    import plainkeep:host/derivations@1.0.0;
    import plainkeep:host/state@1.0.0;
    export tool;
}
```

The resolved worlds (from `wit-parser`; `providers` is imported wherever `jobs` is, because `jobs` uses its `provider`
type):

| World | Imports (`plainkeep:host/…@1.0.0`) | Exports (`plainkeep:module/…@1.0.0`) |
|---|---|---|
| `processor` | types, snapshot, providers, jobs, log, clock, derivations, staging, state, events | `processing`, `event-handler` |
| `extractor` | types, snapshot, providers, jobs, log, clock, derivations | `extraction` |
| `importer` | types, snapshot, providers, jobs, log, clock, sources, staging, state | `importing` |
| `validator` | types, snapshot, log | `validation` |
| `view` | types, snapshot, log | `presenting` |
| `agent-tool` | types, snapshot, providers, jobs, log, clock, staging, derivations, state | `tool` |

**Semantics the WIT cannot state.**
- A world is a ceiling, not a grant: a call receives only the handles its grant allows, and every handle method checks
  the grant again at use (a revoked grant fails the next call with `denied`).
- `record-view.properties` returns only keys in the grant's field view; asking for others returns them as absent from
  the list, and asking *only* for withheld keys returns `withheld`.
- `snapshot.query` is bounded by `limits.results` and a scan budget, reads a pinned snapshot and holds no lock.
- `staging.change-set.submit` enqueues the set on the kernel's committer, with a per-module commit rate
  (`limits.commits_per_minute`, default 60). The idempotency key is scoped by the host to
  `(module id, vault, job id, key)` and per change to `<key>#<index>`; a replay returns the recorded receipt. A module
  can never hold the writer lease.
- `derivations.begin` is refused (`denied`) when an input's digest was not read through a handle of the same job; the
  host computes the derivation key from the call, the module digest, the job's recipe step and the provider
  fingerprints the job used ([Runtime §5](runtime-1.md)).
- `jobs.job.provider` returns a handle only for a provider the manifest names and a grant binds; its `call` goes
  through the effect gateway, which records the effect, checks the lease term at dispatch and applies the egress
  policy ([Runtime §3](runtime-1.md), [Policy §4](policy-1.md)).
- A validator is deterministic: same snapshot, candidate and params give the same diagnostics. It imports no clock,
  state or providers, so it cannot vary or leak.
- A view's `actions` name catalog operations; activating one submits that operation as the person using the view,
  under the person's authority, never the module's.

### 5.4 Sandbox limits

Kept from r17 §6.5 with the prototype's evidence (`proto/sandbox/`, wasmtime 51.0.0, macOS, load average 27–50; the
same 15 tests passed on the on-demand and pooling allocators; in every test an unrelated commit loop kept completing).

**Per call.** Every call into a component runs under all of these at once; the first to fire ends the call.

| Budget | Manifest member (default) | What it stops | Evidence |
|---|---|---|---|
| Fuel | `fuel` (2×10⁸) | Guest computation | Infinite loop stopped at exactly the budget, 20,000,000 of 20,000,000 (test 1) |
| Epoch deadline | `wall_ms` (200) | Wall time in guest code | 240 ms against a 200 ms budget, 10 ms ticks (test 2) |
| Outer timeout around the call | `wall_ms` + 250 ms grace | A guest blocked inside a host call, which epochs cannot interrupt | A 2 s sleep ran past a 300 ms epoch deadline; the outer timeout stopped it at 553 ms (test 8b) |
| Host calls, metered in Wasmtime's call hook | `host_calls_per_call` (20,000) | A guest that makes the host do cheap work in a loop | `now` spam stopped in 2.2 ms (test 12) |
| Host time, metered in the call hook | `host_ms_per_call` (100) | A guest that makes the host do expensive work; fuel does not see host time | `query` and `write` loops stopped at 100 ms, against 480 ms by epoch alone (test 12) |
| Memory, through the store limiter | `memory_mib` (256) | Allocation | Capped at 64 MiB in the test; the failure is classified `MemoryLimit` whether it surfaces as an abort trap, a `-1` from `memory.grow` or a host trap (tests 3a–3c) |
| Bytes crossing the boundary (`hostcall_fuel`) | `hostcall_mib` (16) | Huge arguments or return values | A 300 MB return trapped at the lift before the host copied it (test 11) |
| Stack | `stack_kib` (512) | Recursion | Stack-overflow trap (test 4) |

**Per module.** `queue` (1,000 events), `concurrent_jobs` (1), `commits_per_minute` (60), `results` (10,000 per
query), `state_mib` (4; the prototype's single 4 MiB state quota was not exercised, so this default is `staged`),
`input_mib` (64 per input read).

Hosts set **ceilings** for every member; a manifest above a ceiling is clamped and the preview says so. A host MAY lower
defaults on small devices; it MUST NOT raise a module above its manifest without a new preview.

**Other rules, each from a measured failure:**
- **Commits are queued, not taken.** `submit` hands a change set to the kernel's committer; the module's thread never
  takes the writer lease. While a prototype module spammed writes on its own thread, unrelated commits slowed from
  0.2 ms to 159 ms; they completed, but "never blocks" was false.
- **Host functions are bounded or yielding.** Every host import has a cost ceiling; a synchronous host function that
  blocks also blocks the outer timeout. (Untested in the prototype: `staged`.)
- **Privacy is structural.** An instance that holds any provider handle whose locality is `remote` receives only
  egress-allowed data on every input path: record reads, query results, job arguments, progress and local-provider
  results are filtered before they reach it ([Policy §4](policy-1.md)). Taint tracking per call stays as defence in
  depth. Checking the record ids a module *declares* was bypassed by leaving them out (test 7d), and per-call taint
  does not survive state or a written record read later; in 0.7, "fresh instances" leaked private text through job
  progress and queries. A module that needs withheld data runs local-only, as a separate instance.
- **WASI policy.** No preopened directories, no environment, no arguments, no sockets, no process spawning; standard
  output and error captured into 64 KiB buffers; WASI random from the host's generator (Rust's standard library needs
  it). Clocks are **virtualised, not denied**, because Rust's standard library imports them and denying them fails
  instantiation: wall clock frozen at 0, monotonic clock advancing 1 µs per read, unless `clock.real` is granted.
  Exactly what a guest sees was recorded in test 8 (`/etc/passwd` not found, `HOME` not present, TCP and UDP
  `PermissionDenied`, process spawn `Unsupported`, `SystemTime::now` at 0).
- **Idempotency.** Staged writes dedupe by `(module, key, change index)`, dedupe before conflict; the idempotency table
  has retention (default 30 days after the job's terminal outcome). A job killed at item 424 resumed at its checkpoint
  (400) and wrote each of 1,000 records exactly once; wiping state and replaying under the same key deduped 1,000 of
  1,000 (test 10).
- **Precompiled components** are cached by the host only from its own compilation; `Component::deserialize` is unsafe
  on untrusted bytes, so a precompiled artifact is never accepted from a package.

**Costs, measured** (prototype, release build, loaded machine; upper bounds):

| Operation | Cost |
|---|---|
| Compiling a component (Cranelift) | 14–32 ms for 85–252 KB, once, then cached; this document's palette component (119 KB) compiled in 40 ms in the mock host |
| Loading a cached precompiled component | 91–237 µs |
| Instantiating | 13.0 µs on demand, 8.8 µs pooled |
| A call into the module | 0.9 µs |
| A call back to the host | 74 ns, 106 ns with the call hook on |
| Fuel and epoch overhead on a pathological tight loop | 0–25 % |
| A tagging module over 10,000 records, proposing | about 600,000 records/s (1.7 µs per record) |

Per-record module hooks during indexing are affordable: the boundary costs about 1 µs per call.

**Unverified, so `staged`:** Linux and Windows timing; explicit cancellation of a running call; many concurrent
modules; long-running instances (leaks, fragmentation); a synchronous host function blocking for seconds; taint across
state and written records; signing and the precompiled-component trust boundary.

### 5.5 Isolation between instances

One component instance serves one module, one vault and one **privacy class** at a time: an instance that can reach a
remote provider and an instance that can read withheld data are never the same instance, and never share module state
areas. The host keeps a fresh store per job (instantiation costs about 10 µs) and drops it at the job's end; long-lived
instances for event handlers are recycled after `queue` events or 10 minutes, whichever is first.

### 5.6 First-party modules use the same interface

A first-party module statically linked into a host implements the Rust traits the host-side bindings generator
produces from `plainkeep:module@1.0.0`, and receives the same handle types through the same host implementation of
`plainkeep:host@1.0.0`. It MUST:
- declare a `module.json` and hold grants like any module;
- pass the same `vectors/modules/` fixtures, through the same runner, compiled as a component in CI at least once per
  release (so the WIT path is exercised, not only the Rust traits);
- call no kernel function outside the WIT-generated host interface. A first-party need the WIT cannot express is a
  proposal to extend the WIT (§8.7), never a private shortcut.

### 5.7 Trusted adapters are not modules in this sense

Storage, replication and host-bridge adapters implement Rust interfaces owned by their documents and run in the engine
process. They have manifests (`runtime: native-trusted`) so that the lifecycle, the audit and the state classes apply,
but none of §5's limits. A hosted service ships only adapters it has qualified.

## 6. Composition and capability dependencies

### 6.1 Interfaces

An **interface** is a named, versioned contract between modules: `org.plainkeep.iface.document-extract@1`,
`org.plainkeep.iface.ocr@1`, `org.plainkeep.iface.embedding-generate@1`. It consists of:
- a WIT world (one of §5.3's, usually `extractor` or `processor`) and the meaning of its `params`;
- a JSON Schema for `params` and for any JSON in its results;
- fixtures that any implementation must pass (§9.3);
- the effects an implementation may have.

A module depends on an interface version, never on a package. Interfaces in `org.plainkeep.iface.*` ship in the kit;
others are published by their authors under their namespace.

### 6.2 Resolution

When a module is activated, and again when the set of active modules or grants changes, the runtime resolves each of
its `requires.interfaces`:

1. **Candidates** are active modules on this host that `provide` the interface with the same major version, whose
   grants cover the vault, and whose effects are within what the requiring module's grant allows (a module whose
   grant has no egress cannot depend on an implementation that egresses).
2. **Choice.** If the person (or the organisation's policy) bound a provider for this interface on this vault, that
   one is used. Otherwise, if exactly one candidate exists, it is used and the binding is recorded. Otherwise the
   requirement is `module-capability-ambiguous` and the requiring module stays inactive (or, for an optional
   requirement, runs without it) until a choice is made. No ranking, no "best available".
3. **No candidate**: `module-capability-unresolved`; the module stays inactive, or runs without an optional
   dependency. The runtime never searches a registry or the network to find one.
4. **Cycles** are detected over the whole graph before activation (strongly connected components); a module in a
   cycle is `module-capability-cycle` and not activated.
5. **No hidden fallback.** A binding names one implementation. If it fails, the dependent call fails; the runtime
   never retries on another implementation, and never moves from a local implementation to a remote one. A person
   may bind a fallback explicitly as a second binding with its own preview.

Bindings are device or service configuration (`device-preference`), kept with grants, never in the vault.

### 6.3 Delegation only narrows

When module A calls interface I and module B serves it, B runs with the **intersection** of A's scope and B's own
grant for every handle the call carries: B reads only what both may read. Handles A passes are attenuated, never
widened. Effects B makes are checked against B's grant *and* against the provenance of the data A passed (egress of
data A read is decided by the policy that applies to A's inputs). A module cannot increase its authority by invoking a
more privileged dependency, and a dependency cannot write on the caller's behalf beyond the caller's `writes`.

### 6.4 Examples

```
capture (importer)
  requires org.plainkeep.iface.document-extract@1
      bound to org.plainkeep.module.pdf-text        (local; text layer)
  requires org.plainkeep.iface.ocr@1   (optional)
      bound to org.plainkeep.module.vision-ocr      (local; Apple Vision)

research-assistant (agent-tool)
  requires org.plainkeep.iface.contract-query@1     → org.plainkeep.module.contracts
  requires org.plainkeep.iface.citation-write@1     → org.plainkeep.module.knowledge
  requires org.plainkeep.iface.language-model@1     → ambiguous: local-llm and hosted-llm both qualify
                                                       → held until the person binds one
```

A PDF extractor, an OCR engine and a transcription provider evolve independently: each is replaceable as long as it
passes the interface's fixtures.

## 7. State classes

### 7.1 The six classes

Every durable output and every state area a module declares has exactly one class. Section and examples follow Astra
13c §6.5.

| Class | Meaning | Examples | Where it lives | Survives take-out | Backed up | On uninstall |
|---|---|---|---|---|---|---|
| `portable-data` | Information the person expects to keep, edit, share or recover | Accepted labels, an edited summary, an annotation, created records | The vault, as records and attachments ([Records §3](../spec/pkf-0.18-records.md)) | Yes | With the vault | Stays |
| `portable-semantic` | Shared meaning the vault needs to be read the same way elsewhere | Type bindings, manual collections, identity tombstones, shared proposals | `plainkeep/` ([Records §11](../spec/pkf-0.18-records.md)) | Yes | With the vault | Stays |
| `operational-recovery` | Work in progress that cannot be rebuilt | Running job checkpoints, effect receipts, connector cursors, pending captures, last generated mirror bytes | Device or service state; the service recovery backup ([Transfer §6](../spec/pkf-0.18-transfer.md)) | No; a separate recovery package | Yes, separately from the vault | Exported, kept or deleted on the person's choice |
| `rebuildable` | Derived from the vault and replaceable | Index rows, embeddings, thumbnails, palettes, graph caches | Device or service state, keyed by derivation key | No | No | Deleted |
| `device-preference` | One device's or person's settings | Window layout, preferred local model, provider bindings, UI filters | Device state; optional profile export | Optional | Optional | Offered for deletion |
| `authority-secret` | Credentials and authority | Provider credentials (references only, [Policy §3](policy-1.md)), tokens, effective grants | Device keychain or service secret store | Never with content | Never with content | Deleted with the grants |

### 7.2 Classifying correctly

- A module MUST classify every output and state area; an unclassified durable write is refused (`denied`).
- **A "cache" that holds a person's corrections is misclassified.** The rebuild test catches it: the kit runs a
  module's fixture, records its outputs, deletes every `rebuildable` area, reruns, and requires byte-equal outputs. A
  difference is `module-state-misclassified`.
- An output that becomes portable does so only through a staged change a person or a scoped grant accepted: the
  module proposes, the kernel writes the record. A module cannot move its own cache into the vault by declaring it
  portable.
- Module state areas are limited to `operational-recovery`, `rebuildable` and `device-preference`. Portable classes
  are written only as records, through staging.

### 7.3 Example

An image classifier computes ten candidate labels for a photo. They are a `rebuildable` derivation: deleting them costs
a rerun. The person accepts three and types two more. Those five labels are `portable-data` in the photo's asset
record, written by the accepted proposal and by the person's own edit; uninstalling the classifier leaves them, and a
reader without plainkeep sees five ordinary list values.

### 7.4 Where module state lives

In the folder form, under `<device state>/engine/<context>/modules/<module id>/<state name>/`, placed by Core's
device-state rules ([Core r18 §3](core-r18.md)); in the database form, in the engine's own tables beside the store,
never inside the `pkf-store/3` tables ([Store-SQL §2](../spec/pkf-0.18-store-sql.md)). Durable module state uses
synchronous writes; an update that also enqueues work is one transaction.

## 8. Distribution, locks and registries

### 8.1 The package

```
org.example.image-palette-1.2.0/
  module.json
  component.wasm            (absent for declarative and native-trusted packages)
  interfaces/               WIT of interfaces it provides beyond the kit's, and their params schemas
  schemas/                  request/result schemas of operations it registers; config schema
  contributes/              packs, recipes, views it contributes (declarative)
  fixtures/                 §9.3
  LICENSE
  checksums                 one line per file: "<sha256 hex>  <relative path>", sorted by path, LF endings
  signatures/               detached signatures over `checksums`, one file per key
```

`checksums` covers every file except itself and `signatures/`. A file in the package not listed in `checksums`, or a
listed file missing, fails authentication. Paths are relative, `/`-separated, without `..`, and without dot files.

**Offline archive.** A package as one POSIX ustar archive named `<id>-<version>.pkm.tar`, whose single top-level
directory is the package directory. No compression inside; a transport MAY compress the whole archive. Symbolic links,
hard links and device entries in the archive are refused.

### 8.2 Sources share one metadata format

| Source | Discovery | Trust |
|---|---|---|
| Local development directory | `plainkeep module run <dir>` and the SDK harness (§9.2) | Unsigned allowed **only** in developer mode, which marks every grant `dev` and refuses activation on vaults not flagged for development |
| Offline archive | A file the person selects | Signature against a key the person or organisation trusts |
| Organisational registry | Configured per organisation | The organisation's TUF root (§8.5) |
| Public registry | Configured by default, may be disabled | The public TUF root (§8.5) |

Every source presents the same package; installation differs only in how the package is authenticated.

### 8.3 The install lock

Each device or service keeps `modules.lock.json` in its own state, never in a vault. It records exact artifacts,
separate from the vault's requests (§3.6) and from grants ([Policy §3](policy-1.md)):

```json
{
  "lock": 1,
  "modules": {
    "org.example.image-palette": {
      "version": "1.2.0",
      "artifact": "sha256:3a48973877527eafe85efe99cd1442e83362adc2a7a1718a61b6ef24d0851c7e",
      "manifest": "sha256:<digest of module.json>",
      "checksums": "sha256:<digest of checksums>",
      "source": {"kind": "registry", "url": "https://registry.example.org/", "target": "org.example/image-palette/1.2.0.pkm.tar"},
      "publisher_key": "ed25519:example-2026",
      "api": "^1.0",
      "world": "plainkeep:module/processor@1.0.0",
      "bindings": {"org.example.iface.palette-extract@1": "provided"},
      "installed_at": "2026-12-13T10:15:00Z",
      "state": "active"
    }
  }
}
```

A host loads only the artifact whose digest the lock names; an artifact whose bytes no longer match is
`module-artifact-unverified` and the module is suspended.

### 8.4 Signatures

A local or offline package is signed by detached signatures over `checksums` with a key the manifest's
`publisher.keys` names and the installing device or organisation trusts. The signature scheme (key type, envelope) is
`staged`: the SDK ships one scheme in M10, chosen then against the TUF implementation used for registries, so that one
key format serves both. Until M10 only first-party and developer-mode packages exist.

### 8.5 Registries use The Update Framework

A registry, organisational or public, serves packages as TUF targets. TUF's four top-level roles each sign their own
metadata with expiry dates: **root** (which keys sign for which roles, with thresholds), **targets** (the files clients
may install, with hashes and lengths, able to delegate), **snapshot** (a consistent view of all metadata versions) and
**timestamp** (the frequently re-signed entry point) ([TUF metadata](https://theupdateframework.io/docs/metadata/)).
plainkeep uses them as published, without inventing a signing protocol:

- **One delegated targets role per publisher namespace** (`org.example.*` delegated to Example Studio's keys). A
  publisher can sign only its own namespace; `org.plainkeep.*` is delegated to the plainkeep project's keys only.
- **A module release is a target** `<namespace>/<name>/<version>.pkm.tar` whose TUF custom metadata carries the
  manifest digest, the artifact digest, the `api` range and the world. A client checks that the downloaded archive's
  `module.json` and `component.wasm` digests equal them.
- **Clients follow TUF's update workflow** (timestamp, then snapshot, then targets and delegations, each checked for
  signature thresholds, versions and expiry), which gives rollback and freeze protection: a registry or mirror cannot
  serve an older or stale set of releases as current.
- **Revoked releases** are removed from targets; a device that sees a locked artifact disappear from its registry's
  targets reports it and suspends the module (a security suspension, §4.1).

The public registry is M10. The organisational registry MAY run earlier with the same metadata.

### 8.6 Re-authorisation

A grant is pinned ([Policy §3](policy-1.md)); these changes make it stale, suspend the module and require a new
preview and approval (`module-grant-stale`):

| Change | Why |
|---|---|
| Requested capabilities grow, or `writes` rises | More authority |
| The executable artifact's digest changes | Different code |
| A provider binding or a provider's configuration digest changes (endpoint, model, locality) | Different destination or behaviour |
| Relevant type behaviour or contract changes: a type note's content hash whose behaviour keys the module acts on, a contract digest or binding it writes through, a pack lock entry it relies on | The same code now has a different effect ([Contracts §7](../spec/pkf-0.18-contracts.md)) |
| Egress scope changes: a rule that would now allow or withhold data the module's remote providers receive | Different disclosure |
| The Core API major version or a WIT package major version changes | Different contract |
| The publisher key that signed the release changes | Different author |

Capability reductions, a version change with identical artifact digest (re-packaging) and limit reductions do not
need re-approval; they are recorded.

### 8.7 Compatibility

- Core API 1 serves `plainkeep:host@1.x` and `plainkeep:module@1.x`. A component built against 1.k runs on a host
  serving 1.m for any m ≥ k; items added in a minor carry `@since(version = 1.m.0)` and a component cannot use them
  against an older host.
- A breaking change is a new major package (`plainkeep:host@2.0.0`). A host serves the previous major for at least 12
  months after the next major ships, and the preview of a module on an old major says so.
- A module SDK release never changes how an unmodified vault is read ([Application API §7](application-api-1.md)).
- Extending the WIT follows the proposal process ([Conformance §8](../spec/pkf-0.18-conformance.md)): a fixture that
  needs the new item, a first implementation behind `@unstable(feature = …)`, then `@since`.

### 8.8 Products are compositions

A product is Core plus a module set plus a host, never a fork of the write engine
([Core r18 §14](core-r18.md)). The worked products in `products/` each list their modules and grants; the composition
test (M4) is that pronto and the design collection run on the public interfaces of this document and of
[Application API 1](application-api-1.md) without changes to the kernel.

| Product | Composition |
|---|---|
| Plainkeep CLI | Core, filesystem adapter, query, types, command catalog |
| Desktop knowledge app | Core, editor, graph, views, search, optional live client |
| Pronto | Core, `agent` pack, bundle recognition, projection bridges (`interop` host bridge), evaluations |
| Design collection | Core, asset pack, thumbnail service, palette processor (§9.6), gallery view, capture |
| Bookmarks | Core, bookmark contract, web capture, tagging, smart collections |
| Research library | Core, bibliography pack, PDF extraction, annotations, citation operations |
| Organisation wiki | Core, knowledge, access policy, review, publishing, live collaboration |
| Personal node | Core, scheduler, replication, backup, authenticated surfaces |
| Hosted service | Core, PostgreSQL/object adapter, service policy, live authority, bounded workers |

## 9. Developer experience and testing

### 9.1 The goal

A developer who did not design Core builds, tests, packages and uses a module **without learning the SQLite schema,
the lease protocol or the permission evaluator**. If they must, the abstraction has failed. This is tested twice:
the M2–M3 investigation (a Wasm module written by an unfamiliar developer) and the M10 exit criterion (an independent
developer builds and distributes a useful module that passes capability, resource and interoperability tests). Each
run records the questions the developer had to ask; any question about Core internals is a defect against this
document or the SDK.

### 9.2 The SDK kit

| Piece | What it does |
|---|---|
| `wit/` | The two WIT packages of §5.3, vendored by module projects |
| Templates | `processor` and `importer` project templates (Rust; JavaScript through jco and Python through componentize-py are `staged`), each with a manifest, one fixture and a passing test |
| View example | A sandboxed `view` that renders a gallery presentation, and the same view as a declarative saved view, to show when no code is needed |
| Mock host | A Wasmtime host implementing `plainkeep:host@1.0.0` over an in-memory snapshot built from a fixture folder; explicit grants; virtual clock; the per-call budgets of §5.4; a JSONL transcript of every host call with its grant decision; staged changes recorded, never committed |
| Fixture runner | Runs `fixtures/` (§9.3) in the mock host and against a real engine through the kit's runner protocol ([Conformance §5](../spec/pkf-0.18-conformance.md)); compares outputs byte for byte |
| Capability inspector | Reads a manifest and a real vault, without reading content: what the grant would cover (counts per folder and type), which providers could receive data and under which egress rules, which interfaces resolve to what |
| Debugging harness | Runs a module locally against a copy of a vault in developer mode, with breakpoints in the guest (Wasmtime's debug support) and the transcript |
| `plainkeep module` commands | `new`, `build`, `test`, `inspect`, `pack`, `sign`, `run` (developer mode only) — wrappers over the pieces above; staged until the SDK ships |

### 9.3 Fixtures

A module package's `fixtures/` folder holds cases; the kit's `vectors/modules/` holds cases for every interface in
`org.plainkeep.iface.*`. A case is a folder:

```
fixtures/<case>/
  vault/                    input vault files (Markdown, assets), exactly as on disk
  case.json                 what to run and what to expect
  expected/
    derivations/<name>      expected derived artifact bytes
    changes.json            expected staged change sets, canonical JSON
    diagnostics.json        expected diagnostics (code, severity, target)
```

`case.json`:

```json
{
  "case": 1,
  "world": "processor",
  "call": {"export": "run", "inputs": ["Images/sunset.ppm"], "params": {"k": 3}},
  "grants": ["record.read", "asset.read", "derivation.write", "change.propose"],
  "expect": {
    "result": "ok",
    "host_calls_max": 64,
    "fuel_max": 1000000,
    "denied": [],
    "receipts": ["proposed"]
  }
}
```

`expect.result` is `ok`, `error:<host-error case>` or `trap:<class>` (`fuel`, `wall-time`, `memory`, `stack`,
`host-calls`, `host-time`, `payload`, `unreachable`). The runner:
1. builds the snapshot from `vault/` and grants exactly `grants`;
2. runs the call and compares result, staged changes, derivations and diagnostics byte for byte;
3. checks the budgets and that every denied capability is listed in `denied`;
4. **reruns with no grants** and requires that the module fails with `denied` or `withheld` and stages nothing;
5. **reruns after deleting rebuildable state** and requires identical outputs (§7.2);
6. **runs the removal test** (§4.3) where the case says `"removal": true`.

First-party modules run the same cases (§5.6).

### 9.4 Conformance vectors for interfaces

`vectors/modules/<interface>/` in the kit holds the cases every implementation of an interface passes, with the
interface's params schema and effects. Passing them is what "provides `org.plainkeep.iface.ocr@1`" means; a module
that declares an interface and fails its vectors is refused at activation in hosts that run vectors (hosted services
MUST, devices SHOULD).

### 9.5 Debugging and observability for module authors

The transcript records, per call: each host call with its arguments' sizes (never content), the grant decision, the
budget counters, and the outcome. Logs a module writes are captured with the egress filter applied (a remote-capable
instance's logs are as filtered as its other outputs) and capped at 64 KiB per call. A trap is reported with its class
and, in developer mode, the guest backtrace.

### 9.6 Walkthrough: a palette processor, end to end

The steps of Astra 13c §6.7, carried out for this document with the WIT of §5.3. Source and build files are in the
writer's scratch folder for this round and become the kit's `examples/palette/`.

**1. Declare the asset contract.** The module reads asset records through `org.plainkeep.contract.asset@1`
([Contracts](../spec/pkf-0.18-contracts.md)), so it works on any local type bound to that contract, whatever the type
is called. In 0.18 the asset contract is still a candidate ([Conventions §1](../spec/pkf-0.18-conventions.md)); this
walkthrough assumes it is published as a 1.x version. It reads one property, `colors`, and the asset's bytes. The manifest is §3.5.

**2. Implement a function over a bounded asset reader.** The guest (Rust, `wit-bindgen` 0.63.0) implements
`processing.run`. It opens each input through the snapshot handle it was passed, reads the asset in 1 MiB chunks
through `byte-reader`, and computes a deterministic palette (a 4-bit-per-channel histogram, the `k` largest buckets,
ties broken by bucket index). The core of it:

```rust
wit_bindgen::generate!({ world: "processor", path: "../wit", generate_all });

impl processing::Guest for Palette {
    fn run(job: &Job, base: &Snapshot, inputs: Vec<RecordRef>, params: String)
        -> Result<processing::Processed, HostError> {
        let k = param_k(&params).unwrap_or(5).clamp(1, 16);
        let changes = staging::open(base, "Palette from image pixels")?;
        let (mut derived, mut receipts) = (Vec::new(), Vec::new());
        for input in &inputs {
            if job.cancelled() { return Err(HostError::Cancelled); }
            let view = base.open(input)?;
            let reader = view.asset()?;                        // asset.read
            let mut bytes = Vec::new();
            loop {
                let chunk = reader.read(1 << 20)?;
                if chunk.is_empty() { break; }
                bytes.extend_from_slice(&chunk);
            }
            let colours = palette(&decode(&bytes)?, k as usize);
            // A derived artifact: rebuildable; the host keys it and records provenance.
            let w = derivations::begin("palette", "application/json",
                &[DerivationInput { ref_: input.clone(), digest: reader.digest(), selector: None }])?;
            w.write(json(&colours).as_bytes())?;
            derived.push(w.finish()?);
            // A proposed property: portable only once a person accepts it.
            let prior = view.properties(&["colors".into()])?.into_iter().next().map(|p| p.value);
            changes.patch(input, "colors", prior.as_ref(),
                &Value::Many(colours.iter().map(|c| Scalar::Text(c.clone())).collect()))?;
        }
        receipts.push(changes.submit(&format!("{}:colors", job.info().job_id))?);
        Ok(processing::Processed { derived, receipts, diagnostics: vec![] })
    }
}
```

The example decodes binary PPM so that it builds from the standard library alone; a real module adds a PNG and JPEG
decoder crate, which changes nothing at the interface.

**3. Return an artifact and a staged property update.** The palette is a derivation (`rebuildable`); the `colors`
value is a narrow `patch` with its prior value as precondition ([Operations §4](../spec/pkf-0.18-operations.md)),
submitted as a proposal because the manifest says `writes: propose`.

**4. Build.** `cargo build --release --target wasm32-wasip2` produced a 119,044-byte component
(`sha256:3a48973877527eafe85efe99cd1442e83362adc2a7a1718a61b6ef24d0851c7e`). Its decoded imports are the
`plainkeep:host` interfaces it uses (types, snapshot, derivations, staging, jobs, events) plus Rust's standard WASI
imports (`wasi:cli/*`, `wasi:io/*`, `wasi:clocks/monotonic-clock`); it imports no `providers`, `state`, `clock`,
filesystem or sockets. Importing fewer interfaces than the world allows is normal and grants nothing either way.

**5. Run in a simulated host with no grants, then with grants.** A mock host on wasmtime 51.0.0 (fuel metering, a
512 KiB stack limit, a 128 MiB memory limit, a call hook counting host calls, WASI with no preopens, environment or
sockets) ran three cases on a 64×48 test image with three colour regions:

| Case | Result | Fuel | Host calls | Transcript |
|---|---|---|---|---|
| No grants | `HostError::Denied("capability change.propose not granted")`; nothing staged | 19,768 | 3 | `change.propose … -> denied` |
| `record.read`, `asset.read`, `derivation.write`, `change.propose` | 1 derivation `{"colors":["#f28c28","#fae3c6","#1d3557"]}` with 1 declared input; 1 receipt, outcome `proposed`; staged `patch Images/sunset.ppm colors prior=None next=[3 colours]` | 606,658 | 27 | each grant `ok`, `submit key=j_fixture:colors edits=1` |
| Same grants, fuel budget 100,000 | Trap: out of fuel, inside the pixel decoder; nothing staged | 100,000 | 8 | reads `ok`, then the trap |

Compiling the component took 40 ms. The mock host is a reduced version of §9.2's (no transcript file, fixed fixture,
no runner); the full mock host and runner are `staged` for M2–M3.

**6. Preview the capabilities a real vault requires.** The capability inspector, on a vault, reports for this
manifest: "reads `colors` and image bytes of N asset records bound to `org.plainkeep.contract.asset@1` (in folders
…); writes nothing directly; proposes `colors`; no providers; no network; no state; derived palettes are rebuildable
(about N × 60 bytes)". `staged`.

**7. Package one artifact.** `plainkeep module pack` writes `module.json`, `component.wasm`, `fixtures/`, `LICENSE`,
`checksums` and, with `sign`, `signatures/`; or one `org.example.image-palette-1.2.0.pkm.tar`.

**8. Use it.** On a laptop, a node or a hosted runtime the same package goes through §4: authenticate, validate,
resolve (`org.plainkeep.contract.asset@1` must be installed), preview, install, grant, activate. Triggered by
`asset.created`, it proposes colours for every new image; the person accepts some proposals in the review queue; the
accepted `colors` values are ordinary list properties in the asset records. Uninstalling the module deletes the cached
palettes and leaves every accepted `colors` value: the removal test of §4.3.

### 9.7 Diagnostics this document owns

Effect: **refuse** — the action is not taken; **hold** — it waits for a person or a condition; **report** — it is
reported and nothing stops.

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `module-manifest-invalid` | error | refuse | `module.json` fails the schema of §3.3 or a check of §3.4; `details.rule` names it |
| `module-artifact-unverified` | error | refuse | A checksum, signature, TUF chain or the lock's artifact digest does not match the bytes |
| `module-api-incompatible` | error | refuse | The manifest's `api` range or the component's WIT package versions are not served by this host |
| `module-capability-unresolved` | error | hold | A required interface has no qualifying active provider (§6.2) |
| `module-capability-ambiguous` | warning | hold | Several providers qualify and none is bound; a person or policy must choose |
| `module-capability-cycle` | error | refuse | Interface dependencies form a cycle |
| `module-grant-stale` | warning | hold | A re-authorisation trigger fired (§8.6); the module is suspended until approved again |
| `module-inactive` | warning | hold | A call or trigger reached a module that is installed but not active, or suspended |
| `module-budget-exceeded` | error | refuse | A per-call or per-module limit stopped the call; `details.budget` is a `budget-kind` (§5.3) |
| `module-trapped` | error | refuse | The component trapped (panic, unreachable, stack overflow, instantiation failure); `details.class` classifies it |
| `module-state-misclassified` | error | report | The rebuild test found a `rebuildable` output that changed after rebuild, or a portable output written as module state (§7.2) |
| `module-events-dropped` | warning | report | The module's event queue overflowed and it was paused; it resumes with `resync` (§4.5) |
| `module-request-conflict` | warning | report | Module requests from different copies conflict; deny on conflict applied (§3.6) |
