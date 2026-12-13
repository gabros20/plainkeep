---
doc: pkf-0.18-contracts
title: "PKF 0.18 · Contracts"
kind: spec
status: current
date: 2026-12-13
---
# PKF 0.18 · Contracts

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **New in 0.18**; takes over the library, its lock, the starter catalogue and three-way upgrades from [Types 0.16 §10](pkf-0.16-types.md), and the deferred application contracts of Types 0.16 §10.5

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Types](pkf-0.18-types.md) · [Records](pkf-0.18-records.md) · [Files](pkf-0.18-files.md) · [Query](pkf-0.18-query.md) · [Operations](pkf-0.18-operations.md) · [Conventions](pkf-0.18-conventions.md) · [Hosts](pkf-0.18-hosts.md) · [Storage](pkf-0.18-storage.md) · [Conformance](pkf-0.18-conformance.md)

A type is the vault owner's own schema: its property names, statuses and folders are theirs to change ([Types](pkf-0.18-types.md)).
An application that wants to read or write "tasks" or "bookmarks" in any vault cannot depend on one owner's names. This
part defines what it can depend on instead: a **contract**, a small, versioned, immutable interface; a **binding**, which
maps one local type onto a contract; how bindings are found and resolved; how a program reads and writes records through a
contract without knowing their local names; what happens when a contract's names collide with the vault's; and **packs**,
the passive, versioned distributions that install types, templates, contracts, bindings and views, with the lock that
records what they installed and the migrations that move records between type versions. It ends with compatibility with
mdbase's data contracts. It carries one claim, `contracts` (§10).

It depends on [Types](pkf-0.18-types.md), and through it on [Files](pkf-0.18-files.md) and
[Records](pkf-0.18-records.md). The key words MUST, SHOULD and MAY follow RFC 2119.

## 1. Scope

**Three things, three owners.** A property name means three different things, and each has one rule
([Types §4](pkf-0.18-types.md)):

| Layer | Question | Owner |
|---|---|---|
| Physical compatibility | How is the value stored, and how do hosts show it? | Types §4: one physical class per name |
| Type-local constraints | Which values are valid for records of this type? | Types: each type decides |
| Contract semantics | What may another application rely on? | This part: a contract field, reached through a binding |

A contract never gives meaning to a property name. It gives meaning to **contract fields**, and a binding says, for one
type, which property (or which computed value) supplies each field. Two types may implement one contract with entirely
different names and vocabularies, and a third-party reader sees the same contract view from both (§5.6).

**Contracts are passive.** A contract, a binding or a pack is data. Installing one runs no code, grants no permission and
enables no software. Implementing a contract says what a type's records can mean; it never says who may read or change
them ([Operations §9](pkf-0.18-operations.md), [Policy](../engine/policy-1.md)).

**Offline and pinned.** Everything this part reads is in the vault. Nothing here fetches from a network; a contract the
vault lacks is missing, not downloaded. Every installed contract is pinned by digest in the lock (§7.4), so the meaning a
binding relies on cannot change underneath it.

**Not in 0.18 (cut list).** These are deliberately not part of the first contract specification, and nothing here may be
read as allowing them:

- **Schema inheritance**: a contract never extends another contract, and a type never extends another type
  ([Types §1](pkf-0.18-types.md)). Shared meaning is expressed by implementing several contracts.
- **Executable type definitions**: no type, contract, binding, pack or migration contains code, an expression language or
  a reference to a program that computes values.
- **Arbitrary bidirectional transforms**: a binding maps a field directly, through a finite table of values (§3.3), from a
  fixed list of computed values, or to a constant. String templates, arithmetic, unit conversion, splitting, joining and
  nested paths are not mappings. Cambria-style lenses are watched for a later version.
- **Event and action contracts**: only `record` contracts are read (§2.5).
- **Nested contract fields**: a contract's fields are the top-level properties of its record schema; a binding never
  addresses inside a value.

**Terms used in this part.**

| Term | Meaning |
|---|---|
| Contract | An immutable JSON artifact naming a versioned interface: an id, a version, a record schema and the PKF datatype of each field (§2) |
| Contract id, contract version | A namespaced id (`org.plainkeep.contract.task`) and a SemVer 2.0.0 version (`1.0.0`) (§2.4) |
| Contract field | A top-level property of a contract's record schema |
| Contract digest | The interoperable identity of a contract's meaning, computed as mdbase computes it (§2.3) |
| Artifact hash | The raw hash of a contract file's bytes ([Files App. C1](pkf-0.18-files.md)), pinned in the lock (§2.3) |
| Version requirement | A range of contract versions a binding accepts (`^1.0.0`) (§2.4) |
| Binding | A JSON file mapping one local type's properties to one contract's fields (§3) |
| Source | What supplies one contract field in a binding: a property, a property with a value map, a computed value or a constant (§3.3) |
| Member | A record a contract reaches through an active binding of its type (§4.3) |
| Contract view | The JSON object a member presents through one contract (§4.4) |
| Pack | A passive, versioned distribution of types, templates, contracts, bindings, views and migrations (§7) |
| Seed resource, pinned resource | A pack resource that belongs to the vault once installed; one that stays immutable and pinned (§7.2) |
| Lock | `plainkeep/packs/lock.json`: what packs installed, which contracts are pinned, which versions bindings resolved to (§7.4) |
| Migration | A list of [Types §9](pkf-0.18-types.md) steps that moves records of a type from one version to another, applied by a plan (§8) |

## 2. Contracts

### 2.1 Turning contracts on

The manifest's `features` list enables contracts with `contracts` (or `contracts@0.18`; [Files §4](pkf-0.18-files.md)).
It requires `types`. Enabling it is an activation, previewed with Operations' checks
([Operations §5](pkf-0.18-operations.md)) and needing the person's consent; installing a pack that ships a contract or a
binding enables it in the same preview (§7.6). The preview lists every contract artifact in `plainkeep/contracts/`
with the result of its checks, every binding in `plainkeep/bindings/` with its resolution (§4), every type that becomes a
contract implementation, and, per contract, how many records become members.

Without `contracts`, the files under `plainkeep/contracts/`, `plainkeep/bindings/` and `plainkeep/packs/` are kept as
found and mean nothing; a type note's `implements` is kept and has no effect. A manifest that lists `contracts` without
`types` keeps contracts inert and reports `contracts-without-types`.

**Write fence.** An implementation that does not implement `contracts` MUST NOT write a contract artifact, a binding or
the lock, MUST NOT install, upgrade or remove a pack, and MUST NOT run a migration (§8). It MAY edit records of types that
implement contracts under [Types](pkf-0.18-types.md) and [Operations](pkf-0.18-operations.md): contract views are derived
from those records, never stored, so such an edit cannot corrupt them.

### 2.2 The artifact

A contract is one UTF-8 JSON file at **`plainkeep/contracts/<id>/<version>.json`**, where `<id>` is the contract id and
`<version>` its version, exactly as in the file. It is a PKF JSON file ([Files App. C7](pkf-0.18-files.md)); unlike other
PKF JSON files it is never rewritten (§2.3).

The artifact **is the frontmatter object of an mdbase data contract** with its schemas inline, plus one `x-` member for
PKF: the same members mean the same things, so an mdbase contract converts into a PKF artifact, and back, without changing
its digest (§9) ([mdbase 0.3, chapter 05A, "Contract Files" and "Stable Digests"](https://mdbase.dev/spec/)).

| Member | Required | Meaning |
|---|---|---|
| `kind` | yes | `"mdbase.contract"` |
| `contract_type` | yes | `"record"`. Other values are kept inert (§2.5) |
| `id` | yes | The contract id (§2.4) |
| `version` | yes | The contract version (§2.4) |
| `name` | yes | A name for people, 1 to 200 characters |
| `description` | no | One or two sentences for people |
| `record_schema` | yes | `{"dialect": "json-schema-2020-12", "value": <schema>}`: the JSON Schema 2020-12 that every contract view MUST satisfy |
| `binding_schema` | no | `{"dialect": "json-schema-2020-12", "value": <schema>}`: the schema a binding's `binding` member MUST satisfy (§3.1). Absent: a binding has no `binding` member, or an empty one |
| `x-pkf` | yes | PKF's description of the fields: `{"format": 1, "fields": {...}, "documentation": "..."}` |
| other `x-…` | no | A publisher's own data. No meaning for discovery, digests or authority |

**The record schema** MUST be a JSON Schema 2020-12 object schema (`"type": "object"`) whose top-level `properties` are the
contract fields. It SHOULD set `"additionalProperties": false`, so a view with a field the contract does not define is
invalid. It MUST be self-contained: a `$ref` may point only inside the same schema (`#/$defs/...`); any other reference,
including mdbase's `ref` storage form, is `contract-invalid` (reason `external-ref`), because an installed contract never
depends on a file or a network location outside its own bytes (§9.2 says how an mdbase `ref` is resolved on import).
Cardinality is expressed by the schema: a field in `required` occurs exactly once; an optional scalar field at most once;
an array field any number of times.

**Numbers.** Every number in an artifact MUST be an integer of magnitude at most 2^53 − 1, so that every implementation
parses it identically and its canonical form (§2.3) is unambiguous. A fractional bound such as `"maximum": 0.5` is
`contract-invalid` (reason `number`); a contract that needs one states the constraint in a pattern or in `meaning`.

**`x-pkf`.**

| Member | Required | Meaning |
|---|---|---|
| `format` | yes | `1` |
| `fields` | yes | One entry per contract field: its keys MUST equal the keys of the record schema's top-level `properties` (`contract-invalid`, reason `fields`) |
| `fields.<f>.datatype` | yes | The field's PKF datatype (below) |
| `fields.<f>.target` | no | For `link` and `links`: `{"contract": <id>, "version": <requirement>}` that the linked records are expected to implement. Absent: any record |
| `fields.<f>.meaning` | no | What the field means, in one sentence |
| `documentation` | no | Longer Markdown text for people: what the contract is for, its semantics, what applications may assume. mdbase keeps this as the contract file's body |

**Field datatypes** are the [Types §4](pkf-0.18-types.md) datatypes without their parameters, plus two that exist only in
contracts. The record schema gives the precise constraint (enum values, bounds, patterns); the datatype says which local
datatypes can supply the field (§3.4). The JSON type of the field's schema MUST agree (`contract-invalid`, reason
`field-datatype`):

| Field datatype | JSON type in the record schema | Notes |
|---|---|---|
| `text` | string | |
| `number` | number or integer | |
| `boolean` | boolean | |
| `date`, `datetime` | string | The forms of [Types §4](pkf-0.18-types.md) |
| `temporal` | string | Contract only: a `date` or a `datetime` |
| `url`, `email` | string | |
| `enum` | the record schema's `enum` | The values are the record schema's `enum` list |
| `set`, `list` | array | `set`: items unique |
| `link` | string | The stored spelling of one link ([Files §9](pkf-0.18-files.md)) |
| `links` | array of strings | |
| `file` | string | A link to an asset or a root reference ([Files §10](pkf-0.18-files.md)) |
| `structured` | any | Contract only: a value no flat property holds (an array of objects). Only a convention's computed value can supply it (§3.3) |

### 2.3 Identity: the contract digest and the artifact hash

A contract has two identities, for two purposes.

**The contract digest** identifies its meaning across systems. It is computed exactly as mdbase computes it
([mdbase 0.3, chapter 05A, "Stable Digests"](https://mdbase.dev/spec/)): take the object

```text
{"kind": …, "contract_type": …, "id": …, "version": …, "record_schema": <the schema value>, "binding_schema": <the schema value>}
```

with `binding_schema` omitted when the artifact has none, and with each schema member holding the **schema itself**, not its
`{"dialect", "value"}` wrapper; serialise it with RFC 8785 (the JSON Canonicalization Scheme); the digest is `sha256:`
followed by the 64 lowercase hexadecimal digits of the SHA-256 of those bytes. `name`, `description`, `x-pkf` and every
other `x-` member are left out, so editing documentation never changes the digest. Two artifacts with the same id and
version and different digests are `contract-conflict`: neither is used until a person removes one.

Verified: the published `mdbase.contact` 1.0.0, converted to this form (§9.2), gives
`sha256:49cfe15403dfc741a693e89a2f4d2857de306f391d02cb03e67bfaf0aa1d6b0d`, the digest mdbase publishes for it; the same
holds for `mdbase.person` 2.0.0 (`sha256:f16c462a1fd422f44ed055002f8476ec53c164107647fec782aeb74adeab2f9d`). The scripts
are in the kit's `vectors/contracts/digest/` (`staged`).

**The artifact hash** identifies its bytes: the raw hash of the file ([Files App. C1](pkf-0.18-files.md)), recorded in the
lock as `artifact` (§7.4). It pins the documentation too, so what a person approved is exactly what stays installed.

**Immutable.** An installed artifact is never edited, merged or rewritten, by plainkeep or by a pack upgrade. A new
meaning is a new version, installed beside the old one (§8.1). A file whose raw hash differs from the lock's `artifact`
is `contract-modified`: the contract is not used (its bindings resolve as if it were absent) until a person restores the
locked bytes or approves a lock update in a preview that shows both digests. A changed digest under the same id and
version is never approved: it is `contract-conflict`.

### 2.4 Ids, versions and requirements

**Contract id.** Lowercase ASCII letters, digits and `-`, in two or more segments separated by `.`, each segment starting
and ending with a letter or digit, at most 128 characters: `^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$`.
Ids are namespaced by reverse DNS ([Conformance §8](pkf-0.18-conformance.md) governs namespaces):

| Prefix | Owner |
|---|---|
| `org.plainkeep.` | The PKF project. Published only through the proposal process ([Conformance §8](pkf-0.18-conformance.md)) |
| `mdbase.` | The mdbase project; PKF uses its published contracts and never defines one under this prefix (§9.5) |
| `local.` | Development and private contracts in one vault. Never published, never shipped in a pack that declares a license |
| any other reverse-DNS name | Its domain's owner (`com.example.crm.contact`) |

**Contract version.** SemVer 2.0.0 without build metadata: `MAJOR.MINOR.PATCH`, optionally `-` and a pre-release, no
leading zeros. A publisher raises MAJOR for a change after which a view valid under the old version may be invalid, or a
field means something else; MINOR for an added optional field or a widened constraint; PATCH for documentation and
corrections that leave the digest's members unchanged in meaning.

**Version requirement.** A binding and a pack name the contract versions they accept with a requirement in mdbase's
portable grammar, a subset of npm's range syntax ([mdbase 0.3, chapter 05A, "Version Requirements"](https://mdbase.dev/spec/)):

| Form | Satisfied by |
|---|---|
| `1.4.2` or `=1.4.2` | exactly `1.4.2` |
| `^1.4.2` | `>=1.4.2 <2.0.0-0` |
| `^0.4.2` | `>=0.4.2 <0.5.0-0` |
| `^0.0.4` | `>=0.0.4 <0.0.5-0` |
| `~1.4.2` | `>=1.4.2 <1.5.0-0` |
| `>=1.2.0 <2.0.0` | every comparator (`>`, `>=`, `<`, `<=`, `=` directly followed by a version), separated by single spaces |

Versions compare by SemVer 2.0.0 precedence; a pre-release satisfies a requirement whenever it lies within its bounds (as in
mdbase, unlike npm). `x` wildcards, hyphen ranges, `||` alternatives and spaces inside a comparator are not requirements
(`binding-invalid` or `pack-invalid`, reason `requirement`). The shorthand `<id>@<major>` used in manifests and
examples, such as `org.plainkeep.contract.bookmark@1`, means the requirement `^<major>.0.0`.

### 2.5 Contract types

mdbase defines `record`, `event` and `action` contracts. PKF 0.18 reads **`record`** contracts only. An artifact of another
`contract_type` is kept byte for byte, appears in the lock if a pack installed it, and is otherwise inert
(`contract-type-unsupported`, info): no binding resolves to it, and nothing here grants or describes events or actions.

### 2.6 Checks

An artifact is checked when it is installed and whenever it is read. It is **registered** (usable by bindings) when it:

1. parses as a PKF JSON file and validates against the kit's `schemas/contract.schema.json` (§2.8);
2. lives at the path its `id` and `version` give;
3. has a record schema (and binding schema, when present) that is a valid JSON Schema 2020-12 document, self-contained,
   with integer numbers only;
4. has `x-pkf.fields` keys equal to the record schema's properties, each datatype agreeing with its JSON type;
5. has `contract_type` `record`;
6. does not conflict with another registered artifact of the same id and version.

A failure of 1–4 is `contract-invalid` with the reason (`json`, `schema`, `path`, `record-schema`, `binding-schema`,
`external-ref`, `number`, `fields`, `field-datatype`); 5 is `contract-type-unsupported`; 6 is `contract-conflict`. A file
under `plainkeep/contracts/` that is not registered is kept as found.

### 2.7 Example: the Bookmark contract

[Conventions §7](pkf-0.18-conventions.md) defines the fields and meaning of `org.plainkeep.contract.bookmark` 1.0.0. Its
artifact, shown with short lines (the file is the [Files App. C7](pkf-0.18-files.md) form of this value):

```json
{
  "contract_type": "record",
  "description": "A saved link to a resource, with what its owner noted about it.",
  "id": "org.plainkeep.contract.bookmark",
  "kind": "mdbase.contract",
  "name": "Bookmark",
  "record_schema": {
    "dialect": "json-schema-2020-12",
    "value": {
      "$schema": "https://json-schema.org/draft/2020-12/schema",
      "additionalProperties": false,
      "properties": {
        "collections": {"items": {"type": "string"}, "type": "array"},
        "excerpt": {"type": "string"},
        "favorite": {"type": "boolean"},
        "highlights": {
          "items": {
            "properties": {
              "anchor": {"type": "string"},
              "color": {"type": "string"},
              "created": {"type": "string"},
              "note": {"type": "string"},
              "selector": {"type": "string"},
              "text": {"minLength": 1, "type": "string"}
            },
            "required": ["text"],
            "type": "object"
          },
          "type": "array"
        },
        "note": {"type": "string"},
        "rating": {"maximum": 5, "minimum": 0, "type": "integer"},
        "saved": {
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\\.[0-9]{1,9})?)?(?:Z|[+-][0-9]{2}:[0-9]{2})?$",
          "type": "string"
        },
        "tags": {"items": {"type": "string"}, "type": "array"},
        "title": {"minLength": 1, "type": "string"},
        "url": {"format": "uri", "pattern": "^[A-Za-z][A-Za-z0-9+.-]*:[^\\s]+$", "type": "string"}
      },
      "required": ["title", "url"],
      "type": "object"
    }
  },
  "version": "1.0.0",
  "x-pkf": {
    "fields": {
      "collections": {"datatype": "links", "meaning": "The collections it belongs to by property"},
      "excerpt": {"datatype": "text", "meaning": "A captured excerpt or description"},
      "favorite": {"datatype": "boolean", "meaning": "Marked as a favourite"},
      "highlights": {"datatype": "structured", "meaning": "The owner's highlights, as the collection convention parses them"},
      "note": {"datatype": "text", "meaning": "The owner's own note"},
      "rating": {"datatype": "number", "meaning": "The owner's rating, an integer from 0 to 5"},
      "saved": {"datatype": "datetime", "meaning": "When it entered the vault"},
      "tags": {"datatype": "list", "meaning": "The owner's tags"},
      "title": {"datatype": "text", "meaning": "The title to show"},
      "url": {"datatype": "url", "meaning": "The resource the bookmark points to"}
    },
    "format": 1
  }
}
```

| Identity | Value |
|---|---|
| Contract digest | `sha256:ae3c94e3ec93579be41628e3db45152eb7688e552a15fc1898425c2fd8e16d7f` |
| Artifact hash (C7 bytes) | `d564b80ab2b7105e21809bd39d5b4115a171b07a45211fb387baabc189ef8d77` |

`highlights` is `structured`: no property can hold an array of objects, so only the `collection` convention's parser
supplies it (§3.3); an implementation without that convention leaves it out of the view. `rating` is an integer from 0 to 5
in the schema and `number` as a datatype, so any local `number` property supplies it and the schema rejects 4.5.

The `org.plainkeep.contract.task` 1.0.0 artifact, whose fields [Conventions §3](pkf-0.18-conventions.md) defines, has
contract digest `sha256:71aa16ca39e2814f95a15e19ad9cc25db2a12ae76a98fe18acc58a598a911688` and artifact hash `25c7e90bbc269090517e04d048df0973d5e81c374bdd7ce6496b350a054a3849`; it is shown in §5.6.
Both are `staged` until the kit publishes them through the proposal process.

### 2.8 JSON Schema for contract artifacts

The kit's `schemas/contract.schema.json`. It checks the shape of §2.2; the checks of §2.6 that need more than one file
(paths, conflicts) or a JSON Schema meta-validation of the embedded schemas are the implementation's.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://plainkeep.org/pkf/0.18/schemas/contract.schema.json",
  "title": "PKF 0.18 contract artifact",
  "type": "object",
  "required": ["kind", "contract_type", "id", "version", "name", "record_schema", "x-pkf"],
  "properties": {
    "kind": {"const": "mdbase.contract"},
    "contract_type": {"const": "record"},
    "id": {"$ref": "#/$defs/id"},
    "version": {"$ref": "#/$defs/semver"},
    "name": {"type": "string", "minLength": 1, "maxLength": 200},
    "description": {"type": "string"},
    "record_schema": {"$ref": "#/$defs/schema"},
    "binding_schema": {"$ref": "#/$defs/schema"},
    "x-pkf": {"$ref": "#/$defs/pkf"}
  },
  "patternProperties": {"^x-": true},
  "additionalProperties": false,
  "$defs": {
    "id": {
      "type": "string",
      "maxLength": 128,
      "pattern": "^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$"
    },
    "semver": {
      "type": "string",
      "maxLength": 64,
      "pattern": "^(?:0|[1-9][0-9]*)\\.(?:0|[1-9][0-9]*)\\.(?:0|[1-9][0-9]*)(?:-(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)(?:\\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*)?$"
    },
    "requirement": {
      "type": "string",
      "maxLength": 256,
      "pattern": "^(?:[=^~]?(?:0|[1-9][0-9]*)\\.(?:0|[1-9][0-9]*)\\.(?:0|[1-9][0-9]*)(?:-(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)(?:\\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*)?(?:\\+[0-9A-Za-z-]+(?:\\.[0-9A-Za-z-]+)*)?|(?:>=|<=|>|<|=)(?:0|[1-9][0-9]*)\\.(?:0|[1-9][0-9]*)\\.(?:0|[1-9][0-9]*)(?:-(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)(?:\\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*)?(?:\\+[0-9A-Za-z-]+(?:\\.[0-9A-Za-z-]+)*)?(?: (?:>=|<=|>|<|=)(?:0|[1-9][0-9]*)\\.(?:0|[1-9][0-9]*)\\.(?:0|[1-9][0-9]*)(?:-(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)(?:\\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*)?(?:\\+[0-9A-Za-z-]+(?:\\.[0-9A-Za-z-]+)*)?)*)$"
    },
    "schema": {
      "type": "object",
      "required": ["dialect", "value"],
      "properties": {"dialect": {"const": "json-schema-2020-12"}, "value": {"type": "object"}},
      "additionalProperties": false
    },
    "pkf": {
      "type": "object",
      "required": ["format", "fields"],
      "properties": {
        "format": {"const": 1},
        "fields": {
          "type": "object",
          "propertyNames": {"pattern": "^[A-Za-z][A-Za-z0-9_]{0,63}$"},
          "additionalProperties": {"$ref": "#/$defs/field"}
        },
        "documentation": {"type": "string"}
      },
      "additionalProperties": false
    },
    "field": {
      "type": "object",
      "required": ["datatype"],
      "properties": {
        "datatype": {
          "enum": [
            "text",
            "number",
            "boolean",
            "date",
            "datetime",
            "temporal",
            "url",
            "email",
            "enum",
            "set",
            "list",
            "link",
            "links",
            "file",
            "structured"
          ]
        },
        "target": {
          "type": "object",
          "required": ["contract"],
          "properties": {"contract": {"$ref": "#/$defs/id"}, "version": {"$ref": "#/$defs/requirement"}},
          "additionalProperties": false
        },
        "meaning": {"type": "string"}
      },
      "additionalProperties": false
    }
  }
}
```

## 3. Bindings

### 3.1 The binding file

A binding is one UTF-8 JSON file at **`plainkeep/bindings/<name>.json`**, a PKF JSON file
([Files App. C7](pkf-0.18-files.md)). Unlike a contract it belongs to the vault: a person or a program may edit it through
[Operations](pkf-0.18-operations.md), and a pack's binding is a seed (§7.2).

| Member | Required | Meaning |
|---|---|---|
| `pkf_binding` | yes | The binding format version, `1` |
| `name` | yes | The binding's name, equal to the file name without `.json`: lowercase ASCII letters, digits, `.`, `_`, `-`, 1 to 64 characters, starting and ending with a letter or digit |
| `type` | yes | The `name` of the local type it maps ([Types §3](pkf-0.18-types.md)) |
| `type_version` | no | The type version it was written against ([Types §9](pkf-0.18-types.md)) |
| `contract` | yes | The contract id |
| `version` | yes | A version requirement (§2.4) |
| `kinds` | no | The kinds of the type whose records are members. Absent: every record of the type, with or without a kind |
| `fields` | yes | Contract field → source (§3.3). Fields not listed are not supplied |
| `binding` | no | The contract-defined policy, validated against the contract's `binding_schema`. Absent means `{}` |
| `description` | no | Text for people |
| `x-…` | no | A tool's own data; no meaning here |

A member not in this table is `binding-invalid` (reason `schema`).

### 3.2 Activation: both sides agree

A binding is **listed** when the type note named by its `type` lists its `name` in `implements`
([Types §3](pkf-0.18-types.md)). It is **active** when it is listed, the type note is active and not held
([Types §5](pkf-0.18-types.md)), the binding passes its checks (§3.5), and its contract resolves (§4.2).

- A binding file no type note lists, or listed by a type note other than the one its `type` names, is not active
  (`binding-unlisted`, info). Neither side alone makes a type implement a contract: a stray file never changes what records
  mean, and a type note cannot claim a mapping it does not have.
- A type has **at most one listed binding per contract id**. Two are `binding-duplicate`: both are inactive until a person
  removes one (no binding is chosen for them).
- A type may implement **any number of contracts**, each through its own binding.
- With `kinds`, only records whose persisted `kind` is listed are members. Every listed kind MUST be one of the type's kinds
  (`binding-invalid`, reason `kinds`).

### 3.3 Sources

Each entry of `fields` maps one contract field to one source:

| Source | Form | Reads | Writable through the contract |
|---|---|---|---|
| **Property** | `"due_on"`, or `{"property": "due_on"}` | The record's persisted value of that property, as projected ([Types §6](pkf-0.18-types.md)) | When the datatypes are compatible (§3.4) and the property is mapped by no other field of this binding |
| **Value map** | `{"property": "status", "values": {"inbox": "open", "done": "done"}}` | The property's text value (or each list item) replaced by its entry in `values`; a value with no entry leaves the field out (`contract-value-unmapped`) | Per contract value: writable when exactly one local value maps to it (§5.2) |
| **Computed** | `{"computed": "<what>"}` | A value plainkeep computes (below) | Only `title` (at creation) and `body`; every other computed value is read-only |
| **Constant** | `{"const": "individual"}` | The constant, for every member | Never |

A property source MUST NOT name a key starting with `_` ([Files §5](pkf-0.18-files.md)), `id`, `type` or `type_version`
(use the computed values for the first two), or a property the type does not declare, except the core keys `kind`,
`status`, `tags`, `aliases`, `description`, `created` and `updated` (`binding-invalid`, reason `property`). `kind` and
`status` have the datatype `enum` (the type's kinds; the statuses applicable to the record's kind,
[Types §3](pkf-0.18-types.md)); `tags` and `aliases` `list`; `description` `text`; `created` and `updated` are read-only and
have the datatype `temporal`.

A value map's keys are local values and its values are contract scalars (text, number or boolean). It may be used only on a
property whose datatype is `text`, `enum`, `set` or `list`; with `enum` and `set`, every key MUST be a declared value of the
local type, and with an `enum` contract field every map value MUST be one of the contract's values (`binding-invalid`,
reason `values`). A value map is a finite table, not a transform: nothing else is computed.

**Computed values.**

| `computed` | Value | Datatype |
|---|---|---|
| `title` | The record's title ([Files §5](pkf-0.18-files.md)) | `text` |
| `path` | The vault-relative path | `text` |
| `id` | The record id, when it has one ([Records §4](pkf-0.18-records.md)) | `text` |
| `type` | The type name | `text` |
| `effective_status` | The effective status: the persisted status, else the display default ([Types §5](pkf-0.18-types.md)) | `text` |
| `body` | The body, as stored, with CRLF and lone CR as LF | `text` |
| `lead` | The record's own text before its first section: when the body begins (after empty lines) with a level-1 heading, the own text of that heading; otherwise the text before the first heading; normalised as own text is ([Files §11](pkf-0.18-files.md)) | `text` |
| `section` (with `heading`) | The own text of the one level-2 heading that matches `heading` by [Files §11](pkf-0.18-files.md)'s heading matching; none or several leave the field out | `text` |
| `inverse` (with `name`) | The computed inverse `name` of the type ([Types §5](pkf-0.18-types.md)): the links to the records whose forward property names this one, as `[[path]]` links | `links` |
| `convention` (with `name`) | A value a convention computes from the record, named by that convention (`collection.highlights`, [Conventions §7](pkf-0.18-conventions.md)). An implementation that does not implement the convention leaves the field out (`contract-field-unavailable`) | the contract field's |

An empty `body`, `lead` or `section` leaves the field out. `effective_status` is the one place a display value enters a
contract view; like every effective value it never drives an effect ([Types §5](pkf-0.18-types.md)).

### 3.4 Datatype compatibility

A property or value-map source is checked against the contract field's datatype, using the datatype of the property for
the type ([Types §4](pkf-0.18-types.md)). A pair is **compatible** (the field is readable and, subject to §3.3, writable),
**read-only** (readable, never writable), or **incompatible** (the field is left unmapped; `binding-field-incompatible`):

| Contract field | Compatible local datatypes | Read-only local datatypes |
|---|---|---|
| `text` | `text`, `enum` | `url`, `email`, `link`, `file`, `date`, `datetime` |
| `number` | `number` | |
| `boolean` | `boolean` | |
| `date` | `date` | |
| `datetime` | `datetime` | |
| `temporal` | `date`, `datetime` | |
| `url` | `url`, `text` | |
| `email` | `email`, `text` | |
| `enum` | `enum`, `text` | |
| `set` | `set`, `list` | |
| `list` | `list`, `set` | |
| `link` | `link(t)` | |
| `links` | `links(t)` | |
| `file` | `file` | |
| `structured` | (none: only a `convention` source) | |

The read-only pairs are lossy in the write direction: any text is a valid contract `text`, but not a valid URL or link, and
a link's stored spelling is not a name. Compatible pairs are lossless for every value that is valid on both sides; every
value written through a contract is still validated by the local type (§5.3), so `"2026-12-20T09:00"` written to a
`temporal` field mapped to a local `date` is refused as an introduced fault, not converted. A value-map source's
compatibility is that of the property's datatype against `text` or `enum`.

Every field in the record schema's `required` MUST be mapped by a source that is not incompatible
(`binding-required-unmapped`: the binding is inactive). An optional field may be left unmapped; it is then absent from every
view.

### 3.5 Checks

A binding is checked when it, its type note or its contract changes. It **passes** when:

1. it parses and validates against the kit's `schemas/binding.schema.json` (§3.8), and its `name` equals its file name;
2. every key of `fields` is a field of the resolved contract (`binding-invalid`, reason `field-unknown`);
3. every source is allowed (§3.3) and every `binding.kinds` entry is a kind of the type;
4. every `const` value is valid for its field's schema (reason `const`);
5. `binding`, or `{}`, validates against the contract's `binding_schema`; with no `binding_schema`, `binding` is absent or
   empty (reason `binding-values`), as mdbase requires ([mdbase 0.3, chapter 05A, "Type Implementations"](https://mdbase.dev/spec/));
6. every required contract field is mapped (`binding-required-unmapped`).

Warnings that leave it active: an incompatible optional field (`binding-field-incompatible`, the field is unmapped); a
`type_version` different from the type's current `version` (`binding-type-version`: written against another version of
the type, so a person should confirm it still means what it says). Info: the binding's read-only fields with the reason
each is read-only (`binding-field-read-only`), shown in previews so a person sees what applications can change.

### 3.6 The binding digest

A binding's **binding digest** is `sha256:` followed by the lowercase hexadecimal SHA-256 of the binding's value in RFC 8785
canonical form (for the values a binding holds, the canonical JSON of [Files App. C](pkf-0.18-files.md)). It identifies the
mapping independently of formatting. The lock records it (§7.4), and [Records §4](pkf-0.18-records.md) composes it, with
the contract digest of the version it resolved to and the type's schema digest ([Types §6](pkf-0.18-types.md)), into a
record's interpretation digest.

### 3.7 Examples

**A `reference` type implements Bookmark.** The vault keeps saved links as `reference` records with its own names
(`source_url`, `saved`), kinds `bookmark`, `article`, `video` and `book`. Books are not bookmarks, so the binding is
limited by `kinds`. Its type note is shown in §7.10.

```json
{
  "contract": "org.plainkeep.contract.bookmark",
  "fields": {
    "excerpt": {"computed": "section", "heading": "Excerpt"},
    "favorite": "favorite",
    "highlights": {"computed": "convention", "name": "collection.highlights"},
    "note": {"computed": "lead"},
    "rating": "rating",
    "saved": "saved",
    "tags": "tags",
    "title": {"computed": "title"},
    "url": "source_url"
  },
  "kinds": ["bookmark", "article", "video"],
  "name": "reference-bookmark",
  "pkf_binding": 1,
  "type": "reference",
  "type_version": 2,
  "version": "^1.0.0"
}
```

Binding digest `sha256:a944d1bacb4a3e4da42ff202493611fb9cd507b4c961d06db200a1f91385a48d`. `title` is computed (read-only after creation), `excerpt` and `note`
come from the body (read-only), `highlights` from the `collection` convention, the rest are compatible direct mappings.

**Two types implement Contact.** `mdbase.contact` 1.0.0 is mdbase's published contract (§9.5): `name` required; `kind`
one of `individual`, `organisation`, `group`; `primary_email`, `primary_phone`, `organisation`, `birthday` optional; no
other fields. A vault has `person` records, named by the person's name, and `lead` records from a sales pipeline, named by
a deal and holding the contact's name in a property:

```json
{
  "contract": "mdbase.contact",
  "fields": {
    "birthday": "birthday",
    "kind": {"const": "individual"},
    "name": {"computed": "title"},
    "organisation": "organization",
    "primary_email": "email",
    "primary_phone": "phone"
  },
  "name": "person-contact",
  "pkf_binding": 1,
  "type": "person",
  "type_version": 1,
  "version": "^1.0.0"
}
```

```json
{
  "contract": "mdbase.contact",
  "fields": {
    "kind": {"const": "individual"},
    "name": "contact_name",
    "organisation": "company",
    "primary_email": "work_email",
    "primary_phone": "mobile"
  },
  "name": "lead-contact",
  "pkf_binding": 1,
  "type": "lead",
  "type_version": 3,
  "version": "^1.0.0"
}
```

| Field | `person-contact` | `lead-contact` |
|---|---|---|
| `name` | computed title: read-only | `contact_name` (text): writable |
| `kind` | constant: read-only | constant: read-only |
| `primary_email` | `email` (email): writable | `work_email` (email): writable |
| `primary_phone` | `phone` (text): writable | `mobile` (text): writable |
| `organisation` | `organization` (link(organization)): read-only, a link's spelling is not a name | `company` (text): writable |
| `birthday` | `birthday` (date): writable | unmapped |

Binding digests `sha256:4d474f1a7ee56ad5c7546b484ece80ac26b470ffcbab4afe7442a7a511038915` and `sha256:04efbb30814bb7a413cb9212d995764b17ef9b5de34955d6af6ee41c450cf771`. A person with
`organization: "[[Acme]]"` presents `{"kind": "individual", "name": "Alex Rivera", "organisation": "[[Acme]]",
"primary_email": "alex@example.org"}`; a lead presents `{"kind": "individual", "name": "Bo Lind", "organisation": "Acme",
"primary_email": "bo@acme.example"}`. Both validate against the mdbase schema (kit `vectors/contracts/contact/`, `staged`).

### 3.8 JSON Schema for bindings

The kit's `schemas/binding.schema.json`. It references `contract.schema.json` for ids and requirements.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://plainkeep.org/pkf/0.18/schemas/binding.schema.json",
  "title": "PKF 0.18 binding",
  "type": "object",
  "required": ["pkf_binding", "name", "type", "contract", "version", "fields"],
  "properties": {
    "pkf_binding": {"const": 1},
    "name": {"$ref": "#/$defs/name"},
    "type": {"type": "string", "minLength": 1, "maxLength": 256},
    "type_version": {"type": "integer", "minimum": 1, "maximum": 999999},
    "contract": {"$ref": "contract.schema.json#/$defs/id"},
    "version": {"$ref": "contract.schema.json#/$defs/requirement"},
    "kinds": {
      "type": "array",
      "minItems": 1,
      "uniqueItems": true,
      "items": {"type": "string", "minLength": 1, "maxLength": 256}
    },
    "fields": {
      "type": "object",
      "propertyNames": {"pattern": "^[A-Za-z][A-Za-z0-9_]{0,63}$"},
      "additionalProperties": {"$ref": "#/$defs/source"}
    },
    "binding": {"type": "object"},
    "description": {"type": "string"}
  },
  "patternProperties": {"^x-": true},
  "additionalProperties": false,
  "$defs": {
    "name": {"type": "string", "pattern": "^[a-z0-9](?:[a-z0-9._-]{0,62}[a-z0-9])?$"},
    "source": {
      "oneOf": [
        {"$ref": "#/$defs/property"},
        {
          "type": "object",
          "required": ["property"],
          "properties": {
            "property": {"$ref": "#/$defs/property"},
            "values": {
              "type": "object",
              "minProperties": 1,
              "propertyNames": {"minLength": 1},
              "additionalProperties": {"type": ["string", "number", "boolean"]}
            }
          },
          "additionalProperties": false
        },
        {
          "type": "object",
          "required": ["computed"],
          "properties": {
            "computed": {
              "enum": [
                "title",
                "path",
                "id",
                "type",
                "effective_status",
                "body",
                "lead",
                "section",
                "inverse",
                "convention"
              ]
            },
            "heading": {"type": "string", "minLength": 1},
            "name": {"type": "string", "minLength": 1, "maxLength": 256}
          },
          "additionalProperties": false,
          "allOf": [
            {
              "if": {"properties": {"computed": {"const": "section"}}},
              "then": {"required": ["heading"]},
              "else": {"not": {"required": ["heading"]}}
            },
            {
              "if": {"properties": {"computed": {"enum": ["inverse", "convention"]}}},
              "then": {"required": ["name"]},
              "else": {"not": {"required": ["name"]}}
            }
          ]
        },
        {
          "type": "object",
          "required": ["const"],
          "properties": {"const": {"type": ["string", "number", "boolean"]}},
          "additionalProperties": false
        }
      ]
    },
    "property": {"type": "string", "minLength": 1, "maxLength": 256, "not": {"pattern": "^_"}}
  }
}
```

## 4. Discovery and resolution

### 4.1 The registry

The **registry** is the set of registered contract artifacts (§2.6) in `plainkeep/contracts/*/*.json`, keyed by the exact
pair (id, version). It is computed from the vault alone, every time the files change; nothing is fetched. Several versions
of one id coexist. A contract a binding or a pack needs and the registry lacks is missing (`contract-not-found`), and the
remedy is a pack or an import (§§7, 9), previewed like any install.

### 4.2 Resolving a binding

A binding's contract resolves to **one exact version**:

1. If the lock has an entry for the binding (§7.4) whose `resolved` version is registered, satisfies the binding's
   requirement, and whose contract's bytes match the lock, that version.
2. Otherwise the highest registered version of the id that satisfies the requirement, as mdbase resolves
   ([mdbase 0.3, chapter 05A, "Version Requirements"](https://mdbase.dev/spec/)); the binding is reported `binding-unlocked`
   (info) until a previewed lock update records it.
3. No registered version of the id: `contract-not-found`; versions exist but none satisfies: `contract-version-mismatch`.
   The binding is inactive.

A lock entry whose `resolved` version no longer satisfies the edited requirement is `contract-version-mismatch` until a
previewed lock update re-resolves it. Resolution never chooses between two bindings, two types or two artifacts: it picks a
version of one contract for one binding.

**Pinned or not.** A contract that has no lock entry, or whose bytes differ from it, is **unpinned**
(`contract-unlocked`, or `contract-modified`). Bindings to an unpinned contract still resolve for reading, so a person can
see what a hand-copied contract would mean; **writes through it are held** (§5.1, rule 4) until a previewed lock update
pins it.

### 4.3 Members

A record is a **member** of contract *C* through binding *B* when all hold:

- the record's type note is active ([Types §2](pkf-0.18-types.md)) and lists *B*, and *B* is active and resolves to a
  version of *C*;
- with `B.kinds`, the record's persisted `kind` is one of them;
- the record is typed-readable: not of a held type note, and not `type-version-ahead` for writes
  ([Types §9](pkf-0.18-types.md); such a record is a member for reading only).

**One primary type.** A record is a member only through bindings of its own type. A record never becomes a member because
another type's binding would fit its properties, because of a folder, or because a property name matches a contract field.

The members of a contract are the union of its members through every active binding to any version of it that satisfies the
caller's requirement. A **lookup returns the set**, grouped by binding; it never returns "the" implementation, and a caller
that wants one names a binding. Each member appears once per contract (a type has at most one binding per contract).

### 4.4 The contract view

A member's **contract view** through binding *B* is the JSON object built from its applicable definition's projected values
([Types §6](pkf-0.18-types.md)), one member per mapped field:

1. A property source copies the projected value. **Absent and null are both omitted**: a contract view never holds
   `null` for a field the record leaves empty.
2. A value-map source maps a text value, or each item of a list, through `values`. A value with no entry omits the field
   (or, in a list, the whole field) and reports `contract-value-unmapped`.
3. A computed source copies the computed value (§3.3); a constant copies the constant.
4. A link or links value is its stored spelling. The view's envelope (below) gives each link's resolved `target`
   ([Files §9](pkf-0.18-files.md)) so a consumer never resolves links itself.

The view is validated against the resolved contract's record schema. A view that fails is still returned, with
`contract-record-invalid` (warning) and the validator's paths: a record can be valid under its type and invalid under a
contract, and every surface that exposes it through the contract MUST say so, as mdbase requires
([mdbase 0.3, chapter 05A, "Contract Views And Record Validation"](https://mdbase.dev/spec/)).

A contract view is computed, never stored: it is not a fourth stored form of a value ([Types §5](pkf-0.18-types.md)). Every
API that returns one returns it in an **envelope**:

| Member | Meaning |
|---|---|
| `contract`, `version`, `digest` | The contract id, the resolved version, its contract digest |
| `binding`, `binding_digest` | The binding's name and digest |
| `record` | The record's id when it has one, else its path ([Records §4](pkf-0.18-records.md)) |
| `revision` | The semantic revision the view was computed from ([Files App. C3](pkf-0.18-files.md)) |
| `values` | The contract view |
| `writable` | The fields a write may set (§5.2), sorted; with value maps, the writable contract values per field |
| `links` | Per link field, the resolved targets (`{"path": …, "id": …}` or `null` per link, in value order) |
| `diagnostics` | `contract-record-invalid`, `contract-value-unmapped`, `contract-field-unavailable`, and the type's diagnostics for the mapped properties |

The [Application API](../engine/application-api-1.md) gives the surfaces that return envelopes.

### 4.5 Querying through a contract

A **contract query** is a [Query](pkf-0.18-query.md) level-1 query whose `field` subjects name **contract fields**, with a
`contract` member naming the contract id and a requirement. It is evaluated by compiling it, once per active binding, into an
ordinary level-1 query over that binding's type, and taking the union of the results. Query itself never reads a contract
field ([Query §2](pkf-0.18-query.md)).

For each active binding *B* of type *T*, the compiled `where` is `{"and": [{"field": "type", "eq": T}, K, W']}`, where *K*
is `{"field": "kind", "in": B.kinds}` when *B* has kinds (omitted otherwise), and *W'* is the contract filter with each
predicate rewritten:

| Predicate on contract field *f* | *f*'s source in *B* | Compiles to |
|---|---|---|
| any operator | property *p* | the same predicate on `{"field": p}` |
| `eq` *v*, `in` [*v*…] | value map on *p* | `{"field": p, "in": [every local value whose entry is v, …]}`, values sorted by UTF-16 code units; no such value: false |
| `exists`, `empty` | value map on *p* | the same predicate on *p* |
| any operator | `computed: title`, `path` | the same predicate on `{"file": "title"}`, `{"file": "path"}` |
| any operator | `computed: type` | the same predicate on `{"field": "type"}` |
| any operator | `const` *c* | true or false, decided once by the operator on *c* |
| any operator | unmapped | as Query decides for a missing field ([Query §3](pkf-0.18-query.md)) |
| anything else | any other source | the query is refused, `contract-filter-unsupported` (with the field and the binding) |

`and`, `or` and `not` compile structurally; whole-note predicates (`has_tag`, `in_folder`, `links_to`, `linked_from`) pass
unchanged. `order_by` terms on `file` subjects pass unchanged; a term on a contract field is allowed only when the field's
source is the same property name in every binding being queried, and is otherwise `contract-filter-unsupported` (reason
`order`): a total order over two different local fields is a level-2 query. Each result row carries its envelope (§4.4)
when the caller asks for views. Kit vectors: `vectors/contracts/query/` (`staged`).

### 4.6 What a contract does not decide

A contract never changes a type's validation, a record's bytes, its type, its folder, its identity or its permissions.
Removing a binding or a contract changes which records are members and nothing else.

## 5. Writing through a contract

### 5.1 The nine rules

| # | Rule | Where it is enforced |
|---|---|---|
| 1 | **One primary local type per record.** A record is written through a contract only as a member through its own type's binding | §4.3 |
| 2 | **Any number of contracts per type**, at most one binding per contract id | §3.2 |
| 3 | **No implicit choice.** When several types implement a contract, a create names the binding; an update addresses one record; nothing is chosen by order, folder or name | §5.4 |
| 4 | **Bindings resolve and validate before a write.** The binding is active, its contract resolves and is pinned in the lock, and the target record is a member | §5.3 step 1 |
| 5 | **Only uniquely reversible mapped fields are writable.** A property source with a compatible datatype mapped once in the binding; a value-map entry whose contract value has exactly one local value | §5.2 |
| 6 | **Computed, inferred and lossy fields are read-only.** Computed values (except `title` at creation and `body`), constants, read-only datatype pairs, properties mapped twice, contract values several local values map to | §5.2 |
| 7 | **No executable transforms.** A write translates values only by §3.3's sources; nothing is evaluated | §3.3 |
| 8 | **Unknown fields survive every contract write.** A write changes only the properties its fields map to, by narrow edits; every other key, its bytes and order, and the body (unless `body` is written) are kept | §5.3 step 3 |
| 9 | **Implementing a contract grants no permission.** A write through a contract needs exactly the authority the same local edit needs | §5.3 step 5 |

### 5.2 Writable fields

For a member and its binding, a contract field is **writable** when its source is:

- a property source whose datatype pair is compatible (§3.4) and whose property no other field of the binding maps;
- a value-map source, for each contract value to which exactly one local value maps: that value is writable, the others are
  read-only (`value-ambiguous` if several local values map to it, `value-unmapped` if none does);
- `computed: body`, as a whole-body replacement;
- `computed: title`, in a create only, where it supplies the record's title.

Everything else is read-only. A write that sets or unsets a read-only field is refused, whole, with
`contract-field-read-only` and the reason (`computed`, `const`, `lossy`, `mapped-twice`, `value-ambiguous`,
`value-unmapped`, `incompatible`); a write that names a field the contract lacks or the binding does not map is refused with
`contract-field-unknown`. A refused write changes nothing.

### 5.3 The write algorithm

A **contract write** is `{contract, version?, record, set?, unset?, precondition}` for an update, and
`{contract, version?, binding, set, kind?}` for a create (§5.4). `set` maps contract fields to contract values; `unset`
lists contract fields; `precondition` is the record's raw hash as the caller read it ([Files App. C4](pkf-0.18-files.md)).
It is carried out in this order, and refused at the first failure:

1. **Resolve.** Find the record's type, its active binding to the named contract (`contract-binding-required` if none),
   the resolved version satisfying the caller's requirement (`contract-version-mismatch` if not), and check that the
   contract is pinned (`contract-unlocked`, `contract-modified` hold the write) and the record is a member that is not
   `type-version-ahead` ([Types §9](pkf-0.18-types.md)).
2. **Check writability** of every field in `set` and `unset` (§5.2).
3. **Translate** into narrow edits of the record's own properties ([Operations §4](pkf-0.18-operations.md)):
   - a property source sets the property to the value, written in the Files value model ([Files §6](pkf-0.18-files.md));
   - a value-map source sets the property to the one local value that maps to the contract value (each item, for a list);
   - `body` replaces the body, guarded by the raw-hash precondition;
   - `unset` of a property source writes null when the key is present and leaves it absent when it is absent, so templates'
     key order survives.
   No other key, no other byte of the header and no part of the body changes.
4. **Validate.** Compute the record's would-be contract view and check it against the record schema, and run typed
   validation ([Types §§4, 8](pkf-0.18-types.md)) on the would-be record. The write is refused only for a fault it
   **introduces** (`contract-record-invalid`, or the type's code) and never for one the record already had, as every
   checked write ([Operations §5](pkf-0.18-operations.md)).
5. **Write** through Operations' checked write ([Operations §§4–5](pkf-0.18-operations.md)), under the caller's own
   authority ([Operations §9](pkf-0.18-operations.md)): the binding adds none. The outcome is Operations'; its result
   carries the new envelope (§4.4).

A write through a contract is an ordinary edit of the record: behaviour keys, freezes, uniqueness and history apply as to
any edit ([Types §8](pkf-0.18-types.md)). It is never queued, merged or reinterpreted by a contract.

### 5.4 Creating through a contract

A create names the **binding** (rule 3): `contract-binding-required` refuses a create that names only a contract. Then:

1. The binding is resolved and checked as in §5.3 steps 1–2. Constants and other read-only fields may appear in `set` only
   with the value the binding would show (a constant's value), and are then ignored.
2. If the binding has `kinds`, the create gives `kind`, one of them; with exactly one listed kind it may omit it. With
   no `kinds`, `kind` is optional and validated by the type.
3. The translated values are the **caller values** of the creation order ([Types §5](pkf-0.18-types.md)); a `title`
   field mapped from `computed: title` supplies the title (`{title}` of the type's `name_format`,
   [Types §7](pkf-0.18-types.md)); without it the create needs a title from a mapped property or is refused
   (`contract-field-unknown`, reason `title`).
4. Steps 4–5 of §5.3 follow, the would-be record being the creation order's result.

### 5.5 Unknown and extra data

A contract write never removes or rewrites a property the binding does not map, a `_` host key, an unknown key or an
`x-` member. A program that wants to keep data the contract has no field for writes it as a local property through an
ordinary edit, with the authority that needs; a contract has no catch-all field.

### 5.6 Worked example: two local schemas, one Task contract

This is the M3 proof of [Page 39](../pages/39-review-response.md): two different local schemas implement the same
application contract, and a third-party reader operates without knowing their field names. `staged`: run against the
kit's simulation (`vectors/contracts/m3/`), not yet against an implementation.

**The contract.** `org.plainkeep.contract.task` 1.0.0, whose fields and meaning are [Conventions §3](pkf-0.18-conventions.md)'s:

```json
{
  "contract_type": "record",
  "description": "Something to do.",
  "id": "org.plainkeep.contract.task",
  "kind": "mdbase.contract",
  "name": "Task",
  "record_schema": {
    "dialect": "json-schema-2020-12",
    "value": {
      "$schema": "https://json-schema.org/draft/2020-12/schema",
      "additionalProperties": false,
      "properties": {
        "body": {"type": "string"},
        "due": {
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\\.[0-9]{1,9})?)?(?:Z|[+-][0-9]{2}:[0-9]{2})?)?$",
          "type": "string"
        },
        "parent": {"type": "string"},
        "projects": {"items": {"type": "string"}, "type": "array"},
        "repeat": {"type": "string"},
        "state": {"enum": ["open", "done", "cancelled"]},
        "title": {"minLength": 1, "type": "string"}
      },
      "required": ["title", "state"],
      "type": "object"
    }
  },
  "version": "1.0.0",
  "x-pkf": {
    "fields": {
      "body": {"datatype": "text", "meaning": "The task's text"},
      "due": {"datatype": "temporal", "meaning": "When it is due: a date, or a date and time"},
      "parent": {
        "datatype": "link",
        "meaning": "The task it is a step of",
        "target": {"contract": "org.plainkeep.contract.task", "version": "^1.0.0"}
      },
      "projects": {"datatype": "links", "meaning": "The projects or areas it belongs to"},
      "repeat": {"datatype": "text", "meaning": "An RFC 5545 RRULE"},
      "state": {"datatype": "enum", "meaning": "open, done or cancelled"},
      "title": {"datatype": "text", "meaning": "What to do, in a few words"}
    },
    "format": 1
  }
}
```

**Two types.** The action pack's `task` (title from the file name, `status: enum(inbox, active, waiting, done, dropped)`,
`due: date`, `repeat: text`, `parent: link(task)`, `projects: links(project)`) and a software team's `todo` (title in
`label: text`, `state: enum(open, doing, blocked, closed, wontfix)`, `deadline: date`, `parent_issue: link(todo)`,
`epics: links(epic)`, and an `estimate: number` the contract does not have):

```json
{
  "contract": "org.plainkeep.contract.task",
  "fields": {
    "body": {"computed": "body"},
    "due": "due",
    "parent": "parent",
    "projects": "projects",
    "repeat": "repeat",
    "state": {
      "property": "status",
      "values": {"active": "open", "done": "done", "dropped": "cancelled", "inbox": "open", "waiting": "open"}
    },
    "title": {"computed": "title"}
  },
  "name": "task-task",
  "pkf_binding": 1,
  "type": "task",
  "type_version": 1,
  "version": "^1.0.0"
}
```

```json
{
  "contract": "org.plainkeep.contract.task",
  "fields": {
    "due": "deadline",
    "parent": "parent_issue",
    "projects": "epics",
    "state": {
      "property": "state",
      "values": {"blocked": "open", "closed": "done", "doing": "open", "open": "open", "wontfix": "cancelled"}
    },
    "title": "label"
  },
  "name": "todo-task",
  "pkf_binding": 1,
  "type": "todo",
  "type_version": 1,
  "version": "^1.0.0"
}
```

Binding digests `sha256:1f6f5a28230711bffc3d075dd076c6a49175bf2cd9f0ab8fdd55cf3b0f73be65` and `sha256:4254447438c9b5fd13beb307337e98a688c7b8c7b2a158b9ed665858904e6643`.

**Writable fields.**

| Field | `task-task` | `todo-task` |
|---|---|---|
| `title` | read-only (computed) | writable (`label`) |
| `state` | `done`, `cancelled` writable; `open` read-only (three local values map to it) | `done`, `cancelled` writable; `open` read-only |
| `due`, `parent`, `projects` | writable | writable |
| `repeat` | writable | unmapped |
| `body` | writable (whole body) | unmapped |

**A third-party query**: open tasks due before 20 December, written against the contract only:

```json
{"contract": "org.plainkeep.contract.task", "version": "^1.0.0", "pkf_query": 1,
 "where": {"and": [{"field": "state", "eq": "open"}, {"field": "due", "lt": {"date": "2026-12-20"}}]}}
```

compiles (§4.5) to one level-1 query per binding:

```json
{"and": [{"field": "type", "eq": "task"}, {"field": "status", "in": ["active", "inbox", "waiting"]}, {"field": "due", "lt": {"date": "2026-12-20"}}]}
{"and": [{"field": "type", "eq": "todo"}, {"field": "state", "in": ["blocked", "doing", "open"]}, {"field": "deadline", "lt": {"date": "2026-12-20"}}]}
```

Over five records (`Renew passport`: task, `active`, due 2026-12-18; `Book venue`: task, `done`; `PRJ-12`: todo `Fix login
redirect`, `doing`, deadline 2026-12-19, `estimate: 3`; `PRJ-13`: todo, `open`, deadline 2027-01-10; `PRJ-9`: todo,
`wontfix`) the union is two members, whose views both validate:

```json
{"body": "Bring the old one.", "due": "2026-12-18", "projects": ["[[Home]]"], "state": "open", "title": "Renew passport"}
{"due": "2026-12-19", "state": "open", "title": "Fix login redirect"}
```

**Completing both through the contract** (`set: {"state": "done"}`) writes `status: done` to the task and `state: closed`
to the todo, one narrow edit each; `estimate: 3` and every other key keep their bytes. **Reopening** (`set: {"state":
"open"}`) is refused for both, `contract-field-read-only` (reason `value-ambiguous`): the binding does not say which open
value is meant, and plainkeep does not guess. A program that needs to reopen tasks asks the person to edit the local status,
or the vault's owner changes the binding so that one local value maps to `open`.

**Creating** `{"binding": "todo-task", "set": {"title": "Call the bank", "state": "open"}}` is refused for the same reason;
with `"state"` omitted, the todo type's own starting status applies ([Types §5](pkf-0.18-types.md)).

## 6. Vocabulary and conflicts

### 6.1 What can collide

A pack, an import or a person's new binding brings names into a vault that already has its own. These collisions are
detected over the whole would-be set of type notes, bindings, templates, views and contracts, before anything is written
(§7.6 step 4):

| Collision | Example | Detected by |
|---|---|---|
| A property's physical class | The pack's `meeting` declares `start: date`; the vault's `trip` has `start: datetime` | `vocabulary-conflict` ([Types §4](pkf-0.18-types.md)) on the staged set |
| An inverse name | The pack's `up → children` against the vault's `parent → children` | `inverse-conflict` ([Types §5](pkf-0.18-types.md)) |
| A type name | The pack ships `task`; the vault has its own `task` | The type note's path |
| A binding name | The pack's `task-task` against a vault binding of that name | The binding's path |
| A template or view path | `templates/Task template.md` already exists | The path |
| A contract | Same id and version, different digest | `contract-conflict` (§2.3) |
| A second binding per contract | The vault's `task` already implements `org.plainkeep.contract.task` | `binding-duplicate` (§3.2) |

### 6.2 Resolutions

Nothing is silently reinterpreted: a collision is shown in the preview, and the person picks one resolution per collision.
Until every collision is resolved, the install is refused (`pack-conflict`).

| Resolution | What it does | For |
|---|---|---|
| **Rename locally** | Installs the pack's thing under a new name: a property (`start` → `trip_start`), a type (`task` → `pack_task`) or a binding. The staged copies are rewritten consistently: the type note's declarations, `required`, `defaults`, `inverses` and behaviour keys; the template's keys; the binding's sources and `type`; the views' `field` subjects and `type` operands. The contract is never renamed: the binding maps its field to the new property name | Physical class, inverse, type, binding collisions |
| **Adopt the existing type** | Installs no type note: a binding from the vault's existing type to the pack's contract is generated, every field mapped where a property of the same name and a compatible datatype exists, the rest shown unmapped for the person to map or leave | A type collision; a second binding per contract (by replacing the vault's binding, shown as a binding change) |
| **Skip** | Leaves the pack's resource out. A skipped type skips its template and bindings; a skipped contract fails every binding to it | Any |
| **Keep both** | For templates and views only: installs under a free name ([Files §8](pkf-0.18-files.md)) | Path collisions |

A rename is recorded in the lock's `renames` (§7.4) as `{"<pack name>": "<local name>"}` for `properties`, `types` and
`bindings`. On every later upgrade the renames are applied to the pack's new files ("theirs") before the three-way merge
(§7.7), so the person's choice survives. Each applied rename is reported `vocabulary-rename` (info) in the preview.

**Example.** A travel pack ships `trip` with `start: date` and a contract `com.example.travel.trip` whose `start` field
is `date`. The vault's `meeting` has `start: datetime`. The preview offers to rename the pack's property to `trip_start`:
the staged type note declares `"trip_start: date"`, the template has `trip_start:`, the binding maps `"start":
"trip_start"`, and the lock records `"renames": {"properties": {"start": "trip_start"}, "types": {}, "bindings": {}}`.
Applications read and write the contract's `start` field; the vault's `start` keeps meaning a meeting's datetime.

## 7. Packs and the lock

### 7.1 What a pack is

A **pack** is a passive, versioned distribution: a folder (or its offline form, §7.3) holding `pack.json` and resources in
fixed subfolders:

```text
pack.json        the manifest (§7.2)
types/           type notes, <name>.type.md
templates/       templates, <Name> template.md
contracts/       contract artifacts, <id>/<version>.json
bindings/        bindings, <name>.json
views/           saved views, <name>.view.json (Query §7)
examples/        example records, not installed
tests/           conformance vectors for the pack, not installed (format: Conformance)
migrations/      migration declarations, <type>-<from>-<to>.json (§8.2), not installed
```

**Installing a pack never runs code.** It writes files after a preview, records them in the lock, and changes nothing
else. A pack may **recommend** modules by capability; a recommendation is shown in the preview and nothing more:
installing a schema never installs, enables or authorises software ([Module SDK](../engine/module-sdk-1.md)). How the bytes
of a pack reach the machine is outside this part; a download is an `egress` effect under
[Policy](../engine/policy-1.md), and the install itself is an `install` effect ([Operations §9](pkf-0.18-operations.md)).

**Ownership** of an installed resource depends on its kind:

| Kind | Installed at | Ownership after install |
|---|---|---|
| `type` | `plainkeep/types/<file>` | **Seed**: the vault's. May be edited, renamed or deleted; upgrades are offered as a three-way merge (§7.7) |
| `template` | the templates folder ([Files §4](pkf-0.18-files.md)) | Seed |
| `binding` | `plainkeep/bindings/<file>` | Seed |
| `view` | `plainkeep/views/<file>` | Seed |
| `contract` | `plainkeep/contracts/<id>/<version>.json` | **Pinned**: immutable, identified by digest and artifact hash (§2.3). Never merged; a new version installs beside it |
| `example`, `test`, `migration` | not installed | Read from the pack when needed. A migration's declaration is copied into its run record when it runs (§8.3) |

**Seed semantics, carried over from the 0.16 library: the copies are the vault's.** An installed seed belongs to the vault
from the moment it is written. A newer pack version is offered as a three-way diff, never applied by itself. A pack never
keeps ownership of a file: PKF does not adopt mdbase's `managed` resource mode, in which a pack updates files whose bytes
still match what it installed ([mdbase type packs profile `type_packs/0.1`](https://mdbase.dev/spec/)).

**Folders are the person's**, so packs name them as a person would, in Title Case plurals (`Notes`, `People`, `Journal`,
`Meetings`); configuration stays lowercase (`plainkeep/`, `templates/`). Two folders are shared: `Writing` (manuscript,
chapter) and `Agents`. A vault may change any `folder`: it decides only where new records go
([Types §3](pkf-0.18-types.md)).

### 7.2 The manifest: `pack.json`

| Member | Required | Meaning |
|---|---|---|
| `pkf_pack` | yes | The manifest format version, `1` |
| `id` | yes | The pack id, a namespaced id of the contract-id grammar (`org.plainkeep.pack.action`) |
| `version` | yes | The pack version, SemVer 2.0.0 without build metadata |
| `name` | yes | A name for people |
| `description`, `license` | no | Text; an SPDX license expression |
| `suite` | yes | The PKF suite version the pack is written for (`"0.18"`). A reader of an older suite refuses it (`pack-invalid`, reason `suite`) |
| `conventions` | no | The conventions the pack's types use (`uses`); the install previews enabling them ([Conventions](pkf-0.18-conventions.md)) |
| `dependencies` | no | `[{"id": <pack id>, "version": <requirement>}]`: packs that must be installed first, at a satisfying version |
| `requires_contracts` | no | `[{"id": <contract id>, "version": <requirement>}]`: contracts the pack's bindings or contracts' link targets need and another source provides |
| `resources` | yes | Every file of the pack except `pack.json`, each with `kind`, `path` (relative to the pack root, under the kind's folder) and `hash` (its raw hash), plus: `name` and `version` (the type version) for a type; `type` for a template; `id`, `version` and `digest` for a contract; `name` for a binding and a view; `type`, `from` and `to` for a migration |
| `recommends` | no | `[{"capability": "<id>@<requirement>", "reason": "..."}]`: displayed, never acted on |
| `x-…` | no | A publisher's own data |

**Checks** (`pack-invalid`, with the reason): the manifest validates against `schemas/pack.schema.json` (`schema`); every
file of the pack is listed and every listed file exists (`unlisted`, `missing`); each file's raw hash equals its `hash`
(`hash`); each path is under its kind's folder, relative, with no `.` or `..` segment (`path`); a type's file name is
`<name>.type.md` and its header's `name` and `version` equal the resource's (`type`); a contract is registered-valid (§2.6)
and its computed digest equals `digest` (`digest`); a binding's and a view's file names match `name` (`name`); `suite`
(`suite`). A pack that fails any check is refused whole.

**The pack digest** is `sha256:` followed by the SHA-256 of `pack.json`'s value in RFC 8785 canonical form. Because the
manifest lists every file's raw hash, the pack digest pins every byte of the pack.

### 7.3 The offline form

A pack and the packs it depends on travel as one file, **`<pack id>@<version>.pkfpack.json`**:

```text
{"pkf_pack_bundle": 1, "packs": [{"manifest": {…pack.json…}, "files": [{"path": "types/reference.type.md", "text": "…"}, …]}, …]}
```

- `packs[0]` is the requested pack; the rest are its dependency closure, each at most once.
- Each file has `path` and exactly one of `text` (UTF-8 text, its bytes being the UTF-8 encoding) or `base64` (any bytes).
  Its raw hash is computed from those bytes and checked against the manifest.
- A bundle is checked as its packs are, plus: every pack in it is `packs[0]` or a dependency of a pack in it
  (`pack-invalid`, reason `bundle`).

Nothing outside the bundle is needed to install it: a vault with no network installs a pack, its dependencies and its
contracts from this one file.

### 7.4 The lock

The lock is **`plainkeep/packs/lock.json`**. It records, for every installed pack, the hashes of what was installed and of
what the pack shipped, so an upgrade can tell the person's edits from the pack's; for every installed contract, its pinned
bytes and digest; for every binding, the contract version it resolved to. It replaces 0.16's `plainkeep/types/library.lock`.
It is configuration: shared, carried by every transfer, written only by pack operations (install, upgrade, remove), lock
updates and migrations, through the write route, after a preview. It is a PKF JSON file written in the form of
[Files App. C7](pkf-0.18-files.md), so two implementations that install the same packs write the same bytes.

| Member | Meaning |
|---|---|
| `pkf_pack_lock` | The lock format version, `1` |
| `packs` | One entry per installed pack, sorted by `id` |
| `packs[].id`, `version`, `pack_digest` | The pack, its exact version and its pack digest (§7.2) |
| `packs[].dependencies` | The exact versions the dependencies resolved to at install, `[{"id", "version"}]` |
| `packs[].renames` | The local renames chosen at install (§6.2): `{"properties": {}, "types": {}, "bindings": {}}`, each mapping the pack's name to the vault's |
| `packs[].resources` | One entry per installed seed, sorted by `path`: `kind` (`type`, `template`, `binding`, `view`), `source` (its path in the pack), `path` (vault-relative, as written), `installed` (the raw hash of the bytes the install or last upgrade wrote), `baseline` (the raw hash of the bytes the pack shipped), and `name` (and the type `version`) where the manifest gives them |
| `contracts` | One entry per pinned contract, sorted by `id` then version precedence: `id`, `version`, `path`, `artifact` (the raw hash), `digest` (the contract digest), `provided_by` (the packs that ship it, sorted; empty for an imported contract) |
| `bindings` | One entry per active binding, sorted by `name`: `name`, `contract`, `resolved` (the exact version), `binding_digest` |

`installed` and `baseline` differ when the install adapted the shipped bytes (the vault's templates folder in the
`template` link, a folder chosen in the preview, a rename). **The shipped baseline bytes are kept in the vault**, at
`plainkeep/packs/baseline/<pack id>@<version>/<source>.baseline` (`plainkeep/packs/baseline/com.example.pack.reading@1.0.0/types/reference.type.md.baseline`).
The `.baseline` extension keeps them from being notes, templates, type notes or PKF JSON files; they are configuration
assets that travel with the vault, so an upgrade needs no network and no catalogue history. A baseline file whose raw hash
differs from the lock's `baseline` is ignored (`pack-baseline-missing`). Contracts need no baseline: their file is their
baseline.

**Reading the lock.**

- An unreadable lock, or one of an unknown `pkf_pack_lock` version, is `pack-lock-invalid`: it is treated as absent, every
  contract is unpinned, and it is never overwritten without a preview that shows it.
- A type note whose `pack` key names a pack with no lock entry for that file is `pack-unlocked` (its upgrade falls back to
  a two-way diff).
- A resource entry whose `path` no longer exists, or whose type note no longer has that `pack` value, and a contract entry
  whose file is gone, are `pack-lock-stale`; the next pack operation's preview offers to drop them.
- A type note's `pack: org.plainkeep.pack.action@1.2.0` that disagrees with the lock's version is `pack-lock-mismatch`.
- A contract whose bytes differ from `artifact` is `contract-modified` (§2.3); a registered contract with no entry is
  `contract-unlocked` (§4.2).

The lock never makes a seed file the pack's: deleting or editing an installed type note, template, binding or view is an
ordinary edit, and the lock only describes what was installed.

### 7.5 Dependencies

A pack's `dependencies` are installed first, each at the highest version that satisfies every requirement on it among the
packs being installed and those already installed (the lock's exact versions count as installed). A dependency no
available version satisfies is `pack-dependency-missing`; a cycle is `pack-dependency-cycle`. Both refuse the install.
`requires_contracts` are satisfied by the registry after the install's own contracts are staged; an unsatisfied one is
`pack-dependency-missing` (reason `contract`). A pack never depends on a module.

### 7.6 Installing

An install is one previewed plan through [Operations §7](pkf-0.18-operations.md):

1. **Verify** the pack (or bundle) and its dependencies (§§7.2–7.3). Nothing is read from outside them.
2. **Resolve dependencies** (§7.5).
3. **Stage**: compute every file the install would write, at its target path, after the templates folder, any folder the
   person changes and any renames are applied, without writing.
4. **Detect collisions** over the vault plus the staged files (§6.1).
5. **Validate the staged registry**: check every staged type note ([Types §8](pkf-0.18-types.md)), contract (§2.6) and
   binding (§3.5) against the vault as it would be, and compute what changes: for each type, the records that will be read
   under it (and those it leaves invalid); for each binding, the records that become members and how many of their views
   are invalid; any existing contract view that changes meaning.
6. **Preview** all of it: the files and their bytes, collisions and their chosen resolutions, features to enable
   (`types`, `contracts`, conventions), changed meanings and invalidated records, recommended capabilities, and the lock
   entries to be written.
7. **Approve.** The person's approval binds an **assessment digest**: `sha256:` and the SHA-256 of the RFC 8785 form of
   `{"packs": [pack digests in install order], "options": {renames, skipped resources, chosen folders}, "lock": <the lock's
   raw hash or null>, "targets": {<path>: <raw hash or null>, …}}`, where `targets` holds the current raw hash of every
   path the plan writes (null when free). This follows mdbase's assessment and apply split
   ([mdbase type packs profile `type_packs/0.1`](https://mdbase.dev/spec/)).
8. **Apply** as one plan: recompute the assessment digest; if it differs, nothing is written (`pack-preview-stale`) and a
   new preview is shown. Otherwise write the seeds, the contracts, the baselines and the lock in one plan, with each write's
   precondition being the `targets` hash (a free destination for null).

Activation of any feature the pack needs happens in the same plan, with the same consent ([Files §4](pkf-0.18-files.md)).

### 7.7 Upgrading: a three-way diff

When a newer version of an installed pack is available, plainkeep computes, for each seed resource separately:

- **base**: the baseline bytes (§7.4) of the installed version;
- **ours**: the vault's current bytes;
- **theirs**: the bytes the new version ships, **after applying the lock's `renames`** (§6.2).

| Case | Result offered |
|---|---|
| ours' raw hash equals `installed` and `installed` equals `baseline` | A replacement by theirs |
| ours differs from base | A merge. **Type note and template header**: key by key on persisted values (type notes are flat): a key changed only in theirs takes theirs; changed only in ours keeps ours; changed in both to equal values keeps it; changed in both differently is a **conflict**. Keys keep ours' order; keys new in theirs follow in theirs' order. **Body**: a line-based three-way merge of the raw lines; overlapping changes are conflicts. **Binding and view**: member by member on the JSON value, recursing into `fields` (binding) and taking `query`, `projection` and `presentation` (view) as single members; the same rules |
| ours is missing | Reinstall, or drop the lock entry |
| no usable baseline | A two-way diff of ours and theirs, `pack-baseline-missing` |

The preview shows the resulting bytes and every conflict; the person decides each conflict. Nothing is applied by itself.
**Contracts never merge**: a contract version the new pack ships is installed beside the old one (§8.1), and an old version
no binding resolves to any more is offered for removal. New resources are staged and checked as in §7.6; resources the new
version no longer ships are offered for removal and kept unless the person chooses otherwise.

An applied upgrade is one plan through [Operations §7](pkf-0.18-operations.md), with the assessment digest of §7.6 steps
7–8, using narrow writes where the result allows; it writes the new baseline files and updates the lock entries (`version`,
`pack_digest`, `installed`, `baseline`, `dependencies`) in the same plan, and removes the old baseline files. A type change
the upgrade makes is checked and classified ([Types §9](pkf-0.18-types.md)) and previewed as any change: when it raises a
type's `version`, the migration the pack ships for that step (§8.2) is offered in the same preview, and nothing migrates
without it. Installing an **older** version over a newer one is `pack-downgrade` and needs the person's explicit choice in
the preview.

### 7.8 Removing a pack

Removing a pack drops its lock entries and its baselines. Seeds stay: they are the vault's, and the preview offers to delete
the ones still byte-identical to `installed`, one by one. A contract only that pack provides is removed unless an active
binding still resolves to it (`pack-in-use`: kept, with its lock entry, `provided_by` emptied). Records are never changed
by a removal.

### 7.9 The PKF catalogue

The packs PKF publishes. [Conventions §1](pkf-0.18-conventions.md) defines the convention packs
(`org.plainkeep.pack.knowledge`, `.action`, `.media`, `.agent`, `.collection`): which types each ships, which contracts they
implement and which conventions they use. The other packs carried over from the 0.16 catalogue are
`org.plainkeep.pack.people` (person, organization), `.meetings` (meeting, decision), `.writing` (manuscript, chapter),
`.invoicing` (invoice, organization) and `.tools` (tool). Every type installs alone, every pack alone; a type a pack shares
with another (`person`, `organization`) is one resource with the same bytes in both.

The types carried over from 0.16, with what their type notes say (the types new in 0.18, `asset`, `memory`,
`context-collection`, `evaluation`, `projection`, `collection` and `membership`, are [Conventions](pkf-0.18-conventions.md)'s):

| Type | Folder | Name | Ids | Kinds | Statuses | Uses | Packs |
|---|---|---|---|---|---|---|---|
| `note` | `Notes/` | `{title}` | on-reference | topic · concept · guide · reference · howto · claim · question · answer · research · spec · runbook · policy | draft · active · snapshot · superseded | knowledge | knowledge |
| `source` | `Sources/` | `{title}` | on-reference | bookmark · article · post · paper · book · image · video · podcast · course · pdf · product · recording · email · chat | queued · reading · read · dropped | knowledge, media | knowledge |
| `capture` | `Captures/` | `{title}` | on-reference | text · voice · screenshot | inbox · processed | knowledge | knowledge |
| `person` | `People/` | `{title}` | on-reference | — | — | knowledge | knowledge, people |
| `organization` | `Organizations/` | `{title}` | on-reference | company · institution · nonprofit · community · government | — | knowledge | people, invoicing |
| `tool` | `Tools/` | `{title}` | on-reference | — | evaluating · using · dropped | knowledge | tools |
| `drawing` | `Drawings/` | `{title}` | on-reference | excalidraw · tldraw | — | media | media |
| `canvas` | `Canvases/` | `{title}` | on-reference | — | — | media | media |
| `task` | `Tasks/` | `{title}` | required | — | inbox · active · waiting · done · dropped | action | action |
| `project` | `Projects/` | `{title}` | required | project · area · goal | idea @project,goal · active · paused · done @project,goal · dropped @project,goal · archived @area | action | action |
| `entry` | `Journal/` | `{period}` | on-reference | day · week · month · quarter · year | — | action | action |
| `meeting` | `Meetings/` | `{date} {title}` | on-reference | — | scheduled · held · cancelled | action | meetings |
| `decision` | `Decisions/` | `{title}` | required | — | proposed · accepted · rejected · superseded | action | meetings |
| `manuscript` | `Writing/` | `{title}` | on-reference | book · paper · article · essay · post · newsletter · talk · proposal · letter | idea · drafting · revising · final · published | action | writing |
| `chapter` | `Writing/` | `{title}` | on-reference | chapter · scene · appendix · front · back | drafting · revising · final | action | writing |
| `invoice` | `Invoices/` | `{number}` | required | invoice · credit-note | draft · issued · paid · void | action | invoicing |
| `workflow` | `Agents/` | `{title}` | required | — | active · paused | action | agent |
| `prompt` | `Agents/` | `{title}` | on-reference | — | — | agent | agent |
| `skill` | `Agents/` | `{title}` | on-reference | — | draft · stable | agent | agent |
| `agent` | `Agents/` | `{title}` | on-reference | — | draft · stable | agent | agent |
| `instruction` | `Agents/` | `{title}` | on-reference | — | — | agent | agent |

Changes from the 0.16 table: packs are named by id; the 0.16 "starter" set is now the knowledge and action packs; `entry`
uses `action`, which holds the journal in 0.18 ([Conventions §3](pkf-0.18-conventions.md)); the agent types use the `agent`
convention; `dataset` is no longer a type in a pack, because a dataset is a representation with its own descriptor
([Records §7](pkf-0.18-records.md)).

**An organisation's procedures are notes.** An organisation that keeps its wiki and SOPs in a Git repository
([Hosts §3](pkf-0.18-hosts.md)) needs no new type: a standard operating procedure is a `note` record of kind `runbook`
(steps to carry out a task), `policy` (a rule people follow) or `howto` (how to do something once). Statuses `draft`,
`active`, `snapshot` and `superseded` give them a lifecycle; `superseded_by` and
[Conventions §2](pkf-0.18-conventions.md)'s freshness rules keep them current.

The reference for the 0.16 catalogue is `proto/review6/library/` (`catalog11.py`, `check11.py`, `names11.py`, the rendered
type notes and templates; migrates to the kit's `vectors/contracts/catalogue/`): every type installed alone, every pack
alone and 3,000 random subsets passed with no error, and in real Obsidian its templates made typed records with the core
plugins alone. The 0.18 catalogue, with physical classes, bindings and contracts, is `staged`.

### 7.10 Example: a Reading pack, its lock, and the JSON Schemas

A third-party pack `com.example.pack.reading` 1.0.0 ships the `reference` type of §3.7, its template, a copy of the
Bookmark contract (byte-identical to the one the collection pack ships, so both packs appear in the lock's `provided_by`
when both are installed; PKF's own packs ship each contract from exactly one pack, [Conventions §1](pkf-0.18-conventions.md)),
the binding, one view and the migration from `reference` version 1 to 2. Its type note (`types/reference.type.md`, raw hash
`85ef3b8c17ef282268a8739563ace939a8efde2feb2079783edafe3bed81ca58`):

```markdown
---
type: type
name: reference
version: 2
folder: References
template: "[[/templates/Reference template]]"
kinds:
  - bookmark
  - article
  - video
  - book
required:
  - source_url @bookmark,article,video
properties:
  - "source_url: url"
  - "saved: datetime"
  - "rating: number"
  - "favorite: boolean"
implements:
  - reference-bookmark
pack: com.example.pack.reading@1.0.0
label: References
icon: bookmark
---

## Meaning

Something read, watched or saved for later, with the address it came from.

## Not this

- source: a document kept as evidence, where the original itself matters.
```

Its template (`templates/Reference template.md`, raw hash `482b7cfcfc8e9882ad6eaa9f9ccaa0532843131444af4d9a491641f7225a4b5d`):

```markdown
---
type: reference
kind:
source_url:
saved:
rating:
favorite:
tags: []
---

# {{title}}
```

Its view (`views/Unrated bookmarks.view.json`, a saved view of [Query §7](pkf-0.18-query.md)):

```json
{
  "pkf_view": 1,
  "presentation": {"kind": "list"},
  "projection": [{"file": "title"}, {"field": "source_url"}, {"field": "saved"}],
  "query": {
    "order_by": [{"direction": "desc", "field": "saved"}],
    "pkf_query": 1,
    "where": {
      "and": [
        {"eq": "reference", "field": "type"},
        {"field": "kind", "in": ["bookmark", "article", "video"]},
        {"empty": true, "field": "rating"}
      ]
    }
  },
  "title": "Unrated bookmarks"
}
```

Its example record (`examples/Example bookmark.md`, not installed):

```markdown
---
type: reference
kind: article
source_url: https://example.org/plain-text
saved: 2026-12-01T08:30:00Z
rating: 4
favorite: false
tags:
  - writing
---

# Why plain text lasts

Files outlive the programs that wrote them.

## Excerpt

Plain text is the most durable format we have.
```

Its `pack.json` (pack digest `sha256:9b29e9ca31384d908357bd2ca3bf3f38a29ed6feb5081f0a4c5ccac502426e1a`):

```json
{
  "conventions": ["knowledge"],
  "dependencies": [],
  "description": "A reference type for saved links, the Bookmark contract and a reading-list view.",
  "id": "com.example.pack.reading",
  "license": "CC0-1.0",
  "name": "Reading",
  "pkf_pack": 1,
  "recommends": [
    {
      "capability": "org.plainkeep.cap.link-preview@^1.0.0",
      "reason": "Fetches titles and excerpts for new bookmarks"
    }
  ],
  "requires_contracts": [],
  "resources": [
    {
      "digest": "sha256:ae3c94e3ec93579be41628e3db45152eb7688e552a15fc1898425c2fd8e16d7f",
      "hash": "d564b80ab2b7105e21809bd39d5b4115a171b07a45211fb387baabc189ef8d77",
      "id": "org.plainkeep.contract.bookmark",
      "kind": "contract",
      "path": "contracts/org.plainkeep.contract.bookmark/1.0.0.json",
      "version": "1.0.0"
    },
    {
      "hash": "85ef3b8c17ef282268a8739563ace939a8efde2feb2079783edafe3bed81ca58",
      "kind": "type",
      "name": "reference",
      "path": "types/reference.type.md",
      "version": 2
    },
    {
      "hash": "482b7cfcfc8e9882ad6eaa9f9ccaa0532843131444af4d9a491641f7225a4b5d",
      "kind": "template",
      "path": "templates/Reference template.md",
      "type": "reference"
    },
    {
      "hash": "474c9150130ee735981e7585a9cce607b254928e1183e6bb49dddd500c4cbf4b",
      "kind": "binding",
      "name": "reference-bookmark",
      "path": "bindings/reference-bookmark.json"
    },
    {
      "hash": "9fe1ead96ff6529efeb082d1efbb6956f22375b4e1ed28b6dcafa37fc5569939",
      "kind": "view",
      "name": "Unrated bookmarks",
      "path": "views/Unrated bookmarks.view.json"
    },
    {
      "from": 1,
      "hash": "8fa4e12b62efe85aa2abde6fb2ac3ba8fea5bf9e25f11e0c39376a17af0ec2c6",
      "kind": "migration",
      "path": "migrations/reference-1-2.json",
      "to": 2,
      "type": "reference"
    },
    {
      "hash": "7f5c7b2dd525885e0727778c2aa0ee35d9cd63ea79ce8b652c43d3355ed268a5",
      "kind": "example",
      "path": "examples/Example bookmark.md"
    }
  ],
  "suite": "0.18",
  "version": "1.0.0"
}
```

The lock after installing it with no renames, the template going to the vault's `templates/` folder:

```json
{
  "bindings": [
    {
      "binding_digest": "sha256:a944d1bacb4a3e4da42ff202493611fb9cd507b4c961d06db200a1f91385a48d",
      "contract": "org.plainkeep.contract.bookmark",
      "name": "reference-bookmark",
      "resolved": "1.0.0"
    }
  ],
  "contracts": [
    {
      "artifact": "d564b80ab2b7105e21809bd39d5b4115a171b07a45211fb387baabc189ef8d77",
      "digest": "sha256:ae3c94e3ec93579be41628e3db45152eb7688e552a15fc1898425c2fd8e16d7f",
      "id": "org.plainkeep.contract.bookmark",
      "path": "plainkeep/contracts/org.plainkeep.contract.bookmark/1.0.0.json",
      "provided_by": ["com.example.pack.reading"],
      "version": "1.0.0"
    }
  ],
  "packs": [
    {
      "dependencies": [],
      "id": "com.example.pack.reading",
      "pack_digest": "sha256:9b29e9ca31384d908357bd2ca3bf3f38a29ed6feb5081f0a4c5ccac502426e1a",
      "renames": {"bindings": {}, "properties": {}, "types": {}},
      "resources": [
        {
          "baseline": "85ef3b8c17ef282268a8739563ace939a8efde2feb2079783edafe3bed81ca58",
          "installed": "85ef3b8c17ef282268a8739563ace939a8efde2feb2079783edafe3bed81ca58",
          "kind": "type",
          "name": "reference",
          "path": "plainkeep/types/reference.type.md",
          "source": "types/reference.type.md",
          "version": 2
        },
        {
          "baseline": "482b7cfcfc8e9882ad6eaa9f9ccaa0532843131444af4d9a491641f7225a4b5d",
          "installed": "482b7cfcfc8e9882ad6eaa9f9ccaa0532843131444af4d9a491641f7225a4b5d",
          "kind": "template",
          "path": "templates/Reference template.md",
          "source": "templates/Reference template.md"
        },
        {
          "baseline": "474c9150130ee735981e7585a9cce607b254928e1183e6bb49dddd500c4cbf4b",
          "installed": "474c9150130ee735981e7585a9cce607b254928e1183e6bb49dddd500c4cbf4b",
          "kind": "binding",
          "name": "reference-bookmark",
          "path": "plainkeep/bindings/reference-bookmark.json",
          "source": "bindings/reference-bookmark.json"
        },
        {
          "baseline": "9fe1ead96ff6529efeb082d1efbb6956f22375b4e1ed28b6dcafa37fc5569939",
          "installed": "9fe1ead96ff6529efeb082d1efbb6956f22375b4e1ed28b6dcafa37fc5569939",
          "kind": "view",
          "name": "Unrated bookmarks",
          "path": "plainkeep/views/Unrated bookmarks.view.json",
          "source": "views/Unrated bookmarks.view.json"
        }
      ],
      "version": "1.0.0"
    }
  ],
  "pkf_pack_lock": 1
}
```

All hashes above were computed from the files' [Files App. C7](pkf-0.18-files.md) bytes and checked with the schemas below
(`staged`: kit `vectors/contracts/pack/`).

**`schemas/pack.schema.json`:**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://plainkeep.org/pkf/0.18/schemas/pack.schema.json",
  "title": "PKF 0.18 pack manifest (pack.json)",
  "type": "object",
  "required": ["pkf_pack", "id", "version", "name", "suite", "resources"],
  "properties": {
    "pkf_pack": {"const": 1},
    "id": {"$ref": "contract.schema.json#/$defs/id"},
    "version": {"$ref": "contract.schema.json#/$defs/semver"},
    "name": {"type": "string", "minLength": 1, "maxLength": 200},
    "description": {"type": "string"},
    "license": {"type": "string"},
    "suite": {"type": "string", "pattern": "^0\\.(?:1[8-9]|[2-9][0-9])$"},
    "conventions": {"type": "array", "uniqueItems": true, "items": {"type": "string", "pattern": "^[a-z][a-z0-9-]*$"}},
    "dependencies": {"type": "array", "items": {"$ref": "#/$defs/ref"}},
    "requires_contracts": {"type": "array", "items": {"$ref": "#/$defs/ref"}},
    "resources": {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/resource"}},
    "recommends": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["capability"],
        "properties": {
          "capability": {
            "type": "string",
            "pattern": "^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+@[\\^~=<>0-9][0-9A-Za-z.+<>= -]*$"
          },
          "reason": {"type": "string"}
        },
        "additionalProperties": false
      }
    }
  },
  "patternProperties": {"^x-": true},
  "additionalProperties": false,
  "$defs": {
    "ref": {
      "type": "object",
      "required": ["id", "version"],
      "properties": {
        "id": {"$ref": "contract.schema.json#/$defs/id"},
        "version": {"$ref": "contract.schema.json#/$defs/requirement"}
      },
      "additionalProperties": false
    },
    "hash": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
    "digest": {"type": "string", "pattern": "^sha256:[0-9a-f]{64}$"},
    "path": {
      "type": "string",
      "minLength": 1,
      "maxLength": 1024,
      "pattern": "^(?![/.])(?!.*(?:^|/)\\.\\.?(?:/|$))(?!.*//)[^\\\\\\u0000]*[^/]$"
    },
    "resource": {
      "type": "object",
      "required": ["kind", "path", "hash"],
      "properties": {
        "kind": {"enum": ["type", "template", "contract", "binding", "view", "example", "test", "migration"]},
        "path": {"$ref": "#/$defs/path"},
        "hash": {"$ref": "#/$defs/hash"},
        "name": {"type": "string", "minLength": 1, "maxLength": 256},
        "version": true,
        "type": {"type": "string", "minLength": 1, "maxLength": 256},
        "id": {"$ref": "contract.schema.json#/$defs/id"},
        "digest": {"$ref": "#/$defs/digest"},
        "from": {"type": "integer", "minimum": 1},
        "to": {"type": "integer", "minimum": 2}
      },
      "additionalProperties": false,
      "allOf": [
        {
          "if": {"properties": {"kind": {"const": "type"}}},
          "then": {"required": ["name", "version"], "properties": {"version": {"type": "integer", "minimum": 1}}}
        },
        {"if": {"properties": {"kind": {"const": "template"}}}, "then": {"required": ["type"]}},
        {
          "if": {"properties": {"kind": {"const": "contract"}}},
          "then": {
            "required": ["id", "version", "digest"],
            "properties": {"version": {"$ref": "contract.schema.json#/$defs/semver"}}
          }
        },
        {"if": {"properties": {"kind": {"const": "binding"}}}, "then": {"required": ["name"]}},
        {"if": {"properties": {"kind": {"const": "view"}}}, "then": {"required": ["name"]}},
        {"if": {"properties": {"kind": {"const": "migration"}}}, "then": {"required": ["type", "from", "to"]}},
        {
          "if": {"properties": {"kind": {"enum": ["template", "binding", "view", "example", "test", "migration"]}}},
          "then": {"not": {"required": ["version"]}}
        }
      ]
    }
  }
}
```

**`schemas/pack-lock.schema.json`:**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://plainkeep.org/pkf/0.18/schemas/pack-lock.schema.json",
  "title": "PKF 0.18 pack lock (plainkeep/packs/lock.json)",
  "type": "object",
  "required": ["pkf_pack_lock", "packs", "contracts", "bindings"],
  "properties": {
    "pkf_pack_lock": {"const": 1},
    "packs": {"type": "array", "items": {"$ref": "#/$defs/pack"}},
    "contracts": {"type": "array", "items": {"$ref": "#/$defs/contract"}},
    "bindings": {"type": "array", "items": {"$ref": "#/$defs/binding"}}
  },
  "additionalProperties": false,
  "$defs": {
    "hash": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
    "digest": {"type": "string", "pattern": "^sha256:[0-9a-f]{64}$"},
    "pack": {
      "type": "object",
      "required": ["id", "version", "pack_digest", "dependencies", "renames", "resources"],
      "properties": {
        "id": {"$ref": "contract.schema.json#/$defs/id"},
        "version": {"$ref": "contract.schema.json#/$defs/semver"},
        "pack_digest": {"$ref": "#/$defs/digest"},
        "dependencies": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["id", "version"],
            "properties": {
              "id": {"$ref": "contract.schema.json#/$defs/id"},
              "version": {"$ref": "contract.schema.json#/$defs/semver"}
            },
            "additionalProperties": false
          }
        },
        "renames": {
          "type": "object",
          "required": ["properties", "types", "bindings"],
          "properties": {
            "properties": {"$ref": "#/$defs/renameMap"},
            "types": {"$ref": "#/$defs/renameMap"},
            "bindings": {"$ref": "#/$defs/renameMap"}
          },
          "additionalProperties": false
        },
        "resources": {"type": "array", "items": {"$ref": "#/$defs/resource"}}
      },
      "additionalProperties": false
    },
    "renameMap": {"type": "object", "additionalProperties": {"type": "string", "minLength": 1}},
    "resource": {
      "type": "object",
      "required": ["kind", "source", "path", "baseline", "installed"],
      "properties": {
        "kind": {"enum": ["type", "template", "binding", "view"]},
        "source": {"type": "string", "minLength": 1},
        "path": {"type": "string", "minLength": 1},
        "baseline": {"$ref": "#/$defs/hash"},
        "installed": {"$ref": "#/$defs/hash"},
        "name": {"type": "string"},
        "version": {"type": "integer", "minimum": 1}
      },
      "additionalProperties": false
    },
    "contract": {
      "type": "object",
      "required": ["id", "version", "path", "artifact", "digest", "provided_by"],
      "properties": {
        "id": {"$ref": "contract.schema.json#/$defs/id"},
        "version": {"$ref": "contract.schema.json#/$defs/semver"},
        "path": {"type": "string"},
        "artifact": {"$ref": "#/$defs/hash"},
        "digest": {"$ref": "#/$defs/digest"},
        "provided_by": {"type": "array", "uniqueItems": true, "items": {"type": "string"}}
      },
      "additionalProperties": false
    },
    "binding": {
      "type": "object",
      "required": ["name", "contract", "resolved", "binding_digest"],
      "properties": {
        "name": {"type": "string"},
        "contract": {"$ref": "contract.schema.json#/$defs/id"},
        "resolved": {"$ref": "contract.schema.json#/$defs/semver"},
        "binding_digest": {"$ref": "#/$defs/digest"}
      },
      "additionalProperties": false
    }
  }
}
```

**`schemas/pack-bundle.schema.json`:**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://plainkeep.org/pkf/0.18/schemas/pack-bundle.schema.json",
  "title": "PKF 0.18 offline pack bundle (*.pkfpack.json)",
  "type": "object",
  "required": ["pkf_pack_bundle", "packs"],
  "properties": {
    "pkf_pack_bundle": {"const": 1},
    "packs": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["manifest", "files"],
        "properties": {
          "manifest": {"$ref": "pack.schema.json"},
          "files": {
            "type": "array",
            "items": {
              "type": "object",
              "required": ["path"],
              "properties": {
                "path": {"type": "string", "minLength": 1},
                "text": {"type": "string"},
                "base64": {"type": "string", "contentEncoding": "base64"}
              },
              "oneOf": [{"required": ["text"]}, {"required": ["base64"]}],
              "additionalProperties": false
            }
          }
        },
        "additionalProperties": false
      }
    }
  },
  "additionalProperties": false
}
```

## 8. Upgrades and migrations

### 8.1 Contract upgrades

A new contract version is a new artifact, installed beside the old (§2.3). A binding keeps resolving to the version the lock
records until a previewed **lock update** re-resolves it (§4.2). The preview of a re-resolution, or of a pack upgrade that
ships a new contract version, shows per binding:

- the fields added, removed, or whose datatype or schema changed;
- fields that become required and are unmapped (`binding-required-unmapped`), and the binding edits the pack proposes;
- for every member, whether its view stays valid, becomes invalid (`contract-record-invalid`) or changes value;
- which fields change between writable and read-only.

A binding whose requirement excludes the new version (`^1.0.0` against `2.0.0`) keeps its version; moving it is a binding
edit the person approves. Old versions stay registered while any binding resolves to them.

### 8.2 Migration declarations

A **migration** moves records of one type from one type version to another, by the steps of
[Types §9](pkf-0.18-types.md). It comes from a pack (`migrations/<type>-<from>-<to>.json`), from a breaking type change made
through plainkeep (generated, [Types §9](pkf-0.18-types.md)), or from a person. Its declaration:

| Member | Meaning |
|---|---|
| `pkf_migration` | `1` |
| `type` | The type name, before any local rename (renames are applied to it as to the pack's other files, §6.2) |
| `from`, `to` | Type versions, `from < to` |
| `steps` | The steps, in order ([Types §9](pkf-0.18-types.md)): each `{"op": …, …}` |
| `description` | Text for people |

A pack's migration from 1 to 2 for the `reference` type:

```json
{
  "description": "url becomes source_url; kind web becomes bookmark",
  "from": 1,
  "pkf_migration": 1,
  "steps": [
    {"from": "url", "op": "rename_property", "to": "source_url"},
    {"map": {"web": "bookmark"}, "op": "map_values", "property": "kind"}
  ],
  "to": 2,
  "type": "reference"
}
```

It is checked before use (`migration-invalid`, with the reason): it validates against `schemas/migration.schema.json`
(`schema`); `type` names an active type whose `version` is `to` (`version`); each step names properties the `from`
definition (its snapshot, [Types §9](pkf-0.18-types.md)) or the `to` definition declares, as the step requires
(`property`); `map_values` targets are valid under `to` (`values`). Migrations chain: records at version 1 of a type at
version 3 need 1→2 and 2→3, applied in order in one run; a gap is `migration-invalid` (reason `chain`).

**`schemas/migration.schema.json`:**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://plainkeep.org/pkf/0.18/schemas/migration.schema.json",
  "title": "PKF 0.18 migration declaration",
  "type": "object",
  "required": ["pkf_migration", "type", "from", "to", "steps"],
  "properties": {
    "pkf_migration": {"const": 1},
    "type": {"type": "string", "minLength": 1, "maxLength": 256},
    "from": {"type": "integer", "minimum": 1},
    "to": {"type": "integer", "minimum": 2},
    "description": {"type": "string"},
    "steps": {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/step"}}
  },
  "additionalProperties": false,
  "$defs": {
    "prop": {"type": "string", "minLength": 1, "maxLength": 256},
    "scalar": {"type": ["string", "number", "boolean"]},
    "step": {
      "oneOf": [
        {
          "type": "object",
          "required": ["op", "from", "to"],
          "properties": {"op": {"const": "rename_property"}, "from": {"$ref": "#/$defs/prop"}, "to": {"$ref": "#/$defs/prop"}},
          "additionalProperties": false
        },
        {
          "type": "object",
          "required": ["op", "property", "map"],
          "properties": {
            "op": {"const": "map_values"},
            "property": {"$ref": "#/$defs/prop"},
            "map": {"type": "object", "minProperties": 1, "additionalProperties": {"type": "string"}},
            "lossy": {"type": "boolean"}
          },
          "additionalProperties": false
        },
        {
          "type": "object",
          "required": ["op", "property", "value"],
          "properties": {
            "op": {"const": "set_value"},
            "property": {"$ref": "#/$defs/prop"},
            "value": {"oneOf": [{"$ref": "#/$defs/scalar"}, {"type": "array", "items": {"$ref": "#/$defs/scalar"}}]},
            "when": {"enum": ["absent", "absent-or-null"]}
          },
          "additionalProperties": false
        },
        {
          "type": "object",
          "required": ["op", "property", "lossy"],
          "properties": {"op": {"const": "remove_property"}, "property": {"$ref": "#/$defs/prop"}, "lossy": {"const": true}},
          "additionalProperties": false
        },
        {
          "type": "object",
          "required": ["op", "property"],
          "properties": {"op": {"enum": ["wrap_list", "unwrap_list"]}, "property": {"$ref": "#/$defs/prop"}},
          "additionalProperties": false
        },
        {
          "type": "object",
          "required": ["op", "to_type"],
          "properties": {"op": {"const": "retype"}, "to_type": {"type": "string", "minLength": 1, "maxLength": 256}},
          "additionalProperties": false
        }
      ]
    }
  }
}
```

### 8.3 Planning and applying a migration

A migration is applied by one previewed plan through [Operations §7](pkf-0.18-operations.md), never on reading:

1. **Select** the records: those of the type whose applicable definition ([Types §9](pkf-0.18-types.md)) is the `from`
   version. For a type without `record_versions` every record of the type is selected and the preview says that versions
   were not recorded. The person may narrow the selection.
2. **Compute** each record's after-bytes by applying the steps ([Types §9](pkf-0.18-types.md)). A record on which a step is
   inapplicable or whose result introduces a fault is left out and reported (`migration-step-inapplicable`).
3. **Record preconditions**: each record's before raw hash ([Files App. C4](pkf-0.18-files.md)) and after raw hash.
4. **Secure rollback evidence** (§8.4). Without it the plan is refused (`migration-no-rollback`) unless the person waives
   it explicitly in the preview.
5. **Preview**: per record, the diff, the contract views that change (§4.4), and every record left out with its reason.
6. **Apply** each record as narrow edits with its precondition (a `rename_property` step is Operations' `rename_key`, which
   keeps the key's position and value bytes, [Operations §4](pkf-0.18-operations.md)). A record whose current raw hash differs from its before
   hash is skipped and reported (`migration-precondition-failed`); the rest proceed.

**The run record.** Every migration run writes `plainkeep/packs/migrations/<run id>.json` (a PKF JSON file) in the same plan
as its first edit, and updates it as records are applied; the run id is the UTC start time and the first eight hex digits of
the plan digest, `20261213T120000Z-1a2b3c4d`. It holds:

| Member | Meaning |
|---|---|
| `pkf_migration_run` | `1` |
| `run`, `type`, `from`, `to` | The run id and the migration |
| `migration` | `{"source": "pack" \| "generated" \| "person", "pack": <pack id@version, for a pack>, "hash": <raw hash of the declaration>}`; the declaration's bytes are kept beside it as `<run id>.migration.json` |
| `evidence` | `{"kind": "pin" \| "git" \| "preimages" \| "waived", "ref": <pin id, commit id or folder>}` (§8.4) |
| `state` | `planned`, `applying`, `applied`, `partial` or `rolled-back` |
| `records` | Per record, sorted by path: `path`, `before`, `after` (raw hashes), `outcome` (`pending`, `migrated`, `skipped`, `held`, `rolled-back`) and the diagnostic for the last three |

**Resumable and idempotent.** A run interrupted part way is `partial` (`migration-partial`, warning). Resuming it re-reads
the run record: a record whose current hash equals `after` is done; one whose hash equals `before` is applied; any other is
`migration-precondition-failed`. Running the same migration again over migrated records changes nothing, because they are no
longer selected (their applicable definition is `to`) or, without `record_versions`, because every step is a no-op on a
migrated record. Every step of [Types §9](pkf-0.18-types.md) is idempotent on its own; a `map_values` whose map sends a
value to another key of the same map (`a → b`, `b → c`) is not, and in a type without `record_versions` such a migration is
`migration-invalid` (reason `not-idempotent`). [Types §9](pkf-0.18-types.md)'s vectors include the second application.

### 8.4 Rollback evidence and rollback

Before a migration edits any record, the plan secures one of, in this order:

1. a **pin** of the store revision before the run ([Storage §6](pkf-0.18-storage.md)), when the vault is in a store that
   supports pins; `ref` is the pin id;
2. a **Git commit** containing the selected records' before-bytes, when the vault is a Git working tree whose selected
   paths are unmodified relative to `HEAD` ([Hosts §3](pkf-0.18-hosts.md)); `ref` is the commit id. plainkeep never
   commits for this purpose without the person's approval of that commit in the same preview;
3. **pre-images**: a copy of each selected record's bytes in `plainkeep/packs/migrations/<run id>/<n>.preimage`, numbered
   in path order (`.preimage` keeps them from being notes); `ref` is that folder.

A removed value (`remove_property`, always `lossy`) is recoverable only from this evidence, which is why a migration without
evidence is refused by default.

**Rollback** is a previewed plan that restores, for each migrated record, its before-bytes from the evidence, **only where
the record's current raw hash equals its `after` hash**. A record changed since the migration keeps its current bytes and is
reported `migration-rollback-conflict` for a person to resolve. The run's `state` becomes `rolled-back` when every record is
restored. A rollback never changes the type note: lowering a type's `version` is a separate type change.

## 9. mdbase compatibility

PKF pursues compatibility with mdbase's data contracts: where a published mdbase contract has the meaning a type needs, PKF
uses it and defines no competing one; where PKF defines a contract, its artifact is a valid mdbase contract. PKF keeps its
own physical format, safety rules and hosting. Everything in this section is `staged`: it was checked against the published
mdbase 0.3 specification and catalogue (13 December 2026), not against an mdbase implementation, and is the subject of the
M2 "mdbase pack interop" investigation ([Core r18](../engine/core-r18.md)).

Sources: [mdbase 0.3 specification](https://mdbase.dev/spec/) (chapter 05A Data Contracts; the type packs profile
`type_packs/0.1`), the [contract catalogue](https://mdbase.dev/contracts/) and the
[SDK's contract API](https://mdbase.dev/sdk/contracts/).

### 9.1 The same artifact

A PKF contract artifact (§2.2) is an mdbase contract's frontmatter with `record_schema` and `binding_schema` inline as
`value`, plus `x-pkf`, an `x-` member mdbase gives no discovery, conformance or authority meaning. The contract digest is
mdbase's (§2.3). So:

- a PKF reader accepts any mdbase `record` contract once converted (§9.2), and computes the digest mdbase publishes;
- an mdbase reader accepts any PKF contract once written as Markdown (§9.4), and computes the same digest.

### 9.2 Importing an mdbase contract

An mdbase contract is a Markdown file (`_contracts/<id>/<version>.md` in an mdbase collection; `contracts/<id>/<version>.md`
in a type pack). Importing it writes a PKF artifact:

1. Read its YAML frontmatter as JSON (the members of §2.2). A frontmatter that is not a `record` contract is kept inert
   (§2.5).
2. Resolve each schema's `ref`, relative to the contract file, within the same collection or pack, to the referenced JSON
   Schema's value, and write it as `value`. A `ref` that leaves the collection or pack, or a schema with its own external
   `$ref`, is refused (`contract-invalid`, reason `external-ref`).
3. Write `x-pkf`: `documentation` is the Markdown body; `fields` has one entry per record-schema property, its datatype
   inferred by this table, which a person may correct in the preview (`x-pkf` is outside the digest):

   | Property schema | Datatype |
   |---|---|
   | `enum` | `enum` |
   | `type: string` with `format: date`, `date-time`, `uri`, `email` | `date`, `datetime`, `url`, `email` |
   | other `type: string` | `text` |
   | `type: number` or `integer` | `number` |
   | `type: boolean` | `boolean` |
   | `type: array` with string items, `uniqueItems: true` and an item `enum` | `set` |
   | `type: array` with string items | `list` |
   | anything else | `structured` |

4. Compute the digest. When the source states one (a type pack's `provides` entry, the catalogue), the two MUST be equal
   (`contract-mdbase-digest-mismatch` refuses the import otherwise).

Verified for `mdbase.contact` 1.0.0: the converted artifact (shown here with its schema elided) has the digest mdbase
publishes, `sha256:49cfe15403dfc741a693e89a2f4d2857de306f391d02cb03e67bfaf0aa1d6b0d`.

```json
{
  "kind": "mdbase.contract",
  "contract_type": "record",
  "id": "mdbase.contact",
  "version": "1.0.0",
  "name": "Contact",
  "record_schema": {"dialect": "json-schema-2020-12", "value": {"…": "the resolved mdbase.contact 1.0.0 schema"}},
  "x-pkf": {
    "format": 1,
    "fields": {
      "birthday": {"datatype": "date"},
      "kind": {"datatype": "enum"},
      "name": {"datatype": "text"},
      "organisation": {"datatype": "text"},
      "primary_email": {"datatype": "email"},
      "primary_phone": {"datatype": "text"}
    },
    "documentation": "# Contact\n\nThis contract exposes …"
  }
}
```

### 9.3 mdbase type packs

PKF reads an mdbase type pack as a **source of contracts**: its contract resources are imported (§9.2) and pinned in the
lock with `provided_by` naming the mdbase pack id and version. Its **types are not converted**: an mdbase type's authored
form is a JSON Schema, and PKF has no rule that turns a JSON Schema into a type note ([Types §6](pkf-0.18-types.md)).
Instead, the import preview offers, for each contract, to bind it to an existing local type (§6.2, "adopt"), or to install
a PKF pack that implements it. mdbase's `managed` resources, `mdbase.lock.yaml` and its assessment digest are not written:
the PKF lock records what was imported.

### 9.4 Mirroring to mdbase

The mdbase host profile writes a generated mirror ([Hosts §5](pkf-0.18-hosts.md)). For contracts and bindings the mirror's
content is fixed here:

- **Contracts**: each pinned `record` contract as `contracts/<id>/<version>.md`: frontmatter = the artifact without
  `x-pkf`, with schemas inline; body = `x-pkf.documentation`. Its digest is unchanged.
- **`implements`**: each generated type file gets one entry per active binding of the type:
  `{"contract": <id>, "version": <the binding's requirement>, "fields": {<contract field>: <property name>}, "binding":
  <binding>}`, where `fields` holds the fields whose source is a property (a string or `{"property": p}` without `values`).
  mdbase maps fields directly and never renames values ([mdbase 0.3, chapter 05A, "Type Implementations"](https://mdbase.dev/spec/)),
  so a computed, constant or value-map source has no mdbase form: such an optional field is left out of the entry, and a
  binding with such a source for a required field, or with `kinds`, produces no entry. Each omission is reported by the
  mirror as `mdbase-unmapped` ([Hosts §5](pkf-0.18-hosts.md)).

### 9.5 Catalogue alignment

Checked against [mdbase.dev/contracts](https://mdbase.dev/contracts/) on 13 December 2026:

| Need | Contract PKF uses | Why |
|---|---|---|
| A person, an address-book contact | `mdbase.person` 2.0.0, `mdbase.contact` 1.0.0 | Published; the knowledge pack's `person` implements `mdbase.person` ([Conventions §1](pkf-0.18-conventions.md)) |
| An agent's memory | `mdbase.memory` 1.0.0 | Published; the agent pack's `memory` implements it |
| A daily note | `mdbase.daily-note` 1.0.0 | Published; journal entries of kind `day` implement it |
| A comment, a saved view | `mdbase.comment` 1.0.0, `mdbase.view` 1.0.0 | Published; watched. PKF's saved views are [Query §7](pkf-0.18-query.md)'s, not records, so no PKF type implements `mdbase.view` in 0.18 |
| A task | `org.plainkeep.contract.task` 1.0.0 | mdbase's catalogue has no general task contract. `tasknotes.task` (pre-release `0.3.0-rc` versions) requires `status` and `dateCreated` and an application-specific binding, so it is one application's contract, not a general one |
| A bookmark | `org.plainkeep.contract.bookmark` 1.0.0 | None published |
| An asset, a skill, a collection, a source | `org.plainkeep.contract.*` candidates ([Conventions](pkf-0.18-conventions.md)) | None published |

Every `org.plainkeep.contract.*` contract is offered upstream to mdbase's catalogue through the proposal process
([Conformance §8](pkf-0.18-conformance.md)); if mdbase publishes an equivalent, PKF's next pack version binds to it.

### 9.6 Differences

| Topic | mdbase 0.3 | PKF 0.18 |
|---|---|---|
| Contract view input | Effective frontmatter (after defaults) | Persisted values (§4.4): a creation default is never presented as stored |
| Field mapping | Direct field paths and JSON Pointers, nested values | Top-level properties, value maps, computed values and constants (§3.3); no nested paths |
| Value vocabulary | Binding policy (`completed_values`), values unchanged | Value maps with per-value reversibility (§3.3), and binding policy where a contract defines one |
| Where a mapping lives | `implements` entries inside the type file | Separate binding files, active only when the type note lists them (§3.2) |
| Membership by kind | None | `kinds` (§3.2) |
| Pack ownership | `managed` and `seed` resources | Seeds only for vault-owned resources; contracts pinned (§7.1) |
| Lock | `mdbase.lock.yaml` at the collection root | `plainkeep/packs/lock.json` (§7.4) |
| Implementation digest | Defined over the type's schema and the `implements` entry | The binding digest (§3.6) with the type's schema digest, composed by [Records §4](pkf-0.18-records.md) |
| Event and action contracts | Defined | Kept inert (§2.5) |
| Version requirements | npm subset, pre-releases inside bounds match | The same (§2.4) |

## 10. Claims and diagnostics

### 10.1 The claim `contracts`

An implementation that claims `contracts` (part "contracts 0.18") also claims `types`, and MUST:

- register contracts (§2), computing contract digests and artifact hashes byte-identically to the vectors;
- check bindings, resolve them and compute members and contract views (§§3–4), and compile contract queries (§4.5);
- carry out contract writes by the nine rules and the algorithm of §5;
- detect collisions and apply renames (§6);
- verify, install, upgrade and remove packs, and read and write the lock and baselines, byte-identically to the vectors
  (§7);
- plan, apply, resume and roll back migrations with rollback evidence (§8);
- report every diagnostic below that it can observe.

A claim MAY list limits (`limits: ["read-only"]` for an implementation that resolves and presents contract views but never
writes through them or installs packs; `["no-migrations"]`). mdbase import and mirroring (§9) are not part of the claim:
the mirror is claimed with the mdbase host profile ([Hosts §5](pkf-0.18-hosts.md)). The packs an implementation ships and has checked are
listed as profiles of the claim (`{"claim": "contracts", "profiles": ["pack:org.plainkeep.pack.agent@1.0.0"]}`), in the
profile grammar of [Conformance §2](pkf-0.18-conformance.md).

The kit holds `schemas/contract.schema.json`, `binding.schema.json`, `pack.schema.json`, `pack-lock.schema.json`,
`migration.schema.json` and `pack-bundle.schema.json` as given in this part, and the vectors under `vectors/contracts/`:
digests (including the mdbase contacts), binding checks, compatibility, views, query compilation, the M3 proof (§5.6),
writes and refusals, collisions and renames, packs, locks, upgrades and migrations. Everything is `staged` until run against
an implementation ([Conformance](pkf-0.18-conformance.md)).

### 10.2 Diagnostics

Effects: **refuse** stops the operation or rejects the file; **hold** keeps the file as found and holds what depends on it;
**report** only reports.

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `contracts-without-types` | warning | hold | `contracts` is enabled without `types`; contracts are inert |
| `contract-invalid` | error | hold | An artifact fails §2.6 checks 1–4; `reason`: `json`, `schema`, `path`, `record-schema`, `binding-schema`, `external-ref`, `number`, `fields`, `field-datatype`. Not registered |
| `contract-type-unsupported` | info | hold | An `event` or `action` contract; kept inert |
| `contract-conflict` | error | hold | Two artifacts of one id and version with different digests; neither is used |
| `contract-modified` | error | hold | An installed artifact's bytes differ from the lock's `artifact`; not used until restored or re-pinned |
| `contract-unlocked` | warning | hold | A registered contract with no lock entry; readable, writes through it held |
| `contract-not-found` | warning | hold | A binding or pack names a contract id with no registered version; the binding is inactive |
| `contract-version-mismatch` | warning | hold | No registered version satisfies a requirement, or the lock's resolved version no longer does |
| `contract-mdbase-digest-mismatch` | error | refuse | An imported mdbase contract's computed digest differs from its published one |
| `binding-invalid` | error | hold | A binding fails §3.5 checks 1–5; `reason`: `json`, `schema`, `name`, `field-unknown`, `property`, `values`, `kinds`, `const`, `binding-values`, `requirement`. Inactive |
| `binding-unlisted` | info | report | A binding no type note lists, or listed by a type its `type` does not name; inactive |
| `binding-duplicate` | error | hold | A type lists two bindings to one contract id; both inactive |
| `binding-required-unmapped` | error | hold | A required contract field has no compatible source; inactive |
| `binding-field-incompatible` | warning | report | An optional field's source has an incompatible datatype; left unmapped |
| `binding-field-read-only` | info | report | The binding's read-only fields, each with its reason |
| `binding-type-version` | warning | report | A binding's `type_version` differs from its type's `version` |
| `binding-unlocked` | info | report | A binding resolved without a lock entry (§4.2) |
| `contract-record-invalid` | warning | report | A member's contract view fails the record schema; on a write that introduces it, the write is refused |
| `contract-value-unmapped` | warning | report | A value-mapped property holds a value the map lacks; the field is left out of the view |
| `contract-field-unavailable` | info | report | A `convention` source whose convention this implementation does not implement; the field is left out |
| `contract-field-read-only` | error | refuse | A write sets or unsets a read-only field; `reason`: `computed`, `const`, `lossy`, `mapped-twice`, `value-ambiguous`, `value-unmapped`, `incompatible` |
| `contract-field-unknown` | error | refuse | A write names a field the contract lacks or the binding leaves unmapped; reason `title` for a create without a title |
| `contract-binding-required` | error | refuse | A create names no binding, or the record's type has no active binding to the contract |
| `contract-filter-unsupported` | error | refuse | A contract query uses a field whose source cannot be compiled, or orders by fields with different sources (reason `order`) |
| `vocabulary-rename` | info | report | A local rename (§6.2) applied in a preview |
| `pack-invalid` | error | refuse | A pack or bundle fails §§7.2–7.3; `reason`: `schema`, `unlisted`, `missing`, `hash`, `path`, `type`, `digest`, `name`, `suite`, `requirement`, `bundle` |
| `pack-conflict` | error | refuse | An install or upgrade has an unresolved collision (§6) |
| `pack-dependency-missing` | error | refuse | A dependency or required contract no available version satisfies |
| `pack-dependency-cycle` | error | refuse | Pack dependencies form a cycle |
| `pack-preview-stale` | error | refuse | The assessment digest changed between approval and apply |
| `pack-downgrade` | warning | hold | An install of an older version over a newer one; needs an explicit choice |
| `pack-in-use` | warning | hold | A removal would remove a contract an active binding resolves to; kept |
| `pack-lock-invalid` | warning | report | The lock is unreadable or of an unknown version; treated as absent |
| `pack-lock-stale` | info | report | A lock entry whose file or `pack` value is gone |
| `pack-lock-mismatch` | warning | report | A type note's `pack` version differs from the lock's |
| `pack-unlocked` | info | report | A type note with `pack` and no lock entry |
| `pack-baseline-missing` | warning | report | No baseline bytes matching the lock; upgrades are two-way |
| `migration-invalid` | error | refuse | A migration declaration fails §8.2 or §8.3; `reason`: `schema`, `version`, `property`, `values`, `chain`, `not-idempotent` |
| `migration-precondition-failed` | warning | hold | A record changed after the migration was planned; skipped |
| `migration-no-rollback` | error | refuse | No rollback evidence and no explicit waiver |
| `migration-rollback-conflict` | warning | hold | A record changed after migration; not restored |
| `migration-partial` | warning | report | A run stopped part way; resumable |

Codes other parts own that this part uses: `vocabulary-conflict`, `inverse-conflict`, `type-version-ahead`,
`migration-step-inapplicable` (Types); `json-file-invalid` (Files); `mdbase-unmapped` (Hosts); the outcomes of checked
writes and plans (Operations).

## 11. Changes

This part is new in 0.18. Decisions are in [Page 39](../pages/39-review-response.md).

**New**

- §§1–2: contracts as immutable, versioned JSON artifacts pinned by digest; the contract digest is mdbase's; the
  `contracts` feature; contract types limited to `record` (R182, R158, R183).
- §3: bindings as separate files, active only when both the type note and the binding agree; property, value-map, computed
  and constant sources; the datatype compatibility table; the binding digest (R180, R182).
- §4: the offline registry, resolution to one exact version, members, contract views, contract queries compiled to Query
  level 1 (R182).
- §5: the nine rules for writing through a contract, the write algorithm, creates that name a binding, and the M3 proof of
  two local schemas behind one contract (R182, R242).
- §6: vocabulary collisions and local renames recorded in the lock and replayed on upgrade (R181).
- §7: packs with `pack.json` and the R184 layout, seed and pinned resources, dependencies, the offline `.pkfpack.json` form,
  the assessment digest, no code at install, recommendations by capability (R184).
- §8: contract upgrades beside old versions; migration declarations, plans with per-record preconditions, rollback evidence,
  run records, resume and rollback (R180, R184).
- §9: mdbase compatibility: the same artifact and digest, import, type packs as contract sources, the mirror's contracts and
  `implements`, catalogue alignment (R158, R183, R242's M2 investigation).
- §1: the cut list: inheritance, executable definitions, arbitrary transforms, event and action contracts, nested fields
  (R185).
- §§2.4, 9.5, 10.1: publication of `org.plainkeep.*` contracts through the proposal process and the kit's schemas and
  vectors (R238, R239).

**Changed** (from [Types 0.16 §10](pkf-0.16-types.md))

- The library becomes packs: `library: <name>@<version>` on a type note becomes `pack: <pack id>@<semver>`
  ([Types §3](pkf-0.18-types.md)); items are pack resources (R184).
- The lock moves from `plainkeep/types/library.lock` (`pkf_library_lock`) to `plainkeep/packs/lock.json`
  (`pkf_pack_lock`), adds pack digests, dependencies, renames, contracts and bindings, and is written in the canonical JSON
  file form of [Files App. C7](pkf-0.18-files.md) (R184, R176).
- Baselines move from `plainkeep/types/baseline/<name>@<version>.<part>.baseline` to
  `plainkeep/packs/baseline/<pack id>@<version>/<source>.baseline`, and cover bindings and views (R184).
- The three-way upgrade is unchanged for type notes and templates, extends to bindings and views, applies renames to theirs
  first, and never merges contracts (R184).
- The 0.16 starter set and packs become the convention packs of [Conventions §1](pkf-0.18-conventions.md) and the packs of
  §7.9 (R184).
- Codes renamed with the library: `library-lock-invalid` → `pack-lock-invalid`, `library-lock-stale` →
  `pack-lock-stale`, `library-lock-mismatch` → `pack-lock-mismatch`, `library-unlocked` → `pack-unlocked`,
  `library-baseline-missing` → `pack-baseline-missing`. The `library-*` codes are retired and never reused (R184).

**Removed**

- Types 0.16 §10.5's deferral of application contracts: contracts are this part (R182).
- The reserved status of `implements` in type notes: it lists bindings ([Types §3](pkf-0.18-types.md)) (R180).
- The single library catalogue name (`library` in the lock): packs are identified by their own ids (R184).
