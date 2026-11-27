"""Replication simulation for review2 (D3 files_sync, D4 deletion ledger).

Everything is in memory: a replica has a vault (path -> text, mtime) and device state (.plainkeep/).
A carrier moves vault files between replicas the way real sync services do.
The causal part is derived from proto/kernel/sync.py (dots, observed-remove registers, DotReused):
a record is {dot: text} entries plus tombstoned dots; an edit supersedes only the dots it saw, a
delete removes the dots it saw, so an unseen concurrent edit survives (edit wins).
"""
import difflib
import hashlib
import json
import random
import re


def sha(t):
    return hashlib.sha256(t.encode()).hexdigest()


def h8(t):
    return sha(t)[:8]


# ---------------------------------------------------------------- file format
def mk(i, body, extra=""):
    return f"---\nid: {i}\n{extra}---\n{body}"


def parse(text):
    lines = text.split("\n")
    if lines[0] != "---":
        return None
    try:
        end = lines.index("---", 1)
    except ValueError:
        return None
    hdr = dict(l.split(": ", 1) for l in lines[1:end] if ": " in l)
    if "id" not in hdr:
        return None
    return hdr["id"], "\n".join(lines[end + 1:])


CONFLICT_RES = [re.compile(r"\.sync-conflict-\d{8}-\d{6}-[A-Z0-9]{7}"),
                re.compile(r" \(.*conflicted copy.*\)"),
                re.compile(r" \d+\.md$")]


def is_conflict_name(p):
    return any(r.search(p) for r in CONFLICT_RES)


# ---------------------------------------------------------------- line merge (Obsidian-like)
def _hunks(base, new, src):
    sm = difflib.SequenceMatcher(None, base, new, autojunk=False)
    return [(i1, i2, new[j1:j2], src) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal"]


def _apply(base, start, end, hunks):
    res, p = [], start
    for i1, i2, lines, _ in sorted(hunks):
        res += base[p:i1] + lines
        p = i2
    return res + base[p:end]


def merge3(base, a, b):
    allh = sorted(_hunks(base, a, 0) + _hunks(base, b, 1), key=lambda h: (h[0], h[1], h[3]))
    out, pos, k = [], 0, 0
    while k < len(allh):
        start, end = allh[k][0], allh[k][1]
        cl = [allh[k]]
        k += 1
        while k < len(allh) and allh[k][0] <= end:
            cl.append(allh[k])
            end = max(end, allh[k][1])
            k += 1
        out += base[pos:start]
        ra = _apply(base, start, end, [h for h in cl if h[3] == 0])
        rb = _apply(base, start, end, [h for h in cl if h[3] == 1])
        if not [h for h in cl if h[3] == 1]:
            out += ra
        elif not [h for h in cl if h[3] == 0]:
            out += rb
        elif ra == rb:
            out += ra
        else:
            out += ra + [l for l in rb if l not in ra]
        pos = end
    return out + base[pos:]


def merge_text(base, a, b):
    la, lb = a.split("\n"), b.split("\n")
    if base is None:
        n = 0
        while n < min(len(la), len(lb)) and la[n] == lb[n]:
            n += 1
        lbase = la[:n]
    else:
        lbase = base.split("\n")
    return "\n".join(merge3(lbase, la, lb))


# ---------------------------------------------------------------- causal record (from sync.py, simplified)
class DotReused(Exception):
    pass


class R2:
    """Observed-remove multi-value register: entries {dot: text}, tomb = dots removed by a later op."""

    def __init__(self):
        self.ent, self.tomb = {}, set()

    def apply(self, op):
        self.tomb |= set(op.get("rm", []))
        a = op.get("add")
        if a:
            d, t = a
            if d in self.ent and self.ent[d] != t:
                raise DotReused(d)
            self.ent[d] = t

    def live(self):
        return {d: t for d, t in self.ent.items() if d not in self.tomb}


def materialize(rid, rec):
    """Files one record shows: main = greatest SHA-256 body; others are PKF conflict copies."""
    bodies = sorted(set(rec.live().values()), key=sha)
    if not bodies:
        return {}
    out = {f"{rid}.md": mk(rid, bodies[-1])}
    for b in bodies[:-1]:
        x = h8(b)
        out[f"{rid}--conflict-{x}.md"] = mk(f"{rid}--{x}", b, f"conflict_of: [[{rid}]]\n")
    return out


# ---------------------------------------------------------------- carriers
class Carrier:
    """kind: obsidian | syncthing | icloud | lastmod. scope: path prefix it carries (None = everything)."""

    def __init__(self, kind, sim, scope=None):
        self.kind, self.sim, self.scope = kind, sim, scope
        self.cloud, self.base = {}, {}
        self.stats = {"conflicts": 0, "merged": 0, "conflict_files": 0, "ledger_conflicts": 0}

    def forget(self, rep):
        self.base[rep.name] = {}

    def sync(self, rep):
        base = self.base.setdefault(rep.name, {})
        paths = set(rep.files) | set(self.cloud) | set(base)
        for p in sorted(paths):
            if self.scope and not p.startswith(self.scope):
                continue
            L, C, B = rep.files.get(p), self.cloud.get(p, (None, 0))[0], base.get(p)
            if L == C:
                self._setbase(base, p, L)
            elif L == B:
                self._setlocal(rep, p, C)
                self._setbase(base, p, C)
            elif C == B:
                self._push(rep, p, L)
                self._setbase(base, p, L)
            else:
                self._conflict(rep, base, p, L, C, B)

    @staticmethod
    def _setbase(base, p, t):
        if t is None:
            base.pop(p, None)
        else:
            base[p] = t

    def _setlocal(self, rep, p, t):
        if t is None:
            rep.remove(p)
        else:
            rep.write(p, t, mt=self.cloud[p][1])

    def _push(self, rep, p, t):
        if t is None:
            self.cloud.pop(p, None)
        else:
            self.cloud[p] = (t, rep.mtime.get(p, self.sim.tick()))

    def _put(self, rep, base, p, t):
        rep.write(p, t)
        self.cloud[p] = (t, rep.mtime[p])
        base[p] = t

    def _conflict(self, rep, base, p, L, C, B):
        st = self.stats
        st["conflicts"] += 1
        if p.startswith("plainkeep/ledger/"):
            st["ledger_conflicts"] += 1
        if L is None or C is None:                       # delete vs modify: modify wins everywhere
            self._put(rep, base, p, L if C is None else C)
            return
        lm, cm = rep.mtime.get(p, 0), self.cloud[p][1]
        lwin = (lm, L) > (cm, C)
        win, lose = (L, C) if lwin else (C, L)
        if self.kind == "obsidian" and p.endswith(".md"):
            st["merged"] += 1
            self._put(rep, base, p, merge_text(B, L, C))
        elif self.kind in ("obsidian", "lastmod"):
            self._put(rep, base, p, win)
        else:
            stem, ext = p[:-3], ".md"
            if not p.endswith(".md"):
                self._put(rep, base, p, win)
                return
            if self.kind == "syncthing":
                cp = f"{stem}.sync-conflict-20261127-101500-{h8(lose).upper()[:7]}{ext}"
            else:
                n = 2
                while self.cloud.get(f"{stem} {n}{ext}", (None,))[0] not in (None, lose):
                    n += 1
                cp = f"{stem} {n}{ext}"
            st["conflict_files"] += 1
            self._put(rep, base, p, win)
            self._put(rep, base, cp, lose)


# ---------------------------------------------------------------- replica + engine
class Dev:
    """The .plainkeep/ device state. Lost wholesale by lose_dev()."""

    def __init__(self, session):
        self.session, self.n = session, 0
        self.seen = {}            # carrier mode: path -> (id, hash) last scanned
        self.revs = {}            # id -> set of file-text hashes of every revision known
        self.recs, self.rows = {}, {}
        self.mat = {}             # projected path -> hash (plainkeep/r5 modes)
        self.mat_body = {}        # id -> main body last projected
        self.applied, self.own_segs, self.pending = set(), {}, []
        self.segn = 0
        self.ledger_seen = set()
        self.trash, self.review, self.revived = {}, [], set()
        self.fresh = False
        self.stats = {"dots": 0, "nonuser_dots": 0, "unknown_obs": 0, "echo": 0, "folded": 0,
                      "trashed": 0, "flagged": 0, "dot_reused": 0}


class Replica:
    def __init__(self, name, sim):
        self.name, self.sim = name, sim
        self.files, self.mtime, self.snaps = {}, {}, []
        self.dev = Dev(sim.new_session(name))

    # -- vault io
    def write(self, p, t, mt=None):
        self.files[p] = t
        self.mtime[p] = mt if mt is not None else self.sim.tick()
        self.sim.texts[sha(t)] = t

    def remove(self, p):
        self.files.pop(p, None)
        self.mtime.pop(p, None)

    def dot(self):
        self.dev.n += 1
        return f"{self.dev.session}:{self.dev.n}"

    def lose_dev(self):
        old = self.dev
        self.dev = Dev(self.sim.new_session(self.name))
        self.dev.fresh = True
        return old

    # -- ledger (D4)
    def ledger_lines(self):
        out = set()
        for p, t in self.files.items():
            if p.startswith("plainkeep/ledger/") and p.endswith(".jsonl"):
                out |= {l for l in t.split("\n") if l.strip()}
        return out

    @staticmethod
    def ledger_index(lines):
        idx = {}
        for l in lines:
            try:
                e = json.loads(l)
            except ValueError:
                continue
            idx.setdefault(e["id"], set()).update(e["hashes"])
        return idx

    def ledger_append_line(self, line):
        p = f"plainkeep/ledger/{self.name}.jsonl"
        self.write(p, self.files.get(p, "") + line + "\n")
        self.dev.ledger_seen.add(line)

    def ledger_append(self, rid, hashes):
        line = json.dumps({"id": rid, "dot": self.dot(), "hashes": sorted(hashes), "time": self.sim.t},
                          sort_keys=True)
        self.ledger_append_line(line)

    def heal_ledger(self):
        """A one-writer file can regress (restore, git checkout). Re-publish lines this device or any
        peer has seen that no ledger file carries any more, into OWN file only."""
        lines = self.ledger_lines()
        self.dev.ledger_seen |= lines
        own = f"plainkeep/ledger/{self.name}.jsonl"
        for l in sorted(self.dev.ledger_seen - lines):
            self.ledger_append_line(l)
            self.sim.heals += 1
        return own

    # -- segments
    def ingest(self):
        d, mode = self.dev, self.sim.mode
        for p in sorted(self.files):
            if not p.startswith("plainkeep/sync/") or not p.endswith(".pkj") or p in d.applied:
                continue
            lines = self.files[p].split("\n")
            if lines and lines[-1] == "":
                lines.pop()
            try:
                tr = json.loads(lines[-1])
                body = lines[:-1]
                if tr["count"] != len(body) or tr["sha256"] != sha("\n".join(body)):
                    continue
            except (ValueError, KeyError, IndexError):
                continue                                   # incomplete: ignored until whole
            for l in body:
                self.apply_op(json.loads(l))
            d.applied.add(p)

    def apply_op(self, op):
        d = self.dev
        if op["t"] == "file":
            if self.sim.mode == "carrier":
                return
            store = d.recs
        else:
            store = d.rows
        rec = store.setdefault(op["id"], R2())
        try:
            rec.apply(op)
        except DotReused:
            d.stats["dot_reused"] += 1
        if op.get("add") and op["t"] == "file":
            d.revs.setdefault(op["id"], set()).add(sha(mk(op["id"], op["add"][1])))

    def emit(self, op):
        self.apply_op(op)
        self.dev.pending.append(op)

    def flush(self):
        d = self.dev
        if not d.pending:
            return
        body = [json.dumps(o, sort_keys=True) for o in d.pending]
        txt = "\n".join(body) + "\n" + json.dumps({"count": len(body), "sha256": sha("\n".join(body))}) + "\n"
        d.segn += 1
        p = f"plainkeep/sync/{self.name}/{d.session}.{d.segn}-{h8(txt)}.pkj"
        self.write(p, txt)
        d.own_segs[p] = txt
        d.applied.add(p)
        d.pending = []

    def heal_segments(self):
        for p, t in self.dev.own_segs.items():
            if p not in self.files:
                self.write(p, t)

    # -- local decisions
    def user_row(self, rid, val):
        rec = self.dev.rows.setdefault(rid, R2())
        self.emit({"t": "row", "id": rid, "add": [self.dot(), val], "rm": sorted(rec.live())})

    def user_row_del(self, rid):
        rec = self.dev.rows.get(rid)
        if rec and rec.live():
            self.emit({"t": "row", "id": rid, "rm": sorted(rec.live())})

    def local_write(self, rid, body, based_text):
        d = self.dev
        rec = d.recs.setdefault(rid, R2())
        rm = sorted(x for x, t in rec.live().items() if t == based_text)
        d.stats["dots"] += 1
        if sha(mk(rid, body)) not in self.sim.created:
            d.stats["nonuser_dots"] += 1
            self.sim.nonuser.append((self.name, rid, sha(mk(rid, body))[:8]))
        self.emit({"t": "file", "id": rid, "add": [self.dot(), body], "rm": rm})

    def local_delete(self, rid):
        d = self.dev
        rec = d.recs.get(rid)
        if rec and rec.live():
            self.emit({"t": "file", "id": rid, "rm": sorted(rec.live())})
        if self.sim.ledger_on:
            self.ledger_append(rid, d.revs.get(rid, set()))

    def trash(self, p, i, h, t, kind):
        d = self.dev
        d.trash[(i, h)] = t
        d.review.append((kind, i, h))
        d.stats["trashed"] += 1
        self.remove(p)

    def flag(self, i, h, kind="edited-after-delete"):
        d = self.dev
        d.review.append((kind, i, h))
        d.stats["flagged"] += 1
        d.revived.add(i)

    # -- tick
    def tick(self):
        mode = self.sim.mode
        if self.sim.ledger_on:
            self.heal_ledger()
        self.heal_segments()
        if mode == "carrier":
            self.scan_carrier()
        else:
            self.tick_files()
        self.flush()

    def md_recs(self):
        out = {}
        for p, t in self.files.items():
            if p.startswith("plainkeep/") or not p.endswith(".md"):
                continue
            pr = parse(t)
            if pr:
                out[p] = (pr[0], sha(t), t)
        return out

    # ---- D3 carrier mode: the carrier owns Markdown; the engine observes
    def scan_carrier(self):
        d, sim = self.dev, self.sim
        self.ingest()
        recs = self.md_recs()
        by = {}
        for p, (i, h, t) in recs.items():
            by.setdefault(i, []).append(p)
        for i, ps in sorted(by.items()):                  # fold carrier conflict files
            if len(ps) < 2:
                continue
            mains = [p for p in ps if not is_conflict_name(p)]
            main = min(mains or ps)
            mbody = parse(recs[main][2])[1]
            for p in sorted(ps):
                if p == main:
                    continue
                body = parse(recs[p][2])[1]
                d.revs.setdefault(i, set()).add(recs[p][1])
                if body != mbody:
                    x = h8(body)
                    sp, sid = f"{i}--conflict-{x}.md", f"{i}--{x}"
                    if sp not in self.files:
                        st = mk(sid, body, f"conflict_of: [[{i}]]\n")
                        self.write(sp, st)
                        d.revs.setdefault(sid, set()).add(sha(st))
                        d.seen[sp] = (sid, sha(st))
                self.remove(p)
                d.seen.pop(p, None)
                d.stats["folded"] += 1
        recs = self.md_recs()
        led = self.ledger_index(self.ledger_lines()) if sim.ledger_on else {}
        for p, (i, h, t) in sorted(recs.items()):
            if i in led and i not in d.revived:           # D4
                if h in led[i]:
                    self.trash(p, i, h, t, "restored-old-bytes")
                    d.seen.pop(p, None)
                    continue
                self.flag(i, h)
            if d.seen.get(p) == (i, h):
                continue
            if h in d.revs.get(i, ()):                    # echo: a revision already known
                d.stats["echo"] += 1
            elif not d.fresh:
                d.stats["unknown_obs"] += 1               # observed from outside; no dot, no segment
            d.revs.setdefault(i, set()).add(h)
            d.seen[p] = (i, h)
        cur = {i for (i, _, _) in self.md_recs().values()}
        for p, (i, h) in list(d.seen.items()):
            if p in self.files and parse(self.files[p]):
                continue
            d.seen.pop(p)
            if i in cur or d.fresh or not sim.ledger_on:
                continue
            if i in led and d.revs.get(i, set()) <= led[i]:
                continue
            self.ledger_append(i, d.revs.get(i, {h}) | {h})
            d.revived.discard(i)
        d.fresh = False

    # ---- plainkeep / r5 modes: segments carry file records; the engine projects working files
    def tick_files(self):
        d = self.dev
        if d.fresh:                                       # restored device: replay first, emit nothing
            self.ingest()
            for rid, rec in d.recs.items():
                if rec.live():
                    d.mat_body[rid] = sorted(set(rec.live().values()), key=sha)[-1]
            for p, t in self.desired().items():
                if self.files.get(p) == t:
                    d.mat[p] = sha(t)
                elif p not in self.files and p == f"{p[:-3]}.md" and "--conflict-" not in p:
                    # a live record whose file is gone: a delete made while state was lost, or a fresh
                    # install. The engine cannot tell; it re-projects the record and puts it in review.
                    d.review.append(("missing-after-state-loss", p[:-3], ""))
                    d.stats["flagged"] += 1
            d.fresh = False
        self.scan_pk()
        self.ingest()
        self.flag_live()
        self.project()

    def desired(self):
        out = {}
        for rid, rec in self.dev.recs.items():
            out.update(materialize(rid, rec))
        return out

    def scan_pk(self):
        d, sim = self.dev, self.sim
        r5 = sim.mode == "r5"
        led = self.ledger_index(self.ledger_lines()) if sim.ledger_on else {}
        for p, (i, h, t) in sorted(self.md_recs().items()):
            if d.mat.get(p) == h:
                continue
            if not r5 and p != f"{i}.md":
                continue
            body = parse(t)[1]
            rec = d.recs.get(i)
            live = rec.live() if rec else {}
            based = d.mat_body.get(i)
            if r5:
                d.mat[p] = h
                if live and body == based:
                    continue
                self.local_write(i, body, based)
                continue
            if body in live.values() and body == based:
                d.mat[p] = h
                continue
            if h in d.revs.get(i, ()) or h in led.get(i, ()):
                self.trash(p, i, h, t, "restored-old-bytes")      # old bytes are not intent
                d.mat.pop(p, None)
                continue
            if not live and i in led and i not in d.revived:
                self.flag(i, h)
            self.local_write(i, body, based)
            d.mat[p] = h
        for p, h in list(d.mat.items()):                          # files that went away
            if p in self.files:
                continue
            d.mat.pop(p)
            m = re.fullmatch(r"(.+)\.md", p)
            if not m:
                continue
            rid = m.group(1)
            if "--conflict-" in rid:
                continue
            if r5:
                if rid in d.recs:
                    self.emit({"t": "file", "id": rid, "rm": sorted(d.recs[rid].live())})
            elif rid in d.recs and d.recs[rid].live():
                self.local_delete(rid)

    def flag_live(self):
        if self.sim.mode == "r5" or not self.sim.ledger_on:
            return
        d = self.dev
        led = self.ledger_index(self.ledger_lines())
        for rid, rec in d.recs.items():
            live = rec.live()
            if live and rid in led and rid not in d.revived:
                hs = {sha(mk(rid, t)) for t in live.values()}
                if not hs <= led[rid]:
                    self.flag(rid, sorted(hs - led[rid])[0])

    def project(self):
        d = self.dev
        want = self.desired()
        for p, t in want.items():
            if self.files.get(p) != t:
                self.write(p, t)
            d.mat[p] = sha(t)
        for rid, rec in d.recs.items():
            live = rec.live()
            if live:
                d.mat_body[rid] = sorted(set(live.values()), key=sha)[-1]
            else:
                d.mat_body.pop(rid, None)
        if self.sim.mode == "plainkeep":                # derived conflict copies are the engine's, never a restore's
            for p in [p for p in self.files if p.endswith(".md") and "--conflict-" in p and p not in want
                      and not p.startswith("plainkeep/")]:
                self.remove(p)
                d.mat.pop(p, None)
        for p in [p for p in d.mat if p not in want]:
            if p in self.files and sha(self.files[p]) == d.mat[p]:
                self.remove(p)
            d.mat.pop(p)


# ---------------------------------------------------------------- simulation
class Sim:
    def __init__(self, mode, kind, seed=0, names=("laptop", "phone", "desktop"), ledger=None):
        self.rng = random.Random(seed)
        self.t, self.mode, self.kind = 1000, mode, kind
        self.ledger_on = (mode != "r5") if ledger is None else ledger
        self.sess = 0
        self.texts, self.created, self.nonuser = {}, set(), []
        self.heals = 0
        self.reps = {n: Replica(n, self) for n in names}
        self.carrier = Carrier("lastmod" if mode == "plainkeep" else kind, self,
                               "plainkeep/" if mode == "plainkeep" else None)
        self.ntok = self.nid = 0
        self.deleted = set()
        self.blind = set()
        self.del_seen = {}
        self.exempt = set()
        self.exempt_window = set()
        self.row_adds, self.row_rms = {}, set()

    def tick(self):
        self.t += 1
        return self.t

    def new_session(self, name):
        self.sess += 1
        return f"{name}.{self.sess}"

    def rtoken(self):
        self.nrow = getattr(self, "nrow", 0) + 1
        return f"R{self.nrow}"

    def token(self):
        self.ntok += 1
        return f"T{self.ntok}"

    # -- user actions
    def main_files(self, rep):
        return sorted(p for p in rep.files if p.endswith(".md") and not p.startswith("plainkeep/")
                      and "--conflict-" not in p and not is_conflict_name(p) and parse(rep.files[p]))

    def create(self, rep):
        self.nid += 1
        i = f"n{self.nid}"
        t = mk(i, f"base {i}\n{self.token()}")
        self.created.add(sha(t))
        rep.write(f"{i}.md", t)
        return i

    def edit(self, rep, p):
        i, body = parse(rep.files[p])
        ls = body.split("\n")
        ls.insert(self.rng.randint(0, len(ls)), self.token())
        t = mk(i, "\n".join(ls))
        self.created.add(sha(t))
        rep.write(p, t)

    def delete(self, rep, p):
        i = parse(rep.files[p])[0]
        self.deleted.add(i)
        seen = (p in rep.dev.seen) if self.mode == "carrier" else (p in rep.dev.mat)
        if not seen:
            self.blind.add(i)                          # the engine never scanned this file: no ledger line possible
        self.del_seen.setdefault(i, set()).update(re.findall(r"T\d+", rep.files[p]))
        self.exempt |= set(re.findall(r"T\d+", rep.files[p]))      # the deleter saw these edits
        rep.remove(p)

    def backup(self, rep):
        rep.snaps.append({p: t for p, t in rep.files.items()
                          if (p.endswith(".md") or p.startswith("plainkeep/ledger/")) and
                          not p.startswith("plainkeep/sync/")})

    def restore(self, rep, snap, kind, keep_mtime, watcher=False):
        """overlay: put back old md files. git: also old ledger files. Newer files stay (untracked)."""
        for p, t in snap.items():
            if p.startswith("plainkeep/ledger/") and kind != "git":
                continue
            old = rep.files.get(p)
            if old and old != t and not p.startswith("plainkeep/") and self.mode == "carrier":
                self.exempt |= set(re.findall(r"T\d+", old))
            if old and old != t and not p.startswith("plainkeep/") and self.mode != "carrier" and not watcher:
                self.exempt_window |= set(re.findall(r"T\d+", old))
            rep.write(p, t, mt=(1 if keep_mtime else None))
        if watcher:
            rep.tick()

    def visit(self, rep):
        """engine tick, carrier sync, then the file watcher reacts to what was delivered."""
        rep.tick()
        self.carrier.sync(rep)
        rep.tick()

    def snapshot_sig(self):
        return tuple((n, tuple(sorted(r.files.items())), len(r.dev.review), len(r.dev.trash))
                     for n, r in sorted(self.reps.items()))

    def settle(self, maxr=40):
        prev, same = None, 0
        for r in range(maxr):
            for n in sorted(self.reps):
                self.visit(self.reps[n])
            sig = self.snapshot_sig()
            same = same + 1 if sig == prev else 0
            prev = sig
            if same >= 2:
                return True, r + 1
        return False, maxr

    # -- invariants
    def md_view(self, rep):
        return {p: t for p, t in rep.files.items() if p.endswith(".md") and not p.startswith("plainkeep/")}

    def rows_view(self, rep):
        return {r: sorted(rec.live().values()) for r, rec in rep.dev.rows.items() if rec.live()}

    def check(self):
        v, reps = [], list(self.reps.values())
        views = [self.md_view(r) for r in reps]
        if any(x != views[0] for x in views[1:]):
            v.append("md files differ between replicas")
        if any(self.rows_view(r) != self.rows_view(reps[0]) for r in reps[1:]):
            v.append("rows differ between replicas")
        led = [{l for l in r.ledger_lines()} for r in reps]
        if self.ledger_on and any(x != led[0] for x in led[1:]):
            v.append("ledgers differ between replicas")
        for r, mv in zip(reps, views):
            ids = [parse(t)[0] for t in mv.values() if parse(t)]
            if len(ids) != len(set(ids)):
                v.append(f"duplicate ids on {r.name}")
        alltext = "\n".join(t for mv in views for t in mv.values())
        for r in reps:
            alltext += "\n" + "\n".join(r.dev.trash.values())
        covered = set()
        for r in reps:
            for l in r.dev.ledger_seen | r.ledger_lines():
                for h in json.loads(l)["hashes"]:
                    covered |= set(re.findall(r"T\d+", self.texts.get(h, "")))
        for k in range(1, self.ntok + 1):
            tk = f"T{k}"
            if tk not in alltext and tk not in covered and tk not in self.exempt \
                    and tk not in self.exempt_window:
                v.append(f"edit lost: {tk}")
                break
        if self.nonuser and self.mode != "r5":
            v.append(f"double decision: {len(self.nonuser)} dots for non-user content")
        if self.ledger_on:
            ids_alive = {parse(t)[0] for mv in views for t in mv.values() if parse(t)}
            flagged = {i for r in reps for (_, i, _) in r.dev.review}
            for i in sorted((self.deleted & ids_alive) - self.blind):
                toks = set()
                for mv in views[:1]:
                    for t in mv.values():
                        if parse(t) and parse(t)[0] == i:
                            toks |= set(re.findall(r"T\d+", t))
                if i not in flagged and toks <= self.del_seen[i]:
                    v.append(f"resurrected without review: {i}")
                    break
        # rows: every add dot not removed by an op must survive (edit wins over delete)
        ops = []
        for r in reps:
            for p, t in r.files.items():
                if p.startswith("plainkeep/sync/"):
                    for l in t.split("\n")[:-2]:
                        o = json.loads(l)
                        if o["t"] == "row":
                            ops.append(o)
        adds = {o["add"][0] for o in ops if o.get("add")}
        rms = {x for o in ops for x in o.get("rm", [])}
        live = {x for rec in reps[0].dev.rows.values() for x in rec.live()}
        if self.mode != "r5" and live != adds - rms:
            v.append("row edit lost or resurrected")
        return v
