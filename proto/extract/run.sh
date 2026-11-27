#!/bin/sh
# One command, from scratch: venv, fixtures, Swift helpers, all engines (twice), results, PKF vault, lint.
#   Needs: uv, ffmpeg, whisper-cli + ggml models in $PK_EXTRACT_SCRATCH/models, tesseract(+lang), poppler, ollama with qwen3-vl:4b.
set -e
cd "$(dirname "$0")"
[ -d .venv ] || { uv venv .venv --python 3.12 && uv pip install --python .venv/bin/python jiwer pillow numpy pypdf reportlab requests; }
[ -f fixtures/manifest.json ] || .venv/bin/python fixtures/make_fixtures.py
engines/build_swift.sh
.venv/bin/python run_all.py "$@"
.venv/bin/python make_vault.py
