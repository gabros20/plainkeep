---
doc: product-datasets-and-ledgers
title: "Product · Datasets and ledgers"
kind: product
status: staged
date: 2026-12-13
---
# Product · Datasets and ledgers

**Status:** staged design; nothing here has run · **Date:** 13 Dec 2026 · **Part of:** [Core r18 §14](../engine/core-r18.md) · **New in 0.18**; replaces the dense-record proposal deferred by [Page 34](../pages/34-review-response.md)

**See also:** [Products](README.md) · [Records §7](../spec/pkf-0.18-records.md) · [Types §4](../spec/pkf-0.18-types.md) · [Contracts §3](../spec/pkf-0.18-contracts.md) · [Storage §3](../spec/pkf-0.18-storage.md) · [Policy §4](../engine/policy-1.md) · [Page 39 · Decisions](../pages/39-review-response.md)

## 1. Purpose and users

Dense data that should not become one Markdown file per row: bank transactions, health measurements, a leads list,
research measurements. One person (finance, health) or a small team (leads). The app shows tables, timelines and
totals, links rows to notes, and lets the owner categorise and annotate, while the data stays in files ordinary tools
open.

**Scope of 0.18: read-only datasets.** Core reads, validates, projects and references rows. It does not edit rows in
place. Writable dense records (`dataset-row` as a write target) stay experimental until measured at 10⁴, 10⁵ and 10⁶
rows (§9).

## 2. Packs and contracts

PKF publishes no ledger pack, and `dataset` is not a pack type: a dataset is a representation with its own descriptor
([Records §7](../spec/pkf-0.18-records.md), [Contracts §7.9](../spec/pkf-0.18-contracts.md)). The app ships its own
pack, `com.example.pack.ledger`, with the row types and two app-namespaced contracts; for leads it reuses mdbase.

| Local type | What it types | Contract |
|---|---|---|
| `ledger`, `measurements`, `leads` | the descriptor notes (`representation: dataset`) | none |
| `transaction` | rows of a ledger (`row_type`), `dataset-row`, read-only | `com.example.contract.transaction@1.0.0` (the app's) |
| `observation` | rows of health measurements, read-only | `com.example.contract.observation@1.0.0` (the app's) |
| `lead` | rows of a leads list, read-only | `mdbase.contact@1.0.0` |

**The descriptor** is an ordinary note with the keys of Records §7.2:

```markdown
---
type: ledger
representation: dataset
schema: "[[/Finance/Transactions/schema.json]]"
row_type: transaction
dataset_version: "2026.03"
projects: ["[[Projects/Finances]]"]
---
Current-account exports from the bank, one file per month, unchanged. Categories are in [[Finance/Categories]].
```

**The schema** is `pkf-dataset/1` (Records §7.3): it borrows CSV on the Web's dialect, column, primary-key and
foreign-key concepts ([W3C tabular metadata](https://www.w3.org/TR/tabular-metadata/)) without claiming CSVW
conformance, and its datatypes are PKF's:

```json
{"format": "pkf-dataset/1", "version": "2026.03", "encoding": "csv", "tables": ["20*.csv"],
 "dialect": {"delimiter": ",", "header": true},
 "tableSchema": {
   "columns": [{"name": "txn_id", "datatype": "string", "required": true},
               {"name": "booked", "datatype": "date", "required": true},
               {"name": "amount", "datatype": "decimal", "scale": 2, "required": true},
               {"name": "currency", "datatype": "string", "enum": ["EUR", "HUF"]},
               {"name": "counterparty", "datatype": "string"}],
   "primaryKey": "txn_id"}}
```

`Finance/Categories.md` is a second, owner-authored dataset (`txn_id`, `category`, `note`) whose schema has a foreign
key to the transactions dataset by a link to its descriptor. Amounts are exact decimals (Records §7.4): decoded as
decimals, never binary floating point, and written in projections as decimal strings or database decimals. RFC 8785
canonical JSON is not used where exact numbers matter. A JSONL dataset follows the same schema rules; a data file over
`maxShardBytes` (64 MiB) is kept and reported `dataset-shard-oversize`.

**The binding** maps the `transaction` row type to the app's contract
(`plainkeep/bindings/transaction-transaction.json`): `id` ← `txn_id`, `date` ← `booked`, `amount`, `currency`,
`counterparty`. Every field is read-only: nothing writes a `dataset-row`. A category is read from the categories
dataset by key, not through the binding.

## 3. Module set

| Module | Kind | Trust class | Effects |
|---|---|---|---|
| `com.example.pack.ledger` (the app's pack) | schema pack | declarative contribution | none |
| `com.example.ledger.import-bank` | importer | sandboxed | `propose` a **new** monthly file; never edits an existing file |
| dataset validation (Core, Records §7; `verify`) | — | Core | `compute`: key uniqueness, foreign keys, datatypes, dialect |
| dataset projection (Core index) | — | Core | `derive`: decoded rows into the rebuildable index |
| `com.example.ledger.categorise` | processor + language-model provider | sandboxed | `derive` suggestions; `egress` only for datasets outside withheld areas |
| table, timeline and chart views | view | declarative contribution | `read` |

## 4. Privileges

The bank export is a captured original: its bytes are never changed. The owner's meaning (a category, a note on one
transaction) goes into an owner-authored dataset (`Finance/Categories`) or a note that references the row, so there is one
authority for each fact.

| Principal | Role | May |
|---|---|---|
| Owner | `administrator` | everything |
| Accountant, one tax year | `viewer` limited to the `Finance` area and one year's files | read the files and the projection |
| Categorising agent | `contributor`, `checked-edit` on `categories.csv` only | propose a whole-file replacement with a raw-hash precondition |
| Hosted model | none | receives nothing from datasets in the `health` area; remote release fails closed when provenance is uncertain |

Shares select whole records ([Policy §6.2](../engine/policy-1.md)): a principal who may not see a column cannot be given
the raw CSV that contains it. Column-level visibility would need a projected representation, which 0.18 does not
define; the design keeps sensitive columns in a separate dataset instead.

## 5. Physical representation and storage profile

```text
Finance/
  Transactions.md                         descriptor
  Transactions/
    2026-01.csv  2026-02.csv  2026-03.csv  bank exports, byte-exact
    schema.json
  Categories.md                           descriptor of the owner-authored dataset
  Categories/categories.csv  schema.json  keyed by txn_id
Health/
  Blood pressure.md                        descriptor
  Blood pressure/2026.jsonl  schema.json
```

**Row references** ([Records §7.7](../spec/pkf-0.18-records.md)). A note refers to a row by the dataset's id and a
key selector, never by line number: `key=2026-03-0042`. `row=<n>` is transient, valid for one operation. A durable
reference to a row without a unique `primaryKey` is refused (`dataset-row-unkeyed`): it can be queried, not cited.

| Level | Data files | Descriptor and schema | Rows for query |
|---|---|---|---|
| A0 | any spreadsheet or text tool; a spreadsheet save is a whole-file replacement | ordinary files | none |
| A2–A3 | `folder` profile; an outside save is an outside edit, keys keep references valid | same | decoded rows in device SQLite, rebuilt per changed file |
| A4 | the node imports monthly files on schedule as new files | same | node index |
| A5 | `postgres-object`: `.csv`, `.jsonl` and `schema.json` are bucket-located by the placement rule (not `.md`, not under `plainkeep/`); `Transactions.md` is a database row | — | decoded rows in the projection; 0.18 defines **no** `pkf_v1_*` view for dataset rows (read-only first): an outside SQL reader reads the dataset as its CSV files (Records §7) |

## 6. API usage

| Operation | Read mode | Use |
|---|---|---|
| `org.plainkeep.op.query@1` over `com.example.contract.transaction@1.0.0` | `eventual` for dashboards, `current` for exports | Totals by category and month |
| `org.plainkeep.op.read_part@1` | `current` | One row by key, with file, line and raw hash |
| `org.plainkeep.op.verify@1` | `current` | Validate every file against `schema.json` |
| `org.plainkeep.op.explain@1` | — | Where a number came from: rows, files, raw hashes, binding |
| `org.plainkeep.op.preview@1`, `submit@1` | `current` | Create a new monthly file; replace `categories.csv` whole, with a raw-hash precondition; never a row-by-row rewrite |
| `org.plainkeep.op.export@1` | `at-revision` | Files unchanged; optional SQLite snapshot with decoded rows |

## 7. Offline behaviour

Fully local at A0–A4. At A5 the web client caches dashboards read-only. Imports from a bank connector wait for the
connector; categorisation suggestions wait for their provider and never fall back to a remote one.

## 8. Take-out result

The CSV and JSONL files byte-exact, each `schema.json`, the descriptors and `categories.csv`. Anyone with a
spreadsheet can read them. Not included: decoded rows and dashboards (rebuildable), pending imports (recovery package).

## 9. What it proves

- Dense data needs no per-row Markdown and no writable SQL tables; ordinary files stay authoritative (R160, R174).
- One authority per fact: captured exports and owner meaning live in different files (invariant 3).
- Exact decimals survive every projection.
- Milestones: the large CSV and JSONL investigation at **M1–M2** measures import, full rebuild, append, spreadsheet
  whole-file save, concurrent change and archive recovery at 10⁴, 10⁵ and 10⁶ rows, and decides whether writable dense
  records deserve a first-class profile; read-only datasets through contracts and query at **M3**. Benchmark vault:
  100,000 dataset rows.
