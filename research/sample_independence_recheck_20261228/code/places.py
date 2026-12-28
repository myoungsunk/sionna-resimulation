"""AFTER the results (not in the rules): turning episodes repeated at the same place are not fresh evidence, because the s error is mostly fixed to the pose. Joins episodes whose reference positions lie within .3 m, over the three original drives and over all eight, and resamples places. usage: places.py <c6 inputs folder> <out>"""
import sys; from pathlib import Path; import numpy as np, pandas as pd
I, O = map(Path, sys.argv[1:3]); t = pd.read_csv(O/'rotation_predictions.csv'); q = t.sort_values('now').drop_duplicates(['drive', 'check'], keep='last').copy()
for d in q.drive.unique(): T = np.load(I/f'{d}.npz', allow_pickle=False)['Tr']; m = q.drive == d; q.loc[m, 'x'], q.loc[m, 'y'] = (np.interp(q.now[m], T[:, 0], T[:, k]) for k in (1, 2))
e = q.groupby(['drive', 'ep'], sort=False)[['x', 'y']].mean().reset_index()
for nm, S in (('original three', ['Loop', 'Zigzag', 'B']), ('Loop and B only', ['Loop', 'B']), ('all eight', list(q.drive.unique()))):
    z = e[e.drive.isin(S)].reset_index(drop=True); lab = np.arange(len(z)); D = np.hypot(z.x.values[:, None]-z.x.values, z.y.values[:, None]-z.y.values)
    while 1:
        n = np.array([lab[D[i] <= .3].min() for i in range(len(z))])
        if (n == lab).all(): break
        lab = n
    z['place'] = pd.factorize(lab)[0]; w = q.merge(z[['drive', 'ep', 'place']], on=['drive', 'ep']); P = w.place.max()+1; E = np.stack([(w[c]-w.Qtest)**2 for c in ('Qonly', 'past', 'pred')], 1); U = np.zeros((P, 3)); np.add.at(U, w.place.values, E); W = np.bincount(w.place, minlength=P); ix = np.random.default_rng(20261228).integers(0, P, (10000, P)); b = np.sqrt(U[ix].sum(1)/W[ix].sum(1)[:, None]); r = np.sqrt(U.sum(0)/W.sum()); p = np.sqrt(U/W[:, None])
    print(nm, 'episodes', len(z), 'places', P, 'rmse one/past/two', r.round(3)); 
    for k, n_ in ((0, 'one - two'), (1, 'past - two')): print('   %s %.3f [%.3f, %.3f], places with two better %d/%d' % (n_, r[k]-r[2], *np.quantile(b[:, k]-b[:, 2], [.025, .975]), (p[:, k] > p[:, 2]).sum(), P))
    if nm != 'all eight': print(z.groupby('place').agg(x=('x', 'mean'), y=('y', 'mean'), episodes=('ep', 'size'), drives=('drive', lambda v: '+'.join(sorted(set(v))))).round(2).to_string())
