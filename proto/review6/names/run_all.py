"""Run the R40 name tests, the cross-version Unicode key comparison, and the real APFS + git test.
Writes raw_names.txt beside this file. Usage: python3 -B run_all.py <scratch dir>
The git test works only under <scratch dir>; earlier runs there are moved to the Trash with `trash`."""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PYTHONS = ["/usr/bin/python3", "/opt/homebrew/bin/python3.12", "/opt/homebrew/bin/python3.13",
           "/opt/homebrew/bin/python3.14"]
OUT = []


def say(s):
    print(s)
    OUT.append(s)


def run(cmd, **kw):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run(cmd, capture_output=True, text=True, env=env, **kw)


def main(scratch):
    p = run([sys.executable, "-B", os.path.join(HERE, "test_portable11.py")])
    say("test_portable11.py " + " ".join(x for x in p.stderr.splitlines() if x.startswith(("Ran", "OK", "FAILED"))))
    if p.returncode:
        say(p.stderr[-3000:])

    say("\n== collision key per Python / Unicode version (code points whose key differs from themselves) ==")
    tables = {}
    for py in PYTHONS:
        if not os.path.exists(py):
            continue
        rep = json.loads(run([py, "-B", os.path.join(HERE, "portable11.py"), "report"]).stdout)
        dump = run([py, "-B", os.path.join(HERE, "portable11.py"), "dump"]).stdout.splitlines()
        tables[rep["unicode"]] = dict(x.split(" ", 1) for x in dump)
        say(f"  {py:32s} Python {rep['python']:8s} Unicode {rep['unicode']}: {len(dump)} mapped code points; "
            f"final NFC changes the key for {rep['final_nfc_changes_key']}; multi-char full folds "
            f"{rep['multi_char_full_folds']}")
    base = tables.get("15.0.0")
    for v, t in sorted(tables.items()):
        if v == "15.0.0" or base is None:
            continue
        added = sorted(set(t) - set(base))
        removed = sorted(set(base) - set(t))
        changed = sorted(k for k in set(t) & set(base) if t[k] != base[k])
        say(f"  vs pinned 15.0.0, Unicode {v}: +{len(added)} -{len(removed)} changed {len(changed)}"
            + (f"; added {', '.join('U+' + a.lstrip('0') + '->' + t[a] for a in added[:30])}" if added else "")
            + (f"; removed (absent in {v}) {', '.join('U+' + a.lstrip('0') for a in removed[:12])}"
               f"{' ...' if len(removed) > 12 else ''}" if removed else ""))

    say("\n== real APFS + git test ==")
    for d in ("apfs-probe", "git"):
        full = os.path.join(scratch, d)
        if os.path.exists(full):
            if shutil.which("trash") is None:
                sys.exit(f"{full} exists and `trash` is unavailable; move it aside by hand")
            subprocess.run(["trash", full], check=True)
    p = run([sys.executable, "-B", os.path.join(HERE, "gitcheck.py"), scratch])
    OUT.extend(p.stdout.splitlines())
    print(p.stdout[-2000:])
    if p.returncode:
        say("gitcheck FAILED: " + p.stderr[-2000:])
    with open(os.path.join(HERE, "raw_names.txt"), "w") as f:
        f.write("\n".join(OUT) + "\n")
    return p.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
