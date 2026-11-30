"""VERIFY-HC-001 V5 (plan v2): H4 (does the static reference kernel predict the drive correlation of s?) and the model-fit check.
Runs without the FFD bundle (h at the N truth poses and at the dense-RT poses is precomputed). Output: results/stageV/V5.json, V5.md
(never overwritten; env STAGEV_V5_OUT overrides the folder).
Drive: u = (s - h_FFD(truth) - mu_K) / sigma_s,geo(fold), pairs with lag <= 300 on N1-N6; correlation = sum u_i u_j / sum (u_i^2 + u_j^2)/2.
  yaw axis: pairs with Euclidean distance < 0.05 m, binned by |d psi|;  position axis: pairs with |d psi| < 2 deg, binned by distance.
Static references (no time): sweep yaw-only (same station, 10 deg steps); sweep position-only (same yaw, different stations);
  dense RT (12 segments x 401 poses at 0.005 m) position-only (pairs inside a segment with |d psi| < 2 deg).
  95 % bands: bootstrap over stations (sweep) or segments (dense), 1000 draws.
Coverage: share of drive-populated position bins (n >= 200) in which the sweep has pairs. < 50 % -> the position axis uses dense RT.
Rule H4: the drive value lies inside the reference band in >= 70 % of the covered bins (yaw axis + position axis together).
Model-fit check (reported): drive correlation at lags 1..50 vs the correlation each arm implies, (1 - f) prod phi over the lag,
  S-E/S-Ad: phi = exp(-|ds| g(rho) / L_s0), S-Ag-S / S-Ag-L: exp(-|ds| / L_pos - |dpsi| / L_psi).
"""
import os, json, math, hashlib, datetime, platform
import numpy as np, pandas as pd
from common import I, OUT, FGV1
import mu_sweep_tiefix as MS

OD = os.environ.get("STAGEV_V5_OUT", OUT + "/stageV"); os.makedirs(OD, exist_ok=True); FJ = OD + "/V5.json"; assert not os.path.exists(FJ)
RNG = np.random.default_rng(20261130); wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi; ROUTES = ["N1", "N2", "N3", "N4", "N5", "N6"]
MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); TAB = np.array(MOD["mu_table"]["rows"]); AN = np.array(MOD["anchor"][:2]); DZ = float(MOD["dz"])
SL = json.load(open(OUT + "/STAGEV_S_LENGTHS.json")); F_WHITE = 0.05


def muK(rho, psi):
    a0, a2, b2 = (np.interp(rho, TAB[:, 0], TAB[:, j]) for j in (1, 2, 3)); return a0 + a2 * np.cos(2 * psi) + b2 * np.sin(2 * psi)


def sig(rho, f):
    return np.sqrt(np.exp(np.interp(np.degrees(np.arctan2(DZ, rho)), np.asarray(f["elev_knots_deg"])[::-1], np.asarray(f["log_sigma2_s_at_elev_knots"])[::-1])))


sig_mean = lambda rho: np.mean([sig(rho, MOD["folds"][r]) for r in ROUTES], 0)
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"; HF = OUT + "/corr_check/N_HFFD.csv.gz"
o = pd.read_csv(FEAT); H = pd.read_csv(HF); R = {}
for rt in ROUTES:
    g = o[o.route == rt].sort_values("pose_id"); h = H[H.route == rt].set_index("pose_id").loc[g.pose_id]
    x, y, psi = g.x_eval.to_numpy(), g.y_eval.to_numpy(), g.yaw_eval_rad.to_numpy(); rho = np.hypot(x - AN[0], y - AN[1])
    u = (g.s_fp.to_numpy() - h.h_s.to_numpy() - muK(rho, psi)) / sig(rho, MOD["folds"][rt])
    R[rt] = dict(x=x, y=y, psi=psi, rho=rho, u=u, ds=np.r_[0, np.hypot(np.diff(x), np.diff(y))], dps=np.r_[0, np.abs(wrap(np.diff(psi)))])
YE = [0, 5, 10, 20, 30, 45, 60, 90, 135, 181]; PE = [0, .01, .02, .05, .1, .15, .2, .3, .45, .6, .9, 1.5]


def drive_bins():
    yn = np.zeros(len(YE) - 1); yd = np.zeros_like(yn); yc = np.zeros_like(yn); pn = np.zeros(len(PE) - 1); pd_ = np.zeros_like(pn); pc = np.zeros_like(pn)
    for rt, d in R.items():
        i, j = np.triu_indices(len(d["u"]), 1); k = (j - i) <= 300; i, j = i[k], j[k]
        dist = np.hypot(d["x"][j] - d["x"][i], d["y"][j] - d["y"][i]); dp = np.degrees(np.abs(wrap(d["psi"][j] - d["psi"][i])))
        uu = d["u"][i] * d["u"][j]; vv = (d["u"][i] ** 2 + d["u"][j] ** 2) / 2
        m = dist < .05; b = np.digitize(dp[m], YE) - 1; ok = (b >= 0) & (b < len(yn)); np.add.at(yn, b[ok], uu[m][ok]); np.add.at(yd, b[ok], vv[m][ok]); np.add.at(yc, b[ok], 1)
        m = dp < 2; b = np.digitize(dist[m], PE) - 1; ok = (b >= 0) & (b < len(pn)); np.add.at(pn, b[ok], uu[m][ok]); np.add.at(pd_, b[ok], vv[m][ok]); np.add.at(pc, b[ok], 1)
    return yn / np.maximum(yd, 1e-300), yc.astype(int), pn / np.maximum(pd_, 1e-300), pc.astype(int)


dy, dyn, dp_, dpn = drive_bins()


def boot(groups, edges, B=1000):
    """groups: list of (values a, b, sep) per group; ratio estimator per bin, bootstrap over groups"""
    nb = len(edges) - 1; Sn = np.zeros((len(groups), nb)); Sd = np.zeros_like(Sn); Cn = np.zeros_like(Sn)
    for gi, (a, b_, sep) in enumerate(groups):
        k = np.digitize(sep, edges) - 1; ok = (k >= 0) & (k < nb); np.add.at(Sn[gi], k[ok], (a * b_)[ok]); np.add.at(Sd[gi], k[ok], ((a ** 2 + b_ ** 2) / 2)[ok]); np.add.at(Cn[gi], k[ok], 1)
    pt = Sn.sum(0) / np.maximum(Sd.sum(0), 1e-300); W = RNG.multinomial(len(groups), np.full(len(groups), 1 / len(groups)), size=B).astype(float)
    bs = (W @ Sn) / np.maximum(W @ Sd, 1e-300); n = Cn.sum(0).astype(int)
    return pt, np.nanpercentile(bs, 2.5, 0), np.nanpercentile(bs, 97.5, 0), n


SW = MS.SW.copy(); Kpos = [s["pos"] for s in MOD["stations"]]; SW = SW[~SW.pos.isin(Kpos)].copy()
SW["u"] = (SW.e_s - muK(SW.rho.to_numpy(), SW.psi.to_numpy())) / sig_mean(SW.rho.to_numpy())
gy = []
for p, g in SW.groupby("pos"):
    g = g.sort_values("yaw_deg"); u = g.u.to_numpy(); ps = g.psi.to_numpy(); i, j = np.triu_indices(len(u), 1)
    gy.append((u[i], u[j], np.degrees(np.abs(wrap(ps[j] - ps[i])))))
sy, sy_lo, sy_hi, syn = boot(gy, YE)
st = SW.groupby("pos").agg(x=("x_eval", "first"), y=("y_eval", "first")).reset_index(); Ust = {p: g.set_index("yaw_deg").u for p, g in SW.groupby("pos")}
gp = []
for a_ in range(len(st)):
    ra = st.iloc[a_]; A = []; Bv = []; Dv = []
    for b_ in range(a_ + 1, len(st)):
        rb = st.iloc[b_]; d = math.hypot(rb.x - ra.x, rb.y - ra.y)
        if d > 1.5: continue
        ua, ub = Ust[ra.pos], Ust[rb.pos]; com = ua.index.intersection(ub.index); A.append(ua.loc[com].to_numpy()); Bv.append(ub.loc[com].to_numpy()); Dv.append(np.full(len(com), d))
    if A: gp.append((np.concatenate(A), np.concatenate(Bv), np.concatenate(Dv)))
sp, sp_lo, sp_hi, spn = boot(gp, PE)
DN = pd.read_csv(str(FGV1 / "dense_rt/DENSE_RT_OBS.csv")); DH = pd.read_csv(OUT + "/stageV_prep/DENSE_HFFD.csv.gz")
DN = DN.merge(DH, on=["segment_id", "pose_id"]); DN["rho"] = np.hypot(DN.x_eval - AN[0], DN.y_eval - AN[1])
DN["u"] = (DN.s_fp - DN.h_s - muK(DN.rho.to_numpy(), DN.yaw_eval_rad.to_numpy())) / sig_mean(DN.rho.to_numpy()); gd = []
for sid, g in DN.groupby("segment_id"):
    g = g.sort_values("pose_id"); u = g.u.to_numpy(); x, y, ps = g.x_eval.to_numpy(), g.y_eval.to_numpy(), g.yaw_eval_rad.to_numpy(); i, j = np.triu_indices(len(u), 1)
    m = np.degrees(np.abs(wrap(ps[j] - ps[i]))) < 2; gd.append((u[i][m], u[j][m], np.hypot(x[j] - x[i], y[j] - y[i])[m]))
dd, dd_lo, dd_hi, ddn = boot(gd, PE)
pop = dpn >= 200; cov_sweep = float(np.mean(spn[pop] > 0)) if pop.any() else 0.; use_dense = cov_sweep < .5
pref = (dd, dd_lo, dd_hi, ddn) if use_dense else (sp, sp_lo, sp_hi, spn)
inside = []; rows_y, rows_p = [], []
for b in range(len(YE) - 1):
    cov = dyn[b] >= 200 and syn[b] > 0; ins = bool(cov and sy_lo[b] <= dy[b] <= sy_hi[b])
    rows_y.append(dict(bin=f"{YE[b]}-{YE[b + 1]} deg", drive=float(dy[b]), n=int(dyn[b]), ref=float(sy[b]) if syn[b] else None, band=[float(sy_lo[b]), float(sy_hi[b])] if syn[b] else None, covered=bool(cov), inside=ins))
    if cov: inside.append(ins)
for b in range(len(PE) - 1):
    cov = dpn[b] >= 200 and pref[3][b] > 0; ins = bool(cov and pref[1][b] <= dp_[b] <= pref[2][b])
    rows_p.append(dict(bin=f"{PE[b]}-{PE[b + 1]} m", drive=float(dp_[b]), n=int(dpn[b]), ref=float(pref[0][b]) if pref[3][b] else None,
                       band=[float(pref[1][b]), float(pref[2][b])] if pref[3][b] else None, covered=bool(cov), inside=ins, sweep_pairs=int(spn[b]), dense_pairs=int(ddn[b])))
    if cov: inside.append(ins)
share = float(np.mean(inside)) if inside else None
# model-fit check
lags = list(range(1, 51)); emp = []; imp = {a: [] for a in ("S-E/S-Ad", "S-Ag-S", "S-Ag-L")}
for l in lags:
    num = den = 0.; acc = {a: [] for a in imp}
    for rt, d in R.items():
        u = d["u"]; num += np.sum(u[l:] * u[:-l]); den += np.sum((u[l:] ** 2 + u[:-l] ** 2) / 2)
        g = d["rho"] / np.sqrt(d["rho"] ** 2 + DZ ** 2); Ls0 = MOD["folds"][rt]["L_s0_scaled"]["L"]
        lsE = np.minimum(np.exp(-d["ds"] * g / Ls0), .99); lsS = np.minimum(np.exp(-d["ds"] / SL["S"]["L_pos"] - d["dps"] / SL["S"]["L_psi"]), .99)
        lsL = np.minimum(np.exp(-d["ds"] / SL["L"][rt]["L_pos"] - d["dps"] / SL["L"][rt]["L_psi"]), .99)
        for a, ph in (("S-E/S-Ad", lsE), ("S-Ag-S", lsS), ("S-Ag-L", lsL)):
            c = np.cumsum(np.log(ph)); acc[a].append((1 - F_WHITE) * np.exp(c[l:] - c[:-l]))
    emp.append(num / den)
    for a in imp: imp[a].append(float(np.mean(np.concatenate(acc[a]))))
fit = {a: dict(implied=v, rmse=float(np.sqrt(np.mean((np.array(v) - np.array(emp)) ** 2)))) for a, v in imp.items()}
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out = dict(doc=__doc__, yaw_axis=rows_y, position_axis=rows_p, position_reference="dense RT" if use_dense else "sweep", sweep_coverage_share=cov_sweep,
           H4=dict(n_covered=len(inside), share_inside=share, supported=bool(share is not None and share >= .7)),
           model_fit=dict(lags=lags, drive=[float(x) for x in emp], arms=fit),
           manifest=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), python=platform.python_version(), numpy=np.__version__, github_run=os.environ.get("GITHUB_RUN_ID"),
                         sha256={os.path.basename(p): sha(p) for p in [__file__, FEAT, HF, OUT + "/STAGEU_MODEL.json", OUT + "/STAGEV_S_LENGTHS.json",
                                                                       str(FGV1 / "dense_rt/DENSE_RT_OBS.csv"), OUT + "/stageV_prep/DENSE_HFFD.csv.gz"]}))
with open(FJ, "x") as fh: json.dump(out, fh, indent=1)
L = ["# VERIFY-HC-001 V5", "", f"position reference: {out['position_reference']} (sweep coverage of drive-populated position bins {cov_sweep:.2f})",
     f"H4: inside the band in {share if share is None else round(share, 2)} of {len(inside)} covered bins -> {'supported' if out['H4']['supported'] else 'not supported'}", "",
     "| axis | bin | drive | n | reference | 95% band | covered | inside |", "|---|---|---|---|---|---|---|---|"]
for ax, rows in (("yaw", rows_y), ("pos", rows_p)):
    for r in rows: L.append(f"| {ax} | {r['bin']} | {r['drive']:.2f} | {r['n']} | {'' if r['ref'] is None else f'{r[chr(114)+chr(101)+chr(102)]:.2f}'} | {'' if r['band'] is None else f'[{r[chr(98)+chr(97)+chr(110)+chr(100)][0]:.2f}, {r[chr(98)+chr(97)+chr(110)+chr(100)][1]:.2f}]'} | {r['covered']} | {r['inside']} |")
L += ["", "Model fit (lags 1, 2, 3, 5, 10, 20, 50): drive " + ", ".join(f"{emp[l - 1]:.2f}" for l in (1, 2, 3, 5, 10, 20, 50))]
for a, v in fit.items(): L.append(f"- {a}: " + ", ".join(f"{v['implied'][l - 1]:.2f}" for l in (1, 2, 3, 5, 10, 20, 50)) + f"  (rmse {v['rmse']:.3f})")
open(OD + "/V5.md", "x").write("\n".join(L) + "\n"); print("\n".join(L))
