"""PKF 0.11 names (design sheet R40): the portable-name check, the collision key, and the names plainkeep writes.

    unportable(path, note=True)   -> [(component, reason)]   reasons: empty, forbidden-char, control-char,
                                     link-breaker, device-name, leading-dot, trailing-dot-or-space, too-long,
                                     path-too-long, not-nfc
    long_path(path)               -> True above 200 UTF-16 units (a warning, never an error)
    key(name)                     -> the collision key: NFC + full Unicode case fold (Python's casefold, pinned
                                     to UNICODE_VERSION), then NFC again
    collisions(entries)           -> [[names...]] entries of one folder that share a key (`name-collision`)
    name_for(title, folder, existing) -> the basename (no `.md`) plainkeep gives a new note (spec rule, Obsidian suffix)

The check is applied to names plainkeep creates and reported on names it finds; it never renames.
"""
import re
import unicodedata

UNICODE_VERSION = unicodedata.unidata_version      # the pinned case-fold table is this Python's
FORBIDDEN = set('<>:"/\\|?*')
LINK_BREAKERS = set("#^[]|")                         # in note names only (Obsidian's link syntax)
DEVICES = ({"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(10)} | {f"LPT{i}" for i in range(10)}
           | {"COM¹", "COM²", "COM³", "LPT¹", "LPT²", "LPT³"})
MAX_COMPONENT = 255        # UTF-8 bytes
MAX_PATH = 1023            # UTF-8 bytes, vault-relative
WARN_UTF16 = 200


def _ctrl(c):
    o = ord(c)
    return o <= 0x1F or o == 0x7F


def is_device(name):
    """A Windows device name, any case, with or without an extension (`con`, `NUL.txt`, `com¹.md`)."""
    stem = name.split(".", 1)[0].rstrip(" ")
    return stem.upper() in DEVICES


def component_reasons(c, note=False):
    r = []
    if c == "":
        return ["empty"]
    if any(_ctrl(ch) for ch in c):
        r.append("control-char")
    bad = sorted({ch for ch in c if ch in FORBIDDEN})
    if bad:
        r.append("forbidden-char " + "".join(bad))
    if note:
        lb = sorted({ch for ch in c if ch in LINK_BREAKERS and ch not in FORBIDDEN})
        if lb:
            r.append("link-breaker " + "".join(lb))
    if is_device(c):
        r.append("device-name")
    if c.startswith("."):
        r.append("leading-dot")
    if c.endswith(".") or c.endswith(" "):
        r.append("trailing-dot-or-space")
    if len(c.encode("utf-8")) > MAX_COMPONENT:
        r.append("too-long")
    if unicodedata.normalize("NFC", c) != c:
        r.append("not-nfc")
    return r


def unportable(path, note=True):
    """Every reason a vault-relative path is not portable. `note`: the last component is a note's file name,
    so Obsidian's link breakers count (and `.md` is stripped before the trailing-dot test)."""
    out = []
    parts = path.split("/")
    for i, c in enumerate(parts):
        last = i == len(parts) - 1
        n = note and last
        test = c[:-3] if n and c.endswith(".md") else c
        for reason in component_reasons(test, note=n):
            out.append((c, reason))
    if len(path.encode("utf-8")) > MAX_PATH:
        out.append((path, "path-too-long"))
    return out


def long_path(path):
    return len(path.encode("utf-16-le")) // 2 > WARN_UTF16


def key(name):
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", name).casefold())


def collisions(entries):
    groups = {}
    for e in entries:
        groups.setdefault(key(e), []).append(e)
    return [sorted(g) for g in groups.values() if len(g) > 1]


def clean(title):
    """The spec's rule for names plainkeep writes: forbidden characters (and, in note names, link breakers and
    control characters) become a space; runs of whitespace collapse to one; trim; trailing dots removed. Also
    (an addition the spec should state) leading dots removed: a dot name is hidden and reserved (R40). NFC.
    May return ''."""
    s = unicodedata.normalize("NFC", title or "")
    s = "".join(" " if (_ctrl(ch) or ch in FORBIDDEN or ch in LINK_BREAKERS) else ch for ch in s)
    s = re.sub(r"\s+", " ", s).strip()
    while s and (s[0] == "." or s[-1] in ". "):
        s = s.strip(" ").strip(".").strip(" ")
    return s


def _cut(s, limit):
    """Cut `s` at a code point so it is at most `limit` UTF-8 bytes."""
    b = s.encode("utf-8")
    if len(b) <= limit:
        return s
    return clean(b[:max(limit, 0)].decode("utf-8", "ignore")) or "Untitled"


def name_for(title, folder, existing, ext=".md"):
    """The basename (without `ext`) plainkeep writes for a new note titled `title` in `folder`, where
    `existing` holds the names of the folder's entries (files with extension, and folders).

    Forbidden characters become spaces (clean()); an empty result is `Untitled`; a Windows device name gets
    ` note` after its device part (`CON` -> `CON note`); a name that is taken (by collision key) gets Obsidian's
    own suffix, ` 1`, ` 2`, ... Names are NFC."""
    taken = {key(e) for e in existing}
    base = clean(title) or "Untitled"
    if is_device(base):        # ` note` after the device part: `CON` -> `CON note`, `nul.txt` -> `nul note.txt`
        head = base.split(".", 1)[0].rstrip(" ")
        base = head + " note" + base[len(base.split(".", 1)[0]):]
    room = len(ext.encode()) + 6                          # the extension and a " 99999" suffix
    prefix = (folder.strip("/") + "/") if folder and folder.strip("/") else ""
    base = _cut(base, min(MAX_COMPONENT, MAX_PATH - len(prefix.encode("utf-8"))) - room)
    cand, n = base, 0
    while key(cand + ext) in taken or is_device(cand):
        n += 1
        cand = f"{base} {n}"
    return cand
