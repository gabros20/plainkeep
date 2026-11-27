"""Run every R20 test in this folder (each also runs alone as `python3 -B test_*.py`)."""
import subprocess
import sys

TESTS = ["test_repro.py", "test_adopt.py", "test_editors.py", "test_differential.py", "test_kit.py"]
bad = 0
for t in TESTS:
    r = subprocess.run([sys.executable, "-B", t], capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-1:]
    print(f"{t}: {'OK' if r.returncode == 0 else 'FAIL'} {tail}")
    bad += r.returncode != 0
sys.exit(1 if bad else 0)
