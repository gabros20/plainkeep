"""A REAL Cursor (VS Code fork) save racing an engine custody replace. Driven through the Chrome DevTools
Protocol of MY isolated Cursor instance (cdp.mjs; --user-data-dir under /tmp, loopback port): input goes
to that renderer only, never to the OS, so nothing can reach another app and Cursor need not be frontmost.

python3 -B cursor_race.py <port> <root> <rel> <trials> <out-prefix> [spread] [lead]

Each trial: reset <rel> in place to B0 (the clean editor reloads it), Cmd+Down, type "TYP-<nonce>"; the
engine waits U(0, spread) s (after `lead` s) and replaces the file with B0 + "ENGINE-<nonce>": custody
exchange / rename-into-custody / and a CONTROL in-place rewrite, cycling; the main thread sends Cmd+S
after `lead` s. Then any "file is newer" notification is answered alternately with Overwrite (keep the
editor's text) and File > Revert File (take the disk), and every copy of both markers is searched.
"""
import json
import os
import random
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gui_common as G  # noqa: E402,F401
import custody8 as C  # noqa: E402
from gui_race import FILLER, search  # noqa: E402

CDP = os.path.join(HERE, "cdp.mjs")


def cdp(port, title, *args):
    r = subprocess.run(["node", CDP, str(port), title] + list(args), capture_output=True, text=True, timeout=30)
    try:
        return json.loads(r.stdout.strip().split("\n")[-1])
    except (ValueError, IndexError):
        return {"err": (r.stdout + r.stderr)[-300:]}


FOCUS = ('(() => { const t=document.querySelector(".monaco-editor textarea.inputarea");'
         ' if(!t) return false; t.focus(); return document.activeElement===t; })()')
# The window is usually hidden (another app is in front), so Monaco does not render its view lines. The
# screen-reader textarea (Cursor runs in "Screen Reader Optimized" mode here) mirrors the model around the
# cursor, and is refreshed by moving the cursor: read() = focus, Cmd+Up, Cmd+Down, textarea value. When the
# window renders (launched with the no-backgrounding flags), the rendered view lines are read as well.
LINES = ('document.querySelector(".monaco-editor textarea.inputarea").value + "\\n" + '
         '[...document.querySelectorAll(".view-lines .view-line")].map(e=>e.innerText).join("\\n")')
DIRTY = '!!document.querySelector(".tab.active.dirty")'
TOASTS = ('[...document.querySelectorAll(".notification-toast, .notifications-center .notification-list-item, '
          '.monaco-alert")].map(e=>e.innerText.replace(/\\s+/g," ").slice(0,300))')


def read(port, title):
    cdp(port, title, "eval", FOCUS)
    cdp(port, title, "key", "ArrowUp", "meta")
    cdp(port, title, "key", "ArrowDown", "meta")
    return str(cdp(port, title, "eval", LINES))


def click_button(port, title, label):
    js = ('(() => { const b=[...document.querySelectorAll(".notification-toast .monaco-button, '
          '.notification-list-item .monaco-button")].find(e=>e.innerText.trim()===%s); if(!b) return false;'
          ' b.click(); return true; })()') % json.dumps(label)
    return cdp(port, title, "eval", js)


def trial(k, port, title, root, rel, pid, rng, spread, lead, mode, stores):
    p = os.path.join(root, rel)
    nonce = os.urandom(4).hex()
    b0 = (f"---\ntype: note\nid: pk_gui_race\ntitle: Race\n---\n# Race\n\n{FILLER}base-{k:03d}-{nonce}\n").encode()
    with open(p, "wb") as f:
        f.write(b0)
    ok = False
    for _ in range(20):
        time.sleep(0.3)
        if f"base-{k:03d}-{nonce}" in read(port, title):
            ok = True
            break
    if not ok:
        return {"k": k, "skipped": "editor did not reload B0"}
    vline, eline = f"TYP-{nonce}", f"ENGINE-{nonce}"
    cdp(port, title, "type", vline)
    typed = vline in str(cdp(port, title, "eval", LINES)) and cdp(port, title, "eval", DIRTY) is True
    with open(p, "rb") as f:
        if f.read() != b0:
            return {"k": k, "skipped": "file changed before the race"}
    no_exchange = mode == "rename-into-custody"
    st = stores.setdefault(no_exchange, C.Store(root, no_exchange=no_exchange, sync=False))
    res, inodes, stop = {}, [], [False]
    delay = rng.uniform(0, spread)
    t0 = time.time()

    def engine():
        time.sleep(delay)
        res["t_start"] = time.time() - t0
        try:
            if mode == "inplace":
                if C.sha(p) != C.sha_bytes(b0):
                    res["engine"] = {"outcome": "refused", "why": "base"}
                else:
                    with open(p, "r+b") as f:
                        f.truncate(0)
                        f.write(b0 + (eline + "\n").encode())
                    res["engine"] = {"outcome": "applied", "why": "in-place"}
            else:
                res["engine"] = st.replace(rel, b0 + (eline + "\n").encode(), C.sha_bytes(b0), "replace", f"c{k:03d}")
        except OSError as ex:
            res["engine"] = {"outcome": "oserror", "why": f"{type(ex).__name__}: {ex}"[:160]}
        res["t_end"] = time.time() - t0

    def watch():
        last = None
        while not stop[0]:
            try:
                s = os.stat(p)
                cur = (s.st_ino, s.st_size, s.st_mtime_ns)
            except FileNotFoundError:
                cur = None
            if cur != last:
                inodes.append((round(time.time() - t0, 4), cur[:2] if cur else None))
                last = cur
            time.sleep(0.0005)
    th, tw = threading.Thread(target=engine), threading.Thread(target=watch, daemon=True)
    tw.start()
    th.start()
    time.sleep(lead)
    ts0 = time.time() - t0
    cdp(port, title, "key", "s", "meta")
    ts1 = time.time() - t0
    th.join()
    time.sleep(1.5)
    toasts = cdp(port, title, "eval", TOASTS) or []
    modal = None
    if any("newer" in t or "changed" in t.lower() for t in toasts if isinstance(t, str)):
        modal = {"text": [t for t in toasts if "newer" in t or "changed" in t.lower()][:2]}
        if k % 2:
            modal["answered"] = "Overwrite"
            modal["clicked"] = click_button(port, title, "Overwrite")
        else:
            modal["answered"] = "File > Revert File"
            r = subprocess.run(["cua-driver", "invoke_menu", json.dumps(
                {"pid": pid, "window_id": WID, "path": ["File", "Revert File"]})], capture_output=True, text=True)
            modal["clicked"] = (r.stdout or r.stderr)[-120:]
        time.sleep(1.5)
    stop[0] = True
    sweep = st.sweep()
    cands = [key for op, key, m in st.candidates() if key == f"c{k:03d}"]
    buf = read(port, title)
    dirty_after = cdp(port, title, "eval", DIRTY)
    where_v, where_e = search(root, rel, vline), search(root, rel, eline)
    with open(p, "rb") as f:
        cur = f.read()
    ebytes = b0 + (eline + "\n").encode()
    final = ("b0" if cur == b0 else "engine" if cur == ebytes else "editor" if cur == b0 + vline.encode() else
             f"other:{len(cur)}:v={vline.encode() in cur}:e={eline.encode() in cur}")
    out = {"k": k, "mode": mode, "delay": round(delay, 3), "lead": lead, "typed": typed,
           "save_sent": [round(ts0, 3), round(ts1, 3)],
           "engine": (res.get("engine") or {}).get("outcome"), "engine_why": (res.get("engine") or {}).get("why"),
           "engine_candidate": (res.get("engine") or {}).get("candidate"),
           "engine_t": [round(res.get("t_start", -1), 3), round(res.get("t_end", -1), 3)],
           "path_changes": inodes[:12], "modal": modal, "final": final, "dirty_after": dirty_after,
           "v_at": where_v, "e_at": where_e, "v_in_buffer": vline in buf, "e_in_buffer": eline in buf,
           "candidate_flagged": bool(cands), "sweep": sweep}
    out["v_lost"] = typed and not where_v and not out["v_in_buffer"]
    out["v_hidden"] = bool(typed and where_v and "path" not in where_v and not out["v_in_buffer"])
    out["v_custody_unflagged"] = "custody" in where_v and not cands
    out["e_applied_but_gone"] = out["engine"] == "applied" and not where_e
    return out


WID = 0


def main():
    global WID
    port, root, rel, n, prefix = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
    spread = float(sys.argv[6]) if len(sys.argv) > 6 else 0.4
    lead = float(sys.argv[7]) if len(sys.argv) > 7 else 0.0
    pid, WID = int(os.environ["PK_CURSOR_PID"]), int(os.environ["PK_CURSOR_WID"])
    title = f"{os.path.basename(rel)} — {os.path.basename(root)}"
    rng = random.Random(23)
    rows, stores = [], {}
    for k in range(1, n + 1):
        r = trial(k, port, title, root, rel, pid, rng, spread, lead,
                  ("exchange", "rename-into-custody", "inplace")[(k - 1) % 3], stores)
        rows.append(r)
        print(json.dumps({x: r.get(x) for x in ("k", "skipped", "mode", "delay", "engine", "engine_why", "final",
                                                 "modal", "v_at", "e_at", "v_in_buffer", "e_in_buffer",
                                                 "dirty_after", "v_lost")}), flush=True)
    with open(prefix + ".json", "w") as f:
        json.dump(rows, f, indent=0)
    done = [r for r in rows if not r.get("skipped")]
    summ = {"trials": len(rows), "skipped": len(rows) - len(done), "typed": sum(r["typed"] for r in done),
            "editor_bytes_lost": sum(r["v_lost"] for r in done),
            "editor_bytes_hidden_in_custody_only": sum(r["v_hidden"] for r in done),
            "editor_bytes_in_custody_unflagged": sum(r["v_custody_unflagged"] for r in done),
            "modal_shown": sum(1 for r in done if r["modal"]),
            "final": {}, "engine": {}, "engine_applied_then_overwritten": sum(r["e_applied_but_gone"] for r in done)}
    for r in done:
        key = f"{r['mode']}:{r['engine']}:{r['engine_why']}:cand={r['engine_candidate']}"
        summ["engine"][key] = summ["engine"].get(key, 0) + 1
        fk = f"{r['engine']}->{r['final']}" + (f" (answer {r['modal']['answered']})" if r["modal"] else "")
        summ["final"][fk] = summ["final"].get(fk, 0) + 1
    with open(prefix + ".txt", "w") as f:
        f.write(json.dumps(summ, indent=1) + "\n")
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
