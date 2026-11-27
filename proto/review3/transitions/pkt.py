"""R3 transitions on a real file system (single replica): no-replace creation, custody, a transition
record with epoch / inventory / preconditions / mapping, phases plan -> stage -> activate -> retire,
late-edit import, rollback that restores sources and removes only what the transition created.
Also: the 0.5 -> table/2 schema upgrade as a transition, and backup as a transition (one epoch,
one inventory over files, rows, log and device state).

Link rewriting for the type-rename case reuses the COPIED 0.6 scanner (repro06/migrate.py,
unmodified): R3 changes how a plan is applied, not how references are found.
"""
import ctypes
import errno
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "repro06"))
import migrate as mg  # noqa: E402  (copied 0.6 code, used for scan/process/verify only)

_libc = ctypes.CDLL(None, use_errno=True)
RENAME_EXCL = 0x00000004


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode("utf-8")).hexdigest()


class Refused(Exception):
    """A precondition failed. Nothing was written."""


class Crash(Exception):
    """Injected process death between two file-system actions."""


class Contested(Exception):
    """A step's destination or base changed after the plan. Dependent steps are suspended."""


# ------------------------------------------------------------------ primitives (R2)
def rename_noreplace(src, dst):
    """Atomic rename that fails with EEXIST instead of replacing (macOS renamex_np RENAME_EXCL;
    elsewhere link+unlink, which is also no-replace)."""
    src, dst = os.fsencode(str(src)), os.fsencode(str(dst))
    if hasattr(_libc, "renamex_np"):
        if _libc.renamex_np(src, dst, RENAME_EXCL) != 0:
            e = ctypes.get_errno()
            raise FileExistsError(e, os.strerror(e), dst) if e == errno.EEXIST else OSError(e, os.strerror(e), dst)
        return
    os.link(src, dst)
    os.unlink(src)


def fsync_file(p):
    fd = os.open(p, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create_noreplace(path, data):
    """Bytes go to a temporary first, then appear whole at `path` or not at all."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.pk-tmp-{os.getpid()}-{threading.get_ident()}")
    with open(tmp, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        f.flush()
        os.fsync(f.fileno())
    try:
        rename_noreplace(tmp, path)
    except FileExistsError:
        os.unlink(tmp)
        raise


def tree_digest(root, skip=()):
    root = Path(root)
    files, dirs = {}, set()
    for dp, dn, fn in os.walk(root):
        rel = Path(dp).relative_to(root).as_posix()
        if any(rel == s or rel.startswith(s + "/") for s in skip):
            dn[:] = []
            continue
        for d in dn:
            r = (Path(dp) / d).relative_to(root).as_posix()
            if not any(r == s or r.startswith(s + "/") for s in skip):
                dirs.add(r)
        for f in fn:
            p = Path(dp) / f
            files[p.relative_to(root).as_posix()] = sha(p.read_bytes())
    return {"files": files, "dirs": sorted(dirs)}


# ------------------------------------------------------------------ custody (R2)
class Custody:
    """Displaced files are renamed into .plainkeep/engine/custody/<op>/ on the same volume, never
    unlinked. Each item records the bytes the engine expected; a release imports anything else."""

    def __init__(self, root, op):
        self.root = Path(root)
        self.dir = self.root / ".plainkeep/engine/custody" / op
        self.man = self.dir / "custody.json"

    def _load(self):
        return json.loads(self.man.read_text()) if self.man.exists() else {}

    def _save(self, m):
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.man.with_suffix(".tmp")
        tmp.write_text(json.dumps(m, sort_keys=True))
        os.replace(tmp, self.man)

    def take(self, rel, expected_sha):
        src = self.root / rel
        dst = self.dir / "files" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        m = self._load()
        m[rel] = {"expected": expected_sha, "held": True}
        self._save(m)           # intent first: a crash after this and before the rename is recoverable
        os.rename(src, dst)
        st = os.stat(dst)
        m[rel]["sig"] = [st.st_size, st.st_mtime_ns, st.st_ctime_ns]
        self._save(m)

    def has(self, rel):
        return (self.dir / "files" / rel).exists()

    def path(self, rel):
        return self.dir / "files" / rel

    def restore(self, rel):
        rename_noreplace(self.dir / "files" / rel, self.root / rel)
        m = self._load()
        m.pop(rel, None)
        self._save(m)

    def changed(self):
        """Items whose bytes are no longer what the engine expected (a held descriptor wrote)."""
        out = []
        for rel, it in sorted(self._load().items()):
            p = self.dir / "files" / rel
            if p.exists() and sha(p.read_bytes()) != it["expected"]:
                out.append((rel, p.read_bytes()))
        return out

    def items(self):
        return self._load()

    def drop(self):
        if self.dir.exists():
            shutil.rmtree(self.dir)
        tidy_up(self.dir.parent, self.root)


def tidy_up(p, root):
    p = Path(p)
    while p != Path(root) and p.exists() and p.is_dir() and not any(p.iterdir()):
        p.rmdir()
        p = p.parent


# ------------------------------------------------------------------ the transition record
def _manifest_epoch(text):
    m = re.search(r"^epoch:[ \t]*(\d+)[ \t]*$", text, re.M)
    return int(m.group(1)) if m else 0


def _with_epoch(text, n):
    if re.search(r"^epoch:.*$", text, re.M):
        return re.sub(r"^epoch:.*$", f"epoch: {n}", text, count=1, flags=re.M)
    h, end = mg.header_of(text)
    return text[: end - 3] + f"epoch: {n}\n" + text[end - 3:]


class LocalTransition:
    """A type rename (with every reference rewritten) as an R3 transition on one replica.

    Phases are journaled in .plainkeep/engine/transitions/<id>/state.json. Every file-system action
    goes through self._act(), which an injected `budget` turns into a crash point."""

    def __init__(self, root, ctx=None, tid=None, budget=None, members=("laptop",), me="laptop"):
        self.root = Path(root)
        self.ctx = ctx or mg.Rename()
        self.budget = budget
        self.members, self.me = list(members), me
        self.tid = tid
        self.actions = 0

    # -- crash points
    def _act(self, what):
        self.actions += 1
        if self.budget is not None:
            if self.budget <= 0:
                raise Crash(what)
            self.budget -= 1

    @property
    def tdir(self):
        return self.root / ".plainkeep/engine/transitions" / self.tid

    def record_path(self):
        return self.root / "plainkeep/transitions" / f"{self.tid}.md"

    def _state(self):
        return json.loads((self.tdir / "state.json").read_text())

    def _save(self, st):
        p = self.tdir / "state.json"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(st, sort_keys=True))
        os.replace(tmp, p)

    def record(self):
        t = self.record_path().read_text()
        return json.loads(t.split("```json\n", 1)[1].split("\n```", 1)[0])

    # -- 1. plan
    def plan(self):
        root = self.root
        s = mg.scan(root, self.ctx)
        steps = []
        for rel, (dst, old, new) in sorted(s["files"].items()):
            if dst != rel or new != old:
                steps.append({"src": rel, "dst": dst, "before": sha(old), "after": sha(new), "text": new})
        man = (root / "plainkeep/vault.md").read_text(encoding="utf-8")
        e0 = _manifest_epoch(man)
        steps.append({"src": "plainkeep/vault.md", "dst": "plainkeep/vault.md", "before": sha(man),
                      "after": sha(_with_epoch(man, e0 + 1)), "text": _with_epoch(man, e0 + 1), "manifest": True})
        # preconditions: every source with its revision, every destination with its expected absence
        refusals, dsts = [], {}
        for st in steps:
            if st["dst"] != st["src"]:
                if (root / st["dst"]).exists() or os.path.lexists(root / st["dst"]):
                    refusals.append(("destination-occupied", st["dst"]))
                if st["dst"] in dsts:
                    refusals.append(("destination-twice", st["dst"]))
                dsts[st["dst"]] = st["src"]
            if sha((root / st["src"]).read_bytes()) != st["before"]:
                refusals.append(("source-changed", st["src"]))
        if refusals:
            raise Refused(refusals)
        body = {
            "kind": "rename", "rename": {"from": self.ctx.ot, "to": self.ctx.nt, "folder_from": self.ctx.oc,
                                          "folder_to": self.ctx.nc},
            "epoch_from": e0, "epoch_to": e0 + 1,
            "inventory": {st["dst"]: st["after"] for st in steps},
            "preconditions": {"sources": {st["src"]: st["before"] for st in steps},
                              "destinations": {st["dst"]: (None if st["dst"] != st["src"] else st["before"]) for st in steps}},
            "mapping": {st["src"]: st["dst"] for st in steps if st["src"] != st["dst"]},
            "retire": sorted(st["src"] for st in steps if st["src"] != st["dst"]),
            "members": self.members,
        }
        self.tid = self.tid or "tr-" + sha(json.dumps(body, sort_keys=True))[:10]
        dirs_before = tree_digest(root)["dirs"]
        rec = f"---\ntype: transition\nid: {self.tid}\nstate: planned\n---\n```json\n{json.dumps(body, sort_keys=True, indent=1)}\n```\n"
        self.tdir.mkdir(parents=True, exist_ok=True)
        (self.tdir / "steps.json").write_text(json.dumps(steps))
        (self.tdir / "record.md").write_text(rec)
        self._save({"phase": "planned", "done": [], "dirs_before": dirs_before, "acks": [], "late": []})
        self.ensure_record()
        return body

    def ensure_record(self):
        if not self.record_path().exists():
            self._act("write record")
            create_noreplace(self.record_path(), (self.tdir / "record.md").read_text())

    def steps(self):
        return json.loads((self.tdir / "steps.json").read_text())

    # -- 2. stage: new objects written where nothing reads them
    def stage(self):
        st = self._state()
        if st["phase"] not in ("planned", "staging"):
            return
        st["phase"] = "staging"
        self._save(st)
        self.ensure_record()
        for i, s in enumerate(self.steps()):
            p = self.tdir / "stage" / s["dst"]
            if p.exists() and sha(p.read_bytes()) == s["after"]:
                continue
            self._act(f"stage {s['dst']}")
            if p.exists():
                p.unlink()
            create_noreplace(p, s["text"])
        st["phase"] = "staged"
        self._save(st)

    # -- 3. activate: only when the whole inventory is present and verified
    def inventory_ok(self):
        for s in self.steps():
            p = self.tdir / "stage" / s["dst"]
            placed = self.root / s["dst"]
            if p.exists() and sha(p.read_bytes()) == s["after"]:
                continue
            if placed.exists() and sha(placed.read_bytes()) == s["after"]:
                continue                                    # already placed before a crash
            return False
        return True

    def activate(self):
        st = self._state()
        if st["phase"] in ("active", "retiring", "retired"):
            return
        if not self.inventory_ok():
            raise Refused("inventory incomplete")
        st["phase"] = "activating"
        self._save(st)
        cus = Custody(self.root, self.tid)
        steps = self.steps()
        # in-place replacements first need their exact base; moved destinations need absence
        for s in steps:
            dst, src = self.root / s["dst"], self.root / s["src"]
            staged = self.tdir / "stage" / s["dst"]
            if s["dst"] == s["src"]:
                cur = sha(dst.read_bytes()) if dst.exists() else None
                if cur == s["after"]:
                    continue
                if cur is None and cus.has(s["src"]):
                    pass                                    # crashed between custody and placement
                elif cur != s["before"]:
                    # edited after the plan: re-stage from the current bytes (same mapping), custody keeps them
                    text = mg.process(s["src"], dst.read_text(encoding="utf-8"), self._kind(s["src"]), self.ctx)[0] \
                        if not s.get("manifest") else _with_epoch(dst.read_text(), self.record()["epoch_to"])
                    self._act("restage")
                    staged.unlink()
                    create_noreplace(staged, text)
                    s["after"] = sha(text)
                    s["before"] = cur
                    (self.tdir / "steps.json").write_text(json.dumps(steps))
                    st["late"].append({"path": s["src"], "phase": "pre-activation"})
                    self._save(st)
                if dst.exists():
                    self._act(f"custody {s['src']}")
                    cus.take(s["src"], s["before"])
                self._act(f"place {s['dst']}")
                try:
                    rename_noreplace(staged, dst)
                except FileExistsError:
                    raise Contested(s["dst"])
            else:
                if dst.exists():
                    if sha(dst.read_bytes()) == s["after"] and not staged.exists():
                        continue                            # placed before a crash
                    raise Contested(s["dst"])               # occupied after the plan: never clobber
                if not src.exists() and not cus.has(s["src"]):
                    raise Contested(s["src"])
                self._act(f"create {s['dst']}")
                dst.parent.mkdir(parents=True, exist_ok=True)
                rename_noreplace(staged, dst)
        st["phase"] = "active"
        st["acks"] = sorted(set(st["acks"]) | {self.me})
        self._save(st)

    def _kind(self, rel):
        return mg.classify(rel, mg.unmanaged_globs(self.root))

    def ack(self, member):
        st = self._state()
        st["acks"] = sorted(set(st["acks"]) | {member})
        self._save(st)

    # -- late edits: anything at an old path that is not the inventory base is imported through the mapping
    def import_late(self):
        st = self._state()
        cus = Custody(self.root, self.tid)
        n = 0
        for s in self.steps():
            if s["src"] == s["dst"]:
                continue
            src, dst = self.root / s["src"], self.root / s["dst"]
            sources = []
            if src.exists() and sha(src.read_bytes()) != s["before"]:
                sources.append(("path", src.read_text(encoding="utf-8")))
            if cus.has(s["src"]):
                p = cus.path(s["src"])
                if sha(p.read_bytes()) != s["before"] and not any(x.get("custody_sha") == sha(p.read_bytes()) for x in st["late"]):
                    sources.append(("custody", p.read_text(encoding="utf-8")))
            for where, text in sources:
                new = mg.process(s["src"], text, self._kind(s["src"]), self.ctx)[0]
                if any(x.get("new") == sha(new) for x in st["late"]):
                    continue
                cur = sha(dst.read_bytes()) if dst.exists() else None
                if cur == s["after"]:                       # target unchanged since activation: supersede the base
                    self._act(f"late replace {s['dst']}")
                    cus2 = Custody(self.root, self.tid + "-late")
                    cus2.take(s["dst"], cur)
                    create_noreplace(dst, new)
                    target = s["dst"]
                else:                                       # target edited too: a sibling, never an overwrite
                    stem = s["dst"][:-3]
                    target = f"{stem}--conflict-{sha(new)[:16]}.md"
                    self._act(f"late sibling {target}")
                    if not (self.root / target).exists():
                        create_noreplace(self.root / target, new)
                rec = {"path": s["src"], "from": where, "new": sha(new), "target": target}
                if where == "custody":
                    rec["custody_sha"] = sha(text)
                st["late"].append(rec)
                self._save(st)
                n += 1
        return n

    # -- 4. retire the old projection: only after every member acknowledged activation
    def retire(self):
        st = self._state()
        if st["phase"] == "retired":
            return
        missing = sorted(set(self.members) - set(st["acks"]))
        if missing:
            raise Refused(("not-acknowledged", missing))
        self.import_late()
        st = self._state()
        st["phase"] = "retiring"
        self._save(st)
        cus = Custody(self.root, self.tid)
        for s in self.steps():
            if s["src"] == s["dst"] or not (self.root / s["src"]).exists():
                continue
            cur = sha((self.root / s["src"]).read_bytes())
            self._act(f"retire {s['src']}")
            cus.take(s["src"], cur)                         # projection removal: custody, never unlink
        for s in self.steps():
            tidy_up((self.root / s["src"]).parent, self.root)
        st["phase"] = "retired"
        st["retired_paths"] = sorted(s["src"] for s in self.steps() if s["src"] != s["dst"])
        self._save(st)
        self._rewrite_record("retired")

    def _rewrite_record(self, state):
        p = self.record_path()
        t = p.read_text()
        t2 = re.sub(r"^state: .*$", f"state: {state}", t, count=1, flags=re.M)
        tmp = p.with_name(p.name + ".pk-tmp")
        tmp.write_text(t2)
        os.replace(tmp, p)  # the transition's own record: the engine created it, a plain replace is fine

    # -- custody release: only bytes that are still what the engine expected are dropped
    def release(self):
        imported = self.import_late()
        st = self._state()
        if st["phase"] != "retired":
            raise Refused("release before retire")
        cus = Custody(self.root, self.tid)
        if cus.changed() and imported == 0:
            unimported = [r for r, b in cus.changed() if not any(x.get("custody_sha") == sha(b) for x in st["late"])
                          and r not in [s["src"] for s in self.steps() if s["src"] == s["dst"]]]
            if unimported:
                raise Refused(("custody-changed", unimported))
        cus.drop()
        Custody(self.root, self.tid + "-late").drop()
        shutil.rmtree(self.tdir)
        tidy_up(self.tdir.parent, self.root)
        return imported

    # -- rollback: restore sources from custody, remove only what the transition created
    def rollback(self):
        if not (self.tdir / "state.json").exists():         # finished before a crash: only tidy
            tidy_up(self.tdir.parent, self.root)
            return
        st = self._state()
        cus = Custody(self.root, self.tid)
        steps = self.steps()
        problems = []
        for s in reversed(steps):
            dst, src = self.root / s["dst"], self.root / s["src"]
            if s["dst"] == s["src"]:
                if cus.has(s["src"]):
                    if dst.exists():
                        if sha(dst.read_bytes()) != s["after"]:
                            problems.append(("edited-since-activation", s["dst"]))
                            continue
                        self._act(f"unplace {s['dst']}")
                        dst.unlink()                        # bytes this transition created
                    self._act(f"restore {s['src']}")
                    cus.restore(s["src"])
            else:
                if dst.exists() and not (self.tdir / "stage" / s["dst"]).exists():
                    if sha(dst.read_bytes()) != s["after"]:
                        problems.append(("edited-since-activation", s["dst"]))
                        continue
                    self._act(f"remove created {s['dst']}")
                    dst.unlink()                            # bytes this transition created
                if cus.has(s["src"]):
                    self._act(f"restore {s['src']}")
                    cus.restore(s["src"])
        if problems:
            raise Refused(("rollback-needs-reverse-transition", problems))
        self._act("drop record")
        if self.record_path().exists():
            self.record_path().unlink()                     # created by this transition
        cus.drop()
        before = set(st["dirs_before"])
        for d in sorted((x for x in tree_digest(self.root, skip=(".plainkeep/engine/transitions",))["dirs"]
                         if x not in before), key=lambda x: -x.count("/")):
            p = self.root / d
            if p.exists() and not any(p.iterdir()):
                p.rmdir()
        shutil.rmtree(self.tdir)                            # rollback evidence goes last
        tidy_up(self.tdir.parent, self.root)

    def phase(self):
        if self.tid is None:
            return None
        return self._state()["phase"] if (self.tdir / "state.json").exists() else None

    def run(self):
        if self.phase() is None:
            self.plan()
        self.stage()
        self.activate()


# ------------------------------------------------------------------ schema upgrade as a transition
V05_COLUMNS = ["id", "slug", "path", "header", "body", "rev", "dirty"]
V06_COLUMNS = V05_COLUMNS + ["seq"]

TABLE2 = """
CREATE TABLE records_t2(
  id        TEXT PRIMARY KEY,
  scope_key TEXT NOT NULL DEFAULT '',
  name_key  TEXT NOT NULL,
  path      TEXT NOT NULL,
  header    TEXT NOT NULL CHECK (json_valid(header)),
  body      TEXT NOT NULL,
  rev       TEXT NOT NULL,
  epoch     INTEGER NOT NULL,
  CHECK (json_extract(header, '$.id') IS NULL OR json_extract(header, '$.id') = id));
"""
TABLE2_AFTER = [
    "CREATE UNIQUE INDEX records_name ON records(scope_key, name_key)",
    "CREATE TRIGGER records_engine_ins BEFORE INSERT ON records BEGIN SELECT pk_engine_write(); END",
    "CREATE TRIGGER records_engine_upd BEFORE UPDATE ON records BEGIN SELECT pk_engine_write(); END",
    "CREATE TRIGGER records_engine_del BEFORE DELETE ON records BEGIN SELECT pk_engine_write(); END",
]


def engine_conn(path):
    c = sqlite3.connect(path, isolation_level=None)
    c.create_function("pk_engine_write", 0, lambda: 1)
    return c


def row_hash(id_, header, body):
    return sha(json.dumps([id_, json.loads(header), body], sort_keys=True))


def name_key(slug):
    import unicodedata
    return unicodedata.normalize("NFC", slug).casefold()


def table_dump(c, table="records"):
    return [r for r in c.execute(f"SELECT * FROM {table} ORDER BY 1")]


def schema_upgrade(path, budget=None):
    """0.5 or 0.6 `records` -> table/2 as a transition: plan (source schema and destination absence),
    stage (records_t2, invisible), verify (per-row hashes), activate (one SQLite transaction renames),
    retire later (records_retired_<epoch> kept until every member acknowledged)."""
    c = engine_conn(path)
    steps = [0]

    def act(what):
        steps[0] += 1
        if budget is not None and steps[0] > budget:
            raise Crash(what)

    cols = [r[1] for r in c.execute("PRAGMA table_info(records)")]
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if cols not in (V05_COLUMNS, V06_COLUMNS):
        raise Refused(("unknown-source-schema", cols))
    if "records_t2" in tables and not c.execute("SELECT value FROM pkf_meta WHERE key='staging:t2'").fetchone():
        raise Refused(("destination-occupied", "records_t2"))
    epoch = int((c.execute("SELECT value FROM pkf_meta WHERE key='epoch'").fetchone() or ["0"])[0])
    retired = f"records_retired_{epoch}"
    if retired in tables:
        raise Refused(("destination-occupied", retired))
    inv = {r[0]: row_hash(r[0], r[1], r[2]) for r in c.execute("SELECT id, header, body FROM records")}
    # stage (idempotent: a crash leaves records_t2 marked staging, which the next run rebuilds)
    act("stage")
    c.execute("BEGIN IMMEDIATE")
    c.execute("DROP TABLE IF EXISTS records_t2")
    c.execute(TABLE2)
    c.execute("INSERT OR REPLACE INTO pkf_meta VALUES('staging:t2', ?)", (json.dumps({"epoch_to": epoch + 1}),))
    for id_, slug, path_, header, body, rev in c.execute("SELECT id, slug, path, header, body, rev FROM records").fetchall():
        c.execute("INSERT INTO records_t2(id, scope_key, name_key, path, header, body, rev, epoch) VALUES(?,?,?,?,?,?,?,?)",
                  (id_, "", name_key(slug), path_, header, body, rev, epoch + 1))
    c.execute("COMMIT")
    act("verify")
    got = {r[0]: row_hash(r[0], r[1], r[2]) for r in c.execute("SELECT id, header, body FROM records_t2")}
    if got != inv:
        raise Refused(("verify-failed", sorted(set(got.items()) ^ set(inv.items()))[:3]))
    act("activate")
    meta_before = {k: v for k, v in c.execute(
        "SELECT key, value FROM pkf_meta WHERE key IN ('encoding','epoch')")}
    triggers = [(n, q) for n, q in c.execute(
        "SELECT name, sql FROM sqlite_master WHERE type='trigger' AND tbl_name='records' ORDER BY name")]
    c.execute("BEGIN IMMEDIATE")
    # Triggers are dropped and kept verbatim in the transition record: SQLite re-parses them on RENAME, so a
    # broken one (the 0.6 seq trigger on a 0.5 table) would make the rename itself fail. Indexes travel.
    for n, _ in triggers:
        c.execute(f"DROP TRIGGER {n}")
    c.execute(f"ALTER TABLE records RENAME TO {retired}")
    c.execute("ALTER TABLE records_t2 RENAME TO records")
    for s in TABLE2_AFTER:
        c.execute(s)
    c.execute("INSERT OR REPLACE INTO pkf_meta VALUES('encoding', 'table/2')")
    c.execute("INSERT OR REPLACE INTO pkf_meta VALUES('epoch', ?)", (str(epoch + 1),))
    c.execute("INSERT OR REPLACE INTO pkf_meta VALUES('transition:schema', ?)",
              (json.dumps({"retired": retired, "inventory": len(inv), "epoch_from": epoch, "meta_before": meta_before,
                          "triggers": triggers}),))
    c.execute("DELETE FROM pkf_meta WHERE key='staging:t2'")
    c.execute("COMMIT")
    c.close()
    return {"epoch": epoch + 1, "rows": len(inv), "retired": retired}


def schema_rollback(path):
    c = engine_conn(path)
    t = c.execute("SELECT value FROM pkf_meta WHERE key='transition:schema'").fetchone()
    if not t:
        c.execute("BEGIN IMMEDIATE")
        c.execute("DROP TABLE IF EXISTS records_t2")       # staged only: the transition created it
        c.execute("DELETE FROM pkf_meta WHERE key='staging:t2'")
        c.execute("COMMIT")
        return "nothing-active"
    info = json.loads(t[0])
    c.execute("BEGIN IMMEDIATE")
    for s in ("records_engine_ins", "records_engine_upd", "records_engine_del"):
        c.execute(f"DROP TRIGGER IF EXISTS {s}")
    c.execute("DROP INDEX IF EXISTS records_name")
    c.execute("DROP TABLE records")                        # created by the transition (verify rows first in real code)
    c.execute(f"ALTER TABLE {info['retired']} RENAME TO records")
    for _, q in info.get("triggers", []):
        c.execute(q)
    prev = info.get("meta_before", {})
    c.execute("DELETE FROM pkf_meta WHERE key IN ('transition:schema','encoding','epoch')")
    for k, v in prev.items():
        c.execute("INSERT INTO pkf_meta VALUES(?, ?)", (k, v))
    c.execute("COMMIT")
    c.close()
    return "restored"
