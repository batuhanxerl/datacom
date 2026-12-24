"""Option-3 trial, phase 2: learn the choice of (H, W) from the context and test it on unseen
contexts (B20, C20, H20) and unseen seeds (6-8). numpy/pandas only.

Methods compared on each test context (objective as in PLAN.md):
  fixed   : (H, W) = (1000, 3), the paper's setting
  lookup  : label of the nearest training context (1-NN on the features)
  model   : surrogate model. For every grid point (H, W) a ridge regression on the context
            features predicts eMBB relative to (1000, 3), p99 relative to QoS, and URLLC loss;
            it picks the point with the highest predicted eMBB among those predicted feasible
            (predicted lowest p99 if none is).
  oracle  : best feasible grid point measured on the test context itself (upper bound)

Usage (from ns-3-dev):
  python3 scratch/embb-urllc-kpi/ml/fit_eval.py results_ml/train_out results_ml/test_out OUT
(train_out / test_out are outputs of analyze_ml_grid.py)
"""
import os, sys
import numpy as np
import pandas as pd

TR, TE, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)

# context -> (cell URLLC load Mbit/s, number of URLLC users, number of all users, hard channel)
CTX = {}
for sc, nu, nall, hard in [("B", 4, 10, 0), ("C", 8, 20, 0), ("H", 4, 10, 1)]:
    for load in [3.2, 12.8, 16, 20, 25.6, 32, 40]:
        CTX[f"{sc}{load:g}"] = (load, nu, nall, hard)


def feats(c):
    load, nu, nall, hard = CTX[c]
    return np.array([1.0, load / 25.6, (load / nu) / 6.4, nall / 20, hard, (load / 25.6) ** 2])


def ridge(X, y, lam=0.1):
    A = X.T @ X + lam * np.eye(X.shape[1])
    A[0, 0] -= lam  # no penalty on the intercept
    return np.linalg.solve(A, X.T @ y)


tr = pd.read_csv(os.path.join(TR, "grid_summary.csv"))
te = pd.read_csv(os.path.join(TE, "grid_summary.csv"))
te_run = pd.read_csv(os.path.join(TE, "grid_perrun.csv"))
lab = pd.read_csv(os.path.join(TR, "labels.csv"))

fix = tr[(tr.H == 1000) & (tr.W == 3)].set_index("ctx")
tr["embb_rel"] = tr.embb / tr.ctx.map(fix.embb)
tr["p99_rel"] = tr.p99 / tr.p99_qos

grid = sorted(set(zip(tr.H, tr.W)))
coef = {}
for h, w in grid:
    d = tr[(tr.H == h) & (tr.W == w)]
    X = np.vstack([feats(c) for c in d.ctx])
    coef[(h, w)] = {t: ridge(X, d[t].values) for t in ["embb_rel", "p99_rel", "loss"]}


def model_choice(c):
    x = feats(c)
    pred = pd.DataFrame([dict(H=h, W=w, **{t: x @ coef[(h, w)][t] for t in coef[(h, w)]})
                         for h, w in grid])
    ok = pred[(pred.p99_rel <= 1.0) & (pred.loss <= 0.1)]
    r = ok.loc[ok.embb_rel.idxmax()] if len(ok) else pred.loc[pred.p99_rel.idxmin()]
    return int(r.H), int(r.W), pred


def lookup_choice(c):
    x = feats(c)[1:]
    d = {k: np.linalg.norm(feats(k)[1:] - x) for k in lab.ctx}
    r = lab.set_index("ctx").loc[min(d, key=d.get)]
    return int(r.best_H), int(r.best_W)


# leave-one-context-out check on the training contexts (does the model generalise at all?)
loo = []
for c in lab.ctx:
    keep = tr[tr.ctx != c]
    cf = {}
    for h, w in grid:
        d = keep[(keep.H == h) & (keep.W == w)]
        X = np.vstack([feats(k) for k in d.ctx])
        cf[(h, w)] = {t: ridge(X, d[t].values) for t in ["embb_rel", "p99_rel", "loss"]}
    x = feats(c)
    pred = pd.DataFrame([dict(H=h, W=w, **{t: x @ cf[(h, w)][t] for t in cf[(h, w)]}) for h, w in grid])
    ok = pred[(pred.p99_rel <= 1.0) & (pred.loss <= 0.1)]
    r = ok.loc[ok.embb_rel.idxmax()] if len(ok) else pred.loc[pred.p99_rel.idxmin()]
    a = tr[(tr.ctx == c) & (tr.H == r.H) & (tr.W == r.W)].iloc[0]
    f = tr[(tr.ctx == c) & (tr.H == 1000) & (tr.W == 3)].iloc[0]
    L = lab.set_index("ctx").loc[c]
    loo.append(dict(ctx=c, model_H=int(r.H), model_W=int(r.W), model_feasible=bool(a.feasible),
                    model_embb=a.embb, fix_feasible=bool(f.feasible), fix_embb=f.embb,
                    oracle_H=int(L.best_H), oracle_W=int(L.best_W), oracle_embb=L.best_embb))
loo = pd.DataFrame(loo)
loo.to_csv(os.path.join(OUT, "loo_train.csv"), index=False)

# test on unseen contexts and seeds
rows, paired = [], []
te_lab = pd.read_csv(os.path.join(TE, "labels.csv")).set_index("ctx")
for c in sorted(te.ctx.unique()):
    mh, mw, pred = model_choice(c)
    pred.to_csv(os.path.join(OUT, f"pred_{c}.csv"), index=False)
    choices = {"fixed": (1000, 3), "lookup": lookup_choice(c), "model": (mh, mw),
               "oracle": (int(te_lab.loc[c].best_H), int(te_lab.loc[c].best_W))}
    for m, (h, w) in choices.items():
        a = te[(te.ctx == c) & (te.H == h) & (te.W == w)].iloc[0]
        rows.append(dict(ctx=c, method=m, H=h, W=w, embb=a.embb, p99=a.p99, loss=a.loss,
                         p99_qos=a.p99_qos, feasible=bool(a.feasible), gain_vs_fixed_med=a.gain_med,
                         gain_vs_fixed_min=a.gain_min, gain_vs_fixed_max=a.gain_max))
        r = te_run[(te_run.ctx == c) & (te_run.H == h) & (te_run.W == w)]
        for s in r.itertuples():
            paired.append(dict(ctx=c, method=m, seed=s.seed, gain_vs_fixed=s.gain_vs_fix,
                               p99=s.p99, p99_qos=s.p99_qos, loss=s.loss))
res = pd.DataFrame(rows)
res.to_csv(os.path.join(OUT, "test_methods.csv"), index=False)
pd.DataFrame(paired).to_csv(os.path.join(OUT, "test_paired.csv"), index=False)
pd.set_option("display.width", 220)
print("Leave-one-context-out on training contexts:")
print(loo.round(2).to_string(index=False))
print("\nUnseen test contexts (seeds 6-8):")
print(res.round(2).to_string(index=False))
