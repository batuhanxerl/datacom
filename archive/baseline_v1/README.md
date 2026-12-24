# First baseline (superseded)

165 runs of RR, PF and QoS (scenarios A and B, seeds 1–5) used in the progress report. They used 5G-LENA's default 100 ms RLC reordering timer, which creates artificial delay tails, so quote `results/v4` instead.

The scripts are kept as a record. The current scenario code defaults to a 5 ms timer, so rerunning `run_sweep.sh` as it is does not reproduce these numbers; the original runs correspond to `--rlcReorderingMs=100`.
