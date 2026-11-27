"""A separate editor process holding a descriptor: open `path`, say READY, wait for GO on stdin,
sleep `delay_ms`, rewrite the file through the descriptor with `marker` appended, say WROTE, keep the
descriptor open `hold_ms` more, then exit."""
import os
import sys
import time

path, delay_ms, marker, hold_ms = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4])
fd = os.open(path, os.O_RDWR)
base = os.pread(fd, 1 << 20, 0)
print("READY", flush=True)
sys.stdin.readline()
time.sleep(delay_ms / 1000)
data = base + f"\n{marker}\n".encode()
os.ftruncate(fd, 0)
os.pwrite(fd, data, 0)
print("WROTE", flush=True)
time.sleep(hold_ms / 1000)
os.close(fd)
