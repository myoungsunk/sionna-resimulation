"""STAGE C step 2: is the mean mu(x, y, psi) evaluated at the predicted pose the trap for a wrong start heading?
usage: stageC_mu.py ROUTE SEED MUMODE EST [--head-abs DEG] [--nmax N] [--arm S-E|S-Ag-L]
  MUMODE pred   : kriging mean at the predicted pose (the deployed U1A+krig behaviour; base reproduces fgv)
         truth  : kriging mean at the TRUE pose of the packet (oracle; isolates the effect of where mu is evaluated)
         zero   : no mean
         jac    : mean at the predicted pose AND its pose Jacobian added to H (d mu / d(x, y, psi) by central differences)
Output results/stageC/<tag>.json ("x" mode).
"""
import sys, os, json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from common import *
import fgx, fgu, fgv
import mu_sweep_tiefix as MST

a, kw, i = [], {}, 1
while i < len(sys.argv):
    if sys.argv[i].startswith("--"): kw[sys.argv[i][2:]] = sys.argv[i + 1]; i += 2
    else: a.append(sys.argv[i]); i += 1
route, seed, mumode, est = a[0], int(a[1]), a[2], a[3]; assert mumode in ("pred", "truth", "zero", "jac") and est in ("E", "F")
hab = float(kw["head-abs"]) if "head-abs" in kw else None; nmax = int(kw.get("nmax", 400)); arm = kw.get("arm", "S-E")
ROOT = os.environ.get("STAGEC_OUT", f"{OUT}/stageC"); os.makedirs(ROOT, exist_ok=True)
tag = f"{route}_s{seed}_{arm}_mu{mumode}_{est}_ha{'nat' if hab is None else f'{hab:+g}'}_n{nmax}"; fout = f"{ROOT}/{tag}.json"
if os.path.exists(fout): print("exists:", fout); sys.exit(0)
an = np.array(env()["spec"]["anchor"], float); N = .015; MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); RB = json.load(open(OUT + "/STAGEU1_RANGE_BIAS.json"))
SL = json.load(open(OUT + "/STAGEV_S_LENGTHS.json"))
T = np.load(str(FGV1 / f"packets_n/truth/{route}.npz"))["truth"]; pk = {k: np.array(v).copy() for k, v in np.load(str(FGV1 / f"packets_n/B0/seed{seed}/{route}_partial.npz")).items()}
if hab is not None: pk["x0"][2] = fgx.wrap(T[0, 2] + math.radians(hab))
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"
o = pd.read_csv(FEAT, usecols=["route", "pose_id", "log_fp_power"]); logP = o[o.route == route].set_index("pose_id").loc[pk["pose_id"]].log_fp_power.to_numpy()
pn, _ = fgu.regime_pnlos(pk["z"][:, 0], logP, MOD["power_baseline"])
krig = lambda p: np.array([float(MST.krige_s(np.array([p]), lab="e_r")[0][0]), float(MST.krige_s(np.array([p]))[0][0])])


class CProv(fgv.SProv):
    def meas(self, k, xp, ds, a, an):
        self._k = k; return super().meas(k, xp, ds, a, an)

    def mean(self, xp, rho):
        if mumode == "zero": return np.zeros(2)
        return krig(T[self._k] if mumode == "truth" else xp)


sl = SL["L"][route] if arm == "S-Ag-L" else None
prov = CProv(arm, MOD, MOD["folds"][route], pn, RB, RB["folds"][route], s_lengths=sl); prov.o["mean"] = "krig"


def hfun(x):
    h, J = ffd_h(x)
    if mumode == "jac":                                        # add d mu / d pose (the filter otherwise treats mu as a constant)
        e = np.array([1e-3, 1e-3, 1e-3]); Jm = np.zeros((2, 3))
        for j in range(3):
            d = np.zeros(3); d[j] = e[j]; Jm[:, j] = (krig(x + d) - krig(x - d)) / (2 * e[j])
        J = J + Jm
    return h, J


t0 = time.time()
r = (fgv.ekf if est == "E" else fgv.fg)(pk, hfun, prov, N, an, "rtm", nmax=nmax)
mt = fgv.metrics(r["x"], r["P"], T, an, float(MOD["sigma_alpha0"]["rad"]))
he = np.degrees(fgx.wrap(r["x"][:, 2] - T[:len(r["x"]), 2])); sp = np.degrees(np.sqrt(r["P"][:, 2, 2]))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out = dict(route=route, seed=seed, mumode=mumode, est=est, arm=arm, head_abs_deg=hab, nmax=nmax, wall_s=time.time() - t0,
           head_err_deg_at={str(k): float(he[k]) for k in (0, 25, 50, 100, 200, len(he) - 1)}, head_sig_deg_at={str(k): float(sp[k]) for k in (0, 25, 50, 100, 200, len(sp) - 1)}, **mt,
           manifest=dict(argv=sys.argv, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), sha256={p.split("/")[-1]: sha(p) for p in [__file__, fgv.__file__, fgu.__file__]}))
with open(fout, "x") as fh: json.dump(out, fh, indent=1)
print(tag, "fail", mt["floor"]["fail"], "lock", mt["floor"]["nh_lock1083_max"], "yaw %.2f ANEES %.2f" % (mt["yaw_rmse_deg"], mt["floor"]["anees"]),
      "err@", {k: round(v, 1) for k, v in out["head_err_deg_at"].items()}, "sig@", {k: round(v, 2) for k, v in out["head_sig_deg_at"].items()})
