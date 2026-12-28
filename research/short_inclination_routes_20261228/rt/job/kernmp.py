"""Monte Carlo version of the filter: every column has its own start error, odometry, gyro and radio noise; otherwise the equations, gate and scoring of kern.py.
run(tU, ds, w, tX, Z1, Z2, Tr, cfg, sd0): ds,w (K,S); Z1 (s), Z2 (range) (n,S), NaN = missing (same rows for all columns); cfg from kern.cfg (one configuration, or dict of (.,S) arrays via 'col')."""
import os; os.environ.setdefault('OPENBLAS_NUM_THREADS', '1'); import numpy as np
from kern import seg, wrap, GATE, VK, KNOT
def run(tU, DS, W, tX, Z1, Z2, Tr, cs, ci, start, use_r=True, use_s=True, geo=None, mask=None, pol='all'):
    """cs: list of calibration dicts, ci: calibration index of each column; start (3,S); mask (n,) optional: epochs scored separately"""
    AX, AY, H = geo; S = DS.shape[1]; T = lambda k: np.stack([np.asarray(c[k], float) for c in cs])[ci]; b0, b1, rr, ss, lo, hi = (T(k) for k in ('b0', 'b1', 'rr', 'ss', 'lo', 'hi')); TB = np.stack([c['prof'] for c in cs]).transpose(1, 0, 2); col = np.arange(S)
    x, y, psi = (start[i].copy() for i in range(3)); bg, br = np.zeros(S), np.zeros(S); st = [x, y, psi, bg, br]; P = np.zeros((5, 5, S)); P[0, 0] = P[1, 1] = .01; P[2, 2] = np.deg2rad(3)**2; P[3, 3] = np.deg2rad(.03)**2; P[4, 4] = .01
    ARW = np.deg2rad(.08); bgrw = np.deg2rad(.0003)**2; rbrw = .01**2/100; tt, tx, ty, tp = Tr.T; rx, ry, rp = (np.interp(tX, tt, v) for v in (tx, ty, tp)); xi = n = nm = 0; nd = np.zeros(S); ns = 0; seh, sxy, sne, meh, mxy = (np.zeros(S) for _ in range(5)); one = np.ones(S)
    def upd(idx, h, nu, R, keep=1.):
        PH = sum(P[:, j]*h[j] for j in idx); Sn = sum(PH[j]*h[j] for j in idx)+R; ok = nu*nu/Sn <= GATE; K = PH/Sn*(ok*keep)
        for j in range(5): st[j] += K[j]*nu
        P[...] -= K[:, None]*PH[None]; P[...] = .5*(P+P.transpose(1, 0, 2))
    while xi < len(tX) and tX[xi] < tU[0]: xi += 1
    for k in range(1, len(tU)):
        dt = tU[k]-tU[k-1]; ds = DS[k]; dm = .5*(W[k]+W[k-1])*dt; dp = dm-bg*dt; pm = psi+dp/2; c, s = np.cos(pm), np.sin(pm); x += ds*c; y += ds*s; psi += dp; f0, f1 = -ds*s, ds*c
        P[0] += f0*P[2]; P[1] += f1*P[2]; P[2] -= dt*P[3]; P[:, 0] += f0*P[:, 2]; P[:, 1] += f1*P[:, 2]; P[:, 2] -= dt*P[:, 3]
        qs = (.01*ds)**2+1e-8; cc = qs*c*s; P[0, 0] += qs*c*c+1e-8; P[1, 1] += qs*s*s+1e-8; P[0, 1] += cc; P[1, 0] += cc; P[2, 2] += ARW**2*dt+(.01*dm)**2; P[3, 3] += bgrw*dt; P[4, 4] += rbrw*dt
        while xi < len(tX) and tX[xi] <= tU[k]:
            z1, z2 = Z1[xi], Z2[xi]
            if use_r and np.isfinite(z2[0]):
                dx, dy = x-AX, y-AY; r2 = dx*dx+dy*dy; L2 = r2+H*H; L = np.sqrt(L2); J = 1/L+2*b1*H*H/(L2*L2); i, w = seg(np.sqrt(r2), VK); upd((0, 1, 4), {0: dx*J, 1: dy*J, 4: one}, z2-(L+b0+b1*r2/L2+br), rr[col, i]*(1-w)+rr[col, i+1]*w)
            if use_s and np.isfinite(z1[0]):
                dx, dy = x-AX, y-AY; i, w = seg(np.hypot(dx, dy), VK); R = ss[col, i]*(1-w)+ss[col, i+1]*w; inr = (dx > lo) & (dx < hi); i, w = seg(np.clip(dx, lo, hi), KNOT); q = TB[:, ci, i]*(1-w)+TB[:, ci, i+1]*w; C, D = np.cos(2*psi), np.sin(2*psi); G = 2*(q[2]*C-q[1]*D); a45 = np.abs((np.rad2deg(psi)+45) % 90-45); dr = {'all': np.zeros(S, bool), 'axis': a45 < 7.5, 'diag': a45 > 37.5, 'flat': np.abs(G) < np.sin(np.deg2rad(15))*2*np.hypot(q[1], q[2])}[pol]; nd += dr; ns += 1
                upd((0, 2), {0: np.where(inr, q[3]+q[4]*C+q[5]*D, 0.), 2: G}, z1-(q[0]+q[1]*C+q[2]*D), R, ~dr)
            ex, ey, eh = x-rx[xi], y-ry[xi], wrap(psi-rp[xi]); n += 1; e2, p2 = eh*eh, ex*ex+ey*ey; seh += e2; sxy += p2
            if mask is not None and mask[xi]: nm += 1; meh += e2; mxy += p2
            E = np.stack([ex, ey, eh], 1); sne += np.einsum('si,si->s', E, np.linalg.solve(P[:3, :3].transpose(2, 0, 1), E[..., None])[..., 0]); xi += 1
    g = lambda a, m: np.sqrt(a/max(m, 1)); return dict(head=np.rad2deg(g(seh, n)), xy=100*g(sxy, n), nees=sne/n, head_in=np.rad2deg(g(meh, nm)), xy_in=100*g(mxy, nm), head_out=np.rad2deg(g(seh-meh, n-nm)), n=n, n_in=nm, out=nd/max(ns, 1), end=np.rad2deg(eh))
