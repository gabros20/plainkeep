#!/usr/bin/env python3
"""Write vectors/codec.json: inputs and the canonical bytes, hash and row JSON every implementation
must produce. Inputs that must be rejected carry "error": true. Review changes by diff."""
import json
from pathlib import Path

import codec

H = "---\ntype: note\nid: pk_1\n"
CASES = [
    ("minimal", H + "---\n\n# Hello\n"),
    ("key order is fixed, not the file's",
     "---\nzeta: 1\ncreated: 2026-11-25\ntitle: T\nid: pk_1\ntype: note\nkind: fact\n---\nBody\n"),
    ("large integers stay exact", H + "a: 9007199254740992\nb: 9007199254740993\nc: 123456789012345678901234567890\n---\n"),
    ("decimals are normalised as text, never through a float",
     H + "price: 1290.50\npi: 3.14159265358979323846264338327950288\nneg: -0.0\nz: 10.000\n---\n"),
    ("quoted numbers stay text", H + 'zip: "01234"\nyear: "1984"\ncode: 01234\n---\n'),
    ("forms YAML reads as numbers are PKF text and get quoted", H + "e: 1e3\nh: 0x1F\np: +5\nd: .5\n---\n"),
    ("booleans and their look-alikes", H + "a: true\nb: False\nc: yes\nd: 'no'\ne: on\n---\n"),
    ("null and empty", H + "a:\nb: ~\nc: null\nd: []\ne: \"\"\n---\n"),
    ("block list becomes a flow list", H + "tags:\n  - b\n  - a\n  - \"[[x]]\"\n---\n"),
    ("links are quoted; a bare wikilink is read as text", H + "up: [[parent]]\nrel: \"[[a|label]]\"\n---\n"),
    ("dates and datetimes are written bare", H + 'd: "2026-11-25"\nt: 2026-11-25T08:12\nz: "2026-11-25T08:12:00Z"\n---\n'),
    ("strings needing quotes", H + 'u: "https://x.com/a?b=1#c"\nc: "a: b"\nh: "#tag"\ns: " lead"\nq: \'it\'\'s\'\n---\n'),
    ("unicode is kept exactly (no normalisation)", H + "nfc: \u00e9t\u00e9\nnfd: e\u0301te\u0301\nemoji: \U0001F9EA\n---\n"),
    ("multiline text is a JSON escape", H + 'm: "line one\\nline two\\ttab"\n---\n'),
    ("comments in the header are not part of the record", H + "# a comment\na: 1 # trailing\n---\n"),
    ("body: CRLF, BOM, leading blank lines and trailing newlines are normalised; the rest is verbatim",
     "\ufeff---\r\ntype: note\r\nid: pk_1\r\n---\r\n\r\n\r\n# T\r\n\r\ntext  \r\n\ttab\r\n\r\n\r\n"),
    ("empty body", H + "---\n"),
    ("error: no header", "# just text\n"),
    ("error: nested map", H + "meta:\n  a: 1\n---\n"),
    ("error: duplicate key", H + "a: 1\na: 2\n---\n"),
    ("error: nested list", H + "a: [[1, 2], 3]\n---\n"),
    ("error: bad key", H + "Created at: 2026-11-25\n---\n"),
    ("error: unclosed header", H + "a: 1\n"),
    ("error: bad double-quoted escape", H + 'a: "\\x41"\n---\n'),
    # PKF 0.4 §6.1 characters, from the Rust differential run (proto/rust/new-vectors.json): results must not
    # depend on a Unicode version or a regex flavour.
    ("whitespace is space and tab only: no-break spaces are kept", H + "a: \u00a0x\u00a0\nb: \tx\t\n---\n"),
    ("a byte-order mark inside a value is an ordinary character", H + "a: \ufeffx\n---\n"),
    ("digits are 0-9: other digits make no date or number", H + 'd: "\u0662\u0660\u0662\u0666-\u0661\u0661-\u0662\u0665"\nn: \uff11\uff12\n---\n'),
    ("case-insensitive forms are ASCII: a long s is not yes", H + "a: ye\u017f\nb: YES\n---\n"),
    ("a surrogate pair escape is one character", H + 'a: "\\ud83e\\uddea"\n---\n'),
    ("DEL is escaped in the canonical form", H + 'a: "x\\u007fy"\n---\n'),
    ("error: a raw control character in a header line", H + "a: x\x1fy\n---\n"),
    ("error: a lone carriage return in a header line", H + "a: x\ry\n---\n"),
    ("error: an escape that yields a lone surrogate", H + 'a: "\\ud800"\n---\n'),
    ("error: a list item ending in a backslash", H + 'a: ["x\\]\n---\n'),
]


def main():
    out = []
    for name, src in CASES:
        case = {"name": name, "input": src}
        try:
            h, b = codec.parse(src)
            can = codec.canonical(h, b)
            case.update(canonical=can, hash=codec.content_hash(h, b), row_header=codec.to_json(h),
                         idempotent=codec.canonical(*codec.parse(can)) == can,
                         row_round_trip=codec.canonical(codec.from_json(codec.to_json(h)), b) == can)
        except codec.CodecError as e:
            case.update(error=True, reason=str(e))
        out.append(case)
    p = Path(__file__).parent / "vectors" / "codec.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for c in out:
        flag = "ERR " if c.get("error") else ("ok  " if c["idempotent"] and c["row_round_trip"] else "FAIL")
        print(flag, c["name"])


if __name__ == "__main__":
    main()
