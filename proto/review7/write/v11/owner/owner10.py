"""R34: one write owner per context. A discrete-time model (1 tick = 10 ms) of an Obsidian-like editor host, the
plugin's engine, and independent engines (CLI, MCP, scheduler) writing the same note.

The editor follows what core-r9 §9 measured on Obsidian 1.14/1.15 (proto/real/obsidian-mac/):
  - a view holds a buffer; `dirty` until it is saved (autosave about 2 s after the last keystroke);
  - an external rewrite of the file is merged into a dirty buffer, three-way against the text the buffer was
    loaded from; where both sides changed the same span the result is garbled (30 of 30 measured), elsewhere
    both changes survive; a clean buffer simply reloads;
  - Vault.process reads the file on disk, not the buffer;
  - saving every open view of the file first, then one Vault.process whose precondition (the plan's token for
    the span it changes) is checked inside the callback, turns an overlap into a refusal (40 of 40) and
    applies the rest (40 of 40); save + process run in one event-loop turn, so no keystroke interleaves;
  - the editor notices an external write after a watcher delay; an autosave inside that window writes the
    buffer over the engine's change (0.9 then raises `overwritten-after-apply`, it is never silent).

Policies for an engine that is not the plugin's (`policy`):
  v09        0.9: any process takes the writer lease and writes the file (the lease cannot see a buffer)
  staged     R34 as staged: a registered owner gets the plan over its socket; registered but silent (no answer,
             or a stale heartbeat) -> a proposal; no registration -> take the lease and write
  hb         R34 with "stale heartbeat = gone": a stale heartbeat lets the engine take the lease itself
  amended    S5-S7: liveness from the OS (a refused connection = the owner is gone: remove the registration
             inside the lease, then write); alive but silent -> proposal; registration is an exclusive create
             inside the lease; a second editor host registers as a VIEW HOST, and the owner saves its views
             too before applying; requests carry an id, journaled, so a resubmission never applies twice
"""
import random

HB_EVERY, HB_STALE, ANSWER_WAIT, AUTOSAVE = 100, 300, 300, 200     # ticks of 10 ms


def merge3(base, ours, theirs):
    out, conflicts = [], 0
    for b, o, t in zip(base, ours, theirs):
        if o == b:
            out.append(t)
        elif t == b or o == t:
            out.append(o)
        else:
            out.append(f"<<GARBLE {o} | {t}>>")
            conflicts += 1
    return out, conflicts


class View:
    def __init__(self, lines):
        self.buf, self.base, self.dirty, self.last_key = list(lines), list(lines), False, -10 ** 9
        self.pending = []                                    # watcher events not yet delivered: tick


class Host:
    """An editor host with the plugin (Obsidian, or a second app such as the own Tauri app)."""

    def __init__(self, w, name, files):
        self.w, self.name = w, name
        self.state = "running"                                # running | hung | dead | exited
        self.views = {f: View(w.disk[f]) for f in files}
        self.queue, self.role, self.hb = [], None, -10 ** 9
        self.hung_until = 0

    def alive(self):
        return self.state in ("running", "hung")

    # ---- the editor
    def key(self, f, ch):
        v = self.views[f]
        v.buf[self.w.typing_line] += ch
        v.dirty, v.last_key = True, self.w.t

    def save(self, f):
        v = self.views[f]
        if v.dirty:
            self.w.write(f, list(v.buf), by=self.name)
            v.base, v.dirty = list(v.buf), False
            v.pending.clear()                                 # its own write

    def deliver(self, f):
        v = self.views[f]
        if v.dirty:
            v.buf, c = merge3(v.base, v.buf, self.w.disk[f])
            self.w.stats["garbled_merges"] += c
        else:
            v.buf = list(self.w.disk[f])
        v.base = list(self.w.disk[f])

    def tick(self):
        w = self.w
        if self.state == "hung" and w.t >= self.hung_until:
            self.state = "running"
        if self.state != "running":
            return
        for f, v in self.views.items():
            due = [x for x in v.pending if x <= w.t]
            if due:
                v.pending = [x for x in v.pending if x > w.t]
                self.deliver(f)
            if v.dirty and w.t - v.last_key >= AUTOSAVE:
                if v.pending:
                    w.stats["autosave_inside_watcher_window"] += 1
                self.save(f)
        if self.role == "owner":
            if w.t - self.hb >= HB_EVERY:
                self.hb = w.t
                if w.reg and w.reg["host"] is self:
                    w.reg["hb"] = w.t
            while self.queue:
                req, plan = self.queue.pop(0)
                if req in w.expired:
                    w.stats["expired_request_dropped"] += 1
                    continue
                if any(pid == req for pid, _ in w.proposals):
                    w.stats["applied_after_it_became_a_proposal"] += 1
                w.answer(req, self.apply(plan, req))
                if self.state != "running":
                    return

    # ---- the plugin's engine: save every open view of the file first, then Vault.process
    def apply(self, plan, req):
        w = self.w
        done = w.journal.get(plan["id"])
        if done is not None and w.amended:
            return done                                       # an idempotent resubmission
        res = "done"
        for k, step in enumerate(plan["steps"]):
            f = step[1]
            if k < w.journal_steps.get(plan["id"], 0):
                continue                                      # recovered: already applied
            hosts = [self] + ([h for h in w.hosts if h is not self and h.role == "view" and h.alive()]
                              if w.policy == "amended" else [])     # S6: view hosts save too
            for h in hosts:
                if h.state != "running":
                    w.stats["view_host_silent_refusal"] += 1
                    res = "proposal"
                    break
                if f in h.views:
                    h.save(f)
            if res != "done":
                break
            new = w.render(step)                              # the token, checked inside the callback
            if new is None:
                res = "refused"
                w.stats["refused_with_sibling_draft"] += 1
                break
            w.write(f, new, by=self.name, notify=[h for h in w.hosts if h is not self and h not in hosts])
            for h in hosts:
                if f in h.views:
                    h.views[f].buf = list(new)
                    h.views[f].base = list(new)
            w.applied.append((plan["id"], f))
            w.journal_steps[plan["id"]] = k + 1
            if w.crash_after_step is not None and plan["id"] == w.crash_plan and k + 1 == w.crash_after_step:
                if w.crash_kind == "exit":
                    for f2 in self.views:
                        self.save(f2)                         # quitting saves every view
                self.state = "dead" if w.crash_kind == "crash" else "exited"
                if w.crash_kind == "exit" and w.reg and w.reg["host"] is self:
                    w.reg = None                               # a graceful exit removes its registration
                return None
        w.journal[plan["id"]] = res
        return res


class World:
    def __init__(self, seed, policy, files=("note.md", "other.md"), lines=6):
        self.rng = random.Random(seed)
        self.policy, self.t = policy, 0
        self.amended = policy in ("amended", "atomic_only")
        self.disk = {f: [f"{f}:{i}" for i in range(lines)] for f in files}
        self.hosts, self.reg, self.lease = [], None, None
        self.answers, self.journal, self.journal_steps, self.applied = {}, {}, {}, []
        self.expired = set()
        self.proposals, self.writes = [], []
        self.crash_after_step = self.crash_plan = self.crash_kind = None
        self.typing_line = 0
        self.stats = {k: 0 for k in ("garbled_merges", "autosave_inside_watcher_window", "direct_writes",
                                     "submitted", "proposals", "stale_registration_removed",
                                     "refused_with_sibling_draft", "view_host_silent_refusal", "two_owners",
                                     "double_applied", "recovered_steps", "expired_request_dropped",
                                     "applied_after_it_became_a_proposal", "partial_plan_left")}

    def write(self, f, lines, by, notify=None):
        self.disk[f] = list(lines)
        self.writes.append((self.t, f, by))
        for h in (self.hosts if notify is None else notify):
            if h.name != by and f in h.views and h.alive():
                h.views[f].pending.append(self.t + self.rng.randint(2, 40))   # watcher delay 20-400 ms

    def render(self, step):
        """A set step checks its span token; an append (a journal line) has no token: it is not idempotent."""
        new = list(self.disk[step[1]])
        if step[0] == "set":
            _, f, line, base, text = step
            if new[line] != base:
                return None
            new[line] = text
        else:
            new.append(step[2])
        return new

    def answer(self, req, res):
        if res is not None:
            self.answers[req] = res

    # ---- registration of an editor host (plugin onload)
    def register(self, h, atomic):
        if atomic:                                            # exclusive create inside the lease
            if self.reg and self.reg["host"].alive():
                h.role = "view"
                return False
            self.reg = {"host": h, "hb": self.t}
            h.role, h.hb = "owner", self.t
            return True
        seen = self.reg                                       # read, then write: two hosts can both pass
        if seen is None or not seen["host"].alive():
            h.role, h.hb = "owner", self.t
            return True
        h.role = "view"
        return False

    def publish_reg(self, h):
        self.reg = {"host": h, "hb": self.t}

    # ---- an engine that is not the plugin's: CLI, MCP, scheduler
    def submit(self, plan, retry_of=None):
        """Returns 'done' | 'refused' | 'proposal' | 'pending' (an answer will come)."""
        p = self.policy
        if p == "v09_plugin":                                 # 0.9's only covered route: the plugin's own plan
            return self.hosts[0].apply(plan, plan["id"])
        if p == "v09" or self.reg is None:
            return self.direct(plan)
        h = self.reg["host"]
        if p == "hb" and self.t - self.reg["hb"] > HB_STALE:
            return self.direct(plan)                          # stale heartbeat taken as gone
        if p == "staged" and self.t - self.reg["hb"] > HB_STALE:
            return self.propose(plan, "stale-heartbeat")
        if not h.alive():                                     # the socket refuses the connection
            if self.amended:
                self.reg = None                               # inside the lease: still refused -> remove it
                self.stats["stale_registration_removed"] += 1
                return self.direct(plan)
            if p == "hb":
                return self.direct(plan)
            return self.propose(plan, "owner-not-answering")
        self.stats["submitted"] += 1
        req = plan["id"]
        h.queue.append((req, plan))
        return "pending"

    def wait(self, plan, ticks=ANSWER_WAIT):
        """The client waits for its answer; silence becomes a proposal, never a direct write."""
        h = self.reg["host"] if self.reg else None
        for _ in range(ticks):
            if plan["id"] in self.answers:
                return self.answers[plan["id"]]
            if self.amended and h is not None and not h.alive():
                return "closed"                               # the socket closed: not silence, resubmit
            self.step()
        if self.amended:
            self.expired.add(plan["id"])                      # the owner drops it if it ever wakes
        return self.propose(plan, "owner-silent")

    def propose(self, plan, why):
        self.proposals.append((plan["id"], why))
        self.stats["proposals"] += 1
        return "proposal"

    def direct(self, plan):
        """0.9 path: take the lease, recover an unfinished plan, check each step's token on disk, write."""
        if self.amended and plan["id"] in self.journal:
            return self.journal[plan["id"]]
        start = self.journal_steps.get(plan["id"], 0)          # Core 4.4 step 1: recover the unfinished plan
        if start:
            self.stats["recovered_steps"] += start
        for k, step in enumerate(plan["steps"]):
            if k < start:
                continue
            new = self.render(step)
            if new is None:
                return "refused"
            self.write(step[1], new, by="cli")
            self.applied.append((plan["id"], step[1]))
            self.journal_steps[plan["id"]] = k + 1
            self.stats["direct_writes"] += 1
        self.journal[plan["id"]] = "done"
        return "done"

    def step(self):
        self.t += 1
        for h in self.hosts:
            h.tick()


# ------------------------------------------------------------ one trial: a person typing, an engine writing
def trial(seed, policy, scenario="healthy", overlap=None, request_ids=True):
    """A person types 6-14 characters into line `i` of note.md; at a random moment an independent engine submits
    a plan that rewrites line `j` (a link rewrite; with scenario exit_mid_plan it first appends a journal line to
    other.md). Scenarios: healthy, crash (the owner process dies), hang (alive, silent 5-20 s), race (two editor
    hosts register at once; the person types in either), exit_mid_plan (the owner dies or quits after step 1),
    none (no editor host at all), no_plugin (Obsidian open with the plugin disabled: nothing registers)."""
    w = World(seed, policy)
    rng = w.rng
    obs = Host(w, "obsidian", ["note.md", "other.md"])
    if scenario != "none":
        w.hosts.append(obs)
    second = None
    if policy not in ("v09", "v09_plugin") and scenario not in ("none", "no_plugin"):
        if scenario == "race":
            second = Host(w, "app2", ["note.md", "other.md"])
            w.hosts.append(second)
            atomic = w.amended
            a, b = w.register(obs, atomic), w.register(second, atomic)
            if not atomic:
                w.publish_reg(obs)
                w.publish_reg(second)                          # last writer's registration stands
                if a and b:
                    w.stats["two_owners"] += 1
        else:
            w.register(obs, atomic=True)
    i = rng.randrange(6)
    j = i if (overlap if overlap is not None else rng.random() < 0.5) else (i + 1 + rng.randrange(5)) % 6
    w.typing_line = i
    typist = second if scenario == "race" and rng.random() < 0.5 else obs
    typed = "".join(rng.choice("abcdefgh") for _ in range(rng.randint(6, 14)))
    key_at = sorted(rng.sample(range(5, 150), len(typed)))
    plan_at = rng.randint(10, 170)
    base = w.disk["note.md"][j]
    steps = [("set", "note.md", j, base, base + " [[new-name]]")]
    if scenario == "exit_mid_plan":
        steps.insert(0, ("append", "other.md", "- run req: 1 change"))
    plan = {"id": f"req-{seed}", "steps": steps}
    crash_at = rng.randint(5, plan_at) if scenario == "crash" else None
    if scenario == "hang":                                     # frozen mid-typing; the plan comes 0-15 s later
        hang_at, hang_len = rng.choice(key_at), rng.randint(500, 2000)
        plan_at = hang_at + rng.randint(0, 1500)
    if scenario == "exit_mid_plan":
        w.crash_plan, w.crash_after_step, w.crash_kind = plan["id"], 1, rng.choice(["crash", "exit"])
    result, k = None, 0
    for _ in range(4000):
        if k < len(typed) and w.t >= key_at[k] and typist.state == "running" and typist in w.hosts:
            typist.key("note.md", typed[k])
            k += 1
        if w.t == crash_at and obs.state == "running":
            obs.state = "dead"                                 # the process is gone, its buffer with it
        if scenario == "hang" and w.t == hang_at:
            obs.state, obs.hung_until = "hung", hang_at + hang_len
        if w.t == plan_at:
            result = w.submit(plan)
            if result == "pending":
                result = w.wait(plan)
            for _ in range(3):
                if result not in ("closed", "proposal") or scenario != "exit_mid_plan":
                    break
                if result == "proposal" and w.amended:
                    break
                if not request_ids:
                    plan = dict(plan, id=plan["id"] + "+")     # without a request id it is a new plan
                result = w.submit(plan)                        # the client resubmits once the socket closed
                if result == "pending":
                    result = w.wait(plan)
        w.step()
    final = w.disk["note.md"]
    out = {"result": result, "overlap": i == j}
    garbled = any("<<GARBLE" in x for f in w.disk for x in w.disk[f])
    out["garbled"] = garbled
    crashed = scenario == "crash" or (scenario == "exit_mid_plan" and w.crash_kind == "crash")
    out["user_text_lost"] = typed[:k] not in final[i] and not garbled and not crashed and typist in w.hosts
    out["engine_change_lost"] = result == "done" and "[[new-name]]" not in final[j] and not garbled
    out["double_applied"] = sum(1 for x in w.disk["other.md"] if x.startswith("- run")) - 1 \
        if scenario == "exit_mid_plan" else 0
    out["double_applied"] = max(0, out["double_applied"])
    if scenario == "exit_mid_plan" and 0 < w.journal_steps.get(f"req-{seed}", 0) < len(steps) and \
            not any(w.journal_steps.get(x, 0) == len(steps) for x in (f"req-{seed}", f"req-{seed}+")):
        w.stats["partial_plan_left"] += 1
    out["stats"] = w.stats
    out["proposal_why"] = [why for _, why in w.proposals]
    return out


def run(policy, scenario, n=200, seed0=0, overlap=None, request_ids=True):
    agg = {"trials": n, "garbled": 0, "user_text_lost": 0, "engine_change_lost": 0, "double_applied": 0,
           "done": 0, "refused": 0, "proposal": 0, "overlapping": 0}
    why, st = {}, {}
    for s in range(seed0, seed0 + n):
        o = trial(s, policy, scenario, overlap, request_ids)
        agg["overlapping"] += o["overlap"]
        for k in ("garbled", "user_text_lost", "engine_change_lost"):
            agg[k] += bool(o[k])
        agg["double_applied"] += o["double_applied"]
        if o["result"] in ("done", "refused", "proposal"):
            agg[o["result"]] += 1
        for x in o["proposal_why"]:
            why[x] = why.get(x, 0) + 1
        for k2, v in o["stats"].items():
            st[k2] = st.get(k2, 0) + v
    agg["proposal_why"] = why
    agg["stats"] = {k: v for k, v in st.items() if v}
    return agg
