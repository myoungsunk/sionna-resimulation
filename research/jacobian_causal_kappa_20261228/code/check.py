"""kernj against kernz: old settings must give the old numbers."""
from common import *; import time
def f(n):
    U, X, T = load(n, 'data'); ks, kr = Path_(U, X[:, 0], 100).kappa(FS), Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(FR); c = {**C22, 'ks': ks, 'kr': kr}; kernz._IN[n] = (U, X, T); z = still(U, 1., False); o = []
    q = kernj.run(U, X, T, [kernj.opt(c, r, s, ks=ks, kr=kr, zupt=zz) for zz in (None, z) for r, s in ((0, 0), (1, 0), (1, 1))])
    for i, zz in enumerate((None, z)): w = kernz.run(n, [kern.cfg(c, 0, 0), kern.cfg(c, 1, 0), kern.cfg(c)], zupt=zz); o += [max(np.abs(q[k][3*i:3*i+3]-w[k]).max() for k in ('head', 'xy', 'nees', 'h2'))]
    U, X, T = get(n); K, R = kappas(n); k2 = Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(FR); return n, *o, K['s']['whole'][0]-ks, K['r']['whole'][0]-k2, k2-kr, np.median(q['head'][:3], 1).round(2)
if __name__ == '__main__':
    print('sweep kappa (straight at .03 m/s)', SW_S, SW_R); t = time.time()
    with Pool(4) as p: r = p.map(f, O, chunksize=1)
    for v in r: print('%-10s max diff no ZUPT %.1e, old ZUPT %.1e | kappa s %.1e range %.1e | range kappa change by the 0.5-15 m window %+.3f | medians %s' % v)
    print('mean', np.mean([v[-1] for v in r], 0).round(3), 's', round(time.time()-t))
