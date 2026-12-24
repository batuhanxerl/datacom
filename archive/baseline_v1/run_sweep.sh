#!/bin/bash
# Runs the eMBB/URLLC scenario for every scheduler under two traffic scenarios:
#   A) loadSweep  : eMBB load per UE increases, URLLC traffic fixed (1 packet / 1 ms)
#   B) urllcSweep : eMBB load fixed (9 Mbit/s per UE = 54 Mbit/s, ~76% of capacity), URLLC packets get more frequent
# Usage (from the ns-3-dev folder):
#   bash scratch/embb-urllc-kpi/run_sweep.sh
# Each run writes its own CSV into results/runs/ ; analyze.py merges them.

SCHEDULERS="RR PF Qos"
EMBB_LOADS="4 7 10 13 16"      # Mbit/s per eMBB UE (6 UEs -> 24 ... 96 Mbit/s total, measured capacity ~71 with PF/QoS)
URLLC_INTERVALS="2 1 0.5 0.25 0.2 0.125" # ms between URLLC packets per UE -> 1.6 ... 25.6 Mbit/s in the cell
SEEDS="1 2 3 4 5"              # independent runs (different UE positions / fading)
JOBS=8                         # simulations in parallel (set to your CPU core count)

mkdir -p results/runs
rm -f results/runs/*.csv

# Build once, then call the binary directly (much faster than ./ns3 run each time)
./ns3 build embb-urllc-kpi || exit 1
BIN=$(ls build/scratch/embb-urllc-kpi/*embb-urllc-kpi* | head -1)

{
for s in $SCHEDULERS; do
  for seed in $SEEDS; do
    for l in $EMBB_LOADS; do
      echo "--scheduler=$s --embbRateMbps=$l --seed=$seed --tag=loadSweep --outFile=results/runs/A_${s}_L${l}_s${seed}.csv"
    done
    for u in $URLLC_INTERVALS; do
      echo "--scheduler=$s --embbRateMbps=9 --urllcIntervalMs=$u --seed=$seed --tag=urllcSweep --outFile=results/runs/B_${s}_U${u}_s${seed}.csv"
    done
  done
done
} | xargs -P $JOBS -I{} sh -c "$BIN {} > /dev/null && echo done: {}"

echo "All runs finished. Now run: python3 scratch/embb-urllc-kpi/analyze.py"
