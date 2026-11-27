"""Step 2/3: R3 transitions. Reruns 1a-1d under R3, a type rename on a real file system (every crash
point, resume and rollback), the schema upgrade as a transition, and backup as a transition."""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "repro06"))
import backup  # noqa: E402
import migrate as mg  # noqa: E402
import pkt  # noqa: E402
import scenarios  # noqa: E402

OCCUPANT = "---\ntype: note\nid: pk_other\ntitle: Occupant\n---\nprecious, unrelated record\n"
ENGINE_DIR = ".plainkeep/engine"


def result(name, **kw):
    print(f"RESULT {name} " + json.dumps(kw, sort_keys=True), flush=True)


def unresolved(root):
    return [u for u in mg.verify(root)["unresolved"] if not u[0].startswith("plainkeep/")]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pk-review3-transitions-", dir="/tmp"))
        self.n = 0

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def fixture(self):
        self.n += 1
        return mg.build_fixture(self.tmp / f"v{self.n}")


# ====================================================================== 1a under R3
class OccupiedDestination(Base):
    def test_refused_before_anything_moves(self):
        root = self.fixture()
        occ = root / "hubs/ai-models.md"
        occ.parent.mkdir(parents=True)
        occ.write_text(OCCUPANT)
        before = pkt.tree_digest(root)
        with self.assertRaises(pkt.Refused) as e:
            pkt.LocalTransition(root).plan()
        self.assertIn(("destination-occupied", "hubs/ai-models.md"), e.exception.args[0])
        self.assertEqual(pkt.tree_digest(root), before)
        result("1a-r3-plan", refused=e.exception.args[0], tree_unchanged=True)

    def test_occupied_after_plan_is_contested_never_clobbered(self):
        root = self.fixture()
        before = pkt.tree_digest(root)
        lt = pkt.LocalTransition(root)
        lt.plan()
        lt.stage()
        occ = root / "hubs/ai-models.md"
        occ.parent.mkdir(parents=True, exist_ok=True)
        occ.write_text(OCCUPANT)                         # another writer creates the destination after the plan
        with self.assertRaises(pkt.Contested):
            lt.activate()
        self.assertEqual(occ.read_text(), OCCUPANT)
        lt.rollback()
        self.assertEqual(occ.read_text(), OCCUPANT)      # rollback removes only what the transition created
        occ.unlink()
        occ.parent.rmdir()                               # the other writer's folder
        self.assertEqual(pkt.tree_digest(root), before)
        result("1a-r3-race", contested=True, occupant_intact_after_rollback=True, rest_byte_identical=True)


# ====================================================================== 1b under R3
def make_05_db(path, n=50, with_06_trigger=False):
    c = sqlite3.connect(path, isolation_level=None)
    c.executescript("""
      CREATE TABLE pkf_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
      INSERT INTO pkf_meta VALUES('format', '0.5');
      CREATE TABLE records(id TEXT PRIMARY KEY, slug TEXT NOT NULL, path TEXT NOT NULL,
        header TEXT NOT NULL CHECK (json_valid(header)), body TEXT NOT NULL, rev TEXT NOT NULL,
        dirty INTEGER NOT NULL DEFAULT 1);
      CREATE UNIQUE INDEX records_slug ON records(slug COLLATE NOCASE);""")
    for i in range(n):
        c.execute("INSERT INTO records VALUES(?,?,?,?,?,?,0)",
                  (f"t{i}", f"Straße-{i}" if i % 7 == 0 else f"t{i}", f"tasks/t{i}.md",
                   json.dumps({"id": f"t{i}", "type": "task", "title": f"T {i}"}), f"body {i}", f"r{i}"))
    if with_06_trigger:
        c.execute("CREATE TRIGGER records_external AFTER UPDATE OF header, body, slug, path ON records "
                  "WHEN NEW.seq = OLD.seq BEGIN UPDATE records SET dirty = 1 WHERE id = NEW.id; END;")
    c.close()


def dump(path, normalise=True):
    """Rows and schema. SQLite's ALTER TABLE RENAME rewrites the stored CREATE text (it quotes the new
    name), so a rename-back rollback is identical in rows, columns, indexes and triggers but not in the
    CREATE statement's bytes; `normalise` removes exactly that quoting."""
    c = sqlite3.connect(path)
    out = list(c.iterdump())
    c.close()
    if normalise:
        out = [x.replace('"records"(', "records(") for x in out]
    return out


class SchemaUpgrade(Base):
    def test_upgrade_rollback_and_crash_points(self):
        stats = {}
        for trig in (False, True):
            db = self.tmp / f"u{trig}.sqlite"
            make_05_db(db, with_06_trigger=trig)
            before = dump(db)
            r = pkt.schema_upgrade(db)
            self.assertEqual(r["rows"], 50)
            c = pkt.engine_conn(db)
            c.execute("UPDATE records SET body='edited' WHERE id='t1'")          # the 1b failure is gone
            other = sqlite3.connect(db, isolation_level=None)
            with self.assertRaises(sqlite3.OperationalError) as e:
                other.execute("UPDATE records SET body='x' WHERE id='t2'")      # R5: only the engine writes
            other.close()
            c.execute("UPDATE records SET body='body 1' WHERE id='t1'")
            c.close()
            self.assertEqual(pkt.schema_rollback(db), "restored")
            self.assertEqual(dump(db), before)
            stats[f"from_{'06trigger' if trig else '05'}"] = {"rows": r["rows"], "non_engine_write": str(e.exception),
                                                               "rollback_identical": True}
        crash_ok = 0
        for k in range(0, 4):
            db = self.tmp / f"c{k}.sqlite"
            make_05_db(db)
            before = dump(db)
            try:
                pkt.schema_upgrade(db, budget=k)
                done = True
            except pkt.Crash:
                done = False
            if not done:
                c = sqlite3.connect(db)
                self.assertEqual([r[1] for r in c.execute("PRAGMA table_info(records)")], pkt.V05_COLUMNS)
                c.close()
                pkt.schema_rollback(db)                    # discards a half-built stage
                self.assertEqual(dump(db), before)
                pkt.schema_upgrade(db)                     # and a rerun completes
            crash_ok += 1
        db = self.tmp / "occ.sqlite"
        make_05_db(db)
        c = sqlite3.connect(db)
        c.execute("CREATE TABLE records_t2(x)")
        c.commit()
        c.close()
        before = dump(db)
        with self.assertRaises(pkt.Refused):
            pkt.schema_upgrade(db)
        self.assertEqual(dump(db), before)
        result("1b-r3", crash_points=crash_ok, occupied_destination_refused=True, **stats)


# ====================================================================== 1c / 1d under R3
class CarrierScenarios(unittest.TestCase):
    def test_1c_relocation_with_offline_phone(self):
        r = scenarios.relocation_with_offline_phone("r3")
        self.assertEqual(r["false_deletes"], [])
        self.assertEqual(r["lost_total"], [])
        self.assertEqual(r["records_missing_at_end"], [])
        self.assertEqual(r["two_auth_observations"], 0)
        self.assertEqual(r["vanished"], 0)
        self.assertTrue(r["retired"])
        self.assertFalse(r["diverged"])
        result("1c-r3", **r)

    def test_1d_old_device_through_rename(self):
        out = {}
        for carrier in ("syncthing", "lww"):
            r = scenarios.rename_with_offline_old_device("r3", carrier=carrier)
            self.assertEqual(r["lost"], [])
            self.assertTrue(r["phone_m1_edit_in_new_projection"])
            self.assertEqual(r["two_auth_observations"], 0)
            self.assertEqual(r["false_deletes"], [])
            self.assertFalse(r["retired_before_upgrade"])        # an old device that never acks holds retirement
            self.assertTrue(r["retired_after_upgrade"])
            self.assertEqual(r["old_paths_left_after_retire"], [])
            out[carrier] = r
        result("1d-r3", **out)


# ====================================================================== type rename on a real file system
class LocalRename(Base):
    def clean_result(self):
        root = self.fixture()
        lt = pkt.LocalTransition(root, tid="tr-fixed")
        lt.run()
        lt.retire()
        lt.release()
        return pkt.tree_digest(root, skip=(ENGINE_DIR,))

    def test_full_run_links_and_window(self):
        root = self.fixture()
        lt = pkt.LocalTransition(root)
        body = lt.plan()
        lt.stage()
        staged_visible = (root / "hubs").exists()
        lt.activate()
        window = unresolved(root)                          # old projection still on disk
        lt.retire()
        after = unresolved(root)
        lt.release()
        self.assertFalse(staged_visible)
        self.assertEqual(after, [])
        self.assertFalse((root / "maps").exists())
        result("rename-local", steps=len(lt.steps()) if lt.tdir.exists() else len(body["inventory"]),
               retired_paths=body["retire"], ambiguous_links_during_window=len(window), unresolved_after_retire=0)

    def test_late_edit_and_held_descriptor(self):
        root = self.fixture()
        lt = pkt.LocalTransition(root)
        lt.run()
        p = root / "maps/ai-models.md"
        p.write_text(p.read_text() + "late edit at the old path\n")        # stale editor after activation
        fd = os.open(root / "maps/maps.md", os.O_WRONLY | os.O_APPEND)     # a descriptor held across retirement
        lt.retire()
        os.write(fd, b"\nwritten through a held descriptor\n")
        os.close(fd)
        n = lt.release()
        hubs = {q.name: q.read_text() for q in (root / "hubs").iterdir()}
        self.assertIn("late edit at the old path", hubs["ai-models.md"])
        self.assertTrue(any("written through a held descriptor" in t for t in hubs.values()))
        self.assertTrue(all("type: map" not in t for t in hubs.values()))   # imported through the mapping
        self.assertEqual(unresolved(root), [])
        result("rename-late", late_edit_imported=True, held_descriptor_write_imported_on_release=n,
               files_in_hubs=sorted(hubs))

    def test_edit_between_plan_and_activation_restaged(self):
        root = self.fixture()
        lt = pkt.LocalTransition(root)
        lt.plan()
        lt.stage()
        n = root / "notes/gpt-note.md"
        n.write_text(n.read_text() + "\nedited after the plan [[maps/ai-models]]\n")
        lt.activate()
        t = n.read_text()
        self.assertIn("edited after the plan [[hubs/ai-models]]", t)
        result("rename-restage", restaged=lt._state()["late"])

    def test_every_crash_point_resume_and_rollback(self):
        clean = self.clean_result()
        original = pkt.tree_digest(self.fixture())
        total = pkt.LocalTransition(self.fixture(), tid="tr-fixed")
        total.run()
        total.retire()
        n_actions = total.actions
        resumed = rolled = 0
        for k in range(n_actions + 1):
            for mode in ("resume", "rollback"):
                root = self.fixture()
                lt = pkt.LocalTransition(root, tid="tr-fixed", budget=k)
                try:
                    lt.run()
                    lt.retire()
                    crashed = False
                except pkt.Crash:
                    crashed = True
                lt2 = pkt.LocalTransition(root, tid="tr-fixed")
                if mode == "resume":
                    lt2.run()
                    lt2.retire()
                    lt2.release()
                    self.assertEqual(pkt.tree_digest(root, skip=(ENGINE_DIR,)), clean, f"resume after {k}")
                    resumed += 1
                elif lt2.phase() not in ("retiring", "retired") and crashed:
                    lt2.rollback()
                    self.assertEqual(pkt.tree_digest(root), original, f"rollback after {k}")
                    rolled += 1
        # double crash: crash during rollback, then roll back again
        double = 0
        for k in range(3, n_actions, 3):
            for j in range(0, 6):
                root = self.fixture()
                try:
                    pkt.LocalTransition(root, tid="tr-fixed", budget=k).run()
                except pkt.Crash:
                    pass
                try:
                    pkt.LocalTransition(root, tid="tr-fixed", budget=j).rollback()
                except pkt.Crash:
                    pass
                pkt.LocalTransition(root, tid="tr-fixed").rollback()
                self.assertEqual(pkt.tree_digest(root), original, f"double crash {k}/{j}")
                double += 1
        result("rename-crash", actions=n_actions, resumed_ok=resumed, rollback_byte_identical=rolled,
               double_crash_rollbacks=double)

    def test_rollback_after_activation(self):
        root = self.fixture()
        original = pkt.tree_digest(root)
        lt = pkt.LocalTransition(root)
        lt.run()
        lt.rollback()
        self.assertEqual(pkt.tree_digest(root), original)
        root = self.fixture()
        lt = pkt.LocalTransition(root)
        lt.run()
        h = root / "hubs/ai-models.md"
        h.write_text(h.read_text() + "edited in the new epoch\n")
        with self.assertRaises(pkt.Refused) as e:
            lt.rollback()
        self.assertIn("edited in the new epoch", h.read_text())                # nothing destroyed
        result("rename-rollback", identical_after_activation=True, edited_target=e.exception.args[0])


# ====================================================================== backup as a transition
class Backup(Base):
    def run_trials(self, trials, honour_pins=True, keep=50, release_every=25):
        eng = backup.Engine(self.tmp / f"vault{self.n}", n_records=40)
        self.n += 1
        eng.honour_pins, eng.keep, eng.release_every = honour_pins, keep, release_every
        stop = threading.Event()
        th = threading.Thread(target=backup.writer, args=(eng, stop, 7, 0.0005), daemon=True)
        th.start()
        time.sleep(0.1)
        out = {"naive_inconsistent": 0, "r3_inconsistent": 0, "r3_failed": 0, "lock_ms": [], "from_custody": 0,
               "naive_record_mismatches": 0}
        try:
            for k in range(trials):
                nb = self.tmp / f"naive{self.n}-{k}"
                backup.naive_backup(eng, nb)
                g = backup.check_generation(nb)
                out["naive_inconsistent"] += not g["consistent"]
                out["naive_record_mismatches"] += g["inconsistent_records"]
                rb, td = self.tmp / f"r3-{self.n}-{k}", self.tmp / f"tmp{self.n}-{k}"
                td.mkdir()
                try:
                    r = backup.r3_backup(eng, rb, td)
                except RuntimeError:
                    out["r3_failed"] += 1
                    continue
                self.assertTrue(backup.verify_manifest(rb))
                g = backup.check_generation(rb)
                out["r3_inconsistent"] += not g["consistent"]
                out["lock_ms"].append(r["lock_ms"])
                out["from_custody"] += r["from_custody"]
        finally:
            stop.set()
            th.join()
        out["ops_written"] = eng.ops
        out["lock_ms_max"] = round(max(out["lock_ms"]), 2) if out["lock_ms"] else None
        out["lock_ms_median"] = round(sorted(out["lock_ms"])[len(out["lock_ms"]) // 2], 2) if out["lock_ms"] else None
        del out["lock_ms"]
        return out

    def test_backup_one_generation(self):
        trials = 25
        r = self.run_trials(trials)
        self.assertEqual(r["r3_inconsistent"], 0)
        self.assertEqual(r["r3_failed"], 0)
        self.assertGreater(r["naive_inconsistent"], 0)
        self.assertGreater(r["from_custody"], 0)
        ab = self.run_trials(10, honour_pins=False, keep=0, release_every=1)   # custody released under a pin
        result("backup", trials=trials, **r, ablation_custody_released_under_pin=ab)


if __name__ == "__main__":
    unittest.main(verbosity=2)
