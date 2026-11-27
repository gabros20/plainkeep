"""Multi-replica carrier-mode simulation of transitions: R3 (epochs, inventory, acknowledged
retirement, late edits) against the 0.6 rules (local relocation generation, a missing file is a
delete, a file of a table type is adopted).

In memory. A replica has a vault (path -> text, carried by the carrier) and device state (.plainkeep/,
never carried). Every replica writes its operation log as immutable segments in
plainkeep/log/<replica>/<n>.seg, each carrying the hash of the previous one; the carrier carries
them like any file, so log and Markdown arrive in any order relative to each other.

Records: families `task` (files in tasks/ or rows), `map` (files in maps/, renamed to `hub` in
hubs/), `note` (files in notes/, links [[maps/<id>]]). Every user write appends a unique token
(" e17", " c3"), so "no edit lost" is checkable: every token survives unless a user delete saw it.
Values are identified by the hash of their full text (equal across encodings, as PKF requires).
"""
import hashlib
import json
import random
import re

MEMBERS = ("laptop", "desktop", "phone")
MASS = 4                     # more absences than this in one scan -> one review item, no deletes
SETTLE = 2                   # scans an absence must survive before it becomes a delete
CUSTODY_RETAIN = 6           # ticks before an unchanged custody item is released


def sha(t):
    return hashlib.sha256(t.encode()).hexdigest()


def vh(t):
    return sha(t)[:12]


def mk(i, typ, body):
    return f"---\nid: {i}\ntype: {typ}\n---\n{body}"


def parse(t):
    if t is None or not t.startswith("---\n"):
        return None
    try:
        h, body = t[4:].split("\n---\n", 1)
    except ValueError:
        return None
    d = dict(x.split(": ", 1) for x in h.split("\n") if ": " in x)
    if "id" not in d or "type" not in d:
        return None
    return d["id"], d["type"], body


TOK = re.compile(r" ([ec]\d+)")


def tokens(t):
    return set(TOK.findall(t))


FAM = {"task": "task", "map": "map", "hub": "map", "note": "note"}


def rn_fwd(t):
    i, typ, body = parse(t)
    return mk(i, "hub" if typ == "map" else typ, body.replace("[[maps/", "[[hubs/"))


def rn_rev(t):
    i, typ, body = parse(t)
    return mk(i, "map" if typ == "hub" else typ, body.replace("[[hubs/", "[[maps/"))


class Crash(Exception):
    pass


class Refused(Exception):
    pass


# =========================================================================== carrier
class Carrier:
    """Per-path versions in a cloud; each replica has a base per path (3-way). Delivery is a queue of
    (path, version) items per replica, drained in random order (reorder, delay), with duplicates and
    drop-then-redeliver. Never regresses a path. Concurrent modify: the cloud version stays at the path,
    the later uploader's bytes become `<stem>.sync-conflict-<h>.md` (Syncthing). Modify beats delete.
    kind='lww': the later upload simply wins (a carrier that loses concurrent edits)."""

    def __init__(self, sim, kind="syncthing"):
        self.sim, self.kind = sim, kind
        self.cloud, self.hist, self.ver = {}, {}, 0
        self.base = {n: {} for n in sim.names}
        self.q = {n: [] for n in sim.names}
        self.held = {n: [] for n in sim.names}
        self.stats = {"conflict_copies": 0, "lww_overwrites": 0, "dups": 0, "drops": 0, "modify_beats_delete": 0}

    def seed(self, files):
        for p, t in files.items():
            self.ver += 1
            self.cloud[p] = (self.ver, t)
            self.hist[(p, self.ver)] = t
            for n in self.sim.names:
                self.base[n][p] = (self.ver, t)

    def _publish(self, R, p, t):
        self.ver += 1
        self.cloud[p] = (self.ver, t)
        self.hist[(p, self.ver)] = t
        self.base[R.name][p] = (self.ver, t)
        for n in self.sim.names:
            if n != R.name:
                self.q[n].append((p, self.ver))

    def upload(self, R):
        if not R.online:
            return
        base = self.base[R.name]
        for p in sorted(set(R.files) | set(base) | set(self.cloud)):
            L = R.files.get(p)
            B = base.get(p, (0, None))
            C = self.cloud.get(p, (0, None))
            if L == B[1]:
                if C[0] > B[0]:                               # a newer cloud version this replica skipped: fetch it
                    if C[1] is None:
                        R.files.pop(p, None)
                    else:
                        R.files[p] = C[1]
                    base[p] = C
                continue
            if C[0] == B[0]:
                if L is None and C[1] is None:
                    continue
                self._publish(R, p, L)
            elif L == C[1]:
                base[p] = C
            elif L is None:                                   # local delete vs remote modify: modify wins
                if C[1] is not None:
                    self.stats["modify_beats_delete"] += 1
                    R.files[p] = C[1]
                base[p] = C
            elif C[1] is None:                                # remote delete vs local modify: modify wins
                self.stats["modify_beats_delete"] += 1
                self._publish(R, p, L)
            elif self.kind == "lww":
                self.stats["lww_overwrites"] += 1
                self._publish(R, p, L)
            else:
                stem = p[:-3] if p.endswith(".md") else p
                cp = f"{stem}.sync-conflict-{vh(L)[:7]}.md"
                self.stats["conflict_copies"] += 1
                R.files[p] = C[1]
                base[p] = C
                R.files[cp] = L
                self._publish(R, cp, L)

    def deliver(self, R, rng, n=None, chaos=True):
        if not R.online:
            return 0
        q, done = self.q[R.name], 0
        if chaos and self.held[R.name] and rng.random() < 0.3:
            q.extend(self.held[R.name])
            self.held[R.name] = []
        k = len(q) if n is None else min(n, len(q))
        for _ in range(k):
            if not q:
                break
            i = rng.randrange(len(q))
            item = q[i]
            if chaos and rng.random() < 0.08:
                self.stats["dups"] += 1                       # delivered now and again later
            else:
                q.pop(i)
            if chaos and rng.random() < 0.08:
                self.stats["drops"] += 1
                self.held[R.name].append(item)
                if item in q:
                    q.remove(item)
                continue
            self._apply(R, *item)
            done += 1
        return done

    def deliver_where(self, R, pred):
        """Adversarial order for scripted scenarios: deliver only items whose path matches, oldest first."""
        keep = []
        for item in list(self.q[R.name]):
            if pred(item[0]):
                self._apply(R, *item)
            else:
                keep.append(item)
        self.q[R.name] = keep

    def flush_all(self, R):
        """Settling: every held item comes back, everything is delivered."""
        self.q[R.name].extend(self.held[R.name])
        self.held[R.name] = []
        while self.q[R.name]:
            self.deliver(R, self.sim.rng, chaos=False)

    def _apply(self, R, p, ver):
        base = self.base[R.name]
        B = base.get(p, (0, None))
        if ver <= B[0]:
            return
        if R.files.get(p) != B[1]:
            return                                            # local change pending: the upload resolves it
        t = self.hist[(p, ver)]
        if t is None:
            R.files.pop(p, None)
        else:
            R.files[p] = t
        base[p] = (ver, t)


# =========================================================================== log state (derived)
class Derived:
    def __init__(self):
        self.seen_ops = set()
        self.trs, self.stage, self.adds, self.tombs, self.tomb_by = {}, {}, {}, {}, {}
        self.acks, self.retire, self.abort, self.abort_acks, self.abort_retire = {}, set(), set(), {}, set()
        self.imps = {}
        self.applied, self.applied_hash = {}, {}
        self.dels = []

    def apply(self, op):
        key = json.dumps(op, sort_keys=True)
        if key in self.seen_ops:
            return
        self.seen_ops.add(key)
        k = op["k"]
        if k == "tr":
            self.trs[op["T"]] = op
        elif k == "stage":
            self.stage.setdefault(op["T"], {})[vh(op["text"])] = op["text"]
        elif k == "put":
            v = vh(op["add"])
            if v not in self.adds:
                self.adds[v] = {"id": op["id"], "fam": op["fam"], "text": op["add"], "rm": set(op["rm"]),
                                "ep": op["ep"], "late": op.get("late"), "by": op["by"]}
            else:
                self.adds[v]["rm"] |= set(op["rm"])
            for r in op["rm"]:
                self.tombs[r] = min(self.tombs.get(r, 99), op["ep"])
                self.tomb_by.setdefault(r, set()).add((op["ep"], v))
        elif k == "del":
            for r in op["rm"]:
                self.tombs[r] = min(self.tombs.get(r, 99), op["ep"])
                self.tomb_by.setdefault(r, set()).add((op["ep"], None))
            self.dels.append(op)
        elif k == "ack":
            self.acks.setdefault(op["T"], set()).add(op["by"])
        elif k == "retire":
            self.retire.add(op["T"])
        elif k == "abort":
            self.abort.add(op["T"])
        elif k == "abort-ack":
            self.abort_acks.setdefault(op["T"], set()).add(op["by"])
        elif k == "abort-retire":
            self.abort_retire.add(op["T"])
        elif k == "imp":
            self.imps.setdefault(op["T"], {})[op["old"]] = op["new"]


# =========================================================================== replica, R3 engine
class Replica:
    engine = "r3"

    def __init__(self, name, sim):
        self.name, self.sim = name, sim
        self.files = {}
        self.online = True
        self.pending = []
        self.d = None
        self.budget = None
        self.dev = {"segn": 0, "prev": "", "active": {}, "deactivated": set(), "retired": set(), "seen": {},
                    "absent": {}, "custody": {}, "coord": {}, "review": [], "tick": 0, "abort_done": set()}

    # ---- crash points
    def cp(self, phase):
        tp = self.sim.target
        if tp and getattr(self, "in_tick", False) and tp[0] == phase and tp[1] > 0 and self.sim.rng.random() < 0.5:
            tp[1] -= 1                                         # targeted crash: die at this phase (also while settling)
            self.sim.crash_phases[phase] = self.sim.crash_phases.get(phase, 0) + 1
            raise Crash(phase)
        if self.budget is not None:
            if self.budget <= 0:
                self.sim.crash_phases[phase] = self.sim.crash_phases.get(phase, 0) + 1
                raise Crash(phase)
            self.budget -= 1

    def crash(self):
        self.pending = []
        self.d = None                                         # derived state is rebuilt from the log on disk

    # ---- log
    def derived(self):
        if self.d is None:
            self.d = Derived()
            self.ingest()
        return self.d

    def ingest(self):
        d = self.d if self.d is not None else self.derived()
        for rep in self.sim.names:
            while True:
                n = d.applied.get(rep, 0) + 1
                p = f"plainkeep/log/{rep}/{n:05d}.seg"
                t = self.files.get(p)
                if t is None:
                    break
                seg = json.loads(t)
                if seg["prev"] != d.applied_hash.get(rep, ""):
                    self.sim.stats["chain_breaks"] += 1
                    break
                for op in seg["ops"]:
                    d.apply(op)
                d.applied[rep], d.applied_hash[rep] = n, sha(t)

    def emit(self, op):
        op = dict(op, by=self.name)
        self.derived().apply(op)
        self.pending.append(op)

    def flush(self):
        self.cp("flush")
        if not self.pending:
            return
        self.dev["segn"] += 1
        n = self.dev["segn"]
        t = json.dumps({"prev": self.dev["prev"], "ops": self.pending}, sort_keys=True)
        self.files[f"plainkeep/log/{self.name}/{n:05d}.seg"] = t
        self.dev["prev"] = sha(t)
        self.pending = []
        d = self.derived()
        if d.applied.get(self.name, 0) == n - 1:
            d.applied[self.name], d.applied_hash[self.name] = n, sha(t)

    # ---- projections and epochs
    def trs_of(self, fam):
        return [t for t in self.derived().trs.values() if t["fam"] == fam]

    def proj(self, fam):
        p = self.sim.initial[fam]
        for t in self.trs_of(fam):
            if self.dev["active"].get(t["T"]) and t["T"] not in self.dev["deactivated"]:
                p = t["to"]                                    # local, durable state decides; not what the log says
        return p

    def epoch(self, fam):
        """The epoch whose operations this replica applies to `fam` now. After an abort it accepts both,
        because operations made under the aborted epoch are late edits imported back."""
        e = 0
        if "fence" in self.sim.ablate:
            return 99
        for t in self.trs_of(fam):
            if (self.dev["active"].get(t["T"]) and t["T"] not in self.dev["deactivated"]) or t["T"] in self.dev["abort_done"]:
                e = max(e, t["epoch_to"])
        return e

    def links(self):
        """Union-find over values that are the same value in two encodings (vmap, imports)."""
        d = self.derived()
        par = {}

        def f(x):
            while par.get(x, x) != x:
                x = par[x]
            return x

        for t in d.trs.values():
            for a, b in t.get("vmap", {}).items():
                par[f(a)] = f(b)
        for T, m in d.imps.items():
            for a, b in m.items():
                par[f(a)] = f(b)
        return f

    def tombed(self, v, fam, f=None, present=None):
        """A value is dead when an operation this replica applies (epoch fence) superseded or deleted it.
        A late operation (older epoch than the projection served) supersedes only once its own value has
        been imported into that projection: its tombstone and its import take effect together."""
        d = self.derived()
        e = self.epoch(fam)
        f = f or self.links()
        r = f(v)
        for x, ep in d.tombs.items():
            if ep > e or f(x) != r:
                continue
            for oep, add in d.tomb_by.get(x, ()):
                if oep > e:
                    continue
                if add is None or oep >= e or "late-tomb" in self.sim.ablate:
                    return True
                if present is None:
                    present = self.present_classes(fam, f)
                if f(add) in present:
                    return True
        return False

    def present_classes(self, fam, f):
        pr = self.proj(fam)
        if pr[0] == "rows":
            return {f(v) for v, a in self.derived().adds.items() if a["fam"] == fam} | \
                   {f(v) for st in self.derived().stage.values() for v in st}
        return {f(vh(x)) for p, x, rec in self.recfiles() if p.startswith(pr[1] + "/")}

    # ---- what a file is, on this replica now
    def role(self, path, rec):
        i, typ, _ = rec
        fam = FAM.get(typ)
        if fam is None:
            return "misplaced"
        folder = path.split("/")[0]
        pr = self.proj(fam)
        if pr[0] == "files" and folder == pr[1] and typ == pr[2]:
            return "record"
        d = self.derived()
        for t in self.trs_of(fam):
            fr, to = t["from"], t["to"]
            aborted = t["T"] in d.abort
            if fr[0] == "files" and folder == fr[1] and typ == fr[2]:
                return "old"
            if to[0] == "files" and folder == to[1] and typ == to[2]:
                return "aborted-object" if aborted else "staged"
        return "misplaced"

    def recfiles(self):
        out = []
        for p, t in sorted(self.files.items()):
            if p.startswith("plainkeep/") or p.startswith("types/"):
                continue
            rec = parse(t)
            if rec:
                out.append((p, t, rec))
        return out

    def rows_live(self, fam, f=None):
        d = self.derived()
        f = f or self.links()
        out = {}
        for v, a in d.adds.items():
            if a["fam"] == fam and not self.tombed(v, fam, f):
                out.setdefault(a["id"], {})[v] = a["text"]
        for t in self.trs_of(fam):
            if t["kind"] == "f2r" and self.dev["active"].get(t["T"]) and t["T"] not in self.dev["deactivated"]:
                for v, text in d.stage.get(t["T"], {}).items():
                    if not self.tombed(v, fam, f):
                        out.setdefault(parse(text)[0], {})[v] = text
        return out

    def view(self):
        """id -> {'src': set of authorities, 'vals': {vh: text}, 'main': text}"""
        out = {}
        f = self.links()
        for p, t, rec in self.recfiles():
            if self.role(p, rec) != "record":
                continue
            v = vh(t)
            if self.tombed(v, FAM[rec[1]], f):
                continue
            e = out.setdefault(rec[0], {"src": set(), "vals": {}, "main": None, "fam": FAM[rec[1]]})
            e["src"].add(p.split("/")[0])
            e["vals"][v] = t
            if p == f"{p.split('/')[0]}/{rec[0]}.md":
                e["main"] = t
        for fam in ("task", "map", "note"):
            if self.proj(fam)[0] == "rows":
                for i, vals in self.rows_live(fam, f).items():
                    e = out.setdefault(i, {"src": set(), "vals": {}, "main": None, "fam": fam})
                    e["src"].add("rows")
                    e["vals"].update(vals)
        for e in out.values():
            if e["main"] is None:
                e["main"] = e["vals"][max(e["vals"])]
        return out

    # ---- user actions (the human or an agent, through the engine's view)
    def u_edit(self, i, tok):
        v = self.view().get(i)
        if not v:
            return False
        fam = v["fam"]
        pr = self.proj(fam)
        new = v["main"] + f" {tok}"
        if pr[0] == "files":
            self.files[f"{pr[1]}/{i}.md"] = new
        else:
            self.emit({"k": "put", "id": i, "fam": fam, "add": new, "rm": [vh(v["main"])], "ep": self.epoch(fam)})
            self.flush()                                       # a user write commits with its log segment
        return True

    def u_create(self, i, fam, tok):
        pr = self.proj(fam)
        typ = pr[2] if pr[0] == "files" else pr[1]
        text = mk(i, typ, f"new {tok}")
        if pr[0] == "files":
            if f"{pr[1]}/{i}.md" in self.files:
                return False
            self.files[f"{pr[1]}/{i}.md"] = text
        else:
            self.emit({"k": "put", "id": i, "fam": fam, "add": text, "rm": [], "ep": self.epoch(fam)})
            self.flush()
        return True

    def u_delete(self, i):
        v = self.view().get(i)
        if not v:
            return None
        fam = v["fam"]
        self.emit({"k": "del", "id": i, "fam": fam, "rm": sorted(v["vals"]), "ep": self.epoch(fam), "origin": "user"})
        pr = self.proj(fam)
        if pr[0] == "files":
            for p, t, rec in self.recfiles():
                if rec[0] == i and self.role(p, rec) == "record":
                    self.take_custody(p, t)
        self.flush()
        return set().union(*(tokens(t) for t in v["vals"].values()))

    def u_finder_delete(self, i):
        v = self.view().get(i)
        if not v:
            return None
        pr = self.proj(v["fam"])
        p = f"{pr[1]}/{i}.md" if pr[0] == "files" else None
        if p and p in self.files and self.role(p, parse(self.files[p])) == "record":
            t = self.files.pop(p)
            return tokens(t)
        return None

    def u_held_write(self, tok):
        """A stale editor writes into an old-projection file after this replica activated."""
        for p, t, rec in self.recfiles():
            if self.role(p, rec) == "old":
                self.files[p] = t + f" {tok}"
                return rec[0]
        return None

    def u_custody_write(self, tok):
        """A held descriptor writes into a file the engine already moved into custody."""
        for k in sorted(self.dev["custody"]):
            it = self.dev["custody"][k]
            if parse(it["text"]):
                it["text"] = it["text"] + f" {tok}"
                return parse(it["text"])[0]
        return None

    # ---- custody (R2)
    def take_custody(self, p, t):
        self.dev["tick"] += 0
        key = f"{self.dev['tick']}:{p}:{vh(t)}"
        self.dev["custody"][key] = {"path": p, "text": t, "expected": vh(t), "at": self.dev["tick"]}
        self.files.pop(p, None)

    def custody_watch(self):
        for k in sorted(self.dev["custody"]):
            it = self.dev["custody"][k]
            if vh(it["text"]) != it["expected"]:
                self.cp("custody-import")
                self.import_candidate(it["path"], it["text"])
                it["expected"] = vh(it["text"])
                it["at"] = self.dev["tick"]
            elif self.dev["tick"] - it["at"] >= CUSTODY_RETAIN and not self.pending:
                del self.dev["custody"][k]

    def import_candidate(self, path, text):
        """Bytes a held descriptor wrote after custody: a candidate in the record's current authority."""
        rec = parse(text)
        if not rec:
            return
        i, typ, _ = rec
        fam = FAM[typ]
        d = self.derived()
        for t in self.trs_of(fam):                            # through the mapping when it came from an old projection
            if t["kind"] == "rename" and typ == t["from"][2] and t["T"] not in d.abort and self.dev["active"].get(t["T"]):
                text = rn_fwd(text)
            if t["kind"] == "rename" and typ == t["to"][2] and t["T"] in d.abort:
                text = rn_rev(text)
        pr = self.proj(fam)
        if pr[0] == "rows":
            self.emit({"k": "put", "id": i, "fam": fam, "add": text, "rm": [], "ep": self.epoch(fam), "late": "custody"})
        else:
            sp = f"{pr[1]}/{i}--conflict-{vh(text)}.md"
            if not any(vh(x) == vh(text) for x in self.files.values()):
                self.files[sp] = mk(i, pr[2], parse(text)[2])

    # ---- the engine's turn
    def tick(self, budget=None):
        if getattr(self, "legacy", False):
            return                                             # an old app: edits files, runs no engine, never acks
        self.budget = budget
        self.in_tick = True
        try:
            self.dev["tick"] += 1
            self.cp("ingest")
            self.ingest()
            self.custody_watch()
            for T in sorted(self.derived().trs):
                self.step_transition(T)
            self.coord_step()
            self.apply_tombs()
            self.absence_scan()
            self.flush()
        except Crash:
            self.crash()
            self.sim.stats["crashes"] += 1
        finally:
            self.budget = None
            self.in_tick = False

    # ---- coordinator
    def plan(self, kind, fam, T):
        """Phase 1. Checks every source and destination locally; a destination that exists is a refusal."""
        v = self.view()
        pr = self.proj(fam)
        recs = [(p, t, rec) for p, t, rec in self.recfiles() if FAM.get(rec[1]) == fam and self.role(p, rec) == "record"]
        if kind == "f2r":
            src = {p: vh(t) for p, t, rec in recs}
            texts = {p: t for p, t, rec in recs}
            occupied = [i for i in {rec[0] for _, _, rec in recs} if i in self.rows_live(fam)]
            to = ("rows", "task")
            inv = {vh(t): [rec[0], t] for p, t, rec in recs}
            plan = {"src": src, "inv": inv, "vmap": {}, "to": to}
        elif kind == "r2f":
            rows = self.rows_live(fam)
            inv, occupied = {}, []
            for i, vals in sorted(rows.items()):
                main = max(vals)
                for v, t in vals.items():
                    p = f"tasks/{i}.md" if v == main else f"tasks/{i}--conflict-{v}.md"
                    if p in self.files:
                        occupied.append(p)
                    inv[p] = [i, v, t]
            plan = {"src": {i: sorted(vals) for i, vals in rows.items()}, "inv": inv, "vmap": {},
                    "to": ("files", "tasks", "task")}
        else:
            inv, vmap, src, occupied = {}, {}, {}, []
            for p, t, rec in recs:
                n = rn_fwd(t)
                np_ = f"hubs/{rec[0]}.md" if p == f"maps/{rec[0]}.md" else f"hubs/{rec[0]}--conflict-{vh(n)}.md"
                if np_ in self.files:
                    occupied.append(np_)
                inv[np_] = [rec[0], vh(n), n]
                vmap[vh(t)] = vh(n)
                src[p] = vh(t)
            plan = {"src": src, "inv": inv, "vmap": vmap, "to": ("files", "hubs", "hub")}
        if occupied:
            raise Refused(occupied)
        op = {"k": "tr", "T": T, "fam": fam, "kind": kind, "from": list(pr), "to": list(plan["to"]),
              "epoch_from": 0, "epoch_to": 1, "src": plan["src"], "vmap": plan["vmap"], "members": list(MEMBERS),
              "coord": self.name,
              "inv": ({v: x[0] for v, x in plan["inv"].items()} if kind == "f2r"
                      else {p: [x[0], x[1]] for p, x in plan["inv"].items()})}
        op["to"], op["from"] = tuple(op["to"]), tuple(op["from"])
        self.dev["coord"][T] = {"op": op, "objects": plan["inv"], "abort": False}
        return op

    def coord_step(self):
        d = self.derived()
        for T, c in sorted(self.dev["coord"].items()):
            op = c["op"]
            if T not in d.trs:
                self.cp("plan-publish")
                self.emit({k: (list(v) if isinstance(v, tuple) else v) for k, v in op.items() if k != "by"})
                d.trs[T]["from"], d.trs[T]["to"] = tuple(d.trs[T]["from"]), tuple(d.trs[T]["to"])
                self.flush()
            if T not in d.abort:
                n = 0
                for key, x in sorted(c["objects"].items()):
                    if op["kind"] == "f2r":
                        if key not in d.stage.get(T, {}):
                            self.cp("stage")
                            self.emit({"k": "stage", "T": T, "id": x[0], "text": x[1]})
                            n += 1
                            if n % 2 == 0:
                                self.flush()                   # stage spreads over several segments
                    else:
                        cur = self.files.get(key)
                        if cur is None and not self.dev["active"].get(T):
                            self.cp("stage")
                            self.files[key] = x[2]             # no-replace: only where nothing is
                        elif cur is not None and parse(cur) and parse(cur)[0] != x[0]:
                            c["abort"] = True                   # occupied after the plan: contested
                self.flush()
            acks = d.acks.get(T, set())
            if T not in d.abort and T not in d.retire:
                if c["abort"]:
                    self.cp("abort")
                    self.emit({"k": "abort", "T": T})
                elif (set(op["members"]) <= acks or "acks" in self.sim.ablate) and self.dev["active"].get(T):
                    self.cp("retire-decide")
                    self.emit({"k": "retire", "T": T})
            if T in d.abort and T not in d.abort_retire and set(op["members"]) <= d.abort_acks.get(T, set()):
                self.emit({"k": "abort-retire", "T": T})

    # ---- per transition
    def inventory_ready(self, t):
        d = self.derived()
        f = self.links()
        if t["kind"] == "f2r":
            have = d.stage.get(t["T"], {})
            return all(v in have or self.tombed(v, t["fam"], f) for v in t["inv"])
        strict = self.sim.strict_inventory
        byid = {}
        for p, x, rec in self.recfiles():
            byid.setdefault(rec[0], []).append((p, vh(x)))
        for p, (i, v) in t["inv"].items():
            here = self.files.get(p)
            if here is not None and vh(here) == v:
                continue
            if any(vv == v for _, vv in byid.get(i, [])):
                continue
            if not strict and any(pp.startswith(t["to"][1] + "/") for pp, _ in byid.get(i, [])):
                continue                                       # arrived already superseded by a later edit
            if self.tombed(v, t["fam"], f):
                continue
            if any(x["id"] == i and x["ep"] >= t["epoch_to"] for x in d.dels):
                continue                                       # deleted by a replica that had activated
            return False
        return True

    def step_transition(self, T):
        d = self.derived()
        t = d.trs[T]
        if T in d.abort:
            if T not in self.dev["abort_done"]:
                self.reverse_import(t)                         # values of the aborted epoch go back first ...
                self.flush()
                self.cp("deactivate")                          # ... then the authority flips back (one durable step)
                self.dev["abort_done"].add(T)
                if self.dev["active"].get(T):
                    self.dev["deactivated"].add(T)
                self.seed_seen()
            self.reverse_import(t)                             # and keeps importing whatever arrives late
            if self.name not in d.abort_acks.get(T, set()):
                self.flush()
                self.cp("abort-ack")
                self.emit({"k": "abort-ack", "T": T})
            if T in d.abort_retire:
                self.flush()
                self.remove_side(t, "to")
            return
        if not self.dev["active"].get(T):
            if not self.inventory_ready(t):
                return
            self.late_import(t)                                # late values are in the new projection before it is served
            self.flush()
            self.cp("activate")
            self.dev["active"][T] = True
            self.seed_seen()                                   # same durable step: the new projection is observed from now
        if self.name not in d.acks.get(T, set()):
            self.cp("ack")
            self.emit({"k": "ack", "T": T})
        self.late_import(t)
        if t["kind"] == "rename":
            self.inplace(rn_fwd, "[[maps/")
        if T in d.retire:
            self.flush()                                       # imports are durable before anything moves
            self.remove_side(t, "from")
            self.dev["retired"].add(T)

    def seed_seen(self):
        for p, x, rec in self.recfiles():
            if self.role(p, rec) == "record":
                self.dev["seen"][p] = (rec[0], vh(x))

    def seen_import(self, key, v, folder, i, nv, logged):
        """True when this import needs no placement here: its bytes are present (remembered durably), or
        it was logged and this replica already saw it placed once (a later overwrite superseded it)."""
        seen = self.dev.setdefault("seen_imports", set())
        if self.present_in(folder, i, nv):
            seen.add((key, v))
            return True
        return v in logged and (key, v) in seen

    def present_in(self, folder, i, v):
        return any(vh(t) == v for p, t, rec in self.recfiles() if p.startswith(folder + "/") and rec[0] == i)

    def place(self, folder, typ, i, text, base):
        """Write a candidate into a files projection: replace the main file only if it still holds the
        candidate's base, otherwise a PKF sibling. Never an overwrite of an unseen value."""
        main = f"{folder}/{i}.md"
        cur = self.files.get(main)
        if cur is None:
            self.files[main] = text
        elif vh(cur) in base:
            self.take_custody(main, cur)
            self.files[main] = text
        elif vh(cur) != vh(text):
            sp = f"{folder}/{i}--conflict-{vh(text)}.md"
            if sp not in self.files:
                self.files[sp] = text

    def late_import(self, t):
        d = self.derived()
        f = self.links()
        T, fam = t["T"], t["fam"]
        if t["kind"] == "f2r":
            for p, x, rec in self.recfiles():
                if not p.startswith("tasks/") or rec[1] != "task":
                    continue
                v = vh(x)
                if v in t["inv"] or v in d.adds or self.tombed(v, fam, f):
                    continue
                self.cp("late-import")
                # carrier-delivered bytes have no knowable base: the path's plan-time value may be a concurrent
                # version the carrier moved to a conflict copy. A pure candidate supersedes nothing.
                base = t["src"].get(p) if self.sim.path_base else None
                self.emit({"k": "put", "id": rec[0], "fam": fam, "add": x, "rm": [base] if base else [], "ep": 1,
                           "late": T})
                self.sim.stats["late_imports"] += 1
        elif t["kind"] == "rename":
            imps = d.imps.get(T, {})
            for p, x, rec in self.recfiles():
                if not p.startswith("maps/") or rec[1] != "map":
                    continue
                v = vh(x)
                n = rn_fwd(x)
                # an import another replica logged still has to be placed here if its bytes have not arrived:
                # the log record dedupes the decision, not the placement (else the record vanishes meanwhile)
                if v in t["vmap"] or self.tombed(v, fam, f) or self.seen_import(T, v, "hubs", rec[0], vh(n), imps):
                    continue
                self.cp("late-import")
                base = t["vmap"].get(t["src"].get(p)) if self.sim.path_base else None
                self.place("hubs", "hub", rec[0], n, {base} if base else set())
                if v not in imps:
                    self.emit({"k": "imp", "T": T, "old": v, "new": vh(n)})
                self.sim.stats["late_imports"] += 1
        else:  # r2f: row values made under the old epoch
            imps = d.imps.get(T, {})
            srcv = {v for vs in t["src"].values() for v in vs}
            for v, a in sorted(d.adds.items()):
                if a["fam"] != fam or v in srcv or self.tombed(v, fam, f) or self.seen_import(T, v, "tasks", a["id"], v, imps):
                    continue
                self.cp("late-import")
                self.place("tasks", "task", a["id"], a["text"], a["rm"])
                if v not in imps:
                    self.emit({"k": "imp", "T": T, "old": v, "new": v})
                self.sim.stats["late_imports"] += 1

    def reverse_import(self, t):
        """After an abort, values made under the aborted epoch go back through the reverse mapping."""
        d = self.derived()
        f = self.links()
        T, fam = t["T"], t["fam"]
        rimps = d.imps.get(T + "/rev", {})
        if t["kind"] == "f2r":
            for v, a in sorted(d.adds.items()):
                if a["fam"] != fam or a.get("late") == T or self.tombed(v, fam, f) \
                        or self.seen_import(T + "/rev", v, "tasks", a["id"], v, rimps):
                    continue
                if a["ep"] < 1 and a.get("late") is None:
                    continue
                self.cp("reverse-import")
                self.place("tasks", "task", a["id"], a["text"], a["rm"])
                if v not in rimps:
                    self.emit({"k": "imp", "T": T + "/rev", "old": v, "new": v})
        elif t["kind"] == "rename":
            inv_new = {x[1] for x in t["inv"].values()}
            back = {b: a for a, b in t["vmap"].items()}
            fimps = d.imps.get(T, {})
            for p, x, rec in self.recfiles():
                if not p.startswith("hubs/") or rec[1] != "hub":
                    continue
                v = vh(x)
                o = rn_rev(x)
                if v in inv_new or v in fimps.values() or self.tombed(v, fam, f) \
                        or self.seen_import(T + "/rev", v, "maps", rec[0], vh(o), rimps):
                    continue
                self.cp("reverse-import")
                base = back.get(t["inv"].get(p, [None, None])[1]) if self.sim.path_base else None
                self.place("maps", "map", rec[0], o, {base} if base else set())
                if v not in rimps:
                    self.emit({"k": "imp", "T": T + "/rev", "old": v, "new": vh(o)})
            self.inplace(rn_rev, "[[hubs/")
        else:
            inv_v = {x[1] for x in t["inv"].values()}
            for p, x, rec in self.recfiles():
                if not p.startswith("tasks/") or rec[1] != "task":
                    continue
                v = vh(x)
                if v in inv_v or v in d.adds or v in rimps or self.tombed(v, fam, f):
                    continue
                self.cp("reverse-import")
                base = t["inv"].get(p, [None, None])[1] if self.sim.path_base else None
                self.emit({"k": "put", "id": rec[0], "fam": fam, "add": x, "rm": [base] if base else [], "ep": 1,
                           "late": T + "/rev"})

    def inplace(self, fn, marker):
        for p, x, rec in self.recfiles():
            if rec[1] == "note" and marker in x and self.role(p, rec) == "record":
                self.cp("inplace")
                self.take_custody(p, x)
                self.files[p] = fn(x)

    def remove_side(self, t, side):
        """Projection removal: listed in the transition, so no replica reads it as a delete. Custody."""
        pr = t[side]
        if pr[0] != "files":
            return
        for p, x, rec in self.recfiles():
            if p.startswith(pr[1] + "/") and rec[1] == pr[2]:
                if side == "from" and self.role(p, rec) != "old":
                    continue
                self.cp("retire-remove" if side == "from" else "abort-remove")
                self.take_custody(p, x)
                self.sim.stats["projection_removals"] += 1

    # ---- reconcile
    def apply_tombs(self):
        f = self.links()
        mains = {}
        for p, x, rec in self.recfiles():
            if p == f"{p.split('/')[0]}/{rec[0]}.md":
                mains[(p.split("/")[0], rec[0])] = vh(x)
        for p, x, rec in self.recfiles():                     # a conflict copy identical to its main is redundant
            if p != f"{p.split('/')[0]}/{rec[0]}.md" and mains.get((p.split("/")[0], rec[0])) == vh(x) \
                    and self.role(p, rec) == "record":
                self.cp("fold-copy")
                self.take_custody(p, x)
        for p, x, rec in self.recfiles():
            if self.role(p, rec) == "record" and self.tombed(vh(x), FAM[rec[1]], f):
                self.cp("tomb-remove")
                self.take_custody(p, x)

    def listed_paths(self):
        """Paths a known transition lists as its projection: sources it retires, objects it creates."""
        out, d = set(), self.derived()
        if "listed" in self.sim.ablate:
            return out
        for t in d.trs.values():
            T = t["T"]
            if t["from"][0] == "files" and self.dev["active"].get(T) and T not in self.dev["deactivated"] \
                    and T not in d.abort:
                out |= set(t["src"])                          # the old projection, once this replica serves the new one
            if t["to"][0] == "files" and T in d.abort:
                out |= set(t["inv"])                          # objects of an aborted transition
        return out

    def absence_scan(self):
        """R1: absence is an observation. It becomes a delete only for an id missing from the complete
        inventory (no record file anywhere, no live row), on a path no transition lists, settled over
        SETTLE scans, and not part of a mass absence."""
        self.cp("absence")
        cur = {}
        for p, x, rec in self.recfiles():
            if self.role(p, rec) == "record":
                cur[p] = (rec[0], vh(x))
        seen, absent = self.dev["seen"], self.dev["absent"]
        cands = []
        view = self.view()
        listed = self.listed_paths()
        for p, (i, v) in sorted(seen.items()):
            if p in cur:
                continue
            if i in view or p in listed:
                seen.pop(p)
                absent.pop(p, None)
                continue
            absent[p] = absent.get(p, 0) + 1
            if absent[p] >= SETTLE:
                cands.append(p)
        if len(cands) > MASS:
            self.dev["review"].append(("mass-absence", len(cands)))
            for p in cands:
                seen.pop(p)
                absent.pop(p, None)
        else:
            for p in cands:
                i, v = seen.pop(p)
                absent.pop(p, None)
                fam = self.sim.fam_of_id(i)
                self.emit({"k": "del", "id": i, "fam": fam, "rm": [v], "ep": self.epoch(fam), "origin": "absence"})
                self.sim.absence_dels.append((self.name, i))
        for p, iv in cur.items():
            seen[p] = iv
            absent.pop(p, None)


# =========================================================================== the 0.6 rules
class Replica06(Replica):
    """PKF 0.6 as written: the relocation generation is local (pkf_meta); peers learn storage from the
    contract mirror (types/<type>.md, carried); the scan records a delete for every missing file
    (18.1); a file whose content hash a delete named is not resurrected (18.4); a file of a table type
    is adopted into rows by the next reconcile (core 8). A rename is migrate.apply: move, rewrite, unlink."""
    engine = "06"

    def proj(self, fam):
        if fam == "task":
            t = self.files.get("types/task.md", "")
            return ("rows", "task") if "storage: table" in t else ("files", "tasks", "task")
        if fam == "map":
            return ("files", "hubs", "hub") if "types/hub.md" in self.files else ("files", "maps", "map")
        return ("files", "notes", "note")

    def epoch(self, fam):
        return 0

    def tombed(self, v, fam, f=None):
        return v in self.derived().tombs

    def role(self, path, rec):
        fam = FAM.get(rec[1])
        if fam is None or rec[1] == "map" and "types/hub.md" in self.files:
            return "record"                                   # every Markdown file with an id is a record to the scan
        pr = self.proj(fam)
        if pr[0] == "rows":
            return "adopt"
        return "record"

    def view(self):
        out = {}
        for p, t, rec in self.recfiles():
            r = self.role(p, rec)
            if r not in ("record", "adopt"):
                continue
            v = vh(t)
            if v in self.derived().tombs:
                continue
            fam = FAM.get(rec[1], "map")
            e = out.setdefault(rec[0], {"src": set(), "vals": {}, "main": None, "fam": fam})
            e["src"].add(p.split("/")[0])
            e["vals"][v] = t
            if p == f"{p.split('/')[0]}/{rec[0]}.md" and e["main"] is None:
                e["main"] = t
        for fam in ("task",):
            if self.proj(fam)[0] == "rows":
                for i, vals in self.rows_live(fam).items():
                    e = out.setdefault(i, {"src": set(), "vals": {}, "main": None, "fam": fam})
                    e["src"].add("rows")
                    e["vals"].update(vals)
        for e in out.values():
            if e["main"] is None:
                e["main"] = e["vals"][max(e["vals"])]
        return out

    def rows_live(self, fam, f=None):
        d = self.derived()
        out = {}
        for v, a in d.adds.items():
            if a["fam"] == fam and v not in d.tombs:
                out.setdefault(a["id"], {})[v] = a["text"]
        return out

    def u_edit(self, i, tok):
        v = self.view().get(i)
        if not v:
            return False
        main = v["main"]
        rec = parse(main)
        new = main + f" {tok}"
        for p, t, r in self.recfiles():
            if t == main:
                self.files[p] = new
                return True
        self.emit({"k": "put", "id": i, "fam": v["fam"], "add": new, "rm": [vh(main)], "ep": 0})
        return True

    def u_held_write(self, tok):
        return None

    def tick(self, budget=None):
        self.budget = None
        self.dev["tick"] += 1
        self.ingest()
        d = self.derived()
        seen = self.dev["seen"]
        cur = {}
        for p, t, rec in self.recfiles():
            v = vh(t)
            if v in d.tombs and (p, v) not in self.dev.setdefault("written", set()):  # 18.4: not resurrected
                self.take_custody(p, t)
                self.sim.stats["trashed_06"] += 1
                continue
            if self.role(p, rec) == "adopt":                   # core 8: adopted into the new encoding
                live = self.rows_live("task").get(rec[0], {})
                self.emit({"k": "put", "id": rec[0], "fam": "task", "add": t, "rm": sorted(live), "ep": 0})
                self.take_custody(p, t)
                continue
            cur[p] = (rec[0], v)
        for p, (i, v) in sorted(seen.items()):                 # 18.1: every missing file is a deletion
            if p not in cur:
                seen.pop(p)
                fam = self.sim.fam_of_id(i)
                self.emit({"k": "del", "id": i, "fam": fam, "rm": [v], "ep": 0, "origin": "absence"})
                self.sim.absence_dels.append((self.name, i))
        seen.update(cur)
        self.flush()

    def plan(self, kind, fam, T):
        """0.6 relocation / migration on this replica: stage, verify, publish, all local."""
        recs = [(p, t, rec) for p, t, rec in self.recfiles() if FAM.get(rec[1]) == fam]
        if kind == "f2r":
            for p, t, rec in recs:
                self.emit({"k": "put", "id": rec[0], "fam": fam, "add": t, "rm": [], "ep": 0})
            self.files["types/task.md"] = "storage: table\n"
            for p, t, rec in recs:
                self.files.pop(p)                              # publish deletes the sources
                self.dev["seen"].pop(p, None)
        elif kind == "r2f":
            for i, vals in sorted(self.rows_live(fam).items()):
                main = max(vals)
                self.files[f"tasks/{i}.md"] = vals[main]
                self.dev.setdefault("written", set()).add((f"tasks/{i}.md", main))
                self.emit({"k": "del", "id": i, "fam": fam, "rm": sorted(vals), "ep": 0, "origin": "relocation"})
            self.files["types/task.md"] = "storage: files\n"
        else:
            for p, t, rec in recs:
                self.files[f"hubs/{rec[0]}.md"] = rn_fwd(t)
                self.files.pop(p)
                self.dev["seen"].pop(p, None)
            for p, t, rec in self.recfiles():
                if rec[1] == "note" and "[[maps/" in t:
                    self.files[p] = rn_fwd(t)
            self.files.pop("types/map.md", None)
            self.files["types/hub.md"] = "name: hub\nfolder: hubs\n"
        self.flush()
        return {"T": T}

    def coord_step(self):
        pass


# =========================================================================== simulation
class Sim:
    def __init__(self, seed, kind="f2r", engine="r3", carrier="syncthing", strict_inventory=False,
                 n_tasks=5, n_maps=3, n_notes=3, path_base=False):
        self.rng = random.Random(seed)
        self.path_base = path_base
        self.ablate = set()                                     # rules switched off to show they are needed
        self.target = None                                      # [phase, crashes left]                             # R3 as first written: a late file edit's base = its path's plan-time value
        self.seed, self.kind = seed, kind
        self.names = list(MEMBERS)
        self.strict_inventory = strict_inventory
        self.stats = {"chain_breaks": 0, "crashes": 0, "late_imports": 0, "projection_removals": 0, "trashed_06": 0}
        self.crash_phases = {}
        self.absence_dels = []
        self.user_deleted = set()                              # ids a user deleted (explicitly or in Finder)
        self.deletable = set()                                 # tokens a user delete saw
        self.tok_id = {}                                       # token -> record id it was written to
        self.tok_n = 0
        self.next_id = 0
        self.initial = {"task": ("rows", "task") if kind == "r2f" else ("files", "tasks", "task"),
                        "map": ("files", "maps", "map"), "note": ("files", "notes", "note")}
        cls = Replica06 if engine == "06" else Replica
        self.reps = {n: cls(n, self) for n in self.names}
        self.carrier = Carrier(self, carrier)
        files = {}
        genesis = []
        for k in range(1, n_tasks + 1):
            i = f"t{k}"
            text = mk(i, "task", f"task {k} {self.tok(i, 'c')}")
            if kind == "r2f":
                genesis.append({"k": "put", "id": i, "fam": "task", "add": text, "rm": [], "ep": 0, "by": "genesis"})
            else:
                files[f"tasks/{i}.md"] = text
        for k in range(1, n_maps + 1):
            files[f"maps/m{k}.md"] = mk(f"m{k}", "map", f"map {k} {self.tok(f'm{k}', 'c')}")
        for k in range(1, n_notes + 1):
            files[f"notes/n{k}.md"] = mk(f"n{k}", "note", f"see [[maps/m{1 + (k - 1) % n_maps}]] {self.tok(f'n{k}', 'c')}")
        files["types/task.md"] = "storage: table\n" if kind == "r2f" else "storage: files\n"
        files["types/map.md"] = "name: map\nfolder: maps\n"
        if genesis:
            files["plainkeep/log/laptop/00001.seg"] = json.dumps({"prev": "", "ops": genesis}, sort_keys=True)
        for R in self.reps.values():
            R.files = dict(files)
            if genesis:
                R.dev["segn"] = 1 if R.name == "laptop" else 0
                if R.name == "laptop":
                    R.dev["prev"] = sha(files["plainkeep/log/laptop/00001.seg"])
            R.tick()
        self.carrier.seed(files)
        for R in self.reps.values():
            self.carrier.upload(R)
        self.T = None
        self.pre_plan = None
        self.quiet = True
        self.two_auth = 0
        self.refused = 0
        self.vanished = 0
        self.prev_ids = {}

    def newtok(self, kind="e"):
        self.tok_n += 1
        return f"{kind}{self.tok_n}"

    def tok(self, i, kind="e"):
        t = self.newtok(kind)
        self.tok_id[t] = i
        return t

    def fam_of_id(self, i):
        return {"t": "task", "m": "map", "n": "note"}.get(i[0], "task")

    def check_two_auth(self):
        """Also counts records that vanish from a replica's view without any user delete of that id
        (a visibility gap: the record is neither in the old nor in the new projection there)."""
        bad = False
        for R in self.reps.values():
            v = R.view()
            for i, e in v.items():
                if len(e["src"]) > 1:
                    bad = True
            prev = self.prev_ids.get(R.name, set())
            gone = {i for i in prev - set(v) if i not in self.user_deleted}
            self.vanished += len(gone)
            self.prev_ids[R.name] = set(v)
        if bad:
            self.two_auth += 1

    # ---- one random history
    def run(self, steps=60, abort_p=0.25, crash_p=0.05, plan_at=None, quiet_family=False, crash_span=12):
        """quiet_family: users never touch the transitioned family (or the notes a rename rewrites), so an
        aborted transition must leave those folders byte-identical on every replica."""
        rng = self.rng
        self.quiet_mode = quiet_family
        self.crash_span = crash_span
        hands_off = {"task"} if self.kind != "rename" else {"map", "note"}
        lap, phone = self.reps["laptop"], self.reps["phone"]
        if rng.random() < 0.6:
            phone.online = False                               # the offline phone editing through the transition
        plan_at = plan_at if plan_at is not None else rng.randrange(3, steps // 2)
        abort_at = rng.randrange(plan_at + 1, steps) if rng.random() < abort_p and plan_at + 1 < steps else None
        fam = "map" if self.kind == "rename" else "task"
        for s in range(steps):
            if s == plan_at:
                self.do_plan(lap, fam)
            if abort_at is not None and s == abort_at and self.T and self.T in lap.dev["coord"]:
                if self.T not in lap.derived().retire:
                    lap.dev["coord"][self.T]["abort"] = True
            R = self.reps[rng.choice(self.names)]
            a = rng.random()
            if quiet_family and 0.29 <= a < 0.41:
                a = 0.5                                        # no deletes, held writes or custody writes either
            if a < 0.25:
                ids = sorted(i for i in R.view() if not (quiet_family and self.fam_of_id(i) in hands_off))
                if ids:
                    i = rng.choice(ids)
                    if self.T and self.fam_of_id(i) == fam:
                        self.quiet = False
                    t = self.newtok()
                    if R.u_edit(i, t):
                        self.tok_id[t] = i
            elif a < 0.29:
                self.next_id += 1
                f = rng.choice([x for x in ("task", "map", "note") if not (quiet_family and x in hands_off)])
                i = {"task": "t", "map": "m", "note": "n"}[f] + f"x{self.next_id}"
                if self.T and f == fam:
                    self.quiet = False
                t = self.newtok("c")
                if R.u_create(i, f, t):
                    self.tok_id[t] = i
            elif a < 0.32:
                ids = sorted(R.view())
                if ids:
                    i = rng.choice(ids)
                    seen = R.u_delete(i)
                    if seen is not None:
                        self.deletable |= seen
                        self.user_deleted.add(i)
                        if self.T and self.fam_of_id(i) == fam:
                            self.quiet = False
            elif a < 0.34:
                ids = sorted(R.view())
                if ids:
                    i = rng.choice(ids)
                    seen = R.u_finder_delete(i)
                    if seen is not None:
                        self.deletable |= seen
                        self.user_deleted.add(i)
                        if self.T and self.fam_of_id(i) == fam:
                            self.quiet = False
            elif a < 0.39:
                t = self.newtok()
                i = R.u_held_write(t)
                if i:
                    self.tok_id[t] = i
                    self.quiet = False
            elif a < 0.41:
                t = self.newtok()
                i = R.u_custody_write(t)
                if i:
                    self.tok_id[t] = i
                    if self.fam_of_id(i) == fam:
                        self.quiet = False
            elif a < 0.52:
                self.carrier.upload(R)
            elif a < 0.68:
                self.carrier.deliver(R, rng, rng.randrange(1, 6))
            elif a < 0.86:
                R.tick(budget=rng.randrange(0, self.crash_span) if rng.random() < crash_p * 4 else None)
            elif a < 0.90:
                R.online = not R.online
            else:
                R.tick()
            if s % 3 == 0:
                self.check_two_auth()
        return self.settle()

    def do_plan(self, lap, fam):
        T = f"T{self.seed}"
        lap.ingest()
        self.pre_plan = {p: t for p, t in lap.files.items() if not p.startswith("plainkeep/")}
        try:
            lap.plan(self.kind, fam, T)
            self.T = T
        except Refused:
            self.refused += 1

    def settle(self, max_rounds=80):
        for R in self.reps.values():
            R.online = True
        prev, stable = None, 0
        for r in range(max_rounds):
            for R in self.reps.values():
                self.carrier.upload(R)
            for R in self.reps.values():
                self.carrier.flush_all(R)
            for R in self.reps.values():
                R.tick()
                R.tick()
            for R in self.reps.values():
                self.carrier.upload(R)
            for R in self.reps.values():
                self.carrier.flush_all(R)
            self.check_two_auth()
            sig = json.dumps([sorted(R.files.items()) for R in self.reps.values()])
            if sig == prev and all(not q for q in self.carrier.q.values()):
                stable += 1
                if stable >= 3:
                    return r
            else:
                stable = 0
            prev = sig
        return -1

    # ---- invariants
    def check(self):
        out = {}
        views = {n: R.view() for n, R in self.reps.items()}
        canon = {n: {i: sorted(e["vals"]) for i, e in v.items()} for n, v in views.items()}
        out["diverged"] = len({json.dumps(c, sort_keys=True) for c in canon.values()}) > 1
        lost, misdirected = set(), set()
        for n, v in views.items():
            live = {}
            for i, e in v.items():
                for t in e["vals"].values():
                    for tk in tokens(t):
                        live.setdefault(tk, set()).add(i)
            for tk, i in self.tok_id.items():
                if tk not in live and tk not in self.deletable:
                    lost.add(tk)
                elif tk in live and i not in live[tk]:
                    misdirected.add(tk)
        out["lost"] = sorted(lost)
        out["misdirected"] = sorted(misdirected)
        out["false_deletes"] = sorted({i for _, i in self.absence_dels if i not in self.user_deleted})
        out["two_auth"] = self.two_auth
        out["vanished"] = self.vanished
        out["multi_valued"] = sum(1 for e in views["laptop"].values() if len(e["vals"]) > 1)
        d = self.reps["laptop"].derived()
        if self.T:
            out["retired"] = self.T in d.retire
            out["aborted"] = self.T in d.abort
            out["abort_retired"] = self.T in d.abort_retire
            out["activated_all"] = all(R.dev["active"].get(self.T) for R in self.reps.values())
        rb = None
        if self.T and self.T in d.abort and getattr(self, "quiet_mode", False) and self.pre_plan is not None:
            fam_folders = ("maps/", "hubs/", "notes/") if self.kind == "rename" else ("tasks/",)
            want = {p: t for p, t in self.pre_plan.items() if p.startswith(fam_folders)}
            rb = all({p: t for p, t in R.files.items() if p.startswith(fam_folders)} == want for R in self.reps.values())
        out["rollback_identical"] = rb
        return out


def violations(res, settled):
    v = []
    if settled < 0:
        v.append("no-settle")
    if res["diverged"]:
        v.append("diverged")
    if res["lost"]:
        v.append("lost-edit")
    if res["misdirected"]:
        v.append("misdirected-edit")
    if res["false_deletes"]:
        v.append("transition-delete")
    if res["two_auth"]:
        v.append("two-authorities")
    if res.get("rollback_identical") is False:
        v.append("rollback-not-identical")
    return v
