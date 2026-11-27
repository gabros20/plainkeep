#!/usr/bin/env bash
# One command: build, generate the corpora (kept between runs), run every benchmark REPS times,
# write results/bench-<timestamp>.{json,md}.
#   ./bench.sh                  full run (5 reps)
#   ./bench.sh --quick          smoke run (2 reps, fewer iterations)
#   ./bench.sh --long           also the F_FULLFSYNC relocation (several minutes)
#   PK_BENCH_DIR=/path ./bench.sh   where the (large) corpora live; default $TMPDIR/pk-bench
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.cargo/bin:$PATH"
DIR="${PK_BENCH_DIR:-${TMPDIR:-/tmp}/pk-bench}"
mkdir -p "$DIR"
cargo build --release -q
echo "load average now: $(uptime | sed 's/.*load averages*: //')" >&2
exec python3 bench/run.py --dir "$DIR" "$@"
