"""Where device state (.plainkeep/: vault.sqlite, engine/<context>/) may live, by carrier (R21).

Rule (amended, see RESULTS A9): device state lives INSIDE the vault only when EVERY carrier that
replicates the vault folder is positively known to exclude `.plainkeep/`; otherwise it lives OUTSIDE,
keyed by vault id, context id and a local lock key. Detection is by path name and by files the carrier
itself keeps in the vault (.git, .obsidian, .stfolder/.stignore) plus the Dropbox ignore attribute;
nothing is read inside iCloud containers (~/Library/Mobile Documents is matched by NAME only).

Positive exclusion evidence:
  git          `git check-ignore -q .plainkeep` succeeds (local git, no network)
  Obsidian Sync  dot-folders are never synced (core plugin `sync` enabled in .obsidian/core-plugins.json)
  Syncthing    .stfolder marker at the folder root and an .stignore line that ignores .plainkeep
  Dropbox      xattr com.dropbox.ignored=1 (classic) or com.apple.fileprovider.ignore#P=1 (File Provider)
               on <vault>/.plainkeep
Cannot exclude (or cannot be checked by name): iCloud Drive (Mobile Documents, CloudStorage/iCloud*),
iCloud "Desktop & Documents" (~/Desktop, ~/Documents: indistinguishable by name), OneDrive, Google
Drive, Box and any other ~/Library/CloudStorage provider.
"""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path


def _xattr(path, name):
    r = subprocess.run(["xattr", "-p", name, str(path)], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def _ancestors(p):
    p = Path(p)
    return [p] + list(p.parents)


def _stignore_excludes(stignore):
    try:
        lines = Path(stignore).read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    hit = False
    for ln in lines:
        s = ln.strip()
        if not s or s.startswith("//"):
            continue
        if s.startswith("#include"):
            return None                 # cannot evaluate an included file by name alone
        if s.startswith("!") and "plainkeep" in s:
            return False
        s = re.sub(r"^\((\?[di])+\)", "", s)
        if s.rstrip("/") in (".plainkeep", "/.plainkeep", "**/.plainkeep", ".plainkeep/**", "/.plainkeep/**"):
            hit = True
    return hit


def detect(vault, home=None):
    vault = Path(os.path.abspath(vault))
    home = Path(home or os.path.expanduser("~"))
    pk = vault / ".plainkeep"
    found = []

    def add(name, excludes, evidence):
        found.append({"carrier": name, "excludes_plainkeep": excludes, "evidence": evidence})

    rel = None
    try:
        rel = vault.relative_to(home)
    except ValueError:
        pass
    parts = rel.parts if rel else ()
    # iCloud and other File Provider locations: by NAME only
    if parts[:2] == ("Library", "Mobile Documents"):
        add("icloud-drive", False, f"under ~/Library/Mobile Documents/{parts[2] if len(parts) > 2 else ''}")
    elif parts[:2] == ("Library", "CloudStorage") and len(parts) > 2:
        prov = parts[2]
        if prov.lower().startswith("icloud"):
            add("icloud-drive", False, f"under ~/Library/CloudStorage/{prov}")
        elif prov.lower().startswith("dropbox"):
            pass                         # handled below with the ignore attribute
        else:
            add("cloudstorage:" + prov.split("-")[0].lower(), None, f"under ~/Library/CloudStorage/{prov}")
    elif parts[:1] in (("Desktop",), ("Documents",)):
        add("icloud-desktop-and-documents?", None,
            f"under ~/{parts[0]}: iCloud 'Desktop & Documents' cannot be told apart by name")
    # Dropbox
    in_dropbox = (parts[:1] and parts[0].lower().startswith("dropbox")) or \
                 (parts[:2] == ("Library", "CloudStorage") and len(parts) > 2 and parts[2].lower().startswith("dropbox")) or \
                 any((a / ".dropbox").is_file() for a in _ancestors(vault))
    if in_dropbox:
        classic = _xattr(pk, "com.dropbox.ignored") if pk.exists() else None
        fp = _xattr(pk, "com.apple.fileprovider.ignore#P") if pk.exists() else None
        ign = (classic == "1") or (fp == "1")
        add("dropbox", ign, f"com.dropbox.ignored={classic!r} com.apple.fileprovider.ignore#P={fp!r} on .plainkeep")
    # git
    for a in _ancestors(vault):
        if (a / ".git").exists():
            r = subprocess.run(["git", "-C", str(vault), "check-ignore", "-q", ".plainkeep/"], capture_output=True)
            add("git", r.returncode == 0, f"repository at {a}; check-ignore exit {r.returncode}")
            break
    # Syncthing
    for a in _ancestors(vault):
        if (a / ".stfolder").exists():
            ex = _stignore_excludes(a / ".stignore")
            if ex and a != vault:
                ex = None                # a pattern at an outer root: we only evaluate root-anchored names
            add("syncthing", ex, f"folder root {a}; .stignore {'present' if (a / '.stignore').exists() else 'absent'}")
            break
    # Obsidian Sync
    cp = vault / ".obsidian" / "core-plugins.json"
    if cp.is_file():
        try:
            v = json.loads(cp.read_text(encoding="utf-8"))
            on = v.get("sync") is True if isinstance(v, dict) else "sync" in v
        except (OSError, ValueError):
            on = False
        if on:
            add("obsidian-sync", True, "core plugin 'sync' enabled; Obsidian Sync never syncs dot-folders")
    inside = all(c["excludes_plainkeep"] is True for c in found)
    return {"vault": str(vault), "carriers": found, "placement": "inside" if inside else "outside",
            "reason": ("no carrier, or every carrier excludes .plainkeep/" if inside else
                       "a carrier replicates the vault folder and is not known to exclude .plainkeep/: " +
                       ", ".join(c["carrier"] for c in found if c["excludes_plainkeep"] is not True))}


def lock_key(vault):
    """Local, never shared: the vault root's (device, inode). A move on one volume keeps it; a copy, a
    restore or a second checkout gets a new one, so it never reuses another copy's state (PKF 3.2)."""
    st = os.stat(vault)
    return hashlib.sha256(f"{st.st_dev}:{st.st_ino}".encode()).hexdigest()[:16]


def state_dir(vault, vault_id, context_id, base=None, home=None):
    """Where .plainkeep/ lives for this vault on this device."""
    d = detect(vault, home)
    if d["placement"] == "inside":
        return Path(vault) / ".plainkeep", d
    base = Path(base or os.path.expanduser("~/Library/Application Support/plainkeep"))
    for bad in ("Mobile Documents", "CloudStorage"):
        if bad in base.parts:
            raise ValueError("device state base must not be in a synced location")
    p = base / "vaults" / vault_id / "contexts" / context_id / lock_key(vault)
    return p, d
