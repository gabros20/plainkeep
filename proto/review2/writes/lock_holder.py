import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pkwrites import WriterLock
lk = WriterLock(sys.argv[1]); assert lk.acquire(timeout=5)
print("locked", flush=True); time.sleep(60)
