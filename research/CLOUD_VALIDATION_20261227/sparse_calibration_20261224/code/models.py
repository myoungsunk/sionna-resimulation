"""Observation models h_s(dx, psi) fitted to retained visits only. coef(q) -> (columns, len(q)); columns = 1, cos kpsi, sin kpsi for k in hm."""
import numpy as np, pandas as pd
from pathlib import Path
from calib import KNOT, H, VST, AY_MAP, C6
sin_t = lambda d: d/np.sqrt(d*d+H*H)
def bas(p, hm): return np.stack([np.ones_like(p)]+[f(k*p) for k in hm for f in (np.cos, np.sin)], 1)
# LoS-only model from HFSS far fields (awpl_rotation_info_20261221): c0, a, b on a (dx, dy) grid
_g = pd.read_csv(Path(__file__).parent/'sim_grid_los.csv.gz', usecols=['dx_m', 'dy_m', 'psi_deg', 's']).sort_values(['dx_m', 'dy_m', 'psi_deg'])
GX, GY = np.sort(_g.dx_m.unique()), np.sort(_g.dy_m.unique()); _p = np.sort(_g.psi_deg.unique())
_S = _g.s.to_numpy().reshape(len(GX), len(GY), len(_p)); _B = bas(np.deg2rad(_p), [2])
LOS2 = np.einsum('kp,xyp->kxy', np.linalg.pinv(_B), _S); LOSFIT = np.sqrt(np.mean((np.einsum('pk,kxy->xyp', _B, LOS2)-_S)**2))
_B9 = bas(np.deg2rad(_p), [1, 2, 3, 4]); LOS9 = np.einsum('kp,xyp->kxy', np.linalg.pinv(_B9), _S)
_L9 = LOS9[:, :, np.argmin(np.abs(GY))]
def shift9(L, D):    # d + g*s_LoS(psi - delta), with D = (d, g cos 2delta, g sin 2delta)
    g, dl = np.hypot(D[1], D[2]), .5*np.arctan2(D[2], D[1]); out = [L[0]*g+D[0]]
    for k in (1, 2, 3, 4): a, b = L[2*k-1], L[2*k]; c, s = np.cos(k*dl), np.sin(k*dl); out += [g*(a*c-b*s), g*(a*s+b*c)]
    return np.stack(out)
_L0 = LOS2[:, :, np.argmin(np.abs(GY))]
def los(d): return np.stack([np.interp(d, GX, r) for r in _L0])
def dip(d):    # crossed ideal dipoles, anchor axis -45 deg, transverse projection I - l l^T
    lx2 = np.square(d)/(np.square(d)+H*H); psi0 = -(np.arctan2(1, 1-lx2)-np.pi/4); return np.stack([0*d, np.cos(2*psi0), np.sin(2*psi0)])
HM = dict(K3=[2], K5a=[1, 2], K5b=[2, 4], K7=[1, 2, 4], K9=[1, 2, 3, 4], K3S=[1, 2, 4], Q3=[2], Lconst=[2], Linterp=[2], L2D=[2], Dipole=[2], LF=[1, 2, 3, 4], LF2D=[1, 2, 3, 4])
STATIONWISE = ('K3', 'K5a', 'K5b', 'K7', 'K9')
def lsq(A, y): return np.linalg.lstsq(A, y, rcond=None)[0]
class Fit:
    def __init__(s, V, model, merge):
        """V: retained visits; merge: average visits of the same station (final model), not inside held-out folds (as in C6)."""
        s.m = model; s.hm = HM[model]; st = np.array([v['st'] for v in V])
        def nodes(f):
            x = np.array([v['dx'] for v in V]); C = np.array([f(v) for v in V])
            if merge: u = np.unique(st); x = np.array([x[st == k].mean() for k in u]); C = np.array([C[st == k].mean(0) for k in u])
            o = np.argsort(x, kind='stable'); return x[o], C[o]
        if model in STATIONWISE: s.x, s.C = nodes(lambda v: lsq(bas(v['p'], s.hm), v['sp']))
        elif model == 'K3S':
            n = len(V); N = sum(len(v['p']) for v in V); A = np.zeros((N, 3*n+4)); y = np.zeros(N); i = 0
            for j, v in enumerate(V):
                k = slice(i, i+len(v['p'])); i = k.stop; A[k, 3*j:3*j+3] = bas(v['p'], [2]); w = sin_t(v['px'])
                A[k, -4], A[k, -3] = w*np.cos(v['p']), w*np.sin(v['p']); A[k, -2], A[k, -1] = np.cos(4*v['p']), np.sin(4*v['p']); y[k] = v['sp']
            t = lsq(A, y); s.sh = t[-4:]; it = iter(range(n)); s.x, s.C = nodes(lambda v: t[3*(j := next(it)):3*j+3])
        else:
            P = np.concatenate([v['p'] for v in V]); X = np.concatenate([v['px'] for v in V]); y = np.concatenate([v['sp'] for v in V]); B = bas(P, [2])
            if model == 'Q3':
                s.deg = min(2, len(np.unique(st))-1); w = sin_t(X); s.t = lsq(np.concatenate([B*w[:, None]**k for k in range(s.deg+1)], 1), y).reshape(s.deg+1, 3)
            else:
                s.base = dip if model == 'Dipole' else los
                def q(p, x, y):
                    B = bas(p, [2]); L = s.base(x); f = L[0]
                    A = np.stack([np.ones_like(p), B[:, 1]*L[1]+B[:, 2]*L[2], -B[:, 1]*L[2]+B[:, 2]*L[1]], 1); return lsq(A, y-f)   # d, Re q, Im q
                if model == 'Linterp': s.x, s.C = nodes(lambda v: q(v['p'], v['px'], v['sp']))
                else: s.x, s.C = np.zeros(1), q(P, X, y)[None]
    def _apply(s, L, D): return np.stack([L[0]+D[0], D[1]*L[1]-D[2]*L[2], D[1]*L[2]+D[2]*L[1]])
    def coef(s, d):
        d = np.asarray(d, float)
        if s.m == 'Q3': w = sin_t(d); return sum(s.t[k][:, None]*w**k for k in range(s.deg+1))
        D = np.stack([np.interp(d, s.x, c) for c in s.C.T])
        if s.m in STATIONWISE: return D
        if s.m == 'K3S': w = sin_t(d); o = np.ones_like(d); return np.stack([D[0], s.sh[0]*w, s.sh[1]*w, D[1], D[2], s.sh[2]*o, s.sh[3]*o])
        if s.m in ('LF', 'LF2D'): return shift9(np.stack([np.interp(d, GX, r) for r in _L9]), D)
        return s._apply(s.base(d), D)
    def pred(s, d, p): return (bas(p, s.hm)*s.coef(d).T).sum(1)
    def prof(s):
        """Coefficient and gradient profiles on the 22 common knots, plus the interval with non-zero spatial derivative."""
        v = s.coef(KNOT)
        if s.m in STATIONWISE:      # C6 rule: station gradients interpolated separately
            G = np.zeros_like(s.C) if len(s.x) == 1 else np.gradient(s.C, s.x, axis=0)
            return np.concatenate([v, np.stack([np.interp(KNOT, s.x, g) for g in G.T])]), s.x[0], s.x[-1]
        return np.concatenate([v, np.gradient(v, KNOT, axis=1)]), KNOT[0], KNOT[-1]
    def grid(s): return GX, GY, shift9(LOS9, s.C[0]) if s.m == 'LF2D' else s._apply(LOS2, np.broadcast_to(s.C[0][:, None, None], LOS2.shape))
