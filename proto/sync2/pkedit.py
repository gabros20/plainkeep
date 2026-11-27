#!/usr/bin/env python3
"""pkedit: edit a replica's files the way an editor would (plain, non-atomic writes; never touches .pk).
Reads JSON ops, one per line, from stdin:
  {"op":"new","slug":S,"header":{...enc values...},"body":T}   {"op":"set","slug":S,"key":K,"value":V}
  {"op":"unset","slug":S,"key":K}  {"op":"body","slug":S,"text":T}  {"op":"append","slug":S,"section":"Log","line":L}
  {"op":"delete","slug":S}  {"op":"rename","slug":S,"to":S2}  {"op":"raw","slug":S,"text":T}
  {"op":"bulk","n":N,"prefix":P,"start":I}  {"op":"touch","slug":S,"epoch":SECONDS}
Prints a JSON line per op. Usage: pkedit.py -C DIR < ops
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import codec  # noqa: E402
from pksync import dec, split_body, join_body  # noqa: E402


def path_of(root, slug):
    return os.path.join(root, slug + ".md")


def write(root, slug, header, body):
    with open(path_of(root, slug), "w", encoding="utf-8") as f:     # a plain editor save
        f.write(codec.canonical(header, body))


def read(root, slug):
    return codec.parse(open(path_of(root, slug), "rb").read())


def apply(root, o):
    op, slug = o["op"], o.get("slug")
    if op == "new":
        write(root, slug, {k: dec(v) for k, v in o["header"].items()}, o.get("body", ""))
    elif op == "set":
        h, b = read(root, slug)
        h[o["key"]] = dec(o["value"])
        write(root, slug, h, b)
    elif op == "unset":
        h, b = read(root, slug)
        h.pop(o["key"], None)
        write(root, slug, h, b)
    elif op == "body":
        h, b = read(root, slug)
        _, secs = split_body(b)
        write(root, slug, h, join_body(o["text"], secs))
    elif op == "append":
        h, b = read(root, slug)
        main, secs = split_body(b)
        secs.setdefault(o["section"], []).append(o["line"])
        write(root, slug, h, join_body(main, secs))
    elif op == "delete":
        os.remove(path_of(root, slug))
    elif op == "rename":
        os.rename(path_of(root, slug), path_of(root, o["to"]))
    elif op == "raw":
        with open(path_of(root, slug), "w", encoding="utf-8") as f:
            f.write(o["text"])
    elif op == "touch":
        os.utime(path_of(root, slug), (o["epoch"], o["epoch"]))
    elif op == "bulk":
        rnd = random.Random(o.get("seed", 7))
        words = "alpha beta gamma delta kernel vault record sync merge dot clock replica journal".split()
        for i in range(o["start"], o["start"] + o["n"]):
            sl = "%s-%05d" % (o["prefix"], i)
            h = {"type": "note", "id": "pk_%s" % sl, "title": "Note %s %s" % (sl, rnd.choice(words)), "status": "active",
                 "created": "2026-11-26", "tags": rnd.sample(words, 3), "score": codec.Num(str(rnd.randint(1, 999)))}
            body = "# %s\n\n%s\n\n## Log\n2026-11-26 created %s" % (sl, " ".join(rnd.choice(words) for _ in range(45)), sl)
            write(root, sl, h, body)
    else:
        raise SystemExit("unknown op " + op)
    return {"ok": op, "slug": slug}


def main():
    root = "."
    a = sys.argv[1:]
    if a[:1] == ["-C"]:
        root = a[1]
    for line in sys.stdin:
        if line.strip():
            print(json.dumps(apply(root, json.loads(line))))


if __name__ == "__main__":
    main()
