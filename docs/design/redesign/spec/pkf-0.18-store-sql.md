---
doc: pkf-0.18-store-sql
title: "PKF 0.18 · Store-SQL"
kind: spec
status: current
date: 2026-12-13
---
# PKF 0.18 · Store-SQL

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **New in 0.18**; takes over the `pkf-store/2` schema, its column rules and the number key from [Storage 0.17 App. S](pkf-0.17-storage.md), and the store SQL of [Storage 0.17 §§5, 10](pkf-0.17-storage.md)

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Storage](pkf-0.18-storage.md) · [Inventory](pkf-0.18-inventory.md) · [Transfer](pkf-0.18-transfer.md) · [Query](pkf-0.18-query.md) · [Operations](pkf-0.18-operations.md) · [Storage adapters](../engine/storage-adapters-1.md)

This part is the SQL of a database store: the `pkf-store/3` schema, the invariants its constraints enforce, the
procedures that change it, the seven public `pkf_v1_*` views, the limits of each backend, and the evidence that the
schema and procedures ran on SQLite and PostgreSQL. It implements what [Storage](pkf-0.18-storage.md) specifies and
the transitions [Transfer §3](pkf-0.18-transfer.md) defines; it adds no rule of its own about what a store means. It
is written for the engine's store adapter, an independent program, a recovery script and a schema reviewer. It
carries no claim: `store-database` ([Storage §11](pkf-0.18-storage.md)) requires it exactly. MUST, SHOULD and MAY
follow RFC 2119.

## 1. Scope

| Owned here | Owned elsewhere |
|---|---|
| The `pkf-store/3` tables, columns, keys and views (§2, App. S) | What each concept means: [Storage](pkf-0.18-storage.md), [Inventory](pkf-0.18-inventory.md), [Transfer](pkf-0.18-transfer.md) |
| Which invariant each constraint enforces, and which the procedures enforce; schema verification (§3) | The publication protocol, terms and collection as rules: [Storage §§4–6](pkf-0.18-storage.md) |
| The SQL of every procedure: creation, publication, terms, sessions, transitions, generations, receipts, pins, collection (§4) | The transition table and its preconditions: [Transfer §3](pkf-0.18-transfer.md) |
| The exact columns and value sets of `pkf_v1_*` (§5) | The view contract: [Storage §8](pkf-0.18-storage.md); compiling filters to the views: [Query §6](pkf-0.18-query.md) |
| Each backend's requirements and limit values (§6) | The limits a profile must declare: [Storage §3](pkf-0.18-storage.md); qualification: [Storage adapters §3](../engine/storage-adapters-1.md) |
| The test evidence for all of this (§7) | Decoded values: the Files codec ([Files](pkf-0.18-files.md)) |

**One schema instance holds one vault**: one SQLite file, or one PostgreSQL schema
([Storage §10](pkf-0.18-storage.md)). The schema is the same for the `sqlite-directory`, `sqlite-snapshot`,
`postgres-object` and `edge-object` profiles; the profile row decides which locations a store accepts
([Storage §3](pkf-0.18-storage.md)). The schema version is `pkf-store/3`.

## 2. Tables

The schema has 33 tables, 14 views and 13 secondary indexes, in eight parts, created in this order so that every
foreign key names an existing table (App. S):

| Part | Tables and views | Holds |
|---|---|---|
| 1. Identity, profile and authority | `store_identity`, `store_meta`, `store_locations`, `store_profile`, `store_generations`, `store_authority` | Who the store is, where its bytes may go, its generations, and write authority |
| 2. Bytes and manifests | `contents`, `blobs`, `blob_chunks`, `manifests` | Database-class bytes, chunked byte strings, and every manifest whole or as a delta |
| 3. Revisions and the head | `store_revisions`, `revision_roots`, `store_head`, `store_changes` | The lineage, its current revision and the change envelopes |
| 4. Coordination | `store_path_terms`, `store_pins`, `store_reservations`, `store_refs`, `store_collection_runs`, `store_collection`, `store_receipts`, `store_receipt_steps`, `store_inbox`, `store_snapshots`, `store_packages` | Sessions, the live set's inputs, collection, receipts, submissions, snapshot and package registration |
| 5. The current inventory | `entries` | One row per entry of the head's vault manifest |
| 6. The decoded index | `store_index`, `notes`, `note_props`, `note_items`, `diagnostics`, `links`, `link_candidates` | Rows decoded from bytes; rebuildable ([Storage §7](pkf-0.18-storage.md)) |
| 7. Maintenance views | `ids_contested`, `path_collisions`, `objects_referenced`, `contents_missing`, `location_expected`, `decode_pending`, `live_manifests` | Checks and reconcile inputs |
| 8. Public read views | `pkf_v1_state`, `pkf_v1_files`, `pkf_v1_notes`, `pkf_v1_properties`, `pkf_v1_items`, `pkf_v1_links`, `pkf_v1_diagnostics` | The relational reading interface (§5) |

### 2.1 Conventions

Hashes are 64 lowercase hexadecimal digits in `TEXT`. Times are RFC 3339 UTC text. Booleans are `0` and `1`.
Generations, sequences, terms, sizes and counts are `BIGINT`. Byte strings are the byte type (`BYTEA` on PostgreSQL,
`BLOB` on SQLite) and are bound as byte parameters, never as text. Every length limit on a name, path, id, type, key
or code counts **UTF-8 bytes** (`octet_length`), never characters. JSON columns (`record`, `envelope`, `receipt`,
`request`, `header_json`, the descriptor) are text whose meaning the named part defines; no constraint parses them.

### 2.2 Column rules

| Table, column | Rule |
|---|---|
| `store_identity` | One row. `store_id` is the store's id ([Storage §2](pkf-0.18-storage.md)), 23 characters starting `st_`; `created_at` when the store was created |
| `store_meta` | Rows `schema` = `pkf-store/3`; `descriptor` = the descriptor's JSON text ([Storage §3](pkf-0.18-storage.md)); `vault_id` when the vault has one; one row `ext:<name>` = the version of each installed extension ([Storage §10](pkf-0.18-storage.md)) |
| `store_locations` | One row per location the profile offers: `db` and `bucket` (`sqlite-directory`, `postgres-object`), `db` and `chunked` (`sqlite-snapshot`), `chunked` and `bucket` (`edge-object`). An entry, reservation, reference or collection row naming another location is refused by its foreign key |
| `store_profile` | One row: `profile`, `placement` (`pkf-place/1`), `max_content_row` and `object_location`, in one of the combinations [Storage §3](pkf-0.18-storage.md) defines (the `CHECK` lists them) |
| `store_generations` | One row per generation the store has claimed ([Storage §2](pkf-0.18-storage.md)): `reason` `create`, `transfer`, `restore` or `point-in-time-restore`; for a restore, `parent_generation` and `parent_sequence` name the restored revision; `transfer_id` the claiming transfer when there is one |
| `store_authority` | One row: the authority record ([Storage §5](pkf-0.18-storage.md)). `generation` and `term` are the current pair; `state` one of the seven states of [Transfer §3](pkf-0.18-transfer.md); during a transfer `transfer_id`, `transfer_role`, `source_revision`; on a destination `verified_digest` and the **outcome slot** `transfer_outcome` (`active` or `abandoned`, written at most once); on a moved source `destination_store_id`, `destination_generation` and `moved_to` (a description, never a credential); on a cancelled source `cancel_evidence` (the destination's abandoned outcome, as Transfer §3 records it) |
| `contents` | One row per distinct database-located byte string. `sha256` is the SHA-256 of `data`; `size` = `length(data)`, at most 8,388,608; `touched_at` set on insert and refreshed by every writer that reuses the row |
| `blobs`, `blob_chunks` | One `blobs` row per chunked byte string: its `size`, `chunk_size` (at most 1,048,576) and `chunk_count` = ⌈size ÷ chunk_size⌉; one `blob_chunks` row per chunk, `chunk_no` from 0, each but the last exactly `chunk_size` bytes ([Storage §3](pkf-0.18-storage.md)) |
| `manifests` | One row per manifest the store holds. Whole: `base` null, `depth` 0. Delta: a `pkf-tree-delta/1` delta on `base`, `depth` = the base's + 1, at most 32. The bytes are in `data`, or chunked in the blob `data_blob`, never both. `manifest_bytes`, `entry_count` and `file_bytes` describe the whole manifest |
| `store_revisions` | One row per retained revision ([Storage §2](pkf-0.18-storage.md)); `record` is the revision record's JSON exactly as a bucket snapshot's `head.json` holds it. `parent_tree` is the parent revision's vault tree, kept so that a reader can verify a delta's base without the parent row |
| `revision_roots` | One row per declared root of a revision, deleted with it |
| `store_head` | One row, created by the first revision's transaction, then written only by the head compare-and-swap (§4.3), a generation start (§4.7) or an activation (§4.6). Its `(generation, sequence, vault_tree)` names a revision row exactly, and its generation is the authority's |
| `store_changes` | One change envelope per revision (`kind` `publication` or `generation-start`, with its `publication_id`), and one `retire` envelope per revision a generation start retires; the envelope's JSON is [Core r18 §5](../engine/core-r18.md)'s. Deleted with its revision |
| `store_path_terms` | One row per (generation, path) that has had a session ([Storage §5](pkf-0.18-storage.md)); `term` only grows; `session` with a `holder`, or `released` with none. Never deleted within its generation |
| `store_pins` | One row per pinned tree of each pin; `generation` and `sequence` name the pinned revision (both or neither); `reason`, `until_at`, `pin_by` ([Storage §6](pkf-0.18-storage.md)) |
| `store_reservations` | One row per reserved byte string; `state` `reserved`, `staged` or `verified`; `expires_at` |
| `store_refs` | One row per durable reference ([Storage §6](pkf-0.18-storage.md)): holder, location, hash, optional `until_at` |
| `store_collection_runs` | One row per collection run: the collector's generation and term, `state` `running`, `completed` or `abandoned`, the deadline |
| `store_collection` | One row per collection candidate (location, hash) and its state; `version` the object version recorded at `eligible` on a versioned bucket |
| `store_receipts` | One row per request, keyed by (store, generation, principal, request id); `request_hash` the SHA-256 of the request's canonical JSON ([Operations §6](pkf-0.18-operations.md)); `receipt` the receipt's JSON |
| `store_receipt_steps` | One row per step attempt of a receipt: `step_id`, `attempt_id`, the term it ran under, its outcome and publication |
| `store_inbox` | One row per checked online submission ([Storage §9](pkf-0.18-storage.md)), keyed like a receipt; `state` `submitted`, `taken`, `answered` |
| `store_snapshots` | One row per registered bucket snapshot ([Transfer §5](pkf-0.18-transfer.md)); its `(generation, sequence, vault_tree)` names a revision row exactly, which keeps that revision |
| `store_packages` | One row per package registered beside a revision (`history`, `drafts`, `unresolved`, [Transfer §8](pkf-0.18-transfer.md)), naming its manifest |
| `entries` | One row per entry of the head's vault manifest. `location` and the matching `db_sha256` or `chunk_sha256` for each file; null for directories |
| `entries.parent`, `parent_kind`, `name` | The parent directory's path and its kind (always `d`), null at the root; `name` the last component. `path` = `parent || '/' || name` |
| `entries.path_key` | The collision keys of the path's components ([Files App. N](pkf-0.18-files.md)) joined by `/`; null until decoded |
| `entries.role` | [Inventory §2](pkf-0.18-inventory.md); null until decoded |
| `store_index` | The revision the decoded rows as a whole reflect ([Storage §7](pkf-0.18-storage.md)), its vault tree, the codec, resolver and interpretation digest, and `vault_timezone`: the IANA zone the vault manifest's `timezone` names at that revision, null when it names none ([Files §4](pkf-0.18-files.md)); a change of zone is a change of `plainkeep/vault.md` and so re-derives it |
| `notes.title` | The file name without `.md` ([Files §5](pkf-0.18-files.md)) |
| `notes.raw_hash` | The raw hash of the bytes the row was decoded from; equal to `entries.sha256` once reconciled |
| `notes.text_state` | `utf8`; `invalid-utf8` or `contains-nul` (nothing decoded); `not-read` (larger than `max_decode_input`, [Storage §7](pkf-0.18-storage.md)) |
| `notes.header_state` | `none` (no header), `readable`, `unreadable` (a located header that is not a readable map), `disputed` (`fence-disputed`, [Files §6](pkf-0.18-files.md)), `undecodable` (the text could not be decoded), `not-decoded` (not read) |
| `notes.decode_state` | `complete`; `partial` (the body exceeded `max_decoded_text` and is null; the header is complete); `not-decoded` |
| `notes.header_start`, `header_end` | Byte offsets of the first byte of the opening fence line and the byte after the closing fence line's ending; null without a header |
| `notes.body_start`, `body` | The byte offset where the body starts, and the decoded text from there to the end, line endings unchanged; `body` null when partial |
| `notes.content_hash`, `revision` | The content hash and note revision of [Records §5](pkf-0.18-records.md); null when not decoded |
| `notes.row_digest` | The `pkf-rows/1` digest of the path's decoded rows ([Storage §7](pkf-0.18-storage.md)), over the columns of `notes`, `note_props`, `note_items`, `links`, `link_candidates` and `diagnostics` in the order this appendix creates them, `v_num` and `row_digest` left out |
| `note_props.prop`, `prop_pos` | The key as decoded, at most 1,024 bytes, and its 0-based position in the header |
| `note_props.kind`, `items` | `list` with `items` = the number of items, which are rows of `note_items` with `item_pos` 0, 1, … |
| `v_text` | A text value; for `unsupported`, the source spelling [Files App. C](pkf-0.18-files.md) encodes |
| `v_bool` | `0` or `1` for `bool` |
| `v_exact`, `v_num`, `v_num_key` | For `number`: the exact decimal text ([Files App. C](pkf-0.18-files.md)); the nearest binary64, ties to even, null when out of range; the key of App. S, null when it gives none |
| `diagnostics` | Every Files diagnostic for the entry, in the order the codec reports them, `diag_pos` from 0 |
| `links` | One row per occurrence in [Files App. L](pkf-0.18-files.md) order, `occ` from 0; `link_path` and `fragment` as App. L splits them; `warnings` the sorted warning codes joined by single spaces, empty when none |
| `links.prop`, `item_pos` | For a `header` occurrence, the property it sits in and, when that property is a list, the 0-based item; both null for a body occurrence |
| `link_candidates` | For `host-dependent` navigation, the candidates in Obsidian's ranking; for `ambiguous` targets, the candidates sorted by path bytes |
| `location_expected` | `pkf-place/1` in SQL ([Storage §3](pkf-0.18-storage.md)), for every file entry: `expected` beside the recorded `location` |
| `decode_pending` | Every path the reconcile rule must re-decode, with `reason` `undecoded`, `stale`, `missing` or `orphan`; a path may appear with two reasons |
| `live_manifests` | Every manifest a revision (vault and host trees), root, pin or package names, and every manifest in the base chain of one of them ([Storage §6](pkf-0.18-storage.md)) |

The tables `entries`, `notes`, `note_props`, `note_items`, `diagnostics`, `links`, `link_candidates` and `store_index`
are the ones [Query §6](pkf-0.18-query.md)'s derived projection reads through the views; their decoded columns are
those of `pkf-store/2` with the additions §8 lists.

### 2.3 Reserved names

A store MAY hold other tables only under a reserved prefix: `x_core_` (Core's), `x_core_live_` (collaborative working
state, or a separate schema, [Collaboration §2](pkf-0.18-collaboration.md)), and `x_<extension>_` for a derived
extension whose version is recorded in `store_meta` ([Storage §10](pkf-0.18-storage.md)). No such table is referenced
by a published table or view, and no reader of `pkf-store/3` needs one.

The prefix `pkf_` is reserved to PKF: `pkf_v<N>_` for the public read views (§5), and `pkf_query<N>_` for Query's
rebuildable derived projection over them ([Query §6](pkf-0.18-query.md)), which reads only `pkf_v1_*` and records the
index revision it was built from. A `pkf_query<N>_` relation is decoded state like the index: never authority, dropped
and rebuilt at will, and ignored by schema verification (§3.3).

## 3. Constraints and invariants

### 3.1 What the schema enforces

Every invariant below is enforced by the database at the statement or, where deferred, at commit; a program that
writes the tables cannot break it. Each one ran as a refusal on both engines (§7).

| Invariant | Enforced by |
|---|---|
| The store's locations are the profile's, and the profile's numbers are one of the defined combinations | `store_profile` `CHECK`; `entries.location`, `store_reservations.location`, `store_refs.location`, `store_collection.location` reference `store_locations` |
| A file entry has a size, hash and location; a directory has none | `entries` `CHECK` on `kind` |
| A `db` entry has its `contents` row; a `chunked` entry has its `blobs` row; neither names other bytes | `location = 'db'` ⇔ `db_sha256` set, `location = 'chunked'` ⇔ `chunk_sha256` set, each equal to `sha256`, with deferred foreign keys to `contents` and `blobs` |
| A `db` entry is at most 8 MiB | `entries` `CHECK`; `contents.size` `CHECK` |
| The inventory is prefix-closed and nothing lies below a file | Deferred foreign key `(parent, parent_kind)` → `entries (path, kind)` with `parent_kind = 'd'`; `path = parent || '/' || name` |
| Names and paths are within limits and well-formed | `octet_length` limits on `path` (1–1,023) and `name` (1–255); `name` is not `.` or `..` and has no `/` |
| Content bytes are bytes, of the declared length | `CAST(data AS BYTEA) = data` (on SQLite, `BLOB`), and `length(data) = size` |
| A chunked byte string has the right number of chunks, each within the chunk size | `blobs` `CHECK` on `chunk_count`; `blob_chunks` `CHECK` on length |
| A manifest's delta chain is at most 32 deep and its base exists | `manifests` `CHECK` on `depth`; `base` references `manifests` |
| A revision's trees exist; a publication has a parent; an activation names its origin | Deferred foreign keys on `vault_tree`, `host_tree`, `revision_roots.tree`; `CHECK` on `cause` |
| Every revision belongs to a claimed generation | `store_revisions.generation` references `store_generations` |
| The head names a revision exactly, in the authority's generation | Composite deferred foreign keys `(generation, sequence, vault_tree)` → `store_revisions` and `(one_row, generation)` → `store_authority` |
| A pinned, snapshotted or packaged revision, and the head's revision, cannot be deleted | Foreign keys from `store_pins`, `store_snapshots`, `store_packages` and `store_head` to `store_revisions`, with no cascade |
| A pin and a package name a manifest the store holds | `store_pins.tree`, `store_packages.tree` reference `manifests` |
| A snapshot's tree is its revision's | Composite foreign key `(generation, sequence, vault_tree)` |
| The authority record's fields agree with its state | Eleven `store_authority` `CHECK`s: transfer id and role together; every state but `active` in a transfer; source states with role `source`; destination states with role `destination`; `active` with no role, or a destination whose slot is `active`; a source revision in every transfer state past `draining` and on destinations; a digest on `verified`; the slot only on destinations, `abandoned` or with `active`; destination identity on `moved`; evidence on `cancelled` |
| A session row has a holder; a released row has none | `store_path_terms` `CHECK` |
| Receipts, steps and inbox rows are scoped to this store and generation | Keys `(store_id, generation, principal, request_id)`; `store_id` references `store_identity`; steps reference their receipt (deferred) |
| A `retire` envelope has no publication id; every other has one, unique | `store_changes` `CHECK` and `UNIQUE` |
| A header link names its property; a body link names none; an item position needs a property | `links` `CHECK`s |
| Decoded rows have consistent states | `notes` `CHECK` over `text_state`, `header_state`, `decode_state` and the nullable columns; byte limits on `id` (255), `type` (1,024), `prop` (1,024), link paths (1,023), `code` (255) |

A `CHECK` passes when its expression is true **or null** ([PostgreSQL 17, Constraints](https://www.postgresql.org/docs/17/ddl-constraints.html)),
so every column a `CHECK` relies on is either `NOT NULL` or tested with `IS NULL` explicitly.

### 3.2 What the procedures enforce

These invariants need data from more than one row, or the store's bytes, and are kept by the procedures of §4 and
verified by the reconcile rule ([Storage §7](pkf-0.18-storage.md)):
- `entries` equals the head's vault manifest (`inventory-diverged` otherwise).
- A manifest's bytes hash to its `tree`, and a delta applied to its base gives them (`manifest-invalid`).
- A content row, blob or object hashes to its key (`content-corrupt`, `object-corrupt`).
- Sequences grow by one within a generation; `parent_revision` names the previous revision of the lineage.
- Publication requires the positive authority match, the head compare-and-swap and the session check (§4.3).
- The outcome slot is written at most once, by T5 or T7 (§4.6).
- The live set and collection states (§4.9).

### 3.3 Schema verification

Before its first write in a session, and on opening a store it did not create, a program MUST verify the schema:
1. `store_meta.schema` is `pkf-store/3`, and every `ext:` row names a version it knows; otherwise it does not write
   (`store-unsupported`, [Storage §11](pkf-0.18-storage.md)).
2. Every table, column, type, key, `CHECK`, index and view of App. S exists as App. S creates it (on SQLite, with
   `BLOB` for the byte type), compared through the catalogue (`sqlite_schema` and `pragma_table_info`,
   `pragma_foreign_key_list`; PostgreSQL `information_schema` and `pg_catalog`). A missing or changed object is
   `schema-mismatch` (error): the program does not write, and reports the first difference. Additional `x_` tables are
   allowed (§2.3).
3. **PostgreSQL**: the database collation is `C`. The program reads `datcollate` from `pg_database` and runs the
   probe `SELECT CASE WHEN 'B' < 'a' THEN 1 ELSE 0 END`, which gives 1 under `C` (byte order: `B` is 0x42, `a` 0x61)
   and 0 under linguistic collations. Any other answer is `collation-not-c` (error), and the program does not write.
   Byte order of text is what the manifest order and Query's compiled SQL assume ([Query §6](pkf-0.18-query.md)).
4. **SQLite**: `PRAGMA foreign_keys` is on for the connection, and `sqlite_version()` is at least 3.43.0 (§6.2).

### 3.4 Codes

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `schema-mismatch` | error | refuse | A table, column, type, key, `CHECK`, index or view differs from App. S; the program does not write (§3.3) |
| `collation-not-c` | error | refuse | A PostgreSQL store whose database collation is not `C`; the program does not write (§3.3) |

The refusals the procedures return (`head-fenced`, `head-stale`, `term-stale`, `deletion-pending`,
`collection-not-quiescent`, `idempotency-conflict` …) are owned by [Storage §11](pkf-0.18-storage.md),
[Operations §10](pkf-0.18-operations.md) and [Transfer §10](pkf-0.18-transfer.md).

## 4. Procedures

Each procedure is one transaction unless it says otherwise. Parameters are written `:name`. Every statement that
changes the authority record, a path term or the head uses `RETURNING` and treats **no row** as the refusal; nothing
is inferred from a row count alone. SQLite transactions that write begin with `BEGIN IMMEDIATE`; PostgreSQL runs them
under `READ COMMITTED`, where an `UPDATE` waits for a concurrent writer of the same row and then re-evaluates its
`WHERE` clause against the committed row. The authority record is the one row every writer updates first, so it
serialises publications, grants, releases, transitions and collection steps on both engines.

### 4.1 Creating a store

In one transaction: insert `store_identity`, the profile's `store_locations` rows, `store_profile`, `store_meta`
(`schema`, `descriptor`, `vault_id`), generation 1 (`reason` `create`, or `transfer` on a destination), the authority
record (`active` at term 1, or `staged` on a transfer destination with the transfer id, role `destination` and source
revision), and, for an active store, the first manifest, its contents and entries, the first revision (`cause`
`create`, or `transfer-activation` by §4.6), the head and its envelope. A destination in `staged` has no head; its
`pkf_v1_state` is empty.

### 4.2 Acquiring a writer term

```sql
UPDATE store_authority SET term = term + 1, changed_at = :at
 WHERE one_row = 1 AND state = 'active' AND term = :observed
   AND NOT EXISTS (SELECT 1 FROM store_collection_runs WHERE state = 'running')
RETURNING generation, term;
```

The returned pair is the writer's. No row: the term moved, the store is not `active`, or a collection is running. An
exclusive independent publication then force-releases the generation's sessions:

```sql
UPDATE store_path_terms SET term = term + 1, state = 'released', holder = NULL, changed_at = :at
 WHERE generation = :g AND state = 'session' RETURNING path;
```

### 4.3 Publication

Steps 1–4 of [Storage §4](pkf-0.18-storage.md) (read, compute, reserve, stage and verify) happen before this
transaction. Then, in one transaction, in this order:

```sql
-- 1. authority: positive match, taking the authority row's lock               no row: head-fenced
UPDATE store_authority SET changed_at = changed_at
 WHERE one_row = 1 AND generation = :g AND term = :term AND state IN ('active', 'draining')
RETURNING term;

-- 2. head compare-and-swap                                                     no row: head-stale
UPDATE store_head SET sequence = :n + 1, vault_tree = :new_tree, updated_at = :at
 WHERE one_row = 1 AND generation = :g AND sequence = :n
RETURNING sequence;

-- 3a. ordinary publication: no open session on any written path                a row: term-stale
SELECT path FROM store_path_terms WHERE generation = :g AND state = 'session' AND path = :p;
-- 3b. session publication: positive match of its own path term                 no row: term-stale
UPDATE store_path_terms SET changed_at = changed_at
 WHERE generation = :g AND path = :p AND term = :path_term AND holder = :holder AND state = 'session'
RETURNING term;

-- 4. read set: each path's raw hash (or absence) as read, each named predicate  differs: Operations' outcome
SELECT sha256 FROM entries WHERE path = :p;

-- 5. pending deletion of a reused byte string                                  a row: deletion-pending
SELECT state FROM store_collection
 WHERE location = :loc AND sha256 = :h AND state IN ('reserved', 'rechecked', 'deleted');
```

Then install, in the same transaction:
- each new database-class byte string: `INSERT INTO contents … ON CONFLICT (sha256) DO UPDATE SET touched_at =
  excluded.touched_at`, or its `blobs` and `blob_chunks` rows;
- the changed `entries` rows (deleted paths deleted, children first; new directories before their children), with
  `role` and `path_key` null unless the publisher decodes;
- the new manifest, `ON CONFLICT (tree) DO NOTHING`, as a delta on the previous vault tree when its depth stays at most
  32, else whole; `revision_roots` and the host tree when they change;
- the revision row (`cause` `publish`, `parent_revision` = `rev:<store>/<g>/<n>`, `parent_tree` the previous tree,
  `writer_term` = `:term`, the `publication_id`, `principal` and `request_id` when a request is applied) with its
  record;
- the receipt and its steps (§4.8) when plainkeep or the inbox processor publishes;
- the envelope: `INSERT INTO store_changes (generation, sequence, kind, publication_id, envelope, created_at) VALUES
  (:g, :n + 1, 'publication', :publication_id, :envelope, :at)`;
- decoded rows of the changed paths, and `store_index`, when the publisher maintains the index synchronously;
- `DELETE FROM store_reservations WHERE publication_id = :publication_id`.

Commit. On `head-stale`, roll back and follow [Storage §4](pkf-0.18-storage.md): re-read the head and the
publications since, revalidate the read set, recompute the manifest on the new head and retry, within the deadline
and Operations' contention bound. Deferred foreign keys are checked at commit, so a publication that forgets a content row, a parent
directory or a manifest fails as a whole there.

### 4.4 Sessions: grant, release, rename

```sql
-- grant (and take-over): under the authority lock, state active
UPDATE store_authority SET changed_at = changed_at
 WHERE one_row = 1 AND generation = :g AND term = :term AND state = 'active' RETURNING term;
INSERT INTO store_path_terms (generation, path, term, state, holder, changed_at)
VALUES (:g, :path, 1, 'session', :holder, :at)
ON CONFLICT (generation, path) DO UPDATE
   SET term = store_path_terms.term + 1, state = 'session', holder = excluded.holder,
       changed_at = excluded.changed_at
RETURNING term;

-- release by the holder: under the authority lock, state active or draining
UPDATE store_authority SET changed_at = changed_at
 WHERE one_row = 1 AND generation = :g AND term = :term AND state IN ('active', 'draining') RETURNING term;
UPDATE store_path_terms SET term = term + 1, state = 'released', holder = NULL, changed_at = :at
 WHERE generation = :g AND path = :path AND term = :path_term AND holder = :holder AND state = 'session'
RETURNING term;
```

No row from the first statement of either: the caller's writer term is stale or the state forbids it. No row from the
release: the caller no longer holds the session. Because the release takes the authority row's lock, it waits for a
publication in progress; this round measured a release that waited 1.5 s for a session publication holding the lock
and then released at the next term (§7).

**Rename of a held note** (`staged`: not run this round), in the rename's own publication, after step 3b matched the
old path: release the old path (`term + 1`, `released`), then insert or raise the new path's row to
`greatest(:path_term, existing term) + 1` with state `session` and the same holder (`max` on SQLite), and return it.

### 4.5 Source transitions T1, T2, T4, T6, T8, T9

The transitions are [Transfer §3](pkf-0.18-transfer.md)'s; `:x` is the transfer id, `:sr` the source revision,
`:seq` the head sequence the caller expects. Each is one statement in its own transaction; no row is the refusal
Transfer names.

```sql
-- T1 active -> draining (term unchanged)
UPDATE store_authority SET state = 'draining', transfer_id = :x, transfer_role = 'source', changed_at = :at
 WHERE one_row = 1 AND state = 'active' AND transfer_id IS NULL AND generation = :g AND term = :t
RETURNING term;

-- T2 draining -> active (transfer fields cleared, term unchanged)
UPDATE store_authority SET state = 'active', transfer_id = NULL, transfer_role = NULL, changed_at = :at
 WHERE one_row = 1 AND state = 'draining' AND generation = :g AND term = :t AND transfer_id = :x
RETURNING term;

-- T4 draining -> frozen (term + 1; head at :seq; no open session)
UPDATE store_authority SET state = 'frozen', term = term + 1, source_revision = :sr, changed_at = :at
 WHERE one_row = 1 AND state = 'draining' AND generation = :g AND term = :t AND transfer_id = :x
   AND EXISTS (SELECT 1 FROM store_head h WHERE h.one_row = 1 AND h.generation = :g AND h.sequence = :seq)
   AND NOT EXISTS (SELECT 1 FROM store_path_terms p WHERE p.generation = :g AND p.state = 'session')
RETURNING term;

-- T6 frozen -> moved (records the destination)
UPDATE store_authority SET state = 'moved', destination_store_id = :ds, destination_generation = :dg,
       moved_to = :to, changed_at = :at
 WHERE one_row = 1 AND state = 'frozen' AND generation = :g AND term = :t AND transfer_id = :x
   AND source_revision = :sr
   AND EXISTS (SELECT 1 FROM store_head h WHERE h.one_row = 1 AND h.generation = :g AND h.sequence = :seq)
RETURNING term;

-- T8 frozen -> cancelled (with the destination's abandoned outcome as :ev)
UPDATE store_authority SET state = 'cancelled', cancel_evidence = :ev, changed_at = :at
 WHERE one_row = 1 AND state = 'frozen' AND generation = :g AND term = :t AND transfer_id = :x
   AND source_revision = :sr
   AND EXISTS (SELECT 1 FROM store_head h WHERE h.one_row = 1 AND h.generation = :g AND h.sequence = :seq)
RETURNING term;

-- T9 cancelled -> active (term + 1: the pre-freeze term + 2; transfer fields cleared)
UPDATE store_authority SET state = 'active', term = term + 1, transfer_id = NULL, transfer_role = NULL,
       source_revision = NULL, cancel_evidence = NULL, changed_at = :at
 WHERE one_row = 1 AND state = 'cancelled' AND generation = :g AND term = :t AND transfer_id = :x
   AND EXISTS (SELECT 1 FROM store_head h WHERE h.one_row = 1 AND h.generation = :g AND h.sequence = :seq)
RETURNING term;
```

T8 with a null `:ev` is refused by the `CHECK` that a cancelled source has evidence. T6 and T8 present the frozen term
(`:t` = the term T4 returned); a caller holding the pre-freeze term gets no row. A repeated T6 gets no row and reads
the record to see it already moved.

### 4.6 Destination transitions T3, T5, T7: the outcome slot

```sql
-- T3 staged -> verified
UPDATE store_authority SET state = 'verified', verified_digest = :vd, changed_at = :at
 WHERE one_row = 1 AND state = 'staged' AND transfer_id = :x AND source_revision = :sr
   AND transfer_outcome IS NULL
RETURNING term;

-- T5 verified -> active: writes the slot 'active', term + 1
UPDATE store_authority SET state = 'active', transfer_outcome = 'active', term = term + 1, changed_at = :at
 WHERE one_row = 1 AND state = 'verified' AND transfer_id = :x AND source_revision = :sr
   AND transfer_outcome IS NULL
RETURNING term;

-- T7 writes the slot 'abandoned'; only while staged or verified with an empty slot
UPDATE store_authority SET transfer_outcome = 'abandoned', changed_at = :at
 WHERE one_row = 1 AND transfer_id = :x AND state IN ('staged', 'verified') AND transfer_outcome IS NULL
RETURNING term;
```

T5 runs in one transaction with the destination's first revision: when the `UPDATE` returns the new term, insert the
revision (generation 1, sequence 1, `cause` `transfer-activation`, `origin_revision` = `:sr`, `writer_term` = the
returned term), the head and the envelope, and commit. When it returns no row, read
`SELECT state, transfer_id, transfer_outcome FROM store_authority WHERE one_row = 1`: (`active`, `:x`, `active`)
means an earlier attempt of the same transfer activated, and the retry succeeds without a second revision; anything
else is the refusal Transfer names. Activation and abandonment compete for the one slot, so at most one ever succeeds;
after T7 the record is the durable proof T8 needs.

### 4.7 Starting a generation

A restore over the same store ([Transfer §7](pkf-0.18-transfer.md)), in one transaction, after the generation claim
in the object root has succeeded:

```sql
INSERT INTO store_generations (generation, reason, parent_generation, parent_sequence, transfer_id, claimed_at)
VALUES (:ng, :reason, :og, :restored_seq, NULL, :at);
UPDATE store_authority SET generation = :ng, term = term + 1, changed_at = :at
 WHERE one_row = 1 AND generation = :og AND state = 'active' RETURNING term;
-- the revision (:ng, 1): cause 'generation-start', parent_revision rev:<store>/<og>/<restored_seq>, the restored tree
UPDATE store_head SET generation = :ng, sequence = 1, vault_tree = :tree, updated_at = :at
 WHERE one_row = 1 AND generation = :og;
INSERT INTO store_changes (generation, sequence, kind, publication_id, envelope, created_at)
VALUES (:ng, 1, 'generation-start', :publication_id, :envelope, :at);
-- one 'retire' envelope per retained revision (:og, n) with n > :restored_seq, kind 'retire', publication_id NULL
```

Every writer and session of the old generation then finds no match: its `(generation, term)` is not the record's, and
`store_path_terms` has no rows for the new generation.

### 4.8 Receipts and submissions

```sql
INSERT INTO store_receipts (store_id, generation, principal, request_id, request_hash, outcome,
                            publication_id, receipt, at)
VALUES (:store, :g, :principal, :request_id, :hash, :outcome, :publication_id, :receipt, :at)
ON CONFLICT (store_id, generation, principal, request_id) DO UPDATE
   SET outcome = excluded.outcome, publication_id = excluded.publication_id,
       receipt = excluded.receipt, at = excluded.at
 WHERE store_receipts.request_hash = excluded.request_hash
RETURNING outcome;
```

No row: the key exists with a different request hash (`idempotency-conflict`, [Operations §6](pkf-0.18-operations.md)).
Each step attempt is one `store_receipt_steps` row keyed by its step and attempt ids, so a retry never overwrites an
earlier attempt. A submission is `INSERT INTO store_inbox (…, state) VALUES (…, 'submitted')`; the processor moves it
to `taken` and `answered` with positive matches on its key and state.

### 4.9 Pins, snapshots, retention and collection

- **Pin**: insert one `store_pins` row per tree with one `pin_id` in one transaction; unpin: delete them. A pin that
  names a revision blocks that revision's deletion.
- **Register a bucket snapshot**: `INSERT INTO store_snapshots (generation, sequence, vault_tree, published_at,
  registered_at)`; the composite key refuses a tree that is not the revision's.
- **Retention**: `DELETE FROM store_revisions WHERE (generation, sequence)` for each revision outside retention
  ([Storage §6](pkf-0.18-storage.md)), oldest first; the foreign keys refuse a pinned, snapshotted, packaged or head
  revision, and `revision_roots` and `store_changes` rows go with it.
- **Collection**:
  1. acquire a term (§4.2) and, in one transaction with a re-match of that term, check that no row is `session` in
     `store_path_terms`, no reservation is unexpired, and no prepared publication is unsettled; insert the
     `store_collection_runs` row `running`. Otherwise `collection-not-quiescent`;
  2. compute the live set in one snapshot read: `live_manifests`, the hashes those manifests and `entries` name,
     unexpired `store_reservations` and `store_refs`, chunk blobs of live manifests, registered snapshot files;
  3. for each candidate, one transaction per state change, each first re-matching the collector's term:
     `INSERT INTO store_collection … ON CONFLICT (location, sha256) DO UPDATE SET state = excluded.state` through
     `eligible`, `reserved`, `rechecked`; then delete the row (`DELETE FROM contents WHERE sha256 = :h AND NOT EXISTS
     (SELECT 1 FROM entries WHERE sha256 = :h)`) or the object, set `deleted`, verify, set `completed`;
  4. set the run `completed`. A later acquisition sets a run past its deadline `abandoned`.

### 4.10 Reading

A reader of the mutable tables or the views begins one read transaction (PostgreSQL `REPEATABLE READ` or
`SERIALIZABLE`; SQLite `BEGIN` in WAL mode), reads `pkf_v1_state` first and everything else in the same transaction.
A reader working from manifests reads `store_head`, the revision row and `manifests` (applying deltas from the base
chain), and verifies the tree hash before trusting the result ([Storage §4](pkf-0.18-storage.md)).

## 5. Public views

Each view is created by App. S Part 8. Column types follow the tables they read; every value set is closed.

### 5.1 `pkf_v1_state`

One row when the store has a head; none on a `staged` or `verified` destination.

| Column | Value |
|---|---|
| `store_id` | The store's id |
| `generation`, `sequence` | The head |
| `revision` | `rev:<store_id>/<generation>/<sequence>` |
| `vault_tree`, `host_tree` | The head revision's trees |
| `writer_term`, `publication_id`, `published_at` | Of the head revision |
| `authority_state` | The authority record's state |
| `profile`, `placement` | The store's profile and placement rule |
| `index_generation`, `index_sequence`, `index_revision`, `index_tree` | The revision the decoded rows reflect; null when unindexed |
| `codec`, `resolver`, `interpretation_digest`, `indexed_at` | Of the decoded rows; null when unindexed |
| `vault_timezone` | The vault's IANA zone at the index revision, null when the manifest names none or the store is unindexed |
| `freshness` | `unindexed` (no index row), `current` (the index is at the head), `stale` |
| `pending_paths` | The number of rows of `decode_pending` |

### 5.2 `pkf_v1_files`

One row per entry: `path`, `kind`, `size`, `raw_hash`, `location`, `parent`, `name`, `role`, `path_key`,
`decode_status`, `freshness`.
- `decode_status`: `not-applicable` (a directory, or a file that is neither note nor configuration), `undecoded` (no
  role or key yet), `stale` (its note row was decoded from other bytes), `complete`, `partial`, `not-decoded` (the
  note row's `decode_state`), `missing` (a note or configuration file with no note row).
- `freshness`: `stale-path` (undecoded, stale or missing), `stale-index` (the index is behind the head), `current`.

### 5.3 The decoded views

| View | Columns |
|---|---|
| `pkf_v1_notes` | `path`, `title`, `id`, `type`, `text_state`, `header_state`, `decode_state`, `header_json`, `body`, `header_start`, `header_end`, `body_start`, `content_hash`, `note_revision`, `raw_hash`, `freshness` |
| `pkf_v1_properties` | `path`, `prop`, `prop_pos`, `kind`, `value_state`, `v_text`, `v_bool`, `v_exact`, `v_num`, `v_num_key`, `items`, `raw_hash`, `freshness` |
| `pkf_v1_items` | `path`, `prop`, `item_pos`, `kind`, `value_state`, `v_text`, `v_bool`, `v_exact`, `v_num`, `v_num_key`, `raw_hash`, `freshness` |
| `pkf_v1_links` | `source`, `occ`, `form`, `prop`, `item_pos`, `link_text`, `link_path`, `fragment`, `nav_status`, `nav_path`, `target_status`, `target_path`, `target_id`, `target_reason`, `fragment_status`, `warnings`, `raw_hash`, `freshness` |
| `pkf_v1_diagnostics` | `path`, `diag_pos`, `code`, `line_no`, `detail`, `raw_hash`, `freshness` |

- `raw_hash` is the raw hash the row was decoded from (for diagnostics, the entry's).
- `freshness`: `stale-path` when the entry is gone, has other bytes, or is no longer a note or configuration file;
  `stale-index` when the row is fresh for its path but the index is behind the head; `current` otherwise. No row is
  `current` while the index is behind (§7).
- `value_state` (properties and items): `null`, `unsupported`, `empty` (an empty list, or empty text), `value`. A
  property that is absent has no row.
- The enumerations of `text_state`, `header_state`, `decode_state`, `kind`, `form`, `nav_status`, `target_status` and
  `fragment_status` are the table columns' (App. S).

### 5.4 Datasets have no view in 0.18

Datasets are read-only first ([Records §7](pkf-0.18-records.md)): a CSV or JSONL data file is an ordinary `asset`
entry, kept byte for byte, and a reader reads its rows by reading the file. No `pkf_v1_*` view exposes dataset rows in
0.18, and nothing in `pkf-store/3` holds them. A relational projection of dataset rows (its keys, its typing, how it
reports a malformed row, and how it stays an index rather than an authority) is an open question for 0.19.

### 5.5 Read-only

The views are plain, multi-table views: PostgreSQL refuses an `UPDATE` through them ("cannot update view") and SQLite
refuses any write to a view without an `INSTEAD OF` trigger, which the schema never creates. A hosted deployment
grants readers `SELECT` on `pkf_v1_*` only ([Storage §10](pkf-0.18-storage.md)).

## 6. Backend profiles and limits

### 6.1 Limit values

| Limit ([Storage §3](pkf-0.18-storage.md)) | `sqlite-directory` | `sqlite-snapshot` | `postgres-object` | `edge-object` (experimental) |
|---|---|---|---|---|
| `max_path_bytes` / `max_name_bytes` | 1,023 / 255 | 1,023 / 255 | 1,023 / 255 | 1,023 / 255 |
| `max_content_row` | 8,388,608 | 8,388,608 | 8,388,608 | 0: every database-class byte string is chunked |
| `max_chunk` | 1,048,576 | 1,048,576 | 1,048,576 | 1,048,576 |
| `max_manifest_row` | 8,388,608 (larger: chunked) | 8,388,608 | 8,388,608 | 0 (chunked) |
| `max_object` | The directory's file system (`staged`) | none: no object store | The object store's (`staged` per store) | R2's (`staged`) |
| `max_key_bytes` | 1,024 | 1,024 | 1,024 | 1,024 |
| `max_decode_input` / `max_decoded_text` | 67,108,864 / 8,388,608 (`staged`) | same | same | same |
| `max_publication_entries` / `max_publication_bytes` | 100,000 / 1,073,741,824 (`staged`) | read-only | 100,000 / 1,073,741,824 (`staged`) | `staged`: bounded by statement and parameter limits |

Why these values:
- **Row and value size.** SQLite's default maximum string or BLOB is 1,000,000,000 bytes and its default maximum
  number of host parameters 32,766 ([SQLite, Limits](https://www.sqlite.org/limits.html)). PostgreSQL stores a field
  of at most 1 GB and a query takes at most 65,535 parameters
  ([PostgreSQL 17, Appendix K](https://www.postgresql.org/docs/17/limits.html)). Both are far above 8 MiB, which is
  chosen so that every database-class file is one row and one decoder input.
- **Edge.** A SQLite-backed Durable Object allows a string, BLOB or table row of at most 8 MB, an SQL statement of
  at most 100 KB, at most 100 bound parameters per query, and 10 GB per object
  ([Cloudflare, Durable Objects limits](https://developers.cloudflare.com/durable-objects/platform/limits/)). D1
  allows a row or BLOB of at most 2,000,000 bytes, a statement of 100,000 bytes, 100 bound parameters and 10 GB per
  database ([Cloudflare, D1 limits](https://developers.cloudflare.com/d1/platform/limits/)). An 8 MiB row (8,388,608
  bytes) exceeds "8 MB" if MB is 10⁶ bytes and always exceeds D1's limit, so the edge profile chunks every byte string
  at 1 MiB and its inserts bind few parameters each ([Storage adapters §7](../engine/storage-adapters-1.md)).
- **Index keys.** A PostgreSQL B-tree entry is limited to about a third of a page
  ([PostgreSQL 17, B-Tree Indexes](https://www.postgresql.org/docs/17/btree.html)); this round's 3,000-byte key was
  refused with "index row size 3016 exceeds btree version 4 maximum 2704" (§7). Every indexed text column is limited
  to at most 1,024 bytes (paths 1,023, ids and codes 255), within that bound with room for a second column.
- **Paths.** 1,023 bytes and names of 255 bytes are the portable limits of [Files §8](pkf-0.18-files.md); a store
  refuses longer ones (`limit-exceeded`) even when they are representable.

### 6.2 SQLite

- **Version 3.43.0 or later**: the schema's byte limits use `octet_length`, added in 3.43.0
  ([SQLite 3.43.0 release notes](https://www.sqlite.org/releaselog/3_43_0.html)); `RETURNING` needs 3.35.0
  ([SQLite, RETURNING](https://www.sqlite.org/lang_returning.html)).
- **Byte type.** The schema text says `BYTEA`; SQLite runs it with `BLOB` (App. S). SQLite would accept `BYTEA` as a
  type name but give it numeric affinity, which converts text that looks like a number
  ([SQLite, Datatypes](https://www.sqlite.org/datatype3.html)). The `CHECK (CAST(data AS BLOB) = data)` then refuses
  any value that is not a blob: this round, text `'0012'` and integer `12` were refused and the bytes `0012` bound as
  a blob were accepted and stayed a blob (§7).
- **Every connection** that writes sets `PRAGMA foreign_keys = ON`; the store uses WAL with `synchronous = FULL`
  ([Storage §4](pkf-0.18-storage.md)).
- Text compares by bytes (`BINARY`), which is code point order for UTF-8 ([Query §6](pkf-0.18-query.md)).

### 6.3 PostgreSQL

- **Version 17.** Create the database with `LOCALE 'C' TEMPLATE template0`, so that text compares by bytes; the
  probe of §3.3 checks it (`collation-not-c`).
- Writers run under `READ COMMITTED` (§4); readers under `REPEATABLE READ` or `SERIALIZABLE` (§4.10). Synchronous
  commit stays on.
- One schema per vault, set with `search_path`. The application role does not own the tables; the views are granted
  separately ([Storage §10](pkf-0.18-storage.md)). Row security is not isolation: table owners and roles with
  `BYPASSRLS` bypass it unless `FORCE ROW LEVEL SECURITY` is set
  ([PostgreSQL 17, Row Security Policies](https://www.postgresql.org/docs/17/ddl-rowsecurity.html)).

### 6.4 Edge (experimental)

The `edge-object` profile runs App. S in a SQLite-backed Durable Object per vault with R2 as the object store. It is
not required for the first hosted release and is `staged` here: no statement of this part ran on a Durable Object or
on D1. Its adapter must qualify at least: the 8 MB value limit against 1 MiB chunks, the 100 KB statement and
100-parameter limits against App. S's longest statements and §4.3's inserts, `octet_length` and `RETURNING` in the
platform's SQLite, deferred foreign keys, and transactions spanning a publication
([Storage adapters §7](../engine/storage-adapters-1.md)).

## 7. Test evidence

**This round's run** executed App. S and the procedures of §4 on **SQLite 3.53.1** (through Python 3.13, foreign keys
on, WAL) and **PostgreSQL 17.11** (Docker `postgres:17`, database created with `LOCALE 'C' TEMPLATE template0`, through
psycopg 3.3.10). **200 checks passed, 0 failed**: 100 on each engine, the same checks on both except where an engine
has no counterpart (SQLite's byte class; PostgreSQL's B-tree probe). Harness: `exercise3.py`; output `RESULTS3.txt`
(the round's scratch directory `w4/`).

| Area | What ran, on both engines unless stated | Result |
|---|---|---|
| Schema | App. S created 33 tables, 14 views, 13 secondary indexes; PostgreSQL collation probe gave the `C` answer | pass |
| Tree hash | The store's first revision has the vault tree of `inventory/tree-example`, `7eb4bee5…d844` ([Inventory §3](pkf-0.18-inventory.md)) | reproduced |
| Placement | `location_expected` agreed with every entry; under `sqlite-snapshot`, notes `db` and every other file `chunked` | pass |
| Independent read | Manifest, contents and object directory reproduced the vault byte for byte | pass |
| Independent publication | Acquired term 2 (fencing term 1), force-released sessions, published sequence 2 (a changed note, an added PDF in the object directory, a deleted note) in one attempt; a writer on term 1 then got `head-fenced` | pass |
| Deltas | Sequence 2's manifest stored as a delta of depth 1, **222 bytes**, reconstructed to its tree; `live_manifests` kept a head's whole chain (6 manifests) after older revisions were deleted | pass |
| Contention | A stale compare-and-swap returned no row and rolled back fully; an unrelated head move was retried and published; a changed input was `precondition-failed` (contested), not retried | pass |
| Sessions | Grant at term 1; session publication by positive match; ordinary publication to a held path `term-stale`; release to term 2; a delayed flush after release `term-stale` with the head unchanged; a second release under the stale term changed nothing; re-grant 3, take-over 4; the replaced holder's late flush `term-stale` | pass |
| Release ordering | A release waited for an in-flight session publication holding the authority lock (**1.5 s** on each engine) and then released at the next term | pass |
| Receipts | Two principals with one request id kept two receipts; same key with another hash updated nothing (`idempotency-conflict`); a duplicate insert, an orphan step and another store's receipt were refused | pass |
| Constraints | Refused: a file entry with null size, hash and location; a pin of an absent manifest; a head whose tree differs from its revision; a `db` entry without contents (at commit); a location the profile does not offer; a missing parent (at commit); an entry below a file; a path that is not parent/name; `moved` without the destination; a publication without a parent; a path of 1,028 bytes and 347 characters. Accepted: a path of exactly 1,023 bytes | pass |
| Byte class (SQLite) | Text `'0012'` and integer `12` refused in `contents.data`; the bytes bound as a blob accepted and kept as a blob | pass |
| Key size (PostgreSQL) | A 3,000-byte B-tree key refused: "index row size 3016 exceeds btree version 4 maximum 2704" | as cited in §6.1 |
| Views | Update through `pkf_v1_notes` refused; after indexing, `pkf_v1_state` `current` with 0 pending paths and the property and file rows `current`; after an independent publication, `stale` with 2 pending, the changed note `stale-path`, the new file `undecoded`, every other row `stale-index`; no row `current` while the index is behind | pass |
| Index state and links | `pkf_v1_state.vault_timezone` read the zone recorded at index time; `pkf_v1_links` gave a header link its property and list item and a body link neither; a body link naming a property, a header link without one, and a body link with an item position were refused | pass |
| Inbox | A checked submission inserted without touching a decoded table | pass |
| Row integrity | The `pkf-rows/1` digest matched the stored rows; a body edit with the raw hash unchanged was detected | pass |
| Retention | Deleting a pinned revision, a snapshotted revision or the head's revision refused; a snapshot registered with a wrong tree refused | pass |
| Collection | An open session blocked the start; no term could be acquired while a run was `running`; an unreferenced content row went `eligible` → `reserved` → `rechecked` → `deleted` → `completed`; a publication reusing a hash left `deleted` by an abandoned run got `deletion-pending` | pass |
| Generations | A point-in-time restore claimed generation 2 and started it at sequence 1 with the restored tree; a writer of generation 1 got `head-fenced`; a session of generation 1 had no match | pass |
| Move, source | Active → moved directly: no row. T1; a second transfer's T1: no row; T2; no grant while draining; T4 refused with an open session, with a stale sequence and with another transfer id; T4 at term 6; every publication on the frozen source `head-fenced`; frozen → active directly: no row; T6 with the pre-freeze term: no row; T6; repeated T6: no row; T8 without evidence refused by `CHECK`; T8; T9 at the pre-freeze term + 2; publication resumed | pass |
| Move, destination | A staged destination had no `pkf_v1_state` row; staged → active directly: no row; T3; T5 once, writing the slot and the `transfer-activation` revision citing its origin; a retried T5 read the slot and succeeded without a second revision; T7 after activation: no row. In the abandon branch, T7 wrote `abandoned` and T5 could never succeed | pass |
| Chunking | A 2,500,000-byte asset stored as 3 chunks of at most 1,048,576 bytes reassembled to its raw hash; a chunked entry without its blob refused at commit; a wrong chunk count refused | pass |

**What this run did not cover** (`staged`): the rename of a held path (§4.4); head-only retries under real
concurrency beyond the scripted interleavings; a real object store (S3, R2) and versioned deletion; durability under
power loss; the edge profile, Durable Objects and D1 (§6.4); the real Files codec and resolver (a stand-in decoder
produced the decoded rows); the change envelope's JSON (a placeholder was stored); the schema verification of §3.3 as
a program; the limit values marked `staged` in §6.1; `storage/incremental-equals-full`; the interleaving test and
model check that concurrent collection needs ([Storage §6](pkf-0.18-storage.md)).

**Carried from 0.17** (`pkf-store/2`, SQLite 3.54.0 and PostgreSQL 17.11; [Storage 0.17 §10](pkf-0.17-storage.md)):
a reconcile that re-decoded only the pending paths left a link in an unchanged note unresolved after its target was
added, where a rebuild resolved it; this is why [Storage §7](pkf-0.18-storage.md)'s reconcile rule recomputes
dependent rows. Its rebuild-identity and Query-compilation runs over the decoded tables carry over unchanged, because
those tables keep their columns (§8).

## 8. Changes from `pkf-store/2`

**Changed**
- The schema version is `pkf-store/3`; the store is one lineage of revisions under an authority record
  (R192, R203).
- `store_heads` and `head_roots` become `store_revisions` and `revision_roots`, keyed by (generation, sequence),
  with `parent_revision`, `parent_tree`, `origin_revision`, `cause`, `writer_term`, `publication_id`, `writer`,
  `actor`, `principal`, `request_id` (R192).
- `store_head` names its revision by `(generation, sequence, vault_tree)` with composite deferred keys, and its
  generation is the authority's; term and state moved to `store_authority` (R203; fixes Astra C3, M8).
- `store_path_terms` is keyed by (generation, path) (R204; fixes Astra M1).
- `store_receipts` is keyed by (store, generation, principal, request id) with `request_hash`; step attempts have their
  own rows (R208; fixes Astra M9).
- `store_pins` names its revision and blocks its deletion; `reason` gains `projection`; `store_snapshots` names its
  revision by composite key (R196; fixes Astra M5).
- `entries` gains `chunk_sha256`, `parent_kind` and the prefix-closure foreign key; `location` references
  `store_locations` (R193, R203; fixes Astra M8).
- Every length limit counts bytes (`octet_length`), and SQLite needs 3.43.0 (R203; fixes Astra M14).
- `notes` gains `text_state` `not-read`, `header_state` `not-decoded`, `decode_state` and `row_digest`, with a
  three-way `CHECK`; `id`, `type`, `prop` and link paths gain byte limits (R205, R203; fixes Astra M7, M14).
- `store_index` names its revision by (generation, sequence) and records `interpretation_digest` and
  `vault_timezone` (R205).
- `links` gains `prop` and `item_pos` for header occurrences (R202).
- `location_expected` follows the profile; `live_manifests` covers host trees, roots, pins and packages (R193,
  R196).

**New**
- Tables `store_identity`, `store_locations`, `store_profile`, `store_generations`, `store_authority`, `blobs`,
  `blob_chunks`, `store_changes`, `store_reservations`, `store_refs`, `store_collection_runs`, `store_collection`,
  `store_receipt_steps`, `store_inbox`, `store_packages`; view `live_manifests` (R192, R193, R195, R196, R202, R203,
  R208, R212).
- `manifests.data_blob` (a chunked manifest) (R193).
- The seven `pkf_v1_*` views (R202).
- The procedures of §4, including T1–T9 with the outcome slot, generation start and quiescent collection (R197,
  R203, R204, R196).
- Schema verification with `schema-mismatch` and the collation probe with `collation-not-c` (R203).
- The limits table of §6 with cited platform values (R193, R203).
- §5.4: dataset rows have no public view in 0.18; open for 0.19 (R160).

**Removed**
- `store_meta` rows `codec` and `resolver` (they are in `store_index`) (R205).
- The publication `UPDATE store_head … WHERE term <= :term AND state = 'active'` (R197, R203).
- `store_heads.receipt`, `previous`, `from` and `moved_to` (R192).

## Appendix S. `pkf-store/3` (normative)

### S.1 How to execute it

Execute the SQL of S.2 statement by statement (each ends with `;` at the end of a line). It uses only portable types
(`TEXT`, `INTEGER`, `BIGINT`, `DOUBLE PRECISION`, and a byte type), `CHECK` constraints, primary, unique and foreign
keys (some deferred), secondary indexes, plain views and one recursive view: no JSON functions, no generated columns,
no triggers.

**The byte type.** SQLite and PostgreSQL share no name for a byte string. The text spells it `BYTEA`:
- **PostgreSQL** runs the text exactly as written.
- **SQLite** runs it with every occurrence of the word `BYTEA` replaced by `BLOB` (the column types of
  `contents.data`, `blob_chunks.data` and `manifests.data`, and the casts in their `CHECK`s). This substitution is the
  only difference between the engines, and schema verification on SQLite expects `BLOB` (§3.3).

On PostgreSQL, create the database with the `C` collation and set the schema with `search_path`; on SQLite (3.43.0 or
later), enable WAL and `PRAGMA foreign_keys = ON` on every connection that writes (§6). It was executed on SQLite
3.53.1 and PostgreSQL 17.11 (§7).

### S.2 The schema

```sql
-- PKF 0.18 Store-SQL, Appendix S: the pkf-store/3 schema.
-- Portable SQL for SQLite 3.43 or later and PostgreSQL 17. One schema instance holds one vault.
-- Every statement ends with ';' at the end of a line.
-- Bytes are spelled BYTEA. PostgreSQL runs this text as written. SQLite runs it with every
-- occurrence of the word BYTEA replaced by BLOB (S.1).
-- PostgreSQL: create the database with the C collation (LOCALE 'C', TEMPLATE template0).

-- Part 1. Identity, profile and authority ---------------------------------------------------

CREATE TABLE store_identity (
  one_row     INTEGER NOT NULL PRIMARY KEY CHECK (one_row = 1),
  store_id    TEXT    NOT NULL UNIQUE CHECK (length(store_id) = 23 AND substr(store_id, 1, 3) = 'st_'),
  created_at  TEXT    NOT NULL
);

CREATE TABLE store_meta (
  name  TEXT NOT NULL PRIMARY KEY,
  val   TEXT NOT NULL
);

CREATE TABLE store_locations (
  location  TEXT NOT NULL PRIMARY KEY CHECK (location IN ('db', 'chunked', 'bucket', 'folder'))
);

CREATE TABLE store_profile (
  one_row          INTEGER NOT NULL PRIMARY KEY CHECK (one_row = 1),
  profile          TEXT    NOT NULL CHECK (profile IN ('folder', 'sqlite-directory', 'sqlite-snapshot', 'postgres-object', 'edge-object')),
  placement        TEXT    NOT NULL CHECK (placement = 'pkf-place/1'),
  max_content_row  BIGINT  NOT NULL,
  object_location  TEXT    NOT NULL REFERENCES store_locations (location),
  CHECK ((profile = 'folder' AND max_content_row = 0 AND object_location = 'folder')
      OR (profile IN ('sqlite-directory', 'postgres-object') AND max_content_row = 8388608 AND object_location = 'bucket')
      OR (profile = 'sqlite-snapshot' AND max_content_row = 8388608 AND object_location = 'chunked')
      OR (profile = 'edge-object' AND max_content_row = 0 AND object_location = 'bucket'))
);

CREATE TABLE store_generations (
  generation         BIGINT NOT NULL PRIMARY KEY CHECK (generation >= 1),
  reason             TEXT   NOT NULL CHECK (reason IN ('create', 'transfer', 'restore', 'point-in-time-restore')),
  parent_generation  BIGINT,
  parent_sequence    BIGINT,
  transfer_id        TEXT   CHECK (transfer_id IS NULL OR (length(transfer_id) = 34 AND substr(transfer_id, 1, 2) = 't-')),
  claimed_at         TEXT   NOT NULL,
  CHECK ((parent_generation IS NULL) = (parent_sequence IS NULL)),
  CHECK (parent_generation IS NULL OR parent_generation < generation),
  CHECK ((reason IN ('restore', 'point-in-time-restore')) = (parent_generation IS NOT NULL))
);

CREATE TABLE store_authority (
  one_row                 INTEGER NOT NULL PRIMARY KEY CHECK (one_row = 1),
  store_id                TEXT    NOT NULL REFERENCES store_identity (store_id),
  generation              BIGINT  NOT NULL CHECK (generation >= 1) REFERENCES store_generations (generation) DEFERRABLE INITIALLY DEFERRED,
  term                    BIGINT  NOT NULL CHECK (term >= 1),
  state                   TEXT    NOT NULL CHECK (state IN ('staged', 'verified', 'active', 'draining', 'frozen', 'moved', 'cancelled')),
  transfer_id             TEXT    CHECK (transfer_id IS NULL OR (length(transfer_id) = 34 AND substr(transfer_id, 1, 2) = 't-')),
  transfer_role           TEXT    CHECK (transfer_role IS NULL OR transfer_role IN ('source', 'destination')),
  source_revision         TEXT    CHECK (source_revision IS NULL OR substr(source_revision, 1, 4) = 'rev:'),
  verified_digest         TEXT    CHECK (verified_digest IS NULL OR (length(verified_digest) = 64 AND verified_digest = lower(verified_digest))),
  transfer_outcome        TEXT    CHECK (transfer_outcome IS NULL OR transfer_outcome IN ('active', 'abandoned')),
  destination_store_id    TEXT,
  destination_generation  BIGINT  CHECK (destination_generation IS NULL OR destination_generation >= 1),
  moved_to                TEXT,
  cancel_evidence         TEXT,
  changed_at              TEXT    NOT NULL,
  UNIQUE (one_row, generation),
  CHECK ((transfer_id IS NULL) = (transfer_role IS NULL)),
  CHECK (state = 'active' OR transfer_id IS NOT NULL),
  CHECK (state NOT IN ('draining', 'frozen', 'moved', 'cancelled') OR transfer_role = 'source'),
  CHECK (state NOT IN ('staged', 'verified') OR transfer_role = 'destination'),
  CHECK (state <> 'active' OR transfer_role IS NULL OR (transfer_role = 'destination' AND transfer_outcome = 'active')),
  CHECK (state NOT IN ('staged', 'verified', 'frozen', 'moved', 'cancelled') OR source_revision IS NOT NULL),
  CHECK (state <> 'verified' OR verified_digest IS NOT NULL),
  CHECK (transfer_outcome IS NULL OR transfer_role = 'destination'),
  CHECK (transfer_outcome IS NULL OR transfer_outcome = 'abandoned' OR state = 'active'),
  CHECK (state <> 'moved' OR (destination_store_id IS NOT NULL AND destination_generation IS NOT NULL)),
  CHECK (state <> 'cancelled' OR cancel_evidence IS NOT NULL)
);

-- Part 2. Bytes and manifests --------------------------------------------------------------

CREATE TABLE contents (
  sha256      TEXT   NOT NULL PRIMARY KEY CHECK (length(sha256) = 64 AND sha256 = lower(sha256)),
  size        BIGINT NOT NULL CHECK (size >= 0 AND size <= 8388608),
  data        BYTEA  NOT NULL CHECK (CAST(data AS BYTEA) = data),
  touched_at  TEXT   NOT NULL,
  CHECK (length(data) = size)
);

CREATE TABLE blobs (
  sha256       TEXT   NOT NULL PRIMARY KEY CHECK (length(sha256) = 64 AND sha256 = lower(sha256)),
  size         BIGINT NOT NULL CHECK (size >= 0),
  chunk_size   BIGINT NOT NULL CHECK (chunk_size >= 1 AND chunk_size <= 1048576),
  chunk_count  BIGINT NOT NULL CHECK (chunk_count >= 0),
  touched_at   TEXT   NOT NULL,
  CHECK (chunk_count = (size + chunk_size - 1) / chunk_size)
);

CREATE TABLE blob_chunks (
  sha256    TEXT   NOT NULL REFERENCES blobs (sha256) ON DELETE CASCADE,
  chunk_no  BIGINT NOT NULL CHECK (chunk_no >= 0),
  data      BYTEA  NOT NULL CHECK (CAST(data AS BYTEA) = data),
  PRIMARY KEY (sha256, chunk_no),
  CHECK (length(data) >= 1 AND length(data) <= 1048576)
);

CREATE TABLE manifests (
  tree            TEXT    NOT NULL PRIMARY KEY CHECK (length(tree) = 64 AND tree = lower(tree)),
  base            TEXT    REFERENCES manifests (tree),
  depth           INTEGER NOT NULL CHECK (depth >= 0 AND depth <= 32),
  data            BYTEA   CHECK (data IS NULL OR CAST(data AS BYTEA) = data),
  data_blob       TEXT    REFERENCES blobs (sha256),
  manifest_bytes  BIGINT  NOT NULL CHECK (manifest_bytes >= 11),
  entry_count     BIGINT  NOT NULL CHECK (entry_count >= 0),
  file_bytes      BIGINT  NOT NULL CHECK (file_bytes >= 0),
  CHECK ((base IS NULL AND depth = 0) OR (base IS NOT NULL AND depth >= 1)),
  CHECK ((data IS NOT NULL AND data_blob IS NULL) OR (data IS NULL AND data_blob IS NOT NULL))
);

-- Part 3. Revisions and the head -----------------------------------------------------------

CREATE TABLE store_revisions (
  generation       BIGINT NOT NULL CHECK (generation >= 1) REFERENCES store_generations (generation),
  sequence         BIGINT NOT NULL CHECK (sequence >= 1),
  vault_tree       TEXT   NOT NULL REFERENCES manifests (tree) DEFERRABLE INITIALLY DEFERRED,
  host_tree        TEXT   REFERENCES manifests (tree) DEFERRABLE INITIALLY DEFERRED,
  parent_revision  TEXT   CHECK (parent_revision IS NULL OR substr(parent_revision, 1, 4) = 'rev:'),
  parent_tree      TEXT   CHECK (parent_tree IS NULL OR (length(parent_tree) = 64 AND parent_tree = lower(parent_tree))),
  origin_revision  TEXT   CHECK (origin_revision IS NULL OR substr(origin_revision, 1, 4) = 'rev:'),
  cause            TEXT   NOT NULL CHECK (cause IN ('create', 'publish', 'generation-start', 'transfer-activation')),
  writer_term      BIGINT NOT NULL CHECK (writer_term >= 1),
  publication_id   TEXT   NOT NULL UNIQUE CHECK (length(publication_id) = 23 AND substr(publication_id, 1, 3) = 'pb_'),
  published_at     TEXT   NOT NULL,
  writer           TEXT   NOT NULL,
  actor            TEXT,
  principal        TEXT,
  request_id       TEXT,
  record           TEXT   NOT NULL,
  PRIMARY KEY (generation, sequence),
  UNIQUE (generation, sequence, vault_tree),
  CHECK ((principal IS NULL AND request_id IS NULL) OR (principal IS NOT NULL AND request_id IS NOT NULL)),
  CHECK ((parent_revision IS NULL) = (parent_tree IS NULL)),
  CHECK (cause NOT IN ('publish', 'generation-start') OR parent_revision IS NOT NULL),
  CHECK (cause <> 'transfer-activation' OR origin_revision IS NOT NULL)
);

CREATE TABLE revision_roots (
  generation  BIGINT NOT NULL,
  sequence    BIGINT NOT NULL,
  root_name   TEXT   NOT NULL,
  tree        TEXT   NOT NULL REFERENCES manifests (tree) DEFERRABLE INITIALLY DEFERRED,
  PRIMARY KEY (generation, sequence, root_name),
  FOREIGN KEY (generation, sequence) REFERENCES store_revisions (generation, sequence) ON DELETE CASCADE
);

CREATE TABLE store_head (
  one_row     INTEGER NOT NULL PRIMARY KEY CHECK (one_row = 1),
  generation  BIGINT  NOT NULL,
  sequence    BIGINT  NOT NULL CHECK (sequence >= 1),
  vault_tree  TEXT    NOT NULL,
  updated_at  TEXT    NOT NULL,
  FOREIGN KEY (generation, sequence, vault_tree) REFERENCES store_revisions (generation, sequence, vault_tree) DEFERRABLE INITIALLY DEFERRED,
  FOREIGN KEY (one_row, generation) REFERENCES store_authority (one_row, generation) DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE store_changes (
  generation      BIGINT NOT NULL,
  sequence        BIGINT NOT NULL,
  kind            TEXT   NOT NULL CHECK (kind IN ('publication', 'generation-start', 'retire')),
  publication_id  TEXT   UNIQUE,
  envelope        TEXT   NOT NULL,
  created_at      TEXT   NOT NULL,
  PRIMARY KEY (generation, sequence, kind),
  CHECK ((kind = 'retire') = (publication_id IS NULL)),
  FOREIGN KEY (generation, sequence) REFERENCES store_revisions (generation, sequence) ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED
);

-- Part 4. Coordination ---------------------------------------------------------------------

CREATE TABLE store_path_terms (
  generation  BIGINT NOT NULL CHECK (generation >= 1),
  path        TEXT   NOT NULL CHECK (octet_length(path) >= 1 AND octet_length(path) <= 1023),
  term        BIGINT NOT NULL CHECK (term >= 1),
  state       TEXT   NOT NULL CHECK (state IN ('session', 'released')),
  holder      TEXT,
  changed_at  TEXT   NOT NULL,
  PRIMARY KEY (generation, path),
  CHECK ((state = 'session' AND holder IS NOT NULL) OR (state = 'released' AND holder IS NULL))
);

CREATE TABLE store_pins (
  pin_id      TEXT   NOT NULL,
  tree        TEXT   NOT NULL REFERENCES manifests (tree),
  generation  BIGINT,
  sequence    BIGINT,
  reason      TEXT NOT NULL CHECK (reason IN ('transfer', 'backup', 'export', 'history', 'person', 'retention', 'snapshot', 'projection')),
  until_at    TEXT,
  pin_by      TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  PRIMARY KEY (pin_id, tree),
  CHECK ((generation IS NULL) = (sequence IS NULL)),
  FOREIGN KEY (generation, sequence) REFERENCES store_revisions (generation, sequence)
);

CREATE TABLE store_reservations (
  reservation_id  TEXT   NOT NULL PRIMARY KEY,
  publication_id  TEXT   NOT NULL,
  location        TEXT   NOT NULL REFERENCES store_locations (location),
  sha256          TEXT   NOT NULL CHECK (length(sha256) = 64 AND sha256 = lower(sha256)),
  size            BIGINT NOT NULL CHECK (size >= 0),
  state           TEXT   NOT NULL CHECK (state IN ('reserved', 'staged', 'verified')),
  expires_at      TEXT   NOT NULL,
  created_at      TEXT   NOT NULL
);

CREATE INDEX store_reservations_sha256 ON store_reservations (sha256);

CREATE TABLE store_refs (
  ref_id      TEXT NOT NULL,
  holder      TEXT NOT NULL CHECK (holder IN ('live-document', 'feature-log', 'recovery', 'history', 'export', 'module', 'other')),
  location    TEXT NOT NULL REFERENCES store_locations (location),
  sha256      TEXT NOT NULL CHECK (length(sha256) = 64 AND sha256 = lower(sha256)),
  until_at    TEXT,
  created_at  TEXT NOT NULL,
  PRIMARY KEY (ref_id, location, sha256)
);

CREATE INDEX store_refs_sha256 ON store_refs (sha256);

CREATE TABLE store_collection_runs (
  run_id       TEXT   NOT NULL PRIMARY KEY,
  generation   BIGINT NOT NULL CHECK (generation >= 1),
  term         BIGINT NOT NULL CHECK (term >= 1),
  state        TEXT   NOT NULL CHECK (state IN ('running', 'completed', 'abandoned')),
  deadline_at  TEXT   NOT NULL,
  started_at   TEXT   NOT NULL,
  finished_at  TEXT,
  CHECK ((state = 'running') = (finished_at IS NULL))
);

CREATE TABLE store_collection (
  location    TEXT NOT NULL REFERENCES store_locations (location),
  sha256      TEXT NOT NULL CHECK (length(sha256) = 64 AND sha256 = lower(sha256)),
  run_id      TEXT NOT NULL REFERENCES store_collection_runs (run_id),
  state       TEXT NOT NULL CHECK (state IN ('eligible', 'reserved', 'rechecked', 'deleted', 'completed')),
  version     TEXT,
  changed_at  TEXT NOT NULL,
  PRIMARY KEY (location, sha256)
);

CREATE TABLE store_receipts (
  store_id        TEXT NOT NULL REFERENCES store_identity (store_id),
  generation      BIGINT NOT NULL CHECK (generation >= 1),
  principal       TEXT NOT NULL CHECK (length(principal) >= 1),
  request_id      TEXT NOT NULL CHECK (length(request_id) >= 1),
  request_hash    TEXT NOT NULL CHECK (length(request_hash) = 64 AND request_hash = lower(request_hash)),
  outcome         TEXT NOT NULL CHECK (outcome IN ('applied', 'proposed', 'held', 'contested', 'refused', 'partial', 'unknown')),
  publication_id  TEXT,
  receipt         TEXT NOT NULL,
  at              TEXT NOT NULL,
  PRIMARY KEY (store_id, generation, principal, request_id)
);

CREATE TABLE store_receipt_steps (
  store_id        TEXT   NOT NULL,
  generation      BIGINT NOT NULL,
  principal       TEXT   NOT NULL,
  request_id      TEXT   NOT NULL,
  step_id         TEXT   NOT NULL,
  attempt_id      TEXT   NOT NULL,
  term            BIGINT NOT NULL CHECK (term >= 1),
  outcome         TEXT   NOT NULL CHECK (outcome IN ('applied', 'proposed', 'held', 'contested', 'refused', 'unknown')),
  publication_id  TEXT,
  at              TEXT   NOT NULL,
  PRIMARY KEY (store_id, generation, principal, request_id, step_id, attempt_id),
  FOREIGN KEY (store_id, generation, principal, request_id) REFERENCES store_receipts (store_id, generation, principal, request_id) ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE store_inbox (
  store_id      TEXT NOT NULL REFERENCES store_identity (store_id),
  generation    BIGINT NOT NULL CHECK (generation >= 1),
  principal     TEXT NOT NULL CHECK (length(principal) >= 1),
  request_id    TEXT NOT NULL CHECK (length(request_id) >= 1),
  request       TEXT NOT NULL,
  request_hash  TEXT NOT NULL CHECK (length(request_hash) = 64 AND request_hash = lower(request_hash)),
  state         TEXT NOT NULL CHECK (state IN ('submitted', 'taken', 'answered')),
  submitted_at  TEXT NOT NULL,
  PRIMARY KEY (store_id, generation, principal, request_id)
);

CREATE TABLE store_snapshots (
  generation     BIGINT NOT NULL CHECK (generation >= 1),
  sequence       BIGINT NOT NULL CHECK (sequence >= 1),
  vault_tree     TEXT   NOT NULL,
  published_at   TEXT   NOT NULL,
  registered_at  TEXT   NOT NULL,
  PRIMARY KEY (generation, sequence),
  FOREIGN KEY (generation, sequence, vault_tree) REFERENCES store_revisions (generation, sequence, vault_tree)
);

CREATE TABLE store_packages (
  generation  BIGINT NOT NULL,
  sequence    BIGINT NOT NULL,
  name        TEXT   NOT NULL CHECK (name IN ('history', 'drafts', 'unresolved')),
  tree        TEXT   NOT NULL REFERENCES manifests (tree),
  created_at  TEXT   NOT NULL,
  PRIMARY KEY (generation, sequence, name),
  FOREIGN KEY (generation, sequence) REFERENCES store_revisions (generation, sequence)
);

-- Part 5. The current inventory -------------------------------------------------------------

CREATE TABLE entries (
  path          TEXT   NOT NULL PRIMARY KEY CHECK (octet_length(path) >= 1 AND octet_length(path) <= 1023),
  kind          TEXT   NOT NULL CHECK (kind IN ('d', 'f', 'x')),
  size          BIGINT,
  sha256        TEXT,
  location      TEXT   REFERENCES store_locations (location),
  db_sha256     TEXT   REFERENCES contents (sha256) DEFERRABLE INITIALLY DEFERRED,
  chunk_sha256  TEXT   REFERENCES blobs (sha256) DEFERRABLE INITIALLY DEFERRED,
  parent        TEXT,
  parent_kind   TEXT,
  name          TEXT   NOT NULL CHECK (octet_length(name) >= 1 AND octet_length(name) <= 255 AND name <> '.' AND name <> '..' AND replace(name, '/', '') = name),
  path_key      TEXT,
  role          TEXT   CHECK (role IS NULL OR role IN ('dir', 'note', 'asset', 'config', 'ignored')),
  UNIQUE (path, kind),
  FOREIGN KEY (parent, parent_kind) REFERENCES entries (path, kind) DEFERRABLE INITIALLY DEFERRED,
  CHECK ((parent IS NULL AND parent_kind IS NULL AND path = name)
      OR (parent IS NOT NULL AND parent_kind = 'd' AND path = parent || '/' || name)),
  CHECK ((kind = 'd' AND size IS NULL AND sha256 IS NULL AND location IS NULL AND db_sha256 IS NULL
          AND chunk_sha256 IS NULL AND (role IS NULL OR role = 'dir'))
      OR (kind IN ('f', 'x') AND size IS NOT NULL AND size >= 0 AND sha256 IS NOT NULL AND length(sha256) = 64
          AND sha256 = lower(sha256) AND location IS NOT NULL AND (role IS NULL OR role <> 'dir'))),
  CHECK (kind = 'd' OR ((location = 'db') = (db_sha256 IS NOT NULL) AND (location = 'chunked') = (chunk_sha256 IS NOT NULL))),
  CHECK (db_sha256 IS NULL OR db_sha256 = sha256),
  CHECK (chunk_sha256 IS NULL OR chunk_sha256 = sha256),
  CHECK (location IS NULL OR location <> 'db' OR size <= 8388608)
);

CREATE INDEX entries_sha256 ON entries (sha256);
CREATE INDEX entries_parent ON entries (parent);

-- Part 6. The decoded index: rebuildable from the bytes -------------------------------------

CREATE TABLE store_index (
  one_row                INTEGER NOT NULL PRIMARY KEY CHECK (one_row = 1),
  generation             BIGINT  NOT NULL CHECK (generation >= 1),
  sequence               BIGINT  NOT NULL CHECK (sequence >= 1),
  vault_tree             TEXT    NOT NULL CHECK (length(vault_tree) = 64 AND vault_tree = lower(vault_tree)),
  codec                  TEXT    NOT NULL,
  resolver               TEXT    NOT NULL,
  interpretation_digest  TEXT    NOT NULL CHECK (length(interpretation_digest) = 64),
  vault_timezone         TEXT    CHECK (vault_timezone IS NULL OR (octet_length(vault_timezone) >= 1 AND octet_length(vault_timezone) <= 255)),
  indexed_at             TEXT    NOT NULL
);

CREATE TABLE notes (
  path          TEXT   NOT NULL PRIMARY KEY REFERENCES entries (path) ON DELETE CASCADE,
  title         TEXT   NOT NULL,
  id            TEXT   CHECK (id IS NULL OR octet_length(id) <= 255),
  type          TEXT   CHECK (type IS NULL OR octet_length(type) <= 1024),
  text_state    TEXT   NOT NULL CHECK (text_state IN ('utf8', 'invalid-utf8', 'contains-nul', 'not-read')),
  header_state  TEXT   NOT NULL CHECK (header_state IN ('none', 'readable', 'unreadable', 'disputed', 'undecodable', 'not-decoded')),
  decode_state  TEXT   NOT NULL CHECK (decode_state IN ('complete', 'partial', 'not-decoded')),
  header_json   TEXT,
  body          TEXT,
  header_start  BIGINT,
  header_end    BIGINT,
  body_start    BIGINT,
  content_hash  TEXT   CHECK (content_hash IS NULL OR length(content_hash) = 64),
  raw_hash      TEXT   NOT NULL CHECK (length(raw_hash) = 64),
  revision      TEXT   CHECK (revision IS NULL OR length(revision) = 64),
  row_digest    TEXT   NOT NULL CHECK (length(row_digest) = 64),
  CHECK ((text_state = 'utf8' AND header_state IN ('none', 'readable', 'unreadable', 'disputed')
          AND decode_state IN ('complete', 'partial') AND body_start IS NOT NULL
          AND (body IS NOT NULL OR decode_state = 'partial') AND content_hash IS NOT NULL AND revision IS NOT NULL)
      OR (text_state IN ('invalid-utf8', 'contains-nul') AND header_state = 'undecodable' AND decode_state = 'complete'
          AND header_json IS NULL AND body IS NULL AND content_hash IS NOT NULL AND revision IS NOT NULL)
      OR (text_state = 'not-read' AND header_state = 'not-decoded' AND decode_state = 'not-decoded'
          AND header_json IS NULL AND body IS NULL AND content_hash IS NULL AND revision IS NULL)),
  CHECK (header_json IS NULL OR header_state IN ('readable', 'disputed'))
);

CREATE INDEX notes_id ON notes (id);
CREATE INDEX notes_type ON notes (type);
CREATE INDEX notes_content_hash ON notes (content_hash);

CREATE TABLE note_props (
  path       TEXT    NOT NULL REFERENCES notes (path) ON DELETE CASCADE,
  prop       TEXT    NOT NULL CHECK (octet_length(prop) <= 1024),
  prop_pos   INTEGER NOT NULL CHECK (prop_pos >= 0),
  kind       TEXT    NOT NULL CHECK (kind IN ('null', 'bool', 'number', 'text', 'list', 'unsupported')),
  v_text     TEXT,
  v_bool     INTEGER CHECK (v_bool IS NULL OR v_bool IN (0, 1)),
  v_exact    TEXT,
  v_num      DOUBLE PRECISION,
  v_num_key  TEXT    CHECK (v_num_key IS NULL OR length(v_num_key) = 51),
  items      INTEGER CHECK (items IS NULL OR items >= 0),
  PRIMARY KEY (path, prop),
  CHECK ((kind = 'list') = (items IS NOT NULL))
);

CREATE INDEX note_props_prop ON note_props (prop, kind);

CREATE TABLE note_items (
  path       TEXT    NOT NULL,
  prop       TEXT    NOT NULL,
  item_pos   INTEGER NOT NULL CHECK (item_pos >= 0),
  kind       TEXT    NOT NULL CHECK (kind IN ('null', 'bool', 'number', 'text', 'unsupported')),
  v_text     TEXT,
  v_bool     INTEGER CHECK (v_bool IS NULL OR v_bool IN (0, 1)),
  v_exact    TEXT,
  v_num      DOUBLE PRECISION,
  v_num_key  TEXT    CHECK (v_num_key IS NULL OR length(v_num_key) = 51),
  PRIMARY KEY (path, prop, item_pos),
  FOREIGN KEY (path, prop) REFERENCES note_props (path, prop) ON DELETE CASCADE
);

CREATE INDEX note_items_prop ON note_items (prop, kind);

CREATE TABLE diagnostics (
  path      TEXT    NOT NULL REFERENCES entries (path) ON DELETE CASCADE,
  diag_pos  INTEGER NOT NULL CHECK (diag_pos >= 0),
  code      TEXT    NOT NULL CHECK (octet_length(code) <= 255),
  line_no   INTEGER CHECK (line_no IS NULL OR line_no >= 1),
  detail    TEXT    NOT NULL DEFAULT '',
  PRIMARY KEY (path, diag_pos)
);

CREATE INDEX diagnostics_code ON diagnostics (code);

CREATE TABLE links (
  source           TEXT    NOT NULL REFERENCES notes (path) ON DELETE CASCADE,
  occ              INTEGER NOT NULL CHECK (occ >= 0),
  form             TEXT    NOT NULL CHECK (form IN ('header', 'wikilink', 'embed', 'link', 'image')),
  prop             TEXT    CHECK (prop IS NULL OR octet_length(prop) <= 1024),
  item_pos         INTEGER CHECK (item_pos IS NULL OR item_pos >= 0),
  link_text        TEXT    NOT NULL,
  link_path        TEXT    NOT NULL,
  fragment         TEXT,
  nav_status       TEXT    NOT NULL CHECK (nav_status IN ('resolved', 'unresolved', 'host-dependent', 'external')),
  nav_path         TEXT    CHECK (nav_path IS NULL OR octet_length(nav_path) <= 1023),
  target_status    TEXT    NOT NULL CHECK (target_status IN ('resolved', 'ambiguous', 'missing', 'external')),
  target_path      TEXT    CHECK (target_path IS NULL OR octet_length(target_path) <= 1023),
  target_id        TEXT    CHECK (target_id IS NULL OR octet_length(target_id) <= 255),
  target_reason    TEXT,
  fragment_status  TEXT    NOT NULL CHECK (fragment_status IN ('none', 'ok', 'broken-heading', 'broken-anchor', 'ambiguous-heading', 'not-checked')),
  warnings         TEXT    NOT NULL DEFAULT '',
  PRIMARY KEY (source, occ),
  CHECK ((form = 'header') = (prop IS NOT NULL)),
  CHECK (item_pos IS NULL OR prop IS NOT NULL)
);

CREATE INDEX links_target_path ON links (target_path);
CREATE INDEX links_nav_path ON links (nav_path);
CREATE INDEX links_target_id ON links (target_id);

CREATE TABLE link_candidates (
  source    TEXT    NOT NULL,
  occ       INTEGER NOT NULL,
  fn        TEXT    NOT NULL CHECK (fn IN ('navigate', 'target')),
  cand_pos  INTEGER NOT NULL CHECK (cand_pos >= 0),
  path      TEXT    NOT NULL,
  PRIMARY KEY (source, occ, fn, cand_pos),
  FOREIGN KEY (source, occ) REFERENCES links (source, occ) ON DELETE CASCADE
);

-- Part 7. Maintenance views -----------------------------------------------------------------

CREATE VIEW ids_contested AS
  SELECT id, COUNT(*) AS copies FROM notes WHERE id IS NOT NULL GROUP BY id HAVING COUNT(*) > 1;

CREATE VIEW path_collisions AS
  SELECT path_key, COUNT(*) AS copies FROM entries WHERE path_key IS NOT NULL GROUP BY path_key HAVING COUNT(*) > 1;

CREATE VIEW objects_referenced AS
  SELECT DISTINCT sha256 FROM entries WHERE location = 'bucket';

CREATE VIEW contents_missing AS
  SELECT e.path, e.sha256 FROM entries e
   WHERE e.location = 'db' AND NOT EXISTS (SELECT 1 FROM contents c WHERE c.sha256 = e.sha256);

CREATE VIEW location_expected AS
  SELECT e.path, e.location,
         CASE WHEN p.profile = 'folder' THEN 'folder'
              WHEN e.size <= 8388608
                AND (substr(e.name, length(e.name) - 2) = '.md'
                  OR substr(e.name, length(e.name) - 4) = '.base'
                  OR substr(e.path, 1, 10) = 'plainkeep/')
              THEN CASE WHEN p.max_content_row > 0 AND e.size <= p.max_content_row THEN 'db' ELSE 'chunked' END
              ELSE p.object_location END AS expected
    FROM entries e CROSS JOIN store_profile p WHERE e.kind <> 'd';

CREATE VIEW decode_pending AS
  SELECT e.path AS path, 'undecoded' AS reason FROM entries e
   WHERE e.role IS NULL OR e.path_key IS NULL
  UNION ALL
  SELECT e.path, 'stale' FROM entries e JOIN notes n ON n.path = e.path
   WHERE n.raw_hash <> e.sha256
  UNION ALL
  SELECT e.path, 'missing' FROM entries e
   WHERE e.role IN ('note', 'config') AND NOT EXISTS (SELECT 1 FROM notes n WHERE n.path = e.path)
  UNION ALL
  SELECT n.path, 'orphan' FROM notes n
   WHERE NOT EXISTS (SELECT 1 FROM entries e WHERE e.path = n.path AND e.role IN ('note', 'config'));

CREATE VIEW live_manifests AS
  WITH RECURSIVE named (tree) AS (
    SELECT vault_tree FROM store_revisions
    UNION SELECT host_tree FROM store_revisions WHERE host_tree IS NOT NULL
    UNION SELECT tree FROM revision_roots
    UNION SELECT tree FROM store_pins
    UNION SELECT tree FROM store_packages
  ), chain (tree) AS (
    SELECT tree FROM named
    UNION SELECT m.base FROM manifests m JOIN chain c ON m.tree = c.tree WHERE m.base IS NOT NULL
  )
  SELECT tree FROM chain;

-- Part 8. Public read views, version 1 (pkf_v1_*) --------------------------------------------

CREATE VIEW pkf_v1_state AS
  SELECT i.store_id AS store_id,
         h.generation AS generation,
         h.sequence AS sequence,
         'rev:' || i.store_id || '/' || CAST(h.generation AS TEXT) || '/' || CAST(h.sequence AS TEXT) AS revision,
         h.vault_tree AS vault_tree,
         r.host_tree AS host_tree,
         r.writer_term AS writer_term,
         r.publication_id AS publication_id,
         r.published_at AS published_at,
         a.state AS authority_state,
         p.profile AS profile,
         p.placement AS placement,
         x.generation AS index_generation,
         x.sequence AS index_sequence,
         CASE WHEN x.one_row IS NULL THEN NULL
              ELSE 'rev:' || i.store_id || '/' || CAST(x.generation AS TEXT) || '/' || CAST(x.sequence AS TEXT) END AS index_revision,
         x.vault_tree AS index_tree,
         x.codec AS codec,
         x.resolver AS resolver,
         x.interpretation_digest AS interpretation_digest,
         x.vault_timezone AS vault_timezone,
         x.indexed_at AS indexed_at,
         CASE WHEN x.one_row IS NULL THEN 'unindexed'
              WHEN x.generation = h.generation AND x.sequence = h.sequence THEN 'current'
              ELSE 'stale' END AS freshness,
         (SELECT COUNT(*) FROM decode_pending) AS pending_paths
    FROM store_identity i
    CROSS JOIN store_head h
    JOIN store_revisions r ON r.generation = h.generation AND r.sequence = h.sequence
    CROSS JOIN store_authority a
    CROSS JOIN store_profile p
    LEFT JOIN store_index x ON x.one_row = 1;

CREATE VIEW pkf_v1_files AS
  SELECT e.path AS path, e.kind AS kind, e.size AS size, e.sha256 AS raw_hash, e.location AS location,
         e.parent AS parent, e.name AS name, e.role AS role, e.path_key AS path_key,
         CASE WHEN e.kind = 'd' THEN 'not-applicable'
              WHEN e.role IS NULL OR e.path_key IS NULL THEN 'undecoded'
              WHEN n.path IS NOT NULL AND n.raw_hash <> e.sha256 THEN 'stale'
              WHEN n.path IS NOT NULL THEN n.decode_state
              WHEN e.role IN ('note', 'config') THEN 'missing'
              ELSE 'not-applicable' END AS decode_status,
         CASE WHEN (e.kind <> 'd' AND (e.role IS NULL OR e.path_key IS NULL))
                OR (n.path IS NOT NULL AND n.raw_hash <> e.sha256)
                OR (n.path IS NULL AND e.role IN ('note', 'config')) THEN 'stale-path'
              WHEN NOT EXISTS (SELECT 1 FROM store_head h JOIN store_index x
                                 ON x.generation = h.generation AND x.sequence = h.sequence) THEN 'stale-index'
              ELSE 'current' END AS freshness
    FROM entries e LEFT JOIN notes n ON n.path = e.path;

CREATE VIEW pkf_v1_notes AS
  SELECT n.path AS path, n.title AS title, n.id AS id, n.type AS type, n.text_state AS text_state,
         n.header_state AS header_state, n.decode_state AS decode_state, n.header_json AS header_json,
         n.body AS body, n.header_start AS header_start, n.header_end AS header_end, n.body_start AS body_start,
         n.content_hash AS content_hash, n.revision AS note_revision, n.raw_hash AS raw_hash,
         CASE WHEN e.path IS NULL OR e.sha256 <> n.raw_hash OR e.role NOT IN ('note', 'config') THEN 'stale-path'
              WHEN NOT EXISTS (SELECT 1 FROM store_head h JOIN store_index x
                                 ON x.generation = h.generation AND x.sequence = h.sequence) THEN 'stale-index'
              ELSE 'current' END AS freshness
    FROM notes n LEFT JOIN entries e ON e.path = n.path;

CREATE VIEW pkf_v1_properties AS
  SELECT p.path AS path, p.prop AS prop, p.prop_pos AS prop_pos, p.kind AS kind,
         CASE WHEN p.kind = 'null' THEN 'null'
              WHEN p.kind = 'unsupported' THEN 'unsupported'
              WHEN p.kind = 'list' AND p.items = 0 THEN 'empty'
              WHEN p.kind = 'text' AND p.v_text = '' THEN 'empty'
              ELSE 'value' END AS value_state,
         p.v_text AS v_text, p.v_bool AS v_bool, p.v_exact AS v_exact, p.v_num AS v_num,
         p.v_num_key AS v_num_key, p.items AS items, n.raw_hash AS raw_hash,
         CASE WHEN e.path IS NULL OR e.sha256 <> n.raw_hash OR e.role NOT IN ('note', 'config') THEN 'stale-path'
              WHEN NOT EXISTS (SELECT 1 FROM store_head h JOIN store_index x
                                 ON x.generation = h.generation AND x.sequence = h.sequence) THEN 'stale-index'
              ELSE 'current' END AS freshness
    FROM note_props p JOIN notes n ON n.path = p.path LEFT JOIN entries e ON e.path = p.path;

CREATE VIEW pkf_v1_items AS
  SELECT t.path AS path, t.prop AS prop, t.item_pos AS item_pos, t.kind AS kind,
         CASE WHEN t.kind = 'null' THEN 'null'
              WHEN t.kind = 'unsupported' THEN 'unsupported'
              WHEN t.kind = 'text' AND t.v_text = '' THEN 'empty'
              ELSE 'value' END AS value_state,
         t.v_text AS v_text, t.v_bool AS v_bool, t.v_exact AS v_exact, t.v_num AS v_num,
         t.v_num_key AS v_num_key, n.raw_hash AS raw_hash,
         CASE WHEN e.path IS NULL OR e.sha256 <> n.raw_hash OR e.role NOT IN ('note', 'config') THEN 'stale-path'
              WHEN NOT EXISTS (SELECT 1 FROM store_head h JOIN store_index x
                                 ON x.generation = h.generation AND x.sequence = h.sequence) THEN 'stale-index'
              ELSE 'current' END AS freshness
    FROM note_items t JOIN notes n ON n.path = t.path LEFT JOIN entries e ON e.path = t.path;

CREATE VIEW pkf_v1_links AS
  SELECT l.source AS source, l.occ AS occ, l.form AS form, l.prop AS prop, l.item_pos AS item_pos,
         l.link_text AS link_text, l.link_path AS link_path,
         l.fragment AS fragment, l.nav_status AS nav_status, l.nav_path AS nav_path,
         l.target_status AS target_status, l.target_path AS target_path, l.target_id AS target_id,
         l.target_reason AS target_reason, l.fragment_status AS fragment_status, l.warnings AS warnings,
         n.raw_hash AS raw_hash,
         CASE WHEN e.path IS NULL OR e.sha256 <> n.raw_hash OR e.role NOT IN ('note', 'config') THEN 'stale-path'
              WHEN NOT EXISTS (SELECT 1 FROM store_head h JOIN store_index x
                                 ON x.generation = h.generation AND x.sequence = h.sequence) THEN 'stale-index'
              ELSE 'current' END AS freshness
    FROM links l JOIN notes n ON n.path = l.source LEFT JOIN entries e ON e.path = l.source;

CREATE VIEW pkf_v1_diagnostics AS
  SELECT d.path AS path, d.diag_pos AS diag_pos, d.code AS code, d.line_no AS line_no, d.detail AS detail,
         e.sha256 AS raw_hash,
         CASE WHEN e.path IS NULL OR (n.path IS NOT NULL AND n.raw_hash <> e.sha256) THEN 'stale-path'
              WHEN NOT EXISTS (SELECT 1 FROM store_head h JOIN store_index x
                                 ON x.generation = h.generation AND x.sequence = h.sequence) THEN 'stale-index'
              ELSE 'current' END AS freshness
    FROM diagnostics d LEFT JOIN entries e ON e.path = d.path LEFT JOIN notes n ON n.path = d.path;
```

### S.3 The number key

`v_num_key` orders exact numbers correctly under any byte-wise or `C` comparison of text. For a number with the
canonical decimal of [Files App. C](pkf-0.18-files.md), let `d` be its significant digits (no leading or trailing
zeros) and `a` its adjusted exponent (`a = len(d) + e − 1`, as in App. C). The key is 51 ASCII digits:

| Number | Key |
|---|---|
| zero | `1` followed by 50 `0` |
| positive | `2`, then `a + 1000000000` as 10 digits, then `d` padded on the right with `0` to 40 digits |
| negative | `0`, then `999999999 − a` as 10 digits, then each digit of `d` padded to 40 digits replaced by 9 minus itself |

There is no key (`NULL`) when `d` has more than 40 digits or `|a|` exceeds 999,999,999. Examples: `12.5` and
`12.50` give `2` `1000000001` `125` + 37 × `0`; `-12.5` gives `0` `0999999998` `874` + 37 × `9`; `1e21` gives
`2` `1000000021` `1` + 39 × `0`. Checked in 0.17 on 20,000 random pairs: the key order equals the numeric order.
