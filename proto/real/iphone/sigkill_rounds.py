"""SIGKILL rounds (user-approved, about 20): kill Obsidian from the Mac mid-write, relaunch it, check the files.

Each round: confirm the open vault is "Test" (stop otherwise), load real.js, check the previous round's files,
reset pk-real/kill/, start a single-operation burst, wait a random 1.5-4 s, confirm the vault again, then
`pymobiledevice3 developer dvt kill <pid>` (SIGKILL, what a force-quit sends) and `dvt launch md.obsidian`.
Nothing is installed and the screen is not touched.

    ../../ios-probe/.venv/bin/python -B sigkill_rounds.py 20
"""
import asyncio
import json
import random
import subprocess
import sys
import time

from phone_eval import session, ev

N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
MODES = ["A8", "B8", "C8", "A3", "C3"]
PM = "../../ios-probe/.venv/bin/pymobiledevice3"
SRC = open("real.js", encoding="utf-8").read()
LOG = open("results/sigkill.log", "a", buffering=1)


def log(*a):
    LOG.write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a) + "\n")


def dvt(*args):
    p = subprocess.run([PM, "developer", "dvt", *args], capture_output=True, text=True, timeout=90)
    return p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""


async def await_js(s, exp, timeout=120):
    await ev(s, "window.__kw = {done:false}; Promise.resolve().then(() => (%s)).then(v => window.__kw = {done:true, value:v},"
                " e => window.__kw = {done:true, error:String(e && e.stack || e)}); 1" % exp)
    t0 = time.time()
    while time.time() - t0 < timeout:
        await asyncio.sleep(0.3)
        st = json.loads((await ev(s, "'J' + JSON.stringify(window.__kw)"))[1:])
        if st.get("done"):
            if "error" in st:
                raise RuntimeError(st["error"])
            return st["value"]
    raise TimeoutError(exp)


async def ready_session(wait=90):
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            inspector, s = await session()
            st = json.loads((await ev(s, "'J' + JSON.stringify({ready: !!(window.app && app.workspace && app.workspace.layoutReady), vault: window.app && app.vault && app.vault.getName()})"))[1:])
            if st["ready"]:
                return inspector, s, st["vault"]
            await inspector.close()
        except BaseException:
            pass
        await asyncio.sleep(1.0)
    raise TimeoutError("Obsidian did not come back")


async def main():
    results = []
    for i in range(1, N + 1):
        mode = MODES[(i - 1) % len(MODES)]
        inspector, s, vault = await ready_session()
        try:
            if vault not in ("Test", "pk-ios-probe"):
                log("STOP: vault is", vault); return
            await ev(s, SRC)
            prev = await await_js(s, "pkReal.killCheck()")
            if not prev.get("none"):
                results.append(prev)
                with open("results/sigkill-round-%02d.json" % prev["round"], "w") as f:
                    json.dump(prev, f, indent=1)
                log("checked", json.dumps(prev)[:500])
            await await_js(s, "pkReal.killReset()")
            await await_js(s, "pkReal.killStart(%d, %r)" % (100 + i, mode))
            await asyncio.sleep(random.uniform(1.5, 4.0))
            st = json.loads((await ev(s, "'J' + JSON.stringify({vault: app.vault.getName(), k: pkReal.killStatus()})"))[1:])
        finally:
            await inspector.close()
        if st["vault"] not in ("Test", "pk-ios-probe"):
            log("STOP before kill: vault is", st["vault"]); return
        pid = dvt("process-id-for-bundle-id", "md.obsidian")
        log("round", 100 + i, mode, "status before kill", json.dumps(st["k"]), "pid", pid)
        if not pid.isdigit() or pid == "0":
            log("STOP: no pid", pid); return
        dvt("kill", pid)
        await asyncio.sleep(1.5)
        dvt("launch", "md.obsidian")
    # final check of the last round
    inspector, s, vault = await ready_session()
    try:
        if vault in ("Test", "pk-ios-probe"):
            await ev(s, SRC)
            prev = await await_js(s, "pkReal.killCheck()")
            if not prev.get("none"):
                with open("results/sigkill-round-%02d.json" % prev["round"], "w") as f:
                    json.dump(prev, f, indent=1)
                log("checked", json.dumps(prev)[:500])
            await await_js(s, "pkReal.killReset()")
    finally:
        await inspector.close()
    log("done")


if __name__ == "__main__":
    asyncio.run(main())
