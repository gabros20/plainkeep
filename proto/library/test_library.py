"""Reproduce the type library's gaps on 0.9 as first published, then check the amended library.

Run: python3 test_library.py   (no dependencies; uses proto/review4/files/header_a.py)
"""
import sys
from collections import Counter
from pathlib import Path
import catalog, old09
from check import check, roundtrip

ok = True
def expect(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg)
    ok &= bool(cond)

# ---------------------------------------------------------------- 1. the library as published
old = check(old09.LIB)
codes = Counter(c for c, _, _ in old)
print("0.9 as published:", dict(codes))
for c, t, d in old:
    if c not in ("no-meaning", "no-template", "no-neighbours", "name-only"):
        print("   ", c, t, d)
expect(codes["no-neighbours"] == len(old09.LIB), "repro: no published type says which type to use instead")
expect(codes["name-only"] == 6 and codes["no-meaning"] == 16,
       f"repro: {codes['name-only']} types are names only; {codes['no-meaning']} of {len(old09.LIB)} state no meaning")
expect(any(c == "package-and-plain" and t == "book" for c, t, _ in old), "repro: `book` is both a book you read and a package you write")
expect(any(c == "shadows-core-key" and "author" in d for c, _, d in old), "repro: book's `author` collides with the core key `author`")
expect(any(c == "path-not-unique" and t == "entry" for c, t, _ in old), "repro: a day and a week entry made the same day get one path")
expect(any(c == "undefined-type-used" and d == "doc" for c, _, d in old), "repro: the docs use a `doc` type the library does not define")
expect(any(c == "key-reuses-built-in-word" for c, _, _ in old), "repro: package `members` reuses the built-in `member` word")
expect(any(c == "vocabulary-conflict" and t == "superseded_by" for c, t, _ in old), "repro: superseded_by has a different datatype per type")

# ---------------------------------------------------------------- 2. the amended library
new = check(catalog.LIB)
for c, t, d in new:
    print("   amended:", c, t, d)
expect(not new, f"amended library: {len(new)} findings")

out = Path(__file__).resolve().parent / "types"   # the library as type records, kept in the repo
bad = roundtrip(catalog.LIB, out)
expect(not bad, f"all {len(catalog.LIB)} contracts written to types/ as PKF Files records and read back ({bad})")
again = {p.name: p.read_bytes() for p in out.iterdir()}
roundtrip(catalog.LIB, out)
expect(again == {p.name: p.read_bytes() for p in out.iterdir()}, "rendering is deterministic (same bytes twice)")

# ---------------------------------------------------------------- 3. what a vault-made type must pass
by = {t["name"]: t for t in catalog.LIB}
def trial(t):
    return {c for c, _, _ in check(catalog.LIB + [t])}
base = dict(profile="vault", meaning="m", template="t", kinds=[], statuses=[], required=["title"])
expect("shared-collection" in trial(dict(base, name="contact", collection="people", path="{slug}",
       not_this={"person": "x"}, properties=["email: text"])), "a vault type cannot take another type's folder")
expect("vocabulary-conflict" in trial(dict(base, name="lead", collection="leads", path="{slug}",
       not_this={"organization": "x"}, properties=["client: text"])), "a vault type cannot reuse `client` with another datatype")
expect("near-duplicate" in trial(dict(base, name="paper-note", collection="paper-notes", path="{slug}",
       not_this={"source": "x"}, statuses=["draft", "active", "contested", "superseded"],
       properties=by["note"]["properties"])), "a copy of `note` under a new name is flagged as a near-duplicate")
expect("shadows-core-key" in trial(dict(base, name="recipe", collection="recipes", path="{slug}",
       not_this={"note": "x"}, properties=["author: text"])), "a vault type cannot redefine a core key")
expect(not trial(dict(base, name="recipe", collection="recipes", path="{slug}",
       not_this={"note": "a recipe is cooked and rated"}, properties=["servings: number", "rating: number"])),
       "a sound vault type (recipe) passes")

print("\nALL PASS" if ok else "\nFAILURES")
sys.exit(0 if ok else 1)
