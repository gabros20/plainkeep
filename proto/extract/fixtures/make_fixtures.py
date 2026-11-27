#!/usr/bin/env python3
"""Regenerate every fixture, with ground truth, into fixtures/ (small) and $PK_EXTRACT_SCRATCH (large audio).

    .venv/bin/python fixtures/make_fixtures.py [--no-net]

Synthetic images/PDFs: PIL + system fonts. TTS: macOS `say`. Real data (network, no auth):
FUNSD scans (nielsr/funsd), LibriSpeech test-clean utterances (openslr/librispeech_asr), FLEURS Hungarian
(google/fleurs hu_hu, first ~25 MB of the test tarball). Writes fixtures/manifest.json:
  id, kind (image|pdf|audio), path, lang, gt (reference text), metric ("seq" = ordered text, "bag" = word bag),
  plus audio extras (segments with times and speakers where known).
"""
import json, os, random, subprocess, sys, tarfile, io, shutil, urllib.request, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

HERE = Path(__file__).resolve().parent
SCRATCH = Path(os.environ.get("PK_EXTRACT_SCRATCH", "/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad")) / "audio"
SCRATCH.mkdir(parents=True, exist_ok=True)
IMG, PDF, AUD = HERE / "images", HERE / "pdf", HERE / "audio"
for d in (IMG, PDF, AUD):
    d.mkdir(exist_ok=True)
SUP = "/System/Library/Fonts/Supplemental/"
rnd = random.Random(7)
M = []  # manifest


def font(name, size, idx=0):
    p = name if name.startswith("/") else SUP + name
    return ImageFont.truetype(p, size, index=idx)


def draw_lines(d, x, y, lines, f, fill, gap=1.35):
    for ln in lines:
        d.text((x, y), ln, font=f, fill=fill)
        y += int(f.size * gap)
    return y


def add(id, kind, path, lang, gt, metric="seq", **kw):
    M.append(dict(id=id, kind=kind, path=str(Path(path).relative_to(HERE)) if str(path).startswith(str(HERE)) else str(path),
                  lang=lang, gt=gt, metric=metric, **kw))


# ------------------------------------------------------------------ synthetic images
def social():
    im = Image.new("RGB", (1080, 640), "white"); d = ImageDraw.Draw(im)
    d.ellipse((40, 40, 120, 120), fill=(29, 155, 240))
    d.text((140, 44), "Mara Okonkwo", font=font("Arial Bold.ttf", 34), fill="black")
    d.text((140, 86), "@maraok · 3h", font=font("Arial.ttf", 28), fill=(110, 118, 125))
    body = ["Local-first software keeps the primary copy of your", "data on your own device. The cloud becomes a relay",
            "and a backup, not the owner. Conflict-free merging", "makes offline editing safe. Read the full essay below."]
    draw_lines(d, 40, 160, body, font("Arial.ttf", 38), "black", 1.45)
    d.text((40, 450), "https://example.org/local-first", font=font("Arial.ttf", 32), fill=(29, 155, 240))
    d.text((40, 540), "128 Replies    2.4K Reposts    9,812 Likes", font=font("Arial.ttf", 28), fill=(110, 118, 125))
    gt = "Mara Okonkwo @maraok · 3h " + " ".join(body) + " https://example.org/local-first 128 Replies 2.4K Reposts 9,812 Likes"
    p = IMG / "01_social_post.png"; im.save(p); add("img_social", "image", p, "en", gt)


HU_PARA = ["Az árvíztűrő tükörfúrógép egy magyar pangram, amely az ábécé minden",
           "ékezetes betűjét tartalmazza. Hétfőn a vízügyi hivatal új jelentést adott",
           "ki: a Tisza szintje húsz centiméterrel emelkedett, ám a gátak épségben",
           "maradtak. Köszönjük a segítséget, írta a polgármester, különösen az",
           "önkéntesek munkáját, akik éjjel-nappal homokzsákokat töltöttek."]


def hu_para():
    im = Image.new("RGB", (1100, 460), (252, 250, 244)); d = ImageDraw.Draw(im)
    draw_lines(d, 40, 40, HU_PARA, font("Georgia.ttf", 32), (20, 20, 20), 1.6)
    p = IMG / "02_hu_paragraph.png"; im.save(p); add("img_hu_para", "image", p, "hu", " ".join(HU_PARA))


RECEIPT = ["FRESH MARKET", "12 Elm Street, Springfield", "2026-11-18 14:07   Till 3", "----------------------------------",
           "Oat milk 1L               2 x 1.89    3.78", "Sourdough loaf                      4.25", "Tomatoes 0.74kg  @ 3.20/kg          2.37",
           "Free-range eggs x12                 3.99", "Dark chocolate 85%                  2.49", "----------------------------------",
           "SUBTOTAL                           16.88", "VAT 7%                              1.18", "TOTAL EUR                         18.06",
           "CARD **** 4417                    18.06", "Thank you for shopping with us!"]


def receipt():
    im = Image.new("RGB", (420, 380), "white"); d = ImageDraw.Draw(im)
    draw_lines(d, 12, 12, RECEIPT, font("Courier New.ttf", 15), (25, 25, 25), 1.2)
    p = IMG / "03_receipt_small.png"; im.save(p); add("img_receipt", "image", p, "en", "\n".join(RECEIPT))


def page(lines, size=26, w=900, f="Times New Roman.ttf"):
    im = Image.new("RGB", (w, 80 + int(size * 1.5) * len(lines) + 40), (247, 245, 238)); d = ImageDraw.Draw(im)
    draw_lines(d, 50, 50, lines, font(f, size), (30, 30, 30), 1.5)
    return im


def photo(im, deg, q=40, seed=1, blur=1.1, noise=9):
    r = np.random.RandomState(seed)
    bg = Image.new("RGB", (im.width + 160, im.height + 160), (96, 82, 70))
    # soft shadow + paper
    bg.paste(im.rotate(deg, expand=True, resample=Image.BICUBIC, fillcolor=(96, 82, 70)), (40, 50))
    bg = bg.filter(ImageFilter.GaussianBlur(blur))
    a = np.asarray(bg).astype(np.float32)
    grad = np.linspace(0.78, 1.05, a.shape[1])[None, :, None]  # uneven lighting
    a = a * grad + r.normal(0, noise, a.shape)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


EN_PAGE = ["The committee met on Tuesday to review the budget", "for the coming year. Three proposals were tabled:",
           "a new library wing, repairs to the old bridge, and",
           "a small grant for the community garden. After two", "hours of debate the bridge repairs were approved."]
HU_PAGE = ["A bizottság kedden ülésezett, hogy átnézze a jövő", "évi költségvetést. Három javaslat került az asztalra:",
           "új könyvtári szárny, a régi híd javítása, valamint", "kisebb támogatás a közösségi kertnek. Két órás vita",
           "után a híd felújítását fogadták el, öt szavazattal."]


def phone():
    p = IMG / "04_phone_photo_en.jpg"; photo(page(EN_PAGE), 4.5, seed=1).save(p, quality=40); add("img_phone_en", "image", p, "en", " ".join(EN_PAGE))
    p = IMG / "05_phone_photo_hu.jpg"; photo(page(HU_PAGE), -3.5, seed=2).save(p, quality=40); add("img_phone_hu", "image", p, "hu", " ".join(HU_PAGE))


COL1 = ["Cities after cars", "", "Many cities are", "rethinking how", "streets are used.", "Parking lanes",
        "become bus lanes,", "and plazas replace", "junctions that were", "once clogged with", "traffic."]
COL2 = ["Planners say the", "change is slow but", "steady. Residents", "report quieter", "evenings and more", "foot traffic for",
        "local shops, though", "some drivers still", "complain about", "longer detours."]


def two_col():
    im = Image.new("RGB", (1000, 560), "white"); d = ImageDraw.Draw(im)
    f = font("Georgia.ttf", 30)
    draw_lines(d, 50, 40, COL1, f, "black", 1.4); draw_lines(d, 540, 40, COL2, f, "black", 1.4)
    d.line((510, 30, 510, 520), fill=(190, 190, 190), width=2)
    gt = " ".join(x for x in COL1 if x) + " " + " ".join(COL2)
    p = IMG / "06_two_column.png"; im.save(p); add("img_two_col", "image", p, "en", gt)


CODE = ['def fetch(url, retries=3):', '    for i in range(retries):', '        r = session.get(url, timeout=10)', '        if r.status_code == 200:',
        '            return r.json()["items"]', '        time.sleep(2 ** i)', '    raise RuntimeError(f"gave up on {url}")']


def code():
    im = Image.new("RGB", (900, 340), (30, 32, 40)); d = ImageDraw.Draw(im)
    f = font("/System/Library/Fonts/Menlo.ttc", 26)
    y = 30
    for ln in CODE:
        d.text((40, y), ln, font=f, fill=(215, 222, 235)); y += 40
    p = IMG / "07_code.png"; im.save(p); add("img_code", "image", p, "en", "\n".join(CODE))


def slide():
    im = Image.new("RGB", (1280, 720), (18, 52, 110)); d = ImageDraw.Draw(im)
    d.text((80, 70), "Why local-first?", font=font("Arial Bold.ttf", 76), fill="white")
    bl = ["Your data lives on your device", "Sync is a relay, not an owner", "Offline is the normal case", "Merging must be automatic"]
    y = 230
    for b in bl:
        d.ellipse((90, y + 20, 108, y + 38), fill=(255, 190, 60)); d.text((140, y), b, font=font("Arial.ttf", 52), fill="white"); y += 100
    d.text((80, 650), "Plainkeep · 2026", font=font("Arial.ttf", 28), fill=(170, 190, 225))
    p = IMG / "08_slide.png"; im.save(p); add("img_slide", "image", p, "en", "Why local-first? " + " ".join(bl) + " Plainkeep · 2026")


def lowcon():
    im = Image.new("RGB", (900, 300), (214, 214, 214)); d = ImageDraw.Draw(im)
    L = ["Terms may change without notice.", "Contact support between 9:00 and 17:00,", "Monday to Friday, except holidays."]
    draw_lines(d, 40, 50, L, font("Arial.ttf", 34), (176, 176, 176), 1.6)
    p = IMG / "09_low_contrast.png"; im.save(p); add("img_lowcon", "image", p, "en", " ".join(L))


HU_REC = ["PÉK ÉS TEJ KFT.", "Kossuth Lajos utca 14., Eger", "2026.11.18  07:52   3. pénztár", "--------------------------------",
          "Tej 2,8% 1 l            2 x 389      778 Ft", "Kovászos kenyér                      890 Ft", "Őszibarack lekvár                  1 249 Ft",
          "Füstölt sajt 20 dkg                  1 090 Ft", "--------------------------------", "ÖSSZESEN                           4 007 Ft",
          "Bankkártya                         4 007 Ft", "Köszönjük a vásárlást, viszontlátásra!"]


def hu_receipt():
    im = Image.new("RGB", (440, 300), "white"); d = ImageDraw.Draw(im)
    draw_lines(d, 12, 12, HU_REC, font("Courier New.ttf", 15), (25, 25, 25), 1.2)
    p = IMG / "10_hu_receipt.png"; im.save(p); add("img_hu_receipt", "image", p, "hu", "\n".join(HU_REC))


def phone_hard():
    """Hard 'phone photo': 6 degrees, perspective skew, strong blur and noise, heavy JPEG, a shadow gradient."""
    lines = ["MEETING NOTES  14 Nov", "1. Budget approved: EUR 12,450", "2. Ship date moved to 03/12", "3. Call Dr. Weiss re: contract #8841",
             "Next review - Thursday 10:30"]
    pg = page(lines, 30, 800, "Arial.ttf")
    im = photo(pg, 6, q=25, seed=5, blur=2.0, noise=22)
    w, h = im.size
    r = np.random.RandomState(9)
    im = im.transform(im.size, Image.PERSPECTIVE, (1, 0.08, 0, 0.05, 1, 0, 0.00018, 0.0001), Image.BICUBIC)
    a = np.asarray(im).astype(np.float32); yy = np.linspace(1.0, 0.55, h)[:, None, None]; a = a * yy   # shadow falling off
    p = IMG / "11_phone_photo_hard.jpg"; Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(p, quality=25)
    add("img_phone_hard", "image", p, "en", " ".join(lines))


# ------------------------------------------------------------------ PDFs
def pdfs():
    # 3-page image-only scan (page 3 Hungarian)
    pages = [page(EN_PAGE, 28), page(["Chapter two begins with a short note on method.", "We counted every bridge in the district twice,",
                                      "once on foot and once from the river, and the", "two lists agreed on all but one crossing."], 28),
             page(HU_PAGE, 28)]
    txts = [" ".join(EN_PAGE), "Chapter two begins with a short note on method. We counted every bridge in the district twice, once on foot and once from the river, and the two lists agreed on all but one crossing.", " ".join(HU_PAGE)]
    imgs = [photo(p, 0.8, q=70, seed=i, blur=0.6, noise=4).convert("L").convert("RGB") for i, p in enumerate(pages)]
    out = PDF / "scan_3pages.pdf"
    imgs[0].save(out, save_all=True, append_images=imgs[1:], resolution=150)
    add("pdf_scan", "pdf", out, "en+hu", "\n\n".join(txts), pages=3, page_gt=txts, layer=False)
    # digital PDF with a real text layer (reportlab + Arial so ő ű are real glyphs)
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    pdfmetrics.registerFont(TTFont("Arial", SUP + "Arial.ttf"))
    out = PDF / "digital_2pages.pdf"
    c = canvas.Canvas(str(out), pagesize=(595, 842))
    dp = [["Quarterly notes", "", "Revenue grew 12% over the previous quarter,", "driven mostly by the new subscription tier.",
           "Churn stayed flat at 2.1%."],
          ["Negyedéves jegyzet", "", "A bevétel tizenkét százalékkal nőtt az előző", "negyedévhez képest, főleg az új előfizetési",
           "csomagnak köszönhetően. Az ügyfélvesztés változatlan."]]
    for pg in dp:
        y = 780
        for i, ln in enumerate(pg):
            c.setFont("Arial", 22 if i == 0 else 12); c.drawString(72, y, ln); y -= 30 if i == 0 else 18
        c.showPage()
    c.save()
    add("pdf_digital", "pdf", out, "en+hu", "\n\n".join(" ".join(x for x in pg if x) for pg in dp), pages=2,
        page_gt=[" ".join(x for x in pg if x) for pg in dp], layer=True)


# ------------------------------------------------------------------ audio
def sh(*a):
    subprocess.run(a, check=True, capture_output=True)


def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout)


def tts(text, voice, out, rate=None):
    with tempfile.TemporaryDirectory() as t:
        a = Path(t) / "s.aiff"
        cmd = ["say", "-v", voice, "-o", str(a)] + (["-r", str(rate)] if rate else []) + [text]
        sh(*cmd)
        sh("ffmpeg", "-loglevel", "error", "-y", "-i", str(a), "-ar", "16000", "-ac", "1", "-c:a", "flac", str(out))


def tts_clips():
    S = [("tts_en_samantha", "Samantha", "en", "The quarterly report is due on Friday, and the design review moves to Thursday afternoon."),
         ("tts_en_daniel", "Daniel", "en", "Please remind me to pick up twelve oranges, a loaf of rye bread and two liters of milk."),
         ("tts_en_numbers", "Karen", "en", "The invoice total is one thousand two hundred and forty five dollars, due on March third."),
         ("tts_hu_tunde", "Tünde", "hu", "Az árvíztűrő tükörfúrógép egy magyar pangram. Holnap reggel nyolckor találkozunk a Deák téren."),
         ("tts_hu_tunde2", "Tünde", "hu", "A vízügyi hivatal szerint a Tisza szintje húsz centiméterrel emelkedett, de a gátak épségben maradtak.")]
    for id, v, lang, t in S:
        p = AUD / f"{id}.flac"; tts(t, v, p); add(id, "audio", p, lang, t, duration=dur(p), source="tts")


def meeting():
    turns = [("Anna", "Samantha", "Okay, let's start with the sync engine. It must work without Obsidian."),
             ("Tamas", "Daniel", "Agreed. Kleppmann's local first paper is the model: the device owns the data."),
             ("Anna", "Samantha", "Decision: binary files are never merged, only kept as conflict copies."),
             ("Mia", "Karen", "I can write the media module by next Friday if the format spec is frozen."),
             ("Tamas", "Daniel", "It will be frozen on Monday. Anna, please send the notes to everyone.")]
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); parts, segs, cur = [], [], 0.0
        sil = t / "sil.wav"; sh("ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "0.7", str(sil))
        for i, (who, v, txt) in enumerate(turns):
            w = t / f"t{i}.wav"; a = t / f"t{i}.aiff"
            sh("say", "-v", v, "-o", str(a), txt); sh("ffmpeg", "-loglevel", "error", "-y", "-i", str(a), "-ar", "16000", "-ac", "1", str(w))
            d = dur(w); segs.append(dict(speaker=who, start=round(cur, 2), end=round(cur + d, 2), text=txt)); cur += d + 0.7
            parts += [w, sil]
        lst = t / "l.txt"; lst.write_text("".join(f"file '{p}'\n" for p in parts))
        clean = t / "clean.wav"; sh("ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(clean))
        # background noise at about -20 dB relative to the speech RMS
        st = subprocess.run(["ffmpeg", "-i", str(clean), "-af", "astats=metadata=1", "-f", "null", "-"], capture_output=True, text=True).stderr
        rms = [float(x.split(":")[1].split()[0]) for x in st.splitlines() if "RMS level dB" in x and "Overall" not in x]
        speech_db = [float(x.split(":")[1]) for x in st.splitlines() if "RMS level dB" in x][-1]
        vol = speech_db - 20
        out = AUD / "meeting_3voices_noise.flac"
        sh("ffmpeg", "-loglevel", "error", "-y", "-i", str(clean), "-f", "lavfi", "-i", "anoisesrc=color=pink:r=16000:amplitude=0.5",
           "-filter_complex", f"[1:a]volume={vol}dB[n];[0:a][n]amix=inputs=2:duration=first:normalize=0", "-ac", "1", "-c:a", "flac", str(out))
    add("aud_meeting", "audio", out, "en", " ".join(s["text"] for s in segs), duration=dur(out), source="tts+noise(-20dB)", segments=segs, speakers=3)


def net(url, dest=None, rng=None):
    import requests
    h = {"User-Agent": "pk-extract-proto"}
    if rng:
        h["Range"] = f"bytes={rng}"
    data = requests.get(url, headers=h, timeout=120).content
    if dest:
        Path(dest).write_bytes(data)
    return data


def real_libri():
    rows, off = [], 0
    while sum(r["dur"] for r in rows) < 620 and off < 400:
        j = json.loads(net(f"https://datasets-server.huggingface.co/rows?dataset=openslr/librispeech_asr&config=clean&split=test&offset={off}&length=50"))
        for r in j["rows"]:
            rw = r["row"]; wav = net(rw["audio"][0]["src"])
            with tempfile.TemporaryDirectory() as t:
                src = Path(t) / "a.wav"; src.write_bytes(wav)
                rows.append(dict(id=rw["id"], text=rw["text"].lower(), dur=dur(src), wav=wav))
            if sum(x["dur"] for x in rows) >= 620:
                break
        off += 50
    for r in rows[:5]:
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "a.wav"; src.write_bytes(r["wav"]); p = AUD / f"libri_{r['id']}.flac"
            sh("ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-ar", "16000", "-ac", "1", "-c:a", "flac", str(p))
        add("libri_" + r["id"], "audio", p, "en", r["text"], duration=r["dur"], source="librispeech test-clean (human)")
    # 10-minute concatenation, in scratch
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); lst = []
        for i, r in enumerate(rows):
            w = t / f"{i}.wav"; w.write_bytes(r["wav"]); lst.append(f"file '{w}'\n")
        (t / "l.txt").write_text("".join(lst))
        out = SCRATCH / "long_librispeech_10min.flac"
        sh("ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(t / "l.txt"), "-ar", "16000", "-ac", "1", "-c:a", "flac", str(out))
    add("aud_long10", "audio", out, "en", " ".join(r["text"] for r in rows), duration=dur(out), source=f"{len(rows)} librispeech utterances concatenated", scratch=True)


def real_fleurs():
    d = Path(tempfile.mkdtemp());
    tsv = net("https://huggingface.co/datasets/google/fleurs/resolve/main/data/hu_hu/test.tsv").decode()
    tx = {}
    for ln in tsv.splitlines():
        c = ln.split("\t")
        if len(c) > 3:
            tx.setdefault(c[1], (c[2], c[3]))
    data = net("https://huggingface.co/datasets/google/fleurs/resolve/main/data/hu_hu/audio/test.tar.gz", rng="0-25000000")
    names = []
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r|gz") as tf:
            for m in tf:
                if m.name.endswith(".wav"):
                    f = tf.extractfile(m).read()
                    if len(f) >= m.size:
                        (d / Path(m.name).name).write_bytes(f); names.append(Path(m.name).name)
    except (EOFError, tarfile.ReadError):
        pass
    k = 0
    for n in names:
        if n not in tx or k >= 5:
            continue
        p = AUD / f"fleurs_hu_{k}.flac"
        sh("ffmpeg", "-loglevel", "error", "-y", "-i", str(d / n), "-ar", "16000", "-ac", "1", "-c:a", "flac", str(p))
        add(f"fleurs_hu_{k}", "audio", p, "hu", tx[n][0], duration=dur(p), source="FLEURS hu_hu test (human)", norm_gt=tx[n][1]); k += 1
    shutil.rmtree(d)


def real_funsd():
    j = json.loads(net("https://datasets-server.huggingface.co/rows?dataset=nielsr/funsd&config=default&split=test&offset=0&length=4"))
    for r in j["rows"][:4]:
        rw = r["row"]; p = IMG / f"funsd_{r['row_idx']}.png"
        net(rw["image"]["src"], p)
        Image.open(p).convert("RGB").save(p)
        add(f"funsd_{r['row_idx']}", "image", p, "en", " ".join(rw["words"]), metric="bag", source="FUNSD test (real scanned form)")


if __name__ == "__main__":
    if "--append-hard" in sys.argv:   # add the hard photo to an existing manifest without regenerating the (random-noise) audio
        M[:] = json.loads((HERE / "manifest.json").read_text()); phone_hard()
        seen = {}
        for m in M:
            seen[m["id"]] = m
        (HERE / "manifest.json").write_text(json.dumps(list(seen.values()), ensure_ascii=False, indent=1)); sys.exit(0)
    for fn in (social, hu_para, receipt, phone, phone_hard, two_col, code, slide, lowcon, hu_receipt, pdfs, tts_clips, meeting):
        fn()
    if "--no-net" not in sys.argv:
        for fn in (real_funsd, real_libri, real_fleurs):
            try:
                fn()
            except Exception as e:  # network optional
                print("SKIP", fn.__name__, repr(e))
    (HERE / "manifest.json").write_text(json.dumps(M, ensure_ascii=False, indent=1))
    print(len(M), "fixtures;", sum(f.stat().st_size for f in HERE.rglob("*") if f.is_file()) // 1024, "KB in repo")
