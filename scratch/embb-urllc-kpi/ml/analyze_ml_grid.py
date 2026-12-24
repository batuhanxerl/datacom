"""Option-3 trial: per-run cell KPIs of the (H, W) grid, the QoS reference of the same
context and seeds, the label of each context (objective in PLAN.md) and the paired gain of
every grid point over the fixed (H, W) = (1000, 3).

Usage (from ns-3-dev): python3 scratch/embb-urllc-kpi/ml/analyze_ml_grid.py GRID_DIR OUT_DIR
"""
import glob, os, re, sys
import pandas as pd

GRID, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
# context -> QoS reference file pattern (existing paper runs, same seeds)
REF = {
    "B12.8": "results_v4/runs/B_Qos_U0.25_s{s}.csv",
    "B16": "results_v4/runs/B_Qos_U0.2_s{s}.csv",
    "B25.6": "results_v4/runs/B_Qos_U0.125_s{s}.csv",
    "B32": "results_highload/runs/B_Qos_U0.1_s{s}.csv",
    "B40": "results_highload/runs/B_Qos_U0.08_s{s}.csv",
    "C3.2": "results_v4/runs/C_Qos_U2_s{s}.csv",
    "C12.8": "results_v4/runs/C_Qos_U0.5_s{s}.csv",
    "C16": "results_v4/runs/C_Qos_U0.4_s{s}.csv",
    "C25.6": "results_v4/runs/C_Qos_U0.25_s{s}.csv",
    "H12.8": "results_hard/runs/H_Qos_U0.25_s{s}.csv",
    "H16": "results_hard/runs/H_Qos_U0.2_s{s}.csv",
    "H25.6": "results_hard/runs/H_Qos_U0.125_s{s}.csv",
    "B20": "results_ml/test_ref/B20_Qos_s{s}.csv",
    "C20": "results_ml/test_ref/C20_Qos_s{s}.csv",
    "H20": "results_ml/test_ref/H20_Qos_s{s}.csv",
}

def kpi(f):
    d = pd.read_csv(f)
    e, u = d[d.type == "eMBB"], d[d.type == "URLLC"]
    return dict(embb=e.thrMbps.sum(), p99=u.p99DelayMs.max(), loss=u.lossPct.mean())

rows = []
for f in glob.glob(os.path.join(GRID, "*.csv")):
    m = re.match(r"(.+)_H(\d+)_W(\d+)_s(\d+)\.csv", os.path.basename(f))
    if not m:
        continue
    c, h, w, s = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
    rows.append(dict(ctx=c, H=h, W=w, seed=s, **kpi(f)))
g = pd.DataFrame(rows)
ref = []
for c, s in g[["ctx", "seed"]].drop_duplicates().itertuples(index=False):
    f = REF.get(c, "").format(s=s)
    if os.path.exists(f):
        ref.append(dict(ctx=c, seed=s, **{k + "_qos": v for k, v in kpi(f).items()}))
g = g.merge(pd.DataFrame(ref), on=["ctx", "seed"], how="left")
base = g[(g.H == 1000) & (g.W == 3)][["ctx", "seed", "embb", "p99", "loss"]].rename(
    columns={"embb": "embb_fix", "p99": "p99_fix", "loss": "loss_fix"})
g = g.merge(base, on=["ctx", "seed"], how="left")
g["gain_vs_fix"] = 100 * (g.embb / g.embb_fix - 1)
g.to_csv(os.path.join(OUT, "grid_perrun.csv"), index=False)

agg = g.groupby(["ctx", "H", "W"]).agg(
    embb=("embb", "median"), p99=("p99", "median"), loss=("loss", "median"),
    p99_qos=("p99_qos", "median"), gain_med=("gain_vs_fix", "median"),
    gain_min=("gain_vs_fix", "min"), gain_max=("gain_vs_fix", "max"), n=("seed", "size")).reset_index()
agg["feasible"] = (agg.loss <= 0.1) & (agg.p99 <= agg.p99_qos)
agg.to_csv(os.path.join(OUT, "grid_summary.csv"), index=False)

lab = []
for c, a in agg.groupby("ctx"):
    fe = a[a.feasible]
    best = fe.loc[fe.embb.idxmax()] if len(fe) else a.loc[a.p99.idxmin()]
    fix = a[(a.H == 1000) & (a.W == 3)].iloc[0]
    lab.append(dict(ctx=c, best_H=best.H, best_W=best.W, best_feasible=bool(len(fe)),
                    best_embb=best.embb, best_p99=best.p99, best_gain_med=best.gain_med,
                    best_gain_min=best.gain_min, fix_feasible=bool(fix.feasible),
                    fix_embb=fix.embb, fix_p99=fix.p99, p99_qos=fix.p99_qos))
lab = pd.DataFrame(lab)
lab.to_csv(os.path.join(OUT, "labels.csv"), index=False)
pd.set_option("display.width", 220)
print(agg.round(2).to_string(index=False))
print()
print(lab.round(2).to_string(index=False))
