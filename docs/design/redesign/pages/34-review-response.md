---
doc: page-34r
title: "Page 34 · PKF 0.16 and Core r16 decisions"
kind: decision
status: record
folded_into: [pkf-0.16, core-r16]
date: 2026-12-10
page: 34
---
# Page 34 · PKF 0.16 and Core r16 decisions

**Status:** record, folded into [PKF 0.16](../spec/pkf-0.16.md) and [Core r16](../engine/core-r16.md) · **Date:** 10 Dec 2026

**See also:** [Page 34 · Review](34-advisor-review.md) · [Page 32 · Advisor review (round ten)](32-advisor-review.md) · [Page 30 · Decisions](30-review-response.md)

Round eleven compared PKF 0.15 and Core r15 with [mdbase](https://mdbase.dev) 0.3.0 and with the
[interoperable.md](https://interoperable.md) movement. Claude proposed eleven things to adopt from mdbase. Two advisors
(Claude `fable-5.2`, Codex `gpt-6.2-astra`) reviewed the proposal and the design ([Page 34 · Review](34-advisor-review.md)).
Both said the direction was right and the size wrong, found five factual errors in the proposal, and found the
largest gap it missed: PKF's table encoding could not be the database side of a round trip. The owner then restated
the goal. This record answers both reviews, the owner's statement, and the round-ten findings that were still open
([Page 32](32-advisor-review.md)).

## The owner's statement (10 Dec 2026, verbatim)

> We really want this to be a good interoperable foundation to use as minimal as the format, or build on top of it
> with our core and module system but learning from the competition to improve product for better flexibility that
> still somewhat follows what we stated to establish and along our philosophy but involving and acknowledging other
> solutions and improving ours if truly better or fits. I really imagine this to work in obsidian, in a github repo
> just like org home for wiki, sops, etc. having adopted only the format managed maybe by agents by skill, cli, or
> agent.md with operations built into the same repo as scripted cli, or adopting our cli / mcp, or our editor
> application (later), or our server nodes + sync engine, or even our web app, that runs in cloud stores the data in
> db and binaries in a bucket. And yet have the interoperability core feature. So a user or organisation can import
> their local format vault into the db + bucket based webapp we host and operate, or do the opposite take out into
> static format and binaries into their vault that they later might share through github repo instead of using the
> webapp, or using it with obsidian or other supported editor apps. See this is the core philosophy I want to
> achieve with this.

## What this changes

0.15 was organised around plainkeep's own engine: a format, then features that plainkeep turns on. 0.16 is
organised around **one vault that can live at any level of adoption and move between them without loss**:

| Level | Name | What the person or organisation runs | Needs from plainkeep |
|---|---|---|---|
| **A0** | Files | A folder or a Git repository. Obsidian, any Markdown editor, GitHub's web view. Agents read `AGENTS.md` and the PKF skill | Nothing |
| **A1** | Repo tools | A0 plus a small scripted CLI committed in the repo (the kit's reference `pkf` script, or their own), and a CI check | The PKF kit (open, copyable) |
| **A2** | plainkeep CLI and MCP | Core on a laptop | Core |
| **A3** | plainkeep app | The editor application (later) | Core |
| **A4** | plainkeep node | An always-on node, sync, jobs, modules, backup | Core and modules |
| **A5** | plainkeep cloud | The hosted web app: records in a database, files in a bucket, organisations | The hosted service |

The interoperability guarantee, which every part of 0.16 serves: **every level reads and writes the same logical
vault; moving between any two levels is a lossless transfer in both directions; and nothing a higher level adds is
needed to read or edit the vault at A0.** Take-out from A5 to an A0 folder plus its files is always available,
complete, and needs no support request.

## Decisions

### The shape of the suite

| | Finding | Decision | Where |
|---|---|---|---|
| R98 | One 2.6k-line document mixed the file format, host evidence, a replication protocol, SQLite DDL and backup procedure (both reviews; round ten) | PKF becomes a **suite** of parts, each its own file and conformance claim: **Files**, **Types**, **Operations**, **Query**, **Storage**, **Conventions**, **Hosts**, **Capabilities**. `pkf-0.16.md` is the suite: philosophy, adoption levels, the part map, claims, the diagnostics registry, versions and changes. Parts carry their own version line and may advance separately after 0.16 | Suite §§1–4 |
| R99 | The owner's goal is a ladder from bare files to a hosted service, with lossless moves between rungs | The **adoption levels A0–A5** above are normative vocabulary. Each level is defined by the claims it makes (R100). Every level MUST be able to export to A0 and import from A0 losslessly (Storage) | Suite §2 |
| R100 | 0.15's levels (Files, Typed, Feature) did not say what an implementation can prove; mdbase's claim documents do | Adopt **conformance claims**: a claim document (YAML) names the suite version, each claimed part or profile, its limits, and the evidence (vector pack version, runner, date). Claims: `files-read`, `files-write`, `checked-write`, `types`, `query-1`, `store-folder`, `store-objects`, `transfer`, host profiles (`obsidian`, `git`, `mdbase`, `markdown`), capabilities. One **diagnostics registry** with stable codes, owned per part, indexed in the suite | Suite §3, every part |
| R101 | The suite's tests lived in `proto/review*` folders (both reviews; round ten) | The **PKF kit** is the publishable unit: the suite text, normative vectors per part, the claim schema, the diagnostics registry, a black-box runner, the reference `pkf` script (A1), `AGENTS.md` and skill templates, and a starter vault. It is designed to live in its own repository; until then it is specified by Suite §4 | Suite §4. Core §14 |

### Files

| | Finding | Decision | Where |
|---|---|---|---|
| R102 | The two PKF reference readers disagree on `---\nx: y\n...\nbody` (Astra ran both: `props12` finds no header, the clean-room reader finds one). The Obsidian fixture for `...` also had a real `---` after it, so `...` alone was never shown to end a header | **The portable closing fence is a line that is exactly `---`** (with LF or CRLF; an optional BOM before the opening fence). `...` does not close. Where a host's more liberal reading would close earlier or differently (`--- `, `----`, `...`, no closer), the file gets `fence-disputed`: it is read with PKF's rule, held for structured edits, hashed by its raw bytes, and reported. Obsidian's behaviour moves to the Obsidian profile as measured observation. Every file plainkeep writes uses exact fences. The fixture matrix (standalone `...`, `...` then `---`, `--- `, `---\t`, `----`, `---x`, no closer, BOM, lone CR, closer at EOF) runs against both readers and Obsidian before M0 exits; until then the host column is `staged` | Files §§6, App. H. Hosts §2 |
| R103 | One semantic hash mixed two jobs: proving bytes for storage and preconditions, and detecting meaningful change | Three hashes. **Raw hash**: SHA-256 of the file's bytes; used by Storage, transfers and the byte precondition. **Content hash**: the codec-versioned semantic hash of 0.15 §7, independent of which editor is installed; used for change detection, citations and indexes. **Tree hash**: `pkf-tree/2` over a set of entries (a bundle, or the whole vault); the round-trip invariant | Files §7, App. C. Storage §3 |
| R104 | A note created in the web app or by a script had no defined bytes (Fable) | **Canonical serialisation of a new note**: key order from the template then the type's property order then insertion order; block lists for non-empty lists, `[]` for empty; the quoting rules of H5; LF; exactly one final newline; exact fences. Part of `files-write` | Files §13.2, App. H |
| R105 | mdbase preserves a list's flow or block style on rewrite; PKF rewrote to block (both reviews agree mdbase is right) | A narrow write **keeps the existing style** of the key it changes; new keys use block style; empty lists `[]`. Fall back to block only when an item cannot be written safely in flow, and say so in the preview. Untouched entries and body bytes stay identical | Files App. H5 |
| R106 | The proposal claimed mdbase forbids ids in files; it forbids only engine bookkeeping ids, and allows a collection's own `id` field (both reviews) | Keep **path identity for an immediate operation and an optional in-file id for durable references**, minted only when something needs a durable reference. No storage, transfer, import or export ever mints an id; an id-less note is first-class everywhere. A saved id is scoped to its vault. Essentials rule 4 is corrected accordingly | Files §12. Essentials |
| R107 | mdbase breaks ambiguous bare links by same folder, fewest segments, code point; Obsidian does not (both reviews) | Keep PKF: `navigate` reports what the host opens; `target` refuses ambiguity. Relations plainkeep writes are explicit paths. The mdbase tiebreak is recorded as a divergence in the mdbase profile, with fixtures | Files §9. Hosts §5 |
| R108 | GitHub does not render `[[wikilinks]]`; an organisation's wiki on GitHub needs Markdown links | Both forms stay valid. The manifest MAY declare `links: wikilink | markdown` as the form writers use (default `wikilink`, matching Obsidian's default). Writers keep the form a note already uses for an edited link | Files §9.4. Hosts §3 |

### Types and queries

| | Finding | Decision | Where |
|---|---|---|---|
| R109 | Proposal item 1 (JSON Schema with a raw `schema:` escape) contradicts PKF's flat value model: nested maps are unsupported and Obsidian Properties cannot edit them (Fable). Astra preferred a full JSON Schema rewrite | **Type notes stay flat and editable in Obsidian.** The shorthand (`"start: datetime"`, `links(person)`) is the authored form. 0.16 adds a **normative projection to JSON Schema 2020-12** (with the notes that PKF numbers are exact decimals and that a projection is a validator hint, not the authority). The projection feeds the mdbase mirror, MCP tool schemas and the web app. No `schema:` key in a type note. The API distinguishes **persisted** values, **effective** (displayed) values and **projected** values; a displayed default never activates behaviour | Types §§3, 5, 6 |
| R110 | `library: meeting@2` was mapped to contracts; its real counterpart is mdbase's pack lockfile (both reviews) | The library keeps **seed semantics** (an installed type is the vault's own). Add a **lock**: installed digest per type and template and the shipped baseline, so an upgrade is a three-way diff. Do not adopt mdbase's `managed` ownership. Contracts (`implements:` with field maps) are deferred; they first appear in the generated mdbase types | Types §10 |
| R111 | Round ten: the `enum`/`set` repertoire and duplicate declarations were unpinned; inverse validation could depend on arrival order | Pin the value grammar to Unicode letters, digits, `-`, `_`, `.` and space, length in code points, duplicates refused with `type-invalid`; vector `set(café, work)`. While either of two conflicting contracts is held, actionable inverse queries are suppressed | Types §§4–5 |
| R112 | Core's `query(filter, page)` had no filter grammar (Fable); CEL does not push down to SQL; both reviews: no CEL or Bases evaluator now | **Query level 1**: a structured JSON filter (mdbase's `match.where` operators), a total order with a final path tiebreak, defined missing/null ordering, pagination, and one captured instant and time zone per query. It compiles to SQL, to an Obsidian Bases filter and to CEL. **Level 2** (CEL, view records) is optional and later. `.base` files remain the host's | Query |
| R113 | `.canvas` is not an mdbase record format (both reviews) | Canvas stays an asset with an optional JSON reader; its bytes are preserved by Storage like any file | Files §10 |
| R114 | Round ten: bundles had a custody blocker that only matters for writes | **Bundles are recognised read-only** in M2; a bundle move or edit is a proposal. Writable bundles are a capability for later, with the round-ten custody rule as its entry condition | Types §8. Capabilities §4 |

### Operations

| | Finding | Decision | Where |
|---|---|---|---|
| R115 | The safe write route lived in Core's API table, so no other app could write a PKF vault safely (both reviews) | **PKF Operations** is a language-neutral part: `read`/`snapshot` → `preview` (dry run) → `submit` → `receipt`/`status`. Vocabulary from mdbase: `create`, `update` (`patch`, `unset`, `add`, `remove`, `body_edits`), `rename` (with `references_updated`), `delete`, `batch`. Result envelope `{valid, outcome, result, diagnostics}` with registered codes. PKF's outcomes are defined: `applied`, `proposed`, `held`, `contested`, `refused`, `partial`, `unknown` | Operations §§1–6 |
| R116 | Whole-file preconditions make an agent's `status` change fail whenever Obsidian autosaves the body (Fable) | **Rebaseable narrow edits**: a key patch, list add/remove or section append carries its own precondition (the prior value). At commit the writer re-reads, recomputes the edit against the fresh bytes and applies the byte check to those bytes in the same step. Target and owner checks are unchanged. Body replacement keeps the whole-file raw-hash precondition | Operations §4 |
| R117 | A scripted CLI in a repo (A1) needs a contract it can meet without Core | **Operations level 1** is single-file, single-writer: read raw hash, compute the edit, write to a temporary file, re-check the raw hash, rename. A level-1 writer MUST refuse when the owner check is unknown and a host may be editing, unless the person runs it. **Level 2** adds plans, proposals, receipts that survive disconnection, idempotency keys and per-step outcomes (Core) | Operations §§2, 7 |
| R118 | Round ten: proposals, partial outcomes and handoff lacked a wire contract | A **proposal** is a batch with a deferred outcome, stored as a file under `plainkeep/proposals/` so it travels with the vault at every level. Per-step outcomes and receipts are canonical records. In a Git repo a proposal MAY be carried as a branch and pull request; the PR merge is the acceptance | Operations §6. Hosts §3 |
| R119 | One operation should mean the same thing on every surface | Each operation maps one-to-one to a CLI verb, an MCP tool and an HTTP endpoint (Core) and, at A1, to the reference script's commands | Operations §8. Core §11 |

### Storage and transfer

| | Finding | Decision | Where |
|---|---|---|---|
| R120 | `tables/2` cannot hold a whole vault: every row needs a `pk_` id and the header is canonical JSON, so a folder moved in would mint ids and lose comments, quoting, key order, BOMs and line endings (both reviews) | **PKF Storage** defines one logical vault (an inventory of entries: exact path, kind, size, raw hash) and its encodings. **Folder** (a directory, or a Git working tree). **Objects**: a bucket of content-addressed raw bytes (`objects/sha256/<hex>`), `pkf-tree/2` manifests, and a head advanced by compare-and-swap; **the bucket is the vault, the database is an index**. The published database schema (`pkf-store/1`) holds the current inventory, decoded headers and bodies, links, and a nullable id; dropping it and rebuilding from the bucket MUST give the same rows. Appendix B `tables/2` is retired | Storage §§2–5 |
| R121 | interoperable.md's test: working data, a location the user chooses, and an independent program able to edit it (Astra) | **The independence test** is normative: with plainkeep stopped, an independent program can read and edit the folder form, and can read the objects form and publish a new head from the published layout; restarting plainkeep picks the edit up. The hosted service (A5) meets the movement's rule by offering a bucket and database the customer owns as an option, and complete take-out at any time | Storage §6. Suite §2 |
| R122 | A transfer must survive both directions where it matters | **Transfer**: pin the source manifest; verify every object; stage into a fresh destination; verify the full inventory; switch write authority with fencing; keep the source until accepted. Must survive: every path's exact bytes, empty directories, the execute bit, ids and hashes (which follow from bytes), everything under `plainkeep/`. May differ: timestamps, inodes, storage layout, compression, encryption at rest, `.plainkeep/` device state. Must refuse with a precise diagnostic, not approximate: symlinks, special files, unrepresentable names, unhydrated placeholders, case collisions on a case-insensitive destination, missing objects | Storage §§7–8 |
| R123 | Page 33 let large originals live in `~/files` while PKF assets live in the vault (Astra) | **Declared external roots**: the manifest MAY name roots outside the vault (`roots: ["files: ~/files"]`, a flat list, since the header holds no nested maps; each device binds the location itself) with portable names. A note refers to `root:files/<path>`. A whole-vault transfer captures declared roots' referenced files as objects and remaps them on restore; an undeclared absolute path, URL or cloud placeholder cannot satisfy a complete transfer and is reported `external-unavailable` | Files §10. Storage §7 |
| R124 | A new note born in the database form needs defined bytes before it reaches a folder (Fable) | Objects-form writers use the canonical serialisation (R104) and narrow writes; the database never invents a representation | Storage §5 |
| R125 | Round ten: `pkf-tree/1` assigned modes differently on a fresh mode-less peer; special entries had no hold | `pkf-tree/2`: mode evidence comes from the pinned manifest; a destination that cannot record modes reports the tree hash `unverifiable` instead of inventing `f`. Entries outside `d/f/x` are refused | Storage §3 |
| R126 | History and resumable replica state must not be confused with a content snapshot (Astra) | A manifest is one point in time. Old manifests are free snapshots; retention is policy. Git history is optional and travels as a repository. Pending proposals travel as files (R118). Device-local unfinished work is the engine's, backed up separately (Core) | Storage §9 |

### Hosts and compatibility

| | Finding | Decision | Where |
|---|---|---|---|
| R127 | The owner wants an organisation's wiki and SOPs in a GitHub repository, managed by agents | New **Git host profile**: byte fidelity (`.gitattributes` `* -text` recommended so Git never rewrites line endings), case collisions on case-insensitive clones, LFS pointers as unavailable files, commits as provenance, branches and pull requests as proposals, a CI check running the kit's runner, `links: markdown` for GitHub rendering, `AGENTS.md` at the root | Hosts §3 |
| R128 | Option A or B for mdbase (Fable: B; Astra: A) | **B, as a host profile with a generated mirror**, after M2. Core generates `mdbase.yaml` and type files (no `match`, `explicit_type_keys: [type]`, `validation: warn`). The mirror is regenerated only while its bytes still match; an edit made in the mirror by an mdbase tool is detected and offered as a **type-change proposal**, never silently discarded or merged. The root `mdbase.yaml` is the one root file outside `plainkeep/`, written only with consent. `id_field: id` is set only when the id namespace has no collisions. Claim: a generic mdbase reader can read and validate the vault offline. TaskNotes is a separate integration test, not claimed. Revisit A if two independent mdbase-writing tools become part of the owner's setup | Hosts §5. Core §6.6 |
| R129 | Other editors and tools should be supported, not just Obsidian | Host profiles: `obsidian` (measured), `git` (new), `markdown` (any editor: VS Code, iA Writer, GitHub's web editor; what holds without a plugin), `tolaria` (documented), `mdbase` (mirror). Each lists what is measured, what is staged, and its divergences | Hosts §§1–6 |
| R130 | The movement is young and others will ship formats | The suite names the movements and peers it watches (interoperable.md, mdbase, Obsidian Bases and JSON Canvas) and a rule: adopt another project's choice when it is better or equal and costs PKF's guarantees nothing; otherwise document the divergence in a profile | Suite §5 |

### Cuts and deferrals

| | Finding | Decision | Where |
|---|---|---|---|
| R131 | Authoritative per-type tables in a device-only SQLite are PKF's least interoperable part (both reviews) | **Removed** from the first product with Appendix B, the guard, the inbox and transitions. SQLite is Core's index. Dense data is a later capability (`records`, candidate: sharded JSONL in the vault with SQLite as index), decided against a measured workload | Capabilities §3. Core §8 |
| R132 | Managed replication (siblings, `former` chains, checkpoints, failover) is ahead of evidence (both reviews; round ten's lost-applier problem) | **Experimental capability**, no milestone. Carrier mode (Obsidian Sync, iCloud, Git, Syncthing) plus proposals plus the objects store covers the goal. The round-ten failover and fencing findings are its entry conditions | Capabilities §2 |
| R133 | `evidence`, presentation mirrors, the third-party WASM ABI, CloudEvents, the durable workflow runtime | Deferred. First-party modules keep scoped grants, effect receipts and `unknown` outcomes from day one; fencing at the point of effect is added. CloudEvents is the envelope for external events when `subscribe` ships | Conventions §4. Core §§6, 15 |
| R134 | Proposal items 7–8 (read defaults, field merges, generators, ranked move detection) | Not adopted into Files: defaults on read are PKF's display defaults already; generic field merges and automatic history transfer can misidentify records. A move without an id stays a **suggestion** for review | Files §12. Suite §5 |

### Engine

| | Finding | Decision | Where |
|---|---|---|---|
| R135 | Core's `Store` seam was backend-neutral on paper but custody, inodes and holder checks are POSIX (Fable) | `Store` is two implementations from M1: **native** (POSIX custody, instance and holder evidence live here) and **objects** (bucket plus database). The kernel's generic path assumes only compare-and-swap on a manifest entry | Core §4.2 |
| R136 | Hosting needs topologies for A4 and A5 | Topologies: laptop (A2/A3), node (A4), cloud (A5, multi-tenant: organisations, members, roles as service policy; bring-your-own bucket and database; take-out; import). A Git bridge module mirrors a vault to and from a Git remote, with proposals as pull requests | Core §11 |
| R137 | A lease on the node cannot stop a disconnected Mac (Astra) | Effects are **fenced at the point of effect**: a writer presents its term, and the store or provider refuses a stale term | Core §§4.6, 6.3 |
| R138 | Round ten: remote scope ties, `none`, forced command binding; qualification run pass conditions; backup of the applying member; device-state placement | Ties resolve to the least access; `none` is a level; the forced command binds the server-selected principal. Qualification steps get distinct expected results for direct and relayed delivery, a terminal outcome, and a verified-complete backup. Core chooses device-state placement and explains it at first write. The applying member has its own verified backup | Core §§3, 11.2–11.3 |
| R139 | Build order (both reviews) | **M0** Files kit and codec: fence matrix, three hashes, canonical serialiser, vectors, runner, claim document, Rust codec with Python and WASM bindings, reference `pkf` script. **M1** kernel, CLI and MCP: Operations level 1 and 2, rebaseable edits, both stores, round trip in both directions, one desktop bridge path. **M2** types, Query level 1, read-only bundles, starter vault, skill, first field trial (Obsidian, a Git repo, an agent). **M3** Storage in production: transfer, import, export, Git bridge, the independence test. **M4** node, carrier sync, backup, first-party modules. **M5** cloud. **M6** app. Later: mdbase mirror (after M2), CEL, contracts, managed replication, dense records, third-party modules | Core §14 |

## What did not change

PKF's core rules hold at every level: opening a vault writes nothing; a folder never decides a type; features act
only after activation and a preview; plainkeep refuses rather than guesses; nothing renames or rewrites behind a
person; privacy is engine and service policy, not format; host behaviour is measured, not assumed.

## Not tested in this round

No fixture, host or carrier test ran in this round apart from Astra's two-reader comparison. The fence matrix
(R102), the list-style fixtures (R105), the Git profile (R127) and the round trips (R120–R122) are `staged` until
M0–M3 run them.
