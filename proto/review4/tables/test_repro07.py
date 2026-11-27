"""Reproductions 1a-1f on COPIED 0.7 code (store07.py = proto/review3/tables/store.py, codec.py and names.py
unchanged) and on the PUBLISHED 0.7 text (spec07.py). Each test PASSES WHEN THE FAILURE REPRODUCES.

Run: python3 -B test_repro07.py
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import codec  # noqa: E402
import spec07  # noqa: E402
import store07  # noqa: E402
from store07 import Engine, PKError, TypeDef, submit  # noqa: E402

TMP = tempfile.mkdtemp(prefix="pk-review4-tables-repro-", dir="/tmp")
OUT = {}
VAULT = "pk_vault"
TYPES = [TypeDef("note", "notes"), TypeDef("message", "messages"),
         TypeDef("manuscript", "manuscripts", path="{slug}/MAIN", members=("chapter",), storage="files"),
         TypeDef("chapter", "chapters")]
_n = [0]


def fresh():
    _n[0] += 1
    p = os.path.join(TMP, f"v{_n[0]}.sqlite")
    return p, Engine(p, VAULT, TYPES, create=True)


def cli(db, sql):
    r = subprocess.run(["sqlite3", db, sql], capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def err(fn, *a, **kw):
    try:
        fn(*a, **kw)
    except Exception as e:     # noqa: BLE001
        return f"{type(e).__name__}: {e}"
    return "ok"


# ------------------------------------------------------------------ 1a
def test_1a_inbox_contract():
    r = {}
    norm = os.path.join(TMP, "normative.sqlite")
    rc, _, e = cli(norm, spec07.DDL_07)
    assert rc == 0, e
    proto, eng = fresh()

    # a tool written from the published schema
    req = json.dumps({"type": "note", "slug": "hello", "header": {"type": "note", "title": "Hello"}, "body": "x"})
    ins = ("INSERT INTO pk_inbox(principal, op, request, token, idempotency_key) "
           f"VALUES('tool','create','{req}',NULL,'k1');")
    r["normative INSERT into the normative schema (CLI)"] = cli(norm, ins)[0]
    r["normative INSERT into the prototype's database (CLI)"] = cli(proto, ins)[2]
    # the prototype's own client and engine against the normative schema
    con = sqlite3.connect(norm, isolation_level=None)
    r["prototype submit() on the normative schema"] = err(submit, con, "tool", "create", {"header": {}}, None, "k2")
    con.close()
    r["prototype engine drain() on the normative schema"] = err(
        lambda: Engine(norm, VAULT, TYPES, create=False).drain())
    # move: advertised by §15.2, absent from the prototype
    r["op='move' in the normative schema"] = cli(norm, ins.replace("'create'", "'move'").replace("'k1'", "'k9'"))[0]
    r["op='move' in the prototype"] = cli(proto, "INSERT INTO pk_inbox(principal, op, payload) VALUES('t','move','{}')")[2]
    # the normative schema does not force a pending row or a unique key
    r["normative: client inserts state='applied' with its own result"] = cli(
        norm, "INSERT INTO pk_inbox(op, request, state, result) VALUES('delete','{}','applied','{\"ok\":true}')")[0]
    r["normative: same idempotency_key twice, different request"] = cli(
        norm, ins.replace('"x"', '"y"'))[0]
    r["normative: rows with idempotency_key k1"] = cli(norm, "SELECT count(*) FROM pk_inbox WHERE idempotency_key='k1'")[1]
    # tokens: nothing in the normative schema yields one
    rid, tok = eng.create({"type": "note", "title": "T"}, "body", "t1")
    r["normative: SELECT token FROM records"] = cli(norm, "SELECT token FROM records")[2]
    r["normative: views in schema"] = cli(norm, "SELECT count(*) FROM sqlite_master WHERE type='view'")[1]
    rev = eng.con.execute("SELECT rev FROM records WHERE id=?", (rid,)).fetchone()[0]
    for label, t in (("rev as token", rev), ("id:rev as token", f"{rid}:{rev}")):
        c2 = sqlite3.connect(proto, isolation_level=None)
        submit(c2, "tool", "put", {"header": {"type": "note", "title": "T2"}, "body": "b"}, t, None)
        c2.close()
        r[f"prototype put with {label}"] = eng.drain()[-1][2].get("error")
    r["the prototype's token format (pkw1.<base64 JSON>) is published in PKF 0.7"] = "pkw1" in open(
        os.path.join(HERE, "..", "..", "..", "docs", "design", "redesign", "spec", "pkf-0.7.md")).read()
    OUT["1a"] = r
    assert r["normative INSERT into the normative schema (CLI)"] == 0
    assert "has no column named request" in r["normative INSERT into the prototype's database (CLI)"]
    assert "has no column named idem_key" in r["prototype submit() on the normative schema"]
    assert "no such column" in r["prototype engine drain() on the normative schema"]
    assert "CHECK constraint failed" in r["op='move' in the prototype"]
    assert r["normative: rows with idempotency_key k1"] == "2"
    assert "no such column: token" in r["normative: SELECT token FROM records"]
    assert r["prototype put with rev as token"] == "bad-token"
    assert not r["the prototype's token format (pkw1.<base64 JSON>) is published in PKF 0.7"]


# ------------------------------------------------------------------ 1b
def test_1b_mixed_case_revision():
    _, e = fresh()
    h = {"type": "note", "title": "Alpha"}
    rid, _ = e.create(dict(h), "Body.\n", "Alpha")
    row = e.con.execute("SELECT header, body, rev FROM records WHERE id=?", (rid,)).fetchone()
    hdr = codec.from_json(row[0])
    files_rev = codec.revision("Alpha", hdr, row[1])
    nfd = unicodedata.normalize("NFD", "Ápfel")
    r = {"same content hash": codec.content_hash(hdr, row[1]),
         "Files codec revision('Alpha')": files_rev, "table store rev('Alpha')": row[2],
         "Files codec: revision('Alpha') == revision('alpha')": files_rev == codec.revision("alpha", hdr, row[1]),
         "table store: NFD slug 'Ápfel'": err(e.create, {"type": "note"}, "", nfd),
         "Files codec: revision(NFD 'Ápfel') == revision(NFC 'Ápfel')":
             codec.revision(nfd, hdr, "") == codec.revision(unicodedata.normalize("NFC", nfd), hdr, "")}
    OUT["1b"] = r
    assert files_rev != row[2]
    assert r["Files codec: revision('Alpha') == revision('alpha')"]
    assert not r["Files codec: revision(NFD 'Ápfel') == revision(NFC 'Ápfel')"]


# ------------------------------------------------------------------ 1c
def test_1c_two_id_formulas():
    pub = spec07.published_external_id("pk_vault", ["gmail:message-1"])
    pro = store07.deterministic_id("pk_vault", ["gmail:message-1"])
    # the smallest of a CHANGING set: device A imports before the RFC 822 alias is known, device B after
    a_pairs = ["gmail:message-1"]
    b_pairs = ["gmail:message-1", "email:<m1@example.org>"]
    r = {"published §13": pub, "prototype": pro,
         "published: device A / device B": (spec07.published_external_id("pk_vault", a_pairs),
                                            spec07.published_external_id("pk_vault", b_pairs)),
         "prototype: device A / device B": (store07.deterministic_id("pk_vault", a_pairs),
                                            store07.deterministic_id("pk_vault", b_pairs)),
         "prototype system folding of 'GMAİL' (Unicode lower)": store07.canon_system_id("GMAİL:x"),
         "published system folding of 'GMAİL' (ASCII lower)": spec07._ascii_lower("GMAİL") + ":x"}
    OUT["1c"] = r
    assert pub == "pk_i7d7iz6r2yimljtvt2k6" and pro == "pk_mvujujjson5x5kpcnvrv"
    assert len(set(r["published: device A / device B"])) == 2
    assert len(set(r["prototype: device A / device B"])) == 2
    assert r["prototype system folding of 'GMAİL' (Unicode lower)"] != r["published system folding of 'GMAİL' (ASCII lower)"]


# ------------------------------------------------------------------ 1d
def test_1d_json_extract_large_numbers():
    p, e = fresh()
    rows = {}
    # (i) integers through the engine API (Python int -> exact JSON number in the row)
    for i, v in enumerate([12345678901234567890, 9007199254740993, 2 ** 63]):
        rid, _ = e.create({"type": "note", "amount": v}, "", f"n{i}")
        py = e.con.execute("SELECT json_extract(header,'$.amount'), typeof(json_extract(header,'$.amount')), "
                           "header->'$.amount', header FROM records WHERE id=?", (rid,)).fetchone()
        c = cli(p, f"SELECT json_extract(header,'$.amount'), typeof(json_extract(header,'$.amount')) "
                   f"FROM records WHERE id='{rid}'")[1]
        rows[str(v)] = {"stored": py[3], "python 3.42 json_extract": repr(py[0]), "typeof": py[1], "cli 3.54": c,
                        "header->'$.amount' (JSON text)": py[2], "exact": str(py[0]) == str(v)}
    # (ii) a decimal through the inbox, as raw JSON text from a tool
    con = sqlite3.connect(p, isolation_level=None)
    con.execute("INSERT INTO pk_inbox(principal, op, payload) VALUES('tool','create',"
                "'{\"slug\":\"d1\",\"header\":{\"type\":\"note\",\"amount\":0.1000000000000000055511151231257827}}')")
    con.close()
    res = e.drain()[-1]
    stored = e.con.execute("SELECT header FROM records WHERE slug='d1'").fetchone()
    rows["0.1000000000000000055511151231257827 via the inbox"] = {"drain": res[1], "stored header": stored and stored[0]}
    # (iii) side finding: a codec.Num handed to the engine API is stored as a JSON STRING
    rid, _ = e.create({"type": "note", "amount": codec.Num("12.50")}, "", "num")
    rows["codec.Num('12.50') via Engine.create"] = e.con.execute(
        "SELECT header, json_type(header,'$.amount') FROM records WHERE id=?", (rid,)).fetchone()
    OUT["1d"] = rows
    big = rows["12345678901234567890"]
    assert big["typeof"] == "real" and not big["exact"] and "real" in big["cli 3.54"]
    assert big["header->'$.amount' (JSON text)"] == "12345678901234567890"
    assert rows[str(2 ** 63)]["typeof"] == "real"
    assert '0.1000000000000000055511151231257827' not in (rows["0.1000000000000000055511151231257827 via the inbox"]["stored header"] or "")


# ------------------------------------------------------------------ 1e
def test_1e_package_header_on_conversion():
    _, e = fresh()
    book = "pk_book0000000000000000"
    e.register_file("manuscripts/book-a/MAIN.md", {"type": "manuscript", "id": book})
    # the member as a FILE: membership is inferred from its folder, no `package` key
    file_hdr = {"type": "chapter", "id": "pk_chap0000000000000001", "title": "Intro"}
    body = "Once.\n"
    h_file = codec.content_hash(file_hdr, body)
    # Files -> Tables: the prototype adds `package: <id>` to the header (store07._create)
    rid, _ = e.create(dict(file_hdr), body, "introduction", package_id=book)
    row = e.con.execute("SELECT header, body FROM records WHERE id=?", (rid,)).fetchone()
    h_row = codec.content_hash(codec.from_json(row[0]), row[1])
    r = {"file content hash": h_file, "row content hash": h_row, "row header": row[0]}
    OUT["1e"] = r
    assert h_file != h_row and '"package"' in row[0]


# ------------------------------------------------------------------ 1f
def test_1f_rehash_leaves_trigger_missing():
    p, e = fresh()
    rid, tok = e.create({"type": "note", "title": "A"}, "one", "a")
    guards_before = e.con.execute("SELECT count(*) FROM sqlite_master WHERE type='trigger' AND sql LIKE '%write_through%'").fetchone()[0]
    rc = cli(p, "DROP TRIGGER records_guard_u; UPDATE records SET body='tampered' WHERE id='%s';" % rid)[0]
    detected = err(e.create, {"type": "note"}, "", "b")
    bad = e.verify_all()
    # 0.7 recovery: recompute revisions and name keys; once verification passes, writing resumes
    with e.tx():
        for rid_, slug, h, b in e.con.execute("SELECT id, slug, header, body FROM records").fetchall():
            rev = __import__("hashlib").sha256(f"{slug}\n{codec.content_hash(codec.from_json(h), b)}".encode()).hexdigest()
            e.con.execute("UPDATE records SET rev=? WHERE id=?", (rev, rid_))
    clean = e.verify_all()
    e.expect_fingerprint(e._fingerprint())          # "writing resumes after a full verification passes"
    resumed = err(e.create, {"type": "note"}, "", "c")
    guards_after = e.con.execute("SELECT count(*) FROM sqlite_master WHERE type='trigger' AND sql LIKE '%write_through%'").fetchone()[0]
    rc2, _, e2 = cli(p, "UPDATE records SET body='second tamper' WHERE id='%s';" % rid)
    later = err(e.create, {"type": "note"}, "", "d")
    body_now = e.con.execute("SELECT body FROM records WHERE id=?", (rid,)).fetchone()[0]
    r = {"guard triggers before": guards_before, "CLI drop+update exit": rc, "engine after tamper": detected,
         "verify_all": bad, "verify_all after rehash": clean, "engine write after verification": resumed,
         "guard triggers after recovery": guards_after, "second foreign UPDATE exit": rc2,
         "engine notices the second tamper": later, "body now": body_now}
    OUT["1f"] = r
    assert detected.startswith("SchemaTampered") and bad and not clean and resumed == "ok"
    assert guards_after == guards_before - 1 and rc2 == 0 and later == "ok" and body_now == "second tamper"


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print(f"REPRODUCED {name}")
            except Exception as x:  # noqa: BLE001
                fails += 1
                print(f"NOT REPRODUCED {name}: {x!r}")
    print(json.dumps(OUT, indent=1, ensure_ascii=False, default=str))
    print(f"temporary files: {TMP} (removed at the end of the round with the shell's rm)")
    print(f"{6 - fails}/6 reproduced")
    sys.exit(1 if fails else 0)
