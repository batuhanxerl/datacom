#!/bin/bash
# v4: Adaptive scheduler with the waiting trigger (fixed: counter restarts when the UE was idle).
# RR / PF / QoS code paths did not change, so their v2 files are copied, not re-run
# (acceptance test: Adaptive with both triggers off is byte-identical to PF).
#
#   runs/ : A, B, C sweeps exactly as in run_sweep_v2.sh, Adaptive only, W = W_MAIN (85 runs)
#   wait/ : waiting-trigger sweep W in W_LIST (W = 0 is the v2 Adaptive)
#           at three points: B stress (0.125 ms), C stress (0.25 ms), C mid load (2 ms)  (15 runs per W)
#
# Usage (from the ns-3-dev folder):
#   PHASE=wait bash scratch/embb-urllc-kpi/run_sweep_v4.sh            # W sweep first
#   PHASE=main W_MAIN=<chosen W> bash scratch/embb-urllc-kpi/run_sweep_v4.sh

V2=results_v2/runs
W_MAIN=${W_MAIN:-4}
W_LIST=${W_LIST:-"1 2 3 4 8"}
PHASE=${PHASE:-all}   # wait = only the W sweep, main = only the A/B/C sweep
OUT=${OUT:-results_v4/runs}
WOUT=${WOUT:-results_v4/wait}
SIMTIME=4.0
SEEDS="1 2 3 4 5"
JOBS=6

mkdir -p "$OUT" "$WOUT"
for s in RR PF Qos; do cp -n $V2/[ABC]_${s}_*.csv "$OUT"/; done
BIN=$(ls build/scratch/embb-urllc-kpi/*embb-urllc-kpi* | head -1)

{
X="--scheduler=Adaptive --simTime=$SIMTIME --adaptHigh=1000 --adaptWait=$W_MAIN --adaptStatsFile=$OUT/stats.csv"
if [ "$PHASE" != wait ]; then
for seed in $SEEDS; do
  for l in 4 7 10 13 16; do
    f=$OUT/A_Adaptive_L${l}_s${seed}.csv
    [ -s "$f" ] || echo "$X --embbRateMbps=$l --seed=$seed --tag=loadSweep --outFile=$f"
  done
  for u in 2 1 0.5 0.25 0.2 0.125; do
    f=$OUT/B_Adaptive_U${u}_s${seed}.csv
    [ -s "$f" ] || echo "$X --embbRateMbps=9 --urllcIntervalMs=$u --seed=$seed --tag=urllcSweep --outFile=$f"
  done
  for u in 4 2 1 0.5 0.4 0.25; do
    f=$OUT/C_Adaptive_U${u}_s${seed}.csv
    [ -s "$f" ] || echo "$X --nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=$u --seed=$seed --tag=denseSweep --outFile=$f"
  done
done
fi
if [ "$PHASE" != main ]; then
for w in $W_LIST; do
  Y="--scheduler=Adaptive --simTime=$SIMTIME --adaptHigh=1000 --adaptWait=$w --schedLabel=AdaptiveW$w --adaptStatsFile=$WOUT/stats.csv"
  for seed in $SEEDS; do
    f=$WOUT/B_W${w}_U0.125_s${seed}.csv
    [ -s "$f" ] || echo "$Y --embbRateMbps=9 --urllcIntervalMs=0.125 --seed=$seed --tag=urllcSweep --outFile=$f"
    f=$WOUT/C_W${w}_U0.25_s${seed}.csv
    [ -s "$f" ] || echo "$Y --nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=0.25 --seed=$seed --tag=denseSweep --outFile=$f"
    f=$WOUT/C_W${w}_U2_s${seed}.csv
    [ -s "$f" ] || echo "$Y --nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=2 --seed=$seed --tag=denseSweep --outFile=$f"
  done
done
fi
} | xargs -P $JOBS -I{} sh -c "LC_ALL=C $BIN {} > /dev/null && echo done: {}"

echo "v4 sweep ($PHASE) finished: $(ls $OUT/[ABC]_Adaptive_*.csv | wc -l) Adaptive runs, $(ls $WOUT/*_W*.csv | wc -l) wait runs"
