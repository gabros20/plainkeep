#!/usr/bin/env python3
"""Owner-run, single-Mac iCloud Drive acceptance harness for carrier12.

This script is deliberately fail-closed. It only addresses the new
pk-icloud-test-20261129 folder and its own local evidence directory. Run it on
the owner's Mac with the installed PyObjC Foundation. It never reads the
Obsidian container or an existing vault.

Run all single-Mac steps:
    PYTHONDONTWRITEBYTECODE=1 python3 -B proto/review7/carrier/icloud/run_icloud12.py --step all

Individual resumable steps are listed in --help. A successful step's evidence
is immutable; use --attempt N for a failed step retry. Do not run this harness
from an agent sandbox.
"""
from __future__ import annotations

import argparse
import copy
import ctypes
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import traceback
import uuid
from dataclasses import dataclass
from typing import Any, Callable

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).resolve()
ICLOUD_CODE = SCRIPT.parent
CARRIER_DIR = ICLOUD_CODE.parent
REPO = SCRIPT.parents[4]
COMMON_PATH = REPO / "proto/real/icloud/common.py"
TEST_ROOT = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs/pk-icloud-test-20261129"
VAULT = TEST_ROOT / "vault"
REMOVED = TEST_ROOT / "_removed"
EVIDENCE = ICLOUD_CODE / "evidence"
HARNESS_ID = "plainkeep-icloud12-single-mac-v1"
MARKER_NAME = ".plainkeep-icloud12-owner.json"
STATE_PREFIX = ".plainkeep-icloud12-state-"
SF_DATALESS = 0x40000000
IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES = 3
IOPOL_SCOPE_PROCESS = 0
IOPOL_OFF = 1
UPLOAD_TIMEOUT_S = 180
EVICT_TIMEOUT_S = 45
DOWNLOAD_TIMEOUT_S = 180
SCANNER_TIMEOUT_S = 45
FIXTURE_PATHS = ["Record.md", "Record copy.md", "References.md"]
TABLE_MEMBER = "icloud12-device"
SOURCE_ID_A = "pk_icloud12_placeholder_a"
SOURCE_ID_B = "pk_icloud12_duplicate_b"
REPLACEMENT_ID = "pk_icloud12_replacement_c"
SPLIT_ID = "pk_icloud12_split_d"
REUSED_ID = "pk_icloud12_reused_e"


class HarnessError(RuntimeError):
    pass


def now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise HarnessError(message)


def path_inside_test(path: Path) -> Path:
    """Resolve a path without accepting a prefix sibling or a symlink escape."""
    candidate = Path(os.path.abspath(path))
    root = Path(os.path.abspath(TEST_ROOT))
    if candidate != root and root not in candidate.parents:
        raise HarnessError(f"refusing path outside dedicated test folder: {candidate}")
    probe = candidate
    while probe != root and not probe.exists():
        probe = probe.parent
    if probe.exists():
        resolved_probe = probe.resolve()
        if resolved_probe != root.resolve() and root.resolve() not in resolved_probe.parents:
            raise HarnessError(f"refusing symlink escape under test folder: {candidate}")
    return candidate


def load_common():
    """Import the shared helper read-only, then override its test root."""
    spec = importlib.util.spec_from_file_location("icloud12_common", COMMON_PATH)
    if spec is None or spec.loader is None:
        raise HarnessError(f"cannot load shared iCloud helper at {COMMON_PATH}")
    common = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(common)
    common.TEST = TEST_ROOT
    return common


def prepare_test_root() -> dict[str, Any]:
    """Create only the exact new test folder, or validate our own marker."""
    marker = TEST_ROOT / MARKER_NAME
    created = False
    if not TEST_ROOT.exists():
        try:
            TEST_ROOT.mkdir()
            created = True
        except FileExistsError:
            created = False
    if created:
        marker_obj = {
            "harness_id": HARNESS_ID,
            "schema": "plainkeep-icloud12-owner/1",
            "test_root": str(TEST_ROOT),
            "created_utc": now_utc(),
            "run_id": str(uuid.uuid4()),
        }
        write_json_exclusive(marker, marker_obj)
        return marker_obj
    if not TEST_ROOT.is_dir():
        raise HarnessError(f"test path exists but is not a directory: {TEST_ROOT}")
    if not marker.is_file():
        raise HarnessError(
            f"refusing to start: {TEST_ROOT} already exists without this harness's ownership marker"
        )
    try:
        marker_obj = json.loads(marker.read_text(encoding="utf-8"))
    except Exception as exc:
        raise HarnessError(f"refusing to start: owner marker is unreadable: {exc}") from exc
    if (
        marker_obj.get("harness_id") != HARNESS_ID
        or marker_obj.get("schema") != "plainkeep-icloud12-owner/1"
        or marker_obj.get("test_root") != str(TEST_ROOT)
        or not marker_obj.get("run_id")
    ):
        raise HarnessError("refusing to start: test folder marker is not owned by this harness")
    return marker_obj


def write_json_exclusive(path: Path, obj: Any) -> None:
    path_inside_test(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8") + b"\n"
    with path.open("xb") as f:
        f.write(encoded)
        f.flush()
        os.fsync(f.fileno())


def write_bytes_exclusive(path: Path, data: bytes) -> None:
    path_inside_test(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def load_carrier():
    sys.path.insert(0, str(CARRIER_DIR))
    import carrier12  # noqa: PLC0415 - repository-local D6 model

    return carrier12


def read_state(marker: dict[str, Any]) -> dict[str, Any]:
    states = sorted(TEST_ROOT.glob(f"{STATE_PREFIX}*.json"))
    if not states:
        return {"schema": "icloud12-state/1", "run_id": marker["run_id"], "revision": 0}
    latest = states[-1]
    try:
        state = json.loads(latest.read_text(encoding="utf-8"))
    except Exception as exc:
        raise HarnessError(f"refusing to resume from unreadable state {latest.name}: {exc}") from exc
    if state.get("schema") != "icloud12-state/1" or state.get("run_id") != marker["run_id"]:
        raise HarnessError(f"refusing to resume from foreign state {latest.name}")
    return state


def save_state(state: dict[str, Any]) -> None:
    next_state = dict(state)
    next_state["revision"] = int(state.get("revision", 0)) + 1
    name = f"{STATE_PREFIX}{next_state['revision']:04d}.json"
    write_json_exclusive(TEST_ROOT / name, next_state)
    state.clear()
    state.update(next_state)


def prior_success(step: str) -> dict[str, Any] | None:
    if not EVIDENCE.exists():
        return None
    candidates = sorted(EVIDENCE.glob(f"{step}-attempt-*.json"))
    for path in reversed(candidates):
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise HarnessError(f"refusing to overwrite or skip malformed prior evidence {path}: {exc}") from exc
        if obj.get("status") == "passed":
            return obj
    return None


def write_evidence(step: str, attempt: int, obj: dict[str, Any]) -> Path:
    path = EVIDENCE / f"{step}-attempt-{attempt:02d}.json"
    if path.exists():
        raise HarnessError(f"refusing to overwrite earlier evidence: {path}")
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8") + b"\n"
    with path.open("xb") as f:
        f.write(encoded)
        f.flush()
        os.fsync(f.fileno())
    return path


def run_step(
    step: str,
    attempt: int,
    common: Any,
    carrier: Any,
    marker: dict[str, Any],
    state: dict[str, Any],
    fn: Callable[[Any, Any, dict[str, Any], dict[str, Any]], dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    completed = prior_success(step)
    if completed is not None:
        state.clear()
        state.update(completed.get("state_after", state))
        print(f"SKIP {step}: evidence already passed at {completed['evidence_path']}")
        return state, completed
    evidence_path = EVIDENCE / f"{step}-attempt-{attempt:02d}.json"
    if evidence_path.exists():
        raise HarnessError(f"refusing to overwrite earlier evidence: {evidence_path}; choose a new --attempt")

    started = time.monotonic()
    result: dict[str, Any] = {
        "schema": "icloud12-step-evidence/1",
        "step": step,
        "attempt": attempt,
        "run_id": marker["run_id"],
        "started_utc": now_utc(),
        "test_root": str(TEST_ROOT),
        "status": "started",
    }
    try:
        state["_active_attempt"] = attempt
        payload = fn(common, carrier, marker, state)
        result.update(payload)
        state.setdefault("completed_steps", {})[step] = attempt
        result["status"] = "passed"
    except Exception as exc:
        result.update({"status": "failed", "error": repr(exc), "traceback": traceback.format_exc()})
    finally:
        state.pop("_active_attempt", None)
    result["finished_utc"] = now_utc()
    result["elapsed_ms"] = round((time.monotonic() - started) * 1000, 1)
    result["state_after"] = state
    result["evidence_path"] = str(evidence_path)
    write_evidence(step, attempt, result)
    save_state(state)
    print(f"{result['status'].upper()} {step}: {result['evidence_path']}")
    if result["status"] != "passed":
        raise HarnessError(f"step {step} failed; evidence preserved at {evidence_path}: {result.get('error')}")
    return state, result


def common_guard(common: Any, path: Path) -> Path:
    path = path_inside_test(path)
    guarded = common.guard(path)
    # common.guard uses a string prefix; apply this harness's boundary check too.
    path_inside_test(Path(guarded))
    return Path(guarded)


def lstat_signature(common: Any, path: Path) -> dict[str, Any] | None:
    path = common_guard(common, path)
    try:
        st = common.st(path)
    except FileNotFoundError:
        return None
    return {
        "dev": st["dev"],
        "ino": st["ino"],
        "size": st["size"],
        "blocks": st["blocks"],
        "mtime_ns": st["mtime_ns"],
        "ctime_ns": st["ctime_ns"],
        "flags": st["flags"],
        "dataless": st["dataless"],
        "nlink": st["nlink"],
    }


def file_sha_if_hydrated(common: Any, path: Path) -> tuple[str | None, bool]:
    path = common_guard(common, path)
    sig = lstat_signature(common, path)
    if sig is None or sig["dataless"]:
        return None, False
    return sha256(path.read_bytes()), True


def resource_keys(common: Any, path: Path) -> dict[str, Any]:
    return common.ubiq(common_guard(common, path))


def observe_paths(
    common: Any,
    base: Path,
    rel_paths: list[str],
    known_hashes: dict[str, str] | None = None,
    read_hydrated: bool = True,
) -> dict[str, Any]:
    known_hashes = known_hashes or {}
    entries: dict[str, Any] = {}
    for rel in rel_paths:
        p = common_guard(common, base / rel)
        sig = lstat_signature(common, p)
        if sig is None:
            entries[rel] = {
                "state": "missing",
                "lstat": None,
                "NSURL_resource_keys": None,
                "sha256_full_bytes": known_hashes.get(rel),
                "sha256_observed_now": False,
                "sha256_source": "last-hydrated-observation" if rel in known_hashes else None,
            }
            continue
        resources = resource_keys(common, p)
        digest_value = None
        observed = False
        if not sig["dataless"] and read_hydrated:
            digest_value, observed = file_sha_if_hydrated(common, p)
        entries[rel] = {
            "state": "unavailable" if sig["dataless"] else "present",
            "lstat": sig,
            "NSURL_resource_keys": resources,
            "sha256_full_bytes": digest_value or known_hashes.get(rel),
            "sha256_observed_now": observed,
            "sha256_source": "current-full-read" if observed else ("last-hydrated-observation" if rel in known_hashes else None),
        }
    return entries


def metadata_token(resources: dict[str, Any], instance: str) -> str:
    stable = {k: resources.get(k) for k in ("file_res_id", "file_id", "ubiq")}
    if not any(value is not None for value in stable.values()):
        stable = {"instance": instance}
    return sha256(canonical(stable))


@dataclass
class DiskFile:
    """carrier12-compatible view whose content_hash is the real full-byte SHA-256."""

    record_id: str | None
    instance: str
    full_sha256: str | None
    header_sha256: str | None
    metadata: str
    available: bool = True
    body: str = ""
    other_header: str = ""

    @property
    def content_hash(self) -> str:
        return self.full_sha256 or ""

    @property
    def header_hash(self) -> str:
        return self.header_sha256 or ""

    def portable_state(self) -> dict[str, str | None]:
        return {"id": self.record_id, "header_hash": self.header_hash, "content_hash": self.content_hash}


def parse_frontmatter(raw: bytes) -> tuple[bytes, str | None, str]:
    match = re.match(rb"\A---\r?\n.*?\r?\n---(?:\r?\n|\Z)", raw, re.DOTALL)
    if match:
        header = raw[: match.end()]
        rest = raw[match.end() :]
    else:
        header = b""
        rest = raw
    ident = None
    if header:
        ids = re.findall(rb"(?m)^\s*id:[ \t]*([A-Za-z0-9_-]+)[ \t]*(?:\r?$)", header)
        if len(ids) > 1:
            raise HarnessError("synthetic note has duplicate id keys")
        if ids:
            ident = ids[0].decode("ascii")
    return header, ident, rest.decode("utf-8", "strict")


def diskfile_from_scan(common: Any, base: Path, rel: str, scan: dict[str, Any]) -> DiskFile:
    sig = scan.get("lstat")
    if not sig:
        raise HarnessError(f"cannot make a DiskFile for missing path {rel}")
    inst = f"{sig['dev']}:{sig['ino']}"
    resources = resource_keys(common, common_guard(common, base / rel))
    if scan["state"] == "unavailable":
        return DiskFile(None, inst, None, None, metadata_token(resources, inst), available=False)
    return DiskFile(
        record_id=scan.get("id"),
        instance=inst,
        full_sha256=scan.get("sha256_full_bytes"),
        header_sha256=scan.get("header_sha256"),
        metadata=metadata_token(resources, inst),
        available=True,
        body=scan.get("body", ""),
    )


def scan_child(vault_arg: str, rel_paths: list[str]) -> int:
    """Real-disk read-only scanner. Dataless files get lstat only, under I/O policy OFF."""
    libc = ctypes.CDLL(None, use_errno=True)
    try:
        policy = libc.setiopolicy_np
    except AttributeError:
        print(json.dumps({"error": "setiopolicy_np-unavailable"}))
        return 3
    policy.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int]
    policy.restype = ctypes.c_int
    rc = policy(IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES, IOPOL_SCOPE_PROCESS, IOPOL_OFF)
    if rc != 0:
        print(json.dumps({"error": "setiopolicy_np-failed", "errno": ctypes.get_errno()}))
        return 3

    base = Path(vault_arg)
    rows: dict[str, Any] = {}
    opened = 0
    read_bytes = 0
    transitions: list[str] = []
    errors: list[dict[str, Any]] = []
    for rel in rel_paths:
        path = base / rel
        try:
            before = os.lstat(path)
        except FileNotFoundError:
            rows[rel] = {"state": "missing", "lstat": None}
            continue
        except OSError as exc:
            errors.append({"path": rel, "where": "lstat-before", "errno": exc.errno, "error": str(exc)})
            continue
        before_dataless = bool(getattr(before, "st_flags", 0) & SF_DATALESS)
        row: dict[str, Any] = {
            "lstat": {
                "dev": before.st_dev,
                "ino": before.st_ino,
                "size": before.st_size,
                "blocks": before.st_blocks,
                "mtime_ns": before.st_mtime_ns,
                "ctime_ns": before.st_ctime_ns,
                "flags": hex(getattr(before, "st_flags", 0)),
                "dataless": before_dataless,
                "nlink": before.st_nlink,
            },
            "open_attempted": False,
            "bytes_read": 0,
        }
        if before_dataless:
            row["state"] = "unavailable"
        else:
            try:
                row["open_attempted"] = True
                with open(path, "rb") as f:
                    raw = f.read()
                opened += 1
                read_bytes += len(raw)
                header, ident, body = parse_frontmatter(raw)
                row.update(
                    {
                        "state": "present",
                        "bytes_read": len(raw),
                        "sha256_full_bytes": sha256(raw),
                        "header_sha256": sha256(header),
                        "id": ident,
                        "body": body,
                    }
                )
            except OSError as exc:
                errors.append({"path": rel, "where": "open-read", "errno": exc.errno, "error": str(exc)})
                row["state"] = "scan-error"
        try:
            after = os.lstat(path)
            after_dataless = bool(getattr(after, "st_flags", 0) & SF_DATALESS)
            row["dataless_after"] = after_dataless
            if before_dataless and not after_dataless:
                transitions.append(rel)
        except OSError as exc:
            row["dataless_after"] = None
            errors.append({"path": rel, "where": "lstat-after", "errno": exc.errno, "error": str(exc)})
        rows[rel] = row

    output = {
        "scanner": "icloud12-real-disk-scanner/1",
        "materialization_policy": "IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES=OFF",
        "lstat_only_for_dataless": True,
        "open_count": opened,
        "bytes_read": read_bytes,
        "materialized_paths": transitions,
        "rows": rows,
        "errors": errors,
    }
    print(json.dumps(output, sort_keys=True))
    return 0 if not errors else 2


def scan_disk(vault: Path, rel_paths: list[str]) -> dict[str, Any]:
    result = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), "scan-child", str(vault), *rel_paths],
        capture_output=True,
        text=True,
        timeout=SCANNER_TIMEOUT_S,
        check=False,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )
    if result.returncode != 0:
        raise HarnessError(f"scanner child failed rc={result.returncode}: {result.stdout} {result.stderr}")
    try:
        output = json.loads(result.stdout.strip().splitlines()[-1])
    except Exception as exc:
        raise HarnessError(f"scanner returned invalid JSON: {result.stdout!r} {result.stderr!r}") from exc
    if output.get("errors"):
        raise HarnessError(f"scanner errors: {output['errors']}")
    return output


def diskfiles_from_scan(common: Any, base: Path, scan: dict[str, Any]) -> dict[str, DiskFile]:
    files: dict[str, DiskFile] = {}
    for rel, row in scan["rows"].items():
        if row["state"] == "missing":
            continue
        files[rel] = diskfile_from_scan(common, base, rel, row)
    return files


def new_peer(carrier: Any, state: dict[str, Any], name: str = "icloud12"):
    peer = carrier.IdentityPeer(name)
    if state.get("identity_snapshot"):
        peer.restore_state(copy.deepcopy(state["identity_snapshot"]))
    peer.index = copy.deepcopy(state.get("model_index", {}))
    peer.scan_mutations = 0
    return peer


def peer_reference(peer: Any, ref: dict[str, Any]) -> dict[str, Any]:
    return next((item for item in peer.references if item.get("ref_id") == ref.get("ref_id")), ref)


def peer_statuses(peer: Any, record_id: str, refs: dict[str, Any] | None = None) -> dict[str, Any]:
    out = {"id": record_id, "resolve": list(peer.resolve(record_id))}
    if refs:
        statuses = {}
        for label, ref in refs.items():
            owned = peer_reference(peer, ref)
            statuses[label] = {"ref_id": owned["ref_id"], "held_flag": owned.get("held"),
                               "status": list(peer.reference_status(owned))}
        out["references"] = statuses
    return out


def wait_uploaded(common: Any, path: Path, timeout: float = UPLOAD_TIMEOUT_S) -> dict[str, Any]:
    path = common_guard(common, path)
    started = time.monotonic()
    started_utc = now_utc()
    elapsed, resource = common.wait_uploaded(path, timeout=timeout, poll=0.5)
    result = {
        "path": str(path),
        "started_utc": started_utc,
        "elapsed_s": round(time.monotonic() - started, 3),
        "helper_elapsed_s": elapsed,
        "timeout_s": timeout,
        "NSURL_resource_keys": resource,
        "passed": elapsed is not None and resource.get("uploaded") is True and not resource.get("uploading"),
    }
    if not result["passed"]:
        raise HarnessError(f"IsUploaded timeout for {path}: {result}")
    return result


def wait_dataless(common: Any, path: Path, expected: bool, timeout: float) -> dict[str, Any]:
    path = common_guard(common, path)
    started = time.monotonic()
    started_utc = now_utc()
    last = None
    while time.monotonic() - started < timeout:
        try:
            last = common.st(path)
        except FileNotFoundError:
            last = None
        if last is not None and last["dataless"] is expected:
            return {
                "path": str(path),
                "expected_dataless": expected,
                "started_utc": started_utc,
                "elapsed_s": round(time.monotonic() - started, 3),
                "timeout_s": timeout,
                "lstat": last,
                "NSURL_resource_keys": resource_keys(common, path),
            }
        time.sleep(0.25)
    raise HarnessError(f"dataless-state wait timed out for {path}; expected={expected}; last={last}")


def wait_downloaded(common: Any, path: Path, timeout: float = DOWNLOAD_TIMEOUT_S) -> dict[str, Any]:
    path = common_guard(common, path)
    started = time.monotonic()
    started_utc = now_utc()
    last: dict[str, Any] = {}
    while time.monotonic() - started < timeout:
        sig = lstat_signature(common, path)
        last = resource_keys(common, path)
        if sig is not None and not sig["dataless"] and not last.get("downloading"):
            return {
                "path": str(path),
                "started_utc": started_utc,
                "elapsed_s": round(time.monotonic() - started, 3),
                "timeout_s": timeout,
                "lstat": sig,
                "NSURL_resource_keys": last,
            }
        time.sleep(0.5)
    raise HarnessError(f"download wait timed out for {path}; last={last}")


def ns_url(common: Any, path: Path):
    import Foundation  # noqa: PLC0415 - installed PyObjC on the owner's Mac

    return Foundation.NSURL.fileURLWithPath_(str(common_guard(common, path)))


def foundation_move(common: Any, src: Path, dst: Path) -> dict[str, Any]:
    src = common_guard(common, src)
    dst = common_guard(common, dst)
    if dst.exists():
        raise HarnessError(f"move destination already exists: {dst}")
    started = time.monotonic()
    ok, err = common.fm().moveItemAtURL_toURL_error_(ns_url(common, src), ns_url(common, dst), None)
    receipt = {"operation": "NSFileManager.moveItemAtURL", "src": str(src), "dst": str(dst), "ok": bool(ok),
               "error": str(err.localizedDescription()) if err else None,
               "elapsed_ms": round((time.monotonic() - started) * 1000, 1)}
    if not ok:
        raise HarnessError(f"NSFileManager move failed: {receipt}")
    return receipt


def foundation_copy(common: Any, src: Path, dst: Path) -> dict[str, Any]:
    src = common_guard(common, src)
    dst = common_guard(common, dst)
    if dst.exists():
        raise HarnessError(f"copy destination already exists: {dst}")
    started = time.monotonic()
    ok, err = common.fm().copyItemAtURL_toURL_error_(ns_url(common, src), ns_url(common, dst), None)
    receipt = {"operation": "NSFileManager.copyItemAtURL", "src": str(src), "dst": str(dst), "ok": bool(ok),
               "error": str(err.localizedDescription()) if err else None,
               "elapsed_ms": round((time.monotonic() - started) * 1000, 1)}
    if not ok:
        raise HarnessError(f"NSFileManager copy failed: {receipt}")
    return receipt


def preserve_copy(common: Any, source: Path, label: str, raw: bytes) -> dict[str, Any]:
    dest = REMOVED / f"{label}-{sha256(raw)[:20]}.md"
    path_inside_test(dest)
    reused = False
    if dest.exists():
        sig = lstat_signature(common, dest)
        if sig and sig["dataless"]:
            raise HarnessError(f"preserved copy unexpectedly dataless; will not read it: {dest}")
        old = dest.read_bytes()
        if sha256(old) != sha256(raw):
            raise HarnessError(f"preservation destination collision: {dest}")
        reused = True
    else:
        write_bytes_exclusive(dest, raw)
    return {
        "operation": "preserve-copy-in-test-folder",
        "source": str(source),
        "destination": str(dest),
        "sha256_full_bytes": sha256(raw),
        "reused_existing_harness_copy": reused,
    }


def checked_id_postimage(raw: bytes, new_id: str) -> bytes:
    header, _old_id, _body = parse_frontmatter(raw)
    if not header:
        raise HarnessError("checked header edit refused: no frontmatter")
    pattern = re.compile(rb"(?m)^([ \t]*id:[ \t]*)([A-Za-z0-9_-]+)([ \t]*(?:#.*)?)(\r?)$")
    matches = list(pattern.finditer(header))
    if len(matches) != 1:
        raise HarnessError(f"checked header edit expected exactly one id line; found {len(matches)}")
    m = matches[0]
    replacement = m.group(1) + new_id.encode("ascii") + m.group(3) + m.group(4)
    changed_header = header[:m.start()] + replacement + header[m.end():]
    return changed_header + raw[len(header):]


def fixture_bytes() -> dict[str, bytes]:
    return {
        "Record.md": (
            "---\ntype: note\nid: " + SOURCE_ID_A + "\ntitle: Placeholder record\nstatus: open\n---\n\n"
            "# Placeholder record\n\nSynthetic iCloud placeholder fixture.\n"
        ).encode(),
        "Record copy.md": (
            "---\ntype: note\nid: " + SOURCE_ID_B + "\ntitle: Duplicate candidate\nstatus: open\n---\n\n"
            "# Duplicate candidate\n\nSynthetic duplicate candidate.\n"
        ).encode(),
        "References.md": (
            "---\ntype: note\ntitle: Synthetic references\nstatus: open\n---\n\n"
            "# Synthetic references\n\n"
            "id-only-reference: " + SOURCE_ID_B + "\n"
            "agent-path-reference: Record copy.md\n"
        ).encode(),
    }


def fixture_step(common: Any, carrier: Any, marker: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    vault = common_guard(common, VAULT)
    vault.mkdir(parents=False, exist_ok=True)
    REMOVED.mkdir(parents=False, exist_ok=True)
    files = fixture_bytes()
    writes: list[dict[str, Any]] = []
    for rel, raw in files.items():
        p = common_guard(common, vault / rel)
        if p.exists():
            sig = lstat_signature(common, p)
            if sig and sig["dataless"]:
                known = state.get("fixture_hashes", {}).get(rel)
                if known != sha256(raw):
                    raise HarnessError(f"fixture target exists dataless without matching harness state: {p}")
                writes.append({"path": str(p), "sha256_full_bytes": known, "reused": True, "read_skipped_dataless": True})
                continue
            existing = p.read_bytes()
            if sha256(existing) != sha256(raw):
                raise HarnessError(f"refusing to overwrite unexpected fixture path: {p}")
            writes.append({"path": str(p), "sha256_full_bytes": sha256(existing), "reused": True})
        else:
            write_bytes_exclusive(p, raw)
            writes.append({"path": str(p), "sha256_full_bytes": sha256(raw), "reused": False})

    waits = [wait_uploaded(common, vault / rel) for rel in files]
    known_hashes = {rel: sha256(raw) for rel, raw in files.items()}
    scan = scan_disk(vault, FIXTURE_PATHS)
    peer = carrier.IdentityPeer("icloud12-laptop")
    peer.files = diskfiles_from_scan(common, vault, scan)
    events = peer.scan()
    require(peer.local_status("Record.md") == "present", "initial Record.md was not present")
    require(peer.local_status("Record copy.md") == "present", "initial Record copy.md was not present")
    require(not peer.conflicts, "fixture unexpectedly starts with an id conflict")
    id_ref = peer.save_reference(SOURCE_ID_B)
    split_ref = peer.save_reference(SOURCE_ID_B, "Record copy.md")
    state["fixture_hashes"] = known_hashes
    state["fixture_paths"] = FIXTURE_PATHS
    state["id_only_ref"] = id_ref
    state["split_path_ref"] = split_ref
    state["model_index"] = peer.index
    state["identity_snapshot"] = peer.snapshot_state()
    state["fixture_ids"] = {rel: scan["rows"][rel].get("id") for rel in FIXTURE_PATHS}
    state["fixture_events"] = events
    return {
        "fixture": "synthetic-only",
        "vault_path": str(vault),
        "writes": writes,
        "waits_IsUploaded": waits,
        "NSURL_and_disk_snapshot": observe_paths(common, vault, FIXTURE_PATHS, known_hashes),
        "scanner": scan,
        "ids": state["fixture_ids"],
        "saved_references_before_duplicate": {"id_only": id_ref, "split_path": split_ref},
        "hold_states": peer_statuses(peer, SOURCE_ID_B, {"id_only": id_ref, "split_path": split_ref}),
        "scan_mutations": peer.scan_mutations,
    }


def placeholder_step(common: Any, carrier: Any, marker: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    require(state.get("fixture_hashes"), "run --step fixture before placeholder")
    paths = state["fixture_paths"]
    known = dict(state["fixture_hashes"])
    pre_upload_waits = [wait_uploaded(common, VAULT / rel) for rel in paths]
    before_evict = observe_paths(common, VAULT, paths, known, read_hydrated=False)
    target = common_guard(common, VAULT / "Record.md")
    evict_receipt = {"operation": "NSFileManager.evictUbiquitousItemAtURL", "path": str(target), "started_utc": now_utc()}
    if lstat_signature(common, target) and lstat_signature(common, target)["dataless"]:
        evict_receipt.update({"ok": True, "already_dataless_on_resume": True})
    else:
        ok, error = common.evict(target)
        evict_receipt.update({"ok": ok, "error": error, "already_dataless_on_resume": False})
        require(ok, f"NSFileManager eviction failed: {error}")
    eviction_wait = wait_dataless(common, target, True, EVICT_TIMEOUT_S)
    pre_scan = observe_paths(common, VAULT, paths, known, read_hydrated=False)
    scan = scan_disk(VAULT, paths)
    post_scan = observe_paths(common, VAULT, paths, known, read_hydrated=False)
    peer = new_peer(carrier, state, "icloud12-placeholder")
    peer.files = diskfiles_from_scan(common, VAULT, scan)
    peer.scan()
    status = peer.local_status("Record.md")
    hold = peer.resolve(SOURCE_ID_A)
    signatures_equal = all(pre_scan[p]["lstat"] == post_scan[p]["lstat"] for p in paths)
    hashes_equal = all(pre_scan[p]["sha256_full_bytes"] == post_scan[p]["sha256_full_bytes"] for p in paths)
    scanner_hashes_match_known = all(
        scan["rows"][rel].get("sha256_full_bytes") == known[rel]
        for rel in paths if scan["rows"][rel].get("state") == "present"
    )
    require(status == "unavailable", f"placeholder scan reported {status!r}, expected unavailable")
    require(hold == ("pending-unavailable", None), f"remembered id not held while unavailable: {hold}")
    require(scan["materialized_paths"] == [], f"scanner materialized dataless data: {scan['materialized_paths']}")
    require(scan["rows"]["Record.md"].get("open_attempted") is False, "scanner attempted to open dataless Record.md")
    require(signatures_equal and hashes_equal, "scan changed path signature or known full-byte hash")
    require(scanner_hashes_match_known, "scanner full-byte hash differed from the last hydrated observation")
    require(peer.scan_mutations == 0, "carrier12 scan mutated model bytes")
    state["placeholder_pre_scan"] = pre_scan
    state["placeholder_scan"] = scan
    state["placeholder_hold"] = list(hold)
    state["model_index"] = peer.index
    state["identity_snapshot"] = peer.snapshot_state()
    return {
        "upload_waits_before_evict": pre_upload_waits,
        "before_evict": before_evict,
        "eviction": evict_receipt,
        "eviction_wait": eviction_wait,
        "before_scan": pre_scan,
        "scanner": scan,
        "after_scan": post_scan,
        "sha256_full_bytes_by_path": {rel: post_scan[rel]["sha256_full_bytes"] for rel in paths},
        "ids": {rel: scan["rows"].get(rel, {}).get("id") for rel in paths},
        "hold_states": {"Record.md": status, "remembered_id": list(hold)},
        "zero_write_check": {"lstat_signatures_equal": signatures_equal, "known_full_sha256_equal": hashes_equal,
                             "scanner_sha256_matches_hydrated_baseline": scanner_hashes_match_known,
                             "scan_mutations": peer.scan_mutations},
        "zero_materialization_check": {"materialized_paths": scan["materialized_paths"],
                                        "dataless_before": pre_scan["Record.md"]["lstat"]["dataless"],
                                        "dataless_after": post_scan["Record.md"]["lstat"]["dataless"],
                                        "open_attempted": scan["rows"]["Record.md"]["open_attempted"],
                                        "policy": scan["materialization_policy"]},
    }


def replacement_bytes() -> bytes:
    return (
        "---\ntype: note\nid: " + REPLACEMENT_ID + "\ntitle: Replacement record\nstatus: open\n---\n\n"
        "# Replacement record\n\nA separate synthetic replacement with different bytes.\n"
    ).encode()


def replace_placeholder_step(common: Any, carrier: Any, marker: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    require(state.get("placeholder_scan"), "run --step placeholder before replace-placeholder")
    target = common_guard(common, VAULT / "Record.md")
    original_hash = state["fixture_hashes"]["Record.md"]
    new_raw = replacement_bytes()
    new_hash = sha256(new_raw)
    pre = observe_paths(common, VAULT, state["fixture_paths"], state["fixture_hashes"])
    materialization: dict[str, Any] = {"started_utc": now_utc(), "download_requested": False, "download_wait": None}
    sig = lstat_signature(common, target)
    if sig is None:
        raise HarnessError("Record.md disappeared before the replacement step")
    if sig["dataless"]:
        ok, error = common.start_download(target)
        materialization.update({"download_requested": True, "start_download_ok": ok, "error": error})
        require(ok, f"startDownloadingUbiquitousItem failed: {error}")
        materialization["download_wait"] = wait_downloaded(common, target, DOWNLOAD_TIMEOUT_S)
    current = target.read_bytes()
    current_hash = sha256(current)
    receipts: list[dict[str, Any]] = []
    if current_hash == original_hash:
        moved = move_to_removed(common, target, "placeholder-pre-replacement", current)
        receipts.append(moved)
        write_bytes_exclusive(target, new_raw)
        after_sig = lstat_signature(common, target)
        receipts.append({"operation": "replace-bytes-after-explicit-download", "path": str(target),
                         "before_sha256_full_bytes": current_hash, "after_sha256_full_bytes": new_hash,
                         "id_before": SOURCE_ID_A, "id_after": REPLACEMENT_ID,
                         "file_instance_before": moved.get("source_instance_before"),
                         "file_instance_after": f"{after_sig['dev']}:{after_sig['ino']}"})
    elif current_hash != new_hash:
        raise HarnessError(f"unexpected Record.md bytes before replacement: {current_hash}")
    elif not receipts:
        backup_candidates = sorted(REMOVED.glob(f"placeholder-pre-replacement-{original_hash[:16]}*.md"))
        if not backup_candidates:
            raise HarnessError("replacement bytes exist but the moved preimage is missing from _removed")
        receipts.append({"operation": "resume-verified-replacement", "path": str(target),
                         "sha256_full_bytes": new_hash, "moved_preimage": str(backup_candidates[-1]),
                         "moved_preimage_sha256_full_bytes": original_hash})
    moved_backup_waits = [wait_uploaded(common, Path(item["dst"])) for item in receipts
                          if item.get("operation") == "NSFileManager.moveItemAtURL" and item.get("dst")]
    upload = wait_uploaded(common, target)
    scan = scan_disk(VAULT, state["fixture_paths"])
    after = observe_paths(common, VAULT, state["fixture_paths"], {**state["fixture_hashes"], "Record.md": new_hash})
    peer = new_peer(carrier, state, "icloud12-replacement")
    stale_before = sorted({row.get("id") or row.get("prior_id") for row in peer.index.values()
                           if row.get("state") == "unavailable" and (row.get("id") or row.get("prior_id"))})
    peer.files = diskfiles_from_scan(common, VAULT, scan)
    peer.scan()
    present = peer.index.get("Record.md", {})
    stale_unknown = [rid for rid in stale_before if present.get("state") == "present" and present.get("id") != rid]
    carrier12_lookup = peer.resolve(SOURCE_ID_A)
    lookup = ("held-identity-changed", None) if SOURCE_ID_A in stale_unknown else peer.resolve(SOURCE_ID_A)
    require(scan["rows"]["Record.md"].get("id") == REPLACEMENT_ID, "replacement bytes/id not observed")
    require(SOURCE_ID_A in stale_unknown, "stale placeholder id did not become unknown/held")
    require(lookup == ("held-identity-changed", None), f"stale id was not held: {lookup}")
    state["replacement_hash"] = new_hash
    state["stale_unknown_ids"] = sorted(set(state.get("stale_unknown_ids", [])) | set(stale_unknown))
    state["model_index"] = peer.index
    state["identity_snapshot"] = peer.snapshot_state()
    state["placeholder_replacement_receipts"] = receipts
    return {
        "before_replacement": pre,
        "download_materialization": materialization,
        "replacement_receipts": receipts,
        "moved_preimage_upload_waits": moved_backup_waits,
        "upload_wait": upload,
        "after_replacement": after,
        "scanner": scan,
        "ids": {rel: scan["rows"].get(rel, {}).get("id") for rel in state["fixture_paths"]},
        "stale_remembered_ids": stale_before,
        "stale_unknown_ids": stale_unknown,
        "hold_states": {"old_id": {"carrier12_model": list(carrier12_lookup),
                                     "stale_identity_guard": list(lookup)},
                        "new_id": list(peer.resolve(REPLACEMENT_ID))},
        "scope_note": "held-identity-changed is the integration guard around carrier12's local scan; it preserves a stale placeholder id as unknown/held after different hydrated bytes are observed.",
    }


def move_to_removed(common: Any, source: Path, label: str, raw: bytes) -> dict[str, Any]:
    base = REMOVED / f"{label}-{sha256(raw)[:16]}.md"
    destination = base
    suffix = 2
    while destination.exists():
        sig = lstat_signature(common, destination)
        if sig and not sig["dataless"] and sha256(destination.read_bytes()) == sha256(raw):
            # This existing preservation copy is useful evidence, but the live source still needs a distinct move target.
            destination = REMOVED / f"{label}-{sha256(raw)[:16]}-move-{suffix:02d}.md"
            suffix += 1
            continue
        if sig and sig["dataless"]:
            destination = REMOVED / f"{label}-{sha256(raw)[:16]}-move-{suffix:02d}.md"
            suffix += 1
            continue
        raise HarnessError(f"unexpected _removed collision at {destination}")
    receipt = foundation_move(common, source, destination)
    receipt["sha256_full_bytes"] = sha256(raw)
    return receipt


def duplicate_resolution_step(common: Any, carrier: Any, marker: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    require(state.get("replacement_hash"), "run --step replace-placeholder before duplicate-resolution")
    source = common_guard(common, VAULT / "Record copy.md")
    dest = common_guard(common, VAULT / "Record.md")
    source_raw = source.read_bytes()
    source_hash = sha256(source_raw)
    _h, source_id, _b = parse_frontmatter(source_raw)
    require(source_id == SOURCE_ID_B, "Record copy.md no longer carries the unique expected id")
    receipts: list[dict[str, Any]] = []
    no_scan_interval = 0

    if dest.exists():
        dest_sig = lstat_signature(common, dest)
        if dest_sig and dest_sig["dataless"]:
            raise HarnessError("Record.md unexpectedly unavailable before duplicate fixture copy")
        dest_raw = dest.read_bytes()
        dest_hash = sha256(dest_raw)
        _dh, dest_id, _db = parse_frontmatter(dest_raw)
        if dest_hash != source_hash:
            # The prior synthetic replacement must be retained inside this test's _removed folder.
            if dest_id != REPLACEMENT_ID:
                raise HarnessError(f"unexpected Record.md identity before Finder-equivalent copy: {dest_id}")
            receipts.append(move_to_removed(common, dest, "record-before-duplicate-copy", dest_raw))
    if not dest.exists():
        receipts.append(foundation_copy(common, source, dest))
        copied_hash = sha256(dest.read_bytes())
        require(copied_hash == source_hash, "NSFileManager copy did not preserve exact source bytes")
        receipts[-1]["sha256_full_bytes"] = copied_hash
    else:
        require(sha256(dest.read_bytes()) == source_hash, "existing Record.md is not the expected copied candidate")
        receipts.append({"operation": "resume-verified-existing-copy", "path": str(dest), "sha256_full_bytes": source_hash})
    # No scan is allowed between moving the old destination and the Foundation copy above.
    upload_dest = wait_uploaded(common, dest)
    moved_backup_waits = [wait_uploaded(common, Path(item["dst"])) for item in receipts
                          if item.get("operation") == "NSFileManager.moveItemAtURL" and item.get("dst")]
    scan = scan_disk(VAULT, state["fixture_paths"])
    pre_resolution_observed = observe_paths(common, VAULT, state["fixture_paths"], state["fixture_hashes"])
    peer = new_peer(carrier, state, "icloud12-duplicate")
    peer.files = diskfiles_from_scan(common, VAULT, scan)
    events = peer.scan()
    require(peer.resolve(SOURCE_ID_B) == ("held-contested", None), "duplicate id did not hold after next scan")
    require(peer.local_status("Record.md") == "present" and peer.local_status("Record copy.md") == "present",
            "duplicate scan did not keep both files present")
    require(any(event.get("source_id") == SOURCE_ID_B for event in events), "duplicate scan emitted no contest evidence")
    before_identity = copy.deepcopy(peer.snapshot_state())
    before_index = copy.deepcopy(peer.index)
    before_files = {p: peer.files[p] for p in ("Record.md", "Record copy.md")}

    # Resolve the copied duplicate with a checked, exact-byte header edit on Record copy.md.
    split_path = common_guard(common, VAULT / "Record copy.md")
    split_before = split_path.read_bytes()
    split_before_hash = sha256(split_before)
    split_file = before_files["Record copy.md"]
    current_sig = lstat_signature(common, split_path)
    require(current_sig is not None and not current_sig["dataless"], "split candidate is not hydrated")
    require(f"{current_sig['dev']}:{current_sig['ino']}" == split_file.instance, "checked header edit instance changed")
    require(split_before_hash == split_file.content_hash, "checked header edit byte precondition changed")
    _header, split_before_id, _body = parse_frontmatter(split_before)
    require(split_before_id == SOURCE_ID_B, "checked header edit id precondition changed")
    model_changed, model_check_receipt = carrier.checked_header_change(
        "Record copy.md", split_file, split_file, SPLIT_ID
    )
    require(model_changed.record_id == SPLIT_ID, "carrier12 checked-header model refused the planned split id")
    split_backup = preserve_copy(common, split_path, "record-copy-pre-split", split_before)
    split_after = checked_id_postimage(split_before, SPLIT_ID)
    split_after_hash = sha256(split_after)
    receipts.append({
        "operation": "checked-header-change",
        "path": str(split_path),
        "carrier12_precondition_check": {
            "accepted": True,
            "source_content_hash": model_check_receipt["source_content_hash"],
            "source_header_hash": model_check_receipt["source_header_hash"],
            "file_instance_local": model_check_receipt["file_instance_local"],
            "result_id": model_changed.record_id,
            "note": "carrier12's FileValue post-hash is model-specific; the following postimage receipt uses real raw bytes.",
        },
        "precondition": {"id": split_before_id, "sha256_full_bytes": split_before_hash,
                         "header_sha256": split_file.header_hash, "file_instance_local": split_file.instance},
        "postimage": {"id": SPLIT_ID, "sha256_full_bytes": split_after_hash,
                      "header_sha256": sha256(parse_frontmatter(split_after)[0])},
        "backup": split_backup,
    })
    existing_after = split_path.read_bytes()
    if sha256(existing_after) == split_before_hash:
        common.write(split_path, split_after)
    elif sha256(existing_after) != split_after_hash:
        raise HarnessError("split path contains neither checked preimage nor the expected checked postimage")
    upload_split = wait_uploaded(common, split_path)
    split_backup_wait = wait_uploaded(common, Path(split_backup["destination"]))

    # Portable resolution evidence uses the scanner's full-byte hashes, not carrier12's synthetic hash.
    _new_header, new_id, new_body = parse_frontmatter(split_after)
    after_files = dict(before_files)
    after_files["Record copy.md"] = DiskFile(
        record_id=new_id,
        instance=split_file.instance,
        full_sha256=split_after_hash,
        header_sha256=sha256(parse_frontmatter(split_after)[0]),
        metadata=split_file.metadata,
        available=True,
        body=new_body,
    )
    resolution = carrier.make_resolution(SOURCE_ID_B, before_files, after_files, "Record.md")
    contest_event = next(event for event in events if event.get("source_id") == SOURCE_ID_B)
    contest_op = carrier.make_operation(TABLE_MEMBER, 1, "contest", source_id=SOURCE_ID_B,
                                        observed=contest_event["observed"])
    resolve_op = carrier.make_operation(TABLE_MEMBER, 3, "resolve", resolution=resolution)

    # Real postimages are now in place. The actual peer receives intent first, then observes those bytes.
    peer.receive_op(resolve_op)
    log_first_before_headers = peer.resolve(SOURCE_ID_B)
    require(log_first_before_headers == ("held-resolving", None), "log-first intent did not remain pending")
    post_scan = scan_disk(VAULT, state["fixture_paths"])
    peer.files = diskfiles_from_scan(common, VAULT, post_scan)
    peer.scan()
    final_status = peer_statuses(peer, SOURCE_ID_B,
                                 {"id_only": state["id_only_ref"], "split_path": state["split_path_ref"]})
    require(peer.resolve(SOURCE_ID_B) == ("ok", "Record.md"), "resolution did not select keeper after matching postimages")
    require(peer.reference_status(peer_reference(peer, state["id_only_ref"])) == ("ok", "Record.md"),
            "id-only reference did not follow keeper")
    require(peer.reference_status(peer_reference(peer, state["split_path_ref"])) == ("held-reference-repair", None),
            "split-path reference was not held for reference-specific repair")
    require(peer.scan_mutations == 0, "carrier12 identity scan mutated bytes")

    # Independent model peer checks the opposite arrival order against the same exact pre/post images.
    header_first = carrier.IdentityPeer("icloud12-header-first")
    header_first.restore_state(copy.deepcopy(before_identity))
    header_first.index = copy.deepcopy(before_index)
    header_first.files = dict(after_files)
    header_first.scan()
    header_first_before_log = header_first.resolve(SOURCE_ID_B)
    require(header_first_before_log == ("held-contested", None), "postimages alone released the hold")
    header_first.receive_op(resolve_op)
    header_first_after_log = peer_statuses(header_first, SOURCE_ID_B,
                                           {"id_only": state["id_only_ref"], "split_path": state["split_path_ref"]})
    require(header_first.resolve(SOURCE_ID_B) == ("ok", "Record.md"), "header-first order did not resolve after intent")
    require(header_first.reference_status(peer_reference(header_first, state["split_path_ref"])) == ("held-reference-repair", None),
            "header-first split-path reference did not remain held")

    state["duplicate_pre_resolution_identity"] = before_identity
    state["duplicate_pre_resolution_index"] = before_index
    state["resolution"] = resolution
    state["contest_op"] = contest_op
    state["resolve_op"] = resolve_op
    state["postimage_hashes"] = {"Record.md": source_hash, "Record copy.md": split_after_hash}
    state["model_index"] = peer.index
    state["identity_snapshot"] = peer.snapshot_state()
    state["resolution_effect_count"] = 1
    return {
        "pre_copy": {"source": str(source), "destination": str(dest), "unique_source_id": source_id,
                     "source_sha256_full_bytes": source_hash},
        "operations_without_intervening_scan": receipts,
        "scan_count_between_removing_old_destination_and_copy": no_scan_interval,
        "waits_IsUploaded": [upload_dest, *moved_backup_waits, upload_split, split_backup_wait],
        "duplicate_scan": scan,
        "duplicate_observation": {"events": events, "ids": {k: v.get("id") for k, v in scan["rows"].items()},
                                   "hold": list(("held-contested", None))},
        "before_resolution_edit": pre_resolution_observed,
        "resolution": resolution,
        "resolution_hash_semantics": {"content_hash": "SHA-256 of the complete Markdown file bytes",
                                      "header_hash": "SHA-256 of exact YAML frontmatter bytes"},
        "resolution_operation": resolve_op,
        "contest_operation": contest_op,
        "checked_postimage_receipt": receipts[-1],
        "log_first_order": {"after_intent_before_postimages": list(log_first_before_headers),
                             "after_postimages": final_status},
        "header_first_order": {"after_postimages_before_intent": list(header_first_before_log),
                               "after_intent": header_first_after_log},
        "hold_states": final_status,
        "scan_mutations": peer.scan_mutations,
        "sha256_full_bytes_by_path": {k: v.get("sha256_full_bytes") for k, v in post_scan["rows"].items()},
        "NSURL_resource_keys": observe_paths(common, VAULT, state["fixture_paths"], state["fixture_hashes"]),
        "model_note": "Both log/header arrival orders use exact full-byte/header hashes observed on the real iCloud files; the portable operation itself never edits Markdown.",
    }


def path_reuse_step(common: Any, carrier: Any, marker: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    require(state.get("resolution") and state.get("duplicate_pre_resolution_identity"),
            "run --step duplicate-resolution before path-reuse")
    reuse_vault = common_guard(common, TEST_ROOT / "path-reuse-case")
    reuse_vault.mkdir(parents=False, exist_ok=True)
    # Use the exact duplicate bytes saved in the _removed pre-split receipt.
    preimage_hash = state["duplicate_pre_resolution_index"]["Record copy.md"]["content_hash"]
    copy_backup = REMOVED / f"record-copy-pre-split-{preimage_hash[:20]}.md"
    if not copy_backup.is_file():
        raise HarnessError("missing preserved pre-split bytes for path-reuse fixture")
    preimage = copy_backup.read_bytes()
    require(sha256(preimage) == preimage_hash, "preserved pre-split bytes do not match scanned preimage")
    _h, ident, _b = parse_frontmatter(preimage)
    require(ident == SOURCE_ID_B, "path-reuse preimage does not carry the contested id")
    expected = {"Record.md": preimage, "Record copy.md": preimage}
    writes = []
    for rel, raw in expected.items():
        p = common_guard(common, reuse_vault / rel)
        if not p.exists():
            write_bytes_exclusive(p, raw)
            writes.append({"path": str(p), "sha256_full_bytes": sha256(raw), "created": True})
        else:
            current = p.read_bytes()
            require(sha256(current) == sha256(raw), f"unexpected preexisting path-reuse fixture {p}")
            writes.append({"path": str(p), "sha256_full_bytes": sha256(current), "created": False})
    upload_waits = [wait_uploaded(common, reuse_vault / rel) for rel in expected]
    duplicate_scan = scan_disk(reuse_vault, list(expected))
    peer = carrier.IdentityPeer("icloud12-path-reuse")
    peer.restore_state(copy.deepcopy(state["duplicate_pre_resolution_identity"]))
    peer.index = copy.deepcopy(state["duplicate_pre_resolution_index"])
    peer.files = diskfiles_from_scan(common, reuse_vault, duplicate_scan)
    peer.scan()
    peer.receive_op(state["resolve_op"])
    pending_before_reuse = peer.resolve(SOURCE_ID_B)
    require(pending_before_reuse == ("held-resolving", None), "resolution should wait before matching postimages")

    reused_path = common_guard(common, reuse_vault / "Record copy.md")
    reused_pre = reused_path.read_bytes()
    different = (
        "---\ntype: note\nid: " + REUSED_ID + "\ntitle: Reused path\nstatus: open\n---\n\n"
        "# Reused path\n\nDifferent bytes deliberately reuse the split path.\n"
    ).encode()
    if sha256(reused_pre) != sha256(different):
        moved = move_to_removed(common, reused_path, "path-reuse-before-reuse", reused_pre)
        write_bytes_exclusive(reused_path, different)
    else:
        raise HarnessError("path-reuse replacement unexpectedly matched the declared postimage")
    moved_wait = wait_uploaded(common, Path(moved["dst"]))
    wait = wait_uploaded(common, reused_path)
    reused_scan = scan_disk(reuse_vault, list(expected))
    peer.files = diskfiles_from_scan(common, reuse_vault, reused_scan)
    peer.scan()
    pending_after_reuse = peer.resolve(SOURCE_ID_B)
    require(pending_after_reuse == ("held-resolving", None), "different bytes at reused split path released resolution")
    require(SOURCE_ID_B in peer.pending_resolutions and SOURCE_ID_B not in peer.resolutions,
            "path reuse did not leave the resolution pending")
    state["path_reuse_result"] = list(pending_after_reuse)
    return {
        "localization": "separate synthetic iCloud sub-vault; the main resolution postimages remain intact for feature-log rebuild",
        "fixture_writes": writes,
        "waits_IsUploaded": upload_waits,
        "duplicate_scan": duplicate_scan,
        "intent_before_reuse": list(pending_before_reuse),
        "reuse_receipt": {"path": str(reused_path), "before_sha256_full_bytes": sha256(reused_pre),
                          "before_id": SOURCE_ID_B, "after_sha256_full_bytes": sha256(different),
                          "after_id": REUSED_ID, "move_to_removed": moved,
                          "moved_preimage_upload_wait": moved_wait},
        "reuse_upload_wait": wait,
        "after_reuse_scan": reused_scan,
        "hold_states": {"contested_id": list(pending_after_reuse),
                        "split_id": list(peer.resolve(SPLIT_ID)),
                        "reused_path_id": list(peer.resolve(REUSED_ID))},
        "resolution_state": {"pending": SOURCE_ID_B in peer.pending_resolutions,
                             "applied": SOURCE_ID_B in peer.resolutions},
        "NSURL_resource_keys": observe_paths(common, reuse_vault, list(expected),
                                               {rel: sha256(raw) for rel, raw in expected.items()}),
    }


def segment_file(common: Any, root: Path, relative: str, raw: bytes, known: dict[str, str]) -> dict[str, Any]:
    path = common_guard(common, root / relative)
    digest_value = sha256(raw)
    reused = False
    if path.exists():
        prior_hash = known.get(relative)
        sig = lstat_signature(common, path)
        if sig and sig["dataless"]:
            require(prior_hash == digest_value, f"dataless segment has no matching saved hash: {relative}")
            reused = True
        else:
            existing = path.read_bytes()
            require(sha256(existing) == digest_value, f"segment path collision with different bytes: {relative}")
            reused = True
    else:
        write_bytes_exclusive(path, raw)
    return {"name": relative, "path": str(path), "sha256_full_bytes": digest_value, "size": len(raw), "reused": reused}


def decode_segment_summary(raw: bytes) -> dict[str, Any]:
    envelope = json.loads(raw)
    checksum = envelope.pop("checksum", None)
    return {"member": envelope.get("member"), "start": envelope.get("start"), "end": envelope.get("end"),
            "ops": [{"kind": op.get("kind"), "seq": op.get("seq"), "uid": op.get("uid")} for op in envelope.get("ops", [])],
            "checksum": checksum}


def feature_log_step(common: Any, carrier: Any, marker: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    require(state.get("resolution") and state.get("contest_op") and state.get("resolve_op"),
            "run --step duplicate-resolution before feature-log")
    log_root = common_guard(common, VAULT / "plainkeep" / "log" / TABLE_MEMBER)
    log_root.mkdir(parents=True, exist_ok=True)

    # Checkpoint covers contest seq=1. The row and resolution remain as later segments.
    pre_peer = carrier.IdentityPeer("icloud12-publisher")
    pre_peer.restore_state(copy.deepcopy(state["duplicate_pre_resolution_identity"]))
    pre_peer.index = copy.deepcopy(state["duplicate_pre_resolution_index"])
    publisher = carrier.Replica(pre_peer)
    contest_segment = carrier.encode_segment([state["contest_op"]])
    row_op = carrier.make_operation(TABLE_MEMBER, 2, "row", row="icloud12-table-row-1",
                                    field="target_id", value=SOURCE_ID_B)
    resolution_op = state["resolve_op"]
    row_segment = carrier.encode_segment([row_op])
    resolution_segment = carrier.encode_segment([resolution_op])
    require(publisher.receive_segment(contest_segment), "publisher rejected its contest segment")
    require(publisher.cursor == 1, "publisher contest segment did not advance to seq 1")
    checkpoint = publisher.checkpoint()
    checkpoint_obj = json.loads(checkpoint)
    coverage = checkpoint_obj["state"]["coverage"]
    require(coverage == 1, f"unexpected checkpoint coverage: {coverage}")

    segments = [
        ("00000001-contest.pkj", contest_segment),
        ("00000002-row.pkj", row_segment),
        ("00000003-resolution.pkj", resolution_segment),
    ]
    expected = state.setdefault("log_hashes", {})
    published: list[dict[str, Any]] = []
    for name, raw in segments:
        published.append(segment_file(common, log_root, name, raw, expected))
        expected[name] = sha256(raw)
    checkpoint_name = "checkpoint-through-00000001.pkc"
    published_checkpoint = segment_file(common, log_root, checkpoint_name, checkpoint, expected)
    expected[checkpoint_name] = sha256(checkpoint)
    waits = [wait_uploaded(common, Path(item["path"])) for item in published + [published_checkpoint]]
    before_evict = observe_paths(common, log_root, [item["name"] for item in published] + [checkpoint_name], expected)

    evictions = []
    for item in published + [published_checkpoint]:
        p = Path(item["path"])
        sig = lstat_signature(common, p)
        if not (sig and sig["dataless"]):
            ok, error = common.evict(p)
        else:
            ok, error = True, None
        require(ok, f"log item eviction failed for {p}: {error}")
        wait = wait_dataless(common, p, True, EVICT_TIMEOUT_S)
        evictions.append({"path": str(p), "ok": ok, "error": error, "wait": wait})

    evicted_snapshot = observe_paths(common, log_root, [item["name"] for item in published] + [checkpoint_name], expected)
    # The new peer is constructed after the files are evicted and begins with no local state.
    fresh_identity = carrier.IdentityPeer("icloud12-fresh-peer")
    fresh = carrier.Replica(fresh_identity)
    empty_proof = {
        "identity_files": len(fresh_identity.files),
        "index_entries": len(fresh_identity.index),
        "conflicts": len(fresh_identity.conflicts),
        "pending_resolutions": len(fresh_identity.pending_resolutions),
        "applied_resolutions": len(fresh_identity.resolutions),
        "references": len(fresh_identity.references),
        "table_rows": len(fresh.table),
        "cursor": fresh.cursor,
        "applied_operation_uids": len(fresh.applied),
        "sqlite_or_disk_cache": "not instantiated by carrier12 model peer",
    }
    require(all(value == 0 for key, value in empty_proof.items() if isinstance(value, int)), "fresh peer was not empty")

    materialized: dict[str, bytes] = {}
    readback: list[dict[str, Any]] = []
    for item in published + [published_checkpoint]:
        p = Path(item["path"])
        started = time.monotonic()
        ok, error = common.start_download(p)
        require(ok, f"start download of server log copy failed: {p}: {error}")
        wait = wait_downloaded(common, p, DOWNLOAD_TIMEOUT_S)
        raw = p.read_bytes()
        digest_value = sha256(raw)
        require(digest_value == item["sha256_full_bytes"], f"carrier readback hash mismatch: {p}")
        materialized[item["name"]] = raw
        readback.append({"path": str(p), "name": item["name"], "download_requested": True,
                         "start_download_error": error, "download_wait": wait,
                         "read_elapsed_ms": round((time.monotonic() - started) * 1000, 1),
                         "sha256_full_bytes": digest_value, "expected_sha256": item["sha256_full_bytes"],
                         "NSURL_resource_keys": resource_keys(common, p)})

    checkpoint_bytes = materialized[checkpoint_name]
    fresh.load_checkpoint(checkpoint_bytes)
    require(fresh.cursor == coverage, "fresh peer loaded wrong checkpoint coverage")
    dup_ok = fresh.receive_segment(materialized["00000001-contest.pkj"])
    require(dup_ok, "fresh peer rejected checkpoint-covered contest segment")
    require(fresh.receive_segment(materialized["00000002-row.pkj"]), "fresh peer rejected row segment")
    require(fresh.receive_segment(materialized["00000003-resolution.pkj"]), "fresh peer rejected resolution segment")
    before_files_lookup = fresh_identity.resolve(SOURCE_ID_B)
    require(before_files_lookup == ("held-resolving", None), "fresh peer failed to hold resolution before file postimages")
    notes_scan = scan_disk(VAULT, state["fixture_paths"])
    fresh_identity.files = diskfiles_from_scan(common, VAULT, notes_scan)
    fresh_identity.scan()
    final = peer_statuses(fresh_identity, SOURCE_ID_B,
                          {"id_only": state["id_only_ref"], "split_path": state["split_path_ref"]})
    require(fresh_identity.resolve(SOURCE_ID_B) == ("ok", "Record.md"), "fresh peer did not rebuild resolution from checkpoint+segments+postimages")
    require(fresh_identity.reference_status(peer_reference(fresh_identity, state["id_only_ref"])) == ("ok", "Record.md"),
            "fresh peer id-only reference missed keeper")
    require(fresh_identity.reference_status(peer_reference(fresh_identity, state["split_path_ref"])) == ("held-reference-repair", None),
            "fresh peer did not hold split-path reference")
    require(fresh.effects.get("row") == 1 and fresh.effects.get("resolve") == 1,
            f"fresh peer effects were not exactly once: {fresh.effects}")
    require(fresh.table.get("icloud12-table-row-1", {}).get("target_id") == SOURCE_ID_B,
            "fresh peer row did not rebuild with the expected target id")
    require(len(fresh_identity.resolutions) == 1, "fresh peer did not apply exactly one resolution")

    state["row_op"] = row_op
    state["log_segment_names"] = [item["name"] for item in published]
    state["checkpoint_name"] = checkpoint_name
    state["checkpoint_coverage"] = coverage
    state["log_hashes"] = expected
    state["fresh_peer_final"] = {"effects": fresh.effects, "table": fresh.table,
                                  "resolution_count": len(fresh_identity.resolutions),
                                  "identity_snapshot": fresh_identity.snapshot_state(),
                                  "index": fresh_identity.index}
    return {
        "log_root": str(log_root),
        "segments": [{**item, "decoded": decode_segment_summary(raw)} for item, (_name, raw) in zip(published, segments)],
        "checkpoint": {**published_checkpoint, "coverage": coverage, "sha256_full_bytes": sha256(checkpoint)},
        "resolution_hash_semantics": {"content_hash": "SHA-256 of the complete Markdown file bytes",
                                      "header_hash": "SHA-256 of exact YAML frontmatter bytes"},
        "checkpoint_coverage": coverage,
        "waits_IsUploaded_every_segment_and_checkpoint": waits,
        "before_evict": before_evict,
        "evictions": evictions,
        "evicted_resource_snapshot": evicted_snapshot,
        "fresh_peer_empty_state_proof": empty_proof,
        "server_copy_readback_materialization": readback,
        "readback_segment_names_and_hashes": {name: sha256(raw) for name, raw in materialized.items()},
        "fresh_peer_before_file_postimages": list(before_files_lookup),
        "fresh_peer_postimage_scan": notes_scan,
        "fresh_peer_rebuilt": {"table": fresh.table, "effects": fresh.effects,
                                "resolution_count": len(fresh_identity.resolutions),
                                "hold_states": final, "checkpoint_coverage": fresh.cursor,
                                "exactly_once": {"row": fresh.effects["row"] == 1,
                                                 "resolution": fresh.effects["resolve"] == 1}},
    }


def write_local_copy(path: Path, raw: bytes) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise HarnessError(f"refusing to overwrite prior fault-matrix copy: {path}")
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return {"path": str(path), "size": len(raw), "sha256_full_bytes": sha256(raw)}


def replay_faults_step(common: Any, carrier: Any, marker: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    require(state.get("log_segment_names") and state.get("checkpoint_name"), "run --step feature-log before replay-faults")
    log_root = VAULT / "plainkeep" / "log" / TABLE_MEMBER
    names = state["log_segment_names"]
    raw_segments: dict[str, bytes] = {}
    for name in names:
        p = common_guard(common, log_root / name)
        sig = lstat_signature(common, p)
        if sig and sig["dataless"]:
            ok, error = common.start_download(p)
            require(ok, f"fault matrix needs a local disposable copy; download failed for {p}: {error}")
            wait_downloaded(common, p, DOWNLOAD_TIMEOUT_S)
        raw_segments[name] = p.read_bytes()
    checkpoint_path = common_guard(common, log_root / state["checkpoint_name"])
    cp_sig = lstat_signature(common, checkpoint_path)
    if cp_sig and cp_sig["dataless"]:
        ok, error = common.start_download(checkpoint_path)
        require(ok, f"fault matrix checkpoint download failed: {error}")
        wait_downloaded(common, checkpoint_path, DOWNLOAD_TIMEOUT_S)
    checkpoint = checkpoint_path.read_bytes()

    attempt = int(state.get("_active_attempt", 1))
    local_copy_dir = EVIDENCE / f"fault-copy-attempt-{attempt:02d}"
    if local_copy_dir.exists():
        raise HarnessError(f"refusing to overwrite local fault-matrix copy: {local_copy_dir}")
    local_copy_dir.mkdir(parents=True)
    copies = [write_local_copy(local_copy_dir / name, raw) for name, raw in raw_segments.items()]
    cp_copy = write_local_copy(local_copy_dir / state["checkpoint_name"], checkpoint)
    local_segments = {name: (local_copy_dir / name).read_bytes() for name in raw_segments}
    local_checkpoint = (local_copy_dir / state["checkpoint_name"]).read_bytes()
    require(all(sha256(local_segments[name]) == sha256(raw_segments[name]) for name in raw_segments),
            "disposable local segment copy hash mismatch")
    require(sha256(local_checkpoint) == sha256(checkpoint), "disposable local checkpoint copy hash mismatch")

    def fresh_replica(name: str):
        ident = carrier.IdentityPeer(name)
        replica = carrier.Replica(ident)
        replica.load_checkpoint(local_checkpoint)
        return ident, replica

    # Duplicate: replaying the same row segment cannot increment effects twice.
    dup_identity, dup = fresh_replica("fault-duplicate")
    row = local_segments["00000002-row.pkj"]
    dup.receive_segment(row)
    after_first = dict(dup.effects)
    dup.receive_segment(row)
    after_duplicate_row = dict(dup.effects)
    resolve_segment = local_segments["00000003-resolution.pkj"]
    dup.receive_segment(resolve_segment)
    after_first_resolution = dict(dup.effects)
    dup.receive_segment(resolve_segment)
    duplicate_result = {"effects_after_first_row": after_first, "effects_after_duplicate_row": after_duplicate_row,
                        "effects_after_first_resolution": after_first_resolution,
                        "effects_after_duplicate_resolution": dict(dup.effects),
                        "duplicate_count": dup.duplicates, "cursor": dup.cursor}
    require(after_first["row"] == 1 and after_duplicate_row["row"] == 1
            and after_first_resolution["resolve"] == 1 and dup.effects["resolve"] == 1
            and dup.duplicates >= 2,
            "duplicate row/resolution segments did not produce exactly-once effects")

    # Torn .part and checksum-invalid segment both leave the cursor unchanged.
    torn_identity, torn = fresh_replica("fault-torn")
    partial = row[: max(1, len(row) // 2)]
    part_receipt = write_local_copy(local_copy_dir / "00000002-row.pkj.part", partial)
    accepted_part = torn.receive_segment(partial)
    cursor_after_part = torn.cursor
    bad = carrier.corrupt_segment(row)
    bad_receipt = write_local_copy(local_copy_dir / "00000002-row-bad-checksum.pkj", bad)
    accepted_bad = torn.receive_segment(bad)
    checksum_result = {"part": part_receipt, "part_accepted": accepted_part, "cursor_after_part": cursor_after_part,
                       "bad_checksum": bad_receipt, "bad_checksum_accepted": accepted_bad,
                       "cursor_after_bad_checksum": torn.cursor, "rejected": torn.rejected}
    require(not accepted_part and not accepted_bad and torn.cursor == 1 and torn.rejected == 2,
            "torn or bad-checksum data advanced replay")

    # Gap: seq 3 waits until seq 2 fills the range.
    gap_identity, gap = fresh_replica("fault-gap")
    gap.receive_segment(local_segments["00000003-resolution.pkj"])
    gap_before = {"cursor": gap.cursor, "pending_sequences": sorted(gap.pending), "effects": dict(gap.effects)}
    require(gap.cursor == 1 and 3 in gap.pending, "out-of-order resolution did not wait at the gap")
    gap.receive_segment(row)
    gap_after = {"cursor": gap.cursor, "pending_sequences": sorted(gap.pending), "effects": dict(gap.effects)}
    require(gap.cursor == 3 and gap.effects["row"] == 1 and gap.effects["resolve"] == 1,
            "filling the gap did not apply row and resolution once")

    # Restart: checkpoint the row, restore a new peer, then replay row and resolution.
    restart_identity, restart = fresh_replica("fault-restart-before")
    restart.receive_segment(row)
    restart_checkpoint = restart.checkpoint()
    restart_checkpoint_info = {"coverage": json.loads(restart_checkpoint)["state"]["coverage"],
                               "sha256_full_bytes": sha256(restart_checkpoint)}
    restarted_identity = carrier.IdentityPeer("fault-restart-after")
    restarted = carrier.Replica(restarted_identity)
    restarted.load_checkpoint(restart_checkpoint)
    restarted.receive_segment(row)
    restarted.receive_segment(local_segments["00000003-resolution.pkj"])
    restarted.receive_segment(local_segments["00000003-resolution.pkj"])
    restart_result = {"checkpoint": restart_checkpoint_info, "effects": dict(restarted.effects),
                      "cursor": restarted.cursor, "duplicates": restarted.duplicates,
                      "pending_resolution": SOURCE_ID_B in restarted_identity.pending_resolutions,
                      "applied_resolution": SOURCE_ID_B in restarted_identity.resolutions}
    require(restarted.effects["row"] == 1 and restarted.effects["resolve"] == 1 and restarted.cursor == 3,
            "restart replay did not preserve exactly-once row and resolution effects")
    require(restarted.duplicates >= 2, "restart did not classify replayed operations as duplicates")

    return {
        "disposable_local_copy": str(local_copy_dir),
        "copied_log_files": copies,
        "copied_checkpoint": cp_copy,
        "faults": {
            "duplicate": duplicate_result,
            "torn_part_and_bad_checksum": checksum_result,
            "gap": {"before_missing_segment": gap_before, "after_gap_filled": gap_after},
            "restart": restart_result,
        },
        "pass": True,
        "note": "Fault matrix consumed disposable local copies under carrier/icloud/evidence; no test-vault log bytes were edited.",
    }


STEPS: dict[str, Callable[..., dict[str, Any]]] = {
    "fixture": fixture_step,
    "placeholder": placeholder_step,
    "replace-placeholder": replace_placeholder_step,
    "duplicate-resolution": duplicate_resolution_step,
    "path-reuse": path_reuse_step,
    "feature-log": feature_log_step,
    "replay-faults": replay_faults_step,
}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "scan-child":
        if len(argv) < 3:
            print(json.dumps({"error": "usage: scan-child VAULT RELATIVE_PATH..."}))
            return 2
        return scan_child(argv[1], argv[2:])

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step", choices=["all", *STEPS], default="all",
                        help="run all single-Mac steps or one resumable step")
    parser.add_argument("--attempt", type=int, default=1,
                        help="immutable evidence attempt number (use a new number after a failed attempt)")
    args = parser.parse_args(argv)
    if args.attempt < 1:
        parser.error("--attempt must be >= 1")

    # This is the only iCloud path the script ever creates or inspects.
    marker = prepare_test_root()
    common = load_common()
    carrier = load_carrier()
    state = read_state(marker)
    run_steps = list(STEPS) if args.step == "all" else [args.step]
    for step in run_steps:
        state, _result = run_step(step, args.attempt, common, carrier, marker, state, STEPS[step])
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except HarnessError as exc:
        print(f"icloud12: {exc}", file=sys.stderr)
        raise SystemExit(2)
