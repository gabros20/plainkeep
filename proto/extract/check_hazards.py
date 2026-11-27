#!/usr/bin/env python3
"""Tests the questions the media profile has to answer about derived text, against the real out-vault and pkmedia/pk2.

    .venv/bin/python check_hazards.py        (after make_vault.py)

1. Markdown hazards in machine text (a `#` line, `[[link]]`, `---`, a trailing `^id`) sitting inside a fenced block.
2. Edit detection: extracted_sha256 vs the section as it stands now, and what a re-extraction may do.
3. A sealed derived section: what a seal over OCR/ASR text does when the extractor is swapped.
4. Heading / anchor links into a PDF page and a transcript line resolve.
"""
import json, re, sys, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT.parent / "media")); sys.path.insert(0, str(ROOT.parent / "pk2"))
import pkmedia, pk2
OUT = ROOT / "out-vault"
res = []


def say(ok, what, detail=""):
    res.append(dict(ok=ok, what=what, detail=detail)); print(("PASS " if ok else "FAIL ") + what + (f"  [{detail}]" if detail else ""))


V = pkmedia.Vault(OUT)
r = V.recs["edge-hazards"]
body = r.body
fence_m = re.search(r"(`{3,})text\n(.*?)\n\1\n", body, re.S)
fenced, fence_block = fence_m.group(2), fence_m.group(0)

# 1. hazards
sec = pkmedia.section(body, "Text in image")
say(fence_block.strip() in sec, "pkmedia.section() returns the whole fenced OCR block (fence-aware)",
    f"section has {len(sec.splitlines())} lines, the fenced block has {len(fence_block.strip().splitlines())}")
hs = r.headings()
say("not a heading, a comment in code" not in hs, "pk2 headings() ignores a `# ...` line inside the fence", f"headings seen: {sorted(hs)}")
links = [t for t, a, w in V.links(r)]
say("nowhere" not in links and "some-note" not in links, "[[links]] inside the fence are not links of the record", f"links seen: {links}")
anch = pkmedia.anchors(body)
say("t0001" not in anch, "a trailing ` ^t0001` inside the fence is not an anchor", f"anchors seen: {anch}")

# 1b. the fix is local: make fenced code opaque (blank its lines, keep the fence markers) before sectioning / heading / anchor scans
def opaque(b):
    return re.sub(r"(`{4,}text\n)(.*?)(\n`{4,})", lambda m: m.group(1) + "\n".join("" for _ in m.group(2).split("\n")) + m.group(3), b, flags=re.S)
ob = opaque(body)
say("not a heading, a comment in code" not in {pk2.norm_heading(m.group(1)) for m in re.finditer(r"^#{1,6} (.+)$", ob, re.M)}
    and "t0001" not in pkmedia.ANCHOR.findall(ob), "with fenced blocks made opaque first, the heading and anchor hazards disappear (a ~3-line change in pk2/pkmedia)")
sec_o = pkmedia.section(ob, "Text in image")
say(len(sec_o.splitlines()) == len(fenced.splitlines()) + 2, "... and the section then spans the whole fence, so a seal or hash over it covers every line", f"{len(sec_o.splitlines())} lines")

# 2. edit detection
def edited(rec, section):
    return hashlib.sha256(pkmedia.section(rec.body, section).encode()).hexdigest() != rec.fm.get("extracted_sha256")

for slug, sct in (("img-receipt", "Text in image"), ("aud-meeting", "Transcript"), ("pdf-scan", "Text")):
    say(not edited(V.recs[slug], sct), f"{slug}: extracted_sha256 matches the section as written (untouched, safe to re-extract over)")
g = V.recs["aud-meeting"]
body2 = g.body.replace("sync engine", "sync-engine")
class R: pass
x = R(); x.body = body2; x.fm = g.fm
say(edited(x, "Transcript"), "a human fixing one word flips the check, so a re-extraction must not overwrite the section")
y = R(); y.body = g.body.replace("## Notes\n", "## Notes\n\nmy remarks\n"); y.fm = g.fm
say(not edited(y, "Transcript"), "editing Notes does not flip the check (only the derived section is hashed)")

# 3. sealed derived text across extractors
raw = ROOT / "results" / "raw"
def txt(e, f):
    d = json.loads((raw / f"speech__{e}__{f}.json").read_text())["runs"][0]
    return d["segments"]
import make_vault as MV
a = MV.transcript(txt("whisper-turbo-auto", "libri_6930-75918-0001")); b = MV.transcript(txt("whisper-small-auto", "libri_6930-75918-0001"))
body_a = "# t\n\n## Transcript\n\n" + a + "\n"; body_b = "# t\n\n## Transcript\n\n" + b + "\n"
sa, sb = pkmedia.seal(body_a, ["Transcript"]), pkmedia.seal(body_b, ["Transcript"])
say(sa != sb, "a sealed turbo transcript no longer verifies after re-extracting with small (the seal would permanently pin one model)", f"{sa[:8]} vs {sb[:8]}")
rv = V.recs["libri-6930-75918-0001-reviewed"]
say(rv.fm["sha256"] == pkmedia.seal(rv.body, ["Transcript"], lambda n: None), "a human-accepted transcript can opt into a record-level seal (header `sealed:` + `sha256`)")

# 4. links into extracted content
import tempfile, shutil
tmp = Path(tempfile.mkdtemp()) / "v"; shutil.copytree(OUT, tmp)
(tmp / "sources/image/2026/probe.md").write_text("---\ntype: source\nid: pk_probe00000a\ntitle: probe\nkind: image\ncaptured: 2026-11-26\n---\n\n# probe\n\n"
    "pdf page: [[pdf-scan#Page 2]]\n\ntranscript line: [[aud-meeting#^t0010]]\n\nbad: [[aud-meeting#^t9999]]\n")
V2 = pkmedia.Vault(tmp); E, W = pkmedia.lint(V2)
errs = [e for e in E if "probe" in e[1]]
say(len(errs) == 1 and errs[0][0] == "broken-anchor" and "t9999" in errs[0][2], "[[pdf-scan#Page 2]] and [[aud-meeting#^t0010]] resolve; a wrong anchor is reported", str(errs))
shutil.rmtree(tmp.parent)
(ROOT / "results" / "hazards.json").write_text(json.dumps(res, indent=1))
print(sum(x["ok"] for x in res), "/", len(res), "passed")
