#!/usr/bin/env python3
"""Hand-picked vector candidates for the places where implementations disagree or the Python reference
itself misbehaves. Expected values come from proto/kernel/codec.py (the reference); `js` and `rust` say
whether the JavaScript port / the Rust port reproduce them. Writes ../new-vectors.json.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
K = HERE.parents[1] / "kernel"
sys.path.insert(0, str(K))
import codec  # noqa: E402

H = "---\ntype: note\nid: pk_1\n"
CASES = [
    ("whitespace: U+001F is stripped by Python str.strip but not by JavaScript trim()", H + "a: \x1fx\n---\n"),
    ("whitespace: U+FEFF is not whitespace in Python but is stripped by JavaScript trim()", H + "a: \ufeffx\n---\n"),
    ("whitespace: a no-break space around a value is stripped", H + "a: \u00a0x\u00a0\n---\n"),
    ("digits: Python's \\d matches Arabic-Indic digits, so this datetime is written bare; JavaScript's \\d does not and quotes it",
     H + 'd: "\u0662\u0660\u0662\u0666-\u0661\u0661-\u0662\u0665T\u0660\u0668:\u0661\u0662"\n---\n'),
    ("digits: a datetime of Unicode-16 digits (Garay) is quoted under Unicode 15 and bare under 16: version-dependent",
     H + 'd: "\U00010D40\U00010D41\U00010D42\U00010D43-\U00010D40\U00010D41-\U00010D40\U00010D41T\U00010D40\U00010D41:\U00010D40\U00010D41"\n---\n'),
    ("re.I folding: dotless i matches 'i' in Python's .inf, not in JavaScript's non-unicode /i", H + 'a: ".\u0131nf"\n---\n'),
    ("re.I folding: long s matches 's' in 'yes'", H + 'a: "ye\u017f"\n---\n'),
    ("lone surrogate escape: Python parses it and fails when encoding, so the record is rejected", H + 'a: "\\ud800"\n---\n'),
    ("surrogate pair escape is one astral character", H + 'a: "\\ud83e\\uddea"\n---\n'),
    ("trailing backslash inside a double-quoted list item: the reference raises IndexError, not CodecError", H + 'a: ["x\\]\n---\n'),
    ("NUL in a body is kept", H + "---\n".replace("---\n", "") + "---\n\nx\u0000y\n"),
    ("a header comment line and a blank line are skipped", H + "# c\n\na: 1\n---\n"),
]


def py_expect(src):
    try:
        h, b = codec.parse(src)
        can = codec.canonical(h, b)
        can.encode()
        return {"canonical": can, "hash": codec.content_hash(h, b), "row_header": codec.to_json(h)}
    except Exception as e:  # noqa: BLE001
        return {"error": True, "reason": f"{type(e).__name__}: {e}"[:120]}


def run_js(cases):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(cases, f)
    r = subprocess.run(["node", str(K / "codec.mjs"), f.name], capture_output=True, text=True)
    bad = {ln.split(" ", 2)[1] if False else ln for ln in r.stdout.splitlines() if ln.startswith("MISMATCH")}
    return r, bad


def main():
    out = []
    for name, src in CASES:
        v = {"name": name, "input": src}
        v.update(py_expect(src))
        out.append(v)
    # JavaScript: one vector at a time (the CLI stops on a non-CodecError)
    for v in out:
        r = subprocess.run(["node", str(K / "codec.mjs"), "/dev/stdin"], input=json.dumps([v]), capture_output=True, text=True)
        v["js_reproduces"] = r.returncode == 0
    rust = subprocess.run([str(HERE.parent / "target/release/pkf-diff"), "--help"], capture_output=True)
    (HERE.parent / "new-vectors.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for v in out:
        print(("js ok  " if v["js_reproduces"] else "js DIFF"), v["name"][:100], "| python:", "error " + v["reason"][:40] if v.get("error") else "accepted")


if __name__ == "__main__":
    main()
