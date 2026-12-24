#!/bin/bash
# Installation check: scenario B, URLLC 25.6 Mbit/s, seed 1, one run per scheduler, compared with
# reference_B25.6_s1.csv (rows of results/v4/all-runs.csv). Also checks that the adaptive scheduler
# with both triggers off gives the same output as PF.
# Usage (from the ns-3-dev folder): bash scratch/embb-urllc-kpi/check_install.sh
D=scratch/embb-urllc-kpi
BIN=${BIN:-$(ls build/$D/*embb-urllc-kpi* | head -1)}
[ -x "$BIN" ] || { echo "Not built: run ./ns3 build embb-urllc-kpi from the ns-3 folder"; exit 1; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
X="--simTime=4.0 --embbRateMbps=9 --urllcIntervalMs=0.125 --seed=1 --tag=urllcSweep"
{
for s in RR PF Qos; do echo "--scheduler=$s $X --outFile=$T/$s.csv"; done
echo "--scheduler=Adaptive --adaptHigh=1000 --adaptWait=3 $X --outFile=$T/Adaptive.csv"
echo "--scheduler=Adaptive --adaptHigh=4000000000 --adaptWait=0 --schedLabel=PF $X --outFile=$T/off.csv"
} | xargs -P ${JOBS:-4} -I{} sh -c "LC_ALL=C $BIN {} > /dev/null || echo 'RUN FAILED: {}'"
bad=0
if cmp -s "$T/off.csv" "$T/PF.csv"; then echo "OK    triggers off = PF"; else echo "FAIL  triggers off differs from PF"; bad=1; fi
for s in RR PF Qos Adaptive; do
  if diff -q <(grep ",$s," $D/reference_B25.6_s1.csv) <(tail -n +2 "$T/$s.csv") > /dev/null
  then echo "OK    $s matches the reference"; else echo "DIFF  $s differs from the reference"; bad=1; fi
done
[ $bad = 0 ] && echo "All checks passed." || echo "See above. Different numbers can come from another compiler or library version."
exit $bad
