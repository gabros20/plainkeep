"""7b. How long after a local unlink does iCloud send the delete to the server (delete-item job)?
The APFS document id (ATTR_CMN_DOCUMENT_ID, what the provider logs as docID(...)) is read before the
unlink, then the unified log is polled for that docID's delete-item."""
import ctypes
import json
import os
import subprocess
import sys
import time

import common as c

D = c.TEST / "t7" / "delay"
os.makedirs(D, exist_ok=True)
libc = ctypes.CDLL(None, use_errno=True)
libc.getattrlist.argtypes = [ctypes.c_char_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32]
FSOPT_ATTR_CMN_EXTENDED = 0x20


class AttrList(ctypes.Structure):
    _fields_ = [("bitmapcount", ctypes.c_ushort), ("reserved", ctypes.c_uint16), ("commonattr", ctypes.c_uint32),
                ("volattr", ctypes.c_uint32), ("dirattr", ctypes.c_uint32), ("fileattr", ctypes.c_uint32),
                ("forkattr", ctypes.c_uint32)]


ATTR_CMN_DOCUMENT_ID = 0x00100000


def doc_id(p):
    al = AttrList(5, 0, ATTR_CMN_DOCUMENT_ID, 0, 0, 0, 0)
    buf = (ctypes.c_uint32 * 2)()
    if libc.getattrlist(os.fsencode(str(p)), ctypes.byref(al), buf, ctypes.sizeof(buf), FSOPT_ATTR_CMN_EXTENDED) != 0:
        raise OSError(ctypes.get_errno(), "getattrlist")
    return buf[1]


def find_delete(start, did):
    out = subprocess.run(["/usr/bin/log", "show", "--start", start, "--style", "compact", "--predicate",
                          f'subsystem BEGINSWITH "com.apple.FileProvider" AND composedMessage CONTAINS "delete-item(docID({did})"'],
                         capture_output=True, text=True, timeout=120).stdout
    for ln in out.splitlines():
        if "done executing" in ln:
            return ln.split()[1]
    return None


N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
rows = []
for i in range(N):
    p = D / f"d{i}.md"
    c.write(p, b"x\n")
    c.wait_uploaded(p, 90)
    time.sleep(2)
    did = doc_id(p)
    start = time.strftime("%Y-%m-%d %H:%M:%S")
    t_unlink = time.time()
    os.unlink(p)
    seen = None
    while time.time() - t_unlink < 240 and seen is None:
        time.sleep(10)
        seen = find_delete(start, did)
    delay = None
    if seen:
        h, m, s = seen.split(":")
        lt = time.localtime(t_unlink)
        t_seen = time.mktime(lt[:3] + (int(h), int(m), 0) + lt[6:]) + float(s)
        delay = round(t_seen - t_unlink, 1)
    rows.append({"docID": did, "unlinked": time.strftime("%H:%M:%S", time.localtime(t_unlink)), "delete_item_at": seen,
                 "delay_s": delay})
    print(rows[-1], flush=True)
print(c.dump("t7b_delete_delay", rows))
