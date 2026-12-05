#!/usr/bin/env python3
"""Focused PKF 0.12 property codec checks and checked vector writer."""
import base64
import hashlib
import json
import unicodedata
from decimal import Decimal, getcontext
from pathlib import Path

import props12 as P

HERE = Path(__file__).resolve().parent
PASS = 0
FAIL = []
VECTORS = []


def check(condition, label):
    global PASS
    if condition:
        PASS += 1
    else:
        FAIL.append(label)


def raw_bytes(value):
    return value if isinstance(value, bytes) else value.encode("utf-8")


def raw_input(value):
    if isinstance(value, bytes):
        return {"base64": base64.b64encode(value).decode("ascii")}
    return {"text": value}


def diagnostics(header):
    return [[code, detail] for code, detail in header.diagnostics]


def vector(name, value, branch, canonical=None, body=None, *, path=None, file_error=None, note=None):
    data = raw_bytes(value)
    h = P.parse(data)
    if branch in ("readable-header", "no-header"):
        check(h.ok, name + ": readable")
        check(h.present == (branch == "readable-header"), name + ": header branch")
        got_canonical = P.canonical_json(h.props)
        got_body = P.normalise_body(h.body)
        check(got_canonical == canonical, name + ": canonical JSON")
        check(got_body == body, name + ": normalized body")
        content = hashlib.sha256((canonical + "\n" + body).encode("utf-8")).hexdigest()
        check(P.semantic_content_hash(data) == content, name + ": semantic content hash")
        check(h.file_reason == file_error, name + ": file reason")
    else:
        content = hashlib.sha256(data).hexdigest()
        check(P.semantic_content_hash(data) == content, name + ": raw byte fallback")
        check(h.file_reason == file_error, name + ": file reason")
    byte_digest = hashlib.sha256(data).hexdigest()
    check(P.byte_hash(data) == byte_digest, name + ": byte hash")
    record = {
        "id": name,
        "input": raw_input(value),
        "branch": branch,
        "diagnostics": diagnostics(h),
        "canonical_json": canonical,
        "normalized_body": body,
        "semantic_content_hash": content,
        "byte_precondition": {"byte_hash": byte_digest},
    }
    if file_error is not None:
        record["file_error"] = file_error
    if path is not None:
        revision = P.semantic_revision(path, content)
        expected_revision = hashlib.sha256(
            unicodedata.normalize("NFC", path).encode("utf-8") + b"\n" + content.encode("ascii")
        ).hexdigest()
        check(revision == expected_revision, name + ": semantic revision")
        record["path"] = path
        record["semantic_revision"] = revision
    if note is not None:
        record["note"] = note
    VECTORS.append(record)
    return record


def main():
    # Canonical spellings are fixed by coefficient/exponent arithmetic, including with a tiny context.
    spellings = {
        "-0.00": "0",
        "017": "17",
        "0x1F": "31",
        "0o17": "15",
        "12.50": "12.5",
        "1e-6": "0.000001",
        "1e-7": "1e-7",
        "1e20": "100000000000000000000",
        "1e21": "1e+21",
        "1e100000000000000000000": "1e+100000000000000000000",
        "1e-100000000000000000000": "1e-100000000000000000000",
        "123456789012345678901234567890": "1.2345678901234567890123456789e+29",
        "123456789012345678901234567891": "1.23456789012345678901234567891e+29",
    }
    prior_precision = getcontext().prec
    try:
        getcontext().prec = 3
        for source, expected in spellings.items():
            check(P.es_number(P.resolve_plain(source)) == expected, "exact number " + source)
        long_exponent = "9" * 4301
        check(P.es_number(P.resolve_plain("1e" + long_exponent)) == "1e+" + long_exponent,
              "exponent spelling beyond Python integer string limit")
        huge_source = "1e100000000000000000000"
        huge_written = P.write("---\nn: 0\n---\n", set={"n": P.resolve_plain(huge_source)})
        check(huge_written == '---\n"n": "1e+100000000000000000000"\n---\n',
              "non-portable arbitrary exponent writes as exact quoted text")
        n_a = P.resolve_plain("123456789012345678901234567890")
        n_b = P.resolve_plain("123456789012345678901234567891")
        check(P._non_portable(n_a), "long exact decimal classified non-portable")
        check(P.canonical_json(n_a) != P.canonical_json(n_b), "distinct long decimals remain distinct")
        check(P.canonical_json(P.resolve_plain("12.50")) == P.canonical_json(P.resolve_plain("12.5")),
              "equivalent decimals canonicalize equally")
    finally:
        getcontext().prec = prior_precision

    # A byte-only rewrite leaves the semantic hash; changing a value changes it.
    format_a = "---\namount: 12.50 # retained by the reader\n---\n\nBody.\n\n"
    format_b = "---\r\namount: 12.5\r\n---\r\nBody.\r\n"
    meaning_change = "---\namount: 12.51\n---\nBody.\n"
    r_a = vector("format-only-a", format_a, "readable-header", '{"amount":12.5}', "Body.\n",
                 path="notes/Amount.md")
    r_b = vector("format-only-b", format_b, "readable-header", '{"amount":12.5}', "Body.\n",
                 path="notes/Amount.md")
    r_changed = vector("meaning-change", meaning_change, "readable-header", '{"amount":12.51}', "Body.\n")
    check(r_a["semantic_content_hash"] == r_b["semantic_content_hash"], "byte-only formatting change keeps content hash")
    check(r_a["byte_precondition"]["byte_hash"] != r_b["byte_precondition"]["byte_hash"],
          "byte-only formatting change changes byte precondition")
    check(r_a["semantic_content_hash"] != r_changed["semantic_content_hash"], "meaning change changes content hash")

    # Hand-checked canonical number preimages and source-scale/exponent edge cases.
    vector("equivalent-decimal-a", "---\nn: 12.50\n---\n", "readable-header", '{"n":12.5}', "")
    vector("equivalent-decimal-b", "---\nn: 12.5\n---\n", "readable-header", '{"n":12.5}', "")
    vector("exact-decimal-long-a", "---\nn: 123456789012345678901234567890\n---\n", "readable-header",
           '{"n":1.2345678901234567890123456789e+29}', "")
    vector("exact-decimal-long-b", "---\nn: 123456789012345678901234567891\n---\n", "readable-header",
           '{"n":1.23456789012345678901234567891e+29}', "")
    huge_positive = vector("exact-exponent-positive-outside-decimal-range",
                           "---\nn: 1e100000000000000000000\n---\n", "readable-header",
                           '{"n":1e+100000000000000000000}', "")
    huge_negative = vector("exact-exponent-negative-outside-decimal-range",
                           "---\nn: 1e-100000000000000000000\n---\n", "readable-header",
                           '{"n":1e-100000000000000000000}', "")
    check([d[0] for d in huge_positive["diagnostics"]] == ["number-not-portable"],
          "huge positive exponent remains parsed and is marked non-portable")
    check([d[0] for d in huge_negative["diagnostics"]] == ["number-not-portable"],
          "huge negative exponent remains parsed and is marked non-portable")
    vector("number-prefix-and-exponent-boundaries",
           "---\nn: [-0.00, 017, 0x1F, 0o17, 1e-6, 1e-7, 1e20, 1e21]\n---\n",
           "readable-header", '{"n":[0,17,31,15,0.000001,1e-7,100000000000000000000,1e+21]}', "")
    vector("signed-prefixed-integers-remain-text", "---\nn: [-0x1F, +0o17]\n---\n", "readable-header",
           '{"n":["-0x1F","+0o17"]}', "")

    # Canonical key ordering is UTF-16 code-unit order, not Unicode scalar/code-point order.
    vector("utf16-key-order", "---\n🎉: 2\n！: 1\n---\n", "readable-header", '{"🎉":2,"！":1}', "")
    numeric_keys = vector("key-numeric-projection",
                          "---\n1: integer\n1.20: decimal\ntrue: bool\nnull: nil\n---\n",
                          "readable-header", '{"":"nil","1":"integer","1.2":"decimal","true":"bool"}', "")
    check([d[0] for d in numeric_keys["diagnostics"]] == ["key-not-text"] * 4,
          "numeric keys report key-not-text while preserving exact spelling")
    projected_duplicate = vector("key-numeric-projected-duplicate", "---\n1: first\n1.0: second\n---\n", "raw-bytes")
    check([d[0] for d in projected_duplicate["diagnostics"]].count("duplicate-key") == 1,
          "numeric keys duplicate after exact decimal projection")

    # Body normalization only folds line endings and trims blank edge lines.
    body_input = "---\nx: true\n---\r\n \t\r\n\r\nAlpha\rBeta\r\n\t \r\n"
    vector("body-normalization", body_input, "readable-header", '{"x":true}', "Alpha\nBeta\n")
    vector("no-header-body-branch", "\r\n  body\r\n\t\r\n", "no-header", "{}", "  body\n")

    # Unsupported node values use a tag, while an equal-looking supported string is ordinary JSON text.
    tagged = "---\nv: !!str x # final comment\n---\n"
    text = "---\nv: '!!str x'\n---\n"
    tagged_row = vector("unsupported-tag-vs-text", tagged, "readable-header",
                        '{"v":{"$unsupported":"!!str x"}}', "")
    text_row = vector("supported-text-vs-tag", text, "readable-header", '{"v":"!!str x"}', "")
    check(tagged_row["semantic_content_hash"] != text_row["semantic_content_hash"], "tagged value cannot collide with text")
    vector("unsupported-block-item-source", "---\nitems:\n  - !!str foo # final comment\n---\n", "readable-header",
           '{"items":[{"$unsupported":"!!str foo"}]}', "")
    vector("unsupported-block-source-comments",
           "---\nx:\n  map:\n    inner: !tag value\n    # internal comment\n    other: 1 # final comment\n---\n",
           "readable-header",
           '{"x":{"$unsupported":"map:\\n    inner: !tag value\\n    # internal comment\\n    other: 1"}}', "")
    vector("unsupported-multiline-flow-source", "---\nitems: [a,\n  [b, c]]\n---\n", "readable-header",
           '{"items":{"$unsupported":"[a,\\n  [b, c]]"}}', "")
    vector("unsupported-multiline-flow-comment-source",
           "---\nitems: [a, # internal flow comment\n  [b, c]] # final comment\n---\n", "readable-header",
           '{"items":{"$unsupported":"[a, # internal flow comment\\n  [b, c]]"}}', "")

    # Unreadable headers hash the exact original bytes; UTF-8 failure is a file-level reason only.
    duplicate_a = "---\nx: 1\nx: 2\n---\nBody\n"
    duplicate_b = "---\nx: 1\nx: 3\n---\nBody\n"
    dupe_a = vector("duplicate-key-raw-a", duplicate_a, "raw-bytes", path="notes/Duplicate.md")
    dupe_b = vector("duplicate-key-raw-b", duplicate_b, "raw-bytes", path="notes/Duplicate.md")
    check(dupe_a["semantic_content_hash"] != dupe_b["semantic_content_hash"], "different duplicate bytes hash differently")
    malformed = vector("malformed-yaml-raw", "---\n- a\n---\nbody\n", "raw-bytes")
    check([d[0] for d in malformed["diagnostics"]] == ["invalid-header"], "malformed YAML reports invalid-header")
    invalid_scalar = vector("invalid-unicode-scalar-raw", '---\nv: "\\uD800"\n---\n', "raw-bytes")
    check([d[0] for d in invalid_scalar["diagnostics"]] == ["invalid-header"], "surrogate escape is unreadable YAML")
    invalid_utf8 = vector("invalid-utf8-raw", b"\xff\x00", "raw-bytes", file_error="invalid-utf8")
    check(invalid_utf8["diagnostics"] == [], "invalid UTF-8 reason remains outside closed header diagnostics")

    # A path is part of the semantic revision after NFC normalization, not the content hash.
    path_a = vector("path-nfc-composed", "---\nx: 1\n---\n", "readable-header", '{"x":1}', "",
                    path="notes/Å.md")
    path_b = vector("path-nfc-decomposed", "---\nx: 1\n---\n", "readable-header", '{"x":1}', "",
                    path="notes/A\u030a.md")
    path_c = vector("path-different", "---\nx: 1\n---\n", "readable-header", '{"x":1}', "",
                    path="notes/B.md")
    check(path_a["semantic_content_hash"] == path_b["semantic_content_hash"] == path_c["semantic_content_hash"],
          "path changes do not change semantic content hash")
    check(path_a["semantic_revision"] == path_b["semantic_revision"], "NFC-equivalent paths share semantic revision")
    check(path_a["semantic_revision"] != path_c["semantic_revision"], "different path changes semantic revision")

    # A narrow edit must keep every non-target byte, including CRLF, comments and the body.
    write_input = ('---\r\n# keep\r\nchanged: 1\r\nuntouched: "yes" # untouched\r\n'
                   '---\r\n\r\nBody.\r\n')
    expected_written = ('---\r\n# keep\r\nchanged: 2\r\nuntouched: "yes" # untouched\r\n'
                        '---\r\n\r\nBody.\r\n')
    actual_written = P.write(write_input, set={"changed": Decimal(2)})
    check(actual_written.encode("utf-8") == expected_written.encode("utf-8"), "edit keeps untouched bytes")
    written_bytes = expected_written.encode("utf-8")
    written_content = hashlib.sha256('{"changed":2,"untouched":"yes"}\nBody.\n'.encode("utf-8")).hexdigest()
    write_vector = {
        "id": "edit-preserves-untouched-bytes",
        "input": {"text": write_input},
        "set": {"changed": 2},
        "expected_text": expected_written,
        "expected_written_byte_hash": hashlib.sha256(written_bytes).hexdigest(),
        "expected_written_semantic_content_hash": written_content,
        "untouched_byte_slices": ["# keep\r\n", 'untouched: "yes" # untouched\r\n', "---\r\n\r\nBody.\r\n"],
    }
    check(P.semantic_content_hash(expected_written) == written_content, "edited semantic content hash")
    check(P.byte_precondition(write_input, {"host_token": "fixture-instance"}) == {
        "byte_hash": hashlib.sha256(write_input.encode("utf-8")).hexdigest(),
        "file_instance": {"host_token": "fixture-instance"},
    }, "byte precondition carries exact bytes and host instance")

    output = {
        "format": "pkf-0.12 property vectors",
        "version": 1,
        "hash_terms": {"semantic_content_hash": "meaning of parsed content", "byte_precondition": "exact input bytes plus host instance evidence when available"},
        "cases": VECTORS,
        "writes": [write_vector],
    }
    (HERE / "vectors.json").write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"focused checks: {PASS} passed, {len(FAIL)} failed; vectors: {len(VECTORS)} cases + 1 write")
    print(f"vectors written: {HERE / 'vectors.json'}")
    for label in FAIL:
        print("FAIL:", label)
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
