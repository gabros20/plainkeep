"""R8 publish closure beyond the 1d scenario: every reference kind, fixes that make a publish pass, names in
prose, derived assets, privacy decided at publish time. Run: python3 -B test_publish.py"""
import json
import sys
import unittest

import provenance as P
import publish
import scenarios

OUT = {}


def reasons(ref):
    return [" -> ".join(p) + " :: " + r for p, r in ref]


class Publish(unittest.TestCase):
    def test_scenario_then_fixes(self):
        k, site, _ = scenarios.build_publish_vault()
        inc, ref = publish.closure(site, ["project-site"])
        steps = {"as built": len(ref)}
        canvas = json.loads(k.assets["board.canvas"]["bytes"])
        canvas["nodes"] = [n for n in canvas["nodes"] if n["id"] != "t1"]
        del canvas["nodes"][0]["background"]
        k.assets["board.canvas"]["bytes"] = json.dumps(canvas)
        steps["canvas background and chart node removed"] = len(publish.closure(site, ["project-site"])[1])
        del k.records["pk_pub"]["header"]["cover"]
        k.records["pk_pub"]["body"] = k.records["pk_pub"]["body"].replace("tag: team", "tag: public-team")
        steps["cover removed, query narrowed"] = len(publish.closure(site, ["project-site"])[1])
        # declassifying the summary as written would publish "divorce": the person's call, not the engine's.
        v, prov = k.state[("ai-assist", "summary:pk_pub")]
        OUT["declassify-as-is-would-publish"] = [s for s in scenarios.SECRETS if s in v]
        k.state[("ai-assist", "summary:pk_pub")] = ("Project paused for personal reasons.", prov)  # the person rewrites it
        k.declassify("state", ("ai-assist", "summary:pk_pub"), by="human:tamas")
        k.records["pk_r"]["body"] = "## Plan\nShip in May.\n"
        inc, ref = publish.closure(site, ["project-site"])
        steps["summary declassified by a person, digest embed removed"] = len(ref)
        out, hits = publish.render(site, inc, ref, "strict")
        OUT["fixes"] = steps
        OUT["final-output"] = sorted(out)
        self.assertEqual(ref, [])
        self.assertEqual(scenarios.leaks(out), [])
        self.assertIn("Project paused", out["project-site.md"])  # the declassified summary is published

    def test_reference_kinds(self):
        k = P.Kernel()
        site = publish.Site(k)
        site.add("secret", "pk_s", {"sensitivity": "private", "title": "Secret plan"}, "## Part\nhidden\n")
        k.assets["secret-scan.png"] = {"bytes": "PNG", "owner": "pk_s", "prov": frozenset()}
        thumb = P.Instance(k, "thumbs")
        thumb.call(lambda h, mem: h.write_asset("thumb-001.png", "small " + h.read_asset("secret-scan.png")))
        cases = {
            "wikilink to private record": "See [[secret]].",
            "markdown link to private record": "See [the plan](secret.md).",
            "transclusion of a private section": "![[secret#Part]]",
            "markdown image of a private record's asset": "![x](secret-scan.png)",
            "html img of a private record's asset": '<img src="secret-scan.png">',
            "thumbnail derived from a private asset": "![[thumb-001.png]]",
            "private name typed in prose (strict name scan)": "We discussed the Secret plan.",
            "link inside fenced code (not a reference)": "```\n[[secret]]\n```",
        }
        res = {}
        for i, (name, body) in enumerate(cases.items()):
            slug = f"page{i}"
            site.add(slug, f"pk_p{i}", {}, body + "\n")
            inc, ref = publish.closure(site, [slug])
            out, hits = publish.render(site, inc, ref, "strict")
            res[name] = "refused: " + ref[0][1] if ref else ("refused: name in prose " + str(hits[0][1]) if hits else "published")
        OUT["reference-kinds"] = res
        self.assertTrue(all(v.startswith("refused") for n, v in res.items() if "fenced" not in n))
        self.assertEqual(res["link inside fenced code (not a reference)"], "published")

    def test_privacy_decided_at_publish_time(self):
        k = P.Kernel()
        site = publish.Site(k)
        site.add("notes", "pk_n", {}, "Plain notes.\n")
        P.Instance(k, "charts").call(lambda h, mem: h.write_asset("c.png", "chart of " + h.read("pk_n")))
        site.add("page", "pk_pg", {}, "![[c.png]]\n")
        first = publish.closure(site, ["page"])[1]
        k.records["pk_n"]["header"]["sensitivity"] = "private"
        second = publish.closure(site, ["page"])[1]
        OUT["later-private"] = (len(first), reasons(second))
        self.assertEqual(first, [])
        self.assertTrue(second)


if __name__ == "__main__":
    res = unittest.main(exit=False, verbosity=1).result
    for key, v in OUT.items():
        if isinstance(v, dict):
            print(key)
            for a, b in v.items():
                print("   %-56s %s" % (a, b))
        else:
            print(key, v)
    sys.exit(0 if res.wasSuccessful() else 1)
