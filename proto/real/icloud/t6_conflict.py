"""6. Conflict files. The Mac rewrites t6/pic.png (a synthetic solid-colour PNG) and t6/note.md every
0.5 s, so any edit made on another device is based on a stale version. A person edits pic.png on an
iPhone (Files > Markup > Done) while this runs. Watched, in the test folder only:
  - new names appearing (e.g. "pic 2.png")
  - NSURLUbiquitousItemHasUnresolvedConflictsKey and NSFileVersion unresolved conflict versions
Stops writing at the first sign of a conflict (or after the time limit), then observes 90 s more.
usage: python3 -B t6_conflict.py <minutes>
"""
import json
import os
import struct
import sys
import time
import zlib

import common as c
import Foundation as F

D = c.TEST / "t6"
os.makedirs(D, exist_ok=True)
LIMIT = float(sys.argv[1]) * 60 if len(sys.argv) > 1 else 900


def png(rgb, w=160, h=160):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def conflicts(p):
    url = F.NSURL.fileURLWithPath_(str(p))
    vs = F.NSFileVersion.unresolvedConflictVersionsOfItemAtURL_(url) or []
    return [{"name": str(v.localizedName()), "device": str(v.localizedNameOfSavingComputer()),
             "mtime": str(v.modificationDate()), "url": str(v.URL().path())} for v in vs]


pic, note = D / "pic.png", D / "note.md"
c.write(pic, png((200, 40, 40)))
c.write(note, b"# note\n\nv0\n")
c.wait_uploaded(pic, 90); c.wait_uploaded(note, 90)
names0 = set(os.listdir(D))
events, t0, i = [], time.monotonic(), 0
print("READY", time.strftime("%H:%M:%S"), flush=True)
stop_at = None
while True:
    now = time.monotonic() - t0
    if stop_at is None:
        i += 1
        c.write(pic, png(((i * 37) % 256, (i * 91) % 256, 120)))
        c.write(note, f"# note\n\nv{i}\n".encode())
    names = set(os.listdir(D))
    new = sorted(names - names0)
    flags = {n: c.ubiq(D / n).get("conflicts") for n in sorted(names)}
    cv = {n: conflicts(D / n) for n in ("pic.png", "note.md") if (D / n).exists()}
    sig = {"new": new, "flags": flags, "versions": cv}
    if not events or events[-1][1] != sig:
        events.append((round(now, 1), sig))
        print(round(now, 1), json.dumps(sig, default=str), flush=True)
    seen = new or any(flags.values()) or any(cv.values())
    if seen and stop_at is None:
        stop_at = now
        print("CONFLICT SIGNAL at", round(now, 1), "- writing stopped", flush=True)
    if (stop_at is not None and now - stop_at > 90) or now > LIMIT + 90:
        break
    if stop_at is None and now > LIMIT:
        stop_at = now
    time.sleep(0.5)

final = {}
for n in sorted(os.listdir(D)):
    p = D / n
    final[n] = {"st": c.st(p), "ubiq": c.ubiq(p), "head": open(p, "rb").read(40).hex() if p.is_file() else None,
                "xattrs": os.listxattr(str(p)) if hasattr(os, "listxattr") else None}
R = {"writes": i, "events": events, "final": final, "stopped_at": stop_at}
print(c.dump("t6_conflict", R))
