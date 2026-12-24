"""v2 analysis: per-run cell KPIs, summary tables and figures for scenarios A, B, C
and (optionally) the threshold sweep.

Conventions (see README.md):
  eMBB  = sum of throughput over eMBB UEs; URLLC = worst-user p99, mean loss, min reliability
  across seeds: median and min-max; schedulers compared within the same seed (paired)

Usage (from the ns-3-dev folder):
  python3 scratch/embb-urllc-kpi/analyze_v2.py results_v2/runs results_v2/out [results_v2/thr]
  python3 scratch/embb-urllc-kpi/analyze_v2.py results_v3/runs results_v3/out results_v2/thr results_v3/wait results_v2/runs
"""
import glob, os, sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mt

RUNS = sys.argv[1] if len(sys.argv) > 1 else "results_v2/runs"
OUT = sys.argv[2] if len(sys.argv) > 2 else "results_v2/out"
THR = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
WAIT = sys.argv[4] if len(sys.argv) > 4 else None   # waiting-trigger sweep folder (v3)
W0 = sys.argv[5] if len(sys.argv) > 5 else None     # runs of Adaptive without waiting trigger (v2)
os.makedirs(OUT, exist_ok=True)

ORDER = ["RR", "PF", "Qos", "Adaptive"]
C = {"RR": "#2a78d6", "PF": "#eb6834", "Qos": "#1baf7a", "Adaptive": "#8e44c9"}
M = {"RR": "o", "PF": "s", "Qos": "^", "Adaptive": "D"}
N = {"RR": "RR", "PF": "PF", "Qos": "QoS", "Adaptive": "Adaptive"}
GRID = "#e4e3df"
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
P99_TICKS = [1, 2, 5, 10, 20, 50, 100, 200]


def cell_kpis(d):
    d = d.copy()
    d["urllcLoad"] = (d.nUrllc * 100 * 8 / (d.urllcIntervalMs / 1000) / 1e6).round(1)
    d["embbLoad"] = (d.embbRateMbps * d.nEmbb).round(1)
    key = ["tag", "scheduler", "embbLoad", "urllcLoad", "seed"]
    e = d[d.type == "eMBB"].groupby(key).agg(embbThr=("thrMbps", "sum"), embbLoss=("lossPct", "mean"),
                                             embbDelay=("meanDelayMs", "mean"))
    u = d[d.type == "URLLC"].groupby(key).agg(p99=("p99DelayMs", "max"), uloss=("lossPct", "mean"),
                                              uthr=("thrMbps", "sum"), rel=("reliabilityPct", "min"),
                                              udelay=("meanDelayMs", "mean"))
    r = e.join(u).reset_index()
    r["total"] = r.embbThr + r.uthr
    return r


def md(t, index=True):
    """DataFrame -> markdown table (no tabulate dependency)."""
    t = t.reset_index() if index else t
    cols = [str(c) for c in t.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(str(v) for v in row) + " |" for row in t.itertuples(index=False)]
    return "\n".join(out)


def fmt(g):
    return (g.median().round(1).astype(str) + " (" + g.min().round(1).astype(str) + "–"
            + g.max().round(1).astype(str) + ")")


def line_plot(X, x, col, xl, yl, fn, logy=False, ideal=False):
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    g = X.groupby(["scheduler", x])[col]
    s = pd.DataFrame({"med": g.median(), "lo": g.min(), "hi": g.max()}).reset_index()
    if ideal:
        xs = sorted(s[x].unique())
        ax.plot(xs, xs, color="#8a8984", ls="--", lw=1.2, label="Offered load")
    for k in [k for k in ORDER if k in set(s.scheduler)]:
        d = s[s.scheduler == k]
        ax.fill_between(d[x], d.lo, d.hi, color=C[k], alpha=0.12, lw=0)
        ax.plot(d[x], d.med, color=C[k], marker=M[k], ms=8, lw=2, label=N[k])
    if logy:
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(mt.FormatStrFormatter("%g"))
        ax.yaxis.set_minor_formatter(mt.NullFormatter())
        ax.set_yticks(P99_TICKS)
        ax.set_ylim(0.9, 220)
    ax.set_xticks(sorted(s[x].unique()))
    ax.set_xlabel(xl); ax.set_ylabel(yl); ax.grid(True, color=GRID, lw=0.8)
    ax.legend(frameon=False, fontsize=10, ncol=5, loc="lower left", bbox_to_anchor=(0, 1.0),
              title="line = median, band = min–max of 5 seeds", title_fontsize=9, alignment="left")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, fn), dpi=200); plt.close(fig)


def pairs_plot(S, fn, title):
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for seed in sorted(S.seed.unique()):
        d = S[S.seed == seed].set_index("scheduler")
        path = [k for k in ["PF", "Adaptive", "Qos"] if k in d.index]
        ax.plot([d.loc[k, "p99"] for k in path], [d.loc[k, "embbThr"] for k in path],
                color="#b8b6b0", lw=1, zorder=1)
    for k in [k for k in ORDER if k in set(S.scheduler)]:
        d = S[S.scheduler == k]
        ax.scatter(d.p99, d.embbThr, s=70, color=C[k], marker=M[k], label=N[k], zorder=3,
                   edgecolors="white", linewidths=1)
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(mt.FormatStrFormatter("%g"))
    ax.xaxis.set_minor_formatter(mt.NullFormatter())
    ax.set_xticks(P99_TICKS)
    ax.set_xlabel("URLLC p99 delay, worst user (ms, log)")
    ax.set_ylabel("Total eMBB throughput (Mbit/s)")
    ax.grid(True, color=GRID, lw=0.8)
    ax.legend(frameon=False, fontsize=10, ncol=4, loc="lower left", bbox_to_anchor=(0, 1.0),
              title=title, title_fontsize=9, alignment="left")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, fn), dpi=200); plt.close(fig)


files = [f for f in glob.glob(os.path.join(RUNS, "*.csv")) if os.path.basename(f)[:2] in ("A_", "B_", "C_")]
raw = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
raw.to_csv(os.path.join(OUT, "all-runs.csv"), index=False)
r = cell_kpis(raw)
r.round(4).to_csv(os.path.join(OUT, "perrun.csv"), index=False)

lines = [f"# Results from {RUNS} ({len(files)} runs)\n"]
spec = {"loadSweep": ("A", "embbLoad", "Offered eMBB load in the cell (Mbit/s)"),
        "urllcSweep": ("B", "urllcLoad", "Offered URLLC load in the cell (Mbit/s)"),
        "denseSweep": ("C", "urllcLoad", "Offered URLLC load in the cell (Mbit/s), 20 UEs")}
for tag, (name, x, xl) in spec.items():
    X = r[r.tag == tag]
    if X.empty:
        continue
    scheds = [k for k in ORDER if k in set(X.scheduler)]
    lines.append(f"\n## Scenario {name} ({tag})\n")
    for col, label in [("embbThr", "eMBB throughput, cell sum (Mbit/s)"), ("p99", "URLLC worst-user p99 (ms)"),
                       ("uloss", "URLLC loss, mean over UEs (%)"), ("rel", "URLLC reliability ≤2 ms, worst UE (%)")]:
        t = fmt(X.groupby([x, "scheduler"])[col]).unstack()[scheds]
        lines.append(f"\n### {label}\n\n" + md(t) + "\n")
    # paired eMBB gain of Adaptive
    if {"Adaptive", "Qos", "PF"} <= set(scheds):
        W = X.set_index([x, "seed", "scheduler"]).embbThr.unstack()
        rows = []
        for L, g in W.groupby(level=0):
            a = (g.Adaptive / g.Qos - 1) * 100; b = (g.Adaptive / g.PF - 1) * 100
            rows.append({x: L, "Adaptive vs QoS (%)": f"{a.median():+.1f} ({a.min():+.1f}…{a.max():+.1f})",
                         "Adaptive vs PF (%)": f"{b.median():+.1f} ({b.min():+.1f}…{b.max():+.1f})"})
        lines.append("\n### Paired eMBB throughput difference, same seed: median (min…max)\n\n"
                     + md(pd.DataFrame(rows), index=False) + "\n")
    ideal = tag == "loadSweep"
    line_plot(X, x, "embbThr", xl, "Total eMBB throughput (Mbit/s)", f"{name}_thr.png", ideal=ideal)
    line_plot(X, x, "p99", xl, "URLLC p99 delay, worst user (ms)", f"{name}_p99.png", logy=True)
    line_plot(X, x, "rel", xl, "URLLC packets within 2 ms, worst user (%)", f"{name}_rel.png")
    if tag != "loadSweep":
        top = X[x].max()
        pairs_plot(X[X[x] == top], f"{name}_pairs.png",
                   f"URLLC {top:g} Mbit/s; one dot per seed; grey line joins PF, Adaptive, QoS of a seed")

# activation statistics of the adaptive rule
st = os.path.join(RUNS, "stats.csv")
if os.path.exists(st):
    s = pd.read_csv(st)
    s["urllcLoad"] = None
    t = s.groupby(["tag", "embbRateMbps", "urllcIntervalMs"])[["urgentSlotPct", "queueP50", "queueP99"]].median()
    lines.append("\n## Adaptive rule activity (median over seeds)\n\n" + md(t.round(1)) + "\n")

# parameter sweeps (threshold H, waiting trigger W): both KPIs against the parameter,
# median with min-max band over seeds, PF / QoS of the same seeds as horizontal references
def param_sweep(T, prefix, pname, unit, fname, title):
    T = T.copy()
    for (tag, L), g in T.groupby(["tag", "urllcLoad"]):
        ad = g[g.scheduler.str.startswith(prefix)].copy()
        ad["v"] = ad.scheduler.str.replace(prefix, "").astype(int)
        fig, axs = plt.subplots(1, 2, figsize=(10, 3.8))
        for ax, col, yl, logy in [(axs[0], "embbThr", "Total eMBB throughput (Mbit/s)", False),
                                  (axs[1], "p99", "URLLC p99 delay, worst user (ms)", True)]:
            q = ad.groupby("v")[col].agg(["median", "min", "max"]).sort_index()
            xs = list(range(len(q)))   # evenly spaced categories: one position per tested value
            ax.fill_between(xs, q["min"], q["max"], color=C["Adaptive"], alpha=0.15, lw=0)
            ax.plot(xs, q["median"], color=C["Adaptive"], marker=M["Adaptive"], ms=7, lw=2,
                    label=f"Adaptive ({pname})")
            for k in ["PF", "Qos"]:
                ref = g[g.scheduler == k][col]
                if len(ref):
                    ax.axhline(ref.median(), color=C[k], lw=1.6, ls="--", label=f"{N[k]} (median)")
            ax.set_xticks(xs, [f"{v:g}" for v in q.index])
            ax.tick_params(axis="x", labelsize=10)
            if logy:
                ax.set_yscale("log"); ax.yaxis.set_major_formatter(mt.FormatStrFormatter("%g"))
                ax.set_yticks([t for t in P99_TICKS if t <= max(q["max"].max(), g[col].max()) * 1.5])
            ax.set_xlabel(f"{pname} ({unit})"); ax.set_ylabel(yl); ax.grid(True, color=GRID, lw=0.8)
        h, l = axs[0].get_legend_handles_labels()
        fig.legend(h, l, frameon=False, fontsize=10, ncol=3, loc="upper left", bbox_to_anchor=(0.06, 1.0),
                   title=f"Scenario {spec.get(tag, (tag,))[0]}. {title}, URLLC {L:g} Mbit/s; line = median, band = min–max of 5 seeds",
                   title_fontsize=9, alignment="left")
        fig.tight_layout(rect=(0, 0, 1, 0.83))
        nm = f"{fname}_{spec.get(tag, (tag,))[0]}_U{L:g}.png"
        fig.savefig(os.path.join(OUT, nm), dpi=200); plt.close(fig)
        g = g.copy()
        g["key"] = g.scheduler.where(~g.scheduler.str.startswith(prefix), "")
        g["order"] = g.scheduler.str.replace(prefix, "", regex=False).where(g.scheduler.str.startswith(prefix), "-1")
        g["order"] = pd.to_numeric(g["order"], errors="coerce").fillna(-1)
        tab = g.groupby(["order", "scheduler"])[["embbThr", "p99", "uloss", "rel"]].apply(
            lambda x: fmt(x)).reset_index(level=0, drop=True)
        lines.append(f"\n## {title}: {tag}, URLLC {L:g} Mbit/s, median (min–max) of seeds\n\n" + md(tab) + "\n")


def load_dir(d):
    return pd.concat([pd.read_csv(f) for f in glob.glob(os.path.join(d, "*.csv"))
                      if not f.endswith("stats.csv")], ignore_index=True)


if THR and os.path.isdir(THR):
    T = cell_kpis(load_dir(THR))
    T.round(4).to_csv(os.path.join(OUT, "threshold_perrun.csv"), index=False)
    param_sweep(T, "AdaptiveH", "size threshold H", "bytes", "threshold", "Size threshold sweep (waiting trigger off)")

if WAIT and os.path.isdir(WAIT):
    W = load_dir(WAIT)
    for extra, lab in [(W0, "AdaptiveW0")]:   # W0 = Adaptive without waiting trigger (v2 runs)
        if extra:
            for f in glob.glob(os.path.join(extra, "[BC]_Adaptive_U*.csv")):
                x = pd.read_csv(f)
                x["scheduler"] = lab
                W = pd.concat([W, x], ignore_index=True)
    for f in glob.glob(os.path.join(RUNS, "[BC]_PF_U*.csv")) + glob.glob(os.path.join(RUNS, "[BC]_Qos_U*.csv")):
        W = pd.concat([W, pd.read_csv(f)], ignore_index=True)
    T = cell_kpis(W)
    sw = T[T.scheduler.str.startswith("AdaptiveW") & (T.scheduler != "AdaptiveW0")]
    pts = set(zip(sw.tag, sw.urllcLoad))
    T = T[[p in pts for p in zip(T.tag, T.urllcLoad)]]
    T.round(4).to_csv(os.path.join(OUT, "wait_perrun.csv"), index=False)
    param_sweep(T, "AdaptiveW", "waiting trigger W", "slots of 0.25 ms; 0 = off", "wait", "Waiting-trigger sweep (H = 1000 B)")

open(os.path.join(OUT, "summary.md"), "w").write("\n".join(lines))
print("wrote", OUT)
