"""How does each scheduler spend the radio resources? Per-TB trace analysis (paper Table V).

Input: results_trace/<S>_<sched>_s<seed>.tb.csv (+ .map) written with --tbTraceFile.
One resource element (RE) here = one resource block in one OFDM symbol (rbs * nSym).
Slots are 0.25 ms (mu=2); a slot has 26 RBs x 12 data symbols = 312 REs.

Per run and then median over seeds per (scenario, scheduler):
  uTbPerSlot   URLLC TBs per slot (all TBs incl. retransmissions, over all measured slots)
  uTbB, uMcs   mean URLLC TB size [B] and MCS, first transmissions (rv == 0)
  uMcsUserMin  lowest per-user mean URLLC MCS
  uReShare     URLLC share of all used REs [%]
  retxSlotPct  share of slots containing at least one HARQ retransmission [%]
  reUsedPct    used REs / available REs [%]
  reRetxSlot, reCleanSlot   mean REs used in slots with / without a retransmission
  newTbRetxSlotMedian       median number of new (rv == 0) TBs in a retransmission slot
  eTbMbps, uTbMbps          TB bytes (all) per second for eMBB / URLLC [Mbit/s]

Usage (from ns-3-dev): python3 scratch/embb-urllc-kpi/analyze_trace.py results_trace
Writes results_trace/trace_perrun.csv and results_trace/trace_summary.csv.
"""
import glob, os, re, sys
import numpy as np
import pandas as pd

D = sys.argv[1] if len(sys.argv) > 1 else "results_trace"
MEAS, SLOT, RE_SLOT = 3.4, 0.00025, 26 * 12
NSLOTS = int(round(MEAS / SLOT))
rows = []
for f in sorted(glob.glob(os.path.join(D, "*.tb.csv"))):
    sc, sched, seed = re.match(r"([BC])_(\w+?)_s(\d+)\.tb\.csv", os.path.basename(f)).groups()
    t = pd.read_csv(f).merge(pd.read_csv(f + ".map")[["rnti", "type"]], on="rnti", how="left")
    assert t.type.notna().all(), f
    t["re"] = t.rbs * t.nSym
    t["slot"] = np.floor((t.t - 1e-7) / SLOT).astype(int)
    u, e = t[t.type == "URLLC"], t[t.type == "eMBB"]
    u0 = u[u.rv == 0]
    g = t.groupby("slot").agg(re=("re", "sum"), retx=("rv", lambda x: (x > 0).any()),
                              newTb=("rv", lambda x: (x == 0).sum()))
    rows.append(dict(
        scenario=sc, scheduler=sched, seed=int(seed),
        uTbPerSlot=len(u) / NSLOTS, uTbB=u0.tbSize.mean(), uMcs=u0.mcs.mean(),
        uMcsUserMin=u0.groupby("rnti").mcs.mean().min(),
        uReShare=100 * u.re.sum() / t.re.sum(),
        retxSlotPct=100 * g.retx.sum() / NSLOTS,
        reUsedPct=100 * t.re.sum() / (NSLOTS * RE_SLOT),
        reRetxSlot=g[g.retx].re.mean(), reCleanSlot=g[~g.retx].re.mean(),
        newTbRetxSlotMedian=g[g.retx].newTb.median(),
        eTbMbps=e.tbSize.sum() * 8 / MEAS / 1e6, uTbMbps=u.tbSize.sum() * 8 / MEAS / 1e6))
R = pd.DataFrame(rows).sort_values(["scenario", "scheduler", "seed"])
R.round(3).to_csv(os.path.join(D, "trace_perrun.csv"), index=False)
S = R.drop(columns="seed").groupby(["scenario", "scheduler"]).median().reset_index()
S.round(3).to_csv(os.path.join(D, "trace_summary.csv"), index=False)
pd.set_option("display.width", 250)
print(S.round(1).to_string(index=False))
print()
print(R.round(1).to_string(index=False))
