"""Stages 4 (S-GM) and 5 (N1-N6 evaluation): one estimator run.

usage: stage45_run.py STAGE ROUTE COND SEED ARM EST H [--variant V] [--x0-offset DEG] [--p0 DEG]
  STAGE   sgm | neval
  ROUTE   N1..N6
  COND    B0 | L2_GYRO_ARW
  ARM     T0 (M0 variance, white) | T1p (R_fit, white) | T1 (R_fit, E) | T3 (R_fit, A)
  EST     E (EKF) | F (FG, iSAM2 lag=inf)
  H       ffd | sur      (sgm: data and estimator use the same h; neval: estimator h, data = frozen RT z)
  --variant (sgm only) base | L0.5 | L2 | V0.5 | V2 : data-generation mismatch of the GM length L or of the variance
  --x0-offset DEG : added to the packet x0 heading (initial heading axis); --p0 DEG : P0 heading sigma (default 5)
Parameters (no tuning on the evaluated route): LORO fold of the route from STAGE2_CORR.json (C0s), sweep Lpsi,
nugget (0, .072, 0) with floor 0.05, phi_max 0.99, range model STAGE3_RANGE_MODEL.json, M0 = STAGE2_VARIANCE M0.
neval: mu_s = mu_sweep, mu_r = sweep e_r kriging, both at the predicted pose. sgm: no mean (data generated without mu).
Motion: rtm (N1-N6 truth convention, decision D2). No gate. lateral 1e-4.
Output: results/stage45/<STAGE>/<H>_<COND>_<ROUTE>_s<SEED>_<ARM><EST>_<VARIANT>_x0<OFF>_p0<P0>.json (skip if it exists).
"""
import sys, os, json, math, time
import numpy as np
from common import *
import fgx, surrogate as S

a = [x for x in sys.argv[1:] if not x.startswith("--")]; kw = {sys.argv[i][2:]: sys.argv[i + 1] for i in range(1, len(sys.argv) - 1) if sys.argv[i].startswith("--")}
stage, route, cond, seed, arm, est, hname = a[0], a[1], a[2], int(a[3]), a[4], a[5], a[6]
variant = kw.get("variant", "base" if stage == "sgm" else "none"); off = float(kw.get("x0-offset", 0)); p0 = float(kw.get("p0", 5))
ARMS = dict(T0=dict(var="M0", corr="white"), T1p=dict(var="fit", corr="white"), T1=dict(var="fit", corr="E"), T3=dict(var="fit", corr="A"))
od = f"{OUT}/stage45/{stage}"; os.makedirs(od, exist_ok=True)
fout = f"{od}/{hname}_{cond}_{route}_s{seed}_{arm}{est}_{variant}_x0{off:+g}_p0{p0:g}.json"
if os.path.exists(fout): print("exists, skip:", fout); sys.exit(0)

hfun = S.sur_h if hname == "sur" else ffd_h; an = np.array(env()["spec"]["anchor"], float); N = {"B0": .015, "L2_GYRO_ARW": .060}[cond]
C = json.load(open(OUT + "/STAGE2_CORR.json")); prm = C["candidates"]["C0s"]["folds"][route]["params"]
frozen = dict(theta=prm["theta"], L_m=prm["L_m_by_bin"][0], Lpsi_deg=prm["Lpsi_deg_by_bin"][0])
RM = json.load(open(OUT + "/STAGE3_RANGE_MODEL.json")); M0 = json.load(open(OUT + "/STAGE2_VARIANCE.json"))["M0_variance_by_bin"]
TR = np.load(str(FGV1 / f"packets_n/truth/{route}.npz")); T = TR["truth"]
pk = dict(np.load(str(FGV1 / f"packets_n/{cond}/seed{seed}/{route}_partial.npz")))
pk["x0"] = pk["x0"].copy(); pk["x0"][2] = fgx.wrap(pk["x0"][2] + math.radians(off)); pk["P0"] = pk["P0"].copy(); pk["P0"][2, 2] = math.radians(p0) ** 2

if stage == "sgm":   # synthetic z from the A model with known parameters (optionally mismatched)
    Lm = {"L0.5": .5, "L2": 2.}.get(variant, 1.); Vm = {"V0.5": .5, "V2": 2.}.get(variant, 1.)
    rng = np.random.default_rng([7701, seed, int(route[1:]), ["base", "L0.5", "L2", "V0.5", "V2"].index(variant)])
    h, _ = (S.batch(np.c_[T, np.zeros(len(T))]) if hname == "sur" else env()["model"].batch(np.c_[T, np.zeros(len(T))], env()["spec"]))
    mm0 = fgx.MeasModel(ARMS["T1p"], frozen, RM, use_mu=False)
    da = np.r_[0, np.abs(fgx.wrap(np.diff(T[:, 2])))]; dss = np.r_[0, np.linalg.norm(np.diff(T[:, :2], axis=0), axis=1)]
    L, Lp = frozen["L_m"] * Lm, math.radians(frozen["Lpsi_deg"]); bb = 0.; z = np.empty((len(T), 2))
    for k in range(len(T)):
        mk = mm0.at(T[k], an); ph = 0. if k == 0 else min(math.exp(-dss[k] / L - da[k] / Lp), fgx.PHI_MAX)
        bb = rng.normal() if k == 0 else ph * bb + math.sqrt(1 - ph * ph) * rng.normal()
        sd = math.sqrt(mk["s2"] * Vm)
        z[k] = [h[k, 0] + math.sqrt(mk["rr"]) * rng.normal(), h[k, 1] + sd * (math.sqrt(1 - mk["f"]) * bb + math.sqrt(mk["f"]) * rng.normal())]
    pk["z"] = z; use_mu = False
else:
    use_mu = True
mm = fgx.MeasModel(ARMS[arm], frozen, RM, m0_var=M0, use_mu=use_mu)
t0 = time.time()
r = (fgx.ekf if est == "E" else fgx.fg)(pk, hfun, mm, N, an, "rtm")
x, P = r["x"], r["P"]
err = x - T[:len(x)]; err[:, 2] = fgx.wrap(err[:, 2])
nees = np.array([e @ np.linalg.solve(Pk, e) for e, Pk in zip(err, P)])
ye = np.degrees(err[:, 2]); ok = np.abs(ye) <= 2.; rec = None; run = 0
for k, v in enumerate(ok):
    run = run + 1 if v else 0
    if run >= 50: rec = k - 49; break
rho = np.hypot(T[:, 0] - an[0], T[:, 1] - an[1]); kca = int(np.argmin(rho)); b = np.clip(np.searchsorted(fgx.EDG, rho, side="right") - 1, 0, 2)
out = dict(stage=stage, route=route, cond=cond, seed=seed, arm=arm, est=est, h=hname, variant=variant, x0_offset_deg=off, p0_deg=p0,
           motion="rtm", params=frozen, n=len(x), wall_s=time.time() - t0,
           anees=float(nees.mean()), log_anees=float(np.log(nees.mean())), cover95=float(np.mean(nees <= 7.814727903251178)),
           pos_rmse=float(np.sqrt(np.mean(np.sum(err[:, :2] ** 2, 1)))), yaw_rmse_deg=float(np.sqrt(np.mean(ye ** 2))), pos_max=float(np.max(np.linalg.norm(err[:, :2], axis=1))),
           recovery_k=rec, k_closest_approach=kca, x0_yaw_err_deg=float(ye[0]) if len(ye) else None,
           anees_before_ca=float(nees[:kca].mean()) if kca > 0 else None, anees_after_ca=float(nees[kca:].mean()),
           anees_by_bin={str(k): float(nees[b[:len(nees)] == k].mean()) if (b[:len(nees)] == k).any() else None for k in range(3)})
with open(fout, "x") as fh: json.dump(out, fh, indent=1)
np.savez_compressed(f"{TRACE}/stage45_{os.path.basename(fout)[:-5]}.npz", x=x, P=P, nees=nees)
print(os.path.basename(fout), "anees", round(out["anees"], 2), "cover", round(out["cover95"], 3), "yaw", round(out["yaw_rmse_deg"], 2), "rec", rec, "wall", round(out["wall_s"], 1))
