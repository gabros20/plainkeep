"""CLI around gui_common for GUI-driven saves (the GUI step happens between two calls).

  python3 -B probe.py setup <root> <prefix>     write the fixtures (<prefix>_lf.md, _crlf, _cr, _noeol, beta.md),
                                                set the two xattrs on each, take snapshot "0"
  python3 -B probe.py snap  <root> <label>      snapshot every .md file under <root>
  python3 -B probe.py cmp   <root> <a> <b> [out.json]   compare two snapshots, print a summary line per file
  python3 -B probe.py watch <root> <seconds> <out.jsonl> poll names + inodes every 1 ms (run in background)

Snapshots live in <root>-state/, outside the folder the editor sees.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gui_common as G  # noqa: E402


def state(root):
    d = root.rstrip("/") + "-state"
    os.makedirs(d, exist_ok=True)
    return d


def mdfiles(root):
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [x for x in dns if not x.startswith(".")]
        for fn in fns:
            if fn.endswith(".md"):
                out.append(os.path.relpath(os.path.join(dp, fn), root))
    return sorted(out)


def do_snap(root, label):
    s = {}
    for rel in mdfiles(root):
        x = G.snap(os.path.join(root, rel))
        x["data"] = x["data"].hex()
        s[rel] = x
    with open(os.path.join(state(root), f"snap-{label}.json"), "w") as f:
        json.dump(s, f)
    return s


def load(root, label):
    with open(os.path.join(state(root), f"snap-{label}.json")) as f:
        s = json.load(f)
    for v in s.values():
        v["data"] = bytes.fromhex(v["data"])
    return s


def do_cmp(root, a, b, out=None):
    A, B = load(root, a), load(root, b)
    res = {}
    for rel in sorted(set(A) | set(B)):
        if rel not in A or rel not in B:
            res[rel] = {"only_in": a if rel in A else b}
            print(rel, res[rel])
            continue
        r = G.compare(A[rel], B[rel])
        res[rel] = r
        cb, ca = r["census_before"], r["census_after"]
        print(f"{rel:16s} bytes_equal={r['bytes_equal']!s:5s} in_place={r['in_place']!s:5s} "
              f"sigΔ={','.join(r['sig_changed']) or '-':24s} xattr_lost={r['xattrs_lost']} "
              f"eol(crlf,cr,lf) {cb['crlf']},{cb['lone_cr']},{cb['lf']}->{ca['crlf']},{ca['lone_cr']},{ca['lf']} "
              f"final {cb['final_eol']}->{ca['final_eol']} trailws {cb['trailing_ws_lines']}->{ca['trailing_ws_lines']} "
              f"curly {cb['curly']}->{ca['curly']} hdr_eq={r['header_equal']} links_eq={r['links_equal']} "
              f"pkf {r['pkf_before'].get('ok')}->{r['pkf_after'].get('ok', r['pkf_after'].get('code'))} "
              f"hash {r['content_hash_before']}->{r['content_hash_after']}")
        if not r["bytes_equal"]:
            for line in r["diff"][:40]:
                print("    " + line)
    if out:
        G.dumpj(out, res)
    return res


def do_setup(root, prefix):
    os.makedirs(root, exist_ok=True)
    for k, v in G.VARIANTS.items():
        p = os.path.join(root, f"{prefix}_{k}.md")
        G.write(p, v)
        G.set_xattrs(p)
    p = os.path.join(root, "beta.md")
    G.write(p, G.BETA)
    G.set_xattrs(p)
    do_snap(root, "0")
    print("setup", root, mdfiles(root))


def do_watch(root, seconds, out):
    files = {rel: None for rel in mdfiles(root)}
    base = set()
    for dp, dns, fns in os.walk(root):
        for n in dns + fns:
            base.add(os.path.relpath(os.path.join(dp, n), root))
    t0 = time.time()
    with open(out, "a") as f:
        while time.time() - t0 < seconds:
            now = set()
            for dp, dns, fns in os.walk(root):
                for n in dns + fns:
                    now.add(os.path.relpath(os.path.join(dp, n), root))
            for n in sorted(now - base):
                f.write(json.dumps({"t": round(time.time() - t0, 4), "appeared": n}) + "\n")
            for n in sorted(base - now):
                f.write(json.dumps({"t": round(time.time() - t0, 4), "vanished": n}) + "\n")
            base = now
            for rel in list(files):
                try:
                    ino = os.stat(os.path.join(root, rel)).st_ino
                except FileNotFoundError:
                    ino = None
                if ino != files[rel]:
                    f.write(json.dumps({"t": round(time.time() - t0, 4), "file": rel, "ino": ino}) + "\n")
                    files[rel] = ino
            for rel in now:
                if rel.endswith(".md") and rel not in files:
                    files[rel] = None
            f.flush()
            time.sleep(0.001)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "setup":
        do_setup(sys.argv[2], sys.argv[3])
    elif cmd == "snap":
        do_snap(sys.argv[2], sys.argv[3])
    elif cmd == "cmp":
        do_cmp(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5] if len(sys.argv) > 5 else None)
    elif cmd == "watch":
        do_watch(sys.argv[2], float(sys.argv[3]), sys.argv[4])
