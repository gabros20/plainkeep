---
doc: pkf-0.18-storage
title: "PKF 0.18 · Storage"
kind: spec
status: current
supersedes: pkf-0.17-storage
date: 2026-12-13
---
# PKF 0.18 · Storage

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **Replaces:** [Storage 0.17](pkf-0.17-storage.md) (with [Inventory](pkf-0.18-inventory.md), [Transfer](pkf-0.18-transfer.md) and [Store-SQL](pkf-0.18-store-sql.md))

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Inventory](pkf-0.18-inventory.md) · [Store-SQL](pkf-0.18-store-sql.md) · [Transfer](pkf-0.18-transfer.md) · [Operations](pkf-0.18-operations.md) · [Query](pkf-0.18-query.md) · [Collaboration](pkf-0.18-collaboration.md) · [Storage adapters](../engine/storage-adapters-1.md)

This part says how a logical vault ([Inventory §2](pkf-0.18-inventory.md)) is kept by a **store** and changed
safely: revisions and their lineage, where bytes are placed under each physical profile, the publication protocol,
write authority and fencing, pins, retention and collection, the decoded index and other projections, the public read
views, the independence test, and what a hosted service reserves. The SQL that implements it is
[Store-SQL](pkf-0.18-store-sql.md); how an engine drives it is [Storage adapters](../engine/storage-adapters-1.md) and
[Core r18 §§5, 7](../engine/core-r18.md). It carries the claims `store-database`, `independent-read` and
`independent-publish`. MUST, SHOULD and MAY follow RFC 2119.

## 1. Scope

**The bytes are the vault; the database is a store of them.** In a database store the database is the source of
truth for the inventory, the exact bytes of notes and configuration, the manifests, the revisions and the
coordination state. An object namespace holds every other byte string, addressed only by raw hash. Rows decoded from
the bytes (`notes`, `note_props`, `links` …) are an index: dropping and rebuilding them gives the same rows (§7).

### 1.1 What this part owns

| Owned here | Owned elsewhere |
|---|---|
| Revisions, generations and lineage; the revision reference (§2) | The logical vault, `pkf-tree/2`, what a round trip keeps: [Inventory](pkf-0.18-inventory.md) |
| Physical profiles, the placement rule, manifest deltas, the object namespace, the descriptor, declared limits (§3) | Tables, constraints, SQL procedures, view columns, backend limit values: [Store-SQL](pkf-0.18-store-sql.md) |
| The publication protocol and its contention rule (§4) | Requests, preconditions, outcomes, rebase: [Operations](pkf-0.18-operations.md) |
| The authority record, terms, path terms and fencing (§5) | The move state machine: [Transfer §3](pkf-0.18-transfer.md); collaborative document owners: [Collaboration §4](pkf-0.18-collaboration.md) |
| Pins, retention, the live set and collection (§6) | Snapshots, backups, restore and generation claims: [Transfer §§5–7](pkf-0.18-transfer.md) |
| Projections, read modes, the decoded index and its integrity (§7) | The Files codec and resolver: [Files](pkf-0.18-files.md); filter compilation: [Query §6](pkf-0.18-query.md) |
| The public read views' contract (§8); the independence test (§9); hosting reservations (§10) | The change envelope's JSON and the engine's adapters: [Core r18 §§5, 7](../engine/core-r18.md) |

### 1.2 Terms

| Term | Meaning |
|---|---|
| **Store** | One encoding of one vault lineage under one publishing authority, with a `store_id`: a folder, a `pkf-store/3` database with its object namespace, or a SQLite snapshot artifact (§3) |
| **Profile** | A versioned physical arrangement of a store: `folder`, `sqlite-directory`, `sqlite-snapshot`, `postgres-object`, `edge-object` (§3) |
| **Revision** | One published event of a lineage, identified by `store_id`, `generation` and `sequence` (§2) |
| **Generation** | A segment of a store's lineage. A restore starts a fresh one (§2.3) |
| **Head** | The store's current revision |
| **Revision record** | The immutable description of one revision (§2.2) |
| **Content** | Database-class bytes kept in the database, keyed by raw hash: a `contents` row or a chunked blob (§3) |
| **Object** | Object-class bytes kept in the object namespace at `objects/sha256/<raw hash>` (§3.5) |
| **Location** | Where one entry's bytes are kept: `db`, `chunked`, `bucket` or `folder` (§3.2) |
| **Manifest delta** | A stored form of a manifest as changes to another (§3.4) |
| **Read set** | Every input a publication's plan depends on: each path with the raw hash (or absence) it read, and each named predicate (§4.1) |
| **Reservation** | A durable record that a byte string is about to be referenced, which keeps it from collection (§6.3) |
| **Writer term** | The store's fencing number for write authority; compared with the generation as a pair (§5.2) |
| **Path term** | The fencing number of one path while a collaborative session holds it (§5.3) |
| **Pin** | A record that keeps a revision, its manifests and their bytes (§6.1) |
| **Projection** | Any state derived from revisions: the decoded index, typed projections, search indexes, the public views (§7) |
| **Independent program** | A program with no plainkeep code that reads or publishes a store through the published schema (§9) |

## 2. Revisions and lineage

A **tree hash identifies content; a revision identifies an event.** Two revisions may have equal trees (a revert, a
restore, a copy); they are still two events. No program treats a sequence number alone, or a tree alone, as a
revision.

### 2.1 Revision fields

Every revision has these fields:

| Field | Value |
|---|---|
| `store_id` | The store: `st_` and 20 lowercase base32 characters (`a`–`z`, `2`–`7`), random, chosen when the store is created. It names the store, never a note; it is not a PKF id |
| `generation` | The lineage segment, an integer from 1 (§2.3) |
| `sequence` | The revision's number within its generation, from 1; each publication in a generation adds exactly 1 |
| `parent_revision` | The revision this one was published on top of, as a revision reference (§2.4); `null` only for the first revision of a store created empty or by an import that starts a new lineage |
| `vault_tree` | The tree hash of the vault manifest ([Inventory §3](pkf-0.18-inventory.md)) |
| `host_tree` | The tree hash of the host overlay ([Inventory §2](pkf-0.18-inventory.md)), or `null` |
| `root_trees` | A map from declared root name to root manifest tree hash; `{}` when none |
| `writer_term` | The writer term the publication presented (§5.2) |
| `publication_id` | `pb_` and 20 lowercase base32 characters, random, unique within the store. A writer chooses it before it begins, so a lost acknowledgement is settled by looking it up |
| `published_at` | RFC 3339 UTC time of publication, by the writer's clock |

### 2.2 The revision record

A **revision record** is the immutable JSON object that describes one revision. A store keeps it beside the
revision's columns ([Store-SQL §2](pkf-0.18-store-sql.md)); a bucket snapshot keeps it as `head.json`
([Transfer §5](pkf-0.18-transfer.md)):

```json
{
  "pkf_revision": 1,
  "store_id": "st_q7m2c4kaa7dqe5bjc2d4",
  "generation": 3,
  "sequence": 42,
  "parent_revision": "rev:st_q7m2c4kaa7dqe5bjc2d4/3/41",
  "vault_tree": "7eb4bee500834f732829bcc7f485c1b8a7be8e7e69bd99ee99922364efb1d844",
  "host_tree": null,
  "root_trees": {"files": "0d1f…"},
  "writer_term": 7,
  "publication_id": "pb_m4qz7c2kaa7dqe5bjc2d",
  "published_at": "2026-12-13T09:30:00Z",
  "cause": "publish",
  "origin_revision": null,
  "writer": "cloud-eu-1/worker-7",
  "actor": null,
  "actors": ["human:anna", "agent:claude-fable-5.2"],
  "principal": "human:anna",
  "request_id": "rq-5d2…"
}
```

Beyond the fields of §2.1:

| Field | Rule |
|---|---|
| `pkf_revision` | `1` |
| `cause` | `create` (the first revision of a new store with no origin), `publish` (an ordinary publication), `generation-start` (the first revision of a generation after a restore, §2.3), `transfer-activation` (the first revision of a transfer destination, [Transfer §3](pkf-0.18-transfer.md)) |
| `origin_revision` | On `transfer-activation`, and on `create` by an import or fork, the source's revision reference (or, for a folder source, the capture's manifest hash prefixed `capture:`); else `null` |
| `writer` | The publishing program instance. A label, not a credential |
| `actor` | The one actor the change is attributed to ([Records §10](pkf-0.18-records.md)), or `null` |
| `actors` | Optional. Every actor whose changes the publication contains, ordered by actor string; set by a collaborative publication ([Collaboration §7](pkf-0.18-collaboration.md)). When it has exactly one member, `actor` equals it |
| `principal`, `request_id` | The request the publication applied ([Operations §3](pkf-0.18-operations.md)), both or neither; `null` for an independent program |
| `device` | Optional, bucket snapshots of a backup only: the tree hash of the engine's recovery manifest ([Core r18 §13](../engine/core-r18.md)) |

Revision records are immutable. Readers ignore fields they do not know. The head is the store's current revision; in
a database store it is the head row of [Store-SQL §2](pkf-0.18-store-sql.md), and the revision record with the
greatest `sequence` of the current generation is always the head's. A folder store has no revision rows: the engine
records its own publications with these fields in device state, and a folder capture names its manifests and
consistency instead ([Inventory §6](pkf-0.18-inventory.md), [Core r18 §5](../engine/core-r18.md)).

### 2.3 Generations

A **generation** is a segment of a lineage in which sequences grow by one from 1.

| Event | Generation | First revision |
|---|---|---|
| A store is created empty, or by an import or fork that starts a new lineage | 1 of a new `store_id` | `create`; `origin_revision` names the source, if any |
| A transfer destination activates | 1 of a new `store_id` | `transfer-activation`; `origin_revision` names the source revision |
| A restore over the same store (point-in-time recovery, rollback, a service recovery) | the greatest claimed generation + 1, claimed by [Transfer §7](pkf-0.18-transfer.md) | `generation-start`; `parent_revision` names the restored revision |

- A store records every generation it has claimed: its number, reason, the parent revision a restore started from,
  and the transfer or restore that claimed it ([Store-SQL §2](pkf-0.18-store-sql.md)). When generation g+1 starts from
  revision (g, n₀), every revision (g, n) with n > n₀ is **retired**: a fact of history on which nothing is accepted
  ([Transfer §7](pkf-0.18-transfer.md)).
- Sequences restart in a new generation. Snapshots, receipts, cursors, pins, terms, path terms and collaborative
  documents of an old generation are never reused under the new one (§10).
- **A byte-exact copy** of a store (a backup copied unchanged) keeps its `store_id` and generation. Two stores that
  claim one `store_id` and generation and then diverge are detected at the first exchange of revisions
  ([Core r18 §3](../engine/core-r18.md)).
- **A deliberate fork** is a new lineage: a new `store_id`, generation 1, `origin_revision` recorded.

### 2.4 Revision references

A revision is written as a **revision reference**:

```abnf
revision-ref = %s"rev:" store-id "/" generation "/" sequence
store-id     = %s"st_" 20( %x61-7A / %x32-37 )       ; lowercase base32
generation   = pos-number
sequence     = pos-number
pos-number   = %x31-39 *DIGIT                         ; decimal, no leading zeros
DIGIT        = %x30-39
```

For example `rev:st_q7m2c4kaa7dqe5bjc2d4/3/42`. The reference is the form in revision records, receipts, change
envelopes, cursors, pins and query results ([Core r18 §3](../engine/core-r18.md) uses the same spelling). Two
references are equal when their bytes are equal.

## 3. Placement and physical profiles

### 3.1 Profiles

A **profile** is a named, versioned physical arrangement. Every store declares exactly one, with its placement rule
and its limits (§3.7), in its descriptor (§3.6).

| Profile | What it is | Database-class bytes | Object-class bytes | Status |
|---|---|---|---|---|
| `folder` | Native files in a folder or Git working tree; Core's device SQLite index beside it ([Core r18 §3](../engine/core-r18.md)) | the files | the files | Normative ([Inventory §4](pkf-0.18-inventory.md)) |
| `sqlite-directory` | A `pkf-store/3` SQLite database and a SHA-256 object directory | `contents` rows (`db`) | object directory (`bucket`) | Reference local store; `staged` until M1 |
| `sqlite-snapshot` | One immutable SQLite file holding a pinned revision and every byte it names, with the public views ([Transfer §4](pkf-0.18-transfer.md)) | `contents` rows (`db`) | chunked rows inside the file (`chunked`) | Export artifact; read-only; `staged` |
| `postgres-object` | A `pkf-store/3` PostgreSQL schema and an object store (S3-compatible, R2, a directory) | `contents` rows (`db`) | object store (`bucket`) | Reference hosted store; `staged` until M1 |
| `edge-object` | A SQLite-backed Durable Object per vault and R2 ([Storage adapters §7](../engine/storage-adapters-1.md)) | chunked rows (`chunked`); no byte string is one row | R2 (`bucket`) | **Experimental**, after qualification; not required for the first hosted release |

Physical form never reaches the logical vault: the same vault has the same tree hash in every profile.

### 3.2 The placement rule `pkf-place/1`

**Where an entry's bytes are kept** follows from its path and size alone, so that every program computes the same
answer and a change of `ignore` globs, roles or activation never moves bytes. The rule is versioned; 0.18 defines
`pkf-place/1`, the 0.17 rule unchanged.

**1. Class.** A file entry is **database-class** when its size is at most **8 MiB (8,388,608 bytes)** and at least
one of these holds:
1. its name ends in `.md`;
2. its path starts with `plainkeep/`;
3. its name ends in `.base`.

Every other file entry is **object-class**. The comparisons are on the stored bytes and case-sensitive. Directories
have no class. Host-overlay entries and captured root files are always object-class: they are not vault entries.

| Entry | Class | Why |
|---|---|---|
| `Projects/Roof.md`, 51 bytes | database | `.md` |
| `Scan.MD`, 40 KB | object | the comparison is case-sensitive |
| `notes.txt`, 2 KB | object | not `.md`, not under `plainkeep/` |
| `Archive/old.md`, ignored, 3 KB | database | roles never decide placement |
| `plainkeep/example.bin`, 10 KB | database | under `plainkeep/` |
| `views.base` | database | `.base` |
| a `.md` file of 8,388,608 bytes | database | at the limit |
| a `.md` file of 8,388,609 bytes | object | over the limit; its decoded rows are built from the object (§7) |

**2. Location.** The profile maps each class to a physical **location**:

| Profile | Database-class | Object-class |
|---|---|---|
| `folder` | `folder` | `folder` |
| `sqlite-directory`, `postgres-object` | `db` | `bucket` |
| `sqlite-snapshot` | `db` | `chunked` |
| `edge-object` | `chunked` | `bucket` |

A profile's `max_content_row` is the largest byte string it keeps as one database row: 8,388,608 for
`sqlite-directory`, `sqlite-snapshot` and `postgres-object`; 0 for `edge-object` (every database-class byte string is
chunked) and `folder`. A database-class entry is located `db` when `max_content_row` is greater than 0 and its size is
at most `max_content_row`, else `chunked`. The rule is also the view `location_expected` of
[Store-SQL §2](pkf-0.18-store-sql.md).

**Chunking.** A chunked byte string is stored as ordered chunks of at most 1,048,576 bytes each, keyed by its raw
hash and chunk number. Its raw hash and length are those of the whole byte string, independent of the chunk
boundaries; a reader concatenates the chunks in order and MUST verify the length and SHA-256 of the whole before
trusting it. A manifest MAY be chunked the same way.

### 3.3 Locations, relocation and reading by hash

- **Each file entry records its location** ([Store-SQL §2](pkf-0.18-store-sql.md)), and the store accepts only the
  locations its profile offers. Readers MUST read from the recorded location.
- **A writer MUST record the location the rule gives.** A recorded location that differs from it (an independent
  program put a note in the object namespace) is still read, and is reported `location-unexpected` (warning).
  Plainkeep then **relocates** the bytes: it copies them to the expected location, verifies them, and changes the
  entry's location in a transaction that expects the found location and the entry's raw hash. A relocation changes no
  byte, manifest or revision: it is not a publication.
- **Older manifests** do not record locations. A reader looking for a hash an older manifest names looks in the
  location the rule gives for that path, size and profile, and then in the others; because every location is keyed by
  the raw hash, the bytes it finds are the bytes the manifest names.
- **Reads verify.** A `contents` row, a chunked blob or an object is trusted only after its length and SHA-256 match
  its key (`content-corrupt` or `object-corrupt` otherwise).

### 3.4 Manifests in a store

Every manifest the store needs (the vault manifest, host overlay and root manifests of each retained revision, every
pinned manifest, every package manifest) is kept keyed by its tree hash, in one of two forms:

- **whole**: no base, depth 0, the manifest's exact bytes;
- **delta**: a base (another stored manifest), depth = the base's depth + 1, and a manifest delta:

```abnf
delta   = dmagic *change
dmagic  = %s"pkf-tree-delta/1" LF
change  = put / drop
put     = "+" ( dir-entry / file-entry )      ; Inventory §3: adds the entry, or replaces the base's entry at that path
drop    = "-" len ":" path LF                  ; removes the base's entry at that path
```

`dir-entry`, `file-entry`, `len`, `path` and `LF` are [Inventory §3](pkf-0.18-inventory.md)'s, case-sensitive
literals included. Changes are in strictly ascending byte order of their paths, each path at most once, and a `drop`
names a path the base has. **Applying** a delta takes the base manifest's entries (itself reconstructed if it is a
delta), applies the changes, and writes the result in Inventory §3's form. The result MUST be a valid manifest whose
SHA-256 is the stored tree hash; anything else is `manifest-invalid`.

- A reader MUST support both forms. A writer MAY store either; it MUST store a whole manifest when a delta's depth
  would exceed 32.
- A vault of 10,000 notes has a manifest of roughly 1 MB (about 100 bytes a line); a delta for one changed note is a
  few hundred bytes. In this round's run, a delta that changed one entry, added one and removed one was 222 bytes
  ([Store-SQL §7](pkf-0.18-store-sql.md)). A delta saves stored bytes; it does **not** save computing the SHA-256 of
  the whole manifest for each new revision, which a publication still does (to be measured at M1).
- A manifest a stored delta names as its base cannot be deleted while that delta exists, so a chain is always
  complete. A revision, pin, package or delta naming a manifest the store does not hold is `manifest-missing`.
- The form is physical. Every manifest a store exports, snapshots, compares or hashes is the whole manifest.

### 3.5 The object namespace

A database store's **object root** is a bucket, a prefix in a bucket (`s3://acme-vaults/handbook/`), or a local
directory. Under it:

```
pkf-store.json                       a copy of the descriptor (§3.6)
objects/sha256/<hex>                 one object per distinct byte string: object-class entries, host overlay and
                                     root files, package files, and the database-class bytes that snapshots export
snapshots/<generation>/<sequence>/   bucket snapshots (Transfer §5)
generations/<generation>.json        generation claims (Transfer §7)
```

- `<hex>` is the lowercase hexadecimal SHA-256 of the stored bytes. A reader MUST verify it, and the size the manifest
  gives, on every read before trusting the bytes (`object-corrupt` on a mismatch).
- An object is stored as exactly the file's bytes. The storage service may compress or encrypt at rest only where a
  read returns the exact bytes (§3.8).
- Keys are fixed. An implementation MUST NOT shard, rename or add a suffix to them, so that any program can find an
  object from a manifest line alone.
- The namespace is **addressed only by hash**. No program needs to list it to find the vault: hashes come from the
  database's manifests, or from a bucket snapshot's.
- Each store has its own object root. A service MAY share physical storage beneath (§3.8), but reads through one
  store's root MUST return that store's objects, and a take-out or independence test of one vault MUST NOT need access
  to another's. Knowing a hash grants no access to its bytes (§10).
- How objects are put, verified and made durable on each object store, a directory included, is
  [Storage adapters §6](../engine/storage-adapters-1.md).

### 3.6 The descriptor

The **descriptor** names everything a program needs to read and write the store without plainkeep. Its JSON text is
kept in the database ([Store-SQL §2](pkf-0.18-store-sql.md)); a copy is kept at `pkf-store.json` in the object root:

```json
{
  "pkf_store": 3,
  "storage": "0.18",
  "store_id": "st_q7m2c4kaa7dqe5bjc2d4",
  "vault_id": "pk_vf2c4kaa7dqe5bjc2d4m",
  "profile": "postgres-object",
  "placement": "pkf-place/1",
  "hash": "sha256",
  "database": {
    "schema": "pkf-store/3",
    "engine": "postgresql",
    "location": "op://Acme/handbook-db/connection"
  },
  "bucket": {
    "location": "s3://acme-vaults/handbook/",
    "access": "op://Acme/handbook-bucket/credentials"
  },
  "retention": { "keep_last": 100, "keep_days": 90, "keep_every_minutes": 60, "grace_hours": 24 },
  "snapshots": { "every_minutes": 15, "keep_last": 96, "keep_days": 90, "keep_every_minutes": 1440 },
  "created": "2026-12-13T09:00:00Z"
}
```

| Field | Rule |
|---|---|
| `pkf_store` | `3`. A reader that does not know the value MUST NOT write the store and SHOULD NOT read it (`store-unsupported`) |
| `storage` | The Storage part version that defines the layout |
| `store_id` | §2.1 |
| `vault_id` | The vault manifest's `id` when the vault has one, else `null`. Informational: the vault's own manifest wins |
| `profile`, `placement` | §3.1 and §3.2 |
| `hash` | `sha256` |
| `database` | The schema version, the engine (`postgresql` or `sqlite`) and a **location**: a description or a secret reference, **never a credential**. `null` only in a snapshot-only store (a backup store, [Transfer §6](pkf-0.18-transfer.md)), which has no database |
| `bucket` | The object root's **location** (a URL: `s3://`, `gs://`, `az://`, `r2://` or `file://`) and an optional `access`: a secret reference, **never a credential**. Required, except in `sqlite-snapshot`, where it is `null` |
| `retention` | The revision retention policy (§6.2). `grace_hours` is at least 24; `keep_every_minutes` is 0 (keep every revision within `keep_days`) or more |
| `snapshots` | `null` (bucket snapshots off), or the snapshot policy ([Transfer §5](pkf-0.18-transfer.md)) |
| `created` | RFC 3339 UTC |

**Discovery.** A program that starts from the database reads the descriptor row and finds the object root in
`bucket.location`. A program that starts from the object root reads `pkf-store.json`, finds the database in
`database.location`, and finds the bucket snapshots, which it can read without the database.

**Changes.** The descriptor is written once, when the store is created, and its object copy with a create-only put.
Only `retention`, `snapshots`, `database.location`, `bucket.access` and `bucket.location` may change later; any other
change is a transfer to a new store ([Transfer §2](pkf-0.18-transfer.md)). `bucket.location` changes only after every
object the live set (§6.5) names has been copied to the new root and verified there. A change updates the database
row, then replaces the object copy conditional on its previous version. **The database row wins**: an object copy that
differs from it is reported `descriptor-mismatch` (warning) and rewritten.

### 3.7 Declared limits

Every profile declares, and every adapter qualifies at its boundaries ([Storage adapters §3](../engine/storage-adapters-1.md)),
these limits; their values for each profile are [Store-SQL §6](pkf-0.18-store-sql.md)'s:

| Limit | Meaning |
|---|---|
| `max_path_bytes`, `max_name_bytes` | The longest path and name the store accepts, in UTF-8 bytes |
| `max_content_row` | The largest byte string kept as one database row (§3.2) |
| `max_chunk` | The largest chunk (1,048,576 in 0.18) |
| `max_object` | The largest object the object store accepts in one put (multipart included) |
| `max_manifest_row` | The largest manifest stored as one row; a larger one is chunked |
| `max_publication_entries`, `max_publication_bytes` | The most entries and bytes one publication's transaction may install |
| `max_decode_input`, `max_decoded_text` | The largest file the decoder reads, and the largest decoded body kept in a row (§7.7) |
| `max_key_bytes` | The longest value placed in an indexed key (property names, ids, types) |

A value that exceeds a limit is refused before any byte is staged, with `limit-exceeded` naming the limit, its value
and the observed value. A limit never alters bytes: it refuses, or (for decoding only) records a partial decode
(§7.7). A path or name over a store's limit is refused by that store even when it is representable
([Inventory §2](pkf-0.18-inventory.md)).

### 3.8 What the store may change

The store's physical form is free where a read returns the exact bytes: compression and encryption at rest by the
storage service or the database (bucket server-side encryption, PostgreSQL TOAST compression, an encrypted volume),
bucket versioning, replication across regions, physical deduplication beneath the object roots, the database's
physical layout, row order and indexes, chunking, whether a manifest is whole or a delta, and relocation between
locations (§3.3). **Client-side encryption of objects or contents is outside `pkf-store/3`**: it would stop an
independent program reading the store, so it needs its own profile and its own independence test.

A store MAY keep engine state beside the vault in its own tables, never in the published ones
([Store-SQL §3](pkf-0.18-store-sql.md)): Core's tables (`x_core_`), collaborative working state (`x_core_live_`, or a
separate schema of the same database, [Collaboration §2](pkf-0.18-collaboration.md)), and derived extensions (§10).
None of it is part of the logical vault; every reader of `pkf-store/3` ignores it.

## 4. Publication

A **publication** turns one plan's changes ([Operations §7](pkf-0.18-operations.md)), one collaborative document's
publication ([Collaboration §7](pkf-0.18-collaboration.md)) or one independent program's edit (§9) into the next
revision. In a database store it is one transaction. The protocol below is normative for every database profile; its
SQL is [Store-SQL §4](pkf-0.18-store-sql.md), and Core's adapter interface over it is
[Core r18 §5](../engine/core-r18.md).

### 4.1 The read set

A publication carries a **read set**: every input its plan depends on.
- For each path it read: the raw hash it read, or `absent`. Every path it creates, changes, deletes or renames is in
  its read set, with the base it expected ([Operations §5](pkf-0.18-operations.md)).
- Each **named predicate** a step depends on (for example "no entry carries external id X",
  [Operations §7](pkf-0.18-operations.md)), evaluated against the store inside the transaction.

A head that moved does not by itself mean an input changed. The read set is what decides.

### 4.2 The protocol

1. **Read** the head (generation g, sequence n, vault tree T), the authority record (§5.1) and the full read set at
   that head. Refuse with `head-fenced` if the writer's term is not the store's current `(generation, term)` or the
   authority state accepts no publication.
2. **Compute** the new manifests T′ (vault; host overlay and roots carried forward unless changed) and the location of
   every new or changed file entry (§3.2). Check every declared limit (§3.7).
3. **Reserve** every byte string T′ names that is not already referenced by T, and every byte string T references that
   the publication reuses at a new path: one reservation each (§6.3), with an expiry of half the grace window.
4. **Stage and verify** the bytes: put each object (unconditionally; a put of identical bytes is harmless) and verify
   its length and full SHA-256, by reading it back or from a full-object SHA-256 the storage service computes and the
   adapter declares ([Storage adapters §3](../engine/storage-adapters-1.md)). Database-class bytes are installed in step
   6. Nothing in steps 1–4 holds a transaction open.
5. **Begin** one transaction (SQLite: `BEGIN IMMEDIATE`; PostgreSQL: `BEGIN` under `READ COMMITTED`) and **check**, in
   this order, each check failing the whole transaction:
   1. **authority**: a positive match of the authority record on generation g, the writer's term and a state that
      accepts publication (§5.1), taking the record's row lock, so grants, releases and transitions serialise with the
      publication; otherwise `head-fenced`;
   2. **head**: the compare-and-swap of the head from (g, n) to (g, n + 1) with T′; no row means the head moved:
      `head-stale`, go to §4.3;
   3. **session ownership** (§5.3): an ordinary publication finds no open session on any path it writes; a session
      publication finds a positive match of its own (generation, path, term, holder); otherwise `term-stale`;
   4. **preconditions**: every read-set path still has the raw hash (or absence) the writer read, and every named
      predicate holds; otherwise the outcome Operations gives ([Operations §5](pkf-0.18-operations.md));
   5. **no pending deletion** of a reused byte string (§6.6); otherwise `deletion-pending`.
6. **Install** bytes and inventory references: each new database-class byte string as a content row or chunks (an
   existing row's touch time refreshed), the changed `entries` rows with their locations, the manifests (whole or as
   deltas), the revision record and its root rows.
7. **Publish** in the same transaction: the receipt and its step and attempt rows (plainkeep, or the inbox processor,
   §9.4), the **change envelope** (kind `publication`; its JSON is [Core r18 §5](../engine/core-r18.md)'s), the decoded
   rows of every changed path when the publisher maintains the index synchronously (§7; an independent program MAY
   leave them), and the deletion of this publication's own reservations.
8. **Commit**, then **acknowledge**. Then update asynchronous projections (§7) and, if policy asks, export a bucket
   snapshot ([Transfer §5](pkf-0.18-transfer.md)).

Steps 2–7 MUST finish within half of `grace_hours` from step 1; otherwise the writer restarts from step 1 and
re-verifies its objects.

**A verified no-change publication** (every step's result equals the current bytes) publishes no revision. Its
receipts still complete, as `applied` with `no_change`, naming the revision that already holds the result
([Core r18 §5](../engine/core-r18.md)).

### 4.3 Contention is not conflict

When the head compare-and-swap finds no row (`head-stale`, info), the writer rolls back, reads the new head N′ and
the publications between, and compares them with its read set:
- **No input changed** (every read-set path and predicate holds at N′): the writer recomputes T′ on top of N′ (its own
  changes applied to N′'s inventory), keeps its staged bytes, and retries from step 3. A head-only retry is never a
  rebase and never counts toward the rebase limit. Head-only retries use jittered backoff and are bounded by the
  request's deadline and by the contention bound Operations sets (`contention_attempts`); a plan that exhausts them
  ends with `publication-busy` ([Operations §5](pkf-0.18-operations.md)), never contested. An independent program
  with no request uses the same default bound.
- **An input changed**: the outcome is Operations': a target whose bytes changed and cannot be rebased is
  `precondition-failed`, another read-set entry that changed is `input-changed`, a failed predicate or uniqueness
  precondition is `predicate-failed`, each `contested`; a rebaseable narrow edit is recomputed against N′'s bytes and
  counts one rebase.

### 4.4 What one transaction guarantees

Contents, entries, manifests, revision, head, receipt, envelope and (when present) decoded rows of a publication commit
together or not at all. A reader never sees a published note whose decoded rows describe other bytes as current, and a
crash during the transaction leaves the previous revision with its rows.

**Crashes.** A crash before the commit publishes nothing: readers keep seeing N; the objects staged under expired
reservations become collectable (§6). A crash after the commit has published: the head, the revision and (for
plainkeep) the receipt are in the database, and a retry of the same request returns the recorded outcome
([Operations §6](pkf-0.18-operations.md)). A commit whose acknowledgement the writer did not receive is `unknown`
until settled by its `publication_id`: from the receipt rows, or, for an independent program, from the revision rows.

**Durability.** A publication is durable when its transaction has committed with the database's durable commit (SQLite
WAL with `synchronous=FULL`; PostgreSQL with synchronous commit on), and each object it references was acknowledged by
the object store and verified before the transaction began ([Storage adapters §5](../engine/storage-adapters-1.md)).
Nothing is destroyed by a publication: displaced bytes stay reachable from earlier revisions until retention and
collection release them (§6).

### 4.5 Reading a database store

A reader reads the head and its revision row, reconstructs the vault manifest (applying deltas, §3.4), verifies its
SHA-256 and validity ([Inventory §3](pkf-0.18-inventory.md)), and reads bytes as it needs them from each entry's
recorded location, verifying each. Manifests and bytes are immutable and keyed by hash, so a reader that works from
the manifest reads one consistent revision whatever its isolation level; pins and the grace window keep them while it
reads.

A reader of the mutable tables (`entries`, the decoded rows, the public views) MUST read them and the head in one
read transaction with snapshot isolation: on PostgreSQL `REPEATABLE READ` or `SERIALIZABLE`; on SQLite one read
transaction in WAL mode. Otherwise it can see rows of two revisions. A reader never treats a manifest as current
unless the head or a pin names it.

### 4.6 How bytes change in a store

The database never invents a representation of a note. Every change is new bytes:
- **A new note** is written with the canonical serialisation of [Files §12](pkf-0.18-files.md).
- **A structured edit** (a key patch, a list add or remove, a section append) reads the note's exact bytes, applies the
  Files narrow write ([Files App. H](pkf-0.18-files.md)) at the original source range, and stores the new exact bytes.
  Untouched lines, comments, line endings, the byte-order mark and the list style of the key are kept.
- **A body replacement** carries the whole-file raw-hash precondition ([Operations §4](pkf-0.18-operations.md)).
- **A collaborative publication** writes the document's whole text as the note's new bytes, through the checked write,
  with the store state's raw hash as its precondition ([Collaboration §7](pkf-0.18-collaboration.md)). Its cadence is
  Collaboration's; each one is one publication.
- Decoded rows are derived from the new bytes, never the reverse. **Editing a decoded table is not a write route**:
  `UPDATE notes SET body = …` changes nothing in the vault, is detected (§7.6) and is overwritten by the next
  reconcile. The three write routes are listed in §8.1.

A folder editor that later receives the vault sees exactly the patched or published bytes.

## 5. Authority, terms and fencing

### 5.1 The authority record

Each database store has one **authority record** ([Store-SQL §2](pkf-0.18-store-sql.md)): the store's current
generation, its writer term, its **state**, and, during a transfer, the transfer id, the store's role in it (`source`
or `destination`), the source revision, the destination's verified digest and outcome slot, and the evidence of a
move or cancel. The states and the transitions between them are [Transfer §3](pkf-0.18-transfer.md)'s; each
transition's SQL is [Store-SQL §4](pkf-0.18-store-sql.md)'s. What each state allows here:

| State | Publication | New session (grant) | Session release | Term acquisition |
|---|---|---|---|---|
| `active` | yes | yes | yes | yes, unless a collection run is running (§6.6) |
| `draining` (source) | yes, for work already accepted and for session publications | no | yes | no |
| `frozen`, `moved`, `cancelled` (source) | no: `head-fenced` | no | no | no (T9 reactivates a cancelled source) |
| `staged`, `verified` (destination) | no: the store has no head | no | no | no |

### 5.2 Writer terms

- **The store issues terms.** A writer **acquires** write authority by raising the term by one, in one statement that
  requires the state `active`, the term it observed, and no running collection run. The returned term is the writer's.
  How a writer earns the right to try (a lease on a node, the hosted scheduler) is
  [Core r18 §5](../engine/core-r18.md)'s.
- **Terms are generation-qualified.** A term is compared as the pair `(generation, term)`. A publication presents the
  store's current pair exactly; any other pair is `head-fenced` (Operations reports it to the requester as
  `term-stale`). A writer of an older generation is stale whatever its number.
- **What raises the term:** an acquisition; a freeze (T4) and a reactivation (T9) of a move
  ([Transfer §3](pkf-0.18-transfer.md)); a destination's activation (T5); a generation start (§2.3); the start of a
  collection (§6.6). Each fences every writer that read the earlier term, at the point of effect: its next
  publication finds no positive match.
- A writer that restarts re-acquires before it publishes. A restored database is a restored writer: it starts a new
  generation and a new term before it publishes ([Transfer §7](pkf-0.18-transfer.md)).

### 5.3 Path terms

While a collaborative document's owner holds a note ([Collaboration §4](pkf-0.18-collaboration.md)), the note's
path is an authority with its own **path term**, so that only that owner publishes it. Path terms stay in 0.18 even
though every publication also presents the writer term: a single writer term suffices only where one authority
serialises every modification, session change and publication, and here document owners act beside the vault writer
under their own leases. Closing or replacing a session must reject a delayed publication from the same vault writer,
which a writer term alone cannot do.

Path terms are rows keyed by **(generation, path)**: `term`, `state` (`session` while an owner holds the path,
`released` after) and `holder` (the owner instance's label; none when released). A row is never deleted within its
generation, so a path's term only grows. A new generation has no rows: no session of an older generation can match.

- **Grant** (opening a session, or a successor taking over a lost one): under the authority record's lock, with the
  writer's current `(generation, term)` and the state `active`, insert the path's row with term 1, or raise an existing
  row's term by one and set `session` and the new holder. The returned term is the session's. A take-over is the same
  statement: the term rises and the old holder is fenced.
- **Release** (closing a session) by the holder: under the authority record's lock, with the state `active` or
  `draining`, a positive match of (generation, path, term, holder, `session`) raises the term by one and sets
  `released`. No match means the caller is stale; nothing changes. Because release takes the authority lock, it
  serialises with every publication: a release waits for a publication that holds the lock, and a publication that
  starts after a release finds no match.
- **Check at publication** (§4.2 step 5.3): an **ordinary** publication that writes any path with a `session` row is
  refused (`term-stale`); a level-2 writer forwards the write to the document's owner
  ([Collaboration §6](pkf-0.18-collaboration.md)). A **session** publication MUST find a positive match of its own
  (generation, path, term, holder) in state `session`, taking that row's lock; otherwise `term-stale`. A path with no
  row, or a `released` row, needs no path term for an ordinary publication. A session publication presents both the
  writer term and its path term.
- **Rename** of a held note by its owner, in the rename's own publication: release the old path (term + 1), and move
  the session to the new path with a term above both the session's term and any earlier term at the new path. The
  receipt reports the term now held.

On a folder store, path terms are Core's lease state ([Core r18 §5](../engine/core-r18.md)).

### 5.4 Exclusive independent publication

An independent program (§9) publishes **exclusively**: with plainkeep's writers and every collaborative owner of the
store stopped, it acquires a writer term (§5.2), which fences every earlier writer; it force-releases every open
session of the current generation (each row's term raised by one and set `released`), so a late publication from any
owner finds no match; it publishes by §4.2; and it ends. Plainkeep, when it starts again, re-acquires a term (fencing
the independent program in turn) and reconciles (§7.5). An owner whose session was force-released sees `term-stale` at
its next publication and follows [Collaboration §10](pkf-0.18-collaboration.md).

### 5.5 Fencing outcomes

| What was presented | Where it fails | Code |
|---|---|---|
| A writer term or generation that is not the store's current pair | the authority check (§4.2 step 5.1) | `head-fenced` (Operations: `term-stale`) |
| A publication to a store in `frozen`, `moved`, `cancelled`, `staged` or `verified` | the authority check | `head-fenced` |
| An expected head the store has moved past | the head compare-and-swap | `head-stale` (§4.3) |
| An ordinary write to a held path; a session publication with a stale or replaced path term, holder or generation | the session check | `term-stale` |
| A grant while not `active` | the grant | no row; the caller is told `head-fenced` |

## 6. Pins, retention and collection

### 6.1 Pins

A **pin** keeps a revision and everything it reaches from collection. It is a set of rows with one pin id, one per
pinned tree, inserted in one transaction and removed by deleting them ([Store-SQL §2](pkf-0.18-store-sql.md)). Each row
names a tree and MAY name its revision; a pinned revision cannot be deleted while the pin exists (a foreign key). A
pin's `reason` is one of `transfer`, `backup`, `export`, `history`, `person`, `retention`, `snapshot`, `projection`;
`pin_by` names the actor or program; a pin whose `until_at` is in the past no longer counts. Transfers, backups and
snapshot exports pin their source revisions ([Transfer §§2, 5, 6](pkf-0.18-transfer.md)); a projection that serves
`at-revision` reads pins the revisions it serves (§7.1).

### 6.2 Retained revisions

Given the descriptor's `retention` (§3.6), a revision is **retained** when any of these holds:
1. it is the head;
2. it is among the newest `keep_last` revisions;
3. its `published_at` is within `keep_days`, and it is the newest revision in its interval of `keep_every_minutes`
   (intervals aligned to 00:00 UTC; with `keep_every_minutes` 0, every one);
4. it was superseded less than `grace_hours` ago;
5. a pin, a registered bucket snapshot or a package names it;
6. its change envelope is still needed by the change log's retention ([Core r18 §5](../engine/core-r18.md)).

Rule 3 exists because collaborative documents publish often: at one publication every 30 seconds, a busy day publishes
thousands of revisions. Revisions outside retention MAY be deleted, oldest first; deleting one deletes its root rows
and its envelope. Thinning loses intermediate states and their attribution; an exported history marks a thinned
interval incomplete ([Transfer §8](pkf-0.18-transfer.md)).

### 6.3 Reservations

A **reservation** records that a byte string (a location and a raw hash) is about to be referenced: by a publication
in progress (§4.2 step 3), a snapshot export or a transfer's staging. It has an expiry. An unexpired reservation keeps
its byte string live; the publication that reserved it deletes it in its own transaction, and an expired reservation
no longer counts. Reservations are rows, written in their own short transactions before any byte is staged.

### 6.4 Durable references

Every component that holds bytes in the store's locations outside the revision chain registers a **durable
reference** for each byte string, with its holder: `live-document` (collaborative working state stored as objects),
`feature-log`, `recovery` (service recovery artifacts), `history` (history packages), `export`, `module`, `other`, and
an optional `until_at`. Unregistered bytes outside the live set are collectable; a component that keeps bytes without
registering them loses them.

### 6.5 The live set

The live set is **complete**: everything below is live, and nothing else is.
- **Manifests**: every manifest a retained revision names (vault, host overlay, roots); every manifest a pin or a
  package names; and every manifest in the base chain of one of those (the view `live_manifests` of
  [Store-SQL §2](pkf-0.18-store-sql.md)).
- **Byte strings** (content rows, chunked blobs, objects): every raw hash a file entry of a live manifest names; every
  raw hash in the current inventory; every raw hash an unexpired reservation or a durable reference names; every blob
  that holds a chunked manifest of a live manifest.
- **Snapshot and generation files**: the files of every registered bucket snapshot, and every generation claim
  ([Transfer §§5, 7](pkf-0.18-transfer.md)).
- **Coordination rows** (authority, generations, path terms, receipts, inbox) are never collected by this procedure;
  receipts follow their own retention ([Core r18 §5](../engine/core-r18.md)).

### 6.6 Collection

Collection deletes what is outside the live set. In 0.18 it runs **only as bounded, manual collection on a quiescent
store**; concurrent collection is cut until an interleaving test and a model check of it pass
([Core r18 §17](../engine/core-r18.md)).

**Quiescence.** A collector MUST establish, in one transaction, and then hold:
1. it has **acquired the writer term** (§5.2), which fences every writer, and recorded a **collection run** (an id,
   the generation and term, the state `running`, a deadline); while a run is `running`, no writer can acquire a term;
2. no open session in the current generation;
3. no unexpired reservation;
4. no prepared publication awaiting settlement ([Core r18 §5](../engine/core-r18.md));

otherwise it does not start (`collection-not-quiescent`). An adapter MAY require more (for example, a head unmoved for
the grace window, [Storage adapters §5](../engine/storage-adapters-1.md)).

**States.** Each candidate byte string or manifest moves through durable states, each transition its own short
transaction that first re-matches the collector's term:

| State | Meaning |
|---|---|
| unreferenced | Outside the live set, computed in one snapshot read |
| `eligible` | Unreferenced and older than `grace_hours` (by its touch time, or the age the object store reports) |
| `reserved` | Deletion reserved: recorded before any deletion, so a crash leaves evidence |
| `rechecked` | The live set was recomputed for this candidate after the reservation, and it is still outside |
| `deleted` | The row was deleted, or the object deleted (in a versioned bucket, by the version recorded at `eligible`) |
| `completed` | The deletion was verified (a read finds nothing) |

Manifests are deleted after the revisions that name them, and a delta's base after the delta. The run ends
`completed`; a run past its deadline is set `abandoned` by the next acquisition, which may then proceed.

**A writer meeting a pending deletion.** After an abandoned run, candidates may remain `reserved`, `rechecked` or
`deleted`. A publication that reuses such a byte string MUST establish a fresh copy: re-put the object (or re-insert the
row) and verify it, then remove the candidate's collection row in its own publication transaction. Until it has, the
publication's check finds the pending deletion and refuses with `deletion-pending` (info), and the writer re-puts and
retries. A later run resumes the remaining candidates from their recorded states.

(The quiescent procedure ran on both engines; collection of a real object store, versioned deletion and the
interleaving test are `staged`, [Store-SQL §7](pkf-0.18-store-sql.md).)

## 7. Projections and the decoded index

### 7.1 Projections and read modes

A **projection** is state derived from revisions: the decoded index (§7.2), typed projections and contract membership
([Types](pkf-0.18-types.md), [Contracts](pkf-0.18-contracts.md)), saved-view results, search and vector indexes (§10),
the public views (§8). Every projection declares:

| Declaration | Meaning |
|---|---|
| Source | The revision it reflects (its **frontier**) |
| Interpretation digest | The SHA-256 of what decides its output: the codec, resolver, type and contract versions and settings it read ([Core r18 §8](../engine/core-r18.md)) |
| Dependencies | Which inputs invalidate which of its rows (§7.5) |
| Rebuild route | How to recompute it from a revision alone |
| Read mode | One of the four below |

| Read mode | A read returns | When the projection is behind |
|---|---|---|
| `at-revision` | The state at the named revision exactly | Computes it, or refuses with `revision-unavailable` when the revision is no longer retained or the caller may not read it (§10) |
| `current` | The state at the head | Waits until the projection reaches the head, or refuses; never serves an older state as current |
| `eventual` | The projection's own state, labelled with its frontier | Serves it, labelled, with how far behind it is |
| `live` | Collaborative working state not yet published ([Collaboration](pkf-0.18-collaboration.md)) | Not applicable: live state is never a revision |

Destructive operations, authorisation decisions and agent actions recheck current inputs; they never act on an
`eventual` read.

### 7.2 The decoded index

The **decoded index** is the relational projection of the head that every database store carries, defined by
[Store-SQL §2](pkf-0.18-store-sql.md). One schema instance holds one vault: one SQLite file, or one PostgreSQL schema.

| Rows | What they hold |
|---|---|
| The index state | Which revision the decoded rows as a whole reflect, and the codec, resolver and interpretation digest |
| `entries.role`, `entries.path_key` | The role ([Inventory §2](pkf-0.18-inventory.md)) and the collision key of each entry; unset means not yet decoded |
| `notes`, `note_props`, `note_items`, `diagnostics` | Each note and configuration file decoded by the Files codec |
| `links`, `link_candidates` | Each link occurrence with both link functions ([Files App. L](pkf-0.18-files.md)) |

[Query §6](pkf-0.18-query.md) compiles level-1 filters to these rows; an evaluator answers only from rows reconciled
to its snapshot.

### 7.3 The rebuild rule

Dropping the decoded rows, creating them afresh, unsetting `entries.role` and `entries.path_key`, and rebuilding from
the head's stored bytes with the same codec, resolver and interpretation digest MUST give **identical rows** in every
decoded table and column: compared as sorted multisets of rows, column by column, with null distinct from every value,
excluding only the time the index was written. This is vector `storage/rebuild-identity`. A difference is
`index-diverged`: the index is untrusted until rebuilt.

### 7.4 When decoded rows are older than their bytes

A program that publishes without maintaining the index (§9) changes contents, entries, manifests and the head, and may
leave the decoded rows as they were. Staleness is detected from the rows themselves:
- **per path**: a note row's `raw_hash` is the raw hash of the bytes it was decoded from. A row whose `raw_hash`
  differs from the entry's raw hash is **stale**; an entry with no role or collision key is **undecoded**; a `note` or
  `config` entry with no note row is **missing**; a note row whose path is no longer a `note` or `config` entry is an
  **orphan**. The view `decode_pending` lists them all (`decode-stale`, info, per path);
- **for the inventory**: an index revision behind the head means rows that depend on the whole inventory (link
  resolutions, link candidates, roles, name-collision diagnostics) may be stale (`index-stale`, info).

### 7.5 Incremental maintenance

**Dependencies.** A change invalidates exactly the rows that depend on what changed:

| Change between the index's revision and the head | Invalidates |
|---|---|
| A file's bytes | Its own decoded rows; and, when its header changed, its typed projection, the inverse relations it takes part in, its contract membership and every saved view or query result that reads its properties |
| A heading changed, added or removed | Its section inventory, every fragment link that names one of its headings, citations and annotations anchored in it |
| A path added, removed or renamed | Every link occurrence whose link text could resolve to an added path or did resolve to a removed one; every name-collision diagnostic in a folder that gained or lost an entry; inverse relations and backlinks naming it |
| `plainkeep/vault.md` | Every entry's role (its `ignore` globs and activation decide roles), and every row a role decides |
| A type, contract or binding file | The typed projections and memberships of every record that uses it |
| The codec, resolver or interpretation digest | Everything: full rebuild |
| The index's revision no longer retained (its manifest expired) | Everything: full rebuild |

An implementation MAY invalidate more than this, never less. Full rebuild by §7.3 is always a correct fallback.

**The reconcile rule** (normative). On start, whenever the head is ahead of the index revision, and whenever a decoded
row fails its integrity check (§7.6), plainkeep reconciles before it serves decoded rows as `current`:
1. **Verify the head.** Reconstruct and verify its manifest (§3.4). Compare `entries` with it (path, kind, size,
   hash). A difference is `inventory-diverged`: the manifest wins, `entries` is rewritten from it with the locations
   where the bytes are found, and the paths are reported.
2. **Verify the changed bytes.** For every entry that differs between the index revision's manifest and the head's,
   its bytes exist and hash to their key. A missing one is `content-missing` or `object-missing`, a wrong one
   `content-corrupt` or `object-corrupt`; each holds adoption of the head until repaired, and `current` reads wait or
   refuse.
3. **Check locations** (`location_expected`): each difference is `location-unexpected`, and is relocated (§3.3).
4. **Decide the route.** If the index revision is no longer retained, or the codec, resolver or interpretation digest
   changed, rebuild by §7.3 and go to step 7. If `plainkeep/vault.md` changed, re-derive every role.
5. **Re-decode** every path in `decode_pending`: delete orphans, set the role and key of undecoded entries, and decode
   stale and missing ones from their bytes.
6. **Recompute dependent rows** by the dependency table above, for every path the change between the two revisions
   touched.
7. **Set the index revision** to the head, in the same transaction as the last rows of step 6.

After step 7 the decoded rows MUST equal a rebuild. The change is an outside edit to plainkeep: it invalidates pending
preconditions on the changed entries ([Core r18 §5](../engine/core-r18.md)), an open collaborative document of a
changed note merges it ([Collaboration §8](pkf-0.18-collaboration.md)), and a revision with no receipt is an observed
change (`attribution-observed`, [Transfer §8](pkf-0.18-transfer.md)). Step 6 is not optional: re-decoding only the
pending paths left a link in an unchanged note unresolved after its target was added, where a rebuild resolved it
(0.17 evidence, carried in [Store-SQL §7](pkf-0.18-store-sql.md)).

**Incremental equals full.** Every implementation that maintains a projection incrementally MUST pass a differential
test: after any sequence of publications, the incremental rows equal a full rebuild (vector
`storage/incremental-equals-full`, `staged`).

### 7.6 Row integrity

Decoded rows carry integrity information, so that a decoded row edited in place (a `body` changed while `raw_hash`
stayed) is detected. Each note row holds a **row digest**: the SHA-256 of the `pkf-rows/1` text of that path's decoded
rows:
- the first line is `pkf-rows/1` followed by LF;
- then one line per row, in this order: the note row; its property rows by position; its item rows by property
  position, then item position; its link rows by occurrence; its candidate rows by occurrence, function and position;
  its diagnostic rows by position;
- a line is the table name, then each column value in the order the table's columns are created
  ([Store-SQL App. S](pkf-0.18-store-sql.md)), each preceded by one TAB, then LF; the row digest itself and the rounded binary number column (`v_num`) are
  left out;
- a value is written as its decimal text (integers), as `\N` (null), or as its text with `\` written `\\`, TAB `\t`,
  LF `\n` and CR `\r`.

A reader that recomputes the digest and finds a different value reports `decoded-row-mismatch` (warning) and treats
the path as stale: it is re-decoded by the reconcile rule. Plainkeep MUST check every row digest at start and at each
reconcile, and before any export that carries decoded rows ([Transfer §4](pkf-0.18-transfer.md)); it SHOULD check a
path's digest when it serves that path's rows as `current`.

### 7.7 Decoding limits and partial decoding

Decoding has limits; preservation does not. A decoding limit never refuses, alters or drops bytes.
- A file larger than `max_decode_input` (§3.7) is **not decoded**: its note row records `decode_state` `not-decoded`,
  `text_state` `not-read` and `header_state` `not-decoded`, with no header or body.
- A decoded body longer than `max_decoded_text` is **partially decoded**: the header and its values are complete, the
  stored body is null, and `decode_state` is `partial`. Byte offsets still locate the body in the raw bytes.
- Both report `decode-partial` (info) with the limit, and every public view exposes the state (§8). The values are
  [Store-SQL §6](pkf-0.18-store-sql.md)'s.

## 8. Public read views

### 8.1 Three SQL interfaces

| Interface | For | Contract |
|---|---|---|
| **Physical storage** | Independent implementations, recovery, migration, the independence test | The published `pkf-store/3` tables and the object namespace ([Store-SQL §§2–4](pkf-0.18-store-sql.md), §3.5) |
| **Relational reading** | SQL users, BI tools, scripts, applications | The versioned, read-only `pkf_v1_*` views (§8.2) |
| **Writing** | Every program that changes the vault | Plainkeep's checked write; **exclusive independent publication** by the published procedure (§§5.4, 9); or a **checked online submission** into the inbox (§9.4). Never an edit of a decoded table |

### 8.2 The view contract

The store publishes seven views: `pkf_v1_state` (the head, its revision and trees, the authority state, the profile,
the index revision with codec, resolver, interpretation digest and the vault's time zone, and the index's freshness), `pkf_v1_files` (every
entry with its raw hash, location, role and decoding status), `pkf_v1_notes`, `pkf_v1_properties`, `pkf_v1_items`,
`pkf_v1_links` and `pkf_v1_diagnostics`. Their exact columns are [Store-SQL §5](pkf-0.18-store-sql.md)'s. They MUST
meet this contract:
- **Read-only.** No view is a write route; an engine refuses an update through one, and a database that would allow it
  is configured so it cannot.
- **Stable.** Within `pkf_v1_*`, a column's name, type and meaning never change, and no column is removed. A change is
  a new version (`pkf_v2_*`) published beside the old one for at least one PKF minor version.
- **Identified.** Every reader can name the source revision, the vault tree hash, the index revision, and the codec,
  resolver and interpretation digest of what it read, from `pkf_v1_state` in the same snapshot.
- **Consistent.** A reader that reads the views and `pkf_v1_state` in one read transaction with snapshot isolation
  (§4.5) reads one state.
- **Never quietly current.** Every row of a decoded view carries a `freshness`: `current` only when the index is at the
  head and the row was decoded from the entry's present bytes; `stale-path` when the row (or its absence) is older than
  the path's bytes; `stale-index` when the row is fresh for its path but the index revision is behind the head.
- **Exact.** Raw hashes, ids and exact decimals are exposed as stored; absent, null, empty and unsupported values are
  distinguished (`value_state`), and a property with no row is absent.
- **Decoding stated.** Every file row states its decoding status, including `partial` and `not-decoded` (§7.7).

## 9. The independence test

The movement at [interoperable.md](https://interoperable.md) counts a format only when it is the tool's working data,
in a location the user chooses, readable and writable by other programs, with a published schema for any database
([Suite §1](pkf-0.18.md)). PKF makes that a test. An implementation claiming `store-folder` MUST pass §9.1; one
claiming `store-database` MUST pass §§9.2–9.3 and §9.5, and its claim record names the run
([Conformance §6](pkf-0.18-conformance.md)).

### 9.1 The folder form

1. Stop every plainkeep process for the vault: no engine, no bridge, no node, no lease held, no collaborative session.
2. With programs that contain no plainkeep code (a text editor, a shell, Finder, Git, Obsidian without the plugin), in
   the person's chosen location: edit a note's body, add a property to another note's header, add an asset, delete a
   note, create an empty folder, and rename a note.
3. Restart plainkeep. It MUST observe each change as an outside edit ([Core r18 §5](../engine/core-r18.md)), with no
   write of its own to any changed file, no id minted, and no rename; after catch-up its index MUST equal a rebuild.

### 9.2 Reading the database form

Using only [Store-SQL](pkf-0.18-store-sql.md), this part, [Inventory §3](pkf-0.18-inventory.md), an SQL client for
the database, an object-store client (or file tools for a directory) and a SHA-256 tool, with no plainkeep code and no
plainkeep service, a program reads the head, reconstructs and verifies its manifest, reads and verifies every entry's
bytes from its recorded location, and materialises the vault into a fresh folder whose tree hash equals the head's
`vault_tree`. It MAY instead read `pkf_v1_state` and `pkf_v1_files` and fetch bytes by the raw hashes and locations
they give. This is the claim `independent-read`.

### 9.3 Exclusive independent publication

With plainkeep's writers and the store's collaborative owners stopped, the same program changes one note's bytes,
adds one file and deletes one file, and publishes the next revision by §5.4 and §4.2: acquire a term, force-release
open sessions, put and verify the new object, then one transaction that checks authority and head, installs contents,
entries and the manifest (whole or as a delta), inserts the revision record and its envelope, and commits. It need not
touch any decoded table, and leaves the role and collision key of new entries unset. The exact SQL is
[Store-SQL §4](pkf-0.18-store-sql.md). Repeated with a stale expected head, the transaction rolls back completely and
the head is unchanged. This is the claim `independent-publish`.

### 9.4 Checked online submissions

A program that writes while plainkeep runs does not write rows. It submits an immutable request into the store's
**inbox** ([Store-SQL §2](pkf-0.18-store-sql.md)): its principal, a request id, the Operations request
([Operations §3](pkf-0.18-operations.md)) with its expected base revision and raw hashes, and the request's hash. The
inbox processor takes each submission as an ordinary Operations request under the submitter's authority, and answers
in the same row's state and in the receipt keyed by (store, generation, principal, request id). A resubmission with the
same key and a different hash is `idempotency-conflict` ([Operations §6](pkf-0.18-operations.md)). (The inbox table
ran; its processor is `staged`.)

### 9.5 The restart rule

Plainkeep, restarted after §9.3, finds the head ahead of its index (`index-stale`), re-acquires its term, and
reconciles by §7.5 (`decode-stale` per path until then): it verifies the head, re-decodes every path whose rows are
older than its bytes, decodes undecoded and missing entries, removes orphans, recomputes the dependent rows, and then
equals a rebuild. Every column the public views expose equals a full rebuild's.

### 9.6 What a hosted service must offer

The hosted service meets the movement's rule in two ways, and MUST offer both to every organisation:
- **A store the customer owns, as an option.** The organisation supplies a PostgreSQL database and an object store
  that it controls. The service writes `pkf-store/3` there, its engine and collaborative state in prefixed tables or a
  separate schema (§3.8). The organisation can run §§9.2–9.3 at any time, can revoke the service's access at any time,
  and keeps a complete vault when it does. The service MUST NOT require an encryption key the organisation cannot use
  for this option.
- **Complete take-out at any time**, self-service, with no support request ([Transfer §§2, 4](pkf-0.18-transfer.md)):
  a folder, an archive, a Git repository, a copy into the organisation's own database and object store, a self-contained
  SQLite snapshot, or a copy of the bucket snapshots. A take-out is verified against the tree hash and does not depend
  on the service continuing to run once it is in hand.

## 10. Hosting reservations

These rules are reserved now so that a hosted service never has to retrofit them.

- **Store and generation identity.** Every store has a `store_id`; every durable artifact names its store and
  generation (§2). A sequence number alone is ambiguous after a restore or a fork.
- **Vault scope everywhere.** Every receipt, request id, cursor, snapshot, pin, reservation, object reference, lease,
  term and collaborative document names its store, and therefore its vault. Request ids are unique per (store,
  generation, principal) ([Store-SQL §2](pkf-0.18-store-sql.md)); an artifact of another store or generation is
  evidence, never input ([Core r18 §3](../engine/core-r18.md)).
- **Historical reads, exports and raw object retrieval are authorised explicitly.** Reading a revision other than the
  head (`at-revision`), exporting, and retrieving bytes need their own grants ([Policy §3](../engine/policy-1.md)).
  Bytes are served by (vault, revision, path) after an access check, never by hash alone: **knowing a SHA-256 grants
  nothing**. A request for a revision the caller may not read is refused with the authorisation code, and one that is
  no longer retained with `revision-unavailable`.
- **Privileged independent access is separate.** The database role and object credentials that an independent
  program, a take-out or a recovery uses are distinct from the service's application access. The application connects
  as a role that does not own the vault's tables.
- **Migration contract.** A store records its schema version and every extension's version
  ([Store-SQL §2](pkf-0.18-store-sql.md)). A schema change is a new schema version (`pkf-store/4`), reached by a
  verified transfer into a fresh store or by an in-place migration script that is itself published, verified against
  the tree hash before and after, and recorded; an extension migrates its own `x_` tables and records its new version.
  A program MUST NOT write a store whose schema or extension version it does not know (`store-unsupported`).
- **One schema and object prefix per vault first.** Shared tables holding several vaults are allowed only with a
  mandatory vault key in every row, every key and every query, and isolation tests over every query, relationship and
  object access. Row security alone is not isolation: *"Superusers and roles with the BYPASSRLS attribute always bypass
  the row security system when accessing a table. Table owners normally bypass row security as well, though a table
  owner can choose to be subject to row security with ALTER TABLE ... FORCE ROW LEVEL SECURITY"*, and referential
  integrity checks bypass it too ([PostgreSQL 17, Row Security Policies](https://www.postgresql.org/docs/17/ddl-rowsecurity.html)).
- **Search and vectors are derived extensions.** Full-text and vector indexes live in `x_` tables, keyed by entry path,
  raw hash, extraction version, chunk and model; they are rebuildable at will and never part of the logical vault.
  Authorisation applies before any hit, snippet, count or related object is returned.

## 11. Claims and diagnostics

### 11.1 Claims

| Claim | Requires | Limits a claim may name |
|---|---|---|
| `store-database` | One or more database profiles (§3.1) with the placement rule, chunking, locations and relocation (§§3.2–3.3); manifests whole and as deltas (§3.4); the object namespace and descriptor (§§3.5–3.6); declared limits (§3.7); `pkf-store/3` exactly, with schema verification and the collation probe ([Store-SQL §3](pkf-0.18-store-sql.md)); revisions, generations and references (§2); the publication protocol with the contention rule (§4); the authority record, writer terms and path terms (§5); pins, retention, reservations, durable references, the live set and quiescent collection (§6); the decoded index with the rebuild and reconcile rules, dependency tracking, row integrity and partial decoding (§7); the view contract (§8); passes §§9.2, 9.3 and 9.5 | Profiles supported; a directory object store only; no bucket snapshots; writes whole manifests only (it MUST still read deltas); no collection |
| `independent-read` | An outside program reads every revision the store retains, through the physical tables or the `pkf_v1_*` views, and materialises it exactly (§9.2); the store keeps that possible (no client-side encryption, §3.8) | Profiles supported |
| `independent-publish` | An outside program publishes by the exclusive procedure (§§5.4, 9.3), and plainkeep picks the edit up by §9.5; checked online submissions (§9.4) when named | Exclusive procedure only (no inbox) |

### 11.2 Diagnostics

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `head-stale` | info | report | A publication lost its head compare-and-swap; it revalidates its read set and retries, or ends as Operations says (§4.3) |
| `head-fenced` | error | refuse | The writer's `(generation, term)` is not the store's, or the store's state accepts no publication (§5) |
| `deletion-pending` | info | hold | A publication reuses a byte string whose deletion an abandoned collection left pending; it re-puts and verifies, then retries (§6.6) |
| `collection-not-quiescent` | warning | refuse | Collection could not establish quiescence (§6.6) |
| `content-missing` | error | refuse | A database-class entry's content row or chunks are not in the store; adoption of a revision that needs them is held |
| `content-corrupt` | error | refuse | Content bytes do not hash to their key, or their length differs |
| `object-missing` | error | refuse | A manifest names an object the object namespace does not hold; adoption of a revision that needs it is held |
| `object-corrupt` | error | refuse | An object's bytes do not hash to its key, or their length differs |
| `manifest-missing` | error | refuse | A revision, pin, package or delta names a manifest the store does not hold |
| `location-unexpected` | warning | report | A file entry's recorded location differs from the placement rule; it is read where it is and relocated (§3.3) |
| `limit-exceeded` | error | refuse | A value exceeds a declared limit; details name the limit, its value and the observed value (§3.7) |
| `inventory-diverged` | error | hold | `entries` differs from the head's vault manifest; the manifest wins and `entries` is rewritten (§7.5) |
| `descriptor-mismatch` | warning | report | The object root's `pkf-store.json` differs from the database's descriptor; the database wins and the copy is rewritten (§3.6) |
| `store-unsupported` | error | refuse | No descriptor, or an unknown `pkf_store`, `storage`, `profile`, `placement`, `hash`, schema or extension version: the store is not written (§§3.6, 10) |
| `revision-unavailable` | error | refuse | An `at-revision` read names a revision that is not retained or never existed (§7.1) |
| `index-stale` | info | report | The decoded rows reflect an older revision than the head and are being reconciled (§7.4) |
| `decode-stale` | info | report | A path's decoded rows are older than its bytes, or it is undecoded, missing or orphaned; it is being re-decoded (§7.4) |
| `decode-partial` | info | report | A file exceeded a decoding limit; it is not decoded or partially decoded, and its bytes are untouched (§7.7) |
| `decoded-row-mismatch` | warning | report | A path's row digest does not match its decoded rows; the path is re-decoded (§7.6) |
| `index-diverged` | error | hold | Decoded rows differ from a rebuild; the index is untrusted until rebuilt (§7.3) |

Codes this part uses and does not own: `manifest-invalid` ([Inventory §7](pkf-0.18-inventory.md)); `term-stale`,
`precondition-failed`, `input-changed`, `predicate-failed`, `publication-busy`, `idempotency-conflict` ([Operations §10](pkf-0.18-operations.md));
`attribution-observed`, `generation-retired` ([Transfer §10](pkf-0.18-transfer.md)); `schema-mismatch`,
`collation-not-c` ([Store-SQL §3](pkf-0.18-store-sql.md)).

Vectors (`staged` unless [Store-SQL §7](pkf-0.18-store-sql.md) names a run): `storage/placement` (the cases of §3.2,
per profile); `storage/delta` (a valid chain, an unsorted delta, a drop of an absent path, a result that does not hash
to its tree, depth 33); `storage/revision-ref` (valid and invalid references); `storage/publish` (stale head, head-only
contention, changed input, fenced term, held path); `storage/rebuild-identity`; `storage/incremental-equals-full`;
`storage/row-digest`; `storage/partial-decode`; `storage/collection` (each state, an abandoned run, a pending
deletion).

Durability boundaries a conformance runner may arm for crash injection ([Conformance §5](pkf-0.18-conformance.md)):
`storage.publish.after-reserve`, `storage.publish.after-stage`, `storage.publish.before-commit`,
`storage.publish.after-commit` (§4.2); `storage.collect.after-reserve`, `storage.collect.after-delete` (§6.6);
`storage.relocate.after-copy` (§3.3).

## 12. Changes from 0.17

**Changed**
- Storage 0.17 is split into Inventory, Storage, Transfer and Store-SQL; this part keeps revisions, placement,
  publication, fencing, retention, projections, the public views, the independence test and hosting (R191, R240).
- Head records become **revisions in a lineage**: `store_id`, `generation`, `sequence`, `parent_revision`,
  `vault_tree`, `host_tree`, `root_trees`, `writer_term`, `publication_id`, `published_at`, with `cause` and
  `origin_revision`; `seq`, `tree`, `previous`, `term`, `state`, `receipt`, `from` and `moved_to` are gone from the
  record (R192).
- The placement rule is the versioned `pkf-place/1` of a profile, unchanged in effect, described with its exceptions;
  profiles may chunk database-class bytes (R193).
- The descriptor is `pkf_store: 3` with `profile` and `placement` (R193).
- The publication protocol reserves, stages and verifies before the transaction; checks authority, head, sessions,
  preconditions and pending deletions in order; and publishes receipt and change envelope in the same transaction
  (R195, R212).
- Head contention revalidates the read set and retries without counting a rebase; only a changed input is a conflict
  (R195; fixes Astra M13).
- Write authority is an authority record separate from the head; terms are issued by the store and compared with the
  generation; publication is a positive match, never `term <= :term` (R203, R204; fixes Astra C3).
- Path terms stay, keyed by generation and path; release takes the authority lock and serialises with publication; a
  session publication needs a positive match of holder, path and term (R204; fixes Astra M1).
- Retention also keeps pinned, snapshotted and packaged revisions, and revisions the change log needs (R196).
- Collection is quiescent and manual, with durable states and a complete live set; concurrent collection is cut
  (R196; fixes Astra C4, M5).
- The decoded index's reconcile rule gains a route decision, dependency-tracked invalidation and a full-rebuild
  fallback (R205; fixes Astra M7).
- The independence test's database form is the exclusive procedure; online SQL writes are checked submissions
  (R202).
- Diagnostic `head-fenced` now also covers a stale generation; `store-unsupported` covers unknown profiles, schema and
  extension versions.

**New**
- §2.3 generations; §2.4 revision references (R192).
- §3.1 the five profiles; §3.7 declared limits with `limit-exceeded` (R193, R203).
- §4.1 read sets; reservations (§6.3) and durable references (§6.4) (R195, R196).
- §5.1 the authority record; §5.4 exclusive independent publication (R202, R203).
- §7.1 projections and the four read modes; §7.6 row integrity with `pkf-rows/1` and `decoded-row-mismatch`; §7.7
  partial decoding with `decode-partial` (R203, R205, R212; fixes Astra M7, M14).
- §8 the three SQL interfaces and the `pkf_v1_*` view contract (R202).
- §9.4 checked online submissions (R202).
- §10 hosting reservations (R206).
- Diagnostics `limit-exceeded`, `decoded-row-mismatch`, `decode-partial`, `collection-not-quiescent`,
  `deletion-pending`, `revision-unavailable`.
- Claims `independent-read` and `independent-publish` (R167).

**Removed**
- The logical vault, `pkf-tree/2`, the folder encoding and what survives (now Inventory); bucket snapshots, transfer,
  archives, exports, backups and history (now Transfer); Appendix S (now Store-SQL) (R191).
- The single head compare-and-swap that carried term and state together (`term <= :term AND state = 'active'`), which
  made `frozen → moved` and `frozen → active` impossible (R197, R203).
- Collection that runs beside writers, and collection without a durable deletion record (R196).
- `UPDATE` of decoded tables as an implied write route (R202).
- Codes moved out: `entry-*`, `path-unrepresentable`, `destination-collision`, `modes-unverifiable`, `manifest-invalid`,
  `host-state-excluded`, `hardlink-split`, `lfs-pointer`, `external-unavailable` (Inventory); `transfer-incomplete`,
  `tree-mismatch`, `capture-drift`, `source-busy`, `source-changed`, `edited-after-move`, `destination-not-fresh`,
  `attribution-observed`, `history-carried-forward`, `history-never-held` (Transfer); `schema-mismatch`,
  `collation-not-c` (Store-SQL) (R191, R240).
