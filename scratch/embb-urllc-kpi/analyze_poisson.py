"""Poisson URLLC arrivals vs the CBR runs (same seeds, same conventions as analyze_v2.py).

Usage (from the ns-3-dev folder):
  python3 scratch/embb-urllc-kpi/analyze_poisson.py results_poisson/runs results_v4/runs results_poisson/out
Writes poisson_summary.csv (median, min, max per point) and poisson_paired.csv (eMBB gains of
Adaptive, paired by seed) and prints both side by side with the CBR numbers.
"""
import glob, os, sys
import pandas as pd

POI, CBR, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
ORDER = ["RR", "PF", "Qos", "Adaptive"]


def cell_kpis(d):
    d = d.copy()
    d["urllcLoad"] = (d.nUrllc * 100 * 8 / (d.urllcIntervalMs / 1000) / 1e6).round(1)
    key = ["tag", "scheduler", "urllcLoad", "seed"]
    e = d[d.type == "eMBB"].groupby(key).agg(embb=("thrMbps", "sum"))
    u = d[d.type == "URLLC"].groupby(key).agg(p99=("p99DelayMs", "max"), loss=("lossPct", "mean"),
                                              rel=("reliabilityPct", "min"))
    r = e.join(u).reset_index()
    r["sc"] = r.tag.map({"urllcSweep": "B", "denseSweep": "C"})
    return r


def load(folder, pattern):
    fs = [f for p in pattern for f in glob.glob(os.path.join(folder, p))]
    return cell_kpis(pd.concat([pd.read_csv(f) for f in fs], ignore_index=True))


poi = load(POI, ["B_*.csv", "C_*.csv"])
pts = poi[["sc", "urllcLoad"]].drop_duplicates()
cbr = load(CBR, ["B_*.csv", "C_*.csv"]).merge(pts)
cbr = cbr[cbr.seed.isin(poi.seed.unique())]
poi["arr"], cbr["arr"] = "Poisson", "CBR"
both = pd.concat([poi, cbr], ignore_index=True)

k = ["arr", "sc", "urllcLoad", "scheduler"]
g = both.groupby(k)
summ = pd.concat({m: pd.DataFrame({"med": g[m].median(), "min": g[m].min(), "max": g[m].max()})
                  for m in ["p99", "loss", "rel", "embb"]}, axis=1)
summ["n"] = g.size()
summ.round(2).to_csv(os.path.join(OUT, "poisson_summary.csv"))

w = both.pivot_table(index=["arr", "sc", "urllcLoad", "seed"], columns="scheduler", values="embb")
rows = []
for ref in ["Qos", "PF"]:
    gain = (100 * (w["Adaptive"] / w[ref] - 1)).rename("gain").reset_index()
    gg = gain.groupby(["arr", "sc", "urllcLoad"]).gain
    rows.append(pd.DataFrame({"vs": ref, "med": gg.median(), "min": gg.min(), "max": gg.max(),
                              "n": gg.count()}))
paired = pd.concat(rows).reset_index().round(1)
paired.to_csv(os.path.join(OUT, "poisson_paired.csv"), index=False)

pd.set_option("display.width", 200)
for m, lab in [("p99", "worst-user p99 [ms]"), ("loss", "URLLC loss [%]"),
               ("rel", "min reliability <=2 ms [%]"), ("embb", "eMBB sum [Mbit/s]")]:
    t = summ[m].apply(lambda r: f"{r['med']:.1f} ({r['min']:.1f}-{r['max']:.1f})", axis=1).unstack("scheduler")
    t = t[[c for c in ORDER if c in t.columns]]
    print(f"\n=== {lab}: median (min-max) ===")
    print(t.unstack("arr") if False else t.sort_index(level=["sc", "urllcLoad", "arr"]).to_string())
print("\n=== Adaptive eMBB gain, paired by seed [%] ===")
print(paired.sort_values(["vs", "sc", "urllcLoad", "arr"]).to_string(index=False))
