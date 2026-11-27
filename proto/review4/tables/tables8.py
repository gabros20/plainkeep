"""R21 table store (staged for PKF 0.8 profile tables/1).

- The schema is tables-1.sql + tables-1-views.sql.tmpl, executed as written. Nothing else creates DDL.
- open(): verify sqlite_master and two pragmas against a database freshly built from those files,
  BEFORE registering the guard or trusting the schema; a mismatch opens read-only and names the diff.
  repair() builds a fresh database from the expected DDL and copies validated data into it.
- The guard function: SQLITE_INNOCUOUS is not settable from Python's sqlite3, so this engine sets
  PRAGMA trusted_schema=ON on its own connection, and only after verification passed (a planted
  trigger or view can then not reach the engine's functions). The Rust probe (rust_probe/) shows the
  INNOCUOUS route with trusted_schema=OFF.
- pk_inbox: create / put / delete / move; requests decoded exactly (duplicate keys refused, exact
  decimals); idempotency and payload mismatch enforced by the schema at INSERT; bounded requests and
  queue; an explicit local intake policy; results and the current token written back in the same
  transaction.
- Package membership is the `package` column (placement), never a header key.
"""
import json
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import codec
import names as N
import pkf8
from pkf8 import FormatError

HERE = Path(__file__).parent
DDL_FILE = HERE / "tables-1.sql"
VIEWS_FILE = HERE / "tables-1-views.sql.tmpl"
GUARD = "write_through_pk_inbox"
APPLICATION_ID = 0x504B4631          # 'PKF1' = 1347110449
USER_VERSION = 1
PROFILE = "tables/1"
GUARDED = ("pkf_meta", "records", "pk_names", "pk_folders", "pk_external")
REQUEST_KEYS = {"create": {"slug", "header", "body", "package", "claim"}, "put": {"header", "body"},
                "delete": set(), "move": {"slug", "package"}}


@dataclass
class TypeDef:
    name: str
    collection: str
    path: str = "{slug}"
    storage: str = "table"
    names: str = "vault"
    members: tuple = ()
    suffixes: tuple = ()
    fixed_kind: bool = False
    props: tuple = ()

    @property
    def package(self):
        return self.path.endswith("/MAIN")


class PKError(Exception):
    def __init__(self, code, **detail):
        super().__init__(code)
        self.code = code
        self.detail = detail

    def as_dict(self):
        return {"ok": False, "error": self.code, **self.detail}


class SchemaMismatch(Exception):
    def __init__(self, diff):
        super().__init__("schema does not match " + PROFILE)
        self.diff = diff


# ------------------------------------------------------------------ the DDL
def _statements(text):
    return [s.strip() for s in text.split("\n;;\n") if s.strip() and not all(
        ln.startswith("--") or not ln.strip() for ln in s.strip().splitlines())]


def _strip_leading_comments(stmt):
    lines = stmt.splitlines()
    while lines and lines[0].startswith("--"):
        lines.pop(0)
    return "\n".join(lines).strip()


def view_statements(types):
    tmpl = [_strip_leading_comments(s) for s in _statements(VIEWS_FILE.read_text(encoding="utf-8"))]
    out = []
    for t in sorted((t for t in types if t.storage == "table"), key=lambda t: t.name):
        cols, exact = "", ""
        for p in sorted(t.props):
            path = '$."' + p + '"'
            cols += f",\n    json_extract(header, '{path}') AS \"{p}\""
            exact += (f",\n    CASE json_type(header, '{path}') WHEN 'text' THEN json_extract(header, '{path}') "
                      f"WHEN 'null' THEN NULL WHEN 'true' THEN 'true' WHEN 'false' THEN 'false' "
                      f"ELSE header -> '{path}' END AS \"{p}\"")
        for s in tmpl:
            out.append(s.replace("{type}", t.name).replace("{cols}", cols).replace("{exact_cols}", exact))
    return out


def ddl_statements(types):
    return [_strip_leading_comments(s) for s in _statements(DDL_FILE.read_text(encoding="utf-8"))] + view_statements(types)


def build_schema(con, types):
    for s in ddl_statements(types):
        con.execute(s)
    con.execute(f"PRAGMA application_id={APPLICATION_ID}")
    con.execute(f"PRAGMA user_version={USER_VERSION}")


def schema_snapshot(con):
    rows = con.execute("SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name").fetchall()
    return {"objects": {(r[0], r[1]): (r[2], r[3]) for r in rows},
            "application_id": con.execute("PRAGMA application_id").fetchone()[0],
            "user_version": con.execute("PRAGMA user_version").fetchone()[0]}


_EXPECTED = {}


def expected_schema(types):
    key = tuple((t.name, t.storage, tuple(sorted(t.props))) for t in sorted(types, key=lambda t: t.name))
    if key not in _EXPECTED:
        m = sqlite3.connect(":memory:")
        build_schema(m, types)
        _EXPECTED[key] = schema_snapshot(m)
        m.close()
    return _EXPECTED[key]


def verify_schema(con, types, require_meta=True):
    """-> {} when the schema is exactly tables/1 for these contracts, else the differences.
    Identity is pkf_meta('profile') (data: a foreign .dump keeps it); application_id and user_version are
    set for tools like file(1) but are advisory: .dump drops them and changing them does not move
    schema_version (both measured)."""
    exp, got = expected_schema(types), schema_snapshot(con)
    diff = {}
    missing = sorted(f"{k[0]} {k[1]}" for k in exp["objects"] if k not in got["objects"])
    extra = sorted(f"{k[0]} {k[1]}" for k in got["objects"] if k not in exp["objects"])
    changed = sorted(f"{k[0]} {k[1]}" for k in exp["objects"] if k in got["objects"] and got["objects"][k] != exp["objects"][k])
    for name, v in (("missing", missing), ("extra", extra), ("changed", changed)):
        if v:
            diff[name] = v
    if require_meta and not diff:
        prof = con.execute("SELECT value FROM pkf_meta WHERE key='profile'").fetchone()
        if not prof or prof[0] != PROFILE:
            diff["profile"] = (prof and prof[0], PROFILE)
    return diff


# ------------------------------------------------------------------ feature probe
def probe(con):
    """What this SQLite build offers. Never writes to a database file (temp schema only)."""
    def ok(sql):
        try:
            con.execute(sql)
            return True
        except sqlite3.Error as e:
            return f"no: {e}"
    r = {"sqlite_version": con.execute("SELECT sqlite_version()").fetchone()[0]}
    r["json"] = ok("SELECT json_valid('{}'), json_extract('{\"a\":1}','$.a')")
    r["json_arrow"] = ok("SELECT '{\"a\":1}' -> '$.a'")
    r["arrow_exact"] = con.execute("SELECT '{\"a\":12345678901234567890}' -> '$.a'").fetchone()[0] == "12345678901234567890" \
        if r["json_arrow"] is True else False
    r["generated_columns"] = ok("CREATE TEMP TABLE IF NOT EXISTS _pk_probe_g(h TEXT, t TEXT GENERATED ALWAYS AS "
                                "(json_extract(h,'$.t')) VIRTUAL)")
    r["fts5"] = ok("CREATE VIRTUAL TABLE IF NOT EXISTS temp._pk_probe_f USING fts5(x)")
    r["strict_tables"] = ok("CREATE TEMP TABLE IF NOT EXISTS _pk_probe_s(a INTEGER) STRICT")
    r["trusted_schema_default"] = con.execute("PRAGMA trusted_schema").fetchone()[0]
    r["innocuous_registration"] = "not available from Python's sqlite3 (create_function has deterministic= only)"
    opts = [x[0] for x in con.execute("PRAGMA compile_options")]
    r["compile_options_of_interest"] = sorted(o for o in opts if any(k in o for k in ("FTS", "JSON", "DQS", "TRUSTED", "DEFENSIVE")))
    for t in ("_pk_probe_g", "_pk_probe_s"):
        con.execute(f"DROP TABLE IF EXISTS temp.{t}")
    con.execute("DROP TABLE IF EXISTS temp._pk_probe_f")
    r["usable_for_tables_1"] = all(r[k] is True for k in ("json", "json_arrow", "generated_columns")) and r["arrow_exact"]
    return r


# ------------------------------------------------------------------ helpers
def path_key(p):
    return "/".join(N.name_key(c) for c in p.split("/"))


def dirname(p):
    return p.rsplit("/", 1)[0] if "/" in p else ""


# ------------------------------------------------------------------ the engine
class Engine:
    def __init__(self, db, types, create=False, vault_id=None, journal="wal", busy_ms=5000, readonly_ok=False):
        self.db = db
        self.types = {t.name: t for t in types}
        self.typelist = list(types)
        self.con = sqlite3.connect(db, isolation_level=None, timeout=busy_ms / 1000, check_same_thread=False)
        self.con.execute(f"PRAGMA busy_timeout={busy_ms}")
        self.readonly = None
        self._file_types = {}
        if create:
            if self.con.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]:
                raise PKError("database-not-empty")
            self.con.execute("PRAGMA journal_mode=" + ("WAL" if journal == "wal" else "DELETE"))
            self.con.execute("BEGIN IMMEDIATE")
            build_schema(self.con, types)
            self.con.execute("COMMIT")
        diff = verify_schema(self.con, types, require_meta=not create)
        if diff:
            self.readonly = diff
            if not readonly_ok:
                self.con.close()
                raise SchemaMismatch(diff)
            return                       # read-only: no guard function, no trusted schema
        self._arm()
        if create:
            with self.tx():
                self.con.executemany("INSERT INTO pkf_meta VALUES(?,?)", [
                    ("format", "0.8"), ("profile", PROFILE), ("vault_id", vault_id), ("epoch", "1"),
                    ("intake", json.dumps({"enabled": False}))])
        self.vault_id = self.meta("vault_id")

    def _arm(self):
        self.con.create_function(GUARD, 0, lambda: 1, deterministic=True)
        if self.con.execute("PRAGMA trusted_schema").fetchone()[0] != 1:
            self.con.execute("PRAGMA trusted_schema=ON")   # only after verify_schema() returned {}
        self._schema_version = self._versions()

    def _versions(self):
        return self.con.execute("PRAGMA schema_version").fetchone()[0]

    def close(self):
        self.con.close()

    def meta(self, key):
        r = self.con.execute("SELECT value FROM pkf_meta WHERE key=?", (key,)).fetchone()
        return r and r[0]

    def epoch(self):
        return int(self.meta("epoch"))

    @contextmanager
    def tx(self):
        if self.readonly is not None:
            raise PKError("schema-mismatch", diff=self.readonly)
        self.con.execute("BEGIN IMMEDIATE")
        try:
            v = self._versions()
            if v != self._schema_version:
                diff = verify_schema(self.con, self.typelist)
                if diff:
                    self.readonly = diff
                    raise PKError("schema-mismatch", diff=diff)
                self._schema_version = v
            yield
            self.con.execute("COMMIT")
        except BaseException:
            self.con.execute("ROLLBACK")
            raise

    def bump_epoch(self):
        with self.tx():
            self.con.execute("UPDATE pkf_meta SET value = CAST(value AS INTEGER) + 1 WHERE key='epoch'")

    def set_intake(self, enabled, ops=("create", "put", "delete", "move")):
        with self.tx():
            self.con.execute("UPDATE pkf_meta SET value=? WHERE key='intake'",
                             (json.dumps({"enabled": bool(enabled), "ops": list(ops)}),))

    # ---- names and placement (from review3, with membership as placement)
    def _package_folder(self, package_id):
        r = self.con.execute("SELECT path FROM pk_names WHERE target=? AND kind='record'", (package_id,)).fetchone()
        if not r or not r[0].endswith("/MAIN.md"):
            raise PKError("no-such-package", package=package_id)
        return dirname(r[0])

    def _type_of_package(self, package_id):
        r = self.con.execute("SELECT header FROM records WHERE id=?", (package_id,)).fetchone()
        if r:
            return self.types.get(json.loads(r[0]).get("type"))
        return self._file_types.get(package_id)

    def placement(self, t, header, slug, package_id):
        e = N.validate_slug(slug, t.suffixes)
        if e:
            raise PKError("bad-slug", slug=slug, errors=e)
        try:
            rel = N.expand(t.path, header, slug, t.fixed_kind)
        except N.TemplateError as x:
            raise PKError("bad-path-template", detail=str(x))
        if package_id:
            pfolder = self._package_folder(package_id)
            pt = self._type_of_package(package_id)
            if pt and t.name not in pt.members:
                raise PKError("not-a-member-type", type=t.name, package_type=pt.name)
            path, scope = f"{pfolder}/{t.collection}/{rel}.md", N.scope_key_of_folder(pfolder)
        else:
            path = f"{t.collection}/{rel}.md"
            scope = "" if (t.names == "vault" or t.package) else N.scope_key_of_folder(dirname(path))
        errs, _ = N.validate_path(path)
        if errs:
            raise PKError("bad-path", path=path, errors=errs)
        return path, scope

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
        sk, nk = path_key(stem), N.name_key(name)
        got = self.con.execute("SELECT kind, target, path FROM pk_names WHERE scope_key=? AND name_key=?",
                               (scope, nk)).fetchone()
        if got and got[1] != target:
            raise PKError("name-reserved-by-alias" if got[0] == "alias" else "name-taken",
                          name=name, holder=got[1], holder_path=got[2])
        if kind != "alias":
            p = self.con.execute("SELECT target, path FROM pk_names WHERE stem_key=? AND kind<>'alias'", (sk,)).fetchone()
            if p and p[0] != target:
                raise PKError("path-taken", path=path, holder=p[0])
        self.con.execute("INSERT OR REPLACE INTO pk_names VALUES(?,?,?,?,?,?,?,?,?)",
                         (scope, nk, kind, target, name, path, sk, sk.rsplit("/", 1)[-1], file))
        return nk

    def register_file(self, path, header):
        """A file record's name (Files encoding), so one registry covers both encodings."""
        t = self.types.get(header.get("type"))
        rid = header["id"]
        with self.tx():
            if t and t.package:
                name, scope = dirname(path).rsplit("/", 1)[-1], ""
            else:
                name = pkf8.nfc(path.rsplit("/", 1)[-1][:-3])
                pkg = self._package_of_path(path)
                scope = (N.scope_key_of_folder(self._package_folder(pkg)) if pkg else
                         "" if (t is None or t.names == "vault") else N.scope_key_of_folder(dirname(path)))
            self._folders(path)
            self._claim_name(scope, name, "record", rid, path, 1)
        self._file_types[rid] = t

    def _package_of_path(self, path):
        """Membership of a FILE is its folder: <package folder>/<member collection>/..."""
        for (target, ppath) in self.con.execute("SELECT target, path FROM pk_names WHERE kind='record' AND path LIKE '%/MAIN.md'"):
            folder = dirname(ppath)
            if path.startswith(folder + "/") and path != ppath:
                return target
        return None

    # ---- reads
    def token_of(self, rid):
        r = self.con.execute("SELECT token FROM pk_tokens WHERE id=?", (rid,)).fetchone()
        return r and r[0]

    def read(self, rid):
        r = self.con.execute("SELECT header, body, slug, path, rev, package, hash FROM records WHERE id=?", (rid,)).fetchone()
        if not r:
            raise PKError("no-such-record", id=rid)
        return {"id": rid, "header": pkf8.exact_loads(r[0]), "body": r[1], "slug": r[2], "path": r[3], "rev": r[4],
                "package": r[5], "hash": r[6], "token": self.token_of(rid)}

    def _check_token(self, tok):
        try:
            t = pkf8.parse_token(tok)
        except FormatError:
            raise PKError("bad-token")
        r = self.con.execute("SELECT rev, path FROM records WHERE id=?", (t["id"],)).fetchone()
        if not r:
            raise PKError("stale-token", component="id", id=t["id"])
        cur = {"epoch": self.epoch(), "path": r[1], "rev": r[0]}
        for comp in ("epoch", "path", "rev"):
            if t[comp] != cur[comp]:
                raise PKError("stale-token", component=comp, current=self.token_of(t["id"]))
        return t["id"]

    # ---- writes: public methods = one transaction each
    def create(self, header, body="", slug=None, package=None, claim=None):
        with self.tx():
            return self._create(header, body, slug, package, claim)

    def put(self, token, header, body):
        with self.tx():
            return self._put(token, header, body)

    def move(self, token, slug=None, package=None, keep_package=True):
        with self.tx():
            return self._move(token, slug, package, keep_package)

    def delete(self, token):
        with self.tx():
            return self._delete(token)

    def _validated(self, header, body, slug, package, rid):
        try:
            header = pkf8.normalize_header(header)
        except FormatError as e:
            raise PKError(e.code, **e.detail)
        if not isinstance(body, str):
            raise PKError("invalid-record", detail="body is not text")
        if len(body.encode("utf-8")) > 1048576:
            raise PKError("request-too-large", detail="body over 1 MiB")
        t = self.types.get(header.get("type"))
        if not t:
            raise PKError("unknown-type", type=header.get("type"))
        if t.storage != "table":
            raise PKError("not-a-table-type", type=t.name)
        if header.get("id") != rid:
            raise PKError("id-mismatch", header_id=header.get("id"), id=rid)
        if not isinstance(slug, str) or not slug:
            raise PKError("slug-required")
        if pkf8.nfc(slug) != slug:
            raise PKError("bad-slug", slug=slug, errors=["not NFC"])
        path, scope = self.placement(t, header, slug, package)
        body = codec.canon_body(body)
        h = codec.content_hash(header, body)
        return header, t, body, path, scope, codec.to_json(header), h, pkf8.revision_from_hash(slug, h)

    def _external(self, header, rid, claim):
        ext = header.get("external_ids") or []
        if not isinstance(ext, list):
            raise PKError("bad-external-id", detail="external_ids is not a list")
        try:
            canon = [pkf8.canon_pair(x) for x in ext]
            c = pkf8.canon_pair(claim) if claim is not None else None
        except FormatError as e:
            raise PKError(e.code, **e.detail)
        if c is not None and c not in canon:
            raise PKError("claim-not-in-external-ids", claim=claim)
        for x in canon:
            got = self.con.execute("SELECT id, deleted FROM pk_external WHERE system_id=?", (x,)).fetchone()
            if got and got[0] != rid:
                raise PKError("external-id-tombstoned" if got[1] else "external-id-claimed", system_id=x, id=got[0])
        return canon, c

    def _create(self, header, body, slug, package=None, claim=None):
        if not isinstance(header, dict):
            raise PKError("invalid-record")
        header = dict(header)
        if "id" not in header:
            if claim is not None:
                try:
                    header["id"] = pkf8.external_id(self.vault_id, claim)
                except FormatError as e:
                    raise PKError(e.code, **e.detail)
            elif header.get("external_ids"):
                raise PKError("claim-required", hint="name the connector's claiming pair at ingestion")
            else:
                header["id"] = "pk_" + secrets.token_hex(10)
        rid = header["id"]
        if not isinstance(rid, str) or not re.fullmatch(r"pk_[a-z0-9]{1,64}", rid):
            raise PKError("bad-id", id=str(rid))
        canon, c = self._external(header, rid, claim)
        if self.con.execute("SELECT 1 FROM records WHERE id=?", (rid,)).fetchone():
            raise PKError("id-exists", id=rid)
        header, t, body, path, scope, hjson, h, rev = self._validated(header, body, slug, package, rid)
        self._folders(path)
        nk = self._claim_name(scope, slug, "record", rid, path, 0)
        for x in canon:
            self.con.execute("INSERT OR REPLACE INTO pk_external VALUES(?,?,?,0)", (x, rid, int(x == c)))
        self.con.execute("INSERT INTO records(id, slug, path, scope_key, name_key, package, header, body, hash, rev) "
                         "VALUES(?,?,?,?,?,?,?,?,?,?)", (rid, slug, path, scope, nk, package, hjson, body, h, rev))
        return rid, self.token_of(rid)

    def _put(self, token, header, body):
        rid = self._check_token(token)
        slug, package = self.con.execute("SELECT slug, package FROM records WHERE id=?", (rid,)).fetchone()
        if not isinstance(header, dict):
            raise PKError("invalid-record")
        header = dict(header)
        header.setdefault("id", rid)
        canon, _ = self._external(header, rid, None)
        header, t, body, path, scope, hjson, h, rev = self._validated(header, body, slug, package, rid)
        old_path = self.con.execute("SELECT path FROM records WHERE id=?", (rid,)).fetchone()[0]
        if path != old_path:
            raise PKError("put-changes-placement", hint="use move", path=path)
        for x in canon:
            self.con.execute("INSERT OR IGNORE INTO pk_external VALUES(?,?,0,0)", (x, rid))
        self.con.execute("UPDATE records SET header=?, body=?, hash=?, rev=? WHERE id=?", (hjson, body, h, rev, rid))
        return rid, self.token_of(rid)

    def _move(self, token, slug=None, package=None, keep_package=True):
        rid = self._check_token(token)
        old = self.con.execute("SELECT slug, path, scope_key, name_key, package, header, body, hash FROM records "
                               "WHERE id=?", (rid,)).fetchone()
        new_slug = slug if slug is not None else old[0]
        new_pkg = old[4] if keep_package else package
        hdr = pkf8.exact_loads(old[5])
        _, t, _, path, scope, _, h, rev = self._validated(hdr, old[6], new_slug, new_pkg, rid)
        if (path, new_pkg) == (old[1], old[4]) and new_slug == old[0]:
            raise PKError("no-change")
        self._folders(path)
        self.con.execute("UPDATE pk_names SET kind='alias' WHERE scope_key=? AND name_key=? AND target=?",
                         (old[2], old[3], rid))      # the old name stays reserved (R6)
        nk = self._claim_name(scope, new_slug, "record", rid, path, 0)
        self.con.execute("UPDATE records SET slug=?, path=?, scope_key=?, name_key=?, package=?, rev=? WHERE id=?",
                         (new_slug, path, scope, nk, new_pkg, rev, rid))
        return rid, self.token_of(rid)

    def _delete(self, token):
        rid = self._check_token(token)
        self.con.execute("DELETE FROM records WHERE id=?", (rid,))
        self.con.execute("UPDATE pk_names SET kind='alias' WHERE target=? AND kind='record'", (rid,))
        self.con.execute("UPDATE pk_external SET deleted=1 WHERE id=?", (rid,))
        return rid, None

    # ---- Files <-> Tables (one record; a transition would batch these)
    def import_file(self, relpath, data):
        rec = pkf8.file_to_record(relpath, data)
        pkg = self._package_of_path(relpath)
        with self.tx():
            rid, tok = self._create(dict(rec["header"]), rec["body"], rec["slug"], pkg)
        return rid, tok

    def export_file(self, rid):
        r = self.read(rid)
        return r["path"], pkf8.record_to_file(r)

    # ---- the inbox
    def drain(self, limit=None, batch=1):
        if self.readonly is not None:
            raise PKError("schema-mismatch", diff=self.readonly)
        intake = json.loads(self.meta("intake"))
        if not intake.get("enabled"):
            return []                      # requests stay pending; pk_status shows them as pending
        done = []
        while limit is None or len(done) < limit:
            rows = self.con.execute("SELECT n FROM pk_inbox WHERE state='pending' ORDER BY n LIMIT ?", (batch,)).fetchall()
            if not rows:
                break
            with self.tx():
                for (n,) in rows:
                    done.append(self._apply(n, intake))
        return done

    def _apply(self, n, intake):
        r = self.con.execute("SELECT op, request, token FROM pk_inbox WHERE n=? AND state='pending'", (n,)).fetchone()
        if not r:
            return (n, "gone", None)
        op, request, token = r
        self.con.execute("SAVEPOINT item")
        try:
            if op not in intake.get("ops", ()):
                raise PKError("intake-not-allowed", op=op)
            try:
                req = pkf8.exact_loads(request)
            except FormatError as e:
                raise PKError(e.code, **e.detail)
            unknown = set(req) - REQUEST_KEYS[op]
            if unknown:
                raise PKError("invalid-request", unknown_keys=sorted(unknown))
            if op != "create" and token is None:
                raise PKError("token-required")
            if op == "create":
                rid, tok = self._create(req.get("header"), req.get("body", ""), req.get("slug"),
                                        req.get("package"), req.get("claim"))
            elif op == "put":
                rid, tok = self._put(token, req.get("header"), req.get("body", ""))
            elif op == "delete":
                rid, tok = self._delete(token)
            else:
                if "slug" not in req and "package" not in req:
                    raise PKError("invalid-request", detail="move needs slug or package")
                rid, tok = self._move(token, req.get("slug"), req.get("package"), keep_package="package" not in req)
            self.con.execute("RELEASE item")
            state, res = "applied", {"ok": True, "id": rid, "token": tok}
        except PKError as e:
            self.con.execute("ROLLBACK TO item")
            self.con.execute("RELEASE item")
            state, res = "rejected", e.as_dict()
        except sqlite3.IntegrityError as e:
            self.con.execute("ROLLBACK TO item")
            self.con.execute("RELEASE item")
            state, res = "rejected", {"ok": False, "error": "schema-refused", "detail": str(e)}
        self.con.execute("UPDATE pk_inbox SET state=?, result=?, done=CURRENT_TIMESTAMP WHERE n=?",
                         (state, json.dumps(res, ensure_ascii=False), n))
        return (n, state, res)

    # ---- verification of rows (after a suspected bypass)
    def verify_rows(self):
        bad = []
        for rid, slug, path, scope, nk, h, b, hsh, rev in self.con.execute(
                "SELECT id, slug, path, scope_key, name_key, header, body, hash, rev FROM records"):
            try:
                hdr = pkf8.exact_loads(h)
            except FormatError as e:
                bad.append((rid, e.code))
                continue
            real = codec.content_hash(pkf8.normalize_header(hdr), b)
            if real != hsh:
                bad.append((rid, "hash-mismatch"))
            if pkf8.revision_from_hash(slug, real) != rev:
                bad.append((rid, "rev-mismatch"))
            if N.name_key(slug) != nk:
                bad.append((rid, "name-key-mismatch"))
        return bad


def submit(con, op, request, token=None, idempotency_key=None, principal="tool"):
    """What ANY SQL client does: one INSERT, then read pk_status. Returns the status row as a dict."""
    text = request if isinstance(request, str) else json.dumps(request, ensure_ascii=False)
    cur = con.execute("INSERT INTO pk_inbox(principal, op, request, token, idempotency_key) VALUES(?,?,?,?,?)",
                      (principal, op, text, token, idempotency_key))
    if cur.rowcount == 1:
        n = cur.lastrowid
        q = con.execute("SELECT * FROM pk_status WHERE n=?", (n,))
    else:                                   # an identical retry: RAISE(IGNORE)
        q = con.execute("SELECT * FROM pk_status WHERE principal=? AND idempotency_key=?", (principal, idempotency_key))
    cols = [d[0] for d in q.description]
    row = q.fetchone()
    return dict(zip(cols, row)) | {"duplicate": cur.rowcount == 0}


# ------------------------------------------------------------------ repair
DATA_TABLES = ("pk_folders", "pk_names", "pk_external")


def repair(db, types, report_rows=True):
    """Build a fresh tables/1 database from the expected DDL, copy validated data into it, swap files.
    The damaged file is kept beside it as <db>.damaged-<n>. Every row is re-validated; records whose
    stored hash or rev no longer match their content are kept with recomputed values and reported as
    changed outside the engine. The epoch is bumped, so every token minted before the repair is stale."""
    src = sqlite3.connect(f"file:{db}?mode=ro", uri=True, isolation_level=None)
    diff = verify_schema(src, types)
    meta = dict(src.execute("SELECT key, value FROM pkf_meta").fetchall())
    tmp = db + ".repair"
    for suffix in ("", "-wal", "-shm", "-journal"):
        if os.path.exists(tmp + suffix):
            raise PKError("repair-in-progress", path=tmp + suffix)
    jm = src.execute("PRAGMA journal_mode").fetchone()[0]
    new = Engine(tmp, types, create=True, vault_id=meta["vault_id"], journal="wal" if jm == "wal" else "delete")
    report = {"schema_diff": diff, "records": 0, "changed_outside_engine": [], "refused": [], "inbox": 0}
    with new.tx():
        new.con.execute("UPDATE pkf_meta SET value=? WHERE key='epoch'", (str(int(meta.get("epoch", "1")) + 1),))
        if "intake" in meta:
            new.con.execute("UPDATE pkf_meta SET value=? WHERE key='intake'", (meta["intake"],))
        for t in DATA_TABLES:
            cols = [r[1] for r in new.con.execute(f"PRAGMA table_info({t})")]
            for row in src.execute(f"SELECT {', '.join(cols)} FROM {t}"):
                new.con.execute(f"INSERT INTO {t}({', '.join(cols)}) VALUES({', '.join('?' * len(cols))})", row)
        for rid, slug, path, scope, nk, pkg, h, b, hsh, rev in src.execute(
                "SELECT id, slug, path, scope_key, name_key, package, header, body, hash, rev FROM records"):
            try:
                hdr = pkf8.normalize_header(pkf8.exact_loads(h))
                if hdr.get("id") != rid or N.name_key(slug) != nk or pkf8.nfc(slug) != slug:
                    raise FormatError("identity-or-name-mismatch")
                body = codec.canon_body(b)
                real = codec.content_hash(hdr, body)
                real_rev = pkf8.revision_from_hash(slug, real)
                new.con.execute("INSERT INTO records(id, slug, path, scope_key, name_key, package, header, body, hash, rev) "
                                "VALUES(?,?,?,?,?,?,?,?,?,?)", (rid, slug, path, scope, nk, pkg, codec.to_json(hdr), body, real, real_rev))
                report["records"] += 1
                if (real, real_rev) != (hsh, rev):
                    report["changed_outside_engine"].append(rid)
            except (FormatError, sqlite3.IntegrityError, codec.CodecError) as e:
                report["refused"].append((rid, getattr(e, "code", str(e))))
        for n, principal, op, request, token, key, state, result, sub, dn in src.execute(
                "SELECT n, principal, op, request, token, idempotency_key, state, result, submitted, done FROM pk_inbox"):
            try:
                new.con.execute("INSERT INTO pk_inbox(n, principal, op, request, token, idempotency_key, submitted) "
                                "VALUES(?,?,?,?,?,?,?)", (n, principal, op, request, token, key, sub))
                if state != "pending":
                    new.con.execute("UPDATE pk_inbox SET state=?, result=?, done=? WHERE n=?", (state, result, dn, n))
                report["inbox"] += 1
            except sqlite3.IntegrityError as e:
                report["refused"].append((f"inbox {n}", str(e)))
    new.con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    new.close()
    src.close()
    k = 1
    while os.path.exists(f"{db}.damaged-{k}"):
        k += 1
    for suffix in ("-wal", "-shm", "-journal"):
        if os.path.exists(db + suffix):
            os.replace(db + suffix, f"{db}.damaged-{k}{suffix}")
    os.replace(db, f"{db}.damaged-{k}")
    for suffix in ("-wal", "-shm"):
        if os.path.exists(tmp + suffix):
            os.replace(tmp + suffix, db + suffix)
    os.replace(tmp, db)
    report["kept_damaged_as"] = f"{db}.damaged-{k}"
    return report
