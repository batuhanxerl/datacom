#!/bin/bash
# Scenario B beyond 25.6 Mbit/s: URLLC interval 0.1 / 0.08 ms (32 / 40 Mbit/s in the cell), CBR,
# 4 schedulers, seeds 1-5. Usage (from the ns-3-dev folder): bash scratch/embb-urllc-kpi/run_highload.sh
OUT=${OUT:-results_highload/runs}
mkdir -p "$OUT"
BIN=${BIN:-$(ls build/scratch/embb-urllc-kpi/*embb-urllc-kpi* | head -1)}
{
for seed in 1 2 3 4 5; do
  for s in RR PF Qos Adaptive; do
    X="--scheduler=$s --simTime=4.0"
    [ $s = Adaptive ] && X="$X --adaptHigh=1000 --adaptWait=3"
    for u in 0.1 0.08; do
      f=$OUT/B_${s}_U${u}_s${seed}.csv
      [ -s "$f" ] || echo "$X --embbRateMbps=9 --urllcIntervalMs=$u --seed=$seed --tag=urllcSweep --outFile=$f"
    done
  done
done
} | xargs -P ${JOBS:-6} -I{} sh -c "LC_ALL=C $BIN {} > /dev/null 2>&1 && echo done: {} || echo FAIL: {}"
