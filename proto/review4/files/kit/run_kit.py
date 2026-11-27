"""Run the Files conformance kit.

    python3 -B kit/run_kit.py            the standalone kit reader (reader.py) on every vector it covers
    python3 -B kit/run_kit.py --impl a   implementation A (header_a, links_a, adopt) on every vector
    python3 -B kit/run_kit.py --impl b   implementation B (header_b, links_b) on every vector it covers
"""
import json
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent
V = KIT / "vectors"


def load(impl):
    if impl == "kit":
        import reader as R
        return dict(parse=R.parse, canonical=R.canonical, content_hash=R.content_hash, revision=R.revision,
                    external_id=R.external_id, record_id=R.record_id, wiki=R.resolve_wikilink, md=R.resolve_markdown,
                    occurrences=None, classify=lambda p, a, u: R.classify(p, a, u))
    sys.path.insert(0, str(KIT.parent))
    if impl == "a":
        import header_a as H
        import links_a as L
        import adopt
        cls = lambda p, a, u: adopt.classify(p, {"adopted": a, "unmanaged": u})[0]  # noqa: E731
    else:
        import header_b as H
        import links_b as L
        cls = None
    return dict(parse=H.parse, canonical=H.canonical, content_hash=H.content_hash, revision=H.revision,
                external_id=H.external_id, record_id=getattr(H, "record_id", None), wiki=L.resolve_wikilink, md=L.resolve_markdown,
                occurrences=L.occurrences, classify=cls)


def main():
    impl = sys.argv[sys.argv.index("--impl") + 1] if "--impl" in sys.argv else "kit"
    f = load(impl)
    res = {"pass": 0, "fail": 0, "skipped": 0}
    fails = []

    def check(name, got, exp):
        if got == exp:
            res["pass"] += 1
        else:
            res["fail"] += 1
            if len(fails) < 10:
                fails.append((name, got, exp))

    for v in json.loads((V / "header.json").read_text(encoding="utf-8")):
        data = bytes.fromhex(v["input_hex"]) if "input_hex" in v else v["input"].encode("utf-8")
        r = f["parse"](data)
        e = v["expect"]
        if not e["ok"]:
            check(v["name"], r, e)
            continue
        got = {"ok": r.get("ok"), "header": r.get("header"), "body": r.get("body")}
        if r.get("ok"):
            c = f["canonical"](r["header"], r["body"])
            got.update(canonical=c, content_hash=f["content_hash"](c))
            if "revision" in e:
                got["revision"] = f["revision"](v["slug"], got["content_hash"])
        check(v["name"], got, e)
    ext = json.loads((V / "external_id.json").read_text(encoding="utf-8"))
    for v in ext["id"]:                                       # imported from proto/review4/tables/id_vectors.json
        try:
            got = f["external_id"](v["vault"], v["claim"])
        except ValueError as e:
            got = "error:" + str(e)
        check("extid " + v["claim"], got, v["id"])
    for v in ext["ingest"]:
        if f["record_id"] is None:
            res["skipped"] += 1
            continue
        try:
            got = f["record_id"](v["vault"], v["external_ids"], v["claim"], v["explicit_id"])
        except ValueError as e:
            got = "error:" + str(e)
        check("ingest " + v["name"], got, v["expect"])
    for v in json.loads((V / "revision_vectors.json").read_text(encoding="utf-8")):  # from proto/review4/tables
        p = f["parse"](v["file"].encode("utf-8"))
        h = f["content_hash"](f["canonical"](p["header"], p["body"])) if p.get("ok") else None
        check("rev " + v["name"], (h, f["revision"](v["slug"], h) if h else None), (v["hash"], v["rev"]))
    links = json.loads((V / "links.json").read_text(encoding="utf-8"))
    for v in links["destination"]:
        if "wikilink" in v:
            got = f["wiki"](v["source"], v["wikilink"], v["inventory"])
        else:
            got = f["md"](v["source"], v["markdown"], v["inventory"])
        check("dest " + repr(v.get("wikilink", v.get("markdown"))), got, v["expect"])
    for v in links["document"]:
        if f["occurrences"] is None:
            res["skipped"] += 1
            continue
        check("doc " + v.get("name", v["body"][:40]), f["occurrences"](v["source"], v["header"], v["body"], v["inventory"]),
              v["expect"])
    for v in json.loads((V / "globs.json").read_text(encoding="utf-8")):
        if f["classify"] is None:
            res["skipped"] += 1
            continue
        check("glob " + v["path"], f["classify"](v["path"], v["adopted"], v["unmanaged"]), v["expect"])
    print(json.dumps(dict(res, impl=impl)))
    for n, g, e in fails:
        print("FAIL", n, "\n  got", json.dumps(g, ensure_ascii=False)[:300], "\n  exp", json.dumps(e, ensure_ascii=False)[:300])
    sys.exit(1 if res["fail"] else 0)


if __name__ == "__main__":
    main()
