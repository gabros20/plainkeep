# D6 owner-run carrier acceptance steps

**Status: unrun by W5.** These steps require the owner's devices and carrier accounts. Use only a
disposable vault with synthetic notes. Do not use an ordinary vault or personal data. The phone's
single-note write step should reuse W2's unrun host fixture at
`proto/review7/bridge/probe/phone-script.md`; D6 begins after that fixture has a clear receipt and disk
result.

## Shared fixture

1. Create the same fresh, disposable vault on a laptop and phone. Record the PKF/Core build, Obsidian
   versions, device OS versions, carrier settings, vault/context id, and an initial file/log manifest.
   Start in carrier mode. Keep a third empty peer or a fresh profile ready for the rebuild test.
2. Add `Trip.md` with no `id`, `Trip references.md`, and an unrelated `Control.md` with a different id.
   Create one durable reference to `Control.md`; it detects any wrong-target result. Record each file's
   path, full-byte SHA-256, header id, and the reference target.
3. Create `Record copy.md` with one id while it is the only file carrying that id. Add one id-only
   reference and save one agent reference opened against `Record copy.md`; capture these references while
   the id is still unique. Then use Finder to copy it to `Record.md` without running a scan in between.
   The next scan observes the duplicate after the split-path reference already exists. Save the exact
   candidate paths and full-byte hashes shown by the engine.

## iCloud Drive

1. On the laptop, rename `Trip.md` to `Trip renamed.md` and edit its body. Keep the phone offline and
   edit the old `Trip.md`. Reconnect the laptop first, wait for the carrier to settle, record the local
   index and references, then reconnect the phone and repeat the capture on both devices. Do not
   resolve a conflict before capturing it.
2. With both copies settled, test first-id assignment separately. Start again with an id-free `Trip.md`.
   Disconnect both devices. Use the normal checked ID assignment on each device, deliberately producing
   distinct ids and a reference on each. Reconnect one device at a time, wait for delivery, and capture
   every visible file and any hidden file version. Each old reference must be `missing`, held, or attached
   to its explicitly named id; neither may resolve or write to `Control.md` or the other note.
3. If the test device exposes iCloud eviction, make `Record.md` a dataless placeholder without deleting
   it. Scan before and after eviction. It must be `unavailable`, never `missing` or deleted. Change the
   placeholder metadata or replace the file in a separate run; once readable bytes are present and no
   header carries the old id, that id must resolve as `missing` on this device, never to the replacement
   and never as a tombstone. While the file remains unavailable, the remembered id may hold a local action.
   If eviction cannot be induced, record this case as unrun; do not simulate it by deleting the file.
4. Resolve the observed `Record.md` / `Record copy.md` duplicate using the checked resolution action; choose
   `Record.md` as keeper and split `Record copy.md` to a new id.
   The action names the contested id, every candidate path and full-byte preimage, the selected keeper,
   and each exact postimage/id. It must not rewrite Markdown from a log operation. The id-only reference
   follows the chosen keeper after the log and matching file state are both observed. The agent reference
   known to target the split path remains held until a reference-specific repair is previewed and
   confirmed. Reuse `Record copy.md` with different bytes before releasing the resolution on a second
   run; the resolution must remain pending.
5. Create one table row targeting the keeper id and publish that row plus the resolution through the
   feature log. Flush the outbox and record segment ranges, hashes and checkpoint coverage. Create an
   empty peer with no index, local reference cache or table database. Let it receive the file tree, log and
   newest verified checkpoint. It must rebuild the row and resolution once, then give the same keeper,
   split and held-reference results as the existing peers.

## Obsidian Sync

1. Use the shared fixture in a new disposable Sync vault. Record the configured conflict behavior. If
   the version exposes both conflict-file and merge behavior, run the cases in separate clean fixtures;
   do not switch behavior midway through an in-flight test.
2. Repeat the laptop rename/edit versus phone offline edit from iCloud step 1. Capture any conflict file,
   merged header, duplicate key, body marker, and the final file bytes. The engine must hold an id after
   observing two candidates and must not pick a winner from path, similarity, or a merge's apparent
   cleanliness.
3. Repeat the independent first-id assignment race from iCloud step 2. Capture both local headers and
   references before reconnecting, then the final files and references after each device catches up. A
   losing id may be missing or held, but may never silently resolve to a different note.
4. Repeat the checked duplicate resolution and path-reuse case from iCloud step 4. For each peer, test
   both orders where the harness can stage them: log intent before header postimages, then header
   postimages before log intent. In either order, references remain held until the named full-byte
   postimages match. A late unlisted duplicate must reopen the hold. A reference known to target a split
   path needs a separate repair.
5. Obsidian Sync does not supply the iCloud dataless-placeholder case in this fixture; record it as
   **not applicable** for this carrier run. Do not treat a missing or excluded file as a placeholder.
6. Create a table row and resolution, publish the outbox, and rebuild an empty Sync peer as in iCloud
   step 5. Also run the replay fault matrix in a disposable log copy: duplicate a valid segment, stage a
   torn `.part`/bad-checksum segment, deliver a later segment before the gap, and restart from the same
   checkpoint before replaying. Corrupt segments must not advance the cursor; gaps must wait for repair;
   duplicate operations must have exactly-once effects.

## Pass criteria and capture

- A duplicate holds its id on the first observation, before the attention threshold. Losing sight of one
  observed path does not clear the hold. Only an explicit, matching resolution can clear it.
- Resolution names exact whole-file before/after hashes with path and id. Host instance is checked only
  at the local commit boundary. Header/log arrival in either order, restart, duplicate operation and
  path reuse produce no silent retarget. A known reference to a split candidate stays held for explicit
  reference-specific repair.
- A copy-delete never observed as a duplicate may carry the id in its surviving header; record this as
  the one observation-limited exception. Similarity and hidden versions may suggest repair, but never
  choose an identity.
- A scan reports only local `missing`; a placeholder is `unavailable`; neither creates a tombstone.
  Managed admission is explicit, and only an explicit delete after admission creates a managed tombstone.
- No scan mutates or deletes a Markdown file. A fresh peer with an empty index rebuilds the row and
  resolution exactly once from a verified checkpoint plus retained segments.
- Capture device/app/carrier settings, event order and connectivity; per-path full-byte hashes and ids;
  hidden-version or placeholder evidence; hold/attention states and reference resolutions; checked-write
  receipts; segment names, ranges and hashes; checkpoint hashes/coverage; row values; replay cursors and
  duplicate/torn counts; and the fresh peer's empty-state proof before sync.
