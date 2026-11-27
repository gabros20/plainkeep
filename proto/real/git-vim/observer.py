"""A carrier-mode observer over a REAL directory, applying the PKF 0.8 / Core r8 rules.

Built from proto/review4/: the header parser is review4/files/header_a.py (B is used as a cross-check),
the absence rules are review4/sync/model.py Replica.scan_carrier (missing / folder-gone / mass-absence,
review items only, never a delete), the catch-up signature is Core r8 sec. 4.7 (size, mtime_ns, ctime_ns,
inode; hash on any difference; a move matched by inode, then by id).

What is new here (the real-git part):
  * context = (portable context id, branch or detached commit). The portable id is a small file; WHERE it
    lives is a parameter (`ctx_home`): "vault" = <worktree>/.plainkeep/context-id (git-ignored),
    "gitdir" = <per-worktree git dir>/plainkeep-context-id, "common" = <common git dir>/... (the wrong
    place for linked worktrees, tested on purpose).
  * `.git` may be a directory or a FILE ("gitdir: ..." in a linked worktree); `naive_git=True` reads
    <worktree>/.git/HEAD literally, as the spec text suggests, to show what breaks.
  * a git hint for classifying an absence: H0 = .git/HEAD bytes only, H1 = + the commit it resolves to,
    H2 = + index checksum, refs/stash, operation-in-progress markers, index.lock. The observer only uses
    the hint to LABEL a review item; carrier mode never turns an absence into a delete. `would_delete`
    replays the managed-mode rule (settled over two stable scans, below the mass limit, folder present,
    no git change seen by the hint) for each hint so the hazard can be counted.
  * a scan is discarded when the context or the H2 hint differs between its start and its end, or when
    index.lock / an operation marker is present at the start (git is mid-operation). Discards are counted.
  * the log: intent operations are segment files plainkeep/log/<member>/<from>-<to>-<hash8>.pkj; the
    member is per context. A scan checks the member's own segments: a vanished one is republished from the
    device cache with identical bytes; an unknown one under its own id is a fork signal.

Invariants checked by the callers (git_scenarios.py): no delete op from an observation, no id minted or
reassigned, no vault byte written by a scan (the observer opens vault files read-only; callers also hash
the tree before and after), every absence a review item, per-context state never updated from another
context's inventory.
"""
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
R4 = os.path.normpath(os.path.join(HERE, "..", "..", "review4"))
sys.path.insert(0, os.path.join(R4, "files"))
import header_a as HA  # noqa: E402
import header_b as HB  # noqa: E402

SKIP_DIRS = {".git", ".plainkeep", ".obsidian", ".trash"}
CONFLICT_MARKS = ("<<<<<<< ", "=======", ">>>>>>> ", "||||||| ")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def folder(p):
    return p.rsplit("/", 1)[0] + "/" if "/" in p else ""


def is_conflict_copy(p):
    return "--conflict-" in p or ".sync-conflict-" in p


def has_markers(text):
    ls = [x[:-1] if x.endswith("\r") else x for x in text.split("\n")]
    return (any(x.startswith("<<<<<<< ") or x == "<<<<<<<" for x in ls)
            and any(x == "=======" or x.startswith("======= ") for x in ls)
            and any(x.startswith(">>>>>>> ") or x == ">>>>>>>" for x in ls))


def parse_bytes(data):
    """-> (ok, rid or None, code, line, b_agrees)."""
    a = HA.parse(data)
    try:
        b = HB.parse(data)
    except Exception as e:  # noqa: BLE001
        b = {"ok": False, "code": "B-raised:" + type(e).__name__, "line": -1}
    agree = (a.get("ok") == b.get("ok")) and (a.get("ok") or (a.get("code") == b.get("code")
                                                                and a.get("line") == b.get("line")))
    if not a["ok"]:
        return False, None, a["code"], a["line"], agree
    rid = None
    for k, v in a["header"]:
        if k == "id":
            rid = _scalar(v)
    return True, rid, None, None, agree


def _scalar(v):
    # header_a values: ["str", s] / ["num", t] / ... ; be liberal
    if isinstance(v, (list, tuple)):
        if len(v) == 2 and isinstance(v[1], str):
            return v[1]
        return None
    return v if isinstance(v, str) else None


# ============================================================================ git context
class Git:
    def __init__(self, root, naive=False):
        self.root, self.naive = root, naive

    def dirs(self):
        """(gitdir, commondir) or raises."""
        dotgit = os.path.join(self.root, ".git")
        if self.naive:
            return dotgit, dotgit                  # what "context from .git/HEAD" says literally
        if os.path.isdir(dotgit):
            g = dotgit
        else:
            with open(dotgit) as f:
                line = f.read().strip()
            assert line.startswith("gitdir: "), line
            g = line[len("gitdir: "):]
            if not os.path.isabs(g):
                g = os.path.normpath(os.path.join(self.root, g))
        c = g
        cd = os.path.join(g, "commondir")
        if os.path.exists(cd):
            with open(cd) as f:
                c = os.path.normpath(os.path.join(g, f.read().strip()))
        return g, c

    @staticmethod
    def _read(p, binary=False):
        try:
            with open(p, "rb") as f:
                b = f.read()
            return b if binary else b.decode("utf-8", "replace").strip()
        except (FileNotFoundError, NotADirectoryError, IsADirectoryError):
            return None

    def resolve(self, ref, common):
        v = self._read(os.path.join(common, ref))
        if v:
            return v
        pr = self._read(os.path.join(common, "packed-refs"))
        if pr:
            for line in pr.splitlines():
                if line.endswith(" " + ref):
                    return line.split(" ", 1)[0]
        return None

    def state(self):
        try:
            g, c = self.dirs()
        except (FileNotFoundError, NotADirectoryError, AssertionError) as e:
            return {"error": type(e).__name__}
        head = self._read(os.path.join(g, "HEAD"))
        if head is None:
            return {"error": "no-HEAD", "gitdir": g}
        if head.startswith("ref: "):
            ref = head[5:]
            branch = ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else ref
            commit = self.resolve(ref, c)
        else:
            branch, commit = None, head
        idx = self._read(os.path.join(g, "index"), binary=True)
        markers = sorted(m for m in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG",
                                     "rebase-merge", "rebase-apply", "sequencer")
                         if os.path.exists(os.path.join(g, m)))
        stash = self.resolve("refs/stash", c)
        return {"gitdir": g, "common": c, "head": head, "branch": branch, "commit": commit,
                "index_sum": idx[-20:].hex() if idx and len(idx) >= 20 else None,
                "index_lock": os.path.exists(os.path.join(g, "index.lock")),
                "markers": markers, "stash": stash}


def hints(gs):
    if "error" in gs:
        return {"H0": ("err", gs["error"]), "H1": ("err", gs["error"]), "H2": ("err", gs["error"])}
    h0 = (gs["head"],)
    h1 = h0 + (gs["commit"],)
    h2 = h1 + (gs["index_sum"], gs["stash"], tuple(gs["markers"]), gs["index_lock"])
    return {"H0": h0, "H1": h1, "H2": h2}


# ============================================================================ the observer
class Observer:
    def __init__(self, root, machine_id="m-test", ctx_home="gitdir", naive_git=False, mass_cap=20,
                 guard=True, ns="engine"):
        self.root = os.path.abspath(root)
        self.ns = ns
        self.machine_id = machine_id
        self.ctx_home = ctx_home
        self.git = Git(self.root, naive=naive_git)
        self.guard = guard
        self.mass_cap = mass_cap
        self.stats = {}
        self.events = []           # (kind, detail) for the callers

    # ---------------------------------------------------------------- context
    def ctx_file(self, gs):
        if self.ctx_home == "vault":
            return os.path.join(self.root, ".plainkeep", "context-id")
        if "error" in gs:
            return None
        if self.ctx_home == "gitdir":
            return os.path.join(gs["gitdir"], "plainkeep-context-id")
        return os.path.join(gs["common"], "plainkeep-context-id")       # "common": wrong on purpose

    def portable_id(self, gs, create=True):
        p = self.ctx_file(gs)
        if p is None:
            return None
        try:
            with open(p) as f:
                return f.read().strip()
        except FileNotFoundError:
            if not create:
                return None
            os.makedirs(os.path.dirname(p), exist_ok=True)
            v = "cx-" + os.urandom(6).hex()
            with open(p, "w") as f:
                f.write(v + "\n")
            self.stat("context_ids_created")
            return v

    def context(self, create=True):
        gs = self.git.state()
        pid = self.portable_id(gs, create)
        if "error" in gs:
            key = (pid, "no-git:" + gs["error"])
        else:
            key = (pid, ("branch:" + gs["branch"]) if gs["branch"] else ("detached:" + (gs["commit"] or "?")))
        return key, gs

    @property
    def lock_key(self):
        return self.machine_id + ":" + self.root

    # ---------------------------------------------------------------- device state (per context)
    def state_dir(self):
        return os.path.join(self.root, ".plainkeep", self.ns)

    def state_path(self, key):
        h = sha(json.dumps(key).encode())[:16]
        return os.path.join(self.state_dir(), h, "state.json")

    def load(self, key):
        try:
            with open(self.state_path(key)) as f:
                st = json.load(f)
        except FileNotFoundError:
            st = None
        if st is not None and st.get("lock_key") != self.lock_key:
            self.stat("copied_state_set_aside")       # Core r8 3.2: state made elsewhere is never opened
            st = None
        if st is None:
            st = {"key": key, "lock_key": self.lock_key, "index": {}, "sigs": {}, "missing": {},
                  "review": [], "reviewed": [], "scans": 0, "pending": {}, "member": "mb-" + os.urandom(5).hex(),
                  "n": 0, "segcache": {}, "ops": [], "unparseable": {}, "markers": {}, "hint": None,
                  "baseline": True, "would": {"H0": [], "H1": [], "H2": []}, "pend_h": {"H0": {}, "H1": {}, "H2": {}},
                  "last_h": {"H0": None, "H1": None, "H2": None}, "tombs": {}, "applied": {}}
            self.stat("contexts_bootstrapped")
        return st

    def save(self, st):
        p = self.state_path(st["key"])
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        for attempt in range(3):
            try:
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(tmp, "w") as f:
                    json.dump(st, f)
                os.replace(tmp, p)
                return
            except FileNotFoundError:
                self.stat("state_dir_vanished_during_save")      # e.g. git clean -x removed .plainkeep/

    def stat(self, k, n=1):
        self.stats[k] = self.stats.get(k, 0) + n

    # ---------------------------------------------------------------- inventory
    def inventory(self, prev_sigs):
        files = {}
        for dp, dns, fns in os.walk(self.root):
            dns[:] = [d for d in dns if d not in SKIP_DIRS and not d.startswith(".")]
            for fn in fns:
                if not fn.endswith(".md") or fn.startswith("."):
                    continue
                full = os.path.join(dp, fn)
                rel = os.path.relpath(full, self.root).replace(os.sep, "/")
                if rel.startswith("plainkeep/"):
                    continue
                try:
                    s = os.lstat(full)
                except FileNotFoundError:
                    continue
                sig = [s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_ino]
                old = prev_sigs.get(rel)
                if old and old[0] == sig:
                    files[rel] = old
                    continue
                try:
                    fd = os.open(full, os.O_RDONLY)
                    with os.fdopen(fd, "rb") as f:
                        data = f.read()
                except FileNotFoundError:
                    continue
                self.stat("hashed")
                ok, rid, code, line, agree = parse_bytes(data)
                if not agree:
                    self.stat("parser_A_B_disagree")
                txt = data.decode("utf-8", "replace")
                files[rel] = [sig, sha(data), rid, None if ok else [code, line], has_markers(txt)]
        dirs = set()
        for rel in files:
            f = folder(rel)
            while f:
                dirs.add(f)
                f = folder(f[:-1])
        return files, dirs

    def mass_limit(self, st):
        n = max(len(st["index"]), 1)
        return min(self.mass_cap, max(3, 0.02 * n))

    def review(self, st, kind, key, rid=None):
        k = kind + "|" + key
        if k in st["reviewed"]:
            return
        st["reviewed"].append(k)
        st["review"].append([kind, key, rid])
        self.events.append(("review", kind, key, rid))

    # ---------------------------------------------------------------- the scan
    def scan(self):
        key0, gs0 = self.context()
        h0 = hints(gs0)
        if self.guard and ("error" not in gs0) and gs0["index_lock"]:
            self.stat("scan_deferred_index_lock")
            return "deferred"
        st = self.load(key0)
        files, dirs = self.inventory(st["sigs"])
        key1, gs1 = self.context()
        h1 = hints(gs1)
        if key1 != key0 or h1["H2"] != h0["H2"]:
            self.stat("scan_discarded_unstable")
            if self.guard:
                return "discarded"
            self.stat("scan_unguarded_mixed")
        st["scans"] += 1
        self.check_log_pre(st)
        self.apply(st, files, dirs, h0)
        self.check_log(st)
        st["baseline"] = False
        self.save(st)
        return "ok"

    def apply(self, st, files, dirs, h):
        idx, sigs = st["index"], st["sigs"]
        old_sigs = dict(sigs)
        by_rid, by_ino = {}, {}
        for p, rec in files.items():
            sig, hsh, rid, err, mk = rec
            by_ino.setdefault(sig[3], []).append(p)
            if err:
                prev = old_sigs.get(p)
                prid = prev[2] if prev else None
                if st["unparseable"].get(p) != hsh:
                    st["unparseable"][p] = hsh
                    self.review(st, "unparseable:" + err[0], p + ":" + hsh[:8], prid)
                    self.stat("unparseable_seen")
                if prid:                                   # the record is still there, just unreadable
                    by_rid.setdefault(prid, []).append(p)
                    rec[2] = prid
                continue
            st["unparseable"].pop(p, None)
            if mk and st["markers"].get(p) != hsh:
                st["markers"][p] = hsh
                self.review(st, "conflict-markers-in-body", p + ":" + hsh[:8], rid)
                self.stat("body_markers_seen")
            if rid is None:
                self.review(st, "no-id", p, None)          # never minted by an observation
                continue
            if is_conflict_copy(p):
                continue
            by_rid.setdefault(rid, []).append(p)
        # id stability: a path whose bytes changed but kept being the same record
        for p, rec in files.items():
            prev = old_sigs.get(p)
            if prev and prev[2] and rec[2] and prev[2] != rec[2]:
                self.stat("path_changed_id")                 # bytes changed the id: the WRITER did it
        for rid in [r for r in by_rid if r in st["tombs"]]:
            for p in by_rid.pop(rid):
                self.review(st, "deleted-record-came-back", p + ":" + files[p][1][:8], rid)
                self.stat("suspect_bytes_held")
            idx.pop(rid, None)
        for rid, ps in by_rid.items():
            if len(ps) > 1:
                self.review(st, "duplicate-id", rid + ":" + ",".join(sorted(ps)), rid)
            p = sorted(ps)[0]
            old = idx.get(rid)
            if old and old != p:
                # move: by inode first, then by id
                oi = old_sigs.get(old, [[None] * 4])[0][3]
                how = "inode" if oi is not None and files[p][0][3] == oi else "id"
                self.stat("moves_by_" + how)
            idx[rid] = p
            if rid in st["missing"]:
                st["missing"].pop(rid)
                self.stat("missing_cleared_by_return")
            for H in ("H0", "H1", "H2"):
                st["pend_h"][H].pop(rid, None)
        # absences: review items only (PKF 0.8 16.4); labels from the H2 hint
        git_changed = {H: st["last_h"][H] is not None and json.dumps(st["last_h"][H]) != json.dumps(list(h[H]))
                       for H in h}
        self._present = set(by_rid)
        for rid in [r for r in idx if r not in by_rid and r in st["tombs"]]:
            idx.pop(rid)                                   # explained by an intent operation in the log
            st["missing"].pop(rid, None)
            self.stat("absence_explained_by_tombstone")
        absent = [rid for rid in idx if rid not in by_rid]
        groups = {}
        for rid in absent:
            p = idx[rid]
            if rid in st["missing"]:
                continue
            st["missing"][rid] = {"path": p, "scan": st["scans"]}
            if folder(p) and folder(p) not in dirs:
                groups.setdefault(("folder-gone", folder(p)), []).append(rid)
            else:
                groups.setdefault(("missing", None), []).append(rid)
        label = "git-change" if git_changed["H2"] else "missing"
        for (kind, f), rids in groups.items():
            if kind == "folder-gone":
                self.review(st, "folder-gone", f + "@" + str(st["scans"]), rids)
            elif len(rids) > self.mass_limit(st):
                self.review(st, "mass-absence" + ("(git-change)" if label == "git-change" else ""),
                            str(st["scans"]), rids)
            else:
                for rid in rids:
                    self.review(st, label, rid + "@" + str(st["scans"]), rid)
        # the managed-mode rule replayed per hint, only to COUNT the hazard (carrier never deletes)
        for H in ("H0", "H1", "H2"):
            pend = st["pend_h"][H]
            for rid in list(st["missing"]):
                if rid not in pend:
                    pend[rid] = {"scan": st["scans"], "git": git_changed[H] or st["baseline"], "mass": False,
                                 "path": st["missing"][rid]["path"]}
                elif git_changed[H]:
                    pend[rid]["git"] = True
            open_ = [r for r, pd in pend.items() if not pd["git"] and not pd["mass"]]
            if len(open_) > self.mass_limit(st):
                for r in open_:
                    pend[r]["mass"] = True
                open_ = []
            for rid in open_:
                pd = pend[rid]
                if st["scans"] - pd["scan"] >= 1 and folder(pd["path"]) in dirs | {""}:
                    st["would"][H].append(rid)
                    pd["mass"] = True               # counted once
            st["last_h"][H] = json.loads(json.dumps(list(h[H])))
        for p in list(sigs):
            if p not in files:
                sigs.pop(p)
        for p, rec in files.items():
            sigs[p] = rec

    # ---------------------------------------------------------------- engine intent and the log
    def intent(self, kind, rid, **kw):
        """An explicit operation (engine delete / move / create). Written as a segment in the log."""
        key, gs = self.context()
        st = self.load(key)
        n0 = st["n"] + 1
        op = {"kind": kind, "rid": rid, "member": st["member"], "counter": n0, **kw}
        body = json.dumps({"ops": [op], "from": n0, "to": n0, "member": st["member"]}, sort_keys=True).encode()
        name = f"{n0}-{n0}-{sha(body)[:8]}.pkj"
        rel = f"plainkeep/log/{st['member']}/{name}"
        p = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "wb") as f:
            f.write(body)
        os.replace(p + ".tmp", p)
        st["n"] = n0
        st["segcache"][name] = body.decode()
        st["ops"].append(op)
        self.save(st)
        return rel

    def check_log_pre(self, st):
        self._present = set()
        logroot = os.path.join(self.root, "plainkeep", "log")
        if os.path.isdir(logroot):
            for m in sorted(os.listdir(logroot)):
                md = os.path.join(logroot, m)
                for name in (sorted(os.listdir(md)) if os.path.isdir(md) else []):
                    if name.endswith(".pkj") and (m + "/" + name) not in st["applied"]:
                        try:
                            with open(os.path.join(md, name), "rb") as f:
                                seg = json.loads(f.read())
                        except (ValueError, OSError):
                            continue
                        for op in seg["ops"]:
                            if op["kind"] == "delete":
                                st["tombs"][op["rid"]] = op["member"]

    def check_log(self, st):
        logroot = os.path.join(self.root, "plainkeep", "log")
        if os.path.isdir(logroot):                         # apply every member's intent operations
            for m in sorted(os.listdir(logroot)):
                md = os.path.join(logroot, m)
                if not os.path.isdir(md):
                    continue
                for name in sorted(os.listdir(md)):
                    if not name.endswith(".pkj") or (m + "/" + name) in st["applied"]:
                        continue
                    try:
                        with open(os.path.join(md, name), "rb") as f:
                            seg = json.loads(f.read())
                    except (ValueError, OSError):
                        self.stat("segment_unreadable")
                        continue
                    st["applied"][m + "/" + name] = True
                    for op in seg["ops"]:
                        if op["kind"] == "delete":
                            st["tombs"][op["rid"]] = op["member"]
                            if op["rid"] in st["missing"]:
                                st["missing"].pop(op["rid"])
                                self.stat("missing_explained_by_intent")
                            if st["index"].get(op["rid"]) and op["rid"] not in self._present:
                                st["index"].pop(op["rid"])
        d = os.path.join(logroot, st["member"])
        have = set(os.listdir(d)) if os.path.isdir(d) else set()
        for name, body in st["segcache"].items():
            if name not in have:
                os.makedirs(d, exist_ok=True)
                with open(os.path.join(d, name), "wb") as f:   # identical bytes: idempotent republication
                    f.write(body.encode())
                self.stat("own_segments_republished")
        for name in have:
            if name.endswith(".pkj") and name not in st["segcache"]:
                self.stat("fork_signal_unknown_own_segment")

    # ---------------------------------------------------------------- summaries
    def summary(self, key=None):
        if key is None:
            key, _ = self.context(create=False)
        st = self.load(key)
        kinds = {}
        for kind, k, rid in st["review"]:
            kinds[kind.split(":")[0] if kind.startswith("unparseable") else kind] = \
                kinds.get(kind.split(":")[0] if kind.startswith("unparseable") else kind, 0) + 1
        return {"items": len(st["review"]), "kinds": kinds, "deletes": sum(1 for o in st["ops"] if o["kind"] == "delete"),
                "ops": len(st["ops"]), "index": len(st["index"]), "missing": len(st["missing"]),
                "would": {H: len(v) for H, v in st["would"].items()}}


def tree_hash(root):
    """Hash of every vault file except .git/ and .plainkeep/ and plainkeep/log/ (for the no-rewrite check)."""
    out = {}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in (".git", ".plainkeep")]
        for fn in fns:
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, root)
            if rel.startswith("plainkeep/log/"):
                continue
            try:
                with open(full, "rb") as f:
                    out[rel] = sha(f.read())
            except (FileNotFoundError, IsADirectoryError):
                pass
    return out
