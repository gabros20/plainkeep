#!/usr/bin/env bash
# Build the codec as a raw wasm module and run the 24 vectors under node.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.cargo/bin:$PATH"
rustup target add wasm32-unknown-unknown >/dev/null 2>&1 || true
CARGO_PROFILE_RELEASE_OPT_LEVEL=z CARGO_PROFILE_RELEASE_LTO=true CARGO_PROFILE_RELEASE_PANIC=abort \
CARGO_PROFILE_RELEASE_STRIP=true CARGO_PROFILE_RELEASE_CODEGEN_UNITS=1 \
  cargo build -q --release -p pkf-wasm --target wasm32-unknown-unknown
W=target/wasm32-unknown-unknown/release/pkf_wasm.wasm
ls -l "$W" | awk '{print "wasm size:", $5, "bytes"}'
gzip -9 -c "$W" | wc -c | awk '{print "gzip -9:", $1, "bytes"}'
node pkf-wasm/run_vectors.mjs "$W" ../kernel/vectors/codec.json "${1:-}" "${2:-}"
