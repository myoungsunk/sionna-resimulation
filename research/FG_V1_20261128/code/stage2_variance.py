"""Stage 2.1: variance model R_fit for the s residual, selected by N1-N6 LORO (plan v2 §0.9, §0.11 decision A).

Data: results/stage2/N_RESIDUALS.csv.gz, eps_s = s_fp - h_FFD - mu_sweep. Identical consecutive poses (N4, 105 rows) dropped
(preregistered: no information in RT). R routes are not used except M0, which takes the packet R_ss bin values (not z).

Likelihood (exact, Kalman filter per route), eps_k = sigma_k * (sqrt(1-f_k) b_k + sqrt(f_k + 1e-6) n_k):
  b_k = phi_k b_{k-1} + sqrt(1-phi_k^2) w_k,  phi_k = exp(-|ds_k|/L - |dpsi_k|/Lpsi),  b_0 ~ N(0,1),  n, w white N(0,1)
  f = nugget fraction fixed per horizontal-distance bin from dense RT (§0.8): [0,3) 0, [3,6) 0.072, [6,inf) 0
  (1e-6: numerical floor). L, Lpsi are fitted jointly with the variance parameters on the training routes (refined in 2.2).
Variance candidates (log sigma^2):
  M0  fixed: mean packet R_ss of R2/R4/R5 per bin + 0.005^2 (the EKF Reff), no variance parameter
  M1b 3 distance bins, constant per bin                                (3 parameters)
  M1  piecewise linear in rho, knots 0, 1.5, 3, 6, 10 m (clamped)      (5)
  M2  3 distance bins x 3 terciles of |dh_s/dpsi| (edges from the training routes)  (9)
Selection: pooled held-out NLL per observation (nat/obs); the simplest model within 0.01 of the best is chosen.
Check: held-out Var(eps)/R_fit = mean(eps^2 / sigma^2) per route in [0.5, 2]; >= 3 routes outside -> stop (redesign variance).
Output: results/STAGE2_VARIANCE.json (+ per-fold parameters). Never overwrites.
"""
import json, time
import numpy as np, pandas as pd
from scipy.optimize import minimize
from numba import njit
from common import *

NUG = np.array([0., 0.072, 0.])
EDG = np.array([0, 3, 6, 10.]); KN = np.array([0, 1.5, 3, 6, 10.]); FLOOR = 1e-6; MARGIN = 0.01
ORDER = ("M0", "M1b", "M1", "M2"); NPAR = dict(M0=0, M1b=3, M1=5, M2=9)

R = pd.read_csv(OUT + "/stage2/N_RESIDUALS.csv.gz")
dup = (R.ds < 1e-9) & (R.dpsi.abs() < 1e-9) & (R.groupby("route").cumcount() > 0)
R = R[~dup].reset_index(drop=True); R["bin"] = np.clip(np.searchsorted(EDG, R.rho, side="right") - 1, 0, 2)
ROUTES = sorted(R.route.unique())
an = env()["spec"]["anchor"]
M0V = []
for rt in ("R2", "R4", "R5"):
    p = packet("B0", 10, rt); T = truth(rt); rho = np.hypot(T[:, 0] - an[0], T[:, 1] - an[1]); b = np.clip(np.searchsorted(EDG, rho, side="right") - 1, 0, 2)
    M0V.append([p["R"][b == k, 1, 1].mean() for k in range(3)])
M0V = np.mean(M0V, 0) + 0.005 ** 2


@njit(cache=True)
def kf_nll(e, s2, f, ds, dp, L, Lp, starts):
    """sum of -log N over all obs; starts[k] = 1 at the first row of a route. Returns total and per-obs array."""
    out = np.empty(len(e)); m = 0.; P = 1.
    for k in range(len(e)):
        if starts[k]:
            m = 0.; P = 1.
        else:
            phi = np.exp(-abs(ds[k]) / L - abs(dp[k]) / Lp); m = phi * m; P = phi * phi * P + (1. - phi * phi)
        c = np.sqrt(s2[k] * (1. - f[k])); r = s2[k] * (f[k] + 1e-6)
        S = c * c * P + r; v = e[k] - c * m
        out[k] = 0.5 * (np.log(2 * np.pi * S) + v * v / S)
        K = P * c / S; m = m + K * v; P = (1. - K * c) * P
    return out


def design(model, d, edges_g=None):
    """returns a function theta -> log sigma^2 per row, and the number of variance parameters"""
    b = d.bin.to_numpy(); rho = d.rho.to_numpy()
    if model == "M0": return (lambda th: np.log(M0V[b])), None
    if model == "M1b": return (lambda th: th[b]), None
    if model == "M1":
        r = np.clip(rho, KN[0], KN[-1]); j = np.clip(np.searchsorted(KN, r, side="right") - 1, 0, len(KN) - 2); t = (r - KN[j]) / (KN[j + 1] - KN[j])
        return (lambda th: (1 - t) * th[j] + t * th[j + 1]), None
    g = np.abs(d.dhs_dpsi.to_numpy())
    if edges_g is None: edges_g = [np.quantile(g[b == k], [1 / 3, 2 / 3]) for k in range(3)]
    q = np.array([np.searchsorted(edges_g[bb], gg) for bb, gg in zip(b, g)])
    return (lambda th: th[3 * b + q]), edges_g


def arrays(d):
    st = (d.route != d.route.shift()).to_numpy().astype(np.int64)
    return d.eps_s.to_numpy(), NUG[d.bin.to_numpy()], d.ds.to_numpy(), d.dpsi.to_numpy(), st


def init_theta(model, d):
    v = np.log(np.array([d.eps_s[d.bin == k].var() for k in range(3)]))
    if model == "M1b": return v
    if model == "M1": return np.interp(KN, [1.5, 4.5, 8], v)
    if model == "M2": return np.repeat(v, 3)
    return np.zeros(0)


def fit(model, d):
    lv, edges = design(model, d); e, f, ds, dp, st = arrays(d); n = NPAR[model]
    def obj(x):
        th, L, Lp = x[:n], np.exp(x[n]), np.exp(x[n + 1])
        return kf_nll(e, np.exp(lv(th)), f, ds, dp, L, Lp, st).sum() / len(e)
    best = None
    for L0, Lp0 in ((0.2, np.radians(20)), (0.6, np.radians(45)), (0.08, np.radians(10))):
        x0 = np.r_[init_theta(model, d), np.log(L0), np.log(Lp0)]
        bnd = [(-20, 2)] * n + [(np.log(5e-3), np.log(50)), (np.log(np.radians(.5)), np.log(60))]
        r = minimize(obj, x0, method="L-BFGS-B", bounds=bnd)
        if best is None or r.fun < best.fun: best = r
    x = best.x
    return dict(theta=x[:n].tolist(), L_m=float(np.exp(x[n])), Lpsi_deg=float(np.degrees(np.exp(x[n + 1]))), train_nll=float(best.fun),
                converged=bool(best.success), edges_g=None if edges is None else [list(map(float, z)) for z in edges])


def evaluate(model, prm, d):
    lv, _ = design(model, d, None if prm["edges_g"] is None else [np.array(z) for z in prm["edges_g"]])
    e, f, ds, dp, st = arrays(d); s2 = np.exp(lv(np.array(prm["theta"])))
    nll = kf_nll(e, s2, f, ds, dp, prm["L_m"], np.radians(prm["Lpsi_deg"]), st)
    nll_white = kf_nll(e, s2, np.ones_like(f) - 1e-6, ds, dp, prm["L_m"], np.radians(prm["Lpsi_deg"]), st)   # f=1: white
    ratio = float(np.mean(e ** 2 / s2)); bins = d.bin.to_numpy()
    return dict(n=len(e), nll_sum=float(nll.sum()), nll_per_obs=float(nll.mean()), nll_white_per_obs=float(nll_white.mean()),
                var_ratio=ratio, var_ratio_in_range=bool(0.5 <= ratio <= 2.), var_ratio_by_bin={str(k): float(np.mean(e[bins == k] ** 2 / s2[bins == k])) if (bins == k).any() else None for k in range(3)},
                sigma_by_bin={str(k): float(np.sqrt(np.mean(s2[bins == k]))) if (bins == k).any() else None for k in range(3)})


t0 = time.time(); out = dict(note=__doc__, n_rows=len(R), dropped_identical_pose=int(dup.sum()), M0_variance_by_bin=M0V.tolist(), folds={}, summary={})
for model in ORDER:
    out["folds"][model] = {}
    for ho in ROUTES:
        tr, te = R[R.route != ho].reset_index(drop=True), R[R.route == ho].reset_index(drop=True)
        prm = fit(model, tr); ev = evaluate(model, prm, te); out["folds"][model][ho] = dict(params=prm, heldout=ev)
        print(model, ho, "L", round(prm["L_m"], 3), "Lpsi", round(prm["Lpsi_deg"], 1), "nll", round(ev["nll_per_obs"], 3), "white", round(ev["nll_white_per_obs"], 3),
              "ratio", round(ev["var_ratio"], 2), {k: (round(v, 2) if v else v) for k, v in ev["var_ratio_by_bin"].items()}, flush=True)
    F = out["folds"][model]; ntot = sum(F[r]["heldout"]["n"] for r in ROUTES)
    out["summary"][model] = dict(n_params_variance=NPAR[model], pooled_nll_per_obs=sum(F[r]["heldout"]["nll_sum"] for r in ROUTES) / ntot,
                                 mean_route_nll_per_obs=float(np.mean([F[r]["heldout"]["nll_per_obs"] for r in ROUTES])),
                                 routes_ratio_out_of_range=[r for r in ROUTES if not F[r]["heldout"]["var_ratio_in_range"]],
                                 ratio_by_route={r: F[r]["heldout"]["var_ratio"] for r in ROUTES},
                                 L_m_by_fold={r: F[r]["params"]["L_m"] for r in ROUTES}, Lpsi_deg_by_fold={r: F[r]["params"]["Lpsi_deg"] for r in ROUTES})
S = out["summary"]; best = min(S[m]["pooled_nll_per_obs"] for m in ORDER)
chosen = next(m for m in ORDER if S[m]["pooled_nll_per_obs"] <= best + MARGIN)
out["selection"] = dict(rule=f"simplest model with pooled held-out NLL within {MARGIN} nat/obs of the best", best_nll=best, chosen=chosen,
                        chosen_routes_out_of_range=S[chosen]["routes_ratio_out_of_range"],
                        stop=len(S[chosen]["routes_ratio_out_of_range"]) >= 3)
out["wall_s"] = time.time() - t0
with open(OUT + "/STAGE2_VARIANCE.json", "x") as fh: json.dump(out, fh, indent=1)
for m in ORDER: print(m, "pooled nll", round(S[m]["pooled_nll_per_obs"], 4), "out", S[m]["routes_ratio_out_of_range"])
print("selection", out["selection"])
