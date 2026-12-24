# Traffic-Adaptive QoS Scheduling for eMBB and URLLC in 5G NR

Group project for EHB415E Data Communications, Istanbul Technical University.

**Team:** Batuhan Özderli, Onuralp Turgut, Yusuf Baha Güler, Yusuf Buğra Çiftçi

One 5G base station serves two kinds of users on the same spectrum: **eMBB** (high throughput, tolerates delay) and **URLLC** (small packets that must arrive quickly). Proportional Fair (PF) scheduling lets URLLC queues build up; a QoS-aware scheduler protects URLLC but costs a lot of eMBB throughput. We wrote a scheduler that runs PF by default and puts a URLLC user first only when that user falls behind, and compared it with Round Robin (RR), PF and QoS in ns-3 with 5G-LENA.

- Paper: [paper/main.pdf](paper/main.pdf)
- Install everything from scratch: [docs/SETUP.md](docs/SETUP.md)
- Continue the work: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) (code structure, pitfalls, what we tried, open questions)

## The rule

Once per slot (0.25 ms), for each user with URLLC data waiting, a user is *urgent* if any of these holds:

| Trigger | Condition | Purpose |
|---|---|---|
| Size | queue ≥ H = 1000 B | catches heavy URLLC flows |
| Waiting | queue has not shrunk for W = 3 slots (0.75 ms) | catches light flows that never reach 1000 B |
| Hysteresis | was urgent and queue ≥ L = 500 B | avoids switching on and off |

Urgent users are served first, everyone else in plain PF order. With both triggers off (very large H, W = 0) the output is byte-identical to PF.

The scheduler is a class derived from 5G-LENA's OFDMA PF scheduler: [nr-mac-scheduler-ofdma-adaptive.cc](scratch/embb-urllc-kpi/nr-mac-scheduler-ofdma-adaptive.cc). Resource allocation, link adaptation and HARQ come from 5G-LENA.

## Main results

URLLC load 25.6 Mbit/s with 54 Mbit/s of eMBB offered, which overloads the cell. Median of 5 seeds.

| Cell | Scheduler | eMBB (Mbit/s) | Worst-user URLLC p99 (ms) | URLLC loss (%) | Delivered ≤ 2 ms, worst user (%) |
|---|---|---|---|---|---|
| B: 6 eMBB + 4 URLLC | **Adaptive** | 45.0 | 3.2 | 0 | 86.7 |
| | QoS | 29.2 | 3.6 | 0 | 50.9 |
| | PF | 41.9 | 24.2 | 19.8 | 3.7 |
| | RR | 48.1 | 18.3 | 4.6 | 63.9 |
| C: 12 eMBB + 8 URLLC | **Adaptive** | 32.9 | 4.3 | 0 | 48.0 |
| | QoS | 22.7 | 5.3 | 0 | 24.0 |
| | PF | 32.0 | 31.8 | 33.1 | 0.9 |
| | RR | 43.1 | 20.3 | 11.6 | 19.9 |

Compared seed by seed, Adaptive carries a median of 46 % (B) and 44 % (C) more eMBB than QoS at this load, and about as much as PF. At 1.6–6.4 Mbit/s of URLLC there is practically no eMBB difference.

![Worst-user URLLC p99 delay in scenario B](results/v4/B_p99.png)

### Limitations

- At intermediate loads QoS delivers more URLLC packets within 2 ms than Adaptive does.
- No scheduler meets the 1 ms URLLC target; the worst-user p99 is at least about 2.3 ms.
- Under heavier overload the rule turns into strict priority. At 40 Mbit/s of URLLC, Adaptive carries 5 % less eMBB than QoS, and with a poor channel eMBB can be starved.
- Part of the gain depends on how 5G-LENA handles HARQ: a slot with a retransmission usually carries no new data.
- H and W were tuned on seeds 1–5, the same seeds as the main results. Seeds 6–10 were kept for a separate check and gave the same picture.
- All results come from one machine and have not been re-run independently.

## Repository layout

| Path | Contents |
|---|---|
| `scratch/embb-urllc-kpi/` | scenario, adaptive scheduler, run and analysis scripts (same path as in the ns-3 tree) |
| `scratch/embb-urllc-kpi/ml/` | side experiment: choosing (H, W) from the traffic context |
| `docs/` | setup guide and development notes |
| `patches/` | small fix for the 5G-LENA QoS scheduler |
| `results/` | summary tables, per-run KPIs and figures |
| `paper/` | paper source and PDF |
| `archive/baseline_v1/` | first RR / PF / QoS baseline, used in the progress report |

### Result folders

| Folder | Experiment | Run script | Analysis |
|---|---|---|---|
| `results/v4` | **main results**: scenarios A, B, C and the H and W sweeps | `run_sweep_v2.sh`, `run_threshold_sweep.sh`, `run_sweep_v4.sh` | `analyze_v2.py` |
| `results/heldout` | seeds 6–10, never used for tuning | `run_heldout.sh` | `analyze_v2.py` |
| `results/poisson` | random (Poisson) URLLC arrivals | `run_poisson.sh` | `analyze_poisson.py` |
| `results/highload` | URLLC at 32 and 40 Mbit/s | `run_highload.sh` | `analyze_points.py` |
| `results/hard` | 250 m cell with shadowing | `run_hardchannel.sh` | `analyze_points.py` |
| `results/trace` | transport-block traces | `run_trace.sh` | `analyze_trace.py` |
| `results/fairness` | eMBB fairness | – | `analyze_fairness.py` |
| `results/ml` | (H, W) grid; gain ≤ 1.5 % at moderate load, so the fixed values stay | `ml/run_phase2.sh` | `ml/analyze_ml_grid.py`, `ml/fit_eval.py` |

Scenarios: **A** raises the eMBB load with URLLC fixed, **B** raises the URLLC load with eMBB fixed, **C** has the same cell loads as B with twice as many users. Raw per-run output and the transport-block traces are not included because of their size.

## Running it

Needs **ns-3.48** with **5G-LENA (`nr`) v5.1** in `contrib/nr`, plus Python 3 with `pandas` and `matplotlib`. We used Ubuntu 24.04 under WSL2. Starting from nothing? Follow [docs/SETUP.md](docs/SETUP.md). With both already installed:

```bash
# from the ns-3 root; REPO is the path of this repository
cp -r $REPO/scratch/embb-urllc-kpi scratch/
git -C contrib/nr apply $REPO/patches/nr-v5.1-qos-zero-weight.patch
./ns3 configure && ./ns3 build embb-urllc-kpi

# one run, prints one line per user
./ns3 run "embb-urllc-kpi --scheduler=Adaptive --adaptHigh=1000 --adaptWait=3 --simTime=4.0 --urllcIntervalMs=0.125 --embbRateMbps=9 --seed=1"
```

Schedulers are `RR`, `PF`, `Qos` and `Adaptive`; `--PrintHelp` lists all options.

Main results, run in this order (the later scripts reuse runs from the first one):

```bash
bash scratch/embb-urllc-kpi/run_sweep_v2.sh
bash scratch/embb-urllc-kpi/run_threshold_sweep.sh
PHASE=wait bash scratch/embb-urllc-kpi/run_sweep_v4.sh
PHASE=main W_MAIN=3 bash scratch/embb-urllc-kpi/run_sweep_v4.sh
python3 scratch/embb-urllc-kpi/analyze_v2.py results_v4/runs results_v4/out results_v2/thr results_v4/wait results_v2/runs
```

The patch only matters when a user's QoS weight is zero (for example at the cell edge), where 5G-LENA stops with an assertion. Runs that did not hit it are unchanged.

## Conventions

- eMBB is the sum over eMBB users. URLLC p99 is the worst user's, loss is the mean over users, and the 2 ms share is the worst user's.
- Values are the median over seeds, with min–max in the tables and figures.
- Every scheduler uses the same seeds, so gains are computed within each seed and the median of those gains is reported.
- Delay percentiles cover delivered packets only.
- The RLC reordering timer is 5 ms. The 5G-LENA default of 100 ms creates artificial 90–200 ms delay tails, which is why `archive/baseline_v1` is superseded.

## License

GPL-2.0, see [LICENSE](LICENSE). The scheduler derives from 5G-LENA, which is distributed under the same license.
