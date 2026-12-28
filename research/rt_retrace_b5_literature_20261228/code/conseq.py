"""Heading of DR+range+s in world S1 x R0 of B0 (measured range, RT s + white noise, station model refitted from the RT sweep of the same variant). Same noise draws for every variant and as b0.py."""
import sys; sys.path[:0] = ['/home/user/w/job']; from worlds import *; V = Path('/home/user/w/v')
def var(tag, n):
    if tag == 'stored': return np.load(RT/f'{n}.npz')['s']
    t, c = tag.split('_'); return np.load(V/f'{t}_{n}.npy')[:, {'257': 0, '33': 2}[c]]
def f(a):
    name, tag = a; U, X, T, P = pose(name); s = X[:, 1]; bs, br = ~np.isfinite(s), ~np.isfinite(X[:, 2]); n = len(X); Q.SW = var(tag, 'sweep'); srt = var(tag, name); kr = Path_(U, X[~br, 0], 50).kappa(FR); pk = Path_(U, X[:, 0], 100); R = []
    for k in range(20):
        g = np.random.default_rng([20261228, 7, DRV.index(name), k]); D = Q.rtdata(k, C22['sig']); c = calibrate(range(22), D); c = {**c, 'b0': C22['b0'], 'b1': C22['b1'], 'vr': C22['vr'], 'kr': kr, 'ks': pk.kappa(fit_s(D, range(22), 'visit'))}
        s1 = srt+g.normal(0, C22['sig'], n); s1[bs] = np.nan; kernx._IN[name] = (U, np.c_[X[:, 0], s1, X[:, 2]], T); o = kernx.run(name, [kernx.cfg(c)]); R.append(dict(drive=name, variant=tag, noise=k, head=np.median(o['head'][0]), xy=np.median(o['xy'][0]), ks=c['ks']))
    return R
if __name__ == '__main__':
    with Pool(4) as p: R = [x for r in p.imap_unordered(f, [(d, t) for t in sys.argv[2:] for d in DRV], chunksize=1) for x in r]
    d = pd.DataFrame(R); d.to_csv(sys.argv[1], index=False); m = d.groupby(['drive', 'variant'])[['head', 'xy']].median().unstack().loc[DRV]; print(m.round(2).to_string()); print(m.mean().round(3).to_string())
