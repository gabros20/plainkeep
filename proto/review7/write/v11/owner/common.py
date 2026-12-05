"""Shared by the tests: deterministic set order (re-exec with PYTHONHASHSEED=0), raw output files."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "v09"))
sys.path.insert(0, HERE)


def deterministic():
    if os.environ.get("PYTHONHASHSEED") != "0":
        env = dict(os.environ, PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1")
        os.execve(sys.executable, [sys.executable, "-B"] + sys.argv, env)


class Raw:
    def __init__(self, name):
        self.path = os.path.join(HERE, f"raw_{name}.txt")
        self.lines = []

    def __call__(self, label, obj=""):
        s = label if obj == "" else f"{label}: {json.dumps(obj, default=str, sort_keys=True)}"
        print(s)
        self.lines.append(s)

    def save(self):
        with open(self.path, "w") as f:
            f.write("\n".join(self.lines) + "\n")
