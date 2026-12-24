#!/bin/bash
# Threshold sweep of the Adaptive scheduler at the stress points of scenarios B and C.
# PF and QoS reference runs are copied from the main v2 sweep (same seeds, same settings).
# Usage (from the ns-3-dev folder, after run_sweep_v2.sh):
#   bash scratch/embb-urllc-kpi/run_threshold_sweep.sh [OUT] [MAIN_RUNS]

OUT=${1:-results_v2/thr}
MAIN=${2:-results_v2/runs}
THRESHOLDS="250 500 750 1000 1500 2000 3000 4000"
SEEDS="1 2 3 4 5"
JOBS=6
mkdir -p "$OUT"

./ns3 build embb-urllc-kpi || exit 1
BIN=$(ls build/scratch/embb-urllc-kpi/*embb-urllc-kpi* | head -1)

for s in PF Qos; do
  for seed in $SEEDS; do
    cp "$MAIN/B_${s}_U0.125_s${seed}.csv" "$OUT/" 2>/dev/null
    cp "$MAIN/C_${s}_U0.25_s${seed}.csv" "$OUT/" 2>/dev/null
  done
done

{
for h in $THRESHOLDS; do
  X="--scheduler=Adaptive --simTime=4.0 --adaptHigh=$h --schedLabel=AdaptiveH$h --adaptStatsFile=$OUT/stats.csv"
  for seed in $SEEDS; do
    f=$OUT/B_H${h}_s${seed}.csv
    [ -s "$f" ] || echo "$X --embbRateMbps=9 --urllcIntervalMs=0.125 --seed=$seed --tag=urllcSweep --outFile=$f"
    f=$OUT/C_H${h}_s${seed}.csv
    [ -s "$f" ] || echo "$X --nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=0.25 --seed=$seed --tag=denseSweep --outFile=$f"
  done
done
} | xargs -P $JOBS -I{} sh -c "LC_ALL=C $BIN {} > /dev/null && echo done: {}"

echo "threshold sweep finished: $(ls $OUT/*_H*.csv | wc -l) runs"
