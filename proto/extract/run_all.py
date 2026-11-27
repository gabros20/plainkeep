#!/usr/bin/env python3
"""Run every engine over every fixture, twice, and write results/results.json + results/results.md.

    .venv/bin/python run_all.py                # all phases (fixtures must exist: fixtures/make_fixtures.py)
    .venv/bin/python run_all.py --phase ocr    # ocr | speech | gemma | report
    .venv/bin/python run_all.py --force        # ignore cached raw runs in results/raw/
One command from scratch:  ./run.sh
"""
import argparse, json, os, sys, time, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "engines"))
import lib
import engines as E

RAW = ROOT / "results" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
MAN = json.loads((ROOT / "fixtures" / "manifest.json").read_text())
FIX = {m["id"]: m for m in MAN}


def fpath(m):
    p = Path(m["path"])
    return p if p.is_absolute() else ROOT / "fixtures" / p


def rawfile(phase, eng, fid):
    return RAW / f"{phase}__{eng}__{fid}.json"


def run_twice(fn, path, lang, twice=True):
    runs = []
    for i in range(2 if twice else 1):
        la = os.getloadavg()[0]
        try:
            r = fn(path, lang)
        except Exception as e:
            return dict(error=str(e)[:600], runs=runs)
        r["loadavg"] = round(la, 1)
        runs.append(r)
    return dict(runs=runs)


def ocr_phase(force, only=None):
    tasks = []
    for m in MAN:
        if m["kind"] == "image":
            for e in ("vision", "tesseract", "qwen3-vl"):
                tasks.append((e, m, E.OCR[e]))
        elif m["kind"] == "pdf":
            tasks.append(("pdftotext", m, E.pdf_text_layer))
            if not m["layer"]:
                for e in ("vision", "tesseract", "qwen3-vl"):
                    tasks.append((e + "(pdf)", m, E.per_page(E.OCR[e])))
            else:  # also show what OCR does to a digital PDF, for the "do not OCR digital PDFs" argument
                tasks.append(("vision(pdf)", m, E.per_page(E.OCR["vision"])))
                tasks.append(("tesseract(pdf)", m, E.per_page(E.OCR["tesseract"])))
    # ollama model loaded once, in the last group
    tasks.sort(key=lambda t: t[0].startswith("qwen"))
    for e, m, fn in tasks:
        if only and only not in e:
            continue
        rf = rawfile("ocr", e, m["id"])
        if rf.exists() and not force:
            continue
        print(f"[ocr] {e:16s} {m['id']}", flush=True)
        res = run_twice(fn, fpath(m), m["lang"])
        rf.write_text(json.dumps(res, ensure_ascii=False))
    E.ollama_unload("qwen3-vl:4b")


def speech_phase(force, only=None):
    tasks = []
    for m in MAN:
        if m["kind"] != "audio":
            continue
        long = m["id"] == "aud_long10"
        names = ["whisper-turbo-auto", "whisper-small-forced", "apple-speech"] if long else list(E.SPEECH)
        for e in names:
            tasks.append((e, m, E.SPEECH[e], not long))
    # tinydiarize on the meeting
    tasks.append(("whisper-small.en-tdrz", FIX["aud_meeting"], E.whisper("ggml-small.en-tdrz.bin", "tdrz", "forced", ("-tdrz",)), True))
    for e, m, fn, twice in tasks:
        if only and only not in e:
            continue
        rf = rawfile("speech", e, m["id"])
        if rf.exists() and not force:
            continue
        print(f"[speech] {e:22s} {m['id']}", flush=True)
        res = run_twice(fn, fpath(m), m["lang"], twice=twice)
        rf.write_text(json.dumps(res, ensure_ascii=False))


def gemma_phase(force):
    for m in MAN:
        if m["kind"] == "audio" and m["id"] in ("tts_en_samantha", "tts_hu_tunde", "libri_6930-75918-0000", "libri_6930-75918-0001", "fleurs_hu_0", "fleurs_hu_1", "aud_meeting", "libri_6930-75918-0003"):
            rf = rawfile("speech", "gemma4-e4b-audio", m["id"])
            if rf.exists() and not force:
                continue
            print("[gemma]", m["id"], flush=True)
            rf.write_text(json.dumps(run_twice(E.gemma_audio, fpath(m), m["lang"], twice=True), ensure_ascii=False))
    E.ollama_unload("gemma4:e4b")


# ---------------------------------------------------------------- report
def ts_error(segs, gt_turns):
    """Mean |segment start - true turn start| over the true turns (nearest segment), seconds."""
    if not segs:
        return None
    return round(sum(min(abs(s["start"] - t["start"]) for s in segs) for t in gt_turns) / len(gt_turns), 2)


def rows_from_lines(lines):
    """Rebuild reading rows from Vision's per-line boxes (bottom-left origin): cluster by vertical overlap, order by x."""
    ls = sorted(lines, key=lambda l: -(l["box"][1] + l["box"][3] / 2))
    rows = []
    for l in ls:
        yc, h = l["box"][1] + l["box"][3] / 2, l["box"][3]
        for r in rows:
            if abs(r["yc"] - yc) < 0.5 * max(h, r["h"]):
                r["items"].append(l); break
        else:
            rows.append(dict(yc=yc, h=h, items=[l]))
    return "\n".join("  ".join(i["text"] for i in sorted(r["items"], key=lambda i: i["box"][0])) for r in rows)


def report():
    rows = []
    files = []
    for rf in sorted(RAW.glob("*.json")):
        files.append((rf, None))
        if rf.stem.startswith("ocr__vision__"):
            files.append((rf, "vision+rows"))
    for rf, variant in files:
        phase, eng, fid = rf.stem.split("__")
        m = FIX[fid]; d = json.loads(rf.read_text())
        if variant:
            if not d.get("runs"):
                continue
            eng = variant
            for r_ in d["runs"]:
                r_["text"] = rows_from_lines(r_["lines"])
        row = dict(phase=phase, engine=eng, fixture=fid, kind=m["kind"], lang=m["lang"], source=m.get("source", "synthetic"))
        if "error" in d and not d["runs"]:
            row["error"] = d["error"]; rows.append(row); continue
        runs = d["runs"]; r = runs[0]; hyp = r["text"]
        pages = r.get("pages") or (m.get("pages") if m["kind"] == "pdf" else 1) or 1
        row.update(cer=lib.cer(m["gt"], hyp), wer=lib.wer(m["gt"], hyp), bag_f1=lib.bag_f1(m["gt"], hyp),
                   wall_s=round(r["wall_s"], 2), rss_mb=r.get("rss_mb"), loadavg=r.get("loadavg"), n_runs=len(runs))
        if r.get("wall_cold_s"):
            row["wall_cold_s"] = round(r["wall_cold_s"], 2)
        if m["kind"] in ("image", "pdf"):
            row["s_per_page"] = round(r["wall_s"] / pages, 2)
        else:
            row["audio_s"] = round(m["duration"], 1); row["rtf"] = round(r["wall_s"] / m["duration"], 3)
        if len(runs) > 1:
            row["det_text"] = runs[0]["text"] == runs[1]["text"]
            if "segments" in runs[0]:
                strip = lambda rr: json.dumps([(s["start"], s["end"], s["text"]) for s in rr["segments"]])
                row["det_segments"] = strip(runs[0]) == strip(runs[1])
            if not row["det_text"]:
                row["cer_run2"] = lib.cer(m["gt"], runs[1]["text"])
        row["meta"] = r.get("meta", {})
        row["text"] = hyp
        if "segments" in r:
            row["n_segments"] = len(r["segments"])
            if "segments" in m:
                row["ts_err_s"] = ts_error(r["segments"], m["segments"])
        if eng == "whisper-small.en-tdrz":
            row["turns_marked"] = sum(1 for sg in r["segments"] if sg.get("turn_next"))
        if m.get("norm_gt") is not None and m["lang"] == "hu":
            row["wer_vs_normalised_gt"] = lib.wer(m["norm_gt"], hyp)
        rows.append(row)
    out = ROOT / "results"
    slim = [{k: v for k, v in r.items() if k != "text"} for r in rows]
    (out / "results.json").write_text(json.dumps(slim, ensure_ascii=False, indent=1))
    (out / "results.md").write_text(markdown(rows))
    print("wrote", out / "results.json", len(rows), "rows")
    return rows


def fm(x, nd=3):
    return "-" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def markdown(rows):
    L = []
    # OCR: engine x fixture CER
    ocr = [r for r in rows if r["phase"] == "ocr" and "error" not in r]
    fixtures = [m["id"] for m in MAN if m["kind"] in ("image", "pdf")]
    engs = sorted({r["engine"] for r in ocr}, key=lambda e: (e.endswith("(pdf)"), e))
    L.append("## OCR / text extraction: CER (case and punctuation normalised; lower is better)\n")
    L.append("| fixture | lang | " + " | ".join(engs) + " |")
    L.append("|---|---|" + "---|" * len(engs))
    by = {(r["engine"], r["fixture"]): r for r in ocr}
    for f in fixtures:
        L.append(f"| {f} | {FIX[f]['lang']} | " + " | ".join(fm(by[(e, f)]["cer"], 3) if (e, f) in by else "" for e in engs) + " |")
    L.append("\n## OCR cost per engine (median over fixtures)\n")
    L.append("| engine | mean CER | mean CER (funsd, bag-F1) | median s/page | max RSS MB | deterministic (text identical x2) |")
    L.append("|---|---|---|---|---|---|")
    import statistics as st
    for e in engs:
        rs = [r for r in ocr if r["engine"] == e]
        syn = [r["cer"] for r in rs if r["cer"] is not None and not r["fixture"].startswith("funsd")]
        fu = [r["bag_f1"] for r in rs if r["fixture"].startswith("funsd")]
        det = [r.get("det_text") for r in rs if r.get("det_text") is not None]
        L.append(f"| {e} | {fm(st.mean(syn)) if syn else '-'} | {fm(st.mean(fu)) if fu else '-'} | {fm(st.median(r['s_per_page'] for r in rs), 2)} | "
                 f"{fm(max(r['rss_mb'] or 0 for r in rs), 0)} | {sum(det)}/{len(det)} |")
    sp = [r for r in rows if r["phase"] == "speech"]
    auds = [m["id"] for m in MAN if m["kind"] == "audio"]
    engs = sorted({r["engine"] for r in sp})
    L.append("\n## Speech: WER (case and punctuation normalised)\n")
    L.append("| fixture | lang | audio s | " + " | ".join(engs) + " |")
    L.append("|---|---|---|" + "---|" * len(engs))
    by = {(r["engine"], r["fixture"]): r for r in sp}
    for f in auds:
        cells = []
        for e in engs:
            r = by.get((e, f))
            cells.append("" if r is None else ("ERR" if "error" in r else fm(r["wer"], 3)))
        L.append(f"| {f} | {FIX[f]['lang']} | {FIX[f]['duration']:.0f} | " + " | ".join(cells) + " |")
    L.append("\n## Speech cost and determinism\n")
    L.append("| engine | mean WER en (human) | mean WER hu (human) | median RTF | max RSS MB | text identical x2 | segments identical x2 |")
    L.append("|---|---|---|---|---|---|---|")
    for e in engs:
        rs = [r for r in sp if r["engine"] == e and "error" not in r]
        if not rs:
            L.append(f"| {e} | (all runs failed) | | | | | |"); continue
        en = [r["wer"] for r in rs if r["fixture"].startswith("libri_")]
        hu = [r["wer"] for r in rs if r["fixture"].startswith("fleurs_")]
        dt = [r["det_text"] for r in rs if "det_text" in r]; ds = [r["det_segments"] for r in rs if "det_segments" in r]
        L.append(f"| {e} | {fm(st.mean(en)) if en else '-'} | {fm(st.mean(hu)) if hu else '-'} | {fm(st.median(r['rtf'] for r in rs))} | "
                 f"{fm(max(r['rss_mb'] or 0 for r in rs), 0)} | {sum(dt)}/{len(dt)} | {sum(ds)}/{len(ds)} |")
    errs = [r for r in rows if "error" in r]
    if errs:
        L.append("\n## Failed runs\n")
        for r in errs:
            L.append(f"- {r['engine']} on {r['fixture']}: `{r['error'][:200]}`")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", default="all"); ap.add_argument("--force", action="store_true"); ap.add_argument("--only")
    a = ap.parse_args()
    if a.phase in ("all", "ocr"):
        ocr_phase(a.force, a.only)
    if a.phase in ("all", "speech"):
        speech_phase(a.force, a.only)
    if a.phase in ("all", "gemma"):
        gemma_phase(a.force)
    report()
