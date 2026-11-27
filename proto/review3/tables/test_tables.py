"""R5 + R12: rerun 1a-1c against the redesigned schema, engine-only writes, inbox round trip, tokens.

Run: python3 -B test_tables.py
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import codec  # noqa: E402
import store  # noqa: E402
from store import Engine, PKError, TypeDef, submit  # noqa: E402

TMP = tempfile.mkdtemp(prefix="pk-review3-tables-r5-", dir="/tmp")
OUT = {}
VAULT = "pk_9f2c41aa07d3e5b1c2d4"
TYPES = [
    TypeDef("note", "notes"),
    TypeDef("doc", "docs", path="{area}/{slug}", names="folder"),
    TypeDef("message", "messages"),
    TypeDef("task", "tasks"),
]
_n = [0]


def fresh(**kw):
    _n[0] += 1
    p = os.path.join(TMP, f"v{_n[0]}.sqlite")
    return p, Engine(p, kw.pop("vault", VAULT), kw.pop("types", TYPES), create=True, **kw)


def raises(code, fn, *a, **kw):
    try:
        fn(*a, **kw)
    except PKError as e:
        assert e.code == code, (e.code, e.detail)
        return e
    raise AssertionError(f"expected {code}")


def cli(db, sql):
    r = subprocess.run(["sqlite3", db, sql], capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


# ------------------------------------------------------------------ 1a rerun
def test_1a_names_by_key():
    p, e = fresh()
    a = e.create({"type": "doc", "title": "API", "area": "api"}, "", "index")
    b = e.create({"type": "doc", "title": "Infra", "area": "infra"}, "", "index")
    e.create({"type": "note", "title": "Straße"}, "", "straße")
    s = raises("name-taken", e.create, {"type": "note", "title": "x"}, "", "strasse")
    e.create({"type": "note"}, "", "Äpfel")
    u = raises("name-taken", e.create, {"type": "note"}, "", "äpfel")
    # the schema itself (not only the engine's pre-check) refuses a duplicate (scope_key, name_key)
    row = e.con.execute("SELECT slug, path, scope_key, name_key, header, body, rev, epoch FROM records "
                        "WHERE slug='straße'").fetchone()
    h = json.loads(row[4]); h["id"] = "pk_dup0000000000000000"
    try:
        e.con.execute("INSERT INTO records(id, slug, path, scope_key, name_key, header, body, rev, epoch) "
                      "VALUES(?,?,?,?,?,?,?,?,?)", ("pk_dup0000000000000000", "STRASSE", "notes/STRASSE.md",
                                                    row[2], row[3], json.dumps(h), row[5], row[6], row[7]))
        schema = "accepted"
    except sqlite3.IntegrityError as x:
        schema = str(x)
    OUT["1a_rerun"] = {"docs/api/index + docs/infra/index": "both accepted", "straße + strasse": s.code,
                       "Äpfel + äpfel": u.code, "raw duplicate key insert by engine connection": schema,
                       "keys": e.con.execute("SELECT path, scope_key, name_key FROM records ORDER BY path").fetchall()}
    assert schema.startswith("UNIQUE constraint failed: records.scope_key, records.name_key")


# ------------------------------------------------------------------ 1b rerun: only the engine writes
def test_1b_foreign_writes_refused():
    p, e = fresh()
    rid, tok = e.create({"type": "note", "title": "Alpha"}, "body\n", "alpha")
    res = {}
    f = sqlite3.connect(p, isolation_level=None)
    res["python_read"] = f.execute("SELECT id, type, title FROM records").fetchall()
    stmts = {
        "update_id": f"UPDATE records SET id='pk_bbbbbbbbbbbbbbbbbbbb' WHERE id='{rid}'",
        "update_body": f"UPDATE records SET body='x' WHERE id='{rid}'",
        "update_matching_no_row": "UPDATE records SET body='x' WHERE 0",
        "explain_update (prepare only)": "EXPLAIN UPDATE records SET body='x' WHERE 0",
        "insert": "INSERT INTO records(id,slug,path,scope_key,name_key,header,body,rev,epoch) "
                  "VALUES('pk_c','c','notes/c.md','','c','{\"id\":\"pk_c\"}','','r',1)",
        "delete": "DELETE FROM records",
        "update_pk_names": "UPDATE pk_names SET kind='alias'",
        "update_inbox_result": "UPDATE pk_inbox SET state='applied'",
        "update_pkf_meta_epoch": "UPDATE pkf_meta SET value='9' WHERE key='epoch'",
    }
    for k, sql in stmts.items():
        try:
            f.execute(sql)
            res[f"python:{k}"] = "OK"
        except sqlite3.Error as x:
            res[f"python:{k}"] = f"{type(x).__name__}: {x}"
    try:
        f.execute("INSERT INTO pk_inbox(principal, op, state) VALUES('agent:x','create','applied')")
        res["python:insert_inbox_prefilled_state"] = "OK"
    except sqlite3.Error as x:
        res["python:insert_inbox_prefilled_state"] = f"{type(x).__name__}: {x}"
    res["python:insert_inbox_pending"] = submit(f, "agent:x", "create", {"header": {"type": "note"}, "slug": "beta"})
    f.close()
    res["cli:read"] = cli(p, "SELECT id, title FROM records;")
    res["cli:update_id"] = cli(p, f"UPDATE records SET id='pk_bbbbbbbbbbbbbbbbbbbb' WHERE id='{rid}';")
    res["cli:delete"] = cli(p, "DELETE FROM records;")
    res["cli:insert_inbox"] = cli(p, "INSERT INTO pk_inbox(principal,op,payload) VALUES('human:cli','create',"
                                     "'{\"header\":{\"type\":\"note\"},\"slug\":\"gamma\"}'); SELECT changes();")
    res["cli:trusted_schema"] = cli(p, "PRAGMA trusted_schema;")[1]
    OUT["1b_rerun"] = res
    for k in ("update_id", "update_body", "update_matching_no_row", "explain_update (prepare only)", "insert",
              "delete", "update_pk_names", "update_inbox_result", "update_pkf_meta_epoch"):
        assert "no such function: write_through_pk_inbox" in res[f"python:{k}"], (k, res[f"python:{k}"])
    assert "submit pending rows" in res["python:insert_inbox_prefilled_state"]
    assert res["cli:read"][0] == 0 and rid in res["cli:read"][1]
    assert res["cli:update_id"][0] == 1 and "no such function: write_through_pk_inbox" in res["cli:update_id"][2]
    assert res["cli:insert_inbox"][0] == 0
    # nothing changed: same id, same rev, header.id == id
    r = e.read(rid)
    assert r["token"] == tok and r["header"]["id"] == rid
    done = e.drain()
    assert [d[1] for d in done] == ["applied", "applied"], done


def test_engine_connection_identity_layers():
    """Even the engine connection (the function is registered) cannot break identity in SQL."""
    p, e = fresh()
    rid, tok = e.create({"type": "note", "title": "Alpha"}, "", "alpha")
    res = {}
    for k, sql, args in [
        ("update id", "UPDATE records SET id='pk_x' WHERE id=?", (rid,)),
        ("header with other id", "UPDATE records SET header=json_set(header,'$.id','pk_other') WHERE id=?", (rid,)),
        ("header without id", "UPDATE records SET header=json_remove(header,'$.id') WHERE id=?", (rid,)),
        ("header id as number", "UPDATE records SET header=json_set(header,'$.id',5) WHERE id=?", (rid,)),
        ("duplicate id keys, first matches", "UPDATE records SET header='{\"type\":\"note\",\"id\":\"'||id||'\",\"id\":\"pk_y\"}' WHERE id=?", (rid,)),
    ]:
        try:
            e.con.execute(sql, args)
            res[k] = "ACCEPTED"
        except sqlite3.Error as x:
            res[k] = str(x)
    res["verify_all after the duplicate-key write"] = e.verify_all()
    # the same probes against R5's CHECK exactly as written
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE r(id TEXT PRIMARY KEY, header TEXT CHECK (json_extract(header,'$.id') = id))")
    lit = {}
    for k, i, h in [("header without id", "pk_a", '{"type":"note"}'), ("header id as number", "5", '{"id":5}'),
                    ("duplicate id keys", "pk_a", '{"id":"pk_a","id":"pk_b"}')]:
        try:
            c.execute("INSERT INTO r VALUES(?,?)", (i, h))
            lit[k] = "ACCEPTED"
        except sqlite3.Error as x:
            lit[k] = str(x)
        c.execute("DELETE FROM r")
    res["R5 CHECK as written"] = lit
    c.execute("CREATE TABLE r2(id TEXT PRIMARY KEY, header TEXT CHECK "
              "(json_type(header,'$.id') = 'text' AND json_extract(header,'$.id') = id))")
    try:
        c.execute("INSERT INTO r2 VALUES('pk_a','{\"type\":\"note\"}')")
        res["json_type(...) = 'text' form, header without id"] = "ACCEPTED"
    except sqlite3.Error as x:
        res["json_type(...) = 'text' form, header without id"] = str(x)
    OUT["identity_layers"] = res
    assert "immutable" in res["update id"]
    assert "CHECK constraint failed" in res["header with other id"]
    assert "CHECK constraint failed" in res["header without id"]
    assert "CHECK constraint failed" in res["header id as number"]
    assert res["duplicate id keys, first matches"] == "ACCEPTED"     # SQL cannot see the duplicate
    assert any(x[1] == "id-mismatch" for x in res["verify_all after the duplicate-key write"])
    assert res["json_type(...) = 'text' form, header without id"] == "ACCEPTED"
    assert lit == {"header without id": "ACCEPTED", "header id as number": "ACCEPTED", "duplicate id keys": "ACCEPTED"}


def test_guard_bypass_and_detection():
    """The guard stops accidents, not a determined tool. What the engine can still detect."""
    p, e = fresh()
    rid, tok = e.create({"type": "note", "title": "Alpha"}, "one\n", "alpha")
    res = {}
    # (a) drop the trigger, then write
    rc = cli(p, "DROP TRIGGER records_guard_u; UPDATE records SET body='two' WHERE id='" + rid + "';")
    res["cli drop trigger + update"] = rc
    try:
        e.put(tok, {"type": "note", "title": "Alpha"}, "three\n")
        res["engine next write"] = "ACCEPTED"
    except store.SchemaTampered as x:
        res["engine next write"] = f"SchemaTampered: {x}"
    res["verify_all"] = e.verify_all()
    # (b) a tool registers the function itself: schema unchanged, writes succeed
    p2, e2 = fresh()
    rid2, tok2 = e2.create({"type": "note", "title": "B"}, "one\n", "beta")
    f = sqlite3.connect(p2, isolation_level=None)
    f.create_function("write_through_pk_inbox", 0, lambda: 1)
    f.execute("UPDATE records SET body='impersonated' WHERE id=?", (rid2,))
    e2.check_schema()
    res["impersonation: schema check"] = "passes (undetectable by schema)"
    res["impersonation: verify_all"] = e2.verify_all()
    # (c) dump and restore with the CLI (a backup tool) works: triggers come after the data
    dump = subprocess.run(["sqlite3", p2, ".dump"], capture_output=True, text=True).stdout
    r = subprocess.run(["sqlite3", os.path.join(TMP, "restored.sqlite")], input=dump, capture_output=True, text=True)
    res["cli .dump | sqlite3 restore"] = (r.returncode, r.stderr.strip()[:200])
    # (d) the engine with trusted_schema OFF cannot pass its own guard
    p3, e3 = fresh()
    e3.con.execute("PRAGMA trusted_schema=OFF")
    try:
        e3.create({"type": "note"}, "", "gamma")
        res["engine with trusted_schema=OFF"] = "ACCEPTED"
    except sqlite3.Error as x:
        res["engine with trusted_schema=OFF"] = str(x)
    OUT["bypass"] = res
    assert res["cli drop trigger + update"][0] == 0
    assert res["engine next write"].startswith("SchemaTampered")
    assert (rid, "rev-mismatch") in res["verify_all"]
    assert (rid2, "rev-mismatch") in res["impersonation: verify_all"]
    assert res["cli .dump | sqlite3 restore"][0] == 0
    assert "unsafe use of write_through_pk_inbox" in res["engine with trusted_schema=OFF"]


# ------------------------------------------------------------------ 1c rerun: deterministic ids
def test_1c_deterministic_ids_merge():
    pa, a = fresh()
    pb, b = fresh()
    ha = {"type": "message", "title": "Invoice from ACME", "captured": "2026-11-27T09:00:00Z",
          "external_ids": ["gmail:18c2f0a1", "x:1795"]}
    hb = {"type": "message", "title": "Invoice from ACME", "captured": "2026-11-27T09:00:04Z",
          "external_ids": ["x:1795", "GMAIL:18c2f0a1"]}
    ida, _ = a.create(ha, "", "invoice-from-acme")
    idb, _ = b.create(hb, "", "invoice-from-acme")
    # replicate by id (R1 semantics reduced to: same id -> one record with concurrent values)
    merged = {}
    for eng in (a, b):
        for rid, h, body, rev in eng.con.execute("SELECT id, header, body, rev FROM records"):
            merged.setdefault(rid, set()).add((codec.content_hash(codec.from_json(h), body), rev))
    shown = {rid: max(v)[0] for rid, v in merged.items()}
    other_vault = store.deterministic_id("pk_other_vault_000000", ["gmail:18c2f0a1"])
    again = raises("external-id-claimed", a.create, dict(ha), "", "invoice-from-acme-again")
    tok = a.read(ida)["token"]
    a.delete(tok)
    tomb = raises("external-id-tombstoned", a.create, dict(ha), "", "invoice-from-acme")
    via_other_system = store.deterministic_id(VAULT, ["imap:<abc@acme.example>"])
    OUT["1c_rerun"] = {"id_device_A": ida, "id_device_B": idb, "same_id": ida == idb,
                       "records_after_merge": len(merged), "concurrent_values": len(merged[ida]),
                       "shown_value_hash": shown[ida][:16],
                       "same message, other vault": other_vault,
                       "second import same device": again.code,
                       "re-import after delete": tomb.code,
                       "same message imported via another system": via_other_system}
    assert ida == idb and len(merged) == 1 and len(merged[ida]) == 2
    assert other_vault != ida and via_other_system != ida


# ------------------------------------------------------------------ inbox round trip
def test_inbox_round_trip():
    p, e = fresh()
    f = sqlite3.connect(p, isolation_level=None)          # the foreign tool
    res = {}
    s1 = submit(f, "agent:claude", "create", {"header": {"type": "task", "title": "Pay invoice"},
                                               "body": "Due Friday.\n", "slug": "pay-invoice"}, idem_key="k1")
    s1b = submit(f, "agent:claude", "create", {"header": {"type": "task", "title": "Pay invoice"},
                                                "body": "Due Friday.\n", "slug": "pay-invoice"}, idem_key="k1")
    s1c = submit(f, "agent:other", "create", {"header": {"type": "task", "title": "Other"}, "slug": "other-task"},
                 idem_key="k1")
    bad = {
        "unknown-type": submit(f, "agent:claude", "create", {"header": {"type": "nope"}, "slug": "x"}),
        "bad-slug": submit(f, "agent:claude", "create", {"header": {"type": "task"}, "slug": "con"}),
        "name-taken": submit(f, "agent:claude", "create", {"header": {"type": "task"}, "slug": "Pay-Invoice"}),
        "id-mismatch": submit(f, "agent:claude", "create", {"header": {"type": "task", "id": 7}, "slug": "seven"}),
        "bad-token": submit(f, "agent:claude", "put", {"header": {"type": "task"}}, token="forged"),
        "invalid-record": submit(f, "agent:claude", "create", {"slug": "no-header"}),
    }
    f.execute("INSERT INTO pk_inbox(principal, op, payload) VALUES('agent:claude','create',"
              "'{\"header\":{\"type\":\"task\",\"type\":\"note\"},\"slug\":\"dupe\"}')")
    bad["duplicate-key"] = f.execute("SELECT max(seq) FROM pk_inbox").fetchone()[0]
    done = e.drain()
    by = {d[0]: d for d in done}
    res["idempotent retry same seq"] = s1 == s1b
    res["same key other principal is separate"] = s1c != s1
    r1 = json.loads(f.execute("SELECT result FROM pk_inbox WHERE seq=?", (s1,)).fetchone()[0])
    res["create"] = r1
    res["rejections"] = {k: by[v][2].get("error") for k, v in bad.items()}
    assert by[s1][1] == "applied" and by[s1c][1] == "applied"
    for k, v in bad.items():
        assert by[v][1] == "rejected" and by[v][2]["error"] == k, (k, by[v])
    # put with the token from the result, then a stale token
    tok1 = r1["token"]
    s2 = submit(f, "agent:claude", "put", {"header": {"type": "task", "title": "Pay invoice", "status": "doing"},
                                            "body": "Due Friday.\n"}, token=tok1)
    e.drain()
    r2 = json.loads(f.execute("SELECT state, result FROM pk_inbox WHERE seq=?", (s2,)).fetchone()[1])
    s3 = submit(f, "agent:claude", "put", {"header": {"type": "task", "title": "Pay", "status": "done"},
                                            "body": ""}, token=tok1)
    e.drain()
    st3, r3 = f.execute("SELECT state, result FROM pk_inbox WHERE seq=?", (s3,)).fetchone()
    r3 = json.loads(r3)
    s4 = submit(f, "agent:claude", "put", {"header": {"type": "task", "title": "Pay", "status": "done"},
                                            "body": ""}, token=r3["current"])
    e.drain()
    st4 = f.execute("SELECT state FROM pk_inbox WHERE seq=?", (s4,)).fetchone()[0]
    res["put"] = r2.get("ok")
    res["stale put"] = (st3, r3["error"], r3["component"])
    res["retry with current token"] = st4
    # an epoch bump (a transition activated) makes a token stale even with the same rev and path
    tok = e.read(r1["id"])["token"]
    e.bump_epoch()
    s5 = submit(f, "agent:claude", "delete", token=tok)
    e.drain()
    r5 = json.loads(f.execute("SELECT result FROM pk_inbox WHERE seq=?", (s5,)).fetchone()[0])
    res["delete with pre-transition token"] = (r5["error"], r5["component"])
    OUT["inbox"] = res
    assert r2["ok"] and (st3, r3["error"], r3["component"]) == ("rejected", "stale-token", "rev") and st4 == "applied"
    assert (r5["error"], r5["component"]) == ("stale-token", "epoch")


def test_inbox_atomic_with_result():
    """The record change and the inbox result commit together or not at all."""
    p, e = fresh()
    f = sqlite3.connect(p, isolation_level=None)
    s = submit(f, "agent:x", "create", {"header": {"type": "task", "title": "T"}, "slug": "atomic"})
    e.con.execute("CREATE TEMP TRIGGER boom BEFORE UPDATE ON main.pk_inbox WHEN NEW.state='applied' "
                  "BEGIN SELECT RAISE(ABORT,'crash before result'); END")
    try:
        e.drain()
        crashed = False
    except sqlite3.Error:
        crashed = True
    e.con.execute("DROP TRIGGER temp.boom")
    after = (f.execute("SELECT state FROM pk_inbox WHERE seq=?", (s,)).fetchone()[0],
             f.execute("SELECT count(*) FROM records").fetchone()[0],
             f.execute("SELECT count(*) FROM pk_names").fetchone()[0])
    e.drain()
    final = (f.execute("SELECT state FROM pk_inbox WHERE seq=?", (s,)).fetchone()[0],
             f.execute("SELECT count(*) FROM records").fetchone()[0])
    OUT["inbox_atomic"] = {"crashed": crashed, "after crash (state, records, names)": after, "after redrain": final}
    assert crashed and after == ("pending", 0, 0) and final == ("applied", 1)


def test_concurrent_engine_write_vs_drain():
    p, e = fresh()
    rid, tok0 = e.create({"type": "task", "title": "T", "status": "todo"}, "", "race")
    f = sqlite3.connect(p, isolation_level=None)
    other = Engine(p, VAULT, TYPES)              # a second engine connection (another verb, same device)
    other.expect_fingerprint(e._fingerprint())
    s = submit(f, "agent:x", "put", {"header": {"type": "task", "title": "T", "status": "inbox-edit"}}, token=tok0)
    holding = threading.Event()

    def writer():
        other.con.execute("BEGIN IMMEDIATE")
        holding.set()
        other._put(tok0, {"type": "task", "title": "T", "status": "engine-edit"}, "")
        time.sleep(0.3)
        other.con.execute("COMMIT")
    th = threading.Thread(target=writer)
    th.start()
    holding.wait()
    t0 = time.perf_counter()
    e.drain()
    waited = time.perf_counter() - t0
    th.join()
    st, r = f.execute("SELECT state, result FROM pk_inbox WHERE seq=?", (s,)).fetchone()
    r = json.loads(r)
    status = e.read(rid)["header"]["status"]
    # reverse order: the drain wins, then an engine write holding the old token loses
    rid2, tokb = e.create({"type": "task", "title": "U", "status": "todo"}, "", "race-2")
    s2 = submit(f, "agent:x", "put", {"header": {"type": "task", "title": "U", "status": "inbox-edit"}}, token=tokb)
    e.drain()
    lost = raises("stale-token", other.put, tokb, {"type": "task", "title": "U", "status": "engine-edit"}, "")
    OUT["concurrency"] = {"drain waited s": round(waited, 3), "inbox item": (st, r.get("error"), r.get("component")),
                          "record status": status,
                          "reverse order: engine write with old token": (lost.code, lost.detail["component"]),
                          "reverse order: record status": e.read(rid2)["header"]["status"]}
    assert waited >= 0.25 and st == "rejected" and r["component"] == "rev" and status == "engine-edit"
    assert e.read(rid2)["header"]["status"] == "inbox-edit"


def test_tokens_on_every_engine_write():
    p, e = fresh()
    rid, t1 = e.create({"type": "doc", "title": "A", "area": "api"}, "", "index")
    _, t2 = e.put(t1, {"type": "doc", "title": "A2", "area": "api"}, "")
    res = {"stale rev": raises("stale-token", e.put, t1, {"type": "doc", "title": "A3", "area": "api"}, "").detail["component"]}
    _, t3 = e.put(t2, {"type": "doc", "title": "A2", "area": "v2"}, "")        # a move: path changes
    res["after move, token before move"] = raises("stale-token", e.delete, t2).detail["component"]
    forged = store.make_token(rid, store.parse_token(t3)["rev"], "table", "docs/api/index.md", e.epoch())
    res["same rev, old placement"] = raises("stale-token", e.delete, forged).detail["component"]
    e.bump_epoch()
    res["after epoch bump"] = raises("stale-token", e.delete, t3).detail["component"]
    t4 = e.read(rid)["token"]
    e.delete(t4)
    res["after delete"] = raises("stale-token", e.put, t4, {"type": "doc", "area": "v2"}, "").detail["component"]
    OUT["tokens"] = res
    assert res == {"stale rev": "rev", "after move, token before move": "path", "same rev, old placement": "path",
                   "after epoch bump": "epoch", "after delete": "id"}


if __name__ == "__main__":
    fails = 0
    try:
        for name, fn in list(globals().items()):
            if name.startswith("test_"):
                try:
                    fn()
                    print("PASS", name)
                except Exception as x:
                    fails += 1
                    import traceback
                    traceback.print_exc()
                    print("FAIL", name, x)
        print(json.dumps(OUT, ensure_ascii=False, indent=1, default=str))
    finally:
        shutil.rmtree(TMP)
    sys.exit(1 if fails else 0)
