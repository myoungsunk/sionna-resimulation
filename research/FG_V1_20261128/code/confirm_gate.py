"""Confirm-1: is the S-W FG gain a relinearization effect or a gate effect?

S-W data (model-matched white r, s). Four arms on the same packet:
  EKF_gate   : EKF with its own 2D NIS gate (9.21)            [= PRE1 EKF]
  FG_ekfgate : FG lag=inf with the EKF_gate accept mask        [= PRE1 FG]
  EKF_nogate : EKF, every measurement accepted
  FG_nogate  : FG lag=inf, every measurement accepted
h in {sur, ffd}: the same h generates the data and is used by both estimators.
usage: confirm_gate.py route seed h [cond] [--skip-ekfgate]
"""
import sys, json, os, time
import numpy as np
from sw_common import *

LAT = 1e-4


def yaw_err_deg(x, T):
    return np.degrees(fg3.wrap(x[:, 2] - T[:len(x), 2]))


def recovery_k(ye, tol=2., hold=50):
    """first packet index from which |yaw error| <= tol for `hold` consecutive packets (None = never)."""
    ok = np.abs(ye) <= tol; run = 0
    for k, v in enumerate(ok):
        run = run + 1 if v else 0
        if run >= hold: return k - hold + 1
    return None


def split_metrics(x, P, T, kca):
    a, b = metrics(x[:kca], P[:kca], T[:kca]), metrics(x[kca:], P[kca:], T[kca:])
    return dict(before_ca_anees=a["anees"], after_ca_anees=b["anees"])


def arm(x, P, T, kca, mask=None):
    ye = yaw_err_deg(x, T); m = metrics(x, P, T); m.update(split_metrics(x, P, T, kca))
    m["recovery_k"] = recovery_k(ye); m["yaw_err_deg_at"] = {str(k): float(ye[k]) for k in (0, 25, 50, 100, 150, 200, 300) if k < len(ye)}
    if mask is not None: m["rejected_frac"] = float(1 - np.mean(mask)); m["rejected_idx_first20"] = [int(i) for i in np.where(~mask)[0][:20]]
    return m, ye


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; SKIP = "--skip-ekfgate" in sys.argv   # skip FG_ekfgate (PRE1 already has it for h=sur)
    route, seed, hname = args[0], int(args[1]), args[2]; cond = args[3] if len(args) > 3 else "B0"
    d = f"{OUT}/{os.environ.get('CG_DIR', 'confirm_gate')}"; fout = f"{d}/{hname}_{cond}_{route}_s{seed}.json"
    if os.path.exists(fout): print("exists, skip:", fout); sys.exit(0)                                     # resume without overwrite
    hfun = S.sur_h if hname == "sur" else ffd_h
    an = env()["spec"]["anchor"]; T = truth(route); N = ekf3.GYRO_N[cond]
    p = make_white(packet(cond, seed, route), T, seed, hfun=hfun)
    kca = int(np.argmin(np.hypot(T[:, 0] - an[0], T[:, 1] - an[1])))
    out = dict(route=route, seed=seed, cond=cond, h=hname, lateral=LAT, n=len(T), k_closest_approach=kca,
               x0_yaw_err_deg=float(np.degrees(fg3.wrap(p["x0"][2] - T[0, 2]))))
    traces = {}
    eg = ekf3.replay(p, hfun, cond, nstate=3, anchor=an, lateral=LAT)
    en = ekf3.replay(p, hfun, cond, nstate=3, anchor=an, lateral=LAT, fixed_mask=np.ones(len(T), bool))
    out["EKF_gate"], traces["EKF_gate"] = arm(eg["x"], eg["P"], T, kca, eg["mask"])
    out["EKF_gate"]["nis_gt_gate_frac"] = float(np.mean(eg["nis"] > ekf3.GATE_2D))
    out["EKF_nogate"], traces["EKF_nogate"] = arm(en["x"], en["P"], T, kca)
    out["EKF_nogate"]["nis_gt_gate_frac"] = float(np.mean(en["nis"] > ekf3.GATE_2D))
    for name, ek in ((("FG_nogate", en),) if SKIP else (("FG_ekfgate", eg), ("FG_nogate", en))):
        t = time.time(); r = fg3.run_isam(p, ek, hfun, N, lateral=LAT)
        out[name], traces[name] = arm(r["x"], r["P"], T, kca); out[name]["wall_s"] = time.time() - t
    os.makedirs(d, exist_ok=True)   # CG_DIR: separate output dir (Snowball)
    with open(fout, "x") as fh: json.dump(out, fh, indent=1)          # never overwrite
    np.savez(f"{TRACE}/{os.environ.get('CG_DIR', 'confirm_gate')}_{hname}_{cond}_{route}_s{seed}.npz", **{k + "_yaw_err_deg": v for k, v in traces.items()})
    print(route, seed, hname, "x0err", round(out["x0_yaw_err_deg"], 1),
          *[f"{a}: anees {out[a]['anees']:.2f} rec {out[a]['recovery_k']}" for a in ("EKF_gate", "FG_ekfgate", "EKF_nogate", "FG_nogate") if a in out],
          "rej", round(out["EKF_gate"]["rejected_frac"], 3), sep=" | ")
