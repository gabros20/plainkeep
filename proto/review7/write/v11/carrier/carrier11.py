"""PKF 0.11 carrier mode by simulation: R43 (identity), R48 (carrier mode).

Python 3 stdlib, in memory, deterministic (random.Random(seed); every iteration over a set is sorted).

WORLD
  Device      a file system (path -> F), online flag, per-path carrier version it last saw, dirty paths.
  Carrier     owns Markdown bytes and paths. Per-path state sync (not an operation log), delayed and
              partial delivery, a rename is a delete plus a create, modify beats delete. Kinds:
                syncthing      LWW by mtime, loser to `x.sync-conflict-<date>-<time>-<DEV>.md`
                dropbox        LWW by mtime, loser to `x (<DEV>'s conflicted copy 2026-11-29).md`
                obsidian-copy  Obsidian Sync with "create conflict file": loser to `x (conflict).md`
                obsidian-merge Obsidian Sync merge (diff-match-patch-like): 3-way line merge, both sides of
                               a same-point insertion kept, a same-line change: the later wins (lossy)
                icloud         LWW by mtime, loser kept as a hidden file version (NSFileVersion); a
                               create-create is a name collision -> `x 2.md`; files get evicted to
                               placeholders (dataless)
                git            3-way line merge at pull; overlapping hunks leave conflict markers in the
                               puller's working tree until a person resolves; merge follows a rename whose
                               content is >= 50 % similar (merge-ort rename detection)
  F           a file: content (what the engine reads), truth (SIMULATION ONLY: which note this is, never
              read by the engine; copies made by Finder/templates get a new truth, carrier conflict copies keep
              it), inode, mtime, placeholder.
  Engine      per device: index (path -> ids, hash, inode, state), contested ids (sticky until a person's
              resolution arrives through the log), competing assignments, receipts of its own id writes,
              agent saved references (by id, or by path + observed revision), a log (table rows and feature
              state only) carried as segment files `plainkeep/log/<member>/<n>.seg` by the same carrier.

The engine never writes or deletes a file during a scan; every file mutation is audited with its cause.
"""
import base64
import difflib
import hashlib
import json
import random
import re
from dataclasses import dataclass, replace, field

B32 = "abcdefghijklmnopqrstuvwxyz234567"
VAULT = "vault-0001"
COPY_KINDS = ("syncthing", "dropbox", "obsidian-copy")
KINDS = ("syncthing", "dropbox", "obsidian-copy", "obsidian-merge", "icloud", "git")
CONFLICT_RE = re.compile(r"(\.sync-conflict-\d{8}-\d{6}-[A-Z]+|"
                         r" \([A-Za-z]+'s conflicted copy \d{4}-\d{2}-\d{2}\)( \(\d+\))?|"
                         r" \(conflict( \d+)?\)| \d+)\.md$")
LOG_PREFIX = "plainkeep/log/"
LOG_KINDS = {"row", "contest", "resolve", "competing", "confirmed-delete"}


def chash(content):
    return hashlib.sha256(content.encode()).hexdigest()[:16]


def random_id(rng):
    return "pk_" + "".join(rng.choice(B32) for _ in range(20))


def derived_id(path, content, n):
    """0.10 F4 derivation: same synced bytes at the same path give the same id on every device."""
    h = hashlib.sha256(b"pkf-arrival/1\0" + VAULT.encode() + b"\0" + path.encode() + b"\0" +
                       content.encode() + b"\0" + str(n).encode()).digest()
    return "pk_" + base64.b32encode(h).decode().lower()[:20]


def is_note(path):
    if not path.endswith(".md") or path.startswith(LOG_PREFIX):
        return False
    return not any(part.startswith(".") for part in path.split("/"))


def base_of_conflict(path):
    """The path a carrier conflict copy / name collision was made from, else None."""
    m = CONFLICT_RE.search(path)
    if not m:
        return None
    return path[:m.start()] + ".md"


# ----------------------------------------------------------------------------------------------- notes
@dataclass(frozen=True)
class Parsed:
    ids: tuple
    has_header: bool
    unreadable: bool
    dup_key: bool
    cites: tuple
    body_ids: tuple


MARK = ("<<<<<<< ", "=======", ">>>>>>> ")


def parse(content):
    lines = content.split("\n")
    markers = any(l.startswith(MARK[0]) for l in lines) and any(l.startswith(MARK[2]) for l in lines)
    ids, dup, has_header, body = [], False, False, lines
    if lines and lines[0] == "---" and "---" in lines[1:]:
        end = lines.index("---", 1)
        hdr = lines[1:end]
        has_header = True
        keys = []
        for l in hdr:
            k, _, v = l.partition(":")
            keys.append(k.strip())
            if k.strip() == "id":
                ids.append(v.strip())
        dup = len(keys) != len(set(keys))
        body = lines[end + 1:]
    cites = tuple(l[6:].strip() for l in body if l.startswith("cite: "))
    body_ids = tuple(l[3:].strip() for l in body if l.startswith("id: pk_"))
    return Parsed(tuple(ids), has_header, markers, dup, cites, body_ids)


def body_of(content):
    lines = content.split("\n")
    if lines and lines[0] == "---" and "---" in lines[1:]:
        return "\n".join(lines[lines.index("---", 1) + 1:])
    return content


def add_id(content, nid):
    """Explicit id write (R43): new key at the end of the header; no header -> one is made. Other bytes kept."""
    lines = content.split("\n")
    if lines and lines[0] == "---" and "---" in lines[1:]:
        end = lines.index("---", 1)
        return "\n".join(lines[:end] + [f"id: {nid}"] + lines[end:])
    return f"---\nid: {nid}\n---\n" + content


def drop_id(content, nid):
    lines = content.split("\n")
    if lines and lines[0] == "---" and "---" in lines[1:]:
        end = lines.index("---", 1)
        hdr = [l for l in lines[1:end] if l.strip() != f"id: {nid}"]
        if not hdr:
            return "\n".join(lines[end + 1:])
        return "\n".join(["---"] + hdr + lines[end:])
    return content


# ------------------------------------------------------------------------------------------------ merge
def _hunks(base, other):
    sm = difflib.SequenceMatcher(None, base, other, autojunk=False)
    return [(i1, i2, tuple(other[j1:j2])) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal"]


def _overlap(x, y):
    (a1, a2, _), (b1, b2, _) = x, y
    if a1 < b2 and b1 < a2:
        return True
    if a1 == a2 and b1 <= a1 <= b2:
        return True
    if b1 == b2 and a1 <= b1 <= a2:
        return True
    return False


def _apply(base, lo, hi, hs):
    out, pos = [], lo
    for i1, i2, rep in hs:
        out += base[pos:i1] + list(rep)
        pos = i2
    return out + base[pos:hi]


def merge3(base, a, b, mode):
    """a: the copy already there, b: the arriving copy. mode 'git' (markers) or 'union' (dmp-like).
    Returns (text, conflicts, lossy)."""
    B, A, Bb = base.split("\n"), a.split("\n"), b.split("\n")
    ha = [("a",) + h for h in _hunks(B, A)]
    hb = [("b",) + h for h in _hunks(B, Bb)]
    allh = sorted(ha + hb, key=lambda h: (h[1], h[2], h[0]))
    clusters = []
    for h in allh:
        if clusters and any(_overlap(h[1:], g[1:]) for g in clusters[-1]):
            clusters[-1].append(h)
        else:
            clusters.append([h])
    out, pos, conflicts, lossy = [], 0, 0, False
    for cl in clusters:
        lo, hi = min(h[1] for h in cl), max(h[2] for h in cl)
        out += B[pos:lo]
        sa = [h[1:] for h in cl if h[0] == "a"]
        sb = [h[1:] for h in cl if h[0] == "b"]
        va, vb = _apply(B, lo, hi, sa), _apply(B, lo, hi, sb)
        if not sa:
            out += vb
        elif not sb or va == vb:
            out += va
        else:
            conflicts += 1
            if mode == "git":
                out += ["<<<<<<< ours"] + va + ["======="] + vb + [">>>>>>> theirs"]
            elif all(h[0] == h[1] for h in sa + sb):  # both pure insertions at one point: both kept
                out += _union(B[lo:hi], va, vb)
            else:
                out += vb  # the later patch wins the overlapped lines
                lossy = True
        pos = hi
    out += B[pos:]
    return "\n".join(out), conflicts, lossy


def _union(orig, va, vb):
    ins_a = [l for l in va if l not in orig]
    ins_b = [l for l in vb if l not in orig]
    return ins_a + ins_b + list(orig)


def merged_truth(a, b):
    """SIMULATION ONLY: a file a carrier merged from two different notes."""
    if a == b:
        return a
    parts = sorted(set(truth_parts(a)) | set(truth_parts(b)))
    return "M(" + "+".join(parts) + ")"


def truth_parts(t):
    return t[2:-1].split("+") if t.startswith("M(") else [t]


def similarity(x, y):
    return difflib.SequenceMatcher(None, x.split("\n"), y.split("\n"), autojunk=False).ratio()


# ----------------------------------------------------------------------------------------------- world
@dataclass(frozen=True)
class F:
    content: str
    truth: str
    inode: int
    mtime: int
    placeholder: bool = False


class World:
    def __init__(self, seed, kind, policy):
        self.rng = random.Random(seed)
        self.kind = kind
        self.policy = policy
        self.now = 0
        self.devices = {}
        self.carrier = Carrier(self)
        self.inode = 0
        self.truths = 0
        self.audit = []            # (device, op, path, cause)
        self.intent = {}           # id -> truth it was first written to (sim only)
        self.assignments = {}      # truth -> list of (id, device, time)
        self.moves = {}            # truth -> list of (old, new, logged)
        self.copies = []           # (orig truth, new truth, id)
        self.citations = []        # (citer truth, id)
        self.ref_intent = {}       # ("cite", citer truth, id) / ("row", row, id) -> target truth at creation
        self.copy_of = {}          # Finder copy truth -> original truth
        self.retarget = {}         # id -> (old truth, new truth) a person declared
        self.settled_ids = set()   # ids that were on two paths, then on one, inside the hold
        self.stats = {}

    def wanted(self, truth, i):
        r = self.retarget.get(i)
        return r[1] if r and r[0] == truth else truth

    def bump(self, k, n=1):
        self.stats[k] = self.stats.get(k, 0) + n

    def new_truth(self):
        self.truths += 1
        return f"T{self.truths}"

    def new_inode(self):
        self.inode += 1
        return self.inode

    def add_device(self, name, online=True):
        d = Device(self, name, online)
        self.devices[name] = d
        d.engine = Engine(d, self)
        return d

    def tick(self):
        self.now += 1
        self.carrier.tick()

    def quiesce(self, rounds=60, all_online=True):
        if all_online:
            for d in self.devices.values():
                d.online = True
        for _ in range(rounds):
            self.now += 1
            for d in self.sorted_devices():
                if not d.online:
                    continue
                for p in sorted(d.dirty):
                    if p not in d.unresolved:
                        self.carrier.upload(d, p)
            self.carrier.deliver(force=True)
            if not [q for q in self.carrier.queue if self.devices[q[1]].online] and \
                    not any(d.dirty - d.unresolved for d in self.devices.values() if d.online):
                break

    def sorted_devices(self):
        return [self.devices[k] for k in sorted(self.devices)]


class Device:
    def __init__(self, world, name, online):
        self.w = world
        self.name = name
        self.online = online
        self.fs = {}
        self.known = {}        # path -> carrier version this device last saw
        self.dirty = set()
        self.unresolved = set()  # git: conflict markers waiting for a person
        self.engine = None

    # every mutation is audited; the engine flags writes made inside a scan
    def _audit(self, op, path, cause):
        if self.engine is not None and self.engine.in_scan:
            self.w.bump("scan-mutations")
        self.w.audit.append((self.name, op, path, cause))

    def put(self, path, content, truth, cause, local=True):
        old = self.fs.get(path)
        ino = old.inode if old else self.w.new_inode()
        self.fs[path] = F(content, truth, ino, self.w.now)
        if local:
            self.dirty.add(path)
        self._audit("put", path, cause)

    def delete(self, path, cause, local=True):
        if path in self.fs:
            del self.fs[path]
            if local:
                self.dirty.add(path)
            self._audit("del", path, cause)

    def rename(self, a, b, cause):
        f = self.fs.pop(a)
        self.fs[b] = replace(f, mtime=self.w.now)
        self.dirty |= {a, b}
        self._audit("rename", f"{a}->{b}", cause)

    def materialize(self, path):
        f = self.fs[path]
        if f.placeholder:
            if not self.online:
                return False
            self.fs[path] = replace(f, placeholder=False)
            self.w.bump("downloads")
        return True


class Carrier:
    def __init__(self, world):
        self.w = world
        self.files = {}     # path -> (F without inode meaning, ver)
        self.hist = {}      # path -> {ver: content}
        self.tomb = {}      # path -> ver at delete
        self.hidden = {}    # path -> [F] (iCloud NSFileVersion)
        self.queue = []     # (at, device name, path)
        self.ver = 0
        self.fault_dup_segment = False

    def _accept(self, path, f, origin):
        self.ver += 1
        self.files[path] = (f, self.ver)
        self.hist.setdefault(path, {})[self.ver] = f.content
        self.tomb.pop(path, None)
        if origin is not None:
            origin.known[path] = self.ver
            origin.dirty.discard(path)
        self._fanout(path, skip=origin)
        return self.ver

    def _fanout(self, path, skip=None):
        for d in self.w.sorted_devices():
            if d is skip:
                continue
            self.queue.append((self.w.now + self.w.rng.randint(0, 5), d.name, path))

    def _to(self, d, path):
        self.queue.append((self.w.now, d.name, path))

    def _free(self, path):
        stem = path[:-3]
        cands = {"syncthing": lambda i, dev: f"{stem}.sync-conflict-20261129-{120000 + self.w.now * 7 + i:06d}-{dev}.md",
                 "dropbox": lambda i, dev: f"{stem} ({dev}'s conflicted copy 2026-11-29)" + (f" ({i})" if i else "") + ".md",
                 "obsidian-copy": lambda i, dev: f"{stem} (conflict" + (f" {i + 1}" if i else "") + ").md",
                 "icloud": lambda i, dev: f"{stem} {i + 2}.md"}[self.w.kind]
        return cands

    def conflict_name(self, path, dev):
        mk = self._free(path)
        for i in range(50):
            p = mk(i, dev.upper()[:6])
            if p not in self.files:
                return p
        raise RuntimeError("no conflict name")

    def upload(self, d, path):
        w = self.w
        base = d.known.get(path)
        local = d.fs.get(path)
        cur = self.files.get(path)
        if local is None:
            if cur is None:
                d.known.pop(path, None)
                d.dirty.discard(path)
                return
            if base == cur[1]:
                self.ver += 1
                del self.files[path]
                self.tomb[path] = cur[1]
                d.known.pop(path, None)
                d.dirty.discard(path)
                self._fanout(path, skip=d)
            else:                                   # modify beats delete: the file comes back to d
                w.bump("modify-beats-delete")
                d.dirty.discard(path)
                self._to(d, path)
            return
        if local.placeholder:                      # a rename of an evicted file: metadata only
            local = replace(local, placeholder=False)
        if cur is None:
            if base is not None and path in self.tomb and w.kind == "git":
                tgt = self._git_rename_target(path, base, local)
                if tgt is not None:
                    return self._git_follow(d, path, base, local, tgt)
            if base is not None and path in self.tomb:
                w.bump("modify-beats-delete")
            self._accept(path, local, d)
            return
        if local.content == cur[0].content:
            if local.truth != cur[0].truth:          # identical bytes, two notes: one file now (sim only)
                w.bump("identical-bytes-two-notes")
                self.files[path] = (replace(cur[0], truth=merged_truth(cur[0].truth, local.truth)), cur[1])
            d.known[path] = cur[1]
            d.dirty.discard(path)
            return
        if base == cur[1]:
            self._accept(path, local, d)
            return
        self._conflict(d, path, local, base, cur)

    def _conflict(self, d, path, local, base, cur):
        w, kind = self.w, self.w.kind
        curf, curv = cur
        w.bump(f"carrier-conflict")
        if kind in COPY_KINDS or (kind == "icloud" and base is None):
            if kind == "icloud":           # name collision: the arriving item is renamed `x 2.md`
                loser, winner = local, curf
            else:
                local_wins = local.mtime > curf.mtime
                winner, loser = (local, curf) if local_wins else (curf, local)
            cpath = self.conflict_name(path, d.name)
            w.bump("conflict-copies")
            if winner is local:
                self._accept(path, local, d)
            else:
                d.known[path] = curv
                d.dirty.discard(path)
                self._to(d, path)
            self.ver += 1
            self.files[cpath] = (replace(loser, mtime=w.now), self.ver)
            self.hist.setdefault(cpath, {})[self.ver] = loser.content
            self._fanout(cpath)
            return
        if kind == "icloud":
            local_wins = local.mtime > curf.mtime
            winner, loser = (local, curf) if local_wins else (curf, local)
            self.hidden.setdefault(path, []).append(loser)
            w.bump("hidden-versions")
            if winner is local:
                self._accept(path, local, d)
            else:
                d.known[path] = curv
                d.dirty.discard(path)
                self._to(d, path)
            return
        b = self.hist.get(path, {}).get(base, "") if base is not None else ""
        if kind == "obsidian-merge":
            text, n, lossy = merge3(b, curf.content, local.content, "union")
            if lossy:
                w.bump("merge-lossy")
            if curf.truth != local.truth:
                w.bump("merge-two-notes")
            self._accept(path, replace(curf, content=text, mtime=w.now,
                                       truth=merged_truth(curf.truth, local.truth)), None)
            d.known[path] = self.ver
            d.dirty.discard(path)
            self._to(d, path)
            return
        # git: merge in d's working tree
        text, n, _ = merge3(b, curf.content, local.content, "git")
        mt = merged_truth(curf.truth, local.truth)
        if mt != local.truth:
            w.bump("merge-two-notes")
        if n == 0:
            w.bump("git-clean-merge")
            self._accept(path, replace(local, content=text, mtime=w.now, truth=mt), None)
            d.known[path] = self.ver
            d.dirty.discard(path)
            self._to(d, path)
        else:
            w.bump("git-markers")
            d.fs[path] = replace(d.fs[path], content=text, mtime=w.now, truth=mt)
            d._audit("put", path, "git-merge")
            d.known[path] = curv
            d.unresolved.add(path)

    def _git_rename_target(self, path, base, local):
        old = self.hist.get(path, {}).get(base)
        if old is None:
            return None
        best, score = None, 0.5
        for p, (f, v) in sorted(self.files.items()):
            if v > base and p not in self.hist.get(path, {}) and is_note(p):
                s = similarity(old, f.content)
                if s >= score and (p, v) != (path, base):
                    best, score = p, s
        return best

    def _git_follow(self, d, path, base, local, tgt):
        w = self.w
        old = self.hist[path][base]
        curf, curv = self.files[tgt]
        text, n, _ = merge3(old, curf.content, local.content, "git")
        w.bump("git-rename-followed")
        d.delete(path, "git-merge", local=False)
        d.known.pop(path, None)
        d.dirty.discard(path)
        mt = merged_truth(curf.truth, local.truth)
        if mt != curf.truth:
            w.bump("merge-two-notes")
        if n == 0:
            self._accept(tgt, replace(curf, content=text, mtime=w.now, truth=mt), None)
            self._to(d, tgt)
            d.known[tgt] = self.ver
        else:
            w.bump("git-markers")
            d.fs[tgt] = F(text, mt, w.new_inode(), w.now)
            d._audit("put", tgt, "git-merge")
            d.known[tgt] = curv
            d.unresolved.add(tgt)

    def tick(self):
        w = self.w
        for d in w.sorted_devices():
            if not d.online:
                continue
            atomic = w.kind == "git"                                  # a commit carries every path at once
            for p in sorted(d.dirty):
                if p not in d.unresolved and (atomic or w.rng.random() < 0.7):   # partial / torn sync
                    self.upload(d, p)
        self.deliver()
        if w.kind == "icloud" and w.rng.random() < 0.15:
            d = w.rng.choice(w.sorted_devices())
            cand = [p for p in sorted(d.fs) if p not in d.dirty and not d.fs[p].placeholder]
            if cand:
                p = w.rng.choice(cand)
                d.fs[p] = replace(d.fs[p], placeholder=True)
                w.bump("evictions")

    def deliver(self, force=False):
        w = self.w
        keep = []
        for at, name, path in self.queue:
            d = w.devices.get(name)
            if d is None:
                continue
            if not d.online or (not force and at > w.now):
                keep.append((at, name, path))
                continue
            if path in d.dirty:
                continue       # d's own upload settles it; the carrier answers that upload
            cur = self.files.get(path)
            if cur is None:
                if path in d.fs:
                    d.delete(path, "carrier", local=False)
                d.known.pop(path, None)
            else:
                f, v = cur
                old = d.fs.get(path)
                if old is not None and old.content == f.content and d.known.get(path) == v:
                    continue
                ino = old.inode if old else w.new_inode()
                ph = bool(old and old.placeholder)
                d.fs[path] = F(f.content, f.truth, ino, f.mtime, ph)
                d._audit("put", path, "carrier")
                d.known[path] = v
        self.queue = keep

    def dup_segment(self):
        """Fault: a carrier duplicates one log segment under a conflict-style name."""
        segs = [p for p in sorted(self.files) if p.startswith(LOG_PREFIX)]
        if not segs:
            return None
        p = self.w.rng.choice(segs)
        q = p[:-4] + " 2.seg"
        f, _ = self.files[p]
        self.ver += 1
        self.files[q] = (f, self.ver)
        self.hist.setdefault(q, {})[self.ver] = f.content
        self._fanout(q)
        self.w.bump("segment-duplicated")
        return q


# --------------------------------------------------------------------------------------------- engine
@dataclass
class Entry:
    ids: tuple
    hash: str
    inode: int
    state: str       # present | unavailable | unreadable | missing | deleted
    mtime: int = -1  # metadata a placeholder still shows (size/mtime/file id stand-in)


@dataclass
class Policy:
    id_mode: str = "random"          # random | derived (0.10 F4)
    create_with_id: bool = False     # notes created through plainkeep carry an id from the start
    detect_receipt: bool = True      # the assigning engine remembers (path, id) and notices it lost
    detect_copy: bool = True         # a conflict copy / hidden version / body id line with another id
    sticky: bool = True              # a contest stays open until a person's resolution
    hold_scans: int = 4              # two paths with one id are `settling` (refs held, no item) this long
    replicate_items: bool = True     # contest / competing / resolve travel in the log (feature state)
    revision: str = "hash+inode"     # what a path reference's revision is: hash | hash+inode
    naive_binding: bool = False      # ablation: resolve an id through the last binding without reading
    tombstone_ids: bool = True       # confirmed deletes carry the note's ids; an id that reappears is held
    id_left: bool = True             # an id that left a still-present note (not by plainkeep) is held
    placeholder_meta: bool = True    # a placeholder keeps its remembered id only while its metadata is unchanged
    plugin: bool = True              # Obsidian with the plugin: the engine sees deletes done in Obsidian


class Engine:
    def __init__(self, dev, world):
        self.d = dev
        self.w = world
        self.p = world.policy
        self.in_scan = False
        self.index = {}
        self.suspect = {}       # id -> consecutive scans seen on two paths (settling)
        self.contested = {}     # id -> set(paths) open
        self.competing = {}     # lost id -> path of the note it was written to (open)
        self.resolved = {}      # id -> (lamport, set of paths the person saw)
        self.binding = {}       # id -> last path it resolved to
        self.receipts = []      # (path, id) of this engine's own id writes
        self.receipt_absent = {}  # id -> consecutive scans it was nowhere
        self.receipt_body = {}    # id -> the body the id was written into
        self.confirmed = set()  # paths deleted through Obsidian/plainkeep on this device
        self.items_raised = {}  # kind -> count
        self.open_items = set()
        self.agent_refs = []
        self.member = dev.name
        self.seq = 0
        self.lamport = 0
        self.outbox = []
        self.seg_n = 0
        self.applied = set()
        self.dup_skips = 0
        self.table = {}
        self.gone_ids = {}      # id -> path of a confirmed delete (from the log)

    # ---- attention
    def item(self, kind, key):
        k = (kind, key)
        if k not in self.open_items:
            self.open_items.add(k)
            self.items_raised[kind] = self.items_raised.get(kind, 0) + 1

    def close(self, kind, key):
        self.open_items.discard((kind, key))

    # ---- log (only rows and feature state)
    def log(self, op):
        assert op["op"] in LOG_KINDS
        self.seq += 1
        self.lamport += 1
        op = dict(op, member=self.member, seq=self.seq, lamport=self.lamport)
        self.outbox.append(op)
        self._apply(op)
        return op

    def flush_log(self):
        if not self.outbox:
            return
        self.seg_n += 1
        path = f"{LOG_PREFIX}{self.member}/{self.seg_n:04d}.seg"
        body = "\n".join(json.dumps(o, sort_keys=True) for o in self.outbox)
        self.d.put(path, body, "log", "engine-log")
        self.outbox = []

    def read_log(self):
        for path in sorted(self.d.fs):
            if not path.startswith(LOG_PREFIX):
                continue
            if not self.d.materialize(path):
                continue                    # an evicted segment waits; it is not skipped forever
            for line in self.d.fs[path].content.split("\n"):
                if line:
                    self._apply(json.loads(line))

    def _seen_by_resolution(self, i, paths):
        r = self.resolved.get(i)
        return r is not None and set(paths) <= r[1]

    def _apply(self, op):
        k = (op["member"], op["seq"])
        if k in self.applied:
            self.dup_skips += 1
            return
        self.applied.add(k)
        self.lamport = max(self.lamport, op["lamport"])
        kind = op["op"]
        if kind == "row":
            row = self.table.setdefault(op["row"], {})
            stamp = (op["lamport"], op["member"])
            if op["field"] not in row or row[op["field"]][0] < stamp:
                row[op["field"]] = (stamp, op["value"])
            return
        if not self.p.replicate_items and op["member"] != self.member:
            return
        i = op.get("id")
        if kind == "contest":
            if not self._seen_by_resolution(i, op["paths"]):
                self.contested.setdefault(i, set()).update(op["paths"])
                self.item("id-contested", i)
        elif kind == "competing":
            r = self.resolved.get(i)
            if r is None:
                self.competing[i] = op["winner"]
                self.item("id-competing", i)
        elif kind == "resolve":
            if op["member"] != self.member:
                for r in self.agent_refs:            # device-local references: re-point by evidence
                    if r.get("id") != i or r.get("held"):
                        continue
                    sp = r.get("saved_path")
                    if sp in op.get("split", {}):
                        r["id"] = op["split"][sp]
                        self.w.bump("agent-ref-repointed")
                    elif sp != op.get("keeper"):
                        r["held"] = True
                        self.w.bump("agent-ref-held-after-resolve")
            old = self.resolved.get(i, (0, set()))
            self.resolved[i] = (max(old[0], op["lamport"]), old[1] | set(op["paths"]))
            if set(self.contested.get(i, set())) <= self.resolved[i][1]:
                self.contested.pop(i, None)
                self.close("id-contested", i)
            self.suspect.pop(i, None)
            self.competing.pop(i, None)
            self.gone_ids.pop(i, None)
            self.close("id-competing", i)
            self.close("id-reappeared", i)
        elif kind == "confirmed-delete":
            if self.p.tombstone_ids:
                for x in op.get("ids", []):
                    if x not in self.resolved or self.resolved[x][0] < op["lamport"]:
                        self.gone_ids[x] = op["path"]

    # ---- scan: observe, never write
    def scan(self):
        self.in_scan = True
        try:
            self._scan()
        finally:
            self.in_scan = False

    def _scan(self):
        fs = self.d.fs
        left = {}
        for path in sorted(fs):
            if not is_note(path):
                continue
            f, prev = fs[path], self.index.get(path)
            if prev and prev.ids and prev.state == "present" and not f.placeholder:
                now = parse(f.content)
                if not now.unreadable:
                    for x in prev.ids:
                        if x not in now.ids:
                            left[x] = path
            if f.placeholder:
                same = prev is not None and prev.state != "missing" and prev.mtime == f.mtime and \
                    (not self.p.placeholder_meta or prev.inode == f.inode)
                if prev is not None and not self.p.placeholder_meta:
                    same = prev.state != "missing"           # ablation: trust the remembered id
                ids = prev.ids if same else None
                if prev is not None and not same and prev.ids:
                    self.w.bump("placeholder-changed-id-unknown")
                self.index[path] = Entry(ids, prev.hash if prev else None, f.inode, "unavailable", f.mtime)
                continue
            pr = parse(f.content)
            if pr.unreadable:
                ids = prev.ids if prev and prev.ids else pr.ids
                self.index[path] = Entry(ids, chash(f.content), f.inode, "unreadable", f.mtime)
                self.item("conflict-markers", path)
                continue
            self.close("conflict-markers", path)
            if pr.dup_key:
                self.item("duplicate-key", path)
            self.index[path] = Entry(pr.ids, chash(f.content), f.inode, "present", f.mtime)
            if path.startswith("templates/") and pr.ids:
                self.item("template-has-id", path)
            if self.p.detect_copy:
                for bid in pr.body_ids:               # a dmp union pushed a second header into the body
                    if bid not in pr.ids:
                        self._competing(bid, path)
        for path in sorted(self.index):
            e = self.index[path]
            if path not in fs and e.state not in ("missing", "deleted"):
                if path in self.confirmed:
                    e.state = "deleted"
                else:
                    e.state = "missing"
        idp = self.id_paths()
        for path in sorted(self.index):
            e = self.index[path]
            if e.state == "missing" and e.ids:
                if all(i in idp for i in e.ids):
                    self.close("missing", path)        # the id lives on at another path: a move
                else:
                    self.item("missing", path)
            elif path in fs:
                self.close("missing", path)
        for i in sorted(set(idp) | set(self.suspect)):
            paths = idp.get(i, set())
            dupkey = any(len(self.index[p].ids or ()) >= 2 for p in paths)
            two = len(paths) >= 2 or dupkey
            if two and not self._seen_by_resolution(i, paths):
                if i in self.contested:
                    new = not paths <= self.contested[i]
                    self.contested[i] |= paths
                    if new and self.p.replicate_items:
                        self.log({"op": "contest", "id": i, "paths": sorted(paths)})
                    continue
                self.suspect[i] = self.suspect.get(i, 0) + 1
                if self.suspect[i] > self.p.hold_scans:
                    self.suspect.pop(i)
                    self.contested[i] = set(paths)
                    self.item("id-contested", i)
                    if self.p.replicate_items:
                        self.log({"op": "contest", "id": i, "paths": sorted(paths)})
            else:
                if i in self.suspect:
                    self.suspect.pop(i)
                    self.w.bump("settled-without-item")
                    self.w.settled_ids.add(i)
                if not self.p.sticky and i in self.contested:
                    del self.contested[i]
                    self.close("id-contested", i)
        if self.p.id_left:
            for i, path in sorted(left.items()):
                if i in idp and path not in idp[i] and i not in self.contested and i not in self.resolved:
                    self.contested[i] = set(idp[i]) | {path}
                    self.item("id-left-note", i)
                    self.w.bump("id-left-note")
                    if self.p.replicate_items:
                        self.log({"op": "contest", "id": i, "paths": sorted(self.contested[i])})
        for i in sorted(self.gone_ids):
            if i in idp and i not in self.contested and not self._seen_by_resolution(i, idp[i]):
                self.contested[i] = set(idp[i]) | {self.gone_ids[i]}
                self.item("id-reappeared", i)
                self.w.bump("id-reappeared")
        if self.p.detect_receipt:
            for path, mine in self.receipts:
                if mine in idp or mine in self.competing or mine in self.resolved:
                    self.receipt_absent.pop(mine, None)
                    continue
                e = self.index.get(path)
                same_note = path in fs and not fs[path].placeholder and \
                    similarity(body_of(fs[path].content), self.receipt_body.get(mine, "")) >= 0.5
                if e and e.state == "present" and same_note:
                    self.receipt_absent[mine] = self.receipt_absent.get(mine, 0) + 1
                    if self.receipt_absent[mine] > self.p.hold_scans:
                        self._competing(mine, path)    # another id won, or the id line was overwritten
        if self.p.detect_copy:
            for path in sorted(fs):
                if not is_note(path):
                    continue
                b = base_of_conflict(path)
                e, eb = self.index.get(path), self.index.get(b) if b else None
                if not (eb and e and e.ids and eb.state == "present"):
                    continue
                if not eb.ids:
                    self.item("id-in-conflict-copy", path)
                    continue
                if b in fs and not fs[b].placeholder and \
                        similarity(body_of(fs[path].content), body_of(fs[b].content)) < 0.5:
                    continue                      # a different note that collided on the name, not a version
                for i in e.ids:
                    if i not in eb.ids:
                        self._competing(i, b)
            if self.w.kind == "icloud":
                for path in sorted(self.w.carrier.hidden):
                    e = self.index.get(path)
                    if not e or e.state != "present":
                        continue
                    for hv in self.w.carrier.hidden[path]:
                        if similarity(body_of(hv.content), body_of(fs[path].content)) < 0.5:
                            continue
                        for i in parse(hv.content).ids:
                            if i not in (e.ids or ()) and i not in idp:
                                self._competing(i, path)

    def _competing(self, lost, path):
        if lost in self.competing or lost in self.resolved:
            return
        self.competing[lost] = path
        self.item("id-competing", lost)
        self.w.bump("competing-detected")
        if self.p.replicate_items:
            self.log({"op": "competing", "id": lost, "winner": path})

    def id_paths(self):
        out = {}
        for p, e in self.index.items():
            if p.startswith("templates/"):
                continue
            if e.state in ("present", "unavailable", "unreadable") and e.ids:
                for i in e.ids:
                    out.setdefault(i, set()).add(p)
        return out

    # ---- resolution of a durable reference
    def resolve(self, i):
        if self.p.naive_binding and i in self.binding and self.binding[i] in self.d.fs:
            return "ok", self.binding[i]
        if i in self.contested:
            return "held-contested", None
        if i in self.suspect:
            return "held-settling", None
        if i in self.competing:
            return "held-competing", None
        paths = self.id_paths().get(i, set())
        if len(paths) == 1:
            p = next(iter(paths))
            if len(self.index[p].ids or ()) >= 2:
                return "held-contested", None
            self.binding[i] = p
            return ("ok-unavailable" if self.index[p].state == "unavailable" else "ok"), p
        if len(paths) >= 2:
            if self._seen_by_resolution(i, paths):
                return "held-resolving", None     # the person's answer is still travelling by carrier
            return "held-settling", None
        if i in self.gone_ids:
            return "deleted", None
        if any(e.ids is None for e in self.index.values() if e.state == "unavailable"):
            return "pending-unavailable", None
        for p, e in sorted(self.index.items()):
            if e.ids and i in e.ids:
                return ("deleted" if e.state == "deleted" or i in self.gone_ids else "missing"), None
        return ("deleted" if i in self.gone_ids else "missing"), None

    # ---- explicit, verified writes
    def _write(self, path, rev, new_content, cause):
        f = self.d.fs.get(path)
        if f is None or chash(f.content) != rev:
            self.w.bump("precondition-refused")
            return False
        old_ids, new_ids = parse(f.content).ids, parse(new_content).ids
        if old_ids != new_ids and not cause.startswith("person") and not (cause == "engine-assign" and not old_ids):
            self.w.bump("automatic-id-rewrite")
        self.d.put(path, new_content, f.truth, cause)
        self.index[path] = Entry(parse(new_content).ids, chash(new_content), self.d.fs[path].inode, "present",
                                 self.d.fs[path].mtime)
        return True

    def assign_id(self, path):
        if path not in self.d.fs or not self.d.materialize(path):
            return None
        self.scan()
        f = self.d.fs[path]
        pr = parse(f.content)
        if pr.unreadable or pr.dup_key or len(pr.ids) > 1:
            return None
        if pr.ids:
            return pr.ids[0]
        if self.p.id_mode == "derived":
            known = self.id_paths()
            n = 0
            while derived_id(path, f.content, n) in known:
                n += 1
            nid = derived_id(path, f.content, n)
        else:
            nid = random_id(self.w.rng)
        if not self._write(path, chash(f.content), add_id(f.content, nid), "engine-assign"):
            return None
        self.receipts.append((path, nid))
        self.receipt_body[nid] = body_of(f.content)
        self.w.intent.setdefault(nid, f.truth)
        self.w.assignments.setdefault(f.truth, []).append((nid, self.d.name, self.w.now))
        return nid

    def cite(self, target, citer):
        if target == citer or citer not in self.d.fs or not self.d.materialize(citer):
            return None
        tid = self.assign_id(target)
        if tid is None:
            return None
        if self.resolve(tid)[0] not in ("ok", "ok-unavailable"):
            self.w.bump("cite-refused-held")
            return None
        f = self.d.fs[citer]
        if parse(f.content).unreadable:
            return None
        if self._write(citer, chash(f.content), f.content + f"\ncite: {tid}", "engine-cite"):
            self.w.citations.append((f.truth, tid))
            self.w.ref_intent[("cite", f.truth, tid)] = self.d.fs[target].truth
            return tid
        return None

    def link_row(self, row, target):
        tid = self.assign_id(target)
        if tid is None or self.resolve(tid)[0] not in ("ok", "ok-unavailable"):
            return None
        self.log({"op": "row", "row": row, "field": "note", "value": tid})
        self.w.ref_intent[("row", row, tid)] = self.d.fs[target].truth
        return tid

    def agent_save(self, path, by):
        if path not in self.d.fs or not self.d.materialize(path):
            return None
        f = self.d.fs[path]
        if parse(f.content).unreadable:
            return None
        if by == "id":
            i = self.assign_id(path)
            if i is None:
                return None
            ref = {"by": "id", "id": i, "truth": self.d.fs[path].truth, "saved_path": path}
        else:
            ref = {"by": "path", "path": path, "rev": chash(f.content), "inode": f.inode, "truth": f.truth}
        self.agent_refs.append(ref)
        return ref

    def agent_write(self, ref):
        """Returns 'written' / 'refused-<reason>'. Counts a misdirect when the bytes land on another note."""
        self.scan()
        if ref.get("held"):
            return "refused-held-ref"
        if ref["by"] == "id":
            st, path = self.resolve(ref["id"])
            if st not in ("ok", "ok-unavailable"):
                return "refused-" + st
            if not self.d.materialize(path):
                return "refused-offline"
            f = self.d.fs[path]
            rev = chash(f.content)
        else:
            path = ref["path"]
            f = self.d.fs.get(path)
            if f is None:
                return "refused-missing"
            if not self.d.materialize(path):
                return "refused-offline"
            f = self.d.fs[path]
            if chash(f.content) != ref["rev"] or (self.p.revision == "hash+inode" and f.inode != ref["inode"]):
                return "refused-stale"
            rev = ref["rev"]
        if parse(f.content).unreadable:
            return "refused-unreadable"
        if not self._write(path, rev, f.content + "\nagent: edit", "agent"):
            return "refused-stale"
        want = self.w.wanted(ref["truth"], ref.get("id"))
        if set(truth_parts(want)) & set(truth_parts(f.truth)) and f.truth != want:
            self.w.bump(f"agent-wrote-merged-{ref['by']}")
        elif f.truth != want:
            self.w.bump(f"agent-misdirect-{ref['by']}")
            if not any(k[1] in (ref.get("id"), path) for k in self.open_items):
                self.w.bump(f"agent-misdirect-{ref['by']}-silent")
        if ref["by"] == "path":
            ref["rev"] = chash(self.d.fs[path].content)
            ref["inode"] = self.d.fs[path].inode
        return "written"

    # ---- a person answers the queue (an oracle person: knows which file is which note)
    def person_resolve(self):
        self.scan()
        n = 0
        for i in sorted(self.contested):
            idp = self.id_paths()
            paths = sorted(idp.get(i, set()))
            want = self.w.intent.get(i)
            keep = [p for p in paths if self.d.fs.get(p) and want in truth_parts(self.d.fs[p].truth)]
            desc = [p for p in paths if self.d.fs.get(p) and want in _ancestors(self.w, self.d.fs[p].truth)]
            if keep:
                keeper = sorted(keep, key=lambda p: (base_of_conflict(p) is not None, p))[0]
            elif desc:                    # the note is gone; the person says its copy continues it
                keeper = desc[0]
                self.w.retarget[i] = (want, self.d.fs[keeper].truth)
                self.w.intent[i] = self.d.fs[keeper].truth
                self.w.bump("person-retargeted")
            elif paths:
                keeper = paths[0]
            else:
                keeper = None
            split = {}
            keep_truths = set(truth_parts(self.d.fs[keeper].truth)) if keeper else set()
            if i in self.w.retarget:
                keep_truths.add(self.w.retarget[i][0])
            for p in paths:
                if p == keeper or p not in self.d.fs or not self.d.materialize(p):
                    continue
                f = self.d.fs[p]
                if keeper and f.truth == self.d.fs[keeper].truth:
                    self.d.delete(p, "person-plainkeep")      # a conflict copy of the same note
                    self.confirmed.add(p)
                    self.log({"op": "confirmed-delete", "path": p, "ids": []})
                else:
                    nid = random_id(self.w.rng)
                    c = add_id(drop_id(f.content, i), nid)
                    if self._write(p, chash(f.content), c, "person-new-id"):
                        self.w.intent[nid] = f.truth
                        split[p] = nid
                        self._retarget_refs(i, nid, set(truth_parts(f.truth)))
            self._retire_refs(i, keep_truths)
            if keeper and keeper in self.d.fs and self.d.materialize(keeper):
                f = self.d.fs[keeper]
                others = [x for x in parse(f.content).ids if x != i]
                if others:
                    c = f.content
                    for o in others:
                        c = drop_id(c, o)
                    self._write(keeper, chash(f.content), c, "person-dedupe-key")
                    for o in others:
                        self.competing.setdefault(o, keeper)
            self.log({"op": "resolve", "id": i, "paths": sorted(set(paths) | self.contested.get(i, set())),
                      "keeper": keeper, "split": split})
            n += 1
        self.scan()
        for lost in sorted(self.competing):
            path = self.competing[lost]
            if path not in self.d.fs or not self.d.materialize(path):
                continue
            f = self.d.fs[path]
            ids = parse(f.content).ids
            if self.w.intent.get(lost) not in truth_parts(f.truth):
                holders = {x for q, g in self.d.fs.items() if is_note(q) and not g.placeholder
                           and lost in parse(g.content).ids for x in truth_parts(g.truth)}
                self._retire_refs(lost, holders)                                       # another note took the path: nothing to repair
            elif not ids:                                     # the id line was overwritten: write it again
                self._write(path, chash(f.content), add_id(f.content, lost), "person-reapply-id")
            else:
                self._retarget_refs(lost, ids[0], set(truth_parts(f.truth)))
            self.log({"op": "resolve", "id": lost, "paths": [path]})
            n += 1
        return n

    def _retire_refs(self, i, keep_truths):
        """References meant for a note that no longer exists: the person marks them gone (not re-pointed)."""
        w = self.w
        for p in sorted(self.d.fs):
            if not is_note(p) or not self.d.materialize(p):
                continue
            g = self.d.fs[p]
            lines = g.content.split("\n")
            if f"cite: {i}" not in lines or w.wanted(_cite_intent(w, g.truth, i), i) in keep_truths:
                continue
            c = "\n".join(f"gone: {i}" if l == f"cite: {i}" else l for l in lines)
            self._write(p, chash(g.content), c, "person-retire-cite")
        for rid, row in sorted(self.table.items()):
            if row.get("note", (None, None))[1] == i:
                it = w.wanted(w.ref_intent.get(("row", rid, i), w.intent.get(i)), i)
                if it not in keep_truths:
                    self.log({"op": "row", "row": rid, "field": "note", "value": None})
        for r in self.agent_refs:
            if r.get("id") == i and w.wanted(r["truth"], i) not in keep_truths:
                r["held"] = True

    def _retarget_refs(self, old, new, want_truths):
        """A person re-points the references meant for a note (by their intent) from id `old` to id `new`."""
        w = self.w
        for p in sorted(self.d.fs):
            if not is_note(p) or not self.d.materialize(p):
                continue
            g = self.d.fs[p]
            lines = g.content.split("\n")
            if f"cite: {old}" not in lines:
                continue
            if _cite_intent(w, g.truth, old) not in want_truths:
                continue
            c = "\n".join(f"cite: {new}" if l == f"cite: {old}" else l for l in lines)
            if self._write(p, chash(g.content), c, "person-retarget-cite"):
                w.ref_intent[("cite", g.truth, new)] = _cite_intent(w, g.truth, old)
        for r in self.agent_refs:
            if r.get("id") == old and w.wanted(r["truth"], old) in want_truths:
                r["id"] = new
        for rid, row in sorted(self.table.items()):
            if row.get("note", (None, None))[1] == old:
                it = w.ref_intent.get(("row", rid, old), w.intent.get(old))
                if it in want_truths:
                    self.log({"op": "row", "row": rid, "field": "note", "value": new})
                    w.ref_intent[("row", rid, new)] = it

    def person_fix_markers(self):
        for p in sorted(self.d.unresolved):
            f = self.d.fs.get(p)
            if f is None:
                self.d.unresolved.discard(p)
                continue
            self.fixes = getattr(self, "fixes", {})
            self.fixes[p] = self.fixes.get(p, 0) + 1
            drop = "a" if self.fixes[p] == 1 else "b"   # first their own side; if that conflicts again, ours
            out, side = [], None
            for l in f.content.split("\n"):
                if l.startswith(MARK[0]):
                    side = "a"
                elif l.startswith(MARK[1]) and side:
                    side = "b"
                elif l.startswith(MARK[2]):
                    side = None
                elif side != drop:
                    out.append(l)
            self.d.put(p, "\n".join(out), f.truth, "person-fix-markers")
            self.d.unresolved.discard(p)



# ------------------------------------------------------------------------------------------- history
TITLES = ["Kitchen plan", "Buy milk", "Ideas", "Meeting", "Untitled", "Reading list", "Trip", "Budget"]


def _notes(d):
    return [p for p in sorted(d.fs) if is_note(p) and not p.startswith("templates/")]


PROFILES = {
    # adversarial: frequent concurrent edits, renames and offline phases (what the invariants are tested on)
    "adversarial": dict(create=8, create_pk=4, edit=20, edit_header=3, rename=7, delete=3, finder_copy=2,
                        template_id=1, cite=9, agent_save=4, agent_write=6, row=6, toggle=6, scan=12, tick=26,
                        resolve=1, flush=5, reuse=2, fix_markers=2),
    # calm: one person, mostly one device at a time, carrier usually connected
    "calm": dict(create=6, create_pk=3, edit=14, edit_header=1, rename=2, delete=1, finder_copy=0.5,
                 template_id=0.3, cite=6, agent_save=3, agent_write=5, row=5, toggle=1.5, scan=12, tick=60,
                 resolve=1, flush=5, reuse=0.5, fix_markers=2),
}


def run_history(seed, kind, policy=None, steps=160, trace=False, profile="adversarial"):
    """One random carrier history over laptop A, desktop B, phone C. Returns a dict of measurements."""
    policy = policy or Policy()
    w = World(seed, kind, policy)
    rng = w.rng
    for n in ("A", "B", "C"):
        w.add_device(n)
    B = w.devices["B"]
    for t in TITLES[:5]:
        B.put(f"{t}.md", f"# {t}\nline one", w.new_truth(), "user")
    w.quiesce()
    for d in w.sorted_devices():
        d.engine.scan()
    rows = 0
    acts = [(k.replace("_", "-"), v) for k, v in PROFILES[profile].items()]
    names, weights = zip(*acts)
    results = {"agent": {}}
    for _ in range(steps):
        a = rng.choices(names, weights)[0]
        d = rng.choice(w.sorted_devices())
        e = d.engine
        notes = _notes(d)
        if a in ("create", "create-pk", "template-id", "reuse"):
            title = rng.choice(TITLES)
            path = f"{title}.md"
            if a == "reuse" or (a == "create" and rng.random() < 0.3):
                path, content = "Untitled.md", ""
            else:
                content = f"# {title}\n{rng.random():.6f}"
            if path in d.fs:
                k = 1
                while f"{path[:-3]} {k}.md" in d.fs:
                    k += 1
                path = f"{path[:-3]} {k}.md"
            if a == "template-id":
                content = "---\ntype: meeting\nid: pk_templatetemplatetemp\n---\n# Meeting"
                if "templates/Meeting.md" not in d.fs:
                    d.put("templates/Meeting.md", content, "template-file", "user")
                pass
            if a == "create-pk" and policy.create_with_id:
                truth = w.new_truth()
                nid = random_id(rng)
                content = add_id(content, nid)
                w.intent[nid] = truth
                d.put(path, content, truth, "plainkeep-create")
            else:
                truth = w.new_truth()
                if a == "template-id":
                    w.intent.setdefault("pk_templatetemplatetemp", truth)
                    w.copies.append(("template", truth, "pk_templatetemplatetemp"))
                d.put(path, content, truth, "user")
        elif a in ("edit", "edit-header") and notes:
            p = rng.choice(notes)
            if p in d.unresolved or not d.materialize(p):
                continue
            f = d.fs[p]
            lines = f.content.split("\n")
            if a == "edit-header":
                c = add_id(f.content, "x").replace("id: x", f"tag: t{rng.randint(1, 9)}")
            elif len(lines) > 2 and rng.random() < 0.5:
                j = rng.randrange(len(lines))
                if lines[j].startswith(("---", "id:", "cite:")):
                    continue
                lines[j] = lines[j] + " ed"
                c = "\n".join(lines)
            else:
                c = f.content + f"\nnote {rng.randint(1, 999)}"
            d.put(p, c, f.truth, "user")
        elif a == "rename" and notes:
            p = rng.choice(notes)
            if p in d.unresolved:
                continue
            q = f"{rng.choice(TITLES)} {rng.randint(1, 3)}.md" if rng.random() < 0.8 else f"archive/{p}"
            if q in d.fs or q == p:
                continue
            truth = d.fs[p].truth
            logged = policy.plugin and rng.random() < 0.7    # renamed in Obsidian (with plugin) vs Finder
            w.moves.setdefault(truth, []).append((p, q, logged))
            d.rename(p, q, "obsidian" if logged else "finder")
        elif a == "delete" and notes:
            p = rng.choice(notes)
            if rng.random() < 0.6 and policy.plugin:
                e.confirmed.add(p)
                gone = list(parse(d.fs[p].content).ids) if not d.fs[p].placeholder else \
                    list((e.index.get(p) and e.index[p].ids) or ())
                d.delete(p, "obsidian")
                e.log({"op": "confirmed-delete", "path": p, "ids": gone})
            else:
                d.delete(p, "finder")
        elif a == "finder-copy" and notes:
            p = rng.choice(notes)
            if not d.materialize(p):
                continue
            f = d.fs[p]
            q = p[:-3] + " copy.md"
            if q in d.fs:
                continue
            nt = w.new_truth()
            w.copy_of[nt] = f.truth
            for i in parse(f.content).ids:
                w.copies.append((f.truth, nt, i))
            d.put(q, f.content, nt, "finder-copy")
        elif a == "cite" and len(notes) >= 2:
            t, c = rng.sample(notes, 2)
            e.cite(t, c)
        elif a == "agent-save" and notes:
            e.agent_save(rng.choice(notes), rng.choice(["id", "path"]))
        elif a == "agent-write" and e.agent_refs:
            r = rng.choice(e.agent_refs)
            out = e.agent_write(r)
            results["agent"][out] = results["agent"].get(out, 0) + 1
            if out == "written":
                w.bump(f"agent-written-{r['by']}")
        elif a == "row":
            rows += 1
            rid = f"r{rows}"
            e.log({"op": "row", "row": rid, "field": "amount", "value": rng.randint(1, 500)})
            if notes and rng.random() < 0.5:
                e.link_row(rid, rng.choice(notes))
            if rows > 1 and rng.random() < 0.5:
                e.log({"op": "row", "row": f"r{rng.randint(1, rows - 1)}", "field": "amount",
                       "value": rng.randint(1, 500)})
        elif a == "toggle":
            if d.name == "C":
                d.online = rng.random() < 0.4
            else:
                d.online = rng.random() < 0.8
        elif a == "scan":
            e.scan()
            e.read_log()
        elif a == "tick":
            w.tick()
        elif a == "resolve":
            e.person_resolve()
        elif a == "flush":
            e.flush_log()
        elif a == "fix-markers":
            e.person_fix_markers()
    # quiesce: everyone online, every log flushed, markers fixed by a person, carrier drained
    for _ in range(3):
        for d in w.sorted_devices():
            d.engine.person_fix_markers()
            d.engine.flush_log()
        w.quiesce()
        for d in w.sorted_devices():
            d.engine.scan()
            d.engine.read_log()
    if rng.random() < 0.3:
        w.carrier.dup_segment()
        w.quiesce()
    for _ in range(4):                            # until no device holds an unflushed log operation
        for d in w.sorted_devices():
            d.engine.flush_log()
        w.quiesce()
        for d in w.sorted_devices():
            d.engine.read_log()
            d.engine.scan()
        if not any(d.engine.outbox for d in w.sorted_devices()):
            break
    results["unflushed_ops_before_fresh"] = sum(len(d.engine.outbox) for d in w.sorted_devices())
    results["pre"] = evaluate(w, "pre")
    results["v10"] = classify_v10(w)
    # fresh peer: files by carrier (iCloud: some evicted), log by segments
    Fd = w.add_device("F")
    for p in sorted(w.carrier.files):
        w.carrier._to(Fd, p)
    w.carrier.deliver(force=True)
    if kind == "icloud":
        for p in sorted(Fd.fs):
            if rng.random() < 0.3:
                Fd.fs[p] = replace(Fd.fs[p], placeholder=True)
    Fd.online = False
    Fd.engine.read_log()                      # offline: evicted segments wait
    Fd.online = True
    Fd.engine.read_log()
    Fd.engine.scan()
    results["fresh"] = fresh_check(w, Fd)
    # a person answers every item on B, then everything settles again
    for _ in range(2):
        B.engine.scan()
        B.engine.read_log()
        B.engine.person_resolve()
        B.engine.flush_log()
        w.quiesce()
        for d in w.sorted_devices():
            d.engine.read_log()
            d.engine.scan()
    results["post"] = evaluate(w, "post")
    results["stats"] = dict(w.stats)
    results["audit"] = audit_counts(w)
    results["converged"] = all(
        {p: f.content for p, f in d.fs.items()} == {p: f.content for p, f in B.fs.items()}
        for d in w.sorted_devices() if d.name != "F")
    results["items"] = {}
    for d in w.sorted_devices():
        for k, v in d.engine.items_raised.items():
            results["items"][k] = results["items"].get(k, 0) + v
    return results


def audit_counts(w):
    out = {}
    for dev, op, path, cause in w.audit:
        if op == "del":
            out[f"del:{cause}"] = out.get(f"del:{cause}", 0) + 1
        elif cause.startswith(("engine", "agent", "person")):
            out[f"write:{cause}"] = out.get(f"write:{cause}", 0) + 1
    out["scan-mutations"] = w.stats.get("scan-mutations", 0)
    out["engine-deletes"] = sum(1 for _, op, _, c in w.audit if op == "del" and c.startswith("engine"))
    return out


def _cite_intent(w, citer_truth, i):
    seen = set()
    stack = list(truth_parts(citer_truth))
    while stack:
        c = stack.pop()
        if c in seen:
            continue
        seen.add(c)
        k = ("cite", c, i)
        if k in w.ref_intent:
            return w.ref_intent[k]
        if c in w.copy_of:
            stack.append(w.copy_of[c])
    return w.intent.get(i)


def _alive(w, truth):
    for d in w.sorted_devices():
        for p, f in d.fs.items():
            if is_note(p) and truth in truth_parts(f.truth):
                return True
    return False


def _ancestors(w, t):
    out = []
    while t in w.copy_of:
        t = w.copy_of[t]
        out.append(t)
    return out


def misdirect_cause(w, i, got, want):
    tmpl = {c[1] for c in w.copies if c[0] == "template"}
    alive = _alive(w, want)
    derived_twice = len({x for x, a in w.assignments.items() if any(y[0] == i for y in a)}) > 1
    if derived_twice:
        base = "one derived id given to two different notes (same path, same bytes)"
    elif got in tmpl and want in tmpl:
        base = "template instances share the id"
    elif want in _ancestors(w, got) or got in _ancestors(w, want):
        base = "Finder copy holds the id"
    else:
        base = "other"
    base += ", intended note " + ("still exists" if alive else "gone everywhere")
    if i in w.settled_ids:
        base += ", two paths seen and settled inside the hold"
    return base


def evaluate(w, tag):
    """Resolve every durable reference on every device. Classify against the truth (sim only):
    ok / MISDIRECT (another note) / merged (a carrier merged the intended note with another into one file) /
    held-* / missing / deleted / pending-unavailable."""
    out = {"misdirect_detail": [], "refs": {}, "misdirect": 0, "misdirect_silent": 0, "race": {},
           "race_truths": 0, "lost_citation_lines": 0}
    Bd = w.devices["B"]
    lost_ids = set()
    for truth, asg in w.assignments.items():
        ids = sorted({x[0] for x in asg})
        if len(ids) >= 2:
            out["race_truths"] += 1
            held = {i for p, f in Bd.fs.items() if is_note(p) and truth in truth_parts(f.truth)
                    for i in parse(f.content).ids}
            lost_ids |= set(ids) - held
    out["race_lost_ids"] = len(lost_ids)
    present_cites = set()
    for d in w.sorted_devices():
        e = d.engine
        refs = []
        for p in _notes(d):
            f = d.fs[p]
            if f.placeholder:
                continue
            for i in parse(f.content).cites:
                refs.append(("cite", i, _cite_intent(w, f.truth, i)))
                for part in truth_parts(f.truth):
                    present_cites.add((part, i))
                    if part in w.copy_of:
                        present_cites.add((w.copy_of[part], i))
        for r in e.agent_refs:
            if r["by"] == "id" and not r.get("held"):
                refs.append(("agent", r["id"], r["truth"]))
            elif r["by"] == "id":
                out["refs"]["agent-held-ref"] = out["refs"].get("agent-held-ref", 0) + 1
        for rid, row in sorted(e.table.items()):
            if "note" in row and row["note"][1] is not None:
                i = row["note"][1]
                refs.append(("row", i, w.ref_intent.get(("row", rid, i), w.intent.get(i))))
        for kind, i, want in refs:
            want = w.wanted(want, i)
            st, p = e.resolve(i)
            cls = st
            if st in ("ok", "ok-unavailable"):
                got = d.fs[p].truth
                if got == want:
                    cls = "ok"
                elif set(truth_parts(want)) & set(truth_parts(got)):
                    cls = "merged-by-carrier"
                else:
                    cls = "MISDIRECT"
                    out["misdirect"] += 1
                    silent = not any(k[1] in (i, p) for k in e.open_items)
                    out["misdirect_silent"] += silent
                    out["misdirect_detail"].append((d.name, kind, i, p, got, want, silent))
                    cause = misdirect_cause(w, i, got, want)
                    out.setdefault("misdirect_cause", {})
                    out["misdirect_cause"][cause] = out["misdirect_cause"].get(cause, 0) + 1
            out["refs"][cls] = out["refs"].get(cls, 0) + 1
            if i in lost_ids:
                out["race"][cls] = out["race"].get(cls, 0) + 1
    out["lost_citation_lines"] = len(set(w.citations) - present_cites)
    return out


def classify_v10(w):
    """What 0.10 §27.8 would have done with each item B holds at quiescence (an oracle over the truth and the
    rename history, not a re-run of review5/sync/paths10.py)."""
    B = w.devices["B"].engine
    out = {}
    idp = B.id_paths()

    def put(k):
        out[k] = out.get(k, 0) + 1
    for i in sorted(B.contested):
        paths = sorted(idp.get(i, set()))
        truths = {w.devices["B"].fs[p].truth for p in paths if p in w.devices["B"].fs}
        if len(paths) <= 1:
            dup = any(len(B.index[p].ids or ()) >= 2 for p in paths)
            put("dup-key header (two ids in one file): 0.10 n/a, derived arrival id" if dup else
                "contest still held after one copy left (sticky)")
            continue
        if len(truths) > 1:
            put("different notes share an id (Finder copy/template): 0.10 also reports")
            continue
        t = next(iter(truths))
        mv = w.moves.get(t, [])
        conf = [p for p in paths if base_of_conflict(p)]
        logged = {x for a, b, lg in mv if lg for x in (a, b)}
        if conf:
            put("carrier conflict copy of one note: 0.10 sibling in custody, refs kept resolving")
        elif all(p in logged for p in paths):
            put("rename + late edit / concurrent rename, logged: 0.10 former chain recovered automatically")
        else:
            put("rename not logged (Finder): 0.10 also reports duplicate-id")
    Bfs = w.devices["B"].fs
    for i in sorted(B.competing):
        p = B.competing[i]
        f = Bfs.get(p)
        want = w.intent.get(i)
        if f is None:
            put("id-competing: path gone")
        elif want not in truth_parts(f.truth):
            put("id-competing: a different note now at the path (path reuse)")
        elif parse(f.content).ids:
            put("id-competing: first-assignment race (another id won the header); 0.10 F4 derived id "
                "avoided it only when both devices held the same bytes")
        else:
            put("id-competing: the id line was lost to a carrier conflict (concurrent edit won); 0.10 kept "
                "both header values as a conflict")
    for p, e in sorted(B.index.items()):
        if e.state == "missing" and e.ids:
            put("missing (absent, id): 0.10 absence item aging out to a logged delete (S8)")
        if e.state == "unavailable":
            put("unavailable placeholder: same in 0.10")
    return out


def fresh_check(w, Fd):
    """Table rows reach a fresh peer exactly once; the log carries no Markdown operation."""
    all_ops = {}
    for d in w.sorted_devices():
        if d.name == "F":
            continue
        for k in d.engine.applied:
            all_ops[k] = 1
    kinds = set()
    for p, (f, v) in w.carrier.files.items():
        if p.startswith(LOG_PREFIX):
            for line in f.content.split("\n"):
                if line:
                    kinds.add(json.loads(line)["op"])
    ref = w.devices["B"].engine.table
    return {"ops_total": len(all_ops), "ops_applied": len(Fd.engine.applied),
            "missing_ops": len(set(all_ops) - Fd.engine.applied),
            "dup_skips": Fd.engine.dup_skips,
            "table_equal_B": Fd.engine.table == ref,
            "tables_equal_all": all(d.engine.table == ref for d in w.sorted_devices()),
            "log_kinds": sorted(kinds), "markdown_ops_in_log": len(kinds - LOG_KINDS)}


# ------------------------------------------------------------------------------------------ scenarios
def make_world(kind, policy=None, seed=0, devices=("A", "B", "C")):
    w = World(seed, kind, policy or Policy())
    for n in devices:
        w.add_device(n)
    return w


def note(w, dev, path, content):
    truth = w.new_truth()
    w.devices[dev].put(path, content, truth, "user")
    return truth


def settle(w, all_online=True, rounds=2):
    for _ in range(rounds):
        for d in w.sorted_devices():
            if d.online or all_online:
                d.engine.person_fix_markers()
                d.engine.flush_log()
        w.quiesce(all_online=all_online)
        for d in w.sorted_devices():
            if d.online:
                d.engine.read_log()
                for _ in range(w.policy.hold_scans + 2):
                    d.engine.scan()


def view(w, i):
    """Per device: the paths holding id i, and how a reference to i resolves."""
    out = {}
    for d in w.sorted_devices():
        e = d.engine
        e.scan()
        st, p = e.resolve(i)
        out[d.name] = {"paths": sorted(e.id_paths().get(i, set())), "resolve": st,
                       "to_truth": d.fs[p].truth if p else None}
    return out


def items(w):
    out = {}
    for d in w.sorted_devices():
        out[d.name] = sorted({k for k, _ in d.engine.open_items})
    return out


def engine_writes(w, paths=None):
    return sum(1 for dev, op, p, c in w.audit if c.startswith(("engine-assign", "engine-cite", "agent"))
               and (paths is None or p in paths))


def scenario_rename_edit(kind):
    """Invariant 2. A renames a cited note (Obsidian), the phone C edits it at the old path offline."""
    w = make_world(kind)
    tN = note(w, "B", "Kitchen plan.md", "# Kitchen plan\nline one")
    note(w, "B", "Log.md", "# Log")
    settle(w)
    i = w.devices["B"].engine.cite("Kitchen plan.md", "Log.md")
    settle(w)
    C = w.devices["C"]
    C.online = False
    A = w.devices["A"]
    A.rename("Kitchen plan.md", "Kitchen.md", "obsidian")
    w.moves.setdefault(tN, []).append(("Kitchen plan.md", "Kitchen.md", True))
    settle(w, all_online=False)
    C.put("Kitchen plan.md", C.fs["Kitchen plan.md"].content + "\nphone edit", tN, "user")
    C.online = True
    settle(w)
    v = view(w, i)
    misdirect = sum(1 for x in v.values() if x["resolve"] == "ok" and x["to_truth"] != tN)
    has_edit = any("phone edit" in f.content for d in w.sorted_devices() for f in d.fs.values())
    return {"id_paths_B": v["B"]["paths"], "resolve": {k: x["resolve"] for k, x in v.items()},
            "misdirect": misdirect, "phone_edit_kept": has_edit, "items_B": items(w)["B"],
            "scan_mutations": w.stats.get("scan-mutations", 0), "stats": dict(w.stats)}


def scenario_concurrent_rename(kind):
    w = make_world(kind)
    tN = note(w, "B", "Kitchen plan.md", "# Kitchen plan\nline one")
    note(w, "B", "Log.md", "# Log")
    settle(w)
    i = w.devices["B"].engine.cite("Kitchen plan.md", "Log.md")
    settle(w)
    A, C = w.devices["A"], w.devices["C"]
    C.online = False
    A.rename("Kitchen plan.md", "Kitchen.md", "obsidian")
    settle(w, all_online=False)
    C.rename("Kitchen plan.md", "Kitchen ideas.md", "obsidian")
    C.online = True
    settle(w)
    v = view(w, i)
    return {"id_paths_B": v["B"]["paths"], "resolve": {k: x["resolve"] for k, x in v.items()},
            "misdirect": sum(1 for x in v.values() if x["resolve"] == "ok" and x["to_truth"] != tN),
            "items_B": items(w)["B"]}


def scenario_race(kind, mode="detect", last="C", phone_edits=False):
    """Invariant 3. A and the offline phone C each give the id-less `Trip.md` an id and cite it."""
    pol = Policy()
    if mode == "none":
        pol.detect_receipt = pol.detect_copy = False
    if mode.startswith("derived"):
        pol.id_mode = "derived"
    w = make_world(kind, pol)
    if mode == "create-with-id":
        tN = w.new_truth()
        nid = random_id(w.rng)
        w.devices["B"].put("Trip.md", add_id("# Trip\nline one", nid), tN, "plainkeep-create")
        w.intent[nid] = tN
    else:
        tN = note(w, "B", "Trip.md", "# Trip\nline one")
    note(w, "B", "A cites.md", "# A cites")
    note(w, "B", "C cites.md", "# C cites")
    settle(w)
    A, C = w.devices["A"], w.devices["C"]
    C.online = False
    if phone_edits:
        C.put("Trip.md", C.fs["Trip.md"].content + "\nphone line", tN, "user")
    order = [("A", "A cites.md"), ("C", "C cites.md")]
    if last == "A":
        order.reverse()
    ids = {}
    for dev, citer in order:
        w.now += 1
        ids[dev] = w.devices[dev].engine.cite("Trip.md", citer)
    settle(w, all_online=False)
    C.online = True
    settle(w)
    out = {"ids_distinct": len(set(ids.values())), "files_B": {}}
    for p, f in sorted(w.devices["B"].fs.items()):
        if is_note(p) and parse(f.content).ids:
            out["files_B"][p] = list(parse(f.content).ids)
    res = {}
    mis = 0
    for dev, i in sorted(ids.items()):
        for d in w.sorted_devices():
            d.engine.scan()
            st, p = d.engine.resolve(i)
            res[f"{dev}'s ref on {d.name}"] = st
            if st == "ok" and d.fs[p].truth != tN:
                mis += 1
    out["refs"] = res
    out["misdirect"] = mis
    out["competing_items"] = {d.name: sorted(i for k, i in d.engine.open_items if k == "id-competing")
                              for d in w.sorted_devices()}
    out["detected_on"] = sorted(n for n, v in out["competing_items"].items() if v)
    # a person answers on B; every reference should then resolve to the note
    B = w.devices["B"]
    B.engine.person_resolve()
    settle(w)
    post = {}
    for d in w.sorted_devices():
        for p, f in sorted(d.fs.items()):
            if is_note(p) and not f.placeholder:
                for i in parse(f.content).cites:
                    st, q = d.engine.resolve(i)
                    k = "ok" if st == "ok" and d.fs[q].truth == tN else st
                    post[k] = post.get(k, 0) + 1
    out["after_person_on_B"] = post
    return out


def scenario_path_reuse(kind, revision="hash+inode", same_content=True, where="local"):
    """Invariant 4. An agent saved `Untitled.md` by path + revision; the note is renamed and a new note
    takes the old name. The agent's next write must be refused, never land on the new note."""
    pol = Policy(revision=revision)
    w = make_world(kind, pol)
    c0 = "" if same_content else "# Plan\ndraft"
    t0 = note(w, "B", "Untitled.md", c0)
    settle(w)
    A = w.devices["A"]
    ref = A.engine.agent_save("Untitled.md", "path")
    X = A if where == "local" else w.devices["B"]
    X.rename("Untitled.md", "Plan.md", "obsidian")
    t1 = w.new_truth()
    X.put("Untitled.md", "" if same_content else "# Groceries", t1, "user")
    settle(w)
    ino_changed = A.fs["Untitled.md"].inode != ref["inode"]
    out = A.engine.agent_write(ref)
    settle(w)
    landed = sorted({d.name for d in w.sorted_devices() for p, f in d.fs.items()
                     if "agent: edit" in f.content and p == "Untitled.md"})
    plan = any("agent: edit" in f.content for d in w.sorted_devices() for p, f in d.fs.items() if p == "Plan.md")
    return {"agent_write": out, "edit_landed_in_new_Untitled_on": landed, "edit_reached_renamed_note": plan,
            "inode_changed_on_A": ino_changed}


def scenario_false_refusal(kind, revision):
    """The carrier re-downloads identical bytes (new inode, as Dropbox/iCloud replace files atomically)."""
    w = make_world(kind, Policy(revision=revision))
    note(w, "B", "Untitled.md", "# Plan")
    settle(w)
    A = w.devices["A"]
    ref = A.engine.agent_save("Untitled.md", "path")
    A.fs["Untitled.md"] = replace(A.fs["Untitled.md"], inode=w.new_inode())
    return {"agent_write": A.engine.agent_write(ref)}


def scenario_duplicates(kind, variant):
    """Invariant 5. Finder copy / template with an id / copy then delete the original."""
    pol = Policy()
    if variant.endswith("hold0"):
        pol.hold_scans = 0
    w = make_world(kind, pol)
    tN = note(w, "B", "Meeting.md", "# Meeting\nagenda")
    note(w, "B", "Log.md", "# Log")
    settle(w)
    B = w.devices["B"]
    i = B.engine.cite("Meeting.md", "Log.md")
    settle(w)
    before = len(w.audit)
    A = w.devices["A"]
    if variant.startswith("finder-copy"):
        nt = w.new_truth()
        w.copy_of[nt] = tN
        A.put("Meeting copy.md", A.fs["Meeting.md"].content, nt, "finder-copy")
    elif variant == "template":
        tid = "pk_templatetemplatetemp"
        A.put("templates/Meeting.md", f"---\ntype: meeting\nid: {tid}\n---\n# {{{{title}}}}", "tmpl", "user")
        t1, t2 = w.new_truth(), w.new_truth()
        A.put("Standup.md", f"---\ntype: meeting\nid: {tid}\n---\n# Standup", t1, "obsidian-template")
        w.intent[tid] = t1
        A.engine.cite("Standup.md", "Log.md")
        w.ref_intent[("cite", w.devices["A"].fs["Log.md"].truth, tid)] = t1
        settle(w)
        A.put("Retro.md", f"---\ntype: meeting\nid: {tid}\n---\n# Retro", t2, "obsidian-template")
        i = tid
    elif variant.startswith("copy-then-"):
        nt = w.new_truth()
        w.copy_of[nt] = tN
        A.put("Meeting copy.md", A.fs["Meeting.md"].content, nt, "finder-copy")
        if "obsidian" in variant:
            A.engine.confirmed.add("Meeting.md")
            A.engine.log({"op": "confirmed-delete", "path": "Meeting.md", "ids": [i]})
            A.delete("Meeting.md", "obsidian")
        else:
            A.delete("Meeting.md", "finder")
    settle(w)
    v = view(w, i)
    writes = [x for x in w.audit[before:] if x[3].startswith(("engine", "agent")) and not x[3] == "engine-log"
              and x[3] != "engine-cite"]
    want = tN if variant != "template" else w.intent[i]
    return {"id_paths_B": v["B"]["paths"], "resolve": {k: x["resolve"] for k, x in v.items()},
            "to_other_note": sum(1 for x in v.values() if x["resolve"] == "ok" and x["to_truth"] != want),
            "engine_rewrites": len(writes), "items_B": items(w)["B"],
            "scan_mutations": w.stats.get("scan-mutations", 0)}


def scenario_fresh_peer(kind, seed=7):
    """Invariant 6. Rows reach a fresh peer exactly once while files go by carrier: a duplicated segment,
    out-of-order delivery, evicted segments (iCloud), the peer offline at first read."""
    w = make_world(kind, seed=seed)
    rng = w.rng
    note(w, "B", "Invoice.md", "# Invoice")
    settle(w)
    n = 0
    for step in range(60):
        d = rng.choice(w.sorted_devices())
        n += 1
        d.engine.log({"op": "row", "row": f"r{rng.randint(1, 15)}", "field": rng.choice(["amount", "status"]),
                      "value": rng.randint(1, 99)})
        if rng.random() < 0.3:
            d.engine.flush_log()
        if rng.random() < 0.4:
            w.tick()
    for d in w.sorted_devices():
        d.engine.flush_log()
    w.quiesce()
    w.carrier.dup_segment()
    w.carrier.dup_segment()
    w.quiesce()
    for d in w.sorted_devices():
        d.engine.read_log()
    Fd = w.add_device("F")
    segs = sorted(p for p in w.carrier.files)
    rng.shuffle(segs)                       # out-of-order arrival
    for p in segs:
        w.carrier._to(Fd, p)
    w.carrier.deliver(force=True)
    for p in sorted(Fd.fs):
        if rng.random() < 0.5:
            Fd.fs[p] = replace(Fd.fs[p], placeholder=True)
    Fd.online = False
    Fd.engine.read_log()
    applied_offline = len(Fd.engine.applied)
    Fd.online = True
    Fd.engine.read_log()
    Fd.engine.read_log()
    r = fresh_check(w, Fd)
    r["ops_generated"] = n
    r["applied_while_offline_with_placeholders"] = applied_offline
    r["notes_on_F_from_carrier"] = sum(1 for p in Fd.fs if is_note(p))
    return r


def scenario_absence(kind):
    """Missing file vs evicted placeholder vs confirmed delete; 0 deletes from absence."""
    w = make_world(kind, devices=("A", "B", "C"))
    tX = note(w, "B", "X.md", "# X")
    tY = note(w, "B", "Y.md", "# Y")
    tZ = note(w, "B", "Z.md", "# Z")
    note(w, "B", "Log.md", "# Log")
    settle(w)
    B = w.devices["B"]
    ids = {p: B.engine.cite(p, "Log.md") for p in ("X.md", "Y.md", "Z.md")}
    settle(w)
    A, C = w.devices["A"], w.devices["C"]
    A.delete("X.md", "finder")                                    # nobody saw why
    C.fs["Y.md"] = replace(C.fs["Y.md"], placeholder=True)         # evicted on C (Optimise Storage)
    A.engine.confirmed.add("Z.md")
    A.engine.log({"op": "confirmed-delete", "path": "Z.md", "ids": [ids["Z.md"]]})
    A.delete("Z.md", "obsidian")
    settle(w)
    Fd = w.add_device("F")
    for p in sorted(w.carrier.files):
        w.carrier._to(Fd, p)
    w.carrier.deliver(force=True)
    Fd.fs["Y.md"] = replace(Fd.fs["Y.md"], placeholder=True)      # a fresh Mac: never downloaded
    Fd.engine.read_log()
    out = {}
    for d in w.sorted_devices():
        d.engine.scan()
        out[d.name] = {p: d.engine.resolve(i)[0] for p, i in sorted(ids.items())}
    out["engine_deletes"] = sum(1 for _, op, _, c in w.audit if op == "del" and c.startswith("engine"))
    out["scan_mutations"] = w.stats.get("scan-mutations", 0)
    return out


def scenario_naive_binding(kind, naive):
    """Ablation: resolving an id through the last binding without reading the header."""
    w = make_world(kind, Policy(naive_binding=naive))
    tN = note(w, "B", "Plan.md", "# Plan")
    settle(w)
    A = w.devices["A"]
    ref = A.engine.agent_save("Plan.md", "id")
    settle(w)
    A.engine.resolve(ref["id"])
    B = w.devices["B"]
    B.rename("Plan.md", "Plan 2026.md", "obsidian")
    note(w, "B", "Plan.md", "# Another plan")
    settle(w)
    out = A.engine.agent_write(ref)
    return {"agent_write": out, "wrote_to_other_note": w.stats.get("agent-misdirect-id", 0)}


def scenario_git_rename_follow():
    """git: A renames, C edits the old path offline, C pulls (merge-ort follows the rename)."""
    return scenario_rename_edit("git")


# ---------------------------------------------------------------------------------------- aggregation
def random_batch(kinds=KINDS, seeds=range(1, 51), policy_fn=Policy, steps=160, profile="adversarial"):
    agg = {}
    for kind in kinds:
        a = {"histories": 0, "scan_mutations": 0, "engine_deletes": 0, "del_causes": {}, "refs_pre": {},
             "refs_post": {}, "misdirect_pre": 0, "misdirect_pre_silent": 0, "misdirect_post": 0,
             "misdirect_cause_post": {}, "misdirect_cause_pre": {}, "race_truths": 0, "race_lost_ids": 0, "race_refs_pre": {},
             "race_refs_post": {}, "agent": {}, "agent_misdirect_path": 0, "agent_misdirect_id": 0,
             "fresh_missing_ops": 0, "fresh_table_unequal": 0, "tables_unequal": 0, "markdown_ops_in_log": 0,
             "fresh_dup_skips": 0, "ops_total": 0, "automatic_id_rewrites": 0, "settled_without_item": 0, "v10": {}, "items": {}, "stats": {}, "not_converged": 0,
             "lost_citation_lines": 0}
        for s in seeds:
            r = run_history(s, kind, policy_fn(), steps=steps, profile=profile)
            a["histories"] += 1
            a["scan_mutations"] += r["audit"]["scan-mutations"]
            a["engine_deletes"] += r["audit"]["engine-deletes"]
            for k, v in r["audit"].items():
                if k.startswith("del:"):
                    a["del_causes"][k] = a["del_causes"].get(k, 0) + v
            for src, dst in (("pre", "refs_pre"), ("post", "refs_post")):
                for k, v in r[src]["refs"].items():
                    a[dst][k] = a[dst].get(k, 0) + v
            for src, dst in (("pre", "race_refs_pre"), ("post", "race_refs_post")):
                for k, v in r[src]["race"].items():
                    a[dst][k] = a[dst].get(k, 0) + v
            a["misdirect_pre"] += r["pre"]["misdirect"]
            a["misdirect_pre_silent"] += r["pre"]["misdirect_silent"]
            a["misdirect_post"] += r["post"]["misdirect"]
            for k, v in r["post"].get("misdirect_cause", {}).items():
                a["misdirect_cause_post"][k] = a["misdirect_cause_post"].get(k, 0) + v
            for k, v in r["pre"].get("misdirect_cause", {}).items():
                a["misdirect_cause_pre"][k] = a["misdirect_cause_pre"].get(k, 0) + v
            a["race_truths"] += r["pre"]["race_truths"]
            a["race_lost_ids"] += r["pre"]["race_lost_ids"]
            a["lost_citation_lines"] += r["pre"]["lost_citation_lines"]
            for k, v in r["agent"].items():
                a["agent"][k] = a["agent"].get(k, 0) + v
            a["agent_misdirect_path"] += r["stats"].get("agent-misdirect-path", 0)
            a["agent_misdirect_id"] += r["stats"].get("agent-misdirect-id", 0)
            fr = r["fresh"]
            a["fresh_missing_ops"] += fr["missing_ops"]
            a["fresh_table_unequal"] += (not fr["table_equal_B"])
            a["tables_unequal"] += (not fr["tables_equal_all"])
            a["markdown_ops_in_log"] += fr["markdown_ops_in_log"]
            a["fresh_dup_skips"] += fr["dup_skips"]
            a["ops_total"] += fr["ops_total"]
            a["not_converged"] += (not r["converged"])
            a["automatic_id_rewrites"] += r["stats"].get("automatic-id-rewrite", 0)
            a["settled_without_item"] += r["stats"].get("settled-without-item", 0)
            for k, v in r["v10"].items():
                a["v10"][k] = a["v10"].get(k, 0) + v
            for k, v in r["items"].items():
                a["items"][k] = a["items"].get(k, 0) + v
            for k, v in r["stats"].items():
                a["stats"][k] = a["stats"].get(k, 0) + v
        agg[kind] = a
    return agg
