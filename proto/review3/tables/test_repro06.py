"""1. REPRODUCE the three failures with the published PKF 0.6 DDL (pkf-0.6.md §8).

Each test PASSES when the 0.6 failure is reproduced. Run: python3 -B test_repro06.py
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import codec  # noqa: E402
from schema06 import DDL_06, random_id  # noqa: E402

TMP = tempfile.mkdtemp(prefix="pk-review3-tables-repro-", dir="/tmp")
OUT = {}


def db(name):
    p = os.path.join(TMP, name)
    c = sqlite3.connect(p, isolation_level=None)
    c.executescript(DDL_06)
    return p, c


def engine_insert(c, rid, slug, path, header, body="", seq=1):
    h = codec.to_json(codec.from_json(json.dumps(header)))
    rev = codec.revision(slug, codec.from_json(h), body)
    c.execute("INSERT INTO records(id, slug, path, header, body, rev, dirty, seq) VALUES(?,?,?,?,?,?,0,?)",
              (rid, slug, path, h, body, rev, seq))


def test_1a_nocase_index():
    p, c = db("1a.sqlite")
    engine_insert(c, random_id(), "index", "docs/api/index.md", {"type": "doc", "id": "x1"})
    try:
        engine_insert(c, random_id(), "index", "docs/infra/index.md", {"type": "doc", "id": "x2"})
        qualified = "accepted"
    except sqlite3.IntegrityError as e:
        qualified = f"rejected: {e}"
    engine_insert(c, random_id(), "straße", "notes/straße.md", {"type": "note", "id": "x3"})
    try:
        engine_insert(c, random_id(), "strasse", "notes/strasse.md", {"type": "note", "id": "x4"})
        german = "accepted"
    except sqlite3.IntegrityError as e:
        german = f"rejected: {e}"
    engine_insert(c, random_id(), "Äpfel", "notes/Äpfel.md", {"type": "note", "id": "x5"})
    try:
        engine_insert(c, random_id(), "äpfel", "notes/äpfel.md", {"type": "note", "id": "x6"})
        umlaut = "accepted"
    except sqlite3.IntegrityError as e:
        umlaut = f"rejected: {e}"
    OUT["1a"] = {"docs/api/index + docs/infra/index": qualified, "straße + strasse": german,
                 "Äpfel + äpfel": umlaut}
    assert qualified.startswith("rejected"), qualified       # allowed by PKF, refused by the index
    assert german == "accepted"                              # PKF says they collide
    assert umlaut == "accepted"                              # PKF says they collide (NOCASE is ASCII only)


def test_1b_key_update_two_identities():
    p, c = db("1b.sqlite")
    rid = "pk_aaaaaaaaaaaaaaaaaaaa"
    engine_insert(c, rid, "alpha", "notes/alpha.md", {"type": "note", "id": rid, "title": "Alpha"}, "body\n")
    c.close()
    before = sqlite3.connect(p).execute("SELECT id, dirty, seq, rev FROM records").fetchone()
    # the foreign tool: the sqlite3 command-line program
    r = subprocess.run(["sqlite3", p, "UPDATE records SET id='pk_bbbbbbbbbbbbbbbbbbbb' WHERE id='" + rid + "';"],
                       capture_output=True, text=True)
    after = sqlite3.connect(p).execute(
        "SELECT id, json_extract(header,'$.id'), dirty, seq, rev FROM records").fetchone()
    OUT["1b"] = {"cli_rc": r.returncode, "cli_stderr": r.stderr.strip(), "before": before,
                 "after(id, header.id, dirty, seq, rev)": after,
                 "rev_unchanged": before[3] == after[4]}
    assert r.returncode == 0
    assert after[0] != after[1], "row key and header.id now differ"
    assert after[2] == 0 and after[4] == before[3], "dirty stayed 0 and rev unchanged"


def test_1c_offline_connectors_two_ids():
    devs = []
    for name in ("deviceA", "deviceB"):
        p, c = db(f"1c-{name}.sqlite")
        # each connector: look up the external id locally; not found -> create with a fresh id
        found = c.execute("SELECT records.id FROM records, json_each(records.header, '$.external_ids') je "
                          "WHERE je.value = 'gmail:18c2f0a1'").fetchone()
        assert found is None
        rid = random_id()
        engine_insert(c, rid, "invoice-from-acme", "inbox/invoice-from-acme.md",
                      {"type": "message", "id": rid, "title": "Invoice from ACME",
                       "external_ids": ["gmail:18c2f0a1"]})
        devs.append((p, c, rid))
    # replicate: union of rows by id into a merged copy
    pm, m = db("1c-merged.sqlite")
    merged, refused = 0, []
    for p, c, rid in devs:
        for row in c.execute("SELECT id, slug, path, header, body, rev FROM records"):
            try:
                m.execute("INSERT INTO records(id, slug, path, header, body, rev, dirty, seq) VALUES(?,?,?,?,?,?,0,1)", row)
                merged += 1
            except sqlite3.IntegrityError as e:
                refused.append(str(e))
    # variant: device B's connector had already used the slug locally and appended -2
    pm2, m2 = db("1c-merged-2.sqlite")
    for i, (p, c, rid) in enumerate(devs):
        for row in c.execute("SELECT id, slug, path, header, body, rev FROM records"):
            row = list(row)
            if i == 1:
                row[1] += "-2"
                row[2] = row[2][:-3] + "-2.md"
            m2.execute("INSERT INTO records(id, slug, path, header, body, rev, dirty, seq) VALUES(?,?,?,?,?,?,0,1)", row)
    holders2 = m2.execute("SELECT count(*) FROM records, json_each(records.header,'$.external_ids') je "
                          "WHERE je.value='gmail:18c2f0a1'").fetchone()[0]
    ids = [d[2] for d in devs]
    holders = m.execute("SELECT count(*) FROM records, json_each(records.header,'$.external_ids') je "
                        "WHERE je.value='gmail:18c2f0a1'").fetchone()[0]
    OUT["1c"] = {"ids": ids, "same_id": ids[0] == ids[1], "rows_merged": merged,
                 "merge_refused": refused, "records_holding_external_id_after_merge": holders,
                 "variant_distinct_slugs_records_holding_external_id": holders2}
    assert holders2 == 2
    assert ids[0] != ids[1]
    # with the slug index the merge refuses the second record; without it two records would claim the id
    assert merged == 1 and refused


if __name__ == "__main__":
    fails = 0
    try:
        for name, fn in list(globals().items()):
            if name.startswith("test_"):
                try:
                    fn()
                    print("REPRODUCED", name)
                except AssertionError as e:
                    fails += 1
                    print("NOT REPRODUCED", name, e)
        print(json.dumps(OUT, ensure_ascii=False, indent=1))
    finally:
        shutil.rmtree(TMP)
    sys.exit(1 if fails else 0)
