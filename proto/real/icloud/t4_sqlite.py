"""4. SQLite inside an iCloud Drive folder: what does iCloud upload while a database is written?

  WAL: autocheckpoint off, 1 transaction / 200 ms for 20 s; main, -wal and -shm polled at 250 ms.
  Rollback (DELETE journal): cache_size 8 pages so a big transaction spills pages into the main file
  BEFORE commit; the transaction is held open 20 s; main and -journal polled at 250 ms.
Then: eviction attempts on files a live connection holds, and an end-to-end check of what the server
copy of each file is (evict + read back, after the connections closed).
"""
import hashlib
import json
import os
import sqlite3
import threading
import time

import common as c

D = c.TEST / "t4"
os.makedirs(D, exist_ok=True)
R = {}


def poller(paths, stop, log):
    t0 = time.monotonic()
    last = {}
    while not stop.is_set():
        for p in paths:
            ex = os.path.exists(p)
            u = c.ubiq(p) if ex else {}
            key = (ex, u.get("ubiq"), u.get("uploaded"), u.get("uploading"), u.get("excluded"),
                   os.path.getsize(p) if ex else None)
            if last.get(p) != key:
                log.append((round(time.monotonic() - t0, 2), os.path.basename(p),
                            dict(zip(("exists", "ubiq", "uploaded", "uploading", "excluded", "size"), key))))
                last[p] = key
        time.sleep(0.25)


def transitions(log, name):
    return [(t, s) for t, n, s in log if n == name]


# ---------------- WAL
wal = D / "wal.db"
con = sqlite3.connect(wal, isolation_level=None)
con.execute("PRAGMA journal_mode=WAL")
con.execute("PRAGMA wal_autocheckpoint=0")
con.execute("CREATE TABLE t(i INTEGER PRIMARY KEY, v TEXT)")
log, stop = [], threading.Event()
th = threading.Thread(target=poller, args=([str(wal), str(wal) + "-wal", str(wal) + "-shm"], stop, log), daemon=True)
th.start()
t0 = time.monotonic()
n = 0
while time.monotonic() - t0 < 20:
    con.execute("BEGIN")
    con.execute("INSERT INTO t(v) VALUES (?)", ("x" * 500,))
    con.execute("COMMIT")
    n += 1
    time.sleep(0.2)
R["wal_txns"] = n
# eviction while the connection is open, with uncheckpointed frames in -wal
R["wal_evict_open"] = {s: c.evict(str(wal) + s) for s in ("", "-wal", "-shm")}
time.sleep(10)
R["wal_rowcount_after_evict_attempt"] = con.execute("SELECT count(*) FROM t").fetchone()[0]
R["wal_integrity_live"] = con.execute("PRAGMA integrity_check").fetchone()[0]
stop.set(); th.join()
R["wal_log"] = {k: transitions(log, k) for k in ("wal.db", "wal.db-wal", "wal.db-shm")}
con.close()
R["wal_files_after_close"] = sorted(x for x in os.listdir(D) if x.startswith("wal.db"))

# ---------------- rollback journal
rb = D / "rb.db"
con = sqlite3.connect(rb, isolation_level=None)
con.execute("PRAGMA journal_mode=DELETE")
con.execute("CREATE TABLE t(i INTEGER PRIMARY KEY, v TEXT)")
con.execute("BEGIN")
for i in range(400):
    con.execute("INSERT INTO t(v) VALUES (?)", (os.urandom(200).hex(),))
con.execute("COMMIT")
c.wait_uploaded(rb, 90)
h_committed = hashlib.sha256(open(rb, "rb").read()).hexdigest()[:16]
con.execute("PRAGMA cache_size=8")
log2, stop2 = [], threading.Event()
th2 = threading.Thread(target=poller, args=([str(rb), str(rb) + "-journal"], stop2, log2), daemon=True)
th2.start()
con.execute("BEGIN")
con.execute("UPDATE t SET v = ?", ("y" * 400,))          # touches every page; spills with an 8-page cache
size_mid = os.path.getsize(rb)
h_mid = hashlib.sha256(open(rb, "rb").read()).hexdigest()[:16]
R["rb_main_modified_before_commit"] = h_mid != h_committed
R["rb_journal_exists_mid"] = os.path.exists(str(rb) + "-journal")
time.sleep(20)
R["rb_mid_state"] = {"main": c.ubiq(rb), "journal": c.ubiq(str(rb) + "-journal") if os.path.exists(str(rb) + "-journal") else None}
con.execute("COMMIT")
time.sleep(10)
stop2.set(); th2.join()
R["rb_log"] = {k: transitions(log2, k) for k in ("rb.db", "rb.db-journal")}
con.close()

# what the server holds: evict + read back each surviving file, in a fresh state
time.sleep(5)
srv = {}
for name in sorted(os.listdir(D)):
    p = D / name
    c.wait_uploaded(p, 60)
    ok = c.evict(p)
    time.sleep(1)
    data = open(p, "rb").read()
    srv[name] = {"evict": ok, "bytes": len(data)}
R["server_readback"] = srv
chk = sqlite3.connect(wal)
R["wal_reopen"] = {"rows": chk.execute("SELECT count(*) FROM t").fetchone()[0],
                   "integrity": chk.execute("PRAGMA integrity_check").fetchone()[0]}
chk.close()
R["brctl"] = c.brctl_status_test()
print(c.dump("t4_sqlite", R))
print(json.dumps({k: v for k, v in R.items() if not k.endswith("_log")}, indent=1, default=str))
for k in ("wal_log", "rb_log"):
    for name, tr in R[k].items():
        print(k, name)
        for t, s in tr:
            print("   ", t, s)
