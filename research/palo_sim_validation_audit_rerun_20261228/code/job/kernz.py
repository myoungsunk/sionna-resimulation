"""C6 EKF (code/ekf.py), vectorised over configurations x 20 seeds. Same propagation, update order, gate and scoring."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np
from calib import C6, CFG, KNOT, H
import range_valid
AX, AY = CFG['geometry']['drive_anchor_m']; SEEDS = CFG['filter']['seeds']; GATE = CFG['filter']['gate_nis']
VK = np.array(CFG['covariance']['horizontal_knots_m']); NC = len(SEEDS)
wrap = lambda a: (a+np.pi) % (2*np.pi)-np.pi
_IN = {}
def load(route):
    if route not in _IN:
        with np.load(C6/'inputs'/f'{route}.npz', allow_pickle=False) as f: U, X, T, (t0, t1) = f['U'], f['X'], f['Tr'], f['win']
        _IN[route] = (U[(U[:, 0] >= t0) & (U[:, 0] <= t1)], X[(X[:, 0] >= t0) & (X[:, 0] <= t1)], T)
    return _IN[route]
def seg(q, kn):
    q = np.clip(q, kn[0], kn[-1]); i = np.clip(np.searchsorted(kn, q, side='right')-1, 0, len(kn)-2)
    return i, (q-kn[i])/(kn[i+1]-kn[i])

def run(route, cfgs, trace=False, init=None, P0h=3.0, tag=None, zupt=None, zsd=.03):
    """cfgs: list of dict(b0, b1, rr (3,), ss (3,), prof (6,22), lo, hi, use_r, use_s[, grid]). grid = (gx, gy, coef(3,nx,ny)) enables h_s(x,y,psi)."""
    U, X, T = load(route); N = len(cfgs); S = N*NC; rep = lambda k: np.repeat(np.array([c[k] for c in cfgs], float), NC, axis=0)
    ci = np.repeat(np.arange(N), NC)
    b0, b1, rr, ss, lo, hi = (rep(k) for k in ('b0', 'b1', 'rr', 'ss', 'lo', 'hi')); ur, us = rep('use_r') > 0, rep('use_s') > 0
    hm = cfgs[0].get('hm', [2]); nc = 2*len(hm)+1; aug = cfgs[0].get('aug'); two_d = cfgs[0].get('grid') is not None; col = np.arange(S)
    if two_d: gx, gy = cfgs[0]['grid'][:2]; TB = np.stack([c['grid'][2] for c in cfgs]).transpose(1, 0, 2, 3)
    else: TB = np.stack([c['prof'] for c in cfgs]).transpose(1, 0, 2)          # 2*nc, N, 22
    tt, tx, ty, tp = T.T; rng = [np.random.default_rng(s) for s in SEEDS]; a = U[0, 0]
    d = lambda sd: np.array([g.normal(0, sd) for g in rng])
    x0, y0, p0 = np.interp(a, tt, tx), np.interp(a, tt, ty), np.interp(a, tt, tp); x0, y0, p0 = init(x0, y0, p0) if init else (x0, y0, p0); x = np.tile(x0+d(.1), N); y = np.tile(y0+d(.1), N)
    psi = np.tile(p0+d(np.deg2rad(3)), N)
    bg, br = np.zeros(S), np.zeros(S); d0, gg = np.zeros(S), np.zeros(S); st = [x, y, psi, bg, br, d0, gg]; NS = 7 if aug else 5
    P = np.zeros((NS, NS, S)); P[0, 0] = P[1, 1] = .01; P[2, 2] = np.deg2rad(P0h)**2; P[3, 3] = np.deg2rad(.03)**2; P[4, 4] = .01
    if aug: P[5, 5] = aug[0]**2; P[6, 6] = aug[1]**2
    ARW = np.deg2rad(.08); bgrw = np.deg2rad(.0003)**2; rbrw = .01**2/100
    ut, ud, uw = U.T; xt, zs, zr = X.T; xi = 0; n = 0
    seh = np.zeros(S); sxy = np.zeros(S); m30 = np.zeros(S); m90 = np.zeros(S); sne = np.zeros(S); rej = np.zeros((2, N)); nis = np.zeros((2, N)); nu_ = np.zeros(2); trc = []; half = .5*(max(U[0, 0], X[0, 0])+min(U[-1, 0], X[-1, 0])); s2 = np.zeros(S); sa = np.zeros(S); sg = np.zeros(S); n2 = 0
    def upd(idx, h, nu, R, on, q):
        PH = sum(P[:, j]*h[j] for j in idx); Sn = sum(PH[j]*h[j] for j in idx)+R; ni = nu*nu/Sn; ok = (ni <= GATE) & on
        nis[q] += np.bincount(ci, ni*on, N); rej[q] += np.bincount(ci, (ni > GATE) & on, N); nu_[q] += 1
        K = PH/Sn*ok
        for j in range(NS): st[j] += K[j]*nu
        P[...] -= K[:, None]*PH[None]; P[...] = .5*(P+P.transpose(1, 0, 2))
    for k in range(1, len(U)):
        dt = ut[k]-ut[k-1]; ds = ud[k]; dm = .5*(uw[k]+uw[k-1])*dt
        dp = dm-bg*dt; pm = psi+dp/2; c, s = np.cos(pm), np.sin(pm); x += ds*c; y += ds*s; psi += dp
        f0, f1 = -ds*s, ds*c
        P[0] += f0*P[2]; P[1] += f1*P[2]; P[2] -= dt*P[3]; P[:, 0] += f0*P[:, 2]; P[:, 1] += f1*P[:, 2]; P[:, 2] -= dt*P[:, 3]
        qs = (.01*ds)**2+1e-8; cs = qs*c*s
        P[0, 0] += qs*c*c+1e-8; P[1, 1] += qs*s*s+1e-8; P[0, 1] += cs; P[1, 0] += cs; P[2, 2] += ARW**2*dt+(.01*dm)**2; P[3, 3] += bgrw*dt; P[4, 4] += rbrw*dt
        if aug:
            f = np.exp(-abs(ds)/aug[2]); d0 *= f; gg *= f; P[5:] *= f; P[:, 5:] *= f; P[5, 5] += aug[0]**2*(1-f*f); P[6, 6] += aug[1]**2*(1-f*f)
        if zupt is not None and zupt[k]:
            Sn = P[3, 3]+np.deg2rad(zsd)**2; K = P[:, 3]/Sn; nz = uw[k]-bg
            for j in range(NS): st[j] += K[j]*nz
            P -= K[:, None]*P[3][None].copy(); P[...] = .5*(P+P.transpose(1, 0, 2))
        while xi < len(X) and xt[xi] <= ut[k]:
            t, z1, z2 = xt[xi], zs[xi], zr[xi]; xi += 1
            range_valid.check([z2])
            if .5 < z2 < 15:
                dx, dy = x-AX, y-AY; r2 = dx*dx+dy*dy; L2 = r2+H*H; L = np.sqrt(L2); J = 1/L+2*b1*H*H/(L2*L2)
                i, w = seg(np.sqrt(r2), VK); R = rr[col, i]*(1-w)+rr[col, i+1]*w
                upd((0, 1, 4), {0: dx*J, 1: dy*J, 4: 1.0}, z2-(L+b0+b1*r2/L2+br), R, ur, 0)
            if np.isfinite(z1):
                dx, dy = x-AX, y-AY; i, w = seg(np.hypot(dx, dy), VK); R = ss[col, i]*(1-w)+ss[col, i+1]*w
                bv = [np.ones(S)]; bd = [np.zeros(S)]
                for h in hm: c_, s_ = np.cos(h*psi), np.sin(h*psi); bv += [c_, s_]; bd += [-h*s_, h*c_]
                e = lambda q, B: sum(q[j]*B[j] for j in range(nc))
                if two_d:
                    i, w = seg(dx, gx); j, v = seg(dy, gy); A = TB[:, ci, i, j]; B = TB[:, ci, i+1, j]; C = TB[:, ci, i, j+1]; D = TB[:, ci, i+1, j+1]
                    q = (A*(1-w)+B*w)*(1-v)+(C*(1-w)+D*w)*v; qx = ((B-A)*(1-v)+(D-C)*v)/(gx[1]-gx[0]); qy = ((C-A)*(1-w)+(D-B)*w)/(gy[1]-gy[0])
                    upd((0, 1, 2), {0: e(qx, bv), 1: e(qy, bv), 2: e(q, bd)}, z1-e(q, bv), R, us, 1)
                else:
                    inr = (dx > lo) & (dx < hi); i, w = seg(np.clip(dx, lo, hi), KNOT); q = TB[:, ci, i]*(1-w)+TB[:, ci, i+1]*w
                    hv = e(q, bv); hx = np.where(inr, e(q[nc:], bv), 0.); hp = e(q, bd)
                    if aug: m = hv-q[0]; upd((0, 2, 5, 6), {0: hx, 2: (1+gg)*hp, 5: 1.0, 6: m}, z1-(q[0]+d0+(1+gg)*m), R, us, 1)
                    else: upd((0, 2), {0: hx, 2: hp}, z1-hv, R, us, 1)
            ex, ey, eh = x-np.interp(t, tt, tx), y-np.interp(t, tt, ty), wrap(psi-np.interp(t, tt, tp)); n += 1
            sg += eh
            if t >= half: s2 += eh*eh; sa += wrap(eh-np.pi)**2; n2 += 1
            ah = np.abs(eh); seh += eh*eh; sxy += ex*ex+ey*ey; m30 += ah > np.pi/6; m90 += ah > np.pi/2
            E = np.stack([ex, ey, eh], 1); sne += np.einsum('si,si->s', E, np.linalg.solve(P[:3, :3].transpose(2, 0, 1), E[..., None])[..., 0])
            if trace: trc.append((t, eh.copy(), np.stack([ex, ey])))
    g = lambda a: a.reshape(N, NC)
    out = dict(head=g(np.rad2deg(np.sqrt(seh/n))), xy=g(100*np.sqrt(sxy/n)), mir=g(m30/n > .1), m90=g(m90/n), nees=g(sne/n), rej=rej/np.maximum(nu_, 1)[:, None]/NC, nis=nis/np.maximum(nu_, 1)[:, None]/NC)
    out['h2'] = g(np.rad2deg(np.sqrt(s2/n2))); out['h2pi'] = g(np.rad2deg(np.sqrt(sa/n2))); out['mean'] = g(np.rad2deg(sg/n))
    if trace: out['trace'] = (np.array([q[0] for q in trc]), np.array([q[1] for q in trc]), np.array([q[2] for q in trc]))
    return out
def cfg(c, use_r=1, use_s=1, rng=None, var=None, aug=None):
    """rng: calibration dict that supplies the range model and V_r, kappa_r; var: the one that supplies V_s, kappa_s (default: c itself)."""
    r, v = rng or c, var or c
    return dict(b0=r['b0'], b1=r['b1'], rr=r['kr']*r['vr'], ss=v['ks']*v['vs'], prof=c['prof'], lo=c['lo'], hi=c['hi'], hm=c['hm'], grid=c['grid'], use_r=use_r, use_s=use_s, aug=aug)
