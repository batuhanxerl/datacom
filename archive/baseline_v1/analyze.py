"""Merge the per-run CSVs, compute cell-level KPIs per scheduler, and draw plots.
Usage (from ns-3-dev):  python3 scratch/embb-urllc-kpi/analyze.py
Needs: pip install pandas matplotlib
"""
import glob

import matplotlib.pyplot as plt
import pandas as pd

df = pd.concat([pd.read_csv(f) for f in glob.glob("results/runs/*.csv")], ignore_index=True)
df.to_csv("results/all-runs.csv", index=False)

# Offered load in the cell (Mbit/s)
df["embbLoad"] = df["embbRateMbps"] * df["nEmbb"]
df["urllcLoad"] = df["nUrllc"] * 100 * 8 / (df["urllcIntervalMs"] / 1000) / 1e6  # 100 B packets


def jain(x):
    """Jain's fairness index: 1 = perfectly fair, 1/n = one user gets everything."""
    return x.sum() ** 2 / (len(x) * (x ** 2).sum()) if (x ** 2).sum() > 0 else 0


def cell_kpis(d, xcol):
    """One row per (scheduler, x, seed) with cell KPIs, then averaged over seeds."""
    keys = ["scheduler", xcol, "seed"]
    embb = d[d.type == "eMBB"].groupby(keys).agg(
        embbThr=("thrMbps", "sum"),
        embbFairness=("thrMbps", jain),
        embbDelay=("meanDelayMs", "mean"),
        embbLoss=("lossPct", "mean"),
    )
    urllc = d[d.type == "URLLC"].groupby(keys).agg(
        urllcDelay=("meanDelayMs", "mean"),
        urllcP99=("p99DelayMs", "max"),               # worst URLLC user
        urllcLoss=("lossPct", "mean"),
        urllcReliability=("reliabilityPct", "min"),   # worst URLLC user
    )
    per_run = embb.join(urllc).reset_index()
    g = per_run.drop(columns="seed").groupby(["scheduler", xcol])
    # Median over seeds is robust to one unlucky seed; min/max show the spread
    med = g.median().round(3)
    lo = g.min().add_suffix("_min").round(3)
    hi = g.max().add_suffix("_max").round(3)
    mean = g.mean().add_suffix("_mean").round(3)
    return med.join(lo).join(hi).join(mean)


colors = {"RR": "#2a78d6", "PF": "#eb6834", "Qos": "#1baf7a"}  # fixed order, never cycled
markers = {"RR": "o", "PF": "s", "Qos": "^"}
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False})


def plot(summary, xcol, xlabel, col, ylabel, fname, logy=False, ideal=False):
    s = summary.reset_index()
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    if ideal:
        xs = sorted(s[xcol].unique())
        ax.plot(xs, xs, color="#8a8984", linestyle="--", linewidth=1.2, label="Offered load")
    for sch in ["RR", "PF", "Qos"]:
        d = s[s.scheduler == sch]
        ax.fill_between(d[xcol], d[col + "_min"], d[col + "_max"], color=colors[sch], alpha=0.12)
        ax.plot(d[xcol], d[col], color=colors[sch], marker=markers[sch], markersize=8,
                linewidth=2, label=sch + " (median, band = min-max over seeds)")
    if logy:
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(plt.matplotlib.ticker.FormatStrFormatter("%g"))
        ax.yaxis.set_minor_formatter(plt.matplotlib.ticker.NullFormatter())
        ax.set_yticks([1, 2, 3, 5, 10, 20, 50, 100, 200])
        lo, hi = summary[col + "_min"].min(), summary[col + "_max"].max()
        ax.set_ylim(lo * 0.8, hi * 1.25)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(True, color="#e4e3df", linewidth=0.8)
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(f"results/{fname}.png", dpi=200)
    plt.close(fig)


# Scenario A: increasing eMBB load
A = cell_kpis(df[df.tag == "loadSweep"], "embbLoad")
A.to_csv("results/summary-loadSweep.csv")
print("=== Scenario A: eMBB load sweep ===\n", A.to_string())
xl = "Offered eMBB load in the cell (Mbit/s)"
plot(A, "embbLoad", xl, "embbThr", "Total eMBB throughput (Mbit/s)", "A_embbThr", ideal=True)
plot(A, "embbLoad", xl, "embbFairness", "eMBB Jain fairness index", "A_embbFairness")
plot(A, "embbLoad", xl, "urllcP99", "URLLC 99th-pct delay (ms)", "A_urllcP99", logy=True)
plot(A, "embbLoad", xl, "urllcReliability", "URLLC reliability, worst UE (%)", "A_urllcRel")
plot(A, "embbLoad", xl, "embbDelay", "eMBB mean delay (ms)", "A_embbDelay", logy=True)

# Scenario B: increasing URLLC load
B = cell_kpis(df[df.tag == "urllcSweep"], "urllcLoad")
B.to_csv("results/summary-urllcSweep.csv")
print("=== Scenario B: URLLC load sweep ===\n", B.to_string())
xl = "Offered URLLC load in the cell (Mbit/s)"
plot(B, "urllcLoad", xl, "urllcP99", "URLLC 99th-pct delay (ms)", "B_urllcP99", logy=True)
plot(B, "urllcLoad", xl, "urllcReliability", "URLLC reliability, worst UE (%)", "B_urllcRel")
plot(B, "urllcLoad", xl, "embbThr", "Total eMBB throughput (Mbit/s)", "B_embbThr")
print("Plots written to results/*.png")
