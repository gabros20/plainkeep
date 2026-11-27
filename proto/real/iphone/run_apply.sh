#!/bin/zsh
# Apply the checkpoint in one mode while sampling the WebContent process's physFootprint every 250 ms.
#   ./run_apply.sh <webcontent pid> <row|whole> <fts true|false> <tag>
set -u
cd "$(dirname "$0")"
PID=$1 MODE=$2 FTS=$3 TAG=$4
PY=../../ios-probe/.venv/bin/python
PM=../../ios-probe/.venv/bin/pymobiledevice3
OUT=results/mem-$TAG.jsonl
$PM developer dvt sysmon process monitor process -f pid=$PID -k pid -k physFootprint -i 250 -d 180000 -o $OUT >/dev/null 2>&1 &
MON=$!
sleep 6
echo "{\"mark\":\"start\",\"t\":\"$(date -u +%Y-%m-%dT%H:%M:%S.%N)\"}" > results/mark-$TAG.json
$PY -B phone_eval.py --wait --out results/apply-$TAG.json "pkReal.ckptApply('$MODE', $FTS, ${PASSES:-1})" 2>/dev/null | head -c 300; echo
echo "{\"mark\":\"end\",\"t\":\"$(date -u +%Y-%m-%dT%H:%M:%S)\"}" >> results/mark-$TAG.json
sleep 4
kill $MON 2>/dev/null; wait $MON 2>/dev/null
wc -l $OUT
