"""Heading-path chunk index: selectors agree with the PKF own-text vectors; spans, paths, offsets.

Run: python3 -B test_chunks.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chunker  # noqa: E402
import owntext  # noqa: E402

OUT = {}


def test_selectors_match_owntext_vectors():
    V = json.load(open(os.path.join(HERE, "owntext_vectors.json"), encoding="utf-8"))
    checked, missing = 0, []
    for v in V:
        frag = v["fragment"]
        if frag.startswith("^") or v["own_text"] is None:
            continue                       # block anchors are not chunks
        sels = {c["selector"] for c in chunker.chunks_of("T", v["body"])}
        if not frag:                       # the root: a chunk only when its own text is non-empty
            if v["own_text"] == "":
                continue
        checked += 1
        if v["sel"] not in sels:
            missing.append(v["name"])
    OUT["owntext vectors"] = {"checked": checked, "selector not among chunks": missing}
    assert checked >= 25 and not missing


def test_spans_and_paths():
    body = ("Intro text ^a1\n\n# Part 1\none\n## Notes\nn1\n```\n# not a heading\n```\n### Deep\nd\n"
            "# Part 2\n## Notes\ntwo ^b2\n")
    cs = chunker.chunks_of("Title", body)
    b = body.encode()
    paths = [c["path"] for c in cs]
    contiguous = all(cs[i]["end"] == cs[i + 1]["start"] for i in range(len(cs) - 1)) and cs[0]["start"] == 0 and cs[-1]["end"] == len(b)
    heads_ok = all(b[c["start"]:c["end"]].decode().lstrip(" ").startswith("#") for c in cs if c["path"])
    root_sel = cs[0]["selector"] == owntext.sel("Intro text")
    OUT["spans"] = {"paths": paths, "contiguous cover": contiguous, "each span starts at its heading": heads_ok,
                    "root selector ignores the block anchor": root_sel,
                    "breadcrumbs": [c["breadcrumb"] for c in cs], "tokens": [c["tokens"] for c in cs]}
    assert paths == [[], ["Part 1"], ["Part 1", "Notes"], ["Part 1", "Notes", "Deep"], ["Part 2"], ["Part 2", "Notes"]]
    assert contiguous and heads_ok and root_sel
    # unicode offsets are bytes
    cs2 = chunker.chunks_of("T", "Ünïcödé\n## Ä\nü\n")
    assert cs2[1]["start"] == len("Ünïcödé\n".encode())


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as x:  # noqa: BLE001
                fails += 1
                print(f"FAIL {name}: {x!r}")
    print(json.dumps(OUT, indent=1, ensure_ascii=False))
    n = sum(1 for k in globals() if k.startswith("test_"))
    print(f"{n - fails}/{n} pass")
    sys.exit(1 if fails else 0)
