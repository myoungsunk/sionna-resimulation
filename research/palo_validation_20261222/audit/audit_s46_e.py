"""Audit lane E: recompute A per cell from per-seed raw data and recount labels."""
import pandas as pd, numpy as np, sys
E = sys.argv[1]; c = pd.read_csv(f'{E}/out/cells.csv'); c = c[(c.zeta == 0) & c.misscal]
s = pd.concat(pd.read_csv(f'{E}/out/seeds_{r}.csv.gz') for r in ('Loop', 'Zigzag', 'B'))
print('rows', len(s), 'errors', s.error.notna().sum(), 'nonfinite', int(s.nonfinite.sum())); print(s.groupby(['arm', 'resid']).size().unstack(fill_value=0).to_string())
s = s[(s.zeta == 0) & (s.misscal) & s.arm.isin(['H2', 'H3']) & (s.resid != 'real')]
k = ['route', 'model', 'resid', 'sens']; m = s.groupby(k + ['gamma', 'set']).L.median().reset_index()   # median over filter seeds, per synthetic set
b = m[m.gamma == 0].rename(columns={'L': 'L0'}).drop(columns='gamma'); m = m[m.gamma != 0].merge(b, on=k + ['set']); m['A'] = m.L0 - m.L
a = m.groupby(k + ['gamma']).A.agg(['mean', 'median', 'std']).reset_index()
j = a.merge(c, on=k + ['gamma']); print('cells', len(j), 'max|A mean-theirs|', (j['mean'] - j.A).abs().max(), 'max|A median-theirs|', (j['median'] - j.A).abs().max())
u = 'median' if (j['median'] - j.A).abs().max() < (j['mean'] - j.A).abs().max() else 'mean'
for g, x in j.groupby('gamma'):
    cell = x.groupby(['model', 'resid', 'sens'])[u]
    print(g, 'A>=.5:', (x[u] >= .5).sum(), 'A<=-.5:', (x[u] <= -.5).sum(), 'cells with any-route loss:', (cell.min() <= -.5).sum(), '/', cell.ngroups, 'all-route gain:', (cell.min() >= .5).sum(), 'buried:', (x['std'] > x[u].abs()).sum())
print(j.pivot_table(index=['gamma', 'resid'], columns='route', values=u, aggfunc='median').round(2).to_string())
print(c.groupby('route')[['outage_h2', 'fail_h2']].agg(['min', 'max']).round(2).to_string())
