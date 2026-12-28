"""Tables and verdicts of RULES_before_results.md from results/*.csv."""
from common import *
pd.set_option('display.width', 250, 'display.max_columns', 40, 'display.max_rows', 300)
d = pd.read_csv(RES/'ekf_runs.csv', dtype={'step': str}, keep_default_na=False, na_values=['']); A = ['DR', 'DR+range', 'DR+range+s']
def tab(q, idx, v='head', nd=2): t = q.pivot_table(index=idx, columns='drive', values=v, sort=False)[O]; t['mean'] = t[O].mean(axis=1); return t.round(nd)
def concl(q, name):
    """q: rows of the three arms, one setting"""
    H, X_ = (q.pivot_table(index='arm', columns='drive', values=v)[O] for v in ('head', 'xy')); m = H.mean(axis=1); s = 'DR+range+s'; o = ['(a) mean %.2f > %.2f > %.2f %s' % (*m[A], m['DR'] > m['DR+range'] > m[s])]
    for b in A[:2]: g = H.loc[b]-H.loc[s]; gx = X_.loc[b]-X_.loc[s]; ci = boot(g); cx = boot(gx); o.append('(b,c) vs %s: heading %d/8 gain %.2f [%.2f, %.2f], position %d/8 gain %.1f [%.1f, %.1f] cm' % (b, (g > 0).sum(), g.mean(), *ci, (gx > 0).sum(), gx.mean(), *cx))
    print(name, '|', '\n    '.join(o))
def change(q0, q1, name):
    for v, a, r in (('head', .5, .15), ('xy', 3, .15)):
        x, y = q0.set_index('drive')[v][O], q1.set_index('drive')[v][O]; t = np.maximum(a, r*x); ch = (y-x).abs() > t; print('  %s %s: mean %.3f -> %.3f, max |diff| %.3f, drives that change (tolerance): %s' % (name, v, x.mean(), y.mean(), (y-x).abs().max(), {k: round((y-x)[k], 2) for k in O if ch[k]}))
print('===== step 2: derivative'); q = d[d.step == '2']; print(tab(q, ['arm', 'jac']).to_string()); print(tab(q, ['arm', 'jac'], 'xy', 1).to_string()); print('NEES'); print(tab(q[q.arm == A[2]], ['jac'], 'nees').to_string())
w = lambda q, **k: q[np.logical_and.reduce([q[a] == b for a, b in k.items()])]
for j in ('exact', 'hermite', 'zero'): change(w(q, arm=A[2], jac='table'), w(q, arm=A[2], jac=j), 'table -> '+j)
for j in ('table', 'exact', 'hermite', 'zero'): concl(w(q, jac=j), j)
print('\n===== step 3: A6'); print(pd.read_csv(RES/'stops.csv').round(2).to_string()); q = d[d.step == '3']
print(tab(q[(q.offset == 3)], ['arm', 'zupt', 'zsd']).to_string()); print('offsets, sd .03'); print(tab(q[(q.zsd == .03) & (q.offset > 3) & q.zupt.isin(['no', 'old', 'causal 1 s'])], ['offset', 'arm', 'zupt']).to_string())
def a6(q, lab):
    for off in (3, 5, 10):
        for sd in ((.03, .36) if len(q.zsd.unique()) > 1 else (.03,)):
            for z in [k for k in q.zupt.unique() if k != 'no']:
                h = {(a, k): w(q, arm=a, zupt=k, offset=off, zsd=.03 if k == 'no' else sd).set_index('drive')['head'][O] for a in A for k in ('no', z)}; hp = {a: (h[a, 'no']-h[a, z]) for a in A}; best = np.minimum(h['DR', z], h['DR+range', z])-h[A[2], 'no']
                print(lab, 'offset', off, 'sd', sd, z, '| fall with ZUPT, Loop / mean / drives>=.5:', ', '.join('%s %.2f/%.2f/%d' % (a, hp[a]['Loop'], hp[a].mean(), (hp[a] >= .5).sum()) for a in A), '| s without ZUPT better by >=.5: %d/8, Loop %s' % ((best >= .5).sum(), best['Loop'] >= .5))
a6(q, 'A6')
print('\n===== step 4: online kappa'); k = pd.read_csv(RES/'kappa_curves.csv'); print(k.groupby(['obs', 'kap'], sort=False)[['first30', 'at60', 'at300', 'end', 'lo', 'hi', 't10']].agg(['median']).round(1).to_string()); print(k[k.kap.isin(['whole', 'others'])].pivot_table(index=['obs', 'kap'], columns='drive', values='end')[O].round(2).to_string())
q = d[d.step == '4']; print(tab(q, ['arm', 'kap']).to_string()); print(tab(q, ['arm', 'kap'], 'xy', 1).to_string()); print('NEES'); print(tab(q, ['arm', 'kap'], 'nees').to_string()); dr = d[(d.step == '2') & (d.arm == 'DR') & (d.jac == 'table')]
for a in A[1:]:
    for j in ('online', 'online_start', 'local', 'others', 'sweep'): change(w(q, arm=a, kap='whole'), w(q, arm=a, kap=j), a+' whole -> '+j)
for j in q.kap.unique(): concl(pd.concat([dr, w(q, kap=j)]), j)
print('\n===== combined: exact derivative, online kappa, causal ZUPT'); q = d[d.step == '5']; t0 = d[(d.step == '3') & d.zupt.isin(['no', 'old']) & (d.zsd == .03) & (d.offset == 3)]; print(tab(pd.concat([t0.assign(run='old'), q[q.offset == 3].assign(run='new')]), ['arm', 'zupt', 'run']).to_string()); print(tab(pd.concat([t0.assign(run='old'), q[q.offset == 3].assign(run='new')]), ['arm', 'zupt', 'run'], 'xy', 1).to_string())
for a in A: change(w(t0, arm=a, zupt='no'), w(q, arm=a, zupt='no', offset=3), a+' old -> new, no ZUPT'); change(w(t0, arm=a, zupt='old'), w(q, arm=a, zupt='causal 1 s', offset=3), a+' old -> new, ZUPT')
concl(w(q, zupt='no', offset=3), 'new, no ZUPT'); concl(w(q, zupt='causal 1 s', offset=3), 'new, ZUPT'); a6(q, 'combined')
print('\n===== policies'); p = pd.read_csv(RES/'policy_runs.csv', keep_default_na=False, na_values=['']); p['set'] = p.jac+'+'+p.kap; print(tab(p, ['set', 'pol', 'kp']).to_string())
for (s, po, kp), g in p[p.pol != 'fixed'].groupby(['set', 'pol', 'kp'], sort=False): g = g.set_index('drive').loc[O]; m1 = g.gain.mean() > 0 and g.gain.drop('Loop').mean() > 0; m2 = (g.gain > 0).sum(); m3 = g.gain.min(); m4 = (g.c_shift > 0).sum() if g.c_shift.notna().any() else -1; print('%-14s %-5s %-4s gain %.2f (without Loop %.2f) M1 %s | better %d/8 M2 %s | worst %.2f M3 %s | beats shifted pattern %s M4 %s | left out %.2f' % (s, po, kp, g.gain.mean(), g.gain.drop('Loop').mean(), m1, m2, m2 >= 6, m3, m3 >= -.5, m4 if m4 >= 0 else 'not run', m4 >= 6 if m4 >= 0 else '-', g.out.mean()))
