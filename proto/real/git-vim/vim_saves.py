"""Part 3a: how REAL vim saves a note, under each relevant option. python3 -B vim_saves.py -> raw_vim.txt/json

vim is driven non-interactively: vim -Nu NONE -i NONE -es --cmd '<options>' -c '<edit>' -c 'wq'.
For every save we record: inode before/after (in place vs a new file), which parts of the Core r8 sec. 4.7
catch-up signature changed (size, mtime_ns, ctime_ns, inode), whether two xattrs survive (a custom one and
Finder tags), whether a hard link still sees the new bytes, whether a symlink stays a symlink, what vim
left in the folder (backup `~`, swap `.swp`, the `4913` probe), the exact byte change, and whether the
PKF content hash (canonical form) changed. The observer then catches the change up.
"""
import itertools
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import observer as O  # noqa: E402

ROOT = f"/tmp/pk-real-git-vim-{os.getpid()}"
BASE = "---\ntype: note\nid: pk_vim\ntitle: Vim\n---\n# Vim\n\nfirst line\n"
XA = ("org.plainkeep.test", "com.apple.metadata:_kMDItemUserTags")


def xattrs(p):
    r = subprocess.run(["xattr", p], capture_output=True, text=True)
    return sorted(x for x in r.stdout.split("\n") if x)


def setx(p):
    for a in XA:
        subprocess.run(["xattr", "-w", a, "v-" + a[-4:], p], check=True)


def chash(data):
    r = O.HA.parse(data)
    if not r["ok"]:
        return "ERR:" + r["code"]
    return O.HA.content_hash(O.HA.canonical(r["header"], r["body"]))[:12]


def sig(st):
    return {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns, "ino": st.st_ino}


def vim(path, opts, edit, cwd):
    log = os.path.join(cwd, ".dirlog")
    cmd = ["vim", "-Nu", "NONE", "-i", "NONE", "-es", "--cmd", "set " + opts,
           "-c", f"call writefile(readdir('.'), '{log}')"]
    if edit:
        cmd += ["-c", edit]
    cmd += ["-c", "wq"]
    r = subprocess.run(cmd + [os.path.basename(path)], cwd=cwd, capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=30)
    try:
        with open(log) as f:
            during = [x for x in f.read().split("\n") if x and x != ".dirlog"]
        os.unlink(log)
    except FileNotFoundError:
        during = None
    return r.returncode, during, (r.stdout + r.stderr).strip()[-200:]


def one(case, opts, edit, content=BASE, link=None):
    d = os.path.join(ROOT, case)
    os.makedirs(d)
    p = os.path.join(d, "note.md")
    with open(p, "w", newline="") as f:
        f.write(content)
    setx(p)
    target = p
    if link == "hardlink":
        os.link(p, os.path.join(d, "other-name.md"))
    if link == "symlink":
        real = os.path.join(d, "real.md")
        os.rename(p, real)
        os.symlink("real.md", p)
        target = real
    ob = O.Observer(d, "m-A", ctx_home="vault")
    ob.scan()
    before_bytes = open(target, "rb").read()
    st0 = os.stat(target)
    x0 = xattrs(target)
    rc, during, msg = vim(p, opts, edit, d)
    st1 = os.stat(target)
    after_bytes = open(target, "rb").read()
    x1 = xattrs(target)
    ob.scan()
    s = ob.load(ob.context(create=False)[0])
    rec = {"case": case, "opts": opts, "edit": edit, "link": link, "vim_rc": rc,
           "in_place": st0.st_ino == st1.st_ino,
           "changed": [k for k in ("size", "mtime_ns", "ctime_ns", "ino") if sig(st0)[k] != sig(st1)[k]],
           "xattrs_before": x0, "xattrs_after": x1, "xattrs_lost": sorted(set(x0) - set(x1)),
           "folder_during_vim": sorted(set(during or []) - {"note.md", "other-name.md", "real.md"}),
           "left_behind": sorted(set(os.listdir(d)) - {"note.md", "other-name.md", "real.md", ".plainkeep"}),
           "bytes_equal": before_bytes == after_bytes,
           "final_eol_before": before_bytes.endswith(b"\n"), "final_eol_after": after_bytes.endswith(b"\n"),
           "crlf_after": b"\r\n" in after_bytes,
           "content_hash_changed": chash(before_bytes) != chash(after_bytes),
           "observer_rid": s["index"].get("pk_vim"), "observer_items": len(s["review"]), "msg": msg}
    if link == "hardlink":
        rec["hardlink_sees_new_bytes"] = open(os.path.join(d, "other-name.md"), "rb").read() == after_bytes
        rec["nlink_after"] = os.stat(target).st_nlink
    if link == "symlink":
        rec["still_symlink"] = os.path.islink(p)
    return rec


def main():
    os.makedirs(ROOT)
    out = []
    k = 0
    edit = "$put ='added by vim'"
    for bkc, wb, swf in itertools.product(("yes", "no", "auto"), ("wb", "nowb"), ("swf", "noswf")):
        k += 1
        out.append(one(f"m{k:02d}", f"bkc={bkc} {wb} nobk {swf}", edit))
    for bkc in ("yes", "no", "auto"):
        k += 1
        out.append(one(f"m{k:02d}", f"bkc={bkc} wb nobk swf", edit, link="hardlink"))
        k += 1
        out.append(one(f"m{k:02d}", f"bkc={bkc} wb nobk swf", edit, link="symlink"))
        k += 1
        out.append(one(f"m{k:02d}", f"bkc={bkc} wb bk swf", edit))            # 'backup' kept
    noeol = BASE.rstrip("\n")
    for bkc in ("yes", "no"):
        for fx in ("fixeol", "nofixeol"):
            k += 1
            out.append(one(f"m{k:02d}", f"bkc={bkc} {fx}", None, content=noeol))   # open and save, no edit
    for bkc in ("yes", "no"):
        k += 1
        out.append(one(f"m{k:02d}", f"bkc={bkc}", "set ff=dos", content=BASE))     # LF file saved as dos
        k += 1
        out.append(one(f"m{k:02d}", f"bkc={bkc}", edit, content=BASE.replace("\n", "\r\n")))  # CRLF kept
    ver = subprocess.run(["vim", "--version"], capture_output=True, text=True).stdout.split("\n")[0]
    feat = subprocess.run(["vim", "-Nu", "NONE", "-i", "NONE", "-es", "-c",
                           "call writefile([has('xattr'), has('acl'), &fsync], '/dev/stdout')", "-c", "q"],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout.split()
    with open(os.path.join(HERE, "raw_vim.json"), "w") as f:
        json.dump({"vim": ver, "has_xattr_acl_fsync": feat, "saves": out}, f, indent=1)
    lines = [f"{ver}; has('xattr'), has('acl'), &fsync = {feat}"]
    for r in out:
        extra = ""
        if "hardlink_sees_new_bytes" in r:
            extra += f" hardlink_sees_new={r['hardlink_sees_new_bytes']} nlink={r['nlink_after']}"
        if "still_symlink" in r:
            extra += f" still_symlink={r['still_symlink']}"
        lines.append(f"{r['case']} {r['opts']:28s} {(r['edit'] or '(no edit)')[:14]:14s} link={str(r['link']):8s} "
                     f"rc={r['vim_rc']} in_place={str(r['in_place']):5s} sigΔ={','.join(r['changed']):26s} "
                     f"xattr_lost={len(r['xattrs_lost'])} during={r['folder_during_vim']} left={r['left_behind']} "
                     f"eol {r['final_eol_before']}->{r['final_eol_after']} crlf={r['crlf_after']} "
                     f"hashΔ={r['content_hash_changed']} obs={r['observer_rid']} items={r['observer_items']}{extra}")
    txt = "\n".join(lines) + "\n"
    with open(os.path.join(HERE, "raw_vim.txt"), "w") as f:
        f.write(txt)
    print(txt)
    with open(os.path.join(HERE, "roots.txt"), "a") as f:
        f.write(ROOT + "\n")


if __name__ == "__main__":
    main()
