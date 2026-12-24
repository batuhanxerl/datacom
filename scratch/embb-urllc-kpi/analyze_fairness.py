"""eMBB fairness per run: Jain index over eMBB users and the throughput of the worst eMBB user,
median (min-max) over seeds, for the given folders.

Usage (from the ns-3-dev folder):
  python3 scratch/embb-urllc-kpi/analyze_fairness.py OUTDIR FOLDER[:GLOB] ...
"""
import glob, os, sys
import pandas as pd

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
fs = []
for a in sys.argv[2:]:
    folder, _, pat = a.partition(":")
    fs += [f for f in glob.glob(os.path.join(folder, pat or "*.csv")) if os.path.basename(f) != "stats.csv"]
d = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
d["urllcLoad"] = (d.nUrllc * 100 * 8 / (d.urllcIntervalMs / 1000) / 1e6).round(1)
e = d[d.type == "eMBB"]
key = ["tag", "scheduler", "urllcLoad", "seed"]
r = e.groupby(key).thrMbps.agg(jain=lambda x: x.sum() ** 2 / (len(x) * (x ** 2).sum()),
                               minUser="min", offered="size").reset_index()
r["offered"] = e.groupby(key).embbRateMbps.first().values
r["minShare"] = 100 * r.minUser / r.offered
r.to_csv(os.path.join(OUT, "fairness_perrun.csv"), index=False)
g = r.groupby(["tag", "urllcLoad", "scheduler"])
pd.set_option("display.width", 200)
for m, f in [("jain", 3), ("minUser", 2)]:
    t = (g[m].median().round(f).astype(str) + " (" + g[m].min().round(f).astype(str) + "-"
         + g[m].max().round(f).astype(str) + ")").unstack("scheduler")
    t = t[[c for c in ["RR", "PF", "Qos", "Adaptive"] if c in t.columns]]
    t.to_csv(os.path.join(OUT, f"fairness_{m}.csv"))
    print(f"\n=== {m} ===\n{t.to_string()}")
