"""Run JavaScript inside Obsidian on a USB-connected iPhone, through Safari's Web Inspector protocol.

Copied from proto/ios-probe/phone_eval.py and extended (the original is untouched):
  --wait            poll a promise to its settled value
  --out FILE        also write the JSON result to FILE
  --inject NAME F   send file F to the phone as base64 in 256 KB chunks into window.__pkBlobs[NAME]
                    (this is how the SQLite WebAssembly build reaches the phone: over USB, no network)

    ../../ios-probe/.venv/bin/python -B phone_eval.py -f real.js
    ../../ios-probe/.venv/bin/python -B phone_eval.py --wait --out results/env.json 'pkReal.env()'
"""
import asyncio
import base64
import json
import sys
import time
import uuid

from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.services.webinspector import WebinspectorService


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
    out_file = None
    if "--out" in argv:
        i = argv.index("--out"); out_file = argv[i + 1]; del argv[i:i + 2]
    timeout = 900.0
    inspector, s = await session()
    try:
        if argv and argv[0] == "--inject":
            name, path = argv[1], argv[2]
            b64 = base64.b64encode(open(path, "rb").read()).decode()
            await ev(s, "window.__pkBlobs = window.__pkBlobs || {}; window.__pkBlobs[%r] = []; 'ok'" % name)
            step = 256 * 1024
            for i in range(0, len(b64), step):
                await ev(s, "window.__pkBlobs[%r].push(%s); 'ok'" % (name, json.dumps(b64[i:i + step])))
            out = await ev(s, "window.__pkBlobs[%r].join('').length" % name)
            out = {"injected": name, "b64chars": out, "expected": len(b64)}
        else:
            exp = open(argv[1], encoding="utf-8").read() if argv[0] == "-f" else argv[0]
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
        text = json.dumps(out, ensure_ascii=False, indent=1) if not isinstance(out, str) else out
        print(text)
        if out_file:
            with open(out_file, "w", encoding="utf-8") as f:
                f.write(text + "\n")
    finally:
        await inspector.close()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
