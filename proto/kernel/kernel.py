"""PKF 0.3 kernel prototype: two record stores behind one commit protocol.

Stores
  files  one Markdown file per record (types, vault.md and maps always live here)
  table  one row per record in vault.sqlite, for types whose contract says `storage: table`

Commit protocol (the same for both stores and for a mix of them)
  1  take the writer lock (one writer at a time, any number of processes)
  2  finish any intent a crash left behind
  3  check every change's base revision against the stores; refuse if any differ: nothing written
  4  log the intent durably (.pk/txlog.sqlite): the full target of every change
  5  apply table changes in one SQLite transaction, each as compare-and-swap on the revision
  6  apply file changes one by one: temp file, re-check the base, atomic rename
  7  mark the intent done
A change whose compare-and-swap fails after step 4 (someone edited the record in between) becomes a
conflict copy next to it, so nothing is overwritten and nothing is lost. Recovery replays steps 5-7
for a pending intent; every step is idempotent, so recovery can run any number of times.

Crash testing: PK_CRASH_AT=<point> makes the process exit hard at that point.
"""
import fcntl
import hashlib
import json
import os
import sqlite3
from pathlib import Path

import codec

DB = "vault.sqlite"
ALWAYS_FILES = {"type", "vault", "map"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS pkf_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS records(
  id TEXT PRIMARY KEY,
  slug TEXT NOT NULL,
  path TEXT NOT NULL,
  header TEXT NOT NULL CHECK (json_valid(header)),
  body TEXT NOT NULL,
  rev TEXT NOT NULL,
  dirty INTEGER NOT NULL DEFAULT 1,
  type TEXT GENERATED ALWAYS AS (json_extract(header, '$.type')) VIRTUAL,
  title TEXT GENERATED ALWAYS AS (json_extract(header, '$.title')) VIRTUAL,
  kind TEXT GENERATED ALWAYS AS (json_extract(header, '$.kind')) VIRTUAL,
  status TEXT GENERATED ALWAYS AS (json_extract(header, '$.status')) VIRTUAL);
CREATE UNIQUE INDEX IF NOT EXISTS records_slug ON records(slug COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS records_type ON records(type, kind);
CREATE TRIGGER IF NOT EXISTS records_external AFTER UPDATE OF header, body ON records
  WHEN NEW.rev = OLD.rev BEGIN UPDATE records SET dirty = 1 WHERE id = NEW.id; END;
"""


class Refused(Exception):
    """The request breaks a rule or is based on a stale revision. Nothing was written."""


def crash_point(name):
    if os.environ.get("PK_CRASH_AT") == name:
        os._exit(137)


def slug_of(path):
    return Path(path).name.removesuffix(".md").lower()


def conflict_copy(ch):
    """Deterministic name and id for a change that lost a compare-and-swap."""
    h = codec.content_hash(ch["header"], ch["body"])
    slug = f"{ch['slug'][:60]}--conflict-{h[:8]}"
    header = dict(ch["header"], id="pk_" + hashlib.sha256(f"{ch['id']}\n{h}".encode()).hexdigest()[:20],
                  conflict_of=f"[[{ch['slug']}]]")
    path = str(Path(ch["path"]).with_name(slug + ".md"))
    return dict(ch, op="put", id=header["id"], slug=slug, path=path, header=header, base=None)


# ---------------------------------------------------------------- stores
class FileStore:
    def __init__(self, root):
        self.root = root

    def scan(self):
        out, errors = {}, []
        for p in sorted(self.root.rglob("*.md")):
            rel = p.relative_to(self.root)
            if any(x.startswith(".") for x in rel.parts):
                continue
            try:
                h, b = codec.parse(p.read_bytes())
            except codec.CodecError as e:
                errors.append(("unreadable", rel.as_posix(), str(e)))
                continue
            out.setdefault(h.get("id"), []).append(
                {"store": "files", "path": rel.as_posix(), "slug": slug_of(rel), "header": h, "body": b,
                 "rev": codec.revision(slug_of(rel), h, b)})
        return out, errors

    def current_rev(self, path):
        p = self.root / path
        if not p.exists():
            return None
        h, b = codec.parse(p.read_bytes())
        return codec.revision(slug_of(path), h, b)

    def cas(self, ch, hook=None):
        """Compare-and-swap one file. Returns True, or False when the base no longer matches."""
        p = self.root / ch["path"]
        if ch["op"] == "delete":
            if self.current_rev(ch["path"]) != ch["base"]:
                return False
            p.unlink()
            return True
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.pk-tmp")
        data = codec.canonical(ch["header"], ch["body"]).encode()
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if hook:
            hook("before-rename", ch)
        if self.current_rev(ch["path"]) != ch["base"]:
            tmp.unlink()
            return False
        os.replace(tmp, p)
        fd = os.open(p.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return True


class TableStore:
    def __init__(self, root):
        self.con = sqlite3.connect(root / DB, isolation_level=None, timeout=30)
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.execute("PRAGMA synchronous=FULL")
        self.con.executescript(SCHEMA)
        self.con.execute("INSERT OR IGNORE INTO pkf_meta VALUES ('format','0.3'),('encoding','table/1')")

    def scan(self):
        out, errors = {}, []
        for rid, slug, path, h, b, rev, dirty in self.con.execute(
                "SELECT id, slug, path, header, body, rev, dirty FROM records"):
            header = codec.from_json(h)
            real = codec.revision(slug, header, b)
            if dirty or real != rev:
                errors.append(("external-edit", path, "changed outside the engine; re-indexed"))
            out.setdefault(rid, []).append({"store": "table", "path": path, "slug": slug, "header": header,
                                            "body": b, "rev": real})
        return out, errors

    def current_rev(self, rid):
        row = self.con.execute("SELECT slug, header, body FROM records WHERE id = ?", (rid,)).fetchone()
        return codec.revision(row[0], codec.from_json(row[1]), row[2]) if row else None

    def cas(self, ch):
        if self.current_rev(ch["id"]) != ch["base"]:
            return False
        if ch["op"] == "delete":
            self.con.execute("DELETE FROM records WHERE id = ?", (ch["id"],))
            return True
        rev = codec.revision(ch["slug"], ch["header"], ch["body"])
        if rev == ch["base"]:
            return True                                     # nothing to change
        row = (ch["slug"], ch["path"], codec.to_json(ch["header"]), codec.canon_body(ch["body"]), rev)
        if ch["base"] is None:
            self.con.execute("INSERT INTO records(id, slug, path, header, body, rev, dirty) VALUES (?,?,?,?,?,?,0)",
                             (ch["id"],) + row)
        else:
            self.con.execute("UPDATE records SET slug=?, path=?, header=?, body=?, rev=?, dirty=0 WHERE id=?",
                             row + (ch["id"],))
        return True


# ---------------------------------------------------------------- the kernel
class Kernel:
    def __init__(self, root, hook=None):
        self.root = Path(root).resolve()
        (self.root / ".pk").mkdir(exist_ok=True)
        fd = self._lock()                                   # creating or upgrading the stores is a write
        try:
            self.files, self.table = FileStore(self.root), TableStore(self.root)
            self.log = sqlite3.connect(self.root / ".pk" / "txlog.sqlite", isolation_level=None, timeout=30)
            self.log.execute("PRAGMA synchronous=FULL")
            self.log.execute("CREATE TABLE IF NOT EXISTS intents(tx INTEGER PRIMARY KEY, state TEXT, body TEXT)")
        finally:
            os.close(fd)
        self.hook = hook
        self.report = []

    # -- reading
    def storage(self, type_name):
        if type_name in ALWAYS_FILES:
            return "files"
        p = self.root / "types" / f"{type_name}.md"
        if not p.exists():
            return "files"
        h, _ = codec.parse(p.read_bytes())
        return h.get("storage") or "files"

    def index(self):
        """One view of every record, from both stores. Duplicates are errors, never silently merged."""
        if self.log.execute("SELECT 1 FROM intents WHERE state = 'pending'").fetchone():
            raise Refused("a commit is in progress or was interrupted; run recovery")
        f, fe = self.files.scan()
        t, te = self.table.scan()
        errors, recs, slugs = fe + te, {}, {}
        for rid, copies in list(f.items()) + list(t.items()):
            for c in copies:
                if rid in recs:
                    errors.append(("duplicate-id", c["path"], f"{rid} also at {recs[rid]['path']}"))
                    continue
                if c["slug"] in slugs:
                    errors.append(("duplicate-slug", c["path"], f"also {slugs[c['slug']]}"))
                recs[rid] = c
                slugs[c["slug"]] = c["path"]
        for rid, c in recs.items():
            want = self.storage(c["header"].get("type"))
            if c["store"] != want:
                errors.append(("wrong-store", c["path"], f"{c['header'].get('type')} is stored as {want}"))
        return recs, errors

    # -- writing
    def _lock(self):
        fd = os.open(self.root / ".pk" / "writer.lock", os.O_CREAT | os.O_RDWR)
        fcntl.flock(fd, fcntl.LOCK_EX)
        return fd

    def commit(self, changes):
        """changes: [{op: put|delete, id, slug, path, header, body, base, store?}]"""
        fd = self._lock()
        try:
            self._recover_locked()
            recs, _ = self.index()
            slugs = {c["slug"]: rid for rid, c in recs.items()}
            leaving = {c["id"] for c in changes if c["op"] == "delete"}
            for ch in changes:
                ch.setdefault("store", self.storage(ch["header"].get("type")) if ch["op"] == "put" else
                              recs.get(ch["id"], {}).get("store", "files"))
                cur = recs.get(ch["id"])
                if ch["base"] is None and ch["op"] == "put":
                    if cur is not None and ch["id"] not in leaving:
                        raise Refused(f"{ch['id']} already exists")
                    if slugs.get(ch["slug"]) not in (None, ch["id"]):
                        raise Refused(f"slug {ch['slug']} is taken")
                    if ch["store"] == "files" and (self.root / ch["path"]).exists() and \
                            not (cur and cur["path"] == ch["path"] and ch["id"] in leaving):
                        raise Refused(f"{ch['path']} exists")
                elif cur is None or cur["rev"] != ch["base"] or cur["store"] != ch["store"]:
                    raise Refused(f"{ch['slug']} changed since it was read")
            tx = self.log.execute("INSERT INTO intents(state, body) VALUES ('pending', ?)",
                                  (dump_changes(changes),)).lastrowid
            crash_point("after-intent")
            self._apply(tx, changes)
        finally:
            os.close(fd)

    def _apply(self, tx, changes):
        rows = [c for c in changes if c["store"] == "table"]
        if self.hook:
            self.hook("before-table", None)
        self.table.con.execute("BEGIN IMMEDIATE")
        for ch in rows:
            self._cas_or_copy(ch, recovering=False)
        self.table.con.execute("COMMIT")
        crash_point("after-table")
        for i, ch in enumerate(c for c in changes if c["store"] == "files"):
            self._cas_or_copy(ch, recovering=False)
            crash_point(f"after-file-{i + 1}")
        self.log.execute("UPDATE intents SET state = 'done' WHERE tx = ?", (tx,))

    def _target_rev(self, ch):
        return None if ch["op"] == "delete" else codec.revision(ch["slug"], ch["header"], ch["body"])

    def _current(self, ch):
        return self.table.current_rev(ch["id"]) if ch["store"] == "table" else self.files.current_rev(ch["path"])

    def _cas_or_copy(self, ch, recovering):
        if recovering and self._current(ch) == self._target_rev(ch):
            return                                          # already applied before the crash
        ok = self.table.cas(ch) if ch["store"] == "table" else self.files.cas(ch, self.hook)
        if ok:
            return
        if ch["op"] == "delete":
            self.report.append(("delete-skipped", ch["path"], "changed since it was read; kept"))
            return
        copy = conflict_copy(ch)
        if (self.table.current_rev(copy["id"]) if ch["store"] == "table" else self.files.current_rev(copy["path"])):
            return                                          # the same conflict copy already exists
        (self.table.cas(copy) if ch["store"] == "table" else self.files.cas(copy))
        self.report.append(("conflict", ch["path"], f"kept the other version; ours is {copy['path']}"))

    def recover(self):
        fd = self._lock()
        try:
            return self._recover_locked()
        finally:
            os.close(fd)

    def _recover_locked(self):
        done = 0
        for tx, body in list(self.log.execute("SELECT tx, body FROM intents WHERE state = 'pending' ORDER BY tx")):
            changes = load_changes(body)
            self.table.con.execute("BEGIN IMMEDIATE")
            for ch in (c for c in changes if c["store"] == "table"):
                self._cas_or_copy(ch, recovering=True)
            self.table.con.execute("COMMIT")
            for ch in (c for c in changes if c["store"] == "files"):
                self._cas_or_copy(ch, recovering=True)
            self.log.execute("UPDATE intents SET state = 'done' WHERE tx = ?", (tx,))
            done += 1
        return done

    # -- operations built on commit
    def put(self, rec, header, body):
        return {"op": "put", "id": header["id"], "slug": rec["slug"], "path": rec["path"], "header": header,
                "body": body, "base": rec["rev"]}

    def relocate(self, type_name, to):
        """Move every record of a type to the other store, as ONE changeset with the contract switch."""
        if type_name in ALWAYS_FILES:
            raise Refused(f"{type_name} records are always files")
        recs, errors = self.index()
        if errors:
            raise Refused(f"fix these first: {errors[:3]}")
        frm = self.storage(type_name)
        if frm == to:
            raise Refused(f"{type_name} is already {to}")
        tpath = f"types/{type_name}.md"
        trec = next(c for c in recs.values() if c["path"] == tpath)
        th = dict(trec["header"])
        th.pop("storage", None)
        if to == "table":
            th["storage"] = "table"
        changes = [dict(self.put(trec, th, trec["body"]), store="files")]
        for rid, c in recs.items():
            if c["header"].get("type") != type_name:
                continue
            changes.append({"op": "delete", "id": rid, "slug": c["slug"], "path": c["path"], "header": None,
                            "body": None, "base": c["rev"], "store": frm})
            changes.append({"op": "put", "id": rid, "slug": c["slug"], "path": c["path"], "header": c["header"],
                            "body": c["body"], "base": None, "store": to})
        self.commit(changes)
        return len(changes) // 2


def dump_changes(changes):
    """The intent's durable form: every target in full, headers in the codec's exact row JSON."""
    return json.dumps([dict({k: v for k, v in c.items() if k != "header"},
                            header=None if c.get("header") is None else codec.to_json(c["header"]))
                       for c in changes])


def load_changes(text):
    return [dict(c, header=None if c["header"] is None else codec.from_json(c["header"])) for c in json.loads(text)]
