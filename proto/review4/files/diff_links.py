"""Link differential: implementation A against implementation B on seeded link cases.

    python3 -B diff_links.py [--seed S] [--docs N] [--dests N] [--show K]

Document cases: both extract and resolve every occurrence of a generated body (and header); the lists
must be equal (kind, text, status, target, id, candidates, reason, warnings, fragment, and order).
Destination cases: the resolvers alone on one wikilink text or Markdown destination.
"""
import collections
import json
import random
import sys

import gen_links
import links_a as A
import links_b as B


def run(seed=7, n_docs=10000, n_dests=12000, show=10):
    r = random.Random(seed)
    st = collections.Counter()
    bad = []
    for _ in range(n_docs):
        c = gen_links.case(r)
        try:
            oa = A.occurrences(c["source"], c["header"], c["body"], c["inventory"])
        except Exception as e:  # noqa: BLE001
            oa = "A raised " + repr(e)
        try:
            ob = B.occurrences(c["source"], c["header"], c["body"], c["inventory"])
        except Exception as e:  # noqa: BLE001
            ob = "B raised " + repr(e)
        st["doc-cases"] += 1
        if isinstance(oa, list):
            st["doc-occurrences"] += len(oa)
            for o in oa:
                st["status:" + o["status"]] += 1
                if o["reason"]:
                    st["reason:" + o["reason"]] += 1
        if oa != ob:
            st["disagree-doc"] += 1
            if len(bad) < show:
                bad.append(("doc", c, oa, ob))
    for _ in range(n_dests):
        c = gen_links.dest_case(r)
        st["dest-cases"] += 1
        if "wikilink" in c:
            fa, fb, t = A.resolve_wikilink, B.resolve_wikilink, c["wikilink"]
        else:
            fa, fb, t = A.resolve_markdown, B.resolve_markdown, c["markdown"]
        try:
            ra = fa(c["source"], t, c["inventory"])
        except Exception as e:  # noqa: BLE001
            ra = "A raised " + repr(e)
        try:
            rb = fb(c["source"], t, c["inventory"])
        except Exception as e:  # noqa: BLE001
            rb = "B raised " + repr(e)
        if ra != rb:
            st["disagree-dest"] += 1
            if len(bad) < show * 2:
                bad.append(("dest", c, ra, rb))
    return st, bad


def main():
    a = sys.argv[1:]
    opt = {"--seed": 7, "--docs": 10000, "--dests": 12000, "--show": 10}
    for i in range(0, len(a), 2):
        opt[a[i]] = int(a[i + 1])
    st, bad = run(opt["--seed"], opt["--docs"], opt["--dests"], opt["--show"])
    dis = st["disagree-doc"] + st["disagree-dest"]
    print(json.dumps({"seed": opt["--seed"], "doc_cases": st["doc-cases"], "doc_occurrences": st["doc-occurrences"],
                      "dest_cases": st["dest-cases"], "link_cases_total": st["doc-occurrences"] + st["dest-cases"],
                      "disagreements": dis, "disagree_doc": st["disagree-doc"], "disagree_dest": st["disagree-dest"],
                      "by": {k: v for k, v in sorted(st.items()) if k.startswith(("status:", "reason:"))}}, indent=1))
    for kind, c, ra, rb in bad:
        print("----", kind, "source", c["source"])
        if kind == "doc":
            print("  body:", repr(c["body"])[:500])
            if c["header"]:
                print("  header:", json.dumps(c["header"], ensure_ascii=False)[:300])
            if isinstance(ra, list) and isinstance(rb, list):
                for i in range(max(len(ra), len(rb))):
                    x = ra[i] if i < len(ra) else None
                    y = rb[i] if i < len(rb) else None
                    if x != y:
                        print("   A:", json.dumps(x, ensure_ascii=False))
                        print("   B:", json.dumps(y, ensure_ascii=False))
                        break
            else:
                print("   A:", str(ra)[:300]); print("   B:", str(rb)[:300])
        else:
            print("  text:", repr(c.get("wikilink", c.get("markdown"))))
            print("   A:", json.dumps(ra, ensure_ascii=False)[:400])
            print("   B:", json.dumps(rb, ensure_ascii=False)[:400])
        print("  inv:", json.dumps([(e["path"], e["kind"], e.get("scope"), e.get("aliases"), e.get("name"))
                                     for e in c["inventory"]], ensure_ascii=False)[:600])
    sys.exit(1 if dis else 0)


if __name__ == "__main__":
    main()
