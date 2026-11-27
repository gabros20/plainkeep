#!/usr/bin/env bash
# One command: build fixture components (wasm32-wasip2), run the limit tests, run the benchmarks.
#   ./run.sh            tests (on-demand allocator) + tests (pooling allocator) + bench
#   ./run.sh tests      tests only
#   ./run.sh bench      bench only
set -euo pipefail
export PATH="$HOME/.cargo/bin:$PATH"
cd "$(dirname "$0")"
what="${1:-all}"
cargo build --release --target wasm32-wasip2 -p sandbox-guests 2>&1 | grep -E "^(error|warning: unused)" -A6 || true
if [[ "$what" == all || "$what" == tests ]]; then
  echo "=== limit tests, on-demand allocator ==="; PK_POOLING=0 cargo test -p sandbox-host --release --test limits -- --test-threads=1 --nocapture
  echo "=== limit tests, pooling allocator ===";   PK_POOLING=1 cargo test -p sandbox-host --release --test limits -- --test-threads=1 --nocapture
fi
if [[ "$what" == all || "$what" == bench ]]; then
  echo "=== benchmarks ==="; cargo run -p sandbox-host --release --bin bench
fi
