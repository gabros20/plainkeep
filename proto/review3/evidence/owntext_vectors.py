"""Own-text test vectors. Expected texts are written by hand from the rule in owntext.py's docstring;
`python3 -B owntext_vectors.py` writes owntext_vectors.json (with the selector hashes) for the spec."""
import hashlib
import json
import os

# (name, body, fragment, expected own text or None, note)
VECTORS = [
    ("nested-1", "# A\na1\n## B\nb1\n### C\nc1\n## D\nd1\n", "A", "a1", "child sections are not own text"),
    ("nested-2", "# A\na1\n## B\nb1\n### C\nc1\n## D\nd1\n", "B", "b1", ""),
    ("nested-3", "# A\na1\n## B\nb1\n### C\nc1\n## D\nd1\n", "C", "c1", ""),
    ("codex-d9", "## Findings\nThe rate rose 4%.\n\n### Method\nSurvey of 200.\n", "Findings", "The rate rose 4%.",
     "0.6 prototype included '### Method' (descendants); PKF 0.6 §15 did not"),
    ("duplicate-first", "## Notes\nfirst\n## Other\nx\n## Notes\nsecond\n", "Notes", "first",
     "first match; checkers disambiguate duplicates by selector"),
    ("heading-path", "# Part 1\n## Notes\none\n# Part 2\n## Notes\ntwo\n", "Part 2#Notes", "two", "Obsidian heading path"),
    ("heading-path-subseq", "# A\n## B\n### C\nc\n# X\n### C\nxc\n", "A#C", "c", "path segments are a subsequence of ancestors"),
    ("heading-path-2", "# A\n## B\n### C\nc\n# X\n### C\nxc\n", "X#C", "xc", ""),
    ("fence-hash-lines", "## Code\n```python\n# comment\n## not heading\n```\nafter\n## Next\nn\n", "Code",
     "```python\n# comment\n## not heading\n```\nafter", "'#' lines in a fence are text"),
    ("fence-tilde-long", "## T\n~~~~\n```\n# x\n~~~\n~~~~~\nz\n## U\n", "T", "~~~~\n```\n# x\n~~~\n~~~~~\nz",
     "a shorter closer does not close; a longer one does"),
    ("fence-backtick-info", "## I\n``` a`b\n# real heading\nq\n", "I", "``` a`b",
     "a backtick fence whose info has a backtick is not a fence"),
    ("fence-backtick-info-2", "## I\n``` a`b\n# real heading\nq\n", "real heading", "q", ""),
    ("fence-unclosed", "## U\n```\n# x\n\n\n", "U", "```\n# x", "unclosed fence runs to the end; trailing empty lines go"),
    ("fence-blank-runs", "## F\n```\na\n\n\nb\n```\n", "F", "```\na\n\n\nb\n```", "empty-line runs inside a fence are kept"),
    ("crlf", "## A\r\nline one  \r\nline two\r\n", "A", "line one\nline two", ""),
    ("lone-cr", "## A\rx\ry", "A", "x\ny", ""),
    ("nfd-text", "## Notes\ncrème brûlée\n", "Notes", "crème brûlée", "NFC"),
    ("nfd-heading", "## Café\nx\n", "Café", "x", "heading text matched after NFC"),
    ("case-space-heading", "##   Key   Points  \nx\n", "key points", "x", "matching folds case and spaces"),
    ("trailing-ws", "## W\na \t\nb\t\n", "W", "a\nb", ""),
    ("hard-break-spaces", "## H\nroses are red  \nviolets\n", "H", "roses are red\nviolets",
     "two-space hard break is not kept (same hash as a soft break)"),
    ("hard-break-backslash", "## H\nroses are red\\\nviolets\n", "H", "roses are red\\\nviolets", "backslash break is text"),
    ("blank-runs", "## B\n\n\na\n\n\n\nb\n\n", "B", "a\n\nb", "empty-line runs outside fences become one"),
    ("anchors-stripped", "## P\nfirst para ^abc123\n\nsecond\n^def\n\n- item\n", "P", "first para\n\nsecond\n\n- item",
     "block anchors are identity, not text"),
    ("anchor-block-tail", "## P\nfirst para ^abc123\n\nsecond\n^def\n\n- item\n", "^abc123", "first para", ""),
    ("anchor-block-own-line", "## P\nfirst para ^abc123\n\nsecond\n^def\n\n- item\n", "^def", "second", ""),
    ("anchor-block-after-blank", "## P\n| a | b |\n| 1 | 2 |\n\n^tbl\n", "^tbl", "| a | b |\n| 1 | 2 |",
     "an id line may follow one empty line (tables, quotes)"),
    ("anchor-multiline-block", "## P\nline one\nline two ^blk\n", "^blk", "line one\nline two", ""),
    ("anchor-in-fence", "## Q\n```\nx ^notanchor\n```\n", "Q", "```\nx ^notanchor\n```", "no anchors in fences"),
    ("anchor-in-fence-none", "## Q\n```\nx ^notanchor\n```\n", "^notanchor", None, ""),
    ("transcript-anchors", "## Transcript\n- [00:01:12] **Anna:** It rose. ^t0072\n- [00:01:20] Then fell. ^t0080\n",
     "Transcript", "- [00:01:12] **Anna:** It rose.\n- [00:01:20] Then fell.", "re-anchoring a transcript does not drift"),
    ("atx-edges-root", "#tag line\n#\tTabbed\n####### seven\n    # indented code\n\t# tab code\n # one space\n"
     "## closing ##\n### foo#\n#### \\#esc ##\n", "", "#tag line", "root own text = before the first heading"),
    ("atx-edges-tab", "#tag line\n#\tTabbed\n####### seven\n    # indented code\n\t# tab code\n # one space\n"
     "## closing ##\n### foo#\n#### \\#esc ##\n", "Tabbed", "####### seven\n    # indented code\n\t# tab code",
     "7 hashes, 4 spaces and a tab are not headings"),
    ("atx-closing", "## closing ##\nc\n### foo#\nf\n", "closing", "c", "closing sequence removed"),
    ("atx-no-closing", "## closing ##\nc\n### foo#\nf\n", "foo", "f",
     "'#' without a space before is heading text; in a fragment '#' separates a path, so it matches as a space"),
    ("atx-empty", "##\nbody\n", "", "", "root is empty"),
    ("setext-not-heading", "Title\n=====\ntext\n## Real\nr\n", "", "Title\n=====\ntext", "setext is not a section heading"),
    ("containers-not-heading", "> # quoted\n- # listed\n## R\nr\n", "", "> # quoted\n- # listed",
     "no headings inside block quotes or list markers"),
    ("missing", "## A\nx\n", "B", None, "no such heading"),
]


def build():
    out = []
    for name, body, frag, want, note in VECTORS:
        out.append({"name": name, "body": body, "fragment": frag, "own_text": want,
                    "sel": None if want is None else hashlib.sha256(want.encode()).hexdigest()[:16], "note": note})
    return out


if __name__ == "__main__":
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "owntext_vectors.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(build(), f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"wrote {len(VECTORS)} vectors to {path}")
