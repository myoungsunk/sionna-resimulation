"""STAGE K step 1: is the kriging variance a usable location-dependent s noise?  (calibration only, no filter)
Output results/STAGEK_CALIB.json (never overwritten).

Drive RT residual (no packet noise): r = s_fp - h_FFD(truth) - mu_krig(truth), route poses N1..N6 (OBSERVATION_FEATURES, N_HFFD).
Models of Var(r):
  G   current filter:      sigma_s,geo^2 (fold elevation fit, STAGEU_MODEL folds; the U1A/S-E R_s without kappa)
  K   kriging variance:    c * var_krig(x, y, psi), c from the 5 training routes (LORO): c = mean(r^2 / var_krig)
  K+  K with a floor:      c * (var_krig + v0), v0 = 1e-3 (keeps near-anchor variance > 0); c refit
Kriging set: all 200 stations (mean as used by U1A+krig) and, separately, without the jump rows (tap >= station median + 5).
Calibration measure on the held-out route: z^2 = r^2 / model variance; mean z^2 overall, by quintile of the model variance
(pooled over the 6 held-out routes) and per route. Rules fixed before results: a model is usable if the pooled mean z^2 is in
[0.7, 1.5] AND every variance quintile is in [0.5, 2.0]. Range-error flag: packets with e_r = range_m - true range > 1 m are
reported separately (late first path on the route), and excluded in the "clean" rows.
"""
import json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from common import I, OUT
import mu_sweep_tiefix as MST

t0 = time.time(); fo = OUT + "/STAGEK_CALIB.json"
MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); AN = np.array(MOD["anchor"]); DZ = float(MOD["dz"])
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"; HF = OUT + "/corr_check/N_HFFD.csv.gz"
o = pd.read_csv(FEAT); H = pd.read_csv(HF)
SW0 = MST.SW.copy(); JUMP = (SW0.tap - SW0.groupby("pos").tap.transform("median")) >= 5
rows = []
for rt, g in o.groupby("route"):
    g = g.sort_values("pose_id"); h = H[H.route == rt].set_index("pose_id").loc[g.pose_id]
    x, y, psi = g.x_eval.to_numpy(), g.y_eval.to_numpy(), g.yaw_eval_rad.to_numpy(); rho = np.hypot(x - AN[0], y - AN[1])
    f = MOD["folds"][rt]; sg2 = np.exp(np.interp(np.degrees(np.arctan2(DZ, rho)), np.asarray(f["elev_knots_deg"])[::-1], np.asarray(f["log_sigma2_s_at_elev_knots"])[::-1]))
    Q = np.c_[x, y, psi]; rec = dict(route=rt, rho=rho, sg2=sg2, er=g.range_m.to_numpy() - np.sqrt(rho ** 2 + DZ ** 2))
    for tag, sw in (("all", SW0), ("nojump", SW0[~JUMP])):
        MST.SW = sw; mu, var = MST.krige_s(Q); rec[f"r_{tag}"] = g.s_fp.to_numpy() - h.h_s.to_numpy() - mu; rec[f"v_{tag}"] = var
    MST.SW = SW0; rows.append(pd.DataFrame(rec))
D = pd.concat(rows, ignore_index=True); RT = sorted(D.route.unique())


def evaluate(D, rcol, vfun, fit):
    """vfun(df) -> base variance; fit: scale c by LORO (None: use as is)"""
    zs = []
    for ho in RT:
        tr, te = D[D.route != ho], D[D.route == ho].copy()
        c = float(np.mean(tr[rcol] ** 2 / vfun(tr))) if fit else 1.
        te["V"] = c * vfun(te); te["z2"] = te[rcol] ** 2 / te.V; te["c"] = c; zs.append(te)
    Z = pd.concat(zs); Z["q"] = pd.qcut(Z.V.rank(method="first"), 5, labels=False)
    return dict(pooled=float(Z.z2.mean()), by_var_quintile=[float(v) for v in Z.groupby("q").z2.mean()],
                quintile_V_median=[float(v) for v in Z.groupby("q").V.median()], per_route={r: float(v) for r, v in Z.groupby("route").z2.mean().items()},
                c_per_fold={r: float(v) for r, v in Z.groupby("route").c.first().items()})


ok = lambda e: bool(0.7 <= e["pooled"] <= 1.5 and all(0.5 <= q <= 2.0 for q in e["by_var_quintile"]))
out = dict(note=__doc__, n=len(D), n_er_gt_1m=int((D.er > 1).sum()), er_gt_1m_by_route={r: int(v) for r, v in D[D.er > 1].groupby("route").size().items()}, res={})
for sub, DD in (("all_packets", D), ("clean_er_le_1m", D[D.er <= 1].reset_index(drop=True))):
    for tag in ("all", "nojump"):
        r = f"r_{tag}"; v = f"v_{tag}"
        for name, fun, fit in (("G", lambda d: d.sg2, False), ("K", lambda d, v=v: d[v], True), ("K+", lambda d, v=v: d[v] + 1e-3, True)):
            e = evaluate(DD, r, fun, fit); e["usable"] = ok(e); out["res"][f"{sub}|krig_{tag}|{name}"] = e
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out["manifest"] = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_s=time.time() - t0,
                       sha256={p.split("/")[-1]: sha(p) for p in [__file__, FEAT, HF, OUT + "/STAGEU_MODEL.json", MST.__file__]})
with open(fo, "x") as fh: json.dump(out, fh, indent=1)
print("n", out["n"], "e_r>1m", out["n_er_gt_1m"], out["er_gt_1m_by_route"])
for k, e in out["res"].items():
    print(f"{k:38s} pooled {e['pooled']:.2f} quint {[round(q, 2) for q in e['by_var_quintile']]} V {[round(q, 4) for q in e['quintile_V_median']]} usable {e['usable']}")
    print(" " * 39, "per route", {a: round(b, 2) for a, b in e["per_route"].items()})
