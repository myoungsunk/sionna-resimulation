"""STAGE Q step 2: one EKF/FG run with packet-level s quality R_s and NO spatial mean map.
usage: stageQ_run.py ROUTE SEED ARM EST [--nmax N]
  ARM  ref    U1A+krig (current best: 200-station kriging mean, geometric sigma_s(elev)), for context
       G      no map (mu = 0 for r and s), R_s = sigma2_G[elevation bin at the predicted pose]   (geometry only)
       Q      no map, R_s = sigma2_Q[Q bin of the packet]  (proxy Q_s, STAGEQ_MODEL.json: fit on all training packets)
       Qx     as Q with STAGEQ_MODEL_EXLATE.json (late first-path packets left out of the fit)
       GQx    no map, R_s = sigma2_G[g] * factor[q]    (EXLATE fit)
       <arm>+rg  (added after the first screen) range-consistency gate: if |z_r - |x_pred - anchor|| > 1.0 m the whole packet
              (r and s) is not used. Deployable Q_r stand-in for the late first-path class (e_r ~ 2 m) that Q_s rates low risk.
       <arm>+lf  oracle: packets with true e_r > 1 m are not used (upper bound for the gate)
       P / GP  (added 2026-12-04) trained PALO Q_s tiers (first-pulse features from Snowball, results/pulse_n1n6):
              R_s = sigma2_P[tier] or sigma2_G[elev] * factor[tier]  (STAGEQP_MODEL.json, LORO, 'keep' variant)
       QPG    as G but with the STAGEQP_MODEL elevation fit (for the +pd comparison)
       --det native20|joint30|joint20  (STAGE QD) first-path detector for s only: z_s = s at that tap; z_r stays the native30 range
              (the range model sigma_r / bias / FFD offset are fitted for native30; a moved range needs its own refit).
              G and GP use STAGEQD_MODEL.json for that detector (Snowball pulse v2 features)
       <arm>+pd  port disagreement (native FP tap - B FP tap >= 5, receiver-side, no pose): packet not used; 'nopd' fit variant
  In every arm: U1A range model (GM bias state, sigma_r bins) unchanged, E correlation inflation kappa(phi_s) kept
  (R_s = sigma2_arm * kappa), regime filter unchanged (s dropped when P(NLOS) > 0.2). Fold = the held-out route.
Output results/stageQ/<tag>.json ("x" mode).
"""
import sys, os, json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from common import *
import fgx, fgu, fgv

a, kw, i = [], {}, 1
while i < len(sys.argv):
    if sys.argv[i].startswith("--"): kw[sys.argv[i][2:]] = sys.argv[i + 1]; i += 2
    else: a.append(sys.argv[i]); i += 1
route, seed, arm, est = a[0], int(a[1]), a[2], a[3]; base, _, gate = arm.partition("+"); assert base in ("ref", "G", "Q", "Qx", "GQx", "P", "GP", "QPG") and gate in ("", "rg", "lf", "pd") and est in ("E", "F")
nmax = int(kw["nmax"]) if "nmax" in kw else None
det = kw.get("det", "native30"); assert det in ("native30", "native20", "joint30", "joint20"); assert det == "native30" or arm in ("G", "GP")
ROOT = os.environ.get("STAGEQ_OUT", f"{OUT}/stageQ"); os.makedirs(ROOT, exist_ok=True)
tag = f"{route}_s{seed}_{arm}{'' if det == 'native30' else '_' + det}_{est}_n{nmax or 'all'}"; fout = f"{ROOT}/{tag}.json"
if os.path.exists(fout): print("exists:", fout); sys.exit(0)
an = np.array(env()["spec"]["anchor"], float); N = .015; MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); RB = json.load(open(OUT + "/STAGEU1_RANGE_BIAS.json"))
T = np.load(str(FGV1 / f"packets_n/truth/{route}.npz"))["truth"]; pk = {k: np.array(v).copy() for k, v in np.load(str(FGV1 / f"packets_n/B0/seed{seed}/{route}_partial.npz")).items()}
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"
o = pd.read_csv(FEAT, usecols=["route", "pose_id", "log_fp_power", "abs_s_fp", "delay_rms_ns"]); F = o[o.route == route].set_index("pose_id").loc[pk["pose_id"]]
logP = F.log_fp_power.to_numpy(); pn, _ = fgu.regime_pnlos(pk["z"][:, 0], logP, MOD["power_baseline"])
QM = None
PUL = pd.read_csv(OUT + "/pulse_n1n6/N_PULSE_FEATURES.csv.gz"); PUL = PUL[PUL.route == route].set_index("pose_id").loc[pk["pose_id"]]
TIER = PUL.palo_tier.map({"low": 0, "middle": 1, "high": 2}).to_numpy(); PD = (PUL.tap_native_minus_B >= 5).to_numpy()
if det != "native30":
    QD = json.load(open(OUT + "/STAGEQD_MODEL.json"))["detectors"][det][route]; QM = QD; QB = TIER
    V2 = pd.read_csv(OUT + "/pulse_n1n6_v2/N_PULSE_FEATURES.csv.gz"); V2 = V2[V2.route == route].set_index("pose_id").loc[pk["pose_id"]]
    sc, tc = dict(native20=("s_native20", "tap_native20"), joint30=("s_joint30", "tap_joint30"), joint20=("s_joint20", "tap_joint20"))[det]
    pk["z"][:, 1] = V2[sc].to_numpy()
elif base in ("P", "GP", "QPG"):
    QM = json.load(open(OUT + "/STAGEQP_MODEL.json"))["folds"][route]["nopd" if gate == "pd" else "keep"]; QB = TIER
elif base != "ref":
    QM = json.load(open(OUT + ("/STAGEQ_MODEL.json" if base == "Q" else "/STAGEQ_MODEL_EXLATE.json")))["folds"][route]
    beta = np.array(QM["beta"]); score = beta[0] + beta[1] * (1 - F.abs_s_fp.to_numpy()) + beta[2] * F.delay_rms_ns.to_numpy(); QB = np.digitize(score, QM["q_edges"])


class QProv(fgv.SProv):
    def meas(self, k, xp, ds, a, an):
        idx, mu, R, C = super().meas(k, xp, ds, a, an)
        if base != "ref" and len(idx) == 2:
            rho = math.hypot(xp[0] - an[0], xp[1] - an[1]); el = math.degrees(math.atan2(self.dz, rho))
            ss2 = float(np.exp(np.interp(el, self.kn, self.th)))                       # the provider's own sigma_s,geo^2 (R_s = ss2 * kappa)
            gb = int(np.digitize(el, QM["elev_edges"])); qb = int(QB[k])
            s2 = {"G": lambda: QM["sigma2_G"][gb], "Q": lambda: QM["sigma2_Q"][qb], "Qx": lambda: QM["sigma2_Q"][qb], "GQx": lambda: QM["sigma2_G"][gb] * QM["gq_factor"][qb],
                  "P": lambda: QM["sigma2_P"][qb], "GP": lambda: QM["sigma2_G"][gb] * QM["gp_factor"][qb], "QPG": lambda: QM["sigma2_G"][gb]}[base]()
            R = R.copy(); R[1, 1] *= s2 / ss2
        r3 = math.sqrt((xp[0] - an[0]) ** 2 + (xp[1] - an[1]) ** 2 + self.dz ** 2)
        if (gate == "rg" and abs(float(pk["z"][k][0]) - r3) > 1.0) or (gate == "lf" and LATE[k]) or (gate == "pd" and PD[k]):
            R = R * 1e12; self.n_gated = getattr(self, "n_gated", 0) + 1
        return idx, mu, R, C

    def mean(self, xp, rho):
        return super().mean(xp, rho) if base == "ref" else np.zeros(2)


LATE = (pk["z"][:, 0] - np.sqrt((T[:, 0] - an[0]) ** 2 + (T[:, 1] - an[1]) ** 2 + float(MOD["dz"]) ** 2)) > 1.0
prov = QProv("S-E", MOD, MOD["folds"][route], pn, RB, RB["folds"][route])
if base == "ref": prov.o["mean"] = "krig"
t0 = time.time(); r = (fgv.ekf if est == "E" else fgv.fg)(pk, ffd_h, prov, N, an, "rtm", nmax=nmax)
n = len(r["x"]); mt = fgv.metrics(r["x"], r["P"], T[:n], an, float(MOD["sigma_alpha0"]["rad"]))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out = dict(route=route, seed=seed, arm=arm, det=det, est=est, nmax=nmax, n_packets=n, x0_heading_err_deg=float(math.degrees(fgx.wrap(pk["x0"][2] - T[0, 2]))), wall_s=time.time() - t0,
           n_gated=int(getattr(prov, "n_gated", 0)), n_late_true=int(LATE[:n].sum()), q_bin_counts=None if QM is None else [int((QB[:n] == b).sum()) for b in range(3)], **mt,
           manifest=dict(argv=sys.argv, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                         sha256={p.split("/")[-1]: sha(p) for p in [__file__, fgv.__file__, fgu.__file__, OUT + "/STAGEU_MODEL.json"] + ([] if QM is None else [OUT + ("/STAGEQP_MODEL.json" if base in ("P", "GP", "QPG") else "/STAGEQ_MODEL.json" if base == "Q" else "/STAGEQ_MODEL_EXLATE.json")])}))
with open(fout, "x") as fh: json.dump(out, fh, indent=1)
print(tag, "fail", mt["floor"]["fail"], "yaw %.2f pos %.3f ANEES %.2f" % (mt["yaw_rmse_deg"], mt["pos_rmse"], mt["floor"]["anees"]), "wall %.0f" % out["wall_s"])
