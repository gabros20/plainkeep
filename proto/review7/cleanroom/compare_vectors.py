#!/usr/bin/env python3
"""Compare the approved W4 vector file against the clean-room codec.

Run only after W4 or Sol confirms that the exact shared vector file has been
published. The script reads that one file and reports field-level differences.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

from independent_codec import read_file, semantic_revision, sha256, write_scalar_properties


VECTOR_PATH = Path("/Users/tamas/Documents/Personal/Projects/plainkeep/proto/review7/props/vectors.json")


def decode_input(case: dict[str, Any]) -> bytes:
    payload = case["input"]
    if "text" in payload:
        return payload["text"].encode("utf-8", "strict")
    if "base64" in payload:
        return base64.b64decode(payload["base64"], validate=True)
    raise ValueError("case input must contain text or base64")


def branch_of(result: Any) -> str:
    if not result.readable:
        return "raw-bytes"
    return "readable-header" if result.has_header else "no-header"


def actual_diagnostic_pairs(result: Any) -> list[list[Any]]:
    return [[code, detail] for code, detail in result.diagnostics]


def compare_case(case: dict[str, Any]) -> dict[str, Any]:
    raw = decode_input(case)
    result = read_file(raw)
    expected_branch = case.get("branch")
    actual_branch = branch_of(result)
    mismatches: list[dict[str, Any]] = []

    def check(field: str, expected: Any, actual: Any) -> None:
        if expected != actual:
            mismatches.append({"field": field, "expected": expected, "actual": actual})

    # Compare the canonical payload before comparing its digest.
    check("branch", expected_branch, actual_branch)
    check("diagnostics", case.get("diagnostics", []), actual_diagnostic_pairs(result))
    expected_json = case.get("canonical_json")
    actual_json = result.canonical_json.decode("utf-8") if result.canonical_json is not None else None
    check("canonical_json", expected_json, actual_json)
    expected_body = case.get("normalized_body")
    actual_body = result.normalized_body.decode("utf-8") if result.normalized_body is not None else None
    check("normalized_body", expected_body, actual_body)
    if expected_json is not None and expected_body is not None and result.canonical_bytes is not None:
        expected_canonical_bytes = expected_json.encode("utf-8") + b"\n" + expected_body.encode("utf-8")
        check("canonical_bytes", expected_canonical_bytes.hex(), result.canonical_bytes.hex())

    check("semantic_content_hash", case.get("semantic_content_hash"), result.content_hash)
    expected_byte_hash = case.get("byte_precondition", {}).get("byte_hash")
    check("byte_precondition.byte_hash", expected_byte_hash, result.byte_hash)
    if "file_error" in case:
        check("file_error", case["file_error"], result.file_error)
    if case.get("path") is not None and case.get("semantic_revision") is not None:
        check("semantic_revision", case["semantic_revision"], semantic_revision(case["path"], result.content_hash))

    return {"id": case["id"], "pass": not mismatches, "mismatches": mismatches}


def compare_write_case(case: dict[str, Any]) -> dict[str, Any]:
    raw = decode_input(case)
    mismatches: list[dict[str, Any]] = []

    def check(field: str, expected: Any, actual: Any) -> None:
        if expected != actual:
            mismatches.append({"field": field, "expected": expected, "actual": actual})

    try:
        written = write_scalar_properties(raw, case["set"])
    except Exception as exc:
        return {"id": case["id"], "pass": False, "mismatches": [{"field": "write", "expected": case.get("expected_text"), "actual": f"{type(exc).__name__}: {exc}"}]}

    check("expected_text", case["expected_text"], written.decode("utf-8"))
    check("expected_written_byte_hash", case["expected_written_byte_hash"], sha256(written))
    post_write = read_file(written)
    check("expected_written_semantic_content_hash", case["expected_written_semantic_content_hash"], post_write.content_hash)
    for index, untouched in enumerate(case.get("untouched_byte_slices", [])):
        check(f"untouched_byte_slices[{index}]", True, untouched.encode("utf-8") in written)
    return {"id": case["id"], "pass": not mismatches, "mismatches": mismatches}


def main() -> int:
    document = json.loads(VECTOR_PATH.read_text(encoding="utf-8"))
    hash_results = [compare_case(case) for case in document["cases"]]
    write_results = [compare_write_case(case) for case in document.get("writes", [])]
    all_results = hash_results + write_results
    failures = [row for row in all_results if not row["pass"]]
    print(json.dumps({
        "vector_path": str(VECTOR_PATH),
        "hash_cases_total": len(hash_results),
        "hash_cases_passed": sum(row["pass"] for row in hash_results),
        "write_cases_total": len(write_results),
        "write_cases_passed": sum(row["pass"] for row in write_results),
        "total": len(all_results),
        "passed": len(all_results) - len(failures),
        "failed": len(failures),
        "cases": all_results,
    }, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

