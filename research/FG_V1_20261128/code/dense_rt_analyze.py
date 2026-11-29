"""B2 dense-RT analysis (run after the Snowball RT output is copied back).

Input: dense_rt/DENSE_RT_OBS.csv with the DENSE_RT_POSES columns + s_fp, range_m, valid (same frozen extractor as N1-N6).
Per segment: eps = s_fp - h_FFD(pose). Variogram at 0.005 m lags (1..200 = 1 m), nugget + exponential fit
(confirm_variogram.fit). Thinned to 4 cm (every 8th pose, all 8 phases pooled) and refit.
Pass (B2): thinned nugget ratio within +-20% (relative) of the 4 cm fit on the route data for the same bin, and
dense ell consistent with the 4 cm ell; dense nugget ratio < 0.05 => white nugget can be dropped (floor only).
"""
import json, sys
import numpy as np, pandas as pd
from common import *
from confirm_variogram import fit, H   # same fit and FFD h

D = str(FGV1 / "dense_rt"); obs = pd.read_csv(D + "/DENSE_RT_OBS.csv"); obs = obs[obs["valid"].astype(bool)]
out = dict(note=__doc__, segments={})
for sid, g in obs.groupby("segment_id"):
    g = g.sort_values("pose_id"); x = g["s_fp"].values - H(g[["x_eval", "y_eval", "yaw_eval_rad"]].values)[:, 1]
    L = np.arange(1, 201); gd = np.array([0.5 * np.mean((x[l:] - x[:-l]) ** 2) for l in L]); nd = len(x) - L
    dense = fit(L, gd, nd, 0.005)
    L8 = np.arange(1, 26); g8 = np.array([0.5 * np.mean((x[8 * l:] - x[:-8 * l]) ** 2) for l in L8]); n8 = (len(x) - 8 * L8) // 8
    thin = fit(L8, g8, np.maximum(n8, 1), 0.04)
    out["segments"][str(sid)] = dict(route=g["route"].iloc[0], bin=g["bin"].iloc[0], n=len(x), dense=dense, thin4cm=thin,
                                     nugget_rel_diff=float((thin["nugget_ratio"] - dense["nugget_ratio"]) / max(dense["nugget_ratio"], 1e-6)))
# pooled per bin (pairs pooled over segments; segment means differ, so gamma is within-segment only)
TOL_ABS, TOL_REL = 0.02, 0.20
for b in sorted(obs["bin"].unique()):
    gs = []
    for sid, g in obs[obs["bin"] == b].groupby("segment_id"):
        g = g.sort_values("pose_id"); gs.append(g["s_fp"].values - H(g[["x_eval", "y_eval", "yaw_eval_rad"]].values)[:, 1])
    L = np.arange(1, 201); num = np.array([sum(((x[l:] - x[:-l]) ** 2).sum() for x in gs) for l in L]); nd = np.array([sum(len(x) - l for x in gs) for l in L])
    dense = fit(L, 0.5 * num / nd, nd, 0.005)
    L8 = np.arange(1, 26); n8 = np.array([sum(len(x) - 8 * l for x in gs) for l in L8]); g8 = 0.5 * np.array([sum(((x[8 * l:] - x[:-8 * l]) ** 2).sum() for x in gs) for l in L8]) / n8
    thin = fit(L8, g8, np.maximum(n8 // 8, 1), 0.04)
    d_ok = abs(thin["nugget_ratio"] - dense["nugget_ratio"]) <= max(TOL_REL * dense["nugget_ratio"], TOL_ABS)
    out.setdefault("pooled_by_bin", {})[b] = dict(n_segments=len(gs), dense=dense, thin4cm=thin, thin_reproduces_dense_nugget=bool(d_ok),
                                                  dense_nugget_below_0p05=bool(dense["nugget_ratio"] < 0.05))
pb = out["pooled_by_bin"]
out["verdict"] = dict(rule=f"per bin: |nug_4cm - nug_dense| <= max({TOL_REL}*nug_dense, {TOL_ABS}); white nugget dropped (floor only) if dense nug < 0.05 in all bins",
                      thin_reproduces_all_bins=all(v["thin_reproduces_dense_nugget"] for v in pb.values()),
                      drop_white_nugget=all(v["dense_nugget_below_0p05"] for v in pb.values()),
                      dense_ell_m={b: v["dense"]["ell_m"] for b, v in pb.items()})
json.dump(out, open(OUT + "/DENSE_RT_NUGGET.json", "w"), indent=1)
print("verdict", json.dumps(out["verdict"]))
for k, v in out["segments"].items():
    print(k, v["route"], v["bin"], "dense nug", round(v["dense"]["nugget_ratio"], 3), "ell", round(v["dense"]["ell_m"], 3),
          "| 4cm nug", round(v["thin4cm"]["nugget_ratio"], 3), "ell", round(v["thin4cm"]["ell_m"], 3))
