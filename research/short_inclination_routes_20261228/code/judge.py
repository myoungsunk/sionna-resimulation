"""Applies RULES_before_results.md. Writes results/routes.csv.gz, results/bins.csv, results/judge.txt"""
import numpy as np, pandas as pd, glob, sys
R = '/mnt/project-files/short_inclination_routes_20261228/results/'; d = pd.concat([pd.read_csv(f) for f in sorted(glob.glob('/home/user/w/res/part_A1,A2,A3,X_*.csv'))]); d.to_csv(R+'routes.csv.gz', index=False, compression=dict(method='gzip', mtime=0)); out = open(R+'judge.txt', 'w')
def say(*a): print(*a); print(*a, file=out)
pd.set_option('display.width', 250, 'display.max_rows', 300, 'display.max_columns', 40); g = np.random.default_rng(1); ci = lambda x: np.quantile(np.asarray(x)[g.integers(0, len(x), (10000, len(x)))].mean(1), (.025, .975))
k = ['route', 'ver']; H = {}
for w in ('W1', 'W2'):
    q = pd.concat([d[d.world == '-'], d[d.world == w]]); h = q.pivot(index=k, columns='arm', values='head'); x = q.pivot(index=k, columns='arm', values='xy').add_prefix('xy_'); e = q.pivot(index=k, columns='arm', values='end').add_prefix('end_'); o = q.pivot(index=k, columns='arm', values='out').add_prefix('out_'); m = d[d.world == w].drop_duplicates(k).set_index(k)[['time', 'length', 'dist', 'turned', 'incl', 'info', 'info_meas', 'ks']]; H[w] = pd.concat([h, x, e, o, m], axis=1).reset_index(); H[w]['fam'] = H[w].route.str[0]; H[w]['world'] = w
    a = H[w].fam == 'A'; p = H[w].route[a].str.split('_', expand=True).astype({1: float, 2: float}); H[w].loc[a, 'th'] = p[1]; H[w].loc[a, 'cen'] = p[2]; H[w].loc[H[w].fam == 'Z', 'th'] = H[w].route[H[w].fam == 'Z'].str.split('_').str[1].astype(float); H[w]['fold'] = H[w].th.abs(); H[w]['gain'] = H[w].range-H[w]['all']
    for r in ('axis', 'flat', 'diag'): H[w]['d_'+r] = H[w][r]-H[w]['all']
B = []
for ver in ('A1', 'A2', 'A3'):
    say(f'\n== {ver}: gain of s by inclination'); T = {}
    for w in H:
        for f, q in H[w][H[w].ver == ver].groupby('fold'):
            lo, hi = ci(q.gain); r = dict(ver=ver, world=w, fold=f, n=len(q), DR=q.DR.mean(), range=q.range.mean(), all=q['all'].mean(), gain=q.gain.mean(), lo=lo, hi=hi, pos=(q.gain > 0).mean(), xy_DR=q.xy_DR.mean(), xy_range=q.xy_range.mean(), xy_all=q.xy_all.mean(), end_range=q.end_range.mean(), end_all=q.end_all.mean())
            for p in ('axis', 'flat', 'diag'): l2, h2 = ci(q['d_'+p]); r |= {'out_'+p: q['out_'+p].mean(), 'd_'+p: q['d_'+p].mean(), f'd_{p}_lo': l2, f'd_{p}_hi': h2, 'h_'+p: q[p].mean()}
            B.append(r); T[w, f] = r
    b = pd.DataFrame([r for r in B if r['ver'] == ver]); say(b.pivot(index='fold', columns='world', values=['range', 'all', 'gain', 'lo', 'hi', 'pos', 'xy_range', 'xy_all', 'end_range', 'end_all']).round(2).to_string())
    say(b.pivot(index='fold', columns='world', values=['out_axis', 'd_axis', 'out_flat', 'd_flat', 'out_diag', 'd_diag']).round(3).to_string())
    v = {}
    for f in sorted(b.fold.unique()):
        r = [T[w, f] for w in H]; v[f] = 'HELPS' if all(x['gain'] >= .3 and x['lo'] > 0 and x['pos'] >= .75 for x in r) else 'no real effect' if all(abs(x['gain']) < .1 for x in r) else 'small/unclear'
    say('verdict 1', v); say('verdict 3 Spearman', {w: round(b[b.world == w].gain.corr(np.abs(np.sin(2*np.deg2rad(b[b.world == w].fold))).round(6), method='spearman'), 2) for w in H})
    for p in ('axis', 'flat', 'diag'): say(f'verdict 2 {p}', {f: ('MATTERS' if (abs(x[0]['d_'+p]) >= .1 and abs(x[1]['d_'+p]) >= .1 and x[0]['d_'+p]*x[1]['d_'+p] > 0 and all(y[f'd_{p}_lo']*y[f'd_{p}_hi'] > 0 for y in x)) else 'does not matter', *(round(y['d_'+p], 3) for y in x)) for f in v for x in [[T[w, f] for w in H]] if min(y['out_'+p] for y in x) > .5})
pd.DataFrame(B).to_csv(R+'bins.csv', index=False)
say('\n== A1 signed inclination, gain'); say(pd.concat({w: H[w][H[w].ver == 'A1'].groupby('th').gain.mean() for w in H}, axis=1).round(2).T.to_string())
say('\n== gain by centre distance'); 
for ver in ('A1', 'A2', 'A3'): say(ver, pd.concat({w: H[w][H[w].ver == ver].assign(b=lambda q: pd.cut(q.fold, [-1, 15, 37, 53, 74, 90], labels=['0-15', '22-30', '37-52', '60-67', '75-90']), c=lambda q: q.cen.abs()).pivot_table(index='b', columns='c', values='gain', observed=True) for w in H}, axis=1).round(2).to_string())
say('\n== mixed routes')
for w in H:
    q = H[w][H[w].fam != 'A']; say(w); say(q.assign(f=np.where(q.fam == 'Z', 'Z'+q.th.fillna(0).astype(int).astype(str), q.fam)).groupby('f')[['time', 'length', 'incl', 'DR', 'range', 'all', 'gain', 'd_axis', 'd_flat', 'd_diag', 'out_axis', 'out_flat', 'out_diag', 'xy_DR', 'xy_range', 'xy_all']].mean().round(2).to_string())
    say('all mixed: gain %.2f [%.2f, %.2f], positive %.2f' % (q.gain.mean(), *ci(q.gain), (q.gain > 0).mean()), {p: '%.3f [%.3f, %.3f]' % (q['d_'+p].mean(), *ci(q['d_'+p])) for p in ('axis', 'flat', 'diag')}, 'xy change', {p: round((q['xy_'+p]-q.xy_all).mean(), 2) for p in ('axis', 'flat', 'diag')})
    X = np.c_[q.incl, np.log(q.time), q.length, q.dist, q.turned]; X = (X-X.mean(0))/X.std(0); X = np.c_[np.ones(len(X)), X]; y = q.gain.to_numpy(); c = np.linalg.lstsq(X, y, rcond=None)[0]; ix = g.integers(0, len(y), (4000, len(y))); bs = np.array([np.linalg.lstsq(X[i], y[i], rcond=None)[0] for i in ix]); say('regression per 1 sd', {n: '%.2f [%.2f, %.2f]' % (a, *np.quantile(z, (.025, .975))) for n, a, z in zip(('mean', 'incl', 'log time', 'length', 'dist', 'turned'), c, bs.T)}, 'R2 %.2f' % (1-np.var(y-X@c)/np.var(y)))
    say('gain by mean |sin 2psi| tercile', q.groupby(pd.qcut(q.incl, 3), observed=True).gain.agg(['mean', 'min', 'size']).round(2).to_string())
pd.concat(H.values()).to_csv('/home/user/w/res/H.csv', index=False)
