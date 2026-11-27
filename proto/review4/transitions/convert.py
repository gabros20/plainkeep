"""R17, carrier conversion: quiesced, a complete verified export, an exclusive cutover, late edits
imported separately.

A collection `tasks/` that a file carrier owns is converted into an engine-owned table (SQLite rows).
The engine cannot stop the carrier or other editors, so the conversion never assumes it did:

  quiesce   the engine refuses its own writes to the collection (durable state: conversion.json).
  export    read every file, hash it, write the rows into a staging database; manifest = path -> hash.
  verify    re-read every file and compare with the manifest (hash, not signature); the set of paths
            too. Any drift: export again, up to a bound; then FAIL LOUDLY, source untouched.
  cutover   one atomic rename of the folder into .plainkeep/conversion/<id>/cutover/. From that instant no
            path-based writer reaches the converted files. The staging rows become the table (a rename of
            the staging database), and the receipt is written.
  late      anything that differs from the manifest afterwards is a LATE EDIT: a file written between
            verify and cutover or through a held descriptor (found in the cutover folder), or a file the
            carrier delivers to `tasks/` after the cutover (an offline device's edit). Each is imported as
            a candidate row beside the converted one, superseding nothing, with its source recorded.
"""
import hashlib
import json
import os
import random
import sqlite3
import threading
import time
from pathlib import Path


def sha(b):
    return hashlib.sha256(b).hexdigest()


class ConversionFailed(Exception):
    pass


def _read_all(folder):
    out = {}
    for p in sorted(folder.iterdir()):
        if p.name.startswith(".") or ".tmp" in p.name:
            continue
        try:
            out[p.name] = p.read_bytes()
        except FileNotFoundError:
            pass
    return out


def convert(root, cid="C1", attempts=4, after_verify=None, order="verify-first"):
    if order == "cutover-first":
        return convert_cutover_first(root, cid, attempts)
    root = Path(root)
    pk = root / ".plainkeep"
    work = pk / "conversion" / cid
    work.mkdir(parents=True, exist_ok=True)
    state = work / "conversion.json"
    state.write_text(json.dumps({"phase": "quiesced"}))
    src = root / "tasks"
    drifts = 0
    for k in range(attempts):
        data = _read_all(src)
        manifest = {n: sha(b) for n, b in data.items()}
        stg = work / f"staging{k}.sqlite"
        c = sqlite3.connect(stg)
        c.execute("CREATE TABLE rows(id TEXT, text BLOB, hash TEXT, origin TEXT)")
        c.executemany("INSERT INTO rows VALUES(?,?,?,?)", [(n[:-3], b, manifest[n], "export") for n, b in data.items()])
        c.commit()
        c.close()
        again = _read_all(src)                               # verify: hash, and the set of paths
        if {n: sha(b) for n, b in again.items()} != manifest:
            drifts += 1
            continue
        if after_verify:
            after_verify()
        state.write_text(json.dumps({"phase": "cutover", "manifest": manifest}))
        os.rename(src, work / "cutover")                     # exclusive: one atomic rename
        os.rename(stg, pk / "tasks.sqlite")
        state.write_text(json.dumps({"phase": "converted", "manifest": manifest, "attempts": k + 1}))
        return {"attempts": k + 1, "drifts": drifts, "exported": len(manifest)}
    state.write_text(json.dumps({"phase": "failed", "drifts": drifts}))
    raise ConversionFailed(f"{drifts} exports drifted; source untouched")


def convert_cutover_first(root, cid="C1", attempts=4):
    """Amended order: the exclusive cutover comes first, so the export reads a folder no path-based
    writer can reach; only a held descriptor can still change it, and that is a late edit."""
    root = Path(root)
    pk = root / ".plainkeep"
    work = pk / "conversion" / cid
    work.mkdir(parents=True, exist_ok=True)
    state = work / "conversion.json"
    state.write_text(json.dumps({"phase": "quiesced"}))
    cut = work / "cutover"
    os.rename(root / "tasks", cut)                           # exclusive: one atomic rename
    state.write_text(json.dumps({"phase": "cutover"}))
    drifts = 0
    for k in range(attempts):
        data = _read_all(cut)
        manifest = {n: sha(b) for n, b in data.items()}
        stg = work / f"staging{k}.sqlite"
        c = sqlite3.connect(stg)
        c.execute("CREATE TABLE rows(id TEXT, text BLOB, hash TEXT, origin TEXT)")
        c.executemany("INSERT INTO rows VALUES(?,?,?,?)", [(n[:-3], b, manifest[n], "export") for n, b in data.items()])
        c.commit()
        c.close()
        if {n: sha(b) for n, b in _read_all(cut).items()} != manifest:
            drifts += 1                                      # a held descriptor wrote meanwhile
            continue
        os.rename(stg, pk / "tasks.sqlite")
        state.write_text(json.dumps({"phase": "converted", "manifest": manifest, "attempts": k + 1}))
        return {"attempts": k + 1, "drifts": drifts, "exported": len(manifest)}
    if not (root / "tasks").exists():
        os.rename(cut, root / "tasks")                       # roll back: nothing was exported
        state.write_text(json.dumps({"phase": "failed", "drifts": drifts}))
        raise ConversionFailed(f"{drifts} exports drifted; source restored")
    state.write_text(json.dumps({"phase": "failed-needs-merge", "drifts": drifts}))
    raise ConversionFailed("drifted, and the carrier recreated tasks/: sources kept in the cutover folder")


def import_late(root, cid="C1"):
    """Late edits: cutover files that differ from the manifest, and files delivered to tasks/ after the
    cutover. Each becomes a candidate row (origin=late:*), never an overwrite. Idempotent by hash."""
    root = Path(root)
    work = root / ".plainkeep/conversion" / cid
    manifest = json.loads((work / "conversion.json").read_text())["manifest"]
    c = sqlite3.connect(root / ".plainkeep/tasks.sqlite")
    have = {r[0] for r in c.execute("SELECT hash FROM rows")}
    n = 0
    for origin, folder in (("late:held-or-race", work / "cutover"), ("late:carrier", root / "tasks")):
        if not folder.exists():
            continue
        for name, b in _read_all(folder).items():
            h = sha(b)
            if manifest.get(name) == h or h in have:
                continue
            c.execute("INSERT INTO rows VALUES(?,?,?,?)", (name[:-3], b, h, origin))
            have.add(h)
            n += 1
    c.commit()
    c.close()
    return n


# ============================================================================ adversarial writers
def make_collection(root, n=60):
    d = Path(root) / "tasks"
    d.mkdir(parents=True)
    for i in range(n):
        (d / f"t{i:03d}.md").write_text(f"---\nid: t{i:03d}\n---\nedit ........\n")


def writer(root, stop, seed, log, pause=0.002, hold=None):
    """In-place same-size edits with the mtime restored, appends, and editor-style replace-by-rename.
    Every write adds a unique token; `log` collects (token, file). After the cutover the paths are gone:
    an append recreates the file (as a carrier delivering an offline edit would)."""
    rng = random.Random(seed)
    d = Path(root) / "tasks"
    k = 0
    while not stop.is_set():
        k += 1
        tok = f"w{seed}x{k:06d}"
        name = f"t{rng.randrange(59):03d}.md"               # t059 is the held descriptor's file
        p = d / name
        kind = rng.choice(("inplace", "append", "replace"))
        try:
            if kind == "inplace":
                st = os.stat(p)
                b = p.read_bytes()
                i = b.find(b"edit ") + 5
                if i < 5:
                    continue
                with open(p, "r+b") as f:
                    f.seek(i)
                    f.write(tok[-8:].encode())
                os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
                log.append((tok[-8:], name, "inplace"))
            elif kind == "append":
                d.mkdir(exist_ok=True)
                with open(p, "ab") as f:
                    f.write(f"slot {tok[-8:]}\n".encode())
                log.append((tok[-8:], name, "append"))
            else:
                b = p.read_bytes()
                tmp = d / f".{name}.tmp{seed}"
                tmp.write_bytes(b + f"slot {tok[-8:]}\n".encode())
                os.replace(tmp, p)
                log.append((tok[-8:], name, "replace"))
        except (FileNotFoundError, ValueError):
            pass
        time.sleep(pause * rng.random() * 2)


def held_writer(path, token, delay):
    """A descriptor opened before the cutover, written after it."""
    f = open(path, "ab")

    def go():
        time.sleep(delay)
        f.write(f"slot {token}\n".encode())
        f.close()
    t = threading.Thread(target=go)
    t.start()
    return t


def check_tokens(root, log, held=()):
    """Every appended/replaced token, and the LAST in-place token of each file (earlier ones were
    overwritten by the writer itself), is in some row of that record: converted or late candidate."""
    c = sqlite3.connect(Path(root) / ".plainkeep/tasks.sqlite")
    texts = {}
    for rid, b, origin in c.execute("SELECT id, text, origin FROM rows"):
        texts.setdefault(rid + ".md", []).append(b.decode())
    c.close()
    last_inplace = {}
    must = []
    for tok, name, kind in log:
        if kind == "inplace":
            last_inplace[name] = tok
        else:
            must.append((tok, name))
    must += [(t, n) for n, t in last_inplace.items()] + list(held)
    lost = [(t, n) for t, n in must if not any(t in x for x in texts.get(n, []))]
    return {"checked": len(must), "lost": len(lost)}


def trial(base, pause=0.002, held_delay=0.02, attempts=4, seed=1, order="verify-first"):
    """One conversion under a live writer and a held descriptor; the writer keeps going after the
    cutover (late edits), then stops; late edits are imported; tokens are checked."""
    base = Path(base)
    make_collection(base)
    log = []
    stop = threading.Event()
    w = threading.Thread(target=writer, args=(base, stop, seed, log, pause))
    w.start()
    held_tok = f"held{seed:04d}"
    # (a held descriptor on a file another editor replaces by rename writes into an unlinked inode:
    # lost by the editors, before any conversion; so the held file is one the writer does not replace)
    ht = held_writer(base / "tasks/t059.md", held_tok, held_delay)
    time.sleep(0.01)
    out = {}
    try:
        out = convert(base, attempts=attempts, order=order)
        out["outcome"] = "converted"
    except ConversionFailed:
        out = {"outcome": "failed-loudly"}
    time.sleep(0.03)                                         # late edits keep arriving
    stop.set()
    w.join()
    ht.join()
    if out["outcome"] == "converted":
        out["late_imported"] = import_late(base)
        out["late_imported_again"] = import_late(base)       # idempotent
        out.update(check_tokens(base, log, [(held_tok, "t059.md")]))
    else:
        # the source is untouched: every token is still in tasks/
        files = {p.name: p.read_text() for p in (base / "tasks").iterdir() if not p.name.startswith(".")}
        last = {}
        must = []
        for t, n, k in log:
            if k == "inplace":
                last[n] = t
            else:
                must.append((t, n))
        must += [(t, n) for n, t in last.items()] + [(held_tok, "t059.md")]
        out["checked"] = len(must)
        out["lost"] = sum(1 for t, n in must if t not in files.get(n, ""))
    out["writes"] = len(log)
    return out
