"""Run every test of review5/sync, one at a time, in the foreground. Writes raw_*.txt beside the tests.
Usage: python3 -B run_all.py   (about 6 minutes)"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = ("test_repro.py", "test_paths10.py", "test_owner10.py", "test_attention.py")

if __name__ == "__main__":
    env = dict(os.environ, PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1")
    bad = []
    for t in TESTS:
        t0 = time.time()
        p = subprocess.run([sys.executable, "-B", os.path.join(HERE, t)], cwd=HERE, env=env,
                           capture_output=True, text=True)
        tail = [x for x in p.stderr.splitlines() if x.startswith(("Ran ", "OK", "FAILED"))]
        print(f"{t:20s} {' '.join(tail):30s} {time.time() - t0:6.1f} s")
        if p.returncode:
            bad.append(t)
            print(p.stderr[-3000:])
    print("ALL OK" if not bad else f"FAILED: {bad}")
    sys.exit(1 if bad else 0)
