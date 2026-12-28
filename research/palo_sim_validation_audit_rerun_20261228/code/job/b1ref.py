from b1full import *
def dat(name, kind, k=0):
    U, X, T, (dx, dy, p) = pose(name); X = X.copy(); c = kap(name, U, X, ID if kind == 'ideal' else C22); cf = kernx.cfg(c)
    if kind != 'measured':
        g = np.random.default_rng([20261228, 31, k, DRV.index(name)]); r = np.hypot(dx, dy); L = np.sqrt(r*r+H*H); i, w = kern.seg(np.clip(dx, KNOT[0], KNOT[-1]), KNOT); q = c['prof'][:, i]*(1-w)+c['prof'][:, i+1]*w; bad = ~np.isfinite(X[:, 1:])
        X[:, 1] = q[0]+q[1]*np.cos(2*p)+q[2]*np.sin(2*p)+g.normal(size=len(p))*np.sqrt(np.interp(r, kern.VK, C22['vs'])); X[:, 2] = L+c['b0']+c['b1']*r*r/L**2+g.normal(size=len(p))*np.sqrt(np.interp(r, kern.VK, C22['vr'])); X[:, 1:][bad] = np.nan
    return U, X, T, dx, dy, np.unwrap(p), cf
def Tpi(s): return np.stack([2*kern.AX-s[0], 2*kern.AY-s[1], s[2]+np.pi])
def Mir(s): C, S = np.cos(2*PH0), np.sin(2*PH0); a, b = s[0]-kern.AX, s[1]-kern.AY; return np.stack([C*a+S*b+kern.AX, S*a-C*b+kern.AY, 2*PH0-s[2]])
def rej(t, d):
    """first time after which the evidence stays above ln 1000"""
    ok = d > np.log(1000); 
    if not ok[-1]: return np.nan
    j = np.flatnonzero(~ok); return t[j[-1]+1 if len(j) else 0]-t[0]
def f(a):
    name, kind = a; U, X, T, dx, dy, p, cf = dat(name, kind); R = []; st = kernb.starts(U, T); S = st.shape[1]; w = kernb.run(U, X, T, cf, np.concatenate([st, Tpi(st), Mir(st)], 1), trace=True); t, LL, NI, eh, ep = w['trace']; path = np.interp(t, U[:, 0], np.cumsum(np.abs(U[:, 1])))
    for j, nm in ((1, 'T_pi'), (2, 'mirror')):
        D = LL[:, j*S:(j+1)*S]-LL[:, :S]; N = NI[:, j*S:(j+1)*S]-NI[:, :S]; tr = np.array([rej(t, D[:, i]) for i in range(S)]); al = w['h2'][j*S:(j+1)*S]; R.append(dict(drive=name, data=kind, test=nm, seg='whole', dur=t[-1]-t[0], n=S, rejected=np.mean(np.isfinite(tr)), t_rej=np.nanmedian(tr) if np.isfinite(tr).any() else np.nan, path_rej=np.interp(np.nanmedian(tr)+t[0], t, path) if np.isfinite(tr).any() else np.nan, LL=np.median(D[-1]), LLmax=np.max(np.abs(D)), NIS=np.median(N[-1]), nis_rate=np.median(N[-1])/(np.isfinite(X[:, 1]).sum()+np.isfinite(X[:, 2]).sum()), back=np.mean(al < 10), stay_pi=np.mean(w['h2pi'][j*S:(j+1)*S] < 10), LL60=np.median(D[np.searchsorted(t, t[0]+60)]), LL300=np.median(D[np.searchsorted(t, t[0]+300)])))
    # segments
    g = np.arange(U[0, 0], U[-1, 0], .1); pu = np.interp(g, T[:, 0], np.unwrap(T[:, 3])); rate = np.rad2deg(np.convolve(np.gradient(pu, .1), np.ones(10)/10, 'same'))
    for seg, m in (('turn', rate > 1), ('turn', rate < -1), ('straight', np.abs(rate) < .5)):
        e = np.diff(np.r_[0, m.astype(int), 0])
        for a_, b_ in zip(np.flatnonzero(e == 1), np.flatnonzero(e == -1)-1):
            t0, t1 = g[a_], g[b_]; tot = np.rad2deg(abs(pu[b_]-pu[a_]))
            if (seg == 'turn' and tot < 45) or (seg == 'straight' and t1-t0 < 10): continue
            u = (U[:, 0] >= t0) & (U[:, 0] <= t1); x = (X[:, 0] > t0) & (X[:, 0] <= t1)
            if u.sum() < 5 or np.isfinite(X[x, 2]).sum() < 3: continue
            tru = np.array([np.interp(U[u][0, 0], T[:, 0], T[:, i]) for i in (1, 2)]+[np.interp(U[u][0, 0], T[:, 0], np.unwrap(T[:, 3]))])[:, None]; w = kernb.run(U[u], X[x], T, cf, np.concatenate([tru, Mir(tru)], 1), trace=True); t, LL, NI, eh, ep = w['trace']; D = LL[:, 1]-LL[:, 0]; r = rej(t, D); sep = abs(np.rad2deg(kern.wrap(2*PH0-2*tru[2, 0]))); R.append(dict(drive=name, data=kind, test='mirror', seg=seg, dur=t1-t0, n=1, rejected=float(np.isfinite(r)), t_rej=r, LL=D[-1], LLmax=np.abs(D).max(), NIS=NI[-1, 1]-NI[-1, 0], tot=tot, sep=sep, back=float(abs(np.rad2deg(eh[-1, 1])) < 10), eh=np.rad2deg(eh[-1, 1])))
    return R
if __name__ == '__main__':
    with Pool(4) as p: d = pd.DataFrame([x for r in p.imap_unordered(f, [(n, k) for n in DRV for k in ('ideal', 'real', 'measured')], chunksize=1) for x in r])
    d.to_csv('/home/user/w/v2/res/b1ref.csv', index=False); pd.set_option('display.width', 260); w = d[d.seg == 'whole'].sort_values(['test', 'data', 'drive']); print(w[['test', 'data', 'drive', 'dur', 'rejected', 't_rej', 'path_rej', 'LL60', 'LL300', 'LL', 'LLmax', 'NIS', 'nis_rate', 'back', 'stay_pi']].to_string(float_format=lambda v: '%.3g' % v))
    s = d[d.seg != 'whole']; print(s.assign(grp=s.drive.where(s.drive == 'Loop', 'others')).groupby(['data', 'seg', 'grp']).agg(n=('n', 'size'), dur=('dur', 'median'), sep=('sep', 'median'), rej=('rejected', 'mean'), t=('t_rej', 'median'), LL=('LL', 'median'), LL90=('LL', lambda z: z.quantile(.9)), NIS=('NIS', 'median'), back=('back', 'mean')).to_string(float_format=lambda v: '%.3g' % v)); print(s.groupby(['data', 'seg']).agg(n=('n', 'size'), rej=('rejected', 'mean')).to_string())
