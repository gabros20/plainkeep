import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pkwrites import WriterLock
mode, lockp, counter, inside, n = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
viol = 0
def rd(p):
    try: return int(open(p).read() or 0)     # empty = caught mid-truncate by the other process
    except ValueError: return 0
lk = WriterLock(lockp)
for _ in range(n):
    if mode == "lock": lk.acquire()
    try:
        fd = os.open(inside, os.O_CREAT | os.O_EXCL | os.O_WRONLY)   # overlap detector
        v = rd(counter)
        time.sleep(0.0002)
        open(counter, "w").write(str(v + 1))
        os.close(fd); os.unlink(inside)
    except FileExistsError:
        viol += 1
        v = rd(counter); time.sleep(0.0002); open(counter, "w").write(str(v + 1))
    finally:
        if mode == "lock": lk.release()
print(viol)
