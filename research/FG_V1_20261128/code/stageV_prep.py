"""VERIFY-HC-001 prep (local, needs the FFD bundle).
(1) results/stageV_prep/DENSE_HFFD.csv.gz : h_FFD at the dense-RT poses (dense_rt/DENSE_RT_OBS.csv), so V5 runs on Actions.
(2) results/STAGEV_MIRROR.json : V4 mirror angle per route (plan v2 V4). X_0 = truth start, q_k = truth path relative to X_0,
    J_r(theta; K) = sum_{k<=K} (|X_0 + R(theta) q_k - a|_3D - r_k)^2 / sigma_r,k^2 with r_k the error-free range at the truth pose and
    sigma_r,k the fold sigma_r(rho); theta_m(K) = the lowest local minimum other than theta = 0 on a 0.1 deg grid, K = 100, 200, 400;
    also the straight-segment value wrap(2 (beta_0 - psi_path)), psi_path = direction of the first 0.5 m of travel.
Never overwrites."""
import json, math, os, hashlib, datetime
import numpy as np, pandas as pd
from common import *
e = env(); m, sp = e["model"], e["spec"]; AN = np.array(sp["anchor"], float); DZ = AN[2] - 0.45
od = OUT + "/stageV_prep"; os.makedirs(od, exist_ok=True); f1 = od + "/DENSE_HFFD.csv.gz"; f2 = OUT + "/STAGEV_MIRROR.json"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
if not os.path.exists(f1):
    D = pd.read_csv(str(FGV1 / "dense_rt/DENSE_RT_OBS.csv")); X = D[["x_eval", "y_eval", "yaw_eval_rad"]].to_numpy()
    h, _ = m.batch(np.c_[X, np.zeros(len(X))], sp)
    pd.DataFrame(dict(segment_id=D.segment_id, pose_id=D.pose_id, h_r=h[:, 0], h_s=h[:, 1])).to_csv(f1, index=False, float_format="%.12g", compression={"method": "gzip", "mtime": 0})
    json.dump(dict(output_sha256=sha(f1), input_sha256=sha(str(FGV1 / "dense_rt/DENSE_RT_OBS.csv")), code_sha256=sha(__file__),
                   utc=datetime.datetime.now(datetime.timezone.utc).isoformat()), open(od + "/DENSE_HFFD.manifest.json", "x"), indent=1)
MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi; th = np.radians(np.arange(-1800, 1800) / 10.); res = {}
for rt in ["N1", "N2", "N3", "N4", "N5", "N6"]:
    T = np.load(str(FGV1 / f"packets_n/truth/{rt}.npz"))["truth"]; X0 = T[0, :2]; q = T[:, :2] - X0
    rho = np.hypot(T[:, 0] - AN[0], T[:, 1] - AN[1]); r = np.sqrt(rho ** 2 + DZ ** 2)
    sr = np.asarray(MOD["folds"][rt]["sigma_r_4bin"])[np.clip(np.searchsorted([0, 1.5, 3, 6, 99], rho, side="right") - 1, 0, 3)]
    s_ = np.r_[0, np.cumsum(np.hypot(*np.diff(T[:, :2], axis=0).T))]; k5 = int(np.searchsorted(s_, 0.5)); dv = T[max(k5, 1), :2] - X0
    psi_path = math.atan2(dv[1], dv[0]); beta0 = math.atan2(AN[1] - X0[1], AN[0] - X0[0]); res[rt] = dict(straight_deg=float(np.degrees(wrap(2 * (beta0 - psi_path)))), K={})
    for K in (100, 200, 400):
        c, s = np.cos(th)[:, None], np.sin(th)[:, None]
        px = X0[0] + c * q[:K, 0] - s * q[:K, 1]; py = X0[1] + s * q[:K, 0] + c * q[:K, 1]
        J = np.sum((np.sqrt((px - AN[0]) ** 2 + (py - AN[1]) ** 2 + DZ ** 2) - r[:K]) ** 2 / sr[:K] ** 2, 1)
        loc = np.flatnonzero((J < np.roll(J, 1)) & (J <= np.roll(J, -1)))
        loc = [i for i in loc if abs(np.degrees(th[i])) > 0.5]
        if loc:
            i = min(loc, key=lambda i: J[i]); res[rt]["K"][str(K)] = dict(theta_m_deg=float(np.degrees(th[i])), dJ=float(J[i] - J[np.argmin(np.abs(th))]), n_local_minima=len(loc))
        else: res[rt]["K"][str(K)] = dict(theta_m_deg=None, dJ=None, n_local_minima=0)
    print(rt, round(res[rt]["straight_deg"], 1), {K: (round(v["theta_m_deg"], 1) if v["theta_m_deg"] is not None else None, round(v["dJ"], 1) if v["dJ"] is not None else None) for K, v in res[rt]["K"].items()})
if not os.path.exists(f2):
    json.dump(dict(note=__doc__, routes=res, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), code_sha256=sha(__file__)), open(f2, "x"), indent=1)
