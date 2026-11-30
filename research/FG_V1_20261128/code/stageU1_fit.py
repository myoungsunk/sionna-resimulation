"""Stage U1 fit: range spatial-bias components added to U0 (S1 stop condition: U0 radial NEES 1.8-3.3).

Finding behind it (N routes, eps_r = range - h_r(truth) - mu_r(K-table), standardized by the fold sigma_r):
  pairs more than 0.4 m apart along the path still correlate when their horizontal distance to the anchor rho is the
  same (0.5 at |d rho| < 2 cm), decaying fast in |d rho| to a plateau ~0.2 that lasts to |d rho| ~1.6 m. The range error
  is tied to rho (the anchor geometry), not to the path distance that the U0 variogram uses, and a persistent part is
  invisible to the odometry-difference variogram (it cancels in differences).
Model (E method, variance shares of sigma_r^2(rho)):
  e_r = w  (path distance, phi = exp(-Delta_d / L_r), U0)                                     share 1 - w1 - w2 (>= 0.2)
      + b1 (rho space, phi = exp(-Delta_rho / L1), short)                                    share w1          [U1+rho only]
      + b2 (rho space, phi = exp(-Delta_rho / L2), long)                                     share w2 = sigma_b^2 / sigma_r^2(rho), <= 0.5
  Delta_rho = sum of |rho_k - rho_{k-1}| at the predicted poses since the last used range packet.
  sigma_b: K = 10 station LOSO - each station mean e_r predicted by linear interpolation in rho from the other 9; RMS of the
           residual, pooled over rho (10 values do not support a rho profile; near/far reported).
  w1, L1, L2: training routes of each LORO fold (truth only there, as for sigma_r): binned correlation c(|d rho|) of pairs
           with path separation > 0.4 m (fast path part gone), fit c = w1 exp(-x/L1) + w2f exp(-x/L2); w2f is kept for the
           record and compared with the station share.
Output: results/STAGEU1_RANGE_BIAS.json (never overwritten).
"""
import json, time, datetime, hashlib
import numpy as np, pandas as pd
from scipy.optimize import least_squares
from common import *
import mu_sweep_tiefix as MS

t0 = time.time(); e = env(); m, sp = e["model"], e["spec"]; AN = np.array(sp["anchor"], float)
M = json.load(open(OUT + "/STAGEU_MODEL.json")); tab = np.array(M["mu_table"]["rows"]); pos = [s["pos"] for s in M["stations"]]
KS = MS.SW[MS.SW.pos.isin(pos)]; st = KS.groupby("pos").agg(rho=("rho", "first"), m=("e_r", "mean")).sort_values("rho").reset_index()
loso = np.array([st.m[j] - np.interp(st.rho[j], st.drop(j).rho, st.drop(j).m) for j in range(len(st))])
out = dict(note=__doc__, station_loso=dict(rho=st.rho.tolist(), station_mean_e_r=st.m.tolist(), loso_resid=loso.tolist(),
                                           sigma_b=float(np.sqrt(np.mean(loso ** 2))), sigma_b_near_lt3=float(np.sqrt(np.mean(loso[st.rho < 3] ** 2))),
                                           sigma_b_far=float(np.sqrt(np.mean(loso[st.rho >= 3] ** 2)))))
B = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball"
o = pd.read_csv(B + "/OBSERVATION_FEATURES.csv.gz"); P = {}
for rt, g in o.groupby("route"):
    g = g.sort_values("pose_id"); X = g[["x_eval", "y_eval", "yaw_eval_rad"]].to_numpy(); h, _ = m.batch(np.c_[X, np.zeros(len(X))], sp)
    rho = np.hypot(X[:, 0] - AN[0], X[:, 1] - AN[1]); er = g.range_m.to_numpy() - h[:, 0] - np.interp(rho, tab[:, 0], tab[:, 4])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(X[:, :2], axis=0), axis=1))]; i, j = np.triu_indices(len(er), 1); k = (j - i) <= 300
    P[rt] = (er, rho, i[k], j[k], s)
EDG = np.array([0, .01, .02, .05, .1, .2, .4, .8, 1.6, 3.2]); folds = {}
for ho in sorted(P):
    sr = np.array(M["folds"][ho]["sigma_r_4bin"]); num = np.zeros(len(EDG) - 1); den = np.zeros(len(EDG) - 1)
    for r in (r for r in P if r != ho):
        er, rho, i, j, s = P[r]; u = er / sr[np.clip(np.searchsorted([0, 1.5, 3, 6, 99], rho, side="right") - 1, 0, 3)]
        k = (s[j] - s[i]) > 0.4; b = np.digitize(np.abs(rho[j] - rho[i])[k], EDG) - 1; uu = (u[i] * u[j])[k]; v = ((u[i] ** 2 + u[j] ** 2) / 2)[k]
        ok = (b >= 0) & (b < len(num)); np.add.at(num, b[ok], uu[ok]); np.add.at(den, b[ok], v[ok])
    c = num / den; mid = (EDG[:-1] + EDG[1:]) / 2
    f = least_squares(lambda p: p[0] * np.exp(-mid / np.exp(p[1])) + p[2] * np.exp(-mid / np.exp(p[3])) - c, [0.4, np.log(.05), 0.2, np.log(1.5)],
                      bounds=([0, np.log(.005), 0, np.log(.2)], [1, np.log(.2), 1, np.log(20)]))
    folds[ho] = dict(c_bins_edges=EDG.tolist(), c=c.tolist(), w1=float(f.x[0]), L1=float(np.exp(f.x[1])), w2_fit=float(f.x[2]), L2=float(np.exp(f.x[3])),
                     w2_station_by_rbin=[float(min(out["station_loso"]["sigma_b"] ** 2 / s_ ** 2, .5)) for s_ in sr])
out["folds"] = folds; out["wall_s"] = time.time() - t0; out["utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
out["sha256"] = {p: hashlib.sha256(open(p, "rb").read()).hexdigest() for p in [__file__, OUT + "/STAGEU_MODEL.json"]}
with open(OUT + "/STAGEU1_RANGE_BIAS.json", "x") as fh: json.dump(out, fh, indent=1)
print("sigma_b", round(out["station_loso"]["sigma_b"], 4), "near", round(out["station_loso"]["sigma_b_near_lt3"], 4), "far", round(out["station_loso"]["sigma_b_far"], 4))
for ho, f in folds.items():
    print(ho, "c", np.round(f["c"], 2), "w1 %.2f L1 %.3f | w2fit %.2f L2 %.2f | w2 station by bin" % (f["w1"], f["L1"], f["w2_fit"], f["L2"]), np.round(f["w2_station_by_rbin"], 2))
