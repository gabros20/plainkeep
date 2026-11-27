"""Step 1: reproduce the reviewer's failures with COPIED 0.6 code (repro06/, unmodified) and the 0.6
rules in the simulation. Every test asserts the failure happens, and prints its numbers."""
import hashlib
import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "repro06"))
import migrate as mg  # noqa: E402
import scenarios  # noqa: E402


def sha(b):
    return hashlib.sha256(b).hexdigest()


def result(name, **kw):
    print(f"RESULT {name} " + json.dumps(kw, sort_keys=True), flush=True)


OCCUPANT = "---\ntype: note\nid: pk_other\ntitle: Occupant\n---\nprecious, unrelated record\n"


class Repro(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pk-review3-transitions-", dir="/tmp"))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_1a_occupied_destination_overwritten_then_deleted(self):
        root = mg.build_fixture(self.tmp / "v")
        occ = root / "hubs/ai-models.md"
        occ.parent.mkdir(parents=True)
        occ.write_text(OCCUPANT)
        before = sha(occ.read_bytes())
        plan = mg.make_plan(root, mg.Rename())
        self.assertIn("hubs/ai-models.md", [s["dst"] for s in plan["steps"]])   # the plan does not notice
        mg.apply(root, plan)
        after_apply = occ.read_text()
        self.assertNotEqual(sha(after_apply.encode()), before)
        self.assertNotIn("precious", after_apply)
        mg.rollback(root, plan)
        self.assertFalse(occ.exists())
        result("1a", occupant_bytes=len(OCCUPANT), overwritten_by_apply=True, apply_wrote="type: hub record pk_m1",
               exists_after_rollback=occ.exists(), occupant_recoverable=False)

    def test_1b_seq_trigger_on_05_table(self):
        c = sqlite3.connect(":memory:")
        c.executescript("""
          CREATE TABLE pkf_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
          CREATE TABLE records(id TEXT PRIMARY KEY, slug TEXT NOT NULL, path TEXT NOT NULL,
            header TEXT NOT NULL CHECK (json_valid(header)), body TEXT NOT NULL, rev TEXT NOT NULL,
            dirty INTEGER NOT NULL DEFAULT 1);
          INSERT INTO records VALUES('t1','t1','tasks/t1.md','{"id":"t1","type":"task"}','x','r1',0);""")
        # the 0.6 trigger installs without complaint ...
        c.execute("CREATE TRIGGER records_external AFTER UPDATE OF header, body, slug, path ON records "
                  "WHEN NEW.seq = OLD.seq BEGIN UPDATE records SET dirty = 1 WHERE id = NEW.id; END;")
        # ... and every later update fails
        with self.assertRaises(sqlite3.OperationalError) as e:
            c.execute("UPDATE records SET body='y' WHERE id='t1'")
        self.assertIn("no such column: NEW.seq", str(e.exception))
        result("1b", error=str(e.exception), sqlite=sqlite3.sqlite_version)

    def test_1c_relocation_in_carrier_mode_06(self):
        r = scenarios.relocation_with_offline_phone("06")
        self.assertTrue(r["false_deletes"])
        self.assertTrue(r["phone_edits_lost"])
        result("1c-0.6", **r)

    def test_1d_offline_old_device_through_rename_06(self):
        out = {}
        for carrier in ("syncthing", "lww"):
            r = scenarios.rename_with_offline_old_device("06", carrier=carrier)
            self.assertFalse(r["phone_m1_edit_in_new_projection"])          # the edit is not where the record is
            self.assertTrue(r["phone_m1_edit_stranded_at_old_path"])
            self.assertGreater(r["two_auth_observations"], 0)               # m1 in maps/ and hubs/ at once
            out[carrier] = r
        self.assertTrue(out["lww"]["n1_files_with_old_links"])               # the in-place rewrite was overwritten
        result("1d-0.6", **out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
