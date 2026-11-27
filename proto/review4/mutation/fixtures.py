"""Vaults and plans shared by the tests and the kill worker."""
import os

import common
from custody8 import sha_bytes, record_id, read_or_none
import plan8


def rename_steps(root, src, dst, extra=(), names=None):
    """Rename src -> dst and rewrite every link that resolves to the moved record ({{link:ID}})."""
    idx = plan8.Index(root, names if names is not None else plan8.load_names(root))
    data = read_or_none(os.path.join(root, src))
    rid = record_id(data)
    steps = [{"id": "mv", "kind": "move", "src": src, "dst": dst, "base": sha_bytes(data), "record": rid}]
    for path in sorted(p for ps in idx.by_id.values() for p in ps):
        if path == src:
            continue
        body = read_or_none(os.path.join(root, path))
        orig = []

        def sub(m):
            if idx.resolve(m.group(1)) == rid:
                orig.append((m.group(1).strip(), rid))
                return "{{link:%s}}" % rid
            return m.group(0)
        tpl = plan8.LINK.sub(sub, body.decode())
        if orig:
            steps.append({"id": "rw-" + path.replace("/", "_"), "kind": "replace", "path": path,
                          "base": sha_bytes(body), "template": tpl, "deps": ["mv"], "orig_links": orig})
    return steps + list(extra)


def files_steps(root):
    """The review3 kill-matrix plan: rename, 5 rewrites, an edit, a removal, a create linking the record."""
    x = read_or_none(os.path.join(root, "notes/x.md"))
    y = read_or_none(os.path.join(root, "notes/y.md"))
    extra = [
        {"id": "edit-x", "kind": "replace", "path": "notes/x.md", "base": sha_bytes(x),
         "template": x.decode() + "\nEdited by the plan.\n"},
        {"id": "rm-y", "kind": "remove", "path": "notes/y.md", "base": sha_bytes(y)},
        {"id": "new-c", "kind": "create", "path": "notes/c.md", "deps": ["mv"],
         "template": "---\nid: pk_c\n---\nLinks to {{link:pk_alpha}}.\n"},
    ]
    return rename_steps(root, "notes/alpha.md", "notes/beta.md", extra)


# ---------------------------------------------------------------- the mixed-store vault
def build_mixed(root):
    common.w(root, "notes/report.md", "pk_report", "# Report\n\nThe twin of transaction pk_tx1.\n")
    common.w(root, "notes/index.md", "pk_index", "Reports: [[report]].\n")
    common.w(root, "notes/old.md", "pk_old", "Old note.\n")
    eng = plan8.Engine(root)
    eng.put_row("pk_tx1", "transaction", {"amount": "12.50", "note": "notes/report.md", "status": "open"})
    eng.put_row("pk_tx2", "transaction", {"amount": "3.00", "status": "open"})
    eng.close()


def mixed_steps(root):
    """mv (file) -> r1 (row, references the moved twin) -> sum (file, written from the row);
    rw-index (file, after mv); r2 (row, independent); rm (file, independent)."""
    rep = read_or_none(os.path.join(root, "notes/report.md"))
    idx_b = read_or_none(os.path.join(root, "notes/index.md"))
    old = read_or_none(os.path.join(root, "notes/old.md"))
    return [
        {"id": "mv", "kind": "move", "src": "notes/report.md", "dst": "archive/report-2026.md",
         "base": sha_bytes(rep), "record": "pk_report"},
        {"id": "rw-index", "kind": "replace", "path": "notes/index.md", "base": sha_bytes(idx_b),
         "template": "---\nid: pk_index\n---\nReports: {{link:pk_report}}.\n", "deps": ["mv"],
         "orig_links": [("report", "pk_report")]},
        {"id": "r1", "kind": "row_update", "rid": "pk_tx1", "base_rev": 1, "deps": ["mv"],
         "set": {"note": "archive/report-2026.md", "status": "filed"}, "refs": {"note": "pk_report"}},
        {"id": "r2", "kind": "row_update", "rid": "pk_tx2", "base_rev": 1, "set": {"status": "filed"}},
        {"id": "sum", "kind": "create", "path": "notes/summary.md", "deps": ["r1"],
         "template": "---\nid: pk_sum\n---\nFiled {{link:pk_report}} for pk_tx1 (status filed).\n"},
        {"id": "rm", "kind": "remove", "path": "notes/old.md", "base": sha_bytes(old)},
    ]


def build_inbox(root):
    """The mixed vault plus one pending request from another tool in pk_inbox (rows only)."""
    import json
    build_mixed(root)
    eng = plan8.Engine(root)
    eng.db.execute("INSERT INTO pk_inbox(request) VALUES (?)", (json.dumps(
        {"steps": [{"id": "t2", "kind": "row_update", "rid": "pk_tx2", "base_rev": 1, "set": {"status": "seen"}}]}),))
    eng.close()
