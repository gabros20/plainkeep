"""R17: one transition lineage per vault. A multi-member model of the control plane (proposal, fence,
admission, activation, decision, takeover, abort) with a small data plane that exercises it.

Rules implemented (each can be switched off through `ablate` to show it is needed):

  L1 lineage     every transition names its predecessor transition id (`pred`) and the source frontier
                 (the per-member log sequence numbers it was planned from). Transition id = hash of the
                 proposal, so a late operation names the transition it was written under, never an epoch.
  L2 fence       a member promises at most one live proposal per predecessor, and only once the predecessor
                 has completed (retire decided, or abort completed). A proposal is ADMITTED only when every
                 member of its cohort (frozen at planning) has promised it. No excuses at admission: a pending
                 proposal whose cohort lost (retired) a member that never promised it is VOID (withdrawn), and
                 its coordinator re-plans on the new membership. A retired member's promise inside its frontier
                 counts.
                 Two proposals made offline from the same predecessor: an admitted one wins; otherwise the
                 LOWEST transition id wins and the other's coordinator withdraws it (members then promise the
                 survivor). Nobody activates anything that is not admitted.
  L3 cohort      the acknowledgement cohort is frozen at planning (the membership the planner knew). Acks are
                 required from cohort members that are not retired. A member that joins later copies its
                 sponsor's state and catches up on its own; it is not waited on.
  L4 takeover    the coordinator of a transition is its proposer while that member is not retired; after its
                 retirement, the lowest-named non-retired cohort member. A member is retired by a ceremony that
                 needs every other non-retired member online and synchronised; it fixes the retired member's
                 accepted FRONTIER (its last operation any survivor holds). Operations beyond it are rejected
                 everywhere, so a decision the lost coordinator made but never published is void, and the
                 successor, which holds every accepted operation, decides from published state only.
  L5 activation  a member activates transition T when T is admitted, it serves T's predecessor, it holds every
                 operation up to T's frontier, and the target state it computes from them has T's target
                 digest. A file in the new projection whose bytes are not the computed target object is
                 FOREIGN: it is moved aside as a review item and never counted as a satisfied object.
  L6 decision    one decision per transition, by its coordinator: `retire` once every required member acked
                 activation, or `abort` on request before that. After `abort`, members that activated flip
                 back to the predecessor and ack; values written under T are kept (mapped back through T).

Data plane: records r1..r4. A value is a list of tokens; its identity is encoding-independent (rid +
tokens). A transition re-encodes values (token prefix `k·`), so reading a value needs the mapping of the
transition it was written under: an operation carries that transition id.
"""
import hashlib
import json
import random

GENESIS = "G"
RIDS = ("r1", "r2", "r3", "r4")


def h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:12]


class Crash(Exception):
    pass


def render(tokens, k):
    return " ".join(f"{k}·{t}" for t in tokens)


def unrender(text, k):
    out = []
    for w in text.split():
        p = f"{k}·"
        out.append(w[len(p):] if w.startswith(p) else w)    # a wrong mapping leaves junk: a different identity
    return out


def cid(rid, tokens):
    return h([rid, tokens])


# ============================================================================== derived view
class View:
    """Everything a member derives from the operations it holds (recomputed after every change)."""

    def __init__(self, m):
        self.m = m
        S = m.sim
        ops = [op for a in sorted(m.log) for op in m.log[a]]
        self.retired = {}                                   # member -> frontier
        self.joined = set()
        self.retire_ops = []
        for op in ops:
            if op["k"] == "retire":
                self.retire_ops.append(op)
                self.retired.setdefault(op["x"], op["frontier"])
            elif op["k"] == "join":
                self.joined.add(op["y"])
        # membership fork: two members retired each other (only possible with two members); the
        # rejected retire arrives as evidence
        # a join counts only if the sponsor's join operation is inside the sponsor's accepted frontier
        self.joined = {op["y"] for op in ops if op["k"] == "join" and
                       (self.retired.get(op["by"]) is None or op["seq"] <= self.retired[op["by"]])}
        self.fork = any(op["k"] == "retire" and self.retired.get(op["by"]) is not None
                        and op["seq"] > self.retired[op["by"]] for op in self.retire_ops + m.evidence)
        self.ops = [op for op in ops if self.accepted(op)]
        self.props, self.promises, self.admits, self.withdrawn = {}, {}, {}, set()
        self.acks, self.decisions, self.abort_acks, self.abort_done = {}, {}, {}, set()
        self.abort_req = set()
        for op in self.ops:
            k = op["k"]
            if k == "propose":
                self.props[op["T"]] = op
            elif k == "promise":
                self.promises.setdefault(op["T"], set()).add(op["by"])
            elif k == "admit":
                self.admits.setdefault(op["T"], op)
            elif k == "withdraw":
                self.withdrawn.add(op["T"])
            elif k == "ack":
                self.acks.setdefault(op["T"], set()).add(op["by"])
            elif k == "abort-ack":
                self.abort_acks.setdefault(op["T"], set()).add(op["by"])
            elif k == "abort-done":
                self.abort_done.add(op["T"])
            elif k == "abort-request":
                self.abort_req.add(op["T"])
        # L2 void rule: a pending proposal whose cohort lost a member that never promised it can never be
        # admitted (no excuses at admission); it counts as withdrawn
        if "excuse-admission" not in S.ablate:
            for T, P in self.props.items():
                if T in self.admits:
                    continue
                for x in P["cohort"]:
                    if x in self.retired and x not in self.promises.get(T, set()):
                        self.withdrawn.add(T)
                        self.voided = getattr(self, "voided", 0) + 1
        self.members = (set(S.initial) | self.joined) - set(self.retired)
        for op in self.ops:                                 # decisions are valid only from the coordinator
            if op["k"] == "decide" and op["T"] in self.props and self.is_coord(op["T"], op["by"], op):
                self.decisions.setdefault(op["T"], []).append(op)

    def accepted(self, op):
        if op["by"] not in self.m.sim.initial and op["by"] not in self.joined:
            return False                                  # not (or no longer) a member: its join was voided
        f = self.retired.get(op["by"])
        if f is None or "no-frontier" in self.m.sim.ablate:
            return True
        return op["seq"] <= f

    def successor(self, T):
        P = self.props[T]
        live = sorted(set(P["cohort"]) - set(self.retired))
        if live:
            return live[0]
        live = sorted((set(self.m.sim.initial) | self.joined) - set(self.retired))
        return live[0] if live else None

    def is_coord(self, T, name, op=None):
        """L4. `op`: judge a logged decision. Ablations: no-successor (0.7: only the proposer, ever),
        any-survivor (after the coordinator's retirement every surviving cohort member may decide),
        no-frontier (a retired coordinator's operations stay valid whenever they arrive)."""
        P = self.props[T]
        ab = self.m.sim.ablate
        c = P["coord"]
        if "no-successor" in ab:
            return name == c
        if c not in self.retired:
            return name == c
        if name == c and op is not None and ("no-frontier" in ab or op["seq"] <= self.retired[c]):
            return True                                   # decided before its retirement, inside its frontier
        if "any-survivor" in ab:
            return name in set(P["cohort"]) - set(self.retired)
        return name == self.successor(T)

    def required(self, T):
        """Promises: the whole frozen cohort (a retired member's promise inside its frontier counts)."""
        P = self.props[T]
        if "excuse-admission" in self.m.sim.ablate:
            return set(P["cohort"]) - set(self.retired)
        return set(P["cohort"])

    def required_acks(self, T):
        return set(self.props[T]["cohort"]) - set(self.retired)

    def decision(self, T):
        d = self.decisions.get(T, [])
        return d[0]["what"] if d else None

    def admitted(self, T):
        return T in self.admits

    def completed(self, T):
        """A transition completes when retire is decided, or its abort completed."""
        return self.decision(T) == "retire" or T in self.abort_done

    def head(self):
        """The completed lineage: follow retire-decided admitted transitions from genesis."""
        cur = GENESIS
        while True:
            nxt = [T for T, P in self.props.items() if P["pred"] == cur and self.admitted(T)
                   and self.decision(T) == "retire"]
            if not nxt:
                return cur
            cur = sorted(nxt)[0]

    def in_flight(self, pred):
        """Admitted, not completed, on `pred`."""
        return [T for T, P in self.props.items() if P["pred"] == pred and self.admitted(T) and not self.completed(T)]

    def live_props(self, pred):
        return [T for T, P in self.props.items() if P["pred"] == pred and T not in self.withdrawn
                and not self.admitted(T)]

    def chain(self, T):
        out = []
        while T != GENESIS:
            out.append(T)
            T = self.props[T]["pred"]
        return out[::-1]

    def mapping(self, tid):
        if tid == GENESIS:
            return 0
        P = self.props.get(tid)
        return P["kparam"] if P else None

    def frontier_held(self, frontier):
        return all(len(self.m.log.get(a, [])) >= n for a, n in frontier.items())

    # ---- data plane
    def values(self, upto=None):
        """OR-set per record: canonical id -> tokens. `upto`: only ops inside a frontier."""
        adds, rm = {}, set()
        for op in self.ops:
            if op["k"] != "put":
                continue
            if upto is not None and op["seq"] > upto.get(op["by"], 0):
                continue
            toks = self.read_tokens(op)
            if toks is None:
                continue
            c = cid(op["rid"], toks)
            adds.setdefault(op["rid"], {})[c] = toks
            rm |= set(op["rm"])
        return {r: {c: t for c, t in vs.items() if c not in rm} for r, vs in adds.items()}

    def read_tokens(self, op):
        if "ep" in op:                                      # 0.7: an operation carries only an epoch
            k = self.m.mapping_for_epoch(self, op["ep"])
        else:
            k = self.mapping(op["tid"])
        if k is None:
            return None
        return unrender(op["text"], k)

    def target_digest(self, frontier, kparam):
        vals = self.values(upto=frontier)
        return h({r: sorted(render(t, kparam) for t in vs.values()) for r, vs in sorted(vals.items())})


# ============================================================================== member
class Member:
    def __init__(self, name, sim):
        self.name, self.sim = name, sim
        self.log = {}
        self.online = True
        self.lost = False                                    # gone for good (until retired, never back)
        self.active = GENESIS                                # durable: the transition whose projection it serves
        self.old_removed = set()                             # durable: transitions whose old projection is gone here
        self.staging = {}                                    # T -> {rid: bytes} files in the new projection
        self.review = []                                     # foreign files moved aside
        self.evidence = []                                   # operations rejected beyond a frontier (kept)
        self.budget = None
        self._v = None

    # ---- durable primitives
    def cp(self, phase):
        tp = self.sim.target
        if tp and tp[0] == phase and tp[1] > 0 and self.sim.rng.random() < 0.5:
            tp[1] -= 1                                         # targeted crash at this phase
            self.sim.crash_phases[phase] = self.sim.crash_phases.get(phase, 0) + 1
            raise Crash(phase)
        if self.budget is not None:
            if self.budget <= 0:
                self.sim.crash_phases[phase] = self.sim.crash_phases.get(phase, 0) + 1
                raise Crash(phase)
            self.budget -= 1

    def seq(self):
        return len(self.log.get(self.name, []))

    def emit(self, op):
        op = dict(op, by=self.name, seq=self.seq() + 1)
        self.log.setdefault(self.name, []).append(op)
        self._v = None
        return op

    def v(self):
        if self._v is None:
            self._v = View(self)
        return self._v

    def frontier(self):
        return {a: len(ops) for a, ops in self.log.items()}

    def fenced(self):
        v = self.v()
        return self.name in v.retired or v.fork or (self.name not in self.sim.initial and self.name not in v.joined)

    def mapping_for_epoch(self, v, ep):
        """0.7: pick the transition of this epoch. Prefer the one this member serves; else any (ambiguous)."""
        if ep == 0:
            return 0
        mine = v.chain(self.active) if self.active != GENESIS else []
        if len(mine) >= ep:
            return v.props[mine[ep - 1]]["kparam"]
        cands = sorted(T for T, P in v.props.items() if P.get("epoch") == ep)
        return v.props[cands[0]]["kparam"] if cands else None

    # ---- user
    def write(self, rid, tok):
        v = self.v()
        vals = v.values().get(rid, {})
        base = []
        for c in sorted(vals):                                 # a write resolves siblings: union of their tokens
            base += [t for t in vals[c] if t not in base]
        toks = base + [tok]
        k = v.mapping(self.active)
        op = {"k": "put", "rid": rid, "text": render(toks, k), "rm": sorted(vals)}
        if "epoch-ops" in self.sim.ablate:
            op["ep"] = len(v.chain(self.active)) if self.active != GENESIS else 0
        else:
            op["tid"] = self.active
        return self.emit(op)

    def propose(self, rng):
        if self.fenced():
            return None                                       # retired, or the membership forked
        v = self.v()
        pred = v.head()
        if self.active != pred:
            return None                                       # still serving an older projection
        if v.in_flight(pred) and "no-fence" not in self.sim.ablate:
            return None
        fr = self.frontier()
        kparam = rng.randrange(1, 9)
        cohort = sorted(v.members)
        body = {"pred": pred, "by": self.name, "seq": self.seq() + 1, "k": kparam, "n": rng.random()}
        T = "T" + h(body)
        op = {"k": "propose", "T": T, "pred": pred, "frontier": fr, "cohort": cohort, "coord": self.name,
              "kparam": kparam, "target": v.target_digest(fr, kparam),
              "epoch": len(v.chain(pred)) + 1}
        self.cp("propose")
        self.emit(op)
        self.sim.proposed.append(T)
        return T

    # ---- the engine's turn
    def tick(self, budget=None):
        if self.lost:
            return
        self.budget = budget
        try:
            if self.fenced():
                return
            self._tick()
        except Crash:
            self._v = None
            self.sim.stats["crashes"] += 1
        finally:
            self.budget = None

    def _tick(self):
        S = self.sim
        v = self.v()
        nofence = "no-fence" in S.ablate
        # 1. promises (L2)
        for pred in sorted({P["pred"] for P in v.props.values()}):
            cands = sorted(T for T in v.live_props(pred) if self.name in v.props[T]["cohort"]
                           and v.frontier_held(v.props[T]["frontier"]))
            if nofence:
                for T in cands:
                    if self.name not in v.promises.get(T, set()):
                        self.cp("promise")
                        self.emit({"k": "promise", "T": T, "pred": pred})
                v = self.v()
                continue
            if pred != v.head() or v.in_flight(pred):
                continue
            # the live promise is read back from this member's own log, so a crash cannot make it forget
            mine = [op["T"] for op in self.log.get(self.name, []) if op["k"] == "promise" and op["pred"] == pred]
            cur = [T for T in mine if T not in v.withdrawn and T not in v.abort_done]
            if not cur and cands:
                self.cp("promise")
                self.emit({"k": "promise", "T": cands[0], "pred": pred})   # the lowest live id
                v = self.v()
        # 2. coordinator duties (L2, L4, L6)
        for T in sorted(v.props):
            P = v.props[T]
            if not v.is_coord(T, self.name) or T in v.withdrawn:
                continue
            if not v.admitted(T):
                rivals = [R for R, Q in v.props.items() if Q["pred"] == P["pred"] and R != T]
                admitted_rival = [R for R in rivals if v.admitted(R) and R not in v.abort_done]
                lower_live = [R for R in rivals if R < T and R not in v.withdrawn and not v.admitted(R)]
                head = v.head()
                stale = P["pred"] != head and (P["pred"] == GENESIS or P["pred"] in v.chain(head))
                if not nofence and (admitted_rival or lower_live or stale or not v.required(T) or T in v.abort_req):
                    self.cp("withdraw")
                    self.emit({"k": "withdraw", "T": T})
                    v = self.v()
                    continue
                if v.required(T) and v.required(T) <= v.promises.get(T, set()):
                    self.cp("admit")
                    self.emit({"k": "admit", "T": T})
                    v = self.v()
                continue
            if v.decision(T) is None:
                if T in v.abort_req:
                    self.cp("decide")
                    self.emit({"k": "decide", "T": T, "what": "abort"})
                elif v.required_acks(T) <= v.acks.get(T, set()):
                    self.cp("decide")
                    self.emit({"k": "decide", "T": T, "what": "retire"})
                v = self.v()
            if v.decision(T) == "abort" and T not in v.abort_done and v.required_acks(T) <= v.abort_acks.get(T, set()):
                self.cp("abort-done")
                self.emit({"k": "abort-done", "T": T})
                v = self.v()
        # 3. member duties (L5, L6)
        changed = True
        while changed:
            changed = False
            v = self.v()
            for T in sorted(v.admits):
                P = v.props[T]
                dec = v.decision(T)
                if dec == "abort":
                    if self.active == T:
                        self.cp("revert")
                        self.active = P["pred"]
                        self._v = None
                        changed = True
                    if self.name not in v.abort_acks.get(T, set()) and self.active != T:
                        self.cp("abort-ack")
                        self.emit({"k": "abort-ack", "T": T})
                        changed = True
                    continue
                if self.active == P["pred"] and dec in (None, "retire"):
                    if self.ready(v, T):
                        self.cp("activate")
                        self.active = T
                        self._v = None
                        S.activations.append((self.name, T))
                        changed = True
                if self.active == T or (self.active in v.props and T in v.chain(self.active)):
                    if self.name not in v.acks.get(T, set()) and self.active == T:
                        self.cp("ack")
                        self.emit({"k": "ack", "T": T})
                        changed = True
                    if dec == "retire" and T not in self.old_removed:
                        self.cp("remove-old")
                        self.old_removed.add(T)
                        changed = True
                if changed:
                    break

    def ready(self, v, T):
        """L5: verifiable target state."""
        P = v.props[T]
        if not v.frontier_held(P["frontier"]):
            return False
        files = self.staging.setdefault(T, {})
        want = {r: sorted(render(t, P["kparam"]) for t in vs.values())
                for r, vs in v.values(upto=P["frontier"]).items()}
        if "accept-same-id" in self.sim.ablate:
            # 0.7: an object is satisfied by any file of the same id in the new projection
            for r, texts in want.items():
                if r not in files:
                    files[r] = texts                           # staged objects arrive
            got = {r: files[r] for r in want}
            if any(got[r] != want[r] for r in want):
                self.sim.foreign_activations.append((self.name, T))
            return True
        for r, texts in sorted(want.items()):
            have = files.get(r)
            if have is not None and have != texts:
                self.cp("quarantine")
                self.review.append(("foreign", T, r, have))   # moved aside, never counted
                self.sim.stats["foreign_refused"] += 1
                del files[r]
            if r not in files:
                files[r] = texts                               # placed from the verified computation
        if h({r: files[r] for r in sorted(want)}) != P["target"]:
            self.sim.stats["target_mismatch"] += 1
            return False
        return True


# ============================================================================== simulation
class Sim:
    def __init__(self, seed, ablate=(), members=("a", "b", "c"), target=None):
        self.rng = random.Random(seed)
        self.target = [target, 3] if target else None
        self.seed = seed
        self.ablate = set(ablate)
        self.initial = list(members)
        self.ms = {n: Member(n, self) for n in members}
        self.stats = {"crashes": 0, "foreign_refused": 0, "target_mismatch": 0, "retirements": 0, "joins": 0,
                      "foreign_planted": 0, "abort_requests": 0, "ceremony_refused": 0, "fenced_ops": 0,
                      "retire_mid_transition": 0, "join_mid_transition": 0, "lost_events": 0, "lost_coordinators": 0}
        self.crash_phases = {}
        self.proposed = []
        self.activations = []
        self.foreign_activations = []
        self.tok_n = 0
        self.tokens = {}                                     # token -> (author, seq, rid)
        self.next_join = 0

    # ---- transport: atomic pairwise sync (causal: everything the sender holds)
    def sync(self, A, B):
        if not (A.online and B.online) or A.lost or B.lost:
            return
        for X, Y in ((A, B), (B, A)):
            vy = Y.v()
            for a, ops in X.log.items():
                mine = Y.log.setdefault(a, [])
                for op in ops[len(mine):]:
                    f = vy.retired.get(a)
                    if f is not None and op["seq"] > f and "no-frontier" not in self.ablate:
                        if op not in Y.evidence:              # beyond the accepted frontier: rejected, kept
                            Y.evidence.append(op)
                            self.stats["fenced_ops"] += 1
                        break
                    mine.append(op)
            for op in X.evidence:
                if op not in Y.evidence:
                    Y.evidence.append(op)
            Y._v = None

    def sync_all(self):
        on = [m for m in self.ms.values() if m.online and not m.lost]
        for _ in range(2):
            for i in range(len(on)):
                for j in range(i + 1, len(on)):
                    self.sync(on[i], on[j])

    # ---- membership
    def retire(self, by, xs):
        """Ceremony: every non-retired member outside `xs` online; synchronise; fix each retiree's
        frontier (its last operation any survivor holds); log it; synchronise."""
        B = self.ms[by]
        if B.lost or not B.online:
            self.stats["ceremony_refused"] += 1
            return False
        for _ in range(2):                                    # learn the membership every reachable member knows
            for o in self.ms.values():
                self.sync(B, o)
        v = B.v()
        xs = [x for x in xs if x in v.members and x != by]
        others = [self.ms[n] for n in v.members if n not in xs and n != by]
        if not xs or any(not o.online or o.lost for o in others):
            self.stats["ceremony_refused"] += 1
            return False
        for o in others:
            self.sync(B, o)
            for o2 in others:
                self.sync(o, o2)
        if self.busy(B):
            self.stats["retire_mid_transition"] += 1
        for x in xs:
            frontier = max(len(m.log.get(x, [])) for m in [B] + others)
            B.emit({"k": "retire", "x": x, "frontier": frontier})
            self.stats["retirements"] += 1
        for o in others:
            self.sync(B, o)
        return True

    def join(self, sponsor):
        S = self.ms[sponsor]
        if S.lost or not S.online or S.fenced():
            return None
        if self.busy(S):
            self.stats["join_mid_transition"] += 1
        self.next_join += 1
        y = f"j{self.next_join}"
        Y = Member(y, self)
        Y.log = {a: list(ops) for a, ops in S.log.items()}
        Y.active = S.active
        Y.old_removed = set(S.old_removed)
        self.ms[y] = Y
        S.emit({"k": "join", "y": y})
        self.sync(S, Y)
        self.stats["joins"] += 1
        return y

    def newtok(self):
        self.tok_n += 1
        return f"x{self.tok_n}"

    def user_write(self, M, rid):
        if M.lost or M.fenced():
            return
        tok = self.newtok()
        op = M.write(rid, tok)
        self.tokens[tok] = (M.name, op["seq"], rid)

    # ---- a random history
    def busy(self, M):
        v = M.v()
        return bool(v.in_flight(v.head()) or v.live_props(v.head()))

    def request_abort(self, admitted_only):
        """A person cancels a transition (an admitted one, or a proposal: then it is withdrawn)."""
        rng = self.rng
        for n in rng.sample(sorted(self.ms), len(self.ms)):
            R = self.ms[n]
            if R.lost or R.fenced():
                continue
            v = R.v()
            cands = [T for T in v.props if v.decision(T) is None and T not in v.abort_req
                     and T not in v.withdrawn and (v.admitted(T) or not admitted_only)]
            if cands:
                R.emit({"k": "abort-request", "T": rng.choice(sorted(cands))})
                self.stats["abort_requests"] += 1
                return

    def run(self, steps=90, crash_p=0.06, abort_rate=0.03):
        self.abort_rate = abort_rate
        rng = self.rng
        for s in range(steps):
            if rng.random() < abort_rate:
                self.request_abort(admitted_only=rng.random() < 0.5)
            names = sorted(self.ms)
            M = self.ms[rng.choice(names)]
            a = rng.random()
            if a < 0.18:
                self.user_write(M, rng.choice(RIDS))
            elif a < 0.27:
                if not M.lost and not M.fenced():
                    try:
                        M.propose(rng)                            # offline or not: proposals race
                    except Crash:
                        M._v = None
                        self.stats["crashes"] += 1
            elif a < 0.50:
                if (self.target and rng.random() < 0.5) or rng.random() < crash_p * 5:
                    M.tick(budget=rng.randrange(0, 6) if not self.target else None)
                    continue
                M.tick(budget=rng.randrange(0, 6) if rng.random() < crash_p * 5 else None)
            elif a < 0.66:
                others = [self.ms[n] for n in names if n != M.name]
                self.sync(M, rng.choice(others))
            elif a < 0.74:
                M.online = not M.online
            elif a < 0.76:
                live = [m for m in self.ms.values() if not m.lost and not m.fenced()]
                if len(live) > 3 and not M.lost and not M.fenced():
                    M.lost = True                                 # gone for good: must be retired
                    self.stats["lost_events"] += 1
                    v = M.v()
                    if any(P["coord"] == M.name and not v.completed(T) and T not in v.withdrawn
                           for T, P in v.props.items()):
                        self.stats["lost_coordinators"] += 1
            elif a < 0.79:
                live = [m for m in self.ms.values() if not m.lost and not m.fenced()]
                if len(live) < 5:
                    self.join(M.name)
            elif a < 0.81:
                lost = [m.name for m in self.ms.values() if m.lost and m.name in M.v().members]
                if lost:
                    self.retire(M.name, lost)
            elif a < 0.835:
                v = M.v()
                inflight = [T for T in v.admits if v.decision(T) is None]
                if inflight and not M.lost and not M.fenced():
                    M.emit({"k": "abort-request", "T": rng.choice(inflight)})
                    self.stats["abort_requests"] += 1
            elif a < 0.87:
                self.plant_foreign(M)
            elif a < 0.88:
                if M.lost and any(M.name in m.v().retired for m in self.ms.values() if not m.lost):
                    M.lost = False                                # a retired device comes back: fenced
                    M.online = True
            else:
                self.sync_all()
        return self.settle()

    def plant_foreign(self, M):
        """A foreign writer puts a file with a record's id into the new projection of an admitted
        transition before this member activated it."""
        v = M.v()
        cands = [T for T in v.props if M.active == v.props[T]["pred"] and T not in v.withdrawn]
        if cands:
            T = cands[0]
            M.staging.setdefault(T, {})[self.rng.choice(RIDS)] = ["FOREIGN-" + self.newtok()]
            self.stats["foreign_planted"] += 1

    def settle(self, rounds=60):
        for m in self.ms.values():
            if not m.lost:
                m.online = True
        # the human retires every lost member (ceremony), from a member that is still in
        lost = sorted(n for n, m in self.ms.items() if m.lost)
        for by in sorted(n for n, m in self.ms.items() if not m.lost and not m.fenced()):
            if not lost or self.retire(by, lost):
                break
        prev, stable = None, 0
        for r in range(rounds):
            self.sync_all()
            for m in self.ms.values():
                if r < rounds // 2 and self.rng.random() < getattr(self, "abort_rate", 0) * 3:
                    self.request_abort(admitted_only=True)
                m.tick()
                m.tick()
            self.sync_all()
            sig = h([[sorted((a, len(o)) for a, o in m.log.items()), m.active] for m in self.ms.values()])
            stable = stable + 1 if sig == prev else 0
            if stable >= 4:                                   # crashes may still fire while settling
                return r
            prev = sig
        return -1

    # ---- invariants
    def check(self):
        live = [m for m in self.ms.values() if not m.lost and not m.fenced()]
        out = {"double_admit": 0, "conflicting_decisions": 0, "lineage_disagree": False, "stuck": 0,
               "not_at_head": 0, "unadmitted_activation": 0, "foreign_activation": len(self.foreign_activations),
               "lost_tokens": 0, "fenced_tokens": 0, "diverged": False, "ambiguous_ops": 0, "fork": False}
        views = [m.v() for m in live]
        if any(m.v().fork for m in self.ms.values() if not m.lost):
            out["fork"] = True
            return out
        for v in views:
            by_pred = {}
            for T in v.admits:
                if v.decision(T) != "abort":
                    by_pred.setdefault(v.props[T]["pred"], []).append(T)
            out["double_admit"] += sum(1 for ts in by_pred.values() if len(ts) > 1)
            for T in v.props:
                whats = {d["what"] for d in v.decisions.get(T, [])}
                out["conflicting_decisions"] += len(whats) > 1
        heads = {v.head() for v in views}
        out["lineage_disagree"] = len(heads) > 1
        decs = {}
        for v in views:
            for T in v.props:
                decs.setdefault(T, set()).add(v.decision(T))
        out["conflicting_decisions"] += sum(1 for s in decs.values() if len(s - {None}) > 1)
        v0 = views[0] if views else None
        if v0:
            preds = {}
            for T, P in v0.props.items():
                preds.setdefault(P["pred"], []).append(T)
            out["h_proposals"] = len(v0.props)
            out["h_admitted"] = len(v0.admits)
            out["h_retire_decided"] = sum(1 for T in v0.props if v0.decision(T) == "retire")
            out["h_aborted"] = sum(1 for T in v0.props if v0.decision(T) == "abort")
            out["h_withdrawn"] = len(v0.withdrawn)
            out["h_voided"] = getattr(v0, "voided", 0)
            out["h_rival_preds"] = sum(1 for ts in preds.values() if len(ts) > 1)
            out["h_takeover_decisions"] = sum(1 for T in v0.props for d in v0.decisions.get(T, [])
                                              if d["by"] != v0.props[T]["coord"])
            out["h_lineage_depth"] = len(v0.chain(v0.head()))
            out["h_activations"] = len(self.activations)
            for T, P in v0.props.items():
                if T in v0.withdrawn:
                    continue
                if not v0.admitted(T) or (v0.decision(T) is None) or (v0.decision(T) == "abort" and T not in v0.abort_done):
                    out["stuck"] += 1
            head = v0.head()
            out["not_at_head"] = sum(1 for m in live if m.active != head)
            final_ok = {T for T in v0.admits}
            gone = {m.name for m in self.ms.values() if m.name in v0.retired}
            # a retired member's own state is discarded (it rejoins as a new member); count it separately
            out["unadmitted_activation"] = sum(1 for n, T in self.activations if T not in final_ok and n not in gone)
            out["h_retired_member_void_activation"] = sum(1 for n, T in self.activations if T not in final_ok and n in gone)
            # tokens: every token in an accepted op survives in a live value on every live member
            vals = [m.v().values() for m in live]
            canon = {json.dumps({r: sorted(map(list, vs.values())) for r, vs in sorted(x.items())}) for x in vals}
            out["diverged"] = len(canon) > 1
            for tok, (author, seq, rid) in self.tokens.items():
                f = v0.retired.get(author)
                if (f is not None and seq > f) or (author not in self.initial and author not in v0.joined):
                    out["fenced_tokens"] += 1                  # beyond a retired member's frontier: rejected
                    continue
                for x in vals:
                    if not any(tok in t for t in x.get(rid, {}).values()):
                        out["lost_tokens"] += 1
                        break
            # ambiguity: an epoch that names more than one transition anyone served
            eps = {}
            for T, P in v0.props.items():
                if v0.admitted(T):
                    eps.setdefault(P["epoch"], set()).add(T)
            if "epoch-ops" in self.ablate:
                out["ambiguous_ops"] = sum(1 for op in v0.ops if op["k"] == "put" and len(eps.get(op["ep"], ())) > 1)
        return out


VIOLATIONS = ("double_admit", "conflicting_decisions", "lineage_disagree", "stuck", "not_at_head",
              "unadmitted_activation", "foreign_activation", "lost_tokens", "diverged", "ambiguous_ops")


def violations(res, settled):
    v = [k for k in VIOLATIONS if res.get(k)]
    if settled < 0:
        v.append("no-settle")
    return v
