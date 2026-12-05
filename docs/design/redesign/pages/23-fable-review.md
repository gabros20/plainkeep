---
doc: page-23f
title: "Page 23 · Foundation review (Fable, verbatim)"
kind: review
status: record
folded_into: [page-23r]
date: 2026-11-28
---
# Page 23 · Foundation review (Fable, verbatim)

**Status:** record, answered in [Page 23 · Response to the fifth review](23-review-response.md) · **Date:** 28 Nov 2026

**See also:** [PKF 0.9](../spec/pkf-0.9.md) · [Core r9](../engine/core-r9.md) · [Page 23 · Fifth review (Codex, verbatim)](23-codex-review.md)

Kept verbatim, except that one scratch-folder path was shortened. Fable 5.2 reviewed the design for the first time, independently of the four Codex rounds, from the same brief as the [fifth Codex review](23-codex-review.md). It read the repository read-only, ran copies of `proto/library/` in a scratch folder outside it, and removed them afterwards.

---

# Review 5 · PKF 0.9 / plainkeep-core r9 · foundation review (Fable 5.2)

## 1. Verdict

**Yes, with changes.** The small required part is the right foundation: Part I (a record is id + type + flat header + Markdown body; types are records in `types/`; paths are pure functions of stable values; one name registry; three-valued link resolution; "safe to edit anywhere") is coherent, minimal and unusually well grounded in real hosts.

What sits on top of it is not yet an adopt-and-forget product foundation, for two reasons:

- **The safety machinery is far larger than a personal vault needs.** A second authoritative encoding (tables), a second sync mode (managed), transitions with cohort admission, and attestation digests each exist largely to serve one of the others.
- **The commonest user acts are unspecified or awkward.** That covers creating a note in Obsidian, naming a file like a human, turning a capture into a note, and adopting only part of the library.

The hard, rare problems (power loss, custody, forks) are solved in depth. The easy, daily ones (new note, title, retype, "which of 24 folders") are not. Cut two mechanisms, fix five small ontology and topology rules, and this is a foundation I would build on.

## 2. Ratings

| Area | Score | Why |
|---|---|---|
| Logical structure of the format | 7 | Part I and Appendix A are tight, and the "deterministic functions only" boundary (pkf-0.9 "What belongs in the format") is the right rule. "Profile" means three different things: a capability (`tables`, `replication`), a type bundle (`knowledge`, `media`, `action`) and a host note (`obsidian`). `review`, `log`, `token`, `context`, `custody` and `part` each carry two or three meanings. |
| Topology | 7 | The root is clean (§3) and stable-value paths (§8.3) mean a status edit never moves a file. Weak points: a visible, growing `plainkeep/log/` inside the user's vault, vault-wide name uniqueness for time-partitioned types, and reserved slugs (§9.2). |
| Ontology | 6 | Type/kind/status with the §8.5 rule is a good, minimal triad, and the "Considered and left out" table is good work. But the default type is the strictest one, the note/doc boundary is a word count, areas cannot contain projects, and `action` is a grab bag. |
| Flexibility and expandability | 6 | Adding a type is easy and moves nothing (§8.6). Changing one (collection, path, dropping a used kind) is a §21 transition, the heaviest mechanism in the spec. Retyping a single record is not defined at all. |
| Adopt-and-forget for a non-expert | 5 | No specified path for "new note in Obsidian", kebab-case file names, 24 types, and many outcomes that end in "a review item" with no single surface. |
| Fitness for agents and the LLM wiki | 7 | `types()` with `## Meaning` / `## Not this`, `check_type`, context tokens, runs with revert, and propose-by-default (core-r9 §6.2, §6.7, §11.1) are good. The LLM-wiki shape maps cleanly but straddles two profiles, and its natural page fits neither `note` nor a `doc` kind well. |
| Obsidian fit | 6 | Write-safety is the best I have seen (§20, core-r9 §9), and one datatype per property name matches Obsidian's vault-global property types. User-facing fit is weaker: slugs as file names, no new-file flow, table records invisible to core Obsidian, `.base` over files only. |
| Engine / kernel / module / provider split | 7 | The dependency rules (core-r9 §2) are right, and plans, custody and the host interface are a sound core. The kernel knows a profile type (the journal writer), "sync" is called a module but the kernel owns its outbox (§4.4 steps 6 and 8), and two record stores double the kernel. |
| Simplicity | 4 | Tables, managed replication, transition lineage, `vp2`/`ev2` digests, redact/purge, seals and eight extraction-provenance keys are all in the "foundation". Most users will touch none of them. |

## 3. Structural findings

### F1. Creating a record from an editor is not specified — high

- **Scenario:** a user presses Cmd+N in Obsidian, or an agent with shell tools writes `notes/foo.md`.
- **What goes wrong:** the file has no `id` and no `type`. At the root it is a *stray*: "reported, and treated as unmanaged" (§3.3). Inside `notes/` it is also a stray "until each is enrolled, one explicit act" (§8.6), and collection folders can never be adopted (Appendix A A2). The most frequent act therefore produces a file that is not indexed as a record, not validated, and reachable only by path links.
- **Why:** core-r9 §9's safety table has rows for open notes, renames, Properties and Templater, but none for a new file. Enrollment was designed for legacy folders (A3) and inherited its "explicit, one at a time" rule.
- **Fix:** one rule in §3.3 / §8.6. A never-before-seen `.md` with no id, created inside a collection folder, is enrolled automatically with that collection's type. A new file elsewhere goes to one default type named in the manifest (e.g. `default_type: note`). Keep the explicit state machine for adopted globs and for any file that previously held an id.

### F2. File names are slugs, and Obsidian shows file names everywhere — high for Obsidian fit

- **Scenario:** a note "titled as a sentence" (§17) or a person "Anna Kovács".
- **What goes wrong:** §9.1 allows letters, digits and single hyphens, with no space and no underscore. The explorer, tabs, graph, quick switcher and every unlabelled link show `the-bridge-holds-under-load` and `[[anna-kovacs]]`. `title` (§5) is a header key that core Obsidian displays in none of those places.
- **Existing vaults:** every `My Note.md` in an adopted folder has an invalid name, yet Files conformance requires "a valid name" (§14) and "the engine never renames an adopted file" (§9.2). I found no exemption.
- **Fix:** allow spaces (and SHOULD-not-MUST lowercase) in slugs. Name keys already fold case, and the Windows-unsafe set is already excluded. Then the file name is the title for most records and the slug/title duality becomes optional. If kebab-case stays, say plainly that readable names in Obsidian depend on the plugin, and exempt adopted names from §9.1.

### F3. Profiles bundle types that cannot be adopted separately — high

- **Scenario:** a user wants a wiki (`knowledge`) without the action profile, or tasks without invoices.
- **What goes wrong:** I ran the library's own checker (`proto/library/check.py`) per profile in a scratch copy:
  - `knowledge` alone: 11 findings (`link-to-unknown-type links(project)` on note, doc, source, capture and tool, plus unknown neighbours);
  - `action` alone: 19 findings (person and organization missing);
  - `knowledge` + `action`: 0.
  
  §8.6 says a failing contract "is reported and not used". In practice there is one bundle of 21–24 types.
- **The grab bag:** `action` holds tasks, journal, manuscripts, invoices and five agent-config types. An LLM wiki needs `source`, `note`/`doc` and `hub` from `knowledge`, plus `entry` (its log) from `action`.
- **Fix (merge and remove):** make profiles behaviours only (citation rules, freshness, recurrence). Make types individually adoptable library items, installed on first use. A `link(type)` to an absent type should degrade to `link(any)` with a warning. Ship a starter set of about eight (note, doc, source, capture, hub, entry, task, project, plus person on first use); the other fifteen are library items.

### F4. `tables` as a second authoritative encoding — high; remove from the foundation

- **Scenario:** a user or agent sets `storage: table` for saved posts.
- **What goes wrong:** those records vanish from Obsidian's core, from every other editor, from git diffs and from `.base` views ("Bases rows are files only", §20). `.plainkeep/` stops being disposable ("It is not a cache", §3.2). Rows travel only through the replication log. A phone needs an in-memory SQLite image with a row budget (core-r9 §9).
- **Cost to the format:** the term *Encoding* (§2), a two-encoding name registry, tokens, the inbox, the schema guard and repair (§15), plan ordering around rows (core-r9 §4.4 step 3), and file↔row transitions.
- **Overlap:** the library already has `dataset` ("a working table or database (.csv, .sqlite) kept as a twin"), and the index already holds every record in SQLite.
- **Fix:** remove `tables` from 1.0. Files are the only authority. Offer read-only SQL views over the rebuildable index. Dense imported data is a `dataset` with an asset, or a module's own store. Appendix B can return later as a profile with no loss.

### F5. Evolving a type depends on the heaviest mechanism — high

- **Scenario:** at month six the user renames `docs/` to `wiki/`, changes a path template, or drops a kind still in use.
- **What goes wrong:** each is "a transition (§21) with a mapping" (§8.6). A transition needs every member of a frozen cohort to promise (§21.2). A phone in a drawer blocks it until retired, and retirement "is a ceremony: every other active member must be reachable and in sync" (§16.1). Core-r9 §15 still lists "a gentler retirement for a lost phone" as open. In carrier mode, the default, the transition is a conversion during which "the collection is not visible in editors" (§21.4). This is the "migration they cannot do" the brief asks about.
- **Why:** transitions were built for file↔row moves and format upgrades. Path-only changes inherited them.
- **Fix:** ids are stable and names are vault-scoped, so a path or collection change is a batch of verified moves in one ordinary plan; make it one. Reserve transitions for format upgrades. With F4 applied, nothing else needs them.

### F6. The default type is the strictest, and retyping one record is undefined — high

- **Scenario:** a personal-wiki user writes a 600-word page on a topic, or a capture matures into a note or a task.
- **What goes wrong (default type):** `note` is "one idea, titled as a sentence", `max_words: 250`, with a template of `## Evidence`, `## Related`, `## Reviews`. That is an evergreen-claim discipline, not a default. "Anything longer … is a doc" (§17.3), but doc kinds (guide, reference, runbook, spec, policy, research, analysis, answer) have no plain topic or entity page.
- **What goes wrong (retype):** moving one record from `captures/` to `notes/`, or `notes/` to `docs/`, is the core lifecycle of the knowledge profile, and neither spec defines it. I searched both for a single-record type change and found none; §8.6 covers contract-wide changes only.
- **Fix:** make the default type the one with the fewest rules: `note` with no `max_words` and an empty template. Move the atomic-claim discipline to a kind (`claim`) or an opt-in contract setting. Define `retype(id, type)` as a verified move that keeps id and slug, validates against the new contract, and keeps unknown keys. Consider merging `note` and `doc`; a word count is not "a different lifecycle, storage or treatment" (§8.5).

### F7. Areas are the only part-of-life axis, but a project cannot belong to one — medium

- **Scenario:** area `health`, project `physio-plan`, tasks linked to the project, and an egress rule "withhold everything linked to `health`" (core-r9 §5).
- **What goes wrong:** the `project` contract has `client`, `owner`, `people`, `due`, `target`, `period` and no `projects` (verified in `types/project.md`; the shared-property table omits project, person, organization and entry). The project cannot link its area. Its tasks are not "linked to health" unless each also links the area by hand. Since §12.2 moved privacy to engine policy, this hole decides what leaves the machine.
- **Fix:** add `projects: links(project)` to `project` (and to person, organization and entry). State in core-r9 §5 that area matching follows `projects` transitively.

### F8. Vault-wide names: 48 reserved words and no rule for collisions on create — medium

- **Scenario:** a vault about AI agents wants concept notes `agent`, `skill`, `prompt`, `workflow`, `tool`. A weekly meeting is called `weekly-sync`.
- **What goes wrong (reserved words):** "A slug MUST NOT equal a type name or a collection name" (§9.2). With the library that is 48 common words, and each user-added type reserves two more; `check_type` does not look at existing record slugs.
- **What goes wrong (collisions):** `names: vault` is the default, so every task, meeting and capture needs a slug unique across all types and years. Neither document says what a create does when the name is taken.
- **Fix:** scope `types/` to its folder (link a contract as `[[types/agent]]`) and delete the reservation rule. State one create-time rule: a deterministic suffix, or a date prefix for time-partitioned types, as `entry` already has.

### F9. The kernel writes the journal — medium

- **Scenario:** an agent run makes 40 changes while today's daily note is open in Obsidian.
- **What goes wrong:** core-r9 §4.1 puts a "Journal writer" in the kernel that "appends each change's line to the day's entry as part of the same plan". The kernel therefore depends on `entry`, a library type from the `action` profile. Every plan also touches the file most likely to be open, triggering the save-then-`Vault.process` path (§9). §10 says "one human line per agent run"; §4.1 and PKF §19 say per change.
- **Fix:** move it to a module that subscribes to committed plans, write one line per run, and make it optional. The operation log is already the machine record (§19).

### F10. "A review item" is the universal outcome and has no single surface — medium

- **Scenario:** a year of normal use with Finder deletes, git pulls, Typora saves, near-duplicate gates and conflicts.
- **What goes wrong:** absences, `unreadable`, `conflict-markers`, `overwritten-after-apply`, `id-lost`, contested steps, partial plans, siblings, near-duplicates, `decision-changed-after-accept` and unverified retention each produce something for a person to look at. The editor API (core-r9 §11.1) has `conflicts(id)` and `runs()` but no call that lists what is waiting. Nothing has a default resolution or an expiry. For a user who does not want to think, the design's honesty becomes a backlog.
- **Fix (consolidate):** one review queue with a class, a default action and an age-out for classes whose default is harmless ("stays deleted"). Add a measured items-per-month figure for an ordinary history to the test histories, as §16.4 already does for Finder deletes.

## 4. What to cut or simplify

- **`tables` (PKF §15, Appendix B; core-r9 §4.3, §8, M4):** out of 1.0 (F4).
- **Managed replication (`files_sync: plainkeep`):** every real-host test ran carrier mode, and it is the default. Ship carrier mode only: the log carries intent, members and revocations. Managed mode, the object transport and checkpoint custody become a later profile version.
- **Live transitions, cohort admission, coordinator succession (§21.2–21.3):** unnecessary once tables and managed mode are deferred. Keep a local, previewed conversion for format upgrades.
- **Attestation machinery in `knowledge`** (`vp2`, `ev2`, `corrects:`, `redacts:`, purge; §17.1–17.2): move to an opt-in `evidence` profile. The default citation is a link to a section. The default note should not carry three structural headings.
- **Seals and extraction provenance (§18):** eight flat header keys per extracted record is heavy. Keep `file_sha256`; move extractor detail into the derived section's fence info or module state.
- **`kind_fixed` and `{kind}` in paths:** `source` is the only library user (the `stable` key has none). A wrong first guess between `article`, `post` and `bookmark` is then permanent. Use `sources/{created:yyyy}/{slug}` and drop the concept.
- **Library size:** move `invoice`, `manuscript`/`chapter`, `workflow`, `prompt`, `skill`, `agent`, `instruction`, `tool`, `dataset`, `drawing` and `canvas` out of the default set (F3). They are fine as library items.
- **The near-duplicate 80% heuristic (§8.6):** keep it as advice. It should not be normative.
- **Module sandbox for third parties (core-r9 §6.5):** sound, but a later product concern. First-party modules as compiled features under grants are enough to start.
- **Vocabulary:** one meaning each for *review*, *log*, *token*, *context*, *custody* and *part*.

## 5. A day-one walkthrough

**Day one.** Neither document says how a vault is created or which folders exist at start, so this part is inferred. The user sees `Home.md`, `types/` with up to 29 contracts, `attachments/`, a visible `plainkeep/` (hideable by CSS) and collection folders. The plugin opens Home. They press Cmd+N and type "Meeting with Anna": this is F1 and F2, a stray with an invalid name. If the plugin offers its own "new record" command, the result is `meetings/2026/meeting-with-anna.md`.

The agent over MCP has a better first day. `types()` returns every contract with Meaning and Not this, `context()` returns chunks with a token, and writes are proposals grouped in a run that can be reverted.

**Week one.** Captures pile up in `captures/2026/` and nothing defines how one becomes a note (F6). A first long page meets `max_words`. An LLM-wiki agent ingests ten sources, writes pages, updates hubs and appends to the day entry's `## Log`. This works well if both type bundles are present (F3).

**Month six.** There are 2,000 records and it is fast: 2–9 ms warm open and FTS at 100k, per core-r9 §4.7. Rename-with-links is reliable and verified. Where it gets stuck:

- the user wants `people/` split or a collection renamed, and meets a transition (F5);
- a second `weekly-sync` meeting needs a name (F8);
- a review queue has formed from git pulls and Finder deletes (F10);
- a phone-only user, with no desktop, has plans with dependent steps waiting as "proposals for a desktop" (core-r9 §4.2), and their log never prunes (§16.7).

**Year three.** There are 30,000 records. Year folders keep directories small. Ids, aliases and held-by-id rewrites mean links have not rotted, which is the design's real long-term strength. The "edit anywhere" promise has held through editor and Obsidian updates because of version gating (§9).

Risks at this age:

- **Device state:** it is large, lives in three possible places (§3.2), and is not disposable if tables were ever used.
- **Type drift:** the library version in the vault has drifted from the shipped one, and no rule says how library updates reach a vault whose contracts were edited.
- **Property vocabulary:** a user type with `rating: text` or `start: date` is refused as a `vocabulary-conflict` against `source` and `meeting` (verified with the checker). This is correct for Obsidian but surprising, and it needs a good message.

## 6. Top 5 foundation changes

1. **Remove the second authority.** Take `tables` out of 1.0 and, with it, live transitions and managed mode. Files plus a rebuildable index plus carrier-mode intent log is the foundation (F4, F5, §4).
2. **Specify the daily path.** Auto-enrol new files by folder with one default type, and define single-record retype (F1, F6).
3. **Make the default type plain and the library à la carte.** An unconstrained `note`, about eight starter types, profiles as behaviours only, and absent link targets that degrade instead of failing (F3, F6).
4. **Let names be human and unreserved.** Spaces in slugs, `types/` folder-scoped, and a stated create-collision rule (F2, F8).
5. **Close the area hole and consolidate attention.** `projects` on `project` with transitive policy matching, the journal writer out of the kernel, and one review queue with defaults (F7, F9, F10).

## Clean-up

I created one scratch folder, `a scratch folder outside the repository`. It held copies of `proto/library/*.py` and one probe script, run with `PYTHONDONTWRITEBYTECODE=1`. I removed it with `trash` and confirmed it is gone. Nothing in the repository was modified, the `plainkeep` CLI was not run, and nothing was sent to any external service.
