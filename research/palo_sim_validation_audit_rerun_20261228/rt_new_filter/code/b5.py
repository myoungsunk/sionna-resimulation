from b1full import kap; from worlds import *; import kernb
ANC = [(1.311, .9), (5.311, -.9), (1.311, -.9)]; NN = 10; KP = (1, 10, 40); SA, BA = np.deg2rad(2.45), np.deg2rad(5.21)*np.sqrt(np.pi/2); SR, BR = .03, .0591
def smooth(g, a, rms):
    """random smooth function of the angle a (n,), NN draws"""
    m = np.arange(1, 4); c = g.normal(size=(2, 3, NN)); f = lambda x: sum(c[0, i]*np.cos(m[i]*x[:, None])+c[1, i]*np.sin(m[i]*x[:, None]) for i in range(3)); q = f(np.linspace(0, 2*np.pi, 361)[:-1]); return rms*f(a)/np.sqrt(np.mean(q**2, 0))
def obs(name, X, P):
    """arms -> list of extra observations; Z (n, NN)"""
    dx, dy, p = P; g = np.random.default_rng([20261228, 51, DRV.index(name)]); r = np.maximum(np.hypot(dx, dy), .02); L = np.sqrt(r*r+H*H); ph = np.arctan2(dy, dx); be = kern.wrap(ph+np.pi-p); n = len(p); bs, br = ~np.isfinite(X[:, 1]), ~np.isfinite(X[:, 2]); o = {}; N = lambda s: s*g.standard_normal((n, NN))
    for nm, a in (('beta', be), ('phi', ph)):
        w = N(SA); b = smooth(g, a, BA); fac = (L/r)[:, None]
        for lv, e, R in (('E0', 0*w, np.deg2rad(.5)**2), ('E1', w, SA**2), ('E2', w+b, SA**2+BA**2)): Z = a[:, None]+e*fac; Z[bs] = np.nan; o[nm, lv] = [dict(kind=nm, Z=Z, R=R)]
    for D in (.16, .30):
        l = [np.sqrt((dx+s*D/2*np.cos(p))**2+(dy+s*D/2*np.sin(p))**2+H*H) for s in (1, -1)]; w = N(SR)-N(SR); b = smooth(g, be, BR)-smooth(g, be, BR)
        for lv, e, R in (('E0', 0*w, .005**2), ('E1', w, 2*SR**2), ('E2', w+b, 2*SR**2+2*BR**2)): Z = (l[0]-l[1])[:, None]+e; Z[br] = np.nan; o[f'two{D:.2f}', lv] = [dict(kind='dr', D=D, Z=Z, R=R)]
    res = X[:, 2]-(L+C22['b0']+C22['b1']*r*r/L**2); ok = np.flatnonzero(~br); v = res[ok]
    for lv in ('E0', 'E1', 'E2'):
        A = []
        for j, a in enumerate(ANC):
            u2 = (dx+kern.AX-a[0])**2+(dy+kern.AY-a[1])**2; l = np.sqrt(u2+H*H); Z = np.repeat((l+C22['b0']+C22['b1']*u2/l**2)[:, None], NN, 1)
            if lv == 'E1': Z = Z+N(SR)
            if lv == 'E2': e = np.full((n, NN), np.nan); sh = [int((j+1)*len(v)/4+(k-NN/2)*len(v)/4/NN) for k in range(NN)]; e[ok] = np.stack([np.roll(v, -q) for q in sh], 1); Z = Z+e
            Z[br] = np.nan; A.append(dict(kind='anc', pos=a, Z=Z, R={'E0': .01**2, 'E1': SR**2, 'E2': np.var(v)}[lv]))
        for K in (2, 3, 4): o[f'anc{K}', lv] = A[:K-1]
    return o
Tpi = lambda s: np.stack([2*kern.AX-s[0], 2*kern.AY-s[1], s[2]+np.pi])
def agg(w):
    """head, xy: median over the 20 seeds of a noise draw, then over the draws (common rule); *_pool: one median over all runs (first version)"""
    o = {}
    for k in ('head', 'xy'): q = w[k][:200].reshape(NN, 20); o[k] = np.median(np.median(q, 1)); o[k+'_pool'] = np.median(q)
    return o
def f(a):
    name, arm = a; U, X, T, P = pose(name); c = kap(name, U, X); cf = {**kernx.cfg(c), 'jac': 'exact'}; O = obs(name, X, (P[0], P[1], np.unwrap(P[2]))); st = kernb.starts(U, T, NN); s2 = np.concatenate([st, Tpi(st[:, :40])], 1); R = []
    def go(ex, s, lab, kp=0):
        w = kernb.run(U, X, T, cf, s2, ex=ex, us=s, ur=lab[0] != 'DR'); R.append(dict(drive=name, arm=lab[0], level=lab[1], kappa=kp, **agg(w), h95=np.quantile(w['head'][:200], .95), pi_back=np.mean(w['h2'][200:] < 10), pi_stay=np.mean(w['h2pi'][200:] < 10), pi_head=np.median(w['h2'][200:])))
    if arm == 'base': go((), 0, ('DR', '')); go((), 0, ('range', '')); go((), 1, ('s', 'measured')); return R
    idx = np.r_[np.repeat(np.arange(NN), 20), np.repeat(np.arange(2), 20)]
    for lv in ('E0', 'E1', 'E2'):
        for kp in KP: go([{**e, 'Z': e['Z'][:, idx], 'R': e['R']*kp} for e in O[arm, lv]], 0, (arm, lv), kp)
    return R
if __name__ == '__main__':
    J = [(d, a) for d in DRV for a in ('base', 'beta', 'phi', 'two0.16', 'two0.30', 'anc2', 'anc3', 'anc4')]; os.makedirs('/home/user/w/v3/res', exist_ok=True)
    with Pool(4) as p: R = [x for r in p.imap_unordered(f, J, chunksize=1) for x in r]
    pd.DataFrame(R).to_csv('/home/user/w/v3/res/b5_step2.csv', index=False)
