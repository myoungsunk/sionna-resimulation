"""Rule 3: regression of the 110 mixed routes, 10,000 resamples. 4,000 and 10,000 draws side by side, each from a fresh generator, so the 4,000 row can differ from judge.txt by .01. usage: reg10000.py <short_inclination_routes folder> <out>"""
import sys; from pathlib import Path; import numpy as np, pandas as pd
S, O = map(Path, sys.argv[1:3]); d = pd.read_csv(S/'results/routes.csv.gz'); k = ['route', 'ver']; NM = ('mean', 'incl', 'log time', 'length', 'dist', 'turned'); H = {}; rows = []
for w in ('W1', 'W2'):
    q = pd.concat([d[d.world == '-'], d[d.world == w]]); h = q.pivot(index=k, columns='arm', values='head'); m = d[d.world == w].drop_duplicates(k).set_index(k)[['time', 'length', 'dist', 'turned', 'incl']]; H[w] = pd.concat([h, m], axis=1).reset_index(); H[w]['fam'] = H[w].route.str[0]; H[w]['gain'] = H[w].range-H[w]['all']
print('routes', H['W1'].route.nunique(), 'mixed', (H['W1'].fam != 'A').sum())
def fit(q):
    X = np.c_[q.incl, np.log(q.time), q.length, q.dist, q.turned]; X = (X-X.mean(0))/X.std(0); return np.c_[np.ones(len(X)), X], q.gain.to_numpy()
def bs(X, y, ix): return np.linalg.solve(np.einsum('bij,bik->bjk', X[ix], X[ix]), np.einsum('bij,bi->bj', X[ix], y[ix])[..., None])[..., 0]
for w in H:
    q = H[w][H[w].fam != 'A'].reset_index(drop=True); X, y = fit(q); c = np.linalg.lstsq(X, y, rcond=None)[0]; n = len(y)
    for nb, sd in [(4000, 1), (10000, 1)]+[(10000, s) for s in (2, 3, 4, 5, 6)]:
        b = bs(X, y, np.random.default_rng(sd).integers(0, n, (nb, n))); lo, hi = np.quantile(b, (.025, .975), axis=0); rows += [dict(world=w, unit='route', draws=nb, seed=sd, term=t, coef=c[i], lo=lo[i], hi=hi[i]) for i, t in enumerate(NM)]
    p = q.route.str.split('_'); u = np.where(q.fam == 'Z', 'Z_'+p.str[1]+'_'+p.str[2].fillna(''), q.route); id_ = pd.factorize(u)[0]; G = [np.flatnonzero(id_ == j) for j in range(id_.max()+1)]; g = np.random.default_rng(1); B = np.array([np.linalg.lstsq(X[i], y[i], rcond=None)[0] for i in (np.concatenate([G[j] for j in g.integers(0, len(G), len(G))]) for _ in range(10000))]); lo, hi = np.quantile(B, (.025, .975), axis=0); rows += [dict(world=w, unit=f'zigzag pairs joined ({len(G)} units)', draws=10000, seed=1, term=t, coef=c[i], lo=lo[i], hi=hi[i]) for i, t in enumerate(NM)]
A = pd.DataFrame(rows); A.to_csv(O/'regression_10000.csv', index=False, float_format='%.6g'); A['v'] = [f'{a:.2f} [{b:.2f}, {c:.2f}]' for a, b, c in zip(A.coef, A.lo, A.hi)]; pd.set_option('display.width', 220)
print(A.pivot_table(index=['world', 'unit', 'draws', 'seed'], columns='term', values='v', aggfunc='first')[list(NM)].to_string()); i = A[(A.term == 'incl') & (A.draws == 10000) & (A.seed == 1) & (A.unit == 'route')]; print('rule 4, inclination carries over:', bool(((i.coef > 0) & (i.lo > 0)).all())); print(i[['world', 'coef', 'lo', 'hi']].round(4).to_string(index=False))
