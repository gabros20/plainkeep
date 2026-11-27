"""R21: where .plainkeep/ lives, by carrier. All fixtures are folders under /tmp with a FAKE home; the
iCloud cases only use the NAME 'Library/Mobile Documents' inside that fake home. Nothing is read or
written under the real ~/Library/Mobile Documents.

Run: python3 -B test_carrier.py
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import carrier  # noqa: E402

TMP = tempfile.mkdtemp(prefix="pk-review4-tables-carrier-", dir="/tmp")
HOME = os.path.join(TMP, "home")
OUT = {}


def vault(*rel, plainkeep=True):
    p = os.path.join(HOME, *rel)
    os.makedirs(p, exist_ok=True)
    if plainkeep:
        os.makedirs(os.path.join(p, ".plainkeep"), exist_ok=True)
    return p


def run(*a, cwd=None):
    return subprocess.run(list(a), cwd=cwd, capture_output=True, text=True)


def test_detection_matrix():
    cases = {}

    def case(name, path, expect):
        d = carrier.detect(path, HOME)
        cases[name] = {"placement": d["placement"], "carriers": [(c["carrier"], c["excludes_plainkeep"]) for c in d["carriers"]]}
        assert d["placement"] == expect, (name, d)

    case("plain local folder", vault("vaults", "plain"), "inside")
    g = vault("vaults", "git-ignored")
    run("git", "init", "-q", cwd=g)
    open(os.path.join(g, ".gitignore"), "w").write(".plainkeep/\n")
    case("git, .plainkeep ignored", g, "inside")
    g2 = vault("vaults", "git-not-ignored")
    run("git", "init", "-q", cwd=g2)
    case("git, not ignored", g2, "outside")
    o = vault("vaults", "obsidian-sync")
    os.makedirs(os.path.join(o, ".obsidian"))
    open(os.path.join(o, ".obsidian", "core-plugins.json"), "w").write(json.dumps({"sync": True, "graph": True}))
    case("Obsidian Sync on", o, "inside")
    o2 = vault("vaults", "obsidian-no-sync")
    os.makedirs(os.path.join(o2, ".obsidian"))
    open(os.path.join(o2, ".obsidian", "core-plugins.json"), "w").write(json.dumps(["file-explorer", "graph"]))
    case("Obsidian without Sync (old list format)", o2, "inside")
    s = vault("vaults", "syncthing-ignored")
    os.makedirs(os.path.join(s, ".stfolder"))
    open(os.path.join(s, ".stignore"), "w").write("// device state\n(?d).plainkeep\n")
    case("Syncthing, .stignore has (?d).plainkeep", s, "inside")
    s2 = vault("vaults", "syncthing-plain")
    os.makedirs(os.path.join(s2, ".stfolder"))
    case("Syncthing, no .stignore", s2, "outside")
    s3 = vault("vaults", "syncthing-include")
    os.makedirs(os.path.join(s3, ".stfolder"))
    open(os.path.join(s3, ".stignore"), "w").write("#include .stglobalignore\n")
    case("Syncthing, .stignore uses #include", s3, "outside")
    db = vault("Dropbox", "vault")
    case("Dropbox, no ignore attribute", db, "outside")
    run("xattr", "-w", "com.dropbox.ignored", "1", os.path.join(db, ".plainkeep"))
    case("Dropbox, com.dropbox.ignored=1", db, "inside")
    dbf = vault("Library", "CloudStorage", "Dropbox", "vault")
    run("xattr", "-w", "com.apple.fileprovider.ignore#P", "1", os.path.join(dbf, ".plainkeep"))
    case("Dropbox (File Provider), ignore#P=1", dbf, "inside")
    case("iCloud Drive by name", vault("Library", "Mobile Documents", "com~apple~CloudDocs", "Vault"), "outside")
    case("Obsidian's iCloud container by name", vault("Library", "Mobile Documents", "iCloud~md~obsidian", "Documents", "V"), "outside")
    ic = vault("Library", "Mobile Documents", "iCloud~md~obsidian", "Documents", "V2")
    os.makedirs(os.path.join(ic, ".obsidian"))
    open(os.path.join(ic, ".obsidian", "core-plugins.json"), "w").write(json.dumps({"sync": True}))
    case("iCloud + Obsidian Sync", ic, "outside")
    case("~/Documents (Desktop & Documents unknown)", vault("Documents", "Vault"), "outside")
    case("OneDrive (CloudStorage)", vault("Library", "CloudStorage", "OneDrive-Personal", "Vault"), "outside")
    OUT["detection"] = cases


def test_state_outside_keyed():
    base = os.path.join(TMP, "appsupport", "plainkeep")
    v = vault("Library", "Mobile Documents", "com~apple~CloudDocs", "Keyed")
    p1, d = carrier.state_dir(v, "pk_vault", "ctx_main", base, HOME)
    p_ctx, _ = carrier.state_dir(v, "pk_vault", "ctx_branch", base, HOME)
    moved = os.path.join(os.path.dirname(v), "Keyed-renamed")
    os.rename(v, moved)
    p_moved, _ = carrier.state_dir(moved, "pk_vault", "ctx_main", base, HOME)
    copy = os.path.join(os.path.dirname(v), "Keyed-copy")
    run("cp", "-R", moved, copy)
    p_copy, _ = carrier.state_dir(copy, "pk_vault", "ctx_main", base, HOME)
    try:
        carrier.state_dir(moved, "pk_vault", "ctx_main", os.path.join(HOME, "Library", "Mobile Documents", "x"), HOME)
        bad_base = "accepted"
    except ValueError as e:
        bad_base = str(e)
    plain = vault("vaults", "plain2")
    p_in, _ = carrier.state_dir(plain, "pk_vault", "ctx_main", base, HOME)
    OUT["state dirs"] = {"iCloud vault": os.path.relpath(p1, TMP), "other context": os.path.relpath(p_ctx, TMP),
                         "after a move (same volume)": os.path.relpath(p_moved, TMP),
                         "a copy of the folder": os.path.relpath(p_copy, TMP), "base inside iCloud": bad_base,
                         "plain folder": os.path.relpath(p_in, TMP)}
    assert str(p1).startswith(base) and p1 != p_ctx and p1 == p_moved and p1 != p_copy
    assert "synced" in bad_base and str(p_in) == os.path.join(plain, ".plainkeep")


def test_this_repository_by_name():
    """The real repository path, by name and its own .git only (read-only)."""
    repo = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    d = carrier.detect(repo)
    OUT["this repository"] = {"placement": d["placement"], "carriers": d["carriers"]}


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as x:  # noqa: BLE001
                fails += 1
                print(f"FAIL {name}: {x!r}")
    print(json.dumps(OUT, indent=1, ensure_ascii=False, default=str))
    n = sum(1 for k in globals() if k.startswith("test_"))
    print(f"{n - fails}/{n} pass; temporary files: {TMP}")
    sys.exit(1 if fails else 0)
