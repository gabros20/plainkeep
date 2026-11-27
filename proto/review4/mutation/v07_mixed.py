"""Core r7 §4.4 mixed-store order, on the UNCHANGED 0.7 prototype (v07/custody.py).

The 0.7 prototype has no mixed-store plan. This harness adds only what §4.4 specifies:
  4. journal the plan; 5. table steps in ONE SQLite transaction, each checked against its token;
  6. file steps in dependency order through custody (v07 Engine).
Row dependencies on file steps are therefore satisfied by position, not by outcome."""
import json
import os
import sqlite3


def apply_r7(root, steps, custody_mod, hook=None):
    hook = hook or (lambda n: None)
    eng_dir = os.path.join(root, ".plainkeep", "engine")
    os.makedirs(eng_dir, exist_ok=True)
    with open(os.path.join(eng_dir, "r7-plan.json"), "w") as f:
        json.dump(steps, f)
    hook("journaled")
    rows = [s for s in steps if s["kind"].startswith("row_")]
    files = [dict(s, deps=[d for d in s.get("deps", []) if not any(r["id"] == d for r in rows)])
             for s in steps if not s["kind"].startswith("row_")]
    db = sqlite3.connect(os.path.join(root, ".plainkeep", "vault.sqlite"), isolation_level=None)
    db.execute("BEGIN IMMEDIATE")
    for s in rows:
        rev, fields = db.execute("SELECT rev, fields FROM records WHERE id=?", (s["rid"],)).fetchone()
        if rev != s["base_rev"]:
            db.execute("ROLLBACK")
            return {"rows": "contested", "files": None}
        fields = dict(json.loads(fields), **s["set"])
        db.execute("UPDATE records SET rev=?, fields=? WHERE id=?", (rev + 1, json.dumps(fields), s["rid"]))
    db.execute("COMMIT")
    db.close()
    hook("rows-committed")
    store = custody_mod.Store(root, hook=hook)
    plan = custody_mod.Engine(store).apply(files)
    return {"rows": "committed", "files": plan}
