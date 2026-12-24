#!/bin/bash
# Held-out check: the v4 Adaptive (H=1000 B, W=3 slots) was tuned on seeds 1-5.
# Here all four schedulers run on NEW seeds 6-10 at the load points where they differ
# (Scenario A is skipped: the adaptive rule never fires there).
#   B: URLLC 12.8 / 16 / 25.6 Mbit/s (interval 0.25 / 0.2 / 0.125 ms)
#   C: URLLC 3.2 / 6.4 / 12.8 / 16 / 25.6 Mbit/s (interval 2 / 1 / 0.5 / 0.4 / 0.25 ms)
# 4 schedulers x 8 points x 5 seeds = 160 runs.
#
# Usage (from the ns-3-dev folder):  bash scratch/embb-urllc-kpi/run_heldout.sh [OUT]

OUT=${1:-results_heldout/runs}
SIMTIME=4.0
SEEDS="6 7 8 9 10"
JOBS=6
mkdir -p "$OUT"
BIN=$(ls build/scratch/embb-urllc-kpi/*embb-urllc-kpi* | head -1)

{
for seed in $SEEDS; do
  for s in Adaptive Qos PF RR; do
    X="--scheduler=$s --simTime=$SIMTIME"
    [ "$s" = "Adaptive" ] && X="$X --adaptHigh=1000 --adaptWait=3 --adaptStatsFile=$OUT/stats.csv"
    for u in 0.25 0.2 0.125; do
      f=$OUT/B_${s}_U${u}_s${seed}.csv
      [ -s "$f" ] || echo "$X --embbRateMbps=9 --urllcIntervalMs=$u --seed=$seed --tag=urllcSweep --outFile=$f"
    done
    for u in 2 1 0.5 0.4 0.25; do
      f=$OUT/C_${s}_U${u}_s${seed}.csv
      [ -s "$f" ] || echo "$X --nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=$u --seed=$seed --tag=denseSweep --outFile=$f"
    done
  done
done
} | xargs -P $JOBS -I{} sh -c "LC_ALL=C $BIN {} > /dev/null && echo done: {}"

echo "held-out sweep finished: $(ls $OUT/[BC]_*.csv | wc -l) runs in $OUT"
