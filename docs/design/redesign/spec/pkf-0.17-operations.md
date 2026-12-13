---
doc: pkf-0.17-operations
title: "PKF 0.17 · Operations"
kind: spec
status: superseded
superseded_by: pkf-0.18-operations
supersedes: pkf-0.16-operations
date: 2026-12-10
---
# PKF 0.17 · Operations

**Status:** superseded by [Operations 0.18](pkf-0.18-operations.md) · **Date:** 10 Dec 2026 · **Part of:** [PKF 0.17](pkf-0.17.md) · **Replaces:** [Operations 0.16](pkf-0.16-operations.md)

**See also:** [PKF Essentials 0.17](pkf-essentials-0.17.md) · [Core r17](../engine/core-r17.md) · [Page 37 · Decisions](../pages/37-live-editing-decisions.md) · [Page 34 · Decisions](../pages/34-review-response.md) · [Files](pkf-0.17-files.md) · [Types](pkf-0.16-types.md) · [Storage](pkf-0.17-storage.md) · [Hosts](pkf-0.17-hosts.md) · [Capabilities](pkf-0.17-capabilities.md)

**Operations** is the part of PKF that says how a program changes a vault without destroying anyone else's work.
Until 0.15 this lived inside plainkeep's own engine, so no other app could write a PKF vault safely. This part is
language-neutral: a twenty-line script, an editor plugin, a web service, an agent harness or plainkeep's Core can
implement it, and the same request means the same thing on each of them. It defines reading and snapshots,
previews that return the exact bytes a write would produce, submissions and their receipts, the edit vocabulary
(shared with [mdbase](https://mdbase.dev)), the edits that can be safely recomputed when someone else saved the
file meanwhile, the three checks every write passes, the seven outcomes, proposals as files that travel with the
vault, plans with dependent steps, recovery, fencing, **live documents and sessions** (several people and agents
editing one note at the same time), the surfaces (CLI, MCP, HTTP, the kit's `pkf` script, Git), and the result
envelope with its diagnostics.

0.17 adds live editing in the local-first style of [Ink & Switch](https://www.inkandswitch.com): a note that people
are editing together is held as an [Automerge](https://automerge.org) document, one writer per note (the session
writer) merges every participant's changes, and the merged text is flushed back to ordinary note bytes through the
same checked write as every other change (§8). The file format does not change: no CRDT data and no document id is
ever written into a note ([Files](pkf-0.17-files.md)). A vault at A0 or A1 never sees a live document.

It carries two conformance claims. **`checked-write`**, at **level 1** (one file, one writer: what an A1 repository
script needs) or **level 2** (plans, proposals and durable receipts: what Core implements at A2 and above).
**`live-session`** (optional, on top of `checked-write` level 2): live documents, sessions, flushes and branches
(§8). An implementation without `live-session` keeps the behaviour of Operations 0.16 for every note: a second
writer of the same bytes gets `contested`. Its version line is **Operations 0.17**. MUST, SHOULD and MAY follow
RFC 2119. The vectors in the kit's `vectors/operations/` are normative ([Suite §4](pkf-0.17.md)).

---

## 1. Scope and levels

### 1.1 What this part covers

| Covered here | Defined elsewhere |
|---|---|
| The requests a caller sends and the envelope it gets back (§§3, 10) | How a header, a body, a hash, a name and a link are read: [Files](pkf-0.17-files.md) |
| What each edit does to a file's bytes (§4) | The exact bytes of a new note and of a narrow write: [Files §13.2, App. H](pkf-0.17-files.md) |
| When a write may commit: the three checks (§5) | Type validation, defaults, freezes, append-only sections: [Types](pkf-0.16-types.md) |
| Outcomes, proposals, receipts (§§5.7, 6) | Members, operation logs, carrier mode: [Capabilities §2](pkf-0.17-capabilities.md) |
| Plans, recovery, fencing (§7) | Folder and database encodings and their head: [Storage §§4–5](pkf-0.17-storage.md) |
| Live documents, sessions, flushes, branches (§8) | Where live documents and their history are stored, and compaction: [Storage §§5, 9](pkf-0.17-storage.md); live-document replication between members: [Capabilities §2](pkf-0.17-capabilities.md); the live service, its sync server and clients: [Core r17 §§7, 11](../engine/core-r17.md); Obsidian's live join: [Hosts §2](pkf-0.17-hosts.md) |
| Surfaces (§9) | Tokens, scopes, device state, the bridge, the journal's storage: [Core r17 §§3, 4.6, 9, 11](../engine/core-r17.md) |
| | What Obsidian, Git and other hosts do on save and rename, measured: [Hosts](pkf-0.17-hosts.md) |

A program that only reads a vault needs [Files](pkf-0.17-files.md), not this part. A program that writes a vault
without claiming `checked-write` (any editor) is an **outside writer**: its writes are observed, never refused
([Files §13](pkf-0.17-files.md), [Core r17 §4.5](../engine/core-r17.md)).

### 1.2 Terms

| Term | Meaning |
|---|---|
| Writer | A program that claims `checked-write` and changes the vault through this part |
| Caller | Whoever sends a request to a writer: a person at a CLI, an agent over MCP, a module, a web page |
| Request | One message to a writer: `read`, `snapshot`, `preview`, `submit`, `status`, `describe`, or a proposal decision (§§3, 6) |
| Edit | One change to one file or one path: `create`, `update`, `rename`, `delete` (§4) |
| Step | One edit inside a batch, with an id and its dependencies (§4.7) |
| Batch | A list of steps submitted together, either **atomic** (all or nothing, independent steps) or a **plan** (dependent steps, per-step outcomes) (§4.7) |
| Target | The file an edit means, named by path, id, or a link resolved by Files `target` (§4.1) |
| Base, preimage | The exact bytes an edit was computed from, named by their raw hash ([Files §7.1](pkf-0.17-files.md)) |
| Postimage | The exact bytes an edit writes, named by their raw hash |
| Rebaseable edit | A narrow edit that carries its own precondition and may be recomputed against fresh bytes at commit (§4.4) |
| Owner | The one writer allowed to commit file changes to a vault context now (§5.4) |
| Term | A number that grows each time write authority changes hands; a store refuses a writer that presents a lower term (§7.8) |
| Outcome | What happened to a request or step: `applied`, `proposed`, `held`, `contested`, `refused`, `partial`, `unknown` (§5.7) |
| Proposal | A batch whose outcome is deferred to a person and an applier, stored as a file under `plainkeep/proposals/` (§6) |
| Applier | The one writer that applies proposals for a vault (§7.9) |
| Receipt | The durable record of a submission's outcome, returned again on retry (§6.7) |
| Envelope | The JSON object every request returns: `{valid, outcome, result, diagnostics}` (§10) |
| Store | Where the vault's bytes are: the **folder** encoding or the **database** encoding ([Storage §§4–5](pkf-0.17-storage.md)) |
| Live document | An Automerge document that holds one note's whole file text while people or agents edit it together (§8.2) |
| Live note | A note that has a live document (§8.2) |
| Session | The period during which a live note's document is open: it has a participant or changes not yet flushed (§8.4) |
| Participant | A client joined to a session: an editor (the web app, the app, Obsidian through the plugin) or a watcher (§8.5) |
| Live service | The program that serves live documents for a vault: Core's on a node, the hosted service's at A5 ([Core r17 §7](../engine/core-r17.md)) |
| Session writer | The live service while a session is open: it holds the path's write term, and every other write to the path goes through it (§8.4) |
| Flush | Writing a live document's text back as ordinary note bytes, through the checked write (§8.7) |
| Heads | The hashes of the latest changes of an Automerge document: they name one state of it exactly (§1.5) |
| Branch | A fork of a live document on which a caller's changes wait for a person to merge them in whole, by hunk, or not at all (§8.10) |

### 1.3 The two levels

| | Level 1 | Level 2 |
|---|---|---|
| Who | A script in a repository (A1): the kit's reference `pkf`, or the owner's own; a CI job; an agent working in its own clone | Core (A2–A5), or any service that offers the same guarantees |
| Unit of change | One file per submission (a rename with reference updates is a sequence of single-file writes, §2.6) | Batches: atomic or plans with dependent steps (§4.7) |
| Writers at once | One. The owner rule (§2.2) makes the writer the only one, or refuses | One owner per context, others submit to it (§5.4); a term fences stale writers (§7.8). With `live-session`, many participants per live note, merged by its session writer (§8) |
| Requests | `read`, `preview`, `submit`, `status` (by re-reading), `describe`; `snapshot` optional | All of §3 |
| Edits | All of §4 except batches; rebaseable edits (§4.4) are required | All of §4 |
| Outcomes | `applied`, `held`, `contested`, `refused`, `unknown`; `proposed` when it writes proposal files (§2.6); `partial` only for a rename sequence | All seven |
| Proposals | MAY write proposal files; MAY apply one-step proposals when the person runs it (§2.6) | Writes, applies and tracks them (§6) |
| Receipts and idempotency | None persisted; a retry is safe because an edit already present is `applied` again (§2.5) | Durable receipts keyed by request id; survives disconnection and restarts (§6.7) |
| Journal and recovery | None; an atomic rename leaves old or new bytes | Intent journaled before mutation; recovery (§7.5) |

Both levels make the same three checks (§5) and use the same request and envelope shapes. A level-2 writer is a
level-1 writer too. A claim names its level and its limits ([Suite §3.2](pkf-0.17.md); §10.5). Live sessions (§8)
need level 2 and the `live-session` claim; a level-1 writer never joins a session.

### 1.4 The life of a request

```
read / snapshot ──► compute an edit ──► preview (dry run: exact postimage, diff, checks)
                                            │
                                            ▼
                                         submit ──► three checks at commit ──► outcome
                                            │                                    │
                                            │            applied · proposed · held · contested
                                            │            refused · partial · unknown
                                            ▼                                    │
                                 status (by request id or proposal uid) ◄────────┘
```

A caller reads the target and keeps its raw hash, computes an edit against those bytes, previews it, and submits
it. The writer re-checks the target, the bytes and its own authority at commit, and returns an outcome. A caller
that lost its connection asks for the **status** of its request id, or resubmits the identical request with the
same id: a writer never applies one request twice (§3.5).

On a live note (§8) the same life holds with one difference: `applied` means the edit was merged into the note's
live document, and the result says whether its bytes are already in the store (`flush: "done"`) or will be written
by the next flush (`flush: "pending"`, §8.7). `status` follows the request until its flush.

### 1.5 Wire conventions

These hold for every request, result and record in this part.

- **JSON.** Requests, results and records are JSON objects (RFC 8259) in UTF-8. Unknown members of a request are
  `request-invalid`; unknown members of a record are kept and ignored, so a later minor version can add them.
- **Canonical form.** Where this part hashes JSON (request ids for idempotency, proposal uids, outcome chains,
  preview tokens), it hashes the **canonical JSON** of [Core r17 Appendix C](../engine/core-r17.md): RFC 8785 (the
  JSON Canonicalization Scheme), UTF-8, no insignificant whitespace, members sorted by UTF-16 code units, numbers in
  the ECMAScript shortest form. Record values never pass through a binary float (next item).
- **Values.** Property values use the result shapes of [Files App. R](pkf-0.17-files.md): `null`, `true`/`false`,
  text as a JSON string, numbers as `{"n": "12.5"}` (the exact decimal text), lists of these, and
  `{"$unsupported": "<source>"}` for a value outside the model. An absent key is `{"$absent": true}`. A plain JSON
  number in a request is accepted only when its spelling has no fraction and no exponent and its magnitude is at most
  2^53; any other number MUST be sent as `{"n": "…"}`, or the request is `request-invalid`.
- **Hashes** are written `sha256:` and 64 lowercase hex digits. `raw_hash` is the raw hash of [Files §7.1](pkf-0.17-files.md)
  (SHA-256 of the exact bytes); `content_hash` is Files §7.2's; `tree_hash` is [Storage §3](pkf-0.17-storage.md)'s.
- **Bytes.** File contents travel as `{"text": "…"}` when they are valid UTF-8 (the string holds them exactly,
  BOM and line endings included), otherwise as `{"base64": "…"}` (RFC 4648 §4, with padding). Both may carry
  `"raw_hash"` and `"size"`; a receiver MUST check them when present.
- **Paths** are vault-relative, `/`-separated, in the exact spelling stored ([Files §8](pkf-0.17-files.md)): no
  leading `/`, no `.` or `..` component, no empty component, never rewritten to NFC.
- **Times** are RFC 3339 in UTC with `Z` (`2026-12-10T09:14:03Z`).
- **Actors** are the actor strings of [Files §14.1](pkf-0.17-files.md) (`human:tamas`, `agent:claude-fable-5.2`,
  `process:nightly`, and `outside:<source>` for an edit made outside a live session, §8.8). An actor is attribution,
  not authentication: it never selects a grant (§5.6).
- **Live documents** are named by their automerge-repo URL, `automerge:` followed by the document id; PKF treats the
  id as opaque. **Heads** are written as a JSON array of the change hashes Automerge reports (lowercase hexadecimal),
  sorted in ascending code-point order, so that one state has one spelling. **Automerge actor ids** are lowercase
  hexadecimal strings, as Automerge spells them.
- **Size.** A request, a result and a proposal record are each at most 8 MiB in canonical form. A larger payload
  travels as a sidecar (§6.2) or is refused with `request-invalid`.

---

## 2. Level 1: the single-file checked write

### 2.1 What level 1 promises

Level 1 is what a program needs to change **one file safely when it is the only writer**, with nothing but a
language's standard library: no journal, no daemon, no database. It promises:

1. it never writes over bytes it did not read: the raw hash is re-checked immediately before the replacing rename;
2. it never leaves a half-written file: the new bytes are complete and flushed in a temporary file in the same
   directory before an atomic rename puts them in place;
3. it never creates over an existing file: creates use a no-replace placement;
4. it never deletes bytes: a delete moves the file into the vault's `.trash/`;
5. it writes only when it is the only writer, or the person runs it (§2.2);
6. it reports every result in the envelope of §10, with the outcomes of §1.3.

What it does not promise: two level-1 writers on one file at the same moment are not coordinated beyond the
re-check; between the re-check (step 7 below) and the rename (step 8) an editor's save could still be replaced.
The owner rule makes that window a single-writer window: level 1 writes only where no other writer is expected,
or where the person running it answers for their own open editors, exactly as for any editor's save. A writer
SHOULD close the window where its platform allows (§2.6, custody variant).

### 2.2 The owner rule at level 1

Before writing over or removing an existing file, a level-1 writer determines its **owner state** from this
evidence, in this order:

| # | Evidence | Owner state | What the level-1 writer does |
|---|---|---|---|
| 1 | A level-2 implementation on this machine reports a live write owner for this vault (the kit names the discovery command; for Core it is `plainkeep owner --json`, [Core r17 §4.6](../engine/core-r17.md)) | `registered` | MUST NOT write. It MAY forward the request to that owner's surface (§9) and return its envelope; otherwise `refused` with `owner-registered` |
| 2 | The person invoked this command directly and confirmed they are the owner: an interactive confirmation, or the explicit flag `--as-owner` | `person` | Write. The person answers for their own open editors, as for any save |
| 3 | The working tree is exclusive to this process: the environment sets `PKF_EXCLUSIVE=1`, which only the creator of the working tree may set (a CI checkout; a clone or Git worktree an agent created for this task and that no editor has open) | `exclusive` | Write |
| 4 | Anything else | `unknown` | MUST NOT write over or remove an existing file. Return `refused` with `owner-required`, or, if the writer writes proposal files (§2.6), `proposed` with `owner-unknown` |

- **An agent MUST NOT assert the person's state.** Rule 2 holds only when a person typed or approved the command.
  The kit's `AGENTS.md` and skill templates ([Suite §4](pkf-0.17.md)) tell agents never to pass `--as-owner` and to
  set `PKF_EXCLUSIVE=1` only in a clone or worktree they created themselves. This is a rule for callers, not a
  security boundary: a level-1 writer cannot authenticate who ran it.
- **A folder that a host may have open** (an Obsidian vault with `.obsidian/`, a folder open in an editor, a
  synced folder) is `unknown` under rule 4 unless rule 2 or 3 applies. A level-1 writer MUST NOT guess that a
  host is closed from timestamps or the absence of a lock file: no host publishes a reliable one.
- **Creates need no owner.** A create places a new file with no-replace semantics (§2.3, step C5), so it cannot
  overwrite anyone's bytes; it needs only the target check (a free destination, [Files §8.2](pkf-0.17-files.md)).
  The same holds for writing a new proposal file.
- **Live sessions.** A level-1 writer never joins a live session (§8). Where a live service serves the folder it
  writes (a node's folder store), the engine reports a live owner and rule 1 applies. A level-1 write that goes ahead
  anyway (rule 2, a person running it) is an **outside edit** to any open session on that path: the session merges it
  three ways and reports `outside-edit-merged` (§8.8). It is never lost and never refused.

### 2.3 The steps

Every level-1 edit runs these steps. "Fail" returns the envelope with the outcome named and writes nothing.

**Update** (any edit of §4.3 on an existing file `P`):

1. **Resolve the target.** Turn the request's target into one path `P` (§4.1). A link is resolved with Files
   `target`, never `navigate` ([Files §9.3](pkf-0.17-files.md)). Fail `refused` on `target-missing` or
   `target-ambiguous`.
2. **Owner.** Determine the owner state (§2.2). Fail `refused` (`owner-registered`, `owner-required`) or return
   `proposed` as §2.2 says.
3. **Read.** Read all bytes `B` of `P` and its instance evidence `I` (on POSIX: `st_dev`, `st_ino`, and the birth
   time where the platform has one). Compute `h = sha256(B)`. If the request names an id, check that `B`'s header
   carries it (fail `contested`, `target-changed`). If the bytes cannot be read now (a cloud placeholder, an empty
   or missing file while an editor saves, [Files §13.7](pkf-0.17-files.md)), return `held` with
   `target-unavailable`.
4. **Check the base.** If `h` equals the request's `base.raw_hash`, go on. If it differs and every edit in the
   request is rebaseable (§4.4), go on: the edit will be recomputed against `B`. Otherwise fail `contested`,
   `precondition-failed`, reporting `h`.
5. **Compute.** Apply the edit to `B` by §4 and the narrow-write rules of [Files App. H](pkf-0.17-files.md),
   checking each rebaseable edit's own precondition against `B` (fail `contested`, `self-precondition-failed`).
   A header edit on a read-only header, or a body edit across a disputed boundary, returns `held`
   (`header-read-only`, `boundary-disputed`, §4.3). This gives `N`. If `N == B`, the edit is already present:
   return `applied` with `"already": true`. Validate what `N` introduces (§5.5); fail `refused` on a blocking
   fault.
6. **Write aside.** Create a temporary file `T` in the same directory as `P`, named `.<name>.pkf-<16 random hex>.tmp`
   (a scratch name, never a note, [Files §3.3](pkf-0.17-files.md)), with exclusive creation. Write `N`, copy `P`'s
   permission bits (the execute bit is part of the vault, [Storage §8](pkf-0.17-storage.md)), flush, and `fsync`.
7. **Re-check.** Read `P` again. If its raw hash is not `h`, or its instance evidence is not `I` where the platform
   reports one, remove `T` and go back to step 3 (at most 3 attempts in all; then fail `contested`,
   `rebase-exhausted`, or `precondition-failed` when the edit is not rebaseable).
8. **Replace.** Atomically rename `T` over `P` (`rename(2)`, `os.replace`, `MoveFileExW` with
   `MOVEFILE_REPLACE_EXISTING`).
9. **Make it durable.** `fsync` the directory of `P` where the platform allows (POSIX). On macOS a durable flush
   is `F_FULLFSYNC` ([Core r17 §4.4](../engine/core-r17.md)). Where the volume cannot make a rename durable (FAT32,
   exFAT, a phone), report `durability-written-only` (§7.3).
10. **Verify.** Read `P` again. If its raw hash is `sha256(N)`, return `applied` with the new raw hash. Otherwise
    another writer replaced the file after step 8: return `contested` with `overwritten-after-apply` and both
    hashes.

**Create** (§4.2) at a path `P`:

- C1. Resolve the destination: the explicit path, or the path the type and name rules give
  ([Types §7](pkf-0.16-types.md), [Files §8.3](pkf-0.17-files.md)). Fail `refused`, `path-unsafe`, for a path §4.1
  forbids.
- C2. Check that no entry of `P`'s folder has `P`'s collision key ([Files §8.2](pkf-0.17-files.md)); for an explicit
  path, fail `refused`, `destination-occupied`; for a generated name, take the next free name by Files §8.3.
- C3. Render `N` with the canonical serialisation ([Files §13.2](pkf-0.17-files.md)), or take the exact bytes of a
  `document` create. Validate (§5.5).
- C4. Write aside as in step 6.
- C5. **Place without replacing.** Hard-link `T` to `P` (`link(2)`, `os.link`), which fails if `P` exists, then
  remove `T`. Where the volume has no hard links, rename `T` to `P` with a no-replace rename where the platform has
  one (`renamex_np` with `RENAME_EXCL`, `renameat2` with `RENAME_NOREPLACE`, `MoveFileExW` without replace);
  otherwise remove `T` and create `P` with exclusive creation (`O_CREAT|O_EXCL`, `open(P, "xb")`) and one write.
  If `P` exists, fail `refused`, `destination-occupied` (or take the next generated name and repeat from C2).
  Inside a File Provider domain (iCloud Drive) a writer MUST NOT hard-link: both names then cannot be evicted
  ([Core r17 §4.2](../engine/core-r17.md)); it uses the no-replace rename.
- C6. Durable and verify as steps 9–10.

**Delete** (§4.6) of `P`:

- D1–D4 as steps 1–4. A delete is never rebaseable.
- D5. Choose a free name `D` in `<vault>/.trash/` (the folder Obsidian uses for its own trash): `P`'s name, or
  `P`'s name with ` <8 random hex>` before the extension when taken. Create `.trash/` if missing.
- D6. Rename `P` to `D` (no-replace where available).
- D7. **Compare after capture.** Hash `D`. If it is not `h`, someone wrote between D3 and D6: rename `D` back to `P`
  with no-replace; if `P` is occupied by then, leave `D` where it is. Fail `contested`, `precondition-failed`, and
  name `D` in the result.
- D8. `fsync` both directories, the source first. Return `applied` with `"retained": ".trash/<name>"`.

A level-1 writer never unlinks a note's bytes. Emptying `.trash/` is the person's act. In a Git repository
`.trash/` is ignored by the kit's `.gitignore` template, and the delete is recorded by Git as the file's removal
([Hosts §3](pkf-0.17-hosts.md)).

**Rename** (§4.5) of `P` to `Q`, without reference updates:

- R1–R4 as steps 1–4, plus C1–C2 for `Q` (a path whose collision key equals `P`'s own is a respelling, not a
  collision).
- R5. Hard-link `P` to `Q` (no-replace). Where hard links are unavailable or forbidden (a File Provider domain, as
  in C5), use a no-replace rename and skip R7; where neither exists, rename after checking `Q` is free and accept the
  single-writer window.
- R6. Hash `Q`. If it is not `h`, remove the link `Q` and fail `contested`.
- R7. Check that `P` and `Q` are still the same file (same `st_dev` and `st_ino`); if an editor replaced `P`
  meanwhile, keep both, remove nothing, and fail `contested` naming both paths. Otherwise unlink `P`.
- R8. `fsync` the source directory, then the destination directory. Return `applied`.

A respelling (only case or normalization differs, same collision key) renames `P` to a scratch name in the same
folder and then to `Q`, because a case-insensitive volume cannot link a name to itself.

### 2.4 Pseudocode

The update path, in Python-flavoured pseudocode using only standard library calls. The kit's `pkf` script is the
reference implementation; this listing is normative only through the steps above.

```python
def level1_update(vault, req, as_owner=False, attempts=3):
    P = resolve_target(vault, req["edit"]["target"])        # step 1; Files `target`, refuses ambiguity
    state = owner_state(vault, as_owner)                    # step 2; §2.2 table
    if state == "registered":
        return forward_or_refuse(req, "owner-registered")
    if state == "unknown":
        return propose_or_refuse(req)                      # proposed/owner-unknown or refused/owner-required
    base = req["edit"]["base"]["raw_hash"]
    for attempt in range(attempts):
        B, I = read_bytes(P), instance(P)                   # step 3
        h = "sha256:" + hashlib.sha256(B).hexdigest()
        check_id(B, req["edit"]["target"])                  # contested/target-changed on mismatch
        if h != base and not all_rebaseable(req["edit"]):   # step 4
            return contested("precondition-failed", seen=h)
        N = apply_edit(B, req["edit"])                      # step 5; checks self-preconditions
        if N == B:
            return applied(raw_hash=h, already=True)
        validate_introduced(B, N)                           # §5.5; raises refused
        T = write_aside(P, N)                               # step 6: O_EXCL, write, chmod, fsync
        if sha256_file(P) != h or instance(P) != I:         # step 7
            os.remove(T)
            continue                                        # recompute from fresh bytes
        os.replace(T, P)                                    # step 8
        fsync_dir(os.path.dirname(P))                       # step 9
        after = sha256_file(P)                              # step 10
        if after == sha256_bytes(N):
            return applied(raw_hash=after, pre=h)
        return contested("overwritten-after-apply", pre=h, post=sha256_bytes(N), seen=after)
    return contested("rebase-exhausted" if all_rebaseable(req["edit"]) else "precondition-failed")

def owner_state(vault, as_owner):
    if live_owner_reported(vault):          # e.g. `plainkeep owner --json` exits 0 with "live": true
        return "registered"
    if as_owner and invoked_by_person():    # interactive confirmation or the explicit flag
        return "person"
    if os.environ.get("PKF_EXCLUSIVE") == "1":
        return "exclusive"
    return "unknown"

def write_aside(P, N):
    d, name = os.path.split(P)
    T = os.path.join(d, "." + name + ".pkf-" + secrets.token_hex(8) + ".tmp")
    fd = os.open(T, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    with os.fdopen(fd, "wb") as f:
        f.write(N); f.flush(); os.fsync(f.fileno())
    shutil.copymode(P, T)
    return T
```

### 2.5 Results, retries and status at level 1

- A level-1 writer persists nothing about a request. **Retrying is safe**: if an earlier attempt applied, step 5
  finds `N == B` and returns `applied` with `"already": true`; if it did not, the edit runs. A non-rebaseable edit
  retried after it applied finds a raw hash that is not its base; it MUST then compare the current raw hash with
  the postimage it would have written, and return `applied` with `"already": true` when they are equal.
- **Status** at level 1 re-reads: `status` with the original request recomputes the postimage from the request's
  base and returns `applied` if the target's raw hash equals it, `refused` with `request-unknown` if the target still
  holds the base bytes (the write never happened, so it is safe to submit), and `unknown` otherwise.
- **`unknown`** at level 1 arises only when a step's result cannot be read back (an I/O error after the rename on a
  network volume). The caller re-reads the target before doing anything else.
- `held` at level 1 means "not now": a placeholder that is not downloaded, a file that reads empty while an editor
  saves ([Files §13.7](pkf-0.17-files.md)), a disputed header (§5.3). Nothing is queued; the caller retries later.

### 2.6 Optional level-1 behaviour

A level-1 claim lists which of these it implements (§10.5).

- **Writing proposals** (`proposals-write`). Where the owner state is `unknown`, the writer MAY write the request as
  a proposal file (§6.2) instead of refusing, and return `proposed`. Writing a proposal file is a create (§2.3, C1–C6)
  under `plainkeep/proposals/`.
- **Applying one-step proposals** (`proposals-apply-one`). When the person runs it (owner state `person`), a level-1
  writer MAY apply a proposal with exactly one step: the person's command is the acceptance (§6.5), the step runs as
  §2.3, and the writer then appends the outcome record (§6.4) to the proposal file as a second single-file write.
  Proposals with more than one step need level 2 or are carried out by hand.
- **Rename with reference updates** (`rename-refs-sequence`). A level-1 writer MAY run a rename with
  `update_refs: true` as a **sequence** of single-file checked writes: the move first, then one update per referring
  file, each a rebaseable reference rewrite (§4.4). Each is reported in `steps`. This is not a plan: a failure part
  way leaves the earlier writes in place, and the outcome is `partial`.
- **Custody variant** (`custody`). A writer SHOULD close the window between steps 7 and 8 where the platform allows: rename `P`
  into a scratch name first (taking custody), hash the captured file against `h`, then place `T` at `P` with a
  no-replace rename; on a mismatch, put the captured file back with no-replace and fail `contested`. This is the
  level-2 replace rule (§7.3) with one file.

---

## 3. Requests: read, snapshot, preview, submit, status

### 3.1 The request object

Every request is one JSON object with these members:

| Member | Required | Meaning |
|---|---|---|
| `pkf_ops` | yes | The version of this part's wire format: `1` for Operations 0.16 and 0.17 (0.17 adds requests and members, never changes one) |
| `op` | yes | `read`, `snapshot`, `preview`, `submit`, `status`, `describe`, a proposal request of §6 (`proposals`, `accept`, `reject`, `withdraw`), or a live request of §8 (`join`, `branch_open`, `branches`, `branch_propose`, `branch_discard`) |
| `vault` | on surfaces that serve more than one vault | The vault's id ([Files §4](pkf-0.17-files.md)), or the surface's own vault name when the vault has none |
| `request_id` | `submit` at level 2; otherwise optional | The idempotency key: 1–128 characters from `A–Z a–z 0–9 . _ : -`, chosen by the caller, unique per principal and vault (§3.5) |
| `actor` | `submit` and proposal requests | Who is acting (§1.5). Attribution only |
| `deadline` | `submit` at level 2 | The time after which the writer MUST NOT begin committing (§3.5) |
| `snapshot` | no | A snapshot token (§3.3) to read or preview against |
| `edit` or `batch` | `preview`, `submit` | One edit (§4) or one batch (§4.7) |
| `branch` | no | `read`, `preview`, `submit` on a live note: the id of a branch (§8.10) to read or edit instead of the live text |

Each operation adds its own members, given with it below (`target`, `include` and `view` for `read`; `scope`,
`entries` and `min_freshness` for `snapshot`; `include_bytes` for `preview`; `on_unowned`, `bind_preview`, `run` and
`flush` for `submit`; the live requests' members in §8).

The **principal** is who the surface authenticated (a token, an SSH key, a session); the actor is who the request
says acted. On a local CLI or a level-1 script the principal is the operating-system user ([Core r17 §11.3](../engine/core-r17.md)).

### 3.2 `read`

`read` returns one file as a **record document**. It never writes: no defaults, ids, headers or index entries are
written to disk, and no file is created (mdbase Chapter 12, "Read").

```json
{"pkf_ops": 1, "op": "read",
 "target": {"path": "Projects/Roof.md"},
 "include": ["properties", "effective", "body", "sections", "document"]}
```

`include` selects optional members; `properties`, `raw_hash` and the header state are always returned.

```json
{"pkf_ops": 1, "op": "read", "valid": true, "outcome": "applied",
 "result": {
   "path": "Projects/Roof.md",
   "kind": "note",
   "size": 151,
   "raw_hash": "sha256:4be1…c07a",
   "content_hash": "sha256:91d0…5e22",
   "instance": "dev=16777231;ino=48113377;birth=1765357200.112",
   "id": "pk_q3m7c2xw5kaxrt2bn4dz",
   "type": "project",
   "header": {"present": true, "writable": true, "boundary": "exact", "diagnostics": []},
   "properties": {"type": "project", "id": "pk_q3m7c2xw5kaxrt2bn4dz", "status": "active",
                  "tags": ["home", "renovation"], "budget": {"n": "12500"}},
   "effective": {"type": "project", "id": "pk_q3m7c2xw5kaxrt2bn4dz", "status": "active",
                 "tags": ["home", "renovation"], "budget": {"n": "12500"}},
   "body": "# Roof\n\n## Log\n- 2026-12-01 Quote from Kovács\n",
   "sections": [{"path": ["Roof"], "level": 1, "line": 8},
                {"path": ["Roof", "Log"], "level": 2, "line": 10,
                 "span_hash": "sha256:0b6e…a913"}],
   "document": {"text": "---\ntype: project\nid: pk_q3m7c2xw5kaxrt2bn4dz\nstatus: active\ntags: [home, renovation]\nbudget: 12500\n---\n# Roof\n\n## Log\n- 2026-12-01 Quote from Kovács\n"}
 },
 "diagnostics": []}
```

- `raw_hash` is what a later edit names as its base. `content_hash` is for change detection and citations; it never
  authorizes a write ([Files §7](pkf-0.17-files.md)).
- `instance` is opaque host evidence of which file this is ([Files §7.4](pkf-0.17-files.md)); a caller passes it
  back unchanged in `base.instance`. It is `null` where the host cannot tell.
- `properties` are the **persisted** values; `effective` adds displayed defaults when `types` is active; a
  `projected` member (values as the JSON Schema projection types them) is returned on request
  ([Types §5](pkf-0.16-types.md)). A displayed default never activates behaviour.
- `header.writable` is false when Files reports a diagnostic that makes the header read-only; `header.boundary` is
  `exact`, `none` (no header) or `disputed` (`fence-disputed`, [Files §6.1, App. H](pkf-0.17-files.md)).
- `sections[].span_hash` is the raw hash of the exact bytes of the section's own text (§4.4) and is what a
  `replace_section` edit names as its precondition.
- `document` is the exact source. A writer that cannot return exact bytes (a store that kept only decoded values)
  MUST refuse `include: ["document"]` with `request-invalid` rather than reconstruct them. In the database encoding
  a note's bytes are its stored `contents` row and an asset's are its bucket object ([Storage §5](pkf-0.17-storage.md)),
  so this never happens there.
- An asset is read with the same request; its result has `kind: "asset"`, `raw_hash`, `size`, and `document` as
  bytes when asked, and no header members.
- A target a scope withholds (§5.6) returns `refused` with `not-permitted`, never a hint of what it holds.

**Reading a live note.** With `live-session`, a read of a note that has a live document (§8.2) takes the member
`view`: `"live"` (the default) or `"flushed"`.

- `view: "live"` returns the document's **current text** at the session writer: `document` is that text, `raw_hash`
  is the SHA-256 of its UTF-8 bytes (what the note's file would hold if it were flushed now), `content_hash`,
  `properties`, `body` and `sections` are read from those bytes by Files, and `instance` is `live:` followed by the
  document's URL. This is what an edit computed now will be applied to (§8.6).
- `view: "flushed"` returns the bytes the store holds, exactly as without a session, and `instance` is the store's.
- Both add a `live` member:

```json
"live": {"document": "automerge:2pWqH8YbXk3sJ5mTcVf9rLzN4dA",
         "state": "open", "participants": 2,
         "heads": ["0b8e4c…a1f2", "9d13f7…44c0"],
         "flushed": {"raw_hash": "sha256:4be1…c07a", "heads": ["5c20aa…19be"], "at": "2026-12-10T09:14:01Z"},
         "ahead": true, "header": "readable", "branches": 1}
```

  `heads` is the state the returned text was read at (for `view: "flushed"`, the flushed heads); `flushed` is the
  last flush (§8.7); `ahead` is true when the live text differs from the flushed bytes; `header` is `readable`, or
  `merge-invalid` while `header-merge-invalid` holds structured edits (§8.8); `branches` counts the open branches the
  caller may see (§8.10). A watcher's scope (§8.5) is enough to read.
- A note without a live document returns no `live` member, and `view` is ignored.

### 3.3 `snapshot`

`snapshot` pins a consistent read view so that a caller can read several files and compute a batch from one state.

```json
{"pkf_ops": 1, "op": "snapshot", "scope": {"folders": ["Projects/"]}, "entries": true,
 "min_freshness": "2026-12-10T09:14:00Z"}
```

```json
{"pkf_ops": 1, "op": "snapshot", "valid": true, "outcome": "applied",
 "result": {"token": "snap-6vq4kd2m", "store": "folder", "kind": "observed", "complete": true,
            "taken": "2026-12-10T09:14:03Z", "watermark": "fsevents:8812731",
            "tree_hash": null,
            "entries": [{"path": "Projects/Roof.md", "kind": "f", "size": 151, "raw_hash": "sha256:4be1…c07a"}]},
 "diagnostics": []}
```

- **What a snapshot guarantees depends on the store**, and `describe` says which (§3.7):
  - `exact` (the database encoding): the snapshot is one published head and its manifest
    ([Storage §5](pkf-0.17-storage.md)); every `read` under its token returns the bytes of that manifest, and
    `tree_hash` is its tree hash.
  - `observed` (the folder encoding): the snapshot is an inventory with the raw hash observed for each entry. A
    `read` under its token returns the current bytes and adds `snapshot-moved` when their raw hash differs from the
    snapshot's entry. A folder cannot be read at a past instant.
- `min_freshness` waits until the writer's inventory of the scope is newer than that time, or fails `held` with
  `target-unavailable` at the request's deadline ([Core r17 §4.7](../engine/core-r17.md)).
- `complete: false` means some entries were placeholders or unreadable; they are listed with `"available": false`.
- A preview or submit that names a snapshot computes nothing from it at commit: commit always checks the live
  bytes (§5). The snapshot only says what the caller read.
- During a partial plan, a snapshot shows only the committed steps, and names the plan and its state.
- Snapshots are optional at level 1.
- **Live notes in a snapshot** appear with their **flushed** bytes: a snapshot is a state of the store, and live
  changes not yet flushed are not in the store. Their entries carry `"live_ahead": true` when the live text differs.
  A caller that needs the live state reads with `view: "live"`; a caller that needs it in the store submits with
  `flush: "wait"` (§3.5) or takes the snapshot after a flush.

### 3.4 `preview`

`preview` is a dry run of `submit`: it takes the same `edit` or `batch`, runs every check that can run now, renders
every postimage, and **changes nothing**: no file, no index entry, no id, no proposal, no receipt (mdbase's
`dry_run: true`).

```json
{"pkf_ops": 1, "op": "preview", "actor": "agent:claude-fable-5.2",
 "edit": {"kind": "update",
          "target": {"id": "pk_q3m7c2xw5kaxrt2bn4dz", "path": "Projects/Roof.md"},
          "base": {"raw_hash": "sha256:4be1…c07a"},
          "patch": {"status": "done"}, "prior": {"status": "active"},
          "body_edits": [{"op": "append_section", "section": ["Roof", "Log"],
                          "text": "- 2026-12-10 Signed off\n"}]},
 "include_bytes": true}
```

```json
{"pkf_ops": 1, "op": "preview", "valid": true, "outcome": "proposed",
 "result": {
   "preview_token": "pv-3kq7d2mzx5wb4cna",
   "resolved": {"kind": "update",
                "target": {"id": "pk_q3m7c2xw5kaxrt2bn4dz", "path": "Projects/Roof.md"},
                "base": {"raw_hash": "sha256:4be1…c07a"},
                "patch": {"status": "done"}, "prior": {"status": "active"},
                "body_edits": [{"op": "append_section", "section": ["Roof", "Log"],
                                "text": "- 2026-12-10 Signed off\n"}]},
   "steps": [{
     "id": "s1", "outcome": "applied", "rebaseable": true,
     "target": {"path": "Projects/Roof.md", "id": "pk_q3m7c2xw5kaxrt2bn4dz"},
     "pre": {"raw_hash": "sha256:4be1…c07a"},
     "post": {"raw_hash": "sha256:d27a…19f0", "size": 173,
              "bytes": {"text": "---\ntype: project\nid: pk_q3m7c2xw5kaxrt2bn4dz\nstatus: done\ntags: [home, renovation]\nbudget: 12500\n---\n# Roof\n\n## Log\n- 2026-12-01 Quote from Kovács\n- 2026-12-10 Signed off\n"}},
     "diff": "--- a/Projects/Roof.md\n+++ b/Projects/Roof.md\n@@ -1,7 +1,7 @@\n ---\n type: project\n id: pk_q3m7c2xw5kaxrt2bn4dz\n-status: active\n+status: done\n tags: [home, renovation]\n budget: 12500\n ---\n@@ -9,3 +9,4 @@\n \n ## Log\n - 2026-12-01 Quote from Kovács\n+- 2026-12-10 Signed off\n",
     "checks": {"target": "ok", "bytes": "ok", "owner": "unknown"},
     "diagnostics": [{"code": "owner-unknown", "severity": "warning", "effect": "hold",
                      "part": "operations", "step": "s1",
                      "message": "Obsidian has this vault open and its bridge did not answer; a submit now would be proposed."}]
   }]
 },
 "diagnostics": [{"code": "owner-unknown", "severity": "warning", "effect": "hold",
                  "part": "operations", "step": "s1",
                  "message": "Obsidian has this vault open and its bridge did not answer; a submit now would be proposed."}]}
```

- **Exact bytes.** Each step's `post` names the postimage's raw hash and size; with `include_bytes: true` it carries
  the bytes. The bytes are authoritative; `diff` (a unified diff with three lines of context, `a/` and `b/`
  prefixes, and `\ No newline at end of file` where it applies) is for people and is omitted for non-text files.
- **`resolved`** is the request with every value the writer generated filled in: minted ids, the final path of a
  create, template values, the captured time used for `{{date}}`-style placeholders ([Types §7](pkf-0.16-types.md)),
  and the reference rewrites of a rename. Submitting `resolved` produces the previewed bytes if nothing changed.
- **`checks`** gives, per step, `ok`, `failed` or `unknown` for target, bytes and owner as they stand now; a
  preview never waits for an owner.
- **The envelope's `outcome`** is the outcome a submit would have now, the owner check included. A step's `outcome`
  is what that step would do if the owner check passed.
- **`preview_token`** is `pv-` and the first 16 lowercase base32 characters (RFC 4648, no padding) of SHA-256 over
  the canonical JSON of `{"resolved": …, "posts": [[step id, post raw hash], …]}`. A submit that carries
  `bind_preview` with this token MUST write exactly these postimages (§3.5).
- A preview of a request that would be refused returns `valid: false`, `outcome: "refused"` and the blocking
  diagnostics, exactly as the submit would.
- A preview of a rename returns the predicted `references_updated` and `references_left` (§4.5).
- **On a live note** (§8.6) a preview computes the step on the document's text at its current heads, or at the heads
  the base names. `pre` and `post` then carry `heads` beside `raw_hash`: `post` is the text the document would hold
  right after the change, before any concurrent change merges with it. The preview token is computed over the same
  object, so it binds those heads too. A preview of a whole-body or whole-file replacement reports `merge-coarse`
  (§8.6).

### 3.5 `submit`

`submit` asks the writer to commit an edit or a batch.

```json
{"pkf_ops": 1, "op": "submit", "request_id": "fable-2026-12-10-0007",
 "actor": "agent:claude-fable-5.2", "deadline": "2026-12-10T09:20:00Z",
 "on_unowned": "propose", "run": "run-8z2k",
 "edit": {"kind": "update",
          "target": {"id": "pk_q3m7c2xw5kaxrt2bn4dz", "path": "Projects/Roof.md"},
          "base": {"raw_hash": "sha256:4be1…c07a"},
          "patch": {"status": "done"}, "prior": {"status": "active"}}}
```

| Member | Meaning |
|---|---|
| `request_id` | Idempotency key (below) |
| `deadline` | If the writer has not begun committing by this time, the request is `refused` with `deadline-expired`. A held step that has not committed by the deadline is re-decided then: `refused`, `deadline-expired`, unless it became a proposal. Level 2 requires it; a level-1 writer that receives it honours it |
| `on_unowned` | What to do when the owner check cannot be established (§5.4): `propose` (default at level 2; `proposed` with `owner-unknown`), `wait` (`held` with `owner-unknown` until an owner registers or the deadline passes, then re-decided) or `refuse` (`refused` with `owner-required`). A level-1 writer without proposals always refuses |
| `bind_preview` | A preview token. Every step's postimage at commit MUST equal the previewed one; otherwise that step is `contested` with `preview-stale`. Binding a preview turns off rebasing for that request: a person approved those bytes |
| `run` | Optional run id grouping this submission's receipts with others (§7.11) |
| `flush` | Live notes only (§8.7): `"pending"` (default: return when the edit is merged into the live document) or `"wait"` (return when the flush that contains it has committed, or at the deadline with `flush: "pending"` and `flush-held` when it has not). Ignored for a note that is not live |

**Idempotency.** A level-2 writer keys every submission by `(principal, vault, request_id)` and its **request hash**:
SHA-256 of the canonical JSON of the request without `deadline`.
- The first time a key is seen, the writer journals the request before any mutation (§7.2).
- The same key with the same request hash returns the recorded envelope, with `"replayed": true` in `result`; it
  never runs the request again. If the request is still running, it returns its current state (`held` with
  `effect-in-progress` while it runs), and the caller asks again with `status`.
- The same key with a different request hash is `refused` with `idempotency-conflict`.
- The writer keeps a key and its receipt for at least the receipt retention it states in `describe`, never less than
  7 days.

**Acknowledgement.** A writer journals the outcome before it returns it. A connection that drops after the writer
received a request leaves the caller unsure; the caller calls `status` with the same request id, or resubmits the
identical request. Both are safe.

The result of a submit is the envelope of §10 with `outcome` and, per step, the postimage raw hash, the checks made,
and the record document of each written file derived from the bytes actually persisted (never from the request).

**On a live note** a step that was merged into the live document is `applied` with `"flush": "pending"`, and its
`post` names the text right after the change (`raw_hash` and `heads`); the record document is derived from that
text. When the step's change is already in a committed flush (a forced flush, `flush: "wait"`, or a flush that ran
first), the step has `"flush": "done"` and a `flushed` member with the flush's raw hash, heads, time and receipt id
(§8.7). The envelope's `result.flush` is `pending` if any step's flush is pending, `done` if every live step's is,
and absent when no step touched a live note.

### 3.6 `status`

`status` returns the current outcome of an earlier submission, or of a proposal.

```json
{"pkf_ops": 1, "op": "status", "request_id": "fable-2026-12-10-0007"}
{"pkf_ops": 1, "op": "status", "proposal": "pkp-7tq2mzk4hxw3bd5nc6ra2yjv4e"}
```

- By `request_id`: the receipt (§6.7), whose outcome may have moved on since the submit returned (a `held` step
  applied; a proposal it made was accepted). If the writer has no record of the id, the result is `refused` with
  `request-unknown`: the request never reached the journal, or its receipt passed retention. Because a writer
  journals a request before mutating anything, `request-unknown` within the retention period means nothing was
  written for it; the caller may submit it again.
- By `proposal`: the proposal's state and its outcome records (§6.6). A `status` for a proposal the writer cannot
  find is `refused` with `proposal-unknown`.
- **Flushes.** For a request that touched a live note, `status` reports each live step's `flush` (`pending` or
  `done`) and, once done, its `flushed` member: the **raw hash of the flushed bytes** that first contained the step's
  change, the flush's heads, time and receipt id (§8.7). The outcome does not change when the flush happens: the
  step was `applied` when it was merged. A step whose change was carried into a retired document's proposal reports
  that proposal (§8.4).
- At level 1, `status` carries the original request instead of an id, and re-reads (§2.5).

### 3.7 `describe`

`describe` tells a caller what this writer can promise for this vault, now.

```json
{"pkf_ops": 1, "op": "describe", "valid": true, "outcome": "applied",
 "result": {
   "implementation": {"name": "plainkeep-core", "version": "0.17.0"},
   "claims": [{"claim": "checked-write", "part": "operations 0.17", "level": 2}],
   "store": "folder", "snapshot": "observed", "atomicity": "compensating",
   "durability": "durable", "rebase": true,
   "proposals": {"write": true, "apply": true, "applier": true},
   "rename_refs": "plan",
   "validation": "error",
   "owner": {"kind": "bridge", "state": "live", "term": 41},
   "receipt_retention_days": 30,
   "max_request_bytes": 8388608,
   "live": null
 },
 "diagnostics": []}
```

| Member | Values |
|---|---|
| `store` | `folder` or `database` ([Storage §§4–5](pkf-0.17-storage.md)) |
| `snapshot` | `exact`, `observed` or `none` (§3.3) |
| `atomicity` | `store` (an atomic batch publishes in one step: one database transaction that advances the head, §7.4) or `compensating` (an atomic batch that fails part way reverts its own earlier steps through checked writes, §4.7) |
| `durability` | `durable` or `written` (a phone, FAT32 and exFAT volumes: a kill loses nothing written, power loss may; §7.3) |
| `owner.state` | `live`, `self` (this writer is the owner), `none` (no owner registered: a level-2 writer may take the lease) or `unknown` |
| `rename_refs` | `plan`, `sequence` (§2.6), `host` (the host rewrites links, §4.5) or `none` |
| `live` | `null` without the `live-session` claim. Otherwise an object: `{"flush_idle_ms": 2000, "flush_max_ms": 30000, "max_bytes": 2097152, "sync": "<the automerge-repo WebSocket endpoint>", "branches": true, "index_units": "<the units the service's Automerge build counts text in, §8.6>"}` |

---

## 4. Edits: create, update, rebaseable narrow edits, rename, delete, batch

The edit vocabulary is mdbase's (Chapter 12, "Operations"): `create`, `update` with `patch`, `unset`, `add`,
`remove`, `body_edits`, `body` and `document`, `rename` with `references_updated`, `delete`, and `batch`. PKF adds
what its checks need: a mandatory base, the prior values that make a narrow edit rebaseable, section edits, and
dependent steps. §10.4 lists the differences.

### 4.1 Targets, bases and paths

**Target.** Every edit except `create` names its target in one of these forms:

```json
{"path": "Projects/Roof.md"}
{"id": "pk_q3m7c2xw5kaxrt2bn4dz"}
{"id": "pk_q3m7c2xw5kaxrt2bn4dz", "path": "Projects/Roof.md"}
{"link": "[[Roof]]", "from": "Daily/2026-12-10.md"}
```

- A **path** names a file for this one operation ([Files §12.1](pkf-0.17-files.md)).
- An **id** names a record durably; the writer finds the file whose current readable header carries it. With both,
  they MUST agree at commit, or the step is `contested` with `target-changed`.
- A **link** is resolved with Files `target` from the note `from` ([Files §9.3](pkf-0.17-files.md)). `ambiguous`
  is `refused` with `target-ambiguous` and the candidates; `missing` is `target-missing`. A writer MUST NOT resolve
  a write target with `navigate`, the host's choice: Obsidian's choice among ties changes per launch.
- `instance`, when the caller has it from `read`, is passed in the base (below), not in the target.

**Base.** Every edit carries the evidence of what it was computed from:

| Form | Used by | Meaning at commit |
|---|---|---|
| `{"raw_hash": "sha256:…", "instance": "…"}` | `update`, `rename`, `delete` | The exact bytes read (the byte precondition, [Files §7.4](pkf-0.17-files.md)); `instance` is optional and is checked when present and the host can tell |
| `{"absent": true}` | `create` | The destination is free: no entry with its collision key ([Files §8.2](pkf-0.17-files.md)) |
| `{"from_step": "s1"}` | a step in a plan (§4.7) | The postimage of step `s1` of the same plan, as that step actually wrote it |
| `{"raw_hash": "sha256:…", "heads": [...]}` | any edit of a live note (§8.6) | The text of the live document at those heads, whose UTF-8 bytes have that raw hash. `heads` is optional; without it the session writer finds a state with that raw hash as §8.6 says |

A base is required. A semantic revision, a content hash, an mtime or a unique old-text match is not a base: none
proves that the same file and the same bytes are still there ([Files §7](pkf-0.17-files.md); §5.3).

**Paths a writer may write.** A destination or target path is `refused` with `path-unsafe` when it:
- is not in the form of §1.5, escapes the vault, or passes through a symbolic link, a reparse point or a mount onto
  another volume ([Files App. L7](pkf-0.17-files.md));
- has a component starting with a dot (`.obsidian/`, `.trash/`, `.git/`, `.plainkeep/`), except a level-1 delete's
  own move into `.trash/` (§2.3);
- matches the manifest's `ignore` globs: ignored paths are excluded from every plainkeep write
  ([Files §3.3](pkf-0.17-files.md));
- is a scratch name ([Files §3.3](pkf-0.17-files.md)), including this part's `.<name>.pkf-<hex>.tmp`;
- lies under `plainkeep/` at a path no enabled feature defines. Paths that are defined have their own rules: the
  manifest changes only by activation ([Files §4](pkf-0.17-files.md)); type notes and the library lock change by
  proposal unless the actor holds `apply` on `types/` ([Types §9](pkf-0.16-types.md), [Core r17 §6.2](../engine/core-r17.md));
  proposal files are written only as §6 says;
- is not portable for a new name ([Files §8.1](pkf-0.17-files.md)): a create or rename destination that the writer
  names itself MUST be portable; an explicit non-portable destination is refused with the Files diagnostic.

A write that renames, moves or deletes a **bundle**, or edits one of its members, is `proposed` with
`bundle-read-only`: bundles are read-only until the writable-bundles capability ships
([Types §8](pkf-0.16-types.md), [Capabilities §4](pkf-0.17-capabilities.md)). A bundle member is never live (§8.3).

### 4.2 `create`

```json
{"kind": "create",
 "type": "project",
 "title": "Kitchen renovation",
 "properties": {"budget": {"n": "18000"}, "tags": ["home"]},
 "body": "Start after the roof.\n",
 "base": {"absent": true}}
```

| Member | Meaning |
|---|---|
| `type` | The type to create, by name. Never inferred from a folder or a path ([Suite §1](pkf-0.17.md), rule 3) |
| `title` | The note's title; the file name comes from it and the type's `name_format` ([Types §7](pkf-0.16-types.md), [Files §8.3](pkf-0.17-files.md)) |
| `path` | An explicit path instead of a generated one. If its collision key is taken: `refused`, `destination-occupied` |
| `folder` | An explicit folder with a generated name |
| `properties` | Header values supplied by the caller, in the value shapes of §1.5 |
| `body` | Body text after the template's body, or the whole body when the type has no template |
| `document` | The exact bytes of the whole file instead of `properties` and `body` (bytes object, §1.5). Written as given; Files reads them for validation |
| `id` | `"mint"` (a fresh random id), an explicit `pk_…` id, or `{"claim": "system:id"}` for a derived id ([Files §12.4](pkf-0.17-files.md)). Omitted: an id only when the type requires one |

Without `type`, a create makes a plain note: at `path`, or in the folder the person's settings put new notes, named
by `title`.

**The create pipeline.** A writer creates in this order, which fixes every value before the path and every path
before the links:
1. **Select the type** from `type` only.
2. **Build the header**: the template's header ([Types §7](pkf-0.16-types.md)), then `properties`, then the type's
   defaults and the status of its creation order ([Types §5](pkf-0.16-types.md)): an explicit valid status wins; a
   caller-supplied `null` gives the first applicable status; an omitted status gives the type's default, otherwise
   the first applicable status.
3. **Assign the id** when the type has `ids: required` or the request names one: explicit, then a named claim, then
   `claim-required` if `external_ids` is present without a claim, otherwise a fresh random id
   ([Files §12.4](pkf-0.17-files.md)). An explicit id already carried by another readable header is `refused` with
   `id-in-use`. An id namespace that is not active needs the activation preview first: `held` with
   `activation-required` ([Files §4](pkf-0.17-files.md)).
4. **Resolve scalar values and the kind, then allocate the final path**: the explicit path, or the type's `folder`
   and `name_format` with the values from step 2, made portable and free ([Files §8.3](pkf-0.17-files.md)).
5. **Verify links at the final path.** Typed relations are resolved with Files `target` from the final path, so a
   relative link means what it will mean in the written file.
6. **Render** the canonical serialisation ([Files §13.2](pkf-0.17-files.md)): key order from the template, then the
   type's property order, then insertion order; block lists for non-empty lists, `[]` for empty ones; the quoting of
   [Files App. H](pkf-0.17-files.md); LF line endings; exactly one final newline; exact `---` fences. A `document`
   create skips this step.
7. **Validate** what the note introduces (§5.5).
8. **Commit** with a free-destination check and no-replace placement (§§2.3, 7.3).
9. **Verify** by re-reading: the raw hash equals the rendered bytes', and the note's typed links reach their
   intended targets.

A create never inserts a body rewrite of another note. If the new name makes an existing bare link in another note
ambiguous or changes what it resolves to, the result reports those links (Files `became-ambiguous`) and a repair is
offered as a separate request ([Files §13.2](pkf-0.17-files.md)).

The result carries the final `path`, the `raw_hash`, the minted `id` if any, and the record document.

### 4.3 `update`

```json
{"kind": "update",
 "target": {"id": "pk_q3m7c2xw5kaxrt2bn4dz", "path": "Projects/Roof.md"},
 "base": {"raw_hash": "sha256:4be1…c07a"},
 "patch": {"status": "done", "finished": "2026-12-10"},
 "prior": {"status": "active", "finished": {"$absent": true}},
 "unset": ["waiting_on"],
 "add": {"tags": ["done-2026"]},
 "remove": {"tags": ["renovation"]},
 "body_edits": [{"op": "append_section", "section": ["Roof", "Log"], "text": "- 2026-12-10 Signed off\n"}]}
```

| Member | Meaning |
|---|---|
| `patch` | Map of top-level keys to new values. A key is replaced in place or appended; `null` writes an explicit null (`key:`) |
| `prior` | The value the caller read for **every** key in `patch` and `unset`, or `{"$absent": true}`. Required; it is the key's own precondition (§4.4) |
| `unset` | List of top-level keys to remove. Removing a key that is absent is not an error when its prior is `$absent` |
| `add` | Map of keys to lists of items to add to that key's list: each item not already present is appended in request order; an absent or null key becomes a list |
| `remove` | Map of keys to lists of items to remove: every item equal to a listed item is removed; removing from an absent key or an absent item changes nothing; a list emptied stays as `[]` |
| `body_edits` | Ordered list of body edits (below) |
| `body` | The whole new body (text). Replaces everything after the header's closing fence, or the whole file when there is no header |
| `document` | The whole new file (bytes object). Written exactly as given |
| `assign_id` | `true`: write a fresh random id into a note that has none (the id step of §7.1). A note that already has an id keeps it, nothing is written, and the edit is `applied` with `already: true`. An id namespace that is not active is `held` with `activation-required` ([Files §4](pkf-0.17-files.md)) |

**Values.** Values follow §1.5 and are written by [Files App. H](pkf-0.17-files.md): an edited key's lines are
replaced in place, a new key is appended after the last entry in block style, a removed key's lines are deleted,
and every other byte (other entries with their comments, quoting and position, the fences, the BOM, the line endings
and the body) is kept. A changed list **keeps its existing flow or block style**; it falls back to block style only
when an item cannot be written safely in flow, and the preview says so (Files `list-style-fallback`). A value
outside the PKF value model (a map, a nested structure), or a `patch` or `unset` of a key whose current value is
`$unsupported`, is `refused` with `value-not-writable`: unsupported values are kept byte for byte and changed only
by a `document` replacement.

**Equality.** `prior`, `add`, `remove` and the already-present test compare values by the Files value model: exact
decimal equality for numbers (`12.50` equals `12.5`), code-point equality for text (no normalization, no case
folding), booleans, null, and lists element by element. Two spellings of one link (`[[Roof]]`, `[[Projects/Roof]]`)
are different text; a caller that adds a link SHOULD use the spelling already in the list.

**Lists from text.** When the current value of an `add` or `remove` key is text and the key is `tags`, `aliases` or
`cssclasses`, or a list-valued property of the record's active type, it is read as a one-item list (as Obsidian
reads it) and the result is written as a block list. Any other non-list current value fails the key's precondition.

**Body edits.** Each entry has an `op`:

| `op` | Members | Effect |
|---|---|---|
| `append` | `text` | Inserts `text` after the body's last line |
| `append_section` | `section`, `text`, `if_missing` | Inserts `text` after the last non-blank line of the section's own text: before the next heading of any level, so a blank line before that heading stays. `if_missing`: `refuse` (default) or `create`, which appends a heading of level `level` (default 2) with the last name of `section` at the end of the body, then the text |
| `replace_section` | `section`, `prior_span`, `text` | Replaces the section's own text (the lines after its heading up to the next heading of any level; the heading line stays) with `text`. `prior_span` is the `span_hash` that `read` returned |
| `replace_range` | `start`, `end`, `text`, with the update's `body_base` | Replaces the base body's text from `start` up to, not including, `end`. Offsets count Unicode scalar values from the start of the base body (mdbase). `body_base` is `sha256:` of the base body's exact UTF-8 bytes; it MUST agree with the update's `base` |

- `section` is a heading path: the names of the section and, optionally, its ancestors in order, matched by
  [Files §11](pkf-0.17-files.md) (NFC, collapsed whitespace, the pinned case fold; ATX headings outside code only).
  No match is `section-not-found`; more than one is `section-ambiguous`.
- **Inserted text** gets a final line ending if it has none. Its line endings are converted to the file's style:
  the style of the file's first line ending, LF when it has none. If the line before the insertion point has no line
  ending (end of file), one in the file's style is added first.
- Entries are applied in order; `replace_range` entries are sorted by `start`, do not overlap, and refer to the base
  body, not to the body after earlier edits.
- Section edits honour the type's behaviour keys ([Types §9](pkf-0.16-types.md)): appending lines to an
  `append_only` section is allowed; replacing or removing lines there is `refused` with Types' `append-only-changed`;
  an edit of a frozen key or section is `held` with Types' freeze diagnostic until an explicit, checked unfreeze.

**Combination rules.** These are `refused` before anything is read, with `edit-overlap`: a key in both `patch`
and `unset`; a key in `add` or `remove` that is also in `patch` or `unset`; one item in both `add` and `remove` for
one key; an `add` or `remove` value that is not a list; `body_edits` together with `body` or `document`; `document`
together with any other member; two section edits on one section; overlapping or unsorted `replace_range` entries.
`replace_range` outside the base body, or a `body_base` that does not match, is `body-range-invalid`. A `prior`
missing for a key in `patch` or `unset` is `request-invalid`.

**Header state.** An edit of the header on a note whose header Files makes read-only (an unreadable header,
`duplicate-key`, or any other diagnostic [Files App. H](pkf-0.17-files.md) lists as making the header read-only) is
`held` with `header-read-only`, naming the Files diagnostic. A body edit is held only when the boundary between
header and body is disputed (`fence-disputed`): `held` with `boundary-disputed`. Both clear when the file is fixed.
A `document` replacement is allowed in both cases, with its whole-file base. On a live note whose header a merge
made unreadable, every structured edit is held with `header-merge-invalid` instead (§8.8).

**Retype.** Changing `type` is an ordinary `patch` of one key ([Files §13.4](pkf-0.17-files.md)): the note is
validated against the new type, a kind or status the new type does not allow is reported, not dropped, and nothing
moves. A record with an active freeze is `held` ([Types §9](pkf-0.16-types.md)).

### 4.4 Rebaseable narrow edits

A whole-file byte precondition fails whenever anything else in the file changed: an agent's `status: done` is
refused because Obsidian autosaved the person's typing in the body a second earlier. A **rebaseable** edit says
exactly what it changes and carries its own precondition, so the writer can apply it to fresh bytes and still never
overwrite a change it did not see.

| Edit | Its own precondition (checked against the fresh bytes) | Already satisfied when |
|---|---|---|
| `patch` of key `K` | `K`'s current value equals `prior[K]` (or `K` is absent and `prior[K]` is `$absent`) | `K`'s current value equals the new value |
| `unset` of key `K` | `K`'s current value equals `prior[K]` | `K` is absent |
| `add` to key `K` | `K` is absent, null, a list, or text read as a list (§4.3) | every item is present |
| `remove` from key `K` | as `add` | no listed item is present |
| `append` (body) | the header/body boundary is not disputed | — |
| `append_section` | exactly one section matches `section` (or none, with `if_missing: create`) | — |
| `replace_section` | exactly one section matches, and the raw hash of its own text's exact bytes equals `prior_span` | the section's own text equals `text` after line-ending conversion |
| reference rewrite (a step a rename creates, §4.5) | each occurrence it rewrites still resolves with Files `target` to the renamed record, and no other occurrence of the old or new name changed what it resolves to | the occurrence already has its new spelling |

**Not rebaseable:** `body`, `document`, `replace_range`, `delete`, `rename` (its own move), `create` (its base is
`absent`, which is checked as it is), and `assign_id`. These keep the whole-file raw-hash precondition: if the bytes
changed, the step is `contested` with `precondition-failed`.

An update is rebaseable only when every member it uses is rebaseable. A mixed update is not rebaseable; a caller
that wants the rebaseable half to survive concurrent typing splits it into two requests.

**The rebase algorithm.** At commit, under the owner, for an update whose base raw hash is `b`:

```
1. Read the target's current bytes F, its instance, and its header; hF = sha256(F).
2. Check the target (§5.2) on F: same id, same instance where the host can tell, path still allowed.
3. If hF == b: compute N from F; go to 6.
4. If the update is not rebaseable: contested, precondition-failed (report hF).
5. Rebase: if a header edit meets a read-only header, held (header-read-only); if a body edit meets a
   disputed boundary, held (boundary-disputed). For each edit, if it is already satisfied on F, drop it;
   else check its own precondition on F (failure: contested, self-precondition-failed, naming the key or
   section and its current value). Compute N by applying the remaining edits to F with Files App. H.
6. Validate what N introduces against F (§5.5); a blocking fault refuses.
7. Publish N with the byte check on F, in the same step: the store's compare-and-swap replaces the target
   only if its bytes are still F (raw hash hF, and instance where the host can tell). Under a host, the
   check runs inside the host's own transaction (§5.4).
8. If step 7 finds the bytes changed again: repeat from 1, at most 3 attempts in all, within the deadline;
   then contested, rebase-exhausted.
9. Journal the fresh precondition hF and the postimage before acknowledging (level 2); report
   "rebased": true, the base b, the fresh hF and the postimage.
```

- The byte check is never skipped: a rebase moves the precondition from the caller's bytes to the fresh bytes the
  writer just read, inside the same commit. Target and owner checks are unchanged.
- If every edit is already satisfied, the result is `applied` with `already: true` and nothing is written.
- A request that binds a preview (§3.5) is never rebased: the person approved exact bytes.
- A level-1 writer runs the same algorithm in §2.3 steps 3–8.
- **On a live note** the session writer runs steps 2–6 on the document's current text instead of the store's bytes,
  and step 7 is replaced: the postimage is applied to the document as splices, not published to the store, so it
  cannot lose a race and step 8 never repeats. Edits that are not rebaseable are computed on the base's own state of
  the document and merged (§8.6).

**What the caller sees.** A rebased step reports both hashes, so the caller knows its edit landed on bytes it never
read:

```json
{"id": "s1", "outcome": "applied", "rebased": true,
 "pre": {"raw_hash": "sha256:4be1…c07a"}, "fresh": {"raw_hash": "sha256:77c3…02bd"},
 "post": {"raw_hash": "sha256:e019…6a4c"}}
```

### 4.5 `rename`

```json
{"kind": "rename",
 "target": {"id": "pk_q3m7c2xw5kaxrt2bn4dz", "path": "Projects/Roof.md"},
 "base": {"raw_hash": "sha256:4be1…c07a"},
 "to": "Archive/2026/Roof.md",
 "update_refs": true,
 "accept_broken": []}
```

`rename` moves one file to `to` (a rename and a move are one edit). Its rules:
- **Destination.** `to` follows §4.1. If its collision key is taken by another entry: `refused`,
  `destination-occupied`. If the collision key is the source's own, the edit only respells the name (case or
  normalization) and is not a collision.
- **Identity.** A note's `id` survives every rename. No alias is added ([Files §13.5](pkf-0.17-files.md)).
- **Which links are rewritten** with `update_refs: true`: every link occurrence (body and header) that, before the
  rename, resolves with Files `target` to the renamed file, and would not after. A link that is ambiguous,
  unresolved, or resolves to another note is never rewritten. A rewritten link keeps its form (wikilink or Markdown
  link), alias and fragment, and is spelled as [Files §9.4](pkf-0.17-files.md) says (the shortest unambiguous form
  for a wikilink, as Obsidian writes it; a relative path for a Markdown link).
- **Each referring file is a step** with its own base, and that step is a rebaseable reference rewrite (§4.4).
- **Not covered.** `.base` files (Obsidian does not rewrite them), canvases and Excalidraw files outside the host,
  and links that are not rewritten for any reason above are listed in `references_left` with a reason; nothing is
  rewritten in them. A later request can repair them.
- **Who renames.** While a host owns the vault, the host renames:
  - with Obsidian open and *Automatically update internal links* on, the writer asks the bridge to rename through
    Obsidian (`FileManager.renameFile`), with the target and the exact base checked at the host commit. Obsidian
    owns the inbound rewrites; the writer waits until the host's writes settle ([Hosts §2](pkf-0.17-hosts.md):
    the new path appears in Obsidian's resolved links and no file was written for 600 ms) and reports what the host
    rewrote in `references_updated` with `"by": "host"`, then lists what it left;
  - with link updates off, Obsidian would stop at its *Update links?* dialog and queue every later rename behind it:
    the rename is `proposed` with `link-updates-off`;
  - if the host cannot make the commit check, the rename is `proposed` with `owner-unknown`.
- **Headless**, under a verified owner, the writer moves the file and rewrites the links itself, as a plan (§7),
  then re-reads every touched file and verifies (§7.2, step 9).
- `update_refs: false` moves the file only and lists every link left behind in `references_left`.
- **Durable references** (citations, saved agent references, [Files §12.2](pkf-0.17-files.md)) follow the id, not
  the path, so a rename does not break them. A rename that would break a typed relation without rewriting it (with
  `update_refs: false`) is `refused` with `relation-broken` (§5.5).

The result lists the rewrites in mdbase's shape, ordered by referring path, then by position in the file:

```json
{"path": "Archive/2026/Roof.md", "raw_hash": "sha256:4be1…c07a",
 "references_updated": [
   {"path": "Daily/2026-12-01.md", "location": "body", "line": 4,
    "old_value": "[Roof](../Projects/Roof.md)", "new_value": "[Roof](../Archive/2026/Roof.md)", "by": "writer"},
   {"path": "Projects/Home.md", "field": "parts",
    "old_value": "[[Projects/Roof]]", "new_value": "[[Archive/2026/Roof]]", "by": "writer"}],
 "references_left": [
   {"path": "Views/Projects.base", "reason": "host-file"},
   {"path": "Notes/Roofing.md", "location": "body", "line": 12, "old_value": "[[roof]]", "reason": "ambiguous"}]}
```

A link that still resolves to the note after the move (a bare `[[Roof]]` whose name stays unique) is neither
rewritten nor listed. `field` names the header key; `location: "body"` and `line` (1-based, in the postimage) place a body link. `reason` is one of `host-file`,
`ambiguous`, `unresolved`, `other-record`, `held` (the referring file's step was held), `contested`, `not-requested`.

### 4.6 `delete`

```json
{"kind": "delete",
 "target": {"id": "pk_8hc2n4tq6wzk3bx5mf7a", "path": "Notes/Old idea.md"},
 "base": {"raw_hash": "sha256:a5f0…3d18"},
 "accept_broken": ["Reading/Essay.md"]}
```

- A delete is the person's or the host's act, or a writer's on an explicit request. **A file that disappears is an
  observation, never a delete** ([Files §13.6](pkf-0.17-files.md)); no writer deletes a file because it is missing
  elsewhere.
- **Nothing is destroyed.** A level-2 writer takes the file into custody and retains it under a visible policy
  (§7.3); a level-1 writer moves it into `.trash/` (§2.3). Release is never automatic.
- **Typed relations.** A delete that would leave another record's typed relation pointing nowhere is `refused` with
  `relation-broken`, unless the same batch changes that relation (§5.5).
- **Durable references.** If citations or saved references reach the note, the preview lists the referring files.
  The submit MUST repeat exactly that list in `accept_broken`; otherwise it is `refused` with
  `references-would-break`. A delete never rewrites the referring files.

### 4.7 `batch`

A batch is a list of steps submitted together. It has two modes.

```json
{"kind": "batch", "atomic": true,
 "steps": [
   {"id": "s1", "edit": {"kind": "update", "target": {"path": "Tasks/Call roofer.md"},
                          "base": {"raw_hash": "sha256:19ce…77a0"},
                          "patch": {"status": "done"}, "prior": {"status": "open"}}},
   {"id": "s2", "edit": {"kind": "rename", "target": {"path": "Tasks/Order tiles.md"},
                          "base": {"raw_hash": "sha256:c4d2…e851"},
                          "to": "Archive/Order tiles.md", "update_refs": false}}]}
```

```json
{"kind": "batch", "atomic": false,
 "steps": [
   {"id": "s1", "edit": {"kind": "update", "target": {"path": "Sources/Essay.md"},
                          "base": {"raw_hash": "sha256:7e11…b0c4"}, "assign_id": true}},
   {"id": "s2", "after": ["s1"],
    "edit": {"kind": "update", "target": {"path": "Notes/Claim.md"},
             "base": {"raw_hash": "sha256:2a90…f3e6"},
             "body_edits": [{"op": "append_section", "section": ["Sources"],
                             "text": "- [[Sources/Essay]] ^cite-1\n"}]}}]}
```

**Atomic** (`atomic: true`, the default, mdbase's batch):
- Steps are independent: no `after`, and no path is named twice through `target`, `path` or `to` (`refused`,
  `batch-duplicate-path`).
- The writer prepares every step (checks, validation, rendering) before committing any. If any step would not be
  `applied`, nothing is written: the failing step carries its own outcome and every other step is `refused` with
  `batch-aborted`.
- Then all steps commit as one. On the database store this is one transaction that advances the head
  ([Storage §5](pkf-0.17-storage.md)); steps on live notes join it as described in §8.6. On a
  folder store the writer commits step by step under the owner and, if a later step fails its commit check, reverts
  the earlier steps through checked writes (each revert requires the file to still hold that step's postimage). A
  revert that fails its check leaves that step applied; the batch is then `partial` with `"atomicity_broken": true`,
  and the step is listed with its retained preimage. `describe.atomicity` says which guarantee applies (§3.7).
- After a crash, recovery completes the batch or reverts it to the pre-batch state of its own writes before any
  other request runs (§7.5).

**Plan** (`atomic: false`, level 2):
- A step MAY name `after: [step ids]`. The dependencies form an acyclic graph over ids in the same batch; an unknown
  id or a cycle is `refused` with `batch-invalid-dependency`.
- Several steps MAY name one path, if each later step depends, directly or through others, on every earlier step
  that names that path; its base is then `{"from_step": "<the latest such step>"}`. Otherwise
  `batch-invalid-dependency`.
- A step runs only after every step it depends on is `applied` and verified by re-reading. If a dependency is
  `proposed` or `held`, the dependent step is `held` with `dependency-pending`; if a dependency is `refused`,
  `contested` or `unknown`, the dependent step is `refused` with `dependency-failed`.
- Steps without dependencies between them commit in request order.
- The plan's outcome is the aggregate of its steps (§5.7); a `partial` plan is persisted with its recovery details.
- A plan without `after` and with distinct paths is mdbase's `allow_partial: true`: each step commits on its own.
- A step that depends on a step on a live note runs only after that step's change has been **flushed** and the flush
  verified (§8.6): "applied and verified by re-reading" means in the store, for every dependent.

### 4.8 The bytes a writer writes

Every edit writes bytes by [Files](pkf-0.17-files.md): the canonical serialisation for a new note (Files §13.2),
the narrow-write rules for an existing one (Files App. H), the written forms of links (Files §9.4, and the
manifest's `links` for a new body link). A writer MUST NOT change bytes an edit does not name: no reformatting, no line-ending conversion, no
BOM change, no `updated:` timestamp the request did not ask for, no reordering. A reference rewrite and a merge
follow the same rules. A `document` replacement is written exactly as supplied. A flush (§8.7) writes the live
document's text exactly, as its UTF-8 encoding, and nothing else: the session writer changes the text only by the
splices of §8.6.

---

## 5. The three checks and the outcomes

### 5.1 The three checks

Every write that changes or removes existing bytes passes three checks **at commit**, not at submission. A create
passes the first two (its bytes check is a free destination). They are the same at both levels; what differs is
how much evidence a level can gather.

| Check | What is checked at commit | When it cannot be established |
|---|---|---|
| **Target** | The file is the one the edit means: the unique id in its current header, or a path explicitly allowed for this operation. Scope, current binding, and destination occupancy are checked. An edit whose rendering depends on the path (a relative link, a name derived from the path) verifies that dependency too | An id under a contest or identity hold, or an unavailable file: `held`. An ambiguous link: `refused`. A different file at the path: `contested` |
| **Bytes** | The SHA-256 of the exact file bytes the edit was computed from (the raw hash), plus the file instance where the host can tell. A create checks that the destination is free. A rebaseable edit moves this check to the fresh bytes in the same commit (§4.4) | A mismatch: `contested`. Bytes not available (a placeholder, an empty read during a save): `held` |
| **Owner** | The writer is the one allowed to commit to this vault context now, and its registration, lease and term are current at publish | By the request's `on_unowned` (§3.5): `proposed` or `held` with `owner-unknown`, or `refused` with `owner-required`. Level 1: §2.2 |

The semantic content hash and revision serve indexing and change detection. They never authorize a commit. A unique
old-text match provides no evidence that the same file or the same base survived. If the evidence available
cannot establish the target, the bytes or the owner, the edit does not commit.

**In a live session** (§8) the same three checks are made by the session writer, at the moment it applies the edit
to the live document, against the document's state rather than the store's bytes: the target in the live text, the
bytes as a state of the document the base names, the owner as the session writer's path term. §8.6 gives the exact
rules. The flush that later writes the merged text to the store is itself a checked write and passes all three checks
against the store (§8.7).

### 5.2 The target check

- **By id.** The writer finds the file whose current readable header carries the id. A remembered path, a hidden
  version, a placeholder or a similar body is evidence for repair, never a target ([Files §12.3](pkf-0.17-files.md)).
  An id held by an identity contest (two readable files with one id, `id-contested`) or by a replicated identity hold
  ([Capabilities §2](pkf-0.17-capabilities.md)) makes the step `held` with `id-held` until the resolution is
  verified.
- **By path.** The path must still be allowed for the operation (§4.1, scope §5.6). If the request also names an
  id or an instance, the file at the path must carry that id and be that instance; otherwise `contested` with
  `target-changed`. **A same-byte replacement at a reused path defeats a hash check alone**: an editor that saves
  by writing a new file and renaming it over the old one leaves identical bytes under a new instance. Where the host
  can tell, the instance check catches it; the round-seven bridge test held an edit after a byte-identical path
  replacement changed the session-local file instance (`proto/review7/bridge/`).
- **By link.** Resolved with Files `target` (§4.1). A writer never retargets a step because a link now resolves
  elsewhere; a step whose link resolution changed between preview and commit is `contested` with `target-changed`.
- **Destinations.** A create or rename destination is checked by collision key against the inventory at commit,
  with no-replace placement as the final guard. In a Git working tree the collision check also reads the Git index
  ([Files §8.2](pkf-0.17-files.md)).
- **Path dependencies.** A step whose rendering depends on a path (a relative Markdown link written into another
  note, a typed relation resolved from the file's own folder) re-resolves that dependency at commit; a change is
  `contested` with `target-changed`.

### 5.3 The bytes check

- The base is the raw hash of the exact bytes used to compute the edit: BOM, fences, line endings and trailing
  bytes included ([Files §7.4](pkf-0.17-files.md)), plus the instance where the host can tell. The host checks both
  when available.
- **A byte-only change invalidates a base.** Obsidian's Properties editor, Bases cells, Linter, Templater or another
  plugin can rewrite a header to the same values with different bytes (a same content hash). The writer leaves the
  host's bytes in place, and the old base no longer authorizes a non-rebaseable edit.
- A **create** checks a free destination (§5.2) and places with no-replace.
- In the **database** store, the byte check is made inside the commit transaction: the path's current entry must
  still name the base's raw hash when the head advances by compare-and-swap ([Storage §5](pkf-0.17-storage.md)).
- On a **live note**, the base names a state of the live document, not the store's bytes; the session writer checks
  that it can name heads whose text has the base's raw hash (§8.6). A base that names no state it can find is
  `contested` with `precondition-failed`, as in a file.
- A file whose bytes cannot be read now (an unhydrated cloud placeholder, a file that reads empty or is briefly
  missing while an editor saves, [Files §13.7](pkf-0.17-files.md)) is `held` with `target-unavailable`. Nothing acts
  on an empty or missing file while that observation is stale or incomplete; the writer re-reads after a settle
  interval ([Core r17 §4.7](../engine/core-r17.md)).

### 5.4 The owner check

A vault context has **one owner** for file commits at a time ([Core r17 §4.6](../engine/core-r17.md) defines
contexts). Readers can run in any process. Every other writer submits to the owner.

| Situation | Owner |
|---|---|
| Obsidian has the vault open and the plainkeep bridge is registered | The bridge (the editor host), committing through Obsidian |
| No editor host owns the context, and the engine has fresh affirmative evidence of that | The engine, under its writer lease and term |
| A level-1 script | §2.2 |
| A copy of the vault that does not hold the person's editor (a node, a phone) | No owner for the person's notes: see "Owners on other copies" |
| The database store (A5) | The service's writer for that vault, under the store's term (§7.4) |
| A live note, with `live-session` | The live service, as the path's **session writer**, under the path's session term (§8.4). The context's owner routes every write of that path to it |

**Registration.** The editor host registers its local listener by exclusive create while holding the context lease;
additional cooperating views register as view hosts. The CLI, MCP and the scheduler submit to the owner. A request
is bound to the current registration, lease and term. A refused connection, silence, a disabled bridge, a stale
registration or a workspace file yields `owner-unknown` when it leaves ownership uncertain. A heartbeat can guide a
timeout; it does not prove who has the vault open.

**Headless.** Under the lease, the engine publishes only with fresh affirmative evidence that no editor host owns
the context. A host's release is useful while its scope and liveness still hold; the engine rechecks before
publishing, because a previous release alone cannot rule out a later unobserved reopen. A host whose capabilities
cannot establish the absence of an editor makes the edit a proposal.

**Through a host.** A host-mediated commit MUST make the target and bytes checks inside the host's own single
transaction, before it returns the replacement: for Obsidian, save every open view of the note in registered hosts,
then run one `Vault.process` whose callback checks the target, the exact read bytes and the observable instance
([Hosts §2](pkf-0.17-hosts.md), [Core r17 §9](../engine/core-r17.md)). After saving, compare each open editor with
the checked disk text; if a view's bytes or identity changed, or the host cannot establish editor safety, keep the
person's typing and do not commit: the step is `contested` (the bytes moved) or `proposed` (safety unknown). The
bridge writes narrow header edits and leaves every other byte untouched. Measured: Obsidian's plain route moved
unsaved typing into another paragraph 10 of 10 times; without saving first, overlapping edits were garbled 30 of 30
times; the checked route refused 20 overlapping edits and applied 20 others with the old precondition on 1.15.1,
and in 0.9 refused 40 of 40 and applied 40 of 40 on 1.14 (`proto/review6/bridge/`, `proto/review7/bridge/`).
With a rebaseable edit (§4.4) the bytes check runs on the fresh bytes inside the same callback.

**Native rename.** Obsidian owns the inbound rewrites of its own renames and of a requested
`FileManager.renameFile`. A writer does not run its own edits against affected files during that window. After the
host's writes settle it inspects the observed results and reports remaining repairs (§4.5).

**Owners on other copies.** A writer on a copy that does not hold the person's editor has no lock across copies.
It:
- **creates** new records, and writes to records only it writes: its own run records and log notes in a folder
  granted to it (for example `Agents/<node>/`). It never appends to a shared file such as the person's daily note;
  a line it wants there is a proposal;
- **proposes** every edit of an existing note it does not alone write (§6). A target without an id, or whose id is
  contested, becomes a proposal that asks the person to choose the target; it is never applied unattended.

### 5.5 Validity tiers

Validity is reported when records are read, never guaranteed: any editor can write anything. A writer that
claims `checked-write` judges **only what a write introduces**: a fault already present in the vault never refuses
a write ([Files §13](pkf-0.17-files.md)). A reader never rejects a vault for unknown keys, unknown types or broken
links. Checks fall into three tiers:

| Tier | Checks | Effect on a write through this part |
|---|---|---|
| **Request and safety** | Malformed requests and edit overlaps; unsafe paths; occupied destinations; missing, ambiguous or changed targets; failed byte, self- and preview preconditions; owner and term; deadline and idempotency; scope and grants; read-only headers and disputed boundaries; held ids; frozen keys and sections and append-only changes ([Types §9](pkf-0.16-types.md)); bundles; level support | **Always** block, at every validation level: `refused`, `contested`, `held` or `proposed` as each code says (§10.3) |
| **Single-record** | Faults the write introduces in a record it writes, by Files (a non-portable number written into a typed property, a new non-portable name) and, with `types` active, by Types: required properties, datatypes, statuses, kinds, kind scopes, the value grammar ([Types §§4–5, 9](pkf-0.16-types.md)) | By the vault's validation level: `error` refuses (`refused` with the Types or Files code); `warn` writes and reports each as a warning; `off` writes without typed validation |
| **Cross-record** | Unresolved, host-dependent or ambiguous body links; a bare name that becomes ambiguous; duplicate values of a `unique` key across records; same-name pairs; inverse relations | Reported as warnings, never blocking. **Except:** a write that **newly breaks another record's typed relation** (deleting or renaming away the target of another record's `up:`, retyping a note out of the type a relation requires) is `refused` with `relation-broken` at levels `error` and `warn`, unless the same request also changes that relation |

- The **validation level** is the manifest key `validation` ([Files §4](pkf-0.17-files.md)): `error` (the default),
  `warn` or `off`. A request cannot lower it. Without `types`, the single-record tier has only Files' checks.
- The cross-record exception is PKF's deliberate difference from mdbase, whose cross-record checks never block
  (mdbase Chapter 4, "Validation Principle"). A typed relation is something another record depends on; breaking it
  through a writer that could have noticed is a fault the write introduces, even though it shows in another file.
  Faults in the other record that existed before the write still never refuse it.
- A successful write reports the cross-record warnings of the records it wrote, so a write that succeeded can still
  tell its caller what it left inconsistent.
- Writes that do not go through this part (any editor, a carrier, a Git merge) are never refused; their faults are
  reported when read.

### 5.6 Authority and scope

Who may ask a writer for what is policy: tokens, grants and egress rules belong to the engine or the service
([Core r17 §§6.2, 11.3](../engine/core-r17.md); [Files §14](pkf-0.17-files.md)). This part fixes how that policy
meets a request.

- **Levels.** A principal holds, per scope entry (a folder, a type, an id), one of `none`, `read`, `propose`,
  `apply`. Deny by default. `apply` lets the writer commit; `propose` turns every write into a proposal (`proposed`
  with `review-required`); `read` and `none` refuse writes with `not-permitted`, and `none` also hides the entry.
- **Overlaps.** Where entries overlap, `none` wins. Otherwise the most specific entry applies: an id over a type, a
  longer folder path over a shorter one. Entries that are equally specific, or not comparable (a folder entry and a
  type entry both matching one note), resolve to the **least** access of the two.
- **Every step is checked**, including both the source and the destination of a rename and every file a step derives
  content from. A plan is not admitted step by step on partial authority: any refused step refuses an atomic batch,
  and holds or refuses its dependents in a plan.
- **When.** At submission, at dispatch of a queued job, at commit (under the writer lease, serialized with
  publication), and again before each response. A revocation fails queued and in-flight writes at their next check
  with `authority-revoked`; steps that committed before it stay committed, and the receipt is `partial`. A job never
  outlives the authority it was started under.
- **Results are filtered** by scope: search hits, backlinks, read results, error messages, job output and
  subscription events. A result that would reveal a withheld path says only that something was withheld
  (`withheld`).
- **Actors select nothing.** An actor name in a request or a proposal is attribution ([Files §14.1](pkf-0.17-files.md)).
  A proposal carries a grant identifier for audit only; it never confers the grant on the copy that applies it.
- On a node, `apply` applies only to the node's own records; edits of the person's notes are always proposals,
  whatever the token says (§5.4).
- **Live notes.** The levels map onto live editing (§8.5): `read` may **watch** a live note (join its session and
  receive every change, never send one); `propose` may edit only on a **branch**, and a submit to the live text is
  carried on a new branch as a proposal (`proposed` with `review-required`, §8.10); `apply` edits the **live text**.
  `none` neither watches nor sees that the note is live.

### 5.7 Outcomes

Every request and every step has exactly one outcome.

| Outcome | Meaning | Written? | Final? | What the caller does next |
|---|---|---|---|---|
| `applied` | Every step committed and was verified by re-reading (or was already present: `already: true`). On a live note: merged into the live document and verified by re-reading its text; `flush` says whether the bytes are in the store yet (§8.7) | Yes, exactly the postimages reported; on a live note, into the live document, and into the store at the next flush | Yes | Use the result: the new raw hashes (on a live note, the `post` raw hash and heads) are the bases for the next edit |
| `proposed` | Nothing was written to the targets. The request was stored as a proposal file (§6) because the owner check could not be established, the actor's authority is `propose`, the host cannot apply it (`link-updates-off`, `bundle-read-only`), or a person must choose the target | Only the proposal file | No: the proposal's own life follows (§6.6) | Do not resubmit. Follow it with `status` by proposal uid; tell the person it is waiting |
| `held` | Not committed; waiting for a condition expected to clear: an identity hold, unavailable bytes, a read-only header or disputed boundary, a freeze, a dependency, an inactive id namespace | No | No: re-decided when the reason clears, or at the deadline | Wait, then `status`. The diagnostic names what clears it |
| `contested` | A check failed on evidence that something else changed: the bytes (`precondition-failed`, `self-precondition-failed`), the target (`target-changed`), a bound preview (`preview-stale`), or the applied bytes were overwritten (`overwritten-after-apply`) | No (except after `overwritten-after-apply`, where the writer's bytes landed and were then replaced) | Yes, for this request | Read again, recompute, and submit a new request (a new request id) |
| `refused` | The request cannot be carried out as asked: a request-and-safety fault, a blocking validation fault, no authority, a deadline passed, an idempotency conflict, an unsupported level | No | Yes | Fix the request; do not retry it unchanged |
| `partial` | A multi-step request where some steps were applied and others were not; `steps` lists each with its own outcome, and the recovery details are persisted (level 2) | Some steps | No, while any step is `held` or `proposed`; otherwise yes | Inspect `steps`; follow held and proposed steps with `status`; recompute contested ones |
| `unknown` | The writer cannot establish whether a step's effect happened: a crash between an effect and its journal entry whose result cannot be read back, a provider timeout, bytes that are neither the preimage nor the postimage after an interrupted commit | Unknown | No: reconciled by the writer or a person | Never retry blindly. `status` later; re-read the target before any new edit |

**Aggregation.** A request's outcome follows from its steps, by the first rule that matches:
1. any step `unknown` → `unknown`, until it is reconciled;
2. every step `applied` → `applied`;
3. at least one step `applied` → `partial`;
4. at least one step `contested` → `contested`;
5. at least one step `proposed` → `proposed`;
6. at least one step `held` → `held`;
7. otherwise → `refused`.

The steps keep their own outcomes in `steps`, so a caller sees, for example, which step of a `proposed` plan was
refused. A request with problems is never reported `applied`.

**Mapping from 0.15 and Core r15.** `done` is `applied`. A proposal that was `stale` is `contested` with
`precondition-failed`. `rejected` and `expired` are `refused` with `proposal-rejected` and `proposal-expired`. An
expired submission is `refused` with `deadline-expired`.

---

## 6. Proposals and receipts

### 6.1 When a writer makes a proposal

A **proposal** is a batch whose outcome is deferred: a person decides, and the applier (§7.9) carries it out with
fresh checks. A level-2 writer makes a proposal, and returns `proposed`, when:
- the owner check cannot be established and the request says `on_unowned: "propose"` (§5.4);
- the actor's authority for a step is `propose` (§5.6), including every edit a node or another copy wants to make to
  the person's notes, and every change to type notes unless the actor holds `apply` on `types/`;
- the host cannot carry the step out itself: link updates are off for a rename (`link-updates-off`), the step would
  write a bundle (`bundle-read-only`);
- the target must be chosen by a person (a link that is ambiguous or an id that is contested, in a request from
  another copy);
- on a live note (§8), the actor's authority is `propose`, or the caller worked on a **branch** and proposed it
  (`branch_propose`, §8.10): the proposal is then **carried on the branch** and its record names it (§6.3). Merging
  the branch is the acceptance (§6.5).

A writer never turns a **failed byte check** into a proposal: a proposal computed from bytes that are already stale
would be stale on arrival. That is `contested`; the caller reads again. With `on_unowned: "wait"` a request is
`held` until an owner is established or the deadline passes, instead of being proposed.

Proposals are files in the vault, so they **travel with it at every adoption level**: a carrier, a Git remote, a
transfer and a take-out all carry them ([Files §3.1](pkf-0.17-files.md), [Storage §8](pkf-0.17-storage.md)). A
person can read them in Obsidian or on GitHub without any plainkeep software.

### 6.2 The proposal file

**Name.** `plainkeep/proposals/<uid>.md`, where `<uid>` is the proposal's uid (§6.3). A decided proposal MAY later
be moved by the applier to `plainkeep/proposals/archive/<YYYY>/<uid>.md` (the year of its terminal outcome). A
writer looks a uid up at both paths. Large payloads live beside it in `plainkeep/proposals/payloads/<hex>`, named by
the raw hash of their bytes.

**Format: Markdown with a small YAML header, a readable rendering, and the record as a fenced JSON block.** The
choice, and the alternatives:

| Option | Obsidian | GitHub PR and web view | Exact, hashable | Chosen |
|---|---|---|---|---|
| Markdown note, record in a fenced `json` block | Shown, searchable, linkable, listed in Bases by its header | Rendered, with the JSON highlighted and line comments on the diff | Yes: the block is parsed and hashed in canonical JSON | **Yes** |
| A `.json` file | Not shown (Obsidian lists only the file types it or a plugin knows) | Shown as code | Yes | No: a person in Obsidian never sees it |
| A `.yaml` file | Not shown | Shown as code | No: YAML has many spellings of one value, and PKF numbers would have to be quoted to stay exact | No |
| Markdown with the record in the YAML header | Shown | Rendered as a table | No, and nested steps would break the flat value model ([Files §6.1](pkf-0.17-files.md)) | No |

The file is a note under `plainkeep/`, recognised by its path and its header `type: proposal`
([Files §3.1](pkf-0.17-files.md)). Its parts:

1. **Header**, flat, for people and for Obsidian Properties and Bases: `type: proposal`, `uid`, `state` (§6.6),
   `summary`, `actor`, `created`, `expires`, and `targets` (the target paths as text). The header is a rendering of
   the record and its latest outcome; it is never authoritative.
2. **Rendering**: a title, the summary, why it was proposed, and per step the target as a Markdown link with a
   relative path (it works in Obsidian and on GitHub, whatever the vault's `links` setting) and a fenced `diff` of
   the change against the preimage.
3. **The record**: exactly one fenced code block whose info string is `json pkf-proposal`, holding the canonical
   proposal record (§6.3) as pretty-printed JSON (two-space indentation, members in canonical order).
4. **Outcome records**: zero or more fenced blocks whose info string is `json pkf-outcome`, appended in order by
   the applier only (§6.4).

**Only the record blocks are authoritative.** The header and the rendering are regenerated from them; editing the
rendering changes nothing. A file with no `json pkf-proposal` block, more than one, a block that does not parse, or a
record whose uid does not verify is `proposal-invalid`: kept as found, reported, `held` for a person, and never
applied. A file in `plainkeep/proposals/` whose name is not `<uid>.md` (a carrier's conflict copy) is not a proposal;
it is reported with `proposal-invalid`.

**Payloads.** A create's or a `document` replacement's bytes travel inside the record when they are valid UTF-8 and
at most 1 MiB; otherwise as a sidecar `plainkeep/proposals/payloads/<hex>` referenced by
`{"payload": "sha256:<hex>", "size": n}`. A proposal whose sidecar is missing or does not match its hash is `held`
with `payload-missing` until it arrives.

**Branch proposals.** A proposal carried on a branch of a live note (§8.10) renders, after the summary, one `diff`
of the whole note from the branch's base text to the branch's text at the proposed heads, then the list of its
**hunks** (§8.10) with their ids, so that a person can accept or discard each by id. The branch's text at the
proposed heads travels in the record (`branch.text`) as a bytes object or a sidecar, under the payload rules above.
The rendering is regenerated after each outcome record and marks each hunk as merged, discarded or pending.

An example, as a person sees it in Obsidian or on GitHub (the record block is abridged here; in the file it is complete):

````markdown
---
type: proposal
uid: pkp-7tq2mzk4hxw3bd5nc6ra2yjv4e
state: pending
summary: Mark the roof project done and log the sign-off
actor: agent:claude-fable-5.2
created: 2026-12-10T09:14:03Z
expires: 2027-01-09T09:14:03Z
targets:
  - Projects/Roof.md
---
# Proposal: Mark the roof project done and log the sign-off

Proposed by `agent:claude-fable-5.2` on the node, because edits to your notes from the node are proposals.

## Step s1 · [Roof](../../Projects/Roof.md)

```diff
--- a/Projects/Roof.md
+++ b/Projects/Roof.md
@@ -1,7 +1,7 @@
 ---
 type: project
 id: pk_q3m7c2xw5kaxrt2bn4dz
-status: active
+status: done
 tags: [home, renovation]
 budget: 12500
 ---
@@ -9,3 +9,4 @@
 
 ## Log
 - 2026-12-01 Quote from Kovács
+- 2026-12-10 Signed off
```

## Record

```json pkf-proposal
{
  "pkf_proposal": 1,
  "actor": "agent:claude-fable-5.2",
  "batch": { "atomic": true, "steps": [ … ] },
  "created": "2026-12-10T09:14:03Z",
  …
}
```
````

### 6.3 The canonical proposal record

| Member | Required | Meaning |
|---|---|---|
| `pkf_proposal` | yes | `1` |
| `uid` | yes | `pkp-` and 26 lowercase base32 characters (RFC 4648 alphabet, no padding) of SHA-256 over `"pkf-proposal/1"`, one `0x00` byte, and the canonical JSON of the record **without** `uid` |
| `vault` | yes | The vault id, or `null` in a vault without PKF identity |
| `created` | yes | When the proposer made it |
| `actor` | yes | Who proposed (attribution) |
| `origin` | yes | Where it was made: `{"context": "<context id>", "surface": "mcp", "writer": "plainkeep-core 0.17.0"}`. Attribution only |
| `authority` | no | The non-secret identifier of the grant or token it was made under, for audit (§5.6) |
| `reason` | yes | Why it is a proposal: the diagnostic code `owner-unknown`, `review-required`, `link-updates-off`, `bundle-read-only`, `target-ambiguous` or `live-retired`, or `withdraw`, or `branch` (the proposer chose to carry its change on a branch, §8.10) |
| `summary` | yes | One line for people, at most 200 characters |
| `note` | no | Longer text from the proposer |
| `expires` | no | After this time the applier records `expired` (§6.6). Default: 30 days after `created` |
| `nonce` | yes | 16 random lowercase base32 characters, so two identical proposals made separately have different uids |
| `batch` | yes | The batch (§4.7) with every generated value resolved, as a preview's `resolved` (§3.4) |
| `steps_meta` | yes | Per step: `{"id", "target": {"path", "id"}, "pre": "sha256:…", "post": "sha256:…" or null, "rebaseable": bool}`, where `pre` is the preimage the proposer computed from and `post` the postimage it computed |
| `carrier` | no | `{"git": {"base": "<commit id>", "branch": "pkf/proposal/<uid>"}}` for the Git form (§6.9) |
| `branch` | no | For a proposal carried on a branch of a live note (§8.10): `{"document", "branch", "path", "base_heads", "heads", "base_raw_hash", "raw_hash", "text", "hunks"}`, below |
| `withdraws` | no | The uid of a proposal this one withdraws (§6.6); `batch` is then `{"atomic": true, "steps": []}` and `reason` is `withdraw` |

- The uid binds everything above: the steps, their targets, their preimages, their postimages, the proposer. Any
  change makes a different uid; an edited record fails verification. **A proposal is never modified after it is
  written.** A changed plan is a new proposal with a new uid.
- A step whose target a person must choose names `{"candidates": ["Notes/Roof.md", "Projects/Roof.md"]}` as its
  target and `null` as its `post`; the acceptance names the chosen path (§6.5).
- Canonical form and number handling are §1.5's. A record is at most 8 MiB in canonical form.

**The `branch` member.** A branch proposal binds one branch of one live note at one state:

| Member | Meaning |
|---|---|
| `document` | The live document's URL (`automerge:…`) |
| `branch` | The branch's id: the URL of the branch document, a fork of `document` (§8.10) |
| `path` | The note's path when the proposal was made. The applier follows the live document if the note was renamed since (§8.2) |
| `base_heads` | The heads of `document` the branch was forked at |
| `heads` | The heads of the branch this proposal binds. Changes made on the branch after these heads are not part of this proposal |
| `base_raw_hash` | The raw hash of the document's text at `base_heads` |
| `raw_hash` | The raw hash of the branch's text at `heads` |
| `text` | The branch's text at `heads`: a bytes object of §1.5, or `{"payload": "sha256:<hex>", "size": n}` (§6.2) |
| `hunks` | The branch's hunks from the base text to `text`, sorted by base line, each `{"id", "base": {"line", "count", "raw_hash"}, "branch": {"line", "count", "raw_hash"}}` (§8.10). Applying all of them to the base text MUST give `text` exactly; otherwise the record is `proposal-invalid` |

The record's `batch` holds the branch's **steps**: a plan (§4.7) on the one path, each step `after` the previous one
with base `{"from_step": …}` (the first with base `{"raw_hash": base_raw_hash}`), in the order they were made on the
branch. A step submitted through this part (§8.10) is recorded as its resolved edit, rebaseable where it was. Changes
typed on the branch by a participant between two submitted steps are folded into one `update` step with `document`
set to the branch's text after them. `steps_meta` gives each step's `pre` and `post` raw hashes on the branch. The
steps make the proposal usable without the live document: an applier that has neither the document nor the branch
applies it as an ordinary proposal (§6.5).

### 6.4 Outcome records

The applier, and only the applier, appends outcome records to a proposal file, one fenced `json pkf-outcome` block
each, and updates the header's `state` in the same write. Each write is a checked single-file update of the proposal
file (§2.3 or §7.3).

```json
{
  "pkf_outcome": 1,
  "proposal": "pkp-7tq2mzk4hxw3bd5nc6ra2yjv4e",
  "applier": "member:m_c5d3w7kq2a4zx6tb",
  "term": 4,
  "seq": 112,
  "at": "2026-12-10T10:02:11Z",
  "prev": null,
  "decision": {
    "accept": {
      "by": "human:tamas", "surface": "plugin", "at": "2026-12-10T10:02:05Z",
      "steps": [{"id": "s1", "target": "Projects/Roof.md",
                 "pre": "sha256:77c3…02bd", "post": "sha256:e019…6a4c"}]
    }
  },
  "outcome": "applied",
  "terminal": true,
  "steps": [{"id": "s1", "outcome": "applied", "rebased": true,
             "pre": "sha256:77c3…02bd", "post": "sha256:e019…6a4c", "diagnostics": []}],
  "diagnostics": []
}
```

| Member | Meaning |
|---|---|
| `applier`, `term` | Who applied, under which applier term (§7.8). A record whose term is stale is refused by readers and kept as evidence (§7.9) |
| `seq` | The applier's outcome counter, contiguous from 1 within its term. `(term, seq)` orders every outcome the applier wrote; a handoff names the last one (§7.9) |
| `prev` | `sha256:` of the canonical JSON of the previous outcome record of this proposal, or `null` for the first. A broken chain is `proposal-invalid` |
| `decision` | What a person or the rules decided, if anything at this point: `accept` (§6.5), `reject` (`{"by", "at", "note"}`), `withdraw` (`{"by", "at", "via": "<withdrawal proposal uid>"}`), `expire` (`{}`), `reconcile` (`{"by", "at", "found": {...}}`) after an `unknown` or a lost applier |
| `outcome`, `terminal` | The proposal's outcome after this record (§6.6) and whether it is final |
| `steps` | **Per-step outcome records**: each step's outcome, the fresh preimage it was checked against, the postimage written, `rebased`, the chosen target for a `candidates` step, and its diagnostics |

A proposal's current state is its last valid outcome record, or `pending` when it has none.

**Outcome records of a branch proposal.** A branch proposal is decided by merging, in whole or by hunk (§8.10). Its
outcome records add `merge` and `hunks`, and its `steps` is empty, because a merge does not run the steps. A
partially merged branch:

```json
{
  "pkf_outcome": 1,
  "proposal": "pkp-4h7qz2mxk3cw5tbn6rda2yjv7e",
  "applier": "member:m_cloud_eu1",
  "term": 9,
  "seq": 214,
  "at": "2026-12-10T11:40:02Z",
  "prev": null,
  "decision": {
    "accept": {
      "by": "human:anna", "surface": "web", "at": "2026-12-10T11:39:58Z",
      "branch": {"heads": ["7a01c2…e93b"]},
      "hunks": [{"id": "h-k3q7d2mzx5wb4cna",
                 "base": {"line": 14, "count": 2, "raw_hash": "sha256:51aa…0c3e"},
                 "branch": {"line": 14, "count": 3, "raw_hash": "sha256:c09d…771a"}}]
    }
  },
  "outcome": "partial",
  "terminal": false,
  "merge": {"mode": "hunks", "session_term": 31,
            "heads_before": ["0b8e4c…a1f2"], "heads_after": ["e45d10…2b97"],
            "actor": "human:anna", "via": "agent:claude-fable-5.2"},
  "hunks": [{"id": "h-k3q7d2mzx5wb4cna", "outcome": "applied"},
            {"id": "h-p2m6c4xw7kaz3tb5", "outcome": "pending"},
            {"id": "h-r5n2k7qd3mzx6cwa", "outcome": "pending"}],
  "steps": [],
  "diagnostics": [{"code": "merge-overlap", "severity": "warning", "effect": "report", "part": "operations",
                   "path": "Projects/Roof.md",
                   "message": "Line 15 was also changed in the live text since the branch was made.",
                   "details": {"lines": [15]}}]
}
```

| Member | Meaning |
|---|---|
| `decision.accept.branch.heads` | The branch heads the person reviewed: the record's `branch.heads` (§6.5) |
| `decision.accept.hunks` | The hunks accepted, each with its id and the exact line ranges and raw hashes it replaces and inserts (§8.10). Absent when the whole branch was accepted |
| `decision.reject.hunks` | On a `reject` of a branch proposal: the hunks discarded. Absent when every pending hunk was discarded |
| `merge` | How the merge was made: `mode` is `whole` (a merge of the branch at the reviewed heads) or `hunks` (the accepted hunks applied to the live document on a fork at `base_heads`, then merged); the session term it ran under; the live document's heads before and after; the PKF actor the merge's changes are attributed to and, for hunks, `via`, the branch's author (§8.11) |
| `hunks` | Every hunk of the branch at the reviewed heads with its outcome so far: `applied`, `discarded` or `pending` |

The proposal is **terminal** when no hunk is `pending`. Its final `outcome` is `applied` when every hunk was applied
(or the whole branch merged), `refused` with `proposal-rejected` when every hunk was discarded, and `partial`
otherwise.

### 6.5 Acceptance

A carried proposal is applied only after **a person accepts it** on the applier's copy: in the plugin, the app, the
CLI with the person at the terminal, the web app, or a Git merge (§6.9). An actor name in a proposal is attribution
([Files §14.1](pkf-0.17-files.md)), so it cannot select a grant; automatic application of carried proposals waits for
authenticated members ([Core r17 §15](../engine/core-r17.md)). No MCP tool accepts a proposal, and an agent MUST NOT
accept or reject one.

**What an acceptance binds.** The person reviews each step as the applier renders it **against the target's current
bytes**. The acceptance records, per step, the target path, the **reviewed preimage** (the raw hash of the bytes the
person saw) and the **reviewed postimage**, under the proposal's uid, which itself binds the plan and the proposer's
preimages. An acceptance names every step: a person who wants only some of them makes, or asks for, a new proposal
with those steps. An acceptance whose uid, steps or hashes do not match the proposal is `refused` with
`acceptance-mismatch`.

**Applying an accepted proposal** runs the three checks again, fresh, through the applier's own owner (§5):

| At apply time | Rebaseable step (§4.4) | Other step |
|---|---|---|
| Target bytes equal the reviewed preimage | Write the reviewed postimage | Write the reviewed postimage |
| Target bytes differ | Rebase on the fresh bytes with the step's own preconditions; record the actual postimage | `contested` with `precondition-failed`: the proposal is **stale** |
| Target changed (another file, id moved) | `contested`, `target-changed` | `contested`, `target-changed` |

- A person may accept with `"exact": true` to forbid rebasing: then a rebaseable step whose bytes moved is stale too.
- A stale proposal is final. The applier shows it with both hashes, because a mismatch cannot tell whether this copy
  is ahead of or behind the proposer's. A rebased plan the person wants is a new proposal with a new uid.
- Before mutating, the applier journals `applying <uid>` with the plan and the acceptance (§7.2); recovery completes
  the plan or records the outcome it reached. The applier journals the outcome record before acknowledging, then
  writes it to the proposal file.

**Accepting a branch proposal.** A branch proposal is accepted **in whole** or **by hunk** (§8.10), by a person, on a
surface that shows the branch as a diff (the web app, the app, the plugin, the CLI with the person at the terminal).
The acceptance binds the proposal's uid, the reviewed branch heads (which MUST equal the record's `branch.heads`),
and, by hunk, every accepted hunk with its id and its line ranges and hashes; an acceptance that does not match is
`refused` with `acceptance-mismatch`. Unlike a file proposal, a person MAY accept some hunks and leave the others
pending, or discard them with a `reject` that names them.

The applier carries out an accepted branch proposal **through the note's session writer** (§8.4), opening a session
if none is open:

| At apply time | Whole | By hunk |
|---|---|---|
| The live document and the branch exist, and the document's history contains `base_heads` | Merge the branch, forked at the reviewed heads, into the live document | Fork the live document at `base_heads`, apply each accepted hunk there as splices, merge the fork into the live document |
| The live text changed since `base_heads` | The same: a CRDT merge needs no precondition, so a branch proposal **does not go stale**. Lines changed on both sides are reported `merge-overlap` | The same |
| `"exact": true` in the acceptance | Merge only if the document's current heads are `base_heads`; otherwise `contested`, `precondition-failed` | The same |
| The note was renamed | Follow the document to its new path (§8.2) | The same |
| The note was deleted, its document retired, or the branch is missing | Apply the record's steps as an ordinary proposal, by the table above (rebaseable steps rebase, others are stale) | Refuse the hunk acceptance with `branch-unknown`; the person may accept the whole proposal, which then applies by the table above |

- The three checks of a branch merge are the session's (§8.6): the target is the live document mapped to the note;
  the bytes check is that the document's history contains `base_heads` (compaction keeps them while the proposal is
  pending, §8.11); the owner is the session writer's path term.
- The merge's result is `applied` with `flush: "pending"` like any live edit; the outcome record is written when the
  merge has been made, and the flush that contains it is reported in the receipt (§8.7).
- After any hunk has been applied, the rest of the branch can only be accepted **by hunk** (a whole merge would
  insert the applied hunks' text a second time); "accept the rest" accepts every pending hunk.

### 6.6 The life of a proposal

| State (header `state`) | Envelope outcome for `status` | Final | Entered when |
|---|---|---|---|
| `pending` | `proposed` | No | The file is written; no outcome record yet |
| `held` | `held` | No | Accepted but waiting (`target-unavailable`, `id-held`, `payload-missing`, `owner-unknown` on the applier, `applier-conflict`, `applier-lost`), or a file that needs a person (`proposal-invalid`) |
| `applied` | `applied` | Yes | Every step applied |
| `partial` | `partial` | When no step is held, and for a branch proposal when no hunk is pending | Some steps applied, others not (a plan); some hunks of a branch merged, others pending or discarded |
| `stale` | `contested` (`precondition-failed`) | Yes | A non-rebaseable step's bytes changed before apply |
| `rejected` | `refused` (`proposal-rejected`) | Yes | A person rejected it |
| `withdrawn` | `refused` (`proposal-withdrawn`) | Yes | Its proposer withdrew it before a decision |
| `expired` | `refused` (`proposal-expired`) | Yes | `expires` passed while `pending` or `held` |
| `unknown` | `unknown` | No | The applier crashed while applying and cannot establish a step's result; a person reconciles (`decision: reconcile`) |

- **`held` is not final**: the proposal returns to the queue when its reason clears (bytes arrive, a contest
  resolves, an owner registers).
- **Withdrawal.** Only the applier writes outcome records, so a proposer withdraws by writing a small proposal of its
  own with `withdraws` set (§6.3). The applier honours it without a person's acceptance when the target
  proposal is still `pending` or `held`, records `withdraw` on the target and `applied` on the withdrawal.
- **Expiry** is recorded by the applier when it next looks at the proposal after `expires`. An expired branch
  proposal's pending hunks are `discarded`; hunks already merged stay merged.
- **A branch proposal does not go stale** while its live document and branch exist (§6.5). It is `stale` only when
  applied without them, by the file rules.
- **Discarding a branch** before it is proposed is its author's act (`branch_discard`, §8.10); a proposed branch is
  discarded by a person's `reject`, or by its proposer's withdrawal.

### 6.7 Receipts

A **receipt** is the durable record of one submission at level 2, journaled before the result is returned and
returned again for the same request id (§3.5).

```json
{
  "pkf_receipt": 1,
  "request_id": "fable-2026-12-10-0007",
  "request_hash": "sha256:5c0e…aa41",
  "principal": "token:fable-node",
  "actor": "agent:claude-fable-5.2",
  "received": "2026-12-10T09:14:05Z",
  "decided": "2026-12-10T09:14:06Z",
  "deadline": "2026-12-10T09:20:00Z",
  "store": "folder",
  "owner": {"kind": "engine", "context": "ctx_h3k2", "term": 41},
  "outcome": "proposed",
  "proposal": "pkp-7tq2mzk4hxw3bd5nc6ra2yjv4e",
  "steps": [{"id": "s1", "outcome": "proposed",
             "target": {"path": "Projects/Roof.md", "id": "pk_q3m7c2xw5kaxrt2bn4dz"},
             "checked": {"raw_hash": "sha256:4be1…c07a", "instance": null},
             "post": null,
             "diagnostics": [{"code": "owner-unknown", "severity": "warning", "effect": "hold",
                              "part": "operations", "step": "s1",
                              "message": "Obsidian is open and the bridge is disabled."}]}],
  "recovery": null,
  "run": "run-8z2k"
}
```

- A receipt includes the request id, the owner, its context and term, every checked precondition, each target and
  the store. An applied step includes the new raw hash. A contested, held or proposed step includes the observation
  that blocked it. A `partial` or `unknown` receipt includes `recovery`: what is where, and what will finish it.
- Receipts are engine state on the writer's device, not vault files ([Files §3.2](pkf-0.17-files.md)). They are
  durable: the backup of the writer's device captures them ([Core r17 §8](../engine/core-r17.md)), the applier's
  own backup included, because a backup of another copy cannot reconstruct an unpublished receipt.
- A restored writer is a new writer: it takes a new term (§7.8) and, as an applier, asks for every outcome
  published under earlier terms before it applies anything (§7.9).

**Receipts of live steps.** A step applied to a live note (§8.6) records, beside the members above, a `live` member
and the flush state:

```json
{"id": "s1", "outcome": "applied",
 "target": {"path": "Projects/Roof.md", "id": "pk_q3m7c2xw5kaxrt2bn4dz"},
 "checked": {"raw_hash": "sha256:77c3…02bd", "heads": ["0b8e4c…a1f2"]},
 "post": {"raw_hash": "sha256:e019…6a4c", "heads": ["31f9aa…c2d0"]},
 "live": {"document": "automerge:2pWqH8YbXk3sJ5mTcVf9rLzN4dA", "session_term": 31,
          "automerge_actor": "a3f09c1e5b7d4e2f8a6c0b9d1e3f5a7c", "change_heads": ["31f9aa…c2d0"],
          "coarse": false},
 "flush": "done",
 "flushed": {"raw_hash": "sha256:9a4e…5f12", "heads": ["4d02b1…8e6a"], "at": "2026-12-10T09:14:08Z",
             "receipt": "flush:automerge:2pWqH8YbXk3sJ5mTcVf9rLzN4dA:118"},
 "diagnostics": []}
```

`checked` is the state of the document the edit was computed on (§8.6), `post` the text right after the change,
`live.change_heads` the heads of the change itself, `live.automerge_actor` the Automerge actor it was made under
(§8.11). While the change is not yet flushed, `flush` is `pending` and `flushed` is `null`; the writer updates the
receipt when the flush commits, and `status` returns it (§3.6).

**Flush receipts.** Every flush (§8.7) is itself a level-2 submission with a receipt, keyed by the request id
`flush:<document URL>:<flush seq>`, where the flush seq counts the document's committed flushes from 1. A flush
receipt is an ordinary receipt (its one step is the `document` update of the note, `actor: "process:plainkeep-live"`)
with a `flush` member:

```json
"flush": {"document": "automerge:2pWqH8YbXk3sJ5mTcVf9rLzN4dA", "seq": 118, "session_term": 31,
          "trigger": "idle",
          "from": {"raw_hash": "sha256:4be1…c07a", "heads": ["5c20aa…19be"]},
          "to": {"raw_hash": "sha256:9a4e…5f12", "heads": ["4d02b1…8e6a"]},
          "actors": [{"actor": "human:anna", "changes": 41},
                     {"actor": "agent:claude-fable-5.2", "changes": 1, "requests": ["fable-2026-12-10-0007"],
                      "runs": ["run-8z2k"]},
                     {"actor": "outside:git", "changes": 1}],
          "outside": [{"source": "git", "from": "sha256:4be1…c07a", "to": "sha256:6d1c…aa03"}]}
```

`actors` lists, once each and ordered by actor string, every PKF actor whose Automerge changes lie between the two
heads (in `to`'s history and not in `from`'s), with the number of changes, the request ids (§3.1 `request_id`) of the
submitted edits among them, and the run ids those requests carried (§7.11) (§8.11). `from` is the store state the
flush replaced (§8.2). The Git bridge writes one `PKF-Actor:` trailer per entry whose actor is not `outside:…` and one
`PKF-Request:` trailer per request id when it commits the flushed state; outside sources are named in the commit
message, without a trailer ([Hosts §3.5](pkf-0.17-hosts.md)).

### 6.8 Delivery, re-delivery and retention

- A copy treats a proposal file as delivered only when it parses, its uid verifies, its outcome chain verifies, and
  every payload it references is present and verified. Until then it is `held` (`payload-missing`) or
  `proposal-invalid`; a partly delivered file is never applied.
- The same uid delivered twice is the same proposal. **A decided proposal is never applied again**: the applier keeps
  a ledger of decided uids in its durable state. If a carrier, a restore or a Git revert brings back a proposal file
  without its terminal outcome, the applier re-appends the outcome it recorded and does nothing else.
- A decided proposal MAY be moved to `plainkeep/proposals/archive/<YYYY>/` after the retention the vault's policy
  sets (Core's default: 90 days). Removing an archived proposal is the person's act. Neither changes an outcome.

### 6.9 Proposals in a Git repository

In a vault that is a Git repository ([Hosts §3](pkf-0.17-hosts.md)), a proposal MAY be carried as a **branch and a
pull request**; the merge is the acceptance. This is the natural route at A0 and A1, where an agent works in its own
clone and the organisation reviews in its Git host.

| Proposal concept | Git form |
|---|---|
| The proposal | A branch `pkf/proposal/<uid>` from base commit `B` of the target branch, and a pull request from it |
| Its steps | Commits on the branch that apply every step, written by a checked writer on a working tree exclusive to it (§2.2, rule 3) |
| The record | `plainkeep/proposals/<uid>.md`, added on the branch, with `carrier.git.base` set to `B`; `pre` are the raw hashes at `B`, `post` the raw hashes on the branch |
| Review | The pull request's diff, with the record's rendering; approval on the head commit being merged |
| The fresh check | A required status check, the kit's `pkf proposal check --git`: for every step, the target's bytes at the target branch's head equal `pre` (or, for a rebaseable step, its own preconditions hold there and the merge result equals the edit recomputed on those bytes), the merge result equals `post` for every other step, and the merge introduces no blocking fault (§5.5) |
| Acceptance | The merge, by a person with write permission, after the check passed on the commit being merged. The host SHOULD dismiss approvals when new commits are pushed, so an approval binds the reviewed commit |
| Stale | The check fails: the branch is updated by the proposer (new commits, a new uid, a new review) or closed |
| Applied | The merge commit is the receipt. A proposal record with `carrier.git` that is present on the target branch was merged; an applier that finds one records `applied` with the merge commit id |
| Rejected or withdrawn | The pull request is closed without merging. Nothing lands on the target branch; no outcome record is needed |

The Git form needs no plainkeep software beyond the kit's check: GitHub, GitLab or Forgejo enforce who may merge.

**Live notes and the Git bridge.** The Git bridge ([Core r17 §11](../engine/core-r17.md)) commits **flushed states
only**; it forces a flush of every open session before it pins the tree it commits (§8.7). A branch proposal (§8.10)
that the bridge carries to a Git remote is an ordinary proposal file whose steps are the record's (§6.3), and its
Git branch holds the branch's text: a reviewer on GitHub sees the same diff. When that pull request is merged, the
merge reaches the live note as an outside edit (§8.8) and the applier records `applied` with the merge commit id,
as for any Git-form proposal.
[Hosts §3](pkf-0.17-hosts.md) gives the host settings and the measured behaviour.

---

## 7. Level 2: plans, recovery and fencing

Level 2 adds what a writer needs when it serves many callers, writes many files per request, crashes, and shares a
vault with other copies: plans with dependent steps, intent journaled before any mutation, recovery, held steps that
resume, fencing by term, an applier for proposals, and receipts for effects outside the vault. Core implements it
([Core r17 §4.4](../engine/core-r17.md)); another service may.

### 7.1 Plans and id steps

Every change a level-2 writer makes, from a person, an agent, a module or an applied proposal, is a **plan**: a batch
(§4.7) whose steps carry their target, base and dependencies.

**Id steps.** A plan that creates a durable reference ([Files §12.2](pkf-0.17-files.md): a citation, a saved agent
reference) to a note without an id includes, before the reference, a step that writes the id into the target
(`assign_id`, §4.3). The reference step depends on it and runs only after the id step was verified by re-reading the
file. If the id step is refused or proposed, its dependent reference is held. A create that requires an id renders
it in the first bytes (§4.2). An id namespace that has not been activated needs the activation preview
([Files §4](pkf-0.17-files.md)) before the id step can commit.

**Link rewrites** in a plan name the intended id or a verified explicit target and the occurrences they change.

### 7.2 The plan state machine

One journal per vault context drives every plan through the same states. Recovery replays it idempotently. Where the
journal lives is Core's ([Core r17 §§3, 4.4](../engine/core-r17.md)); what it records, and when, is normative here.

1. **Lock and recover.** Take the writer lease for this context with its term (§7.8), and recover any unfinished
   plan (§7.5) before admitting a new one.
2. **Journal the intent.** Record the request, its request id and hash, the actor, the deadline and the term, before
   any check that could lead to a mutation.
3. **Validate** the plan on its predicted result: introduced faults (§5.5), gates, targets, bases, placement and
   authority (§5.6). On ordinary creation, report typed relations whose resolution changed and offer their repair
   as a separate request; the create never inserts a body rewrite of another note.
4. **Render and persist payloads before acknowledging.** Render every file payload against the **predicted** index
   (the plan's own moves applied in memory), write it aside, hash it and journal the hash. A payload that later fails
   its hash is `contested` and never written.
5. **Apply** the steps in dependency order through the owner (§5.4), each with its exact checks. Before each
   mutation, journal the step as `applying` with its base and postimage hashes; after it, journal `applied` with the
   verified raw hash. A rebaseable step recomputes from fresh bytes (§4.4) and journals the fresh precondition. A
   reference rewrite recomputed from newly read bytes keeps its intent only when those bytes establish the same
   target and the same affected occurrences; when the new bytes leave intent uncertain, the step is `held` for
   review. Native inbound rewrites by a host finish before the writer prepares its own repairs. A step on a **live
   note** is handed to its session writer and applied to the live document (§8.6); it is journaled `applied` when
   the change is durable in the live service's storage, and its dependents wait for its flush (§4.7).
6. **Hold or propose** the steps that cannot commit now (§§5.7, 6.1), and decide their dependents (§4.7).
7. **Post-validate by re-reading.** Every touched file is read again and its actual link occurrences parsed. The
   plan's own occurrences must reach their intended ids or targets, and every new occurrence of a name the plan
   touched (the old and new names of every moved file) must still reach what it reached before. A changed occurrence
   is `contested`. (0.7 checked only the links the plan meant to write, and reported done while `[[alpha]]` on disk
   reached another record.)
8. **Journal the outcome** and the receipt (§6.7), then acknowledge.
9. **Result**: `applied`, `partial` (with the held, proposed and contested steps and their recovery details,
   persisted), `proposed`, `held`, `contested`, `refused` or `unknown`. A plan with problems is never `applied`.

### 7.3 Committing to a folder store

On a folder ([Storage §4](pkf-0.17-storage.md)), a level-2 writer **never destroys a file it did not create in the
same plan**. It moves displaced files into **custody**: a directory on the same volume that no carrier, editor or
other process writes, outside every replicated folder ([Core r17 §4.4](../engine/core-r17.md) places it).

- **Replace.** Exchange the payload with the target where the volume has an atomic exchange, the displaced file going
  into custody; otherwise rename the old file into custody, then the payload into place with no-replace. **Taking
  custody is the compare step**: the custody file is checked for target, exact raw hash and observable instance. A
  mismatch restores custody only safely (no-replace) and contests the step.
- **Remove.** Rename into custody, then check the exact precondition as above.
- **Move** is verified: the source is captured into custody, its target and base are checked, and only then is it
  placed at the destination with no-replace. Between capture and placement the file is at neither path; on a weak
  volume the capture precedes the copy, and recovery puts the source back when the copy is unproven. (In 0.7 a
  different record that had taken the source path was moved and the plan said done.)
- **Create.** Render the full initial payload, with any required id and the initial status. Write it aside, then
  place it with a no-replace rename or link; on weak volumes as below.

**Retention.** Displaced files stay recoverable under a visible policy (age and total size). Evidence that a process
holds a file (descriptors **and memory mappings**) is a reason to keep it, never proof that releasing it is safe: a
writable mapping outlived its descriptor and wrote into a released file, losing 5 of 5 writes in 0.7; descriptors
alone lost 5 of 5 on every Linux file system, where `/proc/*/maps` matched by inode number lost none (W29). Some
processes can never be inspected (other users', non-dumpable ones, and on Linux other PID namespaces and hidepid,
invisibly), so **release is never automatic**: cleanup is a command, run by a person or by a policy the person set,
that makes a holder pass, re-hashes, removes, and reports that its guarantee is incomplete. A retained file whose
bytes changed was written after custody: its bytes are imported as a candidate value and reported.

**Durability.** A step is durable when its bytes **and its name** are (W30, W31):
- every payload and custody file is `fsync`ed **before** it is renamed: renaming a file whose data was not flushed
  left an empty or zero-filled file after a simulated power cut on ext4, XFS and btrfs, even with its directory
  synced;
- every rename, exchange, link or unlink is followed by an `fsync` of **the directories it touched, the source
  first**, before the journal records the step. ext4 and XFS make an earlier rename durable through any later
  `fsync`, because their journals are ordered; btrfs does not: without directory syncs, acknowledged removes and
  plans came back after a cut in 28 of 118, 85 of 243 and 60 of 389 crash states, and with them in none of 1,056;
  syncing the destination directory first left a file at both names;
- one full flush per plan, on the journal, then covers the plan; a bulk plan writes every file aside, flushes each,
  renames, then syncs each touched directory once (per-file full flushes cost 27–46 s for 4,290 files on macOS);
- on macOS `fsync()` does not flush the drive's cache and `F_FULLFSYNC` does, at about 3 ms; on Linux `fsync()` is
  the full flush. Whether APFS needs the directory syncs is untested; the rule applies there too (W36).

**Weak volumes.** On macOS, FAT32 and exFAT have no no-replace rename and no hard links, and no file id proves a file
is the writer's own: an empty file's id is synthetic and reassigned at every mount, and a re-created file got the
same id in 20 of 20 tests. There a create writes its payload with one `write()` after `O_EXCL`; recovery never
extends a file in place; if recovery sees the payload at the destination but cannot establish that the plan created
it, it records the matching bytes and holds dependent steps, keeping both the observation and the staged payload for
explicit repair. On Linux these volumes have no-replace rename and take the ordinary path. On both, **no FAT volume
survives a power cut** (`sync(2)` and `syncfs` send no cache flush; cuts left files that read EIO and records at
neither path, W34): a writer there, like a phone, promises *written*, not *durable*, and reports
`durability-written-only`.

**Tested.** `proto/review4/mutation/`: a kill at every step of 11 plan and volume combinations (586 kill points), each
recovered twice and retried with the same request, no failure; three deliberately injected bugs caught; the
held-descriptor grid, none lost. `proto/real/linux/`: 1,173 SIGKILL points on six Linux file systems, no failure;
power loss replayed through a block-level write log at every flush point, every write, and random reorderings of
unflushed writes on ext4, XFS and btrfs: 3,946 crash states of custody steps, mixed plans, segments and backups, none
failed, fsck clean. These migrate to the kit's `vectors/operations/` as recovery fixtures with expected receipts.

### 7.4 Committing to a database store

In the database encoding ([Storage §5](pkf-0.17-storage.md)) **the database is the source of truth**: the exact
bytes of every note and text file up to 8 MiB are rows of a content-addressed `contents` table, other files' bytes
are objects in the bucket addressed by their raw hash, `entries` says where each path's bytes live, a manifest lists
the vault, and a **head** row names the current manifest. A plan commits by:
1. putting every new **bucket** object first, outside the transaction, and verifying it (its key is its raw hash, so
   a put is idempotent; an object no head names is collected by retention);
2. in **one database transaction**: inserting every new `contents` row (keyed by raw hash, so an insert of bytes
   already present changes nothing), updating `entries` for each step's path, inserting the new manifest, advancing
   the head by **compare-and-swap** from the head the plan was checked against, presenting the writer's term
   (§7.8), and updating the decoded index rows of the paths it changed;
3. acknowledging only after the transaction has committed.

The bytes check of every step is made inside that transaction: the path's current entry must still name the base's
raw hash (§5.3). If the head moved, the writer re-reads the changed entries: unchanged entries keep their checks;
changed ones are rebased (§4.4) or contested; then it retries the transaction. An atomic batch is one transaction
(`describe.atomicity: "store"`). Decoded rows are an index: dropping them and rebuilding from `contents` gives the
same rows ([Storage §5](pkf-0.17-storage.md)), so a writer never treats them as the bytes. Nothing is destroyed: an
old manifest still names every displaced `contents` row and object until retention removes it.

A **flush** of a live note (§8.7) is an ordinary commit of this kind, with one step: one transaction writes the
note's new `contents` row, its entry, the manifest, the head and the decoded rows.

### 7.5 Recovery

At start, and before admitting a new plan, the writer replays every unfinished plan in its journal. For each step:

| Journaled state | What recovery does |
|---|---|
| intent only (before step 4 of §7.2) | Re-run the plan from validation, with fresh checks; or, past its deadline, record `refused` with `deadline-expired` |
| payloads rendered, step not `applying` | Apply the step with fresh checks |
| `applying` | Read the target. Its raw hash is the postimage: the step applied; verify and journal `applied`. It is the base: the step did not apply; apply it with fresh checks. A custody file exists for it: follow the custody rules (§7.3) to put the plan's files where the journal says. Anything else: `unknown`, keep every observed byte, hold dependents, and report both hashes for reconciliation (`effect-unknown`) |
| `applied` | Continue with dependents; then post-validate (§7.2, step 7) |
| atomic batch, some steps `applied` and one failed | Revert the applied steps through checked writes (§4.7) |
| outcome journaled, not acknowledged | Nothing to do: the receipt is returned to the next `status` or retry |

- **Unreadable engine files are evidence**, never fatal: torn custody metadata, payloads or segments are kept and
  reported (`recovery-evidence`), and only the writer's own temporaries are removed (W35). (The prototype's recovery
  crashed on such files under simulated power loss on FAT.)
- Recovery is idempotent: running it twice gives the same journal and the same files.
- A writer restored from a backup, or whose journal was rolled back, is a new writer: it takes a new term (§7.8),
  rebuilds its view of the vault, and treats its journal's unfinished plans as `unknown` until reconciled against the
  files.
- **Live notes** recover by §8.4 (a lost session writer) and §8.7 (a flush interrupted between its journal entry and
  its commit). A step journaled `applying` on a live note is found applied when the live document contains a change
  carrying its request id (§8.11), and not applied otherwise; it is never `unknown` on that account, because the
  document's history answers the question.

### 7.6 Applied but unconfirmed

An editor can overwrite a change the writer has just applied: Typora did so silently for every change made up to
0.65 s before its own save (24 of 24), its "reload" answer once restored the pre-edit version, and a vim save landed
over a plan's payload in 454 of 675 races (W45, W48). So after applying a step to a file, the writer keeps that step's
base and payload until an observation shows the payload or a descendant of it. If the next bytes at the path do not
contain the payload's change (a three-way diff against the kept base), the writer records **`overwritten-after-apply`**
with both values, shows it for review, does not re-apply, and reports the step `contested` and the plan `partial`,
never `applied`. A vim save over a payload imports the payload as a candidate value.

### 7.7 Held steps and resuming

A `held` step is not final. The writer keeps it with its reason and re-decides it when the reason clears (the
diagnostic names the event: bytes arrive, an identity resolution is verified, an owner registers, a dependency
applies, a payload arrives, the header is fixed), or at the request's deadline, whichever comes first. Resuming
re-runs all three checks fresh, exactly as a new commit: a held step never commits on the evidence it had when it was
held. At the deadline, a held step that did not commit is `refused` with `deadline-expired`, unless it was a proposal,
whose own `expires` governs (§6.6). A held step's receipt shows `held` until then, and `status` returns its current
state.

### 7.8 Fencing terms

A lease or a role can be lost without the holder knowing: a laptop asleep, a node partitioned, a process frozen.
**Effects are fenced at the point of effect**: a writer presents its **term**, and the store, the applier's readers
or the provider refuses a stale term.

- **A term** is a non-negative integer attached to one **authority**: a vault context's write-owner lease, a database
  store's head, a live note's **path** (its session term, §8.4), the applier role (§7.9), or a provider's effect
  scope (§7.10). It strictly increases each time the
  authority is acquired, handed off or taken over, and is never reused.
- **Presenting it.** Every mutation, outcome record and effect carries the term under which it was decided. A writer
  keeps its term for the life of its lease or role, and journals it with every step.
- **Checking it** at the point of effect:
  - a **native folder store** checks the presented term against the lease's current term under the lease lock,
    immediately before each publish; a writer whose lease was taken over finds a higher term and stops
    (`term-stale`);
  - a **database store** keeps the highest term it has seen with the head; a head swap that presents a lower term is
    refused (`term-stale`), and a swap that presents a higher term records it ([Storage §5](pkf-0.17-storage.md));
  - a **live note's path term** is checked in the same commit as the store term: a write to a path that has a session
    term commits only when it presents that path's current term, so only the session writer (and its flushes)
    can write a live note while its session is open; any other writer is refused with `term-stale` and resubmits
    through the session writer (§8.4);
  - **outcome records** carry the applier term; a reader refuses an outcome record whose term is lower than the
    applier term in force, unless it lies within the frontier a handoff or retirement fixed (§7.9). A refused record
    is kept as evidence and reported (`term-stale`);
  - a **provider** that supports conditional requests is called with the term (or a fence token derived from it) and
    refuses a stale one; a provider that does not is called only after the job re-checks its authority under the lease
    immediately before dispatch (§7.10).
- **What a term cannot fence.** A disconnected copy that writes its own folder, which a carrier later delivers,
  cannot be stopped by any store: the carrier owns those bytes. They arrive as an outside edit ([Core r17 §4.5](../engine/core-r17.md)):
  observed, compared, kept, and never trusted as a proposal outcome. This is why a lost applier's uncertain proposals
  are held for a person (§7.9).

### 7.9 The applier: handoff, loss and retirement

**One applier.** Exactly one writer applies proposals for a vault at a time, normally the person's main computer.
In a vault with `replication`, it is the member whose record says `applies_proposals: true`, with its
`applier_term` ([Capabilities §2](pkf-0.17-capabilities.md)). Without replication, it is the vault's single write owner
(§5.4), and its owner term is its applier term. In the Git form, the Git host's merge is the applier (§6.9). Two
writers that both claim the role, under the same or unordered terms, **fence proposal application** until a person
chooses (`applier-conflict`). An outcome record from any writer that is not the applier for its term is refused and
kept as evidence.

**Live notes.** An accepted proposal whose target is a live note, a branch proposal or a file proposal, is carried
out by the applier **through the note's session writer** (§§6.5, 8.4): the applier decides and writes the outcome
record under its applier term, and the session writer makes the change under the path's session term. The applier
loses nothing when the session writer changes hands: an unfinished merge is found in, or absent from, the document's
history (§7.5).

**Handoff.** The current applier hands off in this order:
1. stop accepting new acceptances;
2. **drain** in-flight work: finish every `applying` plan, or record the outcome it reached;
3. write every outcome record it holds;
4. write the handoff record ([Capabilities §2](pkf-0.17-capabilities.md)) naming the successor, the new term
   (its own plus one), and its **frontier**: its last `(term, seq)` and the uids of every proposal it left pending or
   held.

The successor starts only after it holds the handoff record and every outcome record up to the frontier. Readers
accept the old applier's outcome records up to its frontier and refuse later ones.

**Loss.** A lost applier cannot hand off. Then:
1. **proposal application is frozen**: nobody applies until a successor is promoted;
2. the lost applier is retired by the ceremony of [Capabilities §2](pkf-0.17-capabilities.md), which fixes its
   frontier from the outcome records the remaining copies hold;
3. a successor is promoted with a higher term. The promotion takes effect only once the old applier is **effectively
   fenced**: every store that checks terms (the owner lease on the successor's copy, a database head, a node's lease)
   has recorded the new term;
4. every proposal without a terminal outcome within the frontier, and every proposal the old applier may have been
   applying, is `held` with `applier-lost` for a person to reconcile against the files. Such proposals are never
   applied again automatically; the person records a `reconcile` decision (§6.4) for each;
5. an outcome record from the old applier that arrives later, beyond its frontier, is refused and kept as evidence.

### 7.10 Effects beyond the vault

A module or job that calls a provider with an effect (sends a message, charges, posts, calls a remote model with
data) follows the same discipline ([Core r17 §6.3](../engine/core-r17.md)):
- before the call, it writes a durable **pending** receipt; after it, the result;
- a crash between the two leaves **`unknown`**, never a silent retry: the job retries only when the provider offers a
  deduplication key, and otherwise asks a person. A provider timeout is `unknown`, not failed. (In 0.7 a call that
  succeeded just before the worker died was made again; now a kill at any point of the 30-case grid gives at most one
  effect.)
- every effect call carries the job's term (§7.8); the job re-checks its authority under the lease immediately before
  dispatch, and revocation is serialized with dispatch (§5.6);
- cancellation reports whether the work ran, did not run, or is unknown.

### 7.11 Runs and revert

A submission MAY carry a **run** id that groups the receipts of an agent's or a module's work. A run's status is
derived from its receipts: *unfinished*, *applied*, *partial*, *refused*, *reverted*, with the number of review
items. **Revert** is a plan of its own, with its own run id, idempotent by the key `revert:<run>`: text is merged
three ways line by line (a person's change that overlaps the run's change is a conflict, kept with a review item); a
rename is reverted only if the file is still where the run put it and the source path is free; a create only if the
file is unchanged. Custody that a revertible run's receipts refer to is pinned until the run is released. In the
test, reverting a run after a person had edited its results met all 9 expectations, kept every edit, and left 3
conflicts for review. Revert is Core's ([Core r17 §4.4](../engine/core-r17.md)); it is not a request of this part in
0.17. On a live note, a revert is computed the same way against the live text and applied as splices by the session
writer (§8.6), attributed to the actor who asked for it; Automerge's history is never rewritten.

---

## 8. Live documents and sessions

This section is the `live-session` claim. It lets several people and agents edit one note at the same time, in the
local-first style of Ink & Switch: the note's whole file text is held in an [Automerge](https://automerge.org)
document, every participant's edits merge, and the merged text is written back to the store as ordinary note bytes
through the checked write of §§2–7. The format does not change. An implementation without `live-session` keeps the
0.16 rules for every note: one owner per context, and a writer whose base is stale gets `contested`.

Everything in this section is `staged`: it is specified from the Automerge, automerge-repo and samod documentation
listed in [Page 37](../pages/37-live-editing-decisions.md), and has not yet run against a real implementation. The
kit's live vectors (§10.6) are its entry test.

### 8.1 Overview

```
 participants: the web app, the app, Obsidian through the plugin        agents, scripts, modules
          │  automerge-repo sync over a WebSocket (§8.5)                   │  Operations requests (§3)
          ▼                                                                ▼
 ┌──────────────── live service · session writer of path P (§8.4) ────────────────────────┐
 │  live document automerge:<id>    root { source: "<the whole file text>", pkf: {…} }     │
 │  branches: forks of the document, merged by a person in whole or by hunk (§8.10)       │
 └───────────────┬───────────────────────────────────────────────▲────────────────────────┘
                 │ flush: a checked write, base = last flushed     │ outside edit X → Y:
                 │ raw hash (§8.7)                                 │ three-way merge (§8.8)
                 ▼                                                 │
        store: P's note bytes (database or folder) ◄── Git pull, SQL edit, carrier, folder edit, script
```

What this section promises:

1. **The store holds only flushed states.** The bytes of a live note in the store are always the UTF-8 encoding of
   one state of its live document, written by a checked write whose precondition is the previous flush. Readers,
   carriers, the Git bridge, transfers and take-out see ordinary notes.
2. **No change is silently lost.** Concurrent edits merge; a change made outside the session is merged three ways
   with the live edits made since its base, a known state (§8.2); a change that cannot be merged three-way is kept
   and offered to a person as a proposal. Where merging may have blended two people's edits of the same line, it is reported.
3. **One writer per live note.** While a session is open, the live service is the path's session writer and holds
   its session term. Every other write to the path goes through it, and the store refuses any write that does not
   present that term.
4. **Every change is attributed.** Every Automerge change maps to a PKF actor, and every flush lists the actors whose
   changes it contains.

**The sync channel is not an Operations request.** Participants exchange Automerge changes with the live service
over the automerge-repo sync protocol, on a WebSocket endpoint the service names in `describe.live.sync`. This part
does not define that protocol. It defines who may use it (§8.5), what the session writer does with what arrives, and
the Operations requests around it: `join` (§8.5), `branch_open`, `branches`, `branch_propose` and `branch_discard`
(§8.10). An agent never needs the CRDT: it reads and submits Operations requests, and the session writer applies them
(§8.6).

### 8.2 The live document

A **live document** is one Automerge document for one note. The **flusher** creates every live document: the
session writer (§8.4), which under live-document replication is the applying member's live service
([Capabilities §2.6.4](pkf-0.17-capabilities.md)). It creates the document when the note first becomes live, from
the note's current flushed bytes, with one change by the actor `process:plainkeep-live`. (A live member that creates
a new note while offline MAY make a provisional document for it, which the flusher binds when the create applies,
[Capabilities §2.6.8](pkf-0.17-capabilities.md).)

**The root** has exactly two keys:

| Key | Automerge type | Written by | Holds |
|---|---|---|---|
| `source` | a string (Automerge 3 strings are collaborative text) | participants with the `edit` role (§8.5) and the session writer | The note's **whole file text**: header and body, a byte-order mark (as the character U+FEFF) and every CR and LF, as one string |
| `pkf` | a map | the flusher only | The **flush record**: `{"v": 1, "path": "<path>", "flushed_raw_hash": "sha256:…", "flushed_heads": [...], "flush_seq": n, "flusher": "<member id>", "applier_term": n}` |

- **Bytes and text.** The note's bytes are the UTF-8 encoding of `source`. Because only valid UTF-8 can be live
  (§8.3), decoding the bytes to the string and encoding it again gives the same bytes. Working on the file text
  rather than a parsed model keeps every byte exact, so the format is unchanged.
- **`flushed_heads`** are the heads at which `source` equals the last flushed bytes. The change that records them in
  `pkf` touches only `pkf` and comes after those heads, so the document forked at `flushed_heads` holds exactly the
  flushed text, and `flushed_raw_hash` is the SHA-256 of its UTF-8 encoding. `flush_seq` counts committed flushes
  from 1 (§8.7).
- **`flusher` and `applier_term`** name the member that made the flush and the applier term it held (§7.9). Without
  `replication`, they are the writer's context id and its owner term. Members accept a flush record only from the
  member that held the applying role for that term; any other is `flush-unauthorised`, kept as evidence and never
  materialised; of two conflicting accepted records the higher term wins
  ([Capabilities §2.6.4](pkf-0.17-capabilities.md)).
- **Nothing else is in the root.** A key a participant adds is ignored and never flushed.
- **Never in the note.** No document id, heads, actor id or `pkf` value is ever written into a note, and no key is
  added to any header. The note's bytes are exactly the text people edited.

**Document and path.** The flusher keeps the **live map** in its engine state: for each live note, the vault, the
path, the document's URL, the session state (§8.4), the session term, the last flush (raw hash, heads, flush seq) and
the **store state**, below. In the database form the live map lives in the same database as the store
([Storage §5](pkf-0.17-storage.md)); under live-document replication the sync server serves it to members
([Capabilities §2.6.3](pkf-0.17-capabilities.md)). The live map is authoritative; `pkf` is a copy so that a document
read on its own (a take-out `.automerge` file, §8.11) says what it is. When they differ, the flusher rewrites `pkf` in
its next change.

**Known states.** A **known state** of a live note is a pair (raw hash, heads) such that the document's text at those
heads, encoded as UTF-8, has that raw hash. Its kinds are `flush`, `materialised`, `bound-save` and `merged`
([Capabilities §2.6.2](pkf-0.17-capabilities.md)). The **store state** is the known state the store holds now: the last
flush, or, after an outside edit in the store was merged, that `merged` state (§8.8). It is the precondition of the
next flush (§8.7) and the base of the next outside edit at the store. Every other location (a member's folder) keeps
its own last known state, as Capabilities §2.6.2 says.

**Renames.** The live map follows a note when its rename is established: a rename made through this part (§8.6), a
rename a host reports through its bridge, a rename the Git bridge reports with identical bytes, or the note's id
found in a header at a new path. The flusher then updates `pkf.path`, and the note's session moves with it
under a new session term at the new path, above any term that path has held ([Storage §5.7](pkf-0.17-storage.md)); the
receipt reports the new term. A path that merely disappears is an observation, never a rename or a delete ([Files §13.6](pkf-0.17-files.md)):
flushes are held (`flush-held`, §8.7) until the note reappears or a person decides.

**Retirement.** A document is **retired** when its note is deleted through this part, when its note becomes
ineligible (§8.3), or when a person ends live editing of the note. A retired document keeps its history under the
retention of §8.11, no session opens on it, and a note created later at the same path gets a new document. If
changes reach a retired document (a participant that edited offline reconnects), the live service keeps them in the
document's history and writes a proposal (§6) with reason `live-retired`: one step, an `update` with `document` set
to the text the late changes produce, based on the path's current bytes (or a `create` when the path is free). A
person decides. The participant's `status` and the editor show the proposal.

### 8.3 Eligibility

A note can be live when all of these hold:

| Condition | `details.reason` when it fails |
|---|---|
| Its bytes are valid UTF-8 ([Files App. H1](pkf-0.17-files.md), step 1) | `not-utf8` |
| They contain no U+0000 | `nul` |
| They are at most 2 MiB (2,097,152 bytes) | `too-large` |
| It is not a bundle member ([Types §8](pkf-0.16-types.md)): bundles stay read-only | `bundle-member` |
| It is a Markdown note ([Files §5](pkf-0.17-files.md)) | `not-a-note` |
| It is not under `plainkeep/`: the manifest changes only by activation, type notes and the library lock by proposal, and proposal files only by the applier, so they keep the checked write | `system-path` |

- A request that needs a live document for an ineligible note (`join`, `branch_open`, a `submit` with `branch`) is
  `refused` with `live-ineligible` and the reason. Every ordinary edit of that note keeps §§2–7.
- **The text grows past 2 MiB in a session.** Flushes continue. The session refuses new participants
  (`live-ineligible`, `too-large`); when the last participant leaves, the final flush runs and the document is
  retired.
- **The text gains a U+0000.** Flushing is held (`flush-held`, reason `nul`) until no U+0000 remains. Participants are
  told; editing continues.
- **An outside edit brings ineligible bytes** (not UTF-8, a U+0000, larger than 2 MiB, or the note became a bundle
  member). They cannot be merged as text: `outside-edit-unbased` with reason `ineligible-bytes`
  ([Capabilities §2.6.6](pkf-0.17-capabilities.md)). In a member's folder, the member keeps them and carries them to
  the applying member as a whole-file proposal. **In the store itself** they are already the vault's bytes, and an
  outside writer is never refused: the flusher holds flushes, retires the document and reports `live-ineligible`; if
  the live text had changes not yet flushed, it writes a proposal with reason `live-retired` whose one step is an
  `update` with `document` set to the live text and base the outside bytes' raw hash, so a person chooses between
  them.

### 8.4 Sessions

A **session** is the period during which a live note's document is open. While it is open, the live service is the
path's **session writer**.

| State | Meaning | Who holds the path's session term | Writes to the path |
|---|---|---|---|
| `closed` | No participant, no change waiting to be flushed. The document may exist (dormant) or not | No session term is held: the context's owner writes the path (§5.4) | Ordinary checked writes (§§2–7) |
| `opening` | The session writer is acquiring the term and catching the document up | Being acquired | Wait in the session writer's queue (`effect-in-progress` if asked) |
| `open` | At least one participant, or changes not yet flushed | The session writer | Only through the session writer (§8.6) |
| `flushing` | Open, with a flush in progress (§8.7). Changes keep arriving; they fall after the flush's heads | The session writer | Through the session writer |
| `closing` | No participant left; the final flush is running | The session writer | Through the session writer |
| `recovering` | The session writer was lost; a successor is taking over | Being re-acquired with a higher term | `held` with `session-unavailable` |

| From | Event | To |
|---|---|---|
| `closed` | A participant joins (§8.5); a branch is opened or merged (§8.10); late changes arrive for a dormant document | `opening` |
| `opening` | The term is held and the document is caught up (below) | `open` |
| `open` | A flush trigger (§8.7) | `flushing` |
| `flushing` | The flush committed | `open`, or `closing` if no participant is left |
| `open` | The last participant leaves | `closing` |
| `closing` | A participant joins | `open` |
| `closing` | The final flush committed and no change follows its heads | `closed`: the term is released |
| any state holding the term | The session writer's lease lapses (a crash, a partition) | `recovering` |
| `recovering` | A successor holds a higher term and has recovered (below) | `open`, or `closing` if no participant is left |

**The session term.** A live note's path is an authority with its own term (§7.8). Under live-document replication
only the applying member's live service can be a session writer, and it acquires path terms under its applier term
([Capabilities §2.6.4](pkf-0.17-capabilities.md)). Opening a session, the context's owner grants the path to the
live service with a higher term, in a commit that the store records; from then on the
store refuses any write to the path that does not present that term (`term-stale`). The session writer presents it,
with the store term, in every flush. Closing a session, the session writer releases the path back to the owner with
a higher term again. In the database form the path terms are part of the store's commit
([Storage §5](pkf-0.17-storage.md)); on a node's folder store they live in Core's lease state and are checked under
the lease lock ([Core r17 §§4.6, 7](../engine/core-r17.md)).

**Opening.**
1. Acquire the path's session term (above).
2. Load the document, or create it from the store's bytes (§8.2).
3. **Catch up.** Read the store's bytes `B` for the path. If their raw hash is the store state's (§8.2), nothing
   changed. Otherwise `B` is an outside edit made while the session was closed: take it in by §8.8, with the source
   the store's head record names, or `outside:unknown`.
4. Enter `open`.

**Routing.** While the path has a session term, the context's owner forwards every write of that path (an Operations
submit, an applier's step, a module's write) to the session writer, and returns its envelope. A writer that does not
know about the session (another process, a stale lease) and tries to commit to the path directly is refused by the
store with `term-stale`; a level-2 writer then forwards. This is the difference from 0.16, where a second writer of
the same body got `contested`.

**Durability.** The live service MUST persist a change in its document storage before it acknowledges the
Operations request that made it. Participants keep their own local copies (§8.5). A flush is durable when its store
commit is (§7.4).

**The journal.** The session writer journals, in the context's journal (§7.2): the session's opening with its term;
every Operations step it applies, with the request id and the change's heads; every flush's intent (document, flush
seq, heads, raw hash, the previous flushed raw hash) before its commit, and its outcome after; the session's closing.

**Losing the session writer.** A session writer can be lost without knowing it: a crash, a partition, a frozen
process. Then:
1. The context's owner, or a successor instance of the live service, acquires the path's session term with a higher
   term (`recovering`). From that moment the store refuses the old session writer's flushes (`term-stale`); if it is
   still running, it stops at its next flush.
2. The successor loads the document from the live service's storage. Participants reconnect and sync; the
   automerge-repo protocol delivers every change the successor lacks. Changes the old session writer acknowledged
   were persisted before acknowledgement, so none is lost.
3. The successor reads the journal. A flush with an intent and no outcome is settled by the store: if the store
   holds the intent's raw hash, the flush committed and is recorded as the last flush; if it holds the previous
   flushed raw hash, it did not; anything else is an outside edit since the previous flush, merged by §8.8.
4. The successor enters `open` (or `closing` if no participant is left). Operations requests held with
   `session-unavailable` resume with fresh checks (§7.7).

While a session is `recovering`, participants keep editing their local copies; their changes merge when the
successor serves them.

### 8.5 Participants, roles and joining

A **participant** is a client joined to a session through the sync channel: the web app, the app, Obsidian through
the plugin ([Hosts §2](pkf-0.17-hosts.md)), or a watcher. It joins with a `join` request, then syncs.

```json
{"pkf_ops": 1, "op": "join", "target": {"path": "Projects/Roof.md"}, "actor": "human:anna", "role": "edit"}
```

```json
{"pkf_ops": 1, "op": "join", "valid": true, "outcome": "applied",
 "result": {"document": "automerge:2pWqH8YbXk3sJ5mTcVf9rLzN4dA",
            "sync": "wss://node.example/pkf/v1/vaults/handbook/live/sync",
            "role": "edit", "automerge_actor": "5e1b7c90d2a84f6e9b3c1a0d7f2e4b68",
            "state": "open", "heads": ["0b8e4c…a1f2", "9d13f7…44c0"], "branch": null},
 "diagnostics": []}
```

| Member | Meaning |
|---|---|
| `target` | The note, by path, id or link (§4.1) |
| `role` | `edit`, `branch` or `watch` (below). Optional: the highest role the caller's authority allows |
| `branch` | With role `branch`: an existing branch of the caller's own to join; omitted, the join opens a new one (§8.10) |

The result names the document to sync, the endpoint, the role granted, the Automerge actor id the client MUST use
for its changes on this connection, and, for role `branch`, the branch document. An ineligible note is `refused` with
`live-ineligible`.

**Roles.** The caller's authority on the note (§5.6) decides its role:

| Authority | Role | May |
|---|---|---|
| `read` | `watch` | Receive every change of the live document and of the branches it may see; send none |
| `propose` | `branch` | Edit only on its own branch; send changes only for that branch document |
| `apply` | `edit` | Edit the live text; open, edit and propose branches |

A role above the caller's authority is `refused` with `not-permitted`; a lower one is granted as asked.

**Enforcement.** The sync server (the node or the cloud) is the only path between participants. It MUST NOT accept or
relay a change to a document the connection's role does not allow it to change, nor a change whose Automerge actor is
not the one `join` assigned to that connection. (`staged`: whether automerge-repo and samod expose a point at which a
server can inspect and drop a peer's incoming changes is an open question, [Core r17 §15](../engine/core-r17.md).)

**Client rules.** A participant that edits:
1. edits `source` only with splices that capture the person's edits; it uses Automerge's diff-based `updateText` only
   where edits cannot be captured, because a diff merges less well than captured edits;
2. never assigns `source` or any other root key, and never writes `pkf`: assigning `source` would replace the text
   object, and concurrent edits to the old one would drop out of the text (they stay in the history);
3. never splits a Unicode scalar value (in JavaScript, never leaves half of a surrogate pair);
4. keeps a local copy (IndexedDB in a browser) so that edits made offline merge when it reconnects, instead of
   failing.

A client that breaks rule 2 can make a concurrent edit disappear from the text. The kit's live vectors test clients
against these rules (§10.6).

**Bound host editors.** A host editor bound to the document through a plugin (Obsidian, [Hosts §2.5](pkf-0.17-hosts.md))
is a participant like any editor. Its own saves of a bound view to its local file are **bound saves**: whole states
of the document, registered as known states (kind `bound-save`), never flushes and never outside edits. A note whose
text holds a CR or begins with a BOM cannot be bound in CodeMirror 6, which joins lines with LF; Hosts reports it
(`live-bind-unsupported`), and that editor's saves of it are outside edits (§8.8). The live document itself keeps
every CR and BOM.

**Leaving.** A participant leaves when its sync connection closes. A connection that sends nothing for 60 s is treated
as closed. Watchers count as participants: a session stays open while anyone watches it.

### 8.6 Applying Operations edits to a live note

Callers that do not speak Automerge (agents, scripts, modules, the CLI) change a live note with ordinary Operations
requests (§§3–4). The owner forwards them to the session writer (§8.4), which computes each edit with the codec on
the document's text and applies it as splices.

**The three checks in a session.** The session writer makes the checks of §5 at the moment it applies the edit:

| Check | In a session |
|---|---|
| **Target** | As §5.2, against the live text: an id is found in the live text's header; a path names the note through the live map, following renames (§8.2); a link is resolved with Files `target`, reading this note's live text. A base `instance` from a live `read` is `live:<document URL>`; if the path now maps to another document (the old one was retired), the step is `contested` with `target-changed` |
| **Bytes** | The base names a **state of the document**: the session writer must find heads `S` whose text has the base's raw hash (below). The edit is computed on that state or, if rebaseable, on the current text. A base that names no state it can find: a rebaseable edit is recomputed on the current text (§4.4); any other edit is `contested` with `precondition-failed` |
| **Owner** | The session writer holds the path's session term and the store term at the moment it applies the change; otherwise `term-stale` and it stops (§8.4) |

**Finding the base's state.** The session writer looks, in this order:
1. if the base names `heads`: every head must be in the document's history and the text at those heads must have the
   base's raw hash; otherwise `contested`, `precondition-failed`, with `details.reason: "heads-mismatch"`;
2. the current text, if its raw hash is the base's;
3. a state it served recently: the session writer MUST remember, for at least 10 minutes, the heads of every state
   whose raw hash it returned to a caller (a `read`, a `preview`, a submit's `post`), and the last flush;
4. none: the base names no known state.

**The algorithm.** For one edit of a live note:

```
1. Run the target and owner checks. Find S, the base's state (above); let C be the current heads.
2. Choose the text to compute on:
   - a rebaseable edit (§4.4): the current text, at C. Drop edits already satisfied; check each edit's own
     precondition there (failure: contested, self-precondition-failed). This is §4.4 on the live text;
   - any other edit: the text at S. If S was not found: contested, precondition-failed;
   - a request that binds a preview (§3.5): the text at the previewed heads, never recomputed.
3. Compute N, the edit applied to that text T, by §4 and Files App. H: exactly the bytes a file write would produce.
   If N == T: applied, already: true. Validate what N introduces (§5.5) against T; a blocking fault refuses.
   Header edits on a header Files makes read-only are held (header-read-only); a body edit across a disputed
   boundary is held (boundary-disputed); while header-merge-invalid holds, every structured edit is held (§8.8).
4. Turn T → N into splices (below).
5. Apply them in ONE Automerge change, under the Automerge actor mapped to the request's actor (§8.11), with the
   message "pkf-request:<request_id>":
   - computed at C: applied to the document directly;
   - computed at S ≠ C: applied on a fork of the document at S, and the fork is merged into the document.
6. Persist the change; journal the request id and the change's heads (§8.4).
7. Verify by re-reading: the text at the change's own heads equals N.
8. Check overlaps (§8.9) and, after a merge, the header (§8.8).
9. Return applied with flush: "pending" (or "done" after a forced flush), pre/checked = the state computed on,
   post = the text right after step 5 (raw hash and heads).
```

- **One change per edit.** A participant receives a submitted edit whole, never half applied.
- **Rebased by construction.** An edit computed at an earlier state and merged keeps every change made since: Automerge
  inserts concurrent text beside a deleted range rather than inside it, and never deletes a character that the
  deleting change did not see. The byte check is never skipped: the session writer proves the edit was computed on
  an actual state of the note.
- **Whole replacements.** A `body` or `document` replacement is applied as the text diff from `T` to `N` (Automerge's
  `updateText` or an equivalent diff into splices), at `S`, and merged. Concurrent changes survive where the diff did
  not delete their surroundings, but the result may interleave them with the replacement. The step is reported with
  `merge-coarse` (warning, report) every time, so that its caller and the people in the session know a whole text
  was merged rather than a captured edit.
- **`replace_range`** is computed at `S` with its offsets and applied at `S`: it is exact, not coarse.

**Splices.** The splices for `T → N` are computed as a line diff, then a character diff inside each run of changed
lines, with these rules:
- **Header entries are replaced whole.** A `patch`, `unset`, `add` or `remove` of key `K` deletes the whole lines of
  `K`'s entry (from its first character through the line terminator of its last line) and inserts the new entry's
  lines, as one deletion and one insertion. It never splices inside an entry. If a participant changes the same
  entry concurrently, both entries survive the merge and the header has a duplicate key: a header Files makes
  read-only, visible to the person, rather than a silently blended value.
- **Section edits** insert or replace whole lines.
- **Character diffs** are used only inside `body` and `document` replacements, `replace_range`, and reference
  rewrites (where only the occurrence's text changes).
- **Line endings and the BOM** are characters like any other. Inserted text follows §4.3's line-ending rule.

**Positions.** PKF positions keep their 0.16 meaning: `replace_range` offsets count Unicode scalar values from the
start of the base body, and line numbers in results are 1-based lines of the text. Converting them to the index of
an Automerge splice is the implementation's. Automerge counts text positions in an encoding fixed for the document
object, which depends on the build: the JavaScript package (built from `automerge-wasm`, with UTF-16 indexing) counts
UTF-16 code units; the Rust crate counts Unicode code points by default, UTF-8 code units with its `utf8-indexing`
feature and UTF-16 code units with `utf16-indexing`, and also offers grapheme clusters (Automerge source:
`rust/automerge/src/types.rs`, `TextEncoding`; `text_value.rs`, `platform_default`; JavaScript `splice`, whose `del`
counts code units). A session writer:
1. MUST convert every position to the units of its own Automerge build, and MUST state those units in
   `describe.live.index_units` (`utf16`, `code-point` or `utf8`);
2. MUST NOT begin or end a splice inside a Unicode scalar value: not between the halves of a surrogate pair in UTF-16
   units, not inside a multi-byte sequence in UTF-8 units;
3. MAY assume that peers counting in different units can edit one document, because Automerge changes address
   characters by their own identifiers, not by these indexes. This is `staged` until the kit's live vectors run a
   JavaScript peer and a Rust peer on one document with astral-plane characters, combining marks, CRLF and a BOM
   (§10.6).

**Batches and plans.**
- **Atomic batch** with steps on live notes: each live step is computed as above and applied on a **fork** that is not
  yet merged. The batch commits as one store commit (§7.4) that includes, for each live note, a flush of the text the
  document would hold with the fork merged (base: its store state's raw hash, §8.2). Only after that commit are the forks
  merged into their documents and the flushes recorded. If any step fails, the forks are discarded: no participant
  ever sees a change of a batch that did not commit. On a folder store with `compensating` atomicity the flushes are
  steps of the batch like any other.
- **Plan**: a live step is applied as above, then flushed at once (trigger `plan`, §8.7), and its dependents run only
  after that flush committed and was verified (§4.7). Several steps on one live note chain their bases with
  `from_step`, which names the previous step's `post` (raw hash and heads).

**Renames, deletes and creates.**
- A **rename** of a live note is routed to its session writer. It flushes (trigger `rename`), then the rename runs as
  §4.5 with the flushed raw hash as its base and under the session term. On commit the live map binds the document to
  the new path, the session term moves with it, the session writer updates `pkf.path`, and participants are told.
  Reference rewrites in other notes are ordinary steps; a referring note that is live goes through its own session
  writer.
- A **delete** flushes (trigger `delete`), then runs as §4.6 under the session term, then retires the document
  (§8.2). Participants are told the note was deleted.
- A **create** never makes a live note. A session can open on the note afterwards.

### 8.7 Flushing

A **flush** writes the live document's text back to the store as ordinary note bytes.

| Trigger (`flush.trigger`) | When |
|---|---|
| `idle` | 2 s after the last change applied to the document, if the text differs from the last flush |
| `max` | 30 s after the first change not yet flushed, while changes keep arriving |
| `leave` | When the last participant leaves |
| `pin` | Before a transfer, a backup, a take-out, a snapshot export or a Git-bridge pin reads the store. The pin waits until every open session's flush has committed |
| `plan` | Before a step that depends on a live step runs (§8.6), and for a submit with `flush: "wait"` (§3.5) |
| `rename`, `delete` | Before a rename or a delete of the note (§8.6) |
| `close` | When the note becomes ineligible or a person ends live editing (§8.3) |

The times are `describe.live.flush_idle_ms` and `flush_max_ms`. An implementation MAY flush more often, never less
often.

**The procedure.**

```
1. Take H, the document's current heads, and T, its text there. Let N = the UTF-8 bytes of T, X = the raw hash
   of the store state (§8.2): the last flush, or the merged outside edit since.
2. If sha256(N) == X: record H as the flushed heads (a pkf change) and stop; there is nothing to write.
3. If T contains U+0000: hold the flush (flush-held, reason nul) and stop (§8.3).
4. Journal the intent: document, flush seq + 1, H, sha256(N), X.
5. Submit a checked write: one update of the note with document = N and base {raw_hash: X}, actor
   process:plainkeep-live, presenting the store term and the path's session term. In the database store this is
   one transaction: contents, entries, manifest, head and the decoded rows (§7.4). In a folder store it is §7.3's
   replace through custody.
6. On the outcome:
   - applied: record the flush (flushed raw hash sha256(N), flushed heads H, flush seq + 1, flusher, applier
     term) in the live map and in pkf, make it the store state, complete the flush receipt (§6.7), and mark flush: "done" on the receipt of every step whose change H
     contains;
   - contested, precondition-failed: the store holds bytes Y ≠ X, an outside edit. Merge it (§8.8), then start
     again from 1;
   - held, target-unavailable (the path is missing): hold flushes (flush-held, reason target-missing) and tell the
     participants. A person either restores the note (the next flush is then a create at the path with document N)
     or ends live editing, which retires the document (§8.2);
   - refused, term-stale: this session writer has lost the path; stop (§8.4);
   - unknown: recovery settles it from the journal and the store (§8.4).
7. If the text exceeded 2 MiB, close the session to new participants (§8.3).
```

- **A flush writes the whole state at `H`**, every participant's changes and every submitted edit included. Nothing
  chooses among changes.
- **A flush is never refused for validity.** The text is what people typed; refusing it would leave the store behind
  the people. Faults it carries are reported, as for an outside writer (§5.5), and the validation of submitted edits
  happens when they are applied (§8.6). Only the bytes check and the terms can stop a flush.
- **What a flush proves.** The stored bytes are exactly a state of the live document, and, through the precondition,
  were never written over an outside edit the session had not merged.
- **Results.** A submit to a live note returns `applied` with `flush: "pending"` (§3.5). When the flush that contains
  the step's change commits, the receipt gets `flush: "done"` and `flushed`, and `status` reports the flushed raw
  hash (§3.6). A step whose change was later edited away by a participant is still reported as flushed: the flush
  contains the change in its history, as a file contains a write a person later edited.
- **Pins and backups.** A pin waits for each open session's flush, up to its own deadline. A session whose flushes are
  held makes the pin report `flush-held` for that note; the pin then holds the note's last flushed bytes. A backup or
  a take-out therefore holds flushed states only, and says which notes were ahead.
- **Carriers.** A participant that also writes a local folder (Obsidian through the plugin) writes the local file only
  from flushed states, so a carrier always sees coherent files ([Hosts §2](pkf-0.17-hosts.md)).

### 8.8 Edits from outside the session

An **outside edit** is a change to a live note's bytes in the store that the session writer did not make: Obsidian
without the plugin, delivered by a carrier; a Git pull; an independent program's SQL edit
([Storage §6](pkf-0.17-storage.md)); a folder edit on the node; a level-1 script run by a person; a writer that went
around the session. The session writer sees one when it watches the store, when a flush's precondition fails (§8.7),
or when it catches up at opening (§8.4).

A save by a bound host editor is not an outside edit: it is a known state (§8.5). Outside edits are observed in two
kinds of place: **the store** (by the session writer) and **a live member's folder** (by that member,
[Capabilities §2.6.6](pkf-0.17-capabilities.md)). Both take them in the same way; this section defines the merge,
and Capabilities §2.6.6 which base a member's folder uses.

**Taking an outside edit in.** Let `K` = (`h_K`, `H_K`) be the location's last known state (for the store, the store
state of §8.2: the last flush, or the last merged outside edit), `X` its text, and `Y` the new bytes.

```
1. No change: sha256(Y) == h_K. Nothing to do.
2. Echo: Y is a retained known state of the document, of any kind, from any member (a flush, a bound save, a
   merged state). Record it as the location's last known state; merge nothing.
3. Unbased: Y cannot be merged three-way: its bytes are ineligible (§8.3), H_K is no longer retained, the base is
   unknown, or it is a stale save that deletes text the last materialisation inserted. This is
   outside-edit-unbased (Capabilities §2.6.6): never merged and never dropped; it is carried as a branch proposal
   (§8.10) for a person, or, for ineligible bytes, by §8.3.
4. Fork the document at H_K. Its text is X.
5. Compute the splices for X → Y (a line diff, then a character diff inside changed runs) and apply them on the
   fork in one change, by the Automerge actor mapped to outside:<source> (§8.11). The fork's heads are now H',
   and its text is exactly Y.
6. Merge the fork into the document. This is a three-way merge of Y with every live change made since K.
7. Record (sha256(Y), H') as the location's last known state, kind merged. At the store this is the new store
   state: Y is a state of the document, and it is what the store holds.
8. Report outside-edit-merged to the participants and in the next flush receipt's outside list (§6.7). Check the
   header (below) and the overlaps (§8.9).
9. At the store, the next flush writes the merged text with precondition sha256(Y).
```

- **Who merges.** At the store, the session writer. In a member's folder, the member does steps 4–7 **on its own
  copy** of the document, given the base heads `H_K`: the merge is ordinary Automerge changes, so an outside edit
  observed offline merges on reconnect like any other edit, and reaches the session writer by sync.
- **Why echoes matter.** A carrier that delivers a state the document already contains (a flushed or bound-saved
  file coming back from another device) must not merge it again: merging a known state on its own base would insert
  its text a second time.

**`<source>`** names where the edit came from: `git` (the Git bridge reports a pull or a merge), `sql` (a head the
store records with a writer the live service does not know), `folder` (a file event on a node's folder store),
`carrier` (a carrier delivered the bytes), `obsidian` (the Obsidian bridge without a live join), `script` (a
level-1 writer), `store` (the store's head record names another writer), or `unknown`. An implementation MAY add a
`.` and a detail (`outside:carrier.icloud`). The whole string is a PKF actor of the form `outside:<name>` with the
name grammar of [Files §14.1](pkf-0.17-files.md).

**When a merge breaks the header (`header-merge-invalid`).** A merge can produce a header that neither side wrote:
both edited the fence line, or one changed an entry the other deleted. Using the header rules of
[Files App. H](pkf-0.17-files.md), for a text `t` let:
- `ok(t)` be true when Files reads `t` with **no header diagnostic that refuses or holds header edits**
  (App. H4: `invalid-header`, `duplicate-key`, `fence-disputed`, `header-in-body`, `header-after-bom`,
  `header-lone-cr`). A text with no header at all is `ok`;
- `has(t)` be true when `t` has a header (App. H1).

After merging a side `Y` into a live text `L` to give `M`, the header **no longer parses** when `ok(L)` and `ok(Y)`,
and either `not ok(M)`, or `has(L)` and `has(Y)` and `not has(M)`. That is, the merge introduced the fault. `Y` is
the outside bytes here, the branch's text in a branch merge (§8.10), and the edit's postimage when a submitted edit
computed at an earlier state is merged (§8.6). If `Y` itself was not `ok`, its writer made the fault and the rules of
§4.3 apply as for any file (`header-read-only`).

While `header-merge-invalid` holds:
- every **structured edit** of the note (`patch`, `unset`, `add`, `remove`, `assign_id`, `body_edits`, reference
  rewrites, a type change), including the steps of an accepted proposal, is `held` with `header-merge-invalid`;
- `body` and `document` replacements by a caller with `apply` are allowed, with `merge-coarse`: they are one way a
  person or a tool fixes it;
- participants keep editing, and flushes continue: the flushed bytes carry the broken header, and readers report the
  Files diagnostic, exactly as for a person's own typing;
- the session raises an attention item naming the header lines, and `read` reports `live.header: "merge-invalid"`.

It clears when a later state of the text is `ok` (and has a header, when both sides had one). Held steps then resume
with fresh checks (§7.7).

### 8.9 Concurrent changes and overlaps

A CRDT merge never loses a character, but two people's edits of one line can blend. The session writer reports where
that may have happened:

- **When.** A submitted edit's change merges with a change **concurrent** with it (neither in the other's history: a
  participant's change made before its copy received the edit, or a change on the other side of a fork merge), and
  both changed the same line.
- **How lines are compared.** For each side, the session writer computes, with Automerge's diff between heads, the
  lines that side changed relative to the state both sides started from (the fork's heads for a fork merge; for a
  participant's concurrent change, the heads it depended on). An **overlap** is a line both changed, numbered in the
  merged text.
- **What it does.** It reports `merge-overlap` (warning, report) with `details.lines` on the step's receipt, where
  `status` shows it, and raises an attention item for the people in the session. The step stays `applied`. Nothing is
  undone.
- The same check runs when a branch is merged (§8.10) and when an outside edit is merged (§8.8), and its result goes
  in the outcome record or the flush receipt.

Because a header entry is replaced whole (§8.6), an overlap inside a header usually leaves a duplicate key, which
§8.8 reports as `header-merge-invalid` when the merge introduced it.

### 8.10 Branches

A **branch** is a fork of a live document on which a caller's changes wait for a person: shown as a diff, then merged
in whole, merged by hunk, or discarded, as in [Patchwork](https://www.inkandswitch.com/patchwork/notebook/). A
branch is how an agent makes a larger change, and how a **proposal** is carried on a live note (§6).

**Opening.**

```json
{"pkf_ops": 1, "op": "branch_open", "actor": "agent:claude-fable-5.2",
 "target": {"path": "Projects/Roof.md"}, "base": {"raw_hash": "sha256:77c3…02bd"},
 "summary": "Restructure the log into phases"}
```

```json
{"pkf_ops": 1, "op": "branch_open", "valid": true, "outcome": "applied",
 "result": {"branch": "automerge:4KcN7tYq2wZp9xB3mVr8sLdF6hJ",
            "document": "automerge:2pWqH8YbXk3sJ5mTcVf9rLzN4dA", "path": "Projects/Roof.md",
            "base_heads": ["0b8e4c…a1f2"], "heads": ["0b8e4c…a1f2"],
            "base_raw_hash": "sha256:77c3…02bd", "raw_hash": "sha256:77c3…02bd"},
 "diagnostics": []}
```

- The live service creates the branch as a new Automerge document that shares the live document's history up to the
  base state (an automerge-repo clone of the document at those heads), so the two can be merged. Its id is its URL.
  The base is the state the base names (§8.6), the current heads when omitted.
- Opening a branch on a closed note opens a session (§8.4): a branch needs the document.
- A branch belongs to its author (the actor that opened it) and to its note. It is visible to everyone with `read` on
  the note, who see its diff in the editor.
- The branch document is engine state of the live service. It is never flushed and never in the store's vault; it
  travels only as a proposal (§6.3).

**Editing on a branch.** A `preview` or `submit` with `branch` set applies the edit to the branch by §8.6, reading
"the document" as the branch: computed on the branch's current text (rebaseable edits) or on the base's state in the
branch's history (others), applied as splices in one change. Its result is `applied` and carries no `flush`: a branch
is never flushed. A `read` with `branch` set returns the branch's text with `live.branch` naming it. A participant
with the `branch` role edits it through the sync channel (§8.5).

**The diff and its hunks.** A branch's diff is a line diff from the **base text** (the live document's text at
`base_heads`) to the **branch text** (the branch's text at the heads under review). A **hunk** is a maximal run of
consecutive changed lines:

```json
{"id": "h-k3q7d2mzx5wb4cna",
 "base":   {"line": 14, "count": 2, "raw_hash": "sha256:51aa…0c3e"},
 "branch": {"line": 14, "count": 3, "raw_hash": "sha256:c09d…771a"}}
```

- `line` is the 1-based first line of the run in that text, and `count` its number of lines; a pure insertion has
  base `count` 0 and `line` the base line before which it inserts (one past the last line at the end). `raw_hash` is
  the SHA-256 of the run's exact bytes, line terminators included.
- `id` is `h-` and the first 16 lowercase base32 characters (RFC 4648, no padding) of the SHA-256 of the canonical JSON
  of `{"base_heads": …, "heads": …, "base": …, "branch": …}`.
- Any line-diff algorithm may compute the hunks. Once a branch is proposed, its hunks are fixed in the proposal record
  (`branch.hunks`), and every acceptance is checked against the texts, not against an algorithm: an accepted hunk's
  base lines MUST hash to `base.raw_hash` in the base text, its branch lines to `branch.raw_hash` in the branch text,
  hunks MUST NOT overlap, and applying every hunk of the record to the base text MUST give the branch text exactly
  (a record for which this fails is `proposal-invalid`).

**Proposing.** `branch_propose` writes the proposal file (§§6.2–6.3) with reason `branch`, binding the branch's
current heads (or `heads` named in the request) and listing its hunks and steps. Its result is `proposed`, with the
proposal's uid. The author MAY keep editing the branch: changes after the proposed heads are not part of that
proposal. Proposing again writes a new proposal that withdraws the earlier one (`withdraws`, §6.3).

**A `propose`-role submit.** A caller whose authority on a live note is `propose` (§5.6) and who submits to the live
text without `branch` gets a new branch, opened at the base's state, with the edit applied there, and a branch
proposal written at once with reason `review-required`. The result is `proposed`. Each such submit makes its own
branch and proposal.

**Merging** is a person's act: accepting the branch's proposal (§6.5), on a surface that shows the diff. No MCP tool
merges or accepts. The session writer carries it out:
- **In whole:** merge the branch, as forked at the reviewed heads, into the live document. The branch's changes keep
  their own Automerge actors, so the flush that follows attributes them to the branch's author (§8.11).
- **By hunk:** fork the live document at `base_heads`; for each accepted hunk, replace its base lines with its branch
  lines, as a character diff inside the hunk, in one change by an Automerge actor mapped to the accepting person with
  `via` the branch's author (§8.11); merge the fork into the live document. After any hunk has been merged, the rest
  of the branch can only be merged by hunk: a whole merge would insert the merged hunks' text a second time.
- Both report overlaps (§8.9) and check the header (§8.8). Both return `applied` with `flush: "pending"`; the outcome
  record (§6.4) names the heads before and after, and the hunks' outcomes.
- A merge needs no byte precondition: the live text may have changed since the base, and the merge keeps every
  change. **A branch proposal does not go stale.** A person who wants it applied only to an unchanged note accepts with
  `"exact": true` (§6.5).

**Discarding.** `branch_discard` by its author discards a branch that has no pending proposal. A proposed branch is
discarded by a person's `reject` (or by hunk, `reject` with `hunks`) or by its author's withdrawal. A discarded branch
is retired: kept in history under the retention of §8.11, never merged.

**Listing.** `branches` lists the branches of a note, or of every note the caller may read:

```json
{"branch": "automerge:4KcN7tYq2wZp9xB3mVr8sLdF6hJ", "document": "automerge:2pWqH8YbXk3sJ5mTcVf9rLzN4dA",
 "path": "Projects/Roof.md", "author": "agent:claude-fable-5.2", "summary": "Restructure the log into phases",
 "base_heads": ["0b8e4c…a1f2"], "heads": ["7a01c2…e93b"], "state": "proposed",
 "proposal": "pkp-4h7qz2mxk3cw5tbn6rda2yjv7e", "hunks": 3}
```

`state` is `open`, `proposed`, `partial` (some hunks merged), `merged` or `discarded`. With `branch` set, the result
also carries the diff and the hunks.

### 8.11 Attribution and history

**The actor map.** Every Automerge actor id that makes a change to a live document or a branch maps to exactly one PKF
actor ([Files §14.1](pkf-0.17-files.md)). The map is engine state of the live service:
`automerge_actor → {actor, principal, surface, via, created}`.

| Who changes the document | Its Automerge actor |
|---|---|
| A participant | The actor id `join` assigned to its connection (§8.5): fresh per connection, never reused |
| A submitted Operations edit | An actor id the session writer mints per PKF actor and per session-writer instance; two instances never share one |
| An outside edit (§8.8) | An actor id per source and session-writer instance, mapped to `outside:<source>` |
| A hunk merge (§8.10) | A fresh actor id mapped to the accepting person, with `via` the branch's author |
| The session writer's own `pkf` changes and document creation | `process:plainkeep-live` |

- Automerge requires that one actor id is never used by two writers at once; the rules above guarantee it.
- A change whose actor id the map does not know (a document restored from elsewhere, a peer that bypassed `join`) is
  attributed to `outside:unknown` and reported.
- Each change made for an Operations request carries the message `pkf-request:<request_id>`. Recovery finds a
  journaled step's change by it (§7.5).

**Attribution in flushes.** A flush's receipt lists every PKF actor whose changes lie between the previous store
state's heads and its own, with the request ids and run ids of the submitted edits among them (§6.7). The Git bridge writes one `PKF-Actor:` trailer per listed actor that is not `outside:…` and one `PKF-Request:`
trailer per listed request id when it commits the flushed state (§9).

**History.** Keystroke-level history is engine state of the live service, stored as [Storage §§8–9](pkf-0.17-storage.md)
says. After a retention period the service MAY compact it down to the flushed states. Compaction never changes the
text at any state it keeps, and MUST keep:
- the heads of the last flush and of the store state, and every flush state for at least the retention period
  ([Capabilities §2.6.11](pkf-0.17-capabilities.md));
- the base heads of every open branch and of every pending branch proposal;
- every change made for a request whose flush is still pending, with its message.

(`staged`: how Automerge's own compaction can keep chosen heads is an open question, [Core r17 §15](../engine/core-r17.md).)
Take-out MAY include each live document and branch as an `.automerge` file in an opt-in host-state set
([Storage §9](pkf-0.17-storage.md)), readable by any Automerge tool; by default it exports flushed bytes only.

### 8.12 What everyone else sees

- **The format is unchanged.** No CRDT data, document id or new key is ever in a note ([Files](pkf-0.17-files.md)).
- **A0 and A1 never see a live document.** A folder, a Git repository, Obsidian without the plugin and the kit's `pkf`
  script see only flushed notes. Their edits reach a session as outside edits (§8.8).
- **A2 and A3 without a live service** have no sessions; every note follows §§2–7.
- **The Git bridge** commits flushed states; **transfers, backups and take-out** pin after a flush (§8.7).
- **Proposals stay files.** A branch proposal is a proposal file like any other, readable without plainkeep, and
  usable as an ordinary proposal where the branch does not exist (§6.5).
- **Without `live-session`**, an implementation keeps Operations 0.16: one owner per context, and a writer whose base
  is stale gets `contested`.

---

## 9. Surfaces

One operation means the same thing on every surface: the same request object, the same checks, the same envelope.
A surface adds only transport and authentication. Core implements the CLI, MCP and HTTP columns
([Core r17 §11](../engine/core-r17.md)); the kit's `pkf` script implements level 1 ([Suite §4](pkf-0.17.md)); the
Git column is how a repository without either expresses the same thing ([Hosts §3](pkf-0.17-hosts.md)).

| Operation | CLI (Core) | MCP tool | HTTP (`/pkf/v1/vaults/{vault}`) | Kit's `pkf` script (A1) | Git |
|---|---|---|---|---|---|
| `read` | `plainkeep read <path\|id>` | `pkf_read` | `POST …/read` | `pkf read <path>` | `git show <rev>:<path>` |
| `snapshot` | `plainkeep snapshot` | `pkf_snapshot` | `POST …/snapshot` | `pkf snapshot` (optional) | A commit id: `git rev-parse HEAD` |
| `preview` | `plainkeep preview <request.json>`, or `--preview` on any edit verb | `pkf_preview` | `POST …/preview` | `pkf preview <request.json>`, or `--preview` | `git diff` of the uncommitted change |
| `submit` | `plainkeep submit <request.json>` | `pkf_submit` | `POST …/submit` | `pkf submit <request.json>` | A commit on a branch in a working tree exclusive to the writer |
| `create` | `plainkeep create --type <t> --title <x>` | `pkf_create` | `POST …/edits/create` | `pkf create --type <t> --title <x>` | A new file in such a commit |
| `update` | `plainkeep update <target> --set k=v --prior k=v --add k=v --remove k=v --append[-section <s>] <text>` | `pkf_update` | `POST …/edits/update` | `pkf set`, `pkf add`, `pkf remove`, `pkf append` | A changed file in such a commit |
| `rename` | `plainkeep rename <target> <to> [--update-refs]` | `pkf_rename` | `POST …/edits/rename` | `pkf mv <from> <to> [--update-refs]` | `git mv` plus link rewrites in such a commit |
| `delete` | `plainkeep delete <target>` | `pkf_delete` | `POST …/edits/delete` | `pkf rm <path>` | `git rm` in such a commit |
| `batch` | `plainkeep submit` with a `batch` | `pkf_submit` with a `batch` | `POST …/submit` with a `batch` | Not at level 1 | Several commits on one branch |
| `status` | `plainkeep status <request-id\|uid>` | `pkf_status` | `GET …/status/{request_id}` | `pkf status <request.json>` (re-reads, §2.5) | The pull request's state |
| `describe` | `plainkeep describe` | `pkf_describe` | `GET …/describe` | `pkf describe` | — |
| list proposals | `plainkeep proposals [list\|show <uid>]` | `pkf_proposals` | `GET …/proposals`, `GET …/proposals/{uid}` | `pkf proposals` | Open pull requests from `pkf/` branches |
| `accept` | `plainkeep proposals accept <uid>` (a person at the terminal) | **none** | `POST …/proposals/{uid}/accept` (a person's session only) | `pkf proposal apply <uid> --as-owner` (one step, §2.6) | Merge |
| `reject` | `plainkeep proposals reject <uid>` (a person) | **none** | `POST …/proposals/{uid}/reject` (a person's session only) | `pkf proposal reject <uid> --as-owner` | Close without merging |
| `withdraw` | `plainkeep proposals withdraw <uid>` | `pkf_withdraw` | `POST …/proposals/{uid}/withdraw` | `pkf proposal withdraw <uid>` | The author closes the pull request |
| Git check | `plainkeep proposals check --git` | — | — | `pkf proposal check --git` | A required status check |

With `live-session` (§8) Core adds these rows. The kit's `pkf` script has none of them: a level-1 writer never joins
a session (§2.2), and at A0 and A1 there are no live documents.

| Operation | CLI (Core) | MCP tool | HTTP (`/pkf/v1/vaults/{vault}`) | Git |
|---|---|---|---|---|
| `join` (§8.5) | `plainkeep live join <target> [--role edit\|branch\|watch]`: prints the document, the endpoint and the actor id for an editor client | **none**: an agent never needs the CRDT | `POST …/live/join` | — |
| The sync channel (§8.1) | — | — | `GET …/live/sync`: a WebSocket upgrade carrying the automerge-repo sync protocol. **Not an Operations request**: no request object, no envelope | — |
| `read` of a live note or a branch | `plainkeep read <target> [--flushed] [--branch <id>]` | `pkf_read` with `view`, `branch` | `POST …/read` with `view`, `branch` | `git show` sees flushed states only |
| An edit on a branch | `--branch <id>` on any edit verb, or `branch` in a request file | `branch` in `pkf_update`, `pkf_submit`, `pkf_preview` … | `branch` in the request body | — |
| Waiting for the flush | `--flush wait` on any edit verb | `flush: "wait"` | `flush: "wait"` | — |
| `branch_open` (§8.10) | `plainkeep branch open <target> [--summary <text>]` | `pkf_branch_open` | `POST …/live/branches` | — |
| `branches` | `plainkeep branch list [<target>]`, `plainkeep branch show <id>` | `pkf_branches` | `GET …/live/branches`, `GET …/live/branches/{branch}` | — |
| `branch_propose` | `plainkeep branch propose <id>` | `pkf_branch_propose` | `POST …/live/branches/{branch}/propose` | The Git bridge carries the proposal as a pull request (§6.9) |
| `branch_discard` | `plainkeep branch discard <id>` | `pkf_branch_discard` | `POST …/live/branches/{branch}/discard` | — |
| Merge a branch: `accept`, whole or by hunk (§6.5) | `plainkeep proposals accept <uid> [--hunk <id>]…` (a person at the terminal) | **none** | `POST …/proposals/{uid}/accept` with `hunks` (a person's session only) | Merge of the carried pull request |
| Discard hunks: `reject` by hunk | `plainkeep proposals reject <uid> [--hunk <id>]…` (a person) | **none** | `POST …/proposals/{uid}/reject` with `hunks` (a person's session only) | Close without merging |

In HTTP paths `{branch}` is the branch's document id without the `automerge:` prefix.

- **Edit verbs are shorthands.** `create`, `update`, `rename` and `delete` on every surface are `submit` with one
  edit, and return the same envelope. Their flags map one to one to the edit's members; anything a flag cannot say is
  sent as a request file.
- **CLI and script output.** `--json` prints the envelope on standard output. The exit status gives the outcome, so a
  shell script can branch without parsing: `0` applied, `10` proposed, `11` held, `12` partial, `20` contested, `30`
  refused, `40` unknown, `64` usage error (the command line itself is malformed), `70` internal error.
- **MCP.** A tool's input is the request object without `pkf_ops` and `op` (the tool names them); its output is the
  envelope as structured content. Property inputs use the JSON Schema projection of the record's type
  ([Types §6](pkf-0.16-types.md)). An agent's default is `on_unowned: "propose"`. No MCP tool accepts or rejects a
  proposal (§6.5), and none merges or discards a branch's hunks: merging is a person's act. An agent opens, edits,
  proposes and discards its own branches, and submits to the live text when its authority is `apply`.
- **HTTP.** Requests and responses are `application/json`. Every request that reaches the writer returns `200` with
  the envelope, whatever its outcome; `400` with an envelope carrying `request-invalid` when the body is not JSON;
  `401` when the transport did not authenticate (no envelope); `413` beyond the size limit. An `Idempotency-Key`
  header MAY carry the request id; if the body carries one too, they MUST be equal.
- **The live sync endpoint** authenticates like every other HTTP endpoint of the surface, then binds the connection to
  the document, role and Automerge actor id that the caller's `join` returned (§8.5). It refuses a connection that
  did not join (`401` before the upgrade) and closes one whose authority is revoked (§5.6).
- **Git.** A level-1 writer in an exclusive working tree commits its applied edits; the branch and pull request are
  the proposal (§6.9). A Git commit is provenance: the writer SHOULD put the actor and, at level 2, the request id in
  the commit message trailer (`PKF-Actor:`, `PKF-Request:`). The Git bridge commits flushed states of live notes,
  with one `PKF-Actor:` trailer per actor the flush receipts list (except `outside:…` sources) and one `PKF-Request:` per request id (§§6.7, 8.11).

---

## 10. The result envelope and diagnostics

### 10.1 The envelope

Every request returns one JSON object:

```json
{"pkf_ops": 1, "op": "submit", "request_id": "fable-2026-12-10-0007",
 "valid": false, "outcome": "contested",
 "result": {"replayed": false,
            "steps": [{"id": "s1", "kind": "update", "outcome": "contested",
                       "target": {"path": "Projects/Roof.md", "id": "pk_q3m7c2xw5kaxrt2bn4dz"},
                       "pre": {"raw_hash": "sha256:4be1…c07a"},
                       "fresh": {"raw_hash": "sha256:77c3…02bd"},
                       "post": null, "rebased": false,
                       "diagnostics": [{"code": "precondition-failed", "severity": "error", "effect": "refuse",
                                        "part": "operations", "step": "s1", "path": "Projects/Roof.md",
                                        "message": "The file changed since it was read, and a body replacement cannot be recomputed.",
                                        "details": {"expected": "sha256:4be1…c07a", "seen": "sha256:77c3…02bd"}}]}]},
 "diagnostics": [{"code": "precondition-failed", "severity": "error", "effect": "refuse",
                  "part": "operations", "step": "s1", "path": "Projects/Roof.md",
                  "message": "The file changed since it was read, and a body replacement cannot be recomputed.",
                  "details": {"expected": "sha256:4be1…c07a", "seen": "sha256:77c3…02bd"}}]}
```

| Member | Meaning |
|---|---|
| `pkf_ops`, `op`, `request_id` | Echo the request (`request_id` when it had one) |
| `valid` | `false` when any diagnostic of severity `error` applies, `true` otherwise (as mdbase). An `applied`, `proposed` or `held` result is normally valid; a `refused`, `contested` or `unknown` one never is; a `partial` one is valid only when its unapplied steps are held or proposed |
| `outcome` | One of the seven outcomes (§5.7). For `status`, the recorded request's or proposal's current outcome |
| `result` | The operation's result (below), or `null` when the request was refused before it ran |
| `diagnostics` | Every diagnostic of the request and of its steps, in step order. A step's own diagnostics also appear in its entry |

**Results by operation.** `read`: the record document (§3.2). `snapshot`: §3.3. `preview`: `preview_token`,
`resolved`, `steps` (§3.4); the envelope's `outcome` is the predicted one. `submit`: `replayed`, `steps`, and `proposal` when one was written.
`status`: the receipt (§6.7), or for a proposal `{"proposal": uid, "state", "record", "outcomes": [...]}`.
`describe`: §3.7. `join`: §8.5. `branch_open`: §8.10. `branches`: a list of branch entries (§8.10).
`branch_propose`: `{"proposal": uid, "branch", "heads", "hunks"}` with outcome `proposed`. `branch_discard`:
`{"branch", "state": "discarded"}`. A `submit` or `preview` that touched a live note also carries `flush` (§3.5).

**A step result** has `id`, `kind`, `outcome`, `target` (path and id as found), `pre` (the base), `fresh` (the bytes
actually checked, when they differ from `pre`), `post` (the postimage written, or `null`), `rebased`, `already`, the
record document of the written file (derived from the persisted bytes, never from the request), and, as they apply,
`references_updated`, `references_left`, `retained` (where displaced or deleted bytes are kept), `proposal` and
`diagnostics`. A step on a live note adds `live` (the document, the session term, the Automerge actor, the change's
heads, `coarse`), `flush` (`pending` or `done`) and `flushed` (§6.7); its `pre`, `fresh` and `post` carry `heads`
beside `raw_hash`. A step on a branch adds `branch` and has no `flush`.

### 10.2 Diagnostics

```json
{"code": "self-precondition-failed", "severity": "error", "effect": "refuse",
 "part": "operations", "step": "s1", "path": "Projects/Roof.md",
 "message": "status is now \"paused\", not \"active\" as read.",
 "details": {"key": "status", "prior": "active", "current": "paused"}}
```

`code` is stable and registered ([Suite §3.3](pkf-0.17.md)); `part` names the part that owns it (`operations`,
`files`, `types`, `storage`); `effect` is `hold`, `refuse` or `report`; `step` and `path` place it; `message` is for
people and may change; `details` is code-specific. A diagnostic of another part keeps that part's code and severity.

### 10.3 Codes this part owns

Effect: **refuse** means the step is not written and the request's outcome for it is final (`refused` or
`contested`, as the outcome column says); **hold** means it is not written now (`held` or `proposed`); **report**
means it is reported and does not stop the write.

| Code | Severity | Effect | Outcome | Meaning |
|---|---|---|---|---|
| `request-invalid` | error | refuse | refused | Not valid JSON; unknown `pkf_ops`, `op`, `kind` or member; a required member missing (including a `prior` for a patched or unset key); a member of the wrong type; a number that must be `{"n": …}`; over the size limit; `include: document` from a store that cannot return exact bytes |
| `edit-overlap` | error | refuse | refused | An update breaks the combination rules of §4.3 |
| `body-range-invalid` | error | refuse | refused | A `replace_range` offset lies outside the base body, or `body_base` does not match the base |
| `value-not-writable` | error | refuse | refused | A value outside the PKF value model, or a patch or unset of a key whose current value is unsupported |
| `path-unsafe` | error | refuse | refused | A target or destination path §4.1 forbids |
| `destination-occupied` | error | refuse | refused | An explicit create or rename destination's collision key is taken (mdbase `path_conflict`) |
| `target-missing` | error | refuse | refused | No file at the path, no readable header with the id, or a link Files `target` reports `missing` |
| `target-ambiguous` | error | refuse | refused | A link target is ambiguous; `details.candidates` lists the paths |
| `target-choice` | warning | hold | proposed | In a proposal from another copy, the person must choose among candidate targets (§6.3) |
| `target-changed` | error | refuse | contested | The file at the path is not the one meant: another id, another instance, or a link or path dependency that resolves differently now |
| `target-unavailable` | warning | hold | held | The bytes cannot be read now: a placeholder, a file empty or missing during a save, an offline volume |
| `id-held` | warning | hold | held | The target id is under an identity contest or hold |
| `id-in-use` | error | refuse | refused | A create names an id that another readable header carries |
| `activation-required` | warning | hold | held | The step needs the id namespace or a feature activated first ([Files §4](pkf-0.17-files.md)) |
| `precondition-failed` | error | refuse | contested | The target's raw hash (or instance) is not the base, and the edit is not rebaseable; a proposal in this state is stale (mdbase `concurrent_modification`) |
| `self-precondition-failed` | error | refuse | contested | A rebaseable edit's own precondition fails on the fresh bytes; `details` names the key or section and its current value |
| `rebase-exhausted` | error | refuse | contested | The bytes changed again on every attempt (3) within the deadline |
| `preview-stale` | error | refuse | contested | A step's postimage differs from the bound preview's |
| `header-read-only` | warning | hold | held | A header edit on a note whose header Files makes read-only; `details.files_code` names the Files diagnostic |
| `boundary-disputed` | warning | hold | held | A body edit on a note whose header/body boundary is disputed (`fence-disputed`) |
| `section-not-found` | error | refuse | refused before commit; contested at commit | No section matches the heading path |
| `section-ambiguous` | error | refuse | refused before commit; contested at commit | More than one section matches the heading path |
| `owner-unknown` | warning | hold | proposed, or held with `on_unowned: "wait"` | The owner check cannot be established |
| `owner-required` | error | refuse | refused | The owner check cannot be established and this writer may not propose (level 1 without proposals, or `on_unowned: "refuse"`) |
| `owner-registered` | error | refuse | refused | A level-1 writer found a live level-2 owner and could not forward the request |
| `term-stale` | error | refuse | refused | A mutation, outcome record or effect presented a term lower than the authority's current term; the writer no longer holds that authority |
| `link-updates-off` | warning | hold | proposed | The host cannot rename with link updates (Obsidian's setting is off) |
| `bundle-read-only` | warning | hold | proposed | The step would move, rename, delete or edit a bundle |
| `review-required` | warning | hold | proposed | The actor's authority for the step is `propose` |
| `not-permitted` | error | refuse | refused | The actor's authority for the step is `read` or `none`, or the request reads a withheld target |
| `authority-revoked` | error | refuse | refused (partial for a plan with committed steps) | The authority was revoked before the step committed |
| `withheld` | info | report | — | A result omits something the caller's scope withholds |
| `level-unsupported` | error | refuse | refused | The request needs something this writer's level or claim does not offer (a plan at level 1, a rename with reference updates without `rename-refs-sequence` or a level-2 writer) |
| `batch-duplicate-path` | error | refuse | refused | An atomic batch names a path more than once (mdbase `duplicate_batch_path`) |
| `batch-invalid-dependency` | error | refuse | refused | `after` names an unknown step or makes a cycle, or steps on one path are not ordered by dependencies |
| `batch-aborted` | error | refuse | refused | The step was not written because another step of its atomic batch failed |
| `dependency-pending` | warning | hold | held | A step this one depends on is held or proposed |
| `dependency-failed` | error | refuse | refused | A step this one depends on was refused, contested or is unknown |
| `deadline-expired` | error | refuse | refused | The deadline passed before the step began committing |
| `idempotency-conflict` | error | refuse | refused | The request id was used for a different request |
| `request-unknown` | error | refuse | refused | `status` for a request id the writer has no record of; at level 1, the target still holds the base bytes |
| `replayed` | info | report | the recorded outcome | The result is the recorded receipt of an earlier identical request |
| `effect-in-progress` | warning | hold | held | The request is still running; ask `status` again |
| `relation-broken` | error | refuse | refused | The write would newly break another record's typed relation (§5.5) |
| `references-would-break` | error | refuse | refused | A delete or rename would break durable references not repeated in `accept_broken` |
| `references-left` | warning | report | applied | A rename left links it did not rewrite; they are listed in `references_left` |
| `overwritten-after-apply` | error | report | contested | The writer's bytes landed and another writer then replaced them; both values are kept for review |
| `effect-unknown` | error | hold | unknown | The writer cannot establish whether a step or an external effect happened |
| `durability-written-only` | info | report | applied | The store promises written, not durable (a phone, FAT32, exFAT) |
| `snapshot-moved` | info | report | — | A read under an observed snapshot found bytes other than the snapshot's |
| `recovery-evidence` | info | report | — | Recovery found unreadable engine files and kept them as evidence |
| `proposal-invalid` | error | hold | held | A proposal file that does not parse, has no or several record blocks, a uid or outcome chain that does not verify, or is a conflict copy |
| `proposal-unknown` | error | refuse | refused | No proposal with that uid |
| `proposal-rejected` | error | refuse | refused | A person rejected the proposal |
| `proposal-expired` | error | refuse | refused | The proposal passed `expires` undecided |
| `proposal-withdrawn` | error | refuse | refused | The proposer withdrew the proposal |
| `acceptance-required` | warning | hold | proposed | The proposal waits for a person's acceptance |
| `acceptance-mismatch` | error | refuse | refused | An acceptance does not bind this proposal's uid, all its steps, or their hashes |
| `payload-missing` | warning | hold | held | A sidecar payload is missing or does not match its hash |
| `applier-conflict` | error | hold | held | Two writers claim the applier role; proposal application is fenced until a person chooses |
| `applier-lost` | warning | hold | held | The proposal may have been in the hands of a lost applier; a person reconciles it against the files |
| `live-ineligible` | error | refuse | refused | The note cannot be live (§8.3): `details.reason` is `not-utf8`, `nul`, `too-large`, `bundle-member`, `not-a-note` or `system-path`. A `join`, `branch_open` or branch edit is refused; ordinary edits keep §§2–7. Also reported when an outside edit or growth past 2 MiB ends live editing of a note |
| `merge-coarse` | warning | report | applied | A `body` or `document` replacement was applied to a live note as a text diff and merged, not as a captured edit; concurrent changes survive but may interleave with it (§8.6) |
| `merge-overlap` | warning | report | applied | A submitted edit, a merged branch or a merged outside edit changed a line that a concurrent change also changed; `details.lines` numbers them in the merged text (§8.9) |
| `outside-edit-merged` | info | report | — | The note's bytes were changed outside its session (from the flushed `X` to `Y`); the change was merged three ways into the live document as `outside:<source>` (§8.8) |
| `header-merge-invalid` | warning | hold | held | A merge produced a header Files makes read-only, or lost the header, where neither merged side had that fault; structured edits of the note are held until a person fixes the header; text editing and flushing continue (§8.8) |
| `flush-held` | warning | hold | held | A flush cannot write now: `details.reason` is `nul` (the text contains U+0000) or `target-missing` (the note's path is missing in the store). Reported to participants, on `flush: "wait"` submits at their deadline, and by pins that waited for the flush (§8.7) |
| `session-unavailable` | warning | hold | held | The note's session writer was lost and a successor is recovering the session; the request resumes when the session is open (§8.4) |
| `live-retired` | warning | hold | proposed | Changes reached a live document that was retired (its note deleted or no longer eligible); they were written as a proposal for a person (§8.2) |
| `branch-unknown` | error | refuse | refused | No branch with that id, a branch the caller may not see, or (in a hunk acceptance) a branch or live document that no longer exists (§§6.5, 8.10) |
| `branch-moved` | info | report | — | The branch has changes after the heads a proposal binds; only the proposed changes were merged (§8.10) |

**Codes of other parts that this part acts on.**

| Code | Part | What a write does |
|---|---|---|
| `fence-disputed` | Files | Header edits `held` (`header-read-only`), body edits `held` (`boundary-disputed`); `document` allowed. Introduced by a merge on a live note: `header-merge-invalid` (§8.8) |
| Header read-only diagnostics (App. H) | Files | Header edits `held` (`header-read-only`). Introduced by a merge on a live note: `header-merge-invalid` (§8.8) |
| `invalid-utf8` | Files | The note cannot be live (`live-ineligible`, `not-utf8`) |
| `outside-edit-unbased` | Capabilities | The outside bytes are not merged; they are carried as a branch proposal, or by §8.3 when ineligible (§8.8) |
| `flush-unauthorised` | Capabilities | The flush record is not accepted as a known state; it is kept as evidence (§8.2) |
| `live-document-unavailable` | Capabilities | The note is edited as a plain file on that member, by §§2–7; its changes merge on reconnect |
| `live-document-duplicate`, `carrier-overlap` | Capabilities | Reported; outside-edit intake follows Capabilities §2.6 |
| `live-bind-unsupported` | Hosts | The host's saves of that note are outside edits (§8.8) |
| `id-contested` | Files | Steps on the id `held` (`id-held`) |
| `claim-required`, `bad-external-id` | Files | Create `refused` |
| `list-style-fallback` | Files | Reported in the preview and the result |
| `became-ambiguous` | Files | Reported after a create or rename; repair offered separately |
| Non-portable names | Files | A generated name is made portable; an explicit one is `refused` |
| Validation faults introduced | Types | Single-record tier (§5.5) |
| `append-only-changed` | Types | `refused` |
| The freeze diagnostic | Types | `held` until an explicit, checked unfreeze |

### 10.4 Correspondence with mdbase

| mdbase 0.3.0 (Chapter 12) | PKF Operations | Note |
|---|---|---|
| `read`, opaque `revision` | `read`, `raw_hash` | The raw hash is the revision |
| `if_revision`, optional, never supplied by an engine | `base`, required | A write without a base cannot be checked; PKF's rebaseable edits give the benefit of writes that "describe their own change" without dropping the byte check |
| `create` with type from input, contract or path match | `create` with type from input only | A folder never decides a type |
| `update`: `patch`, `unset`, `add`, `remove`, `body`, `body_edits` + `body_base`, `document` | The same, plus `prior`, `append`, `append_section`, `replace_section` | `replace_range` is mdbase's body edit |
| Body-edit rebase under `merge/0.1` | Not adopted for files | A three-way text merge of two saved files is not evidence the person's change survived; a range edit keeps the whole-file base. On a live note, edits merge as CRDT changes that never delete text they did not see, and overlaps are reported (§§8.6, 8.9) |
| `rename`, `update_refs`, `references_updated` | The same names, plus `references_left` | PKF rewrites no link a tiebreak selected: ambiguous links are never rewritten |
| `delete` | `delete` with retention and `accept_broken` | |
| `batch`: atomic default, `allow_partial`, `dry_run`, `duplicate_batch_path` | `atomic: true`, a plan, `preview`, `batch-duplicate-path` | PKF adds dependent steps |
| Envelope `{valid, result, diagnostics}` | `{valid, outcome, result, diagnostics}` | `outcome` carries PKF's seven outcomes |
| `invalid_request` | `request-invalid`, `edit-overlap`, `body-range-invalid`, `value-not-writable` | |
| `path_conflict` | `destination-occupied` | |
| `concurrent_modification` | `precondition-failed`, `self-precondition-failed`, `rebase-exhausted` | |
| Validation tiers (Chapter 4) | §5.5 | One exception: a newly broken typed relation refuses |
| Lifecycle `on_update` with `{now: true}` | Not adopted | It churns bytes and manufactures carrier conflicts; a writer adds no timestamp the request did not ask for (§4.8) |
| Writer format fidelity | [Files App. H](pkf-0.17-files.md) | Rule 3, keeping a list's style, is adopted |

The mdbase host profile records these as divergences with fixtures ([Hosts §5](pkf-0.17-hosts.md)). An mdbase tool
that writes a PKF vault without a base is an outside writer: its writes are observed, never refused.

### 10.5 Claims

```yaml
claims:
  - claim: checked-write
    part: "operations 0.17"
    level: 1
    options: [proposals-write, rename-refs-sequence]
    limits: ["no custody variant on Windows"]
  - claim: live-session
    part: "operations 0.17"
    options: [branches]
    limits: ["index units: utf8", "max live note 2 MiB"]
```

| Level | Options | A claim requires |
|---|---|---|
| 1 | `proposals-write`, `proposals-apply-one`, `rename-refs-sequence`, `custody` | Passing `vectors/operations/level1/` for the edits, owner states, rebase cases and outcomes it offers, and `vectors/files/` for the bytes it writes (`files-write`) |
| 2 | `store-folder`, `store-database`, `applier`, `git-check`, `rename-refs-host` | Level 1, plus `vectors/operations/level2/`: plans, idempotency and status after disconnection, recovery at every journal boundary, fencing, proposal files and outcome chains, acceptance binding |

**`live-session`** (optional) requires `checked-write` level 2 and passing `vectors/operations/live/` (below): the
live document's root and its round trip to bytes, eligibility, the session state machine with a lost session writer,
the three checks in a session, splices with the whole-entry rule, positions in the claimed index units, flushing and
its triggers, outside edits with `header-merge-invalid`, overlaps, attribution in flush receipts, and recovery. Its
option `branches` adds branches, branch proposals and merges in whole and by hunk (§8.10); without it, a
`propose`-role submit to a live note is an ordinary proposal (§6) and `branch_open` is `refused` with
`level-unsupported`. A `live-session` claim states its index units in `limits`. The Capabilities claim
`live-replication` (experimental, [Capabilities §2.6](pkf-0.17-capabilities.md)) requires `live-session`.

A claim without evidence from the kit's runner is a statement of intent and says so ([Suite §3.2](pkf-0.17.md)).

### 10.6 Vectors

**Migrated** to `vectors/operations/` from the prototypes (evidence measured on real hosts and volumes):
- `proto/review4/mutation/`: kills at every step of 11 plan and volume combinations (586 kill points), recovered twice
  and retried with the same request; three injected bugs; the held-descriptor grid (§7.3);
- `proto/real/linux/`: 1,173 SIGKILL points on six Linux file systems; 3,946 power-loss crash states (§7.3);
- `proto/review6/bridge/`, `proto/review7/bridge/`: the checked Obsidian route, overlapping and non-overlapping edits,
  the byte-identical path replacement that changed the instance and held the edit (§§5.2, 5.4);
- `proto/review5/obsidian-linkfirst/`: renames through Obsidian, `renameFile` updating every link form in 4–19 ms,
  and the *Update links?* dialog with updates off (§4.5);
- the editor races of Core r15 §4.4 (Typora 24 of 24, vim 454 of 675; W45, W48) as `overwritten-after-apply`
  fixtures (§7.6);
- the 30-case side-effect grid (§7.10) and the 9-expectation revert test (§7.11).

**From 0.16, still `staged`** (specified, not yet run against a real host or carrier):
- rebaseable edits: byte-level vectors (base bytes, fresh bytes, request, expected postimage or diagnostic) for every
  row of §4.4, including flow and block lists, CRLF, BOM, read-only headers and disputed fences;
- the **live-typing test**: an agent's `status` patch while Obsidian autosaves body typing in the same note, through
  the bridge, expecting `applied` with `rebased: true` and the typing intact ([Core r17 §15](../engine/core-r17.md));
- level 1: the reference `pkf` script against each owner state of §2.2, kills between every step of §2.3, and the
  custody variant;
- proposal files: rendering, parsing, uid and outcome-chain verification, conflict copies, sidecars; how the file
  renders in Obsidian and on GitHub (the `json pkf-proposal` info string);
- the Git form: `pkf proposal check --git` on fresh, stale and rebaseable pull requests, with GitHub's
  dismiss-stale-approvals setting;
- fencing: a stale term at a native lease, a database head and an outcome record; applier handoff and loss with
  in-flight work;
- atomic batches on a folder store, with a failure on the last step and a person's edit on a reverted step.

**New in 0.17, `staged`** (`vectors/operations/live/`; specified from the Automerge, automerge-repo and samod
documentation, not yet run):
- **round trip**: for each byte fixture of Files App. H (BOM, CRLF, lone CR, no final newline, astral-plane
  characters, combining marks), the bytes → `source` → flush gives the same raw hash;
- **eligibility**: invalid UTF-8, a U+0000, 2 MiB and 2 MiB + 1 byte, a bundle member, a file under `plainkeep/`;
- **positions**: `replace_range` and section edits on text with astral-plane characters and CRLF, applied by a
  JavaScript peer (UTF-16 units) and a Rust peer (code points and UTF-8 units) on one document, both expected to give
  the same bytes; no splice inside a scalar value;
- **the live-typing test, live**: an agent's `status` patch while two participants type in the body, expecting
  `applied`, `flush: "pending"`, then `flush: "done"` with the typing intact;
- **the whole-entry rule**: an agent's `patch` of `status` while a participant edits the same entry, expecting a
  duplicate key and `header-merge-invalid` rather than a blended value; and a `merge-overlap` on two edits of one
  body line;
- **whole replacements**: `body` and `document` with concurrent typing, expecting `merge-coarse` and every typed
  character present;
- **flushing**: the idle, max, leave, pin and plan triggers with a simulated clock; a flush whose precondition fails;
  a flush held by a U+0000; a pin that waits;
- **outside edits**: a Git pull, an SQL edit by the independence procedure ([Storage §6](pkf-0.17-storage.md)) and a
  folder edit, each during typing, expecting a three-way merge, `outside-edit-merged` and the next flush based on the
  outside bytes; a merged fence line expecting `header-merge-invalid`, structured edits held, flushes continuing;
  an outside edit that makes the note ineligible;
- **sessions**: open, close, the session term refusing a direct write (`term-stale`), a session writer killed between
  a flush's journal entry and its commit and between its commit and its record, a partitioned session writer whose
  late flush is refused;
- **branches**: open, edit, propose, merge whole after the live text changed, merge by hunk then the rest by hunk,
  discard by hunk, a whole merge refused after a hunk merge, a branch proposal applied by an applier without the live
  document (the file rules), `exact: true`;
- **attribution**: a flush receipt listing a person, an agent with its request id, and `outside:git`, and the Git
  bridge's trailers for it;
- **clients**: the client rules of §8.5 against the web app's editor binding and the Obsidian plugin's.

---

## 11. Changes from 0.16

Relative to [Operations 0.16](pkf-0.16-operations.md), answering the owner's decisions of 10 Dec 2026
([Page 37](../pages/37-live-editing-decisions.md)). Section numbers: §§1–7 are as in 0.16; §8 is new; 0.16's §8
(Surfaces) is now §9, its §9 (the result envelope and diagnostics) is §10, and its §10 (changes) is replaced by this
section.

### Changed

- **The objects store is now the database store.** `describe.store` is `folder` or `database`; a level-2 commit to a
  database store is one transaction (new `contents` rows, `entries`, the manifest, the head by compare-and-swap with
  the writer's term, and the decoded rows), with binaries put in the bucket first (§7.4); the byte check is made in
  that transaction (§5.3); an exact snapshot is a published head (§3.3); an atomic batch is one transaction (§4.7);
  the level-2 option `store-objects` is `store-database` (§10.5) (R140, R141).
- **The owner check has a new owner**: on a live note, the live service as the path's session writer, under the path's
  session term; the context's owner routes the path's writes to it (§§5.4, 8.4) (R146).
- **`applied` on a live note** means merged into the live document; the result and the receipt carry `flush`
  (`pending` or `done`) and, once flushed, the flushed raw hash and heads; `status` reports it later (§§3.5, 3.6, 5.7,
  6.7) (R147).
- **Reads** of a live note return the live text by default, with a `live` member; `view: "flushed"` returns the store's
  bytes (§3.2). Snapshots hold flushed bytes and flag notes that are ahead (§3.3). Previews of live notes bind heads
  (§3.4) (R146, R147).
- **Proposals** may be carried on a branch of a live note: the record gains `branch` (document, branch, base heads,
  heads, texts' raw hashes, text, hunks) and the reason `branch`; acceptance merges the branch in whole or by hunk;
  a branch proposal does not go stale; a partly merged branch has outcome records with `merge` and per-hunk outcomes
  and is terminal when no hunk is pending; without the live document it applies as an ordinary proposal
  (§§6.1–6.6) (R149).
- **Authority** maps onto live editing: `read` watches, `propose` edits only on a branch (a submit becomes a branch
  proposal), `apply` edits the live text (§§5.6, 8.5, 8.10) (R150).
- **Fencing** has a new authority, a live note's path, checked in the same commit as the store term (§7.8) (R146).
- **Receipts** of live steps carry the document, the session term, the Automerge actor and the change's heads; every
  flush has its own receipt listing the PKF actors, request ids and runs it contains, which the Git bridge turns into
  `PKF-Actor:` and `PKF-Request:` trailers (§§6.7, 9) (R151).
- **The Git bridge** commits flushed states only and forces a flush before it pins (§§6.9, 8.7) (R147, R156).
- **The actors of §1.5** include `outside:<source>` for an edit merged from outside a session (§§1.5, 8.8) (R148).
- **The mdbase correspondence** keeps "no three-way merge" for files and states how live notes differ (§10.4) (R146).
- **Plans** treat a step on a live note as verified for its dependents only once flushed (§§4.7, 7.2); recovery finds a
  live step in the document's history by its request id (§7.5); revert on a live note is applied as splices (§7.11)
  (R146, R147).

### New

- **§8 Live documents and sessions** and the optional claim **`live-session`** (§10.5):
  - the live document: an Automerge document per note whose root holds `source`, the whole file text, and `pkf`, the
    flush record (path, raw hash, heads, flush seq, flusher, applier term); the live map, known states and the store
    state; renames and retirement (§8.2) (R144, R156);
  - eligibility: valid UTF-8, no U+0000, at most 2 MiB, not a bundle member, a Markdown note outside `plainkeep/`
    (§8.3) (R145);
  - sessions as a state machine with the session term, routing, durability, the journal and the loss of a session
    writer (§8.4) (R146);
  - participants, `join`, roles, the sync server's enforcement, client rules, bound host editors (§8.5) (R150, R152,
    R153);
  - applying Operations edits to a live note: the three checks in a session, finding the base's state, one Automerge
    change per edit, rebased by construction, whole replacements with `merge-coarse`, whole-entry header splices,
    positions and Automerge's index units, batches, plans, renames and deletes (§8.6) (R146);
  - flushing: triggers, the procedure as a checked write with the store state as precondition, results, pins and
    backups (§8.7) (R147);
  - outside edits: echoes, unbased edits, the three-way merge on a fork as `outside:<source>` at the store or at a
    member, and `header-merge-invalid` defined with Files' header states (§8.8) (R148);
  - concurrent overlaps and `merge-overlap` (§8.9) (R146);
  - branches: open, edit, diff and hunks with content-bound ids, propose, merge in whole or by hunk, discard, list
    (§8.10) (R149);
  - attribution through the actor map, change messages, and history and compaction obligations (§8.11) (R151);
  - what A0–A3 and implementations without `live-session` see (§8.12) (R156).
- **Requests** `join`, `branch_open`, `branches`, `branch_propose`, `branch_discard`; members `view` and `branch` (read),
  `branch` and `flush` (submit) (§§3.1–3.5, 8.5, 8.10) (R146, R149).
- **Surfaces** for them: CLI `plainkeep live join` and `plainkeep branch open|list|show|propose|discard`, `--branch`
  and `--flush wait` on edit verbs, `--hunk` on `proposals accept|reject`; MCP `pkf_branch_open`, `pkf_branches`,
  `pkf_branch_propose`, `pkf_branch_discard` (no MCP tool joins, merges or accepts); HTTP `…/live/join`,
  `…/live/branches…`, and the sync WebSocket `…/live/sync`, which carries the automerge-repo protocol and is not an
  Operations request (§9) (R146, R149, R152).
- **Diagnostics** `live-ineligible`, `merge-coarse`, `merge-overlap`, `outside-edit-merged`, `header-merge-invalid`,
  `flush-held`, `session-unavailable`, `live-retired`, `branch-unknown`, `branch-moved` (§10.3) (R145–R149).
- **Vectors** for live sessions, all `staged` (§10.6) (R144–R151).

### Removed

- The **objects store** as a commit target: its bucket head and manifest swap (0.16 §7.4) and the option
  `store-objects` (R140, R141).
- **`contested` for a second writer of a live note's text.** With `live-session`, concurrent writers of one note merge
  through the session writer; `contested` remains for stale bases the session cannot place, and for every note
  without a session (R146).
