"""D1 / D13 prototype tests. Run once: python3 test_writes.py   (PK_QUICK=1 for a smoke run)."""
import os, sys, shutil, time, threading, subprocess, random, statistics, signal, tempfile, json, errno
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pkwrites as pk

SCRATCH = "/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/review2-writes"
QUICK = bool(os.environ.get("PK_QUICK"))
ITERS = 200 if QUICK else 2000
OUT = []
def say(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); OUT.append(s)
sys.setswitchinterval(1e-5)

# ---------------------------------------------------------------- item 1 + 2: the race
def spin_until(t):
    while time.perf_counter() < t: pass

class Race:
    def __init__(s, root, writer, editor, tight, grace=0.005):
        s.root, s.writer, s.editor, s.tight, s.grace = root, writer, editor, tight, grace
        os.makedirs(root, exist_ok=True)
        s.bar = threading.Barrier(3); s.stop = False; s.ctx = {}
        s.threads = [threading.Thread(target=s._w), threading.Thread(target=s._e)]
        for t in s.threads: t.start()
    def _w(s):
        while True:
            s.bar.wait()
            if s.stop: return
            c = s.ctx; p, tmp = c["path"], c["wtmp"]
            if s.writer == "naive": c["wres"] = pk.naive_replace(p, c["new"], c["bh"], tmp, s.tight)
            else: c["wres"] = pk.swap_replace(p, c["new"], c["bh"], tmp, s.grace, s.tight)
            s.bar.wait()
    def _e(s):
        while True:
            s.bar.wait()
            if s.stop: return
            c = s.ctx; t0 = time.perf_counter(); spin_until(t0 + c["delay"])
            data = c["edata"]
            if s.editor == "rename":
                with open(c["etmp"], "wb") as f: f.write(data)
                os.rename(c["etmp"], c["path"])
            elif s.editor == "inplace":
                fd = os.open(c["path"], os.O_WRONLY | os.O_TRUNC); os.write(fd, data); os.close(fd)
            elif s.editor == "fdheld":
                os.ftruncate(c["fd"], 0); os.write(c["fd"], data); os.close(c["fd"])
            s.bar.wait()
    def run(s, iters, span):
        st = dict(n=iters, lost=0, aborted=0, committed=0, conflict=0, conflict_late=0, editor_in_path=0, editor_in_sibling=0)
        for i in range(iters):
            for f in os.listdir(s.root): os.unlink(os.path.join(s.root, f))
            path = os.path.join(s.root, "note.md"); base = f"base-{i}\n".encode() * 50
            open(path, "wb").write(base)
            marker = f"EDITOR-{i}-{random.random()}".encode()
            s.ctx = dict(path=path, wtmp=os.path.join(s.root, ".w.tmp"), etmp=os.path.join(s.root, ".e.tmp"),
                         new=f"WRITER-{i}\n".encode() * 50, bh=pk.sha(path), edata=marker * 20,
                         delay=random.uniform(0, span))
            if s.editor == "fdheld": s.ctx["fd"] = os.open(path, os.O_WRONLY)
            s.bar.wait(); s.bar.wait()
            res = s.ctx["wres"]["outcome"]; st[res] += 1
            in_path = marker in open(path, "rb").read()
            in_sib = any(marker in open(os.path.join(s.root, f), "rb").read()
                         for f in os.listdir(s.root) if f != "note.md")
            st["editor_in_path"] += in_path; st["editor_in_sibling"] += in_sib
            if not (in_path or in_sib): st["lost"] += 1
        return st
    def close(s):
        s.stop = True; s.bar.wait()
        for t in s.threads: t.join()

def pilot(tight):
    d = os.path.join(SCRATCH, "pilot"); os.makedirs(d, exist_ok=True); ts = []
    for i in range(60):
        p = os.path.join(d, "n.md"); open(p, "wb").write(b"x" * 500); h = pk.sha(p)
        t = time.perf_counter(); pk.naive_replace(p, b"y" * 500, h, os.path.join(d, ".t"), tight); ts.append(time.perf_counter() - t)
        os.unlink(p)
    return statistics.median(ts)

def race_suite():
    say(f"== items 1+2: check-then-replace race, {ITERS} iterations per cell ==")
    say("editor delay ~ U(0, 1.2 x writer duration); 'lost' = editor bytes in neither note.md nor any sibling")
    table = {}
    for tight in (False, True):
        span = pilot(tight) * 1.2
        say(f"-- window={'tight (tmp written BEFORE check; check->rename only)' if tight else 'wide (check, then write tmp+fsync, then rename)'}  writer duration median x1.2 = {span*1e6:.0f} us")
        for editor in ("rename", "inplace", "fdheld"):
            for writer in ("naive", "swap"):
                r = Race(os.path.join(SCRATCH, f"race-{int(tight)}-{editor}-{writer}"), writer, editor, tight, grace=0.005)
                st = r.run(ITERS, span); r.close(); table[(tight, editor, writer)] = st
                say(f"  editor={editor:7s} writer={writer:5s} LOST={st['lost']:4d}/{st['n']}  writer aborted(base check)={st['aborted']} "
                    f"committed={st['committed']} conflict-sibling={st['conflict']}+late{st['conflict_late']}")
    return table

def grace_grid():
    say("== item 2b: editor holding an fd, writing D after the swap; engine re-checks displaced file after grace G ==")
    G = [0, 0.005, 0.02, 0.1, 0.5]; D = [0.001, 0.01, 0.05, 0.25, 1.0]; N = 30
    say("cell = lost/30 trials ; rows grace G, columns editor delay D after swap")
    say("G\\D      " + "".join(f"{int(d*1000):>7d}ms" for d in D))
    res = {}
    for g in G:
        row = []
        for d in D:
            lost = [0]; lk = threading.Lock(); ths = []
            def trial(k):
                root = os.path.join(SCRATCH, f"grid-{g}-{d}-{k}"); os.makedirs(root)
                path = os.path.join(root, "n.md"); open(path, "wb").write(b"base\n" * 40); bh = pk.sha(path)
                fd = os.open(path, os.O_WRONLY); marker = f"ED-{g}-{d}-{k}".encode()
                swapped = threading.Event()
                orig = pk.renamex
                def ed():
                    swapped.wait(); time.sleep(d)
                    os.ftruncate(fd, 0); os.write(fd, marker * 10); os.close(fd)
                t = threading.Thread(target=ed); t.start()
                tmp = os.path.join(root, ".t"); pk.write_tmp(tmp, b"new\n" * 40)
                pk.renamex(tmp, path, pk.RENAME_SWAP); swapped.set()
                # inline copy of swap_replace tail so we can time from the exchange
                if pk.sha(tmp) != bh: os.rename(tmp, path + ".c1")
                else:
                    if g: time.sleep(g)
                    if pk.sha(tmp) != bh: os.rename(tmp, path + ".c2")
                    else: os.unlink(tmp)
                t.join()
                found = any(marker in open(os.path.join(root, f), "rb").read() for f in os.listdir(root))
                with lk: lost[0] += (not found)
            ths = [threading.Thread(target=trial, args=(k,)) for k in range(N)]
            for t in ths: t.start()
            for t in ths: t.join()
            row.append(lost[0]); res[(g, d)] = lost[0]
            for k in range(N): shutil.rmtree(os.path.join(SCRATCH, f"grid-{g}-{d}-{k}"), ignore_errors=True)
        say(f"{int(g*1000):>4d}ms  " + "".join(f"{x:>9d}" for x in row))
    return res

# ---------------------------------------------------------------- item 3: create-if-absent
def create_suite():
    say("== item 3: create-if-absent, two concurrent processes, 400 names ==")
    ok = True; N = 400
    for mode in ("naive", "excl", "link"):
        d = os.path.join(SCRATCH, f"create-{mode}"); os.makedirs(d)
        start = time.time() + 0.5
        ps = [subprocess.Popen([sys.executable, os.path.join(HERE, "create_worker.py"), who, mode, d, str(N), str(start)],
                               stdout=subprocess.PIPE, text=True) for who in ("A", "B")]
        wins = [set(int(x) for x in p.communicate()[0].strip().split(",") if x) for p in ps]
        both = wins[0] & wins[1]; neither = set(range(N)) - wins[0] - wins[1]
        intact = 0
        for i in range(N):
            c = open(os.path.join(d, f"n{i}.md"), "rb").read()
            intact += c in (b"A" * 100, b"B" * 100)
        say(f"  {mode:5s}: A won {len(wins[0])}, B won {len(wins[1])}, BOTH believed they created (clobber) = {len(both)}, nobody = {len(neither)}, files with intact single-writer content = {intact}/{N}")
        if mode != "naive": ok &= (not both and not neither and intact == N)
    # partial visibility
    say("  reader-visibility of in-progress create (200 files x 8MB, reader stat-polling the current name):")
    for mode in ("excl", "link"):
        d = os.path.join(SCRATCH, f"vis-{mode}"); os.makedirs(d); data = b"z" * (8 * 1024 * 1024)
        bad = [0]; done = threading.Event(); cur = [0]; names = [os.path.join(d, f"v{i}.md") for i in range(200)]
        def reader():
            while not done.is_set():
                try: n = os.stat(names[cur[0]]).st_size
                except FileNotFoundError: continue
                if n != len(data): bad[0] += 1
        t = threading.Thread(target=reader); t.start()
        for i, p in enumerate(names):
            cur[0] = i
            if mode == "excl": pk.create_excl(p, data)
            else: pk.create_link(p, data, os.path.join(d, f".t{i}"))
        done.set(); t.join()
        say(f"    {mode}: observations of an empty/partial file = {bad[0]}")
    return ok

# ---------------------------------------------------------------- item 4: flock
def lock_suite():
    say("== item 4: one writer lock (flock) across processes ==")
    ok = True
    for mode in ("nolock", "lock"):
        d = os.path.join(SCRATCH, f"lock-{mode}"); os.makedirs(d)
        counter = os.path.join(d, "counter"); open(counter, "w").write("0")
        n = 150 if QUICK else 300
        ps = [subprocess.Popen([sys.executable, os.path.join(HERE, "lock_worker.py"), mode, os.path.join(d, "writer.lock"),
                                counter, os.path.join(d, "inside"), str(n)], stdout=subprocess.PIPE, text=True) for _ in range(2)]
        viol = sum(int(p.communicate()[0]) for p in ps); final = int(open(counter).read())
        say(f"  {mode:6s}: expected counter {2*n}, got {final}, critical-section overlaps detected = {viol}")
        if mode == "lock": ok &= (final == 2 * n and viol == 0)
    lp = os.path.join(SCRATCH, "kill.lock")
    h = subprocess.Popen([sys.executable, os.path.join(HERE, "lock_holder.py"), lp], stdout=subprocess.PIPE, text=True)
    assert h.stdout.readline().strip() == "locked"
    me = pk.WriterLock(lp); blocked = not me.acquire(timeout=0.2)
    h.send_signal(signal.SIGKILL); h.wait()
    t = time.monotonic(); got = me.acquire(timeout=2); dt = time.monotonic() - t; me.release()
    say(f"  while holder alive: second process blocked = {blocked}; after kill -9: acquired = {got} ({dt*1000:.1f} ms)")
    ok &= blocked and got
    return ok

# ---------------------------------------------------------------- item 5: D13
def d13_suite():
    say("== item 5: change detection ==")
    d = os.path.join(SCRATCH, "d13"); os.makedirs(d); ok = True
    n = 1000; missed_sm = caught_ctime = caught_ns = caught_sig = 0; flt_equal = 0
    for i in range(n):
        p = os.path.join(d, "f.md"); open(p, "wb").write(b"A" * 64)
        a = os.stat(p)
        fd = os.open(p, os.O_WRONLY); os.write(fd, b"B" * 64); os.close(fd)      # same size, in place
        os.utime(p, ns=(a.st_atime_ns, a.st_mtime_ns))                          # restore timestamps
        b = os.stat(p)
        missed_sm += (a.st_size, a.st_mtime_ns) == (b.st_size, b.st_mtime_ns)
        caught_ctime += a.st_ctime != b.st_ctime
        caught_ns += a.st_ctime_ns != b.st_ctime_ns
        caught_sig += pk.change_sig(a) != pk.change_sig(b)
        os.unlink(p)
    say(f"  {n} same-size in-place edits with mtime restored via os.utime(ns=):")
    say(f"    size+mtime_ns check MISSED {missed_sm}/{n};  st_ctime (float) caught {caught_ctime}/{n};  st_ctime_ns caught {caught_ns}/{n};  change_sig caught {caught_sig}/{n}")
    ok &= (missed_sm == n and caught_ns == n)
    # same via temp+rename (inode changes) and via touch -r
    p = os.path.join(d, "g.md"); open(p, "wb").write(b"A" * 64); a = os.stat(p)
    open(p + ".t", "wb").write(b"B" * 64); os.rename(p + ".t", p); os.utime(p, ns=(a.st_atime_ns, a.st_mtime_ns)); b = os.stat(p)
    say(f"  temp+rename edit with mtime restored: size+mtime same={ (a.st_size,a.st_mtime_ns)==(b.st_size,b.st_mtime_ns)}, ino changed={a.st_ino!=b.st_ino}, ctime_ns changed={a.st_ctime_ns!=b.st_ctime_ns}")
    # false positives
    open(p, "wb").write(b"A" * 64); a = os.stat(p)
    open(p, "rb").read(); r = os.stat(p)
    os.chmod(p, 0o600); c = os.stat(p)
    subprocess.run(["xattr", "-w", "com.example.t", "1", p], check=True); x = os.stat(p)
    say(f"  ctime false positives: read changes ctime={a.st_ctime_ns!=r.st_ctime_ns}; chmod changes ctime={r.st_ctime_ns!=c.st_ctime_ns}; xattr write changes ctime={c.st_ctime_ns!=x.st_ctime_ns}; (mtime unchanged by chmod/xattr: {a.st_mtime_ns==x.st_mtime_ns})")
    say(f"  st_ctime_ns resolution sample: {os.stat(p).st_ctime_ns}")
    # availability
    say("  availability() unit tests:")
    root = os.path.join(d, "vault"); os.makedirs(os.path.join(root, "sub"))
    open(os.path.join(root, "sub", "here.md"), "w").write("x")
    open(os.path.join(root, "sub", ".stubbed.md.icloud"), "w").write("stub")
    class FakeSt:
        def __init__(s, real, flags): s._r = real; s.st_flags = flags; s.st_dev = real.st_dev
        def __getattr__(s, k): return getattr(s._r, k)
    here = os.path.join(root, "sub", "here.md")
    def fake_dataless(path): return FakeSt(os.lstat(path), pk.SF_DATALESS)
    def fake_eio(path): raise OSError(errno.EIO, "io")
    cases = [
        ("present file", pk.availability(here), pk.PRESENT),
        ("missing file", pk.availability(os.path.join(root, "sub", "gone.md")), pk.MISSING),
        ("iCloud stub replaces file (.stubbed.md.icloud exists)", pk.availability(os.path.join(root, "sub", "stubbed.md")), pk.UNAVAILABLE),
        ("path is itself a stub name", pk.availability(os.path.join(root, "sub", ".stubbed.md.icloud")), pk.UNAVAILABLE),
        ("dataless flag 0x40000000 (injected lstat)", pk.availability(here, _lstat=fake_dataless), pk.UNAVAILABLE),
        ("EIO is not proof of absence", pk.availability(here, _lstat=fake_eio), pk.UNAVAILABLE),
        ("vault root gone (unmounted)", pk.availability(os.path.join(root, "sub", "here.md"), root=os.path.join(d, "nomount")), pk.UNAVAILABLE),
        ("root dev changed", pk.availability(here, root=root, expected_dev=os.lstat(root).st_dev + 1), pk.UNAVAILABLE),
        ("dir stub (.sub2.icloud) ancestor of missing file", None, pk.UNAVAILABLE),
    ]
    open(os.path.join(root, ".sub2.icloud"), "w").write("s")
    cases[-1] = (cases[-1][0], pk.availability(os.path.join(root, "sub2", "x.md"), root=root), pk.UNAVAILABLE)
    for name, got, want in cases:
        say(f"    {'PASS' if got==want else 'FAIL'}  {name}: {got}"); ok &= got == want
    flags_here = os.lstat(here).st_flags
    say(f"  real st_flags of a normal file = {flags_here:#x}; SF_DATALESS = {pk.SF_DATALESS:#x} (set by the OS on iCloud/File Provider placeholders; reading such a file triggers a download, so check flags BEFORE open/hash)")
    return ok

# ---------------------------------------------------------------- item 6: file system probes
def fs_probes():
    say("== item 6 (verified part): capability probe on local disk images ==")
    rows = []
    for label, fs, size in (("APFS", "APFS", "30m"), ("HFS+", "HFS+", "10m"), ("FAT32", "MS-DOS FAT32", "64m"), ("exFAT", "ExFAT", "10m")):
        dmg = os.path.join(SCRATCH, f"{label}.dmg"); mnt = os.path.join(SCRATCH, f"mnt-{label}"); os.makedirs(mnt, exist_ok=True)
        try:
            subprocess.run(["hdiutil", "create", "-size", size, "-fs", fs, "-volname", "PKT", "-o", dmg], check=True, capture_output=True, timeout=60)
            subprocess.run(["hdiutil", "attach", "-nobrowse", "-mountpoint", mnt, dmg + ("" if dmg.endswith(".dmg") else ".dmg")], check=True, capture_output=True, timeout=60)
        except Exception as e:
            say(f"  {label}: could not create/mount image ({type(e).__name__}: {str(getattr(e,'stderr',e))[:80]}) -> UNVERIFIED"); continue
        try:
            sw = pk.swap_supported(mnt)
            p = os.path.join(mnt, "a"); open(p, "wb").write(b"A" * 8)
            try: os.link(p, os.path.join(mnt, "b")); lk = "yes"
            except OSError as e: lk = f"no:{errno.errorcode.get(e.errno)}"
            a = os.stat(p); time.sleep(2.1); fd = os.open(p, os.O_WRONLY); os.write(fd, b"B" * 8); os.close(fd)
            os.utime(p, ns=(a.st_atime_ns, a.st_mtime_ns)); b = os.stat(p)
            fl = "ok"
            try:
                f1 = os.open(os.path.join(mnt, "lk"), os.O_CREAT | os.O_RDWR); f2 = os.open(os.path.join(mnt, "lk"), os.O_RDWR)
                import fcntl; fcntl.flock(f1, fcntl.LOCK_EX | fcntl.LOCK_NB)
                try: fcntl.flock(f2, fcntl.LOCK_EX | fcntl.LOCK_NB); fl = "NOT exclusive"
                except BlockingIOError: fl = "exclusive"
            except OSError as e: fl = f"no:{errno.errorcode.get(e.errno)}"
            say(f"  {label:6s}: RENAME_SWAP={sw}; link()={lk}; flock={fl}; same-size+utime edit: mtime restored={a.st_mtime_ns==b.st_mtime_ns} ctime_ns changed={a.st_ctime_ns!=b.st_ctime_ns} (ctime_ns granularity sample {b.st_ctime_ns})")
        finally:
            subprocess.run(["hdiutil", "detach", "-force", mnt], capture_output=True)
            for f in (dmg, dmg + ".dmg"):
                try: os.unlink(f)
                except OSError: pass

def main():
    shutil.rmtree(SCRATCH, ignore_errors=True); os.makedirs(SCRATCH)
    results = {}
    t0 = time.time()
    try:
        say(f"python {sys.version.split()[0]}  {os.uname().sysname} {os.uname().release}  quick={QUICK}")
        say(f"swap supported in scratch dir: {pk.swap_supported(SCRATCH)}")
        race_suite(); grace_grid()
        results["create"] = create_suite(); results["lock"] = lock_suite(); results["d13"] = d13_suite()
        fs_probes()
    finally:
        subprocess.run(["bash", "-c", f"mount | grep -q '{SCRATCH}' && for m in $(mount | grep '{SCRATCH}' | awk '{{print $3}}'); do hdiutil detach -force $m; done"], capture_output=True)
        shutil.rmtree(SCRATCH, ignore_errors=True)
    say(f"== pass/fail: {results}   elapsed {time.time()-t0:.0f}s ==")
    open(os.path.join(HERE, "raw_output.txt"), "w").write("\n".join(OUT) + "\n")
main()
