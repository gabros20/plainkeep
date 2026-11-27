#!/usr/bin/env python3
"""How much do 20,000 saved posts cost as Markdown files, as rows, and as compressed lines?

    python3 bench.py [count] [dir]

Each post is a source record of kind `post`: about a dozen header keys and 40 to 120 words of
sealed text, like an x.com bookmark. Images are left out: they are the same files in every
encoding, so they change nothing here except the total.
"""
import gzip
import json
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "media"))
import build_fixture  # noqa: E402
import pkstore  # noqa: E402

WORDS = ("agent model context eval latency token cache vector index sync local first graph note link "
         "prompt tool release open source rust python wasm sqlite postgres embedding search ranking "
         "benchmark paper thread design system product startup launch pricing gpu inference training "
         "dataset fine tune reasoning memory workflow obsidian markdown plugin editor canvas").split()


def du_kb(path):
    return int(subprocess.run(["du", "-sk", str(path)], capture_output=True, text=True).stdout.split()[0])


def make(root, n, seed=7):
    rnd = random.Random(seed)
    tags = ["ai", "rust", "design", "local-first", "search", "agents", "startups", "databases"]
    for i in range(n):
        slug = f"post-{i:05d}"
        text = " ".join(rnd.choice(WORDS) for _ in range(rnd.randint(40, 120))).capitalize() + "."
        body = f"# Post {i}\n\n## Content\n\n{text}\n\n## Notes\n\n"
        fm = {"type": "source", "id": f"pk_{i:012x}", "title": f"Post {i}", "kind": "post",
              "origin": f"https://x.com/user{i % 900}/status/{10**17 + i}", "captured": f"2026-{1 + i % 11:02d}-{1 + i % 27:02d}",
              "platform": "x", "author_handle": f"user{i % 900}", "posted": f"2026-{1 + i % 11:02d}-{1 + i % 27:02d}",
              "sealed": ["Content"], "sha256": build_fixture.sealed_hash(body, ["Content"]), "created": f"2026-{1 + i % 11:02d}-{1 + i % 27:02d}",
              "tags": rnd.sample(tags, rnd.randint(1, 3))}
        build_fixture.write(root, f"sources/post/2026/{slug}.md", fm, body)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
    base = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(tempfile.mkdtemp())
    root = base / "bench-vault"
    if root.exists():
        shutil.rmtree(root)
    (root / "types").mkdir(parents=True)
    fm, body = build_fixture.type_record("source", build_fixture.TYPES["source"])
    build_fixture.write(root, "types/source.md", fm, body)
    make(root, n)
    out = {"records": n}
    files = list((root / "sources").rglob("*.md"))
    out["markdown_bytes"] = sum(p.stat().st_size for p in files)
    out["markdown_on_disk_kb"] = du_kb(root / "sources")

    c = pkstore.contracts(root)["source"]
    t = time.perf_counter()
    recs = list(pkstore.FileStore(root).records("sources"))
    out["read_all_markdown_s"] = round(time.perf_counter() - t, 3)
    want = {r.id: r.hash(c) for r in recs}

    t = time.perf_counter()
    pkstore.relocate(root, "source", "table")
    out["move_to_table_s"] = round(time.perf_counter() - t, 2)
    db = root / pkstore.DB
    con = sqlite3.connect(db)
    con.execute("VACUUM")
    con.close()
    out["sqlite_bytes"] = db.stat().st_size

    t = time.perf_counter()
    ts = pkstore.TableStore(root)
    rows = list(ts.records("source"))
    out["read_all_rows_s"] = round(time.perf_counter() - t, 3)
    out["round_trip_hashes_equal"] = {r.id: r.hash(c) for r in rows} == want
    t = time.perf_counter()
    hits = ts.con.execute("SELECT count(*) FROM records r, json_each(r.header, '$.tags') x "
                          "WHERE r.type = 'source' AND x.value = 'rust'").fetchone()[0]
    out["tag_query_ms"] = round((time.perf_counter() - t) * 1000, 1)
    out["tag_query_hits"] = hits
    lines = "\n".join(json.dumps({"header": r.header, "body": r.body, "path": r.path}, ensure_ascii=False)
                      for r in rows).encode()
    ts.con.close()
    out["jsonl_bytes"] = len(lines)
    out["jsonl_gzip_bytes"] = len(gzip.compress(lines, 9))
    if shutil.which("zstd"):
        z = subprocess.run(["zstd", "-19", "-c"], input=lines, capture_output=True).stdout
        out["jsonl_zstd19_bytes"] = len(z)

    t = time.perf_counter()
    pkstore.relocate(root, "source", "files")
    out["move_back_to_files_s"] = round(time.perf_counter() - t, 2)
    back = list(pkstore.FileStore(root).records("sources"))
    out["back_hashes_equal"] = {r.id: r.hash(c) for r in back} == want
    print(json.dumps(out, indent=1))
    shutil.rmtree(root)


if __name__ == "__main__":
    main()
