"""R5 table store, R6/R10 name registry, R12 write tokens, pk_inbox.

- records: identity enforced by CHECK (amended form, see AMENDMENTS in RESULTS.txt) and an
  immutable-id trigger; name keyed by (scope_key, name_key), computed by the engine.
- Only the engine writes: every engine-owned table has BEFORE INSERT/UPDATE/DELETE triggers that
  call write_through_pk_inbox(), a function only the engine connection registers. Any other
  connection fails to PREPARE a write ("no such function: write_through_pk_inbox"); reads work.
- pk_inbox: other tools INSERT pending requests; the engine drains, validates, applies and writes
  state + result back in the same transaction.
- pk_names: one registry for every name in the vault, both encodings, aliases and assets, keyed
  (scope_key, name_key), plus a partial unique index on the folded full path (stem_key).
- Write tokens (R12): opaque, carry (id, rev, storage, path, epoch); every engine write checks all.
"""
import base64
import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, field

import codec
import names as N

GUARD = "write_through_pk_inbox"


@dataclass
class TypeDef:
    name: str
    collection: str
    path: str = "{slug}"
    storage: str = "table"
    names: str = "vault"            # 'vault' | 'folder'
    members: tuple = ()
    suffixes: tuple = ()
    fixed_kind: bool = False

    @property
    def package(self):
        return self.path.endswith("/MAIN")


class PKError(Exception):
    def __init__(self, code, **detail):
        super().__init__(code)
        self.code = code
        self.detail = detail

    def as_dict(self):
        return {"error": self.code, **self.detail}


class SchemaTampered(Exception):
    pass


GUARDED = ("records", "pk_names", "pk_folders", "pk_external", "pkf_meta")


def ddl(guards=True, generated=True, check=True):
    gen = """,
  type   TEXT GENERATED ALWAYS AS (json_extract(header,'$.type'))   VIRTUAL,
  title  TEXT GENERATED ALWAYS AS (json_extract(header,'$.title'))  VIRTUAL,
  kind   TEXT GENERATED ALWAYS AS (json_extract(header,'$.kind'))   VIRTUAL,
  status TEXT GENERATED ALWAYS AS (json_extract(header,'$.status')) VIRTUAL""" if generated else ""
    chk = """,
  CHECK (json_type(header,'$.id') IS 'text' AND json_extract(header,'$.id') IS id)""" if check else ""
    s = f"""
CREATE TABLE pkf_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE records(
  id        TEXT PRIMARY KEY NOT NULL,
  slug      TEXT NOT NULL,
  path      TEXT NOT NULL,
  scope_key TEXT NOT NULL,
  name_key  TEXT NOT NULL,
  header    TEXT NOT NULL CHECK (json_valid(header)),
  body      TEXT NOT NULL,
  rev       TEXT NOT NULL,
  epoch     INTEGER NOT NULL{gen}{chk});
CREATE UNIQUE INDEX records_name ON records(scope_key, name_key);
{"CREATE INDEX records_type ON records(type);" if generated else ""}
CREATE TABLE pk_names(
  scope_key TEXT NOT NULL, name_key TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('record','alias','asset')),
  target TEXT NOT NULL, raw TEXT NOT NULL, path TEXT NOT NULL,
  stem_key TEXT NOT NULL, leaf_key TEXT NOT NULL, file INTEGER NOT NULL,
  PRIMARY KEY (scope_key, name_key)) WITHOUT ROWID;
CREATE INDEX pk_names_name ON pk_names(name_key);
CREATE INDEX pk_names_leaf ON pk_names(leaf_key);
CREATE INDEX pk_names_target ON pk_names(target);
CREATE UNIQUE INDEX pk_names_path ON pk_names(stem_key) WHERE kind <> 'alias';
CREATE TABLE pk_folders(key TEXT PRIMARY KEY, raw TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE pk_external(system_id TEXT PRIMARY KEY, id TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0) WITHOUT ROWID;
CREATE TABLE pk_inbox(
  seq       INTEGER PRIMARY KEY AUTOINCREMENT,
  principal TEXT NOT NULL,
  op        TEXT NOT NULL CHECK (op IN ('create','put','delete')),
  idem_key  TEXT,
  token     TEXT,
  payload   TEXT CHECK (payload IS NULL OR json_valid(payload)),
  state     TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','applied','rejected')),
  result    TEXT,
  UNIQUE (principal, op, idem_key));
CREATE TRIGGER pk_inbox_submit BEFORE INSERT ON pk_inbox
  WHEN NEW.state <> 'pending' OR NEW.result IS NOT NULL
  BEGIN SELECT RAISE(ABORT, 'pk_inbox: submit pending rows without a result'); END;
CREATE TRIGGER pk_inbox_guard_u BEFORE UPDATE ON pk_inbox BEGIN SELECT {GUARD}(); END;
CREATE TRIGGER pk_inbox_guard_d BEFORE DELETE ON pk_inbox BEGIN SELECT {GUARD}(); END;
CREATE TRIGGER records_id_immutable BEFORE UPDATE OF id ON records WHEN NEW.id IS NOT OLD.id
  BEGIN SELECT RAISE(ABORT, 'records.id is immutable'); END;
"""
    if guards:
        for t in GUARDED:
            for ev, tag in (("INSERT", "i"), ("UPDATE", "u"), ("DELETE", "d")):
                s += f"CREATE TRIGGER {t}_guard_{tag} BEFORE {ev} ON {t} BEGIN SELECT {GUARD}(); END;\n"
    return s


# ------------------------------------------------------------------ ids and tokens
def canon_system_id(s):
    system, sep, ext = s.partition(":")
    if not sep or not system or not ext:
        raise PKError("bad-external-id", value=s)
    return system.lower() + ":" + ext


def deterministic_id(vault_id, external_ids):
    """R5: id from the vault id and the claiming system:id. Claiming pair = the smallest canonical
    pair, so list order on the two devices does not matter (amendment)."""
    claim = min(canon_system_id(x) for x in external_ids)
    h = hashlib.sha256(b"pkf-external-id/1\0" + vault_id.encode() + b"\0" + claim.encode()).digest()
    return "pk_" + base64.b32encode(h).decode().lower()[:20]


def make_token(id_, rev, storage, path, epoch):
    raw = json.dumps([id_, rev, storage, path, epoch], ensure_ascii=False, separators=(",", ":"))
    return "pkw1." + base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def parse_token(tok):
    if not isinstance(tok, str) or not tok.startswith("pkw1."):
        raise PKError("bad-token")
    b = tok[5:]
    try:
        v = json.loads(base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)))
        id_, rev, storage, path, epoch = v
    except Exception:
        raise PKError("bad-token")
    return {"id": id_, "rev": rev, "storage": storage, "path": path, "epoch": epoch}


def _no_dupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise PKError("duplicate-key", key=k)
        d[k] = v
    return d


def norm_header(h):
    """Round-trip through the codec so numbers are exact decimals and key order is canonical."""
    return codec.from_json(json.dumps(h, ensure_ascii=False))


def link_target(link):
    t = link.strip()
    if t.startswith("![["):
        t = t[1:]
    if t.startswith("[[") and t.endswith("]]"):
        t = t[2:-2]
    for sep in ("|", "#"):
        t = t.split(sep, 1)[0]
    t = t.strip()
    if t.lower().endswith(".md"):
        t = t[:-3]
    return t


def path_key(p):
    return "/".join(N.name_key(c) for c in p.split("/"))


def dirname(p):
    return p.rsplit("/", 1)[0] if "/" in p else ""


# ------------------------------------------------------------------ the engine
class Engine:
    def __init__(self, db, vault_id, types, adopted=(), create=False, member_scope="package",
                 guards=True, busy_ms=5000):
        self.vault_id = vault_id
        self.types = {t.name: t for t in types}
        self.adopted = tuple(a.rstrip("/") for a in adopted)
        self.member_scope = member_scope        # 'package' (amended R10) | 'type' (R10 as written)
        self.con = sqlite3.connect(db, isolation_level=None, timeout=busy_ms / 1000, check_same_thread=False)
        self.con.execute(f"PRAGMA busy_timeout={busy_ms}")
        self.con.create_function(GUARD, 0, lambda: 1)
        if self.con.execute("PRAGMA trusted_schema").fetchone()[0] != 1:
            # an app-defined function without SQLITE_INNOCUOUS may not run inside a trigger when
            # trusted_schema is off; Python cannot set SQLITE_INNOCUOUS, so the engine turns it on
            self.con.execute("PRAGMA trusted_schema=ON")
        if create:
            self.con.execute("PRAGMA journal_mode=WAL")
            self.con.executescript(ddl(guards=guards))
            with self.tx():
                self.con.execute("INSERT INTO pkf_meta VALUES('format','0.7'),('epoch','1'),('vault_id',?)",
                                 (vault_id,))
        self._expected = self._fingerprint() if create else None
        self._schema_version = self.con.execute("PRAGMA schema_version").fetchone()[0]

    # ---- schema tamper detection
    def _fingerprint(self):
        rows = self.con.execute("SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL "
                                "ORDER BY type, name").fetchall()
        return hashlib.sha256(json.dumps(rows).encode()).hexdigest()

    def expect_fingerprint(self, fp):
        self._expected = fp

    def check_schema(self):
        v = self.con.execute("PRAGMA schema_version").fetchone()[0]
        if v != self._schema_version or self._expected is None:
            fp = self._fingerprint()
            if self._expected is not None and fp != self._expected:
                raise SchemaTampered("schema changed outside the engine")
            self._schema_version = v

    @contextmanager
    def tx(self):
        self.con.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.con.execute("COMMIT")
        except BaseException:
            self.con.execute("ROLLBACK")
            raise

    def epoch(self):
        return int(self.con.execute("SELECT value FROM pkf_meta WHERE key='epoch'").fetchone()[0])

    def bump_epoch(self):
        """A transition (R3) activates: every token minted under the old epoch is stale."""
        with self.tx():
            self.con.execute("UPDATE pkf_meta SET value = CAST(value AS INTEGER) + 1 WHERE key='epoch'")

    # ---- placement and names
    def _adopted_root(self, path):
        for a in self.adopted:
            if path == a or path.startswith(a + "/"):
                return a
        return None

    def placement(self, t, header, slug, package_id=None):
        """-> (path, scope_key, name). Raises PKError on any slug or component failure."""
        e = N.validate_slug(slug, t.suffixes)
        if e:
            raise PKError("bad-slug", slug=slug, errors=e)
        if package_id:
            pkg = self.con.execute("SELECT path, target FROM pk_names WHERE target=? AND kind='record'",
                                   (package_id,)).fetchone()
            if not pkg:
                raise PKError("no-such-package", package=package_id)
            ptype = self._type_of(package_id)
            if ptype and t.name not in ptype.members:
                raise PKError("not-a-member-type", type=t.name, package_type=ptype.name)
        try:
            rel = N.expand(t.path, header, slug, t.fixed_kind)
        except N.TemplateError as x:
            raise PKError("bad-path-template", detail=str(x))
        if package_id:
            pfolder = dirname(pkg[0])
            path = f"{pfolder}/{t.collection}/{rel}.md"
            if self.member_scope == "package":
                scope = N.scope_key_of_folder(pfolder)
            else:
                scope = "" if t.names == "vault" else N.scope_key_of_folder(dirname(path))
        else:
            path = f"{t.collection}/{rel}.md"
            scope = "" if (t.names == "vault" or t.package) else N.scope_key_of_folder(dirname(path))
        errs, _warns = N.validate_path(path)
        if errs:
            raise PKError("bad-path", path=path, errors=errs)
        name = slug
        return path, scope, name

    def _type_of(self, rid):
        r = self.con.execute("SELECT header FROM records WHERE id=?", (rid,)).fetchone()
        if r:
            return self.types.get(json.loads(r[0]).get("type"))
        return self._file_types.get(rid) if hasattr(self, "_file_types") else None

    def _folders(self, path):
        parts = path.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            raw = "/".join(parts[:i])
            key = N.scope_key_of_folder(raw)
            got = self.con.execute("SELECT raw FROM pk_folders WHERE key=?", (key,)).fetchone()
            if got and got[0] != raw:
                raise PKError("folder-case-collision", folder=raw, existing=got[0])
            if not got:
                self.con.execute("INSERT INTO pk_folders VALUES(?,?)", (key, raw))

    def _claim_name(self, scope, name, kind, target, path, file):
        stem = path[:-3] if path.endswith(".md") else path
        sk = path_key(stem)
        nk = N.name_key(name)
        got = self.con.execute("SELECT kind, target, path FROM pk_names WHERE scope_key=? AND name_key=?",
                               (scope, nk)).fetchone()
        if got and got[1] != target:
            code = "name-reserved-by-alias" if got[0] == "alias" else "name-taken"
            raise PKError(code, name=name, scope=scope, holder=got[1], holder_path=got[2])
        if kind != "alias":
            p = self.con.execute("SELECT target, path FROM pk_names WHERE stem_key=? AND kind<>'alias'",
                                 (sk,)).fetchone()
            if p and p[0] != target:
                raise PKError("path-taken", path=path, holder=p[0], holder_path=p[1])
        self.con.execute("INSERT OR REPLACE INTO pk_names VALUES(?,?,?,?,?,?,?,?,?)",
                         (scope, nk, kind, target, name, path, sk, sk.rsplit("/", 1)[-1], file))
        return nk

    # ---- reads
    def read(self, rid):
        r = self.con.execute("SELECT header, body, slug, path, rev, epoch FROM records WHERE id=?",
                             (rid,)).fetchone()
        if not r:
            raise PKError("no-such-record", id=rid)
        return {"id": rid, "header": codec.from_json(r[0]), "body": r[1], "slug": r[2], "path": r[3],
                "rev": r[4], "token": make_token(rid, r[4], "table", r[3], self.epoch())}

    def _check_token(self, tok):
        t = parse_token(tok)
        r = self.con.execute("SELECT rev, path FROM records WHERE id=?", (t["id"],)).fetchone()
        if not r:
            raise PKError("stale-token", component="id", id=t["id"])
        cur = {"rev": r[0], "storage": "table", "path": r[1], "epoch": self.epoch()}
        for comp in ("epoch", "storage", "path", "rev"):
            if t[comp] != cur[comp]:
                raise PKError("stale-token", component=comp,
                              current=make_token(t["id"], cur["rev"], "table", cur["path"], cur["epoch"]))
        return t["id"]

    # ---- writes (each public method = one transaction; _ methods run inside one)
    def create(self, header, body="", slug=None, package_id=None):
        self.check_schema()
        with self.tx():
            return self._create(header, body, slug, package_id)

    def put(self, token, header, body, slug=None):
        self.check_schema()
        with self.tx():
            return self._put(token, header, body, slug)

    def delete(self, token):
        self.check_schema()
        with self.tx():
            return self._delete(token)

    def _validated(self, header, body, slug, package_id, rid):
        if not isinstance(header, dict) or not isinstance(body, str):
            raise PKError("invalid-record")
        header = norm_header(header)
        tname = header.get("type")
        t = self.types.get(tname)
        if not t:
            raise PKError("unknown-type", type=tname)
        if t.storage != "table":
            raise PKError("not-a-table-type", type=tname)
        if header.get("id") != rid:
            raise PKError("id-mismatch", header_id=header.get("id"), id=rid)
        if not slug:
            raise PKError("slug-required")
        path, scope, name = self.placement(t, header, slug, package_id)
        hjson = codec.to_json(header)
        rev = hashlib.sha256(f"{slug}\n{codec.content_hash(header, body)}".encode()).hexdigest()
        return header, t, slug, path, scope, name, hjson, rev

    def _create(self, header, body, slug, package_id=None):
        if not isinstance(header, dict):
            raise PKError("invalid-record")
        header = dict(header)
        ext = header.get("external_ids") or []
        if "id" not in header:
            header["id"] = deterministic_id(self.vault_id, ext) if ext else "pk_" + secrets.token_hex(10)
        rid = header["id"]
        if package_id:
            header.setdefault("package", package_id)   # amendment: a row member names its package by id
        for x in ext:
            c = canon_system_id(x)
            got = self.con.execute("SELECT id, deleted FROM pk_external WHERE system_id=?", (c,)).fetchone()
            if got and got[1]:
                raise PKError("external-id-tombstoned", system_id=c, id=got[0])
            if got:
                raise PKError("external-id-claimed", system_id=c, id=got[0])
        if self.con.execute("SELECT 1 FROM records WHERE id=?", (rid,)).fetchone():
            raise PKError("id-exists", id=rid)
        header, t, slug, path, scope, name, hjson, rev = self._validated(header, body, slug, package_id, rid)
        self._folders(path)
        nk = self._claim_name(scope, name, "record", rid, path, 0)
        for x in ext:
            self.con.execute("INSERT INTO pk_external VALUES(?,?,0)", (canon_system_id(x), rid))
        ep = self.epoch()
        self.con.execute("INSERT INTO records(id, slug, path, scope_key, name_key, header, body, rev, epoch) "
                         "VALUES(?,?,?,?,?,?,?,?,?)", (rid, slug, path, scope, nk, hjson, body, rev, ep))
        return rid, make_token(rid, rev, "table", path, ep)

    def _put(self, token, header, body, slug=None):
        rid = self._check_token(token)
        old = self.con.execute("SELECT slug, path, scope_key, name_key, header FROM records WHERE id=?",
                               (rid,)).fetchone()
        if not isinstance(header, dict):
            raise PKError("invalid-record")
        header = dict(header)
        header.setdefault("id", rid)
        pkg = json.loads(old[4]).get("package")
        if pkg:
            header.setdefault("package", pkg)
        header, t, slug, path, scope, name, hjson, rev = self._validated(header, body, slug or old[0], pkg, rid)
        nk = N.name_key(name)
        if (scope, nk) != (old[2], old[3]):
            self._folders(path)
            # the old name becomes an alias (R6): it stays reserved until every member acknowledges
            self.con.execute("UPDATE pk_names SET kind='alias' WHERE scope_key=? AND name_key=?",
                             (old[2], old[3]))
            self._claim_name(scope, name, "record", rid, path, 0)
        elif path != old[1]:
            self._folders(path)
            self._claim_name(scope, name, "record", rid, path, 0)
        for x in header.get("external_ids") or []:
            c = canon_system_id(x)
            got = self.con.execute("SELECT id FROM pk_external WHERE system_id=?", (c,)).fetchone()
            if got and got[0] != rid:
                raise PKError("external-id-claimed", system_id=c, id=got[0])
            if not got:
                self.con.execute("INSERT INTO pk_external VALUES(?,?,0)", (c, rid))
        ep = self.epoch()
        self.con.execute("UPDATE records SET slug=?, path=?, scope_key=?, name_key=?, header=?, body=?, rev=?, "
                         "epoch=? WHERE id=?", (slug, path, scope, nk, hjson, body, rev, ep, rid))
        return rid, make_token(rid, rev, "table", path, ep)

    def _delete(self, token):
        rid = self._check_token(token)
        self.con.execute("DELETE FROM records WHERE id=?", (rid,))
        self.con.execute("UPDATE pk_names SET kind='alias' WHERE target=? AND kind='record'", (rid,))
        self.con.execute("UPDATE pk_external SET deleted=1 WHERE id=?", (rid,))
        return rid, None

    # ---- file records and assets (the other encoding), registered so names cover both
    def register_file(self, path, header, package_id=None):
        """A record stored as a file. Names: package MAIN -> folder slug, vault scope; adopted ->
        folder scope, file name not slug-checked (amendment); otherwise by type."""
        self.check_schema()
        t = self.types.get(header.get("type"))
        rid = header["id"]
        leaf = path.rsplit("/", 1)[-1][:-3]
        root = self._adopted_root(path)
        with self.tx():
            if root is not None:
                errs, warns = N.validate_path(path, adopted=True)
                scope, name = N.scope_key_of_folder(dirname(path)), leaf
            else:
                errs, warns = N.validate_path(path)
                if errs:
                    raise PKError("bad-path", path=path, errors=errs)
                if t and t.package:
                    name, scope = dirname(path).rsplit("/", 1)[-1], ""
                else:
                    e = N.validate_slug(leaf, t.suffixes if t else ())
                    if e:
                        raise PKError("bad-slug", slug=leaf, errors=e)
                    name = leaf
                    if package_id:
                        scope = (N.scope_key_of_folder(self._pkg_folder(package_id)) if self.member_scope == "package"
                                 else ("" if t.names == "vault" else N.scope_key_of_folder(dirname(path))))
                    else:
                        scope = "" if (t is None or t.names == "vault") else N.scope_key_of_folder(dirname(path))
                self._folders(path)
            self._claim_name(scope, name, "record", rid, path, 1)
            if not hasattr(self, "_file_types"):
                self._file_types = {}
            self._file_types[rid] = t
        return {"id": rid, "scope": scope, "name": name, "warnings": warns}

    def _pkg_folder(self, package_id):
        return dirname(self.con.execute("SELECT path FROM pk_names WHERE target=? AND kind='record'",
                                        (package_id,)).fetchone()[0])

    def register_asset(self, path, owner_id=None):
        """Twins follow their owner's scope (R6); unowned assets are vault-unique."""
        self.check_schema()
        with self.tx():
            errs, _ = N.validate_path(path)
            if errs:
                raise PKError("bad-path", path=path, errors=errs)
            scope = ""
            if owner_id:
                o = self.con.execute("SELECT scope_key FROM pk_names WHERE target=? AND kind='record'",
                                     (owner_id,)).fetchone()
                if not o:
                    raise PKError("no-such-owner", owner=owner_id)
                scope = o[0]
            self._folders(path)
            self._claim_name(scope, path.rsplit("/", 1)[-1], "asset", path, path, 1)
        return {"scope": scope}

    # ---- resolution
    def resolve(self, link):
        """PKF result: resolved (one target) | ambiguous | missing. Never picks among candidates."""
        t = link_target(link)
        k = path_key(t)
        cols = "scope_key, name_key, kind, target, path, stem_key"
        if "/" not in t:
            e = self.con.execute(f"SELECT {cols} FROM pk_names WHERE scope_key='' AND name_key=?", (k,)).fetchone()
            others = self.con.execute(f"SELECT {cols} FROM pk_names WHERE name_key=? AND scope_key<>''",
                                      (k,)).fetchall()
            if e:
                w = ["stale-link"] if e[2] == "alias" else []
                if others:
                    w.append("shadows-folder-scoped")     # Obsidian may show one of `others`
                return {"status": "resolved", "target": e[3], "path": e[4], "warnings": w}
            if others:
                return {"status": "missing", "reason": "needs-path",
                        "hints": sorted(o[4] for o in others), "warnings": []}
            return {"status": "missing", "warnings": []}
        rows = self.con.execute(f"SELECT {cols} FROM pk_names WHERE leaf_key=?", (k.rsplit('/', 1)[-1],)).fetchall()
        exact = [r for r in rows if r[5] == k]
        if not exact:
            exact = [r for r in rows if r[5].endswith("/" + k)]
        targets = sorted({r[3] for r in exact})
        if len(targets) == 1:
            r = exact[0]
            w = ["stale-link"] if all(x[2] == "alias" for x in exact) else []
            return {"status": "resolved", "target": r[3], "path": r[4], "warnings": w}
        if len(targets) > 1:
            return {"status": "ambiguous", "candidates": sorted(r[4] for r in exact), "warnings": []}
        return {"status": "missing", "warnings": []}

    def obsidian(self, link, source_path):
        """What Obsidian would SHOW (information only). Files only: rows and aliases are invisible.
        Observed (proto/obsidian case 3): a same-named file in the linking file's folder wins.
        ASSUMED, not observed: exact vault-root path first; otherwise shortest path, then
        lexicographic order; matching by JavaScript toLowerCase()."""
        t = link_target(link)
        tl = N.obsidian_key(t)
        files = [r[0] for r in self.con.execute("SELECT path FROM pk_names WHERE file=1 AND kind<>'alias'")]

        def stem(p):
            return p[:-3] if p.endswith(".md") else p
        if "/" in t:
            ex = [p for p in files if N.obsidian_key(stem(p)) == tl]
            if ex:
                return ex[0]
            c = [p for p in files if N.obsidian_key(stem(p)).endswith("/" + tl)]
        else:
            c = [p for p in files if N.obsidian_key(stem(p).rsplit("/", 1)[-1]) == tl]
        if not c:
            return None
        same = [p for p in c if dirname(p) == dirname(source_path)]
        if same:
            return same[0]
        return sorted(c, key=lambda p: (len(p), p))[0]

    # ---- the inbox
    def drain(self, limit=None):
        self.check_schema()
        done = []
        while limit is None or len(done) < limit:
            row = self.con.execute("SELECT seq FROM pk_inbox WHERE state='pending' ORDER BY seq LIMIT 1").fetchone()
            if not row:
                break
            with self.tx():
                r = self.con.execute("SELECT seq, principal, op, token, payload FROM pk_inbox "
                                     "WHERE seq=? AND state='pending'", (row[0],)).fetchone()
                if not r:
                    continue          # another engine connection drained it
                seq, principal, op, token, payload = r
                self.con.execute("SAVEPOINT item")
                try:
                    p = json.loads(payload, object_pairs_hook=_no_dupes) if payload else {}
                    if op == "create":
                        rid, tok = self._create(p.get("header"), p.get("body", ""), p.get("slug"), p.get("package_id"))
                    elif op == "put":
                        rid, tok = self._put(token, p.get("header"), p.get("body", ""), p.get("slug"))
                    else:
                        rid, tok = self._delete(token)
                    self.con.execute("RELEASE item")
                    state, res = "applied", {"ok": True, "id": rid, "token": tok}
                except PKError as e:
                    self.con.execute("ROLLBACK TO item")
                    self.con.execute("RELEASE item")
                    state, res = "rejected", e.as_dict()
                except sqlite3.IntegrityError as e:   # defence in depth: the schema refused it
                    self.con.execute("ROLLBACK TO item")
                    self.con.execute("RELEASE item")
                    state, res = "rejected", {"error": "schema-refused", "detail": str(e)}
                self.con.execute("UPDATE pk_inbox SET state=?, result=? WHERE seq=?",
                                 (state, json.dumps(res, ensure_ascii=False), seq))
                done.append((seq, state, res))
        return done

    # ---- verification after a suspected bypass
    def verify_all(self):
        bad = []
        for rid, slug, path, scope, nk, h, b, rev in self.con.execute(
                "SELECT id, slug, path, scope_key, name_key, header, body, rev FROM records"):
            try:
                hdr = codec.from_json(h)
            except Exception:
                bad.append((rid, "header-unparseable"))
                continue
            if hdr.get("id") != rid:
                bad.append((rid, "id-mismatch"))
            real = hashlib.sha256(f"{slug}\n{codec.content_hash(hdr, b)}".encode()).hexdigest()
            if real != rev:
                bad.append((rid, "rev-mismatch"))
            if N.name_key(slug) != nk:
                bad.append((rid, "name-key-mismatch"))
        return bad


def submit(con, principal, op, payload=None, token=None, idem_key=None):
    """What ANY tool does: one INSERT. Returns the inbox seq (existing one on an idempotent retry)."""
    cur = con.execute("INSERT OR IGNORE INTO pk_inbox(principal, op, idem_key, token, payload) VALUES(?,?,?,?,?)",
                      (principal, op, idem_key, token, json.dumps(payload, ensure_ascii=False) if payload is not None else None))
    if cur.rowcount == 0:
        return con.execute("SELECT seq FROM pk_inbox WHERE principal=? AND op=? AND idem_key=?",
                           (principal, op, idem_key)).fetchone()[0]
    return cur.lastrowid
