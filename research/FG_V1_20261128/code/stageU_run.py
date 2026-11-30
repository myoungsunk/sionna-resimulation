"""Stage U (structure S1 / U0, Fable reply 3): one estimator run.

usage: stageU_run.py STAGE ROUTE COND SEED ARM EST [--W n] [--x0-offset DEG] [--p0 DEG]
  STAGE  neval : N1-N6 frozen RT z, estimator h = FFD, parameters = LORO fold of ROUTE (nothing fitted on ROUTE)
         sgm2  : S-GM v2 synthetic z on the ROUTE truth, generated with the U0 structure of the fold (surrogate h for data
                 and estimator, no mean):  z_r = h_r + sigma_r(rho) b_r,  z_s = h_s + sigma_s,geo(elev) b_s,
                 b_r, b_s independent unit GM, phi_r = min(exp(-|ds|/L_r), .99), phi_s = min(exp(-|ds| g(rho)/L_s0), .99)
                 per packet (|ds| from the truth), b_0 ~ N(0, 1); real log_fp_power of the route drives the regime filter.
  COND   B0 | L2_GYRO_ARW
  ARM    T1 (stage 4-5 main arm, fgx path) | U0 | U-kr | U-near | U-reg | U+dpsi | U+krig     (see fgu.py)
  EST    E | F
  --W    FG relinearization window (default: none = lag inf with full relinearization, the exact fgx behaviour)
Output: results/stageU/<STAGE>/<COND>_<ROUTE>_s<SEED>_<ARM><EST>_W<W>_x0<OFF>_p0<P0>.json (skip if it exists; "x" mode),
        traces/stageU_<same>.npz. Each JSON carries its own manifest (argv, UTC time, sha256 of code and model inputs).
"""
import sys, os, json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from common import *
import fgx, fgu, surrogate as S

a = [x for x in sys.argv[1:] if not x.startswith("--")]; kw = {sys.argv[i][2:]: sys.argv[i + 1] for i in range(1, len(sys.argv) - 1) if sys.argv[i].startswith("--")}
stage, route, cond, seed, arm, est = a[0], a[1], a[2], int(a[3]), a[4], a[5]
W = None if kw.get("W", "none") == "none" else int(kw["W"]); off = float(kw.get("x0-offset", 0)); p0 = float(kw.get("p0", 5))
assert stage in ("neval", "sgm2") and arm in ("T1", *fgu.ARMS) and est in ("E", "F")
ROOT = os.environ.get("STAGEU_OUT", f"{OUT}/stageU"); TRD = os.environ.get("STAGEU_TRACE", TRACE)   # overridable for smoke runs
od = f"{ROOT}/{stage}"; os.makedirs(od, exist_ok=True); os.makedirs(TRD, exist_ok=True)
tag = f"{cond}_{route}_s{seed}_{arm}{est}_W{'none' if W is None else W}_x0{off:+g}_p0{p0:g}"; fout = f"{od}/{tag}.json"
if os.path.exists(fout): print("exists, skip:", fout); sys.exit(0)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()

an = np.array(env()["spec"]["anchor"], float); N = {"B0": .015, "L2_GYRO_ARW": .060}[cond]
MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); fold = MOD["folds"][route]; RB = json.load(open(OUT + "/STAGEU1_RANGE_BIAS.json"))
C = json.load(open(OUT + "/STAGE2_CORR.json")); prm = C["candidates"]["C0s"]["folds"][route]["params"]
frozen = dict(theta=prm["theta"], L_m=prm["L_m_by_bin"][0], Lpsi_deg=prm["Lpsi_deg_by_bin"][0]); RM = json.load(open(OUT + "/STAGE3_RANGE_MODEL.json"))
T = np.load(str(FGV1 / f"packets_n/truth/{route}.npz"))["truth"]
pk = dict(np.load(str(FGV1 / f"packets_n/{cond}/seed{seed}/{route}_partial.npz")))
pk["x0"] = pk["x0"].copy(); pk["x0"][2] = fgx.wrap(pk["x0"][2] + math.radians(off)); pk["P0"] = pk["P0"].copy(); pk["P0"][2, 2] = math.radians(p0) ** 2
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"
o = pd.read_csv(FEAT, usecols=["route", "pose_id", "log_fp_power"]); logP = o[o.route == route].set_index("pose_id").loc[pk["pose_id"]].log_fp_power.to_numpy()

if stage == "sgm2":
    rng = np.random.default_rng([7702, seed, int(route[1:])]); h, _ = S.batch(T)
    rho = np.hypot(T[:, 0] - an[0], T[:, 1] - an[1]); dz = float(MOD["dz"]); g = rho / np.sqrt(rho ** 2 + dz ** 2)
    sr = np.asarray(fold["sigma_r_4bin"])[np.clip(np.searchsorted(fgu.RB4, rho, side="right") - 1, 0, 3)]
    ss = np.sqrt(np.exp(np.interp(np.degrees(np.arctan2(dz, rho)), np.asarray(fold["elev_knots_deg"])[::-1], np.asarray(fold["log_sigma2_s_at_elev_knots"])[::-1])))
    dss = np.r_[0, np.linalg.norm(np.diff(T[:, :2], axis=0), axis=1)]; Lr, Ls = fold["L_r"]["L"], fold["L_s0_scaled"]["L"]; b = np.zeros(2); z = np.empty((len(T), 2))
    for k in range(len(T)):
        if k == 0: b = rng.normal(size=2)
        else:
            ph = np.array([min(math.exp(-dss[k] / Lr), fgu.PHI_MAX), min(math.exp(-dss[k] * g[k] / Ls), fgu.PHI_MAX)]); b = ph * b + np.sqrt(1 - ph ** 2) * rng.normal(size=2)
        z[k] = h[k] + np.array([sr[k], ss[k]]) * b
    pk["z"] = z; hfun = S.sur_h; use_mu = False
else:
    hfun = ffd_h; use_mu = True

pn, dP = fgu.regime_pnlos(pk["z"][:, 0], logP, MOD["power_baseline"])
prov = fgu.T1Prov(frozen, RM, use_mu=use_mu) if arm == "T1" else fgu.UProv(arm, MOD, fold, pn, zero_mean=not use_mu, rbias=RB, rbias_fold=RB["folds"][route])
sa0 = float(MOD["sigma_alpha0"]["rad"])                          # floor reported for every arm (T1 too) next to raw
t0 = time.time()
r = fgu.ekf(pk, hfun, prov, N, an, "rtm") if est == "E" else fgu.fg(pk, hfun, prov, N, an, "rtm", relin_window=W)
x, P = r["x"], r["P"]; mt = fgu.metrics(x, P, T, an, sa0)
L = np.array(getattr(prov, "log", []), float).reshape(-1, 4)
out = dict(stage=stage, route=route, cond=cond, seed=seed, arm=arm, est=est, W=W, x0_offset_deg=off, p0_deg=p0, motion="rtm", wall_s=time.time() - t0,
           h_calls=r.get("h_calls"), sigma_alpha0_rad=sa0, frac_s_dropped=float(L[:, 3].mean()) if len(L) else 0., frac_pnlos_gt_0p2=float(np.mean(pn > 0.2)),
           phi_r_median=float(np.nanmedian(L[:, 1])) if len(L) else None, phi_s_median=float(np.nanmedian(L[:, 2])) if len(L) else None, **mt,
           manifest=dict(argv=sys.argv, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), host=os.uname().nodename,
                         sha256={p: sha(p) for p in [__file__, fgu.__file__, fgx.__file__, OUT + "/STAGEU_MODEL.json", OUT + "/STAGEU1_RANGE_BIAS.json", OUT + "/STAGE2_CORR.json",
                                                     OUT + "/STAGE3_RANGE_MODEL.json", str(FGV1 / f"packets_n/{cond}/seed{seed}/{route}_partial.npz")]},
                         output=fout, trace=f"{TRD}/stageU_{stage}_{tag}.npz"))
with open(fout, "x") as fh: json.dump(out, fh, indent=1)
np.savez_compressed(f"{TRD}/stageU_{stage}_{tag}.npz", x=x, P=P, pnlos=pn, log=L)
print(stage, tag, "anees", round(mt["raw"]["anees"], 2), "floor", round(mt["floor"]["anees"], 2), "nees r/t/h", round(mt["raw"]["nees_rad"], 2), round(mt["raw"]["nees_tan"], 2),
      round(mt["raw"]["nees_head"], 2), "yaw", round(mt["yaw_rmse_deg"], 2), "wall", round(out["wall_s"], 1))
