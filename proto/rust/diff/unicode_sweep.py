#!/usr/bin/env python3
"""Compare Rust's Unicode-dependent rules with Python's, over every code point.
    cargo run -q --release --bin unicode-sweep | python3 unicode_sweep.py
"""
import re
import sys
import unicodedata

DIG = re.compile(r"^[0-9]$")
letters = "exoinfatruls~y"
fold_res = {L: re.compile("^" + re.escape(L) + "$", re.I | re.A) for L in "exoinfatrulsyk"}
diff = {"space": [], "digit": [], "lower": [], "fold": []}
n = 0
for line in sys.stdin:
    parts = line.rstrip("\n").split(" ")
    cp = int(parts[0], 16)
    sp, dg = parts[1] == "1", parts[2] == "1"
    low = parts[3]
    fo = int(parts[4], 16)
    c = chr(cp)
    n += 1
    if cp in range(0xD800, 0xE000):
        continue
    if (c in ' \t') != sp:
        diff["space"].append(hex(cp))
    if bool(DIG.match(c)) != dg:
        diff["digit"].append((hex(cp), unicodedata.category(c)))
    pl = c.translate(str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'))
    want = "" if pl == c else ",".join(f"{ord(x):x}" for x in pl)
    if want != low:
        diff["lower"].append((hex(cp), want, low))
    for L, rx in fold_res.items():
        if bool(rx.match(c)) != (chr(fo) == L) and not (c.isascii() and False):
            diff["fold"].append((hex(cp), L))
print(f"code points: {n}  (python {sys.version.split()[0]}, unicode {unicodedata.unidata_version})")
for k, v in diff.items():
    print(f"{k}: {len(v)} differences", v[:12])
