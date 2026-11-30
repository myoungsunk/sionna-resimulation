"""Stage U fit: parameters of the S1 structure U0 (Fable reply 3) for every N1-N6 LORO fold.

Environment-level parts come from K = 10 sweep stations only (the "few stations" a real survey can afford):
  stations: on the y = 0 line, horizontal distance rho closest to linspace(0.4, 8.6, 10), alternating sides of the anchor.
  mu_s(rho, psi') = a0(rho) + a2(rho) cos 2psi' + b2(rho) sin 2psi'; per-station least squares over the 36 yaws, then
      linear interpolation in rho between stations (clamped). psi' is chosen between psi (world) and psi - bearing(anchor->tag)
      by held-out explained variance on the other 190 sweep stations (sweep only, N not used).
  mu_r(rho) = per-station mean of e_r over yaws, interpolated in rho.
  LOS power baseline: log_fp_power = c0 + c1 log10(range) fitted on the K stations; dP = log_fp_power - baseline;
      sigma_dP (LOS) from the same fit.
  sigma_alpha0 = standard error of the mean station heading-equivalent bias dchi over the K stations,
      dchi = sum(e_s dh_s/dpsi) / sum(dh_s/dpsi^2) per station (FFD Jacobian).
Route-level parts (training routes of each LORO fold, truth used only on training routes):
  sigma_r(rho): LOS variance of eps_r = range - h_r(truth) - mu_r(rho) in bins [0,1.5), [1.5,3), [3,6), [6,inf); also the 3-bin
      version ([0,3) merged) for U-near.
  sigma_s,geo(elev): log sigma^2 piecewise linear in elevation, knots at the elevations of rho = 0, 1.5, 3, 6, 10 m
      (90, 55.7, 36.3, 20.1, 12.4 deg), fitted to eps_s = s - h_s(truth) - mu_s by Gaussian ML (white; correlation enters via kappa).
  c(q), q = early8: quintile bins of q on the training routes, ratio mean(eps_s^2 / sigma_geo^2) per bin, pooled-adjacent-
      violators to a non-increasing function, c = sqrt(ratio) linear between bin centres, normalized to mean c^2 = 1.
  L_r, L_s0 (truth-free): odometry-difference variogram on the training routes (posterior of the frozen T1E run, B0 seed 10),
      gamma(lag) = 0.5 E[(dz - dh_odom)^2], lags 1..10, 15, 20. DEVIATION from the Fable spec (exponential fit of L): the
      correlation is multi-scale (lag-1 0.52 but lag-2 0.33 for range), and a single exponential fit gives L_r ~ 0.03 m
      (kappa ~ 1.6), far below the information loss implied by the lags. Because the E method only needs the long-run
      variance inflation, L is set by the integral scale: rho(k) = 1 - gamma(k)/sill, sill = mean(gamma(15), gamma(20)),
      kappa_eff = 1 + 2 sum_{k=1..10} max(rho(k), 0); increments are standardized by the fold's distance model,
      (dz - dh) / sqrt((sigma^2(rho_k) + sigma^2(rho_{k-l})) / 2), so that heavy-tailed far segments do not dominate the pooled
      variogram (sigma_r 4-bin for range, sigma_s,geo for s; both fitted on the training routes); phi = (kappa_eff-1)/(kappa_eff+1) at the median per-packet step d1;
      L = -d1 / ln(phi). For s the step is scaled by g(rho) = rho / sqrt(rho^2 + dz^2) (geometric form L_s(rho) = L_s0 / g);
      the unscaled version gives the constant L_s for U-near. The exponential-fit values are kept for the record.
Output: results/STAGEU_MODEL.json. Never overwrites.
"""
import json, math, time
import numpy as np, pandas as pd
from scipy.optimize import least_squares
from common import *
import fgx, mu_sweep_tiefix as MS

t0 = time.time(); e = env(); m, sp = e["model"], e["spec"]; AN = np.array(sp["anchor"], float); DZ = AN[2] - 0.45
B = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball"
ROUTES = ["N1", "N2", "N3", "N4", "N5", "N6"]; K = 10
RBIN4 = [0, 1.5, 3, 6, 99]; RBIN3 = [0, 3, 6, 99]
EKN = np.degrees(np.arctan2(DZ, np.array([1e-9, 1.5, 3, 6, 10])))          # elevation knots, descending
out = dict(note=__doc__, K=K, anchor=AN.tolist(), dz=DZ)

# ---------------- K stations
SW = MS.SW.copy(); h, H = m.batch(np.c_[SW.x_eval, SW.y_eval, SW.psi, np.zeros(len(SW))], sp); SW["dh"] = H[:, 1, 2]
SW["bear"] = np.arctan2(SW.y_eval - AN[1], SW.x_eval - AN[0])
st = SW[np.isclose(SW.y_eval, 0.)].groupby("pos").agg(x=("x_eval", "first"), rho=("rho", "first")).reset_index()
chosen = []
for i, r_ in enumerate(np.linspace(0.4, 8.6, K)):
    side = st[(st.x < AN[0]) if i % 2 == 0 else (st.x > AN[0])]
    c = side.iloc[(side.rho - r_).abs().argsort()].pos
    c = [p for p in c if p not in chosen]; chosen.append(c[0])
KS = SW[SW.pos.isin(chosen)]; OTHER = SW[~SW.pos.isin(chosen)]
out["stations"] = [dict(pos=p, rho=float(SW[SW.pos == p].rho.iloc[0])) for p in chosen]


def harm_coef(g, mode):
    p = g.psi.to_numpy() - (g.bear.to_numpy() if mode == "rel" else 0.)
    A = np.c_[np.ones(len(g)), np.cos(2 * p), np.sin(2 * p)]; return np.linalg.lstsq(A, g.e_s.to_numpy(), rcond=None)[0]


def table(mode):
    rows = sorted(((float(g.rho.iloc[0]), *harm_coef(g, mode), float(g.e_r.mean())) for _, g in KS.groupby("pos")))
    return np.array(rows)                                            # columns rho, a0, a2, b2, mu_r


def mu_from_table(tab, rho, psi, bear, mode):
    a0, a2, b2, mr = (np.interp(rho, tab[:, 0], tab[:, j]) for j in (1, 2, 3, 4))
    p = psi - (bear if mode == "rel" else 0.)
    return a0 + a2 * np.cos(2 * p) + b2 * np.sin(2 * p), mr


sel = {}
for mode in ("world", "rel"):
    tab = table(mode); ms_, _ = mu_from_table(tab, OTHER.rho.to_numpy(), OTHER.psi.to_numpy(), OTHER.bear.to_numpy(), mode)
    y = OTHER.e_s.to_numpy(); b = OTHER.b.to_numpy()
    sel[mode] = dict(explained_total=float(1 - np.mean((y - ms_) ** 2) / np.mean((y - y.mean()) ** 2)),
                     explained_by_bin={str(k): float(1 - np.mean((y[b == k] - ms_[b == k]) ** 2) / np.var(y[b == k])) for k in range(3)})
MODE = max(sel, key=lambda k: sel[k]["explained_total"]); TAB = table(MODE)
yr = OTHER.e_r.to_numpy(); _, mr_ = mu_from_table(TAB, OTHER.rho.to_numpy(), OTHER.psi.to_numpy(), OTHER.bear.to_numpy(), MODE)
out["psi_prime"] = dict(choice=MODE, heldout_190_stations=sel, mu_r_explained=float(1 - np.mean((yr - mr_) ** 2) / np.var(yr)),
                        kriging_200_LOSO_reference=[0.66, 0.42, 0.41])
out["mu_table"] = dict(columns=["rho", "a0", "a2", "b2", "mu_r"], rows=TAB.tolist())
# LOS power baseline on K stations
A = np.c_[np.ones(len(KS)), np.log10(KS.range_m)]; cP, *_ = np.linalg.lstsq(A, KS.log_fp_power, rcond=None); rP = KS.log_fp_power - A @ cP
out["power_baseline"] = dict(c0=float(cP[0]), c1=float(cP[1]), sigma_dP_LOS=float(rP.std()), units="log10 power; 6 dB = 0.6")
# sigma_alpha0
dchi = np.array([float(np.sum(g.e_s * g.dh) / np.sum(g.dh ** 2)) for _, g in KS.groupby("pos")])
out["sigma_alpha0"] = dict(rad=float(dchi.std(ddof=1) / math.sqrt(K)), deg=float(math.degrees(dchi.std(ddof=1) / math.sqrt(K))),
                           station_dchi_deg=np.degrees(dchi).tolist(), mean_dchi_deg=float(np.degrees(dchi.mean())))

# ---------------- N residuals with the K-station means
o = pd.read_csv(B + "/OBSERVATION_FEATURES.csv.gz"); rows = []
for rt, g in o.groupby("route"):
    g = g.sort_values("pose_id").reset_index(drop=True); X = g[["x_eval", "y_eval", "yaw_eval_rad"]].to_numpy()
    hh, _ = m.batch(np.c_[X, np.zeros(len(X))], sp); rho = np.hypot(X[:, 0] - AN[0], X[:, 1] - AN[1]); bear = np.arctan2(X[:, 1] - AN[1], X[:, 0] - AN[0])
    ms_, mr_ = mu_from_table(TAB, rho, X[:, 2], bear, MODE)
    rows.append(pd.DataFrame(dict(route=rt, pose_id=g.pose_id, rho=rho, elev=np.degrees(np.arctan2(DZ, rho)), q=g.early8, logP=g.log_fp_power, range_m=g.range_m,
                                  eps_r=g.range_m - hh[:, 0] - mr_, eps_s=g.s_fp - hh[:, 1] - ms_)))
NR = pd.concat(rows, ignore_index=True)
dP = NR.logP - (cP[0] + cP[1] * np.log10(NR.range_m)); out["N_dP_false_alarm_6dB"] = {rt: float(np.mean(dP[NR.route == rt] < -0.6)) for rt in ROUTES}


def elev_spline(el, th):
    kn = EKN[::-1]; t_ = th[::-1]                                         # ascending elevation
    return np.interp(el, kn, t_)


def _ml(el, y, v0):
    from scipy.optimize import minimize
    f = lambda th: np.mean(elev_spline(el, th) + y ** 2 / np.exp(elev_spline(el, th)))
    return minimize(f, v0, method="L-BFGS-B", bounds=[(-25, 2)] * len(v0)).x


def pav_nonincreasing(v, w):
    v = list(v); w = list(w); blocks = [[i] for i in range(len(v))]; vals = v[:]; ws = w[:]
    i = 0
    while i < len(vals) - 1:
        if vals[i] < vals[i + 1]:
            nv = (vals[i] * ws[i] + vals[i + 1] * ws[i + 1]) / (ws[i] + ws[i + 1]); vals[i:i + 2] = [nv]; ws[i:i + 2] = [ws[i] + ws[i + 1]]; blocks[i:i + 2] = [blocks[i] + blocks[i + 1]]
            i = max(i - 1, 0)
        else: i += 1
    outv = np.empty(len(v))
    for bl, val in zip(blocks, vals): outv[bl] = val
    return outv


def variogram_L(groups, ch, scaled, sigfun=None):
    """odometry-difference variogram (truth-free) pooled over the given routes; integral-scale L (m, or m of range change if scaled)"""
    lags = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 20]; num = {l: [] for l in lags}; dist = {l: [] for l in lags}
    for rt in groups:
        V = VAR[rt][ch]
        for l in lags:
            w = 1. if sigfun is None else 0.5 * (sigfun(V[l]["rho0"]) + sigfun(V[l]["rho1"]))
            num[l].append(V[l]["d2"] / w); dist[l].append(V[l]["dscaled" if scaled else "d"])
    gam = np.array([0.5 * np.mean(np.concatenate(num[l])) for l in lags]); d = np.array([np.median(np.concatenate(dist[l])) for l in lags])
    sill = float(np.mean(gam[-2:])); rho_k = 1 - gam[:10] / sill; kap = float(1 + 2 * np.sum(np.maximum(rho_k, 0)))
    phi = (kap - 1) / (kap + 1); L = float(-d[0] / np.log(phi))
    r = least_squares(lambda p: (np.exp(p[0]) * (1 - np.exp(-d[:10] / np.exp(p[1]))) - gam[:10]) / gam[:10], [np.log(gam[9]), np.log(0.1)])
    return dict(L=L, kappa_eff=kap, phi_at_step=float(phi), step=float(d[0]), sill=sill, rho_k=rho_k.tolist(), lag_dist=d.tolist(), gamma=gam.tolist(),
                exp_fit_L=float(np.exp(r.x[1])))


# per-route odometry-difference data (online posterior of the frozen T1E, B0 seed 10), for each channel
C = json.load(open(OUT + "/STAGE2_CORR.json")); RM = json.load(open(OUT + "/STAGE3_RANGE_MODEL.json")); VAR = {}
for rt in ROUTES:
    prm = C["candidates"]["C0s"]["folds"][rt]["params"]; fr = dict(theta=prm["theta"], L_m=prm["L_m_by_bin"][0], Lpsi_deg=prm["Lpsi_deg_by_bin"][0])
    pk = dict(np.load(str(FGV1 / f"packets_n/B0/seed10/{rt}_partial.npz"))); T = np.load(str(FGV1 / f"packets_n/truth/{rt}.npz"))["truth"]
    Xh = fgx.ekf(pk, ffd_h, fgx.MeasModel(dict(var="fit", corr="E"), fr, RM, use_mu=True), .015, AN, "rtm")["x"]
    VAR[rt] = {"r": {}, "s": {}}; z = pk["z"]
    mov = np.r_[False, np.abs(pk["ds"][1:]) > 1e-6]
    for l in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 20):
        ks = np.array([k for k in range(l, len(z)) if mov[k - l + 1:k + 1].all()]); DR = []
        for k in ks:
            x = Xh[k - l].copy()
            for j in range(k - l + 1, k + 1): x = fgx.transition(x, float(pk["ds"][j]), float(pk["gy"][j]), "rtm")[0]
            DR.append(x)
        DR = np.array(DR); hD, _ = m.batch(np.c_[DR, np.zeros(len(DR))], sp); hS, _ = m.batch(np.c_[Xh[ks - l], np.zeros(len(ks))], sp)
        rho = np.hypot(Xh[ks - l, 0] - AN[0], Xh[ks - l, 1] - AN[1]); gg = rho / np.sqrt(rho ** 2 + DZ ** 2)
        d = np.array([np.sum(np.abs(pk["ds"][k - l + 1:k + 1])) for k in ks])
        for ci, ch in ((0, "r"), (1, "s")):
            rho_k = np.hypot(DR[:, 0] - AN[0], DR[:, 1] - AN[1])
            VAR[rt][ch][l] = dict(d2=((z[ks, ci] - z[ks - l, ci]) - (hD[:, ci] - hS[:, ci])) ** 2, d=d, dscaled=d * gg, rho0=rho, rho1=rho_k)
    print("variogram data", rt, flush=True)

folds = {}
for ho in ROUTES:
    tr = [r for r in ROUTES if r != ho]; D = NR[NR.route.isin(tr)]
    f = {}
    f["sigma_r_4bin"] = [float(np.sqrt(np.mean(D.eps_r[(D.rho >= a) & (D.rho < b)] ** 2))) for a, b in zip(RBIN4[:-1], RBIN4[1:])]
    f["sigma_r_3bin"] = [float(np.sqrt(np.mean(D.eps_r[(D.rho >= a) & (D.rho < b)] ** 2))) for a, b in zip(RBIN3[:-1], RBIN3[1:])]
    th = _ml(D.elev.to_numpy(), D.eps_s.to_numpy(), np.full(5, np.log(D.eps_s.var())))
    f["log_sigma2_s_at_elev_knots"] = th.tolist(); f["elev_knots_deg"] = EKN.tolist()
    s2 = np.exp(elev_spline(D.elev.to_numpy(), th)); ratio = D.eps_s.to_numpy() ** 2 / s2
    qe = np.quantile(D.q, [0, .2, .4, .6, .8, 1.]); qb = np.clip(np.searchsorted(qe, D.q, side="right") - 1, 0, 4)
    rb = np.array([ratio[qb == k].mean() for k in range(5)]); wb = np.array([(qb == k).sum() for k in range(5)]); rb = pav_nonincreasing(rb, wb)
    qc = np.array([D.q[qb == k].median() for k in range(5)])
    cq = np.sqrt(rb); norm = math.sqrt(np.mean(np.interp(D.q, qc, cq) ** 2)); f["c_q"] = dict(q_centres=qc.tolist(), c=(cq / norm).tolist(), feature="early8")
    sr4 = np.array(f["sigma_r_4bin"]); sig2_r = lambda r_: sr4[np.clip(np.searchsorted(RBIN4, r_, side="right") - 1, 0, 3)] ** 2
    sig2_s = lambda r_, th=th: np.exp(elev_spline(np.degrees(np.arctan2(DZ, r_)), th))
    f["L_r"] = variogram_L(tr, "r", False, sig2_r)
    f["L_s0_scaled"] = variogram_L(tr, "s", True, sig2_s)
    f["L_s_const"] = variogram_L(tr, "s", False, sig2_s)
    folds[ho] = f
out["folds"] = folds; out["wall_s"] = time.time() - t0
with open(OUT + "/STAGEU_MODEL.json", "x") as fh: json.dump(out, fh, indent=1)
print("psi' choice", MODE, {k: round(v["explained_total"], 3) for k, v in sel.items()}, "mu_r expl", round(out["psi_prime"]["mu_r_explained"], 3))
print("sigma_alpha0 deg", round(out["sigma_alpha0"]["deg"], 3), "station dchi", np.round(out["sigma_alpha0"]["station_dchi_deg"], 2))
print("power baseline", out["power_baseline"], "N false alarm", {k: round(v, 3) for k, v in out["N_dP_false_alarm_6dB"].items()})
for ho, f in folds.items():
    print(ho, "sig_r4", np.round(f["sigma_r_4bin"], 4), "sig_s knots", np.round(np.sqrt(np.exp(f["log_sigma2_s_at_elev_knots"])), 4), "c(q)", np.round(f["c_q"]["c"], 2),
          "L_r", round(f["L_r"]["L"], 3), "k_r", round(f["L_r"]["kappa_eff"], 2), "L_s0", round(f["L_s0_scaled"]["L"], 3), "k_s0", round(f["L_s0_scaled"]["kappa_eff"], 2),
          "L_s const", round(f["L_s_const"]["L"], 3), "k_s", round(f["L_s_const"]["kappa_eff"], 2), "rho_r(1..5)", np.round(f["L_r"]["rho_k"][:5], 2))
