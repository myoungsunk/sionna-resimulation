"""Tables and the verdicts fixed in plan2.py."""
import os; from pathlib import Path; import numpy as np, pandas as pd
O = Path(__file__).parents[1]/'out'; pd.set_option('display.width', 220); pd.set_option('display.max_columns', 40); P = ['axis', 'flat', 'flat15', 'diag']; F = ['A', 'D', 'S', 'Z', 'P0F', 'P45F', 'P0S', 'P45S']; pos = lambda v: int((v > 0).sum())
A = pd.read_csv(O/'rt48_slope.csv.gz'); R = pd.read_csv(O/'real_slope.csv'); K = ['world', 'route', 'block', 'rep', 'policy', 'kap']
o = pd.read_csv(O/'rt48.csv.gz').merge(A, on=K, suffixes=('_o', '')); o2 = pd.read_csv(O/'real.csv').merge(R, on=['route', 'policy', 'kap'], suffixes=('_o', '')); print('fixed and diag equal the earlier run: rows', len(o), len(o2), 'max diff', abs(o.L-o.L_o).max(), abs(o2.L-o2.L_o).max(), '| control count gap', A.cgap.max(), R.cgap.max())
c = A.groupby(['world', 'policy', 'kap', 'route', 'block'])[['L', 'pos', 'gain', 'gpos', 'gH1', 'ks', 'out', 'c_shift', 'cpos']].mean(); B = c.groupby(['world', 'policy', 'kap', 'block']).mean(); G = ['world', 'policy', 'kap']; T = B.groupby(G).mean(); T['npos'] = B.gain.groupby(G).apply(pos); T['ncpos'] = B.c_shift.groupby(G).apply(pos); print(T.round(4).to_string()); fam = c.groupby(G+['route']).mean()
for k in ('L', 'pos', 'gain', 'out', 'c_shift'): print(k); print(fam[k].unstack()[F].assign(mean=lambda d: d.mean(axis=1)).round(3).to_string())
R1 = R.set_index(['policy', 'kap', 'route']).sort_index(); dr = list(dict.fromkeys(R.route))
for k in ('L', 'pos', 'gain', 'gpos', 'out', 'ks', 'c_shift', 'cwin', 'cpos'): u = R1[k].unstack()[dr]; print('measured', k); print(u.assign(mean=u.mean(axis=1), noLoop=u.drop(columns='Loop').mean(axis=1)).round(3).to_string())
V = []; f0 = R1.loc[('fixed', 'all')].loc[dr]
for p in P[:2]:
    for k in ('all', 'kept'):
        t = T.xs((p, k), level=('policy', 'kap')); f = fam.gain.xs((p, k), level=('policy', 'kap')).unstack(); q = R1.loc[(p, k)].loc[dr]; pf = T.pos.xs(('fixed', 'all'), level=('policy', 'kap'))
        V.append(dict(policy=p, kap=k, V1=bool((t.gain > 0).all() and (t.npos >= 5).all()), V2=bool((f >= -.2).all().all()), V3=bool((t.gH1 > 0).all()), V4=bool((t.c_shift > 0).all() and (t.ncpos >= 5).all()), M1=bool(q.gain.mean() > 0 and q.gain.drop('Loop').mean() > 0), M2=pos(q.gain) >= 6, M3=bool((q.gain >= -.5).all()), M4=pos(q.c_shift) >= 6, X1=bool((t.pos <= 1.1*pf).all() and (q.pos <= 1.1*f0.pos).all()), n_better=pos(q.gain), n_control=pos(q.c_shift), worst=round(q.gain.min(), 2), worst_pos_ratio=round((q.pos/f0.pos).max(), 3), no_real_difference=bool((abs(t.gain) < .1).all() and abs(q.gain.mean()) < .1)))
V = pd.DataFrame(V); V['better'] = V[['V1', 'V2', 'V3', 'V4', 'M1', 'M2', 'M3', 'M4', 'X1']].all(axis=1); print(V.to_string(index=False)); V.to_csv(O/'verdicts_slope.csv', index=False)
N = {'range only': '거리만', 'fixed': 's 모두 사용(fixed)', 'axis': '0·90·180·270도 근처 빼기(axis)', 'flat': '기울기가 작은 s 빼기(flat)', 'flat15': '기울기가 작은 s를 더 넓게 빼기(flat15)', 'diag': '45도 방향 근처 빼기(diag)'}; FN = dict(zip(F, ['직진', '짧은 대각선 직진', 'S자 곡선', '지그재그', '빠른 제자리 회전 1', '빠른 제자리 회전 2', '느린 제자리 회전 1', '느린 제자리 회전 2'])); Z = {}
for k, nm in (('L', 'heading RMSE (도)'), ('pos', 'position RMSE (m)'), ('out', '뺀 s의 비율')):
    a = A[A.kap == 'all'].groupby(['route', 'policy'])[k].mean().unstack().loc[F, list(N)].rename(index=FN); a.loc['48개 평균'] = a.mean(); r = R[R.kap == 'all'].pivot(index='route', columns='policy', values=k).loc[dr, list(N)]; r.loc['8개 평균'] = r.mean(); Z[nm] = pd.concat({'RT 가상 주행': a, '실측 주행(각 1회)': r}).rename(columns=N).round(3)
Z = pd.concat(Z); Z.index.names = ['값', '구분', '주행']; Z.to_csv(O/'table_slope_ko.csv', encoding='utf-8-sig')
