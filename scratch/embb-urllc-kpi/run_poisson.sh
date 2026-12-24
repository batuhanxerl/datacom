#!/bin/bash
# Poisson URLLC arrivals (--urllcPoisson=true), same mean rate as the CBR runs.
# B: 12.8 / 16 / 25.6 Mbit/s, C: 3.2 ... 25.6 Mbit/s, seeds 1-5, RR / PF / Qos / Adaptive (H=1000, W=3).
# Same seeds -> same UE positions, fading and errors as results_v4 (explicit stream for the arrivals).
# Usage (from the ns-3-dev folder): bash scratch/embb-urllc-kpi/run_poisson.sh
OUT=${OUT:-results_poisson/runs}
SIMTIME=4.0
SEEDS="1 2 3 4 5"
JOBS=${JOBS:-6}
mkdir -p "$OUT"
BIN=$(ls build/scratch/embb-urllc-kpi/*embb-urllc-kpi* | head -1)
{
for seed in $SEEDS; do
  for s in RR PF Qos Adaptive; do
    X="--scheduler=$s --simTime=$SIMTIME --urllcPoisson=true"
    [ $s = Adaptive ] && X="$X --adaptHigh=1000 --adaptWait=3"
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
