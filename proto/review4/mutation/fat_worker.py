"""Subprocess for the weak-volume create cases: one plan with one create step (notes/c.md).
Usage: fat_worker.py <v07|r8> <root> <apply|recover>. PK_KILL_AT / PK_TRACE as in the kill matrices."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
impl, root, action = sys.argv[1], sys.argv[2], sys.argv[3]
TPL = "---\nid: pk_c\n---\n" + "Created by the plan. " * 40 + "\n"
if impl == "v07":
    sys.path.insert(0, os.path.join(HERE, "v07"))
    import custody  # noqa: E402  (the unchanged 0.7 prototype)
    hook = custody._kill_hook() if action == "apply" else None
    eng = custody.Engine(custody.Store(root, hook=hook))
    if action == "apply":
        plan = eng.apply([{"id": "new-c", "kind": "create", "path": "notes/c.md", "template": TPL}], pid="p1")
    else:
        eng.recover()
        plan = json.load(open(os.path.join(eng.s.plans, "p1.json")))
    print(json.dumps({"state": plan["state"], "steps": {s["id"]: [s["state"], s.get("why")] for s in plan["steps"]},
                      "problems": plan.get("problems")}))
else:
    sys.path.insert(0, HERE)
    import custody8  # noqa: E402
    import plan8  # noqa: E402
    hook = custody8.kill_hook() if action == "apply" else None
    eng = plan8.Engine(root, hook=hook)
    if action == "apply":
        plan = eng.apply([{"id": "new-c", "kind": "create", "path": "notes/c.md", "template": TPL}], idem="C1")
    else:
        eng.recover()
        plan = eng.load(idem="C1")
    print(json.dumps({"state": plan["state"], "steps": {s["id"]: [s["state"], s.get("why")] for s in plan["steps"]},
                      "problems": (plan.get("details") or {}).get("problems"),
                      "recovery": (plan.get("details") or {}).get("recovery")}))
