"""Subprocess for the kill matrix: `apply` runs the fixed plan (PK_KILL_AT kills it at a checkpoint),
`recover` runs recovery. Usage: plan_worker.py <root> <apply|recover> <exchange|noexchange> [fallback]"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import custody  # noqa: E402

root, action, mode = sys.argv[1], sys.argv[2], sys.argv[3]
fallback = sys.argv[4] if len(sys.argv) > 4 else "excl-write"


def steps():
    x = open(os.path.join(root, "notes/x.md"), "rb").read()
    y = open(os.path.join(root, "notes/y.md"), "rb").read()
    extra = [
        {"id": "edit-x", "kind": "replace", "path": "notes/x.md", "base": custody.sha_bytes(x),
         "template": x.decode() + "\nEdited by the plan.\n"},
        {"id": "rm-y", "kind": "remove", "path": "notes/y.md", "base": custody.sha_bytes(y)},
        {"id": "new-c", "kind": "create", "path": "notes/c.md", "deps": ["mv"],
         "template": "---\nid: pk_c\n---\nLinks to {{link:pk_alpha}}.\n"},
    ]
    return custody.rename_plan(root, "notes/alpha.md", "notes/beta.md", extra)


hook = custody._kill_hook() if action == "apply" else None
store = custody.Store(root, hook=hook, no_exchange=(mode == "noexchange"), fallback=fallback)
eng = custody.Engine(store)
if action == "apply":
    plan = eng.apply(steps(), pid="p1")
else:
    eng.recover()
    if not os.path.exists(os.path.join(store.plans, "p1.json")):
        print(json.dumps({"state": "none"}))
        sys.exit(0)
    with open(os.path.join(store.plans, "p1.json")) as f:
        plan = json.load(f)
print(json.dumps({"state": plan["state"], "problems": plan.get("problems"),
                  "steps": {s["id"]: s["state"] for s in plan["steps"]}}))
