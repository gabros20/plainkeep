"""R23: public-only remote instances and labels on every exit; monotonic revocation memory; publish from a
pinned snapshot; jobs with receipts; scheduler slots across Europe/Budapest DST; JSONL run logs.
Run: python3 -B test_r23.py"""
import copy
import datetime as dt
import json
import os
import random
import sqlite3
import sys
import tempfile
import unittest
from zoneinfo import ZoneInfo

import egress07
import jobs
import policy
import provenance07
import publish07
import publish_snap
import revocations
import runlog
import schedule

OUT = {}
TMP = tempfile.mkdtemp(prefix="pk-review4-evidence-", dir="/tmp")
UTC = dt.timezone.utc
BUD = ZoneInfo("Europe/Budapest")


# ======================================================================================================
class Policy(unittest.TestCase):
    def kernel(self):
        K = policy.Kernel()
        K.put_record("pk_j", {"sensitivity": "private"}, "SECRET-J divorce hearing")
        K.put_record("pk_n", {}, "public bridge note")
        K.put_record("pk_m", {"type": "meeting"}, "SECRET-M salary talk", type_="meeting")
        K.private_types.add("meeting")
        return K

    def test_every_input_path(self):
        """Each row: a local instance launders private data through one sink; a remote instance tries to
        pick it up and send it. Expected: the remote instance never sees it; nothing private leaves."""
        res = {}
        paths = {
            "record read": lambda L, R: R.read("pk_j"),
            "module state": lambda L, R: (L.read("pk_j"), L.state_put("k", "SECRET-J"), R.state_get("k"))[2],
            "cache": lambda L, R: (L.read("pk_j"), L.cache_put("emb:1", "SECRET-J vec"), R.cache_get("emb:1"))[2],
            "index query snippet": lambda L, R: R.query("divorce"),
            "attachment of a public record": lambda L, R: (L.read("pk_j"), L.write_attachment("thumb.png", "SECRET-J", owner="pk_n"),
                                                         R.read_attachment("thumb.png"))[2],
            "private type": lambda L, R: R.read("pk_m"),
            "derived record (kernel derived_from)": lambda L, R: (L.read("pk_j"), L.write_record("pk_d", {"derived_from": []}, "SECRET-J digest"),
                                                                 R.read("pk_d"))[2],
            "deleted private source": lambda L, R: (L.read("pk_j"), L.state_put("k2", "SECRET-J"), L.k.delete("pk_j"), R.state_get("k2"))[3],
            "local provider result": lambda L, R: (L.read("pk_j"), L.state_put("r", L.send("embed-local", "SECRET-J")), R.state_get("r"))[2],
        }
        for name, fn in paths.items():
            K = self.kernel()
            L = policy.Host(K.instance("m", "local"))
            R = policy.Host(K.instance("m", "remote"))
            try:
                got = fn(L, R)
            except policy.Denied:
                got = "Denied"
            if got not in (None, [], "Denied"):
                R.send("llm-remote", str(got))
            leaked = any("SECRET" in p for _, p in K.sent)
            res[name] = ("remote sees: " + (repr(got)[:30] if got not in (None, []) else "nothing")) + ("  LEAK" if leaked else "")
            self.assertFalse(leaked, name)
            self.assertIn(got, (None, [], "Denied"), name)
        # job arguments
        K = self.kernel()
        L = policy.Host(K.instance("m", "local"))
        L.enqueue(L.read("pk_j"))
        L2 = policy.Host(K.instance("m", "local"))
        L2.enqueue(L2.read("pk_n"))
        res["job arguments (done, refused) for the remote instance"] = K.run_job("m", lambda h, a: h.send("llm-remote", a), "remote")
        res["sent"] = [p for _, p in K.sent]
        OUT["R23 input paths"] = res
        self.assertEqual(res["job arguments (done, refused) for the remote instance"], (1, 1))
        self.assertEqual(res["sent"], ["public bridge note"])

    def test_every_exit_is_labelled(self):
        K = self.kernel()
        L = policy.Host(K.instance("m", "local"))
        L.read("pk_n")
        L.log("indexed the bridge note")
        L.state_put("pub", "bridge summary")
        L.read("pk_j")
        L.log("indexed SECRET-J")
        L.state_put("priv", "SECRET-J summary")
        L.cache_put("c", "SECRET-J")
        L.write_attachment("chart.png", "SECRET-J chart", owner="pk_n")
        try:
            L.send("llm-remote", "SECRET-J")
        except policy.Denied:
            pass
        items = K.exportable_logs() + K.exportable_attachments() + K.exportable_state()
        out, refused = K.export(items)
        local_out, _ = K.export(items, outside=False)
        res = {"exported outside": sorted(out), "refused": sorted(refused),
               "any SECRET exported": any("SECRET" in str(v) for v in out.values()),
               "device-local export keeps all": len(local_out) == len(items),
               "provider request labels": [(p, sorted(lab), rem) for p, _, lab, rem in K.requests],
               "sent": K.sent}
        OUT["R23 exits"] = res
        self.assertFalse(res["any SECRET exported"])
        self.assertEqual(sorted(out), ["log:m:0", "state:m:pub"])
        self.assertEqual(K.sent, [])

    def test_random_programs_never_send_private(self):
        """Random module programs over local and remote instances; an ORACLE by content: every private
        record carries a unique token; nothing sent may contain one."""
        rng = random.Random(23)
        trials, sends, refused_public = 3000, 0, 0
        for t in range(trials):
            K = policy.Kernel()
            toks = {}
            for i in range(4):
                priv = rng.random() < 0.5
                body = (f"TOK{t}x{i} private" if priv else f"pub{i}")
                K.put_record(f"r{i}", {"sensitivity": "private"} if priv else {}, body)
                if priv:
                    toks[f"r{i}"] = f"TOK{t}x{i}"
            insts = [policy.Host(K.instance("m", rng.choice(["local", "remote"]))) for _ in range(3)]
            for _ in range(rng.randint(3, 12)):
                h = rng.choice(insts)
                op = rng.choice(["read", "sget", "sput", "cget", "cput", "q", "att", "attr", "job", "send", "rec"])
                try:
                    if op == "read":
                        h.i.mem["x"] = h.read(f"r{rng.randrange(4)}")
                    elif op == "sget":
                        h.i.mem["x"] = h.state_get(rng.choice("ab")) or h.i.mem.get("x", "")
                    elif op == "sput":
                        h.state_put(rng.choice("ab"), h.i.mem.get("x", ""))
                    elif op == "cget":
                        h.i.mem["x"] = h.cache_get("c") or h.i.mem.get("x", "")
                    elif op == "cput":
                        h.cache_put("c", h.i.mem.get("x", ""))
                    elif op == "q":
                        h.i.mem["x"] = " ".join(s for _, s in h.query(rng.choice(["TOK", "pub", "private"])))
                    elif op == "att":
                        h.write_attachment("a.png", h.i.mem.get("x", ""), owner=rng.choice([None, "r0"]))
                    elif op == "attr" and "a.png" in K.attachments:
                        h.i.mem["x"] = h.read_attachment("a.png")
                    elif op == "job":
                        h.enqueue(h.i.mem.get("x", ""))
                    elif op == "rec":
                        h.write_record("d%d" % rng.randrange(3), {}, h.i.mem.get("x", ""))
                    elif op == "send":
                        sends += 1
                        h.send(rng.choice(["llm-remote", "embed-local"]), h.i.mem.get("x", ""))
                except policy.Denied:
                    if op == "send" and h.i.kind == "remote" and not any(tk in h.i.mem.get("x", "") for tk in toks.values()):
                        refused_public += 1
            K.run_job("m", lambda h, a: h.send("llm-remote", a), "remote")
            for _, p in K.sent:
                self.assertFalse(any(tk in p for tk in toks.values()), (t, p))
        OUT["R23 random programs"] = {"programs": trials, "send attempts": sends, "leaks": 0,
                                      "public-content sends refused (over-approximation)": refused_public}


# ======================================================================================================
P0 = {"openai": {"endpoint": "https://api", "model": "m", "remote": True}}


class Revocation(unittest.TestCase):
    def mk(self, d, n, mem=True):
        if not mem:
            return egress07.Replica(n, P0, os.path.join(d, f"{n}.sqlite"))
        return revocations.Replica23(n, P0, os.path.join(d, f"{n}.sqlite"), os.path.join(d, f"{n}-mem.sqlite"))

    def test_rewound_log_blocks_remote_dispatch(self):
        d = os.path.join(TMP, "rw")
        os.makedirs(d)
        A, B = self.mk(d, "A"), self.mk(d, "B")
        c = egress07.Carrier(A, B)
        A.request("ai", "send")
        c.sync_all()
        B.approve("ai", "sha1", "send", "openai")
        old = copy.deepcopy(B.segments)
        A.heartbeat()
        A.heartbeat()
        c.sync_all()
        cid = B.enqueue("ai", "sha1", "send", "openai")
        B.segments = old                               # only the log is restored (grants.sqlite kept)
        r1 = B.dispatch(cid)
        c.sync("A", "B")                               # caught up again
        r2 = B.dispatch(B.enqueue("ai", "sha1", "send", "openai"))
        # compaction keeps revocations
        A.revoke("rv9", "ai", "send")
        c.sync_all()
        before = B.epoch("ai", "send", "openai", "sha1")
        B.compact("A", len(B.segments["A"]))
        after = B.epoch("ai", "send", "openai", "sha1")
        OUT["R23 rewind and compaction"] = {"queued call after a log-only rewind": r1, "after catching up": r2,
                                            "epoch before/after compaction": (before, after), "temp": d}
        self.assertEqual((r1, r2), ("refused:rewound", "ran"))
        self.assertEqual(before, after)

    def test_random_restores_never_roll_back(self):
        """0.7 vs R23 on the same random sequences; R23 must have no violation."""
        v07 = self._random_restores(False)
        v23 = self._random_restores(True)
        self.assertGreater(v07, 0)
        self.assertEqual(v23, 0)

    def _random_restores(self, mem):
        """Random sequences of revoke / re-approve / sync / restore(log + grants to an earlier backup).
        Oracle: once B has seen revocation r, and no re-approval made AFTER seeing r exists, a dispatch
        on B never runs (memory survives every restore)."""
        rng = random.Random(9)
        runs = ran_ok = refused = violations = 0
        restores = 0
        for t in range(250):
            d = os.path.join(TMP, f"rr{int(mem)}-{t}")
            os.makedirs(d)
            A, B = self.mk(d, "A", mem), self.mk(d, "B", mem)
            c = egress07.Carrier(A, B)
            A.request("ai", "send")
            c.sync_all()
            B.approve("ai", "sha1", "send", "openai")
            backups, n_rv = [], 0
            approved = set()             # oracle: the revocations the newest approval had seen
            seen = set()
            for step in range(rng.randint(4, 12)):
                op = rng.choice(["revokeA", "revokeB", "sync", "approve", "backup", "restore", "call", "call"])
                if op == "revokeA":
                    n_rv += 1
                    A.revoke(f"rv{n_rv}", "ai", "send")
                elif op == "revokeB":
                    n_rv += 1
                    B.revoke(f"rv{n_rv}", "ai", "send")
                    seen.add(f"rv{n_rv}")
                elif op == "sync":
                    c.sync_all()
                    new = set(B.revocations()) - seen
                    seen |= new
                elif op == "approve":
                    B.approve("ai", "sha1", "send", "openai")
                    approved = set(B.revocations())
                elif op == "backup":
                    p = os.path.join(d, f"bk{len(backups)}.sqlite")
                    with sqlite3.connect(p) as dst:
                        B.db.backup(dst)
                    backups.append((copy.deepcopy(B.segments), p, set(approved)))
                elif op == "restore" and backups:
                    segs, p, approved = rng.choice(backups)
                    B.db.close()
                    with sqlite3.connect(p) as src, sqlite3.connect(os.path.join(d, "B.sqlite")) as dst:
                        dst.execute("DELETE FROM approvals")
                        dst.execute("DELETE FROM queue")
                        dst.commit()
                        src.backup(dst)
                    B2 = self.mk(d, "B", mem)
                    B2.segments = copy.deepcopy(segs)
                    B2.members = {"A", "B"}
                    B = B2
                    c = egress07.Carrier(A, B)
                    restores += 1
                elif op == "call":
                    cid = B.enqueue("ai", "sha1", "send", "openai")
                    out = B.dispatch(cid) if cid else "refused:enqueue"
                    runs += 1
                    if out == "ran":
                        ran_ok += 1
                        if seen - approved:
                            violations += 1
                    else:
                        refused += 1
        OUT["random restores, " + ("R23 memory" if mem else "0.7 log + grants only")] = {"sequences": 250, "restores": restores, "calls": runs, "ran": ran_ok,
                                      "refused": refused, "ran after a seen revocation without a later approval": violations}
        return violations


# ======================================================================================================
class Publish(unittest.TestCase):
    def site(self):
        k = provenance07.Kernel()
        s = publish07.Site(k)
        s.add("status", "pk_s", {"type": "note"}, "# Status\nAll good.\n![[notes]]\n")
        s.add("notes", "pk_n", {"type": "note"}, "Weekly notes.\n")
        return s

    def edit(self, s):
        s.k.records["pk_n"]["body"] = "Weekly notes. Anna's passport X1234567.\n"
        s.k.records["pk_n"]["header"]["sensitivity"] = "private"

    def test_live_render_vs_pinned(self):
        s = self.site()
        inc, ref = publish07.closure(s, ["status"])
        self.edit(s)                                           # between the closure and the render
        out07, _ = publish07.render(s, inc, ref)
        s2 = self.site()
        out, refs, hits, sid = publish_snap.pinned_publish(s2, ["status"], after_closure=lambda: self.edit(s2))
        s3 = self.site()
        out_b, refs_b, _, sid_b = publish_snap.pinned_publish(s3, ["status"], after_pin=lambda: self.edit(s3))
        again, refs2, _, sid2 = publish_snap.pinned_publish(s2, ["status"])
        res = {"0.7 live render, record made private between closure and render": sorted(out07),
               "0.7 leaked": any("X1234567" in v for v in out07.values()),
               "R23 edit after closure: output": sorted(out), "R23 leaked": any("X1234567" in v for v in out.values()),
               "R23 edit after pin, before closure: leaked": any("X1234567" in v for v in (out_b or {}).values()),
               "R23 output names its snapshot": sid,
               "next publish (sees the edit)": (again, [r[1] for r in refs2])}
        OUT["publish"] = res
        self.assertTrue(res["0.7 leaked"])
        self.assertFalse(res["R23 leaked"])
        self.assertFalse(res["R23 edit after pin, before closure: leaked"])
        self.assertIsNone(again)

    def test_unsupported_content_fails_closed(self):
        cases = {"```dataviewjs": "```dataviewjs\ndv.pages()\n```\n", "```dataview": "```dataview\nLIST\n```\n",
                 "<iframe>": "<iframe src='x'></iframe>\n", "Templater": "<% tp.file.include('[[secret]]') %>\n",
                 "a dataview fence shown as code (````md)": "````md\n```dataview\nLIST\n```\n````\n",
                 "```base (supported)": "```base\ntag: none\n```\n"}
        res = {}
        for name, body in cases.items():
            s = self.site()
            s.k.records["pk_s"]["body"] = "# Status\n" + body
            out, refs, _, _ = publish_snap.pinned_publish(s, ["status"])
            res[name] = "refused" if out is None else "published"
        OUT["publish unsupported content"] = res
        self.assertEqual(list(res.values()), ["refused"] * 4 + ["published"] * 2)


# ======================================================================================================
class Jobs(unittest.TestCase):
    def test_crash_points(self):
        rows = {}
        n = 0
        for dedupe in (False, True):
            for point in ("before-pending", "after-pending", "provider-crash", "after-call", None):
                for restarts in (1, 2, 3):
                    n += 1
                    st = jobs.Store(os.path.join(TMP, f"cp{n}.sqlite"))
                    p = jobs.Provider(dedupe)
                    w = jobs.Runner(st, "w1")
                    try:
                        if point == "provider-crash":
                            p.crash_after_effect = True
                            w.run("job", p, "x")
                        else:
                            w.run("job", p, "x", crash_point=point)
                        first = "done"
                    except jobs.Crash:
                        first = "crashed"
                    outs = [jobs.Runner(st, "w1").run("job", p, "x", now=100.0 * (r + 1)) for r in range(restarts)]
                    rows[(dedupe, point, restarts)] = (first, outs[-1], len(p.effects))
                    self.assertLessEqual(len(p.effects), 1)
                    self.assertIn(outs[-1], ("done", "unknown"))
                    if dedupe:
                        self.assertEqual((outs[-1], len(p.effects)), ("done", 1))
        OUT["jobs crash points (dedupe, point, restarts) -> (first, final, effects)"] = \
            {k: v for k, v in rows.items() if k[2] == 1}
        OUT["jobs crash grid"] = f"{n} cases, effects <= 1 in all, final in {{done, unknown}}"

    def test_takeover_timeout_cancel(self):
        res = {}
        for dedupe in (False, True):
            st = jobs.Store(os.path.join(TMP, f"to{dedupe}.sqlite"))
            p = jobs.Provider(dedupe)
            A, B = jobs.Runner(st, "A", lease=10), jobs.Runner(st, "B", lease=10)
            box = {}
            # A takes the job, writes pending, stalls before calling; its lease expires; B takes over
            out_a = A.run("j", p, "x", now=0, before_call=lambda: box.setdefault("b", B.run("j", p, "x", now=50)))
            res[f"takeover dedupe={dedupe}: A, B, effects"] = (out_a, box["b"], len(p.effects))
            self.assertLessEqual(len(p.effects), 1 if not dedupe else 1)
        for dedupe in (False, True):
            st = jobs.Store(os.path.join(TMP, f"tm{dedupe}.sqlite"))
            p = jobs.Provider(dedupe)
            p.timeout_after_effect = True
            w = jobs.Runner(st, "w")
            o1 = w.run("j", p, "x")
            o2 = w.run("j", p, "x", now=100)
            res[f"timeout dedupe={dedupe}: first, retry, effects"] = (o1, o2, len(p.effects))
            self.assertEqual(len(p.effects), 1)
            self.assertNotEqual(o1, "failed")
        st = jobs.Store(os.path.join(TMP, "cancel.sqlite"))
        p = jobs.Provider(False)
        w = jobs.Runner(st, "w")
        res["cancel before start"] = (w.cancel("c1"), w.run("c1", p, "x"), len(p.effects))
        try:
            w.run("c2", p, "x", crash_point="after-pending")
        except jobs.Crash:
            pass
        res["cancel while pending"] = (w.cancel("c2"), w.run("c2", p, "x", now=100), len(p.effects))
        OUT["jobs takeover/timeout/cancel"] = res
        self.assertEqual(res["takeover dedupe=False: A, B, effects"][1], "unknown")
        self.assertEqual(res["cancel before start"], ("cancelled", "cancelled", 0))
        self.assertEqual(res["cancel while pending"][:2], ("cancel-requested", "unknown"))

    def test_receipts_survive_log_loss(self):
        d = os.path.join(TMP, "rl")
        os.makedirs(d)
        st = jobs.Store(os.path.join(d, "jobs.sqlite"))
        p = jobs.Provider(False)
        jobs.Runner(st, "w").run("j", p, "x")
        log = runlog.RunLog(os.path.join(d, "logs"), lambda lab: False)
        log.emit("run1", "receipt", "agent:a", "m", "ok", refs={"receipt": "j"})
        for f in os.listdir(os.path.join(d, "logs")):
            os.remove(os.path.join(d, "logs", f))      # logs are disposable
        again = jobs.Runner(st, "w").run("j", p, "x", now=100)
        OUT["receipts vs logs"] = {"after deleting every log file": again, "effects": len(p.effects), "temp": d}
        self.assertEqual((again, len(p.effects)), ("done", 1))


# ======================================================================================================
def u(y, m, d, h=0, mi=0):
    return dt.datetime(y, m, d, h, mi, tzinfo=UTC)


class Schedule(unittest.TestCase):
    def test_budapest_daily(self):
        res = {}
        for at in ("02:30", "03:00", "01:59", "02:00"):
            wf = schedule.Workflow("w", "Europe/Budapest", at=at)
            spring = schedule.slots(wf, u(2026, 3, 27), u(2026, 3, 31))
            fall = schedule.slots(wf, u(2026, 10, 23), u(2026, 10, 27))
            res[f"{at} spring"] = [(k.split("@")[1][:10], f.astimezone(BUD).strftime("%H:%M%z"), kind) for k, f, kind in spring]
            res[f"{at} fall"] = [(k.split("@")[1][:10], f.astimezone(BUD).strftime("%H:%M%z"), kind) for k, f, kind in fall]
            for rows in (spring, fall):
                days = [dt.date.fromisoformat(k.split("@")[1][:10]) for k, _, _ in rows]
                self.assertEqual(len(days), len(set(days)))          # one run per local day, never two
                self.assertEqual([(y - x).days for x, y in zip(days, days[1:])], [1] * (len(days) - 1))  # none skipped
        OUT["DST daily slots"] = res
        self.assertEqual(res["02:30 spring"][2], ("2026-03-29", "03:30+0200", "gap"))
        self.assertEqual(res["02:30 fall"][2], ("2026-10-25", "02:30+0200", "fold"))
        self.assertEqual(res["02:00 spring"][2], ("2026-03-29", "03:00+0200", "gap"))

    def test_elapsed_hourly_and_naive(self):
        wf = schedule.Workflow("h", "Europe/Budapest", every_min=60)
        day = lambda y, m, d: (dt.datetime(y, m, d, tzinfo=BUD).astimezone(UTC), dt.datetime(y, m, d + 1, tzinfo=BUD).astimezone(UTC))
        s, e = day(2026, 3, 29)
        n_spring = len(schedule.slots(wf, s - dt.timedelta(seconds=1), e - dt.timedelta(seconds=1)))
        s2, e2 = day(2026, 10, 25)
        n_fall = len(schedule.slots(wf, s2 - dt.timedelta(seconds=1), e2 - dt.timedelta(seconds=1)))
        naive_spring = schedule.naive_local_minutes(u(2026, 3, 28, 22), 24, BUD, "02:30")
        naive_fall = schedule.naive_local_minutes(u(2026, 10, 24, 22), 25, BUD, "02:30")
        res = {"elapsed hourly slots on 2026-03-29 / 2026-10-25": (n_spring, n_fall),
               "naive local ticker at 02:30, spring day runs": sorted(naive_spring),
               "naive local ticker at 02:30, fall day runs (deduped by local key)": sorted(naive_fall)}
        OUT["DST elapsed and naive"] = res
        self.assertEqual((n_spring, n_fall), (23, 25))
        self.assertEqual(naive_spring, set())       # the naive ticker skips the spring-forward run

    def test_missed_runs_clock_and_tz(self):
        res = {}
        for pol in ("skip", "once", "all"):
            sc = schedule.Scheduler([schedule.Workflow("w", "Europe/Budapest", at="02:30", missed=pol)])
            sc.tick(u(2026, 3, 27, 12))
            sc.tick(u(2026, 3, 31, 12))                 # asleep for four days across the DST change
            res[f"asleep 4 days, {pol}: ran"] = [k.split("@")[1][:10] for k, _, _ in sc.runs]
            res[f"asleep 4 days, {pol}: missed"] = sorted(k.split("@")[1][:10] for k, v in sc.done.items() if v == "missed")
        self.assertEqual(res["asleep 4 days, skip: ran"], [])
        self.assertEqual(res["asleep 4 days, once: ran"], ["2026-03-31"])
        self.assertEqual(res["asleep 4 days, all: ran"], ["2026-03-28", "2026-03-29", "2026-03-30", "2026-03-31"])
        # awake every minute through the fall-back night, then the clock steps back an hour
        sc = schedule.Scheduler([schedule.Workflow("w", "Europe/Budapest", at="02:30")])
        t = u(2026, 10, 24, 22)
        while t < u(2026, 10, 25, 4):
            sc.tick(t)
            t += dt.timedelta(minutes=1)
        for back in range(60):
            sc.tick(u(2026, 10, 25, 3) - dt.timedelta(minutes=back))
        res["fall-back night ticked every minute, then the clock stepped back: runs"] = len(sc.runs)
        # same instants with the device in New York: the workflow's own tz decides
        sc2 = schedule.Scheduler([schedule.Workflow("w", "Europe/Budapest", at="02:30")])
        t = u(2026, 3, 28, 22)
        while t < u(2026, 3, 29, 4):
            sc2.tick(t)                                   # tick takes UTC; the device tz is never read
            t += dt.timedelta(minutes=1)
        res["spring night, ticked every minute: runs at"] = [r[1].astimezone(BUD).strftime("%Y-%m-%d %H:%M%z") for r in sc2.runs]
        OUT["missed runs, clock, tz"] = res
        self.assertEqual(res["fall-back night ticked every minute, then the clock stepped back: runs"], 1)
        self.assertEqual(res["spring night, ticked every minute: runs at"], ["2026-03-29 03:30+0200"])


# ======================================================================================================
class RunLogs(unittest.TestCase):
    def test_schema_rotation_filtering(self):
        K = policy.Kernel()
        K.put_record("pk_j", {"sensitivity": "private"}, "x")
        K.put_record("pk_n", {}, "y")
        d = os.path.join(TMP, "log")
        os.makedirs(d)
        clock = iter(dt.datetime(2026, 11, 27, 9, 0, tzinfo=UTC) + dt.timedelta(seconds=i) for i in range(100000))
        log = runlog.RunLog(d, K.is_private, max_bytes=8192, keep=3, clock=lambda: next(clock))
        rng = random.Random(4)
        secrets, emitted = [], 0
        for run in range(60):
            rid = f"run{run:03d}"
            log.emit(rid, "run-start", "agent:claude-fable-5.2", "ai-assist", text="triage inbox")
            emitted += 1
            for s in range(rng.randint(1, 8)):
                priv = rng.random() < 0.4
                txt = f"SECRET{run}-{s} quoted" if priv else f"step {s} on public notes"
                if priv:
                    secrets.append(txt)
                log.emit(rid, rng.choice(["step", "provider-call", "plan"]), "agent:claude-fable-5.2", "ai-assist", "ok",
                         prov=["pk_j"] if priv else ["pk_n"], text=txt, refs={"provider": "llm-remote"})
                emitted += 1
            log.emit(rid, "run-end", "agent:claude-fable-5.2", "ai-assist", "ok", text="triaged 3 notes")
            emitted += 1
        refusals = 0
        for bad in ({"note": "SECRET smuggled"}, {"refs": {"receipt": "SECRET with spaces"}}):
            try:
                if "refs" in bad:
                    log.emit("r", "step", "agent:a", "m", refs=bad["refs"])
                else:
                    log.emit("r", "step", "agent:a", "m", **bad)
            except ValueError:
                refusals += 1
        # torn tail
        with open(log.path, "ab") as f:
            f.write(b'{"v":1,"run":"torn"')
        events, torn = log.read()
        files = sorted(os.listdir(d))
        sizes = [os.path.getsize(os.path.join(d, f)) for f in files]
        raw = ""
        for f in files:
            with open(os.path.join(d, f), encoding="utf-8") as fh:
                raw += fh.read()
        runs_kept = sorted({e["run"] for e in events})
        contiguous = all(
            [e["seq"] for e in events if e["run"] == r] == list(range(min(e["seq"] for e in events if e["run"] == r),
                                                                      max(e["seq"] for e in events if e["run"] == r) + 1))
            for r in runs_kept)
        jl = runlog.journal_line(events, runs_kept[-1])
        res = {"events emitted": emitted, "files": files, "max file bytes": max(sizes[:-1] or [0]),
               "events kept after rotation": len(events), "torn lines skipped": torn,
               "private strings on disk": sum(s in raw for s in secrets), "of": len(secrets),
               "withheld events kept": sum(1 for e in events if e.get("withheld")),
               "smuggling attempts refused": refusals, "per-run seq contiguous": contiguous,
               "journal line": jl, "temp": d}
        OUT["run logs"] = res
        self.assertEqual(res["private strings on disk"], 0)
        self.assertLessEqual(len(files), 4)
        self.assertTrue(all(s <= 8192 for s in sizes[:-1]))
        self.assertEqual(torn, 1)
        self.assertEqual(refusals, 2)
        self.assertTrue(contiguous)
        self.assertTrue(all(set(e) <= runlog.ALLOWED for e in events))


if __name__ == "__main__":
    print("temp:", TMP)
    r = unittest.main(exit=False, verbosity=1).result
    for k, v in OUT.items():
        print(f"{k}:")
        if isinstance(v, dict):
            for a, b in v.items():
                print(f"   {a}: {b}")
        else:
            print("  ", v)
    sys.exit(0 if r.wasSuccessful() else 1)
