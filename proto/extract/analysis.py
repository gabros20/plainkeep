#!/usr/bin/env python3
"""Evidence for the sealing decision: how stable is derived text across (a) repeated runs, (b) engines/models, (c) PDF text extractors?

    .venv/bin/python analysis.py   -> results/analysis.json and a short printout

If re-running the SAME engine is byte-identical but swapping engine/model/version changes the bytes, a seal over derived text
can only be valid for one (engine, model, version) forever, so extracted text must be `derived`, not `sealed`.
"""
import json, sys, hashlib
from pathlib import Path
from itertools import combinations

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import lib

RAW = ROOT / "results" / "raw"
MAN = {m["id"]: m for m in json.loads((ROOT / "fixtures" / "manifest.json").read_text())}
runs = {}
for rf in RAW.glob("*.json"):
    ph, e, f = rf.stem.split("__"); d = json.loads(rf.read_text())
    if d.get("runs"):
        runs.setdefault((ph, f), {})[e] = d["runs"]

out = {"same_engine_rerun": {}, "cross_engine_bytes": {}, "pdf_extractors": {}}
for ph in ("ocr", "speech"):
    tot = ident = 0
    for (p, f), es in runs.items():
        if p != ph:
            continue
        for e, rs in es.items():
            if len(rs) > 1:
                tot += 1; ident += rs[0]["text"] == rs[1]["text"]
    out["same_engine_rerun"][ph] = f"{ident}/{tot} (engine,fixture) pairs byte-identical on rerun"
for ph, pairs in (("ocr", [("vision", "tesseract"), ("vision", "qwen3-vl"), ("tesseract", "qwen3-vl")]),
                  ("speech", [("whisper-turbo-auto", "whisper-small-auto"), ("whisper-turbo-forced", "whisper-turbo-auto"), ("whisper-turbo-auto", "apple-speech"),
                              ("whisper-small-forced", "whisper-small-auto")])):
    for a, b in pairs:
        n = same = 0; norm_same = 0
        for (p, f), es in runs.items():
            if p == ph and a in es and b in es:
                n += 1; same += es[a][0]["text"] == es[b][0]["text"]; norm_same += lib.norm(es[a][0]["text"]) == lib.norm(es[b][0]["text"])
        if n:
            out["cross_engine_bytes"][f"{a} vs {b}"] = f"raw bytes equal {same}/{n}; after case+punct normalisation {norm_same}/{n}"
# PDF: poppler vs pypdf on the digital PDF
try:
    from pypdf import PdfReader
    pdf = ROOT / "fixtures" / "pdf" / "digital_2pages.pdf"
    pp = "\n\n".join(p.extract_text() for p in PdfReader(str(pdf)).pages)
    pt = runs[("ocr", "pdf_digital")]["pdftotext"][0]["text"]
    out["pdf_extractors"] = dict(pdftotext_sha=hashlib.sha256(pt.encode()).hexdigest()[:12], pypdf_sha=hashlib.sha256(pp.encode()).hexdigest()[:12],
                                 bytes_equal=pt == pp, normalised_equal=lib.norm(pt) == lib.norm(pp), pypdf_cer_vs_gt=lib.cer(MAN["pdf_digital"]["gt"], pp),
                                 pdftotext_cer_vs_gt=lib.cer(MAN["pdf_digital"]["gt"], pt))
except Exception as e:
    out["pdf_extractors"] = {"error": str(e)}
(ROOT / "results" / "analysis.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
