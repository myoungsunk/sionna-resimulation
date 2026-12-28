"""Scalar (numba) copy of the default filter F of kernj.py (exact derivative, ZUPT off) with a variance multiplier per s update, plus branching. check(): must equal the untouched kernj.py."""
import os; os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np, sys
from numba import njit, prange
from pathlib import Path
DATA = os.environ.get('AW_DATA', '/home/user/w/data.npz'); Z = np.load(DATA, allow_pickle=False); DR = [str(q) for q in Z['drives']]
GRP = lambda n: {'B': 'Loop', 'c2orig': 'Zigzag'}.get(n, n); GROUPS = list(dict.fromkeys(map(GRP, DR)))
b0, b1, lo, hi, H, AX, AY, GATE = (float(Z[k]) for k in ('b0', 'b1', 'lo', 'hi', 'H', 'AX', 'AY', 'GATE')); TB, VR, VS, VK, KN = (np.ascontiguousarray(Z[k], float) for k in ('prof', 'vr', 'vs', 'VK', 'KNOT')); SL = np.diff(TB, axis=1)/np.diff(KN)
ARW = np.deg2rad(.08); BGRW = np.deg2rad(.0003)**2; RBRW = .01**2/100; D = 180/np.pi
@njit(cache=True)
def seg(q, kn):
    q = min(max(q, kn[0]), kn[-1]); i = min(max(np.searchsorted(kn, q, side='right')-1, 0), len(kn)-2); return i, (q-kn[i])/(kn[i+1]-kn[i])
@njit(cache=True)
def wrap(a): return (a+np.pi) % (2*np.pi)-np.pi
@njit(cache=True)
def prop(s, P, dt, ds, dm):
    dp = dm-s[3]*dt; pm = s[2]+dp/2; c, d = np.cos(pm), np.sin(pm); s[0] += ds*c; s[1] += ds*d; s[2] += dp; f0, f1 = -ds*d, ds*c
    for j in range(5): P[0, j] += f0*P[2, j]; P[1, j] += f1*P[2, j]; P[2, j] -= dt*P[3, j]
    for j in range(5): P[j, 0] += f0*P[j, 2]; P[j, 1] += f1*P[j, 2]; P[j, 2] -= dt*P[j, 3]
    qs = (.01*ds)**2+1e-8; cc = qs*c*d; P[0, 0] += qs*c*c+1e-8; P[1, 1] += qs*d*d+1e-8; P[0, 1] += cc; P[1, 0] += cc; P[2, 2] += ARW**2*dt+(.01*dm)**2; P[3, 3] += BGRW*dt; P[4, 4] += RBRW*dt
@njit(cache=True)
def upd(s, P, h, nu, R, m, gx, mode):
    """gate with the nominal S; gain with R*m. mode 0 normal. 1: state gain with m, P as with m=1. 2: state gain as m=1, P with m. 3/4/5: P as m=1, only the psi / bg / x,y,br row of the state gain uses m."""
    PH = np.zeros(5); S = R
    for i in range(5):
        for j in range(5): PH[i] += P[i, j]*h[j]
    for j in range(5): S += PH[j]*h[j]
    ni = nu*nu/S; ok = ni <= gx
    if ok:
        Sm = S+R*(m-1.); 
        for i in range(5):
            a = Sm if mode in (0, 1) or (mode == 3 and i == 2) or (mode == 4 and i == 3) or (mode == 5 and i in (0, 1, 4)) else S; s[i] += PH[i]/a*nu
        a = Sm if mode in (0, 2) else S
        for i in range(5):
            for j in range(5): P[i, j] -= PH[i]*PH[j]/a
        for i in range(5):
            for j in range(i): v = .5*(P[i, j]+P[j, i]); P[i, j] = v; P[j, i] = v
    return ni, S, PH[2], ok
@njit(cache=True)
def rng(s, P, z, k):
    dx, dy = s[0]-AX, s[1]-AY; r2 = dx*dx+dy*dy; L2 = r2+H*H; L = np.sqrt(L2); J = 1/L+2*b1*H*H/(L2*L2); i, w = seg(np.sqrt(r2), VK); R = (VR[i]*(1-w)+VR[i+1]*w)*k; h = np.array([dx*J, dy*J, 0., 0., 1.]); return upd(s, P, h, z-(L+b0+b1*r2/L2+s[4]), R, 1., GATE, 0)
@njit(cache=True)
def pol(s, P, z, k, m, mode):
    dx, dy = s[0]-AX, s[1]-AY; i, w = seg(np.hypot(dx, dy), VK); R = (VS[i]*(1-w)+VS[i+1]*w)*k; inr = dx > lo and dx < hi; i, w = seg(min(max(dx, lo), hi), KN); c = TB[0, i]*(1-w)+TB[0, i+1]*w; a = TB[1, i]*(1-w)+TB[1, i+1]*w; b = TB[2, i]*(1-w)+TB[2, i+1]*w
    C, S = np.cos(2*s[2]), np.sin(2*s[2]); h = np.array([SL[0, i]+SL[1, i]*C+SL[2, i]*S if inr else 0., 0., 2*(b*C-a*S), 0., 0.]); nu = z-(c+a*C+b*S); ni, Sn, ph, ok = upd(s, P, h, nu, R, m, GATE, mode); return ni, Sn, ph, ok, nu, R, h[2]
P0 = np.diag([.01, .01, np.deg2rad(3.)**2, np.deg2rad(.03)**2, .01])
@njit(cache=True)
def full(U, X, KS, KR, x0, MM, mode, P0):
    """whole drive for every start; MM (n packets, starts). Returns motion-tick history (ticks, 5, starts), and per s epoch the state/cov before the update + (nis, S, PHpsi, ok, nu, R, Hpsi)"""
    n, N, S = len(U), len(X), len(x0); HI = np.empty((n, 5, S)); pre = np.full((N, S, 5), np.nan); pc = np.full((N, S, 5, 5), np.nan); inf = np.full((N, S, 7), np.nan); tick = np.zeros(N, np.int64)
    for q in range(S):
        s = np.zeros(5); s[:3] = x0[q]; P = P0.copy(); xi = 0; HI[0, :, q] = s
        for k in range(1, n):
            dt = U[k, 0]-U[k-1, 0]; prop(s, P, dt, U[k, 1], .5*(U[k, 2]+U[k-1, 2])*dt)
            while xi < N and X[xi, 0] <= U[k, 0]:
                if np.isfinite(X[xi, 2]): rng(s, P, X[xi, 2], KR[xi])
                if np.isfinite(X[xi, 1]):
                    pre[xi, q] = s; pc[xi, q] = P; tick[xi] = k; o = pol(s, P, X[xi, 1], KS[xi], MM[xi, q], mode)
                    inf[xi, q, 0], inf[xi, q, 1], inf[xi, q, 2], inf[xi, q, 3], inf[xi, q, 4], inf[xi, q, 5], inf[xi, q, 6] = o
                xi += 1
            HI[k, :, q] = s
    return HI, pre, pc, inf, tick
@njit(cache=True)
def roll(U, X, KS, KR, xi, k, s, P, ge, gk, R3, nmax, eh, ep, chan, post):
    """go on from the state just after the s update of packet xi-1 inside tick k, F rules. ge: index of the first 1 s mark, marks gk (tick per mark), R3 reference at the marks. eh, ep: squared heading (deg2) and position (m2) error at the marks.
    chan (3,): heading change by -bg dt, by range updates, by s updates up to each mark -> chan[mark, :]"""
    N = len(X); j = 0; cb = cr = cs = 0.
    while True:
        while xi < N and X[xi, 0] <= U[k, 0]:
            if np.isfinite(X[xi, 2]): a = s[2]; rng(s, P, X[xi, 2], KR[xi]); cr += s[2]-a
            if np.isfinite(X[xi, 1]): a = s[2]; pol(s, P, X[xi, 1], KS[xi], 1., 0); cs += s[2]-a
            xi += 1
        while j < nmax and gk[j] == k:
            e = D*wrap(s[2]-R3[j, 2]); eh[j] = e*e; ep[j] = (s[0]-R3[j, 0])**2+(s[1]-R3[j, 1])**2; chan[j, 0] = cb; chan[j, 1] = cr; chan[j, 2] = cs; post[j, 0] = s[2]; post[j, 1] = s[3]; post[j, 2] = P[2, 2]; j += 1
        if j >= nmax or k+1 >= len(U): return j
        k += 1; dt = U[k, 0]-U[k-1, 0]; cb -= s[3]*dt; prop(s, P, dt, U[k, 1], .5*(U[k, 2]+U[k-1, 2])*dt)
def drive(n, kap='sweep', shift=0.):
    U, X, T, x0 = (np.ascontiguousarray(Z[f'{n}_{q}']) for q in ('U', 'X', 'T', 'x0')); X = X.copy(); X[:, 0] += shift; return U, X, T, x0, np.ascontiguousarray(Z[f'{n}_ks_{kap}']), np.ascontiguousarray(Z[f'{n}_kr_{kap}'])
def marks(U, T, t, H_):
    """tick and reference at t+1..t+H for every t; complete = all marks inside the drive and the reference"""
    g = t[:, None]+np.arange(1, H_+1); return np.searchsorted(U[:, 0], g, 'right')-1, np.stack([np.interp(g, T[:, 0], T[:, j]) for j in (1, 2, 3)], -1), (g <= min(U[-1, 0], T[-1, 0])).sum(1)
def grid(U, T, HI):
    """score of score1s.py: 1 s grid, RMSE heading deg and position cm per start"""
    g = U[0, 0]+np.arange(1, int(np.floor(U[-1, 0]-U[0, 0]))+1); k = np.searchsorted(U[:, 0], g, 'right')-1; i = np.searchsorted(T[:, 0], g); gap = np.diff(T[:, 0])[np.clip(i-1, 0, len(T)-2)]; v = (g >= T[0, 0]) & (g <= T[-1, 0]) & (gap <= .5) & (g-U[k, 0] <= 1)
    R = np.stack([np.interp(g[v], T[:, 0], T[:, j]) for j in (1, 2, 3)], 1); e = HI[k[v], :3]-R[:, :, None]; h = np.rad2deg((e[:, 2]+np.pi) % (2*np.pi)-np.pi); return np.sqrt((h**2).mean(0)), 100*np.sqrt((e[:, 0]**2+e[:, 1]**2).mean(0)), g[v], h
def run(n, MM=None, mode=0, kap='sweep', shift=0.):
    U, X, T, x0, ks, kr = drive(n, kap, shift); MM = np.ones((len(X), len(x0))) if MM is None else np.ascontiguousarray(MM, float); o = full(U, X, ks, kr, x0, MM, mode, P0); return (U, X, T), o, grid(U, T, o[0])
if __name__ == '__main__':
    import time
    for n in DR:
        t = time.time(); w = [0.]
        for kap in ('sweep', 'online', 'online_start'): _, o, g = run(n, kap=kap); d = o[0][:, :3]-Z[f'{n}_hist_{kap}']; w.append(np.abs(d).max())
        print(n, 'max |state difference| to kernj.py', max(w), 'F 1 s heading', np.median(run(n)[2][0]).round(4), 's epochs', int(np.isfinite(o[3][:, 0, 0]).sum()), round(time.time()-t, 1), 's', flush=True)
