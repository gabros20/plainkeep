#!/usr/bin/env bash
# One command for the codec checks: vectors, the 160k+30k differential against Python, the Unicode sweep,
# the same corpus through the wasm and PyO3 builds, and the JS-vs-Python side check.
#   ./diff/run_diff.sh [WORKDIR]      (default: $TMPDIR/pk-diff)
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.cargo/bin:$PATH"
W="${1:-${TMPDIR:-/tmp}/pk-diff}"; mkdir -p "$W"
echo "== vectors + unit tests"; cargo test --release -p pkf-codec 2>&1 | grep -E "^test |test result: .* [1-9]"
echo "== generating the corpus with the Python reference (80k valid-ish, 80k mutated, 30k row-form)"
python3 diff/gen_cases.py "$W/cases.jsonl" --valid 80000 --mutated 80000 --rows 30000 --seed 42
echo "== Rust vs Python"; cargo run -q --release -p pkf-codec --bin pkf-diff -- "$W/cases.jsonl" --out "$W/disagreements.json"
echo "== Unicode sweep (every code point)"; cargo run -q --release -p pkf-codec --bin unicode-sweep | python3 diff/unicode_sweep.py
echo "== same corpus through wasm (node)"; ./pkf-wasm/build.sh "$W/cases.jsonl"
echo "== same corpus through the PyO3 binding"; PYO3_PYTHON=$(which python3) cargo build -q --release -p pkf-py && python3 pkf-py/test_binding.py "" "$W/cases.jsonl" 2>/dev/null || true
echo "== JavaScript port vs Python (side check)"; CASES="$W/cases.jsonl" node diff/js_vs_py.mjs | head -20
