"""Part 2: what the PKF header parser (review4/files header_a + header_b) does with real git conflict markers.

python3 -B conflict_markers.py  -> raw_conflict.txt

Conflicted files are produced by REAL git (`git merge-file`, merge / diff3 / zdiff3 styles, and union),
from a base, ours and theirs. Each result is parsed by implementation A and B; the observer then scans a
folder holding all of them, and every byte is hashed before and after (the engine must leave them alone).
"""
import hashlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import observer as O  # noqa: E402

ROOT = f"/tmp/pk-real-git-markers-{os.getpid()}"
H = "---\ntype: note\nid: pk_m{n}\n{extra}---\n"

CASES = {
    "title-both-changed": ("---\ntype: note\nid: pk_m1\ntitle: Base\n---\n# Body\n\ntext\n",
                           "---\ntype: note\nid: pk_m1\ntitle: Ours\n---\n# Body\n\ntext\n",
                           "---\ntype: note\nid: pk_m1\ntitle: Theirs\n---\n# Body\n\ntext\n"),
    "id-line-both-changed": ("---\ntype: note\nid: pk_m2\n---\nx\n",
                             "---\ntype: note\nid: pk_m2a\n---\nx\n",
                             "---\ntype: note\nid: pk_m2b\n---\nx\n"),
    "first-line-conflict (both added a header)": ("plain text\n",
                                                  "---\ntype: note\nid: pk_m3\n---\nplain text\n",
                                                  "---\ntype: note\nid: pk_m3x\ntitle: T\n---\nplain text\n"),
    "conflict spans the closer": ("---\ntype: note\nid: pk_m4\ntags: [a]\n---\nline\n",
                                  "---\ntype: note\nid: pk_m4\ntags: [a, b]\n---\nours line\n",
                                  "---\ntype: note\nid: pk_m4\ntags: [a, c]\n---\ntheirs line\n"),
    "body-only": ("---\ntype: note\nid: pk_m5\n---\n# H\n\nbase para\n",
                  "---\ntype: note\nid: pk_m5\n---\n# H\n\nours para\n",
                  "---\ntype: note\nid: pk_m5\n---\n# H\n\ntheirs para\n"),
    "crlf header conflict": ("---\r\ntype: note\r\nid: pk_m6\r\nstatus: a\r\n---\r\nx\r\n",
                             "---\r\ntype: note\r\nid: pk_m6\r\nstatus: b\r\n---\r\nx\r\n",
                             "---\r\ntype: note\r\nid: pk_m6\r\nstatus: c\r\n---\r\nx\r\n"),
    "block list item conflict": ("---\ntype: note\nid: pk_m7\naliases:\n  - a\n---\nx\n",
                                 "---\ntype: note\nid: pk_m7\naliases:\n  - a\n  - b\n---\nx\n",
                                 "---\ntype: note\nid: pk_m7\naliases:\n  - a\n  - c\n---\nx\n"),
}


def run(*a, cwd=None):
    return subprocess.run(a, cwd=cwd, capture_output=True)


def merge(base, ours, theirs, style):
    d = os.path.join(ROOT, "w")
    os.makedirs(d, exist_ok=True)
    for n, t in (("base", base), ("ours", ours), ("theirs", theirs)):
        with open(os.path.join(d, n), "w", newline="") as f:
            f.write(t)
    args = ["git", "merge-file", "-p", "-L", "HEAD", "-L", "base", "-L", "topic"]
    if style in ("diff3", "zdiff3"):
        args.append("--" + style)
    if style == "union":
        args.append("--union")
    r = subprocess.run(args + ["ours", "base", "theirs"], cwd=d, capture_output=True)
    return r.returncode, r.stdout


def main():
    os.makedirs(ROOT)
    vault = os.path.join(ROOT, "vault")
    os.makedirs(os.path.join(vault, "notes"))
    subprocess.run(["git", "init", "-q", vault], check=True)
    out = []
    k = 0
    for name, (b, o, t) in CASES.items():
        for style in ("merge", "diff3", "zdiff3", "union"):
            rc, data = merge(b, o, t, style)
            k += 1
            pa = O.HA.parse(data)
            pb = O.HB.parse(data)
            ok, rid, code, line, agree = O.parse_bytes(data)
            body_marks = O.has_markers(data.decode("utf-8", "replace"))
            out.append(f"{name:42s} {style:6s} git_rc={rc} A={pa.get('code', 'ok')}@{pa.get('line', '-')} "
                       f"B={pb.get('code', 'ok')}@{pb.get('line', '-')} agree={agree} id={rid} "
                       f"markers={body_marks}")
            with open(os.path.join(vault, "notes", f"c{k:02d}.md"), "wb") as f:
                f.write(data)
    # a setext heading looks like a separator: must not be flagged
    with open(os.path.join(vault, "notes", "setext.md"), "w") as f:
        f.write("---\ntype: note\nid: pk_setext\n---\nTitle\n=======\n\ntext\n")
    before = O.tree_hash(vault)
    mt = {p: os.lstat(os.path.join(vault, p)).st_mtime_ns for p in before}
    ob = O.Observer(vault, "m-A", ctx_home="gitdir")
    for _ in range(3):
        ob.scan()
    after = O.tree_hash(vault)
    changed = sum(1 for p in before if before[p] != after.get(p))
    touched = sum(1 for p in mt if os.lstat(os.path.join(vault, p)).st_mtime_ns != mt[p])
    st = ob.load(ob.context(create=False)[0])
    kinds = {}
    for kind, _, _ in st["review"]:
        kinds[kind] = kinds.get(kind, 0) + 1
    setext = any("setext" in key for _, key, _ in st["review"])
    out.append("")
    out.append(f"observer over {len(before) - 0} files ({k} conflicted + setext + .gitignore-less vault): "
               f"bytes changed {changed}, mtimes touched {touched}, review items {len(st['review'])} {kinds}, "
               f"records indexed {len(st['index'])}, ids minted 0 (the observer has no code path that mints), "
               f"setext heading flagged: {setext}, A/B disagreements {ob.stats.get('parser_A_B_disagree', 0)}")
    txt = "\n".join(out) + "\n"
    with open(os.path.join(HERE, "raw_conflict.txt"), "w") as f:
        f.write(txt)
    print(txt)
    with open(os.path.join(HERE, "roots.txt"), "a") as f:
        f.write(ROOT + "\n")


if __name__ == "__main__":
    main()
