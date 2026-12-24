#!/bin/bash
# Phase 2 of the option-3 trial: training grid, then test grid and references.
set -e
D=scratch/embb-urllc-kpi/ml
mkdir -p results_ml/train
for f in results_ml/pilot/*.csv; do [ -e "results_ml/train/$(basename $f)" ] || cp "$f" results_ml/train/; done
G="HS=750 1000 2000 4000"
HS="750 1000 2000 4000" WS="1 3 6 10" SEEDS="1 2 3" OUT=results_ml/train \
  CTX="B12.8 B16 B25.6 B32 B40 C3.2 C12.8 C16 C25.6 H12.8 H16 H25.6" bash $D/run_ml_grid.sh
HS="750 1000 2000 4000" WS="1 3 6 10" SEEDS="6 7 8" OUT=results_ml/test CTX="B20 C20 H20" bash $D/run_ml_grid.sh
bash $D/run_ml_test_ref.sh
echo PHASE2_DONE
