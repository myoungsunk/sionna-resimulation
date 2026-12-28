"""Tables and the verdicts fixed in plan.py."""
import sys, os; from pathlib import Path; import numpy as np, pandas as pd
O = Path(__file__).parents[1]/'out'; pd.set_option('display.width', 220); pd.set_option('display.max_columns', 40); P = ['diag', 'turn', 'both']; F = ['A', 'D', 'S', 'Z', 'P0F', 'P45F', 'P0S', 'P45S']; pos = lambda v: int((v > 0).sum())
A = pd.read_csv(O/'rt48.csv.gz'); R = pd.read_csv(O/'real.csv'); X4 = Path(os.environ['PALO_X444'])/'kappa_range/out'
A.loc[A.out == 0, 'c_shift'] = np.nan
e = pd.read_csv(X4/'rt.csv.gz'); e = e[e.kind == '48'].merge(A[(A.policy == 'fixed') & (A.kap == 'all')], on=['world', 'route', 'block', 'rep'], suffixes=('_e', '')); print('48 routes: fixed equals the confirmed result, rows', len(e), 'max diff', abs(e.both-e.L).max(), '| range only', abs(pd.read_csv(X4/'rt.csv.gz').query("kind=='48'").merge(A[A.policy == 'range only'], on=['world', 'route', 'block', 'rep'])[['H1_new', 'L']].diff(axis=1).iloc[:, 1]).max())
c = A.groupby(['world', 'policy', 'kap', 'route', 'block'])[['L', 'gain', 'gH1', 'ks', 'nees', 'out', 'c_shift', 'c_inside', 'cgap_shift']].mean(); B = c.groupby(['world', 'policy', 'kap', 'block']).mean(); T = B.groupby(['world', 'policy', 'kap']).mean(); T['pos'] = B.gain.groupby(['world', 'policy', 'kap']).apply(pos); T['cpos'] = B.c_shift.groupby(['world', 'policy', 'kap']).apply(pos); print(T.round(3).to_string())
fam = c.groupby(['world', 'policy', 'kap', 'route']).mean()
for k in ('L', 'gain', 'out', 'c_shift'): print(k); print(fam[k].unstack()[F].assign(mean=lambda d: d.mean(axis=1)).round(2).to_string())
R1 = R.set_index(['policy', 'kap', 'route']); dr = list(dict.fromkeys(R.route))
for k in ('L', 'gain', 'out', 'ks', 'nees', 'c_shift', 'cwin_shift', 'c_inside'): u = R1[k].unstack()[dr]; print('measured', k); print(u.assign(mean=u.mean(axis=1), noLoop=u.drop(columns='Loop').mean(axis=1)).round(2).to_string())
V = []
for p in P:
    for k in ('all', 'kept'):
        d = dict(policy=p, kap=k); t = T.xs((p, k), level=('policy', 'kap')); f = fam.gain.xs((p, k), level=('policy', 'kap')).unstack(); q = R1.loc[(p, k)].loc[dr]
        d.update(V1=bool((t.gain > 0).all() and (t.pos >= 5).all()), V2=bool((f >= -.2).all().all()), V3=bool((t.gH1 > 0).all()), V4=bool((t.c_shift > 0).all() and (t.cpos >= 5).all()), V5=bool((f[['P0F', 'P45F', 'S']].mean(axis=1) >= .5).all()), M1=bool(q.gain.mean() > 0 and q.gain.drop('Loop').mean() > 0), M2=pos(q.gain) >= 6, M3=bool((q.gain >= -.5).all()), M4=pos(q.c_shift) >= 6, n_better=pos(q.gain), n_control=pos(q.c_shift), worst=q.gain.min().round(2)); V.append(d)
V = pd.DataFrame(V); V['better'] = V[['V1', 'V2', 'V3', 'V4', 'M1', 'M2', 'M3', 'M4']].all(axis=1); print(V.to_string(index=False)); V.to_csv(O/'verdicts.csv', index=False)
if (O/'rtlong.csv.gz').exists():
    l = pd.read_csv(O/'rtlong.csv.gz'); l = l[l.policy.isin(P) & (l.kap != 'old')].groupby(['world', 'route', 'policy', 'kap']); q = l.gain.quantile([.1, .5, .9]).unstack(); q['better of 20'] = l.gain.apply(pos); q['L'] = l.L.median(); print('virtual s on the driven routes: fixed - policy over 20 redraws'); print(q.round(2).to_string())
