# W2 owner-run phone script (not run)

Run only on a disposable Obsidian mobile vault. Use the same note and request fixture as the desktop probe; do not use a personal vault.

## Fixture

Create `Home.md` with these exact properties and body, plus an ID-free core Templates file named `Task template.md`:

```markdown
---
type: note
id: pk_aaaaaaaaaaaaaaaaaaaa
title: Home
status:
big: "12345678901234567890"
tags: [alpha, beta]
---

# Home

Para A line.

Para B line.
```

The one-note edit request carries `request_id`, `target:{kind:note,id,path}`, `precondition:{byte_sha256,file_instance?}`, `owner:{kind,epoch}`, and a narrow replacement. The device host supplies `file_instance` only when it can observe one. Save the pre-edit bytes and the entire envelope with the test evidence.

## Native Properties and Templates

1. With the bridge enabled, open `Home.md` and record its bytes and Properties values. Confirm that `status` is null, `big` is the quoted string `12345678901234567890`, `id` is unchanged, and `tags` contains `alpha` and `beta`.
2. Use Properties to set `status` to `closed`, then add `gamma` to `tags`. Capture the resulting bytes and parsed values after Obsidian saves. Record any coercion or refusal.
3. Create a new note through Obsidian's core Templates command and insert `Task template`. Confirm the template source has no `id`; the note remains ID-free and its empty `status:` remains null. Capture bytes before and after insertion.
4. In a separate plainkeep New record test, create an ID-required task from that same ID-free template. Inspect the initial create payload or first stored bytes: the generated `id` and the first applicable status must already be present. Do not accept a create-then-patch result.

## Single-note write and suspension

1. Restore the exact `Home.md` fixture and close any other copy of the note. Have the host read the bytes and issue one request replacing `Para A line.` with `Para A edited.`. Save the request id and the returned receipt.
2. Wait for an `applied` receipt that echoes the request id, bridge owner epoch, checked target, precondition, and committed byte hash. Immediately background Obsidian. Force-quit the app before reopening it; do not wait for any unrelated sync or checkpoint action.
3. Reopen the same disposable vault. Capture the note bytes and the receipt. Confirm the replacement appears exactly once, the file is readable, and the committed hash matches the receipt. Record whether the phone reports the save as written, received, or checkpointed; never label it durable.
4. Repeat with a new fixture while typing `x` inside the target text after the host reports that saving started. The request must be held or refused; the typed text must remain in its paragraph. Repeat with typing in `Para B` and capture whether the request is held or safely applied. Do not retry a held request automatically.
5. As a control, force-quit while a request is still pending and before any acknowledgement. On reopen, record the file bytes and confirm no applied receipt was fabricated. If the result is uncertain, preserve the fixture and report it as a hold.

## Evidence to return

- Obsidian mobile version and platform.
- Before/after raw bytes and parsed Properties values for the native edits.
- The ID-free template bytes and the first stored bytes for plainkeep New record.
- Request envelopes, receipt or proposal, owner epoch, and hashes.
- Whether the app was backgrounded or force-quit before or after acknowledgement.
- Editor text and file bytes after reopen, including the paragraph containing any typed marker.

This script has not been run by W2. Phone suspension and force-quit results remain owner-run evidence.
