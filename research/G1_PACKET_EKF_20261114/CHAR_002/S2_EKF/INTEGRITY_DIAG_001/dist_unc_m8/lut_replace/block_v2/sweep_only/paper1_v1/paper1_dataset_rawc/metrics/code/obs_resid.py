"""Held-out polarization observation residual at true pose (N1/N2/N4/N5; RF realisation is seed-independent).
Models: RAW-C block m_C (used by H2S-RAWC) | FFD LoS model (native)."""
import sys, numpy as np, pandas as pd
sys.path[:0] = ["/home/claude/v1", "/home/claude/m8", "/home/claude/lut0"]
from common import env; import sw_block_center as BC
e = env(); blk = BC.SWBC().s_fn(); rows = []; N = "/home/claude/n1n6"
for r in ("N1", "N2", "N4", "N5"):
    rf = np.load(f"{N}/v1_h2_inputs/{r}_aB_m0.npz"); X = np.load(f"{N}/v1_controls/{r}_evaluator.npz")["truth"]; st = np.c_[X[:, :3], np.zeros(len(X))]
    m, J = blk(st, None); h, H = e["model"].batch(st, e["spec"]); z = rf["z"][:, 1]
    rho = np.hypot(X[:, 0] - 10, X[:, 1])
    for name, pred in (("RAW-C", m), ("FFD", h[:, 1])):
        rows.append(pd.DataFrame(dict(route=r, model=name, rho=rho, y=X[:, 1], e=z - pred)))
D = pd.concat(rows); D.to_csv("OBS_RESID_HELDOUT.csv.gz", index=False)
def stat(d): return pd.Series(dict(n=len(d), bias=d.e.mean(), rmse=np.sqrt(np.mean(d.e**2)), p95=np.quantile(np.abs(d.e), .95)))
D["bin3"] = pd.cut(D.rho, [0, 3, 6, 10], right=False, labels=["0-3 m", "3-6 m", "6-10 m"]); D["bin1"] = pd.cut(D.rho, np.arange(0, 10), right=False)
pd.set_option("display.width", 200)
print("== pooled N1+N2+N4+N5, 3 bins"); print(D.groupby(["bin3", "model"], observed=True).apply(stat).round(4).unstack("model").to_string())
print("== pooled, 1 m bins (RMSE / P95 by model)"); T = D.groupby(["bin1", "model"], observed=True).apply(stat).unstack("model")
print(pd.concat({"rmse": T["rmse"], "p95": T["p95"], "n": T["n"]["RAW-C"]}, axis=1).round(4).to_string())
print("== per route, 3 bins: RMSE (RAW-C / FFD)"); print(D.groupby(["route", "bin3", "model"], observed=True).apply(lambda d: np.sqrt(np.mean(d.e**2))).unstack("model").round(4).to_string())
