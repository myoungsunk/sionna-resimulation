"""kernz.py (1-D station model only) with a choice of the spatial derivative, kappa that may change from packet to packet, a stop mask per run, and leave-out
policies. One run = one option dict (see opt). Same propagation, update order, gate, seeds and scoring as kernz.py."""
import os; os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np
from kern import seg, wrap, AX, AY, SEEDS, GATE, VK, KNOT
from calib import H
NC = len(SEEDS); ONE = lambda n: np.ones(n)
def opt(c, use_r=1, use_s=1, jac='table', ks=None, kr=None, zupt=None, zsd=.03, pol=None, ctl=None, kept=None, off=0.):
    """ks, kr: scalar or one value per radio epoch (multiplies V_s, V_r). pol: None|diag|turn|both|ctl. kept: rho matrix (n, K): kappa of s over the packets kept so far."""
    return dict(c=c, use_r=use_r, use_s=use_s, jac=jac, ks=c['ks'] if ks is None else ks, kr=c['kr'] if kr is None else kr, zupt=zupt, zsd=zsd, pol=pol, ctl=ctl, kept=kept, off=off)
def run(U, X, T, O, trace=False):
    N = len(O); S = N*NC; n = len(X); col = lambda v: np.repeat(np.asarray(v, float), NC); c = O[0]['c']; b0, b1, lo, hi, TB = c['b0'], c['b1'], c['lo'], c['hi'], c['prof']; VR, VS = c['vr'], c['vs']
    per = lambda k: np.stack([np.broadcast_to(np.asarray(o[k], float), (n,)) for o in O], 1); KS, KR = per('ks'), per('kr'); cs = np.repeat(np.arange(N), NC); ur, us = col([o['use_r'] for o in O]) > 0, col([o['use_s'] for o in O]) > 0
    J = np.repeat([o['jac'] for o in O], NC); jt, je, jh = J == 'table', J == 'exact', J == 'hermite'; SL = np.diff(TB[:3], axis=1)/np.diff(KNOT)
    Z = np.stack([np.zeros(len(U), bool) if o['zupt'] is None else o['zupt'] for o in O], 1); zr2 = col([np.deg2rad(o['zsd'])**2 for o in O]); PL = np.repeat([o['pol'] or '-' for o in O], NC); pol = (PL != '-').any(); isd, ist, isc = np.isin(PL, ('diag', 'both')), np.isin(PL, ('turn', 'both')), PL == 'ctl'; ctl = [i for i, o in enumerate(O) if o['pol'] == 'ctl']
    kp = [i for i, o in enumerate(O) if o['kept'] is not None]; tt, tx, ty, tp = T.T; rng = [np.random.default_rng(s) for s in SEEDS]; a = U[0, 0]; d = lambda sd: np.array([g.normal(0, sd) for g in rng])
    off = np.repeat([o['off'] for o in O], NC)*np.tile(np.where(np.arange(NC) % 2 == 0, 1, -1), N); x = np.tile(np.interp(a, tt, tx)+d(.1), N); y = np.tile(np.interp(a, tt, ty)+d(.1), N); psi = np.tile(np.interp(a, tt, tp)+d(np.deg2rad(3)), N)+np.deg2rad(off)
    bg, br = np.zeros(S), np.zeros(S); st = [x, y, psi, bg, br]; NS = 5; P = np.zeros((5, 5, S)); P[0, 0] = P[1, 1] = .01; P[2, 2] = np.deg2rad(3.)**2; P[3, 3] = np.deg2rad(.03)**2; P[4, 4] = .01
    ARW = np.deg2rad(.08); bgrw = np.deg2rad(.0003)**2; rbrw = .01**2/100; ut, ud, uw = U.T; xt, zs, zr = X.T; xi = 0; m = 0; seh, sxy, sne, sg, s2, nis_s = (np.zeros(S) for _ in range(6)); n2 = 0; rej = np.zeros((2, S)); nn = [0, 0]; half = .5*(max(ut[0], xt[0])+min(ut[-1], xt[-1])); tr = []; DR = np.zeros((n, S), bool)
    cum = np.r_[0., np.cumsum(np.abs(np.rad2deg(uw)))]; l, h_ = np.searchsorted(ut, xt-.5), np.searchsorted(ut, xt, 'right'); sp = (cum[h_]-cum[l])/np.maximum(h_-l, 1)
    if kp: KM = O[kp[0]]['kept']; K_ = KM.shape[1]; HK = np.zeros((n, len(kp)*NC), bool); num = np.zeros(len(kp)*NC); den = np.zeros(len(kp)*NC); kc = np.concatenate([np.arange(i*NC, (i+1)*NC) for i in kp])
    def upd(h, nu, R, on, q, drop=None):
        idx = list(h); PH = sum(P[:, j]*h[j] for j in idx); Sn = sum(PH[j]*h[j] for j in idx)+R; ni = nu*nu/Sn; ok = (ni <= GATE) & on; rej[q] += (ni > GATE) & on; nn[q] += 1
        if q: nis_s[:] += ni*on
        if drop is not None: ok = ok & ~drop
        K = PH/Sn*ok
        for j in range(NS): st[j] += K[j]*nu
        P[...] -= K[:, None]*PH[None]; P[...] = .5*(P+P.transpose(1, 0, 2))
    for k in range(1, len(U)):
        dt = ut[k]-ut[k-1]; ds = ud[k]; dm = .5*(uw[k]+uw[k-1])*dt; dp = dm-bg*dt; pm = psi+dp/2; C, D = np.cos(pm), np.sin(pm); x += ds*C; y += ds*D; psi += dp; f0, f1 = -ds*D, ds*C
        P[0] += f0*P[2]; P[1] += f1*P[2]; P[2] -= dt*P[3]; P[:, 0] += f0*P[:, 2]; P[:, 1] += f1*P[:, 2]; P[:, 2] -= dt*P[:, 3]
        qs = (.01*ds)**2+1e-8; cc = qs*C*D; P[0, 0] += qs*C*C+1e-8; P[1, 1] += qs*D*D+1e-8; P[0, 1] += cc; P[1, 0] += cc; P[2, 2] += ARW**2*dt+(.01*dm)**2; P[3, 3] += bgrw*dt; P[4, 4] += rbrw*dt
        if Z[k].any():
            on = np.repeat(Z[k], NC); Sn = P[3, 3]+zr2; K = P[:, 3]/Sn*on; nz = uw[k]-bg
            for j in range(NS): st[j] += K[j]*nz
            P -= K[:, None]*P[3][None].copy(); P[...] = .5*(P+P.transpose(1, 0, 2))
        while xi < n and xt[xi] <= ut[k]:
            t, z1, z2 = xt[xi], zs[xi], zr[xi]
            if .5 < z2 < 15:
                dx, dy = x-AX, y-AY; r2 = dx*dx+dy*dy; L2 = r2+H*H; L = np.sqrt(L2); Jr = 1/L+2*b1*H*H/(L2*L2); i, w = seg(np.sqrt(r2), VK); R = (VR[i]*(1-w)+VR[i+1]*w)*KR[xi][cs]; upd({0: dx*Jr, 1: dy*Jr, 4: 1.0}, z2-(L+b0+b1*r2/L2+br), R, ur, 0)
            if np.isfinite(z1):
                dx, dy = x-AX, y-AY; i, w = seg(np.hypot(dx, dy), VK); V = VS[i]*(1-w)+VS[i+1]*w; inr = (dx > lo) & (dx < hi); i, w = seg(np.clip(dx, lo, hi), KNOT); q = TB[:, i]*(1-w)+TB[:, i+1]*w; C, D = np.cos(2*psi), np.sin(2*psi); g = np.where(jt, q[3:], np.where(je, SL[:, i], 0.)); v = q[:3]
                if jh.any():
                    dK = KNOT[i+1]-KNOT[i]; A, B, G0, G1 = TB[:3, i], TB[:3, i+1], TB[3:, i]*dK, TB[3:, i+1]*dK; w2, w3 = w*w, w**3
                    v = np.where(jh, (2*w3-3*w2+1)*A+(w3-2*w2+w)*G0+(3*w2-2*w3)*B+(w3-w2)*G1, v); g = np.where(jh, ((6*w2-6*w)*A+(3*w2-4*w+1)*G0+(6*w-6*w2)*B+(3*w2-2*w)*G1)/dK, g)
                drop = None
                if pol:
                    dg = np.abs((np.rad2deg(psi)+45) % 90-45) > 37.5; tn = sp[xi] >= 2.; drop = np.where(PL == 'both', dg & tn, (isd & dg) | (ist & tn))
                    for i_ in ctl: drop[i_*NC:(i_+1)*NC] = O[i_]['ctl'][xi]
                    DR[xi] = drop
                ks = KS[xi][cs]
                if kp:
                    keep = ~drop[kc]; m_ = min(xi, K_); s_ = (KM[xi, :m_, None]*HK[xi-m_:xi][::-1]).sum(0) if m_ else 0.; num += keep*s_; den += keep; HK[xi] = keep; ks = ks.copy(); ks[kc] = 1+2*num/np.maximum(den, 1)
                upd({0: np.where(inr, g[0]+g[1]*C+g[2]*D, 0.), 2: 2*(v[2]*C-v[1]*D)}, z1-(v[0]+v[1]*C+v[2]*D), V*ks, us, 1, drop)
            ex, ey, eh = x-np.interp(t, tt, tx), y-np.interp(t, tt, ty), wrap(psi-np.interp(t, tt, tp)); m += 1; seh += eh*eh; sxy += ex*ex+ey*ey; sg += eh; E = np.stack([ex, ey, eh], 1); sne += np.einsum('si,si->s', E, np.linalg.solve(P[:3, :3].transpose(2, 0, 1), E[..., None])[..., 0])
            if t >= half: s2 += eh*eh; n2 += 1
            if trace: tr.append((t, eh.copy(), np.sqrt(P[2, 2]), bg.copy(), np.stack([ex, ey])))
            xi += 1
    g = lambda a: a.reshape(N, NC); o = dict(head=g(np.rad2deg(np.sqrt(seh/m))), xy=g(100*np.sqrt(sxy/m)), nees=g(sne/m), h2=g(np.rad2deg(np.sqrt(s2/max(n2, 1)))), mean=g(np.rad2deg(sg/m)), rej=g(rej[1]/max(nn[1], 1)), rejr=g(rej[0]/max(nn[0], 1)), nis=g(nis_s/max(nn[1], 1)), drop=DR.reshape(n, N, NC))
    if trace: o['trace'] = [np.array([q[i] for q in tr]) for i in range(5)]
    return o
