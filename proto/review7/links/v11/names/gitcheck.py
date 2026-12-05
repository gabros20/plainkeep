"""Real test on this Mac: what APFS merges, and what git does with colliding names on a case-insensitive,
normalisation-insensitive file system. Works ONLY inside the scratch directory given as argv[1] (it creates
<scratch>/apfs-probe and <scratch>/git; refuses to run if they exist). Git runs isolated from the user's config
(GIT_CONFIG_GLOBAL=/dev/null, GIT_CONFIG_NOSYSTEM=1, no hooks). No network.

Usage: python3 -B gitcheck.py <scratch dir>  -> prints a JSON-ish report (run_all.py saves it)."""
import hashlib
import json
import os
import subprocess
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import portable11 as pk  # noqa: E402

NFC = lambda s: unicodedata.normalize("NFC", s)  # noqa: E731
NFD = lambda s: unicodedata.normalize("NFD", s)  # noqa: E731
OUT = []


def say(label, obj=""):
    s = label if obj == "" else f"{label}: {json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str)}"
    print(s)
    OUT.append(s)


def esc(s):
    return " ".join(f"U+{ord(c):04X}" for c in s) if any(ord(c) > 0x7E for c in s) else s


# ------------------------------------------------------------------------------------------- APFS
PAIRS = [
    ("case", "Notes.md", "notes.md"),
    ("NFC vs NFD", NFC("Café.md"), NFD("Café.md")),
    ("folder case", "Projects", "projects"),
    ("sharp s vs ss (full fold only)", "Straße.md", "Strasse.md"),
    ("capital sharp s U+1E9E vs sharp s", "ẞ.md", "ß.md"),
    ("ligature fi U+FB01 vs fi (full fold only)", "ﬁle.md", "file.md"),
    ("final sigma vs sigma", "ς.md", "σ.md"),
    ("Kelvin sign U+212A vs k", "K.md", "k.md"),
    ("Ohm sign U+2126 vs omega", "Ω.md", "ω.md"),
    ("dotted capital I U+0130 vs i + U+0307", "İ.md", "i̇.md"),
    ("titlecase DZ U+01C5 vs dz U+01C6", "ǅ.md", "ǆ.md"),
    ("alpha+ypogegrammeni U+1FB3 vs alpha iota (full fold)", "ᾳ.md", "αι.md"),
    ("long s U+017F vs s", "ſ.md", "s.md"),
    ("Cherokee U+13A0 vs U+AB70", "Ꭰ.md", "ꭰ.md"),
    ("Garay U+10D50 vs U+10D70 (Unicode 16.0 pair)", "\U00010d50.md", "\U00010d70.md"),
    ("Cyrillic U+1C89 vs U+1C8A (Unicode 16.0 pair)", "Ᲊ.md", "ᲊ.md"),
]


def apfs_probe(root):
    os.makedirs(root)
    rows = []
    for n, (label, a, b) in enumerate(PAIRS):
        d = os.path.join(root, f"p{n:02d}")
        os.makedirs(d)
        pa = os.path.join(d, a)
        if a.endswith(".md"):
            with open(pa, "x") as f:
                f.write("a")
        else:
            os.makedirs(pa)
        same = os.path.exists(os.path.join(d, b))
        try:
            if b.endswith(".md"):
                with open(os.path.join(d, b), "x") as f:
                    f.write("b")
            else:
                os.makedirs(os.path.join(d, b))
            created = True
        except (FileExistsError, OSError):
            created = False
        listing = sorted(os.listdir(d))
        key_says = {v: pk.collision_key(a, v) == pk.collision_key(b, v) for v in pk.KEY_VARIANTS}
        rows.append({"pair": label, "a": esc(a), "b": esc(b), "apfs_same_file": same and not created,
                     "listing": [esc(x) for x in listing], "key_d145_collides": key_says["d145"],
                     "key_as_written_collides": key_says["as-written"]})
    return rows


# -------------------------------------------------------------------------------------------- git
def git(repo, *args, inp=None, check=True):
    env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.invalid",
               GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.invalid",
               GIT_AUTHOR_DATE="2026-11-29T12:00:00Z", GIT_COMMITTER_DATE="2026-11-29T12:00:00Z")
    p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "advice.detachedHead=false"] + list(args),
                       cwd=repo, input=inp, capture_output=True, env=env)
    if check and p.returncode:
        raise RuntimeError(f"git {args}: {p.stderr.decode(errors='replace')}")
    return p


def note(nid, title):
    return f"---\nid: {nid}\n---\n# {title}\n".encode()


MAIN = {
    "Kitchen plan.md": b"# Kitchen plan\n",
    NFC("Résumé ideas.md"): b"# R\xc3\xa9sum\xc3\xa9 ideas\n",
    "メモ.md": "# メモ\n".encode(),
    "Notes.md": note("pk_notesupperaaaaaaaaaa", "Notes (upper)"),
    "Projects/Plan.md": note("pk_projectsupperaaaaaa", "Plan"),
    NFC("Café.md"): note("pk_cafenfcaaaaaaaaaaaaa", "Café (NFC)"),
}
COLLIDE_ADD = {
    "notes.md": note("pk_noteslowerbbbbbbbbbb", "notes (lower)"),
    NFD("Café.md"): note("pk_cafenfdbbbbbbbbbbbbb", "Café (NFD)"),
    "projects/Other.md": note("pk_projectslowerbbbbbb", "Other"),
}


def commit_tree(repo, files, parent=None, msg="x"):
    idx = os.path.join(repo, ".git", "tmp-index")
    if os.path.exists(idx):
        os.rename(idx, idx + ".old")         # never delete: moved aside inside the scratch repo
    env_idx = {"GIT_INDEX_FILE": idx}
    recs = b""
    for path, data in sorted(files.items()):
        sha = git(repo, "hash-object", "-w", "--stdin", inp=data).stdout.decode().strip()
        recs += f"100644 {sha}\t".encode() + path.encode("utf-8") + b"\0"
    os.environ.update(env_idx)
    try:
        git(repo, "-c", "core.precomposeunicode=false", "update-index", "-z", "--index-info", inp=recs)
        tree = git(repo, "write-tree").stdout.decode().strip()
    finally:
        del os.environ["GIT_INDEX_FILE"]
    args = ["commit-tree", tree, "-m", msg] + (["-p", parent] if parent else [])
    return git(repo, *args).stdout.decode().strip()


def worktree(repo):
    out = []
    for dp, dns, fns in os.walk(repo):
        dns[:] = [d for d in dns if d != ".git"]
        for fn in fns:
            out.append(os.path.relpath(os.path.join(dp, fn), repo))
    return sorted(out)


def snapshot(repo):
    snap = {}
    for p in worktree(repo):
        full = os.path.join(repo, p)
        st = os.stat(full)
        with open(full, "rb") as f:
            data = f.read()
        snap[p] = (st.st_ino, st.st_mtime_ns, hashlib.sha256(data).hexdigest()[:12])
    return snap


def engine_scan(repo, index):
    """A read-only plainkeep scan: path -> id. Never writes, never deletes (checked by snapshots)."""
    before = snapshot(repo)
    new = {}
    for p in worktree(repo):
        with open(os.path.join(repo, p), "rb") as f:
            text = f.read().decode("utf-8", "replace")
        ids = [l[3:].strip() for l in text.split("\n")[1:4] if l.startswith("id: ")] if text.startswith("---\n") else []
        new[p] = ids
    after = snapshot(repo)
    seen = {i for ids in new.values() for i in ids}
    prev = {i for ids in index.values() for i in ids}
    res = {"files_changed_by_scan": sum(1 for p in before if before.get(p) != after.get(p)) +
           len(set(after) - set(before)),
           "deletes_issued": 0, "id_writes": 0,
           "paths": {esc(p): v for p, v in sorted(new.items())},
           "ids_not_in_working_tree_now": sorted(prev - seen),
           "ids_new_in_working_tree": sorted(seen - prev),
           "same_path_now_shows_other_id": sorted(esc(p) for p in new if p in index and index[p] and new[p] and
                                                  index[p] != new[p])}
    return new, res


def tree_names(repo, ref):
    raw = git(repo, "-c", "core.quotepath=false", "ls-tree", "-r", "-z", "--name-only", ref).stdout
    return [x.decode("utf-8") for x in raw.split(b"\0") if x]


def index_names(repo):
    raw = git(repo, "-c", "core.quotepath=false", "ls-files", "-z").stdout
    return [x.decode("utf-8") for x in raw.split(b"\0") if x]


def status(repo):
    p = git(repo, "-c", "core.quotepath=false", "status", "--porcelain=v1", "-uall", check=False)
    return p.stdout.decode("utf-8", "replace").splitlines()


def portability(names):
    return {"name-collision": [[f, k, [esc(n) for n in ns]] for f, k, ns in pk.collisions(names)],
            "name-unportable": {esc(n): [r for _, r, s in pk.check_path(n) if s == "name-unportable"]
                                for n in names if any(s == "name-unportable" for _, _, s in pk.check_path(n))}}


def git_test(root):
    os.makedirs(root)
    repo = os.path.join(root, "repo")
    os.makedirs(repo)
    git(repo, "init", "-q", "-b", "main")
    cfg = {k: git(repo, "config", "--get", k, check=False).stdout.decode().strip()
           for k in ("core.ignorecase", "core.precomposeunicode")}
    say("repo config written by git init on this Mac", cfg)
    c1 = commit_tree(repo, MAIN, msg="main: valid names")
    case_add = {k: v for k, v in COLLIDE_ADD.items() if k != NFD("Café.md")}
    c2 = commit_tree(repo, dict(MAIN, **COLLIDE_ADD), parent=c1, msg="collide: case, NFC/NFD, folder case pairs")
    c3 = commit_tree(repo, dict(MAIN, **case_add), parent=c1, msg="collide-case: case and folder case pairs")
    c4 = commit_tree(repo, dict(MAIN, **{NFD("Café.md"): COLLIDE_ADD[NFD("Café.md")]}), parent=c1,
                     msg="collide-nfd: NFC/NFD pair")
    for ref, c in (("main", c1), ("collide", c2), ("collide-case", c3), ("collide-nfd", c4)):
        git(repo, "update-ref", f"refs/heads/{ref}", c)
    say("tree names on branch collide (git ls-tree)", [esc(n) for n in tree_names(repo, "collide")])
    say("portability + collision check on the TREE of collide", portability(tree_names(repo, "collide")))

    steps = [("checkout -f main", ["checkout", "-q", "-f", "main"]),
             ("checkout collide-case", ["checkout", "collide-case"]),
             ("checkout main", ["checkout", "main"]),
             ("checkout collide-case again", ["checkout", "collide-case"]),
             ("checkout main again", ["checkout", "main"]),
             ("checkout collide-nfd", ["checkout", "collide-nfd"]),
             ("checkout collide (all pairs)", ["checkout", "collide"]),
             ("checkout -f collide", ["checkout", "-f", "collide"]),
             ("checkout main after -f collide", ["checkout", "main"]),
             ("checkout -f main", ["checkout", "-f", "main"])]
    run_steps(repo, steps)
    # a clone of the colliding branch: git's own collision warning
    p = git(root, "clone", "-q", "-b", "collide", repo, "clone", check=False)
    clone = os.path.join(root, "clone")
    say("clone -b collide: exit", p.returncode)
    say("clone -b collide: stderr", p.stderr.decode("utf-8", "replace").strip())
    run_steps(clone, [("clone: no-op status", ["status", "--short"]), ("clone: checkout main", ["checkout", "main"]),
                      ("clone: checkout collide", ["checkout", "collide"])])

    # core.ignorecase=false on a case-insensitive FS (the "trick"): what does checkout do then?
    git(repo, "config", "core.ignorecase", "false")
    git(repo, "checkout", "-q", "-f", "main", check=False)
    run_steps(repo, [("[ignorecase=false] checkout collide-case", ["checkout", "collide-case"]),
                     ("[ignorecase=false] checkout -f collide-case", ["checkout", "-f", "collide-case"]),
                     ("[ignorecase=false] checkout main", ["checkout", "main"])])
    git(repo, "config", "core.ignorecase", "true")


def peek(repo):
    out = {}
    for name in ("Notes.md", "notes.md", NFC("Café.md"), NFD("Café.md")):
        full = os.path.join(repo, name)
        if os.path.exists(full):
            with open(full, "rb") as f:
                out[f"open({esc(name)})"] = f.read().decode().split("\n")[1]
    for d in ("Projects", "projects"):
        full = os.path.join(repo, d)
        if os.path.isdir(full):
            out[f"listdir({d})"] = sorted(os.listdir(full))
    return out


def run_steps(repo, steps):
    index = {}
    totals = {"deletes": 0, "id_writes": 0, "files_changed_by_scan": 0, "scans": 0}
    for label, args in steps:
        p = git(repo, *args, check=False)
        say(f"[{label}] exit {p.returncode}; stderr", p.stderr.decode("utf-8", "replace").strip())
        wt = worktree(repo)
        say(f"[{label}] HEAD", git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.decode().strip())
        say(f"[{label}] working tree (os.walk)", [esc(x) for x in wt])
        say(f"[{label}] what a lookup by each name returns (id line)", peek(repo))
        say(f"[{label}] git status --porcelain", status(repo))
        say(f"[{label}] index names (git ls-files)", [esc(x) for x in index_names(repo)])
        say(f"[{label}] portability + collision on the WORKING TREE", portability(wt))
        say(f"[{label}] portability + collision on the INDEX", portability(index_names(repo)))
        index, res = engine_scan(repo, index)
        totals["files_changed_by_scan"] += res["files_changed_by_scan"]
        totals["scans"] += 1
        say(f"[{label}] engine scan", res)
    say("engine totals over the scans", totals)


def main(scratch):
    scratch = os.path.abspath(scratch)
    probe, groot = os.path.join(scratch, "apfs-probe"), os.path.join(scratch, "git")
    if os.path.exists(probe) or os.path.exists(groot):
        sys.exit(f"refusing: {probe} or {groot} exists (move it aside with `trash` first)")
    say("git", subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip())
    say("python", sys.version.split()[0] + " unicode " + unicodedata.unidata_version)
    rows = apfs_probe(probe)
    say("APFS probe: is the FS case-insensitive (Notes.md vs notes.md same file)", rows[0]["apfs_same_file"])
    for r in rows:
        say("APFS pair", r)
    git_test(groot)
    return OUT


if __name__ == "__main__":
    main(sys.argv[1])
