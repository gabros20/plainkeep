"""R15 + R16 + agent runs: one plan state machine across a SQLite record store and Markdown files.

Stores
  files          Markdown under the vault root, changed only through custody8.Store
  vault.sqlite   records(id, type, rev, fields)      table-backed records
                 pk_inbox / pk_inbox_results          requests from other tools, and their receipts
                 pk_receipts                          one per applied step: run, base, result
                 pk_outbox                            replication intents, published as log segments
  plans.sqlite   the journal (engine state): plans(id, run, idem, origin, state, steps, details)
  payloads/      every file payload, written aside and hashed BEFORE the plan is acknowledged
  log/*.seg      published outbox segments (self-checking)

State machine of one plan (publication points, in order; a crash between any two is recovered):
  submit:  check (structure, layering, tokens, in-memory result) -> render against the PREDICTED
           index -> payload written aside + fsync + hash (per step) -> journal row "accepted" = ACK
  run:     phase B file steps (not downstream of any row), each: journal "started" -> custody
           operation -> receipt+outbox txn -> journal "applied"
           rows: ONE SQLite txn: tokens, row effects, receipts, outbox, inbox receipt
           phase A file steps (downstream of a row), as in phase B
           post-validation (re-read) -> journal "done" | "partial" with details -> payloads dropped
  publish: outbox rows -> segment tmp -> rename -> rows marked published

Refused at submit (nothing written):
  - a file step that is both downstream and upstream of rows (needs two row transactions: a row would
    be visible before a later file step can still be contested)
  - a plan from the inbox that has any file step (mixed-store plans stay inside the kernel)
  - dependency cycles, stale tokens, links the predicted result cannot name

R15 post-validation re-reads every touched file, parses the ACTUAL link occurrences and checks them
(planned occurrences present and reaching their ids; new occurrences of a touched name reaching the
record that name was planned for), checks a moved record is at its destination and nowhere else, and
checks row->file references. Links render in the shortest form that is unambiguous now AND under every
name registered in .plainkeep/names.json (folder-scoped claims); otherwise the path form.

Agent runs: plans carry a run id; receipts hold applied steps with base and result; run_status() is
derived from journal + receipts; revert_run() builds a compensating plan against the CURRENT state
(3-way merge for text, per-field for rows) and leaves intervening edits in place.
"""
import collections
import difflib
import fcntl
import json
import os
import re
import sqlite3
import time
import uuid

from custody8 import (Store, sha, sha_bytes, sha_or_none, read_or_none, record_id, write_file)

MUTANT = os.environ.get("PK_MUTANT", "")      # sensitivity checks of the kill matrix only
LINK = re.compile(r"\[\[([^\]|#]+)(?:[#|][^\]]*)?\]\]")
TEMPLATE = re.compile(r"\{\{link:([A-Za-z0-9_]+)\}\}")
FILE_KINDS = {"create", "replace", "remove", "move"}
ROW_KINDS = {"row_update", "row_create"}


# ======================================================================= index and names
class Index:
    def __init__(self, root=None, names=None):
        self.by_id, self.by_path, self.stems = {}, {}, {}
        self.names = names or []
        if root:
            for dirpath, dirs, files in os.walk(root):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for f in files:
                    if f.endswith(".md") and not f.startswith("."):
                        full = os.path.join(dirpath, f)
                        data = read_or_none(full)
                        if data is not None:
                            self.add(os.path.relpath(full, root), record_id(data))

    def add(self, rel, rid):
        self.by_id.setdefault(rid, []).append(rel)
        self.by_path[rel[:-3]] = rid
        self.stems.setdefault(os.path.basename(rel)[:-3].lower(), []).append(rel)

    def drop(self, rel):
        rid = self.by_path.pop(rel[:-3], None)
        if rid is not None:
            self.by_id[rid] = [p for p in self.by_id.get(rid, []) if p != rel]
        st = os.path.basename(rel)[:-3].lower()
        self.stems[st] = [p for p in self.stems.get(st, []) if p != rel]

    def copy(self):
        c = Index(names=self.names)
        c.by_id = {k: list(v) for k, v in self.by_id.items()}
        c.by_path = dict(self.by_path)
        c.stems = {k: list(v) for k, v in self.stems.items()}
        return c

    def resolve(self, text):
        t = text.strip()
        if "/" in t:
            return self.by_path.get(t, "missing")
        paths = self.stems.get(t.lower(), [])
        ids = {self.by_path[p[:-3]] for p in paths}
        return next(iter(ids)) if len(paths) == 1 else ("ambiguous" if paths else "missing")

    def link_text(self, rid, stable=True):
        paths = self.by_id.get(rid) or []
        if len(paths) != 1:
            return None
        stem = os.path.basename(paths[0])[:-3]
        bare = len(self.stems.get(stem.lower(), [])) == 1
        if stable and any(c["name"].lower() == stem.lower() and c["id"] != rid for c in self.names):
            bare = False                      # R15: a name registered in a scope makes the bare form unsafe
        return stem if bare else paths[0][:-3]


def load_names(root):
    try:
        with open(os.path.join(root, ".plainkeep", "names.json")) as f:
            return json.load(f).get("claims", [])
    except FileNotFoundError:
        return []


def render(template, idx, stable=True):
    links, bad = [], []

    def sub(m):
        t = idx.link_text(m.group(1), stable)
        if t is None:
            bad.append(m.group(1))
            return m.group(0)
        links.append((t, m.group(1)))
        return f"[[{t}]]"
    text = TEMPLATE.sub(sub, template)
    return (None, bad) if bad else (text, links)


def occurrences(text):
    return [m.group(1).strip() for m in LINK.finditer(text)]


# ======================================================================= 3-way merge (line based)
def _hunks(o, x):
    return [(i1, i2, x[j1:j2]) for tag, i1, i2, j1, j2 in
            difflib.SequenceMatcher(None, o, x, autojunk=False).get_opcodes() if tag != "equal"]


def _clash(a, b):
    a1, a2, b1, b2 = a[0], a[1], b[0], b[1]
    if a1 < b2 and b1 < a2:
        return True
    if a1 == a2 and b1 == b2:
        return a1 == b1
    if a1 == a2:
        return b1 < a1 < b2
    if b1 == b2:
        return a1 < b1 < a2
    return False


def merge3(o, a, b):
    """o: the common ancestor (the run's result), a: current (keeps the human's edits), b: the target
    of the revert (the run's base). Applies the o->b changes onto a. Returns (text, conflicts)."""
    ol, al, bl = o.splitlines(True), a.splitlines(True), b.splitlines(True)
    ha, hb = _hunks(ol, al), _hunks(ol, bl)
    conflicts = [(x, y) for x in hb for y in ha if _clash(x, y)]
    if conflicts:
        return None, len(conflicts)
    out, pos = [], 0
    for i1, i2, rep in sorted(ha + hb, key=lambda h: (h[0], h[1])):
        out += ol[pos:i1]
        out += rep
        pos = max(pos, i2)
    out += ol[pos:]
    return "".join(out), 0


# ======================================================================= engine
SCHEMA_VAULT = """
CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, type TEXT NOT NULL, rev INTEGER NOT NULL,
  fields TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS pk_inbox(seq INTEGER PRIMARY KEY AUTOINCREMENT, request TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'pending');
CREATE TABLE IF NOT EXISTS pk_inbox_results(seq INTEGER PRIMARY KEY, plan TEXT, status TEXT NOT NULL,
  detail TEXT);
CREATE TABLE IF NOT EXISTS pk_receipts(n INTEGER PRIMARY KEY AUTOINCREMENT, plan TEXT NOT NULL,
  step TEXT NOT NULL, run TEXT, store TEXT NOT NULL, kind TEXT NOT NULL, target TEXT, base TEXT,
  result TEXT, UNIQUE(plan, step));
CREATE TABLE IF NOT EXISTS pk_outbox(seq INTEGER PRIMARY KEY AUTOINCREMENT, plan TEXT NOT NULL,
  step TEXT NOT NULL, op TEXT NOT NULL, published INTEGER NOT NULL DEFAULT 0, UNIQUE(plan, step));
"""
SCHEMA_JOURNAL = """
CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY, run TEXT, idem TEXT UNIQUE, origin TEXT,
  state TEXT NOT NULL, steps TEXT NOT NULL, details TEXT, created REAL);
"""


def _fsync_dir(d):
    fd = os.open(d, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Refused(Exception):
    pass


class PayloadError(Exception):
    pass


class Engine:
    def __init__(self, root, hook=None, store=None, stable_names=True, **store_kw):
        self.root = os.path.abspath(root)
        self.hook = hook or (lambda name: None)
        self.s = store or Store(self.root, hook=self.hook, **store_kw)
        self.stable = stable_names
        self.pk = os.path.join(self.root, ".plainkeep")
        self.payloads = os.path.join(self.s.eng, "payloads")
        self.logdir = os.path.join(self.pk, "log")
        for d in (self.payloads, self.logdir):
            os.makedirs(d, exist_ok=True)
        self.db = sqlite3.connect(os.path.join(self.pk, "vault.sqlite"), isolation_level=None, timeout=30)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript(SCHEMA_VAULT)
        self.j = sqlite3.connect(os.path.join(self.s.eng, "plans.sqlite"), isolation_level=None, timeout=30)
        self.j.execute("PRAGMA journal_mode=WAL")
        self.j.execute("PRAGMA synchronous=FULL")
        self.j.executescript(SCHEMA_JOURNAL)
        self._lockf = open(os.path.join(self.s.eng, "writer.lock"), "a+")

    def close(self):
        self.db.close()
        self.j.close()
        self._lockf.close()

    # -- lock
    def _lock(self):
        fcntl.flock(self._lockf, fcntl.LOCK_EX)

    def _unlock(self):
        fcntl.flock(self._lockf, fcntl.LOCK_UN)

    # -- journal
    def _save(self, plan):
        self.j.execute("UPDATE plans SET state=?, steps=?, details=? WHERE id=?",
                       (plan["state"], json.dumps(plan["steps"]), json.dumps(plan.get("details")), plan["id"]))

    def load(self, pid=None, idem=None):
        q = "SELECT id, run, idem, origin, state, steps, details FROM plans WHERE " + ("id=?" if pid else "idem=?")
        r = self.j.execute(q, (pid or idem,)).fetchone()
        if not r:
            return None
        return {"id": r[0], "run": r[1], "idem": r[2], "origin": r[3], "state": r[4], "steps": json.loads(r[5]),
                "details": json.loads(r[6]) if r[6] else None}

    # -- rows
    def row(self, rid):
        r = self.db.execute("SELECT type, rev, fields FROM records WHERE id=?", (rid,)).fetchone()
        return None if not r else {"id": rid, "type": r[0], "rev": r[1], "fields": json.loads(r[2])}

    def put_row(self, rid, typ, fields, rev=1):          # fixture helper (no plan)
        self.db.execute("INSERT INTO records VALUES (?,?,?,?)", (rid, typ, rev, json.dumps(fields)))

    # ================================================================== submit
    def apply(self, steps, run=None, origin="engine", idem=None, inbox_seq=None, publish=True):
        plan = self.submit(steps, run, origin, idem, inbox_seq)
        if plan["state"] in ("accepted", "applying"):
            self._lock()
            try:
                plan = self._run(self.load(plan["id"]))
            finally:
                self._unlock()
        if publish:
            self.publish()
        return plan

    def submit(self, steps, run=None, origin="engine", idem=None, inbox_seq=None):
        self._lock()
        try:
            if idem:
                old = self.load(idem=idem)
                if old:
                    old["retry"] = True                    # a retried request sees the first one's plan
                    return old
            pid = "p" + uuid.uuid4().hex[:10]
            plan = {"id": pid, "run": run, "idem": idem, "origin": origin, "inbox_seq": inbox_seq,
                    "state": "accepted", "steps": [dict(st, state="pending") for st in steps], "details": None}
            try:
                idx = self._check(plan)
                if MUTANT == "payload-after-journal":
                    self.j.execute("INSERT INTO plans VALUES (?,?,?,?,?,?,?,?)",
                                   (pid, run, idem, origin, "accepted", json.dumps(plan["steps"]), "{}", time.time()))
                    self.hook("journaled")
                    self._payloads(plan, idx)
                    self._save(plan)
                    return plan
                self._payloads(plan, idx)
            except Refused as e:
                self._drop_payloads(pid)
                plan.update(state="refused", details={"why": str(e)})
            plan["details"] = dict(plan.get("details") or {}, inbox_seq=inbox_seq)
            self.j.execute("INSERT INTO plans VALUES (?,?,?,?,?,?,?,?)",
                           (pid, run, idem, origin, plan["state"], json.dumps(plan["steps"]),
                            json.dumps(plan["details"]), time.time()))
            self.hook("journaled")
            return plan
        finally:
            self._unlock()

    def _check(self, plan):
        steps = plan["steps"]
        by = {s["id"]: s for s in steps}
        if len(by) != len(steps):
            raise Refused("duplicate step ids")
        for s in steps:
            if s["kind"] not in FILE_KINDS | ROW_KINDS:
                raise Refused(f"unknown kind {s['kind']}")
            for d in s.get("deps", []):
                if d not in by:
                    raise Refused(f"{s['id']} depends on unknown {d}")
        order = self._order(steps)                         # raises on a cycle
        files = [s for s in steps if s["kind"] in FILE_KINDS]
        rows = [s for s in steps if s["kind"] in ROW_KINDS]
        if plan["origin"] == "inbox" and files:
            raise Refused("mixed-store plans are not offered through the inbox")
        anc, desc = self._closure(steps)
        for f in files:
            up = any(by[a]["kind"] in ROW_KINDS for a in anc[f["id"]])
            down = any(by[d]["kind"] in ROW_KINDS for d in desc[f["id"]])
            if up and down:
                raise Refused(f"cross-store ordering the host cannot enforce: file step {f['id']} sits between "
                              "row steps (rows commit in one transaction)")
        # tokens, against current state
        for s in steps:
            k = s["kind"]
            if k in ("replace", "remove") and sha_or_none(self.s.p(s["path"])) != s["base"]:
                raise Refused(f"stale token: {s['path']}")
            if k == "move":
                data = read_or_none(self.s.p(s["src"]))
                if data is None or sha_bytes(data) != s["base"] or record_id(data) != s["record"]:
                    raise Refused(f"stale token: {s['src']}")
                if os.path.lexists(self.s.p(s["dst"])):
                    raise Refused(f"destination exists: {s['dst']}")
            if k == "create" and os.path.lexists(self.s.p(s["path"])):
                raise Refused(f"exists: {s['path']}")
            if k == "row_update":
                r = self.row(s["rid"])
                if not r or r["rev"] != s["base_rev"]:
                    raise Refused(f"stale token: row {s['rid']}")
            if k == "row_create" and self.row(s["rid"]):
                raise Refused(f"row exists: {s['rid']}")
        # the result in memory: predicted index
        idx = Index(self.root, load_names(self.root))
        for s in order:
            if s["kind"] == "move":
                idx.drop(s["src"])
                idx.add(s["dst"], s["record"])
            elif s["kind"] == "remove":
                idx.drop(s["path"])
            elif s["kind"] == "create":
                idx.add(s["path"], record_id(s["template"].encode()))
        for rid, paths in idx.by_id.items():
            if rid and len(paths) > 1:
                raise Refused(f"{rid} would be in {len(paths)} files")
        return idx

    def _payloads(self, plan, idx):
        d = os.path.join(self.payloads, plan["id"])
        for s in plan["steps"]:
            if s["kind"] not in ("create", "replace"):
                continue
            text, links = render(s["template"], idx, self.stable)
            if text is None:
                raise Refused(f"cannot name {links}")
            self._write_payload(plan["id"], s, text.encode(), links)
        if os.path.isdir(d):
            _fsync_dir(d)

    def _write_payload(self, pid, s, data, links, tag=""):
        d = os.path.join(self.payloads, pid)
        os.makedirs(d, exist_ok=True)
        name = s["id"] + tag
        write_file(os.path.join(d, name), data, self.s.sync)
        s.update(payload=name, payload_sha=sha_bytes(data), links=links)
        self.hook(f"payload-{name}")

    def _payload(self, pid, s):
        data = read_or_none(os.path.join(self.payloads, pid, s["payload"]))
        if data is None or sha_bytes(data) != s["payload_sha"]:
            raise PayloadError(f"payload {pid}/{s['payload']} missing or corrupt")
        return data

    def _drop_payloads(self, pid):
        d = os.path.join(self.payloads, pid)
        if os.path.isdir(d):
            for n in os.listdir(d):
                if n.startswith("._"):                # AppleDouble companions (FAT/exFAT) go with their file
                    continue
                try:
                    os.unlink(os.path.join(d, n))     # engine-created payloads only
                except FileNotFoundError:
                    pass
            for _ in range(3):
                try:
                    os.rmdir(d)
                    break
                except OSError:
                    for n in os.listdir(d):
                        if n.startswith("._"):
                            try:
                                os.unlink(os.path.join(d, n))
                            except FileNotFoundError:
                                pass

    @staticmethod
    def _order(steps):
        by, seen, done, out = {s["id"]: s for s in steps}, set(), set(), []

        def visit(s):
            if s["id"] in done:
                return
            if s["id"] in seen:
                raise Refused("dependency cycle")
            seen.add(s["id"])
            for d in s.get("deps", []):
                visit(by[d])
            done.add(s["id"])
            out.append(s)
        for s in steps:
            visit(s)
        return out

    @staticmethod
    def _closure(steps):
        by = {s["id"]: s for s in steps}
        anc = {}

        def up(i):
            if i not in anc:
                anc[i] = set()
                for d in by[i].get("deps", []):
                    anc[i] |= {d} | up(d)
            return anc[i]
        for s in steps:
            up(s["id"])
        desc = {s["id"]: {t for t in by if s["id"] in anc[t]} for s in steps}
        return anc, desc

    # ================================================================== run
    def _run(self, plan):
        plan["state"] = "applying"
        self._save(plan)
        steps = plan["steps"]
        by = {s["id"]: s for s in steps}
        anc, _ = self._closure(steps)
        order = self._order(steps)
        after = {s["id"] for s in steps if s["kind"] in FILE_KINDS and
                 any(by[a]["kind"] in ROW_KINDS for a in anc[s["id"]])}
        for s in order:
            if s["kind"] in FILE_KINDS and s["id"] not in after:
                self._file_step(plan, s, by)
        self._rows(plan, by)
        for s in order:
            if s["id"] in after:
                self._file_step(plan, s, by)
        problems = self.validate(plan)
        self.hook("validated")
        bad = [s for s in steps if s["state"] != "applied"]
        plan["state"] = "partial" if bad or problems else "done"
        plan["details"] = dict(plan.get("details") or {}, problems=problems,
                               recovery=self._recovery_details(plan, bad, problems))
        self._cleanup_tmp(plan)
        self._save(plan)
        self.hook("plan-finished")
        if plan["origin"] == "inbox" and plan["details"].get("inbox_seq") and plan["state"] != "done":
            self._inbox_result(plan["details"]["inbox_seq"], plan["id"], plan["state"], plan["details"])
        if plan["state"] == "done" and not plan["run"]:
            self._drop_payloads(plan["id"])          # a run's payloads are its result values: kept (A14)
            self.hook("payloads-dropped")
        return plan

    def _recovery_details(self, plan, bad, problems):
        out = []
        for s in bad:
            d = {"step": s["id"], "kind": s["kind"], "state": s["state"], "why": s.get("why")}
            if s.get("found"):
                d["found"] = s["found"]
            if s.get("payload"):
                d["payload"] = f"payloads/{plan['id']}/{s['payload']}"
                d["offer"] = "replace the file with the planned bytes (through custody)"
            if s["state"] == "suspended":
                d["offer"] = "re-plan after the step it depends on is resolved"
            out.append(d)
        for p in problems:
            out.append(dict(p, offer="review; a link can be rewritten to the path form"))
        return out

    def _cleanup_tmp(self, plan):
        d = os.path.join(self.s.custody, plan["id"])
        if os.path.isdir(d):
            for n in os.listdir(d):
                if n.endswith(".pkc.new") and not n.startswith("."):
                    try:
                        os.unlink(os.path.join(d, n))
                    except FileNotFoundError:
                        pass

    # -- file steps
    def _file_step(self, plan, s, by):
        if s["state"] == "applied":
            self._receipt(plan, s, s.get("res") or {})
            return
        if s["state"] in ("contested", "suspended"):
            return
        if any(by[d]["state"] in ("contested", "suspended") for d in s.get("deps", [])):
            s["state"] = "suspended"
            self._save(plan)
            return
        if s["state"] == "pending":
            s.update(state="started", ckey=s["id"])
            self._save(plan)
            self.hook(f"step-{s['id']}-started")
        try:
            r = self._exec(plan, s)
        except PayloadError as e:                          # never write bytes that fail their hash
            r = {"outcome": "contested", "why": "payload-corrupt", "found": {"detail": str(e)}}
        s["why"] = r.get("why")
        for k in ("found", "instance"):
            if r.get(k):
                s[k] = r[k]
        if r["outcome"] == "applied":
            s["res"] = {k: r[k] for k in ("custody",) if r.get(k)}
            self._receipt(plan, s, s["res"])
            self.hook(f"step-{s['id']}-receipt")
            s["state"] = "applied"
        else:
            s["state"] = "contested"
        self._save(plan)
        self.hook(f"step-{s['id']}-done")

    def _exec(self, plan, s):
        st, pid, k = self.s, plan["id"], s.get("ckey", s["id"])
        kind = s["kind"]
        if kind == "create":
            cur = read_or_none(st.p(s["path"]))
            if cur is not None and sha_bytes(cur) == s["payload_sha"]:
                return {"outcome": "applied"}
            if cur is not None:                                   # never extended in place (A10)
                return {"outcome": "contested", "why": "unproven-file-at-path",
                        "found": self._found(s["path"], cur, s.get("instance"))}
            return st.create(s["path"], self._payload(pid, s), pid, k)
        if kind == "replace":
            cur = sha_or_none(st.p(s["path"]))
            if cur == s["payload_sha"]:
                return {"outcome": "applied", "custody": [pid, k]}
            m = st.load_meta(pid, k)
            if cur is None and m and m["state"] in ("held", "candidate") and m["expected"] == s["base"]:
                st._write_tmp(pid, k, self._payload(pid, s))          # crashed between take and place
                r = st.place(st.tmpp(pid, k), s["path"])
                if r != "placed":
                    if os.path.exists(st.tmpp(pid, k)):
                        os.unlink(st.tmpp(pid, k))
                    return {"outcome": "contested", "why": r}
                return {"outcome": "applied", "custody": [pid, k]}
            if cur != s["base"]:
                if m and m["state"] in ("held", "candidate") and m["expected"] == s["base"] and cur is not None:
                    return {"outcome": "contested", "why": "unproven-file-at-path",
                            "found": self._found(s["path"], read_or_none(st.p(s["path"])), None)}
                if not (cur and s.get("orig_links") and self._rebase(plan, s, cur)):
                    return {"outcome": "contested", "why": "base"}
            if m and m["state"] in ("held", "candidate"):
                k = s["ckey"] = s["id"] + "-r" + uuid.uuid4().hex[:4]
                self._save(plan)
            r = st.replace(s["path"], self._payload(pid, s), s["base"], pid, k)
            return r if r["outcome"] != "refused" else {"outcome": "contested", "why": r["why"]}
        if kind == "remove":
            cur = sha_or_none(st.p(s["path"]))
            if cur is None:
                m = st.load_meta(pid, k)
                return {"outcome": "applied", "why": "absent", "custody": [pid, k] if m else None}
            if cur != s["base"]:
                return {"outcome": "contested", "why": "base"}
            r = st.remove(s["path"], s["base"], pid, k)
            return r if r["outcome"] != "refused" else {"outcome": "contested", "why": r["why"]}
        if kind == "move":
            src, dst = st.p(s["src"]), st.p(s["dst"])
            sd, dd = read_or_none(src), read_or_none(dst)
            if sd is None and dd is not None and record_id(dd) == s["record"] and MUTANT != "move-no-target-check":
                if not st.weak or sha_bytes(dd) == s["base"]:
                    return {"outcome": "applied"}                   # verified at its target
            if sd is not None:
                return st.move(s["src"], s["dst"], s["base"], pid, k, s["record"])
            if dd is not None:
                return {"outcome": "contested", "why": "unproven-file-at-path",
                        "found": self._found(s["dst"], dd, s.get("instance"))}
            return {"outcome": "contested", "why": "source-absent"}
        raise ValueError(kind)

    def _found(self, rel, data, recorded):
        try:
            ino = os.lstat(self.s.p(rel)).st_ino
        except FileNotFoundError:
            ino = None
        return {"path": rel, "size": len(data or b""), "sha": sha_bytes(data or b""), "ino": ino,
                "recorded_instance": recorded}

    def _rebase(self, plan, s, cur):
        """Review3 A5, now with a durable payload: a link rewrite whose file changed is re-derived from
        the current bytes; the new payload is written aside and hashed before the write."""
        ids = {rid for _, rid in s["orig_links"]}
        names = {t.lower() for t, _ in s["orig_links"]}
        idx = Index(self.root, load_names(self.root))
        data = read_or_none(self.s.p(s["path"]))
        if data is None or sha_bytes(data) != cur:
            return False

        def sub(m):
            got = idx.resolve(m.group(1))
            if got in ids:
                return "{{link:%s}}" % got
            if m.group(1).strip().lower() in names and got == "missing" and len(ids) == 1:
                return "{{link:%s}}" % next(iter(ids))
            return m.group(0)
        tpl = LINK.sub(sub, data.decode())
        text, links = render(tpl, idx, self.stable)
        if text is None:
            return False
        n = s.get("rebased", 0) + 1
        self._write_payload(plan["id"], s, text.encode(), links, tag=f".rebase{n}")
        s.update(base=cur, rebased=n)
        self._save(plan)
        self.hook(f"step-{s['id']}-rebased")
        return True

    # -- receipts and outbox
    def _receipt_values(self, plan, s, res):
        k = s["kind"]
        if k == "create":
            return s["path"], None, {"sha": s["payload_sha"], "path": s["path"]}
        if k == "replace":
            return s["path"], {"sha": s["base"], "custody": res.get("custody") or [plan["id"], s.get("ckey", s["id"])],
                               "links": s.get("orig_links")}, {"sha": s["payload_sha"]}
        if k == "remove":
            return s["path"], {"sha": s["base"], "custody": res.get("custody") or [plan["id"], s.get("ckey", s["id"])]}, None
        if k == "move":
            return s["record"], {"path": s["src"], "sha": s["base"]}, {"path": s["dst"]}
        raise ValueError(k)

    def _receipt(self, plan, s, res):
        target, base, result = self._receipt_values(plan, s, res)
        op = {"kind": s["kind"], "target": target, "result": result}
        self.db.execute("BEGIN IMMEDIATE")
        self.db.execute("INSERT OR IGNORE INTO pk_receipts(plan, step, run, store, kind, target, base, result) "
                        "VALUES (?,?,?,?,?,?,?,?)", (plan["id"], s["id"], plan["run"], "files", s["kind"], target,
                                                     json.dumps(base), json.dumps(result)))
        self.db.execute("INSERT OR IGNORE INTO pk_outbox(plan, step, op) VALUES (?,?,?)",
                        (plan["id"], s["id"], json.dumps(op)))
        self.db.execute("COMMIT")

    # -- rows: one transaction
    def _rows(self, plan, by):
        rows = [s for s in plan["steps"] if s["kind"] in ROW_KINDS]
        if not rows:
            return
        done = {r[0] for r in self.db.execute("SELECT step FROM pk_receipts WHERE plan=? AND store='table'",
                                              (plan["id"],))}
        if done:                                               # the transaction committed before a crash
            for s in rows:
                s["state"] = "applied" if s["id"] in done else ("suspended" if s["state"] != "contested"
                                                               else "contested")
            self._save(plan)
            return
        if any(s["state"] == "contested" for s in rows):
            return
        eligible = []
        for s in self._order(rows + [by[d] for r in rows for d in r.get("deps", []) if by[d]["kind"] in FILE_KINDS]):
            if s["kind"] not in ROW_KINDS:
                continue
            if any(by[d]["state"] in ("contested", "suspended") for d in s.get("deps", [])):
                s["state"] = "suspended"
            else:
                eligible.append(s)
        self._save(plan)
        if not eligible:
            return
        self.hook("rows-begin")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            for s in eligible:
                cur = self.row(s["rid"])
                if s["kind"] == "row_update":
                    if not cur or cur["rev"] != s["base_rev"]:
                        raise Refused(f"row {s['rid']} token")
                    fields = dict(cur["fields"])
                    prev = {f: fields.get(f) for f in s["set"]}
                    fields.update(s["set"])
                    rev = cur["rev"] + 1
                    self.db.execute("UPDATE records SET rev=?, fields=? WHERE id=?", (rev, json.dumps(fields), s["rid"]))
                    base, result = {"rev": cur["rev"], "fields": prev}, {"rev": rev, "fields": dict(s["set"])}
                else:
                    if cur:
                        raise Refused(f"row {s['rid']} exists")
                    rev = 1
                    self.db.execute("INSERT INTO records VALUES (?,?,?,?)", (s["rid"], s["type"], rev,
                                                                             json.dumps(s["fields"])))
                    base, result = None, {"rev": rev, "fields": s["fields"]}
                self.db.execute("INSERT INTO pk_receipts(plan, step, run, store, kind, target, base, result) "
                                "VALUES (?,?,?,?,?,?,?,?)", (plan["id"], s["id"], plan["run"], "table", s["kind"],
                                                             s["rid"], json.dumps(base), json.dumps(result)))
                if MUTANT != "outbox-outside-txn":
                    self.db.execute("INSERT INTO pk_outbox(plan, step, op) VALUES (?,?,?)",
                                    (plan["id"], s["id"], json.dumps({"kind": s["kind"], "target": s["rid"],
                                                                      "result": result})))
            seq = (plan.get("details") or {}).get("inbox_seq")
            if seq:
                self.db.execute("INSERT OR REPLACE INTO pk_inbox_results VALUES (?,?,?,?)",
                                (seq, plan["id"], "applied", None))
                self.db.execute("UPDATE pk_inbox SET state='done' WHERE seq=?", (seq,))
            self.hook("rows-before-commit")
            self.db.execute("COMMIT")
        except Refused as e:
            self.db.execute("ROLLBACK")
            for s in eligible:
                s.update(state="contested", why=str(e))
            self._save(plan)
            return
        self.hook("rows-committed")
        if MUTANT == "outbox-outside-txn":
            for s in eligible:
                self.db.execute("INSERT OR IGNORE INTO pk_outbox(plan, step, op) VALUES (?,?,?)",
                                (plan["id"], s["id"], json.dumps({"kind": s["kind"], "target": s["rid"]})))
        for s in eligible:
            s["state"] = "applied"
        self._save(plan)
        self.hook("rows-journaled")

    def _inbox_result(self, seq, pid, status, detail):
        self.db.execute("BEGIN IMMEDIATE")
        self.db.execute("INSERT OR REPLACE INTO pk_inbox_results VALUES (?,?,?,?)",
                        (seq, pid, status, json.dumps(detail)))
        self.db.execute("UPDATE pk_inbox SET state='done' WHERE seq=?", (seq,))
        self.db.execute("COMMIT")

    # ================================================================== R15 post-validation
    def validate(self, plan):
        idx = Index(self.root, load_names(self.root))
        problems = []
        touched = {}                                     # names the plan touched -> the record they mean
        for s in plan["steps"]:
            if s["kind"] == "move":
                for p in (s["src"], s["dst"]):
                    touched[os.path.basename(p)[:-3].lower()] = s["record"]
                    touched[p[:-3].lower()] = s["record"]
        for s in plan["steps"]:
            k, applied = s["kind"], s["state"] == "applied"
            if k in ("create", "replace") and applied:
                data = read_or_none(self.s.p(s["path"]))
                if data is None:
                    problems.append({"step": s["id"], "file": s["path"], "kind": "file-gone"})
                    continue
                text = data.decode("utf-8", "replace")
                occ = collections.Counter(occurrences(text))
                planned = list(s.get("links") or []) + [tuple(x) for x in s.get("expect_links") or []]
                payload = collections.Counter(t for t, _ in planned)
                for t, rid in planned:
                    if occ[t] == 0:
                        problems.append({"step": s["id"], "file": s["path"], "kind": "occurrence-missing",
                                         "occurrence": t, "want": rid, "sha_now": sha_bytes(data)})
                        continue
                    got = idx.resolve(t)
                    if got != rid:
                        problems.append({"step": s["id"], "file": s["path"], "kind": "occurrence-retargeted",
                                         "occurrence": t, "want": rid, "got": got})
                for t, n in (occ - payload).items():         # occurrences that are not the plan's own
                    want = touched.get(t.lower())
                    if want is None:
                        continue
                    got = idx.resolve(t)
                    if got != want and sha_bytes(data) != s["payload_sha"]:
                        problems.append({"step": s["id"], "file": s["path"], "kind": "occurrence-changed",
                                         "occurrence": t, "want": want, "got": got, "count": n})
            if k == "move" and applied:
                paths = idx.by_id.get(s["record"], [])
                if paths != [s["dst"]]:
                    problems.append({"step": s["id"], "kind": "record-placement", "record": s["record"],
                                     "want": s["dst"], "got": paths})
            if k in ROW_KINDS and applied and s.get("refs"):
                r = self.row(s["rid"])
                for field, rid in s["refs"].items():
                    path = (r or {}).get("fields", {}).get(field)
                    got = record_id(read_or_none(self.s.p(path))) if path else None
                    if got != rid:
                        problems.append({"step": s["id"], "kind": "row-reference", "row": s["rid"], "field": field,
                                         "path": path, "want": rid, "got": got})
            if not applied and s.get("orig_links"):
                for t, rid in s["orig_links"]:
                    got = idx.resolve(t)
                    if got != rid:
                        problems.append({"step": s["id"], "file": s.get("path"), "kind": "unrewritten-link",
                                         "occurrence": t, "want": rid, "got": got})
        return problems

    # ================================================================== outbox -> log
    def publish(self):
        self._lock()
        try:
            self._recover_segments()
            rows = self.db.execute("SELECT seq, plan, step, op FROM pk_outbox WHERE published=0 ORDER BY seq").fetchall()
            if not rows:
                return None
            body = json.dumps({"entries": [{"seq": r[0], "plan": r[1], "step": r[2], "op": json.loads(r[3])}
                                           for r in rows]}, sort_keys=True)
            data = (body + "\n" + sha_bytes(body.encode()) + "\n").encode()
            name = os.path.join(self.logdir, f"{rows[0][0]:012d}-{rows[-1][0]:012d}.seg")
            write_file(name + ".tmp", data, self.s.sync)
            self.hook("segment-tmp")
            os.rename(name + ".tmp", name)
            _fsync_dir(self.logdir)
            self.hook("segment-written")
            self.db.execute("BEGIN IMMEDIATE")
            self.db.executemany("UPDATE pk_outbox SET published=1 WHERE seq=?", [(r[0],) for r in rows])
            self.db.execute("COMMIT")
            self.hook("outbox-marked")
            return name
        finally:
            self._unlock()

    def segments(self):
        out = []
        for n in sorted(os.listdir(self.logdir)):
            if n.endswith(".seg") and not n.startswith("."):
                body, h = open(os.path.join(self.logdir, n)).read().rstrip("\n").rsplit("\n", 1)
                if sha_bytes(body.encode()) != h:
                    raise RuntimeError(f"segment {n} corrupt")
                out += json.loads(body)["entries"]
        return out

    def _recover_segments(self):
        for n in os.listdir(self.logdir):
            if n.endswith(".seg.tmp") and not n.startswith("."):
                os.unlink(os.path.join(self.logdir, n))     # engine's own unpublished temporary
        seqs = [(e["seq"],) for e in self.segments()]
        if seqs and MUTANT != "no-segment-recovery":
            self.db.execute("BEGIN IMMEDIATE")
            self.db.executemany("UPDATE pk_outbox SET published=1 WHERE seq=? AND published=0", seqs)
            self.db.execute("COMMIT")

    # ================================================================== recovery
    def recover(self):
        self._lock()
        try:
            self.s.recover()
            known = {r[0]: (r[1], r[2]) for r in self.j.execute("SELECT id, state, run FROM plans")}
            for pid in os.listdir(self.payloads):
                if pid.startswith("."):
                    continue
                if pid not in known or known[pid][0] == "refused" or (known[pid][0] == "done" and not known[pid][1]):
                    self._drop_payloads(pid)
            for (pid,) in self.j.execute("SELECT id FROM plans WHERE state IN ('accepted','applying') "
                                         "ORDER BY created").fetchall():
                self._run(self.load(pid))
        finally:
            self._unlock()
        self.publish()

    # ================================================================== inbox
    def drain_inbox(self):
        out = []
        for seq, req in self.db.execute("SELECT seq, request FROM pk_inbox WHERE state='pending' ORDER BY seq").fetchall():
            req = json.loads(req)
            plan = self.apply(req["steps"], run=req.get("run"), origin="inbox", idem=f"inbox:{seq}", inbox_seq=seq,
                              publish=False)
            if plan["state"] == "refused":
                self._inbox_result(seq, plan["id"], "refused", plan["details"])
            out.append(plan)
        self.publish()
        return out

    # ================================================================== agent runs
    def receipts(self, run):
        return [{"n": r[0], "plan": r[1], "step": r[2], "store": r[3], "kind": r[4], "target": r[5],
                 "base": json.loads(r[6]) if r[6] else None, "result": json.loads(r[7]) if r[7] else None}
                for r in self.db.execute("SELECT n, plan, step, store, kind, target, base, result FROM pk_receipts "
                                         "WHERE run=? ORDER BY n", (run,))]

    def run_status(self, run):
        plans = self.j.execute("SELECT id, state, steps FROM plans WHERE run=?", (run,)).fetchall()
        rec = self.receipts(run)
        planned = sum(len([s for s in json.loads(p[2])]) for p in plans)
        states = [p[1] for p in plans]
        if not plans:
            st = "unknown"
        elif any(s in ("accepted", "applying") for s in states):
            st = "unfinished"
        elif all(s == "done" for s in states):
            st = "done"
        elif all(s == "refused" for s in states):
            st = "refused"
        else:
            st = "partial"
        rv = self.load(idem=f"revert:{run}")
        if rv:
            items = (rv.get("details") or {}).get("items") or []
            st = ("reverted" if rv["state"] == "done" else f"revert-{rv['state']}") + \
                (f" with {len(items)} review item(s)" if items else "")
        return {"run": run, "status": st, "plans": len(plans), "steps_planned": planned,
                "steps_applied": len(rec), "revert_plan": rv["id"] if rv else None}

    def revert_run(self, run):
        """A compensating plan against the CURRENT state. Intervening edits are kept: text by 3-way
        merge (the run's change is removed, the human's stays), rows per field, moves only if the
        record is still where the run put it. What cannot be reverted becomes a review item."""
        old = self.load(idem=f"revert:{run}")
        if old:
            old["retry"] = True
            return old, old.get("details", {}).get("items", [])
        steps, items, moves = [], [], []
        rec = list(reversed(self.receipts(run)))
        idx = Index(self.root, load_names(self.root))
        for r in rec:
            if r["kind"] == "move":
                cur = idx.by_id.get(r["target"], [])
                src, dst = r["base"]["path"], r["result"]["path"]
                if cur == [dst] and not os.path.lexists(self.s.p(src)):
                    sid = f"rv-{r['step']}"
                    steps.append({"id": sid, "kind": "move", "src": dst, "dst": src, "record": r["target"],
                                  "base": sha(self.s.p(dst))})
                    moves.append(sid)
                else:
                    items.append({"receipt": r["step"], "why": f"{r['target']} is no longer at {dst} or {src} is taken"})
        for r in rec:
            sid = f"rv-{r['plan'][-4:]}-{r['step']}"
            if r["kind"] == "replace":
                path = r["target"]
                cur = read_or_none(self.s.p(path))
                op, key = r["base"]["custody"]
                base_b = read_or_none(self.s.held(op, key))
                if base_b is None or sha_bytes(base_b) != r["base"]["sha"]:
                    items.append({"receipt": r["step"], "file": path, "why": "the base bytes are no longer retained"})
                    continue
                if cur is None:
                    items.append({"receipt": r["step"], "file": path, "why": "file gone since the run"})
                    continue
                if sha_bytes(cur) == r["result"]["sha"]:
                    new = base_b
                else:
                    result_b = self._result_bytes(r)
                    if result_b is None:
                        items.append({"receipt": r["step"], "file": path, "why": "edited since the run; run result unknown"})
                        continue
                    merged, nconf = merge3(result_b.decode(), cur.decode(), base_b.decode())
                    if merged is None:
                        items.append({"receipt": r["step"], "file": path,
                                      "why": f"edited since the run; {nconf} conflicting region(s); kept as is"})
                        continue
                    new = merged.encode()
                if new == cur:
                    continue
                links = [tuple(x) for x in (r["base"].get("links") or []) if f"[[{x[0]}]]" in new.decode()]
                steps.append({"id": sid, "kind": "replace", "path": path, "base": sha_bytes(cur),
                              "template": new.decode(), "expect_links": links, "deps": list(moves)})
            elif r["kind"] == "create":
                cur = sha_or_none(self.s.p(r["target"]))
                if cur is None:
                    continue
                if cur == r["result"]["sha"]:
                    steps.append({"id": sid, "kind": "remove", "path": r["target"], "base": cur})
                else:
                    items.append({"receipt": r["step"], "file": r["target"], "why": "created by the run, edited since; kept"})
            elif r["kind"] == "remove":
                op, key = r["base"]["custody"]
                base_b = read_or_none(self.s.held(op, key))
                if os.path.lexists(self.s.p(r["target"])):
                    items.append({"receipt": r["step"], "file": r["target"], "why": "path taken since the run"})
                elif base_b is None or sha_bytes(base_b) != r["base"]["sha"]:
                    items.append({"receipt": r["step"], "file": r["target"], "why": "the base bytes are no longer retained"})
                else:
                    steps.append({"id": sid, "kind": "create", "path": r["target"], "template": base_b.decode()})
            elif r["kind"] == "row_update":
                cur = self.row(r["target"])
                setf, kept = {}, []
                for f, v in r["result"]["fields"].items():
                    if cur["fields"].get(f) == v:
                        setf[f] = r["base"]["fields"].get(f)
                    else:
                        kept.append(f)
                if kept:
                    items.append({"receipt": r["step"], "row": r["target"],
                                  "why": f"field(s) {kept} changed since the run; kept"})
                if setf:
                    steps.append({"id": sid, "kind": "row_update", "rid": r["target"], "base_rev": cur["rev"],
                                  "set": setf, "deps": list(moves)})
            elif r["kind"] == "row_create":
                items.append({"receipt": r["step"], "row": r["target"], "why": "row deletion not modelled"})
        plan = self.apply(steps, run=f"{run}.revert", idem=f"revert:{run}")
        plan["details"] = dict(plan.get("details") or {}, items=items)
        self._save(plan)
        return plan, items

    def cleanup(self, release_runs=(), **kw):
        """The cleanup command, run through the engine: custody that an agent run's receipts still
        reference (its revert needs the base bytes) is pinned unless the human releases that run."""
        runs = {r[0]: r[1] for r in self.j.execute("SELECT id, run FROM plans WHERE run IS NOT NULL")}
        pinned = {pid for pid, run in runs.items() if run not in release_runs and not run.endswith(".revert")}
        return self.s.cleanup(keep_ops=pinned, **kw)

    def _result_bytes(self, r):
        """The bytes the run wrote: its payload (a run's payloads are kept as its result values)."""
        d = os.path.join(self.payloads, r["plan"])
        if os.path.isdir(d):
            for n in sorted(os.listdir(d)):
                b = read_or_none(os.path.join(d, n))
                if b is not None and sha_bytes(b) == r["result"]["sha"]:
                    return b
        return None
