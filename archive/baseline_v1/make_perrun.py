"""Build per-run summaries (one row per scheduler x load x seed) from all-runs.csv.
Cell-level aggregation used in all talk/guide numbers:
  eMBB : sum of throughput over 6 UEs, mean loss/delay over UEs
  URLLC: worst-user p99 (max over 4 UEs), mean loss, min reliability, summed throughput
Usage: python3 make_perrun.py [all-runs.csv] -> A_perrun.csv, B_perrun.csv
"""
import sys, pandas as pd
d = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "all-runs.csv")
d["urllcLoad"] = (d.nUrllc * 100 * 8 / (d.urllcIntervalMs / 1000) / 1e6).round(1)  # 100-byte packets
d["embbLoad"] = d.embbRateMbps * d.nEmbb
key = ["tag", "scheduler", "embbLoad", "urllcLoad", "seed"]
e = d[d.type == "eMBB"].groupby(key).agg(embbThr=("thrMbps", "sum"), embbLoss=("lossPct", "mean"), embbDelay=("meanDelayMs", "mean"))
u = d[d.type == "URLLC"].groupby(key).agg(p99=("p99DelayMs", "max"), uloss=("lossPct", "mean"), uthr=("thrMbps", "sum"),
                                         rel=("reliabilityPct", "min"), udelay=("meanDelayMs", "mean"))
r = e.join(u).reset_index()
r["total"] = r.embbThr + r.uthr
A = r[r.tag == "loadSweep"][["scheduler", "embbLoad", "seed", "embbThr", "embbLoss", "embbDelay", "p99", "uloss", "rel", "udelay"]]
B = r[r.tag == "urllcSweep"][["scheduler", "urllcLoad", "seed", "embbThr", "embbLoss", "p99", "uloss", "uthr", "rel", "total"]]
A.round(4).to_csv("A_perrun.csv", index=False); B.round(4).to_csv("B_perrun.csv", index=False)
print("wrote A_perrun.csv", len(A), "rows; B_perrun.csv", len(B), "rows")
