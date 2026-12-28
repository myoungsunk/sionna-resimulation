import pandas as pd, numpy as np, sys
d = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else '/home/user/w/res/b5_step2.csv'); s = d[d.arm == 's'].set_index('drive'); g = np.random.default_rng(1)
for a in ('DR', 'range', 's'): q = d[d.arm == a]; print(a, 'head %.2f xy %.1f' % (q['head'].mean(), q.xy.mean()), q.set_index('drive')['head'].round(2).to_dict())
b = d[~d.arm.isin(['DR', 'range', 's'])]
for (a, l), z in b.groupby(['arm', 'level'], sort=False):
    m = z.groupby('kappa')['head'].mean(); k = m.idxmin(); q = z[z.kappa == k].set_index('drive').loc[s.index]
    o = [f'{a} {l} kappa {k} (all {m.round(2).tolist()})']
    for c in ('head', 'xy'): e = (q[c]-s[c]).to_numpy(); bt = e[g.integers(0, 8, (10000, 8))].mean(1); lo, hi = np.quantile(bt, [.025, .975]); w = (e > 0).sum(); o.append('%s %.2f, minus s %+.2f [%+.2f, %+.2f] s better %d/8 -> %s' % (c, q[c].mean(), e.mean(), lo, hi, w, 'S' if lo > 0 and w >= 6 else 'BASE' if hi < 0 and w <= 2 else 'none'))
    print(' | '.join(o), '| T_pi back %.2f stay %.2f' % (q.pi_back.mean(), q.pi_stay.mean()), '|', q['head'].round(1).tolist())
