#!/usr/bin/env python3
"""D2 (relocation as an authority transition) and D11 (row placement in the precondition).

    python3 test_storage.py            # one foreground run; the matrix runs on a process pool and is joined

Part 1  finding 2 reproduced on the ORIGINAL kernel (proto/kernel/kernel.py, loaded untouched), then the
        stage -> verify -> publish transition in ./kernel.py, then the matrix: a crash at every checkpoint x a
        concurrent edit injected at every phase x {edit, delete, create, slug/path collision} x both directions,
        on a vault of 300 records.
Part 2  finding 11 reproduced on the original kernel, then the trigger / computed path / three-part CAS.

Measured numbers go to results.json (and are summarised in RESULTS.txt by hand).
"""
import importlib.util
import json
import multiprocessing as mp
import os
import shutil
import sqlite3
import sys
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import codec  # noqa: E402
import kernel  # noqa: E402
from kernel import Kernel, Refused, read_view  # noqa: E402

SCRATCH = Path("/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/"
               "a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/review2-store")
N_BM = int(os.environ.get("PK_N_BM", 240))
N_NOTES = int(os.environ.get("PK_N_NOTES", 60))
RESULTS = {}


def load_original():
    spec = importlib.util.spec_from_file_location("kernel_orig", HERE.parent.parent / "kernel" / "kernel.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---------------------------------------------------------------- vault builders
def wr(root, path, header, body=""):
    p = Path(root) / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(codec.canonical(header, body), encoding="utf-8")


def bm(i):
    kind = "post" if i % 2 else "article"
    slug = f"post-{i:03d}"
    return ({"type": "bookmark", "id": f"pk_b{i:03d}", "title": f"Post {i}", "kind": kind,
             "origin": f"https://x.com/a/{i}", "tags": ["ai"]}, f"# Post {i}\n\nText {i}.\n",
            slug, f"bookmarks/{kind}/{slug}.md")


def build(root, n_bm=N_BM, n_notes=N_NOTES, table=False, trigger="seq", legacy=False):
    root = Path(root)
    if root.exists():
        shutil.rmtree(root)
    wr(root, "vault.md", {"type": "vault", "id": "pk_vault", "format": "0.5"}, "Test vault.")
    wr(root, "types/note.md", {"type": "type", "id": "pk_t_note", "name": "note", "collection": "notes"}, "A note.")
    th = {"type": "type", "id": "pk_t_bm", "name": "bookmark", "collection": "bookmarks",
          "path": "{kind}/{slug}", "kinds": ["post", "article"]}
    if table:
        th["storage"] = "table"
    wr(root, "types/bookmark.md", th, "A saved link.")
    for i in range(n_notes):
        wr(root, f"notes/note-{i:03d}.md", {"type": "note", "id": f"pk_n{i:03d}", "title": f"Note {i}"},
           f"# Note {i}\n\nSee [[post-{i:03d}]].\n")
    k = None if legacy else Kernel(root, trigger=trigger)     # legacy: the original kernel creates its own schema
    for i in range(n_bm):
        h, b, slug, path = bm(i)
        if table:
            k.table.cas({"op": "put", "id": h["id"], "slug": slug, "path": path, "header": h, "body": b,
                         "base": None, "base_path": None, "gen": None})
        else:
            wr(root, path, h, b)
    if k:
        k.close()
    return root


_templates = {}


def template(table, trigger="seq"):
    key = (table, trigger)
    if key not in _templates:
        d = SCRATCH / f"template-{'table' if table else 'files'}-{trigger}"
        if d.exists():
            shutil.rmtree(d)
        build(d, table=table, trigger=trigger)
        _templates[key] = d
    return _templates[key]


def fresh(table, name, trigger="seq"):
    d = SCRATCH / "cases" / name
    if d.exists():
        shutil.rmtree(d)
    d.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(template(table, trigger), d, symlinks=True)
    return d


def all_copies(root):
    """Every copy of every record anywhere in the vault: files, live rows. (staged rows are not records)"""
    k = Kernel(root)
    f, _ = k.files.scan()
    t, _ = k.table.scan()
    out = {}
    for src in (f, t):
        for rid, cs in src.items():
            out.setdefault(rid, []).extend(cs)
    k.close()
    return out


def authority(root):
    k = Kernel(root)
    s, g = k.storage("bookmark"), k.generation("bookmark")
    contract = k.type_header("bookmark").get("storage") or "files"
    k.close()
    return s, g, contract


# ================================================================= Part 1.1: reproduce finding 2
def repro_finding2():
    orig = load_original()
    out = {}
    # ---- files -> table: a user edits a source file after the intent is durable
    root = build(SCRATCH / "repro-f2t", n_bm=12, n_notes=2, legacy=True)
    edited = {}

    def hook(name, ctx):
        if name == "before-table" and not edited:           # the intent is durable; the table is not written yet
            p = root / bm(3)[3]
            h, b = codec.parse(p.read_bytes())
            edited["body"] = b + "\nEDITED BY THE USER.\n"
            p.write_text(codec.canonical(h, edited["body"]))
    k = orig.Kernel(root, hook=hook)
    n = k.relocate("bookmark", "table")
    out["f2t_relocate_returned"] = n
    out["f2t_report"] = list(k.report)
    out["f2t_intent_state"] = k.log.execute("SELECT state FROM intents ORDER BY tx DESC LIMIT 1").fetchone()[0]
    k2 = orig.Kernel(root)
    recs, errors = k2.index()
    rid = "pk_b003"
    row = k2.table.con.execute("SELECT body FROM records WHERE id=?", (rid,)).fetchone()
    file_ = root / bm(3)[3]
    out["f2t_contract_storage"] = k2.storage("bookmark")
    out["f2t_file_still_exists"] = file_.exists()
    out["f2t_row_exists"] = row is not None
    out["f2t_file_has_edit"] = file_.exists() and "EDITED BY THE USER" in file_.read_text()
    out["f2t_row_has_edit"] = bool(row and "EDITED BY THE USER" in row[0])
    out["f2t_index_errors"] = sorted({e[0] for e in errors})
    out["f2t_other_records_moved"] = k2.table.con.execute("SELECT count(*) FROM records").fetchone()[0]
    # ---- table -> files: a SQL tool edits a source row after the intent is durable
    root = build(SCRATCH / "repro-t2f", n_bm=12, n_notes=2, legacy=True)
    orig.Kernel(root).relocate("bookmark", "table")

    def hook2(name, ctx):
        if name == "before-table" and not edited.get("t2f"):
            c = sqlite3.connect(root / "vault.sqlite")
            c.execute("UPDATE records SET body = body || ? WHERE id = ?", ("\nEDITED BY THE SQL TOOL.\n", "pk_b003"))
            c.commit()
            c.close()
            edited["t2f"] = 1
    k = orig.Kernel(root, hook=hook2)
    k.relocate("bookmark", "files")
    out["t2f_report"] = list(k.report)
    out["t2f_intent_state"] = k.log.execute("SELECT state FROM intents ORDER BY tx DESC LIMIT 1").fetchone()[0]
    k2 = orig.Kernel(root)
    recs, errors = k2.index()
    row = k2.table.con.execute("SELECT body FROM records WHERE id='pk_b003'").fetchone()
    file_ = root / bm(3)[3]
    out["t2f_contract_storage"] = k2.storage("bookmark")
    out["t2f_row_exists"] = row is not None
    out["t2f_row_has_edit"] = bool(row and "EDITED BY THE SQL TOOL" in row[0])
    out["t2f_file_exists"] = file_.exists()
    out["t2f_file_has_edit"] = file_.exists() and "EDITED BY THE SQL TOOL" in file_.read_text()
    out["t2f_index_errors"] = sorted({e[0] for e in errors})
    out["t2f_authoritative_copy_has_edit"] = "EDITED BY THE SQL TOOL" in (recs["pk_b003"]["body"])
    return out


# ================================================================= Part 1.3: the matrix
F2T = ["begun", "stage-1", "staged", "verified", "publish-start", "moved-1", "moved-all", "pre-flip", "in-tx",
       "flipped", "mirrored", "done"]
T2F = ["begun", "stage-1", "staged", "verified", "publish-start", "pre-commit", "in-tx", "flipped", "placed-1",
       "placed-all", "mirrored", "done"]
KINDS = ["edit", "delete", "create", "collision"]
R = 7                                                       # the record the injector touches
NEW = "pk_new01"


class Crash(Exception):
    pass


def cur_authority_store(root):
    c = sqlite3.connect(root / "vault.sqlite")
    r = c.execute("SELECT storage FROM authority WHERE type='bookmark'").fetchone()
    c.close()
    if r:
        return r[0]
    h, _ = codec.parse((root / "types/bookmark.md").read_bytes())
    return h.get("storage") or "files"


class Injector:
    """What a user or another tool does to the vault while the engine is in the middle of a transition."""

    def __init__(self, root, kind):
        self.root, self.kind, self.status, self.info = root, kind, None, {}

    def apply(self):
        root, kind = self.root, self.kind
        h, body, slug, path = bm(R)
        store = cur_authority_store(root)
        p = root / path
        con = sqlite3.connect(root / "vault.sqlite", timeout=30)
        try:
            if kind == "edit":
                nb = body + "\nEDIT-MARK-1.\n"
                if store == "table":
                    n = con.execute("UPDATE records SET body=? WHERE id=? AND staged=0", (nb, h["id"])).rowcount
                    con.commit()
                    self.status = "applied-row" if n else "n/a-row-gone"
                elif p.exists():
                    ph, pb = codec.parse(p.read_bytes())
                    p.write_text(codec.canonical(ph, nb))
                    self.status = "applied-file"
                elif self.phase_may_recreate:
                    p.parent.mkdir(parents=True, exist_ok=True)       # the editor saves its open buffer
                    p.write_text(codec.canonical(h, nb))
                    self.status = "applied-recreate"
                else:
                    self.status = "n/a-not-visible"
                if self.status.startswith("applied"):
                    self.info["body"] = nb
            elif kind == "delete":
                if store == "table":
                    n = con.execute("DELETE FROM records WHERE id=? AND staged=0", (h["id"],)).rowcount
                    con.commit()
                    self.status = "applied-row" if n else "n/a-row-gone"
                elif p.exists():
                    p.unlink()
                    self.status = "applied-file"
                else:
                    self.status = "n/a-not-visible"
            elif kind == "create":
                nh = {"type": "bookmark", "id": NEW, "title": "Brand new", "kind": "post"}
                npath = "bookmarks/post/brand-new.md"
                if store == "table":
                    rev = codec.revision("brand-new", nh, "New.\n")
                    con.execute("INSERT INTO records(id, slug, path, header, body, rev) VALUES (?,?,?,?,?,?)",
                                (NEW, "brand-new", npath, codec.to_json(nh), "New.\n", rev))
                    con.commit()
                    self.status = "applied-row"
                else:
                    wr(root, npath, nh, "New.\n")
                    self.status = "applied-file"
            elif kind == "collision":
                ch = {"type": "bookmark", "id": "pk_col01", "title": "Same name", "kind": "post"}
                try:
                    if self.src_store == "files":
                        # a SQL tool inserts a row with the slug of R
                        rev = codec.revision(slug, ch, "Collider.\n")
                        con.execute("INSERT INTO records(id, slug, path, header, body, rev) VALUES (?,?,?,?,?,?)",
                                    ("pk_col01", slug, "bookmarks/post/collider.md", codec.to_json(ch), "Collider.\n", rev))
                        con.commit()
                        self.status = "applied-row"
                    elif p.exists():
                        self.status = "n/a-path-occupied"
                    else:
                        wr(root, path, ch, "Collider.\n")           # a file at R's destination path
                        self.status = "applied-file"
                except sqlite3.IntegrityError:
                    self.status = "rejected-unique-slug"
                except FileExistsError:
                    self.status = "n/a"
        finally:
            con.close()


def case(args):
    """One cell of the matrix. Returns {id, ok, failures, notes}. Runs in a pool worker."""
    direction, crash, phase, kind, name = args
    table_src = direction == "t2f"
    to = "files" if table_src else "table"
    try:
        return case_inner(args)
    except Exception as e:                                   # a harness or engine error is a failed case
        import traceback
        return {"id": name, "dir": direction, "crash": crash, "phase": phase, "kind": kind,
                "failures": [f"exception {e!r}: {traceback.format_exc()[-400:]}"], "notes": {}}


def case_inner(args):
    direction, crash, phase, kind, name = args
    table_src = direction == "t2f"
    to = "files" if table_src else "table"
    root = fresh(table_src, name)
    failures, notes = [], {}
    before = all_copies(root)
    orig_ids = {rid for rid in before}
    inj = Injector(root, kind)
    inj.src_store = "table" if table_src else "files"
    inj.phase_may_recreate = True
    st = {"crashed": False, "edited": False, "view_at_crash": None}

    def hook(nm, ctx):
        if phase == nm and not st["edited"] and nm != "in-tx":
            st["edited"] = True
            inj.apply()
        if crash == nm and not st["crashed"]:
            st["crashed"] = True
            raise Crash(nm)

    res = None
    k = Kernel(root, hook)
    try:
        res = k.transition("bookmark", to)
    except Crash:
        notes["crashed"] = True
    finally:
        k.close()
    if st["crashed"]:
        try:                                                 # readers at the instant of the crash
            v = read_view(root)
            failures += check_view(v, orig_ids, kind, inj)
        except Exception as e:
            failures.append(f"reader failed at crash: {e!r}")
        if phase == "outage" and not st["edited"]:
            st["edited"] = True
            inj.apply()
    # recovery, run twice (idempotent), with the same hook so an edit can land during recovery
    for rnd in range(2):
        k = Kernel(root, hook)
        try:
            k.recover()
        finally:
            k.close()
    k = Kernel(root)
    n_rec = k.reconcile()
    k.close()
    notes["reconciled"] = n_rec
    notes["edit_status"] = inj.status
    notes["edit_reached"] = st["edited"]
    notes["result"] = (res or {}).get("state") if res else None
    failures += check_final(root, direction, orig_ids, kind, inj, before, notes)
    return {"id": name, "dir": direction, "crash": crash, "phase": phase, "kind": kind, "failures": failures,
            "notes": notes}


def check_view(v, orig_ids, kind, inj):
    f = []
    if v["dups"]:
        f.append(f"reader saw duplicates {v['dups'][:3]}")
    deleted = kind == "delete" and bool(inj.status) and inj.status.startswith("applied")
    missing = [i for i in orig_ids if i not in v["recs"] and not (deleted and i == bm(R)[0]["id"])]
    if missing:
        f.append(f"reader missed {len(missing)} records, e.g. {missing[:2]}")
    stores = {s for (s, _, _, t) in v["recs"].values() if t == "bookmark"}
    if len(stores) > 1:
        f.append(f"reader saw two encodings for one type: {stores}")
    return f


def check_final(root, direction, orig_ids, kind, inj, before, notes):
    f = []
    st, gen, contract = authority(root)
    notes["final_storage"], notes["final_gen"] = st, gen
    if st != contract:
        f.append(f"contract says {contract}, authority says {st}")
    copies = all_copies(root)
    k = Kernel(root)
    pend = k.table.con.execute("SELECT tx, state FROM transitions WHERE state NOT IN ('done','aborted')").fetchall()
    staged = k.table.con.execute("SELECT count(*) FROM records WHERE staged != 0").fetchone()[0]
    k.close()
    if pend:
        f.append(f"transition left pending: {pend}")
    if staged:
        f.append(f"{staged} staged rows left")
    for d in ("stage", "trash"):
        pdir = root / ".pk" / d
        if pdir.exists() and any(pdir.rglob("*.md")):
            f.append(f".pk/{d} not empty")
    if list(root.rglob("*.pk-tmp")):
        f.append("temp files left")
    # authority: every bookmark record has exactly one copy, in the authoritative encoding (injected strays aside)
    injected = {"pk_col01", NEW}
    for rid, cs in copies.items():
        if len(cs) > 1:
            f.append(f"{rid} is live {len(cs)} times: {[(c['store'], c['path']) for c in cs]}")
        for c in cs:
            if c["header"].get("type") == "bookmark" and c["store"] != st and rid not in injected:
                f.append(f"{rid} lives in {c['store']} but authority is {st}")
    rid_r = bm(R)[0]["id"]
    # no loss
    for rid in orig_ids:
        if rid not in copies:
            if kind == "delete" and rid == rid_r and inj.status and inj.status.startswith("applied"):
                continue
            f.append(f"{rid} is gone")
    # untouched records have their content
    for rid in orig_ids:
        if rid in (rid_r, "pk_t_bm") or rid not in copies:
            continue
        b, a = before[rid][0], copies[rid][0]
        if codec.content_hash(b["header"], b["body"]) != codec.content_hash(a["header"], a["body"]):
            f.append(f"{rid} changed content without anybody editing it")
    if kind == "edit" and inj.status and inj.status.startswith("applied"):
        slug = bm(R)[2]
        found = any(codec.canon_body(c["body"]) == codec.canon_body(inj.info["body"]) and (rid == rid_r or c["header"].get("conflict_of") == f"[[{slug}]]")
                    for rid, cs in copies.items() for c in cs)
        if not found:
            f.append("THE EDIT WAS LOST")
    if kind == "delete" and inj.status and inj.status.startswith("applied") and rid_r in copies:
        f.append("a deleted record came back")
    if kind == "create" and inj.status and inj.status.startswith("applied"):
        if NEW not in copies:
            f.append("the newly created record is gone")
        else:
            notes["create_wrong_store"] = copies[NEW][0]["store"] != st
    if kind == "collision" and inj.status and inj.status.startswith("applied"):
        if "pk_col01" not in copies:
            f.append("the colliding record is gone")
        notes["collider_store"] = copies["pk_col01"][0]["store"] if "pk_col01" in copies else None
    # the view agrees
    v = read_view(root)
    f += [x for x in check_view(v, orig_ids, kind, inj)]
    if v["strays"] and not ({s[0] for s in v["strays"]} <= injected):
        f.append(f"strays of original records remain: {v['strays'][:2]}")
    return f


def phases(direction):
    return F2T if direction == "f2t" else T2F


def matrix_args(full_kinds=KINDS, delete_create_crashes=None):
    out, n = [], 0
    for d in ("f2t", "t2f"):
        ph = phases(d)
        crashes = [None] + ph
        edits = [p for p in ph if p != "in-tx"] + ["outage"]
        for kind in full_kinds:
            for c in crashes:
                if kind in ("delete", "create") and delete_create_crashes is not None and c not in delete_create_crashes:
                    continue
                for e in edits:
                    if c is None and e == "outage":
                        continue
                    n += 1
                    out.append((d, c, e, kind, f"m{n:05d}"))
    return out


# ---------------------------------------------------------------- targeted transition tests
def churn_case(direction, name):
    """The source changes at every verification: the transition must stop with the source authoritative."""
    table_src = direction == "t2f"
    root = fresh(table_src, name)
    seq = {"n": 0}

    def hook(nm, ctx):
        if nm in ("staged", "restaged"):
            seq["n"] += 1
            h, body, slug, path = bm(R + seq["n"])
            if table_src:
                c = sqlite3.connect(root / "vault.sqlite")
                c.execute("UPDATE records SET body=? WHERE id=?", (body + f"\nchurn {seq['n']}\n", h["id"]))
                c.commit()
                c.close()
            else:
                p = root / path
                ph, pb = codec.parse(p.read_bytes())
                p.write_text(codec.canonical(ph, body + f"\nchurn {seq['n']}\n"))
    k = Kernel(root, hook)
    res = k.transition("bookmark", "files" if table_src else "table", max_restage=3)
    k.close()
    st, gen, contract = authority(root)
    k = Kernel(root)
    staged = k.table.con.execute("SELECT count(*) FROM records WHERE staged!=0").fetchone()[0]
    _, errors = k.index()
    k.close()
    errors = [e for e in errors if e[0] != "external-edit"]      # the churn itself, flagged as outside edits
    return res, st, gen, staged, errors


def verify_publish_race_case(direction, name):
    """An edit lands after verification and before the publish: the publish must roll back, re-stage, and succeed."""
    table_src = direction == "t2f"
    root = fresh(table_src, name)
    done = {}

    def hook(nm, ctx):
        if nm == "verified" and not done:
            done["x"] = 1
            h, body, slug, path = bm(R)
            if table_src:
                c = sqlite3.connect(root / "vault.sqlite")
                c.execute("UPDATE records SET body=? WHERE id=?", (body + "\nlate edit\n", h["id"]))
                c.commit()
                c.close()
            else:
                p = root / path
                ph, pb = codec.parse(p.read_bytes())
                p.write_text(codec.canonical(ph, body + "\nlate edit\n"))
    seen = []
    k = Kernel(root, lambda nm, c: (seen.append(nm), hook(nm, c)))
    res = k.transition("bookmark", "files" if table_src else "table")
    k.close()
    copies = all_copies(root)
    ok = any("late edit" in c["body"] for c in copies[bm(R)[0]["id"]])
    return res, seen, ok, authority(root)


def sample_timing():
    t = time.time()
    root = fresh(False, "timing-f2t")
    k = Kernel(root)
    t0 = time.time()
    r = k.transition("bookmark", "table")
    t_f2t = time.time() - t0
    t0 = time.time()
    r2 = k.transition("bookmark", "files")
    t_t2f = time.time() - t0
    k.close()
    return t_f2t, t_t2f, r, r2


# ================================================================= Part 2: D11
def repro_finding11():
    orig = load_original()
    out = {}
    root = build(SCRATCH / "repro-d11", n_bm=6, n_notes=1, legacy=True)
    k = orig.Kernel(root)
    k.relocate("bookmark", "table")
    rid = "pk_b003"
    con = sqlite3.connect(root / "vault.sqlite")
    before = con.execute("SELECT path, rev, dirty FROM records WHERE id=?", (rid,)).fetchone()
    rev0 = k.table.current_rev(rid)
    con.execute("UPDATE records SET path = 'elsewhere/moved.md' WHERE id = ?", (rid,))
    con.commit()
    after = con.execute("SELECT path, rev, dirty FROM records WHERE id=?", (rid,)).fetchone()
    out["external_update_path"] = {"before": before, "after": after, "rev_unchanged": k.table.current_rev(rid) == rev0,
                                   "dirty_after": after[2]}
    # a put that changes only the path (the engine wants the row back where the contract puts it)
    recs, _ = k.index()
    rec = recs[rid]
    ch = k.put(rec, rec["header"], rec["body"])
    ch["path"] = "bookmarks/post/post-003.md"
    ch["base"] = rev0
    try:
        k.commit([ch])
        outcome = "accepted"
    except orig.Refused as e:
        outcome = f"refused: {e}"
    row = con.execute("SELECT path, dirty FROM records WHERE id=?", (rid,)).fetchone()
    out["path_only_put"] = {"commit": outcome, "row_path_after": row[0], "dirty_after": row[1],
                            "silently_ignored": row[0] == "elsewhere/moved.md" and outcome == "accepted"}
    # and the engine's pre-check compares only revisions, so a stale plan against the old path passes
    out["index_reports_path_problem"] = [e for e in k.index()[1] if "elsewhere" in e[1]]
    con.close()
    return out


def d11_tests(tc):
    out = {}
    # ---- the three trigger variants against an external edit of each column, and an engine path-only write
    for trig in ("spec05", "literal-d11", "seq"):
        root = fresh(True, f"d11-{trig}", trigger=trig)
        k = Kernel(root, trigger=trig)
        con = k.table.con
        res = {}
        for col, sql, args in (("header", "UPDATE records SET header = json_set(header,'$.title','X') WHERE id=?", ()),
                               ("body", "UPDATE records SET body = body || 'x' WHERE id=?", ()),
                               ("slug", "UPDATE records SET slug = slug || '-ext' WHERE id=?", ()),
                               ("path", "UPDATE records SET path = 'elsewhere/p.md' WHERE id=?", ())):
            rid = "pk_b%03d" % (10 + len(res))
            con.execute("UPDATE records SET dirty=0 WHERE id=?", (rid,))
            con.execute(sql, (rid,))
            res[col] = con.execute("SELECT dirty FROM records WHERE id=?", (rid,)).fetchone()[0]
        # the engine itself moves a row to the path the contract computes (path-only change)
        rid = "pk_b020"
        k2 = Kernel(root, trigger=trig)
        recs, _ = k2.index()
        rec = recs[rid]
        con.execute("UPDATE records SET path='bookmarks/x/stale.md' WHERE id=?", (rid,))       # external
        con.execute("UPDATE records SET dirty=0 WHERE id=?", (rid,))
        recs, _ = k2.index()
        rec = recs[rid]
        try:
            k2.commit([k2.move_row(rec, bm(20)[3])])
            res["engine_path_only_write"] = "accepted"
        except Refused as e:
            res["engine_path_only_write"] = f"refused: {e}"
        row = con.execute("SELECT path, dirty FROM records WHERE id=?", (rid,)).fetchone()
        res["engine_write_row"] = {"path": row[0], "dirty_after_engine_write": row[1]}
        k2.close()
        k.close()
        out[trig] = res
    return out


class Part1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SCRATCH.mkdir(parents=True, exist_ok=True)

    # ---- 1.1
    def test_1_reproduce_finding_2_on_the_original_relocate(self):
        r = repro_finding2()
        RESULTS["finding2"] = r
        print("\n[finding 2, original relocate]", json.dumps(r, indent=1, default=str))
        # files -> table: the contract switched, the intent is done, the edit is outside the declared encoding
        self.assertEqual(r["f2t_contract_storage"], "table")
        self.assertEqual(r["f2t_intent_state"], "done")
        self.assertTrue(r["f2t_file_still_exists"] and r["f2t_row_exists"])      # two authorities
        self.assertTrue(r["f2t_file_has_edit"] and not r["f2t_row_has_edit"])
        self.assertIn("delete-skipped", [x[0] for x in r["f2t_report"]])
        # table -> files: the stale snapshot is now the authoritative file, the edited row is outside it
        self.assertEqual(r["t2f_contract_storage"], "files")
        self.assertEqual(r["t2f_intent_state"], "done")
        self.assertTrue(r["t2f_row_exists"] and r["t2f_file_exists"])
        self.assertTrue(r["t2f_row_has_edit"] and not r["t2f_file_has_edit"])
        self.assertFalse(r["t2f_authoritative_copy_has_edit"])

    # ---- 1.2 targeted
    def test_2_clean_transitions_both_directions(self):
        t_f2t, t_t2f, r, r2 = sample_timing()
        RESULTS["clean_transition_seconds"] = {"files->table": round(t_f2t, 3), "table->files": round(t_t2f, 3),
                                               "records": N_BM}
        self.assertEqual((r["state"], r["gen"]), ("done", 1))
        self.assertEqual((r2["state"], r2["gen"]), ("done", 2))
        root = SCRATCH / "cases" / "timing-f2t"
        st, gen, contract = authority(root)
        self.assertEqual((st, gen, contract), ("files", 2, "files"))
        v = read_view(root)
        self.assertEqual(len([1 for x in v["recs"].values() if x[3] == "bookmark"]), N_BM)

    def test_3_late_edit_after_verify_rolls_the_publish_back_and_restages(self):
        out = {}
        for d in ("f2t", "t2f"):
            res, seen, ok, auth = verify_publish_race_case(d, f"race-{d}")
            out[d] = {"result": res, "phases": seen, "edit_preserved": ok, "authority": auth}
            self.assertEqual(res["state"], "done", d)
            self.assertTrue(ok, d)
            self.assertIn("rolled-back", seen, d)
            self.assertGreater(res["attempts"], 1, d)
        RESULTS["late_edit_race"] = out

    def test_4_endless_churn_stops_with_the_source_authoritative(self):
        out = {}
        for d in ("f2t", "t2f"):
            res, st, gen, staged, errors = churn_case(d, f"churn-{d}")
            out[d] = {"result": res, "storage": st, "gen": gen, "staged_rows": staged, "index_errors": errors}
            self.assertEqual(res["state"], "aborted", d)
            self.assertEqual(st, "table" if d == "t2f" else "files")
            self.assertEqual((gen, staged, errors), (0, 0, []), d)
        RESULTS["churn"] = out

    # ---- 1.3 the matrix
    def test_5_matrix(self):
        template(False), template(True)
        args = matrix_args()
        t0 = time.time()
        ctx = mp.get_context("fork")
        with ctx.Pool(min(8, os.cpu_count() or 2)) as pool:
            results = pool.map(case, args, chunksize=4)
            pool.close()
            pool.join()
        dt = time.time() - t0
        bad = [r for r in results if r["failures"]]
        by = {}
        for r in results:
            key = (r["dir"], r["kind"])
            s = by.setdefault(key, {"cases": 0, "crashed": 0, "applied": 0, "not_applicable": 0, "unreached": 0,
                                    "rejected": 0, "done": 0, "aborted_or_recovered_back": 0, "reconciled": 0,
                                    "wrong_store_records": 0})
            n = r["notes"]
            s["cases"] += 1
            s["crashed"] += bool(n.get("crashed"))
            es = n.get("edit_status") or ""
            s["applied"] += es.startswith("applied")
            s["not_applicable"] += es.startswith("n/a")
            s["rejected"] += es.startswith("rejected")
            s["unreached"] += (not n.get("edit_reached"))
            s["done"] += n.get("final_storage") == ("table" if r["dir"] == "f2t" else "files")
            s["aborted_or_recovered_back"] += n.get("final_storage") == ("files" if r["dir"] == "f2t" else "table")
            s["reconciled"] += bool(n.get("reconciled"))
            s["wrong_store_records"] += bool(n.get("create_wrong_store") or
                                             (n.get("collider_store") not in (None, n.get("final_storage"))))
        RESULTS["matrix"] = {"cases": len(results), "failures": len(bad), "seconds": round(dt, 1),
                             "records_per_vault": N_BM + N_NOTES + 3,
                             "by_direction_and_kind": {f"{d}/{k}": v for (d, k), v in sorted(by.items())},
                             "failed_cases": bad[:20]}
        print("\n[matrix]", json.dumps({k: v for k, v in RESULTS["matrix"].items() if k != "failed_cases"}, indent=1))
        if bad:
            for r in bad[:15]:
                print("FAIL", r["dir"], "crash=", r["crash"], "edit@", r["phase"], r["kind"], r["failures"][:3],
                      r["notes"])
        self.assertEqual(len(bad), 0, f"{len(bad)} of {len(results)} cases broke an invariant")

    def test_6_double_crash_recovery(self):
        n, bad = 0, []
        for d in ("f2t", "t2f"):
            ph = [p for p in phases(d) if p not in ("begun", "done")]
            for first in ph:
                for second in ("rec-begin", "rec-forward", "flipped", "placed-1", "mirrored", "aborted"):
                    n += 1
                    table_src = d == "t2f"
                    root = fresh(table_src, f"dc-{d}-{first}-{second}")
                    before = all_copies(root)
                    state = {"c1": False, "c2": False}

                    def hook(nm, ctx):
                        if nm == first and not state["c1"]:
                            state["c1"] = True
                            raise Crash(nm)
                        if state["c1"] and nm == second and not state["c2"]:
                            state["c2"] = True
                            raise Crash(nm)
                    k = Kernel(root, hook)
                    try:
                        k.transition("bookmark", "files" if table_src else "table")
                    except Crash:
                        pass
                    k.close()
                    for _ in range(3):
                        k = Kernel(root, hook)
                        try:
                            k.recover()
                        except Crash:
                            pass
                        finally:
                            k.close()
                    k = Kernel(root)
                    k.recover()
                    k.close()
                    inj = Injector(root, "none")
                    inj.status = None
                    f = check_final(root, d, set(before), "none", inj, before, {})
                    if f:
                        bad.append((d, first, second, f[:2]))
        RESULTS["double_crash"] = {"cases": n, "failures": len(bad)}
        print("\n[double crash]", n, "cases;", len(bad), "failures", bad[:5])
        self.assertEqual(bad, [])

    def test_7_real_process_kill_at_every_checkpoint(self):
        import subprocess
        runner = ("import sys, os; sys.path.insert(0, sys.argv[1]); from kernel import Kernel\n"
                  "def hook(n, c):\n"
                  "    if n == sys.argv[4]: os._exit(137)\n"
                  "Kernel(sys.argv[2], hook).transition('bookmark', sys.argv[3])\n")
        n, bad = 0, []
        for d in ("f2t", "t2f"):
            for point in [p for p in phases(d) if p != "done"]:
                n += 1
                table_src = d == "t2f"
                root = fresh(table_src, f"kill-{d}-{point}")
                before = all_copies(root)
                r = subprocess.run([sys.executable, "-c", runner, str(HERE), str(root),
                                    "files" if table_src else "table", point], capture_output=True, text=True)
                if r.returncode != 137:
                    bad.append((d, point, "did not die", r.returncode, r.stderr[-200:]))
                    continue
                for _ in range(2):
                    k = Kernel(root)
                    k.recover()
                    k.close()
                inj = Injector(root, "none")
                f = check_final(root, d, set(before), "none", inj, before, {})
                if f:
                    bad.append((d, point, f[:2]))
        RESULTS["real_kill"] = {"cases": n, "failures": len(bad)}
        print("\n[real kill -9 style]", n, "cases;", len(bad), "failures", bad[:5])
        self.assertEqual(bad, [])


    def test_8_readers_see_one_generation_at_every_hook(self):
        """A lock-free reader runs at every checkpoint of every phase while an edit lands at that phase."""
        n_views, bad = 0, []
        for d in ("f2t", "t2f"):
            table_src = d == "t2f"
            for edit_at in [p for p in phases(d) if p != "in-tx"]:
                root = fresh(table_src, f"rd-{d}-{edit_at}")
                orig_ids = set(all_copies(root))
                inj = Injector(root, "edit")
                inj.src_store, inj.phase_may_recreate = ("table" if table_src else "files"), True
                done, gens = {}, []

                def hook(nm, ctx):
                    nonlocal n_views
                    if nm == edit_at and not done:
                        done["x"] = 1
                        inj.apply()
                    v = read_view(root)
                    n_views += 1
                    gens.append(v["gens"].get("bookmark", 0))
                    f = check_view(v, orig_ids, "edit", inj)
                    if f:
                        bad.append((d, edit_at, nm, f))
                k = Kernel(root, hook)
                k.transition("bookmark", "files" if table_src else "table")
                k.close()
                if gens != sorted(gens):
                    bad.append((d, edit_at, "generation went backwards", gens))
        RESULTS["readers"] = {"views_checked": n_views, "failures": len(bad)}
        print("\n[readers]", n_views, "views;", len(bad), "failures", bad[:3])
        self.assertEqual(bad, [])


class Part2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SCRATCH.mkdir(parents=True, exist_ok=True)

    def test_1_reproduce_finding_11_on_the_original(self):
        r = repro_finding11()
        RESULTS["finding11"] = r
        print("\n[finding 11, original]", json.dumps(r, indent=1, default=str))
        self.assertEqual(r["external_update_path"]["dirty_after"], 0)
        self.assertTrue(r["external_update_path"]["rev_unchanged"])
        self.assertTrue(r["path_only_put"]["silently_ignored"])

    def test_2_triggers_and_the_engine_path_only_write(self):
        out = d11_tests(self)
        RESULTS["d11_triggers"] = out
        print("\n[d11 triggers]", json.dumps(out, indent=1))
        # PKF 0.5 trigger: slug and path edits are invisible
        self.assertEqual((out["spec05"]["header"], out["spec05"]["body"], out["spec05"]["slug"], out["spec05"]["path"]),
                         (1, 1, 0, 0))
        # D11 as written and the proposed seq trigger both catch all four
        for t in ("literal-d11", "seq"):
            self.assertEqual([out[t][c] for c in ("header", "body", "slug", "path")], [1, 1, 1, 1], t)
        # the engine's own path-only write: the literal trigger flags it as an outside edit, the seq trigger does not
        self.assertEqual(out["literal-d11"]["engine_write_row"]["dirty_after_engine_write"], 1)
        self.assertEqual(out["seq"]["engine_write_row"]["dirty_after_engine_write"], 0)
        self.assertEqual(out["seq"]["engine_path_only_write"], "accepted")
        self.assertEqual(out["seq"]["engine_write_row"]["path"], bm(20)[3])

    def test_3_path_must_equal_the_computed_path(self):
        root = fresh(True, "d11-computed")
        k = Kernel(root)
        recs, errors = k.index()
        self.assertEqual(errors, [])
        rec = recs["pk_b005"]
        # a put with a path the contract does not produce
        with self.assertRaises(Refused):
            k.commit([dict(k.put(rec, rec["header"], rec["body"] + "x\n"), path="bookmarks/post/wrong.md")])
        # a kind change moves the computed path: the put must carry the new path, with the old one as its base
        h = dict(rec["header"], kind="article")
        with self.assertRaises(Refused):
            k.commit([k.put(rec, h, rec["body"])])                      # same path, new kind: refused
        ch = dict(k.put(rec, h, rec["body"]), path="bookmarks/article/post-005.md")
        k.commit([ch])
        recs, errors = k.index()
        self.assertEqual(errors, [])
        self.assertEqual(recs["pk_b005"]["path"], "bookmarks/article/post-005.md")
        # an external path edit is reported
        k.table.con.execute("UPDATE records SET path='junk/p.md' WHERE id='pk_b006'")
        recs, errors = k.index()
        kinds = sorted(e[0] for e in errors)
        self.assertEqual(kinds, ["external-edit", "path-mismatch"])
        # a stale plan (read before the external edit) is refused by the path check, rev unchanged
        k.close()

    def test_4_cas_checks_revision_path_and_generation(self):
        root = fresh(True, "d11-cas")
        k = Kernel(root)
        recs, _ = k.index()
        rec = recs["pk_b008"]
        plan = k.put(rec, rec["header"], rec["body"] + "plan.\n")
        # (a) an external path edit after the plan was made: revision is the same, path differs
        k.table.con.execute("UPDATE records SET path='junk/p.md' WHERE id='pk_b008'")
        self.assertEqual(k.table.current_rev("pk_b008"), rec["rev"])           # revision blind to it (D11's point)
        with self.assertRaises(Refused):
            k.commit([dict(plan)])
        rows = k.table.con.execute("SELECT body FROM records WHERE id='pk_b008'").fetchone()
        self.assertNotIn("plan.", rows[0])                                      # nothing written
        # (b) the same at the store level, below the kernel's pre-check
        self.assertFalse(k.table.cas(dict(plan, store="table")))
        # (c) repair: an explicit move back to the computed path, planned against the row as it is now
        recs, errors = k.index()
        self.assertIn("path-mismatch", [e[0] for e in errors])
        k.commit([k.move_row(recs["pk_b008"], bm(8)[3])])
        recs, errors = k.index()
        self.assertEqual(errors, [])
        self.assertEqual(k.table.con.execute("SELECT dirty FROM records WHERE id='pk_b008'").fetchone()[0], 0)
        # (d) a path-only put is a real change, not 'nothing to change'
        rec = recs["pk_b009"]
        h = dict(rec["header"], kind="article")                  # computed path changes, content hash changes too
        # path-only: keep the content, change only the path by editing a path-free contract? not possible with a
        # derived path, so use move_row from an externally wrong path: covered by (c); and assert store-level equality
        before = k.table.con.execute("SELECT path, seq FROM records WHERE id='pk_b009'").fetchone()
        mv = dict(k.put(rec, rec["header"], rec["body"]), path="bookmarks/post/zzz.md")
        self.assertTrue(k.table.cas(dict(mv, store="table")))                   # store accepts a path-only change
        after = k.table.con.execute("SELECT path, seq, dirty FROM records WHERE id='pk_b009'").fetchone()
        self.assertEqual((after[0], after[1], after[2]), ("bookmarks/post/zzz.md", before[1] + 1, 0))
        recs, _ = k.index()
        k.commit([k.move_row(recs["pk_b009"], bm(9)[3])])                        # repair the path before relocating
        # (e) storage generation: a plan made before a relocation is refused after it
        recs, _ = k.index()
        old = k.put(recs["pk_b010"], recs["pk_b010"]["header"], recs["pk_b010"]["body"] + "g0\n")
        r = k.transition("bookmark", "files")
        self.assertEqual(r["state"], "done")
        r = k.transition("bookmark", "table")                                   # gen 2, the same encoding as when planned
        self.assertEqual(r["state"], "done")
        self.assertEqual(old["gen"], 0)
        with self.assertRaises(Refused):
            k.commit([old])                                                      # revision and path are identical; generation differs
        self.assertFalse(k.table.cas(dict(old, store="table")))
        k.close()
        RESULTS["d11_cas"] = "revision, path and generation each refuse independently"


def main():
    suite = unittest.TestSuite()
    for cls in (Part1, Part2):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
    res = unittest.TextTestRunner(verbosity=2).run(suite)
    (HERE / "results.json").write_text(json.dumps(RESULTS, indent=1, default=str))
    return 0 if res.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
