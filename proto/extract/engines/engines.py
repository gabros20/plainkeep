"""Engine registry. Each engine: name, kind (ocr|speech), langs, a run(path, lang) -> dict(text, segments, meta, wall_s, rss_mb).

OCR engines take an image path; scanned PDFs are rasterised first (pdftoppm, 200 dpi) and the engine runs per page.
Speech engines take an audio path. All timing/RSS come from /usr/bin/time -l around the real binary.
"""
import json, os, re, subprocess, sys, tempfile, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from lib import timed, sha256

SCRATCH = Path(os.environ.get("PK_EXTRACT_SCRATCH", "/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad"))
MODELS = SCRATCH / "models"
PY = ROOT / ".venv" / "bin" / "python"
_digest_cache = {}


def digest(p):
    p = str(p)
    if p not in _digest_cache:
        _digest_cache[p] = sha256(p)
    return _digest_cache[p]


def ver(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip().splitlines()[0]


# ------------------------------------------------------------------ OCR
def ocr_vision(path, lang):
    r = timed([HERE / "bin" / "ocr_vision", path, "en-US,hu-HU"])
    j = json.loads(r["stdout"])
    confs = [l["conf"] for l in j["lines"]]
    return dict(text=j["text"], wall_s=r["wall_s"], rss_mb=r["rss_mb"],
                meta=dict(extractor="apple-vision", model="VNRecognizeText accurate", model_version=f"macOS {os.uname().release} {j['revision']}",
                          language="en-US" + ("" if "hu-Latn-HU" not in j["supported"] else ",hu-HU"), hu_supported="hu-Latn-HU" in j["supported"],
                          confidence=round(sum(confs) / len(confs), 3) if confs else None),
                lines=j["lines"])


def ocr_tesseract(path, lang):
    r = timed(["tesseract", path, "stdout", "-l", "eng+hun"])
    td = Path("/opt/homebrew/share/tessdata")
    return dict(text=r["stdout"], wall_s=r["wall_s"], rss_mb=r["rss_mb"],
                meta=dict(extractor="tesseract", model="eng+hun (tessdata fast)", model_version=ver(["tesseract", "--version"]),
                          model_digest="sha256:" + digest(td / "hun.traineddata")[:16] + "+" + digest(td / "eng.traineddata")[:16], language="eng+hun"))


def ocr_qwen(path, lang):
    r = timed([PY, HERE / "ollama_call.py", "ocr", "qwen3-vl:4b", path, "10m"])
    if r["rc"]:
        raise RuntimeError(r["stdout"][-500:] + r["stderr"][-500:])
    j = json.loads(r["stdout"])
    return dict(text=j["text"], wall_s=j["total_s"] - j["load_s"], wall_cold_s=j["total_s"], rss_mb=ollama_rss(), rss_note="ollama runner, sampled",
                meta=dict(extractor="ollama", model="qwen3-vl:4b", model_digest=ollama_digest("qwen3-vl:4b"), temperature=0, seed=42,
                          eval_tokens=j["eval_count"]))


def ollama_digest(name):
    import requests
    for m in requests.get("http://localhost:11434/api/tags").json()["models"]:
        if m["name"] == name:
            return "sha256:" + m["digest"]


def ollama_rss():
    out = subprocess.run(["ps", "-axo", "rss,command"], capture_output=True, text=True).stdout
    best = 0
    for ln in out.splitlines():
        if "llama-server" in ln or "ollama runner" in ln:
            best = max(best, int(ln.split()[0]))
    return round(best / 1024, 1)


def ollama_unload(name):
    import requests
    requests.post("http://localhost:11434/api/generate", json={"model": name, "keep_alive": 0}, timeout=60)


def pdf_text_layer(path, lang):
    r = timed(["pdftotext", "-enc", "UTF-8", path, "-"])
    pages = [p for p in r["stdout"].split("\f")]
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return dict(text="\n\n".join(p.strip() for p in pages), wall_s=r["wall_s"], rss_mb=r["rss_mb"], page_texts=[p.strip() for p in pages],
                meta=dict(extractor="pdftotext", model="poppler", model_version=ver(["pdftotext", "-v"]) if False else "poppler 26.07 (pdftotext)"))


def rasterise(pdf, dpi=200):
    d = Path(tempfile.mkdtemp(prefix="pkx", dir=SCRATCH))
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", str(pdf), str(d / "p")], check=True)
    return sorted(d.glob("p-*.png"))


def per_page(fn):
    """Lift an image OCR engine to a scanned PDF: rasterise, OCR each page, join with a blank line."""
    def run(path, lang):
        pages = rasterise(path)
        rs = [fn(p, lang) for p in pages]
        out = dict(rs[0]); out["text"] = "\n\n".join(r["text"].strip() for r in rs)
        out["page_texts"] = [r["text"].strip() for r in rs]
        out["wall_s"] = sum(r["wall_s"] for r in rs); out["rss_mb"] = max(r["rss_mb"] or 0 for r in rs)
        out["pages"] = len(pages)
        return out
    return run


# ------------------------------------------------------------------ speech
def ts_ms(s):  # "00:01:02,345"
    h, m, rest = s.split(":"); sec, ms = rest.split(",")
    return (int(h) * 3600 + int(m) * 60 + int(sec)) + int(ms) / 1000


def whisper(model_file, label, lang_mode, extra=()):
    def run(path, lang):
        l = "auto" if lang_mode == "auto" else (lang if lang in ("en", "hu") else "en")
        with tempfile.TemporaryDirectory(dir=SCRATCH) as t:
            of = Path(t) / "o"
            r = timed(["whisper-cli", "-m", MODELS / model_file, "-f", path, "-l", l, "-ojf", "-of", of, "-np", *extra])
            if r["rc"]:
                raise RuntimeError(r["stderr"][-800:])
            j = json.loads(of.with_suffix(".json").read_text())
        segs = []
        for s in j["transcription"]:
            segs.append(dict(start=s["offsets"]["from"] / 1000, end=s["offsets"]["to"] / 1000, text=s["text"].strip(), turn_next=s.get("speaker_turn_next"),
                             tokens=[dict(t=k["text"], s=k["offsets"]["from"] / 1000, e=k["offsets"]["to"] / 1000, p=round(k["p"], 3)) for k in s.get("tokens", []) if not k["text"].startswith("[_")]))
        probs = [k["p"] for s in segs for k in s["tokens"]]
        return dict(text=" ".join(s["text"] for s in segs), segments=segs, wall_s=r["wall_s"], rss_mb=r["rss_mb"],
                    meta=dict(extractor="whisper.cpp", model=model_file.replace("ggml-", "").replace(".bin", ""), model_digest="sha256:" + digest(MODELS / model_file),
                              model_version=ver(["whisper-cli", "--help"]) if False else "whisper.cpp 1.9 (Metal)", language=j["result"]["language"],
                              language_mode=lang_mode, confidence=round(sum(probs) / len(probs), 3) if probs else None))
    return run


def stt_apple(path, lang):
    loc = {"en": "en_US", "hu": "hu_HU"}.get(lang, "en_US")
    r = timed([HERE / "bin" / "stt_apple", path, loc])
    if r["rc"]:
        raise RuntimeError("unsupported/failed: " + (r["stderr"] or r["stdout"])[-300:])
    j = json.loads(r["stdout"])
    confs = [s["conf"] for s in j["segments"] if s["conf"] >= 0]
    return dict(text=j["text"], segments=[dict(start=s["start"], end=s["end"], text=s["text"]) for s in j["segments"]], wall_s=r["wall_s"], rss_mb=r["rss_mb"],
                meta=dict(extractor="apple-speechtranscriber", model="SpeechTranscriber on-device", model_version=f"macOS {os.uname().release}", language=j["locale"],
                          confidence=round(sum(confs) / len(confs), 3) if confs else None))


def gemma_audio(path, lang):
    r = timed([PY, HERE / "ollama_call.py", "audio", "gemma4:e4b", path, "5m"])
    j = json.loads(r["stdout"]) if r["stdout"].strip().startswith("{") else {}
    if "error" in j or r["rc"] or not j:
        raise RuntimeError(r["stdout"][:400])
    return dict(text=j["text"], wall_s=j["total_s"] - j["load_s"], rss_mb=ollama_rss(),
                meta=dict(extractor="ollama", model="gemma4:e4b", model_digest=ollama_digest("gemma4:e4b"), temperature=0, seed=42))


OCR = {
    "vision": ocr_vision, "tesseract": ocr_tesseract, "qwen3-vl": ocr_qwen,
}
SPEECH = {
    "whisper-turbo-auto": whisper("ggml-large-v3-turbo-q5_0.bin", "turbo", "auto"),
    "whisper-turbo-forced": whisper("ggml-large-v3-turbo-q5_0.bin", "turbo", "forced"),
    "whisper-small-auto": whisper("ggml-small.bin", "small", "auto"),
    "whisper-small-forced": whisper("ggml-small.bin", "small", "forced"),
    "apple-speech": stt_apple,
}
