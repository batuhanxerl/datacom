#!/bin/bash
# Transport-block traces at the 25.6 Mbit/s URLLC points of scenarios B and C.
# PF, Qos and Adaptive (H=1000, W=3), seeds 1-3 = 18 runs, about 60 MB of output.
# Usage (from the ns-3-dev folder): bash scratch/embb-urllc-kpi/run_trace.sh
# Then: python3 scratch/embb-urllc-kpi/analyze_trace.py results_trace
OUT=${OUT:-results_trace}
SEEDS=${SEEDS:-"1 2 3"}
mkdir -p "$OUT"
BIN=${BIN:-$(ls build/scratch/embb-urllc-kpi/*embb-urllc-kpi* | head -1)}
{
for seed in $SEEDS; do
  for s in PF Qos Adaptive; do
    X="--scheduler=$s --simTime=4.0 --seed=$seed"
    [ $s = Adaptive ] && X="$X --adaptHigh=1000 --adaptWait=3"
    f=$OUT/B_${s}_s${seed}
    [ -s "$f.csv" ] || echo "$X --embbRateMbps=9 --urllcIntervalMs=0.125 --tag=urllcSweep --outFile=$f.csv --tbTraceFile=$f.tb.csv"
    f=$OUT/C_${s}_s${seed}
    [ -s "$f.csv" ] || echo "$X --nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=0.25 --tag=denseSweep --outFile=$f.csv --tbTraceFile=$f.tb.csv"
  done
done
} | xargs -P ${JOBS:-6} -I{} sh -c "LC_ALL=C $BIN {} > /dev/null 2>&1 && echo done: {} || echo FAIL: {}"
