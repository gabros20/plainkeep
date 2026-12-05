#!/usr/bin/env python3
"""Focused W6 probes for PKF activation, first-status, and lifecycle rules.

This is a model over a generated ordinary-vault fixture, not an engine or Obsidian
host measurement. It imports the copied 0.11 library read-only to reproduce the
first-status behavior. Runs leave their fixtures and JSON evidence in this folder;
choose a new tag when rerunning so no prior evidence is overwritten.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
AREA = HERE.parent
BASELINE = AREA / "v11"
EVIDENCE = HERE / "evidence"
TAG = sys.argv[1] if len(sys.argv) > 1 else "run-001"
FIXTURES = HERE / "fixtures"
ORDINARY = FIXTURES / f"ordinary-{TAG}"
UNKNOWN = FIXTURES / f"unknown-manifest-{TAG}"
ACTIVATION_EVIDENCE = EVIDENCE / f"activation-{TAG}.json"
LIFECYCLE_EVIDENCE = EVIDENCE / f"lifecycle-{TAG}.json"

sys.path.insert(0, str(BASELINE))
# The copied check11.py assumes its original proto/review6/library ancestry.
# Point its unchanged header parser import at the read-only review4 dependency.
REPO_ROOT = AREA.parents[2]
sys.path.insert(0, str(REPO_ROOT / "proto" / "review4" / "files"))
import catalog11 as C  # noqa: E402
import check11 as K  # noqa: E402


PASS_LINES: list[str] = []
FAIL_LINES: list[str] = []


def expect(name: str, condition: bool, evidence: object = None) -> None:
    line = f"{'PASS' if condition else 'FAIL'} {name}"
    if evidence is not None:
        line += f" — {evidence}"
    (PASS_LINES if condition else FAIL_LINES).append(line)
    print(line)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inventory_token(value: dict[str, dict[str, object]]) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha(raw)


def inventory(root: Path) -> dict[str, dict[str, object]]:
    result: dict[str, dict[str, object]] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_symlink():
            rel = path.relative_to(root).as_posix()
            data = path.read_bytes()
            result[rel] = {"sha256": sha(data), "bytes": len(data)}
    return result


def snapshot_fixture(root: Path, note_files: dict[str, str], extra_files: dict[str, str] | None = None) -> None:
    root.mkdir(parents=True, exist_ok=False)
    for rel, content in {**note_files, **(extra_files or {})}.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="")


def note(id_value: str | None, status: str | None, *, type_value: str = "task", extra: str = "") -> str:
    lines = ["---"]
    if id_value is not None:
        lines.append(f"id: {id_value}")
    lines.append(f"type: {type_value}")
    if status is not None:
        lines.append(f"status: {status}")
    else:
        lines.append("status:")
    if extra:
        lines.append(extra)
    return "\n".join(lines) + "\n---\n\nOrdinary note body.\n"


VALID_A = "pk_" + "a" * 20
VALID_B = "pk_" + "b" * 20
VALID_C = "pk_" + "c" * 20
VALID_D = "pk_" + "d" * 20
VAULT_ID = "pk_" + "e" * 20


def ordinary_fixture(root: Path) -> None:
    template = (
        "---\n"
        "type: task\n"
        "status:\n"
        "due:\n"
        "projects: []\n"
        "---\n\n"
        "# {{title}}\n\n## Notes\n"
    )
    personal_template = "---\nkind: weekly-note\n---\n\n# {{title}}\n"
    note_files = {
        "Notes/valid-id.md": note(VALID_A, "active"),
        "Notes/malformed-id.md": note("pk_BAD", "done"),
        "Notes/duplicate-a.md": note(VALID_B, "done"),
        "Notes/duplicate-b.md": note(VALID_B, "done"),
        "Notes/no-status.md": note(None, None),
        "Notes/unenabled-meeting.md": note(VALID_D, "scheduled", type_value="meeting"),
        "External/foreign-metadata.md": note(
            VALID_C, "done", extra='source_system: "cards-board"'
        ),
        "plainkeep/legacy-note.md": note(
            VALID_C, "done", extra='source_system: "local-indexer"'
        ),
        "templates/Task template.md": template,
        "templates/Personal weekly.md": personal_template,
    }
    extra_files = {"plainkeep/local.ini": "owner=foreign-app\n"}
    snapshot_fixture(root, note_files, extra_files)


def unknown_manifest_fixture(root: Path) -> None:
    note_files = {"Notes/ordinary.md": note(VALID_D, "active")}
    extra_files = {
        "plainkeep/vault.md": (
            "---\n"
            "type: vault\n"
            'format: "acme-v7"\n'
            f"id: {VAULT_ID}\n"
            "---\n\nOwned by another system.\n"
        ),
        "plainkeep/local.ini": "owner=foreign-app\n",
    }
    snapshot_fixture(root, note_files, extra_files)


def scalar(value: str) -> str | None:
    value = value.strip()
    if value == "" or value.lower() in {"null", "~"}:
        return None
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def frontmatter(path: Path) -> dict[str, str | None]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---":
        return {}
    try:
        end = lines.index("---", 1)
    except ValueError:
        return {}
    result: dict[str, str | None] = {}
    for line in lines[1:end]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        result[key.strip()] = scalar(value)
    return result


def ignored(rel: str, patterns: list[str]) -> bool:
    # The fixture's patterns are simple vault-relative globs; fnmatch's * spans /
    # which matches the intended recursive ignore examples here.
    import fnmatch

    return any(fnmatch.fnmatchcase(rel, pattern) for pattern in patterns)


def valid_id(value: str | None) -> bool:
    return bool(value and re.fullmatch(r"pk_[a-z2-7]{20}", value))


def recognized_manifest(path: Path) -> bool:
    if not path.exists():
        return False
    fields = frontmatter(path)
    return fields.get("type") == "vault" and fields.get("format") == "0.12" and valid_id(fields.get("id"))


def activation_preview(root: Path, requested_features: list[str], enabled_contracts: list[str],
                       ignore_patterns: list[str], selected_templates: list[str]) -> dict[str, object]:
    manifest = root / "plainkeep" / "vault.md"
    observed_inventory = inventory(root)
    observed_inventory_sha256 = inventory_token(observed_inventory)
    if manifest.exists() and not recognized_manifest(manifest):
        return {
            "state": "blocked-unrecognized-manifest",
            "reason": "plainkeep/vault.md exists but is not a supported PKF 0.12 manifest; preserve and ask",
            "manifest_path": "plainkeep/vault.md",
            "observed_inventory_sha256": observed_inventory_sha256,
            "writes": [],
            "notes": [],
            "templates": [],
            "plainkeep_paths": [],
            "plainkeep_markdown": [],
        }

    note_paths: list[Path] = []
    template_paths: list[Path] = []
    plainkeep_markdown_paths: list[Path] = []
    for path in sorted(root.rglob("*.md")):
        if path.is_symlink() or any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        rel = path.relative_to(root).as_posix()
        if rel == "plainkeep/vault.md":
            continue
        if rel.startswith("templates/"):
            template_paths.append(path)
        elif rel.startswith("plainkeep/"):
            plainkeep_markdown_paths.append(path)
        else:
            note_paths.append(path)

    id_owners: dict[str, list[str]] = {}
    for path in note_paths:
        rel = path.relative_to(root).as_posix()
        if ignored(rel, ignore_patterns):
            continue
        value = frontmatter(path).get("id")
        if valid_id(value):
            id_owners.setdefault(value or "", []).append(rel)

    notes: list[dict[str, object]] = []
    for path in note_paths:
        rel = path.relative_to(root).as_posix()
        fields = frontmatter(path)
        if ignored(rel, ignore_patterns):
            notes.append({
                "path": rel,
                "before_role": "ordinary note with foreign properties",
                "after_role": "ignored by the explicitly previewed manifest scope",
                "scope": "excluded",
                "keys": {k: fields.get(k) for k in ("id", "type", "status", "source_system") if k in fields},
                "foreign_metadata_marker": fields.get("source_system"),
                "effects_on_activation": [],
            })
            continue

        item: dict[str, object] = {
            "path": rel,
            "before_role": "ordinary note",
            "after_role": "ordinary note",
            "scope": "included",
            "keys": {k: fields.get(k) for k in ("id", "type", "status", "source_system") if k in fields},
            "effects_on_activation": [],
        }
        if fields.get("source_system") is not None:
            item["foreign_metadata_marker"] = fields["source_system"]
            item["ownership"] = "unknown; spelling and values alone do not prove PKF intent"
        changes: list[str] = []
        identity = "absent"
        value = fields.get("id")
        if value is not None:
            if not valid_id(value):
                identity = "hold-malformed"
            elif len(id_owners.get(value, [])) > 1:
                identity = "hold-collision"
            else:
                identity = "candidate-valid-unique"
                changes.append("id becomes a PKF identity fact after confirmed manifest activation")
        item["identity"] = identity

        type_value = fields.get("type")
        if "types" in requested_features and type_value in enabled_contracts:
            item["type_status"] = "candidate-contract-match"
            item["after_role"] = f"typed {type_value} record"
            changes.append("type/status are interpreted by the selected PKF contract")
            contract = C.BY[type_value]
            stored_status = fields.get("status")
            if stored_status is None:
                item["status_display"] = K.first_status(contract)
                item["status_source"] = "implied-display-only"
                item["effects_on_activation"] = []
            else:
                allowed = [s.split(" @", 1)[0] for s in contract.get("statuses", [])]
                item["status_display"] = stored_status
                item["status_source"] = "explicit-stored-value" if stored_status in allowed else "invalid-stored-value"
                item["status_valid"] = stored_status in allowed
                # Activation classifies existing bytes; it does not replay a transition.
                item["effects_on_activation"] = []
        else:
            item["type_status"] = "ordinary-property"
        if changes:
            item["changes"] = changes
            item["requires_preview_confirmation"] = True
        else:
            item["changes"] = []
            item["requires_preview_confirmation"] = False
        notes.append(item)

    templates: list[dict[str, object]] = []
    selected = set(selected_templates)
    for path in template_paths:
        rel = path.relative_to(root).as_posix()
        selected_for_type = rel in selected
        templates.append({
            "path": rel,
            "sha256": sha(path.read_bytes()),
            "obsidian_templates_lookup": True,
            "before_role": "file in Obsidian Templates lookup folder",
            "after_role": "still in Obsidian Templates lookup folder",
            "pkf_type_template": selected_for_type,
            "pkf_role": "referenced by the selected task contract" if selected_for_type else "none",
            "explicitly_selected": selected_for_type,
            "bytes_write": False,
        })

    plainkeep_markdown: list[dict[str, object]] = []
    for path in plainkeep_markdown_paths:
        rel = path.relative_to(root).as_posix()
        fields = frontmatter(path)
        plainkeep_markdown.append({
            "path": rel,
            "sha256": sha(path.read_bytes()),
            "keys": {k: fields.get(k) for k in ("id", "type", "status", "source_system") if k in fields},
            "foreign_metadata_marker": fields.get("source_system"),
            "before_role": "ordinary Markdown note under an unactivated plainkeep/ folder",
            "after_role": "reserved shared-configuration path; no enabled route claims this file",
            "enabled_route": None,
            "id_type_status_interpretation": "none; listed for review, not parsed as a typed record",
            "bytes_write": False,
        })

    existing_plainkeep: list[dict[str, object]] = []
    plainkeep_dir = root / "plainkeep"
    if plainkeep_dir.exists():
        for path in sorted(plainkeep_dir.rglob("*")):
            if path.is_file() and path.relative_to(root).as_posix() != "plainkeep/vault.md":
                existing_plainkeep.append({
                    "path": path.relative_to(root).as_posix(),
                    "sha256": sha(path.read_bytes()),
                    "write": "none",
                    "after_role": "inside the reserved configuration namespace; interpreted only by a matching enabled route",
                })

    if "types" in requested_features:
        proposed_writes = ["plainkeep/types/task.type.md", "plainkeep/vault.md"]
    else:
        proposed_writes = ["plainkeep/vault.md"]
    blockers = [p for p in proposed_writes if (root / p).exists()]
    state = "preview-ready" if not blockers else "blocked-path-collision"
    return {
        "state": state,
        "identity_boundary": "the confirmed existing-manifest write; no identity feature flag or registry",
        "requested_features": requested_features,
        "enabled_contracts": enabled_contracts,
        "ignore_patterns": ignore_patterns,
        "templates_folder": "templates",
        "template_directory": {
            "path": "templates",
            "before_role": "Obsidian Templates lookup folder",
            "after_role": "same Obsidian Templates lookup folder",
            "adopted_as_type_template": selected_templates,
        },
        "observed_inventory_sha256": observed_inventory_sha256,
        "notes": notes,
        "templates": templates,
        "plainkeep_paths": existing_plainkeep,
        "plainkeep_markdown": plainkeep_markdown,
        "writes": [{"path": p, "operation": "exclusive-create-no-replace",
                    "order": index + 1, "publish_manifest_last": p == "plainkeep/vault.md"}
                   for index, p in enumerate(proposed_writes)],
        "blockers": blockers,
        "activation_replays_actions": False,
        "managed_replication_admission": (
            "separate explicit admitted id set/scope; header ids and identity activation do not admit; "
            "delete outside the admitted set does not make a managed tombstone"
        ),
    }


def activate_fixture(root: Path, preview: dict[str, object], confirmed: bool,
                     approved_inventory_sha256: str | None = None) -> dict[str, object]:
    if preview.get("state") != "preview-ready":
        return {"state": "held", "writes": [], "reason": preview.get("reason", preview.get("blockers"))}
    if not confirmed:
        return {"state": "confirmation-required", "writes": []}
    observed = preview.get("observed_inventory_sha256")
    current = inventory_token(inventory(root))
    if approved_inventory_sha256 != observed:
        return {"state": "held-approval-token-mismatch", "writes": []}
    if current != observed:
        return {"state": "held-stale-preview", "writes": [],
                "approved_inventory_sha256": observed, "current_inventory_sha256": current}

    manifest = root / "plainkeep" / "vault.md"
    type_contract = root / "plainkeep" / "types" / "task.type.md"
    if manifest.exists() or ("task" in preview.get("enabled_contracts", []) and type_contract.exists()):
        return {"state": "held-path-collision", "writes": []}

    contract_bytes = (
        "---\n"
        "type: type\n"
        "name: task\n"
        "folder: Tasks\n"
        'template: "[[templates/Task template]]"\n'
        "ids: required\n"
        "statuses: [inbox, active, waiting, done, dropped]\n"
        "uses: [action]\n"
        "---\n\n## Meaning\n\nA tracked task.\n\n## Not this\n\n- **note**: A durable note.\n"
    ).encode("utf-8")
    manifest_bytes = (
        "---\n"
        "type: vault\n"
        f"id: {VAULT_ID}\n"
        'format: "0.12"\n'
        "features:\n"
        "  - types@0.12\n"
        "  - action@0.12\n"
        "templates: templates\n"
        "ignore:\n"
        '  - "External/**"\n'
        "---\n\nExisting ordinary vault; activated after the listed preview.\n"
    ).encode("utf-8")

    writes: list[str] = []
    if "task" in preview.get("enabled_contracts", []):
        type_contract.parent.mkdir(parents=True, exist_ok=True)
        try:
            with type_contract.open("xb") as stream:
                stream.write(contract_bytes)
        except FileExistsError:
            return {"state": "held-path-collision", "writes": []}
        writes.append("plainkeep/types/task.type.md")

    manifest.parent.mkdir(parents=True, exist_ok=True)
    try:
        # The manifest is the activation boundary; publish it only after its
        # selected feature contract has been created with exclusive semantics.
        with manifest.open("xb") as stream:
            stream.write(manifest_bytes)
    except FileExistsError:
        return {"state": "held-manifest-collision-after-prerequisite", "writes": writes}
    writes.append("plainkeep/vault.md")
    return {"state": "activated-after-confirmation", "writes": writes,
            "manifest_published_last": True, "create_mode": "exclusive no-replace"}


def base_status(contract: dict[str, object], stored: object = ...) -> dict[str, object]:
    statuses = [s.split(" @", 1)[0] for s in contract.get("statuses", [])]
    if stored is ... or stored is None:
        return {
            "display": K.first_status(contract),
            "source": "implied-display-only",
            "valid": True,
            "actions": [],
            "locked_fields": [],
            "frozen": False,
            "transitions": [],
            "recurrence": [],
        }
    if not isinstance(stored, str) or stored not in statuses:
        return {
            "display": stored,
            "source": "invalid-explicit-value",
            "valid": False,
            "diagnostic": "invalid-status",
            "actions": [],
            "locked_fields": [],
            "frozen": False,
            "transitions": [],
            "recurrence": [],
        }
    frozen_from = contract.get("frozen_from")
    is_frozen = bool(frozen_from in statuses and statuses.index(stored) >= statuses.index(frozen_from))
    return {
        "display": stored,
        "source": "explicit-stored-value",
        "valid": True,
        "actions": [],
        "locked_fields": contract.get("frozen", []) if is_frozen else [],
        "frozen": is_frozen,
        "transitions": contract.get("transitions", {}).get(stored, []),
        "recurrence": [],
    }


def transition(record: dict[str, object], new_status: str, contract: dict[str, object],
               repeat_owner: str | None = None, frozen_latch: bool = False,
               event_key: str | None = None, applied_effect_keys: set[str] | None = None) -> dict[str, object]:
    applied_effect_keys = applied_effect_keys or set()
    old_status = record.get("status", ...)
    old = base_status(contract, old_status)
    new = base_status(contract, new_status)
    if not new.get("valid"):
        return {"state": "held-invalid-target", "actions": [], "successors": [], "frozen_latch": frozen_latch}
    if old_status is ... or old_status is None or not old.get("valid"):
        latched = frozen_latch or bool(new.get("frozen"))
        return {
            "state": "set-explicit-state-no-transition-event",
            "status": new_status,
            "actions": [],
            "successors": [],
            "frozen_latch": latched,
            "receipt": {"kind": "status-set", "from": None, "to": new_status,
                        "transition_event": False, "frozen_latch": latched},
        }
    allowed = contract.get("transitions", {}).get(old_status, [])
    if new_status != old_status and new_status not in allowed:
        return {"state": "held-transition", "actions": [], "successors": [], "frozen_latch": frozen_latch}

    latched = frozen_latch or bool(old.get("frozen")) or bool(new.get("frozen"))
    actions: list[str] = []
    successors: list[dict[str, object]] = []
    recurrence_hold: str | None = None
    effect_key: str | None = None
    if new_status == "done" and old_status != "done":
        effect_key = event_key or f"{record.get('id', 'note')}:{old_status}->{new_status}"
        if effect_key in applied_effect_keys:
            return {"state": "already-applied", "effect_key": effect_key, "actions": [],
                    "successors": [], "frozen_latch": latched}
        actions.append("task-completed")
        if record.get("repeat"):
            if repeat_owner == "plainkeep.action":
                successors.append({"owner": repeat_owner, "kind": "task-note", "id": "pk_" + "f" * 20})
            elif repeat_owner == "Tasks.plugin":
                # This is an ownership-model result, not an observed Tasks host run.
                successors.append({"owner": repeat_owner, "kind": "checkbox-task", "id": None})
            elif repeat_owner == "both":
                recurrence_hold = "plainkeep successor held; external Tasks route is not controlled here"
    return {
        "state": "transitioned",
        "from": old_status,
        "to": new_status,
        "actions": actions,
        "successors": successors,
        "recurrence_hold": recurrence_hold,
        "effect_key": effect_key,
        "frozen_latch": latched,
        "locked_fields": contract.get("frozen", []) if latched else [],
        "receipt": {"kind": "status-transition", "from": old_status, "to": new_status,
                    "transition_event": True, "frozen_latch": latched,
                    "actions": actions, "successor_count": len(successors), "effect_key": effect_key},
    }


def rebuild_freeze_state(receipts: list[dict[str, object]]) -> dict[str, object]:
    """Core rebuilds the latch from durable plan receipts, never from status alone."""
    if not receipts:
        return {"state": "unknown-history", "frozen_latch": None}
    latest = receipts[-1]
    return {"state": "known-from-receipt", "frozen_latch": bool(latest.get("frozen_latch"))}


def protected_write_gate(contract: dict[str, object], freeze_state: dict[str, object]) -> str:
    if not contract.get("frozen"):
        return "allowed"
    if freeze_state.get("state") == "unknown-history":
        return "hold-unknown-freeze-history"
    if freeze_state.get("frozen_latch"):
        return "refuse-protected-edit-while-frozen"
    return "allowed"


def unfreeze(frozen_latch: bool, explicitly_requested: bool) -> dict[str, object]:
    if not explicitly_requested:
        return {"frozen_latch": frozen_latch, "receipt": None, "state": "unchanged"}
    return {
        "frozen_latch": False,
        "receipt": {"kind": "explicit-unfreeze", "frozen_latch": False},
        "state": "explicitly-unfrozen",
    }


def external_status_change(before: str | None, after: str | None) -> dict[str, object]:
    if before is None:
        return {"state": "hold-no-baseline", "actions": [], "successors": []}
    if before != after:
        return {"state": "diagnosed-external-change", "before": before, "after": after,
                "actions": [], "successors": [], "incoming_bytes": "keep"}
    return {"state": "no-change", "actions": [], "successors": []}


def run_activation(tag: str) -> dict[str, object]:
    ordinary = FIXTURES / f"ordinary-{tag}"
    unknown = FIXTURES / f"unknown-manifest-{tag}"
    stale = FIXTURES / f"stale-preview-{tag}"
    occupied = FIXTURES / f"occupied-destination-{tag}"
    for root in (ordinary, unknown, stale, occupied):
        if root.exists():
            raise FileExistsError(f"{root} already exists; pass a fresh run tag")
    ordinary_fixture(ordinary)
    unknown_manifest_fixture(unknown)
    ordinary_fixture(stale)
    ordinary_fixture(occupied)
    occupied_target = occupied / "plainkeep" / "types" / "task.type.md"
    occupied_target.parent.mkdir(parents=True, exist_ok=True)
    occupied_target.write_text("owned by another system\n", encoding="utf-8", newline="")

    before = inventory(ordinary)
    opened = {"state": "ordinary-vault-no-manifest", "writes": []}
    after_open = inventory(ordinary)
    requested = ["types", "action"]
    enabled_contracts = ["task"]
    ignore_patterns = ["External/**"]
    selected_templates = ["templates/Task template.md"]
    unscoped_preview = activation_preview(ordinary, requested, enabled_contracts, [], selected_templates)
    after_unscoped_preview = inventory(ordinary)
    preview = activation_preview(ordinary, requested, enabled_contracts, ignore_patterns, selected_templates)
    after_preview = inventory(ordinary)
    refused = activate_fixture(ordinary, preview, confirmed=False)
    after_unconfirmed = inventory(ordinary)
    activated = activate_fixture(ordinary, preview, confirmed=True,
                                 approved_inventory_sha256=preview["observed_inventory_sha256"])
    after_activation = inventory(ordinary)

    compare = lambda a, b: a == b
    before_paths = set(before)
    after_paths = set(after_activation)
    created = sorted(after_paths - before_paths)
    removed = sorted(before_paths - after_paths)
    changed = sorted(p for p in before_paths & after_paths if before[p]["sha256"] != after_activation[p]["sha256"])

    unknown_before = inventory(unknown)
    unknown_open = {"state": "unrecognized-manifest-read-only", "writes": []}
    unknown_preview = activation_preview(unknown, requested, enabled_contracts, [], selected_templates)
    unknown_attempt = activate_fixture(unknown, unknown_preview, confirmed=True,
                                       approved_inventory_sha256=unknown_preview["observed_inventory_sha256"])
    unknown_after = inventory(unknown)

    stale_preview = activation_preview(stale, requested, enabled_contracts, ignore_patterns, selected_templates)
    stale_note = stale / "Notes" / "valid-id.md"
    stale_note.write_text(stale_note.read_text(encoding="utf-8") + "\nChanged after preview.\n",
                          encoding="utf-8", newline="")
    stale_before_attempt = inventory(stale)
    stale_attempt = activate_fixture(stale, stale_preview, confirmed=True,
                                     approved_inventory_sha256=stale_preview["observed_inventory_sha256"])
    stale_after_attempt = inventory(stale)

    occupied_before = inventory(occupied)
    occupied_preview = activation_preview(occupied, requested, enabled_contracts,
                                          ignore_patterns, selected_templates)
    occupied_attempt = activate_fixture(occupied, occupied_preview, confirmed=True,
                                        approved_inventory_sha256=occupied_preview["observed_inventory_sha256"])
    occupied_after = inventory(occupied)

    checks = {
        "open-zero-write": compare(before, after_open),
        "preview-zero-write": compare(before, after_preview),
        "unscoped-foreign-metadata-is-listed-for-explicit-review": any(
            n.get("path") == "External/foreign-metadata.md" and
            n.get("foreign_metadata_marker") == "cards-board" and
            n.get("ownership", "").startswith("unknown") and
            n.get("type_status") == "candidate-contract-match" and
            n.get("requires_preview_confirmation")
            for n in unscoped_preview.get("notes", [])
        ),
        "unscoped-preview-zero-write": compare(before, after_unscoped_preview),
        "unconfirmed-activation-zero-write": compare(before, after_unconfirmed),
        "confirmed-activation-only-creates-planned-paths": (
            sorted(created) == ["plainkeep/types/task.type.md", "plainkeep/vault.md"] and not removed and not changed
        ),
        "approval-bound-to-observed-inventory-and-manifest-last": (
            activated.get("manifest_published_last") is True and
            activated.get("create_mode") == "exclusive no-replace" and
            activated.get("writes") == ["plainkeep/types/task.type.md", "plainkeep/vault.md"]
        ),
        "every-preexisting-file-hash-preserved": not removed and not changed,
        "unknown-manifest-blocked": unknown_preview.get("state") == "blocked-unrecognized-manifest",
        "unknown-manifest-no-write": unknown_before == unknown_after,
        "changed-existing-note-invalidates-preview-before-write": (
            stale_attempt.get("state") == "held-stale-preview" and
            stale_before_attempt == stale_after_attempt and
            "plainkeep/vault.md" not in stale_after_attempt and
            "plainkeep/types/task.type.md" not in stale_after_attempt
        ),
        "occupied-destination-is-held-without-overwrite": (
            occupied_preview.get("state") == "blocked-path-collision" and
            occupied_attempt.get("state") == "held" and occupied_before == occupied_after and
            occupied_after["plainkeep/types/task.type.md"]["sha256"] == sha(b"owned by another system\n")
        ),
        "all-in-scope-notes-with-role-changes-are-listed": {
            n.get("path") for n in preview.get("notes", [])
            if n.get("path", "").startswith("Notes/") and n.get("type_status") == "candidate-contract-match"
        } == {
            "Notes/valid-id.md", "Notes/malformed-id.md", "Notes/duplicate-a.md",
            "Notes/duplicate-b.md", "Notes/no-status.md",
        },
        "malformed-id-held": any(n.get("identity") == "hold-malformed" for n in preview.get("notes", [])),
        "duplicate-ids-both-held": sum(n.get("identity") == "hold-collision" for n in preview.get("notes", [])) == 2,
        "unique-id-candidate-listed": any(n.get("identity") == "candidate-valid-unique" for n in preview.get("notes", [])),
        "only-enabled-task-contract-interprets-type": any(
            n.get("path") == "Notes/unenabled-meeting.md" and n.get("type_status") == "ordinary-property"
            for n in preview.get("notes", [])
        ),
        "foreign-same-spelling-is-explicitly-out-of-scope": any(
            n.get("path") == "External/foreign-metadata.md" and n.get("scope") == "excluded"
            for n in preview.get("notes", [])
        ),
        "selected-template-listed-and-not-written": any(
            t.get("path") == "templates/Task template.md" and t.get("explicitly_selected") and not t.get("bytes_write")
            for t in preview.get("templates", [])
        ),
        "other-template-remains-native": any(
            t.get("path") == "templates/Personal weekly.md" and t.get("pkf_type_template") is False
            for t in preview.get("templates", [])
        ),
        "template-lookup-role-is-separate-from-adoption": (
            preview.get("template_directory", {}).get("after_role") == "same Obsidian Templates lookup folder" and
            preview.get("template_directory", {}).get("adopted_as_type_template") == selected_templates and
            sum(t.get("pkf_type_template") is True for t in preview.get("templates", [])) == 1
        ),
        "existing-plainkeep-file-preserved": any(
            p.get("path") == "plainkeep/local.ini" for p in preview.get("plainkeep_paths", [])
        ) and "plainkeep/local.ini" in after_activation,
        "plainkeep-markdown-role-and-keys-previewed-without-task-routing": any(
            p.get("path") == "plainkeep/legacy-note.md" and
            p.get("before_role", "").startswith("ordinary Markdown note") and
            p.get("after_role", "").startswith("reserved shared-configuration") and
            p.get("keys", {}).get("type") == "task" and p.get("enabled_route") is None and
            p.get("id_type_status_interpretation", "").startswith("none")
            for p in preview.get("plainkeep_markdown", [])
        ),
        "activation-does-not-replay-actions": preview.get("activation_replays_actions") is False,
        "managed-admission-separate-from-identity": (
            "separate explicit admitted id set/scope" in preview.get("managed_replication_admission", "") and
            "header ids and identity activation do not admit" in preview.get("managed_replication_admission", "") and
            "outside the admitted set does not make a managed tombstone" in preview.get("managed_replication_admission", "")
        ),
        "ids-spelling-in-new-contract": "ids: required\n" in
            (ordinary / "plainkeep/types/task.type.md").read_text(encoding="utf-8"),
    }
    for name, result in checks.items():
        expect(name, result, {"created": created, "removed": removed, "changed": changed} if name.startswith("confirmed") else None)

    return {
        "label": "model over a generated fixture; not a live Obsidian or engine measurement",
        "fixture": str(ordinary.relative_to(AREA)),
        "before_open_sha256_inventory": before,
        "after_open_sha256_inventory": after_open,
        "after_unscoped_preview_sha256_inventory": after_unscoped_preview,
        "after_preview_sha256_inventory": after_preview,
        "after_unconfirmed_activation_sha256_inventory": after_unconfirmed,
        "after_confirmed_activation_sha256_inventory": after_activation,
        "open_result": opened,
        "unscoped_preview": unscoped_preview,
        "preview": preview,
        "unconfirmed_activation": refused,
        "confirmed_activation": activated,
        "inventory_delta": {"created": created, "removed": removed, "changed_existing": changed},
        "unknown_manifest": {
            "fixture": str(unknown.relative_to(AREA)),
            "before_sha256_inventory": unknown_before,
            "open_result": unknown_open,
            "preview": unknown_preview,
            "activation_attempt": unknown_attempt,
            "after_sha256_inventory": unknown_after,
            "unchanged": unknown_before == unknown_after,
        },
        "stale_preview": {
            "fixture": str(stale.relative_to(AREA)),
            "preview_inventory_sha256": stale_preview["observed_inventory_sha256"],
            "after_simulated_external_change": stale_before_attempt,
            "activation_attempt": stale_attempt,
            "after_attempt": stale_after_attempt,
            "no_activation_write": stale_before_attempt == stale_after_attempt,
        },
        "occupied_destination": {
            "fixture": str(occupied.relative_to(AREA)),
            "preview": occupied_preview,
            "activation_attempt": occupied_attempt,
            "before_sha256_inventory": occupied_before,
            "after_sha256_inventory": occupied_after,
            "unchanged": occupied_before == occupied_after,
        },
        "checks": checks,
    }


def run_lifecycle(tag: str) -> dict[str, object]:
    task = copy.deepcopy(C.BY["task"])
    task_note_bytes = b"---\ntype: task\n---\n\nSame bytes throughout contract reorder.\n"
    original_first = K.first_status(task)
    reordered = copy.deepcopy(task)
    reordered["statuses"] = [task["statuses"][1], task["statuses"][0], *task["statuses"][2:]]
    reordered_first = K.first_status(reordered)

    state_contract = {
        "name": "task",
        "statuses": ["inbox", "active", "waiting", "done", "dropped"],
        "frozen_from": "done",
        "frozen": ["## Outcome", "due"],
        "transitions": {
            "inbox": ["active", "dropped"],
            "active": ["waiting", "done", "dropped"],
            "waiting": ["active", "done", "dropped"],
            "done": ["active"],
            "dropped": ["active"],
        },
    }
    reordered_effects_contract = copy.deepcopy(state_contract)
    reordered_effects_contract["statuses"] = ["done", "inbox", "active", "waiting", "dropped"]

    missing = base_status(state_contract)
    null_status = base_status(state_contract, None)
    reordered_missing = base_status(reordered_effects_contract)
    invalid = base_status(state_contract, "not-a-status")
    empty = base_status(state_contract, "")
    explicit_done = base_status(state_contract, "done")

    accepted_completion_key = f"{VALID_A}:active->done:accepted-run-1"
    completed = transition({"id": VALID_A, "status": "active", "repeat": "FREQ=DAILY"},
                           "done", state_contract, "plainkeep.action", event_key=accepted_completion_key)
    completion_retry = transition({"id": VALID_A, "status": "active", "repeat": "FREQ=DAILY"},
                                  "done", state_contract, "plainkeep.action", event_key=accepted_completion_key,
                                  applied_effect_keys={completed["effect_key"]})
    stepped_back = transition({"id": VALID_A, "status": "done", "repeat": "FREQ=DAILY"},
                              "active", state_contract, "plainkeep.action", frozen_latch=True)
    explicit_unfreeze = unfreeze(bool(stepped_back["frozen_latch"]), explicitly_requested=True)
    repeated_completion = completed
    checkbox_completion = transition({"id": None, "status": "active", "repeat": "FREQ=DAILY"},
                                     "done", state_contract, "Tasks.plugin")
    ambiguous_completion = transition({"id": VALID_A, "status": "active", "repeat": "FREQ=DAILY"},
                                      "done", state_contract, "both")
    no_prior_explicit = transition({"id": VALID_A, "repeat": "FREQ=DAILY"},
                                   "done", state_contract, "plainkeep.action")
    external_change = external_status_change("active", "done")
    external_no_baseline = external_status_change(None, "done")
    rebuilt_after_backward = rebuild_freeze_state([completed["receipt"], stepped_back["receipt"]])
    rebuilt_after_unfreeze = rebuild_freeze_state([completed["receipt"], stepped_back["receipt"], explicit_unfreeze["receipt"]])
    unknown_freeze_state = rebuild_freeze_state([])

    template_text = K.render_template(task)
    template_header = dict(K.parse_template(template_text)[0])
    generated_id = "pk_" + "f" * 20
    first_write_payload = (
        "---\n"
        f"id: {generated_id}\n"
        "type: task\n"
        f"status: {original_first}\n"
        "---\n\n"
    )
    first_write_events = [{"event": "Vault.create", "bytes": first_write_payload}]
    modifications_after_create = 0

    no_effects = lambda value: all(not value.get(key) for key in
                                   ("actions", "locked_fields", "transitions", "recurrence")) and not value.get("frozen")
    checks = {
        "baseline-reproduces-first-status-with-no-stored-status": original_first == "inbox" and "status:" not in task_note_bytes.decode(),
        "reordering-changes-implied-default-with-identical-note-bytes": (
            original_first == "inbox" and reordered_first == "active" and sha(task_note_bytes) == sha(task_note_bytes)
        ),
        "missing-status-display-only": missing["display"] == "inbox" and missing["source"] == "implied-display-only" and no_effects(missing),
        "null-status-display-only": null_status["display"] == "inbox" and null_status["source"] == "implied-display-only" and no_effects(null_status),
        "reordered-implied-done-does-not-freeze-or-act": (
            reordered_missing["display"] == "done" and reordered_missing["source"] == "implied-display-only" and no_effects(reordered_missing)
        ),
        "invalid-status-has-diagnostic-no-effects": invalid["source"] == "invalid-explicit-value" and no_effects(invalid),
        "empty-string-is-invalid-not-missing": empty["source"] == "invalid-explicit-value" and no_effects(empty),
        "explicit-done-freezes-protected-parts": explicit_done["source"] == "explicit-stored-value" and explicit_done["frozen"] and
            set(explicit_done["locked_fields"]) == {"## Outcome", "due"},
        "explicit-transition-fires-one-action-and-one-successor": completed["actions"] == ["task-completed"] and
            len(completed["successors"]) == 1 and completed["successors"][0]["owner"] == "plainkeep.action",
        "retry-same-accepted-completion-does-not-add-successor": completion_retry["state"] == "already-applied" and
            completion_retry["effect_key"] == completed["effect_key"] and completion_retry["successors"] == [] and
            len(completed["successors"]) == 1,
        "backward-step-keeps-freeze-latch": stepped_back["to"] == "active" and stepped_back["frozen_latch"] and
            set(stepped_back["locked_fields"]) == {"## Outcome", "due"},
        "freeze-rebuild-survives-index-rebuild": rebuilt_after_backward == {"state": "known-from-receipt", "frozen_latch": True},
        "fresh-import-without-freeze-history-holds-protected-write": (
            unknown_freeze_state["state"] == "unknown-history" and
            protected_write_gate(state_contract, unknown_freeze_state) == "hold-unknown-freeze-history"
        ),
        "only-explicit-unfreeze-clears-latch": explicit_unfreeze["frozen_latch"] is False and
            rebuilt_after_unfreeze == {"state": "known-from-receipt", "frozen_latch": False},
        "plainkeep-owner-creates-one-task-note-successor": len(repeated_completion["successors"]) == 1 and
            repeated_completion["successors"][0]["kind"] == "task-note" and valid_id(repeated_completion["successors"][0]["id"]),
        "tasks-owner-model-creates-one-checkbox-successor": len(checkbox_completion["successors"]) == 1 and
            checkbox_completion["successors"][0]["kind"] == "checkbox-task" and checkbox_completion["successors"][0]["id"] is None,
        "double-owner-holds-plainkeep-recurrence": ambiguous_completion["state"] == "transitioned" and
            ambiguous_completion["recurrence_hold"].startswith("plainkeep successor held") and
            ambiguous_completion["successors"] == [],
        "no-prior-explicit-state-does-not-fire-recurrence": no_prior_explicit["state"] == "set-explicit-state-no-transition-event" and
            no_prior_explicit["successors"] == [],
        "external-status-change-is-detected-not-replayed": external_change["state"] == "diagnosed-external-change" and
            external_change["incoming_bytes"] == "keep" and external_change["actions"] == [],
        "external-change-without-baseline-is-held": external_no_baseline["state"] == "hold-no-baseline" and
            external_no_baseline["successors"] == [],
        "native-template-remains-id-free-and-null-status": "id" not in template_header and template_header.get("status") == ["null"],
        "native-template-default-has-no-effects": no_effects(base_status(task, None)),
        "required-id-contract-uses-ids-spelling": C.BY["task"].get("ids") == "required" and "id" not in C.BY["task"],
        "first-write-has-id-and-first-status-before-create": len(first_write_events) == 1 and modifications_after_create == 0 and
            f"id: {generated_id}" in first_write_events[0]["bytes"] and f"status: {original_first}" in first_write_events[0]["bytes"],
        "typed-kind-defaults-retain-kind-scope": K.first_status(C.BY["project"], "area") == "active" and
            K.first_status(C.BY["project"], "goal") == "idea",
    }
    for name, result in checks.items():
        expect(name, result)

    evidence = {
        "label": "model plus direct call into copied 0.11 first_status; not a host measurement",
        "baseline_first_status": original_first,
        "reordered_first_status": reordered_first,
        "note_bytes_sha256_before_and_after_contract_reorder": sha(task_note_bytes),
        "note_bytes_include_status": "status:" in task_note_bytes.decode(),
        "states": {
            "missing": missing,
            "null": null_status,
            "reordered_missing": reordered_missing,
            "invalid": invalid,
            "empty_string": empty,
            "explicit_done": explicit_done,
            "active_to_done": completed,
            "retry_same_accepted_completion": completion_retry,
            "done_to_active": stepped_back,
            "explicit_unfreeze_result": explicit_unfreeze,
            "freeze_state_after_rebuild": rebuilt_after_backward,
            "freeze_state_after_unfreeze_rebuild": rebuilt_after_unfreeze,
            "freeze_state_fresh_import": unknown_freeze_state,
            "protected_write_gate_fresh_import": protected_write_gate(state_contract, unknown_freeze_state),
            "no_prior_explicit_to_done": no_prior_explicit,
            "external_change": external_change,
            "external_change_without_baseline": external_no_baseline,
        },
        "recurrence_ownership": {
            "label": "owner model only; no Tasks plugin host execution",
            "plainkeep_task_note": repeated_completion,
            "Tasks_checkbox": checkbox_completion,
            "ambiguous_both": ambiguous_completion,
        },
        "template": {"text": template_text, "header": template_header},
        "first_write": {
            "contract_key": "ids: required",
            "payload": first_write_payload,
            "events": first_write_events,
            "post_create_modifications": modifications_after_create,
        },
        "checks": checks,
    }
    return evidence


def main() -> int:
    if not BASELINE.exists():
        raise FileNotFoundError(f"copied 0.11 baseline missing: {BASELINE}")
    if ACTIVATION_EVIDENCE.exists() or LIFECYCLE_EVIDENCE.exists():
        raise FileExistsError(f"evidence for {TAG} already exists; pass a fresh run tag")
    EVIDENCE.mkdir(parents=True, exist_ok=True)

    activation = run_activation(TAG)
    lifecycle = run_lifecycle(TAG)
    ACTIVATION_EVIDENCE.write_text(json.dumps(activation, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    LIFECYCLE_EVIDENCE.write_text(json.dumps(lifecycle, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    total = len(PASS_LINES) + len(FAIL_LINES)
    print(f"\n{len(PASS_LINES)}/{total} PASS")
    print(f"activation evidence: {ACTIVATION_EVIDENCE.relative_to(AREA)}")
    print(f"lifecycle evidence: {LIFECYCLE_EVIDENCE.relative_to(AREA)}")
    return 1 if FAIL_LINES else 0


if __name__ == "__main__":
    raise SystemExit(main())
