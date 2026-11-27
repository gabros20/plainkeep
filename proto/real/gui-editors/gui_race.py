"""A REAL GUI editor save racing an engine custody replace (review4/mutation/custody8.Store).

python3 -B gui_race.py <editor: typora|cursor> <root> <rel> <pid> <window_id> <trials> <out-prefix>

Precondition: <root>/<rel> is open, clean, in the editor window (pid, window_id), and that editor is the
FRONTMOST app (pid-targeted key events only land in the key window of the active app; nothing is sent
with global input, so a keystroke can never reach another app).

Each trial:
  1. the file is reset in place to B0 (header + ~20 KB of filler (PK_FILLER paragraphs) + a per-trial line); the editor, clean,
     reloads it silently (checked: the base line must appear in the editor's AX text);
  2. Cmd+Down, then the editor types "TYP-<nonce>" at the end (pid-targeted); or, with PK_AX_EDIT=1
     (Typora default), no keystroke at all: a task checkbox "- [ ] race-task-<nonce>" is toggled through
     accessibility and the save is File > Save through the menu (the editor need not be frontmost);
  3. the engine thread waits U(0, spread) s and replaces the file with B0 + "ENGINE-<nonce>" through
     custody (base = sha(B0); trials cycle: exchange / rename-into-custody + no-replace place / and, as a
     CONTROL that is not custody, a plain in-place rewrite of the same inode), while
     the main thread sends Cmd+S to the editor at t = 0;
  4. after 2.5 s the editor window is inspected for a modal (sheet / dialog / notification text);
     a modal is answered alternately with the "keep my text" choice and the "reload" choice, and the
     editor is told to save again;
  5. every copy of the bytes that exists anywhere is searched: the path, custody, other files in the
     folder (editor temp/backup leftovers), and the editor's own buffer (AX text).
The editor's bytes are LOST when TYP-<nonce> is in no file and not in the buffer. They are HIDDEN when
they are only in custody (flagged or not) while the editor shows the engine's text.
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

FILLER = "".join(f"filler paragraph {i:05d} for a larger note, to widen the race windows\n\n"
                 for i in range(int(os.environ.get("PK_FILLER", "300"))))


def cua(tool, args, timeout=30):
    r = subprocess.run(["cua-driver", tool, json.dumps(args)], capture_output=True, text=True, timeout=timeout)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {"raw": (r.stdout + r.stderr)[-300:]}


def front():
    r = subprocess.run(["lsappinfo", "info", "-only", "name", subprocess.run(
        ["lsappinfo", "front"], capture_output=True, text=True).stdout.strip()], capture_output=True, text=True)
    return r.stdout.split('"')[1] if '"' in r.stdout else r.stdout.strip()


def ax(pid, wid, n=40):
    d = cua("get_window_state", {"pid": pid, "window_id": wid, "include_screenshot": False, "max_elements": n})
    return d


def ax_text(d):
    return "\n".join(str(e.get("value", "")) + " " + str(e.get("label", "")) for e in d.get("elements", []))


def modal_buttons(d):
    out = {}
    for e in d.get("elements", []):
        if e.get("role") == "AXButton" and e.get("label"):
            out[e["label"]] = e["element_token"]
    roles = {e.get("role") for e in d.get("elements", [])}
    return out, ("AXSheet" in roles or "AXDialog" in roles)


def search(root, rel, needle):
    where = []
    for dp, dns, fns in os.walk(root):
        for fn in fns:
            full = os.path.join(dp, fn)
            if fn.endswith(".pkc.json"):
                continue
            try:
                with open(full, "rb") as f:
                    data = f.read()
            except OSError:
                continue
            if needle.encode() in data:
                tag = "path" if full == os.path.join(root, rel) else (
                    "custody" if "/custody/" in full else "other:" + os.path.relpath(full, root))
                where.append(tag)
    return where


EDITORS = {
    # what a "keep my text" and a "reload" answer look like for each editor's modal
    # Typora: its own reload prompt (OK / Cancel) and NSDocument's save-conflict sheet
    # (Save Anyway / Revert / Save As...)
    "typora": {"keep": ["Cancel", "Save Anyway"], "reload": ["OK", "Revert"], "end": ["cmd", "down"],
               "resave_after": {"Cancel": True, "OK": False, "Save Anyway": False, "Revert": False}},
    "cursor": {"keep": ["Overwrite", "Save As..."], "reload": ["Revert", "Discard", "Compare"],
               "end": ["cmd", "down"]},
}


def trial(k, ed, root, rel, pid, wid, store, rng, spread, mode):
    no_exchange = mode == "rename-into-custody"
    p = os.path.join(root, rel)
    nonce = os.urandom(4).hex()
    task = f"- [ ] race-task-{nonce}\n\n" if ed.get("ax_edit") else ""
    b0 = (f"---\ntype: note\nid: pk_gui_race\ntitle: Race\n---\n# Race\n\n{task}{FILLER}base-{k:03d}-{nonce}\n").encode()
    with open(p, "wb") as f:                                  # in place: the clean editor reloads it
        f.write(b0)
    t_ok = time.time()
    reloaded = False
    while time.time() - t_ok < 8:
        time.sleep(0.4)
        if f"base-{k:03d}-{nonce}" in ax_text(ax(pid, wid, AXN)):
            reloaded = True
            break
    if not reloaded:
        return {"k": k, "skipped": "editor did not reload B0"}
    vline, eline = f"TYP-{nonce}", f"ENGINE-{nonce}"
    if ed.get("ax_edit"):
        # background-only edit: toggle the task checkbox through accessibility (no keystrokes at all)
        vline = f"- [x] race-task-{nonce}"
        d = ax(pid, wid, 60)
        box = [e for e in d.get("elements", []) if e.get("role") == "AXCheckBox"]
        if not box:
            return {"k": k, "skipped": "no checkbox"}
        cua("click", {"pid": pid, "element_token": box[0]["element_token"]})
        time.sleep(0.3)
        d = ax(pid, wid, 60)
        typed = any(e.get("role") == "AXCheckBox" and str(e.get("value")) == "1" for e in d.get("elements", []))
    else:
        typed = None
    if typed is None and front() != ed["app"] and ed.get("activate"):
        cua("invoke_menu", {"pid": pid, "window_id": wid, "path": ed["activate"]})
        time.sleep(0.5)
    if typed is None and front() != ed["app"]:
        return {"k": k, "skipped": "editor not frontmost: " + front()}
    for keys in ([] if typed is not None else ed.get("to_end", [ed["end"]])):
        if len(keys) == 1:
            cua("press_key", {"pid": pid, "window_id": wid, "key": keys[0]})
        else:
            cua("hotkey", {"pid": pid, "window_id": wid, "keys": keys})
    if typed is None:
        if ed.get("newline"):
            cua("press_key", {"pid": pid, "window_id": wid, "key": "return"})
        cua("type_text", {"pid": pid, "window_id": wid, "text": " " + vline})
        typed = vline in ax_text(ax(pid, wid, AXN))
    with open(p, "rb") as f:
        pre = f.read()
    if pre != b0:
        return {"k": k, "skipped": "file changed before the race (an autosave?)", "typed": typed,
                "pre_has_v": vline.encode() in pre}
    res = {}
    delay = rng.uniform(0, spread)
    st = store_for(store, no_exchange)
    t0 = time.time()

    def engine():
        time.sleep(delay)
        res["t_start"] = time.time() - t0
        try:
            if mode == "inplace":       # control: a plain in-place rewrite, no custody, same inode
                if C.sha(p) != C.sha_bytes(b0):
                    res["engine"] = {"outcome": "refused", "why": "base"}
                else:
                    with open(p, "r+b") as f:
                        f.truncate(0)
                        f.write(b0 + (eline + "\n").encode())
                    res["engine"] = {"outcome": "applied", "why": "in-place", "candidate": None}
            else:
                res["engine"] = st.replace(rel, b0 + (eline + "\n").encode(), C.sha_bytes(b0), "replace", f"k{k:03d}")
        except OSError as ex:
            res["engine"] = {"outcome": "oserror", "why": f"{type(ex).__name__}: {ex}"[:160]}
        res["t_end"] = time.time() - t0

    inodes = []
    stop = [False]

    def watch():
        last = None
        while not stop[0]:
            try:
                s = os.stat(p)
                cur = (s.st_ino, s.st_size)
            except FileNotFoundError:
                cur = None
            if cur != last:
                inodes.append((round(time.time() - t0, 4), cur))
                last = cur
            time.sleep(0.0005)
    th = threading.Thread(target=engine)
    tw = threading.Thread(target=watch, daemon=True)
    tw.start()
    th.start()
    time.sleep(float(os.environ.get("PK_LEAD", "0")))   # PK_LEAD > 0: the engine may land seconds before the save
    ts0 = time.time() - t0
    save(ed, pid, wid)
    ts1 = time.time() - t0
    th.join()
    modal = None
    t_poll = time.time()
    while True:
        time.sleep(0.5)
        d = ax(pid, wid, AXN)
        buttons, sheet = modal_buttons(d)
        if sheet or any(b in buttons for b in ed["keep"] + ed["reload"]) or time.time() - t_poll > 4:
            break
    want = ed["keep"] if k % 2 else ed["reload"]
    if sheet or any(b in buttons for b in ed["keep"] + ed["reload"]):
        modal = {"buttons": sorted(buttons), "text": [str(e.get("value") or e.get("label"))[:160]
                                                    for e in d.get("elements", [])
                                                    if e.get("role") in ("AXStaticText",) and
                                                    ("change" in str(e.get("value", "")).lower() or
                                                     "newer" in str(e.get("value", "")).lower() or
                                                     "disk" in str(e.get("value", "")).lower())][:3]}
        choice = next((b for b in want if b in buttons), None)
        modal["answered"] = choice
        if choice:
            cua("click", {"pid": pid, "element_token": buttons[choice]})
            time.sleep(1.0)
            if ed.get("resave_after", {}).get(choice, True):
                save(ed, pid, wid)
            time.sleep(2.0)
            d2 = ax(pid, wid, AXN)
            b2, s2 = modal_buttons(d2)
            modal["after"] = sorted(b2) if s2 else None
    stop[0] = True
    sweep = st.sweep()
    cands = [key for op, key, m in st.candidates() if key == f"k{k:03d}"]
    dbuf = ax(pid, wid, AXN)
    buf = ax_text(dbuf)
    if ed.get("ax_edit"):
        boxes = [str(e.get("value")) for e in dbuf.get("elements", []) if e.get("role") == "AXCheckBox"]
        buf += "\n" + (vline if boxes[:1] == ["1"] else "")
    where_v, where_e = search(root, rel, vline), search(root, rel, eline)
    out = {"k": k, "mode": mode, "delay": round(delay, 3),
           "typed": typed, "cmd_s": [round(ts0, 3), round(ts1, 3)],
           "engine": (res.get("engine") or {}).get("outcome"), "engine_why": (res.get("engine") or {}).get("why"),
           "engine_candidate": (res.get("engine") or {}).get("candidate"),
           "engine_t": [round(res.get("t_start", -1), 3), round(res.get("t_end", -1), 3)],
           "path_changes": inodes[:12], "modal": modal,
           "v_at": where_v, "e_at": where_e, "v_in_buffer": vline in buf, "e_in_buffer": eline in buf,
           "candidate_flagged": bool(cands), "sweep": sweep}
    with open(p, "rb") as f:
        cur = f.read()
    ebytes = b0 + (eline + "\n").encode()
    vb = b0.replace(b"- [ ] race-task", b"- [x] race-task", 1) if ed.get("ax_edit") else None
    out["final"] = ("b0" if cur == b0 else "engine" if cur == ebytes else "editor" if cur == vb else
                    "editor+engine" if vb is not None and cur == vb + (eline + "\n").encode() else
                    f"other:{len(cur)}:v={vline.encode() in cur}:e={eline.encode() in cur}")
    out["v_lost"] = typed and not where_v and not out["v_in_buffer"]
    out["v_lost_from_disk"] = typed and not where_v
    out["v_hidden"] = typed and where_v and "path" not in where_v and not out["v_in_buffer"]
    out["v_only_custody"] = typed and where_v == ["custody"]
    out["v_custody_unflagged"] = "custody" in where_v and not cands
    out["e_applied_but_gone"] = out["engine"] == "applied" and not where_e
    return out


def save(ed, pid, wid):
    if ed.get("save_menu"):
        cua("invoke_menu", {"pid": pid, "window_id": wid, "path": ed["save_menu"]})
    else:
        cua("hotkey", {"pid": pid, "window_id": wid, "keys": ["cmd", "s"]})


_stores = {}
AXN = int(os.environ.get("PK_AXN", "1500"))


def store_for(root, no_exchange):
    if no_exchange not in _stores:
        _stores[no_exchange] = C.Store(root, no_exchange=no_exchange, sync=False)
    return _stores[no_exchange]


def main():
    edname, root, rel, pid, wid, n, prefix = sys.argv[1:8]
    spread = float(sys.argv[8]) if len(sys.argv) > 8 else 1.0
    pid, wid, n = int(pid), int(wid), int(n)
    ed = dict(EDITORS[edname])
    ed["app"] = {"typora": "Typora", "cursor": "Cursor"}[edname]
    ed["newline"] = edname == "cursor"
    if edname == "typora":
        ed["to_end"] = [["cmd", "down"], ["down"], ["down"], ["cmd", "down"]]
        ed["activate"] = ["Window", "Bring All to Front"]
        if os.environ.get("PK_AX_EDIT", "1") == "1":
            ed["ax_edit"] = True                 # checkbox toggle via AX + File > Save via the menu
            ed["save_menu"] = ["File", "Save"]
    rng = random.Random(11)
    rows = []
    for k in range(1, n + 1):
        r = trial(k, ed, root, rel, pid, wid, root, rng, spread,
                  mode=("exchange", "rename-into-custody", "inplace")[(k - 1) % 3])
        rows.append(r)
        print(json.dumps({x: r.get(x) for x in ("k", "skipped", "mode", "delay", "typed", "engine", "engine_why",
                                                 "engine_candidate", "modal", "v_at", "e_at", "v_in_buffer",
                                                 "e_in_buffer", "v_lost", "v_hidden", "candidate_flagged")}),
              flush=True)
        if r.get("skipped", "").startswith("editor not frontmost"):
            time.sleep(5)
        if r.get("modal") and r["modal"].get("after"):
            print("a modal is still open after answering: stopping", flush=True)
            break
    with open(prefix + ".json", "w") as f:
        json.dump(rows, f, indent=0)
    done = [r for r in rows if not r.get("skipped")]
    summ = {"trials": len(rows), "skipped": len(rows) - len(done),
            "typed": sum(r["typed"] for r in done),
            "editor_bytes_lost": sum(r["v_lost"] for r in done),
            "editor_bytes_lost_from_disk": sum(r["v_lost_from_disk"] for r in done),
            "editor_bytes_hidden_in_custody_only": sum(bool(r["v_hidden"]) for r in done),
            "editor_bytes_in_custody_unflagged": sum(r["v_custody_unflagged"] for r in done),
            "modal_shown": sum(1 for r in done if r["modal"]),
            "engine": {}, "engine_applied_then_overwritten": sum(r["e_applied_but_gone"] for r in done),
            "both_on_disk": sum(1 for r in done if r["v_at"] and r["e_at"])}
    for r in done:
        key = f"{r['mode']}:{r['engine']}:{r['engine_why']}:cand={r['engine_candidate']}"
        summ["engine"][key] = summ["engine"].get(key, 0) + 1
    with open(prefix + ".txt", "w") as f:
        f.write(json.dumps(summ, indent=1) + "\n")
        for r in rows:
            f.write(json.dumps({x: r.get(x) for x in ("k", "skipped", "mode", "delay", "typed", "cmd_s", "engine",
                                                     "engine_why", "engine_candidate", "engine_t", "path_changes",
                                                     "modal", "v_at", "e_at", "v_in_buffer", "e_in_buffer",
                                                     "v_lost", "v_hidden", "candidate_flagged", "final")}) + "\n")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
