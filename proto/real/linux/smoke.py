"""Smoke test of the recorder: write a file, fsync, mark."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crashlib import mark
mnt = sys.argv[-1]
mark("start")
fd = os.open(os.path.join(mnt, "a"), os.O_CREAT | os.O_WRONLY, 0o644)
os.write(fd, b"hello" * 1000)
os.fsync(fd)
os.close(fd)
mark("fsynced")
