"""Paper filter with extra observations and running log-likelihood. Columns = runs. Equations, gate, noise of kern.py."""
import os; os.environ.setdefault('OPENBLAS_NUM_THREADS', '1'); import numpy as np
from kern import seg, wrap, GATE, VK, KNOT, AX, AY
from calib import H
import range_valid
def run(U, X, Tr, c, start, Z1=None, Z2=None, ex=(), ur=True, us=True, trace=False, P0h=3., gate=GATE):
    """c: one kern.cfg dict; start (3,S). ex: list of dicts kind phi|beta|dr|anc, Z (n,S) or (n,), R variance (n,) scalar, D or pos."""
    S = start.shape[1]; n = len(X); cp = lambda z: np.broadcast_to(z if z.ndim == 2 else z[:, None], (n, S)); Z1 = cp(X[:, 1] if Z1 is None else Z1); Z2 = cp(X[:, 2] if Z2 is None else Z2); ex = [{**e, 'Z': cp(e['Z'])} for e in ex]; SL = np.diff(np.asarray(c['prof'])[:3], axis=1)/np.diff(KNOT); na = [i for i, e in enumerate(ex) if e['kind'] == 'anc']; NS = 5+len(na)
    range_valid.check(Z2, *[e['Z'] for e in ex if e['kind'] == 'anc'])
    b0, b1, rr, ss, lo, hi, TB = c['b0'], c['b1'], np.asarray(c['rr']), np.asarray(c['ss']), c['lo'], c['hi'], np.asarray(c['prof'])
    st = [start[i].astype(float).copy() for i in range(3)]+[np.zeros(S) for _ in range(NS-3)]; x, y, psi = st[:3]; bg, br = st[3], st[4]
    P = np.zeros((NS, NS, S)); P[0, 0] = P[1, 1] = .01; P[2, 2] = np.deg2rad(P0h)**2; P[3, 3] = np.deg2rad(.03)**2
    for j in range(4, NS): P[j, j] = .01
    ARW = np.deg2rad(.08); bgrw = np.deg2rad(.0003)**2; rbrw = .01**2/100; tt, tx, ty, tp = Tr.T; ut, ud, uw = U.T; xt = X[:, 0]; xi = 0; m = 0; one = np.ones(S)
    seh, sxy, s2, sa = (np.zeros(S) for _ in range(4)); n2 = 0; half = .5*(max(ut[0], xt[0])+min(ut[-1], xt[-1])); tr = []; LL = np.zeros(S); NI = np.zeros(S)
    def upd(h, nu, R):
        idx = list(h); PH = sum(P[:, j]*h[j] for j in idx); Sn = sum(PH[j]*h[j] for j in idx)+R; ni = nu*nu/Sn; good = np.isfinite(nu); ok = good & (ni <= gate); LL[good] += .5*(ni+np.log(Sn))[good]; NI[good] += ni[good]; K = np.where(ok, PH/Sn, 0); nu = np.where(ok, nu, 0)
        for j in range(NS): st[j] += K[j]*nu
        P[...] -= K[:, None]*np.where(ok, PH, 0)[None]; P[...] = .5*(P+P.transpose(1, 0, 2))
    for k in range(1, len(U)):
        dt = ut[k]-ut[k-1]; ds = ud[k]; dm = .5*(uw[k]+uw[k-1])*dt; dp = dm-bg*dt; pm = psi+dp/2; C, D = np.cos(pm), np.sin(pm); x += ds*C; y += ds*D; psi += dp; f0, f1 = -ds*D, ds*C
        P[0] += f0*P[2]; P[1] += f1*P[2]; P[2] -= dt*P[3]; P[:, 0] += f0*P[:, 2]; P[:, 1] += f1*P[:, 2]; P[:, 2] -= dt*P[:, 3]
        qs = (.01*ds)**2+1e-8; cc = qs*C*D; P[0, 0] += qs*C*C+1e-8; P[1, 1] += qs*D*D+1e-8; P[0, 1] += cc; P[1, 0] += cc; P[2, 2] += ARW**2*dt+(.01*dm)**2; P[3, 3] += bgrw*dt
        for j in range(4, NS): P[j, j] += rbrw*dt
        while xi < n and xt[xi] <= ut[k]:
            z1, z2 = Z1[xi], Z2[xi]
            def rng(ax, ay, z, j):
                dx, dy = x-ax, y-ay; r2 = dx*dx+dy*dy; L2 = r2+H*H; L = np.sqrt(L2); J = 1/L+2*b1*H*H/(L2*L2); return {0: dx*J, 1: dy*J, j: one}, z-(L+b0+b1*r2/L2+st[j]), r2
            if ur and .5 < z2[0] < 15: h, nu, r2 = rng(AX, AY, z2, 4); i, w = seg(np.sqrt(r2), VK); upd(h, nu, rr[i]*(1-w)+rr[i+1]*w)
            if us and np.isfinite(z1[0]):
                dx, dy = x-AX, y-AY; i, w = seg(np.hypot(dx, dy), VK); R = ss[i]*(1-w)+ss[i+1]*w; inr = (dx > lo) & (dx < hi); i, w = seg(np.clip(dx, lo, hi), KNOT); q = TB[:, i]*(1-w)+TB[:, i+1]*w; C, D = np.cos(2*psi), np.sin(2*psi)
                g_ = SL[:, i] if c.get('jac') == 'exact' else q[3:]; upd({0: np.where(inr, g_[0]+g_[1]*C+g_[2]*D, 0.), 2: 2*(q[2]*C-q[1]*D)}, z1-(q[0]+q[1]*C+q[2]*D), R)
            for ie, e in enumerate(ex):
                z = e['Z'][xi]
                if not np.isfinite(z[0]): continue
                kd = e['kind']; R = e['R']
                if kd in ('phi', 'beta'):
                    dx, dy = x-AX, y-AY; r2 = np.maximum(dx*dx+dy*dy, .02**2); a = np.arctan2(dy, dx); h = {0: -dy/r2, 1: dx/r2}
                    if kd == 'beta': a = a+np.pi-psi; h[2] = -one
                    upd(h, wrap(z-a), R*(r2+H*H)/r2)
                elif kd == 'dr':
                    C, D = np.cos(psi), np.sin(psi); q = e['D']/2; g = []
                    for sg in (1, -1): X1, Y1 = x+sg*q*C-AX, y+sg*q*D-AY; L = np.sqrt(X1*X1+Y1*Y1+H*H); g.append((L, X1/L, Y1/L, sg*q*(-X1*D+Y1*C)/L))
                    upd({j: g[0][j+1]-g[1][j+1] for j in range(3)}, z-(g[0][0]-g[1][0]), R)
                else:
                    h, nu, r2 = rng(*e['pos'], z, 5+na.index(ie))
                    if R is None: i, w = seg(np.sqrt(r2), VK); R = rr[i]*(1-w)+rr[i+1]*w
                    upd(h, nu, R)
            t = xt[xi]; ex_, ey_, eh = x-np.interp(t, tt, tx), y-np.interp(t, tt, ty), wrap(psi-np.interp(t, tt, tp)); m += 1; seh += eh*eh; sxy += ex_*ex_+ey_*ey_
            if t >= half: s2 += eh*eh; sa += wrap(eh-np.pi)**2; n2 += 1
            if trace: tr.append((t, LL.copy(), NI.copy(), eh.copy(), np.hypot(ex_, ey_)))
            xi += 1
    d = lambda a, q: np.rad2deg(np.sqrt(a/max(q, 1))); o = dict(head=d(seh, m), xy=100*np.sqrt(sxy/m), h2=d(s2, n2), h2pi=d(sa, n2), LL=LL, NI=NI)
    if trace: o['trace'] = [np.array([q[i] for q in tr]) for i in range(5)]
    return o
def starts(U, Tr, n=1):
    from kern import SEEDS
    a = U[0, 0]; g = [np.random.default_rng(s) for s in SEEDS]; d = lambda sd: np.array([q.normal(0, sd) for q in g]); p = [np.interp(a, Tr[:, 0], Tr[:, i]) for i in (1, 2, 3)]; return np.tile(np.stack([p[0]+d(.1), p[1]+d(.1), p[2]+d(np.deg2rad(3))]), n)
