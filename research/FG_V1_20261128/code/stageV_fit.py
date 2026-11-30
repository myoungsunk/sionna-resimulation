"""VERIFY-HC-001 S-Ag lengths. Output results/STAGEV_S_LENGTHS.json (never overwritten).
  S (sweep, measurement-transferable): L_pos = radial position-only length, L_psi = yaw-only length of the static sweep
     (results/corr_check/CORR_CHECK.json, T2s, channel s).
  L (drive, per LORO fold): on the 5 training routes, standardized s residual u = (s - h_FFD(truth) - mu_K) / sigma_s,geo,
     pairs with lag <= 300, least squares of u_i u_j on w exp(-D / L_pos - Psi / L_psi) with the path-chain indices
     D = path length between the pair and Psi = accumulated |d psi| between the pair (the quantities the S-Ag chain uses).
"""
import json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from scipy.optimize import least_squares
from common import I, OUT

t0 = time.time(); fo = OUT + "/STAGEV_S_LENGTHS.json"
MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); TAB = np.array(MOD["mu_table"]["rows"]); AN = np.array(MOD["anchor"][:2]); DZ = float(MOD["dz"])
CC = json.load(open(OUT + "/corr_check/CORR_CHECK.json"))["T2s"]["s"]
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"; HF = OUT + "/corr_check/N_HFFD.csv.gz"
o = pd.read_csv(FEAT); H = pd.read_csv(HF); R = {}; RNG = np.random.default_rng(20261130)
wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi
for rt, g in o.groupby("route"):
    g = g.sort_values("pose_id"); h = H[H.route == rt].set_index("pose_id").loc[g.pose_id]
    x, y, psi = g.x_eval.to_numpy(), g.y_eval.to_numpy(), g.yaw_eval_rad.to_numpy(); rho = np.hypot(x - AN[0], y - AN[1])
    a0, a2, b2 = (np.interp(rho, TAB[:, 0], TAB[:, j]) for j in (1, 2, 3)); mus = a0 + a2 * np.cos(2 * psi) + b2 * np.sin(2 * psi)
    f = MOD["folds"][rt]; ss = np.sqrt(np.exp(np.interp(np.degrees(np.arctan2(DZ, rho)), np.asarray(f["elev_knots_deg"])[::-1], np.asarray(f["log_sigma2_s_at_elev_knots"])[::-1])))
    u = (g.s_fp.to_numpy() - h.h_s.to_numpy() - mus) / ss
    path = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]; cps = np.r_[0, np.cumsum(np.abs(wrap(np.diff(psi))))]
    i, j = np.triu_indices(len(u), 1); k = (j - i) <= 300; i, j = i[k], j[k]
    R[rt] = (path[j] - path[i], cps[j] - cps[i], u[i] * u[j])
out = dict(note=__doc__, S=dict(L_pos=float(CC["L_radial_m"]["L"]), L_psi=float(CC["L_psi_rad"]["L"]), source="corr_check T2s (static sweep, s)"), L={})
for ho in sorted(R):
    D, P, y = (np.concatenate([R[r][q] for r in R if r != ho]) for q in range(3))
    if len(y) > 400000: s = RNG.choice(len(y), 400000, replace=False); D, P, y = D[s], P[s], y[s]
    r = least_squares(lambda p: p[0] * np.exp(-D / np.exp(p[1]) - P / np.exp(p[2])) - y, [.5, np.log(.2), np.log(.3)],
                      bounds=([0, np.log(1e-3), np.log(1e-3)], [1, np.log(1e3), np.log(1e3)]))
    out["L"][ho] = dict(w=float(r.x[0]), L_pos=float(np.exp(r.x[1])), L_psi=float(np.exp(r.x[2])))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out["manifest"] = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_s=time.time() - t0,
                       sha256={p.split("/")[-1]: sha(p) for p in [__file__, FEAT, HF, OUT + "/STAGEU_MODEL.json", OUT + "/corr_check/CORR_CHECK.json"]})
with open(fo, "x") as fh: json.dump(out, fh, indent=1)
print("S", out["S"]); [print(k, {a: round(b, 3) for a, b in v.items()}) for k, v in out["L"].items()]
