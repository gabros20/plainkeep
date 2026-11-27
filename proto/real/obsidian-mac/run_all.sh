#!/bin/sh
# Runs every case against the isolated instance on $PKRO_PORT (default 9555), results under results/$PKRO_RUN/.
# t5 uninstalls pk-contract, so it runs last.
set -e
cd "$(dirname "$0")"
export PKRO_RUN="${PKRO_RUN:-1.14.4}"
mkdir -p "results/$PKRO_RUN"
for t in t8_version t7_links; do python3 -B $t.py > "results/$PKRO_RUN/$t.log" 2>&1; done
python3 -B t1_dirty.py 5 > "results/$PKRO_RUN/t1_dirty.log" 2>&1
python3 -B t1_dirty.py 5 process_flushed,process_conflict_flushed flushed > "results/$PKRO_RUN/t1_dirty_flushed.log" 2>&1
for t in t2_rename t3_writers t4_canvas_excalidraw t6_hide_exclude t5_lifecycle; do python3 -B $t.py > "results/$PKRO_RUN/$t.log" 2>&1; done
echo ALL-DONE
