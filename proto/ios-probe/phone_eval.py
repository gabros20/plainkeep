"""Run JavaScript inside Obsidian on a USB-connected iPhone, through Safari's Web Inspector protocol.

    .venv/bin/python phone_eval.py 'navigator.userAgent'
    .venv/bin/python phone_eval.py -f probe.js          # evaluate a file (defines window.pkProbe)
    .venv/bin/python phone_eval.py --wait 'pkProbe.run("env")'   # start an async step, poll until it finishes

Async work: the expression may return a Promise; with --wait the script stores the promise's
settled value in window.__pkOut[id] and polls it (Runtime.evaluate cannot await here).
Prints JSON. Read-only unless the evaluated code writes; the probe writes only under pk-probe/ in the
vault that is open, and refuses to run unless that vault is named pk-ios-probe.
"""
import asyncio
import json
import sys
import time
import uuid

from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.services.webinspector import WebinspectorService

BUNDLE = "md.obsidian"


async def session():
    lockdown = await create_using_usbmux()
    inspector = WebinspectorService(lockdown=lockdown)
    await inspector.connect()
    pages = await inspector.get_open_application_pages(timeout=3)
    pages = [p for p in pages if "Obsidian" in str(p)]
    if not pages:
        raise SystemExit("Obsidian is not open in front on the phone (or the phone is locked)")
    s = await inspector.inspector_session(pages[0].application, pages[0].page)
    await s.runtime_enable()
    return inspector, s


async def ev(s, exp):
    return await s.runtime_evaluate(exp, return_by_value=True)


async def main(argv):
    wait = "--wait" in argv
    argv = [a for a in argv if a != "--wait"]
    timeout = 600.0
    if argv and argv[0] == "-f":
        exp = open(argv[1], encoding="utf-8").read()
    else:
        exp = argv[0]
    inspector, s = await session()
    try:
        if not wait:
            out = await ev(s, exp)
        else:
            key = uuid.uuid4().hex[:8]
            await ev(s, "window.__pkOut = window.__pkOut || {}; window.__pkOut[%r] = {done:false};"
                        "Promise.resolve().then(() => (%s)).then(v => window.__pkOut[%r] = {done:true, value:v},"
                        " e => window.__pkOut[%r] = {done:true, error:String(e && e.stack || e)}); 'started'"
                     % (key, exp, key, key))
            t0 = time.time()
            while True:
                await asyncio.sleep(0.5)
                st = await ev(s, "'J' + JSON.stringify(window.__pkOut[%r])" % key)
                st = json.loads(st[1:]) if isinstance(st, str) and st.startswith("J") else None
                if st and st.get("done"):
                    out = st.get("value", {"error": st.get("error")})
                    break
                if time.time() - t0 > timeout:
                    out = {"error": "timeout"}
                    break
        print(json.dumps(out, ensure_ascii=False) if not isinstance(out, str) else out)
    finally:
        await inspector.close()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
