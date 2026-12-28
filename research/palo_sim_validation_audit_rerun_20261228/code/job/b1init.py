from worlds import *
ST0 = lambda c, dx: .5*np.arctan2(*[np.interp(dx, KNOT, c['prof'][i]) for i in (2, 1)])
def f(a):
    name, w, k = a; U, X, T, P = pose(name); bad = ~np.isfinite(X[:, 1]); ks, kr = Path_(U, X[:, 0], 100).kappa(FS), Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(FR); c = {**C22, 'ks': ks, 'kr': kr}
    if w == 'RT': D = Q.rtdata(k, C22['sig']); c1 = calibrate(range(22), D); c = {**c1, 'b0': C22['b0'], 'b1': C22['b1'], 'vr': C22['vr'], 'kr': kr, 'ks': Path_(U, X[:, 0], 100).kappa(fit_s(D, range(22), 'visit'))}; X = X.copy(); X[:, 1] = np.load(RT/f'{name}.npz')['s']+np.random.default_rng([20261228, 8, k, len(X)]).normal(0, C22['sig'], len(X)); X[bad, 1] = np.nan
    x0, y0, p0 = (np.interp(U[0, 0], T[:, 0], T[:, j]) for j in (1, 2, 3)); q0 = ST0(c, x0-kern.AX); AX, AY = kern.AX, kern.AY; R2 = lambda x, y: (np.cos(2*q0)*(x-AX)+np.sin(2*q0)*(y-AY)+AX, np.sin(2*q0)*(x-AX)-np.cos(2*q0)*(y-AY)+AY)
    I = dict(truth=None, T_pi=lambda x, y, p: (2*AX-x, 2*AY-y, p+np.pi), mirror=lambda x, y, p: (*R2(x, y), 2*q0-p), heading_mirror=lambda x, y, p: (x, y, 2*q0-p)); kernx._IN[name] = (U, X, T); o = []
    for n, g in I.items():
        r = kernx.run(name, [kern.cfg(c, 1, 0), kern.cfg(c)], init=g)
        for i, arm in enumerate(('DR+range', 'DR+range+s')): t = r['h2'][i] < 10; al = r['h2pi'][i] < 10; o.append(dict(drive=name, world=w, noise=k, start=n, arm=arm, truth=int(t.sum()), alias_pi=int(al.sum()), other=int((~t & ~al).sum()), h2_med=np.median(r['h2'][i]), xy=np.median(r['xy'][i]), nis_r=r['nis'][0, i], nis_s=r['nis'][1, i], rej_s=r['rej'][1, i], psi0_start=np.rad2deg(q0), psi_start=np.rad2deg(p0)))
    return o
if __name__ == '__main__':
    J = [(d, 'measured', 0) for d in DRV]+[(d, 'RT', k) for d in DRV for k in range(5)]
    with Pool(4) as p: d = pd.DataFrame([x for q in p.imap_unordered(f, J, chunksize=1) for x in q])
    d.to_csv('/home/user/w/v2/res/b1_init.csv', index=False)
