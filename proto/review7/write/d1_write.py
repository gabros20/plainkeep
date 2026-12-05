"""Small D1 checked-write policy model. All file and host behavior is modeled."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from pathlib import PurePosixPath
from typing import Callable, Optional


def byte_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def record_id(data: bytes) -> tuple[str, Optional[str]]:
    """Read one simple top-level id from a generated PKF fixture header."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return "unreadable", None
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        return "none", None
    try:
        end = lines.index("---", 1)
    except ValueError:
        return "unreadable", None
    values = []
    for line in lines[1:end]:
        if line.startswith("id:"):
            values.append(line[3:].strip())
    if len(values) > 1:
        return "unreadable", None
    if not values:
        return "none", None
    value = values[0]
    if not value or any(ch.isspace() for ch in value):
        return "unreadable", None
    return "one", value


def note(title: str, body: str = "", id: Optional[str] = None) -> bytes:
    fields = [f"title: {title}"]
    if id is not None:
        fields.append(f"id: {id}")
    return ("---\n" + "\n".join(fields) + "\n---\n" + body).encode("utf-8")


@dataclass(frozen=True)
class Target:
    kind: str
    id: Optional[str] = None
    path: Optional[str] = None
    one_operation: bool = False
    observed_id: Optional[str] = None

    @classmethod
    def file_id(cls, id: str, path_hint: Optional[str] = None) -> "Target":
        return cls("file-id", id=id, path=path_hint)

    @classmethod
    def file_path(cls, path: str, *, one_operation: bool, observed_id: Optional[str] = None) -> "Target":
        return cls("file-path", path=path, one_operation=one_operation, observed_id=observed_id)

    @classmethod
    def row_id(cls, id: str) -> "Target":
        return cls("row-id", id=id)

    def as_dict(self) -> dict:
        result = {"kind": self.kind}
        if self.id is not None:
            result["id"] = self.id
        if self.path is not None:
            result["path"] = self.path
        if self.kind == "file-path":
            result["scope"] = "one-operation" if self.one_operation else "unspecified"
        return result


@dataclass(frozen=True)
class Precondition:
    byte_sha256: Optional[str] = None
    file_instance: Optional[str] = None
    destination_free: bool = False

    def as_dict(self) -> dict:
        return {"byte_sha256": self.byte_sha256, "file_instance": self.file_instance,
                "destination_free": self.destination_free}


@dataclass(frozen=True)
class OwnerClaim:
    kind: str
    epoch: int

    def as_dict(self) -> dict:
        return {"kind": self.kind, "epoch": self.epoch}


@dataclass(frozen=True)
class ClosedReceipt:
    vault_id: str
    context_id: str
    lease_epoch: int
    session_generation: int
    evidence_id: str


@dataclass(frozen=True)
class Request:
    request_id: str
    target: Target
    operation: str
    payload: bytes
    precondition: Precondition
    owner: OwnerClaim
    semantic_revision: Optional[str] = None  # informational; never checked at commit
    required_id: bool = False
    closed_receipt: Optional[ClosedReceipt] = None

    @classmethod
    def replace(cls, store: "Store", request_id: str, target: Target, payload: bytes,
                *, semantic_revision: Optional[str] = None,
                closed_receipt: Optional[ClosedReceipt] = None) -> "Request":
        path, reason = store.resolve(target, "replace")
        if reason or path is None:
            raise ValueError(f"cannot snapshot target: {reason}")
        file = store.files[path]
        if target.kind == "file-path" and target.observed_id is None:
            state, observed_id = record_id(file.data)
            if state == "one":
                target = Target.file_path(target.path or path, one_operation=target.one_operation,
                                          observed_id=observed_id)
        return cls(request_id, target, "replace", payload,
                   Precondition(byte_sha256(file.data), file.instance if store.instance_observable else None),
                   store.owner_claim(), semantic_revision, closed_receipt=closed_receipt)

    @classmethod
    def create(cls, store: "Store", request_id: str, path: str, payload: bytes,
               *, required_id: bool = False, closed_receipt: Optional[ClosedReceipt] = None) -> "Request":
        target = Target.file_path(path, one_operation=True)
        return cls(request_id, target, "create", payload, Precondition(destination_free=True),
                   store.owner_claim(), required_id=required_id, closed_receipt=closed_receipt)

    def digest(self) -> str:
        parts = (self.request_id, str(self.target.as_dict()), self.operation,
                 self.precondition.byte_sha256 or "", self.precondition.file_instance or "",
                 self.owner.kind, str(self.owner.epoch), byte_sha256(self.payload),
                 str(self.required_id))
        return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


@dataclass
class File:
    path: str
    data: bytes
    instance: str


@dataclass
class View:
    path: str
    buffer: bytes
    responds: bool = True


@dataclass
class Lease:
    context_id: str
    epoch: int
    owner_kind: str
    valid: bool = True


class Store:
    def __init__(self, *, vault_id: str = "vault-1", context_id: str = "context-1",
                 instance_observable: bool = True, closed_evidence_capable: bool = True):
        self.vault_id = vault_id
        self.context_id = context_id
        self.instance_observable = instance_observable
        self.closed_evidence_capable = closed_evidence_capable
        self.files: dict[str, File] = {}
        self.rows: set[str] = set()
        self.held_ids: set[str] = set()
        self.views: dict[str, dict[str, View]] = {}
        self.audit: list[dict] = []
        self.commit_writes: list[dict] = []
        self.next_instance = 1
        self.next_evidence = 1
        self.index_fresh = True
        self.lease = Lease(context_id, 1, "bridge")
        self.bridge_state = "active"
        self.editor_open = True
        self.session_generation = 1
        self.current_closed_receipt: Optional[ClosedReceipt] = None

    def _new_instance(self) -> str:
        token = f"instance-{self.next_instance}"
        self.next_instance += 1
        return token

    def add_file(self, path: str, data: bytes, *, instance: Optional[str] = None) -> File:
        if path in self.files:
            raise ValueError(f"file exists: {path}")
        file = File(path, data, instance or self._new_instance())
        self.files[path] = file
        return file

    def id_paths(self, id: str) -> list[str]:
        return sorted(path for path, file in self.files.items()
                      if record_id(file.data) == ("one", id))

    def resolve(self, target: Target, operation: str) -> tuple[Optional[str], Optional[str]]:
        if target.kind == "row-id":
            return None, "row-target-requires-shared-commit-coordinator"
        if target.kind == "file-id":
            if self.index_fresh is False:
                return None, "target-index-not-fresh"
            if target.id in self.held_ids:
                return None, "id-held"
            paths = self.id_paths(target.id or "")
            if len(paths) > 1:
                return None, "id-contested"
            if any(record_id(file.data)[0] == "unreadable" for file in self.files.values()):
                return None, "target-header-unreadable"
            if not paths:
                return None, "target-id-missing"
            return paths[0], None
        if target.kind != "file-path" or not target.path:
            return None, "target-invalid"
        if operation != "create" and not target.one_operation:
            return None, "path-target-not-one-operation"
        if operation == "create":
            return target.path, None
        file = self.files.get(target.path)
        if file is None:
            return None, "target-path-missing"
        state, current_id = record_id(file.data)
        if state == "unreadable":
            return None, "target-header-unreadable"
        if current_id is not None and current_id in self.held_ids:
            return None, "id-held"
        if current_id is not None and len(self.id_paths(current_id)) > 1:
            return None, "id-contested"
        if target.observed_id is not None and record_id(file.data) != ("one", target.observed_id):
            return None, "target-id-changed"
        return target.path, None

    def owner_claim(self) -> OwnerClaim:
        return OwnerClaim(self.lease.owner_kind, self.lease.epoch)

    def _write(self, path: str, data: bytes, *, actor: str, cause: str,
               request_id: Optional[str] = None, replace_instance: bool = False) -> None:
        file = self.files[path]
        file.data = data
        if replace_instance:
            file.instance = self._new_instance()
        event = {"actor": actor, "cause": cause, "path": path, "request_id": request_id,
                 "byte_sha256": byte_sha256(data), "file_instance": file.instance}
        self.audit.append(event)
        if cause == "checked-commit":
            self.commit_writes.append(event)

    def external_replace(self, path: str, data: bytes) -> None:
        self._write(path, data, actor="external", cause="external-replacement", replace_instance=True)

    def move_file(self, source: str, dest: str, *, actor: str, cause: str) -> None:
        if source not in self.files or dest in self.files or dest in self.rows:
            raise ValueError("move source missing or destination occupied")
        old = self.files.pop(source)
        old.path = dest
        self.files[dest] = old
        self.audit.append({"actor": actor, "cause": cause, "source": source, "path": dest,
                           "id": record_id(old.data)[1], "file_instance": old.instance})

    def add_view(self, host: str, path: str, *, buffer: Optional[bytes] = None, responds: bool = True) -> None:
        if path not in self.files:
            raise ValueError(path)
        self.views.setdefault(host, {})[path] = View(path, self.files[path].data if buffer is None else buffer, responds)

    def save_views(self, path: str) -> bool:
        for host, host_views in self.views.items():
            view = host_views.get(path)
            if view is None:
                continue
            if not view.responds:
                self.audit.append({"actor": "bridge", "cause": "view-host-silent", "host": host, "path": path})
                return False
            if self.files[path].data != view.buffer:
                self._write(path, view.buffer, actor="bridge", cause="save-open-view")
        return True

    def change_lease(self, owner_kind: str, *, bridge_state: Optional[str] = None,
                     editor_open: Optional[bool] = None) -> None:
        self.lease.epoch += 1
        self.lease.owner_kind = owner_kind
        self.bridge_state = bridge_state or ("active" if owner_kind == "bridge" else "unknown")
        if editor_open is not None:
            self.editor_open = editor_open

    def set_bridge_state(self, state: str) -> None:
        self.bridge_state = state

    def issue_closed_receipt(self) -> Optional[ClosedReceipt]:
        if not self.closed_evidence_capable or self.editor_open or self.lease.owner_kind != "engine":
            return None
        receipt = ClosedReceipt(self.vault_id, self.context_id, self.lease.epoch,
                                self.session_generation, f"closed-{self.next_evidence}")
        self.next_evidence += 1
        self.current_closed_receipt = receipt
        self.bridge_state = "closed"
        return receipt

    def close_and_transfer(self) -> ClosedReceipt:
        self.editor_open = False
        self.change_lease("engine", bridge_state="closed", editor_open=False)
        receipt = self.issue_closed_receipt()
        if receipt is None:
            raise RuntimeError("host adapter cannot provide closed-vault evidence")
        return receipt

    def reopen_bridge(self) -> None:
        self.session_generation += 1
        self.editor_open = True
        self.current_closed_receipt = None
        self.change_lease("bridge", bridge_state="active", editor_open=True)

    def native_rename(self, source: str, dest: str, target_id: str) -> list[str]:
        if (not self.lease.valid or self.lease.owner_kind != "bridge" or
                self.bridge_state != "active" or not self.editor_open):
            raise RuntimeError("native rename requires active bridge ownership")
        paths = self.id_paths(target_id)
        if len(paths) != 1 or paths[0] != source:
            raise RuntimeError("rename id is missing or contested")
        old_label = PurePosixPath(source).stem
        new_label = PurePosixPath(dest).stem
        self.move_file(source, dest, actor="bridge", cause="native-rename")
        rewritten = []
        old_link = f"[[{old_label}]]".encode("utf-8")
        new_link = f"[[{new_label}]]".encode("utf-8")
        for path, file in list(self.files.items()):
            if path == dest or old_link not in file.data:
                continue
            self._write(path, file.data.replace(old_link, new_link), actor="bridge",
                        cause="native-rename-inbound-link-rewrite")
            rewritten.append(path)
        return rewritten


class CheckedWriter:
    def __init__(self, store: Store):
        self.store = store
        self.completed: dict[str, tuple[str, dict]] = {}

    def _receipt(self, request: Request, status: str, reason: Optional[str], *, route: Optional[str] = None,
                 path: Optional[str] = None, replayed: bool = False,
                 committed_hash: Optional[str] = None) -> dict:
        observed = None
        if path in self.store.files:
            file = self.store.files[path]
            observed = {"path": path, "id": record_id(file.data)[1],
                        "byte_sha256": byte_sha256(file.data), "file_instance": file.instance}
        return {"status": status, "request_id": request.request_id,
                "owner": request.owner.as_dict(), "target": request.target.as_dict(),
                "precondition": request.precondition.as_dict(), "observed": observed,
                "committed_byte_sha256": committed_hash,
                "store": "file" if status == "applied" else None,
                "reason": reason, "replayed": replayed}

    def _authorize(self, request: Request) -> tuple[Optional[str], Optional[str]]:
        lease = self.store.lease
        if not lease.valid or lease.context_id != self.store.context_id:
            return None, "writer-lease-unavailable"
        if request.owner.epoch != lease.epoch or request.owner.kind != lease.owner_kind:
            return None, "owner-or-lease-changed"
        if lease.owner_kind == "bridge":
            if self.store.bridge_state != "active" or not self.store.editor_open:
                return None, "bridge-owner-unverified"
            return "bridge", None
        if lease.owner_kind == "engine":
            receipt = request.closed_receipt
            if (self.store.bridge_state != "closed" or self.store.editor_open or receipt is None or
                    receipt != self.store.current_closed_receipt or receipt.vault_id != self.store.vault_id or
                    receipt.context_id != self.store.context_id or receipt.lease_epoch != lease.epoch or
                    receipt.session_generation != self.store.session_generation):
                return None, "closed-host-evidence-unverified"
            return "engine", None
        return None, "owner-unknown"

    def _proposal_or_refusal(self, request: Request, reason: str, *, path: Optional[str] = None,
                             uncertain: bool = False) -> dict:
        return self._receipt(request, "proposal" if uncertain else "refused", reason,
                             path=path)

    def commit(self, request: Request, *, before_publish: Optional[Callable[[Store], None]] = None) -> dict:
        digest = request.digest()
        prior = self.completed.get(request.request_id)
        if prior:
            if prior[0] != digest:
                return self._receipt(request, "refused", "idempotency-key-reused")
            receipt = dict(prior[1])
            receipt["replayed"] = True
            return receipt

        route, reason = self._authorize(request)
        if route is None:
            return self._proposal_or_refusal(request, reason or "owner-unknown", uncertain=True)
        path, reason = self.store.resolve(request.target, request.operation)
        if reason:
            uncertain = reason in ("id-contested", "target-index-not-fresh",
                                   "id-held", "target-header-unreadable",
                                   "row-target-requires-shared-commit-coordinator")
            return self._proposal_or_refusal(request, reason, path=path, uncertain=uncertain)

        if route == "bridge" and request.operation == "replace":
            if not self.store.save_views(path):
                return self._proposal_or_refusal(request, "view-host-unresponsive", path=path, uncertain=True)

        if before_publish is not None:
            before_publish(self.store)

        # This second owner check models the lease/host check at the actual publish boundary.
        final_route, reason = self._authorize(request)
        if final_route is None or final_route != route:
            return self._proposal_or_refusal(request, reason or "owner-changed-before-publish",
                                             path=path, uncertain=True)
        path, reason = self.store.resolve(request.target, request.operation)
        if reason:
            uncertain = reason in ("id-contested", "target-index-not-fresh",
                                   "id-held", "target-header-unreadable",
                                   "row-target-requires-shared-commit-coordinator")
            return self._proposal_or_refusal(request, reason, path=path, uncertain=uncertain)

        if request.operation == "create":
            if request.target.kind != "file-path" or not request.target.one_operation:
                return self._receipt(request, "refused", "create-needs-one-operation-path")
            if not request.precondition.destination_free:
                return self._receipt(request, "refused", "create-needs-free-destination-precondition")
            if path in self.store.files or path in self.store.rows:
                return self._receipt(request, "refused", "destination-occupied", path=path)
            state, new_id = record_id(request.payload)
            if state == "unreadable":
                return self._receipt(request, "refused", "initial-payload-header-unreadable", path=path)
            if request.required_id and state != "one":
                return self._receipt(request, "refused", "id-required-in-initial-payload", path=path)
            if state == "one" and self.store.id_paths(new_id):
                return self._receipt(request, "refused", "id-already-present", path=path)
            self.store.add_file(path, request.payload)
            event = {"actor": route, "cause": "checked-commit", "path": path,
                     "request_id": request.request_id, "byte_sha256": byte_sha256(request.payload),
                     "file_instance": self.store.files[path].instance}
            self.store.audit.append(event)
            self.store.commit_writes.append(event)
            receipt = self._receipt(request, "applied", None, route=route, path=path,
                                    committed_hash=byte_sha256(request.payload))
            self.completed[request.request_id] = (digest, receipt)
            return receipt

        if request.operation != "replace":
            return self._receipt(request, "refused", "operation-unsupported", path=path)
        file = self.store.files[path]
        state, current_id = record_id(file.data)
        if state == "unreadable":
            return self._proposal_or_refusal(request, "target-header-unreadable", path=path, uncertain=True)
        if request.target.kind == "file-id" and (state != "one" or current_id != request.target.id):
            return self._receipt(request, "refused", "target-id-changed", path=path)
        if request.target.kind == "file-path" and request.target.observed_id is not None:
            if state != "one" or current_id != request.target.observed_id:
                return self._receipt(request, "refused", "target-id-changed", path=path)
        if (request.target.kind == "file-path" and request.target.observed_id is None and
                request.precondition.file_instance is None):
            return self._proposal_or_refusal(request, "path-instance-unobservable", path=path, uncertain=True)
        if request.precondition.byte_sha256 != byte_sha256(file.data):
            return self._receipt(request, "refused", "byte-precondition-mismatch", path=path)
        if (request.precondition.file_instance is not None and
                request.precondition.file_instance != file.instance):
            return self._receipt(request, "refused", "file-instance-mismatch", path=path)
        payload_state, payload_id = record_id(request.payload)
        if state == "one" and (payload_state != "one" or payload_id != current_id):
            return self._receipt(request, "refused", "payload-changes-id", path=path)
        if payload_state == "unreadable":
            return self._receipt(request, "refused", "payload-header-unreadable", path=path)
        self.store._write(path, request.payload, actor=route, cause="checked-commit",
                          request_id=request.request_id)
        receipt = self._receipt(request, "applied", None, route=route, path=path,
                                committed_hash=byte_sha256(request.payload))
        self.completed[request.request_id] = (digest, receipt)
        return receipt
