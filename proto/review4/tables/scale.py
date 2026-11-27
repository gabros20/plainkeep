"""R25 scale harness: a generated mixed vault, the file index, inventory/catch-up, rename fan-out, the
heading-path chunk index, and the phone's in-memory table database built from 4 MB chunks.

Python, so every number is an UPPER BOUND for the Rust engine. Each phase can run in a fresh process
(test_scale.py does that), so "open" numbers include process start-up of Python itself only where said.
"""
import ctypes
import hashlib
import json
import os
import random
import re
import resource
import sqlite3
import time
import unicodedata
import zlib

import chunker
import codec
import names as N
import pkf8

INDEX_DDL = """
CREATE TABLE files(fid INTEGER PRIMARY KEY, path TEXT NOT NULL UNIQUE, id TEXT NOT NULL, slug TEXT NOT NULL,
  slug_key TEXT NOT NULL, type TEXT, title TEXT, size INTEGER, mtime_ns INTEGER, ctime_ns INTEGER, ino INTEGER,
  hash TEXT NOT NULL, rev TEXT NOT NULL);
CREATE INDEX files_id ON files(id);
CREATE INDEX files_slug ON files(slug_key);
CREATE TABLE rows_seen(id TEXT PRIMARY KEY, rev TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE links(src TEXT NOT NULL, target TEXT NOT NULL, n INTEGER NOT NULL, origin TEXT NOT NULL);
CREATE INDEX links_target ON links(target);
CREATE INDEX links_src ON links(src);
CREATE VIRTUAL TABLE fts USING fts5(title, body);
CREATE TABLE cursor(k TEXT PRIMARY KEY, v TEXT) WITHOUT ROWID;
"""
CHUNK_DDL = """
CREATE TABLE chunks(target TEXT NOT NULL, rev TEXT NOT NULL, seq INTEGER NOT NULL, heading_path TEXT NOT NULL,
  start INTEGER NOT NULL, end INTEGER NOT NULL, selector TEXT NOT NULL, breadcrumb TEXT NOT NULL,
  tokens INTEGER NOT NULL, PRIMARY KEY (target, seq)) WITHOUT ROWID;
"""
LINK = re.compile(r"\[\[([^\]\|#\n]+)(?:#[^\]\|\n]*)?(?:\|[^\]\n]*)?\]\]")
WORDS = ("plan alpha beta gamma delta record vault engine sync table row file link name scope review "
         "evidence claim source meeting client project task note draft idea river stone light paper "
         "garden window market signal cloud phone index chunk heading section anchor token budget").split()


def now():
    return time.perf_counter()


def maxrss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576      # macOS: bytes


_lib = None


def sqlite_mem():
    """(current, highwater) bytes allocated by SQLite in this process (Python's statically linked SQLite)."""
    global _lib
    if _lib is None:
        import _sqlite3
        _lib = ctypes.CDLL(_sqlite3.__file__)
        _lib.sqlite3_memory_used.restype = ctypes.c_int64
        _lib.sqlite3_memory_highwater.restype = ctypes.c_int64
        _lib.sqlite3_memory_highwater.argtypes = [ctypes.c_int]
    return _lib.sqlite3_memory_used(), _lib.sqlite3_memory_highwater(0)


# ------------------------------------------------------------------ generation
def para(rng, n):
    return " ".join(rng.choice(WORDS) for _ in range(n)).capitalize() + "."


def gen_body(rng, slugs, hub_link):
    out = []
    if rng.random() < 0.6:
        out.append(para(rng, rng.randint(10, 40)))
    for h in range(rng.randint(2, 6)):
        lvl = 2 if h == 0 or rng.random() < 0.5 else 3
        out.append("#" * lvl + " " + para(rng, rng.randint(1, 4))[:-1])
        for _ in range(rng.randint(1, 3)):
            p = para(rng, rng.randint(15, 70))
            if rng.random() < 0.5:
                p += f" See [[{rng.choice(slugs)}]]."
            if rng.random() < 0.1:
                p += " ^b" + str(rng.randint(1000, 9999))
            out.append(p)
        if rng.random() < 0.08:
            out.append("```\n# not a heading\n[[not-a-link]]\n```")
    if hub_link:
        out.append(f"Related: [[hub-record]] and [[hub-record|the hub]].")
    return "\n\n".join(out) + "\n"


def generate(root, n_files, seed=42):
    """-> manifest dict. Writes canonical Markdown files under root (Files encoding)."""
    rng = random.Random(seed)
    plan = [("note", "notes", 0.57), ("journal", "journal", 0.143), ("doc", "docs", 0.143), ("task", "tasks", 0.144)]
    counts = {t: int(n_files * f) for t, _, f in plan}
    counts["note"] += n_files - sum(counts.values())
    slugs = []
    entries = []
    k = 0
    for t, coll, _ in plan:
        for i in range(counts[t]):
            k += 1
            if t == "note" and i == 0:
                slug = "hub-record"
            elif k % 97 == 0:
                slug = rng.choice(["café", "straße", "日本語", "über", "naïve"]) + f"-{k}"
            else:
                slug = f"{t[0]}-{k:06d}"
            if t == "journal":
                rel = f"{coll}/{2020 + k % 6}/{slug}.md"
            elif t == "doc":
                rel = f"{coll}/area-{k % 50:02d}/{slug}.md"
            else:
                rel = f"{coll}/{slug}.md"
            entries.append((t, slug, rel))
            if t != "doc" and slug != "hub-record":
                slugs.append(slug)
    hub_srcs = set(rng.sample(range(1, len(entries)), min(4000, len(entries) - 1)))
    for idx, (t, slug, rel) in enumerate(entries):
        hdr = {"type": t, "id": "pk_" + hashlib.sha256(rel.encode()).hexdigest()[:20], "title": slug.replace("-", " ").title(),
               "created": f"2024-{1 + idx % 12:02d}-{1 + idx % 28:02d}", "tags": [rng.choice(WORDS), rng.choice(WORDS)]}
        if t == "task":
            hdr["status"] = rng.choice(["open", "done", "waiting"])
        body = gen_body(rng, slugs, idx in hub_srcs)
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(codec.canonical(hdr, body))
    return {"files": len(entries), "hub_sources_files": len(hub_srcs), "slugs": len(slugs)}


def row_types():
    import tables8 as T
    return [T.TypeDef("transaction", "transactions", props=("amount", "currency", "date", "payee")),
            T.TypeDef("saved_post", "saved", props=("project", "source", "url")),
            T.TypeDef("measurement", "measurements", props=("unit", "value")),
            T.TypeDef("note", "notes", storage="files"), T.TypeDef("journal", "journal", storage="files"),
            T.TypeDef("doc", "docs", storage="files", names="folder"), T.TypeDef("task", "tasks", storage="files")]


def generate_rows(db, n_rows, seed=7, hub_rows=1000):
    import tables8 as T
    rng = random.Random(seed)
    e = T.Engine(db, row_types(), create=True, vault_id="pk_scalevault")
    n_tx, n_post = int(n_rows * 2 / 3), int(n_rows * 0.267)
    with e.tx():
        for i in range(n_rows):
            if i < n_tx:
                h = {"type": "transaction", "amount": codec.Num(f"{rng.randint(-99999, 99999)}.{rng.randint(0, 99):02d}"),
                     "currency": "EUR", "date": f"2025-{1 + i % 12:02d}-{1 + i % 28:02d}", "payee": rng.choice(WORDS)}
                body = ""
                slug = f"tx-{i:06d}"
            elif i < n_tx + n_post:
                h = {"type": "saved_post", "source": "x", "url": f"https://example.org/p/{i}",
                     "title": para(rng, 6)[:-1]}
                if i - n_tx < hub_rows:
                    h["project"] = "[[hub-record]]"
                body = "\n\n".join(para(rng, rng.randint(30, 90)) for _ in range(rng.randint(1, 4))) + "\n"
                slug = f"post-{i:06d}"
            else:
                h = {"type": "measurement", "unit": "kg", "value": codec.Num(f"{rng.randint(50, 99)}.{rng.randint(0, 9)}")}
                body = ""
                slug = f"m-{i:06d}"
            e._create(h, body, slug)
    e.close()


# ------------------------------------------------------------------ the index
def links_of(body):
    if "```" in body or "~~~" in body:
        keep, fence = [], None
        for ln in body.split("\n"):
            s = ln.lstrip(" ")
            if fence is None and (s.startswith("```") or s.startswith("~~~")) and len(ln) - len(s) <= 3:
                fence = s[:3]
                continue
            if fence is not None:
                if s.startswith(fence):
                    fence = None
                continue
            keep.append(ln)
        body = "\n".join(keep)
    counts = {}
    for m in LINK.finditer(body):
        k = N.name_key(m.group(1).strip())
        counts[k] = counts.get(k, 0) + 1
    return counts


def scan(root):
    """-> {rel: (size, mtime_ns, ctime_ns, ino)} for every .md file, dot names skipped."""
    out = {}
    stack = [""]
    while stack:
        d = stack.pop()
        with os.scandir(os.path.join(root, d) if d else root) as it:
            for ent in it:
                if ent.name.startswith("."):
                    continue
                rel = f"{d}/{ent.name}" if d else ent.name
                if ent.is_dir(follow_symlinks=False):
                    stack.append(rel)
                elif ent.name.endswith(".md"):
                    st = ent.stat(follow_symlinks=False)
                    out[rel] = (st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino)
    return out


def _index_file(con, root, rel, sig, fid=None):
    hdr, body, slug, h, rev = _read(root, rel)
    rid = hdr.get("id")
    title = hdr.get("title")
    cur = con.execute("INSERT INTO files(fid, path, id, slug, slug_key, type, title, size, mtime_ns, ctime_ns, ino, hash, rev) "
                      "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (fid, rel, rid, slug, N.name_key(slug), hdr.get("type"), title and str(title), *sig, h, rev))
    f = cur.lastrowid
    con.executemany("INSERT INTO links VALUES(?,?,?,'body')", [(rid, k, n) for k, n in links_of(body).items()])
    con.execute("INSERT INTO fts(rowid, title, body) VALUES(?,?,?)", (f, title and str(title), body))
    return rid


def _read(root, rel):
    with open(os.path.join(root, rel), "rb") as f:
        data = f.read()
    hdr, body = codec.parse(data)
    body = codec.canon_body(body)
    leaf = rel.rsplit("/", 1)[-1][:-3]
    slug = unicodedata.normalize("NFC", leaf)
    h = codec.content_hash(hdr, body)
    return hdr, body, slug, h, pkf8.revision_from_hash(slug, h)


def _index_rows(con, tables_db, only=None):
    src = sqlite3.connect(f"file:{tables_db}?mode=ro", uri=True)
    n = 0
    for rid, rev, header in src.execute("SELECT id, rev, header FROM records"):
        if only is not None and rid not in only:
            continue
        con.execute("INSERT OR REPLACE INTO rows_seen VALUES(?,?)", (rid, rev))
        con.execute("DELETE FROM links WHERE src=? AND origin='header'", (rid,))
        if "[[" in header:
            for k, c in links_of(" ".join(str(v) for v in json.loads(header).values())).items():
                con.execute("INSERT INTO links VALUES(?,?,?,'header')", (rid, k, c))
        n += 1
    src.close()
    return n


def build_index(root, index_db, tables_db):
    t0 = now()
    con = sqlite3.connect(index_db, isolation_level=None)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.executescript(INDEX_DDL)
    t_scan = now()
    sigs = scan(root)
    t_scan = now() - t_scan
    con.execute("BEGIN")
    for rel, sig in sigs.items():
        _index_file(con, root, rel, sig)
    n_rows = _index_rows(con, tables_db)
    con.execute("INSERT OR REPLACE INTO cursor VALUES('event_id', '0')")
    con.execute("COMMIT")
    con.close()
    return {"files": len(sigs), "rows": n_rows, "scan_s": round(t_scan, 3), "total_s": round(now() - t0, 3),
            "index_mb": round(os.path.getsize(index_db) / 1048576, 1)}


def open_engine(index_db, tables_db, types, inventory_root=None):
    """Warm open: index + table database + schema verification + first query (+ optional inventory)."""
    import tables8 as T
    t0 = now()
    con = sqlite3.connect(index_db, isolation_level=None)
    e = T.Engine(tables_db, types)
    t_open = now() - t0
    hub = N.name_key("hub-record")
    first = con.execute("SELECT count(*) FROM links WHERE target=?", (hub,)).fetchone()[0]
    hits = con.execute("SELECT count(*) FROM fts WHERE fts MATCH 'garden AND signal'").fetchone()[0]
    t_first = now() - t0
    out = {"open_and_verify_s": round(t_open, 4), "first_queries_s": round(t_first, 4), "hub_backlinks": first, "fts_hits": hits}
    if inventory_root:
        t1 = now()
        stored = {r[0]: tuple(r[1:]) for r in con.execute("SELECT path, size, mtime_ns, ctime_ns, ino FROM files")}
        t_load = now() - t1
        cur = scan(inventory_root)
        dirty = [p for p, s in cur.items() if stored.get(p) != s] + [p for p in stored if p not in cur]
        out.update({"inventory_s": round(now() - t1, 3), "inventory_load_sigs_s": round(t_load, 3), "inventory_dirty": len(dirty)})
    e.close()
    con.close()
    return out


def catch_up(root, index_db, tables_db):
    """After a watcher gap: full signature inventory, then re-read only what differs. Moves are matched by
    inode first (a rename keeps it), then by id."""
    t0 = now()
    con = sqlite3.connect(index_db, isolation_level=None)
    stored = {r[0]: (tuple(r[1:5]), r[5], r[6]) for r in con.execute(
        "SELECT path, size, mtime_ns, ctime_ns, ino, fid, id FROM files")}
    cur = scan(root)
    t_inv = now() - t0
    changed = [p for p, s in cur.items() if p in stored and stored[p][0] != s]
    new = [p for p in cur if p not in stored]
    gone = [p for p in stored if p not in cur]
    by_ino = {stored[p][0][3]: p for p in gone}
    moved = [(by_ino[cur[p][3]], p) for p in new if cur[p][3] in by_ino]
    con.execute("BEGIN")
    reread = 0
    for p in changed + new:
        old = stored.get(p)
        if old is None:
            old_path = next((a for a, b in moved if b == p), None)
            old = stored.get(old_path) if old_path else None
            if old_path:
                con.execute("DELETE FROM files WHERE path=?", (old_path,))
        if old is not None:
            con.execute("DELETE FROM files WHERE fid=?", (old[1],))
            con.execute("DELETE FROM links WHERE src=? AND origin='body'", (old[2],))
            con.execute("DELETE FROM fts WHERE rowid=?", (old[1],))
        _index_file(con, root, p, cur[p], old[1] if old is not None else None)
        reread += 1
    moved_src = {a for a, _ in moved}
    for p in gone:
        if p in moved_src:
            continue
        fid, rid = stored[p][1], stored[p][2]
        con.execute("DELETE FROM files WHERE fid=?", (fid,))
        con.execute("DELETE FROM links WHERE src=? AND origin='body'", (rid,))
        con.execute("DELETE FROM fts WHERE rowid=?", (fid,))
    t_rows = now()
    seen = dict(con.execute("SELECT id, rev FROM rows_seen").fetchall())
    src = sqlite3.connect(f"file:{tables_db}?mode=ro", uri=True)
    cur_rows = dict(src.execute("SELECT id, rev FROM records").fetchall())
    src.close()
    row_changed = {i for i, r in cur_rows.items() if seen.get(i) != r}
    row_gone = [i for i in seen if i not in cur_rows]
    _index_rows(con, tables_db, only=row_changed)
    for i in row_gone:
        con.execute("DELETE FROM rows_seen WHERE id=?", (i,))
        con.execute("DELETE FROM links WHERE src=? AND origin='header'", (i,))
    t_rows = now() - t_rows
    con.execute("COMMIT")
    con.close()
    return {"inventory_s": round(t_inv, 3), "changed": len(changed), "new": len(new) - len(moved), "deleted": len(gone) - len(moved),
            "moved": len(moved), "reread": reread, "rows_changed": len(row_changed), "rows_deleted": len(row_gone),
            "rows_s": round(t_rows, 3), "total_s": round(now() - t0, 3)}


def index_digest(index_db):
    """Order-independent content of the index, for the rebuild-equals-live conformance check."""
    con = sqlite3.connect(index_db)
    h = hashlib.sha256()
    for q in ("SELECT path, id, slug, type, title, hash, rev FROM files ORDER BY path",
              "SELECT src, target, n, origin FROM links ORDER BY src, target, origin",
              "SELECT id, rev FROM rows_seen ORDER BY id",
              "SELECT f.path, x.title, x.body FROM files f JOIN fts x ON x.rowid = f.fid ORDER BY f.path"):
        for r in con.execute(q):
            h.update(json.dumps(r, ensure_ascii=False).encode())
    n = con.execute("SELECT count(*) FROM files").fetchone()[0]
    con.close()
    return h.hexdigest(), n


# ------------------------------------------------------------------ rename fan-out
def rename_fanout(root, index_db, tables_db, old_slug, new_slug, fsync=False):
    import tables8 as T
    t0 = now()
    con = sqlite3.connect(index_db, isolation_level=None)
    old_k, new_k = N.name_key(old_slug), N.name_key(new_slug)
    hub = con.execute("SELECT path, id FROM files WHERE slug_key=?", (old_k,)).fetchone()
    if con.execute("SELECT 1 FROM files WHERE slug_key=?", (new_k,)).fetchone():
        raise RuntimeError("name taken")
    srcs = con.execute("SELECT src, n, origin FROM links WHERE target=?", (old_k,)).fetchall()
    file_srcs = {r[0]: r[1] for r in srcs if r[2] == "body"}
    row_srcs = [r[0] for r in srcs if r[2] == "header"]
    paths = dict(con.execute(f"SELECT id, path FROM files WHERE id IN ({','.join('?' * len(file_srcs))})", list(file_srcs)).fetchall())
    t_plan = now() - t0
    pat = re.compile(r"\[\[" + re.escape(old_slug) + r"(?=[\]\|#])")
    t1 = now()
    planned = {}
    for rid, rel in paths.items():
        p = os.path.join(root, rel)
        with open(p, encoding="utf-8") as f:
            text = f.read()
        new_text, k = pat.subn("[[" + new_slug, text)
        planned[rel] = k
        tmp = p + ".pk-tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(new_text)
            if fsync:
                f.flush()
                os.fsync(f.fileno())
        os.replace(tmp, p)
    old_p = os.path.join(root, hub[0])
    new_rel = hub[0].rsplit("/", 1)[0] + f"/{new_slug}.md"
    os.replace(old_p, os.path.join(root, new_rel))
    t_files = now() - t1
    t2 = now()
    e = T.Engine(tables_db, row_types())
    with e.tx():
        for rid in row_srcs:
            r = e.read(rid)
            h = dict(r["header"])
            for k, v in h.items():
                if isinstance(v, str) and "[[" in v:
                    h[k] = pat.sub("[[" + new_slug, v)
            e._put(r["token"], h, r["body"])
    e.close()
    t_rows = now() - t2
    # post-validation (R15): re-read every touched file and check the ACTUAL link occurrences
    t3 = now()
    problems = []
    for rel, k in planned.items():
        with open(os.path.join(root, rel), encoding="utf-8") as f:
            body = codec.parse(f.read())[1]
        got = links_of(body)
        if got.get(old_k) or got.get(new_k, 0) != k:
            problems.append(rel)
    src = sqlite3.connect(f"file:{tables_db}?mode=ro", uri=True)
    stale_rows = src.execute("SELECT count(*) FROM records WHERE header LIKE ?", (f"%[[{old_slug}]]%",)).fetchone()[0]
    src.close()
    t_val = now() - t3
    con.close()
    return {"backlinks_files": len(file_srcs), "backlinks_rows": len(row_srcs), "occurrences": sum(planned.values()),
            "plan_s": round(t_plan, 4), "rewrite_files_s": round(t_files, 3), "rewrite_rows_s": round(t_rows, 3),
            "post_validate_s": round(t_val, 3), "post_validation_problems": len(problems), "rows_still_linking_old": stale_rows,
            "fsync": fsync, "total_s": round(now() - t0, 3)}


# ------------------------------------------------------------------ heading-path chunks (chunker.py)
def build_chunks(root, index_db, chunk_db, only=None):
    t0 = now()
    con = sqlite3.connect(chunk_db, isolation_level=None)
    if only is None:
        con.executescript(CHUNK_DDL)
    idx = sqlite3.connect(index_db)
    q = "SELECT id, rev, title, path FROM files" + (f" WHERE path IN ({','.join('?' * len(only))})" if only else "")
    con.execute("BEGIN")
    n_rec = n_chunks = tokens = 0
    for rid, rev, title, rel in idx.execute(q, list(only or ())):
        with open(os.path.join(root, rel), "rb") as f:
            body = codec.canon_body(codec.parse(f.read())[1])
        if only is not None:
            con.execute("DELETE FROM chunks WHERE target=?", (rid,))
        cs = chunker.rows_for(rid, rev, title, body)
        con.executemany("INSERT INTO chunks VALUES(?,?,?,?,?,?,?,?,?)", cs)
        n_rec += 1
        n_chunks += len(cs)
        tokens += sum(c[8] for c in cs)
    con.execute("COMMIT")
    idx.close()
    con.close()
    return {"records": n_rec, "chunks": n_chunks, "avg_tokens_per_chunk": round(tokens / max(n_chunks, 1), 1),
            "total_s": round(now() - t0, 3), "chunk_db_mb": round(os.path.getsize(chunk_db) / 1048576, 1)}


# ------------------------------------------------------------------ the phone: 4 MB chunks -> in-memory database
def make_transfer_chunks(tables_db, out_dir, limit=4 * 1048576):
    """Rows as JSON lines, zlib-compressed, each compressed chunk <= limit bytes."""
    os.makedirs(out_dir, exist_ok=True)
    src = sqlite3.connect(f"file:{tables_db}?mode=ro", uri=True)
    rows = src.execute("SELECT id, slug, path, scope_key, name_key, package, header, body, hash, rev FROM records").fetchall()
    src.close()
    files, buf, raw_total = [], [], 0
    target_raw = limit * 3                         # first guess; split again if it does not compress enough

    def flush(lines):
        data = zlib.compress("\n".join(lines).encode("utf-8"), 6)
        if len(data) > limit and len(lines) > 1:
            mid = len(lines) // 2
            flush(lines[:mid])
            flush(lines[mid:])
            return
        p = os.path.join(out_dir, f"chunk-{len(files):04d}.z")
        with open(p, "wb") as f:
            f.write(data)
        files.append((p, len(data)))

    size = 0
    for r in rows:
        ln = json.dumps(r, ensure_ascii=False, separators=(",", ":"))
        buf.append(ln)
        size += len(ln)
        raw_total += len(ln)
        if size >= target_raw:
            flush(buf)
            buf, size = [], 0
    if buf:
        flush(buf)
    return {"rows": len(rows), "chunks": len(files), "max_chunk_bytes": max(s for _, s in files),
            "compressed_mb": round(sum(s for _, s in files) / 1048576, 2), "raw_mb": round(raw_total / 1048576, 2)}


def phone_build(chunk_dir, fts=False, stream=False):
    """Run in a FRESH process. Receives each chunk as bytes, decodes it, inserts into an in-memory
    tables/1 database (engine connection), drops it. Reports three memory views per stage."""
    import tracemalloc
    import tables8 as T
    base_rss = maxrss_mb()
    tracemalloc.start()
    stages = []

    def mark(name):
        cur, peak = tracemalloc.get_traced_memory()
        sq, sq_hi = sqlite_mem()
        stages.append({"stage": name, "py_heap_mb": round(cur / 1048576, 1), "py_heap_peak_mb": round(peak / 1048576, 1),
                       "sqlite_mb": round(sq / 1048576, 1), "sqlite_peak_mb": round(sq_hi / 1048576, 1),
                       "maxrss_mb": round(maxrss_mb(), 1)})
    t0 = now()
    con = sqlite3.connect(":memory:", isolation_level=None)
    T.build_schema(con, row_types())
    con.create_function(T.GUARD, 0, lambda: 1, deterministic=True)
    con.execute("PRAGMA trusted_schema=ON")
    mark("schema")
    n = 0
    for name in sorted(os.listdir(chunk_dir)):
        with open(os.path.join(chunk_dir, name), "rb") as f:
            data = f.read()
        ins = ("INSERT INTO records(id, slug, path, scope_key, name_key, package, header, body, hash, rev) "
               "VALUES(?,?,?,?,?,?,?,?,?,?)")
        con.execute("BEGIN")
        if stream:                         # decompress 64 KiB at a time, insert each row as its line completes
            d, rest = zlib.decompressobj(), b""
            for i in range(0, len(data), 65536):
                rest += d.decompress(data[i:i + 65536])
                *lines, rest = rest.split(b"\n")
                for ln in lines:
                    con.execute(ins, json.loads(ln))
                    n += 1
            rest += d.flush()
            for ln in rest.split(b"\n"):
                if ln:
                    con.execute(ins, json.loads(ln))
                    n += 1
            del d, rest
        else:                              # the whole chunk decoded at once
            raw = zlib.decompress(data)
            rows = [json.loads(x) for x in raw.decode("utf-8").split("\n")]
            del raw
            con.executemany(ins, rows)
            n += len(rows)
            del rows
        con.execute("COMMIT")
        del data
        if not stages or stages[-1]["stage"] == "schema":
            mark("after first chunk")
    mark("all chunks loaded")
    t_load = now() - t0
    out = {"rows": n, "load_s": round(t_load, 3),
           "db_mb": round(con.execute("PRAGMA page_count").fetchone()[0] * con.execute("PRAGMA page_size").fetchone()[0] / 1048576, 1)}
    if fts:
        t1 = now()
        con.execute("CREATE VIRTUAL TABLE temp.rfts USING fts5(title, body)")
        con.execute("INSERT INTO temp.rfts(rowid, title, body) SELECT rowid, title, body FROM records")
        out["fts_s"] = round(now() - t1, 3)
        mark("with FTS5")
    q0 = now()
    out["query_hub_rows"] = con.execute("SELECT count(*) FROM t_saved_post WHERE project LIKE '[[hub-%'").fetchone()[0]
    out["mode"] = ("streamed" if stream else "whole chunk") + (" + FTS5" if fts else "")
    out["query_s"] = round(now() - q0, 4)
    out["baseline_maxrss_mb"] = round(base_rss, 1)
    out["stages"] = stages
    con.close()
    return out
