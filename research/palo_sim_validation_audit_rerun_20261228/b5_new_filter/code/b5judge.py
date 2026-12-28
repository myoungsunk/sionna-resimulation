"""every kappa judged; best kappa of the 8-drive mean decides. usage: b5judge.py file [_pool]"""
import pandas as pd, numpy as np, sys
F = sys.argv[1]; P = sys.argv[2] if len(sys.argv) > 2 else ''; d = pd.read_csv(F); s = d[d.arm == 's'].set_index('drive'); O = ['Loop', 'Zigzag', 'B', 'b_seam055', 'c2a', 'c2s', 'c2orig', 'c2t']; R = []
for a in ('DR', 'range', 's'): q = d[d.arm == a].set_index('drive').loc[O]; print(a, 'head %.3f xy %.1f' % (q['head'+P].mean(), q['xy'+P].mean()), q['head'+P].round(2).to_dict())
for (a, l), z in d[~d.arm.isin(['DR', 'range', 's'])].groupby(['arm', 'level'], sort=False):
    best = z.groupby('kappa')['head'+P].mean().idxmin()
    for k in sorted(z.kappa.unique()):
        q = z[z.kappa == k].set_index('drive').loc[O]; r = dict(arm=a, level=l, kappa=k, best=k == best)
        for c in ('head', 'xy'):
            g = np.random.default_rng(1); e = (q[c+P]-s.loc[O, c+P]).to_numpy(); lo, hi = np.quantile(e[g.integers(0, 8, (10000, 8))].mean(1), [.025, .975]); w = int((e > 0).sum()); r |= {c: q[c+P].mean(), c+'_gain': e.mean(), c+'_lo': lo, c+'_hi': hi, c+'_wins': w, c+'_verdict': 's' if lo > 0 and w >= 6 else 'baseline' if hi < 0 and w <= 2 else 'none'}
        R.append(r | dict(pi_back=q.pi_back.mean(), pi_stay=q.pi_stay.mean(), drives=q['head'+P].round(2).tolist()))
r = pd.DataFrame(R); pd.set_option('display.width', 300, 'display.max_rows', 400, 'display.max_columns', 40, 'display.max_colwidth', 80); print(r.round(3).to_string(index=False)); r.to_csv(F.replace('.csv', f'_judge{P}.csv'), index=False)
