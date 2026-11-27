"""Force-quit rounds without the agent in the loop.

Polls Obsidian on the phone about once a second. While a burst runs it logs the burst's generation and phase.
When Obsidian comes back after a force-quit (window.pkReal is gone), it reloads real.js, runs killCheck(),
saves results/kill-round-N.json, resets pk-real/kill/ and arms the next round, up to ROUNDS rounds.

    ../../ios-probe/.venv/bin/python -B kill_watch.py 4
"""
import asyncio
import json
import sys
import time

from phone_eval import session, ev

ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 4
LOG = open("results/kill-watch.log", "a", buffering=1)
SRC = open("real.js", encoding="utf-8").read()


def log(*a):
    LOG.write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a) + "\n")


async def await_js(s, exp, timeout=300):
    await ev(s, "window.__kw = {done:false}; Promise.resolve().then(() => (%s)).then(v => window.__kw = {done:true, value:v},"
                " e => window.__kw = {done:true, error:String(e && e.stack || e)}); 1" % exp)
    t0 = time.time()
    while time.time() - t0 < timeout:
        await asyncio.sleep(0.4)
        st = await ev(s, "'J' + JSON.stringify(window.__kw)")
        st = json.loads(st[1:])
        if st.get("done"):
            if "error" in st:
                raise RuntimeError(st["error"])
            return st["value"]
    raise TimeoutError(exp)


async def main():
    round_no = 0
    checked = 0
    last = None
    while checked < ROUNDS:
        try:
            inspector, s = await session()
        except BaseException as e:  # Obsidian not in front / killed
            if last != "down":
                log("obsidian not reachable:", type(e).__name__, last)
                last = "down"
            await asyncio.sleep(1.0)
            continue
        try:
            state = await ev(s, "'J' + JSON.stringify({ready: !!(window.app && app.workspace && app.workspace.layoutReady),"
                                " vault: window.app && app.vault && app.vault.getName(), loaded: !!window.pkReal,"
                                " kill: window.pkReal ? pkReal.killStatus() : null})")
            state = json.loads(state[1:])
            if not state["ready"]:
                await asyncio.sleep(1.0)
                continue
            if state["vault"] not in ("Test", "pk-ios-probe"):
                log("refusing: vault is", state["vault"])
                await asyncio.sleep(3.0)
                continue
            if not state["loaded"]:
                log("obsidian back; reloading real.js")
                await ev(s, SRC)
                res = await await_js(s, "pkReal.killCheck()")
                if not res.get("none"):
                    checked += 1
                    res["lastStatusBeforeKill"] = last if isinstance(last, dict) else None
                    with open("results/kill-round-%d.json" % res["round"], "w") as f:
                        json.dump(res, f, indent=1)
                    log("checked round", res["round"], json.dumps(res)[:600])
                await await_js(s, "pkReal.killReset()")
                if checked < ROUNDS:
                    round_no = (res.get("round") or 0) + 1
                    await await_js(s, "pkReal.killStart(%d)" % round_no)
                    log("armed round", round_no)
                last = None
            else:
                k = state["kill"]
                if k is None:
                    round_no += 1
                    await await_js(s, "pkReal.killStart(%d)" % round_no)
                    log("armed round", round_no)
                else:
                    if not k.get("running"):
                        log("burst not running!", k)
                    if not isinstance(last, dict) or k.get("gen", 0) // 10 != last.get("gen", 0) // 10:
                        log("status", json.dumps(k))
                    last = k
        except BaseException as e:
            log("error:", type(e).__name__, str(e)[:200])
        finally:
            try:
                await inspector.close()
            except BaseException:
                pass
        await asyncio.sleep(0.7)
    log("done after", checked, "checks")


if __name__ == "__main__":
    asyncio.run(main())
