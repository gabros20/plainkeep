"""Step 2/3, R18: backups as pinned consistent reads. 1d rerun, pins holding compaction and custody
release, adversarial writers (in-place same-size edits with restored mtime, renames, appends),
restore as a new member, and clonefile capture time for 10,000 files. PK_B scales the trials."""
import json
import os
import shutil
import statistics
import tempfile
import time
import unittest
from pathlib import Path

import backup18 as B

TMP = "pk-review4-transitions-"
NB = int(os.environ.get("PK_B", 20))


def result(name, **kw):
    print(f"RESULT {name} " + json.dumps(kw, sort_keys=True), flush=True)


def tmpdir():
    return Path(tempfile.mkdtemp(prefix=TMP, dir="/tmp"))


def inplace_edit(path, value):
    st = os.stat(path)
    b = path.read_bytes()
    i = b.find(b"note: ") + 6
    with open(path, "r+b") as f:
        f.seek(i)
        f.write(value)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
    st2 = os.stat(path)
    return st.st_ino == st2.st_ino and st.st_size == st2.st_size and st.st_mtime_ns == st2.st_mtime_ns


class Rerun1d(unittest.TestCase):
    def run_1d(self, verify, mode):
        base = tmpdir()
        eng = B.Engine(base / "vault", 10)
        eng.verify_mode = verify
        c = eng.db()
        for i in range(30):
            eng.op(c, f"t{i % 10:03d}")
        c.close()
        hit = {}

        def edit(k):
            if k == 0:
                hit["undetectable_by_signature"] = inplace_edit(eng.root / "tasks/t005.md", b"EDITED!!")
        try:
            r = B.backup(eng, base / "bk", mode=mode, after_pin=edit)
        except B.BackupFailed as e:
            return {"outcome": "failed-loudly", "error": str(e), **hit}
        B.restore(base / "bk", base / "rs")
        g = B.check_generation(base / "rs")
        has_edit = b"EDITED!!" in (base / "rs/tasks/t005.md").read_bytes()
        return {"outcome": "ok", "attempts": r["attempts"], "drifts": r["drifts"], "manifest": B.verify_manifest(base / "bk"),
                "restored": g, "restore_contains_edit": has_edit, **hit}

    def test_1d(self):
        r18 = self.run_1d("hash", "clone")
        r18c = self.run_1d("hash", "copy")
        r07 = self.run_1d("signature", "copy")
        self.assertTrue(r18["undetectable_by_signature"])
        for r in (r18, r18c):
            self.assertEqual(r["outcome"], "ok")
            self.assertEqual(r["attempts"], 2)                  # the drift is seen, then retried
            self.assertTrue(r["restored"]["consistent"])
            self.assertTrue(r["restore_contains_edit"])          # the edit was imported, then pinned
        self.assertEqual(r07["attempts"], 1)
        self.assertTrue(r07["manifest"])
        self.assertFalse(r07["restored"]["consistent"])          # 0.7: checksummed and inconsistent
        result("r18-1d", clone_hash=r18, copy_hash=r18c, signature_07=r07)


class Pins(unittest.TestCase):
    def run_pin(self, honour):
        base = tmpdir()
        eng = B.Engine(base / "vault", 20)
        eng.honour_pins = honour
        c = eng.db()
        for i in range(60):
            eng.op(c, f"t{i % 20:03d}")

        def maintenance(k):
            for i in range(20):
                eng.op(c, f"t{i:03d}")                        # every pinned file replaced (into custody)
            eng.release_custody(keep=0)
            eng.compact(keep=0)
        try:
            r = B.backup(eng, base / "bk", after_pin=maintenance, attempts=3)
            B.restore(base / "bk", base / "rs")
            out = {"outcome": "ok", "attempts": r["attempts"], "restored": B.check_generation(base / "rs")}
        except B.BackupFailed as e:
            out = {"outcome": "failed-loudly", "error": str(e)[:160]}
        c.close()
        out["held"] = {"release": eng.stats["release_held"], "compaction": eng.stats["compaction_held"]}
        return out

    def test_pins_hold_custody_release_and_compaction(self):
        held = self.run_pin(True)
        free = self.run_pin(False)
        self.assertEqual(held["outcome"], "ok")
        self.assertTrue(held["restored"]["consistent"])
        self.assertEqual(free["outcome"], "failed-loudly")
        result("r18-pins", honoured=held, ablation_not_honoured=free)


class Adversarial(unittest.TestCase):
    def test_matrix(self):
        base = tmpdir()
        out = {}
        for pause, label in ((0.2, "~5/s"), (0.02, "~50/s"), (0.002, "~500/s")):
            for mode, verify, reuse, name in (("clone", "hash", True, "R18 clone+hash"),
                                              ("copy", "hash", True, "R18 copy+hash"),
                                              ("clone", "hash", False, "R18 clone+hash, no capture reuse"),
                                              ("copy", "signature", False, "0.7 copy+signature")):
                r = B.trials(base / f"{label}-{name}".replace(" ", "_").replace("/", "").replace("+", "_")
                             .replace(",", "").replace("~", ""), NB, mode=mode, verify=verify,
                             ext_pause=pause, reuse=reuse)
                out[f"external {label} | {name}"] = r
                if verify == "hash":
                    self.assertEqual(r["silent_inconsistent"], 0, (label, name, r))
                    self.assertEqual(r["credentials_restored"], 0)
                    self.assertEqual(r["fresh_identity"], r["consistent"])
        sig = {}
        for kind in ("inplace", "rename", "append"):
            sig[kind] = B.trials(base / f"sig-{kind}", NB, mode="copy", verify="signature", ext_pause=0.02,
                                 kinds=(kind,), reuse=False)
            r = B.trials(base / f"hash-{kind}", NB, mode="clone", verify="hash", ext_pause=0.02, kinds=(kind,))
            self.assertEqual(r["silent_inconsistent"], 0)
            sig[kind + " (R18 clone+hash)"] = r
        result("r18-adversarial", trials_each=NB, **out)
        result("r18-adversarial-by-kind", trials_each=NB, **sig)


class Bench(unittest.TestCase):
    def test_clonefile_10k(self):
        base = tmpdir()
        src = base / "src"
        src.mkdir()
        n = int(os.environ.get("PK_FILES", 10000))
        body = ("lorem ipsum dolor sit amet " * 80).encode()      # ~2.2 KB, a typical note
        for i in range(n):
            (src / f"n{i:05d}.md").write_bytes(body + str(i).encode())
        names = sorted(os.listdir(src))
        res = {"files": n, "bytes_each": len(body) + 4}
        for method in ("clonefile", "read+write", "shutil.copyfile"):
            times = []
            for rep in range(3):
                dst = base / f"{method}-{rep}".replace("+", "_").replace(".", "_")
                dst.mkdir()
                t = time.perf_counter()
                for nm in names:
                    s, d = src / nm, dst / nm
                    if method == "clonefile":
                        B.clonefile(s, d)
                    elif method == "read+write":
                        d.write_bytes(s.read_bytes())
                    else:
                        shutil.copyfile(s, d)
                times.append(time.perf_counter() - t)
            res[method + "_s_median"] = round(statistics.median(times), 3)
        big = base / "big"
        big.mkdir()
        blob = os.urandom(4 << 20)
        for i in range(50):                                     # attachments: 50 x 4 MB
            (big / f"a{i:02d}.bin").write_bytes(blob[i:] + blob[:i])
        for method in ("clonefile", "read+write"):
            times = []
            for rep in range(3):
                dst = base / f"big-{method}-{rep}".replace("+", "_")
                dst.mkdir()
                t = time.perf_counter()
                for nm in sorted(os.listdir(big)):
                    if method == "clonefile":
                        B.clonefile(big / nm, dst / nm)
                    else:
                        (dst / nm).write_bytes((big / nm).read_bytes())
                times.append(time.perf_counter() - t)
            res["attachments_50x4MB_" + method + "_s_median"] = round(statistics.median(times), 3)
        t = time.perf_counter()
        for nm in names:
            B.sha_file(base / "clonefile-0" / nm)
        res["hash_verify_10k_s"] = round(time.perf_counter() - t, 3)
        # a whole R18 backup of a 10,000-record vault, quiet
        eng = B.Engine(base / "vault", n)
        for mode in ("clone", "copy"):
            t = time.perf_counter()
            r = B.backup(eng, base / f"bk-{mode}", mode=mode)
            res[f"backup_10k_{mode}_s"] = round(time.perf_counter() - t, 3)
            res[f"backup_10k_{mode}_lock_ms"] = round(r["lock_ms"], 2)
        B.restore(base / "bk-clone", base / "rs")
        res["restore_10k_consistent"] = B.check_generation(base / "rs")["consistent"]
        self.assertTrue(res["restore_10k_consistent"])
        result("r18-bench", **res)


if __name__ == "__main__":
    unittest.main(verbosity=2)
