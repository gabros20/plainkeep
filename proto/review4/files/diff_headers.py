"""Header differential: implementation A against implementation B on a seeded corpus.

    python3 -B diff_headers.py [--seed S] [--valid N] [--mutated N] [--show K]

For every document both must agree on: accept/reject, error code and line, the value model, the raw
body, the canonical bytes and the content hash. For accepted documents it also checks, on A and B
separately, that the canonical form re-parses to the same model and is a fixed point (idempotence).
Exit status 1 when there is any disagreement.
"""
import collections
import json
import sys

import gen_headers
import header_a as A
import header_b as B


def run(seed=20, n_valid=30000, n_mut=30000, show=8):
    stats = collections.Counter()
    bad = []
    for i, d in enumerate(gen_headers.corpus(seed, n_valid, n_mut)):
        ra, rb = A.parse(d), B.parse(d)
        stats["docs"] += 1
        stats["ok" if ra.get("ok") else "err:" + ra.get("code", "?")] += 1
        problem = None
        if ra != rb:
            problem = ("parse", ra, rb)
        elif ra["ok"]:
            ca, cb = A.canonical(ra["header"], ra["body"]), B.canonical(rb["header"], rb["body"])
            if ca != cb:
                problem = ("canonical", ca, cb)
            elif A.content_hash(ca) != B.content_hash(cb):
                problem = ("hash", ca, cb)
            else:
                for name, M in (("A", A), ("B", B)):
                    re = M.parse(ca.encode("utf-8"))
                    if not re["ok"] or re["header"] != _model_sorted(ra["header"], M) \
                            or M.canonical(re["header"], re["body"]) != ca:
                        problem = ("idempotence-" + name, ca, re)
                        break
        if problem:
            stats["disagree:" + problem[0]] += 1
            if len(bad) < show:
                bad.append((d, problem))
    return stats, bad


def _model_sorted(header, M):
    """The canonical form reorders keys; compare as the canonical order."""
    first = ("type", "id", "title", "kind", "status")
    d = dict((k, v) for k, v in header)
    keys = [k for k in first if k in d] + sorted(k for k in d if k not in first)
    return [[k, _canon_val(d[k], M)] for k in keys]


def _canon_val(v, M):
    return v


def main():
    a = sys.argv[1:]
    opt = {"--seed": 20, "--valid": 30000, "--mutated": 30000, "--show": 8}
    for i in range(0, len(a), 2):
        opt[a[i]] = int(a[i + 1])
    stats, bad = run(opt["--seed"], opt["--valid"], opt["--mutated"], opt["--show"])
    dis = sum(v for k, v in stats.items() if k.startswith("disagree"))
    print(json.dumps({"seed": opt["--seed"], "documents": stats["docs"], "accepted": stats["ok"],
                      "rejected": stats["docs"] - stats["ok"], "disagreements": dis,
                      "by_code": {k: v for k, v in sorted(stats.items()) if k.startswith("err:")},
                      "by_kind": {k: v for k, v in stats.items() if k.startswith("disagree")}}, indent=1))
    for d, p in bad:
        print("----", repr(d))
        print("  ", p[0])
        print("   A:", repr(p[1])[:400])
        print("   B:", repr(p[2])[:400])
    sys.exit(1 if dis else 0)


if __name__ == "__main__":
    main()
