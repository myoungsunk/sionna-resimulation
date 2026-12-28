"""Inputs from the shadow filter F (state before the s update; nothing of the current s, the future or the reference), the Qhist model of the kit, and the RF inputs."""
from eng import *; from scipy.optimize import minimize
W = Path(os.environ.get('AW_WORK', '/home/user/w')); RF = np.load(Path(__file__).resolve().parent.parent/'results/rf_features.npz')
def shadow(n, kap='sweep'):
    (U, X, T), (HI, pre, pc, inf, tick), g = run(n, kap=kap); ix = np.flatnonzero(np.isfinite(inf[:, 0, 0])); t = X[ix, 0]; p, C, f = pre[ix], pc[ix], inf[ix]; nis, S, PH, ok, nu, R, hp = (f[..., j] for j in range(7))
    cum = np.r_[0., np.cumsum(np.abs(np.rad2deg(U[:, 2])))]; l, h = np.searchsorted(U[:, 0], t-.5), np.searchsorted(U[:, 0], t, 'right'); w = (cum[h]-cum[l])/np.maximum(h-l, 1)
    lag = np.zeros_like(nis); s1, s2 = np.zeros_like(nis), np.zeros_like(nis); z = nu/np.sqrt(S); z = np.clip(z, -np.sqrt(GATE), np.sqrt(GATE))
    for i in range(1, len(t)):
        a = np.exp(-(t[i]-t[i-1])/3); lag[i] = a*lag[i-1]+(1-a)*np.minimum(nis[i-1], GATE); s1[i] = a*s1[i-1]+(1-a)*z[i-1]; s2[i] = a*s2[i-1]+(1-a)*np.abs(z[i-1])
    x, y, psi = p[..., 0]-AX, p[..., 1]-AY, p[..., 2]; v = np.broadcast_to(w[:, None], psi.shape); c = lambda i, j: C[..., i, j]/np.sqrt(C[..., i, i]*C[..., j, j])
    B = [x, y, np.hypot(x, y), np.log1p(v), np.cos(2*psi), np.sin(2*psi), np.cos(4*psi), np.sin(4*psi), np.cos(psi), np.sin(psi), np.log1p(10*lag)]
    E = [np.log(C[..., 2, 2]), c(2, 3), c(2, 0), c(2, 1), PH**2/S/C[..., 2, 2], np.abs(s1)/np.maximum(s2, 1e-9), np.broadcast_to(np.log(np.r_[.3, np.diff(t)])[:, None], psi.shape)]
    q = RF[f'{n}_F']; tr = RF[f'{n}_t']; j = np.searchsorted(tr, X[ix, 0]-1e-6); assert np.abs(tr[j]-X[ix, 0]).max() < 1e-6; q = q[j]; nz = lambda a: np.where(np.isfinite(a), a, np.nanmedian(a)); assert np.abs(q[:, 13]-X[ix, 1]).max() < 1e-4
    rf = [q[:, 0]-q[:, 2], q[:, 1]-q[:, 3], 10*np.log10(10**(q[:, 2]/10)+10**(q[:, 3]/10)), q[:, 4], q[:, 5], q[:, 8], nz(q[:, 9]), q[:, 11]]
    ref = np.stack([np.interp(t, T[:, 0], T[:, j]) for j in (1, 2, 3)], 1); rx, ry = ref[:, 0]-AX, ref[:, 1]-AY; xc = np.clip(rx, lo, hi); k = [np.interp(xc, KN, TB[j]) for j in range(3)]; e = X[ix, 1]-(k[0]+k[1]*np.cos(2*ref[:, 2])+k[2]*np.sin(2*ref[:, 2]))
    V = np.interp(np.hypot(x, y), VK, VS); kk = D*wrap(p[..., 2]-np.interp(U[tick[ix], 0], T[:, 0], T[:, 3])[:, None])
    dg = np.abs((np.rad2deg(psi)+45) % 90-45) > 37.5
    return dict(n=n, ix=ix, t=t, tick=tick[ix], B=np.stack(B, -1), E=np.stack(E, -1), RF=np.stack(rf, -1), e=e, V=V, pre=p, P=C, nis=nis, S=S, PH=PH, ok=ok > 0, nu=nu, R=R, hp=hp, eps=kk, both=dg & (w[:, None] >= 2), rate=w, r=np.hypot(rx, ry), N=len(X), HI=HI, U=U, X=X, T=T, grid=g, ref=ref)
def weights(SH, tr):
    gr = [GRP(n) for n in tr]; return {n: 1/SH[n]['e'].size/gr.count(GRP(n))/len(set(gr))/20 for n in tr}
def risk_fit(z, r, w):
    """kit pilot.py fit(): log-linear second moment, penalty .05/2, unchanged"""
    mu = w@z; sd = np.sqrt(w@((z-mu)**2)).clip(1e-6); des = lambda a: np.c_[np.ones(len(a)), np.clip((a-mu)/sd, -4, 4)]; A = des(z); g = w@r
    def fun(b): f = A@b; t = r*np.exp(-f); reg = np.r_[0., .05*b[1:]]; return w@(f+t)+.5*reg@b, A.T@(w*(1-t))+reg
    o = minimize(fun, np.r_[np.log(g), np.zeros(z.shape[1])], jac=True, method='L-BFGS-B', options=dict(ftol=1e-12, gtol=1e-7)); assert o.success; return (lambda X: np.exp(des(X)@o.x)), g, o.x
def const_for(m, w): return 1/(w@(1/m))
def qhist(SH, tr, te, extra=False):
    Zf = lambda n: np.concatenate([SH[n]['B']]+([np.broadcast_to(SH[n]['RF'][:, None], (*SH[n]['V'].shape, SH[n]['RF'].shape[1]))] if extra else []), -1); w_ = weights(SH, tr); z = np.concatenate([Zf(n).reshape(-1, Zf(n).shape[-1]) for n in tr]); V = np.concatenate([SH[n]['V'].ravel() for n in tr]); E = np.concatenate([np.repeat(SH[n]['e']**2, 20) for n in tr]); w = np.concatenate([np.full(SH[n]['V'].size, w_[n]) for n in tr]); mod, g, b = risk_fit(z, E/V, w); cap = lambda a: np.clip(a/g, 1, 4); c = const_for(cap(mod(z)), w); o = {}
    for n in te: q = mod(Zf(n).reshape(-1, z.shape[1])).reshape(SH[n]['V'].shape); r = SH[n]['V']*q; o[n] = dict(m=cap(q), c=c, loss=float(np.mean(np.log(r)+SH[n]['e'][:, None]**2/r)), lossF=float(np.mean(np.log(SH[n]['V']*g)+SH[n]['e'][:, None]**2/(SH[n]['V']*g))))
    return o, b
def sched(sh, m): M_ = np.ones((sh['N'], 20)); M_[sh['ix']] = m; return M_
def value(sh, M_, mode=0, kap='sweep'):
    g = run(sh['n'], M_, mode, kap)[2]; return g[0], g[1]
def groups(d): return {g: float(np.mean([v for k, v in d.items() if GRP(k) == g])) for g in GROUPS}
if __name__ == '__main__':
    import pandas as pd, pickle
    SH = {n: shadow(n) for n in DR}; K = pd.read_csv(sys.argv[1]).set_index(['drive', 'arm']); QH, QR, rows = {}, {}, []
    for g in GROUPS:
        tr = [n for n in DR if GRP(n) != g]; te = [n for n in DR if GRP(n) == g]; a, _ = qhist(SH, tr, te); b, _ = qhist(SH, tr, te, True); QH.update(a); QR.update(b)
    for n in DR: h, xy = value(SH[n], sched(SH[n], QH[n]['m'])); f = SH[n]['grid'][0]; rows.append(dict(drive=n, Qhist_here=np.median(h), Qhist_kit=K.loc[(n, 'Qhist'), 'head_deg'], gain_here=np.median(f-h), gain_kit=K.loc[(n, 'Qhist'), 'gain_deg'], loss_here=QH[n]['loss'], loss_kit=K.loc[(n, 'Qhist'), 'loss'], const=QH[n]['c'], lossF=QH[n]['lossF'], loss_RF=QR[n]['loss']))
    d = pd.DataFrame(rows).set_index('drive'); print(d.round(6).to_string()); print('max difference to the kit: heading %.1e, loss %.1e' % ((d.Qhist_here-d.Qhist_kit).abs().max(), (d.loss_here-d.loss_kit).abs().max()))
    G = d[['lossF', 'loss_here', 'loss_RF']].groupby(GRP).mean().loc[GROUPS]; G['RF_minus_Qhist'] = G.loss_RF-G.loss_here; G.loc['mean'] = G.mean(); print(G.round(4).to_string()); G.to_csv(Path(__file__).resolve().parent.parent/'results/a2_rf_loss.csv', float_format='%.6g'); d.to_csv(Path(__file__).resolve().parent.parent/'results/check_qhist.csv', float_format='%.9g')
    for n in DR: SH[n].update(mQ=QH[n]['m'], cQ=QH[n]['c'])
    pickle.dump(SH, open(W/'shadow.pkl', 'wb'))
