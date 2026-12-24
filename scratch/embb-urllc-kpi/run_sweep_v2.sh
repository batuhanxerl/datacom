#!/bin/bash
# v2 sweep: RLC reordering timer fixed (5 ms, see embb-urllc-kpi.cc), longer runs, all four
# schedulers, plus a denser cell. Writes only into $OUT, never into results/ (the v1 baseline).
#
#   A) loadSweep  : 6 eMBB + 4 URLLC, eMBB 4..16 Mbit/s per UE, URLLC 1 packet / 1 ms
#   B) urllcSweep : 6 eMBB + 4 URLLC, eMBB 9 Mbit/s per UE (54 in the cell), URLLC 1.6..25.6 Mbit/s in the cell
#   C) denseSweep : 12 eMBB + 8 URLLC, SAME cell-level loads as B (per-UE rates halved),
#                   so only the number of competing users changes
#
# Usage (from the ns-3-dev folder):  bash scratch/embb-urllc-kpi/run_sweep_v2.sh [OUT] [SCHEDULERS]

OUT=${1:-results_v2/runs}
SCHEDULERS=${2:-"RR PF Qos Adaptive"}
ADAPT_HIGH=1000
SIMTIME=4.0          # warm-up 0.5 s + measurement 3.4 s + drain 0.1 s
SEEDS="1 2 3 4 5"
JOBS=6

EMBB_LOADS="4 7 10 13 16"
URLLC_INTERVALS="2 1 0.5 0.25 0.2 0.125"     # B: per-UE interval, 4 URLLC UEs
DENSE_INTERVALS="4 2 1 0.5 0.4 0.25"         # C: per-UE interval, 8 URLLC UEs (same cell load)

mkdir -p "$OUT"
./ns3 build embb-urllc-kpi || exit 1
BIN=$(ls build/scratch/embb-urllc-kpi/*embb-urllc-kpi* | head -1)

{
for s in $SCHEDULERS; do
  X="--scheduler=$s --simTime=$SIMTIME"
  [ "$s" = "Adaptive" ] && X="$X --adaptHigh=$ADAPT_HIGH --adaptStatsFile=$OUT/stats.csv"
  for seed in $SEEDS; do
    for l in $EMBB_LOADS; do
      f=$OUT/A_${s}_L${l}_s${seed}.csv
      [ -s "$f" ] || echo "$X --embbRateMbps=$l --seed=$seed --tag=loadSweep --outFile=$f"
    done
    for u in $URLLC_INTERVALS; do
      f=$OUT/B_${s}_U${u}_s${seed}.csv
      [ -s "$f" ] || echo "$X --embbRateMbps=9 --urllcIntervalMs=$u --seed=$seed --tag=urllcSweep --outFile=$f"
    done
    for u in $DENSE_INTERVALS; do
      f=$OUT/C_${s}_U${u}_s${seed}.csv
      [ -s "$f" ] || echo "$X --nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=$u --seed=$seed --tag=denseSweep --outFile=$f"
    done
  done
done
} | xargs -P $JOBS -I{} sh -c "LC_ALL=C $BIN {} > /dev/null && echo done: {}"

echo "v2 sweep finished: $(ls $OUT/[ABC]_*.csv | wc -l) runs in $OUT"
