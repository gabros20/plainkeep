"""Minimal FSEvents watcher through ctypes (pyobjc-framework-FSEvents is not installed): per-file events
with flags, event ids and, via extended data, the inode (file id). Watches ONE path (the test folder)."""
import ctypes
import ctypes.util
import threading
import time

import objc

CS = ctypes.CDLL("/System/Library/Frameworks/CoreServices.framework/CoreServices")
CF = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
DISPATCH = ctypes.CDLL("/usr/lib/system/libdispatch.dylib")

kUseCFTypes, kNoDefer, kWatchRoot, kFileEvents, kMarkSelf, kUseExtendedData = 0x1, 0x2, 0x4, 0x10, 0x20, 0x40
NOW = 0xFFFFFFFFFFFFFFFF

FLAGS = {0x1: "MustScanSubDirs", 0x2: "UserDropped", 0x4: "KernelDropped", 0x8: "EventIdsWrapped",
         0x10: "HistoryDone", 0x20: "RootChanged", 0x40: "Mount", 0x80: "Unmount", 0x100: "ItemCreated",
         0x200: "ItemRemoved", 0x400: "ItemInodeMetaMod", 0x800: "ItemRenamed", 0x1000: "ItemModified",
         0x2000: "ItemFinderInfoMod", 0x4000: "ItemChangeOwner", 0x8000: "ItemXattrMod", 0x10000: "ItemIsFile",
         0x20000: "ItemIsDir", 0x40000: "ItemIsSymlink", 0x80000: "OwnEvent", 0x100000: "ItemIsHardlink",
         0x200000: "ItemIsLastHardlink", 0x400000: "ItemCloned"}


def names(f):
    return [n for b, n in FLAGS.items() if f & b]


CB = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_uint64))
CS.FSEventStreamCreate.restype = ctypes.c_void_p
CS.FSEventStreamCreate.argtypes = [ctypes.c_void_p, CB, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint64,
                                   ctypes.c_double, ctypes.c_uint32]
CS.FSEventStreamSetDispatchQueue.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
CS.FSEventStreamStart.argtypes = [ctypes.c_void_p]
CS.FSEventStreamStop.argtypes = [ctypes.c_void_p]
CS.FSEventStreamInvalidate.argtypes = [ctypes.c_void_p]
CS.FSEventStreamRelease.argtypes = [ctypes.c_void_p]
CS.FSEventStreamFlushSync.argtypes = [ctypes.c_void_p]
DISPATCH.dispatch_queue_create.restype = ctypes.c_void_p
DISPATCH.dispatch_queue_create.argtypes = [ctypes.c_char_p, ctypes.c_void_p]


class Watcher:
    def __init__(self, path, mark_self=True):
        self.events = []
        self.lock = threading.Lock()
        self._cb = CB(self._on)
        import Foundation as F
        arr = F.NSArray.arrayWithObject_(str(path))
        flags = kUseCFTypes | kNoDefer | kFileEvents | kUseExtendedData | (kMarkSelf if mark_self else 0)
        self._arr = arr
        self.stream = CS.FSEventStreamCreate(None, self._cb, None, objc.pyobjc_id(arr), NOW, 0.05, flags)
        self.q = DISPATCH.dispatch_queue_create(b"pk.fsev", None)
        CS.FSEventStreamSetDispatchQueue(self.stream, self.q)
        CS.FSEventStreamStart(self.stream)
        self.t0 = time.monotonic()

    def _on(self, stream, info, n, paths, flags, ids):
        arr = objc.objc_object(c_void_p=paths)
        with self.lock:
            for i in range(n):
                d = arr[i]
                p = str(d["path"]) if hasattr(d, "keys") else str(d)
                ino = d.get("fileID") if hasattr(d, "get") else None
                self.events.append({"t": round(time.monotonic() - self.t0, 3), "path": p,
                                    "ino": int(ino) if ino is not None else None, "id": ids[i],
                                    "flags": names(flags[i])})

    def take(self, settle=1.5):
        time.sleep(settle)
        CS.FSEventStreamFlushSync(self.stream)
        with self.lock:
            ev, self.events = self.events, []
        return ev

    def close(self):
        CS.FSEventStreamStop(self.stream)
        CS.FSEventStreamInvalidate(self.stream)
        CS.FSEventStreamRelease(self.stream)
