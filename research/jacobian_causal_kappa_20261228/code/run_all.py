"""Steps 2, 3, 4 and the combined run (RULES_before_results.md)."""
from common import *
ARMS = (('DR', 0, 0), ('DR+range', 1, 0), ('DR+range+s', 1, 1)); KM = ('whole', 'online', 'online_start', 'local', 'others', 'sweep'); PO = ('diag', 'turn', 'both')
def whole(n): U, X, T = get(n); return Path_(U, X[:, 0], 100).kappa(FS), Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(FR)
def med(o, lab): return [dict(**l, **{k: np.median(o[k][i]) for k in ('head', 'xy', 'nees', 'h2', 'mean', 'rej', 'rejr', 'nis')}) for i, l in enumerate(lab)]
def f(a):
    n, WK = a; U, X, T = get(n); K, RM = kappas(n); oth = [np.mean([WK[m][i] for m in O if m != n]) for i in (0, 1)]; K['s']['others'], K['r']['others'] = (np.full(len(X), v) for v in oth); c = {**C22, 'ks': np.nan, 'kr': np.nan}; J, L = [], []
    def add(step, arm, jac='table', kap='whole', z=None, zn='no', sd=.03, off=0., **e): r, s = dict((k, (u, v)) for k, u, v in ARMS)[arm]; J.append(kernj.opt(c, r, s, jac, K['s'][kap], K['r'][kap], z, sd, off=off, **e)); L.append(dict(drive=n, step=step, arm=arm, jac=jac, kap=kap, zupt=zn, zsd=sd, offset=off or 3, pol=e.get('pol') or 'fixed', kp='kept' if e.get('kept') is not None else 'all'))
    for jac in ('table', 'exact', 'hermite', 'zero'):
        for arm, _, _ in ARMS: add('2', arm, jac)
    ZM = {'old': still(U, 1., False), 'causal 1 s': still(U, 1.), 'causal .5 s': still(U, .5), 'causal 2 s': still(U, 2.)}
    for off in (0., 5., 10.):
        for zn, z, sd in [('no', None, .03)]+[(k, v, sd) for k, v in ZM.items() for sd in (.03, .36)]:
            for arm, _, _ in ARMS: add('3', arm, z=z, zn=zn, sd=sd, off=off)
    for kap in KM:
        for arm, _, _ in ARMS[1:]: add('4', arm, kap=kap)
    for zn in ('no', 'causal 1 s'):
        for off in (0., 5., 10.):
            for arm, _, _ in ARMS: add('5', arm, 'exact', 'online', None if zn == 'no' else ZM[zn], zn, off=off)
    r = med(kernj.run(U, X, T, J), L)
    # policies: exact derivative and table derivative, whole and online kappa; shift control for exact + online
    J, L = [], []
    for jac, kap in (('table', 'whole'), ('table', 'online'), ('exact', 'online')):
        add('6', 'DR+range+s', jac, kap)
        for p in PO: add('6', 'DR+range+s', jac, kap, pol=p); add('6', 'DR+range+s', jac, kap, pol=p, kept=RM['s'])
    o = kernj.run(U, X, T, J); q = med(o, L); use = np.flatnonzero(np.isfinite(X[:, 1])); base = {}
    for i, l in enumerate(L):
        if l['pol'] == 'fixed': base[l['jac'], l['kap']] = o['head'][i]
    for i, l in enumerate(L): q[i]['gain'] = np.median(base[l['jac'], l['kap']]-o['head'][i]); q[i]['out'] = o['drop'][use, i].mean()
    g = np.random.default_rng([20261228, O.index(n)])
    for jac, kap in (('table', 'online'), ('exact', 'online')):
        J2, tag = [], []
        for i, l in enumerate(L):
            if l['pol'] == 'fixed' or (l['jac'], l['kap']) != (jac, kap): continue
            dr = o['drop'][:, i]
            for _ in range(20): m = np.zeros_like(dr); m[use] = np.roll(dr[use], int(g.integers(1, len(use))), axis=0); J2.append(kernj.opt(c, 1, 1, jac, K['s'][kap], K['r'][kap], pol='ctl', ctl=m, kept=RM['s'] if l['kp'] == 'kept' else None)); tag.append(i)
        w = kernj.run(U, X, T, J2); d = np.array([np.median(w['head'][j]-o['head'][i]) for j, i in enumerate(tag)]); tag = np.array(tag)
        for i in np.unique(tag): q[i]['c_shift'] = np.median(d[tag == i])
    # stops and kappa curves, no heading in here
    a = ZM['old']; e = np.flatnonzero(np.diff(np.r_[0, a, 0])); dt = np.r_[0, np.diff(U[:, 0])]; st = dict(drive=n, stops=len(e)//2, **{'sec '+k: (dt*v).sum() for k, v in ZM.items()}, **{'zero gyro share '+k: (U[v, 2] == 0).mean() if v.any() else np.nan for k, v in ZM.items() if k in ('old', 'causal 1 s')}); el = X[:, 0]-X[0, 0]
    ks = [dict(drive=n, obs=s, kap=k, first30=np.mean(v[el < 30]), at60=np.interp(60, el, v), at300=np.interp(300, el, v), end=v[-1], lo=v[el >= 30].min(), hi=v[el >= 30].max(), t10=el[np.flatnonzero(np.abs(v/v[-1]-1) > .1)[-1]] if (np.abs(v/v[-1]-1) > .1).any() else 0.) for s in 'sr' for k, v in K[s].items()]
    return r, q, st, ks
if __name__ == '__main__':
    WK = {n: whole(n) for n in O}
    with Pool(4) as p: R = p.map(f, [(n, WK) for n in O], chunksize=1)
    pd.DataFrame(sum([r[0] for r in R], [])).to_csv(RES/'ekf_runs.csv', index=False); pd.DataFrame(sum([r[1] for r in R], [])).to_csv(RES/'policy_runs.csv', index=False); pd.DataFrame([r[2] for r in R]).to_csv(RES/'stops.csv', index=False); pd.DataFrame(sum([r[3] for r in R], [])).to_csv(RES/'kappa_curves.csv', index=False)
