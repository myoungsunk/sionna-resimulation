"""Audit lane S: recompute layout failure rates and minimum-N table from per-seed raw data."""
import pandas as pd, numpy as np, sys
E = sys.argv[1]; s = pd.read_csv(f'{E}/out/final_seeds.csv.gz'); b = pd.read_csv(f'{E}/out/best.csv')
print('rows', len(s), 'errors', s.error.notna().sum(), 'routes', s.route.nunique(), 'seeds', s.fseed.nunique(), 'sets', s.set.nunique())
s = s[~s.oracle]; s['cond'] = s.cond.fillna('-'); b = b[~b.oracle]; b['cond'] = b.cond.fillna('-'); F = [c for c in s if c.startswith('f_')]
k = ['meth', 'cond', 'pl']
w = s.groupby(k + ['route'])[F + ['n_grid']].mean().reset_index()
pooled = w.groupby(k).apply(lambda g: pd.Series({c: np.average(g[c], weights=g.n_grid) for c in F}), include_groups=False).reset_index()
eq = w.groupby(k)[F].mean().reset_index()
for name, t in (('grid-weighted', pooled), ('route-equal', eq)):
    j = t.merge(b, on=k, suffixes=('', '_b')); print(name, 'layouts', len(j), 'max|diff|', max((j[c] - j[c + '_b']).abs().max() for c in F))
t = pooled; t['N'] = t.pl.str.count(r'\+') + 1; t['fam'] = t.meth.str[0].where(t.meth != 'H1', 'H1').replace({'H': 'H(pol)'})
for cond in ('i', 'ii'):
    u = t[t.cond.isin(['-', cond])]; rows = []
    for c in F:
        ok = u[u[c] <= .05].groupby('fam').N.min(); rows.append(dict(cell=c, **ok.to_dict()))
    print('cond', cond); print(pd.DataFrame(rows).fillna('-').to_string(index=False))
print(t[(t.meth.isin(['H1', 'H2', 'H3', 'R2'])) & (t.N <= 2)].sort_values('f_0.3_10')[['meth', 'cond', 'pl', 'f_0.3_10', 'f_0.3_5']].head(12).round(4).to_string(index=False))
