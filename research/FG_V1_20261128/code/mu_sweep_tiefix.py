"""mu_sweep with the Snowball near-tie neighbour selection (results/stage45/provenance/near_tie.patch), as a separate module.
code/mu_sweep.py stays the frozen f7e6088 version; this module is used by the U-stage code (T1 and U+krig arms) so that
those arms reproduce the Snowball P2 runs. Cutoff ties within 1e-12 (relative) are resolved by sweep row order."""
import numpy as np
import mu_sweep as _base
from mu_sweep import SW, PRM, AN, EDG, wrap, bin_of, linear_s  # noqa: F401

NEIGHBOR_TIE_RTOL = 1e-12


def nearest_indices(dist, maxn):
    if len(dist) <= maxn or maxn == 0:
        return np.arange(min(len(dist), maxn))
    cutoff = np.partition(dist, maxn - 1)[maxn - 1]
    tol = NEIGHBOR_TIE_RTOL * max(1.0, cutoff)
    closer = dist < cutoff - tol
    nearest = np.flatnonzero(closer)
    tied = np.flatnonzero(~closer & (dist <= cutoff + tol))
    return np.sort(np.concatenate((nearest, tied[:maxn - len(nearest)])))


def krige_s(Q, maxn=150, exclude_pos=None, lab="e_s"):
    Q = np.atleast_2d(Q); rho = np.hypot(Q[:, 0] - AN[0], Q[:, 1] - AN[1]); B = bin_of(rho)
    mu = np.empty(len(Q)); var = np.empty(len(Q))
    for b in range(3):
        sel = np.where(B == b)[0]
        if not len(sel): continue
        d0 = SW[SW.b == b]; mu0, var0 = float(d0[lab].mean()), float(d0[lab].var())
        lx, ly, lp, nug = PRM[f"{lab}|{b}"]["params"]
        for i in sel:
            d = d0 if exclude_pos is None else d0[d0.pos != exclude_pos[i]]
            X = d[["x_eval", "y_eval", "psi"]].to_numpy(); y = d[lab].to_numpy(); qx, qy, qp = Q[i]
            dist = np.abs(X[:, 0] - qx) / lx + np.abs(X[:, 1] - qy) / ly + np.abs(wrap(X[:, 2] - qp)) / lp
            idx = nearest_indices(dist, maxn); Xi = X[idx]
            K = np.exp(-(np.abs(Xi[:, 0, None] - Xi[None, :, 0]) / lx + np.abs(Xi[:, 1, None] - Xi[None, :, 1]) / ly
                         + np.abs(wrap(Xi[:, 2, None] - Xi[None, :, 2])) / lp))
            k = np.exp(-dist[idx]); w = np.linalg.solve((1 - nug) * K + nug * np.eye(len(idx)), (1 - nug) * k)
            mu[i] = mu0 + w @ (y[idx] - mu0); var[i] = var0 * (1 - (1 - nug) * w @ k)
    return mu, var
