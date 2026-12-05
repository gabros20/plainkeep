"""Shared test helpers: scratch folders (outside the repo) and file writing."""
import itertools
import os
import shutil

SCRATCH = os.environ.get(
    "R5_SCRATCH",
    "/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/"
    "a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/r5-files")
_n = itertools.count()


def scratch(name):
    p = os.path.join(SCRATCH, f"{os.getpid()}-{next(_n)}-{name}")
    os.makedirs(p)
    return p


def mk(root, files):
    for rel, data in files.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode())


def copy_tree(src, dst, skip_device_state=True):
    ign = shutil.ignore_patterns(".plainkeep") if skip_device_state else None
    shutil.copytree(src, dst, ignore=ign, dirs_exist_ok=True)
