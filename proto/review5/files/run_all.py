"""Run every round-5 files test (each also runs alone as `python3 -B test_*.py`).
Temporary vaults (test_repro only) go to $R5_SCRATCH; delete them with `trash` afterwards."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = ["test_repro.py", "test_records10.py", "test_links10.py", "test_plans10.py"]
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
bad = 0
for t in TESTS:
    r = subprocess.run([sys.executable, "-B", t], capture_output=True, text=True, cwd=HERE, env=env)
    out = (r.stdout + r.stderr).strip().splitlines()
    ran = next((ln for ln in out if ln.startswith("Ran ")), "")
    print(f"{t}: {'OK' if r.returncode == 0 else 'FAIL'} ({ran})")
    for ln in out:
        if ln.startswith(("reproduced:", "kit ", "generated ")):
            print("   ", ln)
    if r.returncode:
        print("\n".join(out[-30:]))
    bad += r.returncode != 0
sys.exit(1 if bad else 0)
