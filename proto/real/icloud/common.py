"""Shared helpers for the real iCloud Drive probes (macOS, PyObjC from the user's python3).

Everything here touches ONLY the dedicated test folder TEST (and its children). Nothing lists or
reads anything else in iCloud Drive. Run with `python3 -B`.
"""
import ctypes
import ctypes.util
import json
import os
import subprocess
import time
from pathlib import Path

import Foundation as F

HOME = Path(os.path.expanduser("~"))
TEST = HOME / "Library/Mobile Documents/com~apple~CloudDocs/pk-icloud-test-20261127"
OUT = Path(__file__).resolve().parent

RENAME_SWAP, RENAME_EXCL = 0x2, 0x4
SF_DATALESS = 0x40000000          # sys/stat.h: file is a dataless placeholder (APFS)
UF_COMPRESSED = 0x20
UF_HIDDEN = 0x8000
SF_ARCHIVED = 0x10000

_libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
_libc.renamex_np.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
_libc.clonefile.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32]


def _chk(rc, path):
    if rc != 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e), str(path))


def renamex(src, dst, flags):
    _chk(_libc.renamex_np(os.fsencode(str(src)), os.fsencode(str(dst)), flags), dst)


def clonefile(src, dst):
    _chk(_libc.clonefile(os.fsencode(str(src)), os.fsencode(str(dst)), 0), dst)


def guard(p):
    p = Path(p).resolve() if Path(p).exists() else Path(os.path.abspath(p))
    if not str(p).startswith(str(TEST)):
        raise RuntimeError(f"refusing to touch {p}: outside the test folder")
    return p


def st(p):
    s = os.lstat(p)
    return {"ino": s.st_ino, "dev": s.st_dev, "size": s.st_size, "blocks": s.st_blocks,
            "mtime_ns": s.st_mtime_ns, "ctime_ns": s.st_ctime_ns, "flags": hex(s.st_flags),
            "dataless": bool(s.st_flags & SF_DATALESS), "nlink": s.st_nlink}


KEYS = {
    "ubiq": "NSURLIsUbiquitousItemKey",
    "uploaded": "NSURLUbiquitousItemIsUploadedKey",
    "uploading": "NSURLUbiquitousItemIsUploadingKey",
    "upload_err": "NSURLUbiquitousItemUploadingErrorKey",
    "dl_status": "NSURLUbiquitousItemDownloadingStatusKey",
    "downloading": "NSURLUbiquitousItemIsDownloadingKey",
    "conflicts": "NSURLUbiquitousItemHasUnresolvedConflictsKey",
    "excluded": "NSURLUbiquitousItemIsExcludedFromSyncKey",
    "file_res_id": "NSURLFileResourceIdentifierKey",
    "file_id": "NSURLFileIdentifierKey",
}


def ubiq(p):
    url = F.NSURL.fileURLWithPath_(str(p))
    out = {}
    for short, k in KEYS.items():
        ok, val, err = url.getResourceValue_forKey_error_(None, k, None)
        if not ok:
            out[short] = f"ERR {err}" if err else None
            continue
        if val is None:
            out[short] = None
        elif short == "upload_err":
            out[short] = str(val.localizedDescription())
        elif short in ("file_res_id",):
            out[short] = str(val)[:40]
        else:
            try:
                out[short] = val if isinstance(val, (bool, int, str)) else (bool(val) if short not in ("dl_status", "file_id") else str(val))
            except Exception:
                out[short] = str(val)
        url.removeCachedResourceValueForKey_(k)
    return out


def fm():
    return F.NSFileManager.defaultManager()


def evict(p):
    ok, err = fm().evictUbiquitousItemAtURL_error_(F.NSURL.fileURLWithPath_(str(guard(p))), None)
    return bool(ok), (str(err.localizedDescription()) if err else None)


def start_download(p):
    ok, err = fm().startDownloadingUbiquitousItemAtURL_error_(F.NSURL.fileURLWithPath_(str(guard(p))), None)
    return bool(ok), (str(err.localizedDescription()) if err else None)


def wait_uploaded(p, timeout=120, poll=1.0):
    t0 = time.monotonic()
    last = None
    while time.monotonic() - t0 < timeout:
        last = ubiq(p)
        if last.get("uploaded") is True and not last.get("uploading"):
            return round(time.monotonic() - t0, 1), last
        time.sleep(poll)
    return None, last


def brctl_status_test():
    """`brctl status` output, filtered to lines about the test folder only (other items are dropped
    unread: we count lines, never print them)."""
    r = subprocess.run(["brctl", "status", "com.apple.CloudDocs"], capture_output=True, text=True, timeout=60)
    lines = (r.stdout + r.stderr).splitlines()
    mine = [ln for ln in lines if "pk-icloud-test-20261127" in ln]
    return {"rc": r.returncode, "total_lines": len(lines), "test_lines": mine}


def dump(name, obj):
    path = OUT / f"raw_{name}.json"
    path.write_text(json.dumps(obj, indent=2, default=str))
    return path


def write(p, data):
    p = guard(p)
    with open(p, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
