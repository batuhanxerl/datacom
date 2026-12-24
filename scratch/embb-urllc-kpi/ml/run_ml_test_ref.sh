#!/bin/bash
# QoS and PF reference runs for the unseen test contexts (B20, C20, H20), seeds 6-8.
OUT=${OUT:-results_ml/test_ref}; mkdir -p "$OUT"
BIN=${BIN:-$(ls build/scratch/embb-urllc-kpi/*embb-urllc-kpi* | head -1)}
{
for seed in 6 7 8; do for s in Qos PF; do
  f=$OUT/B20_${s}_s${seed}.csv; [ -s "$f" ] || echo "--scheduler=$s --simTime=4.0 --embbRateMbps=9 --urllcIntervalMs=0.16 --tag=urllcSweep --seed=$seed --outFile=$f"
  f=$OUT/C20_${s}_s${seed}.csv; [ -s "$f" ] || echo "--scheduler=$s --simTime=4.0 --nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=0.32 --tag=denseSweep --seed=$seed --outFile=$f"
  f=$OUT/H20_${s}_s${seed}.csv; [ -s "$f" ] || echo "--scheduler=$s --simTime=4.0 --cellRadius=250 --shadowing=true --embbRateMbps=4 --urllcIntervalMs=0.16 --tag=hardChannel --seed=$seed --outFile=$f"
done; done
} | xargs -P ${JOBS:-5} -I{} sh -c "LC_ALL=C $BIN {} > /dev/null 2>&1 && echo done || echo FAIL: {}" | sort | uniq -c
