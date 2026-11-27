#!/bin/sh
# Reruns T1-T7 (T8 is manual, see results/SUMMARY.md). ~10 min. Run from proto/turso.
set -e
export PATH="$HOME/.cargo/bin:$PATH"
cargo build --release
B=./target/release
$B/t1_schema >/dev/null; $B/t2_interop >/dev/null; $B/t3_commit | tail -12
$B/t4_conc | tail -14; $B/t4_conc mixed 6 | tail -3
$B/t5_cdc >/dev/null; $B/t6_speed run 5; $B/t6b_probe >/dev/null
$B/gen_fts_corpus; (cd fts-probe-0.9.0-pre.6 && cargo build --release && ./target/release/fts-probe >/dev/null)
