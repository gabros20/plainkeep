# LINUX PORT of proto/review4/mutation/mmap_proc.py: MS_SYNC is 4 on Linux (0x10 on macOS); nothing else changed.
"""A writer that holds only a writable shared mapping: open `path`, mmap it MAP_SHARED|PROT_WRITE, CLOSE
the descriptor, say READY, wait for GO, sleep `delay_ms`, write `marker` into the mapping (same size,
over the padding at the end), msync(MS_SYNC), say WROTE <rc>, keep the mapping `hold_ms`, exit.
ctypes mmap: Python's mmap module keeps a dup()ed descriptor, which would hide the case."""
import ctypes
import ctypes.util
import os
import sys
import time

libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
libc.mmap.restype = ctypes.c_void_p
libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_longlong]
libc.msync.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]

path, delay_ms, marker, hold_ms = sys.argv[1], int(sys.argv[2]), sys.argv[3].encode(), int(sys.argv[4])
fd = os.open(path, os.O_RDWR)
n = os.fstat(fd).st_size
addr = libc.mmap(None, n, 0x1 | 0x2, 0x1, fd, 0)          # PROT_READ|PROT_WRITE, MAP_SHARED
assert addr not in (None, ctypes.c_void_p(-1).value)
os.close(fd)                                                # no descriptor left: only the mapping
print("READY", flush=True)
sys.stdin.readline()
time.sleep(delay_ms / 1000)
off = n - len(marker) - 1
ctypes.memmove(addr + off, marker, len(marker))
rc = libc.msync(addr, n, 0x4)                               # MS_SYNC on Linux (0x10 on macOS)
print(f"WROTE {rc}", flush=True)
time.sleep(hold_ms / 1000)
libc.munmap(addr, n)
