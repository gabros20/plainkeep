"""Subprocess for the kill matrices (r8 engine).
Usage: worker8.py <root> <mixed|files> <apply|recover|retry> [noexchange]
apply/retry run the plan with idempotency key K1 (PK_KILL_AT kills at a checkpoint); recover runs recovery.
Prints one JSON line: the plan's state, problems, step states, and the run status."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import custody8  # noqa: E402
import fixtures  # noqa: E402
import plan8  # noqa: E402

root, scenario, action = sys.argv[1], sys.argv[2], sys.argv[3]
noex = len(sys.argv) > 4 and sys.argv[4] == "noexchange"
RUN = "run-K" if scenario == "mixed" else None

hook = custody8.kill_hook() if action in ("apply", "retry") else None
eng = plan8.Engine(root, hook=hook, no_exchange=noex)
if scenario == "inbox":
    if action == "recover":
        eng.recover()
    eng.drain_inbox()
    plan = eng.load(idem="inbox:1")
    res = eng.db.execute("SELECT seq, plan, status FROM pk_inbox_results").fetchall()
    print(json.dumps({"id": plan and plan["id"], "state": plan["state"] if plan else "none", "retry": False,
                      "problems": plan and (plan.get("details") or {}).get("problems"),
                      "steps": plan and {s["id"]: [s["state"], s.get("why")] for s in plan["steps"]},
                      "results": res, "run": None}))
    sys.exit(0)
if action in ("apply", "retry"):
    plan = eng.load(idem="K1")
    if plan is None:
        steps = fixtures.mixed_steps(root) if scenario == "mixed" else fixtures.files_steps(root)
    else:
        steps = []                                   # a retry: the journal answers by idempotency key
    plan = eng.apply(steps, run=RUN, idem="K1")
else:
    eng.recover()
    plan = eng.load(idem="K1")
if plan is None:
    print(json.dumps({"state": "none"}))
else:
    print(json.dumps({"id": plan["id"], "state": plan["state"], "retry": plan.get("retry", False),
                      "problems": (plan.get("details") or {}).get("problems"),
                      "steps": {s["id"]: [s["state"], s.get("why")] for s in plan["steps"]},
                      "run": eng.run_status(RUN) if RUN else None}))
