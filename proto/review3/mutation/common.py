"""Shared helpers for the R2 tests. Scratch space is /tmp/pk-review3-mutation-* only."""
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "v06"))
sys.path.insert(0, str(HERE))
import codec  # noqa: E402

OUT = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    OUT.append(s)


def scratch(name):
    p = Path(f"/tmp/pk-review3-mutation-{name}")
    if p.exists():
        shutil.rmtree(p)
    p.mkdir(parents=True)
    return Path(os.path.realpath(p))


def drop(p):
    """rmtree that tolerates macOS removing AppleDouble "._x" companions (FAT/exFAT) under it."""
    for _ in range(5):
        shutil.rmtree(p, ignore_errors=True)
        if not os.path.exists(p):
            return


def wr(root, path, header, body=""):
    p = Path(root) / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(codec.canonical(header, body), encoding="utf-8")


def bm(i):
    kind = "post" if i % 2 else "article"
    slug = f"post-{i:03d}"
    return ({"type": "bookmark", "id": f"pk_b{i:03d}", "title": f"Post {i}", "kind": kind,
             "origin": f"https://x.com/a/{i}", "tags": ["ai"]}, f"# Post {i}\n\nText {i}.\n",
            slug, f"bookmarks/{kind}/{slug}.md")


def build_reloc_vault(root, n=40):
    """Same shape as proto/review2/storage/test_storage.py build(): bookmarks as files."""
    wr(root, "vault.md", {"type": "vault", "id": "pk_vault", "format": "0.5"}, "Test vault.")
    wr(root, "types/note.md", {"type": "type", "id": "pk_t_note", "name": "note", "collection": "notes"}, "A note.")
    wr(root, "types/bookmark.md", {"type": "type", "id": "pk_t_bm", "name": "bookmark", "collection": "bookmarks",
                                   "path": "{kind}/{slug}", "kinds": ["post", "article"]}, "A saved link.")
    for i in range(n):
        h, b, slug, path = bm(i)
        wr(root, path, h, b)


def bytes_anywhere(root, marker, db=None):
    """Is `marker` in any file under root (dot folders included), or in the table?"""
    m = marker.encode()
    for dp, _, fs in os.walk(root):
        for f in fs:
            try:
                if m in Path(dp, f).read_bytes():
                    return os.path.relpath(os.path.join(dp, f), root)
            except OSError:
                pass
    return None


def spin(t):
    while time.perf_counter() < t:
        pass
