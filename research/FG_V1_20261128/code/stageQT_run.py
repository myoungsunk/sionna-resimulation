"""STAGE QT step 2: EKF/FG on corridor R2/R4/R5 with every model trained on N1-N6 only.
usage: stageQT_run.py ROUTE SEED ARM EST [--nmax N]
  ROUTE R2 | R4 | R5 (anchor B, mount 0, Full RT; packets from m7_final_model_stage1/attempt_02 B0 seeds, truth = RF poses)
  ARM  ref   U1A+krig (200-station sweep kriging mean; the sweep is the same corridor)
       G     no map, R_s = sigma2_G(elevation)          (STAGEQT_TRANSFER.json, N-trained)
       Q     no map, R_s = sigma2_Q(proxy score)
       GQ    no map, R_s = sigma2_G * factor_Q
       <arm>+rg  range-consistency gate: |z_r - |x_pred - anchor|_3D| > 1.0 m -> packet (r and s) not used
  Fold: all N-fitted quantities (sigma_r bins, sigma_s(elev) knots, L's, range-bias c/L) = mean of the six N LORO folds
  (each fitted on five N routes), so nothing is fitted on R. kappa(phi_s) and the regime filter as in U1A.
Output results/stageQT/<tag>.json ("x" mode).
"""
import sys, os, json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from common import *
import fgx, fgu, fgv

a, kw, i = [], {}, 1
while i < len(sys.argv):
    if sys.argv[i].startswith("--"): kw[sys.argv[i][2:]] = sys.argv[i + 1]; i += 2
    else: a.append(sys.argv[i]); i += 1
route, seed, arm, est = a[0], int(a[1]), a[2], a[3]; base, _, gate = arm.partition("+")
assert route in ("R2", "R4", "R5") and base in ("ref", "G", "Q", "GQ") and gate in ("", "rg") and est in ("E", "F")
nmax = int(kw["nmax"]) if "nmax" in kw else None
ROOT = os.environ.get("STAGEQT_OUT", f"{OUT}/stageQT"); os.makedirs(ROOT, exist_ok=True)
tag = f"{route}_s{seed}_{arm}_{est}_n{nmax or 'all'}"; fout = f"{ROOT}/{tag}.json"
if os.path.exists(fout): print("exists:", fout); sys.exit(0)
an = np.array(env()["spec"]["anchor"], float); N = .015; MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); RB = json.load(open(OUT + "/STAGEU1_RANGE_BIAS.json"))
G1 = I.rsplit("/INTEGRITY_DIAG_001", 1)[0]
PK = I + f"/m7_final_model_stage1/attempt_02/input_generation/inputs/B0/seed{seed}/{route}_online.npz"
FR = G1 + "/MOUNT45_VALIDATION_20261116/frozen_inputs/OFFICE_CORRIDOR_TRANSFER_FIX_20261026/6a69a36ad0f5_OBSERVATION_FEATURES_LABELS.csv.gz"
pk = {k: np.array(v).copy() for k, v in np.load(PK).items()}
f = pd.read_csv(FR); f = f[(f.case == f"{route}_aB_m0") & (f.channel == "full")].set_index("pose_id").loc[pk["pose_id"]]
T = f[["x_eval", "y_eval", "yaw_eval_rad"]].to_numpy()
assert np.allclose(pk["z"][:, 1], f.s_fp.to_numpy(), atol=1e-12) and np.allclose(pk["z"][:, 0], f.range_m.to_numpy(), atol=1e-9)


def pooled(folds):
    out = {}
    for k in folds[0]:
        v = [fd[k] for fd in folds]
        try: out[k] = np.mean(np.array(v, float), axis=0).tolist()
        except (ValueError, TypeError): out[k] = v[0]
    return out


FOLD = pooled([MOD["folds"][r] for r in sorted(MOD["folds"])]); RBF = pooled([RB["folds"][r] for r in sorted(RB["folds"])])
pn, _ = fgu.regime_pnlos(pk["z"][:, 0], f.log_fp_power.to_numpy(), MOD["power_baseline"])
QT = json.load(open(OUT + "/STAGEQT_TRANSFER.json"))["model"]; beta = np.array(QT["beta"])
QB = np.digitize(beta[0] + beta[1] * (1 - f.abs_s_fp.to_numpy()) + beta[2] * f.delay_rms_ns.to_numpy(), QT["q_edges"])


class RProv(fgv.SProv):
    def meas(self, k, xp, ds, a, an):
        idx, mu, R, C = super().meas(k, xp, ds, a, an)
        rho = math.hypot(xp[0] - an[0], xp[1] - an[1])
        if base != "ref" and len(idx) == 2:
            el = math.degrees(math.atan2(self.dz, rho)); ss2 = float(np.exp(np.interp(el, self.kn, self.th)))
            gb = int(np.digitize(el, QT["elev_edges"])); qb = int(QB[k])
            s2 = {"G": QT["sigma2_G"][gb], "Q": QT["sigma2_Q"][qb], "GQ": QT["sigma2_G"][gb] * QT["gq_factor"][qb]}[base]
            R = R.copy(); R[1, 1] *= s2 / ss2
        if gate == "rg" and abs(float(pk["z"][k][0]) - math.sqrt(rho * rho + self.dz * self.dz)) > 1.0:
            R = R * 1e12; self.n_gated = getattr(self, "n_gated", 0) + 1
        return idx, mu, R, C

    def mean(self, xp, rho):
        return super().mean(xp, rho) if base == "ref" else np.zeros(2)


prov = RProv("S-E", MOD, FOLD, pn, RB, RBF)
if base == "ref": prov.o["mean"] = "krig"
t0 = time.time(); r = (fgv.ekf if est == "E" else fgv.fg)(pk, ffd_h, prov, N, an, "rtm", nmax=nmax)
n = len(r["x"]); mt = fgv.metrics(r["x"], r["P"], T[:n], an, float(MOD["sigma_alpha0"]["rad"]))
late = (pk["z"][:n, 0] - np.sqrt((T[:n, 0] - an[0]) ** 2 + (T[:n, 1] - an[1]) ** 2 + float(MOD["dz"]) ** 2))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out = dict(route=route, seed=seed, arm=arm, est=est, nmax=nmax, n_packets=n, x0_heading_err_deg=float(math.degrees(fgx.wrap(pk["x0"][2] - T[0, 2]))), wall_s=time.time() - t0,
           n_gated=int(getattr(prov, "n_gated", 0)), n_er_gt_1m=int((late > 1).sum()), q_bin_counts=[int((QB[:n] == b).sum()) for b in range(3)], **mt,
           manifest=dict(argv=sys.argv, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                         sha256={p.split("/")[-1]: sha(p) for p in [__file__, fgv.__file__, PK, OUT + "/STAGEQT_TRANSFER.json", OUT + "/STAGEU_MODEL.json"]}))
with open(fout, "x") as fh: json.dump(out, fh, indent=1)
print(tag, "fail", mt["floor"]["fail"], "yaw %.2f pos %.3f ANEES %.2f" % (mt["yaw_rmse_deg"], mt["pos_rmse"], mt["floor"]["anees"]), "gated", out["n_gated"], "wall %.0f" % out["wall_s"])
