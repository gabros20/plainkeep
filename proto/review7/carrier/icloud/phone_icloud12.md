# iCloud 12 phone checks (owner-run)

**Status: UNRUN.** W5 did not use a second device or enable Obsidian Sync. Run only with a fresh,
disposable synthetic vault on the laptop and phone. Do not use an existing vault or personal notes.

The single-Mac carrier run is recorded by `run_icloud12.py`; this script covers only cases that need a
second device. Reuse W2's host write fixture at
[`proto/review7/bridge/probe/phone-script.md`](../../bridge/probe/phone-script.md) for the one-note
checked-write receipt. Keep the iCloud Drive and Obsidian Sync trials separate.

## Capture before each trial

- PKF/Core build, Obsidian and OS versions, device names, carrier mode, and whether Obsidian Sync is on.
- The disposable vault identifier and a manifest of synthetic note paths, full-byte SHA-256 hashes,
  header IDs, and saved id-only/path-bound references.
- Every edit/rename's device, connectivity state, start/end time, resulting bytes and hashes. Capture
  logs and receipts before resolving anything.

## Offline rename/edit race — UNRUN

1. Start with `Trip.md` (id `pk_icloud12_trip`) and `Control.md` (a different id). Add one id-only
   reference to Trip and one durable reference to Control. Record the initial bytes and references on
   both devices.
2. Disconnect the phone from the network. On the laptop, rename `Trip.md` to `Trip renamed.md` and
   change one body line. Wait for iCloud Drive to upload the laptop result; capture the receipt and
   hashes. Do not resolve a conflict.
3. While still offline, edit the phone's old `Trip.md` body. Reconnect the laptop first and record its
   paths, IDs, references, and all conflict candidates. Then reconnect the phone and record the same
   evidence after delivery settles.
4. Pass if both candidates remain observable, neither reference silently retargets to `Control.md`,
   and the engine holds any ambiguous identity or path until an explicit resolution. Record any host
   inbound-link rewrite as an Obsidian-owned write.

## Competing first-ID assignments — UNRUN

1. Start a separate fresh copy of the disposable vault with an id-free `Trip.md`. Disconnect both
   devices before either writes an ID.
2. Use the checked first-ID assignment independently on laptop and phone, choosing different IDs. Save
   each precondition, receipt, full-byte hash, and any reference created on that device.
3. Reconnect one device at a time. After each sync, capture all visible candidate files, IDs, hashes,
   local holds, and references. Do not repair or delete a candidate before evidence is saved.
4. Pass if neither saved reference silently changes meaning and neither device rewrites `Control.md`.
   The competing IDs must remain held for an explicit person decision.

## Obsidian Sync — UNRUN

1. Use another fresh synthetic vault, not the iCloud Drive trial above. Record the Sync configuration
   and ensure both devices have completed initial setup before creating the test notes.
2. Repeat the offline rename/edit race and then the competing first-ID assignment, one scenario per
   clean fixture. Capture Obsidian Sync conflict files and versions before opening any conflict
   resolver. Keep iCloud Drive disabled for this trial if the test setup permits it.
3. Pass only if duplicate IDs, hidden versions, path hints, and references remain held as the D6 model
   requires. Sync completion alone is not evidence that a note identity was resolved.

## Return

Send the owner the captures and a short result for each section: `pass`, `fail`, or `unrun`, with the
exact device/connection order. Preserve conflicting files and versions until the evidence is reviewed.
