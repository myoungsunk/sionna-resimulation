"""Confirm-1 (B2): multi-lag variogram of the s residual, nugget + exponential fit.

gamma(L) = c0 + c1 * (1 - exp(-L*ds/ell)),  L = 1..25 packets (ds = median packet spacing).
nugget ratio = c0 / (c0 + c1). Fit: weighted least squares, weights = number of pairs N(L) / gamma(L)^2 (Cressie).
Residual: R routes eps = z - h_FFD(truth) - muMB ; N1-N6 eps = s_fp - h_FFD(truth) (no mu available -> slow trend
stays in eps and inflates the long-lag sill, not the nugget).
Also reports the lag-1 estimator used in BLOCKER_CHECK (gamma(1)/var) for comparison.
"""
import json, time, sys
import numpy as np, pandas as pd
from scipy.optimize import least_squares
from common import *

LMAX = 25
B = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball"
e = env(); m, sp = e["model"], e["spec"]


def H(X):
    h, _ = m.batch(np.c_[X, np.zeros(len(X))], sp); return h


def variogram(x, lmax=LMAX):
    L = np.arange(1, lmax + 1)
    g = np.array([0.5 * np.mean((x[l:] - x[:-l]) ** 2) for l in L]); n = np.array([len(x) - l for l in L])
    return L, g, n


def fit(L, g, n, ds):
    d = L * ds
    def res(p):
        c0, c1, ell = np.exp(p); mdl = c0 + c1 * (1 - np.exp(-d / ell)); return np.sqrt(n) * (g - mdl) / mdl
    best = None
    for f0 in (0.01, 0.1, 0.3, 0.6):
        for ell0 in (0.05, 0.2, 0.5, 1.5):
            s = g[-1]; p0 = np.log([max(f0 * s, 1e-12), max((1 - f0) * s, 1e-12), ell0])
            r = least_squares(res, p0, bounds=(np.log([1e-14, 1e-14, 1e-3]), np.log([10 * s + 1e-9, 10 * s + 1e-9, 50.])))
            if best is None or r.cost < best.cost: best = r
    c0, c1, ell = np.exp(best.x); mdl = c0 + c1 * (1 - np.exp(-d / ell))
    # nugget-free alternative (c0 = 0) for a likelihood-style comparison on the same weights
    def res0(p):
        c1_, ell_ = np.exp(p); m0 = c1_ * (1 - np.exp(-d / ell_)); return np.sqrt(n) * (g - m0) / m0
    r0 = min((least_squares(res0, np.log([g[-1], e0]), bounds=(np.log([1e-14, 1e-3]), np.log([10 * g[-1] + 1e-9, 50.]))) for e0 in (0.05, 0.2, 0.5, 1.5)), key=lambda r: r.cost)
    return dict(c0=float(c0), c1=float(c1), ell_m=float(ell), nugget_ratio=float(c0 / (c0 + c1)), sill=float(c0 + c1),
                wrss=float(2 * best.cost), wrss_no_nugget=float(2 * r0.cost),
                ell_no_nugget_m=float(np.exp(r0.x[1])), at_ell_upper_bound=bool(ell > 49.), fit_rel_err_max=float(np.max(np.abs(g - mdl) / g)))


def one(x, ds):
    L, g, n = variogram(x)
    r = fit(L, g, n, ds)
    r.update(ds_m=float(ds), n=int(len(x)), var=float(np.var(x)), lag1_ratio_gamma1_over_var=float(g[0] / np.var(x)),
             gamma_over_var={str(int(l)): float(v / np.var(x)) for l, v in zip(L, g) if l in (1, 2, 3, 5, 10, 15, 20, 25)})
    return r


if __name__ == "__main__":
    t0 = time.time()
    out = dict(note=__doc__, lmax=LMAX, R={}, N={})
    for rt in ("R2", "R4", "R5"):
        p = packet("B0", 10, rt); T = truth(rt); eps = p["z"] - H(T) - p["muMB"]
        ds = float(np.median(np.linalg.norm(np.diff(T[:, :2], axis=0), axis=1)))
        out["R"][rt] = dict(s=one(eps[:, 1], ds), range=one(eps[:, 0], ds))
    obs = pd.read_csv(B + "/OBSERVATION_FEATURES.csv.gz")
    for rr, g in obs.groupby("route"):
        g = g[g["valid"].astype(bool)]
        X = g[["x_eval", "y_eval", "yaw_eval_rad"]].values; x = g["s_fp"].values - H(X)[:, 1]
        ds = float(np.median(np.linalg.norm(np.diff(X[:, :2], axis=0), axis=1)))
        out["N"][str(rr)] = dict(s=one(x, ds))
    out["wall_s"] = time.time() - t0
    json.dump(out, open(OUT + "/CONFIRM_VARIOGRAM.json", "w"), indent=1)
    for grp in ("R", "N"):
        for k, v in out[grp].items():
            s = v["s"]; print(grp, k, "nug", round(s["nugget_ratio"], 3), "lag1", round(s["lag1_ratio_gamma1_over_var"], 3), "ell", round(s["ell_m"], 3),
                              "wrss", round(s["wrss"], 1), "wrss0", round(s["wrss_no_nugget"], 1), "relerr", round(s["fit_rel_err_max"], 3))
