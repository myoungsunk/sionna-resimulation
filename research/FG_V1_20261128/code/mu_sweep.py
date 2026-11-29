"""Frozen station-sweep polarization mean mu_sweep(x, y, psi) (plan v2 §0.9 step 2.0).

Simple kriging of e_s = s_fp - h_FFD (verified to 1e-6 on all 7,200 sweep rows) with the frozen
step3_sweep/dev_02 parameters (KRIGE_PARAMS.json; separable exponential kernel in |dx|/lx + |dy|/ly + |dpsi|/lp,
nugget fraction, per horizontal-distance bin rho in [0,3), [3,6), [6,inf); 150 nearest stations).
Same algorithm as dev_02/code/krige_online.py (krige_s), vectorized over queries. `exclude_pos` drops all
yaws of one station (leave-one-station-out). Also `linear_s`: x/y linear, psi periodic linear, sensitivity only.
"""
import json
import numpy as np, pandas as pd
from common import I

D = I + "/dist_unc_m8/step3_sweep/dev_02/code"
SW = pd.read_csv(D + "/SWEEP_FEATURES.csv.gz"); SW["psi"] = np.radians(SW.yaw_deg)
EDG = np.array([0, 3, 6, 10]); SW["b"] = np.clip(np.searchsorted(EDG, SW.rho, side="right") - 1, 0, 2)
SW["pos"] = SW.x_eval.round(3).astype(str) + "_" + SW.y_eval.round(2).astype(str)
PRM = json.load(open(D + "/KRIGE_PARAMS.json"))
AN = np.array([10., 0.])


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def bin_of(rho):
    return np.clip(np.searchsorted(EDG, rho, side="right") - 1, 0, 2)


def krige_s(Q, maxn=150, exclude_pos=None, lab="e_s"):
    """Q: (n, 3) x, y, psi. Returns (mu, kriging variance)."""
    Q = np.atleast_2d(Q); rho = np.hypot(Q[:, 0] - AN[0], Q[:, 1] - AN[1]); B = bin_of(rho)
    mu = np.empty(len(Q)); var = np.empty(len(Q))
    for b in range(3):
        sel = np.where(B == b)[0]
        if not len(sel): continue
        d0 = SW[SW.b == b]; mu0, var0 = float(d0[lab].mean()), float(d0[lab].var())   # bin mean/var from all stations
        lx, ly, lp, nug = PRM[f"{lab}|{b}"]["params"]
        for i in sel:
            d = d0 if exclude_pos is None else d0[d0.pos != exclude_pos[i]]
            X = d[["x_eval", "y_eval", "psi"]].to_numpy(); y = d[lab].to_numpy(); qx, qy, qp = Q[i]
            dist = np.abs(X[:, 0] - qx) / lx + np.abs(X[:, 1] - qy) / ly + np.abs(wrap(X[:, 2] - qp)) / lp
            idx = np.argpartition(dist, maxn)[:maxn] if len(dist) > maxn else np.arange(len(dist)); Xi = X[idx]
            K = np.exp(-(np.abs(Xi[:, 0, None] - Xi[None, :, 0]) / lx + np.abs(Xi[:, 1, None] - Xi[None, :, 1]) / ly
                         + np.abs(wrap(Xi[:, 2, None] - Xi[None, :, 2])) / lp))
            k = np.exp(-dist[idx]); w = np.linalg.solve((1 - nug) * K + nug * np.eye(len(idx)), (1 - nug) * k)
            mu[i] = mu0 + w @ (y[idx] - mu0); var[i] = var0 * (1 - (1 - nug) * w @ k)
    return mu, var


XS = np.sort(SW.x_eval.unique()); YS = np.sort(SW.y_eval.unique()); PS = np.radians(np.sort(SW.yaw_deg.unique()))
_G = SW.pivot_table(index=["x_eval", "y_eval"], columns="yaw_deg", values="e_s")


def linear_s(Q):
    """trilinear on the station grid (x 0.45 m, y 5 lines, psi 10 deg periodic); outside the grid: clamp."""
    Q = np.atleast_2d(Q); out = np.empty(len(Q)); yaws = np.sort(SW.yaw_deg.unique())
    G = np.stack([_G.loc[(xx, yy)].reindex(yaws).to_numpy() for xx in XS for yy in YS]).reshape(len(XS), len(YS), len(yaws))
    for n, (x, y, p) in enumerate(Q):
        x = np.clip(x, XS[0], XS[-1]); y = np.clip(y, YS[0], YS[-1])
        i = min(np.searchsorted(XS, x, "right") - 1, len(XS) - 2); j = min(np.searchsorted(YS, y, "right") - 1, len(YS) - 2)
        tx = (x - XS[i]) / (XS[i + 1] - XS[i]); ty = (y - YS[j]) / (YS[j + 1] - YS[j])
        pd_ = np.degrees(wrap(p)); k = int(np.floor((pd_ - yaws[0]) / 10.)) % len(yaws); tp = ((pd_ - yaws[0]) / 10.) % 1.0; k1 = (k + 1) % len(yaws)
        v = 0.
        for a, wa in ((i, 1 - tx), (i + 1, tx)):
            for b, wb in ((j, 1 - ty), (j + 1, ty)):
                v += wa * wb * ((1 - tp) * G[a, b, k] + tp * G[a, b, k1])
        out[n] = v
    return out
