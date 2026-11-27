"""Part 3b: a REAL vim save racing a custody replace by the engine (review4/mutation/custody8.Store).

python3 -B vim_race.py [trials] -> raw_race.txt / raw_race.json

Each trial: a 4 MB note with base bytes B0. vim loads it, sleeps 25 ms, appends a unique line VIM-<nonce>
and writes (`w!`, or `w` in the no-bang series). Concurrently, after a random 0-45 ms delay, the engine
replaces the file with B0 + ENGINE-<nonce> through custody (base = sha(B0)), with the volume's exchange
(RENAME_SWAP) or, in the second engine mode, rename-into-custody + no-replace place. Afterwards every copy
of the bytes that exists anywhere is searched: the path, every custody item, vim's leftovers.
vim's bytes are LOST when vim reported success and VIM-<nonce> is nowhere on disk.
A custody item whose bytes are not the expected base must be reported by Store.sweep() as a candidate.
"""
import json
import os
import random
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "review4", "mutation")))
import custody8 as C  # noqa: E402

ROOT = f"/tmp/pk-real-git-vimrace-{os.getpid()}"
BIG = ("filler line for a large note, to widen the race windows\n" * 75000)    # ~4.1 MB


def trial(k, bkc, no_exchange, bang, rng, answer):
    d = os.path.join(ROOT, f"t{k:04d}")
    os.makedirs(d)
    rel = "note.md"
    p = os.path.join(d, rel)
    b0 = ("---\ntype: note\nid: pk_race\n---\n" + BIG).encode()
    with open(p, "wb") as f:
        f.write(b0)
    store = C.Store(d, no_exchange=no_exchange, sync=False)
    nonce = os.urandom(4).hex()
    vline, eline = f"VIM-{nonce}", f"ENGINE-{nonce}"
    e = b0 + (eline + "\n").encode()
    res = {}

    def engine():
        time.sleep(rng.uniform(0, 0.045))
        try:
            res["engine"] = store.replace(rel, e, C.sha_bytes(b0), "replace", f"k{k}")
        except OSError as ex:
            import traceback
            tb = traceback.extract_tb(ex.__traceback__)
            where = " <- ".join(f"{os.path.basename(f.filename)}:{f.lineno}:{f.name}" for f in tb[-3:])
            res["engine"] = {"outcome": "oserror", "why": f"{type(ex).__name__} at {where}"}
    t = threading.Thread(target=engine)
    cmd = ["vim", "-Nu", "NONE", "-i", "NONE", "-es", "--cmd", f"set bkc={bkc} noswf",
           "-c", "sleep 25m", "-c", f"$put ='{vline}'", "-c", "w!" if bang else "w",
           "-c", "call writefile([&modified ? 'NOT-SAVED' : 'SAVED'], '../vimstate-%d')" % k, "-c", "q!", rel]
    t.start()
    r = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=60,
                       input=("y\n" * 20) if answer == "y" else "")
    t.join()
    try:
        vstate = open(os.path.join(ROOT, "vimstate-%d" % k)).read().strip()
    except FileNotFoundError:
        vstate = "no-state"
    sweep = store.sweep()
    where_v, where_e = [], []
    for dp, dns, fns in os.walk(d):
        for fn in fns:
            full = os.path.join(dp, fn)
            if fn.endswith(".pkc.json"):
                continue
            try:
                data = open(full, "rb").read()
            except OSError:
                continue
            tag = "path" if full == p else ("custody" if "/custody/" in full else "other:" + fn)
            if vline.encode() in data:
                where_v.append(tag)
            if eline.encode() in data:
                where_e.append(tag)
    cands = len(store.candidates())
    out = {"bkc": bkc, "exchange": not no_exchange, "bang": bang, "answer": answer, "vim_state": vstate,
           "vim_rc": r.returncode,
           "vim_msg": (r.stdout + r.stderr).strip()[-160:], "engine": res.get("engine", {}).get("outcome"),
           "engine_why": res.get("engine", {}).get("why"), "v_at": where_v, "e_at": where_e,
           "custody_candidates": cands, "sweep": sweep}
    out["vim_lost"] = vstate == "SAVED" and not where_v
    out["v_only_in_custody"] = where_v == ["custody"]
    out["v_in_custody_not_flagged"] = "custody" in where_v and cands == 0
    out["engine_applied_but_e_gone"] = out["engine"] == "applied" and not where_e
    return out


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    os.makedirs(ROOT)
    rng = random.Random(7)
    rows = []
    k = 0
    for bkc in ("yes", "no", "auto"):
        for no_ex in (False, True):
            for bang, answer in ((True, "y"), (True, "none"), (False, "y")):
                for _ in range(n if answer == "y" and bang else n // 2):
                    k += 1
                    rows.append(trial(k, bkc, no_ex, bang, rng, answer))
    with open(os.path.join(HERE, "raw_race.json"), "w") as f:
        json.dump(rows, f, indent=0)
    lines = []
    groups = {}
    for r in rows:
        g = (r["bkc"], "exchange" if r["exchange"] else "rename-into-custody", "w!" if r["bang"] else "w",
             "answer-y" if r["answer"] == "y" else "no-answer")
        s = groups.setdefault(g, {"trials": 0, "vim_saved": 0, "vim_declined": 0, "vim_lost": 0, "v_path": 0,
                                  "v_only_custody": 0, "v_custody_unflagged": 0, "engine": {},
                                  "engine_applied_e_gone": 0, "both_kept": 0})
        s["trials"] += 1
        s["vim_saved" if r["vim_state"] == "SAVED" else "vim_declined"] += 1
        s["vim_lost"] += r["vim_lost"]
        s["v_path"] += "path" in r["v_at"]
        s["v_only_custody"] += r["v_only_in_custody"]
        s["v_custody_unflagged"] += r["v_in_custody_not_flagged"]
        s["engine"][f"{r['engine']}:{r['engine_why']}"] = s["engine"].get(f"{r['engine']}:{r['engine_why']}", 0) + 1
        s["engine_applied_e_gone"] += r["engine_applied_but_e_gone"]
        s["both_kept"] += bool(r["v_at"]) and bool(r["e_at"])
    for g, s in groups.items():
        lines.append(f"bkc={g[0]:4s} {g[1]:20s} {g[2]:2s} {g[3]:9s} " + json.dumps(s))
    msgs = sorted({r["vim_msg"] for r in rows if r["vim_msg"]})
    lines.append("vim messages when it refused: " + json.dumps(msgs)[:600])
    txt = "\n".join(lines) + "\n"
    with open(os.path.join(HERE, "raw_race.txt"), "w") as f:
        f.write(txt)
    print(txt)
    with open(os.path.join(HERE, "roots.txt"), "a") as f:
        f.write(ROOT + "\n")


if __name__ == "__main__":
    main()
