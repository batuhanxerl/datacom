#!/bin/bash
# Harder radio channel: users up to 250 m from the gNB, 3GPP shadowing on (Scenario B layout, 6 eMBB + 4 URLLC).
# The cell carries roughly half as much as with 100 m / no shadowing, so the eMBB load is lowered to
# 4 Mbit/s per UE (24 in the cell); URLLC 6.4 / 12.8 / 16 / 25.6 Mbit/s; 4 schedulers, seeds 1-5.
# Needs the 5G-LENA QoS zero-weight patch (patches/nr-v5.1-qos-zero-weight.patch), otherwise QoS stops with an assertion.
# Usage (from the ns-3-dev folder): bash scratch/embb-urllc-kpi/run_hardchannel.sh
OUT=${OUT:-results_hard/runs}
mkdir -p "$OUT"
BIN=${BIN:-$(ls build/scratch/embb-urllc-kpi/*embb-urllc-kpi* | head -1)}
{
for seed in 1 2 3 4 5; do
  for s in RR PF Qos Adaptive; do
    X="--scheduler=$s --simTime=4.0 --cellRadius=250 --shadowing=true"
    [ $s = Adaptive ] && X="$X --adaptHigh=1000 --adaptWait=3"
    for u in 0.5 0.25 0.2 0.125; do
      f=$OUT/H_${s}_U${u}_s${seed}.csv
      [ -s "$f" ] || echo "$X --embbRateMbps=4 --urllcIntervalMs=$u --seed=$seed --tag=hardChannel --outFile=$f"
    done
  done
done
} | xargs -P ${JOBS:-6} -I{} sh -c "LC_ALL=C $BIN {} > /dev/null 2>&1 && echo done: {} || echo FAIL: {}"
