"""S-all fit: U1A structure with the 200-station (dense kriging) means; every variance and length refitted on the residual
against those means. Output results/STAGES_ALL_MODEL.json (never overwritten), in the layout fgu.UProv reads.

  mean      mu_s, mu_r = mu_sweep_tiefix.krige_s (all 200 sweep stations; N poses are not sweep stations, no leakage)
  sigma_r   per LORO fold, training routes, eps_r = range - h_FFD,r(truth) - mu_r, RMS in rho bins [0,1.5,3,6,inf)
  sigma_s   per fold, log variance piecewise linear in elevation (knots of STAGEU_MODEL), Gaussian ML on eps_s
  sigma_b   range spatial bias, per fold: w2 (the long rho-space share fitted on the training routes, below) x median sigma_r^2 of
            the training packets. (The 200-station leave-one-station-out RMS of the station-mean e_r is kept for the record only:
            removing one station measures interpolation over a 0.45 m gap, not the residual at N poses with every station present.)
  L2        per fold, training routes: correlation of standardized eps_r for pairs > 0.4 m apart along the path, binned by
            |d rho|, fit w1 exp(-x/L1) + w2 exp(-x/L2) (as stageU1_fit); the short rho term is not used (w1 := 0)
  L_r       per fold: lag correlation c(l), l = 1..20, of standardized eps_r with the b share removed,
            c_w = (c - w2) / (1 - w2); integral scale
            kappa = 1 + 2 sum c_w(l)+ up to the first negative lag; phi = (kappa-1)/(kappa+1); L = -d1 / ln phi, d1 = median moving step
  L_s0      per fold: the same on standardized eps_s, with the step scaled by the median g(rho) (phi_s = exp(-d g(rho) / L_s0))
  sigma_a0  output floor: SE of the mean of the leave-one-station-out heading-equivalent bias over the 200 stations
"""
import json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from scipy.optimize import least_squares, minimize
from common import *
import mu_sweep_tiefix as MS

t0 = time.time(); e = env(); m, sp = e["model"], e["spec"]; AN = np.array(sp["anchor"], float); DZ = AN[2] - 0.45
U = json.load(open(OUT + "/STAGEU_MODEL.json")); EKN = np.asarray(U["folds"]["N1"]["elev_knots_deg"]); ROUTES = ["N1", "N2", "N3", "N4", "N5", "N6"]
RB4 = [0, 1.5, 3, 6, 99]; wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi

# ---- station LOSO (range bias, heading-equivalent bias)
SW = MS.SW.copy(); poss = list(SW.pos.unique()); q = SW[["x_eval", "y_eval", "psi"]].to_numpy()
mr_loso = MS.krige_s(q, lab="e_r", exclude_pos=SW.pos.to_numpy())[0]; ms_loso = MS.krige_s(q, exclude_pos=SW.pos.to_numpy())[0]
SW["rr"] = SW.e_r - mr_loso; SW["rs"] = SW.e_s - ms_loso
_, H = m.batch(np.c_[SW.x_eval, SW.y_eval, SW.psi, np.zeros(len(SW))], sp); SW["dh"] = H[:, 1, 2]
st = SW.groupby("pos").agg(rr=("rr", "mean")); sigma_b = float(np.sqrt(np.mean(st.rr ** 2)))
dchi = np.array([float(np.sum(g.rs * g.dh) / np.sum(g.dh ** 2)) for _, g in SW.groupby("pos")]); sa0 = float(dchi.std(ddof=1) / math.sqrt(len(dchi)))

# ---- N residuals against the dense means
B = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball"; o = pd.read_csv(B + "/OBSERVATION_FEATURES.csv.gz")
HF = pd.read_csv(OUT + "/corr_check/N_HFFD.csv.gz"); R = {}
for rt in ROUTES:
    g = o[o.route == rt].sort_values("pose_id"); h = HF[HF.route == rt].set_index("pose_id").loc[g.pose_id]
    X = g[["x_eval", "y_eval", "yaw_eval_rad"]].to_numpy(); rho = np.hypot(X[:, 0] - AN[0], X[:, 1] - AN[1])
    mr = MS.krige_s(X, lab="e_r")[0]; ms = MS.krige_s(X)[0]
    R[rt] = dict(rho=rho, el=np.degrees(np.arctan2(DZ, rho)), er=g.range_m.to_numpy() - h.h_r.to_numpy() - mr, es=g.s_fp.to_numpy() - h.h_s.to_numpy() - ms,
                 path=np.r_[0, np.cumsum(np.hypot(*np.diff(X[:, :2], axis=0).T))], ds=np.r_[0, np.hypot(*np.diff(X[:, :2], axis=0).T)])
    print("residual", rt, round(time.time() - t0), flush=True)


def espline(el, th):
    return np.interp(el, EKN[::-1], th[::-1])


def fit_sig_s(el, y):
    f = lambda th: np.mean(espline(el, th) + y ** 2 / np.exp(espline(el, th)))
    return minimize(f, np.full(5, np.log(np.var(y))), method="L-BFGS-B", bounds=[(-25, 2)] * 5).x


def lagcorr(us, L=20):
    c = []
    for l in range(1, L + 1):
        a = np.concatenate([u[l:] * u[:-l] for u in us]); b = np.concatenate([(u[l:] ** 2 + u[:-l] ** 2) / 2 for u in us]); c.append(a.sum() / b.sum())
    return np.array(c)


def L_from(c, d1):
    k = next((i for i, v in enumerate(c) if v < 0), len(c)); kap = 1 + 2 * np.sum(np.maximum(c[:k], 0)); ph = (kap - 1) / (kap + 1)
    return float(-d1 / np.log(ph)) if ph > 0 else 1e-3, float(kap)


folds = {}; EDG = np.array([0, .01, .02, .05, .1, .2, .4, .8, 1.6, 3.2])
for ho in ROUTES:
    tr = [r for r in ROUTES if r != ho]; rho = np.concatenate([R[r]["rho"] for r in tr]); er = np.concatenate([R[r]["er"] for r in tr]); es = np.concatenate([R[r]["es"] for r in tr])
    sr4 = [float(np.sqrt(np.mean(er[(rho >= a) & (rho < b)] ** 2))) for a, b in zip(RB4[:-1], RB4[1:])]; th = fit_sig_s(np.concatenate([R[r]["el"] for r in tr]), es)
    srf = lambda rr: np.asarray(sr4)[np.clip(np.searchsorted(RB4, rr, side="right") - 1, 0, 3)]; ssf = lambda d: np.sqrt(np.exp(espline(d["el"], th)))
    ur = [R[r]["er"] / srf(R[r]["rho"]) for r in tr]; us = [R[r]["es"] / ssf(R[r]) for r in tr]
    num = np.zeros(len(EDG) - 1); den = np.zeros_like(num)                                  # L2 (rho space) from pairs > 0.4 m apart
    for r, u in zip(tr, ur):
        i, j = np.triu_indices(len(u), 1); k = ((j - i) <= 300) & ((R[r]["path"][j] - R[r]["path"][i]) > .4); i, j = i[k], j[k]
        b = np.digitize(np.abs(R[r]["rho"][j] - R[r]["rho"][i]), EDG) - 1; ok = (b >= 0) & (b < len(num)); np.add.at(num, b[ok], (u[i] * u[j])[ok]); np.add.at(den, b[ok], ((u[i] ** 2 + u[j] ** 2) / 2)[ok])
    c = num / den; mid = (EDG[:-1] + EDG[1:]) / 2
    f = least_squares(lambda p: p[0] * np.exp(-mid / np.exp(p[1])) + p[2] * np.exp(-mid / np.exp(p[3])) - c, [.3, np.log(.05), .1, np.log(1.5)],
                      bounds=([0, np.log(.005), 0, np.log(.2)], [1, np.log(.2), 1, np.log(20)]))
    w2 = float(f.x[2]); sb2 = w2 * float(np.median(srf(rho) ** 2))
    cr = lagcorr(ur); cw = (cr - w2) / (1 - w2); cs = lagcorr(us)
    d1 = float(np.median(np.concatenate([R[r]["ds"][R[r]["ds"] > 1e-3] for r in tr]))); gm = float(np.median(rho / np.sqrt(rho ** 2 + DZ ** 2)))
    Lr, kr = L_from(cw, d1); Ls, ks = L_from(cs, d1 * gm)
    folds[ho] = dict(sigma_r_4bin=sr4, sigma_r_3bin=sr4[1:], elev_knots_deg=EKN.tolist(), log_sigma2_s_at_elev_knots=th.tolist(),
                     L_r=dict(L=Lr, kappa=kr, c=cr.tolist(), c_w=cw.tolist()), L_s0_scaled=dict(L=Ls, kappa=ks, c=cs.tolist()), L_s_const=dict(L=Ls),
                     rbias=dict(w1=0., L1=1., L2=float(np.exp(f.x[3])), w2_fit=w2, sigma_b=float(math.sqrt(sb2)), c_rho=c.tolist()))
    print(ho, "sig_r", np.round(sr4, 4), "sig_s knots", np.round(np.sqrt(np.exp(th)), 4), "L_r %.3f (k %.1f) L_s0 %.3f (k %.1f) L2 %.2f w2 %.2f" % (Lr, kr, Ls, ks, folds[ho]["rbias"]["L2"], f.x[2]), flush=True)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out = dict(note=__doc__, mean="krig", dz=float(DZ), anchor=AN.tolist(), mu_table=U["mu_table"], power_baseline=U["power_baseline"],
           sigma_alpha0=dict(rad=sa0, deg=math.degrees(sa0)), station_loso_record=dict(sigma_b_loso=sigma_b, n_stations=len(st)), folds=folds,
           manifest=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_s=time.time() - t0,
                         sha256={p.split("/")[-1]: sha(p) for p in [__file__, OUT + "/STAGEU_MODEL.json", OUT + "/corr_check/N_HFFD.csv.gz", MS._base.D + "/SWEEP_FEATURES.csv.gz"]}))
with open(OUT + "/STAGES_ALL_MODEL.json", "x") as fh: json.dump(out, fh, indent=1)
print("sigma_b per fold", {k: round(v["rbias"]["sigma_b"], 4) for k, v in folds.items()}, "| LOSO record %.4f m, sigma_alpha0 %.3f deg" % (sigma_b, math.degrees(sa0)))
