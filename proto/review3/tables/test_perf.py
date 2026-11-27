"""Performance: 100,000 rows with the R5 guard triggers, generated columns and CHECK vs without, the
engine's full write path, and reads from a foreign connection.

Run: python3 -B test_perf.py        (PK_PERF_N=20000 for a quicker run)
"""
import json
import os
import random
import shutil
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import codec  # noqa: E402
import names as N  # noqa: E402
import store  # noqa: E402
from schema06 import DDL_06  # noqa: E402
from store import Engine, TypeDef  # noqa: E402

N_ROWS = int(os.environ.get("PK_PERF_N", "100000"))
TMP = tempfile.mkdtemp(prefix="pk-review3-tables-perf-", dir="/tmp")
OUT = {"rows": N_ROWS, "sqlite": sqlite3.sqlite_version, "python": sys.version.split()[0]}
BODY = ("Lorem ipsum dolor sit amet, consectetur adipiscing elit. " * 8).strip() + "\n"


def rows():
    random.seed(7)
    out = []
    for i in range(N_ROWS):
        rid = f"pk_{i:020x}"
        slug = f"task-{i}-{random.choice(['ár', 'straße', 'σας', 'メモ', 'x'])}"
        h = {"type": "task", "id": rid, "title": f"Task {i}", "status": random.choice(["todo", "doing", "done"]),
             "created": "2026-11-27", "tags": ["a", "b"], "priority": i % 5}
        hj = codec.to_json(codec.from_json(json.dumps(h)))
        out.append((rid, slug, f"tasks/{slug}.md", "", N.name_key(slug), hj, BODY, "r" * 64, 1))
    return out


def timed(fn):
    t = time.perf_counter()
    fn()
    return round(time.perf_counter() - t, 3)


def best(fn, n=3):
    return min(timed(fn) for _ in range(n))


def open_variant(name, script, engine_fn=True):
    p = os.path.join(TMP, name + ".sqlite")
    c = sqlite3.connect(p, isolation_level=None)
    if engine_fn:
        c.create_function(store.GUARD, 0, lambda: 1)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    c.executescript(script)
    return p, c


def bench_sql(R):
    variants = {
        "plain (no triggers, no generated, no CHECK)": store.ddl(guards=False, generated=False, check=False),
        "generated + CHECK, no guard triggers": store.ddl(guards=False, generated=True, check=True),
        "full R5 (guards + generated + CHECK)": store.ddl(guards=True, generated=True, check=True),
    }
    res = {}
    paths = {}
    for name, script in variants.items():
        p, c = open_variant(name.split(" ")[0] + str(len(res)), script)
        paths[name] = p
        ins = "INSERT INTO records(id, slug, path, scope_key, name_key, header, body, rev, epoch) VALUES(?,?,?,?,?,?,?,?,?)"

        def do_insert():
            c.execute("BEGIN")
            c.executemany(ins, R)
            c.execute("COMMIT")

        def do_update():
            c.execute("BEGIN")
            c.executemany("UPDATE records SET body=?, rev=? WHERE id=?", ((BODY + "x\n", "s" * 64, r[0]) for r in R))
            c.execute("COMMIT")

        def do_batched_insert():
            c.execute("DELETE FROM records")
            for i in range(0, len(R), 1000):
                c.execute("BEGIN")
                c.executemany(ins, R[i:i + 1000])
                c.execute("COMMIT")
        res[name] = {"insert 1 tx": timed(do_insert), "update body 1 tx": timed(do_update),
                     "insert, 1000-row tx": timed(do_batched_insert),
                     "db MB": round(os.path.getsize(p) / 1e6, 1)}
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        c.close()
    # the published 0.6 DDL, for reference
    p, c = open_variant("v06", DDL_06, engine_fn=False)
    R06 = [(r[0], r[1], r[2], r[5], r[6], r[7]) for r in R]

    def i06():
        c.execute("BEGIN")
        c.executemany("INSERT INTO records(id, slug, path, header, body, rev, dirty, seq) VALUES(?,?,?,?,?,?,0,1)", R06)
        c.execute("COMMIT")

    def u06():
        c.execute("BEGIN")
        c.executemany("UPDATE records SET body=?, rev=?, seq=seq+1 WHERE id=?", ((BODY + "x\n", "s" * 64, r[0]) for r in R))
        c.execute("COMMIT")
    res["PKF 0.6 DDL (reference)"] = {"insert 1 tx": timed(i06), "update body 1 tx": timed(u06)}
    c.close()
    OUT["sql_only_seconds"] = res
    return paths


def bench_reads(paths):
    res = {}
    ids = [f"pk_{random.randrange(N_ROWS):020x}" for _ in range(10000)]
    for name, p in paths.items():
        f = sqlite3.connect(p)            # a foreign connection: no engine function registered
        gen = "type" in [r[1] for r in f.execute("PRAGMA table_info(records)")] or \
              "type" in [r[1] for r in f.execute("PRAGMA table_xinfo(records)")]
        title = "title" if gen else "json_extract(header,'$.title')"
        typ = "type" if gen else "json_extract(header,'$.type')"
        stat = "status" if gen else "json_extract(header,'$.status')"
        r = {}
        r["full scan id,title"] = best(lambda: f.execute(f"SELECT id, {title} FROM records").fetchall())
        r["10k point lookups"] = best(lambda: [f.execute("SELECT header, body FROM records WHERE id=?", (i,)).fetchone() for i in ids])
        r["count type='task' AND status='done'"] = best(
            lambda: f.execute(f"SELECT count(*) FROM records WHERE {typ}='task' AND {stat}='done'").fetchone())
        r["lookup by name key"] = best(lambda: [f.execute("SELECT id FROM records WHERE scope_key='' AND name_key=?",
                                                            (N.name_key(f"task-{k}-x"),)).fetchone() for k in range(1000)])
        res[name] = r
        f.close()
    OUT["foreign_read_seconds"] = res


def bench_engine():
    types = [TypeDef("task", "tasks")]
    p = os.path.join(TMP, "engine.sqlite")
    e = Engine(p, "pk_vault00000000000000", types, create=True)
    e.con.execute("PRAGMA synchronous=NORMAL")
    random.seed(7)
    toks = []

    def creates():
        with e.tx():
            for i in range(N_ROWS):
                toks.append(e._create({"type": "task", "title": f"Task {i}", "status": "todo", "priority": i % 5},
                                      BODY, f"task-{i}"))

    def puts():
        with e.tx():
            for i, (rid, tok) in enumerate(toks):
                e._put(tok, {"type": "task", "title": f"Task {i}", "status": "done", "priority": i % 5}, BODY)

    def single_tx_creates():
        for i in range(2000):
            e.create({"type": "task", "title": f"Solo {i}"}, BODY, f"solo-{i}")
    res = {"engine create (validate, names, folders, row) 1 tx": timed(creates),
           "engine put with token check 1 tx": timed(puts),
           "engine create, 2000 x own tx (per-write s)": round(timed(single_tx_creates) / 2000, 5),
           "verify_all (rehash every row)": timed(e.verify_all),
           "check_schema (fingerprint) x1000": timed(lambda: [e.check_schema() for _ in range(1000)])}
    f = sqlite3.connect(p)
    res["foreign full scan on engine db"] = timed(lambda: f.execute("SELECT id, title, status FROM records").fetchall())
    OUT["engine_seconds"] = res


if __name__ == "__main__":
    try:
        R = rows()
        paths = bench_sql(R)
        bench_reads(paths)
        bench_engine()
        print("PASS test_perf (numbers only)")
        print(json.dumps(OUT, indent=1))
    finally:
        shutil.rmtree(TMP)
