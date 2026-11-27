"""R4 tests: python3 -B test_phone4.py"""
import json
import random
import unittest

import phone4 as P

NOTES = []


def note(s):
    NOTES.append(s)
    print("  " + s)


def script(P_, L):
    """The phone (no flush) and a laptop (flush). Returns the dots of saves that returned."""
    done = []
    steps = [
        lambda: done.append(P_.save("r1", "a")[0]),
        lambda: P_.sync(),
        lambda: L.sync(),
        lambda: done.append(L.save("r2", "b")[0]),
        lambda: L.sync(),
        lambda: P_.sync(),
        lambda: P_.checkpoint(),
        lambda: done.append(P_.save("r1", "c")[0]),
        lambda: done.append(P_.save("r3", "d")[0]),
        lambda: P_.sync(),
        lambda: L.sync(),
        lambda: P_.snapshot(),
        lambda: L.sync(),
        lambda: P_.sync(),
        lambda: P_.compact(),
        lambda: done.append(P_.save("r2", "e")[0]),
        lambda: P_.checkpoint(),
        lambda: P_.sync(),
        lambda: done.append(P_.save("r4", "f")[0]),
    ]
    return steps, done


def run_with_kill(k, k2=None, power=False):
    fs = P.FS()
    L = P.Device(fs, "laptop", flush=True).bootstrap()
    proc = P.Proc(fs, "phone", kill_at=k, power=power, rng=random.Random(k))
    ph = P.Device(fs, "phone", flush=False, proc=proc)
    steps, done = script(ph, L)
    killed = False
    try:
        ph.bootstrap()
        for s in steps:
            s()
    except P.Killed:
        killed = True
    restarts = 0
    while True:
        restarts += 1
        proc2 = P.Proc(fs, "phone", kill_at=k2 if restarts == 1 else None, power=power, rng=random.Random(k))
        ph = P.Device(fs, "phone", flush=False, proc=proc2)
        try:
            ph.bootstrap()
            proc2.kill_at = None
            break
        except P.Killed:
            continue
    for _ in range(2):
        ph.sync()
        L.sync()
    return fs, ph, L, done, killed


class R4Phone(unittest.TestCase):
    def test_1_kill_at_every_write_point(self):
        fs = P.FS()
        L = P.Device(fs, "laptop", flush=True).bootstrap()
        proc = P.Proc(fs, "phone")
        ph = P.Device(fs, "phone", flush=False, proc=proc)
        steps, _ = script(ph, L)
        ph.bootstrap()
        for s in steps:
            s()
        n = proc.steps
        lost = diverged = torn_used = 0
        for k in range(1, n + 1):
            fs, ph, L, done, killed = run_with_kill(k)
            self.assertTrue(killed)
            for d in done:
                if d not in ph.store.ops or d not in L.store.ops:
                    lost += 1
            if ph.rows() != L.rows() or set(ph.store.ops) != set(L.store.ops):
                diverged += 1
            if any(p.endswith(".part") for p in fs.files if p.startswith("local/phone/")):
                torn_used += 1
        note(f"1 process kill at every phone write point: {n} points, acknowledged saves lost {lost}, "
             f"diverged {diverged}, leftover partial files after restart {torn_used}")
        self.assertEqual((lost, diverged), (0, 0))
        double = 0
        bad = 0
        rng = random.Random(7)
        for i in range(600):
            k = rng.randint(1, n)
            k2 = rng.randint(1, 12)
            fs, ph, L, done, killed = run_with_kill(k, k2)
            double += 1
            if any(d not in ph.store.ops or d not in L.store.ops for d in done) or ph.rows() != L.rows():
                bad += 1
        note(f"1 double kills (second kill during restart): {double} runs, saves lost or diverged in {bad}")
        self.assertEqual(bad, 0)

    def test_2_power_loss_written_is_not_durable(self):
        fs = P.FS()
        L = P.Device(fs, "laptop", flush=True).bootstrap()
        proc = P.Proc(fs, "phone")
        ph = P.Device(fs, "phone", flush=False, proc=proc)
        steps, _ = script(ph, L)
        ph.bootstrap()
        for s in steps:
            s()
        n = proc.steps
        lost_noflush = runs_lost = 0
        for k in range(1, n + 1):
            fs, ph, L, done, killed = run_with_kill(k, power=True)
            miss = [d for d in done if d not in ph.store.ops]
            lost_noflush += len(miss)
            runs_lost += bool(miss)
        note(f"2 power loss on a phone without flush: {runs_lost}/{n} kill points lose an already 'written' save "
             f"from the phone's own image ({lost_noflush} saves): 'written' is the honest promise, not 'durable'")
        reuse = breaks = everywhere = 0
        for k in range(1, n + 1):
            fs, ph, L, done, killed = run_with_kill(k, power=True)
            for j in range(3):
                ph.save("r9", f"after-{j}")
            for _ in range(2):
                ph.sync()
                L.sync()
            reuse += L.store.reused + ph.store.reused
            breaks += any(L.applied.get(m, [0])[0] < ph.applied.get(m, [0])[0] for m in ph.applied)
            everywhere += sum(1 for d in done if d not in ph.store.ops and d not in L.store.ops)
        note(f"2 after power loss the phone keeps saving (rejoins as a new member when its own log regressed): "
             f"dot reuse {reuse}, laptop stuck on the phone's chain in {breaks}/{n}, 'written' saves lost on every "
             f"device {everywhere}")
        self.assertEqual((reuse, breaks), (0, 0))
        P.Device.amend_new_member_after_loss = False
        reuse = breaks = 0
        for k in range(1, n + 1):
            fs, ph, L, done, killed = run_with_kill(k, power=True)
            for j in range(3):
                ph.save("r9", f"after-{j}")
            for _ in range(2):
                ph.sync()
                L.sync()
            reuse += L.store.reused + ph.store.reused
            breaks += any(L.applied.get(m, [0])[0] < ph.applied.get(m, [0])[0] for m in ph.applied)
        P.Device.amend_new_member_after_loss = True
        note(f"2 R4 as written (same member continues after power loss): dot reuse {reuse}, laptop stuck on the "
             f"phone's chain in {breaks}/{n}")
        self.assertGreater(runs_lost, 0)
        # the same with a flush (a host that has one): nothing written is lost
        lost_flush = 0
        for k in range(1, n + 5):
            fs = P.FS()
            L = P.Device(fs, "laptop", flush=True).bootstrap()
            proc = P.Proc(fs, "phone", kill_at=k, power=True, rng=random.Random(k))
            ph = P.Device(fs, "phone", flush=True, proc=proc)
            steps, done = script(ph, L)
            try:
                ph.bootstrap()
                for s in steps:
                    s()
            except P.Killed:
                pass
            ph = P.Device(fs, "phone", flush=True).bootstrap()
            lost_flush += sum(1 for d in done if d not in ph.store.ops)
        note(f"2 power loss with flush: {lost_flush} durable saves lost")
        self.assertEqual(lost_flush, 0)

    def test_3_older_image_after_peer_ack(self):
        """1e under R4: the phone restarts offline from an older image after a peer acknowledged."""
        missing_runs = missing = 0
        for i in range(200):
            rng = random.Random(i)
            fs = P.FS()
            L = P.Device(fs, "laptop", flush=True).bootstrap()
            ph = P.Device(fs, "phone", flush=False).bootstrap()
            for k in range(12):
                who = rng.choice([L, ph])
                who.save(f"r{rng.randrange(6)}", f"{who.device}-{k}")
                if rng.random() < 0.5:
                    ph.sync()
                if rng.random() < 0.5:
                    L.sync()
                if k == 4:
                    ph.sync()
                    ph.checkpoint()                        # the older image
            ph.sync()
            L.sync()                                       # the laptop acknowledges everything
            if rng.random() < 0.5:
                L.snapshot()
                L.sync()
                ph.sync()
                L.compact()
            expect = set(L.store.ops) | set(ph.store.ops)
            fs.offline["phone"] = fs.clock                 # offline from here on
            fresh = P.Device(fs, "phone", flush=False).bootstrap()
            miss = expect - set(fresh.store.ops)
            if miss:
                missing_runs += 1
                missing += len(miss)
        note(f"3 (1e rerun) restart from an older image after a peer ack, offline: {missing_runs}/200 runs miss "
             f"ops ({missing} ops): loaded image = image + every retained op outside its coverage")
        self.assertEqual(missing_runs, 0)

    def test_4_chunks_and_states(self):
        fs = P.FS()
        L = P.Device(fs, "laptop", flush=True).bootstrap()
        ph = P.Device(fs, "phone", flush=False).bootstrap()
        d = None
        for k in range(30):
            d, st = ph.save(f"r{k % 7}", "x" * 40 + str(k))
        self.assertEqual(st, "written")
        s0 = ph.save_state(d)
        L.sync()
        s1 = ph.save_state(d)
        ph.snapshot()
        L.sync()
        s2 = ph.save_state(d)
        ph.checkpoint()
        big = max(len(v[0]) for p, v in fs.files.items() if "/c" in p)
        nchunks = sum(1 for p in fs.files if p.startswith("local/phone/img/") and "/c" in p)
        note(f"4 save states on a phone without flush: after save {s0}; after a peer ack {s1}; after an "
             f"acknowledged snapshot {s2}. Image in {nchunks} chunks, largest {big} <= {P.CHUNK} bytes")
        self.assertEqual(s0, ["written", "written-not-flushed"])
        self.assertIn("received", s1)
        self.assertIn("covered", s2)
        self.assertLessEqual(big, P.CHUNK)
        d2, st2 = L.save("r1", "y")
        self.assertEqual(st2, "durable")

    def test_5_retire_and_rejoin(self):
        cand = lost = 0
        for i in range(200):
            rng = random.Random(100 + i)
            fs = P.FS()
            L = P.Device(fs, "laptop", flush=True).bootstrap()
            ph = P.Device(fs, "phone", flush=False).bootstrap()
            ph.save("r1", "base")
            ph.sync()
            L.sync()
            fs.offline["phone"] = fs.clock
            fs.offline["laptop"] = fs.clock                # the two cannot see each other's new files
            mine = [ph.save(f"r{rng.randrange(3)}", f"phone-off-{k}")[0] for k in range(rng.randint(1, 4))]
            L.save("r1", "laptop-edit")
            L.sync()
            old = ph.member
            L.publish([L.op("@m", "retire", {}, {}, member=old, upto=L.store.maxn.get(old, 0))])
            L.snapshot()
            L.sync()
            L.compact()
            del fs.offline["phone"]
            del fs.offline["laptop"]
            ph = P.Device(fs, "phone", flush=False).bootstrap()   # comes back: a new member
            for _ in range(2):
                ph.sync()
                L.sync()
            self.assertNotEqual(ph.member, old)
            self.assertEqual(ph.rows(), L.rows())
            for d in mine:
                o = L.store.ops.get(d)
                if o is None:
                    lost += 1
                elif L.store.interp(o) is not o:
                    cand += 1
            self.assertIn(old, L.store.retired)
            self.assertNotIn(old, L.active())
        note(f"5 retire while offline, then rejoin: 200 runs; offline saves lost {lost}; read as candidates "
             f"{cand} (ctx dropped, kept as siblings); the device always comes back as a new member; rows converge")
        self.assertEqual(lost, 0)

    def test_6_causal_not_lww(self):
        fs = P.FS()
        L = P.Device(fs, "laptop", flush=True).bootstrap()
        ph = P.Device(fs, "phone", flush=False).bootstrap()
        ph.save("r", "v1")
        ph.sync()
        L.sync()
        L.save("r", "laptop")
        ph.save("r", "phone")                               # concurrent: neither saw the other
        ph.sync()
        L.sync()
        v = ph.store.view("r")
        conc = len(v.live["row"])
        ph.save("r", "merged")                             # sequential: saw both
        ph.sync()
        L.sync()
        seq = len(L.store.view("r").live["row"])
        note(f"6 causal context on the phone: concurrent saves keep {conc} values (sibling); a later save that "
             f"saw both leaves {seq}")
        self.assertEqual((conc, seq), (2, 1))

    def test_7_alias_release_gated(self):
        early = gated = released = 0
        for i in range(300):
            rng = random.Random(500 + i)
            fs = P.FS()
            devs = [P.Device(fs, n, flush=True).bootstrap() for n in ("laptop", "desk", "phone")]
            for d in devs:
                d.sync()
            for d in devs:
                d.sync()
            a = devs[0]
            a.save("r", "x")
            mv = a.rename_with_alias("r", "old-name")
            off = rng.choice(devs[1:])
            if rng.random() < 0.5:
                fs.offline[off.device] = fs.clock
            links = {d.device: (rng.random() < 0.3) for d in devs}
            for step in range(rng.randint(1, 6)):
                d = rng.choice(devs)
                if fs.offline.get(d.device) is not None and d is not a:
                    continue
                d.sync(links_to=["old-name"] if links[d.device] else [])
                if rng.random() < 0.3:
                    links[d.device] = False
                if a.alias_releasable(mv, "old-name"):
                    # check against ground truth: every active member has the move and no link
                    for o in devs[1:]:
                        if o.member in a.active():
                            if mv not in o.store.ops or links[o.device] and o is not a:
                                early += 1
                    released += 1
                    break
            else:
                gated += 1
            if off.device in fs.offline and rng.random() < 0.5:
                a.publish([a.op("@m", "retire", {}, {}, member=off.member, upto=a.store.maxn.get(off.member, 0))])
                for d in devs:
                    if d is not off:
                        d.sync()
                for d in devs:
                    if d is not off:
                        d.sync()
        note(f"7 alias release: 300 histories, released {released}, still gated {gated}, released before every "
             f"active member acknowledged the rename and dropped its links: {early}")
        self.assertEqual(early, 0)


if __name__ == "__main__":
    unittest.main(verbosity=1, exit=False)
