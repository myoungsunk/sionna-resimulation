"""Stage 2.0b: N1-N6 residual table for stage 2 learning (R routes are not touched).

Per pose (truth = RT evaluation pose, z = [range_m, s_fp] from the frozen extractor, no injected noise):
  eps_s     = s_fp - h_FFD,s(truth) - mu_sweep(truth)      (main residual, plan v2 §0.9, decision (a): tap jumps kept)
  eps_s_raw = s_fp - h_FFD,s(truth)                          (no mean correction)
  eps_r     = range_m - h_FFD,r(truth)                       (recorded only; R_rr is not changed)
  mu_sweep, mu_var (kriging variance), rho (horizontal distance to anchor), d3, bin (0:[0,3) 1:[3,6) 2:[6,inf) m),
  dhs_dpsi = dh_s/dpsi (FFD Jacobian at truth), s_arc (cumulative arclength), ds (step), dpsi (wrapped step), fp_tap, R_ss_ref
R_ss_ref: the EKF packet s variance at the same horizontal-distance bin is not available for N; recorded as NaN here
(variance models are fit in stage 2.1).
Output: results/stage2/N_RESIDUALS.csv.gz + STAGE2_RESIDUAL_SUMMARY.json. Never overwrites.
"""
import json, os, time
import numpy as np, pandas as pd
from common import *
import mu_sweep as MS

B = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball"
t0 = time.time(); e = env(); m, sp = e["model"], e["spec"]; an = np.array(sp["anchor"], float)
o = pd.read_csv(B + "/OBSERVATION_FEATURES.csv.gz"); assert o["valid"].astype(bool).all()
rows = []
for rt, g in o.groupby("route"):
    g = g.sort_values("pose_id").reset_index(drop=True)
    X = g[["x_eval", "y_eval", "yaw_eval_rad"]].to_numpy(); h, H = m.batch(np.c_[X, np.zeros(len(X))], sp)
    mu, mv = MS.krige_s(X)
    ds = np.r_[0, np.linalg.norm(np.diff(X[:, :2], axis=0), axis=1)]; dpsi = np.r_[0, MS.wrap(np.diff(X[:, 2]))]
    rho = np.hypot(X[:, 0] - an[0], X[:, 1] - an[1]); d3 = np.sqrt(rho ** 2 + (g["z_eval"].to_numpy() - an[2]) ** 2)
    rows.append(pd.DataFrame(dict(route=rt, pose_id=g.pose_id, t=g.t, x=X[:, 0], y=X[:, 1], psi=X[:, 2], s_fp=g.s_fp, range_m=g.range_m,
                                  fp_tap=g.fp_tap, h_r=h[:, 0], h_s=h[:, 1], dhs_dpsi=H[:, 1, 2], mu_sweep=mu, mu_var=mv,
                                  eps_s=g.s_fp - h[:, 1] - mu, eps_s_raw=g.s_fp - h[:, 1], eps_r=g.range_m - h[:, 0],
                                  rho=rho, d3=d3, bin=MS.bin_of(rho), ds=ds, s_arc=np.cumsum(ds), dpsi=dpsi)))
R = pd.concat(rows, ignore_index=True)
od = OUT + "/stage2"; os.makedirs(od, exist_ok=True)
with open(od + "/N_RESIDUALS.csv.gz", "xb") as fh: R.to_csv(fh, index=False, compression="gzip")
S = dict(note=__doc__, n=len(R), wall_s=None, by_route={}, by_bin={})
for k, g in R.groupby("route"):
    S["by_route"][k] = dict(n=len(g), std_eps_s=float(g.eps_s.std()), std_eps_s_raw=float(g.eps_s_raw.std()), mean_eps_s=float(g.eps_s.mean()),
                            var_reduction_by_mu=float(1 - g.eps_s.var() / g.eps_s_raw.var()), corr_mu_vs_raw=float(np.corrcoef(g.mu_sweep, g.eps_s_raw)[0, 1]),
                            stops=int((g.ds < 1e-6).sum() - 1), median_ds=float(g.ds[1:].median()), lag1=float(np.corrcoef(g.eps_s[1:], g.eps_s[:-1])[0, 1]))
for k, g in R.groupby("bin"):
    S["by_bin"][str(k)] = dict(n=len(g), std_eps_s=float(g.eps_s.std()), std_eps_s_raw=float(g.eps_s_raw.std()),
                               var_reduction_by_mu=float(1 - g.eps_s.var() / g.eps_s_raw.var()), mean_mu_var=float(g.mu_var.mean()))
S["wall_s"] = time.time() - t0
with open(OUT + "/STAGE2_RESIDUAL_SUMMARY.json", "x") as fh: json.dump(S, fh, indent=1)
for k, v in S["by_route"].items(): print(k, {a: round(b, 4) if isinstance(b, float) else b for a, b in v.items()})
for k, v in S["by_bin"].items(): print("bin", k, {a: round(b, 4) if isinstance(b, float) else b for a, b in v.items()})
