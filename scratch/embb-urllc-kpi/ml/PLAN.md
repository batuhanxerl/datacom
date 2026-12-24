# Option 3 trial: offline selection of (H, W) from the context

Fixed before any grid run (2026-12-19). The paper
stays unchanged unless this trial succeeds.

## Objective (label of a context)
For a context c (scenario, URLLC load, channel), the best (H, W) is the grid point that
maximises the median eMBB sum over seeds, subject to
- median mean URLLC loss <= 0.1 %, and
- median worst-user p99 <= median worst-user p99 of QoS in the same context and seeds.
If no grid point is feasible, the label is the point with the lowest median p99.
L = H/2 throughout (as in the paper).

## Pilot (kill test)
Grid H in {750, 1000, 2000}, W in {1, 3, 6}; contexts B12.8, B25.6, B40, C3.2, C25.6, H25.6;
seeds 1-2 (108 runs, `results_ml/pilot`).
Continue only if, in at least two contexts, the best feasible grid point beats the fixed
(1000, 3) on eMBB by more than 5 % in both seeds (paired), or (1000, 3) is infeasible
there while another point is feasible. Otherwise stop: "fixed thresholds are robust in this range".

## If the pilot passes
Training: seeds 1-5, larger grid, 8-10 contexts. Test: unseen loads (20 Mbit/s in B, C, hard
channel), seeds 6-10, Poisson. Compare: fixed (1000, 3), nearest-neighbour lookup, model,
per-context oracle. Success = model beats fixed (1000, 3) on unseen contexts and seeds,
paired, beyond seed noise, and is not worse than the lookup.
Features (offered URLLC load, user counts, cell radius) are known to the experimenter, not
measured by the gNB: this is offline parameter selection, not a learning scheduler.

## Pilot result (2026-12-19)
Passed: B40 (+28 %, both seeds > +14 %), C25.6 (+15 %, both > +9 %) with (2000, 6); B12.8 fixed
(1000, 3) infeasible (p99 3.7 > QoS 3.2) while (750, 1) feasible. Best point often at the grid edge.

## Phase 2 (fixed before the runs)
Grid H in {750, 1000, 2000, 4000}, W in {1, 3, 6, 10} (16 points), L = H/2.
Training: contexts B12.8 B16 B25.6 B32 B40 C3.2 C12.8 C16 C25.6 H12.8 H16 H25.6, seeds 1-3
(`results_ml/train`; pilot runs with seeds 1-2 are reused, they are byte-identical by construction).
Test: unseen loads B20 C20 H20 (interval 0.16 / 0.32 / 0.16 ms), unseen seeds 6-8, full grid (for the
oracle) plus QoS and PF (`results_ml/test`, `results_ml/test_ref`).
Model: decision tree / nearest neighbour on (number of users, URLLC load per user, cell radius),
trained on the 12 labels. Compared on the test contexts, paired per seed: fixed (1000, 3), nearest-
neighbour lookup, model, oracle. Same objective as above (QoS p99 of the same context and seeds).

## Phase 2 result (2026-12-19, 738 runs)

Unseen contexts B20/C20/H20, seeds 6-8, paired eMBB gain vs fixed (1000,3), median (min-max):
- B20: model (1000,10) +0.7 % (+0.3..+4.2); oracle (2000,1) -3.1 %; nothing feasible (QoS p99 2.52 below all).
- C20: model = fixed (0 %); oracle (750,3) +1.5 % (-7.2..+1.7).
- H20: model (1000,10) +0.7 % (+0.5..+2.2) and feasible (loss 0.08 %) where fixed is not (0.12 %); = oracle.
Verdict against the pre-registered criterion: NOT met. Gains < 1 %, oracle headroom at 20 Mbit/s is only ~1-2 %,
so fixed (1000,3) is already near-optimal at moderate load. Headroom exists only in overload (training):
B32 +13 %, B40 +30 %, H25.6 +39 % (oracle vs fixed); LOCO model captured B32 +19 %, B40 +57 %, missed H25.6.
Limitation of the design: test contexts sat at mid load where little can be gained. main.tex unchanged.
Results: `results/ml/`.
