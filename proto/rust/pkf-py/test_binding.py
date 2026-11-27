#!/usr/bin/env python3
"""The PyO3 binding against the Python reference codec.
    cargo build --release -p pkf-py && python3 pkf-py/test_binding.py [CORPUS_DIR] [cases.jsonl]
"""
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
tmp = Path(tempfile.mkdtemp())
shutil.copy(ROOT / "target/release/libpkf_codec_rs.dylib", tmp / "pkf_codec_rs.so")
sys.path.insert(0, str(tmp))
sys.path.insert(0, str(ROOT.parent / "kernel"))
import codec  # noqa: E402
import pkf_codec_rs as rs  # noqa: E402

bad = 0
for c in json.loads((ROOT.parent / "kernel/vectors/codec.json").read_text()):
    data = c["input"].encode()
    if c.get("error"):
        try:
            rs.canonical(data)
            bad += 1
            print("SHOULD REJECT", c["name"])
        except ValueError:
            pass
        continue
    can, h, rev, row = rs.process(data, "slug")
    if can.decode() != c["canonical"] or h != c["hash"] or row != c["row_header"] or rs.content_hash(data) != c["hash"]:
        bad += 1
        print("MISMATCH", c["name"])
print(f"vectors: 24, mismatches {bad}")

if len(sys.argv) > 2:
    n = diff = 0
    for line in open(sys.argv[2]):
        c = json.loads(line)
        if c["kind"] != "doc":
            continue
        n += 1
        data = bytes.fromhex(c["in"])
        py = c["py"]
        try:
            can, h, rev, row = rs.process(data, c["slug"])
            ok = py["ok"] and can.hex() == py["canonical"] and h == py["hash"] and rev == py["rev"] and row == py["row"]
        except ValueError as e:
            ok = (not py["ok"]) and str(e).split(":")[0] == py["err"]
        diff += not ok
    print(f"differential through the binding: {n} documents, disagreements {diff}")

if len(sys.argv) > 1 and sys.argv[1]:
    files = [p.read_bytes() for p in sorted(Path(sys.argv[1]).rglob("*.md")) if not any(x.startswith(".") for x in p.relative_to(sys.argv[1]).parts)]
    mb = sum(map(len, files)) / 1e6
    def bench(f):
        best = 1e9
        for _ in range(3):
            t = time.perf_counter()
            for d in files:
                f(d)
            best = min(best, time.perf_counter() - t)
        return mb / best
    import hashlib

    def py_process(d):
        h, b = codec.parse(d)
        can = codec.canonical(h, b).encode()
        ch = hashlib.sha256(can).hexdigest()
        return can, ch, hashlib.sha256(f"x\n{ch}".encode()).hexdigest(), codec.to_json(h)
    py_rate = bench(py_process)
    rs_rate = bench(lambda d: rs.process(d, "x"))
    print(f"{len(files)} files, {mb:.1f} MB: python codec {py_rate:.0f} MB/s, rust binding {rs_rate:.0f} MB/s ({rs_rate / py_rate:.1f}x), canonical+hash+revision+row json per file")
sys.exit(1 if bad else 0)
