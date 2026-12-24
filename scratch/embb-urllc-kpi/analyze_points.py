"""Summary of per-run CSV folders (same conventions as analyze_v2.py): worst-user p99, mean URLLC loss,
min reliability <=2 ms, eMBB sum; median (min-max) over seeds, and paired eMBB gain of Adaptive vs QoS / PF.

Usage (from the ns-3-dev folder):
  python3 scratch/embb-urllc-kpi/analyze_points.py OUTDIR FOLDER[:GLOB] [FOLDER[:GLOB] ...]
  e.g. analyze_points.py results_highload/out results_v4/runs:B_*_U0.125_* results_highload/runs
"""
import glob, os, sys
import pandas as pd

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
fs = []
for a in sys.argv[2:]:
    folder, _, pat = a.partition(":")
    fs += glob.glob(os.path.join(folder, pat or "*.csv"))
fs = [f for f in fs if os.path.basename(f) != "stats.csv"]
d = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
d["urllcLoad"] = (d.nUrllc * 100 * 8 / (d.urllcIntervalMs / 1000) / 1e6).round(1)
key = ["tag", "scheduler", "urllcLoad", "seed"]
e = d[d.type == "eMBB"].groupby(key).agg(embb=("thrMbps", "sum"))
u = d[d.type == "URLLC"].groupby(key).agg(p99=("p99DelayMs", "max"), loss=("lossPct", "mean"),
                                          maxloss=("lossPct", "max"), rel=("reliabilityPct", "min"))
r = e.join(u).reset_index()
r.to_csv(os.path.join(OUT, "perrun.csv"), index=False)
ORDER = [s for s in ["RR", "PF", "Qos", "Adaptive"] if s in set(r.scheduler)]
g = r.groupby(["tag", "urllcLoad", "scheduler"])
pd.set_option("display.width", 220)
for m in ["p99", "loss", "maxloss", "rel", "embb"]:
    t = (g[m].median().round(1).astype(str) + " (" + g[m].min().round(1).astype(str) + "-"
         + g[m].max().round(1).astype(str) + ")").unstack("scheduler")[ORDER]
    t.to_csv(os.path.join(OUT, f"{m}.csv"))
    print(f"\n=== {m}: median (min-max) ===\n{t.to_string()}")
w = r.pivot_table(index=["tag", "urllcLoad", "seed"], columns="scheduler", values="embb")
for ref in ["Qos", "PF"]:
    if "Adaptive" in w and ref in w:
        gg = (100 * (w["Adaptive"] / w[ref] - 1)).groupby(["tag", "urllcLoad"])
        t = pd.DataFrame({"med": gg.median(), "min": gg.min(), "max": gg.max(), "n": gg.count()}).round(1)
        t.to_csv(os.path.join(OUT, f"gain_vs_{ref}.csv"))
        print(f"\n=== Adaptive eMBB gain vs {ref} [%], paired ===\n{t.to_string()}")
