from worlds import *; import kernz; from subsets import random_sets
O = ['Loop', 'Zigzag', 'B', 'b_seam055', 'c2a', 'c2s', 'c2orig', 'c2t']
def K(U, X, fs=FS, fr=FR): return Path_(U, X[:, 0], 100).kappa(fs), Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(fr)
def a1(a):
    n, st = a; U, X, T = load(n, st); ks, kr = K(U, X); kernz._IN[n] = (U, X, T); o = kernz.run(n, [kern.cfg({**C22, 'ks': ks, 'kr': kr}, 1, 0), kern.cfg(C22, 1, 0)], trace=True); t, eh, E = o['trace']; x = np.interp(t, T[:, 0], T[:, 1])-kern.AX; y = np.interp(t, T[:, 0], T[:, 2])-kern.AY; d = np.hypot(x, y); k = d >= .5; R = []
    for i, lab in enumerate(('corrected', 'old')):
        for s in range(20):
            j = 20*i+s; ep = (E[k, 0, j]*-y[k]+E[k, 1, j]*x[k])/d[k]; q = d[k]*eh[k, j]; b = (ep@q)/(q@q); R.append(dict(drive=n, start=st, kappa=lab, seed=s+10, slope=b, corr=np.corrcoef(ep, q)[0, 1], ep_cm=100*np.sqrt(np.mean(ep**2)), rem_cm=100*np.sqrt(np.mean((ep-q)**2)), er_cm=100*np.sqrt(np.mean(((E[k, 0, j]*x[k]+E[k, 1, j]*y[k])/d[k])**2)), head=np.rad2deg(np.sqrt(np.mean(eh[k, j]**2)))))
    return R
near = lambda v: int(np.argmin(np.abs(KNOT-v))); E5 = (3, 7, 11, 15, 19); S5 = tuple(near(v) for v in (-3., -1.2, 0, 1.2, 3.)); SETS5 = [('E5', E5), ('S5', S5)]+[(f'r{i}', s) for i, s in enumerate([s for _, m, s in random_sets() if m == 5])]
def cal5(q): c = calibrate(q[1], M); return c, fit_s(M, q[1]), fit_r(q[1], c['b0'], c['b1']), heldout(c, q[1], M)
def a4(n):
    U, X, T = load(n, 'data'); ks, kr = K(U, X); cf, lab = [kern.cfg(C22, 0, 0), kern.cfg({**C22, 'kr': kr}, 1, 0), kern.cfg({**C22, 'ks': ks, 'kr': kr})], ['DR', 'DR+range', '22']; ps, pr = Path_(U, X[:, 0], 100), Path_(U, X[np.isfinite(X[:, 2]), 0], 50)
    for (l, s), (c, fs, fr, _) in zip(SETS5, C5): cf += [kern.cfg({**c, 'ks': ps.kappa(fs), 'kr': pr.kappa(fr)}), kern.cfg({**c, 'ks': ks, 'kr': kr})]; lab += [l+' own', l+' full']
    kern._IN[n] = (U, X, T); R = []
    for i in range(0, len(cf), 100): o = kern.run(n, cf[i:i+100]); R += [dict(drive=n, set=l, head=np.median(o['head'][j]), xy=np.median(o['xy'][j]), nees=np.median(o['nees'][j])) for j, l in enumerate(lab[i:i+100])]
    return R
def still(U):
    a = (np.abs(U[:, 1]) < 1e-6) & (np.abs(U[:, 2]) < np.deg2rad(.5)); e = np.flatnonzero(np.diff(np.r_[0, a, 0])); z = np.zeros(len(U), bool); tot = 0
    for i, j in zip(e[::2], e[1::2]):
        if U[j-1, 0]-U[i, 0] >= 1: z[i:j] = 1; tot += U[j-1, 0]-U[i, 0]
    return z, tot
def a6(n):
    U, X, T = load(n, 'data'); ks, kr = K(U, X); c = {**C22, 'ks': ks, 'kr': kr}; kernz._IN[n] = (U, X, T); z, tot = still(U); R = []
    for off in (3, 5, 10):
        for lab, zu, sd in (('no', None, .03), ('ZUPT', z, .03), ('ZUPT, ARW-size', z, .36)):
            sg = np.where(np.arange(20) % 2 == 0, 1, -1); o = kernz.run(n, [kern.cfg(c, 0, 0), kern.cfg(c, 1, 0), kern.cfg(c)], init=(lambda x, y, p: (x, y, p+np.deg2rad(off)*sg)) if off > 3 else None, zupt=zu, zsd=sd); R += [dict(drive=n, offset=off, zupt=lab, arm=a, head=np.median(o['head'][i]), h2=np.median(o['h2'][i]), xy=np.median(o['xy'][i]), still_s=tot) for i, a in enumerate(('DR', 'DR+range', 'DR+range+s'))]
    return R
if __name__ == '__main__':
    pd.set_option('display.width', 250, 'display.max_rows', 300); print('S5', S5, KNOT[list(S5)].round(2), 'E5', KNOT[list(E5)].round(2))
    with Pool(4) as p:
        C5 = p.map(cal5, SETS5, chunksize=5); r1 = pd.DataFrame(sum(p.map(a1, [(d, 'data') for d in O]+[(d, 'box') for d in ('Loop', 'Zigzag', 'B')], chunksize=1), [])); r6 = pd.DataFrame(sum(p.map(a6, O, chunksize=1), []))
    with Pool(4) as p: r4 = pd.DataFrame(sum(p.map(a4, O, chunksize=1), []))
    r1.to_csv('/home/user/w/v2/res/a1.csv', index=False); r4.to_csv('/home/user/w/v2/res/a4.csv', index=False); r6.to_csv('/home/user/w/v2/res/a6.csv', index=False)
    r1['shows'] = r1.slope.between(.8, 1.2) & (r1['corr'] >= .9); g = r1.groupby(['start', 'kappa', 'drive']); print('A1'); print(pd.concat([g[['slope', 'corr', 'ep_cm', 'rem_cm', 'er_cm', 'head']].median(), g.slope.quantile([.05, .95]).unstack().add_prefix('slope '), g['corr'].min().rename('corr min'), g.shows.sum()], axis=1).round(2).to_string())
    e = []
    for i, v in enumerate(M.v): k = [w for w in M.v if w['st'] != v['st']]; e.append(v['sp']-Fit(k, 'K3', False).pred(v['px'], v['p']))
    b = np.sqrt(np.mean(np.concatenate(e)**2)); h = np.array([c[3] for c in C5]); print('A4 static: 22 leave-one-station-out %.3f, E5 %.3f (x%.2f), S5 %.3f (x%.2f), random median %.3f [%.3f, %.3f]' % (b, h[0], h[0]/b, h[1], h[1]/b, np.median(h[2:]), *np.quantile(h[2:], (.05, .95))))
    H, X_ = (r4.pivot_table(index='set', columns='drive', values=v)[O] for v in ('head', 'xy')); L = ['DR', 'DR+range', '22', 'E5 own', 'E5 full', 'S5 own', 'S5 full']; print(H.loc[L].assign(mean=H.loc[L].mean(axis=1)).round(2).to_string()); print(X_.loc[L].assign(mean=X_.loc[L].mean(axis=1)).round(1).to_string()); bh, bx = H.loc[['DR', 'DR+range']].min(), X_.loc[['DR', 'DR+range']].min(); win = ((H < bh) & (X_ < bx)).sum(axis=1); print('drives won', win[L[2:]].to_dict())
    for t in ('own', 'full'): q = H[H.index.str.startswith('r') & H.index.str.endswith(t)]; m = q.mean(axis=1); w = win[q.index]; print('random 5', t, 'mean heading median %.2f [%.2f, %.2f]' % (m.median(), *m.quantile([.05, .95])), 'share with >=7/8 wins %.2f' % (w >= 7).mean(), 'share rise<=.5 %.2f' % (m <= H.loc['22'].mean()+.5).mean(), 'both + static %.2f' % ((w.to_numpy() >= 7) & (m.to_numpy() <= H.loc['22'].mean()+.5) & (h[2:][[int(i[1:].split()[0]) for i in q.index]] <= 1.15*b)).mean())
    print('A6 standstill s', r6.groupby('drive').still_s.first()[O].round(1).to_dict()); 
    for v in ('head', 'h2'): t = r6.pivot_table(index=['offset', 'arm', 'zupt'], columns='drive', values=v)[O]; t['mean'] = t.mean(axis=1); print(v); print(t.round(2).to_string())
