"""Stage 2.2: correlation model of the s residual, selected by N1-N6 LORO (plan v2 §0.9, §0.11 decision A); freeze.

Variance: M1 from 2.1 (log sigma^2 piecewise linear in rho, knots 0, 1.5, 3, 6, 10 m), refit jointly in every fold.
Likelihood: same exact Kalman-filter likelihood as stage2_variance.py, with a per-row correlation length:
  phi_k = exp(-|ds_k| / L[bin_k] - |dpsi_k| / Lpsi[bin_k]),  eps_k = sigma_k (sqrt(1-f_k) b_k + sqrt(f_k + 1e-6) n_k)
Candidates (order = complexity):
  C0s  L constant (fitted), Lpsi fixed from the station sweep (exp fit of the yaw correlation of e_s - mu_sweep(LOSO), 10-30 deg)
  C0   L constant, Lpsi constant (both fitted)            = 2.1 baseline
  C1   L per distance bin (3), Lpsi constant
  C2   L per bin (3), Lpsi per bin (3)
Selection: pooled held-out NLL per observation; simplest within 0.01 nat/obs of the best.
Sensitivity (reported, not selected): mid-bin nugget 0 vs 0.072; far-variance knots 0, 1.5, 3, 6, 9 m; white (phi = 0).
Limitation recorded: sweep yaw correlation turns negative (60 deg -0.18..-0.28, 90 deg -0.55..-0.65); a first-order GM cannot
represent it (it only matters for non-adjacent revisits).
Freeze: the selected model fitted on all six N routes -> results/STAGE2_FROZEN_PARAMS.json, with the per-packet phi and
kappa = (1+phi)/(1-phi) distribution on N (no cap; the v1 phi_max / floor apply in stage 3).
Outputs: results/STAGE2_CORR.json, results/STAGE2_FROZEN_PARAMS.json. Never overwrites.
"""
import json, time, hashlib
import numpy as np, pandas as pd
from scipy.optimize import minimize
from numba import njit
from common import *
import mu_sweep as MS

EDG = np.array([0, 3, 6, 10.]); FLOOR = 1e-6; MARGIN = 0.01; NUG0 = np.array([0., 0.072, 0.])
KN1 = np.array([0, 1.5, 3, 6, 10.]); KN9 = np.array([0, 1.5, 3, 6, 9.])
R = pd.read_csv(OUT + "/stage2/N_RESIDUALS.csv.gz")
dup = (R.ds < 1e-9) & (R.dpsi.abs() < 1e-9) & (R.groupby("route").cumcount() > 0)
R = R[~dup].reset_index(drop=True); R["bin"] = np.clip(np.searchsorted(EDG, R.rho, side="right") - 1, 0, 2); ROUTES = sorted(R.route.unique())

# --- sweep Lpsi (10-30 deg, pooled over bins, and per bin)
SW = MS.SW; mu_loso, _ = MS.krige_s(SW[["x_eval", "y_eval", "psi"]].to_numpy(), exclude_pos=SW.pos.to_numpy()); SW = SW.assign(r=SW.e_s - mu_loso)
def yaw_corr(d, ks=(1, 2, 3, 6, 9)):
    piv = d.pivot_table(index="pos", columns="yaw_deg", values="r"); y = sorted(piv.columns); out = {}
    for k in ks:
        a = np.concatenate([piv[y[i]].values for i in range(len(y))]); c = np.concatenate([piv[y[(i + k) % len(y)]].values for i in range(len(y))])
        out[10 * k] = float(np.corrcoef(a, c)[0, 1])
    return out
def fit_lpsi(c):
    x = np.radians([10., 20., 30.]); y = np.log([c[10], c[20], c[30]]); return float(np.sum(x * x) / -np.sum(x * y))   # ln rho = -x/L, LS through 0
SWC = {str(b): yaw_corr(SW[SW.b == b]) for b in range(3)}; SWC["pooled"] = yaw_corr(SW)
LPSI_SWEEP = fit_lpsi(SWC["pooled"]); LPSI_SWEEP_BIN = [fit_lpsi(SWC[str(b)]) for b in range(3)]


@njit(cache=True)
def kf_nll(e, s2, f, ds, dp, Lr, Lpr, starts):
    out = np.empty(len(e)); m = 0.; P = 1.
    for k in range(len(e)):
        if starts[k]:
            m = 0.; P = 1.
        else:
            phi = np.exp(-abs(ds[k]) / Lr[k] - abs(dp[k]) / Lpr[k]); m = phi * m; P = phi * phi * P + (1. - phi * phi)
        c = np.sqrt(s2[k] * (1. - f[k])); r = s2[k] * (f[k] + 1e-6)
        S = c * c * P + r; v = e[k] - c * m
        out[k] = 0.5 * (np.log(2 * np.pi * S) + v * v / S)
        K = P * c / S; m = m + K * v; P = (1. - K * c) * P
    return out


def spline(rho, kn):
    r = np.clip(rho, kn[0], kn[-1]); j = np.clip(np.searchsorted(kn, r, side="right") - 1, 0, len(kn) - 2); t = (r - kn[j]) / (kn[j + 1] - kn[j])
    return lambda th: (1 - t) * th[j] + t * th[j + 1]


NCORR = dict(C0s=1, C0=2, C1=4, C2=6); ORDER = ("C0s", "C0", "C1", "C2")


def unpack(cm, x, b):
    """correlation parameter vector (log) -> per-row L, Lpsi"""
    if cm == "C0s": return np.full(len(b), np.exp(x[0])), np.full(len(b), LPSI_SWEEP)
    if cm == "C0": return np.full(len(b), np.exp(x[0])), np.full(len(b), np.exp(x[1]))
    if cm == "C1": return np.exp(x[:3])[b], np.full(len(b), np.exp(x[3]))
    return np.exp(x[:3])[b], np.exp(x[3:6])[b]


def corr_init(cm, L0, Lp0):
    return dict(C0s=[np.log(L0)], C0=[np.log(L0), np.log(Lp0)], C1=[np.log(L0)] * 3 + [np.log(Lp0)], C2=[np.log(L0)] * 3 + [np.log(Lp0)] * 3)[cm]


def corr_bounds(cm):
    bl, bp = (np.log(5e-3), np.log(50)), (np.log(np.radians(.5)), np.log(60))
    return dict(C0s=[bl], C0=[bl, bp], C1=[bl] * 3 + [bp], C2=[bl] * 3 + [bp] * 3)[cm]


def prep(d, nug):
    st = (d.route != d.route.shift()).to_numpy().astype(np.int64); b = d.bin.to_numpy()
    return d.eps_s.to_numpy(), nug[b], d.ds.to_numpy(), d.dpsi.to_numpy(), st, b, d.rho.to_numpy()


def fit(cm, d, nug=NUG0, kn=KN1, white=False):
    e, f, ds, dp, st, b, rho = prep(d, nug); lv = spline(rho, kn); nv = len(kn); nc = NCORR[cm]
    if white: f = np.ones_like(f) - 1e-6
    def obj(x):
        L, Lp = unpack(cm, x[nv:], b); return kf_nll(e, np.exp(lv(x[:nv])), f, ds, dp, L, Lp, st).mean()
    v0 = np.interp(kn, [1.5, 4.5, 8], np.log([d.eps_s[d.bin == k].var() for k in range(3)]))
    best = None
    for L0, Lp0 in ((0.13, np.radians(20)), (0.4, np.radians(40)), (0.06, np.radians(10))):
        r = minimize(obj, np.r_[v0, corr_init(cm, L0, Lp0)], method="L-BFGS-B", bounds=[(-20, 2)] * nv + corr_bounds(cm))
        if best is None or r.fun < best.fun: best = r
    x = best.x; L, Lp = unpack(cm, x[nv:], np.arange(3))
    return dict(theta=x[:nv].tolist(), corr_x=x[nv:].tolist(), L_m_by_bin=L.tolist(), Lpsi_deg_by_bin=np.degrees(Lp).tolist(), train_nll=float(best.fun), converged=bool(best.success))


def heldout(cm, prm, d, nug=NUG0, kn=KN1, white=False):
    e, f, ds, dp, st, b, rho = prep(d, nug); s2 = np.exp(spline(rho, kn)(np.array(prm["theta"]))); L, Lp = unpack(cm, np.array(prm["corr_x"]), b)
    if white: f = np.ones_like(f) - 1e-6
    nll = kf_nll(e, s2, f, ds, dp, L, Lp, st)
    return dict(n=len(e), nll_sum=float(nll.sum()), nll_per_obs=float(nll.mean()), var_ratio=float(np.mean(e ** 2 / s2)),
                var_ratio_by_bin={str(k): float(np.mean(e[b == k] ** 2 / s2[b == k])) if (b == k).any() else None for k in range(3)})


def loro(cm, **kw):
    F = {}
    for ho in ROUTES:
        prm = fit(cm, R[R.route != ho].reset_index(drop=True), **kw); F[ho] = dict(params=prm, heldout=heldout(cm, prm, R[R.route == ho].reset_index(drop=True), **kw))
    n = sum(F[r]["heldout"]["n"] for r in ROUTES)
    return dict(folds=F, pooled_nll_per_obs=sum(F[r]["heldout"]["nll_sum"] for r in ROUTES) / n,
                ratio_by_route={r: F[r]["heldout"]["var_ratio"] for r in ROUTES},
                routes_ratio_out_of_range=[r for r in ROUTES if not 0.5 <= F[r]["heldout"]["var_ratio"] <= 2],
                far_ratio_by_route={r: F[r]["heldout"]["var_ratio_by_bin"]["2"] for r in ROUTES})


t0 = time.time()
out = dict(note=__doc__, n_rows=len(R), sweep_yaw_corr=SWC, Lpsi_sweep_deg=float(np.degrees(LPSI_SWEEP)), Lpsi_sweep_deg_by_bin=np.degrees(LPSI_SWEEP_BIN).tolist(), candidates={})
print("sweep Lpsi (deg) pooled", round(np.degrees(LPSI_SWEEP), 1), "by bin", np.round(np.degrees(LPSI_SWEEP_BIN), 1))
for cm in ORDER:
    out["candidates"][cm] = loro(cm); c = out["candidates"][cm]
    print(cm, "pooled", round(c["pooled_nll_per_obs"], 4), "L", {r: np.round(c["folds"][r]["params"]["L_m_by_bin"], 3).tolist() for r in ("N1", "N5")},
          "Lpsi", {r: np.round(c["folds"][r]["params"]["Lpsi_deg_by_bin"], 1).tolist() for r in ("N1", "N5")}, "out", c["routes_ratio_out_of_range"], flush=True)
C = out["candidates"]; best = min(C[m]["pooled_nll_per_obs"] for m in ORDER); chosen = next(m for m in ORDER if C[m]["pooled_nll_per_obs"] <= best + MARGIN)
out["selection"] = dict(rule=f"simplest within {MARGIN} nat/obs of the best pooled held-out NLL", best_nll=best, chosen=chosen,
                        delta_vs_best={m: C[m]["pooled_nll_per_obs"] - best for m in ORDER})
sens = {}
sens["nugget_mid_0"] = loro(chosen, nug=np.array([0., 0., 0.]))
sens["far_knots_0_1.5_3_6_9"] = loro(chosen, kn=KN9)
sens["white"] = loro(chosen, white=True)
out["sensitivity"] = {k: dict(pooled_nll_per_obs=v["pooled_nll_per_obs"], delta_vs_chosen=v["pooled_nll_per_obs"] - C[chosen]["pooled_nll_per_obs"],
                              routes_ratio_out_of_range=v["routes_ratio_out_of_range"], far_ratio_by_route=v["far_ratio_by_route"]) for k, v in sens.items()}
for k, v in out["sensitivity"].items(): print("sens", k, round(v["delta_vs_chosen"], 4), v["routes_ratio_out_of_range"])
print("selection", out["selection"])
# freeze on all six routes
prm = fit(chosen, R); e, f, ds, dp, st, b, rho = prep(R, NUG0); L, Lp = unpack(chosen, np.array(prm["corr_x"]), b)
phi = np.where(st == 1, np.nan, np.exp(-np.abs(ds) / L - np.abs(dp) / Lp)); kap = (1 + phi) / (1 - phi)
q = lambda a: {p: float(np.nanpercentile(a, p)) for p in (5, 25, 50, 75, 95)}
frozen = dict(stage="2.2 freeze", chosen=chosen, variance_model="M1", knots_m=KN1.tolist(), log_sigma2_at_knots=prm["theta"],
              sigma_at_knots=np.sqrt(np.exp(prm["theta"])).tolist(), L_m_by_bin=prm["L_m_by_bin"], Lpsi_deg_by_bin=prm["Lpsi_deg_by_bin"],
              nugget_by_bin=NUG0.tolist(), bins_m=EDG.tolist(), floor=FLOOR, train_nll_per_obs=prm["train_nll"], converged=prm["converged"],
              phi_quantiles_by_bin={str(k): q(phi[b == k]) for k in range(3)}, kappa_quantiles_by_bin={str(k): q(kap[b == k]) for k in range(3)},
              phi_quantiles_moving={str(k): q(phi[(b == k) & (ds > 1e-6)]) for k in range(3)}, phi_quantiles_rotating={str(k): q(phi[(b == k) & (ds < 1e-6)]) for k in range(3)},
              residual_table_sha256=hashlib.sha256(open(OUT + "/stage2/N_RESIDUALS.csv.gz", "rb").read()).hexdigest(),
              note="phi/kappa uncapped; stage 3 applies the v1 phi_max cap and floor. Variance knot at 10 m is extrapolation (rho <= 8.8 m on N).")
out["frozen"] = frozen; out["wall_s"] = time.time() - t0
with open(OUT + "/STAGE2_CORR.json", "x") as fh: json.dump(out, fh, indent=1)
with open(OUT + "/STAGE2_FROZEN_PARAMS.json", "x") as fh: json.dump(frozen, fh, indent=1)
print("frozen", {k: frozen[k] for k in ("chosen", "sigma_at_knots", "L_m_by_bin", "Lpsi_deg_by_bin")})
print("kappa", frozen["kappa_quantiles_by_bin"]); print("phi moving", frozen["phi_quantiles_moving"]); print("phi rotating", frozen["phi_quantiles_rotating"])
