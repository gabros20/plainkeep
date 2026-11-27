"""Two encodings of one record model, and moving a collection between them (draft 9 prototype).

Superseded for the codec, stores, commit protocol and relocation by proto/kernel/ (PKF 0.3, core r3).
Kept because the media checks run over its HybridVault and bench.py measures with it.

A record is (id, type, header, body). PKF writes it in one of two encodings, chosen per collection
by the type contract's `storage` key:

  files  one Markdown file per record at its computed path (the default; what Obsidian reads)
  table  one row in `vault.sqlite`, next to `vault.md`

Both encodings produce the same canonical Markdown and therefore the same content hash, which is
what makes moving between them checkable: a move is correct when every record's hash is unchanged.
Assets never move: an owned file sits at the record's computed path in both encodings.

    relocate(root, "source", "table")   # Markdown files -> rows, verified, then files removed
    relocate(root, "source", "files")   # and back
"""
import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "media"))
import pkmedia  # noqa: E402
sys.path.insert(0, str(HERE.parent / "kernel"))
import codec as pkcodec  # noqa: E402
from pkmedia import pk2  # noqa: E402

DB = "vault.sqlite"
FIRST = ["type", "id", "title", "kind", "status"]
LATE = ["created", "updated", "aliases", "tags", "description", "author", "verified_by", "verified_at"]
ALWAYS_FILES = {"type", "map"}  # the vault must be readable before any database is opened
SCHEMA = """
CREATE TABLE IF NOT EXISTS pkf_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS records(
  id TEXT PRIMARY KEY, type TEXT NOT NULL, slug TEXT NOT NULL UNIQUE COLLATE NOCASE, path TEXT NOT NULL,
  title TEXT, kind TEXT, status TEXT, created TEXT, updated TEXT,
  hash TEXT NOT NULL, header TEXT NOT NULL CHECK (json_valid(header)), body TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS records_type ON records(type, kind);
"""


class Refused(Exception):
    """The request breaks a rule; nothing was changed."""


# ---------------------------------------------------------------- the record model and canonical form
def contracts(root):
    out = {}
    for p in sorted((Path(root) / "types").glob("*.md")):
        fm, _ = pk2.split_doc(p.read_text(encoding="utf-8"))
        if fm.get("type") == "type":
            out[fm["name"]] = fm
    return out


def own_props(contract):
    out = {}
    for d in pk2.as_list(contract.get("properties")):
        name, _, rest = str(d).partition(":")
        out[name.strip()] = rest.strip().partition("@")[0].strip()
    return out


def typed(fm, contract):
    """Header values with the types the contract declares: numbers become numbers."""
    props, out = own_props(contract), {}
    for k, v in fm.items():
        if props.get(k) == "number" and isinstance(v, str) and pkcodec.NUMBER.match(v):
            v = pkcodec.Num(v)                      # exact decimal, never a float
        elif props.get(k) == "boolean" and v in ("true", "false"):
            v = v == "true"
        out[k] = v
    return out


def ordered(header, contract):
    own = list(own_props(contract))
    order = FIRST + [k for k in own if k not in FIRST] + [k for k in LATE if k not in own and k not in FIRST]
    keys = [k for k in order if k in header] + sorted(k for k in header if k not in order)
    return {k: header[k] for k in keys}


def scalar(v):
    if isinstance(v, pkcodec.Num):
        return str(v)
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return json.dumps(v)
    return pk2.q(v)


def canonical(header, body, contract):
    """PKF §5.4: the one byte form every encoding and every implementation agrees on."""
    h = ordered(typed(header, contract), contract)
    lines = [f"{k}: [{', '.join(scalar(x) for x in v)}]" if isinstance(v, list) else f"{k}: {scalar(v)}"
             for k, v in h.items()]
    return "---\n" + "\n".join(lines) + "\n---\n\n" + body.strip("\n") + "\n"


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Record:
    def __init__(self, header, body, path):
        self.header, self.body, self.path = header, body, path

    @property
    def id(self):
        return self.header.get("id")

    @property
    def slug(self):
        return Path(self.path).name.removesuffix(".md").lower()

    def text(self, contract):
        return canonical(self.header, self.body, contract)

    def hash(self, contract):
        return digest(self.text(contract))


# ---------------------------------------------------------------- the two encodings
class FileStore:
    def __init__(self, root):
        self.root = Path(root)

    def records(self, collection):
        d = self.root / collection
        for p in sorted(d.rglob("*.md")) if d.is_dir() else []:
            fm, body = pk2.split_doc(p.read_text(encoding="utf-8"))
            yield Record(fm, body, p.relative_to(self.root).as_posix())

    def write(self, rec, contract):
        p = self.root / rec.path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(rec.text(contract), encoding="utf-8")

    def delete(self, rec):
        (self.root / rec.path).unlink()


class TableStore:
    def __init__(self, root):
        self.path = Path(root) / DB
        self.con = sqlite3.connect(self.path)
        self.con.executescript(SCHEMA)
        self.con.execute("INSERT OR IGNORE INTO pkf_meta VALUES ('format', '0.3-draft'), ('encoding', 'table/1')")
        self.con.commit()

    def records(self, type_name=None):
        q = "SELECT header, body, path FROM records" + (" WHERE type = ?" if type_name else "") + " ORDER BY path"
        for h, b, p in self.con.execute(q, (type_name,) if type_name else ()):
            yield Record(pkcodec.from_json(h), b, p)

    def insert(self, rec, contract):
        h = ordered(typed(rec.header, contract), contract)
        body = rec.body.strip("\n") + "\n"
        self.con.execute("INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                         (h["id"], h["type"], rec.slug, rec.path, h.get("title"), h.get("kind"), h.get("status"),
                          h.get("created"), h.get("updated"), rec.hash(contract), pkcodec.to_json(h),
                          body))

    def views(self, conts):
        """One typed view per table-stored type, so any SQL tool sees ordinary columns."""
        for name, c in conts.items():
            if c.get("storage") != "table":
                continue
            cols = ", ".join(f"json_extract(header, '$.\"{k}\"') AS \"{k}\"" for k in own_props(c))
            self.con.execute(f'DROP VIEW IF EXISTS "{name}"')
            self.con.execute(f'CREATE VIEW "{name}" AS SELECT id, slug, path, title, kind, status, created, '
                             f'{cols}, body FROM records WHERE type = \'{name}\'')
        self.con.commit()


# ---------------------------------------------------------------- moving a collection between encodings
def set_storage(root, type_name, storage):
    p = Path(root) / "types" / f"{type_name}.md"
    fm, body = pk2.split_doc(p.read_text(encoding="utf-8"))
    if storage == "files":
        fm.pop("storage", None)
    else:
        fm["storage"] = storage
    p.write_text(pk2.dump_fm(fm) + "\n" + body.lstrip("\n"), encoding="utf-8")


def check(recs, contract, type_name, others):
    """Refuse what would not survive the move: wrong type, no id, duplicate id or slug."""
    problems, ids, slugs = [], set(), set()
    for r in recs:
        if r.header.get("type") != type_name:
            problems.append(f"{r.path}: type is {r.header.get('type')!r}")
        if not r.id:
            problems.append(f"{r.path}: no id")
        if r.id in ids or r.id in others["ids"]:
            problems.append(f"{r.path}: duplicate id {r.id}")
        if r.slug in slugs or r.slug in others["slugs"]:
            problems.append(f"{r.path}: duplicate slug {r.slug}")
        ids.add(r.id)
        slugs.add(r.slug)
    return problems


def relocate(root, type_name, to):
    """Move every record of a type to the other encoding. Order: read, check, write the target,
    read it back and compare every hash, switch the declaration, and only then remove the source."""
    root = Path(root)
    conts = contracts(root)
    c = conts.get(type_name)
    if c is None:
        raise Refused(f"no type {type_name!r}")
    if type_name in ALWAYS_FILES:
        raise Refused(f"{type_name} records are always files: a reader needs them before any database")
    frm = c.get("storage") or "files"
    if frm == to:
        raise Refused(f"{type_name} is already stored as {to}")
    fs, ts = FileStore(root), TableStore(root)
    src = list(fs.records(c["collection"])) if frm == "files" else list(ts.records(type_name))
    others = {"ids": {r.id for r in ts.records() if r.header.get("type") != type_name},
              "slugs": {r.slug for r in ts.records() if r.header.get("type") != type_name}}
    problems = check(src, c, type_name, others)
    if problems:
        raise Refused("; ".join(problems[:5]))
    want = {r.id: r.hash(c) for r in src}
    if to == "table":
        with ts.con:
            for r in src:
                ts.insert(r, c)
            got = {r.id: r.hash(c) for r in ts.records(type_name)}
            if got != want:
                raise Refused("read-back differs; rolled back")  # the with-block rolls the rows back
        set_storage(root, type_name, "table")
        for r in src:
            fs.delete(r)
        ts.views(contracts(root))
    else:
        clash = [r.path for r in src if (root / r.path).exists()]
        if clash:                                   # check every destination before writing any
            raise Refused(f"already exist: {clash[:3]}")
        written = []
        for r in src:
            fs.write(r, c)
            written.append(r)
        got = {r.id: r.hash(c) for r in fs.records(c["collection"])}
        if got != want:
            for r in written:
                fs.delete(r)
            raise Refused("read-back differs; files removed")
        set_storage(root, type_name, "files")
        with ts.con:
            ts.con.execute("DELETE FROM records WHERE type = ?", (type_name,))
        ts.views(contracts(root))
    ts.con.close()
    return len(src)


# ---------------------------------------------------------------- one index over both encodings
class HybridVault(pkmedia.Vault):
    """The media prototype's vault, with table-stored records joined in. Everything above the
    record (links, backlinks, search, saved views, lint) runs unchanged."""

    def __init__(self, root):
        super().__init__(root)
        self.assets.pop(DB, None)  # the store itself is not an asset: PKF reserves its name

    def extra_records(self):
        if not (self.root / DB).exists():
            return []
        con = sqlite3.connect(f"file:{self.root / DB}?mode=ro", uri=True)
        try:
            rows = list(con.execute("SELECT header, body, path FROM records"))
        finally:
            con.close()
        out = []
        for h, b, p in rows:
            def s(v):
                return "true" if v is True else "false" if v is False else "" if v is None else str(v)
            fm = {k: ([s(x) for x in v] if isinstance(v, list) else s(v)) for k, v in pkcodec.from_json(h).items()}
            out.append(pk2.Rec(self.root / p, p, fm, b))
        return out


def apply(root, changes):
    """A changeset across both encodings: every base hash is checked before anything is written.
    changes: [(slug, header, body, base_hash)]."""
    root = Path(root)
    conts, V = contracts(root), HybridVault(root)
    ts = TableStore(root)
    plan = []
    for slug, header, body, base in changes:
        r = V.recs[slug]
        c = conts[r.type]
        cur = canonical(r.fm, r.body, c)
        if digest(cur) != base:
            ts.con.close()
            raise Refused(f"{slug} changed since it was read; nothing written")
        plan.append((r, c, Record(header, body, r.rel)))
    with ts.con:
        for r, c, new in plan:
            if c.get("storage") == "table":
                h = ordered(typed(new.header, c), c)
                ts.con.execute("UPDATE records SET header=?, body=?, hash=?, title=? WHERE id=?",
                               (pkcodec.to_json(h), new.body.strip("\n") + "\n", new.hash(c),
                                h.get("title"), h["id"]))
    for r, c, new in plan:
        if c.get("storage") != "table":
            FileStore(root).write(new, c)
    ts.con.close()
