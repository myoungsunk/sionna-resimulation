"""Exploratory: does the subset reach both ends (retained station at dx < -2.4 and > 2.4 m)? Also the model rule check."""
import pandas as pd, numpy as np
from calib import KNOT
d = pd.read_csv('../results/all_runs.csv.gz', dtype={'empty': str})
H = {'Loop': (12.67, 39.29), 'Zigzag': (5.33, 22.05)}      # min(H0, H1(22)) per metric
g = d[(d.model == 'K3') & (d.kind == 'random') & d.n.isin([3, 5, 7, 11]) & d.variant.isin(['full', 'aug'])].copy()
S = g.stations.str.split('-').map(lambda s: KNOT[[int(i) for i in s]])
g['cover'] = np.where((S.map(min) < -2.4) & (S.map(max) > 2.4), 'both ends', 'not')
g['win'] = [(h < H[r][0]) & (x < H[r][1]) for h, x, r in zip(g['head'], g.xy, g.route)]
o = g.groupby(['variant', 'route', 'n', 'cover']).agg(k=('head', 'size'), med=('head', 'median'), p95=('head', lambda x: x.quantile(.95)), worst=('head', 'max'), xy=('xy', 'median'), xyworst=('xy', 'max'), win=('win', 'mean'), mir=('mirror', 'max'), nees=('nees3', 'median'), nis=('nis_s', 'median')).reset_index()
o.round(3).to_csv('../results/coverage_effect.csv', index=False); print(o.round(2).to_string(index=False))
M = pd.read_csv('../results/models_by_station_count.csv'); p = M.pivot(index=['model', 'n'], columns='route', values=['d_vs_K3', 'static_med']); k = p['static_med']['Loop'].unstack()
print('lower static error and lower heading on both drives:', [(m, n) for (m, n) in p.index if m != 'K3' and n < 22 and p.loc[(m, n), ('d_vs_K3', 'Loop')] < 0 and p.loc[(m, n), ('d_vs_K3', 'Zigzag')] < 0 and k.loc[m, n] < k.loc['K3', n]])
b = pd.read_csv('../results/fewer_headings.csv'); b['win'] = [(h < H[r][0]) & (x < H[r][1]) for h, x, r in zip(b['head'], b.xy, b.route)]; print(b.groupby(['set', 'route', 'headings']).win.agg(['mean', 'size']).T.to_string())
