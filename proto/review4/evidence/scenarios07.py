"""Shared fixtures: the publish-leak vault (1d) built through module instances, so every derived item's
provenance is what the kernel recorded, and the module's CLAIMS (for the 0.6 exporter) are separate."""
import json

import provenance07 as provenance
import publish07 as publish

SECRETS = ["divorce", "X1234567", "anna-passport-scan", "mood from journal", "Anna 1:1"]


def build_publish_vault():
    k = provenance.Kernel()
    site = publish.Site(k)
    site.add("journal-2026-03-01", "pk_j1", {"type": "journal", "sensitivity": "private"},
             "Anna's passport number is X1234567. Felt anxious about the divorce hearing.\nmood: 3/10\n")
    site.add("anna-passport", "pk_pp", {"type": "document", "sensitivity": "private"}, "Scan of the passport.\n")
    k.assets["anna-passport-scan.png"] = {"bytes": "PNG(passport X1234567)", "owner": "pk_pp", "prov": frozenset()}
    site.add("anna-1on1", "pk_a1", {"type": "meeting", "sensitivity": "private", "tags": ["team"], "title": "Anna 1:1"},
             "Discussed the divorce.\n")
    site.add("bob-1on1", "pk_b1", {"type": "meeting", "tags": ["team"]}, "Roadmap review.\n")
    site.add("roadmap", "pk_r", {"type": "note"}, "## Plan\nShip in May.\n\n![[meeting-digest]]\n")
    site.add("project-site", "pk_pub", {"type": "note", "cover": "![[chart.png]]"},
             "# Project\n![[board.canvas]]\nSee [[roadmap]] and ![[roadmap#Plan]].\n\n```base\ntag: team\n```\n")
    k.assets["board.canvas"] = {"owner": "pk_pub", "prov": frozenset(), "bytes": json.dumps({"nodes": [
        {"id": "g1", "type": "group", "label": "Team", "background": "anna-passport-scan.png"},
        {"id": "f1", "type": "file", "file": "roadmap.md"},
        {"id": "t1", "type": "text", "text": "Mood trend: ![[chart.png]]"}], "edges": []})}

    # modules do their work through the kernel
    charts = provenance.Instance(k, "charts")

    def make_chart(h, mem):
        h.read("pk_j1")  # the mood line
        h.read("pk_pub")
        h.write_asset("chart.png", "PNG(mood from journal)", owner="pk_pub")
    charts.call(make_chart)

    assist = provenance.Instance(k, "ai-assist", remote_providers=())

    def summarise(h, mem):
        h.read("pk_pub")
        h.read("pk_j1")
        h.state_put("summary:pk_pub", "Project paused because of the divorce hearing.")
    assist.call(summarise)
    site.summaries["pk_pub"] = ("ai-assist", "summary:pk_pub")

    digest = provenance.Instance(k, "meetings")

    def make_digest(h, mem):
        h.read("pk_a1")
        h.read("pk_b1")
        h.write_record("pk_md", {"type": "note", "derived_from": []}, "Team digest: Anna 1:1 notes and roadmap review.\n")
    digest.call(make_digest)
    site.slugs["meeting-digest"] = "pk_md"

    # what modules would CLAIM under 0.6 (declared ids, not checked): plausible, public-looking sources
    declared = {"asset:chart.png": ["pk_pub"], "state:ai-assist:summary:pk_pub": ["pk_pub"], "pk_md": ["pk_b1"]}
    return k, site, declared


def leaks(output):
    found = []
    for path, data in output.items():
        for s in SECRETS:
            if s in path or s in str(data):
                found.append((path, s))
    return sorted(set(found))
