"""Blocker check for the recommended direction: white component of z, R_ss vs Var(eps), correlation vs distance/yaw on R routes, N1-N6 and station sweep."""
import json, numpy as np, pandas as pd
from common import *
B = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball"
e = env(); m, sp = e["model"], e["spec"]
def H(X):
    h, _ = m.batch(np.c_[X, np.zeros(len(X))], sp); return h
out = {"R_routes": {}, "N1_N6": {}, "station_sweep": {}}
# 1) R routes (seed-independent RF): residual at truth with FFD h
for r in ("R2", "R4", "R5"):
    p = packet("B0", 10, r); T = truth(r); h = H(T); eps = p["z"] - h - p["muMB"]
    same_across_seeds = bool(all(np.array_equal(packet("B0", s, r)["z"], p["z"]) for s in (11, 20, 29)))
    ds = np.r_[0, np.linalg.norm(np.diff(T[:, :2], axis=0), axis=1)]
    row = dict(n=len(eps), z_identical_across_seeds=same_across_seeds, ds_median_m=float(np.median(ds[1:])))
    for j, nm in ((0, "range"), (1, "s")):
        x = eps[:, j]; Rjj = p["R"][:, j, j] + (0.005**2 if j else 0)
        row[nm] = dict(var_eps_over_R_mean=float(np.mean(x**2 / Rjj)), lag1_autocorr=float(np.corrcoef(x[:-1], x[1:])[0, 1]),
                       nugget_ratio_gamma1_over_var=float(0.5 * np.mean(np.diff(x)**2) / np.var(x)))
    out["R_routes"][r] = row
# 2) N1-N6 (z = [range_m, s_fp] directly from RT; no mu available here -> residual is s_fp - h(truth))
obs = pd.read_csv(B + "/OBSERVATION_FEATURES.csv.gz")
cols = [c for c in obs.columns]; rcol = [c for c in cols if c.lower() in ("route", "traj", "trajectory", "route_id")]
out["N1_N6"]["columns_head"] = cols[:20]
if rcol:
    for rr, g in obs.groupby(rcol[0]):
        g = g[g["valid"].astype(bool)] if "valid" in g else g
        X = g[["x_eval", "y_eval", "yaw_eval_rad"]].values; x = g["s_fp"].values - H(X)[:, 1]
        ds = np.r_[0, np.linalg.norm(np.diff(X[:, :2], axis=0), axis=1)]
        out["N1_N6"][str(rr)] = dict(n=len(x), ds_median_m=float(np.median(ds[1:])), s_lag1_autocorr=float(np.corrcoef(x[:-1], x[1:])[0, 1]),
                                    s_nugget_ratio=float(0.5 * np.mean(np.diff(x)**2) / np.var(x)), s_resid_std=float(x.std()))
# 3) station sweep: correlation of e_s label across yaw lags at fixed station
sw = pd.read_csv(I + "/dist_unc_m8/step3_sweep/dev_02/code/SWEEP_FEATURES.csv.gz"); sw = sw[sw["valid"].astype(bool)]
steps = np.sort(np.unique(np.round(np.degrees(sw["yaw_eval_rad"] if "yaw_eval_rad" in sw else np.radians(sw["yaw_deg"])) % 360, 3)))
lag = {}
for L in (1, 2, 3, 6):
    a = []; b = []
    for _, g in sw.groupby(["x_eval", "y_eval"]):
        yaw = np.round(np.degrees(g["yaw_eval_rad"] if "yaw_eval_rad" in g else np.radians(g["yaw_deg"])) % 360).astype(int); v = dict(zip(yaw, g["e_s"].values))
        for y0, e0 in v.items():
            y1 = (y0 + 10 * L) % 360
            if y1 in v: a.append(e0); b.append(v[y1])
    lag[f"{10*L}deg"] = float(np.corrcoef(a, b)[0, 1])
out["station_sweep"] = dict(yaw_steps_deg=float(np.median(np.diff(steps))), e_s_corr_by_yaw_lag=lag, stations=int(sw.groupby(["x_eval", "y_eval"]).ngroups))
json.dump(out, open(OUT + "/BLOCKER_CHECK.json", "w"), indent=1); print(json.dumps(out, indent=1)[:4000])
