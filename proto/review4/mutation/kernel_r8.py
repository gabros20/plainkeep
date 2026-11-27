"""R14 VARIANT (proto/review4/mutation): v07/kernel_r2.py with exactly two changes: it imports custody8
(retention by default; Kernel.sweep never releases on this host) instead of v07 custody, and finds codec in v07/v06.
Everything below the next docstring line is v07/kernel_r2.py unchanged.
"""
"""R2 VARIANT (proto/review3/mutation): a copy of proto/review2/storage/kernel.py in which relocation
"trash" is custody (custody.Store). Changes, and only these:
  - the files->table publish takes each source into .plainkeep/engine/custody/reloc-<tx>/ with a sidecar
    (record id, base revision, expected sha), instead of a bare rename into .pk/trash/<tx>/;
  - _finish no longer removes the taken sources; custody releases them (Kernel.sweep);
  - rollback restores sources no-replace and never deletes what it cannot restore;
  - Kernel.sweep() imports late writes found in custody as rows of a `candidates` table, against the
    base revision they were taken at.
The lock-free read_view still looks at .pk/trash and is not used by the R2 tests.

ORIGINAL DOCSTRING
PKF kernel with D2 (relocation as an authority transition) and D11 (row placement in the precondition).

Derived from proto/kernel/kernel.py. What changed, and only that:

D11  records gets `seq` (an engine write counter) and `staged`. The external-edit trigger watches
     header, body, slug and path. A change counts as "external" when the engine did not bump `seq`.
     (The literal D11 text, `WHEN NEW.rev = OLD.rev`, makes the engine's own path-only write look
     external; see RESULTS.txt. The `trigger=` argument keeps the 0.5 and the literal-D11 variants.)
     A table row's path must equal the path computed from its type's contract (index reports
     `path-mismatch`). The row compare-and-swap checks revision AND path AND storage generation.
D2   Kernel.transition(type, to): stage -> verify -> publish, with a storage generation, bounded
     re-staging, all-or-nothing publish, and recovery rules. Authority (storage, generation) of a
     type lives in vault.sqlite (`authority`), so the flip is one SQLite commit; the contract file's
     `storage` key is a mirror written right after.
"""
import fcntl
import hashlib
import json
import os
import re
import shutil
import sqlite3
from pathlib import Path

import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'v07', 'v06'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import codec
import custody8 as custody

DB = "vault.sqlite"
ALWAYS_FILES = {"type", "vault", "map"}
BATCH = 64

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
  seq INTEGER NOT NULL DEFAULT 0,
  staged INTEGER NOT NULL DEFAULT 0,
  type TEXT GENERATED ALWAYS AS (json_extract(header, '$.type')) VIRTUAL,
  title TEXT GENERATED ALWAYS AS (json_extract(header, '$.title')) VIRTUAL,
  kind TEXT GENERATED ALWAYS AS (json_extract(header, '$.kind')) VIRTUAL,
  status TEXT GENERATED ALWAYS AS (json_extract(header, '$.status')) VIRTUAL);
CREATE UNIQUE INDEX IF NOT EXISTS records_slug ON records(slug COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS records_type ON records(type, kind);
CREATE TABLE IF NOT EXISTS authority(type TEXT PRIMARY KEY, storage TEXT NOT NULL, gen INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS transitions(
  tx INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT NOT NULL, frm TEXT NOT NULL, dst TEXT NOT NULL,
  state TEXT NOT NULL, gen_to INTEGER NOT NULL, manifest TEXT NOT NULL DEFAULT '{}', note TEXT);
"""
TRIGGERS = {
    # PKF 0.5 section 8, verbatim
    "spec05": "CREATE TRIGGER records_external AFTER UPDATE OF header, body ON records "
              "WHEN NEW.rev = OLD.rev BEGIN UPDATE records SET dirty = 1 WHERE id = NEW.id; END;",
    # D11 as written: also slug and path, still keyed on the revision not changing
    "literal-d11": "CREATE TRIGGER records_external AFTER UPDATE OF header, body, slug, path ON records "
                   "WHEN NEW.rev = OLD.rev BEGIN UPDATE records SET dirty = 1 WHERE id = NEW.id; END;",
    # proposed: the engine bumps seq on every write it makes; anything else that touches the
    # watched columns without bumping seq is external
    "seq": "CREATE TRIGGER records_external AFTER UPDATE OF header, body, slug, path ON records "
           "WHEN NEW.seq = OLD.seq BEGIN UPDATE records SET dirty = 1 WHERE id = NEW.id; END;",
}


class Refused(Exception):
    """The request breaks a rule or is based on a stale revision. Nothing was written."""


class Collision(Exception):
    """The destination cannot take a record (slug or path taken). The source stays authoritative."""


class Conflict(Exception):
    """A source changed under a publish. The publish is rolled back."""


def slug_of(path):
    return Path(path).name.removesuffix(".md").lower()


def conflict_copy(ch, path=None):
    h = codec.content_hash(ch["header"], ch["body"])
    slug = f"{ch['slug'][:60]}--conflict-{h[:8]}"
    header = dict(ch["header"], id="pk_" + hashlib.sha256(f"{ch['id']}\n{h}".encode()).hexdigest()[:20],
                  conflict_of=f"[[{ch['slug']}]]")
    path = path or str(Path(ch["path"]).with_name(slug + ".md"))
    return dict(ch, op="put", id=header["id"], slug=slug, path=path, header=header, base=None, base_path=None)


def fsync_dir(p):
    fd = os.open(p, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_atomic(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.pk-tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)


# ---------------------------------------------------------------- stores
class FileStore:
    def __init__(self, root):
        self.root = root

    def scan(self, base=None):
        base = base or self.root
        out, errors = {}, []
        for p in sorted(base.rglob("*.md")):
            rel = p.relative_to(base)
            if any(x.startswith(".") for x in rel.parts):
                continue
            try:
                h, b = codec.parse(p.read_bytes())
            except FileNotFoundError:
                continue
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
        p = self.root / ch["path"]
        if ch["op"] == "delete":
            if self.current_rev(ch["path"]) != ch["base"]:
                return False
            p.unlink()
            return True
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.pk-tmp")
        with open(tmp, "wb") as f:
            f.write(codec.canonical(ch["header"], ch["body"]).encode())
            f.flush()
            os.fsync(f.fileno())
        if hook:
            hook("before-rename", ch)
        if self.current_rev(ch["path"]) != ch["base"]:
            tmp.unlink()
            return False
        os.replace(tmp, p)
        fsync_dir(p.parent)
        return True


class TableStore:
    def __init__(self, root, trigger="seq"):
        self.con = sqlite3.connect(root / DB, isolation_level=None, timeout=30)
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.execute("PRAGMA synchronous=FULL")
        self.con.executescript(SCHEMA)
        self.con.execute("DROP TRIGGER IF EXISTS records_external")
        self.con.execute(TRIGGERS[trigger])
        self.con.execute("INSERT OR IGNORE INTO pkf_meta VALUES ('format','0.5'),('encoding','table/1')")

    def gen(self, type_name):
        r = self.con.execute("SELECT gen FROM authority WHERE type = ?", (type_name,)).fetchone()
        return r[0] if r else 0

    def authority(self, type_name):
        r = self.con.execute("SELECT storage FROM authority WHERE type = ?", (type_name,)).fetchone()
        return r[0] if r else None

    def rows(self, type_name=None, staged=0):
        q = "SELECT id, slug, path, header, body, rev, dirty FROM records WHERE staged = ?"
        args = [staged]
        if type_name:
            q += " AND type = ?"
            args.append(type_name)
        return self.con.execute(q, args).fetchall()

    def scan(self, type_name=None):
        out, errors = {}, []
        for rid, slug, path, h, b, rev, dirty in self.rows(type_name):
            header = codec.from_json(h)
            real = codec.revision(slug, header, b)
            if dirty or real != rev:
                errors.append(("external-edit", path, "changed outside the engine; re-indexed"))
            out.setdefault(rid, []).append({"store": "table", "path": path, "slug": slug, "header": header,
                                            "body": b, "rev": real, "dirty": dirty})
        return out, errors

    def current(self, rid):
        row = self.con.execute("SELECT slug, path, header, body FROM records WHERE id = ? AND staged = 0",
                               (rid,)).fetchone()
        if not row:
            return None, None
        return codec.revision(row[0], codec.from_json(row[2]), row[3]), row[1]

    def current_rev(self, rid):
        return self.current(rid)[0]

    def cas(self, ch):
        """Compare-and-swap on revision AND path AND storage generation (D11)."""
        rev, path = self.current(ch["id"])
        if rev != ch["base"]:
            return False
        if rev is not None and ch.get("base_path") is not None and path != ch["base_path"]:
            return False
        if ch.get("gen") is not None:
            t = (ch["header"] or {}).get("type") if ch["header"] else self.type_of(ch["id"])
            if self.gen(t) != ch["gen"]:
                return False
        if ch["op"] == "delete":
            self.con.execute("DELETE FROM records WHERE id = ? AND staged = 0", (ch["id"],))
            return True
        new = codec.revision(ch["slug"], ch["header"], ch["body"])
        if rev is not None and new == rev and ch["path"] == path:
            return True                                     # nothing changed, path included
        row = (ch["slug"], ch["path"], codec.to_json(ch["header"]), codec.canon_body(ch["body"]), new)
        if ch["base"] is None:
            self.con.execute("INSERT INTO records(id, slug, path, header, body, rev, dirty, seq) "
                             "VALUES (?,?,?,?,?,?,0,1)", (ch["id"],) + row)
        else:
            self.con.execute("UPDATE records SET slug=?, path=?, header=?, body=?, rev=?, dirty=0, seq=seq+1 "
                             "WHERE id=?", row + (ch["id"],))
        return True

    def type_of(self, rid):
        r = self.con.execute("SELECT type FROM records WHERE id = ?", (rid,)).fetchone()
        return r[0] if r else None


# ---------------------------------------------------------------- the kernel
class Kernel:
    def __init__(self, root, hook=None, trigger="seq", retention=600.0, open_check=True, clock=None):
        self.root = Path(root).resolve()
        kw = {"clock": clock} if clock else {}
        self.cust = custody.Store(self.root, retention=retention, open_check=open_check, **kw)
        (self.root / ".pk").mkdir(exist_ok=True)
        self.hook = hook
        self.report = []
        fd = self._lock()
        try:
            self.files, self.table = FileStore(self.root), TableStore(self.root, trigger)
            self.log = sqlite3.connect(self.root / ".pk" / "txlog.sqlite", isolation_level=None, timeout=30)
            self.log.execute("PRAGMA synchronous=FULL")
            self.log.execute("CREATE TABLE IF NOT EXISTS intents(tx INTEGER PRIMARY KEY, state TEXT, body TEXT)")
            self.table.con.execute("CREATE TABLE IF NOT EXISTS candidates(id TEXT, base_rev TEXT, path TEXT, "
                                   "header TEXT, body TEXT, raw BLOB, sha TEXT)")
        finally:
            os.close(fd)

    def close(self):
        for c in (self.table.con, self.log):
            try:
                c.close()
            except Exception:
                pass

    def _h(self, name):
        if self.hook:
            self.hook(name, None)

    # -- reading
    def type_header(self, type_name):
        p = self.root / "types" / f"{type_name}.md"
        return codec.parse(p.read_bytes())[0] if p.exists() else {}

    def storage(self, type_name):
        if type_name in ALWAYS_FILES:
            return "files"
        a = self.table.authority(type_name)
        if a:
            return a
        return self.type_header(type_name).get("storage") or "files"

    def generation(self, type_name):
        return self.table.gen(type_name)

    def computed_path(self, header, slug):
        """The path a record has as a file: <collection>/<path template>.md (PKF 9.3). None if the type
        has no collection (nothing to compute)."""
        th = self.type_header(header.get("type"))
        coll = th.get("collection")
        if not coll:
            return None

        def fill(m):
            name, _, fmt = m.group(1).partition(":")
            if name == "slug":
                return slug
            v = header.get(name)
            if v is None:
                raise Refused(f"path placeholder {{{name}}} has no value in {header.get('id')}")
            if fmt:
                d = str(v)
                return {"yyyy": d[0:4], "mm": d[5:7], "date": d[0:10]}[fmt]
            return str(v)
        return f"{coll}/{re.sub(r'{([^}]+)}', fill, th.get('path') or '{slug}')}.md"

    def index(self):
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
            tn = c["header"].get("type")
            c["gen"] = self.generation(tn)
            want = self.storage(tn)
            if c["store"] != want:
                errors.append(("wrong-store", c["path"], f"{tn} is stored as {want}"))
            if c["store"] == "table":
                cp = self.computed_path(c["header"], c["slug"])
                if cp is not None and cp != c["path"]:
                    errors.append(("path-mismatch", c["path"], f"the contract says {cp}"))
        return recs, errors

    # -- writing
    def _lock(self):
        fd = os.open(self.root / ".pk" / "writer.lock", os.O_CREAT | os.O_RDWR)
        fcntl.flock(fd, fcntl.LOCK_EX)
        return fd

    def commit(self, changes):
        """changes: [{op: put|delete, id, slug, path, header, body, base, base_path, gen, store?}]"""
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
                if ch["store"] == "table" and ch["op"] == "put":
                    cp = self.computed_path(ch["header"], ch["slug"])
                    if cp is not None and ch["path"] != cp:
                        raise Refused(f"{ch['path']} is not where the contract places {ch['slug']} ({cp})")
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
                elif ch["store"] == "table":
                    if ch.get("base_path") is None:
                        raise Refused("a row change must carry the path it was read at")
                    if cur["path"] != ch["base_path"]:
                        raise Refused(f"{ch['slug']} was moved since it was read")
                    if ch.get("gen") is not None and ch["gen"] != cur["gen"]:
                        raise Refused(f"{ch['slug']}: its type changed storage generation since it was read")
            tx = self.log.execute("INSERT INTO intents(state, body) VALUES ('pending', ?)",
                                  (dump_changes(changes),)).lastrowid
            self._h("after-intent")
            self._apply(tx, changes)
        finally:
            os.close(fd)

    def _apply(self, tx, changes):
        self.table.con.execute("BEGIN IMMEDIATE")
        for ch in (c for c in changes if c["store"] == "table"):
            self._cas_or_copy(ch, recovering=False)
        self.table.con.execute("COMMIT")
        self._h("after-table")
        for i, ch in enumerate(c for c in changes if c["store"] == "files"):
            self._cas_or_copy(ch, recovering=False)
            self._h(f"after-file-{i + 1}")
        self.log.execute("UPDATE intents SET state = 'done' WHERE tx = ?", (tx,))

    def _target_rev(self, ch):
        return None if ch["op"] == "delete" else codec.revision(ch["slug"], ch["header"], ch["body"])

    def _current(self, ch):
        return self.table.current_rev(ch["id"]) if ch["store"] == "table" else self.files.current_rev(ch["path"])

    def _cas_or_copy(self, ch, recovering):
        if recovering and self._current(ch) == self._target_rev(ch):
            if ch["store"] != "table" or ch["op"] == "delete" or self.table.current(ch["id"])[1] == ch["path"]:
                return                                      # already applied before the crash
        ok = self.table.cas(ch) if ch["store"] == "table" else self.files.cas(ch, self.hook)
        if ok:
            return
        if ch["op"] == "delete":
            self.report.append(("delete-skipped", ch["path"], "changed since it was read; kept"))
            return
        cp = self.computed_path(ch["header"], ch["slug"]) if ch["store"] == "table" else None
        copy = conflict_copy(ch)
        if ch["store"] == "table":
            copy["path"] = self.computed_path(copy["header"], copy["slug"]) or copy["path"]
        if (self.table.current_rev(copy["id"]) if ch["store"] == "table" else self.files.current_rev(copy["path"])):
            return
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
        done += self._recover_transitions()
        return done

    def put(self, rec, header, body):
        return {"op": "put", "id": header["id"], "slug": rec["slug"], "path": rec["path"], "header": header,
                "body": body, "base": rec["rev"], "base_path": rec["path"], "gen": rec.get("gen")}

    def move_row(self, rec, new_path):
        """An explicit placement change: same content, new path. The path must be the computed one."""
        return dict(self.put(rec, rec["header"], rec["body"]), path=new_path)

    # ================================================================= D2: the authority transition
    def _tdir(self, kind, tx):
        if kind == "trash":
            return Path(self.cust.custody) / f"reloc-{tx}"
        return self.root / ".pk" / kind / str(tx)

    def sweep(self):
        """R2: release custody that is safe to release; import late writes as candidate rows."""
        def imp(op, key, m, held):
            raw = Path(held).read_bytes()
            try:
                h, b = codec.parse(raw)
                hj = codec.to_json(h)
            except Exception:
                hj, b = None, None
            self.table.con.execute("INSERT INTO candidates VALUES (?,?,?,?,?,?,?)",
                                   (m.get("record"), m.get("base_rev"), m.get("orig"), hj, b, raw, m["cand_sha"]))
            self.report.append(("late-write", m.get("orig"), f"imported as a candidate against {m.get('base_rev')}"))
        return self.cust.sweep(on_candidate=imp)

    def _set_state(self, tx, state, note=None, manifest=None):
        if manifest is not None:
            self.table.con.execute("UPDATE transitions SET state=?, note=?, manifest=? WHERE tx=?",
                                   (state, note, json.dumps(manifest), tx))
        else:
            self.table.con.execute("UPDATE transitions SET state=?, note=? WHERE tx=?", (state, note, tx))

    def _src_scan(self, t, frm):
        out = {}
        if frm == "files":
            f, _ = self.files.scan()
            for rid, copies in f.items():
                for c in copies:
                    if c["header"].get("type") == t:
                        if rid in out:
                            raise Refused(f"{rid} exists twice")
                        out[rid] = c
        else:
            for rid, copies in self.table.scan(t)[0].items():
                out[rid] = copies[0]
        return out

    @staticmethod
    def _entry(c):
        return {"path": c["path"], "rev": c["rev"]}

    def _diff(self, manifest, src):
        return [i for i in sorted(set(manifest) | set(src))
                if manifest.get(i) != (self._entry(src[i]) if i in src else None)]

    def transition(self, type_name, to, max_restage=3):
        """Move every record of a type to the other encoding. Returns {state, gen, attempts, note}.
        state: 'done' (authority flipped) or 'aborted' (the source is still authoritative)."""
        if type_name in ALWAYS_FILES:
            raise Refused(f"{type_name} records are always files")
        fd = self._lock()
        try:
            self._recover_locked()
            _, errors = self.index()
            if errors:
                raise Refused(f"fix these first: {errors[:3]}")
            frm = self.storage(type_name)
            if frm == to:
                raise Refused(f"{type_name} is already {to}")
            gen = self.generation(type_name)
            tx = self.table.con.execute("INSERT INTO transitions(type, frm, dst, state, gen_to) "
                                        "VALUES (?,?,?,?,?)", (type_name, frm, to, "staging", gen + 1)).lastrowid
            self._h("begun")
            manifest, attempts = {}, 0
            try:
                while True:
                    src = self._src_scan(type_name, frm)
                    if frm == "table":                      # D11: a row off its computed path is not moved blindly
                        bad = [(c["path"], cp) for c in src.values()
                               if (cp := self.computed_path(c["header"], c["slug"])) not in (None, c["path"])]
                        if bad:
                            return self._abort(tx, f"path-mismatch: {bad[0][0]} should be {bad[0][1]}")
                    diff = self._diff(manifest, src)
                    if diff:
                        if attempts > max_restage:
                            return self._abort(tx, f"sources kept changing after {max_restage} re-stages")
                        self._restage(tx, type_name, frm, to, manifest, src, diff, first=(not manifest))
                        self._set_state(tx, "staged", manifest=manifest)
                        self._h("staged" if attempts == 0 else "restaged")
                        attempts += 1
                        continue
                    self._h("verified")
                    if self._publish(tx, type_name, frm, to, manifest):
                        self._finish(tx)
                        return {"state": "done", "gen": gen + 1, "attempts": attempts, "note": None}
                    attempts += 1
                    if attempts > max_restage + 1:
                        return self._abort(tx, "publish kept failing")
            except Collision as e:
                return self._abort(tx, f"collision: {e}")
        finally:
            os.close(fd)

    relocate = transition

    def _abort(self, tx, note):
        t, frm = self.table.con.execute("SELECT type, frm FROM transitions WHERE tx=?", (tx,)).fetchone()
        if self.table.con.execute("SELECT state FROM transitions WHERE tx=?", (tx,)).fetchone()[0] == "flipped":
            raise AssertionError("cannot abort a flipped transition")
        self._rollback_trash(tx)
        self.table.con.execute("DELETE FROM records WHERE staged = ?", (tx,))
        shutil.rmtree(self._tdir("stage", tx), ignore_errors=True)
        self._set_state(tx, "aborted", note)
        self._h("aborted")
        return {"state": "aborted", "gen": self.generation(t), "attempts": None, "note": note}

    # -- stage
    def _restage(self, tx, t, frm, to, manifest, src, ids, first):
        if to == "table":
            for n in range(0, len(ids), BATCH):
                self.table.con.execute("BEGIN IMMEDIATE")
                for rid in ids[n:n + BATCH]:
                    self.table.con.execute("DELETE FROM records WHERE id = ? AND staged = ?", (rid, tx))
                    c = src.get(rid)
                    if c is None:
                        manifest.pop(rid, None)
                        continue
                    try:
                        self.table.con.execute(
                            "INSERT INTO records(id, slug, path, header, body, rev, dirty, seq, staged) "
                            "VALUES (?,?,?,?,?,?,0,1,?)",
                            (rid, c["slug"], c["path"], codec.to_json(c["header"]), codec.canon_body(c["body"]),
                             c["rev"], tx))
                    except sqlite3.IntegrityError as e:
                        self.table.con.execute("ROLLBACK")
                        raise Collision(f"{c['slug']}: {e}")
                    manifest[rid] = self._entry(c)
                self.table.con.execute("COMMIT")
                if n == 0:
                    self._h("stage-1")
        else:
            sd = self._tdir("stage", tx)
            for k, rid in enumerate(ids):
                if rid in manifest:
                    (sd / manifest[rid]["path"]).unlink(missing_ok=True)
                c = src.get(rid)
                if c is None:
                    manifest.pop(rid, None)
                    continue
                write_atomic(sd / c["path"], codec.canonical(c["header"], c["body"]).encode())
                manifest[rid] = self._entry(c)
                if k == 0:
                    self._h("stage-1")
            if sd.exists():
                fsync_dir(sd)
            self._check_collisions(manifest)

    def _check_collisions(self, manifest):
        """table -> files: every destination path and slug must be free in the vault."""
        f, _ = self.files.scan()
        taken_slug = {c["slug"]: rid for rid, cs in f.items() for c in cs}
        taken_path = {c["path"] for cs in f.values() for c in cs}
        for rid, m in manifest.items():
            slug = slug_of(m["path"])
            if m["path"] in taken_path or (self.root / m["path"]).exists() or taken_slug.get(slug) not in (None,):
                raise Collision(f"{m['path']} is already a file in the vault")

    # -- publish
    def _publish(self, tx, t, frm, to, manifest):
        self._set_state(tx, "publishing")
        self._h("publish-start")
        try:
            return self._publish_f2t(tx, t, manifest) if to == "table" else self._publish_t2f(tx, t, manifest)
        except Conflict:
            self._rollback_trash(tx)
            self._set_state(tx, "staged")
            self._h("rolled-back")
            return False

    def _flip(self, tx, t, to, gen_to, n):
        """The one commit. Staged rows go live (files -> table) or the rows are deleted (table -> files),
        authority and generation change, and the transition records that it flipped."""
        c = self.table.con
        if to == "table":
            got = c.execute("UPDATE records SET staged = 0, seq = seq + 1 WHERE staged = ?", (tx,)).rowcount
            if got != n:
                raise Conflict(f"expected {n} staged rows, found {got}")
        else:
            c.execute("DELETE FROM records WHERE type = ? AND staged = 0", (t,))
        c.execute("INSERT OR REPLACE INTO authority VALUES (?,?,?)", (t, to, gen_to))
        c.execute("UPDATE transitions SET state = 'flipped' WHERE tx = ?", (tx,))

    def _publish_f2t(self, tx, t, manifest):
        trash = self._tdir("trash", tx)
        for i, (rid, m) in enumerate(sorted(manifest.items())):
            dst = trash / m["path"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            op, key = f"reloc-{tx}", m["path"]
            self.cust._meta(op, key, orig=m["path"], expected=None, state="taking", record=rid, base_rev=m["rev"])
            try:
                os.rename(self.root / m["path"], dst)       # take the source into custody: the compare step
            except FileNotFoundError:
                self.cust._drop(op, key)
                raise Conflict(f"{m['path']} vanished")
            data = dst.read_bytes()
            h, b = codec.parse(data)
            if codec.revision(slug_of(m["path"]), h, b) != m["rev"]:
                raise Conflict(f"{m['path']} changed")
            mm = self.cust.load_meta(op, key)
            mm["expected"] = custody.sha_bytes(data)
            custody.write_json(self.cust.metap(op, key), mm)
            self.cust._settle(op, key)                  # a write that landed after the read is a candidate
            if i == 0:
                self._h("moved-1")
        self._h("moved-all")
        if self._src_scan(t, "files"):
            raise Conflict("a record of this type appeared, or came back, in the source encoding")
        self._h("pre-flip")
        gen_to = self.table.con.execute("SELECT gen_to FROM transitions WHERE tx=?", (tx,)).fetchone()[0]
        self.table.con.execute("BEGIN IMMEDIATE")
        try:
            self._flip(tx, t, "table", gen_to, len(manifest))
            self._h("in-tx")
            self.table.con.execute("COMMIT")
        except Conflict:
            self.table.con.execute("ROLLBACK")
            raise
        self._h("flipped")
        return True

    def _rows_match(self, t, manifest):
        have = {}
        for rid, cs in self.table.scan(t)[0].items():
            have[rid] = self._entry(cs[0])
        return have == manifest

    def _publish_t2f(self, tx, t, manifest):
        self._check_collisions(manifest)                    # raises Collision: abort
        self._h("pre-commit")
        gen_to = self.table.con.execute("SELECT gen_to FROM transitions WHERE tx=?", (tx,)).fetchone()[0]
        self.table.con.execute("BEGIN IMMEDIATE")           # row compare-and-swap and delete, atomically
        try:
            if not self._rows_match(t, manifest):
                raise Conflict("rows changed")
            for rid, m in manifest.items():
                if (self.root / m["path"]).exists():
                    raise Conflict(f"{m['path']} appeared")
            self._flip(tx, t, "files", gen_to, len(manifest))
            self._h("in-tx")
            self.table.con.execute("COMMIT")
        except Conflict:
            self.table.con.execute("ROLLBACK")
            raise
        self._h("flipped")
        return True

    def _rollback_trash(self, tx):
        """Give back whatever a publish took out of the vault. A newer file at the path wins; the taken
        copy is dropped when it equals the staged content, and kept as a conflict copy when it does not."""
        trash = self._tdir("trash", tx)
        if not trash.exists():
            return
        manifest = json.loads(self.table.con.execute("SELECT manifest FROM transitions WHERE tx=?",
                                                     (tx,)).fetchone()[0])
        revs = {m["path"]: m["rev"] for m in manifest.values()}
        op = f"reloc-{tx}"
        for o, key in list(self.cust.items()):
            if o != op:
                continue
            p = Path(self.cust.held(op, key))
            if not p.exists():
                self.cust._drop(op, key)
                continue
            rel = key
            if self.cust.place(str(p), rel) == "placed":   # no-replace restore
                self.cust._drop(op, key)
                continue
            h, b = codec.parse(p.read_bytes())
            if codec.revision(slug_of(rel), h, b) == revs.get(rel):
                continue                                    # same as staged; stays in custody until released
            self._place_sibling(rel, h, b)                  # and the taken copy also stays in custody

    def _place_sibling(self, rel, h, b):
        slug = slug_of(rel)
        ch = conflict_copy({"id": h.get("id"), "slug": slug, "path": rel, "header": h, "body": b})
        write_atomic(self.root / ch["path"], codec.canonical(ch["header"], ch["body"]).encode())
        self.report.append(("conflict", rel, f"kept as {ch['path']}"))

    def _place_renamed(self, rel, h, b):
        slug = slug_of(rel)
        new = f"{slug[:60]}--moved-{codec.content_hash(h, b)[:8]}"
        dst = str(Path(rel).with_name(new + ".md"))
        write_atomic(self.root / dst, codec.canonical(h, b).encode())
        self.report.append(("renamed", rel, f"another record took the path; this one is now {dst}"))

    # -- finish after the flip (idempotent; also what recovery does for a flipped transition)
    def _finish(self, tx):
        t, frm, to, = self.table.con.execute("SELECT type, frm, dst FROM transitions WHERE tx=?", (tx,)).fetchone()
        manifest = json.loads(self.table.con.execute("SELECT manifest FROM transitions WHERE tx=?",
                                                     (tx,)).fetchone()[0])
        if to == "files":
            sd = self._tdir("stage", tx)
            for k, (rid, m) in enumerate(sorted(manifest.items())):
                s, d = sd / m["path"], self.root / m["path"]
                if not s.exists():
                    continue                                # placed before a crash
                d.parent.mkdir(parents=True, exist_ok=True)
                try:
                    os.link(s, d)                           # no-clobber
                except FileExistsError:
                    h, b = codec.parse(s.read_bytes())
                    dh, _ = codec.parse(d.read_bytes())
                    if dh.get("id") != rid:                 # another record took this path in the window:
                        self._place_renamed(m["path"], h, b)  # the moved record keeps its id, takes a new name
                os.unlink(s)
                if k == 0:
                    self._h("placed-1")
            self._h("placed-all")
        self._mirror(t, to)
        self._h("mirrored")
        # R2: the taken sources stay in custody; Kernel.sweep releases them
        shutil.rmtree(self._tdir("stage", tx), ignore_errors=True)
        self._set_state(tx, "done")
        self._h("done")

    def _mirror(self, t, to):
        p = self.root / "types" / f"{t}.md"
        h, b = codec.parse(p.read_bytes())
        if (h.get("storage") or "files") == to:
            return
        h = dict(h)
        h.pop("storage", None)
        if to == "table":
            h["storage"] = "table"
        write_atomic(p, codec.canonical(h, b).encode())

    # -- recovery
    def _recover_transitions(self):
        n = 0
        rows = self.table.con.execute("SELECT tx, type, frm, dst, state, gen_to, manifest FROM transitions "
                                      "WHERE state NOT IN ('done','aborted') ORDER BY tx").fetchall()
        for tx, t, frm, to, state, gen_to, manifest in rows:
            manifest = json.loads(manifest)
            self._h("rec-begin")
            if state in ("staging", "staged"):
                self._abort(tx, "crash before publish: staged records discarded")
            elif state == "publishing":
                self._recover_publishing(tx, t, frm, to, gen_to, manifest)
            elif state == "flipped":
                self._finish(tx)
            n += 1
        return n

    def _recover_publishing(self, tx, t, frm, to, gen_to, manifest):
        """The publish started. Finish it only if every source still matches; otherwise roll back."""
        ok = False
        if frm == "files":
            trash = self._tdir("trash", tx)
            ok = True
            where = {}
            for rid, m in manifest.items():
                p, tp = self.root / m["path"], trash / m["path"]
                for loc, q in (("src", p), ("trash", tp)):
                    if q.exists():
                        h, b = codec.parse(q.read_bytes())
                        if codec.revision(slug_of(m["path"]), h, b) == m["rev"]:
                            where[rid] = loc
                        else:
                            ok = False
                        break
                else:
                    ok = False
            if ok and set(self._src_scan(t, "files")) - {r for r, w in where.items() if w == "src"}:
                ok = False
            if ok:
                for rid, m in manifest.items():
                    if where[rid] == "src":
                        exp = custody.sha(self.root / m["path"])
                        self.cust.take(f"reloc-{tx}", m["path"], m["path"], exp, record=rid, base_rev=m["rev"])
                self._h("rec-forward")
                if self._src_scan(t, "files"):
                    ok = False
            if ok:
                self.table.con.execute("BEGIN IMMEDIATE")
                try:
                    self._flip(tx, t, "table", gen_to, len(manifest))
                    self.table.con.execute("COMMIT")
                except Conflict:
                    self.table.con.execute("ROLLBACK")
                    ok = False
        else:
            try:
                self._check_collisions(manifest)
                ok = self._rows_match(t, manifest) and all((self._tdir("stage", tx) / m["path"]).exists()
                                                           for m in manifest.values())
            except Collision:
                ok = False
            if ok:
                self.table.con.execute("BEGIN IMMEDIATE")
                try:
                    self._flip(tx, t, "files", gen_to, len(manifest))
                    self.table.con.execute("COMMIT")
                except Conflict:
                    self.table.con.execute("ROLLBACK")
                    ok = False
        if ok:
            self._finish(tx)
        else:
            self._abort(tx, "crash during publish and a source changed: rolled back")

    # -- reconcile: a stray copy of a record whose authoritative copy is in the other encoding
    def reconcile(self):
        """A file (or row) with the id of a record that lives in the authoritative encoding is an edit that
        arrived after a flip. Equal content: drop it. Different content: keep it as a conflict copy."""
        n = 0
        recs, _ = self.index()
        f, _ = self.files.scan()
        t, _ = self.table.scan()
        for rid, copies in list(f.items()) + list(t.items()):
            for c in copies:
                want = self.storage(c["header"].get("type"))
                if c["store"] == want:
                    continue
                auth = next((x for x in (f if want == "files" else t).get(rid, [])), None)
                if auth is None:
                    continue                                 # a new record in the wrong encoding: reported, not moved
                if c["store"] == "files":
                    (self.root / c["path"]).unlink()
                else:
                    self.table.con.execute("DELETE FROM records WHERE id = ? AND staged = 0 AND slug = ?",
                                           (rid, c["slug"]))
                if codec.content_hash(c["header"], c["body"]) != codec.content_hash(auth["header"], auth["body"]):
                    cp = conflict_copy(dict(c, id=rid, op="put", base=None))
                    if want == "table":
                        cp["path"] = self.computed_path(cp["header"], cp["slug"]) or cp["path"]
                        self.table.cas(dict(cp, store="table"))
                    else:
                        write_atomic(self.root / cp["path"], codec.canonical(cp["header"], cp["body"]).encode())
                    self.report.append(("stray-kept", c["path"], f"kept as {cp['path']}"))
                n += 1
        return n


# ---------------------------------------------------------------- a lock-free reader
def read_view(root, retries=5):
    """A snapshot that shows exactly one generation per type, without taking the writer lock.
    {gens: {type: gen}, recs: {id: (store, content_hash, path, header_type)}, strays: [...], dups: [...]}.
    Seqlock: authority and transition state are read before and after; a change means retry."""
    root = Path(root)
    con = sqlite3.connect(f"file:{root / DB}?mode=ro", uri=True, timeout=30)
    try:
        def meta():
            return (con.execute("SELECT type, storage, gen FROM authority ORDER BY type").fetchall(),
                    con.execute("SELECT tx, state FROM transitions WHERE state NOT IN ('done','aborted')").fetchall())
        fs = FileStore(root)
        for _ in range(retries):
            m1 = meta()
            auth = {t: (s, g) for t, s, g in m1[0]}
            pend = {tx: st for tx, st in m1[1]}
            tr = {tx: (t, frm, to) for tx, t, frm, to in con.execute("SELECT tx, type, frm, dst FROM transitions")}
            f, _ = fs.scan()
            if any(tr[tx][1] == "files" and st == "publishing" for tx, st in pend.items()):
                for tx, st in pend.items():             # the sources are in trash until the flip commits
                    if tr[tx][1] == "files" and st == "publishing" and (root / ".pk/trash" / str(tx)).exists():
                        for rid, cs in fs.scan(root / ".pk/trash" / str(tx))[0].items():
                            if not any(c["path"] == x["path"] for c in f.get(rid, []) for x in cs):
                                f.setdefault(rid, []).extend(cs)
            for tx, st in pend.items():                 # flipped table -> files: staged files are readable
                if tr[tx][2] == "files" and st == "flipped" and (root / ".pk/stage" / str(tx)).exists():
                    for rid, cs in fs.scan(root / ".pk/stage" / str(tx))[0].items():
                        if rid not in f:
                            f.setdefault(rid, []).extend(cs)
            rows = {}
            for rid, slug, path, h, b in con.execute("SELECT id, slug, path, header, body FROM records WHERE staged = 0"):
                rows.setdefault(rid, []).append({"store": "table", "path": path, "slug": slug,
                                                 "header": codec.from_json(h), "body": b})
            contract = {}
            for cs in f.values():
                for c in cs:
                    if c["header"].get("type") == "type":
                        contract[c["header"].get("name")] = c["header"].get("storage") or "files"

            def storage(t):
                if t in ALWAYS_FILES:
                    return "files"
                return auth[t][0] if t in auth else contract.get(t, "files")
            if meta() != m1:
                continue
            recs, strays, dups = {}, [], []
            for rid, cs in list(f.items()) + list(rows.items()):
                for c in cs:
                    t = c["header"].get("type")
                    if c["store"] != storage(t):
                        strays.append((rid, c["store"], c["path"]))
                        continue
                    if rid in recs:
                        dups.append(rid)
                    recs[rid] = (c["store"], codec.content_hash(c["header"], c["body"]), c["path"], t)
            return {"gens": {t: g for t, (s, g) in auth.items()}, "recs": recs, "strays": strays, "dups": dups}
        raise RuntimeError("reader could not get a stable view")
    finally:
        con.close()


def dump_changes(changes):
    return json.dumps([dict({k: v for k, v in c.items() if k != "header"},
                            header=None if c.get("header") is None else codec.to_json(c["header"]))
                       for c in changes])


def load_changes(text):
    return [dict(c, header=None if c["header"] is None else codec.from_json(c["header"])) for c in json.loads(text)]
