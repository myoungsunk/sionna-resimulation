import numpy as np, pandas as pd
from calib import KNOT
pd.set_option('display.width', 220, 'display.max_columns', 40)
d = pd.read_csv('../results/all_runs.csv.gz', dtype={'empty': str}); N = d[(d.kind == 'nominal')]
q = N[(N.model == 'K3') & N.variant.str.startswith('aug')]
print('online s0/eta sensitivity, nominal'); print(q.pivot(index='variant', columns=['route', 'n'], values='head').round(2).to_string()); print(q.pivot(index='variant', columns=['route', 'n'], values='xy').round(1).to_string())
q = N[N.variant == 'S+R22']; print('model with 22-station R'); print(q.pivot(index='model', columns=['route', 'n'], values='head').round(2).to_string())
t = d[(d.model == 'K3') & (d.n == 3) & (d.kind == 'random') & d.variant.isin(['full', 'S+R22', 'aug'])].copy()
s = t.stations.str.split('-', expand=True).astype(int); a, b = np.abs(KNOT[s[0]]), np.abs(KNOT[s[2]])
t['place'] = np.select([(a < 1.2) & (b < 1.2), (a > 2.4) & (b > 2.4), (a >= 1.2) & (a <= 2.4) & (b >= 1.2) & (b <= 2.4)], ['1 inner', '3 ends', '2 middle'], '4 mixed')
o = t.groupby(['variant', 'route', 'place']).agg(n=('head', 'size'), head_med=('head', 'median'), head_p95=('head', lambda x: x.quantile(.95)), head_worst=('head', 'max'), xy_med=('xy', 'median'), static=('static_heldout', 'median')).reset_index()
o.round(3).to_csv('../results/placement_3stations.csv', index=False); print(o.round(2).to_string(index=False))
p = t[t.variant == 'full'].pivot(index='stations', columns='route', values='head'); print('corr of subset heading RMSE between drives, n=3', p.corr(method='spearman').iloc[0, 1].round(2))
for n in (11, 7, 5):
    g = d[(d.model == 'K3') & (d.variant == 'full') & (d.n == n) & (d.kind == 'random')]; p = g.pivot(index='stations', columns='route', values='head'); sh = g.pivot(index='stations', columns='route', values='static_heldout')
    print(n, 'spearman Loop-Zigzag', round(p.corr(method='spearman').iloc[0, 1], 2), 'static vs Loop/Zig', round(sh['Loop'].corr(p['Loop'], method='spearman'), 2), round(sh['Loop'].corr(p['Zigzag'], method='spearman'), 2), 'share better than 22:', (p['Loop'] < 5.176).mean(), (p['Zigzag'] < 2.033).mean())
g = d[(d.model == 'K3') & (d.n == 1) & (d.kind == 'random') & d.variant.isin(['full', 'aug', 'S+R22'])].copy(); g['dx'] = KNOT[g.stations.astype(int)]
print(g.pivot(index='dx', columns=['variant', 'route'], values='head').round(1).to_string())
