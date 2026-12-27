"""Independent helpers for Stage 0. Does not import the kit."""
from pathlib import Path
import numpy as np, pandas as pd
from scipy.interpolate import CubicSpline
S0 = Path(__file__).resolve().parents[1]; OUT = S0/'out'
KIT = S0.parent/'kit_in'/'PALO_validation_kit'; NEW = OUT/'screen_output'
B = S0/'src/repo/research/awpl_rotation_info_20261221/results'
A = S0/'src/repo_A/research/awpl_heading_rmse_vs_axes_20261221'
ROUTES = ['Loop', 'Zigzag', 'B']; CAND = [0, 20, 22.5, 25, 45, -45, -25, -22.5, -20]
XG = np.round(np.arange(75)*.1-3.6, 10); YG = np.round(np.arange(19)*.1-.9, 10); PG = np.arange(72)*5.

def load():
    d = pd.read_csv(B/'meas_drive_epochs.csv.gz'); g = pd.read_csv(B/'sim_grid_los.csv.gz')
    # explicit placement by coordinate, not by row order
    i = np.rint((g.dx_m+3.6)*10).astype(int); j = np.rint((g.dy_m+.9)*10).astype(int); k = np.rint(g.psi_deg/5).astype(int)
    G = {}
    for f in ('s', 'Hs_g', 'ds_dpsi', 'ds_drho', 'R_ss'):
        w = np.full((75, 19, 72), np.nan); w[i, j, k] = g[f]; assert np.isfinite(w).all(); G[f] = w
    return d, G

def W(nodes, x, bc, nu=0):
    """Matrix mapping nodal values to spline values at x."""
    if bc == 'linear':
        x = np.asarray(x); i = np.clip(np.searchsorted(nodes, x, 'right')-1, 0, len(nodes)-2); f = (x-nodes[i])/(nodes[i+1]-nodes[i])
        M = np.zeros((len(x), len(nodes))); r = np.arange(len(x)); M[r, i] = 1-f; M[r, i+1] = f; return M
    return CubicSpline(nodes, np.eye(len(nodes)), bc_type=bc)(x, nu)

def Wper(nodes, a, nu=0, kind='cubic'):
    """Periodic (360 deg) interpolation weights, arbitrary sorted nodes."""
    n = np.r_[nodes, nodes[0]+360]; E = np.vstack([np.eye(len(nodes)), np.eye(len(nodes))[:1]]); a = (np.asarray(a)-nodes[0]) % 360+nodes[0]
    if kind == 'linear':
        return W(n, a, 'linear') @ E
    return CubicSpline(n, E, bc_type='periodic')(a, nu)

def Wfft(a):
    """Trigonometric interpolation on the 72 uniform nodes."""
    m = np.arange(1, 36); th = np.deg2rad(np.asarray(a)[:, None]-PG[None])
    return (1+2*sum(np.cos(k*th) for k in m)+np.cos(36*th))/72

def profile(w, x, y, bc='clamped', nx=0, ny=0):
    """q(x_i, y_i, psi_k). clamped = zero end slope = ndimage mode 'mirror'."""
    a = W(XG, x, bc, nx); b = W(YG, y, bc, ny)
    return np.einsum('ib,ibk->ik', b, np.einsum('ia,abk->ibk', a, w, optimize=True), optimize=True)

def metrics(J, d, roll=True, phase=0.):
    """J (N, angles) -> dict of per-angle arrays, all independent of the kit."""
    m = {}; t = d.t.to_numpy(); p05 = []; w60 = []; rr = {30: [], 60: [], 90: []}
    for r in ROUTES:
        i = np.flatnonzero(d.route == r); q = J[i]; tt = t[i]; m[r] = q.mean(0); p05.append(np.percentile(q, 5, axis=0))
        k = np.floor((tt-phase)/60); w60.append(np.min([q[k == u].mean(0) for u in np.unique(k) if (k == u).sum() >= 30], axis=0))
        if roll:
            for L in rr:
                for a in range(int(np.ceil(tt[0])), int(np.floor(tt[-1]-L))+1):
                    s = (tt >= a) & (tt < a+L)
                    if s.sum() >= 30: rr[L].append(q[s].mean(0))
    m['equal'] = np.mean([m[r] for r in ROUTES], 0); m['worst_mean'] = np.min([m[r] for r in ROUTES], 0)
    m['P05'] = np.min(p05, 0); m['w60'] = np.min(w60, 0)
    if roll: m.update({f'roll{L}': np.min(v, 0) for L, v in rr.items()})
    return m
