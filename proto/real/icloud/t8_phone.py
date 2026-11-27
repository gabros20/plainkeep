"""8. Changes ARRIVING FROM ANOTHER DEVICE (an iPhone, Files app), seen locally on the Mac.

Folder: ~/Library/Mobile Documents/com~apple~CloudDocs/pk-icloud-test-20261127b/
  c.png  the Mac rewrites it every 0.5 s (a ~450 B synthetic PNG) while the person edits it on the
         iPhone (Markup -> Done): a two-device content conflict. A phone save is recognisable by its
         size (Markup re-encodes: far larger than 450 B).
  d.md   the person deletes it on the iPhone.
Recorded: FSEvents (file events + inode), NSURL upload/conflict/dataless state of both files at 250 ms,
the folder listing (new names such as "c 2.png"), NSFileVersion conflict versions with their saving
device, and the APFS document ids so the provider log can be searched afterwards (t8_log.py).
Stops writing c.png at the first conflict sign or phone-sized version; ends when both actions are seen
(+90 s) or after <minutes>.   usage: python3 -B t8_phone.py <minutes>
"""
import ctypes
import json
import os
import struct
import sys
import time
import zlib
from pathlib import Path

import common as c
import Foundation as F

c.TEST = c.HOME / "Library/Mobile Documents/com~apple~CloudDocs/pk-icloud-test-20261127b"
import fsev  # noqa: E402

D = c.TEST
os.makedirs(D, exist_ok=True)
LIMIT = float(sys.argv[1]) * 60 if len(sys.argv) > 1 else 900

libc = ctypes.CDLL(None, use_errno=True)
libc.getattrlist.argtypes = [ctypes.c_char_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32]


class AL(ctypes.Structure):
    _fields_ = [("b", ctypes.c_ushort), ("r", ctypes.c_uint16), ("c", ctypes.c_uint32), ("v", ctypes.c_uint32),
                ("d", ctypes.c_uint32), ("f", ctypes.c_uint32), ("k", ctypes.c_uint32)]


def doc_id(p):
    al, buf = AL(5, 0, 0x00100000, 0, 0, 0, 0), (ctypes.c_uint32 * 2)()
    return buf[1] if libc.getattrlist(os.fsencode(str(p)), ctypes.byref(al), buf, 8, 0x20) == 0 else None


def png(rgb, w=160, h=160):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")


def versions(p):
    if not p.exists():
        return []
    vs = F.NSFileVersion.unresolvedConflictVersionsOfItemAtURL_(F.NSURL.fileURLWithPath_(str(p))) or []
    out = []
    for v in vs:
        try:
            sz = os.path.getsize(str(v.URL().path()))
        except OSError:
            sz = None
        out.append({"device": str(v.localizedNameOfSavingComputer()), "mtime": str(v.modificationDate()), "size": sz})
    return out


cp, dp = D / "c.png", D / "d.md"
if not cp.exists():
    c.write(cp, png((200, 40, 40)))
if not dp.exists() and not (D / ".d-created").exists():
    c.write(dp, b"# delete me on the iPhone\n")
(D / ".d-created").exists() or open(D / ".d-created", "w").close()
c.wait_uploaded(cp, 90)
if dp.exists():
    c.wait_uploaded(dp, 90)
R = {"doc_ids": {"c.png": doc_id(cp), "d.md": doc_id(dp)}, "inodes": {"c.png": os.lstat(cp).st_ino, "d.md": os.lstat(dp).st_ino},
     "start": time.strftime("%Y-%m-%d %H:%M:%S")}
w = fsev.Watcher(D, mark_self=True)
names0 = set(os.listdir(D))
evlog, states, fs_events = [], [], []
t0, i, stop_writing, done_at = time.monotonic(), 0, None, None
last_write = -1.0
print("READY", time.strftime("%H:%M:%S"), json.dumps(R), flush=True)
my_sizes = {os.path.getsize(cp)}
while True:
    now = time.monotonic() - t0
    if stop_writing is None and now - last_write >= 0.5:
        i += 1
        data = png(((i * 37) % 256, (i * 91) % 256, 120))
        my_sizes.add(len(data))
        c.write(cp, data)
        last_write = now
    st = {}
    for name, p in (("c.png", cp), ("d.md", dp)):
        if os.path.lexists(p):
            s = os.lstat(p)
            u = c.ubiq(p)
            st[name] = {"exists": True, "ino": s.st_ino, "size": s.st_size, "dataless": bool(s.st_flags & c.SF_DATALESS),
                        "uploaded": u["uploaded"], "uploading": u["uploading"], "conflicts": u["conflicts"],
                        "dl": u["dl_status"]}
        else:
            st[name] = {"exists": False}
    listing = sorted(set(os.listdir(D)))
    key = {"listing": listing, "c_conf": st["c.png"].get("conflicts"), "c_size_foreign": (
        st["c.png"].get("size") not in my_sizes) if st["c.png"].get("exists") else None,
        "d_exists": st["d.md"]["exists"]}
    if not states or states[-1][1] != key:
        vs = versions(cp)
        states.append((round(now, 2), key, st, vs))
        print(round(now, 1), time.strftime("%H:%M:%S"), json.dumps(key), json.dumps(vs), flush=True)
    for e in w.take(settle=0):
        if e["path"].endswith("/c.png") and e["flags"] in (["ItemModified", "ItemIsFile", "OwnEvent"],
                                                         ["ItemInodeMetaMod", "ItemModified", "ItemIsFile", "OwnEvent"],
                                                         ["ItemIsFile", "ItemCloned"]):
            continue                      # the Mac writer's own rewrites and the provider's upload clones
        e["wall"] = time.strftime("%H:%M:%S")
        fs_events.append(e)
        print("FSEV", e["wall"], e["path"].split("/")[-1], e["ino"], e["flags"], flush=True)
    conflict_seen = bool(key["c_conf"]) or bool(key["c_size_foreign"]) or any(n not in names0 for n in listing)
    if conflict_seen and stop_writing is None:
        stop_writing = now
        print("STOP WRITING at", round(now, 1), flush=True)
    if conflict_seen and not key["d_exists"] and done_at is None:
        done_at = now
    if (done_at is not None and now - done_at > 90) or now > LIMIT + 90:
        break
    if stop_writing is None and now > LIMIT:
        stop_writing = now
    time.sleep(0.25)
w.close()
R.update({"writes": i, "stopped_writing_s": stop_writing, "states": states, "fs_events": fs_events,
          "final_versions": versions(cp), "final_listing": sorted(os.listdir(D)),
          "final_c": {"size": os.path.getsize(cp) if cp.exists() else None, "ubiq": c.ubiq(cp) if cp.exists() else None},
          "end": time.strftime("%Y-%m-%d %H:%M:%S")})
print(c.dump("t8_phone", R))
