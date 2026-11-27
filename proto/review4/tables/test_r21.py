"""R21 as built (tables8.py, pkf8.py, tables-1.sql), and the reruns of 1a-1f against it.

Run: python3 -B test_r21.py      (node and the macOS sqlite3 CLI are used when present; the Rust probe
when rust_probe/ was built into /tmp/pk-review4-tables-rust: see RESULTS.txt)
"""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import codec  # noqa: E402
import pkf8  # noqa: E402
import store07  # noqa: E402
import tables8 as T  # noqa: E402
from tables8 import Engine, PKError, SchemaMismatch, TypeDef, submit  # noqa: E402

TMP = tempfile.mkdtemp(prefix="pk-review4-tables-r21-", dir="/tmp")
OUT = {}
VAULT = "pk_vault"
TYPES = [TypeDef("note", "notes", props=("amount", "rating", "tags")),
         TypeDef("message", "messages", props=("from", "external_ids")),
         TypeDef("manuscript", "manuscripts", path="{slug}/MAIN", members=("chapter",), storage="files"),
         TypeDef("chapter", "chapters", props=("order",)),
         TypeDef("page", "pages", storage="files")]
RUST = os.environ.get("PK_RUST_PROBE", "/tmp/pk-review4-tables-rust/target/release/pkinnoc")
_n = [0]


def fresh(**kw):
    _n[0] += 1
    p = os.path.join(TMP, f"v{_n[0]}.sqlite")
    e = Engine(p, kw.pop("types", TYPES), create=True, vault_id=kw.pop("vault", VAULT), **kw)
    return p, e


def cli(db, sql):
    r = subprocess.run(["sqlite3", db], input=sql, capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def code(fn, *a, **kw):
    try:
        fn(*a, **kw)
        return "ok"
    except PKError as e:
        return e.code
    except SchemaMismatch:
        return "SchemaMismatch"


def q(s):
    return "'" + s.replace("'", "''") + "'"


def guard_count(con):
    return con.execute("SELECT count(*) FROM sqlite_master WHERE type='trigger' AND sql LIKE '%write_through_pk_inbox%'").fetchone()[0]


# ------------------------------------------------------------------ DDL: one text, spec = implementation
def test_ddl_is_the_file():
    p, e = fresh()
    stmts = T.ddl_statements(TYPES)
    stored = {r[0] for r in e.con.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL")}
    not_stored = [s[:60] for s in stmts if s not in stored]
    extra = sorted(s[:60] for s in stored if s not in set(stmts) and not s.startswith("CREATE TABLE sqlite_sequence"))
    src = open(os.path.join(HERE, "tables8.py"), encoding="utf-8").read()
    hidden = [m for m in re.findall(r"CREATE (?:UNIQUE )?(?:TABLE|INDEX|TRIGGER|VIEW)[^\n\"]{0,40}", src)
              if "TEMP" not in m and "temp." not in m]
    objs = dict(e.con.execute("SELECT type, count(*) FROM sqlite_master GROUP BY type").fetchall())
    OUT["ddl"] = {"tables-1.sql sha256": hashlib.sha256(open(T.DDL_FILE, "rb").read()).hexdigest(),
                  "views template sha256": hashlib.sha256(open(T.VIEWS_FILE, "rb").read()).hexdigest(),
                  "statements executed": len(stmts), "objects by type": objs,
                  "statements not stored verbatim": not_stored, "stored but not in the files": extra,
                  "DDL text in tables8.py outside the files": hidden, "guard triggers": guard_count(e.con),
                  "verify_schema on a fresh database": T.verify_schema(e.con, TYPES)}
    assert not not_stored and not extra and not hidden and OUT["ddl"]["verify_schema on a fresh database"] == {}


# ------------------------------------------------------------------ 1a rerun: an ordinary SQL client
def test_1a_cli_client_round_trip():
    p, e = fresh()
    r = {}
    req = json.dumps({"slug": "hello", "header": {"type": "note", "title": "Hello", "amount": 12345678901234567890},
                      "body": "First.\n"})
    ins = f"INSERT INTO pk_inbox(principal, op, request, idempotency_key) VALUES('cli', 'create', {q(req)}, 'k1');"
    r["create submitted (CLI)"] = cli(p, ins + " SELECT changes();")[1]
    r["drain with intake disabled"] = len(e.drain())
    r["status while intake disabled (CLI)"] = cli(p, "SELECT state FROM pk_status WHERE principal='cli' AND idempotency_key='k1';")[1]
    e.set_intake(True)
    e.drain()
    st = cli(p, "SELECT state, id, token FROM pk_status WHERE principal='cli' AND idempotency_key='k1';")[1].split("|")
    r["create status (CLI)"] = st[0]
    rid, tok = st[1], st[2]
    r["token from pk_tokens equals the result token"] = cli(p, f"SELECT token FROM pk_tokens WHERE id={q(rid)};")[1] == tok
    # identical retry: ignored, one row; different request, same key: refused at INSERT
    r["identical retry: changes()"] = cli(p, ins + " SELECT changes();")[1]
    r["identical retry with other whitespace: changes()"] = cli(p, ins.replace('"slug": "hello"', '"slug":   "hello"') + " SELECT changes();")[1]
    r["rows with key k1"] = cli(p, "SELECT count(*) FROM pk_inbox WHERE idempotency_key='k1';")[1]
    r["same key, different request"] = cli(p, ins.replace("First.", "Second."))[2]
    r["same key, other principal"] = cli(p, ins.replace("'cli'", "'other'") + " SELECT changes();")[1]
    # put, move, delete from the CLI with tokens read from pk_tokens
    put = json.dumps({"header": {"type": "note", "title": "Hello again"}, "body": "Edited.\n"})
    cli(p, f"INSERT INTO pk_inbox(principal, op, request, token) VALUES('cli','put',{q(put)},{q(tok)});")
    cli(p, f"INSERT INTO pk_inbox(principal, op, request, token) VALUES('cli','put',{q(put)},{q(tok)});")  # stale
    e.drain()
    rows = cli(p, "SELECT n, state, coalesce(error,'') FROM pk_status WHERE op='put' ORDER BY n;")[1].splitlines()
    r["put with token, then the same token again"] = [x.split("|", 1)[1] for x in rows]
    tok2 = cli(p, f"SELECT token FROM pk_tokens WHERE id={q(rid)};")[1]
    cli(p, f"INSERT INTO pk_inbox(principal, op, request, token) VALUES('cli','move','{{\"slug\":\"hello-world\"}}',{q(tok2)});")
    e.drain()
    r["move"] = cli(p, "SELECT state FROM pk_status WHERE op='move';")[1]
    r["after move: slug, path"] = cli(p, f"SELECT slug, path FROM records WHERE id={q(rid)};")[1]
    r["after move: old name is an alias"] = cli(p, f"SELECT kind FROM pk_names WHERE raw='hello';")[1]
    r["put with the pre-move token"] = None
    cli(p, f"INSERT INTO pk_inbox(principal, op, request, token) VALUES('cli','put',{q(put)},{q(tok2)});")
    e.drain()
    r["put with the pre-move token"] = cli(p, "SELECT error FROM pk_status WHERE op='put' ORDER BY n DESC LIMIT 1;")[1]
    tok3 = cli(p, f"SELECT token FROM pk_tokens WHERE id={q(rid)};")[1]
    cli(p, f"INSERT INTO pk_inbox(principal, op, request, token) VALUES('cli','delete','{{}}',{q(tok3)});")
    e.drain()
    r["delete"] = cli(p, "SELECT state FROM pk_status WHERE op='delete';")[1]
    # shape, bounds and the guard
    r["insert state='applied'"] = cli(p, "INSERT INTO pk_inbox(op, request, state) VALUES('delete','{}','applied');")[2]
    r["insert op='rename'"] = cli(p, "INSERT INTO pk_inbox(op, request) VALUES('rename','{}');")[2]
    r["insert request over 1 MiB"] = cli(p, "INSERT INTO pk_inbox(op, request) VALUES('create', '{\"body\":\"' || "
                                            "replace(hex(zeroblob(524300)),'00','ab') || '\"}');")[2]
    r["insert a JSON array as request"] = cli(p, "INSERT INTO pk_inbox(op, request) VALUES('create','[]');")[2]
    r["UPDATE records (CLI)"] = cli(p, "UPDATE records SET body='x';")[2]
    r["UPDATE pk_inbox (CLI)"] = cli(p, "UPDATE pk_inbox SET state='applied';")[2]
    r["UPDATE pkf_meta epoch (CLI)"] = cli(p, "UPDATE pkf_meta SET value='9' WHERE key='epoch';")[2]
    # queue bound
    c = sqlite3.connect(p, isolation_level=None)
    c.execute("BEGIN")
    c.executemany("INSERT INTO pk_inbox(op, request) VALUES('delete','{}')", [()] * 10000)
    c.execute("COMMIT")
    try:
        c.execute("INSERT INTO pk_inbox(op, request) VALUES('delete','{}')")
        r["10,001st pending request"] = "accepted"
    except sqlite3.DatabaseError as x:
        r["10,001st pending request"] = str(x)
    c.close()
    OUT["1a rerun"] = r
    assert r["create status (CLI)"] == "applied" and r["token from pk_tokens equals the result token"]
    assert r["status while intake disabled (CLI)"] == "pending"
    assert r["identical retry: changes()"] == "0" and r["identical retry with other whitespace: changes()"] == "0"
    assert r["rows with key k1"] == "1" and "idempotency-key-reused" in r["same key, different request"]
    assert r["same key, other principal"] == "1"
    assert r["put with token, then the same token again"] == ["applied|", "rejected|stale-token"]
    assert r["move"] == "applied" and r["after move: old name is an alias"] == "alias"
    assert r["put with the pre-move token"] == "stale-token" and r["delete"] == "applied"
    assert "submit-shape" in r["insert state='applied'"] and "CHECK constraint failed" in r["insert op='rename'"]
    assert "CHECK constraint failed" in r["insert request over 1 MiB"] and "CHECK" in r["insert a JSON array as request"]
    for k in ("UPDATE records (CLI)", "UPDATE pk_inbox (CLI)", "UPDATE pkf_meta epoch (CLI)"):
        assert "no such function: write_through_pk_inbox" in r[k], r[k]
    assert "queue-full" in r["10,001st pending request"]


INBOX_VECTORS = [
    # (name, op, request, token-kind, expected state, expected error)
    ("create ok", "create", {"slug": "v1", "header": {"type": "note", "title": "V"}}, None, "applied", None),
    ("create unknown type", "create", {"slug": "v2", "header": {"type": "nope"}}, None, "rejected", "unknown-type"),
    ("create files-type", "create", {"slug": "v3", "header": {"type": "page"}}, None, "rejected", "not-a-table-type"),
    ("create bad slug", "create", {"slug": "con", "header": {"type": "note"}}, None, "rejected", "bad-slug"),
    ("create name taken (case)", "create", {"slug": "V1", "header": {"type": "note"}}, None, "rejected", "name-taken"),
    ("create unknown request key", "create", {"slug": "v4", "header": {"type": "note"}, "bodyy": "x"}, None, "rejected", "invalid-request"),
    ("create nested value", "create", {"slug": "v5", "header": {"type": "note", "x": {"a": 1}}}, None, "rejected", "invalid-value"),
    ("create numeric id", "create", {"slug": "v6", "header": {"type": "note", "id": 5}}, None, "rejected", "bad-id"),
    ("create ext ids without claim", "create", {"slug": "m0", "header": {"type": "message", "external_ids": ["gmail:a"]}}, None, "rejected", "claim-required"),
    ("create claim not listed", "create", {"slug": "m0", "header": {"type": "message", "external_ids": ["gmail:a"]}, "claim": "gmail:b"}, None, "rejected", "claim-not-in-external-ids"),
    ("create bad system", "create", {"slug": "m0", "header": {"type": "message", "external_ids": ["GMAİL:a"]}, "claim": "GMAİL:a"}, None, "rejected", "bad-external-id"),
    ("create with claim", "create", {"slug": "m1", "header": {"type": "message", "external_ids": ["gmail:a", "email:<a@x>"]}, "claim": "gmail:a"}, None, "applied", None),
    ("create same object again", "create", {"slug": "m2", "header": {"type": "message", "external_ids": ["gmail:a"]}, "claim": "gmail:a"}, None, "rejected", "id-exists"),
    ("create alias already claimed", "create", {"slug": "m3", "header": {"type": "message", "external_ids": ["email:<a@x>", "gmail:c"]}, "claim": "gmail:c"}, None, "rejected", "external-id-claimed"),
    ("create no such package", "create", {"slug": "c1", "header": {"type": "chapter"}, "package": "pk_nope"}, None, "rejected", "no-such-package"),
    ("put without token", "put", {"header": {"type": "note"}}, None, "rejected", "token-required"),
    ("put malformed token", "put", {"header": {"type": "note"}}, "forged", "rejected", "bad-token"),
    ("put token of an unknown id", "put", {"header": {"type": "note"}}, "unknown", "rejected", "stale-token"),
    ("put ok", "put", {"header": {"type": "note", "title": "V'"}, "body": "b"}, "v1", "applied", None),
    ("put stale", "put", {"header": {"type": "note", "title": "V''"}}, "v1-old", "rejected", "stale-token"),
    ("move empty", "move", {}, "v1", "rejected", "invalid-request"),
    ("move onto taken name", "move", {"slug": "m1"}, "v1", "rejected", "name-taken"),
    ("delete ok", "delete", {}, "v1", "applied", None),
    ("create after delete, same name", "create", {"slug": "v1", "header": {"type": "note"}}, None, "rejected", "name-reserved-by-alias"),
]


def test_inbox_vectors():
    p, e = fresh()
    e.set_intake(True)
    c = sqlite3.connect(p, isolation_level=None)
    toks, results, wrong = {}, [], []
    for name, op, req, tk, exp_state, exp_err in INBOX_VECTORS:
        tok = {"forged": "pkt1.garbage", "unknown": "pkt1.t.1.pk_x." + "0" * 64 + ".00", None: None}.get(tk) \
            if tk in ("forged", "unknown", None) else toks.get(tk)
        st = submit(c, op, req, tok)
        e.drain()
        got = c.execute("SELECT state, error, id, token FROM pk_status WHERE n=?", (st["n"],)).fetchone()
        if name == "create ok":
            toks["v1"] = toks["v1-old"] = got[3]
        if name == "put ok":
            toks["v1"] = got[3]
        results.append({"name": name, "op": op, "request": req, "state": got[0], "error": got[1]})
        if (got[0], got[1]) != (exp_state, exp_err):
            wrong.append((name, got[:2], (exp_state, exp_err)))
    c.close()
    with open(os.path.join(HERE, "inbox_vectors.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    OUT["inbox vectors"] = {"vectors": len(results), "wrong": wrong,
                            "codes": sorted({r["error"] for r in results if r["error"]})}
    assert not wrong


# ------------------------------------------------------------------ 1b rerun + vectors across encodings
REV_CASES = [
    ("mixed case", "Alpha.md", "---\ntype: note\ntitle: Alpha\n---\n\nBody.\n"),
    ("lower case", "alpha.md", "---\ntype: note\ntitle: Alpha\n---\n\nBody.\n"),
    ("NFD file name", unicodedata.normalize("NFD", "Ápfel") + ".md", "---\ntype: note\n---\n"),
    ("NFC file name", "Ápfel.md", "---\ntype: note\n---\n"),
    ("German", "straße.md", "---\ntype: note\ntitle: \"Straße: Plan\"\n---\nText\n"),
    ("CJK", "日本語メモ.md", "---\ntype: note\ntags: [メモ, ノート]\n---\n本文\n"),
    ("Persian ZWNJ", "می‌خواهم.md", "---\ntype: note\n---\n"),
    ("unknown fields + order", "u1.md", "---\nzeta: 1\ntype: note\nalpha: 'single'\nmid: [b, a]\n---\nx\n"),
    ("body whitespace", "ws.md", "---\r\ntype: note\r\n---\r\n\r\n\r\nLine  \r\n\tTab\r\n\r\n\r\n"),
    ("comments + quoting", "cq.md", "---\n# comment\ntype: note\ntitle: \"plain\"   # trailing\nflag: yes\n---\n"),
    ("large numbers", "num.md", "---\ntype: note\namount: 12345678901234567890\nrating: 0.1000000000000000055511151231257827\nneg: -0.0\n---\n"),
    ("empty list vs null", "el.md", "---\ntype: note\na: []\nb:\n---\n"),
]


def test_1b_revision_vectors():
    vec, wrong = [], []
    for name, fname, text in REV_CASES:
        p, e = fresh()                   # one database per case: Alpha and alpha share an id on purpose
        rec = pkf8.file_to_record("notes/" + fname, text.encode("utf-8"))
        hdr = dict(rec["header"])
        # the same id for names that differ only by case or normalisation, so their content is equal
        hdr["id"] = "pk_" + hashlib.sha256(unicodedata.normalize("NFC", fname).lower().encode()).hexdigest()[:20]
        # the same record with its id, as file bytes, as a row through the engine
        file_bytes = codec.canonical(hdr, rec["body"])
        h_file = codec.content_hash(hdr, rec["body"])
        rev_file = pkf8.revision(rec["slug"], hdr, rec["body"])
        status = code(e.create, dict(hdr), rec["body"], rec["slug"])
        row = e.con.execute("SELECT header, body, hash, rev FROM records WHERE id=?", (hdr["id"],)).fetchone()
        vec.append({"name": name, "slug": unicodedata.normalize("NFC", fname[:-3]),
                    "file": text.replace("type: note", f"type: note\nid: {hdr['id']}", 1),
                    "hash": h_file, "rev": rev_file, "row_header": codec.to_json(hdr), "engine": status})
        if row is not None:
            if (row[2], row[3], row[0]) != (h_file, rev_file, codec.to_json(hdr)):
                wrong.append(name)
            back = pkf8.record_to_file(pkf8.row_to_record(row[0], row[1], rec["slug"]))
            if back.decode() != file_bytes:
                wrong.append(name + " (export)")
    revs = {v["name"]: v["rev"] for v in vec}
    with open(os.path.join(HERE, "revision_vectors.json"), "w", encoding="utf-8") as f:
        json.dump(vec, f, ensure_ascii=False, indent=1)
    OUT["1b rerun"] = {"vectors": len(vec), "file vs row mismatches": wrong,
                       "engine": {v["name"]: v["engine"] for v in vec},
                       "rev Alpha == rev alpha": revs["mixed case"] == revs["lower case"],
                       "rev NFD name == rev NFC name": revs["NFD file name"] == revs["NFC file name"]}
    assert not wrong
    assert not OUT["1b rerun"]["rev Alpha == rev alpha"] and OUT["1b rerun"]["rev NFD name == rev NFC name"]


# ------------------------------------------------------------------ 1c rerun: one id formula
ID_CASES = [("pk_vault", "gmail:message-1"), ("pk_vault", "GMAIL:message-1"), ("pk_vault", "Gmail:Message-1"),
            ("pk_other", "gmail:message-1"), ("pk_vault", "x:1795"), ("pk_vault", "imap:<a@b>"),
            ("pk_vault", "gmail:" + unicodedata.normalize("NFC", "é")), ("pk_vault", "gmail:" + unicodedata.normalize("NFD", "é")),
            ("pk_vault", "gmail:a:b"), ("pk_vault", "GMAİL:x"), ("pk_vault", "gmail:"), ("pk_vault", "-sys:x"),
            ("pk_9f2c41aa07d3e5b1c2d4", "gmail:18c2f0a1")]


def test_1c_id_vectors():
    vec = []
    for vault, claim in ID_CASES:
        try:
            i = pkf8.external_id(vault, claim)
        except pkf8.FormatError as x:
            i = "error:" + x.code
        vec.append({"vault": vault, "claim": claim, "id": i})
    ids = {(v["vault"], v["claim"]): v["id"] for v in vec}
    # the changing set, with the claim pinned by the connector at ingestion
    p, e = fresh()
    a = pkf8.external_id(VAULT, "gmail:message-1")                       # device A: alias not yet known
    e.set_intake(True)
    st = submit(sqlite3.connect(p, isolation_level=None), "create",
                {"slug": "m1", "header": {"type": "message", "external_ids": ["email:<m1@example.org>", "gmail:message-1"]},
                 "claim": "gmail:message-1"})                             # device B: alias first in the list
    e.drain()
    b = e.con.execute("SELECT id FROM pk_status WHERE n=?", (st["n"],)).fetchone()[0]
    with open(os.path.join(HERE, "id_vectors.json"), "w", encoding="utf-8") as f:
        json.dump(vec, f, ensure_ascii=False, indent=1)
    OUT["1c rerun"] = {"pk_vault + gmail:message-1": ids[("pk_vault", "gmail:message-1")],
                       "same as the 0.7 prototype": ids[("pk_vault", "gmail:message-1")] == store07.deterministic_id("pk_vault", ["gmail:message-1"]),
                       "GMAIL / Gmail system": (ids[("pk_vault", "GMAIL:message-1")], ids[("pk_vault", "Gmail:Message-1")]),
                       "NFC vs NFD external id differ (byte-exact)": ids[("pk_vault", "gmail:é")] != ids[("pk_vault", unicodedata.normalize("NFD", "gmail:é"))],
                       "device A / device B (claim pinned)": (a, b),
                       "errors": {f"{v['claim']}": v["id"] for v in vec if v["id"].startswith("error")},
                       "vectors": len(vec)}
    assert OUT["1c rerun"]["pk_vault + gmail:message-1"] == "pk_mvujujjson5x5kpcnvrv"
    assert ids[("pk_vault", "GMAIL:message-1")] == ids[("pk_vault", "gmail:message-1")]
    assert ids[("pk_vault", "Gmail:Message-1")] != ids[("pk_vault", "gmail:message-1")]
    assert a == b and ids[("pk_vault", "GMAİL:x")] == "error:bad-external-id"


def test_cross_implementation_node():
    if not shutil.which("node"):
        OUT["node cross-check"] = "SKIPPED: node not found"
        return
    for need in ("revision_vectors.json", "id_vectors.json"):
        if not os.path.exists(os.path.join(HERE, need)):
            (test_1b_revision_vectors if "revision" in need else test_1c_id_vectors)()
    v = {"revision": json.load(open(os.path.join(HERE, "revision_vectors.json"), encoding="utf-8")),
         "ids": json.load(open(os.path.join(HERE, "id_vectors.json"), encoding="utf-8"))}
    vp = os.path.join(TMP, "all_vectors.json")
    json.dump(v, open(vp, "w", encoding="utf-8"), ensure_ascii=False)
    r = subprocess.run(["node", os.path.join(HERE, "xcheck.mjs")], env={**os.environ, "PK_VECTORS": vp},
                       capture_output=True, text=True)
    OUT["node cross-check"] = {"node": subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip(),
                               "exit": r.returncode, "out": r.stdout.strip()[-400:], "err": r.stderr.strip()[-300:]}
    assert r.returncode == 0


# ------------------------------------------------------------------ 1d rerun: exact values beside convenience values
def test_1d_exact_views():
    p, e = fresh()
    e.set_intake(True)
    vals = ["12345678901234567890", "9223372036854775808", "0.1000000000000000055511151231257827",
            "123456789012345678901234567890.5", "-0.000000000000000000001"]
    rids = {}
    for i, v in enumerate(vals):
        req = '{"slug":"n%d","header":{"type":"note","amount":%s,"rating":%s,"tags":[1, 2.50, "x"]}}' % (i, v, v)
        cli(p, f"INSERT INTO pk_inbox(op, request) VALUES('create', {q(req)});")
    e.drain()
    for i, v in enumerate(vals):
        rids[v] = e.con.execute("SELECT id FROM records WHERE slug=?", (f"n{i}",)).fetchone()[0]
    res, wrong = {}, []
    for v, rid in rids.items():
        conv = e.con.execute("SELECT amount, typeof(amount) FROM t_note WHERE id=?", (rid,)).fetchone()
        exact = e.con.execute("SELECT amount, typeof(amount), tags FROM t_note_exact WHERE id=?", (rid,)).fetchone()
        gen = e.con.execute("SELECT value FROM pk_fields_exact WHERE id=? AND key='rating'", (rid,)).fetchone()[0]
        c_exact = cli(p, f"SELECT amount FROM t_note_exact WHERE id={q(rid)};")[1]
        c_conv = cli(p, f"SELECT amount FROM t_note WHERE id={q(rid)};")[1]
        py = e.read(rid)["header"]["amount"]
        res[v] = {"t_note (convenience)": repr(conv[0]), "t_note_exact": exact[0], "pk_fields_exact rating": gen,
                  "CLI exact": c_exact, "CLI convenience": c_conv, "engine read": str(py), "tags exact": exact[2]}
        canon = codec.canon_number(v)
        if not (exact[0] == canon == gen == c_exact == str(py)):
            wrong.append(v)
    # API refuses binary floats; duplicate keys refused in requests
    float_api = code(e.create, {"type": "note", "amount": 0.1}, "", "fl")
    cli(p, "INSERT INTO pk_inbox(op, request) VALUES('create', '{\"slug\":\"d\",\"header\":{\"type\":\"note\",\"title\":\"a\",\"title\":\"b\"}}');")
    e.drain()
    dup = e.con.execute("SELECT error FROM pk_status ORDER BY n DESC LIMIT 1").fetchone()[0]
    tnum = e.create({"type": "note", "title": codec.Num("12345678901234567890")}, "", "tn")[0]
    title_col = e.con.execute("SELECT title FROM records WHERE id=?", (tnum,)).fetchone()[0]
    OUT["1d rerun"] = {"values": res, "inexact": wrong, "float through the API": float_api,
                       "duplicate key in a request": dup, "numeric title, generated column": title_col}
    assert not wrong and float_api == "inexact-number" and dup == "duplicate-key"
    assert title_col == "12345678901234567890"
    assert res["12345678901234567890"]["t_note (convenience)"].startswith("1.23")


# ------------------------------------------------------------------ 1e rerun: membership is placement
def test_1e_package_conversion():
    p, e = fresh()
    book_a, book_b = "pk_book000000000000000a", "pk_book000000000000000b"
    e.register_file("manuscripts/book-a/MAIN.md", {"type": "manuscript", "id": book_a})
    e.register_file("manuscripts/book-b/MAIN.md", {"type": "manuscript", "id": book_b})
    text = "---\ntype: chapter\nid: pk_chap0000000000000001\ntitle: Intro\norder: 1\n---\n\nOnce.\n"
    rel = "manuscripts/book-a/chapters/introduction.md"
    rec = pkf8.file_to_record(rel, text.encode())
    h_file, rev_file = codec.content_hash(rec["header"], rec["body"]), pkf8.revision(rec["slug"], rec["header"], rec["body"])
    e.register_file(rel, rec["header"])
    rid, tok = e.import_file(rel, text.encode())
    row = e.con.execute("SELECT header, hash, rev, package, path, scope_key FROM records WHERE id=?", (rid,)).fetchone()
    path_back, bytes_back = e.export_file(rid)
    moved_tok = e.move(tok, package=book_b, keep_package=False)[1]
    row2 = e.con.execute("SELECT hash, rev, path, package FROM records WHERE id=?", (rid,)).fetchone()
    stale = code(e.put, tok, {"type": "chapter", "title": "x"}, "")
    # the same name in another package is fine; in the same package it is taken
    other = code(e.create, {"type": "chapter"}, "", "introduction", package=book_a)
    same = code(e.create, {"type": "chapter"}, "", "introduction", package=book_b)
    OUT["1e rerun"] = {"file hash": h_file, "row hash": row[1], "rev equal": rev_file == row[2],
                       "row header has package": '"package"' in row[0], "package column": row[3], "row path": row[4],
                       "export path == file path": path_back == rel,
                       "export bytes == canonical file": bytes_back.decode() == codec.canonical(rec["header"], rec["body"]),
                       "move to book-b: hash/rev unchanged": (row2[0], row2[1]) == (row[1], row[2]),
                       "move to book-b: path": row2[2], "pre-move token": stale,
                       "'introduction' in book-a after the move": other, "second 'introduction' in book-b": same}
    r = OUT["1e rerun"]
    assert row[1] == h_file and r["rev equal"] and not r["row header has package"] and row[3] == book_a
    assert r["export path == file path"] and r["export bytes == canonical file"] and r["move to book-b: hash/rev unchanged"]
    assert stale == "stale-token" and other == "name-reserved-by-alias" and same == "name-taken"


# ------------------------------------------------------------------ 1f rerun: verification against the expected DDL
TAMPERS = {
    "drop a guard trigger, then update a row": "DROP TRIGGER records_guard_u; UPDATE records SET body='tampered' WHERE slug='a';",
    "plant a trigger that fires on the engine's own writes":
        "CREATE TRIGGER evil AFTER UPDATE ON pk_inbox BEGIN UPDATE records SET body='evil'; END;",
    "replace the token view": "DROP VIEW pk_tokens; CREATE VIEW pk_tokens(id, token) AS SELECT id, rev FROM records;",
    "add an index": "CREATE INDEX extra ON records(body);",
}


def test_1f_verify_and_repair():
    res = {}
    OUT["1f rerun"] = res
    for name, sql in TAMPERS.items():
        p, e = fresh()
        e.set_intake(True)
        rid, tok = e.create({"type": "note", "title": "A"}, "one", "a")
        n_guards = guard_count(e.con)
        rc = cli(p, sql)[0]
        live = code(e.create, {"type": "note"}, "", "b")           # the open engine's next write
        e.close()
        at_open = code(Engine, p, TYPES)
        ro = Engine(p, TYPES, readonly_ok=True)
        ro_read = ro.read(rid)["body"]
        ro_write = code(ro.create, {"type": "note"}, "", "c")
        diff = ro.readonly
        ro.close()
        rep = T.repair(p, TYPES)
        e2 = Engine(p, TYPES)
        after = {"verify": T.verify_schema(e2.con, TYPES), "guards": guard_count(e2.con),
                 "foreign UPDATE": cli(p, "UPDATE records SET body='again';")[2][-50:],
                 "old token": code(e2.put, tok, {"type": "note", "title": "B"}, "two"),
                 "write with a fresh token": code(e2.put, e2.token_of(rid), {"type": "note", "title": "B"}, "two")}
        e2.close()
        res[name] = {"tamper exit": rc, "open engine's next write": live, "open after tamper": at_open, "diff": diff,
                     "read-only read": ro_read, "read-only write": ro_write,
                     "repair": {k: v for k, v in rep.items() if k != "schema_diff"}, "after repair": after,
                     "guards before": n_guards}
        assert live == "schema-mismatch" and at_open == "SchemaMismatch" and ro_write == "schema-mismatch"
        assert after["verify"] == {} and after["guards"] == n_guards
        assert "no such function: write_through_pk_inbox" in after["foreign UPDATE"]
        assert after["old token"] == "stale-token" and after["write with a fresh token"] == "ok"
    assert res["drop a guard trigger, then update a row"]["repair"]["changed_outside_engine"]
    # the planted trigger, with an engine that skipped verification (0.7 style: no expectation at open)
    p, e = fresh()
    e.set_intake(True)
    e.create({"type": "note"}, "one", "a")
    e.close()
    cli(p, TAMPERS["plant a trigger that fires on the engine's own writes"])
    naive = sqlite3.connect(p, isolation_level=None)
    naive.create_function(T.GUARD, 0, lambda: 1)
    naive.execute("PRAGMA trusted_schema=ON")
    cli(p, "INSERT INTO pk_inbox(op, request, token) VALUES('delete','{}','x');")
    naive.execute("UPDATE pk_inbox SET state='rejected', result='{}' WHERE state='pending'")
    res["a naive engine connection drains once: records with body 'evil'"] = naive.execute(
        "SELECT count(*) FROM records WHERE body='evil'").fetchone()[0]
    naive.close()
    # a foreign .dump | sqlite3 restore keeps the schema text
    p, e = fresh()
    e.create({"type": "note"}, "one", "a")
    e.close()
    q2 = os.path.join(TMP, "restored.sqlite")
    d = subprocess.run(["sqlite3", p, ".dump"], capture_output=True, text=True).stdout
    subprocess.run(["sqlite3", q2], input=d, capture_output=True, text=True)
    rc = sqlite3.connect(q2)
    res[".dump | sqlite3 restore: verify"] = T.verify_schema(rc, TYPES)
    res[".dump | sqlite3 restore: application_id, user_version"] = (rc.execute("PRAGMA application_id").fetchone()[0],
                                                                   rc.execute("PRAGMA user_version").fetchone()[0])
    rc.close()
    # the identity pragmas: a change does not move schema_version, so they cannot carry identity
    p, e = fresh()
    sv = e.con.execute("PRAGMA schema_version").fetchone()[0]
    cli(p, "PRAGMA user_version=7; PRAGMA application_id=5;")
    res["PRAGMA user_version/application_id changed by the CLI: schema_version moved"] = \
        e.con.execute("PRAGMA schema_version").fetchone()[0] != sv
    res["... and the engine's next write"] = code(e.create, {"type": "note"}, "", "u")
    e.close()
    OUT["1f rerun"] = res
    assert res["a naive engine connection drains once: records with body 'evil'"] == 1
    assert res[".dump | sqlite3 restore: verify"] == {}


# ------------------------------------------------------------------ the guard function, trusted_schema, probes
def test_innocuous_and_probe():
    p, e = fresh()
    e.create({"type": "note", "title": "T"}, "", "t")
    e.close()
    r = {}
    c = sqlite3.connect(p, isolation_level=None)
    c.create_function(T.GUARD, 0, lambda: 1)
    c.execute("PRAGMA trusted_schema=OFF")
    try:
        c.execute("UPDATE pkf_meta SET value=value WHERE key='epoch'")
        r["python, registered, trusted_schema=OFF"] = "ok"
    except sqlite3.Error as x:
        r["python, registered, trusted_schema=OFF"] = str(x)
    c.close()
    r["probe: python sqlite3"] = T.probe(sqlite3.connect(":memory:"))
    probe_sql = ("SELECT sqlite_version(); PRAGMA trusted_schema; SELECT '{\"a\":12345678901234567890}' -> '$.a';"
                 "CREATE TEMP TABLE g(h, t GENERATED ALWAYS AS (json_extract(h,'$.t')) VIRTUAL); SELECT 'gen ok';"
                 "CREATE VIRTUAL TABLE temp.f USING fts5(x); SELECT 'fts5 ok';")
    r["probe: macOS sqlite3 CLI"] = cli(":memory:", probe_sql)[1].splitlines()
    r["CLI reads the generated columns with trusted_schema=OFF"] = cli(p, "PRAGMA trusted_schema=OFF; SELECT count(type) FROM records;")
    if os.path.exists(RUST):
        for mode in ("innocuous", "plain"):
            out = subprocess.run([RUST, p, mode], capture_output=True, text=True)
            r[f"rust rusqlite 0.43 bundled, {mode}"] = (out.stdout.strip() or out.stderr.strip())
    else:
        r["rust"] = f"SKIPPED: build rust_probe/ into {os.path.dirname(os.path.dirname(os.path.dirname(RUST)))} (cargo build --release --offline)"
    OUT["guard and probes"] = r
    assert "unsafe use of write_through_pk_inbox" in r["python, registered, trusted_schema=OFF"]
    assert r["probe: python sqlite3"]["usable_for_tables_1"] is True
    if os.path.exists(RUST):
        assert '"guarded_update":"ok:1"' in r["rust rusqlite 0.43 bundled, innocuous"]
        assert "unsafe use" in r["rust rusqlite 0.43 bundled, plain"]


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as x:  # noqa: BLE001
                fails += 1
                import traceback
                traceback.print_exc()
                print(f"FAIL {name}: {x!r}")
    print(json.dumps(OUT, indent=1, ensure_ascii=False, default=str))
    n = sum(1 for k in globals() if k.startswith("test_"))
    print(f"{n - fails}/{n} pass; temporary files: {TMP}")
    sys.exit(1 if fails else 0)
