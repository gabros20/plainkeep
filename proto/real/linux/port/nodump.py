"""Same-user process that marks itself non-dumpable (as ssh-agent, gpg-agent, some sandboxes do), maps a file
writable and shared, closes the descriptor and sleeps. Usage: nodump.py <file> <seconds>"""
import ctypes, mmap, os, sys, time
libc = ctypes.CDLL(None)
libc.prctl(4, 0, 0, 0, 0)                      # PR_SET_DUMPABLE = 4, value 0
f = open(sys.argv[1], "r+b")
m = mmap.mmap(f.fileno(), 0, mmap.MAP_SHARED)  # python's mmap keeps a dup()ed fd: also an fd holder
f.close()
print("READY", flush=True)
time.sleep(float(sys.argv[2]))
