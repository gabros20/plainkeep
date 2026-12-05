"""D6 identity and delivery contract model for the PKF 0.12 proposal.

This is a deterministic, stdlib-only protocol model. It is not an adapter for any real
carrier. A carrier owns file bytes; the model's identity layer only observes them.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from typing import Any


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(value: bytes | str) -> str:
    if isinstance(value, str):
        value = value.encode("utf-8")
    return hashlib.sha256(value).hexdigest()


class PreconditionFailed(Exception):
    pass


@dataclass(frozen=True)
class FileValue:
    record_id: str | None
    body: str
    instance: str
    available: bool = True
    metadata: str = "meta-1"
    other_header: str = ""

    @property
    def header_bytes(self) -> str:
        lines = [self.other_header] if self.other_header else []
        if self.record_id is not None:
            lines.append(f"id: {self.record_id}")
        return "\n".join(lines) + ("\n" if lines else "")

    @property
    def header_hash(self) -> str:
        return digest(self.header_bytes)

    @property
    def content_hash(self) -> str:
        return digest(self.header_bytes + "---body---\n" + self.body)

    def portable_state(self) -> dict[str, str | None]:
        return {
            "id": self.record_id,
            "header_hash": self.header_hash,
            "content_hash": self.content_hash,
        }


def checked_header_change(
    path: str,
    current: FileValue,
    observed: FileValue,
    new_id: str,
) -> tuple[FileValue, dict[str, Any]]:
    """Apply a person's checked header edit; instance is local evidence, never portable."""
    if (
        current.instance != observed.instance
        or current.record_id != observed.record_id
        or current.header_hash != observed.header_hash
        or current.content_hash != observed.content_hash
        or not current.available
    ):
        raise PreconditionFailed(f"stale target at {path}")
    changed = FileValue(
        record_id=new_id,
        body=current.body,
        instance=current.instance,
        available=True,
        metadata=current.metadata,
        other_header=current.other_header,
    )
    receipt = {
        "path": path,
        "target_id_before": current.record_id,
        "source_content_hash": current.content_hash,
        "source_header_hash": current.header_hash,
        "file_instance_local": current.instance,
        "result_id": new_id,
        "result_content_hash": changed.content_hash,
        "result_header_hash": changed.header_hash,
    }
    return changed, receipt


def make_resolution(
    source_id: str,
    before: dict[str, FileValue],
    after: dict[str, FileValue],
    keeper_path: str,
) -> dict[str, Any]:
    """Build portable, exact pre/post evidence for an explicit identity decision."""
    if set(before) != set(after) or keeper_path not in before:
        raise ValueError("resolution must name every observed path and its keeper")
    if any(f.record_id != source_id for f in before.values()):
        raise ValueError("every pre-state must carry the contested source id")
    if after[keeper_path].record_id != source_id:
        raise ValueError("the chosen keeper retains the source id")
    split_ids = [after[p].record_id for p in sorted(after) if p != keeper_path]
    if any(x is None or x == source_id for x in split_ids) or len(split_ids) != len(set(split_ids)):
        raise ValueError("every split path needs its own new id")
    entries = []
    for path in sorted(before):
        entries.append({
            "path": path,
            "role": "keeper" if path == keeper_path else "split",
            "before": before[path].portable_state(),
            "after": after[path].portable_state(),
        })
    value = {"source_id": source_id, "keeper_path": keeper_path, "entries": entries}
    value["resolution_id"] = digest(canonical(value))[:32]
    return value


def make_operation(member: str, seq: int, kind: str, **payload: Any) -> dict[str, Any]:
    value = {"member": member, "seq": seq, "kind": kind, **payload}
    value["uid"] = digest(canonical(value))
    return value


def _valid_operation(op: dict[str, Any]) -> bool:
    bare = dict(op)
    uid = bare.pop("uid", None)
    return bool(uid) and uid == digest(canonical(bare))


def encode_segment(ops: list[dict[str, Any]]) -> bytes:
    if not ops:
        raise ValueError("a segment needs at least one operation")
    members = {o["member"] for o in ops}
    if len(members) != 1 or any(not _valid_operation(o) for o in ops):
        raise ValueError("segment operations must be valid and from one member")
    seqs = [o["seq"] for o in ops]
    body = {
        "member": ops[0]["member"],
        "start": min(seqs),
        "end": max(seqs),
        "ops": ops,
    }
    body["checksum"] = digest(canonical(body))
    return canonical(body)


def corrupt_segment(segment: bytes) -> bytes:
    body = json.loads(segment)
    body["checksum"] = "0" * 64
    return canonical(body)


class IdentityPeer:
    """Local observations and durable holds. Scans never write a Markdown file."""

    def __init__(self, name: str, attention_scans: int = 4):
        self.name = name
        self.attention_scans = attention_scans
        self.files: dict[str, FileValue] = {}
        self.index: dict[str, dict[str, Any]] = {}
        self.conflicts: dict[str, dict[str, Any]] = {}
        self.pending_resolutions: dict[str, dict[str, Any]] = {}
        self.resolution_conflicts: dict[str, dict[str, dict[str, Any]]] = {}
        self.resolutions: dict[str, dict[str, Any]] = {}
        self.attention: set[str] = set()
        self.attention_counts: dict[str, int] = {}
        self.repair_evidence: list[dict[str, Any]] = []
        self.references: list[dict[str, Any]] = []
        self.reference_repairs: list[dict[str, Any]] = []
        self.reference_seq = 0
        self.events: list[dict[str, Any]] = []
        self.managed_profile: str | None = None
        self.admitted_ids: set[str] = set()
        self.tombstones: list[dict[str, Any]] = []
        self.deleted_ids: set[str] = set()
        self.scan_mutations = 0
        self.person_seq = 0

    def scan(self) -> list[dict[str, Any]]:
        before_bytes = {p: f.content_hash for p, f in self.files.items() if f.available}
        previous = self.index
        current: dict[str, dict[str, Any]] = {}
        for path, f in sorted(self.files.items()):
            if f.available:
                current[path] = {
                    **f.portable_state(),
                    "state": "present",
                    "metadata": f.metadata,
                    "instance": f.instance,
                }
            else:
                old = previous.get(path)
                unchanged = old is not None and old.get("metadata") == f.metadata and old.get("state") != "missing"
                current[path] = {
                    "id": old.get("id") if unchanged else None,
                    "prior_id": None if unchanged else (old.get("id") if old else None),
                    "header_hash": old.get("header_hash") if unchanged else None,
                    "content_hash": old.get("content_hash") if unchanged else None,
                    "state": "unavailable",
                    "metadata": f.metadata,
                    "instance": f.instance,
                }
        for path, old in sorted(previous.items()):
            if path not in current and old.get("state") != "missing":
                current[path] = {**old, "state": "missing"}
        self.index = current

        # Only hydrated headers prove a duplicate. A placeholder can keep a local remembered id for
        # holding an action, but cannot create or publish the second side of a contest.
        by_id: dict[str, list[str]] = {}
        for path, row in current.items():
            if row["state"] == "present" and row.get("id"):
                by_id.setdefault(row["id"], []).append(path)
        emitted: list[dict[str, Any]] = []
        for record_id, paths in sorted(by_id.items()):
            if len(paths) < 2:
                continue
            evidence = [
                {"path": p, "id": record_id, "header_hash": current[p]["header_hash"],
                 "content_hash": current[p]["content_hash"]}
                for p in sorted(paths)
            ]
            conflict = self.conflicts.setdefault(record_id, {"evidence": {}, "active": True})
            conflict["active"] = True
            new = False
            for item in evidence:
                key = (item["path"], item["header_hash"], item["content_hash"])
                token = "|".join(str(x) for x in key)
                if token not in conflict["evidence"]:
                    conflict["evidence"][token] = item
                    new = True
            if new:
                event = {"kind": "contest", "source_id": record_id, "observed": evidence}
                emitted.append(event)
                self.events.append(event)
            self.attention_counts[record_id] = self.attention_counts.get(record_id, 0) + 1
            if self.attention_counts[record_id] >= self.attention_scans:
                self.attention.add(record_id)

        for record_id in list(self.pending_resolutions):
            self._try_resolution(record_id)
        after_bytes = {p: f.content_hash for p, f in self.files.items() if f.available}
        if after_bytes != before_bytes:
            self.scan_mutations += 1
        return emitted

    def _paths_for_id(self, record_id: str) -> set[str]:
        return {
            p for p, row in self.index.items()
            if row.get("id") == record_id and row.get("state") in ("present", "unavailable")
        }

    def _present_paths_for_id(self, record_id: str) -> set[str]:
        return {p for p, row in self.index.items() if row.get("id") == record_id and row.get("state") == "present"}

    def local_status(self, path: str) -> str:
        row = self.index.get(path)
        return row["state"] if row else "unknown"

    def resolve(self, record_id: str) -> tuple[str, str | None]:
        conflict = self.conflicts.get(record_id)
        if conflict and conflict.get("active"):
            if record_id in self.resolution_conflicts:
                return "held-resolution-conflict", None
            return ("held-resolving" if record_id in self.pending_resolutions else "held-contested", None)
        if record_id in self.resolution_conflicts:
            return "held-resolution-conflict", None
        if record_id in self.pending_resolutions:
            return "held-resolving", None
        if any(row["state"] == "unavailable" and record_id in (row.get("id"), row.get("prior_id"))
               for row in self.index.values()):
            return "pending-unavailable", None
        paths = self._present_paths_for_id(record_id)
        if len(paths) > 1:
            return "held-contested", None
        if len(paths) == 1:
            path = next(iter(paths))
            return "ok", path
        if record_id in self.deleted_ids:
            return "deleted", None
        if any(row["state"] == "unavailable" and row.get("id") is None for row in self.index.values()):
            return "pending-unavailable", None
        if any(row.get("id") == record_id and row["state"] == "missing" for row in self.index.values()):
            return "missing", None
        return "missing", None

    def receive_op(self, op: dict[str, Any]) -> None:
        kind = op["kind"]
        if kind == "contest":
            record_id = op["source_id"]
            conflict = self.conflicts.setdefault(record_id, {"evidence": {}, "active": True})
            conflict["active"] = True
            for item in op.get("observed", []):
                token = "|".join(str(x) for x in (item["path"], item["header_hash"], item["content_hash"]))
                conflict["evidence"].setdefault(token, item)
        elif kind == "resolve":
            resolution = op["resolution"]
            source_id = resolution["source_id"]
            resolution_id = resolution.get("resolution_id")
            pending = self.pending_resolutions.get(source_id)
            applied = self.resolutions.get(source_id)
            conflicts = self.resolution_conflicts.get(source_id)
            if conflicts is not None:
                conflicts.setdefault(resolution_id, resolution)
                return
            if pending and pending.get("resolution_id") == resolution_id:
                return
            if applied and applied.get("resolution_id") == resolution_id:
                return
            prior = pending or applied
            if prior and prior.get("resolution_id") != resolution_id:
                self.pending_resolutions.pop(source_id, None)
                self.resolution_conflicts[source_id] = {
                    prior["resolution_id"]: prior,
                    resolution_id: resolution,
                }
                self.conflicts.setdefault(source_id, {"evidence": {}, "active": True})["active"] = True
                return
            self.pending_resolutions[source_id] = resolution
            self._try_resolution(source_id)
        elif kind == "managed-admit":
            self.managed_profile = op["profile"]
            self.admitted_ids = set(op.get("ids", []))
        elif kind == "explicit-delete":
            ids = sorted(set(op["ids"]))
            if self.managed_profile is None or not ids or not set(ids) <= self.admitted_ids:
                return
            event = {"profile": self.managed_profile, "ids": ids, "uid": op["uid"]}
            if event not in self.tombstones:
                self.tombstones.append(event)
                self.deleted_ids.update(event["ids"])

    def save_reference(self, record_id: str, path_hint: str | None = None) -> dict[str, Any]:
        if path_hint is not None:
            file = self.files.get(path_hint)
            if file is None or not file.available or file.record_id != record_id:
                raise PreconditionFailed("reference path does not currently carry the requested id")
        self.reference_seq += 1
        ref = {
            "ref_id": f"{self.name}:ref:{self.reference_seq}",
            "id": record_id,
            "saved_path": path_hint,
            "held": False,
        }
        self.references.append(ref)
        return ref

    def reference_status(self, ref: dict[str, Any]) -> tuple[str, str | None]:
        if ref.get("held"):
            return "held-reference-repair", None
        return self.resolve(ref["id"])

    def repair_reference(self, ref: dict[str, Any], new_id: str, *, explicit: bool) -> dict[str, Any]:
        if not explicit or not ref.get("held") or not ref.get("saved_path"):
            raise PreconditionFailed("reference-specific repair needs an explicit decision and saved path evidence")
        path = ref["saved_path"]
        status, resolved_path = self.resolve(new_id)
        file = self.files.get(path)
        if status != "ok" or resolved_path != path or file is None or file.record_id != new_id:
            raise PreconditionFailed("repair target does not resolve to the saved path and id")
        old_id = ref["id"]
        ref["id"] = new_id
        ref["held"] = False
        repair = {
            "ref_id": ref["ref_id"],
            "path": path,
            "old_id": old_id,
            "new_id": new_id,
            "resolution_id": self.resolutions.get(old_id, {}).get("resolution_id"),
        }
        self.reference_repairs.append(repair)
        return repair

    def _try_resolution(self, source_id: str) -> bool:
        if source_id in self.resolution_conflicts:
            return False
        resolution = self.pending_resolutions.get(source_id)
        if not resolution:
            return False
        entries = resolution["entries"]
        keeper_path = resolution["keeper_path"]
        # The log is intent, never a Markdown write. Every named post-state must be observed exactly.
        for entry in entries:
            f = self.files.get(entry["path"])
            if f is None or not f.available or f.portable_state() != entry["after"]:
                return False
        if any(row["state"] == "unavailable" and source_id in (row.get("id"), row.get("prior_id"))
               for row in self.index.values()):
            return False
        if self._paths_for_id(source_id) != {keeper_path}:
            return False
        self.resolutions[source_id] = resolution
        self.pending_resolutions.pop(source_id, None)
        self.conflicts.pop(source_id, None)
        self.attention.discard(source_id)
        split_paths = {entry["path"] for entry in entries if entry["role"] == "split"}
        for ref in self.references:
            if ref["id"] == source_id and ref.get("saved_path") in split_paths:
                ref["held"] = True
        return True

    def add_repair_evidence(self, kind: str, path: str, detail: str) -> None:
        self.repair_evidence.append({"kind": kind, "path": path, "detail": detail})
        # Similarity and hidden-version reports suggest repair; they never bind an id.

    def admit_managed(self, profile: str, ids: list[str], *, explicit: bool) -> dict[str, Any]:
        if not explicit:
            raise ValueError("managed admission requires an explicit person decision")
        admitted = sorted(set(ids))
        if not admitted:
            raise ValueError("managed admission must name an explicit id set")
        self.person_seq += 1
        op = make_operation("person", self.person_seq, "managed-admit", profile=profile, ids=admitted)
        self.receive_op(op)
        return op

    def explicit_delete(self, ids: list[str], *, explicit: bool) -> dict[str, Any] | None:
        if not explicit or self.managed_profile is None:
            return None
        ids = sorted(set(ids))
        if not ids or not set(ids) <= self.admitted_ids:
            return None
        self.person_seq += 1
        op = make_operation("person", self.person_seq, "explicit-delete", ids=ids)
        self.receive_op(op)
        return op

    def snapshot_state(self) -> dict[str, Any]:
        return {
            "conflicts": self.conflicts,
            "pending_resolutions": self.pending_resolutions,
            "resolution_conflicts": self.resolution_conflicts,
            "resolutions": self.resolutions,
            "references": self.references,
            "reference_repairs": self.reference_repairs,
            "managed_profile": self.managed_profile,
            "admitted_ids": sorted(self.admitted_ids),
            "tombstones": self.tombstones,
            "deleted_ids": sorted(self.deleted_ids),
            "person_seq": self.person_seq,
            "reference_seq": self.reference_seq,
        }

    def restore_state(self, state: dict[str, Any]) -> None:
        self.conflicts = state["conflicts"]
        self.pending_resolutions = state["pending_resolutions"]
        self.resolution_conflicts = state["resolution_conflicts"]
        self.resolutions = state["resolutions"]
        self.references = state["references"]
        self.reference_repairs = state["reference_repairs"]
        self.managed_profile = state["managed_profile"]
        self.admitted_ids = set(state["admitted_ids"])
        self.tombstones = state["tombstones"]
        self.deleted_ids = set(state["deleted_ids"])
        self.person_seq = state["person_seq"]
        self.reference_seq = state["reference_seq"]


def encode_checkpoint(coverage: int, table: dict[str, Any], identity: IdentityPeer, effects: dict[str, int]) -> bytes:
    state = {
        "coverage": coverage,
        "table": table,
        "identity": identity.snapshot_state(),
        "effects": effects,
    }
    envelope = {"state": state, "checksum": digest(canonical(state))}
    return canonical(envelope)


class Replica:
    """Contiguous per-member replay model with checkpoint, torn, duplicate and late segments."""

    def __init__(self, identity: IdentityPeer):
        self.identity = identity
        self.cursor = 0
        self.table: dict[str, dict[str, Any]] = {}
        self.pending: dict[int, dict[str, Any]] = {}
        self.applied: set[str] = set()
        self.effects = {"row": 0, "resolve": 0, "contest": 0}
        self.duplicates = 0
        self.rejected = 0
        self.forks: set[int] = set()

    def load_checkpoint(self, checkpoint: bytes) -> None:
        envelope = json.loads(checkpoint)
        state = envelope["state"]
        if envelope["checksum"] != digest(canonical(state)):
            raise ValueError("bad checkpoint checksum")
        self.cursor = state["coverage"]
        self.table = state["table"]
        self.effects = state["effects"]
        self.identity.restore_state(state["identity"])

    def checkpoint(self) -> bytes:
        return encode_checkpoint(self.cursor, self.table, self.identity, self.effects)

    def receive_segment(self, segment: bytes) -> bool:
        try:
            envelope = json.loads(segment)
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.rejected += 1
            return False
        checksum = envelope.pop("checksum", None)
        if checksum != digest(canonical(envelope)):
            self.rejected += 1
            return False
        ops = envelope.get("ops", [])
        if not ops or any(not _valid_operation(o) for o in ops):
            self.rejected += 1
            return False
        seqs = [o["seq"] for o in ops]
        if min(seqs) != envelope.get("start") or max(seqs) != envelope.get("end"):
            self.rejected += 1
            return False
        for op in ops:
            seq = op["seq"]
            if seq <= self.cursor or op["uid"] in self.applied:
                self.duplicates += 1
                continue
            existing = self.pending.get(seq)
            if existing:
                if existing["uid"] == op["uid"]:
                    self.duplicates += 1
                else:
                    self.forks.add(seq)
                continue
            self.pending[seq] = op
        self._drain()
        return True

    def _drain(self) -> None:
        while self.cursor + 1 in self.pending and self.cursor + 1 not in self.forks:
            seq = self.cursor + 1
            op = self.pending.pop(seq)
            if op["uid"] in self.applied:
                self.duplicates += 1
            else:
                self._apply(op)
                self.applied.add(op["uid"])
            self.cursor = seq

    def _apply(self, op: dict[str, Any]) -> None:
        if op["kind"] == "row":
            row = self.table.setdefault(op["row"], {})
            row[op["field"]] = op["value"]
            self.effects["row"] += 1
        elif op["kind"] == "resolve":
            self.identity.receive_op(op)
            self.effects["resolve"] += 1
        elif op["kind"] == "contest":
            self.identity.receive_op(op)
            self.effects["contest"] += 1
        else:
            self.identity.receive_op(op)


def fixed_resolution_fixture() -> tuple[IdentityPeer, str, dict[str, FileValue], dict[str, FileValue], dict[str, Any]]:
    peer = IdentityPeer("source")
    source_id = "pk_conflicted_record"
    peer.files = {
        "Project.md": FileValue(source_id, "# Project\noriginal", "instance-A"),
        "Project copy.md": FileValue(source_id, "# Project\noriginal", "instance-B"),
    }
    peer.scan()
    before = dict(peer.files)
    after = dict(before)
    after["Project copy.md"], _receipt = checked_header_change(
        "Project copy.md", before["Project copy.md"], before["Project copy.md"], "pk_split_record"
    )
    resolution = make_resolution(source_id, before, after, "Project.md")
    return peer, source_id, before, after, resolution
