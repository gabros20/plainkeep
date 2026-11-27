# Real OCR and speech extraction (core design M6 exit test, format 0.3 §16)

Run 2026-11-26 on an Apple M3 Pro under heavy load from parallel agents (load average 10–60), so the times are
pessimistic. Written up by the main session from the agent's findings; the agent's own write of this file was refused by
the harness. The full tables are in `results/results.md`, and the raw data is in `results/results.json`.

## What is here

- `fixtures/make_fixtures.py` regenerates 34 fixtures with ground truth:
  - images: 11 synthetic, plus 4 real FUNSD scans;
  - PDFs: one scanned, one digital;
  - speech: `say` clips including Hungarian, a noisy 3-voice meeting, and 5 LibriSpeech and 5 FLEURS-Hungarian human clips;
  - a 622 s clip, kept in the scratchpad.
- `run_all.py` runs every engine twice. It records CER/WER, s/page or RTF, peak RSS and whether the two outputs are
  byte-identical.
- `engines/` holds the Swift helpers for Apple Vision and SpeechTranscriber.
- `make_vault.py` writes `out-vault/`, 34 records that `proto/media/pkmedia.py` lints with 0 errors and 0 warnings.
- `check_hazards.py` and `analysis.py` hold the sealing and fence evidence. 11 of 14 hazard tests pass; the 3 failures
  are real reader bugs, described below.
- Rerun: `./run.sh`.

## Results

**OCR (CER, lower is better)**

| | Apple Vision | tesseract eng+hun | qwen3-vl:4b (ollama) |
|---|---|---|---|
| Clean and mildly degraded images | 0.000 | ~0.000 | 0.000 |
| Hungarian paragraph | 0.012 (ő→ö, ű→ú) | 0.000 | 0.000 |
| Receipt | 0.387 (columns split) | 0.073 | 0.208 (dropped every price, silently) |
| Hard phone photo | 0.000 | 1.000 (empty) | 0.000 |
| FUNSD real scans (bag F1) | 0.92 | 0.64 | 0.95 |
| Speed / memory | 0.2 s/page, 67 MB | 0.36 s/page, 80 MB | 7 s/page, ~5 GB |

- PDFs:
  - The scanned 3-page PDF OCRs at about 0.001 CER with Vision or tesseract, and 0.003 with qwen.
  - The digital PDF gives 0.000 from its text layer and 0.021 through OCR, so use the text layer when there is one.
- Layout: rebuilding rows from Vision's boxes fixes receipts (0.004) but breaks two-column text (0.711). Line boxes are
  needed to decide between the two.

**Speech (WER, lower is better)**

| | English, human | Hungarian, human | 10-min English | RTF | RSS |
|---|---|---|---|---|---|
| whisper.cpp large-v3-turbo q5_0 | 0.006 | 0.170 | 0.025 | 0.09–0.2 | 0.9 GB |
| whisper.cpp small | 0.041 | 0.424 | 0.033 | 0.05–0.13 | 0.9 GB |
| Apple SpeechTranscriber | 0.006 | not supported | 0.021 | 0.017 | 22 MB |
| gemma4:e4b (ollama) | 0.008 | 0.562 | not run | 0.2 | 4.1 GB |

**Determinism.** Reruns were byte-identical on every pair: 52 of 52 for OCR and 82 of 82 for speech. Different engines give
different bytes: Vision against tesseract matched 0 of 15, and turbo against small 4 of 16.

**Diarization.** tinydiarize found 0 turns in a meeting with 5 turns and 3 voices.

## Findings that change decisions

- **Apple has no Hungarian** on device: Vision has none, SpeechTranscriber has none, and `SFSpeechRecognizer(hu-HU)` has no
  on-device mode. On iOS, keep the original and extract on the desktop after sync.
- **gemma4:e4b takes audio** only through `/v1/chat/completions` with an `input_audio` wav part. ollama's native
  `/api/chat` silently ignores audio.
- **qwen3-vl:4b ignores `think:false`** and can spend its whole token budget reasoning. An assistant prefill of an empty
  `<think></think>` block fixes it.
- **Vision confidence is quantised** to 1, 0.5 or 0.3. Every Hungarian line scored 0.5, which makes it a weak signal that
  the language is unsupported.

## Recommended defaults

| Platform | Images | PDFs | Speech |
|---|---|---|---|
| macOS engine | Vision; tesseract `eng+hun` for Hungarian and as fallback; qwen3-vl only as an opt-in provider | Text layer if a page has about 40 or more characters, otherwise OCR per page | whisper large-v3-turbo; Apple speech as a fast English path |
| iOS capture (untested on device) | Vision | | SpeechAnalyzer |
| Linux (inferred) | tesseract | pdftotext | whisper.cpp |

On iOS, languages Apple doesn't support (such as Hungarian) wait for the desktop.

## Changes to the record and the media profile

1. **Never seal extracted text** (format §16 "Sealed sections"; media fit test §5 rule 5 and the §4 table, which lists
   Transcript as sealed).
   - A different engine, model or version gives different bytes, so a sealed transcript stops verifying when it is
     re-extracted.
   - Seal only captured text (platform captions, an article snapshot) or a transcript a person has accepted.
   - In the `source` contract use `sealed: [Content]`, and add `## Text`, `## Text in image` and `## Transcript` to
     `derived`.
2. **Provenance keys,** flat (§16):
   - `extracted_by`: name and version;
   - `extractor_model`;
   - `extractor_digest`: the whisper model-file sha256, the ollama digest or the tesseract traineddata hashes. Apple
     frameworks have none, so the OS version goes in `extracted_by`;
   - `extractor_params`: temperature, seed, `route=text-layer|ocr`, language mode;
   - `extracted_at`;
   - `text_language`;
   - `text_confidence`, optional;
   - `extracted_sha256`.
3. **Re-extraction policy.** `extracted_sha256` is the hash of the derived section as written.
   - If it still matches, a new extraction may replace the section and its provenance keys.
   - If it doesn't, a person has edited it: the new text goes beside it as `## Transcript (whisper-small)`.
   - Tested: changing one word flips the hash, and editing `## Notes` does not.
4. **Fenced blocks are opaque** to sections, headings, anchors and links (§16). Derived text goes in a fenced `text` block,
   with a longer fence if the text contains one.
5. **Anchors** (media fit test §5 rule 8).
   - Segment-level `^tNNNN`, the start second, is enough. On the 10-minute file, turbo gave 54 segments (mean 11.5 s,
     max 28.6 s), small gave 122 and Apple gave 103.
   - Same-second collisions take a suffix (`t0012b`).
   - Allow more than 4 digits, because 4 overflow at 2.8 h.
   - Word-level timings live in `.pk/`.
   - Re-extraction renumbers anchors, so links to them survive only if the section is kept (points 1 and 3).
   - PDF pages need no new anchor: `### Page N` with `[[doc#Page 2]]` works.
6. **Extractor interface** (media fit test §6): returns the language, confidence, model digest and, for OCR, line boxes.
7. **Speaker labels** (§16 `**Anna:**`) stay optional; nothing tested produces them.

## Reader bugs found (fence handling)

All three use `out-vault/sources/image/2026/edge-hazards.md`, whose OCR text in a fenced block contains `# Not a heading`,
`## Notes`, `---`, `x = 1 ^t0001` and an inner fence.

- **`pkmedia.section()`** ends the section at the `## Notes` line inside the fence. It returns 1 line instead of 7, so a
  seal over that section would not cover the rest.
- **`pk2.headings()`** (`proto/pk2/pk2.py:266`) counts the `# Not a heading` line inside the fence as a heading, which
  creates a phantom link target.
- **`pkmedia.ANCHOR`** (`proto/media/pkmedia.py:32`) matches `^t0001` inside the fence, so `[[edge-hazards#^t0001]]`
  resolves to a line of OCR text.

Wikilinks inside fences are already ignored, through `strip_code`. Blanking fenced content before scanning fixes all three;
the "opaque" tests in `check_hazards.py` pass.

**Follow-up (main session):** all three bugs are now fixed in the prototypes, and `check_hazards.py` passes 14 of 14.
- `pk2.fenced_lines()` and `pk2.blank_fences()` handle backtick and tilde fences, with longer closing fences.
- `pk2.headings()`, `pkmedia.section()`, `has_section()` and the new `pkmedia.anchors()` all skip fenced lines.
- Two checks were corrected:
  - the section check now expects the whole fence block, including the fence lines;
  - the anchor check now goes through `pkmedia.anchors()` instead of the raw regex.

The pk2, media and storage suites still pass.

## Not verified

- **Platforms:** anything on iOS or Linux. Vision and Speech language lists depend on the OS version.
- **Diarization:** real diarization with pyannote or similar.
- **gemma4:** its audio length limit. 27 s worked; the 10-minute file was not tried.
- **Whisper:** long music, silence and overlapping speech.
- **Harder documents:**
  - photographed documents beyond 4 FUNSD scans;
  - handwriting and complex tables;
  - tesseract tuning (PSM, upscaling, binarisation).
- **Conditions:**
  - timings on an idle machine;
  - determinism across machines, OS versions or whisper.cpp versions;
  - the cost of downloading Apple speech assets (en_US was already installed).
- **Caveat:** the Hungarian whisper WER includes spelling variants such as "Hong Kong" against "Hongkong".
