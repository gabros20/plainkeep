"""1. Volume capabilities inside an iCloud Drive folder, and whether uploads stay correct after an exchange.

Upload correctness is verified end to end: after the exchange settles, both files are EVICTED (local
bytes dropped) and read back, which materialises them from the server copy.
"""
import errno
import os
import subprocess
import sys
import time

import common as c

D = c.TEST / "t1"
os.makedirs(D, exist_ok=True)
R = {}


def xattrs(p):
    r = subprocess.run(["xattr", str(p)], capture_output=True, text=True)
    return r.stdout.split()


def try_(name, fn):
    try:
        R[name] = {"ok": True, "result": fn()}
    except OSError as e:
        R[name] = {"ok": False, "errno": errno.errorcode.get(e.errno, e.errno), "msg": e.strerror}


# --- the custody8.probe() set, verbatim semantics
a, b, cc, d, e = (D / f"p-{x}.md" for x in "abcde")
c.write(a, b"A-original\n")
c.write(b, b"B-original\n")
up_a = c.wait_uploaded(a, 90)
up_b = c.wait_uploaded(b, 90)
R["initial_upload_s"] = [up_a[0], up_b[0]]
R["xattrs_after_upload"] = xattrs(a)
sa0, sb0, ua0, ub0 = c.st(a), c.st(b), c.ubiq(a), c.ubiq(b)

# ctime: does the provider touch the file (xattr, flags) AFTER the upload, without a content change?
time.sleep(5)
R["ctime_drift_after_upload_ns"] = c.st(a)["ctime_ns"] - sa0["ctime_ns"]


def exchange():
    c.renamex(a, b, c.RENAME_SWAP)
    return {"a_now": open(a, "rb").read().decode(), "b_now": open(b, "rb").read().decode(),
            "ino_a_before": sa0["ino"], "ino_a_after": c.st(a)["ino"],
            "ino_b_before": sb0["ino"], "ino_b_after": c.st(b)["ino"],
            "file_id_a_before": ua0["file_id"], "file_id_a_after": c.ubiq(a)["file_id"],
            "ctime_a_changed": c.st(a)["ctime_ns"] != sa0["ctime_ns"]}


try_("renamex_swap", exchange)
t0 = time.monotonic()
ua = c.wait_uploaded(a, 120)
ub = c.wait_uploaded(b, 120)
R["upload_after_exchange_s"] = [ua[0], ub[0]]
R["brctl_after_exchange"] = c.brctl_status_test()

# end-to-end: evict, then read back from the server copy
time.sleep(3)
R["evict_a"] = c.evict(a)
R["evict_b"] = c.evict(b)
time.sleep(3)
R["after_evict_a"] = {"st": c.st(a), "ubiq": c.ubiq(a)}
R["readback_after_exchange"] = {"a": open(a, "rb").read().decode(), "b": open(b, "rb").read().decode()}
R["exchange_upload_correct"] = R["readback_after_exchange"] == {"a": "B-original\n", "b": "A-original\n"}

# RENAME_EXCL onto a free name, and onto a taken name
try_("renamex_excl_free", lambda: (c.renamex(a, cc, c.RENAME_EXCL), os.path.exists(cc) and not os.path.exists(a))[1])
try_("renamex_excl_taken", lambda: c.renamex(cc, b, c.RENAME_EXCL))
R["renamex_excl_taken_kept_both"] = os.path.exists(cc) and open(b, "rb").read() == b"A-original\n"

# hard link
try_("link", lambda: (os.link(b, d), c.st(b)["nlink"])[1])
time.sleep(1)
if os.path.exists(d):
    R["link_upload"] = {"b": c.wait_uploaded(b, 60)[1], "d": c.wait_uploaded(d, 60)[1]}
    R["link_same_ino"] = c.st(b)["ino"] == c.st(d)["ino"]

# clonefile
try_("clonefile", lambda: (c.clonefile(cc, e), open(e, "rb").read().decode())[1])
if os.path.exists(e):
    R["clone_upload_s"] = c.wait_uploaded(e, 60)[0]

# O_EXCL
f_ex = D / "oexcl.md"


def oexcl():
    fd = os.open(f_ex, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    os.write(fd, b"one write\n")
    os.close(fd)
    try:
        os.open(f_ex, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        return "second O_EXCL SUCCEEDED (bad)"
    except FileExistsError:
        return "second O_EXCL -> EEXIST"


try_("o_excl", oexcl)

# ctime on every write: same size, same mtime restored
s0 = c.st(f_ex)
with open(f_ex, "r+b") as f:
    f.write(b"ONE")
os.utime(f_ex, ns=(s0["mtime_ns"], s0["mtime_ns"]))
s1 = c.st(f_ex)
R["ctime_on_same_size_write"] = {"size_same": s0["size"] == s1["size"], "mtime_same": s0["mtime_ns"] == s1["mtime_ns"],
                                 "ctime_changed": s0["ctime_ns"] != s1["ctime_ns"]}

# file id stability across an in-place write, an upload and an eviction + materialisation
g = D / "id.md"
c.write(g, b"id test\n")
i0 = (c.st(g)["ino"], c.ubiq(g)["file_res_id"])
c.wait_uploaded(g, 60)
i1 = (c.st(g)["ino"], c.ubiq(g)["file_res_id"])
c.evict(g)
time.sleep(3)
i2 = (c.st(g)["ino"], c.ubiq(g)["file_res_id"], c.st(g)["dataless"])
open(g, "rb").read()
i3 = (c.st(g)["ino"], c.ubiq(g)["file_res_id"], c.st(g)["dataless"])
R["file_id_stability"] = {"created": i0, "uploaded": i1, "evicted": i2, "materialised": i3,
                          "ino_stable": i0[0] == i1[0] == i2[0] == i3[0]}

R["final_brctl"] = c.brctl_status_test()
print(c.dump("t1_caps", R))
import json
print(json.dumps(R, indent=1, default=str))
