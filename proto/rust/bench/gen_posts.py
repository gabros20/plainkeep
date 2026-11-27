#!/usr/bin/env python3
"""Generate the 20,000-post corpus of proto/storage/bench.py (same generator, same seed) into DIR.
    python3 gen_posts.py DIR [N]
"""
import shutil
import sys
from pathlib import Path

STORAGE = Path(__file__).resolve().parents[2] / "storage"
sys.path.insert(0, str(STORAGE))
sys.path.insert(0, str(STORAGE.parent / "media"))
import bench  # noqa: E402
import build_fixture  # noqa: E402

root = Path(sys.argv[1])
n = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
if root.exists():
    shutil.rmtree(root)
(root / "types").mkdir(parents=True)
fm, body = build_fixture.type_record("source", build_fixture.TYPES["source"])
build_fixture.write(root, "types/source.md", fm, body)
bench.make(root, n)
print(f"wrote {n} posts under {root}")
