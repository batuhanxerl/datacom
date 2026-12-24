#!/bin/bash
# Option-3 trial (offline (H, W) selection). Runs the adaptive scheduler on a grid of (H, W)
# in several contexts. Writes only to results_ml/; does not touch the scheduler, the scenario
# code or any earlier results. L = H/2 (default --adaptLow=-1), as in the paper (H=1000 -> L=500).
# Usage (from ns-3-dev): HS="750 1000 2000" WS="1 3 6" SEEDS="1 2" CTX="B12.8 ..." OUT=results_ml/pilot \
#        bash scratch/embb-urllc-kpi/ml/run_ml_grid.sh
OUT=${OUT:-results_ml/pilot}
mkdir -p "$OUT"
BIN=${BIN:-$(ls build/scratch/embb-urllc-kpi/*embb-urllc-kpi* | head -1)}
HS=${HS:-"750 1000 2000"}; WS=${WS:-"1 3 6"}; SEEDS=${SEEDS:-"1 2"}
CTX=${CTX:-"B12.8 B25.6 B40 C3.2 C25.6 H25.6"}
ctxargs() {  # context name -> scenario arguments (same as the paper's scripts)
  case $1 in
    B12.8) echo "--embbRateMbps=9 --urllcIntervalMs=0.25 --tag=urllcSweep";;
    B16)   echo "--embbRateMbps=9 --urllcIntervalMs=0.2 --tag=urllcSweep";;
    B20)   echo "--embbRateMbps=9 --urllcIntervalMs=0.16 --tag=urllcSweep";;
    B25.6) echo "--embbRateMbps=9 --urllcIntervalMs=0.125 --tag=urllcSweep";;
    B32)   echo "--embbRateMbps=9 --urllcIntervalMs=0.1 --tag=urllcSweep";;
    B40)   echo "--embbRateMbps=9 --urllcIntervalMs=0.08 --tag=urllcSweep";;
    C3.2)  echo "--nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=2 --tag=denseSweep";;
    C12.8) echo "--nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=0.5 --tag=denseSweep";;
    C16)   echo "--nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=0.4 --tag=denseSweep";;
    C20)   echo "--nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=0.32 --tag=denseSweep";;
    C25.6) echo "--nEmbb=12 --nUrllc=8 --embbRateMbps=4.5 --urllcIntervalMs=0.25 --tag=denseSweep";;
    H12.8) echo "--cellRadius=250 --shadowing=true --embbRateMbps=4 --urllcIntervalMs=0.25 --tag=hardChannel";;
    H16)   echo "--cellRadius=250 --shadowing=true --embbRateMbps=4 --urllcIntervalMs=0.2 --tag=hardChannel";;
    H20)   echo "--cellRadius=250 --shadowing=true --embbRateMbps=4 --urllcIntervalMs=0.16 --tag=hardChannel";;
    H25.6) echo "--cellRadius=250 --shadowing=true --embbRateMbps=4 --urllcIntervalMs=0.125 --tag=hardChannel";;
    *) echo "UNKNOWN"; return 1;;
  esac
}
{
for seed in $SEEDS; do for c in $CTX; do A=$(ctxargs $c) || exit 1
  for h in $HS; do for w in $WS; do
    f=$OUT/${c}_H${h}_W${w}_s${seed}.csv
    [ -s "$f" ] || echo "--scheduler=Adaptive --simTime=4.0 --adaptHigh=$h --adaptWait=$w $A --seed=$seed --outFile=$f"
  done; done
done; done
} | xargs -P ${JOBS:-5} -I{} sh -c "LC_ALL=C $BIN {} > /dev/null 2>&1 && echo done || echo FAIL: {}" | sort | uniq -c
