#!/usr/bin/env python3
"""R14 retention policy: status, budget, the cleanup command and its report, auto-release gating,
late writes the signature misses, and custody pinned by agent runs.

    python3 -B test_retention.py
"""
import json
import os
import sys
import time

import common
from common import say, drop, w, build_links
import custody8
import fixtures
import plan8
from custody8 import sha_bytes

FAIL = []


def check(cond, msg):
    if not cond:
        FAIL.append(msg)
        say("      !! " + msg)


def main():
    t0 = time.time()
    root = common.scratch("retention")
    pol = custody8.RetentionPolicy(keep_seconds=2.0, budget_bytes=3000)
    s = custody8.Store(root, policy=pol)
    for i in range(10):
        w(root, f"notes/f{i}.md", f"pk_f{i}", "x" * (500 + i) + "\n")
        r = s.remove(f"notes/f{i}.md", custody8.sha(root / f"notes/f{i}.md"), "rm", f"f{i}")
        assert r["outcome"] == "applied"
        if i == 4:
            time.sleep(2.1)                                    # f0..f4 old enough, f5..f9 young
    # f3: a same-size late write with the mtime restored (what FAT/HFS+ signatures miss)
    h = s.held("rm", "f3")
    st = os.stat(h)
    data = bytearray(open(h, "rb").read())
    data[-2:-1] = b"Y"
    open(h, "r+b").write(bytes(data))
    os.utime(h, ns=(st.st_atime_ns, st.st_mtime_ns))
    st0 = s.status()
    say(f"== status: {st0['items']} items, {st0['bytes']} B, budget {st0['policy']['budget_bytes']} B, "
        f"over_budget={st0['over_budget']}, oldest {st0['oldest_s']} s, auto_release={st0['policy']['auto_release']} ==")
    check(st0["over_budget"] and st0["items"] == 10, "status")
    o = s.sweep()
    say(f"   sweep: released {o['released']} (retention by default)")
    check(o["released"] == 0, "sweep released")
    a = s.cleanup(mode="auto")
    say(f"   cleanup auto: refused={a['refused']!r}")
    check(a["refused"] and not a["released"], "auto ran")
    e = s.cleanup(mode="explicit")
    say(f"   cleanup explicit without approval: refused={e['refused']!r}")
    check(e["refused"] and not e["released"], "unapproved ran")
    e = s.cleanup(mode="explicit", approved=True, to_budget=True)
    say(f"   cleanup explicit approved to budget: released {[x['key'] for x in e['released']]}; "
        f"bytes {e['bytes_before']} -> {e['bytes_after']}; guarantee: {e['guarantee']}")
    for k in e["kept"]:
        say(f"      kept {k['key']:8s} {k['why']}")
    rep = json.load(open(e["file"]))
    say(f"   report written: {os.path.relpath(e['file'], root)} ({len(rep['released'])} released, "
        f"{len(rep['kept'])} kept, policy {rep['policy']})")
    whys = {k["key"]: k["why"] for k in e["kept"]}
    check(whys.get("rm/f3") in ("candidate", "changed: candidate"), "late same-size write not caught")
    check(all(whys.get(f"rm/f{i}") == "younger than policy" for i in range(5, 10)), "young items released")
    check(e["bytes_after"] <= pol.budget_bytes or len(e["released"]) == 4, "budget")
    # a host that CAN establish its guarantees (simulated: e.g. an engine able to inspect every process)
    s2 = custody8.Store(root, policy=custody8.RetentionPolicy(keep_seconds=2.0, budget_bytes=3000, auto_release=True),
                        holders_fn=lambda t: {"found": {}, "pids": 1, "denied": 0, "complete": True, "ms": 0.0})
    time.sleep(2.1)
    o = s2.sweep()
    say(f"   simulated host with complete holder evidence, auto_release on: sweep released {o['released']} ({o.get('auto')})")
    check(o["released"] >= 1, "auto path")
    drop(root)

    say("== custody pinned by an agent run: revert needs its base bytes ==")
    root = common.scratch("retention-run")
    build_links(root)
    eng = plan8.Engine(root, policy=custody8.RetentionPolicy(keep_seconds=0.0, budget_bytes=0))
    x = (root / "notes/x.md").read_bytes()
    eng.apply([{"id": "edit-x", "kind": "replace", "path": "notes/x.md", "base": sha_bytes(x),
                "template": x.decode() + "\nAgent text.\n"}], run="agent-1")
    c1 = eng.cleanup(mode="explicit", approved=True)
    say(f"   cleanup (run unreleased): released {len(c1['released'])}; kept {[k['why'] for k in c1['kept']]}")
    c2 = eng.cleanup(mode="explicit", approved=True, release_runs=("agent-1",))
    say(f"   cleanup (human released agent-1): released {len(c2['released'])}")
    plan, items = eng.revert_run("agent-1")
    say(f"   revert after release: plan {plan['state']} with {len(plan['steps'])} steps; items {[i['why'] for i in items]}")
    check(not c1["released"] and len(c2["released"]) == 1 and items and "no longer retained" in items[0]["why"],
          "run pinning")
    eng.close()
    drop(root)
    say(f"== test_retention: {'PASS' if not FAIL else 'FAIL ' + str(FAIL)}  ({time.time() - t0:.0f} s) ==")
    common.dump("retention")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
