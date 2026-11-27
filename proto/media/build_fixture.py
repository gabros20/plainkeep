#!/usr/bin/env python3
"""Build a mymind-style test vault: every kind of thing a bookmarking app keeps, written the way
the Plainkeep Format 0.3 proposal says, and openable as an Obsidian vault.

    python3 build_fixture.py <dir>

Media is real where the machine can make it: images, video and audio come from ffmpeg, speech from
macOS `say`, the PDF is written by hand, the database by sqlite3. What an extractor would produce
(OCR text, transcripts, summaries) is written as fixture text: this tests where those results live
and how they are found, not how good an extractor is.
"""
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

TODAY = "2026-11-25"
NOTE = "local-first-software-keeps-the-primary-copy-on-your-device"


def rid(slug):
    return "pk_" + hashlib.sha256(slug.encode()).hexdigest()[:12]


def sha_bytes(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sealed_hash(body, sections, root=None):
    """The seal, computed by the same function lint checks it with."""
    import pkmedia

    def resolve(name):
        hits = list(Path(root).rglob(name)) if root else []
        return sha_bytes(hits[0]) if hits else None
    return pkmedia.seal(body, sections, resolve)


def section(body, name):
    out, on = [], False
    for ln in body.split("\n"):
        if ln.startswith("## ") or ln.startswith("# "):
            on = ln[3:].strip().lower() == name.lower() if ln.startswith("## ") else False
            continue
        if on:
            out.append(ln)
    return "\n".join(out).strip()


def q(v):
    s = str(v)
    if s == "" or any(c in s for c in ':#[]{},&*!|>\'"%@`') or s.lower() in ("yes", "no", "true", "false", "null"):
        return json.dumps(s, ensure_ascii=False)
    return s


def header(fm):
    lines = []
    for k, v in fm.items():
        if v is None:
            continue
        lines.append(f"{k}: [{', '.join(q(x) for x in v)}]" if isinstance(v, list) else f"{k}: {q(v)}")
    return "---\n" + "\n".join(lines) + "\n---\n\n"


def write(root, rel, fm, body):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(header(fm) + body.strip("\n") + "\n", encoding="utf-8")
    return p


def ff(*args):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


def say(text, out):
    with tempfile.TemporaryDirectory() as d:
        aiff = Path(d) / "s.aiff"
        subprocess.run(["say", "-o", str(aiff), text], check=True)
        ff("-i", str(aiff), "-c:a", "aac", "-b:a", "64k", str(out))


def probe(p, default):
    """Duration in whole seconds, measured the way a media-probe extractor would."""
    if not shutil.which("ffprobe") or not Path(p).exists():
        return default
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    try:
        return round(float(r.stdout.strip()))
    except ValueError:                         # ffprobe prints N/A for an empty or odd file
        return default


def tone(out, secs=2):
    ff("-f", "lavfi", "-i", f"sine=frequency=440:duration={secs}", "-c:a", "aac", str(out))


def pdf(out, title, line):
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        None,
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    stream = f"BT /F1 24 Tf 72 760 Td ({title}) Tj ET\nBT /F1 12 Tf 72 730 Td ({line}) Tj ET"
    objs[3] = f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream"
    buf, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(buf))
        buf += f"{i} 0 obj\n{o}\nendobj\n".encode()
    x = len(buf)
    buf += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    buf += b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    buf += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode()
    Path(out).write_bytes(buf)


TYPES = {
    "source": dict(
        collection="sources", path="{kind}/{created:yyyy}/{slug}",
        kinds=["bookmark", "article", "post", "image", "video", "pdf", "product", "recording"],
        required=["title", "kind", "captured"],
        properties=["origin: url", "captured: date", "sha256: text", "file: file", "file_sha256: text",
                    "media_type: text", "bytes: number", "thumbnail: file", "width: number", "height: number",
                    "colors: list", "duration: number", "pages: number @pdf", "site: text @article",
                    "platform: text @post", "author_handle: text @post", "posted: date @post",
                    "channel: text @video", "price: number @product", "currency: text @product",
                    "brand: text @product", "projects: links(project)"],
        sealed=["Content", "Transcript"], append_only=["Highlights"],
        derived=["colors", "width", "height", "bytes", "media_type", "duration", "pages", "## Text in image", "## Summary"],
        prose="Something made elsewhere and kept here: a link, article, post, image, video, PDF, product or "
              "recording. Its sealed sections (Content, Transcript) never change after capture and `sha256` "
              "covers them; a binary original is a twin file whose bytes `file_sha256` covers. Notes and "
              "highlights are yours and may change."),
    "capture": dict(collection="captures", path="{created:yyyy}/{slug}", kinds=["text", "voice", "screenshot"],
                    statuses=["inbox", "triaged"], required=["kind", "status"],
                    properties=["file: file", "file_sha256: text", "media_type: text", "duration: number"],
                    derived=["duration", "media_type", "## Transcript"],
                    prose="Something you put in quickly, to be triaged into notes, tasks or sources."),
    "meeting": dict(collection="meetings", path="{created:yyyy}/{slug}", required=["title", "date"],
                    properties=["date: date", "attendees: links(person)", "recording: link(source)",
                                "projects: links(project)"],
                    append_only=["Log"],
                    prose="A meeting: who, when, what was decided, what happens next. The recording and its "
                          "transcript are a source; this record holds the meaning."),
    "drawing": dict(collection="drawings", path="{slug}", kinds=["excalidraw", "tldraw"], suffixes=["excalidraw"],
                    properties=["file: file"],
                    prose="A drawing. Excalidraw drawings are themselves Markdown (the plugin's format) and keep "
                          "the plugin's own header keys; tldraw drawings are a `.tldr` twin file."),
    "canvas": dict(collection="canvases", path="{slug}", properties=["file: file"],
                   prose="A spatial board in JSON Canvas 1.0, kept as a twin `.canvas` file. Its file nodes and "
                         "the wikilinks in its text nodes are links of this record."),
    "dataset": dict(collection="datasets", path="{slug}",
                    properties=["file: file", "media_type: text", "tables: list"],
                    derived=["tables", "## Schema"],
                    prose="A data file kept whole (SQLite, CSV, Parquet). The record describes it; the engine "
                          "reads its schema; it is never merged line by line."),
    "note": dict(collection="notes", path="{slug}", kinds=["concept", "fact", "trend", "howto", "question"],
                 statuses=["active", "superseded"], max_words=400, append_only=["Evidence"],
                 prose="One idea, titled as a sentence, with dated evidence."),
    "map": dict(collection="maps", path="{slug}", kinds=["home", "collection", "topic", "space"],
                prose="A record whose job is to link. A `space` map holds a saved view in a ```base block."),
    "person": dict(collection="people", path="{slug}", prose="A person."),
}


def type_record(name, d):
    fm = {"type": "type", "id": rid("type-" + name), "name": name, "collection": d["collection"],
          "path": d["path"], "statuses": d.get("statuses", []), "kinds": d.get("kinds", []),
          "required": d.get("required", []), "properties": d.get("properties", []),
          "append_only": d.get("append_only", []), "sealed": d.get("sealed", []),
          "derived": d.get("derived", []), "suffixes": d.get("suffixes", [])}
    if d.get("max_words"):
        fm["max_words"] = d["max_words"]
    return fm, d["prose"] + "\n\n## Template\n# {title}\n\n{current}\n"


def card(root, rel, fm, body, twin=None, sealed=(), seal_file=True):
    """Write a record; if it owns a twin file, fill in the file properties from the real bytes.
    A captured original (photo, PDF, recording) is sealed by file_sha256; a working file
    (canvas, drawing, database) is not, because it is meant to change."""
    if twin and seal_file:
        fm["file_sha256"] = sha_bytes(twin)
        fm["bytes"] = Path(twin).stat().st_size if "bytes" in fm or fm.get("type") == "source" else None
    if sealed:
        fm["sealed"] = list(sealed)
        fm["sha256"] = sealed_hash(body, sealed, root)
    return write(root, rel, fm, body)


def build(root):
    root = Path(root)
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    have_ff, have_say = bool(shutil.which("ffmpeg")), bool(shutil.which("say"))

    write(root, "vault.md", {"type": "vault", "id": rid("vault"), "title": "Media fit fixture", "format": "0.3-draft"},
          "A test vault holding every kind of thing a mymind-style app keeps.")
    for n, d in TYPES.items():
        fm, body = type_record(n, d)
        write(root, f"types/{n}.md", fm, body)

    def src(kind, slug):
        return root / "sources" / kind / "2026" / slug

    # ---- image, with OCR text and colours (derived)
    img = src("image", "brutalist-poster.png")
    img.parent.mkdir(parents=True, exist_ok=True)
    if have_ff:
        ff("-f", "lavfi", "-i", "color=c=0x2b2b2b:s=320x240", "-f", "lavfi", "-i", "color=c=0xe63b2e:s=120x240",
           "-filter_complex", "[0][1]overlay=200:0", "-frames:v", "1", str(img))
    card(root, "sources/image/2026/brutalist-poster.md",
         {"type": "source", "id": rid("brutalist-poster"), "title": "Brutalist concert poster", "kind": "image",
          "origin": "https://example.org/posters/beton", "captured": "2026-11-18", "file": "[[brutalist-poster.png]]",
          "media_type": "image/png", "width": 320, "height": 240, "colors": ["#2b2b2b", "#e63b2e"],
          "created": "2026-11-18", "tags": ["typography", "poster"], "author": "human:tamas"},
         "# Brutalist concert poster\n\n![[brutalist-poster.png]]\n\n## Notes\n\nHeavy grid, one red block. "
         "Good reference for the app's empty states.\n\n## Text in image\n\nBETON LIVE 12.03 KULTURHAUS\n",
         twin=img)

    # ---- online video: no original, a thumbnail twin, transcript from captions (sealed)
    th = src("video", "local-first-talk.jpg")
    th.parent.mkdir(parents=True, exist_ok=True)
    if have_ff:
        ff("-f", "lavfi", "-i", "testsrc=size=320x180", "-frames:v", "1", str(th))
    body = ("# Talk: local-first software\n\n![](https://www.youtube.com/watch?v=EXAMPLE0001)\n\n## Transcript\n\n"
            "- [00:00:05] Local-first software keeps the primary copy of your data on your own device. ^t0005\n"
            "- [00:01:12] The cloud becomes a relay and a backup, not the owner. ^t0112\n"
            "- [00:02:40] Conflict-free merging is what makes offline editing safe. ^t0240\n\n"
            "## Notes\n\nThe relay framing is the useful bit for plainkeep sync.\n")
    card(root, "sources/video/2026/local-first-talk.md",
         {"type": "source", "id": rid("local-first-talk"), "title": "Talk: local-first software", "kind": "video",
          "origin": "https://www.youtube.com/watch?v=EXAMPLE0001", "captured": "2026-11-21",
          "thumbnail": "[[local-first-talk.jpg]]", "channel": "Example Conf", "duration": 2700, "created": "2026-11-21"},
         body, sealed=["Transcript"])

    # ---- local video file
    mp4 = src("video", "kitchen-timelapse.mp4")
    if have_ff:
        ff("-f", "lavfi", "-i", "testsrc=duration=2:size=320x240:rate=15", "-c:v", "mpeg4", "-pix_fmt", "yuv420p", str(mp4))
    card(root, "sources/video/2026/kitchen-timelapse.md",
         {"type": "source", "id": rid("kitchen-timelapse"), "title": "Kitchen renovation timelapse", "kind": "video",
          "origin": "camera roll", "captured": "2026-11-19", "file": "[[kitchen-timelapse.mp4]]",
          "media_type": "video/mp4", "duration": 2, "width": 320, "height": 240, "created": "2026-11-19"},
         "# Kitchen renovation timelapse\n\n![[kitchen-timelapse.mp4]]\n", twin=mp4)

    # ---- PDF with extracted text (sealed) + highlights (append-only) + notes
    p = src("pdf", "attention-is-all-you-need.pdf")
    p.parent.mkdir(parents=True, exist_ok=True)
    pdf(p, "Attention Is All You Need", "The Transformer relies entirely on attention.")
    card(root, "sources/pdf/2026/attention-is-all-you-need.md",
         {"type": "source", "id": rid("attention-is-all-you-need"), "title": "Attention Is All You Need", "kind": "pdf",
          "origin": "https://arxiv.org/abs/1706.03762", "captured": "2026-11-20",
          "file": "[[attention-is-all-you-need.pdf]]", "media_type": "application/pdf", "pages": 1, "created": "2026-11-20"},
         "# Attention Is All You Need\n\n![[attention-is-all-you-need.pdf]]\n\n## Content\n\n"
         "The Transformer relies entirely on attention.\n\n## Highlights\n\n"
         "- 2026-11-20 · relies entirely on attention\n\n## Notes\n\nRead for the reading group.\n",
         twin=p, sealed=["Content"])

    # ---- social post with two images
    for i, c in ((1, "0x1f6feb"), (2, "0xf2cc60")):
        pi = src("post", f"llm-wiki-post-{i}.png")
        pi.parent.mkdir(parents=True, exist_ok=True)
        if have_ff:
            ff("-f", "lavfi", "-i", f"color=c={c}:s=200x200", "-frames:v", "1", str(pi))
    body = ("# Post: an LLM-maintained wiki\n\n## Content\n\nKeep raw sources, let the model maintain a wiki of "
            "linked pages, and lint it for contradictions.\n\n![[llm-wiki-post-1.png]]\n![[llm-wiki-post-2.png]]\n\n"
            "## Notes\n\nSame shape as the plainkeep review loop.\n")
    card(root, "sources/post/2026/llm-wiki-post.md",
         {"type": "source", "id": rid("llm-wiki-post"), "title": "Post: an LLM-maintained wiki", "kind": "post",
          "origin": "https://x.com/example/status/1", "captured": "2026-11-22", "platform": "x",
          "author_handle": "example", "posted": "2026-11-21", "created": "2026-11-22"},
         body, sealed=["Content"])

    # ---- article: readable snapshot (sealed), inline image twin, highlights, AI summary (derived)
    ai = src("article", "local-first-software-1.png")
    ai.parent.mkdir(parents=True, exist_ok=True)
    if have_ff:
        ff("-f", "lavfi", "-i", "color=c=0x3fb950:s=400x200", "-frames:v", "1", str(ai))
    body = ("# Local-first software\n\n## Content\n\nCloud apps make it easy to collaborate but take away "
            "ownership. Local-first software keeps the primary copy on your device and syncs in the "
            "background.\n\n![[local-first-software-1.png]]\n\nSeven ideals: fast, multi-device, offline, "
            "collaboration, longevity, privacy, user control.\n\n## Highlights\n\n"
            "- 2026-11-22 · keeps the primary copy on your device\n\n## Summary\n\n"
            "Argues apps should own data locally and use the network only to sync.\n\n## Notes\n\n")
    card(root, "sources/article/2026/local-first-software.md",
         {"type": "source", "id": rid("local-first-software"), "title": "Local-first software", "kind": "article",
          "origin": "https://www.inkandswitch.com/local-first/", "site": "inkandswitch.com",
          "captured": "2026-11-22", "created": "2026-11-22"},
         body, sealed=["Content"])

    # ---- product
    jp = src("product", "ergonomic-chair.jpg")
    jp.parent.mkdir(parents=True, exist_ok=True)
    if have_ff:
        ff("-f", "lavfi", "-i", "color=c=0x6e7681:s=320x320", "-frames:v", "1", str(jp))
    card(root, "sources/product/2026/ergonomic-chair.md",
         {"type": "source", "id": rid("ergonomic-chair"), "title": "Ergonomic office chair", "kind": "product",
          "origin": "https://example.org/shop/chair", "captured": "2026-11-23", "file": "[[ergonomic-chair.jpg]]",
          "media_type": "image/jpeg", "price": 1290, "currency": "EUR", "brand": "Example Seating",
          "colors": ["#6e7681"], "created": "2026-11-23"},
         "# Ergonomic office chair\n\n![[ergonomic-chair.jpg]]\n\n## Notes\n\nCheck lumbar support in store.\n",
         twin=jp)

    # ---- meeting recording (real speech when `say` exists) + sealed transcript with timestamp anchors
    lines = [("00:00:02", "Anna", "The sync engine must work without Obsidian.", "t0002"),
             ("00:00:09", "Tamas", "Kleppmann's local-first paper is the model: the device owns the data.", "t0009"),
             ("00:00:17", "Anna", "Decision: binary files are never merged, only kept as conflict copies.", "t0017")]
    rec = src("recording", "design-review-2026-11-20-recording.m4a")
    rec.parent.mkdir(parents=True, exist_ok=True)
    if have_say and have_ff:
        say(" ".join(t for _, _, t, _ in lines), rec)
    elif have_ff:
        tone(rec)
    tr = "\n".join(f"- [{ts}] **{who}:** {t} ^{a}" for ts, who, t, a in lines)
    card(root, "sources/recording/2026/design-review-2026-11-20-recording.md",
         {"type": "source", "id": rid("design-review-rec"), "title": "Design review recording, 2026-11-20",
          "kind": "recording", "origin": "laptop microphone", "captured": "2026-11-20",
          "file": "[[design-review-2026-11-20-recording.m4a]]", "media_type": "audio/mp4", "duration": probe(rec, 24),
          "created": "2026-11-20"},
         f"# Design review recording, 2026-11-20\n\n![[design-review-2026-11-20-recording.m4a]]\n\n## Transcript\n\n{tr}\n",
         twin=rec, sealed=["Transcript"])

    # ---- the meeting itself, with an unowned whiteboard photo in attachments/
    wb = root / "attachments" / "whiteboard-photo.jpg"
    wb.parent.mkdir(parents=True, exist_ok=True)
    if have_ff:
        ff("-f", "lavfi", "-i", "color=c=0xffffff:s=320x240", "-frames:v", "1", str(wb))
    write(root, "people/anna-example.md", {"type": "person", "id": rid("anna-example"), "title": "Anna Example"},
          "# Anna Example\n\nWorks on sync.\n")
    write(root, "meetings/2026/2026-11-20-design-review.md",
          {"type": "meeting", "id": rid("2026-11-20-design-review"), "title": "Design review: sync",
           "date": "2026-11-20", "attendees": ["[[anna-example]]"],
           "recording": "[[design-review-2026-11-20-recording]]", "created": "2026-11-20"},
          f"# Design review: sync\n\nAgreed the sync engine is format-native; see [[{NOTE}]].\n\n"
          "![[whiteboard-photo.jpg]]\n\n## Decisions\n\n"
          "- Binary files are never merged ([[design-review-2026-11-20-recording#^t0017]]).\n\n"
          "## Actions\n\n- [ ] Anna: write the conflict-copy rule into the spec\n\n## Log\n\n")

    # ---- voice memo capture (real speech) with transcript
    vm = root / "captures" / "2026" / "voice-2026-11-24-0812.m4a"
    vm.parent.mkdir(parents=True, exist_ok=True)
    spoken = "Idea: serendipity is just freshness for bookmarks. Resurface old cards like re-check dates."
    if have_say and have_ff:
        say(spoken, vm)
    elif have_ff:
        tone(vm)
    card(root, "captures/2026/voice-2026-11-24-0812.md",
         {"type": "capture", "id": rid("voice-2026-11-24-0812"), "title": "Voice memo 08:12", "kind": "voice",
          "status": "inbox", "file": "[[voice-2026-11-24-0812.m4a]]", "media_type": "audio/mp4", "duration": probe(vm, 6),
          "created": "2026-11-24"},
         f"# Voice memo 08:12\n\n![[voice-2026-11-24-0812.m4a]]\n\n## Transcript\n\n{spoken}\n", twin=vm)

    # ---- the note everything points at
    write(root, f"notes/{NOTE}.md",
          {"type": "note", "id": rid(NOTE), "title": "Local-first software keeps the primary copy on your device",
           "kind": "concept", "status": "active", "created": "2026-11-22", "checked": "2026-11-22", "volatility": "slow"},
          "# Local-first software keeps the primary copy on your device\n\nThe device holds the real copy; servers "
          "relay and back up. Sync merges copies instead of asking a server which one is true.\n\n## Evidence\n\n"
          "- 2026-11-21 · [[local-first-talk#^t0112]] · the cloud as relay, not owner\n"
          "- 2026-11-22 · [[local-first-software#Content]] · the seven ideals\n"
          "- 2026-11-20 · [[design-review-2026-11-20-recording#^t0009]] · adopted as the plainkeep model\n\n"
          "## Related\n\n")

    # ---- Excalidraw drawing: the plugin's own Markdown format, plus PKF keys in its header
    scene = {"type": "excalidraw", "version": 2, "source": "https://github.com/zsviczian/obsidian-excalidraw-plugin",
             "elements": [
                 {"id": "Rk1", "type": "rectangle", "x": 0, "y": 0, "width": 260, "height": 120, "angle": 0,
                  "strokeColor": "#1e1e1e", "backgroundColor": "transparent", "fillStyle": "solid", "strokeWidth": 2,
                  "strokeStyle": "solid", "roughness": 1, "opacity": 100, "groupIds": [], "seed": 1, "version": 1,
                  "versionNonce": 1, "isDeleted": False, "boundElements": [], "updated": 1, "link": None, "locked": False},
                 {"id": "Tx1a2b3c", "type": "text", "x": 20, "y": 40, "width": 220, "height": 25, "angle": 0,
                  "strokeColor": "#1e1e1e", "backgroundColor": "transparent", "fillStyle": "solid", "strokeWidth": 2,
                  "strokeStyle": "solid", "roughness": 1, "opacity": 100, "groupIds": [], "seed": 2, "version": 1,
                  "versionNonce": 2, "isDeleted": False, "boundElements": [], "updated": 1, "link": None,
                  "locked": False, "text": "Core engine", "rawText": "Core engine", "originalText": "Core engine",
                  "fontSize": 20, "fontFamily": 1, "textAlign": "left", "verticalAlign": "top",
                  "containerId": None, "lineHeight": 1.25}],
             "appState": {"gridSize": None, "viewBackgroundColor": "#ffffff"}, "files": {}}
    write(root, "drawings/system-sketch.excalidraw.md",
          {"type": "drawing", "id": rid("system-sketch"), "title": "System sketch", "kind": "excalidraw",
           "created": "2026-11-24", "excalidraw-plugin": "parsed", "tags": ["excalidraw"]},
          "==⚠  Switch to EXCALIDRAW VIEW in the MORE OPTIONS menu of this document. ⚠==\n\n"
          "# Excalidraw Data\n\n## Text Elements\n"
          f"Core engine owns the index, see [[{NOTE}]] ^Tx1a2b3c\n\n"
          "## Embedded Files\nf1a2b3c4d5e6: [[brutalist-poster.png]]\n\n"
          f"%%\n## Drawing\n```json\n{json.dumps(scene, indent=1)}\n```\n%%\n")

    # ---- tldraw: native .tldr twin (structure only; not opened in tldraw)
    tl = root / "drawings" / "board-flow.tldr"
    tl.write_text(json.dumps({"tldrawFileFormatVersion": 1, "schema": {"schemaVersion": 2, "sequences": {}},
                              "records": [
                                  {"typeName": "document", "id": "document:document", "name": "", "meta": {}},
                                  {"typeName": "page", "id": "page:page", "name": "Page 1", "index": "a1", "meta": {}},
                                  {"typeName": "shape", "id": "shape:t1", "type": "text", "parentId": "page:page",
                                   "index": "a1", "x": 0, "y": 0, "rotation": 0, "isLocked": False, "opacity": 1,
                                   "meta": {}, "props": {"text": "Share sheet -> clip module -> source record. "
                                                                  "See [[local-first-software]]"}}]}, indent=1))
    card(root, "drawings/board-flow.md",
         {"type": "drawing", "id": rid("board-flow"), "title": "Capture flow board", "kind": "tldraw",
          "file": "[[board-flow.tldr]]", "created": "2026-11-24"},
         "# Capture flow board\n\nHow a saved link becomes a card. Open [[board-flow.tldr]] in tldraw.\n", twin=tl,
         seal_file=False)

    # ---- JSON Canvas board with a twin card
    cv = root / "canvases" / "research-map.canvas"
    cv.parent.mkdir(parents=True, exist_ok=True)
    cv.write_text(json.dumps({"nodes": [
        {"id": "n1", "type": "text", "text": "# Why own the data?\nCompare with [[local-first-software]]",
         "x": 0, "y": 0, "width": 300, "height": 160},
        {"id": "n2", "type": "file", "file": f"notes/{NOTE}.md", "x": 360, "y": 0, "width": 400, "height": 300},
        {"id": "n3", "type": "file", "file": "sources/image/2026/brutalist-poster.png", "x": 0, "y": 220,
         "width": 300, "height": 225},
        {"id": "n4", "type": "link", "url": "https://www.inkandswitch.com/local-first/", "x": 360, "y": 340,
         "width": 400, "height": 200},
        {"id": "g1", "type": "group", "label": "Ownership research", "x": -40, "y": -40, "width": 840, "height": 620}],
        "edges": [{"id": "e1", "fromNode": "n1", "fromSide": "right", "toNode": "n2", "toSide": "left",
                   "label": "argues"}]}, indent=1))
    card(root, "canvases/research-map.md",
         {"type": "canvas", "id": rid("research-map"), "title": "Research map: ownership", "file": "[[research-map.canvas]]",
          "created": "2026-11-24"},
         "# Research map: ownership\n\nBoard for the sync design. Open [[research-map.canvas]].\n", twin=cv,
         seal_file=False)

    # ---- SQLite dataset
    db = root / "datasets" / "reading-log.sqlite"
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.executescript("CREATE TABLE books(id INTEGER PRIMARY KEY, title TEXT, author TEXT);"
                      "CREATE TABLE reads(book_id INTEGER, started TEXT, finished TEXT, rating INTEGER);"
                      "INSERT INTO books VALUES (1,'Designing Data-Intensive Applications','Martin Kleppmann');"
                      "INSERT INTO reads VALUES (1,'2026-10-01','2026-11-02',5);")
    con.commit()
    con.close()
    card(root, "datasets/reading-log.md",
         {"type": "dataset", "id": rid("reading-log"), "title": "Reading log", "file": "[[reading-log.sqlite]]",
          "media_type": "application/vnd.sqlite3", "tables": ["books", "reads"], "created": "2026-11-24"},
         "# Reading log\n\nWhat I read and when. Kept whole as SQLite.\n\n## Schema\n\n"
         "- books(id, title, author)\n- reads(book_id, started, finished, rating)\n", twin=db,
         seal_file=False)

    # ---- maps: home, a topic map, and a mymind-style Smart Space as an Obsidian Bases block
    write(root, "maps/inspiration.md",
          {"type": "map", "id": rid("inspiration"), "title": "Inspiration", "kind": "space", "created": "2026-11-24"},
          "# Inspiration\n\nEverything visual I saved, newest first.\n\n```base\nfilters:\n  and:\n"
          "    - type == \"source\"\n    - kind == \"image\" || kind == \"product\" || kind == \"post\"\n"
          "views:\n  - type: cards\n    name: Inspiration\n    image: note.file\n    order:\n"
          "      - file.name\n      - note.captured\n```\n")
    write(root, "maps/local-first.md",
          {"type": "map", "id": rid("local-first"), "title": "Local-first", "kind": "topic", "created": "2026-11-24"},
          f"# Local-first\n\n[[{NOTE}]] is the idea. The [[local-first-software]] article and the "
          "[[local-first-talk]] say it; the [[research-map]] board lays it out.\n")
    write(root, "Home.md", {"type": "map", "id": rid("home"), "title": "Home", "kind": "home"},
          "# Home\n\n- [[local-first]]\n- [[inspiration]]\n")
    return root


if __name__ == "__main__":
    out = build(sys.argv[1] if len(sys.argv) > 1 else "fixture-vault")
    print(out)
