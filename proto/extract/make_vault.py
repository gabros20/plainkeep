#!/usr/bin/env python3
"""Write the PKF records the `media` module would produce from the extraction runs, into out-vault/, then lint them
with proto/media/pkmedia.py (imported, not modified).

    .venv/bin/python make_vault.py

Per fixture: the router picks the extractor (PDF text layer if it has text, else the OCR engine with the lowest CER
for that fixture; speech: lowest WER). Each record carries the original as a twin file (a reference, not a copy, for the
10-minute file), the derived text in a section, and flat provenance properties:

  extracted_by extractor_model extractor_digest extractor_params extracted_at text_language text_confidence extracted_sha256

`extracted_sha256` is the hash of the derived section exactly as written. If the section still hashes to it, nobody has edited
it and a re-extraction may overwrite it; if not, a person has, and the engine must write the new text beside it instead.
"""
import hashlib, json, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT.parent / "media")); sys.path.insert(0, str(ROOT.parent / "pk2"))
import build_fixture as BF
import pkmedia
import lib

OUT = ROOT / "out-vault"
RAW = ROOT / "results" / "raw"
MAN = {m["id"]: m for m in json.loads((ROOT / "fixtures" / "manifest.json").read_text())}
NOW = "2026-11-26T18:30:00Z"
TODAY = "2026-11-26"

PROV = ["extracted_by: text", "extractor_model: text", "extractor_digest: text", "extractor_params: text", "extracted_at: datetime",
        "text_language: text", "text_confidence: number", "extracted_sha256: text"]


def contracts():
    src = dict(BF.TYPES["source"])
    src["properties"] = src["properties"] + PROV + ["speakers: number @recording"]
    src["sealed"] = ["Content"]                      # captured text (an article snapshot); extracted text is NOT sealed
    src["derived"] = src["derived"] + ["## Text", "## Transcript"] + [p.split(":")[0] for p in PROV]
    cap = dict(BF.TYPES["capture"]); cap["properties"] = cap["properties"] + PROV
    cap["derived"] = cap["derived"] + [p.split(":")[0] for p in PROV]
    return {"source": src, "capture": cap}


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def fence(text):
    """Machine text goes in a fenced block so # headings, [[links]], --- and ^ids in it stay inert for readers that honour fences."""
    n = max([3] + [len(m) + 1 for m in re.findall(r"`{3,}", text)])
    return "`" * n + "text\n" + text.rstrip("\n") + "\n" + "`" * n


def load_runs():
    out = {}
    for rf in RAW.glob("*.json"):
        phase, eng, fid = rf.stem.split("__")
        d = json.loads(rf.read_text())
        if d.get("runs"):
            out.setdefault(fid, {})[eng] = d["runs"][0]
    return out


def best(fid, runs, accept=lambda e: True):
    m = MAN[fid]; cands = []
    for e, r in runs.get(fid, {}).items():
        if not accept(e) or not r["text"].strip():
            continue
        c = lib.cer(m["gt"], r["text"]) if m["kind"] != "audio" else lib.wer(m["gt"], r["text"])
        cands.append((c, e, r))
    return min(cands, key=lambda x: x[0]) if cands else None


def policy(fid, runs, kind):
    """The router a media module would ship (no ground truth involved): Apple Vision for Latin text except Hungarian, where it has no
    language pack, so tesseract (eng+hun); Whisper large-v3-turbo for speech (Apple speech has no Hungarian); a PDF's text layer if it has
    one. If the first choice returns nothing, the other engine is tried."""
    rs = runs.get(fid, {})
    if kind == "audio":
        order = ["whisper-turbo-auto"]
    else:
        pdf = MAN[fid]["kind"] == "pdf"
        sfx = "(pdf)" if pdf else ""
        order = ["tesseract" + sfx, "vision" + sfx] if MAN[fid]["lang"] in ("hu", "en+hu") else ["vision" + sfx, "tesseract" + sfx]
    for e in order:
        if e in rs and rs[e]["text"].strip():
            return None, e, rs[e]
    return None


def prov(r, eng):
    mt = r.get("meta", {})
    mv = (mt.get("model_version") or "").replace("revrevision", "rev").replace("revision", "rev")
    ex = mt.get("extractor", eng)
    p = {"extracted_by": (mv if mv.lower().startswith(ex.split("-")[0].lower()) else f"{ex} {mv}".strip()),
         "extractor_model": mt.get("model"), "extractor_digest": mt.get("model_digest"), "extracted_at": NOW,
         "text_language": mt.get("language"), "text_confidence": mt.get("confidence")}
    par = [f"{k}={mt[k]}" for k in ("temperature", "seed", "language_mode") if k in mt]
    p["extractor_params"] = " ".join(par) or None
    return p


def hms(s):
    s = int(s); return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def transcript(segs):
    seen, lines = {}, []
    for s in segs:
        t = s["text"].strip()
        if not t:
            continue
        a = f"t{int(s['start']):04d}"
        seen[a] = seen.get(a, 0) + 1
        if seen[a] > 1:
            a += chr(ord("a") + seen[a] - 2)
        lines.append(f"- [{hms(s['start'])}] {t} ^{a}")
    return "\n".join(lines)


def slug_of(fid):
    return re.sub(r"[^a-z0-9]+", "-", fid.lower()).strip("-")


def put(rel, fm, body, twin=None, section=None, reference=None):
    fm = {k: v for k, v in fm.items() if v is not None}
    if section:
        fm["extracted_sha256"] = sha(BF.section(body, section) if False else pkmedia.section(body, section))
    if twin:
        d = OUT / Path(rel).parent; d.mkdir(parents=True, exist_ok=True)
        shutil.copy(twin, d / (Path(rel).stem + Path(twin).suffix))
        tw = d / (Path(rel).stem + Path(twin).suffix)
        fm["file"] = f"[[{tw.name}]]"; fm["file_sha256"] = lib.sha256(tw); fm["bytes"] = tw.stat().st_size
    BF.write(OUT, rel, fm, body)


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "types").mkdir(parents=True)
    for name, d in contracts().items():
        fm, body = BF.type_record(name, d)
        BF.write(OUT, f"types/{name}.md", fm, body)
    runs = load_runs()
    ext = lambda p: Path(p).suffix
    n = 0
    for fid, m in MAN.items():
        fp = Path(m["path"]) if Path(m["path"]).is_absolute() else ROOT / "fixtures" / m["path"]
        slug = slug_of(fid); title = fid.replace("_", " ")
        base = {"type": "source", "id": BF.rid(slug), "title": title, "captured": TODAY, "created": TODAY, "origin": m.get("source", "synthetic fixture")}
        if m["kind"] == "image":
            c = policy(fid, runs, "image")
            if not c:
                continue
            _, eng, r = c
            from PIL import Image
            w, h = Image.open(fp).size
            fm = dict(base, kind="image", media_type="image/png" if fp.suffix == ".png" else "image/jpeg", width=w, height=h, **prov(r, eng))
            body = f"# {title}\n\n![[{slug}{fp.suffix}]]\n\n## Text in image\n\n{fence(r['text'].strip())}\n\n## Notes\n\n"
            put(f"sources/image/2026/{slug}.md", fm, body, twin=fp, section="Text in image"); n += 1
        elif m["kind"] == "pdf":
            tl = runs.get(fid, {}).get("pdftotext")
            has_layer = tl and len(tl["text"].strip()) > 40
            if has_layer:
                r, eng = tl, "pdftotext"; pages = tl["page_texts"]
            else:
                c = policy(fid, runs, "pdf")
                if not c:
                    continue
                _, eng, r = c; pages = r["page_texts"]
            fm = dict(base, kind="pdf", media_type="application/pdf", pages=len(pages), **prov(r, eng))
            fm["extractor_params"] = ((fm.get("extractor_params") or "") + " route=" + ("text-layer" if has_layer else "ocr")).strip()
            body = f"# {title}\n\n![[{slug}.pdf]]\n\n## Text\n\n" + "\n\n".join(f"### Page {i}\n\n{fence(t)}" for i, t in enumerate(pages, 1)) + "\n\n## Notes\n\n"
            put(f"sources/pdf/2026/{slug}.md", fm, body, twin=fp, section="Text"); n += 1
        elif m["kind"] == "audio":
            c = policy(fid, runs, "audio")
            if not c:
                continue
            _, eng, r = c
            segs = r.get("segments") or [dict(start=0, text=r["text"])]
            fm = dict(base, kind="recording", media_type="audio/flac", duration=round(m["duration"]), **prov(r, eng))
            body = f"# {title}\n\n"
            if m.get("scratch"):   # large original: kept by reference (path + hash), not copied into the vault
                fm["origin"] = f"file://{fp}"; fm["file_sha256"] = lib.sha256(fp); fm["bytes"] = fp.stat().st_size
                body += "(original kept outside the vault; see `origin` and `file_sha256`)\n\n"
                tw = None
            else:
                body += f"![[{slug}{fp.suffix}]]\n\n"; tw = fp
            body += f"## Transcript\n\n{transcript(segs)}\n\n## Notes\n\n"
            put(f"sources/recording/2026/{slug}.md", fm, body, twin=tw, section="Transcript"); n += 1
    return n


def extras():
    """Edge records: (1) a human-accepted transcript sealed with a record-level `sealed`; (2) markdown hazards inside OCR text."""
    from pk2 import split_doc
    # (1) accept: take the generated Libri record, promote its transcript to sealed (human reviewed it)
    src = OUT / "sources/recording/2026/libri-6930-75918-0001.md"
    if src.exists():
        fm, body = split_doc(src.read_text())
        fm2 = dict(fm); fm2["id"] = BF.rid("accepted-transcript"); fm2["title"] = "libri 6930-75918-0001 (reviewed)"
        fm2["sealed"] = ["Transcript"]; fm2.pop("extracted_sha256", None)
        fm2["sha256"] = pkmedia.seal(body, ["Transcript"], lambda n: None)
        stem = "libri-6930-75918-0001-reviewed"
        for k in ("file",):
            pass
        d = OUT / "sources/recording/2026"
        tw = next(d.glob("libri-6930-75918-0001.flac"))
        shutil.copy(tw, d / f"{stem}.flac")
        fm2["file"] = f"[[{stem}.flac]]"
        BF.write(OUT, f"sources/recording/2026/{stem}.md", fm2, body.replace("libri-6930-75918-0001.flac", stem + ".flac"))
    # (2) hazards
    haz = "# Not a heading, a comment in code\n## Notes\nsee [[some-note]] and [[nowhere]]\n---\nx = 1 ^t0001\n```\nunclosed fence"
    fm = {"type": "source", "id": BF.rid("edge-hazards"), "title": "edge ocr markdown hazards", "kind": "image", "captured": TODAY, "created": TODAY,
          "extracted_by": "synthetic", "extracted_at": NOW}
    body = f"# edge ocr markdown hazards\n\n## Text in image\n\n{fence(haz)}\n\n## Notes\n\nreal notes\n"
    fm["extracted_sha256"] = sha(pkmedia.section(body, "Text in image"))
    BF.write(OUT, "sources/image/2026/edge-hazards.md", fm, body)


def lint():
    V = pkmedia.Vault(OUT)
    E, W = pkmedia.lint(V)
    return V, E, W


if __name__ == "__main__":
    n = build()
    extras()
    V, E, W = lint()
    print(f"{n} records written to {OUT}; {len(V.recs)} records incl. types")
    print("lint errors:", len(E))
    for e in E:
        print("  E", e)
    print("lint warnings:", len(W))
    for w in W[:20]:
        print("  W", w)
