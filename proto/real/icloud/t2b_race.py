"""2b. Is there a window in which a folder is uploaded before its ignore xattr lands?

  mN: mkdir in place, then set com.apple.fileprovider.ignore#P immediately (two syscalls)
  oN: mkdir OUTSIDE the domain (same APFS volume, /tmp), set the xattr, then rename into place
  sN: name it `<x>.nosync` from the start (rule by name, no window)
Short names (<= 5 chars) so the provider's log does not obfuscate them. Afterwards the unified log
is searched for create-item / delete-item on these names (scripted in t2b_log.sh).
"""
import json
import os
import time

import common as c
import Foundation as F

D = c.TEST / "t2b"
os.makedirs(D, exist_ok=True)
OUT = "/tmp/pk-real-icloud-prep"
os.makedirs(OUT, exist_ok=True)
N = 10
IGN = "com.apple.fileprovider.ignore#P"


def setx(p):
    os.setxattr(str(p), IGN, b"1") if hasattr(os, "setxattr") else None


import ctypes
_libc = ctypes.CDLL(None, use_errno=True)
_libc.setxattr.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_int]


def setxattr(p):
    rc = _libc.setxattr(os.fsencode(str(p)), IGN.encode(), b"1", 1, 0, 0)
    if rc != 0:
        raise OSError(ctypes.get_errno(), "setxattr", str(p))


t_start = time.strftime("%Y-%m-%d %H:%M:%S")
for i in range(N):
    m = D / f"m{i}"
    os.mkdir(m)
    setxattr(m)
    c.write(m / "f", b"x")
for i in range(3):
    o = os.path.join(OUT, f"o{i}")
    os.mkdir(o)
    setxattr(o)
    with open(os.path.join(o, "f"), "wb") as f:
        f.write(b"x")
    os.rename(o, D / f"o{i}")
for i in range(3):
    s = D / f"s{i}.nosync"
    os.mkdir(s)
    c.write(s / "f", b"x")
time.sleep(30)
R = {"t_start": t_start, "items": {}}
for name in [f"m{i}" for i in range(N)] + [f"o{i}" for i in range(3)] + [f"s{i}.nosync" for i in range(3)]:
    R["items"][name] = {"folder": c.ubiq(D / name), "file": c.ubiq(D / name / "f")}
print(c.dump("t2b_race", R))
for k, v in R["items"].items():
    print(k, "folder ubiq", v["folder"]["ubiq"], "excluded", v["folder"]["excluded"], "| file ubiq", v["file"]["ubiq"])
print("start", t_start)
